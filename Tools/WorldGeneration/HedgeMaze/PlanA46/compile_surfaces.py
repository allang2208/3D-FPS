"""Compile only completed, saved graphs. Avoid compiles while rebuilding expression trees."""
from pathlib import Path
import unreal as u
exec((Path(__file__).parent/'common.py').read_text(encoding='utf8'))
for name,path in json.loads((batch/'packages.json').read_text()).items():
    if name.startswith('M_HM_A46_'):
        obj=must(path)
        errors=ed.recompile_material(obj)
        if errors:raise RuntimeError(str(errors))
        print('HM46 compiled',name,flush=True)
if hasattr(u,'AssetCompilingManager'):
    mgr=u.AssetCompilingManager
    (mgr.get() if hasattr(mgr,'get') else mgr.get_asset_compiling_manager()).finish_all_compilation()
