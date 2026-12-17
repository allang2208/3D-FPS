"""Blender 5.1 background, --python build.py -- final [1,2,3,4,5]."""
from pathlib import Path
import sys, os, math, json, random
from math import sin, cos, pi, tau, radians, sqrt, atan2
import bpy, bmesh, mathutils
from mathutils import Vector as V, Matrix as M
from mathutils.geometry import tessellate_polygon
import numpy as np

here=Path(__file__).resolve().parent
project=here.parents[3]
lib=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
root=Path(os.getenv("HM_DATA","F:/FPSGAMEData"))
src=lib/'PlanA39'
rev=root/'ArtReviews/HedgeMaze/20261216-PlanA39'
batch=root/'ArtProduction/HedgeMaze/20261216-PlanA39'
for d in (src,rev,batch):d.mkdir(parents=True,exist_ok=True)
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['final']
mode=args[0]
donor=lib/'PlanA38/HM38_T6_Garden.blend'
bpy.ops.wm.open_mainfile(filepath=str(donor),load_ui=False)
scene=bpy.context.scene
scene.name='T3  •  Sunken spring'
def group(prefix):return next(c for c in bpy.data.collections if c.name.startswith(prefix))
hero,bed,staging,lighting,views,doors,litter=map(group,['01 ','02 ','03 ','04 ','05 ','06 ','07 '])
Z=V((0,0,1));X=V((1,0,0));Y=V((0,1,0))
mats={}
def part(file,first=None):
    f=here/file
    code=f.read_text(encoding='utf8')
    if first:code=code[code.index(first):]
    exec(compile(code,str(f),'exec'),globals())
# Load the established metric mesh and shader helpers, skipping the sundial's scene bootstrap.
def collection(name):
    c=bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c
part('../PlanA36/carve.py','def pt(')
part('../PlanA36/materials.py')
part('../PlanA36/render.py')
def pick(name):return next(m for m in bpy.data.materials if m.name.endswith(name))
for k in ('block','grey','seam','warm'):mats[k]=pick('limestone / '+k)
for k,v in {'brass':'antique brass','gold':'Polished lip','bronze':'Patinated bearing','brass2':'Deep brass','paving':'wet chipped slate','spark':'Live sparks'}.items():
    mats[k]=pick(v)
for obj in [*hero.objects,*bed.objects,*views.objects]:
    bpy.data.objects.remove(obj,do_unlink=True)
hero.name='01  |  T3 • Carved octagonal font'
bed.name='02  |  T3 • Square stairs and flagstones'
doors.name='06  |  Fitted vine gates'
inlay=collection('08  |  Submerged rose • pietra dura')
water=collection('09  |  Clearwater • still frame')
flora=collection('10  |  Irises and sword grass')
rng=random.Random(390316)
water_z=-.321
floor_z=-.661
font_z=1.015
# The top lip is at 1.075 metres above the dry court.
wings=[V((-4.09,5.65,0)),V((4.09,-5.65,0))]
def move_garden():
    for o in list(scene.objects):
        if o.name.startswith('HM36 | Court paving') or 'Spark traces' in o.name:
            bpy.data.objects.remove(o,do_unlink=True)
            continue
        if o.name.startswith(('SM_HM_A35_CryptBrazier','T6 | embers','Coal bounce','Hearth pool')):
            i=int(o.location.x>0)
            o.location+=wings[i]-V((3.6734,-2.0362,0))*(1 if i else -1)
        if o.name.startswith('T6'):o.name='T3'+o.name[2:]
    for o in list(litter.objects):
        x,y,z=o.location
        i=int(x>0)
        d=V((x,y,0))-V((3.6734,-2.0362,0))*(1 if i else -1)
        if d.length<1.01:
            o.location=wings[i]+d+Z*z
        elif max(abs(x),abs(y))<5.56:
            bpy.data.objects.remove(o,do_unlink=True)
            continue
        o.name=o.name.replace('T6','T3')
    # Keep warm cinders above their own baskets.
    start()
    for p in wings:
        for i in range(68):
            h=rng.uniform(1.36,2.25)
            q=p+pt(rng.uniform(.03,.31),rng.random()*tau,h)+X*(h-1.35)*.14
            tube([q,q+V((.003,0,rng.uniform(.005,.027)))],rng.uniform(.001,.0041),'spark',5)
    emit('T3 | Drifting sparks',0,staging)
move_garden()
part('surfaces.py')
part('masonry.py')
part('tracery.py')
part('spring.py')
part('bank.py')
part('presentation.py')
