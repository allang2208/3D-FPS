"""Blender 5.1. Build the variants with their game geometry and native UVs, then render the three mounted grips."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from hosts import *
def newmat(label,lit=False):
    maps=[tex/('T_DE50_'+label+'_'+t+'.png') for t in ('BC','ORM','N_GL')]
    if lit:maps.append(r1/'Textures/T_Ferro_Shell_Emissive.png')
    return mat('MI_DE50_'+label,maps,False)
def mesh(kind):
    data=np.load(info/(kind+'.npz'))
    k='SM_DE50_RedSpine_'+kind
    m=bpy.data.meshes.new(k);m.from_pydata((data['v']*.001).tolist(),[],data['f'].tolist())
    m.update()
    uv=m.uv_layers.new(name='UV0_PBR')
    uv.data.foreach_set('uv',data['uv'][data['f']].astype('f').flatten())
    for f in m.polygons:f.use_smooth=True
    m.materials.append(newmat('RedSpine_'+kind))
    m.update()
    ob=bpy.data.objects.new(k,m)
    bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True);bpy.context.view_layer.objects.active=ob
    bpy.ops.export_scene.fbx(filepath=str(export/(k+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',use_tspace=True,bake_anim=False)
    return ob
def image(name,axis,center,size,w,h,samples):
    s=bpy.context.scene;cam=s.camera
    target=Vector(center)*.001
    cam.location=target+Vector(axis).normalized()*.65
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.type='ORTHO';cam.data.ortho_scale=size*.001
    s.render.resolution_x=w;s.render.resolution_y=h;s.render.resolution_percentage=100
    s.render.image_settings.file_format='PNG';s.cycles.samples=samples
    s.render.filepath=str(rev/(name+'.png'))
    bpy.ops.render.render(write_still=True)
def stage(kind):
    path=base/'DE50_Ferro_Batched.blend' if kind=='Ferro' else info/(kind+'.blend')
    bpy.ops.wm.open_mainfile(filepath=str(path));bpy.context.preferences.filepaths.save_version=0
    sc=bpy.context.scene
    if kind=='Ferro':
        body=next(o for o in sc.objects if '• Body' in o.name)
        ix=next(i for i,m in enumerate(body.data.materials) if 'Shell' in m.name)
        red=newmat('Ferro_RedSpine',True);plain=newmat('Ferro_Plain',True)
        plain.use_fake_user=True;body.data.materials[ix]=red
        def mode(on):body.data.materials[ix]=red if on else plain
        studio.gpu()
    else:
        o=mesh(kind)
        def mode(on):o.hide_render=not on
        studio.setup()
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=4
    sc.view_settings.exposure=-.64 if kind!='Stock' else -.35
    sc.render.film_transparent=False
    for light in sc.objects:
        if light.type=='LIGHT':
            light.location.y+=.054;light.location.z-=.03
    mode(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                sp=area.spaces.active;sp.overlay.show_overlays=False;sp.clip_start=.0001;sp.clip_end=40
                sp.region_3d.view_perspective='ORTHO';sp.region_3d.view_location=Vector((0,.043,-.037))
                sp.region_3d.view_distance=.17;sp.region_3d.view_rotation=Vector((-1,-.32,-.13)).to_track_quat('-Z','Y')
                sp.shading.type='SOLID';sp.shading.color_type='TEXTURE'
    close=((1,.26,.115),(0,45,-43),156,1620,1500,17)
    if 'draft' in sys.argv:
        image(kind+'_Study',*close[:3],936,864,7)
        continue_render=False
    else:continue_render=True
    if not continue_render:return
    image(kind+'_Grip',*close)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/('DE50_RedSpine_'+kind+'.blend')),compress=True,relative_remap=True)
    mode(False);image(kind+'_Original',*close)
    mode(True)
    image(kind+'_Overview',(1,-.34,.22),(0,-41 if kind=='Ferro' else -30,-14),334,1920,1160,16)
    image(kind+'_Detail',(1,.44,-.12),(0,54,-55),99,1500,1330,19)
    if kind=='Stock':
        for other in sc.objects:
            if other.type=='MESH' and other!=o:other.hide_render=True
        sc.render.film_transparent=True;sc.render.image_settings.color_mode='RGBA'
        image('GripIcon',(1,-.32,.37),(0,50,-51),116,1200,1200,18)
for label in ['Stock','Pyre','Ferro']:
    if 'one' not in sys.argv or label in sys.argv:stage(label)
