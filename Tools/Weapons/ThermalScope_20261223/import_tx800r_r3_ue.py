"""UE 5.8 Game R3+ Importer for TX-800R Model R3 AAA Precision Thermal Scope (/Game/Weapons/ThermalScope_20261223/).
Upgrades /Game/Weapons/ThermalScope_20261223/ with:
  - Dual-4K TC_BC7 PBR Texture Sets (ZERO DXT1 color-crush!):
      * Housing:  T_TX800R_Housing_{BaseColor_4K (BC7), ORM_4K (Masks), NormalDX_4K (NormalMap)}
      * Controls: T_TX800R_Controls_{BaseColor_4K (BC7), ORM_4K (Masks), NormalDX_4K (NormalMap), Emissive_1K}
  - 6 SM6 Opaque Materials (all used_with_static_lighting=True):
      * M_TX800R_Housing, M_TX800R_Housing_Wet, M_TX800R_Controls, M_TX800R_Controls_Wet,
        M_TX800R_GermaniumIR, M_TX800R_DisplayOff
  - 5 Active Long-Gun 3-LOD StaticMeshes (SM_TX800R_{Picatinny,Selector,HK416,M16,ASH12}):
      * Preserves exact custom weighted split normals (recompute_normals=False, use_mikk_t_space=True,
        use_high_precision_tangent_basis=True, use_full_precision_u_vs=True) -> ZERO pillow shading!
      * Exact 4-slot body binding (TX800R_Housing, TX800R_Controls, TX800R_GermaniumLens, Thermal_Display)
        and 1-slot selector binding (TX800R_Controls)
      * Exact 6 ballistic/animation sockets verified post-author!
"""
from pathlib import Path
import json
import unreal as u

A  = u.AssetToolsHelpers.get_asset_tools()
E  = u.EditorAssetLibrary
L  = u.MaterialEditingLibrary
SM = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.Texture 0')

SRC_ROOT = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ThermalScope_20261223\Model_R3')
PKG_BASE = '/Game/Weapons/ThermalScope_20261223'

def persist(obj):
    if not E.save_loaded_asset(obj, False):
        raise RuntimeError('Save failed: ' + obj.get_path_name())
    return obj

def import_task(fn, dst_path, dst_name, opt=None):
    item = u.AssetImportTask()
    item.filename = str(fn)
    item.destination_name = dst_name
    item.destination_path = dst_path
    item.automated = True
    item.replace_existing = True
    item.replace_existing_settings = True
    item.save = False
    if opt:
        item.options = opt
        item.factory = u.FbxFactory()
    A.import_asset_tasks([item])
    if not item.imported_object_paths:
        raise RuntimeError('Import failed: ' + str(fn))
    o = u.load_asset(dst_path + '/' + dst_name)
    if not o:
        raise RuntimeError('Load failed after import: ' + str(item.imported_object_paths))
    return o

def import_tex(fname, dst_name, comp_key, srgb, max_size, is_normal=False):
    t = import_task(SRC_ROOT / 'Textures' / fname, PKG_BASE + '/Textures', dst_name)
    t.set_editor_property('compression_settings', getattr(u.TextureCompressionSettings, comp_key))
    t.set_editor_property('srgb', srgb)
    t.set_editor_property('lod_group', getattr(u.TextureGroup, 'TEXTUREGROUP_WEAPON_NORMAL_MAP' if is_normal else 'TEXTUREGROUP_WEAPON'))
    t.set_editor_property('max_texture_size', max_size)
    t.set_editor_property('lod_bias', 0)
    t.set_editor_property('never_stream', False)
    if is_normal:
        t.set_editor_property('flip_green_channel', False)
    return persist(t)

def create_or_load_mat(name):
    folder = PKG_BASE + '/Materials'
    path = folder + '/' + name
    m = E.load_asset(path) if E.does_asset_exist(path) else A.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    return m

def verify_and_save_mat(m):
    L.layout_material_expressions(m)
    errs = L.recompile_material(m)
    if errs:
        raise RuntimeError(f'Material compile error {m.get_name()}: {errs}')
    st = L.get_statistics(m)
    u.log(f'SM6_MAT {m.get_name():24s} ps={st.num_pixel_shader_instructions} vs={st.num_vertex_shader_instructions} staticLit={m.get_editor_property("used_with_static_lighting")}')
    if st.num_pixel_shader_instructions <= 0:
        raise RuntimeError(f'SM6 shader failed (ps=0) on {m.get_name()}')
    return persist(m)

