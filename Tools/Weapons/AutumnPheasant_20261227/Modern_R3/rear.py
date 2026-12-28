"""725 玄羽 R3 • Local art corrections to the saved R2 authoring master."""
from pathlib import Path
import sys,os,json,bpy,numpy as np
from math import pi,cos,sin
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(HERE.parent/'Fittings_R1'))
from stage import stage,place
ROOT=HERE.parents[3]
ART=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/HERE.parent.name
WORK=ROOT/'Work'/HERE.parent.name/HERE.name
OUT=WORK/'Source'
REV=WORK/'Review'
for folder in (OUT,REV):folder.mkdir(exist_ok=True,parents=True)
OLD=ART/'Modern_R2'/'725_X_Stock_R2.blend'
NEW=OUT/'725_X_Stock_R3.blend'

def open_master(f):
    bpy.ops.wm.open_mainfile(filepath=str(f),load_ui=False)
    sc=bpy.context.scene
    bpy.context.preferences.filepaths.save_version=0
    return sc

def centre(o):
    return sum((o.matrix_world@Vector(v) for v in o.bound_box),Vector())*125

def target(o):
    if o.type!='MESH' or o.get('APX2_rear')!='xuanyu':return False
    if not o.name.startswith(('X • Counterbore','X • Turned trim','X • Dished seat','X • Broached drive','X • Witness line')):return False
    v=centre(o)
    return (v.x-450.8)**2+(v.z+5.)**2<5.5**2

def lookup(sc):
    parts=[o for o in sc.objects if target(o)]
    dots=[o for o in sc.objects if o.type=='MESH' and o.name.startswith(('X • Recess lip','X • Vent shadow')) and o.get('APX2_rear')=='xuanyu']
    return parts,dots

if __name__=='__main__' and '--locate' in sys.argv:
    scene=open_master(OLD)
    parts,dots=lookup(scene)
    print('Side ovals',len(dots))
    for o in parts:print(o.name,[round(c,3) for c in centre(o)],len(o.data.vertices))
    graph=bpy.context.evaluated_depsgraph_get()
    yoke=BVHTree.FromObject(scene.objects['X • Crescent yoke'],graph)
    for z in [-4,-8,-12,-16]:
        print('profile',z,[(x,round(yoke.ray_cast(Vector((x,60,z))*.001,Vector((0,-1,0)))[0].y*1000,3)) for x in range(446,459,2)])
