"""New protocol pool. Use only pixel caches whose row IDs are verified."""
from pool import sample, old, old_pixels
from data import *
import pandas as pd
import pyarrow.parquet as pq
from full import BMC
P=Path("runs/_audit/protocol")
D=Path("runs/_dedup")
def bmc():
    names={Path(r["Image Path"]).name:r["Label"] for r in csv.DictReader(open(P/"bm_train.csv"))}
    bad={"PMO_07208.jpg","MON_00437.jpg","MYB_05527.jpg"}
    index={r["id"]:i for i,r in enumerate(old("BMC"))}
    found=Counter()
    lookup={}
    records=[]
    for r in rows("bmc"):
        if r[1] not in lookup:
            lookup[r[1]]=pq.ParquetFile(root/r[1]).read(columns=["image.path"],use_threads=False).column(0).to_pylist()
        file=Path(lookup[r[1]][int(r[2])]["path"]).name
        if file not in names:continue
        assert BMC[int(r[4])]==names[file]
        found[r[3]]+=1
        if file in bad:continue
        a=record(r,row=index[r[0]],source="BMC",name=file,physical=r[3])
        a.update(split="train",label=names[file])
        records.append(a)
    print(found,len(records))
    assert found==dict(train=109637,val=13759,test=13711)
    assert len(records)==len({r["parent"] for r in records})==137104
    assert {r["name"] for r in records}==names.keys()-bad
    return records

def audit(df):
    # A conservative superset for image-only targets, including IDB1 all folds.
    hashes=set(df.parent)
    assert len(hashes)==len(df)
    names={str(r.name if r.source=="BMC" else Path(r.file).name) for r in df.itertuples()}
    hits=[]
    def check(d,h,f):
        if h in hashes:raise ValueError((d,h,f))
        if Path(f).name in names:hits.append((d,f))
    for d in "ku-optofil-pbc acevedo-pbc hrls cytologia mds-bm txl-pbc cytodata leukemiaattri wbcatt-plus krd-wbc bbbc041seg bm-cells49".split():
        for r in csv.reader(open(D/d/"pixels.tsv"),delimiter="\t",quoting=csv.QUOTE_NONE):
            if d=="txl-pbc" and r[5:7]!=["360","363"]:continue
            if d=="cytodata" and not r[3]:continue
            check(d,r[7],r[2])
    for r in csv.reader(open(D/"erythrocytesidb/fingerprints.tsv"),delimiter="\t"):
        if r[1]=="1crop":check("IDB",r[5],r[2])
    for t in ("classification","segmentation_25k"):
        for r in csv.DictReader(open(D/f"elsafty-rbc/{t}.tsv"),delimiter="\t"):
            check(t,r["pixel_sha256"],r["key"])
    print("SHA intersection 0; basename collisions",len(hits),hits[:4])
    (out/"collisions.json").write_text(json.dumps(hits))
    assert not hits
def main():
    base=next(Path("runs/R002/E1").glob("*pool/train_pool_100k.parquet"))
    cache=pd.read_parquet(base)
    other=cache[~cache.source.isin(["BMC","KRD"])].copy()
    assert other.source.value_counts().to_dict()=={'aml-hehr':22000,'MLL':14000,'AML':10000,'Ra':10172,'Nu':1213,'D1':210,'warty-pig':278,'bccd':205,'lisc':180,'aslan-bcdd':100,'raabin-leukemia':3245}
    assert set(other.split)=={"train"}
    assert not set(other[other.source=="Ra"].id)&{"1148","2141","2127"}
    assert not set(other[other.source=="aml-hehr"].id)&{"13415","18728"}
    assert len(set(f.split("/")[2] for f in other[other.source=="aml-hehr"].file))==151
    b=bmc()
    pd.DataFrame(b).to_parquet(out/"bmc.parquet",index=False)
    take=sorted(sample(b,38397,500),key=lambda r:r["row"])
    df=pd.concat([pd.DataFrame(take),other],ignore_index=True)
    print(df.groupby("source").size())
    df.groupby(["source","label"]).size().to_csv(out/"labels.csv")
    assert len(df)==100000
    df.to_parquet(out/"train_pool_100k_v2.parquet",index=False)
    rng=np.random.default_rng(20261219)
    np.save(out/"trace.npy",np.concatenate([rng.permutation(len(df)) for _ in range(11)])[:1024000].astype("int32"))
    audit(df)
    arr=np.lib.format.open_memmap(out/"images.npy","w+",dtype="uint8",shape=(100000,224,224,3))
    for start,ix,src in [(0,[r["row"] for r in take],old_pixels("BMC")),(38397,other.index.to_numpy(),np.load(base.parent/"images.npy","r"))]:
        for i in range(0,len(ix),512):
            x=src[ix[i:i+512]]
            assert np.all(x.reshape(len(x),-1).max(1)>0)
            arr[start+i:start+i+len(x)]=x
    arr.flush()
    (out/"ready").touch()
if __name__=="__main__":main()
