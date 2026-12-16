"""Read-only check of short-run trajectories and frozen-weight identities."""
import csv,hashlib,json,math,sys
from pathlib import Path
def read(d,name):
    with (d/name).open(newline='') as f:return list(csv.DictReader(f))
def verify(d,cache):
    number=d.name.split('-')[1]
    assert number in ('117','118') and cache.name=='EXP-'+number
    is_local=number=='117'
    weights=json.loads((d/'weights.json').read_text())
    orders=set()
    assert len(weights)==len(set(weights.values()))==(7 if is_local else 5)
    for arm in (['A','B','C'] if is_local else ['F0','F1','F2','F3']):
        history=read(d,arm+'-updates.csv')
        init=history[0]
        assert [int(row['step']) for row in history]==list(range(801))
        assert [int(init[x]) for x in ['seed','micro','accumulation','global_divisor']]==[42,16,8,4]
        assert int(init['local_crops'])==(8 if arm=='B' else 1)
        assert int(init['local_divisor'])==(18 if arm=='B' else 0)
        assert float(init['koleo_weight'])==(0 if arm=='C' else .1)
        if arm!='F0':orders.add(init['order'])
        for i,row in enumerate(history[1:],start=1):
            assert all(math.isfinite(float(row[k])) for k in ['grad','global_loss','ibot','aux','local','koleo','lr','ema','wd','temp'])
            assert math.isclose(float(row['lr']),.0002*math.sqrt(128/1024)*min(1,i/100))
            assert math.isclose(float(row['ema']),1-.003*(1+math.cos(math.pi*(i-1)/800)))
            assert (float(row['local'])>0)==(arm=='B')
            assert (float(row['aux'])>0)==(arm in ('F2','F3'))
            if arm=='C':assert float(row['koleo'])==0
            if i<=100 and row['rank']:assert float(row['rank'])>=float(init['rank'])/2
        for it in ([400,800] if is_local else [800]):
            path=cache/arm/f'teacher-{it}.pt'
            with path.open('rb') as f:
                assert weights[arm+'-'+str(it) if is_local else arm]==hashlib.file_digest(f,'sha256').hexdigest()
        last=history[-1]
        print(arm,'source images/s',round(102400/float(last['seconds']),2),'peak GB',last['peak_gb'],'student relative change (%)',round(float(last['relative_body'])*100,3))
    assert len(orders)==1
    return {(r['task'],r['metric']):float(r['value']) for r in read(d,'scores.csv') if r['model']=='base'}
if __name__=='__main__':
    checked=[]
    for i in range(1,len(sys.argv),2):checked.append(verify(Path(sys.argv[i]),Path(sys.argv[i+1])))
    if len(checked)==2:
        a,b=checked
        common=a.keys()&b.keys()
        delta=max(abs(a[k]-b[k]) for k in common)
        print('shared step 0 statistics',len(common),'max absolute difference',delta)
        assert delta<1e-6
