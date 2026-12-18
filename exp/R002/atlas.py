"""Inventory the frozen R001/R002 inputs, without fitting models or reading weights.

From project root with DL Python: python exp/R002/atlas.py
Only the aggregate snapshot goes to static/. Local medical images stay in runs/.
"""
import csv
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
import pyarrow.parquet as pq
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'R001'))
os.environ.setdefault('LAB_RUN_DIR', 'runs/_samples')
from data import read, root, rows

FIRST = Path('runs/R001')
POOL = Path('runs/R002/E1/20261218-020622-pool')
NIGHT = Path('runs/R002/E4/20261218-023200-night')
STATIC = Path('lab/dashboard/static')
SEG = {'WB':'wbcatt-plus', 'RG':'raabin-wbc', 'D1':'sslseg', 'D2':'sslseg',
       'Nu':'nuclick-wbc', 'KRD':'krd-wbc', 'BM49':'bm-cells49', 'BBBC':'bbbc041seg'}
CLS = {'Ace':'acevedo-pbc', 'Ace8':'acevedo-pbc', 'Ra':'raabin-wbc', 'KU':'ku-optofil-pbc',
       'HR':'hrls', 'AML':'aml-matek', 'MLL':'mll23', 'BMC':'bmc', 'MDS':'mds-bm',
       'Bench':'wbcbench2026', 'Cyto':'cytologia'}
DEVICES = {f'{m}_{mag}X_C{c}':'leukemiaattri' for mag in [100,40] for m in 'HL' for c in '12'}
EXTRA = ['aml-hehr','warty-pig','bccd','lisc','aslan-bcdd','raabin-leukemia']
SLUG = {**SEG, **CLS, **DEVICES, **{k:k for k in EXTRA}}
PALETTE = np.array([[20,28,45],[255,165,40],[43,151,255],[64,210,120],[232,74,108],[236,228,209]],np.uint8)


def only(pattern):
    path, = FIRST.glob(pattern)
    return path


def original(d,r):
    a,f = r['archive'],r['file']
    if a.endswith('.parquet'):
        i = int(f)
        for batch in pq.ParquetFile(root/a).iter_batches(8 if d=='warty-pig' else 512, columns=['image']):
            if i < len(batch):
                return Image.open(BytesIO(batch.column(0)[i].as_py()['bytes'])).convert('RGB')
            i -= len(batch)
        raise IndexError(f)
    if d=='lisc' and not zipfile.is_zipfile(root/a):
        b = subprocess.check_output(['bsdtar','-xOf',str(root/a),'--',f])
    elif d=='raabin-leukemia':
        part,name = f.split('!')
        p = root/d/'data/LeukemiaData'/part
        if zipfile.is_zipfile(p):
            with zipfile.ZipFile(p) as z:
                b = z.read(name)
        else:
            b = subprocess.check_output(['bsdtar','-xOf',str(p),'--',name])
    else:
        b = read(a,f)
    return Image.open(BytesIO(b)).convert('RGB')


def mapped(d,y):
    if d=='WB':
        return np.array([0,1,2,0,0,1],np.uint8)[y]
    return y


def metrics(d,y):
    """Per image, at the common cache resolution before model-specific resize."""
    z = mapped(d,y)
    fg = (z>0).astype('uint8')
    n,_,stats,_ = cv2.connectedComponentsWithStats(fg, connectivity=8)
    parts = int((stats[1:,cv2.CC_STAT_AREA]>=256).sum())
    return (fg.mean()*100, (z==2).mean()*100, parts, n==1,
            bool(fg[0].any() or fg[-1].any() or fg[:,0].any() or fg[:,-1].any()))


def distribution(values):
    return [round(float(x),2) for x in np.percentile(values,[10,50,90])]


def summary(a):
    return dict(area=distribution(a[:,0]), nucleus=distribution(a[:,1]),
                multi=int((a[:,2]>=2).sum()), blank=int(a[:,3].sum()), edge=int(a[:,4].sum()))


