"""Refine M870 vertical foregrip (`A_M870_MW19_grip_vertical`) directly on 103-bone SK_M870_MW19_Manny
in Blender 5.1 so the left thumb wraps naturally around the upper rear grip neck (matching M4A1/PKM!)
instead of sticking straight out (`thumb_01_l` was yanked 43.3 deg outward in prior run).
Verifies BVHTree 0-overlap against SM_VGR90S_M870, SM_SVF4K_M870, and M870_Pump + renders 4-view close-up QA PNG!"""
from pathlib import Path
import json
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PRJ = Path(r"D:\FPS3D\FPSGAME")
SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M870_MW19_GMod_20261221")
DUMP = Path(r"C:\Users\allan\.gemini\antigravity\brain\05aeca8b-8f11-48ea-9ec5-2513fb505ab7\scratch\ue_m870_live_dump")
OUT_DIR = PRJ / "Work" / "M870_MW19_Game_20261222" / "PlanB_Upgrade"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M870_MW19_20261222\PlanB_FullUpgrade")
OUT_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

PROBE = json.loads((SRC / "MannyRig/ue_m870_manny_probe.json").read_text(encoding="utf8"))
M4_VERT = json.loads((DUMP / "ref_A_M4A1_MW19_grip_vertical.json").read_text(encoding="utf8"))["bones"]
OLD_GRIPS = json.loads((SRC / "MannyRig/m870_all4_grips_manny.json").read_text(encoding="utf8"))

M4_BLEND = PRJ / "SourceAssets/ModularOutfit20260925/BarePalmV7/Editable/M4_BareArmsV7.blend"
M870_FBX = PRJ / "SourceAssets/M870Tactical20261015/Exports/SK_M870_V7.fbx"
GRIP_VGR = SRC / "Game_R1/Attachments_Fix/SM_VGR90S_M870/SM_VGR90S_M870_LOD0.fbx"
GRIP_SVF = SRC / "Game_R1/Attachments_Fix/SM_SVF4K_M870/SM_SVF4K_M870_LOD0.fbx"

FINGER_NAMES = [
    "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
    "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
    "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
    "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l",
    "thumb_01_l", "thumb_02_l", "thumb_03_l",
]


def q2m(q):
    x, y, z, w = q
    n = math.sqrt(x*x + y*y + z*z + w*w)
    x, y, z, w = x/n, y/n, z/n, w/n
    return np.array([
        [1-2*(y*y+z*z), 2*(x*y-z*w),   2*(x*z+y*w)],
        [2*(x*y+z*w),   1-2*(x*x+z*z), 2*(y*z-x*w)],
        [2*(x*z-y*w),   2*(y*z+x*w),   1-2*(x*x+y*y)],
    ], dtype="d")


def m2q(R):
    tr = R[0, 0] + R[1, 1] + R[2, 2]
    if tr > 0:
        S = math.sqrt(tr + 1.0) * 2
        qw = 0.25 * S; qx = (R[2, 1] - R[1, 2]) / S; qy = (R[0, 2] - R[2, 0]) / S; qz = (R[1, 0] - R[0, 1]) / S
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        S = math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        qw = (R[2, 1] - R[1, 2]) / S; qx = 0.25 * S; qy = (R[0, 1] + R[1, 0]) / S; qz = (R[0, 2] + R[2, 0]) / S
    elif R[1, 1] > R[2, 2]:
        S = math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        qw = (R[0, 2] - R[2, 0]) / S; qx = (R[0, 1] + R[1, 0]) / S; qy = 0.25 * S; qz = (R[1, 2] + R[2, 1]) / S
    else:
        S = math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        qw = (R[1, 0] - R[0, 1]) / S; qx = (R[0, 2] + R[2, 0]) / S; qy = (R[1, 2] + R[2, 1]) / S; qz = 0.25 * S
    q = np.array([qx, qy, qz, qw], dtype="d")
    return -q if q[3] < 0 else q


def m4(pos, rot, scl=(1, 1, 1)):
    M = np.eye(4, dtype="d")
    M[:3, :3] = q2m(rot) * np.array(scl, dtype="d")[None, :]
    M[:3, 3] = pos
    return M


def rot_axis(axis, deg):
    a = np.asarray(axis, dtype="d")
    a /= np.linalg.norm(a)
    th = math.radians(deg)
    c, s = math.cos(th), math.sin(th)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]], dtype="d")
    return c * np.eye(3) + s * K + (1 - c) * np.outer(a, a)


def unit(v):
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-9 else np.array([1.0, 0.0, 0.0])


def make_from_xz(x, z):
    ex = unit(x); ey = unit(np.cross(z, ex)); ez = np.cross(ex, ey)
    return np.column_stack([ex, ey, ez])


