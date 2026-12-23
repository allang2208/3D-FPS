"""HX-10 (holographic R3) Model R2 | Step 5: Fit HX-10 to ALL 20 Weapons (9 Unique 3-LOD UE StaticMesh Variants),
build HX10_Fitted.blend, export 27 3-LOD multi-slot FBX files (preserving exact SightRear/SightFront/SightUp/AimCenter
sockets + hard ballistic reticle-to-impact & eye-facing normal verification gates), and write HX10_manifest.json.
"""
import sys, json
from pathlib import Path
import bpy, bmesh, numpy as np
from mathutils import Vector, Matrix

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from hx_tangents import new_mesh

args = sys.argv[sys.argv.index('--') + 1:]
dst, work, leg_dir = Path(args[0]).resolve(), Path(args[1]).resolve(), Path(args[2]).resolve()
fbx_dir = dst / 'FBX'
fbx_dir.mkdir(parents=True, exist_ok=True)

audit = json.loads((leg_dir / 'legacy_px_hx_audit.json').read_text(encoding='utf-8'))['HX10']

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0
scene.unit_settings.length_unit = 'MILLIMETERS'

with bpy.data.libraries.load(str(dst / 'HX10_Master.blend'), link=False) as (a, b):
    b.materials = ['M_HX10_Housing_4K', 'M_HX10_Controls_4K', 'M_HX10_Lens_AR', 'M_HX10_Reticle']
MATS_4 = [bpy.data.materials[n] for n in ('M_HX10_Housing_4K', 'M_HX10_Controls_4K', 'M_HX10_Lens_AR', 'M_HX10_Reticle')]

stock_pic = [dict(np.load(work / f'stock_picatinny_{j}.npz')) for j in range(3)]
stock_low = [dict(np.load(work / f'stock_lowplate_{j}.npz'))  for j in range(3)]

# Exact HK416 top Picatinny rail crown transform (Blender mm, det=+1.0000!)
# Same exact rail crown as RD-01 & PX-20 -> ZERO receiver sink, ZERO gap, and SightRear/Front/Up match exact optic axis!
R_HK416 = np.array([
    [ 0.0,        -0.99619470, -0.08715574],
    [ 1.0,         0.0,         0.0       ],
    [ 0.0,        -0.08715574,  0.99619470],
], dtype='d')
T_HK416 = np.array([47.6287, 260.0899, 17.0547], dtype='d')

# Exact AKM factory/BlackFalcon side dovetail bridge transform (Blender mm, det=+1.0000!):
# Rotates +X_ue -> +Y_ue (+90 deg yaw) and seats LowPlate Z=0 flush onto AKM_Soviet_MountSteel top (Z=113.0 mm)!
# Maps canonical SightRear (-6.53782, 0, 51.75324) -> Blender (+0.80, -48.46218, +164.75324) == UE (+0.08, +4.846218, +16.475324) cm!
R_AKM = np.array([
    [ 0.0,  1.0,  0.0],
    [-1.0,  0.0,  0.0],
    [ 0.0,  0.0,  1.0],
], dtype='d')
T_AKM = np.array([0.80, -55.00, 113.00], dtype='d')

OPT_X_PRES = 6.53782
OPT_Z_PRES = 51.75324

