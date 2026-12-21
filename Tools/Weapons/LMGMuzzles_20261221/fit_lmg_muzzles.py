"""PKM & M249 Upgraded Muzzles (2026-12-21) | Fit All 5 4K PBR Muzzle Attachments to PKM & M249.
Generates 10 fitted 3-LOD StaticMeshes (30 FBXs total) reusing the existing 4K PBR materials/textures:
  Brakes (/Game/Weapons/MuzzleBrakes_20261220):      M73B, KRS42         -> PKM, M249 (4 meshes)
  Suppressors (/Game/Weapons/Suppressors_20261220):  NT4S, KESTREL9K, VEX30M -> PKM, M249 (6 meshes)
Enforces outward triangle winding (aligned >= 0.98) and writes exact SOCKET_Muzzle & SOCKET_AimGuide sockets.
"""
from math import cos, sin, tau
from pathlib import Path
import json, sys
import bpy, numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True

MB_MASTER = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\MuzzleBrakes_20261220\Model_R2\MuzzleBrakes_Master.blend")
SUP_MASTER = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Suppressors_20261220\Model_R2\Suppressors_Master.blend")
OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMGMuzzles_20261221")


def new_mesh(label, p, f, n, uv):
    me = bpy.data.meshes.new(label)
    me.from_pydata(p.tolist(), [], f.tolist())
    me.update()
    layer = me.uv_layers.new(name='UV0_PBR')
    layer.data.foreach_set('uv', np.ascontiguousarray(uv, dtype='f').ravel())
    me.polygons.foreach_set('use_smooth', np.ones(len(f), dtype=bool))
    me.normals_split_custom_set(n.reshape(-1, 3).tolist())
    me.update()
    return me


def make_collar_lods(x0_mm, x1_mm, r0_mm, r1_mm, r_bore_mm):
    """Build a machined stepped barrel adapter collar along Master -X/+X axis.
    UVs map cleanly into each muzzle's reserved top 256px turned-metal strip (v in [3852/4096..4084/4096]).
    """
    lods = []
    for n_seg in (32, 20, 12):
        ch = min(0.6, abs(x1_mm - x0_mm) * 0.15)
        r_rear = max(r_bore_mm + 0.8, r1_mm - 0.55)
        prof_out = [
            (x0_mm, r0_mm),
            (x0_mm + ch, r1_mm),
            (x1_mm - ch, r1_mm),
            (x1_mm, r_rear),
            (x1_mm, r_bore_mm),
            (x0_mm, r_bore_mm),
        ]
        verts = []
        for x, r in prof_out:
            for i in range(n_seg):
                a = i * tau / n_seg
                verts.append([x, r * cos(a), r * sin(a)])
        verts = np.array(verts, dtype='d')
        faces = []
        n_st = len(prof_out)
        for s in range(n_st):
            s_next = (s + 1) % n_st
            p0, p1 = s * n_seg, s_next * n_seg
            for i in range(n_seg):
                k = (i + 1) % n_seg
                faces.append([p0 + i, p1 + i, p1 + k])
                faces.append([p0 + i, p1 + k, p0 + k])
        faces = np.array(faces, dtype='i')
        v0, v1, v2 = verts[faces[:, 0]], verts[faces[:, 1]], verts[faces[:, 2]]
        vol = float(np.sum(np.einsum('ij,ij->i', v0, np.cross(v1, v2))) / 6.0)
        if vol < 0:
            faces = faces[:, [0, 2, 1]]
            v0, v1, v2 = verts[faces[:, 0]], verts[faces[:, 1]], verts[faces[:, 2]]
        fn = np.cross(v1 - v0, v2 - v0)
        fn /= np.maximum(1e-12, np.linalg.norm(fn, axis=1, keepdims=True))
        tri_pts = verts[faces]
        nrm = np.empty_like(tri_pts)
        for fi in range(len(faces)):
            if abs(fn[fi, 0]) < 0.55:
                sgn = 1.0 if np.dot(fn[fi, 1:], tri_pts[fi].mean(0)[1:]) > 0 else -1.0
                for ci in range(3):
                    ry, rz = tri_pts[fi, ci, 1], tri_pts[fi, ci, 2]
                    rr = max(1e-6, (ry * ry + rz * rz) ** 0.5)
                    nrm[fi, ci] = [0.0, sgn * ry / rr, sgn * rz / rr]
            else:
                nrm[fi, :] = fn[fi]
        ang = np.arctan2(tri_pts[:, :, 2], tri_pts[:, :, 1])
        u = 0.02 + 0.96 * ((ang + np.pi) / tau)
        xr = (tri_pts[:, :, 0] - min(x0_mm, x1_mm)) / max(1e-5, abs(x1_mm - x0_mm))
        v = (3852.0 + 232.0 * np.clip(xr, 0.0, 1.0)) / 4096.0
        uv = np.stack([u, v], axis=-1).astype('f')
        lods.append((verts.astype('f'), faces, nrm.astype('f'), uv))
    return lods


