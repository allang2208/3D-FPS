"""Keep the extension seat on the replacement 1911, including the native independent shoe."""
import bpy,numpy as np
from pathlib import Path
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
bpy.ops.wm.read_factory_settings(use_empty=True)
m=np.load(job/'M1911/Mesh.npz');r=np.load(job/'M1911/rig.npz')
idx=r['names'].tolist().index
mask=np.isin(m['weight'].argmax(1)[m['faces'][:,0]],[idx('WPN_SOCKET_Magazine'),idx('WPN_Follower')])
ids,tri=np.unique(m['faces'][mask],return_inverse=True);pts=m['co'][ids].copy()
amount=np.clip((-pts[:,2]-6.75)/2.2,0.,1.);amount=amount*amount*(3.-2.*amount)
pts+=amount[:,None]*[0,.67,-2.79]
geo=bpy.data.meshes.new('R3_Ext');geo.from_pydata((pts*.01).tolist(),[],tri.reshape(-1,3).tolist());geo.update()
geo.uv_layers.new(name='UVMap').data.foreach_set('uv',np.ascontiguousarray(m['uv'].reshape(-1,3,2)[mask],'f').ravel())
geo.materials.append(bpy.data.materials.new('M_N9_Magazine'))
geo.polygons.foreach_set('use_smooth',np.ones(len(geo.polygons),bool));geo.set_sharp_from_angle(angle=.74)
o=bpy.data.objects.new('SM_M1911_Ext',geo);bpy.context.collection.objects.link(o)
o.select_set(True);bpy.context.view_layer.objects.active=o
bpy.ops.export_scene.fbx(filepath=str(job/'Export/M1911/SM_M1911_Ext.fbx'),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',bake_anim=False,path_mode='STRIP')
