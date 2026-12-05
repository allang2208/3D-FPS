"""Headless UE 5.8 D3D12 16-View Visual QA Capture for:
  White Cliffs Quarry Cavern — Curved-Corridor Modular Dungeon (M1-M8 + Curved Spline Tunnels + Relocated R10/R11/R12)
  inside /Game/GameMaps/Design/L_QuarryCavern_Subject.
"""
import json
import math
import os
from pathlib import Path
import unreal as u

SUBJECT_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(os.environ.get(
    "FPS_CAVERN_R8_REVIEW_DIR",
    "F:/FPSGAMEData/ArtReviews/QuarryCavernR8/TransitionRooms_Pass1",
))
MANIFEST_PATH = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/TransitionRooms/preview_layout_manifest.json")

save_utils = u.EditorLoadingAndSavingUtils
eas = u.get_editor_subsystem(u.EditorActorSubsystem)


def eval_bezier(b0, b1, b2, b3, t: float):
    u_ = 1.0 - t
    return [
        (u_**3) * b0[k] + 3 * (u_**2) * t * b1[k] + 3 * u_ * (t**2) * b2[k] + (t**3) * b3[k]
        for k in range(3)
    ]


def xform_local(entry_pos, entry_yaw_deg: float, loc_xyz):
    r = math.radians(entry_yaw_deg)
    c, s = math.cos(r), math.sin(r)
    lx, ly, lz = loc_xyz
    return (
        entry_pos[0] + lx * c - ly * s,
        entry_pos[1] + lx * s + ly * c,
        entry_pos[2] + lz,
    )


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mf = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    world = save_utils.load_map(SUBJECT_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {SUBJECT_MAP}")

    # Verify RoomActor components & PointLights survived save_map -> load_map cleanly!
    rm_cnt, rm_smc, rm_pl = 0, 0, 0
    for a in eas.get_all_level_actors():
        if a.get_actor_label().startswith("CAV_GEN_Room_"):
            rm_cnt += 1
            rm_smc += len(a.get_components_by_class(u.StaticMeshComponent))
            rm_pl += len(a.get_components_by_class(u.PointLightComponent))
    print(f"[QA-CHECK] Loaded CAV_GEN_Room actors={rm_cnt} | StaticMeshComps={rm_smc} | PointLightComps={rm_pl}")

    u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(world, "r.ScreenPercentage 100")
    u.SystemLibrary.execute_console_command(world, "r.MipMapLODBias -1")
    u.SystemLibrary.execute_console_command(world, "r.Nanite.MaxPixelsPerEdge 1")
    u.SystemLibrary.execute_console_command(world, "r.Nanite.ViewMeshLODBias.Offset -2")
    u.SystemLibrary.execute_console_command(world, "r.Nanite.Streaming.Async 0")
    u.SystemLibrary.execute_console_command(world, "r.Nanite.Streaming.Imposters 0")
    u.SystemLibrary.execute_console_command(world, "r.Nanite.Streaming.StreamingPoolSize 1024")
    u.SystemLibrary.execute_console_command(world, "r.RayTracing.Nanite.Mode 1")

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap = eas.spawn_actor_from_class(u.SceneCapture2D, u.Vector(5550.0, -3700.0, 220.0), u.Rotator())
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cc = cap.capture_component2d
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cc.set_editor_property("capture_every_frame", False)
    cc.set_editor_property("capture_on_movement", False)
    cc.set_editor_property("post_process_blend_weight", 1.0)
    try:
        cc.set_editor_property("always_persist_rendering_state", True)
        cc.set_editor_property("show_flag_settings", [
            u.EngineShowFlagsSetting("EyeAdaptation", True),
            u.EngineShowFlagsSetting("LocalExposure", True),
            u.EngineShowFlagsSetting("VolumetricFog", True),
            u.EngineShowFlagsSetting("LumenReflections", True),
            u.EngineShowFlagsSetting("LumenGlobalIllumination", True),
            u.EngineShowFlagsSetting("NaniteMeshes", True),
        ])
    except Exception:
        pass

    pp = cc.get_editor_property("post_process_settings")
    for k, v in [
        ("override_auto_exposure_method", True),
        ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
        ("override_auto_exposure_apply_physical_camera_exposure", True),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", 1.30),
        ("override_film_slope", True),
        ("film_slope", 0.88),
        ("override_film_toe", True),
        ("film_toe", 0.58),
        ("override_film_shoulder", True),
        ("film_shoulder", 0.28),
        ("override_bloom_intensity", True),
        ("bloom_intensity", 0.24),
        ("override_bloom_threshold", True),
        ("bloom_threshold", 1.45),
        ("override_vignette_intensity", True),
        ("vignette_intensity", 0.26),
        ("override_local_exposure_highlight_contrast_scale", True),
        ("local_exposure_highlight_contrast_scale", 0.64),
        ("override_local_exposure_shadow_contrast_scale", True),
        ("local_exposure_shadow_contrast_scale", 0.92),
    ]:
        try:
            pp.set_editor_property(k, v)
        except Exception:
            pass
    cc.set_editor_property("post_process_settings", pp)

    by_code = {r["code"]: r for r in mf["rooms"]}

    # Local curated FPS camera (eye_local, target_local) for each of the 8 small rooms & 3 fixed rooms!
    room_cam_local = {
        "M1": ((280.0,  -90.0, 210.0), (1180.0,   40.0, 175.0), 86.0),
        "M2": ((260.0,  -40.0, 200.0), (1080.0, -140.0, 130.0), 88.0),
        "M3": ((260.0,  -20.0, 200.0), (1180.0,  200.0,  75.0), 86.0),
        "M4": ((280.0,  -50.0, 215.0), (1220.0,   60.0,  40.0), 88.0),
        "M5": ((280.0,  -40.0, 225.0), (1320.0,   40.0, -90.0), 88.0),
        "M6": ((240.0,  -30.0, 190.0), (1060.0,  180.0, 150.0), 88.0),
        "M7": ((280.0,  -40.0, 210.0), (1160.0,  140.0, 150.0), 88.0),
        "M8": ((260.0,  -50.0, 215.0), (1120.0,  -40.0, -40.0), 90.0),
        # Relocated Fixed Rooms (exact local coords after rigid normalization!)
        "R10": ((1350.0,  -120.0, 240.0), (2450.0,  -40.0, 120.0), 86.0),
        "R11": ((1180.0,  -100.0, 220.0), (3150.0,   20.0, -140.0), 88.0),
        "R12": (( 920.0,     0.0, 190.0), (4850.0,    0.0,  120.0), 84.0),
    }

    shots = []
    # Shots 01..08: All 8 Transition Small Rooms M1..M8!
    for idx, code in enumerate(["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"], 1):
        r = by_code.get(code)
        if not r:
            continue
        el, tl, fov = room_cam_local[code]
        eye = xform_local(r["entry_pos"], r["entry_yaw"], el)
        tgt = xform_local(r["entry_pos"], r["entry_yaw"], tl)
        shots.append((f"{idx:02d}_{code}_{r['segment']}.png", eye, tgt, fov, 1.32))

    # Shots 09..12: 4 Curved USplineMeshComponent Rock Tunnels & Portal Collar Seams!
    tunnels = mf["tunnels"]
    # Pick Tunnel 0 (R9 Split South Portal -> Curved Tunnel 0!), plus up to 3 diverse curved archetypes!
    picked_t = [tunnels[0]]
    seen_arch = {tunnels[0]["archetype"]}
    for t in tunnels[1:]:
        if t["archetype"] not in seen_arch and len(picked_t) < 4:
            picked_t.append(t)
            seen_arch.add(t["archetype"])
    for t in tunnels[1:]:
        if len(picked_t) < 4 and t not in picked_t:
            picked_t.append(t)

    for k, t in enumerate(picked_t, 9):
        b0, b1, b2, b3 = t["b0"], t["b1"], t["b2"], t["b3"]
        if k == 9:
            # Shot 09: Standing right inside R9 Split looking THROUGH the Portal Collar into Curved Tunnel 0!
            eye = (5550.0, -3420.0, 215.0)
            p_mid = eval_bezier(b0, b1, b2, b3, 0.45)
            tgt = (p_mid[0], p_mid[1], p_mid[2] + 150.0)
        else:
            if t.get("qa_cam_eye") and t.get("qa_cam_tgt"):
                eye = tuple(t["qa_cam_eye"])
                tgt = tuple(t["qa_cam_tgt"])
            else:
                p_eye = eval_bezier(b0, b1, b2, b3, 0.14)
                p_tgt = eval_bezier(b0, b1, b2, b3, 0.72)
                eye = (p_eye[0], p_eye[1], p_eye[2] + 185.0)
                tgt = (p_tgt[0], p_tgt[1], p_tgt[2] + 155.0)
        shots.append((f"{k:02d}_Tunnel{t['index']:02d}_{t['archetype']}.png", eye, tgt, 84.0, 1.32))

    # Shots 13..15: Rigidly Relocated R10 Mine01, R11 Mine02, R12 Boss Arena!
    for idx, code in [(13, "R10"), (14, "R11"), (15, "R12")]:
        r = by_code.get(code)
        if not r:
            continue
        el, tl, fov = room_cam_local[code]
        eye = xform_local(r["entry_pos"], r["entry_yaw"], el)
        tgt = xform_local(r["entry_pos"], r["entry_yaw"], tl)
        shots.append((f"{idx:02d}_Reloc_{code}.png", eye, tgt, fov, 1.30))

    # Shot 16: Rigidly Relocated Stage Boss 24K Gold Chest Vault!
    r12 = by_code.get("R12")
    if r12:
        # Local chest vault camera corresponding to orig (6445, -18940, -205) -> (6445, -19560, -255)
        eye = xform_local(r12["entry_pos"], r12["entry_yaw"], (6020.0, 895.0, 154.0))
        tgt = xform_local(r12["entry_pos"], r12["entry_yaw"], (6640.0, 895.0, 104.0))
        shots.append(("16_Reloc_R12_GoldChest.png", eye, tgt, 72.0, 1.24))

    # Flush ALL async StaticMesh, Texture, and Shader compilations synchronously before capturing!
    all_smas = [a for a in eas.get_all_level_actors() if isinstance(a, u.StaticMeshActor)][:4]
    if all_smas and hasattr(u, "ApartmentExteriorAuthoringTools"):
        u.ApartmentExteriorAuthoringTools.bake_city_reflection(
            world, all_smas, "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupTransitionQA",
            u.Vector(5550.0, -3700.0, 220.0), 64,
        )

    # Warm up Lumen GI across 4 representative shots
    for _, eye, tgt, _, _ in shots[::4]:
        ve = u.Vector(*eye)
        cap.set_actor_location_and_rotation(ve, u.MathLibrary.find_look_at_rotation(ve, u.Vector(*tgt)), False, True)
        for _ in range(4):
            cc.capture_scene()

    saved = []
    for fname, eye, tgt, fov, bias in shots:
        ve = u.Vector(*eye)
        rot = u.MathLibrary.find_look_at_rotation(ve, u.Vector(*tgt))
        cap.set_actor_location_and_rotation(ve, rot, False, True)
        cc.set_editor_property("fov_angle", float(fov))
        pp = cc.get_editor_property("post_process_settings")
        try:
            pp.set_editor_property("auto_exposure_bias", float(bias))
            cc.set_editor_property("post_process_settings", pp)
        except Exception:
            pass
        for _ in range(3):
            cc.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
        out_f = OUT_DIR / fname
        if not out_f.exists() and (OUT_DIR / f"{fname}.png").exists():
            (OUT_DIR / f"{fname}.png").rename(out_f)
        saved.append(fname)
        print(f"[QA-SHOT] {fname} | eye={[round(v,1) for v in eye]} fov={fov}")

    eas.destroy_actor(cap)
    print(f"TRANSITION_QA_CAPTURE_OK | shots={len(saved)} | out={OUT_DIR}")


if __name__ == "__main__":
    main()
