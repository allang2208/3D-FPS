"""Step 1 (Model R3 — Curved Class-A CAD): Blender 5.1 hard-surface & organic-curve CAD build of the M1911
legendary body "DEADEYE BOUNTY" (死眼赏金 · 纯色象牙白 R3 弧线精修版).

Major R3 geometry upgrades over R2:
  1. True curved circular-dome 1911 slide cross-section (34-vert C1-tangent elliptical dome + rolled bottom rail,
     zero octagonal flat-chamfer folds!)
  2. Smooth tangent-continuous circular arc fillets (fillet_poly) on EVERY upper slide cutout:
     - Rounded trapezoid front bridge windows (R=2.5 mm) & stadium top slot (R=3.2 mm)
     - Sweeping concave fillets (R=3.2 mm) flowing from diagonal strut -> waist -> mid arch hoop -> rear slide step
     - Deep stadium 3-port compensator cuts + curved muzzle nose rim + concentric nickel muzzle bushing & checkered plug
     - Rounded lowered/flared right ejection port + rounded stadium right waist window
     - Forward-tilted cocking serrations starting cleanly right behind the 7th round (no awkward blank box!)
  3. Sleek scalloped witness bezel (NO giant flat yellow slab!): narrow contoured pill gold frame + dark recessed
     blued-steel spandrels + 7 individual turned gold collar rings + 7 high-res 48-seg domed .45 ACP brass bases +
     7 miniature curved jewel-cup bezels cradling smooth amber Deadeye pips along the royal-blue upper waist rail
  4. Precision curved sights: 64-seg smooth toroidal curved gold peep ring on a dome-hugging swept-wing dovetail
     saddle + curved swept-back ramped gold front blade on a flush dovetail foot
  5. Curved extended dust cover (R=2.2 mm rolled under-belly, curved nose, 3-seg cove channel lip, curved rail ramp)
  6. Brand-new sculpted Class-A pillowed curved ivory grip panels (retiring flattened DE_Walnut_Live completely!):
     exact live frame contour + convex elliptical palm swell + 8-ring silky rolled perimeter edge + left thumb scoop +
     jewelry-grade sculpted 3D Sheriff Star with filleted integrated ball finials + 3D countersunk gold bushings &
     curved domed slotted screws

Coordinate system = live SK_N9_Manny.fbx world (metres, 1 mm = 0.001):
  forward/muzzle = -Y | up = +Z | left (slide-stop side) = +X | right (ejection) = -X.
"""
import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

MM = 0.001
PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227")
REF_FBX = PROD / "RefExport" / "SK_N9_Manny.fbx"
OUT_DIR = PROD / "Model_R3"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911DeadeyeBounty_20261227\Model_R3")
OUT_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Key dimensions (mm) — locked to live SK_N9_Manny & Concept Grip_B_Ivory
# ---------------------------------------------------------------------------
SW = 12.79          # slide half width
S_TOP = 42.50       # curved circular 1911 dome crest
S_ARCH_Z = 33.80    # C1-tangent height where flat sides roll into curved dome
S_BOT = 14.19       # slide bottom rail
BORE_Z = 29.00
Y_REAR = 51.10      # slide rear face
Y_FRONT = -215.00   # compensator front face (+59.1 mm past factory -155.9 mm)
Y_COMP_R = -172.00  # compensator rear face
WALL_IN = 10.05     # open-section wall inner X
WAIST_TOP = 32.80   # low waist top Z (clean vertical wall below curved dome)
BARREL_R = 7.15
BORE_R = 5.72
ROD_Z = 18.20
DC_TOP = 14.12      # flush with live frame rail seat
DC_BOT = 0.89       # exact live dust cover bottom
DC_W = 11.45        # exact live dust cover half width
DC_CUT_Y = -63.50   # clean cutoff of live dust cover front
SIGHT_Z = 45.20     # crisp coaxial ghost-ring center & slim target front post bead center!
TALLY_Y = [-98.5 + i * 11.4 for i in range(7)]  # 7 bold .45 ACP bases [-98.5 .. -30.1]
TALLY_Z = 25.30
PIP_Z = 31.15


def build_curved_slide_xz():
    """True C1-tangent curved circular-dome Colt 1911 slide profile with rolled bottom rail corners."""
    pts = []
    r_bot = 0.72
    # Bottom-left (-SW) rolled corner: 180 -> 270 deg
    for k in range(5):
        a = math.radians(180.0 + 90.0 * k / 4.0)
        pts.append((-SW + r_bot + r_bot * math.cos(a), S_BOT + r_bot + r_bot * math.sin(a)))
    # Bottom-right (+SW) rolled corner: 270 -> 360 deg
    for k in range(5):
        a = math.radians(270.0 + 90.0 * k / 4.0)
        pts.append((SW - r_bot + r_bot * math.cos(a), S_BOT + r_bot + r_bot * math.sin(a)))
    # Right side up to S_ARCH_Z -> smooth 24-segment circular-elliptical 1911 dome arch -> left side!
    h_arch = S_TOP - S_ARCH_Z
    n_arch = 24
    for k in range(n_arch + 1):
        th = math.pi * k / n_arch
        pts.append((SW * math.cos(th), S_ARCH_Z + h_arch * math.sin(th)))
    return pts


def slide_dome_z(x):
    """Exact height of the curved 1911 slide dome at horizontal coordinate x (mm)."""
    t = min(1.0, abs(x) / SW)
    return S_ARCH_Z + (S_TOP - S_ARCH_Z) * math.sqrt(max(0.0, 1.0 - t * t))


SLIDE_XZ = build_curved_slide_xz()

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------------------------------------------------------------------------
# Preview material roles (reused by Step 2 4K shader/bake routing)
# ---------------------------------------------------------------------------
ROLE_DEFS = {
    "DE_BLUED":  ((0.068, 0.118, 0.235, 1), 0.82, 0.24, None),
    "DE_GOLD":   ((0.860, 0.640, 0.270, 1), 0.95, 0.21, None),
    "DE_NICKEL": ((0.790, 0.785, 0.770, 1), 0.96, 0.16, None),
    "DE_BRASS":  ((0.820, 0.595, 0.265, 1), 0.95, 0.25, None),
    "DE_PRIMER": ((0.900, 0.720, 0.380, 1), 0.95, 0.19, None),
    "DE_DARK":   ((0.018, 0.022, 0.034, 1), 0.55, 0.52, None),
    "DE_IVORY":  ((0.770, 0.705, 0.568, 1), 0.00, 0.28, None),
    "DE_DOT":    ((0.970, 0.920, 0.780, 1), 0.00, 0.16, None),
    "DE_PIP":    ((1.000, 0.580, 0.120, 1), 0.00, 0.18, (1.0, 0.52, 0.10)),
}
MAT = {}
for name, (col, met, rgh, emi) in ROLE_DEFS.items():
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF") or nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = col
    b.inputs["Metallic"].default_value = met
    b.inputs["Roughness"].default_value = rgh
    if emi:
        b.inputs["Emission Color"].default_value = (*emi, 1)
        b.inputs["Emission Strength"].default_value = 3.5
    m.diffuse_color = col
    MAT[name] = m

COL_PARTS = bpy.data.collections.new("DE_Parts"); scene.collection.children.link(COL_PARTS)
COL_CUT = bpy.data.collections.new("DE_Cutters"); scene.collection.children.link(COL_CUT)


# ---------------------------------------------------------------------------
# bmesh CAD & smooth-curve helpers (inputs in mm)
# ---------------------------------------------------------------------------
def V(x, y, z):
    return Vector((x * MM, y * MM, z * MM))


def finish(bm, name, mat, coll=COL_PARTS):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    if mat is not None:
        me.materials.append(MAT[mat])
    return o


def fillet_poly(pts, radii, segs=6):
    """Replace polygon corners with exact C1-tangent circular arcs (works on convex AND concave corners!)."""
    n = len(pts)
    rlist = [radii] * n if isinstance(radii, (int, float)) else list(radii)
    out = []
    for i in range(n):
        p_prev = np.array(pts[(i - 1) % n], dtype=float)
        p_curr = np.array(pts[i], dtype=float)
        p_next = np.array(pts[(i + 1) % n], dtype=float)
        r = float(rlist[i])
        v1 = p_prev - p_curr
        v2 = p_next - p_curr
        l1, l2 = np.linalg.norm(v1), np.linalg.norm(v2)
        if r <= 1e-4 or l1 < 1e-4 or l2 < 1e-4:
            out.append((float(p_curr[0]), float(p_curr[1])))
            continue
        d1, d2 = v1 / l1, v2 / l2
        dot = max(-0.9999, min(0.9999, float(np.dot(d1, d2))))
        ang = math.acos(dot)
        if ang < 0.05 or ang > math.pi - 0.05:
            out.append((float(p_curr[0]), float(p_curr[1])))
            continue
        half = ang * 0.5
        t = r / math.tan(half)
        t_max = 0.45 * min(l1, l2)
        if t > t_max:
            t = t_max
            r = t * math.tan(half)
        if r < 1e-3:
            out.append((float(p_curr[0]), float(p_curr[1])))
            continue
        t1 = p_curr + d1 * t
        t2 = p_curr + d2 * t
        bis = d1 + d2
        bl = np.linalg.norm(bis)
        if bl < 1e-6:
            out.append((float(p_curr[0]), float(p_curr[1])))
            continue
        bis /= bl
        center = p_curr + bis * (r / math.sin(half))
        a1 = math.atan2(t1[1] - center[1], t1[0] - center[0])
        a2 = math.atan2(t2[1] - center[1], t2[0] - center[0])
        da = a2 - a1
        while da > math.pi:
            da -= 2.0 * math.pi
        while da < -math.pi:
            da += 2.0 * math.pi
        for k in range(segs + 1):
            ak = a1 + da * (k / segs)
            pt = (float(center[0] + r * math.cos(ak)), float(center[1] + r * math.sin(ak)))
            if not out or math.hypot(pt[0] - out[-1][0], pt[1] - out[-1][1]) > 0.02:
                out.append(pt)
    if len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < 0.02:
        out.pop()
    return out


