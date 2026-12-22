"""Capture tangent frames and project the actual R3 goldwork onto the veil in atlas space."""
import bpy,sys,os,numpy as np,json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
from pathlib import Path
w=Path(os.environ['DN_WORK'])
a=w/'Author';temp=w/'Temp'
stage=sys.argv[-1]
out={};totals={}
def frames(o):
    m=o.data;m.calc_loop_triangles();m.calc_tangents(uvmap='Atlas')
    coords=m.uv_layers['Atlas'].data
    a=np.array([(*coords[l.index].uv,*l.normal,*l.tangent,l.bitangent_sign)for l in m.loops],'f')
    corners=np.array([t.loops[:] for t in m.loop_triangles],'i')
    return a,corners
for ob in bpy.data.collections['02 | Habit - double hems'].objects:
    if ob.hide_render:continue
    mat=ob.data.materials[0].name[4:]
    attr,ids=frames(ob)
    out.setdefault(mat,[]).append(attr[ids].reshape(-1,9))
    totals[ob.name]=len(ids)
for mat,buffers in out.items():np.save(temp/(stage+'_'+mat+'.npy'),np.concatenate(buffers))
if stage=='R3':
    o=bpy.data.objects['Veil'];m=o.data
    attr,ids=frames(o)
    pts=[v.co.copy() for v in m.vertices]
    bvh=BVHTree.FromPolygons(pts,[t.vertices[:] for t in m.loop_triangles],all_triangles=True)
    ornament=next(x for x in bpy.data.collections['03 | Iris, cord, bronze and frayed edges'].objects if x.name.startswith('Orphrey'))
    metal=ornament.data;metal.calc_loop_triangles()
    # Embroidery is above the bells in the central band of the veil. Drop the hardware from projection.
    hit={}
    for v in metal.vertices:
        point=v.co
        if abs(point.x)>.122 or point.z<1.083 or point.z>1.55:continue
        q,n,j,d=bvh.find_nearest(point)
        if j is None or d>.012:continue
        abc=[pts[i] for i in m.loop_triangles[j].vertices]
        stn=attr[ids[j]]
        uv=barycentric_transform(q,*abc,*[Vector((float(u),float(v),0)) for u,v in stn[:,:2]])
        nn=Vector(stn[:,2:5].mean(0)).normalized()
        tx=Vector(stn[:,5:8].mean(0)).normalized()
        ty=nn.cross(tx)*float(stn[0,8])
        hit[v.index]=[uv.x,uv.y,nn.dot(point-q),v.normal.dot(tx),v.normal.dot(ty),v.normal.dot(nn)]
    faces=[]
    for tri in metal.loop_triangles:
        if all(i in hit for i in tri.vertices):
            for i,k in zip(tri.vertices,tri.loops):
                faces.append([*hit[i],*metal.uv_layers['Atlas'].data[k].uv])
    np.save(temp/'iris_relief.npy',np.array(faces,'f'))
    print('Embroidered relief triangles',len(faces)//3)
    for col in bpy.data.collections:
        for ob in col.objects:
            if ob.type=='MESH' and '|' in ob.name:totals[ob.name]=sum(len(f.vertices)-2 for f in ob.data.polygons)
if stage=='R4':
    for col in ['01 | R4 body and fitting armature','03 | Iris, cord, bronze and frayed edges']:
        for ob in bpy.data.collections[col].objects:
            if ob.type=='MESH':totals[ob.name]=sum(len(f.vertices)-2 for f in ob.data.polygons)
    print('Fitted triangles',sum(totals.values()))
(temp/(stage+'_source.json')).write_text(json.dumps(totals,indent=2))
print('Source domains',totals)