# 9 Unique UE StaticMesh Variants covering ALL 20 holographic weapons (plus AKMRedRidge uses Picatinny!):
VARIANTS = {
    'Picatinny': {
        'weapons': [
            'ue_m4a1', 'ue_svch', 'ue_akm (RedRidge)', 'ue_qbz191', 'ue_a762', 'ue_svd',
            'ue_pkm_lowpoly', 'ue_lmg201', 'ue_m249', 'ue_m24',
            'ue_saiga12k', 'ue_super90', 'ue_m870',
        ],
        'mode': 'picatinny', 'scale': 1.00, 'z_off': 0.0, 'adapter_fbx': None, 'adapter_slot': None, 'ret_scale': 1.00,
    },
    'AKM': {
        'weapons': ['ue_akm (Factory/BlackFalcon)'],
        'mode': 'lowplate', 'scale': 1.00, 'z_off': 0.0, 'adapter_fbx': 'HX10/AKM.fbx', 'adapter_slot': 'mount', 'ret_scale': 1.00, 'akm': True,
    },
    'HK416': {
        'weapons': ['ue_hk416'],
        'mode': 'picatinny', 'scale': 1.00, 'z_off': 0.0, 'adapter_fbx': None, 'adapter_slot': None, 'ret_scale': 1.00, 'hk416': True,
    },
    'M16A2': {
        'weapons': ['ue_m16a2'],
        'mode': 'lowplate', 'scale': 1.00, 'z_off': 0.0, 'adapter_fbx': 'HX10/M16A2.fbx', 'adapter_slot': 'mount', 'ret_scale': 1.00,
    },
    'ASH12': {
        'weapons': ['ue_ash12'],
        'mode': 'lowplate', 'scale': 1.00, 'z_off': 0.0, 'adapter_fbx': 'HX10/ASH12.fbx', 'adapter_slot': 'shoe', 'ret_scale': 1.00,
    },
    'M1911': {
        'weapons': ['ue_m1911'],
        'mode': 'lowplate', 'scale': 0.55, 'z_off': 0.0, 'adapter_fbx': 'HX10/M1911.fbx', 'adapter_slot': 'adapter', 'ret_scale': 1.18,
    },
    'G18': {
        'weapons': ['ue_g18'],
        'mode': 'lowplate', 'scale': 0.55, 'z_off': 0.0, 'adapter_fbx': 'HX10/G18.fbx', 'adapter_slot': 'attachmentfinish', 'ret_scale': 1.18,
    },
    'PitViper2011': {
        'weapons': ['ue_pit_viper2011'],
        'mode': 'lowplate', 'scale': 0.55, 'z_off': -3.26928, 'adapter_fbx': 'HX10/PitViper2011.fbx', 'adapter_slot': 'pitviper2011', 'ret_scale': 1.18,
        'front_len_cm': 3.0, 'up_len_cm': 3.0,
    },
    'DanWesson715': {
        'weapons': ['ue_dan_wesson715'],
        'mode': 'lowplate', 'scale': 0.55, 'z_off': 0.0, 'adapter_fbx': 'HX10/DanWesson715.fbx', 'adapter_slot': 'mount', 'ret_scale': 1.15,
    },
}

def extract_adapter_lods(fbx_path, slot_substr):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    imp = [o for o in set(bpy.data.objects) - before if o.type == 'MESH']
    ob = imp[0]
    me = ob.data
    ad_idx = None
    for idx, ms in enumerate(ob.material_slots):
        if slot_substr.lower() in ms.name.lower():
            ad_idx = idx
            break
    if ad_idx is None:
        raise RuntimeError(f'Adapter slot "{slot_substr}" not found in {fbx_path}: {[m.name for m in ob.material_slots]}')

    M = ob.matrix_world
    bm = bmesh.new(); bm.from_mesh(me)
    del_f = [f for f in bm.faces if f.material_index != ad_idx]
    bmesh.ops.delete(bm, geom=del_f, context='FACES')
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-6)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me_ad = bpy.data.meshes.new('__ad_tmp')
    bm.to_mesh(me_ad); bm.free()
    me_ad.transform(Matrix.Scale(1000.0, 4) @ M)

    for o in set(bpy.data.objects) - before:
        bpy.data.objects.remove(o, do_unlink=True)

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
        v0, v1, v2 = p_a[f_a[:, 0]], p_a[f_a[:, 1]], p_a[f_a[:, 2]]
        fn = np.cross(v1 - v0, v2 - v0)
        fn /= np.maximum(1e-12, np.linalg.norm(fn, axis=1, keepdims=True))
        n_a = np.repeat(fn[:, None, :], 3, axis=1).astype('f')
        pts = p_a[f_a]
        xn, xx = float(pts[:, :, 0].min()), float(pts[:, :, 0].max())
        yn, yx = float(pts[:, :, 1].min()), float(pts[:, :, 1].max())
        u_a = 0.02 + 0.94 * (pts[:, :, 0] - xn) / max(1e-5, xx - xn)
        v_a = (3866.0 + 216.0 * (pts[:, :, 1] - yn) / max(1e-5, yx - yn)) / 4096.0
        uv_a = np.stack([u_a, v_a], axis=-1).astype('f')
        s_a = np.zeros(len(f_a), dtype=np.uint8)
        lods.append((p_a, f_a, n_a, uv_a, s_a))
        eo.to_mesh_clear()
        ob_ad.modifiers.clear()

    bpy.data.objects.remove(ob_ad, do_unlink=True)
    bpy.data.meshes.remove(me_ad)
    return lods

