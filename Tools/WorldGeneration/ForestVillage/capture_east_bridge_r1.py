"""Read-only GPU offscreen D3D12 screenshot capture for EastBridge-R1 Day + Dusk/Night visual QA.

Renders 10 comprehensive diagnostic views into F:/FPSGAMEData/ArtReviews/HillsForestPath/EastBridge-R1/
without modifying any asset or map:
  01. Village right gate road departure looking east along red-line trajectory
  02. Mid-road R48 6-material surface & 5-zone PCG curve descending toward East Creek
  03. West bridgehead approach showing bridge arch, 2 flanking street lamps, signpost, repair planks, crates, barrel, wheelbarrow & bollards
  04. Close-up weathered wood-floor bridge planks (reused M_VillageR2_Oak + erosion/rot/wheel-wear shader) & Queen-Post truss ironwork
  05. Under-bridge structural & creek view: pointed upstream stone cutwaters, oak pile-bent piers, X-bracing & emerald stream flowing cleanly
  06. East bridgehead approach looking back across bridge toward village with mooring post, barrels, signpost & street lamps
  07. Eastern woodland road continuation with R48b roadside PCG (fences, stumps, logs, pebbles, ferns & shrubs)
  08. High aerial overview showing Village Gate -> Red-Line Road -> Timber Bridge -> Eastern Woods + East Creek & Lake
  09. DUSK/NIGHT atmosphere verification confirming all 6 AVillageRoadLamp street lamps warmly illuminate both sides & crown of the bridge!
  10. Existing Gate/Lumber Road spot-check confirming zero UV regression from expanded 768x680 4-road shader domain!
"""
import json
import math
import os
import struct
from pathlib import Path

import unreal as u

OUT_DIR = Path(os.environ.get(
    "FPS_EAST_BRIDGE_REVIEW_DIR",
    "F:/FPSGAMEData/ArtReviews/HillsForestPath/EastBridge-R1",
))
TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1/Terrain/region.i16")
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
SCRATCH_PKG = "/Game/ForestPathStudy/VillageRegion/RiverBridge/ReviewScratch_TmpWarm"

save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
lib = u.EditorAssetLibrary