def example(d,folder,r,i,x,y):
    im = original(d,r)
    w,h = im.size
    def put(name,img):
        img.save(folder/f'{i}-{name}.png')
    if 'bbox' in r:
        l,t,u,v = r['bbox']
        ImageDraw.Draw(im).rectangle((l,t,u-1,v-1),outline='#00bd92',width=3)
    im.thumbnail((1050,1050))
    put('raw',im)
    put('cache',Image.fromarray(x))
    if y is not None:
        z = mapped(d,y)
        for key,m in [('mask',z),('bin',(z>0).astype('uint8')),('six',y)]:
            if key=='six' and d!='WB': continue
            if key=='bin' and z.max()<2: continue
            overlay = np.where(m[:,:,None]>0, x*.43+PALETTE[m]*.57, x).astype('uint8')
            put(key,Image.fromarray(overlay))
            put(key+'Only',Image.fromarray(PALETTE[m]))
    return dict(i=int(i), size=f'{w}×{h}', label=r['label'] if d in CLS or d in DEVICES else '',
                five=r.get('five',''), box=r.get('bbox',[]))


def describe(d, pool):
    slug = SLUG[d]
    folder = Path('runs/_samples')/slug/'atlas'/d
    folder.mkdir(parents=True,exist_ok=True)
    if d in EXTRA:
        path = POOL/'train_pool_100k.parquet'
        records = pool
        sizes = {r[0]:r[5]+'×'+r[6] for r in rows(d)}
        ids = [i for i,r in enumerate(pool) if r['source']==d]
        images = np.load(POOL/'images.npy','r')
    else:
        path = only('E1/*-shared/AML.ok' if d=='AML' else f'E*/*/{d}.ok').with_suffix('.json')
        records = json.loads(path.read_text())
        skip = set()
        if d in ('Cyto','BMC'):
            skip = set(json.loads(only(f'E4/*-embeddings/{d}_isolated.json').read_text()))
        ids = [i for i,r in enumerate(records) if r['id'].split('_')[0] not in skip]
        images = np.load(path.with_suffix('.npy'),'r')
    assert len(images)==len(records)
    masks = np.load(path.with_name(d+'_mask.npy'),'r') if d in SEG else None
    result = dict(slug=slug,path=str(path),splits={})
    groups = defaultdict(list)
    for i in ids:
        groups[records[i]['split']].append(i)
    for s,indices in groups.items():
        entries = [records[i] for i in indices]
        info = dict(n=len(indices),examples=[])
        result['splits'][s] = info
        if d=='RG':
            dims = Counter('×'.join(map(str,Image.open(r['file']).size)) for r in entries)
        elif d in EXTRA:
            dims = Counter(sizes[r['id']] for r in entries)
        else:
            dims = Counter(str(r['width'])+'×'+str(r['height']) for r in entries)
        info['size'],info['common'] = dims.most_common(1)[0]
        if 'bbox' in entries[0]:
            b = np.array([r['bbox'] for r in entries])
            info['width'] = distribution(b[:,2]-b[:,0])
            info['height'] = distribution(b[:,3]-b[:,1])
            info['parents'] = len({r['file'] for r in entries})
        if masks is not None:
            a = np.asarray([metrics(d,masks[i]) for i in indices])
            info.update(summary(a))
            order = np.argsort(a[:,0],kind='stable')
            chosen = [indices[order[round((len(order)-1)*p)]] for p in [.5,.1,.9,0,1]]
        elif d in EXTRA:
            chosen = indices[:3]
        else:
            info['labels'] = dict(Counter(r['label'] for r in entries))
            info['five'] = dict(Counter(r['five'] for r in entries if r['five']))
            info['mapping'] = {r['label']:r['five'] for r in entries if r['five']}
            first = {}
            for i in indices:
                r = records[i]
                first.setdefault(r['five'] or r['label'],i)
            chosen = sorted(first.values(),key=lambda i: (not records[i]['five'],records[i]['five']))[:8]
        for i in chosen:
            e = example(d,folder,records[i],i,images[i],masks[i] if masks is not None else None)
            if masks is not None:
                e['area'] = round(metrics(d,masks[i])[0],2)
            info['examples'].append(e)
    print(d, [(s,v['n'],v.get('area'),v.get('multi'),v.get('blank')) for s,v in result['splits'].items()],flush=True)
    return result


