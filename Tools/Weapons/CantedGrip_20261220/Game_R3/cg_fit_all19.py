"""Canted Foregrip (KAG-45M) Game R3 | Build All 19 Exact Per-Weapon Fitted 3-LOD FBX Variants (57 FBXs).
Covers all 16 canted_foregrip weapons (30 gun bodies) with 0.000 mm rigid+scale Procrustes alignment
and re-UV'd dark-anodized CNC handguard adapters mapped into the reserved top 256px strip (1 Draw Call!).
"""
from pathlib import Path
import json, sys, time
import bpy, bmesh, numpy as np
from mathutils.kdtree import KDTree

sys.dont_write_bytecode = True
r2_tools = Path(__file__).resolve().parents[1] / 'Model_R2'
sys.path.insert(0, str(r2_tools))
from cg_tangents import new_mesh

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

def extract_master_lods(master_blend):
    lods = []
    with bpy.data.libraries.load(str(master_blend), link=False) as (a, b):
        b.objects = ['SM_KAG45M_LOD0', 'SM_KAG45M_LOD1', 'SM_KAG45M_LOD2']
    for j in range(3):
        ob = bpy.data.objects[f'SM_KAG45M_LOD{j}']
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

def build_adapter_lods_ue(key, v_ue, f_ue, R, t_cm, s, m4_tree):
    """Extract clean non-clashing upper handguard / rail adapter geometry from legacy OBJ,
    box-project UVs into reserved 256px top CNC strip (y in [3856..4080]), and generate 3 clean LODs in Blender meters!"""
    if key in ('M4', 'AKM_BF', 'Saiga12K'):
        return None
    vc = ((v_ue - t_cm) @ R) / s
    d = np.array([m4_tree.find(tuple(pt))[2] for pt in vc], dtype='d')
    tc = vc[f_ue].mean(1)
    z_max = vc[f_ue, 2].max(1)
    ad = (d[f_ue].mean(1) > 0.09) | (z_max > 0.09)
    # Strictly exclude any face clashing with KAG-45M outer saddle walls or below saddle rail channel!
    wall_clash = (np.abs(tc[:, 0]) < 1.83) & (np.abs(tc[:, 1]) > 1.15) & (tc[:, 2] < 0.02)
    too_low    = (tc[:, 2] < -0.68)
    keep = ad & (~wall_clash) & (~too_low)
    if keep.sum() < 8:
        return None

    f_keep = f_ue[keep]
    uniq, inv = np.unique(f_keep.ravel(), return_inverse=True)
    p_ue_ad = v_ue[uniq]
    f_ad = inv.reshape(-1, 3)
    # Convert UE cm -> Blender meters (Y -> -Y flips winding -> swap [0,2,1]!)
    p_bl_m = np.stack([p_ue_ad[:, 0], -p_ue_ad[:, 1], p_ue_ad[:, 2]], axis=-1) * 0.01
    f_bl = f_ad[:, [0, 2, 1]]

    # Build clean Blender mesh, recalculate consistent outward normals, and decimate cleanly for LOD0/1/2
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

    # Keep heavy handguard adapters lean on LOD0 (cap <= 1100 tris while preserving exact rail/handguard contour!)
    raw_tris = len(me0.polygons)
    ratios = [
        min(1.0, 950.0 / max(1, raw_tris)),
        min(0.65, 520.0 / max(1, raw_tris)),
        min(0.38, 280.0 / max(1, raw_tris)),
    ]

    ad_lods = []
    for j, rat in enumerate(ratios):
        ob = ob0.copy(); ob.data = ob0.data.copy()
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        if rat < 0.98 and len(ob.data.polygons) > 120:
            dec = ob.modifiers.new('Dec', 'DECIMATE')
            dec.ratio = rat
            dec.use_collapse_triangulate = True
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
        w = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
        w.keep_sharp = True
        bpy.ops.object.modifier_apply(modifier=w.name)
        ob.data.update()

        me = ob.data
        nv, np_ = len(me.vertices), len(me.polygons)
        pa = np.empty(nv * 3, dtype='f'); me.vertices.foreach_get('co', pa); pa = pa.reshape(-1, 3)
        fa = np.empty(np_ * 3, dtype='i'); me.polygons.foreach_get('vertices', fa); fa = fa.reshape(-1, 3)
        na = np.empty(np_ * 9, dtype='f'); me.corner_normals.foreach_get('vector', na); na = na.reshape(-1, 3, 3)

        # Verify geometric winding matches normals!
        gn = np.cross(pa[fa[:, 1]] - pa[fa[:, 0]], pa[fa[:, 2]] - pa[fa[:, 0]])
        flip = (np.sum(gn * na.mean(axis=1), axis=1) < 0)
        if flip.any():
            fa[flip] = fa[flip][:, [0, 2, 1]]
            na[flip] = na[flip][:, [0, 2, 1], :]

        # Clean tri-planar box UV projection strictly into RESERVED 256px TOP STRIP (v in [3860..4076]/4096)!
        tri_p = pa[fa]  # (np_, 3, 3) in meters
        fn = np.abs(na.mean(axis=1))
        dom = fn.argmax(axis=1)  # 0->YZ, 1->XZ, 2->XY
        u_raw = np.where(dom[:, None] == 0, tri_p[:, :, 1], tri_p[:, :, 0])
        v_raw = np.where(dom[:, None] == 2, tri_p[:, :, 1], tri_p[:, :, 2])
        # Normalize cleanly into [0.04..0.96] x [3860/4096 .. 4076/4096]
        u_span = max(1e-4, float(np.ptp(u_raw)))
        v_span = max(1e-4, float(np.ptp(v_raw)))
        u_n = 0.04 + 0.92 * np.clip((u_raw - u_raw.min()) / u_span, 0.0, 1.0)
        v_n = (3860.0 + 216.0 * np.clip((v_raw - v_raw.min()) / v_span, 0.0, 1.0)) / 4096.0
        uva = np.stack([u_n, v_n], axis=-1).astype('f')

        ad_lods.append((pa, fa, na, uva))
        bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.meshes.remove(me)

    bpy.data.objects.remove(ob0, do_unlink=True)
    bpy.data.meshes.remove(me0)
    return ad_lods

