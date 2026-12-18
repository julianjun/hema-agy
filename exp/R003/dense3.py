"""Aligned dense grids, full-image counts and training-only head selection."""
from shift import *
from torch import nn
from sklearn.model_selection import GroupShuffleSplit
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
BIG=('BM49','BBBC')
TILE=1024
@lru_cache(None)
def maskfile(d):
    return np.load(get_base(d)/f'{d}_mask.npy','r')
@lru_cache(2)
def original_rows(d):
    return json.loads(imgfile(d).with_suffix('.json').read_text())
def original(d,i):
    r=original_rows(d)[i]
    if d=='BM49':
        from full import segload
        return segload(d,r)
    x=decode(read(r['archive'],r['file']))
    m=decode(read(r['archive'],r['mask']))
    assert x.shape==m.shape
    return x,(m[:,:,2]>127).astype('uint8')
def windows(x,y):
    h,w=y.shape
    # Disjoint fixed physical windows. Ignore reflected edge padding for both fit and score.
    for t in range(0,h,TILE):
        for l in range(0,w,TILE):
            a=x[t:t+TILE,l:l+TILE];b=y[t:t+TILE,l:l+TILE]
            dh,dw=TILE-len(a),TILE-a.shape[1]
            yield cv2.copyMakeBorder(a,0,dh,0,dw,cv2.BORDER_REFLECT_101),cv2.copyMakeBorder(b,0,dh,0,dw,cv2.BORDER_CONSTANT,value=255),t,l
def item(d,row,n):
    if d in BIG:
        x,y=original(d,row)
        return [(cv2.resize(a,(n,n),interpolation=cv2.INTER_CUBIC),b,t,l) for a,b,t,l in windows(x,y)]
    x=pixels(d)[row];y=maskfile(d)[row]
    if x.shape[0]!=n:x=cv2.resize(x,(n,n),interpolation=cv2.INTER_CUBIC)
    return [(x,y,0,0)]
def batches(d,df,ix,n,bs=16):
    # Bounded decode ahead: at most 32 parent fields.
    with ThreadPoolExecutor(4) as pp:
        buf=[]
        for start in range(0,len(ix),32):
            ids=ix[start:start+32]
            for j,tiles in zip(ids,pp.map(lambda row:item(d,row,n),df.row.to_numpy()[ids])):
                for x,y,t,l in tiles:
                    buf.append((j,x,y,t,l))
                    if len(buf)==bs:
                        yield buf
                        buf=[]
        if buf:yield buf
def mapping(d,k):
    if d=='WB':
        return np.array([0,1,2,0,0,1] if k==3 else [0,1,1,0,0,1] if k==2 else range(6))
    return np.arange(k)
def native(d):
    return {'WB':6,'RG':3,'D1':3,'D2':3}.get(d,2)
def gridtruth(y,k,g):
    return np.stack([np.stack([cv2.resize((a==j).astype('f'),(g,g),interpolation=cv2.INTER_AREA) for j in range(k)],-1) for a in y])
def extract_train(m,net,d,df,ix):
    n=size(m,d);k=native(d);g=16 if d=='ES' else 32
    count=len(ix)
    if d in BIG:
        count=sum(math.ceil(int(r.height)/TILE)*math.ceil(int(r.width)/TILE) for r in df.iloc[ix].itertuples())
    pos=0;parents=[];tic=time.monotonic()
    for batch in batches(d,df,ix,n):
        j,x,y,_,_=zip(*batch)
        a=encode(net,torch.as_tensor(np.stack(x),device='cuda'),True)
        assert a.shape[-2:]==(g,g) and a.isfinite().all()
        if not pos:
            feat=torch.empty((count,g*g,a.shape[1]),dtype=torch.float16)
            targets=torch.empty((count,g*g,k))
        feat[pos:pos+len(a)]=a.flatten(2).transpose(1,2).cpu()
        targets[pos:pos+len(a)]=torch.from_numpy(gridtruth(y,k,g)).flatten(1,2)
        parents.extend(j)
        pos+=len(a)
        if pos%2048==0:print('dense train',m,d,pos,count,round(time.monotonic()-tic,1))
    assert pos==count
    return feat,targets,np.array(parents)
