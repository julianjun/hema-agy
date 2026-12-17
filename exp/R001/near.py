"""Inspect cross-split candidate pairs before supervised evaluation."""
from common import *
from data import read,decode,rows
def run(d,key):
    info=meta(d)
    ix={r['id'].split('_')[0]:i for i,r in enumerate(info)}
    pairs=[]
    raw=rows(key)
    for line in open(f'runs/_dedup/{key}/near.tsv'):
        a,b,dist,cross=line.split()
        if a not in ix or b not in ix or info[ix[a]]['split']==info[ix[b]]['split']:continue
        def pic(i):
            if d=='Cyto':return decode(read(*raw[int(i)-1][1:3]))
            return imgs(d)[ix[i]]
        x,y=[cv2.resize(pic(i),(96,96),interpolation=cv2.INTER_AREA) for i in [a,b]]
        g,h=[cv2.cvtColor(v,cv2.COLOR_RGB2GRAY).astype('float32') for v in (x,y)]
        corr=np.corrcoef(g.ravel(),h.ravel())[0,1]
        mae=np.abs(g-h).mean()
        pairs.append((corr,mae,a,b))
    pairs.sort(reverse=True)
    print(d,len(pairs),'top',pairs[:4],'corr>.97',sum(q[0]>.97 for q in pairs))
    table(out/f'{d}.csv',[dict(corr=c,mae=m,id1=a,id2=b) for c,m,a,b in pairs])
    if d=='Bench':pairs=pairs[:5]
    for k,batch in enumerate(batches(pairs,40)):
        canvas=Image.new('RGB',(800,1200),'white')
        for j,(c,m,a,b) in enumerate(batch):
            for h,i in enumerate([a,b]):
                x=j%4*200+h*100;y=j//4*120
                canvas.paste(Image.fromarray(pic(i)).resize((99,99)),(x,y+18))
                ImageDraw.Draw(canvas).text((x,y),str(i)+' '+str(round(c,3)),fill='black')
        canvas.save(out/f'{d}{k}.jpg',quality=92)
if __name__=='__main__':
    for d,key in [('Cyto','cytologia'),('BMC','bmc'),('Bench','wbcbench2026')]:run(d,key)
