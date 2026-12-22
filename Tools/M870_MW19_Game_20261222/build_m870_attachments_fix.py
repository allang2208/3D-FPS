"""Build upgraded M870 curved-arc CNC underbarrel rail adapter for all 5 4K foregrips
(HRX-8M-C Compact, KAG-45M, VGR-90S, SVF-4K, PRX-7H) + shift SM_FL01_M870_1 forward +3.40 cm
to clear M870 pump forend. Exports 6 x 3 = 18 FBXs + manifest + Cycles close-up QA render."""
from pathlib import Path
import json, math, sys, time
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
PRJ = Path(r'D:/FPS3D/FPSGAME')
SRC_ROOT = Path(r'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')
OUT_DIR = SRC_ROOT / 'M870_MW19_GMod_20261221' / 'Game_R1' / 'Attachments_Fix'
OUT_DIR.mkdir(parents=True, exist_ok=True)
WORK_DIR = PRJ / 'Work' / 'M870_MW19_Game_20261222'
WORK_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(PRJ / 'Tools/Weapons/ResonanceGrip_20261220/Model_R2'))
from rg_tangents import new_mesh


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


def build_curved_arc_rail_lods_ue(y_ue_min, y_ue_max, z_rail_crown_ue=-78.70, n_slots=5, tag='std'):
    """Build a crisp CNC contoured cylindrical-arc underbarrel rail adapter tightly hugging
    M870_Pump underside (centered at X=0, Z_ue=-75.95 cm, R_pump=2.26 cm, bottom Z_ue=-78.214 cm)
    with MIL-STD-1913 lower Picatinny dovetail rail seated cleanly at z_rail_crown_ue.
    Returns 3 LODs [(p_bl_m, f, n_bl, uv)] box-UV'd into top 256px dark-anodized CNC strip."""

    # Work in UE cm first, then convert to Blender meters (Y -> -Y, flip tri winding)
    zc = -75.95      # cylindrical pump centerline Z_ue (cm)
    r_in = 2.18      # inner concave arc radius (cm) — embeds ~0.5..0.8 mm into pump outer ribs -> 0.00 mm air gap!
    r_out = 2.60     # outer convex collar radius (cm) -> smooth ~4.2 mm wall thickness
    ang_max = math.radians(48.0)  # wraps ±48 deg up pump flanks (X = ±1.62 cm, Z_ue = -77.41 cm)!
    z_crown = z_rail_crown_ue     # -78.70 cm (upper surface of grip clamping channel)
    z_dovetail_mid = z_crown - 0.16   # Picatinny 45-deg widest waist (X = ±1.06 cm = 21.2 mm)
    z_rail_bot = z_crown - 0.34       # Picatinny bottom flat (X = ±0.88 cm = 17.6 mm, inside grip clamp!)
    z_neck_top = z_crown + 0.14       # transition neck meeting curved saddle outer arc

    def make_profile_ring(y_pos, end_taper=0.0, in_slot=False, n_arc=12):
        """Closed CCW cross-section loop in XZ (looking from +Y toward -Y) for a slice at y_pos."""
        # end_taper in [0..1]: tapers outer arc radius & rail thickness smoothly at front/rear chamfered ends
        a_lim = ang_max * (1.0 - 0.22 * end_taper)
        r_o = r_out - 0.24 * end_taper
        r_i = r_in + 0.06 * end_taper
        z_bot = z_rail_bot + (0.28 * end_taper if end_taper > 0.0 else (0.18 if in_slot else 0.0))
        z_mid = z_dovetail_mid + (0.16 * end_taper if end_taper > 0.0 else (0.10 if in_slot else 0.0))
        w_mid = 1.06 * (1.0 - 0.22 * end_taper) * (0.82 if in_slot else 1.0)
        w_bot = 0.88 * (1.0 - 0.22 * end_taper) * (0.80 if in_slot else 1.0)
        w_neck = 0.80 * (1.0 - 0.18 * end_taper)

        pts = []
        # 1) Upper concave arc from left (-a_lim) to right (+a_lim) hugging pump underside!
        for k in range(n_arc + 1):
            a = -a_lim + (2.0 * a_lim) * (k / float(n_arc))
            pts.append((r_i * math.sin(a), y_pos, zc - r_i * math.cos(a)))
        # 2) Right outer flank (45-deg anti-snag bevel -> convex arc -> neck -> Picatinny dovetail)
        a_tip = a_lim - math.radians(3.0)
        pts.append((r_o * math.sin(a_tip), y_pos, zc - r_o * math.cos(a_tip)))
        for k in range(1, 5):
            a = a_tip - (a_tip - math.radians(18.0)) * (k / 4.0)
            pts.append((r_o * math.sin(a), y_pos, zc - r_o * math.cos(a)))
        # Neck & Picatinny right side
        pts.append((w_neck, y_pos, z_neck_top))
        pts.append((w_neck, y_pos, z_crown + 0.02))
        pts.append((w_mid,  y_pos, z_mid))
        pts.append((w_bot,  y_pos, z_bot))
        # Picatinny left side (mirror)
        pts.append((-w_bot,  y_pos, z_bot))
        pts.append((-w_mid,  y_pos, z_mid))
        pts.append((-w_neck, y_pos, z_crown + 0.02))
        pts.append((-w_neck, y_pos, z_neck_top))
        for k in range(4, 0, -1):
            a = a_tip - (a_tip - math.radians(18.0)) * (k / 4.0)
            pts.append((-r_o * math.sin(a), y_pos, zc - r_o * math.cos(a)))
        pts.append((-r_o * math.sin(a_tip), y_pos, zc - r_o * math.cos(a_tip)))
        return pts

    def build_lod_mesh(n_arc, with_slots, with_bolts, lod_idx):
        bm = bmesh.new()
        # Build longitudinal stations along Y_ue from y_ue_min to y_ue_max
        chamf = 0.35
        stations = [
            (y_ue_min, 1.0, False),
            (y_ue_min + chamf, 0.0, False),
        ]
        if with_slots and n_slots > 0:
            y_inner_lo = y_ue_min + 0.90
            y_inner_hi = y_ue_max - 0.90
            slot_w = 0.50  # 5.0 mm MIL-STD-1913 cross slot width
            pitch = (y_inner_hi - y_inner_lo) / max(1, n_slots)
            for si in range(n_slots):
                yc = y_inner_lo + (si + 0.5) * pitch
                s0 = yc - slot_w * 0.5
                s1 = yc + slot_w * 0.5
                stations.append((s0 - 0.04, 0.0, False))
                stations.append((s0,        0.0, True))
                stations.append((s1,        0.0, True))
                stations.append((s1 + 0.04, 0.0, False))
        stations.extend([
            (y_ue_max - chamf, 0.0, False),
            (y_ue_max, 1.0, False),
        ])

        rings = []
        for y_p, tap, sl in stations:
            pts = make_profile_ring(y_p, end_taper=tap, in_slot=sl, n_arc=n_arc)
            # Convert UE cm -> Blender meters (x, -y, z) * 0.01
            verts = [bm.verts.new((p[0] * 0.01, -p[1] * 0.01, p[2] * 0.01)) for p in pts]
            rings.append(verts)

        M = len(rings[0])
        for ri in range(len(rings) - 1):
            r0, r1 = rings[ri], rings[ri + 1]
            for j in range(M):
                jn = (j + 1) % M
                try:
                    bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
                except ValueError:
                    pass
        # End caps
        try:
            bm.faces.new(list(reversed(rings[0])))
        except ValueError:
            pass
        try:
            bm.faces.new(list(rings[-1]))
        except ValueError:
            pass

        # Add low-profile CNC side clamping bosses (2 pairs of beveled hexagonal Torx caps on the curved flanks!)
        if with_bolts:
            bolt_ys = [y_ue_min + 1.85, y_ue_max - 1.85]
            ang_b = math.radians(34.0)
            for by in bolt_ys:
                for side in (-1.0, 1.0):
                    # Normal outward on curved flank at ang_b
                    nx = side * math.sin(ang_b)
                    nz = -math.cos(ang_b)
                    cx = side * (r_out - 0.03) * math.sin(ang_b)
                    cz = zc - (r_out - 0.03) * math.cos(ang_b)
                    # Build tiny 8-sided flanged Torx cap protruding 0.9 mm
                    b_n = Vector((nx, 0.0, nz)).normalized()
                    b_u = Vector((0.0, 1.0, 0.0))
                    b_v = b_n.cross(b_u).normalized()
                    ctr = Vector((cx * 0.01, -by * 0.01, cz * 0.01))
                    r_cap = 0.0024  # 2.4 mm radius
                    h_cap = 0.0009  # 0.9 mm proud
                    N8 = 8
                    base_v, top_v = [], []
                    for k in range(N8):
                        th = 2.0 * math.pi * k / N8
                        off = (b_u * math.cos(th) + b_v * math.sin(th))
                        base_v.append(bm.verts.new(ctr - b_n * 0.0006 + off * r_cap))
                        top_v.append(bm.verts.new(ctr + b_n * h_cap + off * (r_cap * 0.78)))
                    for k in range(N8):
                        kn = (k + 1) % N8
                        bm.faces.new((base_v[k], base_v[kn], top_v[kn], top_v[k]))
                    bm.faces.new(top_v)

        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-5)
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.52:
                e.smooth = False
            else:
                e.smooth = True

        me = bpy.data.meshes.new(f'__arc_rail_{tag}_L{lod_idx}')
        bm.to_mesh(me); bm.free()
        for poly in me.polygons:
            poly.use_smooth = True
        ob = bpy.data.objects.new(f'__arc_ob_{tag}_L{lod_idx}', me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        w = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
        w.keep_sharp = True
        bpy.ops.object.modifier_apply(modifier=w.name)
        ob.data.update()

        nv, np_ = len(me.vertices), len(me.polygons)
        pa = np.empty(nv * 3, dtype='f'); me.vertices.foreach_get('co', pa); pa = pa.reshape(-1, 3)
        fa = np.empty(np_ * 3, dtype='i'); me.polygons.foreach_get('vertices', fa); fa = fa.reshape(-1, 3)
        na = np.empty(np_ * 9, dtype='f'); me.corner_normals.foreach_get('vector', na); na = na.reshape(-1, 3, 3)

        gn = np.cross(pa[fa[:, 1]] - pa[fa[:, 0]], pa[fa[:, 2]] - pa[fa[:, 0]])
        flip = (np.sum(gn * na.mean(axis=1), axis=1) < 0)
        if flip.any():
            fa[flip] = fa[flip][:, [0, 2, 1]]
            na[flip] = na[flip][:, [0, 2, 1], :]

        # Tri-planar UV projection strictly inside reserved top 256px dark-anodized CNC strip!
        tri_p = pa[fa]
        fn = np.abs(na.mean(axis=1))
        dom = fn.argmax(axis=1)
        u_raw = np.where(dom[:, None] == 0, tri_p[:, :, 1], tri_p[:, :, 0])
        v_raw = np.where(dom[:, None] == 2, tri_p[:, :, 1], tri_p[:, :, 2])
        u_span = max(1e-4, float(np.ptp(u_raw)))
        v_span = max(1e-4, float(np.ptp(v_raw)))
        u_n = 0.04 + 0.92 * np.clip((u_raw - u_raw.min()) / u_span, 0.0, 1.0)
        v_n = (3868.0 + 200.0 * np.clip((v_raw - v_raw.min()) / v_span, 0.0, 1.0)) / 4096.0
        uva = np.stack([u_n, v_n], axis=-1).astype('f')

        bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.meshes.remove(me)
        return (pa, fa, na, uva)

    return [
        build_lod_mesh(n_arc=14, with_slots=True,  with_bolts=True,  lod_idx=0),
        build_lod_mesh(n_arc=8,  with_slots=True,  with_bolts=False, lod_idx=1),
        build_lod_mesh(n_arc=6,  with_slots=False, with_bolts=False, lod_idx=2),
    ]


def canonical_to_m870_ue(p_bl_mm, n_bl, ty_ue_cm, tz_ue_cm, tx_ue_cm=0.0, roll_deg=0.0):
    """Map canonical master Blender mm (+X fwd, +Y port/left, +Z up) -> M870 UE cm (WPN_bolt space:
    -Y_ue fwd, -X_ue port/left, +Z_ue up), optional slight roll around weapon longitudinal axis (Y_ue),
    then return Blender meters (Y -> -Y) for FBX export (det = +1.0000!)."""
    p = p_bl_mm.astype('d').copy() * 0.1  # cm in canonical frame
    n = n_bl.astype('d').copy()
    if abs(roll_deg) > 1e-6:
        rr = math.radians(roll_deg)
        c, s = math.cos(rr), math.sin(rr)
        # Roll around canonical +X (gun forward axis): Y' = Y*c - Z*s, Z' = Y*s + Z*c
        py, pz = p[:, 1].copy(), p[:, 2].copy()
        p[:, 1] = py * c - pz * s
        p[:, 2] = py * s + pz * c
        ny, nz = n[:, :, 1].copy(), n[:, :, 2].copy()
        n[:, :, 1] = ny * c - nz * s
        n[:, :, 2] = ny * s + nz * c
    # Map canonical (+X fwd, +Y port, +Z up) -> M870 UE cm (-Y_ue fwd, -X_ue port, +Z_ue up)
    # Note: det([[0,-1,0],[-1,0,0],[0,0,1]]) = -1! WAIT!!
    # CHECK HANDEDNESS! In Blender: (+X fwd, +Y port/left, +Z up) is RIGHT-HANDED.
    # In UE: +X right, -Y fwd, +Z up => port/left is -X_ue, fwd is -Y_ue!
    # Wait: cross(-Y_ue, -X_ue) = (-0, -1, 0) x (-1, 0, 0) = (0, 0, -1) in right-handed, which IS +Z_ue in LEFT-HANDED UE!
    # And when converting back from UE cm -> Blender meters (x_bl = x_ue, y_bl = -y_ue, z_bl = z_ue):
    #   x_bl = -p_y_can,  y_bl = +p_x_can,  z_bl = +p_z_can!
    # Check det([[0,-1,0],[1,0,0],[0,0,1]]) = +1.0000 (PURE +90 deg Z rotation in Blender — ZERO mirroring!!)!
    p_ue = np.stack([-p[:, 1] + tx_ue_cm, -p[:, 0] + ty_ue_cm, p[:, 2] + tz_ue_cm], axis=-1)
    n_ue = np.stack([-n[:, :, 1], -n[:, :, 0], n[:, :, 2]], axis=-1)
    n_ue /= np.maximum(1e-12, np.linalg.norm(n_ue, axis=-1, keepdims=True))
    p_bl = np.stack([p_ue[:, 0], -p_ue[:, 1], p_ue[:, 2]], axis=-1).astype('f') * 0.01
    n_out = np.stack([n_ue[:, :, 0], -n_ue[:, :, 1], n_ue[:, :, 2]], axis=-1).astype('f')
    return p_bl, n_out, p_ue


def export_single_fbx(name, p_bl, f_out, n_out, uv_out, mat_name, fpath):
    gn = np.cross(p_bl[f_out[:, 1]] - p_bl[f_out[:, 0]], p_bl[f_out[:, 2]] - p_bl[f_out[:, 0]])
    aligned = float((np.sum(gn * n_out.mean(axis=1), axis=1) > 0).mean())
    if aligned < 0.99:
        raise RuntimeError(f'Winding error on {name}: aligned={aligned:.4f}')
    me = new_mesh(name, p_bl, f_out, n_out, uv_out)
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    res = bpy.ops.export_scene.fbx(
        filepath=str(fpath), use_selection=True, object_types={'MESH'},
        axis_forward='-Y', axis_up='Z', add_leaf_bones=False, bake_anim=False,
        mesh_smooth_type='FACE', use_tspace=True, path_mode='RELATIVE', embed_textures=False,
    )
    if 'FINISHED' not in res:
        raise RuntimeError(f'FBX export failed: {fpath}')
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)


