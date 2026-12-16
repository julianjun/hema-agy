"""Read release files. Raw bytes, identities and invalid examples stay in the local process."""
import csv, hashlib, io, json, os, tarfile, zipfile, xml.etree.ElementTree as ET
from collections import Counter,defaultdict
from pathlib import Path
from functools import lru_cache
import numpy as np
import pyarrow.parquet as pq
from PIL import Image
import torch
from sklearn.model_selection import GroupShuffleSplit,train_test_split
from .model import CFG

B=Path(os.getenv('CELL_DATA',Path.home()/'dataset'))
SEED=CFG['seed']
LABELS=['SNE','MO','EO','BA','LY','BNE']
BONE=['PMO','MYB','MMZ','NGB','NGS']
def table(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def archive(p):
    return zipfile.ZipFile(io.BytesIO(p.read_bytes()))
def row(img,y,part,group=None,box=None,**kw):
    md=kw.pop('md',None) or hashlib.md5(img).hexdigest()
    return dict(img=img,y=y,part=part,group=group or md,md=md,box=box,**kw)
def dedup(rs):
    # All copies crossing partitions or label boundaries are excluded, never arbitrarily assigned.
    kept={}
    bad=set()
    for a in rs:
        key=(a['md'],a['box'])
        if key in kept:
            z=kept[key]
            if any(a.get(k)!=z.get(k) for k in ('part','group','y','att')):
                bad.add(key)
        else: kept[key]=a
    cross=defaultdict(set)
    for a in rs:cross[a['md']].add(a['part'])
    return [v for k,v in kept.items() if k not in bad and len(cross[v['md']])==1]
def split(rs,bygroup=False):
    idx=[i for i,a in enumerate(rs) if a['part']=='dev']
    if bygroup:
        _,vv=next(GroupShuffleSplit(n_splits=1,test_size=.2,random_state=SEED).split(
            idx,groups=[rs[i]['group'] for i in idx]))
        val={idx[j] for j in vv}
    else:
        _,val=train_test_split(idx,test_size=.2,random_state=SEED,stratify=[rs[i]['y'] for i in idx])
        val=set(val)
    for i in idx: rs[i]['part']='val' if i in val else 'train'
    return rs

def blood():
    p=B/'ku_optofil_pbc/raw'
    mapping=dict(zip(['segmented_neutrophil','monocyte','eosinophil','basophil','lymphocyte','band_neutrophil'],LABELS))
    rs=[]
    with archive(p/'dataset.zip') as z:
        keys={Path(t).name:t for t in z.namelist() if not t.endswith('/')}
        for a in table(p/'metadata_with_patient_level_splits.csv'):
            if a['cell_type'] not in mapping or a['patient_id'].lower() in ('unknown',''): continue
            name=keys[a['image_name']]
            assert Path(name).parent.name.lower().replace(' ','_')==a['cell_type']
            part={'validation':'val','train':'train','test':'ku'}[a['split']]
            rs.append(row(z.read(name),mapping[a['cell_type']],part,'ku-'+a['patient_id']))
    p=B/'wbcbench2026'
    ix={a['image_id']:a for a in table(p/'metadata/labels.csv') if a['folder']=='pristine' and a['wbcbench_split']=='phase2_test' and a['label'] in LABELS}
    for fn in sorted((p/'pristine').glob('phase2_test-*.parquet')):
        for batch in pq.ParquetFile(fn).iter_batches(batch_size=256):
            for a in batch.to_pylist():
                if a['image_id'] in ix:
                    r=ix.pop(a['image_id'])
                    assert a['label']==r['label'] and a['patient_hash']==r['patient_hash']
                    rs.append(row(a['image']['bytes'],r['label'],'wbc','wb-'+r['patient_hash']))
    assert not ix
    return dedup(rs)

def attributes():
    p=B/'wbcatt_plus'
    raw={}
    with tarfile.open(fileobj=io.BytesIO((p/'raw/pbcseg_final_v1.tar').read_bytes())) as z:
        for f in z:
            if f.isfile():raw[Path(f.name).name]=z.extractfile(f).read()
    rs=[]
    for a in table(p/'data/wbcattplus-main/wbcattplus-main/dataset_txt/pbc_attr_v1_ccrop_all.csv'):
        name=a['img_name']
        att={k:a[k] for k in list(a)[2:-2]}
        assert len(att)==11
        rs.append(row(raw[name],a['label'],a['split'],att=att,mask=raw[name[:-4]+'_mask.png'],parent=name.replace('_ccrop','').lower()))
    rs=dedup(rs)
    assert Counter(a['part'] for a in rs)=={'train':6156,'val':1028,'test':3092}
    return rs

def matek():
    p=B/'aml-matek/PKG - AML-Cytomorphology_LMU'
    m={'LYT':'LY','BAS':'BA','MON':'MO','NGS':'NE','NGB':'NE','EOS':'EO'}
    rs=[]
    for line in (p/'AML-Cytomorphology.sums').read_text().splitlines():
        if not line.strip():continue
        md,path=line.split(maxsplit=1)
        code=Path(path).parent.name
        if code in m:rs.append(row(p/path,m[code],'dev',md=md))
    assert len(rs)==14822,len(rs)
    rs=split(dedup(rs))
    common={a['parent']:a['y'].lower() for a in attributes() if a['part']=='test'}
    m={'lymphocyte':'LY','basophil':'BA','monocyte':'MO','neutrophil':'NE','eosinophil':'EO'}
    with zipfile.ZipFile(B/'acevedo-pbc/raw/acevedo_pbc_v1.zip') as outer:
        with zipfile.ZipFile(io.BytesIO(outer.read(outer.namelist()[0]))) as z:
            groups=defaultdict(list)
            for n in z.namelist():
                t=Path(n)
                if t.suffix.lower() not in ('.jpg','.jpeg') or t.name.startswith('.') or '__MACOSX' in t.parts: continue
                arr=z.read(n)
                groups[hashlib.md5(arr).hexdigest()].append((t.name.lower(),t.parent.name.lower(),arr))
            for entries in groups.values():
                if len({r[1] for r in entries})>1:continue
                for name,cat,img in entries:
                    if name in common:
                        assert common[name]==cat
                        rs.append(row(img,m[cat],'ace'))
                        break
    assert sum(a['part']=='ace' for a in rs)==3092
    return dedup(rs)

def cyto():
    p=B/'cytologia'
    tr,te=[{a['NAME'] for a in table(p/f'_provenance/split_reference/cytologia_original_{s}.csv')} for s in ['train','test']]
    assert not tr&te
    labels=defaultdict(list)
    for a in table(p/'cytologia_labels.csv'):labels[a['NAME']].append(a)
    rs=[]
    with archive(p/'cytologia_images.zip') as z:
        for fn in z.namelist():
            n=Path(fn).name
            if n not in labels:continue
            raw=z.read(fn)
            for a in labels.pop(n):
                rs.append(row(raw,a['class'],'dev' if n in tr else 'test',box=tuple(float(a[k]) for k in ('x1','y1','x2','y2'))))
    assert not labels and len(rs)==75437
    return split(dedup(rs),True)

def marrow(mil=False):
    p=B/'bm_cells49'
    meta=p/'metadata'
    diag={'Non-hematologic disease':'NonHem','B-cell lymphoma':'BCL','Acute myeloid leukemia':'AML',
          'Acute myeloid leukemia, M2 type':'AML','Multiple myeloma':'MM','Multiple myeloma, IgG type':'MM',
          'Multiple myeloma, IgA type':'MM','Aplastic anemia':'AA','Severe aplastic anemia':'AA',
          'Acute lymphoblastic leukemia':'ALL','Myelodysplastic syndrome':'MDS'}
    owner={}
    with zipfile.ZipFile(meta/'five_fold_split.xlsx') as z:
        for f in range(5):
            rows=ET.fromstring(z.read(f'xl/worksheets/sheet{2*f+2}.xml')).findall('.//{*}row')
            for r in rows[1:]:
                who,kind,name=[''.join(c.itertext()).strip() for c in r]
                owner[Path(name.replace(chr(92),'/')).name]=(who,kind,f)
    doc=json.loads((meta/'annotation.json').read_text())
    anns=defaultdict(list)
    for a in doc['annotations']:anns[a['image_id']].append(a)
    rs=[]
    with archive(p/'raw/BMCELLS49.zip') as z:
        paths={Path(n).name:n for n in z.namelist() if n.lower().endswith('.jpg')}
        for im in doc['images']:
            n=Path(im['file_name']).name
            who,kind,f=owner[n]
            if mil and kind not in diag:continue
            raw=z.read(paths[n])
            md=hashlib.md5(raw).hexdigest()
            for a in anns[im['id']]:
                code=a['category_id']
                if not mil and code not in range(11,16):continue
                x,y,w,h=a['bbox']
                rs.append(row(raw,diag[kind] if mil else BONE[code-11],str(f) if mil else 'bm',
                              'bm-'+who,(x,y,x+w,y+h),md=md))
    assert len(rs)==(19428 if mil else 9719),len(rs)
    return dedup(rs)

def bone():
    mapping=dict(zip([20,13,11,14,15],BONE))
    p=B/'bmc/raw/huggingface/data'
    rs=[]
    for part in ('train','validation'):
        for fn in sorted(p.glob(part+'-*.parquet')):
            for block in pq.ParquetFile(fn).iter_batches(batch_size=256):
                for a in block.to_pylist():
                    if a['label'] in mapping:
                        rs.append(row(a['image']['bytes'],mapping[a['label']],'train' if part=='train' else 'val'))
    return dedup(rs+marrow())

@lru_cache(4)
def hdf(path):
    import h5py
    return h5py.File(path,'r')
def read(a):
    obj=a['img']
    if isinstance(obj,tuple):
        path,k,i=obj
        im=Image.fromarray(hdf(path)[k][i])
    else:
        if isinstance(obj,Path):
            obj=obj.read_bytes()
            if hashlib.md5(obj).hexdigest()!=a['md']:raise ValueError('release digest mismatch')
        im=Image.open(io.BytesIO(obj))
    im=im.convert('RGB')
    if a['box']:
        x,y,r,b=a['box']
        box=(max(0,int(x)),max(0,int(y)),min(im.width,int(np.ceil(r))),min(im.height,int(np.ceil(b))))
        if box[2]<=box[0] or box[3]<=box[1]:raise ValueError('empty crop')
        im=im.crop(box)
    return im.resize((224,224),Image.Resampling.BILINEAR)
class Images:
    def __init__(self,rs):self.rs=rs
    def __len__(self):return len(self.rs)
    def __getitem__(self,i):
        try:return i,torch.from_numpy(np.array(read(self.rs[i])))
        except (OSError,ValueError,Image.DecompressionBombError):
            return -i-1,torch.zeros(224,224,3,dtype=torch.uint8)

def loader(rs,shuffle=False):
    return torch.utils.data.DataLoader(Images(rs),batch_size=CFG['batch'],shuffle=shuffle,
        generator=torch.Generator().manual_seed(SEED),num_workers=CFG['workers'],
        pin_memory=True,persistent_workers=shuffle)

def hehr():
    p=B/'aml-hehr'
    rs=[]
    for s in (p/'AML-Cytomorphology_MLL_Helmholtz_v1.sums').read_text().splitlines():
        if not s.strip():continue
        md,name=s.split()
        _,kind,pat,_=Path(name).parts
        rs.append(row(p/name,kind,'dev','hehr-'+pat,md=md))
    rs=dedup(rs)
    assert len(rs)==81212 and len({r['group'] for r in rs})==189
    return rs
def sidhom():
    p=B/'apl-aml/raw'
    people={a['Patient_ID']:a for a in table(p/'Images_metadata_table.csv')}
    rs=[]
    with archive(next(p.glob('blood_smear*.zip'))) as z:
        for n in z.namelist():
            path=Path(n)
            if path.suffix.lower()!='.jpg' or 'Signed slides' not in path.parts:continue
            pat=path.parts[0]
            r=people[pat]
            rs.append(row(z.read(n),r['Diagnosis'],r['Cohort'],'sid-'+pat))
    rs=dedup(rs)
    assert len(rs)==15599 and len({r['group'] for r in rs})==106
    return rs
def caito(extra=False):
    p=B/'caitomorph'
    people={a['patient_id']:a for a in table(p/'caitomorph_test_set/metadata.csv')
         if (a['diagnosis_fine'] not in ('AML','Stem cell donor'))==extra}
    rs=[]
    with zipfile.ZipFile(p/'caitomorph_test_set.zip') as z:
        for e in z.infolist():
            path=Path(e.filename)
            pat=path.parent.name
            if pat not in people or path.suffix.lower()!='.tif':continue
            a=people[pat]
            rs.append(row(z.read(e),a['diagnosis_fine'],'caito','cai-'+pat,coarse=a['diagnosis_coarse']))
    assert len(rs)==(201560-66938 if extra else 66938)
    return dedup(rs)
def haemo():
    d=B/'_cell_crops/v3/downstream_releases/mil_haemorasis_1497425eabc2e37b/benchmarks'
    def load(name,columns):
        return pq.read_table(d/(name+'.parquet'),columns=columns,filters=[('dataset','=','Haemorasis')]).to_pylist()
    cases={r['bag_id']:r for r in load('Haemorasis_case_index',['bag_id','diagnosis','project_partition'])}
    members={r['sample_id']:r['bag_id'] for r in load('MIL_fixed_cell_members',['sample_id','bag_id'])}
    rs=[]
    for a in load('MIL',['sample_id','slide_id','image_path','h5_dataset','h5_index','pixel_sha256','project_partition']):
        if a['sample_id'] not in members:continue
        k=members.pop(a['sample_id'])
        z=cases[k]
        assert a['slide_id']==k and a['project_partition']==z['project_partition']
        rs.append(row((a['image_path'],a['h5_dataset'],int(a['h5_index'])),z['diagnosis'],z['project_partition'],'hm-'+k,
                      md=a['pixel_sha256'] or a['sample_id']))
    assert not members and len(rs)==166375
    return sorted(rs,key=lambda a:a['img'])

def print_counts(name,rs):
    print(name,'n',len(rs),'parts',dict(Counter(a['part'] for a in rs)),
          'groups',len({r['group'] for r in rs}),flush=True)
    if name=='att':
        for k in ['cytoplasm_vacuole','chromatin_density']:
            print('monocyte test',k,Counter(r['att'][k] for r in rs if r['part']=='test' and r['y']=='Monocyte'),flush=True)
