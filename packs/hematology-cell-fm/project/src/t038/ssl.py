"""Single-device short continuation. No edits to either upstream repository.
The class and masked-patch objectives follow marrlab/DinoBloom 6c5e86d.
One microbatch defines the neighbours and the assignment matrix.
"""
from .core import *
import copy,subprocess
from dinov2.layers.dino_head import DINOHead
S=CFG['ssl']
def new_student(aux):
    model=backbone('dino-s',training_start=True)
    d=model.embed_dim
    net=nn.ModuleDict(dict(body=model,dino=DINOHead(d,S['prototypes']),ibot=DINOHead(d,S['prototypes'])))
    if aux:net['aux']=nn.Linear(d,1)
    return net.cuda().requires_grad_(True)

@torch.no_grad()
def sinkhorn(logit,temp):
    # In-place row / column scalings; intermediate constants cancel.
    q=logit.float().div_(temp).exp_()
    for _ in range(3):
        q.div_(q.sum(0,keepdim=True).clamp_min_(1e-20))
        q.div_(q.sum(1,keepdim=True).clamp_min_(1e-20))
    return q
def koleo(z):
    z=F.normalize(z.float())
    with torch.no_grad():
        dots=z@z.T
        ids=dots.fill_diagonal_(-2).argmax(1)
    return -(F.pairwise_distance(z,z[ids],eps=1e-8)+1e-8).log().mean()