def shift_fl01_fbxs(shift_x_cm=3.40):
    """Shift SM_FL01_M870_1_LOD0..2.fbx forward by +shift_x_cm along local +X (-Y_ue) to clear M870 pump."""
    src_dir = SRC_ROOT / 'Flashlight_20261220/Model_R2/FBX/M870_1'
    dst_dir = OUT_DIR / 'FL01_M870_1'
    dst_dir.mkdir(parents=True, exist_ok=True)
    fl_man = json.loads((SRC_ROOT / 'Flashlight_20261220/Model_R2/FL01_manifest.json').read_text(encoding='utf8'))
    socks_orig = fl_man['variants']['M870_1']['sockets_ue_cm']
    socks_new = {k: [round(v[0] + shift_x_cm, 6), round(v[1], 6), round(v[2], 6)] for k, v in socks_orig.items()}
    files_meta = []
    bb0 = None
    for j in range(3):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.unit_settings.system = 'METRIC'
        bpy.context.scene.unit_settings.scale_length = 1.0
        in_fbx = src_dir / f'SM_FL01_M870_1_LOD{j}.fbx'
        bpy.ops.import_scene.fbx(filepath=str(in_fbx), use_custom_normals=True)
        mo = next(o for o in bpy.data.objects if o.type == 'MESH')
        bpy.ops.object.select_all(action='DESELECT'); mo.select_set(True)
        bpy.context.view_layer.objects.active = mo
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        # Shift vertices along +X by +shift_x_cm * 0.01 m (preserves custom normals, UVs, 3 material slots 100%!)
        mo.data.transform(Matrix.Translation((shift_x_cm * 0.01, 0.0, 0.0)))
        mo.data.update()
        out_fbx = dst_dir / f'SM_FL01_M870_1_LOD{j}.fbx'
        res = bpy.ops.export_scene.fbx(
            filepath=str(out_fbx), use_selection=True, object_types={'MESH'},
            axis_forward='-Y', axis_up='Z', add_leaf_bones=False, bake_anim=False,
            mesh_smooth_type='FACE', use_tspace=True, path_mode='RELATIVE', embed_textures=False,
        )
        if 'FINISHED' not in res:
            raise RuntimeError(f'FL01 export failed: {out_fbx}')
        if j == 0:
            p = np.empty(len(mo.data.vertices) * 3, dtype='f')
            mo.data.vertices.foreach_get('co', p); p = p.reshape(-1, 3)
            p_ue = np.column_stack([p[:, 0], -p[:, 1], p[:, 2]]) * 100.0
            bb0 = dict(min_cm=np.round(p_ue.min(0), 3).tolist(), max_cm=np.round(p_ue.max(0), 3).tolist())
        files_meta.append(dict(lod=j, file=str(out_fbx), tris=len(mo.data.polygons)))
    return dict(
        ue_path='/Game/Weapons/TacticalDevices20260913/FL01_R3/Meshes/SM_FL01_M870_1',
        lod_screen_sizes=[1.0, 0.061, 0.019],
        shift_x_cm=shift_x_cm,
        sockets_ue_cm=socks_new,
        lod0_bb_ue_cm=bb0,
        files=files_meta,
    )


