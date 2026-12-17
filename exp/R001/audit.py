from pathlib import Path
import csv,json,zipfile,collections,os
from safetensors import safe_open
import numpy as np
from PIL import Image
from io import BytesIO
root=Path.home()/'dataset'
out=Path(os.environ['LAB_RUN_DIR'])
def rows(d):
    return list(csv.reader(open('runs/_dedup/'+d+'/pixels.tsv'),delimiter='\t',quoting=csv.QUOTE_NONE))
def annotations(a,s):
    p=root/a
    f='json_labels/'+s+'.json'
    return json.loads((p/f).read_bytes() if (p/f).exists() else zipfile.ZipFile(p/'labels.zip').read(f))
if __name__=='__main__':
    seen=collections.defaultdict(set)
    for a in sorted({r[1] for r in rows('leukemiaattri') if '10X' not in r[1]}):
        for s in ['train','test']:
            j=annotations(a,s)
            names={x['id']:x['file_name'] for x in j['images']}
            files={r[2].split('/')[-1] for r in rows('leukemiaattri') if r[1]==a and r[3]==s}
            seen[s].update('_'.join(x.split('_')[:2]) for x in files)
            b=collections.Counter(x['category_id'] for x in j['annotations'])
            print(a,s,len(files),len(names),len(set(names.values())-files),len(files-set(names.values())),b)
            if a.endswith('H_100X_C1') and s=='train':print(j['categories'],j['annotations'][0])
    print('shared FoV',len(seen['train']&seen['test']),sorted(seen['train']&seen['test'])[:10])
    for d in ['reddino','dinov2']:
        with safe_open(str(Path.home()/f'home/hema-foundation/models/{d}/small/model.safetensors'),framework='np') as f:print(d,f.keys()[:13],f.keys()[-10:])
    wb={Path(r[2]).name.replace('_ccrop',''):r[3] for r in rows('wbcatt-plus')}
    ace=[r for r in rows('acevedo-pbc') if r[4] not in ('platelet','ig','erythroblast')]
    print('unmatched',len(wb),len(ace),[r[2].split('/')[-1] for r in ace if Path(r[2]).name not in wb][:10])
    for d in ['mll23','raabin-wbc']:
        data={r[0]:r for r in rows(d)}
        pairs=[x.split()[:2] for x in open('runs/_dedup/'+d+'/near.tsv') if d=='mll23' or x.strip().endswith('\t1')]
        z={}
        print(d,len(pairs))
        if d=='mll23':
            canvas=Image.new('RGB',(224,112*10))
            for i,(a,b) in enumerate(pairs[::max(1,len(pairs)//10)][:10]):
                for k,m in enumerate((a,b)):
                    _,p,n,*_=data[m]
                    if p not in z:z[p]=zipfile.ZipFile(root/p)
                    canvas.paste(Image.open(BytesIO(z[p].read(n))).resize((112,112)),(112*k,112*i))
            canvas.save(out/'pairs.png')
        else:
            for a,b in pairs[:5]:print(data[a][2:4],data[b][2:4])
