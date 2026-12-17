"""Source surfaces in the project's common Blender art frame. No physical exports."""
import bpy, bmesh, math, sys, json
from pathlib import Path
import numpy as np
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[2]
tool=Path(__file__).parent
work=root/'Work/ASH12SignatureParts_20261217'
pkg=work/'Art'
pkg.mkdir(parents=True,exist_ok=True)
S=root/'SourceAssets'
ex=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12EclipseX_20261215/Signal/EclipseSignal.blend')
rl=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12RoseLine_20261215/Slim_20261217/ASH12_RoseLine_Slim.blend')
stock=S/'ASH12CheekRest20260919/ASH12_CheekRest_Editable.blend'
factory=S/'ASH12Surface20260919/ASH12_Surface_Editable.blend'
F=Matrix(json.loads((S/'ASH12UniversalAttachments20260919/authoring_inputs.json').read_text())['rail_frame'])
def coords(me):
 p=np.empty(len(me.vertices)*3,dtype=np.float32)
 me.vertices.foreach_get('co',p);return p.reshape(-1,3).astype('f8')
def bbox(v):
 return (v.min(0)*1000).round(2).tolist(),(v.max(0)*1000).round(2).tolist()
def chunks(me):
 bm=bmesh.new();bm.from_mesh(me);bm.verts.ensure_lookup_table()
 out=[]
 for x in bm.verts:
  if x.tag:continue
  q=[x];x.tag=True;ids=[]
  while q:
   v=q.pop();ids.append(v.index)
   for e in v.link_edges:
    w=e.other_vert(v)
    if not w.tag:w.tag=True;q.append(w)
  out.append(ids)
 bm.free()
 return sorted(out,key=len,reverse=True)
if __name__=='__main__':
 for key,src in [('EX',ex),('RL',rl),('FactoryPad',stock),('Base',factory)]:
  bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False)
  data={}
  for o in sorted(bpy.context.scene.objects,key=lambda x:x.name):
   if o.type!='MESH' or not (o.get('atlas') or key=='FactoryPad' or o.name=='ASH12_Export'):continue
   v=coords(o.data)
   print(key,o.name,len(v),*bbox(v),o.get('atlas'),o.get('socket'),o.matrix_world.is_identity,[x.name for x in o.data.materials],flush=True)
   if (key=='RL' and o.name.startswith(('09','11'))) or (key=='EX' and o.name.startswith('06')) or key=='FactoryPad':
    groups=chunks(o.data)
    data[o.name]=[dict(i=i,n=len(gr),min=bbox(v[gr])[0],max=bbox(v[gr])[1]) for i,gr in enumerate(groups)]
  (work/(key+'.json')).write_text(json.dumps(data,indent=1))
