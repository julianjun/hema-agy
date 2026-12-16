"""Freeze group partitions and sample selections before looking at any outcomes."""
from src.t041.link import *

def sortby(n,purpose,ids):
    return sorted(ids,key=lambda i:(key(n,purpose,i),i))

def strat(n,purpose,pool,k,sqrt=False):
    # Hamilton allocation with capacity limits and one example of each class if possible.
    by=defaultdict(list)
    for i in pool:by[rows[n][i]['y']].append(i)
    k=min(k,len(pool));cats=sorted(by)
    size=np.array([len(by[c])for c in cats])
    a=size**(.5 if sqrt else 1.)
    quotas=a*k/a.sum()
    big=np.zeros(len(size),bool)
    while (quotas>size+1e-7).any():
        big|=quotas>size
        quotas[big]=size[big]
        quotas[~big]=a[~big]*(k-size[big].sum())/a[~big].sum()
    counts=np.clip(np.floor(quotas).astype(int),int(k>=len(size)),size)
    while counts.sum()!=k:
        inc=1 if counts.sum()<k else -1
        ok=counts<size if inc>0 else counts>1
        z=np.where(ok,(quotas-counts)*inc,-np.inf).argmax()
        counts[z]+=inc
    out=[]
    for c,q in zip(cats,counts):
        out+=sorted(by[c],key=lambda i:(key(n,purpose,rows[n][i]['g']),rows[n][i]['n']))[:q]
    return out

def groups(n,pool):
    d=defaultdict(list)
    for i in pool:d[rows[n][i]['group']].append(i)
    return d
def mark(n,ids,s):
    for i in ids:rows[n][i]['s']=s
def ix(n,*ss):return [i for i,r in enumerate(rows[n]) if r['s'] in ss]
def pick(n,purpose,pool,count):
    return sorted(pool,key=lambda i:(key(n,purpose,rows[n][i]['g']),rows[n][i]['n']))[:count]
def roundrobin(n,d,limit):
    lists=[sorted(d[g],key=lambda i:key(n,'object',rows[n][i]['n'])) for g in d]
    return list(itertools.islice((i for t in itertools.zip_longest(*lists)for i in t if i is not None),limit))
def group_order(n,purpose,gs):
    return sorted(gs,key=lambda g:(key(n,purpose,g.split('|',1)[1]),g))

