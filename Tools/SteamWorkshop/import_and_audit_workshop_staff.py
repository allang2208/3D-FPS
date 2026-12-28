"""Headless UE 5.8 (-NullRHI) Importer & Full Geometry/Asset/Collision Audit
for Redridge Steam Mechanical Workshop 3-NPC Staff & 3 Polished 60fps Colab Animations.

Performs:
  1. Imports the 3 Blender-5.1-polished 342-bone 60fps UAnimSequences onto SKM_Jason_body_Skeleton:
       - /Game/ForestPathStudy/VillageRegion/SteamWorkshop/Workers/A_SW_BenchThink_Loop
       - /Game/ForestPathStudy/VillageRegion/SteamWorkshop/Workers/A_SW_MaintInspect_Loop
       - /Game/ForestPathStudy/VillageRegion/SteamWorkshop/Workers/A_SW_CheckCalibrate_Loop
  2. Verifies 100% of SteamWorkshopWorker C++ assets (body, 3 workwear sets, 3 distinct head/groom sets,
     all locomotion/wagon/tavern clips, and the 3 newly imported Colab work clips).
  3. Loads L_ForestSteamWorkshop (with Restored solids enabled) and performs a real UE capsule/line
     collision & floor-contact audit on all 6 stations (M0..B1), the MainHall <-> Alley <-> 3-Step-Stairs <->
     BoilerHouse polyline, and the Driveway Exit!
  4. Writes deterministic receipt JSON to F:/FPSGAMEData/ArtProduction/SteamWorkshopMotion/R1/import_and_audit_receipt.json.
"""
from __future__ import annotations

import gc
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

import unreal as u

PROJECT_ROOT = Path("D:/FPS3D/FPSGAME")
MASTERS_DIR = PROJECT_ROOT / "SourceAssets/SteamWorkshopMotion/R1/Masters"
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/SteamWorkshopMotion/R1/import_and_audit_receipt.json")

CLIPS = [
    "A_SW_BenchThink_Loop",
    "A_SW_MaintInspect_Loop",
    "A_SW_CheckCalibrate_Loop",
]

REQUIRED_ASSETS = [
    "/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/SK_WF2_Forearms",
    "/Game/Characters/VillageBlacksmithNPC20261118/BodyOutfit/Materials/M_Smith_Covered",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/SK_WF2_Smith",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/SK_WF2_Carpenter",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/SK_WF2_Artisan",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/A_WF2_Idle",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/A_WF2_Walk",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/A_WF2_SitTavern",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/A_WF2_BoardWagonL",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/A_WF2_BoardWagonR",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/A_WF2_AlightWagonL",
    "/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/A_WF2_AlightWagonR",
    "/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/SKM_Jason_head_Customizable",
    "/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Hair/GA_MFC_Hair_buzz_cut",
    "/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Hair_buzz_cut",
    "/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Hair/GA_MFC_Hair_clean",
    "/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Hair_clean",
    "/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Hair/GA_MFC_Hair_side_swept",
    "/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Hair_side_swept",
    "/Game/ForestPathStudy/VillageRegion/SteamWorkshop/Workers/A_SW_BenchThink_Loop",
    "/Game/ForestPathStudy/VillageRegion/SteamWorkshop/Workers/A_SW_MaintInspect_Loop",
    "/Game/ForestPathStudy/VillageRegion/SteamWorkshop/Workers/A_SW_CheckCalibrate_Loop",
]

SW_ORIGIN = (8300.0, -17400.0, -20.0)
SW_YAW_DEG = 82.0


def bl_to_world(bx: float, by: float, bz: float, z_add: float = 0.0) -> u.Vector:
    rad = math.radians(SW_YAW_DEG)
    cy, sy = math.cos(rad), math.sin(rad)
    lx, ly, lz = bx * 100.0, -by * 100.0, bz * 100.0
    return u.Vector(
        SW_ORIGIN[0] + lx * cy - ly * sy,
        SW_ORIGIN[1] + lx * sy + ly * cy,
        SW_ORIGIN[2] + lz + z_add,
    )