def loft_curved_nose_prism(poly, y0, y1, r_nose=1.25, n_nose=5, r_rear=0.0, n_rear=0):
    """Extrude a convex 2D (x, z) polygon along Y with guaranteed-manifold curved quarter-circle nose/tail bevels."""
    pts = np.array(poly, dtype=float)
    n = len(pts)
    cx = 0.5 * (float(pts[:, 0].min()) + float(pts[:, 0].max()))
    cz = 0.5 * (float(pts[:, 1].min()) + float(pts[:, 1].max()))
    rx = max(1.0, 0.5 * (float(pts[:, 0].max()) - float(pts[:, 0].min())))
    rz = max(1.0, 0.5 * (float(pts[:, 1].max()) - float(pts[:, 1].min())))

    stations = []
    if r_nose > 0 and n_nose > 0:
        for k in range(n_nose + 1):
            th = (math.pi * 0.5) * (k / n_nose)
            yy = y0 + r_nose * (1.0 - math.cos(th))
            ins = r_nose * (1.0 - math.sin(th))
            stations.append((yy, ins))
    else:
        stations.append((y0, 0.0))
    if r_rear > 0 and n_rear > 0:
        for k in range(n_rear + 1):
            th = (math.pi * 0.5) * (k / n_rear)
            yy = y1 - r_rear * (1.0 - math.sin(th))
            ins = r_rear * (1.0 - math.cos(th))
            stations.append((yy, ins))
    else:
        stations.append((y1, 0.0))

    bm = bmesh.new()
    rings = []
    for yy, ins in stations:
        sx = max(0.2, 1.0 - ins / rx)
        sz = max(0.2, 1.0 - ins / rz)
        ring = [bm.verts.new(V(cx + (float(pts[i, 0]) - cx) * sx, yy, cz + (float(pts[i, 1]) - cz) * sz))
                for i in range(n)]
        rings.append(ring)
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    for ra, rb in zip(rings[:-1], rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new([ra[i], ra[j], rb[j], rb[i]])
    return bm


def prism(poly, a0, a1, axis="Y"):
    """Extrude a 2D polygon cleanly. axis='Y': (x,z); axis='X': (y,z); axis='Z': (x,y)."""
    bm = bmesh.new()
    def P(u, v, a):
        if axis == "Y":
            return V(u, a, v)
        if axis == "X":
            return V(a, u, v)
        return V(u, v, a)
    r0 = [bm.verts.new(P(u, v, a0)) for u, v in poly]
    r1 = [bm.verts.new(P(u, v, a1)) for u, v in poly]
    bm.faces.new(r0)
    bm.faces.new(list(reversed(r1)))
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([r0[i], r0[j], r1[j], r1[i]])
    return bm


def stadium(u0, u1, v0, v1, segs=16):
    r = (v1 - v0) / 2.0
    cv = (v0 + v1) / 2.0
    pts = []
    for k in range(segs + 1):
        a = -math.pi / 2 + math.pi * k / segs
        pts.append((u1 - r + r * math.cos(a), cv + r * math.sin(a)))
    for k in range(segs + 1):
        a = math.pi / 2 + math.pi * k / segs
        pts.append((u0 + r + r * math.cos(a), cv + r * math.sin(a)))
    return pts


def rrect(u0, u1, v0, v1, r, segs=8):
    r = min(r, (u1 - u0) * 0.49, (v1 - v0) * 0.49)
    pts = []
    for cu, cv, a0 in ((u1 - r, v0 + r, -90), (u1 - r, v1 - r, 0), (u0 + r, v1 - r, 90), (u0 + r, v0 + r, 180)):
        for k in range(segs + 1):
            a = math.radians(a0 + 90.0 * k / segs)
            pt = (cu + r * math.cos(a), cv + r * math.sin(a))
            if not pts or math.hypot(pt[0] - pts[-1][0], pt[1] - pts[-1][1]) > 0.01:
                pts.append(pt)
    if len(pts) > 2 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 0.01:
        pts.pop()
    return pts


def circle_pts(cu, cv, r, segs):
    return [(cu + r * math.cos(2 * math.pi * k / segs), cv + r * math.sin(2 * math.pi * k / segs)) for k in range(segs)]


def box(x0, x1, y0, y1, z0, z1):
    return prism([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], y0, y1, "Y")


def cyl(axis, r, a0, a1, cu, cv, segs=48):
    return prism(circle_pts(cu, cv, r, segs), a0, a1, axis)


def lathe_x(profile_rx, cy, cz, segs=48):
    """Revolve a 2D (radius_mm, x_mm) closed/open profile around X axis at (cy, cz)."""
    bm = bmesh.new()
    rings = []
    for r, x in profile_rx:
        if r <= 1e-4:
            rings.append([bm.verts.new(V(x, cy, cz))])
        else:
            ring = []
            for k in range(segs):
                a = 2 * math.pi * k / segs
                ring.append(bm.verts.new(V(x, cy + r * math.cos(a), cz + r * math.sin(a))))
            rings.append(ring)
    for ra, rb in zip(rings[:-1], rings[1:]):
        if len(ra) == 1 and len(rb) > 1:
            for k in range(segs):
                j = (k + 1) % segs
                bm.faces.new([ra[0], rb[k], rb[j]])
        elif len(rb) == 1 and len(ra) > 1:
            for k in range(segs):
                j = (k + 1) % segs
                bm.faces.new([ra[j], ra[k], rb[0]])
        elif len(ra) > 1 and len(rb) > 1:
            for k in range(segs):
                j = (k + 1) % segs
                bm.faces.new([ra[k], ra[j], rb[j], rb[k]])
    return bm


def obj(bm, name, mat, coll=COL_PARTS):
    return finish(bm, name, mat, coll)


def cutter(bm, name, mat=None):
    return finish(bm, name, mat, COL_CUT)


def boolean(target, cutters, op="DIFFERENCE"):
    bpy.context.view_layer.objects.active = target
    for c in cutters:
        mod = target.modifiers.new(f"B_{c.name}", "BOOLEAN")
        mod.operation = op
        mod.solver = "EXACT"
        mod.object = c
        try:
            mod.material_mode = "TRANSFER"
        except Exception:
            pass
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return target


def bevel_and_smooth(o, width=0.28, angle=32.0, segs=3, do_bevel=True):
    bpy.context.view_layer.objects.active = o
    for ob in bpy.context.selected_objects:
        ob.select_set(False)
    o.select_set(True)
    if do_bevel and width > 0:
        mod = o.modifiers.new("Bevel", "BEVEL")
        mod.width = width * MM
        mod.segments = segs
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(angle)
        mod.miter_outer = "MITER_SHARP"
        mod.use_clamp_overlap = True
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bm_ = bmesh.new(); bm_.from_mesh(o.data)
    big = [f for f in bm_.faces if len(f.verts) > 4]
    if big:
        bmesh.ops.triangulate(bm_, faces=big, quad_method="BEAUTY", ngon_method="EAR_CLIP")
    bm_.to_mesh(o.data); bm_.free()
    try:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle), keep_sharp_edges=True)
    except Exception:
        bpy.ops.object.shade_smooth()
    wn = o.modifiers.new("WN", "WEIGHTED_NORMAL")
    wn.mode = "FACE_AREA"
    wn.keep_sharp = True
    wn.weight = 100
    bpy.ops.object.modifier_apply(modifier=wn.name)


def bind(o, bone, slot):
    vg = o.vertex_groups.get(bone) or o.vertex_groups.new(name=bone)
    vg.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
    o["de_bone"] = bone
    o["de_slot"] = slot


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


# ===========================================================================
# 1. LIVE REFERENCE: extract chassis (frame + controls)
# ===========================================================================
bpy.ops.import_scene.fbx(filepath=str(REF_FBX), use_custom_normals=True, ignore_leaf_bones=False)
ref_arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
ref = [o for o in bpy.data.objects if o.type == "MESH"][0]
slot_names = [m.name for m in ref.data.materials]
IDX = {n: i for i, n in enumerate(slot_names)}
vg_names = [g.name for g in ref.vertex_groups]

GOLD_CONTROL_BONES = {"WPN_Hammer", "WPN_Trigger", "WPN_SlideRelease", "WPN_Safety", "WPN_MagRelease"}


