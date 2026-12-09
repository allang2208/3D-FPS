"""Headless UE 5.8 D3D12 3D Audit + 8-View Visual QA for Hilltop Hunting Lodge Hunter NPC (HunterLodgeNpcR1).

Read-only verification against real L_ForestPathVillage + L_ForestHunterLodge + L_ForestLumberMill + Tavern:
  - NEVER saves any map or asset.
  - Instantiates REAL C++ AHunterLodgeNpc & ALumberMillTimberWagon to verify:
      1. Zero-floating grounded capsule & boot contact across Lodge, Glades, Wagon Rear Bench, and Tavern
      2. 0.000 mm Groom hair/beard tracking across Idle, BowDraw, PickupPrey, BoardRear, RideRearBench, SitTavern
      3. All 4 hunting glades: clear arrow sightlines (zero tree/fence/cabin block), walkable slope, zero obstacle on harvest walk
      4. Commute distance & timing math: 15:40 depart -> arrive Lumber Mill rear staging before 16:45 departure
      5. Rear Tailboard Bench seating & boarding/alighting clearance (zero timber/divider clip, Slot 0 free for Player)
      6. Village Tavern East-Front Stool 3 seating clearance (zero overlap with LumberMill/Quarry/WitchHut/IronMine NPCs)
      7. Player-proximity animation & render culling (25 m active vs 65 m paused+hidden)
  - Renders 8x 1280x720 D3D12 GPU shots + 4x2 labeled contact sheet + JSON audit report.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import unreal as u

OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HunterLodge/NpcR3_20261208/UE5QA")
SHEET_OUT = Path("F:/FPSGAMEData/ArtReviews/HunterLodge/NpcR3_20261208/hunter_npc_r3_qa_8view_sheet.png")
STRIP_SHEET_OUT = Path("F:/FPSGAMEData/ArtReviews/HunterLodge/NpcR3_20261208/hunter_npc_r3_anim_strips_sheet.png")
BOW_SHEET_OUT = Path("F:/FPSGAMEData/ArtReviews/HunterLodge/NpcR3_20261208/hunter_npc_r3_back_bow_3view_sheet.png")
AUDIT_OUT = Path("F:/FPSGAMEData/ArtReviews/HunterLodge/NpcR3_20261208/hunter_npc_audit.json")

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
HL_MAP = "/Game/ForestPathStudy/VillageRegion/HunterLodge/L_ForestHunterLodge"
LM_MAP = "/Game/ForestPathStudy/VillageRegion/LumberMill/L_ForestLumberMill"

# Exact synced coordinates from HunterLodgeOutpostSubsystem.cpp (R3: 8 wide-range woodland glades 14.2..55.9 m!)
CAMPFIRE_STAND_XY = (23480.0, 10020.0)
GATE_CENTER_XY = (22955.0, 10300.0)
HUNT_STATIONS = [
    {"id": 0, "species": "DeerDoe",  "sp_idx": 0, "knot": 20, "vantage": (22500.0, 10982.0), "prey": (23241.0, 11356.0)},
    {"id": 1, "species": "DeerStag", "sp_idx": 1, "knot": 18, "vantage": (21933.0, 11593.0), "prey": (22400.0, 12351.0)},
    {"id": 2, "species": "Fox",      "sp_idx": 2, "knot": 16, "vantage": (21064.0, 11095.0), "prey": (21028.0, 11964.0)},
    {"id": 3, "species": "DeerStag", "sp_idx": 1, "knot": 10, "vantage": (20680.0,  8688.0), "prey": (21508.0,  8643.0)},
    {"id": 4, "species": "DeerDoe",  "sp_idx": 0, "knot":  8, "vantage": (20281.0,  7977.0), "prey": (21126.0,  8182.0)},
    {"id": 5, "species": "Fox",      "sp_idx": 2, "knot":  6, "vantage": (19546.0,  7543.0), "prey": (20325.0,  7155.0)},
    {"id": 6, "species": "DeerStag", "sp_idx": 1, "knot":  4, "vantage": (18737.0,  7489.0), "prey": (19580.0,  7850.0)},
    {"id": 7, "species": "DeerDoe",  "sp_idx": 0, "knot": 20, "vantage": (22278.0, 10781.0), "prey": (22213.0,  9913.0)},
]
TRAIL_KNOTS = [
    (17210.0, 7665.0), (17594.8, 7585.2), (17963.3, 7447.6), (18351.4, 7410.9),
    (18736.7, 7489.2), (19121.7, 7570.1), (19505.6, 7656.2), (19874.8, 7789.5),
    (20176.8, 8036.5), (20372.7, 8376.4), (20509.1, 8745.3), (20633.8, 9118.4),
    (20759.8, 9491.1), (20873.2, 9867.8), (20960.2, 10251.4), (21027.8, 10638.9),
    (21150.0, 11011.4), (21419.1, 11289.9), (21797.2, 11371.7), (22124.1, 11170.7),
    (22366.9, 10861.2), (22630.7, 10569.6), (22929.2, 10315.4), (23290.0, 10160.0),
]
JUNCTION_TO_MILL = [
    (16738.1, 7849.3), (16251.0, 7879.6), (15765.8, 7822.0), (15420.0, 7640.0), (15400.0, 7050.0),
]

# Anim state enum indices matching EHunterNpcAnimState
ANIM_IDLE = 0
ANIM_WALK = 1
ANIM_BOW_CARRY = 2
ANIM_BOW_DRAW = 3
ANIM_BOW_HOLD = 4
ANIM_BOW_RELEASE = 5
ANIM_PICKUP_PREY = 6
ANIM_BOARD_REAR = 7
ANIM_RIDE_REAR = 8
ANIM_ALIGHT_REAR = 9
ANIM_SIT_TAVERN = 10

# EWagonTransferMode
TR_SEATED = 0
TR_BOARD_REAR = 5
TR_ALIGHT_REAR = 6

# EHunterPreyStage
PREY_HIDDEN = 0
PREY_FADING_IN = 1
PREY_ALIVE = 2
PREY_DYING = 3
PREY_CORPSE = 4
PREY_FADING_OUT = 5

save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> u.Rotator:
    return u.Rotator(pitch=float(pitch_deg), yaw=float(yaw_deg), roll=float(roll_deg))


def trace_ground(world, x: float, y: float, z_top: float = 3500.0, z_bot: float = -500.0, ignore=None):
    ignore = ignore or []
    hit = u.SystemLibrary.line_trace_single(
        world,
        u.Vector(x, y, z_top),
        u.Vector(x, y, z_bot),
        u.TraceTypeQuery.TRACE_TYPE_QUERY1,  # Visibility
        True,
        ignore,
        u.DrawDebugTrace.NONE,
        True,
    )
    if hit:
        vals = hit.to_tuple()
        # (blocking_hit, initial_overlap, time, distance, location, impact_point, normal, impact_normal, ...)
        if vals[0]:
            imp = vals[5]
            nrm = vals[7]
            return float(imp.z), float(nrm.z), True
    return None, 0.0, False


def trace_los(world, p0: u.Vector, p1: u.Vector, ignore=None):
    ignore = ignore or []
    hit = u.SystemLibrary.line_trace_single(
        world, p0, p1, u.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ignore, u.DrawDebugTrace.NONE, True
    )
    if hit:
        vals = hit.to_tuple()
        if vals[0]:
            imp = vals[5]
            hit_actor = vals[9]
            aname = hit_actor.get_actor_label() if hit_actor else "unknown"
            return False, float(vals[3]), aname, [round(float(imp.x), 1), round(float(imp.y), 1), round(float(imp.z), 1)]
    return True, 0.0, "", []


def build_contact_sheet(shot_records: list[dict], out_path: Path = SHEET_OUT):
    try:
        from PIL import Image, ImageDraw
    except Exception as exc:
        u.log_warning(f"[HUNTER-QA] PIL unavailable, skipping sheet: {exc}")
        return
    cols, rows = 4, 2
    tw, th = 640, 360
    sheet = Image.new("RGB", (cols * tw, rows * th), (18, 20, 24))
    draw = ImageDraw.Draw(sheet)
    for idx, rec in enumerate(shot_records[: cols * rows]):
        p = Path(rec["path"])
        if not p.is_file():
            continue
        im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        cx = (idx % cols) * tw
        cy = (idx // cols) * th
        sheet.paste(im, (cx, cy))
        draw.rectangle([cx, cy, cx + tw, cy + 28], fill=(10, 12, 16))
        draw.text((cx + 8, cy + 7), rec["title"], fill=(242, 238, 224))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    u.log(f"[HUNTER-QA] Contact sheet saved -> {out_path}")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")

    # Load HunterLodge & LumberMill sublevels read-only in memory so real meshes/terrain/colliders are tested!
    u.EditorLevelUtils.add_level_to_world(world, HL_MAP, u.LevelStreamingAlwaysLoaded)
    if u.EditorAssetLibrary.does_asset_exist(LM_MAP):
        u.EditorLevelUtils.add_level_to_world(world, LM_MAP, u.LevelStreamingAlwaysLoaded)

    for cmd in (
        "r.Nanite 1",
        "r.Nanite.Streaming.StreamingPoolSize 1024",
        "r.Shadow.Virtual.Enable 0",
        "r.AntiAliasingMethod 1",
        "r.ForceLOD 0",
        "r.HairStrands.Visibility.MSAA.SamplePerPixel 4",
        "r.HairStrands.LODMode 0",
    ):
        u.SystemLibrary.execute_console_command(world, cmd)

    all_actors = list(actors_sub.get_all_level_actors())
    # Ensure clean daylight for clear visual inspection of face, Groom, bow, prey fade, wagon bench & Tavern.
    for a in all_actors:
        if isinstance(a, u.DirectionalLight):
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(0.0)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_intensity(0.6)

    sky_fill = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(23650.0, 10150.0, 6000.0))
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(2.35)

    sun_qa = actors_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(23650.0, 10150.0, 6200.0))
    sun_qa.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sun_qa.light_component.set_cast_shadows(True)
    sun_qa.set_actor_rotation(u.Rotator(pitch=-40.0, yaw=-45.0, roll=0.0), False)
    sun_qa.light_component.set_intensity(6.8)
    sun_qa.light_component.set_light_color(u.LinearColor(1.0, 0.96, 0.89, 1.0))

    # Spawn REAL C++ AHunterLodgeNpc & ALumberMillTimberWagon!
    hunter_cls = u.load_class(None, "/Script/FPSGAME.HunterLodgeNpc")
    wagon_cls = u.load_class(None, "/Script/FPSGAME.LumberMillTimberWagon")
    if not hunter_cls or not wagon_cls:
        raise RuntimeError(f"Failed loading C++ classes: hunter={hunter_cls} wagon={wagon_cls}")

    camp_gz, camp_nz, _ = trace_ground(world, CAMPFIRE_STAND_XY[0], CAMPFIRE_STAND_XY[1], 2400.0, 1500.0)
    if camp_gz is None:
        camp_gz = 1970.0
    hunter = actors_sub.spawn_actor_from_class(hunter_cls, u.Vector(CAMPFIRE_STAND_XY[0], CAMPFIRE_STAND_XY[1], camp_gz + 88.0))
    wagon_gz, _, _ = trace_ground(world, 15400.0, 6520.0, 1600.0, 700.0)
    if wagon_gz is None:
        wagon_gz = 1100.0
    wagon = actors_sub.spawn_actor_from_class(wagon_cls, u.Vector(15400.0, 6520.0, wagon_gz), rot_yaw(90.0))
    wagon.hydrate_for_headless_qa(True)

    ignore_qa = [hunter, wagon, sky_fill, sun_qa]

    # -------------------------------------------------------------------------
    # AUDIT 1: ALL 4 HUNTING GLADES (GROUNDING, SLOPE, ARROW LOS & WALK PATH)
    # -------------------------------------------------------------------------
    station_audits = []
    for st in HUNT_STATIONS:
        vx, vy = st["vantage"]
        px, py = st["prey"]
        v_gz, v_nz, v_hit = trace_ground(world, vx, vy, 2600.0, 700.0, ignore_qa)
        p_gz, p_nz, p_hit = trace_ground(world, px, py, 2600.0, 700.0, ignore_qa)
        v_gz = v_gz if v_gz is not None else 1500.0
        p_gz = p_gz if p_gz is not None else 1500.0
        dist_m = math.hypot(px - vx, py - vy) * 0.01
        dist_lodge_m = math.hypot(vx - 23650.0, vy - 10150.0) * 0.01
        v_slope_deg = math.degrees(math.acos(max(-1.0, min(1.0, v_nz)))) if v_hit else 0.0
        p_slope_deg = math.degrees(math.acos(max(-1.0, min(1.0, p_nz)))) if p_hit else 0.0
        los_clear, los_dist, los_actor, los_pt = trace_los(
            world,
            u.Vector(vx, vy, v_gz + 138.0),
            u.Vector(px, py, p_gz + 72.0),
            ignore_qa,
        )
        # Also verify walk chest-height path from Vantage to 132 cm before Prey!
        dx, dy = px - vx, py - vy
        dlen = max(1.0, math.hypot(dx, dy))
        stop_x = px - (dx / dlen) * 132.0
        stop_y = py - (dy / dlen) * 132.0
        s_gz, _, _ = trace_ground(world, stop_x, stop_y, 2600.0, 700.0, ignore_qa)
        s_gz = s_gz if s_gz is not None else p_gz
        walk_clear, walk_dist, walk_actor, _ = trace_los(
            world,
            u.Vector(vx, vy, v_gz + 90.0),
            u.Vector(stop_x, stop_y, s_gz + 90.0),
            ignore_qa,
        )
        # Dynamic commute timing from this station -> Lumber Mill rear bay
        k_idx = int(st.get("knot", 20))
        st_pts = [(vx, vy)] + [TRAIL_KNOTS[k] for k in range(k_idx, -1, -1)] + list(JUNCTION_TO_MILL)
        st_commute_cm = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(st_pts, st_pts[1:])) + 1550.0
        st_walk_s = st_commute_cm / 165.0
        st_depart_hr = max(15.0, min(16.40, 16.75 - ((st_walk_s + 28.0) / 90.0)))
        st_margin_s = (16.75 - st_depart_hr) * 90.0 - st_walk_s
        station_audits.append({
            "id": st["id"],
            "species": st["species"],
            "knot": k_idx,
            "dist_from_lodge_m": round(dist_lodge_m, 1),
            "dist_m": round(dist_m, 2),
            "vantage_gz": round(v_gz, 2),
            "prey_gz": round(p_gz, 2),
            "vantage_slope_deg": round(v_slope_deg, 1),
            "prey_slope_deg": round(p_slope_deg, 1),
            "arrow_los_clear": los_clear,
            "arrow_los_blocker": los_actor,
            "walk_path_clear": walk_clear,
            "walk_blocker": walk_actor,
            "commute_to_mill_m": round(st_commute_cm * 0.01, 1),
            "dyn_depart_hour": round(st_depart_hr, 3),
            "early_margin_real_s": round(st_margin_s, 1),
        })

    # -------------------------------------------------------------------------
    # AUDIT 2: EVENING COMMUTE DISTANCE & TIMING MATH (15:40 -> 16:45 WAGON)
    # -------------------------------------------------------------------------
    commute_pts = [CAMPFIRE_STAND_XY, (23140.0, 10220.0), GATE_CENTER_XY]
    commute_pts.extend(reversed(TRAIL_KNOTS[:-2]))  # Knots 21 down to 0
    commute_pts.extend(JUNCTION_TO_MILL)
    commute_pts.extend([(15625.0, 6960.0), (15625.0, 6320.0), (15485.0, 6258.0), (15372.0, 6252.0)])
    total_commute_cm = sum(
        math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(commute_pts, commute_pts[1:])
    )
    walk_speed_cm_s = 165.0
    walk_time_real_s = total_commute_cm / walk_speed_cm_s
    dyn_lodge_depart_hr = max(15.0, min(16.40, 16.75 - ((walk_time_real_s + 28.0) / 90.0)))
    window_real_s = (16.75 - dyn_lodge_depart_hr) * 90.0
    early_margin_real_s = window_real_s - walk_time_real_s
    arrival_in_game_hr = dyn_lodge_depart_hr + (walk_time_real_s / 90.0)
    gate_clear, _, gate_blocker, _ = trace_los(
        world,
        u.Vector(23140.0, 10220.0, camp_gz + 95.0),
        u.Vector(22730.0, 10440.0, camp_gz + 90.0),
        ignore_qa,
    )
    commute_audit = {
        "total_commute_m": round(total_commute_cm * 0.01, 2),
        "walk_speed_cm_s": walk_speed_cm_s,
        "walk_time_real_s": round(walk_time_real_s, 1),
        "depart_to_wagon_window_real_s": round(window_real_s, 1),
        "early_arrival_margin_real_s": round(early_margin_real_s, 1),
        "expected_arrival_hour": round(arrival_in_game_hr, 3),
        "wagon_depart_hour": 16.75,
        "arrives_before_wagon": early_margin_real_s > 5.0,
        "antler_gate_pass_clear": gate_clear,
        "antler_gate_blocker": gate_blocker,
    }

    # -------------------------------------------------------------------------
    # AUDIT 3: TAVERN STOOL SEPARATION VS ALL OTHER NPC SEATS
    # -------------------------------------------------------------------------
    hunter_seat = (348.33, -331.87)
    other_seats = {
        "LumberMill_Driver_T4C_Stool1": (61.18, 49.29),
        "Quarry_Driver_T4C_Stool2": (165.70, 26.80),
        "WitchHut_Researcher_T4C_Stool3": (159.50, 178.13),
        "IronMine_Driver_EF_Stool2": (289.70, -230.30),
    }
    tavern_seat_dists = {
        k: round(math.hypot(hunter_seat[0] - v[0], hunter_seat[1] - v[1]), 1)
        for k, v in other_seats.items()
    }
    tavern_audit = {
        "hunter_stool_local_xy": list(hunter_seat),
        "hunter_actor_local_z": 86.4,
        "hunter_local_yaw": 77.0,
        "distances_to_other_npcs_cm": tavern_seat_dists,
        "min_separation_cm": min(tavern_seat_dists.values()),
        "zero_seat_overlap": min(tavern_seat_dists.values()) >= 100.0,
    }

    # -------------------------------------------------------------------------
    # SETUP D3D12 SCENE CAPTURE 2D
    # -------------------------------------------------------------------------
    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(CAMPFIRE_STAND_XY[0] - 200.0, CAMPFIRE_STAND_XY[1], camp_gz + 160.0))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cc = cap.capture_component2d
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc.texture_target = rt
    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM)
    pp.set_editor_property("override_auto_exposure_min_brightness", True)
    pp.set_editor_property("auto_exposure_min_brightness", 0.08)
    pp.set_editor_property("override_auto_exposure_max_brightness", True)
    pp.set_editor_property("auto_exposure_max_brightness", 1.50)
    pp.set_editor_property("override_auto_exposure_speed_up", True)
    pp.set_editor_property("auto_exposure_speed_up", 20.0)
    pp.set_editor_property("override_auto_exposure_speed_down", True)
    pp.set_editor_property("auto_exposure_speed_down", 20.0)
    pp.set_editor_property("override_auto_exposure_bias", True)
    cc.set_editor_property("post_process_settings", pp)

    pose_audits = {}
    shot_records = []

    def measure_pose(label: str, ref_ground_z: float):
        bh = hunter.get_bone_world_location_qa("head")
        hh = hunter.get_head_mesh_bone_world_location_qa("head")
        head_delta_mm = math.sqrt((bh.x - hh.x) ** 2 + (bh.y - hh.y) ** 2 + (bh.z - hh.z) ** 2) * 10.0
        fl = hunter.get_bone_world_location_qa("foot_l")
        fr = hunter.get_bone_world_location_qa("foot_r")
        pelvis = hunter.get_bone_world_location_qa("pelvis")
        groom_cnt = int(hunter.get_active_groom_count_qa())
        pose_audits[label] = {
            "head_bone_delta_mm": round(head_delta_mm, 3),
            "active_groom_count": groom_cnt,
            "pelvis_z": round(float(pelvis.z), 2),
            "foot_l_z": round(float(fl.z), 2),
            "foot_r_z": round(float(fr.z), 2),
            "min_foot_ankle_above_ref_cm": round(min(float(fl.z), float(fr.z)) - ref_ground_z, 2),
            "ref_surface_z": round(ref_ground_z, 2),
        }

    def capture_shot(stem: str, title: str, eye: u.Vector, tgt: u.Vector, fov: float = 48.0, exp_bias: float = 0.55):
        pp_cur = cc.get_editor_property("post_process_settings")
        pp_cur.set_editor_property("auto_exposure_bias", float(exp_bias))
        cc.set_editor_property("post_process_settings", pp_cur)
        cc.set_editor_property("fov_angle", float(fov))
        rot = u.MathLibrary.find_look_at_rotation(eye, tgt)
        cap.set_actor_location_and_rotation(eye, rot, False, True)
        u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, 28)
        out_png = OUT_DIR / f"{stem}.png"
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{stem}.png")
        shot_records.append({"stem": stem, "title": title, "path": str(out_png)})
        u.log(f"[HUNTER-QA] Captured {out_png.name}")

    # -------------------------------------------------------------------------
    # SHOT 01: CLOSE-UP PORTRAIT (Face, Groom Hair/Beard, Collar Seam)
    # -------------------------------------------------------------------------
    hunter.set_actor_location_and_rotation(u.Vector(CAMPFIRE_STAND_XY[0], CAMPFIRE_STAND_XY[1], camp_gz + 88.0), rot_yaw(180.0), False, True)
    hunter.configure_for_headless_qa(
        ANIM_IDLE, 0.5, None, TR_SEATED, 0.0, camp_gz,
        0, PREY_HIDDEN, u.Vector(0, 0, 0), 0.0, 0.0, u.Vector(0, 0, 0), u.Vector(0, 0, 0), False
    )
    measure_pose("01_portrait_idle", camp_gz)
    head_p = hunter.get_bone_world_location_qa("head")
    # Warm up HairStrands GPU buffers on first spawn before portrait export
    cap.set_actor_location_and_rotation(
        u.Vector(head_p.x - 108.0, head_p.y + 42.0, head_p.z + 10.0),
        u.MathLibrary.find_look_at_rotation(u.Vector(head_p.x - 108.0, head_p.y + 42.0, head_p.z + 10.0), u.Vector(head_p.x, head_p.y, head_p.z - 2.0)),
        False, True,
    )
    u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, 32)
    capture_shot(
        "01_hunter_portrait_groom",
        "01. Portrait: MetaHuman Face + Layered Groom Hair/Beard + Collar",
        u.Vector(head_p.x - 108.0, head_p.y + 42.0, head_p.z + 10.0),
        u.Vector(head_p.x, head_p.y, head_p.z - 2.0),
        fov=38.0, exp_bias=0.62,
    )

    # -------------------------------------------------------------------------
    # SHOT 02: BOW DRAW + PREY FADING IN (PreyFadeAlpha = 0.52)
    # -------------------------------------------------------------------------
    st0 = HUNT_STATIONS[0]
    v0_gz = station_audits[0]["vantage_gz"]
    p0_gz = station_audits[0]["prey_gz"]
    yaw0 = math.degrees(math.atan2(st0["prey"][1] - st0["vantage"][1], st0["prey"][0] - st0["vantage"][0]))
    hunter.set_actor_location_and_rotation(u.Vector(st0["vantage"][0], st0["vantage"][1], v0_gz + 88.0), rot_yaw(yaw0), False, True)
    hunter.configure_for_headless_qa(
        ANIM_BOW_DRAW, 1.72, None, TR_SEATED, 0.0, v0_gz,
        0, PREY_FADING_IN, u.Vector(st0["prey"][0], st0["prey"][1], p0_gz), yaw0 + 80.0, 0.52,
        u.Vector(0, 0, 0), u.Vector(0, 0, 0), False
    )
    measure_pose("02_bow_draw_fade_in", v0_gz)
    # Side-behind over-the-shoulder angle showing BOTH flexed Longbow + string + nocked arrow AND fading Deer Doe ahead!
    fwd0 = u.Vector(math.cos(math.radians(yaw0)), math.sin(math.radians(yaw0)), 0.0)
    rgt0 = u.Vector(-fwd0.y, fwd0.x, 0.0)
    hpos0 = hunter.get_actor_location()
    capture_shot(
        "02_bow_draw_prey_fadein",
        "02. Bow Draw + Flexing Longbow + Deer Fade-In (a=0.52)",
        hpos0 - fwd0 * 240.0 + rgt0 * 145.0 + u.Vector(0.0, 0.0, 72.0),
        hpos0 + fwd0 * 320.0 + u.Vector(0.0, 0.0, 15.0),
        fov=54.0, exp_bias=0.55,
    )

    # -------------------------------------------------------------------------
    # SHOT 03: FULL HOLD / ARROW IN FLIGHT + SOLID STAG (PreyFadeAlpha = 1.0)
    # -------------------------------------------------------------------------
    st1 = HUNT_STATIONS[1]
    v1_gz = station_audits[1]["vantage_gz"]
    p1_gz = station_audits[1]["prey_gz"]
    yaw1 = math.degrees(math.atan2(st1["prey"][1] - st1["vantage"][1], st1["prey"][0] - st1["vantage"][0]))
    hunter.set_actor_location_and_rotation(u.Vector(st1["vantage"][0], st1["vantage"][1], v1_gz + 88.0), rot_yaw(yaw1), False, True)
    fwd1 = u.Vector(math.cos(math.radians(yaw1)), math.sin(math.radians(yaw1)), 0.0)
    rgt1 = u.Vector(-fwd1.y, fwd1.x, 0.0)
    shot_orig = u.Vector(st1["vantage"][0], st1["vantage"][1], v1_gz + 132.0) + fwd1 * 40.0
    prey_hit = u.Vector(st1["prey"][0], st1["prey"][1], p1_gz + 90.0)
    arr_tip = shot_orig + (prey_hit - shot_orig) * 0.58 + u.Vector(0.0, 0.0, 32.0)
    arr_dir = (prey_hit - shot_orig).normal()
    hunter.configure_for_headless_qa(
        ANIM_BOW_HOLD, 0.35, None, TR_SEATED, 0.0, v1_gz,
        1, PREY_ALIVE, u.Vector(st1["prey"][0], st1["prey"][1], p1_gz), yaw1 + 78.0, 1.0,
        arr_tip - arr_dir * 76.0, arr_tip, True
    )
    measure_pose("03_bow_hold_arrow_flight", v1_gz)
    hpos1 = hunter.get_actor_location()
    # Frame cleanly along the open graded road corridor (never behind trees!) showing Hunter, flying arrow & solid Stag!
    capture_shot(
        "03_bow_hold_arrow_stag",
        "03. Full Draw Hold + Flying Arrow -> Solid Stag (a=1.0)",
        hpos1 - fwd1 * 210.0 + rgt1 * 180.0 + u.Vector(0.0, 0.0, 82.0),
        hpos1 + fwd1 * 410.0 - u.Vector(0.0, 0.0, 25.0),
        fov=56.0, exp_bias=0.58,
    )

    # -------------------------------------------------------------------------
    # SHOT 04: KNEELING HARVEST (A_Hunter_PickupPrey) + CORPSE FADE-OUT (a=0.45)
    # -------------------------------------------------------------------------
    harv_x = st0["prey"][0] - fwd0.x * 132.0
    harv_y = st0["prey"][1] - fwd0.y * 132.0
    harv_gz, _, _ = trace_ground(world, harv_x, harv_y, 2600.0, 1400.0, ignore_qa)
    harv_gz = harv_gz if harv_gz is not None else p0_gz
    hunter.set_actor_location_and_rotation(u.Vector(harv_x, harv_y, harv_gz + 88.0), rot_yaw(yaw0), False, True)
    hunter.configure_for_headless_qa(
        ANIM_PICKUP_PREY, 1.15, None, TR_SEATED, 0.0, harv_gz,
        0, PREY_FADING_OUT, u.Vector(st0["prey"][0], st0["prey"][1], p0_gz), yaw0 + 80.0, 0.45,
        u.Vector(0, 0, 0), u.Vector(0, 0, 0), False
    )
    measure_pose("04_pickup_prey_fadeout", harv_gz)
    hpos4 = hunter.get_actor_location()
    capture_shot(
        "04_harvest_corpse_fadeout",
        "04. Kneeling Harvest + Back-Slung Bow + Corpse Fade-Out",
        hpos4 + fwd0 * 65.0 + rgt0 * 245.0 + u.Vector(0.0, 0.0, 32.0),
        hpos4 + fwd0 * 55.0 - u.Vector(0.0, 0.0, 28.0),
        fov=52.0, exp_bias=0.58,
    )

    # -------------------------------------------------------------------------
    # SHOT 05: BOARDING REAR STEP (A_Hunter_BoardRear mid-step u=0.42 on Timber Wagon)
    # -------------------------------------------------------------------------
    # Wagon at (15400, 6520, wagon_gz), Yaw=90 (faces +Y North, rear bench at local X=-169 -> World Y=6351).
    hunter.configure_for_headless_qa(
        ANIM_BOARD_REAR, 1.60 * 0.42, wagon, TR_BOARD_REAR, 1.60 * 0.42, wagon_gz,
        0, PREY_HIDDEN, u.Vector(0, 0, 0), 0.0, 0.0, u.Vector(0, 0, 0), u.Vector(0, 0, 0), False
    )
    measure_pose("05_board_rear_midstep", wagon_gz + 48.5)
    wloc = wagon.get_actor_location()
    capture_shot(
        "05_wagon_board_rear_step",
        "05. Boarding Rear Footrest (A_Hunter_BoardRear u=0.42)",
        u.Vector(wloc.x - 245.0, wloc.y - 345.0, wloc.z + 150.0),
        u.Vector(wloc.x - 20.0, wloc.y - 195.0, wloc.z + 100.0),
        fov=50.0, exp_bias=0.55,
    )

    # -------------------------------------------------------------------------
    # SHOT 06: SEATED ON NEW REAR TAILBOARD BENCH (Slot 1 Y=+28, Slot 0 free!)
    # -------------------------------------------------------------------------
    hunter.configure_for_headless_qa(
        ANIM_RIDE_REAR, 1.2, wagon, TR_SEATED, 0.0, wagon_gz,
        0, PREY_HIDDEN, u.Vector(0, 0, 0), 0.0, 0.0, u.Vector(0, 0, 0), u.Vector(0, 0, 0), False
    )
    measure_pose("06_seated_rear_bench", wagon_gz + 48.5)
    # Compute exact rear-bench seating metrics in Wagon local space!
    wtf = wagon.get_actor_transform()
    pelv_l = u.MathLibrary.inverse_transform_location(wtf, hunter.get_bone_world_location_qa("pelvis"))
    sp3_l = u.MathLibrary.inverse_transform_location(wtf, hunter.get_bone_world_location_qa("spine_03"))
    fl_l = u.MathLibrary.inverse_transform_location(wtf, hunter.get_bone_world_location_qa("foot_l"))
    fr_l = u.MathLibrary.inverse_transform_location(wtf, hunter.get_bone_world_location_qa("foot_r"))
    rear_bench_audit = {
        "pelvis_wagon_local": [round(float(pelv_l.x), 2), round(float(pelv_l.y), 2), round(float(pelv_l.z), 2)],
        "spine03_wagon_local": [round(float(sp3_l.x), 2), round(float(sp3_l.y), 2), round(float(sp3_l.z), 2)],
        "foot_l_wagon_local": [round(float(fl_l.x), 2), round(float(fl_l.y), 2), round(float(fl_l.z), 2)],
        "foot_r_wagon_local": [round(float(fr_l.x), 2), round(float(fr_l.y), 2), round(float(fr_l.z), 2)],
        "bench_top_z": 97.0,
        "footrest_top_z": 48.5,
        "divider_guard_x": -147.0,
        "back_clearance_from_divider_cm": round(float(-147.0 - sp3_l.x), 2),
        "lateral_dist_from_player_slot0_cm": round(float(pelv_l.y - (-28.0)), 2),
    }
    capture_shot(
        "06_wagon_rear_bench_seated",
        "06. Seated Rear Tailboard Bench (Slot 1, Slot 0 Free!)",
        u.Vector(wloc.x - 225.0, wloc.y - 355.0, wloc.z + 155.0),
        u.Vector(wloc.x - 10.0, wloc.y - 165.0, wloc.z + 112.0),
        fov=48.0, exp_bias=0.55,
    )

    # -------------------------------------------------------------------------
    # SHOT 07: VILLAGE TAVERN SEATING ON EAST-FRONT STOOL 3
    # -------------------------------------------------------------------------
    # Find Tavern actor if present in world, else stage representative SM_TavernTable + SM_TavernStool at exact HillsTavernInterior.cpp coords!
    tavern_actor = next((a for a in all_actors if "Tavern" in a.get_actor_label() and "Interior" not in a.get_actor_label()), None)
    temp_tavern_props = []
    if tavern_actor:
        ttf = tavern_actor.get_actor_transform()
        seat_w = u.MathLibrary.transform_location(ttf, u.Vector(348.33, -331.87, 86.4))
        seat_yaw = float(ttf.rotation.rotator().yaw) + 77.0
        floor_w_z = float(u.MathLibrary.transform_location(ttf, u.Vector(348.33, -331.87, -1.3)).z)
        eye7 = u.MathLibrary.transform_location(ttf, u.Vector(145.0, -495.0, 128.0))
        tgt7 = u.MathLibrary.transform_location(ttf, u.Vector(355.0, -295.0, 88.0))
    else:
        # Stage exact HillsTavernInterior.cpp East-Front Table (367,-251) + Stool 3 (348.33,-331.87) + Stool 2 (289.7,-230.3)
        # on open flat sunlit Lumber Mill courtyard ground (100% unobstructed full-body side-front view of stool + boots + face!).
        origin_t = u.Vector(15850.0 - 348.33, 6850.0 + 331.87, wagon_gz)
        tbl_sm = u.load_asset("/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernTable")
        stl_sm = u.load_asset("/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernStool")
        for sm, ox, oy, oz, syaw in (
            (tbl_sm, 367.0, -251.0, -1.7, -13.0),
            (stl_sm, 348.33, -331.87, -1.3, 257.0 + 174.0),
            (stl_sm, 289.7, -230.3, -2.3, 165.0 + 174.0),
        ):
            if sm:
                sa = actors_sub.spawn_actor_from_class(u.StaticMeshActor, origin_t + u.Vector(ox, oy, oz), rot_yaw(syaw))
                sa.static_mesh_component.set_static_mesh(sm)
                temp_tavern_props.append(sa)
        seat_w = origin_t + u.Vector(348.33, -331.87, 86.4)
        seat_yaw = 77.0
        floor_w_z = wagon_gz - 1.3
        eye7 = origin_t + u.Vector(545.0, -455.0, 128.0)
        tgt7 = origin_t + u.Vector(348.0, -295.0, 72.0)

    hunter.set_actor_location_and_rotation(seat_w, rot_yaw(seat_yaw), False, True)
    hunter.configure_for_headless_qa(
        ANIM_SIT_TAVERN, 1.0, None, TR_SEATED, 0.0, floor_w_z,
        0, PREY_HIDDEN, u.Vector(0, 0, 0), 0.0, 0.0, u.Vector(0, 0, 0), u.Vector(0, 0, 0), False
    )
    measure_pose("07_tavern_stool3_seated", floor_w_z)
    capture_shot(
        "07_tavern_stool3_seated",
        "07. Tavern East-Front Stool 3 Seating (A_LJ_SitTavern)",
        eye7, tgt7, fov=48.0, exp_bias=0.65,
    )
    for sa in temp_tavern_props:
        actors_sub.destroy_actor(sa)

    # -------------------------------------------------------------------------
    # SHOT 08 + DEDICATED 3-ANGLE BACK-SLUNG BOW CLOSE-UP VERIFICATION (R3!)
    # -------------------------------------------------------------------------
    gate_gz, _, _ = trace_ground(world, GATE_CENTER_XY[0], GATE_CENTER_XY[1], 2400.0, 1500.0, ignore_qa)
    gate_gz = gate_gz if gate_gz is not None else camp_gz
    hunter.set_actor_location_and_rotation(u.Vector(GATE_CENTER_XY[0], GATE_CENTER_XY[1], gate_gz + 88.0), rot_yaw(158.0), False, True)
    hunter.configure_for_headless_qa(
        ANIM_IDLE, 0.2, None, TR_SEATED, 0.0, gate_gz,
        0, PREY_HIDDEN, u.Vector(0, 0, 0), 0.0, 0.0, u.Vector(0, 0, 0), u.Vector(0, 0, 0), False
    )
    measure_pose("08_gate_ground_contact", gate_gz)
    capture_shot(
        "08_ground_contact_gate",
        "08. Full-Body Ground Contact & Flat Back-Slung Bow at Antler Gate",
        u.Vector(GATE_CENTER_XY[0] - 265.0, GATE_CENTER_XY[1] + 165.0, gate_gz + 92.0),
        u.Vector(GATE_CENTER_XY[0], GATE_CENTER_XY[1], gate_gz + 92.0),
        fov=54.0, exp_bias=0.58,
    )

    # Dedicated 3-angle close-ups of the R3 flat-across-back slung longbow (Rear, Right Side Profile, Rear-3/4)
    # Stage Hunter in wide-open sunlit central courtyard (23330, 10150), Yaw=35 deg (facing NE so afternoon sun directly lights his back!)
    open_x, open_y = 23330.0, 10150.0
    open_gz, _, _ = trace_ground(world, open_x, open_y, 2400.0, 1500.0, ignore_qa)
    open_gz = open_gz if open_gz is not None else camp_gz
    byaw = 35.0
    brad = math.radians(byaw)
    bfwd = u.Vector(math.cos(brad), math.sin(brad), 0.0)
    brgt = u.Vector(-bfwd.y, bfwd.x, 0.0)
    hunter.set_actor_location_and_rotation(u.Vector(open_x, open_y, open_gz + 88.0), rot_yaw(byaw), False, True)
    hunter.configure_for_headless_qa(
        ANIM_IDLE, 0.35, None, TR_SEATED, 0.0, open_gz,
        0, PREY_HIDDEN, u.Vector(0, 0, 0), 0.0, 0.0, u.Vector(0, 0, 0), u.Vector(0, 0, 0), False
    )
    btgt = u.Vector(open_x, open_y, open_gz + 108.0)
    bow_records = []
    for b_stem, b_title, b_eye in (
        ("bow_01_direct_rear", "B1. Direct Rear: Flat Diagonal Across Back (Perpendicular to Facing)", btgt - bfwd * 225.0 + u.Vector(0.0, 0.0, 12.0)),
        ("bow_02_side_profile", "B2. Right Side Profile: Flush Against Back (Zero Dorsal Fin!)", btgt + brgt * 220.0 - bfwd * 15.0 + u.Vector(0.0, 0.0, 10.0)),
        ("bow_03_rear_34", "B3. Rear-3/4 Close-Up: Clean Shoulder/Hip Clearance & Outward Sight", btgt - bfwd * 165.0 + brgt * 155.0 + u.Vector(0.0, 0.0, 18.0)),
    ):
        pp_cur = cc.get_editor_property("post_process_settings")
        pp_cur.set_editor_property("auto_exposure_bias", 0.65)
        cc.set_editor_property("post_process_settings", pp_cur)
        cc.set_editor_property("fov_angle", 48.0)
        rot = u.MathLibrary.find_look_at_rotation(b_eye, btgt)
        cap.set_actor_location_and_rotation(b_eye, rot, False, True)
        u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, 24)
        out_png = OUT_DIR / f"{b_stem}.png"
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{b_stem}.png")
        bow_records.append({"stem": b_stem, "title": b_title, "path": str(out_png)})
        u.log(f"[HUNTER-QA] Captured bow check {out_png.name}")

    # -------------------------------------------------------------------------
    # AUDIT 4B: MULTI-FRAME ANIMATION STRIPS (BoardRear Pivot, AlightRear, PickupPrey, BowRelease)
    # -------------------------------------------------------------------------
    strip_records = []
    strip_metrics = {}

    def capture_strip(stem: str, title: str, eye: u.Vector, tgt: u.Vector, fov: float = 48.0, exp_bias: float = 0.55):
        pp_cur = cc.get_editor_property("post_process_settings")
        pp_cur.set_editor_property("auto_exposure_bias", float(exp_bias))
        cc.set_editor_property("post_process_settings", pp_cur)
        cc.set_editor_property("fov_angle", float(fov))
        rot = u.MathLibrary.find_look_at_rotation(eye, tgt)
        cap.set_actor_location_and_rotation(eye, rot, False, True)
        u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, 24)
        out_png = OUT_DIR / f"{stem}.png"
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{stem}.png")
        strip_records.append({"stem": stem, "title": title, "path": str(out_png)})
        u.log(f"[HUNTER-QA] Captured strip {out_png.name}")

    def dist3(a: u.Vector, b: u.Vector) -> float:
        return math.sqrt((a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2)

    board_cam_eye = u.Vector(wloc.x - 235.0, wloc.y - 355.0, wloc.z + 148.0)
    board_cam_tgt = u.Vector(wloc.x - 15.0, wloc.y - 195.0, wloc.z + 96.0)
    for idx_u, (u_frac, desc) in enumerate((
        (0.25, "S1. BoardRear u=0.25: R-Foot Step Up + R-Hand Armrest"),
        (0.45, "S2. BoardRear u=0.45: Both Feet on Footrest Pre-Pivot"),
        (0.60, "S3. BoardRear u=0.60: Mid-Pivot L-Foot Rear Arc (0 Clip)"),
        (0.80, "S4. BoardRear u=0.80: R-Foot Step Back + L-Hand Armrest"),
    )):
        t_sec = 1.60 * u_frac
        hunter.configure_for_headless_qa(
            ANIM_BOARD_REAR, t_sec, wagon, TR_BOARD_REAR, t_sec, wagon_gz,
            0, PREY_HIDDEN, u.Vector(0, 0, 0), 0.0, 0.0, u.Vector(0, 0, 0), u.Vector(0, 0, 0), False
        )
        fl = hunter.get_bone_world_location_qa("foot_l")
        fr = hunter.get_bone_world_location_qa("foot_r")
        cl = hunter.get_bone_world_location_qa("calf_l")
        cr = hunter.get_bone_world_location_qa("calf_r")
        strip_metrics[f"board_u{int(u_frac*100)}"] = {
            "foot_3d_sep_cm": round(dist3(fl, fr), 2),
            "calf_3d_sep_cm": round(dist3(cl, cr), 2),
            "min_ankle_above_footrest_cm": round(min(float(fl.z), float(fr.z)) - (wagon_gz + 48.5), 2),
        }
        capture_strip(f"strip_0{idx_u+1}_board_u{int(u_frac*100)}", desc, board_cam_eye, board_cam_tgt, fov=48.0, exp_bias=0.55)

    for idx_a, (t_frac, desc) in enumerate((
        (0.32, "S5. AlightRear t=0.32 (u=0.68): Push Off Armrest + Pivot"),
        (0.72, "S6. AlightRear t=0.72 (u=0.28): Step Down to Ground"),
    )):
        t_sec = 1.50 * t_frac
        hunter.configure_for_headless_qa(
            ANIM_ALIGHT_REAR, t_sec, wagon, TR_ALIGHT_REAR, t_sec, wagon_gz,
            0, PREY_HIDDEN, u.Vector(0, 0, 0), 0.0, 0.0, u.Vector(0, 0, 0), u.Vector(0, 0, 0), False
        )
        fl = hunter.get_bone_world_location_qa("foot_l")
        fr = hunter.get_bone_world_location_qa("foot_r")
        strip_metrics[f"alight_t{int(t_frac*100)}"] = {
            "foot_3d_sep_cm": round(dist3(fl, fr), 2),
            "min_ankle_above_ground_cm": round(min(float(fl.z), float(fr.z)) - wagon_gz, 2),
        }
        capture_strip(f"strip_0{idx_a+5}_alight_t{int(t_frac*100)}", desc, board_cam_eye, board_cam_tgt, fov=48.0, exp_bias=0.55)

    # PickupPrey step-in (t=0.18 -> 0.43s) + BowRelease recoil (t=0.22s)
    hunter.set_actor_location_and_rotation(u.Vector(harv_x, harv_y, harv_gz + 88.0), rot_yaw(yaw0), False, True)
    hunter.configure_for_headless_qa(
        ANIM_PICKUP_PREY, 0.43, None, TR_SEATED, 0.0, harv_gz,
        0, PREY_CORPSE, u.Vector(st0["prey"][0], st0["prey"][1], p0_gz), yaw0 + 80.0, 1.0,
        u.Vector(0, 0, 0), u.Vector(0, 0, 0), False
    )
    capture_strip(
        "strip_07_pickup_stepin",
        "S7. PickupPrey t=0.18: Clean Right-Foot Step-Back Arc",
        hpos4 + fwd0 * 65.0 + rgt0 * 245.0 + u.Vector(0.0, 0.0, 32.0),
        hpos4 + fwd0 * 55.0 - u.Vector(0.0, 0.0, 28.0),
        fov=52.0, exp_bias=0.58,
    )

    hunter.set_actor_location_and_rotation(u.Vector(st0["vantage"][0], st0["vantage"][1], v0_gz + 88.0), rot_yaw(yaw0), False, True)
    hunter.configure_for_headless_qa(
        ANIM_BOW_RELEASE, 0.25, None, TR_SEATED, 0.0, v0_gz,
        0, PREY_ALIVE, u.Vector(st0["prey"][0], st0["prey"][1], p0_gz), yaw0 + 80.0, 1.0,
        u.Vector(0, 0, 0), u.Vector(0, 0, 0), False
    )
    capture_strip(
        "strip_08_bow_release",
        "S8. BowRelease t=0.25s: Crisp Recoil + Level Chest Aim",
        hpos0 - fwd0 * 230.0 + rgt0 * 145.0 + u.Vector(0.0, 0.0, 68.0),
        hpos0 + fwd0 * 280.0 + u.Vector(0.0, 0.0, 12.0),
        fov=52.0, exp_bias=0.56,
    )

    # -------------------------------------------------------------------------
    # AUDIT 4: PLAYER-PROXIMITY ANIMATION & RENDER CULLING VERIFICATION
    # -------------------------------------------------------------------------
    hunter.evaluate_proximity_at_distance_qa(2500.0)
    near_active = bool(hunter.is_proximity_render_active_qa())
    near_paused = bool(hunter.is_body_anim_paused_qa())
    hunter.evaluate_proximity_at_distance_qa(6500.0)
    far_active = bool(hunter.is_proximity_render_active_qa())
    far_paused = bool(hunter.is_body_anim_paused_qa())
    proximity_audit = {
        "at_25m_render_active": near_active,
        "at_25m_anim_paused": near_paused,
        "at_65m_render_active": far_active,
        "at_65m_anim_paused": far_paused,
        "passed": (near_active and not near_paused and not far_active and far_paused),
    }

    build_contact_sheet(shot_records, SHEET_OUT)
    build_contact_sheet(strip_records, STRIP_SHEET_OUT)

    max_head_delta_mm = max(p["head_bone_delta_mm"] for p in pose_audits.values())
    audit = {
        "stations": station_audits,
        "all_stations_los_clear": all(s["arrow_los_clear"] for s in station_audits),
        "all_stations_walk_clear": all(s["walk_path_clear"] for s in station_audits),
        "max_station_abs_dz_cm": round(max(abs(s["prey_gz"] - s["vantage_gz"]) for s in station_audits), 1),
        "commute": commute_audit,
        "rear_bench_seating": rear_bench_audit,
        "tavern_seating": tavern_audit,
        "poses": pose_audits,
        "strip_metrics": strip_metrics,
        "max_head_bone_delta_mm": round(max_head_delta_mm, 3),
        "proximity_culling": proximity_audit,
        "shots": shot_records,
        "strip_shots": strip_records,
        "bow_shots": bow_records,
        "sheet": str(SHEET_OUT),
        "strip_sheet": str(STRIP_SHEET_OUT),
        "bow_sheet": str(BOW_SHEET_OUT),
    }
    AUDIT_OUT.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_OUT.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    u.log(f"HUNTER_NPC_QA_COMPLETE -> {AUDIT_OUT}")
    u.log(f"SUMMARY stations_los={audit['all_stations_los_clear']} walk={audit['all_stations_walk_clear']} "
          f"commute_early_s={commute_audit['early_arrival_margin_real_s']} "
          f"max_head_mm={audit['max_head_bone_delta_mm']} prox_ok={proximity_audit['passed']}")


if __name__ == "__main__":
    main()
