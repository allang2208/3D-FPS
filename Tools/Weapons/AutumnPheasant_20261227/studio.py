import bpy,sys,pickle,json,math
from mathutils import Vector,Matrix
from pathlib import Path
here=Path(__file__).resolve().parent
work=here.parents[2]/'Work'/here.name/'R3'
master=work/'Master'
review=work/'Review';review.mkdir(exist_ok=True)
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
scene=bpy.context.scene
labels=['Walnut','Bluing','Chase']
def look(ob,target):
    ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()
def setup():
    global scene
    bpy.ops.wm.open_mainfile(filepath=str(work/'Form.blend'))
    scene=bpy.context.scene
    bpy.context.preferences.filepaths.save_version=0
    studio=bpy.data.collections.new('02  /  Photographic stage');scene.collection.children.link(studio)
    world=bpy.data.worlds.new('Slate • soft cyclorama');scene.world=world
    tree=world.node_tree if world.use_nodes else None
    if not tree:
        world.use_nodes=True;tree=world.node_tree
    def new(k):return tree.nodes.new(k)
    def wire(a,b):tree.links.new(a,b)
    i=new('ShaderNodeTexEnvironment')
    hdri=Path(bpy.utils.system_resource('DATAFILES',path='studiolights/world'))/'studio.exr'
    i.image=bpy.data.images.load(str(hdri));i.image.pack()
    bg=tree.nodes.get('Background');bg.inputs[1].default_value=.54
    wire(i.outputs[0],bg.inputs[0])
    mix=new('ShaderNodeMixShader');light=new('ShaderNodeLightPath');back=new('ShaderNodeBackground')
    back.inputs[0].default_value=(.017,.025,.033,1)
    wire(light.outputs['Is Camera Ray'],mix.inputs[0]);wire(bg.outputs[0],mix.inputs[1]);wire(back.outputs[0],mix.inputs[2])
    wire(mix.outputs[0],next(n for n in tree.nodes if n.type=='OUTPUT_WORLD').inputs[0])
    def lightbox(name,loc,power,w,h,col,target=(0,0,0)):
        ld=bpy.data.lights.new(name,'AREA');ob=bpy.data.objects.new(name,ld);studio.objects.link(ob)
        ob.location=loc;look(ob,target);ld.energy=power;ld.shape='RECTANGLE';ld.size=w;ld.size_y=h;ld.color=col
    lightbox('A • Silk',(.0,-.48,.53),11.4,1.28,.32,(1.,.91,.80))
    lightbox('B • High edge',(-.28,.24,.35),15,1.3,.12,(.74,.85,1))
    lightbox('C • Bounce',(.20,-.24,-.34),4.8,1.,.16,(1.,.72,.51))
    lightbox('D • Brush',(.69,-.14,.20),5,.18,.52,(1.,.93,.83),(.28,0,0))
    lightbox('E • Ribbon',(-.54,-.24,.07),4.4,.25,.38,(.66,.81,1),(-.20,0,0))
    # Studio sweep behind the object.
    me=bpy.data.meshes.new('Sweep')
    me.from_pydata([(-4,.12,-3),(4,.12,-3),(4,.12,3),(-4,.12,3)],[],[(0,1,2,3)])
    back=bpy.data.objects.new('Slate',me);studio.objects.link(back)
    back.visible_glossy=False;back.visible_shadow=False;back.visible_diffuse=False
    mt=bpy.data.materials.new('Backdrop');mt.use_nodes=True;me.materials.append(mt)
    mt.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.006,.011,.014,1)
    mt.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.035
    mt.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.95
    cam=bpy.data.cameras.new('Portrait');ob=bpy.data.objects.new('Camera',cam);studio.objects.link(ob)
    scene.camera=ob;cam.type='ORTHO';cam.clip_start=.001
    scene.view_settings.view_transform='AgX'
    scene.view_settings.exposure=-.72
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.render.image_settings.file_format='PNG'
    scene.render.engine='CYCLES';scene.cycles.use_denoising=True
    scene.cycles.max_bounces=5
    scene.render.resolution_percentage=100
    scene.unit_settings.system='METRIC'
    scene.render.film_transparent=False
    studio.hide_viewport=True
    # Keep stage visible to the render while hiding camera and lights in the saved solid view.
    for screen in bpy.data.screens:
        for a in screen.areas:
            if a.type=='VIEW_3D':
                sp=a.spaces.active;sp.clip_start=.0001;sp.overlay.show_overlays=False
                sp.region_3d.view_rotation=(Vector((0,-1,.12))).to_track_quat('Z','Y')
                sp.region_3d.view_distance=.695
                sp.region_3d.view_location=(0,0,.0)
                sp.region_3d.view_perspective='ORTHO'
                sp.shading.type='SOLID';sp.shading.color_type='TEXTURE';sp.shading.show_cavity=True
                sp.shading.cavity_type='BOTH';sp.shading.light='STUDIO'
