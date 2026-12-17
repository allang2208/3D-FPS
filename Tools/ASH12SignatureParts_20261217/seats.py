import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from sources import *
def body(key):
 bpy.ops.wm.open_mainfile(filepath=str(dict(EX=ex,RL=rl,OT=factory)[key]),load_ui=False)
 shells=[]
 for o in bpy.context.scene.objects:
  if key=='OT':
   if o.name!='ASH12_Export':continue
   M=F.inverted()@o.matrix_world
   v=np.array([M@a.co for a in o.data.vertices])
  else:
   if not o.get('atlas') or o.name.startswith(('06 ' if key=='EX' else '11 ','09 ','00.4')):continue
   v=coords(o.data)
  if v[:,0].min()>-.125:continue
  me=o.data;me.calc_loop_triangles()
  t=np.empty(3*len(me.loop_triangles),np.int32);me.loop_triangles.foreach_get('vertices',t)
  t=t.reshape(-1,3)
  t=t[(v[t,0].min(1)<-.115)&(v[t,0].max(1)>-.33)&(v[t,2].max(1)>-.115)]
  if len(t):shells.append((o.name,BVHTree.FromPolygons(v,t,all_triangles=True)))
 return shells
def high(shells,x,y):
 best=(-.15,'')
 for name,tree in shells:
  p=tree.ray_cast((x,y,.03),(0.,0.,-1.),.18)[0]
  if p and p.z>best[0]:best=(p.z,name.split()[0])
 return best
if __name__=='__main__':
 for key in ['OT','EX','RL']:
  shells=body(key)
  print(key,'surface',list(i[0] for i in shells))
  for x in range(-310,-129,10):
   points=[high(shells,x/1000,.00035+y/1000) for y in [0,10,17,19,21,23,25,27,29,31]]
   print(key,x,' '.join('%.1f/%s'%(p*1000,n) for p,n in points))
