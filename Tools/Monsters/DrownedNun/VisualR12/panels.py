"""Compare author, exported surface and Chaos proxies in their bind spaces. Read only."""
from pathlib import Path
import os,json,bpy,numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
p=Path(os.environ['DN_WORK'])
f11=Path(os.environ['DN_GAME'])
names=['Gown','Surcoat','SleeveL','SleeveR','Cape','Veil']
def points(o):
    P=np.array([v.co[:] for v in o.data.vertices],float)
    return P
def detail(a):
    return dict(lo=np.round(a.min(0),4).tolist(),hi=np.round(a.max(0),4).tolist(),n=len(a))
auth={k:points(bpy.data.objects[k]) for k in names}
report={}
for k in names:
    o=bpy.data.objects[k]
    report[k]=dict(source=detail(auth[k]),source_tris=sum(len(p.vertices)-2 for p in o.data.polygons))
def read(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(f11/'Meshes'/(name+'.fbx')),use_anim=False)
    o=next(o for o in bpy.context.scene.objects if o.type=='MESH')
    x=points(o)*.01;mat=[m.name for m in o.data.materials]
    parts={}
    for i,m in enumerate(mat):
        polys=np.array([p.vertices[:] for p in o.data.polygons if p.material_index==i],int)
        key=m.split('_')[-1]
        indices,remap=np.unique(polys,return_inverse=True)
        if key in names:parts[key]=(x[indices],remap.reshape(polys.shape))
    return parts
surface=read('SK_DrownedNun')
fitted='--fitted' in __import__('sys').argv
if fitted:f11=Path(os.environ['DN_ART'])
cage=read('SK_DN_FittedCages' if fitted else 'SK_DN_Cages')
for key in names:
    v,t=surface[key];q,f=cage[key]
    tree=BVHTree.FromPolygons(q.tolist(),f.tolist(),all_triangles=True)
    distance=np.array([tree.find_nearest(Vector(x))[3] for x in v])
    orig=auth[key]
    from mathutils.kdtree import KDTree
    kd=KDTree(len(v))
    for j,x in enumerate(v):kd.insert(Vector(x),j)
    kd.balance()
    gap=np.array([kd.find(Vector(x))[2] for x in orig])
    tri=v[t]
    n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);area=np.linalg.norm(n,axis=1)
    area_front=float(area[n[:,1]<0].sum()/area.sum())
    report[key].update(render=detail(v),display_tris=len(t),cage=detail(q),cage_tris=len(f),bind_error_mm=float(1000.*gap.max()),cage_gap_mm=(np.percentile(distance,[50,95,100])*1000).round(4).tolist(),front_face_area_fraction=area_front)
    print('DN_PANEL',key,report[key]['source_tris'],len(t),'max diff mm',round(1000.*gap.max(),4),'sim distance mm',report[key]['cage_gap_mm'],'front area',round(area_front,2))
(p/('fitted.json' if fitted else 'panels.json')).write_text(json.dumps(report,indent=2),encoding='utf8')
