"""Read-only 10-View UE 5.8 D3D12 SM6 Visual Verification Capture for SulfurMine-R1 V3.3 (Site A).

100% pure stdlib + unreal (no numpy/PIL inside UE embedded Python!).
Host post-processor (`compose_d3d12_qa_boards.py`) composes the 6-pack & 4-pack contact boards
and computes exact Night Lighting Overexposure Gate metrics (Luma > 240 & Luma > 250).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import unreal as u

TOOLS_BUILD = Path("D:/FPS3D/FPSGAME/Tools/Build")
if str(TOOLS_BUILD) not in sys.path:
    sys.path.insert(0, str(TOOLS_BUILD))
import ue_python_queue  # noqa: E402

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
OUT_DIR     = Path("F:/FPSGAMEData/ArtReviews/SulfurMine_R1/UE58_D3D12")
SM_ORIGIN   = (-30700.0, 22700.0, -220.0)
WS_OX, WS_OY, WS_OZ, WS_YAW = -2050.0, -1350.0, 22.0, 42.0

save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def sm_world(lx: float, ly: float, lz: float) -> u.Vector:
    return u.Vector(SM_ORIGIN[0] + lx, SM_ORIGIN[1] + ly, SM_ORIGIN[2] + lz)


def ws_world_bl(bx_m: float, by_m: float, bz_m: float) -> u.Vector:
    ux, uy, uz = bx_m * 100.0, -by_m * 100.0, bz_m * 100.0
    r = math.radians(WS_YAW)
    ca, sa = math.cos(r), math.sin(r)
    return sm_world(WS_OX + ux * ca - uy * sa, WS_OY + ux * sa + uy * ca, WS_OZ + uz)


def apply_pp(pp, ev_bias: float, is_night: bool = False):
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", float(ev_bias))
    pp.set_editor_property("override_film_slope", True)
    pp.set_editor_property("override_film_toe", True)
    pp.set_editor_property("override_film_shoulder", True)
    pp.set_editor_property("override_bloom_intensity", True)
    pp.set_editor_property("override_bloom_threshold", True)
    pp.set_editor_property("override_local_exposure_method", True)
    if hasattr(u, "LocalExposureMethod") and hasattr(u.LocalExposureMethod, "BILATERAL"):
        pp.set_editor_property("local_exposure_method", u.LocalExposureMethod.BILATERAL)
    pp.set_editor_property("override_local_exposure_highlight_contrast_scale", True)
    pp.set_editor_property("override_local_exposure_shadow_contrast_scale", True)
    if is_night:
        pp.set_editor_property("film_slope", 0.88)
        pp.set_editor_property("film_toe", 0.56)
        pp.set_editor_property("film_shoulder", 0.28)
        pp.set_editor_property("bloom_intensity", 0.26)
        pp.set_editor_property("bloom_threshold", 1.45)
        pp.set_editor_property("local_exposure_highlight_contrast_scale", 0.60)
        pp.set_editor_property("local_exposure_shadow_contrast_scale", 0.92)
    else:
        pp.set_editor_property("film_slope", 0.86)
        pp.set_editor_property("film_toe", 0.54)
        pp.set_editor_property("film_shoulder", 0.30)
        pp.set_editor_property("bloom_intensity", 0.22)
        pp.set_editor_property("bloom_threshold", 1.65)
        pp.set_editor_property("local_exposure_highlight_contrast_scale", 0.72)
        pp.set_editor_property("local_exposure_shadow_contrast_scale", 0.82)


def main():
    ue_python_queue.require_ue_ticket(__file__, writes=False)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Could not load {VILLAGE_MAP}")

    # CRITICAL: Block until ALL PCD3D_SM6 shaders finish compiling so ZERO WorldGrid checkerboards appear!
    if hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
        u.ForestVillageRegion.flush_all_shader_compilation()
        u.log("[SM-D3D12-QA] Flushed all SM6 shader compilation before capture!")

    for cmd in (
        "r.Nanite 1",
        "r.Nanite.Streaming.StreamingPoolSize 1024",
        "r.Nanite.MaxPixelsPerEdge 0.5",
        "r.ForceLOD 0",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
        "r.Streaming.LimitPoolSizeToVRAM 0",
        "r.HLOD 0",
        "r.Fog 0",
    ):
        u.SystemLibrary.execute_console_command(world, cmd)

    compound = next((a for a in actors_sub.get_all_level_actors() if a.get_actor_label() == "SulfurMine_Compound"), None)
    if not compound:
        raise RuntimeError("SulfurMine_Compound not found in L_ForestPathVillage!")

    # Move editor LOD camera right into SulfurMine before activating Niagara so Engine.Owner.LODDistance
    # evaluates from the compound (~20 m) instead of default world origin (0,0,0) which is 382 m away!
    ue_sub = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    if ue_sub:
        ue_sub.set_level_viewport_camera_info(sm_world(-800, 1200, 850), u.Rotator(pitch=-18.0, yaw=-25.0, roll=0.0))

    # Helper to toggle dual-state SulfurMine_Compound + 5x 2F Windows in-memory (read-only QA!)
    def set_dual_state(restored: bool):
        for act in actors_sub.get_all_level_actors():
            if "SulfurMine.Window2F" in [str(t) for t in act.tags]:
                act.set_actor_hidden_in_game(not restored)
                for wc in act.get_components_by_class(u.SceneComponent):
                    wc.set_visibility(restored)
                    wc.set_hidden_in_game(not restored)
        for comp in compound.get_components_by_class(u.SceneComponent):
            ctags = [str(t) for t in comp.get_editor_property("component_tags")]
            is_ruin = "SulfurMine.Ruin" in ctags
            is_rest = "SulfurMine.Restored" in ctags
            if not is_ruin and not is_rest:
                continue
            shown = (not restored) if is_ruin else restored
            comp.set_visibility(shown)
            comp.set_hidden_in_game(not shown)

    # Spawn read-only ForceSolo Niagara preview twins tagged by Shared vs Restored!
    vfx_comps = list(compound.get_components_by_class(u.NiagaraComponent))
    solo_fx = []
    solo_fx_restored_only = []
    vfx_probe = []
    for nc in vfx_comps:
        ast = nc.get_asset()
        if not ast:
            continue
        nc_tags = [str(t) for t in nc.get_editor_property("component_tags")]
        is_rest_vfx = "SulfurMine.Restored" in nc_tags
        try:
            u.RainAssetEditor.compile_rain(ast, True)
        except Exception:
            pass
        fx = u.NiagaraFunctionLibrary.spawn_system_at_location(
            world, ast, nc.get_world_location(), nc.get_world_rotation(), nc.get_world_scale(),
            auto_destroy=False, auto_activate=False, pre_cull_check=False,
        )
        if not fx:
            continue
        if "HearthFireVFX" in nc_tags:
            try:
                fx.set_emitter_enable("Smoke", False)
                fx.set_emitter_enable("SparseNativeSmoke", False)
            except Exception:
                pass
        fx.set_cull_distance(0.0)
        fx.set_force_solo(True)
        fx.set_rendering_enabled(True)
        fx.set_visibility(True)
        fx.activate(True)
        fx.advance_simulation(95, 1.0 / 30.0)
        pcount = 0
        sample_alpha = []
        sample_size = []
        try:
            cache = u.NiagaraSimCacheFunctionLibrary.create_niagara_sim_cache(world)
            if u.NiagaraSimCacheFunctionLibrary.capture_niagara_sim_cache_immediate(
                cache, u.NiagaraSimCacheCreateParameters(), fx
            ) and cache.get_num_frames() > 0:
                for em in cache.get_emitter_names():
                    pos = cache.read_position_attribute("Position", em, False, 0)
                    pcount += len(pos)
                    cols = cache.read_color_attribute("Color", em, 0)
                    szs = cache.read_vector2_attribute("SpriteSize", em, 0)
                    if cols:
                        sample_alpha.append(round(float(cols[0].a), 3))
                    if szs:
                        sample_size.append([round(float(szs[0].x), 1), round(float(szs[0].y), 1)])
        except Exception as exc:
            u.log(f"[SM-D3D12-VFX-CACHE-WARN] {nc.get_name()}: {exc}")
        solo_fx.append(fx)
        if is_rest_vfx:
            solo_fx_restored_only.append(fx)
        vfx_probe.append({
            "comp": nc.get_name(), "asset": ast.get_name(), "restored_only": is_rest_vfx,
            "active": bool(fx.is_active()), "particles": pcount,
            "sample_alpha": sample_alpha, "sample_size_cm": sample_size,
        })
        u.log(f"[SM-D3D12-VFX-PROBE] {nc.get_name()} asset={ast.get_name()} rest_only={is_rest_vfx} particles={pcount}")
    (OUT_DIR / "vfx_probe.json").write_text(json.dumps(vfx_probe, indent=2), encoding="utf-8")
    u.log(f"[SM-D3D12-QA] Simulated 95 solo frames on {len(solo_fx)} live Niagara VFX twins")

    # Illuminate all 3 west-facing terraces from WSW afternoon golden sun (pitch=-42, yaw=-32) + rich ambient SkyLight!
    dir_lights = []
    sky_lights = []
    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-42.0, yaw=-32.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(6.2)
                dir_lights.append(lc)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_intensity(2.2)
                sky_lights.append(slc)

    helpers = []
    sky_fill = actors_sub.spawn_actor_from_class(u.SkyLight, sm_world(0, 0, 5000))
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(2.2)
    helpers.append(sky_fill)

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, sm_world(-4000, 3400, 2600))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    helpers.append(cap)
    cc = cap.capture_component2d
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cc.set_editor_property("always_persist_rendering_state", True)
    cc.texture_target = rt
    cc.set_editor_property("show_flag_settings", [
        u.EngineShowFlagsSetting("EyeAdaptation", True),
        u.EngineShowFlagsSetting("LocalExposure", True),
        u.EngineShowFlagsSetting("Tonemapper", True),
        u.EngineShowFlagsSetting("Bloom", True),
        u.EngineShowFlagsSetting("NaniteMeshes", True),
        u.EngineShowFlagsSetting("SingleLayerWater", True),
        u.EngineShowFlagsSetting("Translucency", True),
        u.EngineShowFlagsSetting("Particles", True),
        u.EngineShowFlagsSetting("Niagara", True),
    ])

    ruin_views = [
        ("20_V6_Ruined_Aerial_Overview",           sm_world(-4100,  3450, 2650), sm_world(  600,   150,  420), 66.0, 0.25),
        ("21_V6_Ruined_CalcaroneKiln_Bridge",      sm_world( -250,  2250, 1180), sm_world( 1550,   650,  720), 62.0, 0.25),
        ("22_V6_Ruined_Barracks_Campfire_Wagon",   sm_world(-1120,  -220,  390), sm_world(-2080, -1180,  200), 70.0, 0.25),
        ("23_V6_Ruined_LoadingYard_Gate_Fence",    sm_world(-2750,  1680,  300), sm_world(-1550,   920,   95), 68.0, 0.25),
        ("24_V6_Ruined_CrushingShed_Debris",       sm_world( -550, -2100,  580), sm_world( 1100, -1100,  380), 68.0, 0.25),
        ("25_V6_Ruined_UpperBench_Condenser_Rails",sm_world( 1420,  -450, 1320), sm_world( 2420,   320,  960), 66.0, 0.25),
    ]

    restored_views = [
        ("01_Aerial_Outpost_Overview",             sm_world(-4100,  3450, 2650), sm_world(  600,   150,  420), 66.0, 0.25),
        ("03_NonFlat_Ground_POM_Ruts_Close",       sm_world(-2750,  1680,  300), sm_world(-1550,   920,   95), 68.0, 0.25),
        ("04_Kiln_Fumarole_MantaflowSteam",        sm_world( -250,  2250, 1180), sm_world( 1550,   650,  720), 62.0, 0.25),
        ("05_AcidPool_EmeraldWater_Mist",          sm_world(-1220,  1120,  290), sm_world(  -80,   420,  -95), 72.0, 0.25),
        ("06_CrushingShed_OreCrib_Campfire",       sm_world(-1100, -1850,  460), sm_world(  950, -1100,  360), 70.0, 0.25),
        ("07_Barracks_1F_DiningSpread_Hearth",     ws_world_bl( 1.95, -1.85, 1.55), ws_world_bl(-0.35, -0.35, 0.92), 72.0, 0.85),
    ]

    exported = []
    def capture_shot(name, eye, target, fov, ev, is_night=False, frames=28):
        rot = u.MathLibrary.find_look_at_rotation(eye, target)
        if ue_sub:
            ue_sub.set_level_viewport_camera_info(eye, rot)
        cc.fov_angle = fov
        cap.set_actor_location(eye, False, True)
        cap.set_actor_rotation(rot, False)
        pp = cc.get_editor_property("post_process_settings")
        apply_pp(pp, ev_bias=ev, is_night=is_night)
        cc.set_editor_property("post_process_settings", pp)
        if hasattr(u, "ApartmentExteriorAuthoringTools") and hasattr(u.ApartmentExteriorAuthoringTools, "render_commandlet_camera"):
            u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, frames)
        else:
            for _ in range(20):
                cc.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{name}.png")
        exported.append(name)
        u.log(f"[SM-D3D12-QA] Captured {name}.png")

    try:
        # PASS 1: DEFAULT RUINED STATE (zero industrial smoke, zero campfire/lights, natural acid-pool mist ONLY!)
        set_dual_state(False)
        for fx in solo_fx_restored_only:
            fx.set_visibility(False)
            fx.set_rendering_enabled(False)
        for name, eye, target, fov, ev in ruin_views:
            capture_shot(name, eye, target, fov, ev, is_night=False, frames=28)

        # PASS 2: RESTORED STATE (verify 100% intact V5.0 restored visuals + Night Lighting Gate!)
        set_dual_state(True)
        for fx in solo_fx_restored_only:
            fx.set_visibility(True)
            fx.set_rendering_enabled(True)
        for name, eye, target, fov, ev in restored_views:
            capture_shot(name, eye, target, fov, ev, is_night=False, frames=28)

        # Night Lighting Verification Shot (Restored state — ue5-lighting-workflow §5!)
        for lc in dir_lights:
            lc.set_intensity(0.03)
        for slc in sky_lights:
            slc.set_intensity(0.05)
        sky_fill.light_component.set_intensity(0.04)

        capture_shot("10_Night_Lighting_Gate", sm_world(-2850, 1450, 420), sm_world(-1520, -250, 140), 72.0, 1.48, is_night=True, frames=24)
    finally:
        for fx in reversed(solo_fx):
            try:
                fx.destroy_component(fx)
            except Exception:
                pass
        for h in reversed(helpers):
            actors_sub.destroy_actor(h)

    (OUT_DIR / "captured_views.json").write_text(json.dumps(exported, indent=2), encoding="utf-8")
    u.log(f"[SM-D3D12-QA-DONE] Exported {len(exported)} raw D3D12 PNGs -> {OUT_DIR}")


if __name__ == "__main__":
    main()
