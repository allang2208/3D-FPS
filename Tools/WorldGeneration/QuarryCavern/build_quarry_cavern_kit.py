"""Blender 5.1 AAA Realistic Cavern Architecture & Craft Prop Kit Builder (QuarryCavern-R2).

Upgraded to match FPSGAME's realistic Village standards (VillageGunshop R4, VillageWarehouse R2,
VillageBlacksmith, VillageStable PropsR43/R44, WhiteCliffs):
  - Binds directly to Resident scanned village materials (Oak, OiledOak, DarkWood, Sawn, Endgrain,
    ScaleIron, Iron, Steel, Brass, Masonry, CutStone, CliffRock, FiredBrick, HearthStone, Rope, Linen)
    paired with crisp 1.35-1.60 m Quixel subterranean karst limestone surfaces (CavWall, CavRock,
    CavFloor, CavBedrock, CavOre).
  - Replaces boxy flat rooms/tunnels with true vaulted karst limestone arches, dressed-stone lower
    dado walls, 9/13-voussoir stone portal arches, mortised timber shoring with stone plinths,
    bolted iron straps, round overhead timber lagging poles & forged lantern hooks.
  - Rebuilds all hero structures & props to high-craft detail:
      * SM_CAV_Entrance_Adit: Arched 13-voussoir dressed-stone cliff portal tucked into craggy
        CliffRock shoulders + spiked forged portcullis + overhead winch drum + timber lagging.
      * SM_CAV_SlopeRamp_540: Vaulted descending tunnel + planked cleat deck + real mortised
        vertical balustrade posts seated on sloped oak curb stringers (ZERO floating rails!).
      * SM_CAV_MineCart: Multi-plank flared oak hopper + 24 forged bolts + flanged 6-spoke steel
        rail wheels in pillow-blocks + push bar + coupling ring + jagged ore load.
      * SM_CAV_BrazierStand: Sweeping S-scroll forged-iron tripod legs + 12-rib open fire basket
        cage + ash pan + side rings + charred wood + glowing coal bed.
      * SM_CAV_ShaftJunction: X-braced headframe on stepped ashlar pedestals + twin 8-spoke
        overhead sheave bull-wheels + grounded geared timber-and-iron hand-winch drum assembly.
      * SM_CAV_MG_HaulageDrift: Vaulted haulage drift + multi-plank South loading deck + enclosed
        stringer staircase with posted handrail + braced A-frame ore hopper chute with iron gate.
      * SM_CAV_MG_OreHoistShaft + SM_CAV_HoistGuardrail: Vaulted 2-tier shaft + riveted 24-bar
        iron hoist cage + 8-spoke sheave + 2F catwalk winch + toe-board guardrail (Traversal.GuardrailDrop).
      * SM_CAV_MG_CollapsedSmeltBay: Twin tapered FiredBrick/Masonry smelting furnaces bound with
        3 riveted ScaleIron tension hoops + recessed 9-voussoir arched fireboxes with iron grates +
        tapered conical riveted iron fume hoods & banded cylindrical flues (ZERO square boxes!).

All 15 meshes preserve the exact 360x320 cm outer rock-arch / 300x280 cm inner timber socket
contract for 0.0 mm watertight seams and full compatibility with cavern-catalog.json.
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

PROPS_LIB = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/PropsR43")
sys.path.insert(0, str(PROPS_LIB))
import props_geom as pg

# Crisp real-world metric UV tiling (metres per 1.0 UV tile) matched to UE resident & Quixel materials
pg.UV_SCALES_M.update({
    "CavWall": 1.45,
    "CavRock": 1.65,
    "CavFloor": 1.35,
    "CavBedrock": 1.60,
    "CavOre": 1.05,
    "Masonry": 1.40,
    "CutStone": 1.15,
    "CliffRock": 2.10,
    "FiredBrick": 1.00,
    "HearthStone": 1.15,
    "Abyss": 2.00,
    "Ember": 0.65,
    "DarkWood": 1.05,
    "Oak": 1.00,
    "OiledOak": 0.95,
    "Sawn": 0.95,
    "Endgrain": 0.24,
    "ScaleIron": 0.55,
    "Iron": 0.55,
    "Steel": 0.45,
    "Brass": 0.35,
    "Rope": 0.24,
    "Linen": 0.40,
})
pg.PREVIEW_COLORS.update({
    "CavWall": (0.36, 0.35, 0.32),
    "CavRock": (0.29, 0.28, 0.26),
    "CavFloor": (0.24, 0.23, 0.21),
    "CavBedrock": (0.18, 0.19, 0.20),
    "CavOre": (0.13, 0.13, 0.15),
    "Masonry": (0.44, 0.42, 0.38),
    "CutStone": (0.50, 0.48, 0.43),
    "CliffRock": (0.48, 0.46, 0.41),
    "FiredBrick": (0.26, 0.17, 0.14),
    "HearthStone": (0.24, 0.23, 0.22),
    "Abyss": (0.005, 0.006, 0.009),
    "Ember": (0.72, 0.22, 0.05),
    "DarkWood": (0.16, 0.12, 0.09),
    "Oak": (0.26, 0.20, 0.14),
    "OiledOak": (0.22, 0.16, 0.11),
    "Sawn": (0.34, 0.28, 0.20),
    "Endgrain": (0.30, 0.23, 0.15),
    "ScaleIron": (0.10, 0.10, 0.11),
    "Iron": (0.16, 0.16, 0.17),
    "Steel": (0.36, 0.38, 0.40),
    "Brass": (0.46, 0.38, 0.22),
    "Rope": (0.42, 0.35, 0.24),
    "Linen": (0.54, 0.50, 0.42),
})

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R2/ArchFBX")
SOCK_W = 360.0   # Outer rock arch width (cm)
SOCK_H = 320.0   # Outer rock arch height (cm)
FRAME_W = 300.0  # Inner oak timber gate clear width (cm)
FRAME_H = 280.0  # Inner oak timber gate clear height (cm)
RAIL_GAUGE = 96.0


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


# =============================================================================
# SHARED ORGANIC ROCK, ARCHED MASONRY & VILLAGE CRAFT HELPERS
# =============================================================================
def rock_noise(x_cm: float, y_cm: float, z_cm: float, seed: float) -> float:
    """Natural stratified limestone bedding + vertical cleavage + micro-crag relief."""
    xm, ym, zm = x_cm * 0.01, y_cm * 0.01, z_cm * 0.01
    strata = math.sin(zm * 4.8 + math.sin(xm * 1.15 + ym * 0.95 + seed) * 0.90) * 0.46
    block = math.sin(xm * 2.1 - ym * 1.85 + seed * 1.3) * math.cos(zm * 2.4 + ym * 1.5 - seed) * 0.32
    crag = math.sin(xm * 5.6 + ym * 4.9 - zm * 4.3 + seed * 2.1) * 0.16
    fine = math.cos(xm * 9.8 - ym * 8.7 + zm * 7.6 + seed * 3.3) * 0.06
    return strata + block + crag + fine


def _apply_face_aligned_uv(obj, scale_override_m=None):
    """Box-projected UV in object's final metric space (avoids stretched diagonal seams on rotated parts!)."""
    data = obj.data
    uv_layer = data.uv_layers.get("UV0") or data.uv_layers.new(name="UV0")
    uv_layer.active_render = True
    data.uv_layers.active = uv_layer
    mats = list(data.materials)
    for poly in data.polygons:
        mname = mats[poly.material_index].name if poly.material_index < len(mats) else "CavWall"
        sc = scale_override_m or pg.UV_SCALES_M.get(mname, 1.45)
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in poly.loop_indices:
            v = data.vertices[data.loops[li].vertex_index].co
            if ax == 0:
                uv_layer.data[li].uv = (v.y / sc, v.z / sc)
            elif ax == 1:
                uv_layer.data[li].uv = (v.x / sc, v.z / sc)
            else:
                uv_layer.data[li].uv = (v.x / sc, v.y / sc)


