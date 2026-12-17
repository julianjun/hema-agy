"""Dense frozen probes. Source tuning and support-only path do not read query labels."""
from common import *
from domain import paint
from itertools import product
from concurrent.futures import ProcessPoolExecutor
from torch import nn
import gc
from probe import confusion
segB=['Nu','KRD']
segOther=['BM49','BBBC']
allseg=segA+segB+segOther
lut=['background','cytoplasm','nucleus','platelets','RBC','vacuoles']
def mask(d,i,n,task):
    arr=np.load(source(d)/f'{d}_mask.npy',mmap_mode='r')
    masks=torch.as_tensor(arr[i])
    if d=='WB' and task!='six':
        masks=torch.from_numpy(np.array([0,1,2,0,0,1],np.uint8)[masks.numpy()])
    if task=='bin':masks=(masks>0).byte()
    if masks.shape[-1]!=n:masks=F.interpolate(masks[:,None],(n,n),mode='nearest')[:,0]
    return masks
def split(d):
    rows=[dict(label='',split=r['split'],parent=r['parent']) for r in meta(d)]
    return partition(rows,'label')[2:]
def embedding(net,d,ix,n,t=None,method='clean'):
    for i,b in enumerate(batches(ix,16)):
        x=get(d,b)
        if method!='clean':x=paint(x,t,method)
        f=encode(net,change_size(x,n),True).half()
        if i==0:z=torch.empty((len(ix),*f.shape[1:]),dtype=torch.float16,device='cpu')
        z[16*i:16*i+len(b)]=f.cpu()
    assert torch.isfinite(z[0]).all()
    return z
def pull(x,ix):
    if x.device.type == 'cpu':
        # Gather rows in parallel before the PCIe copy. Keep full 3072-channel maps.
        return torch.index_select(x,0,torch.as_tensor(ix,dtype=torch.long)).cuda()
    return x[ix]
def logits(net,x,n):
    return F.interpolate(net(x.float()),(n,n),mode='bilinear')
def tune(x,y,tr,va,k,path,epochs=10,params=None):
    choices=params or list(product([.0001,.0003,.001],[.0001,.001]))
    n=y.shape[-1]
    device=torch.cuda.current_device()
    free=torch.cuda.mem_get_info(device)[0]
    if x.nbytes+y.nbytes+8*1024**3<free:
        x=x.cuda()
    y=y.cuda()
    best=-1;curves=[]
    for lr,wd in choices:
        torch.manual_seed(34)
        h=nn.Sequential(nn.BatchNorm2d(x.shape[1]),nn.Conv2d(x.shape[1],k,1)).cuda()
        opt=torch.optim.AdamW(h.parameters(),lr=lr,weight_decay=wd)
        rng=np.random.default_rng(73)
        for e in range(epochs):
            h.train();losses=[]
            for ix in batches(rng.permutation(tr),32):
                z=logits(h,pull(x,ix),n)
                loss=F.cross_entropy(z,y[ix].cuda().long())
                opt.zero_grad(set_to_none=True);loss.backward();opt.step()
                losses.append(loss.detach())
            h.eval();iou=0.
            if len(va):
                with torch.no_grad():
                    m=torch.zeros((k,k),device='cuda',dtype=torch.long)
                    for ix in batches(va,32):
                        p=logits(h,pull(x,ix),n).argmax(1)
                        m+=confusion(y[ix],p,k)
                    iou=metrics(m)[0].nanmean().item()
            curves.append([lr,wd,e,torch.stack(losses).mean().item(),iou])
        if iou>best:best,chosen,pair=iou,h,(lr,wd)
    path.write_text(json.dumps(dict(selected=pair,curve=curves)))
    return chosen,pair
def train(x,y,tr,va,k,file,refit):
    head,pair=tune(x,y,tr,va,k,file)
    if refit:
        head,_=tune(x,y,np.r_[tr,va],[],k,file.with_suffix('.refit.json'),params=[pair])
    return head
class Proto(nn.Module):
    def __init__(self,x,y,k):
        super().__init__()
        a=F.normalize(x.cuda().float(),dim=1)
        masks=F.interpolate(F.one_hot(y.long(),k).permute(0,3,1,2).float().cuda(),a.shape[-2:],mode='area')
        w=torch.einsum('bkhw,bchw->kc',masks,a)
        self.w=F.normalize(w,dim=1)
    def forward(self,x):
        return F.conv2d(F.normalize(x,dim=1),self.w[:,:,None,None])
