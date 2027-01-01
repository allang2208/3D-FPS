from compare05 import *
def export(label):
 d=work/label
 assert d.resolve()==d and re.fullmatch('[A-Za-z0-9_-]+',label)
 d.mkdir()
 stock=a/'QBZ191Skeleton_20261218/R1'
 lamps=a/'QBZ191TacticalSeat_20261219/Contact_R1/Source'
 refs={}
 for i,p in enumerate([stock/'QBZ191_Skeleton_R2.blend',lamps/'QBZ191_Light_1.blend',lamps/'QBZ191_Light_2.blend']):
  q=d/p.name
  shutil.copyfile(p,q)
  assert digest(p)==digest(q)
  ref=p.parent/('SM_QBZ191_Skeleton_R2.fbx' if not i else f'SM_flashlight_{i}.fbx')
  refs[ref.name]=dict(input=str(p),sha256=digest(p),reference=str(ref))
 code="""import bpy
from pathlib import Path
d=Path(__file__).parent
for i,p in enumerate(['QBZ191_Skeleton_R2.blend','QBZ191_Light_1.blend','QBZ191_Light_2.blend']):
 bpy.ops.wm.open_mainfile(filepath=str(d/p))
 for c in bpy.data.collections:c.hide_viewport=False
 bpy.context.view_layer.update()
 bpy.ops.object.select_all(action='DESELECT')
 chosen=[o for o in bpy.context.scene.objects if o.type=='MESH' and (o.name.startswith('SKT_') if not i else o.name==f'SM_flashlight_{i}')]
 assert len(chosen)==(1 if i else 7),[o.name for o in bpy.context.scene.objects]
 for o in chosen:o.hide_set(False);o.select_set(True)
 bpy.context.view_layer.objects.active=chosen[0]
 name=f'SM_flashlight_{i}.fbx' if i else 'SM_QBZ191_Skeleton_R2.fbx'
 bpy.ops.export_scene.fbx(filepath=str(d/name),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',add_leaf_bones=False,bake_anim=False,mesh_smooth_type='FACE',use_tspace=True,path_mode='AUTO' if i else 'STRIP')
"""
 p=d/'export.py';p.write_text(code,'utf8')
 with (d/'blender.log').open('wb') as log:
  subprocess.run([blender,'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','1','--python',p],cwd=d,stdout=log,stderr=subprocess.STDOUT,check=True)
 for k,v in refs.items():
  ref=P(v['reference'])
  v.update(rebuilt_sha=digest(d/k),reference_sha=digest(ref),original=metric(ref),output=metric(d/k))
  v['equal']=v['original']==v['output']
  print(k,v['equal'])
 save(label+'/compare.json',refs)
if __name__=='__main__':export(sys.argv[1])
