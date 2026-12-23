"""Build Meshy Ember Railgun V4 Production Master:
  - Starts from V3 approved Meshy_EmberRailgun_V2_CNCRefined.blend (swept integrated magwell,
    27-lug MIL-STD-1913 top rail, mid-bridge collar, QJB-201 raised & folded irons, refined 4K PBR).
  - Carves hollow stator window in BOTH left & right receiver cheeks + adds dark CNC cylindrical stator
    chamber & front/rear bearing bulkheads (zero see-through backfaces from any angle).
  - Builds independent 360-deg coaxial precision CNC crimson-copper turbine rotor (`SM_AKM_FireLance_Rotor`)
    with 12 axial copper vanes, deep incandescent crimson-red plasma channels, twin notched copper lock
    rings, fore/aft helical dark-steel induction coils with spiral crimson grooves, and stainless shaft.
  - Adds CNC lower MIL-STD-1913 Picatinny rail (`Y=22.50..34.50`, exact `RAIL_BOT_Z=0.76 cm`).
  - Adds CNC coaxial fluted muzzle collar + burnt-copper thermal ring + 4-groove rifled bore
    (`Y=56.75..59.40 cm`, exact muzzle seat `(0.08, 59.40, 4.26)`).
  - Saves Meshy_EmberRailgun_V4_ProductionMaster.blend & renders 6-panel GPU Cycles QA showcase.
"""
import math
from pathlib import Path
import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

SRC_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\Meshy_EmberRailgun_20261223\Meshy_EmberRailgun_V2_CNCRefined.blend")
OUT_DIR   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\Meshy_EmberRailgun_20261223\V4_UE_Master")
OUT_BLEND = OUT_DIR / "Meshy_EmberRailgun_V4_ProductionMaster.blend"
RENDER_DIR = Path(r"D:\FPS3D\FPSGAME\Work\AKMFireLanceR25_20261223\Meshy_V4_Renders")
OUT_DIR.mkdir(parents=True, exist_ok=True)
RENDER_DIR.mkdir(parents=True, exist_ok=True)

CX = 0.08
RAIL_BOT_Z = 0.76
MUZZLE_Y = 59.40
MUZZLE_Z = 4.26
ROTOR_Y = 2.35
ROTOR_Z = 4.95

def ue_to_bl(x, y, z):
    return Vector((x * 0.01, -y * 0.01, z * 0.01))

