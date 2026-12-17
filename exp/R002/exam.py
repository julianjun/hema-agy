"""R002 evaluation. All parent indices and final probes come from R001."""
from common import *
import pandas as pd,zipfile,traceback
import classify,dense,domain,matrix,measure,finger
from objectives import backbone,attention
from stain import limit
import types
from concurrent.futures import ProcessPoolExecutor,ThreadPoolExecutor
from threadpoolctl import threadpool_limits
oldmodels=['DINOv2','BloomS','RedDino','DINOv3']
def load(m,checkpoint='-'):
    if checkpoint!='-':
        net=backbone()
        net.load_state_dict(torch.load(checkpoint,map_location='cpu',weights_only=True),strict=True)
        return net.eval()
    if m=='DINOv2':return backbone()
    net=build(m)
    if m=='BloomS':
        for b in net.blocks:b.attn.forward=types.MethodType(attention,b.attn)
    return net
def attrs(net,path):
    z=zipfile.ZipFile(root/'wbcatt_plus/raw/wbcattplus-main.zip')
    df=pd.read_csv(z.open(next(k for k in z.namelist() if k.endswith('pbc_attr_v1_ccrop_all.csv'))),keep_default_na=False).set_index('img_name')
    rows=meta('WB')
    df=df.loc[[Path(r['file']).name for r in rows]]
    assert len(df)==10292 and all(a.lower()==r['label'].lower() for a,r in zip(df.label,rows))
    tr,va,te=[ids('WB',s) for s in ['train','val','test']]
    assert list(map(len,[tr,va,te]))==[6165,1028,3099]
    x=norm(np.concatenate([encode(net,change_size(get('WB',b),224)).cpu().numpy() for b in batches(np.arange(len(df)),96)]))
    np.save(path/'wb_cls.npy',x)
    summary=[]
    for key in ['cytoplasm_colour','granule_colour','nucleus_shape','chromatin_density','granularity']:
        names=sorted(set(df[key]))
        y=np.array([names.index(a) for a in df[key]])
        groups=['all']+(sorted(set(df.label)) if key=='cytoplasm_colour' else [])
        for g in groups:
            train,query=(tr,te) if g=='all' else (tr[df.label.values[tr]==g],te[df.label.values[te]==g])
            if len(set(y[train]))>1:
                clf=LogisticRegression(max_iter=1000,C=1).fit(x[train],y[train])
                p=np.zeros((len(query),len(names)))
                p[:,clf.classes_]=clf.predict_proba(x[query])
            else:p=np.eye(len(names))[np.repeat(y[train[0]],len(query))]
            s=scores(path/'attr',key+'_'+g,names,query,y[query],p)
            summary.append(dict(task=key,group=g,classes=len(set(y[train])),**s))
            if key=='cytoplasm_colour' and g=='all':
                for cell in groups[1:]:
                    sel=df.label.values[te]==cell
                    summary.append(dict(task=key+'_global',group=cell,classes=len(set(y[train])),**classmetrics(y[te][sel],p[sel])[0]))
    table(path/'attributes.csv',summary)
@torch.no_grad()
def geometry(net,path,m):
    # 1,890 class-balanced training images, and 512 WB test images, fixed for all models.
    samp=pd.read_csv(next(R.glob('E3/*-probes/six_manifest.csv')))
    samp=samp[samp.split=='train']
    assert len(samp)==1890
    arrays={}
    records=[]
    for k,sets in [('six',[(d,sub['index'].values) for d,sub in samp.groupby('dataset')]),
                   ('WB',[('WB',np.random.default_rng(214).choice(ids('WB','test'),512,replace=False))])]:
        feats=[];region=[]
        for d,ix in sets:
            for b in batches(ix,16):
                x=change_size(get(d,b),224 if k=='six' else side(m))
                x=(x.permute(0,3,1,2)/255-torch.tensor([.485,.456,.406],device='cuda')[None,:,None,None])/torch.tensor([.229,.224,.225],device='cuda')[None,:,None,None]
                with torch.autocast('cuda',dtype=torch.float16):f=net.forward_features(x)
                if isinstance(f,dict):c,p=f['x_norm_clstoken'],f['x_norm_patchtokens']
                else:c,p=f[:,0],f[:,net.num_prefix_tokens:]
                c,p=c.float(),p.float()
                feats.append(c.cpu().numpy())
                size=p.norm(dim=-1)
                u=F.normalize(p,dim=-1)
                cos=(u*F.normalize(c,dim=1)[:,None]).sum(2).mean(1)
                if k=='WB':
                    mask=dense.mask(d,b,side(m),'tri')
                    n=round(p.shape[1]**.5)
                    labels=F.interpolate(F.one_hot(mask.long(),3).permute(0,3,1,2).cuda().float(),(n,n),mode='area').flatten(2).argmax(1)
                    groups=F.one_hot(labels,3).float()
                    count=groups.sum(1)
                    s=groups.mT@u
                    pairs=count[:,:,None]*count[:,None,:]
                    mat=(s@s.mT-torch.diag_embed(count))/(pairs-torch.diag_embed(count)).clamp_min(1)
                    mat[(pairs-torch.diag_embed(count))==0]=torch.nan
                    region.append(mat.cpu().numpy())
                norm_ratio=size.amax(1)/size.median(1).values
                for j,i in enumerate(b):
                    row=dict(pool=k,dataset=d,index=i,cos=float(cos[j]),max_median=float(norm_ratio[j]),max_min=float(size[j].max()/size[j].min()))
                    if k=='WB':
                        row.update(nuc=region[-1][j,2,2],cyto=region[-1][j,2,1],bg=region[-1][j,2,0])
                    records.append(row)
        f=np.concatenate(feats)
        assert f.shape[1]==384 and np.isfinite(f).all()
        sigma=np.linalg.svd(f-f.mean(0),compute_uv=False)
        p=sigma/sigma.sum()
        arrays[k+'_cls']=f
        arrays[k+'_spectrum']=sigma
        arrays[k+'_rank']=np.exp(-(p*np.log(p.clip(1e-20))).sum())
        if region:arrays['region']=np.concatenate(region)
    np.savez(path/'geometry.npz',**arrays)
    pd.DataFrame(records).to_csv(path/'geometry.csv',index=False)
