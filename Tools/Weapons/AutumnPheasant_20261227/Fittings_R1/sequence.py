import sys,bpy,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from motion import *
bpy.ops.wm.open_mainfile(filepath=str(MOTION),load_ui=False)
sc=stage(True)
g=create(['RD01','BL01'])
bind(sc,g)
seq=WORK/'FinalFrames';seq.mkdir(exist_ok=True)
sc.render.use_persistent_data=True
def smooth(x):
    t=max(0,min(1,x));return t*t*(3-2*t)
for i in range(572,789,2):
    path=seq/('%04d.png'%i)
    if path.exists():continue
    t=smooth((i-579)/38)*smooth((748-i)/42)
    basis=frame(sc,i)
    light_case(sc,basis);sc.view_settings.exposure=-.64
    place(sc,(-84,0,65-110*t),(.47,1,.48),702,(1280,800),-21-8*t,basis)
    sc.cycles.samples=12;sc.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