def collect():
    pool = pq.read_table(POOL/'train_pool_100k.parquet').to_pylist()
    stain = np.load('runs/R002/E1/20261218-021600-od/stain.npz')
    assert len(pool)==len(stain['src'])==100023
    counts = Counter(r['source'] for r in pool)
    donors = Counter(stain['names'][stain['src'][stain['ok']]])
    for d in SLUG:
        tmp = Path('runs/_samples')/SLUG[d]/'atlas'/f'{d}.json'
        if not tmp.exists() or '--refresh' in sys.argv:
            result = describe(d,pool)
            result.update(pool=counts[d],donors=donors[d])
            tmp.write_text(json.dumps(result,ensure_ascii=False))


VERIFIED = Path('runs/R002/E4/20261218-110308-verified')
SIX = {'Ace','KU','Ra','AML','MLL','HR'}
NOTES = {
    'WB':'发布版中心裁图，与 Ace 五类逐图对应。原值 2 为核，1 胞质与 5 空泡合并，3 血小板、4 红细胞归背景。六类仅库内保留原值。',
    'RG':'单细胞 BMP。仅保留有核标注的图，100 为核，255 为胞质。按原包训练和测试。与 Ra 分类训练、TestA 分别有 738/739、184/188 个同名文件（忽略扩展名），两侧不可视作独立证据。',
    'D1':'Dataset 1。按母图和近重复分组后七三分。首通道非零为前景，超过 192 算核。小图放大后不能恢复边缘细节。',
    'D2':'Dataset 2。与 D1 同仓库，另做七三分，掩膜同规则。R002 开发时将训练侧拆成 49 张拟合和 21 张验证，测试仍用另外 30 张。',
    'Nu':'整块输入，可能有多枚及截断白细胞。只用有同名掩膜的图，7 张未配对不计。原验证集当测试集。掩膜首通道大于 0 全并为前景，未按点击选单个目标。',
    'KRD':'整图输入，通常一处白细胞目标，周围可见其他细胞。掩膜首通道大于 127 为前景。修正 3 行 Imaeg 拼写用于配表，分组七三分。',
    'BM49':'骨髓视野，官方第 1 折，按目录分组。所有实例多边形填成一个前景类，舍去类别和实例边界。只测库内。空掩膜仍参与全量像素计分。',
    'BBBC':'混合细胞视野。同名 PNG 掩膜首通道大于 127 为前景，按图像尺寸分层、母图分组七三分。只测库内，未将前景解释为白细胞。',
    'Ace':'五类。按文件名沿用 WB 划分，训练侧隔离 4 张、验证侧隔离 2 张。与 WB 共享母图，不能视为独立来源。',
    'Ace8':'八类。五类沿用 Ace 和 WB 的相同母图，额外三类按母图七三分，选参时从新增类训练侧再留约 12%。',
    'Ra':'发布方的双标裁图。训练隔离 3 张，主测 TestA，TestB 仅淋巴和中性粒。未用原始视野直接分类。与 RG 共享大量文件名。颜色模板另用未隔离的 10,175 张 Train。',
    'KU':'按 276 名患者的划分表，未补 4 个未匹配图名。分开看 13 类全量与共同五类。',
    'HR':'高分辨率细胞图，直接缩到 224。按母图和近重复分组七三分。原 9 类中仅映射成功的类别进五类迁移。',
    'AML':'外周血单细胞，按母图分组八二分。15 类全量与共同五类分开。颜色模板另从五类训练图取 11,858 张。',
    'MLL':'外周血细胞图，按母图和近重复分组八二分。18 类全量与共同五类分开。',
    'BMC':'骨髓单细胞，HF 版三划分。去 1 张坏图、1 张训练重复，再隔离 2 张训练近重复。跨库与 MDS 只比共同五类。续训抽样保留不超过 500 张的小类。',
    'MDS':'骨髓细胞图。原 32 类，排除每类少于 5 张的 3 类共 8 张，余 29 类按母图和近重复分组七三分。与 BMC 只比共同五类。',
    'Bench':'仅 phase2 干净图，eval 作验证。未用退化图和第一阶段。样图仅限获授权者本人本机查看，禁止共享。',
    'Cyto':'同图可有多框，按比赛名单恢复划分。先隔离 53 组跨划分完全重复，再隔离 220 对近重复的训练侧共 223 框。全量 23 类，迁移只取共同五类。',
    'aml-hehr':'按患者选 151/189 人，排除两张后按疾病组抽样。疾病分组并非细胞形态标签。',
    'warty-pig':'猪血视野。只用 original，按相同像素去重，物种与人血不同。',
    'bccd':'只取官方训练折整幅视野，未用检测框裁剪。',
    'lisc':'发布者已经裁好的细胞图，只取训练折。',
    'aslan-bcdd':'红白细胞混合视野，整图使用，不按框抽细胞。',
    'raabin-leukemia':'按四种疾病来源分层抽取显微视野，整图使用。与 Raabin-WBC 分开记账。'
}


