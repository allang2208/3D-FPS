from pathlib import Path
import sys,bpy,numpy as np,json
from mathutils.bvhtree import BVHTree
from mathutils import Vector
rev=Path("F:/FPSGAMEData/ArtReviews/MountainObservatory/ResearchR6_20261219")
root=Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Motion/R6")
def sub(m):
    p=np.asarray([v.co[:] for v in m.data.vertices])
    faces=np.asarray([t.vertices[:] for t in m.data.loop_triangles])
    return p,faces
def current(ob,init):
    raw=np.empty(init.size,dtype=np.float32)
    ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices.foreach_get('co',raw)
    return raw.reshape(-1,3)
def skin(head,rig):
    mod=head.modifiers.new("Copy body pose","ARMATURE")
    mod.object=rig
    missing={g.index for g in head.vertex_groups if rig.data.bones.get(g.name)==None}
    for v in head.data.vertices:
        w=sum(g.weight for g in v.groups if g.group in missing)
        if w:head.vertex_groups["head"].add([v.index],w,'ADD')
def fit(mesh,name):
    female=name.startswith("Female")
    def ease(a,b,x):
        u=min(1,max(0,(x-a)/(b-a)))
        return u*u*(3-2*u)
    for v in mesh.data.vertices:
        x,y,z=v.co
        h=z if female else z-7
        a=ease(118,135,h)*ease(147,141,h)*ease(5,11,abs(x))*ease(23,16,abs(x))
        # Lift the shoulder seam and spread it smoothly above the neck base.
        if a>0:
            v.co.z+=a*1.85
            v.co.y+=a*.15*y
            v.co.x+=a*.035*x
    mesh.data.update()
def check(n):
    bpy.ops.wm.open_mainfile(filepath=str(root/(n+".blend")))
    sc=bpy.context.scene;rig=bpy.data.objects["root"];head=bpy.data.objects["RefCustomHead"];head.hide_set(False);head.hide_viewport=False
    skin(head,rig)
    mesh=next(o for o in sc.objects if o.name.startswith("SK_") and o.type=='MESH')
    if "fit" in sys.argv:fit(mesh,n)
    p,t=sub(mesh);h,b=sub(head)
    neckbase=142 if n.startswith("Female") else 149
    def roi(q,faces,mask):
        idx,tri=np.unique(faces[np.all(mask[faces],axis=1)].ravel(),return_inverse=True)
        return idx,tri.reshape(-1,3)
    mid,mtri=roi(p,t,(p[:,2]>neckbase-24)&(abs(p[:,0])<25))
    hid,htri=roi(h,b,h[:,2]<neckbase+2)
    out=[]
    for f in range(1,300,1):
        sc.frame_set(f)
        v=current(mesh,p);u=current(head,h)
        m=BVHTree.FromPolygons(v[mid].tolist(),mtri.tolist(),all_triangles=True)
        tree=BVHTree.FromPolygons(u[hid].tolist(),htri.tolist(),all_triangles=True)
        dupe=m.overlap(tree)
        if dupe:
            pairs=np.array(dupe)
            ix=mid[mtri[pairs[:,0],0]]
            ix=ix[abs(p[ix,0])>=8.5]
            if not len(ix):continue
            out.append([f,len(dupe),p[ix].mean(0).round(1).tolist(),p[ix].min(0).round(1).tolist(),p[ix].max(0).round(1).tolist()])
    print("NECK",n,len(out),max(out,key=lambda r:r[1]) if out else [],flush=True)
    (rev/("collar_"+n+".json")).write_text(json.dumps(out))
if __name__=='__main__':
 for n in sys.argv[sys.argv.index('--')+1:]:
    if n!='fit':check(n)