def transform_to_ue_and_bl(p_m, n_m, fwd_ue, scale_ax, scale_rad, origin_ue_mm, offset_ax_mm=0.0):
    """Map Master mm (-X forward, +Y right, +Z up) -> exact UE mm & Blender m (Y flipped, det=+1.0)."""
    p_s = p_m.astype('d').copy()
    p_s[:, 0] = p_s[:, 0] * scale_ax + offset_ax_mm
    p_s[:, 1] *= scale_rad
    p_s[:, 2] *= scale_rad

    n_s = n_m.astype('d').copy()
    n_s[:, :, 0] /= scale_ax
    n_s[:, :, 1] /= scale_rad
    n_s[:, :, 2] /= scale_rad
    n_s /= np.maximum(1e-12, np.linalg.norm(n_s, axis=-1, keepdims=True))

    ox, oy, oz = origin_ue_mm
    if fwd_ue == '-Y':
        p_ue = np.stack([ox + p_s[:, 1], oy + p_s[:, 0], oz + p_s[:, 2]], axis=-1)
        n_ue = np.stack([n_s[:, :, 1], n_s[:, :, 0], n_s[:, :, 2]], axis=-1)
    elif fwd_ue == '+Y':
        p_ue = np.stack([ox - p_s[:, 1], oy - p_s[:, 0], oz + p_s[:, 2]], axis=-1)
        n_ue = np.stack([-n_s[:, :, 1], -n_s[:, :, 0], n_s[:, :, 2]], axis=-1)
    else:
        raise ValueError(f'Unknown fwd_ue: {fwd_ue}')

    p_bl = np.stack([p_ue[:, 0], -p_ue[:, 1], p_ue[:, 2]], axis=-1) * 0.001
    n_bl = np.stack([n_ue[:, :, 0], -n_ue[:, :, 1], n_ue[:, :, 2]], axis=-1)
    return p_ue, p_bl, n_bl


def extract_master_lods(master_blend, key):
    lods = []
    with bpy.data.libraries.load(str(master_blend), link=False) as (a, b):
        b.objects = [f'SM_{key}_LOD0', f'SM_{key}_LOD1', f'SM_{key}_LOD2']
    for j in range(3):
        ob = bpy.data.objects[f'SM_{key}_LOD{j}']
        me = ob.data
        me.update()
        n_v, n_p = len(me.vertices), len(me.polygons)
        p = np.empty(n_v * 3, dtype='f'); me.vertices.foreach_get('co', p); p = p.reshape(-1, 3)
        f = np.empty(n_p * 3, dtype='i'); me.polygons.foreach_get('vertices', f); f = f.reshape(-1, 3)
        n = np.empty(n_p * 9, dtype='f'); me.corner_normals.foreach_get('vector', n); n = n.reshape(-1, 3, 3)
        uv = np.empty(n_p * 6, dtype='f'); me.uv_layers['UV0_PBR'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 3, 2)
        lods.append((p, f, n, uv))
        bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.meshes.remove(me)
    return lods


ITEMS = {
    'M73B':      {'kind': 'brake',      'master': MB_MASTER,  'mat': 'M_M73B_Brake',          'tip_x': -68.0,  'ue_base': '/Game/Weapons/MuzzleBrakes_20261220'},
    'KRS42':     {'kind': 'brake',      'master': MB_MASTER,  'mat': 'M_KRS42_Comp',          'tip_x': -72.5,  'ue_base': '/Game/Weapons/MuzzleBrakes_20261220'},
    'NT4S':      {'kind': 'suppressor', 'master': SUP_MASTER, 'mat': 'M_NT4S_Suppressor',     'tip_x': -186.0, 'ue_base': '/Game/Weapons/Suppressors_20261220'},
    'KESTREL9K': {'kind': 'suppressor', 'master': SUP_MASTER, 'mat': 'M_KESTREL9K_Suppressor','tip_x': -186.2, 'ue_base': '/Game/Weapons/Suppressors_20261220'},
    'VEX30M':    {'kind': 'suppressor', 'master': SUP_MASTER, 'mat': 'M_VEX30M_Heavy',        'tip_x': -200.0, 'ue_base': '/Game/Weapons/Suppressors_20261220'},
}

