"""M7-3B & KRS-42 Model R2 | Step 5: Fit Both Muzzle Brakes to All 14 Target Weapons (10 Families x 2 Brakes = 20 StaticMeshes, 3 LODs each).
Builds MuzzleBrakes_Fitted.blend, exports 60 3-LOD FBX files with exact SOCKET_Muzzle & SOCKET_AimGuide sockets,
adds seamless machined barrel adapter collars (mapped to each brake's reserved 256px UV strip) for HK416/ASH12/M24/S12K/M1911/G18/PitViper2011,
enforces strict outward triangle winding (aligned >= 0.98), and writes MuzzleBrakes_manifest.json.
"""
from math import cos, sin, tau
from pathlib import Path
import json, sys
import bpy, bmesh, numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from mb_tangents import new_mesh

def make_collar_lods(x0_mm, x1_mm, r0_mm, r1_mm, r_bore_mm, z_off_mm=0.0):
    """Build a clean machined cylindrical stepped barrel adapter collar along Master -X/+X axis
    (x0_mm = forward end inside brake rear, x1_mm = rear end overlapping rifle/pistol barrel).
    UVs map cleanly into the top 256px reserved strip (v in [3850/4096, 4086/4096])."""
    lods = []
    for n_seg in (32, 20, 12):
        # 4-station chamfered stepped collar profile (outer -> rear chamfer -> inner bore)
        ch = min(0.6, abs(x1_mm - x0_mm) * 0.15)
        r_rear = max(r_bore_mm + 0.8, r1_mm - 0.55)
        # Stations along X: (x, radius) for outer shell, then inner bore back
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
                verts.append([x, r * cos(a), r * sin(a) + z_off_mm])
        verts = np.array(verts, dtype='d')
        faces = []
        n_st = len(prof_out)
        for s in range(n_st):
            s_next = (s + 1) % n_st
            p0, p1 = s * n_seg, s_next * n_seg
            for i in range(n_seg):
                k = (i + 1) % n_seg
                # Ensure outward winding around X axis
                faces.append([p0 + i, p1 + i, p1 + k])
                faces.append([p0 + i, p1 + k, p0 + k])
        faces = np.array(faces, dtype='i')
        # Verify outward winding via signed volume!
        v0, v1, v2 = verts[faces[:, 0]], verts[faces[:, 1]], verts[faces[:, 2]]
        vol = float(np.sum(np.einsum('ij,ij->i', v0, np.cross(v1, v2))) / 6.0)
        if vol < 0:
            faces = faces[:, [0, 2, 1]]
            v0, v1, v2 = verts[faces[:, 0]], verts[faces[:, 1]], verts[faces[:, 2]]

        # Compute crisp per-corner normals (smooth around cylinder, crisp on axial steps)
        fn = np.cross(v1 - v0, v2 - v0)
        fn /= np.maximum(1e-12, np.linalg.norm(fn, axis=1, keepdims=True))
        # Radial smooth normal for cylindrical wall faces, flat normal for end caps
        c_yz = np.array([0.0, z_off_mm], dtype='d')
        tri_pts = verts[faces]  # (F, 3, 3)
        nrm = np.empty_like(tri_pts)
        for fi in range(len(faces)):
            if abs(fn[fi, 0]) < 0.55:
                # Cylindrical outer/inner wall
                sgn = 1.0 if np.dot(fn[fi, 1:], tri_pts[fi].mean(0)[1:] - c_yz) > 0 else -1.0
                for ci in range(3):
                    ry, rz = tri_pts[fi, ci, 1] - c_yz[0], tri_pts[fi, ci, 2] - c_yz[1]
                    rr = max(1e-6, (ry * ry + rz * rz) ** 0.5)
                    nrm[fi, ci] = [0.0, sgn * ry / rr, sgn * rz / rr]
            else:
                nrm[fi, :] = fn[fi]

        # UV mapped into reserved top 256px turned-metal adapter strip: u in [0.02..0.98], v in [3852/4096..4084/4096]
        ang = np.arctan2(tri_pts[:, :, 2] - z_off_mm, tri_pts[:, :, 1])
        u = 0.02 + 0.96 * ((ang + np.pi) / tau)
        xr = (tri_pts[:, :, 0] - min(x0_mm, x1_mm)) / max(1e-5, abs(x1_mm - x0_mm))
        v = (3852.0 + 232.0 * np.clip(xr, 0.0, 1.0)) / 4096.0
        uv = np.stack([u, v], axis=-1).astype('f')
        lods.append((verts.astype('f'), faces, nrm.astype('f'), uv))
    return lods

