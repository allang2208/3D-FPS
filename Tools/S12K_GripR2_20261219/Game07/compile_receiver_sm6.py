"""Build the fixed material and its eight child shaders with the DX12 SM6 RHI."""
from pathlib import Path
import unreal as u,os
batch=Path(os.environ['S12K_R3'])/'ReceiverSM6'
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(batch/'Native').resolve():raise RuntimeError('Wrong SM6 build host')
base='/Game/Weapons/Saiga12K/Photo07/'
m=u.load_asset(base+'M_S12K_Stamped07')
parts=['Body','Bolt','Fasteners','Handguard','LaserMark','Magazine','ReceiverInterior','Safety']
children=[u.load_asset(base+'MI_Saiga12K_'+p)for p in parts]
errors=u.MaterialEditingLibrary.recompile_material(m)
if errors:raise RuntimeError(str(errors))
for mi in children:u.MaterialEditingLibrary.update_material_instance(mi)
# UE 5.8 waits for FinishCompilation on this material resource.
for asset in [m]+children:
 u.MaterialEditingLibrary.get_statistics(asset)
 print('S12K_SHADER_BUILT',asset.get_name(),flush=True)
print('S12K_COMPILE',m.get_path_name(),len(children),flush=True)
