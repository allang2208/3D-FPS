"""Diagnose anatomical and motion defects of the live M24 bipod left-arm animation and render Before views."""
import ast
import gzip
import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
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

# Helper functions matching UE WeaponGripProfile runtime evaluation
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
    import bisect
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
    p = Vector(v[:3])
    q = Quaternion((v[6], v[3], v[4], v[5]))
    s = Vector(v[7:10])
    return Matrix.LocRotScale(p, q, s)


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


def find_idle_base(family):
    for c in D["profiles"][family]["clips"]:
        if c["base"].split(".")[0].endswith("/A_M24_idle"):
            return c["base"].split(".")[0]
    raise RuntimeError("Missing idle clip for " + family)


# Load corrective weight evaluator (exact UE FPSArmJointCorrectiveComponent logic)
exec(compile((SRC / "M24ThumbRootRoute20261102/corrective_weights.py").read_text(), "corrective_weights", "exec"))

# Exact bipod leg kinematics from M24Bipod.h / M24Bipod20261029/geometry.json
geo = json.loads((SRC / "M24Bipod20261029/geometry.json").read_text())
pivots = [K.to_3x3() @ Vector(geo["parts"][k]["pivot_cm"]) * 0.01 for k in ("LegA", "LegB")]
tips = [K.to_3x3() @ Vector(v) * 0.01 for v in geo["tips_cm"]]
closed_q = [
    tips[i].normalized().rotation_difference(Vector((-0.005 if i == 0 else 0.005, tips[i].length, 0.0)).normalized())
    for i in (0, 1)
]


def quintic(x):
    x = max(0.0, min(1.0, x))
    return x * x * x * (10.0 + x * (-15.0 + 6.0 * x))


def leg_quat(i, t):
    return closed_q[i].slerp(Quaternion(), quintic((t - 0.12) / 0.18))


def twist_angle_along(q, axis):
    if q.w < 0:
        q = -q
    return math.degrees(2.0 * math.atan2(Vector((q.x, q.y, q.z)).dot(axis), q.w))


# Compute reference axes in UE component space (for exact anatomy measurement)
ref_ue = {n: K @ m @ K for n, m in rest.items()}
axis_l_ue = (ref_ue["lowerarm_l"].to_quaternion().inverted() @ (ref_ue["hand_l"].translation - ref_ue["lowerarm_l"].translation).normalized()).normalized()
axis_u_ue = (ref_ue["upperarm_l"].to_quaternion().inverted() @ (ref_ue["lowerarm_l"].translation - ref_ue["upperarm_l"].translation).normalized()).normalized()
rest_t1_rel = ref_ue["lowerarm_l"].to_quaternion().inverted() @ ref_ue["lowerarm_twist_01_l"].to_quaternion()
rest_t2_rel = ref_ue["lowerarm_l"].to_quaternion().inverted() @ ref_ue["lowerarm_twist_02_l"].to_quaternion()
rest_hand_rel = ref_ue["lowerarm_l"].to_quaternion().inverted() @ ref_ue["hand_l"].to_quaternion()

A_len = (rest["lowerarm_l"].translation - rest["upperarm_l"].translation).length
B_len = (rest["hand_l"].translation - rest["lowerarm_l"].translation).length


