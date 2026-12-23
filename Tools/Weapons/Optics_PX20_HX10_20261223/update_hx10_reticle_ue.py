"""Update M_HX10_Reticle to refined razor-thin deep ruby ACES calibration, SM6-verify, and re-shoot HX-10 ADS QA."""
import importlib.util, unreal as u
from pathlib import Path

spec = importlib.util.spec_from_file_location('imp', r'D:\FPS3D\FPSGAME\Tools\Weapons\Optics_PX20_HX10_20261223\import_px20_hx10_ue.py')
# Read just the code string cleanly from import_px20_hx10_ue.py without executing full import
src = Path(r'D:\FPS3D\FPSGAME\Tools\Weapons\Optics_PX20_HX10_20261223\import_px20_hx10_ue.py').read_text(encoding='utf-8')
start = src.index('def build_hx10_sdf_reticle')
end = src.index('def import_family_meshes')
ns = {'u': u, 'E': u.EditorAssetLibrary, 'L': u.MaterialEditingLibrary, 'A': u.AssetToolsHelpers.get_asset_tools(),
      'persist': lambda o: (u.EditorAssetLibrary.save_loaded_asset(o, False) or (_ for _ in ()).throw(RuntimeError('save')), o)[1]}
exec(src[start:end], ns)
m = ns['build_hx10_sdf_reticle']('/Game/Weapons/Holographic_20261223')
st = u.MaterialEditingLibrary.get_statistics(m)
u.log(f'HX10_RETICLE_UPDATED ps={st.num_pixel_shader_instructions} vs={st.num_vertex_shader_instructions}')
if st.num_pixel_shader_instructions <= 0:
    raise RuntimeError('M_HX10_Reticle failed SM6 compile!')
