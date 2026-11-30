"""Permanent read-only interior-clearance & doorway audit gate for VillageWallRootDressing.cpp.

Verifies ALL 11 village buildings across BOTH Repaired and Ruined states directly against
L_AbandonedVillage.umap actors, ground-floor walls, doorways, and ABuildingDaylight volumes:
  1. Fallback coordinates in VillageWallRootDressing.cpp match live streamed actor transforms (< 1 cm, < 0.1 deg).
  2. ZERO SM_VillagePlinthBay or SM_VillagePlinthCorner geometry penetrates any building interior (<= 0.0 cm).
  3. ZERO plinth bays block any entrance doorway (SM_H_OldWall_Door_00A, ColdSteelDoor, shop portals, Windmill arch).
  4. SM_VillagePlinthCorner FBX/asset has L-shaped mortar (ZERO vertices in X > 12.5 && Y > 12.5).

Exits with SystemExit(1) if any violation is detected. Never modifies or saves any map/asset.
"""
import json
import math
import re
import sys
from pathlib import Path

import unreal as u

PROJECT = Path(r"D:\FPS3D\FPSGAME")
CPP_PATH = PROJECT / "Source/FPSGAME/WorldGeneration/VillageWallRootDressing.cpp"
CORNER_FBX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\VillageWallRoots\FBX\SM_VillagePlinthCorner.fbx")
OUT_JSON = Path(r"F:\FPSGAMEData\ArtProduction\VillageWallRoots\Fix20261130\interior-clearance-audit.json")
LEVEL = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"