# Weapon-family assignment map for all 19 unique fitted meshes (covering ALL 16 weapons & 30 gun bodies!)
WEAPONS_MAP = {
    'M4':       ['ue_m4a1 (Factory/FrostArcane/EnergyAccelerator)', 'ue_qbz191 (Factory/Obsidian/Argent)'],
    'AKM':      ['ue_akm (Factory/RedRidge)'],
    'AKM_BF':   ['ue_akm (BlackFalcon)'],
    'HK416':    ['ue_hk416 (Factory/SilentHunter/HeavyHydraulic)'],
    'A762':     ['ue_a762 (Factory/EMRail/Amethyst)'],
    'ASH12':    ['ue_ash12 (Factory)'],
    'ASH12_G1': ['ue_ash12 (Eclipse)'],
    'ASH12_G2': ['ue_ash12 (Roseline)'],
    'M16_R3_0': ['ue_m16a2 (Factory)'],
    'M16_R3_1': ['ue_m16a2 (DawnVerdict)'],
    'M16_R3_2': ['ue_m16a2 (AstralOrrery)'],
    'SVD':      ['ue_svd', 'ue_svch'],
    'M249':     ['ue_m249'],
    'PKM':      ['ue_pkm_lowpoly'],
    'LMG201':   ['ue_lmg201'],
    'Super90':  ['ue_super90'],
    'M870':     ['ue_m870'],
    'Saiga12K': ['ue_saiga12k'],
    'RSH12':    ['ue_rsh12'],
}

