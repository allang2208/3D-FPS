"""Solve ALL FOUR Super90 MW22 Foregrip Reference Poses DIRECTLY on 103-bone SK_Super90_MW19_Manny
in Blender 5.1 against Super90's actual 4K foregrips (`SM_{HRX8M,VGR90S,SVF4K,KAG45M,PRX7H}_Super90_LOD0.fbx`)
placed at Super90ForegripAssets::Configure's exact UE Seat transform + Super90 forend BVHTree!
Transfers user-approved M870/M4A1 Manny hand + 19-finger poses (including wrapped thumb on `vertical` —
ZERO hitchhiker thumb flare, and 4-finger-through-ring on `angled`) with exact Manny ArmHinge55 twist!"""
from pathlib import Path
import json, math
import bpy, bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PRJ = Path(r"D:\FPS3D\FPSGAME")
SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons")
WORK = PRJ / "Work/Super90_MW22_20261222"
PROBE = json.loads((WORK / "Probe/ue_super90_manny_probe.json").read_text(encoding="utf8"))
M870_GRIPS_V2 = json.loads((PRJ / "Work/M870_MW19_Game_20261222/PlanB_Upgrade/m870_all4_grips_manny_v2.json").read_text(encoding="utf8"))
M870_PROBE = json.loads((SRC / "M870_MW19_GMod_20261221/MannyRig/ue_m870_manny_probe.json").read_text(encoding="utf8"))
M870_GRIP_REF_DIR = SRC / "M870_MW19_GMod_20261221/Game_R1/Attachments_Fix"
M4_BLEND = PRJ / "SourceAssets/ModularOutfit20260925/BarePalmV7/Editable/M4_BareArmsV7.blend"
S90_BLEND = SRC / "Super90_MW22_20261222/MannyRig/SK_Super90_MW19_Manny.blend"
TRACKS_DIR = WORK / "Tracks"

# Exact UE Seat transform from Super90ForegripAssets.cpp L42:
#   MakeFromXZ((0,-1,0), (0,0,1)) @ (0, -16.0, -80.15)
R_SEAT = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]], dtype="d")
T_SEAT = np.array([0.0, -16.0, -80.15], dtype="d")

GRIP_FBX = {
    "HRX8M":  SRC / "ResonanceGrip_20261220/Model_R2/FBX_Fitted/Super90/SM_HRX8M_Super90_LOD0.fbx",
    "VGR90S": SRC / "VerticalGrips_20261220/Model_R2/FBX_Fitted/vgr90s/Super90/SM_VGR90S_Super90_LOD0.fbx",
    "SVF4K":  SRC / "VerticalGrips_20261220/Model_R2/FBX_Fitted/svf4k/Super90/SM_SVF4K_Super90_LOD0.fbx",
    "KAG45M": SRC / "CantedGrip_20261220/Model_R2/FBX_Fitted/Super90/SM_KAG45M_Super90_LOD0.fbx",
    "PRX7H":  SRC / "PrismHandstop_20261220/Model_R2/FBX_Fitted/Super90/SM_PRX7H_Super90_LOD0.fbx",
}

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


def unit(v):
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-9 else np.array([1.0, 0.0, 0.0])


def rot_axis(axis, deg):
    a = unit(axis); th = math.radians(deg); c, s = math.cos(th), math.sin(th)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]], dtype="d")
    return c * np.eye(3) + s * K + (1 - c) * np.outer(a, a)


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


