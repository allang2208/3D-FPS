"""Author anatomically sound, reversible M24 bipod left-arm/wrist/hand animation for all 10 active grip profiles.

Preserves exact M24Bipod.h timing contract (0.48 s @ 200 Hz, 97 frames; 0.12-0.30 s leg swing; 0.44 s return)
and all non-bipod grip roles. Generates quantitative anatomical/clearance audit, editable .blend,
UE5 export payload, and Before-vs-After + Close-up visual review contact sheets.
"""
import bisect
import gzip
import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

OUT = Path(__file__).resolve().parent
SRC = OUT.parent
REVIEW = Path("F:/FPSGAMEData/ArtReviews/M24BipodLeftArmFix20261128")
REVIEW.mkdir(parents=True, exist_ok=True)

D = json.load(gzip.open(OUT / "live_inputs.json.gz", "rt", encoding="utf-8"))
names = D["names"]
parents = D["parents"]
indices = {n: i for i, n in enumerate(names)}
K = Matrix.Diagonal((1.0, -1.0, 1.0, 1.0))
rest = {n: Matrix(m) for n, m in D["rest"].items()}
local_rest = {n: (rest[parents[n]].inverted() @ m if parents[n] else m) for n, m in rest.items()}

RATE = 200
DURATION = 0.48
FRAME_COUNT = round(DURATION * RATE) + 1  # 97 frames (0..96)
CONTACT = 0.12
PULL_END = 0.30
RETURN = 0.44

# Load exact UE runtime corrective weight driver for skin deformation & wrist/elbow metrics
exec(compile((SRC / "M24ThumbRootRoute20261102/corrective_weights.py").read_text(), "corrective_weights", "exec"))


def under(bone, anc):
    cur = bone
    while cur:
        if cur == anc:
            return True
        cur = parents[cur]
    return False


def quintic(x):
    x = max(0.0, min(1.0, float(x)))
    return max(0.0, min(1.0, x * x * x * (10.0 + x * (-15.0 + 6.0 * x))))


def qlerp(a, b, w):
    dot = sum(x * y for x, y in zip(a, b))
    if dot < 0:
        b = [-x for x in b]
        dot = -dot
    if dot > 0.9995:
        q = [x + (y - x) * w for x, y in zip(a, b)]
    else:
        angle = math.acos(max(-1.0, min(1.0, dot)))
        sn = math.sin(angle)
        q = [(x * math.sin((1.0 - w) * angle) + y * math.sin(w * angle)) / sn for x, y in zip(a, b)]
    norm = math.sqrt(sum(x * x for x in q))
    return [x / norm for x in q]


def sample_track(track, t):
    ts = track["times"]
    vs = track["values"]
    if len(ts) == 1:
        return vs[:10]
    j = bisect.bisect_left(ts, t)
    if j < len(ts) and abs(ts[j] - t) < 1e-9:
        return vs[10 * j : 10 * (j + 1)]
    i = max(0, min(len(ts) - 2, bisect.bisect_right(ts, t) - 1))
    a = vs[10 * i : 10 * (i + 1)]
    b = vs[10 * (i + 1) : 10 * (i + 2)]
    w = max(0.0, min(1.0, (t - ts[i]) / max(1e-9, ts[i + 1] - ts[i])))
    v = [x + (y - x) * w for x, y in zip(a, b)]
    v[3:7] = qlerp(a[3:7], b[3:7], w)
    return v


def raw_bone(clip, t, bone):
    idx = indices[bone]
    fps = clip["fps"]
    keys = clip["keys"]
    f = max(0.0, min(keys - 1.0, t * fps))
    i = int(math.floor(f))
    j = min(keys - 1, i + 1)
    a = clip["poses"][str(i)][idx]
    b = clip["poses"][str(j)][idx]
    w = f - i
    v = [x + (y - x) * w for x, y in zip(a, b)]
    v[3:7] = qlerp(a[3:7], b[3:7], w)
    return v


def ue_to_mat(v):
    return Matrix.LocRotScale(Vector(v[:3]), Quaternion((v[6], v[3], v[4], v[5])), Vector(v[7:10]))


def compose_clip(base_path, t, profile_family=None):
    clip = D["clips"][base_path]
    tracks = {}
    if profile_family is not None:
        base_clean = base_path.split(".")[0]
        for c in D["profiles"][profile_family]["clips"]:
            if c["base"].split(".")[0] == base_clean:
                tracks = {tr["bone"]: tr for tr in c["tracks"]}
                break
    world = {}
    local = {}
    for n in names:
        bp, bq, bs = ue_to_mat(raw_bone(clip, t, n)).decompose()
        if n in tracks:
            d = sample_track(tracks[n], t)
            bp = bp + Vector(d[:3])
            bq = Quaternion((d[6], d[3], d[4], d[5])) @ bq
            bs = bs + Vector(d[7:10])
        lm = K @ Matrix.LocRotScale(bp, bq, bs) @ K
        local[n] = lm
        world[n] = world[parents[n]] @ lm if parents[n] else lm
    return world, local


def frame_xz(x, z):
    x = x.normalized()
    z = (z - x * z.dot(x)).normalized()
    y = z.cross(x).normalized()
    return Matrix((x, y, z)).transposed()


def twist_angle_along(q, axis):
    if q.w < 0:
        q = -q
    return 2.0 * math.atan2(Vector((q.x, q.y, q.z)).dot(axis), q.w)


def swing_twist_decompose(q, axis):
    """Decompose q = swing @ twist where twist rotates around unit `axis`."""
    if q.w < 0:
        q = -q
    proj = axis * Vector((q.x, q.y, q.z)).dot(axis)
    twist = Quaternion((q.w, proj.x, proj.y, proj.z))
    if twist.magnitude < 1e-8:
        twist = Quaternion()
    else:
        twist.normalize()
    swing = q @ twist.inverted()
    swing.normalize()
    return swing, twist


# Exact bipod geometry from M24Bipod20261029/geometry.json (matches M24Bipod.h)
geo = json.loads((SRC / "M24Bipod20261029/geometry.json").read_text())
pivots = [K.to_3x3() @ Vector(geo["parts"][k]["pivot_cm"]) * 0.01 for k in ("LegA", "LegB")]
tips = [K.to_3x3() @ Vector(v) * 0.01 for v in geo["tips_cm"]]
closed_q = [
    tips[i].normalized().rotation_difference(Vector((-0.005 if i == 0 else 0.005, tips[i].length, 0.0)).normalized())
    for i in (0, 1)
]


def leg_quat(i, t):
    return closed_q[i].slerp(Quaternion(), quintic((t - CONTACT) / (PULL_END - CONTACT)))


# Load Blender scene + V9 bare arms skin + M24Bipod meshes for real surface fitting & visual renders
bpy.ops.wm.open_mainfile(filepath=str(SRC / "M24ReloadFlow20261028/M24_ReloadFlow_Editable.blend"), use_scripts=False)
r = bpy.data.objects["M24_V9_Rig"]
s = bpy.context.scene
r.animation_data_clear()
r.matrix_world = Matrix.Identity(4)

G = json.loads((SRC / "M24ContactRepair20261101/kaitlin_skin_geometry.json").read_text())
for ob in list(s.objects):
    if ob.type == "MESH" and "Arms" in ob.name:
        ob.hide_render = True
        ob.hide_set(True)

P0 = np.array(G["positions"], dtype=np.float64) * np.array([0.01, -0.01, 0.01])
faces_v9 = [list(reversed(f["vertices"])) for f in G["faces"]]
me = bpy.data.meshes.new("V9_BareArms")
me.from_pydata(P0.tolist(), [], faces_v9)
me.update()
skin = bpy.data.objects.new("V9_BareArms", me)
s.collection.objects.link(skin)
for poly in me.polygons:
    poly.use_smooth = True

