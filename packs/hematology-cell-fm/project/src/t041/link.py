"""Unify linked views, exact copies, and conservatively co-group near matches."""
from .common import *
import subprocess
SOURCES='matek bmc hehr rabc ku cyto leuk camera bm rab ace att wbc hrls krd pcm'.split()
FAMILY=dict(ace='att',rabc='rab',camera='leuk')
def link(rows):
    names=list(rows)
    flat=[(n,i)for n in names for i in range(len(rows[n]))]
    def rec(i):
        n,j=flat[i];return rows[n][j]
    parent=list(range(len(flat)))
    def find(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    def join(i,j):
        a,b=find(i),find(j)
        if a!=b:parent[max(a,b)]=min(a,b)
    counts=Counter();pairs=[]
    for op in ['identity','md5','h','px']:
        idx={}
        for i,(n,j) in enumerate(flat):
            a=rows[n][j];s=(FAMILY.get(n,n),a['g']) if op=='identity' else a[op]
            k=idx.setdefault(s,i)
            if k!=i:
                counts[(op,flat[k][0],n)]+=1
                if find(k)!=find(i):pairs.append([op,k,i])
                join(k,i)
    del idx
    assert C['hamming']==4
    log('checking pHash',len(flat))
    subprocess.run(['g++','-O3','-march=native',str(ROOT/'src/t041/near.cpp'),'-o',str(P/'near')],check=True)
    ph=np.array([rec(i)['ph']for i in range(len(flat))],'<u8')
    cand=np.frombuffer(subprocess.run([str(P/'near')],input=ph.tobytes(),capture_output=True,check=True).stdout,'<i4').reshape(-1,2)
    thumbs=np.concatenate([np.fromfile(P/(n+'.thumb'),np.uint8).reshape(len(rows[n]),1024) for n in names])
    for a in range(0,len(cand),2048):
        v=cand[a:a+2048];x,y=thumbs[v.T].astype('f')
        x-=x.mean(1,keepdims=True);y-=y.mean(1,keepdims=True)
        corr=(x*y).sum(1)/np.maximum(1e-10,np.sqrt((x*x).sum(1)*(y*y).sum(1)))
        for (i,j),score in zip(v.tolist(),corr):
            m,n=flat[i][0],flat[j][0]
            counts['candidate',m,n]+=1
            if score>=C['near_corr']:
                counts['similar',m,n]+=1
                if find(i)!=find(j):pairs.append(['conservative',i,j,float(score)])
                join(i,j)
    write(OUT/'overlap.csv',[dict(check=c,left=m,right=n,count=k)for (c,m,n),k in sorted(counts.items())])
    save(P/'links.json',[[op,flat[i],flat[j],*v]for op,i,j,*v in pairs])
    for i,(n,j) in enumerate(flat):
        k=find(i);base=flat[k][0];rows[n][j]['group']=FAMILY.get(base,base)+'|'+rec(k)['g']
    log('candidates',len(cand),'added links',len(pairs))
    return len(cand)