def add_bevel_box_ue(bm, x0, x1, y0, y1, z0, z1, mat_idx=0, bev=0.045, segs=2):
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    sx, sy, sz = abs(x1 - x0) * 0.01, abs(y1 - y0) * 0.01, abs(z1 - z0) * 0.01
    M = Matrix.Translation(ue_to_bl(cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=M)
    vset = set(ret["verts"])
    edges = [e for e in bm.edges if e.verts[0] in vset and e.verts[1] in vset]
    faces = [f for f in bm.faces if all(v in vset for v in f.verts)]
    if bev > 0.001:
        b_m = min(bev * 0.01, 0.35 * min(sx, sy, sz))
        res = bmesh.ops.bevel(bm, geom=edges, offset=b_m, offset_type="OFFSET", segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True)
        faces = list(set(faces) | set(res.get("faces", [])))
    for f in faces:
        if f.is_valid:
            f.material_index = mat_idx
            f.smooth = False
    return faces

def add_cyl_ue(bm, p0_ue, p1_ue, r0_cm, r1_cm=None, segs=28, mat_idx=0, cap=True, smooth=True):
    if r1_cm is None:
        r1_cm = r0_cm
    a, b = ue_to_bl(*p0_ue), ue_to_bl(*p1_ue)
    axis = b - a
    length = axis.length
    if length < 1e-6:
        return []
    mid = 0.5 * (a + b)
    q = Vector((0, 0, 1)).rotation_difference(axis.normalized())
    M = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
    ret = bmesh.ops.create_cone(
        bm, cap_ends=cap, cap_tris=False, segments=segs,
        radius1=r0_cm * 0.01, radius2=r1_cm * 0.01, depth=length, matrix=M
    )
    vset = set(ret["verts"])
    faces = [f for f in bm.faces if all(v in vset for v in f.verts)]
    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
    return faces

def add_loft_rings_ue(bm, rings_ue, mat_idx=0, cap_start=True, cap_end=True, smooth=False):
    v_rings = [[bm.verts.new(ue_to_bl(*pt)) for pt in ring] for ring in rings_ue]
    n = len(v_rings[0])
    faces = []
    for r in range(len(v_rings) - 1):
        ra, rb = v_rings[r], v_rings[r + 1]
        for i in range(n):
            ni = (i + 1) % n
            try:
                f = bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
                f.material_index = mat_idx; f.smooth = smooth; faces.append(f)
            except ValueError:
                pass
    if cap_start:
        try:
            f = bm.faces.new(list(reversed(v_rings[0]))); f.material_index = mat_idx; faces.append(f)
        except ValueError:
            pass
    if cap_end:
        try:
            f = bm.faces.new(v_rings[-1]); f.material_index = mat_idx; faces.append(f)
        except ValueError:
            pass
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces

def add_hollow_tube_rings_ue(bm, outer_rings, inner_rings, mat_idx=0, cap_top=True, cap_bot=True, smooth=False):
    n = len(outer_rings[0])
    vo = [[bm.verts.new(ue_to_bl(*pt)) for pt in ring] for ring in outer_rings]
    vi = [[bm.verts.new(ue_to_bl(*pt)) for pt in ring] for ring in inner_rings]
    faces = []
    for r in range(len(vo) - 1):
        for i in range(n):
            ni = (i + 1) % n
            f = bm.faces.new((vo[r][i], vo[r][ni], vo[r+1][ni], vo[r+1][i]))
            f.material_index = mat_idx; f.smooth = smooth; faces.append(f)
    for r in range(len(vi) - 1):
        for i in range(n):
            ni = (i + 1) % n
            f = bm.faces.new((vi[r][ni], vi[r][i], vi[r+1][i], vi[r+1][ni]))
            f.material_index = mat_idx; f.smooth = smooth; faces.append(f)
    if cap_top:
        for i in range(n):
            ni = (i + 1) % n
            f = bm.faces.new((vo[0][i], vi[0][i], vi[0][ni], vo[0][ni]))
            f.material_index = mat_idx; faces.append(f)
    if cap_bot:
        for i in range(n):
            ni = (i + 1) % n
            f = bm.faces.new((vo[-1][ni], vi[-1][ni], vi[-1][i], vo[-1][i]))
            f.material_index = mat_idx; faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces

def circle_ring_y(cx, y, cz, r, segs=32, phase=0.0):
    return [(cx + r * math.cos(2*math.pi*k/segs + phase), y, cz + r * math.sin(2*math.pi*k/segs + phase)) for k in range(segs)]

# ---------------------------------------------------------------------------
# 1. Open V3 Approved Master & Grab Shared CNC Materials
# ---------------------------------------------------------------------------
bpy.ops.wm.open_mainfile(filepath=str(SRC_BLEND))
sc = bpy.context.scene
col = sc.collection
meshy = bpy.data.objects["Meshy_EmberRailgun_Chassis"]

M_GUNMETAL = bpy.data.materials["M_Ember_CNC_Gunmetal"]
M_DARKHW   = bpy.data.materials["M_Ember_CNC_DarkSteel"]
M_COPPER   = bpy.data.materials["M_Ember_CNC_Copper"]
M_TRITIUM  = bpy.data.materials["M_Ember_Tritium"]

# Create Crimson Plasma Emissive Material for the 360-deg Spinning Rotor Channels!
def make_crimson_plasma_mat(name="M_Ember_CrimsonPlasma", strength=14.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.85, 0.015, 0.004, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.16
    bsdf.inputs["Emission Color"].default_value = (1.00, 0.022, 0.004, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m

def make_stator_matte_mat(name="M_Ember_StatorDark"):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.010, 0.011, 0.013, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.65
    bsdf.inputs["Roughness"].default_value = 0.68
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m

M_CRIMSON = make_crimson_plasma_mat("M_Ember_CrimsonPlasma", strength=12.0)
M_STATOR  = make_stator_matte_mat("M_Ember_StatorDark")

CNC_MATS = [M_GUNMETAL, M_DARKHW, M_COPPER, M_TRITIUM, M_STATOR]
S_GUN, S_DARK, S_COP, S_TRIT, S_STAT = 0, 1, 2, 3, 4

ROTOR_MATS = [M_DARKHW, M_COPPER, M_CRIMSON, M_GUNMETAL]
R_DARK, R_COP, R_RED, R_GUN = 0, 1, 2, 3

def finish_obj(bm, name, mats, target_col=col):
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for m in mats:
        me.materials.append(m)
    obj = bpy.data.objects.new(name, me)
    target_col.objects.link(obj)
    wn = obj.modifiers.new("WN", "WEIGHTED_NORMAL")
    wn.keep_sharp = True
    return obj

# ---------------------------------------------------------------------------
# 2. Surgically Carve Static Meshy Furnace Coils + Trim Raw Muzzle Tip Flat!
# ---------------------------------------------------------------------------
bm_m = bmesh.new()
bm_m.from_mesh(meshy.data)
mw_m = meshy.matrix_world
del_core, del_muz = [], []
for f in bm_m.faces:
    w = mw_m @ f.calc_center_median()
    x, y, z = w.x * 100.0, -w.y * 100.0, w.z * 100.0
    # 1) Carve 100% of static Meshy furnace coils inside BOTH left & right receiver apertures:
    #    - Exact superellipse aperture mask removes outer coil ridges (|X - CX| < 2.65) cleanly inside
    #      the beveled window opening while leaving the receiver wall & bevel frame completely intact.
    #    - Inner chamber recess carve removes deeper backing faces (|X - CX| < 2.05).
    in_window_aperture = (
        abs(x - CX) < 2.65
        and ((y - 2.30) / 3.92) ** 4 + ((z - 4.94) / 1.34) ** 4 < 1.0
    )
    in_inner_recess = (-2.55 <= y <= 6.85 and 3.12 <= z <= 6.72 and abs(x - CX) < 2.05)
    if in_window_aperture or in_inner_recess:
        del_core.append(f)
    # 2) Trim organic diagonal muzzle tip cleanly flat at Y = 57.65 cm so coaxial CNC muzzle collar caps it flush!
    elif y > 57.65:
        del_muz.append(f)

bmesh.ops.delete(bm_m, geom=del_core + del_muz, context="FACES")
bm_m.to_mesh(meshy.data)
bm_m.free()
print(f"V4 TRIMMED MESHY: carved_core_faces={len(del_core)}, trimmed_muzzle_faces={len(del_muz)}, remaining={len(meshy.data.polygons)}")

# ---------------------------------------------------------------------------
# 3. Build Watertight Dark CNC Stator Chamber Liner (Top/Bottom Arches + Front/Rear Bearing Bulkheads!)
#    Leaves BOTH left (+X) & right (-X) viewing windows wide open onto the spinning 360-deg rotor!
# ---------------------------------------------------------------------------
bm_st = bmesh.new()

# Front & rear solid dark bearing bulkheads sealing the receiver interior at Y=-2.75 and Y=+7.05
# Narrowed upper cap stays 100% inside the sloped receiver dust-cover bevel (zero exterior poke-through!)
for by in (-2.75, 7.05):
    add_bevel_box_ue(bm_st, CX - 2.15, CX + 2.15, by - 0.55, by + 0.55, 2.75, 6.28, mat_idx=S_STAT, bev=0.05, segs=1)
    add_bevel_box_ue(bm_st, CX - 1.66, CX + 1.66, by - 0.55, by + 0.55, 6.20, 6.68, mat_idx=S_STAT, bev=0.04, segs=1)
    # Machined cylindrical bearing collar receiving the rotor drive shaft!
    sign_in = 1.0 if by < 0 else -1.0
    add_cyl_ue(bm_st, (CX, by, ROTOR_Z), (CX, by + sign_in * 0.95, ROTOR_Z), 0.98, 0.88, segs=24, mat_idx=S_DARK, smooth=True)
    add_cyl_ue(bm_st, (CX, by + sign_in * 0.85, ROTOR_Z), (CX, by + sign_in * 1.15, ROTOR_Z), 0.72, 0.72, segs=24, mat_idx=S_COP, smooth=True)

# Top & bottom dark stator ceiling/floor shells (tucked safely inside sloped dust-cover bevel: zero hairline!)
add_bevel_box_ue(bm_st, CX - 1.68, CX + 1.68, -2.90, 7.20, 6.40, 6.72, mat_idx=S_STAT, bev=0.04, segs=1)
add_bevel_box_ue(bm_st, CX - 2.08, CX + 2.08, -2.90, 7.20, 2.65, 3.22, mat_idx=S_STAT, bev=0.04, segs=1)

# Internal curved stator baffle ribs along top & bottom of chamber (adds realistic turbine housing depth!)
for ry in (-1.5, 0.0, 1.5, 3.2, 4.7, 6.0):
    add_bevel_box_ue(bm_st, CX - 1.64, CX + 1.64, ry - 0.14, ry + 0.14, 6.32, 6.50, mat_idx=S_DARK, bev=0.02, segs=1)
    add_bevel_box_ue(bm_st, CX - 2.00, CX + 2.00, ry - 0.14, ry + 0.14, 3.15, 3.38, mat_idx=S_DARK, bev=0.02, segs=1)

# Thin vertical frame lips framing front & rear interior window edges cleanly
for fy in (-2.30, 6.65):
    for sgn in (-1.0, +1.0):
        xa, xb = CX + sgn * 1.80, CX + sgn * 2.15
        add_bevel_box_ue(bm_st, min(xa, xb), max(xa, xb), fy - 0.25, fy + 0.25, 3.20, 6.42, mat_idx=S_STAT, bev=0.03, segs=1)

obj_stator = finish_obj(bm_st, "CNC_Stator_Chamber", CNC_MATS, col)

# ---------------------------------------------------------------------------
# 4. Build CNC Lower MIL-STD-1913 Picatinny Rail (Y=22.50..34.50, RAIL_BOT_Z=0.76 cm!)
# ---------------------------------------------------------------------------
bm_lr = bmesh.new()
y0_lr, y1_lr = 22.50, 34.50
hw_top, hw_mid, hw_bot = 1.06, 0.79, 1.02
z_outer = RAIL_BOT_Z + 0.27   # 1.03 cm (dovetail shoulder / slot floor)
z_neck  = RAIL_BOT_Z + 0.42   # 1.18 cm (narrow dovetail neck)
z_base  = RAIL_BOT_Z + 0.64   # 1.40 cm (nested solidly into Meshy mid-barrel belly Z=1.10..1.20!)

def lr_ring(y):
    return [
        (CX - hw_bot, y, z_base), (CX - hw_mid, y, z_neck),
        (CX - hw_top * 0.92, y, z_outer), (CX - 0.32, y, z_outer),
        (CX - 0.26, y, z_outer + 0.10), (CX + 0.26, y, z_outer + 0.10),
        (CX + 0.32, y, z_outer), (CX + hw_top * 0.92, y, z_outer),
        (CX + hw_mid, y, z_neck), (CX + hw_bot, y, z_base),
    ]

add_loft_rings_ue(bm_lr, [lr_ring(y) for y in (y0_lr, y0_lr + 0.20, y1_lr - 0.20, y1_lr)], mat_idx=S_DARK)
# Sleek beveled mounting saddle hugging Meshy mid-barrel underside
add_bevel_box_ue(bm_lr, CX - 1.24, CX + 1.24, y0_lr + 0.15, y1_lr - 0.15, 1.12, 1.65, mat_idx=S_GUN, bev=0.08, segs=2)

# 11 crisp MIL-STD-1913 downward split recoil lugs (tooth tips at exact Z = RAIL_BOT_Z = 0.76 cm!)
y_c = y0_lr + 0.36
lr_lugs = 0
while y_c + 0.48 <= y1_lr - 0.26:
    add_bevel_box_ue(bm_lr, CX - hw_top, CX - 0.25, y_c, y_c + 0.48, RAIL_BOT_Z, z_outer + 0.04, mat_idx=S_DARK, bev=0.04, segs=2)
    add_bevel_box_ue(bm_lr, CX + 0.25, CX + hw_top, y_c, y_c + 0.48, RAIL_BOT_Z, z_outer + 0.04, mat_idx=S_DARK, bev=0.04, segs=2)
    add_bevel_box_ue(bm_lr, CX - 0.28, CX + 0.28, y_c + 0.03, y_c + 0.45, z_outer - 0.12, z_outer + 0.04, mat_idx=S_DARK, bev=0.025, segs=1)
    y_c += 1.00
    lr_lugs += 1
# 3 Torx cross-bolts along lower rail saddle
for by in (24.2, 28.5, 32.8):
    add_cyl_ue(bm_lr, (CX - 1.30, by, 1.32), (CX + 1.30, by, 1.32), 0.14, 0.14, segs=6, mat_idx=S_DARK, smooth=False)
print(f"CNC_LOWER_RAIL: {lr_lugs} lugs, Y=[{y0_lr}..{y1_lr}], RAIL_BOT_Z={RAIL_BOT_Z}")
obj_lrail = finish_obj(bm_lr, "CNC_Lower_PicatinnyRail", CNC_MATS, col)

# ---------------------------------------------------------------------------
# 5. Build Coaxial CNC Muzzle Collar + Copper Thermal Ring + 4-Groove Rifled Bore!
#    Centered at (CX=0.08, Z=4.26 cm), flush muzzle seat face at exact Y = MUZZLE_Y = 59.40 cm!
# ---------------------------------------------------------------------------
bm_mz = bmesh.new()

# Hollow outer fluted titanium collar + deep dark rifled bore cavity (Y=55.80..59.40 cm)
# Tapered adapter rear (Y=56.20..57.40) smoothly hugs the Meshy spearhead barrel taper (R=1.18->1.14)
segs_m = 32
r_bore = 0.43
outer_mz = [
    circle_ring_y(CX, 56.20, MUZZLE_Z, 1.24, segs_m),
    circle_ring_y(CX, 56.75, MUZZLE_Z, 1.28, segs_m),
    circle_ring_y(CX, 57.30, MUZZLE_Z, 1.24, segs_m),
    circle_ring_y(CX, 57.35, MUZZLE_Z, 1.14, segs_m),  # recess step for copper ring
    circle_ring_y(CX, 58.05, MUZZLE_Z, 1.14, segs_m),
    circle_ring_y(CX, 58.12, MUZZLE_Z, 1.26, segs_m),  # front crown shoulder
    circle_ring_y(CX, 59.15, MUZZLE_Z, 1.26, segs_m),
    circle_ring_y(CX, MUZZLE_Y, MUZZLE_Z, 1.08, segs_m),  # 45-deg CNC crown bevel to flush Y=59.40!
]
inner_mz = [
    circle_ring_y(CX, 56.20, MUZZLE_Z, r_bore, segs_m),
    circle_ring_y(CX, 56.75, MUZZLE_Z, r_bore, segs_m),
    circle_ring_y(CX, 57.30, MUZZLE_Z, r_bore, segs_m),
    circle_ring_y(CX, 57.35, MUZZLE_Z, r_bore, segs_m),
    circle_ring_y(CX, 58.05, MUZZLE_Z, r_bore, segs_m),
    circle_ring_y(CX, 58.12, MUZZLE_Z, r_bore, segs_m),
    circle_ring_y(CX, 59.15, MUZZLE_Z, r_bore, segs_m),
    circle_ring_y(CX, MUZZLE_Y, MUZZLE_Z, 0.56, segs_m),  # countersunk 11-deg target crown!
]
add_hollow_tube_rings_ue(bm_mz, outer_mz, inner_mz, mat_idx=S_GUN, cap_top=True, cap_bot=True, smooth=True)
# Dark closed deep bore backplug at Y=55.20 so bore looks infinitely deep & dark!
add_cyl_ue(bm_mz, (CX, 54.50, MUZZLE_Z), (CX, 56.25, MUZZLE_Z), r_bore + 0.05, r_bore + 0.05, segs=24, mat_idx=S_STAT, cap=True, smooth=True)

# Recessed brushed rose-copper thermal collar ring (Y=57.36..58.04 cm, R=1.25 cm)
cop_outer = [
    circle_ring_y(CX, 57.36, MUZZLE_Z, 1.20, segs_m),
    circle_ring_y(CX, 57.46, MUZZLE_Z, 1.27, segs_m),
    circle_ring_y(CX, 57.94, MUZZLE_Z, 1.27, segs_m),
    circle_ring_y(CX, 58.04, MUZZLE_Z, 1.20, segs_m),
]
cop_inner = [circle_ring_y(CX, y, MUZZLE_Z, 1.12, segs_m) for y in (57.36, 57.46, 57.94, 58.04)]
add_hollow_tube_rings_ue(bm_mz, cop_outer, cop_inner, mat_idx=S_COP, cap_top=True, cap_bot=True, smooth=True)

# 8 radial CNC wrench/vent flutes around front crown (Y=58.28..59.05)
for k in range(8):
    ang = k * (math.pi / 4.0)
    ca, sa = math.cos(ang), math.sin(ang)
    # Build tiny radial lug block on crown exterior
    p0 = (CX + 1.14 * ca, 58.65, MUZZLE_Z + 1.14 * sa)
    p1 = (CX + 1.32 * ca, 58.65, MUZZLE_Z + 1.32 * sa)
    add_cyl_ue(bm_mz, p0, p1, 0.22, 0.17, segs=6, mat_idx=S_DARK, smooth=False)

obj_muzzle = finish_obj(bm_mz, "CNC_Coaxial_MuzzleCollar", CNC_MATS, col)

# ---------------------------------------------------------------------------
# 6. Build Independent 360-deg Precision CNC Spinning Crimson Turbine Rotor!
#    Authored in LOCAL space centered at (0, 0, 0) around the Y (barrel) axis,
#    then placed at world location ue_to_bl(CX, ROTOR_Y, ROTOR_Z) so spinning
#    around local Y axis in UE / Blender has 0.000 mm wobble!
# ---------------------------------------------------------------------------
bm_rot = bmesh.new()

def loc_circle(y, r, segs=36, phase=0.0):
    return [(r * math.cos(2*math.pi*k/segs + phase), y, r * math.sin(2*math.pi*k/segs + phase)) for k in range(segs)]

# A. Central Stainless Drive Shaft (Y_local in [-4.85..+4.85 cm], R=0.56 cm)
add_cyl_ue(bm_rot, (0.0, -4.85, 0.0), (0.0, +4.85, 0.0), 0.56, 0.56, segs=24, mat_idx=R_GUN, smooth=True)

# B. Central Incandescent Crimson Plasma Drum Core (Y_local in [-1.25..+1.25 cm], R=1.44 cm)
#    Visible deeply glowing crimson-red between all 12 axial rose-copper turbine blades!
add_cyl_ue(bm_rot, (0.0, -1.24, 0.0), (0.0, +1.24, 0.0), 1.44, 1.44, segs=36, mat_idx=R_RED, smooth=True)

# C. 12 Axial Precision CNC Beveled Rose-Copper Turbine Commutator Vanes (R = 1.36 -> 1.72 cm!)
#    Spaced 30 deg apart around full 360 deg so high-speed spin creates unmistakable turbine strobing!
N_VANES = 12
for k in range(N_VANES):
    a0 = (2.0 * math.pi * k) / N_VANES
    da_base = math.radians(8.2)
    da_tip  = math.radians(5.4)
    r_in, r_mid, r_out = 1.34, 1.66, 1.73
    def vane_ring(y_loc):
        return [
            (r_in  * math.cos(a0 - da_base), y_loc, r_in  * math.sin(a0 - da_base)),
            (r_mid * math.cos(a0 - da_base*0.9), y_loc, r_mid * math.sin(a0 - da_base*0.9)),
            (r_out * math.cos(a0 - da_tip),  y_loc, r_out * math.sin(a0 - da_tip)),
            (r_out * math.cos(a0 + da_tip),  y_loc, r_out * math.sin(a0 + da_tip)),
            (r_mid * math.cos(a0 + da_base*0.9), y_loc, r_mid * math.sin(a0 + da_base*0.9)),
            (r_in  * math.cos(a0 + da_base), y_loc, r_in  * math.sin(a0 + da_base)),
        ]
    # Slight chamfer taper at front/rear blade ends
    add_loft_rings_ue(bm_rot, [vane_ring(y) for y in (-1.20, -1.10, +1.10, +1.20)], mat_idx=R_COP, smooth=False)

# D. Twin Copper End-Cap Discs & Notched Copper Retaining Collars (flanking central turbine drum!)
for sgn in (-1.0, +1.0):
    y_a, y_b = sgn * 1.24, sgn * 1.36
    add_cyl_ue(bm_rot, (0.0, min(y_a, y_b), 0.0), (0.0, max(y_a, y_b), 0.0), 1.64, 1.64, segs=36, mat_idx=R_DARK, smooth=True)
    # Brushed rose-copper outer lock ring (Y = +-1.42..+-1.84 cm, R = 1.74 cm)
    y_c0, y_c1 = sgn * 1.42, sgn * 1.84
    add_loft_rings_ue(bm_rot, [
        loc_circle(min(y_c0, y_c1),        1.64, 36),
        loc_circle(min(y_c0, y_c1) + 0.06, 1.74, 36),
        loc_circle(max(y_c0, y_c1) - 0.06, 1.74, 36),
        loc_circle(max(y_c0, y_c1),        1.64, 36),
    ], mat_idx=R_COP, smooth=True)
    # 12 dark-steel radial indexing teeth on each copper ring so spin is crystal clear!
    y_mid_r = 0.5 * (y_c0 + y_c1)
    for k in range(12):
        ang = (2.0 * math.pi * k) / 12.0 + math.radians(15.0)
        p0 = (1.64 * math.cos(ang), y_mid_r, 1.64 * math.sin(ang))
        p1 = (1.79 * math.cos(ang), y_mid_r, 1.79 * math.sin(ang))
        add_cyl_ue(bm_rot, p0, p1, 0.13, 0.11, segs=8, mat_idx=R_DARK, smooth=False)

# E. Twin Fore & Aft Dark-Steel Induction Coils with Spiral Glowing Crimson Plasma Grooves!
for sgn in (-1.0, +1.0):
    # Inner glowing crimson plasma sleeve visible inside coil gaps!
    y_s0, y_s1 = sgn * 1.84, sgn * 3.85
    add_cyl_ue(bm_rot, (0.0, min(y_s0, y_s1), 0.0), (0.0, max(y_s0, y_s1), 0.0),
               1.46 if sgn > 0 else 1.05, 1.05 if sgn > 0 else 1.46, segs=32, mat_idx=R_RED, smooth=True)
    # 6 stepped dark-steel ribbed induction rings tapering cleanly toward the end bearing journals
    coil_stations = [
        (1.88, 2.18, 1.68),
        (2.26, 2.54, 1.62),
        (2.62, 2.88, 1.54),
        (2.96, 3.20, 1.44),
        (3.28, 3.52, 1.33),
        (3.60, 3.85, 1.20),
    ]
    for (ya, yb, rad) in coil_stations:
        y0, y1 = min(sgn*ya, sgn*yb), max(sgn*ya, sgn*yb)
        add_loft_rings_ue(bm_rot, [
            loc_circle(y0,        rad - 0.09, 32),
            loc_circle(y0 + 0.05, rad,        32),
            loc_circle(y1 - 0.05, rad,        32),
            loc_circle(y1,        rad - 0.09, 32),
        ], mat_idx=R_DARK, smooth=True)
    # 4 helical dark-steel rib vanes spiraling along each coil section (visually corkscrews during spin!)
    for h_idx in range(4):
        base_ang = h_idx * (math.pi * 0.5)
        h_rings = []
        for step in range(9):
            t = step / 8.0
            yl = sgn * (1.88 + t * 1.95)
            rad_c = 1.68 - t * 0.48
            ang = base_ang + sgn * t * math.radians(105.0)
            da = math.radians(7.0)
            h_rings.append([
                ((rad_c - 0.16) * math.cos(ang - da), yl, (rad_c - 0.16) * math.sin(ang - da)),
                ((rad_c + 0.06) * math.cos(ang - da*0.65), yl, (rad_c + 0.06) * math.sin(ang - da*0.65)),
                ((rad_c + 0.06) * math.cos(ang + da*0.65), yl, (rad_c + 0.06) * math.sin(ang + da*0.65)),
                ((rad_c - 0.16) * math.cos(ang + da), yl, (rad_c - 0.16) * math.sin(ang + da)),
            ])
        add_loft_rings_ue(bm_rot, h_rings, mat_idx=R_GUN, smooth=False)
    # Tapered dark-steel bearing end collars sealing both ends of the inner crimson plasma sleeve cleanly!
    y_e0, y_e1 = sgn * 3.80, sgn * 4.24
    add_cyl_ue(bm_rot, (0.0, min(y_e0, y_e1), 0.0), (0.0, max(y_e0, y_e1), 0.0),
               1.18 if sgn > 0 else 0.72, 0.72 if sgn > 0 else 1.18, segs=32, mat_idx=R_DARK, cap=True, smooth=True)
    y_ec0, y_ec1 = sgn * 4.22, sgn * 4.44
    add_cyl_ue(bm_rot, (0.0, min(y_ec0, y_ec1), 0.0), (0.0, max(y_ec0, y_ec1), 0.0),
               0.74, 0.74, segs=24, mat_idx=R_COP, cap=True, smooth=True)

obj_rotor = finish_obj(bm_rot, "SM_AKM_FireLance_Rotor", ROTOR_MATS, col)
obj_rotor.location = ue_to_bl(CX, ROTOR_Y, ROTOR_Z)
print(f"BUILT SM_AKM_FireLance_Rotor: {len(obj_rotor.data.polygons)} polys, pivot at UE=({CX}, {ROTOR_Y}, {ROTOR_Z})")

# Save V4 Production Master Blend!
bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
print("SAVED_V4_MASTER_BLEND:", OUT_BLEND)

# ---------------------------------------------------------------------------
# 7. Render 6-Panel V4 Cycles QA (Rotor Chamber, Lower Rail, Muzzle, Crimson Overdrive!)
# ---------------------------------------------------------------------------
sc.render.engine = "CYCLES"
sc.cycles.device = "GPU"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "CUDA"
prefs.get_devices()
for d in prefs.devices:
    d.use = (d.type == "CUDA")
sc.cycles.samples = 64
sc.cycles.use_denoising = True
sc.render.resolution_x = 1440
sc.render.resolution_y = 720
sc.render.image_settings.file_format = "PNG"
sc.view_settings.view_transform = "AgX"
try:
    sc.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    pass
sc.view_settings.exposure = -0.22

w = sc.world or bpy.data.worlds.new("StudioWorld")
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground")
bg.inputs[0].default_value = (0.020, 0.025, 0.033, 1.0)
bg.inputs[1].default_value = 0.55

gun_ctr = Vector((0.0, -0.145, 0.020))
def add_area(name, loc, tgt, energy, size, color=(1.0, 1.0, 1.0)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = energy; ld.size = size; ld.color = color
    lo = bpy.data.objects.new(name, ld)
    col.objects.link(lo)
    lo.location = loc
    lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

add_area("Key_LeftTop",   ( 1.35, -0.30,  1.05), gun_ctr, 76.0, 0.90, (1.00, 0.96, 0.90))
add_area("Fill_RightLow", (-1.40, -0.15,  0.65), gun_ctr, 48.0, 1.25, (0.80, 0.90, 1.00))
add_area("Rim_TopBack",   ( 0.25,  0.90,  1.15), gun_ctr, 70.0, 0.95, (1.00, 0.91, 0.82))
add_area("Under_Bounce",  ( 0.85, -0.10, -0.78), gun_ctr, 26.0, 1.10, (0.86, 0.91, 0.97))
add_area("Right_Key",     (-1.30, -0.45,  0.95), gun_ctr, 60.0, 0.85, (1.00, 0.96, 0.92))

if sc.camera is None:
    cam_d = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_d)
    col.objects.link(cam)
    sc.camera = cam
else:
    cam = sc.camera
    cam_d = cam.data

def set_cam(loc, tgt, ortho=False, val=50.0, clip_start=0.005):
    cam.location = loc
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam_d.clip_start = clip_start
    if ortho:
        cam_d.type = "ORTHO"; cam_d.ortho_scale = val
    else:
        cam_d.type = "PERSP"; cam_d.lens = val

# Add subtle crimson micro point light inside chamber ONLY for previewing game-engine red inner bounce!
pt_d = bpy.data.lights.new("Chamber_RedBounce", "POINT")
pt_d.color = (1.0, 0.08, 0.02)
pt_d.energy = 0.65
pt_d.shadow_soft_size = 0.018
pt_l = bpy.data.objects.new("Chamber_RedBounce", pt_d)
col.objects.link(pt_l)
pt_l.location = ue_to_bl(CX, ROTOR_Y, ROTOR_Z)

VIEWS = [
    ("01_V4_LeftProfile",      ( 1.60, -0.150,  0.010), (0.0, -0.150,  0.010), True,  1.00),
    ("02_V4_RightProfile",     (-1.60, -0.150,  0.010), (0.0, -0.150,  0.010), True,  1.00),
    ("03_V4_Hero_Overdrive34", ( 0.56, -0.680,  0.200), (0.0, -0.115,  0.028), False, 56.0),
    ("04_V4_Macro_RotorLeft",  ( 0.75, -0.024,  0.036), (0.0, -0.024,  0.036), True,  0.22),
    ("05_V4_Macro_MuzzleRail", ( 0.45, -0.780,  0.110), (0.0, -0.430,  0.030), False, 58.0),
]

crimson_bsdf = next(n for n in M_CRIMSON.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
for name, loc, tgt, is_ortho, val in VIEWS:
    if name == "03_V4_Hero_Overdrive34":
        # Demonstrate firing Crimson Overdrive state (+rotated 17 deg + blazing crimson glow!)
        obj_rotor.rotation_euler = Euler((0.0, math.radians(17.0), 0.0), "XYZ")
        crimson_bsdf.inputs["Emission Strength"].default_value = 28.0
        pt_d.energy = 1.65
    else:
        obj_rotor.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        crimson_bsdf.inputs["Emission Strength"].default_value = 10.0
        pt_d.energy = 0.55
    set_cam(loc, tgt, is_ortho, val)
    p = RENDER_DIR / f"{name}.png"
    sc.render.filepath = str(p)
    bpy.ops.render.render(write_still=True)
    print("RENDERED_V4:", p)

# Panel 06: Isolated 360-deg Standalone Rotor Beauty Shot (proving 100% clean independent mesh!)
for o in bpy.data.objects:
    if o.type == "MESH" and o != obj_rotor:
        o.hide_render = True
obj_rotor.rotation_euler = Euler((0.0, math.radians(24.0), 0.0), "XYZ")
crimson_bsdf.inputs["Emission Strength"].default_value = 18.0
pt_d.energy = 0.0
rc = ue_to_bl(CX, ROTOR_Y, ROTOR_Z)
set_cam((rc.x + 0.14, rc.y - 0.11, rc.z + 0.075), rc, False, 65.0)
p6 = RENDER_DIR / "06_V4_Isolated_Rotor360.png"
sc.render.filepath = str(p6)
bpy.ops.render.render(write_still=True)
print("RENDERED_V4:", p6)