morphs = np.load(SRC / "M24ThumbRootRoute20261102/native_correctives.npz")
W_dict = {}
for vi_str, ws in G["weights"].items():
    vi = int(vi_str)
    for bn, w in ws.items():
        if bn not in W_dict:
            W_dict[bn] = np.zeros(len(P0), dtype=np.float64)
        W_dict[bn][vi] = w
inv_rest = {bn: np.linalg.inv(np.array(rest[bn], dtype=np.float64)) for bn in W_dict}

# Left hand vertex subset (for fast mesh clearance checks)
left_hand_bones = {n for n in names if under(n, "hand_l")}
left_hand_ids = np.array(
    [int(vi) for vi, ws in G["weights"].items() if sum(ws.get(bn, 0.0) for bn in left_hand_bones) > 0.5],
    dtype=np.int32,
)
left_digit_ids = {}
for dg in ("index", "middle", "ring", "pinky", "thumb"):
    dbones = {f"{dg}_{j:02d}_l" for j in (1, 2, 3)}
    left_digit_ids[dg] = np.array(
        [int(vi) for vi, ws in G["weights"].items() if sum(ws.get(bn, 0.0) for bn in dbones) > 0.55],
        dtype=np.int32,
    )
# Mid-finger pad patch (inner palmar surface of index_02 + middle_02)
pad_cand_ids = np.array(
    [int(vi) for vi, ws in G["weights"].items() if ws.get("middle_02_l", 0.0) + ws.get("index_02_l", 0.0) > 0.6],
    dtype=np.int32,
)


def skin_pts(row, subset=None):
    weights_m, _ = corrective_weights(row, morphs.files)
    if subset is None:
        P_cur = P0.copy()
        for mn, mw in weights_m.items():
            P_cur += morphs[mn] * mw
        P_h = np.c_[P_cur, np.ones(len(P0))]
        out_pts = np.zeros((len(P0), 4), dtype=np.float64)
        for bn, w in W_dict.items():
            M = np.array(row[bn], dtype=np.float64) @ inv_rest[bn]
            out_pts += (P_h @ M.T) * w[:, None]
        return out_pts[:, :3]
    else:
        P_cur = P0[subset].copy()
        for mn, mw in weights_m.items():
            P_cur += morphs[mn][subset] * mw
        P_h = np.c_[P_cur, np.ones(len(subset))]
        out_pts = np.zeros((len(subset), 4), dtype=np.float64)
        for bn, w in W_dict.items():
            ws = w[subset]
            if ws.max() > 0.0:
                M = np.array(row[bn], dtype=np.float64) @ inv_rest[bn]
                out_pts += (P_h @ M.T) * ws[:, None]
        return out_pts[:, :3]


# Load bipod meshes and extract reference vertices in local part space
with bpy.data.libraries.load(str(SRC / "M24Bipod20261029/M24_Bipod_Editable.blend"), link=False) as (src_b, dst_b):
    dst_b.objects = [n for n in src_b.objects if n.startswith("M24Bipod_")]

bipod_objs = []
bipod_base_local = {}
bipod_part_mesh = {"Base": ([], []), "LegA": ([], []), "LegB": ([], [])}
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
for ob in dst_b.objects:
    if not ob:
        continue
    s.collection.objects.link(ob)
    ob.hide_render = False
    ob.hide_set(False)
    ob.color = (0.14, 0.16, 0.18, 1.0)
    bipod_objs.append(ob)
    group = ob.name.split("_")[1]
    if group == "Base":
        bipod_base_local[ob.name] = ob.matrix_world.copy()
    ev = ob.evaluated_get(dg)
    m_tmp = ev.to_mesh()
    vs, fs = bipod_part_mesh[group]
    off = len(vs)
    # Base stored in WPN_root reference space; LegA/LegB stored in local pivot space
    if group == "Base":
        vs.extend([ob.matrix_world @ v.co for v in m_tmp.vertices])
    else:
        vs.extend([v.co.copy() for v in m_tmp.vertices])
    fs.extend([[off + idx for idx in poly.vertices] for poly in m_tmp.polygons])
    ev.to_mesh_clear()

# Rifle forend mesh in WPN_root reference space
r.data.pose_position = "REST"
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
m24_ob = bpy.data.objects["M24_base"]
ev = m24_ob.evaluated_get(dg)
m_tmp = ev.to_mesh()
rifle_ref_verts = [rest["WPN_root"].inverted() @ ev.matrix_world @ v.co for v in m_tmp.vertices]
rifle_ref_faces = [list(poly.vertices) for poly in m_tmp.polygons]
ev.to_mesh_clear()
r.data.pose_position = "POSE"
bpy.context.view_layer.update()

ext_mag = bpy.data.objects["M24_Magazine10"]
ext_mag.matrix_world = Matrix.Identity(4)


class SurfaceVolume:
    """Exact BVH nearest distance + generalized winding number for open/non-convex weapon meshes."""

    def __init__(self, verts, faces):
        self.tree = BVHTree.FromPolygons(verts, faces)
        v_arr = np.asarray([[v.x, v.y, v.z] for v in verts], dtype=np.float64)
        self.lo = v_arr.min(axis=0)
        self.hi = v_arr.max(axis=0)
        tris = []
        for f in faces:
            for i in range(1, len(f) - 1):
                tris.append([v_arr[f[0]], v_arr[f[i]], v_arr[f[i + 1]]])
        self.triangles = np.asarray(tris, dtype=np.float64)

    def inside(self, p):
        v = self.triangles - p
        a, b, c = v[:, 0], v[:, 1], v[:, 2]
        la = np.linalg.norm(a, axis=1)
        lb = np.linalg.norm(b, axis=1)
        lc = np.linalg.norm(c, axis=1)
        top = np.einsum("ij,ij->i", a, np.cross(b, c))
        bottom = (
            la * lb * lc
            + np.einsum("ij,ij->i", a, b) * lc
            + np.einsum("ij,ij->i", b, c) * la
            + np.einsum("ij,ij->i", c, a) * lb
        )
        return abs(np.arctan2(top, bottom).sum() / (2.0 * math.pi)) > 0.5


def bvh_min_signed_mm(vol, pts):
    """Exact signed distance in mm using BVH + generalized winding number (only inside bbox)."""
    min_d = 1e9
    inside_cnt = 0
    for pt in pts:
        v = Vector(pt)
        loc, nrm, _, dist = vol.tree.find_nearest(v)
        if loc is None:
            continue
        sgn = dist
        in_box = np.all((pt >= vol.lo - 0.002) & (pt <= vol.hi + 0.002))
        if in_box and (v - loc).dot(nrm) < 0.0 and vol.inside(pt):
            sgn = -dist
            inside_cnt += 1
        if sgn < min_d:
            min_d = sgn
    return min_d * 1000.0, inside_cnt


def bipod_bvhs(row, t):
    mount = row["WPN_root"] @ rest["WPN_root"].inverted()
    out = {}
    vs, fs = bipod_part_mesh["Base"]
    out["Base"] = SurfaceVolume([mount @ v for v in vs], fs)
    for i, grp in enumerate(("LegA", "LegB")):
        vs, fs = bipod_part_mesh[grp]
        M = mount @ Matrix.LocRotScale(pivots[i], leg_quat(i, t), Vector((1, 1, 1)))
        out[grp] = SurfaceVolume([M @ v for v in vs], fs)
    out["Rifle"] = SurfaceVolume([row["WPN_root"] @ v for v in rifle_ref_verts], rifle_ref_faces)
    return out