# Measured against PKM_GameMaster_R2.blend (front sight block ends Y=78.472cm, MuzzleMount Y=78.7037cm,
# barrel thread nose Y=79.70cm OD=19.1mm) and M249_Master_R1.blend (barrel tip Y_wpn=49.60cm OD=22.8mm,
# legacy mount origin=(-7.951, 495.519, 82.256)mm, front sight ear r>=25.98mm up to Y=50.13cm).
FAMILIES = {
    'PKM': {
        'weapon': 'ue_pkm_lowpoly',
        'fwd_ue': '-Y',
        'origin_ue_mm': (0.0, 0.0, 0.0),
        'M73B':      {'s_ax': 1.00, 's_rad': 1.06, 'ax_off': -3.0, 'collar': (-4.0, 3.0, 15.5, 16.5, 7.5)},
        'KRS42':     {'s_ax': 1.00, 's_rad': 1.06, 'ax_off': -3.0, 'collar': (-4.0, 4.0, 16.5, 16.5, 7.5)},
        'NT4S':      {'s_ax': 1.02, 's_rad': 1.04, 'ax_off': -3.0, 'collar': (-2.0, 5.0, 16.5, 16.5, 7.5)},
        'KESTREL9K': {'s_ax': 1.02, 's_rad': 1.04, 'ax_off': -3.0, 'collar': (-2.0, 5.0, 16.5, 16.5, 7.5)},
        'VEX30M':    {'s_ax': 1.02, 's_rad': 1.04, 'ax_off': -3.0, 'collar': (-2.0, 5.0, 16.5, 16.5, 7.5)},
    },
    'M249': {
        'weapon': 'ue_m249',
        'fwd_ue': '+Y',
        'origin_ue_mm': (-7.951, 495.519, 82.256),
        'M73B':      {'s_ax': 1.00, 's_rad': 1.00, 'ax_off':  0.0, 'collar': ( 1.0, 9.5, 12.6, 12.6, 6.2)},
        'KRS42':     {'s_ax': 1.00, 's_rad': 1.00, 'ax_off':  0.0, 'collar': ( 0.5, 9.5, 13.0, 12.6, 6.2)},
        'NT4S':      {'s_ax': 1.00, 's_rad': 1.00, 'ax_off':  0.0, 'collar': ( 1.0, 9.5, 13.0, 12.6, 6.2)},
        'KESTREL9K': {'s_ax': 1.00, 's_rad': 1.00, 'ax_off':  0.0, 'collar': ( 1.0, 9.5, 13.0, 12.6, 6.2)},
        'VEX30M':    {'s_ax': 1.00, 's_rad': 1.00, 'ax_off': -4.0, 'collar': (-1.0, 9.5, 13.2, 12.6, 6.2)},
    },
}


