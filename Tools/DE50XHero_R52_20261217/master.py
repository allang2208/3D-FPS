from pathlib import Path
import bpy,numpy as np,os,struct,sys
from mathutils import Matrix,Vector
here=Path(__file__).absolute().parent
out=here.parents[1]/'Work'/here.name
dest=out/'Rig';ctx=bpy.context
artroot=Path(os.getenv('FPS_DE50X_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216'))
bpy.ops.wm.open_mainfile(filepath=str(artroot/'MotionLibrary_R5/DE50X_R5_Library.blend'))
ctx.preferences.filepaths.save_version=0
sc=ctx.scene;sc.name='DE-50X    R5.2   /   First Person'
cam=sc.camera;cam.animation_data_clear();cam.parent=None;cam.matrix_parent_inverse=Matrix.Identity(4)
cam.data.lens=28.75;cam.data.clip_start=12.;cam.data.dof.use_dof=False
rig=bpy.data.objects['AW5_Rig'];body=[]
for n in ('Display','Crown','Accent','Old','New','V9'):
    ob=bpy.data.objects['SK_AW5_'+n]
    if n in ('Old','New'):
        bpy.data.objects.remove(ob,do_unlink=True)
        continue
    ob.parent=None;ob.animation_data_clear();ob.modifiers.clear()
    ob.matrix_parent_inverse=Matrix.Identity(4);ob.matrix_world=Matrix.Identity(4)
    if n=='V9':
        ob.shape_key_clear()
        hands=ob
    else:body.append(ob)
bpy.data.objects.remove(rig,do_unlink=True)
for action in list(bpy.data.actions):bpy.data.actions.remove(action)
for txt in list(bpy.data.texts):bpy.data.texts.remove(txt)
for key in list(sc.keys()):
    if key!='_RNA_UI':del sc[key]
bpy.data.orphans_purge(do_recursive=True)
data=np.load(out/'Shell.npz')
shell=bpy.data.meshes.new('AX05   /   sealed prop')
shell.from_pydata(data['co'].tolist(),[],data['indices'].tolist());shell.update()
uv=shell.uv_layers.new(name='UV_AW52')
uv.data.foreach_set('uv',np.ascontiguousarray(data['uv'],'f').ravel())
for f in shell.polygons:f.use_smooth=True
shell.normals_split_custom_set(data['norm'].tolist())
mat=bpy.data.materials.new('AW52    /    Graphite   4K')
mat.use_nodes=True;nt=mat.node_tree;bs=nt.nodes.get('Principled BSDF')
def node(typ,x,y):
    a=nt.nodes.new(typ);a.location=(x,y);return a
def tex(tag,y):
    a=node('ShaderNodeTexImage',-790,y);a.label=tag
    a.image=bpy.data.images.load(str(dest/'Maps'/('T_AW52_'+tag+'.png')))
    if tag!='BaseColor':a.image.colorspace_settings.name='Non-Color'
    a.image.pack();return a
rgb,nm,orm,h=tex('BaseColor',450),tex('NormalGL',-220),tex('ORM',120),tex('Height',-545)
split=node('ShaderNodeSeparateColor',-493,180);normal=node('ShaderNodeNormalMap',-465,-145);normal.inputs['Strength'].default_value=.78
mix=node('ShaderNodeMixRGB',-250,410);mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.84
bump=node('ShaderNodeBump',-210,-164);bump.inputs['Strength'].default_value=.16;bump.inputs['Distance'].default_value=.018
bs.location=(90,165);nt.nodes.get('Material Output').location=(484,148)
for a,b in [(rgb.outputs[0],mix.inputs[1]),(orm.outputs[0],split.inputs[0]),(split.outputs[0],mix.inputs[2]),(mix.outputs[0],bs.inputs['Base Color']),(split.outputs[1],bs.inputs['Roughness']),(split.outputs[2],bs.inputs['Metallic']),(nm.outputs[0],normal.inputs['Color']),(normal.outputs[0],bump.inputs['Normal']),(h.outputs[0],bump.inputs['Height']),(bump.outputs[0],bs.inputs['Normal'])]:nt.links.new(a,b)
shell.materials.append(mat)
for name in ('Exit','Carry'):
    ob=bpy.data.objects.new('AW52   /   '+name,shell);sc.collection.objects.link(ob);body.append(ob)
# Separate editable mesh library. The prop has an opaque exterior and no internal mechanics.
bpy.data.libraries.write(str(dest/'AW52_Prop.blend'),{body[-1]},fake_user=True,compress=True)
idle=np.load(out/'idle.npz');act=np.load(out/'finished.npz')
x=idle['p'];y=idle['m']
def oversample(m):
    res=[]
    for a,b in zip(m,m[1:]):
        for u in (0.,1./3,2./3):
            r=np.eye(4)
            if np.linalg.norm(a[:3,0])<.02:
                r=a.copy()
            else:
                r[:3,3]=a[:3,3]*(1-u)+b[:3,3]*u
                r[:3,:3]=np.asarray(Matrix(a).to_quaternion().slerp(Matrix(b).to_quaternion(),u).to_matrix())
            res.append(r)
    return np.array(res,dtype='f')
