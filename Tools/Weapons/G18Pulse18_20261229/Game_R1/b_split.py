"""P18 Game_R1. Build native body modules, separate +X forward optic, reticle and game icons."""
import bpy,json,sys,math
from pathlib import Path
from mathutils import Vector,Matrix
from collections import defaultdict
sys.path.insert(0,str(Path(__file__).parent))
from paths import DEST,PREV,out,WORK
bpy.ops.wm.open_mainfile(filepath=str(PREV/'P18_Finish.blend'),load_ui=False)
sc=bpy.context.scene
bpy.context.preferences.filepaths.save_version=0
objs=[o for o in sc.objects if o.type=='MESH']
def active(q):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in q:ob.select_set(True)
    bpy.context.view_layer.objects.active=q[0]
def join(q):
    active(q)
    if len(q)>1:bpy.ops.object.join()
    return bpy.context.object
def shoot():
    d=out('Raw')
    sc.world=bpy.data.worlds.new('Inventory')
    sc.world.use_nodes=True
    t=sc.world.node_tree
    env=t.nodes.new('ShaderNodeTexEnvironment')
    env.image=bpy.data.images.load(str(Path(bpy.utils.system_resource('DATAFILES'))/'studiolights/world/studio.exr'))
    t.links.new(env.outputs[0],t.nodes.get('Background').inputs[0]);t.nodes.get('Background').inputs[1].default_value=.37
    sc.render.engine='CYCLES';sc.render.film_transparent=True
    sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGBA'
    sc.render.threads_mode='FIXED';sc.render.threads=10
    sc.cycles.samples=12;sc.cycles.use_denoising=True;sc.cycles.max_bounces=4
    sc.view_settings.view_transform='Khronos PBR Neutral';sc.view_settings.look='None';sc.view_settings.exposure=-.64
    sc.render.resolution_x=sc.render.resolution_y=1320;sc.render.resolution_percentage=100
    cam=bpy.data.cameras.new('Product');eye=bpy.data.objects.new('Product',cam);sc.collection.objects.link(eye)
    sc.camera=eye;cam.type='ORTHO';cam.clip_start=.001
    eye.rotation_euler=(math.pi/2,0,0)
    for pos,size,power in [((-.095,-.21,.245),.315,1.76),((.05,.075,.189),.285,3.15),((.12,-.29,.042),.18,.5),((-.25,-.05,.06),.085,.58),((-.07,-.42,.02),.46,.285)]:
        l=bpy.data.lights.new('Strip','AREA');l.energy=power;l.shape='RECTANGLE';l.size=size;l.size_y=size*.6
        o=bpy.data.objects.new('Strip',l);sc.collection.objects.link(o);o.location=pos
        o.rotation_euler=(Vector((-.028,0,.018))-o.location).to_track_quat('-Z','Y').to_euler()
    for label,optic in [('ue_g18_optic_g18_p18_reflex',True)]:
        for ob in objs:ob.hide_render=(ob['module']=='06_Reflex')!=optic
        vs=[ob.matrix_world@Vector(v) for ob in objs if not ob.hide_render for v in ob.bound_box]
        lo,hi=[Vector([fn(v[i]for v in vs)for i in range(3)])for fn in (min,max)]
        eye.location=(hi+lo)*.5+Vector((0,-.6,0));cam.ortho_scale=max(hi.x-lo.x,hi.z-lo.z)*1.12
        sc.render.filepath=str(d/(label+'.png'));bpy.ops.render.render(write_still=True)
    for ob in objs:ob.hide_render=False
if 'meshonly' not in sys.argv:shoot()
def setmat(o,slot):
    o.data.materials.clear();o.data.materials.append(bpy.data.materials.get(slot) or bpy.data.materials.new(slot))
    for f in o.data.polygons:f.material_index=0
def dec(o,ratio):
    if len(o.data.polygons)<54 or ratio>=1:return
    mod=o.modifiers.new('Distance','DECIMATE');mod.ratio=ratio;mod.use_collapse_triangulate=True
    n=o.modifiers.new('Face','WEIGHTED_NORMAL');n.keep_sharp=True