def main():
    fbx_dir = OUT_ROOT / 'FBX'
    fbx_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = 'MILLIMETERS'

    with bpy.data.libraries.load(str(MB_MASTER), link=False) as (a, b):
        b.materials = ['M_M73B_Brake', 'M_KRS42_Comp']
    with bpy.data.libraries.load(str(SUP_MASTER), link=False) as (a, b):
        b.materials = ['M_NT4S_Suppressor', 'M_KESTREL9K_Suppressor', 'M_VEX30M_Heavy']

    LODS = {k: extract_master_lods(v['master'], k) for k, v in ITEMS.items()}
    MATS = {k: bpy.data.materials[v['mat']] for k, v in ITEMS.items()}

    manifest = {'summary': {'families': len(FAMILIES), 'meshes': 0, 'weapons': ['ue_pkm_lowpoly', 'ue_m249']}, 'variants': {}}
    fit_col = bpy.data.collections.new('FittedLMGMuzzles')
    scene.collection.children.link(fit_col)

    for fam_key, fam in FAMILIES.items():
        fwd_ue = fam['fwd_ue']
        origin_ue = fam['origin_ue_mm']
        for item_key, item in ITEMS.items():
            cfg = fam[item_key]
            s_ax, s_rad, ax_off = cfg['s_ax'], cfg['s_rad'], cfg['ax_off']
            collar_lods = make_collar_lods(*cfg['collar']) if cfg['collar'] else None

            tip_x = item['tip_x'] * s_ax + ax_off
            sock_m = np.array([[tip_x, 0.0, 0.0], [tip_x - 100.0, 0.0, 0.0]], dtype='d')
            sock_ue_mm, _, _ = transform_to_ue_and_bl(sock_m, np.zeros((2, 1, 3)), fwd_ue, 1.0, 1.0, origin_ue, 0.0)
            sockets_ue_cm = {
                'Muzzle':   np.round(sock_ue_mm[0] * 0.1, 4).tolist(),
                'AimGuide': np.round(sock_ue_mm[1] * 0.1, 4).tolist(),
            }

            asset_key = f'{item_key}_{fam_key}'
            sub = fbx_dir / asset_key
            sub.mkdir(parents=True, exist_ok=True)
            files_meta = []
            lod0_bb_ue = None

            for j in range(3):
                p_m, f_m, n_m, uv_m = LODS[item_key][j]
                p_ue, p_bl, n_bl = transform_to_ue_and_bl(p_m, n_m, fwd_ue, s_ax, s_rad, origin_ue, ax_off)
                f_use, uv_use = f_m.copy(), uv_m.copy()

                if collar_lods is not None:
                    cp, cf, cn, cuv = collar_lods[j]
                    cp_ue, cp_bl, cn_bl = transform_to_ue_and_bl(cp, cn, fwd_ue, 1.0, 1.0, origin_ue, 0.0)
                    v_off = len(p_bl)
                    p_ue = np.concatenate([p_ue, cp_ue], axis=0)
                    p_bl = np.concatenate([p_bl, cp_bl], axis=0)
                    n_bl = np.concatenate([n_bl, cn_bl], axis=0)
                    f_use = np.concatenate([f_use, cf + v_off], axis=0)
                    uv_use = np.concatenate([uv_use, cuv], axis=0)

                gn = np.cross(p_bl[f_use[:, 1]] - p_bl[f_use[:, 0]], p_bl[f_use[:, 2]] - p_bl[f_use[:, 0]])
                aligned = float((np.sum(gn * n_bl.mean(axis=1), axis=1) > 0).mean())
                if aligned < 0.98:
                    raise RuntimeError(f'Inverted winding on SM_{asset_key}_LOD{j}: aligned={aligned:.4f}')

                mname = f'SM_{asset_key}_LOD{j}'
                me = new_mesh(mname, p_bl, f_use, n_bl, uv_use)
                me.materials.append(MATS[item_key])
                ob = bpy.data.objects.new(mname, me)
                scene.collection.objects.link(ob)

                bpy.ops.object.select_all(action='DESELECT')
                ob.select_set(True)
                bpy.context.view_layer.objects.active = ob
                marks = []
                if j == 0:
                    lod0_bb_ue = {
                        'min_cm': np.round(p_ue.min(0) * 0.1, 4).tolist(),
                        'max_cm': np.round(p_ue.max(0) * 0.1, 4).tolist(),
                        'size_cm': np.round((p_ue.max(0) - p_ue.min(0)) * 0.1, 4).tolist(),
                    }
                    for sname, loc_cm in sockets_ue_cm.items():
                        em = bpy.data.objects.new('SOCKET_' + sname, None)
                        scene.collection.objects.link(em)
                        em.parent = ob
                        em.location = Vector((loc_cm[0] * 0.01, -loc_cm[1] * 0.01, loc_cm[2] * 0.01))
                        em.select_set(True)
                        marks.append(em)

                fpath = sub / f'{mname}.fbx'
                res = bpy.ops.export_scene.fbx(
                    filepath=str(fpath), use_selection=True, object_types={'MESH', 'EMPTY'},
                    axis_forward='-Y', axis_up='Z', add_leaf_bones=False, bake_anim=False,
                    mesh_smooth_type='FACE', use_tspace=True, path_mode='RELATIVE', embed_textures=False,
                )
                if 'FINISHED' not in res:
                    raise RuntimeError(f'FBX export failed: {fpath}')
                files_meta.append({
                    'lod': j,
                    'file': f'FBX/{asset_key}/{mname}.fbx',
                    'tris': int(len(f_use)),
                    'aligned': round(aligned, 4),
                })

                for em in marks:
                    bpy.data.objects.remove(em, do_unlink=True)
                if j == 0:
                    scene.collection.objects.unlink(ob)
                    fit_col.objects.link(ob)
                else:
                    bpy.data.objects.remove(ob, do_unlink=True)
                    bpy.data.meshes.remove(me)

            manifest['variants'][asset_key] = {
                'item': item_key,
                'kind': item['kind'],
                'family': fam_key,
                'weapon': fam['weapon'],
                'ue_base': item['ue_base'],
                'ue_material': f"{item['ue_base']}/Materials/{item['mat']}",
                'fwd_ue': fwd_ue,
                'tip_length_cm': round(abs(tip_x) * 0.1, 4),
                'bounds_ue_cm': lod0_bb_ue,
                'sockets_ue_cm': sockets_ue_cm,
                'files': files_meta,
            }
            manifest['summary']['meshes'] += 1
            print(f'EXPORTED SM_{asset_key:16s} | fwd={fwd_ue} | tip={abs(tip_x)*0.1:6.3f}cm | size={lod0_bb_ue["size_cm"]} | Muzzle={sockets_ue_cm["Muzzle"]} | tris={[x["tris"] for x in files_meta]}', flush=True)

    (OUT_ROOT / 'LMGMuzzles_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_ROOT / 'LMGMuzzles_Fitted.blend'))
    print(f'LMG_MUZZLES_FITTED_DONE | total_meshes={manifest["summary"]["meshes"]}', flush=True)


if __name__ == '__main__':
    main()
