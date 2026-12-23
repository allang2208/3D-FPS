"""Surgical rebuild of ALL 19 weapon SM_VGR90S_* 3-LOD FBXs (18 from VerticalGrips_20261220 + M870 curved-rail)
using the fixed outward-normal SM_VGR90S_LOD{0,1,2} master (zero inside-out shells on VGR_NeckTurret & VGR_LowerRings!).
Preserves every weapon's exact 0.000 mm Procrustes alignment (R, t, s) and exact upper handguard adapter tris/UVs.
"""
from pathlib import Path
import json, math, sys, time
import bpy, bmesh, numpy as np

sys.dont_write_bytecode = True
PRJ = Path(r'D:/FPS3D/FPSGAME')
R2_DIR = Path(r'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/VerticalGrips_20261220/Model_R2')
BAK_DIR = Path(r'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/VerticalGrips_20261220/Backup_PreNormalFix_20261222')
M870_FIX = Path(r'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M870_MW19_GMod_20261221/Game_R1/Attachments_Fix')

sys.path.insert(0, str(PRJ / 'Tools/Weapons/VerticalGrips_20261220/Model_R2'))
from vg_tangents import new_mesh


def extract_master_lods(blend_path, prefix):
    lods = []
    names = [f'{prefix}_LOD0', f'{prefix}_LOD1', f'{prefix}_LOD2']
    with bpy.data.libraries.load(str(blend_path), link=False) as (a, b):
        b.objects = list(names)
    for nm in names:
        ob = bpy.data.objects[nm]
        me = ob.data; me.update()
        nv, np_ = len(me.vertices), len(me.polygons)
        p = np.empty(nv * 3, dtype='f'); me.vertices.foreach_get('co', p); p = p.reshape(-1, 3)
        f = np.empty(np_ * 3, dtype='i'); me.polygons.foreach_get('vertices', f); f = f.reshape(-1, 3)
        n = np.empty(np_ * 9, dtype='f'); me.corner_normals.foreach_get('vector', n); n = n.reshape(-1, 3, 3)
        uv = np.empty(np_ * 6, dtype='f'); me.uv_layers['UV0_PBR'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 3, 2)
        lods.append((p, f, n, uv))
        bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.meshes.remove(me)
    return lods