im=np.stack([oversample(y[:,j]) for j in range(6)],axis=1)
# Idle moves as a whole, preserving the contacts of the V9 pose on each subsample.
im[:,3]=im[:,0]@np.linalg.inv(im[0,0])@im[0,3]
def xform(m,v):return v@m[:,:3,:3].transpose(0,2,1)+m[:,None,:3,3]
ix=xform(im[:,0]@np.linalg.inv(im[0,0]),x[0])
tail=im[1:181].copy();tail[:,[3,4]]=tail[:,[4,3]]
poses=np.vstack([im,act['m'],tail])
surface=np.vstack([ix,act['p'],ix[1:181]]).astype('f')
N=len(poses);sc.frame_start=1;sc.frame_end=N
sc.render.fps=180;sc.render.fps_base=1;sc.render.resolution_x=1920;sc.render.resolution_y=1080;sc.render.resolution_percentage=100
sc.render.use_motion_blur=False
sc.timeline_markers.clear()
for frame,name in [(1,'01   /   待机'),(541,'02   /   标准换弹'),(757,'交接'),(920,'03   /   回稳')]:
    sc.timeline_markers.new(name,frame=frame)
def action(o,name,matrices):
    o.rotation_mode='QUATERNION'
    quats=[]
    for M in matrices:
        q=Matrix(M).to_quaternion()
        if quats:q.make_compatible(quats[-1])
        quats.append(q)
    s=np.linalg.norm(matrices[:,:3,:3],axis=1)
    anim=o.animation_data_create();a=bpy.data.actions.new('R52  /  '+name)
    anim.action=a;slot=a.slots.new(id_type='OBJECT',name=o.name);anim.action_slot=slot
    bag=a.layers.new('Take').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
    for path,arr in [('location',matrices[:,:3,3]),('rotation_quaternion',np.array(quats)),('scale',s)]:
        for j,y in enumerate(arr.T):
            fc=bag.fcurves.new(path,index=j);pts=fc.keyframe_points;pts.add(len(y))
            pts.foreach_set('co',np.column_stack([np.arange(1,1+len(y)),y]).astype('f').ravel())
            for pt in pts:pt.interpolation='CONSTANT' if path=='scale' else 'LINEAR'
            fc.update()
for j,o in enumerate(body+[cam]):action(o,o.name,poses[:,j])
cache=dest/'V9_R52.pc2'
with cache.open('wb') as fd:
    fd.write(struct.pack('<12siiffi',b'POINTCACHE2\x00',1,len(x[0]),1.,1.,N))
    surface.tofile(fd)
modifier=hands.modifiers.new('V9  /  R5.2 contact','MESH_CACHE')
modifier.cache_format='PC2';modifier.forward_axis='POS_Y';modifier.up_axis='POS_Z'
modifier.deform_mode='OVERWRITE';modifier.time_mode='FRAME';modifier.play_mode='SCENE';modifier.frame_start=1;modifier.frame_scale=1.;modifier.filepath=str(cache)
hands.name='V9  /  R5.2'
sc['Scope']='One original idle and one original reload. Timeline 180 fps. Play at 60 fps for 1/3 speed.'
sc['Source']='Both visible cast instances reference one shared closed cosmetic mesh. Keep the V9 cache beside this file.'
sc.frame_set(541)
for a in ctx.screen.areas:
    if a.type=='VIEW_3D':
        a.spaces.active.overlay.show_overlays=False;a.spaces.active.region_3d.view_perspective='CAMERA';a.spaces.active.show_gizmo=False
        a.spaces.active.shading.type='SOLID';a.spaces.active.shading.color_type='TEXTURE'
master=dest/'DE50X_R52.blend'
modifier.filepath='//V9_R52.pc2'
bpy.ops.wm.save_as_mainfile(filepath=str(master),relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(master))
sc=bpy.context.scene;dg=ctx.evaluated_depsgraph_get()
check=np.empty_like(surface[0]);errors=[]
for i in [1,58,302,540,541,547,571,629,679,695,731,749,751,755,757,760,810,854,917,920,N]:
    sc.frame_set(i);h=bpy.data.objects['V9  /  R5.2'].evaluated_get(dg)
    h.data.vertices.foreach_get('co',check.ravel())
    e=abs(surface[i-1]-check).max()
    errors.append([i,float(e),float(abs(np.array(sc.camera.matrix_world)-poses[i-1,5]).max()),float(abs(np.array(bpy.data.objects['AW52   /   Carry'].matrix_world)-poses[i-1,4]).max())])
print('OUTPUT',N,'samples',len(errors),'max errors',np.max(errors,axis=0),'cache exists',cache.exists(),flush=True)
if max(np.max(errors,axis=0)[1:])>.002:print(errors);raise ValueError('readback')