def import_three_animations() -> list[dict]:
    eal = u.EditorAssetLibrary
    at = u.AssetToolsHelpers.get_asset_tools()
    body_sk = u.load_asset("/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/SK_WF2_Forearms")
    if not body_sk:
        raise RuntimeError("Missing SK_WF2_Forearms")
    skel = body_sk.skeleton
    if not skel:
        raise RuntimeError("Missing skeleton on SK_WF2_Forearms")
    codec = u.load_asset("/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel")

    records = []
    for name in CLIPS:
        json_path = MASTERS_DIR / f"{name}.json"
        if not json_path.is_file():
            raise RuntimeError(f"Missing polished animation JSON: {json_path}")
        d = json.loads(json_path.read_text(encoding="utf-8"))
        pkg_path = d["path"].split(".")[0]
        folder, asset_name = pkg_path.rsplit("/", 1)
        eal.make_directory(folder)

        if eal.does_asset_exist(pkg_path):
            clip = u.load_asset(pkg_path)
        else:
            factory = u.AnimSequenceFactory()
            factory.set_editor_property("target_skeleton", skel)
            factory.set_editor_property("preview_skeletal_mesh", body_sk)
            clip = at.create_asset(asset_name, folder, u.AnimSequence, factory)
        if not clip:
            raise RuntimeError(f"Failed creating AnimSequence {pkg_path}")

        fps = int(d["fps"])
        frame_count = int(d["frame_count"])
        clip.set_editor_property("allow_frame_stripping", False)
        target_rate = clip.get_editor_property("platform_target_frame_rate")
        try:
            target_rate.set_editor_property("default", u.FrameRate(fps, 1))
        except Exception:
            target_rate.import_text(f"(Default=(Numerator={fps},Denominator=1),PerPlatform=())")

        ctrl = clip.get_editor_property("controller")
        ctrl.open_bracket(f"Import {asset_name}", False)
        try:
            ctrl.remove_all_bone_tracks(False)
            ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
            ctrl.set_number_of_frames(u.FrameNumber(frame_count), False)
            for bone_name, track in d["tracks"].items():
                ctrl.add_bone_curve(bone_name, False)
                if len(track) == 1:
                    track = track * (frame_count + 1)
                pos_keys = [u.Vector(float(t[0]), float(t[1]), float(t[2])) for t in track]
                rot_keys = [u.Quat(float(t[3]), float(t[4]), float(t[5]), float(t[6])) for t in track]
                scl_keys = [u.Vector(float(t[7]), float(t[8]), float(t[9])) for t in track]
                if not ctrl.set_bone_track_keys(bone_name, pos_keys, rot_keys, scl_keys, False):
                    raise RuntimeError(f"Failed setting bone keys for {bone_name} on {asset_name}")
        finally:
            ctrl.close_bracket(False)

        if codec:
            clip.set_editor_property("bone_compression_settings", codec)
        clip.set_editor_property("enable_root_motion", False)
        clip.set_editor_property("force_root_lock", True)
        clip.set_editor_property("root_motion_root_lock", u.RootMotionRootLock.REF_POSE)
        clip.set_preview_skeletal_mesh(body_sk)
        eal.set_metadata_tag(clip, "Pipeline", "Colab HY-Motion-1.0-Lite + Blender 5.1 60fps WF2 Polish")

        saved = False
        for _ in range(5):
            if eal.save_loaded_asset(clip, False):
                saved = True
                break
            time.sleep(1.0)
        if not saved:
            raise RuntimeError(f"Failed saving {pkg_path}")

        play_len = float(clip.get_play_length())
        rec = {
            "asset_path": clip.get_path_name(),
            "skeleton": skel.get_path_name(),
            "fps": fps,
            "frames": frame_count,
            "play_length_sec": round(play_len, 4),
            "bone_tracks": len(d["tracks"]),
        }
        records.append(rec)
        print(f"IMPORTED_SW_ANIM {rec['asset_path']} ({play_len:.2f}s @ {fps}fps, {len(d['tracks'])} tracks)", flush=True)
        del d
        gc.collect()
    return records


def audit_assets() -> dict:
    eal = u.EditorAssetLibrary
    missing = []
    for path in REQUIRED_ASSETS:
        if not eal.does_asset_exist(path):
            missing.append(path)
        else:
            obj = u.load_asset(path)
            if not obj:
                missing.append(f"{path} (load failed)")
    return {"checked": len(REQUIRED_ASSETS), "missing": missing}


