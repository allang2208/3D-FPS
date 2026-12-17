import sys, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from stage import *
bpy.ops.wm.open_mainfile(filepath=str(WORK/'Block.blend'),load_ui=False)
sc=bpy.context.scene
layout={'A_Armor':('02','03 ','04a'),'B_Corona':('04 ','04b','03b','10'),'C_Trim':('05','06','07','08','09'),'D_Frame':('00','01','11')}
palette=list(json.loads((WORK/'palette.json').read_text()))
def get(b,n,k,t):
 x=np.empty(len(b)*k,dtype=t);b.foreach_get(n,x);return x.reshape(-1,k)
for atlas,names in layout.items():
 if 'CDonly' in sys.argv and atlas[0] not in ('C','D'):continue
 if 'baseonly' in sys.argv and atlas[0]!='D':continue
 if 'coreonly' in sys.argv and atlas[0]!='B':continue
 obs=sorted([o for o in sc.objects if o.type=='MESH' and o.name.startswith(names) and o.get('socket')],key=lambda o:o.name)
 dat={}
 print('ATLAS',atlas,[o.name for o in obs],flush=True)
 for j,o in enumerate(obs):
  t=time.time();bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
  m=o.data
  if not m.uv_layers:m.uv_layers.new(name='UV0')
  bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
  bpy.ops.uv.smart_project(angle_limit=math.radians(32 if o.name.startswith("00") else 62), rotate_method='AXIS_ALIGNED_X',island_margin=.0003,area_weight=.12,scale_to_bounds=False)
  bpy.ops.object.mode_set(mode='OBJECT');m.calc_loop_triangles()
  uv=get(m.uv_layers.active.data,'uv',2,np.float32)
  x=get(m.vertices,'co',3,np.float32)
  ids=get(m.loops,'vertex_index',1,np.int32).reshape(-1)
  lt=get(m.loop_triangles,'loops',3,np.int32)
  matidx=get(m.loop_triangles,'material_index',1,np.int32).reshape(-1)
  ind=np.array([palette.index(q.name.split(' • ')[1]) for q in m.materials])[matidx]
  verts=x[ids]*1000
  o['atlas']=atlas
  ar=np.linalg.norm(np.cross(verts[lt[:,0]]-verts[lt[:,2]],verts[lt[:,1]]-verts[lt[:,2]]),axis=1).sum()/2
  print(o.name,len(lt),'area',int(ar),'time',round(time.time()-t,1),flush=True)
  for k,v in dict(uv=uv,xyz=verts,tri=lt,mid=ind,ids=ids).items():dat[str(j)+k]=v
 dat['names']=np.array([o.name for o in obs]);np.savez(WORK/(atlas+'.npz'),**dat)
bpy.ops.wm.save_as_mainfile(filepath=str(WORK/'Unwrap.blend'),compress=True)
