"""Blender 5.1 Modular Hero & Architectural Sculptor for Room 5 — Mine Boss Arena (R12_MineBossArena):
  「深核巨窟 · 断脉矿炉领主殿」 (Deep Core Fractured-Vein Boss Amphitheater, 58m x 56m x 24.5m).

Exports 9 precision-grounded, exact-collision (CTF_USE_COMPLEX_AS_SIMPLE, double-sided) FBX kits under:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R12_MineBossArena/

Kits:
  1. SM_CAV_R12_NorthApproachGallery - 11.8m timbered haulage approach (Y=-12580..-13780, Z=-360->-420) + grand entry arch
  2. SM_CAV_R12_EntryRailTerminus    - Ground-conformed narrow-gauge rails + ballast berm + bolted bumper stop (Y=-12920..-14460)
  3. SM_CAV_R12_ArenaRingAndCurb     - Flush central Ø18.4m forge-stone ring + 40m×38m perimeter retaining curb & moat piers
  4. SM_CAV_R12_FourCoverPillars     - 4 monumental octagonal cut-stone + oak-cribbing + iron-hoop cover piers fitted to VDB ceiling
  5. SM_CAV_R12_SouthBossDais        - 14m wide low 3-step semicircular Boss Dais (+36cm to Z=-384, zero leg-snag)
  6. SM_CAV_R12_SouthFracturedMonolith - 15.5m cleaved dark-shale cliff obelisk + sapphire-indigo mineral veins + shattered trusses
  7. SM_CAV_R12_RuinedCrusherAndChains - Leaned 5.8m forged-iron & oak crusher wheel + 6 giant ceiling-anchored iron chains
  8. SM_CAV_R12_HighBrokenGalleries  - Unreachable high ruined E/W cliff timber catwalks & scaffolding (Z=+340..+780cm)
  9. SM_CAV_R12_RewardGateArchAndVault - SE 3.4m×3.2m Reward Portcullis stone arch + Ancient Quarry Vault pedestals & shoring

100% Unified Material Slots (reuses verified zero-error R9/R10/R11 master materials — ZERO new shaders):
  - DarkWood     -> M_CAV_R10_MineWeatheredOak
  - DeckPlank    -> MI_CAV_R10_MineDeckPlank
  - RailSleeper  -> MI_CAV_R10_MineRailSleeper
  - ScaleIron    -> MI_DarkForgedIron
  - MineRock     -> MI_CAV_R11_MineWallRockPit
  - SapphireVein -> M_CAV_R9_CrystalSapphire
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

TOOLS_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import build_cavern_r8_camp_and_terrain as R8
import sculpt_cavern_r11_kits as K11

# Shared Spatial Constants (Exact UE World cm — Single Source of Truth for R12!)
BOSS_CTR_X    = 5550.0
BOSS_CTR_Y    = -16350.0
NORTH_GATE_Y  = -12520.0   # Seamless join with R11 South DeepCore Gate!
NORTH_GATE_Z  = -360.0     # Seamless join with R11 Pit Z!
TUNNEL_END_Y  = -13740.0   # Boss Entry Threshold Archway
ARENA_Z       = -420.0     # Spacious 40m x 38m combat floor baseline
MOAT_Z        = -495.0     # Outer recessed seepage moat floor (strictly outside retaining curb!)
MOAT_WATER_Z  = -456.0     # Outer seepage water surface
DAIS_Z        = -384.0     # +36cm low 3-step semicircular Boss Dais (and SE Reward Vault floor!)

# 4 Symmetrical Outer-Ring Tactical Cover Pillars (R=14.85m -> Ø26m clear center, 16-19m lanes, 5.5m perimeter ring!)
PILLAR_HX     = 1080.0
PILLAR_HY     = 1020.0
PILLAR_XY     = [
    (BOSS_CTR_X - PILLAR_HX, BOSS_CTR_Y + PILLAR_HY),  # NW
    (BOSS_CTR_X + PILLAR_HX, BOSS_CTR_Y + PILLAR_HY),  # NE
    (BOSS_CTR_X - PILLAR_HX, BOSS_CTR_Y - PILLAR_HY),  # SW
    (BOSS_CTR_X + PILLAR_HX, BOSS_CTR_Y - PILLAR_HY),  # SE
]

DAIS_CTR_XY   = (BOSS_CTR_X, -18380.0)
BOSS_SPAWN_XY = (BOSS_CTR_X, -17820.0)
MONOLITH_XY   = (BOSS_CTR_X, -18680.0)
REWARD_GATE_XY = (6420.0, -18680.0)
REWARD_VAULT_XY = (6460.0, -19540.0)
REWARD_CHEST_XY = (6445.0, -19540.0)
REWARD_PEDESTAL_TOP_Z = DAIS_Z + 42.0  # -342.0 cm (centered 3-tier Royal Treasury Pedestal!)


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def add_box_ue(bm, center_ue, size_ue, rot_pyr=(0.0, 0.0, 0.0), mat_idx=0, bevel_cm=0.5):
    return K11.add_box_ue(bm, center_ue, size_ue, rot_pyr=rot_pyr, mat_idx=mat_idx, bevel_cm=bevel_cm)


def add_beam_ue(bm, p0, p1, thick_y: float, thick_z: float, mat_idx=0, bevel_cm=0.4):
    return K11.add_beam_ue(bm, p0, p1, thick_y, thick_z, mat_idx=mat_idx, bevel_cm=bevel_cm)


def add_cyl_ue(bm, p0, p1, r0: float, r1: float, segs=10, mat_idx=0, bend_cm=0.0):
    return K11.add_cyl_ue(bm, p0, p1, r0, r1, segs=segs, mat_idx=mat_idx, bend_cm=bend_cm)


def add_chain_span(bm, p0, p1, link_r=6.2, segs=7, mat_idx=1, sag_cm=10.0):
    return K11.add_chain_link_span(bm, p0, p1, link_r=link_r, segs=segs, mat_idx=mat_idx, sag_cm=sag_cm)


def add_oct_prism_ue(bm, cx: float, cy: float, z0: float, z1: float, r0: float, r1: float,
                     segs=8, rot_deg=22.5, mat_idx=0, cap_top=True, cap_bot=True):
    """Creates a clean vertical tapered regular prism (e.g. octagonal ashlar pier) in UE cm."""
    ring0, ring1 = [], []
    a_off = math.radians(rot_deg)
    for i in range(segs):
        a = a_off + 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        ring0.append(bm.verts.new(((cx + r0 * ca) * 0.01, -(cy + r0 * sa) * 0.01, z0 * 0.01)))
        ring1.append(bm.verts.new(((cx + r1 * ca) * 0.01, -(cy + r1 * sa) * 0.01, z1 * 0.01)))
    faces = []
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
        f.material_index = mat_idx
        f.smooth = False
        faces.append(f)
    if cap_top:
        f = bm.faces.new(tuple(ring1))
        f.material_index = mat_idx
        f.smooth = False
        faces.append(f)
    if cap_bot:
        f = bm.faces.new(tuple(reversed(ring0)))
        f.material_index = mat_idx
        f.smooth = False
        faces.append(f)
    return faces


def add_crystal_prism_ue(bm, base_ue, tip_ue, radius_cm: float, sides=6, mat_idx=0):
    """Sculpts a sharp faceted hexagonal mineral quartz crystal spire from base_ue to tip_ue."""
    v0 = Vector(base_ue)
    v1 = Vector(tip_ue)
    dv = v1 - v0
    L = dv.length
    if L < 5.0:
        return
    z_ax = dv.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z_ax.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    x_ax = ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()

    p_shoulder = v0 + z_ax * (L * 0.76)
    r_bot = radius_cm
    r_mid = radius_cm * 0.86
    rb, rm = [], []
    for i in range(sides):
        a = 2.0 * math.pi * i / sides
        d_rad = x_ax * math.cos(a) + y_ax * math.sin(a)
        pb = v0 + d_rad * r_bot
        pm = p_shoulder + d_rad * r_mid
        rb.append(bm.verts.new((pb.x * 0.01, -pb.y * 0.01, pb.z * 0.01)))
        rm.append(bm.verts.new((pm.x * 0.01, -pm.y * 0.01, pm.z * 0.01)))
    vt = bm.verts.new((v1.x * 0.01, -v1.y * 0.01, v1.z * 0.01))
    for i in range(sides):
        j = (i + 1) % sides
        f1 = bm.faces.new((rb[i], rb[j], rm[j], rm[i]))
        f1.material_index = mat_idx
        f1.smooth = False
        f2 = bm.faces.new((rm[i], rm[j], vt))
        f2.material_index = mat_idx
        f2.smooth = False
    fb = bm.faces.new(tuple(reversed(rb)))
    fb.material_index = mat_idx
    fb.smooth = False


def add_monolith_slab_ue(bm, center_ue, size_ue, rot_pyr, seed: int, mat_idx=0):
    """Sculpts a towering fractured dark-slate quarry monolith slab in an isolated temp BMesh (0 slab cross-talk!)."""
    rng = random.Random(seed)
    sx, sy, sz = size_ue
    bm_tmp = bmesh.new()
    ret = bmesh.ops.create_cube(bm_tmp, size=1.0)
    bmesh.ops.subdivide_edges(bm_tmp, edges=list(bm_tmp.edges), cuts=3, use_grid_fill=True)

    mat_rot = R8.ue_transform_matrix((0.0, 0.0, 0.0), rot_pyr, (1.0, 1.0, 1.0))
    cx, cy, cz = center_ue
    vmap = {}
    for v in bm_tmp.verts:
        lx, ly, lz = v.co.x * sx, v.co.y * sy, v.co.z * sz
        t_h = max(0.0, min(1.0, v.co.z + 0.5))
        taper = 1.0 - 0.32 * (t_h ** 1.35)
        lx *= taper
        ly *= (1.0 - 0.22 * (t_h ** 1.4))
        n1 = math.sin(lx * 0.011 + lz * 0.008 + seed) * math.cos(ly * 0.013 - lz * 0.005)
        lx += n1 * 28.0 + rng.uniform(-11.0, 11.0)
        ly += n1 * 24.0 + rng.uniform(-10.0, 10.0)
        if t_h > 0.85:
            lz += (math.sin(lx * 0.015 + seed) * 58.0 + rng.uniform(-24.0, 32.0))
        p_ue = mat_rot @ Vector((lx, ly, lz)) + Vector((cx, cy, cz))
        vmap[v] = bm.verts.new((p_ue.x * 0.01, -p_ue.y * 0.01, p_ue.z * 0.01))

    for f in bm_tmp.faces:
        nf = bm.faces.new(tuple(vmap[v] for v in f.verts))
        nf.material_index = mat_idx
        nf.smooth = False
    bm_tmp.free()


def add_cliff_relief_ledge_ue(bm, center_ue, radii_ue, rot_pyr, seed: int, mat_idx=0, strata_amp=0.18):
    """Sculpts a faceted jagged stratified quarry limestone cliff outcrop / rock buttress in UE cm
    (used to replace flat masonry planes on R12 Boss Reward Vault walls with organic living rock relief!)."""
    rng = random.Random(seed)
    rx, ry, rz = radii_ue
    bm_tmp = bmesh.new()
    bmesh.ops.create_icosphere(bm_tmp, subdivisions=2, radius=1.0)
    mat_rot = R8.ue_transform_matrix((0.0, 0.0, 0.0), rot_pyr, (1.0, 1.0, 1.0))
    cx, cy, cz = center_ue
    ph1, ph2, ph3 = rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    vmap = {}
    for v in bm_tmp.verts:
        p = v.co
        # Crisp angular shale cleavage + horizontal limestone strata shelves
        strata = math.sin(p.z * 5.2 + p.x * 1.4 + ph1) * strata_amp
        crag   = 0.16 * math.sin(p.x * 3.4 + ph2) * math.cos(p.y * 3.1 + ph3)
        ridge  = 0.10 * (1.0 - abs(math.sin(p.x * 2.5 - p.z * 2.8 + ph2)))
        n_m    = 1.0 + strata + crag + ridge
        lx = p.x * rx * n_m
        ly = p.y * ry * n_m
        lz = p.z * rz * (1.0 + 0.10 * crag)
        p_ue = mat_rot @ Vector((lx, ly, lz)) + Vector((cx, cy, cz))
        vmap[v] = bm.verts.new((p_ue.x * 0.01, -p_ue.y * 0.01, p_ue.z * 0.01))
    for f in bm_tmp.faces:
        nf = bm.faces.new(tuple(vmap[v] for v in f.verts))
        nf.material_index = mat_idx
        nf.smooth = False
    bm_tmp.free()


def export_r12_kit(bm, name: str, fbx_path: Path, mat_names: list[str], floor_z_fn=None,
                   u_scale_m=0.78, v_scale_m=1.62):
    """Reuses R11's verified exact-scale UV/VCol FBX exporter so UE5 bounds match Blender <= 0.1 cm!"""
    return K11.export_r11_kit(bm, name, fbx_path, mat_names, floor_z_fn=floor_z_fn,
                              u_scale_m=u_scale_m, v_scale_m=v_scale_m)


def export_vfx_mesh(bm, name: str, fbx_path: Path, mat_names: list[str]):
    """Exports a custom-UV & custom-LINEAR-VertexColor VFX mesh to FBX without overwriting UVMap/Col."""
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.normal_update()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for mname in mat_names:
        mat = bpy.data.materials.new(mname)
        me.materials.append(mat)
    me.update()

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="LINEAR",
    )

    me.calc_loop_triangles()
    ue_v = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    ue_t = [(t.vertices[0], t.vertices[2], t.vertices[1]) for t in me.loop_triangles]
    mn = [round(min(v[i] for v in ue_v), 2) for i in range(3)]
    mx = [round(max(v[i] for v in ue_v), 2) for i in range(3)]
    meta = {
        "name": name,
        "fbx": str(fbx_path),
        "min_cm": mn,
        "max_cm": mx,
        "size_cm": [round(mx[i] - mn[i], 2) for i in range(3)],
        "tris": len(ue_t),
    }
    print(f"[VFX-R12] {name} -> {fbx_path.name} | size_cm={meta['size_cm']} tris={meta['tris']}")
    return meta, (ue_v, ue_t)


def add_gold_rivet_ue(bm, pos_ue, normal_ue, rad_cm=2.2, h_cm=1.7, segs=8, mat_idx=1):
    """Sculpts a crisp 3D dome-headed antique-gold rivet oriented along normal_ue."""
    n = Vector(normal_ue)
    if n.length < 1e-6:
        n = Vector((0.0, 0.0, 1.0))
    else:
        n.normalize()
    ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    tx = ref.cross(n).normalized()
    ty = n.cross(tx).normalized()
    p0 = Vector(pos_ue)
    r_base, r_mid = [], []
    for i in range(segs):
        a = math.tau * i / segs
        d = tx * math.cos(a) + ty * math.sin(a)
        pb = p0 - n * 0.35 + d * rad_cm
        pm = p0 + n * (h_cm * 0.58) + d * (rad_cm * 0.68)
        r_base.append(bm.verts.new((pb.x * 0.01, -pb.y * 0.01, pb.z * 0.01)))
        r_mid.append(bm.verts.new((pm.x * 0.01, -pm.y * 0.01, pm.z * 0.01)))
    pt = p0 + n * h_cm
    vt = bm.verts.new((pt.x * 0.01, -pt.y * 0.01, pt.z * 0.01))
    for i in range(segs):
        j = (i + 1) % segs
        f1 = bm.faces.new((r_base[i], r_base[j], r_mid[j], r_mid[i]))
        f1.material_index = mat_idx
        f1.smooth = True
        f2 = bm.faces.new((r_mid[i], r_mid[j], vt))
        f2.material_index = mat_idx
        f2.smooth = True


def add_torus_ring_ue(bm, center_ue, axis_ue, major_r: float, minor_r: float,
                      maj_segs=18, min_segs=8, mat_idx=1):
    """Sculpts a solid 3D circular torus ring (e.g. heavy gold carrying handle ring)."""
    ax = Vector(axis_ue).normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(ax.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    u_ax = ref.cross(ax).normalized()
    v_ax = ax.cross(u_ax).normalized()
    c = Vector(center_ue)
    rings = []
    for i in range(maj_segs):
        th = math.tau * i / maj_segs
        radial = u_ax * math.cos(th) + v_ax * math.sin(th)
        rc = c + radial * major_r
        ring = []
        for j in range(min_segs):
            ph = math.tau * j / min_segs
            pt = rc + (radial * math.cos(ph) + ax * math.sin(ph)) * minor_r
            ring.append(bm.verts.new((pt.x * 0.01, -pt.y * 0.01, pt.z * 0.01)))
        rings.append(ring)
    for i in range(maj_segs):
        ni = (i + 1) % maj_segs
        for j in range(min_segs):
            nj = (j + 1) % min_segs
            f = bm.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))
            f.material_index = mat_idx
            f.smooth = True


