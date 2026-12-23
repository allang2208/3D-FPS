"""UE 5.8 Importer for VX-16 1-6x24 LPVO Model R1 (/Game/Weapons/LPVO1to6X_20261223/) + M_PhysicalScopeLens Reticle Update.
Imports:
  - Dual-4K TC_BC7 Matte PBR Texture Sets:
      * T_VX16_Tube_{BaseColor_4K, ORM_4K, NormalDX_4K}   (Matte bead-blasted silver-gray + laser legends)
      * T_VX16_Mount_{BaseColor_4K, ORM_4K, NormalDX_4K}  (Matte dark gunmetal cantilever + rotating 1..6 ZoomRing)
  - 6 SM6 Opaque Materials (ALL used_with_static_lighting=True, ps > 0 verified in D3D12!):
      * M_VX16_Tube, M_VX16_Tube_Wet, M_VX16_Mount, M_VX16_Mount_Wet, M_VX16_ObjGlass, M_VX16_OcularGlass
  - 5 Active 3-LOD Non-Nanite StaticMeshes (NoCollision, preserve Blender Weighted Normals, full-precision UVs):
      * SM_VX16_Picatinny, SM_VX16_ZoomRing, SM_VX16_HK416, SM_VX16_M16A2, SM_VX16_ASH12
  - Exact sockets (SightRear, SightFront, SightUp, ZoomRing) including exact HK416 canted orientation (-90 Yaw, -5 Roll)!
  - Recompiles /Game/Weapons/SharedPhysicalOptics20261030/M_PhysicalScopeLens with upgraded Reticle.hlsl (family==1 SFP CQB-BDC)!
"""
from pathlib import Path
import json, sys
import unreal as u

A  = u.AssetToolsHelpers.get_asset_tools()
E  = u.EditorAssetLibrary
L  = u.MaterialEditingLibrary
SM = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.Texture 0')

