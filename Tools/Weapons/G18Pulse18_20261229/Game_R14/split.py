"""Create a fixed slotted rail, a removable single-port pod and production UI sprites.
All geometry here is in the R9 Blender artwork frame, independent of the first person rigs.
"""
import bpy,sys,math,json,bmesh
from mathutils import Vector,Matrix
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from paths import *
from finish import triangles
bpy.ops.wm.open_mainfile(filepath=str(library/'Game_R9/P18_Port.blend'),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
src=[o for o in sc.objects if o.type=='MESH']
deck=next(o for o in src if o.name=='P18_176_Foreframe')
mat=deck.data.materials[0]
def adjust(o,low,high,a,b):
    inv=o.matrix_world.inverted()
    for v in o.data.vertices:
        q=o.matrix_world@v.co
        q.z=(a+(q.z*1000-low)*(b-a)/(high-low))*.001
        v.co=inv@q
    o.data.update()
adjust(deck,4.36,17.22,8.25,17.22)
bridge=next(o for o in src if o.name=='P18_480_Mounting bridge')
adjust(bridge,-5.668,7.63,-5.668,3.903)
# Inscribed regions of the existing atlas keep the original finish, normals and ORM.
sw={}
for o in src:
    k=o.get('finish','')
    if k not in ('core','gunmetal','machined','gasket','steel','pit','nickel','beadblast','graphite'):continue
    uv=o.data.uv_layers[0].data
    for f in o.data.polygons:
        if f.loop_total!=3:continue
        a,b,c=[uv[i].uv.copy() for i in f.loop_indices]
        x,y,z=(b-c).length,(a-c).length,(b-a).length
        if x+y+z<.0001:continue
        r=abs((b-a).cross(c-a))/(x+y+z)
        if k not in sw or r>sw[k][0]:sw[k]=(r,(a*x+b*y+c*z)/(x+y+z))
def active(group):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in group:ob.select_set(True)
    bpy.context.view_layer.objects.active=group[0]
def join(group):
    active(group)
    bpy.ops.object.convert(target='MESH')
    if len(group)>1:bpy.ops.object.join()
    return bpy.context.object
def prism(name,x0,x1,outline,finish,bevel,group='Rail'):
    # +X towards the grip. Closed section, weighted normals on long flats.
    v=[(x*.001,y*.001,z*.001)for x in (x0,x1)for y,z in outline]
    n=len(outline)
    faces=[list(reversed(range(n))),list(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n)for i in range(n)]
    m=bpy.data.meshes.new(name);m.from_pydata(v,[],faces)
    bm=bmesh.new();bm.from_mesh(m);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(m);bm.free()
    o=bpy.data.objects.new(name,m);sc.collection.objects.link(o)
    o['module']=group;o['bone']='WPN_root';o['finish']=finish
    m.materials.append(mat)
    active([o])
    mod=o.modifiers.new('Satin cut','BEVEL');mod.width=bevel*.001;mod.segments=2;mod.harden_normals=True
    mod=o.modifiers.new('Broad lands','WEIGHTED_NORMAL');mod.keep_sharp=True
    bpy.ops.object.convert(target='MESH')
    m=o.data;uv=m.uv_layers.new(name='UVMap')
    r,center=sw.get(finish,sw['steel'])
    for f in m.polygons:
        a,b=sorted(range(3),key=lambda i:abs(f.normal[i]))[:2]
        for j in f.loop_indices:
            pt=m.vertices[m.loops[j].vertex_index].co
            uv.data[j].uv=center+Vector((pt[a]+(.093 if a==0 else 0),pt[b]+(.093 if b==0 else 0)))*(r*16)
    return o
rail=[prism('P18 · flush rail spine',-128.75,-56.12,[(-8.2,6.62),(8.2,6.62),(9.28,7.52),(9.28,9.12),(-9.28,9.12),(-9.28,7.52)],'core',.29)]
rail.append(prism('P18 · dark channel',-128.32,-56.68,[(-7.8,5.97),(7.8,5.97),(8.1,7.19),(-8.1,7.19)],'gasket',.15))
# Front and rear shoulders, seven stepped lands and exposed dark gaps.
for i in range(7):
    x=-128.17+i*10.34
    width=8.46 if i in (0,6) else 7.55
    rail.append(prism('P18 · rail tooth %02d'%i,x,x+width,[(-8.7,3.90),(8.7,3.90),(10.52,5.50),(10.52,6.28),(8.45,7.58),(-8.45,7.58),(-10.52,6.28),(-10.52,5.50)],'gunmetal',.23))
    for side in (-1,1):
        rail.append(prism('P18 · polished crest',x+.43,x+width-.43,[(side*y,z)for y,z in ((10.36,5.69),(10.56,5.69),(10.56,5.96),(10.36,5.96))],'steel',.05))
jaws=[]
for side in (-1,1):
    jaws.append(prism('P18 · wrap jaw',-96.52,-62.66,[(side*y,z) for y,z in ((9.15,1.4),(12.24,1.4),(12.24,7.68),(10.16,8.04),(9.04,7.39),(10.63,6.36),(10.63,5.26),(9.15,3.89))],'gunmetal',.16,'13_Sensor'))
jaws.append(prism('P18 · keyed stop',-78.83,-76.77,[(-7.9,3.2),(7.9,3.2),(7.9,5.92),(-7.9,5.92)],'steel',.11,'13_Sensor'))
# Align stop to the gap after tooth four.
jaws[-1].location.x=-.00019
sc['assembly']='P18 · frame and rail / separate marker launcher'
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(DEST/'P18_Rail_and_Launcher.blend'),compress=True)
objs=src+rail+jaws
# Produce only in-game icons. No review shots.
icon=(tool.parent/'Game_R1/b_split.py').read_text(encoding='utf8')
icon=icon[icon.index('def shoot()'):icon.index("if 'meshonly'")]
icon=icon.replace("('ue_g18_optic_g18_p18_reflex',True)","('ue_g18_receiver_g18_pulse18',False),('tactical_smart_marker_launcher',True)").replace("ob.hide_render=(ob['module']=='06_Reflex')!=optic","ob.hide_render=ob['module']=='06_Reflex' or (ob['module']=='13_Sensor')!=optic").replace('sc.render.threads=10','sc.render.threads=6')
if 'icons' in sys.argv:
    exec(icon)
    shoot()
    sys.exit(0)
