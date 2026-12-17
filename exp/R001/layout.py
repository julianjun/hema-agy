from audit import *
from collections import Counter
import pyarrow.parquet as pq
from openpyxl import load_workbook
unpack=next(Path('runs/R001/E1').glob('*unpack'))
def colors(path):
    x=Image.open(path)
    return x.mode,sorted(x.getcolors(100000) or [],reverse=True)[:6]
for split in ['Train','Test']:
    c=Counter()
    for p in (unpack/(split+'_GT_bmp')).glob('*.bmp'):
        t=colors(p)
        c[tuple(sorted(k for n,k in t[1]))]+=1
    print(split,c.most_common(6))
for d in ['sslseg','nuclick-wbc','bbbc041seg','krd-wbc','bm-cells49']:
    p=zipfile.ZipFile(root/rows(d)[0][1])
    if d=='bm-cells49':
        a=load_workbook(BytesIO(p.read('five_fold_split.xlsx')),read_only=True)
        print(a.sheetnames,list(a.active.values)[:2])
        print(p.open('annotation.json').read(210))
    else:
        fs=[f for f in p.namelist() if f.endswith('.png') and d=='sslseg' or '/mask' in f.lower() and f.lower().endswith(('.jpg','.png'))]
        print(d,fs[0],colors(BytesIO(p.read(fs[0]))))
for d in ['bmc','wbcbench2026']:
    p=pq.ParquetFile(root/rows(d)[0][1]);print(p.schema)
print(Counter(x['class'] for x in csv.DictReader(open(root/'cytologia/cytologia_labels.csv'))))
