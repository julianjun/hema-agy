"""Rebuild crops and align masks from the public releases, with linked parent identities."""
from .common import *
import re,tarfile,xml.etree.ElementTree as ET
def with_masks(name,it):
    def gen():
        with (P/(name+'.masks')).open('wb') as stream:
            for r,b,m in it:
                mask=resize(m,mask=True)
                assert mask.shape==(224,224)
                stream.write(mask.tobytes())
                yield r,b
    return inventory(name,gen(),8,48)
def bm():
    p=D/'bm_cells49'
    owner={}
    with zipfile.ZipFile(p/'metadata/five_fold_split.xlsx') as z:
        for sheet in [1,2]:
            for r in ET.fromstring(z.read(f'xl/worksheets/sheet{sheet}.xml')).findall('.//{*}row')[1:]:
                who,kind,name=[''.join(c.itertext()).strip() for c in r]
                owner[Path(name.replace(chr(92),'/')).name]=(who,'pool' if sheet==1 else 'test')
    d=load(p/'metadata/annotation.json');anns=defaultdict(list)
    for a in d['annotations']:anns[a['image_id']].append(a)
    save(P/'bm-categories.json',d['categories'])
    with zipbuf(p/'raw/BMCELLS49.zip') as z:
        paths={Path(n).name:n for n in z.namelist() if n.lower().endswith('.jpg')}
        def gen():
            for im in d['images']:
                objs=anns[im['id']]
                if not objs:continue
                n=im['file_name'];g,s=owner[n];h,w=im['height'],im['width']
                m=np.zeros((h,w),np.uint8);boxes=[]
                for a in objs:
                    x,y,b,c=a['bbox']
                    polys=[np.rint(np.asarray(v).reshape(-1,2)).astype('int32') for v in a['segmentation'] if len(v)>=6]
                    for v in polys:cv2.fillPoly(m,[v],1)
                    boxes.append([x,y,x+b,y+c,a['category_id'],[v.tolist() for v in polys]])
                yield record(n,g,s=s,boxes=boxes),z.read(paths[n]),m
        return with_masks('bm',gen())
def rab():
    p=D/'raabin-wbc/data/nucleus_cytoplasm_GT/GroundTruths_bmpformat'
    def read(a):
        b=a.parent.parent/(a.parent.name.split('_')[0]+'_GT_bmp')/a.name
        m=np.asarray(Image.open(io.BytesIO(b.read_bytes())))
        if m.ndim>2:m=m[:,:,0]
        if not (m==100).any():return None
        assert set(np.unique(m))<={0,100,255}
        return record(a.name,a.stem.rsplit('_',1)[0],s='target',original=a.parent.name),a,((m==100)*2+(m==255)).astype('uint8')
    rows=[x for t in ['Train_bmp','Test_bmp'] for x in sorted((p/t).glob('*.bmp'))]
    count=with_masks('rab',(r for r in parallel(read,rows) if r is not None));assert count==927;return count
def krd():
    with zipbuf(D/'krd-wbc/raw/krd_wbc_v2.zip') as z:
        def keys(k):return {int(re.sub('[^0-9]','',Path(n).stem)):n for n in z.namelist() if '/'+k+'/' in n and n.lower().endswith('.jpg') and '__MACOSX' not in n}
        ims=keys('image');masks=keys('mask');groups=defaultdict(list)
        for k,n in ims.items():groups[sha(z.read(n))].append(k)
        def gen():
            for h,ks in sorted(groups.items()):
                if len(ks)!=1:continue
                k=ks[0];m=np.array(Image.open(io.BytesIO(z.read(masks[k]))).convert('L'))
                yield record(k,h,s='target'),z.read(ims[k]),(m>=128).astype('uint8')
        n=with_masks('krd',gen());assert n==598;return n
