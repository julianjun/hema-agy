"""Geometric confirmation for low confidence IDB candidates."""
from catalog import *
from concurrent.futures import ThreadPoolExecutor
def sift(x):
    k,q=cv2.SIFT_create(contrastThreshold=.012,edgeThreshold=16).detectAndCompute(x,None)
    return np.array([p.pt for p in k]),q
def confirm():
    base=next(R.glob('E1/*fields3/IDB.json')).parent
    rec=json.load(open(base/'IDB.json'))
    crops=np.load(base/'IDB.npy')
    todo=[i for i,r in enumerate(rec) if r['corr']<.945]
    img={i:cv2.cvtColor(crops[i],cv2.COLOR_RGB2GRAY) for i in todo}
    small={i:sift(im) for i,im in img.items()}
    z=zipfile.ZipFile(next((root/'erythrocytesidb/raw').glob('*.zip')))
    def match(f):
        im=cv2.imdecode(np.frombuffer(z.read(f),np.uint8),0)
        im=cv2.resize(im,None,fx=.6,fy=.6,interpolation=cv2.INTER_AREA)
        pts,q=sift(im)
        matcher=cv2.FlannBasedMatcher(dict(algorithm=1,trees=4),dict(checks=64))
        matcher.add([q]);matcher.train()
        for_i=[]
        for i,(p,v) in small.items():
            if v is None or len(p)<3:continue
            links=[a for a,b in matcher.knnMatch(v,k=2) if a.distance<.83*b.distance]
            if len(links)<3:continue
            a=np.array([p[m.queryIdx] for m in links])
            b=np.array([pts[m.trainIdx] for m in links])
            mat,ok=cv2.estimateAffinePartial2D(a,b,ransacReprojThreshold=4)
            if mat is None or ok.sum()<3:continue
            patch=cv2.warpAffine(im,mat,(224,224),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
            corr=np.corrcoef(patch.ravel(),img[i].ravel())[0,1]
            if corr>.65:for_i.append((i,float(corr),f,int(ok.sum()),mat.tolist()))
        return for_i
    fields=[r[2] for r in csv.reader(open('runs/_dedup/erythrocytesidb/fingerprints.tsv'),delimiter='\t') if r[1]=='1fov']
    with ThreadPoolExecutor(6) as p:hits=sum(p.map(match,fields),[])
    (out/'geometry.json').write_text(json.dumps(hits))
    for i in todo:
        r=rec[i]
        good=[t for t in hits if t[0]==i]
        if good:
            _,corr,f,n,mat=max(good)
            if corr>r['corr']:
                r.update(corr=corr,group=f,inliers=n,matrix=mat)
        if r['corr']<.9:print(i,r['file'],r['corr'],r['group'])
    print('below .9',sum(r['corr']<.9 for r in rec))
    from sklearn.model_selection import StratifiedGroupKFold
    g=[r['group'] for r in rec]
    for fold,(_,te) in enumerate(StratifiedGroupKFold(5,shuffle=True,random_state=319).split(g,[r['label'] for r in rec],g)):
        for i in te:rec[i]['fold']=fold
        print(fold,Counter(rec[i]['label'] for i in te))
    pd.DataFrame(rec).drop(columns=['matrix'],errors='ignore').assign(row=np.arange(len(rec)),split='fold').to_parquet(out/'IDB.parquet',index=False)
    Image.fromarray(np.vstack([np.hstack([cv2.resize(crops[i],(96,96)) for i in a]) for a in np.array(sorted(todo,key=lambda i:rec[i]['corr'])[:24]).reshape(4,6)])).save(out/'matches.png')
if __name__=='__main__':confirm()