def extract(keep_face_fn, name):
    bm = bmesh.new()
    bm.from_mesh(ref.data)
    bm.transform(ref.matrix_world)
    dl = bm.verts.layers.deform.active
    dead = [f for f in bm.faces if not keep_face_fn(f, dl)]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    COL_PARTS.objects.link(o)
    for n in vg_names:
        o.vertex_groups.new(name=n)
    return o


def dominant(f, dl):
    acc = {}
    for v in f.verts:
        for gi, w in v[dl].items():
            acc[gi] = acc.get(gi, 0.0) + w
    if not acc:
        return None
    return vg_names[max(acc, key=acc.get)]


def keep_chassis(f, dl):
    mi = f.material_index
    dom = dominant(f, dl)
    if mi == IDX["M_N9_Crown"]:
        return dom == "WPN_Hammer"
    if mi != IDX["M_N9_Chassis"]:
        return False
    if dom == "WPN_root" and all(v.co.y < DC_CUT_Y * MM for v in f.verts):
        return False
    return True


chassis = extract(keep_chassis, "DE_Chassis_Live")
chassis.data.materials.clear()
chassis.data.materials.append(MAT["DE_BLUED"])
chassis.data.materials.append(MAT["DE_GOLD"])
bm = bmesh.new(); bm.from_mesh(chassis.data)
dl = bm.verts.layers.deform.active
for f in bm.faces:
    f.material_index = 1 if dominant(f, dl) in GOLD_CONTROL_BONES else 0
bm.to_mesh(chassis.data); bm.free()
chassis["de_slot"] = "Chassis"
chassis["de_bone"] = "live_weights"

# ===========================================================================
# 2. BRAND-NEW SCULPTED CLASS-A PILLOWED CURVED IVORY GRIP PANELS (WPN_root)
# ===========================================================================
GRIP_C = np.array([32.75, -43.30])
U_DIR = np.array([28.9, -80.4]); U_DIR /= np.linalg.norm(U_DIR)   # top -> bottom along grip
V_DIR = np.array([-U_DIR[1], U_DIR[0]])                           # frontstrap(-v) -> backstrap(+v)
MEDAL_C = (32.5, -42.9)
SCREWS = [(18.3, -3.1), (47.2, -83.5)]


def yz_to_uv(y, z):
    d = np.array([y, z]) - GRIP_C
    return float(d @ U_DIR), float(d @ V_DIR)


def uv_to_yz(u, v):
    p = GRIP_C + U_DIR * u + V_DIR * v
    return float(p[0]), float(p[1])


# Exact live grip perimeter contour in (u, v) with silky curved rounded corners & top arch
GRIP_CTRL_UV = [
    (-54.8, -18.3),   # top-front shoulder (rounded arch)
    (-53.4, -4.0),    # top arch crest
    (-50.6, 5.8),     # top arch descent
    (-46.0, 14.5),    # top-rear clearance under thumb safety
    (-40.2, 17.1),    # rear edge upper start
    (47.2, 18.4),     # rear edge lower end
    (49.8, 15.4),     # mainspring pin curved cutout
    (52.3, 12.4),
    (55.6, 9.5),      # bottom-rear corner
    (49.6, -20.6),    # bottom-front corner
]
GRIP_RADII = [3.6, 8.0, 8.0, 4.5, 4.5, 2.2, 3.0, 3.0, 2.4, 2.6]
GRIP_LOOP_RAW = fillet_poly(GRIP_CTRL_UV, GRIP_RADII, segs=6)


def resample_closed_loop(pts, n_samples=120):
    arr = np.array(pts + [pts[0]], dtype=float)
    d = np.hypot(np.diff(arr[:, 0]), np.diff(arr[:, 1]))
    s = np.concatenate([[0.0], np.cumsum(d)])
    total = s[-1]
    ts = np.linspace(0.0, total, n_samples, endpoint=False)
    ou = np.interp(ts, s, arr[:, 0])
    ov = np.interp(ts, s, arr[:, 1])
    return np.column_stack([ou, ov])


GRIP_BOUNDARY = resample_closed_loop(GRIP_LOOP_RAW, 144)


def grip_v_bounds(u):
    """Smooth left/right v bounds and top/bottom u bounds for analytical palm swell."""
    v_min = -18.4 - (u + 55.0) * (2.2 / 105.0)
    v_max = 17.1 + (u + 40.0) * (1.3 / 88.0)
    return v_min, v_max


def ivory_dome_height(u, v, side):
    """Class-A convex pillowed palm swell (mm, positive magnitude |X| <= 15.65 mm)."""
    v_min, v_max = grip_v_bounds(u)
    vc = 0.5 * (v_min + v_max)
    vh = max(8.0, 0.5 * (v_max - v_min))
    vn = max(-1.0, min(1.0, (v - vc) / vh))
    un = max(-1.0, min(1.0, u / 55.0))
    # Smooth elliptical palm dome across width + subtle gentle swell along length
    x_mag = 15.72 - 1.15 * (vn * vn) - 0.28 * (un * un)
    # Left panel (+X): smooth ergonomic thumb mag-release scoop near top-front (u ~ -38, v ~ -18)
    if side > 0:
        du = (u - (-37.0)) / 12.5
        dv = (v - (-18.5)) / 7.8
        r2 = du * du + dv * dv
        if r2 < 1.0:
            s_sc = (1.0 - r2)
            x_mag -= 0.72 * (s_sc * s_sc)
    return x_mag


def ivory_surface_frame(side, y, z):
    """Return exact (origin_mm, outward_normal, u_vec, v_vec) on the sculpted curved pillowed ivory dome."""
    u0, v0 = yz_to_uv(y, z)
    eps = 0.25
    x0 = side * ivory_dome_height(u0, v0, side)
    dxdu = side * (ivory_dome_height(u0 + eps, v0, side) - ivory_dome_height(u0 - eps, v0, side)) / (2.0 * eps)
    dxdv = side * (ivory_dome_height(u0, v0 + eps, side) - ivory_dome_height(u0, v0 - eps, side)) / (2.0 * eps)
    tu = Vector((dxdu, U_DIR[0], U_DIR[1])).normalized()
    tv = Vector((dxdv, V_DIR[0], V_DIR[1])).normalized()
    n = tu.cross(tv).normalized()
    if n.x * side < 0:
        n = -n
    v_orth = n.cross(tu).normalized()
    return Vector((x0, y, z)), n, tu, v_orth


def build_pillowed_ivory_panel(side, name):
    """Watertight Class-A curved pillowed ivory panel with silky 8-ring rolled perimeter edge."""
    bnd = GRIP_BOUNDARY
    n_p = len(bnd)
    # Compute smooth inward unit normal at every perimeter vertex
    in_n = np.zeros_like(bnd)
    for i in range(n_p):
        t = bnd[(i + 1) % n_p] - bnd[(i - 1) % n_p]
        tl = np.linalg.norm(t) + 1e-9
        t /= tl
        # Check orientation toward centroid (0, 0)
        cand = np.array([-t[1], t[0]])
        if np.dot(cand, -bnd[i]) < 0:
            cand = -cand
        in_n[i] = cand

    x_seat = 11.12   # cleanly seated 0.33 mm inside steel frame side (11.45 mm) -> ZERO gaps!
    r_roll = 2.65    # silky generous rolled perimeter edge radius (mm)!
    # 9 concentric perimeter rings from inner seat -> rolled quarter-ellipse edge -> smooth outer blend
    # Ring param: (inward_offset_mm, height_frac_0_to_1)
    roll_specs = [
        (0.00, 0.000),  # back seat plane |X|=11.12
        (0.00, 0.280),  # short seating wall clearing frame edge
    ]
    n_arc = 8
    for k in range(1, n_arc + 1):
        th = (math.pi * 0.5) * (k / n_arc)
        # Smooth super-circular quarter arc: inward = r_roll*(1 - cos th), height = 0.28 + 0.72*sin th
        inward = r_roll * (1.0 - math.cos(th))
        h_frac = 0.28 + 0.72 * math.sin(th)
        roll_specs.append((inward, h_frac))
    # Plus 6 interior smoothing rings collapsing smoothly toward the central spine so the dome is 100% quad!
    inner_fracs = [0.82, 0.64, 0.46, 0.30, 0.16, 0.06]

    bm = bmesh.new()
    rings = []
    # Build perimeter + rolled edge rings
    for inward, h_frac in roll_specs:
        ring = []
        for i in range(n_p):
            uv = bnd[i] + in_n[i] * inward
            y, z = uv_to_yz(uv[0], uv[1])
            x_full = ivory_dome_height(uv[0], uv[1], side)
            x_val = x_seat + (x_full - x_seat) * h_frac
            ring.append(bm.verts.new(V(side * x_val, y, z)))
        rings.append(ring)

    # Smooth interior quad rings interpolated toward the medial spine (u_spine, v=0)
    top_edge_uv = np.array([bnd[i] + in_n[i] * r_roll for i in range(n_p)])
    for frac in inner_fracs:
        ring = []
        for i in range(n_p):
            # Target medial spine point (u clamped to [-34, +34], v=0) -> even quad aspect ratio!
            u_sp = max(-34.0, min(34.0, top_edge_uv[i, 0] * 0.78))
            uv = np.array([u_sp, 0.0]) * (1.0 - frac) + top_edge_uv[i] * frac
            y, z = uv_to_yz(uv[0], uv[1])
            x_val = ivory_dome_height(uv[0], uv[1], side)
            ring.append(bm.verts.new(V(side * x_val, y, z)))
        rings.append(ring)

    # Connect all rings into clean quads
    for ra, rb in zip(rings[:-1], rings[1:]):
        for i in range(n_p):
            j = (i + 1) % n_p
            if side > 0:
                bm.faces.new([ra[i], ra[j], rb[j], rb[i]])
            else:
                bm.faces.new([ra[j], ra[i], rb[i], rb[j]])

    # Cap innermost dome ring cleanly via central spine vertex
    cy, cz = uv_to_yz(0.0, 0.0)
    cx = side * ivory_dome_height(0.0, 0.0, side)
    c_top = bm.verts.new(V(cx, cy, cz))
    last = rings[-1]
    for i in range(n_p):
        j = (i + 1) % n_p
        if side > 0:
            bm.faces.new([last[i], last[j], c_top])
        else:
            bm.faces.new([last[j], last[i], c_top])

    # Cap flat inner back face at |X|=x_seat
    c_bot = bm.verts.new(V(side * x_seat, cy, cz))
    first = rings[0]
    for i in range(n_p):
        j = (i + 1) % n_p
        if side > 0:
            bm.faces.new([first[j], first[i], c_bot])
        else:
            bm.faces.new([first[i], first[j], c_bot])

    panel = obj(bm, name, "DE_IVORY")
    # Pure smooth Class-A curved normals across entire pillowed dome & rolled edges!
    bevel_and_smooth(panel, width=0.0, angle=68.0, do_bevel=False)
    bind(panel, "WPN_root", "Walnut")
    return panel


