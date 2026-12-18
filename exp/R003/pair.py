from color import *
from sklearn.model_selection import StratifiedShuffleSplit
from PIL import Image
def index():
    df=pd.read_csv('runs/_dedup/elsafty-rbc/classification.tsv',sep='\t')
    test=df[df.split=='test']
    strata=test.slide*10+test.class_id
    _,ix=next(StratifiedShuffleSplit(n_splits=1,test_size=5000,random_state=319).split(strata,strata))
    assert set(strata.iloc[ix])==set(strata)
    return {'Ace8':choose('Ace8','test'),'KU':choose('KU','test'),'WB':choose('WB','test'),
            'EC':sorted(test.index[ix].tolist()),'ES':pd.read_csv('runs/_dedup/elsafty-rbc/segmentation_25k.tsv',sep='\t').query("split=='test'").index.tolist()}
def run():
    limit(3.25)
    ids=index()
    assert list(map(len,ids.values()))==[5133,5765,3098,5000,5000]
    rng=np.random.default_rng(319)
    torch.manual_seed(319)
    path=next(Path('runs/R003/E2').glob('*bank*/ready')).parent
    donors={}
    for d in DONORS:
        df=pd.read_csv(path/f'{d}.csv').query('ok==1')
        donors[d]=(df.row.to_numpy(),df.to_numpy()[:,-6:].reshape(-1,3,2))
    pics=defaultdict(list)
    red=next(Path('runs/R003/E1').glob('*red/ready')).parent
    for d,ii in ids.items():
        x=np.load(red/f'{d}.npy','r') if d in ['ES','EC'] else old_pixels(d)
        ws=[];ok=[];info=[]
        targets={}
        for name,(rows,w) in donors.items():
            sel=rng.integers(len(rows),size=len(ii))
            targets[name]=w[sel].astype('f')
            np.save(out/f'{d}_{name}_row.npy',rows[sel])
        for j in range(0,len(ii),16):
            a=x[ii[j:j+16]]
            w,v=basis(a)
            ws.append(w.cpu().numpy());ok.extend(v.tolist())
            original=torch.as_tensor(a,device='cuda').permute(0,3,1,2)
            for name,b in targets.items():
                donor=torch.as_tensor(b[j:j+16],device='cuda')
                for alpha in ([0.,.5,1.] if name=='D1' else [.5,1.]):
                    y,stats=transfer(original,w,donor,alpha)
                    info.extend([i,name,alpha,*t] for i,t in zip(ii[j:j+16],stats.tolist()))
                    if alpha==1. and j==0:
                        for orig,img in list(zip(a,y.permute(0,2,3,1).cpu().numpy()))[:(4 if d=='ES' else 5)]:
                            pics[name].append(np.hstack([cv2.resize(z,(112,112)) for z in (orig,img)]))
            if j%1024==0:print(d,j)
        np.savez(out/f'{d}.npz',ids=ii,w=np.concatenate(ws),ok=ok,**targets)
        df=pd.DataFrame(info,columns='row donor alpha residual clip mae'.split())
        df.to_csv(out/f'{d}.csv.gz',index=False)
        print(d,'failed',len(ii)-sum(ok),'self',df[df.alpha==0].mae.describe())
    for k,p in pics.items():
        assert len(p)==24
        Image.fromarray(np.vstack([np.hstack(p[j:j+4]) for j in range(0,24,4)])).save(out/f'{k}.jpg',quality=95)
    (out/'ready').touch()
if __name__=='__main__':run()
