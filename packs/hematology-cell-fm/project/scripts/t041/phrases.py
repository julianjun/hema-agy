"""Deterministic English vocabularies. No target images enter vocabulary selection."""
from src.t041.text import *
# CytologIA release constants, Matek TCIA class legend, KU and LeukemiaAttri release names.
mapping=dict(NGS='segmented neutrophil',NGB='band-form neutrophil',LYT='lymphocyte',MON='monocyte',
             MYO='myeloblast',EOS='eosinophil',BAS='basophil',EBO='erythroblast',PMO='promyelocyte',
             MYB='myelocyte',MOB='monoblast',PMB='bilobed promyelocyte',KSC='smudge cell',MMZ='metamyelocyte',
             LYA='atypical lymphocyte',ART='artefact',BLA='blast cell',PLM='plasma cell',NIF='not identifiable',
             PEB='proerythroblast',HAC='hairy cell',OTH='other cell',LYI='immature lymphocyte',FGC='faggot cell',ABE='abnormal eosinophil',
             PNN='neutrophil',LY='lymphocyte',MO='monocyte',EO='eosinophil',BA='basophil',Er='erythroblast',
             PM='promyelocyte',Thromb='giant platelet',LAM3='acute myeloid leukemia M3 cell',Lysee='lysed cell',
             LyB='lymphoblast',LLC='chronic lymphocytic leukemia cell',MBL='myeloblast',LGL='large granular lymphocyte',
             B='undifferentiated blast',M='myelocyte',MM='metamyelocyte',LF='follicular lymphoma cell',MoB='monoblast',
             LH_lyAct='activated lymphocyte',LM='mantle cell lymphoma cell',LZMG='nodal marginal zone lymphoma cell',
             SS='Sezary cell',band_neutrophil='band-form neutrophil',blast='blast cell')
def lineage(f):
    for terms,l in [(('lymph','plasma cell','hairy cell','Sezary'),'lymphoid cell'),
                    (('platelet',),'platelet'),(('erythroblast',),'erythroid cell'),
                    (('myelo','neutrophil','eosinophil','basophil','monocyte','monoblast'),'myeloid cell')]:
        if any(t in f for t in terms) and f!=l:return l

# Published demo https://huggingface.co/spaces/ryhm/AttriDet/blob/main/app.py lines 337-342.
# The demo maps binary outputs only. Preserve opaque codes without guessing clinical meanings.
names=['cell size','nuclear chromatin','nuclear shape','nucleoli','cytoplasm','cytoplasmic basophilia','cytoplasmic vacuoles']
lookup=[[],['open','coarse'],['regular','irregular'],['inconspicuous','prominent'],['scanty','abundant'],['slight','moderate'],['absent','prominent']]
def attributes(a):
    return [n+' '+(opts[v] if 0<=v<len(opts) else 'code '+str(v)) if v not in (None,4) else None
            for v,n,opts in zip(a,names,lookup)]
def prompt(f):return 'a blood smear showing '+f
zero={'ace':{c:prompt('immature granulocyte' if c=='ig' else c)for c in 'basophil eosinophil erythroblast ig lymphocyte monocyte neutrophil platelet'.split()},
      'wbc':dict(zip('SNE LY MO EO BA VLY BNE MMY MY PMY BL PC PLY'.split(),map(prompt,
       ['segmented neutrophil','lymphocyte','monocyte','eosinophil','basophil','variant (atypical) lymphocyte','band-form neutrophil','metamyelocyte','myelocyte','promyelocyte','blast cell','plasma cell','prolymphocyte'])))}
rows=load(P/'train.json');vocab=set();options=[];mapping_rows={};combinations=set();masks=Counter()
for r in rows:
    if not r['y']:options.append([]);continue
    y=r['y'];f=mapping.get(y,y.lower().replace('_',' '));l=lineage(f)
    choices=[(1,prompt(l))] if l else []
    choices.append((2,prompt(f)))
    mapping_rows[r['src'],y]=dict(source=r['src'],code=y,lineage=l,fine=f)
    if 'attrs' in r:
        ats=attributes(r['attrs']);masks[''.join(str(int(a is not None))for a in ats)]+=1
        combinations.add(tuple([y]+r['attrs']))
        if any(ats):choices.append((3,prompt(f)+' with '+', '.join(filter(None,ats))))
    vocab.update(p for t,p in choices);options.append(choices)
vocab=sorted(vocab);count=len(vocab)
vocab+=sorted({p for d in zero.values()for p in d.values()}-set(vocab))
index={p:i for i,p in enumerate(vocab)}
z=encode_phrases(vocab)
assert len({v.tobytes()for v in z})==len(vocab)
sim=z[:count]@z[:count].T;dist=sim[np.triu_indices(count,1)]
sv=np.linalg.svd(z[:count]-z[:count].mean(0),compute_uv=False)
p=sv[sv>1e-8]/sv.sum();rank=float(np.exp(-(p*np.log(p)).sum()))
save(P/'vocab.json',dict(vocab=vocab,training=count,masks=masks,options=[[(t,index[p])for t,p in a]for a in options],
                         zero={n:{c:index[p]for c,p in d.items()}for n,d in zero.items()}))
np.save(P/'text.npy',z)
write(OUT/'labels.csv',list(mapping_rows.values()))
write(OUT/'attributes.csv',[dict(field=n,code=i,description=attributes([i]*7)[j])for j,n in enumerate(names)for i in range(5)])
write(OUT/'prompts.csv',[dict(source=n,code=c,prompt=p)for n,d in zero.items()for c,p in d.items()])
freq,edges=np.histogram(dist,40,(-1,1))
write(OUT/'cosines.csv',[dict(low=a,high=b,pairs=c)for a,b,c in zip(edges[:-1],edges[1:],freq)])
m=dict(vocabulary=count,total=len(vocab),attribute_rows=sum(masks.values()),combinations=len(combinations),rank=rank,
       cos_median=float(np.median(dist)),cos_max=float(dist.max()))
save(OUT/'metrics.json',dict(overall=m));log(m,masks)
