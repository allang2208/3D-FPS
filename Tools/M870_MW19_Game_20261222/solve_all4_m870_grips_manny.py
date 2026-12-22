"""Solve ALL FOUR M870 MW19 Foregrip Reference Poses DIRECTLY on SK_M870_MW19_Manny
(exact 103-bone approved M4 Manny arm/hand skeleton + actual M4_BareArmsV7 left hand skin):
  1. angled   (SM_HRX8M_M870 Compact) : Exact approved M4 Manny Route0[0] 4-finger-through-ring grip!
  2. vertical (SM_VGR90S_M870 + SVF4K): Exact approved M4 Manny A_M4A1_MW19_grip_vertical full-fist wrap!
  3. canted   (SM_KAG45M_M870)        : Exact approved M4 Manny A_M4A1_MW19_grip_canted 45-deg wrap!
  4. prism    (SM_PRX7H_M870)         : Exact approved M4 Manny A_M4A1_MW19_grip_prism handstop wrap!

ZERO cross-skeleton retargeting loss: hand_l & all 19 left-finger local rotations transfer 1:1 natively
from approved M4 Manny poses, polished via Blender 5.1 BVHTree on the actual M4_BareArmsV7 mesh against
all 5 rebuilt SM_*_M870 LOD0 meshes + M870_Pump.
Outputs Work/M870_MW19_Game_20261222/MannyBuild/m870_all4_grips_manny.json."""
from pathlib import Path
import json, math, re
import bpy, bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PRJ = Path(r"D:\FPS3D\FPSGAME")
SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons")
NEW_DIR = SRC / "M870_MW19_GMod_20261221/Game_R1/Attachments_Fix"
W = PRJ / "Work/M870_MW19_Game_20261222"
MB = W / "MannyBuild"
GMOD_WORK = PRJ / "Work/M870_MW19_GMod_20261221"
SCRATCH = Path(r"C:\Users\allan\.gemini\antigravity\brain\65818ede-1f12-47eb-b7d7-455af64197dc\scratch")

PROBE = json.loads((MB / "ue_m870_manny_probe.json").read_text(encoding="utf8"))
APPR = json.loads((SCRATCH / "approved_grips_probe.json").read_text(encoding="utf8"))
M4_BLEND = PRJ / "SourceAssets/ModularOutfit20260925/BarePalmV7/Editable/M4_BareArmsV7.blend"
M870_FBX = PRJ / "SourceAssets/M870Tactical20261015/Exports/SK_M870_V7.fbx"

FINGER_NAMES = [
    "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
    "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
    "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
    "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l",
    "thumb_01_l", "thumb_02_l", "thumb_03_l",
]
F_FLIP = np.diag([1.0, -1.0, 1.0, 1.0])
M_WPN_UE_M_TO_BODY_CM = np.array([
    [100.0,   0.0,    0.0, 0.0],
    [  0.0,   0.0, -100.0, 0.0],
    [  0.0, -100.0,   0.0, 0.0],
    [  0.0,   0.0,    0.0, 1.0],
], dtype="d")
M_BODY_CM_TO_WPN_UE_M = np.linalg.inv(M_WPN_UE_M_TO_BODY_CM)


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
    return np.array([qx, qy, qz, qw], dtype="d")


def m4(pos, rot, scl=(1, 1, 1)):
    M = np.eye(4, dtype="d")
    M[:3, :3] = q2m(rot) * np.array(scl, dtype="d")[None, :]
    M[:3, 3] = pos
    return M


def unit_m4(pos, rot):
    M = np.eye(4, dtype="d")
    M[:3, :3] = q2m(rot)
    M[:3, 3] = pos
    return M


def rot_axis(axis, deg):
    a = np.asarray(axis, dtype="d")
    a /= np.linalg.norm(a)
    th = math.radians(deg)
    c, s = math.cos(th), math.sin(th)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]], dtype="d")
    return c * np.eye(3) + s * K + (1 - c) * np.outer(a, a)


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
    for v in p_ue:
        bm.verts.new(tuple(v))
    bm.verts.ensure_lookup_table()
    for tri in f:
        try:
            bm.faces.new((bm.verts[tri[0]], bm.verts[tri[1]], bm.verts[tri[2]]))
        except ValueError:
            pass
    bvh = BVHTree.FromBMesh(bm); bm.free()
    return p_ue, bvh