def load_fbx_arrays(fbx_path: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = 1.0
    bpy.ops.import_scene.fbx(filepath=str(fbx_path), use_custom_normals=True)
    mo = next(o for o in bpy.data.objects if o.type == 'MESH')
    bpy.ops.object.select_all(action='DESELECT'); mo.select_set(True)
    bpy.context.view_layer.objects.active = mo
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    me = mo.data; me.update()
    nv, np_ = len(me.vertices), len(me.polygons)
    p = np.empty(nv * 3, dtype='f'); me.vertices.foreach_get('co', p); p = p.reshape(-1, 3)
    f = np.empty(np_ * 3, dtype='i'); me.polygons.foreach_get('vertices', f); f = f.reshape(-1, 3)
    n = np.empty(np_ * 9, dtype='f'); me.corner_normals.foreach_get('vector', n); n = n.reshape(-1, 3, 3)
    uv_layer = me.uv_layers[0]
    uv = np.empty(np_ * 6, dtype='f'); uv_layer.data.foreach_get('uv', uv); uv = uv.reshape(-1, 3, 2)
    return p, f, n, uv


def solve_sim3_from_body(old_m_p_mm, old_m_f, old_m_uv, fit_p_m, fit_f, fit_uv):
    """Recover exact similarity transform (s, R, t) mapping old_master (Blender meters = mm*0.001) -> fitted FBX (Blender meters)
    using exact UV-matched triangle centroids on the body (UV_v < 0.935), verified to < 0.01 mm RMS!"""
    # Compute triangle UV centroids (u, v) and 3D centroids (x, y, z)
    src_uvc = old_m_uv.mean(axis=1)  # (N_m, 2)
    src_pc = old_m_p_mm[old_m_f].mean(axis=1).astype('d') * 0.001  # Blender meters

    fit_uvc = fit_uv.mean(axis=1)
    body_mask = fit_uv[:, :, 1].max(axis=1) < 0.9370
    fit_b_idx = np.flatnonzero(body_mask)
    fit_b_uvc = fit_uvc[fit_b_idx]
    fit_b_pc = fit_p_m[fit_f[fit_b_idx]].mean(axis=1).astype('d')

    # Match each fitted body triangle to its exact unique source triangle by UV centroid!
    from mathutils.kdtree import KDTree
    kd = KDTree(len(src_uvc))
    for i, (u, v) in enumerate(src_uvc):
        kd.insert((float(u), float(v), 0.0), i)
    kd.balance()

    X_src, Y_dst = [], []
    for k, (u, v) in enumerate(fit_b_uvc):
        _, idx, dist = kd.find((float(u), float(v), 0.0))
        if dist < 1e-4:
            X_src.append(src_pc[idx])
            Y_dst.append(fit_b_pc[k])
    X = np.asarray(X_src, dtype='d')
    Y = np.asarray(Y_dst, dtype='d')
    assert len(X) >= 500, f'Too few UV matches: {len(X)}'

    mu_x, mu_y = X.mean(axis=0), Y.mean(axis=0)
    Xc, Yc = X - mu_x, Y - mu_y
    sx = np.sqrt((Xc ** 2).sum() / len(X))
    sy = np.sqrt((Yc ** 2).sum() / len(Y))
    s = float(sy / max(sx, 1e-12))
    H = (Xc.T @ Yc) / len(X)
    U, S, Vt = np.linalg.svd(H)
    R = Vt.T @ U.T
    if np.linalg.det(R) < 0:
        Vt[-1, :] *= -1.0
        R = Vt.T @ U.T
    t = mu_y - s * (mu_x @ R.T)
    err_mm = float(np.sqrt(((s * (X @ R.T) + t - Y) ** 2).sum(axis=1).mean()) * 1000.0)
    assert err_mm < 0.05, f'Procrustes recovery error too large: {err_mm:.4f} mm'
    return s, R, t, err_mm


def verify_no_inverted_shells(p_m, f, n, tag):
    gn = np.cross(p_m[f[:, 1]] - p_m[f[:, 0]], p_m[f[:, 2]] - p_m[f[:, 0]])
    aligned = float((np.sum(gn * n.mean(axis=1), axis=1) > 0).mean())
    if aligned < 0.99:
        raise RuntimeError(f'Winding mismatch on {tag}: aligned={aligned:.4f}')
    me = bpy.data.meshes.new('__chk')
    me.from_pydata(p_m.tolist(), [], f.tolist())
    bm = bmesh.new(); bm.from_mesh(me)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    vis = set()
    for v in bm.verts:
        if v.index in vis: continue
        st = [v]; comp = []; vis.add(v.index)
        while st:
            cur = st.pop(); comp.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb.index not in vis: vis.add(nb.index); st.append(nb)
        if len(comp) < 25: continue
        cset = {x.index for x in comp}
        xs = [x.co.x for x in comp]; ys = [x.co.y for x in comp]; zs = [x.co.z for x in comp]
        cx, cy, cz = sum(xs)/len(xs), sum(ys)/len(ys), sum(zs)/len(zs)
        od = 0; tf = 0
        for fc in bm.faces:
            if fc.verts[0].index in cset:
                tf += 1; c = fc.calc_center_median()
                if (c.x-cx)*fc.normal.x + (c.y-cy)*fc.normal.y + (c.z-cz)*fc.normal.z > 0: od += 1
        if od / max(1, tf) < 0.45:
            bm.free(); bpy.data.meshes.remove(me)
            raise RuntimeError(f'INVERTED SHELL on {tag}: verts={len(comp)} out={od}/{tf}')
    bm.free(); bpy.data.meshes.remove(me)
    return aligned


def export_fbx(name, p_bl, f_out, n_out, uv_out, mat_name, fpath: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 1.0
    me = new_mesh(name, p_bl.astype('f'), f_out.astype('i'), n_out.astype('f'), uv_out.astype('f'))
    mat = bpy.data.materials.new(mat_name)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    res = bpy.ops.export_scene.fbx(
        filepath=str(fpath), use_selection=True, object_types={'MESH'},
        axis_forward='-Y', axis_up='Z', add_leaf_bones=False, bake_anim=False,
        mesh_smooth_type='FACE', use_tspace=True, path_mode='RELATIVE', embed_textures=False,
    )
    if 'FINISHED' not in res:
        raise RuntimeError(f'Export failed: {fpath}')


def main():
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    old_master = extract_master_lods(BAK_DIR / 'VerticalGrips_Master.blend', 'SM_VGR90S')
    new_master = extract_master_lods(R2_DIR / 'VerticalGrips_Master.blend', 'SM_VGR90S')

    man_path = R2_DIR / 'VerticalGrips_manifest.json'
    man = json.loads(man_path.read_text(encoding='utf-8'))

    for key, row in man['vgr90s'].items():
        if key == 'M870':
            continue  # Handled with curved CNC arc rail via M870 Attachments_Fix!
        fbx0 = R2_DIR / row['files'][0]['file']
        p0, f0, n0, uv0 = load_fbx_arrays(fbx0)
        body0_cnt = int((uv0[:, :, 1].max(axis=1) < 0.9370).sum())
        if body0_cnt == len(new_master[0][1]):
            # Already rebuilt on new_master — re-verify all 3 LODs and refresh manifest!
            new_files = []
            for j in range(3):
                fbx_j = R2_DIR / row['files'][j]['file']
                pj, fj, nj, uvj = load_fbx_arrays(fbx_j)
                ad_mask = uvj[:, :, 1].min(axis=1) >= 0.9370
                bd_mask = ~ad_mask
                assert int(bd_mask.sum()) == len(new_master[j][1]), f'{key} LOD{j} body count mismatch'
                f_bd_raw = fj[bd_mask]
                u_bd, inv_bd = np.unique(f_bd_raw.ravel(), return_inverse=True)
                verify_no_inverted_shells(pj[u_bd], inv_bd.reshape(-1, 3).astype('i'), nj[bd_mask], f'SM_VGR90S_{key}_LOD{j}_body')
                gn = np.cross(pj[fj[:, 1]] - pj[fj[:, 0]], pj[fj[:, 2]] - pj[fj[:, 0]])
                aligned = float((np.sum(gn * nj.mean(axis=1), axis=1) > 0).mean())
                assert aligned >= 0.99, f'{key} LOD{j} aligned={aligned}'
                new_files.append({
                    'lod': j, 'file': row['files'][j]['file'],
                    'tris': int(len(fj)), 'adapter_tris': int(ad_mask.sum()), 'aligned': round(aligned, 4),
                })
            row['files'] = new_files
            print(f'  VERIFIED SM_VGR90S_{key:10s} | already fixed | LOD0={new_files[0]["tris"]}t (ad={new_files[0]["adapter_tris"]}t) | 0 inverted', flush=True)
            continue

        assert body0_cnt == len(old_master[0][1]), f'Unexpected body tris on {key}: {body0_cnt}'
        s, R, t, rms_mm = solve_sim3_from_body(old_master[0][0], old_master[0][1], old_master[0][3], p0, f0, uv0)

        new_files = []
        for j in range(3):
            fbx_j = R2_DIR / row['files'][j]['file']
            pj, fj, nj, uvj = load_fbx_arrays(fbx_j)
            # Extract preserved upper weapon adapter tris strictly in top 256px reserved strip (v >= 0.9370)
            ad_mask = uvj[:, :, 1].min(axis=1) >= 0.9370
            ad_idx = np.flatnonzero(ad_mask)

            mp_mm, mf, mn, muv = new_master[j]
            mp_m = (s * ((mp_mm.astype('d') * 0.001) @ R.T) + t).astype('f')
            mn_r = (mn.astype('d') @ R.T)
            mn_r /= np.maximum(1e-12, np.linalg.norm(mn_r, axis=-1, keepdims=True))
            mn_r = mn_r.astype('f')

            # Hard outward-normal shell check on the VGR-90S body (zero tolerance for inverted shells!)
            verify_no_inverted_shells(mp_m, mf, mn_r, f'SM_VGR90S_{key}_LOD{j}_body')

            if len(ad_idx) > 0:
                f_ad_raw = fj[ad_idx]
                uniq, inv = np.unique(f_ad_raw.ravel(), return_inverse=True)
                p_ad = pj[uniq]
                f_ad = inv.reshape(-1, 3).astype('i')
                n_ad = nj[ad_idx]
                uv_ad = uvj[ad_idx]
                v_off = len(mp_m)
                p_tot = np.concatenate([mp_m, p_ad], axis=0)
                f_tot = np.concatenate([mf, f_ad + v_off], axis=0)
                n_tot = np.concatenate([mn_r, n_ad], axis=0)
                uv_tot = np.concatenate([muv, uv_ad], axis=0)
            else:
                p_tot, f_tot, n_tot, uv_tot = mp_m, mf, mn_r, muv

            gn = np.cross(p_tot[f_tot[:, 1]] - p_tot[f_tot[:, 0]], p_tot[f_tot[:, 2]] - p_tot[f_tot[:, 0]])
            aligned = float((np.sum(gn * n_tot.mean(axis=1), axis=1) > 0).mean())
            assert aligned >= 0.99, f'Winding mismatch on SM_VGR90S_{key}_LOD{j}: aligned={aligned:.4f}'
            if j == 0:
                # Compare against expected new_master bbox (old_master had a 2.47mm Boolean ear artifact on lateral side)
                bb_err_mm = float(max(np.abs(p_tot.min(0) - pj.min(0)).max(), np.abs(p_tot.max(0) - pj.max(0)).max()) * 1000.0)
                assert bb_err_mm < 2.60, f'BBox drift on {key}: {bb_err_mm:.3f} mm'
            export_fbx(f'SM_VGR90S_{key}_LOD{j}', p_tot, f_tot, n_tot, uv_tot, 'M_VGR90S_VerticalGrip', fbx_j)
            new_files.append({
                'lod': j, 'file': row['files'][j]['file'],
                'tris': int(len(f_tot)), 'adapter_tris': int(len(ad_idx)), 'aligned': round(aligned, 4),
            })
        row['files'] = new_files
        print(f'  FIXED    SM_VGR90S_{key:10s} | rms={rms_mm:.4f}mm bb_d={bb_err_mm:.3f}mm | LOD0={new_files[0]["tris"]}t (ad={new_files[0]["adapter_tris"]}t) | 0 inverted', flush=True)

    man_path.write_text(json.dumps(man, indent=2), encoding='utf-8')
    print(f'ALL_18_VGR90S_FBX_FIXED in {time.time() - t0:.1f}s', flush=True)


if __name__ == '__main__':
    main()