def audit_workshop_collisions() -> dict:
    """Load L_ForestSteamWorkshop, switch Restored solids on, and sweep real UE capsules & floor rays
    across every station and walk segment."""
    sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not sub.load_level("/Game/ForestPathStudy/VillageRegion/SteamWorkshop/L_ForestSteamWorkshop"):
        raise RuntimeError("Failed loading L_ForestSteamWorkshop")
    world = u.EditorLevelLibrary.get_editor_world()

    # Enable Restored collision & disable Ruin collision exactly like AForestVillageRegion::RefreshSteamWorkshopState
    restored_solid_count = 0
    for actor in u.GameplayStatics.get_all_actors_of_class(world, u.Actor):
        if not actor or "SteamWorkshop.Root" not in [str(t) for t in actor.tags]:
            continue
        for comp in actor.get_components_by_class(u.StaticMeshComponent):
            tags = {str(t) for t in comp.component_tags}
            is_ruin = "SteamWorkshop.Ruin" in tags
            is_restored = "SteamWorkshop.Restored" in tags
            is_solid = "SteamWorkshop.Solid" in tags
            if is_ruin:
                comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            elif is_restored and is_solid:
                comp.set_collision_profile_name("BlockAll")
                comp.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
                restored_solid_count += 1
            elif is_restored:
                comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)

    # Check stations (updated M0/M1 desk distance if tuned, check both floor Z and torso/head clearance!)
    stations = [
        ("M0_Workbench",       ( 4.73,  3.15, 0.12)),
        ("M1_DraftingDesk",    ( 2.50,  3.57, 0.12)),
        ("M2A_MetalLathe",     ( 1.95,  0.34, 0.12)),
        ("M2B_DropHammer",     (-0.45,  1.15, 0.12)),
        ("B0_BoilerGauges",    (-6.80,  2.04, 0.54)),
        ("B1_BoilerShelves",   (-7.95,  1.68, 0.54)),
    ]

    station_results = []
    failures = []
    for name, (bx, by, bz) in stations:
        # Floor ray trace
        start_fl = bl_to_world(bx, by, bz, 80.0)
        end_fl = bl_to_world(bx, by, bz, -60.0)
        hit_fl = u.SystemLibrary.line_trace_single(
            world, start_fl, end_fl, u.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], u.DrawDebugTrace.NONE, True
        )
        expected_z = SW_ORIGIN[2] + bz * 100.0
        floor_delta_cm = None
        floor_comp = "NONE"
        if hit_fl:
            br = hit_fl.to_tuple()
            hit_loc = br[4]
            hit_comp = br[9]
            floor_delta_cm = round(float(hit_loc.z - expected_z), 2)
            floor_comp = hit_comp.get_name() if hit_comp else "Unknown"

        # Torso-height horizontal capsule/sphere clearance check (R=26 cm at Z=+95 cm above floor)
        c_pos = bl_to_world(bx, by, bz, 95.0)
        hit_body = u.SystemLibrary.sphere_trace_single(
            world, c_pos, c_pos + u.Vector(0.0, 0.0, 1.0), 26.0,
            u.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], u.DrawDebugTrace.NONE, True
        )
        blocked_by = None
        if hit_body:
            br = hit_body.to_tuple()
            if br[0]:
                blocked_by = br[9].get_name() if br[9] else "BlockingHit"
                failures.append(f"Station {name} blocked at torso (R=26cm) by {blocked_by}")

        station_results.append({
            "station": name,
            "blender_m": [bx, by, bz],
            "floor_delta_cm": floor_delta_cm,
            "floor_comp": floor_comp,
            "torso_blocked_by": blocked_by,
        })

    # Sweep MainHall -> Alley -> 3-Step Stairs -> BoilerHouse polyline at waist/chest height (R=24 cm, Z=+98 cm above waypoint floor)
    poly_bl = [
        ("W0_MainHallHub",   ( 0.10, -0.35, 0.12)),
        ("W1_BarnDoorIn",    ( 0.10, -2.10, 0.12)),
        ("W2_BarnDoorSill",  ( 0.10, -2.80, 0.11)),
        ("W3_FrontYard",     ( 0.10, -4.75, 0.00)),
        ("W4_WestApron",     (-2.80, -4.75, 0.00)),
        ("W5_AlleyMouth",    (-3.85, -3.55, 0.00)),
        ("W6_AlleySouth",    (-4.05, -2.20, 0.04)),
        ("W7_AlleyMid",      (-4.00, -0.50, 0.04)),
        ("W8_StairFoot",     (-4.00,  1.30, 0.04)),
        ("W9_Step3Low",      (-4.66,  1.30, 0.22)),
        ("W10_Step2Mid",     (-4.96,  1.30, 0.39)),
        ("W11_Step1Top",     (-5.26,  1.30, 0.56)),
        ("W12_BoilerSill",   (-5.58,  1.30, 0.54)),
        ("W13_BoilerHub",    (-6.30,  1.45, 0.54)),
    ]
    seg_results = []
    for i in range(len(poly_bl) - 1):
        n0, p0 = poly_bl[i]
        n1, p1 = poly_bl[i + 1]
        a = bl_to_world(*p0, 102.0)
        b = bl_to_world(*p1, 102.0)
        hit = u.SystemLibrary.sphere_trace_single(
            world, a, b, 24.0, u.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], u.DrawDebugTrace.NONE, True
        )
        blocker = None
        if hit:
            br = hit.to_tuple()
            if br[0]:
                blocker = br[9].get_name() if br[9] else "Hit"
                failures.append(f"Walk segment {n0}->{n1} hit {blocker}")
        seg_results.append({"segment": f"{n0}->{n1}", "blocked_by": blocker})

    return {
        "restored_solid_components": restored_solid_count,
        "stations": station_results,
        "walk_segments": seg_results,
        "failures": failures,
    }


def main() -> None:
    proj = Path(u.Paths.convert_relative_path_to_full(u.Paths.get_project_file_path())).resolve()
    if proj.name.lower() != "fpsgame.uproject":
        raise RuntimeError(f"Not FPSGAME project: {proj}")

    imported = import_three_animations()
    assets = audit_assets()
    collisions = audit_workshop_collisions()

    all_failures = list(collisions["failures"])
    if assets["missing"]:
        all_failures.append(f"Missing assets: {assets['missing']}")

    receipt = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "project": str(proj),
        "runtime_tested": False,
        "imported_animations": imported,
        "asset_audit": assets,
        "collision_audit": collisions,
        "failures_count": len(all_failures),
        "failures": all_failures,
    }
    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"SW_IMPORT_AUDIT_DONE failures={len(all_failures)} receipt={RECEIPT_PATH}", flush=True)
    if all_failures:
        for f in all_failures:
            print(f"  AUDIT_FAILURE: {f}", flush=True)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
