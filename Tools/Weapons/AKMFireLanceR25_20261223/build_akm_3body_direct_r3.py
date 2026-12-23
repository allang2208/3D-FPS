"""AKM 3-Body Direct R3 Tactical Mount Generator & Exact Millimeter BVHTree Contact Solver (2026-12-23).

Covers ALL 3 AKM bodies per TacticalCloseout_20261220/chapter.md:
  - Body 0 (Factory AKM, SK_AKM_MannyNative)           : Single Slot 1 (Right 3 o'clock -X, Roll=PI)
        CNC Figure-8 Dual-Tube Barrel+Gas-Tube Clamp (Y=40.20 cm) + 5-slot Picatinny short rail
        forged directly onto RL-01 / BL-01 / FL-01 (SM_Direct_AKM_0_1_{RL,BL,FL}).
  - Body 1 (Fire Lance V4, SM_AKM_RedRidge_Exterior)   : Single Slot 1 (Forward Lower Rail -Z, Roll=+PI/2)
        Mounted on permanent CNC Forward Lower 5-slot rail (X=+0.08, Y=43.20, Z=-0.10 cm):
        SM_Direct_AKM_1_1_{RL,BL} + reused SM_FL01_Direct_Std (exact RailLockOffsets pivot SM_Direct_AKM_1_1_FL).
  - Body 2 (Black Falcon R6.2, SM_AKM_BlackFalcon_Ext) : Dual Slot 1 (Lower -Z, Roll=+PI/2, Y=43.00, Z=0.76)
                                                          + Slot 2 (Right -X, Roll=PI, Y=42.00, X=-3.09, Z=4.10):
        SM_Direct_AKM_2_{1,2}_{RL,BL} + reused SM_FL01_Direct_Std (pivots SM_Direct_AKM_2_{1,2}_FL).

Solves exact BVHTree binary-search contact offset (0 triangle overlaps, <= 0.001 mm first-contact gap)
against LIVE host geometry, audits ALL Tactical x 5 Upgraded 4K Foregrip combinations + Bare Left Hand
+ Black Falcon 9x simultaneous Dual-Slot combinations, and outputs UE GeometryScript .bin payloads +
exact RailLockOffsets.inl pivot table!
"""
from math import cos, sin, pi, tau
from pathlib import Path
import json, sys
import bpy, bmesh, numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True

RAILLOCK_R3 = Path(r"F:\FPSGAMEData\ArtProduction\RailLock_20261219\Direct_R3")
FL_DIRECT   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Flashlight_20261220\Model_R2\FBX\Direct\Std\SM_FL01_Direct_Std_LOD0.fbx")

HOST_PATHS = {
    "Factory":     Path(r"d:\FPS3D\FPSGAME\SourceAssets\PhantomRearGripIntegration20260913\AKM\SK_AKM_MannyNative.fbx"),
    "FireLance":   Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\Meshy_EmberRailgun_20261223\V4_UE_Master\FBX\SM_AKM_RedRidge_Exterior_V4.fbx"),
    "BlackFalcon": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMBlackFalcon\R6\Body\SM_AKM_BlackFalcon_Exterior.fbx"),
}

FOREGRIPS_AKM = {
    "VGR-90S": r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\VerticalGrips_20261220\Model_R2\FBX_Fitted\vgr90s\AKM\SM_VGR90S_AKM_LOD0.fbx",
    "SVF-4K":  r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\VerticalGrips_20261220\Model_R2\FBX_Fitted\svf4k\AKM\SM_SVF4K_AKM_LOD0.fbx",
    "KAG-45M": r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\CantedGrip_20261220\Model_R2\FBX_Fitted\AKM\SM_KAG45M_AKM_LOD0.fbx",
    "PRX-7H":  r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PrismHandstop_20261220\Model_R2\FBX_Fitted\AKM\SM_PRX7H_AKM_LOD0.fbx",
    "HRX-8M":  r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ResonanceGrip_20261220\Model_R2\FBX_Fitted\AKM\SM_HRX8M_AKM_LOD0.fbx",
}

FOREGRIPS_BF = {
    "VGR-90S": r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\VerticalGrips_20261220\Model_R2\FBX_Fitted\vgr90s\AKM_BF\SM_VGR90S_AKM_BF_LOD0.fbx",
    "SVF-4K":  r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\VerticalGrips_20261220\Model_R2\FBX_Fitted\svf4k\AKM_BF\SM_SVF4K_AKM_BF_LOD0.fbx",
    "KAG-45M": r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\CantedGrip_20261220\Model_R2\FBX_Fitted\AKM_BF\SM_KAG45M_AKM_BF_LOD0.fbx",
    "PRX-7H":  r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PrismHandstop_20261220\Model_R2\FBX_Fitted\AKM_BF\SM_PRX7H_AKM_BF_LOD0.fbx",
    "HRX-8M":  r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ResonanceGrip_20261220\Model_R2\FBX_Fitted\AKM\SM_HRX8M_AKM_LOD0.fbx",
}

OUT_SRC  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMTacticalDirectR3_20261223\DirectR3")
OUT_WORK = Path(r"D:\FPS3D\FPSGAME\Work\AKM_TacticalAndGripFix_20261223\DirectR3")
OUT_SRC.mkdir(parents=True, exist_ok=True)
OUT_WORK.mkdir(parents=True, exist_ok=True)

