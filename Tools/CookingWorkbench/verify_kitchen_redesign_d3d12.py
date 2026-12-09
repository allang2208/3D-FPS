"""Read-only 6-view D3D12 in-tavern Visual QA of the redesigned 1F East Kitchen:
  - AAA SM_CookingWorkbench_V2 placed flush against East wall pier in user's red-circle bay (561, 455, -2.0, yaw=-90)
  - Relocated SM_TavernWashStand (矮桌) placed flush against North wall window bay (308, 772, -2.0, yaw=-90)
  - Chef Barnaby (SK_VillageChef_R1) in R3 natural human A_Chef_ArmsCrossedLook pose at new S0 (415, 560, -1.5, yaw=-145)
  - Side-by-side real tavern lighting & material contrast comparison against SM_TavernCookHearth & SM_TavernWashStand.

NEVER modifies or saves L_AbandonedVillage.umap.
"""
from __future__ import annotations

import math
from pathlib import Path
import unreal as u

MAP = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
OUT_DIR = Path(r"F:/FPSGAMEData/ArtReviews/CookingWorkbench20261207/TavernKitchenV2_D3D12")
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
    for lamp in site.get_components_by_class(u.LightComponent):
        tags = set(map(str, lamp.component_tags))
        if "VillageTavern.Repaired" in tags or "VillageTavern.InnLight" in tags or "VillageTavern.CounterPendant" in tags:
            lamp.set_visibility(repaired)
            lamp.set_hidden_in_game(not repaired)