def build_sheriff_star(side, name):
    """Jewelry-grade 3D sculpted 5-point Sheriff Star conforming to the curved pillowed ivory dome,
    with crisp radiating 3D bevelled ridges catching golden specular contrast, raised central crest,
    subtle contact inlay seat, and 5 smoothly integrated ball finials."""
    o_, n, u, v = ivory_surface_frame(side, *MEDAL_C)
    ro, ri = 10.25, 4.45
    u0, v0 = yz_to_uv(*MEDAL_C)

    def P_surf(pu, pv, h):
        y, z = uv_to_yz(u0 + pu, v0 + pv)
        x_s = side * ivory_dome_height(u0 + pu, v0 + pv, side)
        return (Vector((x_s, y, z)) + n * h) * MM

    pts_out = []
    tips_2d = []
    for i in range(10):
        a = math.pi + i * math.pi / 5.0  # i=0 is top point (-u)
        r = ro if i % 2 == 0 else ri
        pu, pv = r * math.cos(a), r * math.sin(a)
        pts_out.append((pu, pv))
        if i % 2 == 0:
            tips_2d.append((pu, pv))

    # Build faceted sculptural star body (crisp radiating ridges from peak to all 5 points!)
    bm = bmesh.new()
    r_bot = [bm.verts.new(P_surf(pu, pv, -0.45)) for pu, pv in pts_out]
    r_lip = [bm.verts.new(P_surf(pu, pv, 0.26)) for pu, pv in pts_out]
    # Inner stepped shoulder emphasizes crisp sculpted relief without losing ridge definition
    r_rim = [bm.verts.new(P_surf(pu * 0.90, pv * 0.90, 0.44)) for pu, pv in pts_out]
    c_top = bm.verts.new(P_surf(0.0, 0.0, 1.38))
    c_bot = bm.verts.new(P_surf(0.0, 0.0, -0.45))
    for i in range(10):
        j = (i + 1) % 10
        bm.faces.new([r_bot[i], r_bot[j], r_lip[j], r_lip[i]])
        bm.faces.new([r_lip[i], r_lip[j], r_rim[j], r_rim[i]])
        bm.faces.new([r_rim[i], r_rim[j], c_top])
        bm.faces.new([r_bot[j], r_bot[i], c_bot])

    star = obj(bm, name, "DE_GOLD")
    # Crisp 2-seg micro-bevel along star ridges + angle=15 deg keeps the 10 radiating 3D facets razor-sculptural!
    bevel_and_smooth(star, width=0.09, angle=15.0, segs=2, do_bevel=True)

    # 5 generous smoothly integrated spherical ball finials (separate smooth-shaded mesh -> silky spheres!)
    bm_balls = bmesh.new()
    for tu, tv in tips_2d:
        res_b = bmesh.ops.create_uvsphere(bm_balls, u_segments=28, v_segments=16, radius=1.22 * MM)
        bmesh.ops.translate(bm_balls, verts=res_b["verts"], vec=P_surf(tu * 0.99, tv * 0.99, 0.42))
    balls = obj(bm_balls, f"{name}_Finials", "DE_GOLD")
    bevel_and_smooth(balls, width=0.0, angle=70.0, do_bevel=False)

    # Delicate recessed brass-gold base fillet rim tucked right at the ivory seam (natural contact shadow, no black ink!)
    bm_sh = bmesh.new()
    s_bot = [bm_sh.verts.new(P_surf(pu * 1.015, pv * 1.015, -0.30)) for pu, pv in pts_out]
    s_top = [bm_sh.verts.new(P_surf(pu * 1.015, pv * 1.015, 0.05)) for pu, pv in pts_out]
    sc_b = bm_sh.verts.new(P_surf(0.0, 0.0, -0.30))
    sc_t = bm_sh.verts.new(P_surf(0.0, 0.0, 0.05))
    for i in range(10):
        j = (i + 1) % 10
        bm_sh.faces.new([s_bot[i], s_bot[j], s_top[j], s_top[i]])
        bm_sh.faces.new([s_top[i], s_top[j], sc_t])
        bm_sh.faces.new([s_bot[j], s_bot[i], sc_b])
    shadow_seat = obj(bm_sh, f"{name}_Seat", "DE_BRASS")
    bevel_and_smooth(shadow_seat, width=0.0, angle=36.0, do_bevel=False)
    return [star, balls, shadow_seat]


def build_grip_screw(side, idx, name):
    """3D countersunk chamfered gold grip bushing + recessed dark groove + curved domed slotted gold screw."""
    sy, sz = SCREWS[idx]
    o_, n, u, v = ivory_surface_frame(side, sy, sz)

    def P(pu, pv, h):
        return (o_ + u * pu + v * pv + n * h) * MM

    # 1. Outer chamfered gold bushing escutcheon ring (Ø 7.8 mm) seated cleanly into curved ivory
    segs = 48
    bm_b = bmesh.new()
    b_prof = [(3.92, -0.50), (3.92, 0.14), (3.72, 0.30), (3.44, 0.30), (3.32, 0.08), (3.32, -0.50)]
    rings = []
    for rad, hh in b_prof:
        rings.append([bm_b.verts.new(P(rad * math.cos(2 * math.pi * k / segs),
                                       rad * math.sin(2 * math.pi * k / segs), hh)) for k in range(segs)])
    for ra, rb in zip(rings, rings[1:] + [rings[0]]):
        for k in range(segs):
            j = (k + 1) % segs
            bm_b.faces.new([ra[k], ra[j], rb[j], rb[k]])
    bushing = obj(bm_b, f"{name}_Bushing", "DE_GOLD")
    bevel_and_smooth(bushing, width=0.0, angle=40.0, do_bevel=False)

    # 2. Dark recessed countersink shadow cup beneath the domed screw head
    bm_d = bmesh.new()
    d_r0 = [bm_d.verts.new(P(3.38 * math.cos(2 * math.pi * k / segs), 3.38 * math.sin(2 * math.pi * k / segs), -0.20)) for k in range(segs)]
    d_r1 = [bm_d.verts.new(P(3.38 * math.cos(2 * math.pi * k / segs), 3.38 * math.sin(2 * math.pi * k / segs), 0.14)) for k in range(segs)]
    bm_d.faces.new(list(reversed(d_r0))); bm_d.faces.new(d_r1)
    for k in range(segs):
        j = (k + 1) % segs
        bm_d.faces.new([d_r0[k], d_r0[j], d_r1[j], d_r1[k]])
    cup = obj(bm_d, f"{name}_Cup", "DE_DARK")
    bevel_and_smooth(cup, width=0.0, angle=40.0, do_bevel=False)

    # 3. Smoothly curved domed slotted gold screw head (Ø 6.5 mm, gentle spherical crown!)
    bm_s = bmesh.new()
    s_prof = [
        (0.00, -0.35), (3.24, -0.35), (3.24, 0.24),
        (3.12, 0.40), (2.75, 0.56), (2.10, 0.68), (1.20, 0.76), (0.00, 0.79),
    ]
    srings = []
    for rad, hh in s_prof:
        if rad <= 1e-4:
            srings.append([bm_s.verts.new(P(0.0, 0.0, hh))])
        else:
            srings.append([bm_s.verts.new(P(rad * math.cos(2 * math.pi * k / segs),
                                            rad * math.sin(2 * math.pi * k / segs), hh)) for k in range(segs)])
    for ra, rb in zip(srings[:-1], srings[1:]):
        if len(ra) == 1:
            for k in range(segs):
                j = (k + 1) % segs
                bm_s.faces.new([ra[0], rb[j], rb[k]])
        elif len(rb) == 1:
            for k in range(segs):
                j = (k + 1) % segs
                bm_s.faces.new([ra[k], ra[j], rb[0]])
        else:
            for k in range(segs):
                j = (k + 1) % segs
                bm_s.faces.new([ra[k], ra[j], rb[j], rb[k]])
    head = obj(bm_s, name, "DE_GOLD")
    # Slotted drive groove with softly bevelled lips
    ang = math.radians(38.0 if idx == 0 else -28.0)
    ca, sa = math.cos(ang), math.sin(ang)
    sw = 0.50
    spts = [(-3.9 * ca - (-sw) * sa, -3.9 * sa + (-sw) * ca),
            (3.9 * ca - (-sw) * sa, 3.9 * sa + (-sw) * ca),
            (3.9 * ca - sw * sa, 3.9 * sa + sw * ca),
            (-3.9 * ca - sw * sa, -3.9 * sa + sw * ca)]
    sb = bmesh.new()
    sr0 = [sb.verts.new(P(p[0], p[1], 0.22)) for p in spts]
    sr1 = [sb.verts.new(P(p[0], p[1], 1.40)) for p in spts]
    sb.faces.new(list(reversed(sr0))); sb.faces.new(sr1)
    for i in range(4):
        j = (i + 1) % 4
        sb.faces.new([sr0[i], sr0[j], sr1[j], sr1[i]])
    boolean(head, [cutter(sb, f"c_slot_{side}_{idx}", mat="DE_DARK")])
    bevel_and_smooth(head, width=0.07, angle=34.0, segs=2)
    return [bushing, cup, head]