def add_faceted_gem_ue(bm, center_ue, normal_ue, rx: float, rz: float, depth: float, mat_idx=2):
    """Sculpts an octagonal faceted royal cabochon gem projecting along normal_ue."""
    n = Vector(normal_ue).normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    tx = ref.cross(n).normalized()
    ty = n.cross(tx).normalized()
    c = Vector(center_ue)
    segs = 8
    r0, r1 = [], []
    for i in range(segs):
        a = math.radians(22.5 + i * 45.0)
        off = tx * (rx * math.cos(a)) + ty * (rz * math.sin(a))
        p0 = c - n * 0.8 + off
        p1 = c + n * (depth * 0.70) + off * 0.62
        r0.append(bm.verts.new((p0.x * 0.01, -p0.y * 0.01, p0.z * 0.01)))
        r1.append(bm.verts.new((p1.x * 0.01, -p1.y * 0.01, p1.z * 0.01)))
    pt = c + n * depth
    vt = bm.verts.new((pt.x * 0.01, -pt.y * 0.01, pt.z * 0.01))
    for i in range(segs):
        j = (i + 1) % segs
        f1 = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
        f1.material_index = mat_idx
        f1.smooth = False
        f2 = bm.faces.new((r1[i], r1[j], vt))
        f2.material_index = mat_idx
        f2.smooth = False


# =============================================================================
# 1) NORTH TIMBERED APPROACH GALLERY & GRAND ARCHED BOSS THRESHOLD (Y=-12660..-13820)
# =============================================================================
def sculpt_north_approach_gallery(fbx_path: Path, sample_z_fn):
    """Builds the 11.8m timbered haulage gallery from R11 South Gate (-360) down to Boss Arena (-420),
    culminating in a monumental arched cut-stone & braced-oak Boss Threshold framing the entire Boss Dais!"""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron, 2=MineRock
    rng = random.Random(12001)

    # 5 heavy battered timber bents along the -3 deg descent (Y = -12720 .. -13560)
    bent_ys = [-12740.0, -12960.0, -13180.0, -13400.0, -13610.0]
    for bi, y in enumerate(bent_ys):
        zf = sample_z_fn(BOSS_CTR_X, y)
        h_cap = 392.0  # 3.92 m standing headroom!
        hw_bot = 212.0
        hw_top = 186.0
        for sx in (-1.0, 1.0):
            # Stone plinth footing buried cleanly into bedrock
            add_box_ue(bm, (BOSS_CTR_X + sx * hw_bot, y, zf - 10.0), (46.0, 46.0, 68.0), mat_idx=2, bevel_cm=1.5)
            # Battered heavy oak post
            p0 = (BOSS_CTR_X + sx * hw_bot, y, zf + 16.0)
            p1 = (BOSS_CTR_X + sx * hw_top, y, zf + h_cap)
            add_beam_ue(bm, p0, p1, 30.0, 30.0, mat_idx=0, bevel_cm=0.8)
            # Iron base shoe & upper tie-strap
            add_box_ue(bm, (BOSS_CTR_X + sx * hw_bot, y, zf + 22.0), (36.0, 36.0, 12.0), mat_idx=1, bevel_cm=0.3)
            # Diagonal knee brace supporting crown beam
            kb0 = (BOSS_CTR_X + sx * _lerp(hw_bot, hw_top, 0.72), y, zf + h_cap * 0.72)
            kb1 = (BOSS_CTR_X + sx * (hw_top - 86.0), y, zf + h_cap - 8.0)
            add_beam_ue(bm, kb0, kb1, 22.0, 22.0, mat_idx=0, bevel_cm=0.6)
            add_box_ue(bm, (BOSS_CTR_X + sx * (hw_top - 4.0), y, zf + h_cap - 10.0), (36.0, 38.0, 26.0), mat_idx=1, bevel_cm=0.3)

        # Heavy timber cap beam spanning full width + iron center splice plate
        add_box_ue(bm, (BOSS_CTR_X, y, zf + h_cap + 6.0), (hw_top * 2.0 + 72.0, 32.0, 34.0), mat_idx=0, bevel_cm=0.8)
        add_box_ue(bm, (BOSS_CTR_X, y, zf + h_cap + 6.0), (62.0, 36.0, 38.0), mat_idx=1, bevel_cm=0.3)

        # Staggered crown lagging & side lagging planks spanning to next bent (craggy VDB rock peeks behind!)
        if bi < len(bent_ys) - 1:
            y_next = bent_ys[bi + 1]
            zf_n = sample_z_fn(BOSS_CTR_X, y_next)
            for ci in range(-3, 4):
                cx_l = BOSS_CTR_X + ci * 54.0 + rng.uniform(-4.0, 4.0)
                if (bi + ci) % 5 == 0:
                    continue  # intentional organic lagging gap revealing real karst rock above!
                add_beam_ue(bm, (cx_l, y + 6.0, zf + h_cap + 28.0), (cx_l, y_next - 6.0, zf_n + h_cap + 28.0),
                            34.0, 12.0, mat_idx=0, bevel_cm=0.4)
            for sx in (-1.0, 1.0):
                for hz in (95.0, 175.0, 255.0, 325.0):
                    t_h = hz / h_cap
                    lx = BOSS_CTR_X + sx * (_lerp(hw_bot, hw_top, t_h) + 18.0)
                    add_beam_ue(bm, (lx, y + 4.0, zf + hz), (lx, y_next - 4.0, zf_n + hz),
                                12.0, 32.0, mat_idx=0, bevel_cm=0.4)

    # Grand Boss Threshold Stone-and-Timber Archway at Y = -13790 (clean mitered arch + solid spandrel -> ZERO black gaps!)
    ya = -13790.0
    za = sample_z_fn(BOSS_CTR_X, ya)
    arch_hw = 224.0
    spring_z = za + 245.0
    crown_r = 224.0
    # Massive cut-stone ashlar flanking piers & outer wing spandrels embedding solidly into VDB tunnel mouth walls!
    for sx in (-1.0, 1.0):
        for zi in range(6):
            z_blk = za - 45.0 + zi * 52.0
            bw = 112.0 + (12.0 if zi % 2 == 0 else 0.0)
            add_box_ue(bm, (BOSS_CTR_X + sx * (arch_hw + 62.0), ya, z_blk),
                       (bw, 114.0, 51.0), mat_idx=2, bevel_cm=2.0)
        # Inner oak jamb post extending cleanly into springline (zero triangular cutout!)
        add_box_ue(bm, (BOSS_CTR_X + sx * (arch_hw + 4.0), ya, za + 118.0),
                   (36.0, 68.0, 272.0), mat_idx=0, bevel_cm=0.7)
        for sz_i in (48.0, 134.0, 220.0):
            add_box_ue(bm, (BOSS_CTR_X + sx * (arch_hw + 4.0), ya, za + sz_i),
                       (40.0, 74.0, 14.0), mat_idx=1, bevel_cm=0.3)

    # Solid cut-stone spandrel masonry filling EVERY corner cleanly between the semicircular arch & upper lintel!
    z_lintel_top = spring_z + crown_r + 125.0
    n_vous = 16
    for vi in range(n_vous):
        a0 = math.pi * (vi / n_vous)
        a1 = math.pi * ((vi + 1) / n_vous)
        am = 0.5 * (a0 + a1)
        ca, sa = math.cos(am), math.sin(am)
        # Solid stepped ashlar spandrel column rising from outer arch back all the way up to lintel top (0 checkerboard gaps!)
        r_st = crown_r + 48.0
        vx = BOSS_CTR_X + r_st * ca
        vz = spring_z + r_st * sa
        roll_deg = math.degrees(am) - 90.0
        add_box_ue(bm, (vx, ya, vz), (68.0, 112.0, 78.0), rot_pyr=(0.0, 0.0, -roll_deg), mat_idx=2, bevel_cm=1.8)
        # Vertical spandrel infill block closing gap above each voussoir up to lintel
        z_sp_bot = spring_z + (crown_r + 58.0) * sa
        if z_lintel_top - z_sp_bot > 16.0:
            add_box_ue(bm, (BOSS_CTR_X + (crown_r + 68.0) * ca, ya - 4.0, 0.5 * (z_sp_bot + z_lintel_top)),
                       (84.0, 100.0, z_lintel_top - z_sp_bot + 16.0), mat_idx=2, bevel_cm=1.5)
        # Continuous overlapped curved oak inner arch ring (extended slightly on ends -> ZERO dark springline notches!)
        p0 = (BOSS_CTR_X + (crown_r + 2.0) * math.cos(a0), ya, spring_z + (crown_r + 2.0) * math.sin(a0))
        p1 = (BOSS_CTR_X + (crown_r + 2.0) * math.cos(a1), ya, spring_z + (crown_r + 2.0) * math.sin(a1))
        d_seg = Vector(p1) - Vector(p0)
        d_n = d_seg.normalized()
        add_beam_ue(bm, tuple(Vector(p0) - d_n * 7.0), tuple(Vector(p1) + d_n * 7.0), 68.0, 38.0, mat_idx=0, bevel_cm=0.6)
        if vi in (2, 5, 8, 11, 13):
            pm = (BOSS_CTR_X + (crown_r + 2.0) * ca, ya, spring_z + (crown_r + 2.0) * sa)
            add_box_ue(bm, pm, (16.0, 74.0, 44.0), rot_pyr=(0.0, 0.0, -roll_deg), mat_idx=1, bevel_cm=0.3)

    # Heavy cut-stone upper lintel bulkhead tying solidly into outer VDB tunnel rock walls
    add_box_ue(bm, (BOSS_CTR_X, ya - 4.0, z_lintel_top + 22.0), (740.0, 114.0, 88.0), mat_idx=2, bevel_cm=2.0)

    return export_r12_kit(bm, "SM_CAV_R12_NorthApproachGallery", fbx_path,
                          ["DarkWood", "ScaleIron", "MineRock"], floor_z_fn=sample_z_fn)


# =============================================================================
# 2) ENTRY NARROW-GAUGE RAIL TERMINUS & BOLTED WHEEL-STOP BUMPER (Y=-12920..-14460)
# =============================================================================
def sculpt_entry_rail_terminus(fbx_path: Path, sample_z_fn):
    """Continues R11's narrow-gauge rails seamlessly down the North Approach Tunnel and terminates
    with bold riveted iron & oak wheel-stop blocks right at the North rim of the Boss Arena (Concept #1)."""
    bm = bmesh.new()
    # Slots: 0=RailSleeper, 1=ScaleIron, 2=MineRock
    rng = random.Random(12002)

    y_start, y_end = -12920.0, -14440.0
    n_sl = 24
    ys = [_lerp(y_start, y_end, i / n_sl) for i in range(n_sl + 1)]

    # Organic sculpted crushed-shale ballast berm
    prof = [(-124.0, -20.0), (-88.0, -2.0), (-72.0, 2.2), (0.0, 3.0), (72.0, 2.2), (88.0, -2.0), (124.0, -20.0)]
    rings = []
    n_seg = 42
    for i in range(n_seg + 1):
        y = _lerp(y_start, y_end - 35.0, i / n_seg)
        zc = sample_z_fn(BOSS_CTR_X, y)
        end_fade = min(1.0, i / 2.0, (n_seg - i) / 3.0)
        row = []
        for pi, (lx, dz) in enumerate(prof):
            jx = rng.uniform(-6.0, 6.0) if pi in (0, 1, 5, 6) else rng.uniform(-1.8, 1.8)
            jz = rng.uniform(-1.4, 1.6) if pi in (1, 2, 3, 4, 5) else 0.0
            wx = BOSS_CTR_X + lx + jx
            wz = sample_z_fn(wx, y) + (dz + jz) * end_fade if pi in (0, 6) else (zc + (dz + jz) * end_fade - (1.0 - end_fade) * 6.0)
            row.append(bm.verts.new((wx * 0.01, -y * 0.01, wz * 0.01)))
        rings.append(row)
    for i in range(n_seg):
        r0, r1 = rings[i], rings[i + 1]
        for j in range(len(prof) - 1):
            f = bm.faces.new((r0[j], r0[j + 1], r1[j + 1], r1[j]))
            f.material_index = 2
            f.smooth = True

    # Creosote cross-ties + iron tie plates + forged-iron rails
    for y in ys:
        zl = sample_z_fn(BOSS_CTR_X - 58.0, y)
        zr = sample_z_fn(BOSS_CTR_X + 58.0, y)
        zc = 0.5 * (zl + zr)
        roll = math.degrees(math.atan2(zr - zl, 116.0))
        yaw_jit = rng.uniform(-1.5, 1.5)
        add_box_ue(bm, (BOSS_CTR_X, y, zc + 1.2), (154.0, 21.0, 15.0), rot_pyr=(0.0, yaw_jit, roll), mat_idx=0, bevel_cm=0.5)
        for ro in (-48.0, 48.0):
            add_box_ue(bm, (BOSS_CTR_X + ro, y, zc + 9.0), (14.0, 22.0, 1.8), rot_pyr=(0.0, yaw_jit, roll), mat_idx=1, bevel_cm=0.15)
    for ro in (-48.0, 48.0):
        for i in range(len(ys) - 1):
            ya, yb = ys[i], ys[i + 1]
            za = sample_z_fn(BOSS_CTR_X + ro, ya) + 10.2
            zb = sample_z_fn(BOSS_CTR_X + ro, yb) + 10.2
            add_beam_ue(bm, (BOSS_CTR_X + ro, ya, za), (BOSS_CTR_X + ro, yb, zb), 7.2, 8.2, mat_idx=1, bevel_cm=0.2)

    # Iconic Heavy Twin Forged-Iron & Oak Wheel-Stop Bumper Blocks at Y = -14445 (Concept #1 foreground focal!)
    zb = sample_z_fn(BOSS_CTR_X, y_end)
    for ro in (-48.0, 48.0):
        bx = BOSS_CTR_X + ro
        add_box_ue(bm, (bx, y_end - 8.0, zb + 22.0), (24.0, 28.0, 44.0), mat_idx=0, bevel_cm=0.6)
        add_box_ue(bm, (bx, y_end - 8.0, zb + 24.0), (28.0, 32.0, 12.0), mat_idx=1, bevel_cm=0.3)
        add_box_ue(bm, (bx, y_end + 10.0, zb + 34.0), (26.0, 8.0, 22.0), mat_idx=1, bevel_cm=0.3)
        add_beam_ue(bm, (bx, y_end - 12.0, zb + 40.0), (bx, y_end - 56.0, zb + 4.0), 14.0, 14.0, mat_idx=1, bevel_cm=0.3)
    # Cross-tie anchor beam tying the twin wheel stops together
    add_box_ue(bm, (BOSS_CTR_X, y_end - 10.0, zb + 18.0), (144.0, 18.0, 20.0), mat_idx=0, bevel_cm=0.5)

    return export_r12_kit(bm, "SM_CAV_R12_EntryRailTerminus", fbx_path,
                          ["RailSleeper", "ScaleIron", "MineRock"], floor_z_fn=sample_z_fn)


# =============================================================================
# 3) FLUSH CENTRAL FORGE-STONE ARENA RING & 40m×38m PERIMETER RETAINING CURB
# =============================================================================
def sculpt_arena_ring_and_curb(fbx_path: Path, sample_z_fn):
    """Sculpts:
      A) Flush concentric hewn-stone & forged-iron Forge-Ring inlaid at Arena center (Ø18.4m, ZERO tripping!)
      B) Octagonal perimeter cut-stone retaining curb & deep moat piers bounding the 40m×38m combat floor!"""
    bm = bmesh.new()
    # Slots: 0=MineRock, 1=ScaleIron

    # --- A) Flush Central Double-Ring Forge-Stone Inlay (centered at (5550, -16350), zero tripping height!) ---
    n_seg = 48
    for r_in, r_out, z_lift, m_idx in [
        (855.0, 930.0,  2.6, 0),   # Outer hewn stone ring (Ø18.6m)
        (842.0, 858.0,  3.2, 1),   # Riveted dark forged-iron outer trim band
        (615.0, 668.0,  2.4, 0),   # Inner hewn stone ring (Ø13.4m)
        (604.0, 618.0,  3.0, 1),   # Riveted dark forged-iron inner band
        (170.0, 210.0,  2.4, 1),   # Subtle center compass medallion ring
    ]:
        for i in range(n_seg):
            a0 = 2.0 * math.pi * i / n_seg
            a1 = 2.0 * math.pi * (i + 1) / n_seg
            am = 0.5 * (a0 + a1)
            rm = 0.5 * (r_in + r_out)
            rw = (r_out - r_in)
            seg_l = 2.0 * rm * math.sin(math.pi / n_seg) + 4.0
            px = BOSS_CTR_X + rm * math.cos(am)
            py = BOSS_CTR_Y + rm * math.sin(am)
            zc = sample_z_fn(px, py)
            yaw = math.degrees(am) + 90.0
            # Slab extends -22 cm underground so uneven floor NEVER exposes a gap under the ring!
            add_box_ue(bm, (px, py, zc + z_lift - 11.0), (seg_l, rw, 22.0),
                       rot_pyr=(0.0, yaw, 0.0), mat_idx=m_idx, bevel_cm=0.9)

    # 8 radial forged-iron inlay spokes bridging inner & outer rings (completely flush!)
    for k in range(8):
        ang = 2.0 * math.pi * k / 8.0 + math.pi / 8.0
        p0 = (BOSS_CTR_X + 664.0 * math.cos(ang), BOSS_CTR_Y + 664.0 * math.sin(ang))
        p1 = (BOSS_CTR_X + 846.0 * math.cos(ang), BOSS_CTR_Y + 846.0 * math.sin(ang))
        z0 = sample_z_fn(p0[0], p0[1]) - 8.0
        z1 = sample_z_fn(p1[0], p1[1]) - 8.0
        add_beam_ue(bm, (p0[0], p0[1], z0), (p1[0], p1[1], z1), 16.0, 21.0, mat_idx=1, bevel_cm=0.5)

    # --- B) Perimeter Retaining Curbs along East & West Seepage Moats (40m x 38m octagonal combat boundary!) ---
    # Keep North entry mouth (Y > -14220, |X-5550| < 420), South Boss Dais (Y < -17950, |X-5550| < 760),
    # and SE Reward Gate lane (X in 6150..6700, Y < -18150) 100% OPEN!
    n_perim = 36
    rx_c, ry_c = 1980.0, 1880.0
    for i in range(n_perim):
        a0 = 2.0 * math.pi * i / n_perim
        a1 = 2.0 * math.pi * (i + 1) / n_perim
        am = 0.5 * (a0 + a1)
        mx = BOSS_CTR_X + rx_c * math.cos(am)
        my = BOSS_CTR_Y + ry_c * math.sin(am)
        # Skip wide North approach entry bay (keep entrance flanked cleanly by terminal stone bollards, no square stub ledges!)
        if my > -14720.0 and abs(mx - BOSS_CTR_X) < 760.0:
            continue
        # Skip South Boss Dais & Monolith & SE Reward Gate opening
        if my < -17920.0 and (abs(mx - BOSS_CTR_X) < 820.0 or (6080.0 <= mx <= 6820.0)):
            continue
        p0 = (BOSS_CTR_X + rx_c * math.cos(a0), BOSS_CTR_Y + ry_c * math.sin(a0))
        p1 = (BOSS_CTR_X + rx_c * math.cos(a1), BOSS_CTR_Y + ry_c * math.sin(a1))
        seg_l = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) + 16.0
        yaw = math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))
        zc = max(ARENA_Z, sample_z_fn(mx, my))
        # Curb rises +38 cm above floor and plunges -155 cm down into moat bed -> 100% grounded!
        curb_top = zc + 38.0
        curb_bot = MOAT_Z - 65.0
        h_curb = curb_top - curb_bot
        add_box_ue(bm, (mx, my, 0.5 * (curb_top + curb_bot)), (seg_l, 72.0, h_curb),
                   rot_pyr=(0.0, yaw, 0.0), mat_idx=0, bevel_cm=2.2)
        # Chamfered coping capstone & periodic corner bollard pier
        add_box_ue(bm, (mx, my, curb_top + 4.0), (seg_l + 4.0, 82.0, 14.0),
                   rot_pyr=(0.0, yaw, 0.0), mat_idx=0, bevel_cm=1.5)
        if i % 3 == 0:
            add_box_ue(bm, (p0[0], p0[1], 0.5 * (curb_top + 22.0 + curb_bot)), (94.0, 94.0, h_curb + 22.0),
                       rot_pyr=(0.0, yaw, 0.0), mat_idx=0, bevel_cm=2.5)
            add_box_ue(bm, (p0[0], p0[1], curb_top + 24.0), (102.0, 102.0, 14.0),
                       rot_pyr=(0.0, yaw, 0.0), mat_idx=1, bevel_cm=0.5)

    return export_r12_kit(bm, "SM_CAV_R12_ArenaRingAndCurb", fbx_path,
                          ["MineRock", "ScaleIron"], floor_z_fn=sample_z_fn)


