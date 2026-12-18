"""Lock protocol views by cache row, never derive a split from predictions."""
from data import *
import pandas as pd
from pool import old,folder
import xml.etree.ElementTree as ET
R=Path("runs/R003")
red=next(R.glob("E1/*red/ready")).parent
def get_base(d):
    if d in ('ES','EC'):return red
    if d in ('TXL','BCCD','CD','IDB'):return next(R.glob("E1/*index*/locked")).parent
    if '_C' in d:return next(Path("runs/R001").glob(f'E*/*crop*/{d}.ok')).parent
    return folder(d)
def imgfile(d):
    return get_base(d)/f'{d}.npy'
def boxdata(d):
    tx=d=='TXL'
    res=[]
    if tx:
        g={r['id']:r for r in group('Ace8').values()}
        parents={r['parent']:g[r['id']] for r in old('Ace8') if r['id'] in g}
    names=['WBC','RBC','Platelets']
    images=np.lib.format.open_memmap(out/f'{d}.npy','w+',dtype='uint8',shape=(('TXL'==d and 1987 or 4886),224,224,3)) if not tx else None
    if tx:
        images=np.lib.format.open_memmap(out/f'{d}.npy','w+',dtype='uint8',shape=(1987+4453+708,224,224,3))
    for r in rows('txl-pbc' if tx else 'bccd'):
        a,n=r[1:3]
        if tx and r[7] not in parents:continue
        x=decode(read(a,n))
        h,w=x.shape[:2]
        boxes=[]
        if tx:
            g=parents[r[7]]
            r[3]=g['split']
            lines=read(a,n.replace('/images/','/labels/').replace('.png','.txt')).decode().splitlines()
            for label,cx,cy,bw,bh in sorted(set(tuple(s.split()) for s in lines if s.strip())):
                boxes.append((names[int(label)],float(cx)*w,float(cy)*h,float(bw)*w,float(bh)*h))
        else:
            r[3]='train'
            tree=ET.fromstring(read(a,n.replace('/JPEGImages/','/Annotations/').replace('.jpg','.xml')))
            for tag in tree.findall('object'):
                l,t,u,v=[int(tag.findtext('bndbox/'+key)) for key in ('xmin','ymin','xmax','ymax')]
                if u<=l or v<=t:continue
                boxes.append((tag.findtext('name'),(l+u)/2,(t+v)/2,u-l,v-t))
        for j,(label,cx,cy,bw,bh) in enumerate(boxes):
            side=round(1.3*max(bw,bh))
            l,t=round(cx-side/2),round(cy-side/2)
            patch=cv2.copyMakeBorder(x[max(0,t):t+side,max(0,l):l+side],max(0,-t),max(0,t+side-h),max(0,-l),max(0,l+side-w),cv2.BORDER_REPLICATE)
            assert patch.shape[:2]==(side,side)
            images[len(res)]=cv2.resize(patch,(224,224),interpolation=cv2.INTER_CUBIC)
            res.append(dict(id=r[0]+'_'+str(j),split=r[3],label=label,group=g['group'] if tx else r[7],parent=r[7],file=n,bbox=[l,t,l+side,t+side],area=bw*bh,edge=int(min(l,t,w-l-side,h-t-side)<0),offset=float(np.hypot(cx/w-.5,cy/h-.5))))
    print(d,len(res),Counter((r['split'],r['label']) for r in res))
    assert len(res)==len(images)
    return res
def group(d):
    return {r['id']:r for r in csv.DictReader(open(f'runs/_audit/protocol/{d}_groups.tsv'),delimiter='\t') if r['candidate']=='keep'}
def cd():
    data=[record(r) for r in csv.reader(open('runs/_dedup/cytodata/pixels.tsv'),delimiter='\t') if r[3] in ('train','test') and r[4] not in ('blast','artefact')]
    np.save(out/'CD.npy',np.stack([cv2.resize(load('CD',r)[0],(224,224),interpolation=cv2.INTER_CUBIC) for r in data]))
    return data
