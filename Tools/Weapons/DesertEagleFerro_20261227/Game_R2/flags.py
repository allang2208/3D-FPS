import sys,unreal as u,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from env import *
key='/Game/Weapons/DesertEagle/FerroMKIV_20261228/Materials/M_DE50_Ferro_Master'
target=out/'Before/M_DE50_Ferro_Master.uasset'
if not target.exists():shutil.copy2(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))/(key[6:]+'.uasset'),target)
master=u.load_asset(key)
master.set_editor_property('used_with_morph_targets',True)
u.MaterialEditingLibrary.recompile_material(master)
assert u.EditorAssetLibrary.save_loaded_asset(master,False)
u.log('HX_MORPH '+str(master.get_editor_property('used_with_morph_targets')))
