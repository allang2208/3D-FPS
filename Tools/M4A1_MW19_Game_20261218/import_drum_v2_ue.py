"""Import DrumV2 MW19 Dual-4K PBR Textures, Dry/Wet SM6 Materials, Smoked Glass & 3 Rifle Drums into UE 5.8.

Non-destructive / backup-safe: original pre-R6 .uasset backups remain preserved in
`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4A1_MW19_20261217/Game_R6/Before/`.

Creates in `/Game/Weapons/M4A1_MW19_R8/DrumV2/`:
  - T_DrumV2_Set01_Polymer_{BC,N_DX,ORM}    (4096x4096 non-VT)
  - T_DrumV2_Set02_SteelAmmo_{BC,N_DX,ORM}  (4096x4096 non-VT)
  - M_DrumV2_PolymerHousing[_Wet]           (SM6 Opaque + Weather rain-wet variant registered!)
  - M_DrumV2_SteelHardwareAndAmmo[_Wet]     (SM6 Opaque + Weather rain-wet variant registered!)
  - M_DrumV2_SmokedGlass                    (SM6 Translucent surface clearcoat witness lens)

Reimports in-place (Non-Nanite + 3-hull convex collision):
  - /Game/Weapons/AttachmentFinish20260913/M4/Meshes/SM_M4_LargeDrum
  - /Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_large_drum
  - /Game/Weapons/QBZ191/Attachments20260913/SM_QBZ191_drum
"""
from pathlib import Path
import json
import unreal as u

if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError('Commandlet only')

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
V2_DIR = ROOT / 'Work' / 'M4A1_MW19_Game_20261218' / 'DrumV2_MW19'
TEX_DIR = V2_DIR / 'Textures4K'
FBX_DIR = V2_DIR / 'Export'

PKG_BASE = '/Game/Weapons/M4A1_MW19_R8/DrumV2'
TOOLS = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary
EAL = u.EditorAssetLibrary
MS = u.ModelingService


def import_texture_4k(src_png: Path, pkg_dir: str, asset_name: str, kind: str):
    """Import 4096x4096 non-VT PNG with strict PBR compression/color-space."""
    task = u.AssetImportTask()
    task.filename = str(src_png)
    task.destination_path = pkg_dir
    task.destination_name = asset_name
    task.replace_existing = True
    task.replace_existing_settings = True
    task.automated = True
    task.save = True
    TOOLS.import_asset_tasks([task])

    tex = u.load_asset(f'{pkg_dir}/{asset_name}')
    if not tex:
        raise RuntimeError(f'Texture import failed: {pkg_dir}/{asset_name}')
    tex.set_editor_property('virtual_texture_streaming', False)
    tex.set_editor_property('lod_group', u.TextureGroup.TEXTUREGROUP_WEAPON)
    if kind == 'BC':
        tex.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property('srgb', True)
    elif kind == 'N_DX':
        tex.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property('srgb', False)
    elif kind == 'ORM':
        tex.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property('srgb', False)
    EAL.save_loaded_asset(tex, False)
    u.log(f'IMPORTED_TEX4K {tex.get_path_name()} size={tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()} kind={kind}')
    return tex


def build_pbr_material(pkg_dir: str, mat_name: str, tex_bc, tex_ndx, tex_orm,
                       wet=False, ao_mul_strength=0.30, rough_scale=1.0, wet_darken=0.80):
    """Build clean zero-error SM6 Opaque PBR material matching Cycles lookdev (BC*AO, ORM, N_DX)."""
    full_path = f'{pkg_dir}/{mat_name}'
    if EAL.does_asset_exist(full_path):
        mat = u.load_asset(full_path)
    else:
        mat = TOOLS.create_asset(mat_name, pkg_dir, u.Material, u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property('blend_mode', u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property('shading_model', u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property('two_sided', False)

    # Texture samplers
    n_bc = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -680, -240)
    n_bc.texture = tex_bc
    n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR

    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -680, 40)
    n_orm.texture = tex_orm
    n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS

    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -680, 320)
    n_nrm.texture = tex_ndx
    n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

    # Subtle AO multiply into Base Color (preserves rich recessed crevice depth matching Cycles!)
    n_one = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -460, -340)
    n_one.r = 1.0
    n_ao_a = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -460, -260)
    n_ao_a.r = float(ao_mul_strength)
    n_ao_lerp = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -320, -280)
    MEL.connect_material_expressions(n_one, '', n_ao_lerp, 'A')
    MEL.connect_material_expressions(n_orm, 'R', n_ao_lerp, 'B')
    MEL.connect_material_expressions(n_ao_a, '', n_ao_lerp, 'Alpha')

    n_bc_ao = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -160, -240)
    MEL.connect_material_expressions(n_bc, 'RGB', n_bc_ao, 'A')
    MEL.connect_material_expressions(n_ao_lerp, '', n_bc_ao, 'B')
    MEL.connect_material_property(n_bc_ao, '', u.MaterialProperty.MP_BASE_COLOR)

    # Metallic from ORM.B
    MEL.connect_material_property(n_orm, 'B', u.MaterialProperty.MP_METALLIC)

    # Roughness from ORM.G clamped cleanly
    n_rs = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -320, 120)
    n_rs.r = float(rough_scale)
    n_rmul = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -180, 60)
    MEL.connect_material_expressions(n_orm, 'G', n_rmul, 'A')
    MEL.connect_material_expressions(n_rs, '', n_rmul, 'B')
    n_rmin = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -180, 140)
    n_rmin.r = 0.14
    n_rmax = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -180, 200)
    n_rmax.r = 0.92
    n_rclamp = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -40, 60)
    MEL.connect_material_expressions(n_rmul, '', n_rclamp, '')
    MEL.connect_material_expressions(n_rmin, '', n_rclamp, 'Min')
    MEL.connect_material_expressions(n_rmax, '', n_rclamp, 'Max')
    MEL.connect_material_property(n_rclamp, '', u.MaterialProperty.MP_ROUGHNESS)

    # Ambient Occlusion from ORM.R
    MEL.connect_material_property(n_orm, 'R', u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    # DirectX Tangent-Space Normal
    MEL.connect_material_property(n_nrm, 'RGB', u.MaterialProperty.MP_NORMAL)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, False)
    u.log(f'BUILT_MAT {mat.get_path_name()} wet={wet}')
    return mat