def lock():
    # Keep the released held-out side. A conservative link is never treated as proof of identity.
    held={a['group']for rr in rows.values()for a in rr if a['s'] not in ['pool','train','dev']}
    dev={a['group']for rr in rows.values()for a in rr if a['s']=='dev'}
    for n,rr in rows.items():
        for a in rr:
            if a['s'] in ['pool','train','dev'] and a['group'] in held or a['s'] in ['pool','train'] and a['group'] in dev:a['s']='omit'
    used=set()
    for n in ['matek','bmc','cyto','leuk','ku','bm','hehr','rabc']:
        for g,ids in groups(n,ix(n,'pool')).items():
            if g in used:mark(n,ids,'omit')
            elif n in ('matek','bmc','leuk'):mark(n,pick(n,'group',ids,len(ids))[1:],'omit')
            used.add(g)
    for n in ['matek','bmc']:
        for s,k in [('test',2000 if n=='matek' else 5000),('dev',865 if n=='matek' else 1000)]:
            mark(n,strat(n,s,ix(n,'pool'),k),s)
    cy=groups('cyto',ix('cyto','pool'))
    def primary(i):
        a=rows['cyto'][i];x,y,u,v=a['crop']
        return (-(u-x)*(v-y),a['seq'],a['n'])
    lead=[min(v,key=primary)for v in cy.values()]
    for i in strat('cyto','dev',lead,2000):mark('cyto',cy[rows['cyto'][i]['group']],'dev')
    lead=[i for i in lead if rows['cyto'][i]['s']=='pool']
    bm=groups('bm',ix('bm','pool'))
    for g in group_order('bm','dev',bm)[:40]:mark('bm',bm[g],'dev')
    mark('bm',ix('bm','pool'),'train')
    # A single group can contribute several distinct cells, all on the same side.
    for n,k in C['pool'].items():
        if n=='bm':continue
        pool=lead if n=='cyto' else ix(n,'pool')
        if n=='hehr':
            d=groups(n,pool);gs=group_order(n,'train',d)[:170]
            sel=roundrobin(n,{g:d[g] for g in gs},k)
        elif n in ['ku','rabc']:
            d=groups(n,pool)
            sel=roundrobin(n,{g:d[g]for g in group_order(n,'train',d)},k)
        else:sel=strat(n,'train',pool,k,n in ['cyto','bmc'])
        mark(n,sel,'train')
    for n in C['pool']:
        for i in ix(n,'train'):rows[n][i]['pre']=True
    assert len(groups('leuk',ix('leuk','train')))==len(ix('leuk','train'))
    for n,k in dict(matek=5000,bmc=5000,ku=6000,cyto=10000,leuk=4000).items():
        for i in strat(n,'probe',ix(n,'train'),k):rows[n][i]['probe']=True
    for s in ['dev','test']:
        for i in strat('cyto','colour-'+s,ix('cyto',s),2000):rows['cyto'][i]['colour']=True
    for n in ['att','ace']:
        for i in ix(n,'train'):rows[n][i]['probe']=True
    for n in ['matek','bmc','ku','cyto','leuk','ace','att','bm','rabc','hehr']:
        parts=[set(groups(n,ix(n,s)))for s in ['train','dev','test']]
        assert not any(a&b for a,b in itertools.combinations(parts,2)),n
    support={}
    for n,num in C['e6']['support'].items():
        d=groups(n,ix(n,'train' if n=='att' else 'target'))
        support_set=[];gkeys=[]
        for g in group_order(n,'support',d):
            if len(support_set)>=num:break
            support_set+=d[g];gkeys.append(g)
        if n!='att':
            mark(n,support_set,'support');mark(n,ix(n,'target'),'test')
        assert set(gkeys).isdisjoint(groups(n,ix(n,'test'))) and len(gkeys)>=50
        draws=[]
        for seed in C['e6']['seeds']:
            # Prefixes in a given draw are nested. Different seeds change draw order only.
            draws.append([pick(n,'single',d[g],1)[0] for g in group_order(n,'shot-'+str(seed),gkeys)[:50]])
        support[n]=dict(pool=support_set,calibrate=support_set[:100],draws=draws,query=ix(n,'test'))
        log(n,'pool',len(support_set),len(gkeys),'test',len(ix(n,'test')))
    r=rows['rab'];reserved={a['group']for a in r if a['original']=='Test_bmp'}
    rev=[i for i,a in enumerate(r)if a['group'] not in reserved]
    for n in support:
        src,training=('rab',rev) if n=='att' else ('att',ix('att','train'))
        support[n]['source']=src;support[n]['train']=training
        assert set(groups(src,training)).isdisjoint(groups(n,support[n]['pool']+support[n]['query']))
    train={a['group'] for rr in rows.values()for a in rr if a.get('pre')}
    assert train.isdisjoint(a['group']for rr in rows.values()for a in rr if a['s'] in ['test','extra','held','dev','support','C1','C2'])
    assert not {a['group']for a in rows['att'] if a['s']=='train'} & {a['group']for a in rows['ace'] if a['s'] in ('test','extra','dev')}
    save(P/'support.json',support)
    out=[];sizes=[]
    for n,rr in rows.items():
        for s in sorted({a['s'] for a in rr}):
            ids=ix(n,s)
            out.append(dict(source=n,split=s,rows=len(ids),groups=len(groups(n,ids)),probe=sum(rr[i].get('probe',0)for i in ids),digest=sha('\n'.join(rr[i]['group']+'|'+rr[i]['n'] for i in ids).encode())))
            sizes.extend(dict(source=n,split=s,label=l,number=m)for l,m in sorted(Counter(rr[i]['y']for i in ids).items()))
        for i,a in enumerate(rr):a['i']=i
        log(n,Counter(a['s']for a in rr),len(groups(n,ix(n,'train'))))
        save(P/(n+'-locked.json'),[a for a in rr if a['s'] not in ('pool','held','omit')])
    write(OUT/'partitions.csv',out);write(OUT/'counts.csv',sizes)
    return sha((OUT/'partitions.csv').read_bytes())

if __name__=='__main__':
    assert not (P/'locked.json').exists()
    rows={n:load(P/(n+'.json'))for n in SOURCES}
    count=link(rows);digest=lock()
    save(OUT/'metrics.json',dict(overall=dict(inputs=sum(map(len,rows.values())),candidates=count,reverse=len(load(P/'support.json')['att']['train']))))
    save(P/'locked.json',dict(approval=C['approval'],digest=digest,support=sha((P/'support.json').read_bytes())))
