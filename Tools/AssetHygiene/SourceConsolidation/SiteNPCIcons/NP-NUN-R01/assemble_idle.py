"""Rebuild the approved crossed idle .blend from the saved author data, removing the dependency on a removed review capture."""
import sys,hashlib,json,shutil,subprocess,os
from pathlib import Path
def sha(p):
 with p.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def run(current,out):
 proj=Path(__file__).resolve().parents[5];r=json.loads(current.read_bytes())
 out=out.resolve();out.mkdir(exist_ok=False,parents=True)
 for n,h in r['sources'].items():
  assert sha(proj/n)==h
  dest=out/n;assert dest.resolve().is_relative_to(out);dest.parent.mkdir(parents=True,exist_ok=True)
  shutil.copyfile(proj/n,dest);assert sha(dest)==h
 # R7 used R2's generator but redirected both inputs to a review-only folder from R3.
 # Here the formal post-collar inputs in R2 provide the current body and robe without using review paths.
 tool=out/'Tools/ChapelNun'
 s=(tool/'package_idle_contact_r2.py').read_text(encoding='utf8')
 for old,new in [('IdleHandsFrontR2','IdleCrossedR7'),('Nun_Idle_HandsFront_Rig','Nun_Idle_Crossed_Rig'),('Nun_HandsFront_QuietBreathing_12s','Nun_Crossed_QuietBreathing_12s'),('A_Nun_Idle_HandsFront_R2','A_Nun_Idle_Crossed_R7'),('Nun_HandsFront_Idle_R2.blend','Nun_Crossed_Idle_R7.blend')]:
  s=s.replace(old,new)
 active=tool/'package_current.py'
 active.write_text(s+"""
import json
rig=bpy.context.view_layer.objects.get(rig.name)
bpy.ops.object.select_all(action='DESELECT')
rig.hide_set(False)
rig.hide_viewport=False
rig.select_set(True)
bpy.context.view_layer.objects.active=rig
bpy.context.view_layer.update()
bpy.ops.export_scene.fbx(filepath=str(ROOT/'current.fbx'),use_selection=True,object_types={'ARMATURE'},use_mesh_modifiers=False,add_leaf_bones=False,use_armature_deform_only=False,armature_nodetype='NULL',bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_force_startend_keying=True,bake_anim_step=1.0,bake_anim_simplify_factor=0.0,apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',axis_forward='Y',axis_up='Z')
""",encoding='utf8')
 assert '/Review/' not in s and 'D:/' not in s
 blender=os.environ.get('BLENDER_EXE','E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
 args=[blender,'--background','--factory-startup','--disable-autoexec','--threads','4','--python-exit-code','12','--python',str(active)]
 with (out/'process.log').open('wb')as log:subprocess.run(args,cwd=out,env={**os.environ,'TEMP':str(out),'TMP':str(out),'BLENDER_USER_CONFIG':str(out/'user')},check=True,stdout=log,stderr=subprocess.STDOUT)
 sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'NP-RESIDENT-R01'))
 from fbx_parts import parts
 actual=parts(out/'current.fbx')
 assert actual==r['expected'],actual
 blend=out/'SourceAssets/ChapelNun20261115/IdleCrossedR7/Nun_Crossed_Idle_R7.blend'
 proof=dict(id=r['id'],recipeHash=sha(current),runnerHash=sha(Path(__file__)),stagedRecipeHash=sha(active),blend=sha(blend),curves=actual,command=args,passed=True)
 (out/'assembly.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf8')
 print('Current R7 .blend reassembled. All FBX curve times and values match.',flush=True)
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