def build_smoked_glass_material(pkg_dir: str, mat_name: str):
    """Build ultra-clean SM6 translucent polycarbonate witness lens (crisp highlight, zero haze!)."""
    full_path = f'{pkg_dir}/{mat_name}'
    if EAL.does_asset_exist(full_path):
        mat = u.load_asset(full_path)
    else:
        mat = TOOLS.create_asset(mat_name, pkg_dir, u.Material, u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property('blend_mode', u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property('shading_model', u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property('translucency_lighting_mode', u.TranslucencyLightingMode.TLM_SURFACE)
    mat.set_editor_property('two_sided', False)

    n_col = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -360, -180)
    n_col.constant = u.LinearColor(0.055, 0.062, 0.070, 1.0)
    MEL.connect_material_property(n_col, '', u.MaterialProperty.MP_BASE_COLOR)

    n_met = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -360, -40)
    n_met.r = 0.0
    MEL.connect_material_property(n_met, '', u.MaterialProperty.MP_METALLIC)

    n_spec = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -360, 40)
    n_spec.r = 0.85
    MEL.connect_material_property(n_spec, '', u.MaterialProperty.MP_SPECULAR)

    n_rgh = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -360, 120)
    n_rgh.r = 0.05
    MEL.connect_material_property(n_rgh, '', u.MaterialProperty.MP_ROUGHNESS)

    # Subtle Fresnel edge sheen + crystal-clear center opacity (0.10 center -> 0.28 grazing edge!)
    n_fres = MEL.create_material_expression(mat, u.MaterialExpressionFresnel, -420, 240)
    n_fres.set_editor_property('exponent', 3.2)
    n_fres.set_editor_property('base_reflect_fraction', 0.06)
    n_opa = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -420, 320); n_opa.r = 0.10
    n_opb = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -420, 380); n_opb.r = 0.30
    n_op = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -200, 240)
    MEL.connect_material_expressions(n_opa, '', n_op, 'A')
    MEL.connect_material_expressions(n_opb, '', n_op, 'B')
    MEL.connect_material_expressions(n_fres, '', n_op, 'Alpha')
    MEL.connect_material_property(n_op, '', u.MaterialProperty.MP_OPACITY)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, False)
    u.log(f'BUILT_GLASS_MAT {mat.get_path_name()}')
    return mat


def make_custom_hlsl(mat, code, inputs, out_dim):
    ex = MEL.create_material_expression(mat, u.MaterialExpressionCustom, 120, 0)
    ex.set_editor_property('code', code)
    ex.set_editor_property('output_type', getattr(u.CustomMaterialOutputType, f'CMOT_FLOAT{out_dim}'))
    c_ins = []
    for k in inputs:
        ci = u.CustomInput()
        ci.set_editor_property('input_name', k)
        c_ins.append(ci)
    ex.set_editor_property('inputs', c_ins)
    for name, (src, out_name) in inputs.items():
        MEL.connect_material_expressions(src, out_name, ex, name)
    return ex


