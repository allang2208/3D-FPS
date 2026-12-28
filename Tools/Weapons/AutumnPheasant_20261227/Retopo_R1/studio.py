"""Orthographic physical model comparison. Two bind-space meshes use a camera-aligned presentation parent."""
import sys,bpy,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meshlib import *
from surface import surface
from editable import add_controls
from mathutils import Vector,Matrix
def lighting(sc,rot):
    world=bpy.data.worlds.new('Polar • softbox');world.use_nodes=True;sc.world=world
    tree=world.node_tree;n=tree.nodes;l=tree.links.new
    bg=n.get('Background');env=n.new('ShaderNodeTexEnvironment')
    env.image=bpy.data.images.load(str(Path(bpy.utils.system_resource('DATAFILES',path='studiolights/world'))/'studio.exr'))
    env.location=(-760,0)
    coord=n.new('ShaderNodeTexCoord');coord.location=(-1230,0)
    mapping=n.new('ShaderNodeMapping');mapping.location=(-1010,0);mapping.inputs['Rotation'].default_value[2]=rot
    l(coord.outputs['Generated'],mapping.inputs[0]);l(mapping.outputs[0],env.inputs[0]);l(env.outputs[0],bg.inputs[0])
    bg.inputs[1].default_value=1.05
def emissive(nm,col):
    m=bpy.data.materials.new(nm);m.use_nodes=True;nodes=m.node_tree.nodes
    e=nodes.new('ShaderNodeEmission');e.inputs[0].default_value=(*col,1)
    m.node_tree.links.new(e.outputs[0],nodes.get('Material Output').inputs[0]);return m
def gpu(sc):
    sc.render.engine='CYCLES'
    pref=bpy.context.preferences.addons['cycles'].preferences
    for kind in ['OPTIX','CUDA']:
        try:
            pref.compute_device_type=kind;pref.refresh_devices()
            if any(d.type==kind for d in pref.devices):
                for d in pref.devices:d.use=d.type==kind
                sc.cycles.device='GPU';break
        except Exception:pass
    sc.cycles.samples=40;sc.cycles.use_denoising=True;sc.cycles.max_bounces=5
    sc.cycles.use_adaptive_sampling=True;sc.cycles.adaptive_threshold=.025
    sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=.18
def invisible(o):
    o.visible_diffuse=False;o.visible_glossy=False;o.visible_transmission=False;o.visible_shadow=False
    o.visible_volume_scatter=False