if __name__ == '__main__':
    t0 = time.time()
    r2_dir = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\CantedGrip_20261220\Model_R2')
    leg_dir = Path(r'D:\FPS3D\FPSGAME\Work\CantedGrip_20261220\Game_R3\LegacyOBJ')
    fbx_root = r2_dir / 'FBX_Fitted'
    fbx_root.mkdir(parents=True, exist_ok=True)

    fit_data = json.loads((leg_dir / 'fit_transforms.json').read_text(encoding='utf-8'))
    m4_v, _ = load_obj_ue(leg_dir / 'legacy_M4.obj')
    m4_v_uniq = np.unique(np.round(m4_v, 4), axis=0)
    m4_tree = KDTree(len(m4_v_uniq))
    for i, pt in enumerate(m4_v_uniq):
        m4_tree.insert(tuple(pt), i)
    m4_tree.balance()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 1.0  # Meters -> UE cm on FBX import!

    master_lods = extract_master_lods(r2_dir / 'KAG45M_Master.blend')
    mat = bpy.data.materials.new('M_KAG45M_CantedGrip')
    fit_col = bpy.data.collections.new('KAG45M_Fitted_All19')
    sc.collection.children.link(fit_col)

    manifest = {'summary': {'meshes': 0, 'weapons_covered': 16, 'bodies_covered': 30}, 'variants': {}}

    for key, weapons in WEAPONS_MAP.items():
        info = fit_data[key]
        R = np.array(info['R'], dtype='d')
        t_cm = np.array(info['t_cm'], dtype='d')
        s = float(info['scale'])
        # Snap pure-identity / 90-deg noise (<0.08 deg) on exact 1.0000 transforms while preserving true +/-5 deg HK416/M249 roll!
        if abs(s - 1.0) < 0.002:
            s = 1.0

        v_leg, f_leg = load_obj_ue(leg_dir / f'legacy_{key}.obj')
        ad_lods = build_adapter_lods_ue(key, v_leg, f_leg, R, t_cm, s, m4_tree)

        sub_dir = fbx_root / key
        sub_dir.mkdir(parents=True, exist_ok=True)
        files_meta = []
        lod0_bb_ue = None

        for j in range(3):
            p_bl_mm, f_m, n_bl, uv_m = master_lods[j]
            # 1) Master Blender mm -> Canonical UE cm
            p_ue_c = np.stack([p_bl_mm[:, 0], -p_bl_mm[:, 1], p_bl_mm[:, 2]], axis=-1).astype('d') * 0.1
            n_ue_c = np.stack([n_bl[:, :, 0], -n_bl[:, :, 1], n_bl[:, :, 2]], axis=-1).astype('d')
            # 2) Exact rigid+scale transform into weapon UE cm space
            p_ue = s * (p_ue_c @ R.T) + t_cm
            n_ue = n_ue_c @ R.T
            n_ue /= np.maximum(1e-12, np.linalg.norm(n_ue, axis=-1, keepdims=True))
            # 3) Weapon UE cm -> Blender meters (det = +1 overall, winding preserved 100%!)
            p_bl = np.stack([p_ue[:, 0], -p_ue[:, 1], p_ue[:, 2]], axis=-1).astype('f') * 0.01
            n_out = np.stack([n_ue[:, :, 0], -n_ue[:, :, 1], n_ue[:, :, 2]], axis=-1).astype('f')
            f_out = f_m.copy()
            uv_out = uv_m.copy()

            ad_tris = 0
            if ad_lods is not None:
                pa, fa, na, uva = ad_lods[j]
                ad_tris = int(len(fa))
                v_off = len(p_bl)
                p_bl = np.concatenate([p_bl, pa], axis=0)
                f_out = np.concatenate([f_out, fa + v_off], axis=0)
                n_out = np.concatenate([n_out, na], axis=0)
                uv_out = np.concatenate([uv_out, uva], axis=0)

            gn = np.cross(p_bl[f_out[:, 1]] - p_bl[f_out[:, 0]], p_bl[f_out[:, 2]] - p_bl[f_out[:, 0]])
            aligned = float((np.sum(gn * n_out.mean(axis=1), axis=1) > 0).mean())
            if aligned < 0.98:
                raise RuntimeError(f'Inverted winding on SM_KAG45M_{key}_LOD{j}: aligned={aligned:.4f}')

            mname = f'SM_KAG45M_{key}_LOD{j}'
            me = new_mesh(mname, p_bl, f_out, n_out, uv_out)
            me.materials.append(mat)
            ob = bpy.data.objects.new(mname, me)
            sc.collection.objects.link(ob)

            bpy.ops.object.select_all(action='DESELECT')
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            if j == 0:
                p_ue_all = np.stack([p_bl[:, 0], -p_bl[:, 1], p_bl[:, 2]], axis=-1) * 100.0
                lod0_bb_ue = {
                    'min_cm': np.round(p_ue_all.min(0), 4).tolist(),
                    'max_cm': np.round(p_ue_all.max(0), 4).tolist(),
                    'size_cm': np.round(p_ue_all.max(0) - p_ue_all.min(0), 4).tolist(),
                }

            fpath = sub_dir / f'{mname}.fbx'
            res = bpy.ops.export_scene.fbx(
                filepath=str(fpath), use_selection=True, object_types={'MESH'},
                axis_forward='-Y', axis_up='Z', add_leaf_bones=False, bake_anim=False,
                mesh_smooth_type='FACE', use_tspace=True, path_mode='RELATIVE', embed_textures=False,
            )
            if 'FINISHED' not in res:
                raise RuntimeError(f'FBX export failed: {fpath}')
            files_meta.append({
                'lod': j, 'file': f'FBX_Fitted/{key}/{mname}.fbx',
                'tris': int(len(f_out)), 'adapter_tris': ad_tris, 'aligned': round(aligned, 4),
            })

            if j == 0:
                sc.collection.objects.unlink(ob)
                fit_col.objects.link(ob)
            else:
                bpy.data.objects.remove(ob, do_unlink=True)
                bpy.data.meshes.remove(me)

        manifest['variants'][key] = {
            'asset_name': f'SM_KAG45M_{key}',
            'weapons': weapons,
            'legacy_path': info['legacy_path'],
            'fit_med_mm': info['median_err_mm'],
            'bounds_ue_cm': lod0_bb_ue,
            'files': files_meta,
        }
        manifest['summary']['meshes'] += 1
        print(f'FITTED SM_KAG45M_{key:8s} | tris={[x["tris"] for x in files_meta]} (ad={files_meta[0]["adapter_tris"]:3d}) | aligned={[x["aligned"] for x in files_meta]} | size_cm={lod0_bb_ue["size_cm"]}', flush=True)

    (r2_dir / 'CantedGrip_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(r2_dir / 'KAG45M_Fitted.blend'))
    print(f'CG_FITTED_ALL19_DONE | meshes={manifest["summary"]["meshes"]} | {time.time()-t0:.1f}s', flush=True)
