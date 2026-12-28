import sys,bpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pieces import *
from stage import stage,place,expose
bpy.ops.wm.open_mainfile(filepath=str(BASE),load_ui=False)
sc=stage()
keys=args() or ORDER
g=create(keys)
for k in keys:
 if k in ORDER[-3:]:
    select(g,[k,'Collar']);place(sc,(-267,0,28),(-.48,-1,-.37),188,(786,516),5)
 else:
    select(g,[k,'Bridge']);place(sc,(-101 if k in ('VX16','KV') else -60,0,104),(-.47,-1,.27),309 if k in ('VX16','KV') else 235,(786,516),-5)
 expose(sc,'Fit_'+k,9)
