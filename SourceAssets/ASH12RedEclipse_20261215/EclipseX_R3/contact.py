import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from variants import *
import variants as v
loadscene('ASH12_EclipseX_Studio.blend')
sc=v.sc;ctrl=next(o for o in sc.objects if o.name.startswith('00   |   EQUIP'))
meta=json.loads((P/'SlotIndex.json').read_text())
result={}
for i,cf in enumerate(meta['presets']):
 for k in meta['slots']:ctrl[k]=cf.get(k,0)
 ctrl.update_tag();bpy.context.view_layer.update()
 deps=bpy.context.evaluated_depsgraph_get();deps.update()
 g=[o.evaluated_get(deps) for o in sc.objects if (o.get('atlas') or o.name.startswith('Fit. Native')) and not o.hide_render]
 c=[o.evaluated_get(deps) for o in sc.objects if o.name.startswith('Fit. ') and not o.name.startswith('Fit. Native') and not o.hide_render]
 a={o.name:geo_info(o) for o in g};d={o.name:geo_info(o) for o in c}
 label='layout'+str(i+1);r=result[label]={}
 for name,(tree,vs,tri,lo,hi) in d.items():
  near=(100.,'');hits={}
  for n,(other,arr,ind,mi,ma) in a.items():
   if (hi+.008<mi).any() or (lo-.008>ma).any():continue
   inter=tree.overlap(other)
   if inter:hits[n]=len(inter);near=(0.,n);continue
   if near[0]==0:continue
   for w,points,l,h in [(tree,arr,lo,hi),(other,vs,mi,ma)]:
    cut=points[((points>=l-.008)&(points<=h+.008)).all(axis=1)]
    for j in cut:
     pt,no,idx,dis=w.find_nearest(j,min(near[0],.008))
     if dis!=None and dis<near[0]:near=(dis,n);pointsmin=(j,pt) if w==tree else (pt,j)
  if near[0]>0:print(name,*(np.round(np.array(pt)*1000,4) for pt in pointsmin))
  pairs={on:len(tree.overlap(tr[0])) for on,tr in d.items() if on>name}
  pairs={k:i for k,i in pairs.items() if i}
  r[name]={'separation':round(near[0],8),'other':near[1],'hits':hits,'pairwise':pairs}
  if i<2 or name.split()[-1] not in ('extended','brake','laser','suppressor','rest','flashlight'):print(i,name,round(near[0]*1000,3),near[1],hits,pairs)
(WORK/'fit-readback.json').write_text(json.dumps(result,indent=2))
