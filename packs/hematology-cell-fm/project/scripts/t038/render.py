"""Reproduce a figure without re-running a finished scientific item."""
from pathlib import Path
import json,os,sys
from tables import parse,plot
source=Path(sys.argv[1])
dest=Path(os.environ['RH_EXP_DIR'])
num=int(source.name.split('-')[1])
p,columns,pairs=parse(source,num)
(dest/'display.json').write_text(json.dumps(p,ensure_ascii=False,indent=2))
plot(dest/'paired.png',num,p,columns,pairs)
(dest/'metrics.json').write_text(json.dumps({'overall':{'checked_contrasts':len(pairs)}}))