def transform_stock(g, spec):
    p = g['p'].astype('d').copy()
    f = g['f'].copy()
    n = g['n'].astype('d').copy()
    uv = g['uv'].copy()
    s = g['s'].copy()

    # Optional reticle plane scaling for compact 0.55x pistols
    rs = float(spec.get('ret_scale', 1.0))
    if abs(rs - 1.0) > 1e-3:
        rt_v = np.unique(f[s == 3].ravel())
        ctr = np.array([OPT_X_PRES, 0.0, OPT_Z_PRES])
        p[rt_v] = ctr + (p[rt_v] - ctr) * np.array([1.0, rs, rs])

    # 1) Rigid 180 deg Z rotation: Presentation (-X front, -Y port) -> UE Blender (+X front, +Y port, det=+1.0!)
    p[:, 0] *= -1.0; p[:, 1] *= -1.0
    n[:, :, 0] *= -1.0; n[:, :, 1] *= -1.0

    # 2) Uniform scale & Z offset (e.g. 0.55x on pistols, Z=-3.26928 mm on PitViper2011)
    sc = float(spec['scale'])
    p *= sc
    p[:, 2] += float(spec['z_off'])

    # 3) Bespoke rigid rotations (HK416 canted rail / AKM side dovetail bridge)
    if spec.get('hk416'):
        p = p @ R_HK416.T + T_HK416
        n = n @ R_HK416.T
    elif spec.get('akm'):
        p = p @ R_AKM.T + T_AKM
        n = n @ R_AKM.T

    gn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    aligned = float((np.sum(gn * n.mean(axis=1), axis=1) > 0).mean())
    if aligned < 0.98:
        raise RuntimeError(f'Inverted winding detected: aligned={aligned:.4f}')
    return p.astype('f'), f, n.astype('f'), uv, s

manifest = {'summary': {'unique_meshes': len(VARIANTS), 'weapons_covered': 20}, 'variants': {}}

