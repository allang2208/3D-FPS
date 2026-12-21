"""FL-01 Model R2 | Step 5b: Build FL01_Fitted.blend (20 weapons / 30 body configs / 49 tactical seats),
export 147 multi-slot 3-LOD FBX files (with SOCKET_Emitter & SOCKET_AimGuide on LOD0) and FL01_manifest.json.
Run in Blender 5.1 background:
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
    --python Tools/Weapons/Flashlight_20261220/Model_R2/fl_fitted.py -- <dst-dir> <work-dir>
"""
from pathlib import Path
import sys, os, bpy, json, numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from fl_tangents import new_mesh

args = sys.argv[sys.argv.index('--') + 1:]
dst, work = Path(args[0]).resolve(), Path(args[1]).resolve()
TEX = dst / 'Textures'
FBX_DIR = dst / 'FBX'
FBX_DIR.mkdir(parents=True, exist_ok=True)
capture = Path(os.environ.get('RL01_CAPTURE', str(dst.parents[3] / 'RedLaser_20261219' / 'Game_R4')))

# Reuse material wiring helpers directly from fl_master.py
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0
scene.unit_settings.length_unit = 'MILLIMETERS'
scene.render.engine = 'CYCLES'
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'

def load_master_materials():
    with bpy.data.libraries.load(str(dst / 'FL01_Master.blend'), link=False) as (src_d, dst_d):
        dst_d.materials = ['M_FL01_Housing_4K', 'M_FL01_Optics_4K', 'M_FL01_Lens_AR']
    m_h = bpy.data.materials['M_FL01_Housing_4K']
    m_o = bpy.data.materials['M_FL01_Optics_4K']
    m_l = bpy.data.materials['M_FL01_Lens_AR']
    # Build Polymer715 variant of Slot 0 using ShellMask
    m_p = m_h.copy()
    m_p.name = 'M_FL01_Housing_Polymer715_4K'
    t = m_p.node_tree
    wire = t.links.new
    p_bsdf = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    uv_nd = next(n for n in t.nodes if n.type == 'UVMAP')
    sep = next(n for n in t.nodes if n.type == 'SEPARATE_COLOR')
    sm = t.nodes.new('ShaderNodeTexImage'); sm.location = (-950, -340)
    sm.image = bpy.data.images.load(str(TEX / 'T_FL01_Housing_ShellMask_4K.png'), check_existing=True)
    sm.image.colorspace_settings.name = 'Non-Color'
    wire(uv_nd.outputs[0], sm.inputs[0])
    mx_m = t.nodes.new('ShaderNodeMix'); mx_m.data_type = 'FLOAT'; mx_m.location = (-80, 520)
    wire(sm.outputs[0], mx_m.inputs['Factor']); wire(sep.outputs[2], mx_m.inputs['A']); mx_m.inputs['B'].default_value = 0.0
    wire(mx_m.outputs['Result'], p_bsdf.inputs['Metallic'])
    mx_r = t.nodes.new('ShaderNodeMix'); mx_r.data_type = 'FLOAT'; mx_r.location = (-80, 300)
    wire(sm.outputs[0], mx_r.inputs['Factor']); wire(sep.outputs[1], mx_r.inputs['A']); mx_r.inputs['B'].default_value = 0.56
    wire(mx_r.outputs['Result'], p_bsdf.inputs['Roughness'])
    return [m_h, m_o, m_l], [m_p, m_o, m_l]

mats_graphite, mats_polymer = load_master_materials()
stock = [dict(np.load(work / f'stock{j}.npz')) for j in range(3)]
jobs = json.loads((capture / 'Rails' / 'jobs.json').read_text(encoding='utf-8'))
plans = json.loads((work / 'Fitted' / 'seats.json').read_text(encoding='utf-8'))
base_info = json.loads((work / 'base.json').read_text(encoding='utf-8'))

def read_raw_bin(path, T_inv):
    with path.open('rb') as fp:
        nv, nt = np.fromfile(fp, dtype='<i4', count=2)
        v = np.fromfile(fp, dtype='<f4', count=nv * 3).reshape(-1, 3)
        t = np.fromfile(fp, dtype='<u4', count=nt * 3).reshape(-1, 3)
    v_loc = (v.astype('d') - T_inv[:3, 3]) @ np.linalg.inv(T_inv[:3, :3]).T
    return v_loc, t