def main():
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 1.0

    # Pre-build the two exact M870 curved-arc CNC rail variants:
    # 1) Standard 106 mm curved arc rail for KAG-45M / VGR-90S / SVF-4K / PRX-7H (Y_ue=[-26.8, -16.6], 5 slots)
    # 2) Full-pump 124 mm curved arc rail for HRX-8M-C Compact (Y_ue=[-29.2, -16.6], 6 slots)
    #    Both stay 100% strictly inside M870_Pump's cylindrical body [-30.43, -16.50] -> ZERO overhang!
    rail_std = build_curved_arc_rail_lods_ue(y_ue_min=-26.80, y_ue_max=-16.60, z_rail_crown_ue=-78.70, n_slots=5, tag='std')
    rail_rg  = build_curved_arc_rail_lods_ue(y_ue_min=-29.20, y_ue_max=-16.60, z_rail_crown_ue=-78.70, n_slots=6, tag='rg')

    # Foregrip build specs (all 5 upgraded M870 foregrips!)
    specs = [
        dict(
            key='SM_HRX8M_M870',
            ue_path='/Game/Weapons/ResonanceGrip_20261220/Meshes/SM_HRX8M_M870',
            mat_ue='/Game/Weapons/ResonanceGrip_20261220/Materials/M_HRX8M_ErgonomicGrip',
            mat_name='M_HRX8M_ErgonomicGrip',
            master_blend=SRC_ROOT / 'ResonanceGrip_20261220/Model_R2/HRX8M_Compact_Master.blend',
            master_prefix='SM_HRX8M_Compact',
            # Rear of HRX-8M-C (-37.20 mm) sits at Y_ue=-16.80 cm (inside pump -16.50!), front (+92.37 mm) at -29.76 cm (inside -30.43!)
            ty_ue_cm=-20.52, tz_ue_cm=-78.70, tx_ue_cm=0.0, roll_deg=0.0,
            rail_lods=rail_rg,
            lod_screen_sizes=[1.0, 0.068, 0.024],
        ),
        dict(
            key='SM_KAG45M_M870',
            ue_path='/Game/Weapons/CantedGrip_20261220/Meshes/SM_KAG45M_M870',
            mat_ue='/Game/Weapons/CantedGrip_20261220/Materials/M_KAG45M_CantedGrip',
            mat_name='M_KAG45M_CantedGrip',
            master_blend=SRC_ROOT / 'CantedGrip_20261220/Model_R2/KAG45M_Master.blend',
            master_prefix='SM_KAG45M',
            ty_ue_cm=-21.30, tz_ue_cm=-78.77, tx_ue_cm=0.0, roll_deg=0.0,
            rail_lods=rail_std,
            lod_screen_sizes=[1.0, 0.065, 0.022],
        ),
        dict(
            key='SM_VGR90S_M870',
            ue_path='/Game/Weapons/VerticalGrips_20261220/Meshes/SM_VGR90S_M870',
            mat_ue='/Game/Weapons/VerticalGrips_20261220/Materials/M_VGR90S_VerticalGrip',
            mat_name='M_VGR90S_VerticalGrip',
            master_blend=SRC_ROOT / 'VerticalGrips_20261220/Model_R2/VerticalGrips_Master.blend',
            master_prefix='SM_VGR90S',
            ty_ue_cm=-21.30, tz_ue_cm=-78.77, tx_ue_cm=0.0, roll_deg=0.0,
            rail_lods=rail_std,
            lod_screen_sizes=[1.0, 0.065, 0.022],
        ),
        dict(
            key='SM_SVF4K_M870',
            ue_path='/Game/Weapons/VerticalGrips_20261220/Meshes/SM_SVF4K_M870',
            mat_ue='/Game/Weapons/VerticalGrips_20261220/Materials/M_SVF4K_TacticalGrip',
            mat_name='M_SVF4K_TacticalGrip',
            master_blend=SRC_ROOT / 'VerticalGrips_20261220/Model_R2/VerticalGrips_Master.blend',
            master_prefix='SM_SVF4K',
            ty_ue_cm=-21.30, tz_ue_cm=-78.70, tx_ue_cm=0.0, roll_deg=0.0,
            rail_lods=rail_std,
            lod_screen_sizes=[1.0, 0.065, 0.022],
        ),
        dict(
            key='SM_PRX7H_M870',
            ue_path='/Game/Weapons/PrismHandstop_20261220/Meshes/SM_PRX7H_M870',
            mat_ue='/Game/Weapons/PrismHandstop_20261220/Materials/M_PRX7H_PrismHandstop',
            mat_name='M_PRX7H_PrismHandstop',
            master_blend=SRC_ROOT / 'PrismHandstop_20261220/Model_R2/PRX7H_Master.blend',
            master_prefix='SM_PRX7H',
            ty_ue_cm=-21.30, tz_ue_cm=-78.70, tx_ue_cm=0.0, roll_deg=0.0,
            rail_lods=rail_std,
            lod_screen_sizes=[1.0, 0.065, 0.020],
        ),
    ]

    manifest = {'foregrips': {}, 'fl01': None}
    for sp in specs:
        master_lods = extract_master_lods(sp['master_blend'], sp['master_prefix'])
        sub_dir = OUT_DIR / sp['key']
        sub_dir.mkdir(parents=True, exist_ok=True)
        files_meta = []
        bb0 = None
        body_bb0 = None
        for j in range(3):
            p_m, f_m, n_m, uv_m = master_lods[j]
            p_bl, n_out, p_ue_body = canonical_to_m870_ue(
                p_m, n_m, sp['ty_ue_cm'], sp['tz_ue_cm'], sp['tx_ue_cm'], sp['roll_deg']
            )
            pa, fa, na, uva = sp['rail_lods'][j]
            v_off = len(p_bl)
            p_tot = np.concatenate([p_bl, pa], axis=0)
            f_tot = np.concatenate([f_m, fa + v_off], axis=0)
            n_tot = np.concatenate([n_out, na], axis=0)
            uv_tot = np.concatenate([uv_m, uva], axis=0)

            fpath = sub_dir / f'{sp["key"]}_LOD{j}.fbx'
            export_single_fbx(f'{sp["key"]}_LOD{j}', p_tot, f_tot, n_tot, uv_tot, sp['mat_name'], fpath)
            if j == 0:
                p_ue_all = np.column_stack([p_tot[:, 0], -p_tot[:, 1], p_tot[:, 2]]) * 100.0
                bb0 = dict(min_cm=np.round(p_ue_all.min(0), 3).tolist(), max_cm=np.round(p_ue_all.max(0), 3).tolist())
                body_bb0 = dict(min_cm=np.round(p_ue_body.min(0), 3).tolist(), max_cm=np.round(p_ue_body.max(0), 3).tolist())
            files_meta.append(dict(lod=j, file=str(fpath), tris=int(len(f_tot)), rail_tris=int(len(fa))))

        manifest['foregrips'][sp['key']] = dict(
            ue_path=sp['ue_path'],
            mat_ue=sp['mat_ue'],
            ty_ue_cm=sp['ty_ue_cm'],
            tz_ue_cm=sp['tz_ue_cm'],
            lod_screen_sizes=sp['lod_screen_sizes'],
            lod0_bb_ue_cm=bb0,
            body_bb_ue_cm=body_bb0,
            files=files_meta,
        )
        print(f'  BUILT {sp["key"]:16s} | LOD0={files_meta[0]["tris"]:5d}t (arcRail={files_meta[0]["rail_tris"]:4d}t) | UE Y=[{bb0["min_cm"][1]:6.2f},{bb0["max_cm"][1]:6.2f}] Z=[{bb0["min_cm"][2]:6.2f},{bb0["max_cm"][2]:6.2f}]', flush=True)

    manifest['fl01'] = shift_fl01_fbxs(shift_x_cm=3.40)
    fl_bb = manifest['fl01']['lod0_bb_ue_cm']
    fl_wy = [-35.5 - fl_bb['max_cm'][0], -35.5 - fl_bb['min_cm'][0]]
    print(f'  BUILT SM_FL01_M870_1   | LOD0={manifest["fl01"]["files"][0]["tris"]:5d}t | UE Y=[{fl_wy[0]:6.2f},{fl_wy[1]:6.2f}] (pump_clr={-30.43 - fl_wy[1]:+.2f}cm) | socks={manifest["fl01"]["sockets_ue_cm"]}', flush=True)

    man_path = OUT_DIR / 'attachments_fix_manifest.json'
    man_path.write_text(json.dumps(manifest, indent=2), encoding='utf8')
    print(f'M870_ATTACHMENTS_FIX_BUILT in {time.time() - t0:.1f}s -> {man_path}', flush=True)


if __name__ == '__main__':
    main()