def main():
    world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    if not world:
        raise RuntimeError("Failed loading " + MAP)

    for cmd in (
        "r.Nanite 1",
        "r.Shadow.Virtual.Enable 0",
        "r.AntiAliasingMethod 1",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
        "r.ForceLOD 0",
    ):
        u.SystemLibrary.execute_console_command(world, cmd)

    actors = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    all_actors = list(actors.get_all_level_actors())
    site = next(a for a in all_actors if "VillageTavern.Site" in map(str, a.tags))
    set_tavern_state(site, True)
    site_tf = site.get_actor_transform()

    def to_world(local_xyz):
        return u.MathLibrary.transform_location(site_tf, u.Vector(*local_xyz))

    def to_world_tf(local_xyz, yaw_deg=0.0, scale=1.0):
        return u.MathLibrary.compose_transforms(
            u.Transform(
                location=u.Vector(*local_xyz),
                rotation=u.Rotator(pitch=0.0, yaw=float(yaw_deg), roll=0.0),
                scale=u.Vector(scale, scale, scale),
            ),
            site_tf,
        )

    helpers = []

    # Daylight + warm kitchen fill (matches capture_tavern_1f_qa.py proven real tavern lighting!)
    sun = next((a for a in all_actors if isinstance(a, u.DirectionalLight)), None)
    if sun:
        sun.set_actor_rotation(u.Rotator(pitch=-38.0, yaw=45.0, roll=0.0), False)
        lc = sun.get_component_by_class(u.DirectionalLightComponent)
        if lc:
            lc.set_mobility(u.ComponentMobility.MOVABLE)
            lc.set_intensity(3.2)
            lc.set_light_color(u.LinearColor(1.0, 0.95, 0.88, 1.0))

    sky_fill = actors.spawn_actor_from_class(u.SkyLight, site_tf.translation + u.Vector(0, 0, 3000.0), u.Rotator(), transient=True)
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(0.85)
    helpers.append(sky_fill)

    def spawn_light(loc, intensity=3.4, radius=560.0, col=(1.0, 0.72, 0.42)):
        pl = actors.spawn_actor_from_class(u.PointLight, to_world(loc), u.Rotator(), transient=True)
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

    # Kitchen hearth glow + warm ceiling task lights matching real tavern interior lighting
    spawn_light((563, 79, 37), intensity=3.8, radius=680.0, col=(1.0, 0.54, 0.24))
    spawn_light((410, 460, 235), intensity=3.2, radius=620.0, col=(1.0, 0.84, 0.64))
    spawn_light((330, 680, 225), intensity=2.8, radius=560.0, col=(1.0, 0.84, 0.64))

    v2_weathered = u.load_asset("/Game/WorldGeneration/VillageTavern/PolishV2/Materials/MI_TavernV2_WeatheredOak")
    v2_dark = u.load_asset("/Game/WorldGeneration/VillageTavern/PolishV2/Materials/MI_TavernV2_DarkJoinery")
    v2_stone = u.load_asset("/Game/WorldGeneration/VillageTavern/PolishV2/Materials/M_TavernV2_ChimneyStone")
    village_oak = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Materials/M_VillageR2_Oak")
    village_end = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Materials/M_VillageR2_Endgrain")
    ember_mat = u.load_asset("/Game/WorldGeneration/TemperateHills/ShopLighting/M_StaffHearthEmber")

    def spawn_prop(path, loc, yaw=0.0, mat_mode=""):
        sm = u.load_asset(path)
        if not sm:
            raise RuntimeError(f"Missing mesh: {path}")
        a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(), transient=True)
        helpers.append(a)
        smc = a.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_static_mesh(sm)
        a.set_actor_transform(to_world_tf(loc, yaw_deg=yaw), False, True)
        if mat_mode == "wood":
            for i, s in enumerate(sm.static_materials):
                sn = str(s.material_slot_name)
                if sn == "OiledOak" and v2_weathered:
                    smc.set_material(i, v2_weathered)
                elif sn == "Sawn" and v2_dark:
                    smc.set_material(i, v2_dark)
        elif mat_mode == "hearth":
            for i, s in enumerate(sm.static_materials):
                sn = str(s.material_slot_name)
                if sn == "Ember" and ember_mat:
                    smc.set_material(i, ember_mat)
                elif sn == "HearthStone" and v2_stone:
                    smc.set_material(i, v2_stone)
        elif mat_mode == "firewood":
            for i, s in enumerate(sm.static_materials):
                sn = str(s.material_slot_name)
                if sn == "DarkWood" and v2_dark:
                    smc.set_material(i, v2_dark)
                elif sn == "DarkBark" and village_oak:
                    smc.set_material(i, village_oak)
                elif sn == "SplitHeartwood" and village_end:
                    smc.set_material(i, village_end)
        return a

    T = "/Game/WorldGeneration/VillageTavern/"
    # 1. Existing Hearth, FirewoodRack, Pantry, Cask, DryingRack (exact HillsTavernInterior.cpp positions)
    spawn_prop(T + "KitchenHearth/SM_TavernCookHearth", (615, 79, -2.1), 180.0, mat_mode="hearth")
    spawn_prop("/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props/SM_WH_FirewoodRack_R6", (582, 224, -2.0), -90.0, mat_mode="firewood")
    spawn_prop(T + "Furniture/SM_TavernBackbar", (499, 782, -3.4), -90.0, mat_mode="wood")
    spawn_prop(T + "Service/SM_TavernAleCask", (175, 758, -1.2), 38.0)
    spawn_prop(T + "DryingRack/SM_TavernDryingRack", (432, 478, 305.0), 0.0)

    # 2. RELOCATED SM_TavernWashStand (矮桌) -> North wall under North window between Cask & Pantry!
    spawn_prop(T + "KitchenStations/SM_TavernWashStand", (308, 772, -2.0), -90.0, mat_mode="wood")

    # 3. NEW AAA SM_CookingWorkbench_V2 -> East wall solid pier inside user's red-circle bay (facing West -X)!
    spawn_prop("/Game/Building/CookingWorkbench20261207/Meshes/SM_CookingWorkbench_V2", (561, 455, -2.0), -90.0)

    # 4. Real AVillageTavernChef actor in NEW R3 Natural Human Arms-Crossed Pose at new S0 (415, 560, -1.5, yaw=-145)
    chef_actor = actors.spawn_actor_from_class(u.VillageTavernChef, u.Vector(0, 0, 0), u.Rotator(), transient=True)
    helpers.append(chef_actor)
    chef_actor.set_actor_transform(to_world_tf((415.0, 560.0, -1.5), yaw_deg=-145.0), False, True)
    chef_actor.refresh_preview_appearance()
    skc = chef_actor.get_component_by_class(u.SkeletalMeshComponent)
    skc.set_editor_property("override_min_lod", True)
    skc.set_editor_property("min_lod_model", 1)
    skc.set_forced_lod(2)  # Exact in-game default LOD1!
    skc.set_editor_property(
        "visibility_based_anim_tick_option",
        u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES,
    )
    chef_actor.set_preview_pose(0, 1.35)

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
    pp.set_editor_property("auto_exposure_bias", 0.65)
    cc.set_editor_property("post_process_settings", pp)

    shots = [
        ("01_kitchen_user_angle.png",   (272, 355, 162), (555, 435,  98), 70.0, 0.68),
        ("02_workbench_front_hero.png", (375, 470, 134), (558, 465,  94), 52.0, 0.72),
        ("03_workbench_stove_macro.png",(385, 355, 114), (558, 392,  76), 52.0, 0.72),
        ("04_north_washstand_reloc.png",(305, 500, 146), (318, 768,  80), 58.0, 0.68),
        ("05_kitchen_overview_top.png", (215, 530, 245), (505, 470,  68), 68.0, 0.68),
        ("06_chef_r3_in_tavern.png",    (265, 425, 148), (425, 555, 128), 46.0, 0.68),
    ]
    try:
        for idx, (fn, loc_l, aim_l, fov, bias) in enumerate(shots):
            pp_s = cc.get_editor_property("post_process_settings")
            pp_s.set_editor_property("auto_exposure_bias", float(bias))
            cc.set_editor_property("post_process_settings", pp_s)
            pw = to_world(loc_l)
            aw = to_world(aim_l)
            rot = u.MathLibrary.find_look_at_rotation(pw, aw)
            cam.set_actor_location_and_rotation(pw, rot, False, True)
            cc.fov_angle = float(fov)
            ticks = 36 if idx == 0 else 24
            if hasattr(u, "ApartmentExteriorAuthoringTools"):
                u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, ticks)
            else:
                for _ in range(12):
                    cc.capture_scene()
            u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fn)
            out_f = OUT_DIR / fn
            u.log(f"KITCHEN_V2_QA_FRAME: {fn} exists={out_f.exists()} bytes={out_f.stat().st_size if out_f.exists() else 0}")
    finally:
        for h in helpers:
            if h and u.SystemLibrary.is_valid(h):
                h.destroy_actor()

    u.log("KITCHEN_V2_D3D12_QA_DONE")


if __name__ == "__main__":
    main()
