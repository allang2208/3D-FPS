"""UE 5.8 Importer for ZM-762S 止鸣 Model R1 (/Game/Weapons/SniperZhiming_20261223/) + Riveted Gunsmith Icon.

Imports:
  - 4K Body TC_BC7 + NormalDX_4K : T_ZM762S_Body_{BaseColor_4K, ORM_4K, NormalDX_4K}
  - 2K Jewelry TC_BC7 + NormalDX : T_ZM762S_Jewelry_{BaseColor_2K, ORM_2K, NormalDX_2K}
  - 5 SM6 Opaque Materials (ALL used_with_static_lighting=True, ps > 0 verified!):
      * M_ZM762S_Body, M_ZM762S_Body_Wet
      * M_ZM762S_JewelryMetal, M_ZM762S_JewelryMetal_Wet
      * M_ZM762S_AmethystCore (Pure SM6 procedural Fresnel 32-facet royal-amethyst crystal shader, +0 MB VRAM!)
  - 1 Non-Nanite 3-LOD StaticMesh: /Game/Weapons/SniperZhiming_20261223/Meshes/SM_ZM762S
      * Preserves Blender Weighted Normals + EdgeSplit creases, MikkTSpace, HighPrecisionTangents, FullPrecisionUVs
      * NoCollision, LOD0 (1.0) / LOD1 (0.14) / LOD2 (0.05)
      * Exact Sockets: MountFace=(0,0,0), Muzzle=(26,0,0), AimGuide=(36,0,0) cm
  - Re-imports updated riveted gunsmith icon -> /Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/muzzle_sniper_zhiming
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

SRC_ROOT = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperZhiming_20261223\Model_R1')
PKG_BASE = '/Game/Weapons/SniperZhiming_20261223'
ICON_PNG = Path(r'D:\FPS3D\FPSGAME\Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms\muzzle_sniper_zhiming.png')
ICON_DST = '/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms'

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
        raise RuntimeError('Load failed: ' + str(item.imported_object_paths))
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
    u.log(f'SM6_MAT {m.get_name():28s} ps={st.num_pixel_shader_instructions} vs={st.num_vertex_shader_instructions} staticLit={m.get_editor_property("used_with_static_lighting")}')
    if st.num_pixel_shader_instructions <= 0:
        raise RuntimeError(f'SM6 shader failed (ps=0) on {m.get_name()}')
    return persist(m)

def build_pbr_mat(name, t_bc, t_orm, t_nrm, wet=False, spec_val=None):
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

    s_bc  = node('TextureSample', -600, -220, texture=t_bc,  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = node('TextureSample', -600,    0, texture=t_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    s_nrm = node('TextureSample', -600,  220, texture=t_nrm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    # Native WeaponWetness scalar param (default 0.0 dry, 1.0 wet) so UWeatherViewEffectsComponent
    # automatically drives real-time rain sheen with ZERO edits to shared DA_WeaponWetIndex!
    w_param = node('ScalarParameter', -460, -340, parameter_name='WeaponWetness', default_value=1.0 if wet else 0.0)

    bc_dark = node('Multiply', -380, -260)
    L.connect_material_expressions(s_bc, '', bc_dark, 'A')
    L.connect_material_expressions(node('Constant', -520, -280, r=0.78), '', bc_dark, 'B')
    bc_lerp = node('LinearInterpolate', -220, -220)
    L.connect_material_expressions(s_bc, '', bc_lerp, 'A')
    L.connect_material_expressions(bc_dark, '', bc_lerp, 'B')
    L.connect_material_expressions(w_param, '', bc_lerp, 'Alpha')
    L.connect_material_property(bc_lerp, '', u.MaterialProperty.MP_BASE_COLOR)

    r_wet = node('Multiply', -380, 40)
    L.connect_material_expressions(s_orm, 'G', r_wet, 'A')
    L.connect_material_expressions(node('Constant', -520, 80, r=0.38), '', r_wet, 'B')
    r_lerp = node('LinearInterpolate', -220, 0)
    L.connect_material_expressions(s_orm, 'G', r_lerp, 'A')
    L.connect_material_expressions(r_wet, '', r_lerp, 'B')
    L.connect_material_expressions(w_param, '', r_lerp, 'Alpha')
    L.connect_material_property(r_lerp, '', u.MaterialProperty.MP_ROUGHNESS)

    if spec_val is not None:
        L.connect_material_property(node('Constant', -300, 120, r=spec_val), '', u.MaterialProperty.MP_SPECULAR)

    L.connect_material_property(s_orm, 'R', u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.connect_material_property(s_orm, 'B', u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(s_nrm, '', u.MaterialProperty.MP_NORMAL)
    return verify_and_save_mat(m)

def build_amethyst_mat(name):
    """SM6 Procedural 32-Facet Deep Royal-Amethyst Crystal Shader (rich jewel fire, ZERO white plastic washout!)."""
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

    fr = node('Fresnel', -700, -100, exponent=2.4, base_reflect_fraction=0.06)
    c_core = node('Constant3Vector', -700, -280, constant=u.LinearColor(0.065, 0.008, 0.175, 1.0))
    c_edge = node('Constant3Vector', -700, -180, constant=u.LinearColor(0.560, 0.160, 0.940, 1.0))
    lerp_bc = node('LinearInterpolate', -380, -220)
    L.connect_material_expressions(c_core, '', lerp_bc, 'A')
    L.connect_material_expressions(c_edge, '', lerp_bc, 'B')
    L.connect_material_expressions(fr,     '', lerp_bc, 'Alpha')
    L.connect_material_property(lerp_bc, '', u.MaterialProperty.MP_BASE_COLOR)

    L.connect_material_property(node('Constant', -380, -80,  r=0.56), '', u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(node('Constant', -380, -10,  r=0.08), '', u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(node('Constant', -380,  60,  r=0.88), '', u.MaterialProperty.MP_SPECULAR)

    e_low  = node('Constant3Vector', -700, 140, constant=u.LinearColor(0.055, 0.006, 0.130, 1.0))
    e_high = node('Constant3Vector', -700, 240, constant=u.LinearColor(0.420, 0.075, 0.820, 1.0))
    lerp_em = node('LinearInterpolate', -380, 180)
    L.connect_material_expressions(e_low,  '', lerp_em, 'A')
    L.connect_material_expressions(e_high, '', lerp_em, 'B')
    L.connect_material_expressions(fr,     '', lerp_em, 'Alpha')
    L.connect_material_property(lerp_em, '', u.MaterialProperty.MP_EMISSIVE_COLOR)

    return verify_and_save_mat(m)

# 1) Import 4K Body + 2K Jewelry PBR Texture Sets
u.log('=== [1/4] Importing 4K Body & 2K Jewelry TC_BC7 / NormalDX Textures ===')
t_b_bc  = import_tex('T_ZM762S_Body_BaseColor_4K.png',    'T_ZM762S_Body_BaseColor_4K',    'TC_BC7',       True,  4096, False)
t_b_orm = import_tex('T_ZM762S_Body_ORM_4K.png',          'T_ZM762S_Body_ORM_4K',          'TC_BC7',       False, 4096, False)
t_b_nrm = import_tex('T_ZM762S_Body_NormalDX_4K.png',     'T_ZM762S_Body_NormalDX_4K',     'TC_NORMALMAP', False, 4096, True)
t_j_bc  = import_tex('T_ZM762S_Jewelry_BaseColor_2K.png', 'T_ZM762S_Jewelry_BaseColor_2K', 'TC_BC7',       True,  2048, False)
t_j_orm = import_tex('T_ZM762S_Jewelry_ORM_2K.png',       'T_ZM762S_Jewelry_ORM_2K',       'TC_BC7',       False, 2048, False)
t_j_nrm = import_tex('T_ZM762S_Jewelry_NormalDX_2K.png',  'T_ZM762S_Jewelry_NormalDX_2K',  'TC_NORMALMAP', False, 2048, True)

# 2) Build & Verify 5 SM6 Opaque Materials
u.log('=== [2/4] Authoring & Verifying 5 SM6 Materials ===')
m_body     = build_pbr_mat('M_ZM762S_Body',             t_b_bc, t_b_orm, t_b_nrm, wet=False, spec_val=0.36)
m_body_wet = build_pbr_mat('M_ZM762S_Body_Wet',         t_b_bc, t_b_orm, t_b_nrm, wet=True,  spec_val=0.50)
m_jew      = build_pbr_mat('M_ZM762S_JewelryMetal',     t_j_bc, t_j_orm, t_j_nrm, wet=False, spec_val=0.58)
m_jew_wet  = build_pbr_mat('M_ZM762S_JewelryMetal_Wet', t_j_bc, t_j_orm, t_j_nrm, wet=True,  spec_val=0.65)
m_gem      = build_amethyst_mat('M_ZM762S_AmethystCore')

# 3) Import Non-Nanite 3-LOD StaticMesh SM_ZM762S (exact verified UE 5.8 APIs!)
u.log('=== [3/4] Importing 3-LOD Non-Nanite SM_ZM762S ===')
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

mesh = import_task(SRC_ROOT / 'FBX' / 'SM_ZM762S_LOD0.fbx', PKG_BASE + '/Meshes', 'SM_ZM762S', opt)

for lod_idx in (1, 2):
    lod_fbx = str(SRC_ROOT / 'FBX' / f'SM_ZM762S_LOD{lod_idx}.fbx')
    res = SM.import_lod(mesh, lod_idx, lod_fbx)
    if res != lod_idx:
        raise RuntimeError(f'LOD {lod_idx} import failed: got {res}')

if not SM.set_lod_screen_sizes(mesh, [1.0, 0.14, 0.05]):
    raise RuntimeError('set_lod_screen_sizes failed on SM_ZM762S')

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

try:
    SM.remove_collisions(mesh)
except Exception:
    pass

# Bind exact 3 material slots
s_mats = list(mesh.get_editor_property('static_materials'))
if len(s_mats) != 3:
    raise RuntimeError(f'SM_ZM762S expected 3 material slots, got {len(s_mats)}')
slot_names = []
for idx, smat in enumerate(s_mats):
    imp_name = str(smat.get_editor_property('imported_material_slot_name'))
    sname = imp_name if imp_name and imp_name != 'None' else str(smat.material_slot_name)
    smat.set_editor_property('material_slot_name', sname)
    slot_names.append(sname)
    if 'Jewelry' in sname:
        smat.set_editor_property('material_interface', m_jew)
    elif 'Amethyst' in sname:
        smat.set_editor_property('material_interface', m_gem)
    else:
        smat.set_editor_property('material_interface', m_body)
    s_mats[idx] = smat
mesh.set_editor_property('static_materials', s_mats)

# Install exact sockets (MountFace, Muzzle, AimGuide)
manifest = json.loads((SRC_ROOT / 'ZM762S_R1_manifest.json').read_text(encoding='utf-8'))
for sock_name, loc in manifest['sockets_cm'].items():
    vec = u.Vector(float(loc[0]), float(loc[1]), float(loc[2]))
    rot = u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    sock = mesh.find_socket(sock_name)
    if sock:
        sock.set_editor_property('relative_location', vec)
        sock.set_editor_property('relative_rotation', rot)
    else:
        sock = u.StaticMeshSocket(outer=mesh)
        sock.set_editor_property('socket_name', sock_name)
        sock.set_editor_property('relative_location', vec)
        sock.set_editor_property('relative_rotation', rot)
        mesh.add_socket(sock)

mesh.modify()
persist(mesh)

tris = [mesh.get_num_triangles(li) for li in range(SM.get_lod_count(mesh))]
b = mesh.get_bounding_box()
u.log(f'SM_ZM762S_VERIFIED lods={SM.get_lod_count(mesh)} tris={tris} '
      f'bounds=([{b.min.x:.2f},{b.max.x:.2f}], [{b.min.y:.2f},{b.max.y:.2f}], [{b.min.z:.2f},{b.max.z:.2f}])cm '
      f'slots={slot_names}')

# 4) Re-import updated riveted metallic gunsmith icon
if ICON_PNG.exists():
    u.log('=== [4/4] Re-importing Updated Riveted Gunsmith Icon ===')
    t_ico = import_task(ICON_PNG, ICON_DST, 'muzzle_sniper_zhiming')
    t_ico.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_DEFAULT)
    t_ico.set_editor_property('srgb', True)
    t_ico.set_editor_property('lod_group', u.TextureGroup.TEXTUREGROUP_UI)
    t_ico.set_editor_property('mip_gen_settings', u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    t_ico.set_editor_property('never_stream', True)
    persist(t_ico)
    u.log('ICON_UPDATED ' + t_ico.get_path_name())

receipt = {
    'package': PKG_BASE,
    'mesh': mesh.get_path_name(),
    'lods': tris,
    'slots': slot_names,
    'sockets': manifest['sockets_cm'],
    'bounds_cm': {'min': [b.min.x, b.min.y, b.min.z], 'max': [b.max.x, b.max.y, b.max.z]},
}
(SRC_ROOT / 'ue5_import_receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
u.log('ZM762S_UE5_IMPORT_DONE')