def load_fbx_bvh(fbx_path, apply_seat=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    mo = next(o for o in bpy.data.objects if o.type == "MESH")
    me = mo.data
    p = np.empty(len(me.vertices) * 3, dtype="f"); me.vertices.foreach_get("co", p); p = p.reshape(-1, 3).astype("d")
    f = np.empty(len(me.polygons) * 3, dtype="i"); me.polygons.foreach_get("vertices", f); f = f.reshape(-1, 3)
    M = np.array(mo.matrix_world, dtype="d")
    pw = p @ M[:3, :3].T + M[:3, 3]
    p_ue = np.column_stack([pw[:, 0], -pw[:, 1], pw[:, 2]]) * 100.0
    if apply_seat:
        p_ue = p_ue @ R_SEAT.T + T_SEAT
    bm = bmesh.new()
    for v in p_ue: bm.verts.new(tuple(v))
    bm.verts.ensure_lookup_table()
    for tri in f:
        try: bm.faces.new((bm.verts[tri[0]], bm.verts[tri[1]], bm.verts[tri[2]]))
        except ValueError: pass
    bvh = BVHTree.FromBMesh(bm); bm.free()
    return p_ue, bvh


# 1. Load all 5 Super90 foregrip BVHs in exact UE bind component space + verify bounds vs UE!
bvhs = {}; grip_ctrs = {}; grip_ring_ctrs = {}
for gk, fpath in GRIP_FBX.items():
    pts, bvh = load_fbx_bvh(fpath, apply_seat=True)
    bvhs[gk] = bvh
    grip_ctrs[gk] = 0.5 * (pts.min(0) + pts.max(0))
    # For HRX8M, use bottom ring-bar centroid (Z <= Zmin + 3.0 cm) so rear rail tail never shifts seed!
    bot = pts[pts[:, 2] <= pts[:, 2].min() + 3.0]
    grip_ring_ctrs[gk] = 0.5 * (bot.min(0) + bot.max(0)) if len(bot) else grip_ctrs[gk]
    print(f"LOADED SUPER90 GRIP {gk:6s} UE min={np.round(pts.min(0),2).tolist()} max={np.round(pts.max(0),2).tolist()} ctr={np.round(grip_ctrs[gk],2).tolist()} ring_bot={np.round(grip_ring_ctrs[gk],2).tolist()}", flush=True)

# Also compute M870 grip centers in M870 bind UE space (for exact seed translation!)
m8_ctrs = {}; m8_ring_ctrs = {}
for gk, sub in [
    ("HRX8M",  "SM_HRX8M_M870/SM_HRX8M_M870_LOD0.fbx"),
    ("VGR90S", "SM_VGR90S_M870/SM_VGR90S_M870_LOD0.fbx"),
    ("KAG45M", "SM_KAG45M_M870/SM_KAG45M_M870_LOD0.fbx"),
    ("PRX7H",  "SM_PRX7H_M870/SM_PRX7H_M870_LOD0.fbx"),
]:
    pts, _ = load_fbx_bvh(M870_GRIP_REF_DIR / sub, apply_seat=False)
    m8_ctrs[gk] = 0.5 * (pts.min(0) + pts.max(0))
    bot = pts[pts[:, 2] <= pts[:, 2].min() + 3.0]
    m8_ring_ctrs[gk] = 0.5 * (bot.min(0) + bot.max(0)) if len(bot) else m8_ctrs[gk]

# 2. Load Super90 forend BVH from SK_Super90_MW19_Manny.blend (all gun surfaces around forend Y_ue in [-30, 0], Z_ue > -79.58)
bpy.ops.wm.open_mainfile(filepath=str(S90_BLEND), load_ui=False)
s90_ob = next(o for o in bpy.data.objects if o.type == "MESH")
me_s = s90_ob.data
M_sw = np.array(s90_ob.matrix_world, dtype="d")
sp = np.empty(len(me_s.vertices) * 3, dtype="f"); me_s.vertices.foreach_get("co", sp); sp = sp.reshape(-1, 3).astype("d")
sp_w = sp @ M_sw[:3, :3].T + M_sw[:3, 3]
sp_ue = np.column_stack([sp_w[:, 0], -sp_w[:, 1], sp_w[:, 2]]) * 100.0
bm_f = bmesh.new(); vmap_f = {}
for poly in me_s.polygons:
    # Exclude arm skin slots [1,2,3] & loose shell [0]
    if poly.material_index in (0, 1, 2, 3): continue
    vs = list(poly.vertices)
    if len(vs) < 3: continue
    # Keep receiver/forend/barrel region near foregrip
    if all(-32.0 <= sp_ue[vi, 1] <= 5.0 for vi in vs):
        for vi in vs:
            if vi not in vmap_f: vmap_f[vi] = bm_f.verts.new(tuple(sp_ue[vi]))
        for k in range(1, len(vs) - 1):
            try: bm_f.faces.new((vmap_f[vs[0]], vmap_f[vs[k]], vmap_f[vs[k+1]]))
            except ValueError: pass
bvh_forend = BVHTree.FromBMesh(bm_f); bm_f.free()

# 3. Load 103-bone SK_Super90_MW19_Manny skeleton & Super90 idle[0]
names = PROBE["all_bones"]; idx = {n: i for i, n in enumerate(names)}
pars = [idx[PROBE["bones"][n]["parent"]] if PROBE["bones"][n]["parent"] in idx else -1 for n in names]
L_ref = [m4(PROBE["bones"][n]["l_pos"], PROBE["bones"][n]["l_rot"], PROBE["bones"][n]["l_scl"]) for n in names]
G_ref = [None] * len(names)
for i in range(len(names)): G_ref[i] = L_ref[i] if pars[i] < 0 else (G_ref[pars[i]] @ L_ref[i])
inv_G_ref = {n: np.linalg.inv(G_ref[idx[n]]) for n in names}
R_ref = [G_ref[i][:3, :3] / np.linalg.norm(G_ref[i][:3, :3], axis=0)[None, :] for i in range(len(names))]
P_ref = [G_ref[i][:3, 3] for i in range(len(names))]

z_idle = np.load(TRACKS_DIR / "A_Super90_MW22_idle.npz")
L_idle0 = [m4(z_idle["pos"][0, i].astype("d"), z_idle["rot"][0, i].astype("d"), z_idle["scl"][0, i].astype("d")) for i in range(len(names))]
G_idle0 = [None] * len(names)
for i in range(len(names)): G_idle0[i] = L_idle0[i] if pars[i] < 0 else (G_idle0[pars[i]] @ L_idle0[i])

# WPN_root bind -> idle[0] mapping
Mr_ref = np.eye(4, dtype="d"); Mr_ref[:3, :3] = R_ref[idx["WPN_root"]]; Mr_ref[:3, 3] = P_ref[idx["WPN_root"]]
Mr_id = np.eye(4, dtype="d"); Mr_id[:3, :3] = G_idle0[idx["WPN_root"]][:3, :3] / np.linalg.norm(G_idle0[idx["WPN_root"]][:3, :3], axis=0)[None, :]; Mr_id[:3, 3] = G_idle0[idx["WPN_root"]][:3, 3]
M_ref_to_id = Mr_id @ np.linalg.inv(Mr_ref)

# 4. Load M4_BareArmsV7 left hand skin for exact BVHTree contact solver!
bpy.ops.wm.open_mainfile(filepath=str(M4_BLEND), load_ui=False)
hands_ob = bpy.data.objects["M4_BareArmsV6"]
vgroups = {vg.index: vg.name for vg in hands_ob.vertex_groups}
me_h = hands_ob.data; M_hw = np.array(hands_ob.matrix_world, dtype="d")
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
        for k in range(1, len(vs) - 1):
            lh_faces.append((lh_vmap[vs[0]], lh_vmap[vs[k]], lh_vmap[vs[k+1]]))

SKIN_BONES = ["hand_l", "lowerarm_twist_01_l"] + FINGER_NAMES
B_IDX_S = {bn: i for i, bn in enumerate(SKIN_BONES)}
W_SKIN = np.zeros((len(lh_verts), len(SKIN_BONES)), dtype="d")
for vi, ws in enumerate(lh_weights):
    for bn, w in ws:
        if bn in B_IDX_S: W_SKIN[vi, B_IDX_S[bn]] += w
W_SKIN /= np.maximum(W_SKIN.sum(axis=1, keepdims=True), 1e-9)
LH_V4 = np.hstack([lh_verts, np.ones((len(lh_verts), 1), dtype="d")])

DIG_MASKS = {dig: [i for i, d in enumerate(lh_dom) if (d == "hand_l" if dig == "hand" else d.startswith(dig + "_"))]
             for dig in ("hand", "thumb", "index", "middle", "ring", "pinky")}
DIG_FACES = {dig: [tri for tri in lh_faces if any(vi in set(DIG_MASKS[dig]) for vi in tri)]
             for dig in ("hand", "thumb", "index", "middle", "ring", "pinky")}

# Finger flexion axes in Manny local bone space
hand_palm_in = -unit(np.cross(P_ref[idx["middle_01_l"]] - P_ref[idx["hand_l"]], P_ref[idx["index_01_l"]] - P_ref[idx["pinky_01_l"]]))
rad_bind = unit(P_ref[idx["index_01_l"]] - P_ref[idx["pinky_01_l"]])
AX_FLEX, AX_SPLAY = {}, {}
for fn in FINGER_NAMES:
    bi = idx[fn]
    ch = fn.replace("_01_", "_02_").replace("_02_", "_03_") if ("_01_" in fn or "_02_" in fn) else None
    bdir = unit(P_ref[idx[ch]] - P_ref[bi]) if (ch and ch in idx) else unit(P_ref[bi] - P_ref[pars[bi]])
    if fn.startswith("thumb_"):
        target_in = unit(hand_palm_in * 0.72 - rad_bind * 0.69)
        ax_f = unit(np.cross(bdir, target_in)); ax_s = unit(np.cross(ax_f, bdir))
    else:
        ax_f = unit(np.cross(bdir, hand_palm_in)); ax_s = unit(hand_palm_in)
    AX_FLEX[fn] = R_ref[bi].T @ ax_f; AX_SPLAY[fn] = R_ref[bi].T @ ax_s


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
        elif "_02_" in fn and abs(dd) > 1e-4: R = R @ rot_axis(AX_FLEX[fn], dd * 0.90)
        elif "_03_" in fn and abs(dd) > 1e-4: R = R @ rot_axis(AX_FLEX[fn], dd * 0.75)
        out[i] = m2q(R)
    return out


def pack_grip_anim(fam, H_pos_ref, H_rot_ref, cur_fq):
    """Solve exact 55.022 cm straight-wrist Manny left arm in Super90 idle[0] & save 2-frame npz!"""
    Mh_ref = np.eye(4, dtype="d"); Mh_ref[:3, :3] = H_rot_ref; Mh_ref[:3, 3] = H_pos_ref
    Mh_id = M_ref_to_id @ Mh_ref
    h_p, h_R = Mh_id[:3, 3], Mh_id[:3, :3]

    BC, BU, BU1, BU2 = idx["clavicle_l"], idx["upperarm_l"], idx["upperarm_twist_01_l"], idx["upperarm_twist_02_l"]
    BL, BL2, BL1, BH = idx["lowerarm_l"], idx["lowerarm_twist_02_l"], idx["lowerarm_twist_01_l"], idx["hand_l"]
    L_ua = float(np.linalg.norm(P_ref[BL] - P_ref[BU]))
    L_la = float(np.linalg.norm(P_ref[BH] - P_ref[BL]))
    U0_u = unit(P_ref[BL] - P_ref[BU]); F0_u = unit(P_ref[BH] - P_ref[BL])
    Pn_ue = h_R @ (R_ref[BH].T @ F0_u)

    low_guide = unit(h_p - np.array([-13.0, -21.0, -29.0]))
    ang_g = math.acos(np.clip(float(np.dot(Pn_ue, low_guide)), -1.0, 1.0))
    F_dir = rot_axis(np.cross(Pn_ue, low_guide), math.degrees(min(math.radians(6.0), ang_g * 0.40))) @ Pn_ue if ang_g > 1e-4 else Pn_ue.copy()
    F_dir = unit(F_dir)
    e_id = h_p - L_la * F_dir
    u_base = np.array([-18.0, +1.5, -20.0])
    u_id = e_id - L_ua * unit(e_id - u_base)
    cl_id = G_idle0[BC][:3, 3] + (u_id - G_idle0[BU][:3, 3]) * 0.70

    U_vec = e_id - u_id; F_vec = h_p - e_id; Fa = unit(F_vec)
    bend = math.degrees(math.atan2(float(np.linalg.norm(np.cross(U_vec, F_vec))), float(np.dot(U_vec, F_vec))))
    cw = float(np.clip((bend - 30.0) / 40.0, 0.0, 1.0)); cw = cw * cw * (3.0 - 2.0 * cw)
    BindFF = make_from_xz(F0_u, np.cross(U0_u, F0_u))
    Dl = rot_axis(Fa, 20.0 * cw) @ make_from_xz(F_vec, np.cross(U_vec, F_vec)) @ BindFF.T
    q_rel = m2q(Dl.T @ (h_R @ R_ref[BH].T))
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
    G_out[BH][:3, 3] = h_p;   G_out[BH][:3, :3] = h_R * arm_scl[BH][None, :]
    for b, a, c in ((BU1, BU, BL), (BU2, BU, BL)):
        seg = P_ref[c] - P_ref[a]; st = float(np.dot(P_ref[b] - P_ref[a], seg) / np.dot(seg, seg)); off = P_ref[b] - (P_ref[a] + st * seg)
        G_out[b][:3, :3] = (UpperF @ R_ref[b]) * arm_scl[b][None, :]
        G_out[b][:3, 3] = u_id + st * U_vec + UpperF @ off
    for b, sh in ((BL2, 1.0 / 3.0), (BL1, 2.0 / 3.0)):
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

    pos_arr = np.stack([[m[:3, 3] for m in L_out]] * 2, axis=0).astype("f4")
    scl_arr = np.stack([[np.linalg.norm(m[:3, :3], axis=0) for m in L_out]] * 2, axis=0).astype("f4")
    rot_1 = np.stack([m2q(m[:3, :3] / np.maximum(np.linalg.norm(m[:3, :3], axis=0)[None, :], 1e-7)) for m in L_out], axis=0).astype("f4")
    rot_arr = np.stack([rot_1, rot_1], axis=0)
    np.savez_compressed(TRACKS_DIR / f"A_Super90_MW22_grip_{fam}.npz", pos=pos_arr, rot=rot_arr, scl=scl_arr, fps=np.array([60], dtype="i4"))
    wdev = math.degrees(math.acos(np.clip(float(np.dot(Fa, Pn_ue)), -1.0, 1.0)))
    return wdev, abs(math.degrees(fore)), abs(math.degrees(up_r)), u_id


# 5. Solve all 4 Super90 foregrip families directly from approved M870 Manny poses!
#    Map M870 grip pose -> M870 bind space via M870 WPN_bolt -> shift by (S90_grip_ctr - M870_grip_ctr) -> optimize!
m8_b_ref_p = np.array(M870_PROBE["bones"]["WPN_bolt"]["g_pos"], dtype="d")
m8_b_ref_R = q2m(M870_PROBE["bones"]["WPN_bolt"]["g_rot"])
M_m8b_ref = np.eye(4, dtype="d"); M_m8b_ref[:3, :3] = m8_b_ref_R; M_m8b_ref[:3, 3] = m8_b_ref_p

audit = {}
solved_poses = {}
for fam, gk, extra_gk in [
    ("angled",   "HRX8M",  None),
    ("vertical", "VGR90S", "SVF4K"),
    ("canted",   "KAG45M", None),
    ("prism",    "PRX7H",  None),
]:
    gd = M870_GRIPS_V2[fam]
    H_in_b = np.array(gd["H_in_bolt_ue_unit"], dtype="d")
    Mh_m8_bind = M_m8b_ref @ H_in_b

    bvh_main = bvhs[gk]
    bvh_ext = bvhs[extra_gk] if extra_gk else None
    ring_tgt = grip_ring_ctrs[gk] + np.array([0.0, 0.0, 2.2])
    kag_shaft_ctr = np.array([-3.53, -16.00, -84.77], dtype="d")  # exact measured 45-deg knurled shaft center!

    # Seed position & orientation per grip family:
    if fam == "angled":
        seed_p = Mh_m8_bind[:3, 3] + (grip_ring_ctrs[gk] - m8_ring_ctrs[gk])
        seed_R = Mh_m8_bind[:3, :3].copy()
        fq_seed = [np.array(gd["finger_local_quats_xyzw"][fn], dtype="d") for fn in FINGER_NAMES]
    elif fam == "canted":
        # Rotate Super90's own tight cylindrical vertical wrap by +45 deg around UE +Y (tilts -Z -> [-0.707, 0, -0.707] = exact KAG-45M shaft!)
        vp, vR, vfq = solved_poses["vertical"]
        _, vG = eval_hand_skin(vp, vR, vfq)
        # Compute vertical finger-wrap center (midpoint of middle_01 & middle_03) so rotating around it lands coaxially on KAG-45M shaft!
        v_wrap_c = 0.5 * (vG["middle_01_l"][:3, 3] + vG["middle_03_l"][:3, 3])
        R_tilt = rot_axis(np.array([0.0, 1.0, 0.0]), 45.0)
        seed_R = R_tilt @ vR
        seed_p = kag_shaft_ctr + R_tilt @ (vp - v_wrap_c)
        fq_seed = list(vfq)
    elif fam == "prism":
        # Reuse our approved VERTICAL (VGR-90S) tight wrapped-thumb grip pose directly on PRX-7H's vertical blade,
        # shifted straight UP (+2.68 cm Z: PRX-7H tip -87.80 vs VGR-90S -90.48) so palm + all 4 fingers + wrapped thumb hug flush!
        vp, vR, vfq = solved_poses["vertical"]
        seed_p = vp + np.array([0.0, 0.0, +2.65], dtype="d")
        seed_R = vR.copy()
        fq_seed = list(vfq)
    else:  # vertical
        seed_p = Mh_m8_bind[:3, 3] + (grip_ctrs[gk] - m8_ctrs[gk]) + np.array([+0.2, 0.0, +1.5])
        seed_R = Mh_m8_bind[:3, :3].copy()
        fq_seed = [np.array(gd["finger_local_quats_xyzw"][fn], dtype="d") for fn in FINGER_NAMES]

    def score_pose(pc, Rc, fq):
        hp, Gc = eval_hand_skin(pc, Rc, fq)
        bh = BVHTree.FromPolygons(hp.tolist(), lh_faces)
        ov_f = len(set(a for a, _ in bh.overlap(bvh_forend)))
        ov_g = len(set(a for a, _ in bh.overlap(bvh_main)))
        ov_e = len(set(a for a, _ in bh.overlap(bvh_ext))) if bvh_ext else 0
        d_hand = float(min(bvh_main.find_nearest(Vector(tuple(hp[i])))[3] for i in DIG_MASKS["hand"][::3]))
        d_th = float(min(bvh_main.find_nearest(Vector(tuple(hp[i])))[3] for i in DIG_MASKS["thumb"][::3]))
        th3_d = float(bvh_main.find_nearest(Vector(tuple(Gc["thumb_03_l"][:3, 3])))[3])
        mid_p = 0.5 * (Gc["middle_02_l"][:3, 3] + Gc["ring_02_l"][:3, 3])
        ring_d = float(np.linalg.norm(mid_p - ring_tgt))
        # Extra geometric quality metrics for vertical / canted / prism
        f_wrap_d = float(np.mean([bvh_main.find_nearest(Vector(tuple(Gc[f"{d}_02_l"][:3, 3])))[3] for d in ("index", "middle", "ring", "pinky")]))
        pinky_z = float(Gc["pinky_02_l"][2, 3])
        kag_d = float(np.linalg.norm(0.5 * (Gc["middle_01_l"][:3, 3] + Gc["middle_03_l"][:3, 3]) - kag_shaft_ctr))
        return ov_f, ov_g, ov_e, d_hand, d_th, th3_d, ring_d, f_wrap_d, pinky_z, kag_d

    # Coarse + fine translation (+ slight roll/yaw optimization for canted/prism!)
    best = None
    rot_cands = [seed_R]
    if fam == "canted":
        rot_cands = [
            rot_axis(np.array([0.0, 1.0, 0.0]), dr) @ rot_axis(np.array([0.0, 0.0, 1.0]), dyaw) @ seed_R
            for dr in (-6.0, 0.0, 6.0) for dyaw in (-8.0, 0.0, 8.0)
        ]
    elif fam == "prism":
        rot_cands = [
            rot_axis(np.array([0.0, 1.0, 0.0]), dr) @ rot_axis(np.array([1.0, 0.0, 0.0]), dp) @ seed_R
            for dr in (-4.0, 0.0, 4.0) for dp in (-4.0, 0.0, 4.0)
        ]

    dx_span = np.linspace(-1.2, 1.2, 7) if fam in ("angled", "canted") else np.linspace(-1.0, 1.0, 7)
    dy_span = np.linspace(-1.8, 1.8, 9) if fam == "angled" else np.linspace(-1.6, 1.6, 9)
    dz_span = np.linspace(-1.4, 1.6, 9) if fam == "angled" else (np.linspace(-1.2, 1.4, 7) if fam == "canted" else np.linspace(-1.2, 1.6, 9))
    for Rc in rot_cands:
        for dx in dx_span:
            for dy in dy_span:
                for dz in dz_span:
                    pc = seed_p + np.array([dx, dy, dz])
                    ovf, ovg, ove, dh, dt, th3, rdist, fwrap, pz, kagd = score_pose(pc, Rc, fq_seed)
                    ring_pen = (max(0.0, rdist - 2.6) * 28.0 + rdist * 4.0) if fam == "angled" else 0.0
                    kag_pen = (max(0.0, kagd - 1.5) * 35.0 + kagd * 10.0) if fam == "canted" else 0.0
                    prism_pen = (max(0.0, -88.2 - pz) * 40.0 + abs(pz - (-87.8)) * 6.0) if fam == "prism" else 0.0
                    vert_pen = (max(0.0, -89.6 - pz) * 25.0) if fam == "vertical" else 0.0
                    ov_cap = 14 if fam == "angled" else (12 if fam in ("vertical", "canted") else 8)
                    hard_pen = (80 if (fam == "angled" and rdist > 4.2) else 0) + (80 if (fam == "canted" and kagd > 2.4) else 0)
                    sc = (ovf * 45 + max(0, ovg - ov_cap) * 3 + (max(0, ove - 14) * 2 if extra_gk else 0) + hard_pen,
                          ovg * 0.8 + ove * 0.30 + abs(dh - 0.05) * 26.0 + abs(dt - 0.07) * 20.0 + fwrap * 16.0 + ring_pen + kag_pen + prism_pen + vert_pen + (th3 * 5.0 if fam in ("vertical", "canted", "prism") else 0.0))
                    if best is None or sc < best[0]:
                        best = (sc, pc, Rc)
    _, bp, bR = best
    # Fine translation refinement
    for dx in np.linspace(-0.45, 0.45, 5):
        for dy in np.linspace(-0.45, 0.45, 5):
            for dz in np.linspace(-0.45, 0.45, 5):
                pc = bp + np.array([dx, dy, dz])
                ovf, ovg, ove, dh, dt, th3, rdist, fwrap, pz, kagd = score_pose(pc, bR, fq_seed)
                ring_pen = (max(0.0, rdist - 2.6) * 28.0 + rdist * 4.0) if fam == "angled" else 0.0
                kag_pen = (max(0.0, kagd - 1.5) * 35.0 + kagd * 10.0) if fam == "canted" else 0.0
                prism_pen = (max(0.0, -88.2 - pz) * 40.0 + abs(pz - (-87.8)) * 6.0) if fam == "prism" else 0.0
                vert_pen = (max(0.0, -89.6 - pz) * 25.0) if fam == "vertical" else 0.0
                ov_cap = 6 if fam == "angled" else (8 if fam in ("vertical", "canted") else 4)
                hard_pen = (80 if (fam == "angled" and rdist > 4.2) else 0) + (80 if (fam == "canted" and kagd > 2.4) else 0)
                sc = (ovf * 45 + max(0, ovg - ov_cap) * 3 + (max(0, ove - 10) * 2 if extra_gk else 0) + hard_pen,
                      ovg * 0.8 + ove * 0.30 + abs(dh - 0.05) * 26.0 + abs(dt - 0.07) * 20.0 + fwrap * 16.0 + ring_pen + kag_pen + prism_pen + vert_pen + (th3 * 5.0 if fam in ("vertical", "canted", "prism") else 0.0))
                if sc < best[0]:
                    best = (sc, pc, bR)
    _, bp, bR = best

    # Tight per-digit closure polish (hugs cylinder / prism / canted shaft firmly; strictly zero thumb flare!)
    cur_fq = list(fq_seed)
    for dig in ("thumb", "index", "middle", "ring", "pinky"):
        best_d = None
        if dig == "thumb":
            dp_grid = np.linspace(-4.0, 22.0, 14) if fam in ("vertical", "canted", "prism") else np.linspace(-10.0, 18.0, 15)
            ddo_grid = (-4.0, 0.0, 6.0, 12.0)
        else:
            dp_grid = np.linspace(-4.0, 32.0, 19) if fam in ("vertical", "canted", "prism") else np.linspace(-10.0, 20.0, 16)
            ddo_grid = (-2.0, 4.0, 10.0, 18.0) if fam in ("vertical", "canted", "prism") else (-4.0, 0.0, 6.0)
        for dp in dp_grid:
            for ddo in ddo_grid:
                cand = flex_digit(cur_fq, dig, float(dp), float(dp + ddo), 0.0)
                hp, Gc = eval_hand_skin(bp, bR, cand)
                bh_d = BVHTree.FromPolygons(hp.tolist(), DIG_FACES[dig])
                ovf = len(set(a for a, _ in bh_d.overlap(bvh_forend)))
                ovg = len(set(a for a, _ in bh_d.overlap(bvh_main)))
                ove = len(set(a for a, _ in bh_d.overlap(bvh_ext))) if bvh_ext else 0
                dmin = float(min(bvh_main.find_nearest(Vector(tuple(hp[i])))[3] for i in DIG_MASKS[dig][::3]))
                d2 = float(bvh_main.find_nearest(Vector(tuple(Gc[f"{dig}_02_l"][:3, 3])))[3])
                d3 = float(bvh_main.find_nearest(Vector(tuple(Gc[f"{dig}_03_l"][:3, 3])))[3])
                # Reward snug fingertip & middle-phalanx contact (eliminates loose open-claw air gaps!)
                tip_pen = (d3 * 14.0 + d2 * 10.0) if (fam in ("vertical", "canted", "prism")) else 0.0
                if dig == "thumb" and fam in ("vertical", "canted", "prism"):
                    tip_pen = d3 * 12.0 + d2 * 8.0
                sc = (ovf * 45 + max(0, ovg - 2) * 5 + max(0, ove - 4) * 2,
                      ovg * 1.5 + abs(dmin - 0.04) * 35.0 + tip_pen + abs(dp) * 0.03)
                if best_d is None or sc < best_d[0]:
                    best_d = (sc, cand)
        cur_fq = best_d[1]

    solved_poses[fam] = (bp.copy(), bR.copy(), list(cur_fq))
    ovf, ovg, ove, dh, dt, th3, _, fwrap, pz, kagd = score_pose(bp, bR, cur_fq)
    wdev, fo, ur, u_id = pack_grip_anim(fam, bp, bR, cur_fq)
    audit[fam] = dict(
        grip=gk, ov_forend=ovf, ov_grip=ovg, ov_extra=ove,
        d_hand_cm=round(dh, 3), d_thumb_cm=round(dt, 3), thumb_tip_cm=round(th3, 3),
        f_wrap_cm=round(fwrap, 3), pinky_z_cm=round(pz, 2),
        wdev_deg=round(wdev, 1), fore_deg=round(fo, 1), upRoll_deg=round(ur, 1),
        u_id_ue=np.round(u_id, 2).tolist(),
    )
    print(f"SOLVED SUPER90 GRIP [{fam:8s}] ({gk:6s}) | ov_forend={ovf:2d} ov_grip={ovg:2d} ov_ext={ove:2d} "
          f"d_hand={dh:.2f}cm d_th={dt:.2f}cm th3={th3:.2f}cm fwrap={fwrap:.2f}cm pz={pz:.1f} | wd={wdev:.1f}deg fore={fo:.1f}deg up={ur:.1f}deg", flush=True)

(WORK / "super90_all4_grips_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf8")
print("SOLVE_ALL4_SUPER90_GRIPS_DONE", flush=True)
