"""Synthetic throughput and checkpoint format smoke checks. No evaluation."""
from src.t038.core import *
seed()
logs=[]
for name in SCALED:
    m=backbone(name)
    n=518 if name.endswith('518') else 224
    bs=24 if n==518 else 128
    x=torch.randn(bs,3,n,n,device='cuda')
    with torch.no_grad(),torch.autocast('cuda',dtype=torch.bfloat16):
        y=m.forward_features(x)
        assert y['x_norm_patchtokens'].shape[1]==(n//14)**2 and y['x_prenorm'].isfinite().all()
        torch.cuda.synchronize(); t=time.monotonic()
        for _ in range(12):m.forward_features(x)
        torch.cuda.synchronize();rate=bs*12/(time.monotonic()-t)
        logs.append(dict(model=name,side=n,images_s=rate,sha=m._src))
        log('synthetic',name,rate)
    del m,x,y
csvwrite(OUT/'formats.csv',logs)
save(OUT/'metrics.json',{'overall':{'formats':len(logs)}})
