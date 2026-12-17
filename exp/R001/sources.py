"""Additional parent-group manifests and caches used across E1/E3/E4."""
from data import *
from concurrent.futures import as_completed

def shared():
    data={}
    for d,key,rate in [('MLL','mll23',.2),('HR','hrls',.3),('AML','aml-matek',.2)]:
        rs=rows(key)
        split(rs,rate,key)
        data[d]=[record(r) for r in rs]
    rs=[r for r in rows('raabin-wbc') if r[3] and r[0] not in {'1148','2141','2127'}]
    for r in rs:
        if r[3]=='testa':r[3]='test'
    data['Ra']=list(map(record,rs))
    assert Counter(r['split'] for r in data['Ra'])=={'train':10172,'test':4339,'testb':2119}
    q=[r for r in rows('sslseg') if 'Dataset 2/' in r[2]]
    split(q,.3,'sslseg')
    data['D2']=list(map(record,q))
    return data

def box(x,y,w,h,width,height):
    x,w=min(x,x+w),abs(w)
    y,h=min(y,y+h),abs(h)
    return [max(0,int(x)-16),max(0,int(y)-16),min(int(width),int(np.ceil(x+w))+16),min(int(height),int(np.ceil(y+h))+16)]
def leu():
    src=rows('leukemiaattri')
    data={}
    fov={}
    for a in sorted({r[1] for r in src if '10X' not in r[1]}):
        if ("100X" in a)!=(sys.argv[1]=="100"):continue
        key=Path(a).name
        data[key]=rs=[]
        for s in ['train','test']:
            j=annotations(a,s)
            names={x['id']:x['file_name'] for x in j['images']}
            labels={x['id']:x['name'] for x in j['categories']}
            files={Path(r[2]).name:r for r in src if r[1]==a and r[3]==s}
            for c in j['annotations']:
                name=names[c['image_id']]
                r=files[name]
                parent='_'.join(name.split('_')[:2])
                assert fov.setdefault(parent,s)==s
                if min(c["bbox"][2:])<=0:print("reordered",key,name,c["bbox"])
                b=box(*c['bbox'],r[5],r[6])
                assert b[2]>b[0] and b[3]>b[1],(r,b)
                attrs={k:v for k,v in c.items() if k.startswith(('nuc','cyt','cell_'))}
                item=record(r,bbox=b,attrs=attrs)
                item.update(id=r[0]+'_'+str(c['id']),parent=parent,label=labels[c['category_id']],five='')
                rs.append(item)
            print(key,s,'unboxed',len(set(files)-set(names.values())))
        print(key,Counter(r['label'] for r in rs))
        assert len(rs)==len({r['id'] for r in rs})
    return data
@lru_cache(6)
def pixels(a,n):
    return decode(read(a,n))
def part(args):
    d,start,rs=args
    arr=np.load(out/(d+'.npy'),mmap_mode='r+')
    for i,r in enumerate(rs):
        im=pixels(r['archive'],r['file'])
        if 'bbox' in r:
            l,t,u,b=r['bbox'];im=im[t:b,l:u]
        arr[start+i]=cv2.resize(im,(224,224),interpolation=cv2.INTER_CUBIC)
    return d
def batch(data,workers=12,func=part):
    jobs=[]
    for d,rs in data.items():
        check(d,rs)
        for r in (rs[0],rs[len(rs)//2],rs[-1]):
            im,mask=load(d,r)
            assert im.size and im.ndim==3
            print('example',d,r['id'],r['label'],im.shape)
        if d=='D2':
            save(d,rs)
            continue
        (out/f'{d}.json').write_text(json.dumps(rs))
        np.lib.format.open_memmap(out/f'{d}.npy',mode='w+',dtype='uint8',shape=(len(rs),224,224,3))
        jobs.extend((d,i,rs[i:i+1024]) for i in range(0,len(rs),1024))
    archive.cache_clear()
    pending=Counter(x[0] for x in jobs)
    with ProcessPoolExecutor(workers) as pp:
        fut=[pp.submit(func,x) for x in jobs]
        for f in as_completed(fut):
            d=f.result()
            pending[d]-=1
            if pending[d]==0:
                (out/f'{d}.ok').touch();print(d,'ready')
if __name__=='__main__':
    if sys.argv[1]=='shared':
        batch(shared())
    else:
        data=leu()
        if sys.argv[1]=='100':data={k:v for k,v in data.items() if '100X' in k}
        else:data={k:v for k,v in data.items() if '40X' in k}
        batch(data,8)
