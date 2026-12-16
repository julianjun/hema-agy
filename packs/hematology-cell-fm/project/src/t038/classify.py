"""Strict source vs unlabelled adaptation, colour and MIL probes."""
from .core import *
from collections import Counter,defaultdict
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

def labels(rows):
    names,y=np.unique([a['y'] for a in rows],return_inverse=True)
    return names,y,np.array([a['g'] for a in rows])
def stats(x):
    return x.mean(0),x.std(0,unbiased=False).clamp_min(1e-6)
class Logistic:
    """Multinomial logistic regression with L2 penalty and unpenalized intercept."""
    def __init__(self,x,y,c):
        self.mu,self.sd=stats(x);z=self.standard(x)
        y=torch.as_tensor(y,device='cuda',dtype=torch.long)
        assert len(torch.unique(y))==c
        w=torch.zeros(z.shape[1],c,device='cuda',requires_grad=True)
        b=torch.zeros(c,device='cuda',requires_grad=True)
        opt=torch.optim.LBFGS([w,b],lr=1.,max_iter=120,history_size=15,line_search_fn='strong_wolfe',tolerance_change=1e-8)
        def closure():
            opt.zero_grad()
            obj=F.cross_entropy(z@w+b,y)+.5*w.square().sum()/(len(y)*CFG['C'])
            obj.backward()
            return obj
        torch.backends.cuda.matmul.allow_tf32=False
        opt.step(closure)
        self.w=w.detach();self.b=b.detach()
        self.iter=opt.state[w]['n_iter']
    def standard(self,x):return (x-self.mu)/self.sd
    def prob(self,z):return (z@self.w+self.b).softmax(1).cpu().numpy()
    def __call__(self,x):return self.prob(self.standard(x))
def parts(y,p,k):
    gt=np.eye(k,dtype=np.int16)[y]
    return np.concatenate([gt*(p==y)[:,None],gt,np.eye(k,dtype=np.int16)[p]],axis=1)
def f1(y,p,k):
    cm=np.bincount(y*k+p,minlength=k*k).reshape(k,k)
    return (2*cm.diagonal()/np.maximum(cm.sum(0)+cm.sum(1),1)).mean()
def assess(r,m,t,names,y,p,g,ci=True,slices=True):
    k=len(names)
    if ci:r.ci(m,t,'f1',parts(y,p,k),'f1',g,n=len(y))
    else:r.add(m,t,'f1',f1(y,p,k),n=len(y))
    cm=np.bincount(y*k+p,minlength=k*k).reshape(k,k)
    rec=cm.diagonal()/np.maximum(cm.sum(1),1)
    r.add(m,t,'BA',rec.mean(),n=len(y))
    if slices:
        for i,name in enumerate(names):
            r.aux.append(dict(model=m,task=t,label=name,n=cm[i].sum(),recall=rec[i],prediction_counts=' '.join(map(str,cm[i]))))
    return f1(y,p,k)
def calibrated(r,m,t,y,prob):
    conf=prob.max(1);acc=prob.argmax(1)==y
    bins=np.minimum((15*conf).astype(int),14);ece=0.
    for i in range(15):
        q=bins==i
        if not q.any():continue
        ece+=q.mean()*abs(conf[q].mean()-acc[q].mean())
        r.aux.append(dict(model=m,task=t,bin_id=i,n=q.sum(),confidence=conf[q].mean(),accuracy=acc[q].mean()))
    r.add(m,t,'ECE',ece)
    r.add(m,t,'NLL',-np.log(np.maximum(prob[np.arange(len(y)),y].astype(float),1e-30)).mean())
    r.add(m,t,'Brier',np.square(prob-np.eye(prob.shape[1])[y]).sum(1).mean())
def nearest(x,y,z):
    base=F.normalize(x).T
    return y[torch.cat([(F.normalize(b)@base).argmax(1) for b in z.split(1024)]).cpu().numpy()]
