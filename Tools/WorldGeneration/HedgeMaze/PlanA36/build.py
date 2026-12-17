"""Blender 5.1, background: --python build.py -- proof | model | courtyard | final"""
from pathlib import Path
import sys
here=Path(__file__).resolve().parent
for part in ['carve','materials','sundial','bearings','render']:
    f=here/(part+'.py')
    exec(compile(f.read_text(encoding='utf8'),str(f),'exec'),globals())
mode=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'proof'
initialize()
stone_mats();metal_mats()
build_dial();record()
if mode in ['proof','model']:
    cam,top,plinth=studio()
    scene.camera=cam
    if mode=='proof':
        shot(cam,'Work_Model',1000,1000,10)
        shot(top,'Work_Ring',1050,800,9)
    else:
        scene.render.resolution_x=2000;scene.render.resolution_y=2000
        scene.cycles.samples=64
        export()
        save(src/'HM36_ObsidianSundial.blend')
        shot(cam,'02_Instrument',1920,1920,48)
        shot(top,'03_Chapter',1920,1440,44)
        shot(plinth,'04_Arcade',1920,1240,44)
else:
    f=here/'court.py'
    exec(compile(f.read_text(encoding='utf8'),str(f),'exec'),globals())
    backdrop()
