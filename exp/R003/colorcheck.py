"""Small input and activation checks, no test outcomes or tuning."""
from diagnostic import *
if __name__=='__main__':
    for name in EXTERNAL:
        net=model(name)
        torch.cuda.set_per_process_memory_fraction(.28)
        for d in ('EC','WB','ES','KU','Ace8'):
            ix=np.arange(3)
            x=torch.as_tensor(pixels(d)[pairs(d)['ids'][ix]],device='cuda')
            for key in views(False):
                y=shift(x,d,ix,key)
                assert y.shape==x.shape and y.dtype==torch.uint8 and y.float().std()>0
                if key=='self':assert (x.float()-y.float()).abs().max()<=1
            n=size(name,d) if d in ['WB','ES'] else 224
            a=resize(y,n)
            trace,hooks=layers(net)
            if trace is not None and hasattr(net,'blocks'):store,handle=tap(net)
            f=encode(net,a,d in ['WB','ES'])
            for h in hooks:h.remove()
            if hasattr(net,'blocks'):
                handle.remove()
                at,dis=attn(store,n//(16 if name in ('MAE','DINOv3') else 14))
                assert len(trace)==12 and (at.sum(1)-1).abs().max()<1.e-5
            assert f.isfinite().all()
            print(name,d,tuple(f.shape))
        del net
    (out/'complete').touch()
