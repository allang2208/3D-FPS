r"""High-Craft 3A Aerospace CNC Legendary Iron Sights — Blender 5.1 CAD + Cycles 2K PBR Bake + 4-LOD FBX Pipeline.

Builds 7 bespoke theme-matched CNC iron sight sets (Rear + Front = 14 precision meshes, 4 LODs each):
  1. M4Frost       (01 M4A1 霜穹秘仪)       — Pivoted folding sights seated in FrostArcane's built-in CNC bases
  2. M4Energy      (02 M4A1 能量加速)       — Rail-clamped CNC sights, front shifted to Y=32.5cm (ZERO cowl clipping!)
  3. AKMFireLance  (03 AKM 火长矛 R25/V4)   — Direct replacement for noisy boxy sights on Exterior & OpticClear
  4. AKMAegis      (04 AKM 魔晶护盾 R7)     — Rail-clamped CNC sights on AEGIS-74MC R7 top rail (48.3cm sight radius!)
  5. ASH12Eclipse  (07 ASH-12 蚀日)         — Crown-saddle rear + rail-clamped front (eliminates solid grey brick!)
  6. ASH12RoseLine (08 ASH-12 蔷薇线)       — Crown-saddle rear + rail-clamped front (eliminates solid grey brick!)
  7. M16Astral     (10 M16A2 星陨仪轨)      — Rail-clamped celestial sights cleanly above Z=17.68cm top rail wall!

Outputs (strictly following WORKFLOW.md §4.1):
  F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LegendaryIronSightAudit_20261225\
    - Master\LegendaryIronSights_Master.blend
    - Textures\T_LegIron_<Theme>_{BaseColor,ORM,NormalDX,Emissive}_2K.png
    - FBX\SM_<Theme>_{Rear,Front}Sight_LOD{0..3}.fbx
    - cnc_irons_manifest.json
"""
import json
import math
import time
from pathlib import Path
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

t0 = time.time()
MM = 0.001

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LegendaryIronSightAudit_20261225")
TEX_DIR  = PROD_DIR / "Textures"
FBX_DIR  = PROD_DIR / "FBX"
MAS_DIR  = PROD_DIR / "Master"
for d in (PROD_DIR, TEX_DIR, FBX_DIR, MAS_DIR):
    d.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0  # Exact 1.0 m -> 100.0 UE cm with FBX_SCALE_NONE

# Configure Cycles for fast crisp AO + Normal baking
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons.get("cycles")
if prefs:
    cp = prefs.preferences
    for dev_type in ("OPTIX", "CUDA", "NONE"):
        try:
            cp.compute_device_type = dev_type
            cp.get_devices()
            if dev_type != "NONE" and any(d.type == dev_type for d in cp.devices):
                for d in cp.devices:
                    d.use = (d.type == dev_type)
                scene.cycles.device = "GPU"
                print(f"CYCLES_DEVICE: GPU ({dev_type})", flush=True)
                break
        except Exception:
            pass
    else:
        scene.cycles.device = "CPU"
scene.cycles.samples = 48
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 2
scene.cycles.diffuse_bounces = 1
scene.cycles.bake_type = "AO"

# ─────────────────────────────────────────────────────────────────────────────
# Exact Theme & Geometric Specifications (all distances in mm; Blender -Y = UE +Y!)
# ─────────────────────────────────────────────────────────────────────────────
THEMES = {
    "M4Frost": {
        "rear_base_mode": "frost_hinge",
        "front_base_mode": "frost_hinge",
        "rear_dz_mm": 23.60,
        "front_dz_mm": 23.72,
        "hood_style": "open_round",
        "ear_style": "nordic",
        "primary_rgb":  (0.085, 0.115, 0.155), "primary_met": 0.86, "primary_rgh": 0.30,
        "accent_rgb":   (0.62,  0.74,  0.84),  "accent_met":  0.92, "accent_rgh":  0.22,
        "hardware_rgb": (0.50,  0.58,  0.66),  "hardware_met":0.92, "hardware_rgh":0.22,
        "tritium_rgb":  (0.24,  0.94,  1.00),
    },
    "M4Energy": {
        "rear_base_mode": "picatinny",
        "front_base_mode": "picatinny",
        "rear_dz_mm": 20.50,
        "front_dz_mm": 19.75,
        "hood_style": "open_hex",
        "ear_style": "angular",
        "primary_rgb":  (0.078, 0.088, 0.105), "primary_met": 0.88, "primary_rgh": 0.30,
        "accent_rgb":   (0.76,  0.80,  0.84),  "accent_met":  0.94, "accent_rgh":  0.20,
        "hardware_rgb": (0.78,  0.46,  0.20),  "hardware_met":0.94, "hardware_rgh":0.22,
        "tritium_rgb":  (1.00,  0.64,  0.14),
    },
    "AKMFireLance": {
        "rear_base_mode": "picatinny",
        "front_base_mode": "pedestal",
        "rear_y_len_mm": 15.5,
        "rear_dz_mm": 13.00,
        "front_dz_mm": 30.00,
        "hood_style": "full_round",
        "ear_style": "armored",
        "primary_rgb":  (0.080, 0.088, 0.102), "primary_met": 0.86, "primary_rgh": 0.33,
        "accent_rgb":   (0.78,  0.38,  0.18),  "accent_met":  0.94, "accent_rgh":  0.22,
        "hardware_rgb": (0.68,  0.36,  0.18),  "hardware_met":0.94, "hardware_rgh":0.24,
        "tritium_rgb":  (1.00,  0.48,  0.08),
    },
    "AKMAegis": {
        "rear_base_mode": "picatinny",
        "front_base_mode": "picatinny",
        "rear_dz_mm": 22.90,
        "front_dz_mm": 22.80,
        "hood_style": "open_hex",
        "ear_style": "shield",
        "primary_rgb":  (0.088, 0.098, 0.122), "primary_met": 0.82, "primary_rgh": 0.31,
        "accent_rgb":   (0.50,  0.60,  0.72),  "accent_met":  0.90, "accent_rgh":  0.23,
        "hardware_rgb": (0.58,  0.64,  0.72),  "hardware_met":0.92, "hardware_rgh":0.22,
        "tritium_rgb":  (0.22,  0.70,  1.00),
    },
    "ASH12Eclipse": {
        "rear_base_mode": "crown_saddle",
        "front_base_mode": "picatinny",
        "front_y_len_mm": 16.0,
        "crown_y_len_mm": 8.4,
        "rear_dz_mm": 13.40,
        "front_dz_mm": 27.23,
        "crown_half_w_mm": 9.5,
        "hood_style": "open_round",
        "ear_style": "angular",
        "primary_rgb":  (0.075, 0.080, 0.094), "primary_met": 0.86, "primary_rgh": 0.31,
        "accent_rgb":   (0.76,  0.13,  0.10),  "accent_met":  0.34, "accent_rgh":  0.26,
        "hardware_rgb": (0.54,  0.56,  0.62),  "hardware_met":0.92, "hardware_rgh":0.22,
        "tritium_rgb":  (1.00,  0.60,  0.14),
    },
    "ASH12RoseLine": {
        "rear_base_mode": "crown_saddle",
        "front_base_mode": "picatinny",
        "front_y_len_mm": 16.0,
        "crown_y_len_mm": 9.0,
        "rear_dz_mm": 13.50,
        "front_dz_mm": 22.30,
        "crown_half_w_mm": 10.2,
        "hood_style": "open_round",
        "ear_style": "nordic",
        "primary_rgb":  (0.74,  0.55,  0.59),  "primary_met": 0.08, "primary_rgh": 0.30,
        "accent_rgb":   (0.86,  0.56,  0.50),  "accent_met":  0.94, "accent_rgh":  0.20,
        "hardware_rgb": (0.76,  0.62,  0.60),  "hardware_met":0.92, "hardware_rgh":0.22,
        "tritium_rgb":  (1.00,  0.42,  0.68),
    },
    "M16Astral": {
        "rear_base_mode": "picatinny",
        "front_base_mode": "picatinny",
        "rear_dz_mm": 20.02,
        "front_dz_mm": 20.02,
        "hood_style": "open_round",
        "ear_style": "celestial",
        "primary_rgb":  (0.072, 0.105, 0.195), "primary_met": 0.78, "primary_rgh": 0.30,
        "accent_rgb":   (0.88,  0.74,  0.44),  "accent_met":  0.94, "accent_rgh":  0.20,
        "hardware_rgb": (0.66,  0.72,  0.80),  "hardware_met":0.92, "hardware_rgh":0.22,
        "tritium_rgb":  (0.30,  0.92,  1.00),
    },
}

