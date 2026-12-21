"""NT4-S, KESTREL-9K & Legendary VEX-30M Heavy Game R3 | Legacy FBX static-mesh & 4K PBR import inside isolated SupArt Stage host.
Imports 9 4K textures (3 per suppressor), authors 3 clean SM6 PBR materials (M_NT4S_Suppressor, M_KESTREL9K_Suppressor, M_VEX30M_Heavy),
and imports all 30 fitted 3-LOD StaticMeshes (10 families x 3 suppressors covering all 14 target weapons) with exact Muzzle & AimGuide sockets.
"""
from pathlib import Path
import unreal as u, os, json

batch = Path(os.environ['SUP_BATCH'])
src = Path(os.environ['SUP_SOURCE'])
mode = os.environ['SUP_MODE']
base = '/Game/Weapons/Suppressors_20261220'

if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve() != (batch / 'Stage').resolve():
    raise RuntimeError('Use the isolated SupArt authoring host')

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

def make_sup_mat(mat_name, prefix, T):
    folder = base + '/Materials'
    m = E.load_asset(folder + '/' + mat_name) if E.does_asset_exist(folder + '/' + mat_name) else A.create_asset(mat_name, folder, u.Material, u.MaterialFactoryNew())
    M.delete_all_material_expressions(m)

    def nd(cls, x, y):
        return M.create_material_expression(m, cls, x, y)
    def plug(expr, prop, pin=''):
        if not M.connect_material_property(expr, pin, getattr(u.MaterialProperty, 'MP_' + prop)):
            raise RuntimeError(f'Material connect failed: {mat_name}.{prop}')
    def smp(key, y):
        a = nd(u.MaterialExpressionTextureSample, -1000, y)
        a.set_editor_property('texture', T[key])
        st = 'NORMAL' if 'NormalDX' in key else 'MASKS' if 'ORM' in key else 'COLOR'
        a.set_editor_property('sampler_type', getattr(u.MaterialSamplerType, 'SAMPLERTYPE_' + st))
        return a

    plug(smp(f'{prefix}_BaseColor', -420), 'BASE_COLOR')
    orm = smp(f'{prefix}_ORM', -80)
    plug(orm, 'AMBIENT_OCCLUSION', 'R')
    plug(orm, 'ROUGHNESS', 'G')
    plug(orm, 'METALLIC', 'B')
    plug(smp(f'{prefix}_NormalDX', 280), 'NORMAL')

    M.layout_material_expressions(m)
    M.recompile_material(m)
    persist(m)

def surface():
    T = {}
    tex_specs = [
        ('NT4S_Suppressor_BaseColor',      True,  'TC_DEFAULT',   'TEXTUREGROUP_WEAPON'),
        ('NT4S_Suppressor_NormalDX',       False, 'TC_NORMALMAP', 'TEXTUREGROUP_WEAPON_NORMAL_MAP'),
        ('NT4S_Suppressor_ORM',            False, 'TC_MASKS',     'TEXTUREGROUP_WEAPON'),
        ('KESTREL9K_Suppressor_BaseColor', True,  'TC_DEFAULT',   'TEXTUREGROUP_WEAPON'),
        ('KESTREL9K_Suppressor_NormalDX',  False, 'TC_NORMALMAP', 'TEXTUREGROUP_WEAPON_NORMAL_MAP'),
        ('KESTREL9K_Suppressor_ORM',       False, 'TC_MASKS',     'TEXTUREGROUP_WEAPON'),
        ('VEX30M_Heavy_BaseColor',         True,  'TC_DEFAULT',   'TEXTUREGROUP_WEAPON'),
        ('VEX30M_Heavy_NormalDX',          False, 'TC_NORMALMAP', 'TEXTUREGROUP_WEAPON_NORMAL_MAP'),
        ('VEX30M_Heavy_ORM',               False, 'TC_MASKS',     'TEXTUREGROUP_WEAPON'),
    ]
    for key, is_srgb, comp, grp in tex_specs:
        tname = f'T_{key}_4K'
        t = import_task(src / 'Textures' / (tname + '.png'), base + '/Textures', tname)
        t.set_editor_property('srgb', is_srgb)
        t.set_editor_property('compression_settings', getattr(u.TextureCompressionSettings, comp))
        t.set_editor_property('lod_group', getattr(u.TextureGroup, grp))
        t.set_editor_property('never_stream', False)
        if 'NormalDX' in key:
            t.set_editor_property('flip_green_channel', False)
        T[key] = t
        persist(t)
    make_sup_mat('M_NT4S_Suppressor',      'NT4S_Suppressor',      T)
    make_sup_mat('M_KESTREL9K_Suppressor', 'KESTREL9K_Suppressor', T)
    make_sup_mat('M_VEX30M_Heavy',         'VEX30M_Heavy',         T)

def meshes():
    sm = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    mats = {
        'NT4S':      u.load_asset(base + '/Materials/M_NT4S_Suppressor'),
        'KESTREL9K': u.load_asset(base + '/Materials/M_KESTREL9K_Suppressor'),
        'VEX30M':    u.load_asset(base + '/Materials/M_VEX30M_Heavy'),
    }
    if not all(mats.values()):
        raise RuntimeError('Missing suppressor materials')

    manifest = json.loads((src / 'Suppressors_manifest.json').read_text(encoding='utf-8'))
    for asset_key, row in manifest['variants'].items():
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

        fbx_paths = [src / f['file'] for f in row['files']]
        asset_name = 'SM_' + asset_key
        mesh = import_task(fbx_paths[0], base + '/Meshes', asset_name, opt)
        for j, p in enumerate(fbx_paths[1:], 1):
            if sm.import_lod(mesh, j, str(p)) != j:
                raise RuntimeError(f'LOD {j} import failed: {p}')
        if not sm.set_lod_screen_sizes(mesh, [1.0, 0.065, 0.020]):
            raise RuntimeError('LOD screen sizes failed: ' + asset_name)

        mat_use = mats[row['suppressor']]
        for idx in range(len(mesh.static_materials)):
            mesh.set_material(idx, mat_use)

        for tag, loc in row['sockets_ue_cm'].items():
            socket = mesh.find_socket(tag)
            if not socket:
                socket = u.StaticMeshSocket(outer=mesh)
                socket.set_editor_property('socket_name', tag)
                mesh.add_socket(socket)
            socket.set_editor_property('relative_location', u.Vector(*loc))
        mesh.modify()
        persist(mesh)
        u.log('SUP_SAVED ' + base + '/Meshes/' + asset_name)

for step, fn in (('surface', surface), ('mesh', meshes)):
    if mode in (step, 'all'):
        offset = len(packages)
        fn()
        (batch / (step + '.json')).write_text(json.dumps(packages[offset:], indent=2), encoding='utf-8')

u.log('SUP_STAGE_DONE ' + str(len(packages)))
