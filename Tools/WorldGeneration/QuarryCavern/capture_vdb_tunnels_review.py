"""UE 5.8 Headless D3D12 Dedicated Tunnel & Room-to-Tunnel Floor Seam Close-Up Review Capture.

Uses the exact same calibrated SceneCapture2D + Lumen GI warmup + bake_city_reflection compiler flush
pipeline as capture_cavern_transition_review.py to capture 12 high-res (1280x720) D3D12 frames:
  - Shots 01..06: 6 distinct V2 Monolithic OpenVDB + 2K Heightmap Curved Tunnel interiors
  - Shots 07..12: 6 low-angle doorway floor & portal seam close-ups across R9->Tun0, Tun0->Room0,
    Room->Tun, Tun->R10, Tun->R11, and Tun->R12!
"""
import json
import math
import os
from pathlib import Path
import unreal as u

SUBJECT_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
MANIFEST_PATH = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/TransitionRooms/preview_layout_manifest.json")
OUT_DIR = Path(
    os.environ.get("CAVERN_R8_REVIEW_OUT")
    or os.environ.get("CAVERN_REVIEW_OUT_DIR")
    or "F:/FPSGAMEData/ArtReviews/QuarryCavernR8/VdbTunnels_Pass2"
)

eas = u.get_editor_subsystem(u.EditorActorSubsystem)
save_utils = u.EditorLoadingAndSavingUtils


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mf = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    tuns = mf["tunnels"]
    rooms = mf["rooms"]

    world = save_utils.load_map(SUBJECT_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {SUBJECT_MAP}")

    for cmd in (
        "r.ForceLOD 0", "r.ScreenPercentage 100", "r.MipMapLODBias -1",
        "r.Nanite.MaxPixelsPerEdge 1", "r.Nanite.ViewMeshLODBias.Offset -2",
        "r.Nanite.Streaming.Async 0", "r.Nanite.Streaming.Imposters 0",
        "r.Nanite.Streaming.StreamingPoolSize 1024", "r.RayTracing.Nanite.Mode 1",
    ):
        u.SystemLibrary.execute_console_command(world, cmd)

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

    shots = []
    seen_codes = set()
    chosen_tuns = []
    for t in tuns:
        c = t.get("code", str(t["index"]))
        if c not in seen_codes:
            seen_codes.add(c)
            chosen_tuns.append(t)
        if len(chosen_tuns) >= 6:
            break
    while len(chosen_tuns) < 6 and len(chosen_tuns) < len(tuns):
        for t in tuns:
            if t not in chosen_tuns:
                chosen_tuns.append(t)
            if len(chosen_tuns) >= 6:
                break

    for si, t in enumerate(chosen_tuns):
        eye = t["qa_cam_eye"]
        tgt = t["qa_cam_tgt"]
        fname = f"{si+1:02d}_Tun_{t.get('code','')}_{t['archetype']}.png"
        shots.append((fname, eye, tgt, 88.0, 1.30))

    def make_seam_shot(fname: str, sock_pos, yaw_deg: float, back_cm: float = 340.0, fwd_cm: float = 280.0):
        yr = math.radians(yaw_deg)
        fx, fy = math.cos(yr), math.sin(yr)
        eye = [sock_pos[0] - fx * back_cm, sock_pos[1] - fy * back_cm, sock_pos[2] + 148.0]
        tgt = [sock_pos[0] + fx * fwd_cm,  sock_pos[1] + fy * fwd_cm,  sock_pos[2] + 32.0]
        return (fname, eye, tgt, 84.0, 1.30)

    shots.append(make_seam_shot("07_Seam_R9_to_Tun0.png", tuns[0]["b0"], tuns[0]["start_yaw"], 360.0, 320.0))
    shots.append(make_seam_shot(f"08_Seam_Tun0_to_{rooms[0]['code']}.png", tuns[0]["b3"], tuns[0]["end_yaw"], 320.0, 280.0))
    r10_i = next((i for i, r in enumerate(rooms) if r["code"] == "R10"), 1)
    r11_i = next((i for i, r in enumerate(rooms) if r["code"] == "R11"), min(2, len(rooms) - 1))
    r12_i = next((i for i, r in enumerate(rooms) if r["code"] == "R12"), len(rooms) - 1)
    mid_i = min(1, len(rooms) - 1)
    shots.append(make_seam_shot(f"09_Seam_Tun_to_{rooms[mid_i]['code']}.png", tuns[mid_i]["b3"], tuns[mid_i]["end_yaw"], 320.0, 280.0))
    shots.append(make_seam_shot("10_Seam_Tun_to_R10.png", tuns[r10_i]["b3"], tuns[r10_i]["end_yaw"], 320.0, 320.0))
    shots.append(make_seam_shot("11_Seam_Tun_to_R11.png", tuns[r11_i]["b3"], tuns[r11_i]["end_yaw"], 320.0, 320.0))
    shots.append(make_seam_shot("12_Seam_Tun_to_R12.png", tuns[r12_i]["b3"], tuns[r12_i]["end_yaw"], 320.0, 320.0))

    # Synchronously flush ALL async StaticMesh, Texture, and Shader compilations before capture!
    all_smas = [a for a in eas.get_all_level_actors() if isinstance(a, u.StaticMeshActor)][:4]
    if all_smas and hasattr(u, "ApartmentExteriorAuthoringTools"):
        u.ApartmentExteriorAuthoringTools.bake_city_reflection(
            world, all_smas, "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupVdbTunQA",
            u.Vector(5550.0, -3700.0, 220.0), 64,
        )

    for _, eye, tgt, _, _ in shots[::3]:
        ve = u.Vector(*eye)
        cap.set_actor_location_and_rotation(ve, u.MathLibrary.find_look_at_rotation(ve, u.Vector(*tgt)), False, True)
        for _ in range(4):
            cc.capture_scene()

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
        print(f"[VDB-TUN-QA] {fname} | eye={[round(v,1) for v in eye]} fov={fov}")

    eas.destroy_actor(cap)
    print(f"VDB_TUNNELS_QA_CAPTURE_OK | shots={len(shots)} | out={OUT_DIR}")


if __name__ == "__main__":
    main()
