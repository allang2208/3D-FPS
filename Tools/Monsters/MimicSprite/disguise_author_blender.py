"""Blender 5.1 procedural author for the crimson-dungeon event `mimicCaller` (「模仿声音的求救者」) disguise kit of
Boss 「拟态魔晶」 (SK_MimicSprite).  NO Colab — pure procedural IK posing on the master rig.

Outputs (F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MimicSprite/Disguise/):
  Animations/A_MimicSprite_DisguiseHuddle.fbx   240f / 4.000 s seamless loop (seated, hugging knees, head buried)
  Animations/A_MimicSprite_DisguiseAwaken.fbx    78f / 1.300 s one-shot (head snap -> shriek peak f27 -> stand into Idle f0)
  Animations/A_MimicSprite_BurnRetreat.fbx       72f / 1.200 s one-shot in-place (recoil, writhe, treadmill retreat)
  Meshes/SM_MimicSprite_BackCrystalCluster.fbx   pivot = attach point on upper back, local +X = outward from back
  Meshes/SM_MimicSprite_BackLimb.fbx             pivot = proximal joint, limb along local +X, bends in local XZ
  disguise_authoring_report.json                 Blender-space attach matrices (rest), key times, contact metrics
  MimicSprite_Disguise_Master.blend              editable source
  ../../../WorldGeneration/QuarryCavern/MimicCaller/Props/huddle_body_pose.npz  (huddle body for charred remains)

Run:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python disguise_author_blender.py [-- --preview-only]
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from author_mimic_combo_slash_v2 import aim_bone_world, clear_pose, ease_val, solve_arm_2bone_world, solve_leg_2bone_world, set_world_delta_euler  # noqa: E402
from retarget_mimic_pounce_v2 import export_action_fbx  # noqa: E402
import build_mimic_idle_run_combo_v3 as idle_mod  # noqa: E402

FPS = 60
SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MimicSprite")
MASTER_BLEND = SRC_ROOT / "BlenderMaster" / "SK_MimicSprite_Master.blend"
OUT_DIR = SRC_ROOT / "Disguise"
OUT_ANIM = OUT_DIR / "Animations"
OUT_MESH = OUT_DIR / "Meshes"
PROPS_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\MimicCaller\Props")
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\MimicCaller_20261211")
for _d in (OUT_ANIM, OUT_MESH, PROPS_DIR, REVIEW_DIR):
    _d.mkdir(parents=True, exist_ok=True)

ATTACH_BONE = "spine_05"
SPINE = (("spine_01", 0.14), ("spine_02", 0.18), ("spine_03", 0.22), ("spine_04", 0.23), ("spine_05", 0.23))
PREVIEW_ONLY = "--preview-only" in sys.argv

HUDDLE_N = 240
AWAKEN_N = 72        # 1.200 s V2 predator crouch-eruption -> towering shriek -> SC2 Zealot combat Idle0
AWAKEN_SHRIEK_F = 16 # 0.267 s explosive standing shriek apex
BURN_N = 72


def V(*a):
    return Vector(a)


def upd():
    bpy.context.view_layer.update()


# ----------------------------------------------------------------------------------------------------------------------
# Parametric pose
# ----------------------------------------------------------------------------------------------------------------------
VEC_KEYS = ("pel", "wr_r", "wr_l", "po_r", "po_l", "bl_r", "bl_l", "ft_l", "ft_r", "kn_l", "kn_r")
DIR_KEYS = ("po_r", "po_l", "bl_r", "bl_l", "kn_l", "kn_r")
TUP_KEYS = ("pel_rot", "sp", "nk", "clr", "cll")
SCL_KEYS = ("nk2", "rl_r", "rl_l", "bw_r", "bw_l")


def P(**kw):
    d = {}
    for k, v in kw.items():
        if k in VEC_KEYS:
            d[k] = Vector(v)
        elif k in TUP_KEYS:
            d[k] = tuple(float(x) for x in v)
        else:
            d[k] = float(v)
    return d


def pmod(base, **kw):
    d = {k: (v.copy() if isinstance(v, Vector) else v) for k, v in base.items()}
    d.update(P(**kw))
    return d


def plerp(a, b, t):
    out = {}
    for k in a:
        va, vb = a[k], b[k]
        if isinstance(va, Vector):
            v = va.lerp(vb, t)
            if k in DIR_KEYS and v.length > 1e-6:
                v = v.normalized()
            out[k] = v
        elif isinstance(va, tuple):
            out[k] = tuple(x + (y - x) * t for x, y in zip(va, vb))
        else:
            out[k] = va + (vb - va) * t
    return out


def sample_keys(keys, f):
    """keys: [(frame, params, ease_to_next)]"""
    if f <= keys[0][0]:
        return keys[0][1]
    for i in range(len(keys) - 1):
        f0, p0, mode = keys[i]
        f1, p1, _ = keys[i + 1]
        if f0 <= f <= f1:
            return plerp(p0, p1, ease_val((f - f0) / max(1.0, f1 - f0), mode))
    return keys[-1][1]


def override_blade(arm, side, d, w, roll):
    if w <= 1e-4:
        return
    upd()
    la = arm.pose.bones[f"lowerarm_{side}"].head
    hd = arm.pose.bones[f"hand_{side}"].head
    la_dir = (hd - la).normalized()
    base = (la_dir * 0.82 + d.normalized() * 0.18).normalized()
    aim_bone_world(arm, f"hand_{side}", base.lerp(d.normalized(), w).normalized(), roll_deg=roll)


def apply_params(arm, p):
    clear_pose(arm)
    pb = arm.pose.bones["pelvis"]
    rm = pb.bone.matrix_local.to_3x3().normalized()
    pr = p["pel_rot"]
    q = Euler((math.radians(pr[0]), math.radians(pr[1]), math.radians(pr[2])), "XYZ").to_quaternion()
    m = (q.to_matrix() @ rm).to_4x4()
    m.translation = p["pel"]
    pb.matrix = m
    upd()
    sp = p["sp"]
    for bn, fr in SPINE:
        set_world_delta_euler(arm, bn, sp[0] * fr, sp[1] * fr, sp[2] * fr)
    nk = p["nk"]
    set_world_delta_euler(arm, "neck_01", nk[0] * 0.40, nk[1] * 0.35, nk[2] * 0.40)
    if abs(p["nk2"]) > 1e-5:
        set_world_delta_euler(arm, "neck_02", p["nk2"], 0.0, 0.0)
    set_world_delta_euler(arm, "head", nk[0] * 0.60, nk[1] * 0.65, nk[2] * 0.60)
    set_world_delta_euler(arm, "clavicle_r", 0.0, p["clr"][0], p["clr"][1])
    set_world_delta_euler(arm, "clavicle_l", 0.0, p["cll"][0], p["cll"][1])
    upd()
    for s in ("r", "l"):
        sh = arm.pose.bones[f"upperarm_{s}"].head.copy()
        solve_arm_2bone_world(arm, s, p[f"wr_{s}"] - sh, p[f"po_{s}"].normalized(), p[f"bl_{s}"].normalized(),
                              blade_roll_deg=p[f"rl_{s}"])
        override_blade(arm, s, p[f"bl_{s}"], p[f"bw_{s}"], p[f"rl_{s}"])
    solve_leg_2bone_world(arm, "l", p["ft_l"], p["kn_l"].normalized())
    solve_leg_2bone_world(arm, "r", p["ft_r"], p["kn_r"].normalized())
    upd()


def key_all(arm, f):
    for pb in arm.pose.bones:
        pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
        if pb.name in ("root", "pelvis"):
            pb.keyframe_insert(data_path="location", frame=f)


def capture_basis(arm):
    return {pb.name: (pb.location.copy(), pb.rotation_quaternion.copy()) for pb in arm.pose.bones}


def blend_to_basis(arm, cap, w):
    if w <= 0.0:
        return
    for pb in arm.pose.bones:
        loc, rot = cap[pb.name]
        cur = pb.rotation_quaternion.copy()
        if cur.dot(rot) < 0.0:
            rot = -rot
        pb.rotation_quaternion = cur.slerp(rot, w)
        pb.location = pb.location.lerp(loc, w)
    upd()


def smooth01(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


# ----------------------------------------------------------------------------------------------------------------------
# Mesh evaluation helpers
# ----------------------------------------------------------------------------------------------------------------------
class BodyProbe:
    def __init__(self, mesh_obj):
        self.obj = mesh_obj
        names = {g.index: g.name for g in mesh_obj.vertex_groups}
        dom = []
        blade_w = []
        for v in mesh_obj.data.vertices:
            best = max(v.groups, key=lambda g: g.weight, default=None)
            dom.append(names[best.group] if best else "")
            blade_w.append(sum(g.weight for g in v.groups if names[g.group].startswith("blade_")))
        self.dom = np.array(dom)
        self.blade_w = np.array(blade_w)
        self.butt = np.isin(self.dom, ["pelvis", "thigh_l", "thigh_r", "thigh_twist_01_l", "thigh_twist_01_r", "spine_01"])
        self.blade = np.char.startswith(self.dom.astype(str), "blade_") | (self.blade_w > 0.3)
        uniq, cnt = np.unique(self.dom, return_counts=True)
        print("[PROBE_GROUPS]", dict(zip(uniq.tolist(), cnt.tolist())), "blade=", int(self.blade.sum()), flush=True)
        if not self.blade.any():
            self.blade = np.isin(self.dom, ["hand_l", "hand_r"])
        self.feet = np.isin(self.dom, ["foot_l", "foot_r", "ball_l", "ball_r"])

    def coords(self):
        dg = bpy.context.evaluated_depsgraph_get()
        ev = self.obj.evaluated_get(dg)
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co)
        ev.to_mesh_clear()
        return co.reshape(-1, 3)

    def stats(self):
        co = self.coords()
        z = co[:, 2]
        return {"min_all": float(z.min()), "min_butt": float(z[self.butt].min()), "min_blade": float(z[self.blade].min()),
                "min_feet": float(z[self.feet].min())}


# ----------------------------------------------------------------------------------------------------------------------
# Pose library
# ----------------------------------------------------------------------------------------------------------------------
def idle0_params(cap_world):
    breath2 = math.sin(-0.6)
    scan = math.sin(-0.4)
    pel_yaw = 5.0 + 2.2 * scan
    s_yaw = -4.0 + 3.2 * scan
    s_rol = 1.6 * math.sin(0.8)
    h_yaw = -(pel_yaw + s_yaw) * 0.85 + 7.0 * math.sin(0.5)
    h_rol = 4.8 * math.sin(-0.3)
    bl_r = (idle_mod.GUARD_BLADE_R + Vector((0.0, -0.04 * breath2, 0.0))).normalized()
    bl_l = (idle_mod.GUARD_BLADE_L + Vector((0.0, 0.04 * breath2, 0.0))).normalized()
    return P(pel=cap_world["pelvis"], pel_rot=(6.0, 0.0, pel_yaw), sp=(18.0, s_rol, s_yaw), nk=(-12.5, h_rol, h_yaw), nk2=0.0,
             clr=(5.0, -10.0), cll=(-5.0, 10.0), wr_r=cap_world["hand_r"], wr_l=cap_world["hand_l"],
             po_r=(-0.52, 0.48, -0.70), po_l=(0.52, 0.48, -0.70), bl_r=bl_r, bl_l=bl_l, rl_r=16.0, rl_l=-16.0, bw_r=0.0, bw_l=0.0,
             ft_l=idle_mod.GUARD_FOOT_L, ft_r=idle_mod.GUARD_FOOT_R, kn_l=(0.25, -0.96, 0.0), kn_r=(-0.25, -0.96, 0.0))


HUDDLE_BASE = P(
    pel=(0.0, 7.0, 16.0), pel_rot=(-16.0, 0.0, 0.0), sp=(80.0, 0.0, 0.0), nk=(58.0, 0.0, 0.0), nk2=26.0,
    clr=(9.0, -16.0), cll=(-9.0, 16.0),
    wr_r=(13.0, -37.0, 41.0), wr_l=(-13.0, -39.0, 34.0),
    po_r=(-0.70, 0.10, -0.70), po_l=(0.70, 0.10, -0.70),
    bl_r=(0.20, 0.97, -0.13), bl_l=(-0.20, 0.97, -0.10), rl_r=90.0, rl_l=-90.0, bw_r=1.0, bw_l=1.0,
    ft_l=(12.5, -37.0, 0.0), ft_r=(-12.5, -37.0, 0.0), kn_l=(0.22, -0.30, 1.0), kn_r=(-0.22, -0.30, 1.0),
)


def huddle_params(f, base):
    t = f / FPS
    ph = 2.0 * math.pi * (f / HUDDLE_N)
    b = math.sin(2.0 * ph)                       # 2 slow breaths per 4 s loop
    b2 = math.sin(2.0 * ph - 0.9)
    e = 0.0
    if 2.55 <= t <= 2.95:
        e = math.sin(math.pi * (t - 2.55) / 0.40) ** 2
    sh = e * math.sin(2.0 * math.pi * 11.0 * t)  # one faint 11 Hz shiver
    sp = base["sp"]
    nk = base["nk"]
    return pmod(base,
                sp=(sp[0] - 1.3 * b, sp[1] + 0.9 * sh, sp[2] + 0.5 * sh),
                nk=(nk[0] + 0.8 * b2, nk[1] + 1.3 * sh, nk[2]),
                clr=(base["clr"][0] + 1.5 * b + 1.0 * sh, base["clr"][1]),
                cll=(base["cll"][0] - 1.5 * b - 1.0 * sh, base["cll"][1]))


def solve_huddle_pelvis(arm, probe, base):
    lo, hi = 4.0, 40.0
    for _ in range(18):
        mid = 0.5 * (lo + hi)
        apply_params(arm, pmod(base, pel=(base["pel"].x, base["pel"].y, mid)))
        if probe.stats()["min_butt"] > 0.0:
            hi = mid
        else:
            lo = mid
    return hi


# ----------------------------------------------------------------------------------------------------------------------
# Attachments (cluster + limbs) — Blender authoring meshes
# ----------------------------------------------------------------------------------------------------------------------
def _add_crystal(bm, vc_layer, base, direction, length, radius, rng, tip_shift=0.0):
    d = direction.normalized()
    up = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
    a = d.cross(up).normalized()
    b = d.cross(a).normalized()
    sides = 6
    twist = rng.uniform(0, math.tau)
    rings = []
    for (h, rs) in ((-2.0, 1.0), (length * 0.70, 0.88)):
        ring = []
        for i in range(sides):
            ang = twist + math.tau * i / sides
            rr = radius * rs * rng.uniform(0.88, 1.08)
            ring.append(bm.verts.new(base + d * h + (a * math.cos(ang) + b * math.sin(ang)) * rr))
        rings.append(ring)
    tip = bm.verts.new(base + d * length + a * tip_shift)
    faces = []
    for i in range(sides):
        j = (i + 1) % sides
        faces.append(bm.faces.new((rings[0][i], rings[0][j], rings[1][j], rings[1][i])))
        faces.append(bm.faces.new((rings[1][i], rings[1][j], tip)))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    for fc in faces:
        for lp in fc.loops:
            h = (lp.vert.co - base).dot(d) / max(length, 1e-3)
            g = max(0.0, min(1.0, h))
            lp[vc_layer] = (g, rng.uniform(0.2, 1.0), 0.0, 1.0)
    return faces


def build_cluster_mesh(seed=11):
    """Dark faceted crystal backpack (~45 W x 35 D x 40 H cm). Local: +X outward from back, +Z up, Y lateral."""
    rng = random.Random(seed)
    bm = bmesh.new()
    vc = bm.loops.layers.color.new("Col")
    # Base shell hugging the back
    shell = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in shell["verts"]:
        x, y, z = v.co
        v.co = Vector((max(x, -0.30) * 11.5 + 5.5, y * 21.0, z * 19.0))
        v.co.x += 1.6 * math.sin(3.1 * y + 1.7 * z) + 2.2 * max(0.0, x)
    for fc in bm.faces:
        for lp in fc.loops:
            lp[vc] = (0.10, rng.uniform(0.2, 1.0), 0.0, 1.0)
    # Crystal clumps (blunt, backpack-like lump silhouette; depth <= ~30 cm)
    spec = [
        (V(15, 0, 4), V(1.0, 0.0, 0.40), 13, 5.6), (V(14, 8, 8), V(0.9, 0.35, 0.60), 11, 4.8),
        (V(14, -8, 8), V(0.9, -0.35, 0.60), 11.5, 4.8), (V(12, 13, -2), V(0.85, 0.65, 0.10), 9, 4.2),
        (V(12, -13, -2), V(0.85, -0.65, 0.15), 9.5, 4.2), (V(15, 4, -8), V(1.0, 0.15, -0.30), 10, 4.6),
        (V(15, -5, -9), V(1.0, -0.2, -0.40), 9, 4.2), (V(10, 4, 14), V(0.60, 0.15, 1.0), 8, 4.0),
        (V(10, -5, 13), V(0.65, -0.25, 1.0), 7.5, 3.8), (V(9, 16, 7), V(0.50, 0.85, 0.45), 6.5, 3.4),
        (V(9, -16, 7), V(0.50, -0.85, 0.40), 7, 3.4), (V(12, 0, -14), V(0.80, 0.0, -0.60), 7, 3.8),
        (V(16, 7, 1), V(1.0, 0.25, 0.10), 8, 3.4), (V(16, -7, 2), V(1.0, -0.3, 0.20), 7.5, 3.2),
        (V(8, 18, -9), V(0.40, 1.0, -0.20), 5, 2.8), (V(8, -18, -8), V(0.40, -1.0, -0.15), 5, 2.8),
        (V(11, 9, -13), V(0.7, 0.4, -0.6), 6, 3.2), (V(11, -9, -13), V(0.7, -0.4, -0.6), 6, 3.2),
        (V(13, 0, 12), V(0.85, 0.0, 0.55), 9, 4.4), (V(7, 0, 17), V(0.3, 0.0, 1.0), 5, 3.4),
    ]
    for base, d, L, r in spec:
        _add_crystal(bm, vc, base, d, L, r, rng, tip_shift=rng.uniform(-0.8, 0.8))
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("SM_MimicSprite_BackCrystalCluster")
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = False
    obj = bpy.data.objects.new("SM_MimicSprite_BackCrystalCluster", me)
    bpy.context.scene.collection.objects.link(obj)
    _uv_box(obj)
    return obj


def _uv_box(obj, scale=0.02):
    me = obj.data
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            if ax == 0:
                uv.data[li].uv = (co.y * scale, co.z * scale)
            elif ax == 1:
                uv.data[li].uv = (co.x * scale, co.z * scale)
            else:
                uv.data[li].uv = (co.x * scale, co.y * scale)


LIMB_SEGS = ((12.0, 28.0, 4.3, 3.6), (-12.0, 34.0, 3.5, 2.7), (-40.0, 20.0, 2.6, 1.3), (-110.0, 8.0, 1.3, 0.05))
LIMB_CHORD_DEG = 0.0  # filled at runtime


def limb_polyline():
    pts = [Vector((0, 0, 0))]
    for ang, L, _, _ in LIMB_SEGS:
        a = math.radians(ang)
        pts.append(pts[-1] + Vector((math.cos(a), 0.0, math.sin(a))) * L)
    return pts


def build_limb_mesh(seed=23):
    """3-segment arthropod crystal limb + hooked tip (~96 cm path). Pivot = proximal joint, along local +X."""
    rng = random.Random(seed)
    bm = bmesh.new()
    vc = bm.loops.layers.color.new("Col")
    pts = limb_polyline()
    sides = 8
    ybin = Vector((0, 1, 0))
    for si, (ang, L, r0, r1) in enumerate(LIMB_SEGS):
        p0, p1 = pts[si], pts[si + 1]
        d = (p1 - p0).normalized()
        nrm = ybin.cross(d).normalized()  # in XZ plane
        rings = []
        for h, r in ((0.0, r0), (0.45, (r0 + r1) * 0.5 * 1.12), (1.0, r1)):
            ring = []
            for i in range(sides):
                ang_i = math.tau * (i + 0.5) / sides
                off = nrm * math.cos(ang_i) * r + ybin * math.sin(ang_i) * r * 0.78
                ring.append(bm.verts.new(p0.lerp(p1, h) + off))
            rings.append(ring)
        new_faces = []
        for ra, rb in zip(rings[:-1], rings[1:]):
            for i in range(sides):
                j = (i + 1) % sides
                new_faces.append(bm.faces.new((ra[i], ra[j], rb[j], rb[i])))
        if si == len(LIMB_SEGS) - 1:
            tipv = bm.verts.new(p1 + d * 1.5)
            for i in range(sides):
                new_faces.append(bm.faces.new((rings[-1][i], rings[-1][(i + 1) % sides], tipv)))
        else:
            new_faces.append(bm.faces.new(list(rings[-1])))
        new_faces.append(bm.faces.new(list(reversed(rings[0]))))
        for fc in new_faces:
            for lp in fc.loops:
                lp[vc] = (0.25 + 0.75 * (si / 3.0), rng.uniform(0.2, 1.0), 0.0, 1.0)
        # dorsal crystal spurs
        for k in range(2 if si < 2 else 1):
            hpos = 0.3 + 0.4 * k
            base = p0.lerp(p1, hpos) + nrm * (r0 * 0.6)
            sd = (nrm * 1.0 + d * 0.55 + ybin * rng.uniform(-0.25, 0.25)).normalized()
            _add_crystal(bm, vc, base, sd, rng.uniform(5.0, 8.0) * (1.0 - 0.25 * si), r0 * 0.42, rng)
    # joints
    for ji, r in enumerate((5.0, 4.2, 3.4)):
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r)
        for v in res["verts"]:
            v.co = Vector((v.co.x, v.co.y * 0.85, v.co.z)) + pts[ji]
        jf = {f for v in res["verts"] for f in v.link_faces}
        for fc in jf:
            for lp in fc.loops:
                lp[vc] = (0.85, rng.uniform(0.2, 1.0), 0.0, 1.0)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("SM_MimicSprite_BackLimb")
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = False
    obj = bpy.data.objects.new("SM_MimicSprite_BackLimb", me)
    bpy.context.scene.collection.objects.link(obj)
    _uv_box(obj)
    return obj


def frame_from_xz(origin, x_dir, z_hint):
    x = x_dir.normalized()
    z = (z_hint - x * z_hint.dot(x)).normalized()
    y = z.cross(x).normalized()
    m = Matrix((x, y, z)).transposed()  # columns
    out = m.to_4x4()
    out.translation = origin
    return out


def back_surface_point(probe_rest_co, z_level, x_level=0.0):
    co = probe_rest_co
    sel = (np.abs(co[:, 0] - x_level) < 3.5) & (np.abs(co[:, 2] - z_level) < 3.0)
    return float(co[sel, 1].max())


def mesh_world_minz(obj, world_m):
    me = obj.data
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    M = np.array(world_m)
    w = co @ M[:3, :3].T + M[:3, 3]
    return float(w[:, 2].min()), w


# ----------------------------------------------------------------------------------------------------------------------
# Animation builders
# ----------------------------------------------------------------------------------------------------------------------
def new_action(arm, name, n_frames):
    act = bpy.data.actions.new(name=name)
    arm.animation_data_create()
    arm.animation_data.action = act
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start = 0
    sc.frame_end = n_frames
    return act


def build_huddle(arm, probe, base):
    act = new_action(arm, "A_MimicSprite_DisguiseHuddle", HUDDLE_N)
    sc = bpy.context.scene
    mins = {"min_all": 1e9, "min_butt": 1e9, "min_blade": 1e9, "min_feet": 1e9}
    maxs_butt = -1e9
    for f in range(HUDDLE_N + 1):
        sc.frame_set(f)
        apply_params(arm, huddle_params(f, base))
        if f % 6 == 0:
            st = probe.stats()
            for k in mins:
                mins[k] = min(mins[k], st[k])
            maxs_butt = max(maxs_butt, st["min_butt"])
        key_all(arm, f)
    mins["max_butt_gap"] = maxs_butt
    return act, mins


def awaken_keys(H0, IDLE0):
    """V2 Predator Eruption Awaken (72f / 1.200s @ 60fps — ZERO butt-sitting, ZERO frog-squat!):
    - f=0  (0.000s): Coiled low athletic predator crouch matching ResearcherSnap end silhouette
                     (pel_z = 52 cm, head_z ~104 cm, feet solidly planted on Z=0, arms bursting outward)
    - f=16 (0.267s): Explosive rise to FULL TOWERING STANDING SHRIEK (pel_z = 77.5 cm, head_z ~138 cm),
                     chest thrust open, twin crystal scythes flared wide & high!
    - f=26 (0.433s): 0.17 s horror hold at shriek apex with tense tremor
    - f=42 (0.700s): Aggressive drop into combat guard & twin-blade downward-forward slash lock
    - f=56 (0.933s): Elastic athletic settle
    - f=72 (1.200s): Exact slerp lock into A_MimicSprite_Idle Frame 0 (pel_z = 73.5 cm, head_z = 129.1 cm)!"""
    coil_erupt = P(
        pel=(0.0, 2.0, 52.0), pel_rot=(16.0, 0.0, 8.0), sp=(32.0, -4.0, 12.0),
        nk=(-18.0, -10.0, 10.0), nk2=-4.0,
        clr=(12.0, -12.0), cll=(-12.0, 12.0),
        wr_r=(-30.0, -16.0, 74.0), wr_l=(30.0, -16.0, 74.0),
        po_r=(-0.55, 0.55, -0.62), po_l=(0.55, 0.55, -0.62),
        bl_r=(-0.64, 0.45, 0.62), bl_l=(0.64, 0.45, 0.62),
        rl_r=18.0, rl_l=-18.0, bw_r=0.55, bw_l=0.55,
        ft_l=(18.5, -10.0, 0.0), ft_r=(-18.5, 10.0, 0.0),
        kn_l=(0.28, -0.94, 0.14), kn_r=(-0.28, -0.94, 0.14),
    )
    shriek_rise = P(
        pel=(0.0, -1.0, 77.5), pel_rot=(-6.0, 0.0, 2.0), sp=(-16.0, 0.0, -2.0),
        nk=(-34.0, 4.0, 0.0), nk2=-8.0,
        clr=(18.0, -4.0), cll=(-18.0, 4.0),
        wr_r=(-52.0, -2.0, 114.0), wr_l=(52.0, -2.0, 114.0),
        po_r=(-0.34, 0.74, -0.58), po_l=(0.34, 0.74, -0.58),
        bl_r=(-0.74, -0.14, 0.66), bl_l=(0.74, -0.14, 0.66),
        rl_r=22.0, rl_l=-22.0, bw_r=0.60, bw_l=0.60,
        ft_l=(20.0, -12.0, 0.0), ft_r=(-20.0, 13.0, 0.0),
        kn_l=(0.25, -0.96, 0.0), kn_r=(-0.25, -0.96, 0.0),
    )
    shriek_hold = pmod(
        shriek_rise,
        pel=(0.0, -2.0, 76.0), sp=(-12.0, -2.5, 3.0), nk=(-30.0, -5.0, -3.0),
        wr_r=(-54.0, -6.0, 118.0), wr_l=(54.0, -6.0, 116.0),
    )
    slash_snap = pmod(
        IDLE0,
        pel=(0.0, -3.0, 69.5), pel_rot=(10.0, 0.0, 5.0), sp=(24.0, 1.5, -5.0),
        nk=(-16.0, 4.0, 3.0), nk2=0.0,
        clr=(6.0, -12.0), cll=(-6.0, 12.0),
        wr_r=(-34.0, -26.0, 78.0), wr_l=(34.0, -26.0, 78.0),
        po_r=(-0.55, 0.45, -0.70), po_l=(0.55, 0.45, -0.70),
        bl_r=(-0.42, -0.82, -0.38), bl_l=(0.42, -0.82, -0.38),
        rl_r=16.0, rl_l=-16.0, bw_r=0.45, bw_l=0.45,
        ft_l=idle_mod.GUARD_FOOT_L, ft_r=idle_mod.GUARD_FOOT_R,
        kn_l=(0.25, -0.96, 0.0), kn_r=(-0.25, -0.96, 0.0),
    )
    guard_settle = pmod(
        IDLE0,
        pel=(IDLE0["pel"].x, IDLE0["pel"].y - 1.0, IDLE0["pel"].z - 1.5),
        sp=(20.0, 1.0, -4.0),
    )
    return [
        (0, coil_erupt, "whip_snap"),
        (AWAKEN_SHRIEK_F, shriek_rise, "out_settle"),
        (26, shriek_hold, "in_coil"),
        (42, slash_snap, "out_settle"),
        (56, guard_settle, "smooth"),
        (AWAKEN_N, IDLE0, "smooth"),
    ]


def build_awaken(arm, probe, H0, IDLE0, idle_cap):
    act = new_action(arm, "A_MimicSprite_DisguiseAwaken", AWAKEN_N)
    keys = awaken_keys(H0, IDLE0)
    sc = bpy.context.scene
    min_all = 1e9
    for f in range(AWAKEN_N + 1):
        sc.frame_set(f)
        apply_params(arm, sample_keys(keys, f))
        blend_to_basis(arm, idle_cap, smooth01((f - 58) / float(AWAKEN_N - 58)))
        if f % 3 == 0 or f == AWAKEN_N:
            min_all = min(min_all, probe.stats()["min_all"])
        key_all(arm, f)
    return act, {"min_all": min_all}


BURN_STRIDE_BACK = 16.0
BURN_STRIDE_FRONT = -4.0


def burn_feet(f):
    """In-place treadmill backward retreat (feet slide forward in stance, swing backward), 100 cm/s for 0.40-1.20 s."""
    L0 = Vector(idle_mod.GUARD_FOOT_L)
    R0 = Vector(idle_mod.GUARD_FOOT_R)
    xl, xr = 20.0, -20.0
    if f <= 24:
        t = smooth01(f / 24.0)
        return Vector((L0.x + (xl - L0.x) * t, L0.y, 0.0)), Vector((R0.x + (xr - R0.x) * t, R0.y, 0.0))

    def foot(start_swing, f, swing_from):
        # cycles of 24 frames: swing 12 -> stance 12 (start_swing=True) or stance 12 -> swing 12
        rel = f - 24
        seg = int(rel // 12)
        u = (rel - seg * 12) / 12.0
        swing = (seg % 2 == 0) if start_swing else (seg % 2 == 1)
        if swing:
            y0 = swing_from if (start_swing and seg == 0) else BURN_STRIDE_FRONT
            y = y0 + (BURN_STRIDE_BACK - y0) * smooth01(u)
            z = 7.0 * math.sin(math.pi * u)
        else:
            y = BURN_STRIDE_BACK + (BURN_STRIDE_FRONT - BURN_STRIDE_BACK) * u
            z = 0.0
        return y, z

    if f >= BURN_N:
        yl, zl = BURN_STRIDE_FRONT, 0.0
        yr, zr = BURN_STRIDE_BACK, 0.0
    else:
        yl, zl = foot(True, f, L0.y)
        yr, zr = foot(False, f, R0.y)
    return Vector((xl, yl, zl)), Vector((xr, yr, zr))


def burn_keys(IDLE0):
    recoil = pmod(IDLE0, pel=(0.0, 6.0, 68.0), pel_rot=(-8.0, 0.0, 10.0), sp=(-14.0, 8.0, 20.0), nk=(-22.0, 10.0, 38.0),
                  clr=(16.0, -6.0), cll=(-16.0, 6.0),
                  wr_r=(-8.0, -28.0, 128.0), wr_l=(10.0, -26.0, 120.0), po_r=(-0.8, 0.1, -0.5), po_l=(0.8, 0.1, -0.5),
                  bl_r=(-0.35, -0.25, 0.90), bl_l=(0.45, -0.25, 0.86), rl_r=10.0, rl_l=-10.0, bw_r=0.6, bw_l=0.6)
    writhe_a = pmod(recoil, pel=(3.0, 8.0, 64.0), pel_rot=(2.0, -6.0, -16.0), sp=(18.0, 16.0, -36.0), nk=(8.0, 22.0, -30.0),
                    wr_r=(-44.0, -6.0, 116.0), wr_l=(14.0, -30.0, 100.0), bl_r=(-0.62, -0.15, 0.77), bl_l=(0.55, -0.62, 0.55),
                    po_r=(-0.6, 0.5, -0.6), po_l=(0.85, 0.2, -0.45))
    writhe_b = pmod(recoil, pel=(-3.0, 8.0, 62.0), pel_rot=(4.0, 6.0, 15.0), sp=(24.0, -15.0, 33.0), nk=(12.0, -20.0, 28.0),
                    wr_r=(-14.0, -30.0, 98.0), wr_l=(44.0, -4.0, 114.0), bl_r=(-0.55, -0.62, 0.55), bl_l=(0.62, -0.15, 0.77),
                    po_r=(-0.85, 0.2, -0.45), po_l=(0.6, 0.5, -0.6))
    writhe_c = pmod(recoil, pel=(1.0, 7.0, 60.0), pel_rot=(6.0, -3.0, -6.0), sp=(30.0, 8.0, -12.0), nk=(6.0, 10.0, -12.0),
                    wr_r=(-12.0, -24.0, 118.0), wr_l=(12.0, -24.0, 116.0), bl_r=(-0.30, -0.10, 0.95), bl_l=(0.30, -0.10, 0.95),
                    rl_r=0.0, rl_l=0.0)
    hunch_1 = pmod(writhe_c, pel=(-1.0, 6.0, 58.0), pel_rot=(8.0, 3.0, 5.0), sp=(34.0, -6.0, 10.0), nk=(2.0, -8.0, 10.0),
                   wr_r=(-14.0, -26.0, 112.0), wr_l=(10.0, -22.0, 118.0))
    hunch_2 = pmod(writhe_c, pel=(1.0, 6.0, 58.0), pel_rot=(8.0, -3.0, -4.0), sp=(32.0, 5.0, -8.0), nk=(0.0, 6.0, -6.0),
                   wr_r=(-10.0, -24.0, 116.0), wr_l=(14.0, -26.0, 110.0))
    guard_end = pmod(IDLE0, pel=(0.0, 6.0, 60.0), pel_rot=(8.0, 0.0, 0.0), sp=(30.0, 0.0, 0.0), nk=(-6.0, 0.0, 0.0),
                     wr_r=(-30.0, -24.0, 84.0), wr_l=(30.0, -24.0, 84.0), po_r=(-0.6, 0.45, -0.65), po_l=(0.6, 0.45, -0.65),
                     bl_r=(-0.35, -0.85, -0.30), bl_l=(0.35, -0.85, -0.30))
    return [
        (0, IDLE0, "whip_snap"),
        (7, recoil, "smooth"),
        (16, writhe_a, "smooth"),
        (26, writhe_b, "smooth"),
        (37, writhe_c, "smooth"),
        (49, hunch_1, "smooth"),
        (61, hunch_2, "smooth"),
        (BURN_N, guard_end, "smooth"),
    ]


def build_burn(arm, probe, IDLE0, idle_cap):
    act = new_action(arm, "A_MimicSprite_BurnRetreat", BURN_N)
    keys = burn_keys(IDLE0)
    sc = bpy.context.scene
    min_all = 1e9
    pel_y = []
    for f in range(BURN_N + 1):
        sc.frame_set(f)
        p = sample_keys(keys, f)
        fl, fr = burn_feet(f)
        p = pmod(p, ft_l=tuple(fl), ft_r=tuple(fr))
        apply_params(arm, p)
        blend_to_basis(arm, idle_cap, 1.0 - smooth01(f / 6.0))
        pel_y.append(arm.pose.bones["pelvis"].head.y)
        if f % 3 == 0 or f == BURN_N:
            min_all = min(min_all, probe.stats()["min_feet"])
        key_all(arm, f)
    disp_treadmill = (BURN_STRIDE_BACK - BURN_STRIDE_FRONT) / (12.0 / FPS) * ((BURN_N - 24) / FPS)
    return act, {"min_feet": min_all, "pelvis_back_shift_cm": round(pel_y[-1] - pel_y[0], 2),
                 "treadmill_speed_cms": round((BURN_STRIDE_BACK - BURN_STRIDE_FRONT) / (12.0 / FPS), 2),
                 "treadmill_window_s": [round(24 / FPS, 3), round(BURN_N / FPS, 3)],
                 "treadmill_displacement_cm": round(disp_treadmill, 2)}


# ----------------------------------------------------------------------------------------------------------------------
# Preview renders (Workbench)
# ----------------------------------------------------------------------------------------------------------------------
def setup_preview_scene():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "OBJECT"
    sc.render.resolution_x = 420
    sc.render.resolution_y = 420
    sc.render.film_transparent = False
    if "QA_Floor" not in bpy.data.objects:
        bpy.ops.mesh.primitive_plane_add(size=600.0, location=(0.0, 0.0, 0.0))
        fl = bpy.context.active_object
        fl.name = "QA_Floor"
        fl.color = (0.25, 0.25, 0.27, 1.0)
    cd = bpy.data.cameras.new("QA_Cam")
    cd.lens = 40
    cam = bpy.data.objects.new("QA_Cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def render_sheet(cam, shots, out_png, cols):
    sc = bpy.context.scene
    w, h = sc.render.resolution_x, sc.render.resolution_y
    rows = int(math.ceil(len(shots) / cols))
    canvas = np.zeros((h * rows, w * cols, 4), dtype=np.float32)
    canvas[:, :, 3] = 1.0
    tmp = REVIEW_DIR / "_tmp"
    tmp.mkdir(exist_ok=True)
    for i, (act, fr, loc, tgt, arm) in enumerate(shots):
        arm.animation_data.action = act
        sc.frame_set(fr)
        upd()
        cam.location = loc
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        p = tmp / f"s{i}.png"
        sc.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(str(p))
        r = rows - 1 - i // cols
        c = i % cols
        canvas[r * h:(r + 1) * h, c * w:(c + 1) * w, :] = np.array(im.pixels[:], dtype=np.float32).reshape((h, w, 4))
        bpy.data.images.remove(im)
        p.unlink(missing_ok=True)
    si = bpy.data.images.new("sheet", width=w * cols, height=h * rows, alpha=False)
    si.pixels.foreach_set(canvas.ravel())
    si.filepath_raw = str(out_png)
    si.file_format = "PNG"
    si.save()
    bpy.data.images.remove(si)


# ----------------------------------------------------------------------------------------------------------------------
def export_static(obj, path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types={"MESH"}, global_scale=1.0,
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", axis_forward="-Y", axis_up="Z",
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)


def mat_list(m):
    return [[round(m[r][c], 6) for c in range(4)] for r in range(4)]


def main():
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = bpy.data.objects["SK_MimicSprite_Armature"]
    body = bpy.data.objects["SK_MimicSprite"]
    sc = bpy.context.scene
    sc.render.fps = FPS
    probe = BodyProbe(body)

    # --- exact Idle frame-0 capture (same function that produced the imported A_MimicSprite_Idle.fbx) ---
    idle_mod.export_action_fbx = lambda *_a, **_k: None
    act_idle = idle_mod.build_imposing_idle_v2(arm)
    arm.animation_data.action = act_idle
    sc.frame_set(0)
    upd()
    idle_cap = capture_basis(arm)
    cap_world = {"pelvis": arm.pose.bones["pelvis"].head.copy(), "hand_r": arm.pose.bones["hand_r"].head.copy(),
                 "hand_l": arm.pose.bones["hand_l"].head.copy()}
    IDLE0 = idle0_params(cap_world)
    arm.animation_data.action = None

    # --- rest-pose data for attachments ---
    clear_pose(arm)
    upd()
    rest_co = probe.coords()
    B_rest = arm.matrix_world @ arm.pose.bones[ATTACH_BONE].matrix.copy()

    # --- huddle: solve butt contact ---
    pel_z = solve_huddle_pelvis(arm, probe, HUDDLE_BASE)
    H = pmod(HUDDLE_BASE, pel=(HUDDLE_BASE["pel"].x, HUDDLE_BASE["pel"].y, pel_z))
    apply_params(arm, huddle_params(0, H))
    B_huddle = arm.matrix_world @ arm.pose.bones[ATTACH_BONE].matrix.copy()
    huddle_co = probe.coords()

    # --- attachments ---
    cluster = build_cluster_mesh()
    limb = build_limb_mesh()
    y_back = back_surface_point(rest_co, 119.0)
    clus_origin = Vector((0.0, y_back - 1.2, 119.0))
    W_cluster = frame_from_xz(clus_origin, Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.17, 0.985)))
    rest_to_huddle = B_huddle @ B_rest.inverted()
    huddle_to_rest = rest_to_huddle.inverted()

    limb_slots = {
        "upper_l": (Vector((5.0, 11.0, 9.0)), +1), "lower_l": (Vector((4.0, 15.0, -5.0)), +1),
        "upper_r": (Vector((5.0, -11.0, 9.0)), -1), "lower_r": (Vector((4.0, -15.0, -5.0)), -1),
    }
    pts = limb_polyline()
    chord = pts[-1] - pts[0]
    chord_deg = math.degrees(math.atan2(chord.z, chord.x))  # negative: tip lies below local X
    # spine reference (huddle world) for folding along the curved back
    sp2_h = arm.pose.bones["spine_02"].head.copy()
    pel_h = arm.pose.bones["pelvis"].head.copy()
    sp2_back = (arm.pose.bones["spine_02"].matrix.to_3x3() @ arm.pose.bones["spine_02"].bone.matrix_local.to_3x3().inverted()
                @ Vector((0.0, 1.0, 0.0))).normalized()
    W_fold, W_unfold, fold_minz = {}, {}, {}
    for name, (loc_c, s) in limb_slots.items():
        piv_rest = W_cluster @ loc_c
        piv_h = rest_to_huddle @ piv_rest
        upper = name.startswith("upper")
        lat_h = (rest_to_huddle.to_3x3() @ Vector((float(s), 0.0, 0.0))).normalized()
        best = None
        # target on the real (curved) huddle back surface at lower-back level beside the spine
        probe_c = sp2_h.lerp(pel_h, 0.6) + lat_h * (9.0 if upper else 15.0)
        d2 = np.linalg.norm(huddle_co - np.array(probe_c), axis=1)
        cand = huddle_co[d2 < 14.0]
        tgt = Vector(cand[np.argmax(cand @ np.array(sp2_back))]) + sp2_back * 1.5
        c0 = (tgt - piv_h).normalized()
        n_out = (rest_to_huddle.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
        z00 = (n_out - c0 * n_out.dot(c0)).normalized()
        for beta in range(0, 62, 2):
            b = math.radians(beta)
            c = c0 * math.cos(b) + z00 * math.sin(b)  # lift the chord off the back just enough to clear the floor
            z0 = (n_out - c * n_out.dot(c)).normalized()
            a = math.radians(-chord_deg)
            xd = c * math.cos(a) + z0 * math.sin(a)
            zd = z0 * math.cos(a) - c * math.sin(a)
            Wh = frame_from_xz(piv_h, xd, zd)
            mz, _ = mesh_world_minz(limb, Wh)
            best = (Wh, mz, beta)
            if mz >= 0.8:
                break
        Wh, mz, dw = best
        W_fold[name] = huddle_to_rest @ Wh
        fold_minz[name] = {"huddle_min_z_cm": round(mz, 2), "lift_off_back_deg": dw}
        # unfolded (rest/standing world) — spider legs spread above / around the shoulders, knees up, hooks down
        if upper:
            xd = Vector((0.62 * s, -0.40, 0.68))
        else:
            xd = Vector((0.93 * s, 0.30, 0.12))
        W_unfold[name] = frame_from_xz(piv_rest, xd, Vector((0.0, 0.0, 1.0)))
    cmz, _ = mesh_world_minz(cluster, rest_to_huddle @ W_cluster)

    # --- animations ---
    act_h, h_stats = build_huddle(arm, probe, H)
    H0 = huddle_params(0, H)
    act_a, a_stats = build_awaken(arm, probe, H0, IDLE0, idle_cap)
    act_b, b_stats = build_burn(arm, probe, IDLE0, idle_cap)

    # --- preview objects parented to the bone ---
    arm.animation_data.action = None
    clear_pose(arm)
    upd()
    prev_objs = []
    clus_prev = cluster.copy()
    clus_prev.data = cluster.data
    sc.collection.objects.link(clus_prev)
    clus_prev.parent = arm
    clus_prev.parent_type = "BONE"
    clus_prev.parent_bone = ATTACH_BONE
    clus_prev.matrix_world = W_cluster
    clus_prev.color = (0.12, 0.10, 0.18, 1.0)
    prev_objs.append(clus_prev)
    limb_fold_prev, limb_unfold_prev = [], []
    for name in limb_slots:
        for store, Wd, col in ((limb_fold_prev, W_fold[name], (0.18, 0.12, 0.26, 1.0)), (limb_unfold_prev, W_unfold[name], (0.55, 0.2, 0.9, 1.0))):
            o = limb.copy()
            o.data = limb.data
            sc.collection.objects.link(o)
            o.parent = arm
            o.parent_type = "BONE"
            o.parent_bone = ATTACH_BONE
            o.matrix_world = Wd
            o.color = col
            store.append(o)
    body.color = (0.55, 0.62, 0.75, 1.0)
    cluster.hide_render = True
    limb.hide_render = True

    cam = setup_preview_scene()
    for o in limb_unfold_prev:
        o.hide_render = True
    shots = [
        (act_h, 0, (0, -230, 70), (0, -12, 34), arm), (act_h, 0, (230, -20, 60), (0, -12, 34), arm),
        (act_h, 0, (0, 230, 80), (0, -6, 36), arm), (act_h, 0, (150, -170, 120), (0, -12, 34), arm),
        (act_a, 0, (190, -190, 100), (0, -6, 65), arm), (act_a, AWAKEN_SHRIEK_F, (210, -210, 115), (0, -6, 85), arm),
        (act_a, 42, (210, -210, 110), (0, -6, 80), arm), (act_a, AWAKEN_N, (210, -210, 110), (0, -6, 80), arm),
    ]
    render_sheet(cam, shots, REVIEW_DIR / "MimicCaller_Disguise_Huddle_Awaken_QA.png", 4)
    for o in limb_fold_prev:
        o.hide_render = True
    for o in limb_unfold_prev:
        o.hide_render = False
    shots_b = [
        (act_b, 7, (200, -200, 110), (0, 0, 80), arm), (act_b, 16, (200, -200, 110), (0, 0, 80), arm),
        (act_b, 26, (200, -200, 110), (0, 0, 80), arm), (act_b, 37, (200, -200, 110), (0, 0, 80), arm),
        (act_b, 49, (240, 0, 100), (0, 0, 70), arm), (act_b, 61, (240, 0, 100), (0, 0, 70), arm),
        (act_b, BURN_N, (200, -200, 110), (0, 0, 80), arm), (act_a, AWAKEN_N, (0, 230, 150), (0, 0, 110), arm),
    ]
    render_sheet(cam, shots_b, REVIEW_DIR / "MimicCaller_Disguise_Burn_Unfold_QA.png", 4)

    report = {
        "feature": "MimicCaller_Disguise_V1_20261211",
        "attach_bone": ATTACH_BONE,
        "blender_space": "Z-up cm, character faces -Y, +X = character left",
        "B_rest_attach_bone": mat_list(B_rest),
        "cluster_world_rest": mat_list(W_cluster),
        "limbs_folded_world_rest": {k: mat_list(v) for k, v in W_fold.items()},
        "limbs_unfolded_world_rest": {k: mat_list(v) for k, v in W_unfold.items()},
        "folded_limb_huddle_clearance": fold_minz,
        "cluster_huddle_min_z_cm": round(cmz, 2),
        "limb_path_length_cm": round(sum(s[1] for s in LIMB_SEGS), 2),
        "limb_tris": len(limb.data.polygons), "cluster_tris": len(cluster.data.polygons),
        "huddle_pelvis_z_cm": round(pel_z, 3),
        "rest_heads": {b.name: [round(x, 4) for x in b.head_local] for b in arm.data.bones},
        "cluster_local_bbox": [[round(min(v.co[i] for v in cluster.data.vertices), 3) for i in range(3)],
                               [round(max(v.co[i] for v in cluster.data.vertices), 3) for i in range(3)]],
        "limb_local_bbox": [[round(min(v.co[i] for v in limb.data.vertices), 3) for i in range(3)],
                            [round(max(v.co[i] for v in limb.data.vertices), 3) for i in range(3)]],
        "anims": {
            "A_MimicSprite_DisguiseHuddle": {"frames": HUDDLE_N, "length_s": HUDDLE_N / FPS, "loop": True,
                                             "breaths": 2, "shiver_window_s": [2.55, 2.95], "contact": h_stats},
            "A_MimicSprite_DisguiseAwaken": {"frames": AWAKEN_N, "length_s": round(AWAKEN_N / FPS, 4),
                                             "start_pose": "athletic predator crouch matching ResearcherSnap end (pel_z=52cm, zero butt-sit)",
                                             "shriek_peak_s": round(AWAKEN_SHRIEK_F / FPS, 4),
                                             "shriek_hold_end_s": round(26 / FPS, 4), "slash_snap_s": round(42 / FPS, 4),
                                             "end_pose": "exact A_MimicSprite_Idle frame 0 (slerp-locked 0.97-1.20 s)",
                                             "contact": a_stats},
            "A_MimicSprite_BurnRetreat": {"frames": BURN_N, "length_s": BURN_N / FPS, "root_motion": False,
                                          "recoil_peak_s": round(7 / FPS, 4), "writhe_s": [round(7 / FPS, 3), round(37 / FPS, 3)],
                                          "start_pose": "exact A_MimicSprite_Idle frame 0 (blend-locked 0-0.10 s)", **b_stats},
        },
    }
    if PREVIEW_ONLY:
        (OUT_DIR / "disguise_preview_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("[DISGUISE_PREVIEW_DONE]", json.dumps(report["anims"], indent=1), json.dumps(fold_minz), flush=True)
        return

    # --- exports ---
    for act, n, name in ((act_h, HUDDLE_N, "A_MimicSprite_DisguiseHuddle"), (act_a, AWAKEN_N, "A_MimicSprite_DisguiseAwaken"),
                         (act_b, BURN_N, "A_MimicSprite_BurnRetreat")):
        arm.animation_data.action = act
        sc.frame_start = 0
        sc.frame_end = n
        export_action_fbx(arm, OUT_ANIM / f"{name}.fbx")
    export_static(cluster, OUT_MESH / "SM_MimicSprite_BackCrystalCluster.fbx")
    export_static(limb, OUT_MESH / "SM_MimicSprite_BackLimb.fbx")

    # huddle body for charred remains (blades flagged for removal)
    tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in body.data.loop_triangles], dtype=np.int32) \
        if body.data.loop_triangles else None
    if tris is None:
        body.data.calc_loop_triangles()
        tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in body.data.loop_triangles], dtype=np.int32)
    arm.animation_data.action = act_h
    sc.frame_set(0)
    upd()
    bones_w = {b: np.array(arm.pose.bones[b].head) for b in ("pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05",
                                                               "neck_01", "head", "lowerarm_l", "lowerarm_r", "hand_l", "hand_r",
                                                               "calf_l", "calf_r", "foot_l", "foot_r", "thigh_l", "thigh_r")}
    np.savez_compressed(PROPS_DIR / "huddle_body_pose.npz", verts=probe.coords(), tris=tris, blade=probe.blade,
                        dom=probe.dom.astype("U24"), **{f"bone_{k}": v for k, v in bones_w.items()})

    report["exports"] = {
        "anims": [str(OUT_ANIM / f"{n}.fbx") for n in ("A_MimicSprite_DisguiseHuddle", "A_MimicSprite_DisguiseAwaken", "A_MimicSprite_BurnRetreat")],
        "cluster_fbx": str(OUT_MESH / "SM_MimicSprite_BackCrystalCluster.fbx"),
        "limb_fbx": str(OUT_MESH / "SM_MimicSprite_BackLimb.fbx"),
        "huddle_npz": str(PROPS_DIR / "huddle_body_pose.npz"),
        "qa_sheets": [str(REVIEW_DIR / "MimicCaller_Disguise_Huddle_Awaken_QA.png"), str(REVIEW_DIR / "MimicCaller_Disguise_Burn_Unfold_QA.png")],
    }
    (OUT_DIR / "disguise_authoring_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_DIR / "MimicSprite_Disguise_Master.blend"), copy=True)
    print("[DISGUISE_AUTHOR_DONE]", json.dumps(report["anims"], indent=1), flush=True)


if __name__ == "__main__":
    main()
