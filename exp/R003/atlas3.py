"""Local-only galleries. Deterministic matching on the same target row."""
from diagnostic import *
from collect3 import panel,color,fx
from PIL import Image,ImageDraw,ImageFont
from class3 import features
FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
PAL=np.array([[21,35,54],[65,190,184],[164,118,240],[245,208,85],[221,87,83],[241,151,67]],np.uint8)
def tile(a,sz=110,mode=cv2.INTER_AREA):return cv2.resize(a,(sz,sz),interpolation=mode)
def pred_mask(y):return tile(PAL[y],mode=cv2.INTER_NEAREST)
def render(path,title,lines):
    h=151;w=117
    canvas=Image.new('RGB',(w*max(len(q) for q in lines)+10,36+h*len(lines)),(248,249,252))
    draw=ImageDraw.Draw(canvas)
    try:font=ImageFont.truetype(FONT,12)
    except OSError:font=ImageFont.load_default()
    draw.text((7,7),title,fill='#142a47',font=font)
    for j,line in enumerate(lines):
        for i,(a,label) in enumerate(line):
            x,y=8+w*i,32+h*j
            canvas.paste(Image.fromarray(tile(a)),(x,y))
            draw.multiline_text((x,y+111),label,font=font,fill='#142a47',spacing=1)
    canvas.save(path)
def heat(x,im):
    v=x.astype('f')
    a=cv2.resize((255*(v-v.min())/(np.ptp(v)+1e-12)).astype('uint8'),(110,110))
    return cv2.addWeighted(cv2.applyColorMap(a,cv2.COLORMAP_TURBO)[:,:,::-1],.6,tile(im),.4,0)
def maps(net,x,cls):
    if cls:
        store,h=tap(net)
        encode(net,x)
        h.remove()
        att,_=attn(store,16)
        return att.reshape(-1,16,16).cpu().numpy()
    z=F.normalize(encode(net,x,True).float(),dim=1)
    return (z*z[:,:,16:17,16:17]).sum(1).cpu().numpy()
def gallery(t,members,dest,base,features_root,net,focus,ck=None):
    dest.mkdir(exist_ok=True,parents=True)
    cls=t in INTRA or t in CROSS
    cross=t in CROSS or t.startswith('S')
    mode='zero_linear' if cross else 'full_linear'
    key='classification' if cls else 'white'
    if cls:
        cfg=json.loads(next(R.glob('E1/*freeze*/classification.json')).read_text())[t]
        src,d,names=cfg['src'],cfg['tgt'],cfg['classes']
    else:d='KRD' if t in ['KRD','S3'] else 'WB'
    df=meta(d)
    pred={m:pd.read_csv(base/m/key/t/f'{mode}.csv.gz') for m in members}
    ref=pred[focus]
    assert all(np.array_equal(ref.ix,v.ix) for v in pred.values())
    old=focus=='BloomS'
    others=['DINOv2','DINOv3','RedDino'] if old else [m for m in members if m!=focus]
    if cls:
        fail=ref.pred!=ref.y
        good=sum((pred[m].pred==ref.y).astype(int) for m in others)
        reverse=fail&(good==(len(others) if old else 1))
        score=ref.loss
    else:
        gain=pd.concat([pred[m].fg-ref.fg for m in others],axis=1).min(axis=1)
        reverse=gain>0
        score=-ref.fg
    picks={'reverse':(score if cls else gain)[reverse].nlargest(16).index}
    if old:
        picks.update(worst=score.nlargest(16).index,best=score.nsmallest(16).index,typical=(score-score.median()).abs().nsmallest(16).index)
    else:
        # Use the same model slots and row indices for the opposite direction.
        if cls:
            other=pred[others[0]]
            picks['opposite']=other.loss[(~fail)&(good==0)].nlargest(16).index
        else:
            picks['opposite']=gain[gain<0].nsmallest(16).index
        picks['typical']=(score-score.median()).abs().nsmallest(16).index
    if not cls:
        masks={m:np.load(base/m/key/f'{t}_pred.npy','r') for m in members}
    else:
        train=meta(src)
        tr,_=subset(t,src,train,'source' if t=='C12' else 'train')
        q=features(features_root,d)
        bank=F.normalize(features(features_root,src)[tr])
    for group,rows_ in picks.items():
        ref.iloc[rows_].to_csv(dest/f'{group}.csv',index=False)
        if not len(rows_):continue
        ix=ref.ix.to_numpy()[rows_]
        ids=df.row.to_numpy()[ix]
        orig=read_images(d,ids,224 if cls else 448)
        a=maps(net,torch.as_tensor(orig,device='cuda'),cls)
        if cls:
            nn=tr[(F.normalize(q[ix])@bank.T).argmax(1).cpu().numpy()]
            near=read_images(src,train.row.to_numpy()[nn],224)
            np.save(dest/f'{group}_neighbor.npy',nn)
        lines=[]
        for i,r in enumerate(rows_):
            line=[(orig[i],f'#{ix[i]} {d}\n'+(names[ref.y[r]][:16] if cls else 'original'))]
            if cls:
                line.append((near[i],f'{src} NN\n'+str(train.label.iloc[nn[i]])[:16]))
                for m in members:
                    j=int(pred[m].pred[r])
                    line.append((orig[i],f'{m} {pred[m].confidence[r]:.2f}\n'+names[j][:16]))
            else:
                y=maskfile(d)[ids[i]]
                k={'WB':6,'KRD':2,'S1':3,'S3':2}[t]
                y=mapping(d,k)[y]
                line.append((pred_mask(y),'GT'))
                for m in members:
                    line.append((pred_mask(masks[m][r]),f'{m}\nFG {pred[m].fg[r]:.3f}'))
                yp=masks[focus][r]
                true=np.isin(y,[1,2,5]);est=np.isin(yp,[1,2,5])
                err=np.zeros((*y.shape,3),np.uint8)
                err[true^est]=[238,86,65]
                err[true&est&(yp!=y)]=[65,207,219]
                line.append((tile(err),f'{focus} errors\nedge / inside'))
            line.append((heat(a[i],orig[i]),f'{focus}\n'+('CLS attention' if cls else 'center cosine')))
            lines.append(line)
        render(dest/f'{group}.png',f'{t}  |  {group}  |  {focus}  |  '+('GT, nearest source, predictions & confidence, attention' if cls else 'red: whole cell error   cyan: internal label error'),lines)