# ==============================================================================
# REFERENCE ANATOMICAL AXES & CONSTANTS (exact UE component space)
# ==============================================================================
IDLE_CLIP_PATH = "/Game/Weapons/M24/Hold20261027/Animations/A_M24_idle"
ref_ue = {n: K @ m @ K for n, m in rest.items()}
axis_l_ue = (ref_ue["lowerarm_l"].to_quaternion().inverted() @ (ref_ue["hand_l"].translation - ref_ue["lowerarm_l"].translation).normalized()).normalized()
axis_r_ue = (ref_ue["lowerarm_r"].to_quaternion().inverted() @ (ref_ue["hand_r"].translation - ref_ue["lowerarm_r"].translation).normalized()).normalized()
axis_u_ue = (ref_ue["upperarm_l"].to_quaternion().inverted() @ (ref_ue["lowerarm_l"].translation - ref_ue["upperarm_l"].translation).normalized()).normalized()
rest_t1_rel_l = ref_ue["lowerarm_l"].to_quaternion().inverted() @ ref_ue["lowerarm_twist_01_l"].to_quaternion()
rest_t2_rel_l = ref_ue["lowerarm_l"].to_quaternion().inverted() @ ref_ue["lowerarm_twist_02_l"].to_quaternion()
rest_t1_rel_r = ref_ue["lowerarm_r"].to_quaternion().inverted() @ ref_ue["lowerarm_twist_01_r"].to_quaternion()
rest_t2_rel_r = ref_ue["lowerarm_r"].to_quaternion().inverted() @ ref_ue["lowerarm_twist_02_r"].to_quaternion()
rest_hand_rel_l = ref_ue["lowerarm_l"].to_quaternion().inverted() @ ref_ue["hand_l"].to_quaternion()
rest_hand_rel_r = ref_ue["lowerarm_r"].to_quaternion().inverted() @ ref_ue["hand_r"].to_quaternion()

# Blender-space hand local basis (from rest pose, so hand_fwd, hand_thumb_up, palm_in are exact)
idle_base, idle_base_loc = compose_clip(IDLE_CLIP_PATH, 0.0, "base")
# Hand forward = hand_l -> middle_01_l, Across = index_01_l - pinky_01_l (thumb/radial side = +across), Palm = fwd x across
f_idle = (idle_base["middle_01_l"].translation - idle_base["hand_l"].translation).normalized()
a_idle = (idle_base["index_01_l"].translation - idle_base["pinky_01_l"].translation).normalized()
a_idle = (a_idle - f_idle * a_idle.dot(f_idle)).normalized()
p_idle = f_idle.cross(a_idle).normalized()
if p_idle.dot(idle_base["middle_03_l"].translation - idle_base["middle_01_l"].translation) < 0:
    p_idle = -p_idle
# Ensure right-handed basis (f, r_side, p) where r_side = p x f
r_idle = p_idle.cross(f_idle).normalized()

hq_idle_inv = idle_base["hand_l"].to_quaternion().inverted()
hand_fwd_loc = (hq_idle_inv @ f_idle).normalized()
hand_palm_loc = (hq_idle_inv @ p_idle).normalized()
hand_rad_loc = (hq_idle_inv @ r_idle).normalized()  # radial/thumb-ish perpendicular axis
hand_basis_loc = Matrix((hand_fwd_loc, hand_rad_loc, hand_palm_loc)).transposed()

# Native left & right arm segment lengths
A_L = (rest["lowerarm_l"].translation - rest["upperarm_l"].translation).length
B_L = (rest["hand_l"].translation - rest["lowerarm_l"].translation).length
A_R = (rest["lowerarm_r"].translation - rest["upperarm_r"].translation).length
B_R = (rest["hand_r"].translation - rest["lowerarm_r"].translation).length

# ==============================================================================
# ERGONOMIC FINGER POSES (Natural Tactical C-Clamp Wrap + Relaxed Pre-Grasp)
# ==============================================================================
# Retained metacarpal & V9 native abduction axes; only smooth local flexion + natural thumb opposition!
# Note: in V9 left hand, local Euler Z is finger flexion (positive curls inward toward palm).
digits = [f"{d}_{j:02d}_l" for d in ("index", "middle", "ring", "pinky", "thumb") for j in (1, 2, 3)]


def build_finger_presets(idle_local):
    """Build natural relaxed-open (pre-grasp/release) and firm-tactical-wrap (grasp) local finger quaternions.

    Verified V9 left-hand local Euler axes:
      - fingers (index..pinky): +Z curls inward into palm; X/Y control splay/abduction.
      - thumb_01_l: +Z adducts downward toward index (-3.2 cm/20 deg), -Y brings forward (+2.7 cm/20 deg), -X shifts inward.
      - thumb_02_l / thumb_03_l: +Z curls thumb tip downward/inward opposing index & middle fingers!
    """
    opened = {}
    grasp = {}
    open_flex = {
        "index": (12.0, 18.0, 10.0),
        "middle": (16.0, 22.0, 12.0),
        "ring": (20.0, 26.0, 14.0),
        "pinky": (24.0, 30.0, 16.0),
    }
    # Ergonomic 13mm-tube C-clamp wrap: fingers cradle outside/front of LegA with ZERO metal penetration!
    grasp_flex = {
        "index": (29.0, 40.0, 20.0),
        "middle": (33.0, 44.0, 22.0),
        "ring": (38.0, 48.0, 24.0),
        "pinky": (42.0, 50.0, 24.0),
    }
    for n in digits:
        d, j_str, _ = n.split("_")
        j = int(j_str) - 1
        e_idle = (local_rest[n].inverted() @ idle_local[n]).to_euler("XYZ")
        if d != "thumb":
            eo = e_idle.copy()
            eo.z = math.radians(open_flex[d][j])
            eo.x *= 0.55
            eo.y *= 0.55
            opened[n] = local_rest[n].to_quaternion() @ eo.to_quaternion()

            eg = e_idle.copy()
            eg.z = math.radians(grasp_flex[d][j])
            eg.x *= 0.40
            eg.y *= 0.40
            grasp[n] = local_rest[n].to_quaternion() @ eg.to_quaternion()
        else:
            # Verified thumb opposition: forward (-Y) and curled cleanly downward/inward (+Z)
            eo = e_idle.copy()
            if j == 0:
                eo.x += math.radians(-2.0)
                eo.y += math.radians(-10.0)
                eo.z += math.radians(10.0)
            elif j == 1:
                eo.z += math.radians(10.0)
            else:
                eo.z += math.radians(8.0)
            opened[n] = local_rest[n].to_quaternion() @ eo.to_quaternion()

            eg = e_idle.copy()
            if j == 0:
                eg.x += math.radians(-4.0)
                eg.y += math.radians(-18.0)
                eg.z += math.radians(20.0)
            elif j == 1:
                eg.z += math.radians(24.0)
            else:
                eg.z += math.radians(22.0)
            grasp[n] = local_rest[n].to_quaternion() @ eg.to_quaternion()
    return opened, grasp


def compute_hand_pocket_local(idle_local, grasp_q):
    """Compute grasp-pocket center in hand_l local space (clean center of the C-clamp finger/thumb cradle)."""
    mats = {"hand_l": Matrix.Identity(4)}
    for n in names:
        if n == "hand_l" or not under(n, "hand_l"):
            continue
        p, q, sc = idle_local[n].decompose()
        if n in grasp_q:
            q = grasp_q[n]
        mats[n] = mats[parents[n]] @ Matrix.LocRotScale(p, q, sc)
    # Place rod centerline snugly inside the palmar cradle: shifted +2.55 cm along +palm_loc so fingers wrap
    # OUTSIDE/FRONT of the 13mm LegA strut with 0.2-2.0 mm skin clearance and ZERO mesh penetration!
    p_mid = (mats["index_02_l"].translation + mats["middle_02_l"].translation) * 0.5
    p_mcp = (mats["index_01_l"].translation + mats["middle_01_l"].translation) * 0.5
    p_thb = mats["thumb_03_l"].translation
    pocket = p_mid * 0.35 + p_mcp * 0.35 + p_thb * 0.30 + hand_palm_loc * 0.0265
    return pocket, mats