def analyze_pose(row, idle_row, t):
    pose_ue = {n: K @ m @ K for n, m in row.items()}
    idle_ue = {n: K @ m @ K for n, m in idle_row.items()}
    _, sigs = corrective_weights(row, [])
    elbow_deg, wrist_flex, wrist_dev, hand_roll = sigs["l"][:4]
    S = row["upperarm_l"].translation
    E = row["lowerarm_l"].translation
    H = row["hand_l"].translation
    reach_ratio = (H - S).length / (A_len + B_len)
    # Actual lowerarm twist bone rolls relative to rest lowerarm->twist
    lq = pose_ue["lowerarm_l"].to_quaternion()
    t1_q = lq.inverted() @ pose_ue["lowerarm_twist_01_l"].to_quaternion() @ rest_t1_rel.inverted()
    t2_q = lq.inverted() @ pose_ue["lowerarm_twist_02_l"].to_quaternion() @ rest_t2_rel.inverted()
    t1_roll = twist_angle_along(t1_q, axis_l_ue)
    t2_roll = twist_angle_along(t2_q, axis_l_ue)
    # Clavicle delta from idle
    clav_deg = math.degrees(idle_ue["clavicle_l"].to_quaternion().rotation_difference(pose_ue["clavicle_l"].to_quaternion()).angle)
    clav_shift_cm = (row["clavicle_l"].translation - idle_row["clavicle_l"].translation).length * 100.0
    sh_shift_cm = (S - idle_row["upperarm_l"].translation).length * 100.0
    # Wrist geometric bend between forearm vector and metacarpal vector
    v_fore = (H - E).normalized()
    v_hand = (row["middle_01_l"].translation - H).normalized()
    wrist_total_deg = math.degrees(v_fore.angle(v_hand))
    # Distance from hand_l & middle_02_l to LegA shaft
    mount = row["WPN_root"] @ rest["WPN_root"].inverted()
    leg_origin = mount @ pivots[0]
    leg_dir = (mount.to_quaternion() @ (leg_quat(0, t) @ tips[0].normalized())).normalized()
    # Palm normal in Blender world space
    f_idle = (idle_row["middle_01_l"].translation - idle_row["hand_l"].translation).normalized()
    a_idle = (idle_row["index_01_l"].translation - idle_row["pinky_01_l"].translation).normalized()
    a_idle = (a_idle - f_idle * a_idle.dot(f_idle)).normalized()
    pn_idle = f_idle.cross(a_idle)
    if pn_idle.dot(idle_row["middle_03_l"].translation - idle_row["middle_01_l"].translation) < 0:
        pn_idle = -pn_idle
    palm_local = idle_row["hand_l"].to_quaternion().inverted() @ pn_idle
    palm_world = (row["hand_l"].to_quaternion() @ palm_local).normalized()
    mid_pt = row["middle_02_l"].translation
    rel_leg = mid_pt - leg_origin
    along_leg_cm = rel_leg.dot(leg_dir) * 100.0
    radial_leg_cm = (rel_leg - leg_dir * rel_leg.dot(leg_dir)).length * 100.0
    # Upperarm twist vs humerus roll
    u_len_err_mm = abs((E - S).length - A_len) * 1000.0
    l_len_err_mm = abs((H - E).length - B_len) * 1000.0
    return {
        "t": round(t, 4),
        "reach_ratio": round(reach_ratio, 4),
        "elbow_flex_deg": round(elbow_deg, 2),
        "wrist_flex_deg": round(wrist_flex, 2),
        "wrist_dev_deg": round(wrist_dev, 2),
        "wrist_total_deg": round(wrist_total_deg, 2),
        "hand_roll_deg": round(hand_roll, 2),
        "twist01_roll_deg": round(t1_roll, 2),
        "twist02_roll_deg": round(t2_roll, 2),
        "twist01_err_deg": round(t1_roll - hand_roll, 2),
        "twist02_err_deg": round(t2_roll - 0.5 * hand_roll, 2),
        "clavicle_rot_deg": round(clav_deg, 2),
        "clavicle_shift_cm": round(clav_shift_cm, 2),
        "shoulder_shift_cm": round(sh_shift_cm, 2),
        "palm_world": [round(x, 3) for x in palm_world],
        "mid_along_leg_cm": round(along_leg_cm, 2),
        "mid_radial_leg_cm": round(radial_leg_cm, 2),
        "len_err_mm": round(max(u_len_err_mm, l_len_err_mm), 4),
    }


# Diagnose live base and skeleton_base
idle_base_path = find_idle_base("base")
idle_base_row, _ = compose_clip(idle_base_path, 0.0, "base")
idle_skel_row, _ = compose_clip(idle_base_path, 0.0, "skeleton_base")

diag = {"base": [], "skeleton_base": []}
for fam, idle_r in (("base", idle_base_row), ("skeleton_base", idle_skel_row)):
    for i in range(97):
        t = i / 200.0
        row, _ = compose_clip("/Game/Weapons/M24/ContactRepair20261101/A_M24_Bipod_base", t, fam)
        diag[fam].append(analyze_pose(row, idle_r, t))