# =============================================================================
# 4) FOUR MONUMENTAL OCTAGONAL TACTICAL COVER PILLARS (VDB-CEILING FITTED!)
# =============================================================================
def sculpt_four_cover_pillars(fbx_path: Path, sample_z_fn, vdb_bvh):
    """Sculpts 4 monumental octagonal cut-stone + weathered-oak cribbing + forged-iron hoop cover pillars
    at (5550 ± 1080, -16350 ± 1020), each individually raycast-fitted SOLIDLY into the 24.5m VDB karst vault!"""
    bm = bmesh.new()
    # Slots: 0=MineRock, 1=DarkWood, 2=ScaleIron

    for pi, (px, py) in enumerate(PILLAR_XY):
        zf = sample_z_fn(px, py)
        # Raycast upward at 5 points around pillar crown to embed +95 cm SOLIDLY into VDB ceiling (zero air gap!)
        ceil_hits = []
        for ox, oy in [(0.0, 0.0), (95.0, 0.0), (-95.0, 0.0), (0.0, 95.0), (0.0, -95.0)]:
            hp, hn, _, _ = vdb_bvh.ray_cast(Vector((px + ox, py + oy, zf + 220.0)), Vector((0.0, 0.0, 1.0)), 2800.0)
            if hp is not None:
                ceil_hits.append(hp.z)
        z_ceil = max(ceil_hits) if ceil_hits else 1820.0
        z_top = z_ceil + 95.0
        z_bot = zf - 110.0

        # 1) Stepped octagonal battered cut-stone plinth base (R = 148 -> 126 -> 112 cm)
        add_oct_prism_ue(bm, px, py, z_bot, zf + 42.0, 148.0, 140.0, segs=8, mat_idx=0)
        add_oct_prism_ue(bm, px, py, zf + 40.0, zf + 112.0, 132.0, 116.0, segs=8, mat_idx=0)

        # 2) Massive octagonal ashlar stone shaft rising all the way into the stalactite ceiling!
        add_oct_prism_ue(bm, px, py, zf + 108.0, z_ceil - 155.0, 108.0, 100.0, segs=8, mat_idx=0)

        # 3) Flared corbelled octagonal stone capital locking deep into the vault rock
        add_oct_prism_ue(bm, px, py, z_ceil - 160.0, z_ceil - 55.0, 102.0, 148.0, segs=8, mat_idx=0)
        add_oct_prism_ue(bm, px, py, z_ceil - 60.0, z_top, 152.0, 168.0, segs=8, mat_idx=0)

        # 4) 8 vertical weathered-oak timber cribbing corner posts hugging the octagonal shaft
        z_crib_top = min(z_ceil - 135.0, zf + 1480.0)
        for ci in range(8):
            a = math.radians(22.5 + ci * 45.0)
            r_cb = 104.0
            cx_b = px + r_cb * math.cos(a)
            cy_b = py + r_cb * math.sin(a)
            cx_t = px + (r_cb - 6.0) * math.cos(a)
            cy_t = py + (r_cb - 6.0) * math.sin(a)
            add_beam_ue(bm, (cx_b, cy_b, zf + 42.0), (cx_t, cy_t, z_crib_top), 22.0, 22.0, mat_idx=1, bevel_cm=0.6)

        # 5) Horizontal riveted forged-iron & oak binding hoops every 2.2m up the column
        z_hoop = zf + 145.0
        while z_hoop < z_crib_top - 40.0:
            t_h = (z_hoop - (zf + 108.0)) / max(1.0, z_ceil - 263.0 - zf)
            r_h = _lerp(116.0, 108.0, _clamp(t_h, 0.0, 1.0))
            # Octagonal oak collar frame + outer riveted forged-iron tension band
            for ci in range(8):
                a0 = math.radians(22.5 + ci * 45.0)
                a1 = math.radians(22.5 + (ci + 1) * 45.0)
                p0 = (px + r_h * math.cos(a0), py + r_h * math.sin(a0), z_hoop)
                p1 = (px + r_h * math.cos(a1), py + r_h * math.sin(a1), z_hoop)
                add_beam_ue(bm, p0, p1, 18.0, 22.0, mat_idx=1, bevel_cm=0.4)
                q0 = (px + (r_h + 7.0) * math.cos(a0), py + (r_h + 7.0) * math.sin(a0), z_hoop)
                q1 = (px + (r_h + 7.0) * math.cos(a1), py + (r_h + 7.0) * math.sin(a1), z_hoop)
                add_beam_ue(bm, q0, q1, 7.0, 12.0, mat_idx=2, bevel_cm=0.2)
            z_hoop += 225.0

        # 6) 4 diagonal oak vault-strut brackets radiating from upper shaft into the overhanging rock vault
        z_br0 = z_ceil - 360.0
        for ci in range(4):
            a = math.radians(45.0 + ci * 90.0)
            b0 = (px + 100.0 * math.cos(a), py + 100.0 * math.sin(a), z_br0)
            b1 = (px + 255.0 * math.cos(a), py + 255.0 * math.sin(a), z_ceil + 25.0)
            add_beam_ue(bm, b0, b1, 24.0, 24.0, mat_idx=1, bevel_cm=0.6)

    return export_r12_kit(bm, "SM_CAV_R12_FourCoverPillars", fbx_path,
                          ["MineRock", "DarkWood", "ScaleIron"], floor_z_fn=sample_z_fn)


# =============================================================================
# 5) SOUTH LOW 3-STEP SEMICIRCULAR BOSS DAIS (+36cm to Z=-384, 14m WIDE!)
# =============================================================================
def sculpt_south_boss_dais(fbx_path: Path, sample_z_fn):
    """Sculpts the 14m-wide 3-step semicircular Boss Dais (each riser only +12cm -> zero leg-snag!)
    backing smoothly into the South Monolith rock foundation and flanking SE Reward Gate approach."""
    bm = bmesh.new()
    # Slots: 0=MineRock, 1=ScaleIron

    cx, cy = DAIS_CTR_XY
    # 3 concentric semicircular steps facing North (+Y: angle 0..pi), plus rear solid extension to Y=-19060
    steps = [
        (715.0, ARENA_Z + 12.0),  # Step 1: -408 cm
        (650.0, ARENA_Z + 24.0),  # Step 2: -396 cm
        (585.0, DAIS_Z),          # Top Plateau: -384 cm (Radius 5.85m clear platform for towering Boss!)
    ]
    n_arc = 28
    z_bot = ARENA_Z - 115.0

    for si, (rad, z_top) in enumerate(steps):
        # Build clean polygonal fan + stepped risers from z_bot to z_top
        top_verts = []
        bot_verts = []
        # Semicircle facing North (+Y: angles 0..pi) + 2 rear corners closing into rock wall
        pts_2d = []
        for k in range(n_arc + 1):
            a = math.pi * (k / n_arc)
            pts_2d.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        pts_2d.append((cx - rad, cy - 520.0))
        pts_2d.append((cx + rad, cy - 520.0))

        for (px, py) in pts_2d:
            top_verts.append(bm.verts.new((px * 0.01, -py * 0.01, z_top * 0.01)))
            bot_verts.append(bm.verts.new((px * 0.01, -py * 0.01, z_bot * 0.01)))

        n_p = len(pts_2d)
        for k in range(n_p):
            kn = (k + 1) % n_p
            f = bm.faces.new((bot_verts[k], bot_verts[kn], top_verts[kn], top_verts[k]))
            f.material_index = 0
            f.smooth = False
        # Top cap face (triangulated cleanly from center for crisp flat walkable top!)
        vc_top = bm.verts.new((cx * 0.01, -cy * 0.01, z_top * 0.01))
        for k in range(n_p):
            kn = (k + 1) % n_p
            f = bm.faces.new((vc_top, top_verts[k], top_verts[kn]))
            f.material_index = 0
            f.smooth = False

        # Subtle chamfered forged-iron nosing rim accents along the front semicircle of Step 3!
        if si == 2:
            for k in range(n_arc):
                p0 = pts_2d[k]
                p1 = pts_2d[k + 1]
                add_beam_ue(bm, (p0[0], p0[1], z_top - 1.5), (p1[0], p1[1], z_top - 1.5),
                            10.0, 5.0, mat_idx=1, bevel_cm=0.3)

    return export_r12_kit(bm, "SM_CAV_R12_SouthBossDais", fbx_path,
                          ["MineRock", "ScaleIron"], floor_z_fn=sample_z_fn)


# =============================================================================
# 6) SOUTH FRACTURED CLIFF MONOLITH + SAPPHIRE MINERAL VEINS + SHATTERED TRUSSES
# =============================================================================
def sculpt_south_fractured_monolith(fbx_path: Path, sample_z_fn):
    """Sculpts the colossal 15.5m cleaved dark-shale cliff monolith rising directly behind the Boss Dais,
    split by cold abyssal sapphire-indigo crystalline mineral veins & pinned by shattered oak-and-iron trusses!"""
    bm = bmesh.new()
    # Slots: 0=MineRock, 1=SapphireVein, 2=DarkWood, 3=ScaleIron
    mx, my = MONOLITH_XY
    zb = DAIS_Z

    # 1) 5 Interlocking Fractured Dark-Slate Monolith Megalith Slabs (leaving glowing diagonal rift crevices!)
    slabs = [
        # (dx, dy, dz_center, sx, sy, sz, rot_pyr, seed)
        (-135.0, -30.0,  590.0, 290.0, 340.0, 1420.0, ( 4.0,  12.0, -5.5), 12601),  # Tall West Cleaved Half
        ( 145.0, -20.0,  640.0, 285.0, 350.0, 1520.0, (-3.0, -10.0,  4.8), 12602),  # Tallest East Cleaved Half
        (   5.0, -165.0, 520.0, 440.0, 260.0, 1280.0, ( 2.0,   4.0,  1.2), 12603),  # Solid Backing Rock Core
        (-345.0, -110.0, 270.0, 260.0, 310.0,  760.0, ( 6.0,  24.0, -11.0),12604),  # West Buttress Shoulder
        ( 355.0, -120.0, 250.0, 240.0, 295.0,  720.0, (-5.0, -22.0,  10.0),12605),  # East Buttress Shoulder
    ]
    for dx, dy, dz, sx, sy, sz, rot, sd in slabs:
        add_monolith_slab_ue(bm, (mx + dx, my + dy, zb + dz), (sx, sy, sz), rot, sd, mat_idx=0)

    # 2) Dramatic Cold Abyssal Sapphire-Indigo Mineral Vein Fissure & Basal Druzy Clusters (SapphireVein!)
    #    Recessed tightly INSIDE the jagged central cleft between the two monolith slabs (varied sharp shards, ZERO giant sticks!)
    rng_v = random.Random(12699)
    vein_spires = []
    # Main jagged recessed vertical lightning-rift ribbon climbing from zb+30 to zb+1180 deep inside the crack (y = my+78..+112)
    rift_pts = [
        (mx - 12.0, my + 92.0, zb +  20.0),
        (mx + 18.0, my + 96.0, zb + 180.0),
        (mx - 24.0, my + 90.0, zb + 340.0),
        (mx + 22.0, my + 94.0, zb + 510.0),
        (mx - 16.0, my + 88.0, zb + 690.0),
        (mx + 28.0, my + 84.0, zb + 860.0),
        (mx -  8.0, my + 78.0, zb + 1040.0),
        (mx + 14.0, my + 72.0, zb + 1210.0),
    ]
    for ri in range(len(rift_pts) - 1):
        p0, p1 = Vector(rift_pts[ri]), Vector(rift_pts[ri + 1])
        # Overlapping faceted quartz fissure wedges hugging the rock crevice
        vein_spires.append((tuple(p0), tuple(p1 + Vector((0, 14.0, 28.0))), rng_v.uniform(14.0, 21.0)))
        mid = p0.lerp(p1, 0.52)
        side_s = -1.0 if (ri % 2 == 0) else 1.0
        vein_spires.append((
            (mid.x, mid.y - 6.0, mid.z - 25.0),
            (mid.x + side_s * rng_v.uniform(42.0, 88.0), mid.y + 24.0, mid.z + rng_v.uniform(55.0, 115.0)),
            rng_v.uniform(9.0, 15.0),
        ))
    # Secondary jagged fracture fissures biting diagonally into the left & right monolith rock faces (tight against stone!)
    for (fx0, fy0, fz0), (fx1, fy1, fz1), fr in [
        ((mx - 14.0, my + 94.0, zb + 470.0), (mx - 138.0, my + 116.0, zb + 565.0), 13.0),
        ((mx - 95.0, my + 108.0, zb + 530.0), (mx - 175.0, my + 110.0, zb + 620.0), 10.0),
        ((mx + 16.0, my + 92.0, zb + 580.0), (mx + 148.0, my + 114.0, zb + 685.0), 13.5),
        ((mx + 105.0, my + 106.0, zb + 645.0), (mx + 188.0, my + 108.0, zb + 740.0), 10.0),
        ((mx - 10.0, my + 96.0, zb + 240.0), (mx + 112.0, my + 118.0, zb + 315.0), 11.5),
    ]:
        vein_spires.append(((fx0, fy0, fz0), (fx1, fy1, fz1), fr))
    # Tight varied basal druzy crystal clusters nested organically at the base crevices of the monolith (behind Dais!)
    for cx_b, cy_b, n_sh, h_max in [
        (mx - 235.0, my + 175.0, 5, 138.0),
        (mx - 145.0, my + 165.0, 4, 105.0),
        (mx + 225.0, my + 178.0, 5, 132.0),
        (mx + 140.0, my + 168.0, 4,  98.0),
    ]:
        for si in range(n_sh):
            ang = rng_v.uniform(0.0, math.tau)
            ox = math.cos(ang) * rng_v.uniform(8.0, 42.0)
            oy = math.sin(ang) * rng_v.uniform(8.0, 32.0)
            sh_h = h_max * rng_v.uniform(0.45, 1.0)
            tilt_x = math.cos(ang) * rng_v.uniform(14.0, 48.0)
            tilt_y = math.sin(ang) * rng_v.uniform(12.0, 42.0) + 18.0
            vein_spires.append((
                (cx_b + ox, cy_b + oy, zb - 18.0),
                (cx_b + ox + tilt_x, cy_b + oy + tilt_y, zb + sh_h),
                rng_v.uniform(9.5, 20.0),
            ))
    for p0, p1, rad in vein_spires:
        add_crystal_prism_ue(bm, p0, p1, rad, sides=6, mat_idx=1)

    # 3) Shattered Massive Oak-and-Iron Mining Siege Trusses leaning dramatically on West & East shoulders (Concept #1!)
    #    West broken A-frame timber brace pinned against West flank
    add_beam_ue(bm, (mx - 580.0, my + 200.0, zb - 45.0), (mx - 220.0, my + 125.0, zb + 690.0), 32.0, 32.0, mat_idx=2, bevel_cm=0.8)
    add_beam_ue(bm, (mx - 440.0, my + 215.0, zb - 45.0), (mx - 250.0, my + 135.0, zb + 640.0), 28.0, 28.0, mat_idx=2, bevel_cm=0.8)
    add_beam_ue(bm, (mx - 515.0, my + 205.0, zb + 175.0),(mx - 320.0, my + 150.0, zb + 385.0), 22.0, 22.0, mat_idx=2, bevel_cm=0.6)
    add_beam_ue(bm, (mx - 410.0, my + 190.0, zb + 420.0),(mx - 235.0, my + 130.0, zb + 545.0), 22.0, 22.0, mat_idx=2, bevel_cm=0.6)
    # Iron binding straps on West truss
    for zt, xt in [(zb + 220.0, mx - 460.0), (zb + 490.0, mx - 318.0)]:
        add_box_ue(bm, (xt, my + 175.0, zt), (44.0, 42.0, 18.0), rot_pyr=(0.0, 12.0, -25.0), mat_idx=3, bevel_cm=0.3)

    #    East snapped mining truss & broken timber boom tilted off East monolith shoulder (clear of SE Reward Gate X=6420!)
    add_beam_ue(bm, (mx + 510.0, my + 180.0, zb - 45.0), (mx + 225.0, my + 115.0, zb + 640.0), 32.0, 32.0, mat_idx=2, bevel_cm=0.8)
    add_beam_ue(bm, (mx + 395.0, my + 195.0, zb - 45.0), (mx + 245.0, my + 125.0, zb + 590.0), 26.0, 26.0, mat_idx=2, bevel_cm=0.8)
    add_beam_ue(bm, (mx + 460.0, my + 185.0, zb + 230.0),(mx + 285.0, my + 135.0, zb + 425.0), 22.0, 22.0, mat_idx=2, bevel_cm=0.6)
    add_box_ue(bm, (mx + 345.0, my + 155.0, zb + 410.0), (44.0, 42.0, 18.0), rot_pyr=(0.0, -14.0, 24.0), mat_idx=3, bevel_cm=0.3)

    return export_r12_kit(bm, "SM_CAV_R12_SouthFracturedMonolith", fbx_path,
                          ["MineRock", "SapphireVein", "DarkWood", "ScaleIron"], floor_z_fn=sample_z_fn)


