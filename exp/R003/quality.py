from pair import *
from hema_pretrain.od import fit_bases
def quality():
    dest=next(Path('runs/R003/E2').glob('*pairs/ready')).parent
    limit(1.)
    for d in ['EC','ES','WB','KU','Ace8']:
        obj=dict(np.load(dest/f'{d}.npz'))
        bad=np.where(~obj['ok'])[0]
        print(d,len(bad),np.isfinite(obj['w']).all())
        if len(bad):
            assert d=='ES'
            pix=np.load(next(Path('runs/R003/E1').glob('*red/ES.npy')),'r')[obj['ids'][bad]]
            print('row',obj['ids'][bad],obj['w'][bad])
            x=torch.tensor(pix,device='cuda')
            v=x.flatten(1,2)
            keep=(-(v.float()/255).clamp_min(1/255).log()).square().sum(-1)>.15**2
            print('OD pixels',keep.sum(1))
            w,valid=fit_bases(v[keep].unsqueeze(0),keep.sum(1))
            print('all eligible',w,valid)
            if not valid.all():w,valid=fit_bases(v,torch.tensor([6400],device=x.device))
            print('final',w,valid)
            assert valid.all()
            obj['w'][bad]=w.cpu().numpy()
            stats=[]
            for k in DONORS:
                for alpha in [0.,.5,1.]:
                    m,z=transfer(x.permute(0,3,1,2),w,torch.tensor(obj[k][bad],device='cuda'),alpha)
                    stats.append([int(obj['ids'][bad][0]),k,alpha,*z.tolist()[0]])
            np.savez(out/f'{d}.npz',**obj)
            pd.DataFrame(stats,columns='row donor alpha residual clip mae'.split()).to_csv(out/'refit.csv',index=False)
if __name__=='__main__':quality()