def add_confusion(y,p,k):
    return torch.bincount((y.flatten().long()*k+p.flatten()),minlength=k*k).view(k,k)
def fit(x,y,ix,lr,wd,epochs,initial=None):
    torch.manual_seed(319)
    rng=np.random.default_rng(319)
    h=nn.Sequential(nn.BatchNorm2d(x.shape[-1]),nn.Conv2d(x.shape[-1],y.shape[-1],1)).cuda()
    if initial is not None:h.load_state_dict(initial)
    opt=torch.optim.AdamW(h.parameters(),lr=lr,weight_decay=wd)
    losses=[]
    for epoch in range(epochs):
        vals=[]
        order=rng.permutation(ix)
        for start in range(0,len(ix),32):
            ids=order[start:start+32]
            z=x[ids].cuda().float().transpose(1,2).unsqueeze(-1)
            t=y[ids].cuda().float()
            pred=h(z).squeeze(-1).transpose(1,2)
            loss=-(pred.log_softmax(-1)*t).sum()/t.sum().clamp_min(1)
            opt.zero_grad(set_to_none=True)
            loss.backward();opt.step()
            vals.append(loss.detach())
        losses.append(torch.stack(vals).mean().item())
    assert np.isfinite(losses).all()
    h.eval()
    bn,c=h
    w=c.weight.detach().flatten(1)
    scale=bn.weight.detach()/(bn.running_var+bn.eps).sqrt()
    b=c.bias.detach()+w@(bn.bias.detach()-scale*bn.running_mean)
    return (w*scale,b),h.state_dict(),losses
@torch.no_grad()
def validate(x,y,ix,h):
    k=y.shape[-1]
    cm=torch.zeros(k,k,device='cuda')
    for start in range(0,len(ix),32):
        ids=ix[start:start+32]
        z=F.linear(x[ids].cuda().float(),*h).argmax(-1)
        a=y[ids].cuda()
        ok=a.sum(-1)>0
        cm+=add_confusion(a.argmax(-1)[ok],z[ok],k)
    return float((cm.diag()/(cm.sum(0)+cm.sum(1)-cm.diag()).clamp_min(1)).mean())
def prototype(x,y,ix):
    w=torch.zeros((y.shape[-1],x.shape[-1]),device='cuda')
    for start in range(0,len(ix),32):
        ids=ix[start:start+32]
        w+=y[ids].cuda().flatten(0,1).T@F.normalize(x[ids].cuda().float().flatten(0,1))
    return F.normalize(w),None
def train_heads(x,y,parents,df,task,d,k,full,prior=None):
    if k!=y.shape[-1]:
        y=y@torch.eye(k)[mapping(d,k)]
    heads={};curves={}
    # E4 small ViTs reuse the same feature tiles over many probe epochs.
    # Move unchanged half-precision tiles once; labels and split logic stay on CPU.
    if os.environ.get('LAB_EXP')=='E4' and x.nbytes<7.5*2**30 and torch.cuda.mem_get_info()[0]>x.nbytes+5*2**30:
        x=x.cuda()
    if full:
        tr,va=next(GroupShuffleSplit(n_splits=1,test_size=.2,random_state=319).split(parents,groups=df.iloc[parents]['patient' if 'patient' in df else 'group']))
        best=-1
        for lr,wd in ((.001,.0001),(.003,.001)):
            h,_,loss=fit(x,y,tr,lr,wd,3)
            score=validate(x,y,va,h)
            curves[str((lr,wd))]=[score,loss]
            if score>best:best,pair=score,(lr,wd)
        ids=np.arange(len(x))
        h,state,loss=fit(x,y,ids,*pair,5)
        curves['chosen']=[pair,loss]
        heads['full_linear']=h
        heads['full_proto']=prototype(x,y,ids)
        heads['state']=state
    if task in ('WB','WB3','KRD','ES','BBBC','BM49','S4'):
        supports=json.loads(next(R.glob('E1/*freeze*/segmentation.json')).read_text())['WB' if task=='WB3' else task]
        for seed,rows_ in supports.items():
            for n in (5,20):
                ix=np.flatnonzero(np.isin(parents,rows_[:n]))
                assert len(set(parents[ix]))==n
                w=prototype(x,y,ix)
                key=f'target{n}_{seed}'
                heads[key+'_proto']=w
                heads[key+'_linear'],_,curves[key]=fit(x,y,ix,.003,.001,30)
                if prior:
                    for tag,src in prior.items():
                        key=f'{tag}_adapt{n}_{seed}'
                        heads[key+'_proto']=(F.normalize(w[0]+src['full_proto'][0]),None)
                        heads[key+'_linear'],_,curves[key]=fit(x,y,ix,.0003,.001,20,src['state'])
    return heads,curves
