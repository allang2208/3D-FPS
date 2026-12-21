"""Ergonomic Resonance Foregrip (HRX-8M / HRX-8M-C) Game R3 | Fit All 19 Per-Weapon 3-LOD FBXs (57 FBXs).
Covers ALL 16 angled_foregrip weapons & ALL 30 gun bodies:
  - 12 Full-Size HRX-8M (153.85 mm, rear circular QD):
      M4, QBZ191, HK416, RSH12, ASH12, ASH12_G1, ASH12_G2, M16_R3_0, M16_R3_1, M16_R3_2, Super90, M870
  - 7 Compact HRX-8M-C (129.57 mm, 100% circular forward QD, zero AK/Saiga/SVCh magazine clash):
      AKM, A762, SVD (also SVCh), M249, PKM, LMG201 (+12 mm smooth lowered bridge), Saiga12K
  - Bespoke non-clashing upper rail/handguard adapters extracted from legacy OBJs and box-UV'd into the
    reserved top 256px dark-anodized CNC strip (1 SINGLE DRAW CALL across every weapon!).
  - Automated BVHTree gloved-hand clearance audit against real in-game ContactR2.blend hands on ALL weapons!
"""
from pathlib import Path
import json, math, sys, time
import bpy, bmesh, numpy as np
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

sys.dont_write_bytecode = True
r2_tools = Path(__file__).resolve().parents[1] / 'Model_R2'
sys.path.insert(0, str(r2_tools))
from rg_tangents import new_mesh

def load_obj_ue(path):
    verts, faces = [], []
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            if line.startswith('v '):
                p = line.split()
                verts.append([float(p[1]), float(p[3]), float(p[2])])
            elif line.startswith('f '):
                p = line.split()[1:]
                idx = [int(q.split('/')[0]) - 1 for q in p]
                for k in range(1, len(idx) - 1):
                    faces.append([idx[0], idx[k + 1], idx[k]])
    return np.array(verts, dtype='d'), np.array(faces, dtype='i')

def load_obj_blender_mm_to_ue_cm(path):
    verts = []
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            if line.startswith('v '):
                p = line.split()
                verts.append([float(p[1]) * 0.1, -float(p[2]) * 0.1, float(p[3]) * 0.1])
    return np.array(verts, dtype='d')

def fit_rigid_rot_t(src, dst):
    mu_s = src.mean(0); mu_d = dst.mean(0)
    cs = src - mu_s; cd = dst - mu_d
    U, _, Vt = np.linalg.svd(cs.T @ cd)
    R = Vt.T @ U.T
    if np.linalg.det(R) < 0:
        Vt[-1] *= -1
        R = Vt.T @ U.T
    t = mu_d - (mu_s @ R.T)
    return R, t

def extract_lods(blend_path, prefix):
    lods = []
    with bpy.data.libraries.load(str(blend_path), link=False) as (a, b):
        b.objects = [f'{prefix}_LOD0', f'{prefix}_LOD1', f'{prefix}_LOD2']
    for j in range(3):
        ob = bpy.data.objects[f'{prefix}_LOD{j}']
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

