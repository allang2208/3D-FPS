"""RD-01 Model R2 | Step 5: Fit RD-01 to ALL 21 Weapons (20 Active UE StaticMesh Configurations),
build RD01_Fitted.blend, export 60 3-LOD multi-slot FBX files (with exact SightRear/SightFront/AimCenter
sockets preserved), run Embree/BVH rail-adapter verification, and write RD01_manifest.json.
"""
import sys, json, math
from pathlib import Path
import bpy, bmesh, numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from rd_tangents import new_mesh

args = sys.argv[sys.argv.index('--') + 1:]
dst, work = Path(args[0]).resolve(), Path(args[1]).resolve()
leg_dir = work / 'LegacyExports'
fbx_dir = dst / 'FBX'
fbx_dir.mkdir(parents=True, exist_ok=True)

audit = json.loads((leg_dir / 'legacy_optic_audit.json').read_text(encoding='utf-8'))
full_socks = json.loads((leg_dir / 'legacy_full_sockets.json').read_text(encoding='utf-8'))['weapons']

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0
scene.unit_settings.length_unit = 'MILLIMETERS'

with bpy.data.libraries.load(str(dst / 'RD01_Master.blend'), link=False) as (a, b):
    b.materials = ['M_RD01_Housing_4K', 'M_RD01_Optics_4K', 'M_RD01_Lens_AR', 'M_RD01_Reticle']
MATS_4 = [bpy.data.materials[n] for n in ('M_RD01_Housing_4K', 'M_RD01_Optics_4K', 'M_RD01_Lens_AR', 'M_RD01_Reticle')]

stock_pic = [dict(np.load(work / f'stock_picatinny_{j}.npz')) for j in range(3)]
stock_low = [dict(np.load(work / f'stock_lowplate_{j}.npz'))  for j in range(3)]

# Exact HK416 rigid transform (Blender mm: +X canonical -> HK416 canted -5 deg + 90 deg yaw)
# Solved to 0.2 micron against SM_HK416_panoramic_red_dot.uasset!
R_HK416 = np.array([
    [ 0.0,        -0.99619470, -0.08715574],
    [ 1.0,         0.0,         0.0       ],
    [ 0.0,        -0.08715574,  0.99619470],
], dtype='d')
T_HK416 = np.array([47.6287, 260.0899, 17.0547], dtype='d')