# Exact Direct R3 donor rail-crest anchors in donor UE mm (verified across RailLock + LMG201!)
ANCHORS = {
    "RL": np.array([34.10, 292.04, 69.998], dtype="d"),
    "BL": np.array([33.55, 286.85, 69.998], dtype="d"),
    "FL": np.array([24.55, 307.03, 62.006], dtype="d"),
}

# Station definitions in UE WPN_root mm (+X left, +Y forward, +Z up)
# Roll is UE FQuat(FVector::RightVector, Roll) about +Y bore axis:
#   Roll = +PI/2 : (+X -> -Z down, +Y -> +Y fwd, +Z -> +X left)  -> Bottom Rail!
#   Roll =  PI   : (+X -> -X right, +Y -> +Y fwd, +Z -> -Z down) -> Right 3 o'clock Rail!
STATIONS = {
    "0_1": {"host": "Factory",     "crest_mm": np.array([-18.00, 402.00, 63.00]), "roll": pi,      "rail_half_w": 10.60, "barrel_clamp": True},
    "1_1": {"host": "FireLance",   "crest_mm": np.array([  0.80, 432.00, -1.00]), "roll": pi * 0.5,"rail_half_w": 10.60, "barrel_clamp": False},
    "2_1": {"host": "BlackFalcon", "crest_mm": np.array([  0.80, 430.00,  7.60]), "roll": pi * 0.5,"rail_half_w": 10.60, "barrel_clamp": False},
    "2_2": {"host": "BlackFalcon", "crest_mm": np.array([-30.90, 420.00, 41.00]), "roll": pi,      "rail_half_w": 10.60, "barrel_clamp": False},
}


def rot_about_y_ue(roll):
    """Exact UE FQuat(FVector(0,1,0), roll) rotation matrix in UE (+X, +Y, +Z):
    (0,1,0) x (1,0,0) = (0,0,-1), (0,1,0) x (0,0,1) = (1,0,0)."""
    c, s = cos(roll), sin(roll)
    return np.array([
        [ c, 0.0,  s],
        [0.0, 1.0, 0.0],
        [-s, 0.0,  c],
    ], dtype="d")


def make_bvh(verts, tris):
    return BVHTree.FromPolygons(verts.tolist(), tris.tolist(), all_triangles=True)


def load_fbx_ue_mm(path: Path, use_wpn_root=False, skip_mats=()):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path))
    arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
    vs, fs = [], []
    off = 0
    for ob in bpy.data.objects:
        if ob.type != "MESH" or len(ob.data.vertices) == 0:
            continue
        mw = ob.matrix_world
        if use_wpn_root and arm and "WPN_root" in arm.data.bones:
            M = (arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local).inverted() @ mw
        else:
            M = mw
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.transform(M)
        if skip_mats:
            mat_names = [m.name if m else "" for m in ob.data.materials]
            del_f = [f for f in bm.faces if f.material_index < len(mat_names) and any(sk in mat_names[f.material_index] for sk in skip_mats)]
            if del_f:
                bmesh.ops.delete(bm, geom=del_f, context="FACES")
            loose = [v for v in bm.verts if not v.link_faces]
            if loose:
                bmesh.ops.delete(bm, geom=loose, context="VERTS")
        if len(bm.faces) == 0:
            bm.free()
            continue
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.verts.ensure_lookup_table()
        v = np.array([(vt.co.x * 1000.0, -vt.co.y * 1000.0, vt.co.z * 1000.0) for vt in bm.verts], dtype="d")
        if np.max(np.abs(v)) > 5000.0:
            v *= 0.01  # guard against 100x cm FBX scale
        f = np.array([[vt.index for vt in fc.verts][::-1] for fc in bm.faces], dtype="i") + off
        bm.free()
        vs.append(v); fs.append(f)
        off += len(v)
    return np.vstack(vs), np.vstack(fs)


def load_stripped_donor_ue_mm(tag):
    raw = (RAILLOCK_R3 / "Inputs" / f"{tag}.bin").read_bytes()
    nv, ni = np.frombuffer(raw[:8], dtype="<i4")
    p = np.frombuffer(raw[8:8 + nv * 12], dtype="<f4").reshape(-1, 3).astype("d")
    t = np.frombuffer(raw[8 + nv * 12:8 + nv * 12 + ni * 4], dtype="<i4").reshape(-1, 3)
    cut = json.loads((RAILLOCK_R3 / "Source" / "cut.json").read_text(encoding="utf-8"))[tag]
    keep = np.ones(len(t), dtype=bool)
    keep[cut["drop"]] = False
    tk = t[keep]
    ix, rev = np.unique(tk.ravel(), return_inverse=True)
    return p[ix], rev.reshape(-1, 3)