@torch.no_grad()
def assess(head,x,y,k,ix,path,d,n,draw=False,src=None,method='clean'):
    combined=torch.zeros((k,k),device='cuda',dtype=torch.long)
    losses=[];preds=[];cms=[];confs=[]
    for j in batches(np.arange(len(y)),24):
        z=logits(head,pull(x,j),n)
        actual=y[j].long().cuda()
        pred=z.argmax(1)
        code=(actual*k+pred).flatten(1)
        m=torch.zeros((len(j),k*k),device='cuda',dtype=torch.long)
        m.scatter_add_(1,code,torch.ones_like(code))
        combined+=m.sum(0).view(k,k)
        cms.append(m.cpu().view(-1,k,k))
        losses.extend(F.cross_entropy(z,actual,reduction='none').mean((1,2)).tolist())
        confs.extend(z.softmax(1).amax(1).mean((1,2)).tolist())
        if draw:preds.append(pred.byte().cpu().numpy())
    iou,dice=metrics(combined.cpu())
    assert int(combined.sum())==len(y)*n*n
    per=torch.cat(cms)
    pi,pd=metrics(per)
    area=per[:,1:].sum((1,2)).float()/(n*n)
    fg=pd[:,1:].nanmean(1)
    with gzip.open(str(path)+'.csv.gz','wt',compresslevel=1) as f:
        writer=csv.writer(f)
        writer.writerow(['index','foreground','dice_fg','loss','confidence']+[f'dice{i}' for i in range(k)]+[f'iou{i}' for i in range(k)])
        for j,i in enumerate(ix):writer.writerow([i,float(area[j]),float(fg[j]),losses[j],confs[j],*pd[j].tolist(),*pi[j].tolist()])
    if draw:
        preds=np.concatenate(preds)
        palette=np.array([[15,20,31],[242,172,50],[89,127,230],[97,185,89],[201,67,92],[216,218,230]],np.uint8)
        order=fg.nan_to_num(-1).numpy().argsort()
        for label,sel in [('worst',order[:16]),('best',order[-16:])]:
            rows=[]
            for j in sel:
                im=imgs(d)[ix[j]]
                r=[(im,f'{ix[j]} input')]
                if method!='clean':
                    r.append((paint(get(d,[ix[j]]),src,method)[0].cpu().numpy(),method))
                r+=[(palette[y[j].numpy()],'label'),(palette[preds[j]],f'Dice {fg[j]:.3f}')]
                rows.append(r)
            grid(str(path)+'_'+label+'.png',rows,100)
    return dict(n=len(ix),miou=float(iou.nanmean()),dice=float(dice.nanmean()),dice_fg=float(dice[1:].nanmean()),
                **{f'iou{j}':float(iou[j]) if j<k else '' for j in range(6)},
                **{f'dice{j}':float(dice[j]) if j<k else '' for j in range(6)})
def support(y,k,seed):
    rng=np.random.default_rng(seed)
    has=np.stack([(y==j).flatten(1).any(1).numpy() for j in range(1,k)],1)
    pool=np.flatnonzero(has.any(1))
    for _ in range(10000):
        ix=rng.choice(pool,5,replace=False)
        if has[ix].any(0).all():return ix
    raise ValueError(('no covering support',k,has.sum(0)))
def e4(m,net,n,path):
    rows=[];heads={};supports={}
    for d in allseg:
        tr,va,te=split(d)
        ix=np.r_[tr,va]
        trp=np.arange(len(tr));vap=np.arange(len(tr),len(ix))
        use=trp if d=='WB' else np.arange(len(ix))
        print('train',m,d,len(ix))
        x=embedding(net,d,ix,n)
        tasks=['tri','bin'] if d in segA else ['bin']
        if d=='WB':tasks+=['six']
        for task in tasks:
            k={'bin':2,'tri':3,'six':6}[task]
            y=mask(d,ix,n,task)
            assert y.max()==k-1 and y.min()==0
            h=train(x,y,trp,vap,k,path/f'{d}_{task}.json',d!='WB')
            heads[d,task,'full',0]=h
            if task in ('tri','bin','six'):
                canonical=mask(d,ix[use],512,task)
                for seed in [17,37,57]:
                    s=use[support(canonical,k,seed)]
                    assert len(y[s].unique())==k,(d,m,task,s)
                    supports[f'{d}_{task}_{seed}']=ix[s].tolist()
                    heads[d,task,'proto',seed]=Proto(x[s],y[s],k)
                    heads[d,task,'linear',seed]=tune(x[s],y[s],np.arange(5),[],k,path/f'{d}_{task}_{seed}.json',epochs=30,params=[(.001,.0001)])[0]
            del y,canonical
        del x
        torch.cuda.empty_cache()
        (path/'support.json').write_text(json.dumps(supports))
    for d in allseg:
        te=ids(d,'test');z=embedding(net,d,te,n)
        for (source,task,method,seed),h in heads.items():
            if source==d:
                mode='full' if method=='full' else 'support5'
            elif method=='full' and ((task=='tri' and d in segA) or (task=='bin' and
                    ((source in segA and d in segB) or (source in segB and d in segA)))):
                mode='zero'
            else:continue
            k={'bin':2,'tri':3,'six':6}[task]
            file=f'{source}_{d}_{task}_{method}_{seed}'
            a=assess(h,z,mask(d,te,n,task),k,te,path/file,d,n,method=='full')
            rows.append(dict(model=m,source=source,target=d,task=task,mode=mode,head=method,seed=seed,file=file,**a))
        del z
        table(path/'scores.csv',rows)
        print('test',m,d,len(rows))