# =============================================================================
# 7) RUINED 5.8m ORE-CRUSHER WHEEL & 6 GIANT CEILING-ANCHORED IRON CHAINS
# =============================================================================
def sculpt_ruined_crusher_and_chains(fbx_path: Path, sample_z_fn, vdb_bvh):
    """Sculpts the colossal leaned 5.8m forged-iron & oak crusher wheel on the West flank of the South Monolith
    plus 6 heavy vertical dangling anchor chains raycast directly to exact VDB ceiling rock!"""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron

    # 1) Colossal 5.8m diameter (R=285 cm) Ruined Crusher Wheel leaned dramatically on SW monolith shoulder
    #    Strictly behind Y=-18220 & X < 5150 so the semicircular Boss Dais & arena stay 100% open!
    w_ctr = Vector((4920.0, -18420.0, ARENA_Z + 195.0))
    # Local wheel plane tilted 18 deg back against rock face and angled 24 deg toward arena center!
    rot_m = R8.ue_transform_matrix((0.0, 0.0, 0.0), (-18.0, 24.0, 8.0), (1.0, 1.0, 1.0))

    def wp(lx, ly, lz):
        v = rot_m @ Vector((lx, ly, lz)) + w_ctr
        return (v.x, v.y, v.z)

    R_w = 278.0
    n_rim = 24
    for i in range(n_rim):
        # Leave 2 broken gaps at top-right rim to read as ancient shattered quarry machinery!
        if i in (3, 4):
            continue
        a0 = 2.0 * math.pi * i / n_rim
        a1 = 2.0 * math.pi * (i + 1) / n_rim
        # Heavy oak wheel felloe rim
        add_beam_ue(bm, wp(R_w * math.cos(a0), 0.0, R_w * math.sin(a0)),
                    wp(R_w * math.cos(a1), 0.0, R_w * math.sin(a1)), 34.0, 28.0, mat_idx=0, bevel_cm=0.7)
        # Outer forged-iron tire band + crushing cog lug
        add_beam_ue(bm, wp((R_w + 15.0) * math.cos(a0), 0.0, (R_w + 15.0) * math.sin(a0)),
                    wp((R_w + 15.0) * math.cos(a1), 0.0, (R_w + 15.0) * math.sin(a1)), 38.0, 10.0, mat_idx=1, bevel_cm=0.3)
        if i % 2 == 0:
            am = 0.5 * (a0 + a1)
            add_beam_ue(bm, wp((R_w + 14.0) * math.cos(am), 0.0, (R_w + 14.0) * math.sin(am)),
                        wp((R_w + 38.0) * math.cos(am), 0.0, (R_w + 38.0) * math.sin(am)), 26.0, 18.0, mat_idx=1, bevel_cm=0.3)
    # 10 radial spokes (one snapped short!) + massive forged-iron axle hub
    for s in range(10):
        ang = 2.0 * math.pi * s / 10.0
        r_end = R_w - 14.0 if s != 1 else R_w * 0.52
        add_beam_ue(bm, wp(0.0, 0.0, 0.0), wp(r_end * math.cos(ang), 0.0, r_end * math.sin(ang)),
                    18.0, 18.0, mat_idx=0 if s % 2 == 0 else 1, bevel_cm=0.4)
    add_cyl_ue(bm, wp(0.0, -58.0, 0.0), wp(0.0, 58.0, 0.0), 46.0, 46.0, segs=12, mat_idx=1)

    # 2) 6 Giant Dangling Forged-Iron Anchor Chains dropping from exact VDB ceiling rock (Concept #1!)
    chain_specs = [
        # (x, y, stop_z_cm, link_r) — strictly high above combat head height or flanking South Monolith!
        (5180.0, -18220.0,  220.0, 6.4),   # Left of South Monolith
        (5860.0, -18180.0,  165.0, 6.8),   # Right of South Monolith
        (6060.0, -17980.0,  310.0, 5.8),   # SE flanking vertical chain
        (4940.0, -17860.0,  340.0, 5.8),   # SW flanking vertical chain
        (4320.0, -15900.0,  460.0, 5.5),   # West vault outer chain
        (6780.0, -15900.0,  440.0, 5.5),   # East vault outer chain
    ]
    for cx, cy, z_end, lr in chain_specs:
        hp, hn, _, _ = vdb_bvh.ray_cast(Vector((cx, cy, 200.0)), Vector((0.0, 0.0, 1.0)), 2400.0)
        z_ceil = (hp.z + 35.0) if hp is not None else 1780.0
        # Ceiling forged-iron anchor flange plate
        add_box_ue(bm, (cx, cy, z_ceil - 28.0), (48.0, 48.0, 22.0), mat_idx=1, bevel_cm=0.4)
        # Vertical dangling chain links with slight organic sway
        n_links = max(8, int((z_ceil - z_end) / 88.0))
        prev = (cx, cy, z_ceil - 24.0)
        for li in range(1, n_links + 1):
            t = li / n_links
            zl = _lerp(z_ceil - 24.0, z_end, t)
            sway_x = math.sin(t * 2.4 + cx * 0.01) * 9.0
            sway_y = math.cos(t * 2.1 + cy * 0.01) * 9.0
            nxt = (cx + sway_x, cy + sway_y, zl)
            add_cyl_ue(bm, prev, nxt, lr, lr, segs=7, mat_idx=1)
            if li % 2 == 0:
                pm = (0.5 * (prev[0] + nxt[0]), 0.5 * (prev[1] + nxt[1]), 0.5 * (prev[2] + nxt[2]))
                add_cyl_ue(bm, (pm[0], pm[1], pm[2] - 11.0), (pm[0], pm[1], pm[2] + 11.0), lr * 1.55, lr * 1.55, segs=7, mat_idx=1)
            prev = nxt
        # Heavy broken forged-iron shackle hook at the bottom tip of each hanging chain!
        add_box_ue(bm, (prev[0], prev[1], prev[2] - 18.0), (26.0, 16.0, 34.0), mat_idx=1, bevel_cm=0.4)

    return export_r12_kit(bm, "SM_CAV_R12_RuinedCrusherAndChains", fbx_path,
                          ["DarkWood", "ScaleIron"], floor_z_fn=sample_z_fn)


# =============================================================================
# 8) UNREACHABLE HIGH RUINED WOODEN CLIFF GALLERIES & SCAFFOLDING (Z=+340..+780)
# =============================================================================
def sculpt_high_broken_galleries(fbx_path: Path, sample_z_fn, vdb_bvh):
    """Sculpts dramatic high ruined wooden mine galleries clinging to the East & West outer karst cliffs
    (Z = +340..+780 cm, strictly unreachable outside X=3450 / X=7650) with every horizontal strut raycast
    +160 cm SOLIDLY into the VDB cliff face (ZERO floating beams!)."""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=DeckPlank, 2=ScaleIron
    rng = random.Random(12008)

    gallery_specs = [
        # (side: -1=West/+1=East, y_start, y_end, deck_z, width_cm)
        (-1.0, -14850.0, -16250.0, 385.0, 210.0),  # West North-Mid broken catwalk
        (-1.0, -16750.0, -17850.0, 560.0, 200.0),  # West Upper-South shattered scaffold
        ( 1.0, -14950.0, -16150.0, 440.0, 210.0),  # East North-Mid broken catwalk
        ( 1.0, -16600.0, -17750.0, 360.0, 200.0),  # East South-Mid shattered scaffold
    ]

    for side, y0, y1, dz, gw in gallery_specs:
        # Pure cantilevered rock-socketed cliff galleries: ZERO dangling vertical stilts below deck!
        n_bays = 5
        ys = [_lerp(y0, y1, i / n_bays) for i in range(n_bays + 1)]
        wall_xs = []
        for y in ys:
            hp, _, _, _ = vdb_bvh.ray_cast(Vector((BOSS_CTR_X + side * 1650.0, y, dz)), Vector((side, 0.0, 0.0)), 1800.0)
            wx = hp.x if hp is not None else (BOSS_CTR_X + side * 2650.0)
            wall_xs.append(wx)

        for bi, (y, wx) in enumerate(zip(ys, wall_xs)):
            x_rock = wx + side * 195.0               # Embed +195 cm SOLIDLY deep into VDB cliff rock!
            x_edge = wx - side * gw                  # Cantilevered gallery outer lip
            # Cantilevered horizontal oak cross-bearer
            add_beam_ue(bm, (x_rock, y, dz - 14.0), (x_edge, y, dz - 14.0), 22.0, 24.0, mat_idx=0, bevel_cm=0.5)
            # Diagonal rock-socketed 45-deg timber knee brace (raycasted at dz-175 -> plunged +190cm into VDB rock!)
            z_kb = dz - 175.0
            hp_lo, _, _, _ = vdb_bvh.ray_cast(Vector((BOSS_CTR_X + side * 1650.0, y, z_kb)), Vector((side, 0.0, 0.0)), 1800.0)
            wx_lo = (hp_lo.x + side * 190.0) if hp_lo is not None else (x_rock + side * 40.0)
            add_beam_ue(bm, (wx_lo, y, z_kb), (x_edge + side * 24.0, y, dz - 18.0), 20.0, 20.0, mat_idx=0, bevel_cm=0.5)
            # Broken outer guardrail post starting STRICTLY at deck cross-bearer (dz-16 -> ZERO dangling tails!)
            ph = rng.uniform(75.0, 124.0) if bi not in (0, n_bays) else rng.uniform(48.0, 84.0)
            add_beam_ue(bm, (x_edge + side * 10.0, y, dz - 16.0), (x_edge + side * 10.0, y, dz + ph), 15.0, 15.0, mat_idx=0, bevel_cm=0.4)
            # Hanging iron chain brace from ceiling/upper cliff on outer posts
            if bi in (1, 3):
                hp_up, _, _, _ = vdb_bvh.ray_cast(Vector((x_edge, y, dz + 50.0)), Vector((0.0, 0.0, 1.0)), 2200.0)
                if hp_up is not None and hp_up.z < 1950.0:
                    add_chain_span(bm, (x_edge + side * 10.0, y, dz + 10.0), (x_edge + side * 10.0, y, hp_up.z + 25.0),
                                   link_r=3.6, segs=6, mat_idx=2, sag_cm=2.0)

        # Jagged broken deck planks & snapped handrail rails between bays
        for bi in range(n_bays):
            if bi == 2 and side < 0:
                continue  # Dramatic collapsed center gap on West upper gallery!
            ya, yb = ys[bi], ys[bi + 1]
            xa_e = wall_xs[bi] - side * gw
            xb_e = wall_xs[bi + 1] - side * gw
            # Longitudinal edge stringer
            add_beam_ue(bm, (xa_e + side * 16.0, ya, dz - 22.0), (xb_e + side * 16.0, yb, dz - 22.0), 18.0, 20.0, mat_idx=0, bevel_cm=0.4)
            # Broken handrail
            if bi % 2 == 0:
                add_beam_ue(bm, (xa_e + side * 10.0, ya, dz + 88.0), (xb_e + side * 10.0, yb, dz + 82.0), 10.0, 12.0, mat_idx=0, bevel_cm=0.3)
            # Individual staggered weathered deck planks (with organic missing/tilted planks!)
            n_pl = 6
            for pi in range(n_pl):
                if rng.random() < 0.16:
                    continue
                t0 = pi / n_pl
                t1 = (pi + 0.88) / n_pl
                yp = _lerp(ya, yb, 0.5 * (t0 + t1))
                w_x = _lerp(wall_xs[bi], wall_xs[bi + 1], 0.5 * (t0 + t1))
                x_e = _lerp(xa_e, xb_e, 0.5 * (t0 + t1))
                p_len = abs(w_x - x_e) + rng.uniform(-25.0, 15.0)
                xc = 0.5 * (w_x + x_e)
                add_box_ue(bm, (xc, yp, dz + 4.0), (p_len, abs(yb - ya) / n_pl * 0.86, 8.0),
                           rot_pyr=(rng.uniform(-2.0, 2.0), rng.uniform(-3.0, 3.0), rng.uniform(-2.5, 2.5)),
                           mat_idx=1, bevel_cm=0.3)

    return export_r12_kit(bm, "SM_CAV_R12_HighBrokenGalleries", fbx_path,
                          ["DarkWood", "DeckPlank", "ScaleIron"], floor_z_fn=sample_z_fn)