def make(k,preview):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    sc=bpy.context.scene;sc.name='725   /   '+k+'   /   R1'
    objs=[]
    for t in ('hi','lo'):
        ob=build(k,t,surface)
        if t=='lo':mikk(ob.data)
        ob['Mesh role']='Master' if t=='hi' else 'R1'
        ob['Origin']='Mesh coordinates are in original 725 bind space. Parent is for presentation only.'
        objs.append(ob)
    light=k=='BL01'
    vec=Vector((.41,1,.295) if light else (-1,-.22,.168)).normalized()
    q=vec.to_track_quat('Z','Y');u=q@Vector((1,0,0));v=q@Vector((0,1,0))
    verts=np.load(W/(k+'-hi.npz'))['v']
    local=verts@np.array(q.to_matrix())
    mn,mx=local.min(0),local.max(0)
    center=q@Vector(.5*(mn+mx))
    dx,dy,dz=mx-mn
    # Square pixels and one orthographic scale throughout both halves.
    width=(dx*2.34 if light else dx*1.105)
    height=dy*(1.29 if light else 2.42)
    cols=2 if light else 1
    rx=1840 if light else 2048
    if preview:rx=1000
    sc.render.resolution_x=rx;sc.render.resolution_y=2*round(rx*height/width/2)
    cd=bpy.data.cameras.new('Matched orthographic');cd.type='ORTHO';cd.ortho_scale=max(width,height);cd.clip_start=.001;cd.clip_end=120.
    cam=bpy.data.objects.new('725 | Comparison',cd);sc.collection.objects.link(cam)
    cam.rotation_euler=q.to_euler();cam.location=vec*3;sc.camera=cam
    lighting(sc,.43 if light else 1.73);gpu(sc)
    if preview:sc.cycles.samples=5
    studio=bpy.data.collections.new('01 • Studio');sc.collection.children.link(studio)
    def point(x,y,z):return u*x+v*y+vec*z
    def panel(name,x,y,w,h,z,m):
        mesh=bpy.data.meshes.new(name);mesh.from_pydata([(-w/2,-h/2,0),(w/2,-h/2,0),(w/2,h/2,0),(-w/2,h/2,0)],[],[(0,1,2,3)])
        mesh.materials.append(m);o=bpy.data.objects.new(name,mesh);studio.objects.link(o);o.rotation_euler=q.to_euler();o.location=point(x,y,z);invisible(o);return o
    brass=emissive('Champagne ink',(.71,.441,.187))
    ink=emissive('Pearl ink',(.76,.825,.868))
    line=emissive('Line',(.096,.127,.14))
    bg=emissive('Slate',(.016,.027,.034))
    nn=bg.node_tree.nodes;links=bg.node_tree.links.new
    co=nn.new('ShaderNodeTexCoord');grad=nn.new('ShaderNodeVectorMath');grad.operation='DISTANCE';grad.inputs[1].default_value=(.43,.64,.5)
    ramp=nn.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color=(.056,.079,.087,1);ramp.color_ramp.elements[1].color=(.005,.011,.016,1);ramp.color_ramp.elements[1].position=.76
    links(co.outputs['Generated'],grad.inputs[0]);links(grad.outputs[1],ramp.inputs[0]);links(ramp.outputs[0],nn.get('Emission').inputs[0])
    panel('Backdrop',0,0,width*1.01,height*1.01,-.6,bg)
    font=bpy.data.fonts.load('C:/Windows/Fonts/bahnschrift.ttf')
    def label(name,x,y,size,m,align='LEFT'):
        data=bpy.data.curves.new(name,'FONT');data.body=name;data.size=size;data.align_x=align;data.align_y='CENTER'
        data.font=font;data.space_character=1.09;data.materials.append(m)
        ob=bpy.data.objects.new(name,data);studio.objects.link(ob);ob.rotation_euler=q.to_euler();ob.location=point(x,y,.5);invisible(ob)
    title={'QR':'QR','Xuanyu':'XUANYU','BL01':'BL01'}[k]
    side=width/cols
    for i,ob in enumerate(objs):
        x=(i-.5)*side if light else 0;y=0 if light else (.5-i)*height*.5
        h=height if light else height*.5
        group=bpy.data.objects.new('Display offset '+str(i+1),None);sc.collection.objects.link(group)
        group.location=point(x,y-.029*h,0)-center;group.empty_display_size=.003
        ob.parent=group
        ob.location=(0,0,0)
        ob['Triangles']=len(ob.data.loop_triangles)
        margin=.042*side;size=.024*side if light else .0183*side
        ty=y+h*.418
        x0=x-side*.5+margin
        panel('Index',x0+size*.1,ty,size*.2,size*.81,.45,brass)
        label(title+'   /   '+('MASTER' if i==0 else 'RETOPO   R1'),x0+size*.73,ty,size,ink)
        label(f'{len(ob.data.loop_triangles):,}  TRI',x+side*.5-margin,ty,size,brass,'RIGHT')
    panel('Separator',0,0,width*.00065 if light else width*.916,height*.93 if light else width*.00065,.45,line)
    # Only the original environment and distant studio lights illuminate the models.
    for labelname,orientation,power,color,angle in [
        ('North',(.1,.65,.7),1.25,(1.,.89,.76),.55),
        ('Rim',(-.22,.55,-1.),2.3,(.64,.81,1.),.35),
        ('Fill',(.4,-.7,.3),.56,(.75,.86,1.),.68)]:
        l=bpy.data.lights.new(labelname,'SUN');l.energy=power;l.color=color;l.angle=angle
        o=bpy.data.objects.new(labelname,l);studio.objects.link(o)
        aim=point(*orientation);o.rotation_euler=aim.to_track_quat('Z','Y').to_euler();o.location=aim*2
    bpy.context.view_layer.objects.active=objs[1];objs[1].select_set(True)
    bpy.context.view_layer.update()
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active;space.overlay.show_overlays=False
                space.region_3d.view_perspective='CAMERA';space.region_3d.view_camera_zoom=8
                space.clip_start=.0005;space.clip_end=120.
                space.shading.color_type='MATERIAL'
    if not preview:
        add_controls(objs[1],k)
        sc['Version']='725 / Retopo_R1'
        sc['Usage']='Display parents are for the comparison. Use the sibling Meshes directory for neutral-frame FBX files.'
        for img in bpy.data.images:
            if img.source=='FILE' and not img.packed_file:img.pack()
        # Do not redistribute the workstation font.
        font.filepath='C:/Windows/Fonts/bahnschrift.ttf'
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/('725_'+k+'_R1.blend')),compress=True,relative_remap=False)
    sc.render.filepath=str(REV/(k+('_draft' if preview else '_R1')+'.png'))
    bpy.ops.render.render(write_still=True)
args=sys.argv[sys.argv.index('--')+1:]
for k in args[1:] or list(keys):make(k,args[0]=='draft')