def describe_roles(d,v):
    seg = d in SEG
    box = d in DEVICES or d=='Cyto'
    v['kind'] = '分割' if seg else '仅续训' if d in EXTRA else '分类'
    v['form'] = ('按框裁图' if box else '整幅视野' if d in ['BM49','BBBC','bccd','warty-pig','aslan-bcdd','raabin-leukemia']
                 else '多细胞图块' if d=='Nu' else '单目标视野' if d=='KRD' else '单细胞图')
    if d in DEVICES:
        v['note'] = '原图按视野号隔离，框级 14 类含 none。反向端点排序。'+(
            '40X 只作同设备的测试目标，训练图用于颜色模板。' if '40X' in d else '100X 四设备互测并向同设备 40X 迁移。')
    else:
        v['note'] = NOTES[d]
    if seg:
        v['process'] = '整张 → 512²，图像双三次，标签最近邻 → 模型用 448² 或 512²，Red224 对照用 224²。'
    elif box:
        v['process'] = '标注框每边外扩 16 原图像素 → 截到图边 → 双三次缩放到 224²。评估已知位置的分类，未测检出率。'
    elif d in EXTRA:
        v['process'] = '整张 → 224²，高度大于 224 用面积插值，其余双三次。'
    else:
        v['process'] = '发布图整张 → 双三次缩放到 224²，未再裁框。'
    roles = []
    if d in SIX:
        roles += ['R001 E1 · 五类互测与重染','R001 E3 · 来源识别与颜色范围','R002 E4 · 五类互测、来源与特征统计']
    if d in DEVICES:
        roles += ['R001 E1 · 设备和倍率迁移','R002 E4 · 原色设备迁移']
        if '100X' in d:
            roles += ['R001 E3 · 设备识别']
    if d in ['Ace','KU','WB','RG']:
        roles += ['R001 E2 · 同图变色']
    if d in ['D1','Ra','AML']:
        roles += ['R001 E2 / R002 E4 · 提供重染模板']
    if d=='Ra':
        roles += ['R001 E1 / E4、R002 E4 · 两类设备专项']
    if d in ['Ace','KU']:
        roles += ['R001 E3 · 色相与灰度','R002 E4 · 色相与变色']
    if d in ['WB','RG','D1','D2']:
        roles += ['R001 E1 · 三类互测与重染']
    if d=='WB':
        roles += ['R001 E3 · 区域颜色顺序','R002 E1–E3 · 训练体检','R002 E4 · 五项属性、变色和特征统计']
        v['process'] += ' 体检与属性分类从 512² 再缩至 224²。'
    if d in ['WB','D2','Ace','KU','BMC']:
        roles += ['R002 E4 · 开发验证']
    if d in (set(CLS)-{'Ace'}) | set(SEG) | {'H_100X_C1','L_100X_C2'}:
        roles += ['R001 E4 / R002 E4 · 库内全量和少样本']
        if d not in ['BM49','BBBC']:
            roles += ['R001 E4 / R002 E4 · 跨域零样本']
    if v['pool']:
        roles += ['R002 E1–E3 · 续训','R002 E1 · M1 染色供体']
    v['roles'] = roles