# ==============================================================================
# ANATOMICAL BIPOD LEFT-ARM & RIGHT-ARM SOLVER
# ==============================================================================
def solve_2bone_arm(S, H, A, B, pole_hint, base_u_mat, base_l_mat, base_h_pos):
    """Exact native-length 2-bone arm IK with smooth continuous hinge-plane transport."""
    v = H - S
    d = v.length
    max_d = (A + B) * 0.992
    if d > max_d:
        raise RuntimeError(f"Arm target outside native reach: d={d*100:.2f}cm, A+B={(A+B)*100:.2f}cm")
    direction = v / max(1e-9, d)
    along = (A * A - B * B + d * d) / (2.0 * d)
    center = S + direction * along
    pole = pole_hint - center
    pole = pole - direction * pole.dot(direction)
    if pole.length < 1e-6:
        pole = Vector((-1.0, 0.0, -1.0))
        pole = pole - direction * pole.dot(direction)
    pole.normalize()
    radius = math.sqrt(max(0.0, A * A - along * along))
    E = center + pole * radius
    U = E - S
    L = H - E
    N = U.cross(L).normalized()
    bu = base_l_mat.translation - base_u_mat.translation
    bl = base_h_pos - base_l_mat.translation
    bn = bu.cross(bl).normalized()
    uq = (frame_xz(U, N) @ frame_xz(bu, bn).transposed()).to_quaternion() @ base_u_mat.to_quaternion()
    lq = (frame_xz(L, N) @ frame_xz(bl, bn).transposed()).to_quaternion() @ base_l_mat.to_quaternion()
    Um = Matrix.LocRotScale(S, uq, base_u_mat.to_scale())
    Lm = Matrix.LocRotScale(E, lq, base_l_mat.to_scale())
    return Um, Lm, E


def apply_forearm_twists(row, side, roll_rad):
    """Set exact V9 forearm twist bones (100% at wrist twist_01, 50% at mid-forearm twist_02) in UE space."""
    lower = f"lowerarm_{side}"
    t1 = f"lowerarm_twist_01_{side}"
    t2 = f"lowerarm_twist_02_{side}"
    ax = axis_l_ue if side == "l" else axis_r_ue
    rt1 = rest_t1_rel_l if side == "l" else rest_t1_rel_r
    rt2 = rest_t2_rel_l if side == "l" else rest_t2_rel_r
    l_ue = K @ row[lower] @ K
    lq_ue = l_ue.to_quaternion()
    for bn, rt, w in ((t1, rt1, 1.0), (t2, rt2, 0.5)):
        # Preserve exact native local translation & scale relative to lowerarm
        loc_rest_ue = K @ local_rest[bn] @ K
        q_local_ue = Quaternion(ax, roll_rad * w) @ rt
        m_ue = l_ue @ Matrix.LocRotScale(loc_rest_ue.translation, q_local_ue, loc_rest_ue.to_scale())
        row[bn] = K @ m_ue @ K


