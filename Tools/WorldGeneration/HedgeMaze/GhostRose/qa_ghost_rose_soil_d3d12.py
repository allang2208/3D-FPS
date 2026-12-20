"""Read-only UE 5.8 D3D12 review captures of 「幽灵蔷薇 (`ghostRose`)」 with its lowered soil mound, in the live HedgeMaze courtyard.
NEVER saves the map. Generates seeds until ghostRose spawns, then 4 SceneCapture shots + a contact sheet."""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

MAP = "/Game/GameMaps/Design/L_HedgeMaze_Subject"
OUT = Path(r"F:/FPSGAMEData/ArtReviews/HedgeMaze/20261218-GhostRose/SoilMound_V2_D3D12")
OUT.mkdir(parents=True, exist_ok=True)


def main():
    world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    for cmd in ("r.Nanite 1", "r.Nanite.MaxPixelsPerEdge 1.0", "r.Shadow.Virtual.Enable 0", "r.AntiAliasingMethod 1",
                "r.TextureStreaming 0", "r.Streaming.FullyLoadUsedTextures 1", "r.ForceLOD 0", "Editor.AsyncAssetCompilationFinishAll"):
        u.SystemLibrary.execute_console_command(world, cmd)
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    rose = u.load_asset("/Game/Dungeons/HedgeMaze/GhostRose/Meshes/SM_HM_GRS_GhostRoseTree")
    # Headless SceneCapture cannot stream Nanite pages: rebuild a 100 % fallback IN MEMORY ONLY (never saved) and render it.
    ns = rose.get_editor_property("nanite_settings")
    ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
    ns.set_editor_property("fallback_percent_triangles", 1.0)
    sm_sub.set_nanite_settings(rose, ns, apply_changes=True)
    u.SystemLibrary.execute_console_command(world, "r.Nanite 0")
    print(f"[QA] full-res fallback tris={rose.get_num_triangles(0)}", flush=True)

    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    gen = next((a for a in actors.get_all_level_actors() if a.get_class().get_name() == "HedgeMazeDungeonGenerator"), None)
    assert gen, "HedgeMazeDungeonGenerator not found"
    node = None
    seed_used = None
    for seed in range(73109, 73189):
        if not gen.generate_with_seed(seed):
            continue
        node = gen.get_ghost_rose_node()
        if node:
            seed_used = seed
            break
    assert node, "ghostRose did not spawn in seeds 73109..73188"
    soil = [c for c in node.get_components_by_class(u.StaticMeshComponent) if c.get_name() == "GrsSoilMound"]
    print(f"[QA] seed={seed_used} node={node.get_actor_location()} soil_component={'yes' if soil else 'NO'}", flush=True)

    tf = node.get_actor_transform()

    def W(p):
        return u.MathLibrary.transform_location(tf, u.Vector(*p))

    helpers = []
    sky = actors.spawn_actor_from_class(u.SkyLight, W((0, 0, 460)), u.Rotator(), transient=True)
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 0.5)
    cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment") or u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap")
    if cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", cube)
    sc.recapture_sky()
    helpers.append(sky)
    for loc, colr, inten, rad in [((300, -200, 300), u.LinearColor(0.95, 0.93, 0.88, 1), 46.0, 1400.0),
                                  ((200, 240, 250), u.LinearColor(0.70, 0.82, 1.0, 1), 28.0, 1200.0),
                                  ((-240, -60, 300), u.LinearColor(0.84, 0.82, 0.94, 1), 30.0, 1100.0)]:
        la = actors.spawn_actor_from_class(u.PointLight, W(loc), u.Rotator(), transient=True)
        p = la.point_light_component
        p.set_mobility(u.ComponentMobility.MOVABLE)
        p.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        p.set_light_color(colr)
        p.set_intensity(inten)
        p.set_attenuation_radius(rad)
        p.set_cast_shadows(False)
        helpers.append(la)

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actors.spawn_actor_from_class(u.SceneCapture2D, W((300, -150, 170)), u.Rotator(), transient=True)
    helpers.append(cap_actor)
    cap_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_actor.capture_component2d
    cap.texture_target = rt
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("always_persist_rendering_state", True)
    pp = cap.get_editor_property("post_process_settings")
    for k, v in {"auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL, "auto_exposure_apply_physical_camera_exposure": False,
                 "auto_exposure_bias": 0.3, "bloom_intensity": 0.4, "vignette_intensity": 0.12}.items():
        pp.set_editor_property("override_" + k, True)
        pp.set_editor_property(k, v)
    cap.set_editor_property("post_process_settings", pp)
    u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(12):
        cap.capture_scene()
        time.sleep(0.05)

    shots = []

    def snap(fname, eye, tgt, fov=50.0):
        e, t = W(eye), W(tgt)
        cap_actor.set_actor_location_and_rotation(e, u.MathLibrary.find_look_at_rotation(e, t), False, True)
        cap.fov_angle = fov
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(8):
            cap.capture_scene()
            time.sleep(0.03)
        u.RenderingLibrary.export_render_target(world, rt, str(OUT), fname)
        shots.append(fname)
        print(f"[QA-SHOT] {fname} exists={(OUT / fname).exists()}", flush=True)

    try:
        snap("01_front_34.png", (310, -160, 175), (0, 0, 95), 50)
        snap("02_soil_closeup_low.png", (150, -95, 55), (0, 0, 10), 48)
        snap("03_side_low.png", (15, 200, 48), (0, 0, 8), 46)
        snap("04_elevated.png", (140, 70, 330), (0, 0, 0), 52)
    finally:
        for h in helpers:
            if h and u.SystemLibrary.is_valid(h):
                actors.destroy_actor(h)
    (OUT / "qa.json").write_text(json.dumps({"seed": seed_used, "soil_component": bool(soil), "shots": shots}, indent=2), encoding="utf-8")
    print("GHOST_ROSE_SOIL_D3D12_QA_DONE", flush=True)
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