def pairs(sets):
    edges = {}
    for table in ('dense','transfer','classification'):
        with (VERIFIED/f'{table}.csv').open() as f:
            for r in csv.DictReader(f):
                src = r['source']
                dst = r.get('target') or r['dataset']
                split = 'test'
                if table=='transfer':
                    if r['probe']!='linear' or r['kind']=='own': continue
                    task = 'five' if src in SIX else 'label'
                    if src=='Ra2':
                        split = 'testb' if dst=='TestB' else 'test'
                        task,src,dst = 'two','Ra','Ra'
                else:
                    if r['mode'] not in ('zero','testb_zero'): continue
                    task = r['task']
                    if task=='two': split = 'testb'
                key = (table,src,dst,task,split)
                v = edges.setdefault(key,dict(table=table,src=src,dst=dst,task=task,split=split,n=int(r['n']),scores={}))
                group = sets[dst]['splits'][split]
                expected = group['n']
                if task=='five': expected = sum(group['five'].values())
                if task=='two': expected = sum(group['five'][k] for k in ['lymphocyte','neutrophil'])
                assert int(r['n'])==expected==v['n'],key
                fields = ['miou','iou0','iou1']+(['iou2'] if task=='tri' else []) if table=='dense' else ['macro_f1']
                assert r['model'] not in v['scores']
                v['scores'][r['model']] = [round(float(r[k])*100,2) for k in fields]
    assert all(len(v['scores'])==9 for v in edges.values())
    assert Counter(k[0] for k in edges)=={'dense':28,'transfer':48,'classification':13}
    return list(edges.values())


def check_groups(sets,edges):
    """Only compare identifiers of the same type. A parent is not always a pixel hash."""
    pool = pq.read_table(POOL/'train_pool_100k.parquet',columns=['parent']).column('parent').to_pylist()
    assert len(set(pool))==len(pool)==100023
    parents = {}
    rgb = {}
    for k,v in sets.items():
        if k in EXTRA: continue
        records = json.loads(Path(v['path']).read_text())
        if k in ('BMC','Cyto'):
            omit = set(json.loads(only(f'E4/*-embeddings/{k}_isolated.json').read_text()))
            records = [r for r in records if r['id'].split('_')[0] not in omit]
        assert Counter(r['split'] for r in records)=={s:g['n'] for s,g in v['splits'].items()}
        tr = {r['parent'] for r in records if r['split']=='train'}
        hold = {r['parent'] for r in records if r['split']!='train'}
        assert not tr & hold, k
        key = '视野号' if k in DEVICES else '目录' if k=='BM49' else '文件名' if k=='RG' else '像素哈希'
        if key=='像素哈希':
            assert all(len(x)==64 for x in tr|hold)
            assert not hold.intersection(pool), k
        v.update(group=key,trainGroups=len(tr),heldGroups=len(hold))
        parents[k] = tr,hold
        if k in SEG:
            cache = np.load(Path(v['path']).with_suffix('.npy'),'r')
            assert len(cache)==len(records)
            sides = set(),set()
            for r,img in zip(records,cache):
                sides[r['split']!='train'].add(hashlib.sha256(img).digest())
            assert not sides[0]&sides[1],k
            rgb[k] = sides
        if k=='Ra':
            ra = {s:{Path(r['file']).stem for r in records if r['split']==s} for s in ('train','test','testb')}
        if k=='RG':
            rg = {s:{Path(r['file']).stem for r in records if r['split']==s} for s in ('train','test')}
        if k=='WB':
            wb = {r['id']:r['split'] for r in records}
        if k=='Ace':
            assert len(records)==len(wb)==10292 and all(wb[r['wb']]==r['split'] for r in records)
    assert len(rg['train']&ra['train'])==738 and len(rg['test']&ra['test'])==184
    assert not (ra['train']&rg['test'] or rg['train']&(ra['test']|ra['testb']))
    for edge in edges:
        a,b = edge['src'],edge['dst']
        if a in SEG:
            assert not rgb[a][0]&rgb[b][1],(a,b)
        else:
            assert sets[a]['group']==sets[b]['group']
            assert not parents[a][0]&parents[b][1],(a,b)


def publish():
    sets = {}
    for d,slug in SLUG.items():
        sets[d] = json.loads((Path('runs/_samples')/slug/'atlas'/f'{d}.json').read_text())
        describe_roles(d,sets[d])
    result = dict(sets=sets,edges=pairs(sets),verified=str(VERIFIED),night=str(NIGHT),
                  dense=str(only('E4/*-dense')),pool=str(POOL))
    check_groups(sets,result['edges'])
    (STATIC/'atlas.json').write_text(json.dumps(result,ensure_ascii=False,indent=1)+'\n')


if __name__=='__main__':
    collect()
    publish()