def e1(m,net,n,path):
    rows=[];clean={};heads={}
    for d in segA:
        tr,va,te=split(d);ix=np.r_[tr,va];y=mask(d,ix,n,'tri')
        x=embedding(net,d,ix,n)
        heads[d]=train(x,y,np.arange(len(tr)),np.arange(len(tr),len(ix)),3,path/f'{d}.json',d!='WB')
        del x
        clean[d]=embedding(net,d,te,n)
    def score(d,t,variant,h,x,method='clean'):
        te=ids(t,'test');file=f'{d}_{t}_{variant}'
        a=assess(h,x,mask(t,te,n,'tri'),3,te,path/file,t,n,True,d,method)
        rows.append(dict(model=m,source=d,target=t,variant=variant,probe='dense',file=file,**a))
        table(path/'scores.csv',rows)
        print('test',m,d,t,variant,a['miou'])
    for d in segA:
        for t in segA:
            score(d,t,'clean',heads[d],clean[t])
            if t==d:continue
            tr,va,_=split(d);ix=np.r_[tr,va];y=mask(d,ix,n,'tri')
            for method in ['snmf','lab']:
                z=embedding(net,t,ids(t,'test'),n,d,method)
                score(d,t,method+'_target',heads[d],z,method)
                del z
                z=embedding(net,d,ix,n,t,method)
                h=train(z,y,np.arange(len(tr)),np.arange(len(tr),len(ix)),3,path/f'{d}_{t}_{method}.json',d!='WB')
                score(d,t,method+'_source',h,clean[t])
                del z
def worker(spec):
    gpu,ms=spec
    threads=max(1,min(int(os.environ.get('LAB_DENSE_THREADS', '4')), len(os.sched_getaffinity(0))))
    torch.set_num_threads(threads)
    torch.cuda.set_device(gpu)
    print('dense worker',gpu,'CPU threads',torch.get_num_threads())
    for m in ms:
        p=out/m;p.mkdir()
        net=build(m);n=side(m)
        if 'mini' in sys.argv:
            d='D1';te=ids(d,'train')[:10];y=mask(d,te,n,'tri')
            x=embedding(net,d,te,n)
            h=tune(x,y,np.arange(6),np.arange(6,8),3,p/'grid.json',epochs=1)[0]
            for j,q in enumerate([h,Proto(x[:5],y[:5],3)]):
                print(assess(q,x[8:],y[8:],3,te[8:],p/f'check{j}',d,n,True))
            continue
        (e1 if os.environ['LAB_EXP']=='E1' else e4)(m,net,n,p)
        (p/'done').touch()
        del net;gc.collect();torch.cuda.empty_cache()
if __name__=='__main__':
    jobs=[['BloomB'],['BloomS','Red224'],['DINOv2','RedDino'],['DINOv3']] if os.environ['LAB_EXP']=='E4' else [['BloomB'],['BloomS'],['DINOv2','RedDino'],['DINOv3']]
    if os.environ['LAB_EXP']=='E4':jobs=[['DINOv3','BloomS'],['ResNet50'],['BloomB','Red224'],['DINOv2','RedDino']]
    if 'mini' in sys.argv:jobs=[['BloomS','ResNet50','Red224']]
    with ProcessPoolExecutor(len(jobs)) as pp:list(pp.map(worker,enumerate(jobs)))
