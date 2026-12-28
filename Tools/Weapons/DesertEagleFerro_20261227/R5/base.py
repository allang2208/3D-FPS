from pathlib import Path
import os,json,math,sys
import numpy as np
ROOT=Path(os.getenv("FPS_ART_DATA","F:/FPSGAMEData"))
SRC=ROOT/"ArtProduction/SourceAssets/Weapons"
TASK=Path(__file__).parent.parent.name
OUT=SRC/TASK/"Model_R5"
REV=ROOT/"ArtReviews/Weapons"/TASK/"Model_R5"
WORK=OUT/"Work"
TEX=OUT/"Textures"
FIT=SRC/"DesertEagleGunsmith_20261227"/"Model_R1"
REF=SRC/"DesertEagleSovereignPyre_20261227"/"RefExport"/"SK_DE50_Manny.fbx"
def load_stock():
    import bpy,bmesh
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(REF),use_custom_normals=True)
    o=next(o for o in bpy.context.scene.objects if o.type=='MESH')
    arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    print('factory',[(i,ms.name) for i,ms in enumerate(o.material_slots)])
    bm=bmesh.new()
    bm.from_mesh(o.data)
    bm.transform(o.matrix_world)
    for v in bm.verts:v.co*=1000
    for f in bm.faces:
        f.tag=not any(k in o.material_slots[f.material_index].name for k in ['Graphite','DE50_B','DE50_Mag'])
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.tag],context='FACES')
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.004)
    bm.verts.index_update()
    parts=[]
    for v in bm.verts:v.tag=False
    for v in bm.verts:
        if v.tag:continue
        stack=[v]; vs=[];v.tag=True
        while stack:
            w=stack.pop();vs.append(w)
            for e in w.link_edges:
                q=e.other_vert(w)
                if not q.tag:q.tag=True;stack.append(q)
        parts.append(vs)
    parts.sort(key=len,reverse=True)
    return arm,o,bm,parts
if __name__=="__main__":
    arm,o,bm,parts=load_stock()
    for i,vs in enumerate(parts[:45]):
        a=np.array([v.co[:] for v in vs]);print(i,len(a),a.min(0).round(2),a.max(0).round(2))
    for i,vs in enumerate(parts[:4]):
        a=np.array([v.co[:] for v in vs])
        for z in [-100,-93,-74,-53,-26,-20,-10,0,12,16,19,23,29,34]:
            k=a[(abs(a[:,2]-z)<2.5)]
            if len(k):print(i,'z',z,k.min(0).round(2),k.max(0).round(2))
    bm.free()
