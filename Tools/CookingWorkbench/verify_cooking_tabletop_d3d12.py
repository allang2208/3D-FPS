"""Read-only 4-View UE 5.8 D3D12 In-Tavern Visual Verification of the Physical 3D Tabletop Cooking System:
  1. Exact ACookingWorldView Chef POV — StirFry (西红柿小炒肉): CleanStage + 4 real recipe props + Wok + Burner + HeatLever
  2. Live Mid-Toss Action Freeze — Wok pitched +22 deg with pork slices & tomato wedges flying mid-air above the bowl!
  3. SimmerStew Mode (乡野炖肉锅) — Hammered copper stewpot + lifted lid + simmering broth + potatoes/carrots/meat/salt
  4. Hero Macro — Plated SM_Dish_TomatoStirFryPork + ALL 4 Chef Shop Seasonings (Salt/Sugar/Oil/Vinegar) in real D3D12!

NEVER modifies or saves L_AbandonedVillage.umap.
"""
from __future__ import annotations

import math
from pathlib import Path
import unreal as u

MAP = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
OUT_DIR = Path(r"F:/FPSGAMEData/ArtReviews/CookingWorkbench20261207/TabletopCooking_D3D12")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def set_tavern_state(site, repaired: bool):
    for comp in site.get_components_by_class(u.StaticMeshComponent):
        tags = set(map(str, comp.component_tags))
        is_ruin = "VillageTavern.Ruined" in tags
        is_rep = "VillageTavern.Repaired" in tags
        if not is_ruin and not is_rep:
            continue
        show = (is_ruin != repaired)
        comp.set_visibility(show)
        comp.set_hidden_in_game(not show)


