from audit import *
import cv2
u=next(Path('runs/R001/E1').glob('*unpack'))
canvas=Image.new('RGB',(320,160*6))
for i,f in enumerate(sorted((u/'Train_GT_bmp').glob('*.bmp'))[200:206]):
    x=Image.open(u/'Train_bmp'/f.name)
    y=Image.open(f)
    print(y.getcolors(),[np.asarray(x)[np.asarray(y)==k].mean() for n,k in y.getcolors()])
    canvas.paste(x.resize((160,160)),(0,160*i))
    canvas.paste(y.resize((160,160)),(160,160*i))
canvas.save(out/'raabin.png')
data={r[0]:r for r in rows('raabin-wbc')}
for i,line in enumerate([x for x in open('runs/_dedup/raabin-wbc/near.tsv') if x.strip().endswith('\t1')]):
    for j,k in enumerate(line.split()[:2]):
        canvas.paste(Image.open(u/data[k][2]).resize((160,160)),(160*j,160*i))
canvas.crop((0,0,320,480)).save(out/'near.png')
for r in rows('sslseg')[::300]:
    print(r[2],Image.open(BytesIO(zipfile.ZipFile(root/r[1]).read(r[2][:-3]+'png'))).getcolors()[:6])
