from encoder import *
from objectives import attention
import types
import numpy as np
R=Path('runs/R003')
EXTERNAL=['DINOv2','BloomS','DINOv3','RedDino','BloomB','MAE','ResNet50']
NEW=['B0','V1','V2','V3','V4','V5']
def size(m,d):
    return (512 if m in ('DINOv3','MAE','ResNet50') else 448)//(2 if d=='ES' else 1)
def model(m,ck=None):
    torch.cuda.set_per_process_memory_fraction(.56)
    torch.set_num_threads(1)
    m=m.split("-")[0]
    if m=='MAE':
        net=timm.create_model('vit_base_patch16_224',num_classes=0,dynamic_img_size=True)
        state=torch.load(next(R.glob('E1/*weights/mae.pth')),map_location='cpu',weights_only=True)
        state=state.get('model',state)
        missing,extra=net.load_state_dict(state,strict=False)
        print('MAE',missing,extra[:6])
        assert not missing and all(k.startswith(('decoder','mask_token')) for k in extra)
        return net.eval().requires_grad_(False).cuda()
    net=build(m if m in EXTERNAL else 'DINOv2')
    if ck:net.load_state_dict(torch.load(ck,map_location='cpu',weights_only=True),strict=True)
    if m in ['BloomS','BloomB','DINOv2']+NEW:
        for b in net.blocks:b.attn.forward=types.MethodType(attention,b.attn)
    return net
def check():
    import cv2
    net=model('MAE')
    x=np.load(next(R.glob('E1/*red/EC.npy')),'r')[:3]
    for side in (224,256,512):
        a=torch.as_tensor(np.stack([cv2.resize(i,(side,side),interpolation=cv2.INTER_CUBIC) for i in x]),device='cuda')
        z=encode(net,a,side!=224)
        print(side,z.shape,z.std().item())
        assert z.isfinite().all() and z.std()>0
        if side!=224:assert z.shape[-1]==side//16
if __name__=='__main__':check()
