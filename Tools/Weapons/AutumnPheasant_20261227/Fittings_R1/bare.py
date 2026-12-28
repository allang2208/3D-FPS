import sys,bpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from metals import *
from stage import stage,expose,place
bpy.ops.wm.open_mainfile(filepath=str(BASE),load_ui=False)
sc=stage()
g=build()
place(sc,(-46,0,61),(-.48,-1,.44),280,(1300,760),-8)
expose(sc,'Bridge_WIP',10)
place(sc,(-255,0,56),(-.38,-1,-.43),155,(1152,800),9)
expose(sc,'Collar_WIP',10)