def color_cases(dest):
    for d in ['Ace8','WB']:
        folder=color/'BloomS'/('shift_'+d)
        cls=d=='Ace8'
        clean=pd.read_csv(folder/('clean_linear_0.csv.gz' if cls else 'WB_clean_linear.csv.gz'))
        worst=[]
        for name in DONORS:
            view=name+'1'
            df=pd.read_csv(folder/(f'{view}_linear_0.csv.gz' if cls else f'WB_{view}_linear.csv.gz'))
            delta=(df.loss-clean.loss).where((df.pred!=clean.pred)&(clean.pred==clean.y)) if cls else clean.whole-df.whole
            top=delta.dropna().nlargest(4).index.to_numpy()
            pix=torch.as_tensor(pixels(d)[pairs(d)['ids'][top]],device='cuda')
            changed=shift(pix,d,top,view).cpu().numpy()
            for j,i in enumerate(top):
                line=[(pix[j].cpu().numpy(),f'{d} #{i}\nclean'),(changed[j],name+' 1.0')]
                if cls:
                    line[0]=(line[0][0],f'#{i}  y={clean.y[i]}\np={clean.pred[i]}')
                    line[1]=(line[1][0],f'{name}\np={df.pred[i]}')
                else:
                    line.extend([(pred_mask(maskfile(d)[pairs(d)['ids'][i]]),'GT'),(pred_mask(np.load(folder/'clean.npy','r')[i]),'clean pred'),(pred_mask(np.load(folder/f'{view}.npy','r')[i]),'shifted pred')])
                worst.append(line)
        if worst:render(dest/f'shift_{d}.png',f'BloomS {d} / four donors',worst)
def make(dest,night=None):
    if night:
        net=model('B0',Path(json.loads((night/'progress.json').read_text())['trained']['B0'])/'ema4000.pt')
        for m in NEW[1:]:
            for t in ['KU','C4','C8','WB','S1','S3']:
                gallery(t,['B0',m],dest/m/t,night,night/'B0'/'extract'/'B0',net,'B0')
    else:
        net=model('BloomS')
        for t in ['KU','C4','WB','S1']:
            gallery(t,EXTERNAL,dest/t,panel,fx/'BloomS',net,'BloomS')
        color_cases(dest)
if __name__=='__main__':make(out,Path(sys.argv[1]) if len(sys.argv)>1 else None)