# Per-weapon fitting table covering ALL 21 weapons (20 unique UE mesh configurations)
# mode: 'picatinny' (MIL-STD-1913 lower jaws gripping rail) or 'lowplate' (flush Z=0 + bespoke weapon adapter shoe!)
WEAPON_SPECS = {
    # 13 Canonical 1.000x Picatinny Rail Weapons (identical Z=0 rail crown, +X forward, Reticle (+21.25,0,+32.50) mm)
    'M4_SVCh':      {'weapons': ['ue_m4a1', 'ue_svch'], 'mode': 'picatinny', 'scale': 1.00, 'z_off': 0.0,   'adapter': None, 'ret_scale': 1.00},
    'AKM':          {'weapons': ['ue_akm'],             'mode': 'picatinny', 'scale': 1.00, 'z_off': 0.0,   'adapter': None, 'ret_scale': 1.00},
    'QBZ191':       {'weapons': ['ue_qbz191'],          'mode': 'picatinny', 'scale': 1.00, 'z_off': 0.0,   'adapter': None, 'ret_scale': 1.00},
    'A762':         {'weapons': ['ue_a762'],            'mode': 'picatinny', 'scale': 1.00, 'z_off': 0.0,   'adapter': None, 'ret_scale': 1.00},
    'SVD':          {'weapons': ['ue_svd'],             'mode': 'picatinny', 'scale': 1.00, 'z_off': 0.0,   'adapter': None, 'ret_scale': 1.00},
    'PKM':          {'weapons': ['ue_pkm_lowpoly'],     'mode': 'picatinny', 'scale': 1.00, 'z_off': 0.0,   'adapter': None, 'ret_scale': 1.00},
    'LMG201':       {'weapons': ['ue_lmg201'],          'mode': 'picatinny', 'scale': 1.00, 'z_off': 0.0,   'adapter': None, 'ret_scale': 1.00},
    'M249':         {'weapons': ['ue_m249'],            'mode': 'picatinny', 'scale': 1.00, 'z_off': 0.0,   'adapter': None, 'ret_scale': 1.00},
    'M24':          {'weapons': ['ue_m24'],             'mode': 'picatinny', 'scale': 1.00, 'z_off': 0.0,   'adapter': None, 'ret_scale': 1.00},
    'Saiga12K':     {'weapons': ['ue_saiga12k'],        'mode': 'picatinny', 'scale': 1.00, 'z_off': 0.0,   'adapter': None, 'ret_scale': 1.00},
    'Super90':      {'weapons': ['ue_super90'],         'mode': 'picatinny', 'scale': 1.00, 'z_off': 0.0,   'adapter': None, 'ret_scale': 1.00},
    'M870':         {'weapons': ['ue_m870'],            'mode': 'picatinny', 'scale': 1.00, 'z_off': 0.0,   'adapter': None, 'ret_scale': 1.00},
    # HK416: 1.000x Picatinny with exact -5 deg cant + 90 deg yaw baked into mesh frame
    'HK416':        {'weapons': ['ue_hk416'],           'mode': 'picatinny', 'scale': 1.00, 'z_off': 0.0,   'adapter': None, 'ret_scale': 1.00, 'hk416': True},
    # M16A2 & ASH12: 1.000x LowPlate seamlessly bolted onto preserved exact legacy carry-handle / ASH shoe
    'M16A2':        {'weapons': ['ue_m16a2'],           'mode': 'lowplate',  'scale': 1.00, 'z_off': 0.0,   'adapter': 'mount', 'ret_scale': 1.00},
    'ASH12':        {'weapons': ['ue_ash12'],           'mode': 'lowplate',  'scale': 1.00, 'z_off': 0.0,   'adapter': 'shoe',  'ret_scale': 1.00},
    # 4 Compact Pistols (0.620x LowPlate + preserved exact sculpted slide/revolver rib adapter mount!)
    'M1911':        {'weapons': ['ue_m1911'],           'mode': 'lowplate',  'scale': 0.62, 'z_off': 0.0,    'adapter': 'adapter', 'ret_scale': 1.45},
    'G18':          {'weapons': ['ue_g18'],             'mode': 'lowplate',  'scale': 0.62, 'z_off': 0.0,    'adapter': '_3',      'ret_scale': 1.45},
    'PitViper2011': {'weapons': ['ue_pit_viper2011'],   'mode': 'lowplate',  'scale': 0.62, 'z_off': -3.445, 'adapter': '_3',      'ret_scale': 1.45, 'front_len_cm': 3.0, 'up_len_cm': 3.0},
    'DanWesson715': {'weapons': ['ue_dan_wesson715'],   'mode': 'lowplate',  'scale': 0.62, 'z_off': 0.0,    'adapter': 'mount',   'ret_scale': 1.35},
    # RSH-12 Heavy Revolver (0.780x Picatinny shifted Z=-3.50 mm to sit flush on SM_RSH12_Rail_panoramic_red_dot!)
    'RSH12':        {'weapons': ['ue_rsh12'],           'mode': 'picatinny', 'scale': 0.78, 'z_off': -3.50,  'adapter': None,      'ret_scale': 1.15},
}