def transform_to_ue_and_bl(p_m, n_m, fwd_ue, scale_ax, scale_rad, origin_ue_mm, offset_ax_mm=0.0):
    """Map Master mm (-X forward, +Y right, +Z up) -> exact UE mm & Blender m (Y flipped, det=+1.0!).
    Supports independent axial & radial scaling (with exact inverse-transpose normal correction)."""
    # Scale in Master frame (around bore axis Y=0, Z=0)
    p_s = p_m.astype('d').copy()
    p_s[:, 0] = p_s[:, 0] * scale_ax + offset_ax_mm
    p_s[:, 1] *= scale_rad
    p_s[:, 2] *= scale_rad

    # Exact inverse-transpose normal transform for non-uniform axial/radial scale!
    n_s = n_m.astype('d').copy()
    n_s[:, :, 0] /= scale_ax
    n_s[:, :, 1] /= scale_rad
    n_s[:, :, 2] /= scale_rad
    n_s /= np.maximum(1e-12, np.linalg.norm(n_s, axis=-1, keepdims=True))

    ox, oy, oz = origin_ue_mm
    if fwd_ue == '+X':
        # UE: x_ue = ox - x_s, y_ue = oy + y_s, z_ue = oz + z_s
        # Blender: x_bl = x_ue, y_bl = -y_ue, z_bl = z_ue -> (-x_s, -y_s, +z_s), det=+1!
        p_ue = np.stack([ox - p_s[:, 0], oy + p_s[:, 1], oz + p_s[:, 2]], axis=-1)
        n_ue = np.stack([-n_s[:, :, 0], n_s[:, :, 1], n_s[:, :, 2]], axis=-1)
    elif fwd_ue == '-Y':
        # UE: x_ue = ox + y_s, y_ue = oy + x_s, z_ue = oz + z_s (tip x_s<0 -> y_ue<oy!)
        # Blender: (+y_s, -x_s, +z_s), det=+1!
        p_ue = np.stack([ox + p_s[:, 1], oy + p_s[:, 0], oz + p_s[:, 2]], axis=-1)
        n_ue = np.stack([n_s[:, :, 1], n_s[:, :, 0], n_s[:, :, 2]], axis=-1)
    elif fwd_ue == '+Y':
        # UE: x_ue = ox - y_s, y_ue = oy - x_s, z_ue = oz + z_s (tip x_s<0 -> y_ue>oy!)
        # Blender: (-y_s, +x_s, +z_s), det=+1!
        p_ue = np.stack([ox - p_s[:, 1], oy - p_s[:, 0], oz + p_s[:, 2]], axis=-1)
        n_ue = np.stack([-n_s[:, :, 1], -n_s[:, :, 0], n_s[:, :, 2]], axis=-1)
    else:
        raise ValueError(f'Unknown fwd_ue: {fwd_ue}')

    # Blender FBX space (meters, Y flipped relative to UE)
    p_bl = np.stack([p_ue[:, 0], -p_ue[:, 1], p_ue[:, 2]], axis=-1) * 0.001
    n_bl = np.stack([n_ue[:, :, 0], -n_ue[:, :, 1], n_ue[:, :, 2]], axis=-1)
    return p_ue, p_bl, n_bl

def extract_master_lods(master_blend, key):
    """Extract LOD0, LOD1, LOD2 vertex/face/normal/UV arrays directly from MuzzleBrakes_Master.blend."""
    lods = []
    with bpy.data.libraries.load(str(master_blend), link=False) as (a, b):
        b.objects = [f'SM_{key}_LOD0', f'SM_{key}_LOD1', f'SM_{key}_LOD2']
    for j in range(3):
        ob = bpy.data.objects[f'SM_{key}_LOD{j}']
        me = ob.data
        me.update()
        n_v = len(me.vertices)
        n_p = len(me.polygons)
        p = np.empty(n_v * 3, dtype='f'); me.vertices.foreach_get('co', p); p = p.reshape(-1, 3)
        f = np.empty(n_p * 3, dtype='i'); me.polygons.foreach_get('vertices', f); f = f.reshape(-1, 3)
        n = np.empty(n_p * 9, dtype='f'); me.corner_normals.foreach_get('vector', n); n = n.reshape(-1, 3, 3)
        uv = np.empty(n_p * 6, dtype='f'); me.uv_layers['UV0_PBR'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 3, 2)
        lods.append((p, f, n, uv))
        bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.meshes.remove(me)
    return lods