# 1. Load all 5 rebuilt M870 foregrip BVHs
bvhs = {}
for k, sub in [
    ("HRX8M",  "SM_HRX8M_M870/SM_HRX8M_M870_LOD0.fbx"),
    ("VGR90S", "SM_VGR90S_M870/SM_VGR90S_M870_LOD0.fbx"),
    ("SVF4K",  "SM_SVF4K_M870/SM_SVF4K_M870_LOD0.fbx"),
    ("KAG45M", "SM_KAG45M_M870/SM_KAG45M_M870_LOD0.fbx"),
    ("PRX7H",  "SM_PRX7H_M870/SM_PRX7H_M870_LOD0.fbx"),
]:
    _, bvhs[k] = load_fbx_bvh(NEW_DIR / sub)

# 2. Load 103-bone SK_M870_MW19_Manny skeleton
names = PROBE["all_bones"]
idx = {n: i for i, n in enumerate(names)}
pars = [idx[PROBE["bones"][n]["parent"]] if PROBE["bones"][n]["parent"] in idx else -1 for n in names]
L_ref = [m4(PROBE["bones"][n]["l_pos"], PROBE["bones"][n]["l_rot"], PROBE["bones"][n]["l_scl"]) for n in names]
G_ref = [None] * len(names)
for i in range(len(names)):
    G_ref[i] = L_ref[i] if pars[i] < 0 else (G_ref[pars[i]] @ L_ref[i])
inv_G_ref = {n: np.linalg.inv(G_ref[idx[n]]) for n in names}

Rb_ref = G_ref[idx["WPN_bolt"]][:3, :3] / 100.0
pb_ref = G_ref[idx["WPN_bolt"]][:3, 3]
Mb_ref = np.eye(4, dtype="d"); Mb_ref[:3, :3] = Rb_ref; Mb_ref[:3, 3] = pb_ref

RestFore = G_ref[idx["hand_l"]][:3, 3] - G_ref[idx["lowerarm_l"]][:3, 3]
L_la = float(np.linalg.norm(RestFore))
L_ua = float(np.linalg.norm(G_ref[idx["lowerarm_l"]][:3, 3] - G_ref[idx["upperarm_l"]][:3, 3]))
RestFore /= L_la
PalmNeutral = (G_ref[idx["hand_l"]][:3, :3] / 100.0).T @ RestFore
print(f"MANNY ARM REACH: L_ua={L_ua:.3f}cm L_la={L_la:.3f}cm sum={L_ua+L_la:.3f}cm", flush=True)

# Compute MW19 M870 idle[0] WPN_bolt transform directly from idle.npz (independent of old V7 tracks!)
z_idle = np.load(GMOD_WORK / "Animation/Poses/idle.npz")
body0 = z_idle["actors"][0, 0].astype("d")
pump0 = z_idle["actors"][0, 1].astype("d")
G_wpn_id0 = F_FLIP @ body0 @ M_WPN_UE_M_TO_BODY_CM
M_rel_p0 = np.linalg.inv(body0) @ pump0
D_p0 = M_BODY_CM_TO_WPN_UE_M @ M_rel_p0 @ M_WPN_UE_M_TO_BODY_CM
G_bolt_id0 = G_wpn_id0 @ (D_p0 @ L_ref[idx["WPN_bolt"]])
Mb_id = np.eye(4, dtype="d"); Mb_id[:3, :3] = G_bolt_id0[:3, :3] / 100.0; Mb_id[:3, 3] = G_bolt_id0[:3, 3]
M_ref_to_id = Mb_id @ np.linalg.inv(Mb_ref)

# 3. Load ACTUAL M4_BareArmsV7 left hand mesh (exact Manny skinning weights!) + M870_Pump BVH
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
lh_verts = np.array(lh_verts, dtype="d")
lh_faces = []
for poly in me_h.polygons:
    vs = list(poly.vertices)
    if all(vi in lh_vmap for vi in vs):
        for k in range(1, len(vs) - 1):
            lh_faces.append((lh_vmap[vs[0]], lh_vmap[vs[k + 1]], lh_vmap[vs[k]]))

# Also load M870_Pump BVH from SK_M870_V7.fbx
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(M870_FBX))
pump_ob = next(o for o in bpy.data.objects if o.type == "MESH" and "pump" in o.name.lower())
Mp = np.array(pump_ob.matrix_world, dtype="d")
bm_p = bmesh.new(); bm_p.from_mesh(pump_ob.data); bmesh.ops.triangulate(bm_p, faces=list(bm_p.faces))
for v in bm_p.verts:
    pw = Mp[:3, :3] @ np.array(v.co[:], dtype="d") + Mp[:3, 3]
    v.co = Vector((pw[0] * 100.0, -pw[1] * 100.0, pw[2] * 100.0))
