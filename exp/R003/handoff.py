"""One blocking wait for the existing panel process to release the devices."""
from pathlib import Path
import os,sys,json,select,subprocess,datetime
def handoff():
    panel=Path(sys.argv[1])
    meta=json.loads((panel/'meta.json').read_text())
    assert meta['exp']=='E1' and meta['round']=='R003'
    if meta['status']=='running':
        print('waiting for panel supervisor to exit',panel,meta['supervisor_pid'])
        subprocess.run(['/usr/bin/python3','-Bc',"""import os,sys,select
try:fd=os.pidfd_open(int(sys.argv[1]))
except ProcessLookupError:sys.exit(0)
print('attached',fd,flush=True)
select.select([fd],[],[])
os.close(fd)""",str(meta['supervisor_pid'])],check=True)
    print('released',datetime.datetime.now().isoformat(),panel)
    subprocess.run(['./bin/lab','resources'],check=True)
    # The training pool and gates are independent of downstream test outcomes.
    os.execv(sys.executable,[sys.executable,'-Bu','exp/R003/night.py'])
if __name__=='__main__':handoff()
