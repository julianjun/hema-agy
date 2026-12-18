"""Use the recorded refit for one low-OD field in every donor/strength row."""
from catalog import *
def stats():
    bank=next(R.glob('E2/*bank/ready')).parent
    base=next(R.glob('E2/*pairs/ready')).parent
    fix=pd.read_csv(next(R.glob('E2/*refit/refit.csv')))
    donors=['D1','Ra','HR','MDS']
    donor_df=[]
    for d in donors:
        df=pd.read_csv(bank/f'{d}.csv')
        donor_df.append(dict(dataset=d,n=len(df),**df.mean().to_dict()))
    pd.DataFrame(donor_df).to_csv(out/'donors.csv',index=False)
    rows=[]
    for d in ['Ace8','KU','EC','ES','WB']:
        df=pd.read_csv(base/f'{d}.csv.gz')
        zz=df[df.alpha==0.]
        df=pd.concat([df[df.alpha!=0.]]+[zz.assign(donor=k) for k in donors])
        if d=='ES':df=pd.concat([df[~df.row.isin(fix.row)],fix])
        obj=np.load(base/f'{d}.npz')
        for (k,a),f in df.groupby(['donor','alpha']):
            assert set(f.row)==set(obj['ids']) and len(f)==len(obj['ids'])
            assert np.isfinite(f[['residual','clip','mae']]).all().all()
            rows.append(dict(dataset=d,donor=k,alpha=a,n=len(f),fail=int((~obj['ok']).sum()),residual=f.residual.mean(),clip=f['clip'].mean(),mae=f.mae.mean(),maximum=f.mae.max()))
    table=pd.DataFrame(rows)
    print(table.query("alpha==0 and donor=='D1'"))
    table.to_csv(out/'reconstruction.csv',index=False)
if __name__=='__main__':stats()
