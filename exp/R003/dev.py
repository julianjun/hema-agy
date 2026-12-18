"""KU-5 and WB-3 only. Device transfer cannot affect checkpoint choice."""
from dense3 import *
from class3 import linear,encode_y
def extract_rows(net,d,df,ix):
    buf=[]
    with ThreadPoolExecutor(3) as pp:
        for x in pp.map(lambda i:read_images(d,df.row.to_numpy()[ix[i:i+128]],224),range(0,len(ix),128)):
            buf.append(encode(net,torch.as_tensor(x,device='cuda')))
    return torch.cat(buf)
def dev(m,net,dest,red=False):
    dest.mkdir(exist_ok=True,parents=True)
    table={}
    d='EC' if red else 'KU'
    task='EC' if red else 'C2'
    df=meta(d)
    ix,labels=subset(task,d,df,'val')
    assert len(ix)==(15172 if red else 2344)
    names=sorted(set(df.label)) if red else sorted(FIVE)
    y=encode_y(task,df,names)[ix]
    x=extract_rows(net,d,df,ix)
    for src in (['EC'] if red else ['KU','Ra']):
        a=meta(src)
        tr,_=subset(task,src,a,'train')
        yy=encode_y(task,a,names)[tr]
        z=extract_rows(net,src,a,tr)
        head=linear(z,yy,len(names))
        p,conf,loss,margin=predictions(logits(x,head),y)
        table[src]=cm_score(y,p.astype(int),len(names))[2].mean()
        save_csv(pd.DataFrame(dict(ix=ix,y=y,pred=p,confidence=conf,loss=loss,margin=margin)),dest/f'{src}.csv.gz')
        print('dev',m,src,len(ix),table[src])
        del z,head
    run_dense(m,net,dest/'seg','red' if red else 'white',dev=True)
    for t in (['ES'] if red else ['WB3','S1']):
        df=pd.read_csv(dest/'seg'/t/'summary.csv')
        table[t]=df.loc[df.group=='all','miou'].item()
    table['score']=float(np.mean(list(table.values())))
    assert np.isfinite(table['score'])
    print('dev',m,table)
    (dest/'scores.json').write_text(json.dumps(table))
if __name__=='__main__':
    m='DINOv2'
    net=model(m)
    torch.cuda.set_per_process_memory_fraction(.34)
    dev(m,net,out)
