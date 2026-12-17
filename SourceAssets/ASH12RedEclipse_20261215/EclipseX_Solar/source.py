from pathlib import Path
import json,bpy,bmesh,mathutils,numpy as np
from mathutils import Matrix, Vector
S=Path(__file__).resolve().parents[2]
D=Path(__file__).resolve().parent
WORK=S.parent/'Work/ASH12EclipseX_Solar_20261215'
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
if __name__=='__main__':
 o,r,c=src()
 print('matrix',o.matrix_world)
 for i,(slot,idx) in enumerate(edges(o)):
  a=c[idx]
  if len(idx)>55: print(i,slot,len(idx),*(a.min(0).round(1).tolist()),' ->',*(a.max(0).round(1).tolist()))
 for b in r.data.bones:
  if b.name.startswith('WPN_'):print(b.name,((F.inverted()@b.head_local)*1000).to_tuple(1))
 for ad in ['ASH12UniversalAttachments20260919/ASH12_Attachment_Models','ASH12CheekRest20260919/ASH12_CheekRest','ASH12TacticalBrake20260920/ASH12_TacticalBrake','ASH12TacticalDevices20260920/ASH12_laser','ASH12MagFinish20260919/ASH12_ExtMag30_Finish','ASH12OpticSeat20261015/Exports/eoth_holographic']:
  with bpy.data.libraries.load(str(S/(ad+'_Editable.blend'))) as (a,b):
   b.objects=[n for n in a.objects if not n.startswith('_')]
  for o in b.objects:
   if o.type=='MESH':
    a=np.array([o.matrix_world@Vector(v) for v in o.bound_box])
    print('addon',o.name, a.min(0).round(4),a.max(0).round(4))
