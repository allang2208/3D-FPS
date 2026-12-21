"""Panoramic Red Dot (RD-01) Full 21-Weapon Game R3 | Isolated UE 5.8 FBX & 4K PBR Material Importer.
Imports 7 shared 4K/2K PBR textures, authors 4 SM6 materials (Housing, Optics, AR Lens, High-Visibility Ruby Reticle),
and imports all 9 unique 3-LOD Non-Nanite StaticMeshes covering all 20 non-S12K weapons (plus S12K on S12K_Game_R3),
authoring all 4 exact ballistic sockets (SightRear, SightFront, SightUp, AimCenter) verbatim from RD01_manifest.json.
"""
from pathlib import Path
import unreal as u, os, json

batch = Path(os.environ['RD_BATCH'])
src = Path(os.environ['RD_SOURCE'])
mode = os.environ['RD_MODE']
base = '/Game/Weapons/PanoramicRedDot_20261220'

if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve() != (batch / 'Stage').resolve():
    raise RuntimeError('Use the isolated RDArt authoring host')

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary
u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.Texture 0')

packages = []
def persist(o):
    if not E.save_loaded_asset(o, False):
        raise RuntimeError('Save failed ' + o.get_path_name())
    packages.append(o.get_path_name().split('.')[0])
    return o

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

def import_tex(group, key):
    tname = f'T_RD01_{group}_{key}_4K'
    t = import_task(src / 'Textures' / (tname + '.png'), base + '/Textures', tname)
    cap = (4096 if key != 'ORM' else 2048) if group == 'Housing' else (1024 if key == 'Emissive' else 2048)
    comp = {'NormalDX': 'TC_NORMALMAP', 'ORM': 'TC_MASKS'}.get(key, 'TC_DEFAULT')
    t.set_editor_property('compression_settings', getattr(u.TextureCompressionSettings, comp))
    t.set_editor_property('srgb', key in ('BaseColor', 'Emissive'))
    t.set_editor_property('lod_group', getattr(u.TextureGroup, 'TEXTUREGROUP_WEAPON_NORMAL_MAP' if key == 'NormalDX' else 'TEXTUREGROUP_WEAPON'))
    t.set_editor_property('max_texture_size', cap)
    t.set_editor_property('never_stream', False)
    if key == 'NormalDX':
        t.set_editor_property('flip_green_channel', False)
    return persist(t)