# Zone tags stored in face int layer "ZoneID":
#   0 = Primary CNC chassis metal
#   1 = Accent trim / chamfer cheeks / collar
#   2 = Precision hardware (Torx bolt, pivot pin, windage dial)
#   3 = Ultra-matte anti-glare black aperture rim & front sight needle post
#   4 = Recessed luminous tritium alignment vials
ZONE_PRIMARY  = 0
ZONE_ACCENT   = 1
ZONE_HARDWARE = 2
ZONE_MATTEBLK = 3
ZONE_TRITIUM  = 4


# ─────────────────────────────────────────────────────────────────────────────
# Precision CAD BMesh Primitives (meters; clean bevels + exact outward normals!)
# ─────────────────────────────────────────────────────────────────────────────
def tag_faces(bm, faces, zone_id):
    lay = bm.faces.layers.int.get("ZoneID") or bm.faces.layers.int.new("ZoneID")
    for f in faces:
        if f.is_valid:
            f[lay] = int(zone_id)

def add_beveled_box(bm, x0, x1, y0, y1, z0, z1, bevel=0.35, segs=2, zone=ZONE_PRIMARY):
    """Create a chamfered/beveled box in mm coordinates."""
    before = set(bm.faces)
    cx, cy, cz = 0.5*(x0+x1)*MM, 0.5*(y0+y1)*MM, 0.5*(z0+z1)*MM
    sx, sy, sz = (x1-x0)*MM, (y1-y0)*MM, (z1-z0)*MM
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    for v in verts:
        v.co = Vector((cx + v.co.x*sx, cy + v.co.y*sy, cz + v.co.z*sz))
    fset = list({f for v in verts for f in v.link_faces})
    eset = list({e for f in fset for e in f.edges})
    if bevel > 0:
        bmax = min(sx, sy, sz) * 0.42
        bw = min(bevel * MM, bmax)
        if bw > 1e-6:
            bmesh.ops.bevel(bm, geom=eset, offset=bw, offset_type="OFFSET", segments=segs,
                            profile=0.5, affect="EDGES", clamp_overlap=True)
    new_faces = [f for f in bm.faces if f not in before]
    tag_faces(bm, new_faces, zone)
    return new_faces