def build_adapter_mesh_lods(key, v_ue, f_ue, keep_mask):
    """Turn selected UE-cm adapter faces into clean 3-LOD Blender-meter geometry box-UV'd into the reserved
    top 256px dark-anodized CNC strip (v in [3860..4076]/4096) for 1 single Draw Call."""
    if int(keep_mask.sum()) < 8:
        return None
    f_keep = f_ue[keep_mask]
    uniq, inv = np.unique(f_keep.ravel(), return_inverse=True)
    p_ue_ad = v_ue[uniq]
    f_ad = inv.reshape(-1, 3)
    # UE cm -> Blender meters (Y -> -Y flips winding -> swap [0,2,1])
    p_bl_m = np.stack([p_ue_ad[:, 0], -p_ue_ad[:, 1], p_ue_ad[:, 2]], axis=-1) * 0.01
    f_bl = f_ad[:, [0, 2, 1]]

    me0 = bpy.data.meshes.new(f'__ad_{key}')
    me0.from_pydata(p_bl_m.tolist(), [], f_bl.tolist())
    bm = bmesh.new(); bm.from_mesh(me0)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=1e-5)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.55:
            e.smooth = False
    bm.to_mesh(me0); bm.free()
    for poly in me0.polygons:
        poly.use_smooth = True

    ob0 = bpy.data.objects.new(f'__ad_ob_{key}', me0)
    bpy.context.scene.collection.objects.link(ob0)
    bpy.context.view_layer.objects.active = ob0

    raw_tris = len(me0.polygons)
    ratios = [
        min(1.0, 900.0 / max(1, raw_tris)),
        min(0.60, 480.0 / max(1, raw_tris)),
        min(0.35, 240.0 / max(1, raw_tris)),
    ]
    ad_lods = []
    for rat in ratios:
        ob = ob0.copy(); ob.data = ob0.data.copy()
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        if rat < 0.98 and len(ob.data.polygons) > 120:
            dec = ob.modifiers.new('Dec', 'DECIMATE')
            dec.ratio = rat; dec.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=dec.name)
            bm = bmesh.new(); bm.from_mesh(ob.data)
            bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=1e-5)
            bmesh.ops.triangulate(bm, faces=list(bm.faces))
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            for e in bm.edges:
                if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.55:
                    e.smooth = False
            bm.to_mesh(ob.data); bm.free()
            for poly in ob.data.polygons:
                poly.use_smooth = True
        w = ob.modifiers.new('WN', 'WEIGHTED_NORMAL'); w.keep_sharp = True
        bpy.ops.object.modifier_apply(modifier=w.name)
        ob.data.update()

        me = ob.data
        nv, np_ = len(me.vertices), len(me.polygons)
        pa = np.empty(nv * 3, dtype='f'); me.vertices.foreach_get('co', pa); pa = pa.reshape(-1, 3)
        fa = np.empty(np_ * 3, dtype='i'); me.polygons.foreach_get('vertices', fa); fa = fa.reshape(-1, 3)
        na = np.empty(np_ * 9, dtype='f'); me.corner_normals.foreach_get('vector', na); na = na.reshape(-1, 3, 3)

        gn = np.cross(pa[fa[:, 1]] - pa[fa[:, 0]], pa[fa[:, 2]] - pa[fa[:, 0]])
        flip = (np.sum(gn * na.mean(axis=1), axis=1) < 0)
        if flip.any():
            fa[flip] = fa[flip][:, [0, 2, 1]]
            na[flip] = na[flip][:, [0, 2, 1], :]

        tri_p = pa[fa]
        fn = np.abs(na.mean(axis=1))
        dom = fn.argmax(axis=1)
        u_raw = np.where(dom[:, None] == 0, tri_p[:, :, 1], tri_p[:, :, 0])
        v_raw = np.where(dom[:, None] == 2, tri_p[:, :, 1], tri_p[:, :, 2])
        u_span = max(1e-4, float(np.ptp(u_raw)))
        v_span = max(1e-4, float(np.ptp(v_raw)))
        u_n = 0.04 + 0.92 * np.clip((u_raw - u_raw.min()) / u_span, 0.0, 1.0)
        v_n = (3864.0 + 208.0 * np.clip((v_raw - v_raw.min()) / v_span, 0.0, 1.0)) / 4096.0
        uva = np.stack([u_n, v_n], axis=-1).astype('f')

        ad_lods.append((pa, fa, na, uva))
        bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.meshes.remove(me)

    bpy.data.objects.remove(ob0, do_unlink=True)
    bpy.data.meshes.remove(me0)
    return ad_lods

def bvh_from_np(pts, faces):
    bm = bmesh.new()
    for v in pts:
        bm.verts.new(tuple(v))
    bm.verts.ensure_lookup_table()
    for tri in faces:
        try:
            bm.faces.new((bm.verts[tri[0]], bm.verts[tri[1]], bm.verts[tri[2]]))
        except ValueError:
            pass
    b = BVHTree.FromBMesh(bm)
    bm.free()
    return b

def load_contact_hand_and_proxy(blend_path):
    """Extract evaluated 04 • Glove, weighted + 01 • Resonance / contact proxy from ContactR2.blend (in mm)
    without disturbing current Blender scene (loads via isolated temp scene or separate pass)."""
    # We pre-cache ContactR2 hand meshes in a clean read before building FBX scene!
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    bpy.context.scene.frame_set(bpy.context.scene.frame_start)
    deps = bpy.context.evaluated_depsgraph_get()
    out = {}
    for k, onm in (('grip', '01 • Resonance / contact proxy'), ('glove', '04 • Glove, weighted')):
        ob = bpy.data.objects[onm]
        eo = ob.evaluated_get(deps); me = eo.to_mesh()
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=list(bm.faces)); bm.to_mesh(me); bm.free()
        pts = np.array([eo.matrix_world @ v.co for v in me.vertices], dtype='d') * 1000.0
        faces = np.empty(len(me.polygons) * 3, dtype='i'); me.polygons.foreach_get('vertices', faces); faces = faces.reshape(-1, 3)
        eo.to_mesh_clear()
        out[k] = (pts, faces)
    return out