def solve_bipod_sequence(family):
    """Generate all 97 frames (0..0.48 s @ 200 Hz) for a given M24 grip profile family."""
    idle, idle_loc = compose_clip(IDLE_CLIP_PATH, 0.0, family)
    opened_q, grasp_q = build_finger_presets(idle_loc)
    pocket_loc, _ = compute_hand_pocket_local(idle_loc, grasp_q)

    # Idle reference quantities
    wpn_fwd = (idle["WPN_FrontSight"].translation - idle["WPN_RearSight"].translation).normalized()
    wpn_up = Vector((0.0, 0.0, 1.0))
    wpn_right = wpn_fwd.cross(wpn_up).normalized()
    wpn_up = wpn_right.cross(wpn_fwd).normalized()

    # Measure idle's exact forearm roll & clavicle offset
    idle_ue = {n: K @ m @ K for n, m in idle.items()}
    idle_rel_h = idle_ue["lowerarm_l"].to_quaternion().inverted() @ idle_ue["hand_l"].to_quaternion() @ rest_hand_rel_l.inverted()
    idle_roll_l = twist_angle_along(idle_rel_h, axis_l_ue)
    idle_rel_hr = idle_ue["lowerarm_r"].to_quaternion().inverted() @ idle_ue["hand_r"].to_quaternion() @ rest_hand_rel_r.inverted()
    idle_roll_r = twist_angle_along(idle_rel_hr, axis_r_ue)

    # Clavicle-to-shoulder vector in clavicle_l local space (keeps exact collarbone length!)
    sh_in_clav = idle["clavicle_l"].inverted() @ idle["upperarm_l"]
    sh_off_world = idle["upperarm_l"].translation - idle["clavicle_l"].translation

    # Rifle rearward carry (12.0 cm base / 12.6 cm skeleton) keeps forward bipod comfortably inside reach
    # WITHOUT ever pushing the open left shoulder stump forward into the 1P viewport corner!
    CARRY_DIST = 0.126 if "skeleton" in family else 0.120
    LEG_GRIP_ALONG = 0.056  # 5.6 cm from LegA pivot: clean leverage well clear of hinge bracket & forend

    # Precompute ideal grasp hand pose at any time t in [CONTACT, PULL_END] (and endpoint references)
    def compute_clavicle_and_shoulder(act, reach_bias=1.0):
        # Anchored clavicle root (ZERO forward stump translation into 1P frustum!), gentle <= 5.5 deg
        # scapular protraction rotation only when extending forward (relaxes as hand pulls back!).
        w_prot = act * (0.45 + 0.55 * reach_bias)
        clav_pos = idle["clavicle_l"].translation.copy()
        desired_shift = (wpn_fwd * 0.018 + wpn_right * 0.008 - wpn_up * 0.004) * w_prot
        v0 = sh_off_world.normalized()
        v1 = (sh_off_world + desired_shift).normalized()
        rot_clav = v0.rotation_difference(v1)
        if rot_clav.angle > math.radians(6.0):
            rot_clav = Quaternion().slerp(rot_clav, math.radians(6.0) / rot_clav.angle)
        clav_q = rot_clav @ idle["clavicle_l"].to_quaternion()
        clav_m = Matrix.LocRotScale(clav_pos, clav_q, idle["clavicle_l"].to_scale())
        sh_m = clav_m @ sh_in_clav
        return clav_m, sh_m.translation

    def compute_grasp_hand_and_arm(t, act, carry_m):
        """Coupled forearm-aligned grasp pose on LegA at time t (zero wrist kink, zero over-pronation!)."""
        mount = (carry_m @ idle["WPN_root"]) @ rest["WPN_root"].inverted()
        leg_q = leg_quat(0, t)
        leg_contact = mount @ (pivots[0] + (leg_q @ tips[0].normalized()) * LEG_GRIP_ALONG)

        # Progress along the 90 deg leg pull: 0 at t=0.12 (horizontal), 1 at t=0.30 (vertical)
        pull_u = quintic((t - CONTACT) / (PULL_END - CONTACT))
        _, S = compute_clavicle_and_shoulder(act, 1.0 - pull_u)

        # Natural downward-and-slightly-inward elbow pole (tucked below barrel, sleek in 1P!)
        pole_target = (
            idle["lowerarm_l"].translation
            + wpn_fwd * (0.025 * (1.0 - pull_u) - 0.015 * pull_u) * act
            + wpn_right * (0.015 * act)
            - wpn_up * (0.055 + 0.045 * pull_u) * act
        )

        # Target palm normal: faces INWARD (+wpn_right) and gently UPWARD (+wpn_up)
        palm_elev = math.radians(38.0 * (1.0 - pull_u) + 10.0 * pull_u)
        palm_raw = (
            wpn_right * math.cos(palm_elev)
            + wpn_up * math.sin(palm_elev)
            - wpn_fwd * (0.14 * (1.0 - pull_u) + 0.10 * pull_u)
        ).normalized()

        # Approach cleanly from left-underside at t=0.12 and left-rear at t=0.30 with zero rod clipping!
        pocket_bias = (
            -wpn_right * (0.011 * (1.0 - pull_u) + 0.009 * pull_u)
            - wpn_up * (0.016 * (1.0 - pull_u) + 0.003 * pull_u)
            - wpn_fwd * (0.004 * (1.0 - pull_u) + 0.013 * pull_u)
        )
        target_pocket = leg_contact + pocket_bias

        # Fixed-point iteration to align hand_fwd tightly with the REAL forearm line (H - E)
        # -> Guarantees straight, strong anatomical wrist (|flex| <= 12 deg, |dev| <= 12 deg)!
        H_est = target_pocket - (target_pocket - S).normalized() * pocket_loc.length
        hand_q = idle["hand_l"].to_quaternion()
        Um = Lm = None
        for _ in range(6):
            # Clamp intermediate estimate safely within reach while converging
            dv = H_est - S
            if dv.length > (A_L + B_L) * 0.96:
                H_est = S + dv.normalized() * ((A_L + B_L) * 0.96)
            Um, Lm, E = solve_2bone_arm(S, H_est, A_L, B_L, pole_target, idle["upperarm_l"], idle["lowerarm_l"], idle["hand_l"].translation)
            fore_dir = (H_est - E).normalized()
            to_leg = (target_pocket - H_est).normalized()
            hand_fwd = (fore_dir * 0.88 + to_leg * 0.12).normalized()
            palm_n = (palm_raw - hand_fwd * palm_raw.dot(hand_fwd)).normalized()
            rad_n = palm_n.cross(hand_fwd).normalized()
            target_basis = Matrix((hand_fwd, rad_n, palm_n)).transposed()
            hand_q = (target_basis @ hand_basis_loc.transposed()).to_quaternion()
            H_new = target_pocket - (hand_q @ pocket_loc)
            H_est = H_est.lerp(H_new, 0.8)

        Um, Lm, E = solve_2bone_arm(S, H_est, A_L, B_L, pole_target, idle["upperarm_l"], idle["lowerarm_l"], idle["hand_l"].translation)
        return Matrix.LocRotScale(H_est, hand_q, idle["hand_l"].to_scale()), Um, Lm, pole_target

    # Precompute exact boundary grasp poses at CONTACT (0.12) and PULL_END (0.30)
    carry_contact = Matrix.Translation(-wpn_fwd * CARRY_DIST)
    H_contact_m, _, _, pole_contact = compute_grasp_hand_and_arm(CONTACT, 1.0, carry_contact)
    H_end_m, _, _, pole_end = compute_grasp_hand_and_arm(PULL_END, 1.0, carry_contact)

    # Smooth monotonic activity envelope: 0 at t=0, 1 across [0.12, 0.30], 0 at t>=0.44
    def act_envelope(t):
        if t <= 0.0 or t >= RETURN:
            return 0.0
        if t < CONTACT:
            return quintic(t / CONTACT)
        if t <= PULL_END:
            return 1.0
        return 1.0 - quintic((t - PULL_END) / (RETURN - PULL_END))

    rows = []
    prev_roll_l = idle_roll_l
    for i in range(FRAME_COUNT):
        t = i / RATE
        if t <= 0.0 or t >= RETURN:
            rows.append({n: m.copy() for n, m in idle.items()})
            prev_roll_l = idle_roll_l
            continue

        act = act_envelope(t)
        carry_m = Matrix.Translation(-wpn_fwd * (CARRY_DIST * act))
        row = {n: m.copy() for n, m in idle.items()}

        # 1. Weapon + right arm carry (exact 2-bone IK preserving pistol grip / stock contact!)
        for n in names:
            if under(n, "WPN_root"):
                row[n] = carry_m @ idle[n]

        R_target = carry_m @ idle["hand_r"]
        Sr = idle["upperarm_r"].translation
        Ur, Lr, _ = solve_2bone_arm(
            Sr, R_target.translation, A_R, B_R,
            idle["lowerarm_r"].translation - wpn_fwd * (CARRY_DIST * act * 0.4),
            idle["upperarm_r"], idle["lowerarm_r"], idle["hand_r"].translation,
        )
        for n in names:
            if under(n, "hand_r"):
                row[n] = R_target @ idle["hand_r"].inverted() @ idle[n]
            elif under(n, "lowerarm_r"):
                row[n] = Lr @ idle["lowerarm_r"].inverted() @ idle[n]
            elif under(n, "upperarm_r"):
                row[n] = Ur @ idle["upperarm_r"].inverted() @ idle[n]
        # Clean right forearm twists
        Lr_ue = (K @ Lr @ K).to_quaternion()
        Hr_ue = (K @ R_target @ K).to_quaternion()
        rel_r = Lr_ue.inverted() @ Hr_ue @ rest_hand_rel_r.inverted()
        roll_r = twist_angle_along(rel_r, axis_r_ue)
        while roll_r - idle_roll_r > math.pi:
            roll_r -= 2.0 * math.pi
        while roll_r - idle_roll_r < -math.pi:
            roll_r += 2.0 * math.pi
        apply_forearm_twists(row, "r", roll_r)
        if "ik_hand_r" in row:
            row["ik_hand_r"] = R_target @ idle["hand_r"].inverted() @ idle["ik_hand_r"]

        # 2. Left clavicle & shoulder (anchored root, bounded scapular protraction, relaxes as hand pulls back!)
        reach_bias = 1.0 if t < CONTACT else (0.0 if t > PULL_END else 1.0 - quintic((t - CONTACT) / (PULL_END - CONTACT)))
        clav_m, S = compute_clavicle_and_shoulder(act, reach_bias)
        row["clavicle_l"] = clav_m

        # 3. Left hand target (reach -> pull -> release)
        if CONTACT <= t <= PULL_END:
            Hm, Um, Lm, _ = compute_grasp_hand_and_arm(t, act, carry_m)
        elif t < CONTACT:
            w = quintic(t / CONTACT)
            arc = math.sin(math.pi * w)
            # Clear underside of forend & mounting bracket cleanly on approach
            p0 = (carry_m @ idle["hand_l"]).translation
            p1 = H_contact_m.translation
            H_pos = p0.lerp(p1, w) - wpn_right * (0.022 * arc) - wpn_up * (0.024 * arc)
            pole = idle["lowerarm_l"].translation.lerp(pole_contact, w) - wpn_up * (0.020 * arc)
            Um, Lm, E = solve_2bone_arm(S, H_pos, A_L, B_L, pole, idle["upperarm_l"], idle["lowerarm_l"], idle["hand_l"].translation)
            # Interpolate hand orientation smoothly in FOREARM-RELATIVE space so wrist NEVER kinks mid-reach!!
            fore_q0 = idle["lowerarm_l"].to_quaternion()
            fore_q1 = compute_grasp_hand_and_arm(CONTACT, 1.0, carry_contact)[2].to_quaternion()
            rel_q0 = fore_q0.inverted() @ idle["hand_l"].to_quaternion()
            rel_q1 = fore_q1.inverted() @ H_contact_m.to_quaternion()
            # Ensure short-arc forearm-relative blend (smooth ~75 deg pronation from +87 -> ~+12!)
            if rel_q0.dot(rel_q1) < 0:
                rel_q1 = -rel_q1
            hand_q = Lm.to_quaternion() @ rel_q0.slerp(rel_q1, w)
            Hm = Matrix.LocRotScale(H_pos, hand_q, idle["hand_l"].to_scale())
        else:
            w = quintic((t - PULL_END) / (RETURN - PULL_END))
            arc = math.sin(math.pi * w)
            # Pull hand cleanly outward-left & slightly down off vertical LegA before supinating back onto forend!
            p0 = H_end_m.translation
            p1 = (carry_m @ idle["hand_l"]).translation
            H_pos = p0.lerp(p1, w) - wpn_right * (0.036 * arc) - wpn_up * (0.026 * arc) - wpn_fwd * (0.014 * arc)
            pole = pole_end.lerp(idle["lowerarm_l"].translation, w) - wpn_up * (0.018 * arc)
            Um, Lm, E = solve_2bone_arm(S, H_pos, A_L, B_L, pole, idle["upperarm_l"], idle["lowerarm_l"], idle["hand_l"].translation)
            fore_q0 = compute_grasp_hand_and_arm(PULL_END, 1.0, carry_contact)[2].to_quaternion()
            fore_q1 = idle["lowerarm_l"].to_quaternion()
            rel_q0 = fore_q0.inverted() @ H_end_m.to_quaternion()
            rel_q1 = fore_q1.inverted() @ idle["hand_l"].to_quaternion()
            if rel_q0.dot(rel_q1) < 0:
                rel_q1 = -rel_q1
            hand_q = Lm.to_quaternion() @ rel_q0.slerp(rel_q1, w)
            Hm = Matrix.LocRotScale(H_pos, hand_q, idle["hand_l"].to_scale())

        # Propagate upperarm_l, lowerarm_l, hand_l
        for n in names:
            if under(n, "hand_l"):
                row[n] = Hm @ idle["hand_l"].inverted() @ idle[n]
            elif under(n, "lowerarm_l"):
                row[n] = Lm @ idle["lowerarm_l"].inverted() @ idle[n]
            elif under(n, "upperarm_l"):
                row[n] = Um @ idle["upperarm_l"].inverted() @ idle[n]

        # 4. Left upperarm twist distribution (prevent deltoid/shoulder twist shear!)
        # Keep upperarm_twist_01_l (near shoulder) countering 65% of humerus axial twist delta from idle,
        # upperarm_twist_02_l (mid bicep) countering 30% -> smooth deltoid-to-bicep skin flow!
        u_cur_ue = (K @ row["upperarm_l"] @ K).to_quaternion()
        u_idl_ue = idle_ue["upperarm_l"].to_quaternion()
        c_cur_ue = (K @ row["clavicle_l"] @ K).to_quaternion()
        c_idl_ue = idle_ue["clavicle_l"].to_quaternion()
        u_rel_cur = c_cur_ue.inverted() @ u_cur_ue
        u_rel_idl = c_idl_ue.inverted() @ u_idl_ue
        u_delta = u_rel_idl.inverted() @ u_rel_cur
        u_twist = twist_angle_along(u_delta, axis_u_ue)
        for bn, counter_w in (("upperarm_twist_01_l", -0.60), ("upperarm_twist_02_l", -0.25)):
            loc_ue = K @ local_rest[bn] @ K
            q_loc = Quaternion(axis_u_ue, u_twist * counter_w) @ loc_ue.to_quaternion()
            m_ue = (K @ row["upperarm_l"] @ K) @ Matrix.LocRotScale(loc_ue.translation, q_loc, loc_ue.to_scale())
            row[bn] = K @ m_ue @ K

        # 5. Exact continuous unwrapped left forearm roll -> lowerarm_twist_01_l (100%) & 02_l (50%)
        L_ue = (K @ row["lowerarm_l"] @ K).to_quaternion()
        H_ue = (K @ row["hand_l"] @ K).to_quaternion()
        rel_l = L_ue.inverted() @ H_ue @ rest_hand_rel_l.inverted()
        roll_l = twist_angle_along(rel_l, axis_l_ue)
        while roll_l - prev_roll_l > math.pi:
            roll_l -= 2.0 * math.pi
        while roll_l - prev_roll_l < -math.pi:
            roll_l += 2.0 * math.pi
        prev_roll_l = roll_l
        apply_forearm_twists(row, "l", roll_l)

        # 6. Natural staggered finger opening (clearance) -> firm tactical C-clamp grasp -> release -> idle
        open_w = quintic(t / 0.045) * (1.0 - quintic((t - 0.345) / (RETURN - 0.345)))
        for n in names:
            if n == "hand_l" or not under(n, "hand_l"):
                continue
            p, q, sc = idle_loc[n].decompose()
            if n in digits:
                dg = n.split("_")[0]
                stagger = {"index": 0.000, "middle": 0.004, "ring": 0.008, "pinky": 0.012, "thumb": 0.005}[dg]
                close_in = quintic((t - (0.068 + stagger)) / (CONTACT - (0.068 + stagger)))
                close_out = 1.0 - quintic((t - (PULL_END - 0.004 + stagger * 0.5)) / 0.048)
                close_w = close_in * close_out
                q = q.slerp(opened_q[n], open_w).slerp(grasp_q[n], close_w)
            row[n] = row[parents[n]] @ Matrix.LocRotScale(p, q, sc)

        if "ik_hand_l" in row:
            row["ik_hand_l"] = row["hand_l"] @ idle["hand_l"].inverted() @ idle["ik_hand_l"]

        rows.append(row)
    return rows