def metrics(cm):
    tp=np.diagonal(cm,axis1=-2,axis2=-1)
    n=cm.sum(-1)+cm.sum(-2)
    with np.errstate(invalid='ignore',divide='ignore'):
        dice=np.where(n>0,2*tp/n,np.nan)
        iou=np.where(n>0,tp/(n-tp),np.nan)
        recall=np.where(cm.sum(-1)>0,tp/cm.sum(-1),np.nan)
        a=cm[...,1:,1:].sum((-2,-1));den=cm[...,1:,:].sum((-2,-1))+cm[...,:,1:].sum((-2,-1))
        whole=np.where(den>0,2*a/den,np.nan)
    return dice,iou,whole,recall
def stats(cm):
    dice,iou,whole,recall=metrics(cm)
    return dict(fg=np.nanmean(dice[1:]),miou=np.nanmean(iou),whole=whole.item(),
        **{f'{name}{i}':v for name,arr in [('dice',dice),('iou',iou),('recall',recall)] for i,v in enumerate(arr)})
def field_stats(y,d):
    obj=np.isin(y,[1,2,5] if d=='WB' else [1,2]).astype('uint8')
    mm=cv2.moments(obj)
    size=mm['m00']
    off=math.hypot(mm['m10']/max(1,size)/y.shape[1]-.5,mm['m01']/max(1,size)/y.shape[0]-.5)
    return (size/obj.size,off,int(obj[0].any() or obj[-1].any() or obj[:,0].any() or obj[:,-1].any()),cv2.connectedComponents(obj)[0]-1)

def predict(z,heads):
    x=z.flatten(2).transpose(1,2).float()
    u=F.normalize(x,dim=-1)
    return {name:F.linear(x if h[1] is not None else u,*h).transpose(1,2).reshape(len(z),-1,*z.shape[-2:])*(1 if h[1] is not None else 10) for name,h in heads.items() if name!='state'}

@torch.no_grad()
def counts(score,truth,need_map=False,clean=None):
    n,k=score.shape[:2]
    up=F.interpolate(score,size=truth.shape[-2:],mode='bilinear',align_corners=False)
    flat=up.flatten(2)
    y=truth.flatten(1).long()
    ok=y!=255
    safe=y.masked_fill(~ok,0)
    best,p=flat.max(1)
    tp=flat.gather(1,safe[:,None]).squeeze(1)
    den=ok.sum(1).clamp_min(1)
    ce=flat.logsumexp(1)
    conf=((best-ce).exp()*ok).sum(1)
    loss=((ce-tp)*ok).sum(1)
    code=safe*k+p
    cm=torch.zeros(n,k*k,device=y.device,dtype=torch.long)
    cm.scatter_add_(1,code,ok.long())
    if need_map:
        alt=flat.scatter_(1,safe[:,None],-torch.inf).amax(1)
        margin=((tp-alt)*ok).sum(1)
        flip=((p!=clean.flatten(1))&ok).sum(1) if clean is not None else torch.zeros_like(conf)
    else:margin=flip=torch.zeros_like(conf)
    return cm,torch.stack((conf,loss,den,margin,flip),1),p.view_as(truth).byte()
