# Visual overlays of the game's existing assets only, in the project's Blender rest frame.
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from stage import *
import stage
from mathutils.bvhtree import BVHTree
def loadscene(file='ASH12_RoseLine_R3.blend'):
 global sc,hero
 bpy.ops.wm.open_mainfile(filepath=str(P/file),load_ui=False)
 stage.sc=sc=bpy.context.scene
 hero=[o for o in sc.objects if o.get('atlas')]
 pref=bpy.context.preferences.addons['cycles'].preferences
 pref.compute_device_type='OPTIX';pref.get_devices()
 for d in pref.devices:d.use=d.type=='OPTIX'
 sc.cycles.device='GPU' if any(d.use for d in pref.devices) else 'CPU'
 bpy.context.preferences.filepaths.save_version=0
def matrix(position,scale=1,ang=0):return Matrix.Translation(Vector(position))@Matrix.Rotation(ang,4,'X')@Matrix.Scale(scale,4)
def accessories():
 lib='ASH12UniversalAttachments20260919/ASH12_Attachment_Models'
 options={}
 def get(key,file,name,world,family):
  with bpy.data.libraries.load(str(S/(file+'_Editable.blend')),link=False) as (a,b):
   assert name in a.objects,(file,name,[s for s in a.objects if not s.startswith('_')][:8])
   b.objects=[name]
  o=b.objects[0]
  old=o.matrix_world.copy();o.parent=None;o.modifiers.clear();o.matrix_world=world@old
  options[key]=(o,family)
  return o
 for k in ['panoramic_red_dot','holographic','prism_scope_2x','lpvo_1_6x','eoth_holographic','thermal_scope']:
  new=k in ['eoth_holographic','thermal_scope']
  get(k,'ASH12OpticSeat20261015/Exports/'+k if new else lib,k if new else 'SM_ASH12_'+k,matrix((.11 if k in ('holographic','lpvo_1_6x') else .1,0,0)),'Optic')
 for k in ['vertical','canted','prism','angled']:
  get(k,lib,'SM_ASH12_'+k,matrix((.32 if k=='angled' else .3,.000439,-.140265)),'Spur')
 for k in ['laser','flashlight']:
  get(k,'ASH12TacticalDevices20260920/ASH12_'+k,'SM_ASH12_'+k,matrix((.295,.0319,-.0825),.01,math.pi),'Side')
 get('rest','ASH12CheekRest20260919/ASH12_CheekRest','SM_ASH12_CheekRest',matrix((-.224,.0002,-.065)),'Pad')
 get('extended','ASH12MagFinish20260919/ASH12_ExtMag30_Finish','SM_ASH12_ExtMag30_Finish',F.inverted(),'Cell')
 muzzle=sc.objects['ASH-12   /   RoseLine'].data.bones['WPN_SOCKET_Muzzle'].head_local-Vector((.0679,0,0))
 get('suppressor','ASH12TacticalSuppressor20260919/ASH12_TacticalSuppressor','SM_ASH12_TacticalSuppressor',matrix(muzzle),'Nose')
 get('brake','ASH12TacticalBrake20260920/ASH12_TacticalBrake','SM_ASH12_TacticalBrake',matrix(muzzle,.01),'Nose')
 return options
def geo_info(o):
 m=o.data;m.calc_loop_triangles();verts=[o.matrix_world@v.co for v in m.vertices]
 faces=[tuple(t.vertices) for t in m.loop_triangles]
 a=np.array(verts)
 return (BVHTree.FromPolygons(verts,faces,all_triangles=True,epsilon=0),a,np.array(faces),a.min(0),a.max(0))
def test(parts,variant):
 details={}
 skip={'Cell':('09',),'Nose':('01','02'),'Spur':(),'Pad':('11',),'Side':(),'Optic':()}
 cache={}
 for name,(o,fam) in parts.items():
  b,v,i,l,h=geo_info(o);details[name]={}
  for ob in variant.get(fam,hero):
   if ob.name.startswith(skip[fam]):continue
   if ob.name not in cache:cache[ob.name]=geo_info(ob)
   a,va,ia,lo,hi=cache[ob.name]
   if (lo>h).any() or (hi<l).any():continue
   pairs=b.overlap(a)
   if not pairs:continue
   q=va[ia[np.array(pairs)[:,1]]].mean(1)
   details[name][ob.name]=[len(pairs),np.round(q.min(0)*1000,2).tolist(),np.round(q.max(0)*1000,2).tolist()]
  print(name,np.round(l*1000,1),np.round(h*1000,1),{k:d[0] for k,d in details[name].items()})
 return details
if __name__=='__main__':
 loadscene(str(WORK/'Block.blend'))
 hero=[o for o in sc.objects if o.get('socket')]
 a=accessories();details=test(a,{})
 (WORK/'baseline_intersections.json').write_text(json.dumps(details,indent=2))