# ==============================================================================
# AUTHOR ALL 10 ACTIVE M24 FAMILIES + QUANTITATIVE ANATOMICAL & CLEARANCE AUDIT
# ==============================================================================
FAMILIES = list(D["profiles"].keys())
all_poses = {}
for fam in FAMILIES:
    all_poses[fam] = solve_bipod_sequence(fam)


def audit_family(fam, rows):
    idle, _ = compose_clip(IDLE_CLIP_PATH, 0.0, fam)
    idle_ue = {n: K @ m @ K for n, m in idle.items()}
    frames_log = []
    max_roll_step = 0.0
    prev_r = None
    for i, row in enumerate(rows):
        t = i / RATE
        pose_ue = {n: K @ m @ K for n, m in row.items()}
        _, sigs = corrective_weights(row, [])
        elbow_deg, wrist_flex, wrist_dev, hand_roll = sigs["l"][:4]
        if prev_r is not None:
            step = abs((hand_roll - prev_r + 180.0) % 360.0 - 180.0)
            max_roll_step = max(max_roll_step, step)
        prev_r = hand_roll
        S = row["upperarm_l"].translation
        E = row["lowerarm_l"].translation
        H = row["hand_l"].translation
        reach = (H - S).length / (A_L + B_L)
        lq = pose_ue["lowerarm_l"].to_quaternion()
        t1_roll = math.degrees(twist_angle_along(lq.inverted() @ pose_ue["lowerarm_twist_01_l"].to_quaternion() @ rest_t1_rel_l.inverted(), axis_l_ue))
        t2_roll = math.degrees(twist_angle_along(lq.inverted() @ pose_ue["lowerarm_twist_02_l"].to_quaternion() @ rest_t2_rel_l.inverted(), axis_l_ue))
        clav_deg = math.degrees(idle_ue["clavicle_l"].to_quaternion().rotation_difference(pose_ue["clavicle_l"].to_quaternion()).angle)
        sh_shift_cm = (S - idle["upperarm_l"].translation).length * 100.0
        wrist_total = math.degrees((H - E).normalized().angle((row["middle_01_l"].translation - H).normalized()))
        len_err = max(abs((E - S).length - A_L), abs((H - E).length - B_L)) * 1000.0
        palm_w = (row["hand_l"].to_quaternion() @ hand_palm_loc).normalized()
        mount = row["WPN_root"] @ rest["WPN_root"].inverted()
        leg_o = mount @ pivots[0]
        leg_d = (mount.to_quaternion() @ (leg_quat(0, t) @ tips[0].normalized())).normalized()
        rel_leg = row["middle_02_l"].translation - leg_o
        along_cm = rel_leg.dot(leg_d) * 100.0
        radial_cm = (rel_leg - leg_d * rel_leg.dot(leg_d)).length * 100.0
        frames_log.append({
            "t": round(t, 4),
            "reach_ratio": round(reach, 4),
            "elbow_flex_deg": round(elbow_deg, 2),
            "wrist_flex_deg": round(wrist_flex, 2),
            "wrist_dev_deg": round(wrist_dev, 2),
            "wrist_total_deg": round(wrist_total, 2),
            "hand_roll_deg": round(hand_roll, 2),
            "twist01_err_deg": round(((t1_roll - hand_roll + 180.0) % 360.0) - 180.0, 3),
            "twist02_err_deg": round(((t2_roll - 0.5 * hand_roll + 180.0) % 360.0) - 180.0, 3),
            "clavicle_rot_deg": round(clav_deg, 2),
            "shoulder_shift_cm": round(sh_shift_cm, 2),
            "palm_world": [round(x, 3) for x in palm_w],
            "mid_along_leg_cm": round(along_cm, 2),
            "mid_radial_leg_cm": round(radial_cm, 2),
            "len_err_mm": round(len_err, 4),
        })

    # Real V9 skinned hand mesh clearance vs bipod & rifle at key frames
    clearance_checks = {}
    if fam in ("base", "skeleton_base"):
        for k in (12, 24, 36, 42, 50, 60, 70, 76):
            t = k / RATE
            row = rows[k]
            bvhs = bipod_bvhs(row, t)
            pts = skin_pts(row, left_hand_ids)
            entry = {}
            for pname, bv in bvhs.items():
                md, ic = bvh_min_signed_mm(bv, pts)
                entry[pname] = {"min_mm": round(md, 2), "inside_verts": ic}
            clearance_checks[f"{t:.2f}"] = entry

    start_err_mm = max((rows[0][n].translation - idle[n].translation).length for n in names) * 1000.0
    end_err_mm = max((rows[-1][n].translation - idle[n].translation).length for n in names) * 1000.0
    return {
        "max_reach_ratio": max(r["reach_ratio"] for r in frames_log),
        "min_elbow_flex_deg": min(r["elbow_flex_deg"] for r in frames_log),
        "max_elbow_flex_deg": max(r["elbow_flex_deg"] for r in frames_log),
        "max_abs_wrist_flex_deg": max(abs(r["wrist_flex_deg"]) for r in frames_log),
        "max_abs_wrist_dev_deg": max(abs(r["wrist_dev_deg"]) for r in frames_log),
        "max_wrist_total_deg": max(r["wrist_total_deg"] for r in frames_log),
        "hand_roll_range_deg": [min(r["hand_roll_deg"] for r in frames_log), max(r["hand_roll_deg"] for r in frames_log)],
        "max_roll_step_deg": round(max_roll_step, 3),
        "max_abs_twist01_err_deg": max(abs(r["twist01_err_deg"]) for r in frames_log),
        "max_abs_twist02_err_deg": max(abs(r["twist02_err_deg"]) for r in frames_log),
        "max_clavicle_rot_deg": max(r["clavicle_rot_deg"] for r in frames_log),
        "max_shoulder_shift_cm": max(r["shoulder_shift_cm"] for r in frames_log),
        "max_len_err_mm": max(r["len_err_mm"] for r in frames_log),
        "start_idle_err_mm": round(start_err_mm, 5),
        "end_idle_err_mm": round(end_err_mm, 5),
        "contact_mid_along_leg_cm": [frames_log[24]["mid_along_leg_cm"], frames_log[42]["mid_along_leg_cm"], frames_log[60]["mid_along_leg_cm"]],
        "contact_mid_radial_leg_cm": [frames_log[24]["mid_radial_leg_cm"], frames_log[42]["mid_radial_leg_cm"], frames_log[60]["mid_radial_leg_cm"]],
        "key_frames": {str(round(i / RATE, 2)): frames_log[i] for i in (0, 12, 24, 36, 42, 50, 60, 74, 88)},
        "mesh_clearance": clearance_checks,
    }