def dev(net,pool,path):
    rows={}
    for d in ['BMC','Ace','KU']:
        info=meta(d)
        labels=sorted(set(r['label'] for r in info))
        y=np.array([labels.index(r['label']) for r in info])
        tr,va=[ids(d,s,lambda r:d!='BMC' or r['id'] not in {'160681','38855'}) for s in ('train','val')]
        a,b=[norm(features(net,d,idx)) for idx in (tr,va)]
        clf=LogisticRegression(max_iter=1000,C=1.).fit(a,y[tr])
        for key,p in [('linear',clf.predict_proba(b)),('1nn',knn(a,y[tr],b,1,len(labels)))]:
            rows[d+'_'+key]=float(scores(path,d+'_'+key,labels,va,y[va],p)['macro_f1'])
        print('val',d,len(tr),len(va),rows)
    for d in ['D2','WB']:
        tr=ids(d,'train')
        va=ids(d,'val') if d=='WB' else np.load(pool/'D2_dev.npy')
        tr=np.setdiff1d(tr,va)
        assert len(va)==(1028 if d=='WB' else 21)
        w=torch.zeros(3,384,device='cuda')
        for b in batches(tr,16):
            z=F.normalize(encode(net,change_size(get(d,b),448),True).float(),dim=1)
            masks=dense.mask(d,b,448,'tri')
            area=F.interpolate(F.one_hot(masks.long(),3).permute(0,3,1,2).cuda().float(),(32,32),mode='area')
            w+=torch.einsum('bkhw,bchw->kc',area,z)
        proto=dense.Proto.__new__(dense.Proto)
        torch.nn.Module.__init__(proto)
        proto.w=F.normalize(w,dim=1)
        z=dense.embedding(net,d,va,448)
        rows[d]=dense.assess(proto,z,dense.mask(d,va,448,'tri'),3,va,path/d,d,448)['miou']
    rows['score']=.5*np.mean([rows[d+'_linear'] for d in ('BMC','Ace','KU')])+.5*np.mean([rows[d] for d in ('WB','D2')])
    assert all(np.isfinite(v) for v in rows.values())
    (path/'val.json').write_text(json.dumps(rows))
    print('val done',rows)

def extract(net,path):
    # Save one normalized-index map per dataset. Matrix and classification use
    # different subsets of the same RGB rows, always join on R001 row IDs.
    for d in dict.fromkeys(classify.datasets+six+devices+domain.low):
        ix=classify.allowed(d) if d in classify.datasets else matrix.data(d)[0]
        z=features(net,d,ix)
        assert len(ix)==len(z) and np.isfinite(z).all()
        np.save(path/f'{d}.npy',z)
        np.save(path/f'{d}_ids.npy',ix)
        print('extracted',d,len(ix))
def read_features(d,ix=None):
    a=np.load(out.parent/'extract'/f'{d}.npy','r')
    if ix is not None:
        order=np.load(out.parent/'extract'/f'{d}_ids.npy')
        j=np.searchsorted(order,ix)
        assert np.array_equal(order[j],ix)
        a=a[j]
    return norm(a)
def cpu_knn(tx,ty,x,k,n):
    t=torch.from_numpy(norm(tx))
    y=torch.as_tensor(ty)
    scores=[]
    for b in batches(x,256):
        j=(torch.from_numpy(norm(b))@t.T).topk(k,1).indices
        scores.append(F.one_hot(y[j].long(),n).float().mean(1).numpy())
    return np.concatenate(scores)
def cls(job):
    d,m=job
    classify.knn=cpu_knn
    classify.embedding=lambda d,m:read_features(d)
    classify.one((d,m,-1))