def masked_ce(x,target,counts,ii):
    # Soft targets, inverse per-view mask counts; keep reductions in FP32.
    weights=(1./counts.clamp_min(1).float())[ii//256]
    return -((F.log_softmax(x.float()/.1,-1)*target).sum(1)*weights).sum()/len(counts)
def forward(student,teacher,arm,batch,temp):
    glob,local,mask,idx,aux=batch
    width=S['micro']
    g=norm(glob);l=norm(local)
    with torch.no_grad(),torch.autocast('cuda',dtype=torch.bfloat16):
        ref=teacher['body'].forward_features(g)
        tc=teacher['dino'](ref['x_norm_clstoken'])
        tp=teacher['ibot'](ref['x_norm_patchtokens'].flatten(0,1).index_select(0,idx))
    tc=sinkhorn(tc,temp).view(2,width,-1).flip(0)
    tp=sinkhorn(tp,temp)
    with torch.autocast('cuda',dtype=torch.bfloat16):
        stu=student['body'].forward_features(g,masks=mask)
        tok=stu['x_norm_patchtokens']
        loc=student['body'].forward_features(l)['x_norm_clstoken']
        c=stu['x_norm_clstoken']
        sc=student['dino'](torch.cat([c,loc]))
        sp=student['ibot'](tok.flatten(0,1).index_select(0,idx))
        if arm in ('F2','F3'):seg=student['aux'](tok).float().squeeze(-1)
    cs=F.log_softmax(sc.float()/.1,-1)
    lg=-(cs[:2*width]*tc.flatten(0,1)).sum(1).mean()*.5
    ll=lg.new_zeros(())
    if arm=='B':
        # Sum the 16 pair means, divide the local term alone by 18.
        ll=-(cs[2*width:].reshape(8,width,-1)*tc.sum(0)[None]).sum()/(width*18)
    reg=lg.new_zeros(()) if arm=='C' else .1*sum(koleo(v) for v in c.chunk(2))
    ib=masked_ce(sp,tp,mask.sum(1),idx)
    fg=lg.new_zeros(())
    if arm in ('F2','F3'):
        # Per-patch valid and positive area; ignored pixels never enter either loss.
        pos,valid=aux.float().unbind(1)
        den=valid.sum().clamp_min(1.)
        bce=((F.softplus(seg)*valid-seg*pos).sum()/den)
        prob=seg.sigmoid()
        dice=1-(2*(prob*pos).sum()+1)/((valid*prob).sum()+pos.sum()+1)
        fg=.2*(bce+dice)*.5
    return torch.stack([lg,ll,reg,ib,fg])
class State:
    def __init__(self,arm):
        seed()
        self.arm=arm
        self.student=new_student(arm in ('F2','F3')).train()
        self.teacher=new_student(False).eval().requires_grad_(False)
        self.teacher.load_state_dict({k:v for k,v in self.student.state_dict().items() if not k.startswith('aux.')})
        self.ema=[(v,dict(self.student.named_parameters())[k]) for k,v in self.teacher.named_parameters()]
        self.initial={k:v.detach().clone() for k,v in self.student.named_parameters()}
        pg={}
        for name,p in self.student.named_parameters():
            key=(.2 if 'patch_embed' in name else 1.,p.ndim>1 and not name.endswith('bias'),'last_layer' in name)
            pg.setdefault(key,[]).append(p)
        groups=[dict(params=pp,mul=mul,decay=wd,freeze=fr) for (mul,wd,fr),pp in pg.items()]
        self.opt=torch.optim.AdamW(groups,fused=True,lr=S['peak_lr'])
    def step(self,it,itr,factor=1.):
        opt=self.opt;opt.zero_grad(set_to_none=True)
        updates=S['updates'];cos=(1+math.cos(math.pi*(it-1)/updates))*.5
        mom=1-.006*cos;wd=.2-.16*cos
        temp=.04+.03*min(1.,(it-1)/119)
        lr=S['peak_lr']*factor*min(it/100,1.)
        for g in opt.param_groups:
            g['lr']=0. if g['freeze'] and it<=4 else lr*g['mul']
            g['weight_decay']=wd if g['decay'] else 0.
        running=0
        for _ in range(S['batch']//S['micro']):
            b=[x.cuda(non_blocking=True) for x in next(itr)]
            a=forward(self.student,self.teacher,self.arm,b,temp)
            running=running+a.detach()
            (a.sum()/8).backward()
        grads=[]
        for module in self.student.values():grads.append(nn.utils.clip_grad_norm_(module.parameters(),3.))
        opt.step()
        with torch.no_grad():
            torch._foreach_lerp_([a for a,b in self.ema],[b.detach() for a,b in self.ema],1-mom)
        v=torch.cat([running/8,torch.stack(grads)]).tolist()
        return dict(step=it,lr=lr,ema=mom,temp=temp,wd=wd,global_loss=v[0],local=v[1],koleo=v[2],ibot=v[3],aux=v[4],grad=max(v[5:]))
    @torch.no_grad()
    def changes(self):
        record={}
        for tag in self.student.keys():
            q=[(v,self.initial[k]) for k,v in self.student.named_parameters() if k.startswith(tag+'.')]
            record['relative_'+tag]=float((sum((v-z).square().sum() for v,z in q)/sum(z.square().sum() for v,z in q)).sqrt())
        return record
def smoke():
    # Synthetic data only. No training or validation images are read.
    import itertools
    seed();out=[]
    for arm in ['B','F3']:
        obj=State(arm);w=16
        g=torch.randint(0,256,(32,3,224,224),dtype=torch.uint8,device='cuda')
        l=torch.randint(0,256,(128 if arm=='B' else 16,3,98,98),dtype=torch.uint8,device='cuda')
        mask=torch.zeros(32,256,device='cuda',dtype=torch.bool);mask[:16,:77]=True
        idx=mask.flatten().nonzero().flatten()
        fg=torch.full((32,2,256),.3,device='cuda');fg[:,1]=1.
        gen=itertools.repeat((g,l,mask,idx,fg))
        torch.cuda.reset_peak_memory_stats()
        for it in range(1,6):
            t=time.monotonic();record=obj.step(it,gen);torch.cuda.synchronize()
            assert np.isfinite(list(record.values())).all()
            sec=time.monotonic()-t
            log('synthetic step',arm,it,round(sec,3),'peak',torch.cuda.max_memory_allocated()/1e9)
            out.append(dict(arm=arm,step=it,seconds=sec,peak=torch.cuda.max_memory_allocated()))
        diff=obj.changes();assert diff['relative_body']>0
        del obj;gc.collect();torch.cuda.empty_cache()
    csvwrite(OUT/'timing.csv',out);save(OUT/'metrics.json',{'overall':{'verified_steps':len(out)}})


from PIL import Image, ImageOps
import torchvision.transforms as T
import importlib.util
from .io38 import decode
_spec=importlib.util.spec_from_file_location('masking38',Path.home()/'models/dinobloom/source/facebookresearch-dinov2-7764ea0/dinov2/data/masking.py')
_masks=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(_masks)
class Streams:
    def __init__(self,job):
        self.job=job
        self.data={}
        for name in (['singles'] if job=='e4' else ['bmcell','tiles','fg']):
            # Sequential read once; workers share the immutable array on Linux.
            z=np.fromfile(BAG/(name+'.bin'),np.uint8)
            if name in ('tiles','fg'):z=z.reshape((102400,224,224,-1))
            self.data[name]=z
            if name in ('singles','bmcell'):self.data[name+'-index']=load(BAG/(name+'-index.json'))
        log('stream cache loaded',job)
    def get(self,name,i):
        if name=='tiles':return self.data[name][i],self.data['fg'][i,:,:,0]
        start,h,w=self.data[name+'-index'][i]
        return self.data[name][start:start+h*w*3].reshape(h,w,3),None
class Views:
    def __init__(self,arm,data):
        self.arm=arm;self.data=data
        self.kind='singles' if data.job=='e4' else 'bmcell' if arm=='F0' else 'tiles'
        n=102400 if self.kind=='tiles' else len(data.data[self.kind+'-index'])
        rng=np.random.default_rng(SEED)
        self.ix=np.concatenate([rng.permutation(n) for _ in range(math.ceil(102400/n))])[:102400]
        self.color=T.Compose([T.RandomApply([T.ColorJitter(.4,.4,.2,.1)],p=.8),T.RandomGrayscale(p=.2)])
        self.masker=_masks.MaskingGenerator(16,max_num_patches=128)
        self.loc=8 if arm=='B' else 1
    def __len__(self):return len(self.ix)//16
    def augment(self,x,mask,k):
        n=224 if k<2 else 98
        area=(.32,1.) if k<2 else (.05,.32)
        i,j,h,w=T.RandomResizedCrop.get_params(x,area,(.75,4/3))
        flips=[op for op in (Image.Transpose.FLIP_LEFT_RIGHT,Image.Transpose.FLIP_TOP_BOTTOM,Image.Transpose.ROTATE_90) if random.random()<.5]
        def geo(im,inter):
            a=im.crop((j,i,j+w,i+h)).resize((n,n),inter)
            for op in flips:a=a.transpose(op)
            return a
        im=self.color(geo(x,Image.Resampling.BICUBIC))
        # Upstream GaussianBlur uses RandomApply(p=1-p).
        a=np.asarray(im)
        if random.random()<(0. if k==0 else .9 if k==1 else .5):
            a=cv2.GaussianBlur(a,(9,9),random.uniform(.1,2))
        if k==1 and random.random()<.2:a=np.where(a>=128,255-a,a)
        gt=None
        if mask is not None and k<2:
            b=np.asarray(geo(mask,Image.Resampling.NEAREST))
            fg=(b==1).astype(np.float32)
            ok=(b!=255).astype(np.float32) if self.arm=='F3' else np.ones_like(fg)
            gt=np.stack([fg,ok]).reshape(2,16,14,16,14).mean((2,4)).reshape(2,256)
        return a,gt
    def __getitem__(self,j):
        glob=[[],[]];loc=[[] for _ in range(self.loc)];aux=[[],[]]
        for t in range(16):
            a,b=self.data.get(self.kind,self.ix[j*16+t])
            x=Image.fromarray(a)
            gt=Image.fromarray(b) if self.arm in ('F2','F3') else None
            # Extra local views cannot shift the global RNG stream of the next sample.
            s=(j*16+t+1)*314159+42;random.seed(s);torch.random.default_generator.manual_seed(s)
            for k in range(2):
                v,mask=self.augment(x,gt,k)
                glob[k].append(v)
                if mask is not None:aux[k].append(mask)
            for k in range(self.loc):loc[k].append(self.augment(x,None,2)[0])
        random.seed(100000000+j)
        mm=[self.masker(int(256*(.1+(i+random.random())*.025))) for i in range(16)]
        mm+=[np.zeros((16,16),bool) for _ in range(16)];random.shuffle(mm)
        mask=torch.from_numpy(np.stack(mm)).flatten(1)
        def pack(v):return torch.from_numpy(np.concatenate(v)).permute(0,3,1,2)
        return pack(glob),pack(loc),mask,mask.flatten().nonzero().flatten(),torch.from_numpy(np.concatenate(aux)) if aux[0] else torch.zeros(0)
def train_arm(arm,data,folder,scale=1.):
    seed()
    view=Views(arm,data)
    loader=torch.utils.data.DataLoader(view,batch_size=None,num_workers=12,prefetch_factor=3,pin_memory=True,generator=torch.Generator().manual_seed(SEED))
    itr=iter(loader);state=State(arm)
    job=data.job
    probes=np.stack([cv2.resize(data.get(view.kind,i)[0],(224,224)) for i in view.ix[:256]])
    output=folder/(arm if scale==1 else arm+'-retry')
    output.mkdir(exist_ok=True)
    def checksum(i):
        return rank(features(state.teacher['body'],probes))
    start=checksum(0)
    record=[dict(step=0,rank=start,arm=arm,order=sha(view.ix.tobytes()),micro=16,accumulation=8,seed=42,local_crops=view.loc,global_divisor=4,local_divisor=18 if arm=='B' else 0,koleo_weight=.0 if arm=='C' else .1,ibot_weight=1.)]
    log(arm,'init',record[0], 'lr_mul',scale)
    checkpoints=[];begin=time.monotonic()
    torch.cuda.reset_peak_memory_stats()
    for it in range(1,S['updates']+1):
        row=state.step(it,itr,scale);row['arm']=arm;record.append(row)
        unstable=not np.isfinite([row[k] for k in ['global_loss','local','koleo','ibot','aux','grad']]).all()
        if it in (1,10,25,50,75,100,400,800) and not unstable:
            row['rank']=checksum(it)
            row.update(state.changes())
            if it<=100 and row['rank']<.5*start:unstable=True
        if it%25==0 or it in (1,10) or unstable:
            row['seconds']=round(time.monotonic()-begin,2)
            row['peak_gb']=round(torch.cuda.max_memory_allocated()/1e9,3)
            log(arm,it,'seconds',row['seconds'],'globals',row['global_loss'],'local',row['local'],'ibot',row['ibot'],'aux',row['aux'],'rank',row.get('rank'))
            csvwrite(OUT/(output.name+'-updates.csv'),record)
        if unstable:
            raise FloatingPointError(f'{arm} step {it}')
        if it==800 or (it==400 and job=='e4'):
            path=output/f'teacher-{it}.pt'
            torch.save(state.teacher['body'].state_dict(),path)
            checkpoints.append((arm+'-'+str(it) if job=='e4' else arm,path))
    return checkpoints
def continuation(r):
    from .classify import routine
    from .dense import runprobe
    job=r.job
    if job=='e5':
        audit=meta('ignore');log('training mask summary',audit);save(OUT/'ignoring.json',audit)
    # Retry can use only this experiment's fully completed fixed-step trajectories.
    # Require an explicit command-line environment flag and all of the original step logs.
    resume=os.environ.get('T038_SAVED_TEACHERS')==os.environ['RH_EXP_ID']
    data=None if resume else Streams(job)
    checkpoints=[('base',None)]
    for arm in S['arms'][job]:
        if resume:
            with (OUT/(arm+'-updates.csv')).open() as file:
                hist=list(csv.DictReader(file))
            assert [int(row['step']) for row in hist]==list(range(801))
            assert int(hist[0]['seed'])==SEED and int(hist[0]['micro'])==16
            assert all(abs(float(row['lr'])-S['peak_lr'])<1e-12 for row in hist[100:])
            for it in ([400,800] if job=='e4' else [800]):
                path=r.private/arm/f'teacher-{it}.pt'
                assert path.is_file()
                log('reuse fixed snapshot within experiment',arm,it)
                checkpoints.append((arm+'-'+str(it) if job=='e4' else arm,path))
            continue
        failed=False
        try:ck=train_arm(arm,data,r.private)
        except FloatingPointError as e:
            log('unstable',str(e));failed=True
        if failed:
            gc.collect();torch.cuda.empty_cache()
            try:ck=[(key+'_retry',path) for key,path in train_arm(arm,data,r.private,1/3)]
            except FloatingPointError as e:log('aborted arm',str(e));continue
        checkpoints.extend(ck)
        gc.collect();torch.cuda.empty_cache()
    del data;gc.collect()
    for name,path in checkpoints:
        net=backbone('dino-s',True,path)
        r.weights[name]=net._src
        routine(r,name,net,job=='e4')
        for key in (['att','bm'] if job=='e4' else ['att','bm','krd']):
            runprobe(r,name,net,key,full=job=='e5')
        r.flush()
        del net;torch.cuda.empty_cache()

