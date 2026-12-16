"""Layer- and readout-matched segmentation, centre and bounding-box probes."""
from .core import *
from collections import defaultdict, Counter
from sklearn.model_selection import KFold
CONF=CFG['dense']
def readmask(k,sel):
    a=torch.as_tensor(array(k+'-mask')[sel],device='cuda')
    if k=='att':
        a[a==5]=255;a[(a==3)|(a==4)]=0
    return a
def center_target(rows,side):
    a=np.zeros((len(rows),1,side,side),np.float32)
    for i,r in enumerate(rows):
        for l,t,rr,b,_ in r['box']:
            x=int(np.clip((l+rr)*side/2,0,side-1));y=int(np.clip((t+b)*side/2,0,side-1))
            a[i,0,y,x]=1.
    return torch.tensor(a,device='cuda')
def split(k,rows,fold=0):
    if k=='krd':
        return krdsplit(rows,fold)
    tr=indices(rows,'train');te=indices(rows,'test')
    if k=='att':return tr,indices(rows,'val'),te
    groups=sorted({rows[i]['g'] for i in tr})
    va=set(np.random.default_rng(SEED).permutation(groups)[:round(len(groups)*.15)])
    v=np.array([rows[i]['g'] in va for i in tr])
    return tr[~v],tr[v],te
def krdsplit(rows,fold):
    tr,te=list(KFold(n_splits=5,shuffle=True,random_state=SEED).split(np.arange(len(rows))))[fold]
    tr=np.random.default_rng(SEED).permutation(tr);n=round(len(tr)*.15)
    return tr[n:],tr[:n],te

@torch.no_grad()
def patches(net,x,layers,idx=None,intervention=None):
    total=len(x) if idx is None else len(idx);side=x.shape[1]//14
    shape=(total,side,side,net.embed_dim)
    # On large grids cache in host RAM. No feature is read from another experiment.
    device='cpu' if np.prod(shape)*len(layers)*2>10_000_000_000 else 'cuda'
    buf={i:torch.empty(shape,device=device,dtype=torch.float16) for i in layers}
    cls=[];j=0;started=time.monotonic()
    with torch.autocast('cuda',dtype=torch.bfloat16):
        for v in batches(x,idx):
            a=net.prepare_tokens_with_masks(v)
            if intervention:a=torch.cat((a,torch.zeros_like(a[:,:1])),1)
            for i,blk in enumerate(net.blocks,1):
                a=blk(a)
                if i in buf:
                    z=net.norm(a[:,:1+side*side])
                    buf[i][j:j+len(a)].copy_(z[:,1:].reshape(len(a),side,side,-1))
                    if i==12:cls.append(z[:,0].float().clone())
            j+=len(a)
    log('patches',total,side,'layers',layers,device,round(time.monotonic()-started,2))
    return buf,torch.cat(cls) if cls else None