def make_mat(label, T):
    folder = base + '/Materials'
    name = 'M_RD01_' + label
    m = E.load_asset(folder + '/' + name) if E.does_asset_exist(folder + '/' + name) else A.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)

    def node(kind, **args):
        a = L.create_material_expression(m, getattr(u, 'MaterialExpression' + kind), -500, 0)
        for k, v in args.items():
            a.set_editor_property(k, v)
        return a
    def wire(a, b, pin='', output=''):
        if not L.connect_material_expressions(a, output, b, pin):
            raise RuntimeError(f'{label}: wire failed {b}.{pin}')
    def op(kind, a, b):
        t = node(kind); wire(a, t, 'A'); wire(b, t, 'B'); return t
    def plug(a, prop, output=''):
        if not L.connect_material_property(a, output, getattr(u.MaterialProperty, 'MP_' + prop)):
            raise RuntimeError(f'{label}: plug failed {prop}')
    def value(c):
        return node('Constant', r=float(c))
    def rgb(r, g, b):
        return node('Constant3Vector', constant=u.LinearColor(r, g, b, 1.0))
    def sample(key):
        t = T[(label, key)]
        kind = {'NormalDX': 'NORMAL', 'ORM': 'MASKS'}.get(key, 'COLOR')
        return node('TextureSample', texture=t, sampler_type=getattr(u.MaterialSamplerType, 'SAMPLERTYPE_' + kind))

    if label in ('Housing', 'Optics'):
        plug(sample('BaseColor'), 'BASE_COLOR')
        orm = sample('ORM')
        for prop, ch in [('AMBIENT_OCCLUSION', 'R'), ('ROUGHNESS', 'G'), ('METALLIC', 'B')]:
            plug(orm, prop, ch)
        plug(sample('NormalDX'), 'NORMAL')
        if label == 'Optics':
            plug(op('Multiply', sample('Emissive'), value(10.0)), 'EMISSIVE_COLOR')
    elif label == 'Lens':
        m.set_editor_property('shading_model', u.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property('two_sided', False)
        m.set_editor_property('blend_mode', u.BlendMode.BLEND_TRANSLUCENT)
        fres = node('Fresnel', base_reflect_fraction=0.125, exponent=3.4)
        plug(op('Multiply', fres, value(0.30)), 'OPACITY')
        plug(rgb(0.032, 0.22, 0.19), 'EMISSIVE_COLOR')
    elif label == 'Reticle':
        # High-visibility ruby laser 2 MOA reticle: crisp luminous core + tight optical bloom halo.
        # TwoSided=False ensures single-layer eye-facing additive render on the closed reticle disk!
        m.set_editor_property('shading_model', u.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property('two_sided', False)
        m.set_editor_property('blend_mode', u.BlendMode.BLEND_ADDITIVE)
        dist = op('Distance', node('TextureCoordinate'), node('Constant2Vector', r=0.5, g=0.5))
        def ramp(a, b):
            r = node('SmoothStep', const_min=a, const_max=b)
            wire(dist, r, 'Value')
            return op('Subtract', value(1.0), r)
        core = ramp(0.080, 0.175)
        halo = ramp(0.075, 0.460)
        halo = op('Multiply', halo, op('Multiply', halo, halo))
        energy = op('Add', op('Multiply', core, rgb(16.0, 0.09, 0.025)), op('Multiply', halo, rgb(3.2, 0.012, 0.005)))
        plug(energy, 'EMISSIVE_COLOR')
        plug(value(1.0), 'OPACITY')

    L.layout_material_expressions(m)
    L.recompile_material(m)
    return persist(m)

def surface():
    T = {}
    for group, keys in (('Housing', ('BaseColor', 'NormalDX', 'ORM')), ('Optics', ('BaseColor', 'NormalDX', 'ORM', 'Emissive'))):
        for k in keys:
            T[(group, k)] = import_tex(group, k)
    for label in ('Housing', 'Optics', 'Lens', 'Reticle'):
        make_mat(label, T)

# 9 unique 3-LOD StaticMeshes covering all 20 non-S12K weapons (plus Saiga12K on S12K_Game_R3)
UNIQUE_VARIANTS = [
    ('Picatinny',    'M4_SVCh'),
    ('HK416',        'HK416'),
    ('M16A2',        'M16A2'),
    ('ASH12',        'ASH12'),
    ('M1911',        'M1911'),
    ('G18',          'G18'),
    ('PitViper2011', 'PitViper2011'),
    ('DanWesson715', 'DanWesson715'),
    ('RSH12',        'RSH12'),
]

def meshes():
    sm = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    mats = {k: u.load_asset(f'{base}/Materials/M_RD01_{k}') for k in ('Housing', 'Optics', 'Lens', 'Reticle')}
    for k, m in mats.items():
        if not m:
            raise RuntimeError('Missing material M_RD01_' + k)

    manifest = json.loads((src / 'RD01_manifest.json').read_text(encoding='utf-8'))

    for out_key, src_key in UNIQUE_VARIANTS:
        row = manifest['variants'][src_key]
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
        asset_name = f'SM_RD01_{out_key}'
        mesh = import_task(fbx_paths[0], base + '/Meshes', asset_name, opt)
        for j, p in enumerate(fbx_paths[1:], 1):
            if sm.import_lod(mesh, j, str(p)) != j:
                raise RuntimeError(f'LOD {j} import failed: {p}')
        if not sm.set_lod_screen_sizes(mesh, [1.0, 0.072, 0.032]):
            raise RuntimeError('LOD screen sizes failed: ' + asset_name)

        # Assign all 4 materials strictly by slot name
        s_mats = mesh.get_editor_property('static_materials')
        if len(s_mats) != 4:
            raise RuntimeError(f'Expected 4 material slots on {asset_name}, got {len(s_mats)}')
        for idx, smat in enumerate(s_mats):
            sname = str(smat.material_slot_name)
            if 'Housing' in sname:
                target_mat = mats['Housing']
            elif 'Optics' in sname:
                target_mat = mats['Optics']
            elif 'Lens' in sname:
                target_mat = mats['Lens']
            elif 'Reticle' in sname:
                target_mat = mats['Reticle']
            else:
                raise RuntimeError(f'Unexpected slot name {sname} on {asset_name}')
            mesh.set_material(idx, target_mat)

        # Author exact 4 ballistic sockets verbatim from RD01_manifest.json!
        for sock_name, loc_cm in row['sockets_ue_cm'].items():
            vec = u.Vector(float(loc_cm[0]), float(loc_cm[1]), float(loc_cm[2]))
            sock = mesh.find_socket(sock_name)
            if sock:
                sock.set_editor_property('relative_location', vec)
            else:
                sock = u.StaticMeshSocket(outer=mesh)
                sock.set_editor_property('socket_name', sock_name)
                sock.set_editor_property('relative_location', vec)
                mesh.add_socket(sock)

        # Verify all 4 sockets persisted cleanly
        for sock_name in ('SightRear', 'SightFront', 'SightUp', 'AimCenter'):
            if not mesh.find_socket(sock_name):
                raise RuntimeError(f'Socket {sock_name} missing after author on {asset_name}')

        if sm.get_simple_collision_count(mesh) or sm.get_convex_collision_count(mesh):
            sm.remove_collisions(mesh)

        mesh.modify()
        persist(mesh)
        u.log(f'RD01_SAVED {base}/Meshes/{asset_name} slots=4 sockets=4')

for step, fn in (('surface', surface), ('mesh', meshes)):
    if mode in (step, 'all'):
        offset = len(packages)
        fn()
        (batch / (step + '.json')).write_text(json.dumps(packages[offset:], indent=2), encoding='utf-8')

u.log('RD01_STAGE_DONE ' + str(len(packages)))
