"""Compare the evaluated resin cover with the artwork below it, for the default and alternate back panel."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).parent))
from variants import *
import variants as v
loadscene('ASH12_RoseLine_R3_Studio.blend')
sc=v.sc
ctrl=next(o for o in sc.objects if o.name.startswith('00   |   EQUIP'))
result={}
for ix in (0,1):
 ctrl['Pad']=ix;ctrl.update_tag();bpy.context.view_layer.update()
 dg=bpy.context.evaluated_depsgraph_get();dg.update()
 glass=sc.objects['16  Resin'].evaluated_get(dg)
 b,vs,_,lo,hi=geo_info(glass)
 contacts={}
 for ob in sc.objects:
  if not ob.get('atlas') or ob.name==glass.name or ob.hide_render:continue
  c,vv,ti,mi,ma=geo_info(ob.evaluated_get(dg))
  if (mi>hi).any() or (ma<lo).any():continue
  hits=b.overlap(c)
  if hits:contacts[ob.name]=len(hits)
 print('Lens contacts',ix,contacts)
 result[str(ix)]=contacts
(WORK/'lens-contact.json').write_text(json.dumps(result))
