from data import *
from concurrent.futures import ThreadPoolExecutor
D=root/'elsafty-rbc/raw'
def elsa(job):
    seg,j,items=job
    name='ES' if seg else 'EC'
    x=np.load(out/(name+'.npy'),'r+')
    if seg:y=np.load(out/'ES_mask.npy','r+')
    with zipfile.ZipFile(D/(f'Elsafty_RBCs_for_Segmentation_and_Detection_Slide_{j}.zip' if seg else 'Elsafty_RBCs_for_Classification.zip')) as z:
        def sub(key):
            member,=[f for f in z.namelist() if key in f and (seg or f' - Class {j} - ' in f)]
            a=zipfile.ZipFile(BytesIO(z.read(member)))
            return a,{Path(k).stem:k for k in a.namelist() if k.endswith('.png')}
        a,b=sub("CROPPED")
        if seg:c,e=sub("Masks")
        for i,r in items:
            k=r['key']
            img=cv2.imdecode(np.frombuffer(a.read(b[k]),np.uint8),1)
            assert hashlib.sha256(img).hexdigest()==r['pixel_sha256'],(j,k)
            x[i]=img[:,:,::-1]
            if seg:
                m=cv2.imdecode(np.frombuffer(c.read(e[k]),np.uint8),0)
                assert m.min()==0 and m.max()==255
                y[i]=m>127
    print(name,j,len(items))
if __name__=="__main__":
    tasks=[]
    for s,f in enumerate(['classification','segmentation_25k']):
        rows=list(csv.DictReader(open('runs/_dedup/elsafty-rbc/'+f+'.tsv'),delimiter='\t'))
        name=['EC','ES'][s]
        for key in (['','_mask'] if s else ['']):
            np.lib.format.open_memmap(out/(name+key+'.npy'),'w+',dtype='uint8',shape=(len(rows),80,80)+(() if key else (3,)))
        groups=defaultdict(list)
        for i,r in enumerate(rows):groups[int(r['slide' if s else 'class_id'])].append((i,r))
        tasks.extend((s,j,v) for j,v in groups.items())
    with ProcessPoolExecutor(7) as p:list(p.map(elsa,tasks))
    (out/'ready').touch()
