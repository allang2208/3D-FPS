from pathlib import Path
import json,bpy,bmesh,mathutils,numpy as np
from mathutils import Matrix, Vector
S=Path(__file__).resolve().parents[2]
D=Path(__file__).resolve().parent
WORK=S.parent/'Work/ASH12RoseLine_20261215_R3'
F=Matrix(json.loads((S/'ASH12UniversalAttachments20260919/authoring_inputs.json').read_text())['rail_frame'])
def src():
 with bpy.data.libraries.load(str(S/'ASH12Surface20260919/ASH12_Surface_Editable.blend'),link=False) as (a,b):
  b.objects=['ASH12_Export']
 o=b.objects[0]
 arm=o.parent
 co=np.array([F.inverted()@o.matrix_world@v.co for v in o.data.vertices])*1000
 return o,arm,co
def edges(o):
 bm=bmesh.new()
 bm.from_mesh(o.data);bm.verts.ensure_lookup_table()
 for v in bm.verts:v.tag=False
 groups=[]
 for v in bm.verts:
  if v.tag:continue
  q=[v];v.tag=True;ids=[]
  while q:
   w=q.pop()
   ids.append(w.index)
   for e in w.link_edges:
    j=e.other_vert(w)
    if not j.tag:
     j.tag=True;q.append(j)
  groups.append((int(v.link_faces[0].material_index) if v.link_faces else -1,ids))
 bm.free()
 return sorted(groups,key=lambda a:(a[0],-len(a[1])))