grip_parts = []
for side in (1, -1):
    s_tag = "L" if side > 0 else "R"
    build_pillowed_ivory_panel(side, f"DE_IvoryPanel_{s_tag}")
    grip_parts += build_sheriff_star(side, f"DE_Star_{s_tag}")
    for i in range(len(SCREWS)):
        grip_parts += build_grip_screw(side, i, f"DE_Screw{i}_{s_tag}")
for o in grip_parts:
    bind(o, "WPN_root", "Walnut")

# ===========================================================================
# 3. CURVED-DOME SLIDE (WPN_Slide): Organic C1 Arcs & Sculpted Upper Truss!
# ===========================================================================
slide = obj(loft_curved_nose_prism(SLIDE_XZ, Y_FRONT, Y_REAR, r_nose=1.45, n_nose=5, r_rear=0.55, n_rear=3),
            "DE_Slide", "DE_BLUED")
cuts = []

# 3a. Curved-top interior bore cavity + rounded-end open top slot in front bridge
cavity_xz = [(-WALL_IN, 13.0), (WALL_IN, 13.0)] + [
    (WALL_IN * math.cos(math.pi * k / 16), 31.5 + 8.1 * math.sin(math.pi * k / 16)) for k in range(17)
]
cuts.append(cutter(prism(cavity_xz, Y_COMP_R - 1.0, 47.0, "Y"), "c_inner_cavity"))
cuts.append(cutter(prism(rrect(-9.1, 9.1, Y_COMP_R - 1.0, -122.0, 3.4, 8), 32.0, 46.5, "Z"), "c_front_top_slot"))

# 3b. Full-width waist cutout A: smooth concave curved fillets from diagonal strut -> low waist -> mid arch hoop!
waist_a_raw = [(-120.0, 45.5), (-106.5, WAIST_TOP), (-63.0, WAIST_TOP), (-67.0, 45.5)]
waist_a = fillet_poly(waist_a_raw, [0.5, 3.6, 3.6, 0.5], segs=8)
cuts.append(cutter(prism(waist_a, -15.5, 15.5, "X"), "c_waist_front"))

# 3c. Full-width waist cutout B: smooth concave curved fillets from mid arch hoop -> low waist -> rear slide step!
waist_b_raw = [(-55.0, 45.5), (-51.0, WAIST_TOP), (-21.0, WAIST_TOP), (-21.0, 45.5)]
waist_b = fillet_poly(waist_b_raw, [0.5, 3.6, 3.8, 0.5], segs=8)
cuts.append(cutter(prism(waist_b, -15.5, 15.5, "X"), "c_waist_rear"))

# 3d. Smooth cylindrical barrel arch clearance under front bridge & mid arch hoop
cuts.append(cutter(cyl("Y", 8.35, -126.0, -48.0, 0.0, BORE_Z, 56), "c_arch_bore_clear"))

# 3e. Side front lightening windows: smoothly rounded trapezoid arcs (R=2.8 mm at ALL 4 corners!)
front_win_raw = [(-168.5, 22.8), (-116.5, 22.8), (-124.2, 36.2), (-168.5, 36.2)]
front_win = fillet_poly(front_win_raw, 2.8, segs=7)
for sx in (1, -1):
    cuts.append(cutter(prism(front_win, min(7.8 * sx, 14.5 * sx), max(7.8 * sx, 14.5 * sx), "X"), f"c_fwin_{sx}"))

# 3f. Right-side waist window: smooth curved stadium/rounded-rect (ZERO straight octagon chamfers!)
right_win = rrect(-103.5, -29.5, 21.8, 30.8, 4.0, 10)
cuts.append(cutter(prism(right_win, -14.5, -7.8, "X"), "c_rwin_waist"))

# 3g. Compensator bore, muzzle bushing recess, recoil plug recess, and 3 smooth stadium top ports!
cuts.append(cutter(cyl("Y", 6.28, Y_FRONT - 1.5, Y_COMP_R + 1.5, 0.0, BORE_Z, 56), "c_comp_bore"))
cuts.append(cutter(cyl("Y", 8.42, Y_FRONT - 1.0, Y_FRONT + 2.8, 0.0, BORE_Z, 56), "c_bushing_seat"))
cuts.append(cutter(cyl("Y", 3.45, Y_FRONT - 1.5, Y_COMP_R + 1.5, 0.0, ROD_Z, 40), "c_comp_rod"))
for yp in (-198.8, -189.2, -179.6):
    cuts.append(cutter(prism(stadium(-10.4, 10.4, yp - 2.35, yp + 2.35, 14), 32.8, 46.5, "Z"), f"c_port_{yp}"))

# 3h. Lowered & flared rounded ejection port on RIGHT side (-X) overlapping cleanly into open waist (ZERO floating sliver!)
ej_raw = [(-25.5, 27.6), (6.5, 27.6), (6.5, 45.5), (-25.5, 45.5)]
ej_poly = fillet_poly(ej_raw, [2.8, 3.2, 0.5, 0.5], segs=8)
cuts.append(cutter(prism(ej_poly, -14.5, -4.5, "X"), "c_ejection_port"))

# 3i. 12 crisp forward-tilted rear cocking serrations with rounded ends (Y in [-14.0 .. +18.0] like Concept!)
tilt = math.tan(math.radians(11.0))
for k in range(12):
    yb = -10.5 + k * 2.45
    ser_raw = [
        (yb, 16.4), (yb + 1.15, 16.4),
        (yb + 1.15 - 23.2 * tilt, 39.6), (yb - 23.2 * tilt, 39.6),
    ]
    ser_poly = fillet_poly(ser_raw, 0.48, segs=4)
    for sx in (1, -1):
        cuts.append(cutter(prism(ser_poly, min(11.98 * sx, 14.5 * sx), max(11.98 * sx, 14.5 * sx), "X"), f"c_ser_{k}_{sx}"))

# 3j. Sleek pill-shaped recessed witness pocket on left slide wall (matches sleek scalloped bezel!)
cuts.append(cutter(prism(stadium(-103.8, -24.8, 20.85, 29.75, 14), SW - 1.00, SW + 2.0, "X"), "c_witness_pocket"))

boolean(slide, cuts)
assert len(slide.data.polygons) > 500, f"DE_Slide boolean failed ({len(slide.data.polygons)} polys)"
bevel_and_smooth(slide, width=0.38, angle=33.0, segs=4)
bind(slide, "WPN_Slide", "Crown")

# ---- Concentric Satin-Nickel Muzzle Bushing Flange + Checkered Recoil Guide Plug ----
bm_mb = bmesh.new()
mb_prof = [(7.25, Y_FRONT + 2.6), (8.36, Y_FRONT + 2.6), (8.36, Y_FRONT + 0.55),
           (8.18, Y_FRONT + 0.15), (7.50, Y_FRONT + 0.15), (7.25, Y_FRONT + 0.55)]
mbrings = []
for rad, yy in mb_prof:
    mbrings.append([bm_mb.verts.new(V(rad * math.cos(2 * math.pi * k / 56), yy,
                                      BORE_Z + rad * math.sin(2 * math.pi * k / 56))) for k in range(56)])
