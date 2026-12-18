"""Task dictionaries, nested supports and training-only partitions."""
from catalog import *
from sklearn.model_selection import StratifiedGroupKFold
SEEDS=(319,320,321)
CROSS={
'C1':('BCCD','TXL',1987),'C2':('Ra','KU',4898),'C3':('AML','Ace8',3098),'C4':('Ace8','HR',3127),'C5':('KU','Cyto',6511),'C6':('Ace8','CD',805),'C7':('Bench','KU',5019),'C8':('Cyto','HR',4807),'C9':('BMC','MDS',5825),'C10':('H_100X_C1','L_100X_C2',1243),'C11':('H_100X_C1','H_40X_C1',1895),'C12':('EC','EC',34647)}
INTRA='KU Ace8 HR Cyto MDS EC'.split()+['IDB'+str(i) for i in range(5)]
CLS=list(dict.fromkeys(['KU','Ace8','EC','WB','IDB']+[d for a,b,_ in CROSS.values() for d in [a,b]]))
SEG='WB KRD ES BBBC BM49 RG D1 D2'.split()
def meta(d):
    if d=="IDB":return pd.read_parquet(next(R.glob("E1/*freeze*/IDB.parquet")))
    return pd.read_parquet(next(R.glob("E1/*index*/locked")).parent/f'{d}.parquet')
def label(t,s):
    if t in ['C2','C3','C4','C5']:return mature(s)
    if t=='C7':
        return dict(zip(['Segmented Neutrophil','Band Neutrophil','Lymphocyte','Monocyte','Eosinophil','Basophil','Metamyelocyte','Myelocyte','Blast'],'SNE BNE LY MO EO BA MMY MY BL'.split())).get(s,s if s in 'SNE BNE LY MO EO BA MMY MY BL'.split() else '')
    if t=='C8':
        return {'MBL':'myeloblast','LyB':'lymphoblast','Er':'normoblast','Myeloblast':'myeloblast','Lymphoblast':'lymphoblast','Normoblast':'normoblast'}.get(s,mature(s))
    if t=='C9':
        groups={'NGS':['Segmented neutrophil'],'NGB':['Band neutrophil'],'MMZ':['Neutrophilic metamyelocyte','Eosinophilic metamyelocyte'],'MYB':['Neutrophilic myelocyte','Eosinophilic myelocyte'],'PMO':['Promyelocyte'],'EOS':['Segmented eosinophil','Band eosinophil'],'BAS':['Segmented basophil'],'MON':['Monocyte'],'LYT':['Mature lymphocyte'],'PLM':['Plasma cell'],'EBO':['PEB','Early erythroblast','Intermediate erythroblast','Late erythroblast','Proerythroblast']}
        return next((k for k,v in groups.items() if s==k or s in v),'')
    return s
def split(t,d,df):
    if t in ('C12','S4'):return np.where(df.camera!=4,'source',np.where(df.patient.isin([10,12]),'train','test'))
    if d=='IDB':return np.where(df.fold==int(t[-1]),'test','train')
    return df.split.to_numpy()
def subset(t,d,df,key):
    y=df.label.map(lambda a:label(t,a))
    ix=np.flatnonzero((split(t,d,df)==key)&(y!=''))
    return ix,y.iloc[ix].to_numpy()
def draw(df,ix,y,seed,n=20):
    rng=np.random.default_rng(seed)
    picks=[]
    for k in sorted(set(y)):
        order=rng.permutation(ix[y==k])
        g=df.iloc[order]['patient' if 'patient' in df else 'group']
        j=g.groupby(g).cumcount().to_numpy().argsort(kind='stable')
        picks.append(order[j[:n]].tolist())
    return picks
def inner(df,ix,y):
    g=df.iloc[ix]['patient' if 'patient' in df else 'group'].to_numpy()
    for a,b in StratifiedGroupKFold(min(5,len(set(g))),shuffle=True,random_state=319).split(ix,y,g):
        if len(set(y[a]))==len(set(y)):return ix[a].tolist(),ix[b].tolist()
    raise ValueError("missing class")
def freeze():
    frames={k:meta(k) for k in set(CLS+SEG)}
    results={}
    for t in INTRA+list(CROSS):
        d='IDB' if t.startswith('IDB') else t
        src,tgt,n=CROSS.get(t,(d,d,None))
        s=frames[src];a=frames[tgt]
        tr,y=subset(t,src,s,'source' if t=='C12' else 'train')
        te,z=subset(t,tgt,a,'test')
        support,ys=subset(t,tgt,a,'train')
        print(t,src,tgt,len(tr),len(te),Counter(y),Counter(z))
        assert n is None or n==len(te)
        assert set(y)==set(z) and not set(s.parent.iloc[tr])&set(a.parent.iloc[te])
        if t in ('C10','C11'):assert not set(s.group.iloc[tr])&set(a.group.iloc[te])
        freq=Counter(y)
        groups={k:name for name,part in zip(['Head','Medium','Tail'],np.array_split(sorted(freq,key=lambda k:(-freq[k],k)),3)) for k in part}
        task=dict(src=src,tgt=tgt,classes=sorted(freq),tier=groups)
        if t not in ('C10','C11'):
            assert set(ys)==set(y),(t,set(y)-set(ys))
            task['supports']={seed:draw(a,support,ys,seed) for seed in SEEDS}
            task['inner']=inner(a,support,ys)
            print('  support',list(map(len,task['supports'][319])))
        results[t]=task
    (out/'classification.json').write_text(json.dumps(results))
    masks=np.load(get_base('WB')/'WB_mask.npy','r')
    seg={}
    for t in SEG[:5]+['S4']:
        d='ES' if t=='S4' else t
        df=frames[d]
        tr=np.flatnonzero(split(t,d,df)=='train')
        seg[t]={}
        for seed in SEEDS:
            rng=np.random.default_rng(seed)
            for _ in range(1000):
                take=draw(df,tr,np.zeros(len(tr)),int(rng.integers(2**31)))[0]
                if len(set(df.group.iloc[take]))!=20:continue
                if d!='WB' or len(np.unique(masks[df.row.iloc[take[:5]].to_numpy()]))==6:break
            else:raise ValueError(t)
            seg[t][seed]=take
        print(t,'supports',seg[t][319])
    (out/'segmentation.json').write_text(json.dumps(seg))
    (out/'locked').touch()
if __name__=='__main__':freeze()
