import bpy,os,sys,math,random,json,time,shutil
from pathlib import Path
from math import sin,cos,tau,pi,sqrt,radians,atan2
import mathutils, bmesh
from mathutils import Vector as V,Matrix as M
from mathutils.geometry import tessellate_polygon
import numpy as np
here=Path(__file__).resolve().parent
project=here.parents[3]
lib=Path(os.environ.get("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
src=lib/'PlanA37'
batch=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA37')
rev=Path('F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA37')
for folder in (src,batch,rev):folder.mkdir(parents=True,exist_ok=True)

exec((here/"section.py").read_text(encoding='utf8'))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system="METRIC"
model="SM_HM_A37_SundialArchHeader"
folder=src/'Meshes'
folder.mkdir(parents=True,exist_ok=True)
materials=[bpy.data.materials.new(n) for n in ('M_HM_V7_HedgeWoodyCore','M_HM_V7_BoxwoodMantle','M_HM_V7_DeadShrubTwigs')]
def donor(name):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.fbx(filepath=str(lib/'MeshesV7'/(name+'.fbx')),use_image_search=False)
    obj=max(bpy.context.selected_objects,key=lambda x:len(x.data.vertices))
    me=obj.data;me.transform(obj.matrix_world);me.calc_loop_triangles()
    def arr(seq,key,n,dtype):
        a=np.empty(len(seq)*n,dtype=dtype);seq.foreach_get(key,a);return a.reshape(-1,n)
    p=arr(me.vertices,'co',3,'f')
    ids=arr(me.loop_triangles,'vertices',3,'i')
    corners=arr(me.loop_triangles,'loops',3,'i')
    uv=arr(me.uv_layers.active.data,'uv',2,'f')[corners]
    col=me.color_attributes.active_color
    vc=arr(col.data,'color',4,'f')[corners if col.domain=='CORNER' else ids] if col else np.broadcast_to(np.float32([.86,.44,1.,1.]),(len(ids),3,4))
    m=np.array([2 if 'Twig' in mat.name else 1 for mat in me.materials],dtype='i')
    mat=m[arr(me.loop_triangles,'material_index',1,'i').ravel()]
    bpy.data.objects.remove(obj,do_unlink=True)
    return p,ids,uv,vc,mat

# Front/back across the full V13 cheek to cheek opening; the 134 cm
# core sits inside two 13 cm foliage mantles. At the top it meets V7 caps.
vs,fs,axes=hull(.13,1.47,9.48,2.75,step=.095)
v=np.array(vs,dtype='f')
idx=np.array([q for f in fs for q in ((f[0],f[1],f[2]),(f[0],f[2],f[3]))],dtype='i')
uv=np.array([[v[j,list([(1,2),(0,2),(1,0)][k])]/3.2 for j in t] for k,t in zip(np.repeat(axes,2),idx)],dtype='f')
P=[v];I=[idx];UV=[uv];VC=[np.broadcast_to(np.float32([.70,.38,.67,1.]),(len(idx),3,4))]
MAT=[np.zeros(len(idx),dtype='i')]
# Use the original UVs and baked depth AO for each individual spray.
for n in ('A','B','soffit'):
    p,tri,uv,vc,m=donor("SM_HM_V7_HedgeSoffit_320" if n=='soffit' else "SM_HM_V7_HedgePanel_320x320_"+n)
    for side in [-1,1]:
        q=p.copy()
        if n=='soffit':
            q[:,0]+=.80
            q[:,1]=side*1.25+q[:,1]*.79
            # Wrap the existing underside scatter around the vine rather than flattening the arch.
            q[:,2]+=arch(q[:,1])-.038
        else:
            sign=side*(1 if n=='A' else -1)
            q[:,0]=q[:,0] if side==1 else 1.6-q[:,0]
            q[:,1]=sign*1.25+side*q[:,1]*.79
            q[:,2]+=3.20
            below=q[:,2]-arch(q[:,1])
            q[:,0]+=side*.077*np.clip(1.-below/.22,0.,1.)
        keep=(np.abs(q[:,1])<=2.59)&(q[:,2]>=arch(q[:,1])-.058)&(q[:,2]<6.504)
        keep&=(np.abs(q[:,1])>1.62)|(q[:,2]>=4.71)
        ok=keep[tri].all(1)
        vals,inv=np.unique(tri[ok],return_inverse=True)
        I.append(inv.reshape(-1,3).astype('i')+sum(len(q0) for q0 in P))
        P.append(q[vals]);UV.append(uv[ok]);VC.append(vc[ok]);MAT.append(m[ok])
pts=np.concatenate(P);indices=np.concatenate(I)
mesh=bpy.data.meshes.new(model);obj=bpy.data.objects.new(model,mesh);bpy.context.scene.collection.objects.link(obj)
mesh.vertices.add(len(pts));mesh.vertices.foreach_set("co",pts.ravel())
mesh.loops.add(indices.size);mesh.loops.foreach_set('vertex_index',indices.ravel())
mesh.polygons.add(len(indices));mesh.polygons.foreach_set('loop_start',np.arange(0,indices.size,3,dtype=np.int32))
for mat in materials:mesh.materials.append(mat)
mesh.polygons.foreach_set('material_index',np.concatenate(MAT).astype(np.int32))
mesh.update(calc_edges=True)
mesh.uv_layers.new(name='UVMap').data.foreach_set('uv',np.concatenate(UV).ravel())
mesh.color_attributes.new('Col','BYTE_COLOR','CORNER').data.foreach_set('color',np.concatenate(VC).ravel())
mesh.update()
bpy.context.view_layer.objects.active=obj;obj.select_set(True)
bpy.ops.export_scene.fbx(filepath=str(folder/(model+'.fbx')),use_selection=True,apply_unit_scale=True,
    apply_scale_options="FBX_SCALE_ALL",axis_forward="-Z",axis_up="Y",mesh_smooth_type='FACE',
    use_mesh_modifiers=True,add_leaf_bones=False,bake_anim=False,path_mode='STRIP')
# Step the collision along the same profile and keep it behind the raised gate's plane.
boxes=[]
for y0,y1 in [(0.,.58),(.58,1.14),(1.14,1.6),(1.6,1.83),(1.83,2.11),(2.11,2.4),(2.4,2.75)]:
    for s in (-1,1):
        boxes.append([13.,100.*min(y0*s,y1*s),100.*float(arch((y0+y1)*.5)),147.,100.*max(y0*s,y1*s),948.])
meta=dict(name=model,boxes=boxes,arch_m=curve,counts=[len(p) for p in I],size=[float(x) for x in np.ptp(pts,0)],channels=[m.name for m in materials])
(batch/'header.json').write_text(json.dumps(meta,indent=2))
print('HM37 exported',model,meta['counts'],meta['size'])
bpy.ops.wm.save_as_mainfile(filepath=str(src/'HM37_Header.blend'),compress=True)
