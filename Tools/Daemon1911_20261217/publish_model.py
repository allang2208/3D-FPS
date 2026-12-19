"""Prepare the editing master, a self-contained PBR object, and independent skinned props."""
from pathlib import Path
import os,json,math,bpy,numpy as np
from mathutils import Vector,Matrix,Quaternion
tool=Path(__file__).resolve().parent;prj=tool.parents[1];job=prj/'Work'/tool.name
geo=job/'Tight';out=job/'Model_R1_1';fbx=out/'Exchange';fbx.mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(geo/'Wrapped.blend'))
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene;scene.name='D9 • 1911 | MODEL R1.1'
scene.unit_settings.system='METRIC';scene.unit_settings.length_unit='MILLIMETERS'
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
groups=['Crown','Chassis','Walnut','Magazine']
layout=json.loads((geo/'layout.json').read_text())
source=json.loads((job/'host.json').read_text())
items=list(scene.objects)
data=json.loads((job/'origin.json').read_text())
basis=Matrix(data['root'])
def select(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:o.hide_set(False);o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
def node(tree,name,xy,label):
    t=tree.nodes.new('ShaderNode'+name);t.label=label;t.location=xy
    return t
def material(g):
    m=bpy.data.materials.new('M_D9_'+g)
    m.use_nodes=True;tree=m.node_tree;tree.nodes.clear();links=tree.links
    surface=node(tree,'BsdfPrincipled',(390,270),'D9   •   '+g)
    output=node(tree,'OutputMaterial',(710,270),'Surface')
    links.new(surface.outputs[0],output.inputs[0])
    def texture(name,x,y,space):
        t=node(tree,'TexImage',(x,y),name)
        t.image=bpy.data.images.load(str(out/'Maps'/('T_D9_'+g+'_'+name+'.png')),check_existing=True)
        t.image.colorspace_settings.name=space
        t.image.pack()
        t.image.filepath='//Maps/'+Path(t.image.filepath).name
        return t
    base=texture('BaseColor',-530,450,'sRGB');orm=texture('ORM',-530,120,'Non-Color')
    normal=texture('NormalGL',-530,-202,'Non-Color')
    links.new(base.outputs[0],surface.inputs['Base Color'])
    split=node(tree,'SeparateColor',(-154,105),'Ambient occlusion • Roughness • Metallic')
    links.new(orm.outputs[0],split.inputs[0])
    links.new(split.outputs[1],surface.inputs['Roughness']);links.new(split.outputs[2],surface.inputs['Metallic'])
    # Ambient occlusion is not multiplied into the base colour.
    gltf=bpy.data.node_groups.get('glTF Material Output')
    if gltf is None:
        gltf=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree')
        gltf.interface.new_socket(name='Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
    settings=node(tree,'Group',(70,178),'Occlusion');settings.node_tree=gltf
    links.new(split.outputs[0],settings.inputs[0])
    norm=node(tree,'NormalMap',(-115,-258),'Tangent +Y')
    links.new(normal.outputs[0],norm.inputs['Color']);links.new(norm.outputs[0],surface.inputs['Normal'])
    tree.nodes.active=base
    m['UE_normal']='T_D9_'+g+'_NormalDX.png'
    m['mask']='T_D9_'+g+'_WS1.png'
    m['height_scale_mm']=.5
    return m
materials=[material(g) for g in groups]
for o in items:
    o.data.materials.clear()
    o.data.materials.append(materials[o['atlas']])
    o.data.polygons.foreach_set('material_index',np.zeros(len(o.data.polygons),dtype='i'))
    o.data.transform(Matrix.Scale(.001,4))
    o.data.update()
    o['original_label']=o.name
    o.name='D9 / '+o.name
def joined(parts,label):
    objects=[]
    for x in parts:
        y=x.copy();y.data=x.data.copy();scene.collection.objects.link(y);objects.append(y)
    select(objects);bpy.ops.object.join()
    y=bpy.context.object;y.name=label;y.data.name=label
    return y
# Visual columns behind the six paired observation windows. Independent material-sharing copies.
# The seated base does not duplicate the loose display round. The existing top round is row 02.
witness=[-4.12,-15.11,-27.50,-38.49,-50.89,-61.88]
members={o['original_label']:o for o in items}
feed={}
for i,z in enumerate(witness,start=3):
    name='D9_StackA_%02d'%i
    center=Vector((0,20.34-.221*z,z))
    feed[name]=center[:]
    for n in ['Cartridge_Case','Cartridge_Nose']:
        ref=members[n];o=ref.copy();o.data=ref.data.copy()
        ref.users_collection[0].objects.link(o)
        o['original_label']='Stack %02d '%i+n;o['bind']=name
        o.name='D9 / '+o['original_label']
        shape=Matrix.Translation(center*.001)@Matrix.Diagonal(Vector((.82,.937,.816,1)))@Matrix.Translation(Vector((0,-.01689,-.013535)))
        o.data.transform(shape);o.data.update();items.append(o)
lift=Vector((0.,18.25,-83.4))
members['MagazineFollower'].data.transform(Matrix.Translation(lift*.001))
members['MagazineFollower'].data.update()
static=joined(items,'SM_D9_1911')
select([static])
bpy.ops.export_scene.gltf(filepath=str(fbx/'D9_1911_PBR.glb'),export_format='GLB',use_selection=True,export_tangents=True,export_normals=True,export_animations=False,export_materials='EXPORT',export_image_format='AUTO')
bpy.data.objects.remove(static,do_unlink=True)
# Reproduce the project's full rest hierarchy independently of the linked P9 library.
skel=bpy.data.armatures.new('D9 | Manny • weapon sockets')
rig=bpy.data.objects.new('SK_M1911_Manny',skel);scene.collection.objects.link(rig)
select([rig]);bpy.ops.object.mode_set(mode='EDIT')
bones={}
def edit(name,m,length,parent,deform=True):
    b=skel.edit_bones.new(name);b.head=(0,0,0);b.tail=(0,.008,0)
    b.matrix=m;b.length=length;b.use_deform=deform
    if parent:b.parent=bones[parent]
    bones[name]=b
for k,b in source.items():
    edit(k,Matrix(b['matrix']),b['length'],b['parent'],b['deform'])
extra={}
def duplicate(k,ref,parent):
    b=source[ref];edit(k,Matrix(b['matrix']),b['length'],parent)
    extra[k]=dict(reference=ref,parent=parent)
def point(k,local,parent,length=.006):
    b=basis@Matrix.Translation(Vector(local)*.001)
    edit(k,b,length,parent)
    extra[k]=dict(point_mm=local,parent=parent)
point('D9_GripSafety',[0,53.7,2.69],'WPN_root')
duplicate('D9_MagazineB','WPN_SOCKET_Magazine','WPN_root')
duplicate('D9_FollowerB','WPN_Follower','D9_MagazineB')
duplicate('D9_RoundB','WPN_Bullet','D9_MagazineB')
duplicate('D9_DisplayRound','WPN_Bullet','WPN_root')
for name,pt in feed.items():
    point(name,pt,'WPN_SOCKET_Magazine')
    point(name.replace('StackA','StackB'),pt,'D9_MagazineB')
point('D9_MuzzleFX',[0,-156.10,28.98],'WPN_Barrel')
point('D9_IronFront',[0,-140.25,44.37],'WPN_Slide')
point('D9_IronRear',[0,35.11,44.98],'WPN_Slide')
bpy.ops.object.mode_set(mode='OBJECT')
rig.show_in_front=False;rig.data.display_type='STICK'
skel.pose_position='POSE'
for b in rig.pose.bones:b.rotation_mode='QUATERNION'
def separate(parts,mapping,label):
    col=bpy.data.collections.new(label);scene.collection.children.link(col)
    objects=[]
    for x in parts:
        if x['bind'] not in mapping:continue
        copy=x.copy();copy.data=x.data.copy()
        copy.name=label.split(' | ')[0]+' / '+x['original_label']
        copy['bind']=mapping[x['bind']];col.objects.link(copy);objects.append(copy)
    return col,objects
magB={'WPN_SOCKET_Magazine':'D9_MagazineB','WPN_Follower':'D9_FollowerB','WPN_Bullet':'D9_RoundB'}
magB.update({k:k.replace('StackA','StackB') for k in feed})
colB,reserve=separate(items,magB,'B | Reserve • independent')
colC,rounds=separate(items,{'WPN_Bullet':'D9_DisplayRound'},'C | Display round • independent')
for o in items+reserve+rounds:
    o.data.transform(basis);o.data.update()
    o.parent=rig;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_basis=Matrix.Identity(4)
    o.vertex_groups.new(name=o['bind']).add(list(range(len(o.data.vertices))),1,'REPLACE')
    m=o.modifiers.new('Manny / rigid','ARMATURE');m.object=rig
    o.data.name=o.name
bpy.context.view_layer.update()
hierarchy={}
for name,objects in [('SK_D9_1911',items),('SK_D9_MagazineB',reserve),('SK_D9_DisplayRound',rounds)]:
    obj=joined(objects,name)
    select([obj,rig])
    bpy.ops.export_scene.fbx(filepath=str(fbx/(name+'.fbx')),object_types={'ARMATURE','MESH'},axis_forward='-Y',axis_up='Z',
        bake_anim=False,add_leaf_bones=False,mesh_smooth_type='FACE',use_selection=True,use_mesh_modifiers=False,use_tspace=True,path_mode='STRIP')
    channels={}
    for ob in objects:channels.setdefault(ob['bind'],[]).append(ob.name)
    hierarchy[name]=dict(triangles=len(obj.data.polygons),pieces=len(objects),channels=channels,slots=[m.name for m in obj.data.materials])
    bpy.data.objects.remove(obj,do_unlink=True)
# Hidden variants intentionally share the parked rest transform in Blender. Import props separately.
for col in [colB,colC]:
    col.hide_render=True;col.hide_viewport=True
rig.matrix_world=basis.inverted()
rig.hide_set(True)
select([next(o for o in items if o['original_label']=='Slide')])
bpy.ops.object.select_all(action='DESELECT')
scene['identity']='9mm Daemon / FPSGAME M1911 • model R1.1'
scene['notes']='Primary plus optional reserve and display round. Show B/C only when animated or positioned. No gameplay tracks.'
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type!='VIEW_3D':continue
        v=area.spaces.active;v.clip_start=.0002;v.clip_end=25.0
        v.shading.type='SOLID';v.shading.color_type='TEXTURE';v.shading.light='STUDIO'
        v.shading.show_cavity=True;v.shading.cavity_type='WORLD';v.overlay.show_overlays=False
        view=v.region_3d
        view.view_location=(0,-.04,-.025);view.view_distance=.346
        view.view_rotation=Vector((1.,.43,.245)).to_track_quat('Z','Y')
        view.view_perspective='PERSP'
scene.render.fps=60
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'D9_1911_Master_R1_1.blend'),compress=True,relative_remap=False)
(out/'Rig.json').write_text(json.dumps(dict(host_bones=len(source),added=extra,exports=hierarchy,atlases=layout['groups'],display=dict(loaded_rows='02 to 08, copy A or B',empty_follower_delta_in_root_mm=list(-lift),prop='D9_DisplayRound',reused_uv='Stack A/B use shared cartridge UVs')),indent=2,ensure_ascii=False),encoding='utf8')
print('EXPORTED',[(n,v['triangles'],v['pieces']) for n,v in hierarchy.items()],flush=True)