body=defaultdict(list);housing=[];glass=[]
for o in objs:
    mod=o['module']
    if mod=='06_Reflex':
        (glass if o['finish']=='glass' else housing).append(o)
        continue
    slot={'10_GripInsets':'M_P18_Grip','12_Magazine':'M_G18_Magazine','13_Sensor':'M_P18_Sensor'}.get(mod,'M_P18_Body')
    setmat(o,slot);body[slot,o['bone']].append(o)
    ratio=.62 if mod=='05_Irons' or 'OLED' in o.name else .53 if ('Palm contour' in o.name or o['finish_zone']=='Control') else .34 if o['detail']>1 else .22
    dec(o,ratio)
allparts=[]
for (slot,bone),q in body.items():
    active(q);bpy.ops.object.convert(target='MESH')
    ob=join(q);ob.name=slot+'_'+bone
    ob['bone']=bone;ob['slot']=slot
    allparts.append(ob)
(WORK/'parts.json').write_text(json.dumps([o.name for o in allparts]))
bpy.data.libraries.write(str(out()/'P18_BodyModules.blend'),set(allparts),compress=True)
# Optic authored with datum at the top of the slide directly beneath the rear sight mount.
# The mount uses the common G18 anchor; the reticle is aligned to the optical window.
anchor=Vector((.033,0,.04470))
M=Matrix.Rotation(math.pi,4,'Z')@Matrix.Translation(-anchor)
case=join(housing);pane=join(glass)
for ob,slot in [(case,'M_P18_Housing'),(pane,'M_P18_Lens')]:
    ob.data.transform(M@ob.matrix_world);ob.matrix_world=Matrix.Identity(4)
    setmat(ob,slot);ob.data.uv_layers[0].name='UVMap'
rx=.0300;rz=(300-76.0)*.000218-anchor.z;w=.0073;h=.00348
me=bpy.data.meshes.new('P18_Reticle')
me.from_pydata([(rx,w,rz-h),(rx,-w,rz-h),(rx,-w,rz+h),(rx,w,rz+h)],[],[(0,1,2),(0,2,3)])
uv=me.uv_layers.new(name='UVMap')
for loop in me.loops:uv.data[loop.index].uv=[(0,0),(1,0),(1,1),(0,1)][loop.vertex_index]
mark=bpy.data.objects.new('Reticle',me);sc.collection.objects.link(mark);setmat(mark,'M_P18_Reticle')
optic=out('Optic')
info=dict(sockets={'SightRear':[rx*100,0,rz*100],'SightFront':[rx*100+10,0,rz*100],
    'SightUp':[rx*100,0,rz*100+1],'AimCenter':[rx*100,0,rz*100]},lods=[])
for i,k in enumerate([1.,.62,.37,.19]):
    copies=[]
    for ob in [case,pane,mark]:
        q=ob.copy();q.data=ob.data.copy();sc.collection.objects.link(q)
        if ob==case:dec(q,k)
        copies.append(q)
    active(copies);bpy.ops.object.convert(target='MESH')
    mesh=join(copies);mesh.name='SM_P18_MicroReflex'
    file=optic/('SM_P18_MicroReflex_LOD%d.fbx'%i)
    bpy.ops.export_scene.fbx(filepath=str(file),use_selection=True,use_mesh_modifiers=False,object_types={'MESH'},
        mesh_smooth_type='FACE',axis_forward='-Y',axis_up='Z',use_tspace=True,bake_anim=False,apply_unit_scale=True,path_mode='STRIP')
    info['lods'].append(file.name)
    if i==0:bpy.data.libraries.write(str(optic/'P18_Optic.blend'),{mesh},compress=True)
    bpy.data.objects.remove(mesh,do_unlink=True)
(optic/'manifest.json').write_text(json.dumps(info,indent=2))
print('P18_GAME_PARTS',sum(len(o.data.polygons)for o in allparts),'BODY',info,flush=True)