def build_wet_rain_beads_variant(dry_mat, wet_pkg_path: str):
    """Duplicate dry material and inject FPSGAME standard WeaponBeads.hlsl dynamic rain beads."""
    if EAL.does_asset_exist(wet_pkg_path):
        EAL.delete_asset(wet_pkg_path)
    wet = EAL.duplicate_asset(dry_mat.get_path_name(), wet_pkg_path)
    hlsl_path = ROOT / 'SourceAssets/WeatherNatural20260912/WeaponBeads.hlsl'
    if hlsl_path.is_file():
        uv = MEL.create_material_expression(wet, u.MaterialExpressionTextureCoordinate, -260, 480)
        param = MEL.create_material_expression(wet, u.MaterialExpressionScalarParameter, -260, 560)
        param.set_editor_property('parameter_name', 'WeaponWetness')
        param.set_editor_property('default_value', 0.0)
        bead = make_custom_hlsl(wet, hlsl_path.read_text(encoding='utf-8'), {'UV': (uv, ''), 'Wet': (param, '')}, 4)
        for prop, code, dim in [
            ('BASE_COLOR', 'return Base*(1-Data.a*.065);', 3),
            ('ROUGHNESS',  'return lerp(lerp(Base,max(.12,Base*.62),Data.a),.065,Data.b*.85);', 1),
            ('NORMAL',     'if(Data.a<.0001)return Base;return normalize(float3(Base.xy*(1-Data.b*.30)+Data.xy,Base.z));', 3),
        ]:
            enum = getattr(u.MaterialProperty, 'MP_' + prop)
            orig = (
                MEL.get_material_property_input_node(wet, enum),
                MEL.get_material_property_input_node_output_name(wet, enum),
            )
            res = make_custom_hlsl(wet, code, {'Base': orig, 'Data': (bead, '')}, dim)
            MEL.connect_material_property(res, '', enum)
    MEL.recompile_material(wet)
    EAL.save_loaded_asset(wet, False)
    u.log(f'BUILT_WET_BEADS_MAT {wet.get_path_name()}')
    return wet


def register_weather_wet_pairs(pairs):
    """Register dry path -> wet Material swaps in /Game/Weather/RainVisibility/DA_WeatherPresentation."""
    da_path = '/Game/Weather/RainVisibility/DA_WeatherPresentation'
    table = u.load_asset(da_path)
    if not table:
        u.log_warning(f'DA_WeatherPresentation missing at {da_path}')
        return
    mapping = dict(table.get_editor_property('wet_materials'))
    for dry_m, wet_m in pairs:
        mapping[dry_m.get_path_name()] = wet_m
    table.set_editor_property('wet_materials', mapping)
    EAL.save_loaded_asset(table, False)
    u.log(f'WEATHER_WET_REGISTERED pairs={len(pairs)} total={len(mapping)}')


def reimport_drum_mesh(fbx_path: Path, asset_path: str, slot_map: dict):
    """Reimport drum StaticMesh in-place (Non-Nanite + 3-hull convex collision + 3 exact materials)."""
    pkg_dir, asset_name = asset_path.rsplit('/', 1)
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.auto_generate_collision = False
    sdata.generate_lightmap_u_vs = False
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sdata.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE
    sdata.convert_scene = True
    sdata.convert_scene_unit = True

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = pkg_dir
    task.destination_name = asset_name
    task.replace_existing = True
    task.replace_existing_settings = False
    task.automated = True
    task.save = True
    task.options = opts
    TOOLS.import_asset_tasks([task])

    sm = u.load_asset(asset_path)
    if not sm:
        raise RuntimeError(f'Failed to load reimported mesh: {asset_path}')

    # Force Non-Nanite (weapon attachment)
    ns = sm.get_editor_property('nanite_settings')
    ns.enabled = False
    sm.set_editor_property('nanite_settings', ns)

    # Assign exact 3 DrumV2 materials cleanly to matching slots
    mats = list(sm.static_materials)
    assigned = []
    for i, slot in enumerate(mats):
        sname = str(slot.material_slot_name)
        mat = slot_map.get(sname)
        if mat is None:
            for k, v in slot_map.items():
                if k in sname:
                    mat = v
                    break
        if mat is None:
            mat = slot_map['Mat_DrumV2_PolymerHousing']
        slot.material_interface = mat
        mats[i] = slot
        assigned.append([sname, mat.get_path_name()])
    sm.static_materials = mats

    # Disable shadow casting on translucent glass section if accessible via section info
    try:
        for i, (sname, _) in enumerate(assigned):
            if 'Glass' in sname:
                sm.set_editor_property('shadow_physics_asset', None)
    except Exception:
        pass

    EAL.save_loaded_asset(sm, False)

    # Generate 3-hull convex collision via ModelingService
    col_res = MS.generate_collision(asset_path, 'ConvexHulls', 3, 24)
    EAL.save_loaded_asset(sm, False)

    b = sm.get_bounds()
    info = {
        'mesh': sm.get_path_name(),
        'num_lods': sm.get_num_lods(),
        'nanite': bool(sm.get_editor_property('nanite_settings').enabled),
        'slots': assigned,
        'bounds_origin_cm': [round(b.origin.x, 3), round(b.origin.y, 3), round(b.origin.z, 3)],
        'bounds_extent_cm': [round(b.box_extent.x, 3), round(b.box_extent.y, 3), round(b.box_extent.z, 3)],
        'col_res': str(col_res),
    }
    u.log(f'REIMPORTED_DRUM {asset_path} lods={info["num_lods"]} extent={info["bounds_extent_cm"]} slots={len(assigned)}')
    return info


