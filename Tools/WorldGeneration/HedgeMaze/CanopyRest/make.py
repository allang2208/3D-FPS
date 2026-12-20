import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from studio import *
from surfaces import *
from grow import plan,generate
reset()
flags=sys.argv[sys.argv.index('--')+1:]
s=studio()
# A seamless studio fade for the long-lens turntable. All object shading remains physical.
ground=bpy.data.materials['Studio | neutral']
for mat,world in [(ground,False),(s.world,True)]:
    t=mat.node_tree
    def node(name):return t.nodes.new('ShaderNode'+name)
    status=node('LightPath')
    if world:
        root=t.nodes.get('World Output')
        active=t.nodes.get('Background')
        base=node('Background')
    else:
        root=t.nodes.get('Material Output')
        active=t.nodes.get('Principled BSDF')
        active.inputs['Emission Strength'].default_value=.7
        base=node('Emission')
    base.inputs[0].default_value=(.63,.647,.65,1)
    mix=node('MixShader')
    a=status.outputs['Is Camera Ray']
    if not world:
        dis=node('VectorMath');dis.operation='LENGTH';t.links.new(node('NewGeometry').outputs[0],dis.inputs[0])
        factor=node('MapRange');factor.inputs[1].default_value=3.;factor.inputs[2].default_value=9.
        t.links.new(dis.outputs['Value'],factor.inputs[0])
        m=node('Math');m.operation='MULTIPLY';t.links.new(factor.outputs[0],m.inputs[0]);t.links.new(a,m.inputs[1]);a=m.outputs[0]
    t.links.new(a,mix.inputs[0]);t.links.new(active.outputs[0],mix.inputs[1]);t.links.new(base.outputs[0],mix.inputs[2]);t.links.new(mix.outputs[0],root.inputs[0])
    for i,nd in enumerate(t.nodes):nd.location=((i%4)*300,-(i//4)*380)
bpy.data.lights['Daylight'].energy=1570
bpy.data.lights['Rim'].energy=1770
bpy.data.lights['Skylight'].energy=700
body=clean_body()
print('BASE',body['removed_position_islands'],len(body.data.polygons),list(body.dimensions),flush=True)
bp=plan(body)
twig=wood_mat();leaf=leaf_mat();proxy=leaf_mat(True)
templates=json.loads((src/'Oak/leaf_templates.json').read_text())['templates']
levels=[]
for lod in range(1 if 'quick' in flags else 4):
    coll=bpy.data.collections.new('Leaves | LOD '+str(lod))
    s.collection.children.link(coll)
    ob=generate(bp,lod,templates,[twig,leaf if lod<2 else proxy],coll)
    levels.append(ob)
    coll.hide_render=coll.hide_viewport=lod>0
    print('Bounds',lod,tuple(ob.dimensions),flush=True)
if 'quick' in flags:
    for name,a,e,w,target,size in [('Front',0,8,7.24,(0,0,2.08),(1190,855)),('Foot',90,3.5,4.93,(0,0,2.07),(775,858)),('Back',180,8,7.24,(0,0,2.08),(1120,816))]:
        frame(s.camera,a,e,w,target,145)
        render(s,work/('Draft3_'+name+'.png'),*size,14)

else:
    # Pack only art that is actually used. No simulation cache or project paths required for playback.
    for old in list(bpy.data.collections):
        if len(old.objects)==0 and len(old.children)==0:bpy.data.collections.remove(old)
    cameras=[]
    for j,(name,a,e,w,target,res) in enumerate([
        ('01_Front',0,7.5,7.10,(0,0,2.11),(2880,2080)),
        ('02_Right_Foot',90,3.2,4.59,(0,0,2.08),(2240,2560)),
        ('03_Back',180,8,7.10,(0,0,2.11),(2880,2080))]):
        cam=s.camera if j==0 else link(bpy.data.objects.new(name,bpy.data.cameras.new(name)))
        cam.name=cam.data.name=name
        cam['pixels']=res
        frame(cam,a,e,w,target,140)
        cam.data.clip_end=500
        cameras.append(cam)
    rig=bpy.data.collections.new('Studio | Cycles and cameras');s.collection.children.link(rig)
    main=bpy.data.collections.new('Stone bed and original oak');s.collection.children.link(main)
    for ob in list(s.objects):
        if ob in levels:continue
        dest=main if ob==body else rig
        for coll in list(ob.users_collection):coll.objects.unlink(ob)
        dest.objects.link(ob)
    bpy.context.view_layer.update()
    for ob in rig.objects:
        if ob.type=='LIGHT' or ob.type=='CAMERA': ob.hide_set(True)
    for col in bpy.data.collections:
        if col!=rig and col!=main and not col.objects and not col.children:bpy.data.collections.remove(col)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=body
    s.camera=cameras[0]
    s.render.resolution_x,s.render.resolution_y=s.camera['pixels']
    s.cycles.samples=48;s.cycles.adaptive_threshold=.027
    s.cycles.transparent_max_bounces=24;s.cycles.use_denoising=True
    s.render.filepath='//Preview/T8_'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            sp=area.spaces.active;sp.overlay.show_overlays=False
            sp.region_3d.view_rotation=s.camera.rotation_euler.to_quaternion()
            sp.region_3d.view_location=(0,0,2.08);sp.region_3d.view_distance=8.05
            sp.shading.type='SOLID';sp.shading.color_type='TEXTURE'
    # Make the donor colours visible in texture solid mode.
    for mat in bpy.data.materials:
        if not mat.node_tree:continue
        images=[n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE' and n.image and n.image.colorspace_settings.name=='sRGB']
        if images:mat.node_tree.nodes.active=images[0]
    report=dict(source=next((src/'Original').glob('*.glb')).name,base_width_m=5.1,cleared_islands=body['removed_position_islands'],
        body_tris=len(body.data.loop_triangles),levels=[dict(mesh=ob.name,triangles=len(ob.data.loop_triangles),slots=len(ob.material_slots),span=list(ob.dimensions)) for ob in levels],
        branch_clusters=len(bp[2]),leaf_origins=sum(len(templates[k[3]]['leaves']) for k in bp[2]),cameras={o.name:list(o['pixels']) for o in cameras})
    (src/'CanopyRest_R1.json').write_text(json.dumps(report,indent=2))
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(src/'CanopyRest_R1.blend'),compress=True,relative_remap=True)
    if 'proof' in flags:
        for cam in cameras:
            s.camera=cam;w,h=cam['pixels'];render(s,work/('Proof_'+cam.name+'.png'),w//2,h//2,14)
