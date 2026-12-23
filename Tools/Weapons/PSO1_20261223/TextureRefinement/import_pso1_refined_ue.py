"""Import 4K PBR Refined PSO-1 Materials & Rebuild M_PhysicalScopeLens (Thin-Bezel Wide-FOV + Complete PSO-1 Reticle).
ZERO legacy PSO-1 mesh geometry is modified — only reassigns material slots on:
  - /Game/Weapons/PSO1Russian20260923/AKM/SM_PSO1_AKM        (slot PSO1_AKM_Shell)
  - /Game/Weapons/PSO1Russian20260923/A762/SM_PSO1_A762      (slot PSO1_A762_Shell)
  - /Game/Weapons/PSO1Russian20260923/PKM/SM_PSO1_PKM        (slot PSO1_PKM_Shell)
  - /Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_PSO1   (slot PSO1_PKM_Shell)
  - /Game/Weapons/RSH12/PSO20261004/Meshes/SM_RSH12_PSO1     (slot PSO1_PKM_Shell)
  - /Game/Weapons/SVDDragunov20260922/Accessories20260923/SK_SVD_Modular (slots SM_SVD_ScopeBody_001 & SM_SVD_ScopeMount_001)
Backs up EVERY touched existing .uasset with SHA-256 manifest before modifying!
"""
import hashlib, json, runpy, shutil
from pathlib import Path
import unreal as u

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary

TEX_DIR = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PSO1_20261223\TextureRefinement\Textures')
BAK_DIR = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PSO1_20261223\Backup_BeforeReplace')
BAK_DIR.mkdir(parents=True, exist_ok=True)
CONTENT_ROOT = Path(r'D:\FPS3D\FPSGAME\Content')
BASE = '/Game/Weapons/PSO1Refined_20261223'

sha_manifest_path = BAK_DIR / 'backup_sha256.json'
sha_manifest = json.loads(sha_manifest_path.read_text(encoding='utf-8')) if sha_manifest_path.exists() else {}

def backup_pkg(pkg_path):
    clean = pkg_path.split('.')[0]
    rel = clean.removeprefix('/Game/') + '.uasset'
    src_f = CONTENT_ROOT / rel
    dst_f = BAK_DIR / rel
    if src_f.exists() and not dst_f.exists():
        dst_f.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_f, dst_f)
        sha_manifest[clean] = hashlib.sha256(dst_f.read_bytes()).hexdigest()
        sha_manifest_path.write_text(json.dumps(sha_manifest, indent=2), encoding='utf-8')
        u.log(f'BACKED_UP {clean} sha256={sha_manifest[clean][:16]}...')

def persist(obj):
    if not E.save_loaded_asset(obj, False):
        raise RuntimeError(f'Failed to save {obj.get_path_name()}')
    return obj

# 1) Import 3 x 4K PBR textures (replace_existing=True — never skip!)
tex_objs = {}
for key, is_srgb, is_nrm in [
    ('BaseColor', True,  False),
    ('ORM',       False, False),
    ('NormalDX',  False, True),
]:
    fname = f'T_PSO1_Refined_{key}_4K.png'
    name  = f'T_PSO1_Refined_{key}_4K'
    dest  = BASE + '/Textures'
    task  = u.AssetImportTask()
    task.filename = str(TEX_DIR / fname)
    task.destination_path = dest
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])
    t = u.load_asset(f'{dest}/{name}')
    if not t:
        raise RuntimeError(f'Missing imported texture {dest}/{name}')
    t.set_editor_property('srgb', is_srgb)
    if is_nrm:
        t.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property('flip_green_channel', False)  # Already exact DirectX -Y!
    else:
        t.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_BC7)
    t.set_editor_property('lod_group', u.TextureGroup.TEXTUREGROUP_WEAPON)
    t.set_editor_property('max_texture_size', 4096)
    t.set_editor_property('lod_bias', 0)
    tex_objs[key] = persist(t)
    u.log(f'IMPORTED_TEX {t.get_path_name()}')

# 2) Author SM6 Dry & Wet 4K PBR Materials (used_with_static_lighting=True + used_with_skeletal_mesh=True!)
beads_hlsl = Path(r'D:\FPS3D\FPSGAME\SourceAssets\WeatherNatural20260912\WeaponBeads.hlsl').read_text(encoding='utf-8').replace(
    'return float4(slope,beads,saturate(Wet));',
    'float coverage=saturate(Wet*20.0); return float4(slope*coverage,beads*coverage,saturate(Wet));'
)

