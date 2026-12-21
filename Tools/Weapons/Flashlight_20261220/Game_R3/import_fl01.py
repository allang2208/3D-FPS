"""FL-01 Game R3 | Legacy FBX static-mesh & 4K PBR texture/material import inside isolated FL01Art Stage host.
Imports 8 4K textures, authors 4 UE 5.8 PBR materials (Housing, Housing_Polymer715, Optics, Lens_AR),
and imports all 49 fitted meshes + 4 Direct-Fit meshes (53 total, 3 LODs each, exact 3-slot material binding & sockets).
"""
from pathlib import Path
import unreal as u, os, json

batch = Path(os.environ['FL01_BATCH'])
src = Path(os.environ['FL01_SOURCE'])
mode = os.environ['FL01_MODE']
base = '/Game/Weapons/TacticalDevices20260913/FL01_R3'

if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve() != (batch / 'Stage').resolve():
    raise RuntimeError('Use the isolated FL01Art authoring host')

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
M = u.MaterialEditingLibrary
u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.Texture 0')

packages = []
def persist(o):
    if not E.save_loaded_asset(o, False):
        raise RuntimeError('Save failed ' + o.get_path_name())
    packages.append(o.get_path_name().split('.')[0])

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

def make_housing_mat(poly, T):
    name = 'M_FL01_Housing_Polymer715' if poly else 'M_FL01_Housing'
    folder = base + '/Materials'
    m = E.load_asset(folder + '/' + name) if E.does_asset_exist(folder + '/' + name) else A.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    M.delete_all_material_expressions(m)
    def nd(cls, x, y):
        return M.create_material_expression(m, cls, x, y)
    def plug(expr, prop, pin=''):
        if not M.connect_material_property(expr, pin, getattr(u.MaterialProperty, 'MP_' + prop)):
            raise RuntimeError(f'Material connect failed: {name}.{prop}')
    def smp(key, y):
        a = nd(u.MaterialExpressionTextureSample, -1200, y)
        a.set_editor_property('texture', T[key])
        st = 'NORMAL' if 'NormalDX' in key else 'MASKS' if ('ORM' in key or 'ShellMask' in key) else 'COLOR'
        a.set_editor_property('sampler_type', getattr(u.MaterialSamplerType, 'SAMPLERTYPE_' + st))
        return a

    plug(smp('Housing_BaseColor', -520), 'BASE_COLOR')
    orm = smp('Housing_ORM', -200)
    plug(orm, 'AMBIENT_OCCLUSION', 'R')
    if poly:
        mask = smp('Housing_ShellMask', 120)
        for idx, (ch, prop, val) in enumerate([('G', 'ROUGHNESS', 0.56), ('B', 'METALLIC', 0.0)]):
            lp = nd(u.MaterialExpressionLinearInterpolate, -460, 40 + idx * 200)
            lp.set_editor_property('const_b', val)
            M.connect_material_expressions(orm, ch, lp, 'A')
            M.connect_material_expressions(mask, 'R', lp, 'Alpha')
            plug(lp, prop)
    else:
        plug(orm, 'ROUGHNESS', 'G')
        plug(orm, 'METALLIC', 'B')
    plug(smp('Housing_NormalDX', 440), 'NORMAL')
    M.layout_material_expressions(m)
    M.recompile_material(m)
    persist(m)

