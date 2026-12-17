"""One lab run. Non-overlapping outputs, read-only inputs, no CUDA initialization."""
import os,subprocess,time
from concurrent.futures import ProcessPoolExecutor,as_completed
from checkcls import check_one,plot_chunk,files
from summary import e4,verify_dense,find,out,json,table,models,datasets
def check_set(folder):
    rows=check_one(folder,4)
    assert len(rows)==(16 if folder.parent.name.endswith('_Ra') else 15)
    return rows

def run():
    started=time.monotonic()
    source=find('E4','classification')
    paths=files(source,4)
    assert len(paths)==72
    assert all((find('E4','dense')/m/'done').exists() for m in models+['Red224'])
    for d in datasets:
        support=[json.loads((source/f'{m}_{d}/support.json').read_text()) for m in models]
        assert all(v==support[0] for v in support),d
    # Keep a fixed six-process rendering budget; split checks over the other CPUs.
    n=min(20,len(os.sched_getaffinity(0)))
    print('CPU workers',n,'model folders',len(paths))
    with ProcessPoolExecutor(n) as workers:
        aggregation=workers.submit(e4)
        segmentation=workers.submit(verify_dense)
        plots=[]
        for m in models:
            part=sorted(p for p in paths if p.parent.name.startswith(m+'_'))
            assert len(part)==12
            plots.append(workers.submit(plot_chunk,part,4,'cal_'+m+'.pdf'))
        checks=[workers.submit(check_set,p) for p in paths]
        rows=[]
        for f in as_completed(checks):rows.extend(f.result())
        rows.sort(key=lambda r:(r['task'],r['file']))
        table(out/'verified.csv',rows)
        print('verified classification records',len(rows),sum(r['n'] for r in rows))
        for task in [aggregation,segmentation,*plots]:task.result()
    subprocess.run(['pdfunite',*[str(out/('cal_'+m+'.pdf')) for m in models],str(out/'calibration.pdf')],check=True)
    print('checks and reports elapsed',round(time.monotonic()-started,1))
if __name__=='__main__':run()
