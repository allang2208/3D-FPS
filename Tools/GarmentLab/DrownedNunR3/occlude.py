"""Bake local seam/fold occlusion for UV0. No camera, previews or scene lighting."""
from pathlib import Path
import os,sys,bpy,math
from mathutils.bvhtree import BVHTree
from mathutils import Vector
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
from layout import A,groups
garments=bpy.data.collections.get('02 | Habit - double hems')
trims=bpy.data.collections.get('03 | Iris, cord, bronze and frayed edges')
p=[];tri=[]
for obj in [*garments.objects,*trims.objects]:
    obj.data.calc_loop_triangles();off=len(p)
    p.extend([x.co.copy() for x in obj.data.vertices])
    tri.extend([tuple(i+off for i in t.vertices) for t in obj.data.loop_triangles])
tree=BVHTree.FromPolygons(p,tri,all_triangles=True)
buckets={name:[] for name in groups}
directions=[]
for i in range(24):
    a=i*2.39996322973; r=math.sqrt((i+.5)/24)
    directions.append((math.cos(a)*r,math.sin(a)*r,math.sqrt(1-r*r)))
for obj in garments.objects:
    m=obj.data;values=[]
    # Short rays: do not print limb shadows permanently onto dangling fabric.
    for v in m.vertices:
        n=v.normal.normalized();t=n.orthogonal().normalized();b=n.cross(t)
        base=v.co+n*.00085
        value=0.
        for x,y,z in directions:
            hit,_,_,d=tree.ray_cast(base,x*t+y*b+z*n,.036)
            if hit is not None:value+=(1.-d/.036)**1.5
        values.append(1.-.51*value/len(directions))
    loops=np.array([t.loops for t in m.loop_triangles],int).reshape(-1)
    vert=np.array([t.vertex_index for t in m.loops],int)
    coords=np.array([x.uv[:] for x in m.uv_layers['Atlas'].data])
    buckets[m.materials[0].name[4:]].append(np.c_[coords,np.array(values)[vert]][loops].astype('f'))
np.savez_compressed(A/'ContactFields.npz',**{k:np.vstack(v) for k,v in buckets.items()})
print('Baked panel contact fields')