def shim_normals_uv(p_arr, f_arr):
    """Compute crisp normals & map profiled shim cleanly into Slot 0 reserved bottom 240px UV strip!"""
    v0 = p_arr[f_arr[:, 0]]; v1 = p_arr[f_arr[:, 1]]; v2 = p_arr[f_arr[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    fn /= np.maximum(1e-12, np.linalg.norm(fn, axis=1, keepdims=True))
    n = np.repeat(fn[:, None, :], 3, axis=1).astype('f')
    # Map shim XY cleanly into Housing 4K reserved bottom strip V in [3866/4096, 4086/4096], U in [0.02, 0.96]
    pts = p_arr[f_arr]
    x_min, x_max = float(pts[:, :, 0].min()), float(pts[:, :, 0].max())
    y_min, y_max = float(pts[:, :, 1].min()), float(pts[:, :, 1].max())
    u = 0.02 + 0.94 * (pts[:, :, 0] - x_min) / max(1e-6, x_max - x_min)
    v = (3866.0 + 218.0 * (pts[:, :, 1] - y_min) / max(1e-6, y_max - y_min)) / 4096.0
    uv = np.stack([u, v], axis=-1).astype('f')
    s = np.zeros(len(f_arr), dtype=np.uint8)
    return n, uv, s

def group(label):
    col = bpy.data.collections.new(label)
    scene.collection.children.link(col)
    return col

def marker(label, pos_mm, col, owner):
    ob = bpy.data.objects.new(label, None)
    col.objects.link(ob)
    ob.parent = owner
    ob.location = Vector(pos_mm) * 0.001
    ob.empty_display_type = 'PLAIN_AXES'
    ob.empty_display_size = 0.002
    return ob

def build_fitted_lods(key, row):
    T = np.array(row['frame'], dtype='d')
    sc = float(row['scale'])
    shim_path = work / 'Fitted' / (key + '.npz')
    shim = dict(np.load(shim_path)) if shim_path.is_file() else None
    objects = []
    for j, g in enumerate(stock):
        p = g['p'] * sc
        f = g['f'].copy()
        n = g['n'].copy()
        uv = g['uv'].copy()
        s = g['s'].copy()
        if shim is not None:
            sp = shim['p'].astype('f') * sc
            sf = shim['f'].astype('i')
            sn, suv, ss = shim_normals_uv(sp, sf)
            off = len(p)
            p = np.vstack([p, sp])
            f = np.vstack([f, sf + off])
            n = np.vstack([n, sn])
            uv = np.vstack([uv, suv])
            s = np.concatenate([s, ss])
        objects.append((p, f, n, uv, s))

    # Exact BVH collision sanity check against captured host receiver & grips (push outward slightly only if touching)
    job_dir = capture / 'Rails' / row['job']
    host_v, host_f, grip_v, grip_f = [], [], [], []
    hv_o = gv_o = 0
    for bf in job_dir.glob('*.bin'):
        vv, ff = read_raw_bin(bf, T)
        if bf.name in ('receiver.bin', 'chassis.bin'):
            host_v.append(vv); host_f.append(ff + hv_o); hv_o += len(vv)
        else:
            grip_v.append(vv); grip_f.append(ff + gv_o); gv_o += len(vv)
    h_bvh = BVHTree.FromPolygons(np.vstack(host_v).tolist(), np.vstack(host_f).tolist()) if host_f else None
    g_bvh = BVHTree.FromPolygons(np.vstack(grip_v).tolist(), np.vstack(grip_f).tolist()) if grip_f else None
    adj = 0.0
    p0, f0, *_ = objects[0]
    for step_try in range(8):
        p_test = p0.copy(); p_test[:, 2] -= adj
        m_bvh = BVHTree.FromPolygons(p_test.tolist(), f0.tolist())
        hc = len(m_bvh.overlap(h_bvh)) if h_bvh else 0
        gc = len(m_bvh.overlap(g_bvh)) if g_bvh else 0
        if hc == 0 and gc == 0:
            break
        adj += 0.25
    if adj > 0:
        T[:3, 3] -= T[:3, 2] * adj
    return T, objects, float(adj), (hc, gc)

catalog = {}
origin0 = None
centre = (0.0, 0.0, 0.0)
direction = (-1.0, -1.0, 0.5)

keys_ordered = ['M4A1_1'] + sorted(set(plans) - {'M4A1_1'})
for k in keys_ordered:
    row = plans[k]
    job = jobs[row['job'][:-2]]
    T, objects, adj, counts = build_fitted_lods(k, row)
    # Compensate longitudinal pad centre for M16 & AKM Black Falcon TacticalDeviceComponent mount offset
    dy = (31.97367 - 31.90261) * 10.0 if job['definition'] in ('ue_m16a2', 'ue_akm') else 0.0
    T[1, 3] += dy
    sockets = {sk: [v[0], v[1] - 0.1 * dy, v[2]] for sk, v in row['sockets_ue_cm'].items()}

    folder = FBX_DIR / k
    folder.mkdir(exist_ok=True)
    mats_use = mats_polymer if k == 'DanWesson715' else mats_graphite
    col = group(k)
    files = []
    bpy.ops.object.select_all(action='DESELECT')

    for j, (p, f, n, uv, s) in enumerate(objects):
        name = f'SM_FL01_{k}_LOD{j}'
        pos = p @ T[:3, :3].T + T[:3, 3]
        norm = n @ np.linalg.inv(T[:3, :3])
        norm /= np.maximum(1e-10, np.linalg.norm(norm, axis=2, keepdims=True))
        me = new_mesh(name, pos * 0.001, f, norm, uv, s)
        for m in mats_use:
            me.materials.append(m)
        ob = bpy.data.objects.new(name, me)
        col.objects.link(ob)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        marks = []
        if j == 0:
            for sk, v in sockets.items():
                em = marker('SOCKET_' + sk, (v[0] * 10.0, -v[1] * 10.0, v[2] * 10.0), col, ob)
                marks.append(em)
                em.select_set(True)
        fpath = folder / (name + '.fbx')
        res = bpy.ops.export_scene.fbx(
            filepath=str(fpath), use_selection=True, object_types={'MESH', 'EMPTY'},
            axis_forward='-Y', axis_up='Z', add_leaf_bones=False, bake_anim=False,
            mesh_smooth_type='FACE', use_tspace=True, path_mode='RELATIVE', embed_textures=False,
        )
        if 'FINISHED' not in res:
            raise RuntimeError(f'FBX export failed: {fpath}')
        files.append({'file': fpath.relative_to(dst).as_posix(), 'triangles': int(len(f))})
        if j == 0:
            for em in marks:
                em.name = k + '__' + em.name
                em.select_set(False)
            ob.select_set(False)
            if origin0 is None:
                origin0 = ob
                centre = tuple((T @ np.array([-60.5, 0.0, 4.0, 1.0]))[:3] * 0.001)
                direction = tuple(T[:3, :3] @ np.array([1.02, -1.0, -0.46]))
        else:
            bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.meshes.remove(me)

    col.hide_render = col.hide_viewport = (k != 'M4A1_1')
    catalog[k] = {
        'definition': job['definition'],
        'body': job['body'],
        'slot': int(row['job'][-1]),
        'capture': row['job'],
        'grips': int(row['grips']),
        'seat': 'profiled' if row['insert'] else 'direct',
        'sockets_ue_cm': sockets,
        'files': files,
        'materials': [m.name for m in mats_use],
        'frame_mm': T.tolist(),
        'scale': float(row['scale']),
        'outward_mm': adj,
        'bvh_contacts_after_fit': list(counts),
    }
    print(f'  Exported {k:28s} LODs={[x["triangles"] for x in files]} adj={adj:.2f}mm contacts={counts}', flush=True)

for im in bpy.data.images:
    if im.source == 'FILE' and im.name.startswith('T_FL01_'):
        im.filepath = '//Textures/' + im.name

bpy.context.view_layer.objects.active = origin0
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        sp = area.spaces.active
        sp.region_3d.view_rotation = (-Vector(direction)).to_track_quat('-Z', 'Y')
        sp.region_3d.view_location = centre
        sp.region_3d.view_distance = 0.20
        sp.clip_start = 0.00005; sp.clip_end = 100.0; sp.lens = 68.0
        sp.overlay.show_overlays = False
        sp.shading.type = 'MATERIAL'

scene['Artwork'] = 'FL-01 Model R2  •  20 Weapons / 30 Bodies / 49 Rail Assemblies'
notes = bpy.data.texts.new('README_FL01_FITTED')
notes.write('FL-01 Model R2 Fitted Multi-Weapon Library (20 guns, 49 tactical seats, 3 LODs, 3 Material Slots).\nEnable one seat collection at a time. FBX files retain weapon local origins and LOD0 sockets.\nNo UE import performed.')
bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'FL01_Fitted.blend'), relative_remap=False, compress=True)

