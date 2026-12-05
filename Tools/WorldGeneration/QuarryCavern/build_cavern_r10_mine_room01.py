"""Blender 5.1 Headless Sculptor & Exact 3D BVH Grounding / Enclosure / Walkability Solver
for Quarry Cavern R10 — First Miners' Area ("矿工一区 · 轨道转盘采掘厅" / MineHall_01),
seamlessly attached behind the First Split Room's Left Mine Portal ((5550, -3560, Z=+42))
in /Game/GameMaps/Design/L_QuarryCavern_Subject.

Strictly follows R10 Approved Concept (mine_room01_concept.md) & Zero-Fixture Cavern Language:
  - 100% enclosed downward-facing 4K layered quarry limestone rock vault + watertight roof bosses
    -> 0 skylight, 0 sunbeams, 0 open ceiling holes.
  - ZERO light fixtures of any kind: 0 lamps, 0 lanterns, 0 torches, 0 braziers, 0 gibbets.
  - ZERO trees, ZERO grass/ferns (only damp moss cushions & grounded wet mossy boulders).
  - Non-Nanite RoadUpgrade-R48 undulating gravel/mud/wheel-rut terrain with seamless flush handoff
    from Split Room's Left Mine Corridor (Y=-4150..-4400, Z=+42 -> +18 cm at -2.0 deg).
  - 3-Lane FPS Combat & Verticality Layout (28m x 23m main chamber @ (5550, -6100)):
      * Entry Adit (Y=-3600..-4950): 4 weathered dark-oak timber shoring bents + rails.
      * Center Hub ((5550, -6100)): Flush walkable circular forged-iron & oak rail turntable
        splitting narrow-gauge tracks into 4 directions (Entry, West Chute, East Ore, South Exit).
      * West Mezzanine (-X, Z=+180 cm / +1.62m): Elevated dark-oak timber loading deck,
        14.6 deg wide cleated plank ramp (NW), flanking descent steps (SW), overhanging timber
        ore-chute hopper + pulley crane hoist boom + gravel screen + chisel bench + loaded cart.
      * East Excavation Face (+X): Stratified quarry rock face with ore rock seams, raking
        timber shoring props, sealed collapsed side-drift barricade, derailed ore cart cover,
        dressed limestone ashlar cover stacks & NE sheltered miners' tool nook.
      * Deep South Exit (-Y, Y=-7320): Timber Mine Portal + raised DungeonRoomGate.Slot portcullis
        (tagged MineBranch.DeepShaft) ready for future Mine Room 02 expansion.
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).parent))
import build_cavern_r8_camp_and_terrain as R8
import build_cavern_r9_split_room as R9
import cavern_heightmap_disp as HMD
import build_cavern_vdb_shell as VDB

R3_SRC = R8.R3_SRC
R8_SRC = R8.R8_SRC
R8_PROD = R8.R8_PROD
R9_SRC = R9.R9_SRC
R10_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R10_MineRoom01")
R10_PROD = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/R10_MineRoom01")
R10_SRC.mkdir(parents=True, exist_ok=True)
R10_PROD.mkdir(parents=True, exist_ok=True)
PLAN_JSON = R10_SRC / "r10-mine-room01-plan.json"

# -----------------------------------------------------------------------------
# Master Spatial Anchors (Seamless -Y Extension Behind Split Room Left Mine Portal!)
# Split Room Left Mine Portal sits at (5550, -3602, Z=42.2) heading due -Y.
# Split Room terrain extends flat Z=42 to Y=-4480.
# Mine01 terrain overlaps cleanly at Y=-4150..-4400 (Z=42), slopes gently down
# (-2.0 deg) to main hall floor Z=18.0 cm at Y=-5000, centered at (5550, -6100).
# -----------------------------------------------------------------------------
MINE_CTR = (5550.0, -6100.0)
FLOOR_Z = 18.0          # Main excavation hall floor elevation (cm)
ENTRY_Z = 42.0          # Matches Split Room Left Mine Corridor Z (+42 cm!)
DECK_Z  = 180.0         # West Mezzanine elevated timber loading platform top (+162 cm!)

PORTAL_EXIT_XY = (5550.0, -7320.0)  # Deep South Exit to future Mine Room 02
TURNTABLE_XY   = (5550.0, -6100.0)  # Central forged-iron rail turntable

# West Mezzanine Geometry (Player's Left when walking -Y — cleanly inside 28m x 23m hall!)
DECK_X0, DECK_X1 = 4460.0, 4980.0   # 5.2 m wide elevated timber deck
DECK_Y0, DECK_Y1 = -6520.0, -5560.0 # 9.6 m long elevated timber deck
RAMP_X0, RAMP_X1 = 4620.0, 4860.0   # 240 cm wide cleated NW plank ramp
RAMP_Y_BOT, RAMP_Y_TOP = -5040.0, -5560.0  # 520 cm run for 162 cm rise -> 17.3 deg smooth slope!
STEP_X0, STEP_X1 = 4620.0, 4860.0   # 240 cm wide SW flanking timber/stone descent steps
STEP_Y_TOP, STEP_Y_BOT = -6520.0, -6940.0  # 420 cm run -> 21.1 deg crisp stairs!

# Walkable paths inside Mine Room 01 (for HISM clearance & full 3-lane walkability audit!)
MINE_WALK_PATHS = [
    # Entry adit -> Central Turntable -> South Deep Exit
    [(5550.0, -3560.0), (5550.0, -4200.0), (5550.0, -4900.0), (5550.0, -5550.0),
     (5550.0, -6100.0), (5550.0, -6700.0), (5550.0, -7320.0), (5550.0, -7620.0)],
    # Left Combat Lane: Entry -> clears Adit Mouth (Y=-5180) -> NW Ramp -> West Mezzanine -> SW Steps -> South Exit
    [(5550.0, -5180.0), (5060.0, -5040.0), (4740.0, -5020.0), (4740.0, -5560.0),
     (4740.0, -6100.0), (4740.0, -6520.0), (4740.0, -6960.0), (5160.0, -6980.0), (5550.0, -6920.0)],
    # West Spur floor access (around Cart A / under crane)
    [(5550.0, -5550.0), (5280.0, -5620.0), (5220.0, -5820.0), (5380.0, -6100.0),
     (5240.0, -6480.0), (5550.0, -6700.0)],
    # Right Combat Lane: Entry -> clears Adit Mouth (Y=-5180) -> NE Nook Front -> East Ore Face -> South Exit
    [(5550.0, -5180.0), (5960.0, -5280.0), (6180.0, -5580.0), (6020.0, -5920.0),
     (5860.0, -6380.0), (5920.0, -6740.0), (5550.0, -6920.0)],
]

# Concave damp seepage patches in Mine Hall 01 (RoadUpgrade-R48 wet mud film)
MINE_PUDDLES = [
    (5220.0, -5340.0, 150.0, 82.0, -0.30, 4.5),
    (5940.0, -6060.0, 165.0, 92.0,  0.40, 4.8),
    (5260.0, -6680.0, 145.0, 78.0,  0.22, 4.4),
    (6180.0, -5460.0, 130.0, 72.0, -0.45, 4.2),
]

clamp = R9.clamp
lerp = R9.lerp
smoothstep = R9.smoothstep
add_box_ue = R8.add_box_ue
add_prism_ue = R9.add_prism_ue
export_kit = R9.export_kit

# Master Entry Adit Wooden Gallery Bent Y Positions (shared by Gallery, PCG exclude pads & Forensic BVH Audit!)
ADIT_BENT_YS = (-3935.0, -4180.0, -4430.0, -4680.0, -4925.0)


def _hash_u32(seed_int: int) -> float:
    x = (seed_int ^ 0x9E3779B9) & 0xFFFFFFFF
    x = ((x >> 16) ^ x) * 0x45D9F3B & 0xFFFFFFFF
    x = ((x >> 16) ^ x) * 0x45D9F3B & 0xFFFFFFFF
    x = (x >> 16) ^ x
    return (x & 0xFFFFFF) / float(0x1000000)


def export_timber_kit(bm: bmesh.types.BMesh, name: str, fbx_path: Path, mat_names, floor_z_fn=None,
                      u_scale_m: float = 0.72, v_scale_m: float = 1.58):
    """Exports an AAA sculpted timber/iron/stone kit with TRUE per-piece grain-aligned UVs & vertex colors!
    Every disjoint mesh island (post, beam, brace, plank, ceiling log, tread, sleeper) automatically gets:
      - Exact 3D principal long-axis wood grain direction along V (matching T_ChapelTimber_Color/NormalDX/ARH!)
      - Deterministic per-piece randomized (u_off, v_off) UV offset -> ZERO repeating plank streaks!
      - Vertex Color RGB = (1 - mud_hem, crevice_AO <= 0.96, per_piece_age_tone) for M_CAV_R10_MineWeatheredOak!"""
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.verts.index_update()

    # 1) Partition mesh into connected islands via vertex adjacency (every board/beam/post/log is its own island!)
    n_verts = len(bm.verts)
    vert_island = [-1] * n_verts
    islands = []
    for v0 in bm.verts:
        vi0 = v0.index
        if vert_island[vi0] >= 0:
            continue
        iid = len(islands)
        stack = [v0]
        vert_island[vi0] = iid
        iverts = []
        while stack:
            cur = stack.pop()
            iverts.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                oi = ov.index
                if vert_island[oi] < 0:
                    vert_island[oi] = iid
                    stack.append(ov)
        islands.append(iverts)

    # 2) Compute exact 3D principal long-axis (grain direction) + deterministic hash per island!
    island_grain = []
    island_hash = []
    for iid, iverts in enumerate(islands):
        n_iv = len(iverts)
        cx = sum(v.co.x for v in iverts) / max(1, n_iv)
        cy = sum(v.co.y for v in iverts) / max(1, n_iv)
        cz = sum(v.co.z for v in iverts) / max(1, n_iv)
        # 3x3 symmetric covariance matrix of vertex positions around centroid
        cxx = cyy = czz = cxy = cxz = cyz = 0.0
        for v in iverts:
            dx, dy, dz = v.co.x - cx, v.co.y - cy, v.co.z - cz
            cxx += dx * dx
            cyy += dy * dy
            czz += dz * dz
            cxy += dx * dy
            cxz += dx * dz
            cyz += dy * dz
        # Exact largest eigenvector via numpy eigh (guaranteed principal longest axis of rotated beams/braces/logs!)
        cov = np.array([[cxx, cxy, cxz], [cxy, cyy, cyz], [cxz, cyz, czz]], dtype=np.float64)
        evals, evecs = np.linalg.eigh(cov)
        ev = evecs[:, 2]
        gdir = Vector((float(ev[0]), float(ev[1]), float(ev[2])))
        if gdir.length < 1e-6:
            gdir = Vector((0.0, 0.0, 1.0))
        else:
            gdir.normalize()
        # Canonicalize sign so similar pieces don't randomly invert grain orientation
        if abs(gdir.z) >= max(abs(gdir.x), abs(gdir.y)):
            if gdir.z < 0.0:
                gdir = -gdir
        elif abs(gdir.y) >= abs(gdir.x):
            if gdir.y < 0.0:
                gdir = -gdir
        else:
            if gdir.x < 0.0:
                gdir = -gdir
        island_grain.append(gdir)
        seed_base = int(round(cx * 37.0)) * 73856093 ^ int(round(cy * 41.0)) * 19349663 ^ int(round(cz * 43.0)) * 83492791 ^ (iid * 2654435761)
        u_off = _hash_u32(seed_base + 11) * 3.7
        v_off = _hash_u32(seed_base + 29) * 3.7
        tone = _hash_u32(seed_base + 53)
        island_hash.append((u_off, v_off, tone))

    # 3) Write grain-aligned UVs & floor-contact damp/AO/per-piece-age Vertex Colors!
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")
    wood_slots = {i for i, mn in enumerate(mat_names) if any(w in mn.lower() for w in ("wood", "oak", "timber", "plank"))}

    for f in bm.faces:
        iid = vert_island[f.verts[0].index]
        gdir = island_grain[iid]
        u_off, v_off, tone = island_hash[iid]
        n = f.normal
        is_wood = (f.material_index in wood_slots)
        if is_wood:
            if abs(n.dot(gdir)) > 0.85:
                ref = Vector((1.0, 0.0, 0.0)) if abs(gdir.x) < 0.8 else Vector((0.0, 1.0, 0.0))
                t1 = gdir.cross(ref).normalized()
                t2 = gdir.cross(t1).normalized()
                for lp in f.loops:
                    co = lp.vert.co
                    lp[uv_layer].uv = (co.dot(t1) / 0.42 + u_off, co.dot(t2) / 0.42 + v_off)
            else:
                tdir = n.cross(gdir)
                if tdir.length < 1e-5:
                    ref = Vector((0.0, 0.0, 1.0)) if abs(gdir.z) < 0.85 else Vector((1.0, 0.0, 0.0))
                    tdir = gdir.cross(ref)
                tdir.normalize()
                for lp in f.loops:
                    co = lp.vert.co
                    lp[uv_layer].uv = (co.dot(tdir) / u_scale_m + u_off, co.dot(gdir) / v_scale_m + v_off)
        else:
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                co = lp.vert.co
                if az >= ax and az >= ay:
                    lp[uv_layer].uv = (co.x / 1.15, co.y / 1.15)
                elif ax >= ay:
                    lp[uv_layer].uv = (co.y / 1.15, co.z / 1.15)
                else:
                    lp[uv_layer].uv = (co.x / 1.15, co.z / 1.15)

        for lp in f.loops:
            co = lp.vert.co
            wx, wy, wz = co.x * 100.0, -co.y * 100.0, co.z * 100.0
            fz = floor_z_fn(wx, wy) if floor_z_fn is not None else 0.0
            h_cm = max(0.0, wz - fz)
            mud_hem = (1.0 - smoothstep(0.0, 62.0, h_cm)) * 0.90
            ao = clamp(0.50 + 0.45 * smoothstep(0.0, 110.0, h_cm), 0.38, 0.95)
            tone_c = clamp(0.16 + 0.68 * tone, 0.08, 0.92)
            lp[col_layer] = (clamp(1.0 - mud_hem, 0.08, 1.0), ao, tone_c, 1.0)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    bm.to_mesh(me)
    bm.free()

    for mname in mat_names:
        mat = bpy.data.materials.new(mname)
        me.materials.append(mat)
    me.update()

    me.calc_loop_triangles()
    ue_verts = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    ue_tris = [(t.vertices[0], t.vertices[2], t.vertices[1]) for t in me.loop_triangles]
    mn = [round(min(v[i] for v in ue_verts), 2) for i in range(3)]
    mx = [round(max(v[i] for v in ue_verts), 2) for i in range(3)]
    sz = [round(mx[i] - mn[i], 2) for i in range(3)]

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="LINEAR",
    )
    meta = {
        "name": name, "fbx": str(fbx_path),
        "min_cm": mn, "max_cm": mx, "size_cm": sz,
        "verts": len(ue_verts), "tris": len(ue_tris),
    }
    print(f"[KIT-TIMBER-R10] {name} | islands={len(islands)} tris={len(ue_tris)} | bounds={mn}..{mx}")
    return meta, (ue_verts, ue_tris)


def load_fbx_ue_mesh(fbx_path: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    verts, tris, off = [], [], 0
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        mw, me = obj.matrix_world, obj.data
        me.calc_loop_triangles()
        for v in me.vertices:
            w = mw @ v.co
            verts.append(Vector((w.x * 100.0, -w.y * 100.0, w.z * 100.0)))
        for tri in me.loop_triangles:
            tris.append((off + tri.vertices[0], off + tri.vertices[2], off + tri.vertices[1]))
        off += len(me.vertices)
    return verts, tris


# -----------------------------------------------------------------------------
# 1) Sculpt Bespoke AAA Mine Room 01 Architectural & Industrial Kits
#    All materials bind exclusively to verified SM6 assets (DarkWood -> M_CAV_R10_MineWeatheredOak,
#    ScaleIron -> MI_DarkForgedIron, Steel -> M_CarpenterSteel, Rope -> M_CAV_R10_MineTarredRope,
#    HostRock -> MI_CAV_R10_MineWallRock). ZERO light fixtures!
# -----------------------------------------------------------------------------
def sculpt_adit_timber_gallery(fbx_path: Path, comb_terr_bvh):
    """AAA World-Space Rock-Hewn Timbered Haulage Gallery replacing 4 cloned boxy bents along Y=-3660..-4980!
    Features:
      - Flush recessed oak & iron portal threshold sill sleeper under Split Room's Mine Portal (Y=-3712)
      - 5 organically varied trapezoidal battered oak shoring bents (posts wider at floor, tapering inward at cap!)
        with carved stone pier plinth shoes, bolted forged-iron base collars, mortised 45-deg knee braces with
        protruding dowel pegs, iron T-gussets & hex bolts, overhead iron tension tie-rods + turnbuckles,
        longitudinal upper runner wall-plates & wedged crown cribbing packs!
      - Open, staggered, hand-hewn side lagging boards & split half-logs leaving irregular rock-reveal windows
        so real craggy wet karst rock peeks dramatically behind the timber skeleton (ZERO flat plywood walls!)
      - Organic varied-diameter split-log overhead ceiling lagging with overhanging eaves at the hall mouth
      - Terrain-conformed West miner's oak duckwalk plank walkway + East hewn-stone seepage drainage curbing
      - Upper West cast-iron haulage-cable guide pulleys + continuous catenary dark tarred haulage cable
      - Alternating East forged-iron post hooks & short hanging chain loops (ZERO light fixtures!)"""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron, 2=HostRock, 3=Rope
    rng = random.Random(20261210)
    CX = 5550.0

    def gz(wx, wy):
        h, _ = R8.bvh_ray_down(comb_terr_bvh, wx, wy, start_z=450.0)
        return h.z if h is not None else ENTRY_Z

    # 1) Flush Heavy Oak & Forged-Iron Portal Threshold Sill Beam at Split Room Portal Rear (Y=-3712, zero trip lip!)
    z_sill = max(gz(CX - 150.0, -3712.0), gz(CX, -3712.0), gz(CX + 150.0, -3712.0))
    add_box_ue(bm, (CX, -3712.0, z_sill - 5.2), (344.0, 26.0, 15.0), mat_idx=0, bevel_cm=1.0)
    for sx in (-1, 1):
        add_box_ue(bm, (CX + sx * 124.0, -3712.0, z_sill + 1.8), (76.0, 18.0, 2.0), mat_idx=1, bevel_cm=0.3)

    # 2) 5 Organically Varied Battered Trapezoidal Structural Bents (Y = -3935..-4925)
    bent_data = []
    for bi, by in enumerate(ADIT_BENT_YS):
        is_mouth = (bi == len(ADIT_BENT_YS) - 1)
        z_l = gz(CX - 192.0, by)
        z_m = gz(CX, by)
        z_r = gz(CX + 192.0, by)
        # Smoothly follow the -2 deg corridor descent with subtle organic craftsmanship height variation!
        cap_z = z_m + (322.0 if is_mouth else 314.0) + rng.uniform(-3.5, 4.0)
        base_half_x = 194.0 + rng.uniform(-2.0, 2.5)
        batter_deg = 3.5 + rng.uniform(-0.4, 0.5)  # Authentic trapezoidal mine-gallery inward lean!
        post_w = 36.0 if is_mouth else rng.uniform(31.0, 34.5)
        post_d = 38.0 if is_mouth else rng.uniform(33.0, 36.5)

        bent_rec = {"by": by, "z_m": z_m, "cap_z": cap_z, "top_x": {}}
        for sx in (-1, 1):
            gz_s = z_l if sx < 0 else z_r
            z_bot = gz_s - 34.0
            z_top = cap_z + 4.0
            h_post = z_top - z_bot
            # Center X at base vs top with inward batter (sx*batter_deg tilts local +Z toward CX!)
            dx_lean = math.sin(math.radians(batter_deg)) * h_post
            x_bot = CX + sx * base_half_x
            x_top = x_bot - sx * dx_lean
            x_mid = 0.5 * (x_bot + x_top)
            z_mid = 0.5 * (z_bot + z_top)
            yaw_j = rng.uniform(-1.2, 1.2)
            roll_j = rng.uniform(-0.7, 0.7)
            bent_rec["top_x"][sx] = x_top

            # Main chamfered battered oak post
            add_box_ue(bm, (x_mid, by, z_mid), (post_w, post_d, h_post),
                       rot_pyr=(sx * batter_deg, yaw_j, roll_j), mat_idx=0, bevel_cm=2.2)

            # Carved dark quarry stone plinth footing block buried -28 cm into terrain + bolted forged iron collar shoe!
            add_box_ue(bm, (x_bot, by, gz_s - 5.0), (post_w + 18.0, post_d + 18.0, 44.0),
                       rot_pyr=(0.0, yaw_j * 0.5, 0.0), mat_idx=2, bevel_cm=2.2)
            add_box_ue(bm, (x_bot - sx * 1.5, by, gz_s + 22.0), (post_w + 7.5, post_d + 7.5, 16.0),
                       rot_pyr=(sx * batter_deg, yaw_j, 0.0), mat_idx=1, bevel_cm=0.6)

            # Mortised 45-deg chamfered diagonal knee brace + protruding oak dowel pegs + iron bolt band
            kb_x = x_top - sx * 48.0
            kb_z = cap_z - 52.0
            add_box_ue(bm, (kb_x, by, kb_z), (21.0, 24.0, 124.0),
                       rot_pyr=(sx * 45.0, yaw_j * 0.4, 0.0), mat_idx=0, bevel_cm=1.5)
            # Protruding hardwood tenon pegs on front/back of knee brace ends
            for py_off in (-14.0, 14.0):
                R8.add_cylinder_ue(bm, (x_top - sx * 12.0, by + py_off, cap_z - 84.0),
                                   (x_top - sx * 12.0, by + py_off + (3.5 if py_off > 0 else -3.5), cap_z - 84.0),
                                   2.4, 2.2, segs=6, mat_idx=0)
            # Iron knee-brace clamp collar
            add_box_ue(bm, (x_top - sx * 22.0, by, cap_z - 76.0), (14.0, 28.0, 14.0),
                       rot_pyr=(sx * 45.0, 0.0, 0.0), mat_idx=1, bevel_cm=0.5)

            # Forged-iron cap collar + front/back bolted T-gusset plates with hex bolt heads
            add_box_ue(bm, (x_top, by, cap_z - 12.0), (post_w + 7.0, post_d + 7.0, 20.0),
                       rot_pyr=(sx * batter_deg, yaw_j, 0.0), mat_idx=1, bevel_cm=0.7)
            for fy in (-(post_d * 0.5 + 2.5), (post_d * 0.5 + 2.5)):
                add_box_ue(bm, (x_top, by + fy, cap_z - 32.0), (15.0, 4.2, 54.0), mat_idx=1, bevel_cm=0.4)
                add_box_ue(bm, (x_top - sx * 16.0, by + fy, cap_z + 10.0), (50.0, 4.2, 15.0), mat_idx=1, bevel_cm=0.4)
                for bz in (cap_z - 48.0, cap_z - 18.0, cap_z + 10.0):
                    add_box_ue(bm, (x_top, by + fy + (2.4 if fy > 0 else -2.4), bz), (4.6, 2.8, 4.6), mat_idx=1, bevel_cm=0.2)

            # West posts: bolted cast-iron haulage-cable guide pulley bracket + grooved wheel (Z_local ~ 236 cm)
            if sx < 0:
                p_x = x_mid + 12.0 + 0.25 * (x_top - x_mid) + 18.0  # inner face of West post (~5390 cm -> clear of ±118!)
                p_z = z_m + 236.0
                bent_rec["pulley_pt"] = (p_x + 4.0, by, p_z)
                add_box_ue(bm, (p_x - 10.0, by, p_z), (24.0, 14.0, 12.0), mat_idx=1, bevel_cm=0.4)
                for pfy in (-6.5, 6.5):
                    add_box_ue(bm, (p_x + 2.0, by + pfy, p_z), (16.0, 3.0, 20.0), mat_idx=1, bevel_cm=0.3)
                R8.add_cylinder_ue(bm, (p_x + 3.0, by - 4.8, p_z), (p_x + 3.0, by + 4.8, p_z), 10.5, 10.5, segs=14, mat_idx=1)

            # East posts (alternating bents 0, 2, 4): forged iron tool hook & short hanging iron chain loop!
            if sx > 0 and bi in (0, 2, 4):
                hx = x_mid - 14.0 - 0.15 * (x_mid - x_top) - 10.0  # inner face of East post (~5714 cm -> clear of ±118!)
                hz = z_m + 206.0
                add_box_ue(bm, (hx + 8.0, by, hz), (18.0, 10.0, 10.0), mat_idx=1, bevel_cm=0.3)
                add_box_ue(bm, (hx - 2.0, by, hz - 3.0), (5.0, 5.0, 14.0), mat_idx=1, bevel_cm=0.3)
                for li in range(6):
                    lz = hz - 12.0 - li * 7.4
                    nvec = (1.0, 0.0, 0.0) if (li % 2 == 0) else (0.0, 1.0, 0.0)
                    R9.add_chain_link_ue(bm, (hx - 2.0, by, lz), (0.0, 0.0, -1.0), nvec,
                                         link_len_cm=9.2, link_w_cm=4.8, wire_r_cm=0.95, mat_idx=1)

        # Massive Hand-Hewn Chamfered Header Cap Beam spanning battered posts (with slight overhangs!)
        cap_w = abs(bent_rec["top_x"][1] - bent_rec["top_x"][-1]) + 86.0
        cap_h = 44.0 if is_mouth else 38.0
        cap_d = 44.0 if is_mouth else 40.0
        add_box_ue(bm, (CX, by, cap_z + 12.0), (cap_w, cap_d, cap_h),
                   rot_pyr=(0.0, rng.uniform(-0.8, 0.8), rng.uniform(-0.6, 0.6)), mat_idx=0, bevel_cm=2.2)

        # Iron cap straps + stacked hardwood crown cribbing packs & driven tightening wedges above cap beam!
        for bx_off in (-135.0, 0.0, 135.0):
            add_box_ue(bm, (CX + bx_off, by, cap_z + 12.0), (16.0, cap_d + 4.5, cap_h + 4.5), mat_idx=1, bevel_cm=0.6)
            # Crown cribbing block & pair of tapered tightening wedges pressing up into roof poles!
            add_box_ue(bm, (CX + bx_off, by, cap_z + cap_h * 0.5 + 17.0), (42.0, 28.0, 12.0),
                       rot_pyr=(0.0, rng.uniform(-5.0, 5.0), 0.0), mat_idx=0, bevel_cm=0.7)
            add_box_ue(bm, (CX + bx_off + rng.uniform(-8, 8), by, cap_z + cap_h * 0.5 + 27.0), (26.0, 18.0, 9.0),
                       rot_pyr=(0.0, rng.uniform(-8.0, 8.0), rng.uniform(-4.0, 4.0)), mat_idx=0, bevel_cm=0.5)

        # Alternating bents (0, 2, 4): overhead forged-iron tension tie-rod + central hexagonal turnbuckle!
        if bi in (0, 2, 4):
            tr_z = cap_z - 14.0
            R8.add_cylinder_ue(bm, (bent_rec["top_x"][-1] + 10.0, by, tr_z),
                               (bent_rec["top_x"][1] - 10.0, by, tr_z), 2.2, 2.2, segs=8, mat_idx=1)
            add_box_ue(bm, (CX, by, tr_z), (28.0, 7.5, 7.5), mat_idx=1, bevel_cm=0.5)

        bent_data.append(bent_rec)

    # 3) Bay-by-Bay Longitudinal Structural Runner Beams, Open Staggered Side Lagging (REVEALING REAL ROCK!),
    #    Organic Split-Log Ceiling Lagging & Continuous Catenary Haulage Cable!
    # Bay boundaries start from Split Room Portal rear posts (Y=-3712) through all 5 bents to Y=-4925!
    bay_nodes = [{"by": -3712.0, "z_m": gz(CX, -3712.0), "cap_z": gz(CX, -3712.0) + 318.0,
                  "top_x": {-1: CX - 176.0, 1: CX + 176.0},
                  "pulley_pt": (CX - 156.0, -3712.0, gz(CX, -3712.0) + 236.0)}] + bent_data

    for bi in range(len(bay_nodes) - 1):
        n0, n1 = bay_nodes[bi], bay_nodes[bi + 1]
        y0, y1 = n0["by"], n1["by"]
        ym = 0.5 * (y0 + y1)
        bay_len = abs(y1 - y0)
        z_floor_mid = 0.5 * (n0["z_m"] + n1["z_m"])
        z_cap_mid = 0.5 * (n0["cap_z"] + n1["cap_z"])

        # A) Longitudinal upper timber runner / wall-plate beams tying bents continuously along upper corners!
        for sx in (-1, 1):
            p_r0 = (n0["top_x"][sx] - sx * 10.0, y0, n0["cap_z"] - 22.0)
            p_r1 = (n1["top_x"][sx] - sx * 10.0, y1, n1["cap_z"] - 22.0)
            R8.add_cylinder_ue(bm, p_r0, p_r1, 10.5, 10.0, segs=8, mat_idx=0, bend_cm=0.8)
            # Outer horizontal sill girt rail behind post tops clamping rock cribbing
            p_g0 = (n0["top_x"][sx] + sx * 22.0, y0, n0["cap_z"] + 6.0)
            p_g1 = (n1["top_x"][sx] + sx * 22.0, y1, n1["cap_z"] + 6.0)
            R8.add_cylinder_ue(bm, p_g0, p_g1, 9.5, 9.0, segs=8, mat_idx=0, bend_cm=1.0)

        # B) OPEN, STAGGERED, HAND-HEWN SIDE LAGGING PLANKS & SPLIT LOGS (leaving organic 20-55cm rock windows!)
        #    NEVER seals the whole wall like a plywood crate — real wet karst cliff visibly peeks between timbers!
        for sx in (-1, 1):
            # Vary which tiers are present/gapped per bay & side so EVERY bay has a unique handcrafted silhouette!
            tier_zs = (58.0, 118.0, 178.0, 238.0, 286.0)
            skip_tier = (bi * 2 + (0 if sx < 0 else 1)) % 4  # Deliberately open a wide rock-reveal window in each bay!
            for ti, tz_rel in enumerate(tier_zs):
                if ti == skip_tier:
                    # Leave wide rock window, placing only a short stubbed/broken end-timber or stone crib shim!
                    if rng.random() < 0.65:
                        stub_len = rng.uniform(52.0, 88.0)
                        from_north = ((bi + ti) % 2 == 0)
                        sy_stub = (y0 - stub_len * 0.45) if from_north else (y1 + stub_len * 0.45)
                        x_wall = CX + sx * (212.0 - 0.055 * tz_rel + rng.uniform(-3.0, 4.0))
                        add_box_ue(bm, (x_wall, sy_stub, z_floor_mid + tz_rel + rng.uniform(-4.0, 4.0)),
                                   (9.5, stub_len, rng.uniform(19.0, 26.0)),
                                   rot_pyr=(sx * 3.2, rng.uniform(-3.0, 3.0), rng.uniform(-4.5, 4.5)),
                                   mat_idx=0, bevel_cm=0.8)
                    continue
                # Split-log pole vs rough-hewn narrow plank (never tall solid box walls!)
                frac_h = clamp(tz_rel / 320.0, 0.0, 1.0)
                x_wall = CX + sx * (lerp(214.0, 194.0, frac_h) + rng.uniform(-4.0, 4.5))
                pz_abs = z_floor_mid + tz_rel + rng.uniform(-5.5, 5.5)
                # Slightly shorter staggered span so ends tuck organically behind posts with dark shadow joints
                len_l = bay_len + rng.uniform(-16.0, 14.0)
                y_off = rng.uniform(-10.0, 10.0)
                if ti in (1, 3) and ((bi + ti + (0 if sx < 0 else 1)) % 2 == 0):
                    # Rough round/split lagging pole
                    rad = rng.uniform(8.0, 10.5)
                    R8.add_cylinder_ue(bm, (x_wall, ym + len_l * 0.5 + y_off, pz_abs + rng.uniform(-3, 3)),
                                       (x_wall + sx * rng.uniform(-3, 3), ym - len_l * 0.5 + y_off, pz_abs + rng.uniform(-3, 3)),
                                       rad, rad * 0.92, segs=8, mat_idx=0, bend_cm=rng.uniform(1.2, 2.6))
                else:
                    # Narrow rough-hewn oak lagging board (18-26 cm tall -> leaves 28-40 cm shadow/rock slits between tiers!)
                    bh = rng.uniform(19.0, 27.0)
                    bt = rng.uniform(8.5, 11.5)
                    add_box_ue(bm, (x_wall, ym + y_off, pz_abs), (bt, len_l, bh),
                               rot_pyr=(sx * 3.5, rng.uniform(-1.5, 1.5), rng.uniform(-2.2, 2.2)),
                               mat_idx=0, bevel_cm=0.9)
                # Occasional vertical timber packing wedge jammed between lagging and rock wall behind!
                if rng.random() < 0.45:
                    add_box_ue(bm, (x_wall + sx * 10.0, ym + rng.uniform(-65.0, 65.0), pz_abs + 4.0),
                               (12.0, 14.0, rng.uniform(34.0, 52.0)),
                               rot_pyr=(0.0, rng.uniform(-6, 6), rng.uniform(-8, 8)), mat_idx=0, bevel_cm=0.6)

        # C) Organic Varied-Diameter Split-Log Overhead Roof Lagging (9 poles per bay with narrow rock-vault slits!)
        is_last_bay = (bi == len(bay_nodes) - 2)
        for ix in range(-4, 5):
            px = CX + ix * 41.0 + rng.uniform(-4.0, 4.0)
            rad = rng.uniform(10.5, 13.8)
            z0_p = n0["cap_z"] + 46.0 + rng.uniform(-4.0, 4.0) + 12.0 * (1.0 - (abs(ix) / 4.5) ** 2)
            z1_p = n1["cap_z"] + 46.0 + rng.uniform(-4.0, 4.0) + 12.0 * (1.0 - (abs(ix) / 4.5) ** 2)
            # Overhanging uneven eaves projecting into main 28m hall on final bay!
            y_south = (y1 - rng.uniform(22.0, 52.0)) if is_last_bay else (y1 - rng.uniform(8.0, 18.0))
            y_north = y0 + rng.uniform(8.0, 18.0)
            R8.add_cylinder_ue(bm, (px, y_north, z0_p), (px + rng.uniform(-4, 4), y_south, z1_p),
                               rad, rad * rng.uniform(0.86, 0.96), segs=9, mat_idx=0, bend_cm=rng.uniform(1.4, 3.0))

        # D) Continuous Catenary Sagging Tarred Haulage Cable threading through West Post Pulleys!
        R8.add_catenary_rope_ue(bm, n0["pulley_pt"], n1["pulley_pt"], sag_cm=15.0 + rng.uniform(-2.0, 3.0),
                                r_cm=1.55, segs=6, steps=8, mat_idx=3)

    # 4) West Side Smooth Continuous Terrain-Conformed Miner's Oak Duckwalk Plank Walkway (X = 5378..5428, outside ±118 cm FPS tube!)
    #    Uses smooth 3-pass filtered floor elevation + continuous sloped stringers -> ZERO stepped segment jumps!
    dw_x0, dw_x1 = CX - 172.0, CX - 122.0  # 5378..5428 cm (50 cm wide side miner's catwalk!)
    dw_cx = 0.5 * (dw_x0 + dw_x1)
    dw_w = dw_x1 - dw_x0
    dw_y_n, dw_y_s = -3725.0, -4920.0
    n_dw_planks = 42
    dw_ys = [lerp(dw_y_n, dw_y_s, i / n_dw_planks) for i in range(n_dw_planks + 1)]
    dw_raw_zs = [max(gz(dw_x0 + 6.0, y), gz(dw_cx, y), gz(dw_x1 - 6.0, y)) for y in dw_ys]
    # 3-pass smoothing preserves exact slope while eliminating any jagged heightfield step-bumps!
    dw_zs = list(dw_raw_zs)
    for _ in range(3):
        dw_zs = [
            0.25 * dw_zs[max(0, i - 1)] + 0.50 * dw_zs[i] + 0.25 * dw_zs[min(n_dw_planks, i + 1)]
            for i in range(n_dw_planks + 1)
        ]
    # Guarantee stringer/sub-liner stays flush on top of local terrain (0.0 cm floating!)
    dw_zs = [max(dw_zs[i], dw_raw_zs[i] - 0.8) for i in range(n_dw_planks + 1)]

    def _add_sloped_beam_y(x0b, x1b, y0b, y1b, z0_bot, z0_top, z1_bot, z1_top, mi=0):
        pts = [
            (x0b, y0b, z0_bot), (x1b, y0b, z0_bot), (x1b, y1b, z1_bot), (x0b, y1b, z1_bot),
            (x0b, y0b, z0_top), (x1b, y0b, z0_top), (x1b, y1b, z1_top), (x0b, y1b, z1_top),
        ]
        vs = [bm.verts.new(R8.ue_to_bl(p)) for p in pts]
        for idxs in [(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]:
            f = bm.faces.new([vs[k] for k in idxs])
            f.material_index = mi
            f.smooth = False

    # Continuous smooth sloped buried stringers, recessed sub-liner & outer oak toe-curb beam!
    for i in range(n_dw_planks):
        y0s, y1s = dw_ys[i], dw_ys[i + 1]
        z0s, z1s = dw_zs[i], dw_zs[i + 1]
        # Twin deeply-buried longitudinal bearer stringers (-14 cm into ground) + recessed dark sub-liner
        _add_sloped_beam_y(dw_x0 + 4.0, dw_x0 + 13.0, y0s, y1s, z0s - 14.0, z0s + 1.4, z1s - 14.0, z1s + 1.4, mi=0)
        _add_sloped_beam_y(dw_x1 - 13.0, dw_x1 - 4.0, y0s, y1s, z0s - 14.0, z0s + 1.4, z1s - 14.0, z1s + 1.4, mi=0)
        _add_sloped_beam_y(dw_x0 + 1.0, dw_x1 - 1.0, y0s, y1s, z0s - 5.5, z0s + 3.4, z1s - 5.5, z1s + 3.4, mi=0)
        # Smooth continuous outer heavy oak toe-curb rail along West wall edge
        _add_sloped_beam_y(dw_x0 - 7.0, dw_x0 + 1.0, y0s, y1s, z0s - 9.0, z0s + 9.5, z1s - 9.0, z1s + 9.5, mi=0)
        # Individual beveled oak duckwalk cross-plank conformed to exact local slope!
        ym = 0.5 * (y0s + y1s)
        zm = 0.5 * (z0s + z1s)
        plen_y = abs(y1s - y0s) - 2.0
        slope_roll = math.degrees(math.atan2(z0s - z1s, abs(y1s - y0s)))
        add_box_ue(bm, (dw_cx + rng.uniform(-0.8, 0.8), ym, zm + 3.4 + rng.uniform(-0.20, 0.20)),
                   (dw_w + rng.uniform(-1.2, 1.5), plen_y, 4.2),
                   rot_pyr=(0.0, rng.uniform(-0.9, 0.9), slope_roll), mat_idx=0, bevel_cm=0.6)
        if i % 6 == 2:
            add_box_ue(bm, (dw_x0 - 3.0, ym, zm + 9.8), (10.5, 7.5, 3.8), mat_idx=1, bevel_cm=0.3)

    # 5) East Side Hewn-Stone Seepage Drainage Curbing & Bay Cross-Timber Bridges (X = 5684..5730, outside ±118 cm tube!)
    n_curb = 20
    for ci in range(n_curb):
        cy = lerp(-3740.0, -4905.0, (ci + 0.5) / n_curb)
        cx_c = CX + 146.0 + rng.uniform(-4.0, 4.0)
        cz = gz(cx_c, cy)
        add_box_ue(bm, (cx_c, cy, cz - 4.5), (26.0 + rng.uniform(-2, 4), 50.0 + rng.uniform(-4, 5), 18.0),
                   rot_pyr=(0.0, rng.uniform(-4.5, 4.5), rng.uniform(-1.5, 1.5)), mat_idx=2, bevel_cm=2.0)

    return export_timber_kit(bm, "SM_CAV_R10_AditTimberGallery", fbx_path,
                             ["DarkWood", "ScaleIron", "HostRock", "Rope"], floor_z_fn=gz)


def sculpt_mine_timber_bent(fbx_path: Path):
    """Heavy medieval quarry oak shoring bent (used for East Collapsed Side-Drift portal frame)
    with battered chamfered posts, bolted iron T-gussets, open staggered lagging & grain-aligned UVs."""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron
    for sx in (-1, 1):
        # Twin heavy battered chamfered posts (Z = -45..328 cm)
        add_box_ue(bm, (sx * 184.0, 0.0, 141.5), (34.0, 36.0, 373.0), rot_pyr=(sx * 3.0, 0.0, 0.0), mat_idx=0, bevel_cm=2.2)
        # 45-deg mortised knee braces + forged bolt collar
        add_box_ue(bm, (sx * 132.0, 0.0, 272.0), (22.0, 25.0, 124.0), rot_pyr=(sx * 45.0, 0.0, 0.0), mat_idx=0, bevel_cm=1.5)
        add_box_ue(bm, (sx * 158.0, 0.0, 246.0), (14.0, 29.0, 14.0), rot_pyr=(sx * 45.0, 0.0, 0.0), mat_idx=1, bevel_cm=0.5)
        # Forged iron post base shoes + bolted cap collar straps + front/back T-gussets with hex bolts
        add_box_ue(bm, (sx * 192.0, 0.0, 18.0), (40.0, 42.0, 30.0), mat_idx=1, bevel_cm=0.8)
        add_box_ue(bm, (sx * 176.0, 0.0, 316.0), (40.0, 42.0, 22.0), mat_idx=1, bevel_cm=0.8)
        for fy in (-20.0, 20.0):
            add_box_ue(bm, (sx * 176.0, fy, 294.0), (15.0, 4.5, 54.0), mat_idx=1, bevel_cm=0.4)
            add_box_ue(bm, (sx * 162.0, fy, 330.0), (50.0, 4.5, 15.0), mat_idx=1, bevel_cm=0.4)
            for bz in (276.0, 308.0):
                add_box_ue(bm, (sx * 176.0, fy + (2.5 if fy > 0 else -2.5), bz), (4.8, 2.8, 4.8), mat_idx=1, bevel_cm=0.2)
        # Open staggered lagging poles/boards (reveals rock behind collapsed drift cheeks!)
        for li, lz in enumerate((56.0, 128.0, 212.0, 278.0)):
            jitter_x = 2.0 * math.sin(li * 2.1 + sx)
            add_box_ue(bm, (sx * (204.0 + jitter_x), (12.0 if li % 2 == 0 else -10.0), lz),
                       (10.0, 260.0 + 18.0 * (li % 2), 26.0), mat_idx=0, bevel_cm=0.9)

    # Massive overhanging header cap beam (Z = 312..354 cm) + timber crown blocking wedges
    add_box_ue(bm, (0.0, 0.0, 333.0), (446.0, 42.0, 42.0), mat_idx=0, bevel_cm=2.2)
    for bx in (-140.0, 0.0, 140.0):
        add_box_ue(bm, (bx, 0.0, 333.0), (16.0, 46.0, 46.0), mat_idx=1, bevel_cm=0.6)
        add_box_ue(bm, (bx, 0.0, 356.0), (34.0, 24.0, 10.0), mat_idx=0, bevel_cm=0.5)
    # 9 Varied overhead round lagging logs spanning across drift entrance
    for ix in range(-4, 5):
        px = ix * 44.0
        R8.add_cylinder_ue(bm, (px, -162.0, 366.0), (px, 162.0, 368.0), 12.5, 11.8, segs=9, mat_idx=0, bend_cm=1.8)

    return export_timber_kit(bm, "SM_CAV_R10_MineTimberBent", fbx_path, ["DarkWood", "ScaleIron"])


def sculpt_rail_turntable(fbx_path: Path):
    """Hero centerpiece: flush walkable circular forged-iron & weathered-oak mine rail turntable (R=165 cm).
    Pit collar buries -22 cm below terrain; top oak plank deck sits flush at Z=+5.5 cm with twin crossing
    narrow-gauge forged-iron rails (+96 cm gauge along X and Y) & riveted center pivot plate!"""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron, 2=Steel
    R_OUT = 174.0
    R_DECK = 158.0
    n_seg = 36

    # 1) Outer forged-iron curb ring & recessed foundation drum (Z = -22..+6.8 cm -> 0 air gaps!)
    for i in range(n_seg):
        a0 = 2.0 * math.pi * i / n_seg
        a1 = 2.0 * math.pi * (i + 1) / n_seg
        am = 0.5 * (a0 + a1)
        chord = 2.0 * R_OUT * math.sin(math.pi / n_seg) + 2.0
        cx, cy = R_OUT * math.cos(am), R_OUT * math.sin(am)
        yaw = math.degrees(am) + 90.0
        # Deep forged iron curb ring wall
        add_box_ue(bm, (cx, cy, -7.5), (chord, 16.0, 29.0), rot_pyr=(0.0, yaw, 0.0), mat_idx=1, bevel_cm=0.8)
        # Beveled steel top rim flange
        add_box_ue(bm, ((R_OUT - 3.0) * math.cos(am), (R_OUT - 3.0) * math.sin(am), 6.2),
                   (chord, 10.0, 2.8), rot_pyr=(0.0, yaw, 0.0), mat_idx=2, bevel_cm=0.5)

    # 2) Solid base disc under oak planks (Z = -18..+1.5 cm -> watertight!)
    R8.add_cylinder_ue(bm, (0.0, 0.0, -18.0), (0.0, 0.0, 1.5), R_DECK + 4.0, R_DECK + 4.0, segs=32, mat_idx=1)

    # 3) Heavy rough-hewn oak plank deck slats spanning across circular deck (Z = +1.5..+6.0 cm)
    plank_w = 24.0
    for ip in range(-6, 7):
        px = ip * (plank_w + 1.4)
        if abs(px) >= R_DECK - 8.0:
            continue
        half_len = math.sqrt(max(100.0, (R_DECK - 4.0) ** 2 - px * px))
        pz = 3.8 + 0.35 * math.sin(ip * 1.9)
        add_box_ue(bm, (px, 0.0, pz), (plank_w, half_len * 2.0, 4.6), mat_idx=0, bevel_cm=0.6)

    # 4) Inner circular iron rim band + 16 perimeter bolt rivets + locking pin housings at 4 cardinal points
    for i in range(n_seg):
        a0 = 2.0 * math.pi * i / n_seg
        a1 = 2.0 * math.pi * (i + 1) / n_seg
        am = 0.5 * (a0 + a1)
        chord = 2.0 * R_DECK * math.sin(math.pi / n_seg) + 1.5
        add_box_ue(bm, (R_DECK * math.cos(am), R_DECK * math.sin(am), 5.6),
                   (chord, 7.5, 4.2), rot_pyr=(0.0, math.degrees(am) + 90.0, 0.0), mat_idx=1, bevel_cm=0.5)
    for k in range(4):
        ang = k * 0.5 * math.pi + 0.25 * math.pi
        add_box_ue(bm, ((R_OUT + 4.0) * math.cos(ang), (R_OUT + 4.0) * math.sin(ang), 6.5),
                   (18.0, 14.0, 5.5), rot_pyr=(0.0, math.degrees(ang), 0.0), mat_idx=1, bevel_cm=0.5)

    # 5) Central riveted forged-iron turntable pivot plate (R = 30 cm, Z = +5.2..+7.6 cm)
    R8.add_cylinder_ue(bm, (0.0, 0.0, 5.0), (0.0, 0.0, 7.6), 30.0, 28.5, segs=20, mat_idx=1)
    R8.add_cylinder_ue(bm, (0.0, 0.0, 7.4), (0.0, 0.0, 9.0), 11.0, 9.5, segs=12, mat_idx=2)
    for k in range(8):
        a = 2.0 * math.pi * k / 8.0
        R8.add_cylinder_ue(bm, (22.0 * math.cos(a), 22.0 * math.sin(a), 7.2),
                           (22.0 * math.cos(a), 22.0 * math.sin(a), 8.6), 2.0, 1.8, segs=6, mat_idx=2)

    # 6) Crossing narrow-gauge forged-iron rails (gauge = 96 cm -> ±48 cm along X and Y, Z = +6.0..+12.0 cm)
    for s in (-48.0, 48.0):
        # N-S rails (along Y)
        add_box_ue(bm, (s, 0.0, 8.2), (6.4, (R_DECK - 4.0) * 2.0, 4.4), mat_idx=1, bevel_cm=0.4)
        add_box_ue(bm, (s, 0.0, 11.0), (4.6, (R_DECK - 4.0) * 2.0, 2.4), mat_idx=2, bevel_cm=0.3)
        # W-E rails (along X)
        add_box_ue(bm, (0.0, s, 8.2), ((R_DECK - 4.0) * 2.0, 6.4, 4.4), mat_idx=1, bevel_cm=0.4)
        add_box_ue(bm, (0.0, s, 11.0), ((R_DECK - 4.0) * 2.0, 4.6, 2.4), mat_idx=2, bevel_cm=0.3)

    return export_timber_kit(bm, "SM_CAV_R10_RailTurntable", fbx_path, ["DarkWood", "ScaleIron", "Steel"])


def sculpt_mine_rails_network(fbx_path: Path, comb_terr_bvh, world_origin_xyz):
    """Builds ALL 4 narrow-gauge rail tracks in Mine Room 01 conformed directly to exact comb_terr_bvh!
    Every single oak sleeper left/mid/right buries -9.0 cm below local terrain -> 0.0 cm floating!"""
    bm = bmesh.new()
    # Slots: 0=ScaleIron, 1=Steel, 2=DarkWood
    ox0, oy0, oz0 = world_origin_xyz

    def local_ground_z(lx, ly):
        h, _ = R8.bvh_ray_down(comb_terr_bvh, ox0 + lx, oy0 + ly, start_z=450.0)
        return (h.z - oz0) if h is not None else 0.0

    profile = [
        (-3.6, 0.0), (3.6, 0.0), (3.2, 1.8), (1.9, 2.4), (1.9, 5.4), (3.0, 6.0),
        (2.8, 8.4), (-2.8, 8.4), (-3.0, 6.0), (-1.9, 5.4), (-1.9, 2.4), (-3.2, 1.8),
    ]
    np_prof = len(profile)

    def add_track_polyline(world_pts, sleeper_stride=2, track_name="", end_tie=True):
        lpts = [(wx - ox0, wy - oy0) for wx, wy in world_pts]
        tangents = []
        for i in range(len(lpts)):
            p0 = lpts[max(0, i - 1)]
            p1 = lpts[min(len(lpts) - 1, i + 1)]
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            ll = max(1e-5, math.hypot(dx, dy))
            tangents.append((dx / ll, dy / ll))

        # Sleepers buried -9.5 cm below lowest of left/mid/right terrain
        sleeper_indices = list(range(0, len(lpts), sleeper_stride))
        if end_tie and (len(lpts) - 1) not in sleeper_indices:
            sleeper_indices.append(len(lpts) - 1)
        for i in sleeper_indices:
            cx, cy = lpts[i]
            tx, ty = tangents[i]
            nx, ny = -ty, tx
            yaw = math.degrees(math.atan2(ty, tx))
            z_l = local_ground_z(cx - nx * 72.0, cy - ny * 72.0)
            z_m = local_ground_z(cx, cy)
            z_r = local_ground_z(cx + nx * 72.0, cy + ny * 72.0)
            z_top = max(z_l, z_m, z_r) + 3.0
            z_bot = min(z_l, z_m, z_r) - 9.5
            sh_z = max(12.5, z_top - z_bot)
            add_box_ue(bm, (cx, cy, 0.5 * (z_top + z_bot)), (15.0, 146.0, sh_z), rot_pyr=(0.0, yaw, 0.0), mat_idx=2, bevel_cm=1.0)
            for side in (-1, 1):
                px_t, py_t = cx + nx * (48.0 * side), cy + ny * (48.0 * side)
                add_box_ue(bm, (px_t, py_t, z_top + 0.9), (11.0, 12.0, 2.2), rot_pyr=(0.0, yaw, 0.0), mat_idx=0, bevel_cm=0.3)

        # Smooth continuous twin forged-iron rails
        base_zs = []
        for i in range(len(lpts)):
            cx, cy = lpts[i]
            tx, ty = tangents[i]
            nx, ny = -ty, tx
            base_zs.append(max(
                local_ground_z(cx - nx * 48.0, cy - ny * 48.0),
                local_ground_z(cx, cy),
                local_ground_z(cx + nx * 48.0, cy + ny * 48.0),
            ) + 3.5)
        smooth_zs = [
            0.25 * base_zs[max(0, i - 1)] + 0.50 * base_zs[i] + 0.25 * base_zs[min(len(base_zs) - 1, i + 1)]
            for i in range(len(base_zs))
        ]
        for side in (-1, 1):
            rings = []
            for i in range(len(lpts)):
                x0, y0 = lpts[i]
                tx, ty = tangents[i]
                nx, ny = -ty, tx
                bx, by = x0 + nx * (48.0 * side), y0 + ny * (48.0 * side)
                rz0 = smooth_zs[i]
                rings.append([bm.verts.new(R8.ue_to_bl((bx + nx * loff, by + ny * loff, rz0 + zc))) for loff, zc in profile])
            for i in range(len(rings) - 1):
                r0, r1 = rings[i], rings[i + 1]
                for k in range(np_prof):
                    kn = (k + 1) % np_prof
                    f = bm.faces.new((r0[k], r1[k], r1[kn], r0[kn]))
                    f.material_index = 1 if (5 <= k <= 7) else 0
                    f.smooth = False
            for r_end, rev in ((rings[0], False), (rings[-1], True)):
                f = bm.faces.new(tuple(reversed(r_end)) if rev else tuple(r_end))
                f.material_index = 0

    def sample_seg(p0, p1, n_steps):
        return [(lerp(p0[0], p1[0], i / n_steps), lerp(p0[1], p1[1], i / n_steps)) for i in range(n_steps + 1)]

    # 1) Entry Track: Split Room Portal (5542, -3647) smoothly joins X=5550 -> Turntable North rim (5550, -5935)
    entry_pts = []
    n_en = 42
    for i in range(n_en + 1):
        t = i / n_en
        wx = lerp(5542.0, 5550.0, smoothstep(0.0, 0.25, t))
        wy = lerp(-3647.0, -5935.0, t)
        entry_pts.append((wx, wy))
    add_track_polyline(entry_pts, sleeper_stride=2, track_name="entry")

    # 2) South Exit Track: Turntable South rim (5550, -6265) -> Deep Exit Portal (5550, -7640)
    add_track_polyline(sample_seg((5550.0, -6265.0), (5550.0, -7640.0), 26), sleeper_stride=2, track_name="south_exit")

    # 3) West Loading Spur: Turntable West rim (5385, -6100) -> Under Ore Chute (5025, -6100)
    add_track_polyline(sample_seg((5385.0, -6100.0), (5025.0, -6100.0), 8), sleeper_stride=2, track_name="west_spur")

    # 4) East Ore-Face Spur: Turntable East rim (5715, -6100) -> gently curves SE toward derailed cart (6340, -6215)
    east_pts = []
    n_ea = 12
    for i in range(n_ea + 1):
        t = i / n_ea
        wx = lerp(5715.0, 6340.0, t)
        wy = -6100.0 - 115.0 * (t ** 1.65)
        east_pts.append((wx, wy))
    add_track_polyline(east_pts, sleeper_stride=2, track_name="east_spur")

    # Track end wooden bumper stop on West spur at (5018, -6100)
    bx, by = 5018.0 - ox0, -6100.0 - oy0
    bz = local_ground_z(bx, by)
    add_box_ue(bm, (bx, by, bz + 12.0), (16.0, 128.0, 36.0), mat_idx=2, bevel_cm=1.0)
    add_box_ue(bm, (bx + 6.0, by, bz + 22.0), (6.0, 118.0, 12.0), mat_idx=0, bevel_cm=0.4)

    return export_timber_kit(bm, "SM_CAV_R10_MineRailsNetwork", fbx_path, ["ScaleIron", "Steel", "DarkWood"],
                             floor_z_fn=lambda lx, ly: local_ground_z(lx, ly))


def sculpt_west_mezzanine_deck(fbx_path: Path, terrain_bvh):
    """Elevated 1.62m weathered-oak timber loading platform + wide 14.6 deg cleated NW ramp +
    SW flanking timber/stone descent steps + heavy knee-braced bents embedded -35 cm into exact terrain_bvh!
    Local origin = (0, 0, 0) in UE world coordinates so EVERY post and step conforms 100% to terrain!"""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron, 2=HostRock

    def ground_z(wx, wy):
        h, _ = R8.bvh_ray_down(terrain_bvh, wx, wy, start_z=450.0)
        return h.z if h is not None else FLOOR_Z

    # 1) Main Elevated Timber Deck (X = DECK_X0..DECK_X1, Y = DECK_Y0..DECK_Y1, top surface EXACT Z = 180.0 cm!)
    # Solid watertight timber subfloor under beveled planks (zero hairline ray/light gaps between planks!)
    add_box_ue(bm, (0.5 * (DECK_X0 + DECK_X1), 0.5 * (DECK_Y0 + DECK_Y1), DECK_Z - 6.5),
               (DECK_X1 - DECK_X0 - 4.0, DECK_Y1 - DECK_Y0 - 4.0, 5.5), mat_idx=0, bevel_cm=0.4)
    # Staggered multi-length rough-hewn oak deck planks (2-piece butt-jointed across X with subtle relief & recessed bolt heads!)
    n_planks = 38
    pw = (DECK_Y1 - DECK_Y0) / n_planks
    deck_w = DECK_X1 - DECK_X0
    for i in range(n_planks):
        py = DECK_Y0 + (i + 0.5) * pw
        pz_var = 0.35 * math.sin(i * 2.7) + 0.15 * math.cos(i * 5.3)
        split_frac = 0.36 if (i % 3 == 0) else (0.64 if (i % 3 == 1) else 0.50)
        x_mid = DECK_X0 + deck_w * split_frac
        w_l = (x_mid - DECK_X0) - 0.8
        w_r = (DECK_X1 - x_mid) - 0.8
        add_box_ue(bm, (DECK_X0 + 0.5 * w_l, py, DECK_Z - 4.0 + pz_var), (w_l, pw - 1.4, 8.0), mat_idx=0, bevel_cm=0.7)
        add_box_ue(bm, (DECK_X1 - 0.5 * w_r, py, DECK_Z - 4.0 - pz_var * 0.6), (w_r, pw - 1.4, 8.0), mat_idx=0, bevel_cm=0.7)
    # Recessed forged-iron perimeter edge wear strips & nail-plate straps along East deck edge
    add_box_ue(bm, (DECK_X1 - 2.5, 0.5 * (DECK_Y0 + DECK_Y1), DECK_Z - 3.5), (5.5, DECK_Y1 - DECK_Y0, 9.0), mat_idx=1, bevel_cm=0.4)

    # Heavy longitudinal stringer beams under deck (Z = 152..172 cm)
    for sx in (DECK_X0 + 28.0, 0.5 * (DECK_X0 + DECK_X1), DECK_X1 - 28.0):
        add_box_ue(bm, (sx, 0.5 * (DECK_Y0 + DECK_Y1), DECK_Z - 18.0),
                   (24.0, (DECK_Y1 - DECK_Y0) + 16.0, 22.0), mat_idx=0, bevel_cm=1.4)

    # 5 Heavy Transverse Timber Support Bents with Carved Stone Plinth Footings, Bolted Iron Shoes & Diagonal X-Bracing!
    bent_ys = [lerp(DECK_Y0 + 30.0, DECK_Y1 - 30.0, k / 4.0) for k in range(5)]
    for bi, by in enumerate(bent_ys):
        # Cross cap girder under stringers (Z = 132..154 cm)
        add_box_ue(bm, (0.5 * (DECK_X0 + DECK_X1), by, DECK_Z - 37.0),
                   ((DECK_X1 - DECK_X0) + 22.0, 26.0, 22.0), mat_idx=0, bevel_cm=1.4)
        for px in (DECK_X0 + 30.0, 0.5 * (DECK_X0 + DECK_X1), DECK_X1 - 30.0):
            gz = ground_z(px, by)
            z_bot = gz - 36.0
            z_top = DECK_Z - 26.0
            add_box_ue(bm, (px, by, 0.5 * (z_bot + z_top)), (26.0, 26.0, z_top - z_bot), mat_idx=0, bevel_cm=1.6)
            # Carved dark stone pier footing block buried -28 cm into terrain + bolted forged iron collar shoe!
            add_box_ue(bm, (px, by, gz - 4.0), (42.0, 42.0, 44.0), mat_idx=2, bevel_cm=2.2)
            add_box_ue(bm, (px, by, gz + 20.0), (31.0, 31.0, 14.0), mat_idx=1, bevel_cm=0.6)
            # Top iron T-strap bracket + bolts
            add_box_ue(bm, (px, by, DECK_Z - 37.0), (31.0, 31.0, 18.0), mat_idx=1, bevel_cm=0.6)
            add_box_ue(bm, (px + 14.0, by, DECK_Z - 48.0), (4.0, 12.0, 36.0), mat_idx=1, bevel_cm=0.3)
        # True endpoint-to-endpoint diagonal timber knee braces (chamfered 8-seg timber struts!)
        R8.add_cylinder_ue(bm, (DECK_X1 - 30.0, by, DECK_Z - 92.0), (DECK_X1 - 92.0, by, DECK_Z - 34.0), 8.5, 8.5, segs=8, mat_idx=0)
        R8.add_cylinder_ue(bm, (DECK_X0 + 30.0, by, DECK_Z - 92.0), (DECK_X0 + 92.0, by, DECK_Z - 34.0), 8.5, 8.5, segs=8, mat_idx=0)
        # Under-deck structural horizontal tie beam & diagonal cross-brace on outer bents (bi=0, 4)
        if bi in (0, 4):
            gz_m = ground_z(0.5 * (DECK_X0 + DECK_X1), by)
            R8.add_cylinder_ue(bm, (DECK_X0 + 32.0, by, gz_m + 35.0), (0.5 * (DECK_X0 + DECK_X1), by, DECK_Z - 42.0), 7.5, 7.5, segs=8, mat_idx=0)
    # Longitudinal endpoint-to-endpoint knee braces along East front stringer
    for by in bent_ys:
        if by > DECK_Y0 + 80.0:
            R8.add_cylinder_ue(bm, (DECK_X1 - 30.0, by, DECK_Z - 84.0), (DECK_X1 - 30.0, by - 58.0, DECK_Z - 20.0), 8.0, 8.0, segs=8, mat_idx=0)
        if by < DECK_Y1 - 80.0:
            R8.add_cylinder_ue(bm, (DECK_X1 - 30.0, by, DECK_Z - 84.0), (DECK_X1 - 30.0, by + 58.0, DECK_Z - 20.0), 8.0, 8.0, segs=8, mat_idx=0)

    # 2) Protective Heavy Timber Guardrail along East Edge (clean gaps for Ore Chute Y=-6240..-5960 & SW Jump-Down Y=-6510..-6340!)
    def add_rail_segment(x_rail, y_start, y_end):
        seg_len = abs(y_end - y_start)
        ym = 0.5 * (y_start + y_end)
        # Beveled heavy top cap rail + mid rail + toe-kick curb beam
        add_box_ue(bm, (x_rail, ym, DECK_Z + 90.0), (14.0, seg_len + 14.0, 10.0), mat_idx=0, bevel_cm=0.8)
        add_box_ue(bm, (x_rail, ym, DECK_Z + 49.0), (10.0, seg_len + 8.0, 9.0), mat_idx=0, bevel_cm=0.6)
        add_box_ue(bm, (x_rail, ym, DECK_Z + 9.0),  (10.0, seg_len + 6.0, 16.0), mat_idx=0, bevel_cm=0.5)
        n_posts = max(2, int(round(seg_len / 120.0)) + 1)
        for k in range(n_posts):
            py = lerp(y_start, y_end, k / max(1, n_posts - 1))
            add_box_ue(bm, (x_rail, py, DECK_Z + 44.0), (15.0, 15.0, 104.0), mat_idx=0, bevel_cm=0.9)
            add_box_ue(bm, (x_rail, py, DECK_Z + 7.0),  (19.0, 19.0, 16.0), mat_idx=1, bevel_cm=0.4)
            add_box_ue(bm, (x_rail, py, DECK_Z + 86.0), (18.0, 18.0, 8.0),  mat_idx=1, bevel_cm=0.3)
            # Subtle diagonal stiffener strut inside alternating handrail bays
            if k < n_posts - 1 and k % 2 == 0:
                py_next = lerp(y_start, y_end, (k + 1) / max(1, n_posts - 1))
                R8.add_cylinder_ue(bm, (x_rail, py + 6.0, DECK_Z + 14.0), (x_rail, py_next - 6.0, DECK_Z + 84.0), 4.2, 4.2, segs=6, mat_idx=0)

    add_rail_segment(DECK_X1 - 12.0, -5940.0, DECK_Y1 - 10.0)
    add_rail_segment(DECK_X1 - 12.0, -6340.0, -6245.0)

    # 3) Wide Cleated NW Timber Plank Ramp (X = 4560..4800, Y = -4840 [ground] -> -5460 [DECK_Z=180])
    rcx = 0.5 * (RAMP_X0 + RAMP_X1)
    rw = RAMP_X1 - RAMP_X0
    z_bot_r = ground_z(rcx, RAMP_Y_BOT) - 2.0
    z_top_r = DECK_Z
    run_y = abs(RAMP_Y_TOP - RAMP_Y_BOT)  # 620 cm
    rise_z = z_top_r - z_bot_r            # ~164 cm
    ramp_len = math.hypot(run_y, rise_z)
    ramp_ang = math.degrees(math.atan2(rise_z, run_y))  # ~14.8 deg! (climbing toward -Y -> roll = -ramp_ang? Check!)
    # Verify exact sign: in UE right-handed local->world, let's build ramp using exact plank slices along Y (100% immune to Euler sign error!)
    n_rplanks = 22
    for i in range(n_rplanks):
        t0 = i / n_rplanks
        t1 = (i + 1) / n_rplanks
        tm = 0.5 * (t0 + t1)
        py = lerp(RAMP_Y_BOT, RAMP_Y_TOP, tm)
        pz = lerp(z_bot_r, z_top_r, tm)
        step_y = run_y / n_rplanks + 3.0
        # Build true sloped solid ramp deck planks (pitch = 0, yaw = -90 so local +X points -Y, then pitch = +ramp_ang climbs!)
        # Actually use exact vertex quad per slice so top surface is a 100% mathematically smooth continuous 14.8-deg plane!
        y0s = lerp(RAMP_Y_BOT, RAMP_Y_TOP, t0)
        y1s = lerp(RAMP_Y_BOT, RAMP_Y_TOP, t1)
        z0s = lerp(z_bot_r, z_top_r, t0)
        z1s = lerp(z_bot_r, z_top_r, t1)
        thick = 18.0
        # 8 corners of sloped deck segment (strictly convex watertight solid!)
        c_pts = [
            (RAMP_X0, y0s, z0s - thick), (RAMP_X1, y0s, z0s - thick),
            (RAMP_X1, y1s, z1s - thick), (RAMP_X0, y1s, z1s - thick),
            (RAMP_X0, y0s, z0s),         (RAMP_X1, y0s, z0s),
            (RAMP_X1, y1s, z1s),         (RAMP_X0, y1s, z1s),
        ]
        vs = [bm.verts.new(R8.ue_to_bl(p)) for p in c_pts]
        for idxs in [
            (0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1),
            (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0),
        ]:
            f = bm.faces.new([vs[k] for k in idxs])
            f.material_index = 0
            f.smooth = False
        # Anti-slip traction wooden cleat strip every 2nd plank (subtle 1.6 cm proud rib!)
        if i % 2 == 1 and 1 <= i <= n_rplanks - 2:
            add_box_ue(bm, (rcx, py, pz + 0.6), (rw - 12.0, 7.5, 2.6), mat_idx=0, bevel_cm=0.4)

    # Grounded foundation apron block under ramp toe (Y = -4820..-4880, embeds -24 cm into floor -> 0 gap!)
    add_box_ue(bm, (rcx, RAMP_Y_BOT + 12.0, z_bot_r - 12.0), (rw + 12.0, 56.0, 26.0), mat_idx=0, bevel_cm=1.0)
    # Ramp intermediate vertical timber support posts buried -32 cm into terrain!
    for ty_frac in (0.35, 0.70):
        py = lerp(RAMP_Y_BOT, RAMP_Y_TOP, ty_frac)
        pz_top = lerp(z_bot_r, z_top_r, ty_frac) - 10.0
        for px in (RAMP_X0 + 18.0, RAMP_X1 - 18.0):
            gz = ground_z(px, py)
            z_b = gz - 32.0
            if pz_top > z_b + 12.0:
                add_box_ue(bm, (px, py, 0.5 * (z_b + pz_top)), (22.0, 22.0, pz_top - z_b), mat_idx=0, bevel_cm=1.0)
                add_box_ue(bm, (px, py, gz + 6.0), (26.0, 26.0, 18.0), mat_idx=1, bevel_cm=0.5)
    # Continuous smooth sloped timber stringer & low safety curb along BOTH ramp sides (ZERO sawtooth blocks!)
    for cx0, cx1, dz_bot, dz_top in [
        (RAMP_X1 - 14.0, RAMP_X1 + 2.0, -20.0, 11.0),  # East outer smooth sloped stringer + safety curb
        (RAMP_X0 - 2.0,  RAMP_X0 + 12.0, -20.0, 8.0),  # West inner smooth sloped stringer + curb
    ]:
        c_pts = [
            (cx0, RAMP_Y_BOT, z_bot_r + dz_bot), (cx1, RAMP_Y_BOT, z_bot_r + dz_bot),
            (cx1, RAMP_Y_TOP, z_top_r + dz_bot), (cx0, RAMP_Y_TOP, z_top_r + dz_bot),
            (cx0, RAMP_Y_BOT, z_bot_r + dz_top), (cx1, RAMP_Y_BOT, z_bot_r + dz_top),
            (cx1, RAMP_Y_TOP, z_top_r + dz_top), (cx0, RAMP_Y_TOP, z_top_r + dz_top),
        ]
        vs = [bm.verts.new(R8.ue_to_bl(p)) for p in c_pts]
        for idxs in [(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]:
            f = bm.faces.new([vs[k] for k in idxs])
            f.material_index = 0
            f.smooth = False

    # 4) SW Secondary Flanking OPEN-STRINGER HEAVY TIMBER STAIRCASE (REPLACES ugly solid blue-grey concrete block!)
    #    Twin chamfered diagonal oak stringer beams + individual beveled oak plank treads with iron L-brackets
    #    + grounded timber support posts on carved stone plinths + outer timber handrail!
    scx = 0.5 * (STEP_X0 + STEP_X1)
    sw = STEP_X1 - STEP_X0
    z_bot_s = ground_z(scx, STEP_Y_BOT) - 2.0
    n_steps = 8
    # Twin solid sloped diagonal oak stringer beams + center stringer beam (Z reaches smoothly from DECK_Z-28 to ground-18!)
    for sx0, sx1 in (
        (STEP_X0 - 2.0, STEP_X0 + 18.0),
        (scx - 9.0, scx + 9.0),
        (STEP_X1 - 18.0, STEP_X1 + 2.0),
    ):
        c_pts = [
            (sx0, STEP_Y_TOP + 12.0, DECK_Z - 42.0), (sx1, STEP_Y_TOP + 12.0, DECK_Z - 42.0),
            (sx1, STEP_Y_BOT - 10.0, z_bot_s - 18.0), (sx0, STEP_Y_BOT - 10.0, z_bot_s - 18.0),
            (sx0, STEP_Y_TOP + 12.0, DECK_Z - 10.0), (sx1, STEP_Y_TOP + 12.0, DECK_Z - 10.0),
            (sx1, STEP_Y_BOT - 10.0, z_bot_s + 14.0), (sx0, STEP_Y_BOT - 10.0, z_bot_s + 14.0),
        ]
        vs = [bm.verts.new(R8.ue_to_bl(p)) for p in c_pts]
        for idxs in [(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]:
            f = bm.faces.new([vs[k] for k in idxs])
            f.material_index = 0
            f.smooth = False
    # Individual thick rough-hewn oak tread planks + bolted iron nosing strips + recessed risers (open carpentry look!)
    for si in range(n_steps):
        t0 = si / n_steps
        t1 = (si + 1) / n_steps
        ym = lerp(STEP_Y_TOP, STEP_Y_BOT, 0.5 * (t0 + t1))
        step_top_z = lerp(DECK_Z - 12.0, z_bot_s + 16.0, si / max(1, n_steps - 1))
        tread_d = abs(STEP_Y_BOT - STEP_Y_TOP) / n_steps + 7.0
        # Double heavy oak tread planks with crisp shadow gap + iron nosing bracket at ends
        add_box_ue(bm, (scx, ym, step_top_z + 2.0), (sw + 10.0, tread_d, 7.5), mat_idx=0, bevel_cm=0.8)
        # Compact timber kick-riser board between stringers (keeps stair collision solid & walkable while leaving open carpentry truss underneath!)
        add_box_ue(bm, (scx, ym - tread_d * 0.42, step_top_z - 9.0), (sw - 4.0, 6.0, 20.0), mat_idx=0, bevel_cm=0.5)
        for ex in (STEP_X0 + 8.0, STEP_X1 - 8.0):
            add_box_ue(bm, (ex, ym, step_top_z - 2.0), (5.0, tread_d * 0.65, 5.0), mat_idx=1, bevel_cm=0.3)
    # Grounded heavy timber sill beam at stair toe (buries -20 cm into floor -> 0.0 cm gap!)
    add_box_ue(bm, (scx, STEP_Y_BOT - 6.0, z_bot_s - 6.0), (sw + 24.0, 40.0, 28.0), mat_idx=2, bevel_cm=1.8)
    # Vertical intermediate timber support bents + carved stone plinths + X-bracing under stairs!
    for frac in (0.35, 0.68):
        py_s = lerp(STEP_Y_TOP, STEP_Y_BOT, frac)
        pz_s = lerp(DECK_Z - 26.0, z_bot_s + 6.0, frac)
        for px in (STEP_X0 + 10.0, STEP_X1 - 10.0):
            gz = ground_z(px, py_s)
            zb = gz - 30.0
            if pz_s > zb + 14.0:
                add_box_ue(bm, (px, py_s, 0.5 * (zb + pz_s)), (20.0, 20.0, pz_s - zb), mat_idx=0, bevel_cm=1.0)
                add_box_ue(bm, (px, py_s, gz - 4.0), (32.0, 32.0, 34.0), mat_idx=2, bevel_cm=1.5)
                add_box_ue(bm, (px, py_s, gz + 14.0), (24.0, 24.0, 12.0), mat_idx=1, bevel_cm=0.4)
        # Cross tie beam & diagonal brace under stairs
        if pz_s > ground_z(scx, py_s) + 52.0:
            add_box_ue(bm, (scx, py_s, pz_s - 10.0), (sw + 8.0, 18.0, 18.0), mat_idx=0, bevel_cm=0.8)
            R8.add_cylinder_ue(bm, (STEP_X0 + 12.0, py_s, ground_z(STEP_X0 + 12.0, py_s) + 22.0),
                               (STEP_X1 - 12.0, py_s, pz_s - 12.0), 6.0, 6.0, segs=6, mat_idx=0)
    # Outer East sloped stair handrail + posts (adds realistic silhouette & safety craft!)
    for frac in (0.05, 0.50, 0.95):
        py_h = lerp(STEP_Y_TOP, STEP_Y_BOT, frac)
        pz_h = lerp(DECK_Z, z_bot_s + 16.0, frac)
        add_box_ue(bm, (STEP_X1 - 4.0, py_h, pz_h + 46.0), (12.0, 12.0, 96.0), mat_idx=0, bevel_cm=0.6)
        add_box_ue(bm, (STEP_X1 - 4.0, py_h, pz_h + 4.0),  (16.0, 16.0, 14.0), mat_idx=1, bevel_cm=0.4)
    R8.add_cylinder_ue(bm, (STEP_X1 - 4.0, STEP_Y_TOP - 8.0, DECK_Z + 88.0),
                       (STEP_X1 - 4.0, STEP_Y_BOT + 8.0, z_bot_s + 104.0), 6.0, 6.0, segs=8, mat_idx=0)
    R8.add_cylinder_ue(bm, (STEP_X1 - 4.0, STEP_Y_TOP - 8.0, DECK_Z + 48.0),
                       (STEP_X1 - 4.0, STEP_Y_BOT + 8.0, z_bot_s + 64.0), 4.5, 4.5, segs=8, mat_idx=0)

    return export_timber_kit(bm, "SM_CAV_R10_WestMezzanineDeck", fbx_path, ["DarkWood", "ScaleIron", "HostRock"],
                             floor_z_fn=ground_z)


def sculpt_ore_chute_and_hoist(fbx_path: Path):
    """Hero West Mezzanine industrial storytelling assembly (AAA detailed carpentry & forged ironwork):
      - Bolted flared plank ore hopper with vertical iron ribs, corner angle brackets, hinged discharge gate & counterweight arm
      - Sloping iron-lined chute trough with bolted cheek stiffeners & heavy knee-braced support truss
      - Heavy crane jib with spoked hand-crank winch wheel, geared ratchet, grooved sheave pulley, iron truss tie-rod & grapple hook!"""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron, 2=HostRock, 3=Rope

    # 1) Bolted Flared Timber Ore Hopper seated solidly on deck (X = -88..+16, Y = -68..+68, Z = 0..126 cm)
    for lx in (-78.0, 6.0):
        for ly in (-58.0, 58.0):
            add_box_ue(bm, (lx, ly, 24.0), (15.0, 15.0, 62.0), mat_idx=0, bevel_cm=0.8)
            add_box_ue(bm, (lx, ly, 5.0),  (20.0, 20.0, 14.0), mat_idx=1, bevel_cm=0.4)
    # Cross-bracing struts between hopper legs
    for sy in (-58.0, 58.0):
        add_box_ue(bm, (-36.0, sy, 22.0), (88.0, 10.0, 10.0), mat_idx=0, bevel_cm=0.5)
    add_box_ue(bm, (-78.0, 0.0, 22.0), (10.0, 120.0, 10.0), mat_idx=0, bevel_cm=0.5)

    # Hopper bin floor + flared planked side walls + vertical forged-iron stiffener ribs + bolted corner gussets
    add_box_ue(bm, (-36.0, 0.0, 50.0), (98.0, 126.0, 9.0), mat_idx=0, bevel_cm=0.6)
    for sy in (-1, 1):
        add_box_ue(bm, (-36.0, sy * 63.0, 88.0), (106.0, 9.0, 74.0), rot_pyr=(0.0, 0.0, -sy * 12.0), mat_idx=0, bevel_cm=0.7)
        add_box_ue(bm, (-36.0, sy * 70.0, 124.0), (116.0, 11.0, 7.0), mat_idx=1, bevel_cm=0.4)
        # 3 vertical forged iron stiffener ribs along outer hopper sides
        for rx in (-72.0, -36.0, 0.0):
            add_box_ue(bm, (rx, sy * 68.5, 88.0), (7.0, 5.0, 76.0), rot_pyr=(0.0, 0.0, -sy * 12.0), mat_idx=1, bevel_cm=0.3)
    add_box_ue(bm, (-88.0, 0.0, 88.0), (9.0, 136.0, 74.0), rot_pyr=(-12.0, 0.0, 0.0), mat_idx=0, bevel_cm=0.7)
    for ry in (-42.0, 0.0, 42.0):
        add_box_ue(bm, (-93.5, ry, 88.0), (5.0, 7.0, 76.0), rot_pyr=(-12.0, 0.0, 0.0), mat_idx=1, bevel_cm=0.3)
    # Front iron-framed sluice gate + counterweight lever arm above chute mouth
    add_box_ue(bm, (12.0, 0.0, 104.0), (8.0, 128.0, 44.0), mat_idx=0, bevel_cm=0.5)
    add_box_ue(bm, (17.0, 0.0, 84.0),  (6.0, 92.0, 34.0),  mat_idx=1, bevel_cm=0.4)
    # Hinged discharge gate counterweight lever extending along +Y side
    R8.add_cylinder_ue(bm, (18.0, -48.0, 100.0), (18.0, 92.0, 126.0), 2.8, 2.5, segs=8, mat_idx=1)
    add_box_ue(bm, (18.0, 90.0, 125.0), (14.0, 14.0, 18.0), mat_idx=1, bevel_cm=0.8)  # Iron counterweight block

    # Dark angular wet ore rubble heap inside hopper + tumbling down chute!
    rng = random.Random(10101)
    for _ in range(26):
        ox = rng.uniform(-74.0, 2.0)
        oy = rng.uniform(-48.0, 48.0)
        oz = rng.uniform(96.0, 122.0) - 0.12 * abs(oy)
        r = rng.uniform(9.0, 17.0)
        add_prism_ue(bm, (ox, oy, oz - r * 0.5), (ox + rng.uniform(-5, 5), oy + rng.uniform(-5, 5), oz + r * 0.65),
                     r, r * 0.68, segs=7, mat_idx=2, tip_len_cm=r * 0.35)

    # 2) Angled Iron-Lined Ore Chute Trough extending out from (X=+8, Z=+56) -> (X=+228, Z=-48) over Cart A!
    x0c, z0c = 4.0, 54.0
    x1c, z1c = 228.0, -48.0
    half_cw = 40.0
    for (y0, y1, dz0, dz1, mi) in [
        (-half_cw, half_cw, -7.0, 0.0, 0),            # Chute plank floor
        (-half_cw - 7.0, -half_cw, -7.0, 28.0, 0),    # Left cheek wall
        (half_cw, half_cw + 7.0, -7.0, 28.0, 0),      # Right cheek wall
        (-half_cw + 1.5, half_cw - 1.5, 0.0, 2.5, 1), # Forged iron wear liner plate inside trough
        (-half_cw - 8.5, -half_cw + 1.0, 26.0, 31.0, 1), # Left top iron cap flange
        (half_cw - 1.0, half_cw + 8.5, 26.0, 31.0, 1),   # Right top iron cap flange
    ]:
        pts = [
            (x0c, y0, z0c + dz0), (x1c, y0, z1c + dz0), (x1c, y1, z1c + dz0), (x0c, y1, z0c + dz0),
            (x0c, y0, z0c + dz1), (x1c, y0, z1c + dz1), (x1c, y1, z1c + dz1), (x0c, y1, z0c + dz1),
        ]
        vs = [bm.verts.new(R8.ue_to_bl(p)) for p in pts]
        for idxs in [(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]:
            f = bm.faces.new([vs[k] for k in idxs])
            f.material_index = mi
            f.smooth = False
    # 3 bolted U-yoke iron bands clamping the chute trough along its run
    for frac in (0.25, 0.55, 0.85):
        ux = lerp(x0c, x1c, frac)
        uz = lerp(z0c, z1c, frac)
        add_box_ue(bm, (ux, 0.0, uz - 9.0), (8.0, (half_cw + 9.0) * 2.0, 5.0), mat_idx=1, bevel_cm=0.3)
        for sy in (-1, 1):
            add_box_ue(bm, (ux, sy * (half_cw + 8.0), uz + 10.0), (8.0, 4.5, 36.0), mat_idx=1, bevel_cm=0.3)
    # Heavy chamfered diagonal chute timber support struts anchoring back to mezzanine face
    for sy in (-38.0, 38.0):
        R8.add_cylinder_ue(bm, (0.0, sy, -55.0), (150.0, sy, -19.0), 8.0, 7.5, segs=8, mat_idx=0)
    # Ore chunks tumbling down inside chute trough!
    for k in range(14):
        t = (k + 0.4) / 14.0
        cx = lerp(24.0, 214.0, t)
        cz = lerp(45.0, -40.0, t) + rng.uniform(3.5, 10.0)
        cy = rng.uniform(-26.0, 26.0)
        r = rng.uniform(7.0, 13.0)
        add_prism_ue(bm, (cx, cy, cz - 5.0), (cx + 2.5, cy, cz + r * 0.65), r, r * 0.68, segs=7, mat_idx=2, tip_len_cm=4.0)

    # 3) Detailed Heavy Timber Crane Hoist Mast, Geared Hand-Winch & Grooved Sheave Jib (local X=-16, Y=-118)
    mx, my = -16.0, -118.0
    add_box_ue(bm, (mx, my, 148.0), (26.0, 26.0, 308.0), mat_idx=0, bevel_cm=1.6)
    add_box_ue(bm, (mx, my, 12.0),  (34.0, 34.0, 26.0),  mat_idx=1, bevel_cm=0.6)
    add_box_ue(bm, (mx, my, 168.0), (32.0, 32.0, 18.0),  mat_idx=1, bevel_cm=0.5)
    add_box_ue(bm, (mx, my, 278.0), (32.0, 32.0, 20.0),  mat_idx=1, bevel_cm=0.5)
    # Chamfered diagonal crane jib boom + iron tension tie-rod with central turnbuckle sleeve
    R8.add_cylinder_ue(bm, (mx, my, 168.0), (mx + 226.0, my + 22.0, 304.0), 11.0, 9.5, segs=8, mat_idx=0)
    R8.add_cylinder_ue(bm, (mx, my, 280.0), (mx + 212.0, my + 21.0, 298.0), 3.2, 3.2, segs=8, mat_idx=1)
    add_box_ue(bm, (mx + 106.0, my + 10.5, 289.0), (28.0, 8.0, 8.0), mat_idx=1, bevel_cm=0.4)  # Iron turnbuckle
    # Grooved cast-iron sheave pulley wheel & twin cheek plates at boom tip
    tip_x, tip_y, tip_z = mx + 216.0, my + 21.0, 298.0
    for sy in (-7.5, 7.5):
        add_box_ue(bm, (tip_x, tip_y + sy, tip_z - 4.0), (28.0, 3.5, 26.0), mat_idx=1, bevel_cm=0.4)
    R8.add_cylinder_ue(bm, (tip_x, tip_y - 5.5, tip_z - 8.0), (tip_x, tip_y + 5.5, tip_z - 8.0), 13.0, 13.0, segs=16, mat_idx=1)
    # Detailed geared hand-crank winch assembly mounted on mast (Z = 98 cm): twin side cheek plates, coiled drum, spoked wheel & handle!
    for sy in (-22.0, 22.0):
        add_box_ue(bm, (mx - 16.0, my + sy, 98.0), (28.0, 4.5, 34.0), mat_idx=1, bevel_cm=0.4)
    R8.add_cylinder_ue(bm, (mx - 16.0, my - 20.0, 98.0), (mx - 16.0, my + 20.0, 98.0), 12.0, 12.0, segs=16, mat_idx=1)
    # Spoked cast-iron ratchet/handwheel on winch side (my + 26)
    R8.add_cylinder_ue(bm, (mx - 16.0, my + 24.5, 98.0), (mx - 16.0, my + 28.5, 98.0), 18.0, 18.0, segs=16, mat_idx=1)
    R8.add_cylinder_ue(bm, (mx - 16.0, my + 28.0, 98.0), (mx - 16.0, my + 38.0, 98.0), 3.0, 3.0, segs=8, mat_idx=1)
    R8.add_cylinder_ue(bm, (mx - 16.0, my + 36.0, 98.0), (mx - 16.0, my + 36.0, 124.0), 2.8, 2.8, segs=8, mat_idx=1)
    R8.add_cylinder_ue(bm, (mx - 16.0, my + 36.0, 124.0), (mx - 16.0, my + 48.0, 124.0), 2.6, 2.6, segs=8, mat_idx=0)  # Wooden crank grip
    # Taut forged-iron hoist cable + shackle + curved forged cargo hook (well clear above floor at Z = 58..78 cm!)
    R8.add_cylinder_ue(bm, (mx - 16.0, my, 108.0), (tip_x, tip_y, tip_z - 6.0), 2.0, 2.0, segs=8, mat_idx=1)
    R8.add_cylinder_ue(bm, (tip_x, tip_y, tip_z - 8.0), (tip_x, tip_y, 76.0), 2.1, 2.1, segs=8, mat_idx=1)
    R8.add_cylinder_ue(bm, (tip_x, tip_y, 70.0), (tip_x, tip_y, 82.0), 6.5, 5.5, segs=10, mat_idx=1)  # Weighted hook ball
    add_box_ue(bm, (tip_x, tip_y, 64.0), (7.0, 7.0, 14.0), mat_idx=1, bevel_cm=0.5)
    add_box_ue(bm, (tip_x + 5.0, tip_y, 56.0), (15.0, 5.5, 7.0), mat_idx=1, bevel_cm=0.5)
    add_box_ue(bm, (tip_x + 11.0, tip_y, 61.0), (5.5, 5.5, 11.0), mat_idx=1, bevel_cm=0.4)

    return export_timber_kit(bm, "SM_CAV_R10_OreChuteAndHoist", fbx_path, ["DarkWood", "ScaleIron", "HostRock", "Rope"])


def sculpt_timber_shoring_prop(fbx_path: Path):
    """Sleek, authentic heavy chamfered 8-sided oak raking mine-wall shoring prop + cleanly mortised lower
    buttress strut, tight flush forged-iron strap collars with rivets, flush-seating bevelled oak wall head-pad
    and compact driven tightening wedges (replaces bulky double-block head & floating collars!)."""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron
    # Heavy grounded timber sole-plate + tight iron anchor shoe at floor contact (Z = -22..+8 cm -> 0 air gaps!)
    add_box_ue(bm, (-8.0, 0.0, -5.0), (78.0, 44.0, 26.0), mat_idx=0, bevel_cm=1.6)
    add_box_ue(bm, (4.0, 0.0, 10.0),  (32.5, 32.5, 14.0), rot_pyr=(16.0, 0.0, 0.0), mat_idx=1, bevel_cm=0.6)
    # Main chamfered 8-sided heavy oak raking beam from (0, 0, -24) to (135, 0, 445)
    R8.add_cylinder_ue(bm, (0.0, 0.0, -24.0), (135.0, 0.0, 445.0), 14.8, 13.8, segs=8, mat_idx=0)
    # Cleanly mortised secondary lower diagonal buttress knee strut (-30, 0, 0) -> (52, 0, 178)
    R8.add_cylinder_ue(bm, (-30.0, 0.0, 0.0), (52.0, 0.0, 178.0), 9.0, 8.6, segs=8, mat_idx=0)
    # Sleek tight-hugging forged-iron band collars (only ~1.2 cm proud of timber face) with forged rivet studs!
    for cx, cz, cw, ch in [
        (56.0, 182.0, 31.2, 11.0),
        (104.0, 336.0, 29.8, 10.0),
    ]:
        add_box_ue(bm, (cx, 0.0, cz), (cw, cw, ch), rot_pyr=(16.0, 0.0, 0.0), mat_idx=1, bevel_cm=0.5)
        for sx in (-1, 1):
            for sy in (-1, 1):
                add_box_ue(bm, (cx + sx * (cw * 0.49), sy * (cw * 0.30), cz), (2.4, 2.4, 2.4), rot_pyr=(16.0, 0.0, 0.0), mat_idx=1, bevel_cm=0.2)
    # Clean single flush-bevelled rock-bearing oak head-pad seating smoothly into VDB rock wall + compact tucked wedges!
    add_box_ue(bm, (134.0, 0.0, 434.0), (20.0, 62.0, 44.0), rot_pyr=(16.0, 0.0, 0.0), mat_idx=0, bevel_cm=2.2)
    add_box_ue(bm, (124.0, 0.0, 424.0), (14.0, 32.0, 12.0), rot_pyr=(16.0, 0.0, 0.0), mat_idx=1, bevel_cm=0.5)  # Forged head strap
    for wy in (-14.0, 14.0):
        add_box_ue(bm, (126.0, wy, 416.0), (14.0, 9.0, 7.0), rot_pyr=(20.0, 0.0, 0.0), mat_idx=0, bevel_cm=0.4)
    return export_timber_kit(bm, "SM_CAV_R10_TimberShoringProp", fbx_path, ["DarkWood", "ScaleIron"])


def sculpt_hero_mine_ore_cart(fbx_path: Path):
    """High-detail AAA Narrow-Gauge Quarry Ore Cart (gauge = 96 cm, length 184 cm, width 116 cm, height 128 cm):
      - Heavy riveted steel-strapped rough-hewn oak plank body with flared trapezoidal sides & rolled steel lip
      - Hinged front dump-gate with forged latch bar & iron push-handles
      - Bolted timber underframe chassis with twin steel bumpers, coupling chain rings & cast-iron axle boxes
      - 4 detailed 16-seg flanged 6-spoke cast-iron mine wheels resting cleanly at Z=0
      - Sculpted multi-faceted dark quarry iron-ore mound heaped inside!"""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron, 2=HostRock
    # 1) 4 Detailed Flanged 6-Spoke Cast-Iron Mine Wheels (wheel bottom at Z = 0.0 cm, axle center Z = 20.0 cm, gauge = ±48 cm along Y!)
    W_R = 20.0
    for ax in (-46.0, 46.0):
        # Solid forged steel axle shaft + twin cast-iron pillow-block axle bearings
        R8.add_cylinder_ue(bm, (ax, -56.0, W_R), (ax, 56.0, W_R), 3.6, 3.6, segs=10, mat_idx=1)
        for sy in (-40.0, 40.0):
            add_box_ue(bm, (ax, sy, W_R + 6.0), (14.0, 10.0, 14.0), mat_idx=1, bevel_cm=0.6)
        for sy in (-1, 1):
            wy = sy * 48.0
            # Outer wheel tread rim (Z bottom = 0.0 cm) + inner rail guide flange (R=22.5 cm tucked inside gauge!)
            R8.add_cylinder_ue(bm, (ax, wy - 4.0, W_R), (ax, wy + 4.0, W_R), W_R, W_R, segs=18, mat_idx=1)
            R8.add_cylinder_ue(bm, (ax, wy - sy * 5.2, W_R), (ax, wy - sy * 2.5, W_R), W_R + 2.4, W_R + 2.4, segs=18, mat_idx=1)
            # Hub boss + 6 radial spoke ribs protruding subtly on outer wheel face
            R8.add_cylinder_ue(bm, (ax, wy - 5.5, W_R), (ax, wy + 5.5, W_R), 6.2, 6.2, segs=12, mat_idx=1)
            for sp in range(6):
                ang = sp * (math.pi / 3.0)
                dx_s = math.cos(ang) * (W_R - 3.5)
                dz_s = math.sin(ang) * (W_R - 3.5)
                R8.add_cylinder_ue(bm, (ax, wy + sy * 3.8, W_R), (ax + dx_s, wy + sy * 3.8, W_R + dz_s), 2.1, 1.8, segs=6, mat_idx=1)

    # 2) Heavy Bolted Oak Underframe Chassis (Z = 28..42 cm) + Twin Forged Iron Bumpers & Coupling Rings!
    for sy in (-38.0, 38.0):
        add_box_ue(bm, (0.0, sy, 35.0), (186.0, 13.0, 14.0), mat_idx=0, bevel_cm=1.0)
    for sx in (-86.0, -46.0, 0.0, 46.0, 86.0):
        add_box_ue(bm, (sx, 0.0, 35.0), (12.0, 96.0, 13.0), mat_idx=0, bevel_cm=0.8)
    # Front & rear curved iron bumper plates + drawbar coupling hooks
    for sx in (-1, 1):
        add_box_ue(bm, (sx * 95.0, 0.0, 35.0), (6.0, 68.0, 14.0), mat_idx=1, bevel_cm=0.8)
        for by in (-22.0, 22.0):
            add_box_ue(bm, (sx * 100.0, by, 35.0), (8.0, 14.0, 12.0), mat_idx=1, bevel_cm=1.2)
        R8.add_cylinder_ue(bm, (sx * 96.0, -5.0, 33.0), (sx * 108.0, 5.0, 33.0), 2.4, 2.4, segs=8, mat_idx=1)

    # 3) Heavy Planked & Iron-Strapped Trapezoidal Ore Box (Z = 42..118 cm)
    # Solid watertight plank bottom floor
    add_box_ue(bm, (0.0, 0.0, 44.5), (168.0, 96.0, 6.0), mat_idx=0, bevel_cm=0.5)
    # 5 horizontal beveled side plank tiers flaring outward from ±48 cm to ±58 cm!
    for tier in range(5):
        tz = 52.0 + tier * 14.5
        flare_y = 48.0 + tier * 2.4
        flare_x = 82.0 + tier * 1.8
        for sy in (-1, 1):
            add_box_ue(bm, (0.0, sy * flare_y, tz), (flare_x * 2.0 + 4.0, 6.2, 13.2), rot_pyr=(0.0, 0.0, -sy * 8.5), mat_idx=0, bevel_cm=0.6)
        for sx in (-1, 1):
            add_box_ue(bm, (sx * flare_x, 0.0, tz), (6.2, flare_y * 2.0 + 2.0, 13.2), rot_pyr=(sx * 6.5, 0.0, 0.0), mat_idx=0, bevel_cm=0.6)
    # Top rolled steel rim collar around all 4 top edges (Z = 118 cm)
    for sy in (-1, 1):
        add_box_ue(bm, (0.0, sy * 58.0, 118.0), (186.0, 8.5, 6.0), mat_idx=1, bevel_cm=0.5)
    for sx in (-1, 1):
        add_box_ue(bm, (sx * 90.0, 0.0, 118.0), (8.5, 120.0, 6.0), mat_idx=1, bevel_cm=0.5)
    # 4 heavy vertical forged-iron side ribs + corner angle irons + protruding rivets!
    for rx in (-68.0, -24.0, 24.0, 68.0):
        for sy in (-1, 1):
            add_box_ue(bm, (rx, sy * 55.2, 81.0), (7.0, 4.5, 76.0), rot_pyr=(0.0, 0.0, -sy * 8.5), mat_idx=1, bevel_cm=0.3)
            for rz in (55.0, 82.0, 108.0):
                add_box_ue(bm, (rx, sy * (53.0 + (rz - 45.0) * 0.14 + 3.2), rz), (3.4, 2.5, 3.4), mat_idx=1, bevel_cm=0.2)
    # Corner iron angle straps + front dump-gate latch bar + rear miner push-handle bar!
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_box_ue(bm, (sx * 87.0, sy * 54.5, 81.0), (11.0, 11.0, 78.0), mat_idx=1, bevel_cm=0.5)
    # Rear push handlebar at X = -98, Z = 104 cm
    for py in (-36.0, 36.0):
        R8.add_cylinder_ue(bm, (-88.0, py, 102.0), (-102.0, py, 106.0), 2.4, 2.4, segs=8, mat_idx=1)
    R8.add_cylinder_ue(bm, (-102.0, -38.0, 106.0), (-102.0, 38.0, 106.0), 2.8, 2.8, segs=10, mat_idx=1)
    # Front hinged dump-gate latch lever at X = +93, Z = 68 cm
    add_box_ue(bm, (93.0, 0.0, 64.0), (5.0, 94.0, 6.0), mat_idx=1, bevel_cm=0.3)

    # 4) Rich Sculpted Angular Dark Quarry Ore Mound heaped inside cart (Z = 82..132 cm)
    rng = random.Random(10999)
    for _ in range(38):
        ox = rng.uniform(-74.0, 74.0)
        oy = rng.uniform(-44.0, 44.0)
        crown = 1.0 - 0.42 * (ox / 78.0) ** 2 - 0.42 * (oy / 48.0) ** 2
        oz = 96.0 + 26.0 * max(0.0, crown) + rng.uniform(-4.0, 5.0)
        r = rng.uniform(10.0, 18.5)
        add_prism_ue(bm, (ox, oy, oz - r * 0.55), (ox + rng.uniform(-5, 5), oy + rng.uniform(-5, 5), oz + r * 0.65),
                     r, r * 0.66, segs=7, mat_idx=2, tip_len_cm=r * 0.35)

    return export_timber_kit(bm, "SM_CAV_R10_MineOreCart", fbx_path, ["DarkWood", "ScaleIron", "HostRock"])


def sculpt_mine01_floor_duckboards(fbx_path: Path, terrain_bvh):
    """World-space terrain-conformed architectural floor dressings (NE Tool Nook duckboard staging deck,
    under-mezzanine work slats, ramp/step landing sill timbers & turntable quadrant stone curb aprons).
    Local origin = (0, 0, 0); every timber/curb buries cleanly into real terrain_bvh (0.0 cm floating!)."""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron, 2=HostRock

    def gz(wx, wy):
        h, _ = R8.bvh_ray_down(terrain_bvh, wx, wy, start_z=450.0)
        return h.z if h is not None else FLOOR_Z

    def add_duckboard_pad(x0, x1, y0, y1, plank_along_x=True, n_planks=12):
        # 3 grounded heavy cross-sleepers buried -11.8 cm into terrain + recessed dark-oak sub-deck liner
        # (preserves crisp 1.4 cm recessed plank-seam shadows while sealing plank joints cleanly!)
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        wx, wy = x1 - x0, y1 - y0
        z_ref = max(gz(x0 + 20, y0 + 20), gz(x1 - 20, y0 + 20), gz(x0 + 20, y1 - 20), gz(x1 - 20, y1 - 20), gz(cx, cy))
        # Continuous recessed sub-deck plank liner (top sits 1.2 cm below main plank top -> realistic shadow seams, 0 air holes!)
        add_box_ue(bm, (cx, cy, z_ref - 0.8), (wx - 2.0, wy - 2.0, 8.2), mat_idx=0, bevel_cm=0.5)
        if plank_along_x:
            for fx in (0.14, 0.50, 0.86):
                sx = lerp(x0, x1, fx)
                add_box_ue(bm, (sx, cy, z_ref - 5.2), (14.0, wy - 6.0, 14.0), mat_idx=0, bevel_cm=0.7)
            pw = wy / n_planks
            for i in range(n_planks):
                py = y0 + (i + 0.5) * pw
                dz = 0.20 * math.sin(i * 2.1)
                add_box_ue(bm, (cx, py, z_ref + 2.4 + dz), (wx, pw - 1.4, 4.2), mat_idx=0, bevel_cm=0.6)
        else:
            for fy in (0.14, 0.50, 0.86):
                sy = lerp(y0, y1, fy)
                add_box_ue(bm, (cx, sy, z_ref - 5.2), (wx - 6.0, 14.0, 14.0), mat_idx=0, bevel_cm=0.7)
            pw = wx / n_planks
            for i in range(n_planks):
                px = x0 + (i + 0.5) * pw
                dz = 0.20 * math.sin(i * 2.1)
                add_box_ue(bm, (px, cy, z_ref + 2.4 + dz), (pw - 1.4, wy, 4.2), mat_idx=0, bevel_cm=0.6)

    # 1) NE Miners' Tool & Anvil Nook heavy weathered oak duckboard staging platform
    add_duckboard_pad(6035.0, 6485.0, -5275.0, -4985.0, plank_along_x=True, n_planks=12)
    # 2) Under-Mezzanine timber storage staging deck (between West & Mid support post lines)
    add_duckboard_pad(4525.0, 4885.0, -6340.0, -5620.0, plank_along_x=False, n_planks=13)
    # 3) Central Turntable 4 diagonal stone-block service curb aprons (between the 4 rail spokes at R = 186..238 cm!)
    for q in range(4):
        base_ang = q * 0.5 * math.pi + 0.25 * math.pi
        for off_deg in (-16.0, 0.0, 16.0):
            a = base_ang + math.radians(off_deg)
            sx = TURNTABLE_XY[0] + 204.0 * math.cos(a)
            sy = TURNTABLE_XY[1] + 204.0 * math.sin(a)
            sz = gz(sx, sy)
            add_box_ue(bm, (sx, sy, sz - 5.2), (46.0, 34.0, 16.0), rot_pyr=(0.0, math.degrees(a) + 90.0, 0.0), mat_idx=2, bevel_cm=1.8)

    return export_timber_kit(bm, "SM_CAV_R10_FloorDuckboards", fbx_path, ["DarkWood", "ScaleIron", "HostRock"],
                             floor_z_fn=gz)


def sculpt_mine01_vault_shell(fbx_path: Path):
    """100% WATERTIGHT 40 cm-thick closed 2-manifold dark karst rock backing vault enveloping Mine Room 01!
    Inner surface faces strictly INWARD (into the cavern), outer surface faces outward, stitched solidly at North ring Y=-3620!
    Eliminates ALL wall/ceiling cracks, Entry Adit timber-slot voids, West Mezzanine gaps & South Exit open holes!"""
    bm = bmesh.new()
    # Continuous smooth-ring cave loft along Y from Y=-3620 (North Adit Entry) -> Y=-8400 (Sealed South End)!
    # Each ring defines (y_cm, half_w_left, half_w_right, ceil_z, floor_z, center_x)
    rings_spec = [
        (-3620.0,  248.0,  248.0,  450.0, -90.0, 5550.0),
        (-3960.0,  244.0,  244.0,  448.0, -90.0, 5550.0),
        (-4360.0,  244.0,  244.0,  450.0, -90.0, 5550.0),
        (-4720.0,  256.0,  256.0,  480.0, -90.0, 5550.0),
        (-4860.0, 1180.0, 1180.0,  840.0, -95.0, 5550.0),
        (-5080.0, 1560.0, 1520.0, 1020.0, -95.0, 5550.0),
        (-5600.0, 1660.0, 1600.0, 1080.0, -95.0, 5550.0),
        (-6100.0, 1660.0, 1900.0, 1100.0, -95.0, 5550.0),  # Wide East lobe envelopes Collapsed Drift alcove!
        (-6600.0, 1650.0, 1600.0, 1080.0, -95.0, 5550.0),
        (-7060.0, 1460.0, 1420.0,  980.0, -95.0, 5550.0),
        (-7280.0,  900.0,  900.0,  740.0, -90.0, 5550.0),
        (-7460.0,  365.0,  365.0,  540.0, -90.0, 5550.0),
        (-7900.0,  345.0,  345.0,  510.0, -90.0, 5550.0),
        (-8340.0,  285.0,  285.0,  450.0, -90.0, 5550.0),
    ]
    n_ang = 36
    WALL_THICK = 45.0  # 45 cm solid rock shell thickness -> true 2-manifold closed solid (Lumen SDF + inward normal guaranteed!)

    dense_specs = []
    for i in range(len(rings_spec) - 1):
        a, b = rings_spec[i], rings_spec[i + 1]
        sub = 3
        for k in range(sub):
            t = k / sub
            st = t * t * (3.0 - 2.0 * t)
            dense_specs.append(tuple(lerp(a[j], b[j], st) for j in range(6)))
    dense_specs.append(rings_spec[-1])

    in_rings, out_rings = [], []
    for ri, (yy, hwl, hwr, cz, fz, cx) in enumerate(dense_specs):
        rv_in, rv_out = [], []
        zc = 0.5 * (fz + cz)
        hz = 0.5 * (cz - fz)
        disp_scale = 0.0 if ri == 0 else (12.0 if yy > -4740.0 else 36.0)
        for ai in range(n_ang):
            ang = 2.0 * math.pi * ai / n_ang
            ca, sa = math.cos(ang), math.sin(ang)
            hw = hwr if ca >= 0.0 else hwl
            sx = math.copysign(abs(ca) ** 0.82, ca) * hw
            sz = (math.copysign(abs(sa) ** 0.86, sa) if sa >= 0.0 else sa) * hz
            wx = cx + sx
            wz = zc + sz
            if disp_scale > 0.0:
                n1 = R8.fbm2(wx * 0.0022 + wz * 0.0018, yy * 0.0022 - 1.7)
                n2 = R8.fbm2(wx * 0.0065 - 3.1, yy * 0.0065 + wz * 0.0055)
                rad_off = disp_scale * (0.70 * n1 + 0.30 * n2)
                wx += ca * rad_off
                wz += sa * rad_off * 0.75
            rv_in.append(bm.verts.new(R8.ue_to_bl((wx, yy, wz))))
            rv_out.append(bm.verts.new(R8.ue_to_bl((wx + ca * WALL_THICK, yy, wz + sa * WALL_THICK))))
        in_rings.append(rv_in)
        out_rings.append(rv_out)

    # Inner shell (inward-facing into cavern) + Outer shell (outward-facing)
    for ri in range(len(in_rings) - 1):
        i0, i1 = in_rings[ri], in_rings[ri + 1]
        o0, o1 = out_rings[ri], out_rings[ri + 1]
        for ai in range(n_ang):
            an = (ai + 1) % n_ang
            fi = bm.faces.new((i0[ai], i1[ai], i1[an], i0[an]))
            fi.material_index = 0
            fi.smooth = True
            fo = bm.faces.new((o0[ai], o0[an], o1[an], o1[ai]))
            fo.material_index = 0
            fo.smooth = True

    # Stitch North entry mouth collar (ri == 0) between inner and outer shells -> closed 2-manifold solid!
    i0, o0 = in_rings[0], out_rings[0]
    for ai in range(n_ang):
        an = (ai + 1) % n_ang
        fc = bm.faces.new((i0[ai], i0[an], o0[an], o0[ai]))
        fc.material_index = 0
        fc.smooth = False

    # Seal South Deep Exit dead-end back caps (inner + outer) completely watertight!
    last_i, last_o = in_rings[-1], out_rings[-1]
    cap_in  = bm.verts.new(R8.ue_to_bl((5550.0, -8390.0, 180.0)))
    cap_out = bm.verts.new(R8.ue_to_bl((5550.0, -8390.0 - WALL_THICK, 180.0)))
    for ai in range(n_ang):
        an = (ai + 1) % n_ang
        fi = bm.faces.new((last_i[ai], cap_in, last_i[an]))
        fi.material_index = 0
        fi.smooth = True
        fo = bm.faces.new((last_o[ai], last_o[an], cap_out))
        fo.material_index = 0
        fo.smooth = True

    return export_kit(bm, "SM_CAV_R10_Mine01VaultShell", fbx_path, ["HostRock"])


def add_cleaved_rock_ue(bm, center_ue, radii_ue, rot_pyr=(0.0, 0.0, 0.0), mat_idx=1, subdiv=2, seed=1):
    """Creates an organic, fractured angular limestone/slate boulder or flat cleavage slab in UE cm coordinates
    via subdivided icosphere + multi-plane geological fracture flattening & 3D noise (ZERO 6-sided vertical prisms!)."""
    rng = random.Random(seed)
    res = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    verts = res["verts"]

    # 4..6 random geological cleavage planes flatten faces into realistic quarried slate/karst facets
    planes = []
    for _ in range(rng.randint(4, 6)):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        el = rng.uniform(-0.85, 0.85)
        n = Vector((math.cos(ang) * math.cos(el), math.sin(ang) * math.cos(el), math.sin(el))).normalized()
        cut = rng.uniform(0.62, 0.88)
        planes.append((n, cut))

    rx, ry, rz = radii_ue
    rot_m = Euler((math.radians(rot_pyr[0]), math.radians(rot_pyr[2]), math.radians(rot_pyr[1])), "XYZ").to_matrix()
    p0_u = Vector(center_ue)
    ph1, ph2, ph3 = rng.uniform(0.0, 9.0), rng.uniform(0.0, 9.0), rng.uniform(0.0, 9.0)

    vset = set(verts)
    for v in verts:
        p = v.co.copy()
        # Planar cleavage compression -> crisp fractured flat rock faces without sharp paper-thin spikes
        for pn, pcut in planes:
            d = p.dot(pn)
            if d > pcut:
                p -= pn * ((d - pcut) * 0.78)
        # Organic geological surface relief
        n_disp = (
            0.13 * math.sin(p.x * 3.1 + ph1) * math.cos(p.y * 2.7 + ph2)
            + 0.09 * math.sin(p.z * 4.3 + ph3 + p.x * 2.1)
            + 0.05 * math.cos(p.y * 5.8 - p.z * 4.7 + ph1)
        )
        p *= (1.0 + n_disp)
        q_ue = Vector((p.x * rx, p.y * ry, p.z * rz))
        q_ue = rot_m @ q_ue + p0_u
        v.co = R8.ue_to_bl(q_ue)

    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
            f.smooth = True


def sculpt_collapsed_drift_barricade(fbx_path: Path):
    """AAA Full-Height Collapsed East Side-Drift Hero Setpiece (placed at (6760, -6100, ed_z), facing West -X!):
      - Buckled, fractured heavy oak timber portal frame (left post bruised & canted, right post buckled & snapped
        mid-column, main cap-beam broken into a dramatic 12-deg sagging V-kink under a massive ceiling keystone slab!)
      - Irregular splintered crown lagging poles & broken hanging timbers (replaces uniform 8-cylinder picket fence!)
      - Asymmetric bolted X-braced hazard warning cross-planks condemning the collapsed tunnel
      - Full ceiling-to-floor multi-scale fractured slate/limestone landslide (subdiv 2-3 cleaved boulders & flat slabs,
        ZERO hollow black gap above, ZERO low-poly vertical purple prisms!)
      - Trapped collapse storytelling debris: 2 snapped shoring beams, bent torn mine rail stub + splintered ties,
        and half-buried crushed ore-cart wheel & sideboard!"""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=HostRock, 2=ScaleIron
    rng = random.Random(10888)

    # -------------------------------------------------------------------------
    # 1) BUCKLED & FRACTURED COLLAPSING TIMBER SUPPORT BENT (Local X ~ 0, Y = ±172, Z = -28..355)
    # -------------------------------------------------------------------------
    # A. Left (South, Y=-170) main upright heavy oak post: bruised, slightly canted inward (+4 deg)
    R8.add_cylinder_ue(bm, (-4.0, -172.0, -28.0), (4.0, -158.0, 324.0), 15.8, 15.0, segs=8, mat_idx=0)
    add_box_ue(bm, (-4.0, -172.0, 10.0), (36.0, 36.0, 24.0), mat_idx=2, bevel_cm=0.6)  # Iron base shoe
    # Irregular rough-split side lagging planks wedged behind left post into VDB rock jamb (varied lengths & tilts!)
    for li, (lz, l_len, l_yaw, l_roll) in enumerate([
        ( 48.0, 138.0,  6.0,  2.5),
        (112.0, 175.0, -4.0, -3.0),
        (178.0, 156.0,  8.0,  4.0),
        (246.0, 188.0, -3.0, -2.0),
    ]):
        add_box_ue(bm, (22.0 + li * 4.0, -178.0 - l_len * 0.36, lz), (10.0, l_len, 22.0),
                   rot_pyr=(0.0, l_yaw, l_roll), mat_idx=0, bevel_cm=1.0)

    # B. Right (North, Y=+170) main upright post: BUCKLED INWARD & SNAPPED at Z=178 cm under landslide pressure!
    R8.add_cylinder_ue(bm, (0.0, 174.0, -28.0), (10.0, 150.0, 186.0), 15.6, 15.0, segs=8, mat_idx=0)
    add_box_ue(bm, (0.0, 174.0, 10.0), (36.0, 36.0, 24.0), mat_idx=2, bevel_cm=0.6)
    # Upper fractured shaft pushed inward from (10, 150, 176) -> (20, 122, 294)
    R8.add_cylinder_ue(bm, (10.0, 150.0, 174.0), (20.0, 122.0, 296.0), 14.8, 14.2, segs=8, mat_idx=0)
    # Twisted forged-iron splice plate & jagged splinter shards bursting at the fracture knee (Z=180)!
    add_box_ue(bm, (2.0, 149.0, 180.0), (34.0, 34.0, 18.0), rot_pyr=(6.0, 8.0, -11.0), mat_idx=2, bevel_cm=0.5)
    for sp_off in ((-10.0, 158.0, 196.0, -28.0), (14.0, 142.0, 168.0, 22.0)):
        add_box_ue(bm, (sp_off[0], sp_off[1], sp_off[2]), (7.0, 10.0, 44.0), rot_pyr=(sp_off[3], 12.0, -14.0), mat_idx=0, bevel_cm=0.5)
    # Crushed irregular right-side lagging planks jammed behind buckled right post
    for li, (lz, l_len, l_roll) in enumerate([
        ( 52.0, 154.0, -5.0),
        (124.0, 176.0,  6.5),
        (206.0, 148.0, -8.0),
    ]):
        add_box_ue(bm, (26.0, 168.0 + l_len * 0.34, lz), (10.0, l_len, 22.0),
                   rot_pyr=(0.0, -5.0, l_roll), mat_idx=0, bevel_cm=1.0)

    # C. FRACTURED SAGGING HEADER CAP-BEAM (broken into two massive oak halves forming a crushed V-kink at Y=+18, Z=262!)
    # Left half: (-6, -206, 326) -> (14, +24, 266)
    R8.add_cylinder_ue(bm, (-6.0, -206.0, 326.0), (14.0, 24.0, 266.0), 16.5, 15.8, segs=8, mat_idx=0)
    # Right half: (14, +14, 264) -> (26, +168, 294)
    R8.add_cylinder_ue(bm, (14.0, 14.0, 264.0), (26.0, 168.0, 294.0), 15.8, 15.2, segs=8, mat_idx=0)
    # Jagged wooden splinters & bent iron strap collar torn open at the central header fracture (Y=+18, Z=262)!
    for sy, sz, spitch in ((10.0, 252.0, -22.0), (24.0, 250.0, 19.0), (18.0, 278.0, -12.0)):
        add_box_ue(bm, (12.0, sy, sz), (9.0, 48.0, 8.0), rot_pyr=(spitch, 8.0, 14.0), mat_idx=0, bevel_cm=0.5)
    add_box_ue(bm, (12.0, 18.0, 264.0), (36.0, 26.0, 34.0), rot_pyr=(8.0, 0.0, -14.0), mat_idx=2, bevel_cm=0.5)
    # Bolted iron T-bracket straps at left & right post-to-header joints
    add_box_ue(bm, (2.0, -158.0, 314.0), (34.0, 34.0, 32.0), rot_pyr=(0.0, 0.0, 12.0), mat_idx=2, bevel_cm=0.5)
    add_box_ue(bm, (20.0, 124.0, 286.0), (34.0, 34.0, 30.0), rot_pyr=(0.0, 0.0, -14.0), mat_idx=2, bevel_cm=0.5)
    # Left diagonal knee brace (intact under strain) + Right knee brace (snapped & hanging loose!)
    R8.add_cylinder_ue(bm, (-2.0, -162.0, 224.0), (4.0, -86.0, 302.0), 10.5, 10.0, segs=8, mat_idx=0)
    R8.add_cylinder_ue(bm, (14.0, 138.0, 212.0), (28.0, 74.0, 254.0), 10.2, 9.2, segs=8, mat_idx=0)

    # D. IRREGULAR CRUSHED CROWN LAGGING POLES & BROKEN ROOF PLANKS (10 varied timbers — ZERO picket-fence clones!)
    crown_poles = [
        # (p0_front_west, p1_back_east, r0, r1)
        ((-52.0, -172.0, 354.0), (145.0, -166.0, 366.0), 10.5, 9.5),
        ((-78.0, -134.0, 346.0), (158.0, -124.0, 358.0), 11.2, 10.0),
        ((-40.0,  -94.0, 336.0), (165.0,  -88.0, 342.0), 10.0, 9.2),
        ((-92.0,  -52.0, 328.0), (112.0,  -42.0, 294.0), 11.5, 10.2),  # Pushing down toward collapse!
        ((-32.0,  -12.0, 304.0), ( 48.0,   -4.0, 226.0), 10.8,  9.0),  # SNAPPED sagging pole plunging into rubble!
        ((-84.0,   24.0, 296.0), ( 56.0,   36.0, 214.0), 11.0,  9.2),  # SNAPPED sagging pole plunging into rubble!
        ((-46.0,   68.0, 306.0), (154.0,   76.0, 312.0), 10.4,  9.5),
        ((-72.0,  110.0, 316.0), (148.0,  118.0, 326.0), 11.0, 10.0),
        ((-34.0,  148.0, 324.0), (140.0,  156.0, 338.0),  9.8,  9.0),
    ]
    for p0, p1, r0, r1 in crown_poles:
        R8.add_cylinder_ue(bm, p0, p1, r0, r1, segs=8, mat_idx=0, bend_cm=2.2)

    # E. SPIKED HAZARD WARNING BARRICADE CROSS-PLANKS (condemned-drift storytelling!)
    add_box_ue(bm, (-24.0, -8.0, 152.0), (10.0, 346.0, 24.0), rot_pyr=(0.0, 3.5, 11.0), mat_idx=0, bevel_cm=1.0)
    add_box_ue(bm, (-36.0, -14.0, 118.0), (10.0, 328.0, 22.0), rot_pyr=(0.0, -4.5, -13.5), mat_idx=0, bevel_cm=1.0)
    # Forged-iron spike plates pinning the hazard cross-planks onto the uprights
    for sy, sz in ((-164.0, 116.0), (-164.0, 154.0), (156.0, 184.0), (156.0, 82.0)):
        add_box_ue(bm, (-28.0, sy, sz), (16.0, 14.0, 14.0), mat_idx=2, bevel_cm=0.4)

    # -------------------------------------------------------------------------
    # 2) FULL-HEIGHT CEILING-TO-FLOOR FRACTURED SLATE/LIMESTONE LANDSLIDE!
    #    Completely chokes the East Drift mouth (Z = -20..440 cm) — ZERO hollow black gap above!
    # -------------------------------------------------------------------------
    # A. Hero Keystone Ceiling Boulder crushing the V-kink of the header beam!
    add_cleaved_rock_ue(bm, (62.0, 16.0, 328.0), (92.0, 98.0, 74.0), rot_pyr=(14.0, -22.0, 18.0), mat_idx=1, subdiv=3, seed=8101)
    # B. Massive Upper Ceiling-Collapse Wedge Choking Z = 210..445 cm across full Y = -245..+245 cm
    upper_boulders = [
        ((148.0, -145.0, 342.0), (108.0,  96.0, 88.0), ( 12.0,  28.0, -16.0)),
        ((156.0,  138.0, 336.0), (112.0,  94.0, 86.0), (-14.0, -34.0,  22.0)),
        ((195.0,  -20.0, 376.0), (130.0, 132.0, 82.0), (  8.0,  46.0,  10.0)),
        ((120.0,  -95.0, 246.0), ( 88.0,  86.0, 68.0), ( 22.0, -18.0, -12.0)),
        ((118.0,   92.0, 238.0), ( 92.0,  84.0, 66.0), (-18.0,  42.0,  16.0)),
        ((245.0, -155.0, 265.0), (118.0, 108.0, 96.0), ( 10.0, -52.0, -20.0)),
        ((245.0,  155.0, 260.0), (118.0, 108.0, 94.0), (-12.0,  64.0,  14.0)),
        ((260.0,    0.0, 240.0), (138.0, 148.0, 118.0), ( 6.0,  18.0, -10.0)),
        (( 82.0, -185.0, 205.0), ( 74.0,  76.0, 64.0), ( 18.0,  36.0,  24.0)),
        (( 88.0,  182.0, 192.0), ( 78.0,  74.0, 62.0), (-20.0, -28.0, -18.0)),
    ]
    for idx, (ctr, rads, rot) in enumerate(upper_boulders):
        add_cleaved_rock_ue(bm, ctr, rads, rot_pyr=rot, mat_idx=1, subdiv=3 if idx < 5 else 2, seed=8200 + idx)

    # C. Mid-Slope Cascading Fractured Limestone Slabs & Heavy Talus Boulders (34-deg natural angle of repose!)
    for idx in range(28):
        by = rng.uniform(-225.0, 225.0)
        y_edge = abs(by) / 230.0
        t_slope = rng.uniform(0.0, 1.0)
        bx = lerp(-75.0, 165.0, t_slope) + rng.uniform(-22.0, 22.0)
        bz = lerp(18.0, 198.0, t_slope) * (1.0 - 0.24 * y_edge) + rng.uniform(-14.0, 18.0)
        is_slab = (idx % 3 == 0)
        if is_slab:
            # Tilted fractured flat slate cleavage slab resting along landslide slope!
            rads = (rng.uniform(44.0, 74.0), rng.uniform(36.0, 64.0), rng.uniform(16.0, 28.0))
            rot = (rng.uniform(-38.0, -16.0), rng.uniform(-55.0, 55.0), rng.uniform(-22.0, 22.0))
        else:
            r0 = rng.uniform(32.0, 58.0)
            rads = (r0 * rng.uniform(0.85, 1.25), r0 * rng.uniform(0.85, 1.22), r0 * rng.uniform(0.68, 0.96))
            rot = (rng.uniform(-30.0, 30.0), rng.uniform(-180.0, 180.0), rng.uniform(-30.0, 30.0))
        add_cleaved_rock_ue(bm, (bx, by, bz), rads, rot_pyr=rot, mat_idx=1, subdiv=2, seed=8300 + idx)

    # D. Lower Spilled Debris Apron Toe Fanning Naturally Into Hall Floor (X = -215..-55, Z = -14..52 cm)
    for idx in range(30):
        by = rng.uniform(-240.0, 240.0)
        t_toe = rng.uniform(0.0, 1.0)
        bx = lerp(-210.0, -58.0, t_toe) + rng.uniform(-16.0, 16.0)
        bz = lerp(0.0, 34.0, t_toe) * (1.0 - 0.30 * abs(by) / 240.0) + rng.uniform(-6.0, 10.0)
        r0 = rng.uniform(14.0, 34.0) * lerp(0.65, 1.15, t_toe)
        rads = (r0 * rng.uniform(0.9, 1.35), r0 * rng.uniform(0.8, 1.25), r0 * rng.uniform(0.45, 0.78))
        rot = (rng.uniform(-18.0, 18.0), rng.uniform(-180.0, 180.0), rng.uniform(-18.0, 18.0))
        add_cleaved_rock_ue(bm, (bx, by, bz), rads, rot_pyr=rot, mat_idx=1, subdiv=2, seed=8400 + idx)

    # -------------------------------------------------------------------------
    # 3) TRAPPED COLLAPSE STORYTELLING DEBRIS (Snapped Beams, Torn Mine Rail, Broken Cart Fragment!)
    # -------------------------------------------------------------------------
    # Two snapped rough-hewn oak shoring beams pinned diagonally inside the landslide
    R8.add_cylinder_ue(bm, (-105.0, -118.0, 6.0), (54.0, -72.0, 178.0), 12.2, 10.5, segs=8, mat_idx=0, bend_cm=2.4)
    R8.add_cylinder_ue(bm, (-82.0,   102.0, 18.0), (76.0,  64.0, 192.0), 11.8, 10.0, segs=8, mat_idx=0, bend_cm=2.0)
    # Torn, bent narrow-gauge forged-iron mine rail stub + 2 splintered ties poking out from under lower-left rockslide!
    add_box_ue(bm, (-118.0, -56.0, 2.0), (14.0, 118.0, 11.0), rot_pyr=(4.0, 18.0, -6.0), mat_idx=0, bevel_cm=0.8)
    add_box_ue(bm, (-72.0,  -42.0, 8.0), (14.0, 110.0, 11.0), rot_pyr=(8.0, 26.0,  9.0), mat_idx=0, bevel_cm=0.8)
    # Bent iron rail stub (kinked upward at the outer broken tip!)
    add_box_ue(bm, (-106.0, -82.0, 12.0), (112.0, 7.0, 9.0), rot_pyr=(-9.0, 16.0, 6.0), mat_idx=2, bevel_cm=0.4)
    add_box_ue(bm, (-172.0, -98.0, 28.0), ( 56.0, 7.0, 9.0), rot_pyr=(-24.0, 28.0, 14.0), mat_idx=2, bevel_cm=0.4)
    add_box_ue(bm, (-92.0,   -8.0,  9.0), ( 92.0, 7.0, 9.0), rot_pyr=( -4.0, 12.0, -5.0), mat_idx=2, bevel_cm=0.4)
    # Half-buried crushed mine-cart wheel & oak sideboard sticking out on lower-right toe!
    R8.add_cylinder_ue(bm, (-116.0, 86.0, 18.0), (-110.0, 94.0, 22.0), 21.0, 21.0, segs=16, mat_idx=2)
    add_box_ue(bm, (-132.0, 104.0, 14.0), (88.0, 8.0, 24.0), rot_pyr=(14.0, -34.0, 22.0), mat_idx=0, bevel_cm=0.8)

    return export_timber_kit(bm, "SM_CAV_R10_CollapsedDriftBarricade", fbx_path, ["DarkWood", "HostRock", "ScaleIron"])


def sculpt_shoring_log_pile(fbx_path: Path):
    """Weathered dark-oak spare mine shoring log stockpile seated solidly on a continuous timber crib bed (0 air gaps, 0 white log ends!)."""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron
    # Continuous grounded timber crib bed (Z = -6..+10 cm, full footprint -> 0.0 cm underside gap!)
    add_box_ue(bm, (0.0, 0.0, 2.0), (208.0, 114.0, 16.0), mat_idx=0, bevel_cm=1.0)
    # 3 stacked rows of weathered dark-oak shoring logs (4 + 3 + 2 = 9 logs, ~215 cm long)
    rows = [
        (18.0, [-40.0, -13.5, 13.5, 40.0]),
        (40.0, [-27.0,   0.0, 27.0]),
        (61.0, [-13.5,  13.5]),
    ]
    rng = random.Random(10555)
    for rz, ys in rows:
        for ly in ys:
            dl = rng.uniform(-10.0, 10.0)
            rad = rng.uniform(12.2, 13.6)
            R8.add_cylinder_ue(bm, (-104.0 + dl, ly, rz), (104.0 + dl * 0.6, ly, rz), rad, rad * 0.94, segs=10, mat_idx=0, bend_cm=1.0)
    # 4 vertical side restraint stakes + forged iron binding hoops
    for sx in (-68.0, 68.0):
        for sy in (-56.0, 56.0):
            add_box_ue(bm, (sx, sy, 32.0), (10.0, 10.0, 78.0), mat_idx=0, bevel_cm=0.5)
        add_box_ue(bm, (sx, 0.0, 34.0), (6.0, 122.0, 4.0), mat_idx=1, bevel_cm=0.3)
    return export_timber_kit(bm, "SM_CAV_R10_ShoringLogPile", fbx_path, ["DarkWood", "ScaleIron"])


# -----------------------------------------------------------------------------
# 2) Natural, Functionally-Zoned Mine Room 01 Terrain (Non-Nanite M_CAV_R10_MineFloor!)
#    4-Channel Vertex Colors:
#      R = Compacted Dark Shale & Haulage Dirt (central court, walkways, adit)
#      G = Crushed Limestone Rail Ballast & Fine Grit (rail beds, chute apron, turntable collar)
#      B = Damp Wheel Ruts & Shallow Seepage Basins (subtle wet sheen, zero neon/glossy pits)
#      A = Hewn Karst Bedrock Outcrops & Wall-Foot Spoil (outer fringes & East excavation bank)
# -----------------------------------------------------------------------------
def evaluate_mine01_terrain(x: float, y: float):
    w_macro = R8.fbm2(x * 0.0012 - 4.2, y * 0.0012 + 1.8)
    w_med   = R8.fbm2(x * 0.0042 + 2.5, y * 0.0042 - 3.6)
    w_fine  = R8.fbm2(x * 0.014  - 1.1, y * 0.014  + 4.7)

    z = -120.0 + 14.0 * w_macro + 4.0 * w_med
    m_shale, m_ballast, m_wet, m_rock = 0.0, 0.0, 0.0, 0.0

    # A) Seamless Entry Haulage Adit starting right under Split Room Left Mine Portal (Y=-3560, Z=42 -> Y=-5020, Z=18, -2.0 deg!)
    d_ad, lat_ad, _, _, _, _ = R8.query_polyline_signed(x, y, [(5550.0, -3560.0), (5550.0, -5040.0)])
    # Narrow the north tail smoothly inside Split Room rock jambs so it never spills into Split Room hub!
    ad_w_in = lerp(195.0, 210.0, 1.0 - smoothstep(-4450.0, -4050.0, y))
    ad_w_out = lerp(315.0, 390.0, 1.0 - smoothstep(-4450.0, -4050.0, y))
    m_ad = 1.0 - smoothstep(ad_w_in, ad_w_out + 16.0 * w_med, d_ad)
    if m_ad > 0.001:
        rut = math.exp(-((abs(lat_ad) - 48.0) / 28.0) ** 2) * 0.55
        t_slope = 1.0 - smoothstep(-5020.0, -4340.0, y)
        z_ad = lerp(ENTRY_Z, FLOOR_Z, t_slope) - 1.8 * rut + 1.4 * w_med + 0.45 * w_fine
        z = max(z, lerp(-120.0, z_ad, m_ad))
        core_ad = 1.0 - smoothstep(135.0, 235.0, d_ad)
        ballast_ad = 1.0 - smoothstep(68.0, 132.0, abs(lat_ad))
        m_shale = max(m_shale, core_ad * 0.85)
        m_ballast = max(m_ballast, ballast_ad * 0.86)
        m_wet = max(m_wet, core_ad * (0.22 + 0.36 * rut))
        m_rock = max(m_rock, m_ad * (1.0 - core_ad) * 0.65)

    # B) Main 28m x 23m Excavation Hall Floor centered at MINE_CTR = (5550, -6100)
    dx = (x - MINE_CTR[0]) / 1420.0
    dy = (y - MINE_CTR[1]) / 1220.0
    ang = math.atan2(dy, dx)
    lobe = 1.0 + 0.06 * math.cos(ang * 4.0) + 0.04 * math.sin(ang * 3.0 + 0.6) + 0.03 * w_macro
    r_hall = math.hypot(dx, dy) / lobe
    m_hall = 1.0 - smoothstep(0.88, 1.18, r_hall)
    if m_hall > 0.001:
        # Calm, broad tamped mine floor undulation (±2.4 cm central -> ±5.5 cm outer quarry skirt!)
        skirt = smoothstep(0.55, 0.96, r_hall)
        z_h = FLOOR_Z + (2.0 + 3.2 * skirt) * w_macro + (1.4 + 1.6 * skirt) * w_med + 0.45 * w_fine
        # Level pad around Central Rail Turntable (R = 235 cm -> flush turntable collar & stone curb aprons!)
        d_tt = math.hypot(x - TURNTABLE_XY[0], y - TURNTABLE_XY[1])
        m_tt = 1.0 - smoothstep(185.0, 295.0, d_tt)
        z_h = lerp(z_h, FLOOR_Z, m_tt)
        # Level work apron under Loaded Ore Cart A & Chute drop zone
        d_ca = math.hypot(x - 5185.0, y + 6100.0)
        z_h = lerp(z_h, FLOOR_Z, 1.0 - smoothstep(105.0, 195.0, d_ca))
        # Subtle compacted cart/boot wheel track along East haulage lane
        d_rut_e = abs(x - 5960.0)
        m_rute = (1.0 - smoothstep(45.0, 155.0, d_rut_e)) * (1.0 - smoothstep(480.0, 820.0, abs(y + 5800.0)))
        if m_rute > 0.001:
            rut_w = math.exp(-((abs(x - 5960.0) - 52.0) / 28.0) ** 2)
            z_h -= 2.2 * rut_w * m_rute
            m_wet = max(m_wet, 0.56 * m_rute)

        z = max(z, lerp(-120.0, z_h, m_hall))
        in_h = 1.0 - smoothstep(0.78, 1.06, r_hall)
        # Functional zoning: tamped shale in central court, crushed limestone ballast along rails & chute, bedrock along walls!
        ns_b = 1.0 - smoothstep(66.0, 132.0, abs(x - 5550.0))
        we_b = (1.0 - smoothstep(66.0, 132.0, abs(y + 6100.0))) * smoothstep(4960.0, 5060.0, x) * (1.0 - smoothstep(6280.0, 6440.0, x))
        chute_b = 1.0 - smoothstep(140.0, 260.0, math.hypot(x - 5185.0, y + 6100.0))
        m_shale = max(m_shale, in_h * (0.68 + 0.18 * max(0.0, w_med) - 0.30 * skirt))
        m_ballast = max(m_ballast, in_h * max(ns_b * 0.85, we_b * 0.85, m_tt * 0.72, chute_b * 0.78))
        m_wet = max(m_wet, in_h * clamp(0.28 - 0.18 * w_med, 0.08, 0.48))
        m_rock = max(m_rock, in_h * (0.20 + 0.75 * smoothstep(0.56, 0.94, r_hall)))

    # B2) Guaranteed solid flat cavern floor shelves under West Mezzanine AND NE Miners' Tool Nook!
    d_wm, _, _, _, _, _ = R8.query_polyline_signed(x, y, [(4740.0, -4820.0), (4740.0, -7140.0)])
    m_wm = 1.0 - smoothstep(320.0, 480.0, d_wm)
    if m_wm > 0.001:
        z_wm = FLOOR_Z + 1.5 * w_med + 0.45 * w_fine
        z = max(z, lerp(-120.0, z_wm, m_wm))
        m_shale = max(m_shale, m_wm * 0.76)
        m_rock = max(m_rock, m_wm * 0.35)

    d_nk, _, _, _, _, _ = R8.query_polyline_signed(x, y, [(6020.0, -5140.0), (6540.0, -5160.0)])
    m_nk = 1.0 - smoothstep(230.0, 380.0, d_nk)
    if m_nk > 0.001:
        z_nk = FLOOR_Z + 1.2 * w_med + 0.40 * w_fine
        z = max(z, lerp(-120.0, z_nk, m_nk))
        m_shale = max(m_shale, m_nk * 0.78)
        m_rock = max(m_rock, m_nk * 0.30)

    # C) Deep South Exit Mine Corridor (5550, -6950 -> 5550, -7920, flat Z = 18 cm)
    d_ex, lat_ex, _, _, _, _ = R8.query_polyline_signed(x, y, [(5550.0, -6950.0), (5550.0, -7920.0)])
    m_ex = 1.0 - smoothstep(190.0, 340.0, d_ex)
    if m_ex > 0.001:
        rut_x = math.exp(-((abs(lat_ex) - 48.0) / 28.0) ** 2) * 0.55
        z_ex = FLOOR_Z - 1.6 * rut_x + 1.3 * w_med + 0.40 * w_fine
        z = max(z, lerp(-120.0, z_ex, m_ex))
        core_ex = 1.0 - smoothstep(140.0, 235.0, d_ex)
        m_shale = max(m_shale, core_ex * 0.84)
        m_ballast = max(m_ballast, (1.0 - smoothstep(68.0, 128.0, abs(lat_ex))) * 0.82)
        m_wet = max(m_wet, core_ex * (0.20 + 0.32 * rut_x))

    # D) East Collapsed Side-Drift Alcove Floor (6600..7150, Y=-6100)
    d_ed, _, _, _, _, _ = R8.query_polyline_signed(x, y, [(6600.0, -6100.0), (7150.0, -6100.0)])
    m_ed = 1.0 - smoothstep(160.0, 290.0, d_ed)
    if m_ed > 0.001:
        z_ed = FLOOR_Z + 2.4 * w_med + 0.8 * w_fine
        z = max(z, lerp(-120.0, z_ed, m_ed))
        m_rock = max(m_rock, m_ed * 0.88)

    # E) Calm, Shallow Subterranean Damp Seepage Patches (subtle wet slate film — zero deep craters!)
    for px0, py0, rx, ry, pang, depth in MINE_PUDDLES:
        cs, sn = math.cos(pang), math.sin(pang)
        ux = ((x - px0) * cs + (y - py0) * sn) / (rx * 1.15)
        uy = (-(x - px0) * sn + (y - py0) * cs) / (ry * 1.15)
        r2 = ux * ux + uy * uy + 0.42 * w_med + 0.18 * w_fine
        if r2 < 1.0 and z > 0.0:
            basin = (1.0 - max(0.0, r2)) ** 2
            z -= (depth * 0.46) * basin
            m_wet = max(m_wet, 0.54 * smoothstep(0.08, 0.72, 1.0 - math.sqrt(max(0.0, r2))))

    r_col = clamp(m_shale, 0.0, 1.0)
    g_col = clamp(m_ballast, 0.0, 1.0)
    b_col = clamp(m_wet, 0.0, 1.0)
    a_col = clamp(max(m_rock * 0.85, (1.0 - max(r_col, g_col)) * 0.35), 0.0, 1.0)
    return z, (r_col, g_col, b_col, a_col)


def build_mine01_terrain_mesh(fbx_path: Path, split_terr_bvh=None):
    x0, x1 = 3750.0, 7350.0
    y0, y1 = -7950.0, -3560.0
    nx, ny = 328, 398  # ~11.0 cm vertex spacing extending cleanly up to Split Room Left Mine Portal!

    xs = np.linspace(x0, x1, nx + 1, dtype=np.float32)
    ys = np.linspace(y0, y1, ny + 1, dtype=np.float32)
    xx, yy = np.meshgrid(xs, ys)

    z_base = np.empty((ny + 1, nx + 1), dtype=np.float32)
    vc_arr = np.empty((ny + 1, nx + 1, 4), dtype=np.float32)
    for iy in range(ny + 1):
        y = float(ys[iy])
        for ix in range(nx + 1):
            x = float(xs[ix])
            z0, col = evaluate_mine01_terrain(x, y)
            z_base[iy, ix] = z0
            vc_arr[iy, ix, 0] = col[0]
            vc_arr[iy, ix, 1] = col[1]
            vc_arr[iy, ix, 2] = col[2]
            vc_arr[iy, ix, 3] = col[3]

    def _np_smoothstep(e0, e1, v):
        t = np.clip((v - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    # Natural, restrained subterranean mine relief:
    #   - Tamped central working court & haulage lanes: calm amp = 0.42..0.52 (NO fake crinkly spikes!)
    #   - Outer perimeter wall-foot & East excavation bank: organic stepped rock relief amp = 0.92..1.18!
    r_hall = np.hypot((xx - MINE_CTR[0]) / 1420.0, (yy - MINE_CTR[1]) / 1220.0)
    east_spoil = _np_smoothstep(6000.0, 6680.0, xx)
    amp = 0.44 + 0.50 * _np_smoothstep(0.54, 0.96, r_hall) + 0.22 * east_spoil

    # Seam with Split Room Left Mine Corridor (Y > -4550): smooth tamped rock handoff!
    seam_r9 = _np_smoothstep(-4750.0, -4320.0, yy)
    adit_rail_band = 1.0 - _np_smoothstep(80.0, 155.0, np.abs(xx - 5550.0))
    amp_r9 = 0.46 * (1.0 - 0.36 * adit_rail_band)

    # Narrow-gauge rail beds (N-S main line + W-E cross spurs): tamped crushed ballast supporting sleepers cleanly
    ns_rail = (1.0 - _np_smoothstep(78.0, 155.0, np.abs(xx - 5550.0))) * (1.0 - seam_r9)
    we_rail = (
        (1.0 - _np_smoothstep(78.0, 155.0, np.abs(yy + 6100.0)))
        * _np_smoothstep(4980.0, 5080.0, xx)
        * (1.0 - _np_smoothstep(6260.0, 6420.0, xx))
    )
    hall_rail = np.maximum(ns_rail, we_rail)
    amp = amp * (1.0 - 0.48 * hall_rail)
    amp = amp * (1.0 - seam_r9) + amp_r9 * seam_r9

    # Calm contact pads under turntable, duckboards, ramp/stair landings & Cart A
    pad_tt = 1.0 - _np_smoothstep(185.0, 285.0, np.hypot(xx - TURNTABLE_XY[0], yy - TURNTABLE_XY[1]))
    pad_ca = 1.0 - _np_smoothstep(95.0, 175.0, np.hypot(xx - 5185.0, yy + 6100.0))
    pad_rtoe = 1.0 - _np_smoothstep(90.0, 175.0, np.hypot(xx - 4740.0, yy + 5040.0))
    pad_stoe = 1.0 - _np_smoothstep(90.0, 175.0, np.hypot(xx - 4740.0, yy + 6940.0))
    pad_nook = 1.0 - _np_smoothstep(210.0, 310.0, np.hypot(xx - 6260.0, yy + 5130.0))
    pad_under = (
        (1.0 - _np_smoothstep(180.0, 260.0, np.abs(xx - 4705.0)))
        * (1.0 - _np_smoothstep(340.0, 440.0, np.abs(yy + 5980.0)))
    )
    pad_any = np.maximum.reduce([pad_tt * 0.90, pad_ca * 0.80, pad_rtoe * 0.65, pad_stoe * 0.65, pad_nook * 0.72, pad_under * 0.70])
    amp = amp * (1.0 - pad_any)

    rubble_bias = np.clip(0.32 + 0.24 * east_spoil + 0.22 * _np_smoothstep(0.54, 0.94, r_hall), 0.28, 0.78)
    rubble_bias = rubble_bias * (1.0 - seam_r9) + 0.42 * seam_r9

    # Restrained, natural macro/meso/fine relief (NO fake spiky +/-16cm bumps!)
    rel = HMD.evaluate_world_height_relief_grid(
        xx, yy, amp_scale=amp, rubble_bias=rubble_bias,
        macro_cm=3.8, meso_cm=1.4, fine_cm=0.28,
    )
    z_final = z_base + rel["dz_cm"]

    # Seamless Portal-Threshold Handoff over Split Room's Left Corridor tail (Y = -3560..-4560):
    # Keeps Mine01's dark slate-shale & crushed-ballast floor cleanly +2.0 cm proud through the ENTIRE wooden corridor
    # (Y = -3710..-4520 -> ZERO brown Split Room bumps poking through, ZERO mid-tunnel seam!) while tucking cleanly
    # flush & slightly under Split Room right beneath the oak portal threshold at Y = -3620..-3560!
    if split_terr_bvh is not None:
        for iy in range(ny + 1):
            y = float(ys[iy])
            if y < -4640.0 or y > -3555.0:
                continue
            in_corridor_y = (1.0 - smoothstep(-3705.0, -3615.0, y)) * smoothstep(-4620.0, -4480.0, y)
            under_split_y = smoothstep(-3625.0, -3565.0, y)
            for ix in range(nx + 1):
                x = float(xs[ix])
                if abs(x - 5550.0) > 310.0:
                    continue
                sh, _ = R8.bvh_ray_down(split_terr_bvh, x, y, start_z=450.0)
                if sh is None:
                    continue
                if in_corridor_y > 0.001:
                    lat_fade = 1.0 - smoothstep(215.0, 295.0, abs(x - 5550.0))
                    z_target = sh.z + 2.2 * in_corridor_y * lat_fade
                    if z_final[iy, ix] < z_target:
                        z_final[iy, ix] = z_target
                if under_split_y > 0.001:
                    z_cap = sh.z - 2.6 * under_split_y
                    if z_final[iy, ix] > z_cap:
                        z_final[iy, ix] = z_cap

    # Subtly couple natural bedrock ledges & damp pockets into vertex channels (calm, cohesive!)
    no_pad = 1.0 - pad_any
    vc_arr[:, :, 3] = np.clip(vc_arr[:, :, 3] + 0.30 * rel["ridge01"] * no_pad, 0.0, 1.0)
    vc_arr[:, :, 2] = np.clip(
        vc_arr[:, :, 2] + 0.14 * rel["pocket01"] * no_pad - 0.10 * rel["ridge01"] * no_pad,
        0.0, 1.0,
    )

    HMD.save_terrain_heightmap_artifacts(
        "R10_Mine01Terrain", z_final, z_final - z_base,
        (x1 - x0) / nx, (y1 - y0) / ny,
    )

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new("SM_CAV_R10_Mine01Terrain")
    obj = bpy.data.objects.new("SM_CAV_R10_Mine01Terrain", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    ue_verts, vcols, bm_verts = [], [], []
    for iy in range(ny + 1):
        for ix in range(nx + 1):
            x = float(xx[iy, ix])
            y = float(yy[iy, ix])
            z = float(z_final[iy, ix])
            ue_verts.append(Vector((x, y, z)))
            vcols.append((
                float(vc_arr[iy, ix, 0]), float(vc_arr[iy, ix, 1]),
                float(vc_arr[iy, ix, 2]), float(vc_arr[iy, ix, 3]),
            ))
            bm_verts.append(bm.verts.new(R8.ue_to_bl((x, y, z))))

    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    stride = nx + 1
    ue_tris = []
    for iy in range(ny):
        r0, r1 = iy * stride, (iy + 1) * stride
        for ix in range(nx):
            v00, v10, v11, v01 = bm_verts[r0 + ix], bm_verts[r0 + ix + 1], bm_verts[r1 + ix + 1], bm_verts[r1 + ix]
            f = bm.faces.new((v00, v01, v11, v10))
            f.smooth = True
            i00, i10, i11, i01 = r0 + ix, r0 + ix + 1, r1 + ix + 1, r1 + ix
            ue_tris.append((i00, i10, i11))
            ue_tris.append((i00, i11, i01))

    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")
    hall_cols = []
    for f in bm.faces:
        for loop in f.loops:
            idx = loop.vert.index
            v_ue = ue_verts[idx]
            loop[uv_layer].uv = (v_ue.x / 400.0, v_ue.y / 400.0)
            c = vcols[idx]
            loop[col_layer] = c
            if 4400.0 <= v_ue.x <= 6600.0 and -7000.0 <= v_ue.y <= -5100.0:
                hall_cols.append(c)

    hall_avg = [round(sum(c[i] for c in hall_cols) / max(1, len(hall_cols)), 3) for i in range(4)]
    print(f"[MINE01-TERRAIN-VCOL] hall_samples={len(hall_cols)} avg_RGBA={hall_avg}")

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.new("M_CAV_R10_MineFloor")
    mesh.materials.append(mat)
    mesh.update()

    avg_nz = sum(p.normal.z for p in mesh.polygons) / max(1, len(mesh.polygons))
    if avg_nz < 0.72:
        raise RuntimeError(f"Mine01 terrain normals inverted: avg_nz={avg_nz:.3f}")

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )
    bounds = {
        "min_cm": [round(min(v.x for v in ue_verts), 2), round(min(v.y for v in ue_verts), 2), round(min(v.z for v in ue_verts), 2)],
        "max_cm": [round(max(v.x for v in ue_verts), 2), round(max(v.y for v in ue_verts), 2), round(max(v.z for v in ue_verts), 2)],
        "verts": len(ue_verts), "tris": len(ue_tris), "avg_normal_z": round(avg_nz, 4),
    }
    print(f"[MINE01-TERRAIN] Exported {fbx_path.name} | bounds={bounds['min_cm']}..{bounds['max_cm']} tris={bounds['tris']}")
    return ue_verts, ue_tris, bounds


# -----------------------------------------------------------------------------
# 3) Build 100% Enclosed Layered Quarry-Strata Shell & Ceiling Vault for Mine Room 01
#    Every wall cliff, ceiling slab & vault boss uses mat_tag="mine_wall" -> unified dark charcoal limestone!
# -----------------------------------------------------------------------------
def build_mine01_cavern_shell(catalog):
    fab = catalog["fab_meshes"]

    def meta_of(role):
        return fab[role]["variants"][0]

    def cliff_inward(label, role, target_xyz, face_toward_xy, scale_xyz, pitch_deg=0.0, roll_deg=0.0,
                     z_mode="bottom", embed_cm=0.0, mat_tag="mine_wall", yaw_offset=0.0):
        inward_deg = math.degrees(math.atan2(face_toward_xy[1] - target_xyz[1], face_toward_xy[0] - target_xyz[0]))
        yaw = inward_deg - 90.0 + yaw_offset
        mm = meta_of(role)
        origin = R8.compute_centered_origin(target_xyz, yaw, scale_xyz, mm["min_cm"], mm["max_cm"], z_mode, embed_cm)
        return {
            "label": label, "key": role, "loc": [round(v, 2) for v in origin],
            "rot_pyr": [round(pitch_deg, 2), round(yaw, 2), round(roll_deg, 2)],
            "scale": [round(v, 3) for v in scale_xyz],
            "mat_tag": mat_tag, "solid": True, "cast_shadow": True, "affect_df": True,
        }

    cx, cy = MINE_CTR  # (5550, -6100)
    wall_cliffs = [
        # ---- Entry Haulage Adit Side Walls (pulled snugly behind open staggered timber lagging -> real wet karst rock peeks!) ----
        cliff_inward("CAV_R10_Adit_WallW_N",    "cliff_quarry_strata",    (5178.0, -4020.0, -255.0), (5550.0, -4020.0), (0.86, 0.94, 1.88), yaw_offset= 3.5),
        cliff_inward("CAV_R10_Adit_WallE_N",    "cliff_quarry_strata",    (5922.0, -4020.0, -268.0), (5550.0, -4020.0), (0.86, 0.94, 1.88), yaw_offset=-3.0),
        cliff_inward("CAV_R10_Adit_WallW",      "cliff_quarry_strata",    (5176.0, -4480.0, -264.0), (5550.0, -4480.0), (0.88, 0.94, 1.88), yaw_offset=-2.5),
        cliff_inward("CAV_R10_Adit_WallE",      "cliff_quarry_strata",    (5924.0, -4480.0, -252.0), (5550.0, -4480.0), (0.88, 0.94, 1.88), yaw_offset= 4.0),
        # Front-facing Adit-to-Hall mouth jambs
        cliff_inward("CAV_R10_Adit_MouthW",     "cliff_quarry_strata",    (5060.0, -4760.0, -260.0), (5550.0, -4560.0), (0.68, 0.78, 1.76)),
        cliff_inward("CAV_R10_Adit_MouthE",     "cliff_quarry_strata",    (6040.0, -4760.0, -260.0), (5550.0, -4560.0), (0.68, 0.78, 1.76)),

        # ---- Main 28m x 23m Excavation Hall Perimeter Stratified Karst Walls ----
        cliff_inward("CAV_R10_Wall_NorthW",     "cliff_quarry_strata",    (4380.0, -4420.0, -260.0), (cx, cy), (1.16, 1.08, 1.90)),
        cliff_inward("CAV_R10_Wall_NorthE",     "cliff_quarry_strata",    (6560.0, -4580.0, -260.0), (cx, cy), (1.22, 1.10, 1.94)),
        cliff_inward("CAV_R10_Wall_NorthENookRock","cliff_quarry_strata", (6265.0, -4795.0, -260.0), (6240.0, -5350.0), (0.94, 0.88, 1.82)),

        # West Wall (snug behind West Mezzanine Deck + extra upper/mid seam-seal cliffs -> ZERO West gaps!)
        cliff_inward("CAV_R10_Wall_WestNW",     "cliff_nordic_huge_c",    (3920.0, -5140.0, -280.0), (cx, -5320.0), (1.08, 1.00, 1.52)),
        cliff_inward("CAV_R10_Wall_WestMid",    "cliff_quarry_strata",    (4060.0, -6080.0, -280.0), (cx, cy),      (1.58, 1.28, 2.16)),
        cliff_inward("CAV_R10_Wall_WestMezzSeal","cliff_nordic_huge_c",   (3840.0, -6080.0, -240.0), (cx, cy),      (1.22, 1.12, 1.62)),
        cliff_inward("CAV_R10_Wall_WestSW",     "cliff_nordic_huge_c",    (3940.0, -6980.0, -280.0), (cx, -6740.0), (1.10, 1.02, 1.52)),

        # East Stratified Quarry Excavation Face + Seam-Seal Cliffs (0 East/SE leaks!)
        cliff_inward("CAV_R10_Wall_EastNE",     "cliff_quarry_strata",    (6960.0, -5360.0, -260.0), (cx, -5520.0), (1.48, 1.24, 2.12)),
        cliff_inward("CAV_R10_Wall_EastSE",     "cliff_quarry_strata",    (6960.0, -6820.0, -260.0), (cx, -6620.0), (1.48, 1.24, 2.12)),
        cliff_inward("CAV_R10_Wall_EastSealSE", "cliff_nordic_huge_c",    (7180.0, -7080.0, -260.0), (cx, -6650.0), (1.16, 1.08, 1.58)),
        # East Collapsed Drift Alcove Back & Flanking Cheeks (deep shadowed recess)
        cliff_inward("CAV_R10_EastDrift_Back",  "cliff_nordic_huge_c",    (7380.0, -6100.0, -280.0), (cx, cy),      (1.06, 0.98, 1.52), mat_tag="ceil_dark"),
        cliff_inward("CAV_R10_EastDrift_CheekN","cliff_quarry_strata",    (6940.0, -5780.0, -220.0), (6940.0, -6100.0), (0.74, 0.78, 1.66)),
        cliff_inward("CAV_R10_EastDrift_CheekS","cliff_quarry_strata",    (6940.0, -6420.0, -220.0), (6940.0, -6100.0), (0.74, 0.78, 1.66)),

        # South Exit Shoulder Walls flanking Deep South Mine Portal
        cliff_inward("CAV_R10_Wall_SouthW",     "cliff_nordic_massive_b", (4540.0, -7640.0, -280.0), (cx, cy), (1.20, 1.08, 1.52)),
        cliff_inward("CAV_R10_Wall_SouthE",     "cliff_nordic_massive_b", (6460.0, -7560.0, -280.0), (cx, cy), (1.20, 1.08, 1.52)),

        # Deep South Exit Portal Tight Cheek Piers, Deep Jambs & Double-Sealed Future-Room End Plug (0 South leaks!)
        cliff_inward("CAV_R10_Exit_CheekW",     "cliff_quarry_strata",    (5235.0, -7360.0, -200.0), (5550.0, -7320.0), (0.74, 0.78, 1.66)),
        cliff_inward("CAV_R10_Exit_CheekE",     "cliff_quarry_strata",    (5865.0, -7360.0, -200.0), (5550.0, -7320.0), (0.74, 0.78, 1.66)),
        cliff_inward("CAV_R10_Exit_JambW",      "cliff_quarry_strata",    (5185.0, -7680.0, -260.0), (5550.0, -7680.0), (1.36, 1.18, 1.98)),
        cliff_inward("CAV_R10_Exit_JambE",      "cliff_quarry_strata",    (5915.0, -7680.0, -260.0), (5550.0, -7680.0), (1.36, 1.18, 1.98)),
        cliff_inward("CAV_R10_Exit_SealSW",     "cliff_nordic_huge_c",    (5060.0, -7980.0, -260.0), (5550.0, -7680.0), (1.06, 0.98, 1.52)),
        cliff_inward("CAV_R10_Exit_SealSE",     "cliff_nordic_huge_c",    (6040.0, -7980.0, -260.0), (5550.0, -7680.0), (1.06, 0.98, 1.52)),
        cliff_inward("CAV_R10_DeepExit_EndBack","cliff_nordic_huge_c",    (5550.0, -8320.0, -280.0), (5550.0, -7320.0), (1.18, 1.06, 1.58), mat_tag="ceil_dark"),

        # Perimeter high-elevation backing rock seals behind outer corners
        cliff_inward("CAV_R10_Wall_OuterNW",    "cliff_nordic_huge_c",    (4240.0, -4560.0, -280.0), (cx, cy), (1.08, 0.98, 1.56)),
        cliff_inward("CAV_R10_Wall_OuterNE",    "cliff_nordic_huge_c",    (6840.0, -4680.0, -280.0), (cx, cy), (1.08, 0.98, 1.56)),
        cliff_inward("CAV_R10_Wall_OuterSW",    "cliff_nordic_huge_c",    (4180.0, -7580.0, -280.0), (cx, cy), (1.08, 0.98, 1.56)),
        cliff_inward("CAV_R10_Wall_OuterSE",    "cliff_nordic_huge_c",    (6900.0, -7580.0, -280.0), (cx, cy), (1.08, 0.98, 1.56)),

        # Dramatic Overhead Rock Arch Brows framing Entry Adit Mouth & Deep South Exit
        {
            "label": "CAV_R10_Adit_ArchBrow", "key": "cliff_quarry_strata",
            "loc": [5550.0, -4900.0, 680.0], "rot_pyr": [3.0, 0.0, 90.0],
            "scale": [1.45, 1.08, 1.40], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True,
        },
        {
            "label": "CAV_R10_Exit_ArchBrow", "key": "cliff_quarry_strata",
            "loc": [5550.0, -7300.0, 675.0], "rot_pyr": [-3.0, 0.0, 90.0],
            "scale": [1.45, 1.08, 1.40], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True,
        },
    ]

    # 18 Overlapping Downward-Facing 4K Layered Quarry-Strata Ceiling Slabs + 5 Vault Roof Bosses
    # ALL unified under mat_tag="mine_wall" -> ZERO purple/blue cast AND ZERO neon-green roof bosses!
    ceiling_cliffs = [
        {"label": "CAV_R10_Ceil_AditA",    "key": "cliff_quarry_strata", "loc": [5550.0, -4380.0,  860.0], "rot_pyr": [ 3.0,  4.0, 90.0], "scale": [2.6, 1.15, 2.9], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_AditB",    "key": "cliff_quarry_strata", "loc": [5550.0, -4920.0,  940.0], "rot_pyr": [-3.0, -6.0, 90.0], "scale": [2.8, 1.18, 3.0], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_HallNW",   "key": "cliff_quarry_strata", "loc": [4680.0, -5420.0, 1080.0], "rot_pyr": [ 5.0,  16.0, 92.0], "scale": [3.0, 1.22, 3.3], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_HallNE",   "key": "cliff_quarry_strata", "loc": [6420.0, -5420.0, 1080.0], "rot_pyr": [-5.0, -16.0, 88.0], "scale": [3.0, 1.22, 3.3], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_HallCtrN", "key": "cliff_quarry_strata", "loc": [5550.0, -5520.0, 1160.0], "rot_pyr": [ 2.0,  46.0, 90.0], "scale": [3.1, 1.24, 3.4], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_HallCtrS", "key": "cliff_quarry_strata", "loc": [5550.0, -6620.0, 1160.0], "rot_pyr": [-2.0, -44.0, 90.0], "scale": [3.1, 1.24, 3.4], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_HallW",    "key": "cliff_quarry_strata", "loc": [4560.0, -6220.0, 1090.0], "rot_pyr": [ 5.0,  86.0, 92.0], "scale": [3.0, 1.22, 3.3], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_HallE",    "key": "cliff_quarry_strata", "loc": [6540.0, -6220.0, 1090.0], "rot_pyr": [-5.0, -86.0, 88.0], "scale": [3.0, 1.22, 3.3], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_HallSW",   "key": "cliff_quarry_strata", "loc": [4680.0, -6920.0, 1080.0], "rot_pyr": [ 4.0, -18.0, 92.0], "scale": [3.0, 1.22, 3.3], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_HallSE",   "key": "cliff_quarry_strata", "loc": [6420.0, -6920.0, 1080.0], "rot_pyr": [-4.0,  18.0, 88.0], "scale": [3.0, 1.22, 3.3], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_EastDrift","key": "cliff_quarry_strata", "loc": [7120.0, -6100.0,  960.0], "rot_pyr": [-4.0,  88.0, 90.0], "scale": [2.6, 1.15, 2.9], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_DeepExit", "key": "cliff_quarry_strata", "loc": [5550.0, -7720.0,  940.0], "rot_pyr": [-3.0,   4.0, 90.0], "scale": [2.8, 1.18, 3.2], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_OuterNW",  "key": "cliff_quarry_strata", "loc": [4320.0, -4920.0, 1100.0], "rot_pyr": [ 4.0,  10.0, 90.0], "scale": [2.8, 1.20, 3.1], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_OuterNE",  "key": "cliff_quarry_strata", "loc": [6780.0, -4920.0, 1100.0], "rot_pyr": [-4.0, -10.0, 90.0], "scale": [2.8, 1.20, 3.1], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_OuterSW",  "key": "cliff_quarry_strata", "loc": [4320.0, -7360.0, 1100.0], "rot_pyr": [ 4.0, -10.0, 90.0], "scale": [2.8, 1.20, 3.1], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_OuterSE",  "key": "cliff_quarry_strata", "loc": [6780.0, -7360.0, 1100.0], "rot_pyr": [-4.0,  10.0, 90.0], "scale": [2.8, 1.20, 3.1], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_BossNW",   "key": "boulder_mossy_wet",   "loc": [4820.0, -5460.0, 1020.0], "rot_pyr": [174.0,  28.0,  6.0], "scale": [5.4, 4.6, 2.3], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_BossNE",   "key": "boulder_mossy_wet",   "loc": [6280.0, -5460.0, 1020.0], "rot_pyr": [176.0, 134.0, -6.0], "scale": [5.4, 4.6, 2.3], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_BossSW",   "key": "boulder_mossy_wet",   "loc": [4840.0, -6740.0, 1020.0], "rot_pyr": [173.0, -48.0,  6.0], "scale": [5.4, 4.6, 2.3], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_BossSE",   "key": "boulder_mossy_wet",   "loc": [6260.0, -6740.0, 1020.0], "rot_pyr": [175.0, 152.0, -6.0], "scale": [5.4, 4.6, 2.3], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R10_Ceil_BossCtr",  "key": "boulder_mossy_wet",   "loc": [5550.0, -6100.0, 1100.0], "rot_pyr": [174.0,  78.0,  4.0], "scale": [6.0, 5.0, 2.2], "mat_tag": "mine_wall", "solid": True, "cast_shadow": True, "affect_df": True},
    ]

    return wall_cliffs, ceiling_cliffs


def main():
    catalog       = json.loads((R3_SRC / "r3-mesh-bounds-catalog.json").read_text(encoding="utf-8"))
    packed        = json.loads((R3_SRC / "packed-textures-manifest.json").read_text(encoding="utf-8"))
    r8_probe      = json.loads((R8_PROD / "r8-reused-assets-probe.json").read_text(encoding="utf-8"))
    r10_probe     = json.loads((R10_PROD / "r10-reused-assets-probe.json").read_text(encoding="utf-8"))
    r10_aaa_probe = json.loads((R10_PROD / "r10-aaa-props-probe.json").read_text(encoding="utf-8"))
    r8_plan       = json.loads((R8_SRC / "r8-grounded-scene-plan.json").read_text(encoding="utf-8"))
    r9_plan       = json.loads((R9_SRC / "r9-split-room-plan.json").read_text(encoding="utf-8"))

    # 1) Load Split Room Terrain first so Mine01 Terrain hands off seamlessly at the Portal Threshold (0 mid-corridor seam!)
    s_verts, s_tris = load_fbx_ue_mesh(Path(r9_plan["terrain_fbx"]))
    split_terr_bvh = BVHTree.FromPolygons(s_verts, s_tris)

    m_verts, m_tris, terrain_bounds = build_mine01_terrain_mesh(
        R10_SRC / "SM_CAV_R10_Mine01Terrain.fbx", split_terr_bvh=split_terr_bvh
    )
    mine_terr_bvh = BVHTree.FromPolygons(m_verts, m_tris)

    comb_t_verts = list(m_verts) + list(s_verts)
    off_s = len(m_verts)
    comb_t_tris = list(m_tris) + [(a + off_s, b + off_s, c + off_s) for a, b, c in s_tris]
    comb_terr_bvh = BVHTree.FromPolygons(comb_t_verts, comb_t_tris)

    # 2) Sculpt Bespoke AAA Mine Room 01 Kits (adit gallery, rails, mezzanine, duckboards conform directly to real terrain BVH!)
    kit_metas = {}
    rails_origin = (5550.0, -6100.0, FLOOR_Z)
    for k, fn in [
        ("r10_adit_timber_gallery", lambda: sculpt_adit_timber_gallery(R10_SRC / "SM_CAV_R10_AditTimberGallery.fbx", comb_terr_bvh)),
        ("r10_timber_bent",         lambda: sculpt_mine_timber_bent(R10_SRC / "SM_CAV_R10_MineTimberBent.fbx")),
        ("r10_rail_turntable",      lambda: sculpt_rail_turntable(R10_SRC / "SM_CAV_R10_RailTurntable.fbx")),
        ("r10_rails_network",       lambda: sculpt_mine_rails_network(R10_SRC / "SM_CAV_R10_MineRailsNetwork.fbx", comb_terr_bvh, rails_origin)),
        ("r10_west_mezzanine",      lambda: sculpt_west_mezzanine_deck(R10_SRC / "SM_CAV_R10_WestMezzanineDeck.fbx", mine_terr_bvh)),
        ("r10_ore_chute_hoist",     lambda: sculpt_ore_chute_and_hoist(R10_SRC / "SM_CAV_R10_OreChuteAndHoist.fbx")),
        ("r10_shoring_prop",        lambda: sculpt_timber_shoring_prop(R10_SRC / "SM_CAV_R10_TimberShoringProp.fbx")),
        ("r10_mine_ore_cart",       lambda: sculpt_hero_mine_ore_cart(R10_SRC / "SM_CAV_R10_MineOreCart.fbx")),
        ("r10_floor_duckboards",    lambda: sculpt_mine01_floor_duckboards(R10_SRC / "SM_CAV_R10_FloorDuckboards.fbx", mine_terr_bvh)),
        ("r10_vault_shell",         lambda: sculpt_mine01_vault_shell(R10_SRC / "SM_CAV_R10_Mine01VaultShell.fbx")),
        ("r10_collapse_barricade",  lambda: sculpt_collapsed_drift_barricade(R10_SRC / "SM_CAV_R10_CollapsedDriftBarricade.fbx")),
        ("r10_shoring_log_pile",    lambda: sculpt_shoring_log_pile(R10_SRC / "SM_CAV_R10_ShoringLogPile.fbx")),
    ]:
        meta, _ = fn()
        kit_metas[k] = meta

    # 3) Load Unified Watertight OpenVDB Karst Cavern Shell (replaces all 55 single-sided Quixel cliff/ceiling cards
    #    AND obsolete SM_CAV_R10_Mine01VaultShell with ONE continuous sculpted closed 2-manifold rock volume!)
    wall_cliffs, ceiling_cliffs = [], []
    vdb_verts, vdb_tris = VDB.load_vdb_chunks_ue(("SM_CAV_VDB_Room2_Split", "SM_CAV_VDB_Room3_Mine01"))

    # Load floor duckboards, wooden adit gallery & west mezzanine for exact BVH grounding & clearance!
    duck_v, duck_t   = load_fbx_ue_mesh(R10_SRC / "SM_CAV_R10_FloorDuckboards.fbx")
    adit_v, adit_t   = load_fbx_ue_mesh(R10_SRC / "SM_CAV_R10_AditTimberGallery.fbx")
    adit_low_t       = [tri for tri in adit_t if max(adit_v[tri[0]].z, adit_v[tri[1]].z, adit_v[tri[2]].z) < 85.0]
    mez_v, mez_t     = load_fbx_ue_mesh(R10_SRC / "SM_CAV_R10_WestMezzanineDeck.fbx")

    wall_verts, wall_tris = list(vdb_verts), list(vdb_tris)
    full_verts, full_tris = list(comb_t_verts), list(comb_t_tris)
    off_vf = len(full_verts)
    full_verts.extend(vdb_verts)
    full_tris.extend([(a + off_vf, b + off_vf, c + off_vf) for a, b, c in vdb_tris])

    # Walkable surface BVH includes Terrain + Duckboards + Adit Low Duckwalk + West Mezzanine!
    duck_terr_verts = list(comb_t_verts) + list(duck_v) + list(adit_v)
    off_d = len(comb_t_verts)
    off_a = off_d + len(duck_v)
    duck_terr_tris = (
        list(comb_t_tris)
        + [(a + off_d, b + off_d, c + off_d) for a, b, c in duck_t]
        + [(a + off_a, b + off_a, c + off_a) for a, b, c in adit_low_t]
    )
    duck_terr_bvh = BVHTree.FromPolygons(duck_terr_verts, duck_terr_tris)

    walk_surf_verts = list(duck_terr_verts) + list(mez_v)
    off_m = len(duck_terr_verts)
    walk_surf_tris = list(duck_terr_tris) + [(a + off_m, b + off_m, c + off_m) for a, b, c in mez_t]
    walk_surf_bvh = BVHTree.FromPolygons(walk_surf_verts, walk_surf_tris)

    wall_bvh = BVHTree.FromPolygons(wall_verts, wall_tris)
    full_bvh = BVHTree.FromPolygons(full_verts, full_tris)

    # 3b) Strict Upward Rock Dome Seal Audit across Entry Adit + Main Hall + East Drift + Deep Exit!
    dome_checked, dome_open = 0, []
    for py in range(-3600, -7800, -200):
        dome_checked += 1
        h, _ = R8.bvh_ray_up(full_bvh, 5550.0, float(py), start_z=120.0, max_dist=2000.0)
        if h is None:
            dome_open.append([5550, py])
    for gx in range(4250, 6900, 200):
        for gy in range(-7250, -4900, 200):
            if math.hypot((gx - MINE_CTR[0]) / 1380.0, (gy - MINE_CTR[1]) / 1180.0) <= 1.0:
                dome_checked += 1
                h, _ = R8.bvh_ray_up(full_bvh, float(gx), float(gy), start_z=220.0, max_dist=2000.0)
                if h is None:
                    dome_open.append([gx, gy])
    for px, py in [(6750, -6100), (7000, -6100)]:
        dome_checked += 1
        h, _ = R8.bvh_ray_up(full_bvh, float(px), float(py), start_z=120.0, max_dist=2000.0)
        if h is None:
            dome_open.append([px, py])
    print(f"[MINE01-DOME-SEAL] checked={dome_checked} open_sky_pts={len(dome_open)} sample={dome_open[:8]}")
    if dome_open:
        raise RuntimeError(f"Mine01 ceiling NOT fully sealed ({len(dome_open)} open pts): {dome_open[:10]}")

    # 3c) Strict 360-deg Full-Sphere GPU-Backface-Culled Watertightness Raycast Audit (14 viewpoints, 9,240 rays!)
    enclosure_viewpoints = [
        ("Adit_N",       (5550.0, -4050.0, 200.0)),
        ("Adit_S",       (5550.0, -4680.0, 190.0)),
        ("Hall_N",       (5550.0, -5250.0, 185.0)),
        ("Hall_Ctr",     (5550.0, -6100.0, 185.0)),
        ("Hall_S",       (5550.0, -6860.0, 185.0)),
        ("Hall_High",    (5550.0, -6050.0, 420.0)),
        ("Mezz_Deck_N",  (4760.0, -5780.0, 345.0)),
        ("Mezz_Deck_S",  (4760.0, -6380.0, 345.0)),
        ("Under_Mezz",   (4740.0, -5980.0, 130.0)),
        ("Nook_NE",      (6240.0, -5140.0, 180.0)),
        ("East_NE",      (6380.0, -5520.0, 185.0)),
        ("East_Mid",     (6380.0, -6100.0, 185.0)),
        ("East_SE",      (6320.0, -6660.0, 185.0)),
        ("South_Exit",   (5550.0, -7520.0, 185.0)),
    ]
    sphere_total, sphere_open_void, sphere_backface_hollow = 0, 0, 0
    sphere_leak_samples = []
    for vp_name, vp_xyz in enclosure_viewpoints:
        orig0 = Vector(vp_xyz)
        for el_deg in range(-50, 81, 13):  # 11 elevation bands
            el = math.radians(el_deg)
            cel, sel = math.cos(el), math.sin(el)
            for az_deg in range(0, 360, 6):  # 60 azimuth rays
                az = math.radians(az_deg)
                rdir = Vector((cel * math.cos(az), cel * math.sin(az), sel)).normalized()
                sphere_total += 1
                # March with GPU backface culling!
                cur_orig = orig0
                rem_dist = 8000.0
                got_front_hit = False
                passed_backface_only = False
                for _hop in range(12):
                    hit_pos, hit_norm, _, hit_dist = full_bvh.ray_cast(cur_orig, rdir, rem_dist)
                    if hit_pos is None:
                        break
                    # Ignore rays that validly travel North through the Entry Adit opening back into Split Room!
                    if hit_pos.y > -3600.0:
                        got_front_hit = True
                        break
                    if rdir.dot(hit_norm) < 0.0:
                        got_front_hit = True
                        break
                    # Hit a backface (invisible to GPU!) -> march past it to check if solid front-face rock seals behind!
                    passed_backface_only = True
                    cur_orig = hit_pos + rdir * 2.5
                    rem_dist -= (hit_dist + 2.5)
                    if rem_dist <= 10.0:
                        break
                if not got_front_hit:
                    # Check whether ray escaped cleanly North through the open Entry Adit mouth (Y=-3620, X=5300..5800, Z=-50..460)!
                    escaped_north_portal = False
                    if rdir.y > 0.15 and orig0.y < -3620.0:
                        t_p = (-3620.0 - orig0.y) / rdir.y
                        if t_p > 0.0:
                            px = orig0.x + rdir.x * t_p
                            pz = orig0.z + rdir.z * t_p
                            if 5280.0 <= px <= 5820.0 and -60.0 <= pz <= 470.0:
                                escaped_north_portal = True
                    if not escaped_north_portal:
                        if passed_backface_only:
                            sphere_backface_hollow += 1
                        else:
                            sphere_open_void += 1
                        if len(sphere_leak_samples) < 12:
                            sphere_leak_samples.append([vp_name, az_deg, el_deg, "backface" if passed_backface_only else "void"])
    print(f"[MINE01-360-WATERTIGHT] rays={sphere_total} open_void={sphere_open_void} backface_hollow={sphere_backface_hollow} samples={sphere_leak_samples[:8]}")
    if sphere_open_void > 0 or sphere_backface_hollow > 0:
        raise RuntimeError(f"Mine01 360-deg watertightness FAILED: open_void={sphere_open_void} backface_hollow={sphere_backface_hollow} samples={sphere_leak_samples[:10]}")

    # Helper to look up exact bounds for ALL asset types (R10 kits + R9 kits + R10 AAA/Quarry/Lumber probes + R8 reused + R3 Fab)
    extra_bounds = {
        "r8_boulder_wet_a": {"min_cm": [-59.78, -51.25, -12.49], "max_cm": [60.06, 52.38, 90.45]},
        "r8_boulder_wet_b": {"min_cm": [-48.10, -40.93, -20.06], "max_cm": [48.18, 38.46, 86.53]},
        "r8_mossy_boulder": {"min_cm": [-57.20, -96.73,  -6.36], "max_cm": [141.28, 101.65, 123.19]},
    }
    r8_reused = r8_plan["reused_mesh_map"]
    r10_reused_map = {k: v["path"] for k, v in r10_probe.items() if v.get("ok")}
    for k, v in r10_aaa_probe.items():
        if v.get("ok"):
            r10_reused_map[k] = v["path"]

    def get_meta(key):
        if key in kit_metas:
            return kit_metas[key]
        if key in r9_plan["kit_metas"]:
            return r9_plan["kit_metas"][key]
        if key in r10_aaa_probe and r10_aaa_probe[key].get("ok"):
            p = r10_aaa_probe[key]
            return {"min_cm": p["min_cm"], "max_cm": p["max_cm"], "size_cm": p["size_cm"]}
        if key in r10_probe and r10_probe[key].get("ok"):
            p = r10_probe[key]
            return {"min_cm": p["min_cm"], "max_cm": p["max_cm"], "size_cm": p["size_cm"]}
        if key in extra_bounds:
            return extra_bounds[key]
        if key in r8_reused:
            mb = r8_probe["mesh_bounds"][r8_reused[key]]
            return {"min_cm": mb["min"], "max_cm": mb["max"], "size_cm": mb["size"]}
        if key in catalog["fab_meshes"]:
            return catalog["fab_meshes"][key]["variants"][0]
        if key in catalog["local_meshes"]:
            return catalog["local_meshes"][key]
        raise KeyError(f"Unknown mesh key: {key}")

    def dist_to_walkways(x, y):
        best = 9999.0
        for pl in MINE_WALK_PATHS:
            d, _, _, _, _, _ = R8.query_polyline_signed(x, y, pl)
            best = min(best, d)
        return best

    hero_props = []
    solid_circles = []
    prop_obbs = []

    def add_prop(label, key, xy, yaw=0.0, scale=(1.0, 1.0, 1.0), pitch=0.0, roll=0.0,
                 embed_cm=3.0, mat_tag="default", solid=True, cast_shadow=True,
                 explicit_z=None, check_clip=False, tags=None, align_n=0.0, foot_frac=0.68, max_drop=24.0,
                 ground_bvh=None):
        mm = get_meta(key)
        gbvh = ground_bvh if ground_bvh is not None else comb_terr_bvh
        if explicit_z is not None:
            origin = R8.compute_centered_origin((xy[0], xy[1], explicit_z), yaw, scale, mm["min_cm"], mm["max_cm"], "bottom", embed_cm)
            rot_pyr = (pitch, yaw, roll)
            g_info = {"explicit_z": round(explicit_z, 2)}
        else:
            res = R8.solve_5pt_grounded(gbvh, xy, yaw, scale, mm["min_cm"], mm["max_cm"],
                                        embed_cm=embed_cm, foot_frac=foot_frac, max_drop_cm=max_drop, min_nz=0.65,
                                        align_normal_factor=align_n, start_z=450.0)
            if res is None:
                hit, _ = R8.bvh_ray_down(gbvh, xy[0], xy[1], start_z=450.0)
                if hit is None:
                    raise RuntimeError(f"Grounding failed for {label} at {xy}")
                origin = R8.compute_centered_origin((xy[0], xy[1], hit.z), yaw, scale, mm["min_cm"], mm["max_cm"], "bottom", embed_cm)
                rot_pyr = (pitch, yaw, roll)
                g_info = {"fallback_hit_z": round(hit.z, 2)}
            else:
                origin, rot_pyr, g_info = res
                if pitch != 0.0 or roll != 0.0:
                    rot_pyr = (pitch, yaw, roll)

        rec = {
            "label": label, "key": key,
            "loc": [round(v, 2) for v in origin],
            "rot_pyr": [round(v, 2) for v in rot_pyr],
            "scale": [round(v, 3) for v in scale],
            "mat_tag": mat_tag, "solid": solid, "cast_shadow": cast_shadow, "affect_df": solid,
            "grounding": g_info,
        }
        if tags:
            rec["tags"] = list(tags)
        hero_props.append(rec)

        w_cm = (mm["max_cm"][0] - mm["min_cm"][0]) * scale[0]
        d_cm = (mm["max_cm"][1] - mm["min_cm"][1]) * scale[1]
        if solid:
            solid_circles.append((xy[0], xy[1], 0.45 * max(w_cm, d_cm), label))
        if check_clip:
            poly, z0, z1 = R8.world_obb_of(rec["loc"], rec["rot_pyr"], rec["scale"], mm["min_cm"], mm["max_cm"])
            prop_obbs.append((label, poly, z0, z1))
        return rec

    def lean_pyr_toward(base_xy, host_xy, tilt_deg=14.0):
        """Returns exact UE (pitch, yaw, roll) orienting a sack's broad flat back parallel to host_xy
        and tilting its upper shoulder by +tilt_deg directly into the host crate/barrel/ashlar face!"""
        dx = host_xy[0] - base_xy[0]
        dy = host_xy[1] - base_xy[1]
        ll = max(1e-4, math.hypot(dx, dy))
        yaw = math.degrees(math.atan2(-dx / ll, dy / ll))
        return 0.0, round(yaw, 2), round(float(tilt_deg), 2)

    # -------------------------------------------------------------------------
    # 4) Place Hero Mine Room 01 Architecture, Duckboards, Mezzanine, Chute & Grounded AAA Quixel Clusters!
    # -------------------------------------------------------------------------
    # 4.0) Terrain-Conformed Floor Duckboards & Turntable Curbs!
    hero_props.append({
        "label": "CAV_R10_FloorDuckboards", "key": "r10_floor_duckboards",
        "loc": [0.0, 0.0, 0.0], "rot_pyr": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
    })

    # 4a) AAA Continuous Rock-Hewn Battered Timber Haulage Gallery along Entry Adit (Y=-3712..-4925)
    hero_props.append({
        "label": "CAV_R10_AditTimberGallery", "key": "r10_adit_timber_gallery",
        "loc": [0.0, 0.0, 0.0], "rot_pyr": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
    })
    # Corridor Side-Bay Grounded Storytelling Vignettes (2 tight grouped bays using approved Quarry/Warehouse Quixel props!)
    # West Bay (tucked beside gallery post: Quixel wood bucket + Quixel coiled rope + leaning pickaxe)
    add_prop("CAV_R10_Adit_Bucket",  "qry_bucket",     (5402.0, -4510.0), yaw=24.0, scale=(0.84, 0.84, 0.84),
             embed_cm=1.5, mat_tag="cav_quixel", solid=False, ground_bvh=duck_terr_bvh)
    add_prop("CAV_R10_Adit_Rope",    "qry_rope",       (5408.0, -4558.0), yaw=-22.0, scale=(1.02, 1.02, 1.02),
             embed_cm=1.0, mat_tag="cav_quixel", solid=False, ground_bvh=duck_terr_bvh)
    add_prop("CAV_R10_Adit_Pickaxe", "r9_pickaxe",     (5396.0, -4465.0), yaw=82.0, pitch=20.0, roll=0.0,
             scale=(1.02, 1.02, 1.02), embed_cm=1.5, mat_tag="mine_prop_harmonize", solid=False, ground_bvh=duck_terr_bvh)
    # East Bay (tucked against east gallery jamb: Quixel crate + leaning burlap sack + prybar)
    adit_cr_xy = (5696.0, -4522.0)
    add_prop("CAV_R10_Adit_Crate",   "qx_crate_a",     adit_cr_xy, yaw=88.0, scale=(0.82, 0.82, 0.82),
             embed_cm=1.5, mat_tag="cav_quixel", solid=False, ground_bvh=duck_terr_bvh)
    adit_sk_xy = (5692.0, -4576.0)
    _, ad_sy, ad_sr = lean_pyr_toward(adit_sk_xy, adit_cr_xy, tilt_deg=12.0)
    add_prop("CAV_R10_Adit_Sack",    "qx_sack_burlap", adit_sk_xy, yaw=ad_sy, pitch=0.0, roll=ad_sr,
             scale=(0.88, 0.88, 0.88), embed_cm=3.2, mat_tag="cav_quixel", solid=False, ground_bvh=duck_terr_bvh)
    add_prop("CAV_R10_Adit_Prybar",  "qry_prybar",     (5686.0, -4468.0), yaw=84.0, scale=(1.06, 1.06, 1.06),
             embed_cm=1.0, solid=False, ground_bvh=duck_terr_bvh)

    # 4b) Central Forged-Iron & Oak Rail Turntable (flush at (5550, -6100, Z=18.0)!)
    h_tt, _ = R8.bvh_ray_down(mine_terr_bvh, TURNTABLE_XY[0], TURNTABLE_XY[1], start_z=450.0)
    tt_z = h_tt.z if h_tt else FLOOR_Z
    hero_props.append({
        "label": "CAV_R10_Center_RailTurntable", "key": "r10_rail_turntable",
        "loc": [TURNTABLE_XY[0], TURNTABLE_XY[1], round(tt_z, 2)], "rot_pyr": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
    })

    # 4c) Continuous Terrain-Conformed 4-Way Narrow-Gauge Rail Network (0 floating sleepers!)
    hero_props.append({
        "label": "CAV_R10_MineRailsNetwork", "key": "r10_rails_network",
        "loc": list(rails_origin), "rot_pyr": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": False, "cast_shadow": True, "affect_df": False,
    })

    # 4d) West Mezzanine Elevated Timber Loading Platform + Ramp + Open-Stringer Oak Staircase (world-space origin (0,0,0)!)
    hero_props.append({
        "label": "CAV_R10_West_MezzanineDeck", "key": "r10_west_mezzanine",
        "loc": [0.0, 0.0, 0.0], "rot_pyr": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
    })

    # 4e) Overhanging Timber Ore Chute & Spoked Pulley Crane Hoist on West Mezzanine Edge ((4956, -6100, DECK_Z=180))
    chute_loc = [DECK_X1 - 24.0, -6100.0, DECK_Z]
    hero_props.append({
        "label": "CAV_R10_West_OreChuteHoist", "key": "r10_ore_chute_hoist",
        "loc": chute_loc, "rot_pyr": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
    })
    # Real Quixel Double Pulley suspended cleanly under crane jib tip
    add_prop("CAV_R10_West_HoistPulley", "qry_pulley", (chute_loc[0] + 200.0, chute_loc[1] - 97.0),
             yaw=15.0, scale=(1.05, 1.05, 1.05), explicit_z=chute_loc[2] + 240.0, embed_cm=0.0, solid=False)

    # 4f) West Mezzanine Deck AAA Dressing (tightly grouped around table, crate & barrel; 100% approved Quixel scans!)
    add_prop("CAV_R10_Deck_GravelScreen", "qry_gravel_screen", (4575.0, -5790.0), yaw=88.0, scale=(0.78, 0.78, 0.78),
             explicit_z=DECK_Z, embed_cm=14.0, mat_tag="mine_prop_harmonize", solid=True, check_clip=True)
    add_prop("CAV_R10_Deck_WorkTable", "sm_oak_table", (4545.0, -6345.0), yaw=90.0, scale=(0.94, 0.94, 0.94),
             explicit_z=DECK_Z, embed_cm=1.0, mat_tag="mine_prop_harmonize", solid=True, check_clip=True)
    add_prop("CAV_R10_Deck_IronStock", "sm_iron_stock", (4545.0, -6370.0), yaw=85.0, scale=(0.90, 0.90, 0.90),
             explicit_z=DECK_Z + 75.5, embed_cm=0.5, solid=False)
    add_prop("CAV_R10_Deck_ToolHammer", "qry_hammer", (4548.0, -6300.0), yaw=28.0, scale=(1.1, 1.1, 1.1),
             explicit_z=DECK_Z + 75.5, embed_cm=0.5, solid=False)
    add_prop("CAV_R10_Deck_ToolMallet", "qry_mallet", (4538.0, -6330.0), yaw=-42.0, scale=(1.05, 1.05, 1.05),
             explicit_z=DECK_Z + 75.5, embed_cm=0.5, solid=False)
    add_prop("CAV_R10_Deck_Bucket", "qry_bucket", (4604.0, -6398.0), yaw=-18.0, scale=(0.86, 0.86, 0.86),
             explicit_z=DECK_Z, embed_cm=0.8, mat_tag="cav_quixel", solid=False)
    add_prop("CAV_R10_Deck_ToolChest", "carp_joiner_chest", (4540.0, -6165.0), yaw=88.0, scale=(0.95, 0.95, 0.95),
             explicit_z=DECK_Z, embed_cm=1.0, mat_tag="mine_prop_harmonize", solid=True, check_clip=True)
    deck_cr_xy = (4540.0, -6035.0)
    add_prop("CAV_R10_Deck_CrateA", "qx_crate_a", deck_cr_xy, yaw=86.0, scale=(1.0, 1.0, 1.0),
             explicit_z=DECK_Z, embed_cm=0.5, mat_tag="cav_quixel", solid=True, check_clip=True)
    deck_sk_xy = (4546.0, -5974.0)
    _, dsy, dsr = lean_pyr_toward(deck_sk_xy, deck_cr_xy, tilt_deg=11.0)
    add_prop("CAV_R10_Deck_Sack", "qx_sack_burlap", deck_sk_xy, yaw=dsy, pitch=0.0, roll=dsr, scale=(0.96, 0.96, 0.96),
             explicit_z=DECK_Z, embed_cm=2.2, mat_tag="cav_quixel", solid=True)
    add_prop("CAV_R10_Deck_Barrel", "qx_barrel", (4542.0, -5625.0), yaw=35.0, scale=(0.94, 0.94, 0.94),
             explicit_z=DECK_Z, embed_cm=1.0, mat_tag="cav_quixel", solid=True, check_clip=True)
    add_prop("CAV_R10_Deck_Rope", "qry_rope", (4602.0, -5645.0), yaw=22.0, scale=(1.06, 1.06, 1.06),
             explicit_z=DECK_Z, embed_cm=0.5, mat_tag="cav_quixel", solid=False)

    # 4g) Two High-Detail AAA Hero Ore Carts (6-spoke flanged wheels, iron straps, handles, charcoal-slate ore!)
    h_ca, _ = R8.bvh_ray_down(mine_terr_bvh, 5185.0, -6100.0, start_z=450.0)
    ca_z = (h_ca.z if h_ca else FLOOR_Z) + 11.5
    add_prop("CAV_R10_CartA_UnderChute", "r10_mine_ore_cart", (5185.0, -6100.0), yaw=0.0, scale=(1.0, 1.0, 1.0),
             explicit_z=ca_z, embed_cm=2.4, solid=True, check_clip=True)

    # Under-Mezzanine Stocked Timber & Supply Depot (grounded cleanly onto Under-Mezzanine Oak Duckboards!)
    add_prop("CAV_R10_UnderDeck_CrateB", "qx_crate_b", (4815.0, -5715.0), yaw=-14.0, scale=(1.0, 1.0, 1.0),
             embed_cm=1.0, mat_tag="cav_quixel", solid=True, check_clip=True, ground_bvh=duck_terr_bvh)
    add_prop("CAV_R10_UnderDeck_Chest", "qx_chest", (4620.0, -5745.0), yaw=84.0, scale=(1.0, 1.0, 1.0),
             embed_cm=1.0, mat_tag="cav_quixel", solid=True, check_clip=True, ground_bvh=duck_terr_bvh)
    add_prop("CAV_R10_UnderDeck_OffcutCrib", "carp_offcut_crib", (4625.0, -5985.0), yaw=90.0, scale=(1.0, 1.0, 1.0),
             embed_cm=1.0, mat_tag="mine_prop_harmonize", solid=True, check_clip=True, ground_bvh=duck_terr_bvh)
    add_prop("CAV_R10_UnderDeck_WaterTub", "sm_cooling_barrel", (4620.0, -6215.0), yaw=22.0, scale=(1.15, 1.15, 1.15),
             embed_cm=1.0, solid=True, check_clip=True, ground_bvh=duck_terr_bvh)

    # Derailed Hero Ore Cart B on East Spur (tactical waist-high cover angled toward hall center, wheels solidly in mud!)
    add_prop("CAV_R10_CartB_DerailedEast", "r10_mine_ore_cart", (6210.0, -6225.0), yaw=-26.0, pitch=0.0, roll=1.8,
             scale=(1.0, 1.0, 1.0), embed_cm=5.5, solid=True, check_clip=True, align_n=0.0)
    # Ground-unified charcoal-slate scanned spilled rubble mounds beside Derailed Cart B & East Ore Face
    add_prop("CAV_R10_East_SpilledRubbleA", "norm_rubble_00", (6320.0, -6385.0), yaw=34.0, scale=(0.78, 0.78, 0.92),
             embed_cm=4.0, mat_tag="mine_wall", solid=False)
    add_prop("CAV_R10_East_SpilledRubbleB", "norm_rubble_01", (6420.0, -5835.0), yaw=-52.0, scale=(0.82, 0.80, 0.95),
             embed_cm=4.0, mat_tag="mine_wall", solid=False)

    # 4h) Cohesive, Physically Grounded AAA Tactical Cover Clusters (ZERO isolated standing sacks! ZERO boxy pallet ropes!)
    # Cluster 1 (NE Cargo Cover): Approved Quixel Crates + Stacked Chest + Barrel + Coiled Rope + 2 Physically Leaning Sacks!
    ne_cb_xy = (6025.0, -5612.0)
    ne_cb = add_prop("CAV_R10_Cover_CrateNE_B", "qx_crate_b", ne_cb_xy, yaw=-22.0, scale=(1.04, 1.04, 1.04),
                     embed_cm=2.2, mat_tag="cav_quixel", solid=True, check_clip=True)
    # Chest stacked cleanly ON TOP of CrateNE_B (strong waist-high silhouette!)
    ne_cb_top_z = ne_cb["loc"][2] + get_meta("qx_crate_b")["max_cm"][2] * 1.04
    add_prop("CAV_R10_Cover_ChestNE", "qx_chest", (6027.0, -5610.0), yaw=-15.0, scale=(0.94, 0.94, 0.94),
             explicit_z=ne_cb_top_z, embed_cm=1.5, mat_tag="cav_quixel", solid=True)
    # Companion Crate A nestled snugly on front-south side of Crate B + real Quixel coiled rope resting on top!
    ne_ca_xy = (6052.0, -5558.0)
    ne_ca = add_prop("CAV_R10_Cover_CrateNE_A", "qx_crate_a", ne_ca_xy, yaw=-18.0, scale=(1.02, 1.02, 1.02),
                     embed_cm=2.2, mat_tag="cav_quixel", solid=True, check_clip=True)
    ne_ca_top_z = ne_ca["loc"][2] + get_meta("qx_crate_a")["max_cm"][2] * 1.02
    add_prop("CAV_R10_Cover_RopeNE", "qry_rope", (6054.0, -5556.0), yaw=38.0, scale=(1.04, 1.04, 1.04),
             explicit_z=ne_ca_top_z, embed_cm=0.8, mat_tag="cav_quixel", solid=False)
    # Heavy oak-and-iron Quixel barrel tucked right against the East end of the crates
    ne_bar_xy = (6124.0, -5648.0)
    add_prop("CAV_R10_Cover_BarrelNE", "qx_barrel", ne_bar_xy, yaw=28.0, scale=(0.98, 0.98, 0.98),
             embed_cm=2.5, mat_tag="cav_quixel", solid=True, check_clip=True)
    # Tall Jute Sack PHYSICALLY LEANING 15-deg directly onto CrateNE_A/B corner (NEVER isolated!)
    ne_s1_xy = (5996.0, -5562.0)
    _, ne_s1_y, ne_s1_r = lean_pyr_toward(ne_s1_xy, (6036.0, -5582.0), tilt_deg=15.0)
    add_prop("CAV_R10_Cover_SackNE", "qx_sack_jute", ne_s1_xy, yaw=ne_s1_y, pitch=0.0, roll=ne_s1_r,
             scale=(0.98, 0.98, 0.98), embed_cm=4.2, mat_tag="cav_quixel", solid=True)
    # Plump Burlap Sack slumped snugly against West flank of CrateNE_B!
    ne_s2_xy = (5966.0, -5620.0)
    _, ne_s2_y, ne_s2_r = lean_pyr_toward(ne_s2_xy, ne_cb_xy, tilt_deg=11.0)
    add_prop("CAV_R10_Cover_SackNE_Low", "qx_sack_burlap", ne_s2_xy, yaw=ne_s2_y, pitch=0.0, roll=ne_s2_r,
             scale=(0.98, 0.98, 0.98), embed_cm=3.5, mat_tag="cav_quixel", solid=True)

    # Cluster 2 (SE Ashlar & Supply Cover): Ashlar stone blocks unified to floor slate + dark oak skids + tightly nested crate & leaning sacks!
    add_prop("CAV_R10_Cover_AshlarSE", "qry_ashlar_stack_b", (6270.0, -6660.0), yaw=38.0, scale=(0.74, 0.74, 0.76),
             embed_cm=14.0, mat_tag="mine_prop_harmonize", solid=True, check_clip=True)
    se_cr_xy = (6108.0, -6708.0)
    add_prop("CAV_R10_Cover_CrateSE", "qx_crate_b", se_cr_xy, yaw=28.0, scale=(1.02, 1.02, 1.02),
             embed_cm=2.4, mat_tag="cav_quixel", solid=True, check_clip=True)
    se_s1_xy = (6068.0, -6668.0)
    _, se_s1_y, se_s1_r = lean_pyr_toward(se_s1_xy, se_cr_xy, tilt_deg=14.5)
    add_prop("CAV_R10_Cover_SackSE_Lean", "qx_sack_jute", se_s1_xy, yaw=se_s1_y, pitch=0.0, roll=se_s1_r,
             scale=(0.98, 0.98, 0.98), embed_cm=4.2, mat_tag="cav_quixel", solid=True)
    se_s2_xy = (6132.0, -6758.0)
    _, se_s2_y, se_s2_r = lean_pyr_toward(se_s2_xy, se_cr_xy, tilt_deg=10.5)
    add_prop("CAV_R10_Cover_SackSE_Low", "qx_sack_burlap", se_s2_xy, yaw=se_s2_y, pitch=0.0, roll=se_s2_r,
             scale=(0.98, 0.98, 0.98), embed_cm=3.5, mat_tag="cav_quixel", solid=True)

    # 4i) East Stratified Quarry Face: Sleek Refined Raking Timber Shoring Props + AAA Full-Height Collapsed Drift Setpiece!
    for si, (sy, syaw) in enumerate([
        (-5480.0,  -6.0),
        (-5780.0,  -2.0),
        (-6500.0,   8.0),
    ]):
        rad = math.radians(syaw)
        rdir = Vector((math.cos(rad), math.sin(rad), 0.0)).normalized()
        wh_sh, _, _, _ = wall_bvh.ray_cast(Vector((6050.0, sy, FLOOR_Z + 435.0)), rdir, 1400.0)
        if wh_sh is not None:
            p_base = wh_sh - rdir * 96.0
            sx, sy_b = p_base.x, p_base.y
        else:
            sx, sy_b = 6560.0, sy
        h_s, _ = R8.bvh_ray_down(mine_terr_bvh, sx, sy_b, start_z=450.0)
        sz = h_s.z if h_s else FLOOR_Z
        hero_props.append({
            "label": f"CAV_R10_East_ShoringProp_{si:02d}", "key": "r10_shoring_prop",
            "loc": [round(sx, 2), round(sy_b, 2), round(sz, 2)], "rot_pyr": [0.0, syaw, 0.0],
            "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
        })
    # Unified AAA Full-Height Buckled Timber Frame + Fractured Ceiling-to-Floor Landslide Setpiece (replaces rigid bent + purple prisms!)
    h_ed, _ = R8.bvh_ray_down(mine_terr_bvh, 6760.0, -6100.0, start_z=450.0)
    ed_z = h_ed.z if h_ed else FLOOR_Z
    hero_props.append({
        "label": "CAV_R10_EastDrift_Barricade", "key": "r10_collapse_barricade",
        "loc": [6760.0, -6100.0, round(ed_z, 2)], "rot_pyr": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
    })
    # Real approved photoscanned Quixel limestone slabs & crushed rubble fans layered into the collapse apron (100% floor-matched charcoal-slate!)
    add_prop("CAV_R10_EastDrift_SlabA", "qry_slab_a", (6645.0, -6015.0), yaw=24.0, pitch=-16.0, roll=12.0,
             scale=(0.86, 0.84, 0.92), explicit_z=ed_z + 18.0, embed_cm=22.0, mat_tag="mine_wall", solid=True)
    add_prop("CAV_R10_EastDrift_SlabB", "qry_slab_a", (6660.0, -6195.0), yaw=-38.0, pitch=-18.0, roll=-10.0,
             scale=(0.82, 0.82, 0.90), explicit_z=ed_z + 16.0, embed_cm=22.0, mat_tag="mine_wall", solid=True)
    add_prop("CAV_R10_EastDrift_SlabC", "qry_slab_a", (6720.0, -6105.0), yaw=82.0, pitch=-26.0, roll=8.0,
             scale=(0.94, 0.92, 1.02), explicit_z=ed_z + 72.0, embed_cm=24.0, mat_tag="mine_wall", solid=True)
    add_prop("CAV_R10_EastDrift_RubbleFanA", "qry_rubble", (6555.0, -6040.0), yaw=74.0, scale=(0.86, 0.86, 1.08),
             embed_cm=5.0, mat_tag="mine_wall", solid=False)
    add_prop("CAV_R10_EastDrift_RubbleFanB", "qry_rubble", (6565.0, -6175.0), yaw=-82.0, scale=(0.82, 0.84, 1.05),
             embed_cm=5.0, mat_tag="mine_wall", solid=False)
    # Abandoned miner collapse-clearing vignette nestled right at the south-west debris apron toe!
    add_prop("CAV_R10_EastDrift_Rope",   "qry_rope",   (6565.0, -5925.0), yaw=42.0, scale=(1.04, 1.04, 1.04),
             embed_cm=1.0, mat_tag="cav_quixel", solid=False)
    add_prop("CAV_R10_EastDrift_Shovel", "qry_shovel", (6605.0, -5935.0), yaw=-58.0, scale=(1.12, 1.12, 1.12),
             embed_cm=1.2, solid=False)
    add_prop("CAV_R10_EastDrift_Prybar", "qry_prybar", (6535.0, -5965.0), yaw=18.0, scale=(1.10, 1.10, 1.10),
             embed_cm=1.0, solid=False)

    # 4j) NE Miners' Sheltered Tool & Smithy Nook (3 tight purposeful micro-groups on Oak Duckboard Deck! ZERO isolated props!)
    h_ntbl, _ = R8.bvh_ray_down(duck_terr_bvh, 6240.0, -5050.0, start_z=450.0)
    ntbl_z = h_ntbl.z if h_ntbl else (FLOOR_Z + 4.5)
    # Group A (Center Workbench + Anvil + Stool + Coiled Quixel Rope tucked right by table leg)
    add_prop("CAV_R10_Nook_WorkTable",  "sm_oak_table",      (6240.0, -5050.0), yaw=-18.0, scale=(0.94, 0.94, 0.94),
             embed_cm=1.0, mat_tag="mine_prop_harmonize", solid=True, check_clip=True, ground_bvh=duck_terr_bvh)
    add_prop("CAV_R10_Nook_Anvil",      "sm_anvil",          (6205.0, -5060.0), yaw=-14.0, scale=(0.82, 0.82, 0.82),
             explicit_z=ntbl_z + 74.5, embed_cm=0.5, solid=False)
    add_prop("CAV_R10_Nook_IronStock",  "sm_iron_stock",     (6282.0, -5038.0), yaw=-22.0, scale=(0.88, 0.88, 0.88),
             explicit_z=ntbl_z + 74.5, embed_cm=0.5, solid=False)
    add_prop("CAV_R10_Nook_ToolHammer", "qry_hammer",        (6250.0, -5070.0), yaw=44.0,  scale=(1.08, 1.08, 1.08),
             explicit_z=ntbl_z + 74.5, embed_cm=0.5, solid=False)
    add_prop("CAV_R10_Nook_Stool",      "sm_oak_stool",      (6245.0, -5130.0), yaw=18.0,  scale=(1.0, 1.0, 1.0),
             embed_cm=1.0, mat_tag="mine_prop_harmonize", solid=True, check_clip=True, ground_bvh=duck_terr_bvh)
    add_prop("CAV_R10_Nook_Rope",       "qry_rope",          (6182.0, -5112.0), yaw=52.0,  scale=(1.06, 1.06, 1.06),
             embed_cm=0.8, mat_tag="cav_quixel", solid=False, ground_bvh=duck_terr_bvh)
    # Group B (Left Supply Corner: Quixel Crate + Leaning Burlap Sack touching crate + Shovel tucked beside crate)
    nk_cr_xy = (6092.0, -5095.0)
    add_prop("CAV_R10_Nook_CrateA",     "qx_crate_a",        nk_cr_xy, yaw=82.0,  scale=(1.0, 1.0, 1.0),
             embed_cm=1.0, mat_tag="cav_quixel", solid=True, check_clip=True, ground_bvh=duck_terr_bvh)
    nk_sk_xy = (6102.0, -5158.0)
    _, nk_sy, nk_sr = lean_pyr_toward(nk_sk_xy, nk_cr_xy, tilt_deg=11.0)
    add_prop("CAV_R10_Nook_Sack",       "qx_sack_burlap",    nk_sk_xy, yaw=nk_sy, pitch=0.0, roll=nk_sr, scale=(0.98, 0.98, 0.98),
             embed_cm=2.5, mat_tag="cav_quixel", solid=True, ground_bvh=duck_terr_bvh)
    add_prop("CAV_R10_Nook_Shovel",     "qry_shovel",        (6136.0, -5126.0), yaw=-32.0, scale=(1.12, 1.12, 1.12),
             embed_cm=1.0, solid=False, ground_bvh=duck_terr_bvh)
    # Group C (Right Barrel & Quench Corner: Quixel Barrel + Quench Tub + Quixel Bucket + Leaning Pickaxe & Prybar + Leaned Quixel Ladder)
    add_prop("CAV_R10_Nook_BarrelA",    "qx_barrel",         (6402.0, -5115.0), yaw=40.0,  scale=(0.96, 0.96, 0.96),
             embed_cm=1.0, mat_tag="cav_quixel", solid=True, check_clip=True, ground_bvh=duck_terr_bvh)
    add_prop("CAV_R10_Nook_QuenchTub",  "sm_cooling_barrel", (6430.0, -5192.0), yaw=-15.0, scale=(1.12, 1.12, 1.12),
             embed_cm=1.0, solid=True, check_clip=True, ground_bvh=duck_terr_bvh)
    add_prop("CAV_R10_Nook_Bucket",     "qry_bucket",        (6364.0, -5182.0), yaw=14.0,  scale=(0.86, 0.86, 0.86),
             embed_cm=1.0, mat_tag="cav_quixel", solid=True, check_clip=True, ground_bvh=duck_terr_bvh)
    add_prop("CAV_R10_Nook_Pickaxe",    "r9_pickaxe",        (6362.0, -5122.0), yaw=146.0, pitch=16.0, roll=0.0,
             scale=(1.05, 1.05, 1.05), embed_cm=1.5, mat_tag="mine_prop_harmonize", solid=False, ground_bvh=duck_terr_bvh)
    add_prop("CAV_R10_Nook_Prybar",     "qry_prybar",        (6316.0, -5172.0), yaw=28.0,  scale=(1.10, 1.10, 1.10),
             embed_cm=1.0, solid=False, ground_bvh=duck_terr_bvh)
    add_prop("CAV_R10_Nook_StepLadder", "lm_ladder",         (6432.0, -5022.0), yaw=-148.0, pitch=0.0, roll=-14.0,
             scale=(0.96, 0.96, 0.96), embed_cm=3.5, mat_tag="cav_quixel", solid=False, ground_bvh=duck_terr_bvh)

    # Stacked dark weathered-oak spare shoring timber log piles
    add_prop("CAV_R10_LogPile_SE",      "r10_shoring_log_pile", (5940.0, -6880.0), yaw=18.0,  scale=(0.86, 0.86, 0.86), embed_cm=6.0, solid=True, check_clip=True)
    add_prop("CAV_R10_LogPile_East",    "r10_shoring_log_pile", (6390.0, -5620.0), yaw=82.0,  scale=(0.82, 0.82, 0.82), embed_cm=6.0, solid=True, check_clip=True)

    # SW Flanking Exit Cohesive Supply Cluster (Quixel Barrel + Hand Truck + Quixel Crate + Leaning Jute Sack tightly grouped!)
    sw_bar_xy = (5045.0, -6845.0)
    add_prop("CAV_R10_SW_Barrel",       "qx_barrel",         sw_bar_xy, yaw=24.0, scale=(0.98, 0.98, 0.98),
             embed_cm=2.5, mat_tag="cav_quixel", solid=True, check_clip=True)
    add_prop("CAV_R10_SW_HandTruck",    "wh_hand_truck",     (5138.0, -6912.0), yaw=155.0, scale=(1.0, 1.0, 1.0),
             embed_cm=2.5, mat_tag="mine_prop_harmonize", solid=True, check_clip=True)
    sw_cr_xy = (5228.0, -6942.0)
    add_prop("CAV_R10_SW_Crate",        "qx_crate_b",        sw_cr_xy, yaw=-18.0, scale=(1.0, 1.0, 1.0),
             embed_cm=2.5, mat_tag="cav_quixel", solid=True, check_clip=True)
    sw_sk_xy = (5195.0, -6882.0)
    _, sw_sy, sw_sr = lean_pyr_toward(sw_sk_xy, sw_cr_xy, tilt_deg=14.0)
    add_prop("CAV_R10_SW_Sack",         "qx_sack_jute",      sw_sk_xy, yaw=sw_sy, pitch=0.0, roll=sw_sr,
             scale=(0.96, 0.96, 0.96), embed_cm=4.2, mat_tag="cav_quixel", solid=True)

    # 4k) Deep South Exit Mine Portal + Raised Portcullis Gate (mat_tag="mine_oak" -> matches unified weathered dark oak!)
    h_ex, _ = R8.bvh_ray_down(mine_terr_bvh, PORTAL_EXIT_XY[0], PORTAL_EXIT_XY[1], start_z=450.0)
    ex_z = h_ex.z if h_ex else FLOOR_Z
    hero_props.append({
        "label": "CAV_R10_DeepExit_TimberPortal", "key": "r9_mine_portal",
        "loc": [PORTAL_EXIT_XY[0], PORTAL_EXIT_XY[1], round(ex_z, 2)], "rot_pyr": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0], "mat_tag": "mine_oak", "solid": True, "cast_shadow": True, "affect_df": True,
        "tags": ["MineBranch.DeepShaft"],
    })
    hero_props.append({
        "label": "CAV_R10_DeepExit_Portcullis", "key": "r9_portcullis",
        "loc": [PORTAL_EXIT_XY[0], PORTAL_EXIT_XY[1] - 42.0, round(ex_z + 232.0, 2)], "rot_pyr": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
        "tags": ["DungeonRoomGate.Slot", "MineBranch.DeepShaft"],
    })

    # -------------------------------------------------------------------------
    # 5) Curated Grounded HISM Dark Wet Karst Boulders & Subtle Damp Moss Tufts
    #    Strict 17-pt flat-ground + 44% equator bury + mat_tag="mine_boulder" (ZERO neon-green boulders!)
    # -------------------------------------------------------------------------
    hism_instances = []
    rng = random.Random(20261201)

    def clear_of_structures(x, y, rad):
        if dist_to_walkways(x, y) < rad + 88.0:
            return False
        if (DECK_X0 - 60.0 - rad) <= x <= (DECK_X1 + 85.0 + rad) and (STEP_Y_BOT - 45.0 - rad) <= y <= (RAMP_Y_BOT + 45.0 + rad):
            return False
        if (6020.0 - rad) <= x <= (6520.0 + rad) and (-5300.0 - rad) <= y <= (-4960.0 + rad):
            return False
        if math.hypot(x - TURNTABLE_XY[0], y - TURNTABLE_XY[1]) < 245.0 + rad:
            return False
        if abs(x - 5550.0) < 115.0 + rad:
            return False
        if abs(y + 6100.0) < 110.0 + rad and 4950.0 <= x <= 6420.0:
            return False
        for sx, sy, sr, _ in solid_circles:
            if math.hypot(x - sx, y - sy) < sr + rad + 25.0:
                return False
        return True

    def place_mine_boulder(key, x, y, sc_min, sc_max):
        mm = get_meta(key)
        sc_xy = rng.uniform(sc_min, sc_max)
        sc_z  = sc_xy * rng.uniform(0.70, 0.86)
        scale = (sc_xy, sc_xy * rng.uniform(0.88, 1.14), sc_z)
        yaw = rng.uniform(-180.0, 180.0)
        rad = 0.50 * max(mm["max_cm"][0] - mm["min_cm"][0], mm["max_cm"][1] - mm["min_cm"][1]) * max(scale[0], scale[1])
        if not clear_of_structures(x, y, rad):
            return False
        if VDB.eval_point_sdf(x, y, FLOOR_Z + 42.0) > -(rad + 18.0):
            return False
        tzs = []
        for k in range(17):
            if k == 0:
                px, py = x, y
            else:
                a = 2.0 * math.pi * (k - 1) / 16.0
                px, py = x + rad * math.cos(a), y + rad * math.sin(a)
            th, _ = R8.bvh_ray_down(mine_terr_bvh, px, py, start_z=450.0)
            if th is None:
                return False
            tzs.append(th.z)
        t_min, t_max = min(tzs), max(tzs)
        if (t_max - t_min) > 13.5 or t_min < FLOOR_Z - 14.0:
            return False
        h_cm = (mm["max_cm"][2] - mm["min_cm"][2]) * scale[2]
        embed = max(18.0, 0.44 * h_cm)
        origin = R8.compute_centered_origin((x, y, t_min), yaw, scale, mm["min_cm"], mm["max_cm"], "bottom", embed)
        hism_instances.append({
            "key": key, "loc": [round(v, 2) for v in origin],
            "rot_pyr": [0.0, round(yaw, 2), 0.0], "scale": [round(v, 3) for v in scale],
            "mat_tag": "mine_boulder", "solid": True, "cast_shadow": True,
        })
        solid_circles.append((x, y, rad * 0.90, f"Mine01_Boulder_{len(hism_instances)}"))
        return True

    boulder_seeds = [
        ("boulder_mossy_wet", 5020.0, -4920.0, 0.44, 0.58),  # Tucked cleanly into NW corner out of hero foreground!
        ("r8_mossy_boulder",  5840.0, -4980.0, 0.48, 0.64),
        ("boulder_mossy_wet", 6480.0, -5340.0, 0.54, 0.70),
        ("r8_mossy_boulder",  6480.0, -6580.0, 0.54, 0.70),
        ("boulder_mossy_wet", 6160.0, -7040.0, 0.52, 0.68),
        ("r8_mossy_boulder",  5220.0, -7140.0, 0.50, 0.66),
        ("boulder_mossy_wet", 5200.0, -6480.0, 0.44, 0.58),
        ("r8_mossy_boulder",  6140.0, -6460.0, 0.44, 0.60),
        ("boulder_mossy_wet", 5880.0, -6660.0, 0.44, 0.58),
        ("r8_mossy_boulder",  5240.0, -5600.0, 0.42, 0.56),
        ("boulder_mossy_wet", 5780.0, -5220.0, 0.44, 0.58),
        ("r8_mossy_boulder",  6420.0, -5940.0, 0.46, 0.62),
        ("boulder_mossy_wet", 5840.0, -7120.0, 0.48, 0.62),
        ("r8_mossy_boulder",  5260.0, -6820.0, 0.44, 0.58),
    ]
    b_ok = 0
    for bkey, bx, by, s0, s1 in boulder_seeds:
        for _ in range(20):
            if place_mine_boulder(bkey, bx + rng.uniform(-75.0, 75.0), by + rng.uniform(-75.0, 75.0), s0, s1):
                b_ok += 1
                break

    mm_moss = get_meta("moss_icelandic_cluster")
    moss_ok = 0
    for _ in range(360):
        if moss_ok >= 16:
            break
        mx = rng.uniform(4960.0, 6620.0)
        my = rng.uniform(-7060.0, -4960.0)
        r_norm = math.hypot((mx - MINE_CTR[0]) / 1280.0, (my - MINE_CTR[1]) / 1080.0)
        if r_norm < 0.58 or r_norm > 0.90:
            continue
        if (DECK_X0 - 40.0) <= mx <= (DECK_X1 + 120.0) and (STEP_Y_BOT - 60.0) <= my <= (RAMP_Y_BOT + 60.0):
            continue
        if math.hypot(mx - TURNTABLE_XY[0], my - TURNTABLE_XY[1]) < 340.0:
            continue
        if abs(mx - 5550.0) < 195.0 or (abs(my + 6100.0) < 195.0 and 4940.0 <= mx <= 6450.0):
            continue
        if math.hypot(mx - 6210.0, my + 6225.0) < 260.0:
            continue
        if 5950.0 <= mx <= 6560.0 and -5320.0 <= my <= -4940.0:
            continue
        sc = rng.uniform(0.24, 0.40)
        yaw = rng.uniform(-180.0, 180.0)
        res = R8.solve_5pt_grounded(mine_terr_bvh, (mx, my), yaw, (sc, sc, sc * 0.48),
                                    mm_moss["min_cm"], mm_moss["max_cm"],
                                    embed_cm=5.5, foot_frac=0.86, max_drop_cm=5.0, min_nz=0.86,
                                    align_normal_factor=0.35, start_z=450.0)
        if res is None:
            continue
        origin, rot_pyr, _ = res
        mmat = R8.ue_transform_matrix(origin, rot_pyr, (sc, sc, sc * 0.48))
        mx0, mx1 = mm_moss["min_cm"][0], mm_moss["max_cm"][0]
        my0, my1 = mm_moss["min_cm"][1], mm_moss["max_cm"][1]
        mz0 = mm_moss["min_cm"][2]
        m_float = False
        for fx in (0.1, 0.5, 0.9):
            for fy in (0.1, 0.5, 0.9):
                wp = mmat @ Vector((lerp(mx0, mx1, fx), lerp(my0, my1, fy), mz0 + 2.0))
                th, _ = R8.bvh_ray_down(mine_terr_bvh, wp.x, wp.y, start_z=450.0)
                if th is None or (wp.z - th.z) > 2.2:
                    m_float = True
                    break
            if m_float:
                break
        if m_float or origin[2] < FLOOR_Z - 16.0:
            continue
        hism_instances.append({
            "key": "moss_icelandic_cluster",
            "loc": [round(v, 2) for v in origin], "rot_pyr": [round(v, 2) for v in rot_pyr],
            "scale": [round(sc, 3), round(sc, 3), round(sc * 0.48, 3)],
            "mat_tag": "default", "solid": False, "cast_shadow": False,
        })
        moss_ok += 1

    print(f"[MINE01-HISM] boulders={b_ok} moss={moss_ok} total={len(hism_instances)}")

    # -------------------------------------------------------------------------
    # 6) ZERO Light Fixtures — Balanced AAA Subterranean Wet-Slate Bounce Fills!
    #    Harmonizes with Scene 1 & Split Room (mean ~ 32..44, p95 ~ 78..105, Luma>240 = 0.00%!)
    #    Clean cool-neutral wet limestone on walls/vault + subtle warm-stone bounce on oak structures!
    # -------------------------------------------------------------------------
    bounce_lights = [
        # (label, loc, intensity, radius, k_exp, rgb)
        ("CAV_R10_Bounce_EntryAditMid",   (5550.0, -4560.0, 275.0), 3.70, 1850.0, 3.0, (186, 188, 190)),
        ("CAV_R10_Bounce_EntryMouth",     (5550.0, -5120.0, 480.0), 3.95, 2250.0, 2.9, (182, 188, 196)),
        ("CAV_R10_Bounce_TurntableCtr",   (5550.0, -6100.0, 580.0), 4.45, 2850.0, 2.8, (184, 190, 196)),
        ("CAV_R10_Bounce_VaultCeiling",   (5550.0, -6100.0, 900.0), 5.65, 3400.0, 2.7, (176, 186, 198)),
        ("CAV_R10_Bounce_WestMezzanine",  (4720.0, -6040.0, 380.0), 5.25, 2200.0, 2.9, (198, 192, 184)),
        ("CAV_R10_Bounce_WestDeckUpper",  (4680.0, -6180.0, 340.0), 5.10, 1800.0, 2.9, (196, 190, 182)),
        ("CAV_R10_Bounce_WestRampNW",     (4740.0, -5140.0, 360.0), 3.70, 1750.0, 2.9, (192, 188, 182)),
        ("CAV_R10_Bounce_EastOreFace",    (6340.0, -6020.0, 480.0), 5.65, 2450.0, 2.7, (182, 190, 198)),
        ("CAV_R10_Bounce_EastCartB",      (6180.0, -6220.0, 320.0), 4.25, 1800.0, 2.9, (186, 192, 198)),
        ("CAV_R10_Bounce_NookNE",         (6220.0, -5160.0, 340.0), 4.85, 1750.0, 2.8, (194, 190, 182)),
        ("CAV_R10_Bounce_SouthExitArch",  (5550.0, -7140.0, 380.0), 4.45, 1950.0, 2.9, (178, 186, 196)),
        ("CAV_R10_Bounce_SouthExitDeep",  (5550.0, -7680.0, 250.0), 3.15, 1450.0, 3.0, (168, 178, 190)),
    ]

    # -------------------------------------------------------------------------
    # 7) Full Cross-Room Walkability, Headroom, Slope & OBB Overlap Audit!
    # -------------------------------------------------------------------------
    walk_holes, walk_blocks, max_slope, max_step_dz, min_headroom = 0, 0, 0.0, 0.0, 9999.0
    hole_pts, block_pts, low_hr_pt, max_slope_pt = [], [], None, None
    checked_pts = 0
    for pi, pl in enumerate(MINE_WALK_PATHS):
        prev_z, prev_xy = None, None
        for i in range(len(pl) - 1):
            a, b = pl[i], pl[i + 1]
            seg_len = math.hypot(b[0] - a[0], b[1] - a[1])
            steps = max(4, int(seg_len / 55.0))
            for k in range(steps + 1):
                t = k / steps
                px, py = lerp(a[0], b[0], t), lerp(a[1], b[1], t)
                checked_pts += 1
                hf, _ = R8.bvh_ray_down(walk_surf_bvh, px, py, start_z=450.0)
                if hf is None or hf.z < -40.0:
                    walk_holes += 1
                    hole_pts.append([pi, round(px, 1), round(py, 1), round(hf.z, 1) if hf else None])
                    continue
                if prev_z is not None:
                    dxy = math.hypot(px - prev_xy[0], py - prev_xy[1])
                    dz = abs(hf.z - prev_z)
                    if dxy > 5.0:
                        on_sw_stairs = (STEP_X0 - 20.0 <= px <= STEP_X1 + 20.0 and STEP_Y_BOT - 65.0 <= py <= STEP_Y_TOP + 65.0)
                        if on_sw_stairs:
                            max_step_dz = max(max_step_dz, dz)
                        else:
                            sl = math.degrees(math.atan2(dz, dxy))
                            if sl > max_slope:
                                max_slope = sl
                                max_slope_pt = [pi, round(px, 1), round(py, 1), round(prev_z, 1), round(hf.z, 1), round(dxy, 1)]
                hc, _ = R8.bvh_ray_up(full_bvh, px, py, start_z=hf.z + 40.0, max_dist=2000.0)
                if hc is not None:
                    hr = hc.z - hf.z
                    if hr < min_headroom:
                        min_headroom = hr
                        low_hr_pt = [pi, round(px, 1), round(py, 1), round(hf.z, 1), round(hc.z, 1)]
                if prev_xy is not None:
                    dvec = Vector((px - prev_xy[0], py - prev_xy[1], 0.0))
                    if dvec.length > 5.0:
                        wh, _, _, wd = wall_bvh.ray_cast(Vector((prev_xy[0], prev_xy[1], prev_z + 100.0)), dvec.normalized(), dvec.length)
                        if wh is not None and wd < dvec.length - 1.0:
                            walk_blocks += 1
                            block_pts.append([pi, round(px, 1), round(py, 1), round(wh.x, 1), round(wh.y, 1), round(wh.z, 1)])
                prev_z, prev_xy = hf.z, (px, py)
    print(f"[MINE01-DIAG] holes={hole_pts[:6]} blocks={block_pts[:6]} low_hr={low_hr_pt} max_slope_pt={max_slope_pt}")

    obb_overlaps = []
    for i in range(len(prop_obbs)):
        la, pa, za0, za1 = prop_obbs[i]
        for j in range(i + 1, len(prop_obbs)):
            lb, pb, zb0, zb1 = prop_obbs[j]
            if za1 < zb0 + 2.0 or zb1 < za0 + 2.0:
                continue
            if R8.obb_overlap_cm(pa, za0, za1, pb, zb0, zb1, pad_cm=2.0) > 0.0:
                obb_overlaps.append([la, lb])

    audit = {
        "dome_checked": dome_checked,
        "dome_open_pts": len(dome_open),
        "sphere_360_rays": sphere_total,
        "sphere_open_void": sphere_open_void,
        "sphere_backface_hollow": sphere_backface_hollow,
        "walk_checked_pts": checked_pts,
        "walk_holes": walk_holes,
        "walk_wall_blocks": walk_blocks,
        "max_walk_slope_deg": round(max_slope, 2),
        "max_stair_step_dz_cm": round(max_step_dz, 1),
        "min_headroom_cm": round(min_headroom, 1),
        "prop_obb_overlaps": len(obb_overlaps),
        "prop_obb_overlap_pairs": obb_overlaps,
        "light_fixtures_count": 0,
    }
    print(f"[MINE01-AUDIT] {json.dumps(audit)}")
    if walk_holes > 0 or walk_blocks > 0 or obb_overlaps:
        raise RuntimeError(f"Mine Room 01 self-audit FAILED: {audit}")

    plan = {
        "batch": "QuarryCavern-R10-MineRoom01",
        "room_name": "矿工一区 · 轨道转盘采掘厅 (MineHall_01)",
        "mine_center_xy": list(MINE_CTR),
        "floor_z": FLOOR_Z,
        "entry_z": ENTRY_Z,
        "deck_z": DECK_Z,
        "terrain_fbx": str(R10_SRC / "SM_CAV_R10_Mine01Terrain.fbx"),
        "terrain_bounds": terrain_bounds,
        "kit_metas": kit_metas,
        "reused_mesh_map": r10_reused_map,
        "wall_cliffs": wall_cliffs,
        "ceiling_cliffs": ceiling_cliffs,
        "hero_props": hero_props,
        "hism_instances": hism_instances,
        "bounce_lights": [
            {"label": lbl, "loc": list(loc), "intensity": inten, "radius": rad, "falloff_exp": kexp, "rgb": list(rgb)}
            for lbl, loc, inten, rad, kexp, rgb in bounce_lights
        ],
        "audit": audit,
    }
    PLAN_JSON.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"MINE01_BLENDER_SOLVE_OK | walls={len(wall_cliffs)} ceil={len(ceiling_cliffs)} props={len(hero_props)} hism={len(hism_instances)} -> {PLAN_JSON}")


if __name__ == "__main__":
    main()