def pcm():
    with zipbuf(D/'pcmmd/raw/PCMMD-MMDB-main.zip') as z:
        paths=set(z.namelist())
        def gen():
            for n in sorted(paths):
                if '/segmentation/' not in n or '/images/' not in n or not n.endswith('.jpg'):continue
                a=n.replace('/images/','/masks/')[:-4]+'.json'
                if a not in paths:continue
                shapes=[np.rint(l['points']).astype(np.int32) for l in json.loads(z.read(a))['shapes'] if len(l['points'])>=3]
                if not shapes:continue
                b=z.read(n);m=np.zeros(decode(b).shape[:2],np.uint8)
                for shape in shapes:cv2.fillPoly(m,[shape],1)
                if not m.any():continue
                # A crop identifier is not a patient identifier.
                yield record(n,Path(n).stem,Path(n).parts[-3],'target'),b,m
        return with_masks('pcm',gen())
def pbc():
    p=D/'wbcatt_plus'
    rr=table(next((p/'data').glob('*/*/dataset_txt/pbc_attr_v1_ccrop_all.csv')))
    with tarfile.open(fileobj=io.BytesIO((p/'raw/pbcseg_final_v1.tar').read_bytes())) as z:
        raw={Path(f.name).name:z.extractfile(f).read() for f in z if f.isfile()}
    u={};bad=set()
    for a in rr:
        n=a['img_name'];h=sha(raw[n]);v=(a['split'],a['label'],tuple(list(a.values())[2:-2]))
        if u.setdefault(h,(n,v))[1]!=v:bad.add(h)
    keep={n.replace('_ccrop','').lower():(n,v[0],v[1]) for h,(n,v) in u.items() if h not in bad}
    def attgen():
        for g,(n,s,y) in sorted(keep.items()):
            m=np.array(Image.open(io.BytesIO(raw[n[:-4]+'_mask.png'])))
            assert m.max()<=5 and m.ndim==2
            yield record(n,g,y,'dev' if s=='val' else s),raw[n],np.take(np.uint8([0,1,2,0,0,1]),m)
    count=with_masks('att',attgen());assert count==10276
    with zipbuf(D/'acevedo-pbc/raw/acevedo_pbc_v1.zip') as outer:
        groups=defaultdict(list)
        with zipfile.ZipFile(io.BytesIO(outer.read(outer.namelist()[0]))) as z:
            for n in z.namelist():
                x=Path(n)
                if x.suffix.lower() in ('.jpg','.jpeg') and not x.name.startswith('.') and '__MACOSX' not in x.parts:
                    groups[sha(z.read(n))].append((x.name.lower(),x.parent.name.lower(),n))
            def gen():
                for group in groups.values():
                    if len({a[1] for a in group})!=1:continue
                    for g,y,path in group:
                        if g in keep:
                            _,s,l=keep[g];assert y==l.lower()
                            yield record(g,g,y,'dev' if s=='val' else s),z.read(path);break
                        if y in ('ig','erythroblast','platelet'):
                            yield record(g,g,y,'extra'),z.read(path);break
            return inventory('ace',gen())
def cyto():
    d=D/'cytologia';p=d/'_provenance/split_reference'
    tr,te=[{r['NAME'] for r in table(p/f'cytologia_original_{s}.csv')} for s in ['train','test']]
    labels=defaultdict(list)
    for row in table(d/'cytologia_labels.csv'):labels[row['NAME']].append(row)
    assert set(labels)==tr|te and not tr&te
    with zipbuf(d/'cytologia_images.zip') as z:
        paths={Path(n).name:n for n in z.namelist() if Path(n).name in labels}
        group={n:sha(z.read(q)) for n,q in paths.items()}
        bad={group[n]for n in tr}&{group[n]for n in te}
        seen={};conflict=set()
        for n in sorted(labels):
            h=group[n]
            if h in bad:continue
            for j,a in enumerate(labels[n]):
                box=tuple(float(a[k]) for k in ['x1','y1','x2','y2'])
                if seen.setdefault((h,box),(n,j,a['class']))[-1]!=a['class']:conflict.add((h,box))
        def gen():
            for (h,box),(n,j,y) in seen.items():
                if (h,box) in conflict:continue
                yield record(n+'#'+str(j),h,y,'pool' if n in tr else 'test',crop=box,seq=j),z.read(paths[n])
        count=inventory('cyto',gen());assert count==52612+22621;return count
