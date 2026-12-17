import sys,os,hashlib
from pathlib import Path
import torch,timm
from torch.nn import functional as F
from safetensors.torch import load_file
home=Path.home()/'home/hema-foundation'
base=home/'models'
models=['BloomS','BloomB','DINOv2','DINOv3','RedDino','ResNet50']
v3='vit_small_patch16_dinov3.lvd1689m'
def convert_hf(state):
    out={}
    keys={'embeddings.cls_token':'cls_token','embeddings.mask_token':'mask_token',
          'embeddings.position_embeddings':'pos_embed','embeddings.patch_embeddings.projection.weight':'patch_embed.proj.weight',
          'embeddings.patch_embeddings.projection.bias':'patch_embed.proj.bias','layernorm.weight':'norm.weight','layernorm.bias':'norm.bias'}
    for k,v in keys.items():out[v]=state[k]
    for i in range(12):
        a=f'encoder.layer.{i}.';b=f'blocks.{i}.'
        for suffix in ['weight','bias']:
            out[b+'attn.qkv.'+suffix]=torch.cat([state[a+'attention.attention.'+q+'.'+suffix] for q in ['query','key','value']])
        for src,dst in [('attention.output.dense','attn.proj'),('norm1','norm1'),('norm2','norm2'),('mlp.fc1','mlp.fc1'),('mlp.fc2','mlp.fc2')]:
            for suffix in ['weight','bias']:out[b+dst+'.'+suffix]=state[a+src+'.'+suffix]
        for j in [1,2]:out[b+f'ls{j}.gamma']=state[a+f'layer_scale{j}.lambda1']
    assert len(state)==len(out)+12*4, (len(state),len(out)) # Separate Q/K/V become fused QKV.
    return out

def build(name):
    torch.manual_seed(2026)
    if name.startswith('Bloom') or name=='DINOv2':
        sys.path.insert(0,str(home/'third_party/DinoBloom'))
        from dinov2.hub.backbones import dinov2_vits14,dinov2_vitb14
        if name=='DINOv2':
            net=dinov2_vits14(pretrained=False,img_size=518)
            state=convert_hf(load_file(base/'dinov2/small/model.safetensors'))
        else:
            net=(dinov2_vits14 if name[-1]=='S' else dinov2_vitb14)(pretrained=False,img_size=224)
            raw=torch.load(base/f'dinobloom/DinoBloom-{name[-1]}.pth',map_location='cpu',weights_only=True)['teacher']
            state={k[9:]:v for k,v in raw.items() if k.startswith('backbone.')}
    elif name.startswith('Red'):
        net=timm.create_model('vit_small_patch14_dinov2',img_size=224,dynamic_img_size=True,num_classes=0)
        state=load_file(base/'reddino/small/model.safetensors')
    elif name=='DINOv3':
        net=timm.create_model(v3,img_size=224,dynamic_img_size=True,num_classes=0)
        path=next(Path('runs/R001/E4').glob('*/dino3.safetensors'))
        assert hashlib.sha256(path.read_bytes()).hexdigest()=='2a1ec16ae28ffa07bc0ead0241ee7df9fc26451fe6f9f839b7b3afa0a906b040'
        state=load_file(path)
    else:
        from torchvision.models import resnet50
        net=resnet50()
        state=torch.load(base/'dependencies/resnet50/resnet50-0676ba61.pth',map_location='cpu',weights_only=True)
    net.load_state_dict(state,strict=True)
    return net.requires_grad_(False).eval().cuda()

def side(name):
    return 224 if name=='Red224' else 512 if name in ('DINOv3','ResNet50') else 448

@torch.no_grad()
def encode(net,x,dense=False):
    x=x.permute(0,3,1,2).float()/255
    x=(x-x.new_tensor([.485,.456,.406])[None,:,None,None])/x.new_tensor([.229,.224,.225])[None,:,None,None]
    with torch.autocast('cuda',dtype=torch.float16):
        if not hasattr(net,'forward_features'):
            y=net.layer3(net.layer2(net.layer1(net.maxpool(net.relu(net.bn1(net.conv1(x)))))))
            z=net.layer4(y)
            return torch.cat([y,F.interpolate(z,size=y.shape[2:],mode='bilinear')],1) if dense else net.avgpool(z).flatten(1).float()
        y=net.forward_features(x)
        if isinstance(y,dict):
            if not dense:return y['x_norm_clstoken'].float()
            z=y['x_norm_patchtokens']
        else:
            if not dense:return y[:,0].float()
            z=y[:,net.num_prefix_tokens:]
        n=int(z.shape[1]**.5)
        return z.transpose(1,2).reshape(len(x),-1,n,n).half()

if __name__=='__main__':
    import cv2,traceback
    im=cv2.imread(str(next(Path('runs/R001/E1').glob('*unpack/Train/*/*.jpg'))))[:,:,::-1]
    print(torch.__version__,timm.__version__,v3)
    errors=[]
    for name in models:
        try:
            net=build(name)
            for dense in [False,True]:
                n=side(name) if dense else 224
                y=encode(net,torch.tensor(cv2.resize(im,(n,n))[None],device='cuda'),dense)
                print(name,n,y.shape,y.float().std().item())
                assert y.isfinite().all() and y.std()>0
        except Exception:
            traceback.print_exc()
            errors.append(name)
    assert not errors, errors