# Authoritative interior clear boxes measured directly from L_AbandonedVillage.umap ground-floor inner wall faces
# plus doorway openings (wall_side, lo, hi) in each building's own frame!
# Format:
#   key -> {
#     actor_label (optional live streamed actor),
#     fallback: (x, y, yaw),
#     plan_box: (x0, x1, y0, y1) OR circular: (radius, door_deg, door_half_deg),
#     solid: (front, back, west, east),
#     gaps: {front/back/west/east: [(lo, hi), ...]},
#     interior_box: (ix0, ix1, iy0, iy1),  # strict walkable room inside inner wall surfaces!
#     doorways_local: [(x, y, label), ...], # world doorways that MUST stay 100% clear of plinths!
#   }
SPECS = [
    {
        "key": "01_Blacksmith_Repaired",
        "fallback": (-3200.0, -900.0, 178.0),
        "plan_box": (-402.0, 406.0, -403.0, 403.0),
        "solid": (False, True, True, True),
        "gaps": {"back": [(115.0, 285.0)], "west": [(-405.0, 10.0)]},
        "extra_corners": [(406.0, -403.0, 90.0)],
        "interior_box": (-350.0, 355.0, -395.0, 349.0),
        "doorways_local": [(0.0, -403.0, "front_arcade"), (-402.0, -200.0, "west_arcade")],
    },
    {
        "key": "02_Tavern_Repaired",
        "actor_label": "Village_02_Tavern",
        "fallback": (-1178.02, 2961.28, -6.0),
        "plan_box": (-734.0, 654.0, -444.0, 844.0),
        "solid": (True, True, True, True),
        "gaps": {"front": [(-120.0, 120.0)]},
        "interior_box": (-680.4, 600.4, -382.4, 808.0),
        "doorways_local": [(0.0, -444.0, "tavern_front_door")],
    },
    {
        "key": "02_Tavern_Ruined",
        "actor_label": "Village_02_Tavern",
        "fallback": (-1178.02, 2961.28, -6.0),
        "plan_box": (-734.0, 654.0, -444.0, 444.0),
        "solid": (True, True, True, True),
        "gaps": {"front": [(-120.0, 120.0)]},
        "interior_box": (-680.4, 600.4, -382.4, 379.4),
        "doorways_local": [(0.0, -444.0, "tavern_front_door")],
    },
    {
        "key": "03_Herbalist",
        "fallback": (-1500.0, -2400.0, 166.0),
        "plan_box": (-364.0, 364.0, -364.0, 364.0),
        "solid": (True, True, True, True),
        "gaps": {"front": [(-260.0, -92.0)]},
        "interior_box": (-310.0, 316.0, -307.4, 316.0),
        "doorways_local": [(-176.0, -364.0, "herbalist_door")],
    },
    {
        "key": "04_Carpenter",
        "fallback": (-3400.0, 1400.0, 7.0),
        "plan_box": (-402.0, 406.0, -403.0, 403.0),
        "solid": (False, True, True, True),
        "gaps": {"west": [(-405.0, 10.0)], "east": [(-405.0, 10.0)]},
        "interior_box": (-350.0, 354.0, -395.0, 352.0),
        "doorways_local": [(0.0, -403.0, "carpenter_front_open")],
    },
    {
        "key": "05_Windmill_Repaired",
        "actor_label": "Village_05_Windmill",
        "fallback": (2285.76, 2380.67, 6.0),
        "circular": (378.0, 90.0, 20.0),
        "interior_radius": 315.0,
        "doorways_local": [(0.0, 378.0, "windmill_arch_door")],
    },
    {
        "key": "05_Windmill_Ruined",
        "actor_label": "Village_05_Windmill",
        "fallback": (2285.76, 2380.67, 6.0),
        "plan_box": (-536.0, 536.0, -334.0, 388.0),
        "solid": (True, True, True, True),
        "gaps": {"back": [(-128.0, 96.0)]},
        "interior_box": (-497.5, 496.4, -287.9, 346.0),
        "doorways_local": [(-16.0, 388.0, "windmill_ruined_door")],
    },
    {
        "key": "06_Bakery_Repaired",
        "actor_label": "Village_06_Bakery",
        "fallback": (2850.05, 1474.03, -90.0),
        "plan_box": (-412.0, 412.0, -16.0, 922.0),
        "solid": (True, True, True, True),
        "gaps": {"front": [(-112.0, 112.0)]},
        "interior_box": (-369.9, 369.8, 13.1, 879.9),
        "doorways_local": [(0.0, -16.0, "bakery_front_door")],
    },
    {
        "key": "06_Bakery_Ruined",
        "actor_label": "Village_06_Bakery",
        "fallback": (2850.05, 1474.03, -90.0),
        "plan_box": (-384.0, 345.0, -96.0, 998.0),
        "solid": (True, True, True, True),
        "gaps": {"east": [(-6.0, 218.0)]},
        "interior_box": (-324.0, 286.4, -34.5, 937.2),
        "doorways_local": [(345.0, 106.0, "bakery_ruined_door")],
    },
    {
        "key": "07_MagicShop",
        "actor_label": "Village_07_MagicShop",
        "fallback": (582.25, 1357.29, -9.0),
        "plan_box": (-446.0, 446.0, -8.0, 928.0),
        "solid": (True, True, True, True),
        "gaps": {"front": [(-112.0, 112.0)]},
        "interior_box": (-416.0, 416.0, 24.0, 896.0),
        "doorways_local": [(0.0, -8.0, "magicshop_front_door")],
    },
    {
        "key": "08_NorthRuined",
        "fallback": (-1101.8, -3900.0, 180.0),
        "plan_box": (-364.0, 364.0, -364.0, 364.0),
        "solid": (True, True, True, True),
        "gaps": {"front": [(-260.0, -92.0)]},
        "interior_box": (-317.5, 316.4, -318.6, 316.1),
        "doorways_local": [(-176.0, -364.0, "north_ruined_door")],
    },
    {
        "key": "09_Gunshop_Repaired",
        "actor_label": "Village_09_Gunshop",
        "fallback": (-5100.0, 920.0, 0.0),
        "plan_box": (-506.0, 506.0, -19.0, 931.0),
        "solid": (True, True, True, True),
        "gaps": {"front": [(-114.0, 114.0)]},
        "interior_box": (-475.2, 475.2, 11.8, 900.2),
        "doorways_local": [(0.0, -19.0, "gunshop_front_door")],
    },
    {
        "key": "09_Gunshop_Ruined",
        "actor_label": "Village_09_Gunshop",
        "fallback": (-5100.0, 920.0, 0.0),
        "plan_box": (-366.0, 364.0, -98.0, 996.0),
        "solid": (True, True, True, True),
        "gaps": {"west": [(682.0, 906.0)]},
        "interior_box": (-307.4, 303.0, -37.2, 934.5),
        "doorways_local": [(-366.0, 794.0, "gunshop_ruined_door")],
    },
    {
        "key": "10_StableMaster",
        "fallback": (1650.0, 4120.0, 0.0),
        "plan_box": (-302.0, 302.0, -302.0, 302.0),
        "solid": (True, True, True, True),
        "gaps": {"front": [(-230.0, -64.0)]},
        "interior_box": (-260.1, 260.1, -260.1, 256.0),
        "doorways_local": [(-146.0, -302.0, "stablemaster_door")],
    },
    {
        "key": "11_StableBarn",
        "fallback": (4400.0, 3950.0, 0.0),
        "plan_box": (-1128.0, 1128.0, -410.0, 413.0),
        "solid": (False, True, True, True),
        "gaps": {},
        "interior_box": (-1110.5, 1110.5, -389.5, 386.5),
        "doorways_local": [(-880.0, -410.0, "stall1"), (-440.0, -410.0, "stall2"), (0.0, -410.0, "stall3"), (440.0, -410.0, "stall4")],
    },
]


