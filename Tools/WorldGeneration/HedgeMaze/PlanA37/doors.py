import bpy,os,sys,math,random,json,time,shutil
from pathlib import Path
from math import sin,cos,tau,pi,sqrt,radians,atan2
import mathutils, bmesh
from mathutils import Vector as V,Matrix as M
from mathutils.geometry import tessellate_polygon
import numpy as np
here=Path(__file__).resolve().parent
project=here.parents[3]
lib=Path(os.environ.get("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
src=lib/'PlanA37'
batch=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA37')
rev=Path('F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA37')
for folder in (src,batch,rev):folder.mkdir(parents=True,exist_ok=True)

# Regenerate the unchanged proposal with its original seed; amend only the two arch bays.
here36=here.parent/'PlanA36'
for name in ['carve','materials','sundial','bearings','render','court']:
    p=here36/(name+'.py')
    body=p.read_text(encoding='utf8')
    if name=='carve':body=body[body.index('bpy.ops.wm.read_factory_settings'):]
    if name=='court':body=body[:body.index('    if mode==\'courtyard\':')]
    exec(compile(body,str(p),'exec'),globals())
mode=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'final'
initialize();stone_mats();metal_mats();build_dial();backdrop()
exec((here/'section.py').read_text(encoding='utf8'))
# Keep the previous vegetation instances and original wall positions. Discard the two flat
# rectangular placeholders in the new preview only. Saved V36 is never opened for writing.
for ob in list(staging.objects):
    if ob.get('overdoor'):bpy.data.objects.remove(ob,do_unlink=True)
    elif ob.name.startswith('SM_HM_V11_BotanicalVineArch'):
        ob.location.x=math.copysign(12.,ob.location.x)
    elif ob.name.startswith('SM_HM_A22_') and abs(abs(ob.location.x)-11.79)<.03 and abs(ob.location.y)<2.82:
        ob.location.y=math.copysign(3.3,ob.location.y)
doors=collection('06   |   T6 fitted vine gates')
def move_door(ob):
    if ob.name not in doors.objects:doors.objects.link(ob)
    if ob.name in staging.objects:staging.objects.unlink(ob)
    return ob
def kit(rel,materials):
    me=library_mesh(rel,materials[0])
    me.materials.clear()
    for k in materials:me.materials.append(mats[k])
    return me
def inst(name,me,p,a,s=1.):
    ob=bpy.data.objects.new(name,me);doors.objects.link(ob)
    ob.location=p;ob.rotation_euler[2]=a;ob.scale=(s,s,s)
    return ob
pillar=kit("PlanA22/Meshes/SM_HM_A22_GatePillar",['grey','warm'])
bracket=kit('MeshesV8/SM_HM_V8_GothicLanternBracket',['iron'])
slot=kit('MeshesV18/SM_HM_V18_RisingGate_FloorSlot',['seam','iron'])
lamp=kit(str(src/'SM_Props_Lantern_02A'),['iron','wick','bronze'])
lo=np.array([v.co[:] for v in lamp.vertices])
print('HM37 lantern bounds',lo.min(0),lo.max(0),flush=True)
# Retain the studio lantern, with emissive glazing only on its central panes.
for f in lamp.polygons:
    q=f.center
    if -.119<q.z<.064 and abs(f.normal.z)<.56 and max(abs(q.x),abs(q.y))<.094:f.material_index=1
    elif abs(q.z)<.165 and abs(f.normal.z)>.35:f.material_index=2
# Use the same profile as the runtime mesh, including the complete underside, rear face
# and crest. Blender displays its continuous 1.60m envelope with the V36 yew shader.
points,faces,axes=hull(.0,1.60,9.60,2.75,0.,.073,.046)
start();vs.extend(points)
for f in faces:face(f,'green',True)
cover=emit('T6 | Fitted overdoor E',0,doors)
# The short side returns are behind the jambs. Never rescale the gate kit.
random.seed(376)
for s in (1,-1):
    a=0. if s==1 else pi
    c=V((s*12.,0.,0.));fwd=pt(1.,a);right=pt(1.,a+pi/2)
    if s==1:cover.location=c
    else:inst('T6 | Fitted overdoor W',cover.data,c,a)
    for d in [-1,1]:
        pier=c+right*(2.22*d)
        inst('A22 | Gothic gate pillar',pillar,pier,a)
        inst('V8 | Scroll bracket',bracket,pier-fwd*.505+Z*2.62,a)
        inst('Normandy | Door lantern',lamp,pier-fwd*.905+Z*2.345,a,.80)
        # The original lamp meshes are opaque in Blender; carry the practical light ahead of them.
        light('T6 | Amber door wash','POINT',pier-fwd*1.081+Z*2.353,None,43.,(1.,.50,.191),.163)
        start()
        solid([(.015,d*2.50),(1.61,d*2.50),(1.61,d*2.835),(.015,d*2.835)],-.1,3.78,'green',
            lambda x,y,z:c+fwd*x+right*y+Z*z)
        solid([(.35,d*1.86),(1.587,d*1.86),(1.587,d*2.69),(.35,d*2.69)],-.08,4.42,'green',
            lambda x,y,z:c+fwd*x+right*y+Z*z)
        emit('T6 | Hedge shoulder',.015,doors,1.64)
        move_door(bot('Bank',pier+right*d*.77-fwd*.34,a,.74))
        for z in (4.85,6.68,8.8):
            move_door(bot('Shelf',c+right*d*2.59+Z*z-fwd*.066,a,.88))
        for off in (.7,1.78):
            move_door(bot('Shelf',c+right*d*off+Z*(float(arch(off))+.42)-fwd*.03,a,.63))
    inst('V18 | Flush rising gate slot',slot,c,a)
    for u in (-1.7,0.,1.71):
        move_door(bot('Crest',c+right*u+Z*9.48,a,.905))
    for u in (-1.26,.12,1.22):
        move_door(bot('Cascade',c+right*u+Z*9.52-fwd*.025,a,.70))
    move_door(bot('Cascade',c-fwd*.146+Z*8.39+right*.59,a,.83))
    light('T6 | High return','AREA',c+fwd*3.3+Z*6.3,c+fwd*1.58+Z*5.68,244,(.69,.80,1.),3.9,3.2)
    light('T6 | Passage return','POINT',c+fwd*2.32+Z*3.14,None,86.,(.68,.78,1.),1.20)
    light('T6 | Door spill','AREA',c-fwd*4.2+Z*8.8,c+Z*4.66,429,(.72,.83,1.),4.,2.3)
# For the project review: looking into the gate, looking up, and looking back into the court.
def existing(letter):return next(o for o in views.objects if o.name.startswith(letter+'  |'))
wide=existing('D');plan=existing('F')
front=camera('H  |  Door / room side',(3.08,-.85,1.73),(12.,0.,4.64),21.)
side=camera('I  |  Below the arch',(8.1,-2.82,1.57),(12.08,.09,4.22),24.)
reverse=camera('J  |  Door / corridor side',(18.76,.46,1.83),(12.,0.,4.28),19.)
# No cutaway in any view; keep the header and its planting in the plan.
if mode=='proof':
    shot(front,'Work_Front',1010,924,8)
    shot(side,'Work_Side',1060,812,8)
    shot(reverse,'Work_Return',1010,924,8)
else:
    scene.camera=wide;scene.render.resolution_x=2240;scene.render.resolution_y=1344;scene.cycles.samples=48
    save(src/'HM37_T6_ClosedHeader.blend')
    for c,n,w,h in [(front,'01_Gate',1664,1536),(side,'02_Arch',1856,1416),(reverse,'03_Return',1664,1536),
                    (wide,'04_Court',2240,1344),(plan,'05_Plan',1536,1536)]:
        shot(c,n,w,h,38 if c!=plan else 22)