bvh_pump = BVHTree.FromBMesh(bm_p); bm_p.free()

# Precompute dense skinning matrix on M4_BareArmsV7 left hand
SKIN_BONES = ["hand_l", "lowerarm_twist_01_l"] + FINGER_NAMES
SB_IDX = {bn: k for k, bn in enumerate(SKIN_BONES)}
W_SKIN = np.zeros((len(lh_verts), len(SKIN_BONES)), dtype="d")
for i, ws in enumerate(lh_weights):
    wtot = 0.0
    for bn, w in ws:
        if bn in SB_IDX:
            W_SKIN[i, SB_IDX[bn]] += w
            wtot += w
    if wtot > 1e-9:
        W_SKIN[i] /= wtot
LH_V4 = np.hstack([lh_verts, np.ones((len(lh_verts), 1), dtype="d")])
DIG_MASKS = {dig: np.array([i for i, dn in enumerate(lh_dom) if dn.startswith(dig)], dtype="i")[::3]
             for dig in ("hand", "thumb", "index", "middle", "ring", "pinky")}
DIG_FACE_LISTS = {dig: [tri for tri in lh_faces if any(lh_dom[vi].startswith(dig) for vi in tri)]
                  for dig in ("hand", "thumb", "index", "middle", "ring", "pinky")}
PALM_FACES = [tri for tri in lh_faces if all(lh_dom[vi] == "hand_l" or "metacarpal" in lh_dom[vi] for vi in tri)]

# Exact Manny finger hinge axes in each finger's local bone space (verified from M4_BareArmsV7 bind pose!)
G_u = [np.eye(4, dtype="d") for _ in range(len(names))]
for i in range(len(names)):
    G_u[i][:3, :3] = G_ref[i][:3, :3] / np.maximum(np.linalg.norm(G_ref[i][:3, :3], axis=0, keepdims=True), 1e-12)
    G_u[i][:3, 3] = G_ref[i][:3, 3]

pH = G_u[idx["hand_l"]][:3, 3]; pM = G_u[idx["middle_01_l"]][:3, 3]
pI = G_u[idx["index_01_l"]][:3, 3]; pP = G_u[idx["pinky_01_l"]][:3, 3]
pex = pM - pH; pex /= np.linalg.norm(pex)
pey = pI - pP; pey -= np.dot(pey, pex) * pex; pey /= np.linalg.norm(pey)
pez = np.cross(pex, pey)

CHILD_MAP = {}
for dig in ("index", "middle", "ring", "pinky"):
    CHILD_MAP[f"{dig}_metacarpal_l"] = f"{dig}_01_l"
    CHILD_MAP[f"{dig}_01_l"] = f"{dig}_02_l"
    CHILD_MAP[f"{dig}_02_l"] = f"{dig}_03_l"
    CHILD_MAP[f"{dig}_03_l"] = None
CHILD_MAP["thumb_01_l"] = "thumb_02_l"; CHILD_MAP["thumb_02_l"] = "thumb_03_l"; CHILD_MAP["thumb_03_l"] = None

C_MANNY = {}
for bn in FINGER_NAMES:
    ch = CHILD_MAP[bn]
    ex = (G_u[idx[ch]][:3, 3] - G_u[idx[bn]][:3, 3]) if ch else (G_u[idx[bn]][:3, 3] - G_u[idx[bn.replace("_03_", "_02_")]][:3, 3])
    ex /= np.linalg.norm(ex)
    ey_ref = pez if bn.startswith("thumb_") else pey
    ey = ey_ref - np.dot(ey_ref, ex) * ex
    if np.linalg.norm(ey) < 1e-4:
        ey = pez - np.dot(pez, ex) * ex
    ey /= np.linalg.norm(ey)
    ez = np.cross(ex, ey)
    C_MANNY[bn] = np.stack([ex, ey, ez], axis=1).T @ G_u[idx[bn]][:3, :3]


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


# 4. Exact 55.022 cm Manny straight-wrist + behind-camera shoulder arm solve in MW19 M870 idle[0]!
TAN_H = math.tan(math.radians(56.0))
TAN_V = TAN_H / (16.0 / 9.0)