def make_optics_mat(T):
    name = 'M_FL01_Optics'
    folder = base + '/Materials'
    m = E.load_asset(folder + '/' + name) if E.does_asset_exist(folder + '/' + name) else A.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    M.delete_all_material_expressions(m)
    def nd(cls, x, y):
        return M.create_material_expression(m, cls, x, y)
    def plug(expr, prop, pin=''):
        if not M.connect_material_property(expr, pin, getattr(u.MaterialProperty, 'MP_' + prop)):
            raise RuntimeError(f'Material connect failed: {name}.{prop}')
    def smp(key, y):
        a = nd(u.MaterialExpressionTextureSample, -1200, y)
        a.set_editor_property('texture', T[key])
        st = 'NORMAL' if 'NormalDX' in key else 'MASKS' if 'ORM' in key else 'COLOR'
        a.set_editor_property('sampler_type', getattr(u.MaterialSamplerType, 'SAMPLERTYPE_' + st))
        return a

    plug(smp('Optics_BaseColor', -520), 'BASE_COLOR')
    orm = smp('Optics_ORM', -200)
    plug(orm, 'AMBIENT_OCCLUSION', 'R')
    plug(orm, 'ROUGHNESS', 'G')
    plug(orm, 'METALLIC', 'B')
    plug(smp('Optics_NormalDX', 140), 'NORMAL')

    em = smp('Optics_Emissive', 460)
    mul = nd(u.MaterialExpressionMultiply, -520, 480)
    c12 = nd(u.MaterialExpressionConstant, -860, 620)
    c12.set_editor_property('r', 12.0)
    M.connect_material_expressions(em, '', mul, 'A')
    M.connect_material_expressions(c12, '', mul, 'B')
    plug(mul, 'EMISSIVE_COLOR')

    M.layout_material_expressions(m)
    M.recompile_material(m)
    persist(m)