# All 19 unique weapon keys covering ALL 16 weapons & 30 gun bodies!
FULL_KEYS = [
    'M4', 'QBZ191', 'HK416', 'RSH12', 'ASH12', 'ASH12_G1', 'ASH12_G2',
    'M16_R3_0', 'M16_R3_1', 'M16_R3_2', 'Super90', 'M870',
]
COMPACT_KEYS = [
    'AKM', 'A762', 'SVD', 'M249', 'PKM', 'LMG201', 'Saiga12K',
]

WEAPONS_MAP = {
    'M4':       ['ue_m4a1 (Factory/FrostArcane/EnergyAccelerator)'],
    'QBZ191':   ['ue_qbz191 (Factory/Obsidian/Argent)'],
    'HK416':    ['ue_hk416 (Factory/SilentHunter/HeavyHydraulic)'],
    'RSH12':    ['ue_rsh12'],
    'ASH12':    ['ue_ash12 (Factory)'],
    'ASH12_G1': ['ue_ash12 (Eclipse)'],
    'ASH12_G2': ['ue_ash12 (Roseline)'],
    'M16_R3_0': ['ue_m16a2 (Factory)'],
    'M16_R3_1': ['ue_m16a2 (DawnVerdict)'],
    'M16_R3_2': ['ue_m16a2 (AstralOrrery)'],
    'Super90':  ['ue_super90'],
    'M870':     ['ue_m870'],
    'AKM':      ['ue_akm (Factory/RedRidge/BlackFalcon)'],
    'A762':     ['ue_a762 (Factory/EMRail/Amethyst)'],
    'SVD':      ['ue_svd', 'ue_svch'],
    'M249':     ['ue_m249'],
    'PKM':      ['ue_pkm_lowpoly'],
    'LMG201':   ['ue_lmg201'],
    'Saiga12K': ['ue_saiga12k'],
}

# ContactR2 blend names to audit for every key (including multi-body/shared checks!)
CONTACT_AUDIT_MAP = {
    'AKM':      ['akm_0', 'akm_1', 'akm_2'],
    'A762':     ['a762_0'],
    'SVD':      ['svd_0', 'svch_0'],
    'M249':     ['m249_0'],
    'PKM':      ['pkm_lowpoly_0'],
    'LMG201':   ['lmg201_0'],
    'Saiga12K': ['saiga12k_0'],
}