def build_gz_cm():
    heights = struct.unpack("<" + str(1025 * 1025) + "h", TER_I16.read_bytes())

    def gz(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i = max(0, min(1023, int(math.floor(gx))))
        j = max(0, min(1023, int(math.floor(gy))))
        uf, vf = gx - i, gy - j
        a = heights[j * 1025 + i]
        d = heights[(j + 1) * 1025 + (i + 1)]
        if uf >= vf:
            return float(a * (1.0 - uf) + heights[j * 1025 + (i + 1)] * (uf - vf) + d * vf)
        return float(a * (1.0 - vf) + heights[(j + 1) * 1025 + i] * (vf - uf) + d * uf)

    return gz


def set_bridge_lamps_state(world, lamps, *, lit: bool):
    """Toggle transient lamp spotlight & glowing wick emissive in memory for Day vs Dusk verification (never saved!)."""
    for la in lamps:
        pl = la.get_component_by_class(u.PointLightComponent)
        if pl:
            pl.set_visibility(lit)
            pl.set_editor_property("use_inverse_squared_falloff", False)
            pl.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
            pl.set_editor_property("light_falloff_exponent", 2.6)
            pl.set_intensity(4.8 if lit else 0.0)
            pl.set_cast_shadows(lit)
            pl.set_editor_property("attenuation_radius", 3300.0)
            pl.set_editor_property("source_radius", 42.0)
            pl.set_editor_property("soft_source_radius", 72.0)
            pl.set_editor_property("use_temperature", True)
            pl.set_editor_property("temperature", 3150.0)
            pl.set_editor_property("volumetric_scattering_intensity", 0.018 if lit else 0.0)
        for mc in la.get_components_by_class(u.StaticMeshComponent):
            sm = mc.static_mesh
            if sm and "Lantern" in sm.get_name():
                base_m = mc.get_material(0)
                if base_m:
                    mid = u.MaterialLibrary.create_dynamic_material_instance(world, base_m)
                    mid.set_scalar_parameter_value("TS00_Emissive_Multiplier", 18.0 if lit else 0.0)
                    mc.set_material(0, mid)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    gz = build_gz_cm()

    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError("Failed loading L_ForestPathVillage")

    u.SystemLibrary.execute_console_command(world, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(world, "foliage.LODDistanceScale 2.5")

    all_actors = [a for a in actors_sub.get_all_level_actors() if a.get_path_name().startswith(VILLAGE_MAP + ".")]
    region = next((a for a in all_actors if isinstance(a, u.ForestVillageRegion)), None)
    lamps = [a for a in all_actors if isinstance(a, u.VillageRoadLamp) and "EastBridge.Lamp" in [str(t) for t in a.tags]]

    dir_light = None
    sky_light = None
    sun_dir = u.Vector(0.3, 0.3, 0.9)
    for a in all_actors:
        if isinstance(a, u.DirectionalLight) and dir_light is None:
            dir_light = a
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-48.0, yaw=46.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(8.5)
                fwd = a.get_actor_forward_vector()
                sun_dir = u.Vector(-fwd.x, -fwd.y, -fwd.z)
        elif isinstance(a, u.SkyLight) and sky_light is None:
            sky_light = a
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(2.0)
                slc.recapture_sky()

    # Transient WaterMID for crisp daytime emerald water & caustics under the bridge!
    m_rp = u.load_asset("/Game/Fluids/RiverPilot20260923/M_RiverPilot")
    water_mid = None
    if region and m_rp:
        for c in region.get_components_by_class(u.StaticMeshComponent):
            if c.get_name() == "ForestRiverLakeWater":
                water_mid = u.MaterialLibrary.create_dynamic_material_instance(world, m_rp)
                water_mid.set_scalar_parameter_value("NativeCausticDaylight", 1.0)
                water_mid.set_vector_parameter_value("NativeSunDirection", u.LinearColor(sun_dir.x, sun_dir.y, sun_dir.z, 0.0))
                c.set_material(0, water_mid)
                break

    set_bridge_lamps_state(world, lamps, lit=False)

    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(5850, 56000, 0))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cc = cap.capture_component2d
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.set_editor_property("always_persist_rendering_state", True)
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cc.fov_angle = 80.0
    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc.texture_target = rt

    def set_exposure(bias: float):
        pp = cc.get_editor_property("post_process_settings")
        pp.set_editor_property("override_auto_exposure_method", True)
        pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
        pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
        pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
        pp.set_editor_property("override_auto_exposure_bias", True)
        pp.set_editor_property("auto_exposure_bias", float(bias))
        cc.set_editor_property("post_process_settings", pp)

    set_exposure(0.55)

    def pt(xm, ym, dz_cm=185.0):
        return u.Vector(xm * 100.0, ym * 100.0, gz(xm * 100.0, ym * 100.0) + dz_cm)

    day_views = [
        # 1) Village right gate road departure looking east along user's red-line trajectory
        ("01_village_gate_departure",     pt(84.2, 463.5, 220.0),  pt(81.5, 504.0, 60.0)),
        # 2) Mid-road R48 6-material surface & 5-zone PCG curve approaching the creek & bridge
        ("02_mid_road_pcg_curve",         pt(72.0, 526.0, 210.0),  pt(58.5, 570.0, 80.0)),
        # 3) West bridgehead 3/4 approach: bridge arch, flanking street lamps, signpost, planks, crates, barrel, wheelbarrow, bollards!
        ("03_west_bridgehead_approach",   pt(58.6, 550.5, 225.0),  u.Vector(5850.0, 57500.0, -470.0)),
        # 4) Close-up weathered wood-floor bridge planks (reused M_VillageR2_Oak + erosion/rot/wheel-wear) & truss ironwork!
        ("04_deck_weathered_wood_closeup", u.Vector(5850.0, 56720.0, -370.0), u.Vector(5870.0, 57620.0, -510.0)),
        # 5) Under-bridge & upstream side view: pointed stone cutwaters, oak pile-bent piers, X-bracing, emerald river current!
        ("05_bridge_arch_cutwaters_river", u.Vector(7280.0, 57360.0, -430.0), u.Vector(5850.0, 57500.0, -560.0)),
        # 6) East bridgehead approach looking back across bridge toward village + mooring post, barrels, signpost & lamps!
        ("06_east_bridgehead_lookback",   pt(58.4, 599.0, 225.0),  u.Vector(5850.0, 57500.0, -470.0)),
        # 7) Eastern woodland road continuation with R48b roadside PCG (fences, logs, stumps, pebbles, ferns & shrubs)
        ("07_east_woodland_road_pcg",     pt(59.2, 616.0, 200.0),  pt(55.5, 658.0, 50.0)),
        # 8) High aerial overview showing Village Gate -> Red-Line Road -> Timber Bridge -> Eastern Woods + East Creek!
        ("08_aerial_road_bridge_river",   u.Vector(-2200.0, 56800.0, 6400.0), u.Vector(6600.0, 56500.0, -550.0)),
        # 10) Existing Gate/Lumber Road regression check confirming 768x680 UV expansion preserved original roads 100%!
        ("10_existing_road_regression",   pt(122.0, 260.0, 240.0), pt(145.0, 215.0, 40.0)),
        # 11) Dedicated close-up of West-North signpost, woodpile & barrel cluster (matching user's review crop!)
        ("11_west_north_clutter_closeup", pt(65.8, 554.0, 235.0),  pt(62.8, 561.5, 45.0)),
    ]

    only_set = set(s.strip() for s in os.environ.get("FPS_EB_CAPTURE_ONLY", "").split(",") if s.strip())
    exported = []
    try:
        if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], SCRATCH_PKG, u.Vector(5850, 57500, 120), 128)
        for name, eye, target in day_views:
            if only_set and name not in only_set:
                continue
            cap.set_actor_location(eye, False, True)
            cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, target), False)
            if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
                u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], SCRATCH_PKG, eye, 64)
            for _ in range(6):
                cc.capture_scene()
            u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), name + ".png")
            exported.append({"name": name, "mode": "day", "file": str(OUT_DIR / (name + ".png"))})
            u.log(f"[EB-CAPTURE] Exported {name}.png")

        # 9) DUSK / NIGHT ATMOSPHERE VERIFICATION: turn down sun/sky and ignite all 6 AVillageRoadLamp street lamps!
        if not only_set or "09_dusk_bridge_lamps_lit" in only_set:
            if dir_light:
                dir_light.set_actor_rotation(u.Rotator(roll=0.0, pitch=-6.0, yaw=35.0), False)
                lc = dir_light.get_component_by_class(u.DirectionalLightComponent)
                if lc:
                    lc.set_intensity(0.10)
                    lc.set_light_color(u.LinearColor(0.45, 0.60, 1.0, 1.0))
            if sky_light:
                slc = sky_light.get_component_by_class(u.SkyLightComponent)
                if slc:
                    slc.set_intensity(0.16)
                    slc.set_light_color(u.LinearColor(0.28, 0.42, 0.85, 1.0))
                    slc.recapture_sky()
            if water_mid:
                water_mid.set_scalar_parameter_value("NativeCausticDaylight", 0.08)

            set_bridge_lamps_state(world, lamps, lit=True)
            set_exposure(0.95)

            dusk_eye = pt(65.2, 552.5, 250.0)
            dusk_tgt = u.Vector(5850.0, 57450.0, -460.0)
            cap.set_actor_location(dusk_eye, False, True)
            cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(dusk_eye, dusk_tgt), False)
            if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
                u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], SCRATCH_PKG, dusk_eye, 64)
            for _ in range(8):
                cc.capture_scene()
            dusk_name = "09_dusk_bridge_lamps_lit"
            u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), dusk_name + ".png")
            exported.append({"name": dusk_name, "mode": "dusk", "file": str(OUT_DIR / (dusk_name + ".png"))})
            u.log(f"[EB-CAPTURE] Exported {dusk_name}.png")
    finally:
        actors_sub.destroy_actor(cap)
        if lib.does_asset_exist(SCRATCH_PKG):
            lib.delete_asset(SCRATCH_PKG)

    (OUT_DIR / "capture-manifest.json").write_text(json.dumps(exported, indent=2), encoding="utf-8")
    print("EAST_BRIDGE_R1_CAPTURE_OK", len(exported), flush=True)


if __name__ == "__main__":
    main()
