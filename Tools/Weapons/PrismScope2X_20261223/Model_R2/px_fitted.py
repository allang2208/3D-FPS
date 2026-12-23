"""PX-20 (prism_scope_2x) Model R2 | Step 5: Fit PX-20 to ALL 17 Weapons (4 Unique 3-LOD UE StaticMesh Variants),
build PX20_Fitted.blend, export 12 3-LOD multi-slot FBX files (preserving exact SightRear/SightFront/SightUp/AimCenter
sockets + exact Scope2X_Glass PiP ocular alignment), and write PX20_manifest.json.
"""
import sys, json
from pathlib import Path
import bpy, bmesh, numpy as np
from mathutils import Vector, Matrix

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from px_tangents import new_mesh

args = sys.argv[sys.argv.index('--') + 1:]
dst, work, leg_dir = Path(args[0]).resolve(), Path(args[1]).resolve(), Path(args[2]).resolve()
fbx_dir = dst / 'FBX'
fbx_dir.mkdir(parents=True, exist_ok=True)

audit = json.loads((leg_dir / 'legacy_px_hx_audit.json').read_text(encoding='utf-8'))['PX20']

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0
scene.unit_settings.length_unit = 'MILLIMETERS'

with bpy.data.libraries.load(str(dst / 'PX20_Master.blend'), link=False) as (a, b):
    b.materials = ['M_PX20_Housing_4K', 'M_PX20_Controls_4K', 'Scope2X_Glass', 'Scope2X_Reticle']
MATS_4 = [bpy.data.materials[n] for n in ('M_PX20_Housing_4K', 'M_PX20_Controls_4K', 'Scope2X_Glass', 'Scope2X_Reticle')]

stock_pic = [dict(np.load(work / f'stock_picatinny_{j}.npz')) for j in range(3)]
stock_low = [dict(np.load(work / f'stock_lowplate_{j}.npz'))  for j in range(3)]

# Exact HK416 rigid transform (Blender mm: +X canonical -> HK416 canted -5 deg + 90 deg yaw)
# Solved to 0.2 micron against SM_HK416_prism_scope_2x.uasset!
R_HK416 = np.array([
    [ 0.0,        -0.99619470, -0.08715574],
    [ 1.0,         0.0,         0.0       ],
    [ 0.0,        -0.08715574,  0.99619470],
], dtype='d')
T_HK416 = np.array([47.6287, 260.0899, 17.0547], dtype='d')