# =============================================================================
# 9) SE REWARD GATE ARCHWAY & 360-DEGREE SEAMLESS ROYAL TREASURY VAULT
# =============================================================================
def sculpt_reward_gate_and_vault(fbx_path: Path, sample_z_fn, vdb_bvh=None):
    """Sculpts:
      A) Heavy cut-stone & braced-oak Reward Portcullis Archway at SE wall (6420, -18680, Z=-384)
         with finished inner vault reveal & wide rock-embedded wing walls (ZERO bypass cracks!)
      B) Solid battered cut-stone NW Treasury Bulkhead Wall sealing the VDB gap (Y=-18700..-19350)
      C) 360-degree VDB-raycast cut-stone ashlar dado skirting + 6 vaulted stone wall pilasters & ceiling ribs
      D) Grand South carved arched stone sanctuary niche hugging exact South VDB rock (Y=-20000..-20260)
      E) Monumental centered 3-tier octagonal Royal Treasury Pedestal at (6445, -19540, Z=-342)
         with inlaid AntiqueGold step moldings & flagstone walkway (NO return portal dais!)"""
    bm = bmesh.new()
    # Slots: 0=MineRock, 1=DarkWood, 2=ScaleIron, 3=SapphireVein, 4=AntiqueGold

    gx, gy = REWARD_GATE_XY
    cx_v, cy_v = REWARD_CHEST_XY  # (6445.0, -19540.0) — dead-center treasury focus!
    zg = DAIS_Z                   # -384.0 cm

    def ray_vdb(orig, direction, max_d=1400.0):
        if vdb_bvh is None:
            return None
        hp, _, _, _ = vdb_bvh.ray_cast(Vector(orig), Vector(direction).normalized(), max_d)
        return hp

    # -------------------------------------------------------------------------
    # A) Rough-Hewn Carved Stone & Living Rock-Cliff Reward Gate Archway (clear opening: 344×326 cm!)
    #    Eliminates ALL flat exterior slab planes with multi-layered jagged 3D quarry cliff buttresses
    #    & replaces the cartoon yellow diamond with rugged forged-iron portcullis winch hardware!
    # -------------------------------------------------------------------------
    hw = 172.0
    h_open = 326.0
    for sx in (-1.0, 1.0):
        # Staggered rough-hewn ashlar stone gate jamb quoins (alternating depth & width relief -> authentic quarry craft!)
        for zi in range(7):
            q_w = 132.0 if zi % 2 == 0 else 108.0
            q_y = 156.0 if zi % 2 == 0 else 142.0
            q_dx = 4.0 if zi % 2 == 0 else -6.0
            add_box_ue(bm, (gx + sx * (hw + 56.0 + q_dx), gy + (4.0 if zi % 2 == 0 else -2.0), zg - 45.0 + zi * 58.0),
                       (q_w, q_y, 60.0), mat_idx=0, bevel_cm=2.2)
        # Inner Vault-Side Stepped Ashlar Jamb Return (finished stone framing looking back North from inside Vault!)
        for zi in range(6):
            add_box_ue(bm, (gx + sx * (hw + 38.0), gy - 78.0, zg - 35.0 + zi * 58.0),
                       (86.0 + (10.0 if zi % 2 == 0 else 0.0), 50.0, 60.0), mat_idx=0, bevel_cm=1.8)
        # Recessed solid core wing backing wall (kept slightly back so jagged cliff outcrops dominate the exterior!)
        wing_w = 500.0 if sx < 0 else 560.0
        add_box_ue(bm, (gx + sx * (hw + 6.0 + wing_w * 0.5), gy - 46.0, zg + 225.0),
                   (wing_w, 190.0, 610.0), mat_idx=0, bevel_cm=2.2)
        # Multi-tiered jagged 3D sculpted quarry rock-cliff buttresses & stratified ledges across ENTIRE exterior wing!
        wing_outcrops = [
            # (dx_from_jamb, dy_fwd, dz_from_zg, rx, ry, rz, yaw_d, pitch_d, seed_off)
            (165.0,  62.0,  45.0, 128.0,  78.0, 145.0,  10.0 * sx,  -6.0, 11),
            (335.0,  86.0,  75.0, 145.0,  94.0, 185.0, -14.0 * sx,   4.0, 23),
            (475.0,  98.0, 140.0, 140.0, 102.0, 225.0,  12.0 * sx,  -5.0, 37),
            (195.0,  74.0, 245.0, 138.0,  86.0, 155.0,  -8.0 * sx,   8.0, 51),
            (365.0,  92.0, 325.0, 155.0,  98.0, 195.0,  16.0 * sx,  -7.0, 67),
            (225.0,  82.0, 445.0, 150.0,  95.0, 175.0, -11.0 * sx,   6.0, 83),
            (430.0, 104.0, 495.0, 165.0, 108.0, 210.0,   9.0 * sx,  -8.0, 97),
            # Grounded base talus rock skirts anchoring wing cliffs into arena rock floor
            (245.0, 102.0, -12.0, 115.0,  74.0,  66.0,  18.0 * sx,   3.0, 113),
            (420.0, 118.0, -16.0, 130.0,  86.0,  78.0, -15.0 * sx,   5.0, 127),
        ]
        for dx_o, dy_o, dz_o, rx_o, ry_o, rz_o, yw_o, pt_o, sd_o in wing_outcrops:
            add_cliff_relief_ledge_ue(
                bm,
                (gx + sx * (hw + 42.0 + dx_o), gy + dy_o, zg + dz_o),
                (rx_o, ry_o, rz_o), (pt_o, yw_o, 0.0),
                seed=(9100 if sx < 0 else 9400) + sd_o, mat_idx=0, strata_amp=0.22,
            )
        # Inner forged-iron portcullis guide tracks
        add_box_ue(bm, (gx + sx * (hw - 4.0), gy, zg + h_open * 0.5),
                   (16.0, 32.0, h_open + 44.0), mat_idx=2, bevel_cm=0.3)

    # Recessed solid crown lintel & FULL-HEIGHT upper backing core (seals 100% into high VDB ceiling, 0% leak!)
    add_box_ue(bm, (gx, gy - 18.0, zg + h_open + 28.0), (hw * 2.0 + 560.0, 165.0, 68.0), mat_idx=0, bevel_cm=2.2)
    add_box_ue(bm, (gx, gy - 44.0, zg + h_open + 375.0), (hw * 2.0 + 760.0, 215.0, 640.0), mat_idx=0, bevel_cm=2.5)
    # Sculpted jagged stratified rock cliff brow & overhanging crag shelves burying ALL upper flat planes!
    upper_brow_outcrops = [
        # (dx_from_gx, dy_fwd, dz_above_open, rx, ry, rz, yaw_d, pitch_d, seed_off)
        (-360.0,  76.0,  95.0, 165.0,  88.0, 110.0,  -9.0,  8.0, 201),
        (-135.0,  86.0, 115.0, 160.0,  92.0, 108.0,   7.0, 12.0, 213),
        (  95.0,  82.0, 105.0, 158.0,  88.0, 104.0, -11.0,  9.0, 229),
        ( 335.0,  88.0, 120.0, 175.0,  96.0, 118.0,  13.0, -6.0, 241),
        (-285.0, 102.0, 265.0, 195.0, 108.0, 155.0,  11.0, -8.0, 257),
        ( -15.0, 112.0, 285.0, 210.0, 116.0, 165.0,  -6.0, 10.0, 271),
        ( 275.0,  98.0, 275.0, 190.0, 104.0, 152.0,   8.0, -7.0, 283),
        (-195.0, 115.0, 465.0, 225.0, 118.0, 185.0, -14.0,  6.0, 299),
        ( 165.0, 118.0, 475.0, 230.0, 122.0, 192.0,  12.0, -9.0, 311),
    ]
    for dx_b, dy_b, dz_b, rx_b, ry_b, rz_b, yw_b, pt_b, sd_b in upper_brow_outcrops:
        add_cliff_relief_ledge_ue(
            bm,
            (gx + dx_b, gy + dy_b, zg + h_open + dz_b),
            (rx_b, ry_b, rz_b), (pt_b, yw_b, 0.0),
            seed=9700 + sd_b, mat_idx=0, strata_amp=0.24,
        )
    # Staggered carved stone arch voussoir blocks directly over the portcullis lintel (frames doorway crisply!)
    for vi in range(5):
        vx_l = gx + _lerp(-155.0, 155.0, vi / 4.0)
        vz_l = zg + h_open + 44.0 + (10.0 if vi == 2 else (4.0 if vi in (1, 3) else 0.0))
        add_box_ue(bm, (vx_l, gy + 58.0, vz_l), (76.0 if vi != 2 else 68.0, 56.0, 52.0 if vi != 2 else 66.0),
                   mat_idx=0, bevel_cm=2.2)
    # Outer (Boss Arena side) & Inner (Treasury Vault side) heavy oak lintel beams + authentic FORGED-IRON
    # portcullis winch-sheave keystone hardware & bolted oak corbel brackets (ZERO cartoon yellow diamond!)
    for fy, sgn in ((gy + 76.0, 1.0), (gy - 88.0, -1.0)):
        add_box_ue(bm, (gx, fy, zg + h_open + 18.0), (hw * 2.0 + 96.0, 26.0, 34.0), mat_idx=1, bevel_cm=0.7)
        # Heavy riveted forged-iron center portcullis winch housing & vertical clamp straps (gritty iron, NO gold diamond!)
        add_box_ue(bm, (gx, fy + sgn * 8.0, zg + h_open + 18.0), (62.0, 18.0, 44.0), mat_idx=2, bevel_cm=0.4)
        add_box_ue(bm, (gx, fy + sgn * 15.0, zg + h_open + 18.0), (34.0, 10.0, 52.0), mat_idx=2, bevel_cm=0.4)
        add_cyl_ue(bm, (gx - 18.0, fy + sgn * 18.0, zg + h_open + 18.0),
                   (gx + 18.0, fy + sgn * 18.0, zg + h_open + 18.0), 8.5, 8.5, segs=10, mat_idx=2)
        for sx_c in (-1.0, 1.0):
            # Forged-iron reinforcement bands near lintel ends + heavy oak knee corbels supporting the lintel
            add_box_ue(bm, (gx + sx_c * (hw - 8.0), fy + sgn * 2.0, zg + h_open + 18.0),
                       (18.0, 32.0, 40.0), mat_idx=2, bevel_cm=0.3)
            add_beam_ue(bm, (gx + sx_c * (hw + 14.0), fy, zg + h_open - 44.0),
                        (gx + sx_c * (hw - 42.0), fy, zg + h_open + 8.0), 20.0, 20.0, mat_idx=1, bevel_cm=0.5)
    # Flush cut-stone threshold sill & smooth 2-step ramp connecting arena (-420) up to Reward Gate (-384)!
    for si, (ys, zs) in enumerate([(-18380.0, ARENA_Z + 12.0), (-18475.0, ARENA_Z + 24.0), (-18620.0, DAIS_Z)]):
        add_box_ue(bm, (gx, ys, zs - 45.0), (410.0, 130.0 if si < 2 else 235.0, 90.0), mat_idx=0, bevel_cm=1.5)

    # -------------------------------------------------------------------------
    # B) SOLID BATTERED CUT-STONE NW TREASURY BULKHEAD WALL
    #    Completely seals the VDB opening between Gate West Jamb (6240,-18700) & West VDB Rock (5830,-19360)!
    # -------------------------------------------------------------------------
    p_nw0 = Vector((6238.0, -18700.0, 0.0))
    p_nw1 = Vector((5828.0, -19370.0, 0.0))
    d_nw = p_nw1 - p_nw0
    L_nw = d_nw.length
    t_nw = d_nw.normalized()
    yaw_nw = math.degrees(math.atan2(d_nw.y, d_nw.x))
    n_nw_in = Vector((-t_nw.y, t_nw.x, 0.0))   # Points SE into Vault (+0.85, -0.52)
    if n_nw_in.dot(Vector((cx_v - 6033.0, cy_v - (-19035.0), 0.0))) < 0.0:
        n_nw_in = -n_nw_in
    n_nw_out = -n_nw_in

    # Continuous solid stepped backing stone bulkhead rising solidly to Z=+600cm across entire NW span!
    n_nw_seg = 5
    for si in range(n_nw_seg):
        tm = (si + 0.5) / n_nw_seg
        pm = p_nw0.lerp(p_nw1, tm)
        seg_len = L_nw / n_nw_seg + 78.0
        z_top_nw = 600.0
        z_bot_nw = zg - 95.0
        h_nw = z_top_nw - z_bot_nw
        # Deep solid backing core (230 cm thick pushed outward into rock/monolith cavity -> 0% crack!)
        c_core = pm + n_nw_out * 96.0
        add_box_ue(bm, (c_core.x, c_core.y, 0.5 * (z_bot_nw + z_top_nw)),
                   (seg_len, 230.0, h_nw), rot_pyr=(0.0, yaw_nw, 0.0), mat_idx=0, bevel_cm=2.2)
        # Battered interior stone dado plinth + mid-height chamfered stone coping string-course!
        c_plinth = pm + n_nw_in * 14.0
        add_box_ue(bm, (c_plinth.x, c_plinth.y, zg + 20.0),
                   (seg_len, 46.0, 150.0), rot_pyr=(0.0, yaw_nw, 0.0), mat_idx=0, bevel_cm=1.8)
        add_box_ue(bm, (c_plinth.x + n_nw_in.x * 10.0, c_plinth.y + n_nw_in.y * 10.0, zg + 136.0),
                   (seg_len + 10.0, 54.0, 24.0), rot_pyr=(0.0, yaw_nw, 0.0), mat_idx=0, bevel_cm=1.4)
        # Staggered upper cut-stone ashlar dressing blocks on interior face for crisp architectural detail!
        for row in range(4):
            z_row = zg + 188.0 + row * 76.0
            c_ash = pm + n_nw_in * (8.0 if (si + row) % 2 == 0 else 4.0)
            add_box_ue(bm, (c_ash.x, c_ash.y, z_row),
                       (seg_len - 4.0, 32.0, 74.0), rot_pyr=(0.0, yaw_nw, 0.0), mat_idx=0, bevel_cm=1.5)
        # Organic craggy quarry rock outcrops breaking up the interior NW bulkhead wall face!
        c_rk = pm + n_nw_in * 18.0
        add_cliff_relief_ledge_ue(
            bm, (c_rk.x, c_rk.y, zg + 295.0 + (45.0 if si % 2 == 0 else -30.0)),
            (seg_len * 0.56, 38.0, 145.0), (0.0, yaw_nw, 0.0),
            seed=9810 + si * 19, mat_idx=0, strata_amp=0.20,
        )
        # Heavy dark forged-iron wall tie-anchor plates (replaces cartoon yellow diamond badges!)
        if si in (1, 3):
            c_tie = pm + n_nw_in * 24.0
            add_box_ue(bm, (c_tie.x, c_tie.y, zg + 225.0),
                       (34.0, 12.0, 88.0), rot_pyr=(0.0, yaw_nw, 0.0), mat_idx=0, bevel_cm=1.2)
            add_box_ue(bm, (c_tie.x + n_nw_in.x * 6.0, c_tie.y + n_nw_in.y * 6.0, zg + 225.0),
                       (12.0, 8.0, 54.0), rot_pyr=(0.0, yaw_nw, 0.0), mat_idx=2, bevel_cm=0.3)
            add_box_ue(bm, (c_tie.x + n_nw_in.x * 6.0, c_tie.y + n_nw_in.y * 6.0, zg + 225.0),
                       (34.0, 8.0, 12.0), rot_pyr=(0.0, yaw_nw, 0.0), mat_idx=2, bevel_cm=0.3)

    # Engaged cut-stone pier buttressing the NW Bulkhead midpoint (reaches Z=+600 solidly into ceiling!)
    p_nw_mid = p_nw0.lerp(p_nw1, 0.50) + n_nw_in * 26.0
    z_mc = 600.0
    add_box_ue(bm, (p_nw_mid.x, p_nw_mid.y, 0.5 * (zg - 85.0 + z_mc)),
               (82.0, 94.0, z_mc - (zg - 85.0)), rot_pyr=(0.0, yaw_nw, 0.0), mat_idx=0, bevel_cm=1.8)
    add_box_ue(bm, (p_nw_mid.x, p_nw_mid.y, zg + 142.0),
               (92.0, 102.0, 22.0), rot_pyr=(0.0, yaw_nw, 0.0), mat_idx=0, bevel_cm=1.4)

    # -------------------------------------------------------------------------
    # C) 360-DEGREE VDB-RAYCAST CUT-STONE ASHLAR DADO SKIRTING (EAST, SOUTH-CORNERS, WEST)
    #    Eliminates every jagged cave-wall-to-floor crease around the entire treasury perimeter!
    # -------------------------------------------------------------------------
    # Sweep angles around Vault center (cx_v, cy_v) covering East (+X), South (-Y), and West (-X) rock walls:
    # Angle 0 = East (+X), -90 = South (-Y), -180/+180 = West (-X), +90 = North (Gate & NW Bulkhead)
    # Cover deg = +66 deg (NE gate shoulder) sweeping clockwise down to -204 deg (NW junction with NW Bulkhead!)
    n_dado = 26
    ang_start = math.radians(66.0)
    ang_end   = math.radians(-204.0)
    dado_pts = []
    for i in range(n_dado + 1):
        a = _lerp(ang_start, ang_end, i / n_dado)
        dx, dy = math.cos(a), math.sin(a)
        hp_lo = ray_vdb((cx_v, cy_v, zg + 55.0), (dx, dy, 0.0), 950.0)
        hp_hi = ray_vdb((cx_v, cy_v, zg + 165.0), (dx, dy, 0.0), 950.0)
        if hp_lo is not None and hp_hi is not None:
            r_hit = min(math.hypot(hp_lo.x - cx_v, hp_lo.y - cy_v),
                        math.hypot(hp_hi.x - cx_v, hp_hi.y - cy_v))
        elif hp_lo is not None:
            r_hit = math.hypot(hp_lo.x - cx_v, hp_lo.y - cy_v)
        else:
            r_hit = 580.0
        r_hit = _clamp(r_hit, 460.0, 680.0)
        dado_pts.append(Vector((cx_v + dx * r_hit, cy_v + dy * r_hit, 0.0)))

    for i in range(n_dado):
        pa, pb = dado_pts[i], dado_pts[i + 1]
        dv = pb - pa
        seg_l = dv.length
        if seg_l < 15.0:
            continue
        mid = 0.5 * (pa + pb)
        yaw_s = math.degrees(math.atan2(dv.y, dv.x))
        # Outward normal away from vault center (cx_v, cy_v)
        n_out = Vector((mid.x - cx_v, mid.y - cy_v, 0.0)).normalized()
        # Skip the center South Niche bay (handled with higher-detail carved sanctuary arch below!)
        if mid.y < -19920.0 and abs(mid.x - cx_v) < 235.0:
            continue
        # Embed +125 cm deep INTO VDB rock wall and project ~26 cm cleanly into chamber for crisp grounded skirting!
        c_dado = mid + n_out * 48.0
        add_box_ue(bm, (c_dado.x, c_dado.y, zg + 24.0),
                   (seg_l + 32.0, 152.0, 212.0), rot_pyr=(0.0, yaw_s, 0.0), mat_idx=0, bevel_cm=2.0)
        # Projecting chamfered cut-stone dado coping ledge at Z = zg + 134 cm (-250 cm)
        c_cop = mid + n_out * 36.0
        add_box_ue(bm, (c_cop.x, c_cop.y, zg + 134.0),
                   (seg_l + 34.0, 156.0, 22.0), rot_pyr=(0.0, yaw_s, 0.0), mat_idx=0, bevel_cm=1.4)
        # Grounded floor-contact plinth curb at Z = zg - 24..+18 cm (buried 62cm below floor!)
        c_curb = mid + n_out * 32.0
        add_box_ue(bm, (c_curb.x, c_curb.y, zg - 24.0),
                   (seg_l + 30.0, 154.0, 86.0), rot_pyr=(0.0, yaw_s, 0.0), mat_idx=0, bevel_cm=1.5)

    # -------------------------------------------------------------------------
    # D) 6 VAULTED CUT-STONE WALL PILASTERS & CEILING RIBS (SEAMLESSLY INTERLOCKED AT CAPITAL!)
    # -------------------------------------------------------------------------
    rib_specs = [
        # (side_x: -1=West/+1=East, y_pos)
        (-1.0, -19380.0), (-1.0, -19630.0), (-1.0, -19860.0),
        ( 1.0, -19100.0), ( 1.0, -19460.0), ( 1.0, -19820.0),
    ]
    for sx, ry in rib_specs:
        # Sample rock X at BOTH lower wall & capital height and pull pier slightly inside the narrower of the two
        # so the entire pier shaft & capital stay crisp and NEVER pinch behind overhanging rock!
        hp_lo = ray_vdb((cx_v, ry, zg + 70.0), (sx, 0.0, 0.0), 900.0)
        hp_hi = ray_vdb((cx_v, ry, zg + 230.0), (sx, 0.0, 0.0), 900.0)
        xs_w = [h.x for h in (hp_lo, hp_hi) if h is not None]
        if xs_w:
            wx = min(xs_w) if sx > 0 else max(xs_w)
        else:
            wx = cx_v + sx * 560.0
        # Broad grounded base stone plinth + deep rock-embedded engaged vertical wall pier (+145cm into VDB rock!)
        px_pier = wx + sx * 48.0
        add_box_ue(bm, (px_pier - sx * 14.0, ry, zg - 12.0), (174.0, 108.0, 134.0), mat_idx=0, bevel_cm=1.8)
        add_box_ue(bm, (px_pier, ry, zg + 148.0), (168.0, 88.0, 290.0), mat_idx=0, bevel_cm=1.8)
        # Carved stone capital abacus + weathered dark forged-iron collar band (no cartoon yellow stripes!)
        add_box_ue(bm, (px_pier - sx * 10.0, ry, zg + 266.0), (164.0, 98.0, 28.0), mat_idx=0, bevel_cm=1.5)
        add_box_ue(bm, (px_pier - sx * 18.0, ry, zg + 250.0), (146.0, 94.0, 10.0), mat_idx=2, bevel_cm=0.25)

        # Curved vaulted stone ceiling rib starting DEEP INSIDE the pilaster capital core (zg + 222 -> ZERO gap!)
        # and burying solidly +85cm into the curved VDB dome ceiling all the way up!
        prev_pt = Vector((wx + sx * 18.0, ry, zg + 222.0))
        for k in range(1, 5):
            tk = k / 4.0
            rx_k = _lerp(wx - sx * 22.0, cx_v + sx * 130.0, tk)
            hp_c = ray_vdb((rx_k, ry, zg + 120.0), (0.0, 0.0, 1.0), 1100.0)
            rz_k = (hp_c.z + 28.0) if hp_c is not None else (zg + 265.0 + 360.0 * math.sin(tk * math.pi * 0.5))
            cur_pt = Vector((rx_k, ry, rz_k))
            add_beam_ue(bm, (prev_pt.x, prev_pt.y, prev_pt.z + 20.0),
                        (cur_pt.x, cur_pt.y, cur_pt.z + 20.0), 64.0, 104.0, mat_idx=0, bevel_cm=1.6)
            prev_pt = cur_pt

    # -------------------------------------------------------------------------
    # E) GRAND SOUTH CARVED ARCHED TREASURY SANCTUARY NICHE (ZERO 133cm REAR GAP!)
    #    Hugs real South VDB rock at Y=-20060..-20120 and backs solidly to Y=-20270!
    # -------------------------------------------------------------------------
    ny_front = -19995.0
    # Solid continuous cut-stone sanctuary backing wall + sculpted rough rocky cliff relief behind arch!
    add_box_ue(bm, (cx_v, -20140.0, zg + 195.0), (610.0, 275.0, 565.0), mat_idx=0, bevel_cm=2.2)
    for idx_sr, (dx_s, dz_s, rx_s, ry_s, rz_s) in enumerate([
        (-135.0, 235.0, 118.0, 44.0, 132.0), (135.0, 235.0, 118.0, 44.0, 132.0),
        (   0.0, 315.0, 145.0, 46.0, 128.0), (-265.0, 355.0, 115.0, 58.0, 165.0),
        ( 265.0, 355.0, 115.0, 58.0, 165.0),
    ]):
        add_cliff_relief_ledge_ue(
            bm, (cx_v + dx_s, ny_front - 32.0, zg + dz_s),
            (rx_s, ry_s, rz_s), (0.0, 0.0, 0.0), seed=9910 + idx_sr * 29, mat_idx=0, strata_amp=0.22,
        )
    # Recessed dark-stone inner sanctuary back dado & carved stone altar cornice directly behind the Treasure Chest!
    add_box_ue(bm, (cx_v, ny_front - 35.0, zg + 55.0), (470.0, 68.0, 210.0), mat_idx=0, bevel_cm=1.8)
    add_box_ue(bm, (cx_v, ny_front - 18.0, zg + 166.0), (485.0, 76.0, 26.0), mat_idx=0, bevel_cm=1.5)
    # Grounded dark forged-iron cornice band (NO glowing yellow line!)
    add_box_ue(bm, (cx_v, ny_front + 20.0, zg + 166.0), (432.0, 10.0, 13.0), mat_idx=2, bevel_cm=0.3)

    # Flanking carved stone sanctuary columns (X = cx_v ± 232, Y = -19990)
    arch_r = 228.0
    arch_z0 = zg + 262.0  # -122 cm
    for sx in (-1.0, 1.0):
        px_c = cx_v + sx * arch_r
        # Base plinth + stepped shaft + carved capital + forged-iron collar band
        add_box_ue(bm, (px_c, ny_front + 6.0, zg - 12.0), (112.0, 128.0, 130.0), mat_idx=0, bevel_cm=1.8)
        for zi in range(5):
            add_box_ue(bm, (px_c, ny_front + 2.0, zg + 65.0 + zi * 46.0),
                       (88.0 + (8.0 if zi % 2 == 0 else 0.0), 104.0, 48.0), mat_idx=0, bevel_cm=1.5)
        add_box_ue(bm, (px_c, ny_front + 8.0, arch_z0 - 8.0), (108.0, 122.0, 28.0), mat_idx=0, bevel_cm=1.5)
        add_box_ue(bm, (px_c, ny_front + 14.0, arch_z0 - 24.0), (98.0, 114.0, 11.0), mat_idx=2, bevel_cm=0.3)

    # 12-Voussoir Carved Semicircular Sanctuary Arch + Dark Forged-Iron Soffit Band (ZERO glowing yellow circle!)
    n_arch = 12
    for vi in range(n_arch):
        am = math.pi * ((vi + 0.5) / n_arch)
        ca, sa = math.cos(am), math.sin(am)
        vx = cx_v + (arch_r + 22.0) * ca
        vz = arch_z0 + (arch_r + 22.0) * sa
        arch_pitch = math.degrees(am) - 90.0
        add_box_ue(bm, (vx, ny_front + 4.0, vz), (74.0, 118.0, 68.0),
                   rot_pyr=(arch_pitch, 0.0, 0.0), mat_idx=0, bevel_cm=1.6)
        # Dark forged-iron arch soffit band (realistic medieval stonework, ZERO neon yellow arch outline!)
        vxi = cx_v + (arch_r - 12.0) * ca
        vzi = arch_z0 + (arch_r - 12.0) * sa
        add_box_ue(bm, (vxi, ny_front + 22.0, vzi), (66.0, 16.0, 13.0),
                   rot_pyr=(arch_pitch, 0.0, 0.0), mat_idx=2, bevel_cm=0.3)
    # Carved Rough-Hewn Stone Keystone + Forged-Iron Clasp at arch apex (NO cartoon yellow diamond!)
    add_box_ue(bm, (cx_v, ny_front + 42.0, arch_z0 + arch_r + 22.0), (54.0, 32.0, 74.0), mat_idx=0, bevel_cm=1.8)
    add_box_ue(bm, (cx_v, ny_front + 58.0, arch_z0 + arch_r + 22.0), (22.0, 10.0, 48.0), mat_idx=2, bevel_cm=0.35)

    # Subtle grounded cold sapphire mineral druzy clusters tucked cleanly into outer South corner rock pockets
    # (creates crisp cool-sapphire vs warm-gold treasury framing without ever floating!)
    for p0, p1, rad in [
        ((cx_v - 348.0, -19925.0, zg - 18.0), (cx_v - 312.0, -19870.0, zg + 118.0), 17.0),
        ((cx_v - 310.0, -19945.0, zg - 18.0), (cx_v - 285.0, -19895.0, zg +  82.0), 13.0),
        ((cx_v + 345.0, -19920.0, zg - 18.0), (cx_v + 310.0, -19865.0, zg + 115.0), 16.5),
        ((cx_v + 305.0, -19940.0, zg - 18.0), (cx_v + 280.0, -19892.0, zg +  78.0), 12.5),
    ]:
        add_crystal_prism_ue(bm, p0, p1, rad, sides=6, mat_idx=3)

    # -------------------------------------------------------------------------
    # F) MONUMENTAL CENTERED 3-TIER OCTAGONAL ROYAL TREASURY PEDESTAL & WALKWAY
    #    Centered at REWARD_CHEST_XY = (6445, -19540), Top Z = DAIS_Z + 42 = -342.0 cm!
    #    (Return Portal & old right dais REMOVED per stage-boss specification!)
    # -------------------------------------------------------------------------
    # Tier 1 (+16cm), Tier 2 (+14cm), Tier 3 (+12cm) -> smooth walk-up steps to Z = -342.0 cm!
    add_oct_prism_ue(bm, cx_v, cy_v, zg - 88.0, zg + 16.0, 218.0, 204.0, segs=8, mat_idx=0)
    add_oct_prism_ue(bm, cx_v, cy_v, zg + 14.0, zg + 30.0, 178.0, 168.0, segs=8, mat_idx=0)
    add_oct_prism_ue(bm, cx_v, cy_v, zg + 28.0, zg + 42.0, 140.0, 132.0, segs=8, mat_idx=0)

    # Heavy dark forged-iron octagonal binding bands & corner clamps around Tier 2 & Tier 3 stone pedestal
    # (keeps pedestal grounded medieval masonry so ONLY the relic chest carries gilded gold ornamentation!)
    for r_ring, z_ring, t_w, t_h in ((167.5, zg + 29.0, 6.5, 4.8), (131.5, zg + 41.0, 7.2, 5.2)):
        for k in range(8):
            a0 = math.radians(22.5 + k * 45.0)
            a1 = math.radians(22.5 + (k + 1) * 45.0)
            p0 = (cx_v + r_ring * math.cos(a0), cy_v + r_ring * math.sin(a0), z_ring)
            p1 = (cx_v + r_ring * math.cos(a1), cy_v + r_ring * math.sin(a1), z_ring)
            add_beam_ue(bm, p0, p1, t_w, t_h, mat_idx=2, bevel_cm=0.25)
            add_box_ue(bm, (p0[0], p0[1], z_ring - 1.5), (14.0, 14.0, 10.0),
                       rot_pyr=(0.0, math.degrees(a0), 0.0), mat_idx=2, bevel_cm=0.25)

    # Processional flush cut-stone walkway flagstones leading straight from Reward Gate to Royal Pedestal!
    walk_ys = [-18790.0, -18920.0, -19050.0, -19180.0, -19300.0]
    for wi, wy in enumerate(walk_ys):
        wx_c = _lerp(gx, cx_v, (wi + 0.5) / len(walk_ys))
        # Main central stone flagstone slab flush at zg + 2.5 cm (embedded -44cm into floor!)
        add_box_ue(bm, (wx_c, wy, zg - 21.0), (224.0, 118.0, 47.0), mat_idx=0, bevel_cm=1.6)
        # Grounded dark forged-iron runner strips framing the flagstone walkway cleanly
        for sx in (-1.0, 1.0):
            add_box_ue(bm, (wx_c + sx * 102.0, wy, zg + 1.8), (12.0, 106.0, 2.8), mat_idx=2, bevel_cm=0.25)

    return export_r12_kit(bm, "SM_CAV_R12_RewardGateArchAndVault", fbx_path,
                          ["MineRock", "DarkWood", "ScaleIron", "SapphireVein", "AntiqueGold"],
                          floor_z_fn=sample_z_fn)