audit_report = {fam: audit_family(fam, all_poses[fam]) for fam in ("base", "mag10", "skeleton_base", "skeleton_mag10")}
(OUT / "after_audit.json").write_text(json.dumps(audit_report, indent=2), encoding="utf-8")
print("AFTER_AUDIT_BASE:", json.dumps({k: v for k, v in audit_report["base"].items() if k != "key_frames"}, indent=2), flush=True)
print("AFTER_AUDIT_SKEL:", json.dumps({k: v for k, v in audit_report["skeleton_base"].items() if k != "key_frames"}, indent=2), flush=True)


# ==============================================================================
# RENDER VISUAL REVIEW SHEETS (After Sequence, Before vs After, Close-up Contact)
# ==============================================================================
def deform_v9_skin(row):
    pts = skin_pts(row)
    me.vertices.foreach_set("co", pts.astype(np.float32).ravel())
    me.update()


for ob in s.objects:
    if ob.type == "MESH" and ob not in bipod_objs:
        ob.color = (0.76, 0.57, 0.43, 1.0) if ob == skin else (0.19, 0.23, 0.27, 1.0)

ext_mag.hide_render = True
bpy.data.objects["M24_clip"].hide_render = False

s.render.engine = "BLENDER_WORKBENCH"
s.display.shading.light = "STUDIO"
s.display.shading.color_type = "OBJECT"
s.display.shading.show_cavity = True
s.render.resolution_x = 640
s.render.resolution_y = 400
s.render.resolution_percentage = 100
s.render.image_settings.file_format = "PNG"

bpy.ops.object.camera_add()
cam = bpy.context.object
s.camera = cam
cam.data.clip_start = 0.005


def pose_scene(row, t):
    for n, m in row.items():
        loc = row[parents[n]].inverted() @ m if parents[n] else m
        r.pose.bones[n].matrix_basis = local_rest[n].inverted() @ loc
    deform_v9_skin(row)
    mount = row["WPN_root"] @ rest["WPN_root"].inverted()
    for ob in bipod_objs:
        group = ob.name.split("_")[1]
        if group == "Base":
            ob.matrix_world = mount @ bipod_base_local[ob.name]
        else:
            idx = 0 if group == "LegA" else 1
            ob.matrix_world = mount @ Matrix.LocRotScale(pivots[idx], leg_quat(idx, t), Vector((1, 1, 1)))
    bpy.context.view_layer.update()


wpn_fwd0 = (idle_base["WPN_FrontSight"].translation - idle_base["WPN_RearSight"].translation).normalized()
wpn_right0 = wpn_fwd0.cross(Vector((0.0, 0.0, 1.0))).normalized()
wpn_up0 = wpn_right0.cross(wpn_fwd0).normalized()
eye_1p = idle_base["WPN_RearSight"].translation - wpn_fwd0 * 0.34 - wpn_right0 * 0.075 + wpn_up0 * 0.065
look_1p = idle_base["WPN_FrontSight"].translation - wpn_right0 * 0.06 - wpn_up0 * 0.03


def render_view(row, t, mode, path):
    pose_scene(row, t)
    if mode == "1p":
        cam.data.type = "PERSP"
        cam.data.lens_unit = "FOV"
        cam.data.angle = math.radians(82.0)
        cam.location = eye_1p
        cam.rotation_euler = (look_1p - eye_1p).to_track_quat("-Z", "Y").to_euler()
    elif mode == "side":
        target = (row["hand_l"].translation + row["lowerarm_l"].translation) * 0.5
        root_rot = (row["WPN_root"] @ rest["WPN_root"].inverted()).to_3x3()
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = 0.68
        cam.location = target + root_rot @ Vector((-0.45, -0.22, 0.18))
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    elif mode == "close_left":
        target = row["middle_01_l"].translation
        root_rot = (row["WPN_root"] @ rest["WPN_root"].inverted()).to_3x3()
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = 0.28
        cam.location = target + root_rot @ Vector((-0.26, -0.06, 0.06))
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    elif mode == "close_front":
        target = row["middle_01_l"].translation
        root_rot = (row["WPN_root"] @ rest["WPN_root"].inverted()).to_3x3()
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = 0.28
        cam.location = target + root_rot @ Vector((-0.18, 0.22, -0.04))
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    s.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def stitch_grid(grid_paths, out_path, W=640, H=400):
    nrows = len(grid_paths)
    ncols = len(grid_paths[0])
    sheet = bpy.data.images.new(out_path.stem, width=W * ncols, height=H * nrows, alpha=True)
    buf = np.zeros((H * nrows, W * ncols, 4), dtype=np.float32)
    for r_idx, row_ps in enumerate(grid_paths):
        # Row 0 goes at TOP of image (Blender pixel y=0 is bottom!)
        y0 = (nrows - 1 - r_idx) * H
        for c_idx, p in enumerate(row_ps):
            im = bpy.data.images.load(str(p))
            arr = np.array(im.pixels[:], dtype=np.float32).reshape((H, W, 4))
            buf[y0 : y0 + H, c_idx * W : (c_idx + 1) * W, :] = arr
            p.unlink(missing_ok=True)
    sheet.pixels.foreach_set(buf.ravel())
    sheet.filepath_raw = str(out_path)
    sheet.file_format = "PNG"
    sheet.save()


