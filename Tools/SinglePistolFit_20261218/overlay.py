"""Fit the three interchangeable M1911 overlay zones directly to the N9 game mesh."""
import bpy,bmesh,math,numpy as np
from mathutils.bvhtree import BVHTree
from pathlib import Path
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
parts=np.load(job.parent/'NightjarN9_20261217/body.npz')
bpy.ops.wm.read_factory_settings(use_empty=True)
v=[];f=[];uv=[]
for i,side in [(61,-1),(62,1),(34,0)]:
    vertices=parts[str(i)][:,:3]*[-1.,-1.,1.]
    surface=BVHTree.FromPolygons(vertices.tolist(),np.arange(len(vertices)).reshape(-1,3).tolist(),all_triangles=True)
    start=len(v);nr=14;nt=64
    for j in range(nr+1):
        for k in range(nt if j else 1):
            angle=2*math.pi*k/nt;rad=j/nr
            def arc(t):return math.copysign(math.sqrt(abs(t)),t)*rad
            z=(-4.33 if side else -6.31)+arc(math.sin(angle))*(3.05 if side else 2.02)
            u=arc(math.cos(angle))*(1.32 if side else .79)
            y=1.69-.348*z+u
            origin=(side*3.,y,z) if side else (u,-1.5,z)
            ray=(-side,0,0) if side else (0,1,0)
            p,normal,_,_=surface.ray_cast(origin,ray)
            if p is None:raise ValueError((i,origin))
            if normal.dot(ray)>0:normal=-normal
            v.append(tuple((p+normal*(.009+.024*min(1.,(1.-rad)*6)))*.01))
            uv.append((u*.1,z*.1))
    def at(j,k):return start if j==0 else start+1+(j-1)*nt+k%nt
    for k in range(nt):
        f.append((start,at(1,k),at(1,k+1)))
        for j in range(1,nr):f.append((at(j,k),at(j+1,k),at(j+1,k+1),at(j,k+1)))
    bottom=len(v)
    for k in range(nt):
        id0=at(nr,k);v.append(tuple(np.array(v[id0])+np.array(ray)*.00016));uv.append(uv[id0])
    for k in range(nt):f.append((at(nr,k),bottom+k,bottom+(k+1)%nt,at(nr,k+1)))
    f.append(tuple(reversed(range(bottom,bottom+nt))))
name='SM_M1911_GripSurface'
mesh=bpy.data.meshes.new(name);mesh.from_pydata(v,[],f);mesh.update()
layer=mesh.uv_layers.new(name='Physical10cm')
for l in mesh.loops:layer.data[l.index].uv=uv[l.vertex_index]
bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free()
mesh.materials.append(bpy.data.materials.new('M_pistol_grip_granular'))
ob=bpy.data.objects.new(name,mesh);bpy.context.scene.collection.objects.link(ob)
ob.select_set(True);bpy.context.view_layer.objects.active=ob
bpy.ops.export_scene.fbx(filepath=str(job/'Export'/(name+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',bake_anim=False,path_mode='STRIP')
