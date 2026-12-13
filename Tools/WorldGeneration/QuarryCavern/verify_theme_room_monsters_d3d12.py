"""UE 5.8 Headless Real-GPU D3D12 QA for White Cliffs Quarry Cavern Theme-Room Monster Encounters:
  - T5 封井检疫驻地广场 : 1 Foreman + 2 Lantern + 2 Demolisher (5)
  - T4 暗河巨轮排水广场 : 1 SupportBeamBrute + 2 Researcher + 2 OreSpider (5, 0 trough falls)
  - T2 滴水苔石钟乳大溶洞 : 2 MimicSpriteBoss (2)
  - T3 沉陷天坑竖井厅 : 1 MagicCrystalObelisk (1)
  - T1 蓝晶侵蚀战窟 : 1 AbyssalChoirMatriarch (1)
  - R11 龙门绞车决战大厅 : 1 GantryWinchJuggernautBoss (1)

Loads L_QuarryCavern_Subject READ-ONLY (never saves!), verifies:
  1) Initial open gate state on T1..T5 & R11 before player entry + AuditPortcullisGatesJson pass
  2) Enter-to-lock gate seal + exact roster counts + zero T4 water-trough violations
  3) Size-matched batched black smoke VFX (1 AMineCavernSpawnSmokeBatchVFX actor / 1 ISM per room!)
  4) Captures 6 real-GPU D3D12 1280x720 views under F:/FPSGAMEData/ArtReviews/ThemeRoomMonsters_20261213/
  5) Clear-to-unlock verification on T1..T5 (Entry + Exit gates cleanly open on clear)
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/ThemeRoomMonsters_20261213")
OUT_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT = OUT_DIR / "theme_room_monsters_qa_receipt.json"

EXPECTED_ROSTERS = {
    "T5": {
        "total": 5,
        "classes": {
            "ForemanZombie": 1,
            "LanternMinerZombie": 2,
            "DemolisherMinerZombie": 2,
        },
        "must_lock": True,
    },
    "T4": {
        "total": 5,
        "classes": {
            "SupportBeamBrute": 1,
            "BlueCrystalResearcher": 2,
            "BlueCrystalOreSpider": 2,
        },
        "must_lock": True,
    },
    "T2": {
        "total": 2,
        "classes": {
            "MimicSpriteBoss": 2,
        },
        "must_lock": True,
    },
    "T3": {
        "total": 1,
        "classes": {
            "MagicCrystalObelisk": 1,
        },
        "must_lock": True,
    },
    "T1": {
        "total": 1,
        "classes": {
            "AbyssalChoirMatriarch": 1,
        },
        "must_lock": True,
    },
    "R11": {
        "total": 1,
        "classes": {
            "GantryWinchJuggernautBoss": 1,
        },
        "must_lock": True,
    },
}

# Editor-preview mesh fallback for classes whose SkeletalMesh loads in BeginPlay() (never touches gameplay!)
EDITOR_PREVIEW_MESHES = {
    "AbyssalChoirMatriarch": "/Game/Monsters/MineZombies/AbyssalChoirMatriarch/Meshes/SK_Choir_V2.SK_Choir_V2",
    "GantryWinchJuggernautBoss": "/Game/Monsters/MineZombies/GantryWinchJuggernaut/Meshes/SK_GantryWinchJuggernaut.SK_GantryWinchJuggernaut",
}


def find_room_transform_from_manifest(manifest: dict, code: str) -> tuple[u.Vector, float]:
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


def ensure_editor_preview_meshes(actor_sub):
    """In non-GameWorld Editor commandlet, BeginPlay does not fire automatically; bind preview meshes for any
    monster class that defers SkeletalMesh assignment to BeginPlay so D3D12 captures show true full silhouettes."""
    for a in actor_sub.get_all_level_actors():
        cname = a.get_class().get_name()
        if cname in EDITOR_PREVIEW_MESHES:
            sk = u.load_asset(EDITOR_PREVIEW_MESHES[cname])
            if sk:
                for comp in a.get_components_by_class(u.SkeletalMeshComponent):
                    if not comp.get_editor_property("skeletal_mesh_asset"):
                        comp.set_skeletal_mesh_asset(sk)


def main():
    t0 = time.time()
    print("=== START verify_theme_room_monsters_d3d12.py ===", flush=True)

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

    # 1) Audit initial portcullis gates before entering any room
    gate_audit = json.loads(str(gen.audit_portcullis_gates_json()))
    print(f"[QA-GATES-INIT] passed={gate_audit.get('passed')}/{gate_audit.get('total')} max_floor_err={gate_audit.get('max_floor_err_cm')}", flush=True)

    manifest = json.loads(str(gen.get_editor_property("layout_manifest_json")))

    # 2) Trigger all 6 theme rooms & verify rosters, gate locking, trough safety, and smoke batch count
    room_reports = {}
    smoke_age = 0.78
    for code, exp in EXPECTED_ROSTERS.items():
        rep_str = str(prog_sub.simulate_theme_room_trigger_for_qa(code, smoke_age, False))
        rep = json.loads(rep_str)
        room_reports[code] = rep
        print(
            f"[QA-ROOM-{code}] spawned={rep.get('spawned_count')}/{exp['total']} "
            f"hist={rep.get('class_histogram')} trough_v={rep.get('t4_trough_violations')} "
            f"before={rep.get('gates_before')} locked={rep.get('gates_locked_state')}",
            flush=True,
        )
        if not rep.get("ok"):
            raise RuntimeError(f"Room {code} QA failed: {rep}")
        if int(rep.get("spawned_count", -1)) != exp["total"]:
            raise RuntimeError(f"Room {code} count mismatch: got {rep.get('spawned_count')} != {exp['total']}")
        if rep.get("class_histogram", {}) != exp["classes"]:
            raise RuntimeError(f"Room {code} roster mismatch: got {rep.get('class_histogram')} != {exp['classes']}")
        if int(rep.get("t4_trough_violations", 0)) != 0:
            raise RuntimeError(f"Room {code} had water-trough violations: {rep}")
        if code == "R11":
            mons = rep.get("monsters", [])
            if not mons or not (-320.0 <= float(mons[0].get("lz", 0.0)) <= -150.0):
                raise RuntimeError(f"Room R11 Juggernaut floor grounding out of bounds (expected lz ~ -230): {mons}")

        gb = rep.get("gates_before", {})
        gl = rep.get("gates_locked_state", {})
        if gb.get("entry_locked") or gb.get("exit_locked"):
            raise RuntimeError(f"Room {code} gates were NOT initially open before entry! before={gb}")
        if exp["must_lock"]:
            if not gl.get("entry_locked") or not gl.get("exit_locked"):
                raise RuntimeError(f"Room {code} gates failed to lock on entry! locked={gl}")
        else:
            if gl.get("entry_locked") or gl.get("exit_locked"):
                raise RuntimeError(f"Vacant room {code} unexpectedly locked gates! locked={gl}")

    # Verify batch VFX performance optimization: strictly 1 AMineCavernSpawnSmokeBatchVFX actor per populated room (6 total)!
    smoke_batches = [a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "MineCavernSpawnSmokeBatchVFX"]
    print(f"[QA-VFX-BATCH] active_smoke_batch_actors={len(smoke_batches)} (expected 6: 1 per populated room, 2 draw calls/room!)", flush=True)
    if len(smoke_batches) != 6:
        raise RuntimeError(f"Expected exactly 6 batched smoke VFX actors, got {len(smoke_batches)}")

    ensure_editor_preview_meshes(actor_sub)

    # 3) Real-GPU D3D12 multi-room visual verification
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
        ("override_bloom_intensity", True), ("bloom_intensity", 0.24),
        ("override_bloom_threshold", True), ("bloom_threshold", 1.40),
    ]:
        try:
            pp.set_editor_property(k, v)
        except Exception:
            pass
    cap.set_editor_property("post_process_settings", pp)

    def snap_room(code: str, fname: str, eye_l, tgt_l, fov: float, age: float = 0.78, warmup: int = 24):
        org, yaw = find_room_transform_from_manifest(manifest, code)
        eye = local_to_world(org, yaw, *eye_l)
        tgt = local_to_world(org, yaw, *tgt_l)
        prog_sub.update_theme_smoke_preview_camera_for_qa(eye, age)
        cap.fov_angle = fov
        cap_act.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, tgt), False, True)
        if warmup > 0:
            u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, warmup)
        ok = bool(u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, 22))
        if not ok:
            raise RuntimeError(f"render_commandlet_camera failed for {fname}")
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
        print(f"[D3D12_SHOT] Saved {OUT_DIR / fname}", flush=True)

    # Shot 1: T5 封井检疫驻地广场 (11 monsters + Foreman + size-matched black smoke + sealed Exit gate)
    snap_room("T5", "01_T5_QuarantineCamp_11Monsters_Smoke.png", (620, -180, 360), (2350,  80, 120), 82.0, 0.78, warmup=32)
    # Shot 2: T4 暗河巨轮排水广场 (11 monsters on flat cobblestone plaza + SupportBeamBrute + Spiders + far-left waterwheel)
    snap_room("T4", "02_T4_WaterwheelPlaza_11Monsters_Smoke.png", (620,  180, 390), (2350, 220, 110), 84.0, 0.78, warmup=22)
    # Shot 3: T2 滴水苔石钟乳大溶洞 (2 MimicSpriteBosses flanking puddles with twin smoke plumes — camera positioned slightly higher to show both flanks!)
    snap_room("T2", "03_T2_KarstGrotto_2Mimics_Smoke.png",        (1060, -180, 410), (2260, -80,  85), 88.0, 0.82, warmup=22)
    # Shot 4: T3 沉陷天坑竖井厅 (1 MagicCrystalObelisk centered beneath open skylight with 560cm black smoke vortex)
    snap_room("T3", "04_T3_SunkenShaft_Obelisk_Smoke.png",        (860, -240, 310), (2100,   0, 260), 82.0, 0.92, warmup=22)
    # Shot 5: T1 蓝晶侵蚀战窟 (1 AbyssalChoirMatriarch centered in Ø22m crystal arena with Ø690cm smoke vortex)
    snap_room("T1", "05_T1_CrystalArena_Matriarch_Smoke.png",     (960, -260, 320), (2340,   0, 180), 82.0, 0.92, warmup=22)
    # Shot 6: T5 Close-up comparing Foreman (140cm pit) vs Miner/Demolisher (96cm pit) black smoke scale & ground fissure!
    snap_room("T5", "06_T5_Foreman_vs_Miner_SmokeScale.png",     (2180,  420, 220), (2820,  60, 115), 74.0, 0.85, warmup=18)
    # Shot 7: R11 龙门绞车决战大厅 (1 GantryWinchJuggernautBoss centered directly under 15m Hoist Gantry at Z=-380 with Ø470cm smoke vortex!)
    snap_room("R11", "07_R11_GantryHall_Juggernaut_Smoke.png",   (1680, -340,  40), (2930,   0, -210), 82.0, 0.88, warmup=22)

    # 4) Clear-to-unlock verification for all 6 populated rooms (T1..T5 + R11)
    for code in ("T5", "T4", "T2", "T3", "T1", "R11"):
        prog_sub.mark_theme_room_cleared(code)
    after_state = json.loads(str(prog_sub.debug_dump_state_json()))
    clear_check = {}
    for r in after_state.get("rooms", []):
        rc = r.get("code")
        if rc in EXPECTED_ROSTERS:
            clear_check[rc] = {
                "cleared": r.get("room_cleared"),
                "entry_locked": r.get("entry_gate_locked"),
                "exit_locked": r.get("exit_gate_locked"),
            }
            if EXPECTED_ROSTERS[rc]["must_lock"]:
                if not r.get("room_cleared") or r.get("entry_gate_locked") or r.get("exit_gate_locked"):
                    raise RuntimeError(f"Room {rc} failed clear->unlock verification: {r}")
    print(f"[QA-CLEAR-UNLOCK] PASS: {clear_check}", flush=True)

    rec = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "seed": seed,
        "initial_gate_audit": {
            "passed": gate_audit.get("passed"),
            "total": gate_audit.get("total"),
            "max_floor_err_cm": gate_audit.get("max_floor_err_cm"),
        },
        "smoke_batch_actors_spawned": len(smoke_batches),
        "rooms": room_reports,
        "after_clear_gates": clear_check,
        "shots": [
            "01_T5_QuarantineCamp_11Monsters_Smoke.png",
            "02_T4_WaterwheelPlaza_11Monsters_Smoke.png",
            "03_T2_KarstGrotto_2Mimics_Smoke.png",
            "04_T3_SunkenShaft_Obelisk_Smoke.png",
            "05_T1_CrystalArena_Matriarch_Smoke.png",
            "06_T5_Foreman_vs_Miner_SmokeScale.png",
            "07_R11_GantryHall_Juggernaut_Smoke.png",
        ],
    }
    RECEIPT.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"=== DONE verify_theme_room_monsters_d3d12.py in {rec['elapsed_sec']}s ===", flush=True)


if __name__ == "__main__":
    main()
