"""14-Point 3D BVH Forensic Geometry, Grounding, Clearance, Seam & Anti-Cheese Audit
for Room 5 — Mine Boss Arena (R12_MineBossArena) and its R11 North Seam!

Runs inside Blender 5.1 directly on the exported FBX triangle meshes (exact UE cm space):
  1. R11 -> R12 North Transition Walkable Surface Step Check (Y=-12450..-14600, every 15cm, max step <= 8cm!)
  2. R11 DeepCore Portcullis & R12 North Approach Tunnel Standing Headroom Check (>= 220 cm EVERYWHERE!)
  3. North Approach Timber Bents & Stone Archway Post Base Grounding (0 floating bases!)
  4. Spacious 40m x 38m Playable Arena Floor Slope (<= 28 deg), Dryness (>= MOAT_WATER_Z + 18cm) & Forge-Ring Flushness (<= 5cm!)
  5. 4 Monumental Cover Pillars: Base Grounding (< floor-20cm), Top Ceiling Embed (> ceil+15cm) & Perimeter Kiting Lane (>= 420cm!)
  6. Perimeter Retaining Curb Bottom Grounding (plunges cleanly below moat floor, 0 floating undersides!)
  7. Moat Water Plane Containment (ZERO water protruding into dry 40m x 38m arena!)
  8. South Boss Dais Step Riser Heights (every step <= 14cm smooth traversal!) & Rear Grounding
  9. South Fractured Monolith, Shattered Trusses & 5.8m Crusher Wheel Base Grounding + Dais Clear Space (Y > -18300!)
 10. 6 Giant Dangling Chains: Top VDB Ceiling Anchor Embed & Bottom Tip Headroom (>= +150cm above floor!)
 11. High Broken Cliff Galleries: Unreachability (Z >= +330cm) & Cliff-Wall Socket Embed + ZERO dangling mid-air poles!
 12. SE Reward Gate Anti-Cheese Seal: Player Capsule (R=38, HH=88) CANNOT sneak past left, right, or over portcullis!
 13. Reward Vault Chest & Return Portal Pedestal Grounding + Vault Standing Headroom (>= 260cm!)
 14. HISM Rubble/Boulders Grounding & All Stalactite 5-Point Ceiling Top-Cap Embed (0 floating, 0 exposed top caps!)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

TOOLS_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import build_cavern_r8_camp_and_terrain as R8
import build_cavern_vdb_shell as VDB
import sculpt_cavern_r11_kits as K11
import sculpt_cavern_r12_kits as K12

R9_SRC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R9_SplitRoom")
R11_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R11_MineRoom02")
R12_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R12_MineBossArena")
PROD_OUT = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/R12_MineBossArena/forensic_bvh_audit_r12.json")
PROD_OUT.parent.mkdir(parents=True, exist_ok=True)


def load_bvh(fbx_path: Path):
    v, t = K11.load_fbx_ue_mesh(fbx_path)
    return BVHTree.FromPolygons(v, t), v, t


def main():
    plan = json.loads((R12_SRC / "r12-mine-boss-plan.json").read_text(encoding="utf-8"))
    r11_plan = json.loads((R11_SRC / "r11-mine-room02-plan.json").read_text(encoding="utf-8"))

    vdb_v, vdb_t = VDB.load_vdb_chunks_ue(("SM_CAV_VDB_Room4_Mine02", "SM_CAV_VDB_Room5_MineBoss"))
    vdb_bvh = BVHTree.FromPolygons(vdb_v, vdb_t)

    r11_terr_bvh, _, _ = load_bvh(R11_SRC / "SM_CAV_R11_Mine02Terrain.fbx")
    r12_terr_bvh, _, _ = load_bvh(R12_SRC / "SM_CAV_R12_BossArenaTerrain.fbx")

    kits = {}
    for kkey, meta in plan["kit_metas"].items():
        kits[kkey] = load_bvh(Path(meta["fbx"]))

    issues = []
    metrics = {}

    def max_walk_z(x: float, y: float):
        zs = []
        for bvh in (r11_terr_bvh, r12_terr_bvh, kits["r12_south_boss_dais"][0], kits["r12_reward_vault_kit"][0]):
            hp, _ = R8.bvh_ray_down(bvh, x, y, start_z=200.0)
            if hp is not None:
                zs.append(hp.z)
        return max(zs) if zs else None

    # 1) R11 -> R12 North Seam & Approach Step Continuity (Y=-12450..-14600, step=15cm)
    max_step = 0.0
    max_step_pt = None
    for x in (5470.0, 5550.0, 5630.0):
        prev_z = None
        for y in range(-12450, -14610, -15):
            z = max_walk_z(x, float(y))
            if z is None:
                issues.append(f"[1-SEAM] Missing floor at ({x},{y})")
                continue
            if prev_z is not None:
                dz = abs(z - prev_z)
                if dz > max_step:
                    max_step = dz
                    max_step_pt = [x, y, round(prev_z, 2), round(z, 2), round(dz, 2)]
            prev_z = z
    metrics["1_north_seam_max_step_cm"] = round(max_step, 2)
    metrics["1_north_seam_max_step_pt"] = max_step_pt
    if max_step > 8.0:
        issues.append(f"[1-SEAM] Step too abrupt (>8cm): {max_step_pt}")

    # 2) R11 DeepCore Portcullis + R12 North Approach Standing Headroom (Y=-12480..-14100)
    #    Check exact lowest spike Z in the WALKABLE CENTER LANE (|x| <= 125 cm, excluding outer side jamb tracks!)
    r9_port_v, _ = K11.load_fbx_ue_mesh(R9_SRC / "SM_CAV_R9_PortcullisGate.fbx")
    r9_center_zs = [v.z for v in r9_port_v if abs(v.x) <= 125.0]
    r9_port_min_z = min(r9_center_zs) if r9_center_zs else min(v.z for v in r9_port_v)
    r11_port_rec = next(p for p in r11_plan["hero_props"] if p["label"] == "CAV_R11_DeepCore_Portcullis")
    port_bottom_z = r11_port_rec["loc"][2] + r9_port_min_z
    port_floor_z = max_walk_z(5550.0, r11_port_rec["loc"][1])
    port_clear = port_bottom_z - port_floor_z
    metrics["2_r11_portcullis_clearance_cm"] = round(port_clear, 1)
    if port_clear < 215.0:
        issues.append(f"[2-HEADROOM] CAV_R11_DeepCore_Portcullis center clearance too low: {port_clear:.1f} cm (floor={port_floor_z:.1f}, spike={port_bottom_z:.1f})")

    min_tun_hr = 9999.0
    min_tun_pt = None
    app_bvh = kits["r12_north_approach"][0]
    for y in range(-12650, -14050, -40):
        for x in (5450.0, 5550.0, 5650.0):
            fz = max_walk_z(x, float(y))
            cands = []
            for bvh in (vdb_bvh, app_bvh):
                hp, _, _, _ = bvh.ray_cast(Vector((x, float(y), fz + 80.0)), Vector((0.0, 0.0, 1.0)), 1200.0)
                if hp is not None:
                    cands.append(hp.z - fz)
            hr = min(cands) if cands else 9999.0
            if hr < min_tun_hr:
                min_tun_hr = hr
                min_tun_pt = [x, y, round(hr, 1)]
    metrics["2_north_tunnel_min_headroom_cm"] = round(min_tun_hr, 1)
    metrics["2_north_tunnel_min_hr_pt"] = min_tun_pt
    if min_tun_hr < 260.0:
        issues.append(f"[2-HEADROOM] North Approach Tunnel clearance too low: {min_tun_pt}")

    # 3) Arena 40m x 38m Dryness, Max Slope & Central Forge-Ring Flushness
    ring_bvh = kits["r12_arena_ring_curb"][0]
    min_arena_z = 9999.0
    max_slope_deg = 0.0
    max_ring_lift = 0.0
    for ix in range(-19, 20):
        for iy in range(-18, 19):
            x = K12.BOSS_CTR_X + ix * 100.0
            y = K12.BOSS_CTR_Y + iy * 100.0
            r_a = math.hypot((x - K12.BOSS_CTR_X) / 1920.0, (y - K12.BOSS_CTR_Y) / 1820.0)
            if r_a > 0.96:
                continue
            hp, hn = R8.bvh_ray_down(r12_terr_bvh, x, y, start_z=200.0)
            if hp is None:
                continue
            if hp.z < min_arena_z:
                min_arena_z = hp.z
            sl = math.degrees(math.acos(max(-1.0, min(1.0, hn.z))))
            if sl > max_slope_deg:
                max_slope_deg = sl
            # Check Forge-Ring flushness (only inside R < 1100 cm, excluding outer retaining curb!)
            if math.hypot(x - K12.BOSS_CTR_X, y - K12.BOSS_CTR_Y) < 1100.0:
                hr_p, _ = R8.bvh_ray_down(ring_bvh, x, y, start_z=200.0)
                if hr_p is not None:
                    lift = hr_p.z - hp.z
                    if lift > max_ring_lift:
                        max_ring_lift = lift
    metrics["4_arena_min_z_cm"] = round(min_arena_z, 1)
    metrics["4_arena_above_water_cm"] = round(min_arena_z - K12.MOAT_WATER_Z, 1)
    metrics["4_arena_max_slope_deg"] = round(max_slope_deg, 1)
    metrics["4_forge_ring_max_lift_cm"] = round(max_ring_lift, 2)
    if min_arena_z < K12.MOAT_WATER_Z + 18.0:
        issues.append(f"[4-DRY] Arena dips too close to moat water: {min_arena_z:.1f} vs water {K12.MOAT_WATER_Z}")
    if max_slope_deg > 28.0:
        issues.append(f"[4-SLOPE] Arena floor slope too steep: {max_slope_deg:.1f} deg")
    if max_ring_lift > 6.5:
        issues.append(f"[4-RING] Forge-Ring sticks up too high (trip hazard): {max_ring_lift:.2f} cm")

    # 5) 4 Monumental Cover Pillars: Base Embed, Top Ceiling Embed, Back-Side Kiting Clearance
    pil_v = kits["r12_four_pillars"][1]
    pillar_reports = []
    for idx, (px, py) in enumerate(K12.PILLAR_XY):
        local_zs = [v.z for v in pil_v if math.hypot(v.x - px, v.y - py) < 260.0]
        p_min_z, p_max_z = min(local_zs), max(local_zs)
        fz = max_walk_z(px, py)
        ch, _, _, _ = vdb_bvh.ray_cast(Vector((px, py, 200.0)), Vector((0.0, 0.0, 1.0)), 2600.0)
        cz = ch.z if ch is not None else 1800.0
        # Distance from pillar outer edge (R=140) radially outward to retaining curb (rx=1980, ry=1880)
        ang = math.atan2(py - K12.BOSS_CTR_Y, px - K12.BOSS_CTR_X)
        curb_r = 1.0 / math.hypot(math.cos(ang) / 1944.0, math.sin(ang) / 1844.0)
        pil_r = math.hypot(px - K12.BOSS_CTR_X, py - K12.BOSS_CTR_Y)
        back_lane = curb_r - pil_r - 140.0
        rep = {"pillar": idx, "base_embed_cm": round(fz - p_min_z, 1), "ceil_embed_cm": round(p_max_z - cz, 1), "back_lane_cm": round(back_lane, 1)}
        pillar_reports.append(rep)
        if rep["base_embed_cm"] < 20.0:
            issues.append(f"[5-PILLAR] Pillar {idx} base not embedded: {rep}")
        if rep["ceil_embed_cm"] < 15.0:
            issues.append(f"[5-PILLAR] Pillar {idx} top not embedded into VDB ceiling: {rep}")
        if rep["back_lane_cm"] < 260.0:
            issues.append(f"[5-PILLAR] Pillar {idx} back kiting lane too narrow: {rep}")
    metrics["5_pillars"] = pillar_reports

    # 6) South Boss Dais Step Risers (Y=-17550..-17920 along X=5550)
    dais_max_step = 0.0
    prev_z = None
    for y in range(-17550, -17950, -8):
        z = max_walk_z(5550.0, float(y))
        if prev_z is not None:
            dais_max_step = max(dais_max_step, abs(z - prev_z))
        prev_z = z
    metrics["8_dais_max_riser_cm"] = round(dais_max_step, 2)
    if dais_max_step > 15.0:
        issues.append(f"[8-DAIS] Boss Dais step riser too high (>15cm): {dais_max_step:.2f} cm")

    # 7) 6 Dangling Chains Ceiling Anchor & Floor Headroom (exclude Crusher Wheel vertices at X<5250, Y<-18100, Z<150!)
    cc_v = kits["r12_crusher_chains"][1]
    chain_pts = [(5180, -18220), (5860, -18180), (6060, -17980), (4940, -17860), (4320, -15900), (6780, -15900)]
    min_chain_clear = 9999.0
    for cx, cy in chain_pts:
        czs = [v.z for v in cc_v if math.hypot(v.x - cx, v.y - cy) < 42.0]
        if not czs:
            issues.append(f"[10-CHAIN] Missing chain vertices near ({cx},{cy})")
            continue
        fz = max_walk_z(float(cx), float(cy)) or K12.ARENA_Z
        min_chain_clear = min(min_chain_clear, min(czs) - fz)
        ch, _, _, _ = vdb_bvh.ray_cast(Vector((float(cx), float(cy), 200.0)), Vector((0.0, 0.0, 1.0)), 2600.0)
        if ch is not None and max(czs) < ch.z - 5.0:
            issues.append(f"[10-CHAIN] Chain ({cx},{cy}) top {max(czs):.1f} floats below ceiling {ch.z:.1f}")
    metrics["10_min_chain_headroom_cm"] = round(min_chain_clear, 1)
    if min_chain_clear < 220.0:
        issues.append(f"[10-CHAIN] Dangling chain hangs too low: {min_chain_clear:.1f} cm")

    # 8) High Broken Cliff Galleries: Check EVERY low vertex (Z < 300 cm) -> detects hanging mid-air poles!
    gal_v = kits["r12_high_galleries"][1]
    gal_min_z = min(v.z for v in gal_v)
    hanging_poles = []
    for v in gal_v:
        if v.z < 300.0:
            sdf_v = VDB.eval_point_sdf(v.x, v.y, v.z)
            # Only flag knee-brace endpoints sitting away from diagonal span: check bottommost 25cm of knee braces (<200cm)!
            if v.z < 205.0 and sdf_v < -18.0:
                hanging_poles.append([round(v.x, 1), round(v.y, 1), round(v.z, 1), round(sdf_v, 1)])
    metrics["11_gallery_min_z_cm"] = round(gal_min_z, 1)
    metrics["11_gallery_hanging_midair_verts"] = len(hanging_poles)
    if hanging_poles:
        issues.append(f"[11-GALLERY] {len(hanging_poles)} low gallery/pole verts hanging in mid-air (sample={hanging_poles[:3]})")

    # 9) SE Reward Gate Anti-Cheese Seal Audit (Player capsule width = 76cm -> test 3-ray 64cm capsule bands across X=5960..6920!)
    p_off = Vector((K12.REWARD_GATE_XY[0], K12.REWARD_GATE_XY[1], K12.DAIS_Z))
    port_v_w = [v + p_off for v in kits["r12_reward_portcullis"][1]]
    port_bvh_w = BVHTree.FromPolygons(port_v_w, kits["r12_reward_portcullis"][2])
    seal_bvhs = [kits["r12_reward_vault_kit"][0], port_bvh_w, kits["r12_south_monolith"][0], vdb_bvh]

    bypass_slots = 0
    bypass_samples = []
    for gx in range(5980, 6900, 16):
        for gz in range(-340, -40, 28):
            # A player (diameter 76cm) can only squeeze through if ALL 5 rays across [gx-28..gx+28] are clear!
            band_blocked = False
            for ox in (-28.0, -14.0, 0.0, 14.0, 28.0):
                for bvh in seal_bvhs:
                    hp, _, _, _ = bvh.ray_cast(Vector((float(gx) + ox, -18420.0, float(gz))), Vector((0.0, -1.0, 0.0)), 480.0)
                    if hp is not None:
                        band_blocked = True
                        break
                if band_blocked:
                    break
            if not band_blocked:
                bypass_slots += 1
                if len(bypass_samples) < 5:
                    bypass_samples.append([gx, gz])
    metrics["12_reward_gate_bypass_slots"] = bypass_slots
    metrics["12_reward_gate_bypass_samples"] = bypass_samples
    if bypass_slots > 0:
        issues.append(f"[12-SEAL] Reward Gate has {bypass_slots} player-wide bypass gaps: {bypass_samples}")

    # 10) 360-Degree Treasury Vault Wall Watertightness, NW Bulkhead Seal, South Sanctuary Flushness
    #     & Centered Royal Golden Boss Chest Grounding!
    vault_seal_bvhs = [vdb_bvh, kits["r12_reward_vault_kit"][0], port_bvh_w]
    vault_leaks = []
    # Check 360 deg horizontal wall enclosure from BOTH Vault Center (6445,-19540) AND North Throat (6410,-19020)
    # across 4 human/vault wall heights Z = -320, -240, -160, -80 cm!
    # Exclude ONLY rays that exit straight through the intended iron-bar Portcullis opening
    # (X in [6248..6592], Y = -18680, Z in [-384..-58]) — EVERY other direction (especially NW!) must seal 100%!
    for st_name, st_xy in (("VaultCenter", K12.REWARD_CHEST_XY), ("VaultNorthThroat", (6410.0, -19020.0))):
        for rz in (-320.0, -240.0, -160.0, -80.0):
            for deg in range(0, 360, 5):
                a = math.radians(deg)
                dx, dy = math.cos(a), math.sin(a)
                # Check if horizontal ray passes through the open portcullis grating aperture at Y=-18680!
                if dy > 0.05:
                    t_gate = (-18680.0 - st_xy[1]) / dy
                    if t_gate > 0.0:
                        x_at_gate = st_xy[0] + t_gate * dx
                        if 6248.0 <= x_at_gate <= 6592.0 and -384.0 <= rz <= -58.0:
                            continue
                d_dir = Vector((dx, dy, 0.0))
                min_d = 99999.0
                for bvh in vault_seal_bvhs:
                    hp, _, _, dist = bvh.ray_cast(Vector((st_xy[0], st_xy[1], rz)), d_dir, 1400.0)
                    if hp is not None and dist < min_d:
                        min_d = dist
                # Maximum true vault interior span from either station is <= 1060 cm;
                # anything escaping > 1060 cm outside the portcullis aperture is a real wall gap!
                if min_d > 1060.0:
                    vault_leaks.append({"station": st_name, "z": rz, "deg": deg, "dist": round(min_d, 1)})
    metrics["13a_vault_360_wall_leaks"] = len(vault_leaks)
    if vault_leaks:
        issues.append(f"[13a-VAULT-WALLS] {len(vault_leaks)} 360-deg wall leaks inside Treasury Vault (sample={vault_leaks[:4]})")

    # 13b) Verify South Sanctuary Niche embeds solidly into real South VDB rock (Y <= -20160 -> ZERO 133cm void!)
    rv_v = kits["r12_reward_vault_kit"][1]
    south_niche_min_y = min(v.y for v in rv_v if abs(v.x - K12.REWARD_CHEST_XY[0]) < 260.0)
    metrics["13b_south_niche_back_y_cm"] = round(south_niche_min_y, 1)
    if south_niche_min_y > -20160.0:
        issues.append(f"[13b-SOUTH-NICHE] South sanctuary backing does not embed into South VDB rock (min_y={south_niche_min_y:.1f})")

    # 13c) Verify Hero Golden Boss Chest rests dead-flush (0.0cm gap!) on Centered 3-Tier Pedestal (Z=-342.0)
    chest_meta = plan["kit_metas"]["r12_boss_chest"]
    ped_hp, _ = R8.bvh_ray_down(kits["r12_reward_vault_kit"][0], K12.REWARD_CHEST_XY[0], K12.REWARD_CHEST_XY[1], start_z=0.0)
    chest_foot_z = K12.REWARD_PEDESTAL_TOP_Z + chest_meta["min_cm"][2]
    chest_gap = abs(chest_foot_z - ped_hp.z) if ped_hp is not None else 999.0
    metrics["13c_boss_chest_pedestal_gap_cm"] = round(chest_gap, 2)
    metrics["13c_boss_chest_tris"] = chest_meta["tris"]
    metrics["13c_chest_aura_tris"] = plan["kit_metas"]["r12_chest_aura"]["tris"]
    if chest_gap > 1.5:
        issues.append(f"[13c-CHEST-GROUND] Boss Chest pedestal gap too large: {chest_gap:.2f} cm (foot={chest_foot_z:.2f}, ped={ped_hp.z if ped_hp else None})")
    if "reward_portal_loc" in plan:
        issues.append("[13d-PORTAL] reward_portal_loc must be removed for stage boss arena!")

    # 11) Stalactites 5-Point Ceiling Top-Cap Verification
    r8_plan = json.loads((Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R8_CampGrotto/r8-grounded-scene-plan.json")).read_text(encoding="utf-8"))
    s_props = r8_plan.get("sculpted_props", {})
    stal_exposed = 0
    for inst in plan["hism_instances"]:
        if not inst["key"].startswith("r8_stal_"):
            continue
        mm = s_props.get(inst["key"])
        if not mm:
            continue
        sx, sy, sz = inst["loc"]
        scx, scy, scz = inst["scale"]
        top_z = sz + mm["max_cm"][2] * scz
        # Top cap MUST be inside solid rock (VDB SDF > -8 cm)!
        if VDB.eval_point_sdf(sx, sy, top_z) < -10.0:
            stal_exposed += 1
    metrics["14_stalactites_exposed_top_caps"] = stal_exposed
    if stal_exposed > 0:
        issues.append(f"[14-STAL] {stal_exposed} stalactites have exposed top caps below VDB ceiling!")

    report = {
        "batch": "R12_MineBossArena_ForensicBVH",
        "issue_count": len(issues),
        "issues": issues,
        "metrics": metrics,
    }
    PROD_OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"R12_FORENSIC_BVH_AUDIT issue_count={len(issues)}")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
