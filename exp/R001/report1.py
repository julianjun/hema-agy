from summary import *
p=find('E1','summary')
corr=read(p/'correlations.csv')
with open(out/'numbers.md','w') as f:
    def put(line):print(line,file=f);print(line)
    put('| 任务 | 模型 | 原图掉点 | Lab 距离相关 | 重染源域 SNMF / Reinhard | 重染目标域 SNMF / Reinhard |')
    put('|---|---|---:|---:|---:|---:|')
    for task,probe,ds in [('classification','linear',six),('segmentation','dense',segA)]:
        source=read(p/(task+'.csv'))
        for m in models[:5]:
            rows=[a for a in source if a['source']!=a['target'] and a['source'] in ds and a['probe']==probe and a['model']==m]
            def avg(field,view):
                a=[float(r[field]) for r in rows if r['variant']==view]
                assert len(a)==len(ds)*(len(ds)-1)
                return 100*np.mean(a)
            rho=next(float(a['rho']) for a in corr if a['model']==m and a['probe']==probe and a['distance']=='full')
            put('| %s | %s | %.2f | %.3f | %+.2f / %+.2f | %+.2f / %+.2f |'%('分类' if probe=='linear' else '分割',names[m],avg('drop','clean'),rho,avg('recovery','snmf_source'),avg('recovery','lab_source'),avg('recovery','snmf_target'),avg('recovery','lab_target')))
print('devices clean')
for m in models[:5]:
    rows=[a for a in read(p/'all.csv') if a['probe']=='linear' and a['model']==m and a['variant']=='clean']
    for label,selection in [('same',lambda s,t:s==t and s in devices),('other',lambda s,t:s!=t and s in devices and t in devices),('40X',lambda s,t:t in low),('testA',lambda s,t:t=='TestA'),('testB',lambda s,t:t=='TestB')]:
        vals=[float(a['macro_f1'])*100 for a in rows if selection(a['source'],a['target'])]
        print(m,label,len(vals),round(np.mean(vals),3))