for ra, rb in zip(mbrings, mbrings[1:] + [mbrings[0]]):
    for k in range(56):
        j = (k + 1) % 56
        bm_mb.faces.new([ra[k], ra[j], rb[j], rb[k]])
mbush = obj(bm_mb, "DE_MuzzleBushing", "DE_NICKEL")
bevel_and_smooth(mbush, width=0.0, angle=40.0, do_bevel=False)
bind(mbush, "WPN_Slide", "Crown")

# ---- Sleek Scalloped Gold Witness Bezel + Dark Royal-Blue Spandrels + 7 Beaded Collars + 7 .45 ACP Bases ----
# Narrow contoured outer gold pill rim (height 8.8 mm, NOT a huge flat yellow slab!)
bezel = obj(prism(stadium(-103.6, -25.0, 20.90, 29.70, 16), SW - 0.90, SW + 0.44, "X"), "DE_TallyBezel", "DE_GOLD")
# Cut out interior dark spandrel window leaving a crisp 0.85 mm sculpted curved gold outer trim frame!
boolean(bezel, [cutter(prism(stadium(-102.75, -25.85, 21.75, 28.85, 14), SW - 0.45, SW + 1.5, "X"), "c_bezel_inner")])
bevel_and_smooth(bezel, width=0.14, angle=32.0, segs=3)
bind(bezel, "WPN_Slide", "Crown")

# Dark shadowed blued-steel recessed spandrel backing behind & between the 7 cartridge rings
tback = obj(prism(stadium(-103.1, -25.5, 21.40, 29.20, 14), SW - 1.05, SW - 0.32, "X"), "DE_TallyBack", "DE_DARK")
bind(tback, "WPN_Slide", "Crown")

pips = []
for i, y in enumerate(TALLY_Y):
    # Individual turned gold collar ring cradling each cartridge inside the dark recessed spandrel!
    col_prof = [
        (3.66, SW - 0.35), (4.06, SW - 0.35), (4.06, SW + 0.24),
        (3.96, SW + 0.38), (3.76, SW + 0.38), (3.66, SW + 0.22), (3.66, SW - 0.35),
    ]
    collar = obj(lathe_x(col_prof, y, TALLY_Z, 48), f"DE_CaseCollar{i}", "DE_GOLD")
    bevel_and_smooth(collar, width=0.0, angle=42.0, do_bevel=False)
    bind(collar, "WPN_Slide", "Crown")

    # High-res 48-seg smoothly turned .45 ACP brass cartridge base (single continuous lathe profile!)
    case_prof = [
        (0.00, SW - 0.30), (3.58, SW - 0.30), (3.58, SW + 0.16),
        (3.48, SW + 0.30), (2.94, SW + 0.30), (2.82, SW + 0.18),  # curved outer rim
        (2.74, SW + 0.04), (2.56, SW + 0.04),                     # deep dark extractor groove
        (2.46, SW + 0.22), (1.56, SW + 0.22),                     # turned brass headstamp ring
        (1.48, SW + 0.06), (1.34, SW + 0.06), (0.00, SW + 0.06),  # recessed primer pocket seat
    ]
    brass = obj(lathe_x(case_prof, y, TALLY_Z, 48), f"DE_CaseBase{i}", "DE_BRASS")
    bevel_and_smooth(brass, width=0.0, angle=42.0, do_bevel=False)
    bind(brass, "WPN_Slide", "Crown")

    # Smoothly domed bright brass center primer cup (curved spherical dome top!)
    pr_prof = [
        (0.00, SW + 0.04), (1.32, SW + 0.04), (1.32, SW + 0.20),
        (1.18, SW + 0.30), (0.72, SW + 0.36), (0.00, SW + 0.38),
    ]
    primer = obj(lathe_x(pr_prof, y, TALLY_Z, 36), f"DE_Primer{i}", "DE_PRIMER")
    bevel_and_smooth(primer, width=0.0, angle=45.0, do_bevel=False)
    bind(primer, "WPN_Slide", "Crown")

    # Miniature curved gold jewel-bezel cup on the royal-blue upper waist rail (Z = PIP_Z = 31.15)
    pcup_prof = [
        (0.68, SW - 0.35), (1.02, SW - 0.35), (1.02, SW + 0.18),
        (0.92, SW + 0.32), (0.76, SW + 0.32), (0.68, SW + 0.18), (0.68, SW - 0.35),
    ]
    pcup = obj(lathe_x(pcup_prof, y, PIP_Z, 28), f"DE_PipCup{i}", "DE_GOLD")
    bevel_and_smooth(pcup, width=0.0, angle=42.0, do_bevel=False)
    bind(pcup, "WPN_Slide", "Crown")

    # Smooth 24-seg glowing amber jewel pip cradled in the bezel cup
    bm_p = bmesh.new()
    bmesh.ops.create_uvsphere(bm_p, u_segments=24, v_segments=14, radius=0.68 * MM)
    bmesh.ops.translate(bm_p, verts=bm_p.verts, vec=V(SW + 0.28, y, PIP_Z))
    pip = obj(bm_p, f"DE_Pip{i}", "DE_PIP")
    bevel_and_smooth(pip, width=0.0, angle=65.0, do_bevel=False)
    bind(pip, "WPN_Slide", "Pips")
    pips.append(pip)

# ---- R3b Precision Slim Iron Sights: Needle-Crisp 1.65mm Front Post + Thin-Wall Wide Ø4.90mm Ghost Ring ----
# 1. Precision-milled dome-conforming transverse dovetail bar (ZERO hovering wings, crisp +0.32mm machined shoulder!)
n_fx = 12
xs_f = [(-2.75 + 5.50 * k / n_fx) for k in range(n_fx + 1)]
f_top_pts = [(x, slide_dome_z(x) + 0.32) for x in xs_f]
f_bot_pts = [(x, slide_dome_z(x) - 0.95) for x in reversed(xs_f)]
fs_foot_xz = f_top_pts + f_bot_pts
fs_foot = obj(loft_curved_nose_prism(fs_foot_xz, -213.3, -203.3, r_nose=0.30, n_nose=3, r_rear=0.30, n_rear=3),
              "DE_FrontSightFoot", "DE_GOLD")
bevel_and_smooth(fs_foot, width=0.0, angle=36.0, do_bevel=False)
bind(fs_foot, "WPN_Slide", "Crown")

# 2. Slim precision target front blade (1.68 mm base -> 1.46 mm crisp top; tip at SIGHT_Z+0.55 so bead sits DEAD CENTER!)
fs_blade_raw = [
    (-212.8, 41.8), (-203.6, 41.8), (-204.0, SIGHT_Z + 0.58),
    (-207.8, SIGHT_Z + 0.58), (-210.5, 44.6), (-212.8, 42.9),
]
fs_blade_poly = fillet_poly(fs_blade_raw, [0.25, 0.25, 0.32, 1.35, 1.80, 0.45], 6)
bm_fb = bmesh.new()
rL, rR = [], []
for y_, z_ in fs_blade_poly:
    t_h = max(0.0, min(1.0, (z_ - 42.4) / 3.4))
    hw = 0.84 - 0.11 * t_h  # 1.68 mm base -> 1.46 mm razor-clean target post!
    rL.append(bm_fb.verts.new(V(hw, y_, z_)))
    rR.append(bm_fb.verts.new(V(-hw, y_, z_)))
bm_fb.faces.new(rL)
bm_fb.faces.new(list(reversed(rR)))
nf = len(fs_blade_poly)
for i in range(nf):
    j = (i + 1) % nf
    bm_fb.faces.new([rL[i], rL[j], rR[j], rR[i]])
fs_blade = obj(bm_fb, "DE_FrontSight", "DE_GOLD")
bevel_and_smooth(fs_blade, width=0.11, angle=32.0, segs=3)
bind(fs_blade, "WPN_Slide", "Crown")

# 3. Flush-framed anti-glare dark rear aiming panel (neatly nested INSIDE rear face -> zero rear tab protrusion!)
fs_rear_dark = obj(prism(rrect(-0.58, 0.58, 42.85, SIGHT_Z + 0.44, 0.16, 4), -204.20, -203.82, "Y"),
                   "DE_FrontSightAntiGlare", "DE_DARK")
bevel_and_smooth(fs_rear_dark, width=0.04, angle=34.0, segs=2)
bind(fs_rear_dark, "WPN_Slide", "Crown")

# Crisp bright ivory-gold target bead dot (Ø 0.86 mm) DEAD CENTER at Z = SIGHT_Z (45.20 mm) on dark rear face!
bm_dot = bmesh.new()
bmesh.ops.create_uvsphere(bm_dot, u_segments=24, v_segments=14, radius=0.43 * MM)
for v in bm_dot.verts:
    v.co.y *= 0.42  # flush low-profile glowing ivory cabochon dot
bmesh.ops.translate(bm_dot, verts=bm_dot.verts, vec=V(0.0, -203.78, SIGHT_Z))
fs_dot = obj(bm_dot, "DE_FrontSightDot", "DE_DOT")
bevel_and_smooth(fs_dot, width=0.0, angle=65.0, do_bevel=False)
bind(fs_dot, "WPN_Slide", "Crown")