# =============================================================================
# 10) DEDICATED FULL-HEIGHT 3.44m x 3.32m FORGED-IRON REWARD PORTCULLIS LEAF
#     Local origin at bottom-center (0, 0, 0) so ADungeonBossEncounter::ConfigureRewardExit
#     can slide it vertically straight up (+325 cm) on Boss defeat with ZERO jump-over gap!
# =============================================================================
def sculpt_reward_portcullis_leaf(fbx_path: Path):
    """Sculpts a heavy full-height (344 cm wide × 336 cm tall) riveted forged-iron & oak-framed
    portcullis gate leaf centered at local (0, 0, 0..336 cm) — 100% seals the SE Reward Gate!"""
    bm = bmesh.new()
    # Slots: 0=ScaleIron, 1=DarkWood
    W = 344.0
    H = 336.0
    # Heavy outer forged-iron perimeter frame + oak backing stiles
    add_box_ue(bm, (-W * 0.5 + 8.0, 0.0, H * 0.5), (16.0, 18.0, H), mat_idx=0, bevel_cm=0.4)
    add_box_ue(bm, ( W * 0.5 - 8.0, 0.0, H * 0.5), (16.0, 18.0, H), mat_idx=0, bevel_cm=0.4)
    add_box_ue(bm, (0.0, 0.0, H - 10.0), (W, 20.0, 20.0), mat_idx=0, bevel_cm=0.4)
    add_box_ue(bm, (0.0, 0.0, 22.0), (W, 18.0, 16.0), mat_idx=0, bevel_cm=0.4)
    # 4 heavy horizontal forged-iron crossbars with central oak reinforcement timber
    for hz in (92.0, 168.0, 244.0, 306.0):
        add_box_ue(bm, (0.0, 0.0, hz), (W - 12.0, 16.0, 12.0), mat_idx=0, bevel_cm=0.3)
    add_box_ue(bm, (0.0, -5.0, 168.0), (W - 24.0, 14.0, 24.0), mat_idx=1, bevel_cm=0.4)
    # 15 tightly spaced vertical forged-iron portcullis bars (~21cm gap -> 100% capsule-proof!) + bottom drop spikes!
    n_bars = 15
    for i in range(n_bars):
        bx = _lerp(-W * 0.5 + 24.0, W * 0.5 - 24.0, i / (n_bars - 1))
        add_cyl_ue(bm, (bx, 0.0, 16.0), (bx, 0.0, H - 8.0), 4.2, 4.2, segs=8, mat_idx=0)
        add_cyl_ue(bm, (bx, 0.0, 18.0), (bx, 0.0, -4.0), 5.0, 0.8, segs=6, mat_idx=0)
        for hz in (92.0, 168.0, 244.0):
            add_box_ue(bm, (bx, 0.0, hz), (12.0, 20.0, 16.0), mat_idx=0, bevel_cm=0.2)

    return export_r12_kit(bm, "SM_CAV_R12_RewardPortcullisLeaf", fbx_path,
                          ["ScaleIron", "DarkWood"], floor_z_fn=lambda _x, _y: 0.0)


