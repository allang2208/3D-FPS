import unreal as u, json
from pathlib import Path
P=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
W=P/'Work/BareSkinV10_20261226'
reg=u.AssetRegistryHelpers.get_asset_registry()
reg.wait_for_completion()
opt=u.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True)
base='/Game/Characters/ModularOutfit20260924/'
out={}
for m in ['BareSkinV9/MI_BareSkinV9','BareSkinV9M4/MI_M4SkinV9','KaitlinPlayer20261023/ViewSkin/MI_Kaitlin_V9','BareSkinV9M4/M_M4SkinV9']:
    for ref in reg.get_referencers(base+m,opt):
        if not str(ref).startswith('/Game/'): continue
        for asset in reg.get_assets_by_package_name(ref):
            out[str(ref)]=[str(asset.asset_class_path.asset_name),m]
(W/'refs.json').write_text(json.dumps(out,indent=1,sort_keys=True))
print('BARE10 registry',len(out))
