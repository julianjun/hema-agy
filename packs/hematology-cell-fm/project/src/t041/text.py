"""Local-only text embedding. No remote code or access to target data during fitting."""
from .common import *
import torch
from torch.nn.functional import normalize

def encode_phrases(phrases):
    from open_clip.hf_model import HFTextEncoder
    from transformers import AutoTokenizer
    torch.set_num_threads(6)
    model=P.parent/'t041-lock/biomedclip'/C['e2']['clip']
    config=load(model/'open_clip_config.json')['model_cfg']
    opt=config['text_cfg']
    loc=Path.home()/'.cache/huggingface/hub'/('models--'+opt['hf_model_name'].replace('/','--'))
    loc=next(loc.glob('snapshots/*/config.json')).parent
    weights=model/'open_clip_pytorch_model.bin'
    with weights.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==C['e2']['sha256']
    state=torch.load(weights,map_location='cpu',weights_only=True)
    body=HFTextEncoder(str(loc),config['embed_dim'],pooler_type=opt['hf_pooler_type'],proj_type=opt['hf_proj_type'],pretrained=False)
    text={k[5:]:v for k,v in state.items() if k.startswith('text.')}
    info=body.load_state_dict(text,strict=False)
    assert not info.missing_keys and all(x.endswith(('position_ids','token_type_ids')) for x in info.unexpected_keys),info
    tok=AutoTokenizer.from_pretrained(str(model),local_files_only=True)
    body.eval().requires_grad_(False)
    vectors=[]
    with torch.inference_mode():
        for j in range(0,len(phrases),48):
            ids=tok(phrases[j:j+48],return_tensors='pt',padding=True,truncation=False)['input_ids']
            assert ids.shape[1]<=opt['context_length']
            vectors.append(normalize(body(ids),dim=-1).numpy())
    z=np.concatenate(vectors)
    assert z.shape==(len(phrases),512) and np.isfinite(z).all() and np.allclose(np.linalg.norm(z,axis=1),1,atol=1e-5)
    return z
if __name__=='__main__':
    z=encode_phrases(['a blood smear showing lymphocyte','a blood smear showing platelet'])
    assert not np.allclose(z[0],z[1])
    save(OUT/'metrics.json',dict(overall=dict(dimensions=z.shape[1],checked=len(z))))
