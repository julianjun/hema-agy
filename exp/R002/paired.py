"""Fixed WB sample IDs for paired stress-test diagnostics. Read-only scores."""
from facts import *
from PIL import ImageFont
import torch
from views import jitter
def pair():
    wbpath=source('WB')
    rows=read(wbpath/'WB.json')
    ids=[j for j,r in enumerate(rows) if r['split']=='test']
    keys=[int(rows[i]['id']) for i in ids]
    z=pd.DataFrame({'index':ids},index=keys)
    for m in models:
        df=csv(shift(m,'WB')/'per_sample.csv.gz')
        for v in ('clean','jitter_2.0'):
            t=df[df.view==v].set_index('id')
            assert t.index.tolist()==keys
            z[m+'_'+v]=t.dice
        z[m+'_flip']=t.flip
    save(z.reset_index(names='id'),'WB_paired.csv')
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
    palette=np.array([[15,20,31],[242,172,50],[89,127,230]],np.uint8)
    for tag,sub in [('extreme',z.nlargest(16,'BloomS_flip')),('typical',z.sort_values('BloomS_flip').iloc[1541:1557])]:
        idx=sub['index'].to_numpy()
        x=torch.as_tensor(images('WB')[idx],device='cuda')
        y=jitter(x,idx,2.)
        assert np.allclose((y.float()-x).abs().mean((1,2,3)).cpu().numpy(),t.loc[sub.index,'mae'],atol=.0002)
        palette_y=np.array([0,1,2,0,0,1])[np.load(wbpath/'WB_mask.npy','r')[idx]]
        canvas=Image.new('RGB',(1080,16*108+52),'white')
        pen=ImageDraw.Draw(canvas)
        pen.text((8,10),'WB ID       Input          Jitter 2x       Truth          Foreground Dice after jitter (%)',fill='black',font=font)
        for j,m in enumerate(['BloomS']+new):pen.text((428+j*108,31),m,fill='black',font=font)
        for i,(key,row) in enumerate(sub.iterrows()):
            yy=52+i*108
            pen.text((8,yy+30),str(key),font=font,fill='black')
            for k,pix in enumerate([x[i].cpu().numpy(),y[i].cpu().numpy(),palette[palette_y[i]]]):
                canvas.paste(Image.fromarray(pix).resize((100,100)),(86+k*108,yy))
            for j,m in enumerate(['BloomS']+new):
                val=100*row[m+'_jitter_2.0']
                pen.text((428+j*108,yy+35),f'{val:.2f}',font=font,fill='#182d41')
        canvas.save(out/f'WB_{tag}.png')
        print(tag,sub.BloomS_flip.min(),sub.BloomS_flip.max())
if __name__=='__main__':pair()
