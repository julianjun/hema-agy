from dense3 import *
@torch.no_grad()
def batch_seg(m,net,d,heads,dest):
    dest.mkdir(parents=True,exist_ok=True)
    bank=pairs(d)
    df=meta(d)
    ix=df.reset_index().set_index('row').loc[bank['ids'],'index'].to_numpy()
    assert set(df.split.iloc[ix])=={'test'}
    n=len(ix)
    tasks=['WB','WB3'] if d=='WB' else ['ES']
    probes={}
    for t in tasks:
        state=torch.load(heads/f'{t}.pt',map_location='cuda',weights_only=True)
        probes[t]={k[5:]:v for k,v in state.items() if k.startswith('full_')}
    summary=[];layers_table=[]
    npx=512 if d=='WB' else 80
    for key in views(m in NEW):
        tic=time.monotonic()
        result=defaultdict(list)
        trace=[]
        bs=16 if d=='WB' else 64
        if key=='clean':
            reference={};baseline={};saved={}
            for t in tasks:
                for h in probes[t]:
                    baseline[t,h]=torch.empty(n,npx,npx,dtype=torch.uint8)
            raw=[]
        if key=='clean' or key.endswith('1'):
            saved[key]=np.lib.format.open_memmap(dest/f'{key}.npy','w+',dtype='uint8',shape=(n,npx,npx))
        for j in range(0,n,bs):
            ii=np.arange(j,min(j+bs,n))
            rows_=bank['ids'][ii]
            x=torch.as_tensor(pixels(d)[rows_],device='cuda')
            img=shift(x,d,ii,key)
            codes,hooks=layers(net) if j<384 and key in ['clean']+[k+'1' for k in DONORS] else ([],[])
            z=encode(net,resize(img,size(m,d)),True)
            for h in hooks:h.remove()
            if codes:trace.append(torch.stack(codes))
            if key=='clean':raw.append(z.mean((2,3)).float())
            drift_cos=1-F.cosine_similarity(z.mean((2,3)).float(),raw[j//bs])
            y=torch.as_tensor(maskfile(d)[rows_],device='cuda').long()
            for t in tasks:
                k={'WB':6,'WB3':3,'ES':2}[t]
                truth=torch.as_tensor(mapping(d,k),device='cuda')[y]
                for h,score in predict(z,probes[t]).items():
                    clean=baseline[t,h][j:j+len(ii)].cuda() if key!='clean' else None
                    cm,u,pred=counts(score,truth,True,clean)
                    if key=='clean':baseline[t,h][j:j+len(ii)]=pred.cpu()
                    if h=='linear' and t==d and key in saved:saved[key][j:j+len(ii)]=pred.cpu().numpy()
                    result[t,h].append(torch.cat([cm.double(),u.double(),drift_cos.double()[:,None]],1).cpu().numpy())
        if trace:
            a=torch.cat(trace,1)
            if key=='clean':base_trace=a
            else:layers_table.extend(dict(view=key,**r) for r in drift(base_trace,a))
        for (t,h),parts in result.items():
            a=np.concatenate(parts)
            k={'WB':6,'WB3':3,'ES':2}[t]
            cm=a[:,:k*k].astype('int64').reshape(n,k,k)
            conf,loss,den,margin,flip,dist=a[:,k*k:].T
            dice,iou,whole,_=metrics(cm)
            margin=margin/den
            if key=='clean':reference[t,h]=margin
            delta=margin-reference[t,h]
            row=dict(task=t,head=h,view=key,n=n,flip=(flip/den).mean(),margin_delta=delta.mean(),cosdist=dist.mean(),**stats(cm.sum(0)))
            summary.append(row)
            pred=pd.DataFrame(dict(ix=ix,confidence=conf/den,loss=loss/den,margin=margin,delta=delta,flip=flip/den,cosdist=dist,whole=whole))
            for c in range(k):pred[f'dice{c}']=dice[:,c]
            save_csv(pred,dest/f'{t}_{key}_{h}.csv.gz')
        print('colorseg',m,d,key,round(time.monotonic()-tic,1))
    pd.DataFrame(summary).to_csv(dest/'summary.csv',index=False)
    pd.DataFrame(layers_table).to_csv(dest/'layers.csv',index=False)
    (dest/'complete').touch()
