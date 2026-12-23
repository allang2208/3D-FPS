"""UE 5.8 Importer for EOTech 552 R1 (/Game/Weapons/EOTech552_20261223/).
Imports:
  - 4K TC_BC7 Body PBR: T_EOTH_Body_{BaseColor_4K, ORM_4K, NormalDX_4K}
  - 2K TC_BC7 Mount/Hardware PBR: T_EOTH_Mount_{BaseColor_2K, ORM_2K, NormalDX_2K}
  - 4 SM6 Opaque Materials (all used_with_static_lighting=True):
      * M_EOTH_Body, M_EOTH_Body_Wet, M_EOTH_Mount, M_EOTH_Mount_Wet
  - 5 Active 3-LOD Non-Nanite StaticMeshes (NoCollision, exact HP split normals & full-precision UVs):
      * SM_EOTH_Picatinny, SM_EOTH_HK416, SM_EOTH_M16A2, SM_EOTH_ASH12, SM_EOTH_RSH12
  - Preserves exact optical glass/reticle materials (M_EOTH_ClearGlass / M_EOTH_ClearReticle / MI_RSH12_CompactInner)
  - Writes exact SightRear / SightFront / SightUp / AimCenter sockets from EOTH_R1_manifest.json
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

SRC_ROOT = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\EOTech552_20261223\Model_R1')
PKG_BASE = '/Game/Weapons/EOTech552_20261223'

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

def build_pbr_mat(name, t_bc, t_orm, t_nrm, wet=False):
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

    if wet:
        bc_mul = node('Multiply', -300, -220)
        L.connect_material_expressions(s_bc, '', bc_mul, 'A')
        L.connect_material_expressions(node('Constant', -460, -160, r=0.80), '', bc_mul, 'B')
        L.connect_material_property(bc_mul, '', u.MaterialProperty.MP_BASE_COLOR)
        r_mul = node('Multiply', -300, 0)
        L.connect_material_expressions(s_orm, 'G', r_mul, 'A')
        L.connect_material_expressions(node('Constant', -460, 60, r=0.42), '', r_mul, 'B')
        L.connect_material_property(r_mul, '', u.MaterialProperty.MP_ROUGHNESS)
    else:
        L.connect_material_property(s_bc, '', u.MaterialProperty.MP_BASE_COLOR)
        L.connect_material_property(s_orm, 'G', u.MaterialProperty.MP_ROUGHNESS)

    L.connect_material_property(s_orm, 'R', u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.connect_material_property(s_orm, 'B', u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(s_nrm, '', u.MaterialProperty.MP_NORMAL)
    return verify_and_save_mat(m)

u.log('=== [1/2] IMPORTING EOTECH 552 R1 4K/2K TC_BC7 PBR TEXTURES & MATERIALS ===')
b_bc  = import_tex('T_EOTH_Body_BaseColor_4K.png',  'T_EOTH_Body_BaseColor_4K',  'TC_BC7',       True,  4096, False)
b_orm = import_tex('T_EOTH_Body_ORM_4K.png',        'T_EOTH_Body_ORM_4K',        'TC_BC7',       False, 2048, False)
b_nrm = import_tex('T_EOTH_Body_NormalDX_4K.png',   'T_EOTH_Body_NormalDX_4K',   'TC_NORMALMAP', False, 4096, True)

m_bc  = import_tex('T_EOTH_Mount_BaseColor_2K.png', 'T_EOTH_Mount_BaseColor_2K', 'TC_BC7',       True,  2048, False)
m_orm = import_tex('T_EOTH_Mount_ORM_2K.png',       'T_EOTH_Mount_ORM_2K',       'TC_BC7',       False, 1024, False)
m_nrm = import_tex('T_EOTH_Mount_NormalDX_2K.png',  'T_EOTH_Mount_NormalDX_2K',  'TC_NORMALMAP', False, 2048, True)

mat_body      = build_pbr_mat('M_EOTH_Body',      b_bc, b_orm, b_nrm, wet=False)
mat_body_wet  = build_pbr_mat('M_EOTH_Body_Wet',  b_bc, b_orm, b_nrm, wet=True)
mat_mount     = build_pbr_mat('M_EOTH_Mount',     m_bc, m_orm, m_nrm, wet=False)
mat_mount_wet = build_pbr_mat('M_EOTH_Mount_Wet', m_bc, m_orm, m_nrm, wet=True)

mat_glass   = u.load_asset('/Game/Weapons/CommonHK41620260930/Optics20261001/M_EOTH_ClearGlass')
mat_reticle = u.load_asset('/Game/Weapons/CommonHK41620260930/Optics20261001/M_EOTH_ClearReticle')
mat_rsh_in  = u.load_asset('/Game/Weapons/RSH12/CompactOptics20261004/Materials/MI_RSH12_CompactInner')
if not mat_glass or not mat_reticle or not mat_rsh_in:
    raise RuntimeError('Missing shared glass/reticle/RSH inner material!')

SLOT_MAP = {
    'EOTH_Body':          mat_body,
    'EOTH_Mount':         mat_mount,
    'EOTH_Glass':         mat_glass,
    'EOTH_Reticle':       mat_reticle,
    'RSH_CompactInner':   mat_rsh_in,
    'RSH_CompactGlass':   mat_glass,
    'RSH_CompactReticle': mat_reticle,
}

u.log('=== [2/2] IMPORTING 5 EOTECH 552 R1 3-LOD STATIC MESHES ===')
manifest = json.loads((SRC_ROOT / 'EOTH_R1_manifest.json').read_text(encoding='utf-8'))
receipt = {'package': PKG_BASE, 'meshes': {}}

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
    asset_name = f'SM_EOTH_{key}'
    mesh = import_task(fbx_paths[0], PKG_BASE + '/Meshes', asset_name, opt)
    for j, p in enumerate(fbx_paths[1:], 1):
        if SM.import_lod(mesh, j, str(p)) != j:
            raise RuntimeError(f'LOD {j} import failed: {p}')
    if not SM.set_lod_screen_sizes(mesh, [1.0, 0.085, 0.036]):
        raise RuntimeError('LOD screen sizes failed: ' + asset_name)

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

    # Bind exact material slots by imported_material_slot_name
    s_mats = list(mesh.get_editor_property('static_materials'))
    bound_slots = []
    for idx, smat in enumerate(s_mats):
        imp_name = str(smat.get_editor_property('imported_material_slot_name'))
        if imp_name not in SLOT_MAP:
            raise RuntimeError(f'{asset_name}: unexpected material slot {imp_name}')
        smat.set_editor_property('material_slot_name', imp_name)
        smat.set_editor_property('material_interface', SLOT_MAP[imp_name])
        s_mats[idx] = smat
        bound_slots.append(imp_name)
    mesh.set_editor_property('static_materials', s_mats)

    # Set exact sockets from manifest (overwrite any FBX auto-imported sockets cleanly!)
    for sname, loc in row['sockets_ue_cm'].items():
        vec = u.Vector(float(loc[0]), float(loc[1]), float(loc[2]))
        rot = u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
        sk = mesh.find_socket(sname)
        if sk:
            sk.set_editor_property('relative_location', vec)
            sk.set_editor_property('relative_rotation', rot)
            sk.set_editor_property('relative_scale', u.Vector(1.0, 1.0, 1.0))
        else:
            sk = u.StaticMeshSocket(outer=mesh)
            sk.set_editor_property('socket_name', sname)
            sk.set_editor_property('relative_location', vec)
            sk.set_editor_property('relative_rotation', rot)
            sk.set_editor_property('relative_scale', u.Vector(1.0, 1.0, 1.0))
            mesh.add_socket(sk)

    if SM.get_simple_collision_count(mesh) or SM.get_convex_collision_count(mesh):
        SM.remove_collisions(mesh)
    mesh.modify()
    persist(mesh)

    bb = mesh.get_bounding_box(); sz = bb.max - bb.min
    lod_tris = [mesh.get_num_triangles(li) for li in range(SM.get_lod_count(mesh))]
    receipt['meshes'][asset_name] = {
        'path': mesh.get_path_name(),
        'lods': lod_tris,
        'slots': bound_slots,
        'size_cm': [round(sz.x, 3), round(sz.y, 3), round(sz.z, 3)],
        'sockets': row['sockets_ue_cm'],
    }
    u.log(f'IMPORTED {asset_name:20s}: lods={lod_tris} size_cm=({sz.x:.2f},{sz.y:.2f},{sz.z:.2f}) slots={bound_slots}')

(SRC_ROOT / 'ue_import_receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
u.log('EOTECH_552_R1_IMPORT_COMPLETE')
