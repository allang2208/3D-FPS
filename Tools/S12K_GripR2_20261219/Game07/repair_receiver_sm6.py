"""Repair only the receiver wear expression in the S12K Photo07 master."""
from pathlib import Path
import unreal as u
import re,json,hashlib,shutil,os
PKG='/Game/Weapons/Saiga12K/Photo07/M_S12K_Stamped07'
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
cmd='-run=pythonscript' in u.SystemLibrary.get_command_line().lower()
batch='S12K_GripR2_20261219'
production=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
store=production/batch/'Game07'/'ReceiverSM6'
master=Path(PKG[6:]+'.uasset')
file=root/'Content'/master
step='staged' if cmd else 'editor'
def apply():
 if root not in (Path('D:/FPS3D/FPSGAME').resolve(),(store/'Native').resolve()):raise RuntimeError('Wrong host: '+str(root))
 if not cmd:
  if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():
   print('S12K_HOLD_ACTIVE_PIE');return
  if any(p.get_name()==PKG for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()):raise RuntimeError('Unsaved edits to '+PKG)
 original=store/'Before'/master
 if not original.is_file() or file.read_bytes()!=original.read_bytes():raise RuntimeError('The source changed since capture')
 mat=u.load_asset(PKG)
 L=u.MaterialEditingLibrary
 nodes=[n for n in L.get_material_expressions(mat) if isinstance(n,u.MaterialExpressionCustom) and 'YZ.x-8.036' in str(n.get_editor_property('code'))]
 if len(nodes)!=1:raise RuntimeError('The S12K receiver expression changed')
 node=nodes[0];old=str(node.get_editor_property('code'))
 code,count=re.subn(r'\bline\b','arcDistance',old)
 if count!=3:raise RuntimeError('Unexpected wear expression')
 mat.modify()
 node.modify()
 node.set_editor_property('code',code)
 errors=L.recompile_material(mat)
 if errors:raise RuntimeError(str(errors))
 if not u.EditorAssetLibrary.save_loaded_asset(mat,False):raise RuntimeError('Could not save '+PKG)
 out=store/step/master;out.parent.mkdir(exist_ok=True,parents=True);shutil.copy2(file,out)
 data=dict(asset=PKG,scope=step,changes=count,before=hashlib.sha256(original.read_bytes()).hexdigest(),after=hashlib.sha256(file.read_bytes()).hexdigest(),runtime_tested=False)
 (store/(step+'.json')).write_text(json.dumps(data,indent=2),'utf8')
 print('S12K_MATERIAL_SAVED',step,PKG)
apply()