def make(d):
    if d in ('BCCD','TXL'):v=boxdata(d)
    elif d=='CD':v=cd()
    elif d=='IDB':
        path=next(R.glob('E1/*fields3/IDB.json')).parent
        v=json.loads((path/'IDB.json').read_text())
        (out/'IDB.npy').symlink_to((path/'IDB.npy').resolve())
    elif d in ('EC','ES'):
        name='classification' if d=='EC' else 'segmentation_25k'
        df=pd.read_csv('runs/_dedup/elsafty-rbc/'+name+'.tsv',sep='\t')
        df['id']=df.key
        df['patient']=df.slide
        df['group']=df.slide.astype(str)+'_'+df.field.astype(str)
        df['label']=df.class_name if d=='EC' else 'RBC'
        df['parent']=df.pixel_sha256
        df['row']=df.index
        return df[['id','label','patient','group','parent','row','camera','split']]
    elif d=='BMC':
        df=pd.read_parquet(next(R.glob('E3/*pool2/bmc.parquet')))
        df=df[df.label.isin('NGS NGB MMZ MYB PMO EOS BAS MON LYT PLM EBO PEB'.split())]
        df['group']=df.parent
        return df[['id','label','row','parent','group','split','file','name']]
    else:
        v=json.loads(imgfile(d).with_suffix('.json').read_text())
        for i,r in enumerate(v):r.update(row=i,group=r.get('patient',r['parent']))
        if d in ('KU','HR','MDS','Ace8','WB','KRD'):
            keep=group(d)
            v=[r for r in v if r['id'] in keep]
            assert len(v)==len(keep)
            for r in v:
                t=keep[r['id']]
                assert t['file']==r['file'] and t['split']==r['split']
                if d!='KU':r.update(group=t['group'])
            if d=='WB':
                with zipfile.ZipFile(root/'wbcatt_plus/raw/wbcattplus-main.zip') as z:
                    attrs={a['img_name']:a for a in csv.DictReader(z.read(next(p for p in z.namelist() if p.endswith('pbc_attr_v1_ccrop_all.csv'))).decode().splitlines())}
                for r in v:
                    attr=attrs[Path(r['file']).name]
                    for k in ('cytoplasm_colour','granule_colour','nucleus_shape','chromatin_density'):r[k]=attr[k]
        if d=='Cyto':
            skip=set(json.loads(next(Path('runs/R001/E4').glob('*embeddings/Cyto_isolated.json')).read_text()))
            v=[r for r in v if r['id'].split('_')[0] not in skip]
        if '_C' in d:
            v=[r for r in v if r['label'] not in ('none','basophil') and r['split']==('train' if d=='H_100X_C1' else 'test')]
        if d in ('Ra','AML','Bench','D1','D2','RG'):v=[r for r in v if r['split']=='train']
        if d=='Bench':v=[r for r in v if r['label'] in 'SNE BNE LY MO EO BA MMY MY BL'.split()]
        if d=='AML':v=[r for r in v if r['five']]
    for i,r in enumerate(v):
        r.setdefault('row',i)
        r.setdefault('group',r['parent'])
        r.setdefault('split','fold')
        r.pop('attrs',None)
        r.pop('polygons',None)
    return pd.DataFrame(v)
def main():
    expected=dict(BCCD=(4886,0,0),TXL=(4453,708,1987),CD=(None,0,805),KU=(23056,2662,5765),Ace8=(10845,1026,5133),HR=(10865,0,4807),WB=(6129,1026,3098),MDS=(17485,0,7500),KRD=(388,0,179),Cyto=(52466,0,22689),H_100X_C1=(5766,0,0),L_100X_C2=(0,0,1243),H_40X_C1=(0,0,1895),Ra=(10172,0,0),AML=(11858,0,0),Bench=(24472,0,0),BMC=(108295,0,0),RG=(739,0,0),D1=(210,0,0),D2=(70,0,0),BBBC=(930,0,398),BM49=(1956,0,510),EC=(175824,15172,49473),ES=(18000,2000,5000),IDB=(0,0,0))
    for d,counts in expected.items():
        df=make(d)
        print(d,len(df),df.split.value_counts().to_dict(),df.label.nunique())
        assert all(n is None or (df.split==s).sum()==n for n,s in zip(counts,['train','val','test']))
        for key in ['parent','group']:
            assert df.groupby(key)['fold' if d=='IDB' else 'split'].nunique().max()==1,(d,key)
        df.to_parquet(out/f'{d}.parquet',index=False)
    (out/'locked').touch()
if __name__=='__main__':main()
