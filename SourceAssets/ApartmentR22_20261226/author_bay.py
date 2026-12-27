"""Add facade assemblies to the recovered waterfront using AP17/18 coordinates in metres."""
import bpy,math,sys,json,ast
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import base,project,r,write
src=r.parent/'CyberpunkApartmentRebuild20261022'
out=base/'Bay'
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(src/'RefinementV19/LuminousSkyline_Source.blend'))
scene=bpy.context.scene
groups={}
ATLAS_METRES=(76.8,121.6)
grammar=ast.parse((r.parent/'CyberpunkBayBuildings20261022/author_scene.py').read_text(encoding='utf8'))
helpers={'face','box','beam','outline','shell','ring'}
exec(compile(ast.Module(body=[n for n in grammar.body if isinstance(n,ast.FunctionDef) and n.name in helpers],type_ignores=[]),'AP22_dimensions','exec'),globals())
emit=face
def face(g,vs,mat='Frame',uv=None):
    if uv is None:
        v=Vector(vs[0]);n=(Vector(vs[1])-v).cross(Vector(vs[2])-v)
        i=max(range(3),key=lambda k:abs(n[k]))
        axis=[k for k in range(3) if k!=i]
        uv=[(p[axis[0]]/12,p[axis[1]]/12) for p in vs]
    emit(g,vs,mat,uv)
def line(g,p,q,w,role='Frame'):
    if abs(p[2]-q[2])>0 and p[:2]==q[:2]:
        box(g,(*p[:2],(q[2]+p[2])*.5),(w,w,abs(q[2]-p[2])),role)
    else:beam(g,p,q,w,w,role)
# Top bridge is a daylight truss built around the existing occupied glazed floor.
g='SkyLink'
x,y=-680,1430
for level in [244,146]:
    for side in [-1,1]:
        sy=y+side*15.45
        for dz in [.28,11.36]:
            box(g,(x,sy,level+dz),(46.8,1.25,.94),'Frame')
            box(g,(x,sy+.67*side,level+dz+.14),(46.5,.24,.44),'LightTeal' if dz>1 else 'LightGold')
        for j in range(6):
            sx=x-22.5+7.5*j
            a=level+(.65 if j%2==0 else 11)
            b=level+(11 if j%2==0 else .65)
            line(g,(sx,sy,a),(sx+7.5,sy,b),.86)
            box(g,(sx,sy,a),(1.6,1.5,1.25),'Frame')
            for k in [1,2]:box(g,(sx+2.5*k,sy-side*.71,level+5.76),(.24,.36,10.4),'Frame')
    for j in range(7):box(g,(x-22.5+7.5*j,y,level+11.93),(.65,32.4,.45),'Frame')
for sx,w,h in [(x-25,33,342),(x+26,29,274)]:
    z=17.2+h+6.35
    box(g,(sx,y-31.6,z),(w*.92,.76,.88),'LightTeal')
    for side in [-1,1]:
        line(g,(sx+side*w*.42,y-31.6,z),(sx+side*w*.441,y-33.5,z-74),.72,'LightTeal')
        for j in range(3):
            box(g,(sx+side*(w*.42-j*.9),y-31.5,z+.75),(1,2,2+1.35*j),'Frame')
# Finned elliptical lantern. Stepped shoe spans the roof of the tallest east cluster tower.
g='Helix'
x,y=411,1695
z=248.1
for i,(rx,ry,dh) in enumerate([(15.1,18.9,0),(15.65,19.45,4.2),(16,20,8.4)]):
    shell(g,x,y,z+dh,rx*2,ry*2,4.2,'WarmBands',32)
    ring(g,x,y,z+dh+3.6,rx*2+1.4,ry*2+1.4,.55,.85,'Frame',32)
shell(g,x,y,z+12.6,25,31,26.6,'AmberTerrace',40)
for i in range(7):
    zz=z+12.6+i*3.8
    ring(g,x,y,zz,26.1,32,.65,1.1,'Frame',40)
    ring(g,x,y,zz-.27,26.3,32.15,.33,.55,'LightGold',40)
def rib(t,rx=15.8,ry=19.3):
    return (x+rx*math.cos(t),y+ry*math.sin(t))
