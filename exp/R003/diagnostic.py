"""Predefined, paired image and patch samples for frozen representation diagnostics."""
from dense3 import *
from sklearn.metrics import r2_score
from sklearn.cluster import MiniBatchKMeans
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from class3 import linear
def attributes(base,dest,source=True):
    dest.mkdir(exist_ok=True,parents=True)
    df=meta('WB')
    feat=features(base,'WB')
    rows=[];pred=[]
    for cell,g in df.groupby('label'):
        tr=g.index[g.split=='train'].to_numpy()
        te=g.index[g.split=='test'].to_numpy()
        for k in ('cytoplasm_colour','granule_colour','nucleus_shape','chromatin_density'):
            v=df[k].fillna('missing')
            names=sorted(set(v.iloc[tr]))
            majority=v.iloc[tr].mode().iloc[0]
            y=v.iloc[te].to_numpy()
            r=dict(cell=cell,attribute=k,train=len(tr),test=len(te),train_counts=json.dumps(dict(Counter(v.iloc[tr]))),test_counts=json.dumps(dict(Counter(y))),baseline=(y==majority).mean(),accuracy=np.nan,macro=np.nan)
            if len(names)>1:
                code={l:i for i,l in enumerate(names)}
                head=linear(feat[tr],v.iloc[tr].map(code).to_numpy(),len(names))
                p=logits(feat[te],head).argmax(-1).cpu().numpy()
                vals=np.array(names)[p]
                from sklearn.metrics import f1_score
                r.update(accuracy=(y==vals).mean(),macro=f1_score(y,vals,average='macro',zero_division=0))
                pred.extend(zip(te,[cell]*len(te),[k]*len(te),y,vals))
            else:r['status']='NA (constant train label)'
            rows.append(r)
    pd.DataFrame(rows).to_csv(dest/'attributes.csv',index=False)
    save_csv(pd.DataFrame(pred,columns=['ix','cell','attribute','truth','prediction']),dest/'attributes.csv.gz')
    if source:
        data={}
        for d in ['KU','Ace8','HR','Cyto','CD','MDS']:
            df=meta(d)
            data[d]=(features(base,d),df,df.label.map(mature))
        res=[];details=[]
        for cell in FIVE:
            sides={}
            for side in ['train','test']:
                sets=[]
                for d,(x,df,v) in data.items():
                    ix=np.flatnonzero((df.split==side)&(v==cell))
                    sets.append(ix)
                n=min(map(len,sets))
                assert n>0
                rng=np.random.default_rng(319)
                ids=[rng.choice(ix,n,replace=False) for ix in sets]
                sides[side]=torch.cat([data[d][0][ix] for d,ix in zip(data,ids)]),np.repeat(np.arange(6),n),np.concatenate(ids)
            x,y,_=sides['train']
            z,t,i=sides['test']
            h=linear(x,y,6)
            p=logits(z,h).argmax(1).cpu().numpy()
            names=np.array(list(data))
            details.extend(zip([cell]*len(i),i,names[t],names[p]))
            res.append(dict(cell=cell,train_per_source=len(y)//6,test_per_source=len(t)//6,accuracy=(p==t).mean()))
        pd.DataFrame(res).to_csv(dest/'source.csv',index=False)
        save_csv(pd.DataFrame(details,columns=['cell','ix','source','prediction']),dest/'source.csv.gz')
    (dest/'complete').touch()
def appearance(x,idx):
    # NCHW float RGB. All features computed independently in the chosen raw patches.
    b,c,h,_=x.shape
    s=h//32
    a=x.unfold(2,s,s).unfold(3,s,s).permute(0,2,3,1,4,5).reshape(b,1024,3,s,s)
    a=a[torch.arange(b,device=x.device)[:,None],idx].flatten(0,1)/255.
    mean=a.mean((2,3))
    hist=F.one_hot((a*7.999).long(),8).float().mean((2,3)).flatten(1)
    g=(a*a.new_tensor([.299,.587,.114])[None,:,None,None]).sum(1)
    dy,dx=torch.gradient(g,dim=(1,2))
    ang=((torch.atan2(dy,dx)%math.pi)*9/math.pi).long().clamp(max=8)
    hog=(F.one_hot(ang,9)*torch.hypot(dy,dx)[...,None]).mean((1,2))
    f=torch.arange(s,device=x.device)
    cos=torch.cos(math.pi*(f+.5)*f[:4,None]/s)
    dct=(cos@g@cos.T).flatten(1)
    center=g[:,1:-1,1:-1]
    val=sum((g.roll((i,j),(1,2))[:,1:-1,1:-1]>center).long() for i in (-1,0,1) for j in (-1,0,1) if i or j)
    lbp=F.one_hot(val,9).float().mean((1,2))
    return torch.cat([mean,hist,hog,dct,lbp],1)
def tap(net):
    """Use the actual Q,K after optional rotary embedding in the last block."""
    from timm.layers.pos_embed_sincos import apply_rot_embed_cat
    store={}
    def hook(mod,args,kwargs):
        x=args[0]
        n,h=mod.num_heads,x.shape[1]
        q,k,v=mod.qkv(x).reshape(len(x),h,3,n,-1).permute(2,0,3,1,4).unbind(0)
        if hasattr(mod,'q_norm'):q,k=mod.q_norm(q),mod.k_norm(k)
        rope=kwargs.get('rope',args[1] if len(args)>1 else None)
        if rope is not None:
            j=mod.num_prefix_tokens
            def rotate(p):return torch.cat([p[:,:,:j],apply_rot_embed_cat(p[:,:,j:],rope,half=getattr(mod,'rotate_half',False))],2).type_as(v)
            q,k=rotate(q),rotate(k)
        store['qk']=q,k
    return store,net.blocks[-1].attn.register_forward_pre_hook(hook,with_kwargs=True)
def attn(store,g):
    q,k=store['qk']
    cnt=g*g
    q=torch.cat([q[:,:,:1],q[:,:,-cnt:]],2)
    k=k[:,:,-cnt:]
    scale=q.shape[-1]**-.5
    maps=((q@k.transpose(-2,-1)).float()*scale).softmax(-1).mean(1)
    cls=maps[:,0]
    coords=torch.cartesian_prod(*([torch.arange(g,device=q.device).float()]*2))
    distance=(maps[:,1:]*torch.cdist(coords,coords)).sum(2).mean(1)
    return cls,distance
def effective(a):
    s=torch.linalg.svdvals(a.float())
    p=s/s.sum()
    return float(torch.exp(-(p*p.clamp_min(1e-20).log()).sum())),len(s)
def fit_appearance(train,test,dest):
    x,y,c=train
    z,t,q=test
    scaler=StandardScaler()
    x=scaler.fit_transform(x)
    z=scaler.transform(z)
    pred=Ridge(alpha=1.,solver='cholesky').fit(x,y).predict(z)
    s=r2_score(t,pred,multioutput='raw_values')
    result={k:float(np.mean(v)) for k,v in zip(['rgb','hist','hog','dct','lbp'],np.split(s,[3,27,36,52]))}
    net=nn.Linear(x.shape[1],2).cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=.002)
    a,b=torch.tensor(x,device='cuda'),torch.tensor(c,device='cuda')
    for _ in range(200):
        loss=(net(a).sigmoid()-b).square().mean()
        opt.zero_grad(set_to_none=True);loss.backward();opt.step()
    xy=net(torch.tensor(z,device='cuda')).sigmoid().detach().cpu().numpy()
    result['coordinate']=r2_score(q,xy)
    km=MiniBatchKMeans(32,random_state=319,n_init=3,batch_size=1024).fit(x)
    clusters=km.predict(z)
    hist=np.zeros((32,64))
    cells=(q*8).astype(int)
    np.add.at(hist,(clusters,cells[:,0]*8+cells[:,1]),1)
    prob=hist/hist.sum(1,keepdims=True).clip(1)
    ent=-(prob*np.log(prob.clip(1e-9))).sum(1)/math.log(64)
    result['spatial_entropy']=np.average(ent,weights=hist.sum(1))
    np.savez_compressed(dest/'readout.npz',target=t,pred=pred,coordinates=q,decoded=xy,clusters=clusters,hist=hist,entropy=ent)
    return result
def probe(m,net,d,dense,dest):
    torch.manual_seed(319)
    dest.mkdir(exist_ok=True,parents=True)
    df=meta(d)
    n=size(m,d)
    rng=np.random.default_rng(319)
    data={}
    report=[]
    att=[]
    bins=np.zeros((10,2))
    clsbuf=[];pbuf=[];layersbuf=[];cos=[]
    head=torch.load(dense/f'{d}.pt',map_location='cuda',weights_only=True)['full_linear']
    xy=np.stack(np.meshgrid(np.arange(32),np.arange(32)),-1).reshape(-1,2)
    for side_ in ('train','test'):
        ids=np.flatnonzero(df.split==side_)
        ix=rng.choice(ids,min(384,len(ids)),replace=False)
        xx=[];yy=[];coords=[]
        for j in range(0,len(ix),8):
            q=ix[j:j+8]
            b=len(q)
            rows_=df.row.to_numpy()[q]
            rgb=torch.as_tensor(read_images(d,rows_,n),device='cuda')
            vit=hasattr(net,'blocks')
            if side_=='test' and vit:
                store,handle=tap(net)
                codes,hooks=layers(net)
            z=encode(net,rgb,True)
            if side_=='test' and vit:
                handle.remove()
                for h in hooks:h.remove()
                layersbuf.append(torch.stack(codes).cpu())
                last=net.norm(codes[-1])
                clsbuf.append(last.cpu())
                maps,distance=attn(store,32)
                a=maps.cpu().numpy()
                att.append(a)
                target=torch.as_tensor(maskfile(d)[rows_],device='cuda')
                score=F.linear(z.float().flatten(2).transpose(1,2),*head).transpose(1,2).reshape(b,-1,32,32)
                error=(F.interpolate(score,512,mode='bilinear').argmax(1)!=target)
                errors=F.avg_pool2d(error.float(),16,16).flatten(1).cpu().numpy()
                for l,indices in enumerate(np.array_split(a.argsort(1),10,axis=1)):
                    vals=np.take_along_axis(errors,indices,axis=1)
                    bins[l]+=[vals.sum(),vals.size]
                cos.extend(F.cosine_similarity(z.flatten(2).float(),last[:,:,None],dim=1).mean(1).tolist())
                ent=(-(maps*maps.clamp_min(1e-12).log()).sum(1)).tolist()
                top=maps.topk(103).values.sum(1).tolist()
            ids_patch=rng.integers(1024,size=(b,64))
            x=z.flatten(2).transpose(1,2)[torch.arange(b)[:,None],ids_patch].float()
            xx.append(x.flatten(0,1).cpu().numpy())
            yy.append(appearance(rgb.permute(0,3,1,2).float(),ids_patch).cpu().numpy())
            coords.append((xy[ids_patch].reshape(-1,2)+.5)/32)
            if side_=='test':
                pbuf.append(x[:,0].cpu())
                pos=rng.integers(0,17,size=(b,2))
                patch=n//32
                crop=torch.stack([im[t*patch:(t+16)*patch,l*patch:(l+16)*patch] for im,(t,l) in zip(rgb,pos)])
                f=encode(net,crop,True)
                match=(F.normalize(f.flatten(2).float(),dim=1).transpose(1,2)@F.normalize(z.flatten(2).float(),dim=1)).argmax(-1).cpu().numpy()
                for r,((t,l),p) in enumerate(zip(pos,match)):
                    expected=np.arange(1024).reshape(32,32)[t:t+16,l:l+16].flatten()
                    common=len(set(expected)&set(p))
                    row=dict(ix=q[r],match=(expected==p).mean(),region_iou=common/len(set(expected)|set(p)),top=t,left=l)
                    if vit:row.update(entropy=ent[r],concentration=top[r],distance=distance[r].item(),cosine=cos[-b+r])
                    report.append(row)
        data[side_]=np.vstack(xx),np.vstack(yy),np.vstack(coords).astype('f')
    result=fit_appearance(data['train'],data['test'],dest)
    for tag,values in [('patch',pbuf),('cls',clsbuf)]:
        if values:
            erank,mx=effective(torch.cat(values).cuda())
            result[tag+'_rank']=erank
            result[tag+'_rank_fraction']=erank/mx
    if att:
        np.save(dest/'attention.npy',np.vstack(att))
        np.save(dest/'layers.npy',torch.cat(layersbuf,1).numpy())
        pd.DataFrame(dict(decile=range(1,11),error=bins[:,0]/bins[:,1],n=bins[:,1])).to_csv(dest/'deciles.csv',index=False)
    tab=pd.DataFrame(report)
    tab.to_csv(dest/'images.csv.gz',index=False)
    result.update(tab.drop(columns=['ix','top','left']).mean().to_dict())
    print(m,d,result)
    (dest/'stats.json').write_text(json.dumps(result))
    (dest/'complete').touch()
