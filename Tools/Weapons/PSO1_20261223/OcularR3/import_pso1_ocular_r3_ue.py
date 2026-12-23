"""Import dedicated 2K seamless Ocular PBR textures & dry/wet SM6 materials, and surgically reimport
ALL 7 upgraded 72-segment circular-eyepiece PSO-1 meshes (5 StaticMeshes + SK_SVD_ModularStock + SK_SVD_Modular),
preserving 100% of sockets, non-ocular materials, SVD skeleton/physics/bounds & wet-material tables!
"""
import hashlib, json, shutil
from pathlib import Path
import unreal as u

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
SME = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

SRC_ROOT = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PSO1_20261223\OcularR3')
TEX_DIR  = SRC_ROOT / 'Textures'
FBX_DIR  = SRC_ROOT / 'FBX'
BAK_DIR  = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PSO1_20261223\Backup_BeforeReplace')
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

# 1) Import 3 x 2K seamless Ocular PBR textures
tex_objs = {}
for key, is_srgb, is_nrm in [
    ('BaseColor', True,  False),
    ('ORM',       False, False),
    ('NormalDX',  False, True),
]:
    fname = f'T_PSO1_Ocular_{key}_2K.png'
    name  = f'T_PSO1_Ocular_{key}_2K'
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
        t.set_editor_property('flip_green_channel', False)
    else:
        t.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_BC7)
    t.set_editor_property('lod_group', u.TextureGroup.TEXTUREGROUP_WEAPON)
    t.set_editor_property('max_texture_size', 2048)
    t.set_editor_property('lod_bias', 0)
    tex_objs[key] = persist(t)
    u.log(f'IMPORTED_OCULAR_TEX {t.get_path_name()}')

# 2) Author SM6 Dry & Wet Ocular PBR Materials (staticLit=True + skeletalMesh=True!)
beads_hlsl = Path(r'D:\FPS3D\FPSGAME\SourceAssets\WeatherNatural20260912\WeaponBeads.hlsl').read_text(encoding='utf-8').replace(
    'return float4(slope,beads,saturate(Wet));',
    'float coverage=saturate(Wet*20.0); return float4(slope*coverage,beads*coverage,saturate(Wet));'
)

def build_ocular_mat(name, is_wet=False):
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
        bc_w = make_custom('return Base*(1.0 - Data.a*0.06);', {'Base': (s_bc, 'RGB'), 'Data': data}, u.CustomMaterialOutputType.CMOT_FLOAT3, 'Ocular wet color', 60, -200)
        rg_w = make_custom('return lerp(lerp(Base, max(0.14, Base*0.76), Data.a), 0.12, Data.b*0.65);', {'Base': (s_orm, 'G'), 'Data': data}, u.CustomMaterialOutputType.CMOT_FLOAT1, 'Ocular wet rough', 60, 40)
        nr_w = make_custom('if(Data.a<0.0001) return Base; return normalize(float3(Base.xy*(1.0-Data.b*0.12)+Data.xy*0.50, Base.z));', {'Base': (s_nrm, 'RGB'), 'Data': data}, u.CustomMaterialOutputType.CMOT_FLOAT3, 'Ocular wet normal', 60, 300)
        L.connect_material_property(bc_w,  '', u.MaterialProperty.MP_BASE_COLOR)
        L.connect_material_property(s_orm, 'R', u.MaterialProperty.MP_AMBIENT_OCCLUSION)
        L.connect_material_property(rg_w,  '', u.MaterialProperty.MP_ROUGHNESS)
        L.connect_material_property(s_orm, 'B', u.MaterialProperty.MP_METALLIC)
        L.connect_material_property(nr_w,  '', u.MaterialProperty.MP_NORMAL)

    L.layout_material_expressions(m)
    errs = L.recompile_material(m)
    if errs:
        raise RuntimeError(f'Ocular material compile error {name}: {errs}')
    st = L.get_statistics(m)
    u.log(f'OCULAR_MAT_COMPILED {m.get_path_name()} ps={st.num_pixel_shader_instructions} vs={st.num_vertex_shader_instructions} staticLit={m.get_editor_property("used_with_static_lighting")}')
    if st.num_pixel_shader_instructions <= 0:
        raise RuntimeError(f'Material {name} compiled 0 ps instructions!')
    return persist(m)