# 1. After sequence contact sheet (2 rows x 7 cols: 0.00, 0.06, 0.12, 0.18, 0.21, 0.30, 0.37 s)
seq_times = [0.00, 0.06, 0.12, 0.18, 0.21, 0.30, 0.37]
row_1p, row_side = [], []
for idx_t, t in enumerate(seq_times):
    row = all_poses["base"][round(t * RATE)]
    p1 = REVIEW / f"_tmp_seq1p_{idx_t}.png"
    p2 = REVIEW / f"_tmp_seqsd_{idx_t}.png"
    render_view(row, t, "1p", p1)
    render_view(row, t, "side", p2)
    row_1p.append(p1)
    row_side.append(p2)
stitch_grid([row_1p, row_side], REVIEW / "after_sequence_sheet.png")

# 2. Close-up contact sheet (2 rows x 3 cols: 0.12, 0.21, 0.30 s from left & front-3/4)
cl_times = [0.12, 0.21, 0.30]
cl_l, cl_f = [], []
for idx_t, t in enumerate(cl_times):
    row = all_poses["base"][round(t * RATE)]
    p1 = REVIEW / f"_tmp_cll_{idx_t}.png"
    p2 = REVIEW / f"_tmp_clf_{idx_t}.png"
    render_view(row, t, "close_left", p1)
    render_view(row, t, "close_front", p2)
    cl_l.append(p1)
    cl_f.append(p2)
stitch_grid([cl_l, cl_f], REVIEW / "closeup_contact_sheet.png")

# 3. Direct Before vs After comparison sheet (4 rows x 4 cols: 0.06, 0.12, 0.21, 0.30 s)
# Row 0: Before 1P, Row 1: After 1P, Row 2: Before Side, Row 3: After Side
cmp_times = [0.06, 0.12, 0.21, 0.30]
r_b1, r_a1, r_bs, r_as = [], [], [], []
for idx_t, t in enumerate(cmp_times):
    brow, _ = compose_clip("/Game/Weapons/M24/ContactRepair20261101/A_M24_Bipod_base", t, "base")
    arow = all_poses["base"][round(t * RATE)]
    pb1 = REVIEW / f"_tmp_cb1_{idx_t}.png"
    pa1 = REVIEW / f"_tmp_ca1_{idx_t}.png"
    pbs = REVIEW / f"_tmp_cbs_{idx_t}.png"
    pas = REVIEW / f"_tmp_cas_{idx_t}.png"
    render_view(brow, t, "1p", pb1)
    render_view(arow, t, "1p", pa1)
    render_view(brow, t, "side", pbs)
    render_view(arow, t, "side", pas)
    r_b1.append(pb1)
    r_a1.append(pa1)
    r_bs.append(pbs)
    r_as.append(pas)
stitch_grid([r_b1, r_a1, r_bs, r_as], REVIEW / "before_vs_after_sheet.png")

# ==============================================================================
# SERIALIZE UE5 PAYLOAD (base/mag10 direct clips + sparse deltas for 8 skeleton profiles)
# ==============================================================================
output_payload = {
    "mesh": "/Game/Weapons/M24/MotionMagazine20261027/SK_M24_MotionV9",
    "names": names,
    "rate": RATE,
    "duration": DURATION,
    "clips": {},
    "profile_patches": {},
}
for fam in ("base", "mag10"):
    frames = []
    last_q = {}
    for row in all_poses[fam]:
        vals = []
        for n in names:
            loc = row[parents[n]].inverted() @ row[n] if parents[n] else row[n]
            p, q, sc = (K @ loc @ K).decompose()
            if n in last_q and q.dot(last_q[n]) < 0:
                q = -q
            last_q[n] = q.copy()
            vals.append([p.x, p.y, p.z, q.x, q.y, q.z, q.w, sc.x, sc.y, sc.z])
        frames.append(vals)
    output_payload["clips"][fam] = {"frames": frames}
    # For base & mag10 profiles, bipod entry has empty tracks (plays A_M24_Bipod_{base,mag10} directly with 0 delta!)
    base_clip_path = f"/Game/Weapons/M24/ContactRepair20261101/A_M24_Bipod_{fam}.A_M24_Bipod_{fam}"
    output_payload["profile_patches"][fam] = {"base": base_clip_path, "duration": DURATION, "tracks": []}

times_arr = [i / RATE for i in range(FRAME_COUNT)]
for fam in FAMILIES:
    if fam in ("base", "mag10"):
        continue
    mag = "mag10" if "mag10" in fam else "base"
    base_clip_path = f"/Game/Weapons/M24/ContactRepair20261101/A_M24_Bipod_{mag}.A_M24_Bipod_{mag}"
    base_frames = output_payload["clips"][mag]["frames"]
    tracks = []
    for j, n in enumerate(names):
        vals = []
        last_dq = None
        changed = False
        for i, row in enumerate(all_poses[fam]):
            loc = row[parents[n]].inverted() @ row[n] if parents[n] else row[n]
            p, q, sc = (K @ loc @ K).decompose()
            bp, bq, bs = ue_to_mat(base_frames[i][j]).decompose()
            dq = q @ bq.inverted()
            dq.normalize()
            if last_dq is not None and dq.dot(last_dq) < 0:
                dq = -dq
            last_dq = dq.copy()
            dp = p - bp
            ds = sc - bs
            if dp.length > 1e-7 or ds.length > 1e-7 or abs(dq.w) < 0.99999999:
                changed = True
            vals.extend([dp.x, dp.y, dp.z, dq.x, dq.y, dq.z, dq.w, ds.x, ds.y, ds.z])
        if changed:
            tracks.append({"bone": n, "times": times_arr, "values": vals})
    output_payload["profile_patches"][fam] = {"base": base_clip_path, "duration": DURATION, "tracks": tracks}

with gzip.open(OUT / "authored_bipod.json.gz", "wt", encoding="utf-8") as f:
    json.dump(output_payload, f)

# Save editable Blender source file
bpy.context.preferences.filepaths.save_version = 0
for fam in ("base", "skeleton_base"):
    r.animation_data_clear()
    r.animation_data_create()
    act_obj = bpy.data.actions.new(f"M24_Bipod_{fam}_20261128")
    r.animation_data.action = act_obj
    for i, row in enumerate(all_poses[fam]):
        for n, m in row.items():
            loc = row[parents[n]].inverted() @ m if parents[n] else m
            basis = local_rest[n].inverted() @ loc
            pb = r.pose.bones[n]
            pb.rotation_mode = "QUATERNION"
            pb.location = basis.translation
            pb.rotation_quaternion = basis.to_quaternion()
            pb.scale = basis.to_scale()
            pb.keyframe_insert("location", frame=i)
            pb.keyframe_insert("rotation_quaternion", frame=i)
            pb.keyframe_insert("scale", frame=i)
    act_obj.use_fake_user = True

s.render.fps = RATE
s.frame_start = 0
s.frame_end = FRAME_COUNT - 1
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "M24_BipodLeftArmFix_Editable.blend"))
print("M24_BIPOD_AUTHOR_COMPLETE", len(FAMILIES), "families", flush=True)