def build_pso_mat(name, is_wet=False):
    folder = BASE + '/Materials'
    path = f'{folder}/{name}'
    m = u.load_asset(path) if E.does_asset_exist(path) else A.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    m.set_editor_property('blend_mode', u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property('shading_model', u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property('used_with_static_lighting', True)
    m.set_editor_property('used_with_skeletal_mesh', True)

    uv0 = L.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -760, 0)
    uv0.set_editor_property('coordinate_index', 0)

    def samp(tex, stype, y):
        n = L.create_material_expression(m, u.MaterialExpressionTextureSample, -480, y)
        n.set_editor_property('texture', tex)
        n.set_editor_property('sampler_type', stype)
        L.connect_material_expressions(uv0, '', n, 'UVs')
        return n

    s_bc  = samp(tex_objs['BaseColor'], u.MaterialSamplerType.SAMPLERTYPE_COLOR, -240)
    s_orm = samp(tex_objs['ORM'],       u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, 40)
    s_nrm = samp(tex_objs['NormalDX'],  u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 320)

    if not is_wet:
        L.connect_material_property(s_bc,  'RGB', u.MaterialProperty.MP_BASE_COLOR)
        L.connect_material_property(s_orm, 'R',   u.MaterialProperty.MP_AMBIENT_OCCLUSION)
        L.connect_material_property(s_orm, 'G',   u.MaterialProperty.MP_ROUGHNESS)
        L.connect_material_property(s_orm, 'B',   u.MaterialProperty.MP_METALLIC)
        L.connect_material_property(s_nrm, 'RGB', u.MaterialProperty.MP_NORMAL)
    else:
        def make_custom(code, inputs, out_type, desc, x, y):
            c = L.create_material_expression(m, u.MaterialExpressionCustom, x, y)
            c.set_editor_property('code', code)
            c.set_editor_property('description', desc)
            c.set_editor_property('output_type', out_type)
            pins = []
            for pname in inputs:
                p = u.CustomInput(); p.set_editor_property('input_name', pname); pins.append(p)
            c.set_editor_property('inputs', pins)
            for pname, src in inputs.items():
                node_s, ch_s = src if isinstance(src, tuple) else (src, '')
                L.connect_material_expressions(node_s, ch_s, c, pname)
            return c

        wet_p = L.create_material_expression(m, u.MaterialExpressionScalarParameter, -480, 560)
        wet_p.set_editor_property('parameter_name', 'WeaponWetness')
        wet_p.set_editor_property('default_value', 0.0)
        data = make_custom(beads_hlsl, {'UV': uv0, 'Wet': wet_p}, u.CustomMaterialOutputType.CMOT_FLOAT4, 'WeatherBeads', -200, 520)
        bc_w = make_custom('return Base*(1.0 - Data.a*0.07);', {'Base': (s_bc, 'RGB'), 'Data': data}, u.CustomMaterialOutputType.CMOT_FLOAT3, 'PSO wet color', 60, -200)
        rg_w = make_custom('return lerp(lerp(Base, max(0.10, Base*0.74), Data.a), 0.08, Data.b*0.72);', {'Base': (s_orm, 'G'), 'Data': data}, u.CustomMaterialOutputType.CMOT_FLOAT1, 'PSO wet rough', 60, 40)
        nr_w = make_custom('if(Data.a<0.0001) return Base; return normalize(float3(Base.xy*(1.0-Data.b*0.12)+Data.xy*0.55, Base.z));', {'Base': (s_nrm, 'RGB'), 'Data': data}, u.CustomMaterialOutputType.CMOT_FLOAT3, 'PSO wet normal', 60, 300)
        L.connect_material_property(bc_w,  '', u.MaterialProperty.MP_BASE_COLOR)
        L.connect_material_property(s_orm, 'R', u.MaterialProperty.MP_AMBIENT_OCCLUSION)
        L.connect_material_property(rg_w,  '', u.MaterialProperty.MP_ROUGHNESS)
        L.connect_material_property(s_orm, 'B', u.MaterialProperty.MP_METALLIC)
        L.connect_material_property(nr_w,  '', u.MaterialProperty.MP_NORMAL)

    L.layout_material_expressions(m)
    errs = L.recompile_material(m)
    if errs:
        raise RuntimeError(f'Material compile error {name}: {errs}')
    st = L.get_statistics(m)
    u.log(f'MAT_COMPILED {m.get_path_name()} ps={st.num_pixel_shader_instructions} vs={st.num_vertex_shader_instructions} staticLit={m.get_editor_property("used_with_static_lighting")}')
    if st.num_pixel_shader_instructions <= 0:
        raise RuntimeError(f'Material {name} failed SM6 compile!')
    return persist(m)

m_dry = build_pso_mat('M_PSO1_Refined_Shell', is_wet=False)
m_wet = build_pso_mat('M_PSO1_Refined_Shell_Wet', is_wet=True)

# 3) Reassign ONLY the PSO-1 body/mount shell material slots on all 6 untouched legacy meshes!
sm_targets = [
    ('/Game/Weapons/PSO1Russian20260923/AKM/SM_PSO1_AKM',             ['PSO1_AKM_Shell']),
    ('/Game/Weapons/PSO1Russian20260923/A762/SM_PSO1_A762',           ['PSO1_A762_Shell']),
    ('/Game/Weapons/PSO1Russian20260923/PKM/SM_PSO1_PKM',             ['PSO1_PKM_Shell']),
    ('/Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_PSO1',        ['PSO1_PKM_Shell']),
    ('/Game/Weapons/RSH12/PSO20261004/Meshes/SM_RSH12_PSO1',          ['PSO1_PKM_Shell']),
]
for mp, slot_names in sm_targets:
    backup_pkg(mp)
    sm = u.load_asset(mp)
    if not sm:
        raise RuntimeError(f'Missing mesh {mp}')
    mats = list(sm.static_materials)
    changed = 0
    for i, s in enumerate(mats):
        if str(s.material_slot_name) in slot_names:
            s.material_interface = m_dry
            mats[i] = s
            changed += 1
    if changed == 0:
        raise RuntimeError(f'No matching shell slot {slot_names} on {mp}')
    sm.set_editor_property('static_materials', mats)
    persist(sm)
    u.log(f'REASSIGNED_SM {mp} slots={changed}')

# SVD factory PSO-1 body & mount slots on untouched SK_SVD_Modular!
svd_path = '/Game/Weapons/SVDDragunov20260922/Accessories20260923/SK_SVD_Modular'
backup_pkg(svd_path)
sk_svd = u.load_asset(svd_path)
if sk_svd:
    smats = list(sk_svd.materials)
    chg = 0
    for i, s in enumerate(smats):
        if str(s.material_slot_name) in ('SM_SVD_ScopeBody_001', 'SM_SVD_ScopeMount_001'):
            s.material_interface = m_dry
            smats[i] = s
            chg += 1
    sk_svd.set_editor_property('materials', smats)
    persist(sk_svd)
    u.log(f'REASSIGNED_SK {svd_path} slots={chg}')

# 4) Register dry->wet pair in BOTH DA_PSO1_WetMaterials & DA_SVD_AttachmentWetMaterials!
for da_path in (
    '/Game/Weapons/PSO1Russian20260923/DA_PSO1_WetMaterials',
    '/Game/Weapons/SVDDragunov20260922/Accessories20260923/DA_SVD_AttachmentWetMaterials',
):
    backup_pkg(da_path)
    da = u.load_asset(da_path)
    if da:
        wm = dict(da.get_editor_property('wet_materials'))
        wm[m_dry.get_path_name()] = m_wet
        da.set_editor_property('wet_materials', wm)
        persist(da)
        u.log(f'UPDATED_WET_DA {da_path} entries={len(wm)}')

# 5) Rebuild M_PhysicalScopeLens (Rear-only Thin-Bezel WPO + Authentic Complete Russian PSO-1 Reticle!)
lens_path = '/Game/Weapons/SharedPhysicalOptics20261030/M_PhysicalScopeLens'
backup_pkg(lens_path)
lens_mat = u.load_asset(lens_path)
spo_dir = Path(r'D:\FPS3D\FPSGAME\SourceAssets\SharedPhysicalOptics20261030')
glass_mod = runpy.run_path(str(spo_dir / 'late_glass.py'))
glass_mod['set_picture_shader'](lens_mat, (spo_dir / 'lens.hlsl').read_text(encoding='utf-8'))
glass_mod['configure_late_glass'](lens_mat)
L.set_base_material_usage(lens_mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH, True)
L.set_base_material_usage(lens_mat, u.MaterialUsage.MATUSAGE_MORPH_TARGETS, True)
errs = L.recompile_material(lens_mat)
if errs:
    raise RuntimeError(f'M_PhysicalScopeLens compile failed: {errs}')
st = L.get_statistics(lens_mat)
u.log(f'M_PhysicalScopeLens_REBUILT ps={st.num_pixel_shader_instructions} vs={st.num_vertex_shader_instructions}')
if st.num_pixel_shader_instructions <= 0:
    raise RuntimeError('M_PhysicalScopeLens compiled 0 instructions!')
persist(lens_mat)
u.log('PSO1_REFINED_UE_IMPORT_DONE')