def save_scores(dest,task,df,ix,k,cm,info,props):
    dest.mkdir(parents=True,exist_ok=True)
    table=[]
    base=df.iloc[ix][[v for v in ['id','group','label','patient'] if v in df]].copy()
    base['ix']=ix
    base[['area','offset','edge','objects']]=props
    for key,c in cm.items():
        a=c.reshape(-1,k,k)
        dice,iou,whole,_=metrics(a)
        conf,loss,den,margin,flip=info[key].T
        assert np.array_equal(a.sum((1,2)),den.astype(np.int64))
        with np.errstate(invalid='ignore',divide='ignore'):
            fg=np.nansum(dice[:,1:],1)/np.isfinite(dice[:,1:]).sum(1)
        t=base.assign(fg=fg,whole=whole,confidence=conf/den,loss=loss/den,margin=margin/den,flip=flip/den)
        for j in range(k):t[f'dice{j}']=dice[:,j]
        save_csv(t,dest/f'{key}.csv.gz')
        groups={'all':np.ones(len(a),bool)}
        if task in ('S1','S2','WB3'):
            mask=base.label.to_numpy()=='Basophil'
            groups.update(baso=mask,common=~mask)
        if task in ('KRD','S3'):
            off=base.offset.to_numpy()>.2
            groups.update(offcenter=off,central=~off)
        for tag,sel in groups.items():
            if not sel.any():continue
            m=a[sel].sum(0)
            table.append(dict(task=task,mode=key,group=tag,n=sel.sum(),k=k,**stats(m),cm=m.tolist()))
    np.savez_compressed(dest/'counts.npz',**cm)
    pd.DataFrame(table).to_csv(dest/'summary.csv',index=False)
    (dest/'complete').touch()
def test_clean(m,net,d,df,ix,tests,dest,dev=False):
    tic=time.monotonic()
    ids={j:i for i,j in enumerate(ix)}
    components={}
    drawings={}
    props=np.zeros((len(ix),4))
    for task,(k,h) in tests.items():
        keys=[s for s in h if s!='state']
        components[task]=({s:np.zeros((len(ix),k*k),np.int64) for s in keys},{s:np.zeros((len(ix),5)) for s in keys})
        if d not in BIG and not dev:
            p=80 if d=='ES' else 512
            drawings[task]=np.lib.format.open_memmap(dest/f'{task}_pred.npy','w+',dtype='uint8',shape=(len(ix),p,p))
    for batch in batches(d,df,ix,size(m,d),8 if d in BIG else 16):
        j,x,y,top,left=zip(*batch)
        a=encode(net,torch.as_tensor(np.stack(x),device='cuda'),True)
        idx=np.array([ids[i] for i in j])
        for q,b in zip(idx,y):
            if d not in BIG:props[q]=field_stats(b,d)
            else:props[q,0]+=(b==1).sum()
        for task,(k,h) in tests.items():
            cm,info=components[task]
            truth=torch.as_tensor(np.stack(y),device='cuda')
            if d=='WB':
                truth=torch.as_tensor(mapping(d,k),device='cuda')[truth.long()]
            for name,score in predict(a,h).items():
                c,u,p=counts(score,truth)
                np.add.at(cm[name],idx,c.cpu().numpy())
                np.add.at(info[name],idx,u.cpu().numpy())
                if task in drawings and name in ('full_linear','zero_linear'):
                    drawings[task][idx]=p.cpu().numpy()
        if d in BIG and idx[-1]%100==0:print('test fields',d,idx[-1])
    if d in BIG:
        props[:,0]/=(df.iloc[ix].width.astype(int)*df.iloc[ix].height.astype(int)).to_numpy()
        props[:,1:]=np.nan
    for task,(k,h) in tests.items():
        cm,info=components[task]
        if d in BIG:
            expected=(df.iloc[ix].width.astype(int)*df.iloc[ix].height.astype(int)).to_numpy()
            for v in cm.values():assert np.array_equal(v.sum(1),expected)
        save_scores(dest/task,task,df,ix,k,cm,info,props)
    print('evaluated',m,d,list(tests),len(ix),round(time.monotonic()-tic,1))
