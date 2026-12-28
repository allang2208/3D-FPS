import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from motion import *
bpy.ops.wm.open_mainfile(filepath=str(MOTION),load_ui=False)
sc=stage(True)
g=create(['RD01','BL01','VX16','FL01','PX20'])
bind(sc,g)
select(g,['Bridge','Collar','RD01','BL01'])
for f in (572,602,648,694,731,785):
    angle(sc,f,(-75,0,-30),(.47,1,.48),622,-32,'Seq_'+str(f),(840,520),8)
bpy.ops.wm.open_mainfile(filepath=str(BASE),load_ui=False)
sc=stage();g=create(['RD01','FL01','BL01','RL01','PX20'])
for key,target,ray,span,roll,optic,light in [('Whole',(3,0,12),(-.28,-1,.32),1070,-8,'RD01','BL01'),('ThreeQuarter',(-101,0,60),(-1.16,-1,.48),526,-6,'PX20','FL01'),('Fit_BL01',(-265,0,38),(-.44,-1,-.22),158,9,'','BL01'),('Fit_RL01',(-265,0,38),(-.44,-1,-.22),158,9,'','RL01'),('Fit_FL01',(-265,0,38),(-.44,-1,-.22),158,9,'','FL01')]:
    select(g,['Bridge','Collar',optic,light])
    place(sc,target,ray,span,(916,448) if key in ['Whole','ThreeQuarter'] else (800,545),roll)
    expose(sc,key,10)