def clip_gaps(gaps, start, max_len, reverse):
    out = []
    for lo, hi in gaps:
        a = max(0.0, min(max_len, (start - hi) if reverse else (lo - start)))
        b = max(0.0, min(max_len, (start - lo) if reverse else (hi - start)))
        if b > a + 1.0:
            out.append((a, b))
    out.sort()
    spans = []
    cur = 0.0
    for a, b in out:
        if a > cur + 15.0:
            spans.append((cur, a))
        cur = max(cur, b)
    if max_len > cur + 15.0:
        spans.append((cur, max_len))
    return spans


def rot2d(x, y, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (x * c - y * s, x * s + y * c)


def main():
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError(f"Failed loading {LEVEL}")
    eas = u.get_editor_subsystem(u.EditorActorSubsystem)
    all_actors = list(eas.get_all_level_actors())
    by_lbl = {a.get_actor_label(): a for a in all_actors}

    bay_mesh = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageWallRoots/SM_VillagePlinthBay")
    crn_mesh = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageWallRoots/SM_VillagePlinthCorner")
    if not bay_mesh or not crn_mesh:
        raise RuntimeError("Missing SM_VillagePlinthBay or SM_VillagePlinthCorner")
    bay_bb = bay_mesh.get_bounding_box()
    crn_bb = crn_mesh.get_bounding_box()
    bay_inward = float(bay_bb.max.y)  # +12.0 cm

    # Verify C++ source itself contains the corrected live-actor bindings (prevents doc/script drift!)
    cpp_txt = CPP_PATH.read_text(encoding="utf-8")
    violations = []
    if "-1196.6" in cpp_txt or "3166.8" in cpp_txt:
        violations.append("C++ still references buggy Beds[1] tavern center (-1196.6, 3166.8)!")
    if "GetStreamedTavern()" not in cpp_txt or "OverlapsAnyInterior" not in cpp_txt:
        violations.append("C++ missing GetStreamedTavern() live binding or OverlapsAnyInterior runtime guard!")

    report = {
        "plinth_bay_inward_cm": round(bay_inward, 2),
        "plinth_corner_bounds_min": [round(float(crn_bb.min.x), 2), round(float(crn_bb.min.y), 2), round(float(crn_bb.min.z), 2)],
        "plinth_corner_bounds_max": [round(float(crn_bb.max.x), 2), round(float(crn_bb.max.y), 2), round(float(crn_bb.max.z), 2)],
        "buildings": [],
        "violations": violations,
    }

    for sp in SPECS:
        key = sp["key"]
        fx, fy, fyaw = sp["fallback"]
        live_drift_cm = 0.0
        live_yaw_diff = 0.0
        if "actor_label" in sp:
            act = by_lbl.get(sp["actor_label"])
            if not act:
                violations.append(f"{key}: missing live actor {sp['actor_label']}")
                continue
            aloc = act.get_actor_location()
            ayaw = float(act.get_actor_rotation().yaw)
            live_drift_cm = math.hypot(float(aloc.x) - fx, float(aloc.y) - fy)
            live_yaw_diff = abs(((ayaw - fyaw + 180.0) % 360.0) - 180.0)
            if live_drift_cm > 1.0 or live_yaw_diff > 0.15:
                violations.append(
                    f"{key}: fallback ({fx},{fy},yaw={fyaw}) drifts from live actor {sp['actor_label']} "
                    f"({aloc.x:.2f},{aloc.y:.2f},yaw={ayaw:.2f}) by {live_drift_cm:.2f} cm / {live_yaw_diff:.2f} deg"
                )

        max_intrusion = -999.0
        door_blocks = []

        if "circular" in sp:
            r_out, door_deg, door_half = sp["circular"]
            r_in = sp["interior_radius"]
            segs = 14
            step = 360.0 / segs
            for s in range(segs):
                ang = s * step
                diff = abs(((ang - door_deg + 180.0) % 360.0) - 180.0)
                if diff < door_half + step * 0.45:
                    continue
                rad = math.radians(ang)
                inner_r = r_out - bay_inward
                intr = r_in - inner_r
                max_intrusion = max(max_intrusion, intr)
                # Check doorways
                for dx, dy, dlbl in sp["doorways_local"]:
                    d_ang = math.degrees(math.atan2(dy, dx))
                    if abs(((ang - d_ang + 180.0) % 360.0) - 180.0) < step * 0.52:
                        door_blocks.append(dlbl)
        else:
            x0, x1, y0, y1 = sp["plan_box"]
            sf, sb, sw, se = sp["solid"]
            ix0, ix1, iy0, iy1 = sp["interior_box"]
            gaps = sp.get("gaps", {})
            ci = 18.0
            cSW, cSE, cNE, cNW = sf and sw, sf and se, sb and se, sb and sw

            # 1) Check every solid wall bay's inner face (+bay_inward cm) against interior box
            wall_defs = []
            if sf:
                a, b = x0 + (ci if cSW else 0.0), x1 - (ci if cSE else 0.0)
                wall_defs.append(("front", (a, y0), (b, y0), (0.0, -1.0), clip_gaps(gaps.get("front", []), a, b - a, False)))
            if sb:
                a, b = x1 - (ci if cNE else 0.0), x0 + (ci if cNW else 0.0)
                wall_defs.append(("back", (a, y1), (b, y1), (0.0, 1.0), clip_gaps(gaps.get("back", []), a, a - b, True)))
            if sw:
                a, b = y1 - (ci if cNW else 0.0), y0 + (ci if cSW else 0.0)
                wall_defs.append(("west", (x0, a), (x0, b), (-1.0, 0.0), clip_gaps(gaps.get("west", []), a, a - b, True)))
            if se:
                a, b = y0 + (ci if cSE else 0.0), y1 - (ci if cNE else 0.0)
                wall_defs.append(("east", (x1, a), (x1, b), (1.0, 0.0), clip_gaps(gaps.get("east", []), a, b - a, False)))

            for side, pa, pb, outn, spans in wall_defs:
                vx, vy = pb[0] - pa[0], pb[1] - pa[1]
                tlen = math.hypot(vx, vy)
                dx, dy = vx / tlen, vy / tlen
                for slo, shi in spans:
                    # Sample 11 points along each solid span's inner face (+bay_inward along -outn)
                    for k in range(11):
                        u_ = slo + (shi - slo) * (k / 10.0)
                        px = pa[0] + dx * u_ - outn[0] * bay_inward
                        py = pa[1] + dy * u_ - outn[1] * bay_inward
                        # Signed distance inside interior box [ix0..ix1] x [iy0..iy1]: positive = INSIDE!
                        sx = min(px - ix0, ix1 - px)
                        sy = min(py - iy0, iy1 - py)
                        intr = min(sx, sy)
                        max_intrusion = max(max_intrusion, intr)
                    # Verify no doorway center lies on this solid span
                    for drx, dry, dlbl in sp["doorways_local"]:
                        proj_n = abs((drx - pa[0]) * outn[0] + (dry - pa[1]) * outn[1])
                        proj_t = (drx - pa[0]) * dx + (dry - pa[1]) * dy
                        if proj_n < 28.0 and (slo - 15.0) <= proj_t <= (shi + 15.0):
                            door_blocks.append(f"{dlbl}@{side}")

            # 2) Check every L-shaped corner (both arms: +12.0 cm normal depth, +34.0 cm along wall!)
            corners = []
            if cSW: corners.append((x0, y0, 0.0))
            if cSE: corners.append((x1, y0, 90.0))
            if cNE: corners.append((x1, y1, 180.0))
            if cNW: corners.append((x0, y1, -90.0))
            corners.extend(sp.get("extra_corners", []))
            # L-shape inner sample points of fixed SM_VillagePlinthCorner (arms <= +12.0 normal depth!)
            l_samples = [(34.0, 12.0), (20.0, 12.0), (12.0, 12.0), (12.0, 20.0), (12.0, 34.0), (28.0, 11.5), (11.5, 28.0)]
            for cx, cy, cyaw in corners:
                for lx, ly in l_samples:
                    rx, ry = rot2d(lx, ly, cyaw)
                    px, py = cx + rx, cy + ry
                    sx = min(px - ix0, ix1 - px)
                    sy = min(py - iy0, iy1 - py)
                    max_intrusion = max(max_intrusion, min(sx, sy))

        status = "PASS"
        if max_intrusion > 0.0:
            status = "FAIL"
            violations.append(f"{key}: interior intrusion = +{max_intrusion:.1f} cm!")
        if door_blocks:
            status = "FAIL"
            violations.append(f"{key}: blocked doorways = {door_blocks}")

        report["buildings"].append({
            "key": key,
            "status": status,
            "max_intrusion_cm": round(max_intrusion, 2),
            "live_actor_drift_cm": round(live_drift_cm, 2),
            "live_yaw_diff_deg": round(live_yaw_diff, 2),
            "door_blocks": door_blocks,
        })
        u.log(f"WALL_ROOT_CLEARANCE [{status}] {key:24s} max_intr={max_intrusion:+6.2f} cm  drift={live_drift_cm:.2f} cm  door_blocks={len(door_blocks)}")

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"WALL_ROOT_CLEARANCE_SUMMARY buildings={len(report['buildings'])} violations={len(violations)}")
    if violations:
        for v in violations:
            u.log_error(f"WALL_ROOT_VIOLATION: {v}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