summary = {
    'guns': len({r['definition'] for r in catalog.values()}),
    'configurations': len({(r['definition'], r['body']) for r in catalog.values()}),
    'slots': len(catalog),
    'export_count': sum(len(r['files']) for r in catalog.values()),
    'grip_combinations': sum(r['grips'] for r in catalog.values()),
    'direct': sum(r['seat'] == 'direct' for r in catalog.values()),
    'profiled': sum(r['seat'] == 'profiled' for r in catalog.values()),
    'zero_bvh_overlaps': sum(r['bvh_contacts_after_fit'] == [0, 0] for r in catalog.values()),
}
manifest_out = {
    'revision': 'FL-01 Model R2',
    'lettering': 'FPSGAME BL-01 B / RL-01 R5 custom cut stencil',
    'material_slots': ['M_FL01_Housing_4K', 'M_FL01_Optics_4K', 'M_FL01_Lens_AR'],
    'primary_uv': 'UV0_PBR',
    'source': '../Concept_R1b/FL01_concept.blend',
    'capture': str(capture / 'Rails'),
    'runtime_tested': False,
    'installed': False,
    **base_info,
    'summary': summary,
    'variants': catalog,
}
(dst / 'FL01_manifest.json').write_text(json.dumps(manifest_out, indent=2), encoding='utf-8')
print('FL01_FITTED_DONE', summary, flush=True)