def add_extruded_poly_x(bm, yz_pts_mm, x0_mm, x1_mm, bevel=0.30, segs=2, zone=ZONE_PRIMARY):
    """Extrude a 2D (y, z) polygon (in mm) along X from x0_mm to x1_mm with smooth edge bevels."""
    before = set(bm.faces)
    # Ensure CCW winding when viewed from +X
    area = 0.0
    n = len(yz_pts_mm)
    for i in range(n):
        y1, z1 = yz_pts_mm[i]
        y2, z2 = yz_pts_mm[(i+1) % n]
        area += (y1 * z2 - y2 * z1)
    pts = list(yz_pts_mm) if area > 0 else list(reversed(yz_pts_mm))

    v_l = [bm.verts.new(Vector((x0_mm*MM, y*MM, z*MM))) for (y, z) in pts]
    v_r = [bm.verts.new(Vector((x1_mm*MM, y*MM, z*MM))) for (y, z) in pts]
    faces = []
    # Caps: x0 face normal -> -X, x1 face normal -> +X
    faces.append(bm.faces.new(list(reversed(v_l))))
    faces.append(bm.faces.new(v_r))
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new([v_l[i], v_l[j], v_r[j], v_r[i]]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    if bevel > 0:
        eset = list({e for f in faces for e in f.edges})
        bmesh.ops.bevel(bm, geom=eset, offset=bevel*MM, offset_type="OFFSET", segments=segs,
                        profile=0.5, affect="EDGES", clamp_overlap=True)
    new_faces = [f for f in bm.faces if f not in before]
    tag_faces(bm, new_faces, zone)
    return new_faces

def add_extruded_poly_y(bm, xz_pts_mm, y0_mm, y1_mm, bevel=0.30, segs=2, zone=ZONE_PRIMARY):
    """Extrude a 2D (x, z) polygon (in mm) along Y from y0_mm to y1_mm with smooth edge bevels."""
    before = set(bm.faces)
    area = 0.0
    n = len(xz_pts_mm)
    for i in range(n):
        x1, z1 = xz_pts_mm[i]
        x2, z2 = xz_pts_mm[(i+1) % n]
        area += (x1 * z2 - x2 * z1)
    pts = list(xz_pts_mm) if area > 0 else list(reversed(xz_pts_mm))

    v_f = [bm.verts.new(Vector((x*MM, y0_mm*MM, z*MM))) for (x, z) in pts]
    v_b = [bm.verts.new(Vector((x*MM, y1_mm*MM, z*MM))) for (x, z) in pts]
    faces = []
    faces.append(bm.faces.new(v_f))
    faces.append(bm.faces.new(list(reversed(v_b))))
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new([v_f[i], v_b[i], v_b[j], v_f[j]]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    if bevel > 0:
        eset = list({e for f in faces for e in f.edges})
        bmesh.ops.bevel(bm, geom=eset, offset=bevel*MM, offset_type="OFFSET", segments=segs,
                        profile=0.5, affect="EDGES", clamp_overlap=True)
    new_faces = [f for f in bm.faces if f not in before]
    tag_faces(bm, new_faces, zone)
    return new_faces

def add_cylinder(bm, p0_mm, p1_mm, r0_mm, r1_mm=None, segs=32, bevel=0.18, zone=ZONE_HARDWARE):
    """Create a smooth beveled cylinder between p0_mm and p1_mm."""
    before = set(bm.faces)
    if r1_mm is None:
        r1_mm = r0_mm
    p0 = Vector(p0_mm) * MM
    p1 = Vector(p1_mm) * MM
    d = p1 - p0
    length = d.length
    if length < 1e-7:
        return []
    mid = 0.5 * (p0 + p1)
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    mat = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
    res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                radius1=r0_mm*MM, radius2=r1_mm*MM, depth=length, matrix=mat)
    verts = res["verts"]
    fset = list({f for v in verts for f in v.link_faces})
    bmesh.ops.recalc_face_normals(bm, faces=fset)
    if bevel > 0:
        cap_edges = [e for f in fset for e in f.edges if len(f.verts) > 4]
        cap_edges = list(set(cap_edges))
        if cap_edges:
            bw = min(bevel*MM, min(r0_mm, r1_mm)*MM*0.35, length*0.35)
            bmesh.ops.bevel(bm, geom=cap_edges, offset=bw, offset_type="OFFSET", segments=2,
                            profile=0.5, affect="EDGES", clamp_overlap=True)
    new_faces = [f for f in bm.faces if f not in before]
    tag_faces(bm, new_faces, zone)
    return new_faces

def add_knurled_drum_x(bm, x0_mm, x1_mm, cy_mm, cz_mm, r_mm, teeth=20, zone=ZONE_HARDWARE):
    """Build a genuine 3D knurled windage/elevation dial cylinder along X."""
    n = teeth * 2
    yz_pts = []
    for i in range(n):
        ang = 2.0 * math.pi * i / n
        rr = r_mm if (i % 2 == 0) else (r_mm - 0.30)
        yz_pts.append((cy_mm + rr * math.cos(ang), cz_mm + rr * math.sin(ang)))
    return add_extruded_poly_x(bm, yz_pts, x0_mm, x1_mm, bevel=0.14, segs=1, zone=zone)

def add_torx_bolt_x(bm, x_outer_mm, cy_mm, cz_mm, dir_x=-1.0, r_head=2.45, depth=1.35, zone=ZONE_HARDWARE):
    """Build a crisp cylindrical countersunk hex/Torx rail cross-bolt head facing dir_x."""
    x_in = x_outer_mm - dir_x * depth
    add_cylinder(bm, (x_in, cy_mm, cz_mm), (x_outer_mm, cy_mm, cz_mm), r_head, r_head * 0.94, segs=24, bevel=0.22, zone=zone)
    # Recessed dark socket core cap (simulated with slight dark center socket)
    add_cylinder(bm, (x_outer_mm - dir_x*0.15, cy_mm, cz_mm), (x_outer_mm + dir_x*0.12, cy_mm, cz_mm),
                 r_head * 0.48, r_head * 0.44, segs=6, bevel=0.06, zone=ZONE_MATTEBLK)

def add_ring_y(bm, cx_mm, cz_mm, y0_mm, y1_mm, r_in_mm, r_out_mm, segs=48, arc_deg=360.0, start_deg=0.0,
               bevel=0.18, zone=ZONE_MATTEBLK, outer_oct=False):
    """Build a razor-clean beveled circular (or open-top arc, or faceted-outer) sight ring/hood along Y!"""
    before = set(bm.faces)
    is_full = arc_deg >= 359.5
    n_steps = segs if is_full else max(12, int(round(segs * arc_deg / 360.0)))
    n_pts = n_steps if is_full else (n_steps + 1)

    v_if, v_ib, v_of, v_ob = [], [], [], []
    for i in range(n_pts):
        ang = math.radians(start_deg + (arc_deg * i / n_steps))
        ca, sa = math.cos(ang), math.sin(ang)
        # Inner wall always dead-true circular for crystal-clear optical concentricity!
        xi = cx_mm + r_in_mm * ca
        zi = cz_mm + r_in_mm * sa
        if outer_oct:
            # Subtle aerospace hexagonal/octagonal outer bevel accent while keeping inner ring circular
            ro = r_out_mm * (1.0 + 0.06 * abs(math.cos(3.0 * ang)))
        else:
            ro = r_out_mm
        xo = cx_mm + ro * ca
        zo = cz_mm + ro * sa
        v_if.append(bm.verts.new(Vector((xi*MM, y0_mm*MM, zi*MM))))
        v_ib.append(bm.verts.new(Vector((xi*MM, y1_mm*MM, zi*MM))))
        v_of.append(bm.verts.new(Vector((xo*MM, y0_mm*MM, zo*MM))))
        v_ob.append(bm.verts.new(Vector((xo*MM, y1_mm*MM, zo*MM))))

    faces = []
    lim = n_steps
    for i in range(lim):
        j = (i + 1) % n_pts
        # Inner bore
        faces.append(bm.faces.new([v_if[i], v_if[j], v_ib[j], v_ib[i]]))
        # Outer wall
        faces.append(bm.faces.new([v_of[i], v_ob[i], v_ob[j], v_of[j]]))
        # Front face (y0)
        faces.append(bm.faces.new([v_of[i], v_of[j], v_if[j], v_if[i]]))
        # Rear face (y1)
        faces.append(bm.faces.new([v_ib[i], v_ib[j], v_ob[j], v_ob[i]]))
    if not is_full:
        # Close start and end radial caps!
        faces.append(bm.faces.new([v_if[0], v_ib[0], v_ob[0], v_of[0]]))
        faces.append(bm.faces.new([v_of[-1], v_ob[-1], v_ib[-1], v_if[-1]]))

    bmesh.ops.recalc_face_normals(bm, faces=faces)
    if bevel > 0:
        # Bevel ONLY sharp rim edges (> 35 deg) so smooth radial seams stay pristine!
        sharp_edges = [e for f in faces for e in f.edges if e.calc_face_angle(0.0) > math.radians(32.0)]
        sharp_edges = list(set(sharp_edges))
        if sharp_edges:
            bw = min(bevel*MM, (r_out_mm - r_in_mm)*MM*0.30, abs(y1_mm - y0_mm)*MM*0.30)
            bmesh.ops.bevel(bm, geom=sharp_edges, offset=bw, offset_type="OFFSET", segments=2,
                            profile=0.5, affect="EDGES", clamp_overlap=True)
    new_faces = [f for f in bm.faces if f not in before]
    tag_faces(bm, new_faces, zone)
    return new_faces


# ─────────────────────────────────────────────────────────────────────────────
# Rail Clamp / Saddle / Hinge Base Builders (Z=0 is EXACT rail top / hinge plane!)
# ─────────────────────────────────────────────────────────────────────────────
def build_picatinny_clamp_base(bm, y_len_mm=19.0, top_h_mm=4.6, zone_body=ZONE_PRIMARY, zone_accent=ZONE_ACCENT):
    """True MIL-STD-1913 CNC rail clamp base. Z=0.0 mm sits FLUSH on rail top teeth; dovetail jaws wrap down to Z=-4.2 mm!"""
    hy = y_len_mm * 0.5
    # 1) Main monolithic billet clamp body sitting on Z=0..top_h with angled MIL-STD-1913 dovetail jaws wrapping down
    clamp_xz = [
        (-10.8,  0.0), (-12.5, -1.6), (-12.5, -3.5), (-10.9, -4.3),
        (-9.4,  -4.3), (-9.4,  -2.2), (-10.2, -1.2), (-10.2,  0.0),
        ( 10.2,  0.0), ( 10.2, -1.2), (  9.4, -2.2), (  9.4, -4.3),
        ( 10.9, -4.3), ( 12.5, -3.5), ( 12.5, -1.6), ( 10.8,  0.0),
        ( 11.4,  1.2), ( 10.2,  top_h_mm), (-10.2, top_h_mm), (-11.4, 1.2),
    ]
    add_extruded_poly_y(bm, clamp_xz, -hy, hy, bevel=0.35, segs=2, zone=zone_body)
    # 2) Central rail recoil lug gripping down into the Picatinny cross-slot (-2.4..0.0 mm)
    add_beveled_box(bm, -9.2, 9.2, -2.2, 2.2, -2.5, 0.2, bevel=0.22, segs=1, zone=ZONE_HARDWARE)
    # 3) Left-side machined locking clamp bar (accent contrast!) + Torx cross-bolt
    add_beveled_box(bm, -13.1, -11.4, -hy*0.76, hy*0.76, -3.8, 1.8, bevel=0.30, segs=2, zone=zone_accent)
    add_torx_bolt_x(bm, -13.5, 0.0, -1.2, dir_x=-1.0, r_head=2.35, depth=1.2, zone=ZONE_HARDWARE)
    # Right-side threaded boss nut
    add_cylinder(bm, (11.6, 0.0, -1.2), (13.2, 0.0, -1.2), 2.30, 2.10, segs=24, bevel=0.20, zone=ZONE_HARDWARE)
    # 4) Sculpted twin pivot cheeks rising above deck (top_h -> top_h+3.2) + transverse hinge pin!
    cheeks_yz = [(-hy*0.65, top_h_mm-0.3), (hy*0.65, top_h_mm-0.3), (hy*0.42, top_h_mm+3.4), (-hy*0.42, top_h_mm+3.4)]
    for sgn in (-1.0, 1.0):
        x0, x1 = (7.2, 10.2) if sgn > 0 else (-10.2, -7.2)
        add_extruded_poly_x(bm, cheeks_yz, x0, x1, bevel=0.28, segs=2, zone=zone_accent)
    add_cylinder(bm, (-10.7, 0.0, top_h_mm+1.8), (10.7, 0.0, top_h_mm+1.8), 1.65, 1.65, segs=24, bevel=0.18, zone=ZONE_HARDWARE)
    return top_h_mm + 2.2  # Stem junction Z

def build_crown_saddle_base(bm, half_w_mm=9.5, y_len_mm=8.4, zone_body=ZONE_PRIMARY, zone_accent=ZONE_ACCENT):
    """Form-fitted low-profile CNC flush saddle seated strictly inside the ASH-12 rear wedge flat crown (ZERO rear or side overhang!)."""
    hy = y_len_mm * 0.5
    hw = half_w_mm
    # Flush flat base seated slightly into crown top (Z=-0.6mm) with inward-beveled lower flanks (NO hanging claws!)
    saddle_xz = [
        (-hw + 0.3, -0.6), (-hw - 0.5, 0.8), (-hw + 0.6, 3.0),
        ( hw - 0.6,  3.0), ( hw + 0.5, 0.8), ( hw - 0.3, -0.6),
    ]
    add_extruded_poly_y(bm, saddle_xz, -hy, hy, bevel=0.30, segs=2, zone=zone_body)
    # Sleek flush accent side cheek plates riding cleanly above the crown top
    for sgn in (-1.0, 1.0):
        x0, x1 = (hw - 0.5, hw + 0.8) if sgn > 0 else (-hw - 0.8, -hw + 0.5)
        add_beveled_box(bm, x0, x1, -hy*0.72, hy*0.72, 0.1, 2.2, bevel=0.22, segs=2, zone=zone_accent)
    add_torx_bolt_x(bm, -hw - 1.1, 0.0, 1.1, dir_x=-1.0, r_head=1.35, depth=0.7, zone=ZONE_HARDWARE)
    add_torx_bolt_x(bm,  hw + 1.1, 0.0, 1.1, dir_x=+1.0, r_head=1.35, depth=0.7, zone=ZONE_HARDWARE)
    return 2.9  # Stem junction Z

def build_frost_hinge_base(bm, zone_body=ZONE_PRIMARY, zone_accent=ZONE_ACCENT):
    """Precision knuckle barrel sitting inside FrostArcane's built-in CNC folding sight ears (origin Z=0 = hinge pin!)."""
    # Central machined pivot cylinder fitting cleanly between FrostArcane's X=+-7.1mm ears
    add_cylinder(bm, (-6.8, 0.0, 0.0), (6.8, 0.0, 0.0), 3.4, 3.4, segs=32, bevel=0.30, zone=zone_body)
    # Exposed metallic hinge pin caps + spring detent collar rings
    add_cylinder(bm, (-7.4, 0.0, 0.0), (7.4, 0.0, 0.0), 1.65, 1.65, segs=24, bevel=0.16, zone=ZONE_HARDWARE)
    for sgn in (-1.0, 1.0):
        x0, x1 = (4.8, 6.4) if sgn > 0 else (-6.4, -4.8)
        add_cylinder(bm, (x0, 0.0, 0.0), (x1, 0.0, 0.0), 3.65, 3.65, segs=32, bevel=0.20, zone=zone_accent)
    return 2.6

def build_pedestal_base(bm, y_len_mm=24.0, base_h_mm=7.5, zone_body=ZONE_PRIMARY, zone_accent=ZONE_ACCENT):
    """Sleek tapered CNC aerospace nose pedestal (for FireLance front dorsal deck, replacing chunky trapezoid!)."""
    hy = y_len_mm * 0.5
    ped_xz = [(-10.5, -1.8), (-9.6, 1.8), (-6.8, base_h_mm), (6.8, base_h_mm), (9.6, 1.8), (10.5, -1.8)]
    add_extruded_poly_y(bm, ped_xz, -hy*0.72, hy*0.72, bevel=0.45, segs=2, zone=zone_body)
    # Tapered front & rear aerodynamic fairings
    fair_yz = [(-hy, -1.5), (-hy*0.65, base_h_mm-0.5), (hy*0.65, base_h_mm-0.5), (hy, -1.5)]
    add_extruded_poly_x(bm, fair_yz, -6.4, 6.4, bevel=0.40, segs=2, zone=zone_body)
    # Accent copper/steel side cheek strips + recessed Torx fastener
    for sgn in (-1.0, 1.0):
        x0, x1 = (6.6, 8.8) if sgn > 0 else (-8.8, -6.6)
        add_beveled_box(bm, x0, x1, -hy*0.48, hy*0.48, 0.8, 4.8, bevel=0.28, segs=2, zone=zone_accent)
    add_torx_bolt_x(bm, -9.2, 0.0, 2.6, dir_x=-1.0, r_head=1.85, depth=0.9, zone=ZONE_HARDWARE)
    add_torx_bolt_x(bm,  9.2, 0.0, 2.6, dir_x=+1.0, r_head=1.85, depth=0.9, zone=ZONE_HARDWARE)
    return base_h_mm - 0.5


# ─────────────────────────────────────────────────────────────────────────────
# High-Craft Rear Sight Head (Twin Protective Wings + Slim 48-Seg Ghost Ring + Windage Dial + Tritium!)
# ─────────────────────────────────────────────────────────────────────────────
def build_rear_sight(theme_name, cfg):
    bm = bmesh.new()
    z_aim = float(cfg["rear_dz_mm"])
    bmode = cfg["rear_base_mode"]
    ear_style = cfg["ear_style"]

    if bmode == "picatinny":
        # Compact base height when z_aim is low (e.g. FireLance 13mm)
        th = 3.2 if z_aim < 15.0 else 4.6
        z_stem = build_picatinny_clamp_base(bm, y_len_mm=cfg.get("rear_y_len_mm", 18.0), top_h_mm=th)
    elif bmode == "crown_saddle":
        z_stem = build_crown_saddle_base(bm, half_w_mm=cfg.get("crown_half_w_mm", 10.0), y_len_mm=cfg.get("crown_y_len_mm", 10.0))
    elif bmode == "frost_hinge":
        z_stem = build_frost_hinge_base(bm)
    else:
        z_stem = build_pedestal_base(bm)

    # Aperture ring parameters (wide-open 8.4 mm inner diameter, slim 1.25 mm wall -> crystal-clear ADS view!)
    r_in = 3.95 if z_aim < 14.5 else 4.25
    r_out = r_in + 1.25
    ring_y0, ring_y1 = -1.65, 1.65  # 3.3 mm axial depth (crisp optical aperture)

    # 1) Sculpted rear riser yoke bridging z_stem up to z_cradle = z_aim - r_out - 0.5
    z_cradle = max(z_stem + 0.6, z_aim - r_out - 0.4)
    if z_cradle > z_stem + 0.3:
        yoke_xz = [(-6.8, z_stem - 0.6), (-7.8, z_cradle), (7.8, z_cradle), (6.8, z_stem - 0.6)]
        add_extruded_poly_y(bm, yoke_xz, -4.2, 4.2, bevel=0.32, segs=2, zone=ZONE_PRIMARY)
        # Decorative accent cheek collar on riser
        add_beveled_box(bm, -7.8, 7.8, -3.4, 3.4, z_stem + 0.4, min(z_cradle - 0.4, z_stem + 4.0), bevel=0.25, segs=2, zone=ZONE_ACCENT)

    # 2) U-shaped cradle cross-bridge directly beneath the ghost ring
    add_beveled_box(bm, -8.8, 8.8, -3.4, 3.4, z_cradle - 1.6, z_cradle + 1.2, bevel=0.28, segs=2, zone=ZONE_PRIMARY)

    # 3) Twin sculpted aerospace protective ear wings flanking the ghost ring (X = +- (r_out + 1.3 .. r_out + 4.4))
    ex_in = r_out + 1.25
    ex_out = ex_in + 2.85
    ear_top = z_aim + r_out + 1.8
    if ear_style == "nordic":
        ear_yz = [(-3.6, z_cradle - 0.5), (3.8, z_cradle - 0.5), (3.0, ear_top - 1.4), (1.0, ear_top), (-2.2, ear_top - 0.8), (-3.8, z_aim)]
    elif ear_style == "celestial":
        ear_yz = [(-4.2, z_cradle - 0.5), (4.2, z_cradle - 0.5), (3.4, ear_top - 0.8), (0.0, ear_top + 0.6), (-3.2, ear_top - 1.0)]
    elif ear_style == "shield":
        ear_yz = [(-4.0, z_cradle - 0.5), (4.0, z_cradle - 0.5), (3.6, z_aim + 1.8), (1.8, ear_top), (-2.4, ear_top), (-4.0, z_aim + 0.5)]
    else:
        ear_yz = [(-3.8, z_cradle - 0.5), (3.8, z_cradle - 0.5), (2.8, ear_top), (-2.4, ear_top - 0.6), (-3.8, z_aim)]

    for sgn in (-1.0, 1.0):
        x0, x1 = (ex_in, ex_out) if sgn > 0 else (-ex_out, -ex_in)
        add_extruded_poly_x(bm, ear_yz, x0, x1, bevel=0.30, segs=2, zone=ZONE_PRIMARY)
        # Sculpted outer accent bevel ridge on each wing ear
        ax0, ax1 = (ex_out - 0.4, ex_out + 0.55) if sgn > 0 else (-ex_out - 0.55, -ex_out + 0.4)
        add_beveled_box(bm, ax0, ax1, -2.2, 2.2, z_cradle + 0.8, z_aim + 2.6, bevel=0.22, segs=1, zone=ZONE_ACCENT)
        # Dual recessed tritium alignment vials on REAR eye-facing face (+Y in Blender = eye-facing!)
        tx = sgn * (ex_in + 1.35)
        # Dark recessed bezel socket
        add_cylinder(bm, (tx, 2.75, z_aim), (tx, 3.65, z_aim), 1.15, 1.15, segs=20, bevel=0.10, zone=ZONE_MATTEBLK)
        # Glowing tritium glass dot
        add_cylinder(bm, (tx, 3.10, z_aim), (tx, 3.86, z_aim), 0.74, 0.68, segs=20, bevel=0.08, zone=ZONE_TRITIUM)

    # 4) Precision 48-segment slim ghost-ring aperture dead-centered at (0, 0, z_aim)!
    add_ring_y(bm, 0.0, z_aim, ring_y0, ring_y1, r_in, r_out, segs=48, arc_deg=360.0, bevel=0.16, zone=ZONE_MATTEBLK)
    # Lower stem connecting ghost ring cleanly to U-cradle
    add_beveled_box(bm, -2.0, 2.0, -1.5, 1.5, z_cradle + 0.2, z_aim - r_in - 0.35, bevel=0.20, segs=1, zone=ZONE_MATTEBLK)
    # Horizontal windage crossbar screw passing through cradle
    add_cylinder(bm, (-ex_out - 0.6, 0.0, z_cradle), (ex_out + 0.6, 0.0, z_cradle), 1.15, 1.15, segs=20, bevel=0.10, zone=ZONE_HARDWARE)

    # 5) Genuine 3D knurled windage adjustment drum on right side (+X in Blender/UE!)
    add_knurled_drum_x(bm, ex_out + 0.3, ex_out + 3.2, 0.0, z_cradle + 0.4, r_mm=3.1, teeth=18, zone=ZONE_HARDWARE)
    add_cylinder(bm, (ex_out + 3.0, 0.0, z_cradle + 0.4), (ex_out + 3.6, 0.0, z_cradle + 0.4), 1.9, 1.6, segs=20, bevel=0.12, zone=ZONE_ACCENT)

    mesh = bpy.data.meshes.new(f"SM_{theme_name}_RearSight")
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(f"SM_{theme_name}_RearSight", mesh)
    scene.collection.objects.link(ob)
    return ob


# ─────────────────────────────────────────────────────────────────────────────
# High-Craft Front Sight Head (Hooded Aerospace Post + Tapered Needle + Tritium Tip!)
# ─────────────────────────────────────────────────────────────────────────────
def build_front_sight(theme_name, cfg):
    bm = bmesh.new()
    z_aim = float(cfg["front_dz_mm"])
    bmode = cfg["front_base_mode"]
    hstyle = cfg["hood_style"]

    if bmode == "picatinny":
        z_stem = build_picatinny_clamp_base(bm, y_len_mm=cfg.get("front_y_len_mm", 17.5), top_h_mm=4.4)
    elif bmode == "frost_hinge":
        z_stem = build_frost_hinge_base(bm)
    elif bmode == "pedestal":
        z_stem = build_pedestal_base(bm, y_len_mm=24.0, base_h_mm=7.5)
    else:
        z_stem = build_picatinny_clamp_base(bm, y_len_mm=17.5, top_h_mm=4.4)

    # Front sight hood centered at exact z_aim (inner R=5.80mm -> airy unobstructed needle post!)
    r_in = 5.80
    r_out = 7.10
    hood_y0, hood_y1 = -3.6, 3.6

    # 1) Sculpted swept riser tower bridging z_stem up to hood cradle z_bot = z_aim - r_out + 0.1
    z_bot = z_aim - r_out + 0.1
    if z_bot > z_stem + 0.4:
        # Tapered aerospace riser column with chamfered front/rear bevels
        riser_xz = [(-6.0, z_stem - 0.5), (-4.6, z_bot + 1.0), (4.6, z_bot + 1.0), (6.0, z_stem - 0.5)]
        add_extruded_poly_y(bm, riser_xz, -4.2, 4.2, bevel=0.35, segs=2, zone=ZONE_PRIMARY)
        # Side accent chamfer plates on riser
        for sgn in (-1.0, 1.0):
            x0, x1 = (4.0, 5.6) if sgn > 0 else (-5.6, -4.0)
            add_beveled_box(bm, x0, x1, -3.0, 3.0, z_stem + 1.2, z_bot - 0.2, bevel=0.25, segs=2, zone=ZONE_ACCENT)
        # Precision elevation wheel tucked right under front hood collar
        add_knurled_drum_x(bm, -4.6, 4.6, 0.0, max(z_stem + 2.4, z_bot - 1.8), r_mm=2.3, teeth=16, zone=ZONE_HARDWARE)

    # 2) Sleek low-profile hood cradle collar seated cleanly under the circular hood
    add_beveled_box(bm, -5.4, 5.4, -3.9, 3.9, z_bot - 1.2, z_bot + 1.1, bevel=0.28, segs=2, zone=ZONE_PRIMARY)

    # 3) 48-segment Aerospace Protective Hood (open-top 296 deg arc OR full 360 deg ring)
    if hstyle == "full_round":
        add_ring_y(bm, 0.0, z_aim, hood_y0, hood_y1, r_in, r_out, segs=48, arc_deg=360.0, start_deg=0.0,
                   bevel=0.20, zone=ZONE_PRIMARY, outer_oct=False)
        # Accent decorative rim band around middle of hood
        add_ring_y(bm, 0.0, z_aim, -1.2, 1.2, r_out - 0.15, r_out + 0.45, segs=48, arc_deg=360.0, start_deg=0.0,
                   bevel=0.14, zone=ZONE_ACCENT, outer_oct=False)
    elif hstyle == "open_hex":
        # Open-top 294 deg arc (opening 66 deg at top: 57..123 deg open -> start=123, sweep=294)
        add_ring_y(bm, 0.0, z_aim, hood_y0, hood_y1, r_in, r_out, segs=48, arc_deg=294.0, start_deg=123.0,
                   bevel=0.20, zone=ZONE_PRIMARY, outer_oct=True)
        # Accent bevel rib along lower outer cheeks
        add_ring_y(bm, 0.0, z_aim, -1.6, 1.6, r_out - 0.1, r_out + 0.55, segs=48, arc_deg=210.0, start_deg=165.0,
                   bevel=0.14, zone=ZONE_ACCENT, outer_oct=True)
    else:
        # Sleek open-top circular hood (64 deg top sky window: start=122, sweep=296)
        add_ring_y(bm, 0.0, z_aim, hood_y0, hood_y1, r_in, r_out, segs=48, arc_deg=296.0, start_deg=122.0,
                   bevel=0.20, zone=ZONE_PRIMARY, outer_oct=False)
        add_ring_y(bm, 0.0, z_aim, -1.4, 1.4, r_out - 0.1, r_out + 0.45, segs=48, arc_deg=216.0, start_deg=162.0,
                   bevel=0.14, zone=ZONE_ACCENT, outer_oct=False)

    # 4) Precision Tapered Front Sight Needle Post — EXACT tip at Z = z_aim!
    #    Low base flange inside bottom of hood -> tall sleek tapered jet-black needle!
    post_base_z = z_aim - r_in - 0.4
    add_cylinder(bm, (0.0, 0.0, post_base_z), (0.0, 0.0, post_base_z + 1.25), 1.45, 1.15, segs=20, bevel=0.12, zone=ZONE_HARDWARE)
    post_xz = [
        (-0.82, post_base_z + 1.05),
        (-0.40, z_aim),
        ( 0.40, z_aim),
        ( 0.82, post_base_z + 1.05),
    ]
    add_extruded_poly_y(bm, post_xz, -0.82, 0.82, bevel=0.07, segs=1, zone=ZONE_MATTEBLK)

    # 5) Crisp Luminous Tritium Pinpoint Dot embedded on the REAR eye-facing (+Y in Blender) face of the front post
    add_cylinder(bm, (0.0, 0.50, z_aim - 0.90), (0.0, 1.15, z_aim - 0.90), 0.56, 0.50, segs=20, bevel=0.06, zone=ZONE_TRITIUM)

    mesh = bpy.data.meshes.new(f"SM_{theme_name}_FrontSight")
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(f"SM_{theme_name}_FrontSight", mesh)
    scene.collection.objects.link(ob)
    return ob


# ─────────────────────────────────────────────────────────────────────────────
# Smooth Weighted Normals + High-Utilization Shared 2K UV + Cycles AO + Clean PBR Synthesis
# ─────────────────────────────────────────────────────────────────────────────
def apply_weighted_normals(ob):
    bpy.context.view_layer.objects.active = ob
    for p in ob.data.polygons:
        p.use_smooth = True
    wn = ob.modifiers.new("WN", "WEIGHTED_NORMAL")
    wn.keep_sharp = True
    wn.weight = 50
    bpy.ops.object.modifier_apply(modifier=wn.name)

def unwrap_pair_shared_uv(ob_r, ob_f):
    """Jointly Smart-UV-Project Rear + Front sights onto ONE crisp 2048x2048 atlas (>14 px/mm!)."""
    bpy.ops.object.select_all(action="DESELECT")
    ob_r.select_set(True)
    ob_f.select_set(True)
    bpy.context.view_layer.objects.active = ob_r
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(52.0), island_margin=0.008, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(margin=0.010, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")

ZONE_RGB_CORNERS = [
    (0.0, 0.0, 0.0, 1.0),  # 0 = Primary (0,0,0) - gamma invariant!
    (1.0, 0.0, 0.0, 1.0),  # 1 = Accent  (1,0,0) - gamma invariant!
    (0.0, 1.0, 0.0, 1.0),  # 2 = Hardware(0,1,0) - gamma invariant!
    (0.0, 0.0, 1.0, 1.0),  # 3 = MatteBlk(0,0,1) - gamma invariant!
    (1.0, 1.0, 0.0, 1.0),  # 4 = Tritium (1,1,0) - gamma invariant!
]

def rasterize_zone_and_curvature(obs, res=2048):
    """Store 100% gamma-invariant 3-bit pure-{0,1} RGB corners in ZoneCol and curvature in CurvCol!"""
    for ob in obs:
        me = ob.data
        bm = bmesh.new()
        bm.from_mesh(me)
        zlay = bm.faces.layers.int.get("ZoneID")
        v_curv = {}
        for v in bm.verts:
            angs = [e.calc_face_angle(0.0) for e in v.link_edges if len(e.link_faces) == 2]
            mx = max(angs) if angs else 0.0
            c = max(0.0, min(1.0, (mx - math.radians(16.0)) / math.radians(48.0)))
            v_curv[v.index] = c
        bm.verts.ensure_lookup_table()
        col_lay  = bm.loops.layers.color.get("ZoneCol") or bm.loops.layers.color.new("ZoneCol")
        curv_lay = bm.loops.layers.color.get("CurvCol") or bm.loops.layers.color.new("CurvCol")
        for f in bm.faces:
            zid = int(f[zlay]) if zlay else 0
            zrgb = ZONE_RGB_CORNERS[max(0, min(4, zid))]
            for lp in f.loops:
                lp[col_lay] = zrgb
                cv = v_curv.get(lp.vert.index, 0.0)
                lp[curv_lay] = (cv, cv, cv, 1.0)
        bm.to_mesh(me)
        bm.free()

def bake_pair_textures(theme_name, cfg, ob_r, ob_f, res=2048):
    """Bake true Cycles AO + Gamma-Invariant 3-Bit ZoneID + Curvature -> Silky 2K PBR maps."""
    obs = [ob_r, ob_f]
    rasterize_zone_and_curvature(obs, res)

    ob_f.location = Vector((0.30, 0.0, 0.0))

    bmat = bpy.data.materials.new(f"TmpBake_{theme_name}")
    bmat.use_nodes = True
    nt = bmat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    vcol = nt.nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "ZoneCol"
    nt.links.new(vcol.outputs["Color"], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

    img_zone = bpy.data.images.new(f"TmpZone_{theme_name}", width=res, height=res, alpha=False, float_buffer=False)
    img_zone.colorspace_settings.name = "Non-Color"
    img_curv = bpy.data.images.new(f"TmpCurv_{theme_name}", width=res, height=res, alpha=False, float_buffer=False)
    img_curv.colorspace_settings.name = "Non-Color"
    img_ao   = bpy.data.images.new(f"TmpAO_{theme_name}",   width=res, height=res, alpha=False, float_buffer=False)
    img_ao.colorspace_settings.name = "Non-Color"

    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.select = True
    nt.nodes.active = tex_node

    for ob in obs:
        ob.data.materials.clear()
        ob.data.materials.append(bmat)

    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = ob_r

    # 1) Bake 3-bit pure-{0,1} ZoneID (1 sample, 100% gamma-invariant!)
    vcol.layer_name = "ZoneCol"
    tex_node.image = img_zone
    scene.cycles.samples = 1
    bpy.ops.object.bake(type="EMIT", margin=12, use_clear=True)

    # 2) Bake geometric bevel curvature (1 sample)
    vcol.layer_name = "CurvCol"
    tex_node.image = img_curv
    scene.cycles.samples = 1
    bpy.ops.object.bake(type="EMIT", margin=12, use_clear=True)

    # 3) Bake real Cycles Embree AO (48 samples)
    tex_node.image = img_ao
    scene.cycles.samples = 48
    bpy.ops.object.bake(type="AO", margin=12, use_clear=True)

    ob_f.location = Vector((0.0, 0.0, 0.0))

    z_px  = np.array(img_zone.pixels[:], dtype=np.float32).reshape((res, res, 4))
    c_px  = np.array(img_curv.pixels[:], dtype=np.float32).reshape((res, res, 4))[:, :, 0]
    ao_px = np.array(img_ao.pixels[:],   dtype=np.float32).reshape((res, res, 4))[:, :, 0]

    # Exact gamma-invariant 3-bit corner decode!
    rb = (z_px[:, :, 0] > 0.5)
    gb = (z_px[:, :, 1] > 0.5)
    bb = (z_px[:, :, 2] > 0.5)
    zone_id = np.where(rb & gb, 4, np.where(bb, 3, np.where(gb, 2, np.where(rb, 1, 0)))).astype(np.int32)
    print(f"  ZONE_PIXELS[{theme_name}]: {[int(np.sum(zone_id == k)) for k in range(5)]}", flush=True)
    curv = np.clip(np.power(np.clip(c_px, 0.0, 1.0), 1.0 / 2.2), 0.0, 1.0)
    ao   = np.clip(np.power(np.clip(ao_px, 0.02, 1.0), 0.78), 0.16, 1.0)

    # Silky fine anodized bead-blast micro-texture (zero coarse noise!)
    rng = np.random.default_rng(abs(hash(theme_name + "_v3")) % (2**31))
    grain = np.repeat(np.repeat(rng.normal(0.0, 1.0, (res // 2, res // 4)).astype(np.float32), 2, axis=0), 4, axis=1)
    braw = rng.normal(0.0, 1.0, (res, res)).astype(np.float32)
    bead = (braw + np.roll(braw, 1, 0) + np.roll(braw, -1, 0) + np.roll(braw, 1, 1) + np.roll(braw, -1, 1)) * 0.20

    bc   = np.zeros((res, res, 3), dtype=np.float32)
    rgh  = np.full((res, res), 0.30, dtype=np.float32)
    met  = np.full((res, res), 0.85, dtype=np.float32)
    emis = np.zeros((res, res, 3), dtype=np.float32)
    hmap = np.zeros((res, res), dtype=np.float32)

    palettes = [
        (cfg["primary_rgb"],  cfg["primary_met"],  cfg["primary_rgh"],  0.006, 0.006),  # 0 Primary
        (cfg["accent_rgb"],   cfg["accent_met"],   cfg["accent_rgh"],   0.006, 0.005),  # 1 Accent (TRUE 2-tone trim!)
        (cfg["hardware_rgb"], cfg["hardware_met"], cfg["hardware_rgh"], 0.006, 0.005),  # 2 Hardware (Bolts/Dial!)
        ((0.024, 0.027, 0.032), 0.28, 0.72, 0.002, 0.005),                              # 3 True ultra-matte anti-glare black!
        (cfg["tritium_rgb"],  0.05, 0.12, 0.001, 0.001),                                # 4 Glowing tritium vials!
    ]

    for zid, (rgb, m_val, r_val, g_amp, b_amp) in enumerate(palettes):
        mask = (zone_id == zid)
        if not np.any(mask):
            continue
        col = np.array(rgb, dtype=np.float32)
        if zid == ZONE_TRITIUM:
            bc[mask] = col
            rgh[mask] = r_val
            met[mask] = m_val
            emis[mask] = col * 1.0
            hmap[mask] = 0.0
        else:
            edge_lift = curv[mask] * (0.045 if zid != ZONE_MATTEBLK else 0.010)
            g_term = grain[mask] * g_amp + bead[mask] * b_amp * 0.5
            ao_tint = 0.72 + 0.28 * ao[mask]
            c_out = (col[None, :] + edge_lift[:, None] + g_term[:, None]) * ao_tint[:, None]
            bc[mask] = np.clip(c_out, 0.016, 0.94)
            r_out = r_val - curv[mask] * 0.05 + (1.0 - ao[mask]) * 0.12 + bead[mask] * b_amp
            rgh[mask] = np.clip(r_out, 0.14, 0.88)
            met[mask] = m_val
            hmap[mask] = grain[mask] * (g_amp * 0.50) + bead[mask] * (b_amp * 0.50)

    gx = (np.roll(hmap, -1, axis=1) - np.roll(hmap, 1, axis=1)) * 1.35
    gy = (np.roll(hmap, -1, axis=0) - np.roll(hmap, 1, axis=0)) * 1.35
    nz = np.ones_like(gx)
    inv_l = 1.0 / np.sqrt(gx*gx + gy*gy + nz*nz)
    nrm_dx = np.stack([
        np.clip((-gx * inv_l) * 0.5 + 0.5, 0.0, 1.0),
        np.clip((-gy * inv_l) * 0.5 + 0.5, 0.0, 1.0),
        np.clip(( nz * inv_l) * 0.5 + 0.5, 0.0, 1.0),
    ], axis=-1)

    orm = np.stack([ao, rgh, met], axis=-1)

    def lin_to_srgb(x):
        return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.clip(x, 0.0031308, 1.0), 1.0 / 2.4) - 0.055)

    def save_png(arr_rgb, path: Path, as_srgb=False):
        a = lin_to_srgb(np.clip(arr_rgb, 0.0, 1.0)) if as_srgb else np.clip(arr_rgb, 0.0, 1.0)
        rgba = np.ones((res, res, 4), dtype=np.float32)
        rgba[:, :, :3] = a
        im = bpy.data.images.new("TmpSave", width=res, height=res, alpha=False, float_buffer=False)
        im.colorspace_settings.name = "Non-Color"
        im.pixels.foreach_set(rgba.ravel())
        im.filepath_raw = str(path)
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)

    p_bc   = TEX_DIR / f"T_LegIron_{theme_name}_BaseColor_2K.png"
    p_orm  = TEX_DIR / f"T_LegIron_{theme_name}_ORM_2K.png"
    p_nrm  = TEX_DIR / f"T_LegIron_{theme_name}_NormalDX_2K.png"
    p_emis = TEX_DIR / f"T_LegIron_{theme_name}_Emissive_2K.png"

    save_png(bc,     p_bc,   as_srgb=True)
    save_png(orm,    p_orm,  as_srgb=False)
    save_png(nrm_dx, p_nrm,  as_srgb=False)
    save_png(emis,   p_emis, as_srgb=True)

    bpy.data.images.remove(img_zone)
    bpy.data.images.remove(img_curv)
    bpy.data.images.remove(img_ao)
    bpy.data.materials.remove(bmat)

    fmat = bpy.data.materials.new(f"MI_LegIron_{theme_name}")
    fmat.use_nodes = True
    nt = fmat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(p_bc), check_existing=True)
    t_bc.image.colorspace_settings.name = "sRGB"
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    for ob in obs:
        ob.data.materials.clear()
        ob.data.materials.append(fmat)

    return {"bc": str(p_bc), "orm": str(p_orm), "nrm": str(p_nrm), "emis": str(p_emis)}


def export_4lods(ob, base_name):
    """Export 4 explicit Non-Nanite LODs [1.0, 0.48, 0.22, 0.09] in exact UE cm via FBX_SCALE_NONE!"""
    ratios = [1.0, 0.48, 0.22, 0.09]
    lods = []
    for li, ratio in enumerate(ratios):
        dup = ob.copy()
        dup.data = ob.data.copy()
        dup.name = f"{base_name}_LOD{li}"
        scene.collection.objects.link(dup)

        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup

        if li > 0:
            dec = dup.modifiers.new("Dec", "DECIMATE")
            dec.decimate_type = "COLLAPSE"
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            dec.delimit = {"UV"}
            bpy.ops.object.modifier_apply(modifier=dec.name)

        tri = dup.modifiers.new("Tri", "TRIANGULATE")
        if hasattr(tri, "keep_custom_normals"):
            tri.keep_custom_normals = True
        bpy.ops.object.modifier_apply(modifier=tri.name)

        dup.data.calc_loop_triangles()
        ntris = len(dup.data.loop_triangles)
        nverts = len(dup.data.vertices)
        out_fbx = FBX_DIR / f"{base_name}_LOD{li}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"MESH"},
            axis_forward="-Y",
            axis_up="Z",
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            global_scale=1.0,
            bake_anim=False,
            use_mesh_modifiers=True,
            mesh_smooth_type="FACE",
            use_tspace=True,
            add_leaf_bones=False,
        )
        lods.append({"lod": li, "tris": ntris, "verts": nverts, "fbx": str(out_fbx)})
        me = dup.data
        bpy.data.objects.remove(dup, do_unlink=True)
        if me.users == 0:
            bpy.data.meshes.remove(me)
    return lods


# ─────────────────────────────────────────────────────────────────────────────
# Main Execution: Build, Unwrap, Bake 2K PBR, Export 4-LOD FBX for ALL 7 Themes!
# ─────────────────────────────────────────────────────────────────────────────
manifest = {"themes": {}}

for idx, (tname, cfg) in enumerate(THEMES.items()):
    ts = time.time()
    print(f"\n[{idx+1}/{len(THEMES)}] Authoring & Baking {tname}...", flush=True)
    ob_r = build_rear_sight(tname, cfg)
    ob_f = build_front_sight(tname, cfg)
    apply_weighted_normals(ob_r)
    apply_weighted_normals(ob_f)
    unwrap_pair_shared_uv(ob_r, ob_f)
    tex_paths = bake_pair_textures(tname, cfg, ob_r, ob_f, res=2048)

    lods_r = export_4lods(ob_r, f"SM_{tname}_RearSight")
    lods_f = export_4lods(ob_f, f"SM_{tname}_FrontSight")

    # Spread finished themes cleanly on X in Master .blend for easy inspection
    ob_r.location = Vector((idx * 0.12, 0.0, 0.0))
    ob_f.location = Vector((idx * 0.12, -0.06, 0.0))

    manifest["themes"][tname] = {
        "rear_dz_mm": cfg["rear_dz_mm"],
        "front_dz_mm": cfg["front_dz_mm"],
        "textures": tex_paths,
        "rear_lods": lods_r,
        "front_lods": lods_f,
    }
    print(f"  DONE {tname} in {time.time()-ts:.1f}s | Rear LOD0={lods_r[0]['tris']} tris | Front LOD0={lods_f[0]['tris']} tris", flush=True)

bpy.ops.wm.save_as_mainfile(filepath=str(MAS_DIR / "LegendaryIronSights_Master.blend"))
(PROD_DIR / "cnc_irons_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print(f"\nALL_7_CNC_IRONS_BUILT_AND_BAKED in {time.time()-t0:.1f}s!", flush=True)
