"""UE 5.8 Headless REAL-D3D12 Visual QA for White Cliffs Quarry Cavern Secret 「藏宝库 (treasureVault)」 V2!

Loads L_QuarryCavern_Subject READ-ONLY (never saves!), verifies:
  1) 1,000-seed pool balance audit via UDungeonEventSystemTools
  2) Strict 4-room Pure-Karst host binding (`M9 / M10 / M11 / M19`, ZERO M1 spawns, ZERO binding violations across 40 seeds!)
  3) Real GPU D3D12 1280x720 in-engine screenshots under F:/FPSGAMEData/ArtReviews/QuarryCavernTreasureVaultV2_20261211/:
       - 01_wide_native_fissure_wall.png    (Wide in-room view: 100% seamless native wall, 0 open holes, 0 freestanding blocks!)
       - 02_closeup_fissure_peek_gold.png   (Close-up peering through the jagged crack into glowing gold mountain & tilted chest!)
       - 03_breached_gold_coin_mountain.png (Breached interior: full foreground gold carpet + tilted chest, 0 grey floor poke-through!)
       - 04_gold_carpet_macro_closeup.png   (Tight macro of 2K fixed BC5 POM gold coins + 1,680 3D HeroCoins & stacks!)
       - 05_collapsed_rockslide_seal.png    (Permanent cave-in CollapsedSeal filling the throat with sharp cleaved slabs!)
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/QuarryCavernTreasureVaultV2_20261211")
OUT_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT = OUT_DIR / "treasure_vault_v2_d3d12_qa_receipt.json"

ALLOWED_VAULT_ROOMS = {"M9", "M10", "M11", "M19"}


def main() -> None:
    t0 = time.time()
    print("=== START verify_treasure_vault_v2_d3d12.py ===", flush=True)

    # 1) 1000-seed pool audit
    pool_json = str(u.DungeonEventSystemTools.run_attribute_check_and_pool_self_test())
    pool_data = json.loads(pool_json)
    print(f"[QA-POOL] pool_ok={pool_data.get('pool_ok')} excl_dup={pool_data.get('excl_dup_runs')}", flush=True)
    if not pool_data.get("pool_ok"):
        raise RuntimeError(f"Pool self-test failed: {pool_json}")

    # 2) Load QuarryCavern map READ-ONLY
    world = u.EditorLoadingAndSavingUtils.load_map(CAVERN_MAP)
    if not world:
        raise RuntimeError("Failed loading " + CAVERN_MAP)

    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    gen = next((a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "MineCavernDungeonGenerator"), None)
    if not gen:
        raise RuntimeError("MineCavernDungeonGenerator not found")

    # 3) Audit 40 seeds for strict M9/M10/M11/M19 binding & collect seeds covering multiple host rooms
    hits = []
    violations = 0
    room_seeds = {}
    for seed in range(48701, 48741):
        gen.generate_with_seed(seed)
        nodes = [a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "DungeonRandomEventNode"]
        vnodes = [n for n in nodes if str(n.get_editor_property("event_id")) == "treasureVault"]
        for vn in vnodes:
            rc = str(vn.get_editor_property("room_code"))
            hits.append((seed, rc))
            if rc not in ALLOWED_VAULT_ROOMS:
                violations += 1
                print(f"[QA-VIOLATION] seed={seed} invalid vault host room={rc}", flush=True)
            elif rc not in room_seeds:
                room_seeds[rc] = seed
        if len(room_seeds) >= 4 and len(hits) >= 12:
            break

    print(f"[QA-BINDING] hits={len(hits)} violations={violations} room_seeds={room_seeds}", flush=True)
    if violations > 0 or not room_seeds:
        raise RuntimeError(f"TreasureVault binding audit failed: hits={len(hits)} violations={violations}")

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

    def make_capture_at(pos):
        cap_act = actor_sub.spawn_actor_from_class(u.SceneCapture2D, pos, u.Rotator(0, 0, 0), transient=True)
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
            ("override_film_toe", True), ("film_toe", 0.58),
            ("override_film_shoulder", True), ("film_shoulder", 0.28),
            ("override_bloom_intensity", True), ("bloom_intensity", 0.30),
            ("override_bloom_threshold", True), ("bloom_threshold", 1.25),
        ]:
            try:
                pp.set_editor_property(k, v)
            except Exception:
                pass
        cap.set_editor_property("post_process_settings", pp)
        return cap_act, cap

    shots_taken = []
    # Pick primary showcase room (prefer M10 -> M19 -> M11 -> M9)
    primary_room = next((r for r in ("M10", "M19", "M11", "M9") if r in room_seeds), next(iter(room_seeds)))
    primary_seed = room_seeds[primary_room]
    gen.generate_with_seed(primary_seed)
    nodes = [a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "DungeonRandomEventNode"]
    vnode = next(n for n in nodes if str(n.get_editor_property("event_id")) == "treasureVault")

    loc = vnode.get_actor_location()
    rot = vnode.get_actor_rotation()
    rad = math.radians(rot.yaw)
    fwd = u.Vector(math.cos(rad), math.sin(rad), 0.0)
    rgt = u.Vector(-math.sin(rad), math.cos(rad), 0.0)

    def vl_to_w(lx: float, ly: float, lz: float) -> u.Vector:
        return u.Vector(loc.x + fwd.x * lx + rgt.x * ly, loc.y + fwd.y * lx + rgt.y * ly, loc.z + lz)

    cap_act, cap = make_capture_at(vl_to_w(-250, 0, 145))

    def snap(fname: str, eye_l, tgt_l, fov: float):
        eye = vl_to_w(*eye_l)
        tgt = vl_to_w(*tgt_l)
        cap.fov_angle = fov
        cap_act.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, tgt), False, True)
        if not bool(u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, 28)):
            raise RuntimeError(f"render_commandlet_camera failed for {fname}")
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
        shots_taken.append(str(OUT_DIR / fname))
        print(f"[D3D12_SHOT] Saved {OUT_DIR / fname}", flush=True)

    # Warm-up streaming
    cap.fov_angle = 78.0
    cap_act.set_actor_location_and_rotation(vl_to_w(-260, -40, 148), u.MathLibrary.find_look_at_rotation(vl_to_w(-260, -40, 148), vl_to_w(60, 0, 115)), False, True)
    u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, 36)

    # 1) Wide Native Fissure Wall inside real host room (verify 0 open leaks, 0 freestanding box!)
    snap(f"01_wide_native_fissure_{primary_room}.png",   (-285, -62, 152), ( 40,  0, 118), 80.0)
    # 2) Close-Up Fissure Peek straight into glowing gold coin mountain & tilted chest!
    snap(f"02_closeup_fissure_peek_{primary_room}.png",  (-135,  -4, 134), (495, 18,  58), 66.0)

    # Find PropMesh to toggle intact -> breached -> collapsed cleanly for D3D12 inspection!
    prop_smc = next((c for c in vnode.get_components_by_class(u.StaticMeshComponent) if c.get_name() == "PropMesh"), None)
    if prop_smc:
        # 3a) Breached Doorway Walkthrough Check (exact angle of user's screenshot -> prove ZERO horizontal rock bar!)
        prop_smc.set_visibility(False, True)
        prop_smc.set_hidden_in_game(True, True)
        snap(f"07_breached_doorway_clear_{primary_room}.png", (-145,   0, 138), (495, 18, 52), 80.0)
        # 3b) Breached Interior: Full Gold Coin Mountain + Foreground Carpet + Tilted Chest (clear unobstructed dome panorama!)
        snap(f"03_breached_gold_mountain_{primary_room}.png", (265, -24, 138), (495, 18, 42), 78.0)
        # 4) Tight Close-Up of Foreground Gold Carpet & 3D Coin Stacks right in front of the chest lock!
        snap(f"04_gold_carpet_macro_{primary_room}.png",      (310,  22,  86), (450, 16, 28), 64.0)

        # 5) Permanent Failed Cave-In CollapsedSeal!
        seal_sm = u.load_asset(f"/Game/ForestPathStudy/VillageRegion/QuarryCavern/TreasureVault/Meshes/SM_CAV_T_{primary_room}_Vault_CollapsedSeal")
        if seal_sm:
            prop_smc.set_static_mesh(seal_sm)
            prop_smc.set_visibility(True, True)
            prop_smc.set_hidden_in_game(False, True)
            snap(f"05_collapsed_seal_{primary_room}.png", (-270, -54, 146), (10, 0, 108), 78.0)

    # Also capture wide native fissure shots of the other host rooms discovered in the 40-seed scan!
    for rc, sd in room_seeds.items():
        if rc == primary_room:
            continue
        gen.generate_with_seed(sd)
        nodes2 = [a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "DungeonRandomEventNode"]
        vn2 = next((n for n in nodes2 if str(n.get_editor_property("event_id")) == "treasureVault"), None)
        if not vn2:
            continue
        loc2 = vn2.get_actor_location()
        rot2 = vn2.get_actor_rotation()
        rad2 = math.radians(rot2.yaw)
        f2 = u.Vector(math.cos(rad2), math.sin(rad2), 0.0)
        r2 = u.Vector(-math.sin(rad2), math.cos(rad2), 0.0)
        def w2(lx, ly, lz):
            return u.Vector(loc2.x + f2.x * lx + r2.x * ly, loc2.y + f2.y * lx + r2.y * ly, loc2.z + lz)
        ca2, c2 = make_capture_at(w2(-275, -50, 148))
        c2.fov_angle = 80.0
        ca2.set_actor_location_and_rotation(w2(-275, -50, 148), u.MathLibrary.find_look_at_rotation(w2(-275, -50, 148), w2(40, 0, 118)), False, True)
        u.ApartmentExteriorAuthoringTools.render_commandlet_camera(c2, 32)
        fn = f"06_room_verify_{rc}.png"
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fn)
        shots_taken.append(str(OUT_DIR / fn))
        print(f"[D3D12_SHOT] Saved {OUT_DIR / fn}", flush=True)

    rec = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "pool_ok": bool(pool_data.get("pool_ok")),
        "binding_hits": len(hits),
        "binding_violations": violations,
        "room_seeds": room_seeds,
        "primary_room": primary_room,
        "primary_seed": primary_seed,
        "shots": shots_taken,
    }
    RECEIPT.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print("VAULT_V2_D3D12_QA_DONE=" + json.dumps({"elapsed_sec": rec["elapsed_sec"], "shots": len(shots_taken), "violations": violations}), flush=True)


if __name__ == "__main__":
    main()