def main():
    world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    for cmd in (
        "r.Nanite 1", "r.Shadow.Virtual.Enable 0", "r.AntiAliasingMethod 1",
        "r.TextureStreaming 0", "r.Streaming.FullyLoadUsedTextures 1", "r.ForceLOD 0",
    ):
        u.SystemLibrary.execute_console_command(world, cmd)

    actors = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    all_actors = list(actors.get_all_level_actors())
    site = next(a for a in all_actors if "VillageTavern.Site" in map(str, a.tags))
    set_tavern_state(site, True)
    site_tf = site.get_actor_transform()

    # Exact East-wall AHillsTavernCookingStation transform in HallRoadR3: (561, 455, -2.0), yaw=-90!
    # NOTE: UE Python u.Rotator positional args are (roll, pitch, yaw) -> ALWAYS use explicit keyword args!
    bench_tf = u.MathLibrary.compose_transforms(
        u.Transform(u.Vector(561.0, 455.0, -2.0), u.Rotator(pitch=0.0, yaw=-90.0, roll=0.0), u.Vector(1, 1, 1)),
        site_tf,
    )

    def b_world(local_xyz):
        return u.MathLibrary.transform_location(bench_tf, u.Vector(*local_xyz))

    def b_tf(local_xyz, rot_pyr=(0.0, 0.0, 0.0), scale=1.0):
        return u.MathLibrary.compose_transforms(
            u.Transform(
                u.Vector(*local_xyz),
                u.Rotator(pitch=float(rot_pyr[0]), yaw=float(rot_pyr[1]), roll=float(rot_pyr[2])),
                u.Vector(scale, scale, scale) if isinstance(scale, (int, float)) else u.Vector(*scale),
            ),
            bench_tf,
        )

    helpers = []
    sun = next((a for a in all_actors if isinstance(a, u.DirectionalLight)), None)
    if sun:
        sun.set_actor_rotation(u.Rotator(pitch=-38.0, yaw=45.0, roll=0.0), False)
        lc = sun.get_component_by_class(u.DirectionalLightComponent)
        if lc:
            lc.set_mobility(u.ComponentMobility.MOVABLE)
            lc.set_intensity(3.2)

    sky = actors.spawn_actor_from_class(u.SkyLight, site_tf.translation + u.Vector(0, 0, 3000.0), u.Rotator(), transient=True)
    sky.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky.light_component.set_intensity(0.90)
    helpers.append(sky)

    def add_pt(local_xyz, intensity, radius, col=(1.0, 0.86, 0.68)):
        pl = actors.spawn_actor_from_class(u.PointLight, b_world(local_xyz), u.Rotator(), transient=True)
        plc = pl.point_light_component
        plc.set_mobility(u.ComponentMobility.MOVABLE)
        plc.set_editor_property("use_inverse_squared_falloff", False)
        plc.set_intensity_units(u.LightUnits.UNITLESS)
        plc.set_light_falloff_exponent(7.0)
        plc.set_attenuation_radius(radius)
        plc.set_intensity(intensity)
        plc.set_light_color(u.LinearColor(*col, 1.0))
        plc.set_cast_shadows(False)
        helpers.append(pl)

    add_pt((0, -90, 210), 4.2, 580.0, (1.0, 0.88, 0.72))
    add_pt((60, -20, 145), 2.4, 340.0, (1.0, 0.65, 0.34))

    P = "/Game/Building/CookingWorkbench20261207/Props/"
    M = "/Game/Building/CookingWorkbench20261207/Materials/"

    def spawn_sm(path, loc, rot=(0.0, 0.0, 0.0), scale=1.0, seat_minz=False, mat_override=None):
        sm = u.load_asset(path)
        if not sm:
            raise RuntimeError(f"Missing mesh: {path}")
        a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(), transient=True)
        helpers.append(a)
        smc = a.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_static_mesh(sm)
        adj = list(loc)
        if seat_minz:
            bb = sm.get_bounding_box()
            s_val = scale if isinstance(scale, (int, float)) else scale[2]
            adj[0] -= (bb.min.x + bb.max.x) * 0.5 * s_val
            adj[1] -= (bb.min.y + bb.max.y) * 0.5 * s_val
            adj[2] -= bb.min.z * s_val
        a.set_actor_transform(b_tf(tuple(adj), rot, scale), False, True)
        if mat_override:
            smc.set_material(0, mat_override)
        return a

    # Hide any pre-placed cooking station actor if present so CleanStage has 0 Z-fighting
    for a in all_actors:
        if "CookingStation" in a.get_class().get_name():
            a.set_actor_hidden_in_game(True)
            for sc in a.get_components_by_class(u.StaticMeshComponent):
                sc.set_visibility(False)

    # Clean Interactive Stage Bench
    spawn_sm("/Game/Building/CookingWorkbench20261207/Meshes/SM_CookingWorkbench_V2_CleanStage", (0, 0, 0))
    # Burner glow & heat lever (High heat = 1.0!)
    glow_mat = u.load_asset(M + "M_CookingBurnerGlow")
    glow_mid = u.MaterialLibrary.create_dynamic_material_instance(world, glow_mat) if glow_mat else None
    if glow_mid:
        glow_mid.set_scalar_parameter_value("HeatLevel", 1.0)
    burner = spawn_sm(P + "SM_CookingBrothSurface", (58, -18.5, 91.1), scale=(0.88, 0.88, 0.45), mat_override=glow_mid or glow_mat)
    lever = spawn_sm(P + "SM_CookingHeatLever", (58, -48.0, 86.4), rot=(0.0, 0.0, 35.0))

    # Active recipe tabletop props for 西红柿小炒肉
    meat_prop = spawn_sm("/Game/Items/WildlifeLoot20261207/Meshes/SM_RawMeatChunk", (-72, -8, 94.3), rot=(0, 12, 0), scale=0.85, seat_minz=True)
    tom_prop = spawn_sm("/Game/Items/CropHarvest20261111/Meshes/SM_Harvest_Tomato", (-46, -5, 94.3), rot=(0, -14, 0), scale=1.10, seat_minz=True)
    oil_prop = spawn_sm(P + "SM_Seasoning_Oil", (-18, -25, 90.08), rot=(0, -22, 0), scale=0.92, seat_minz=True)
    salt_prop = spawn_sm(P + "SM_Seasoning_Salt", (4, -25, 90.08), rot=(0, 18, 0), scale=0.95, seat_minz=True)
    plate_prop = spawn_sm(P + "SM_CookingPlate", (-12, 10, 90.08))

    # Wok & Spatula & Food Pieces (handle angled -58 deg ergonomically so wok bowl is 100% open to chef camera!)
    wok = spawn_sm(P + "SM_CookingWok", (58, -18.5, 91.5), rot=(0, -58, 0))
    spat = spawn_sm(P + "SM_CookingSpatula", (38, -38.5, 93.5), rot=(6, -125, 0))
    oil_film = spawn_sm(P + "SM_CookingBrothSurface", (58, -18.5, 92.65), scale=(0.62, 0.62, 0.30), mat_override=u.load_asset(M + "MI_Cook_OilLiquid"))

    pieces = []
    for i in range(10):
        ang = i * 2.4
        r = 2.0 + 7.5 * math.sqrt((i + 1) / 10.0)
        is_tom = (i % 2 == 1)
        pmesh = P + ("SM_CookingPiece_Tomato" if is_tom else "SM_CookingPiece_Meat")
        p = spawn_sm(pmesh, (58 + math.cos(ang) * r, -18.5 + math.sin(ang) * r, 93.0 + (r * r) * 0.022), rot=(10, i * 57.0, -8), scale=1.12)
        pieces.append((p, ang, r))

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cam = actors.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 0), u.Rotator(), transient=True)
    helpers.append(cam)
    cam.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cc = cam.capture_component2d
    cc.texture_target = rt
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.set_editor_property("always_persist_rendering_state", True)
    cc.set_editor_property("primitive_render_mode", u.SceneCapturePrimitiveRenderMode.PRM_RENDER_SCENE_PRIMITIVES)
    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM)
    pp.set_editor_property("override_auto_exposure_min_brightness", True)
    pp.set_editor_property("auto_exposure_min_brightness", 0.06)
    pp.set_editor_property("override_auto_exposure_max_brightness", True)
    pp.set_editor_property("auto_exposure_max_brightness", 1.80)
    pp.set_editor_property("override_auto_exposure_speed_up", True)
    pp.set_editor_property("auto_exposure_speed_up", 20.0)
    pp.set_editor_property("override_auto_exposure_speed_down", True)
    pp.set_editor_property("auto_exposure_speed_down", 20.0)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.72)
    cc.set_editor_property("post_process_settings", pp)

    def snap(fname, eye_b, aim_b, fov=62.0, ticks=24):
        pe = b_world(eye_b)
        pa = b_world(aim_b)
        cam.set_actor_location_and_rotation(pe, u.MathLibrary.find_look_at_rotation(pe, pa), False, True)
        cc.fov_angle = float(fov)
        u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, ticks)
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
        u.log(f"TABLETOP_QA_SHOT: {fname}")

    try:
        # Shot 1: Exact ACookingWorldView Chef POV (StirFry ready on burner!)
        snap("01_chef_pov_stirfry.png", (-6, -150, 168), (-4, -12, 96), fov=62.0, ticks=32)

        # Shot 2: LIVE MID-TOSS FREEZE FRAME! Wok pitched +22 deg & meat/tomato pieces soaring 16-24 cm airborne!
        wok.set_actor_transform(b_tf((58.0, -22.5, 100.5), (22.0, -58.0, 4.0)), False, True)
        spat.set_actor_transform(b_tf((50.0, -24.0, 107.0), (-18.0, -38.0, 0.0)), False, True)
        for idx, (p, ang, r) in enumerate(pieces):
            air_h = 109.0 + (idx % 4) * 4.5 + math.sin(idx * 1.3) * 2.5
            p.set_actor_transform(
                b_tf((57.0 + math.cos(ang + 0.5) * (r * 0.85), -20.0 + math.sin(ang + 0.5) * (r * 0.85), air_h),
                     (idx * 47.0, idx * 71.0, idx * 33.0), 1.15),
                False, True,
            )
        snap("02_wok_mid_toss_action.png", (38, -110, 146), (56, -18, 106), fov=48.0, ticks=22)

        # Shot 3: SimmerStew Mode (乡野炖肉锅 — hammered copper stewpot + lifted lid + broth!)
        for a in (wok, oil_film, meat_prop, tom_prop, oil_prop):
            a.set_actor_hidden_in_game(True)
            a.static_mesh_component.set_visibility(False)
        for p, _, _ in pieces:
            p.set_actor_hidden_in_game(True)
            p.static_mesh_component.set_visibility(False)
        stew_pot = spawn_sm(P + "SM_CookingStewPot", (58, -18.5, 91.35))
        stew_lid = spawn_sm(P + "SM_CookingStewLid", (86, 4.0, 91.8), rot=(0, 22, 0))
        broth = spawn_sm(P + "SM_CookingBrothSurface", (58, -18.5, 104.8))
        spat.set_actor_transform(b_tf((56, -18, 111.5), (-58.0, -45.0, 0.0)), False, True)
        pot_prop = spawn_sm("/Game/Items/CropHarvest20261111/Meshes/SM_Harvest_Potato", (-72, -8, 94.3), scale=1.15, seat_minz=True)
        car_prop = spawn_sm("/Game/Items/CropHarvest20261111/Meshes/SM_Harvest_Carrot", (-46, -5, 94.3), rot=(90, 88, 0), scale=1.0, seat_minz=True)
        snap("03_simmer_stew_mode.png", (-6, -150, 168), (-4, -12, 98), fov=62.0, ticks=22)

        # Shot 4: Hero Macro — Plated SM_Dish_TomatoStirFryPork (on open oak deck, 0 carving-board overlap!) + ALL 4 Shop Seasonings!
        plate_prop.static_mesh_component.set_visibility(False)
        salt_prop.static_mesh_component.set_visibility(False)
        pot_prop.static_mesh_component.set_visibility(False)
        car_prop.static_mesh_component.set_visibility(False)
        spawn_sm(P + "SM_Dish_TomatoStirFryPork", (-12, -16, 90.08), rot=(0, -10, 0), seat_minz=True)
        spawn_sm(P + "SM_Seasoning_Salt",    (-56,  10, 94.30), rot=(0, 15, 0), seat_minz=True)
        spawn_sm(P + "SM_Seasoning_Sugar",   (-38,  10, 94.30), rot=(0, -10, 0), seat_minz=True)
        spawn_sm(P + "SM_Seasoning_Oil",     (-14,  14, 90.08), rot=(0, -20, 0), seat_minz=True)
        spawn_sm(P + "SM_Seasoning_Vinegar", (  6,  14, 90.08), rot=(0, 25, 0), seat_minz=True)
        snap("04_dish_and_4_seasonings_macro.png", (-22, -86, 134), (-22, -2, 96), fov=45.0, ticks=22)
    finally:
        for h in helpers:
            if h and u.SystemLibrary.is_valid(h):
                h.destroy_actor()

    u.log("TABLETOP_COOKING_D3D12_QA_DONE")


if __name__ == "__main__":
    main()
