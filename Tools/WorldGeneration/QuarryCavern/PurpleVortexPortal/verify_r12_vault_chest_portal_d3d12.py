"""UE 5.8 Headless Real-GPU D3D12 Visual & Functional QA for White Cliffs Quarry Cavern R12 Reward Vault:
  1) Interactive AMineCavernRewardChest (1:1 hinged split + approved 0.95s weighted lid animation + direct front-ground loot burst)
  2) Freestanding Photorealistic Purple Vortex Return Portal (ZERO stone outer frame, 3-layer SM6 HLSL vortex + soft violet light)
  3) Progression contract: R12 locked before Boss clear -> unlocked on R12 clear -> chest opened -> loot fanned cleanly on front floor.

Loads L_QuarryCavern_Subject READ-ONLY (NEVER saves map!) and writes 4 1280x720 D3D12 PNGs + receipt JSON
to F:/FPSGAMEData/ArtReviews/R12RewardVaultPortal_20261213/.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/R12RewardVaultPortal_20261213")
OUT_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT = OUT_DIR / "r12_vault_qa_receipt.json"


def find_room_transform(manifest: dict, code: str) -> tuple[u.Vector, float]:
    for r in manifest.get("rooms", []):
        if str(r.get("code", "")).upper() == code.upper():
            ent = r.get("entry_pos", [0.0, 0.0, 0.0])
            yaw = float(r.get("entry_yaw", 0.0))
            return u.Vector(float(ent[0]), float(ent[1]), float(ent[2])), yaw
    raise RuntimeError(f"Room {code} not found in LayoutManifestJson")


def local_to_world(origin: u.Vector, yaw_deg: float, lx: float, ly: float, lz: float) -> u.Vector:
    rad = math.radians(yaw_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    return u.Vector(
        origin.x + ca * lx - sa * ly,
        origin.y + sa * lx + ca * ly,
        origin.z + lz,
    )


def world_to_local(origin: u.Vector, yaw_deg: float, wp: u.Vector) -> tuple[float, float, float]:
    dx = wp.x - origin.x
    dy = wp.y - origin.y
    rad = math.radians(-yaw_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    return (ca * dx - sa * dy, sa * dx + ca * dy, wp.z - origin.z)


def main() -> None:
    t0 = time.time()
    print("=== START verify_r12_vault_chest_portal_d3d12.py ===", flush=True)

    world = u.EditorLoadingAndSavingUtils.load_map(CAVERN_MAP)
    if not world:
        raise RuntimeError("Failed loading " + CAVERN_MAP)

    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    gen = next((a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "MineCavernDungeonGenerator"), None)
    if not gen:
        raise RuntimeError("MineCavernDungeonGenerator not found")

    seed = 48707
    if not bool(gen.generate_with_seed(seed)):
        raise RuntimeError(f"generate_with_seed({seed}) failed")

    prog_sub = u.find_object(world, "MineCavernProgressionSubsystem") or u.find_object(world, "MineCavernProgressionSubsystem_0")
    if not prog_sub:
        raise RuntimeError("UMineCavernProgressionSubsystem not found")

    manifest = json.loads(str(gen.get_editor_property("layout_manifest_json")))
    r12_org, r12_yaw = find_room_transform(manifest, "R12")
    print(f"[R12] origin=({r12_org.x:.1f},{r12_org.y:.1f},{r12_org.z:.1f}) yaw={r12_yaw:.1f}", flush=True)

    # Locate spawned R12 Reward Chest & Freestanding Purple Vortex Return Portal
    all_actors = actor_sub.get_all_level_actors()
    chests = [a for a in all_actors if a.get_class().get_name() == "MineCavernRewardChest"]
    portals = [a for a in all_actors if a.get_class().get_name() == "SceneTestPortal" and "MineCavern.FinalReturnPortal" in [str(t) for t in a.tags]]
    if len(chests) != 1:
        raise RuntimeError(f"Expected 1 MineCavernRewardChest, found {len(chests)}")
    if len(portals) != 1:
        raise RuntimeError(f"Expected 1 MineCavern.FinalReturnPortal SceneTestPortal, found {len(portals)}")

    chest = chests[0]
    portal = portals[0]

    # Verify old static SM_CAV_R12_BossTreasureChest was NOT spawned alongside our interactive chest
    legacy_static_chests = []
    for a in all_actors:
        for smc in a.get_components_by_class(u.StaticMeshComponent):
            sm = smc.get_editor_property("static_mesh")
            if sm and "SM_CAV_R12_BossTreasureChest" in sm.get_name():
                legacy_static_chests.append(f"{a.get_name()}.{smc.get_name()}")
    if legacy_static_chests:
        raise RuntimeError(f"Legacy static chest still spawned: {legacy_static_chests}")

    # Verify Purple Vortex Portal layers present & zero legacy frame visible
    portal_smcs = portal.get_components_by_class(u.StaticMeshComponent)
    vortex_layers = {}
    legacy_frame_visible = []
    for smc in portal_smcs:
        nm = smc.get_name()
        sm = smc.get_editor_property("static_mesh")
        if nm in ("PurpleVortexCoreLens", "PurpleVortexRimMist", "PurpleVortexMotes"):
            vortex_layers[nm] = sm.get_path_name() if sm else None
        elif nm in ("Frame0", "Frame1", "Frame2") and smc.is_visible():
            legacy_frame_visible.append(nm)
    if len(vortex_layers) != 3 or any(v is None for v in vortex_layers.values()):
        raise RuntimeError(f"Missing Purple Vortex VFX layers: {vortex_layers}")
    if legacy_frame_visible:
        raise RuntimeError(f"Legacy portal frame still visible: {legacy_frame_visible}")

    # Verify initial locked state -> R12 clear -> unlocked state
    chest_locked_init = not bool(chest.is_unlocked())
    portal_locked_init = "DungeonReward.Locked" in [str(t) for t in portal.tags]
    if not chest_locked_init or not portal_locked_init:
        raise RuntimeError(f"Expected R12 chest & portal locked initially! chest_locked={chest_locked_init} portal_locked={portal_locked_init}")

    prog_sub.mark_theme_room_cleared("R12")
    chest_unlocked_after = bool(chest.is_unlocked())
    portal_unlocked_after = "DungeonReward.Locked" not in [str(t) for t in portal.tags]
    if not chest_unlocked_after or not portal_unlocked_after:
        raise RuntimeError(f"R12 clear failed to unlock chest/portal! chest={chest_unlocked_after} portal={portal_unlocked_after}")

    # Lift the R12 Reward Vault iron portcullis leaf manually for clean sightline (simulating UpdateBossRewardPortcullis)
    for a in all_actors:
        for smc in a.get_components_by_class(u.StaticMeshComponent):
            sm = smc.get_editor_property("static_mesh")
            if sm and "SM_CAV_R12_RewardPortcullisLeaf" in sm.get_name():
                rel = smc.get_editor_property("relative_location")
                smc.set_editor_property("relative_location", u.Vector(rel.x, rel.y, rel.z + 300.0))

    # D3D12 Capture setup
    for cvar in (
        "r.Nanite 1",
        "r.Shadow.Virtual.Enable 0",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
        "r.ScreenPercentage 100",
        "r.MipMapLODBias -1",
        "r.ForceLOD 0",
    ):
        u.SystemLibrary.execute_console_command(world, cvar)

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_act = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 200), u.Rotator(0, 0, 0), transient=True)
    cap_act.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_act.capture_component2d
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.set_editor_property("post_process_blend_weight", 1.0)
    cap.set_editor_property("always_persist_rendering_state", True)
    cap.set_editor_property("primitive_render_mode", u.SceneCapturePrimitiveRenderMode.PRM_RENDER_SCENE_PRIMITIVES)
    try:
        cap.set_editor_property("show_flag_settings", [
            u.EngineShowFlagsSetting("EyeAdaptation", True),
            u.EngineShowFlagsSetting("LocalExposure", True),
            u.EngineShowFlagsSetting("LumenReflections", True),
            u.EngineShowFlagsSetting("LumenGlobalIllumination", True),
            u.EngineShowFlagsSetting("NaniteMeshes", True),
            u.EngineShowFlagsSetting("Translucency", True),
        ])
    except Exception:
        pass

    pp = cap.get_editor_property("post_process_settings")
    for k, v in [
        ("override_auto_exposure_method", True),
        ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
        ("override_auto_exposure_apply_physical_camera_exposure", True),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", 1.45),
        ("override_film_slope", True), ("film_slope", 0.88),
        ("override_film_toe", True), ("film_toe", 0.56),
        ("override_film_shoulder", True), ("film_shoulder", 0.28),
        ("override_bloom_intensity", True), ("bloom_intensity", 0.28),
        ("override_bloom_threshold", True), ("bloom_threshold", 1.35),
    ]:
        try:
            pp.set_editor_property(k, v)
        except Exception:
            pass
    cap.set_editor_property("post_process_settings", pp)

    def snap(fname: str, eye_l, tgt_l, fov: float, warmup: int = 24):
        eye = local_to_world(r12_org, r12_yaw, *eye_l)
        tgt = local_to_world(r12_org, r12_yaw, *tgt_l)
        cap.fov_angle = fov
        cap_act.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, tgt), False, True)
        if warmup > 0:
            u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, warmup)
        ok = bool(u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, 20))
        if not ok:
            raise RuntimeError(f"render_commandlet_camera failed for {fname}")
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
        print(f"[D3D12_SHOT] Saved {OUT_DIR / fname}", flush=True)

    # Shot 1: Closed chest + golden aura on octagonal royal pedestal + freestanding Purple Vortex Portal in South Niche
    snap("01_R12_Vault_ClosedChest_And_PurpleVortex.png", (5940, 895, 165), (6820, 895, 130), 74.0, warmup=34)

    # Shot 2: Hero close-up of the freestanding Purple Vortex Portal (zero stone outer frame!)
    snap("02_PurpleVortex_Portal_HeroCloseup.png", (6550, 745, 175), (6995, 895, 162), 62.0, warmup=22)

    # Open the chest via DebugOpenAndPopLoot(bSnapLidImmediately=True) -> wide-open lid (-106 deg) + front-ground loot!
    if not bool(chest.debug_open_and_pop_loot(True)):
        raise RuntimeError("chest.debug_open_and_pop_loot(True) returned False")

    lid_roll = float(chest.get_current_lid_roll_deg())
    drop_positions = list(chest.get_last_drop_positions())
    chest_opened_prog = bool(prog_sub.is_reward_chest_opened())
    print(f"[CHEST-OPEN] lid_roll={lid_roll:.2f} drops={len(drop_positions)} prog_opened={chest_opened_prog}", flush=True)

    if abs(lid_roll - (-106.0)) > 0.2:
        raise RuntimeError(f"Expected final open lid roll -106.0 deg, got {lid_roll}")
    if len(drop_positions) < 4:
        raise RuntimeError(f"Expected >= 4 front-ground loot drops, got {len(drop_positions)}")
    if not chest_opened_prog:
        raise RuntimeError("UMineCavernProgressionSubsystem.is_reward_chest_opened() remained False!")

    # Verify every drop landed cleanly in front of chest on the vault flagstones with >= 38 cm separation
    drop_locals = []
    min_pair_dist = 9999.0
    for i, dp in enumerate(drop_positions):
        lx, ly, lz = world_to_local(r12_org, r12_yaw, dp)
        drop_locals.append([round(lx, 1), round(ly, 1), round(lz, 1)])
        if not (6150.0 <= lx <= 6520.0):
            raise RuntimeError(f"Drop {i} local X={lx:.1f} outside front floor band [6150, 6520]")
        if not (-26.0 <= lz <= 30.0):
            raise RuntimeError(f"Drop {i} local Z={lz:.1f} outside floor height band [-26, 30]")
        for j in range(i):
            d2d = math.hypot(dp.x - drop_positions[j].x, dp.y - drop_positions[j].y)
            min_pair_dist = min(min_pair_dist, d2d)
    if min_pair_dist < 38.0:
        raise RuntimeError(f"Drops overlapped too closely: min_pair_dist={min_pair_dist:.1f} cm")

    # Shot 3: Wide-open chest (-106 deg) + glowing fanned loot drops resting on floor in front of pedestal + Purple Vortex behind!
    snap("03_R12_Vault_OpenChest_And_FrontGroundLoot.png", (5940, 1080, 215), (6490, 895, 58), 76.0, warmup=24)

    # Shot 4: Side grounding check (chest hinge, pedestal fit, floor loot grounding, freestanding Purple Vortex concave depth & floor mist)
    snap("04_R12_Vault_SideGrounding_Check.png", (6520, 1470, 155), (6740, 895, 118), 70.0, warmup=22)

    chest_loc_l = world_to_local(r12_org, r12_yaw, chest.get_actor_location())
    portal_loc_l = world_to_local(r12_org, r12_yaw, portal.get_actor_location())
    rec = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "seed": seed,
        "chest_local": [round(v, 2) for v in chest_loc_l],
        "portal_local": [round(v, 2) for v in portal_loc_l],
        "vortex_layers": vortex_layers,
        "legacy_static_chests": legacy_static_chests,
        "legacy_frame_visible": legacy_frame_visible,
        "lock_unlock_verified": True,
        "lid_open_roll_deg": round(lid_roll, 2),
        "drop_count": len(drop_positions),
        "drop_locals": drop_locals,
        "min_drop_pair_dist_cm": round(min_pair_dist, 1),
        "shots": [
            "01_R12_Vault_ClosedChest_And_PurpleVortex.png",
            "02_PurpleVortex_Portal_HeroCloseup.png",
            "03_R12_Vault_OpenChest_And_FrontGroundLoot.png",
            "04_R12_Vault_SideGrounding_Check.png",
        ],
    }
    RECEIPT.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"R12_VAULT_QA_PASS drops={len(drop_positions)} min_pair={min_pair_dist:.1f}cm elapsed={rec['elapsed_sec']}s", flush=True)


if __name__ == "__main__":
    main()