def add_rock_box(
    b: pg.AssetBuilder, name: str, center, size, mat="CavWall",
    rot_deg=(0.0, 0.0, 0.0), amp_cm: float = 16.0, cuts: int = 4,
    clamp_axes=(), seed_off: float = 0.0,
):
    """High-subdivision organically stratified rock volume with flat-clamped seam edges."""
    sx, sy, sz = float(size[0]), float(size[1]), float(size[2])
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((sx, sy, sz)), verts=bm.verts)
    if cuts > 0:
        bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=cuts, use_grid_fill=True)
    bm.normal_update()

    seed = 13.7 + seed_off + sum(ord(c) * (i + 3) for i, c in enumerate(name)) * 0.091
    c_vec = Vector(center)
    rot_m = Euler((math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), "XYZ").to_matrix()

    for v in bm.verts:
        w = 1.0
        for ax in clamp_axes:
            half = (sx, sy, sz)[ax] * 0.5
            if half > 1.0:
                edge_dist = max(0.0, half - abs(v.co[ax]))
                w = min(w, min(1.0, edge_dist / 52.0))
        p_cm = c_vec + (rot_m @ v.co)
        nval = rock_noise(p_cm.x, p_cm.y, p_cm.z, seed)
        v.co += v.normal * (amp_cm * nval * w)

    for v in bm.verts:
        p_cm = c_vec + (rot_m @ v.co)
        v.co = pg.cm(b.to_asset_cm((p_cm.x, p_cm.y, p_cm.z)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(b.mats[mat])
    b._bake_smooth(obj, 46.0)
    _apply_face_aligned_uv(obj)
    b.parts.append(obj)
    return obj


def add_boulder(
    b: pg.AssetBuilder, name: str, center, radii, mat="CavRock",
    rot_deg=(0.0, 0.0, 0.0), seed_off: float = 0.0, subdiv: int = 3,
):
    """Craggy fractured limestone/ore boulder with angular sedimentary cleavage planes (subdiv=3)."""
    rx, ry, rz = float(radii[0]), float(radii[1]), float(radii[2])
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    seed = 21.3 + seed_off + sum(ord(c) * (i + 1) for i, c in enumerate(name)) * 0.13
    for v in bm.verts:
        p = v.co
        # Angular planar cleavage + stratified limestone ledges (avoids soft potato blobs!)
        n1 = math.sin(p.x * 3.4 + p.y * 2.7 + seed) * math.cos(p.z * 4.3 - p.x * 2.1 + seed * 0.7)
        n2 = math.sin(p.x * 6.8 - p.z * 5.9 + p.y * 5.1 + seed * 1.4)
        ridge = 1.0 - abs(math.sin(p.z * 3.8 + p.x * 1.6 + seed * 0.5)) * 0.24
        sc = (0.82 + 0.22 * n1 + 0.09 * n2) * ridge
        # Flatten underside slightly when resting on ground
        z_squash = 0.88 if p.z < -0.55 else 1.0
        v.co = Vector((p.x * rx * sc, p.y * ry * sc, p.z * rz * sc * z_squash))
    c_vec = Vector(center)
    rot_m = Euler((math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), "XYZ").to_matrix()
    for v in bm.verts:
        p_cm = c_vec + (rot_m @ v.co)
        v.co = pg.cm(b.to_asset_cm((p_cm.x, p_cm.y, p_cm.z)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(b.mats[mat])
    b._bake_smooth(obj, 34.0)
    _apply_face_aligned_uv(obj)
    b.parts.append(obj)
    return obj


def add_stone_arch_collar(
    b: pg.AssetBuilder, tag: str, center_xy, yaw_deg: float = 0.0,
    clear_w: float = SOCK_W, clear_h: float = SOCK_H, depth_cm: float = 72.0,
    n_voussoirs: int = 11, jamb_mat: str = "Masonry", arch_mat: str = "CutStone",
    base_z: float = 0.0,
):
    """True dressed-stone mine portal arch: stepped quoined stone jamb piers + beveled voussoir arch + raised keystone."""
    b.push_xform((center_xy[0], center_xy[1], base_z), (0.0, 0.0, yaw_deg))
    half_w = clear_w * 0.5
    spring_z = clear_h - 84.0  # Arch springs cleanly at 236 cm, crown rises to clear_h + 18 cm!
    # Quoined stone side piers (5 alternating ashlar courses from Z=0..spring_z)
    n_courses = 5
    ch = spring_z / n_courses
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        # Buried base plinth
        b.block(f"{tag}_Plinth_{side}", (0.0, sgn * (half_w + 30.0), 16.0), (depth_cm + 16.0, 68.0, 34.0), mat=arch_mat, bevel_cm=1.4, segments=2)
        for ci in range(n_courses):
            bw = 54.0 if (ci % 2 == 0) else 66.0
            bd = depth_cm + (8.0 if (ci % 2 == 0) else 2.0)
            b.block(
                f"{tag}_Quoin_{side}_{ci}",
                (0.0, sgn * (half_w + bw * 0.5 - 2.0), (ci + 0.5) * ch),
                (bd, bw, ch - 1.6),
                mat=jamb_mat if (ci % 2 == 0) else arch_mat,
                bevel_cm=1.4, segments=2,
            )
        # Molded springer impost cap
        b.block(f"{tag}_Impost_{side}", (0.0, sgn * (half_w + 32.0), spring_z + 10.0), (depth_cm + 18.0, 74.0, 22.0), mat=arch_mat, bevel_cm=1.3, segments=2)

    # Elliptical stone voussoir arch ring spanning cleanly over clear_w (never blocking clear_h inside!)
    rx = half_w + 26.0
    rz = (clear_h - spring_z) + 28.0
    mid = n_voussoirs // 2
    for vi in range(n_voussoirs):
        frac = (vi + 0.5) / n_voussoirs
        ang = math.pi * (1.0 - frac)  # pi (-Y) -> 0 (+Y)
        vy = rx * math.cos(ang)
        vz = spring_z + rz * math.sin(ang)
        # Tangent angle in YZ plane
        ty = -rx * math.sin(ang)
        tz = rz * math.cos(ang)
        roll_deg = math.degrees(math.atan2(tz, ty))
        is_key = (vi == mid)
        vw = 48.0 if is_key else 42.0
        vh = 64.0 if is_key else 50.0
        vd = (depth_cm + 22.0) if is_key else (depth_cm + 10.0)
        b.block(
            f"{tag}_Voussoir_{vi}",
            (0.0, vy, vz + (6.0 if is_key else 0.0)),
            (vd, vw, vh),
            mat=arch_mat if (is_key or vi % 2 == 0) else jamb_mat,
            rot_deg=(roll_deg, 0.0, 0.0),
            bevel_cm=1.5, segments=2,
        )
    b.pop_xform()


def add_lantern_hook(b: pg.AssetBuilder, tag: str, mount_pos_cm, dir_xy=(1.0, 0.0), arm_len: float = 34.0):
    """Forged-iron wall/post gooseneck bracket whose tip ring anchors an overhanging Normandy lantern cleanly."""
    mx, my, mz = float(mount_pos_cm[0]), float(mount_pos_cm[1]), float(mount_pos_cm[2])
    yaw = math.degrees(math.atan2(dir_xy[1], dir_xy[0]))
    b.push_xform((mx, my, mz), (0.0, 0.0, yaw))
    # Backplate + 2 bolts
    b.block(f"{tag}_Plate", (2.0, 0.0, 0.0), (3.2, 10.0, 28.0), mat="ScaleIron", bevel_cm=0.25, segments=1)
    b.bolt((3.6, 0.0, +9.0), axis="X", radius_cm=1.1, height_cm=0.9, mat="Iron")
    b.bolt((3.6, 0.0, -9.0), axis="X", radius_cm=1.1, height_cm=0.9, mat="Iron")
    # Horizontal bar + curved scroll brace + tip hook ring
    b.block(f"{tag}_Arm", (arm_len * 0.5, 0.0, +8.0), (arm_len, 3.6, 4.0), mat="ScaleIron", bevel_cm=0.2, segments=1)
    brace_pts = pg.sample_beziers((3.0, 0.0, -10.0), [((arm_len * 0.35, 0.0, -8.0), (arm_len * 0.65, 0.0, +4.0), (arm_len * 0.85, 0.0, +7.0))], steps_per_seg=8)
    b.tube(f"{tag}_Scroll", brace_pts, radius_cm=1.4, mat="ScaleIron", sides=8)
    b.ring_torus(f"{tag}_HookRing", (arm_len - 2.0, 0.0, +2.0), 3.6, 0.85, mat="Iron", axis="Y", major_segs=14, minor_segs=6)
    b.pop_xform()


def add_timber_bent(
    b: pg.AssetBuilder, tag: str, x: float, clear_w: float = FRAME_W, clear_h: float = FRAME_H,
    post_sz: float = 28.0, yaw_deg: float = 0.0, center_xy=None, base_z: float = 0.0,
    with_plinth: bool = True, with_center_hook: bool = False,
):
    """AAA village-craft heavy oak mine-shoring bent: stone plinths, chamfered oak posts with Endgrain,
    bolted ScaleIron straps & knee-brace gussets, plus optional forged ceiling lantern hook."""
    cx, cy = (x, 0.0) if center_xy is None else center_xy
    b.push_xform((cx, cy, base_z), (0.0, 0.0, yaw_deg))
    half_y = clear_w * 0.5 + post_sz * 0.5
    plinth_h = 26.0 if with_plinth else 0.0

    for side, sgn in (("L", -1.0), ("R", 1.0)):
        if with_plinth:
            b.block(f"{tag}_Plinth_{side}", (0.0, sgn * half_y, plinth_h * 0.5), (post_sz + 14.0, post_sz + 14.0, plinth_h), mat="CutStone", bevel_cm=1.4, segments=2)
        post_h = clear_h - plinth_h
        b.plank(f"{tag}_Post_{side}", (0.0, sgn * half_y, plinth_h + post_h * 0.5), (post_sz, post_sz, post_h), mat="DarkWood", wear=0.14, endgrain=True)
        # Bolted iron base shoe & upper tie-band
        b.block(f"{tag}_Shoe_{side}", (0.0, sgn * half_y, plinth_h + 10.0), (post_sz + 3.4, post_sz + 3.4, 14.0), mat="ScaleIron", bevel_cm=0.3, segments=1)
        b.block(f"{tag}_Strap_{side}", (0.0, sgn * half_y, clear_h - 14.0), (post_sz + 3.4, post_sz + 3.4, 9.5), mat="ScaleIron", bevel_cm=0.25, segments=1)
        for bx_sgn in (-1.0, 1.0):
            b.bolt((bx_sgn * (post_sz * 0.5 + 1.8), sgn * half_y, clear_h - 14.0), axis="X", radius_cm=1.3, height_cm=1.0, mat="Iron")
            b.bolt((bx_sgn * (post_sz * 0.5 + 1.8), sgn * half_y, plinth_h + 10.0), axis="X", radius_cm=1.3, height_cm=1.0, mat="Iron")
        # Mortised diagonal oak knee brace using b.beam() with real Endgrain & oak pegs!
        brace_span = min(72.0, clear_w * 0.20)
        b.beam(
            f"{tag}_Brace_{side}",
            (0.0, sgn * (half_y - post_sz * 0.35), clear_h - brace_span),
            (0.0, sgn * (half_y - brace_span), clear_h + 2.0),
            post_sz * 0.62, 16.0, mat="Oak", wear=0.08, endgrain=True,
        )

    # Heavy mortised crown cap beam + bolted iron saddle splice plates
    cap_len = clear_w + post_sz * 2.0 + 38.0
    b.plank(f"{tag}_Cap", (0.0, 0.0, clear_h + post_sz * 0.5), (post_sz + 4.0, cap_len, post_sz), mat="DarkWood", wear=0.16, endgrain=True)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        b.block(f"{tag}_CapPlate_{side}", (0.0, sgn * (half_y - 4.0), clear_h + post_sz * 0.5), (post_sz + 6.8, 22.0, post_sz + 3.0), mat="ScaleIron", bevel_cm=0.3, segments=1)
        for bx_sgn in (-1.0, 1.0):
            b.bolt((bx_sgn * (post_sz * 0.5 + 3.5), sgn * (half_y - 4.0), clear_h + post_sz * 0.5), axis="X", radius_cm=1.4, height_cm=1.1, mat="Iron")

    if with_center_hook:
        # Forged iron drop-rod + hook ring hanging under center of cap beam (tip at clear_h - 10 cm)
        b.block(f"{tag}_HookPlate", (0.0, 0.0, clear_h - 1.2), (10.0, 14.0, 2.4), mat="ScaleIron", bevel_cm=0.2, segments=1)
        b.lathe(f"{tag}_HookRod", (0.0, 0.0, clear_h - 9.0), [(0.0, 1.4), (9.0, 1.4)], mat="ScaleIron", axis="Z", sides=8)
        b.ring_torus(f"{tag}_HookRing", (0.0, 0.0, clear_h - 11.5), 3.6, 0.85, mat="Iron", axis="Y", major_segs=14, minor_segs=6)
    b.pop_xform()


def add_round_lagging_poles(b: pg.AssetBuilder, tag: str, x0: float, x1: float, y_list, z_cm: float, radius_cm: float = 8.5):
    """Peeled round timber mine ceiling lagging poles spanning between timber bents."""
    cx = (x0 + x1) * 0.5
    length = abs(x1 - x0)
    for i, ly in enumerate(y_list):
        r = radius_cm * (0.92 + 0.16 * ((i * 37) % 10) / 10.0)
        b.lathe(
            f"{tag}_Pole_{i}", (cx, ly, z_cm),
            [(-length * 0.5, r * 0.96), (-length * 0.25, r * 1.02), (0.0, r * 0.98), (length * 0.25, r * 1.03), (length * 0.5, r * 0.94)],
            mat="Oak" if (i % 2 == 0) else "DarkWood", axis="X", sides=10, cap_mat="Endgrain",
        )


def add_mine_rail_segment(b: pg.AssetBuilder, tag: str, p0, p1, base_z: float = 0.0, tie_step: float = 54.0):
    """Detailed narrow-gauge mine rails: I-profile forged steel rails + beveled oak sleepers + bolted iron rail tie-plates."""
    x0, y0 = float(p0[0]), float(p0[1])
    x1, y1 = float(p1[0]), float(p1[1])
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    if length < 10.0:
        return
    yaw = math.degrees(math.atan2(dy, dx))
    mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    b.push_xform((mx, my, base_z), (0.0, 0.0, yaw))
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        ry = sgn * (RAIL_GAUGE * 0.5)
        # Wide rail foot + narrow rail head (crisp steel sheen on top edge!)
        b.block(f"{tag}_RailFoot_{side}", (0.0, ry, 2.0), (length, 7.2, 1.6), mat="ScaleIron", bevel_cm=0.2, segments=1)
        b.block(f"{tag}_RailHead_{side}", (0.0, ry, 4.2), (length, 4.4, 3.0), mat="Steel", bevel_cm=0.35, segments=1)
    n_ties = max(2, int(round(length / tie_step)))
    for i in range(n_ties):
        tx = -length * 0.5 + (i + 0.5) * (length / n_ties)
        b.plank(f"{tag}_Tie_{i}", (tx, 0.0, 1.3), (14.5, RAIL_GAUGE + 46.0, 2.8), mat="DarkWood", wear=0.10, endgrain=True)
        for sgn in (-1.0, 1.0):
            b.block(f"{tag}_Plate_{i}_{int(sgn+2)}", (tx, sgn * (RAIL_GAUGE * 0.5), 2.8), (11.0, 11.5, 0.9), mat="ScaleIron", bevel_cm=0.15, segments=1)
    b.pop_xform()


def add_rail_turntable(b: pg.AssetBuilder, tag: str, center_xy, base_z: float = 0.0, radius: float = 185.0):
    """Heavy riveted forged-iron circular rail turntable with stone curb surround & steel cross-tracks."""
    cx, cy = float(center_xy[0]), float(center_xy[1])
    b.push_xform((cx, cy, base_z), (0.0, 0.0, 0.0))
    # Outer cut-stone recessed curb ring + riveted iron pit ring + timber/iron deck
    b.lathe(f"{tag}_StoneCurb", (0.0, 0.0, 0.0), [(0.0, radius + 24.0), (2.6, radius + 24.0), (2.6, radius + 4.0), (0.0, radius + 4.0)], mat="CutStone", axis="Z", sides=28)
    b.lathe(f"{tag}_IronRim", (0.0, 0.0, 0.0), [(0.0, radius + 5.0), (3.4, radius + 5.0), (3.4, radius - 5.0), (0.0, radius - 5.0)], mat="ScaleIron", axis="Z", sides=28)
    b.lathe(f"{tag}_DeckPlate", (0.0, 0.0, 0.0), [(0.0, radius - 5.0), (2.2, radius - 5.0)], mat="ScaleIron", axis="Z", sides=28)
    b.lathe(f"{tag}_CenterPivot", (0.0, 0.0, 2.0), [(0.0, 26.0), (1.8, 22.0)], mat="Iron", axis="Z", sides=16)
    for k in range(12):
        ang = k * math.tau / 12.0
        b.bolt(((radius - 12.0) * math.cos(ang), (radius - 12.0) * math.sin(ang), 2.6), axis="Z", radius_cm=1.6, height_cm=0.9, mat="Iron")
    for rot_z in (0.0, 90.0):
        b.push_xform((0.0, 0.0, 0.0), (0.0, 0.0, rot_z))
        for sgn in (-1.0, 1.0):
            b.block(f"{tag}_TR_{int(rot_z)}_{int(sgn+2)}", (0.0, sgn * (RAIL_GAUGE * 0.5), 3.6), (radius * 1.92, 4.8, 3.0), mat="Steel", bevel_cm=0.3, segments=1)
        b.pop_xform()
    b.pop_xform()


def add_spoked_wheel(b: pg.AssetBuilder, tag: str, center_cm, radius_cm: float = 72.0, width_cm: float = 16.0, axis: str = "Y", n_spokes: int = 8):
    """Authentic spoked wrought-iron mine sheave/bull-wheel with grooved rope rim, steel hub & axle journals."""
    b.push_xform(center_cm, (0.0, 0.0, 0.0))
    hw = width_cm * 0.5
    # Grooved rope rim (outer lips wider than central rope groove!)
    b.lathe(
        f"{tag}_Rim", (0.0, 0.0, 0.0),
        [
            (-hw, radius_cm), (-hw * 0.72, radius_cm), (-hw * 0.35, radius_cm - 6.5),
            (+hw * 0.35, radius_cm - 6.5), (+hw * 0.72, radius_cm), (+hw, radius_cm),
            (+hw, radius_cm - 13.0), (-hw, radius_cm - 13.0),
        ],
        mat="ScaleIron", axis=axis, sides=28,
    )
    # Central iron hub + axle shaft
    b.lathe(f"{tag}_Hub", (0.0, 0.0, 0.0), [(-hw * 1.25, radius_cm * 0.22), (+hw * 1.25, radius_cm * 0.22)], mat="Iron", axis=axis, sides=16)
    b.lathe(f"{tag}_Axle", (0.0, 0.0, 0.0), [(-hw * 2.2, radius_cm * 0.11), (+hw * 2.2, radius_cm * 0.11)], mat="Steel", axis=axis, sides=12)
    # Forged radial spokes
    for si in range(n_spokes):
        ang = si * math.tau / n_spokes
        r0 = radius_cm * 0.18
        r1 = radius_cm - 11.0
        if axis == "Y":
            p0 = (r0 * math.cos(ang), 0.0, r0 * math.sin(ang))
            p1 = (r1 * math.cos(ang), 0.0, r1 * math.sin(ang))
        elif axis == "X":
            p0 = (0.0, r0 * math.cos(ang), r0 * math.sin(ang))
            p1 = (0.0, r1 * math.cos(ang), r1 * math.sin(ang))
        else:
            p0 = (r0 * math.cos(ang), r0 * math.sin(ang), 0.0)
            p1 = (r1 * math.cos(ang), r1 * math.sin(ang), 0.0)
        b.beam(f"{tag}_Spoke_{si}", p0, p1, 4.8, 4.8, mat="ScaleIron", wear=0.02, endgrain=False)
    b.pop_xform()


def add_hand_winch_assembly(b: pg.AssetBuilder, tag: str, center_cm, yaw_deg: float = 0.0, drum_w: float = 110.0):
    """Grounded medieval timber-and-iron mine hand-winch drum assembly with wound hemp rope coils & spoked crank wheel."""
    b.push_xform(center_cm, (0.0, 0.0, yaw_deg))
    hw = drum_w * 0.5 + 16.0
    # Cut-stone base sills + A-frame oak timber cheeks
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        b.block(f"{tag}_StoneSill_{side}", (0.0, sgn * hw, 12.0), (148.0, 32.0, 24.0), mat="CutStone", bevel_cm=1.2, segments=2)
        b.plank(f"{tag}_WoodSill_{side}", (0.0, sgn * hw, 30.0), (138.0, 20.0, 14.0), mat="DarkWood", wear=0.08, endgrain=True)
        b.beam(f"{tag}_LegF_{side}", (+54.0, sgn * hw, 32.0), (0.0, sgn * hw, 118.0), 16.0, 16.0, mat="DarkWood", wear=0.06, endgrain=True)
        b.beam(f"{tag}_LegB_{side}", (-54.0, sgn * hw, 32.0), (0.0, sgn * hw, 118.0), 16.0, 16.0, mat="DarkWood", wear=0.06, endgrain=True)
        b.block(f"{tag}_Cap_{side}", (0.0, sgn * hw, 122.0), (34.0, 22.0, 16.0), mat="Oak", bevel_cm=0.6, segments=1)
        b.block(f"{tag}_Pillow_{side}", (0.0, sgn * hw, 134.0), (22.0, 14.0, 12.0), mat="ScaleIron", bevel_cm=0.3, segments=1)
        b.bolt((+8.0, sgn * hw, 139.0), axis="Z", radius_cm=1.4, height_cm=1.0, mat="Iron")
        b.bolt((-8.0, sgn * hw, 139.0), axis="Z", radius_cm=1.4, height_cm=1.0, mat="Iron")
    # Front/rear tie beams
    for sx in (-46.0, +46.0):
        b.plank(f"{tag}_Tie_{int(sx+50)}", (sx, 0.0, 44.0), (16.0, hw * 2.0 + 18.0, 14.0), mat="Oak", wear=0.06, endgrain=True)
    # Heavy oak winding drum + forged iron end flanges + steel shaft
    drum_z = 132.0
    b.lathe(f"{tag}_Drum", (0.0, 0.0, drum_z), [(-drum_w * 0.5, 24.0), (+drum_w * 0.5, 24.0)], mat="OiledOak", axis="Y", sides=18, cap_mat="Endgrain")
    for sgn in (-1.0, 1.0):
        b.lathe(f"{tag}_Flange_{int(sgn+2)}", (0.0, sgn * (drum_w * 0.5 + 3.0), drum_z), [(-3.0, 34.0), (+3.0, 34.0)], mat="ScaleIron", axis="Y", sides=20)
    b.lathe(f"{tag}_Shaft", (0.0, 0.0, drum_z), [(-hw - 28.0, 5.2), (+hw + 32.0, 5.2)], mat="Steel", axis="Y", sides=12)
    # 14 closely wound helical rope wraps around the drum
    for wi in range(14):
        wy = -drum_w * 0.42 + wi * (drum_w * 0.84 / 13.0)
        b.ring_torus(f"{tag}_Wrap_{wi}", (0.0, wy, drum_z), 25.4, 2.2, mat="Rope", axis="Y", major_segs=18, minor_segs=6)
    # Spoked iron gear/flywheel + crank handle on +Y side
    add_spoked_wheel(b, f"{tag}_CrankWheel", (0.0, hw + 22.0, drum_z), radius_cm=42.0, width_cm=8.0, axis="Y", n_spokes=6)
    b.lathe(f"{tag}_CrankGrip", (32.0, hw + 36.0, drum_z), [(-12.0, 2.8), (+12.0, 2.8)], mat="OiledOak", axis="Y", sides=10)
    b.pop_xform()


def add_multi_plank_workbench(b: pg.AssetBuilder, tag: str, center_cm, length_cm: float = 260.0, depth_cm: float = 86.0, height_cm: float = 90.0, yaw_deg: float = 0.0):
    """AAA VillageGunshop/Carpenter-grade multi-plank mortised oak workbench with lower shelf, breadboard ends & iron vise."""
    b.push_xform(center_cm, (0.0, 0.0, yaw_deg))
    # 5 individual beveled OiledOak top planks + breadboard Endgrain ends
    bread_w = 10.0
    inner_l = length_cm - 2.0 * bread_w
    n_boards = 5
    gap = 0.5
    bw = (depth_cm - (n_boards - 1) * gap) / n_boards
    for i in range(n_boards):
        by = -depth_cm * 0.5 + bw * 0.5 + i * (bw + gap)
        b.plank(f"{tag}_Top_{i}", (0.0, by, height_cm - 3.5), (inner_l, bw, 7.0), mat="OiledOak", wear=0.08, endgrain=True)
    for sx in (-1.0, 1.0):
        b.block(f"{tag}_Bread_{int(sx+2)}", (sx * (inner_l * 0.5 + bread_w * 0.5 + 0.2), 0.0, height_cm - 3.5), (bread_w, depth_cm + 0.6, 7.0), mat="Oak", bevel_cm=0.4, endgrain_axis=1)
    # Apron rails, 6 heavy pegged legs & slatted lower shelf at Z=24 cm
    leg_xs = (-length_cm * 0.44, 0.0, +length_cm * 0.44)
    leg_ys = (-depth_cm * 0.40, +depth_cm * 0.40)
    for ix, lx in enumerate(leg_xs):
        for iy, ly in enumerate(leg_ys):
            b.plank(f"{tag}_Leg_{ix}_{iy}", (lx, ly, (height_cm - 7.0) * 0.5), (12.0, 12.0, height_cm - 7.0), mat="DarkWood", wear=0.06, endgrain=True)
            b.block(f"{tag}_Shoe_{ix}_{iy}", (lx, ly, 4.0), (13.4, 13.4, 8.0), mat="ScaleIron", bevel_cm=0.2, segments=1)
        b.plank(f"{tag}_CrossApron_{ix}", (lx, 0.0, height_cm - 14.0), (8.0, depth_cm * 0.78, 12.0), mat="DarkWood", wear=0.04, endgrain=True)
        b.plank(f"{tag}_CrossLow_{ix}", (lx, 0.0, 22.0), (8.0, depth_cm * 0.78, 9.0), mat="DarkWood", wear=0.04, endgrain=True)
    for sy in leg_ys:
        b.plank(f"{tag}_LongApron_{int(sy+100)}", (0.0, sy, height_cm - 14.0), (length_cm * 0.88, 7.0, 12.0), mat="DarkWood", wear=0.04, endgrain=True)
        b.plank(f"{tag}_LongLow_{int(sy+100)}", (0.0, sy, 22.0), (length_cm * 0.88, 7.0, 9.0), mat="DarkWood", wear=0.04, endgrain=True)
    # 4 slatted lower shelf planks
    for si in range(4):
        sy = -depth_cm * 0.30 + si * (depth_cm * 0.20)
        b.plank(f"{tag}_Shelf_{si}", (0.0, sy, 28.0), (length_cm * 0.84, depth_cm * 0.17, 3.6), mat="Sawn", wear=0.06, endgrain=True)
    # Forged-iron bench vise bolted to front-right corner (+Y face)
    vx, vy = length_cm * 0.30, depth_cm * 0.5 + 6.0
    b.block(f"{tag}_ViseFixed", (vx, vy - 5.0, height_cm - 10.0), (22.0, 8.0, 18.0), mat="ScaleIron", bevel_cm=0.4, segments=1)
    b.block(f"{tag}_ViseJaw", (vx, vy + 7.0, height_cm - 10.0), (22.0, 7.0, 18.0), mat="Iron", bevel_cm=0.4, segments=1)
    b.lathe(f"{tag}_ViseScrew", (vx, vy + 4.0, height_cm - 12.0), [(-12.0, 2.2), (+14.0, 2.2)], mat="Steel", axis="Y", sides=10)
    b.lathe(f"{tag}_ViseBar", (vx, vy + 15.0, height_cm - 12.0), [(-16.0, 1.3), (+16.0, 1.3)], mat="Steel", axis="X", sides=8)
    b.pop_xform()


def add_vaulted_corridor_shell(
    b: pg.AssetBuilder, tag: str, len_x: float, clear_w: float = SOCK_W, clear_h: float = SOCK_H,
    wall_thick: float = 95.0, amp_cm: float = 14.0, segs_x: int = 8,
):
    """True continuous arched karst limestone tunnel extrusion (NO flat rectangular box!).
    Floor flat at Z=0 with side stone curbs, battered masonry lower dado (0..95 cm),
    curved sculpted limestone upper arch rising to crown Z=clear_h+42 cm; sockets clamped at ±len_x/2."""
    hx = len_x * 0.5
    hw = clear_w * 0.5
    # Flat walkable mine floor slab (Z=-30..0)
    b.block(f"{tag}_Floor", (0.0, 0.0, -25.0), (len_x, clear_w + wall_thick * 2.0, 50.0), mat="CavFloor", bevel_cm=0.0, segments=1)
    # Lower dressed masonry retaining curb walls along both sides (0..98 cm, crisp horizontal stonework!)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        b.block(f"{tag}_Dado_{side}", (0.0, sgn * (hw + 22.0), 46.0), (len_x, 44.0, 96.0), mat="Masonry", bevel_cm=1.0, segments=1)
        b.block(f"{tag}_Curb_{side}", (0.0, sgn * (hw + 20.0), 98.0), (len_x, 50.0, 10.0), mat="CutStone", bevel_cm=0.8, segments=1)

    # Arched outer-and-inner thick karst rock tunnel shell (8-segment elliptical vault from Y=-hw to Y=+hw!)
    n_arc = 10
    inner_pts = []
    outer_pts = []
    spring_z = 98.0
    rx = hw + 6.0
    rz = (clear_h - spring_z) + 46.0
    for k in range(n_arc + 1):
        ang = math.pi * (1.0 - k / n_arc)  # pi (-Y) -> 0 (+Y)
        cy = rx * math.cos(ang)
        cz = spring_z + rz * math.sin(ang)
        oy = (rx + wall_thick) * math.cos(ang)
        oz = spring_z + (rz + wall_thick) * math.sin(ang)
        inner_pts.append((cy, cz))
        outer_pts.append((oy, oz))
    # Close ring along bottom side piers down to Z=-25
    ring_2d = [(-hw - 6.0, -25.0)] + inner_pts + [(+hw + 6.0, -25.0), (+hw + wall_thick, -25.0)] + list(reversed(outer_pts)) + [(-hw - wall_thick, -25.0)]
    m_ring = len(ring_2d)
    seed = 41.2 + sum(ord(c) for c in tag) * 0.17

    verts = []
    for ix in range(segs_x + 1):
        frac = ix / segs_x
        x_cm = -hx + frac * len_x
        # Clamp displacement cleanly at both socket planes (±hx) so seams are 0.0 mm watertight!
        edge_w = min(1.0, min(x_cm + hx, hx - x_cm) / 48.0)
        for j, (ry, rz_v) in enumerate(ring_2d):
            disp = 0.0
            if 1 <= j <= n_arc + 1:  # Inner sculpted rock vault surface
                nv = rock_noise(x_cm, ry, rz_v, seed)
                # Keep bottom masonry contact & inner socket ring clear
                disp = amp_cm * nv * edge_w * (0.45 if (j <= 2 or j >= n_arc) else 1.0)
                # Push outward/inward radially along arch normal
                ny = math.cos(math.pi * (1.0 - (j - 1) / n_arc))
                nz = math.sin(math.pi * (1.0 - (j - 1) / n_arc))
                py, pz = ry + ny * disp, rz_v + nz * disp
            else:
                py, pz = ry, rz_v
            verts.append((x_cm, py, pz))

    faces = []
    for ix in range(segs_x):
        for j in range(m_ring):
            j2 = (j + 1) % m_ring
            v0 = ix * m_ring + j
            v1 = ix * m_ring + j2
            v2 = (ix + 1) * m_ring + j2
            v3 = (ix + 1) * m_ring + j
            faces.append((v0, v1, v2, v3))
    # End caps (watertight)
    for cap_ix, rev in ((0, True), (segs_x, False)):
        base = cap_ix * m_ring
        # Stitch inner half to outer half cleanly as quads (zero bowtie!)
        half = n_arc + 3
        for k in range(half - 1):
            a = base + k
            b_i = base + k + 1
            c_i = base + (m_ring - 2 - k)
            d_i = base + (m_ring - 1 - k)
            faces.append((a, d_i, c_i, b_i) if rev else (a, b_i, c_i, d_i))

    obj = b._new_mesh_obj(f"{tag}_VaultRock", verts, faces, "CavWall")
    b._bake_smooth(obj, 52.0)
    _apply_face_aligned_uv(obj)


def add_wall_with_optional_door(
    b: pg.AssetBuilder, tag: str, wall_axis: str, pos_fixed: float, span_min: float, span_max: float,
    height: float, thick: float, has_door: bool, door_center: float = 0.0,
    mat: str = "CavWall", amp_cm: float = 20.0, inner_sign: float = 1.0,
):
    """Sculpted karst cave wall + lower dressed Masonry dado wall (0..108 cm) + optional 9-voussoir
    dressed-stone portal arch & timber bent at exact 360x320 cm socket."""
    span_len = span_max - span_min
    is_x_wall = (wall_axis == "X")
    dado_h = 108.0
    dado_in = pos_fixed + inner_sign * (thick * 0.5 - 10.0)

    def place_rock_slab(suffix, c_span, l_span, z_min, z_max, clamp):
        if l_span < 15.0 or (z_max - z_min) < 15.0:
            return
        zc = (z_min + z_max) * 0.5
        zh = z_max - z_min
        if is_x_wall:
            add_rock_box(b, f"{tag}_{suffix}", (pos_fixed, c_span, zc), (thick, l_span, zh), mat=mat, amp_cm=amp_cm, cuts=4, clamp_axes=clamp)
        else:
            add_rock_box(b, f"{tag}_{suffix}", (c_span, pos_fixed, zc), (l_span, thick, zh), mat=mat, amp_cm=amp_cm, cuts=4, clamp_axes=clamp)

    def place_dado(suffix, c_span, l_span):
        if l_span < 35.0:
            return
        # Stepped rough-dressed stone retaining wall & beveled coping stone along lower bay!
        if is_x_wall:
            b.block(f"{tag}_Dado_{suffix}", (dado_in, c_span, dado_h * 0.5), (34.0, l_span, dado_h), mat="Masonry", bevel_cm=1.0, segments=1)
            b.block(f"{tag}_Cope_{suffix}", (dado_in + inner_sign * 4.0, c_span, dado_h + 6.0), (42.0, l_span + 2.0, 12.0), mat="CutStone", bevel_cm=1.2, segments=2)
        else:
            b.block(f"{tag}_Dado_{suffix}", (c_span, dado_in, dado_h * 0.5), (l_span, 34.0, dado_h), mat="Masonry", bevel_cm=1.0, segments=1)
            b.block(f"{tag}_Cope_{suffix}", (c_span, dado_in + inner_sign * 4.0, dado_h + 6.0), (l_span + 2.0, 42.0, 12.0), mat="CutStone", bevel_cm=1.2, segments=2)

    if not has_door:
        place_rock_slab("Full", (span_min + span_max) * 0.5, span_len, -40.0, height + 40.0, clamp=(0, 1))
        place_dado("Full", (span_min + span_max) * 0.5, max(0.0, span_len - thick * 1.8))
        return

    d0 = door_center - SOCK_W * 0.5
    d1 = door_center + SOCK_W * 0.5
    place_rock_slab("PierL", (span_min + d0) * 0.5, d0 - span_min, -40.0, height + 40.0, clamp=(0, 1))
    place_rock_slab("PierR", (d1 + span_max) * 0.5, span_max - d1, -40.0, height + 40.0, clamp=(0, 1))
    place_rock_slab("Header", door_center, SOCK_W + 44.0, SOCK_H, height + 40.0, clamp=(0, 1, 2))

    # Dressed stone dado neatly flanking left & right of stone arch collar (clear of pier quoins by 42 cm!)
    left_dado_min = span_min + thick * 0.9
    left_dado_max = d0 - 42.0
    if left_dado_max - left_dado_min > 40.0:
        place_dado("L", (left_dado_min + left_dado_max) * 0.5, left_dado_max - left_dado_min)
    right_dado_min = d1 + 42.0
    right_dado_max = span_max - thick * 0.9
    if right_dado_max - right_dado_min > 40.0:
        place_dado("R", (right_dado_min + right_dado_max) * 0.5, right_dado_max - right_dado_min)

    # Dressed stone voussoir portal collar + inner heavy oak timber shoring bent
    collar_pos = pos_fixed + inner_sign * (thick * 0.28)
    if is_x_wall:
        add_stone_arch_collar(b, f"{tag}_StoneArch", (collar_pos, door_center), yaw_deg=0.0, depth_cm=64.0, n_voussoirs=9)
        add_timber_bent(b, f"{tag}_DoorBent", 0.0, FRAME_W, FRAME_H, post_sz=26.0, yaw_deg=0.0, center_xy=(pos_fixed, door_center), with_plinth=False)
    else:
        add_stone_arch_collar(b, f"{tag}_StoneArch", (door_center, collar_pos), yaw_deg=90.0, depth_cm=64.0, n_voussoirs=9)
        add_timber_bent(b, f"{tag}_DoorBent", 0.0, FRAME_W, FRAME_H, post_sz=26.0, yaw_deg=90.0, center_xy=(door_center, pos_fixed), with_plinth=False)


def add_cavern_room_shell(
    b: pg.AssetBuilder, tag: str, len_x: float, len_y: float, height: float,
    doors=("N", "S"), wall_thick: float = 115.0, floor_mat="CavFloor", wall_mat="CavWall", ceil_mat="CavRock",
):
    """Watertight vaulted subterranean cavern room shell:
       - Dressed stone lower retaining dado walls (0..108 cm)
       - Sculpted stratified limestone perimeter walls with 9-voussoir stone portal arches
       - Multi-tier curved vaulted rock haunches & arched karst ceiling ribs (NO flat shoebox ceiling,
         NO ugly 45-degree stretched-UV corner columns!)
    """
    hx, hy = len_x * 0.5, len_y * 0.5
    b.block(f"{tag}_FloorBase", (0.0, 0.0, -30.0), (len_x + wall_thick * 2.0, len_y + wall_thick * 2.0, 60.0), mat=floor_mat, bevel_cm=0.0, segments=1)

    add_wall_with_optional_door(b, f"{tag}_WallW", "X", -hx - wall_thick * 0.5, -hy - wall_thick, hy + wall_thick, height, wall_thick, "W" in doors, 0.0, mat=wall_mat, inner_sign=+1.0)
    add_wall_with_optional_door(b, f"{tag}_WallE", "X", +hx + wall_thick * 0.5, -hy - wall_thick, hy + wall_thick, height, wall_thick, "E" in doors, 0.0, mat=wall_mat, inner_sign=-1.0)
    add_wall_with_optional_door(b, f"{tag}_WallN", "Y", -hy - wall_thick * 0.5, -hx - wall_thick, hx + wall_thick, height, wall_thick, "N" in doors, 0.0, mat=wall_mat, inner_sign=+1.0)
    add_wall_with_optional_door(b, f"{tag}_WallS", "Y", +hy + wall_thick * 0.5, -hx - wall_thick, hx + wall_thick, height, wall_thick, "S" in doors, 0.0, mat=wall_mat, inner_sign=-1.0)

    # Multi-tier vaulted rock ceiling: outer crown slab + 2 stepped curved haunch tiers along ALL 4 upper walls!
    crown_z = height + 48.0
    add_rock_box(b, f"{tag}_CeilCrown", (0.0, 0.0, crown_z), (len_x + wall_thick * 2.0, len_y + wall_thick * 2.0, 96.0), mat=ceil_mat, amp_cm=32.0, cuts=5, clamp_axes=(0, 1))

    # Tier-1 lower haunch (steep rock shoulder) + Tier-2 upper vault arch cove along North & South walls
    for sgn, sname in ((-1.0, "N"), (1.0, "S")):
        add_rock_box(
            b, f"{tag}_HaunchLo_{sname}",
            (0.0, sgn * (hy - 32.0), height - 92.0),
            (len_x - 30.0, 145.0, 135.0),
            mat=ceil_mat, rot_deg=(sgn * 48.0, 0.0, 0.0), amp_cm=24.0, cuts=4, clamp_axes=(0,), seed_off=1.3,
        )
        add_rock_box(
            b, f"{tag}_HaunchHi_{sname}",
            (0.0, sgn * (hy - 155.0), height - 16.0),
            (len_x - 60.0, 220.0, 110.0),
            mat=ceil_mat, rot_deg=(sgn * 20.0, 0.0, 0.0), amp_cm=26.0, cuts=4, clamp_axes=(0,), seed_off=2.7,
        )
    # Vaulted transverse rock ceiling ribs spanning across the room crown (organic cave roof undulations!)
    n_ribs = max(2, int(round(len_x / 580.0)))
    for ri in range(n_ribs):
        rx = -hx + (ri + 1.0) * (len_x / (n_ribs + 1.0))
        add_rock_box(
            b, f"{tag}_VaultRib_{ri}",
            (rx, 0.0, height + 10.0),
            (150.0, len_y - 120.0, 82.0),
            mat="CavBedrock", amp_cm=22.0, cuts=4, clamp_axes=(1,), seed_off=ri * 1.9,
        )
    # Stepped dressed-stone corner buttress piers (vertical face-aligned UVs — ZERO diagonal marble stretching!)
    for ix, sx in enumerate((-1.0, 1.0)):
        for iy, sy in enumerate((-1.0, 1.0)):
            b.block(
                f"{tag}_CornerBase_{ix}_{iy}",
                (sx * (hx - 48.0), sy * (hy - 48.0), 62.0),
                (118.0, 118.0, 124.0), mat="Masonry", bevel_cm=1.6, segments=2,
            )
            b.block(
                f"{tag}_CornerCap_{ix}_{iy}",
                (sx * (hx - 48.0), sy * (hy - 48.0), 129.0),
                (128.0, 128.0, 14.0), mat="CutStone", bevel_cm=1.4, segments=2,
            )
            add_rock_box(
                b, f"{tag}_CornerRock_{ix}_{iy}",
                (sx * (hx - 42.0), sy * (hy - 42.0), 130.0 + (height - 130.0) * 0.5),
                (125.0, 125.0, height - 110.0),
                mat="CavRock", amp_cm=20.0, cuts=3, seed_off=ix * 3.1 + iy * 5.7,
            )


# =============================================================================
# 1) EXTERIOR DUAL-STATE QUARRY CLIFF ENTRANCE (ZERO BOX LOOK!)
# =============================================================================
def build_cavern_entrance_adit(out_dir: Path):
    """SM_CAV_Entrance_Adit: Authentic arched 13-voussoir dressed-stone mine adit carved into craggy White Cliffs rock."""
    b = pg.AssetBuilder("SM_CAV_Entrance_Adit", seed=7201, ground_mud_cm=95.0)

    # 1. Sculpted organic craggy CliffRock surround (blends into White Cliffs — NO giant rectangular box!)
    # Multi-layered stepped boulders & overhangs forming an irregular organic cave brow around the stone arch
    brow_rocks = [
        ("AD_CliffL1", (-110.0, -295.0,  95.0), (195.0, 135.0, 165.0), "CliffRock", (  6, -8,  14), 1.1),
        ("AD_CliffL2", (-130.0, -315.0, 265.0), (205.0, 145.0, 150.0), "CliffRock", (-10,  6, -18), 2.2),
        ("AD_CliffL3", (-150.0, -235.0, 415.0), (210.0, 170.0, 125.0), "CliffRock", (  8, 14,  22), 3.3),
        ("AD_CliffR1", (-110.0, +295.0,  95.0), (195.0, 135.0, 165.0), "CliffRock", ( -5,  9, -16), 4.4),
        ("AD_CliffR2", (-130.0, +315.0, 265.0), (205.0, 145.0, 150.0), "CliffRock", ( 12, -7,  20), 5.5),
        ("AD_CliffR3", (-150.0, +235.0, 415.0), (210.0, 170.0, 125.0), "CliffRock", ( -8, 12, -24), 6.6),
        ("AD_CliffTopC",(-145.0,   0.0, 458.0), (225.0, 260.0, 118.0), "CliffRock", (  4, 15,   6), 7.7),
        ("AD_CliffTopB",(-250.0,   0.0, 475.0), (210.0, 340.0, 130.0), "CliffRock", ( -6,  8, -12), 8.8),
        ("AD_CliffBaseL",(-25.0, -280.0, -25.0),(140.0, 115.0,  95.0), "CliffRock", (  3,  5,  25), 9.1),
        ("AD_CliffBaseR",(-25.0, +285.0, -25.0),(140.0, 120.0,  95.0), "CliffRock", ( -4,  6, -28), 9.9),
    ]
    for rname, pos, rad, mat, rot, so in brow_rocks:
        add_boulder(b, rname, pos, rad, mat=mat, rot_deg=rot, seed_off=so, subdiv=3)

    # 2. Monumental 13-voussoir dressed-stone mine entrance arch collar + quoined ashlar jamb piers (X=+18 cm)
    add_stone_arch_collar(
        b, "AD_PortalArch", (+18.0, 0.0), yaw_deg=0.0,
        clear_w=368.0, clear_h=332.0, depth_cm=110.0, n_voussoirs=13,
        jamb_mat="Masonry", arch_mat="CutStone",
    )

    # Recessed dark vaulted rock throat (-360 .. -30 cm) + pitch-black unlit Abyss back seal
    add_rock_box(b, "AD_ThroatL", (-195.0, -215.0, 185.0), (330.0, 80.0, 400.0), mat="CavBedrock", amp_cm=14.0, cuts=3)
    add_rock_box(b, "AD_ThroatR", (-195.0, +215.0, 185.0), (330.0, 80.0, 400.0), mat="CavBedrock", amp_cm=14.0, cuts=3)
    add_rock_box(b, "AD_ThroatRoof", (-195.0, 0.0, 368.0), (340.0, 470.0, 85.0), mat="CavBedrock", amp_cm=16.0, cuts=3)
    # Recessed throat floor stops cleanly behind front stone piers (x=-360..+20, top=-3 cm) -> zero protruding floor corner!
    b.block("AD_ThroatFloor", (-170.0, 0.0, -28.0), (380.0, 400.0, 50.0), mat="CavFloor", bevel_cm=0.0, segments=1)
    b.block("AD_AbyssBack", (-348.0, 0.0, 175.0), (14.0, 420.0, 390.0), mat="Abyss", bevel_cm=0.0, segments=1)

    # 3. Doubled heavy mortised weathered oak portal bents + peeled round overhead timber lagging poles!
    add_timber_bent(b, "AD_FrontBent", 0.0, clear_w=318.0, clear_h=298.0, post_sz=30.0, center_xy=(+30.0, 0.0), with_plinth=True)
    add_timber_bent(b, "AD_InnerBent", 0.0, clear_w=312.0, clear_h=292.0, post_sz=28.0, center_xy=(-120.0, 0.0), with_plinth=False)
    add_round_lagging_poles(b, "AD_LagPoles", -140.0, +52.0, [-140, -105, -70, -35, 0, 35, 70, 105, 140], 332.0, radius_cm=8.5)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        for zi in range(5):
            b.plank(f"AD_SideLag_{side}_{zi}", (-45.0, sgn * 176.0, 44.0 + zi * 54.0), (168.0, 8.0, 40.0), mat="DarkWood", wear=0.10, endgrain=True)

    # 4. Raised forged-iron spiked portcullis gate (clear headroom 226 cm) + side iron guide channels + hoist chains
    gate_bot = 226.0
    gate_top = 306.0
    b.block("AD_GateBeamBot", (-44.0, 0.0, gate_bot), (10.0, 326.0, 11.0), mat="ScaleIron", bevel_cm=0.35, segments=1)
    b.block("AD_GateBeamMid", (-44.0, 0.0, (gate_bot + gate_top) * 0.5), (8.0, 326.0, 8.5), mat="ScaleIron", bevel_cm=0.25, segments=1)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        b.block(f"{'AD_Guide'}_{side}", (-44.0, sgn * 165.0, 155.0), (14.0, 10.0, 305.0), mat="ScaleIron", bevel_cm=0.3, segments=1)
        b.rope_braid(f"AD_GateRope_{side}", [(-44.0, sgn * 115.0, gate_bot + 6.0), (-44.0, sgn * 115.0, 322.0)], radius_cm=2.2, mat="Rope")
    for bi in range(11):
        by = -145.0 + bi * 29.0
        b.block(f"AD_GateBar_{bi}", (-44.0, by, (gate_bot + gate_top) * 0.5 - 4.0), (5.5, 5.5, (gate_top - gate_bot) + 14.0), mat="ScaleIron", bevel_cm=0.2, segments=1)
        # Tapered forged spike tip underneath bottom beam!
        b.lathe(f"AD_GateSpike_{bi}", (-44.0, by, gate_bot - 16.0), [(0.0, 0.2), (12.0, 3.2), (16.0, 3.2)], mat="Iron", axis="Z", sides=6)
        b.bolt((-38.5, by, gate_bot), axis="X", radius_cm=1.2, height_cm=0.9, mat="Iron")

    # Twin forged gooseneck lantern brackets flanking portal (hook tips at (+74, ±198, 250))
    add_lantern_hook(b, "AD_LampHook_L", (+44.0, -198.0, 248.0), dir_xy=(1.0, 0.0), arm_len=34.0)
    add_lantern_hook(b, "AD_LampHook_R", (+44.0, +198.0, 248.0), dir_xy=(1.0, 0.0), arm_len=34.0)

    # 5. Curving narrow-gauge steel mine rails emerging onto apron
    add_mine_rail_segment(b, "AD_RailIn", (-320.0, 0.0), (+135.0, 0.0), base_z=0.0)
    add_mine_rail_segment(b, "AD_RailOut1", (+135.0, 0.0), (+295.0, +24.0), base_z=0.0)
    add_mine_rail_segment(b, "AD_RailOut2", (+295.0, +24.0), (+445.0, +72.0), base_z=0.0)

    # 6. Weathered multi-plank oak warning signpost on south-left shoulder (clear of cart at (+315, +235)!)
    b.push_xform((+135.0, +285.0, 0.0), (0.0, 0.0, -14.0))
    b.block("AD_SignPlinth", (0.0, 0.0, 12.0), (34.0, 34.0, 24.0), mat="CutStone", bevel_cm=1.0, segments=2)
    b.plank("AD_SignPost", (0.0, 0.0, 108.0), (15.0, 15.0, 196.0), mat="DarkWood", wear=0.10, endgrain=True)
    b.plank("AD_SignPlankA", (+9.0, 0.0, 174.0), (4.5, 98.0, 26.0), mat="Oak", rot_deg=(0.0, 0.0, -2.0), wear=0.08, endgrain=True)
    b.plank("AD_SignPlankB", (+9.0, 0.0, 144.0), (4.5, 88.0, 24.0), mat="Sawn", rot_deg=(0.0, 0.0, +2.5), wear=0.08, endgrain=True)
    for sy in (-32.0, +32.0):
        b.block(f"AD_SignStrap_{int(sy+40)}", (+11.5, sy, 159.0), (1.8, 5.0, 56.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
        b.bolt((+12.8, sy, 174.0), axis="X", radius_cm=1.0, height_cm=0.8, mat="Iron")
        b.bolt((+12.8, sy, 144.0), axis="X", radius_cm=1.0, height_cm=0.8, mat="Iron")
    b.pop_xform()

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


def build_cavern_entrance_collapse(out_dir: Path):
    """SM_CAV_Entrance_Collapse: Unrepaired (QuarryCamp.Ruin) angular limestone rockfall & splintered oak timber barricade."""
    b = pg.AssetBuilder("SM_CAV_Entrance_Collapse", seed=7202, ground_mud_cm=95.0)
    rocks = [
        ("RC_Core1", (-18.0,   0.0,  74.0), (138.0, 158.0, 118.0), "CliffRock", (  5, -8,  18), 1.1),
        ("RC_Core2", (-38.0, -92.0, 132.0), (112.0, 108.0,  98.0), "CliffRock", (-12, 10,  35), 2.2),
        ("RC_Core3", (-28.0, +96.0, 122.0), (118.0, 112.0,  96.0), "CavRock",   (  8, 14, -22), 3.3),
        ("RC_Top1",  (-48.0,  -8.0, 202.0), (112.0, 128.0,  88.0), "CliffRock", ( -6,-15,  42), 4.4),
        ("RC_Fwd1",  (+74.0, -54.0,  42.0), ( 82.0,  74.0,  58.0), "CliffRock", ( 10,  8, -15), 5.5),
        ("RC_Fwd2",  (+80.0, +64.0,  36.0), ( 74.0,  68.0,  52.0), "CavRock",   ( -8,-12,  28), 6.6),
        ("RC_Fwd3",  (+126.0, +8.0,  22.0), ( 56.0,  52.0,  34.0), "CliffRock", (  4,  6,  55), 7.7),
    ]
    for rname, pos, rad, mat, rot, so in rocks:
        add_boulder(b, rname, pos, rad, mat=mat, rot_deg=rot, seed_off=so, subdiv=3)

    b.plank("RC_BrokenBeam1", (+44.0, -38.0, 148.0), (26.0, 26.0, 290.0), mat="DarkWood", rot_deg=(28.0, -34.0, 12.0), wear=0.22, endgrain=True)
    b.plank("RC_BrokenBeam2", (+56.0, +58.0, 132.0), (24.0, 24.0, 250.0), mat="DarkWood", rot_deg=(-36.0, -24.0, -18.0), wear=0.22, endgrain=True)
    b.plank("RC_WarnPlank1", (+104.0, 0.0, 118.0), (7.0, 286.0, 26.0), mat="Sawn", rot_deg=(10.0, 0.0, 3.0), wear=0.14, endgrain=True)
    b.plank("RC_WarnPlank2", (+108.0, 0.0, 74.0), (7.0, 270.0, 24.0), mat="Oak", rot_deg=(-7.0, 0.0, -4.0), wear=0.14, endgrain=True)
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


# =============================================================================
# 2) UNIVERSAL VAULTED CAVERN CONNECTOR KIT (Exact 360x320 cm Sockets!)
# =============================================================================
def build_collar_120(out_dir: Path):
    """SM_CAV_Collar_120: 120 cm arched karst rock & dressed-stone portal transition collar."""
    b = pg.AssetBuilder("SM_CAV_Collar_120", seed=7203, ground_mud_cm=60.0)
    add_vaulted_corridor_shell(b, "COL", 120.0, SOCK_W, SOCK_H, wall_thick=92.0, amp_cm=10.0, segs_x=3)
    add_timber_bent(b, "COL_Bent", 0.0, FRAME_W, FRAME_H, post_sz=26.0, with_plinth=True)
    add_mine_rail_segment(b, "COL_Rails", (-60.0, 0.0), (+60.0, 0.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.6))


def build_drift_400(out_dir: Path):
    """SM_CAV_Drift_400: 400 cm arched vaulted mine drift with round timber lagging & forged center lantern hook."""
    b = pg.AssetBuilder("SM_CAV_Drift_400", seed=7204, ground_mud_cm=60.0)
    add_vaulted_corridor_shell(b, "DR", 400.0, SOCK_W, SOCK_H, wall_thick=100.0, amp_cm=14.0, segs_x=8)
    for bx in (-115.0, +115.0):
        add_timber_bent(b, f"DR_Bent_{int(bx+200)}", bx, FRAME_W, FRAME_H, post_sz=26.0, with_plinth=True)
    # Center timber tie beam with forged iron lantern hook directly at (0, 0, 276) -> hangs lantern at Z=253!
    b.plank("DR_CenterTie", (0.0, 0.0, FRAME_H + 14.0), (18.0, FRAME_W + 40.0, 18.0), mat="DarkWood", wear=0.08, endgrain=True)
    b.block("DR_HookPlate", (0.0, 0.0, FRAME_H + 4.0), (10.0, 14.0, 2.4), mat="ScaleIron", bevel_cm=0.2, segments=1)
    b.lathe("DR_HookRod", (0.0, 0.0, FRAME_H - 5.0), [(0.0, 1.4), (9.0, 1.4)], mat="ScaleIron", axis="Z", sides=8)
    b.ring_torus("DR_HookRing", (0.0, 0.0, FRAME_H - 7.5), 3.6, 0.85, mat="Iron", axis="Y", major_segs=14, minor_segs=6)
    # Peeled round timber overhead lagging poles
    add_round_lagging_poles(b, "DR_Lag", -196.0, +196.0, [-132, -96, -60, -24, +24, +60, +96, +132], FRAME_H + 34.0, radius_cm=7.8)
    add_mine_rail_segment(b, "DR_Rails", (-200.0, 0.0), (+200.0, 0.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.30))


def build_elbow_90(out_dir: Path):
    """SM_CAV_Elbow90: 600x600 cm vaulted 90-degree rock junction (Entry W (-300,0) -> Exit S (0,+300))."""
    b = pg.AssetBuilder("SM_CAV_Elbow90", seed=7205, ground_mud_cm=60.0)
    add_cavern_room_shell(b, "ELB", 600.0, 600.0, 420.0, doors=("W", "S"), wall_thick=100.0)
    add_mine_rail_segment(b, "ELB_R1", (-300.0, 0.0), (-40.0, 0.0))
    add_mine_rail_segment(b, "ELB_R2", (-40.0, 0.0), (0.0, +40.0))
    add_mine_rail_segment(b, "ELB_R3", (0.0, +40.0), (0.0, +300.0))
    # Heavy braced oak corner shoring posts on stone plinths + wall lantern hook
    for tag_p, px, py in (("Inner", -205.0, +205.0), ("Outer", +205.0, -205.0)):
        b.block(f"ELB_Plinth_{tag_p}", (px, py, 14.0), (44.0, 44.0, 28.0), mat="CutStone", bevel_cm=1.2, segments=2)
        b.plank(f"ELB_Post_{tag_p}", (px, py, 195.0), (28.0, 28.0, 340.0), mat="DarkWood", wear=0.10, endgrain=True)
    add_lantern_hook(b, "ELB_WallLamp", (+205.0, -190.0, 246.0), dir_xy=(-0.7, +0.7), arm_len=34.0)
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.30))


def build_slope_ramp_540(out_dir: Path):
    """SM_CAV_SlopeRamp_540: Walkable 21.1-deg vaulted descending ramp (Entry (-900,0,0) -> Exit (+900,0,-540)).
    Features real mortised vertical balustrade posts every 175 cm seated on oak curb stringers — ZERO floating handrails!"""
    b = pg.AssetBuilder("SM_CAV_SlopeRamp_540", seed=7206, ground_mud_cm=60.0)

    # Top landing (-900..-700, Z=0)
    b.push_xform((-800.0, 0.0, 0.0), (0.0, 0.0, 0.0))
    add_vaulted_corridor_shell(b, "RM_Top", 200.0, SOCK_W, SOCK_H, wall_thick=100.0, amp_cm=11.0, segs_x=4)
    add_timber_bent(b, "RM_TopBent", -35.0, FRAME_W, FRAME_H, post_sz=26.0, with_plinth=True)
    b.pop_xform()

    # Bottom landing (+700..+900, Z=-540)
    b.push_xform((+800.0, 0.0, -540.0), (0.0, 0.0, 0.0))
    add_vaulted_corridor_shell(b, "RM_Bot", 200.0, SOCK_W, SOCK_H, wall_thick=100.0, amp_cm=11.0, segs_x=4)
    add_timber_bent(b, "RM_BotBent", +35.0, FRAME_W, FRAME_H, post_sz=26.0, with_plinth=True)
    b.pop_xform()

    # Sloped middle vaulted tunnel: x in [-700..+700], run=1400, drop=540 -> length=1500.5 cm, pitch=+21.09 deg
    run_cm, drop_cm = 1400.0, 540.0
    slope_len = math.hypot(run_cm, drop_cm)
    pitch_deg = math.degrees(math.atan2(drop_cm, run_cm))

    b.push_xform((0.0, 0.0, -270.0), (0.0, pitch_deg, 0.0))
    add_vaulted_corridor_shell(b, "RM_Mid", slope_len + 44.0, SOCK_W, SOCK_H + 22.0, wall_thick=100.0, amp_cm=14.0, segs_x=14)
    # Continuous planked timber ramp deck (6 longitudinal weathered oak deck planks seated cleanly over rock floor!)
    for pi in range(6):
        py = -118.0 + pi * 47.2
        b.plank(f"RM_DeckPlank_{pi}", (0.0, py, 2.0), (slope_len + 12.0, 44.5, 4.2), mat="Oak" if (pi % 2 == 0) else "OiledOak", wear=0.06, endgrain=True)
    # 22 beveled anti-slip transverse oak traction cleats
    for ci in range(22):
        cx = -slope_len * 0.48 + ci * (slope_len * 0.96 / 21.0)
        b.plank(f"RM_Cleat_{ci}", (cx, 0.0, 4.6), (9.0, 256.0, 2.2), mat="DarkWood", wear=0.05, endgrain=True)
    # Sloped oak curb stringers along both walkway edges (bases for balustrade posts!)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        b.plank(f"RM_Curb_{side}", (0.0, sgn * 144.0, 10.0), (slope_len + 16.0, 16.0, 18.0), mat="DarkWood", wear=0.06, endgrain=True)
        # Double handrail: continuous beveled top handrail (Z+98) & mid knee-rail (Z+54)
        b.plank(f"RM_TopRail_{side}", (0.0, sgn * 144.0, 98.0), (slope_len + 16.0, 9.5, 8.5), mat="OiledOak", wear=0.06, endgrain=True)
        b.plank(f"RM_MidRail_{side}", (0.0, sgn * 144.0, 54.0), (slope_len + 16.0, 7.0, 7.0), mat="Oak", wear=0.05, endgrain=True)
    b.pop_xform()

    # REAL vertical mortised balustrade posts every 175 cm (9 per side!) grounded firmly into sloped curb stringers!
    for pi in range(9):
        frac = pi / 8.0
        px = -690.0 + frac * 1380.0
        pz = -frac * 540.0
        for side, sgn in (("L", -1.0), ("R", 1.0)):
            b.plank(f"RM_BalPost_{side}_{pi}", (px, sgn * 144.0, pz + 52.0), (11.5, 11.5, 96.0), mat="DarkWood", wear=0.05, endgrain=True)
            b.block(f"RM_BalShoe_{side}_{pi}", (px, sgn * 144.0, pz + 16.0), (13.6, 13.6, 8.0), mat="ScaleIron", bevel_cm=0.2, segments=1)
            b.bolt((px, sgn * 136.8, pz + 16.0), axis="Y", radius_cm=1.1, height_cm=0.8, mat="Iron")

    # 3 stepped vertical heavy shoring timber bents along slope with integrated forged center lantern hooks!
    for bi in range(3):
        frac = (bi + 1.0) / 4.0
        bx = -700.0 + frac * run_cm
        bz = -frac * drop_cm
        add_timber_bent(b, f"RM_MidBent_{bi}", bx, FRAME_W, FRAME_H + 18.0, post_sz=24.0, base_z=bz, with_plinth=False, with_center_hook=True)

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.30))


def build_closed_port(out_dir: Path):
    """SM_CAV_ClosedPort: Craggy angular rockfall + pegged rough-sawn mine timber barricade sealing unused sockets."""
    b = pg.AssetBuilder("SM_CAV_ClosedPort", seed=7207, ground_mud_cm=70.0)
    add_rock_box(b, "CP_WallPlug", (0.0, 0.0, 168.0), (96.0, 396.0, 356.0), mat="CavBedrock", amp_cm=18.0, cuts=4)
    for bi, (px, py, pz, rx, ry, rz) in enumerate([
        (36.0, -88.0,  62.0, 72, 76, 62),
        (42.0, +82.0,  56.0, 68, 72, 58),
        (28.0,  -8.0, 152.0, 78, 92, 74),
        (38.0, +18.0, 232.0, 66, 84, 62),
    ]):
        add_boulder(b, f"CP_Rock_{bi}", (px, py, pz), (rx, ry, rz), mat="CavRock", seed_off=bi * 1.9, subdiv=3)
    for pi, pz in enumerate((82.0, 154.0, 224.0)):
        b.plank(f"CP_Plank_{pi}", (58.0, 0.0, pz), (7.5, 328.0, 26.0), mat="DarkWood" if (pi % 2 == 0) else "Sawn", rot_deg=((pi - 1) * 4.5, 0.0, 0.0), wear=0.14, endgrain=True)
    return b.finish(out_dir, lod_ratios=(1.0, 0.6))


# =============================================================================
# 3) ROOM-BY-ROOM HERO ARCHITECTURE (ALL 5 ROOMS UPGRADED!)
# =============================================================================
def build_start_vestibule(out_dir: Path):
    """SM_CAV_StartVestibule: 16x12 m Expedition Entry Vestibule (Exit socket +X at x=+800).
    Vaulted karst hall, dressed-stone return arch, AAA foreman's workbench, iron-strapped mine map board,
    peeled timber shoring log rack & stacked dressed quarry ashlar blocks."""
    b = pg.AssetBuilder("SM_CAV_StartVestibule", seed=7210, ground_mud_cm=75.0)
    add_cavern_room_shell(b, "SV", 1600.0, 1200.0, 520.0, doors=("E",), wall_thick=115.0)

    # Rear -X dressed stone return portal framing the Return Portal back to White Cliffs Quarry
    add_stone_arch_collar(b, "SV_RetStoneArch", (-735.0, 0.0), yaw_deg=0.0, clear_w=352.0, clear_h=324.0, depth_cm=76.0, n_voussoirs=11)
    add_timber_bent(b, "SV_ReturnArch", -745.0, clear_w=318.0, clear_h=296.0, post_sz=30.0, with_plinth=True)
    b.block("SV_ReturnVoid", (-792.0, 0.0, 165.0), (16.0, 355.0, 330.0), mat="Abyss", bevel_cm=0.0, segments=1)

    # 3 heavy mortised ceiling-spanning oak shoring trusses + overhead lagging poles + forged lantern hooks
    for ti, bx in enumerate((-440.0, -80.0, +340.0)):
        add_timber_bent(b, f"SV_Truss_{ti}", bx, clear_w=1010.0, clear_h=415.0, post_sz=32.0, with_plinth=True, with_center_hook=(ti == 1))
    add_round_lagging_poles(b, "SV_Lag", -450.0, +350.0, [-360, -240, -120, 0, +120, +240, +360], 456.0, radius_cm=9.5)

    add_mine_rail_segment(b, "SV_Rails", (-740.0, 0.0), (+800.0, 0.0))

    # North wall (-Y) AAA multi-plank mine foreman's workbench centered cleanly between Truss 0 (-440) & Truss 1 (-80)!
    # Spans X in [-393..-123], Y in [-538..-452], top surface exact Z=90.0 cm (43+ cm clear of both timber posts!)
    add_multi_plank_workbench(b, "SV_Bench", (-258.0, -495.0, 0.0), length_cm=270.0, depth_cm=86.0, height_cm=90.0, yaw_deg=0.0)

    # Framed slatted mine survey notice board mounted flush on North masonry dado coping (+210, -568, 178)
    b.push_xform((+210.0, -568.0, 178.0), (0.0, 0.0, 0.0))
    for si in range(5):
        b.plank(f"SV_BdSlat_{si}", (0.0, 0.0, -44.0 + si * 22.0), (188.0, 4.5, 20.5), mat="Oak", wear=0.06, endgrain=True)
    b.plank("SV_BdFrameT", (0.0, +3.2, +56.0), (198.0, 7.0, 10.0), mat="DarkWood", wear=0.05, endgrain=True)
    b.plank("SV_BdFrameB", (0.0, +3.2, -56.0), (198.0, 7.0, 10.0), mat="DarkWood", wear=0.05, endgrain=True)
    for sx in (-94.0, +94.0):
        b.plank(f"SV_BdFrameS_{int(sx+100)}", (sx, +3.2, 0.0), (10.0, 7.0, 120.0), mat="DarkWood", wear=0.05, endgrain=True)
        for sz in (-52.0, +52.0):
            b.block(f"SV_BdCorn_{int(sx+100)}_{int(sz+60)}", (sx, +6.6, sz), (14.0, 2.0, 14.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
            b.bolt((sx, +7.8, sz), axis="Y", radius_cm=1.0, height_cm=0.8, mat="Iron")
    # 3 pinned parchment geological survey sheets with brass pins
    for px, pz, pw, ph, tilt in ((-48.0, +8.0, 52.0, 62.0, -2.5), (+16.0, +14.0, 48.0, 44.0, +3.0), (+56.0, -14.0, 40.0, 48.0, -1.8)):
        b.block(f"SV_Map_{int(px+60)}", (px, +3.6, pz), (pw, 1.4, ph), mat="Linen", rot_deg=(0.0, tilt, 0.0), bevel_cm=0.1, segments=1)
        b.rivet((px, +4.4, pz + ph * 0.42), axis="Y", radius_cm=1.1, height_cm=0.7, mat="Brass")
    b.pop_xform()

    # South wall (+Y) stepped cut-limestone ashlar stack + oak timber cribbing rack holding round peeled shoring logs!
    for ai, (ax, ay, az, aw, ad, ah, ayaw) in enumerate([
        (-360, +485, 28, 96, 62, 56, -4), (-252, +492, 28, 88, 60, 56, +5), (-308, +488, 80, 86, 56, 48, +2),
    ]):
        b.block(f"SV_Ashlar_{ai}", (ax, ay, az), (aw, ad, ah), mat="CutStone", rot_deg=(0, 0, ayaw), bevel_cm=1.4, segments=2)

    # Timber log cribbing rack (+220, +492, 0)
    b.push_xform((+220.0, +492.0, 0.0), (0.0, 0.0, 0.0))
    for sx in (-105.0, +105.0):
        b.plank(f"SV_RackSill_{int(sx+110)}", (sx, 0.0, 7.0), (16.0, 96.0, 14.0), mat="DarkWood", wear=0.06, endgrain=True)
        for sy in (-42.0, +42.0):
            b.plank(f"SV_RackUp_{int(sx+110)}_{int(sy+50)}", (sx, sy, 52.0), (14.0, 14.0, 92.0), mat="DarkWood", wear=0.06, endgrain=True)
    for row, (lz, ys) in enumerate(((26.0, (-24, 0, +24)), (48.0, (-14, +14)), (68.0, (0,)))):
        for li, ly in enumerate(ys):
            b.lathe(f"SV_Log_{row}_{li}", (0.0, ly, lz), [(-132.0, 10.5), (+132.0, 10.2)], mat="Oak" if (li % 2 == 0) else "DarkWood", axis="X", sides=12, cap_mat="Endgrain")
    b.pop_xform()

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


def build_shaft_junction(out_dir: Path):
    """SM_CAV_ShaftJunction: 20x20 m Tri-Route Mine Shaft Distribution Hub (4 stone-arched sockets: W/E/N/S).
    Features X-braced headframe on stepped ashlar pedestals, twin 8-spoke bull-wheels, braided hoist ropes
    routed down to a grounded timber-and-iron geared hand-winch drum assembly & iron-strapped route signposts!"""
    b = pg.AssetBuilder("SM_CAV_ShaftJunction", seed=7211, ground_mud_cm=75.0)
    add_cavern_room_shell(b, "SJ", 2000.0, 2000.0, 680.0, doors=("W", "E", "N", "S"), wall_thick=120.0)

    add_rail_turntable(b, "SJ_TT", (0.0, 0.0), radius=192.0)
    add_mine_rail_segment(b, "SJ_RailW", (-1000.0, 0.0), (-200.0, 0.0))
    add_mine_rail_segment(b, "SJ_RailE", (+200.0, 0.0), (+1000.0, 0.0))
    add_mine_rail_segment(b, "SJ_RailN", (0.0, -1000.0), (0.0, -200.0))
    add_mine_rail_segment(b, "SJ_RailS", (0.0, +200.0), (0.0, +1000.0))

    # Central monumental 4-post X-braced oak mine-shaft headframe straddling turntable (walk-through >= 430 cm!)
    hf_xy = 262.0
    for ix, sx in enumerate((-1.0, 1.0)):
        for iy, sy in enumerate((-1.0, 1.0)):
            # Stepped dressed stone pedestal plinth (2 tiers)
            b.block(f"SJ_PlinthLo_{ix}_{iy}", (sx * hf_xy, sy * hf_xy, 16.0), (76.0, 76.0, 32.0), mat="Masonry", bevel_cm=1.4, segments=2)
            b.block(f"SJ_PlinthHi_{ix}_{iy}", (sx * hf_xy, sy * hf_xy, 40.0), (60.0, 60.0, 20.0), mat="CutStone", bevel_cm=1.2, segments=2)
            b.plank(f"SJ_Post_{ix}_{iy}", (sx * hf_xy, sy * hf_xy, 355.0), (36.0, 36.0, 610.0), mat="DarkWood", wear=0.14, endgrain=True)
            b.block(f"SJ_PostShoe_{ix}_{iy}", (sx * hf_xy, sy * hf_xy, 60.0), (40.0, 40.0, 14.0), mat="ScaleIron", bevel_cm=0.3, segments=1)
            # Forged corner gooseneck lantern hooks facing outward at Z=258 cm!
            add_lantern_hook(b, f"SJ_LampHook_{ix}_{iy}", (sx * (hf_xy + 18.0), sy * (hf_xy + 18.0), 258.0), dir_xy=(sx * 0.707, sy * 0.707), arm_len=30.0)

    # Upper headframe tie beams (Z=410 and Z=605) + upper diagonal X-braces & iron gusset plates
    for bz in (410.0, 605.0):
        for sgn in (-1.0, 1.0):
            b.plank(f"SJ_BeamX_{int(bz)}_{int(sgn+2)}", (0.0, sgn * hf_xy, bz), (hf_xy * 2.0 + 54.0, 28.0, 30.0), mat="DarkWood", wear=0.10, endgrain=True)
            b.plank(f"SJ_BeamY_{int(bz)}_{int(sgn+2)}", (sgn * hf_xy, 0.0, bz), (28.0, hf_xy * 2.0 + 54.0, 30.0), mat="DarkWood", wear=0.10, endgrain=True)
    for sgn in (-1.0, 1.0):
        b.beam(f"SJ_XBrA_{int(sgn+2)}", (-hf_xy, sgn * hf_xy, 415.0), (+hf_xy, sgn * hf_xy, 600.0), 16.0, 16.0, mat="Oak", wear=0.08, endgrain=True)
        b.beam(f"SJ_XBrB_{int(sgn+2)}", (+hf_xy, sgn * hf_xy, 415.0), (-hf_xy, sgn * hf_xy, 600.0), 16.0, 16.0, mat="Oak", wear=0.08, endgrain=True)
        b.beam(f"SJ_YBrA_{int(sgn+2)}", (sgn * hf_xy, -hf_xy, 415.0), (sgn * hf_xy, +hf_xy, 600.0), 16.0, 16.0, mat="Oak", wear=0.08, endgrain=True)
        b.beam(f"SJ_YBrB_{int(sgn+2)}", (sgn * hf_xy, +hf_xy, 415.0), (sgn * hf_xy, -hf_xy, 600.0), 16.0, 16.0, mat="Oak", wear=0.08, endgrain=True)

    # Overhead twin spoked wrought-iron sheave bull-wheels + axle pillow-blocks
    b.plank("SJ_HoistBeam", (0.0, 0.0, 560.0), (hf_xy * 2.0 + 20.0, 30.0, 34.0), mat="Oak", wear=0.08, endgrain=True)
    add_spoked_wheel(b, "SJ_BullWheel_A", (-55.0, 0.0, 520.0), radius_cm=74.0, width_cm=15.0, axis="Y", n_spokes=8)
    add_spoked_wheel(b, "SJ_BullWheel_B", (+55.0, 0.0, 520.0), radius_cm=74.0, width_cm=15.0, axis="Y", n_spokes=8)

    # Grounded geared timber-and-iron hand-winch drum assembly in West bay (-560, -290, 0, yaw=0) ->
    # braided cable runs cleanly inside headframe opening with ZERO timber post clipping!
    add_hand_winch_assembly(b, "SJ_Winch", (-560.0, -290.0, 0.0), yaw_deg=18.0, drum_w=108.0)
    b.rope_braid("SJ_MainCable", [(-555.0, -278.0, 154.0), (-260.0, -142.0, 378.0), (-115.0, -44.0, 566.0), (-55.0, 0.0, 594.0)], radius_cm=2.8, mat="Rope")
    b.rope_braid("SJ_SlackDrop", [(+55.0, 0.0, 594.0), (+55.0, +48.0, 430.0)], radius_cm=2.6, mat="Rope")

    # 3 iron-strapped mortised wooden directional signposts flanking Center (+X), Left (-Y) & Right (+Y) portals
    for sname, spx, spy, syaw in [
        ("Center", +765.0, -255.0, 180.0),
        ("Left",   -255.0, -765.0,  90.0),
        ("Right",  -255.0, +765.0, -90.0),
    ]:
        b.push_xform((spx, spy, 0.0), (0.0, 0.0, syaw))
        b.block(f"SJ_SignPl_{sname}", (0.0, 0.0, 12.0), (34.0, 34.0, 24.0), mat="CutStone", bevel_cm=1.0, segments=2)
        b.plank(f"SJ_SignP_{sname}", (0.0, 0.0, 118.0), (16.0, 16.0, 200.0), mat="DarkWood", wear=0.08, endgrain=True)
        b.plank(f"SJ_SignB1_{sname}", (+10.0, 0.0, 192.0), (5.0, 124.0, 32.0), mat="Oak", wear=0.07, endgrain=True)
        b.plank(f"SJ_SignB2_{sname}", (+10.0, 0.0, 154.0), (5.0, 108.0, 26.0), mat="Sawn", wear=0.07, endgrain=True)
        b.block(f"SJ_SignStr_{sname}", (+13.0, 0.0, 174.0), (2.0, 12.0, 74.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
        b.pop_xform()

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


def build_mg_haulage_drift(out_dir: Path):
    """SM_CAV_MG_HaulageDrift: Theme 1 Room 1/3 (22x16 m) — Main Haulage Drift with vaulted rock ribs,
    multi-plank raised South walkway + enclosed stringer staircase + braced A-frame timber ore hopper chute."""
    b = pg.AssetBuilder("SM_CAV_MG_HaulageDrift", seed=7221, ground_mud_cm=75.0)
    add_cavern_room_shell(b, "MG1", 2200.0, 1600.0, 580.0, doors=("W", "E", "N"), wall_thick=115.0)

    for bi, bx in enumerate((-720.0, -240.0, +435.0, +720.0)):
        add_timber_bent(b, f"MG1_Bent_{bi}", bx, clear_w=760.0, clear_h=455.0, post_sz=32.0, with_plinth=True, with_center_hook=(bi in (0, 2, 3)))
    add_round_lagging_poles(b, "MG1_Lag", -730.0, +730.0, [-300, -180, -60, +60, +180, +300], 496.0, radius_cm=9.5)

    add_rail_turntable(b, "MG1_TT", (0.0, 0.0), radius=182.0)
    add_mine_rail_segment(b, "MG1_RailW", (-1100.0, 0.0), (-190.0, 0.0))
    add_mine_rail_segment(b, "MG1_RailE", (+190.0, 0.0), (+1100.0, 0.0))
    add_mine_rail_segment(b, "MG1_RailN", (0.0, -800.0), (0.0, -190.0))

    # South raised multi-plank timber inspection & ore-loading walkway (Z=+180, y in [+480..+775], x in [-420..+460])
    deck_z = 180.0
    # Longitudinal heavy rim joists under deck
    for jy in (+502.0, +628.0, +754.0):
        b.plank(f"MG1_DeckJoist_{int(jy)}", (+20.0, jy, deck_z - 16.0), (888.0, 18.0, 22.0), mat="DarkWood", wear=0.08, endgrain=True)
    # 22 individual transverse beveled oak deck planks!
    for di in range(22):
        dx = -400.0 + di * 40.0
        b.plank(f"MG1_DeckPlank_{di}", (dx, +628.0, deck_z - 3.0), (37.5, 294.0, 6.0), mat="Oak" if (di % 2 == 0) else "OiledOak", wear=0.07, endgrain=True)
    # Vertical support posts on stone plinths + knee braces + balustrade posts
    for sx in (-395.0, -135.0, +135.0, +435.0):
        b.block(f"MG1_DeckPlinth_{int(sx+500)}", (sx, +502.0, 12.0), (36.0, 36.0, 24.0), mat="CutStone", bevel_cm=1.0, segments=2)
        b.plank(f"MG1_DeckPost_{int(sx+500)}", (sx, +502.0, deck_z * 0.5 + 8.0), (22.0, 22.0, deck_z - 16.0), mat="DarkWood", wear=0.08, endgrain=True)
        b.beam(f"MG1_DeckBrace_{int(sx+500)}", (sx, +502.0, deck_z - 72.0), (sx, +564.0, deck_z - 18.0), 14.0, 14.0, mat="Oak", wear=0.05, endgrain=True)
        b.plank(f"MG1_RailPost_{int(sx+500)}", (sx, +496.0, deck_z + 52.0), (14.0, 14.0, 104.0), mat="DarkWood", wear=0.06, endgrain=True)
    # Continuous walkway guardrails (West section -415..+145 clear of ore chute opening at +145..+335!) + toe-board
    b.plank("MG1_WalkTopR", (-135.0, +496.0, deck_z + 98.0), (566.0, 11.0, 9.0), mat="OiledOak", wear=0.06, endgrain=True)
    b.plank("MG1_WalkMidR", (-135.0, +496.0, deck_z + 54.0), (566.0, 8.0, 8.0), mat="Oak", wear=0.05, endgrain=True)
    b.plank("MG1_WalkToe",  (-135.0, +496.0, deck_z + 8.0),  (566.0, 5.0, 14.0), mat="DarkWood", wear=0.05, endgrain=True)
    # East guardrail stub +335..+445
    b.plank("MG1_WalkTopE", (+390.0, +496.0, deck_z + 98.0), (110.0, 11.0, 9.0), mat="OiledOak", wear=0.06, endgrain=True)
    b.plank("MG1_WalkMidE", (+390.0, +496.0, deck_z + 54.0), (110.0, 8.0, 8.0), mat="Oak", wear=0.05, endgrain=True)
    b.plank("MG1_RailPostE2", (+340.0, +496.0, deck_z + 52.0), (14.0, 14.0, 104.0), mat="DarkWood", wear=0.06, endgrain=True)

    # Enclosed stringer 9-step oak staircase at West end (-420 -> -672, y=+610) with posted sloped handrail!
    for sy in (+522.0, +698.0):
        b.beam(f"MG1_StairStr_{int(sy)}", (-680.0, sy, 6.0), (-418.0, sy, deck_z - 8.0), 12.0, 26.0, mat="DarkWood", wear=0.06, endgrain=True)
    for st in range(9):
        sz = deck_z - (st + 1) * 20.0
        sx = -420.0 - (st + 0.5) * 28.0
        b.plank(f"MG1_StepTread_{st}", (sx, +610.0, sz + 17.5), (30.0, 172.0, 5.0), mat="Oak", wear=0.06, endgrain=True)
        b.plank(f"MG1_StepRiser_{st}", (sx + 13.0, +610.0, sz + 8.0), (4.0, 168.0, 16.0), mat="DarkWood", wear=0.05, endgrain=True)
    # Sloped outer staircase handrail supported on 3 vertical posts!
    b.plank("MG1_StairPostBot", (-668.0, +522.0, 54.0), (12.0, 12.0, 108.0), mat="DarkWood", wear=0.05, endgrain=True)
    b.plank("MG1_StairPostMid", (-544.0, +522.0, 142.0), (12.0, 12.0, 108.0), mat="DarkWood", wear=0.05, endgrain=True)
    b.beam("MG1_StairRail", (-672.0, +522.0, 102.0), (-412.0, +522.0, deck_z + 98.0), 10.0, 9.0, mat="OiledOak", wear=0.05, endgrain=True)

    # Authentic A-frame braced timber-and-iron ore loading hopper chute (+240, +380) sloping DOWN from +Y deck to -Y spill!
    for sx in (+162.0, +318.0):
        b.plank(f"MG1_ChuteLeg_{int(sx)}", (sx, +320.0, 54.0), (18.0, 18.0, 108.0), mat="DarkWood", wear=0.08, endgrain=True)
        b.block(f"MG1_ChuteFoot_{int(sx)}", (sx, +320.0, 10.0), (28.0, 28.0, 20.0), mat="CutStone", bevel_cm=0.9, segments=2)
    b.plank("MG1_ChuteCross", (+240.0, +320.0, 76.0), (176.0, 16.0, 16.0), mat="DarkWood", wear=0.06, endgrain=True)
    # +28 deg X-rotation tilts +Y UP (Z=186 at deck edge y=+510) and -Y DOWN (Z=42 at discharge mouth y=+235)!
    b.push_xform((+240.0, +378.0, 118.0), (+28.0, 0.0, 0.0))
    for ci in range(4):
        b.plank(f"MG1_ChuteBed_{ci}", (-54.0 + ci * 36.0, 0.0, 0.0), (34.0, 315.0, 7.5), mat="DarkWood", wear=0.08, endgrain=True)
    for sgn in (-1.0, 1.0):
        b.plank(f"MG1_ChuteSide_{int(sgn+2)}", (sgn * 74.0, 0.0, 28.0), (9.0, 315.0, 56.0), mat="Oak", wear=0.08, endgrain=True)
        b.block(f"MG1_ChuteLipIron_{int(sgn+2)}", (sgn * 74.0, 0.0, 56.0), (10.5, 315.0, 4.5), mat="ScaleIron", bevel_cm=0.2, segments=1)
    # Iron guillotine discharge gate & side iron operating lever at lower -Y discharge mouth!
    b.block("MG1_ChuteGate", (0.0, -135.0, 38.0), (144.0, 4.5, 42.0), mat="ScaleIron", bevel_cm=0.25, segments=1)
    b.beam("MG1_ChuteLever", (+82.0, -132.0, 42.0), (+106.0, -132.0, 96.0), 4.2, 4.2, mat="Iron", wear=0.02, endgrain=False)
    b.pop_xform()
    add_boulder(b, "MG1_OreSpill1", (+240.0, +218.0, 26.0), (94.0, 74.0, 38.0), mat="CavOre", seed_off=8.1, subdiv=3)
    add_boulder(b, "MG1_OreSpill2", (+184.0, +264.0, 18.0), (54.0, 48.0, 28.0), mat="CavOre", seed_off=9.4, subdiv=3)

    # Exposed faceted iron/coal ore veins in North rock alcoves
    add_boulder(b, "MG1_VeinNW", (-620.0, -732.0, 145.0), (142.0, 68.0, 118.0), mat="CavOre", seed_off=3.2, subdiv=3)
    add_boulder(b, "MG1_VeinNE", (+610.0, -732.0, 150.0), (152.0, 72.0, 126.0), mat="CavOre", seed_off=4.8, subdiv=3)

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


def build_mg_ore_hoist_shaft(out_dir: Path):
    """SM_CAV_MG_OreHoistShaft: Theme 1 Room 2/3 (24x20 m, 7.8 m tall) — Two-Tier Vertical Hoist Shaft Cavern.
    Features riveted 24-bar iron ore cage, 8-spoke sheave wheel, 2F catwalk winch station, multi-plank
    2F perimeter catwalks & cross-bridge, and twin enclosed stringer staircases."""
    b = pg.AssetBuilder("SM_CAV_MG_OreHoistShaft", seed=7222, ground_mud_cm=75.0)
    add_cavern_room_shell(b, "MG2", 2400.0, 2000.0, 780.0, doors=("W", "E"), wall_thick=120.0)

    add_mine_rail_segment(b, "MG2_Rails", (-1200.0, 0.0), (+1200.0, 0.0))

    # Central heavy timber hoist tower on stepped stone pedestals
    tx, ty = 248.0, 248.0
    for ix, sx in enumerate((-1.0, 1.0)):
        for iy, sy in enumerate((-1.0, 1.0)):
            b.block(f"MG2_BaseLo_{ix}_{iy}", (sx * tx, sy * ty, 16.0), (72.0, 72.0, 32.0), mat="Masonry", bevel_cm=1.4, segments=2)
            b.block(f"MG2_BaseHi_{ix}_{iy}", (sx * tx, sy * ty, 40.0), (56.0, 56.0, 18.0), mat="CutStone", bevel_cm=1.2, segments=2)
            b.plank(f"MG2_TPost_{ix}_{iy}", (sx * tx, sy * ty, 404.0), (34.0, 34.0, 712.0), mat="DarkWood", wear=0.14, endgrain=True)
            add_lantern_hook(b, f"MG2_TLamp_{ix}_{iy}", (sx * (tx + 17.0), sy * (ty + 17.0), 252.0), dir_xy=(sx * 0.707, sy * 0.707), arm_len=28.0)

    for tz in (378.0, 558.0, 708.0):
        for sgn in (-1.0, 1.0):
            b.plank(f"MG2_TBeamX_{int(tz)}_{int(sgn+2)}", (0.0, sgn * ty, tz), (tx * 2.0 + 48.0, 26.0, 28.0), mat="DarkWood", wear=0.10, endgrain=True)
            b.plank(f"MG2_TBeamY_{int(tz)}_{int(sgn+2)}", (sgn * tx, 0.0, tz), (26.0, ty * 2.0 + 48.0, 28.0), mat="DarkWood", wear=0.10, endgrain=True)
    # Upper diagonal X-bracing on tower top bay (Z=558..708)
    for sgn in (-1.0, 1.0):
        b.beam(f"MG2_TXA_{int(sgn+2)}", (-tx, sgn * ty, 562.0), (+tx, sgn * ty, 704.0), 15.0, 15.0, mat="Oak", wear=0.06, endgrain=True)
        b.beam(f"MG2_TXB_{int(sgn+2)}", (+tx, sgn * ty, 562.0), (-tx, sgn * ty, 704.0), 15.0, 15.0, mat="Oak", wear=0.06, endgrain=True)

    # Detailed suspended riveted iron-barred ore hoist cage (bottom at Z=305 cm -> players run freely below!)
    cage_z = 305.0
    # Planked oak cage floor + riveted steel perimeter chassis + heaped dark ore inside cage!
    for ci in range(5):
        b.plank(f"MG2_CageFloor_{ci}", (0.0, -88.0 + ci * 44.0, cage_z + 4.0), (218.0, 41.0, 8.0), mat="DarkWood", wear=0.08, endgrain=True)
    for sgn in (-1.0, 1.0):
        b.block(f"MG2_CageSillX_{int(sgn+2)}", (0.0, sgn * 110.0, cage_z + 4.0), (226.0, 8.0, 14.0), mat="ScaleIron", bevel_cm=0.3, segments=1)
        b.block(f"MG2_CageSillY_{int(sgn+2)}", (sgn * 110.0, 0.0, cage_z + 4.0), (8.0, 226.0, 14.0), mat="ScaleIron", bevel_cm=0.3, segments=1)
        b.block(f"MG2_CageTopX_{int(sgn+2)}", (0.0, sgn * 110.0, cage_z + 206.0), (226.0, 8.0, 12.0), mat="ScaleIron", bevel_cm=0.3, segments=1)
        b.block(f"MG2_CageTopY_{int(sgn+2)}", (sgn * 110.0, 0.0, cage_z + 206.0), (8.0, 226.0, 12.0), mat="ScaleIron", bevel_cm=0.3, segments=1)
    # 4 corner iron angles + 20 forged iron vertical & mid cage bars!
    for sx in (-108.0, +108.0):
        for sy in (-108.0, +108.0):
            b.block(f"MG2_CageCol_{int(sx+120)}_{int(sy+120)}", (sx, sy, cage_z + 105.0), (9.0, 9.0, 206.0), mat="ScaleIron", bevel_cm=0.2, segments=1)
    for bi in (-68.0, -24.0, +24.0, +68.0):
        for sgn in (-1.0, 1.0):
            b.block(f"MG2_CageBarY_{int(bi+80)}_{int(sgn+2)}", (bi, sgn * 108.0, cage_z + 105.0), (3.8, 3.8, 198.0), mat="Iron", bevel_cm=0.1, segments=1)
            b.block(f"MG2_CageBarX_{int(bi+80)}_{int(sgn+2)}", (sgn * 108.0, bi, cage_z + 105.0), (3.8, 3.8, 198.0), mat="Iron", bevel_cm=0.1, segments=1)
    for sgn in (-1.0, 1.0):
        b.block(f"MG2_CageMidX_{int(sgn+2)}", (0.0, sgn * 108.0, cage_z + 104.0), (220.0, 5.0, 6.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
        b.block(f"MG2_CageMidY_{int(sgn+2)}", (sgn * 108.0, 0.0, cage_z + 104.0), (5.0, 220.0, 6.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
    # Arched forged iron lifting bail + forged shackle ring + loaded ore rocks inside cage!
    b.beam("MG2_BailL", (-108.0, 0.0, cage_z + 208.0), (0.0, 0.0, cage_z + 258.0), 7.5, 9.5, mat="ScaleIron", wear=0.02, endgrain=False)
    b.beam("MG2_BailR", (+108.0, 0.0, cage_z + 208.0), (0.0, 0.0, cage_z + 258.0), 7.5, 9.5, mat="ScaleIron", wear=0.02, endgrain=False)
    b.ring_torus("MG2_Shackle", (0.0, 0.0, cage_z + 266.0), 11.0, 2.8, mat="Steel", axis="Y", major_segs=16, minor_segs=8)
    add_boulder(b, "MG2_CageOre1", (-28.0, -14.0, cage_z + 36.0), (54.0, 44.0, 32.0), mat="CavOre", seed_off=2.1, subdiv=3)
    add_boulder(b, "MG2_CageOre2", (+34.0, +18.0, cage_z + 32.0), (46.0, 40.0, 28.0), mat="CavOre", seed_off=4.5, subdiv=3)

    # Overhead spoked sheave bull-wheel + braided hoist cable routed cleanly to a 2F North catwalk winch!
    b.plank("MG2_WheelBeam", (0.0, 0.0, 718.0), (tx * 2.0, 30.0, 32.0), mat="Oak", wear=0.08, endgrain=True)
    add_spoked_wheel(b, "MG2_TopWheel", (0.0, 0.0, 678.0), radius_cm=76.0, width_cm=16.0, axis="X", n_spokes=8)
    b.rope_braid("MG2_HoistDrop", [(0.0, 0.0, cage_z + 272.0), (0.0, 0.0, 678.0)], radius_cm=3.2, mat="Rope")
    b.rope_braid("MG2_HoistRun",  [(0.0, -74.0, 678.0), (0.0, -820.0, 412.0)], radius_cm=2.8, mat="Rope")

    # 2F Perimeter Multi-Plank Timber Catwalks (North & South, Z=+280 cm, width 280 cm!)
    cat_z = 280.0
    for sgn, sname in ((-1.0, "N"), (1.0, "S")):
        cy = sgn * 840.0
        for jy in (sgn * 718.0, sgn * 840.0, sgn * 962.0):
            b.plank(f"MG2_CatJoist_{sname}_{int(abs(jy))}", (0.0, jy, cat_z - 16.0), (1688.0, 18.0, 22.0), mat="DarkWood", wear=0.08, endgrain=True)
        for di in range(36):
            dx = -816.0 + di * 46.6
            b.plank(f"MG2_CatPlank_{sname}_{di}", (dx, cy, cat_z - 3.0), (44.0, 282.0, 6.0), mat="Oak" if (di % 2 == 0) else "OiledOak", wear=0.07, endgrain=True)
        for px in (-780.0, -390.0, 0.0, +390.0, +780.0):
            b.block(f"MG2_CatPlinth_{sname}_{int(px+900)}", (px, sgn * 720.0, 12.0), (38.0, 38.0, 24.0), mat="CutStone", bevel_cm=1.0, segments=2)
            b.plank(f"MG2_CatPost_{sname}_{int(px+900)}", (px, sgn * 720.0, cat_z * 0.5 + 8.0), (24.0, 24.0, cat_z - 16.0), mat="DarkWood", wear=0.08, endgrain=True)
            b.beam(f"MG2_CatBrace_{sname}_{int(px+900)}", (px, sgn * 720.0, cat_z - 84.0), (px, sgn * 792.0, cat_z - 18.0), 15.0, 15.0, mat="Oak", wear=0.05, endgrain=True)

    # 2F North catwalk geared winch drum assembly anchored at (0, -840, 280) pulling the cage cable!
    add_hand_winch_assembly(b, "MG2_CatWinch", (0.0, -845.0, cat_z), yaw_deg=90.0, drum_w=96.0)

    # Multi-plank Cross-Bridge connecting North and South 2F Catwalks at x=+520
    for jx in (+416.0, +520.0, +624.0):
        b.plank(f"MG2_BrJoist_{int(jx)}", (jx, 0.0, cat_z - 16.0), (18.0, 1430.0, 22.0), mat="DarkWood", wear=0.08, endgrain=True)
    for bi in range(30):
        by = -682.0 + bi * 47.0
        b.plank(f"MG2_BrPlank_{bi}", (+520.0, by, cat_z - 3.0), (242.0, 44.5, 6.0), mat="Oak" if (bi % 2 == 0) else "OiledOak", wear=0.07, endgrain=True)
    for by in (-460.0, +460.0):
        b.block(f"MG2_BrPlinth_{int(by+500)}", (+520.0, by, 12.0), (38.0, 38.0, 24.0), mat="CutStone", bevel_cm=1.0, segments=2)
        b.plank(f"MG2_BrPost_{int(by+500)}", (+520.0, by, cat_z * 0.5 + 8.0), (24.0, 24.0, cat_z - 16.0), mat="DarkWood", wear=0.08, endgrain=True)

    # Twin walkable 14-step enclosed stringer staircases on West side (North & South flanks, Z=0 -> +280!)
    for sgn, sname in ((-1.0, "N"), (1.0, "S")):
        sy = sgn * 820.0
        for edge in (-96.0, +96.0):
            b.beam(f"MG2_Str_{sname}_{int(edge+100)}", (-1180.0, sy + edge, 6.0), (-838.0, sy + edge, cat_z - 8.0), 12.0, 26.0, mat="DarkWood", wear=0.06, endgrain=True)
        for st in range(14):
            sz = cat_z - (st + 1) * 20.0
            sx = -840.0 - (st + 0.5) * 24.0
            b.plank(f"MG2_Tread_{sname}_{st}", (sx, sy, sz + 17.5), (26.0, 198.0, 5.0), mat="Oak", wear=0.06, endgrain=True)
            b.plank(f"MG2_Riser_{sname}_{st}", (sx + 11.5, sy, sz + 8.0), (4.0, 194.0, 16.0), mat="DarkWood", wear=0.05, endgrain=True)
        # Inner stair handrail with vertical posts
        ry = sy - sgn * 96.0
        b.plank(f"MG2_StPostBot_{sname}", (-1166.0, ry, 54.0), (12.0, 12.0, 108.0), mat="DarkWood", wear=0.05, endgrain=True)
        b.plank(f"MG2_StPostMid_{sname}", (-1004.0, ry, 192.0), (12.0, 12.0, 108.0), mat="DarkWood", wear=0.05, endgrain=True)
        b.beam(f"MG2_StRail_{sname}", (-1170.0, ry, 102.0), (-836.0, ry, cat_z + 98.0), 10.0, 9.0, mat="OiledOak", wear=0.05, endgrain=True)

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


def build_hoist_guardrail(out_dir: Path):
    """SM_CAV_HoistGuardrail: Upgraded beveled 2F catwalk & cross-bridge guardrails with toe-board & bolted brackets.
    Preserves exact coordinates & Traversal.GuardrailDrop vault/drop contract."""
    b = pg.AssetBuilder("SM_CAV_HoistGuardrail", seed=7223, ground_mud_cm=0.0)
    cat_z = 280.0
    rail_h = 104.0

    def rail_run(tag, p0, p1):
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(dx, dy)
        yaw = math.degrees(math.atan2(dy, dx))
        mx, my = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
        b.push_xform((mx, my, cat_z), (0.0, 0.0, yaw))
        b.plank(f"{tag}_Top", (0.0, 0.0, rail_h), (L, 12.0, 9.0), mat="OiledOak", wear=0.06, endgrain=True)
        b.plank(f"{tag}_Mid", (0.0, 0.0, rail_h * 0.54), (L, 8.0, 8.0), mat="Oak", wear=0.05, endgrain=True)
        b.plank(f"{tag}_Toe", (0.0, 0.0, 8.0), (L, 4.8, 14.0), mat="DarkWood", wear=0.05, endgrain=True)
        n_posts = max(2, int(round(L / 210.0)) + 1)
        for i in range(n_posts):
            px = -L * 0.5 + i * (L / max(1, n_posts - 1))
            b.plank(f"{tag}_P_{i}", (px, 0.0, rail_h * 0.5), (12.0, 12.0, rail_h), mat="DarkWood", wear=0.05, endgrain=True)
            b.block(f"{tag}_Brk_{i}", (px, 0.0, 5.0), (14.2, 14.2, 10.0), mat="ScaleIron", bevel_cm=0.2, segments=1)
        b.pop_xform()

    for sgn, s in ((-1.0, "N"), (1.0, "S")):
        ry = sgn * 706.0
        rail_run(f"GR_{s}W", (-830.0, ry), (+400.0, ry))
        rail_run(f"GR_{s}E", (+640.0, ry), (+830.0, ry))
    rail_run("GR_BrW", (+406.0, -700.0), (+406.0, +700.0))
    rail_run("GR_BrE", (+634.0, -700.0), (+634.0, +700.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.6))


def build_mg_collapsed_smelt_bay(out_dir: Path):
    """SM_CAV_MG_CollapsedSmeltBay: Theme 1 Room 3/3 (26x18 m) — Underground Masonry Smelting Foundry & Cave-In.
    Twin kilns COMPLETELY REBUILT: stepped HearthStone hearth plinths, tapered FiredBrick/Masonry shafts bound
    with 3 riveted ScaleIron tension hoops, true recessed 9-voussoir arched fireboxes with iron grates & live
    coals inside, tapered conical riveted ScaleIron fume hoods & banded cylindrical flues (ZERO square boxes!)."""
    b = pg.AssetBuilder("SM_CAV_MG_CollapsedSmeltBay", seed=7224, ground_mud_cm=75.0)
    add_cavern_room_shell(b, "MG3", 2600.0, 1800.0, 640.0, doors=("W", "E"), wall_thick=120.0)

    add_mine_rail_segment(b, "MG3_RailW", (-1300.0, 0.0), (-205.0, 0.0))
    add_mine_rail_segment(b, "MG3_RailE", (+205.0, 0.0), (+1300.0, 0.0))
    add_rail_turntable(b, "MG3_TT", (0.0, 0.0), radius=196.0)

    # 3 massive roof-shoring bents cleanly flanking & centered BETWEEN twin furnaces (-880, 0, +880) -> ZERO blocked fireboxes!
    for bi, bx in enumerate((-880.0, 0.0, +880.0)):
        add_timber_bent(b, f"MG3_Bent_{bi}", bx, clear_w=920.0, clear_h=515.0, post_sz=34.0, with_plinth=True, with_center_hook=(bi in (0, 2)))
    add_round_lagging_poles(b, "MG3_Lag", -890.0, +890.0, [-340, -200, -60, +60, +200, +340], 556.0, radius_cm=9.8)

    # Twin AAA Subterranean Masonry & FiredBrick Ore-Smelting Blast Furnaces along North wall (-Y)!
    for ki, kx in enumerate((-520.0, +460.0)):
        b.push_xform((kx, -700.0, 0.0), (0.0, 0.0, 0.0))
        # 1. Stepped HearthStone & CutStone foundation pad + front projecting ash/slag hearth apron
        b.block(f"K{ki}_PadBase", (0.0, +28.0, 12.0), (390.0, 326.0, 24.0), mat="HearthStone", bevel_cm=1.6, segments=2)
        b.block(f"K{ki}_AshCurb", (0.0, +168.0, 26.0), (220.0, 56.0, 22.0), mat="CutStone", bevel_cm=1.3, segments=2)

        # 2. Lower furnace masonry piers framing a REAL recessed vaulted firebox cavity (X in [-72..+72], Y in [-20..+120], Z in [24..156])!
        b.block(f"K{ki}_PierL", (-118.0, 0.0, 106.0), (104.0, 236.0, 166.0), mat="Masonry", bevel_cm=1.8, segments=2)
        b.block(f"K{ki}_PierR", (+118.0, 0.0, 106.0), (104.0, 236.0, 166.0), mat="Masonry", bevel_cm=1.8, segments=2)
        b.block(f"K{ki}_BackWall", (0.0, -72.0, 106.0), (144.0, 92.0, 166.0), mat="FiredBrick", bevel_cm=1.2, segments=1)
        # Inner soot-darkened FiredBrick firebox cheek liners
        for sgn in (-1.0, 1.0):
            b.block(f"K{ki}_Cheek_{int(sgn+2)}", (sgn * 66.0, +42.0, 90.0), (16.0, 148.0, 134.0), mat="FiredBrick", bevel_cm=0.8, segments=1)
        # True 9-voussoir arched FiredBrick firebox mouth facing +Y!
        for vi in range(9):
            frac = (vi + 0.5) / 9.0
            ang = math.pi * (1.0 - frac)
            vx = 72.0 * math.cos(ang)
            vz = 112.0 + 48.0 * math.sin(ang)
            pitch_v = math.degrees(math.atan2(48.0 * math.cos(ang), -72.0 * math.sin(ang)))
            b.block(f"K{ki}_ArchV_{vi}", (vx, +116.0, vz), (26.0, 28.0, 22.0), mat="CutStone" if (vi == 4) else "FiredBrick", rot_deg=(0.0, -pitch_v, 0.0), bevel_cm=0.9, segments=2)

        # Forged-iron grate bars, charred fuel logs & sculpted glowing Ember coal bed tucked INSIDE real recessed firebox!
        b.block(f"K{ki}_FireDeck", (0.0, +42.0, 32.0), (124.0, 136.0, 16.0), mat="HearthStone", bevel_cm=0.8, segments=1)
        for gi in range(7):
            gx = -48.0 + gi * 16.0
            b.block(f"K{ki}_Grate_{gi}", (gx, +112.0, 62.0), (3.4, 3.4, 46.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
        b.block(f"K{ki}_GrateBar", (0.0, +112.0, 74.0), (124.0, 5.0, 5.0), mat="ScaleIron", bevel_cm=0.2, segments=1)
        add_boulder(b, f"K{ki}_CoalBed", (0.0, +52.0, 52.0), (54.0, 52.0, 20.0), mat="Ember", seed_off=ki * 3.7 + 1.1, subdiv=3)
        for li in range(3):
            b.lathe(f"K{ki}_CharLog_{li}", (-24.0 + li * 24.0, +60.0, 58.0), [(-36.0, 5.5), (+36.0, 5.0)], mat="DarkWood", axis="Y", rot_deg=(0, 0, (li - 1) * 18.0), sides=8)

        # 3. Upper tapered FiredBrick & Masonry furnace stack (Z=186..362) + corbeled CutStone cornice
        b.block(f"K{ki}_MidShaft", (0.0, -4.0, 232.0), (324.0, 224.0, 92.0), mat="FiredBrick", bevel_cm=2.0, segments=2)
        b.block(f"K{ki}_UpperShaft", (0.0, -8.0, 316.0), (290.0, 202.0, 82.0), mat="Masonry", bevel_cm=1.8, segments=2)
        b.block(f"K{ki}_Cornice", (0.0, -8.0, 366.0), (318.0, 228.0, 26.0), mat="CutStone", bevel_cm=1.6, segments=2)

        # 4. Three horizontal riveted ScaleIron structural tension hoops + vertical corner angle irons + bolts!
        for hi, (hz, hw_x, hw_y) in enumerate(((186.0, 344.0, 240.0), (268.0, 330.0, 230.0), (344.0, 298.0, 208.0))):
            b.block(f"K{ki}_HoopF_{hi}", (0.0, +hw_y * 0.5 - 2.0, hz), (hw_x + 6.0, 5.5, 11.0), mat="ScaleIron", bevel_cm=0.25, segments=1)
            b.block(f"K{ki}_HoopB_{hi}", (0.0, -hw_y * 0.5 - 2.0, hz), (hw_x + 6.0, 5.5, 11.0), mat="ScaleIron", bevel_cm=0.25, segments=1)
            for sgn in (-1.0, 1.0):
                b.block(f"K{ki}_HoopS_{hi}_{int(sgn+2)}", (sgn * (hw_x * 0.5 + 1.0), -2.0, hz), (5.5, hw_y + 4.0, 11.0), mat="ScaleIron", bevel_cm=0.25, segments=1)
                b.bolt((sgn * (hw_x * 0.32), +hw_y * 0.5 + 1.5, hz), axis="Y", radius_cm=1.6, height_cm=1.1, mat="Iron")
        # Side forged-iron draft damper lever & tuyere blast pipe nozzle
        b.lathe(f"K{ki}_TuyerePipe", (+172.0, +16.0, 96.0), [(-22.0, 11.0), (+24.0, 9.5)], mat="ScaleIron", axis="X", sides=14)
        b.beam(f"K{ki}_DamperRod", (-168.0, +42.0, 120.0), (-196.0, +42.0, 198.0), 4.2, 4.2, mat="Iron", wear=0.02, endgrain=False)

        # 5. Tapered conical riveted ScaleIron fume hood + banded cylindrical flue rising seamlessly into vaulted ceiling!
        b.lathe(
            f"K{ki}_ConicalHood", (0.0, -14.0, 376.0),
            [(0.0, 112.0), (14.0, 110.0), (72.0, 62.0), (88.0, 54.0), (268.0, 52.0), (280.0, 56.0)],
            mat="ScaleIron", axis="Z", sides=20,
        )
        for fz, fr in ((458.0, 58.0), (545.0, 56.0), (618.0, 56.0)):
            b.lathe(f"K{ki}_FlueBand_{int(fz)}", (0.0, -14.0, fz), [(0.0, fr), (8.0, fr), (8.0, fr - 4.0), (0.0, fr - 4.0)], mat="Iron", axis="Z", sides=20)
        b.pop_xform()

    # South flank (+Y): multi-scale jagged collapsed limestone & ore cave-in bank + splintered pegged oak beam
    for bi, (bx, by, bz, rx, ry, rz, mat) in enumerate([
        (-520, +695, 88, 220, 175, 138, "CavRock"),
        (-280, +735, 68, 178, 142, 108, "CliffRock"),
        (+480, +685, 95, 240, 185, 148, "CavRock"),
        (+220, +742, 56, 158, 126,  88, "CavOre"),
        (+760, +718, 72, 168, 135, 112, "CavBedrock"),
    ]):
        add_boulder(b, f"MG3_Collapse_{bi}", (bx, by, bz), (rx, ry, rz), mat=mat, seed_off=bi * 2.3, subdiv=3)
    b.plank("MG3_FallenBeam", (-340.0, +605.0, 118.0), (425.0, 32.0, 32.0), mat="DarkWood", rot_deg=(12.0, 24.0, -18.0), wear=0.20, endgrain=True)

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


# =============================================================================
# 4) AAA VILLAGE-CRAFT MINE PROPS (MineCart & Forged-Iron BrazierStand)
# =============================================================================
def build_mine_cart(out_dir: Path):
    """SM_CAV_MineCart: High-detail multi-plank oak & riveted ScaleIron ore cart with flanged 6-spoke steel rail wheels."""
    b = pg.AssetBuilder("SM_CAV_MineCart", seed=7230, ground_mud_cm=38.0)

    # Twin heavy oak longitudinal chassis beams + cross bolsters + iron bumper plates + coupling ring
    for sy in (-32.0, +32.0):
        b.plank(f"MC_LongBeam_{int(sy+40)}", (0.0, sy, 26.0), (164.0, 12.0, 12.0), mat="DarkWood", wear=0.08, endgrain=True)
    for sx in (-66.0, 0.0, +66.0):
        b.plank(f"MC_CrossBeam_{int(sx+70)}", (sx, 0.0, 28.0), (14.0, 88.0, 10.0), mat="DarkWood", wear=0.06, endgrain=True)
    for sgn in (-1.0, 1.0):
        b.block(f"MC_Bumper_{int(sgn+2)}", (sgn * 83.0, 0.0, 26.0), (4.0, 84.0, 12.0), mat="ScaleIron", bevel_cm=0.25, segments=1)
        b.ring_torus(f"MC_Coupler_{int(sgn+2)}", (sgn * 88.0, 0.0, 26.0), 5.8, 1.3, mat="Iron", axis="Z", major_segs=14, minor_segs=6)

    # 2 steel axles in bolted ScaleIron pillow-blocks + 4 flanged 6-spoke steel rail wheels (radius=19 cm -> bottom Z=0.0!)
    for ax in (-46.0, +46.0):
        b.lathe(f"MC_Axle_{int(ax+50)}", (ax, 0.0, 19.0), [(-56.0, 3.6), (+56.0, 3.6)], mat="Steel", axis="Y", sides=12)
        for sy in (-32.0, +32.0):
            b.block(f"MC_Pillow_{int(ax+50)}_{int(sy+40)}", (ax, sy, 19.0), (14.0, 11.0, 10.0), mat="ScaleIron", bevel_cm=0.25, segments=1)
        for wy in (-48.0, +48.0):
            sgn_w = -1.0 if wy < 0 else 1.0
            # Flanged wheel rim (inner rail flange 21.5 cm, tread 19.0 cm)
            b.lathe(
                f"MC_WheelRim_{int(ax+50)}_{int(wy+50)}", (ax, wy, 19.0),
                [
                    (-3.8 * sgn_w, 21.5), (-2.2 * sgn_w, 21.5), (-2.0 * sgn_w, 19.0),
                    (+3.4 * sgn_w, 19.0), (+3.4 * sgn_w, 14.5), (-3.8 * sgn_w, 14.5),
                ],
                mat="Steel", axis="Y", sides=20,
            )
            b.lathe(f"MC_WheelHub_{int(ax+50)}_{int(wy+50)}", (ax, wy, 19.0), [(-4.8, 6.2), (+4.8, 6.2)], mat="ScaleIron", axis="Y", sides=12)
            for si in range(6):
                ang = si * math.tau / 6.0
                b.beam(
                    f"MC_Spoke_{int(ax+50)}_{int(wy+50)}_{si}",
                    (ax + 5.0 * math.cos(ang), wy, 19.0 + 5.0 * math.sin(ang)),
                    (ax + 15.2 * math.cos(ang), wy, 19.0 + 15.2 * math.sin(ang)),
                    2.6, 2.6, mat="ScaleIron", wear=0.01, endgrain=False,
                )

    # Multi-plank flared oak ore hopper (4 beveled planks per side + 3 per end + vertical iron ribs + 24 bolts!)
    for bi in range(4):
        b.plank(f"MC_Floor_{bi}", (0.0, -33.0 + bi * 22.0, 35.0), (154.0, 20.5, 5.5), mat="DarkWood", wear=0.06, endgrain=True)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        for pi in range(4):
            pz = 44.5 + pi * 15.6
            py = sgn * (44.0 + pi * 2.5)
            b.plank(f"MC_SideP_{side}_{pi}", (0.0, py, pz), (160.0 + pi * 2.2, 5.6, 14.4), mat="Oak" if (pi % 2 == 0) else "OiledOak", rot_deg=(sgn * -9.0, 0.0, 0.0), wear=0.09, endgrain=True)
        # Heavy top forged iron rim bar + 3 vertical reinforcing side straps with bolts
        b.block(f"MC_Rim_{side}", (0.0, sgn * 53.5, 99.0), (168.0, 8.0, 4.8), mat="ScaleIron", bevel_cm=0.2, segments=1)
        for rx in (-68.0, 0.0, +68.0):
            b.block(f"MC_Strap_{side}_{int(rx+70)}", (rx, sgn * 50.5, 68.0), (6.5, 2.6, 62.0), mat="ScaleIron", rot_deg=(sgn * -9.0, 0.0, 0.0), bevel_cm=0.15, segments=1)
            for bz in (46.0, 76.0, 92.0):
                b.bolt((rx, sgn * (48.0 + (bz - 44.0) * 0.16 + 2.2), bz), axis="Y", radius_cm=1.1, height_cm=0.8, mat="Iron")
    for end_s, sgn in (("F", -1.0), ("B", 1.0)):
        for pi in range(4):
            pz = 44.5 + pi * 15.6
            px = sgn * (76.0 + pi * 2.2)
            b.plank(f"MC_EndP_{end_s}_{pi}", (px, 0.0, pz), (5.6, 86.0 + pi * 4.8, 14.4), mat="Oak", rot_deg=(0.0, sgn * 8.0, 0.0), wear=0.09, endgrain=True)
        b.block(f"MC_EndBand_{end_s}", (sgn * 82.0, 0.0, 70.0), (2.8, 96.0, 7.5), mat="ScaleIron", bevel_cm=0.15, segments=1)
        b.block(f"MC_EndRim_{end_s}", (sgn * 83.5, 0.0, 99.0), (8.0, 108.0, 4.8), mat="ScaleIron", bevel_cm=0.2, segments=1)
    # Rear forged-iron tubular push handle bar (+X end)
    b.tube("MC_PushHandle", [(+84.0, -38.0, 94.0), (+98.0, -36.0, 102.0), (+98.0, +36.0, 102.0), (+84.0, +38.0, 94.0)], radius_cm=2.0, mat="Iron", sides=10)

    # Sculpted jagged dark iron/coal ore load heaped naturally inside hopper
    add_boulder(b, "MC_Ore1", (-24.0, -6.0, 86.0), (48.0, 36.0, 26.0), mat="CavOre", seed_off=1.3, subdiv=3)
    add_boulder(b, "MC_Ore2", (+26.0, +8.0, 90.0), (44.0, 34.0, 28.0), mat="CavOre", seed_off=2.7, subdiv=3)
    add_boulder(b, "MC_Ore3", (  2.0, -4.0, 98.0), (32.0, 28.0, 22.0), mat="CavOre", seed_off=4.1, subdiv=3)

    b.add_collider((0.0, 0.0, 54.0), (174.0, 112.0, 108.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


def build_brazier_stand(out_dir: Path):
    """SM_CAV_BrazierStand: Forged medieval wrought-iron S-scroll tripod & 12-rib open fire basket cage with coals."""
    b = pg.AssetBuilder("SM_CAV_BrazierStand", seed=7231, ground_mud_cm=32.0)

    # 3 sweeping forged S-scroll wrought-iron legs ending in grounded forged feet at Z=0.0
    for i in range(3):
        ang = math.radians(i * 120.0)
        ca, sa = math.cos(ang), math.sin(ang)

        def pt(r, z):
            return (r * ca, r * sa, z)

        leg_pts = pg.sample_beziers(
            pt(34.0, 2.2),
            [
                (pt(30.0, 2.2), pt(22.0, 12.0), pt(24.0, 42.0)),
                (pt(26.0, 62.0), pt(34.0, 74.0), pt(37.0, 98.0)),
                (pt(38.0, 108.0), pt(44.0, 112.0), pt(40.0, 116.0)),
            ],
            steps_per_seg=8,
        )
        b.strap(f"BR_ScrollLeg_{i}", leg_pts, width_cm=5.2, thick_cm=3.2, mat="ScaleIron")
        # Grounded forged foot pad
        b.block(f"BR_Foot_{i}", pt(35.0, 1.5), (10.0, 8.0, 3.0), mat="ScaleIron", rot_deg=(0, 0, i * 120.0), bevel_cm=0.3, segments=1)

    # Lower bolted iron stabilizer ring & upper basket rim collar
    b.lathe("BR_LowRing", (0.0, 0.0, 42.0), [(0.0, 25.5), (5.0, 25.5), (5.0, 22.0), (0.0, 22.0)], mat="ScaleIron", axis="Z", sides=20)
    b.lathe("BR_UpperRim", (0.0, 0.0, 106.0), [(0.0, 40.5), (6.5, 40.5), (6.5, 36.0), (0.0, 36.0)], mat="ScaleIron", axis="Z", sides=24)
    b.lathe("BR_MidRim",   (0.0, 0.0, 82.0),  [(0.0, 32.5), (5.0, 32.5), (5.0, 28.5), (0.0, 28.5)], mat="ScaleIron", axis="Z", sides=24)

    # Solid dished forged-iron ash catch pan underneath fire basket (Z=66..78)
    b.lathe("BR_AshPan", (0.0, 0.0, 68.0), [
        (0.0, 0.0), (0.0, 22.0), (6.0, 28.0), (10.0, 30.0), (10.0, 27.0), (4.0, 20.0), (3.0, 0.0),
    ], mat="ScaleIron", axis="Z", sides=20)

    # 12 curved vertical forged-iron fire basket ribs + rivets around upper hoop!
    for ri in range(12):
        ang = ri * math.tau / 12.0
        ca, sa = math.cos(ang), math.sin(ang)
        rib_pts = pg.sample_beziers(
            (22.0 * ca, 22.0 * sa, 72.0),
            [((31.0 * ca, 31.0 * sa, 80.0), (37.5 * ca, 37.5 * sa, 94.0), (39.0 * ca, 39.0 * sa, 112.0))],
            steps_per_seg=7,
        )
        b.tube(f"BR_Rib_{ri}", rib_pts, radius_cm=1.55, mat="Iron", sides=6)
        b.bolt((40.8 * ca, 40.8 * sa, 109.0), axis="X" if abs(ca) > abs(sa) else "Y", radius_cm=1.0, height_cm=0.7, mat="Iron")

    # Twin forged side lifting drop rings
    for sgn in (-1.0, 1.0):
        b.ring_torus(f"BR_HandleRing_{int(sgn+2)}", (sgn * 43.0, 0.0, 100.0), 6.2, 1.2, mat="Iron", axis="X", major_segs=14, minor_segs=6)

    # Charred split firewood billets + glowing sculpted coal ember mound tucked INSIDE the iron basket!
    add_boulder(b, "BR_Embers", (0.0, 0.0, 94.0), (30.0, 30.0, 14.0), mat="Ember", seed_off=5.5, subdiv=3)
    for li, (ang_d, ox, oy, oz) in enumerate(((25.0, -8.0, 4.0, 104.0), (-42.0, 10.0, -6.0, 106.0), (78.0, -2.0, -8.0, 102.0))):
        b.lathe(f"BR_Log_{li}", (ox, oy, oz), [(-18.0, 4.2), (+18.0, 3.8)], mat="DarkWood", axis="X", rot_deg=(12.0, 18.0, ang_d), sides=8, cap_mat="Endgrain")

    b.add_collider((0.0, 0.0, 58.0), (84.0, 84.0, 118.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55))


def main():
    import os
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    only_raw = os.environ.get("FPS_CAVERN_ONLY", "").strip()
    only_set = {s.strip() for s in only_raw.split(",") if s.strip()} if only_raw else None
    builders = [
        ("SM_CAV_Entrance_Adit", build_cavern_entrance_adit),
        ("SM_CAV_Entrance_Collapse", build_cavern_entrance_collapse),
        ("SM_CAV_Collar_120", build_collar_120),
        ("SM_CAV_Drift_400", build_drift_400),
        ("SM_CAV_Elbow90", build_elbow_90),
        ("SM_CAV_SlopeRamp_540", build_slope_ramp_540),
        ("SM_CAV_ClosedPort", build_closed_port),
        ("SM_CAV_StartVestibule", build_start_vestibule),
        ("SM_CAV_ShaftJunction", build_shaft_junction),
        ("SM_CAV_MG_HaulageDrift", build_mg_haulage_drift),
        ("SM_CAV_MG_OreHoistShaft", build_mg_ore_hoist_shaft),
        ("SM_CAV_HoistGuardrail", build_hoist_guardrail),
        ("SM_CAV_MG_CollapsedSmeltBay", build_mg_collapsed_smelt_bay),
        ("SM_CAV_MineCart", build_mine_cart),
        ("SM_CAV_BrazierStand", build_brazier_stand),
    ]
    mpath = OUT_DIR / "cavern-kit-manifest.json"
    existing = {e["name"]: e for e in json.loads(mpath.read_text(encoding="utf-8"))} if (only_set and mpath.exists()) else {}
    manifest = []
    for mname, fn in builders:
        if only_set and mname not in only_set and mname in existing:
            manifest.append(existing[mname])
            continue
        clear_scene()
        info = fn(OUT_DIR)
        print(
            f"[CAV-KIT-R2] {info['name']:28s} | tris={info['lods'][0]['triangles']:6d} | "
            f"size_cm={info['size_cm']} | mats={len(info['materials'])}",
            flush=True,
        )
        manifest.append(info)
    mpath.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"QUARRY_CAVERN_KIT_R2_OK: {len(manifest)} AAA FBX meshes ready -> {OUT_DIR}")


if __name__ == "__main__":
    main()