# =============================================================================
# 11) HERO ROYAL MINE-LORD GOLDEN BOSS TREASURE CHEST (SM_CAV_R12_BossTreasureChest)
#     Local origin at bottom-center (0, 0, 0), front lock crest facing +Y (North toward player!)
#     Unmistakable at-a-glance silhouette: ornate 24K antique-gold straps, 76+ 3D gold dome rivets,
#     claw feet, royal shield lock escutcheon, golden crown spine crest, 3D gold ring side handles,
#     and parted vaulted lid revealing a self-luminous molten-gold inner treasure fissure!
# =============================================================================
def sculpt_boss_treasure_chest(fbx_path: Path):
    """Sculpts the bespoke high-detail Royal Mine-Lord Golden Boss Treasure Chest (~176×106×136 cm)."""
    bm = bmesh.new()
    # Slots: 0=ChestWood (royal oiled walnut), 1=AntiqueGold (2K hammered 24K gold),
    #        2=LuminousGold (self-luminous treasure seam & crown gems), 3=ScaleIron (recessed dark steel contrast)

    W_bot, D_bot = 154.0, 84.0
    W_top, D_top = 166.0, 94.0
    Z_base = 14.0
    Z_rim  = 78.0

    # -------------------------------------------------------------------------
    # 1) Gritty Dark-Fantasy Forged-Iron & Tarnished-Gold Plinth Frame + 4 Heavy Claw Feet (Z = 0..16 cm)
    # -------------------------------------------------------------------------
    # Recessed dark walnut under-plinth (Z = 4..15 cm)
    add_box_ue(bm, (0.0, 0.0, 9.5), (W_bot - 6.0, D_bot - 6.0, 11.0), mat_idx=0, bevel_cm=0.5)
    # Dark forged-iron structural lower frame topped by slim tarnished antique-gold fillet molding!
    add_box_ue(bm, (0.0, 0.0, 11.2), (W_bot + 6.0, D_bot + 6.0, 5.8), mat_idx=3, bevel_cm=0.5)
    add_box_ue(bm, (0.0, 0.0, 15.0), (W_bot + 2.4, D_bot + 2.4, 3.0), mat_idx=1, bevel_cm=0.4)
    # Front/back forged-iron base cartouche with antique-gold stud trim
    for sy in (-1.0, 1.0):
        add_box_ue(bm, (0.0, sy * (D_bot * 0.5 + 3.4), 11.5), (32.0, 3.4, 6.8), mat_idx=3, bevel_cm=0.35)
        add_gold_rivet_ue(bm, (0.0, sy * (D_bot * 0.5 + 5.0), 11.5), (0.0, sy, 0.0), rad_cm=2.2, h_cm=1.8, mat_idx=1)

    # 4 Heavy Forged-Iron & Tarnished-Gold Cast Claw Corner Feet resting dead-flush at Z = 0.0 cm!
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            fx = sx * (W_bot * 0.5 - 2.0)
            fy = sy * (D_bot * 0.5 - 2.0)
            yaw_f = math.degrees(math.atan2(sy, sx))
            add_box_ue(bm, (fx + sx * 4.5, fy + sy * 4.5, 1.2), (19.5, 15.5, 2.4),
                       rot_pyr=(0.0, yaw_f, 0.0), mat_idx=3, bevel_cm=0.2)
            # Heavy dark forged-iron corner ankle housing with gilded upper cuff collar
            add_box_ue(bm, (fx + sx * 3.0, fy + sy * 3.0, 9.5), (20.0, 16.0, 15.0),
                       rot_pyr=(0.0, yaw_f, 0.0), mat_idx=3, bevel_cm=0.8)
            add_box_ue(bm, (fx + sx * 1.2, fy + sy * 1.2, 16.6), (22.0, 18.0, 4.6),
                       rot_pyr=(0.0, yaw_f, 0.0), mat_idx=1, bevel_cm=0.5)
            for da in (-24.0, 0.0, 24.0):
                ang = math.radians(yaw_f + da)
                tx = fx + sx * 3.5 + math.cos(ang) * 9.0
                ty = fy + sy * 3.5 + math.sin(ang) * 9.0
                add_box_ue(bm, (tx, ty, 4.4), (8.8, 4.2, 6.0),
                           rot_pyr=(14.0, yaw_f + da, 0.0), mat_idx=3, bevel_cm=0.55)

    # -------------------------------------------------------------------------
    # 2) Battered Individually Planked Smoked-Walnut Coffer Body (Z = 15..78 cm)
    # -------------------------------------------------------------------------
    add_box_ue(bm, (0.0, 0.0, 46.5), (W_bot - 12.0, D_bot - 12.0, 61.0), mat_idx=3, bevel_cm=0.3)

    n_planks = 5
    for pi in range(n_planks):
        t0 = pi / n_planks
        t1 = (pi + 1) / n_planks
        tm = 0.5 * (t0 + t1)
        zp = _lerp(Z_base + 2.0, Z_rim - 4.0, tm)
        ph = ((Z_rim - 6.0) - Z_base) / n_planks - 0.65
        wp = _lerp(W_bot, W_top, tm)
        dp = _lerp(D_bot, D_top, tm)
        for sy in (-1.0, 1.0):
            add_box_ue(bm, (0.0, sy * (dp * 0.5 - 3.0), zp), (wp - 4.0, 6.6, ph), mat_idx=0, bevel_cm=0.45)
        for sx in (-1.0, 1.0):
            add_box_ue(bm, (sx * (wp * 0.5 - 3.0), 0.0, zp), (6.6, dp - 4.0, ph), mat_idx=0, bevel_cm=0.45)

    # Recessed Gothic Forged-Iron & Fine Tarnished-Gold Panel Filigree Framing (replaces cartoon yellow diamonds!)
    for sy in (-1.0, 1.0):
        ym_f = sy * (_lerp(D_bot, D_top, 0.5) * 0.5 + 0.5)
        for bx in (-49.5, 49.5):
            # Forged-iron structural frame rails + slim chased antique-gold inner bead moldings
            add_box_ue(bm, (bx, ym_f, 62.0), (31.0, 2.8, 3.6), mat_idx=3, bevel_cm=0.3)
            add_box_ue(bm, (bx, ym_f, 27.0), (31.0, 2.8, 3.6), mat_idx=3, bevel_cm=0.3)
            add_box_ue(bm, (bx, ym_f + sy * 0.8, 59.5), (27.0, 2.0, 1.6), mat_idx=1, bevel_cm=0.2)
            add_box_ue(bm, (bx, ym_f + sy * 0.8, 29.5), (27.0, 2.0, 1.6), mat_idx=1, bevel_cm=0.2)
            # Vertical forged-iron reinforcing bar with 3 fine antique-gold gothic rosette studs
            add_box_ue(bm, (bx, ym_f + sy * 0.6, 44.5), (5.5, 2.4, 34.0), mat_idx=3, bevel_cm=0.25)
            for zr_s in (34.5, 44.5, 54.5):
                add_gold_rivet_ue(bm, (bx, ym_f + sy * 1.9, zr_s), (0.0, sy, 0.0), rad_cm=2.0, h_cm=1.5, mat_idx=1)

    # Heavy Forged-Iron Upper Coffer Collar Rim with slim Tarnished Antique-Gold Lip Beading (Z = 70.5..78.2 cm)
    add_box_ue(bm, (0.0, 0.0, 73.2), (W_top + 7.2, D_top + 7.2, 6.2), mat_idx=3, bevel_cm=0.5)
    add_box_ue(bm, (0.0, 0.0, 76.6), (W_top + 8.6, D_top + 8.6, 2.0), mat_idx=1, bevel_cm=0.35)
    add_box_ue(bm, (0.0, 0.0, 77.6), (W_top - 4.0, D_top - 4.0, 2.6), mat_idx=3, bevel_cm=0.2)

    # 4 Heavy Forged-Iron Vertical Structural Hoops inlaid with Hammered Antique-Gold Spine Ribs & 3D Gold Rivets!
    strap_xs = (-70.0, -29.0, 29.0, 70.0)
    for sx_pos in strap_xs:
        for sy in (-1.0, 1.0):
            p_lo = Vector((sx_pos, sy * (D_bot * 0.5 + 1.2), Z_base + 1.0))
            p_hi = Vector((sx_pos, sy * (D_top * 0.5 + 1.2), Z_rim - 1.5))
            # Wide dark forged-iron base armor strap (12.0 cm wide -> gritty realistic silhouette!)
            add_beam_ue(bm, p_lo, p_hi, 12.0, 3.6, mat_idx=3, bevel_cm=0.4)
            # Raised hammered antique-gold filigree spine rib (4.8 cm wide -> refined aristocratic gold contrast!)
            add_beam_ue(bm, p_lo + Vector((0, sy * 1.4, 0)), p_hi + Vector((0, sy * 1.4, 0)),
                        4.8, 2.4, mat_idx=1, bevel_cm=0.35)
            for rt in (0.14, 0.38, 0.62, 0.86):
                pr = p_lo.lerp(p_hi, rt) + Vector((0.0, sy * 2.4, 0.0))
                add_gold_rivet_ue(bm, pr, (0.0, sy, 0.0), rad_cm=1.9, h_cm=1.6, mat_idx=1)

    # Heavy Forged-Iron Corner Armor L-Brackets studded with Antique-Gold Rivets!
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            for z_br in (23.5, 63.5):
                tm = (z_br - Z_base) / (Z_rim - Z_base)
                wx_c = sx * (_lerp(W_bot, W_top, tm) * 0.5 + 1.2)
                wy_c = sy * (_lerp(D_bot, D_top, tm) * 0.5 + 1.2)
                add_box_ue(bm, (wx_c - sx * 7.5, wy_c, z_br), (18.0, 4.4, 15.0), mat_idx=3, bevel_cm=0.45)
                add_box_ue(bm, (wx_c, wy_c - sy * 7.5, z_br), (4.4, 18.0, 15.0), mat_idx=3, bevel_cm=0.45)
                add_gold_rivet_ue(bm, (wx_c - sx * 10.5, wy_c + sy * 2.1, z_br), (0.0, sy, 0.0), 1.8, 1.5, mat_idx=1)
                add_gold_rivet_ue(bm, (wx_c + sx * 2.1, wy_c - sy * 10.5, z_br), (sx, 0.0, 0.0), 1.8, 1.5, mat_idx=1)

    # -------------------------------------------------------------------------
    # 3) RADIANT RECESSED MOLTEN-GOLD TREASURE SEAM (Z = 78.0..80.8 cm — living golden inner fissure!)
    # -------------------------------------------------------------------------
    add_box_ue(bm, (0.0, 0.0, 79.4), (W_top - 6.0, D_top - 6.0, 2.7), mat_idx=2, bevel_cm=0.25)

    # -------------------------------------------------------------------------
    # 4) 12-STAVE CURVED VAULTED BARREL-ARCH LID (Z = 80.2..123.5 cm)
    # -------------------------------------------------------------------------
    Z_lid0 = 80.2
    L_lid  = W_top + 2.0  # 168.0 cm
    R_y    = D_top * 0.5  # 47.0 cm
    R_z    = 42.0         # Barrel arch crown reaches Z = 122.2 cm!

    # Lower molded forged-iron & gilded lid skirt rim closing tightly over the thin treasure seam
    add_box_ue(bm, (0.0, 0.0, Z_lid0 + 2.0), (W_top + 9.4, D_top + 9.4, 4.2), mat_idx=3, bevel_cm=0.5)
    add_box_ue(bm, (0.0, 0.0, Z_lid0 + 4.4), (W_top + 7.2, D_top + 7.2, 2.2), mat_idx=1, bevel_cm=0.35)

    # Solid inner dark-iron vaulted lid liner (blocks any sliver between staves)
    n_staves = 12
    for si in range(n_staves):
        a0 = -0.5 * math.pi + math.pi * (si / n_staves)
        a1 = -0.5 * math.pi + math.pi * ((si + 1) / n_staves)
        am = 0.5 * (a0 + a1)
        # Position on elliptical barrel arch (angle 0 = apex +Z, +pi/2 = front +Y, -pi/2 = back -Y)
        cy_s = R_y * math.sin(am)
        cz_s = Z_lid0 + R_z * math.cos(am)
        ny_s = math.sin(am) / R_y
        nz_s = math.cos(am) / R_z
        n_len = math.hypot(ny_s, nz_s)
        ny_s /= n_len; nz_s /= n_len
        # Tangent chord width between a0 and a1
        chord = math.hypot(R_y * (math.sin(a1) - math.sin(a0)), R_z * (math.cos(a1) - math.cos(a0)))
        pitch_d = math.degrees(math.atan2(-ny_s, nz_s))
        # Individual beveled curved walnut barrel stave!
        add_box_ue(bm, (0.0, cy_s, cz_s), (L_lid - 3.0, chord - 0.55, 6.2),
                   rot_pyr=(0.0, 0.0, 0.0), mat_idx=0, bevel_cm=0.0) if False else None
        # Orient stave cleanly using beam/box rotated around X axis (roll in UE)!
        # Let's build exact oriented stave prism along X using local normal (0, ny_s, nz_s) & tangent (0, nz_s, -ny_s)!
        ty_s, tz_s = nz_s, -ny_s
        hw_st = (chord - 0.55) * 0.5
        ht_in, ht_out = -3.4, 3.2
        hx_st = (L_lid - 3.0) * 0.5
        # Create crisp chamfered stave cross-section along X = -hx_st .. +hx_st
        profile = [
            (-hw_st * 0.94, ht_out),
            ( hw_st * 0.94, ht_out),
            ( hw_st,        ht_out - 0.7),
            ( hw_st,        ht_in),
            (-hw_st,        ht_in),
            (-hw_st,        ht_out - 0.7),
        ]
        r_l, r_r = [], []
        for pu, pv in profile:
            py_v = cy_s + ty_s * pu + ny_s * pv
            pz_v = cz_s + tz_s * pu + nz_s * pv
            r_l.append(bm.verts.new((-hx_st * 0.01, -py_v * 0.01, pz_v * 0.01)))
            r_r.append(bm.verts.new(( hx_st * 0.01, -py_v * 0.01, pz_v * 0.01)))
        np_p = len(profile)
        for k in range(np_p):
            kn = (k + 1) % np_p
            f = bm.faces.new((r_l[k], r_r[k], r_r[kn], r_l[kn]))
            f.material_index = 0
            f.smooth = False
        fl = bm.faces.new(tuple(reversed(r_l))); fl.material_index = 0; fl.smooth = False
        fr = bm.faces.new(tuple(r_r));           fr.material_index = 0; fr.smooth = False

    def add_continuous_lid_arch_band(x_center: float, width_x: float, r_in_off: float, r_out_off: float,
                                     n_segs=28, mat_idx=1):
        """Sweeps a single seamless continuous curved 28-segment beveled AntiqueGold hoop band over the vaulted lid
        (ZERO segmented stair-step joints even in tight hero closeups!)."""
        hw = width_x * 0.5
        # Chamfered trapezoidal 6-point cross section in (local_x, radial_offset)
        prof = [
            (-hw,         r_in_off),
            ( hw,         r_in_off),
            ( hw,         r_out_off - 0.65),
            ( hw - 0.85,  r_out_off),
            (-hw + 0.85,  r_out_off),
            (-hw,         r_out_off - 0.65),
        ]
        rings = []
        for k in range(n_segs + 1):
            a = -0.5 * math.pi + math.pi * (k / n_segs)
            sa, ca = math.sin(a), math.cos(a)
            ny = sa / R_y
            nz = ca / R_z
            nl = math.hypot(ny, nz)
            ny /= nl; nz /= nl
            by = R_y * sa
            bz = Z_lid0 + R_z * ca
            ring = []
            for lx, ro in prof:
                px = x_center + lx
                py = by + ny * ro
                pz = bz + nz * ro
                ring.append(bm.verts.new((px * 0.01, -py * 0.01, pz * 0.01)))
            rings.append(ring)
        np_p = len(prof)
        for k in range(n_segs):
            for j in range(np_p):
                jn = (j + 1) % np_p
                f = bm.faces.new((rings[k][j], rings[k][jn], rings[k + 1][jn], rings[k + 1][j]))
                f.material_index = mat_idx
                f.smooth = True
        f0 = bm.faces.new(tuple(reversed(rings[0]))); f0.material_index = mat_idx; f0.smooth = False
        f1 = bm.faces.new(tuple(rings[-1]));          f1.material_index = mat_idx; f1.smooth = False

    # Sculpted Semicircular Walnut End-Tympanums + Continuous Curved Gold Arch Moldings + Gold End Sunburst Bosses!
    for sx in (-1.0, 1.0):
        ex = sx * (L_lid * 0.5 - 2.2)
        vc_end = bm.verts.new((ex * 0.01, 0.0, (Z_lid0 + 2.0) * 0.01))
        rim_v = []
        for k in range(n_staves + 1):
            a = -0.5 * math.pi + math.pi * (k / n_staves)
            py_e = (R_y - 1.5) * math.sin(a)
            pz_e = Z_lid0 + (R_z - 1.5) * math.cos(a)
            rim_v.append(bm.verts.new((ex * 0.01, -py_e * 0.01, pz_e * 0.01)))
        for k in range(n_staves):
            verts_f = (vc_end, rim_v[k], rim_v[k + 1]) if sx > 0 else (vc_end, rim_v[k + 1], rim_v[k])
            f = bm.faces.new(verts_f)
            f.material_index = 0
            f.smooth = False
        # Single continuous curved 28-segment Forged-Iron outer arch band + slim Antique-Gold sunburst ribs!
        add_continuous_lid_arch_band(sx * (L_lid * 0.5 + 0.4), 7.2, -1.0, 5.2, n_segs=28, mat_idx=3)
        add_continuous_lid_arch_band(sx * (L_lid * 0.5 + 0.4), 3.0,  4.2, 6.2, n_segs=28, mat_idx=1)
        for ang_d in (-64.0, -32.0, 0.0, 32.0, 64.0):
            ar = math.radians(ang_d)
            add_beam_ue(bm, (sx * (L_lid * 0.5 - 0.4), 0.0, Z_lid0 + 5.0),
                        (sx * (L_lid * 0.5 - 0.4), (R_y - 4.0) * math.sin(ar), Z_lid0 + (R_z - 4.0) * math.cos(ar)),
                        3.2, 2.8, mat_idx=3, bevel_cm=0.25)
        add_gold_rivet_ue(bm, (sx * (L_lid * 0.5 + 0.4), 0.0, Z_lid0 + 13.0), (sx, 0.0, 0.0), 5.6, 3.2, segs=12, mat_idx=1)

    # 4 Heavy Forged-Iron Barrel Hoop Straps inlaid with Hammered Antique-Gold Center Spine Ribs & Gold Rivets!
    for sx_pos in strap_xs:
        add_continuous_lid_arch_band(sx_pos, 12.6, 1.0, 4.4, n_segs=28, mat_idx=3)
        add_continuous_lid_arch_band(sx_pos,  5.0, 3.8, 6.0, n_segs=28, mat_idx=1)
        for k in (0, 2, 4, 5, 6, 7, 9, 11):
            am = -0.5 * math.pi + math.pi * ((k + 0.5) / n_staves)
            ny_r = math.sin(am) / R_y
            nz_r = math.cos(am) / R_z
            nl = math.hypot(ny_r, nz_r)
            ny_r /= nl; nz_r /= nl
            pr = (sx_pos, R_y * math.sin(am) + ny_r * 5.8, Z_lid0 + R_z * math.cos(am) + nz_r * 5.8)
            add_gold_rivet_ue(bm, pr, (0.0, ny_r, nz_r), rad_cm=1.9, h_cm=1.6, mat_idx=1)

    # 4 Heavy Rear Forged-Iron Barrel Hinges with brass hinge pins
    for sx_pos in strap_xs:
        add_cyl_ue(bm, (sx_pos - 7.5, -(R_y + 3.2), 79.4), (sx_pos + 7.5, -(R_y + 3.2), 79.4), 3.6, 3.6, segs=10, mat_idx=3)
        add_cyl_ue(bm, (sx_pos - 8.5, -(R_y + 3.2), 79.4), (sx_pos + 8.5, -(R_y + 3.2), 79.4), 2.0, 2.0, segs=8, mat_idx=1)
        add_box_ue(bm, (sx_pos, -(R_y + 2.8), 79.4), (11.0, 4.5, 11.0), mat_idx=3, bevel_cm=0.3)

    # Grounded Gothic Forged-Iron Ridge Spine Rail studded with subtle Cast Antique-Gold Finials (ZERO cartoon crown!)
    Z_apex = Z_lid0 + R_z + 4.0  # 126.2 cm
    add_box_ue(bm, (0.0, 0.0, Z_apex), (L_lid + 1.0, 10.2, 4.6), mat_idx=3, bevel_cm=0.7)
    add_box_ue(bm, (0.0, 0.0, Z_apex + 2.6), (L_lid - 4.0, 4.4, 2.2), mat_idx=1, bevel_cm=0.4)
    for rx in (-68.0, -49.0, -29.0, 0.0, 29.0, 49.0, 68.0):
        add_gold_rivet_ue(bm, (rx, 0.0, Z_apex + 3.4), (0.0, 0.0, 1.0), rad_cm=2.8 if rx != 0.0 else 4.2,
                          h_cm=2.8 if rx != 0.0 else 4.4, segs=10, mat_idx=1)

    # -------------------------------------------------------------------------
    # 5) CENTERPIECE REALISTIC GOTHIC FORGED-IRON & TARNISHED-GOLD LOCK ESCUTCHEON (facing +Y!)
    # -------------------------------------------------------------------------
    y_lock = D_top * 0.5 + 3.8  # +50.8 cm

    def add_heraldic_shield_plate(y_back: float, thick: float, scale_w: float, scale_h: float, z_ctr: float, mat_idx: int):
        """Extrudes a true curved Gothic Heraldic Shield contour along +Y with crisp chamfered front rim."""
        pts = [
            (  0.0,  1.00), ( 0.88,  0.94), ( 1.00,  0.76), ( 0.96,  0.22),
            ( 0.78, -0.34), ( 0.44, -0.76), ( 0.00, -1.00), (-0.44, -0.76),
            (-0.78, -0.34), (-0.96,  0.22), (-1.00,  0.76), (-0.88,  0.94),
        ]
        n_p = len(pts)
        r_bk, r_md, r_fr = [], [], []
        for px, pz in pts:
            vx, vz = px * scale_w, z_ctr + pz * scale_h
            vx_c, vz_c = px * (scale_w - 1.0), z_ctr + pz * (scale_h - 1.0)
            r_bk.append(bm.verts.new((vx * 0.01, -(y_back) * 0.01, vz * 0.01)))
            r_md.append(bm.verts.new((vx * 0.01, -(y_back + thick - 0.85) * 0.01, vz * 0.01)))
            r_fr.append(bm.verts.new((vx_c * 0.01, -(y_back + thick) * 0.01, vz_c * 0.01)))
        for i in range(n_p):
            j = (i + 1) % n_p
            f1 = bm.faces.new((r_bk[i], r_bk[j], r_md[j], r_md[i])); f1.material_index = mat_idx; f1.smooth = False
            f2 = bm.faces.new((r_md[i], r_md[j], r_fr[j], r_fr[i])); f2.material_index = mat_idx; f2.smooth = False
        vc_f = bm.verts.new((0.0, -(y_back + thick) * 0.01, z_ctr * 0.01))
        vc_b = bm.verts.new((0.0, -(y_back) * 0.01, z_ctr * 0.01))
        for i in range(n_p):
            j = (i + 1) % n_p
            ff = bm.faces.new((vc_f, r_fr[i], r_fr[j])); ff.material_index = mat_idx; ff.smooth = False
            fb = bm.faces.new((vc_b, r_bk[j], r_bk[i])); fb.material_index = mat_idx; fb.smooth = False

    # Outer Heavy Forged-Iron Gothic Heater Shield + Slim Antique-Gold Bezel Frame + Dark Iron Lock Plate!
    add_heraldic_shield_plate(y_lock - 2.2, 3.2, 21.5, 25.0, 65.5, mat_idx=3)
    add_heraldic_shield_plate(y_lock + 0.6, 1.8, 18.2, 21.6, 65.6, mat_idx=1)
    add_heraldic_shield_plate(y_lock + 1.8, 1.8, 15.2, 18.4, 65.8, mat_idx=3)
    for sx in (-1.0, 1.0):
        add_gold_rivet_ue(bm, (sx * 16.0, y_lock + 2.2, 82.8), (0.0, 1.0, 0.0), 2.0, 1.6, segs=10, mat_idx=1)
        add_gold_rivet_ue(bm, (sx * 15.8, y_lock + 2.2, 60.5), (0.0, 1.0, 0.0), 1.8, 1.5, segs=10, mat_idx=1)
    add_gold_rivet_ue(bm, (0.0, y_lock + 2.2, 43.4), (0.0, 1.0, 0.0), 2.1, 1.7, segs=10, mat_idx=1)
    # Articulated Forged-Iron & Tarnished-Gold Hasp Clasp + Deep Recessed Keyhole + Subtle Amber Relic Medallion!
    add_box_ue(bm, (0.0, y_lock + 2.0, 87.0), (14.0, 3.8, 25.5), rot_pyr=(0.0, 0.0, -10.0), mat_idx=3, bevel_cm=0.5)
    add_box_ue(bm, (0.0, y_lock + 3.4, 87.0), ( 5.2, 2.0, 22.0), rot_pyr=(0.0, 0.0, -10.0), mat_idx=1, bevel_cm=0.35)
    add_box_ue(bm, (0.0, y_lock + 3.8, 75.5), (15.5, 3.8, 14.0), mat_idx=3, bevel_cm=0.5)
    add_box_ue(bm, (0.0, y_lock + 4.8, 75.5), ( 9.5, 2.0,  9.5), mat_idx=1, bevel_cm=0.4)
    add_box_ue(bm, (0.0, y_lock + 3.2, 57.2), (3.8, 2.6, 9.2), mat_idx=3, bevel_cm=0.15)
    add_cyl_ue(bm, (0.0, y_lock + 1.8, 61.5), (0.0, y_lock + 4.6, 61.5), 2.9, 2.9, segs=10, mat_idx=3)
    # Radiant warm amber-gold relic cabochon nestled in the dark forged-iron & antique-gold gothic lockplate
    add_faceted_gem_ue(bm, (0.0, y_lock + 5.6, 75.5), (0.0, 1.0, 0.0), 3.6, 4.4, 2.6, mat_idx=2)

    # -------------------------------------------------------------------------
    # 6) SCULPTED 3D SIDE CARRYING HANDLES (Left & Right Ends, X = ±83..±90 cm)
    # -------------------------------------------------------------------------
    for sx in (-1.0, 1.0):
        ex_h = sx * (_lerp(W_bot, W_top, 0.55) * 0.5 + 1.2)
        add_gold_rivet_ue(bm, (ex_h, 0.0, 50.0), (sx, 0.0, 0.0), rad_cm=12.0, h_cm=3.0, segs=8, mat_idx=3)
        add_box_ue(bm, (ex_h + sx * 3.0, 0.0, 52.0), (6.5, 9.5, 9.5), mat_idx=3, bevel_cm=0.4)
        add_gold_rivet_ue(bm, (ex_h + sx * 6.0, 0.0, 52.0), (sx, 0.0, 0.0), rad_cm=3.2, h_cm=2.2, segs=8, mat_idx=1)
        ring_axis = Vector((sx * math.cos(math.radians(16.0)), 0.0, math.sin(math.radians(16.0)))).normalized()
        add_torus_ring_ue(bm, (ex_h + sx * 6.6, 0.0, 39.0), ring_axis,
                          major_r=12.8, minor_r=2.2, maj_segs=18, min_segs=8, mat_idx=1)

    return export_r12_kit(bm, "SM_CAV_R12_BossTreasureChest", fbx_path,
                          ["ChestWood", "AntiqueGold", "LuminousGold", "ScaleIron"],
                          floor_z_fn=lambda _x, _y: -150.0, u_scale_m=0.52, v_scale_m=0.88)