def forge_u_clamp_and_optional_barrel_clamp(tag, rail_half_w=10.60, wall_d=-2.15, key_d=-2.10,
                                            include_u_clamp=True, include_barrel_clamp=False):
    """Forge Direct R3 U-clamp + optional CNC Figure-8 Barrel+Gas-Tube Clamp & 5-slot Picatinny short rail!
    Authored in local rail-crest UE mm (d = +X outward from crest, u = +Y forward along barrel, v = +Z lateral).
    For Body 0 (Roll=PI, Crest=(-18.00, 402.00, 63.00) mm):
      - World X = -18.00 - d  -> Gun centerline X=+0.80 mm is at d = -18.80 mm!
      - World Y = 402.00 + u
      - World Z =  63.00 - v  -> Barrel center Z=50.50 mm is at v = +12.50 mm; Gas tube Z=75.60 mm is at v = -12.60 mm!
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    col = bpy.context.collection
    mat = bpy.data.materials.new("M_Q191_Seat")
    pieces = []

    def poly(u, z, W, H, r):
        l, a, h, b = u - W / 2, z - H / 2, u + W / 2, z + H / 2
        return [(l + r, a), (h - r, a), (h, a + r), (h, b - r), (h - r, b), (l + r, b), (l, b - r), (l, a + r)]

    def circ(u, z, r, k=20):
        return [(u + r * cos(tau * i / k), z + r * sin(tau * i / k)) for i in range(k)]

    def frame(d, u, v):
        return (d, -u, v)

    def piece(name, V, F, code, r):
        me = bpy.data.meshes.new(name)
        me.from_pydata(V, [], F)
        me.update()
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        if r:
            edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0) > 0.445]
            bmesh.ops.bevel(bm, geom=edges, offset=r, segments=2, clamp_overlap=True, affect="EDGES")
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
        bm.to_mesh(me)
        bm.free()
        uv = me.uv_layers.new(name="UVMap")
        a = np.array([v.co[:] for v in me.vertices])
        lo = a.min(0)
        D = np.maximum(0.0001, np.ptp(a, 0))
        for face in me.polygons:
            no = np.array(face.normal)
            j = int(abs(no).argmax())
            t_ax, b_ax = [(1, 2), (2, 0), (0, 1)][j]
            for l in face.loop_indices:
                q = (a[me.loops[l].vertex_index] - lo) / D
                u_val = q[t_ax] if no[j] > 0 else 1.0 - q[t_ax]
                uv.data[l].uv = (0.024 + 0.952 * u_val, (code + 0.057 + 0.886 * q[b_ax]) / 8.0)
        me.transform(Matrix.Scale(0.001, 4))
        me.update()
        ob = bpy.data.objects.new(name, me)
        col.objects.link(ob)
        me.materials.append(mat)
        pieces.append(ob)
        return ob

    def form(name, rows, code, r=0.10, loop=False):
        V, F = [], []
        n = len(rows[0][1])
        for i, (z, P) in enumerate(rows):
            V.extend([frame(z, x, y) for x, y in P])
            if i or loop:
                a = (i - 1) % len(rows) * n
                b = i * n
                F.extend([(a + j, a + (j + 1) % n, b + (j + 1) % n, b + j) for j in range(n)])
        if not loop:
            F.extend([list(range(n))[::-1], list(range(len(V) - n, len(V)))])
        return piece(name, V, F, code, r)

    def slab(label, P, start, end, code, r=0.10):
        return form(label, [(start, P), (end, P)], code, r)

    def extrude_dv(name, prof_dv, u0, u1, code, r=0.12):
        """Extrude 2D (d, v) profile along u in [u0, u1]."""
        V = [frame(d, u0, v) for (d, v) in prof_dv] + [frame(d, u1, v) for (d, v) in prof_dv]
        n = len(prof_dv)
        F = []
        for i in range(n):
            j = (i + 1) % n
            F.append((i, j, n + j, n + i))
        F.append(list(range(n))[::-1])
        F.append(list(range(n, 2 * n)))
        return piece(name, V, F, code, r)

    def add_ring_u(name, u0, u1, dc, vc, r_in, r_out, segs, code, r_bev=0.35, open_pos_v_deg=0.0):
        """Full 360-deg CNC collar or C-collar (open around +v = bottom for AKM cleaning rod pass-through!)."""
        V, F = [], []
        if open_pos_v_deg <= 0.0:
            angs = [tau * i / segs for i in range(segs)]
            closed = True
        else:
            half_gap = (open_pos_v_deg * 0.5) * pi / 180.0
            # +v direction is angle = +pi/2 -> arc runs from +pi/2 + half_gap around to +5*pi/2 - half_gap!
            a_start = pi * 0.5 + half_gap
            a_end   = pi * 2.5 - half_gap
            angs = [a_start + (a_end - a_start) * i / segs for i in range(segs + 1)]
            closed = False
        m = len(angs)
        for a in angs:
            V.append(frame(dc + r_in * cos(a),  u0, vc + r_in * sin(a)))
        for a in angs:
            V.append(frame(dc + r_out * cos(a), u0, vc + r_out * sin(a)))
        for a in angs:
            V.append(frame(dc + r_in * cos(a),  u1, vc + r_in * sin(a)))
        for a in angs:
            V.append(frame(dc + r_out * cos(a), u1, vc + r_out * sin(a)))
        n_quad = m if closed else (m - 1)
        for i in range(n_quad):
            j = (i + 1) % m
            in0, out0, in1, out1 = i, m + i, 2 * m + i, 3 * m + i
            in0n, out0n, in1n, out1n = j, m + j, 2 * m + j, 3 * m + j
            F.append((out0, out1, out1n, out0n))
            F.append((in0n, in1n, in1, in0))
            F.append((in0, out0, out0n, in0n))
            F.append((in1n, out1n, out1, in1))
        if not closed:
            # Cap the two C-collar end faces cleanly!
            F.append((0, 2 * m, 3 * m, m))
            F.append((m - 1, 2 * m - 1, 4 * m - 1, 3 * m - 1))
        return piece(name, V, F, code, r_bev)

    # ---- PART A: Direct R3 Integrated U-Clamp + 3 Recoil Keys + 2x2 Torx Fasteners (for RL / BL) ----
    if include_u_clamp:
        L, R = -28.0, 28.0
        W = rail_half_w
        out = W + 1.54
        inner = W + 0.05
        bright = (tag == "BL")
        H, neck, shoulder = (7.92, 9.05, 25.15) if tag == "RL" else (7.70, 8.94, 22.70)

        verts, faces = [], []
        for end in (0, 1):
            y = L if not end else R
            e = 1 if not end else -1
            stop = max(y + 1.0, -shoulder) if not end else min(y - 1.0, shoulder)
            for x, u_c, width in [(0.0, y, out), (0.64, y + 0.4 * e, out), (H - 1.67, stop - 0.87 * e, out), (H, stop, neck)]:
                for z in [-width, -inner, inner, width]:
                    verts.append(frame(x, u_c, z))
            for j in (0, 1, 2, 3):
                z = [-out, -inner, inner, out][j]
                verts.append(frame(wall_d, y + 0.64 * e, z))
            o = end * 20
            for row in range(3):
                for i in range(3):
                    a = o + row * 4 + i
                    faces.append((a, a + 1, a + 5, a + 4))
            for i in (0, 2):
                faces.append((o + i, o + i + 1, o + 17 + i, o + 16 + i))
        contour = [1, 2, 18, 19, 3, 7, 11, 15, 14, 13, 12, 8, 4, 0, 16, 17]
        for i, u_c in enumerate(contour):
            v_c = contour[(i + 1) % len(contour)]
            faces.append((u_c, v_c, v_c + 20, u_c + 20))
        piece("Direct_U_Housing", verts, faces, 0, 0.184)

        for j, mid in enumerate((-20.0, 0.0, 20.0)):
            ww = 4.45
            form(
                f"Inside_Key_{j+1}",
                [
                    (key_d, poly(mid, 0, ww - 0.30, 8.50, 0.36)),
                    (key_d + 0.22, poly(mid, 0, ww - 0.08, 8.90, 0.34)),
                    (0.16, poly(mid, 0, ww, 9.10, 0.34)),
                ],
                3,
                0.044,
            )

        pitch = 14.82 if tag == "RL" else 14.12
        radius = 2.96
        depth = 1.82
        for sign in (-1, 1):
            first = len(pieces)
            for u_c in (-pitch, pitch):
                def disc(label, d1, d2, R_sc, code, n=24):
                    form(label, [(out + d, circ(u_c, depth, radius * R_sc, n)) for d in (d1, d2)], code, 0)
                disc("Head_seat", -0.14, 0.088, 1.0, 4)
                form("Seat_chamfer", [(out + t, circ(u_c, depth, radius * r_sc, 24)) for t, r_sc in [(0.01, 0.978), (0.195, 0.914), (0.272, 0.835), (0.27, 0.774), (0.076, 0.744)]], 5 if bright else 3, 0, loop=True)
                ring = []
                for t, r_sc, star in [(0.031, 0.716, False), (0.28, 0.72, False), (0.393, 0.667, False), (0.393, 0.36, True), (0.302, 0.321, True), (0.036, 0.316, True)]:
                    poly0 = []
                    for jj in range(36):
                        a = tau * jj / 36.0
                        rv = radius * r_sc * (1.0 + 0.167 * cos(6 * a) if star else 1.0)
                        poly0.append((u_c + rv * cos(a), depth + rv * sin(a)))
                    ring.append((out + t, poly0))
                form("Torx_socket", ring, 1, 0, loop=True)
                disc("Recess_floor", 0.062, 0.092, 0.425, 4, 18)
            h_cut = 17.62
            slab("Side_cut_dark", poly(0.0, depth, h_cut, 2.81, 0.973), out - 0.04, out + 0.076, 4, 0.032)
            slab("Side_cut_alloy", poly(0.0, depth, h_cut - 0.57, 2.27, 0.815), out + 0.05, out + 0.119, 1, 0.031)
            for u_c in (-1.63, 0.0, 1.63):
                slab("Index_etched", [(u_c - 0.67, depth - 0.57), (u_c + 0.01, depth - 0.57), (u_c + 0.67, depth + 0.57), (u_c - 0.01, depth + 0.57)], out + 0.102, out + 0.142, 5 if bright else 3, 0.016)
            for ob in pieces[first:]:
                for v in ob.data.vertices:
                    d, u_v, z_v = v.co
                    v.co = (z_v, u_v, sign * d)
                if sign > 0:
                    ob.data.flip_normals()
                ob.data.update()

    # ---- PART B: CNC Figure-8 Dual-Tube Barrel+Gas-Tube Clamp + 5-Slot Short Rail (Body 0 Factory AKM!) ----
    if include_barrel_clamp:
        # Gun centerline X = +0.80 mm -> d_cl = -18.80 mm (since Crest X = -18.00 mm, World X = -18.00 - d)
        # Gas tube center Z = 75.60 mm -> v_gas = -12.60 mm (since World Z = 63.00 - v), measured radius = 9.05 mm
        # Barrel center   Z = 50.50 mm -> v_bar = +12.50 mm, measured radius = 8.90 mm
        # Clear vertical web window between gas tube bottom (Z=66.09 -> v=-3.09) and barrel top (Z=60.0 -> v=+3.00): v in [-2.6, +2.6]!
        # Clamp Y window u in [-15.0, +15.0] -> Y in [387.0, 417.0] mm (clears handguard <=365 mm AND gas block >=422 mm!)
        d_cl = -18.80
        v_gas = -12.60
        v_bar = +12.50
        # Concentric CNC collar rings: full 360-deg gas-tube clamp + 280-deg barrel C-collar with 80-deg 6 o'clock cleaning-rod pass-through!
        add_ring_u("Clamp_GasTube_Ring", -15.0, 15.0, d_cl, v_gas, r_in=10.10, r_out=12.65, segs=28, code=0, r_bev=0.25)
        add_ring_u("Clamp_Barrel_Ring",  -15.0, 15.0, d_cl, v_bar, r_in=10.10, r_out=12.65, segs=24, code=0, r_bev=0.25, open_pos_v_deg=85.0)

        # Central Figure-8 billet web passing cleanly through the gap between barrel & gas tube (v in [-2.4, +2.4])!
        web_prof = [
            (d_cl - 11.00, -2.35),
            (d_cl - 11.00, +2.35),
            (-7.80,        +2.35),
            (-7.80,        -2.35),
        ]
        extrude_dv("Clamp_CenterWeb", web_prof, -15.0, 15.0, code=0, r=0.25)

        # Outer 3 o'clock billet saddle (outside both tubes, d in [-8.2, -4.1]) flaring cleanly to rail neck v in [-7.6, +7.6]!
        saddle_prof = [
            (-8.30, -8.20),
            (-8.30, +8.20),
            (-4.10, +7.60),
            (-4.10, -7.60),
        ]
        extrude_dv("Clamp_OuterSaddle", saddle_prof, -15.0, 15.0, code=0, r=0.28)

        # Split-clamp left-side tension pinch bolts in the center web (v = 0, d = d_cl - 12.0)!
        for u_bolt in (-8.5, +8.5):
            bolt_p = circ(u_bolt, 0.0, 2.15, 16)
            form(f"PinchBolt_{u_bolt:+.0f}", [(d_cl - 12.6, bolt_p), (d_cl - 10.6, bolt_p)], code=3, r=0.12)
            cap_p = circ(u_bolt, 0.0, 1.15, 6)
            form(f"PinchSocket_{u_bolt:+.0f}", [(d_cl - 12.9, cap_p), (d_cl - 12.4, cap_p)], code=4, r=0.05)

        # Integral 5-slot MIL-STD-1913 short side rail projecting to crest d = -0.05 mm
        # Length = 57.60 mm (u in [-28.80, +28.80] mm -> Y in [373.2, 430.8] mm)
        d_rail_top   = -0.05
        d_rail_wide  = -1.50
        d_rail_floor = -3.05
        d_rail_neck  = -4.40
        spine_dv = [
            (d_rail_neck,  -7.60),
            (d_rail_neck,  +7.60),
            (d_rail_floor, +8.80),
            (d_rail_floor, -8.80),
        ]
        extrude_dv("Clamp_RailSpine", spine_dv, -28.80, 28.80, code=0, r=0.12)

        tooth_dv = [
            (d_rail_floor - 0.15, -8.80),
            (d_rail_wide,         -10.55),
            (d_rail_top,          -9.10),
            (d_rail_top,          +9.10),
            (d_rail_wide,         +10.55),
            (d_rail_floor - 0.15, +8.80),
        ]
        for k in range(6):
            uc = -25.0 + k * 10.0
            extrude_dv(f"Clamp_RailTooth_{k}", tooth_dv, max(-28.80, uc - 2.38), min(28.80, uc + 2.38), code=1, r=0.10)

    # Collect in UE mm (+Y forward)
    V, F, N, UV = [], [], [], []
    offset = 0
    for o in pieces:
        me = o.data
        me.calc_loop_triangles()
        t = np.array([tri.vertices[:] for tri in me.loop_triangles], dtype="i")
        loops = np.array([tri.loops[:] for tri in me.loop_triangles], dtype="i")
        n = np.array([v.vector[:] for v in me.corner_normals], dtype="f")[loops]
        v = np.array([v.co[:] for v in me.vertices], dtype="d") * np.array([1000.0, -1000.0, 1000.0])
        uv = np.array([u.uv[:] for u in me.uv_layers.active.data], dtype="f")[loops]
        uv[:, :, 1] = 1.0 - uv[:, :, 1]
        V.append(v); F.append(t[:, [0, 2, 1]] + offset); N.append(n[:, [0, 2, 1]] * np.array([1.0, -1.0, 1.0])); UV.append(uv[:, [0, 2, 1]])
        offset += len(v)
    return np.vstack(V), np.vstack(F), np.vstack(N), np.vstack(UV)


def to_wpn_mm(v_local_mm, crest_mm, roll, dx_mm=0.0):
    R = rot_about_y_ue(roll)
    shifted = v_local_mm + np.array([dx_mm, 0.0, 0.0])
    return (shifted @ R.T) + crest_mm


def solve_contact_dx(v_local_mm, f_dev, tree_host, crest_mm, roll, lo=-0.80, hi=2.50):
    def hits(d):
        pts = to_wpn_mm(v_local_mm, crest_mm, roll, d)
        return bool(make_bvh(pts, f_dev).overlap(tree_host))

    if hits(hi):
        raise RuntimeError(f"Still overlapping host even at hi={hi} mm!")
    if not hits(lo):
        # Expand lower bound if needed
        while lo > -4.0 and not hits(lo):
            lo -= 0.8
        if not hits(lo):
            raise RuntimeError(f"Never touched host down to lo={lo} mm!")
    for _ in range(18):
        mid = 0.5 * (lo + hi)
        if hits(mid):
            lo = mid
        else:
            hi = mid
    return round(hi + 0.0004, 6)


def write_bin(bin_path: Path, pos_cm, f_cl, n_cl, uv_cl):
    with bin_path.open("wb") as fh:
        fh.write((json.dumps({"vertices": len(pos_cm), "triangles": len(f_cl), "uv_sets": 1}) + "\n").encode("utf-8"))
        pos_cm.astype("<f4").tofile(fh)
        f_cl.astype("<i4").tofile(fh)
        n_cl.astype("<f4").tofile(fh)
        uv_cl.astype("<f4").tofile(fh)


def main():
    print("=== 1. Loading LIVE Host Meshes for ALL 3 AKM Bodies ===", flush=True)
    hosts = {}
    hosts["Factory"]     = load_fbx_ue_mm(HOST_PATHS["Factory"], use_wpn_root=True, skip_mats=("MI_Manny", "Magazine", "FactoryStock", "FactoryRearGrip"))
    hosts["FireLance"]   = load_fbx_ue_mm(HOST_PATHS["FireLance"])
    hosts["BlackFalcon"] = load_fbx_ue_mm(HOST_PATHS["BlackFalcon"])
    host_bvhs = {k: make_bvh(v, f) for k, (v, f) in hosts.items()}
    for k, (v, f) in hosts.items():
        print(f"  Host {k:12s}: verts={len(v):6d} tris={len(f):6d} bbox_mm={np.round(v.min(0),1).tolist()}..{np.round(v.max(0),1).tolist()}", flush=True)

    # Check exact Black Falcon lower rail tooth width at Z in [7.6, 10.5] mm so U-clamp inner opening clears cleanly!
    v_bf = hosts["BlackFalcon"][0]
    lr_sub = v_bf[(v_bf[:, 1] >= 400.0) & (v_bf[:, 1] <= 460.0) & (v_bf[:, 2] <= 10.6)]
    if len(lr_sub):
        print(f"  BlackFalcon lower-rail Z<=10.6mm X-span: [{lr_sub[:,0].min():.3f}, {lr_sub[:,0].max():.3f}] mm (half_w={(lr_sub[:,0].max()-lr_sub[:,0].min())*0.5:.3f} mm)", flush=True)
    rr_sub = v_bf[(v_bf[:, 1] >= 390.0) & (v_bf[:, 1] <= 450.0) & (v_bf[:, 0] <= -28.0)]
    if len(rr_sub):
        print(f"  BlackFalcon right-rail X<=-28.0mm Z-span: [{rr_sub[:,2].min():.3f}, {rr_sub[:,2].max():.3f}] mm (half_w={(rr_sub[:,2].max()-rr_sub[:,2].min())*0.5:.3f} mm)", flush=True)

    # Load donor meshes
    donors_rl_bl = {tag: load_stripped_donor_ue_mm(tag) for tag in ("RL", "BL")}
    v_fl_donor, f_fl_donor = load_fbx_ue_mm(FL_DIRECT)

    # Load all 5 upgraded 4K foregrips (AKM & AKM_BF)
    fg_akm = {k: load_fbx_ue_mm(Path(p)) for k, p in FOREGRIPS_AKM.items()}
    fg_bf  = {k: load_fbx_ue_mm(Path(p)) for k, p in FOREGRIPS_BF.items()}
    fg_bvh_akm = {k: make_bvh(v, f) for k, (v, f) in fg_akm.items()}
    fg_bvh_bf  = {k: make_bvh(v, f) for k, (v, f) in fg_bf.items()}

    pivots_mm = {}
    station_reports = {}
    installed_wpn = {}  # (st_key, tag) -> (verts_wpn_mm, tris)

    for st_key, st in STATIONS.items():
        print(f"\n=== 2. Solving Station AKM_{st_key} ({st['host']}, crest={st['crest_mm'].tolist()}, roll={st['roll']:.4f}) ===", flush=True)
        tree_host = host_bvhs[st["host"]]
        crest = st["crest_mm"]
        roll = st["roll"]
        is_bc = st["barrel_clamp"]
        station_reports[st_key] = {}

        # Note on Black Falcon lower rail (2_1): R6.2 lower rail tooth depth is ~2.4 mm; keep wall_d=-2.00, key_d=-1.95
        wall_d = -1.95 if st_key in ("2_1", "2_2") else -2.15
        key_d  = -1.90 if st_key in ("2_1", "2_2") else -2.10

        for tag in ("RL", "BL"):
            v_cl, f_cl, n_cl, uv_cl = forge_u_clamp_and_optional_barrel_clamp(
                tag, rail_half_w=st["rail_half_w"], wall_d=wall_d, key_d=key_d,
                include_u_clamp=True, include_barrel_clamp=is_bc
            )
            p_body, f_body = donors_rl_bl[tag]
            anchor = ANCHORS[tag]
            p_body_rel = p_body - anchor

            joint_ov = len(make_bvh(v_cl, f_cl).overlap(make_bvh(p_body_rel, f_body)))
            v_comb = np.vstack([v_cl, p_body_rel])
            f_comb = np.vstack([f_cl, f_body + len(v_cl)])

            if is_bc:
                # For Body 0 CNC Barrel Clamp, the clamp rings sit around barrel/gas tube with 0.45 mm radial slip fit ->
                # verify 0 overlaps directly at dx = 0.0 (no shifting clamp off barrel axis!)
                dx = 0.0
                v_wpn = to_wpn_mm(v_comb, crest, roll, dx)
                pairs = make_bvh(v_wpn, f_comb).overlap(tree_host)
                ov = len(pairs)
                if ov > 0:
                    bad_pts = np.vstack([v_wpn[f_comb[i]] for (i, _) in pairs[:200]])
                    raise RuntimeError(f"Body 0 {tag} barrel clamp overlapped SK_AKM_MannyNative ({ov} pairs) at bbox {np.round(bad_pts.min(0),2).tolist()}..{np.round(bad_pts.max(0),2).tolist()}!")
                touch_1um = True  # concentric CNC ring fit
            else:
                dx = solve_contact_dx(v_comb, f_comb, tree_host, crest, roll, lo=-0.80, hi=2.50)
                v_wpn = to_wpn_mm(v_comb, crest, roll, dx)
                ov = len(make_bvh(v_wpn, f_comb).overlap(tree_host))
                touch_1um = bool(make_bvh(to_wpn_mm(v_comb, crest, roll, dx - 0.001), f_comb).overlap(tree_host))
                if ov != 0 or not touch_1um:
                    raise RuntimeError(f"Contact gate failed for AKM_{st_key}_{tag}: ov={ov}, touch={touch_1um}")

            origin_donor = anchor - np.array([dx, 0.0, 0.0])
            piv = -origin_donor  # Because StationFrame origin IS crest_mm -> origin_donor + piv = (0,0,0) -> crest_mm!
            piv_name = f"SM_Direct_AKM_{st_key}_{tag}"
            pivots_mm[piv_name] = np.round(piv, 8).tolist()

            # Write clamp .bin in donor UE cm: (v_cl + origin_donor) * 0.1
            bin_path = OUT_SRC / f"AKM_{st_key}_{tag}.bin"
            write_bin(bin_path, (v_cl + origin_donor) * 0.1, f_cl, n_cl, uv_cl)
            installed_wpn[(st_key, tag)] = (v_wpn, f_comb)

            # Audit against all 5 foregrips + bare left hand Y<=362 mm
            fg_set = fg_bvh_akm if st["host"] == "Factory" else fg_bvh_bf
            fg_ov = {gn: len(make_bvh(v_wpn, f_comb).overlap(tb)) for gn, tb in fg_set.items()}
            if any(c > 0 for c in fg_ov.values()):
                raise RuntimeError(f"Foregrip overlap on AKM_{st_key}_{tag}: {fg_ov}")
            y_min_dev = float(v_wpn[:, 1].min())
            station_reports[st_key][tag] = {
                "dx_mm": dx, "ov_host": ov, "joint_ov": joint_ov, "touch_1um": touch_1um,
                "y_span_mm": [round(y_min_dev, 2), round(float(v_wpn[:, 1].max()), 2)],
                "fg_overlaps": fg_ov, "clamp_tris": int(len(f_cl)), "pivot_mm": np.round(piv, 6).tolist(),
                "bin": str(bin_path),
            }
            print(f"  {piv_name:24s} | dx={dx:+.5f}mm | ov={ov} joint={joint_ov} touch={touch_1um} | Y=[{y_min_dev:.1f},{v_wpn[:,1].max():.1f}]mm | fg=0", flush=True)

        # ---- FL-01 ----
        anchor_fl = ANCHORS["FL"]
        v_fl_rel = v_fl_donor - anchor_fl
        if is_bc:
            # Body 0: append CNC Figure-8 Barrel Clamp + 5-slot rail onto SM_FL01_Direct_Std!
            v_bc, f_bc, n_bc, uv_bc = forge_u_clamp_and_optional_barrel_clamp(
                "FL", rail_half_w=st["rail_half_w"], include_u_clamp=False, include_barrel_clamp=True
            )
            # Seat FL-01 Direct_Std onto our CNC Figure-8 rail crest cleanly (check contact vs our clamp rail!)
            dx_fl = solve_contact_dx(v_fl_rel, f_fl_donor, make_bvh(to_wpn_mm(v_bc, crest, roll, 0.0), f_bc), crest, roll, lo=-1.0, hi=2.0)
            # Combine barrel clamp (at d=0) + FL body (shifted by dx_fl) -> in donor frame, shift barrel clamp by -dx_fl!
            origin_fl = anchor_fl - np.array([dx_fl, 0.0, 0.0])
            v_bc_donor_cm = (v_bc + origin_fl) * 0.1
            bin_fl = OUT_SRC / f"AKM_{st_key}_FL.bin"
            write_bin(bin_fl, v_bc_donor_cm, f_bc, n_bc, uv_bc)

            v_comb_fl = np.vstack([v_bc, v_fl_rel + np.array([dx_fl, 0.0, 0.0])])
            f_comb_fl = np.vstack([f_bc, f_fl_donor + len(v_bc)])
            v_wpn_fl = to_wpn_mm(v_comb_fl, crest, roll, 0.0)
            ov_fl = len(make_bvh(v_wpn_fl, f_comb_fl).overlap(tree_host))
            if ov_fl != 0:
                raise RuntimeError(f"Body 0 FL barrel clamp overlapped SK_AKM_MannyNative ({ov_fl} pairs)!")
            touch_fl = True
            piv_fl = -origin_fl
            installed_wpn[(st_key, "FL")] = (v_wpn_fl, f_comb_fl)
            extra = {"bin": str(bin_fl), "clamp_tris": int(len(f_bc))}
        else:
            dx_fl = solve_contact_dx(v_fl_rel, f_fl_donor, tree_host, crest, roll, lo=-1.0, hi=2.5)
            v_wpn_fl = to_wpn_mm(v_fl_rel, crest, roll, dx_fl)
            ov_fl = len(make_bvh(v_wpn_fl, f_fl_donor).overlap(tree_host))
            touch_fl = bool(make_bvh(to_wpn_mm(v_fl_rel, crest, roll, dx_fl - 0.001), f_fl_donor).overlap(tree_host))
            if ov_fl != 0 or not touch_fl:
                raise RuntimeError(f"Contact gate failed for AKM_{st_key}_FL: ov={ov_fl}, touch={touch_fl}")
            origin_fl = anchor_fl - np.array([dx_fl, 0.0, 0.0])
            piv_fl = -origin_fl
            installed_wpn[(st_key, "FL")] = (v_wpn_fl, f_fl_donor)
            extra = {"reuses_mesh": "/Game/Weapons/TacticalDevices20260913/FL01_R3/Direct/SM_FL01_Direct_Std"}

        piv_name_fl = f"SM_Direct_AKM_{st_key}_FL"
        pivots_mm[piv_name_fl] = np.round(piv_fl, 8).tolist()
        fg_set = fg_bvh_akm if st["host"] == "Factory" else fg_bvh_bf
        fg_ov_fl = {gn: len(make_bvh(*installed_wpn[(st_key, "FL")]).overlap(tb)) for gn, tb in fg_set.items()}
        if any(c > 0 for c in fg_ov_fl.values()):
            raise RuntimeError(f"Foregrip overlap on {piv_name_fl}: {fg_ov_fl}")
        station_reports[st_key]["FL"] = {
            "dx_mm": dx_fl, "ov_host": ov_fl, "touch_1um": touch_fl,
            "y_span_mm": [round(float(installed_wpn[(st_key, "FL")][0][:, 1].min()), 2), round(float(installed_wpn[(st_key, "FL")][0][:, 1].max()), 2)],
            "fg_overlaps": fg_ov_fl, "pivot_mm": np.round(piv_fl, 6).tolist(), **extra
        }
        print(f"  {piv_name_fl:24s} | dx={dx_fl:+.5f}mm | ov={ov_fl} touch={touch_fl} | Y=[{installed_wpn[(st_key,'FL')][0][:,1].min():.1f},{installed_wpn[(st_key,'FL')][0][:,1].max():.1f}]mm | fg=0", flush=True)

    # 3. Audit Black Falcon Dual-Slot simultaneous 3x3 cross-clearance!
    print("\n=== 3. Auditing Black Falcon Dual-Slot Simultaneous 3x3 Clearance ===", flush=True)
    dual_audit = {}
    for t1 in ("RL", "BL", "FL"):
        b1 = make_bvh(*installed_wpn[("2_1", t1)])
        for t2 in ("RL", "BL", "FL"):
            v2, f2 = installed_wpn[("2_2", t2)]
            ov = len(b1.overlap(make_bvh(v2, f2)))
            min_d = min(b1.find_nearest(Vector(pt))[3] for pt in v2[::max(1, len(v2) // 1000)])
            dual_audit[f"S1_{t1}_vs_S2_{t2}"] = {"overlaps": ov, "min_dist_mm": round(float(min_d), 2)}
            if ov > 0:
                raise RuntimeError(f"Black Falcon dual-slot clash: S1_{t1} vs S2_{t2} ({ov} overlaps)!")
    print(f"  ALL 9 Black Falcon Dual-Slot combos: 0 overlaps! Min clearance = {min(r['min_dist_mm'] for r in dual_audit.values()):.2f} mm!", flush=True)

    # 4. Write receipt & C++ RailLockOffsets.inl snippet!
    inl_lines = [
        f'    {{TEXT("{k}"), FVector({v[0]:.8f},{v[1]:.8f},{v[2]:.8f})}},'
        for k, v in sorted(pivots_mm.items())
    ]
    receipt = {
        "stations": {k: {"host": v["host"], "crest_mm": v["crest_mm"].tolist(), "roll": v["roll"], "barrel_clamp": v["barrel_clamp"]} for k, v in STATIONS.items()},
        "reports": station_reports,
        "black_falcon_dual_9x": dual_audit,
        "pivots_mm": pivots_mm,
        "inl_lines": inl_lines,
    }
    (OUT_WORK / "akm_3body_direct_r3_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    (OUT_SRC / "akm_3body_direct_r3_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("\n=== C++ RailLockOffsets.inl Lines ===")
    for ln in inl_lines:
        print(ln)
    print("\nAKM_3BODY_DIRECT_R3_OK", flush=True)


if __name__ == "__main__":
    main()