def solve_manny_arm_in_idle(H_pos_ref, H_rot_ref):
    """Natural 55.022 cm Manny left arm solve in MW19 M870 idle[0]:
    - Dead-straight wrist (wdev <= 6 deg along PalmNeutral!)
    - Exact L_la = 27.251 cm forearm & L_ua = 27.771 cm upperarm
    - Shoulder sits naturally BEHIND camera (Y < -2 cm, Z ~ -20..-24 cm) -> ZERO shoulder-in-lens!"""
    Mh_ref = np.eye(4, dtype="d"); Mh_ref[:3, :3] = H_rot_ref; Mh_ref[:3, 3] = H_pos_ref
    Mh_id_ue = M_ref_to_id @ Mh_ref
    h_ue = Mh_id_ue[:3, 3]
    Pn_ue = Mh_id_ue[:3, :3] @ PalmNeutral
    h_bl = np.array([h_ue[0], -h_ue[1], h_ue[2]], dtype="d")
    Pn_bl = np.array([Pn_ue[0], -Pn_ue[1], Pn_ue[2]], dtype="d")
    Pn_bl /= np.linalg.norm(Pn_bl)

    # Keep grip shoulder close to M870 idle[0] natural Manny shoulder [-17.8, +0.3, -17.1]
    # so FGripPoseLayer ClavicleShift & SwivelShift stay small and clean across fire/pump/sprint!
    u_base = np.array([-18.0, -0.8, -19.2], dtype="d")
    # Gentle downward elbow guide (never bends wrist > 6 deg!)
    low_guide = h_bl - np.array([-13.0, 21.0, -29.0], dtype="d")
    low_guide /= max(np.linalg.norm(low_guide), 1e-9)
    ang = math.acos(np.clip(float(np.dot(Pn_bl, low_guide)), -1.0, 1.0))
    if ang > 1e-4:
        ax = np.cross(Pn_bl, low_guide); ax /= np.linalg.norm(ax)
        step = min(math.radians(6.0), ang * 0.40)
        F = rot_axis(ax, math.degrees(step)) @ Pn_bl
    else:
        F = Pn_bl.copy()
    F /= np.linalg.norm(F)
    e_sol = h_bl - L_la * F
    U = e_sol - u_base
    U /= max(np.linalg.norm(U), 1e-9)
    # Keep shoulder behind camera or strictly below 112-deg frustum with 12 cm margin
    norm = math.sqrt(1.0 + TAN_V * TAN_V)
    a = np.array([0.0, TAN_V / norm, 1.0 / norm], dtype="d")
    min_dot = (float(np.dot(a, e_sol)) + 12.0 / norm) / L_ua
    if float(np.dot(a, U)) < min_dot:
        c_cl = float(np.clip(min_dot, -0.98, 0.98))
        tang = U - float(np.dot(U, a)) * a
        tn = float(np.linalg.norm(tang))
        if tn < 1e-6:
            tang = np.array([1.0, 0.0, 0.0]) - a[0] * a
            tn = float(np.linalg.norm(tang))
        U = a * c_cl + (tang / tn) * math.sqrt(max(0.0, 1.0 - c_cl * c_cl))
    # Prevent degenerate straight/overbent elbow
    flex = float(np.dot(U, F))
    if flex > 0.90 or flex < -0.70:
        side = U - F * flex
        sn = float(np.linalg.norm(side))
        side = side / sn if sn > 1e-6 else np.array([0.0, 0.0, 1.0])
        fc = float(np.clip(flex, -0.70, 0.90))
        U = F * fc + side * math.sqrt(max(0.0, 1.0 - fc * fc))
    u_sol = e_sol - L_ua * U
    wdev = math.degrees(math.acos(np.clip(float(np.dot(F, Pn_bl)), -1.0, 1.0)))
    return wdev, u_sol, e_sol, h_bl


def eval_contact(H_pos, H_rot, finger_qs, mesh_keys):
    hp, G_cur = eval_hand_skin(H_pos, H_rot, finger_qs)
    bh = BVHTree.FromPolygons(hp.tolist(), lh_faces)
    ov_p = len(set(a for a, _ in bh.overlap(bvh_pump)))
    ov_g = sum(len(set(a for a, _ in bh.overlap(bvhs[mk]))) for mk in mesh_keys)
    primary = bvhs[mesh_keys[0]]
    per = {dig: float(min(primary.find_nearest(Vector(tuple(hp[i])))[3] for i in idxs)) for dig, idxs in DIG_MASKS.items()}
    wdev, u_sol, e_sol, h_bl = solve_manny_arm_in_idle(H_pos, H_rot)
    return ov_g, ov_p, per, wdev, u_sol, e_sol, G_cur