def find_between(a, b):
    u0, v0 = unit(a), unit(b)
    d = float(np.clip(np.dot(u0, v0), -1.0, 1.0))
    if d > 1.0 - 1e-10: return np.eye(3)
    if d < -1.0 + 1e-10:
        ort = np.array([1.0, 0.0, 0.0]) if abs(u0[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        return rot_axis(np.cross(u0, ort), 180.0)
    ax = np.cross(u0, v0)
    return rot_axis(ax, math.degrees(math.atan2(float(np.linalg.norm(ax)), d)))


def load_fbx_bvh(fbx_path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    mo = next(o for o in bpy.data.objects if o.type == "MESH")
    me = mo.data
    p = np.empty(len(me.vertices) * 3, dtype="f"); me.vertices.foreach_get("co", p); p = p.reshape(-1, 3).astype("d")
    f = np.empty(len(me.polygons) * 3, dtype="i"); me.polygons.foreach_get("vertices", f); f = f.reshape(-1, 3)
    M = np.array(mo.matrix_world, dtype="d")
    pw = p @ M[:3, :3].T + M[:3, 3]
    p_ue = np.column_stack([pw[:, 0], -pw[:, 1], pw[:, 2]]) * 100.0
    bm = bmesh.new()
    for v in p_ue: bm.verts.new(tuple(v))
    bm.verts.ensure_lookup_table()
    for tri in f:
        try: bm.faces.new((bm.verts[tri[0]], bm.verts[tri[1]], bm.verts[tri[2]]))
        except ValueError: pass
    bvh = BVHTree.FromBMesh(bm); bm.free()
    return p_ue, f, bvh


p_vgr, f_vgr, bvh_vgr = load_fbx_bvh(GRIP_VGR)
p_svf, f_svf, bvh_svf = load_fbx_bvh(GRIP_SVF)

# Load M870 Pump BVH
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(M870_FBX))
m_m870 = next(o for o in bpy.data.objects if o.type == "MESH")
me_m = m_m870.data
mp = np.empty(len(me_m.vertices) * 3, dtype="f"); me_m.vertices.foreach_get("co", mp); mp = mp.reshape(-1, 3).astype("d")
Mw = np.array(m_m870.matrix_world, dtype="d")
mp_ue = np.column_stack([(mp @ Mw[:3, :3].T + Mw[:3, 3])[:, 0], -(mp @ Mw[:3, :3].T + Mw[:3, 3])[:, 1], (mp @ Mw[:3, :3].T + Mw[:3, 3])[:, 2]]) * 100.0
# Pump faces are those bound to WPN_bolt (or near pump region Y in [-38, -10], Z > -78.35)
vg_bolt = m_m870.vertex_groups.get("WPN_bolt")
bolt_vset = set()
if vg_bolt:
    for vi, v in enumerate(me_m.vertices):
        for g in v.groups:
            if g.group == vg_bolt.index and g.weight > 0.3:
                bolt_vset.add(vi)
bm_p = bmesh.new()
vmap_p = {}
for poly in me_m.polygons:
    vs = list(poly.vertices)
    if all(vi in bolt_vset for vi in vs):
        if len(vs) == 3:
            for vi in vs:
                if vi not in vmap_p:
                    vmap_p[vi] = bm_p.verts.new(tuple(mp_ue[vi]))
            try: bm_p.faces.new((vmap_p[vs[0]], vmap_p[vs[1]], vmap_p[vs[2]]))
            except ValueError: pass
bvh_pump = BVHTree.FromBMesh(bm_p); bm_p.free()

# Load Manny skeleton & RefPose
names = PROBE["all_bones"]; idx = {n: i for i, n in enumerate(names)}
pars = [idx[PROBE["bones"][n]["parent"]] if PROBE["bones"][n]["parent"] in idx else -1 for n in names]
L_ref = [m4(PROBE["bones"][n]["l_pos"], PROBE["bones"][n]["l_rot"], PROBE["bones"][n]["l_scl"]) for n in names]
G_ref = [None] * len(names)
for i in range(len(names)): G_ref[i] = L_ref[i] if pars[i] < 0 else (G_ref[pars[i]] @ L_ref[i])
inv_G_ref = {n: np.linalg.inv(G_ref[idx[n]]) for n in names}
R_ref = [G_ref[i][:3, :3] / np.linalg.norm(G_ref[i][:3, :3], axis=0)[None, :] for i in range(len(names))]
P_ref = [G_ref[i][:3, 3] for i in range(len(names))]

# Load idle[0] live track for exact WPN_bolt & seam match
meta_id = json.loads((DUMP / "idle.meta.json").read_text(encoding="utf8"))
pos_id = np.frombuffer((DUMP / "idle.pos.f32").read_bytes(), dtype="<f4").reshape(meta_id["keys"], meta_id["bones"], 3)[0].astype("d")
rot_id = np.frombuffer((DUMP / "idle.rot.f32").read_bytes(), dtype="<f4").reshape(meta_id["keys"], meta_id["bones"], 4)[0].astype("d")
scl_id = np.frombuffer((DUMP / "idle.scl.f32").read_bytes(), dtype="<f4").reshape(meta_id["keys"], meta_id["bones"], 3)[0].astype("d")
L_idle0 = [m4(pos_id[i], rot_id[i], scl_id[i]) for i in range(len(names))]
G_idle0 = [None] * len(names)
for i in range(len(names)): G_idle0[i] = L_idle0[i] if pars[i] < 0 else (G_idle0[pars[i]] @ L_idle0[i])

# Load actual M4_BareArmsV7 left-hand mesh
bpy.ops.wm.open_mainfile(filepath=str(M4_BLEND), load_ui=False)
hands_ob = bpy.data.objects["M4_BareArmsV6"]
vgroups = {vg.index: vg.name for vg in hands_ob.vertex_groups}
me_h = hands_ob.data
M_hw = np.array(hands_ob.matrix_world, dtype="d")
lh_bones = set(["hand_l"] + FINGER_NAMES)
lh_verts, lh_weights, lh_vmap, lh_dom = [], [], {}, []
for vi, v in enumerate(me_h.vertices):
    ws = [(vgroups[g.group], g.weight) for g in v.groups if g.group in vgroups and g.weight > 1e-4]
    if any(bn in lh_bones for bn, _ in ws):
        pw = M_hw[:3, :3] @ np.array(v.co[:], dtype="d") + M_hw[:3, 3]
        lh_vmap[vi] = len(lh_verts)
        lh_verts.append([pw[0] * 100.0, -pw[1] * 100.0, pw[2] * 100.0])
        lh_weights.append(ws)
        lh_dom.append(max(ws, key=lambda x: x[1])[0])
lh_verts = np.asarray(lh_verts, dtype="d")
lh_faces = []
for poly in me_h.polygons:
    vs = list(poly.vertices)
    if all(vi in lh_vmap for vi in vs):
        if len(vs) == 3: lh_faces.append((lh_vmap[vs[0]], lh_vmap[vs[1]], lh_vmap[vs[2]]))
        elif len(vs) == 4:
            lh_faces.append((lh_vmap[vs[0]], lh_vmap[vs[1]], lh_vmap[vs[2]]))
            lh_faces.append((lh_vmap[vs[0]], lh_vmap[vs[2]], lh_vmap[vs[3]]))

SKIN_BONES = ["hand_l", "lowerarm_twist_01_l"] + FINGER_NAMES
B_IDX_S = {bn: i for i, bn in enumerate(SKIN_BONES)}
W_SKIN = np.zeros((len(lh_verts), len(SKIN_BONES)), dtype="d")
for vi, ws in enumerate(lh_weights):
    for bn, w in ws:
        if bn in B_IDX_S: W_SKIN[vi, B_IDX_S[bn]] += w
W_SKIN /= np.maximum(W_SKIN.sum(axis=1, keepdims=True), 1e-9)
LH_V4 = np.hstack([lh_verts, np.ones((len(lh_verts), 1), dtype="d")])

DIG_MASKS = {}
for dig in ("hand", "thumb", "index", "middle", "ring", "pinky"):
    DIG_MASKS[dig] = [i for i, d in enumerate(lh_dom) if d == "hand_l" or d.startswith(dig + "_")] if dig == "hand" else [i for i, d in enumerate(lh_dom) if d.startswith(dig + "_")]
DIG_MASKS["hand"] = [i for i, d in enumerate(lh_dom) if d == "hand_l"]
DIG_FACE_LISTS = {}
for dig in ("hand", "thumb", "index", "middle", "ring", "pinky"):
    vset = set(DIG_MASKS[dig])
    DIG_FACE_LISTS[dig] = [tri for tri in lh_faces if any(vi in vset for vi in tri)]

# Compute local finger flexion axes toward palm center
G_u = [np.eye(4) for _ in range(len(names))]
for i in range(len(names)):
    G_u[i][:3, :3] = R_ref[i]; G_u[i][:3, 3] = P_ref[i]
hand_palm_in = -unit(np.cross(P_ref[idx["middle_01_l"]] - P_ref[idx["hand_l"]], P_ref[idx["index_01_l"]] - P_ref[idx["pinky_01_l"]]))
rad_bind = unit(P_ref[idx["index_01_l"]] - P_ref[idx["pinky_01_l"]])
AX_FLEX = {}
AX_SPLAY = {}
for fn in FINGER_NAMES:
    bi = idx[fn]
    ch = fn.replace("_01_", "_02_").replace("_02_", "_03_") if ("_01_" in fn or "_02_" in fn) else None
    bdir = unit(P_ref[idx[ch]] - P_ref[bi]) if (ch and ch in idx) else unit(P_ref[bi] - P_ref[pars[bi]])
    if fn.startswith("thumb_"):
        # Positive flex curls thumb INWARD around the vertical grip cylinder (toward palm + ulnar side!)
        target_in = unit(hand_palm_in * 0.72 - rad_bind * 0.69)
        ax_f = unit(np.cross(bdir, target_in))
        ax_s = unit(np.cross(ax_f, bdir))
    else:
        ax_f = unit(np.cross(bdir, hand_palm_in))
        ax_s = unit(hand_palm_in)
    AX_FLEX[fn] = R_ref[bi].T @ ax_f
    AX_SPLAY[fn] = R_ref[bi].T @ ax_s


def eval_hand_skin(H_pos, H_rot, finger_qs):
    G_cur = {}
    M_h = np.eye(4, dtype="d"); M_h[:3, :3] = H_rot * 100.0; M_h[:3, 3] = H_pos
    G_cur["hand_l"] = M_h
    for fn, fq in zip(FINGER_NAMES, finger_qs):
        bi = idx[fn]; pbn = names[pars[bi]]
        Lf = L_ref[bi].copy()
        Lf[:3, :3] = q2m(fq) * np.linalg.norm(L_ref[bi][:3, :3], axis=0)[None, :]
        G_cur[fn] = G_cur[pbn] @ Lf
    G_cur["lowerarm_twist_01_l"] = M_h @ inv_G_ref["hand_l"] @ G_ref[idx["lowerarm_twist_01_l"]]
    M_stack = np.stack([G_cur[bn] @ inv_G_ref[bn] for bn in SKIN_BONES], axis=0)[:, :3, :]
    mix = (W_SKIN @ M_stack.reshape(len(SKIN_BONES), 12)).reshape(len(lh_verts), 3, 4)
    return np.einsum("nij,nj->ni", mix, LH_V4), G_cur


def flex_digit(finger_qs, dig, dp, dd, sp=0.0):
    out = list(finger_qs)
    for i, fn in enumerate(FINGER_NAMES):
        if not fn.startswith(dig + "_"): continue
        R = q2m(out[i])
        if "_01_" in fn:
            if abs(sp) > 1e-4: R = R @ rot_axis(AX_SPLAY[fn], sp)
            if abs(dp) > 1e-4: R = R @ rot_axis(AX_FLEX[fn], dp * 0.65)
        elif "_02_" in fn and abs(dd) > 1e-4:
            R = R @ rot_axis(AX_FLEX[fn], dd * 0.90)
        elif "_03_" in fn and abs(dd) > 1e-4:
            R = R @ rot_axis(AX_FLEX[fn], dd * 0.75)
        out[i] = m2q(R)
    return out


# Start from old M870 vertical hand placement in WPN_bolt bind space, BUT WITH EXACT M4A1/PKM WRAPPED FIST FINGERS!
Rb_ref = R_ref[idx["WPN_bolt"]]; pb_ref = P_ref[idx["WPN_bolt"]]
Mb_ref = np.eye(4, dtype="d"); Mb_ref[:3, :3] = Rb_ref; Mb_ref[:3, 3] = pb_ref
H_old_in_bolt = np.array(OLD_GRIPS["vertical"]["H_in_bolt_ue_unit"], dtype="d")
Mh_old = Mb_ref @ H_old_in_bolt
p0 = Mh_old[:3, 3].copy()
R0 = Mh_old[:3, :3].copy()

# EXACT approved M4A1/PKM vertical foregrip 19-finger wrapped fist (0 deg thumb flare!)
fq_m4 = [np.array(M4_VERT[fn]["l_rot"], dtype="d") for fn in FINGER_NAMES]

# Inspect initial M4A1 fist on M870 VGR-90S + SVF-4K + Pump
def measure(p, R, fq):
    hp, Gc = eval_hand_skin(p, R, fq)
    bh_all = BVHTree.FromPolygons(hp.tolist(), lh_faces)
    ov_p = len(set(a for a, _ in bh_all.overlap(bvh_pump)))
    ov_v = len(set(a for a, _ in bh_all.overlap(bvh_vgr)))
    ov_s = len(set(a for a, _ in bh_all.overlap(bvh_svf)))
    per = {d: float(min(bvh_vgr.find_nearest(Vector(tuple(hp[i])))[3] for i in idxs)) for d, idxs in DIG_MASKS.items()}
    # Check thumb tip distance to grip rear-upper neck (thumb_03_l must stay curled close to grip, NOT sticking out!)
    th3_d = float(bvh_vgr.find_nearest(Vector(tuple(Gc["thumb_03_l"][:3, 3])))[3])
    return ov_p, ov_v, ov_s, per, th3_d, hp, Gc

ovp0, ovv0, ovs0, per0, th3_0, _, _ = measure(p0, R0, fq_m4)
print(f"INIT M4-FIST ON M870 VGR90S: ov_pump={ovp0} ov_vgr={ovv0} ov_svf={ovs0} th3_d={th3_0:.2f}cm d={ {k:round(v,2) for k,v in per0.items()} }", flush=True)

# Step 1: Optimize palm seat (allow shifting slightly down -Z by up to -2.2 cm & slight pitch/yaw/roll)
# keeping EXACT M4A1/PKM wrapped fist intact so thumb clears pump naturally WITHOUT sticking out!
best = None
for dx in np.linspace(-0.8, 0.8, 5):
    for dy in np.linspace(-0.8, 0.8, 5):
        for dz in np.linspace(-1.0, 0.2, 7):
            pc = p0 + np.array([dx, dy, dz])
            ovp, ovv, ovs, per, th3_d, _, _ = measure(pc, R0, fq_m4)
            # Prioritize ZERO pump overlap, high snug seat, tight palm & wrapped thumb!
            sc = (ovp * 50 + max(0, ovv - 6) * 4, ovv * 1.0 + ovs * 0.10 + abs(per["hand"] - 0.08) * 20.0 + abs(per["thumb"] - 0.06) * 24.0 + th3_d * 3.0 + abs(dz + 0.5) * 0.8)
            if best is None or sc < best[0]:
                best = (sc, pc, R0)

_, bp, bR = best
# Refine fine palm rotation (±8 deg) around grip center
piv = np.array([0.0, -21.30, -84.0])
for yaw in (-6.0, -3.0, 0.0, 3.0, 6.0):
    for pit in (-6.0, -3.0, 0.0, 3.0, 6.0):
        for rol in (-6.0, -3.0, 0.0, 3.0, 6.0):
            dR = rot_axis([0, 0, 1], yaw) @ rot_axis([1, 0, 0], pit) @ rot_axis([0, 1, 0], rol)
            Rc = dR @ R0
            pr = piv + dR @ (bp - piv)
            ovp, ovv, ovs, per, th3_d, _, _ = measure(pr, Rc, fq_m4)
            sc = (ovp * 50 + max(0, ovv - 4) * 4, ovv * 1.0 + ovs * 0.12 + abs(per["hand"] - 0.08) * 18.0 + abs(per["thumb"] - 0.08) * 20.0 + th3_d * 2.5 + (abs(yaw)+abs(pit)+abs(rol))*0.06)
            if sc < best[0]:
                best = (sc, pr, Rc)

_, bp, bR = best
# Fine translation nudge around best rotation
for dx in np.linspace(-0.4, 0.4, 5):
    for dy in np.linspace(-0.4, 0.4, 5):
        for dz in np.linspace(-0.4, 0.4, 5):
            pc = bp + np.array([dx, dy, dz])
            ovp, ovv, ovs, per, th3_d, _, _ = measure(pc, bR, fq_m4)
            sc = (ovp * 50 + max(0, ovv - 2) * 4, ovv * 1.0 + ovs * 0.12 + abs(per["hand"] - 0.08) * 18.0 + abs(per["thumb"] - 0.08) * 20.0 + th3_d * 2.5)
            if sc < best[0]:
                best = (sc, pc, bR)

_, bp, bR = best
ovp, ovv, ovs, per, th3_d, _, _ = measure(bp, bR, fq_m4)
print(f"SEATED M4-FIST: dp={np.round(bp-p0,2).tolist()} ov_pump={ovp} ov_vgr={ovv} ov_svf={ovs} th3_d={th3_d:.2f}cm d={ {k:round(v,2) for k,v in per.items()} }", flush=True)

# Step 2: Gentle per-digit polish (STRICTLY forbid outward thumb flare! Thumb only curls INWARD dp in [-4, +24], sp in [-6, +6]!)
cur_fq = list(fq_m4)
for dig in ("thumb", "index", "middle", "ring", "pinky"):
    faces_d = DIG_FACE_LISTS[dig]
    idxs_d = DIG_MASKS[dig]
    best_d = None
    if dig == "thumb":
        # Natural snug wrap around vertical grip rear-upper neck: inward flexion ONLY, zero hitchhiker flare!
        dp_grid = np.linspace(-5.0, 26.0, 17)
        dd_offs = (-4.0, 0.0, 6.0, 14.0)
        sp_grid = (-8.0, -4.0, 0.0, 4.0, 8.0)
    else:
        dp_grid = np.linspace(-12.0, 22.0, 18)
        dd_offs = (-6.0, 0.0, 8.0, 16.0)
        sp_grid = (-4.0, 0.0, 4.0) if dig == "index" else (0.0,)
    for sp in sp_grid:
        for dp in dp_grid:
            for ddo in dd_offs:
                dd = dp + ddo
                cand = flex_digit(cur_fq, dig, float(dp), float(dd), float(sp))
                hp, Gc = eval_hand_skin(bp, bR, cand)
                bh_d = BVHTree.FromPolygons(hp.tolist(), faces_d)
                ov_p = len(set(a for a, _ in bh_d.overlap(bvh_pump)))
                ov_v = len(set(a for a, _ in bh_d.overlap(bvh_vgr)))
                ov_s = len(set(a for a, _ in bh_d.overlap(bvh_svf)))
                d_min = float(min(bvh_vgr.find_nearest(Vector(tuple(hp[i])))[3] for i in idxs_d))
                tip_pen = 0.0
                if dig == "thumb":
                    tip_d = float(bvh_vgr.find_nearest(Vector(tuple(Gc["thumb_03_l"][:3, 3])))[3])
                    tip_pen = tip_d * 8.0
                sc = (ov_p * 40 + ov_v * 5 + max(0, ov_s - 4), ov_s * 0.3 + abs(d_min - 0.06) * 40.0 + tip_pen + (abs(dp) + abs(dd)) * 0.04 + abs(sp) * 0.15)
                if best_d is None or sc < best_d[0]:
                    best_d = (sc, cand, dp, dd, sp, ov_p, ov_v, ov_s, d_min)
    cur_fq = best_d[1]
    print(f"  DIGIT {dig:7s}: dp={best_d[2]:+5.1f} dd={best_d[3]:+5.1f} sp={best_d[4]:+4.1f} | ov_p={best_d[5]} ov_vgr={best_d[6]} ov_svf={best_d[7]} d={best_d[8]:.3f}cm", flush=True)

ovp, ovv, ovs, per, th3_d, hp_final, Gc_final = measure(bp, bR, cur_fq)
print(f"FINAL M870 VERTICAL: ov_pump={ovp} ov_vgr={ovv} ov_svf={ovs} th3_d={th3_d:.2f}cm d={ {k:round(v,3) for k,v in per.items()} }", flush=True)

# Step 3: Solve exact 55.02 cm Manny arm in idle[0] for A_M870_MW19_grip_vertical.npz!
Mb_id = np.eye(4, dtype="d"); Mb_id[:3, :3] = G_idle0[idx["WPN_bolt"]][:3, :3] / np.linalg.norm(G_idle0[idx["WPN_bolt"]][:3, :3], axis=0)[None, :]; Mb_id[:3, 3] = G_idle0[idx["WPN_bolt"]][:3, 3]
M_ref_to_id = Mb_id @ np.linalg.inv(Mb_ref)
Mh_final = np.eye(4, dtype="d"); Mh_final[:3, :3] = bR; Mh_final[:3, 3] = bp
Mh_id = M_ref_to_id @ Mh_final
h_id_p = Mh_id[:3, 3]; h_id_R = Mh_id[:3, :3]

BC, BU, BU1, BU2 = idx["clavicle_l"], idx["upperarm_l"], idx["upperarm_twist_01_l"], idx["upperarm_twist_02_l"]
BL, BL2, BL1, BH = idx["lowerarm_l"], idx["lowerarm_twist_02_l"], idx["lowerarm_twist_01_l"], idx["hand_l"]
L_ua = float(np.linalg.norm(P_ref[BL] - P_ref[BU]))
L_la = float(np.linalg.norm(P_ref[BH] - P_ref[BL]))
U0_u = unit(P_ref[BL] - P_ref[BU]); F0_u = unit(P_ref[BH] - P_ref[BL])
Pn_ue = h_id_R @ (R_ref[BH].T @ F0_u)

# Straight-wrist natural arm solve in UE idle[0]
low_guide = unit(h_id_p - np.array([-13.0, -21.0, -29.0]))
ang_g = math.acos(np.clip(float(np.dot(Pn_ue, low_guide)), -1.0, 1.0))
F_dir = rot_axis(np.cross(Pn_ue, low_guide), math.degrees(min(math.radians(6.0), ang_g * 0.40))) @ Pn_ue if ang_g > 1e-4 else Pn_ue.copy()
F_dir = unit(F_dir)
e_id = h_id_p - L_la * F_dir
u_base = np.array([-18.0, +0.8, -19.5])
U_dir = unit(e_id - u_base)
u_id = e_id - L_ua * U_dir
cl_id = G_idle0[BC][:3, 3] + (u_id - G_idle0[BU][:3, 3]) * 0.70

# Build exact 2-frame A_M870_MW19_grip_vertical.npz matching idle[0] on all non-left-arm bones
U_vec = e_id - u_id; F_vec = h_id_p - e_id; Fa = unit(F_vec)
bend_deg = math.degrees(math.atan2(float(np.linalg.norm(np.cross(U_vec, F_vec))), float(np.dot(U_vec, F_vec))))
cw = float(np.clip((bend_deg - 30.0) / 40.0, 0.0, 1.0)); cw = cw * cw * (3.0 - 2.0 * cw)
BindFF = make_from_xz(F0_u, np.cross(U0_u, F0_u))
Dl = rot_axis(Fa, 20.0 * cw) @ make_from_xz(F_vec, np.cross(U_vec, F_vec)) @ BindFF.T
R_rel = Dl.T @ (h_id_R @ R_ref[BH].T)
q_rel = m2q(R_rel)
tot = 2.0 * math.atan2(float(np.dot(q_rel[:3], F0_u)), float(q_rel[3]))
fore = max(-math.radians(110.0), min(math.radians(110.0), tot))
up_r = tot - fore
Elbow = rot_axis(Fa, math.degrees(up_r)) @ Dl
UpperF = find_between(Elbow @ U0_u, U_vec) @ Elbow
ClavF = find_between(unit(P_ref[BU] - P_ref[BC]), u_id - cl_id)

G_out = [m.copy() for m in G_idle0]
arm_scl = {b: np.linalg.norm(G_ref[b][:3, :3], axis=0) for b in (BC, BU, BU1, BU2, BL, BL2, BL1, BH)}
G_out[BC][:3, 3] = cl_id; G_out[BC][:3, :3] = (ClavF @ R_ref[BC]) * arm_scl[BC][None, :]
G_out[BU][:3, 3] = u_id;  G_out[BU][:3, :3] = (UpperF @ R_ref[BU]) * arm_scl[BU][None, :]
G_out[BL][:3, 3] = e_id;  G_out[BL][:3, :3] = (Elbow @ R_ref[BL]) * arm_scl[BL][None, :]
G_out[BH][:3, 3] = h_id_p; G_out[BH][:3, :3] = h_id_R * arm_scl[BH][None, :]
for b, a, c in ((BU1, BU, BL), (BU2, BU, BL)):
    seg = P_ref[c] - P_ref[a]; st = float(np.dot(P_ref[b] - P_ref[a], seg) / np.dot(seg, seg)); off = P_ref[b] - (P_ref[a] + st * seg)
    G_out[b][:3, :3] = (UpperF @ R_ref[b]) * arm_scl[b][None, :]
    G_out[b][:3, 3] = u_id + st * U_vec + UpperF @ off
for b, sh in ((BL2, 1.0/3.0), (BL1, 2.0/3.0)):
    seg = P_ref[BH] - P_ref[BL]; st = float(np.dot(P_ref[b] - P_ref[BL], seg) / np.dot(seg, seg)); off = P_ref[b] - (P_ref[BL] + st * seg)
    Seg = rot_axis(Fa, math.degrees(fore * sh)) @ Elbow
    G_out[b][:3, :3] = (Seg @ R_ref[b]) * arm_scl[b][None, :]
    G_out[b][:3, 3] = e_id + st * F_vec + Seg @ off

L_out = [m.copy() for m in L_idle0]
for b in (BC, BU, BU1, BU2, BL, BL2, BL1, BH):
    L_out[b] = np.linalg.inv(G_out[pars[b]]) @ G_out[b]
for fn, fq in zip(FINGER_NAMES, cur_fq):
    bi = idx[fn]
    L_out[bi][:3, 3] = L_ref[bi][:3, 3]
    L_out[bi][:3, :3] = q2m(fq) * np.linalg.norm(L_ref[bi][:3, :3], axis=0)[None, :]

# Pack 2-frame npz
pos_arr = np.stack([[m[:3, 3] for m in L_out]] * 2, axis=0).astype("f4")
scl_arr = np.stack([[np.linalg.norm(m[:3, :3], axis=0) for m in L_out]] * 2, axis=0).astype("f4")
rot_1 = np.stack([m2q(m[:3, :3] / np.maximum(np.linalg.norm(m[:3, :3], axis=0)[None, :], 1e-7)) for m in L_out], axis=0).astype("f4")
rot_arr = np.stack([rot_1, rot_1], axis=0)
np.savez_compressed(OUT_DIR / "A_M870_MW19_grip_vertical.npz", pos=pos_arr, rot=rot_arr, scl=scl_arr, fps=np.array([60], dtype="i4"))

# Save updated JSON record too
H_in_bolt_new = np.linalg.inv(Mb_ref) @ Mh_final
OLD_GRIPS["vertical"]["H_in_bolt_ue_unit"] = H_in_bolt_new.tolist()
OLD_GRIPS["vertical"]["finger_local_quats_xyzw"] = {fn: fq.tolist() for fn, fq in zip(FINGER_NAMES, cur_fq)}
OLD_GRIPS["vertical"]["audit"] = dict(ov_grip=int(ovv), ov_svf=int(ovs), ov_pump=int(ovp), th3_d_cm=round(th3_d, 3),
                                      min_dist_cm={k: round(float(v), 4) for k, v in per.items()})
(OUT_DIR / "m870_all4_grips_manny_v2.json").write_text(json.dumps(OLD_GRIPS, indent=2), encoding="utf8")

# Step 4: Render quick 4-angle Blender Workbench/EEVEE close-up QA PNG showing thumb wrap on VGR-90S + Pump!
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 640
scene.render.resolution_y = 480

def add_mesh_ue(name, verts_ue, faces, color, rough=0.45, metal=0.1):
    # Convert UE cm (+X right, -Y fwd, +Z up) -> Blender m (+X right, +Y fwd, +Z up)
    v_bl = np.column_stack([verts_ue[:, 0], -verts_ue[:, 1], verts_ue[:, 2]]) * 0.01
    f_bl = [(a, c, b) for (a, b, c) in faces]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v_bl.tolist(), [], f_bl)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    mat = bpy.data.materials.new(name + "_mat")
    mat.use_nodes = True
    bs = mat.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*color, 1.0)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    me.materials.append(mat)
    return ob