def cbr(x,probe):
    p=torch.as_tensor(probe(x).argmax(1),device=x.device)
    blocks=[x[p==i] for i in p.unique()]
    mu=torch.stack([u.mean(0) for u in blocks]).mean(0)
    valid=[u for u in blocks if len(u)>1]
    sd=probe.sd
    if len(blocks)>1 and valid:
        sd=(sum((u-u.mean(0)).square().sum(0) for u in valid)/sum(len(u)-1 for u in valid)).sqrt().clamp_min(1e-6)
    return (x-mu)/sd
def case_images(r,tag,x,ids,y,p,base=None):
    rng=np.random.default_rng(SEED)
    conditions=[p!=y,p==y] if base is None else [(p!=y)&(base==y),(p==y)&(base!=y),(p!=y)&(base!=y),(p==y)&(base==y)]
    ii=[a for mask in conditions for a in rng.permutation(np.flatnonzero(mask))[:2]]
    r.examples(tag,x,ids[ii],[f'{y[j]}>{p[j]}' if base is None else f'{y[j]}:{base[j]}>{p[j]}' for j in ii])

def cross(r,m,net):
    d={}
    for key in ('ace','cyto'):
        rr=meta(key);sel=np.array([j for j,a in enumerate(rr) if key=='ace' or a['hi']>=0])
        rows=[rr[j] for j in sel]
        if key=='cyto' and m=='bloom-518':sel=np.array([a['hi'] for a in rows])
        names,y,g=labels(rows)
        x=imgs(key,m)
        f=features(net,x,sel)
        d[key]=(rows,names,y,g,x,sel,f)
    for src,tgt in [('ace','cyto'),('cyto','ace')]:
        rows,names,y,g,_,_,f=d[src]
        tr=indices(rows,'train');te=indices(rows,'test')
        assert list(names)==list(d[tgt][1]) and len(names)==5
        z=f[tr];a=y[tr];lr=Logistic(z,a,5)
        base=lr.standard(z)
        t=src+'.within'
        prob=lr(f[te])
        assess(r,m,t,names,y[te],prob.argmax(1),g[te]);calibrated(r,m,t,y[te],prob)
        assess(r,m,t+'.1nn',names,y[te],nearest(base,a,lr.standard(f[te])),g[te])
        rows,names,y,g,x,sel,f=d[tgt];te=indices(rows,'test')
        u=np.where(names=='PNN')[0][0]
        dist=[16 if i==u else 1 for i in range(5)]
        groups=[te[y[te]==i] for i in range(5)]
        n=min(len(group)//w for group,w in zip(groups,dist))
        rng=np.random.default_rng(SEED)
        skew=np.concatenate([rng.choice(h,n*w,False) for h,w in zip(groups,dist)])
        for part,ii in [('natural',te),('heavy',skew)]:
            target=f[ii];mu,sd=stats(target)
            for mode,xx in [('source',lr.standard(target)),('tgtstd',(target-mu)/sd),('cbr',cbr(target,lr))]:
                t=f'{src}-{tgt}.{part}.{mode}';prob=lr.prob(xx)
                pred=prob.argmax(1)
                assess(r,m,t,names,y[ii],pred,g[ii]);calibrated(r,m,t,y[ii],prob)
                assess(r,m,t+'.1nn',names,y[ii],nearest(base,a,xx),g[ii])
                if mode=='source':first=pred
                elif mode=='cbr':case_images(r,m+t,x,sel[ii],y[ii],pred,first)
                np.savez(r.private/(m+t+'.npz'),index=sel[ii],y=y[ii],prob=prob)
def hsv(h,s):
    # HSV adjustment retains value. Hue is cyclic, saturation clipped.
    def transform(x):
        v=x.float()/255
        mx,k=v.max(1);mi=v.min(1).values
        gap=mx-mi
        a,b,c=v.unbind(1)
        hh=torch.where(k==0,b-c,torch.where(k==1,c-a,a-b))/gap.clamp_min(1e-6)+k*2
        hh=(hh+6*h)%6
        ss=(gap/mx.clamp_min(1e-6)*s).clamp(0,1)
        return torch.stack([mx*(1-ss*(1-((hh-i+3)%6-3).abs().sub(1).clamp(0,1))) for i in (3,5,1)],1)*255
    return transform
def mono(x):
    return (x.float()*torch.tensor([.299,.587,.114],device='cuda')[None,:,None,None]).sum(1,keepdim=True).expand(-1,3,-1,-1)
def attributes(r,m,rows,orig,gray):
    names,y,g=labels(rows);it=indices(rows,'train');ie=indices(rows,'test')
    considered=['cytoplasm_colour','granule_colour','nucleus_shape','cell_size','nuclear_cytoplasmic_ratio','cytoplasm_vacuole']
    support=set()
    for cls,kind in enumerate(names):
        tr=it[y[it]==cls];te=ie[y[ie]==cls]
        for att in rows[0]['att']:
            target=np.array([a['att'][att] for a in rows])
            freq=Counter(target[tr]);fr=np.array(sorted(freq.values(),reverse=True))/len(tr)
            eligible=len(fr)>1 and fr[1]>=.05
            if gray is not None and att not in considered:eligible=False
            key=kind+'.'+att
            r.aux.append(dict(model=m,task='support.'+key,n=len(tr),counts=json.dumps(freq,ensure_ascii=False),entropy=-(fr*np.log2(fr)).sum(),eligible=eligible))
            if not eligible:continue
            if att in considered[:2]:support.update(tr)
            cats=sorted(freq);k=len(cats)
            enc={c:j for j,c in enumerate(cats)}
            yy=np.array([enc.get(a,-1) for a in target])
            test=te[yy[te]>=0]
            if not len(test):continue
            maj=np.full(len(test),enc[freq.most_common()[0][0]])
            lr=Logistic(orig[tr],yy[tr],k)
            ps=[('majority',maj),('rgb',lr(orig[test]).argmax(1))]
            if gray is not None:
                graylr=Logistic(gray[tr],yy[tr],k)
                ps += [('rgb-gray',lr(gray[test]).argmax(1)),('gray',graylr(gray[test]).argmax(1))]
            for mode,p in ps:
                r.ci(m,key+'.'+mode,'f1',parts(yy[test],p,k),'f1',g[test],n=len(test),unseen=len(te)-len(test))
            if gray is not None:
                r.add(m,key,'rgb_minus_gray',f1(yy[test],ps[1][1],k)-f1(yy[test],ps[3][1],k))
    if gray is not None and len(support)<200:
        for att in considered[:2]:
            cats,u=np.unique([a['att'][att] for a in rows],return_inverse=True)
            cov=np.concatenate([np.eye(len(k))[v] for k,v in [np.unique([a['att'][j] for a in rows],return_inverse=True) for j in ('cell_size','nucleus_shape')]+[(names,y)]],1)
            for c,x in [('rgb',orig),('gray',gray)]:
                z=torch.cat([x,torch.as_tensor(cov,device='cuda',dtype=torch.float32)],1)
                assess(r,m,'adjusted.'+att+c,cats,u[ie],Logistic(z[it],u[it],len(cats))(z[ie]).argmax(1),g[ie])
def colour(r,m,net):
    for k in ('att','cyto'):
        rows=meta(k);names,y,g=labels(rows);tr=indices(rows,'train');te=indices(rows,'test')
        if k=='cyto':te=np.sort(np.random.default_rng(42).choice(te,5000,False))
        x=array(k)
        f=features(net,x) if k=='att' else features(net,x,tr)
        lr=Logistic(f[tr] if k=='att' else f,y[tr],len(names))
        pred=lr(f[te] if k=='att' else features(net,x,te)).argmax(1)
        ref=assess(r,m,k+'.rgb',names,y[te],pred,g[te])
        good=pred==y[te]
        for level,(h,s) in enumerate(zip(CFG['hue'],CFG['saturation']),1):
            for sign in [-1,1]:
                tag=k+f'.hsv{sign*level:+d}'
                b=features(net,x,te,hsv(sign*h,1+sign*s))
                pp=lr(b).argmax(1)
                change(r,m,tag,names,y[te],pp,g[te],ref,good)
                if level==1 and sign==1:case_images(r,m+tag,x,te,y[te],pp,pred)
        gray=features(net,x,transform=mono) if k=='att' else features(net,x,te,mono)
        pp=lr(gray[te] if k=='att' else gray).argmax(1)
        change(r,m,k+'.gray',names,y[te],pp,g[te],ref,good)
        if k=='att':attributes(r,m,rows,f,gray)
    rows=meta('cam');x=array('cam');names,y,g=labels(rows)
    tr=indices(rows,'train');a=indices(rows,'C2');b=indices(rows,'C1')
    assert (y[a]==y[b]).all() and all(rows[i]['pair']==rows[j]['pair'] for i,j in zip(a,b))
    ok=[rows[i]['verified'] for i in a];a,b=a[ok],b[ok]
    z=features(net,x);lr=Logistic(z[tr],y[tr],len(names))
    p,q=[lr(z[ix]).argmax(1) for ix in (a,b)]
    for metric,val in [('agree',p==q),('drift',1-F.cosine_similarity(z[a],z[b]).cpu().numpy())]:
        r.ci(m,'camera',metric,np.stack([val,np.ones(len(a))],1),groups=g[a],n=len(a))
    case_images(r,m+'camera',x,b,y[b],q,p)

def change(r,m,t,names,y,p,g,ref,good):
    curr=assess(r,m,t,names,y,p,g)
    r.add(m,t,'delta_f1',curr-ref)
    for k,a,b in [('lost',good,p!=y),('recovered',~good,p==y)]:
        if a.any():r.ci(m,t,k,np.stack([a&b,a],1),'mean',g,n=int(a.sum()))


class ABMIL(nn.Module):
    def __init__(self,d,c):
        super().__init__();h=CFG['mil']['hidden']
        self.gate=nn.Linear(d,h*2);self.score=nn.Linear(h,1);self.fc=nn.Linear(d,c)
    def forward(self,x,mask):
        v,u=self.gate(x).chunk(2,-1)
        a=self.score(v.tanh()*u.sigmoid()).squeeze(-1).masked_fill(~mask,-torch.inf)
        return self.fc((a.softmax(-1).unsqueeze(1)@x).squeeze(1))
def fit_mil(z,idx,y,k,tr,va,te):
    assert not (set(tr)&set(va) or set(tr)&set(te) or set(va)&set(te))
    cfg=CFG['mil'];seed();rng=np.random.default_rng(SEED)
    net=ABMIL(z.shape[1],k).cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=cfg['lr'],weight_decay=.0001)
    target=torch.as_tensor(y,device='cuda')
    best=-1;chosen=0
    def batches_of(ids):
        for j in range(0,len(ids),cfg['batch']):
            q=ids[j:j+cfg['batch']]
            ix=idx[q]
            with torch.autocast('cuda',dtype=torch.bfloat16):
                logits=net(z[ix.clamp_min(0)],ix>=0)
            yield logits.float(),target[q]
    @torch.no_grad()
    def ev(ids):
        net.eval()
        return torch.cat([l for l,_ in batches_of(ids)]).softmax(1).cpu().numpy()
    for epoch in range(1,1+cfg['epochs']):
        net.train()
        for logits,gold in batches_of(rng.permutation(tr)):
            opt.zero_grad(set_to_none=True)
            F.cross_entropy(logits,gold).backward();opt.step()
        pred=ev(va).argmax(1)
        acc=np.mean([(pred[y[va]==j]==j).mean() for j in range(k) if (y[va]==j).any()])
        if acc>best:
            state={p:v.detach().clone() for p,v in net.state_dict().items()}
            best=acc;chosen=epoch
        if epoch-chosen>=cfg['patience']:break
    net.load_state_dict(state)
    return ev(te),chosen
