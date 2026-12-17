import os,unreal as u,json
from pathlib import Path
out=Path(os.environ['ASH_CLOSE'])
phase=os.environ['ASH_PHASE']
base=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if base.name!='PadStaging' or base.parent.name!='ASH12Closeout_20261217':raise RuntimeError(base)
api=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
E=u.EditorAssetLibrary
u.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
ref=u.load_asset('/Game/Weapons/ASH12/Surface20260919/SK_ASH12_Surface')
results={}
for label,rel in [('OT_OT','CheekRest20260919/SM_ASH12_CheekRest'),('RL_OT','Signature_20261217/SM_ASH_Pad_OT_RL')]:
 path=base/('Content/Weapons/ASH12/'+rel+'.uasset')
 if base not in path.resolve().parents:raise RuntimeError('Not staged')
 m=u.load_asset('/Game/Weapons/ASH12/'+rel)
 u.AutomationLibrary.finish_loading_before_screenshot()
 if phase=='refit':
    n=u.AshInventory.refit(m)
    u.log('FIT_COUNT '+str(n))
    if n<=0 or n>90:raise RuntimeError(label+' count='+str(n))
    u.AutomationLibrary.finish_loading_before_screenshot()
    red=u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size=False
    red.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=f,screen_size=s) for f,s in [(1.,1.),(.55,.075),(.24,.032)]]
    api.set_lods(m,red)
    u.AutomationLibrary.finish_loading_before_screenshot()
    if not E.save_loaded_asset(m,False):raise RuntimeError(label)
 if not u.AshInventory.export_pad(m,str(out/(label+'_pad'))):raise RuntimeError(label)
 results[label]=u.AshInventory.inspect(m,ref)
(out/(phase+'.json')).write_text(json.dumps(results,indent=2))