def crest(t):return z+43.8+9.2*math.cos(t-.15)+2.6*math.sin(2*t)
for j in range(60):
    t=math.tau*j/60;t1=math.tau*(j+1)/60
    zz=crest(t);bot=z+10.8
    # Open crescent exposes the occupied glazed lantern through an aperture.
    if 40<=j<49: bot=zz-5.2
    p=rib(t)
    line(g,(*p,bot),(*p,zz),.87)
    line(g,(*p,zz-.4),(*rib(t1),crest(t1)-.4),.65)
    line(g,(*rib(t,15.45,19),zz-1.1),(*rib(t1,15.45,19),crest(t1)-1.1),.38,'LightGold')
    if j%5==0:
        line(g,(*rib(t,12,15),z+37),(*p,zz-1.1),.6)
    if (j<39 or j>=49) and j%2==0:
        line(g,(*rib(t,16.3,19.8),z+13),(*rib(t,16.3,19.8),zz-1),.25,'LightPearl')
for dx in (-.87,.87):box(g,(x+6.8+dx,y-20.4,182),(1.08,2.9,153),'Frame')
box(g,(x+6.8,y-22.07,182),(.94,.48,152.8),'Signal')
# Approach shelters. Posts sit on the existing 3.9 m pier decks, clear of boarding on the east.
for j,(x,y) in enumerate([(-760,1080),(-270,1160),(200,1280)]):
    g='Arcade'+str(j)
    for xx in [x-21.7,x-15.1]:
        for dy in [-123,-116,-109,-102,-95]:
            for zz,h,w in [(4.16,.52,.96),(6.78,4.95,.46),(9.3,.54,.9)]:
                box(g,(xx,y+dy,zz),(w,w,h),'Frame')
            line(g,(xx,y+dy,8.05),(xx,y+dy+1.55,9.47),.26)
        box(g,(xx,y-109,9.64),(.68,30.6,.64),'Frame')
        box(g,(xx-.14,y-109,9.43),(.86,30.45,.24),'LightGold')
    for xx in range(9):
        box(g,(x-21.7+xx*.825,y-109,9.87),(.66,30,.32),'Frame')
    for dy in [-123.9,-94.1]:
        box(g,(x-18.4,y+dy,9.48),(7.4,.36,.55),'LightGold')
# Source is also used to bake the reflection. UE import uses the existing mirrored waterfront transform.
mats={m.name:m for m in bpy.data.materials}
signal=bpy.data.materials.new('Signal');signal.use_nodes=True
bs=next(n for n in signal.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
bs.inputs['Emission Color'].default_value=(1,.07,.023,1);bs.inputs['Emission Strength'].default_value=.86
bs.inputs['Base Color'].default_value=(.26,.025,.009,1);mats['Signal']=signal
records={}
for key,data in groups.items():
    name='SM_AP22_'+key
    me=bpy.data.meshes.new(name);me.from_pydata(data['v'],[],data['f']);me.update()
    ob=bpy.data.objects.new(name,me);scene.collection.objects.link(ob);ob.location.y=-615
    roles=list(dict.fromkeys(data['m']))
    for role in roles:me.materials.append(mats[role])
    coords=me.uv_layers.new(name='FacadeMetres')
    for p,material,uv in zip(me.polygons,data['m'],data['uv']):
        p.material_index=roles.index(material)
        for li,c in zip(p.loop_indices,uv):coords.data[li].uv=c
    clone=ob.copy();clone.data=me.copy();clone.location=(0,0,0);scene.collection.objects.link(clone)
    for v in clone.data.vertices:v.co=((-v.co.x+10)*1.25,-(v.co.y-615)*1.25,(v.co.z-90)*1.25)
    bpy.ops.object.select_all(action='DESELECT');clone.select_set(True);bpy.context.view_layer.objects.active=clone
    mod=clone.modifiers.new('Triangles','TRIANGULATE');bpy.ops.object.modifier_apply(modifier=mod.name)
    fbx=out/(name+'.fbx')
    bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE',use_tspace=True)
    records[key]=dict(name=name,roles=roles,triangles=len(clone.data.polygons))
    bpy.data.objects.remove(clone,do_unlink=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Harbor.blend'))
write(out/'bay.json',records)
print('AP22 Bay created',records,flush=True)
