import unreal as u,os,json
from pathlib import Path
h=Path(os.environ['SW_HOST'])
folder='/Game/Monsters/MineZombies/ShadowWidow/'
def get(x,k,default=None):
 try:return x.get_editor_property(k)
 except Exception:return default
data={}
assets=[u.load_asset(folder+'Materials/'+p.stem) for p in (h/'Host/Content/Monsters/MineZombies/ShadowWidow/Materials').glob('M_SW_*.uasset')]
for obj in u.ObjectIterator(u.MaterialExpression):
 parent=obj.get_outer()
 if not parent or parent not in assets:continue
 item={'type':obj.get_class().get_name().replace('MaterialExpression','')}
 for a in ['r','g','b','constant','const_a','const_b','texture','sampler_type','parameter_name','default_value','coordinate_index','u_tiling','v_tiling']:
  q=get(obj,a)
  if q is not None:item[a]=q if isinstance(q,(float,bool,int)) else str(q)
 data.setdefault(parent.get_name(),[]).append(item)
(h/'Receipts/expressions.json').write_text(json.dumps(data,indent=1))
print('EXPRESSIONS',len(data),flush=True)