def transfer_clean(job):
    d,m=job
    idx,labels,y,tr,va,te,train=matrix.data(d)
    x=read_features(d,idx)
    log=[];summary=[]
    path=out/('matrix_'+d)
    path.mkdir()
    def run(source,target,names,ti,qy,b,query,ty,train,clf):
        for tool,prob in [('linear',clf.predict_proba(b[query])),('1nn',cpu_knn(x[train],ty[train],b[query],1,len(names)))]:
            row=scores(path,target+'__clean__'+tool,names,ti[query],qy[query],prob)
            summary.append(dict(model=m,source=source,target=target,variant='clean',probe=tool,**row))
    head=model_fit(x,y,tr,va,log,'clean',Cs=(.1,1.,10.))
    if len(train)!=len(tr):head=LogisticRegression(C=head.C,max_iter=1000).fit(x[train],y[train])
    for t in [d]+domain.assigned(d):
        ti,names,ty,_,_,query,_=matrix.data(t)
        assert labels==names
        run(d,t,names,ti,ty,read_features(t,ti),query,y,train,head)
    if d=='Ra':
        names=['lymphocyte','neutrophil']
        rows=[meta(d)[i] for i in idx]
        _,y2,a,v,ta=partition(rows,'five',[r['five'] in names for r in rows])
        tb=np.flatnonzero([r['split']=='testb' for r in rows])
        head=model_fit(x,y2,a,v,log,'two')
        train2=np.r_[a,v]
        head.fit(x[train2],y2[train2])
        for t,q in [('TestA',ta),('TestB',tb)]:run('Ra2',t,names,idx,y2,x,q,y2,train2,head)
    table(path/'scores.csv',summary);table(path/'fit.csv',log)
def cpu(m,workers):
    with ProcessPoolExecutor(workers) as pp:
        jobs=[pp.submit(fn,(d,m)) for fn,ds in [(cls,classify.datasets),(transfer_clean,six+devices)] for d in ds]
        for j in jobs:j.result()
    assert len(list(out.glob('*/results.csv')))==12
    assert len(list(out.glob('matrix_*/scores.csv')))==10

def hue(net,path,m):
    for d in ['Ace','KU']:
        tr,te=ids(d,'train'),ids(d,'test')
        names=sorted({r['label'] for r in meta(d)})
        y=np.array([names.index(r['label']) for r in meta(d)])
        a=features(net,d,tr)
        clf=LogisticRegression(C=1.,max_iter=1000).fit(norm(a),y[tr])
        rows=[]
        for name,fn in [('clean',None),('90',lambda z,b:finger.TF.adjust_hue(z.permute(0,3,1,2),.25).permute(0,2,3,1))]:
            p=clf.predict_proba(norm(features(net,d,te,fn)))
            rows.append(dict(dataset=d,view=name,**scores(path,d+'_'+name,names,te,y[te],p)))
        table(path/(d+'.csv'),rows)
    finger.out=path
    finger.domain('six',{m:net})

def execute(task,m,checkpoint,pool):
    if task=='cpu':cpu(m,8);return
    limit(1.8 if task=="mini" else 12.5)
    torch.set_num_threads(4)
    net=load(m,checkpoint)
    if task=='extra':
        attrs(net,out)
        geometry(net,out,m)
    elif task=='dev':dev(net,pool,out)
    elif task=='extract':extract(net,out)
    elif task=='dense':
        dense.e4(m,net,448,out)
        assert len(pd.read_csv(out/'scores.csv'))==119
    elif task=='hue':hue(net,out,m)
    elif task.startswith('shift'):
        measure.build=lambda name:net
        measure.views=['clean','recon','D1_1.0','Raabin_1.0','AML_1.0','all_1.8','jitter_2.0','gray','solar']
        measure.main(0,m,task[5:])
    elif task=='mini':
        # Development rows only, verify ID joins and the segmentation path.
        z=zipfile.ZipFile(root/"wbcatt_plus/raw/wbcattplus-main.zip")
        df=pd.read_csv(z.open(next(k for k in z.namelist() if k.endswith("pbc_attr_v1_ccrop_all.csv"))),keep_default_na=False).set_index("img_name")
        df=df.loc[[Path(r["file"]).name for r in meta("WB")]]
        print("labels",Counter(zip(df.label,[r["label"] for r in meta("WB")])))
        torch.cuda.set_device(-1)
        for d in six+devices+domain.low:
            ix=matrix.data(d)[0]
            assert np.all(ix[1:]>ix[:-1])
            if d in classify.datasets:assert not len(np.setdiff1d(ix,classify.allowed(d)))
        b=ids('D2','train')[:8]
        x=dense.embedding(net,'D2',b,448)
        y=dense.mask('D2',b,448,'tri')
        h=dense.tune(x,y,np.arange(5),np.arange(5,7),3,out/'test.json',1,[(.001,.0001)])[0]
        print(dense.assess(h,x[7:],y[7:],3,b[7:],out/'mini','D2',448))
    else:raise ValueError(task)
if __name__=='__main__':
    task,m,ck,pool=sys.argv[1:]
    execute(task,m,ck,Path(pool))
    (out/'complete').touch()