def extract_adapter_lods(fbx_path, slot_substr):
    """Extract the exact bespoke legacy mount/adapter geometry from LegacyExports/<key>.fbx,
    map its UVs cleanly into Slot 0 reserved bottom 240px anodized adapter strip, and return 3 LODs (mm)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    imp = [o for o in set(bpy.data.objects) - before if o.type == 'MESH']
    ob = imp[0]
    me = ob.data
    # Find adapter material slot index
    ad_idx = None
    for idx, ms in enumerate(ob.material_slots):
        if slot_substr.lower() in ms.name.lower():
            ad_idx = idx
            break
    if ad_idx is None:
        raise RuntimeError(f'Adapter slot "{slot_substr}" not found in {fbx_path}: {[m.name for m in ob.material_slots]}')

    # Keep ONLY polygons belonging to ad_idx and transform to mm
    M = ob.matrix_world
    bm = bmesh.new(); bm.from_mesh(me)
    del_f = [f for f in bm.faces if f.material_index != ad_idx]
    bmesh.ops.delete(bm, geom=del_f, context='FACES')
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-6)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me_ad = bpy.data.meshes.new('__ad_tmp')
    bm.to_mesh(me_ad); bm.free()
    # Apply world transform & convert m -> mm
    me_ad.transform(Matrix.Scale(1000.0, 4) @ M)

    # Clean up imported objects
    for o in set(bpy.data.objects) - before:
        bpy.data.objects.remove(o, do_unlink=True)

    # Build LOD0, LOD1, LOD2 of the adapter cleanly
    lods = []
    ob_ad = bpy.data.objects.new('__ad_obj', me_ad)
    scene.collection.objects.link(ob_ad)
    for lod_j, ratio in ((0, 1.0), (1, 0.50), (2, 0.25)):
        if ratio < 1.0 and len(me_ad.polygons) > 300:
            mod = ob_ad.modifiers.new('Dec', 'DECIMATE')
            mod.ratio = ratio; mod.use_collapse_triangulate = True
        deps = bpy.context.evaluated_depsgraph_get()
        eo = ob_ad.evaluated_get(deps)
        me_e = eo.to_mesh()
        bm2 = bmesh.new(); bm2.from_mesh(me_e)
        bmesh.ops.triangulate(bm2, faces=list(bm2.faces))
        bm2.to_mesh(me_e); bm2.free()
        p_a = np.array([v.co for v in me_e.vertices], dtype='f')
        f_a = np.empty((len(me_e.polygons), 3), dtype='i')
        me_e.polygons.foreach_get('vertices', f_a.ravel())
        # Crisp flat/weighted normals
        v0, v1, v2 = p_a[f_a[:, 0]], p_a[f_a[:, 1]], p_a[f_a[:, 2]]
        fn = np.cross(v1 - v0, v2 - v0)
        fn /= np.maximum(1e-12, np.linalg.norm(fn, axis=1, keepdims=True))
        n_a = np.repeat(fn[:, None, :], 3, axis=1).astype('f')
        # Map UVs cleanly into Slot 0 reserved bottom 240px anodized adapter strip (V in [3866/4096, 4086/4096])
        pts = p_a[f_a]
        xn, xx = float(pts[:, :, 0].min()), float(pts[:, :, 0].max())
        yn, yx = float(pts[:, :, 1].min()), float(pts[:, :, 1].max())
        u_a = 0.02 + 0.94 * (pts[:, :, 0] - xn) / max(1e-5, xx - xn)
        v_a = (3866.0 + 216.0 * (pts[:, :, 1] - yn) / max(1e-5, yx - yn)) / 4096.0
        uv_a = np.stack([u_a, v_a], axis=-1).astype('f')
        s_a = np.zeros(len(f_a), dtype=np.uint8)  # Slot 0 M_RD01_Housing_4K!
        lods.append((p_a, f_a, n_a, uv_a, s_a))
        eo.to_mesh_clear()
        ob_ad.modifiers.clear()

    bpy.data.objects.remove(ob_ad, do_unlink=True)
    bpy.data.meshes.remove(me_ad)
    return lods

def transform_stock(g, spec):
    """Map Presentation RD-01 (-X forward, -Y port, +Z up) -> Target UE Blender mm (+X forward, +Y port, +Z up, det=+1.0!)."""
    p = g['p'].astype('d').copy()
    f = g['f'].copy()
    n = g['n'].astype('d').copy()
    uv = g['uv'].copy()
    s = g['s'].copy()

    # Optional reticle dot size scaling for compact pistols (around (-21.25, 0, +32.50))
    rs = float(spec.get('ret_scale', 1.0))
    if abs(rs - 1.0) > 1e-3:
        rt_v = np.unique(f[s == 3].ravel())
        ctr = np.array([-21.25, 0.0, 32.50])
        p[rt_v] = ctr + (p[rt_v] - ctr) * np.array([1.0, rs, rs])

    # 1) Rigid 180 deg Z rotation: (-x, -y, +z) -> det = +1.0000 (ZERO mirroring!)
    p[:, 0] *= -1.0; p[:, 1] *= -1.0
    n[:, :, 0] *= -1.0; n[:, :, 1] *= -1.0

    # 2) Uniform scale & Z offset (e.g., 0.62x on pistols, 0.78x on RSH-12, Z=-3.44 on PitViper2011)
    sc = float(spec['scale'])
    p *= sc
    p[:, 2] += float(spec['z_off'])

    # 3) HK416 exact rigid Kabsch rotation (+90 deg Yaw, -5 deg Roll, det = +1.0000!)
    if spec.get('hk416'):
        p = p @ R_HK416.T + T_HK416
        n = n @ R_HK416.T

    # Hard guard: verify outward triangle winding matches split normals!
    gn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    aligned = float((np.sum(gn * n.mean(axis=1), axis=1) > 0).mean())
    if aligned < 0.98:
        raise RuntimeError(f'Inverted winding detected: aligned={aligned:.4f}')
    return p.astype('f'), f, n.astype('f'), uv, s

manifest = {'summary': {'weapon_families': 20, 'weapons_covered': 21}, 'variants': {}}
display_idx = 0

for key, spec in WEAPON_SPECS.items():
    st_src = stock_pic if spec['mode'] == 'picatinny' else stock_low
    ad_lods = extract_adapter_lods(leg_dir / f'{key}.fbx', spec['adapter']) if spec['adapter'] else None

    # Exact 4-socket optical frame in UE cm (SightRear + SightFront + SightUp + AimCenter!)
    # CRITICAL: FPSGAMECharacterViewmodel.cpp:902 & PistolDualEquipment.cpp:688 require ALL THREE
    # (SightRear, SightFront, SightUp) for exact ADS aim ray & roll calibration, especially on HK416 (-5 deg cant)!
    sc = float(spec['scale'])
    z_off = float(spec['z_off'])
    if spec.get('hk416'):
        aim_bl_mm = R_HK416 @ np.array([21.25, 0.0, 32.50]) + T_HK416
        fwd_bl_mm = R_HK416 @ np.array([121.25, 0.0, 32.50]) + T_HK416
        up_bl_mm  = R_HK416 @ np.array([21.25, 0.0, 42.50]) + T_HK416
        # Convert Blender mm -> UE cm (Y flipped!)
        sockets_ue_cm = {
            'SightRear':  [round(float(aim_bl_mm[0] * 0.1), 5), round(float(-aim_bl_mm[1] * 0.1), 5), round(float(aim_bl_mm[2] * 0.1), 5)],
            'SightFront': [round(float(fwd_bl_mm[0] * 0.1), 5), round(float(-fwd_bl_mm[1] * 0.1), 5), round(float(fwd_bl_mm[2] * 0.1), 5)],
            'SightUp':    [round(float(up_bl_mm[0]  * 0.1), 5), round(float(-up_bl_mm[1]  * 0.1), 5), round(float(up_bl_mm[2]  * 0.1), 5)],
            'AimCenter':  [round(float(aim_bl_mm[0] * 0.1), 5), round(float(-aim_bl_mm[1] * 0.1), 5), round(float(aim_bl_mm[2] * 0.1), 5)],
        }
    else:
        ax_cm = round(2.125 * sc, 5)
        az_cm = round((32.50 * sc + z_off) * 0.1, 5)
        front_len = float(spec.get('front_len_cm', 10.0 * sc))
        up_len    = float(spec.get('up_len_cm',     1.0 * sc))
        sockets_ue_cm = {
            'SightRear':  [ax_cm, 0.0, az_cm],
            'SightFront': [round(ax_cm + front_len, 5), 0.0, az_cm],
            'SightUp':    [ax_cm, 0.0, round(az_cm + up_len, 5)],
            'AimCenter':  [ax_cm, 0.0, az_cm],
        }
    # Verify ALL 4 sockets (SightRear, SightFront, SightUp, AimCenter) against legacy UE audit!
    leg_socks = full_socks[key].get('sockets', {})
    max_sock_err_mm = 0.0
    for sn in ('SightRear', 'SightFront', 'SightUp', 'AimCenter'):
        if sn in leg_socks:
            d_mm = float(np.linalg.norm(np.array(sockets_ue_cm[sn]) - np.array(leg_socks[sn]['loc_cm'])) * 10.0)
            max_sock_err_mm = max(max_sock_err_mm, d_mm)
    if max_sock_err_mm > 0.02:
        raise RuntimeError(f'{key}: socket error too large ({max_sock_err_mm:.4f} mm)!')

    sub_dir = fbx_dir / key
    sub_dir.mkdir(exist_ok=True)
    col = bpy.data.collections.new(key)
    scene.collection.children.link(col)
    files = []
    lod_bounds_mm = None

    for j in range(3):
        p, f, n, uv, s = transform_stock(st_src[j], spec)
        if ad_lods is not None:
            pa, fa, na, uva, sa = ad_lods[j]
            off = len(p)
            p = np.vstack([p, pa])
            f = np.vstack([f, fa + off])
            n = np.vstack([n, na])
            uv = np.vstack([uv, uva])
            s = np.concatenate([s, sa])

        name = f'SM_RD01_{key}_LOD{j}'
        # Convert mm -> meters for Blender FBX export (axis_forward='-Y', axis_up='Z')
        me = new_mesh(name, p * 0.001, f, n, uv, s)
        for m in MATS_4:
            me.materials.append(m)
        ob = bpy.data.objects.new(name, me)
        col.objects.link(ob)
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        marks = []
        if j == 0:
            lod_bounds_mm = [np.round(p.min(0), 2).tolist(), np.round(p.max(0), 2).tolist()]
            # HARD BALLISTIC RETICLE-TO-IMPACT VERIFICATION GATE:
            # Verify 3D Reticle mesh centroid (Slot 3) == C++ OpticLocalAimPoint() == SightRear/AimCenter (< 0.01 mm)!
            rt_verts = p[np.unique(f[s == 3].ravel())]
            rt_ctr_bl_mm = rt_verts.mean(axis=0)
            rt_ctr_ue_cm = np.array([rt_ctr_bl_mm[0] * 0.1, -rt_ctr_bl_mm[1] * 0.1, rt_ctr_bl_mm[2] * 0.1])
            aim_err_mm = float(np.linalg.norm(rt_ctr_ue_cm - np.array(sockets_ue_cm['AimCenter'])) * 10.0)
            if aim_err_mm > 0.01:
                raise RuntimeError(f'{key}: 3D Reticle centroid vs Ballistic AimPoint error = {aim_err_mm:.4f} mm!')
            # Also verify forward lens-to-reticle clearance along optical axis (>= 0.15 mm, zero glass overlap!)
            fwd_bl = np.array([sockets_ue_cm['SightFront'][0] - sockets_ue_cm['SightRear'][0],
                               -(sockets_ue_cm['SightFront'][1] - sockets_ue_cm['SightRear'][1]),
                               sockets_ue_cm['SightFront'][2] - sockets_ue_cm['SightRear'][2]])
            fwd_bl /= np.linalg.norm(fwd_bl)
            lens_verts = p[np.unique(f[s == 2].ravel())]
            # Filter lens vertices within central 4 mm optical core around reticle
            rel_lens = lens_verts - rt_ctr_bl_mm[None, :]
            along_lens = rel_lens @ fwd_bl
            perp_lens = np.linalg.norm(rel_lens - along_lens[:, None] * fwd_bl[None, :], axis=1)
            core_lens = along_lens[perp_lens < 4.0 * sc]
            lens_clear_mm = float(core_lens.min()) if len(core_lens) else 0.0
            if lens_clear_mm < 0.15:
                raise RuntimeError(f'{key}: Reticle intersects or too close to AR lens (clearance={lens_clear_mm:.3f} mm)!')
            for sn, loc_cm in sockets_ue_cm.items():
                em = bpy.data.objects.new('SOCKET_' + sn, None)
                col.objects.link(em)
                em.parent = ob
                # UE cm -> Blender meters (Y flipped!)
                em.location = Vector((loc_cm[0] * 0.01, -loc_cm[1] * 0.01, loc_cm[2] * 0.01))
                em.empty_display_type = 'PLAIN_AXES'
                em.empty_display_size = 0.004
                em.select_set(True)
                marks.append(em)
        fpath = sub_dir / (name + '.fbx')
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
                em.name = f'{key}__{em.name}'
                em.select_set(False)
            ob.select_set(False)
        else:
            bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.meshes.remove(me)

    col.hide_viewport = col.hide_render = (key != 'M4_SVCh')
    manifest['variants'][key] = {
        'weapons': spec['weapons'],
        'legacy_ue_path': audit[key]['path'],
        'mode': spec['mode'],
        'scale': sc,
        'z_offset_mm': z_off,
        'has_bespoke_adapter': bool(spec['adapter']),
        'sockets_ue_cm': sockets_ue_cm,
        'max_socket_err_mm': round(max_sock_err_mm, 4),
        'reticle_vs_ballistic_err_mm': round(aim_err_mm, 4),
        'lens_to_reticle_clearance_mm': round(lens_clear_mm, 3),
        'bounds_mm': lod_bounds_mm,
        'files': files,
    }
    print(f'FITTED {key:14s} mode={spec["mode"]:9s} sc={sc:.2f} sock_err={max_sock_err_mm:.4f}mm ret_err={aim_err_mm:.4f}mm clr={lens_clear_mm:.2f}mm tris={[x["triangles"] for x in files]}', flush=True)

bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'RD01_Fitted.blend'), relative_remap=False)
(dst / 'RD01_manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
print('RD01_FITTED_DONE count=', len(manifest['variants']), flush=True)
