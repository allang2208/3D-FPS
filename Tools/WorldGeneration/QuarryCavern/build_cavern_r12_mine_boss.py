"""Blender 5.1 Room 5 — Mine Boss Arena ("深核巨窟 · 断脉矿炉领主殿", R12_MineBossArena)
2K-Relief Ground Heightmap, Hero Sculptural Kit Assembly & Full BVH-Grounded Scene Solver.

Generates:
  - SM_CAV_R12_BossArenaTerrain.fbx + R12_BossArenaTerrain_Hillshade.png (2K-relief heightmap, 0.0cm North seam!)
  - All 9 R12 Hero & Architectural FBX kits via sculpt_cavern_r12_kits.py
  - r12-mine-boss-plan.json (consumed by build_cavern_r12_mine_import.py & author_quarry_cavern_r8_camp.py)

Spacious Boss Amphitheater Geometry (Approved Design):
  - Colossal Enclosed OpenVDB Dome: 58m x 56m x 24.5m (SM_CAV_VDB_Room5_MineBoss, ZERO daylight!)
  - Playable Combat Floor: 40m x 38m (~1,180 m^2 — 2.2x Mine Room 02!) at Z=-420 cm with ±12cm karst swells
  - Unobstructed Ø26m Central Combat Core + Flush Ø18.4m Forge-Stone Ring
  - 4 Symmetrical Monumental Octagonal Cover Pillars on R=14.85m ring (16-19m lanes, 5.5m perimeter kiting ring)
  - Recessed E/W Perimeter Seepage Moats strictly behind low cut-stone retaining curbs + High Broken Cliff Galleries
  - South 14m Low 3-Step Boss Dais (+36cm to Z=-384) + 15.5m Fractured Sapphire-Vein Cliff Monolith + 5.8m Crusher Wheel + 6 Giant Chains
  - SE 3.4m x 3.2m Reward Portcullis Gate (DungeonBoss.RewardGate) -> 12m x 11m Ancient Quarry Reward Vault (Chest + Return Portal)
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

TOOLS_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import build_cavern_r8_camp_and_terrain as R8
import build_cavern_vdb_shell as VDB
import cavern_heightmap_disp as HMD
import sculpt_cavern_r11_kits as K11
import sculpt_cavern_r12_kits as K12

R8_SRC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R8_CampGrotto")
R9_SRC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R9_SplitRoom")
R10_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R10_MineRoom01")
R11_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R11_MineRoom02")
R12_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R12_MineBossArena")
R12_SRC.mkdir(parents=True, exist_ok=True)
PLAN_JSON = R12_SRC / "r12-mine-boss-plan.json"

BOSS_CTR_X   = K12.BOSS_CTR_X
BOSS_CTR_Y   = K12.BOSS_CTR_Y
NORTH_GATE_Z = K12.NORTH_GATE_Z
ARENA_Z      = K12.ARENA_Z
MOAT_Z       = K12.MOAT_Z
MOAT_WATER_Z = K12.MOAT_WATER_Z
DAIS_Z       = K12.DAIS_Z


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# -----------------------------------------------------------------------------
# 1) Boss Arena 2K-Relief Ground Heightmap Evaluator (4-Channel Vertex Colors for M_CAV_R10_MineFloor!)
#    R = Compacted Dark Charcoal-Slate Combat Floor
#    G = Crushed Limestone Rail Ballast & Pillar Foundation Collars
#    B = Damp Seepage Moisture (Moats, Low Hollows & Monolith Base)
#    A = Hewn Karst Bedrock Outcrops & Outer Cliff Skirt
# -----------------------------------------------------------------------------
def evaluate_boss_arena_terrain(x: float, y: float):
    w_huge  = R8.fbm2(x * 0.00046 + 4.3, y * 0.00046 - 2.9)
    w_macro = R8.fbm2(x * 0.00115 - 5.1, y * 0.00115 + 6.2)
    w_med   = R8.fbm2(x * 0.00360 + 2.4, y * 0.00360 - 4.7)
    w_fine  = R8.fbm2(x * 0.01150 - 3.8, y * 0.01150 + 1.9)
    strata_t = (x * 0.58 - y * 0.81) * 0.0017 + w_macro * 1.35
    strata_ridge = (1.0 - abs(math.sin(strata_t))) ** 1.65 - 0.36

    # Default outer rock skirt elevation
    z = ARENA_Z + 16.0 * w_macro + 6.0 * w_med
    m_shale, m_ballast, m_wet, m_rock = 0.22, 0.0, 0.16, 0.78

    # A) Main 58m x 56m Boss Amphitheater Floor (40m x 38m dry playable arena + recessed E/W seepage moats!)
    dx = (x - BOSS_CTR_X) / 2920.0
    dy = (y - BOSS_CTR_Y) / 2820.0
    r_dome = math.hypot(dx, dy)
    m_dome = 1.0 - smoothstep(0.92, 1.15, r_dome)
    if m_dome > 0.001:
        r_arena = math.hypot((x - BOSS_CTR_X) / 1980.0, (y - BOSS_CTR_Y) / 1880.0)
        # Gentle broad geological undulations (±11 cm in arena -> tactile & atmospheric, NEVER trips boss combat!)
        undul = (
            12.0 * w_huge
            + 8.5 * w_macro
            + 6.5 * strata_ridge
            + 2.4 * w_med
            + 0.45 * w_fine
        )
        z_h = ARENA_Z + clamp(undul, -10.5, 13.5)

        # Calm central Ø18.8m Forge-Ring zone gently so the flush stone-iron ring sits 100% crisp & trip-free!
        r_ctr = math.hypot(x - BOSS_CTR_X, y - BOSS_CTR_Y)
        m_ring_calm = 1.0 - smoothstep(820.0, 1080.0, r_ctr)
        z_h = lerp(z_h, ARENA_Z + 2.2 * w_huge + 1.2 * w_med, m_ring_calm * 0.78)

        # Calm South Boss Dais footprint (Y=-17620..-18950, |X-5550|<760) cleanly to ARENA_Z so 3 steps sit flush!
        d_dais = math.hypot(x - K12.DAIS_CTR_XY[0], y - K12.DAIS_CTR_XY[1])
        m_dais = 1.0 - smoothstep(660.0, 860.0, d_dais)
        z_h = lerp(z_h, ARENA_Z + 1.5 * w_med, m_dais * 0.85)

        # Organic compacted-shale foundation collar berms hugging the 4 Monumental Cover Pillar plinths!
        berm_w = 0.0
        for px, py in K12.PILLAR_XY:
            ang = math.atan2(y - py, x - px)
            rad_jit = 20.0 * math.sin(ang * 3.0 + px * 0.01) + 10.0 * w_med
            dp = math.hypot(x - px, y - py) + rad_jit
            m_pb = 1.0 - smoothstep(115.0, 265.0, dp)
            if m_pb > 0.001:
                z_h += m_pb * (13.0 + 4.5 * max(0.0, w_med))
                berm_w = max(berm_w, m_pb)

        # Recessed Perimeter Seepage Moats strictly OUTSIDE the 40m x 38m octagonal retaining curb (East & West flanks!)
        # Never dip under North Tunnel mouth, South Boss Dais, or SE Reward Gate approach!
        in_moat_ring = smoothstep(1.01, 1.08, r_arena) * (1.0 - smoothstep(1.36, 1.48, r_arena))
        clear_north = 1.0 - (smoothstep(-14680.0, -14350.0, y) * (1.0 - smoothstep(380.0, 620.0, abs(x - BOSS_CTR_X))))
        clear_south = 1.0 - ((1.0 - smoothstep(-18150.0, -17750.0, y)) * (1.0 - smoothstep(920.0, 1280.0, abs(x - BOSS_CTR_X))))
        clear_se_gate = 1.0 - ((1.0 - smoothstep(-18380.0, -17950.0, y)) * (1.0 - smoothstep(320.0, 560.0, abs(x - K12.REWARD_GATE_XY[0]))))
        m_moat = in_moat_ring * clear_north * clear_south * clear_se_gate
        if m_moat > 0.001:
            z_moat = MOAT_Z + 6.0 * w_med + 2.0 * w_fine
            z_h = lerp(z_h, z_moat, m_moat)
            m_wet = max(m_wet, 0.96 * m_moat)
            m_rock = max(m_rock, 0.80 * m_moat)

        z = lerp(z, z_h, m_dome)
        in_a = 1.0 - smoothstep(0.95, 1.08, r_arena)
        low_hollow = smoothstep(-2.0, -10.0, z_h - ARENA_Z)
        high_ridge = smoothstep(4.0, 12.0, z_h - ARENA_Z)
        m_shale   = max(m_shale, in_a * (0.74 + 0.14 * max(0.0, w_med) - 0.24 * high_ridge) * (1.0 - 0.65 * m_moat))
        m_ballast = max(m_ballast, in_a * max(berm_w * 0.82, smoothstep(0.20, 0.65, w_med) * 0.22))
        m_wet     = max(m_wet, in_a * clamp(0.18 + 0.50 * low_hollow + 0.26 * berm_w, 0.10, 0.82))
        m_rock    = clamp(max(m_rock * (1.0 - in_a * 0.68), in_a * (0.20 + 0.50 * high_ridge + 0.55 * berm_w)), 0.0, 1.0)

    # B) North Approach Timbered Haulage Tunnel & Entry Rail Bed (Y=-12500..-14780, Z=-360 -> -420 cm!)
    #    Holds cleanly at Z=-360 across R11's entire South tail (Y=-12500..-13560 -> ZERO double-floor shelf!),
    #    then slopes gently (-3.3 deg) from Y=-13560 (-360) down to Y=-14650 (-420) with wide smooth feathering!
    d_nt, lat_nt, _, _, _, _ = R8.query_polyline_signed(x, y, [(BOSS_CTR_X, -12500.0), (BOSS_CTR_X, -14820.0)])
    m_nt_w = 1.0 - smoothstep(235.0, 460.0, d_nt)
    m_nt_y = smoothstep(-14920.0, -14420.0, y)
    m_nt = m_nt_w * m_nt_y
    if m_nt > 0.001:
        t_sl = 1.0 - smoothstep(-14650.0, -13560.0, y)
        rut_n = math.exp(-((abs(lat_nt) - 48.0) / 28.0) ** 2) * 0.45
        z_nt = lerp(NORTH_GATE_Z, ARENA_Z, t_sl) - 1.4 * rut_n + 1.1 * w_med + 0.3 * w_fine
        z = lerp(z, z_nt, m_nt)
        m_shale = max(m_shale, m_nt * 0.86)
        m_ballast = max(m_ballast, (1.0 - smoothstep(72.0, 138.0, abs(lat_nt))) * m_nt * 0.88)
        m_wet = max(m_wet, m_nt * (0.22 + 0.28 * rut_n))

    # C) South-East Reward Gate Approach & Ancient Quarry Reward Vault (X=5880..7040, Y=-18380..-20140, Z=-420 -> -384!)
    d_rv = math.hypot((x - K12.REWARD_VAULT_XY[0]) / 640.0, (y - K12.REWARD_VAULT_XY[1]) / 610.0)
    m_rv = 1.0 - smoothstep(0.86, 1.12, d_rv)
    d_rg, _, _, _, _, _ = R8.query_polyline_signed(x, y, [(6400.0, -18360.0), (6460.0, -19240.0)])
    m_rg = (1.0 - smoothstep(190.0, 320.0, d_rg)) * (1.0 - smoothstep(-18420.0, -18220.0, y))
    m_vault = max(m_rv, m_rg)
    if m_vault > 0.001:
        t_up = 1.0 - smoothstep(-18640.0, -18340.0, y)
        z_v = lerp(ARENA_Z, DAIS_Z, t_up) + 2.2 * w_med + 0.4 * w_fine
        z = lerp(z, z_v, m_vault)
        m_shale = max(m_shale, m_vault * 0.80)
        m_wet = max(m_wet, m_vault * 0.32)

    r_col = clamp(m_shale, 0.0, 1.0)
    g_col = clamp(m_ballast, 0.0, 1.0)
    b_col = clamp(m_wet, 0.0, 1.0)
    a_col = clamp(max(m_rock * 0.82, (1.0 - max(r_col, g_col)) * 0.30), 0.0, 1.0)
    return z, (r_col, g_col, b_col, a_col)


def build_boss_arena_terrain_mesh(fbx_path: Path, mine02_terr_bvh=None):
    x0, x1 = 2400.0, 8700.0      # 63.0 m wide
    y0, y1 = -20220.0, -12520.0  # 77.0 m deep
    nx, ny = 420, 512            # ~15.0 cm vertex spacing (~430k tris, crisp 2K heightmap relief!)

    xs = np.linspace(x0, x1, nx + 1, dtype=np.float32)
    ys = np.linspace(y0, y1, ny + 1, dtype=np.float32)
    xx, yy = np.meshgrid(xs, ys)

    z_base = np.empty((ny + 1, nx + 1), dtype=np.float32)
    vc_arr = np.empty((ny + 1, nx + 1, 4), dtype=np.float32)
    for iy in range(ny + 1):
        y = float(ys[iy])
        for ix in range(nx + 1):
            x = float(xs[ix])
            z0, col = evaluate_boss_arena_terrain(x, y)
            z_base[iy, ix] = z0
            vc_arr[iy, ix, 0] = col[0]
            vc_arr[iy, ix, 1] = col[1]
            vc_arr[iy, ix, 2] = col[2]
            vc_arr[iy, ix, 3] = col[3]

    def _np_ss(e0, e1, v):
        t = np.clip((v - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    r_a = np.hypot((xx - BOSS_CTR_X) / 1980.0, (yy - BOSS_CTR_Y) / 1880.0)
    amp = 0.48 + 0.46 * _np_ss(0.68, 1.05, r_a)
    # Calm central Forge-Ring, Boss Dais, North Tunnel/Ramp seam & SE Vault floor for crisp flush stone contact (<22 deg slope!)
    ring_calm = 1.0 - _np_ss(780.0, 1080.0, np.hypot(xx - BOSS_CTR_X, yy - BOSS_CTR_Y))
    dais_calm = 1.0 - _np_ss(650.0, 860.0, np.hypot(xx - K12.DAIS_CTR_XY[0], yy - K12.DAIS_CTR_XY[1]))
    nt_calm = _np_ss(-14820.0, -13600.0, yy) * (1.0 - _np_ss(220.0, 480.0, np.abs(xx - BOSS_CTR_X)))
    rv_calm = 1.0 - _np_ss(480.0, 680.0, np.hypot(xx - K12.REWARD_VAULT_XY[0], yy - K12.REWARD_VAULT_XY[1]))
    amp = amp * (1.0 - 0.78 * np.maximum.reduce([ring_calm, dais_calm, nt_calm, rv_calm]))

    rubble_bias = np.clip(0.32 + 0.34 * _np_ss(0.58, 1.02, r_a), 0.24, 0.74)
    rel = HMD.evaluate_world_height_relief_grid(
        xx, yy, amp_scale=amp, rubble_bias=rubble_bias,
        macro_cm=7.2, meso_cm=1.5, fine_cm=0.35,
    )
    z_final = z_base + rel["dz_cm"]
    # Guarantee dry playable 40m x 38m combat floor NEVER dips below MOAT_WATER_Z + 22 cm (-434 cm)!
    dry_mask = r_a <= 0.99
    z_final = np.where(dry_mask, np.maximum(z_final, MOAT_WATER_Z + 22.0), z_final)

    # Seamless 0.0 cm North Handoff over R11's ENTIRE South Exit tail (Y = -12520 .. -13560)!
    # Keeps R12 +1.2 cm proud across Y=-12660..-13560 so R11's terrain NEVER pokes through, while tucking flush
    # under R11 right at the DeepCore Portcullis threshold (Y=-12520..-12620) -> 0.0 cm step!
    if mine02_terr_bvh is not None:
        for iy in range(ny + 1):
            y = float(ys[iy])
            if y < -13580.0 or y > -12515.0:
                continue
            in_cor = (1.0 - smoothstep(-12660.0, -12560.0, y)) * smoothstep(-13580.0, -13500.0, y)
            under_m2 = smoothstep(-12600.0, -12525.0, y)
            for ix in range(nx + 1):
                x = float(xs[ix])
                if abs(x - BOSS_CTR_X) > 380.0:
                    continue
                h2, _ = R8.bvh_ray_down(mine02_terr_bvh, x, y, start_z=150.0)
                if h2 is None:
                    continue
                if under_m2 > 0.001:
                    z_final[iy, ix] = lerp(float(z_final[iy, ix]), h2.z - 2.5, under_m2)
                elif in_cor > 0.001:
                    z_final[iy, ix] = max(float(z_final[iy, ix]), h2.z + 1.4 * in_cor)

    HMD.save_terrain_heightmap_artifacts(
        "R12_BossArenaTerrain", z_final, rel["dz_cm"], (x1 - x0) / nx, (y1 - y0) / ny,
    )

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    vgrid = [[None] * (nx + 1) for _ in range(ny + 1)]
    for iy in range(ny + 1):
        yb = -float(ys[iy]) * 0.01
        for ix in range(nx + 1):
            xb = float(xs[ix]) * 0.01
            zb = float(z_final[iy, ix]) * 0.01
            vgrid[iy][ix] = bm.verts.new((xb, yb, zb))
    bm.verts.ensure_lookup_table()
    for iy in range(ny):
        for ix in range(nx):
            f = bm.faces.new((vgrid[iy][ix], vgrid[iy + 1][ix], vgrid[iy + 1][ix + 1], vgrid[iy][ix + 1]))
            f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()

    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")
    dx_step = (x1 - x0) / nx
    dy_step = (y1 - y0) / ny
    for f in bm.faces:
        for lp in f.loops:
            ux = lp.vert.co.x * 100.0
            uy = -lp.vert.co.y * 100.0
            lp[uv_lay].uv = (ux / 400.0, uy / 400.0)
            ix = int(clamp(round((ux - x0) / dx_step), 0, nx))
            iy = int(clamp(round((uy - y0) / dy_step), 0, ny))
            c = vc_arr[iy, ix]
            lp[col_lay] = (float(c[0]), float(c[1]), float(c[2]), float(c[3]))

    me = bpy.data.meshes.new("SM_CAV_R12_BossArenaTerrain")
    bm.to_mesh(me)
    bm.free()
    mat = bpy.data.materials.new("M_CAV_R10_MineFloor")
    me.materials.append(mat)
    me.update()

    obj = bpy.data.objects.new("SM_CAV_R12_BossArenaTerrain", me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )

    verts_ue = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    me.calc_loop_triangles()
    tris_ue = [(t.vertices[0], t.vertices[2], t.vertices[1]) for t in me.loop_triangles]
    mn = [round(min(v[i] for v in verts_ue), 2) for i in range(3)]
    mx = [round(max(v[i] for v in verts_ue), 2) for i in range(3)]
    print(f"[R12-TERRAIN] Exported {fbx_path.name} | tris={len(tris_ue):,} | bounds={mn}..{mx}")
    return BVHTree.FromPolygons(verts_ue, tris_ue), {"min_cm": mn, "max_cm": mx}


def main():
    import os
    # 1) Load OpenVDB Room 5 chunk BVH & R11 Terrain BVH for exact seam + ceiling raycast grounding!
    vdb_v, vdb_t = VDB.load_vdb_chunks_ue(("SM_CAV_VDB_Room4_Mine02", "SM_CAV_VDB_Room5_MineBoss"))
    vdb_bvh = BVHTree.FromPolygons(vdb_v, vdb_t)

    if os.environ.get("R12_ONLY_VAULT_CHEST", "0") == "1":
        plan_path = R12_SRC / "r12-mine-boss-plan.json"
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        def sample_z_fast(x: float, y: float) -> float:
            return evaluate_boss_arena_terrain(x, y)[0]
        for kkey, fname, fn in [
            ("r12_reward_vault_kit", "SM_CAV_R12_RewardGateArchAndVault.fbx", lambda p: K12.sculpt_reward_gate_and_vault(p, sample_z_fast, vdb_bvh)),
            ("r12_boss_chest",       "SM_CAV_R12_BossTreasureChest.fbx",      lambda p: K12.sculpt_boss_treasure_chest(p)),
            ("r12_chest_aura",       "SM_CAV_R12_ChestGoldAura.fbx",          lambda p: K12.sculpt_chest_gold_aura(p)),
        ]:
            meta, _ = fn(R12_SRC / fname)
            plan["kit_metas"][kkey] = meta
        plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"R12_VAULT_CHEST_BLENDER_OK -> {plan_path}")
        return

    m2_terr_fbx = R11_SRC / "SM_CAV_R11_Mine02Terrain.fbx"
    m2_bvh = None
    if m2_terr_fbx.exists():
        mv, mt = K11.load_fbx_ue_mesh(m2_terr_fbx)
        m2_bvh = BVHTree.FromPolygons(mv, mt)

    # 2) Build Boss Arena 2K-Relief Heightmap Terrain
    terr_fbx = R12_SRC / "SM_CAV_R12_BossArenaTerrain.fbx"
    boss_terr_bvh, terr_bounds = build_boss_arena_terrain_mesh(terr_fbx, mine02_terr_bvh=m2_bvh)

    def sample_z(x: float, y: float) -> float:
        hp, _ = R8.bvh_ray_down(boss_terr_bvh, x, y, start_z=400.0)
        if hp is not None:
            return hp.z
        return evaluate_boss_arena_terrain(x, y)[0]

    # 3) Sculpt & Export All 9 R12 Architectural & Hero Landmark FBX Kits!
    kit_metas = {}
    kit_specs = [
        ("r12_north_approach",   "SM_CAV_R12_NorthApproachGallery.fbx",   lambda p: K12.sculpt_north_approach_gallery(p, sample_z)),
        ("r12_entry_rails",      "SM_CAV_R12_EntryRailTerminus.fbx",      lambda p: K12.sculpt_entry_rail_terminus(p, sample_z)),
        ("r12_arena_ring_curb",  "SM_CAV_R12_ArenaRingAndCurb.fbx",       lambda p: K12.sculpt_arena_ring_and_curb(p, sample_z)),
        ("r12_four_pillars",     "SM_CAV_R12_FourCoverPillars.fbx",       lambda p: K12.sculpt_four_cover_pillars(p, sample_z, vdb_bvh)),
        ("r12_south_boss_dais",  "SM_CAV_R12_SouthBossDais.fbx",          lambda p: K12.sculpt_south_boss_dais(p, sample_z)),
        ("r12_south_monolith",   "SM_CAV_R12_SouthFracturedMonolith.fbx", lambda p: K12.sculpt_south_fractured_monolith(p, sample_z)),
        ("r12_crusher_chains",   "SM_CAV_R12_RuinedCrusherAndChains.fbx", lambda p: K12.sculpt_ruined_crusher_and_chains(p, sample_z, vdb_bvh)),
        ("r12_high_galleries",   "SM_CAV_R12_HighBrokenGalleries.fbx",    lambda p: K12.sculpt_high_broken_galleries(p, sample_z, vdb_bvh)),
        ("r12_reward_vault_kit", "SM_CAV_R12_RewardGateArchAndVault.fbx", lambda p: K12.sculpt_reward_gate_and_vault(p, sample_z, vdb_bvh)),
        ("r12_reward_portcullis","SM_CAV_R12_RewardPortcullisLeaf.fbx",   lambda p: K12.sculpt_reward_portcullis_leaf(p)),
        ("r12_boss_chest",       "SM_CAV_R12_BossTreasureChest.fbx",      lambda p: K12.sculpt_boss_treasure_chest(p)),
        ("r12_chest_aura",       "SM_CAV_R12_ChestGoldAura.fbx",          lambda p: K12.sculpt_chest_gold_aura(p)),
    ]
    for kkey, fname, fn in kit_specs:
        meta, _ = fn(R12_SRC / fname)
        kit_metas[kkey] = meta

    # 4) Load existing mesh metadata catalogs for grounded dressing & reused fixtures (matching R11!)
    r8_plan  = json.loads((R8_SRC / "r8-grounded-scene-plan.json").read_text(encoding="utf-8"))
    r8_cat   = json.loads((R8_SRC / "r8-assets-catalog.json").read_text(encoding="utf-8"))
    r9_plan  = json.loads((R9_SRC / "r9-split-room-plan.json").read_text(encoding="utf-8"))
    r10_plan = json.loads((R10_SRC / "r10-mine-room01-plan.json").read_text(encoding="utf-8"))
    r3_cat   = json.loads((R8.R3_SRC / "r3-mesh-bounds-catalog.json").read_text(encoding="utf-8"))
    r10_prod = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/R10_MineRoom01")
    r10_probe     = json.loads((r10_prod / "r10-reused-assets-probe.json").read_text(encoding="utf-8"))
    r10_aaa_probe = json.loads((r10_prod / "r10-aaa-props-probe.json").read_text(encoding="utf-8"))

    def get_meta(key: str):
        for d in (
            kit_metas,
            r10_plan.get("kit_metas", {}),
            r9_plan.get("kit_metas", {}),
            r8_plan.get("sculpted_props", {}),
            r8_cat.get("exact_rock_meshes", {}),
            r10_aaa_probe,
            r10_probe,
        ):
            if key in d and isinstance(d[key], dict) and "min_cm" in d[key]:
                return d[key]
        if key in r3_cat.get("fab_meshes", {}):
            return r3_cat["fab_meshes"][key]["variants"][0]
        if key in r3_cat.get("local_meshes", {}):
            return r3_cat["local_meshes"][key]
        raise KeyError(f"Missing mesh_meta for {key}")

    # 5) Hero Props & Encounter Fixtures (world-origin kits + SE Reward Portcullis + Vault Chest!)
    hero_props = [
        {"label": "CAV_R12_NorthApproachGallery",  "key": "r12_north_approach",   "loc": [0.0, 0.0, 0.0], "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R12_EntryRailTerminus",     "key": "r12_entry_rails",      "loc": [0.0, 0.0, 0.0], "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R12_ArenaRingAndCurb",      "key": "r12_arena_ring_curb",  "loc": [0.0, 0.0, 0.0], "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R12_FourCoverPillars",      "key": "r12_four_pillars",     "loc": [0.0, 0.0, 0.0], "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R12_SouthBossDais",         "key": "r12_south_boss_dais",  "loc": [0.0, 0.0, 0.0], "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R12_SouthFracturedMonolith","key": "r12_south_monolith",   "loc": [0.0, 0.0, 0.0], "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R12_RuinedCrusherAndChains","key": "r12_crusher_chains",   "loc": [0.0, 0.0, 0.0], "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R12_HighBrokenGalleries",   "key": "r12_high_galleries",   "loc": [0.0, 0.0, 0.0], "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R12_RewardGateArchAndVault","key": "r12_reward_vault_kit", "loc": [0.0, 0.0, 0.0], "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        # SE Full-Height 3.44m x 3.32m Sealed Forged-Iron Reward Portcullis Gate (CLOSED during fight, ZERO jump-over gap!)
        {
            "label": "CAV_R12_Reward_Portcullis", "key": "r12_reward_portcullis",
            "loc": [K12.REWARD_GATE_XY[0], K12.REWARD_GATE_XY[1], DAIS_Z],
            "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0],
            "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
            "tags": ["DungeonBoss.RewardGate", "MineBranch.BossArena"],
        },
        # Hero Royal Mine-Lord Golden Boss Treasure Chest resting dead-flush on centered 3-tier pedestal (Z=-342.0!)
        {
            "label": "CAV_R12_RewardVault_Chest", "key": "r12_boss_chest",
            "loc": [K12.REWARD_CHEST_XY[0], K12.REWARD_CHEST_XY[1], K12.REWARD_PEDESTAL_TOP_Z],
            "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0],
            "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
            "tags": ["DungeonBoss.RewardChest", "MineBranch.BossArena"],
        },
        # Self-Luminous Golden Aura, Rising Light-Shafts & Floating Gold-Mote VFX (1 Draw Call, NoCollision, NoShadow!)
        {
            "label": "CAV_R12_RewardVault_ChestAura", "key": "r12_chest_aura",
            "loc": [K12.REWARD_CHEST_XY[0], K12.REWARD_CHEST_XY[1], K12.REWARD_PEDESTAL_TOP_Z],
            "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0],
            "mat_tag": "default", "solid": False, "cast_shadow": False, "affect_df": False,
            "tags": ["DungeonBoss.RewardChestVFX", "MineBranch.BossArena"],
        },
    ]

    # 6) Grounded Perimeter Talus Collars, Outer Boulders & High 24.5m Overhead Dark-Shale Stalactites!
    #    ZERO obstacles inside the Ø26m central combat core or kiting lanes!
    hism_instances = []
    rng = random.Random(202612025)

    def emit_bedded_rubble(px: float, py: float, sc_lo=0.72, sc_hi=1.22, embed_frac=0.44):
        hp, hn = R8.bvh_ray_down(boss_terr_bvh, px, py, start_z=250.0)
        if hp is None or hn.z < 0.72 or hp.z < MOAT_WATER_Z + 6.0:
            return
        rkey = rng.choice(["qry_rubble", "qry_stone_chips_a"])
        mm = get_meta(rkey)
        sc_xy = rng.uniform(sc_lo, sc_hi)
        sc_z  = sc_xy * rng.uniform(0.58, 0.82)
        h_s = (mm["max_cm"][2] - mm["min_cm"][2]) * sc_z
        z_org = hp.z - mm["min_cm"][2] * sc_z - max(4.5, h_s * embed_frac)
        hism_instances.append({
            "key": rkey, "loc": [round(px, 2), round(py, 2), round(z_org, 2)],
            "rot_pyr": [round(rng.uniform(-6.0, 6.0), 2), round(rng.uniform(-180.0, 180.0), 2), round(rng.uniform(-6.0, 6.0), 2)],
            "scale": [round(sc_xy, 3), round(sc_xy * rng.uniform(0.84, 1.16), 3), round(sc_z, 3)],
            "mat_tag": "mine_wall_rock_pit", "solid": False, "cast_shadow": True,
        })

    # Tight 360-deg bedded talus skirts hugging the 4 Monumental Cover Pillar stone bases (R = 148..210 cm!)
    for px, py in K12.PILLAR_XY:
        for ai in range(8):
            ang = (2.0 * math.pi * ai / 8.0) + rng.uniform(-0.20, 0.20)
            dist = rng.uniform(148.0, 208.0)
            emit_bedded_rubble(px + dist * math.cos(ang), py + dist * math.sin(ang), 0.78, 1.32, 0.45)

    # Grounded rubble skirts hugging North Archway jambs, Rail Bumper shoulders, South Monolith flanks, Crusher Wheel & Vault wall bases
    for ax, ay in [
        (5240.0, -13860.0), (5860.0, -13860.0), (5280.0, -14250.0), (5820.0, -14250.0),
        (5360.0, -14440.0), (5740.0, -14440.0),
        (4680.0, -18220.0), (4840.0, -18120.0), (5060.0, -18140.0),
        (6060.0, -18220.0), (6180.0, -18420.0), (6740.0, -18440.0),
        # Treasury Vault perimeter dado floor-contact grounding skirts (NW bulkhead, West/East pilasters, South corners!)
        (6090.0, -19050.0), (5950.0, -19350.0), (5970.0, -19740.0),
        (6810.0, -19040.0), (6930.0, -19480.0), (6880.0, -19820.0),
        (6150.0, -19920.0), (6740.0, -19920.0),
    ]:
        for _ in range(3):
            emit_bedded_rubble(ax + rng.uniform(-55.0, 55.0), ay + rng.uniform(-55.0, 55.0), 0.68, 1.15, 0.48)

    # Outer Cliff-Foot Dark Karst Boulders framing NW/NE/SW/SE perimeter outside the combat floor!
    boulder_keys = ["boulder_mossy_wet", "r8_boulder_wet_a", "r8_boulder_wet_b"]
    boulder_seeds = [
        (4220.0, -14180.0, 1.55), (4650.0, -13920.0, 1.40), (6450.0, -13920.0, 1.42), (6880.0, -14180.0, 1.52),
        (4250.0, -18150.0, 1.60), (4580.0, -18420.0, 1.50), (7020.0, -18120.0, 1.55),
        (3080.0, -15350.0, 1.75), (3060.0, -17250.0, 1.70), (8020.0, -15350.0, 1.75), (8040.0, -17250.0, 1.70),
    ]
    for bx, by, bsc in boulder_seeds:
        bkey = rng.choice(boulder_keys)
        mm = get_meta(bkey)
        scale = (bsc, bsc * rng.uniform(0.88, 1.12), bsc * rng.uniform(0.72, 0.88))
        hp, _ = R8.bvh_ray_down(boss_terr_bvh, bx, by, start_z=250.0)
        if hp is None:
            continue
        h_s = (mm["max_cm"][2] - mm["min_cm"][2]) * scale[2]
        z_org = hp.z - mm["min_cm"][2] * scale[2] - h_s * 0.38
        hism_instances.append({
            "key": bkey, "loc": [round(bx, 2), round(by, 2), round(z_org, 2)],
            "rot_pyr": [round(rng.uniform(-5.0, 5.0), 2), round(rng.uniform(-180.0, 180.0), 2), round(rng.uniform(-5.0, 5.0), 2)],
            "scale": [round(scale[0], 3), round(scale[1], 3), round(scale[2], 3)],
            "mat_tag": "mine_boulder", "solid": True, "cast_shadow": True,
        })

    # High Dramatic 24.5m Dark-Shale Cathedral Stalactites (5-point VDB ceiling raycast -> 0 exposed top caps!)
    stal_candidates = [
        (4850.0, -14550.0, "r8_stal_curtain", 1.45), (6250.0, -14550.0, "r8_stal_curtain", 1.45),
        (5550.0, -14750.0, "r8_stal_hero",    1.38), (5550.0, -15550.0, "r8_stal_curtain", 1.42),
        (4450.0, -15950.0, "r8_stal_hero",    1.35), (6650.0, -15950.0, "r8_stal_hero",    1.35),
        (5150.0, -16350.0, "r8_stal_med",     1.40), (5950.0, -16350.0, "r8_stal_med",     1.40),
        (4550.0, -16950.0, "r8_stal_curtain", 1.38), (6550.0, -16950.0, "r8_stal_curtain", 1.38),
        (5550.0, -17250.0, "r8_stal_hero",    1.32), (5050.0, -17750.0, "r8_stal_med",     1.35),
        (6050.0, -17750.0, "r8_stal_med",     1.35), (5550.0, -18150.0, "r8_stal_drip",    1.45),
        (3950.0, -15250.0, "r8_stal_drip",    1.30), (7150.0, -15250.0, "r8_stal_drip",    1.30),
        (3950.0, -17350.0, "r8_stal_drip",    1.30), (7150.0, -17350.0, "r8_stal_drip",    1.30),
        (4950.0, -15250.0, "r8_stal_med",     1.28), (6150.0, -15250.0, "r8_stal_med",     1.28),
        (4950.0, -17150.0, "r8_stal_med",     1.28), (6150.0, -17150.0, "r8_stal_med",     1.28),
        (5550.0, -16350.0, "r8_stal_drip",    1.35), (5550.0, -14150.0, "r8_stal_med",     1.22),
    ]
    stal_count = 0
    for sx, sy, skey, ssc in stal_candidates:
        mm = get_meta(skey)
        rad = 0.42 * max(mm["max_cm"][0] - mm["min_cm"][0], mm["max_cm"][1] - mm["min_cm"][1]) * ssc
        hits = []
        for ox, oy in [(0, 0), (rad, 0), (-rad, 0), (0, rad), (0, -rad)]:
            hp, hn, _, _ = vdb_bvh.ray_cast(Vector((sx + ox, sy + oy, 400.0)), Vector((0.0, 0.0, 1.0)), 2200.0)
            if hp is not None and hn.z < -0.25:
                hits.append(hp.z)
        if len(hits) < 5 or (max(hits) - min(hits)) > 110.0:
            continue
        z_anchor = min(hits) + 22.0
        tip_z = z_anchor + mm["min_cm"][2] * ssc
        if tip_z < 880.0:
            continue
        hism_instances.append({
            "key": skey, "loc": [round(sx, 2), round(sy, 2), round(z_anchor, 2)],
            "rot_pyr": [round(rng.uniform(-2.0, 2.0), 2), round(rng.uniform(-180.0, 180.0), 2), round(rng.uniform(-2.0, 2.0), 2)],
            "scale": [round(ssc, 3), round(ssc * rng.uniform(0.92, 1.08), 3), round(ssc * rng.uniform(0.88, 1.08), 3)],
            "mat_tag": "mine_wall_rock", "solid": False, "cast_shadow": True,
        })
        stal_count += 1

    # 7) UE5-LIGHTING-WORKFLOW 3-ACT SUBTERRANEAN HORROR CHIAROSCURO LIGHTING PLAN (ZERO TORCHES / ZERO SUN!)
    #    Unitless, bUseInverseSquaredFalloff=False, k=5.5..6.3, NoShadow, InvExp=0.76, Vol=0, MaxDraw=7200!
    bounce_lights = [
        # Act 1: North Timbered Approach & Entry Threshold Warm-Neutral Industrial Cue (smooth blend into cool arena!)
        {"label": "CAV_R12_Bounce_ApproachMid",      "loc": [5550.0, -13240.0, -100.0], "intensity": 17.50, "radius": 1850.0, "falloff_exp": 6.3, "rgb": [202, 174, 144]},
        {"label": "CAV_R12_Bounce_NorthThreshold",   "loc": [5550.0, -14100.0, -100.0], "intensity": 21.50, "radius": 2550.0, "falloff_exp": 5.8, "rgb": [204, 176, 146]},
        # Act 2: Spacious Combat Floor Clear Cool-Slate Readability Pools (Ø26m core & 4 outer cover pillars)
        {"label": "CAV_R12_Bounce_ArenaNorthCore",   "loc": [5550.0, -15120.0,  110.0], "intensity": 19.50, "radius": 2650.0, "falloff_exp": 5.8, "rgb": [156, 176, 198]},
        {"label": "CAV_R12_Bounce_ArenaCenter",      "loc": [5550.0, -16350.0,  260.0], "intensity": 28.00, "radius": 3600.0, "falloff_exp": 5.5, "rgb": [158, 178, 200]},
        {"label": "CAV_R12_Bounce_PillarNW",         "loc": [4470.0, -15330.0,  120.0], "intensity": 22.00, "radius": 2650.0, "falloff_exp": 5.8, "rgb": [188, 174, 156]},
        {"label": "CAV_R12_Bounce_PillarNE",         "loc": [6630.0, -15330.0,  120.0], "intensity": 22.00, "radius": 2650.0, "falloff_exp": 5.8, "rgb": [188, 174, 156]},
        {"label": "CAV_R12_Bounce_PillarSW",         "loc": [4470.0, -17370.0,  120.0], "intensity": 22.00, "radius": 2650.0, "falloff_exp": 5.8, "rgb": [150, 174, 200]},
        {"label": "CAV_R12_Bounce_PillarSE",         "loc": [6630.0, -17370.0,  120.0], "intensity": 22.00, "radius": 2650.0, "falloff_exp": 5.8, "rgb": [150, 174, 200]},
        # Symmetric Flanking Perimeter Seepage Moat Sheen + High Broken Wooden Cliff Gallery Grazing Rim Pools!
        {"label": "CAV_R12_Bounce_WestMoatSheen",    "loc": [3460.0, -16350.0, -110.0], "intensity": 22.00, "radius": 2750.0, "falloff_exp": 5.8, "rgb": [114, 162, 204]},
        {"label": "CAV_R12_Bounce_EastMoatSheen",    "loc": [7640.0, -16350.0, -110.0], "intensity": 22.00, "radius": 2750.0, "falloff_exp": 5.8, "rgb": [114, 162, 204]},
        {"label": "CAV_R12_Bounce_WestGalleryRim",   "loc": [3700.0, -16350.0,  500.0], "intensity": 22.00, "radius": 2950.0, "falloff_exp": 5.8, "rgb": [186, 170, 148]},
        {"label": "CAV_R12_Bounce_EastGalleryRim",   "loc": [7400.0, -16350.0,  500.0], "intensity": 24.00, "radius": 3050.0, "falloff_exp": 5.7, "rgb": [186, 170, 148]},
        {"label": "CAV_R12_Bounce_VaultCrown",       "loc": [5550.0, -16400.0, 1560.0], "intensity": 25.00, "radius": 3800.0, "falloff_exp": 5.5, "rgb": [118, 158, 206]},
        # Act 3: South Boss Dais Silhouette + Balanced Slate & Cold Sapphire-Indigo Fractured Monolith Backlight + SE Reward Vault
        {"label": "CAV_R12_Bounce_BossDaisKey",      "loc": [5550.0, -17820.0,  140.0], "intensity": 23.50, "radius": 2650.0, "falloff_exp": 5.8, "rgb": [154, 178, 210]},
        {"label": "CAV_R12_Bounce_MonolithBacklight","loc": [5550.0, -18400.0,  310.0], "intensity": 28.00, "radius": 2750.0, "falloff_exp": 5.6, "rgb": [106, 162, 232]},
        {"label": "CAV_R12_Bounce_MonolithUpperGlow","loc": [5550.0, -18440.0,  760.0], "intensity": 21.00, "radius": 2450.0, "falloff_exp": 5.9, "rgb": [102, 156, 228]},
        # Act 3b: Warm Royal-Gold Stage-Boss Treasury Lighting (high metallic spec_scale=0.82..1.15 -> true gleaming 24K gold!)
        {"label": "CAV_R12_Bounce_RewardGateCue",    "loc": [6430.0, -18920.0, -120.0], "intensity": 16.50, "radius": 1480.0, "falloff_exp": 6.5, "rgb": [255, 194, 92],  "spec_scale": 0.72},
        {"label": "CAV_R12_Bounce_RewardVaultGlow",  "loc": [6445.0, -19510.0, -135.0], "intensity": 16.00, "radius": 1420.0, "falloff_exp": 6.6, "rgb": [255, 204, 108], "spec_scale": 0.90},
        {"label": "CAV_R12_Bounce_ChestGoldSpecKey", "loc": [6375.0, -19285.0, -195.0], "intensity": 10.50, "radius":  860.0, "falloff_exp": 6.8, "rgb": [255, 208, 102], "spec_scale": 1.15, "source_radius": 72.0},
        {"label": "CAV_R12_Bounce_RewardVaultNiche", "loc": [6445.0, -19820.0,  -20.0], "intensity": 12.00, "radius": 1320.0, "falloff_exp": 6.6, "rgb": [230, 178, 100], "spec_scale": 0.65},
    ]

    plan = {
        "batch": "QuarryCavern-R12-MineBossArena",
        "terrain_fbx": str(terr_fbx),
        "terrain_bounds": terr_bounds,
        "arena_z": ARENA_Z,
        "dais_z": DAIS_Z,
        "moat_water_z": MOAT_WATER_Z,
        "boss_spawn_loc": [K12.BOSS_SPAWN_XY[0], K12.BOSS_SPAWN_XY[1], DAIS_Z],
        "kit_metas": kit_metas,
        "hero_props": hero_props,
        "hism_instances": hism_instances,
        "bounce_lights": bounce_lights,
        "summary": {
            "kits": len(kit_metas),
            "hero_props": len(hero_props),
            "hism_total": len(hism_instances),
            "stalactites": stal_count,
            "bounce_lights": len(bounce_lights),
        },
    }
    PLAN_JSON.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"MINE_BOSS_BLENDER_BUILD_OK -> {PLAN_JSON} | {json.dumps(plan['summary'])}")


if __name__ == "__main__":
    main()