SRC_ROOT = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LPVO1to6X_20261223\Model_R1')
PKG_BASE = '/Game/Weapons/LPVO1to6X_20261223'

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
        L.connect_material_expressions(node('Constant', -460, -160, r=0.82), '', bc_mul, 'B')
        L.connect_material_property(bc_mul, '', u.MaterialProperty.MP_BASE_COLOR)
        r_mul = node('Multiply', -300, 0)
        L.connect_material_expressions(s_orm, 'G', r_mul, 'A')
        L.connect_material_expressions(node('Constant', -460, 60, r=0.45), '', r_mul, 'B')
        L.connect_material_property(r_mul, '', u.MaterialProperty.MP_ROUGHNESS)
    else:
        L.connect_material_property(s_bc, '', u.MaterialProperty.MP_BASE_COLOR)
        L.connect_material_property(s_orm, 'G', u.MaterialProperty.MP_ROUGHNESS)

    L.connect_material_property(s_orm, 'R', u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.connect_material_property(s_orm, 'B', u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(s_nrm, '', u.MaterialProperty.MP_NORMAL)
    return verify_and_save_mat(m)

def build_ar_glass_mat(name, col_center, col_edge, rough=0.04):
    """Opaque multi-coated AR optical lens (emerald->sapphire Fresnel) for hipfire/3P/gunsmith (ZERO sky see-through!)."""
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

    fr   = node('Fresnel', -560, -120, exponent=2.8, base_reflect_fraction=0.08)
    c0   = node('Constant3Vector', -560, -260, constant=u.LinearColor(*col_center, 1.0))
    c1   = node('Constant3Vector', -560,   20, constant=u.LinearColor(*col_edge, 1.0))
    lerp = node('LinearInterpolate', -320, -140)
    L.connect_material_expressions(c0, '', lerp, 'A')
    L.connect_material_expressions(c1, '', lerp, 'B')
    L.connect_material_expressions(fr, '', lerp, 'Alpha')
    L.connect_material_property(lerp, '', u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(node('Constant', -320,  20, r=0.86), '', u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(node('Constant', -320, 120, r=rough), '', u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(node('Constant', -320, 220, r=0.95), '', u.MaterialProperty.MP_SPECULAR)
    return verify_and_save_mat(m)

u.log('=== [1/3] IMPORTING VX-16 R1 DUAL-4K TC_BC7 MATTE PBR TEXTURES & MATERIALS ===')
t_bc  = import_tex('T_VX16_Tube_BaseColor_4K.png',  'T_VX16_Tube_BaseColor_4K',  'TC_BC7',       True,  4096, False)
t_orm = import_tex('T_VX16_Tube_ORM_4K.png',        'T_VX16_Tube_ORM_4K',        'TC_BC7',       False, 2048, False)
t_nrm = import_tex('T_VX16_Tube_NormalDX_4K.png',   'T_VX16_Tube_NormalDX_4K',   'TC_NORMALMAP', False, 4096, True)

m_bc  = import_tex('T_VX16_Mount_BaseColor_4K.png', 'T_VX16_Mount_BaseColor_4K', 'TC_BC7',       True,  4096, False)
m_orm = import_tex('T_VX16_Mount_ORM_4K.png',       'T_VX16_Mount_ORM_4K',       'TC_BC7',       False, 2048, False)
m_nrm = import_tex('T_VX16_Mount_NormalDX_4K.png',  'T_VX16_Mount_NormalDX_4K',  'TC_NORMALMAP', False, 4096, True)

mat_tube      = build_pbr_mat('M_VX16_Tube',      t_bc, t_orm, t_nrm, wet=False)
mat_tube_wet  = build_pbr_mat('M_VX16_Tube_Wet',  t_bc, t_orm, t_nrm, wet=True)
mat_mount     = build_pbr_mat('M_VX16_Mount',     m_bc, m_orm, m_nrm, wet=False)
mat_mount_wet = build_pbr_mat('M_VX16_Mount_Wet', m_bc, m_orm, m_nrm, wet=True)
mat_obj_glass = build_ar_glass_mat('M_VX16_ObjGlass',    (0.015, 0.115, 0.105), (0.040, 0.085, 0.240), rough=0.035)
mat_ocu_glass = build_ar_glass_mat('M_VX16_OcularGlass', (0.014, 0.090, 0.115), (0.045, 0.140, 0.125), rough=0.040)

u.log('=== [2/3] IMPORTING 5 VX-16 R1 3-LOD NON-NANITE STATIC MESHES ===')
manifest = json.loads((SRC_ROOT / 'VX16_R1_manifest.json').read_text(encoding='utf-8'))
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
    asset_name = f'SM_VX16_{key}'
    mesh = import_task(fbx_paths[0], PKG_BASE + '/Meshes', asset_name, opt)
    for j, p in enumerate(fbx_paths[1:], 1):
        if SM.import_lod(mesh, j, str(p)) != j:
            raise RuntimeError(f'LOD {j} import failed: {p}')
    if not SM.set_lod_screen_sizes(mesh, [1.0, 0.080, 0.034]):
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

    s_mats = list(mesh.get_editor_property('static_materials'))
    expected_n = 1 if row['is_ring'] else 4
    if len(s_mats) != expected_n:
        raise RuntimeError(f'{asset_name}: expected {expected_n} slots, got {len(s_mats)}')
    slot_names = []
    for idx, smat in enumerate(s_mats):
        imp_name = str(smat.get_editor_property('imported_material_slot_name'))
        sname = imp_name if imp_name and imp_name != 'None' else str(smat.material_slot_name)
        smat.set_editor_property('material_slot_name', sname)
        slot_names.append(sname)
        if 'VX16_Tube' in sname:
            smat.set_editor_property('material_interface', mat_tube)
        elif 'VX16_Mount' in sname:
            smat.set_editor_property('material_interface', mat_mount)
        elif 'VX16_ObjGlass' in sname:
            smat.set_editor_property('material_interface', mat_obj_glass)
        elif 'LPVO_Glass' in sname:
            smat.set_editor_property('material_interface', mat_ocu_glass)
        else:
            raise RuntimeError(f'Unexpected slot {sname} on {asset_name}')
        s_mats[idx] = smat
    mesh.set_editor_property('static_materials', s_mats)

    if not row['is_ring'] and 'LPVO_Glass' not in slot_names:
        raise RuntimeError(f'Missing LPVO_Glass on {asset_name}: {slot_names}')

    # Write exact sockets (SightRear, SightFront, SightUp, ZoomRing)
    for sock_name, sdata in row['sockets_ue'].items():
        loc = sdata['loc']
        vec = u.Vector(float(loc[0]), float(loc[1]), float(loc[2]))
        if 'fwd_ue' in sdata and 'up_ue' in sdata:
            f_v = u.Vector(*[float(x) for x in sdata['fwd_ue']])
            u_v = u.Vector(*[float(x) for x in sdata['up_ue']])
            r_obj = u.MathLibrary.make_rot_from_xz(f_v, u_v)
        else:
            rot = sdata.get('rot', [0.0, 0.0, 0.0])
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

    mesh.modify()
    persist(mesh)
    tris = [mesh.get_num_triangles(li) for li in range(SM.get_lod_count(mesh))]
    receipt['meshes'][asset_name] = {'lods': tris, 'slots': slot_names, 'sockets': list(row['sockets_ue'].keys())}
    u.log(f'IMPORTED_SM {asset_name:22s} LODs={tris} slots={slot_names}')

u.log('=== [3/3] RECOMPILING M_PhysicalScopeLens WITH UPGRADED SFP CQB-BDC RETICLE (family==1) ===')
sys.path.insert(0, r'D:\FPS3D\FPSGAME\SourceAssets\SharedPhysicalOptics20261030')
import late_glass
lens_mat = E.load_asset('/Game/Weapons/SharedPhysicalOptics20261030/M_PhysicalScopeLens')
if not lens_mat:
    raise RuntimeError('Cannot load /Game/Weapons/SharedPhysicalOptics20261030/M_PhysicalScopeLens')
lens_code = Path(r'D:\FPS3D\FPSGAME\SourceAssets\SharedPhysicalOptics20261030\lens.hlsl').read_text(encoding='utf8')
late_glass.set_picture_shader(lens_mat, lens_code)
verify_and_save_mat(lens_mat)

(SRC_ROOT / 'ue5_import_receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
u.log('VX16_UE5_IMPORT_AND_RETICLE_DONE')