def build_pbr_mat(name, t_bc, t_orm, t_nrm, t_emi=None, wet=False):
    m = create_or_load_mat(name)
    m.set_editor_property('blend_mode', u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property('shading_model', u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property('two_sided', False)
    m.set_editor_property('used_with_static_lighting', True)

    def node(kind, x=-400, y=0, **kw):
        n = L.create_material_expression(m, getattr(u, 'MaterialExpression' + kind), x, y)
        for k, v in kw.items():
            n.set_editor_property(k, v)
        return n

    s_bc  = node('TextureSample', -600, -240, texture=t_bc,  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = node('TextureSample', -600,    0, texture=t_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    s_nrm = node('TextureSample', -600,  240, texture=t_nrm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    if wet:
        bc_mul = node('Multiply', -300, -240)
        L.connect_material_expressions(s_bc, '', bc_mul, 'A')
        L.connect_material_expressions(node('Constant', -460, -180, r=0.82), '', bc_mul, 'B')
        L.connect_material_property(bc_mul, '', u.MaterialProperty.MP_BASE_COLOR)
        r_mul = node('Multiply', -300, 0)
        L.connect_material_expressions(s_orm, 'G', r_mul, 'A')
        L.connect_material_expressions(node('Constant', -460, 60, r=0.44), '', r_mul, 'B')
        L.connect_material_property(r_mul, '', u.MaterialProperty.MP_ROUGHNESS)
    else:
        L.connect_material_property(s_bc, '', u.MaterialProperty.MP_BASE_COLOR)
        L.connect_material_property(s_orm, 'G', u.MaterialProperty.MP_ROUGHNESS)

    L.connect_material_property(s_orm, 'R', u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.connect_material_property(s_orm, 'B', u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(s_nrm, '', u.MaterialProperty.MP_NORMAL)

    if t_emi is not None:
        s_emi = node('TextureSample', -600, 460, texture=t_emi, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
        e_mul = node('Multiply', -300, 460)
        L.connect_material_expressions(s_emi, '', e_mul, 'A')
        L.connect_material_expressions(node('Constant', -460, 520, r=6.0), '', e_mul, 'B')
        L.connect_material_property(e_mul, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
    return verify_and_save_mat(m)

# 1) IMPORT DUAL-4K TC_BC7 PBR TEXTURES & BUILD MATERIALS
u.log('=== [1/2] IMPORTING TX-800R MODEL R3 DUAL-4K TC_BC7 TEXTURES & MATERIALS ===')
h_bc  = import_tex('T_TX800R_Housing_BaseColor_4K.png',  'T_TX800R_Housing_BaseColor_4K',  'TC_BC7',       True,  4096, False)
h_orm = import_tex('T_TX800R_Housing_ORM_4K.png',        'T_TX800R_Housing_ORM_4K',        'TC_BC7',       False, 2048, False)
h_nrm = import_tex('T_TX800R_Housing_NormalDX_4K.png',   'T_TX800R_Housing_NormalDX_4K',   'TC_NORMALMAP', False, 4096, True)

c_bc  = import_tex('T_TX800R_Controls_BaseColor_4K.png', 'T_TX800R_Controls_BaseColor_4K', 'TC_BC7',       True,  4096, False)
c_orm = import_tex('T_TX800R_Controls_ORM_4K.png',       'T_TX800R_Controls_ORM_4K',       'TC_BC7',       False, 2048, False)
c_nrm = import_tex('T_TX800R_Controls_NormalDX_4K.png',  'T_TX800R_Controls_NormalDX_4K',  'TC_NORMALMAP', False, 4096, True)
c_emi = import_tex('T_TX800R_Controls_Emissive_1K.png',  'T_TX800R_Controls_Emissive_1K',  'TC_DEFAULT',   True,  1024, False)

m_house     = build_pbr_mat('M_TX800R_Housing',      h_bc, h_orm, h_nrm, None,  wet=False)
m_house_wet = build_pbr_mat('M_TX800R_Housing_Wet',  h_bc, h_orm, h_nrm, None,  wet=True)
m_ctrl      = build_pbr_mat('M_TX800R_Controls',     c_bc, c_orm, c_nrm, c_emi, wet=False)
m_ctrl_wet  = build_pbr_mat('M_TX800R_Controls_Wet', c_bc, c_orm, c_nrm, c_emi, wet=True)
m_ge        = u.load_asset(PKG_BASE + '/Materials/M_TX800R_GermaniumIR')
m_disp      = u.load_asset(PKG_BASE + '/Materials/M_TX800R_DisplayOff')
if not m_ge or not m_disp:
    raise RuntimeError('Missing M_TX800R_GermaniumIR or M_TX800R_DisplayOff!')

# 2) IMPORT ALL 5 LONG-GUN 3-LOD STATIC MESHES WITH HIGH-PRECISION NORMALS & FULL-PRECISION UVs!
u.log('=== [2/2] IMPORTING 5 TX-800R MODEL R3 3-LOD STATIC MESHES ===')
manifest = json.loads((SRC_ROOT / 'TX800R_R3_manifest.json').read_text(encoding='utf-8'))

for key, row in manifest['variants'].items():
    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_mesh = True
    opt.import_as_skeletal = False
    opt.import_materials = False
    opt.import_textures = False
    opt.import_animations = False
    opt.override_full_name = True
    d = opt.static_mesh_import_data
    d.combine_meshes = True
    d.auto_generate_collision = False
    d.remove_degenerates = False
    d.generate_lightmap_u_vs = False
    d.build_nanite = False
    d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    fbx_paths = [SRC_ROOT / f['file'] for f in row['files']]
    asset_name = f'SM_TX800R_{key}'
    mesh = import_task(fbx_paths[0], PKG_BASE + '/Meshes', asset_name, opt)
    for j, p in enumerate(fbx_paths[1:], 1):
        if SM.import_lod(mesh, j, str(p)) != j:
            raise RuntimeError(f'LOD {j} import failed: {p}')
    if not SM.set_lod_screen_sizes(mesh, [1.0, 0.072, 0.032]):
        raise RuntimeError('LOD screen sizes failed: ' + asset_name)

    # Enforce high-precision tangent basis + full-precision UVs + preserve exact Blender Weighted Normals!
    for lod_i in range(SM.get_lod_count(mesh)):
        bset = SM.get_lod_build_settings(mesh, lod_i)
        for pk, pv in {
            'recompute_normals': False,
            'recompute_tangents': True,
            'use_mikk_t_space': True,
            'use_high_precision_tangent_basis': True,
            'use_full_precision_u_vs': True,
            'generate_lightmap_u_vs': False,
        }.items():
            bset.set_editor_property(pk, pv)
        SM.set_lod_build_settings(mesh, lod_i, bset)

    s_mats = list(mesh.get_editor_property('static_materials'))
    expected_n = 1 if row['is_selector'] else 4
    if len(s_mats) != expected_n:
        raise RuntimeError(f'{asset_name}: expected {expected_n} slots, got {len(s_mats)}')
    slot_names = []
    for idx, smat in enumerate(s_mats):
        # Use imported_material_slot_name from the fresh R3 FBX (overrides stale R2 'TX800R_Body' slot name!)
        imp_name = str(smat.get_editor_property('imported_material_slot_name'))
        sname = imp_name if imp_name and imp_name != 'None' else str(smat.material_slot_name)
        smat.set_editor_property('material_slot_name', sname)
        slot_names.append(sname)
        if 'Thermal_Display' in sname:
            smat.set_editor_property('material_interface', m_disp)
        elif 'Germanium' in sname:
            smat.set_editor_property('material_interface', m_ge)
        elif 'TX800R_Housing' in sname:
            smat.set_editor_property('material_interface', m_house)
        elif 'TX800R_Controls' in sname:
            smat.set_editor_property('material_interface', m_ctrl)
        else:
            raise RuntimeError(f'Unexpected slot {sname} (imp={imp_name}) on {asset_name}')
        s_mats[idx] = smat
    mesh.set_editor_property('static_materials', s_mats)

    if not row['is_selector'] and 'Thermal_Display' not in slot_names:
        raise RuntimeError(f'Missing Thermal_Display on {asset_name}: {slot_names}')

    for sock_name, sdata in row['sockets_ue'].items():
        loc = sdata['loc']; rot = sdata['rot']
        vec = u.Vector(float(loc[0]), float(loc[1]), float(loc[2]))
        r_obj = u.Rotator(pitch=float(rot[0]), yaw=float(rot[1]), roll=float(rot[2]))
        sock = mesh.find_socket(sock_name)
        if sock:
            sock.set_editor_property('relative_location', vec)
            sock.set_editor_property('relative_rotation', r_obj)
        else:
            sock = u.StaticMeshSocket(outer=mesh)
            sock.set_editor_property('socket_name', sock_name)
            sock.set_editor_property('relative_location', vec)
            sock.set_editor_property('relative_rotation', r_obj)
            mesh.add_socket(sock)

    if not row['is_selector']:
        for req_s in ('Mount', 'SightRear', 'SightFront', 'SightUp', 'DisplayCenter', 'ZoomPivot'):
            if not mesh.find_socket(req_s):
                raise RuntimeError(f'Socket {req_s} missing on {asset_name}')

    if SM.get_simple_collision_count(mesh) or SM.get_convex_collision_count(mesh):
        SM.remove_collisions(mesh)

    mesh.modify()
    persist(mesh)
    bb = mesh.get_bounding_box(); sz = bb.max - bb.min
    u.log(f'IMPORTED_TX800R_R3 {PKG_BASE}/Meshes/{asset_name:20s} lods={SM.get_lod_count(mesh)} size_cm=({sz.x:.2f},{sz.y:.2f},{sz.z:.2f}) slots={slot_names}')
    if key == 'Picatinny' and not (9.0 <= sz.x <= 11.0 and 5.5 <= sz.y <= 7.2 and 6.0 <= sz.z <= 7.2):
        raise RuntimeError(f'SCALE_ASSERT_FAILED on {asset_name}: size_cm=({sz.x:.3f},{sz.y:.3f},{sz.z:.3f})')
    if key == 'Selector' and not (1.8 <= sz.x <= 2.4 and 0.4 <= sz.y <= 0.9 and 1.8 <= sz.z <= 2.4):
        raise RuntimeError(f'SCALE_ASSERT_FAILED on {asset_name}: size_cm=({sz.x:.3f},{sz.y:.3f},{sz.z:.3f})')

u.log('TX800R_MODEL_R3_UE_IMPORT_COMPLETE')