def crossheads(src,tgt,tag):
    h={'zero_'+key[5:]:v for key,v in src.items() if key.startswith('full_')}
    for key,v in tgt.items():
        if key.startswith('target'):h[key]=v
        if key.startswith(tag+'_'):h[key[len(tag)+1:]]=v
    return h
def run_dense(m,net,dest,part='white',dev=False,extra=False):
    dest.mkdir(exist_ok=True,parents=True)
    def cache(d,task=None):
        df=meta(d)
        ix=np.flatnonzero(split(task or d,d,df)==('source' if task=='S4' else 'train'))
        return df,extract_train(m,net,d,df,ix)
    def train(data,df,task,d,k,full=True,prior=None):
        if dev:
            x,y,parents=data
            if k!=y.shape[-1]:y=y@torch.eye(k)[mapping(d,k)]
            return {'full_proto':prototype(x,y,np.arange(len(x)))}
        h,curves=train_heads(*data,df,'dev' if dev else task,d,k,full,prior)
        (dest/f'{task}_curves.json').write_text(json.dumps(curves))
        if not dev:torch.save(h,dest/f'{task}.pt')
        return h
    def test(d,df,tests,task=None):
        ix=np.flatnonzero(split(task or d,d,df)==('val' if dev else 'test'))
        if dev:
            tests={s:(k,{key:v for key,v in h.items() if key.endswith('_proto')}) for s,(k,h) in tests.items()}
        test_clean(m,net,d,df,ix,tests,dest,dev)
    if part=='white':
        rg,data=cache('RG')
        s1=train(data,rg,'S1','RG',3)
        del data
        priors={'S1':s1}
        if not dev:
            d1,u=cache('D1');d2,v=cache('D2')
            both=(torch.cat([u[0],v[0]]),torch.cat([u[1],v[1]]),np.r_[u[2],v[2]+len(d1)])
            priors['S2']=train(both,pd.concat([d1,d2],ignore_index=True),'S2','D1',3)
            del u,v,both
        wb,data=cache('WB')
        t=train(data,wb,'WB3','WB',3,prior=priors)
        tests={'WB3':(3,t)}
        if not dev:
            six=train(data,wb,'WB','WB',6)
            s3=train(data,wb,'S3','WB',2)
            tests['WB']=(6,six)
        del data
        for tag,h in priors.items():tests[tag]=(3,crossheads(h,t,tag))
        # Exclude adapted heads from the within-domain table.
        tests['WB3']=(3,{z:v for z,v in t.items() if not z.startswith('S')})
        test('WB',wb,tests)
        if not dev:
            kr,data=cache('KRD')
            t=train(data,kr,'KRD','KRD',2,prior={'S3':s3})
            test('KRD',kr,{'KRD':(2,{z:v for z,v in t.items() if not z.startswith('S')}),'S3':(2,crossheads(s3,t,'S3'))})
    elif part=='red':
        df,data=cache('ES')
        h=train(data,df,'ES','ES',2)
        test('ES',df,{'ES':(2,h)})
        del data
        if not dev and not extra:
            _,data=cache('ES','S4')
            src=train(data,df,'device123','ES',2)
            del data
            ii=np.flatnonzero(split('S4','ES',df)=='train')
            data=extract_train(m,net,'ES',df,ii)
            t=train(data,df,'S4','ES',2,False,{'S4':src})
            test('ES',df,{'S4':(2,crossheads(src,t,'S4'))},'S4')
    else:
        df,data=cache(part)
        h=train(data,df,part,part,2)
        del data
        test(part,df,{part:(2,h)})
    (dest/'complete').touch()
