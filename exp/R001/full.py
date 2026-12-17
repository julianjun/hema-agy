from sources import *
import pyarrow.parquet as pq
from openpyxl import load_workbook
BMC='ABE ART BAS BLA EBO EOS FGC HAC KSC LYI LYT MMZ MON MYB NGB NGS NIF OTH PEB PLM PMO'.split()
def parq(job):
    d,a,sub=job
    f=pq.ParquetFile(root/a)
    arr=np.load(out/f'{d}.npy',mmap_mode='r+')
    index={int(r['file']):(i,r) for i,r in sub}
    offset=0
    for b in f.iter_batches(256,columns=['image','label']):
        for j,(im,label) in enumerate(zip(b.column(0).to_pylist(),b.column(1).to_pylist()),offset):
            if j not in index:continue
            i,r=index.pop(j)
            assert str(label)==r['raw']
            img=Image.open(BytesIO(im['bytes'])).convert('RGB')
            arr[i]=cv2.resize(np.asarray(img),(224,224),interpolation=cv2.INTER_CUBIC)
        offset+=len(b)
    assert not index
    print('ready',a)
def parquet():
    tasks=[]
    for d,key in [('BMC','bmc'),('Bench','wbcbench2026')]:
        data=[]
        for r in rows(key):
            if d=='BMC':
                if r[0]=='39006' or ('train-00007-' in r[1] and r[2]=='3822'):continue
                a=record(r,raw=r[4]);a['label']=BMC[int(r[4])];a['five']=mature(a['label'])
            else:
                if '/pristine/' not in r[1] or not r[3].startswith('phase2_'):continue
                a=record(r,raw=r[4]);a['split']=r[3][7:].replace('eval','val')
            data.append(a)
        check(d,data)
        print(d,Counter(r['label'] for r in data if r['split']=='train'))
        (out/f'{d}.json').write_text(json.dumps(data))
        np.lib.format.open_memmap(out/f'{d}.npy',mode='w+',dtype='uint8',shape=(len(data),224,224,3))
        src=defaultdict(list)
        for i,r in enumerate(data):src[r['archive']].append((i,r))
        for a,sub in src.items():
            f=pq.ParquetFile(root/a)
            col=next(f.iter_batches(3,columns=['image'])).column(0)
            assert len(col)==3 and Image.open(BytesIO(col[0].as_py()['bytes'])).width>0
            tasks.append((d,a,sub))
    with ProcessPoolExecutor(6) as pp:list(pp.map(parq,tasks))
    for d in ['BMC','Bench']:(out/f'{d}.ok').touch()
def cyto():
    rs=rows('cytologia')
    test={r[7] for r in rs if r[3]=='test'}
    byname={Path(r[2]).name:r for r in rs if r[7] not in test or r[3]=='test'}
    cs=[]
    for i,c in enumerate(csv.DictReader(open(root/'cytologia/cytologia_labels.csv'))):
        if c['NAME'] not in byname:continue
        r=byname[c['NAME']]
        x,y,u,v=[float(c[k]) for k in ('x1','y1','x2','y2')]
        item=record(r,bbox=box(x,y,u-x,v-y,r[5],r[6]))
        item.update(label=c['class'],five=mature(c['class']),id=r[0]+'_'+str(i))
        cs.append(item)
    m=rows('mds-bm');counts=Counter(r[4] for r in m)
    print('MDS all labels',counts)
    (out/'rare.json').write_text(json.dumps([record(r) for r in m if counts[r[4]]<5]))
    m=[r for r in m if counts[r[4]]>=5]
    split(m,.3,'mds-bm')
    batch({'MDS':list(map(record,m)),'Cyto':cs,'Ace8':wbace()['Ace']},6)
def segload(d,r):
    a,n=r['archive'],r['file']
    x=decode(read(a,n))
    if d=='BM49':
        y=np.zeros(x.shape[:2],np.uint8)
        for poly in r['polygons']:
            cv2.fillPoly(y,[np.asarray(poly).reshape(-1,2).round().astype(np.int32)],1)
    else:
        m=np.array(Image.open(BytesIO(read(a,r['mask']))))
        if m.ndim==3:m=m[:,:,0]
        y=(m>(0 if d=='Nu' else 127)).astype('uint8')
    assert y.shape==x.shape[:2]
    return x,y
def seg(d):
    rs=rows({'Nu':'nuclick-wbc','KRD':'krd-wbc','BM49':'bm-cells49','BBBC':'bbbc041seg'}[d])
    z=archive(rs[0][1]);meta=[]
    if d=='BM49':
        book=load_workbook(BytesIO(z.read('five_fold_split.xlsx')),read_only=True)
        splits={r[2]:s for s in ('train','test') for r in list(book['fold1'+s].values)[1:] if r[2]}
        j=json.loads(z.read('annotation.json'))
        names={a['id']:a['file_name'] for a in j['images']}
        polys=defaultdict(list)
        for a in j['annotations']:polys[names[a['image_id']]].extend(a['segmentation'])
        for r in rs:
            r[3]=splits[r[2]]
            r[7]=Path(r[2]).parent.name
            meta.append(record(r,polygons=polys[Path(r[2]).name]))
        assert sum(r['split']=='test' for r in meta)==510
    else:
        if d=='KRD':
            labels=list(csv.reader(z.read(next(k for k in z.namelist() if k.endswith('.csv'))).decode('utf-8-sig').splitlines()))[1:]
            labels={a.lower().replace('imaeg','image'):b for a,b,*_ in labels if a}
            for r in rs:r[4]=labels[Path(r[2]).stem.lower()]
            split(rs,.3,'krd-wbc')
        if d=='BBBC':
            for r in rs:r[4]=r[5]+'x'+r[6]
            split(rs,.3,'bbbc041seg')
        for r in rs:
            if d=='Nu':
                mask=r[2].replace('/images/','/masks/').replace('.png','_mask.png')
                if mask not in z.NameToInfo:continue
                if r[3]=='val':r[3]='test'
            if d=='KRD':mask=r[2].replace('/image/image','/mask/mask')
            if d=='BBBC':mask=str(Path(r[2].replace('/Original/','/Mask/')).with_suffix('.png'))
            meta.append(record(r,mask=mask))
    assert len(meta)==dict(Nu=1463,KRD=600,BM49=2466,BBBC=1328)[d],(d,len(meta))
    for r in meta[::len(meta)//3]:
        x,y=segload(d,r);print(d,x.shape,y.mean())
    save(d,meta,segload)
if __name__=='__main__':
    if sys.argv[1]=='parquet':parquet()
    if sys.argv[1]=='others':
        with ProcessPoolExecutor(5) as pp:
            jobs=[pp.submit(seg,d) for d in ['Nu','BBBC','KRD','BM49'] if d in sys.argv]
            if 'Cyto' in sys.argv:jobs.append(pp.submit(cyto))
            for f in jobs:f.result()