# 4. Sculpted Monolithic Swept-Wing Rear Sight Base (Y in [26.8 .. 45.6], leaves optic zone clear & matches Concept!)
rs_base_raw = [
    (26.8, 40.4), (45.6, 40.4), (45.6, 43.3),
    (43.8, 45.4), (38.8, 45.4), (34.8, 43.7), (29.2, 43.7), (26.8, 42.3),
]
rs_base = obj(prism(fillet_poly(rs_base_raw, [0.3, 0.3, 0.8, 1.4, 2.0, 2.2, 1.2, 0.7], 6), -5.6, 5.6, "X"),
              "DE_RearSightBase", "DE_GOLD")
wing_env_xz = [(-5.8, 39.8), (5.8, 39.8)] + [
    (5.8 * math.cos(math.pi * k / 28), 40.2 + 5.6 * math.sin(math.pi * k / 28)) for k in range(29)
]
boolean(rs_base, [cutter(prism(wing_env_xz, 25.0, 47.0, "Y"), "c_rs_wing_arch")], op="INTERSECT")
trough_xz = fillet_poly([(-2.55, 42.65), (2.55, 42.65), (3.10, 47.4), (-3.10, 47.4)], [1.45, 1.45, 0.3, 0.3], 8)
boolean(rs_base, [cutter(prism(trough_xz, 25.0, 47.0, "Y"), "c_rs_trough")])
for sx in (-1, 1):
    boolean(rs_base, [cutter(cyl("Z", 0.68, 42.6, 45.5, 3.55 * sx, 31.4, 24), f"c_rs_adj_{sx}")])
bevel_and_smooth(rs_base, width=0.18, angle=34.0, segs=3)
bind(rs_base, "WPN_Slide", "Crown")

# Precision dark adjustment screws seated inside the 2 front deck recesses + side flank pivot pins!
for sx in (-1, 1):
    tag = "L" if sx > 0 else "R"
    adj = obj(cyl("Z", 0.56, 42.5, 43.22, 3.55 * sx, 31.4, 24), f"DE_RearSightAdj_{tag}", "DE_DARK")
    bevel_and_smooth(adj, width=0.05, angle=34.0, segs=2)
    bind(adj, "WPN_Slide", "Crown")
    rv_prof = [(0.0, 4.45 * sx), (0.72, 4.45 * sx), (0.72, 5.18 * sx), (0.58, 5.32 * sx),
               (0.32, 5.32 * sx), (0.28, 5.20 * sx), (0.0, 5.20 * sx)]
    rv_obj = obj(lathe_x(rv_prof, 41.2, 42.62, 28), f"DE_RearSightRivet_{tag}", "DE_GOLD")
    bevel_and_smooth(rv_obj, width=0.0, angle=42.0, do_bevel=False)
    bind(rv_obj, "WPN_Slide", "Crown")

# 5. ULTRA-SLIM THIN-WALL WIDE-APERTURE 64-SEG GHOST RING (inner Ø 4.90 mm, wall only 0.62 mm, sleeve 2.56 mm!)
bm_ring = bmesh.new()
n_maj, n_min = 64, 24
r_maj = 2.76      # inner aperture Ø = 4.90 mm (42.75 .. 47.65 mm), outer Ø = 6.14 mm!
r_rad = 0.31      # razor-slim 0.62 mm total radial wall thickness!
r_len = 1.28      # sleek 2.56 mm fore-aft sleeve
yc_ring = 41.20
trings = []
for i in range(n_maj):
    th = 2.0 * math.pi * i / n_maj
    ct, st = math.cos(th), math.sin(th)
    ring = []
    for j in range(n_min):
        ph = 2.0 * math.pi * j / n_min
        cp, sp = math.cos(ph), math.sin(ph)
        rad = r_maj + r_rad * cp
        yy = yc_ring + r_len * (math.copysign(abs(sp) ** 0.78, sp))
        ring.append(bm_ring.verts.new(V(rad * ct, yy, SIGHT_Z + rad * st)))
    trings.append(ring)
for i in range(n_maj):
    ni = (i + 1) % n_maj
    for j in range(n_min):
        nj = (j + 1) % n_min
        bm_ring.faces.new([trings[i][j], trings[ni][j], trings[ni][nj], trings[i][nj]])
rs_ring = obj(bm_ring, "DE_RearPeepRing", "DE_GOLD")
bevel_and_smooth(rs_ring, width=0.0, angle=68.0, do_bevel=False)
bind(rs_ring, "WPN_Slide", "Crown")

# ===========================================================================
# 4. BARREL (WPN_Barrel): Deep straight-fluted satin-nickel barrel + curved chamber hood
# ===========================================================================
def fluted_tube(y_front, y_rear, R, r_in, n_flutes=6, depth=1.18, fz=(-172.0, -30.0), segs=96):
    bm = bmesh.new()
    def radius(theta, y):
        ph = ((theta + math.pi / n_flutes) * n_flutes / (2 * math.pi)) % 1.0
        g = abs(ph - 0.5) / 0.34
        groove = math.sqrt(max(0.0, 1.0 - g * g)) if g < 1.0 else 0.0
        t0 = min(1.0, max(0.0, (y - fz[0]) / 4.0))
        t1 = min(1.0, max(0.0, (fz[1] - y) / 4.0))
        taper = (t0 * t0 * (3 - 2 * t0)) * (t1 * t1 * (3 - 2 * t1))
        return R - depth * groove * taper
    ys = sorted(set(
        [y_front, y_front + 1.0]
        + [fz[0] + k * 0.65 for k in range(7)]
        + [fz[1] - k * 0.65 for k in range(7)]
        + list(np.linspace(fz[0] + 4.0, fz[1] - 4.0, 18))
        + [y_rear]
    ))
    rings = []
    for y in ys:
        ring = []
        for k in range(segs):
            th = 2 * math.pi * k / segs
            r = radius(th, y)
            ring.append(bm.verts.new(V(r * math.cos(th), y, BORE_Z + r * math.sin(th))))
        rings.append(ring)
    for a, b_ in zip(rings[:-1], rings[1:]):
        for k in range(segs):
            j = (k + 1) % segs
            bm.faces.new([a[k], a[j], b_[j], b_[k]])
    crown = [bm.verts.new(V((r_in + 0.55) * math.cos(2 * math.pi * k / segs), y_front + 0.55,
                            BORE_Z + (r_in + 0.55) * math.sin(2 * math.pi * k / segs))) for k in range(segs)]
    inner0 = [bm.verts.new(V(r_in * math.cos(2 * math.pi * k / segs), y_front + 1.05,
                             BORE_Z + r_in * math.sin(2 * math.pi * k / segs))) for k in range(segs)]
    inner1 = [bm.verts.new(V(r_in * math.cos(2 * math.pi * k / segs), y_front + 36.0,
                             BORE_Z + r_in * math.sin(2 * math.pi * k / segs))) for k in range(segs)]
    o0 = rings[0]
    for k in range(segs):
        j = (k + 1) % segs
        bm.faces.new([o0[j], o0[k], crown[k], crown[j]])
        bm.faces.new([crown[j], crown[k], inner0[k], inner0[j]])
        bm.faces.new([inner0[k], inner1[k], inner1[j], inner0[j]])
    bm.faces.new(list(reversed(inner1)))
    bm.faces.new(rings[-1])
    return bm


barrel = obj(fluted_tube(Y_FRONT + 1.0, -20.5, BARREL_R, BORE_R), "DE_Barrel", "DE_NICKEL")
barrel.data.materials.append(MAT["DE_DARK"])
bm = bmesh.new(); bm.from_mesh(barrel.data)
for f in bm.faces:
    c = f.calc_center_median() / MM
    if math.hypot(c.x, c.z - BORE_Z) < BORE_R + 0.15 and c.y > Y_FRONT + 1.8:
        f.material_index = 1
bm.to_mesh(barrel.data); bm.free()
bevel_and_smooth(barrel, width=0.0, angle=44.0, do_bevel=False)

# Rounded dome-conforming chamber hood (starts cleanly at Y=-21.0 inside rear slide!)
hood_xz = [(-7.5, BORE_Z), (7.5, BORE_Z)] + [
    (7.5 * math.cos(math.pi * k / 16), 34.0 + 5.7 * math.sin(math.pi * k / 16)) for k in range(17)
]
hood = obj(prism(hood_xz, -21.0, 2.9, "Y"), "tmp_hood", "DE_NICKEL")
hood_c = obj(cyl("Y", 8.3, -21.0, 2.9, 0.0, BORE_Z, 48), "tmp_hoodc", "DE_NICKEL")
boolean(hood, [hood_c], op="UNION")
bpy.data.objects.remove(hood_c, do_unlink=True)
boolean(hood, [cutter(cyl("Y", BORE_R, -22.5, 4.0, 0.0, BORE_Z, 44), "c_chamber")])
bevel_and_smooth(hood, width=0.25, angle=34.0, segs=3)
hood.name = "DE_BarrelHood"
for o in (barrel, hood):
    bind(o, "WPN_Barrel", "Crown")

