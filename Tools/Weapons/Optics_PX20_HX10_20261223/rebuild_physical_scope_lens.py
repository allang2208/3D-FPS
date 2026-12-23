"""Rebuild and SM6-verify M_PhysicalScopeLens (PX-20 family==2 CQB-BDC) under D3D12,
and verify M_HX10_Reticle & M_PX20_Reticle compile with ps > 0 and 0 HLSL errors!
"""
from pathlib import Path
import runpy, unreal as u

E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary
spo_dir = Path(r'D:\FPS3D\FPSGAME\SourceAssets\SharedPhysicalOptics20261030')

lens_mat = u.load_asset('/Game/Weapons/SharedPhysicalOptics20261030/M_PhysicalScopeLens')
if not lens_mat:
    raise RuntimeError('Missing M_PhysicalScopeLens')

glass_mod = runpy.run_path(str(spo_dir / 'late_glass.py'))
glass_mod['set_picture_shader'](lens_mat, (spo_dir / 'lens.hlsl').read_text(encoding='utf-8'))
glass_mod['configure_late_glass'](lens_mat)
L.set_base_material_usage(lens_mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH, True)
L.set_base_material_usage(lens_mat, u.MaterialUsage.MATUSAGE_MORPH_TARGETS, True)
errs = L.recompile_material(lens_mat)
if errs:
    raise RuntimeError(f'M_PhysicalScopeLens compile errors: {errs}')
stats = L.get_statistics(lens_mat)
u.log(f'SM6_VERIFIED M_PhysicalScopeLens ps={stats.num_pixel_shader_instructions} vs={stats.num_vertex_shader_instructions}')
if stats.num_pixel_shader_instructions <= 0:
    raise RuntimeError('M_PhysicalScopeLens failed to compile SM6 shader!')
if not E.save_loaded_asset(lens_mat, False):
    raise RuntimeError('Failed saving M_PhysicalScopeLens')

# Also SM6-verify M_HX10_Reticle, M_PX20_Reticle, and all 4 opaque PBR materials!
for mpath in [
    '/Game/Weapons/Holographic_20261223/Materials/M_HX10_Reticle',
    '/Game/Weapons/Holographic_20261223/Materials/M_HX10_Housing',
    '/Game/Weapons/Holographic_20261223/Materials/M_HX10_Controls',
    '/Game/Weapons/Holographic_20261223/Materials/M_HX10_Lens_AR',
    '/Game/Weapons/PrismScope2X_20261223/Materials/M_PX20_Reticle',
    '/Game/Weapons/PrismScope2X_20261223/Materials/M_PX20_Housing',
    '/Game/Weapons/PrismScope2X_20261223/Materials/M_PX20_Controls',
    '/Game/Weapons/PrismScope2X_20261223/Materials/M_PX20_Glass',
]:
    m = u.load_asset(mpath)
    if not m:
        raise RuntimeError('Missing material ' + mpath)
    e = L.recompile_material(m)
    if e:
        raise RuntimeError(f'Compile error on {mpath}: {e}')
    st = L.get_statistics(m)
    u.log(f'SM6_VERIFIED {m.get_name():24s} ps={st.num_pixel_shader_instructions} vs={st.num_vertex_shader_instructions} staticLit={m.get_editor_property("used_with_static_lighting")}')
    if st.num_pixel_shader_instructions <= 0:
        raise RuntimeError(f'SM6 compile failed on {mpath}!')
    E.save_loaded_asset(m, False)

u.log('ALL_OPTIC_SM6_SHADERS_VERIFIED')