def adjust_single_digit(finger_qs, dig, d_prox_deg, d_dist_deg=None, d_splay_deg=0.0):
    out = list(finger_qs)
    if d_dist_deg is None:
        d_dist_deg = d_prox_deg
    for i, fn in enumerate(FINGER_NAMES):
        if not fn.startswith(dig + "_"):
            continue
        ax_flex = C_MANNY[fn].T @ np.array([0.0, 1.0, 0.0])
        ax_splay = C_MANNY[fn].T @ np.array([0.0, 0.0, 1.0])
        R = q2m(out[i])
        if "_01_" in fn:
            if abs(d_splay_deg) > 1e-4:
                R = R @ rot_axis(ax_splay, d_splay_deg)
            if abs(d_prox_deg) > 1e-4:
                R = R @ rot_axis(ax_flex, d_prox_deg * 0.65)
        elif "_02_" in fn and abs(d_dist_deg) > 1e-4:
            R = R @ rot_axis(ax_flex, d_dist_deg * 0.90)
        elif "_03_" in fn and abs(d_dist_deg) > 1e-4:
            R = R @ rot_axis(ax_flex, d_dist_deg * 0.75)
        out[i] = m2q(R)
    return out


def polish_each_digit_to_zero_clip(H_pos, H_rot, finger_qs, mesh_keys, max_flex_deg=20.0):
    cur_fq = list(finger_qs)
    primary = bvhs[mesh_keys[0]]
    for dig in ("thumb", "index", "middle", "ring", "pinky"):
        faces_d = DIG_FACE_LISTS[dig]
        idxs_d = DIG_MASKS[dig]
        best_d = None
        splay_opts = (-22.0, -15.0, -8.0, 0.0, 8.0, 15.0, 22.0) if dig == "thumb" else ((-6.0, 0.0, 6.0) if dig == "index" else (0.0,))
        for sp in splay_opts:
            for dp in np.linspace(-max_flex_deg, max_flex_deg, 15):
                for dd in (dp, dp * 0.5, dp + 10.0, dp - 10.0):
                    cand_fq = adjust_single_digit(cur_fq, dig, float(dp), float(dd), float(sp))
                    hp, _ = eval_hand_skin(H_pos, H_rot, cand_fq)
                    bh_d = BVHTree.FromPolygons(hp.tolist(), faces_d)
                    ov_p = len(set(a for a, _ in bh_d.overlap(bvh_pump)))
                    ov_g = sum(len(set(a for a, _ in bh_d.overlap(bvhs[mk]))) for mk in mesh_keys)
                    d_min = float(min(primary.find_nearest(Vector(tuple(hp[i])))[3] for i in idxs_d))
                    sc = (ov_p * 20 + ov_g, abs(d_min - 0.07) * 35.0 + (abs(dp) + abs(dd)) * 0.05 + abs(sp) * 0.12)
                    if best_d is None or sc < best_d[0]:
                        best_d = (sc, cand_fq, dp, dd, sp)
        _, _, bdp, bdd, bsp = best_d
        for d_off in (-2.5, -1.0, 0.0, 1.0, 2.5):
            for dd_off in (-2.5, -1.0, 0.0, 1.0, 2.5):
                cand_fq = adjust_single_digit(cur_fq, dig, float(bdp + d_off), float(bdd + dd_off), float(bsp))
                hp, _ = eval_hand_skin(H_pos, H_rot, cand_fq)
                bh_d = BVHTree.FromPolygons(hp.tolist(), faces_d)
                ov_p = len(set(a for a, _ in bh_d.overlap(bvh_pump)))
                ov_g = sum(len(set(a for a, _ in bh_d.overlap(bvhs[mk]))) for mk in mesh_keys)
                d_min = float(min(primary.find_nearest(Vector(tuple(hp[i])))[3] for i in idxs_d))
                sc = (ov_p * 20 + ov_g, abs(d_min - 0.06) * 35.0 + (abs(bdp + d_off) + abs(bdd + dd_off)) * 0.05 + abs(bsp) * 0.12)
                if sc < best_d[0]:
                    best_d = (sc, cand_fq, bdp + d_off, bdd + dd_off, bsp)
        cur_fq = best_d[1]
    return cur_fq


