import bpy,sys,math,json
from pathlib import Path
import numpy as np
from mathutils import Matrix,Vector
tool=Path(__file__).resolve().parent
root=tool.parents[1]
name=tool.name
src=root/'SourceAssets'/name
wk=root/'Work'/name
art=Path("F:/FPSGAMEData/ArtProduction")/name/'V3'
review=Path("F:/FPSGAMEData/ArtReviews")/name/'V3'
base=root/'SourceAssets/PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend'
bpy.ops.wm.open_mainfile(filepath=str(base))
R=bpy.data.objects["SK_M4_Infima"]
R.data.pose_position="REST"
bpy.context.view_layer.update()
T=R.matrix_world@R.data.bones["WPN_root"].matrix_local
print("ROOT",T)
print("Collections",[(c.name,len(c.objects)) for c in bpy.data.collections])
print("BONES",[(b.name,tuple(round(x,5) for x in (T.inverted()@R.matrix_world@b.matrix_local).translation)) for b in R.data.bones if b.name.startswith("WPN_")])
results={}
for ob in sorted(bpy.context.scene.objects,key=lambda x: x.name):
 if ob.type!="MESH":continue
 if not (ob.name.startswith('QBZ') or ob.name.startswith('SM_QBZ') or 'Manny' in ob.name):continue
 mat=T.inverted()@ob.matrix_world if not ob.name.startswith("SM_QBZ") else ob.matrix_world
 p=np.empty(len(ob.data.vertices)*3,dtype=np.float32)
 ob.data.vertices.foreach_get("co",p)
 xyz=p.reshape(-1,3)@np.array(mat)[:3,:3].T+np.array(mat)[:3,3]
 results[ob.name]=dict(lo=xyz.min(0).round(6).tolist(),hi=xyz.max(0).round(6).tolist(),groups=[g.name for g in ob.vertex_groups if g.name.startswith('WPN')],tris=len(ob.data.loop_triangles),mat=[m.name for m in ob.data.materials if m])
 print(ob.name,*np.round(np.r_[xyz.min(0),xyz.max(0)]*1000,1),len(ob.data.vertices))
 if ob.name in ['QBZ_Magazine','QBZ_PistolGrip','QBZ_Stock','QBZ_Body','QBZ_Part19','QBZ_Handguard']:
    np.save(wk/(ob.name+'.npy'),xyz)
(wk/'fit.json').write_text(json.dumps(results,indent=1))
