"""Full frame check of all eight shaped hands against adjacent hands and the scalp."""
import bpy, numpy as np, math,json
from pathlib import Path
from mathutils.bvhtree import BVHTree
P=Path(__file__).resolve().parents[3]
d=P/'SourceAssets/HandBrain20260910/CombatR3'
bpy.ops.wm.open_mainfile(filepath=str(d/'HandBrain_CombatR3.blend'))
scene=bpy.context.scene
hand=bpy.data.objects['GraspDigits']
body=bpy.data.objects['HandBrain_Body']
ids=[int(hand.vertex_groups[v.groups[0].group].name[1]) for v in hand.data.vertices]
parts=[[] for _ in range(8)]
for poly in hand.data.loop_triangles:parts[ids[poly.vertices[0]]].append(tuple(poly.vertices))
def pointdata(o):
    v=o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices
    a=np.empty(len(v)*3,np.float32)
    v.foreach_get('co',a)
    return a.reshape(-1,3)
scalp=np.array([tri.vertices[:] for tri in body.data.loop_triangles if max(body.data.vertices[i].co.z for i in tri.vertices)>1.28])
report={'samples':172,'intersections':[],'unattached':[],'pairs':0,'attachment_tests':0}
for f in range(172):
    scene.frame_set(f+1)
    points=pointdata(hand)
    trees=[]
    for j,rows in enumerate(parts):
        indices,local=np.unique(np.array(rows).reshape(-1),return_inverse=True)
        trees.append(BVHTree.FromPolygons(points[indices].tolist(),local.reshape(-1,3).tolist(),all_triangles=True))
    for j in range(8):
        for k in range(j):
            report['pairs']+=1
            if trees[j].overlap(trees[k]):report['intersections'].append([f,j,k])
    # The initial and stowed poses intentionally live entirely inside the body.
    if points[:,2].max()>=2.005:
        surface=BVHTree.FromPolygons(pointdata(body).tolist(),scalp.tolist(),all_triangles=True)
        for j in range(8):
            if points[np.array(ids)==j,2].max()<=2.:continue
            report['attachment_tests']+=1
            if not surface.overlap(trees[j]):report['unattached'].append([f,j])
    if f%40==0:print('R3_CONTACT',f,flush=True)
(d/'hand_contact.json').write_text(json.dumps(report,indent=2))
print('R3_FINAL_CONTACT',str(report)[:1000],flush=True)