# ===========================================================================
# 5. CURVED EXTENDED DUST COVER & REFINED 1913 PICATINNY RAIL (WPN_root)
# ===========================================================================
dc_raw = [(-DC_W, DC_BOT), (DC_W, DC_BOT), (DC_W, DC_TOP), (-DC_W, DC_TOP)]
dc_poly = fillet_poly(dc_raw, [2.4, 2.4, 0.60, 0.60], segs=6)
dc = obj(loft_curved_nose_prism(dc_poly, Y_FRONT + 1.8, DC_CUT_Y + 3.5, r_nose=1.35, n_nose=5),
         "DE_DustCover", "DE_BLUED")
dcuts = []
for sx in (1, -1):
    dcuts.append(cutter(prism(stadium(-205.5, -69.5, 3.4, 11.4, 20),
                              (DC_W - 1.20) * sx, (DC_W + 2.5) * sx, "X"), f"c_dcgroove_{sx}"))
boolean(dc, dcuts)

# Smoothly curved 1913 under-rail with rounded lug fillets & curved rear sweep into trigger guard!
rail_raw = [
    (-8.8, -3.1), (-10.2, -1.6), (-8.8, -0.1), (-7.8, 0.4), (-7.8, 1.4),
    (7.8, 1.4), (7.8, 0.4), (8.8, -0.1), (10.2, -1.6), (8.8, -3.1), (7.4, -3.6), (-7.4, -3.6),
]
rail_xz = fillet_poly(rail_raw, [0.45, 0.55, 0.45, 0.3, 0.2, 0.2, 0.3, 0.45, 0.55, 0.45, 0.55, 0.55], segs=3)
rail = obj(prism(rail_xz, -206.5, -66.0, "Y"), "DE_Rail", "DE_BLUED")
rcuts = [cutter(box(-11.5, 11.5, -201.0 + k * 10.5, -201.0 + k * 10.5 + 4.8, -4.5, -1.1), f"c_rslot_{k}") for k in range(11)]
rail_ramp_poly = fillet_poly([(-83.0, -4.5), (-65.0, -4.5), (-65.0, 0.9), (-75.5, -3.6)], [0.3, 0.3, 1.2, 3.5], 6)
rail_nose_poly = fillet_poly([(-208.5, -4.5), (-202.5, -4.5), (-208.5, -0.2)], [0.3, 1.5, 1.5], 6)
rcuts.append(cutter(prism(rail_ramp_poly, -12.0, 12.0, "X"), "c_rail_ramp"))
rcuts.append(cutter(prism(rail_nose_poly, -12.0, 12.0, "X"), "c_rail_nose"))
boolean(rail, rcuts)

rod = obj(cyl("Y", 2.65, Y_FRONT + 1.8, -66.0, 0.0, ROD_Z, 36), "DE_GuideRod", "DE_NICKEL")
# Smoothly domed concentric recoil plug cap
bm_rc = bmesh.new()
rc_prof = [(0.0, Y_FRONT + 2.8), (3.15, Y_FRONT + 2.8), (3.15, Y_FRONT + 1.3),
           (2.85, Y_FRONT + 0.95), (1.80, Y_FRONT + 0.85), (0.0, Y_FRONT + 0.82)]
rcrings = []
for rad, yy in rc_prof:
    if rad <= 1e-4:
        rcrings.append([bm_rc.verts.new(V(0.0, yy, ROD_Z))])
    else:
        rcrings.append([bm_rc.verts.new(V(rad * math.cos(2 * math.pi * k / 36), yy,
                                          ROD_Z + rad * math.sin(2 * math.pi * k / 36))) for k in range(36)])
for ra, rb in zip(rcrings[:-1], rcrings[1:]):
    if len(ra) == 1:
        for k in range(36):
            j = (k + 1) % 36
            bm_rc.faces.new([ra[0], rb[k], rb[j]])
    elif len(rb) == 1:
        for k in range(36):
            j = (k + 1) % 36
            bm_rc.faces.new([ra[j], ra[k], rb[0]])
    else:
        for k in range(36):
            j = (k + 1) % 36
            bm_rc.faces.new([ra[k], ra[j], rb[j], rb[k]])
rodcap = obj(bm_rc, "DE_GuideRodCap", "DE_DARK")

bevel_and_smooth(dc, width=0.38, angle=33.0, segs=3)
bevel_and_smooth(rail, width=0.22, angle=34.0, segs=3)
bevel_and_smooth(rod, width=0.14, angle=34.0, segs=2)
bevel_and_smooth(rodcap, width=0.0, angle=44.0, do_bevel=False)
for o in (dc, rail, rod, rodcap):
    bind(o, "WPN_root", "Chassis")

# ===========================================================================
# 6. Cleanup, manifest, CAD verification renders (including ADS & Macros!), save
# ===========================================================================
for o in list(COL_CUT.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for o in list(bpy.data.objects):
    if o.name.startswith("tmp_"):
        bpy.data.objects.remove(o, do_unlink=True)

ref.hide_render = True
ref.hide_viewport = True
ref_arm.hide_render = True

parts = [o for o in COL_PARTS.objects if o.type == "MESH"]
manifest = {
    "rev": "M1911DeadeyeBounty_20261227/Model_R3",
    "units": "m (1 mm = 0.001)",
    "muzzle": {"factory_socket_y_mm": -155.9, "crown_face_y_mm": Y_FRONT,
               "barrel_extension_mm": round(-155.9 - Y_FRONT, 2), "bore_z_mm": BORE_Z},
    "sights": {"peep_center_mm": [0.0, 41.20, SIGHT_Z], "front_blade_top_mm": [0.0, -204.0, SIGHT_Z + 0.30],
               "front_dot_mm": [0.0, -203.70, SIGHT_Z - 0.30], "peep_inner_diam_mm": 4.90, "blade_width_mm": 1.70},
    "tally_rounds_y_mm": [round(y, 2) for y in TALLY_Y],
    "parts": {},
}
total = 0
for o in parts:
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    t = tris(o)
    total += t
    mn_mm = [round(min(v[i] for v in bb) / MM, 2) for i in range(3)]
    mx_mm = [round(max(v[i] for v in bb) / MM, 2) for i in range(3)]
    assert all(-260.0 <= val <= 260.0 for val in mn_mm + mx_mm), f"EXPLODED_VERTEX in {o.name}: {mn_mm}..{mx_mm}"
    manifest["parts"][o.name] = {
        "slot": o.get("de_slot"), "bone": o.get("de_bone"), "tris": t,
        "materials": [m.name for m in o.data.materials],
        "min_mm": mn_mm, "max_mm": mx_mm,
    }
manifest["total_tris"] = total
(OUT_DIR / "deadeye_cad_manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
print("DE_CAD_R3_TRIS", total, len(parts), flush=True)

scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x, scene.render.resolution_y = 1600, 900
world = bpy.data.worlds.new("W"); scene.world = world
world.use_nodes = True
_wnt = world.node_tree
bg = _wnt.nodes.get("Background") or _wnt.nodes.new("ShaderNodeBackground")
_wo = next((n for n in _wnt.nodes if n.type == "OUTPUT_WORLD"), None) or _wnt.nodes.new("ShaderNodeOutputWorld")
if not _wo.inputs["Surface"].is_linked:
    _wnt.links.new(bg.outputs["Background"], _wo.inputs["Surface"])
bg.inputs[0].default_value = (0.42, 0.43, 0.46, 1); bg.inputs[1].default_value = 0.85
for nm, rot, en in (("Key", (48, 12, 42), 3.6), ("Fill", (58, -18, 200), 1.9), ("Top", (8, 0, 0), 1.6)):
    L = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN"))
    L.rotation_euler = tuple(math.radians(a) for a in rot); L.data.energy = en
    scene.collection.objects.link(L)
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); scene.collection.objects.link(cam)
cam.data.clip_start = 0.002
scene.camera = cam
CEN = Vector((0.0, -0.075, -0.02))
for name, (kind, loc, tgt, p) in {
    "cad_r3_left": ("ORTHO", CEN + Vector((0.6, 0, 0)), CEN, 0.31),
    "cad_r3_right": ("ORTHO", CEN + Vector((-0.6, 0, 0)), CEN, 0.31),
    "cad_r3_hero": ("PERSP", CEN + Vector((0.32, -0.34, 0.14)), CEN, 50),
    "cad_r3_ads": ("PERSP", Vector((0.0, 0.24, 0.04520)), Vector((0.0, -0.204, 0.04520)), 92),
    "cad_r3_sight_front34": ("PERSP", Vector((0.036, -0.236, 0.060)), Vector((0.0, -0.208, 0.0435)), 68),
    "cad_r3_sight_rear34": ("PERSP", Vector((0.044, 0.068, 0.060)), Vector((0.0, 0.037, 0.0442)), 68),
}.items():
    cam.data.type = kind
    if kind == "ORTHO":
        cam.data.ortho_scale = p
    else:
        cam.data.lens = p
    cam.location = loc
    cam.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(REV_DIR / f"{name}.png")
    bpy.ops.render.render(write_still=True)

bpy.ops.wm.save_as_mainfile(filepath=str(OUT_DIR / "M1911_DE_CAD_R3_Master.blend"))
print("STEP1_DEADEYE_CAD_R3_DONE", OUT_DIR, flush=True)