# 4 Unique UE StaticMesh Variants covering ALL 17 prism_scope_2x weapons:
VARIANTS = {
    'Picatinny': {
        'weapons': [
            'ue_m4a1', 'ue_svch', 'ue_akm', 'ue_qbz191', 'ue_a762', 'ue_svd',
            'ue_pkm_lowpoly', 'ue_lmg201', 'ue_m249', 'ue_m24',
            'ue_saiga12k', 'ue_super90', 'ue_m870', 'ue_rsh12',
        ],
        'mode': 'picatinny', 'adapter_fbx': None, 'adapter_slot': None, 'hk416': False,
    },
    'HK416': {
        'weapons': ['ue_hk416'],
        'mode': 'picatinny', 'adapter_fbx': None, 'adapter_slot': None, 'hk416': True,
    },
    'M16A2': {
        'weapons': ['ue_m16a2'],
        'mode': 'lowplate', 'adapter_fbx': 'PX20/M16A2.fbx', 'adapter_slot': 'mount', 'hk416': False,
    },
    'ASH12': {
        'weapons': ['ue_ash12'],
        'mode': 'lowplate', 'adapter_fbx': 'PX20/ASH12.fbx', 'adapter_slot': 'shoe', 'hk416': False,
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

    # Rigid 180 deg Z rotation: Presentation (-X front, -Y port) -> UE Blender (+X front, +Y port, det=+1.0!)
    p[:, 0] *= -1.0; p[:, 1] *= -1.0
    n[:, :, 0] *= -1.0; n[:, :, 1] *= -1.0

    if spec.get('hk416'):
        p = p @ R_HK416.T + T_HK416
        n = n @ R_HK416.T

    gn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    aligned = float((np.sum(gn * n.mean(axis=1), axis=1) > 0).mean())
    if aligned < 0.98:
        raise RuntimeError(f'Inverted winding detected: aligned={aligned:.4f}')
    return p.astype('f'), f, n.astype('f'), uv, s

manifest = {'summary': {'unique_meshes': len(VARIANTS), 'weapons_covered': 17}, 'variants': {}}

for key, spec in VARIANTS.items():
    st_src = stock_pic if spec['mode'] == 'picatinny' else stock_low
    ad_lods = extract_adapter_lods(leg_dir / spec['adapter_fbx'], spec['adapter_slot']) if spec['adapter_fbx'] else None

    if spec.get('hk416'):
        rear_bl  = R_HK416 @ np.array([-61.50, 0.0, 40.00]) + T_HK416
        front_bl = R_HK416 @ np.array([ 61.00, 0.0, 40.00]) + T_HK416
        up_bl    = R_HK416 @ np.array([-61.50, 0.0, 50.00]) + T_HK416
        sockets_ue_cm = {
            'SightRear':  [round(float(rear_bl[0]  * 0.1), 5), round(float(-rear_bl[1]  * 0.1), 5), round(float(rear_bl[2]  * 0.1), 5)],
            'SightFront': [round(float(front_bl[0] * 0.1), 5), round(float(-front_bl[1] * 0.1), 5), round(float(front_bl[2] * 0.1), 5)],
            'SightUp':    [round(float(up_bl[0]    * 0.1), 5), round(float(-up_bl[1]    * 0.1), 5), round(float(up_bl[2]    * 0.1), 5)],
            'AimCenter':  [round(float(rear_bl[0]  * 0.1), 5), round(float(-rear_bl[1]  * 0.1), 5), round(float(rear_bl[2]  * 0.1), 5)],
        }
        # Verify against legacy HK416 SightRear (< 0.02 mm!)
        leg_sr = np.array(audit['HK416']['sockets']['SightRear']['loc_cm'])
        hk_err = float(np.linalg.norm(np.array(sockets_ue_cm['SightRear']) - leg_sr) * 10.0)
        if hk_err > 0.02:
            raise RuntimeError(f'HK416 PX-20 SightRear error = {hk_err:.4f} mm!')
    else:
        sockets_ue_cm = {
            'SightRear':  [-6.15, 0.0, 4.00],
            'SightFront': [ 6.10, 0.0, 4.00],
            'SightUp':    [-6.15, 0.0, 5.00],
            'AimCenter':  [-6.15, 0.0, 4.00],
        }

    # Verify NominalLength == 12.25 cm exact!
    nom_len = float(np.linalg.norm(np.array(sockets_ue_cm['SightFront']) - np.array(sockets_ue_cm['SightRear'])))
    if abs(nom_len - 12.25) > 0.002:
        raise RuntimeError(f'{key}: NominalLength={nom_len:.4f} cm != 12.25 cm!')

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

        name = f'SM_PX20_{key}_LOD{j}'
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
            # Verify rear ocular PiP glass center sits cleanly on optical axis within 0.35 cm of SightRear!
            sr_bl = np.array([sockets_ue_cm['SightRear'][0]*10.0, -sockets_ue_cm['SightRear'][1]*10.0, sockets_ue_cm['SightRear'][2]*10.0])
            sf_bl = np.array([sockets_ue_cm['SightFront'][0]*10.0, -sockets_ue_cm['SightFront'][1]*10.0, sockets_ue_cm['SightFront'][2]*10.0])
            fwd_bl = (sf_bl - sr_bl); fwd_bl /= np.linalg.norm(fwd_bl)
            g_verts = p[np.unique(f[s == 2].ravel())]
            along_g = (g_verts - sr_bl[None, :]) @ fwd_bl
            ocu_mask = along_g < 10.0  # rear ocular vertices inside Depth=10mm!
            if not ocu_mask.any():
                raise RuntimeError(f'{key}: No ocular glass vertices found within PiP Depth!')
            ocu_ctr = g_verts[ocu_mask].mean(axis=0)
            perp_err = float(np.linalg.norm((ocu_ctr - sr_bl) - ((ocu_ctr - sr_bl) @ fwd_bl) * fwd_bl))
            if perp_err > 0.02:
                raise RuntimeError(f'{key}: Ocular glass off-axis error={perp_err:.4f} mm!')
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
        'has_bespoke_adapter': bool(spec['adapter_fbx']),
        'sockets_ue_cm': sockets_ue_cm,
        'nominal_length_cm': round(nom_len, 4),
        'ocular_axis_err_mm': round(perp_err, 4),
        'bounds_mm': lod_bounds_mm,
        'files': files,
    }
    print(f'PX20 FITTED {key:10s} mode={spec["mode"]:9s} nom={nom_len:.2f}cm axis_err={perp_err:.4f}mm tris={[x["triangles"] for x in files]}', flush=True)

bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'PX20_Fitted.blend'), relative_remap=False)
(dst / 'PX20_manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
print('PX20_FITTED_DONE count=', len(manifest['variants']), flush=True)