def summarize(rows):
    return {
        "max_reach_ratio": max(r["reach_ratio"] for r in rows),
        "min_elbow_flex_deg": min(r["elbow_flex_deg"] for r in rows),
        "max_elbow_flex_deg": max(r["elbow_flex_deg"] for r in rows),
        "max_abs_wrist_flex_deg": max(abs(r["wrist_flex_deg"]) for r in rows),
        "max_abs_wrist_dev_deg": max(abs(r["wrist_dev_deg"]) for r in rows),
        "max_wrist_total_deg": max(r["wrist_total_deg"] for r in rows),
        "hand_roll_range_deg": [min(r["hand_roll_deg"] for r in rows), max(r["hand_roll_deg"] for r in rows)],
        "max_abs_twist01_err_deg": max(abs(r["twist01_err_deg"]) for r in rows),
        "max_abs_twist02_err_deg": max(abs(r["twist02_err_deg"]) for r in rows),
        "max_clavicle_rot_deg": max(r["clavicle_rot_deg"] for r in rows),
        "max_shoulder_shift_cm": max(r["shoulder_shift_cm"] for r in rows),
        "contact_mid_along_leg_cm": [rows[24]["mid_along_leg_cm"], rows[42]["mid_along_leg_cm"], rows[60]["mid_along_leg_cm"]],
        "key_frames": {str(round(i / 200.0, 2)): rows[i] for i in (0, 12, 24, 36, 42, 50, 60, 74, 88)},
    }

