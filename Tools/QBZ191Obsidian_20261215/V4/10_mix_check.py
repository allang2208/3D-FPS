import bpy,sys,math,json
from pathlib import Path
import numpy as np
from mathutils import Matrix,Vector
tool=Path(__file__).resolve().parents[1]
root=tool.parents[1]
name=tool.name
src=root/'SourceAssets'/name
wk=root/'Work'/name/'V4'
art=Path("F:/FPSGAMEData/ArtProduction")/name/'V4'
review=Path("F:/FPSGAMEData/ArtReviews")/name/'V4'
base=root/'SourceAssets/PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend'

from mathutils.bvhtree import BVHTree
import functools
bpy.ops.wm.open_mainfile(filepath=str(wk/'MixCheck.blend' if 'mixcheck' in sys.argv else art/'Blend/QBZ191_Obsidian_V4.blend'))
sc=bpy.context.scene
for c in bpy.data.collections:
 if c.name.startswith('REF'):c.hide_viewport=False
bpy.context.view_layer.update()
obs=[o for o in sc.objects if o.get('SOURCE_SLOT')]
bykey={o.get('QBZ191_variant'):o for o in sc.objects if o.get('QBZ191_variant')}
@functools.lru_cache(None)
def xyz(ob):
 v=np.empty((len(ob.data.vertices),3),'f')
 ob.data.vertices.foreach_get('co',v.reshape(-1))
 m=np.asarray(ob.matrix_world)
 return v@m[:3,:3].T+m[:3,3]
@functools.lru_cache(None)
def surf(ob):
 f=np.empty((len(ob.data.loop_triangles),3),'i')
 ob.data.loop_triangles.foreach_get('vertices',f.reshape(-1))
 return BVHTree.FromPolygons(xyz(ob).tolist(),f.tolist(),all_triangles=True)
def contact(aa,bb):
 return bool(surf(aa).overlap(surf(bb)))
data={}
for slot,names in [('01_BODY',['QBZ_Stock','QBZ_Part12','SM_416_Stock','SM_QBZ191_qr_performance','SM_QBZ191_skeleton','SM_416_RearGrip','QBZ_PistolGrip','QBZ_Magazine','SM_QBZ191_drum']),
 ('02_SHROUD',['vertical','canted','prism','SM_QBZ191_suppressor','SM_QBZ191_brake','SM_QBZ191_titanium_brake']),
 ('08_SIGHTS',['prism_scope_2x','holographic','panoramic_red_dot'])]:
 for name in names:
  ob=bykey[name]
  matching=[b for b in obs if b['SOURCE_SLOT']==slot]
  connections=[b.name for b in matching if contact(b,ob)]
  if name in ('SM_QBZ191_titanium_brake','SM_QBZ191_suppressor'):
   trim=bykey['WideTrim']
   if contact(ob,trim) and any(contact(b,trim) for b in matching):
    connections.append('WideTrim')
  rec=dict(slot=slot,overlap=connections)
  if not connections:
   minimum=1.
   for b in matching:
    for v in xyz(ob):
     hit=surf(b).find_nearest(v,minimum)
     if hit[0] is not None:minimum=min(minimum,hit[-1])
   rec['closest_game_distance']=minimum
  data[name]=rec
  print(name,rec,flush=True)
(wk/'static_fit.json').write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf-8')