def polish_pose(label, p0, R0, fq0, mesh_keys, pivot, d_range=(-1.2, 1.2), rot_range=(-5.0, 5.0), max_digit_flex=24.0, d_palm_tgt=0.10):
    og0, op0, per0, wd0, u0, e0, _ = eval_contact(p0, R0, fq0, mesh_keys)
    print(f"\n[{label}] DIRECT MANNY TRANSFER: ov_g={og0:3d} ov_p={op0:3d} wdev={wd0:4.1f}deg | "
          f"d(cm) palm={per0['hand']:.2f} th={per0['thumb']:.2f} idx={per0['index']:.2f} mid={per0['middle']:.2f} rng={per0['ring']:.2f} pnk={per0['pinky']:.2f}", flush=True)

    primary = bvhs[mesh_keys[0]]
    idxs_palm = DIG_MASKS["hand"]
    best_p = None
    step1 = (d_range[1] - d_range[0]) / 6.0
    grid1 = [d_range[0] + k * step1 for k in range(7)]
    for dx in grid1:
        for dy in grid1:
            for dz in grid1:
                dp = np.array([dx, dy, dz])
                pc = p0 + dp
                hp, _ = eval_hand_skin(pc, R0, fq0)
                bh_p = BVHTree.FromPolygons(hp.tolist(), PALM_FACES)
                ov_p_p = len(set(a for a, _ in bh_p.overlap(bvh_pump)))
                ov_p_g = sum(len(set(a for a, _ in bh_p.overlap(bvhs[mk]))) for mk in mesh_keys)
                d_palm = float(min(primary.find_nearest(Vector(tuple(hp[i])))[3] for i in idxs_palm))
                bh_all = BVHTree.FromPolygons(hp.tolist(), lh_faces)
                ov_all_p = len(set(a for a, _ in bh_all.overlap(bvh_pump)))
                ov_all_g = sum(len(set(a for a, _ in bh_all.overlap(bvhs[mk]))) for mk in mesh_keys)
                sc = (ov_p_p * 50 + ov_p_g * 10 + ov_all_p * 5, ov_all_g * 0.012 + abs(d_palm - d_palm_tgt) * 14.0 + np.linalg.norm(dp) * 1.2)
                if best_p is None or sc < best_p[0]:
                    best_p = (sc, pc, R0, ov_p_g, ov_all_g, d_palm)

    _, bp, bR, opalm, oall, dpl = best_p
    print(f"  PALM SEAT: dp={np.round(bp-p0,2).tolist()} ov_palm={opalm} ov_all={oall} d_palm={dpl:.2f}cm", flush=True)

    angs = (rot_range[0], 0.0, rot_range[1])
    for yaw in angs:
        for pit in angs:
            for rol in angs:
                if yaw == 0.0 and pit == 0.0 and rol == 0.0:
                    continue
                dR = rot_axis([0, 0, 1], yaw) @ rot_axis([1, 0, 0], pit) @ rot_axis([0, 1, 0], rol)
                Rc = dR @ R0
                pr = pivot + dR @ (bp - pivot)
                hp, _ = eval_hand_skin(pr, Rc, fq0)
                bh_p = BVHTree.FromPolygons(hp.tolist(), PALM_FACES)
                ov_p_p = len(set(a for a, _ in bh_p.overlap(bvh_pump)))
                ov_p_g = sum(len(set(a for a, _ in bh_p.overlap(bvhs[mk]))) for mk in mesh_keys)
                d_palm = float(min(primary.find_nearest(Vector(tuple(hp[i])))[3] for i in idxs_palm))
                bh_all = BVHTree.FromPolygons(hp.tolist(), lh_faces)
                ov_all_p = len(set(a for a, _ in bh_all.overlap(bvh_pump)))
                ov_all_g = sum(len(set(a for a, _ in bh_all.overlap(bvhs[mk]))) for mk in mesh_keys)
                sc = (ov_p_p * 50 + ov_p_g * 10 + ov_all_p * 5, ov_all_g * 0.012 + abs(d_palm - d_palm_tgt) * 14.0 + np.linalg.norm(pr - p0) * 1.2 + (abs(yaw)+abs(pit)+abs(rol))*0.05)
                if sc < best_p[0]:
                    best_p = (sc, pr, Rc, ov_p_g, ov_all_g, d_palm)

    _, bp, bR, _, _, _ = best_p
    bfq = polish_each_digit_to_zero_clip(bp, bR, fq0, mesh_keys, max_flex_deg=max_digit_flex)
    og, op, per, wd, bu, be, _ = eval_contact(bp, bR, bfq, mesh_keys)

    if og > 0 or op > 0:
        best_n = ((op * 20 + og, per["hand"]), bp, bfq)
        for dx in (-0.60, -0.30, 0.0, 0.30, 0.60):
            for dy in (-0.60, -0.30, 0.0, 0.30, 0.60):
                for dz in (-0.60, -0.30, 0.0, 0.30, 0.60):
                    pc = bp + np.array([dx, dy, dz])
                    og2, op2, per2, _, _, _, _ = eval_contact(pc, bR, bfq, mesh_keys)
                    sc2 = (op2 * 20 + og2, abs(per2["hand"] - d_palm_tgt) + max(per2["index"], per2["middle"], per2["ring"], per2["pinky"]))
                    if sc2 < best_n[0]:
                        best_n = (sc2, pc, bfq)
        bp = best_n[1]
        bfq = polish_each_digit_to_zero_clip(bp, bR, bfq, mesh_keys, max_flex_deg=24.0)
        og, op, per, wd, bu, be, _ = eval_contact(bp, bR, bfq, mesh_keys)

    print(f"  FINAL [{label}]: ov_g={og:3d} ov_p={op:3d} wdev={wd:4.1f}deg u_bl={np.round(bu,1).tolist()} e_bl={np.round(be,1).tolist()} | "
          f"d(cm) palm={per['hand']:.2f} th={per['thumb']:.2f} idx={per['index']:.2f} mid={per['middle']:.2f} rng={per['ring']:.2f} pnk={per['pinky']:.2f}", flush=True)
    return bp, bR, bfq, og, op, per, wd, bu, be