def auroc(y,p):
    # Stratified resampling within class, exact rank statistic with ties.
    rng=np.random.default_rng(SEED);k=p.shape[1]
    counts=np.zeros((1000,len(y)),dtype=np.int16)
    for c in range(k):
        ids=np.flatnonzero(y==c);n=len(ids)
        counts[:,ids]=rng.multinomial(n,np.full(n,1/n),size=len(counts))
    values=[]
    for c in range(k):
        _,idx=np.unique(p[:,c],return_inverse=True)
        w=np.zeros((len(counts),idx.max()+1))
        v=np.zeros_like(w)
        for j,i in enumerate(idx):
            (w if y[j]==c else v)[:,i]+=counts[:,j]
        values.append((w*(v.cumsum(1)-.5*v)).sum(1)/(w.sum(1)*v.sum(1)))
    return roc_auc_score(y,p,multi_class='ovr',average='macro'),np.mean(values,0)
def mil(r,m,net):
    for key in ('hm','bmmil'):
        rows=meta(key);x=imgs(key,m)
        if key=='hm' and m=='bloom-518':
            rows=sorted([a for a in rows if a['hi']>=0],key=lambda a:a['hi'])
        assert len(rows)==len(x)
        z=features(net,x)
        groups=defaultdict(list)
        for i,a in enumerate(rows):groups[a['g']].append(i)
        ind=list(groups.values())
        assert all(len({(rows[j]['s'],rows[j]['y']) for j in sub})==1 for sub in ind)
        patients=[rows[sub[0]] for sub in ind]
        names,y,g=labels(patients);k=len(names)
        idx=np.full((len(g),max(map(len,ind))),-1,dtype='int64')
        for i,v in enumerate(ind):idx[i,:len(v)]=v
        idx=torch.tensor(idx,device='cuda')
        if key=='hm':
            tr,va,te=[indices(patients,s) for s in ('train','val','test')]
            if not len(va):va=indices(patients,'validation')
            assert (len(tr),len(va),len(te))==(241,34,69)
            splits=[(tr,va,te)];task='Haemorasis'
        else:
            folds=np.array([a['s'] for a in patients]);task='BM-cases'
            splits=[]
            for fold in range(5):
                use=np.where(folds!=fold)[0]
                tr,va=train_test_split(use,test_size=.15,stratify=y[use],random_state=SEED)
                splits.append((tr,va,np.where(folds==fold)[0]))
        probs=[];tests=[]
        for fold,(tr,va,te) in enumerate(splits):
            pp,epoch=fit_mil(z,idx,y,k,tr,va,te)
            probs.append(pp);tests.extend(te)
            r.aux.append(dict(task=task,model=m,fold=fold+1,n_train=len(tr),n_val=len(va),n=len(te),epoch=epoch,cells=sum(len(ind[i]) for i in te),f1=f1(y[te],pp.argmax(1),k)))
        p=np.concatenate(probs);te=np.array(tests);pred=p.argmax(1)
        assess(r,m,task,names,y[te],pred,g[te])
        a,boot=auroc(y[te],p)
        r.dist(m,task,'auc',a,boot,len(te))
        np.savez(r.private/(m+task+'.npz'),y=y[te],prob=p,ids=te)
        case_images(r,m+task,x,np.array([ind[i][0] for i in te]),y[te],pred)
        log(m,task,len(te),len(rows),'total cells')
        del z

def routine(r,m,net,attributes_too=False):
    for key in ('ace','cyto','att') if attributes_too else ('ace','cyto'):
        rows=meta(key);names,y,g=labels(rows)
        tr,te=[indices(rows,s) for s in ('train','test')]
        x=array(key);t=time.monotonic()
        z=features(net,x)
        if key=='att':attributes(r,m,rows,z,None)
        else:
            p=Logistic(z[tr],y[tr],len(names))(z[te]).argmax(1)
            assess(r,m,key,names,y[te],p,g[te])
            case_images(r,m+key,x,te,y[te],p)
        r.add(m,key,'rank',rank(z[te]),n=len(te))
        log(m,key,'snapshot secs',round(time.monotonic()-t,1));del z