# =============================================================================
# 12) UPGRADED DARK-FANTASY GOLDEN RADIANCE, CATHEDRAL LIGHT-SHAFTS & 120 RISING EMBERS VFX
#     Single Draw Call, NoCollision, CastShadow=False, AffectDF=False!
#     VertexColor LINEAR encoding for M_CAV_R12_ChestGoldAuraVFX:
#       B < 0.5, G < 0.6 : Dual-Layer Elliptical Golden Radiance Shrouds (Fresnel edge melt!)
#       B < 0.5, G >= 0.6: 16 Volumetric-Style Cathedral Rising Golden Light-Shafts (dust caustics!)
#       B >= 0.5         : 120 Multi-Scale Rising Shimmering Golden Embers & Relic Dust Motes!
# =============================================================================
def sculpt_chest_gold_aura(fbx_path: Path):
    """Sculpts an upgraded AAA dark-fantasy golden radiance VFX:
      1) Dual-layer Fresnel-feathered golden aura veils emerging from the glowing coffer lid seam
      2) 16 criss-crossed cathedral volumetric light-shafts (visible through portcullis & close-up)
      3) 120 two-tier rising golden dust motes & luminous hero sparks (GPU WPO helical updraft)
      4) Soft grounded golden spill ring gently bathing the dark stone pedestal around the chest!"""
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")

    def add_elliptical_veil(z0, z1, rx0, ry0, rx1, ry1, n_rad, n_h, vc_rgba, u_tiles=3.0):
        rings = []
        for iz in range(n_h + 1):
            tv = iz / n_h
            z = _lerp(z0, z1, tv)
            flare = tv ** 1.12
            rx = _lerp(rx0, rx1, flare)
            ry = _lerp(ry0, ry1, flare)
            ring = []
            for ir in range(n_rad + 1):
                tu = ir / n_rad
                a = math.tau * tu
                px = rx * math.cos(a)
                py = ry * math.sin(a)
                ring.append((bm.verts.new((px * 0.01, -py * 0.01, z * 0.01)), tu * u_tiles, tv))
            rings.append(ring)
        for iz in range(n_h):
            for ir in range(n_rad):
                v00, u00, w00 = rings[iz][ir]
                v10, u10, w10 = rings[iz][ir + 1]
                v11, u11, w11 = rings[iz + 1][ir + 1]
                v01, u01, w01 = rings[iz + 1][ir]
                f = bm.faces.new((v00, v10, v11, v01))
                f.material_index = 0
                f.smooth = True
                uvs = [(u00, w00), (u10, w10), (u11, w11), (u01, w01)]
                for lp, uv_val in zip(f.loops, uvs):
                    lp[uv_lay].uv = uv_val
                    lp[col_lay] = vc_rgba

    # 1A) Inner living golden radiance curtain rising from the glowing lid fissure (Z = 68..236 cm)
    add_elliptical_veil(68.0, 236.0, 84.0, 48.0, 128.0, 86.0, n_rad=36, n_h=10,
                        vc_rgba=(0.15, 0.25, 0.0, 0.78), u_tiles=3.0)
    # 1B) Outer ethereal warm golden atmospheric bloom envelope (Z = 50..292 cm, airy falloff!)
    add_elliptical_veil(50.0, 292.0, 98.0, 62.0, 168.0, 122.0, n_rad=36, n_h=8,
                        vc_rgba=(0.55, 0.25, 0.0, 0.36), u_tiles=2.0)

    # 2) 16 Volumetric-Style Cathedral Rising Golden Light-Shafts (fanning from seam + cathedral crown!)
    #    VC.g = 0.85 activates ribbon shaft mode with dust-caustic striations & sin(PI*U)^2.8 edge feather!
    ray_specs = [
        # Perimeter seam shafts fanning gently outward around all 4 chest faces
        (  0.0,  46.0,   0.0,  82.0, 36.0, 68.0, 74.0, 272.0,   0.0, 0.04, 0.88),
        (-48.0,  44.0, -82.0,  76.0, 30.0, 58.0, 74.0, 256.0, -20.0, 0.16, 0.78),
        ( 48.0,  44.0,  82.0,  76.0, 30.0, 58.0, 74.0, 256.0,  20.0, 0.29, 0.78),
        (-78.0,  18.0,-122.0,  34.0, 28.0, 52.0, 74.0, 242.0, -64.0, 0.41, 0.68),
        ( 78.0,  18.0, 122.0,  34.0, 28.0, 52.0, 74.0, 242.0,  64.0, 0.53, 0.68),
        (-74.0, -26.0,-114.0, -48.0, 28.0, 52.0, 74.0, 238.0,-125.0, 0.64, 0.62),
        ( 74.0, -26.0, 114.0, -48.0, 28.0, 52.0, 74.0, 238.0, 125.0, 0.76, 0.62),
        (  0.0, -46.0,   0.0, -80.0, 34.0, 64.0, 74.0, 252.0, 180.0, 0.88, 0.66),
        # Central layered cathedral beacon shafts rising above the coffer (instantly catches player gaze via portcullis!)
        (  0.0,   0.0,   0.0,   0.0, 50.0, 96.0, 78.0, 316.0,   0.0, 0.11, 0.84),
        (  0.0,   0.0,   0.0,   0.0, 50.0, 96.0, 78.0, 316.0,  45.0, 0.36, 0.78),
        (  0.0,   0.0,   0.0,   0.0, 50.0, 96.0, 78.0, 316.0, -45.0, 0.61, 0.78),
        (  0.0,   0.0,   0.0,   0.0, 44.0, 86.0, 78.0, 304.0,  90.0, 0.82, 0.72),
        # Tight inner golden accent shafts flanking the heraldic shield lockplate!
        (-28.0,  42.0, -44.0,  66.0, 20.0, 38.0, 74.0, 232.0, -10.0, 0.22, 0.74),
        ( 28.0,  42.0,  44.0,  66.0, 20.0, 38.0, 74.0, 232.0,  10.0, 0.47, 0.74),
        (-36.0,   0.0, -54.0,   0.0, 26.0, 52.0, 80.0, 286.0,  18.0, 0.71, 0.68),
        ( 36.0,   0.0,  54.0,   0.0, 26.0, 52.0, 80.0, 286.0, -18.0, 0.93, 0.68),
    ]
    for bx, by, tx, ty, wb, wt, z0, z1, yaw_d, ph, al in ray_specs:
        yr = math.radians(yaw_d)
        ux, uy = math.cos(yr), math.sin(yr)
        p00 = Vector((bx - ux * wb * 0.5, by - uy * wb * 0.5, z0))
        p10 = Vector((bx + ux * wb * 0.5, by + uy * wb * 0.5, z0))
        p11 = Vector((tx + ux * wt * 0.5, ty + uy * wt * 0.5, z1))
        p01 = Vector((tx - ux * wt * 0.5, ty - uy * wt * 0.5, z1))
        vs = [bm.verts.new((p.x * 0.01, -p.y * 0.01, p.z * 0.01)) for p in (p00, p10, p11, p01)]
        f = bm.faces.new(tuple(vs))
        f.material_index = 0
        f.smooth = True
        for lp, uv_val in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
            lp[uv_lay].uv = uv_val
            lp[col_lay] = (ph, 0.85, 0.0, al)

    # 3) 120 Two-Tier Shimmering Golden Embers & Relic Dust Motes (GPU WPO helical updraft +115 cm!)
    #    80 fine shimmering dust specks (2.0..4.0 cm) + 40 luminous hero golden sparks (4.2..6.6 cm)
    rng = random.Random(12088)
    for mi in range(120):
        is_hero = (mi < 40)
        ang = rng.uniform(0.0, math.tau)
        rad_t = math.sqrt(rng.uniform(0.05, 1.0))
        mx = math.cos(ang) * (112.0 if is_hero else 128.0) * rad_t
        my = math.sin(ang) * (72.0 if is_hero else 86.0) * rad_t
        mz = rng.uniform(66.0, 232.0 if is_hero else 258.0)
        sz = rng.uniform(4.2, 6.6) if is_hero else rng.uniform(2.0, 4.0)
        ph = rng.uniform(0.0, 1.0)
        spd = rng.uniform(0.42, 0.88) if is_hero else rng.uniform(0.28, 0.65)
        wt = rng.uniform(0.76, 1.00) if is_hero else rng.uniform(0.45, 0.82)
        base_yaw = rng.uniform(0.0, math.pi)
        for q_ang in (base_yaw, base_yaw + 0.5 * math.pi):
            ca, sa = math.cos(q_ang), math.sin(q_ang)
            pts = [
                (mx - ca * sz, my - sa * sz, mz - sz),
                (mx + ca * sz, my + sa * sz, mz - sz),
                (mx + ca * sz, my + sa * sz, mz + sz),
                (mx - ca * sz, my - sa * sz, mz + sz),
            ]
            vs = [bm.verts.new((p[0] * 0.01, -p[1] * 0.01, p[2] * 0.01)) for p in pts]
            f = bm.faces.new(tuple(vs))
            f.material_index = 0
            f.smooth = True
            for lp, uv_val in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
                lp[uv_lay].uv = uv_val
                lp[col_lay] = (ph, spd, 1.0, wt)

    return export_vfx_mesh(bm, "SM_CAV_R12_ChestGoldAura", fbx_path, ["GoldAuraVFX"])