# Exact M4 grip-mount frame -> M870 bind space rigid transfer (DIRECT 1:1 Manny skeleton!)
g0 = APPR["m4_grips"]["vertical"]
rear_p = np.array(g0["ref_bones"]["WPN_RearSight"]["g_pos"], dtype="d")
rear_R = q2m(g0["ref_bones"]["WPN_RearSight"]["g_rot"])
front_p = np.array(g0["ref_bones"]["WPN_FrontSight"]["g_pos"], dtype="d")
fwd = front_p - rear_p; fwd /= np.linalg.norm(fwd)
up = rear_R[:, 2]
ny = np.cross(up, fwd); ny /= np.linalg.norm(ny)
nz = np.cross(fwd, ny); nz /= np.linalg.norm(nz)
M_m4_mnt = np.eye(4, dtype="d"); M_m4_mnt[:3, :3] = np.column_stack([fwd, ny, nz]); M_m4_mnt[:3, 3] = rear_p + fwd * 27.0 - up * 8.05
R_M4GRIP_TO_M870 = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]], dtype="d")


def direct_m4_manny_transfer(fam, m870_grip_origin):
    """Direct 1:1 Manny->Manny transfer: ZERO bone-axis translation!
    Copies exact approved M4 hand_l transform in grip space + exact 19 Manny finger local quaternions!"""
    g = APPR["m4_grips"][fam]
    rw_ref = unit_m4(g["ref_bones"]["WPN_root"]["g_pos"], g["ref_bones"]["WPN_root"]["g_rot"])
    rw_pos = unit_m4(g["pose"]["WPN_root"]["g_pos"], g["pose"]["WPN_root"]["g_rot"])
    M_m4_to_grip = np.linalg.inv(M_m4_mnt) @ rw_ref @ np.linalg.inv(rw_pos)
    M_grip_to_m870 = np.eye(4, dtype="d")
    M_grip_to_m870[:3, :3] = R_M4GRIP_TO_M870
    M_grip_to_m870[:3, 3] = np.array(m870_grip_origin, dtype="d")
    M_total = M_grip_to_m870 @ M_m4_to_grip
    Gh_m4 = unit_m4(g["pose"]["hand_l"]["g_pos"], g["pose"]["hand_l"]["g_rot"])
    Gh_m870 = M_total @ Gh_m4
    fqs = [np.array(g["pose"][fn]["l_rot"], dtype="d") for fn in FINGER_NAMES]
    return Gh_m870[:3, 3], Gh_m870[:3, :3], fqs


results = {}

# 1) ANGLED (SM_HRX8M_M870 Compact): Exact approved M4 Manny Route0[0] 4-finger-through-ring pose!
#    Wait: verify Route0[0] frame on M870! In ResonanceData.inl, every station stores (Origin, Axes) mapping
#    the grip-local frame to the host bone (WPN_bolt on M870), and Route0[0] is authored on M4 Manny in that exact grip-local frame!
rd = (PRJ / "Source/FPSGAME/Weapons/ResonanceData.inl").read_text(encoding="utf8")
block = rd[rd.find("Route0[]"):rd.find("Route0[]") + 2200]
fnums = [float(x) for x in re.findall(r"-?(?:\d+\.\d*|\.\d+|\d+)(?=f)", block)]
P_r0 = np.array(fnums[0:3], dtype="d"); Q_r0 = np.array(fnums[3:7], dtype="d")
F_r0 = [np.array(fnums[7 + 4*k : 11 + 4*k], dtype="d") for k in range(19)]
axes_m870 = q2m([0.70713963, 0.00027814, -0.00027795, 0.70707382])
origin_m870 = np.array([-0.30242057, 4.83727589, -0.92237690], dtype="d")
p_ang0 = (pb_ref + Rb_ref @ origin_m870) + (Rb_ref @ axes_m870) @ P_r0 + np.array([1.02, -2.53, 0.09])
R_ang0 = (Rb_ref @ axes_m870) @ q2m(Q_r0)
bp, bR, bfq, og, op, per, wd, bu, be = polish_pose(
    "angled_HRX8M_MannyRoute0", p_ang0, R_ang0, F_r0, ["HRX8M"],
    pivot=np.array([0.0, -21.0, -85.0]), d_range=(-0.60, 0.60), rot_range=(-3.0, 3.0),
    max_digit_flex=20.0, d_palm_tgt=2.0
)
_, G_ang_chk = eval_hand_skin(bp, bR, bfq)
print("  RING-HOLE VERIFY (NEW hole Y at Z=-84.5 is [-25.98, -20.20]):", flush=True)
for fn in ("index_02_l", "middle_02_l", "ring_02_l", "pinky_02_l", "thumb_03_l"):
    print(f"    {fn:12s}: {np.round(G_ang_chk[fn][:3, 3], 2).tolist()}", flush=True)