def reduce(o,k):
    if len(o.data.polygons)<54:return
    m=o.modifiers.new('Distance','DECIMATE');m.ratio=k;m.use_collapse_triangulate=True
    n=o.modifiers.new('Edge','WEIGHTED_NORMAL');n.keep_sharp=True
def assign(o,k):
    o.data.materials.clear();o.data.materials.append(bpy.data.materials.get(k) or bpy.data.materials.new(k))
    for f in o.data.polygons:f.material_index=0
    o.data.uv_layers[0].name='UVMap'
reduce(deck,.22)
for o in rail:assign(o,'M_P18_Sensor')
for o in src:
    if o['module']=='13_Sensor':
        if o.name!='P18_451_Pod casting' and o.name.startswith('P18_') and 'part_id' in o and int(o['part_id'])<800:
            reduce(o,.34 if o.get('detail',0)>1 else .22)
        assign(o,'M_P18_Sensor')
for o in jaws:assign(o,'M_P18_Sensor')
pod=join([o for o in src if o['module']=='13_Sensor']+jaws)
# UE asset origin is at the open port. Blender -Y becomes UE +Y.
pod.data.transform(Matrix.Rotation(math.pi*.5,4,'Z')@Matrix.Translation(Vector((.1327,0,.0094)))@pod.matrix_world)
pod.matrix_world=Matrix.Identity(4)
pod.name='SM_P18_MarkerLauncher'
bpy.data.libraries.write(str(DEST/'P18_Launcher.blend'),{pod},compress=True)
for level,ratio in enumerate((1.,.56,.30,.15)):
    q=pod.copy();q.data=pod.data.copy();sc.collection.objects.link(q)
    if level:reduce(q,ratio)
    active([q]);bpy.ops.object.convert(target='MESH')
    triangles(q)
    p=out('Launcher')/(pod.name+('_LOD%d'%level if level else '')+'.fbx')
    bpy.ops.export_scene.fbx(filepath=str(p),use_selection=True,use_mesh_modifiers=False,object_types={'MESH'},mesh_smooth_type='FACE',axis_forward='-Y',axis_up='Z',use_tspace=True,bake_anim=False,apply_unit_scale=True,path_mode='STRIP')
    bpy.data.objects.remove(q,do_unlink=True)
# Rebuild the foreframe root so no old geometry fills the new rail slots.
root=[o for o in sc.objects if o.type=='MESH' and o.get('module') not in ('06_Reflex','13_Sensor','10_GripInsets','12_Magazine','Rail') and o.get('bone')=='WPN_root']
for o in root:
    assign(o,'M_P18_Body')
    if o!=deck:reduce(o,.62 if o.get('module')=='05_Irons' or 'OLED' in o.name else .53 if 'Palm contour' in o.name or o.get('finish_zone')=='Control' else .34 if o.get('detail',0)>1 else .22)
new=[]
for mesh,slot in [(join(root),'M_P18_Body'),(join(rail),'M_P18_Sensor')]:
    triangles(mesh)
    mesh.name=slot+'_WPN_root';mesh['slot']=slot;mesh['bone']='WPN_root';new.append(mesh)
with bpy.data.libraries.load(str(library/'Game_R9/P18_BodyModules.blend')) as (db,dd):
    dd.objects=[n for n in db.objects if n not in ('M_P18_Body_WPN_root','M_P18_Sensor_WPN_root')]
modules=list(dd.objects)+new
(WORK/'parts.json').write_text(json.dumps([o.name for o in modules]))
bpy.data.libraries.write(str(DEST/'P18_BodyModules.blend'),set(modules),compress=True)
