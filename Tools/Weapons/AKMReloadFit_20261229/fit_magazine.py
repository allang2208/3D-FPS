"""Shorten the swept AKM40 shell in arc coordinates. The mouth and end cap are rigid."""
import bpy, json, sys, math
import numpy as np
from pathlib import Path
from mathutils import Vector,Quaternion
from mathutils.bvhtree import BVHTree
base=Path(__file__).resolve().parents[3]
work=base/'Work'/Path(__file__).resolve().parent.name
art=Path(sys.argv[sys.argv.index('--')+1])
out=art/'AKM_MW19_20261218/ReloadFit_20261229'
out.mkdir(parents=True,exist_ok=True)
old=base/'SourceAssets'
sys.path.insert(0,str(old/'ExtMagPattern20260919'))
from export_tangents import export
cfg=json.loads((old/'ExtMagPattern20260919/parameters.json').read_text())['AKM']
probe=json.loads((art/'AKM_MW19_20261218/Game_R1/Receipts/ue_akm_a762_probe.json').read_text())
b=probe['meshes']['AKM']['bones']['WPN_SOCKET_Magazine']
l=probe['anims']['AKM_idle']['bones']['WPN_SOCKET_Magazine']
def rot(q): return Quaternion([q[3],*q[:3]]).to_matrix()
M=np.array(rot(l['l_rot'])@rot(b['g_rot']).transposed())
def mount(p):return (p*[100,-100,100]-b['g_pos'])@M.T+np.array(l['l_pos'])*100
bpy.ops.wm.open_mainfile(filepath=str(old/'ExtMagContinuity20260919/AKM_ExtMag_Continuous_Editable.blend'))
ob=bpy.data.objects['SM_ExtMag_AKM40_Continuous']
mesh=ob.data
p=np.array([v.co[:] for v in mesh.vertices])
normals=np.array([n.vector[:] for n in mesh.corner_normals])
idx=np.array([v.vertex_index for v in mesh.loops])
tri=[tuple(f.vertices) for f in mesh.polygons]
cy,cz=cfg['center_yz'];r=cfg['radius_cm']/100
t=np.arctan2(p[:,2]-cz,p[:,1]-cy)
s=(t-t[p[:,2].argmax()])*r
trim=.026
k=np.clip((s-.112)/.097,0.,1.)
a=-trim/r*k*k*(3.-2.*k)
def spin(x,angle):
    y=x.copy()
    y[:,1]=x[:,1]*np.cos(angle)-x[:,2]*np.sin(angle)
    y[:,2]=x[:,2]*np.cos(angle)+x[:,1]*np.sin(angle)
    return y
center=np.array([0.,cy,cz])
q=spin(p-center,a)+center
# Inverse-transpose of the arc reparameterization, including the tangential derivative.
u=np.stack((np.zeros_like(t),-np.sin(t),np.cos(t)),axis=1)[idx]
ds=1.-6.*trim/.097*k*(1.-k)
corrected=spin(normals+u*((normals*u).sum(1)*(1./ds[idx]-1.))[:,None],a[idx])
corrected/=np.maximum(1.e-12,np.linalg.norm(corrected,axis=1)[:,None])
mesh.vertices.foreach_set('co',q.astype('f').ravel())
mesh.update()
mesh.normals_split_custom_set(corrected.tolist())
mesh.update()
bpy.ops.object.select_all(action='DESELECT')
ob.select_set(True)
bpy.context.view_layer.objects.active=ob
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'AKM40_Fit.blend'))
export(mesh,out/(ob.name+'.fbx'))
report=dict(shorter_mm=trim*1000,extension_mm=60.-trim*1000,uv_channels=len(mesh.uv_layers),vertices=len(p),triangles=len(tri),fit={})
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(art/'ResonanceGrip_20261220/Model_R2/FBX_Fitted/AKM/SM_HRX8M_AKM_LOD0.fbx'))
grip=next(o for o in bpy.context.scene.objects if o.type=='MESH')
g=np.array([(grip.matrix_world@v.co)[:] for v in grip.data.vertices])*[100,-100,100]
gf=[tuple(f.vertices) for f in grip.data.polygons]
def bvh(v,f): return BVHTree.FromPolygons(v.tolist(),f)
def near(tree,V):return min(tree.find_nearest(Vector(x))[3] for x in V)
for model,z in [('standard',0.),('red_ridge',-1.90),('black_falcon',.76-g[:,2].max())]:
    G=g+[0,0,z];B=bvh(G,gf);m=mount(q);A=bvh(m,tri)
    report['fit'][model]=dict(shift_cm=z,old_intersection_pairs=len(bvh(mount(p),tri).overlap(B)),new_intersection_pairs=len(A.overlap(B)),vertex_face_gap_mm=round(10*min(near(A,G),near(B,m)),3))
(work/'fit.json').write_text(json.dumps(report,indent=2))
print('AKM40 fit',report)