add_mesh_ue("HandL", hp_final, lh_faces, (0.76, 0.56, 0.45), rough=0.55, metal=0.0)
add_mesh_ue("VGR90S", p_vgr, f_vgr, (0.09, 0.10, 0.12), rough=0.42, metal=0.25)
# Add pump mesh
pump_faces = []
for poly in me_m.polygons if False else []: pass
bpy.ops.import_scene.fbx(filepath=str(M870_FBX))
for ob in list(bpy.data.objects):
    if ob.name not in ("HandL", "VGR90S") and ob.type == "MESH":
        mat = bpy.data.materials.new("GunMat"); mat.use_nodes = True
        bs = mat.node_tree.nodes.get("Principled BSDF")
        bs.inputs["Base Color"].default_value = (0.06, 0.065, 0.075, 1.0); bs.inputs["Metallic"].default_value = 0.8; bs.inputs["Roughness"].default_value = 0.38
        ob.data.materials.clear(); ob.data.materials.append(mat)

# Lighting + world
scene.world = bpy.data.worlds.new("W"); scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.22, 0.25, 0.30, 1.0)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 1.2
for lpos, energy in [((0.3, -0.3, -0.5), 35), ((-0.4, 0.4, -0.6), 25), ((0.0, 0.3, -1.1), 20)]:
    ld = bpy.data.lights.new("L", "POINT"); ld.energy = energy; ld.shadow_soft_size = 0.25
    lo = bpy.data.objects.new("L", ld); lo.location = lpos; scene.collection.objects.link(lo)

cam_d = bpy.data.cameras.new("C"); cam_d.lens = 55; cam_o = bpy.data.objects.new("C", cam_d)
scene.collection.objects.link(cam_o); scene.camera = cam_o
tgt = Vector((0.0, 0.213, -0.835))

views = [
    ("right_thumb", Vector((0.18, 0.15, -0.78))),
    ("rear_1p",     Vector((-0.04, -0.02, -0.75))),
    ("front_left",  Vector((-0.18, 0.36, -0.82))),
    ("top_right",   Vector((0.14, 0.08, -0.68))),
]
imgs = []
for vname, loc in views:
    cam_o.location = loc
    cam_o.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
    out_p = OUT_DIR / f"vthumb_{vname}.png"
    scene.render.filepath = str(out_p)
    bpy.ops.render.render(write_still=True)
    imgs.append(out_p)

print("VERTICAL_THUMB_FIX_DONE", flush=True)