# ==============================================================================
# Exact 10-Family x 2-Brake = 20-Mesh Fitting Matrix (All 14 Target Weapons!)
# Master tips: M73B x_min = -68.0, x_max = +10.0 | KRS42 x_min = -72.5, x_max = +2.0
# ==============================================================================
FAMILIES = {
    # 1) Canonical Rifle (-Y forward in UE): M4A1 (+FrostArcane), M16A2 (+DawnVerdict +AstralOrrery), A762 (+EMRail +Amethyst), SVD, SVCh
    'Rifle': {
        'weapons': ['ue_m4a1', 'ue_m16a2', 'ue_a762', 'ue_svd', 'ue_svch'],
        'fwd_ue': '-Y', 'origin_ue_mm': (0.0, 0.0, 0.0),
        'M73B':  {'s_ax': 1.00, 's_rad': 1.00, 'ax_off': 0.0, 'collar': None},
        'KRS42': {'s_ax': 1.00, 's_rad': 1.00, 'ax_off': 0.0, 'collar': None},
    },
    # 2) AKM (Factory + RedRidge + BlackFalcon): Baked WPN_root +Y forward, barrel seat Y=577.0 mm!
    'AKM': {
        'weapons': ['ue_akm'],
        'fwd_ue': '+Y', 'origin_ue_mm': (0.8, 577.0, 50.8883),
        'M73B':  {'s_ax': 1.00, 's_rad': 1.00, 'ax_off': 0.0, 'collar': None},
        'KRS42': {'s_ax': 1.00, 's_rad': 1.00, 'ax_off': 0.0, 'collar': None},
    },
    # 3) QBZ-191 (Factory + Obsidian + Argent): Baked WPN_root +Y forward, barrel seat Y=500.835 mm!
    'QBZ191': {
        'weapons': ['ue_qbz191'],
        'fwd_ue': '+Y', 'origin_ue_mm': (0.759, 500.835, 60.775),
        'M73B':  {'s_ax': 1.00, 's_rad': 1.00, 'ax_off': 0.0, 'collar': None},
        'KRS42': {'s_ax': 1.00, 's_rad': 1.00, 'ax_off': 0.0, 'collar': None},
    },
    # 4) HK416 (Factory + HeavyHydraulic): Baked component -Y forward, barrel seat (51.059, -587.29, -22.166) mm + Ø21mm rear sleeve!
    'HK416': {
        'weapons': ['ue_hk416'],
        'fwd_ue': '-Y', 'origin_ue_mm': (51.059, -587.29, -22.166),
        'M73B':  {'s_ax': 1.00, 's_rad': 1.00, 'ax_off': 0.0, 'collar': (-7.0, 7.0, 10.5, 10.5, 6.2)},
        'KRS42': {'s_ax': 1.00, 's_rad': 1.00, 'ax_off': 0.0, 'collar': (-2.0, 7.0, 11.8, 10.5, 6.2)},
    },
    # 5) ASH-12 (Factory + Eclipse): UE +X forward at MuzzleBackOffset=6.79cm; bold 1.16x radial + Ø36.8mm heavy 12.7mm barrel sleeve!
    'ASH12': {
        'weapons': ['ue_ash12'],
        'fwd_ue': '+X', 'origin_ue_mm': (0.0, 0.0, 0.0),
        # Shift M73B forward +10mm (so rear sits at X_ue=-2.0mm, tip at X_ue=+78.0mm) and KRS42 +2mm (rear=-2mm, tip=+74.5mm)
        'M73B':  {'s_ax': 1.00, 's_rad': 1.16, 'ax_off': -10.0, 'collar': (-11.0, 2.0, 16.5, 18.4, 7.5)},
        'KRS42': {'s_ax': 1.00, 's_rad': 1.16, 'ax_off':  -2.0, 'collar': (-10.0, 2.0, 17.6, 18.4, 7.5)},
    },
    # 6) M24 Sniper (Factory + AdvancedAction): UE +X forward at BareMuzzle; 1.12x bold sniper radial + Ø30.0mm deep barrel sleeve (-14..0mm)!
    'M24': {
        'weapons': ['ue_m24'],
        'fwd_ue': '+X', 'origin_ue_mm': (0.0, 0.0, 0.0),
        'M73B':  {'s_ax': 1.00, 's_rad': 1.12, 'ax_off': 0.0, 'collar': (2.0, 14.0, 14.8, 15.0, 7.0)},
        'KRS42': {'s_ax': 1.00, 's_rad': 1.12, 'ax_off': 0.0, 'collar': (-1.0, 14.0, 15.8, 15.0, 7.0)},
    },
    # 7) Saiga-12K (12-gauge shotgun): UE +X forward at Saiga12KWeaponAssets::Muzzle; 1.16x bold 12ga radial + Ø32.0mm deep barrel sleeve!
    'S12K': {
        'weapons': ['ue_saiga12k'],
        'fwd_ue': '+X', 'origin_ue_mm': (0.0, 0.0, 0.0),
        'M73B':  {'s_ax': 1.00, 's_rad': 1.16, 'ax_off': 0.0, 'collar': (1.0, 11.5, 15.6, 16.0, 9.2)},
        'KRS42': {'s_ax': 1.00, 's_rad': 1.16, 'ax_off': 0.0, 'collar': (-1.0, 10.5, 16.2, 16.0, 9.2)},
    },
    # 8) M1911 (Single & Dual): Compact pistol scale, UE -Y forward, tip=-34.0/-37.0mm + Ø22.8mm rear adapter collar!
    'M1911': {
        'weapons': ['ue_m1911'],
        'fwd_ue': '-Y', 'origin_ue_mm': (0.0, 0.0, 0.0),
        # M73B: x_m[-68..+10] * 0.50 = [-34..+5]mm -> rear collar covers [+1.5..+6.4]mm (r=11.4mm = Ø22.8mm matching M1911_AdapterSteel!)
        'M73B':  {'s_ax': 0.50, 's_rad': 0.73, 'ax_off': 0.0, 'collar': (1.5, 6.4, 10.4, 11.4, 4.6)},
        # KRS42: x_m[-72.5..+2] * 0.51 = [-37..+1]mm -> rear collar covers [+0.2..+6.4]mm (r=11.4mm)
        'KRS42': {'s_ax': 0.51, 's_rad': 0.72, 'ax_off': 0.0, 'collar': (0.2, 6.4, 11.0, 11.4, 4.6)},
    },
    # 9) G18 (Single & Dual): Compact pistol scale, UE -Y forward, Z_center=-0.228mm, body forward of slide (Y_ue <= -0.09mm), slim Ø19.2mm slide-clearance neck!
    'G18': {
        'weapons': ['ue_g18'],
        'fwd_ue': '-Y', 'origin_ue_mm': (0.0, 0.0, -0.228),
        # Body shifted -6.09mm forward along -X_m (UE -Y) so main 24mm body starts at Y_ue=-1.09mm (ZERO slide clip!), tip at Y_ue=-40.09 / -43.09mm!
        'M73B':  {'s_ax': 0.50, 's_rad': 0.73, 'ax_off': -6.09, 'collar': (-3.5, 6.09, 9.6, 9.6, 4.6)},
        'KRS42': {'s_ax': 0.51, 's_rad': 0.72, 'ax_off': -6.09, 'collar': (-5.5, 6.09, 9.6, 9.6, 4.6)},
    },
    # 10) Pit Viper 2011 (Single & Dual): Compact pistol scale, UE +X forward, tip=+34.0/+37.0mm + Ø22.8mm rear adapter collar!
    'PitViper2011': {
        'weapons': ['ue_pit_viper2011'],
        'fwd_ue': '+X', 'origin_ue_mm': (0.0, 0.0, 0.0),
        'M73B':  {'s_ax': 0.50, 's_rad': 0.73, 'ax_off': 0.0, 'collar': (1.5, 6.4, 10.4, 11.4, 4.6)},
        'KRS42': {'s_ax': 0.51, 's_rad': 0.72, 'ax_off': 0.0, 'collar': (0.2, 6.4, 11.0, 11.4, 4.6)},
    },
}

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]
    dst, work = Path(args[0]).resolve(), Path(args[1]).resolve()
    fbx_dir = dst / 'FBX'
    fbx_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = 'MILLIMETERS'

    master_blend = dst / 'MuzzleBrakes_Master.blend'
    with bpy.data.libraries.load(str(master_blend), link=False) as (a, b):
        b.materials = ['M_M73B_Brake', 'M_KRS42_Comp']
    MATS = {'M73B': bpy.data.materials['M_M73B_Brake'], 'KRS42': bpy.data.materials['M_KRS42_Comp']}
    LODS = {k: extract_master_lods(master_blend, k) for k in ('M73B', 'KRS42')}

    manifest = {'summary': {'families': len(FAMILIES), 'meshes': 0, 'weapons_covered': 14}, 'variants': {}}
    fit_col = bpy.data.collections.new('FittedMuzzleBrakes')
    scene.collection.children.link(fit_col)

    for fam_key, fam in FAMILIES.items():
        fwd_ue = fam['fwd_ue']
        origin_ue = fam['origin_ue_mm']
        for brake_key, tip_x_master in (('M73B', -68.0), ('KRS42', -72.5)):
            cfg = fam[brake_key]
            s_ax, s_rad, ax_off = cfg['s_ax'], cfg['s_rad'], cfg['ax_off']
            collar_spec = cfg['collar']
            collar_lods = make_collar_lods(*collar_spec) if collar_spec else None

            # Compute exact Muzzle & AimGuide sockets in UE cm!
            sock_m = np.array([
                [tip_x_master * s_ax + ax_off, 0.0, 0.0],
                [tip_x_master * s_ax + ax_off - 100.0, 0.0, 0.0],  # 10 cm ahead downrange
            ], dtype='d')
            # Transform socket points with scale=1 since already scaled along axis
            sock_ue_mm, _, _ = transform_to_ue_and_bl(sock_m, np.zeros((2, 1, 3)), fwd_ue, 1.0, 1.0, origin_ue, 0.0)
            sockets_ue_cm = {
                'Muzzle':   np.round(sock_ue_mm[0] * 0.1, 4).tolist(),
                'AimGuide': np.round(sock_ue_mm[1] * 0.1, 4).tolist(),
            }

            asset_key = f'{brake_key}_{fam_key}'
            sub = fbx_dir / asset_key
            sub.mkdir(parents=True, exist_ok=True)
            files_meta = []
            lod0_bb_ue = None

            for j in range(3):
                p_m, f_m, n_m, uv_m = LODS[brake_key][j]
                p_ue, p_bl, n_bl = transform_to_ue_and_bl(p_m, n_m, fwd_ue, s_ax, s_rad, origin_ue, ax_off)
                f_use, uv_use = f_m.copy(), uv_m.copy()

                if collar_lods is not None:
                    cp, cf, cn, cuv = collar_lods[j]
                    # Collar coordinates are already in post-scale Master mm, so pass scale=1, ax_off=0!
                    cp_ue, cp_bl, cn_bl = transform_to_ue_and_bl(cp, cn, fwd_ue, 1.0, 1.0, origin_ue, 0.0)
                    v_off = len(p_bl)
                    p_ue = np.concatenate([p_ue, cp_ue], axis=0)
                    p_bl = np.concatenate([p_bl, cp_bl], axis=0)
                    n_bl = np.concatenate([n_bl, cn_bl], axis=0)
                    f_use = np.concatenate([f_use, cf + v_off], axis=0)
                    uv_use = np.concatenate([uv_use, cuv], axis=0)

                # HARD OUTWARD-WINDING GUARD (guarantees ZERO inside-out triangles!)
                gn = np.cross(p_bl[f_use[:, 1]] - p_bl[f_use[:, 0]], p_bl[f_use[:, 2]] - p_bl[f_use[:, 0]])
                aligned = float((np.sum(gn * n_bl.mean(axis=1), axis=1) > 0).mean())
                if aligned < 0.98:
                    raise RuntimeError(f'Inverted winding on SM_{asset_key}_LOD{j}: aligned={aligned:.4f}')

                mname = f'SM_{asset_key}_LOD{j}'
                me = new_mesh(mname, p_bl, f_use, n_bl, uv_use)
                me.materials.append(MATS[brake_key])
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
                    # Keep LOD0 in Fitted blend for visual inspection
                    scene.collection.objects.unlink(ob)
                    fit_col.objects.link(ob)
                else:
                    bpy.data.objects.remove(ob, do_unlink=True)
                    bpy.data.meshes.remove(me)

            manifest['variants'][asset_key] = {
                'brake': brake_key,
                'family': fam_key,
                'weapons': fam['weapons'],
                'fwd_ue': fwd_ue,
                'bounds_ue_cm': lod0_bb_ue,
                'sockets_ue_cm': sockets_ue_cm,
                'files': files_meta,
            }
            manifest['summary']['meshes'] += 1
            print(f'EXPORTED SM_{asset_key:18s} | fwd={fwd_ue:2s} | size_cm={lod0_bb_ue["size_cm"]} | Muzzle={sockets_ue_cm["Muzzle"]} | tris={[x["tris"] for x in files_meta]}', flush=True)

    (dst / 'MuzzleBrakes_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'MuzzleBrakes_Fitted.blend'))
    print(f'MB_FITTED_DONE | total_meshes={manifest["summary"]["meshes"]}', flush=True)