def make_lens_mat():
    name = 'M_FL01_Lens_AR'
    folder = base + '/Materials'
    m = E.load_asset(folder + '/' + name) if E.does_asset_exist(folder + '/' + name) else A.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    M.delete_all_material_expressions(m)
    m.set_editor_property('blend_mode', u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property('translucency_lighting_mode', u.TranslucencyLightingMode.TLM_SURFACE)
    m.set_editor_property('two_sided', False)

    def nd(cls, x, y):
        return M.create_material_expression(m, cls, x, y)
    def plug(expr, prop, pin=''):
        if not M.connect_material_property(expr, pin, getattr(u.MaterialProperty, 'MP_' + prop)):
            raise RuntimeError(f'Material connect failed: {name}.{prop}')

    # Subtle sky-cyan dielectric AR glass tint + Fresnel opacity (0.06 head-on -> 0.34 grazing)
    tint = nd(u.MaterialExpressionConstant3Vector, -600, -360)
    tint.set_editor_property('constant', u.LinearColor(0.36, 0.72, 1.0, 1.0))
    plug(tint, 'BASE_COLOR')

    met = nd(u.MaterialExpressionConstant, -600, -180); met.set_editor_property('r', 0.0)
    plug(met, 'METALLIC')

    spec = nd(u.MaterialExpressionConstant, -600, -40); spec.set_editor_property('r', 0.90)
    plug(spec, 'SPECULAR')

    rgh = nd(u.MaterialExpressionConstant, -600, 100); rgh.set_editor_property('r', 0.03)
    plug(rgh, 'ROUGHNESS')

    fres = nd(u.MaterialExpressionFresnel, -880, 300)
    fres.set_editor_property('exponent', 3.0)
    fres.set_editor_property('base_reflect_fraction', 0.04)
    lp = nd(u.MaterialExpressionLinearInterpolate, -520, 300)
    lp.set_editor_property('const_a', 0.06)
    lp.set_editor_property('const_b', 0.34)
    M.connect_material_expressions(fres, '', lp, 'Alpha')
    plug(lp, 'OPACITY')

    M.layout_material_expressions(m)
    M.recompile_material(m)
    persist(m)

def surface():
    T = {}
    tex_specs = [
        ('Housing_BaseColor', True,  'TC_DEFAULT',   'TEXTUREGROUP_WEAPON'),
        ('Housing_NormalDX',  False, 'TC_NORMALMAP', 'TEXTUREGROUP_WEAPON_NORMAL_MAP'),
        ('Housing_ORM',       False, 'TC_MASKS',     'TEXTUREGROUP_WEAPON'),
        ('Housing_ShellMask', False, 'TC_MASKS',     'TEXTUREGROUP_WEAPON'),
        ('Optics_BaseColor',  True,  'TC_DEFAULT',   'TEXTUREGROUP_WEAPON'),
        ('Optics_NormalDX',   False, 'TC_NORMALMAP', 'TEXTUREGROUP_WEAPON_NORMAL_MAP'),
        ('Optics_ORM',        False, 'TC_MASKS',     'TEXTUREGROUP_WEAPON'),
        ('Optics_Emissive',   True,  'TC_DEFAULT',   'TEXTUREGROUP_WEAPON'),
    ]
    for key, is_srgb, comp, grp in tex_specs:
        tname = f'T_FL01_{key}_4K'
        t = import_task(src / 'Textures' / (tname + '.png'), base + '/Textures', tname)
        t.set_editor_property('srgb', is_srgb)
        t.set_editor_property('compression_settings', getattr(u.TextureCompressionSettings, comp))
        t.set_editor_property('lod_group', getattr(u.TextureGroup, grp))
        t.set_editor_property('never_stream', False)
        if 'NormalDX' in key:
            t.set_editor_property('flip_green_channel', False)
        T[key] = t
        persist(t)
    make_housing_mat(False, T)
    make_housing_mat(True, T)
    make_optics_mat(T)
    make_lens_mat()

def bind_3slot_materials(mesh, polymer):
    m_housing = u.load_asset(base + '/Materials/' + ('M_FL01_Housing_Polymer715' if polymer else 'M_FL01_Housing'))
    m_optics = u.load_asset(base + '/Materials/M_FL01_Optics')
    m_lens = u.load_asset(base + '/Materials/M_FL01_Lens_AR')
    if not (m_housing and m_optics and m_lens):
        raise RuntimeError('Missing FL01 materials')
    for idx, slot in enumerate(mesh.static_materials):
        sname = str(slot.material_slot_name)
        if 'Lens' in sname:
            mesh.set_material(idx, m_lens)
        elif 'Optics' in sname:
            mesh.set_material(idx, m_optics)
        else:
            mesh.set_material(idx, m_housing)

def import_mesh_set(sm, dst_folder, asset_name, fbx_paths, sockets_ue_cm, polymer=False):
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

    mesh = import_task(fbx_paths[0], dst_folder, asset_name, opt)
    for j, p in enumerate(fbx_paths[1:], 1):
        if sm.import_lod(mesh, j, str(p)) != j:
            raise RuntimeError(f'LOD {j} import failed: {p}')
    if not sm.set_lod_screen_sizes(mesh, [1.0, 0.061, 0.019]):
        raise RuntimeError('LOD screen sizes failed: ' + asset_name)
    bind_3slot_materials(mesh, polymer)
    for tag, loc in sockets_ue_cm.items():
        socket = mesh.find_socket(tag)
        if not socket:
            socket = u.StaticMeshSocket(outer=mesh)
            socket.set_editor_property('socket_name', tag)
            mesh.add_socket(socket)
        socket.set_editor_property('relative_location', u.Vector(*loc))
    mesh.modify()
    persist(mesh)
    u.log('FL01_SAVED ' + dst_folder + '/' + asset_name)

def meshes():
    sm = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    # 1) All 49 fitted weapon seats (mirroring RedLaserSeats.inl 1-to-1)
    defs = json.loads((src / 'FL01_manifest.json').read_text(encoding='utf-8'))['variants']
    for key, row in defs.items():
        paths = [src / p['file'] for p in row['files']]
        import_mesh_set(sm, base + '/Meshes', 'SM_FL01_' + key, paths, row['sockets_ue_cm'], polymer=(key == 'DanWesson715'))

    # 2) All 4 Direct-Fit canonical assemblies (serving all 23 seats on M4A1, HK416, QBZ-191, A762, ASH-12)
    directs = json.loads((src / 'FL01_direct_manifest.json').read_text(encoding='utf-8'))
    for key, row in directs.items():
        paths = [src / p['file'] for p in row['files']]
        import_mesh_set(sm, base + '/Direct', 'SM_FL01_Direct_' + key, paths, row['sockets_ue_cm'], polymer=False)

def direct_meshes():
    sm = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    directs = json.loads((src / 'FL01_direct_manifest.json').read_text(encoding='utf-8'))
    for key, row in directs.items():
        paths = [src / p['file'] for p in row['files']]
        import_mesh_set(sm, base + '/Direct', 'SM_FL01_Direct_' + key, paths, row['sockets_ue_cm'], polymer=False)

if mode == 'direct':
    direct_meshes()
else:
    for step, fn in (('surface', surface), ('mesh', meshes)):
        if mode in (step, 'all'):
            offset = len(packages)
            fn()
            (batch / (step + '.json')).write_text(json.dumps(packages[offset:], indent=2), encoding='utf-8')

u.log('FL01_STAGE_DONE ' + str(len(packages)))
