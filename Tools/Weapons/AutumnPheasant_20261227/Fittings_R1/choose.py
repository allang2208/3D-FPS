import sys,bpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from motion import *
bpy.ops.wm.open_mainfile(filepath=str(MOTION),load_ui=False)
sc=stage(True)
g=create(['FL01','RD01','VX16','BL01'])
bind(sc,g)
select(g,['Bridge','Collar','VX16','BL01'])
for i in (639,649,681):
    angle(sc,i,(53,0,50),(.53,1,.58),392,-22,'Long_'+str(i),(920,600),9)
select(g,['Bridge','Collar','RD01','FL01'])
for i in (612,636,652,672,690):
    angle(sc,i,(-34,0,12),(.56,1,.48),560,-22,'Wide_'+str(i),(940,585),8)