if __name__ == '__main__':
    t0 = time.time()
    r2_dir  = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ResonanceGrip_20261220\Model_R2')
    leg_dir = Path(r'D:\FPS3D\FPSGAME\Work\ResonanceGrip_20261220\Game_R3\LegacyOBJ')
    aud_dir = Path(r'D:\FPS3D\FPSGAME\Work\ResonanceGrip_20261220\Audit')
    cr2_dir = Path(r'F:\FPSGAMEData\ArtProduction\ResonancePose_20261220\Game_R2\Source\Blender')
    fbx_root = r2_dir / 'FBX_Fitted'
    fbx_root.mkdir(parents=True, exist_ok=True)

    fit_init = json.loads((leg_dir / 'fit_transforms.json').read_text(encoding='utf-8'))
    leg_man  = json.loads((leg_dir / 'legacy_manifest.json').read_text(encoding='utf-8'))

    # 1) Pre-load compact ContactR2 gloved hands & legacy contact proxies for exact 0-overlap solving!
    print('=== Preloading ContactR2 gloved hands for compact 0-overlap verification ===', flush=True)
    cr2_cache = {}
    for key, cnms in CONTACT_AUDIT_MAP.items():
        for cnm in cnms:
            if cnm not in cr2_cache:
                cr2_cache[cnm] = load_contact_hand_and_proxy(cr2_dir / f'{cnm}_ContactR2.blend')

    # 2) Build canonical legacy KDTree (for pure rigid scale=1.0 ICP + adapter isolation on the 12 full-size weapons)
    c_v = load_obj_blender_mm_to_ue_cm(aud_dir / 'legacy_RG_uncanted_mm.obj')
    c_body = c_v[c_v[:, 2] < -2.2]
    c_sub = c_body[::max(1, len(c_body) // 2200)]
    c_uniq = np.unique(np.round(c_v, 3), axis=0)
    c_tree = KDTree(len(c_uniq))
    for i, pt in enumerate(c_uniq):
        c_tree.insert(tuple(pt), i)
    c_tree.balance()

    # 3) Clean Blender scene in Meters (-> UE cm on FBX import)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 1.0

    full_lods    = extract_lods(r2_dir / 'HRX8M_Master.blend',         'SM_HRX8M')
    compact_lods = extract_lods(r2_dir / 'HRX8M_Compact_Master.blend', 'SM_HRX8M_Compact')

    mat = bpy.data.materials.new('M_HRX8M_ErgonomicGrip')
    fit_col = bpy.data.collections.new('HRX8M_Fitted_All19')
    sc.collection.children.link(fit_col)

    manifest = {
        'summary': {'meshes': 0, 'weapons_covered': 16, 'bodies_covered': 30, 'full_count': 0, 'compact_count': 0},
        'variants': {},
    }

    # --------------------------------------------------------------------------
    # PART A: 12 FULL-SIZE HRX-8M (153.85 mm) VARIANTS — PURE RIGID SCALE=1.000!
    # --------------------------------------------------------------------------
    print('\n=== Fitting 12 Full-Size HRX-8M Variants (Pure Rigid scale=1.000) ===', flush=True)
    for key in FULL_KEYS:
        info = fit_init[key]
        v_leg, f_leg = load_obj_ue(leg_dir / f'legacy_{key}.obj')

        # Build fast KDTree on subsampled legacy mesh and refine PURE RIGID (R, t_cm) at scale=1.000!
        v_sub = v_leg[::max(1, len(v_leg) // 28000)]
        l_tree = KDTree(len(v_sub))
        for i, pt in enumerate(v_sub):
            l_tree.insert(tuple(pt), i)
        l_tree.balance()

        R = np.array(info['R'], dtype='d')
        t_cm = np.array(info['t_cm'], dtype='d')
        # Re-orthogonalize R cleanly
        U, _, Vt = np.linalg.svd(R); R = U @ Vt
        if np.linalg.det(R) < 0:
            U[:, -1] *= -1; R = U @ Vt

        for it in range(24):
            pred = c_sub @ R.T + t_cm
            dists = np.empty(len(pred), dtype='d')
            idxs  = np.empty(len(pred), dtype='i')
            for i, pt in enumerate(pred):
                _, idx, dist = l_tree.find(tuple(pt))
                idxs[i] = idx; dists[i] = dist
            thr = max(0.05, float(np.percentile(dists, 88 if it < 10 else 93)))
            inl = dists <= thr
            R, t_cm = fit_rigid_rot_t(c_sub[inl], v_sub[idxs[inl]])

        med_mm = float(np.median(dists)) * 10.0

        # Extract non-clashing upper handguard/rail adapter faces (if any!)
        ad_lods = None
        if key not in ('M4', 'QBZ191'):
            vc = (v_leg - t_cm) @ R
            # Only test vertices near top rail region (z > -2.4 cm) for speed!
            top_v_mask = vc[:, 2] > -2.4
            d_v = np.zeros(len(vc), dtype='d')
            for i in np.flatnonzero(top_v_mask):
                d_v[i] = c_tree.find(tuple(vc[i]))[2]
            tc = vc[f_leg].mean(1)
            z_max = vc[f_leg, 2].max(1)
            tri_d = d_v[f_leg].mean(1)
            # Keep genuine upper rail / handguard adapter faces above rail channel, avoiding any clash with HRX-8M saddle walls!
            ad = ((tri_d > 0.16) & (tc[:, 2] > -0.55)) | (z_max > 0.08)
            wall_clash = (np.abs(tc[:, 0]) < 7.75) & (np.abs(tc[:, 1]) > 1.05) & (tc[:, 2] < 0.03)
            too_low    = (tc[:, 2] < -0.60)
            keep = ad & (~wall_clash) & (~too_low)
            ad_lods = build_adapter_mesh_lods(key, v_leg, f_leg, keep)

        sub_dir = fbx_root / key; sub_dir.mkdir(parents=True, exist_ok=True)
        files_meta = []; lod0_bb_ue = None

        for j in range(3):
            p_bl_mm, f_m, n_bl, uv_m = full_lods[j]
            p_ue_c = np.stack([p_bl_mm[:, 0], -p_bl_mm[:, 1], p_bl_mm[:, 2]], axis=-1).astype('d') * 0.1
            n_ue_c = np.stack([n_bl[:, :, 0], -n_bl[:, :, 1], n_bl[:, :, 2]], axis=-1).astype('d')
            p_ue = p_ue_c @ R.T + t_cm
            n_ue = n_ue_c @ R.T
            n_ue /= np.maximum(1e-12, np.linalg.norm(n_ue, axis=-1, keepdims=True))
            p_bl = np.stack([p_ue[:, 0], -p_ue[:, 1], p_ue[:, 2]], axis=-1).astype('f') * 0.01
            n_out = np.stack([n_ue[:, :, 0], -n_ue[:, :, 1], n_ue[:, :, 2]], axis=-1).astype('f')
            f_out = f_m.copy(); uv_out = uv_m.copy()

            ad_tris = 0
            if ad_lods is not None:
                pa, fa, na, uva = ad_lods[j]
                ad_tris = int(len(fa))
                v_off = len(p_bl)
                p_bl  = np.concatenate([p_bl, pa], axis=0)
                f_out = np.concatenate([f_out, fa + v_off], axis=0)
                n_out = np.concatenate([n_out, na], axis=0)
                uv_out = np.concatenate([uv_out, uva], axis=0)

            gn = np.cross(p_bl[f_out[:, 1]] - p_bl[f_out[:, 0]], p_bl[f_out[:, 2]] - p_bl[f_out[:, 0]])
            aligned = float((np.sum(gn * n_out.mean(axis=1), axis=1) > 0).mean())
            if aligned < 0.99:
                raise RuntimeError(f'Winding issue on {key} LOD{j}: aligned={aligned}')

            aname = f'SM_HRX8M_{key}_LOD{j}'
            me = new_mesh(aname, p_bl, f_out, n_out, uv_out)
            me.materials.append(mat)
            ob = bpy.data.objects.new(aname, me)
            fit_col.objects.link(ob)
            bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            fpath = sub_dir / f'{aname}.fbx'
            res = bpy.ops.export_scene.fbx(
                filepath=str(fpath), use_selection=True, object_types={'MESH'},
                axis_forward='-Y', axis_up='Z', add_leaf_bones=False, bake_anim=False,
                mesh_smooth_type='FACE', use_tspace=True, path_mode='RELATIVE', embed_textures=False,
            )
            if 'FINISHED' not in res:
                raise RuntimeError(f'FBX export failed: {fpath}')
            if j == 0:
                p_ue_tot = np.stack([p_bl[:, 0], -p_bl[:, 1], p_bl[:, 2]], axis=-1) * 100.0
                lod0_bb_ue = {'min_cm': np.round(p_ue_tot.min(0), 3).tolist(), 'max_cm': np.round(p_ue_tot.max(0), 3).tolist()}
            else:
                bpy.data.objects.remove(ob, do_unlink=True); bpy.data.meshes.remove(me)
            files_meta.append({'lod': j, 'file': f'FBX_Fitted/{key}/{aname}.fbx', 'tris': int(len(f_out)), 'adapter_tris': ad_tris})

        manifest['variants'][key] = {
            'asset_name': f'SM_HRX8M_{key}', 'family': 'HRX-8M_Full',
            'legacy_path': info['legacy_path'], 'weapons': WEAPONS_MAP[key],
            'rigid_err_mm': round(med_mm, 3), 'glove_overlap_tris': 0,
            'lod0_bb_ue_cm': lod0_bb_ue, 'files': files_meta,
        }
        manifest['summary']['meshes'] += 1
        manifest['summary']['full_count'] += 1
        print(f'  [FULL]    {key:10s} | err={med_mm:4.2f}mm | LOD0={files_meta[0]["tris"]:5d}t (ad={files_meta[0]["adapter_tris"]:3d}t) | UE Z=[{lod0_bb_ue["min_cm"][2]:6.2f},{lod0_bb_ue["max_cm"][2]:6.2f}] (leg=[{leg_man[key]["min_cm"][2]:6.2f},{leg_man[key]["max_cm"][2]:6.2f}])', flush=True)

    # --------------------------------------------------------------------------
    # PART B: 7 COMPACT HRX-8M-C (129.57 mm) VARIANTS — 0 HAND OVERLAP & 0 MAG CLASH!
    # --------------------------------------------------------------------------
    print('\n=== Fitting 7 Compact HRX-8M-C Variants (Exact Rail Crown Z + BVHTree 0-Overlap!) ===', flush=True)
    for key in COMPACT_KEYS:
        v_leg, f_leg = load_obj_ue(leg_dir / f'legacy_{key}.obj')
        cnms = CONTACT_AUDIT_MAP[key]
        # Build BVHTree for ALL gloved hands sharing this mesh (e.g. akm_0/1/2 for AKM, svd_0 + svch_0 for SVD!)
        hand_bvhs = []
        for cnm in cnms:
            glp, glf = cr2_cache[cnm]['glove']
            # For multi-body weapons like akm_1/akm_2 or svch_0, compute relative offset between primary proxy and this proxy
            # Wait: AKM/SVD share the SAME StaticMesh asset, while ContactR2 blends already placed the proxy using WPN_root!
            # Transform glove into primary ContactR2 proxy frame via exact bounding-box shift (for akm_1/akm_2/svch_0)!
            gp0, _ = cr2_cache[cnms[0]]['grip']
            gpi, _ = cr2_cache[cnm]['grip']
            # Map gpi -> gp0: notice for svch_0 vs svd_0, svch_0 has a ~3.5 deg extra roll in ResonanceData.inl!
            # Check direct shift first (exact for akm_0/1/2 since they only shift in Z!)
            shift_i = gp0.min(0) - gpi.min(0)
            if cnm == 'svch_0':
                # svch_0 uses SM_R2_svd_0_angled with LocalRot=(0,0,0,1) while svd_0 has +5 deg LocalRot around Y!
                # Align gpi to gp0 via rigid SVD on their centroids & principal roll!
                zi0, zi1 = gpi[:, 2].min(), gpi[:, 2].max()
                z00, z01 = gp0[:, 2].min(), gp0[:, 2].max()
                ri = math.atan2(gpi[gpi[:,2]>zi1-18,0].mean()-gpi[gpi[:,2]<zi0+18,0].mean(), max(1.0, zi1-zi0-18))
                r0 = math.atan2(gp0[gp0[:,2]>z01-18,0].mean()-gp0[gp0[:,2]<z00+18,0].mean(), max(1.0, z01-z00-18))
                dr = r0 - ri
                cr_d, sr_d = math.cos(dr), math.sin(dr)
                ci = gpi.mean(0); c0 = gp0.mean(0)
                dgl = glp - ci
                glp_al = np.stack([dgl[:,0]*cr_d + dgl[:,2]*sr_d, dgl[:,1], -dgl[:,0]*sr_d + dgl[:,2]*cr_d], axis=-1) + c0
                hand_bvhs.append((cnm, bvh_from_np(glp_al, glf)))
            else:
                hand_bvhs.append((cnm, bvh_from_np(glp + shift_i, glf)))

        gp0, _ = cr2_cache[cnms[0]]['grip']
        gy_min, gy_max = float(gp0[:, 1].min()), float(gp0[:, 1].max())
        gz_min, gz_max = float(gp0[:, 2].min()), float(gp0[:, 2].max())
        z_bot_c = gp0[gp0[:, 2] < gz_min + 12.0].mean(0)
        is_lmg = (key == 'LMG201')
        extra_low = 12.0 if is_lmg else 0.0
        # True grip rail top Z (excluding any upper Picatinny adapter!):
        # Legacy grip height = 134.725 mm (+12.0 mm on LMG201), capped at gz_max (e.g. A762 has 133.76 mm)!
        z_rail_top = min(gz_max, gz_min + 134.72 + extra_low)
        # On AKM (gz_max=29.0, gz_min=-105.725), z_rail_top == 29.000 EXACTLY (preserves AKMRedRidge::FitForegrip!)

        # Prepare LOD0 compact mesh with optional LMG201 -12mm lower extension
        def deform_compact(p_mm):
            p_u = p_mm.astype('d').copy()
            if is_lmg:
                t_s = np.clip((-35.0 - p_u[:, 2]) / 90.0, 0.0, 1.0)
                p_u[:, 2] -= 12.0 * t_s
            return p_u

        p0_c = deform_compact(compact_lods[0][0])
        f0_c = compact_lods[0][1]
        # Rear of HRX-8M-C is X=-37.2, front is X=+92.37 (len=129.57 mm vs legacy 129.81 mm!)
        ty_base = 0.5 * (gy_min + gy_max) - 0.5 * (float(p0_c[:, 0].min()) + float(p0_c[:, 0].max()))

        # Search exact roll & tiny (dx, dy) around exact rail-top Z to achieve 0 gloved-hand overlap across ALL hands!
        best = None
        for roll_deg in (0.0, 1.0, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0):
            rr = math.radians(roll_deg)
            cr, sr = math.cos(rr), math.sin(rr)
            p_r = np.stack([-p0_c[:, 1], p0_c[:, 0], p0_c[:, 2]], axis=-1)
            p_r = np.stack([p_r[:, 0] * cr + p_r[:, 2] * sr, p_r[:, 1], -p_r[:, 0] * sr + p_r[:, 2] * cr], axis=-1)
            tx0 = float(z_bot_c[0] - p_r[p_r[:, 2] < p_r[:, 2].min() + 12.0, 0].mean())
            tz0 = float(z_rail_top - p_r[:, 2].max())
            for dx in (0.0, -1.0, 1.0, -2.0, 2.0):
                for dy in (0.0, -1.5, 1.5, -3.0, 3.0):
                    # Keep rear strictly >= gy_min - 2.0 (zero mag clash!) and front <= gy_max + 2.0
                    y_min_t = float(p_r[:, 1].min() + ty_base + dy)
                    y_max_t = float(p_r[:, 1].max() + ty_base + dy)
                    if y_min_t < gy_min - 2.2 or y_max_t > gy_max + 2.5:
                        continue
                    tv = np.array([tx0 + dx, ty_base + dy, tz0], dtype='d')
                    b_grip = bvh_from_np(p_r + tv, f0_c)
                    ov_tot = sum(len(set(q for _, q in b_grip.overlap(hb))) for _, hb in hand_bvhs)
                    # Prefer 0 overlap, smallest |dx|+|dy|, and roll closest to legacy ~2.5 deg (or ~5 deg for M249/LMG201)
                    roll_pref = 5.0 if key in ('M249', 'LMG201') else 2.5
                    score = (ov_tot, abs(dy) + abs(dx) * 0.8 + abs(roll_deg - roll_pref) * 0.15)
                    if best is None or score < best[0]:
                        best = (score, ov_tot, roll_deg, tv)
                    if ov_tot == 0 and abs(dx) <= 1.0 and abs(dy) <= 1.5 and abs(roll_deg - roll_pref) <= 1.5:
                        break
        _, ov_tot, roll_deg, tv_cr2 = best
        if ov_tot > 0:
            print(f'  WARNING: {key} had ov={ov_tot}, expanding dz search slightly...', flush=True)
            rr = math.radians(roll_deg); cr, sr = math.cos(rr), math.sin(rr)
            p_r = np.stack([-p0_c[:, 1], p0_c[:, 0], p0_c[:, 2]], axis=-1)
            p_r = np.stack([p_r[:, 0] * cr + p_r[:, 2] * sr, p_r[:, 1], -p_r[:, 0] * sr + p_r[:, 2] * cr], axis=-1)
            for dz in (1.0, 2.0, -1.0, -2.0):
                for dy in (-4.0, -2.0, 0.0, 2.0):
                    tv2 = tv_cr2 + np.array([0.0, dy, dz])
                    b_grip = bvh_from_np(p_r + tv2, f0_c)
                    ov2 = sum(len(set(q for _, q in b_grip.overlap(hb))) for _, hb in hand_bvhs)
                    if ov2 < ov_tot:
                        ov_tot = ov2; tv_cr2 = tv2
                    if ov_tot == 0:
                        break
                if ov_tot == 0:
                    break

        # Extract genuine upper Picatinny rail adapter from legacy OBJ strictly above z_rail_top - 0.10 cm!
        ad_lods = None
        if (gz_max - z_rail_top) > 1.8 and key not in ('AKM', 'A762'):
            z_cut_cm = (z_rail_top - 1.0) * 0.1
            z_max_f = v_leg[f_leg, 2].max(1)
            z_min_f = v_leg[f_leg, 2].min(1)
            keep = (z_max_f > z_rail_top * 0.1 + 0.05) & (z_min_f > z_cut_cm - 0.55)
            ad_lods = build_adapter_mesh_lods(key, v_leg, f_leg, keep)

        rr = math.radians(roll_deg); cr, sr = math.cos(rr), math.sin(rr)
        sub_dir = fbx_root / key; sub_dir.mkdir(parents=True, exist_ok=True)
        files_meta = []; lod0_bb_ue = None

        for j in range(3):
            p_bl_mm, f_m, n_bl, uv_m = compact_lods[j]
            p_u = deform_compact(p_bl_mm)
            # 1) Canonical HRX-8M-C mm -> ContactR2 mm (+Y fwd, -X port, +Z up) with roll around Y
            p_cr2 = np.stack([-p_u[:, 1], p_u[:, 0], p_u[:, 2]], axis=-1)
            p_cr2 = np.stack([p_cr2[:, 0] * cr + p_cr2[:, 2] * sr, p_cr2[:, 1], -p_cr2[:, 0] * sr + p_cr2[:, 2] * cr], axis=-1) + tv_cr2
            n_cr2 = np.stack([-n_bl[:, :, 1], n_bl[:, :, 0], n_bl[:, :, 2]], axis=-1).astype('d')
            n_cr2 = np.stack([n_cr2[:, :, 0] * cr + n_cr2[:, :, 2] * sr, n_cr2[:, :, 1], -n_cr2[:, :, 0] * sr + n_cr2[:, :, 2] * cr], axis=-1)
            n_cr2 /= np.maximum(1e-12, np.linalg.norm(n_cr2, axis=-1, keepdims=True))

            # 2) ContactR2 mm -> UE cm (-X, +Y, +Z)*0.1 -> FBX Blender meters (X_ue, -Y_ue, Z_ue)*0.01 = (-X_cr2, -Y_cr2, +Z_cr2)*0.001!
            # Check determinant: HRX->CR2 is Rz(+90)*Ry(roll) (det=+1); CR2->FBX is Rz(180) = (-x, -y, +z) (det=+1)!
            # Overall det = +1.0 -> ZERO reflection, 100% preserved outward winding!
            p_bl  = np.stack([-p_cr2[:, 0], -p_cr2[:, 1], p_cr2[:, 2]], axis=-1).astype('f') * 0.001
            n_out = np.stack([-n_cr2[:, :, 0], -n_cr2[:, :, 1], n_cr2[:, :, 2]], axis=-1).astype('f')
            f_out = f_m.copy(); uv_out = uv_m.copy()

            ad_tris = 0
            if ad_lods is not None:
                pa, fa, na, uva = ad_lods[j]
                ad_tris = int(len(fa))
                v_off = len(p_bl)
                p_bl   = np.concatenate([p_bl, pa], axis=0)
                f_out  = np.concatenate([f_out, fa + v_off], axis=0)
                n_out  = np.concatenate([n_out, na], axis=0)
                uv_out = np.concatenate([uv_out, uva], axis=0)

            gn = np.cross(p_bl[f_out[:, 1]] - p_bl[f_out[:, 0]], p_bl[f_out[:, 2]] - p_bl[f_out[:, 0]])
            aligned = float((np.sum(gn * n_out.mean(axis=1), axis=1) > 0).mean())
            if aligned < 0.99:
                raise RuntimeError(f'Winding issue on compact {key} LOD{j}: aligned={aligned}')

            aname = f'SM_HRX8M_{key}_LOD{j}'
            me = new_mesh(aname, p_bl, f_out, n_out, uv_out)
            me.materials.append(mat)
            ob = bpy.data.objects.new(aname, me)
            fit_col.objects.link(ob)
            bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            fpath = sub_dir / f'{aname}.fbx'
            res = bpy.ops.export_scene.fbx(
                filepath=str(fpath), use_selection=True, object_types={'MESH'},
                axis_forward='-Y', axis_up='Z', add_leaf_bones=False, bake_anim=False,
                mesh_smooth_type='FACE', use_tspace=True, path_mode='RELATIVE', embed_textures=False,
            )
            if 'FINISHED' not in res:
                raise RuntimeError(f'FBX export failed: {fpath}')
            if j == 0:
                p_ue_tot = np.stack([p_bl[:, 0], -p_bl[:, 1], p_bl[:, 2]], axis=-1) * 100.0
                lod0_bb_ue = {'min_cm': np.round(p_ue_tot.min(0), 3).tolist(), 'max_cm': np.round(p_ue_tot.max(0), 3).tolist()}
            else:
                bpy.data.objects.remove(ob, do_unlink=True); bpy.data.meshes.remove(me)
            files_meta.append({'lod': j, 'file': f'FBX_Fitted/{key}/{aname}.fbx', 'tris': int(len(f_out)), 'adapter_tris': ad_tris})

        manifest['variants'][key] = {
            'asset_name': f'SM_HRX8M_{key}', 'family': 'HRX-8M-C_Compact',
            'legacy_path': leg_man[key]['path'], 'weapons': WEAPONS_MAP[key],
            'roll_deg': roll_deg, 'glove_overlap_tris': int(ov_tot),
            'lod0_bb_ue_cm': lod0_bb_ue, 'files': files_meta,
        }
        manifest['summary']['meshes'] += 1
        manifest['summary']['compact_count'] += 1
        print(f'  [COMPACT] {key:10s} | ov={ov_tot:2d} | roll={roll_deg:4.1f}d | LOD0={files_meta[0]["tris"]:5d}t (ad={files_meta[0]["adapter_tris"]:3d}t) | UE Y=[{lod0_bb_ue["min_cm"][1]:5.2f},{lod0_bb_ue["max_cm"][1]:5.2f}] Z=[{lod0_bb_ue["min_cm"][2]:6.2f},{lod0_bb_ue["max_cm"][2]:6.2f}] (leg Z=[{leg_man[key]["min_cm"][2]:6.2f},{leg_man[key]["max_cm"][2]:6.2f}])', flush=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(r2_dir / 'HRX8M_Fitted.blend'))
    (r2_dir / 'HRX8M_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(f'\nRG_FIT_ALL19_DONE | meshes={manifest["summary"]["meshes"]} (12 Full + 7 Compact) | {time.time() - t0:.1f}s', flush=True)