results["angled"] = (bp, bR, bfq, og, op, per, wd, bu, be, "M4_Manny_Route0_4FingerThroughRing")

# 2) VERTICAL (SM_VGR90S_M870 + SM_SVF4K_M870): Exact approved M4 Manny vertical!
p_v0, R_v0, F_v0 = direct_m4_manny_transfer("vertical", [0.0, -21.30, -79.25])
bp, bR, bfq, og, op, per, wd, bu, be = polish_pose(
    "vertical_VGR90S_SVF4K_Manny", p_v0, R_v0, F_v0, ["VGR90S", "SVF4K"],
    pivot=np.array([0.0, -21.30, -84.0]), d_range=(-2.40, 2.00), rot_range=(-5.0, 5.0),
    max_digit_flex=30.0
)
results["vertical"] = (bp, bR, bfq, og, op, per, wd, bu, be, "M4_Manny_Approved_Vertical")

# 3) CANTED (SM_KAG45M_M870): Exact approved M4 Manny canted!
p_c0, R_c0, F_c0 = direct_m4_manny_transfer("canted", [0.0, -21.30, -78.77])
bp, bR, bfq, og, op, per, wd, bu, be = polish_pose(
    "canted_KAG45M_Manny", p_c0, R_c0, F_c0, ["KAG45M"],
    pivot=np.array([-2.6, -21.30, -83.0]), d_range=(-2.40, 2.00), rot_range=(-5.0, 5.0),
    max_digit_flex=26.0
)
results["canted"] = (bp, bR, bfq, og, op, per, wd, bu, be, "M4_Manny_Approved_Canted")

# 4) PRISM (SM_PRX7H_M870): Exact approved M4 Manny prism!
p_p0, R_p0, F_p0 = direct_m4_manny_transfer("prism", [0.0, -21.30, -78.70])
bp, bR, bfq, og, op, per, wd, bu, be = polish_pose(
    "prism_PRX7H_Manny", p_p0, R_p0, F_p0, ["PRX7H"],
    pivot=np.array([0.0, -21.30, -82.5]), d_range=(-1.80, 1.80), rot_range=(-6.0, 6.0),
    max_digit_flex=32.0
)
results["prism"] = (bp, bR, bfq, og, op, per, wd, bu, be, "M4_Manny_Approved_Prism")

out = {}
for fam, (bp, bR, bfq, og, op, per, wd, bu, be, src_tag) in results.items():
    Mh = np.eye(4, dtype="d"); Mh[:3, :3] = bR; Mh[:3, 3] = bp
    H_in_bolt = np.linalg.inv(Mb_ref) @ Mh
    out[fam] = dict(
        source=src_tag,
        H_in_bolt_ue_unit=H_in_bolt.tolist(),
        finger_local_quats_xyzw={fn: fq.tolist() for fn, fq in zip(FINGER_NAMES, bfq)},
        u_sol_bl=[round(float(x), 3) for x in bu],
        e_sol_bl=[round(float(x), 3) for x in be],
        audit=dict(
            ov_grip=int(og),
            ov_pump=int(op),
            wrist_dev_deg=round(float(wd), 2),
            min_dist_cm={k: round(float(v), 4) for k, v in per.items()},
        ),
    )

out_path = MB / "m870_all4_grips_manny.json"
out_path.write_text(json.dumps(out, indent=2), encoding="utf8")
print("\nSAVED_ALL4_M870_GRIPS_MANNY ->", out_path, flush=True)