for key, spec in VARIANTS.items():
    st_src = stock_pic if spec['mode'] == 'picatinny' else stock_low
    ad_lods = extract_adapter_lods(leg_dir / spec['adapter_fbx'], spec['adapter_slot']) if spec['adapter_fbx'] else None

    sc = float(spec['scale'])
    z_off = float(spec['z_off'])
    if spec.get('hk416'):
        rear_bl  = R_HK416 @ np.array([-OPT_X_PRES, 0.0, OPT_Z_PRES]) + T_HK416
        front_bl = R_HK416 @ np.array([-OPT_X_PRES + 100.0, 0.0, OPT_Z_PRES]) + T_HK416
        up_bl    = R_HK416 @ np.array([-OPT_X_PRES, 0.0, OPT_Z_PRES + 10.0]) + T_HK416
        sockets_ue_cm = {
            'SightRear':  [round(float(rear_bl[0]  * 0.1), 5), round(float(-rear_bl[1]  * 0.1), 5), round(float(rear_bl[2]  * 0.1), 5)],
            'SightFront': [round(float(front_bl[0] * 0.1), 5), round(float(-front_bl[1] * 0.1), 5), round(float(front_bl[2] * 0.1), 5)],
            'SightUp':    [round(float(up_bl[0]    * 0.1), 5), round(float(-up_bl[1]    * 0.1), 5), round(float(up_bl[2]    * 0.1), 5)],
            'AimCenter':  [round(float(rear_bl[0]  * 0.1), 5), round(float(-rear_bl[1]  * 0.1), 5), round(float(rear_bl[2]  * 0.1), 5)],
        }
    elif spec.get('akm'):
        rear_bl  = R_AKM @ np.array([-OPT_X_PRES, 0.0, OPT_Z_PRES]) + T_AKM
        front_bl = R_AKM @ np.array([-OPT_X_PRES + 100.0, 0.0, OPT_Z_PRES]) + T_AKM
        up_bl    = R_AKM @ np.array([-OPT_X_PRES, 0.0, OPT_Z_PRES + 10.0]) + T_AKM
        sockets_ue_cm = {
            'SightRear':  [round(float(rear_bl[0]  * 0.1), 5), round(float(-rear_bl[1]  * 0.1), 5), round(float(rear_bl[2]  * 0.1), 5)],
            'SightFront': [round(float(front_bl[0] * 0.1), 5), round(float(-front_bl[1] * 0.1), 5), round(float(front_bl[2] * 0.1), 5)],
            'SightUp':    [round(float(up_bl[0]    * 0.1), 5), round(float(-up_bl[1]    * 0.1), 5), round(float(up_bl[2]    * 0.1), 5)],
            'AimCenter':  [round(float(rear_bl[0]  * 0.1), 5), round(float(-rear_bl[1]  * 0.1), 5), round(float(rear_bl[2]  * 0.1), 5)],
        }
        # Verify exact AKMAttachment::HoloPointCM = (0.08, 4.846218, 16.475324) cm!
        akm_err = float(np.linalg.norm(np.array(sockets_ue_cm['SightRear']) - np.array([0.08, 4.846218, 16.475324])) * 10.0)
        if akm_err > 0.02:
            raise RuntimeError(f'AKM HX-10 SightRear error = {akm_err:.4f} mm!')
    else:
        ax_cm = round(-OPT_X_PRES * sc * 0.1, 5)
        az_cm = round((OPT_Z_PRES * sc + z_off) * 0.1, 5)
        front_len = float(spec.get('front_len_cm', 10.0 * sc))
        up_len    = float(spec.get('up_len_cm',     1.0 * sc))
        sockets_ue_cm = {
            'SightRear':  [ax_cm, 0.0, az_cm],
            'SightFront': [round(ax_cm + front_len, 5), 0.0, az_cm],
            'SightUp':    [ax_cm, 0.0, round(az_cm + up_len, 5)],
            'AimCenter':  [ax_cm, 0.0, az_cm],
        }
        # Verify against legacy AimCenter where available
        if key in audit and 'AimCenter' in audit[key].get('sockets', {}):
            leg_ac = np.array(audit[key]['sockets']['AimCenter']['loc_cm'])
            d_err = float(np.linalg.norm(np.array(sockets_ue_cm['AimCenter']) - leg_ac) * 10.0)
            if d_err > 0.02:
                raise RuntimeError(f'{key}: AimCenter mismatch vs legacy = {d_err:.4f} mm!')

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

        name = f'SM_HX10_{key}_LOD{j}'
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
            # HARD BALLISTIC RETICLE GATE:
            # 1) Reticle centroid == AimCenter (< 0.01 mm)
            # 2) Reticle face normal points directly toward shooter (-SightForward, dot < -0.999)
            rt_f = f[s == 3]
            rt_verts = p[np.unique(rt_f.ravel())]
            rt_ctr_bl = rt_verts.mean(axis=0)
            rt_ctr_ue = np.array([rt_ctr_bl[0] * 0.1, -rt_ctr_bl[1] * 0.1, rt_ctr_bl[2] * 0.1])
            aim_err_mm = float(np.linalg.norm(rt_ctr_ue - np.array(sockets_ue_cm['AimCenter'])) * 10.0)
            if aim_err_mm > 0.01:
                raise RuntimeError(f'{key}: Reticle centroid vs AimCenter error = {aim_err_mm:.4f} mm!')
            fwd_bl = np.array([
                sockets_ue_cm['SightFront'][0] - sockets_ue_cm['SightRear'][0],
                -(sockets_ue_cm['SightFront'][1] - sockets_ue_cm['SightRear'][1]),
                sockets_ue_cm['SightFront'][2] - sockets_ue_cm['SightRear'][2],
            ])
            fwd_bl /= np.linalg.norm(fwd_bl)
            rt_n = n[s == 3].mean(axis=(0, 1))
            rt_n /= np.linalg.norm(rt_n)
            eye_dot = float(np.dot(rt_n, -fwd_bl))
            if eye_dot < 0.999:
                raise RuntimeError(f'{key}: Reticle normal NOT eye-facing (dot={eye_dot:.4f})!')
            for sn, loc_cm in sockets_ue_cm.items():
                em = bpy.data.objects.new('SOCKET_' + sn, None)
                col.objects.link(em)
                em.parent = ob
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

    col.hide_viewport = col.hide_render = (key != 'Picatinny')
    manifest['variants'][key] = {
        'weapons': spec['weapons'],
        'mode': spec['mode'],
        'scale': sc,
        'z_offset_mm': z_off,
        'has_bespoke_adapter': bool(spec['adapter_fbx']),
        'sockets_ue_cm': sockets_ue_cm,
        'reticle_vs_ballistic_err_mm': round(aim_err_mm, 4),
        'reticle_eye_facing_dot': round(eye_dot, 5),
        'bounds_mm': lod_bounds_mm,
        'files': files,
    }
    print(f'HX10 FITTED {key:13s} mode={spec["mode"]:9s} sc={sc:.2f} ret_err={aim_err_mm:.4f}mm eye={eye_dot:.4f} tris={[x["triangles"] for x in files]}', flush=True)

bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'HX10_Fitted.blend'), relative_remap=False)
(dst / 'HX10_manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
print('HX10_FITTED_DONE count=', len(manifest['variants']), flush=True)
