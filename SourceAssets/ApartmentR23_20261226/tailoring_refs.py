"""Recover the actual surface envelopes before tailoring. R22 source FBX only."""
import bpy,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
ref=base.parent/old.name/'Rooms'
dims={}
for k in ['BP_BedRefined','BP_FootThrow','Staff_Chair','Staff_DiningTable','AP_MediaConsoleCellFront']:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    f=next(ref.glob('SM_R22_'+k+'_*.fbx'))
    bpy.ops.import_scene.fbx(filepath=str(f))
    obj=next(o for o in bpy.context.scene.objects if o.type=='MESH')
    me=obj.data
    def bounds(v):
        return [[round(fn(p[i] for p in v),3) for i in range(3)] for fn in [min,max]]
    dims[k]={}
    for i,s in enumerate(obj.material_slots):
        verts={j for f in me.polygons if f.material_index==i for j in f.vertices}
        if not verts:continue
        pts=[obj.matrix_world@me.vertices[j].co for j in verts]
        pts=[(p.x*100,-p.y*100,p.z*100) for p in pts]
        dims[k][s.name]=bounds(pts)
        print(k,s.name,bounds(pts))
        if k=='BP_BedRefined' and i>=6:
            for a in [0,1]:
                srt=sorted({(round(v[a],1),round(v[2],1)) for v in pts if abs(v[1-a])<32})
                print('axis',a,srt[::max(1,len(srt)//17)])
write(base/'tailor_references.json',dims)