def preview():
    pal=[(.29,.086,.028,.17,0),(.037,.068,.11,.18,.95),(.72,.74,.78,.25,1),(.14,.18,.20,.32,1),(.93,.54,.15,.21,1),(.035,.023,.019,.65,0),(.45,.46,.44,.36,.98),(.01,.01,.01,.75,.5)]
    m=[]
    for i,(r,g,b,rough,metal) in enumerate(pal):
        mat=bpy.data.materials.new(str(i));mat.use_nodes=True
        p=mat.node_tree.nodes.get('Principled BSDF')
        for k,v in [('Base Color',(r,g,b,1)),('Roughness',rough),('Metallic',metal)]:p.inputs[k].default_value=v
        m.append(mat)
    for obj in scene.objects:
        if 'sheet' not in obj:continue
        ids=[q.value for q in obj.data.attributes['FinishID'].data]
        for mat in m:obj.data.materials.append(mat)
        for f,q in zip(obj.data.polygons,ids):f.material_index=q
def camera(view,width):
    cfg={'Hero':((0.,0,.017),(-.24,-1,.235),1.035,.334,.098),
         'Portrait':((.123,0,.042),(-.46,-1,.37),.246,.548,-.08),
         'Side':((0,0,0),(0,-1,.005),1.058,.285,0),
         'Chase':((.109,0,.044),(-.05,-1,.07),.129,.50,0),
         'Stock':((.325,0,-.017),(.38,-1,.36),.436,.48,-.025),
         'Fore':((-.057,0,.05),(.44,-1,.40),.332,.48,.04),
         'Reverse':((0.,0,.003),(.27,1,.42),1.06,.34,.06),
         'Fit':((.02,0,.012),(.42,-1,.44),1.06,.4,0)}
    tar,eye,lens,r,tilt=cfg[view]
    sc=scene.camera;sc.location=Vector(tar)+Vector(eye)*1.25;look(sc,tar)
    sc.rotation_euler.rotate_axis('Z',tilt);sc.data.ortho_scale=lens
    scene.render.resolution_x=width;scene.render.resolution_y=round(width*r)
    scene.render.filepath=str(review/(view+'.png'))
def devices():
    pref=bpy.context.preferences.addons['cycles'].preferences
    for api in ('OPTIX','CUDA'):
        try:
            pref.compute_device_type=api;pref.refresh_devices()
            for dev in pref.devices:dev.use=dev.type==api
            if any(q.use and q.type==api for q in pref.devices):
                scene.cycles.device='GPU';print('Device',api);return
        except Exception as ex:print(ex)
    scene.cycles.device='CPU'
def render(view,width,samples,tag=''):
    camera(view,width);devices()
    scene.cycles.samples=samples
    scene.render.filepath=str(review/(tag+view+'.png'))
    bpy.ops.render.render(write_still=True)
if __name__=='__main__':
    setup();preview()
    for v in args:render(v,1800,8,'Form_')