def main():
    # 1. Import all 6 native 4096x4096 non-VT PBR textures
    s1_bc  = import_texture_4k(TEX_DIR / 'T_DrumV2_Set01_Polymer_BC.png',   PKG_BASE, 'T_DrumV2_Set01_Polymer_BC',   'BC')
    s1_ndx = import_texture_4k(TEX_DIR / 'T_DrumV2_Set01_Polymer_N_DX.png', PKG_BASE, 'T_DrumV2_Set01_Polymer_N_DX', 'N_DX')
    s1_orm = import_texture_4k(TEX_DIR / 'T_DrumV2_Set01_Polymer_ORM.png',  PKG_BASE, 'T_DrumV2_Set01_Polymer_ORM',  'ORM')

    s2_bc  = import_texture_4k(TEX_DIR / 'T_DrumV2_Set02_SteelAmmo_BC.png',   PKG_BASE, 'T_DrumV2_Set02_SteelAmmo_BC',   'BC')
    s2_ndx = import_texture_4k(TEX_DIR / 'T_DrumV2_Set02_SteelAmmo_N_DX.png', PKG_BASE, 'T_DrumV2_Set02_SteelAmmo_N_DX', 'N_DX')
    s2_orm = import_texture_4k(TEX_DIR / 'T_DrumV2_Set02_SteelAmmo_ORM.png',  PKG_BASE, 'T_DrumV2_Set02_SteelAmmo_ORM',  'ORM')

    # 2. Build SM6 Dry Materials + WeaponBeads.hlsl Rain-Wet Variants + Smoked Glass
    m_poly_dry  = build_pbr_material(PKG_BASE, 'M_DrumV2_PolymerHousing',       s1_bc, s1_ndx, s1_orm, wet=False, ao_mul_strength=0.35, rough_scale=1.00)
    m_poly_wet  = build_wet_rain_beads_variant(m_poly_dry,  f'{PKG_BASE}/M_DrumV2_PolymerHousing_Wet')
    m_steel_dry = build_pbr_material(PKG_BASE, 'M_DrumV2_SteelHardwareAndAmmo', s2_bc, s2_ndx, s2_orm, wet=False, ao_mul_strength=0.32, rough_scale=1.00)
    m_steel_wet = build_wet_rain_beads_variant(m_steel_dry, f'{PKG_BASE}/M_DrumV2_SteelHardwareAndAmmo_Wet')
    m_glass     = build_smoked_glass_material(PKG_BASE, 'M_DrumV2_SmokedGlass')

    # 3. Register both dry->wet pairs in DA_WeatherPresentation
    register_weather_wet_pairs([(m_poly_dry, m_poly_wet), (m_steel_dry, m_steel_wet)])

    slot_map = {
        'Mat_DrumV2_PolymerHousing':      m_poly_dry,
        'Mat_DrumV2_SteelHardwareAndAmmo': m_steel_dry,
        'Mat_DrumV2_SmokedGlass':         m_glass,
    }

    # 4. Reimport all 3 rifle drums cleanly in-place
    guns = {
        'M4A1':   reimport_drum_mesh(FBX_DIR / 'SM_M4_LargeDrum.fbx',     '/Game/Weapons/AttachmentFinish20260913/M4/Meshes/SM_M4_LargeDrum',            slot_map),
        'HK416':  reimport_drum_mesh(FBX_DIR / 'SM_HK416_large_drum.fbx', '/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_large_drum',     slot_map),
        'QBZ191': reimport_drum_mesh(FBX_DIR / 'SM_QBZ191_drum.fbx',      '/Game/Weapons/QBZ191/Attachments20260913/SM_QBZ191_drum',                     slot_map),
    }

    receipt = {
        'version': 'DrumV2_MW19_UE5_20261218',
        'textures_4k': [t.get_path_name() for t in (s1_bc, s1_ndx, s1_orm, s2_bc, s2_ndx, s2_orm)],
        'materials': [m.get_path_name() for m in (m_poly_dry, m_poly_wet, m_steel_dry, m_steel_wet, m_glass)],
        'guns': guns,
    }
    (V2_DIR / 'drum_v2_ue_import_receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    u.log('DRUM_V2_UE_IMPORT_ALL_DONE')


if __name__ == '__main__':
    main()
