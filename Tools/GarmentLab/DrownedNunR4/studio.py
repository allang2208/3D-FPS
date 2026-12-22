"""Offline look development of the saved garment master. No scene changes saved."""
import bpy,sys,math,os
from mathutils import Vector
from pathlib import Path
opt=sys.argv[sys.argv.index('--')+1:]
path=Path(opt[0]);width=int(opt[1]);samples=int(opt[2]);shots=opt[3:]
path.mkdir(exist_ok=True,parents=True)
if path.name not in ('Loops',):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    asset=Path(os.environ['DN_R3'])/'Export/DrownedNun_Fitted_R3.glb' if path.name=='R3' else Path(os.environ['DN_WORK'])/'Export/DrownedNun_Fitted_R4.glb'
    bpy.ops.import_scene.gltf(filepath=str(asset),merge_vertices=False)
s=bpy.context.scene
s.render.engine='CYCLES'
s.cycles.samples=samples;s.cycles.use_denoising=True;s.cycles.max_bounces=5;s.cycles.diffuse_bounces=2
s.cycles.use_adaptive_sampling=True
s.cycles.adaptive_threshold=.02
s.render.image_settings.file_format='PNG';s.render.resolution_percentage=100;s.render.film_transparent=False
s.render.use_persistent_data=True
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - Medium High Contrast'
s.view_settings.exposure=0.
if os.getenv('DN_GPU','1')=='1':
    try:
        pref=bpy.context.preferences.addons['cycles'].preferences
        pref.compute_device_type='CUDA';pref.get_devices()
        for dv in pref.devices:dv.use=dv.type=='CUDA'
        if any(dv.use for dv in pref.devices):s.cycles.device='GPU'
    except Exception:pass
def mat(name,col,rough):
    m=bpy.data.materials.new(name);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*col,1);p.inputs['Roughness'].default_value=rough;return m
s.world=bpy.data.worlds.new('Studio');s.world.color=(.14,.16,.205)
def point(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
if path.name=='Loops':
    # Overlay the real quad edges of the working cage, without introducing a
    # triangulation diagonal in every panel for the topology illustration.
    line=mat('Wire | night',(.009,.019,.036),.57)
    wire=mat('Shell | pale celadon',(.265,.635,.603),.69)
    trim=mat('Goldwork | amber',(.81,.491,.19),.61)
    skin=mat('Body | ivory',(.646,.643,.541),.72)
    for i,col in enumerate(['01 | R4 body and fitting armature','02 | Habit - double hems','03 | Iris, cord, bronze and frayed edges']):
        for ob in bpy.data.collections[col].objects:
            if ob.type!='MESH':continue
            ob.data.materials.clear();ob.data.materials.append([skin,wire,trim][i])
            if i==2:continue
            ob.data.materials.append(line)
            mod=ob.modifiers.new('Author edges','WIREFRAME');mod.use_replace=False;mod.use_even_offset=False
            mod.material_offset=1;mod.thickness=.00071 if i else .00038;mod.offset=1.
def area(name,loc,watts,size,color,target=(0,0,1.2)):
    d=bpy.data.lights.new(name,'AREA');d.energy=watts;d.shape='DISK';d.size=size;d.color=color
    o=bpy.data.objects.new(name,d);s.collection.objects.link(o);o.location=loc;point(o,target)
area('Left window',(-2.2,-2.15,3.37),172,1.9,(1.,.891,.773))
area('Reflection',(2.3,-2.,1.46),69,2.15,(.65,.84,1.))
area('Skyline',(.93,1.69,3.21),240,1.35,(.86,.942,1.))
area('Backfill',(-1.88,1.64,1.81),62,1.5,(.88,.85,.76))
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.006))
floor=bpy.context.object;floor.data.materials.append(mat('Honed basalt',(.045,.065,.075),.44))
cam=bpy.data.objects.new('Portrait',bpy.data.cameras.new('80 mm'));s.collection.objects.link(cam);s.camera=cam
cam.data.type='ORTHO'
views={'Front':(0,3,2.14,(0,.02,.974),1.36),'ThreeQuarter':(32,4,2.14,(0,.02,.973),1.36),'Back':(180,4,2.14,(0,.06,.975),1.36),
       'Pendant':(-9,6,.50,(0,-.085,1.496),1.15),'Sleeve':(39,5,.92,(.195,-.003,1.134),1.16),
       'Embroidery':(166,7,.77,(0,.223,1.33),1.25),'Hem':(-24,6,.916,(0,.0,.32),.849),'Portrait':(-18,1,.824,(0,-.038,1.57),1.16)}
views['Clasp']=(-19,1,.42,(-.055,-.055,1.762),1.10)
views['Fibre']=(-11,1,.235,(-.007,-.095,1.455),1.02)
views['Waist']=(6,3,.525,(.02,-.063,1.188),.812)
if 'Turn' in shots:
    s.render.resolution_x=768;s.render.resolution_y=1024
    cam.data.ortho_scale=2.16
    target=Vector((0,.034,.964))
    for i in range(144):
        a=math.tau*i/144.
        cam.location=target+Vector((math.sin(a)*5,-math.cos(a)*5,.3))
        point(cam,target)
        s.render.filepath=str(path/('%04d.png'%i))
        bpy.ops.render.render(write_still=True)
    shots.remove('Turn')
if 'Plate' in shots:
    # Studio triptych constructed with real mesh instances, not a stitched image.
    from mathutils import Matrix
    src=[o for o in bpy.context.view_layer.objects if o.type=='MESH' and o!=floor and o.visible_get() and not o.hide_render]
    deps=bpy.context.evaluated_depsgraph_get()
    for o in src:
        original=o.evaluated_get(deps)
        mesh=bpy.data.meshes.new_from_object(original,depsgraph=deps)
        for xx,az in [(-1.15,0.),(0.,-36.),(1.15,180.)]:
            clone=bpy.data.objects.new('Look | '+o.name,mesh)
            s.collection.objects.link(clone)
            clone.matrix_world=Matrix.Translation((xx,0,0))@Matrix.Rotation(math.radians(az),4,'Z')@o.matrix_world
        o.hide_render=True
    s.render.resolution_x=width;s.render.resolution_y=round(width*.629)
    cam.location=(0,-6,.974+.28);point(cam,(0,.005,.974));cam.data.ortho_scale=3.47
    s.render.filepath=str(path/'Plate.png');bpy.ops.render.render(write_still=True);shots.remove('Plate')
views['Feet']=(-11,4,.70,(0,-.005,.168),.734)
views['Side']=(-85,3,2.14,(0,.166,.972),1.36)
views['Hand']=(15,6,.50,(.33,.012,.955),1.15)
for k in shots:
    az,el,span,target,ratio=views[k];a=math.radians(az);b=math.radians(el)
    cam.location=Vector(target)+Vector((math.sin(a)*math.cos(b),-math.cos(a)*math.cos(b),math.sin(b)))*5
    point(cam,target);cam.data.ortho_scale=span
    s.render.resolution_x=width;s.render.resolution_y=round(width*ratio)
    s.render.filepath=str(path/(k+'.png'));bpy.ops.render.render(write_still=True)