report = {
    "base_summary": summarize(diag["base"]),
    "skeleton_base_summary": summarize(diag["skeleton_base"]),
}
(OUT / "before_diagnosis.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("BEFORE_DIAG_BASE:", json.dumps(report["base_summary"], indent=2), flush=True)

# Render Before multi-angle contact sheet (1P Camera + Side 3/4 view) with actual V9 skin + M24Bipod meshes!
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
for p in me.polygons:
    p.use_smooth = True

# Build fast numpy LBS + exact native_correctives morphs!
morphs = np.load(SRC / "M24ThumbRootRoute20261102/native_correctives.npz")
W_dict = {}
for vi_str, ws in G["weights"].items():
    vi = int(vi_str)
    for bn, w in ws.items():
        if bn not in W_dict:
            W_dict[bn] = np.zeros(len(P0), dtype=np.float64)
        W_dict[bn][vi] = w
inv_rest = {bn: np.linalg.inv(np.array(rest[bn], dtype=np.float64)) for bn in W_dict}
P0_h = np.c_[P0, np.ones(len(P0))]

def deform_v9_skin(row):
    weights_m, _ = corrective_weights(row, morphs.files)
    P_cur = P0.copy()
    for mn, mw in weights_m.items():
        P_cur += morphs[mn] * mw
    P_h = np.c_[P_cur, np.ones(len(P0))]
    out_pts = np.zeros((len(P0), 4), dtype=np.float64)
    for bn, w in W_dict.items():
        M = np.array(row[bn], dtype=np.float64) @ inv_rest[bn]
        out_pts += (P_h @ M.T) * w[:, None]
    me.vertices.foreach_set("co", out_pts[:, :3].astype(np.float32).ravel())
    me.update()

# Hide extended mag, show 5-round mag
ext = bpy.data.objects["M24_Magazine10"]
ext.matrix_world = Matrix.Identity(4)
ext.hide_render = True
bpy.data.objects["M24_clip"].hide_render = False

# Load actual bipod meshes
with bpy.data.libraries.load(str(SRC / "M24Bipod20261029/M24_Bipod_Editable.blend"), link=False) as (src_b, dst_b):
    dst_b.objects = [n for n in src_b.objects if n.startswith("M24Bipod_")]

bipod_objs = []
bipod_base_local = {}
for ob in dst_b.objects:
    if not ob:
        continue
    s.collection.objects.link(ob)
    ob.hide_render = False
    ob.hide_set(False)
    ob.color = (0.14, 0.16, 0.18, 1.0)
    bipod_objs.append(ob)
    if ob.name.split("_")[1] == "Base":
        bipod_base_local[ob.name] = ob.matrix_world.copy()

for ob in s.objects:
    if ob.type == "MESH" and ob not in bipod_objs:
        ob.color = (0.76, 0.57, 0.43, 1.0) if ob == skin else (0.19, 0.23, 0.27, 1.0)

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

# Compute exact 1P camera placement in Blender rig coordinates using idle_base_row:
# In M24 idle, rifle points along forward = (WPN_FrontSight - WPN_RearSight), up = WPN_root * SightUp(-Z? check).
# Better: match exact player eye behind stock/rear sight!
# In RifleHipFraming.cpp: Reference M4 hand_r -> HipPresentationOffset(23.22, 1.38, 1.30) cm; M24 rear sight ~ 30 cm ahead of eye.
wpn_fwd = (idle_base_row["WPN_FrontSight"].translation - idle_base_row["WPN_RearSight"].translation).normalized()
wpn_up = Vector((0.0, 0.0, 1.0))
wpn_right = wpn_fwd.cross(wpn_up).normalized()
wpn_up = wpn_right.cross(wpn_fwd).normalized()
# Exact in-game M24 camera eye sits behind & above WPN_RearSight by ~33cm back, ~5cm left, ~6.5cm up (hipfire)
eye_1p = idle_base_row["WPN_RearSight"].translation - wpn_fwd * 0.34 - wpn_right * 0.075 + wpn_up * 0.065
look_1p = idle_base_row["WPN_FrontSight"].translation - wpn_right * 0.06 - wpn_up * 0.03

sample_times = [0.00, 0.12, 0.21, 0.30, 0.44]
rendered_1p = []
rendered_side = []
for idx_t, t in enumerate(sample_times):
    row, _ = compose_clip("/Game/Weapons/M24/ContactRepair20261101/A_M24_Bipod_base", t, "base")
    pose_scene(row, t)
    # 1P perspective camera (VFOV ~ 70 deg)
    cam.data.type = "PERSP"
    cam.data.lens_unit = "FOV"
    cam.data.angle = math.radians(82.0)
    cam.location = eye_1p
    cam.rotation_euler = (look_1p - eye_1p).to_track_quat("-Z", "Y").to_euler()
    p1 = REVIEW / f"_tmp_before_1p_{idx_t}.png"
    s.render.filepath = str(p1)
    bpy.ops.render.render(write_still=True)
    rendered_1p.append(p1)

    # 3/4 left-side anatomical view (showing full shoulder + elbow + forearm + wrist + bipod leg)
    target = (row["hand_l"].translation + row["lowerarm_l"].translation) * 0.5
    root_rot = (row["WPN_root"] @ rest["WPN_root"].inverted()).to_3x3()
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 0.68
    cam.location = target + root_rot @ Vector((-0.45, -0.22, 0.18))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    p2 = REVIEW / f"_tmp_before_side_{idx_t}.png"
    s.render.filepath = str(p2)
    bpy.ops.render.render(write_still=True)
    rendered_side.append(p2)

# Stitch into a 2x5 contact sheet using Blender image API (zero extra PIL dependency issues!)
W, H = 640, 400
cols = len(sample_times)
sheet = bpy.data.images.new("BeforeSheet", width=W * cols, height=H * 2, alpha=True)
buf = np.zeros((H * 2, W * cols, 4), dtype=np.float32)
for c, (p1, p2) in enumerate(zip(rendered_1p, rendered_side)):
    im1 = bpy.data.images.load(str(p1))
    a1 = np.array(im1.pixels[:], dtype=np.float32).reshape((H, W, 4))
    buf[H : 2 * H, c * W : (c + 1) * W, :] = a1
    im2 = bpy.data.images.load(str(p2))
    a2 = np.array(im2.pixels[:], dtype=np.float32).reshape((H, W, 4))
    buf[0:H, c * W : (c + 1) * W, :] = a2
    p1.unlink(missing_ok=True)
    p2.unlink(missing_ok=True)
sheet.pixels.foreach_set(buf.ravel())
sheet.filepath_raw = str(REVIEW / "before_diagnosis_sheet.png")
sheet.file_format = "PNG"
sheet.save()
print("BEFORE_SHEET_SAVED", str(REVIEW / "before_diagnosis_sheet.png"), flush=True)