def makehead(w,k,kind):
    count=3 if k in ('att','bm') else 2
    if kind=='linear':return nn.Conv2d(w,count,1)
    n=CONF['width'];kernel=1 if kind=='mlp' else 3
    return nn.Sequential(nn.Conv2d(w,n,kernel,padding=kernel//2),nn.GELU(),nn.Conv2d(n,count,kernel,padding=kernel//2))
def gather(x,ii):return x[ii].to('cuda',non_blocking=True).permute(0,3,1,2).bfloat16()
def fit(x,k,rows,tr,heads):
    seed()
    nets={h:makehead(x.shape[-1],k,h).to('cuda',memory_format=torch.channels_last) for h in heads}
    optim=torch.optim.AdamW([p for m in nets.values() for p in m.parameters()],lr=CONF['lr'],weight_decay=.0001)
    side=x.shape[1];n=3 if k=='att' else 2
    mm=readmask(k,tr)
    target=torch.cat([F.adaptive_avg_pool2d((mm[:,None]==j).float(),side) for j in range(n)],1)
    del mm
    if k=='bm':cent=center_target([rows[i] for i in tr],side)
    rng=np.random.default_rng(SEED);bs=CONF['batch']
    for epoch in range(CONF['epochs']):
        order=rng.permutation(len(tr))
        for i in range(0,len(order),bs):
            ii=order[i:i+bs];v=gather(x,tr[ii])
            optim.zero_grad(set_to_none=True)
            loss=0
            for net in nets.values():
                with torch.autocast('cuda',dtype=torch.bfloat16):
                    z=net(v).float()
                loss=loss-(target[ii]*z[:,:n].log_softmax(1)).sum(1).mean()
                if k=='bm':
                    loss=loss+F.binary_cross_entropy_with_logits(z[:,2:],cent[ii],pos_weight=z.new_tensor([8.0]))
            loss.backward();optim.step()
    return nets
@torch.no_grad()
def predict(net,x,ii,n):
    seg=[];heat=[]
    for block in range(0,len(ii),96):
        v=gather(x,ii[block:block+96])
        with torch.autocast('cuda',dtype=torch.bfloat16):
            y=net(v).float()
        seg.append(F.interpolate(y[:,:n],size=(224,224),mode='bilinear',align_corners=False).argmax(1).byte())
        if y.shape[1]>n:heat.append(y[:,n].sigmoid())
    return torch.cat(seg),torch.cat(heat).cpu().numpy() if heat else None
def counts(gt,pr,n):
    good=gt!=255
    parts=[]
    for c in range(n):
        a,b=gt==c,(pr==c)&good
        parts.append(torch.stack([(a&b).sum((1,2)),a.sum((1,2)),b.sum((1,2))],1))
    return torch.stack(parts,-1).flatten(1).cpu().numpy()
def describe_seg(r,name,key,cm,groups,labels):
    r.ci(name,key,'mIoU',cm,'iou',groups,n=len(cm))
    a,b,c=np.split(cm.sum(0),3)
    for j,l in enumerate(labels):
        r.aux.append(dict(model=name,task=key,label=l,IoU=a[j]/max(1,b[j]+c[j]-a[j]),target_pixels=b[j],pred_pixels=c[j]))
    q=cm[:,len(labels)+1:2*len(labels)].sum(1)
    for l,use in [('small_area',q<=np.median(q)),('large_area',q>np.median(q))]:
        if use.any():r.aux.append(dict(model=name,task=key,label=l,n=use.sum(),mIoU=float(measure(cm[use].sum(0),'iou'))))

def maskcases(r,key,base,ii,gt,pred,cm):
    vals=measure(cm,'iou');order=np.argsort(vals);rows=[]
    for j in (order[0],order[len(order)//2],order[-1]):
        x=base[ii[j]][:,:,::-1].copy();cells=[x]
        for v in (gt[j],pred[j]):
            v=v.cpu().numpy()
            out=x.copy()
            for i,c in [(1,(0,255,0)),(2,(0,200,255))]:
                contours=cv2.findContours((v==i).astype('uint8'),cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)[0]
                cv2.drawContours(out,contours,-1,c,1)
            cells.append(out)
        rows.append(np.hstack(cells))
    cv2.imwrite(str(r.private/(clean_name(key)+'.jpg')),np.vstack(rows))
def peaks(a):
    # Local peaks, sorted from high to low; map grid centres to the unpadded frame.
    y,x=np.where(a>=cv2.dilate(a,np.ones((3,3),np.uint8)))
    z=a[y,x];order=np.argsort(-z,kind='stable')
    return np.stack([(x[order]+.5)/a.shape[1],(y[order]+.5)/a.shape[0],z[order]],1)
def predicted_boxes(pred,mask):
    n,lab,stats,_=cv2.connectedComponentsWithStats(mask,8)
    out=[]
    for k in range(1,n):
        x,y,w,h,area=stats[k]
        ind=np.flatnonzero(lab[(pred[:,1]*224).astype(int),(pred[:,0]*224).astype(int)]==k)
        if len(ind)==1:
            out.append([x/224,y/224,(x+w)/224,(y+h)/224,pred[ind[0],2]])
        elif len(ind)>1:
            v,u=np.where(lab[y:y+h,x:x+w]==k);u+=x;v+=y
            nearest=((u[:,None]+.5-pred[ind,0]*224)**2+(v[:,None]+.5-pred[ind,1]*224)**2).argmin(1)
            for j,l in enumerate(ind):
                on=nearest==j
                if on.any():out.append([u[on].min()/224,v[on].min()/224,(u[on].max()+1)/224,(v[on].max()+1)/224,pred[l,2]])
    return np.asarray(out).reshape(-1,5)
def match(pred,gt,box=False):
    used=np.zeros(len(gt),bool);hit=np.zeros(len(pred),bool);score=np.zeros(len(gt))-1
    if not len(gt) or not len(pred):return hit,score
    if box:
        p=pred[:,None];g=gt[None]
        inter=np.maximum(0,np.minimum(p[:,:,2:4],g[:,:,2:4])-np.maximum(p[:,:,:2],g[:,:,:2])).prod(-1)
        iou=inter/np.maximum(1e-10,(p[:,:,2:4]-p[:,:,:2]).prod(-1)+(g[:,:,2:4]-g[:,:,:2]).prod(-1)-inter)
        dist=np.where(iou>=.5,1-iou,np.inf)
    else:
        xy=pred[:,None,:2]
        inside=((xy>=gt[None,:,:2])&(xy<=gt[None,:,2:4])).all(-1)
        dist=np.where(inside,((xy-(gt[None,:,:2]+gt[None,:,2:4])/2)**2).sum(-1),np.inf)
    for i in np.flatnonzero(np.isfinite(dist).any(1)):
        d=dist[i];d[used]=np.inf
        j=d.argmin()
        if np.isfinite(d[j]):hit[i]=used[j]=True;score[j]=pred[i,-1]
    return hit,score

def select_threshold(heat,rows):
    ss=np.zeros((len(CONF['thresholds']),3));tt=np.array(CONF['thresholds'])
    for a,b in zip(heat,rows):
        p=peaks(a);gt=np.array(b['box']).reshape(-1,5)
        h,_=match(p,gt);above=(p[:,-1,None]>=tt)
        ss[:,0]+=above[h].sum(0);ss[:,1]+=above.sum(0);ss[:,2]+=len(gt)
    return float(tt[np.argmax(2*ss[:,0]/np.maximum(ss[:,1]+ss[:,2],1))])
def ap(r,m,key,metric,results,ngt,gr):
    scores,hit,who=np.concatenate(results,0).T if sum(map(len,results)) else np.zeros((3,0))
    p=np.argsort(-scores,kind='stable');hit=hit[p];who=who[p].astype(int)
    # Noninterpolated average precision, ties grouped at a shared threshold.
    ends=np.r_[np.flatnonzero(np.diff(scores[p])!=0),len(p)-1] if len(p) else np.array([],int)
    ids,inv=np.unique(gr,return_inverse=True)
    nums=np.bincount(inv,weights=ngt)
    def batch(w):
        a=w[:,inv[who]]
        tp=np.cumsum(a*hit[None],1)[:,ends]
        seen=np.cumsum(a,1)[:,ends]
        inc=np.diff(tp,axis=1,prepend=0)
        return ((tp/np.maximum(seen,1))*inc).sum(1)/np.maximum(w@nums,1)
    val=batch(np.ones((1,len(ids))))[0]
    rng=np.random.default_rng(SEED)
    boots=np.concatenate([batch(rng.multinomial(len(ids),np.full(len(ids),1/len(ids)),size=20)) for _ in range(50)])
    r.dist(m,key,metric,val,boots,len(ids),n=sum(ngt))
def detect(r,m,key,rows,heat,mask,thr,dobox=True,center_only_ap=False):
    rec=[];allgt=[];center=[];boxes=[];raw=[];gr=[]
    for i,(a,h) in enumerate(zip(rows,heat)):
        pred=peaks(h);g=np.array(a['box']).reshape(-1,5)
        hit,score=match(pred,g);gr.append(a['g']);allgt.append(len(g))
        center.append(np.stack([pred[:,-1],hit,np.full(len(pred),i)],1))
        if dobox:
            b=predicted_boxes(pred,mask[i])
            b=b[np.argsort(-b[:,-1])]
            hbox,_=match(b,g,True)
            boxes.append(np.stack([b[:,-1],hbox,np.full(len(b),i)],1))
        rec.append([(score>=thr).sum(),len(g),(pred[:,-1]>=thr).sum()])
        raw.extend([(bb[-1],(bb[2]-bb[0])*(bb[3]-bb[1]),len(g),u>=thr) for u,bb in zip(score,g)])
    rec=np.asarray(rec)
    r.ci(m,key,'recall',rec[:,:2],groups=gr,n=sum(allgt),threshold=thr)
    r.add(m,key,'detections',rec[:,2].sum(),threshold=thr)
    if dobox or center_only_ap:
        ap(r,m,key,'centerAP',center,allgt,gr)
    if dobox:
        ap(r,m,key,'AP50',boxes,allgt,gr)
    code,area,density,correct=np.asarray(raw).T
    slices=[(f'class{int(c)}',code==c) for c in sorted(set(code))]
    for tag,v in [('area',area),('crowding',density)]:
        slices.extend([(tag+'-low',v<=np.median(v)),(tag+'-high',v>np.median(v))])
    for name,use in slices:
        if use.any():r.aux.append(dict(model=m,task=key,label=name,n=int(use.sum()),recall=float(correct[use].mean())))
def runprobe(r,name,net,k,allheads=False,full=False,shift=None):
    rows=meta(k);x=imgs(k,name);layers=CONF['layers'] if allheads else [12]
    heads=CONF['heads'] if allheads else ['linear']
    n=3 if k=='att' else 2
    ylabels=['background','cytoplasm','nucleus'] if n==3 else ['background','foreground']
    targets={}
    if allheads:
        for t in {'att':['raabin','ssl1','ssl2'],'bm':['allocate','univali']}.get(k,[]):
            ext=meta(t)
            src={v for a in rows if a['s']=='train' for v in (a['px'],a.get('h')) if v}
            good=[i for i,a in enumerate(ext) if not ({a['px'],a.get('h')} & src)]
            targets[t]=([ext[i] for i in good],good,patches(net,imgs(t,name),layers,good)[0])
    buf,cls=patches(net,x,layers)
    if k=='bm' and not allheads and shift is None:
        te=indices(rows,'test')
        p=buf[12][te].reshape(len(te),-1,net.embed_dim).float()
        r.add(name,'bm','rank',rank(cls[te]))
        pib(r,name,'bm',cls[te],p,[rows[i] for i in te],readmask('bm',te))
        del p
    for l in layers:
        z=buf.pop(l)
        oof=defaultdict(list)
        for fold in range(5 if k=='krd' else 1):
            tr,va,te=split(k,rows,fold)
            if k=='att' and shift is not None:te=shift['att-test']
            nets=fit(z,k,rows,tr,heads)
            mask=readmask(k,te)
            for h,head in nets.items():
                task=k+f'.{l}.{h}';pr,hm=predict(head,z,te,n)
                cm=counts(mask,pr,n)
                if k=='krd':oof[h].append(cm)
                else:describe_seg(r,name,task,cm,[rows[j]['g'] for j in te],ylabels)
                if h=='linear' and l==12 and fold==0:maskcases(r,name+task,x,te,mask,pr,cm)
                if k=='bm':
                    _,vh=predict(head,z,va,n)
                    thr=select_threshold(vh,[rows[j] for j in va])
                    detect(r,name,task,[rows[j] for j in te],hm,pr.cpu().numpy(),thr,dobox=full or allheads)
                    if not (full or allheads):
                        cg=[];den=[]
                        for j,(a,b) in enumerate(zip(hm,te)):
                            pp=peaks(a);gt=np.asarray(rows[b]['box'])
                            hit,_=match(pp,gt);cg.append(np.stack([pp[:,-1],hit,np.full(len(hit),j)],1));den.append(len(gt))
                        ap(r,name,task,'centerAP',cg,den,[rows[j]['g'] for j in te])
                for target,(rr,idx,bb) in targets.items():
                    et=target+f'.{l}.{h}';out,ec=predict(head,bb[l],np.arange(len(rr)),n)
                    if k=='bm':detect(r,name,et,rr,ec,None,thr,dobox=False)
                    else:
                        cm2=counts(readmask(target,idx),out,n)
                        describe_seg(r,name,et,cm2,[a['g'] for a in rr],ylabels)
                if shift is not None and shift['neurons']:
                    ids=[rows[i] for i in te]
                    with Intervention(net,shift['neurons']):
                        other,cl=patches(net,x,[12],te,True)
                    z2=other[12];after=name+'_shift'
                    p2,h2=predict(head,z2,np.arange(len(te)),n)
                    describe_seg(r,after,task,counts(mask,p2,n),[a['g'] for a in ids],ylabels)
                    if k=='bm':detect(r,after,task,ids,h2,None,thr,False,center_only_ap=True)
                    del z2,other
        for h,cs in oof.items():
            describe_seg(r,name,k+f'.{l}.{h}',np.concatenate(cs),None,ylabels)
        del z
    r.flush()
def pib(r,name,key,cls,p,rows,mask):
    side=math.isqrt(p.shape[1])
    sc=F.cosine_similarity(p,cls[:,None],dim=-1);loc=sc.argmax(1)
    q=((loc%side+.5)*224/side).long();t=((loc//side+.5)*224/side).long()
    fg=(mask>0)&(mask!=255)
    inm=fg[torch.arange(len(loc),device='cuda'),t,q].cpu().numpy()
    ids=[a['g'] for a in rows]
    if key=='bm':
        inb=[any(l<=(x+.5)/224<=rr and u<=(y+.5)/224<=b for l,u,rr,b,_ in a['box']) for x,y,a in zip(q.tolist(),t.tolist(),rows)]
    else:
        across=fg.any(1);down=fg.any(2)
        inside=lambda v,ix:(ix>=v.int().argmax(1))&(ix<224-v.flip(1).int().argmax(1))
        inb=(inside(across,q)&inside(down,t)).cpu().numpy()
    for tag,val in [('pib',inb),('inmask',inm)]:
        r.ci(name,key,tag,np.stack([val,np.ones(len(ids))],1),groups=ids,n=len(ids))
    r.add(name,key,'fg_area',fg.float().mean())
    return sc


class Intervention:
    def __init__(self,net,neurons):
        self.net=net;self.neurons=neurons;self.hooks=[]
    def __enter__(self):
        for i,idx in self.neurons.items():
            def move(module,args,output,indices=idx):
                vals=output[:,:,indices].amax(1)
                output[:,:,indices]=0
                output[:,-1,indices]=vals
                return output
            self.hooks.append(self.net.blocks[i].mlp.act.register_forward_hook(move))
    def __exit__(self,*args):
        for h in self.hooks:h.remove()

@torch.no_grad()
def calibrate(net,x,ii):
    levels=[]
    with torch.autocast('cuda',dtype=torch.bfloat16):
        for a in batches(x,ii,batch=64):
            z=net.prepare_tokens_with_masks(a);v=[]
            for blk in net.blocks:
                z=blk(z);v.append(z[:,1:].float().norm(dim=-1))
            levels.append(torch.stack(v,1))
        norms=torch.cat(levels);u=norms[:,-1]
        ratio=float(u.max()/u.median())
        threshold=u.mean()+3*u.std()
        out=u>threshold
        if ratio<=3 or not out.any():return {},ratio,-1,int(out.sum())
        # First layer crossing the same relative maximum/median criterion.
        top=next(i for i in range(12) if norms[:,i].max()>3*norms[:,i].median())
        accum=torch.zeros(top+1,net.embed_dim*4,device='cuda');pos=0
        for a in batches(x,ii,batch=32):
            z=net.prepare_tokens_with_masks(a)
            mask=out[pos:pos+len(a)].float()
            weights=mask/mask.sum(1,keepdim=True).clamp_min(1)
            for i in range(top+1):
                blk=net.blocks[i]
                def collect(module,args,act):
                    accum[i].add_((act[:,1:].float()*weights[:,:,None]).sum((0,1)))
                h=blk.mlp.act.register_forward_hook(collect)
                z=blk(z);h.remove()
            pos+=len(a)
        inds=accum.flatten().topk(CFG['mechanism']['topk']).indices
        selected=defaultdict(list)
        for idx in inds.tolist():
            layer,col=divmod(idx,accum.shape[1]);selected[layer].append(col)
        return dict(selected),ratio,top+1,int(out.sum())

@torch.no_grad()
def inspect_tokens(r,m,net,key,ii,neurons):
    allrows=meta(key);rows=[allrows[i] for i in ii]
    x=array(key);mask=readmask(key,ii)
    cls=[];post=[];raw=[]
    with Intervention(net,neurons),torch.autocast('cuda',dtype=torch.bfloat16):
        for a in batches(x,ii,batch=64):
            z=net.prepare_tokens_with_masks(a)
            if neurons:z=torch.cat([z,torch.zeros_like(z[:,:1])],1)
            for blk in net.blocks:z=blk(z)
            pre=z[:,1:257].float()
            raw.append(pre.norm(dim=-1));h=net.norm(z[:,:257])
            post.append(h[:,1:].half());cls.append(h[:,0].float().clone())
    p=torch.cat(post).float();cls=torch.cat(cls)
    sc=pib(r,m,key,cls,p,rows,mask)
    r.add(m,key,'rank',rank(cls),n=len(rows),rank_limit=min(cls.shape))
    r.add(m,key,'patchrank',rank(p.mean(1)),n=len(rows),rank_limit=min(cls.shape))
    if key=='att':
        mm=torch.as_tensor(array('att-mask')[ii],device='cuda')
        regions={'fg':(mm==1)|(mm==2),'RBC':mm==4,'background':mm==0}
    else:regions={'fg':mask==1,'unlabelled':mask==0}
    fracs={tag:F.avg_pool2d(v.float().unsqueeze(1),14,14).flatten(1) for tag,v in regions.items()}
    top=torch.zeros_like(sc).scatter_(1,sc.topk(26,1).indices,1.)
    for kind,norms in [('raw',torch.cat(raw)),('normalized',p.norm(dim=-1))]:
        t=key+'.'+kind
        r.add(m,t,'p99',norms.quantile(.99));r.add(m,t,'max',norms.max())
        for tag,hot in [('relative',norms>norms.mean()+3*norms.std()),('150',norms>150),('top10',top>0)]:
            r.add(m,t,tag+'_rate',hot.float().mean(),n=int(hot.sum()))
            if hot.any():
                for reg,area in fracs.items():
                    if area.sum()>0:
                        frac=area[hot].mean()
                        r.aux.append(dict(task=t,model=m,rule=tag,region=reg,frac=float(frac),baseline=float(area.mean()),enrichment=float(frac/area.mean())))
    np.savez(r.private/(m+key+'.npz'),indices=ii,norm=torch.cat(raw).cpu().numpy(),scores=sc.cpu().numpy())
    sel=np.argsort(torch.cat(raw).amax(1).cpu().numpy())[[0,len(ii)//2,-1]]
    vis=[]
    for j in sel:
        maps=[x[ii[j]][:,:,::-1].copy()]
        for heat in [torch.cat(raw)[j],sc[j]]:
            arr=heat.reshape(16,16).cpu().numpy()
            v=cv2.normalize(arr,None,0,255,cv2.NORM_MINMAX).astype('uint8')
            maps.append(cv2.addWeighted(maps[0],.6,cv2.applyColorMap(cv2.resize(v,(224,224)),cv2.COLORMAP_JET),.4,0))
        vis.append(np.hstack(maps))
    cv2.imwrite(str(r.private/(m+key+'-heat.jpg')),np.vstack(vis))

def mechanism(r,m,net):
    at=meta('att');rng=np.random.default_rng(SEED)
    cal=np.sort(rng.choice(indices(at,'val'),500,False));test=np.sort(rng.choice(indices(at,'test'),2000,False))
    neurons,ratio,top,num=calibrate(net,array('att'),cal)
    r.add(m,'calibration','max_median',ratio,count=num,top_layer=top,neurons=sum(map(len,neurons.values())))
    log(m,'calibration',ratio,top,num)
    save(OUT/(m+'-neurons.json'),neurons)
    for k,ii in [('att',test),('bm',indices(meta('bm'),'test'))]:
        inspect_tokens(r,m,net,k,ii,{})
        if neurons:
            inspect_tokens(r,m+'_shift',net,k,ii,neurons)
            runprobe(r,m,net,k,shift={'neurons':neurons,'att-test':test})
    te=indices(meta('cyto'),'test')
    z,p=features(net,array('cyto'),te,mean=True)
    for metric,f in [('rank',z),('patchrank',p)]:r.add(m,'cyto',metric,rank(f),n=len(z),rank_limit=min(f.shape))