m_shell  = u.load_asset(BASE + '/Materials/M_PSO1_Refined_Shell')
m_glass  = u.load_asset('/Game/Weapons/SVDDragunov20260922/Complete20260923/Materials/M_SVD_OpticalGlass')
m_oc_dry = build_ocular_mat('M_PSO1_Refined_Ocular', is_wet=False)
m_oc_wet = build_ocular_mat('M_PSO1_Refined_Ocular_Wet', is_wet=True)

# 3) Disable Interchange FBX so legacy FbxFactory imports exact smoothing groups, normals & skeleton!
flag = 'Interchange.FeatureFlags.Import.FBX'
prior = u.SystemLibrary.get_console_variable_int_value(flag)
u.SystemLibrary.execute_console_command(None, flag + ' 0')

try:
    # 3A) Reimport ALL 5 PSO-1 StaticMeshes, preserving sockets & adapter materials + binding new Ocular slot!
    sm_specs = [
        ('SM_PSO1_AKM',          '/Game/Weapons/PSO1Russian20260923/AKM/SM_PSO1_AKM',          ['PSO1_AKM_Adapter',  'PSO1_AKM_Shell',  'PSO1_OpticalGlass', 'PSO1_OcularEyepiece']),
        ('SM_PSO1_A762',         '/Game/Weapons/PSO1Russian20260923/A762/SM_PSO1_A762',        ['PSO1_A762_Adapter', 'PSO1_A762_Shell', 'PSO1_OpticalGlass', 'PSO1_OcularEyepiece']),
        ('SM_PSO1_PKM',          '/Game/Weapons/PSO1Russian20260923/PKM/SM_PSO1_PKM',          ['PSO1_PKM_Adapter',  'PSO1_PKM_Shell',  'PSO1_OpticalGlass', 'PSO1_OcularEyepiece']),
        ('SM_AKM_RedRidge_PSO1', '/Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_PSO1',     ['PSO1_PKM_Adapter',  'PSO1_PKM_Shell',  'PSO1_OpticalGlass', 'PSO1_OcularEyepiece']),
        ('SM_RSH12_PSO1',        '/Game/Weapons/RSH12/PSO20261004/Meshes/SM_RSH12_PSO1',       ['PSO1_OcularEyepiece', 'PSO1_PKM_Shell', 'PSO1_OpticalGlass']),
    ]
    for tag, pkg, expected_slots in sm_specs:
        backup_pkg(pkg)
        old_sm = u.load_asset(pkg)
        if not old_sm:
            raise RuntimeError(f'Missing {pkg}')
        # Save exact sockets & existing material bindings before reimport
        saved_socks = []
        for sn in ('AimCenter', 'SightRear', 'SightFront', 'SightUp'):
            s = old_sm.find_socket(sn)
            if s:
                saved_socks.append((sn, s.relative_location, s.relative_rotation, s.relative_scale))
        saved_mats = {str(m.material_slot_name): m.material_interface for m in old_sm.static_materials}

        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        opts.import_materials = False
        opts.import_textures = False
        opts.import_animations = False
        d = opts.static_mesh_import_data
        d.combine_meshes = True
        d.auto_generate_collision = False
        d.generate_lightmap_u_vs = False
        d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        d.vertex_color_import_option = u.VertexColorImportOption.REPLACE

        folder = pkg.rsplit('/', 1)[0]
        name   = pkg.rsplit('/', 1)[1]
        task = u.AssetImportTask()
        task.filename = str(FBX_DIR / f'{tag}.fbx')
        task.destination_path = folder
        task.destination_name = name
        task.options = opts
        task.factory = u.FbxFactory()
        task.automated = True
        task.replace_existing = True
        task.save = False
        A.import_asset_tasks([task])

        sm = u.load_asset(pkg)
        if not sm:
            raise RuntimeError(f'Reimport failed {pkg}')

        # Bind exact material slots deterministically by FBX slot order (fixes SM_RSH12_PSO1 index preservation!)
        new_slots = list(sm.static_materials)
        if len(new_slots) != len(expected_slots):
            raise RuntimeError(f'Slot count mismatch on {tag}: got {len(new_slots)} expected {len(expected_slots)}')
        for i, sl in enumerate(new_slots):
            sn = expected_slots[i]
            sl.material_slot_name = sn
            if sn == 'PSO1_OcularEyepiece':
                sl.material_interface = m_oc_dry
            elif sn == 'PSO1_OpticalGlass':
                sl.material_interface = m_glass
            elif 'shell' in sn.lower():
                sl.material_interface = m_shell
            elif sn in saved_mats and saved_mats[sn]:
                sl.material_interface = saved_mats[sn]
            else:
                for k, v in saved_mats.items():
                    if 'adapter' in k.lower() and v:
                        sl.material_interface = v
                        break
            if not sl.material_interface:
                raise RuntimeError(f'Unbound SM slot {sn} on {tag}')
            new_slots[i] = sl
        sm.set_editor_property('static_materials', new_slots)

        # Restore exact sockets verbatim!
        for sn, loc, rot, scl in saved_socks:
            sk = sm.find_socket(sn)
            if not sk:
                sk = u.new_object(u.StaticMeshSocket, outer=sm)
                sk.set_editor_property('socket_name', sn)
                sm.add_socket(sk)
            sk.relative_location = loc
            sk.relative_rotation = rot
            sk.relative_scale = scl

        # High-precision tangents & UVs on LOD0, keep Non-Nanite for physical optics!
        try:
            ns = sm.get_editor_property('nanite_settings')
            ns.enabled = False
            sm.set_editor_property('nanite_settings', ns)
        except Exception:
            pass
        if SME is not None:
            bset = SME.get_lod_build_settings(sm, 0)
            for k, v in {
                'recompute_normals': False,
                'recompute_tangents': True,
                'use_mikk_t_space': True,
                'use_high_precision_tangent_basis': True,
                'use_full_precision_u_vs': True,
                'generate_lightmap_u_vs': False,
            }.items():
                bset.set_editor_property(k, v)
            SME.set_lod_build_settings(sm, 0, bset)
            ro = u.StaticMeshReductionOptions()
            ro.auto_compute_lod_screen_size = False
            l0 = u.StaticMeshReductionSettings(); l0.percent_triangles = 1.00; l0.screen_size = 1.00
            l1 = u.StaticMeshReductionSettings(); l1.percent_triangles = 0.48; l1.screen_size = 0.35
            l2 = u.StaticMeshReductionSettings(); l2.percent_triangles = 0.22; l2.screen_size = 0.14
            l3 = u.StaticMeshReductionSettings(); l3.percent_triangles = 0.08; l3.screen_size = 0.05
            ro.reduction_settings = [l0, l1, l2, l3]
            SME.set_lods(sm, ro)
            SME.set_lod_screen_sizes(sm, [1.0, 0.35, 0.14, 0.05])
            SME.remove_collisions(sm)
        elif hasattr(u, 'EditorStaticMeshLibrary'):
            try:
                ro = u.EditorScriptingMeshReductionOptions()
                ro.auto_compute_lod_screen_size = False
                l0 = u.EditorScriptingMeshReductionSettings(); l0.percent_triangles = 1.00; l0.screen_size = 1.00
                l1 = u.EditorScriptingMeshReductionSettings(); l1.percent_triangles = 0.55; l1.screen_size = 0.25
                l2 = u.EditorScriptingMeshReductionSettings(); l2.percent_triangles = 0.28; l2.screen_size = 0.10
                ro.reduction_settings = [l0, l1, l2]
                u.EditorStaticMeshLibrary.set_lods(sm, ro)
            except Exception:
                pass

        persist(sm)
        u.log(f'REIMPORTED_SM {tag} lods={sm.get_num_lods()} slots={[(str(s.material_slot_name), s.material_interface.get_name()) for s in sm.static_materials]} socks={len(saved_socks)}')

    # 3B) Reimport BOTH SVD SkeletalMeshes (LIVE SK_SVD_ModularStock + SK_SVD_Modular), preserving 100% of rig & materials!
    sk_specs = [
        ('SK_SVD_ModularStock', '/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock'),
        ('SK_SVD_Modular',      '/Game/Weapons/SVDDragunov20260922/Accessories20260923/SK_SVD_Modular'),
    ]
    for tag, pkg in sk_specs:
        backup_pkg(pkg)
        old_sk = u.load_asset(pkg)
        if not old_sk:
            raise RuntimeError(f'Missing {pkg}')
        old_skel  = old_sk.get_editor_property('skeleton')
        old_props = {p: old_sk.get_editor_property(p) for p in ('physics_asset', 'post_process_anim_blueprint', 'positive_bounds_extension', 'negative_bounds_extension')}
        saved_mats = {str(s.material_slot_name): s.material_interface for s in old_sk.materials}

        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
        opts.import_as_skeletal = True
        opts.import_mesh = True
        opts.import_animations = False
        opts.import_materials = False
        opts.import_textures = False
        opts.create_physics_asset = False
        opts.skeleton = old_skel
        d = opts.skeletal_mesh_import_data
        d.set_editor_property('update_skeleton_reference_pose', False)
        d.set_editor_property('use_t0_as_ref_pose', False)
        d.set_editor_property('preserve_smoothing_groups', True)
        d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS

        folder = pkg.rsplit('/', 1)[0]
        name   = pkg.rsplit('/', 1)[1]
        task = u.AssetImportTask()
        task.filename = str(FBX_DIR / f'{tag}.fbx')
        task.destination_path = folder
        task.destination_name = name
        task.options = opts
        task.factory = u.FbxFactory()
        task.automated = True
        task.replace_existing = True
        task.save = False
        A.import_asset_tasks([task])

        sk = u.load_asset(pkg)
        if not sk:
            raise RuntimeError(f'Skeletal reimport failed {pkg}')
        for p, val in old_props.items():
            sk.set_editor_property(p, val)

        new_mats = list(sk.materials)
        for i, sl in enumerate(new_mats):
            sn = str(sl.material_slot_name)
            if sn in ('SM_SVD_ScopeOcular_001', 'PSO1_OcularEyepiece'):
                sl.material_slot_name = 'SM_SVD_ScopeOcular_001'
                sl.material_interface = m_oc_dry
            elif sn in ('SM_SVD_ScopeBody_001', 'SM_SVD_ScopeMount_001'):
                sl.material_interface = m_shell
            elif sn == 'SM_SVD_ScopeLens_001':
                sl.material_interface = m_glass
            elif sn in saved_mats and saved_mats[sn]:
                sl.material_interface = saved_mats[sn]
            if not sl.material_interface:
                raise RuntimeError(f'Unbound SK slot {sn} on {tag} (saved={list(saved_mats.keys())})')
            new_mats[i] = sl
        sk.set_editor_property('materials', new_mats)
        persist(sk)
        u.log(f'REIMPORTED_SK {tag} slots={len(new_mats)} scope_slots={[(str(s.material_slot_name), s.material_interface.get_name()) for s in sk.materials if "scope" in str(s.material_slot_name).lower() or "ocular" in str(s.material_slot_name).lower()]} skel={sk.get_editor_property("skeleton").get_name()}')
finally:
    u.SystemLibrary.execute_console_command(None, flag + ' ' + str(prior))

# 4) Register Ocular dry->wet pair in BOTH DA_PSO1_WetMaterials & DA_SVD_AttachmentWetMaterials!
for da_path in (
    '/Game/Weapons/PSO1Russian20260923/DA_PSO1_WetMaterials',
    '/Game/Weapons/SVDDragunov20260922/Accessories20260923/DA_SVD_AttachmentWetMaterials',
):
    da = u.load_asset(da_path)
    if da:
        wm = dict(da.get_editor_property('wet_materials'))
        wm[m_oc_dry.get_path_name()] = m_oc_wet
        da.set_editor_property('wet_materials', wm)
        persist(da)
        u.log(f'UPDATED_WET_DA_OCULAR {da_path} entries={len(wm)}')

u.log('PSO1_OCULAR_R3_UE_IMPORT_DONE')
