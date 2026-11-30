"""Read-only 4-station D3D12 GPU offscreen visual QA for SK_FemaleResearcher's 4 bespoke Work Animations
at the REAL occupied Witch's Hut Research Outpost workstations in L_ForestPathVillage (NEVER saves map!):
  1. BrewCauldron   (with SM_Potion_Medium_Closed attached to hand_r at HeroQuixelCauldron)
  2. SortSpecimens  (with SM_HerbalistFlowerBunch attached to hand_r at OccSpecimenTable, >= 50 cm clear of OccStool!)
  3. StudyScroll    (with SM_WitchHut_medieval_scrolls attached to hand_r at ApothecaryTable / clearing)
  4. CheckHerbRack  (reaching up toward hanging herbs at OccDryingStand NW anchor)

Outputs 4 1280x720 PNGs + stitched 2x2 contact sheet:
  F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpost/FemaleResearcher/FemaleResearcher_WorkAnims_QA.png
"""
import math
import struct
from pathlib import Path
import unreal as u

OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpost/FemaleResearcher/WorkQA")
SHEET_PATH = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpost/FemaleResearcher/FemaleResearcher_WorkAnims_QA.png")
TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1/Terrain/region.i16")
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
SCRATCH_PKG = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/FemaleResearcherWorkQAScratch_Tmp"
HUT_CX_CM = 15200.0
HUT_CY_CM = -4400.0

DEST = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female"
MESH_PATH = f"{DEST}/SK_FemaleResearcher"
ANIM_BREW = f"{DEST}/A_FemaleResearcher_BrewCauldron"
ANIM_SORT = f"{DEST}/A_FemaleResearcher_SortSpecimens"
ANIM_SCROLL = f"{DEST}/A_FemaleResearcher_StudyScroll"
ANIM_RACK = f"{DEST}/A_FemaleResearcher_CheckHerbRack"

PROP_FLASK = "/Game/Items/Consumables/PotionTiersV1/SM_Potion_Medium_Closed"
PROP_HERB = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistFlowerBunch"
PROP_SCROLL = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/medieval_scrolls/SM_xivoaca_tier_2/StaticMeshes/SM_WHQ_medieval_scrolls"

save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
lib = u.EditorAssetLibrary


def build_gz():
    heights = struct.unpack("<" + str(1025 * 1025) + "h", TER_I16.read_bytes())

    def gz_cm(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i0 = max(0, min(1023, int(math.floor(gx))))
        j0 = max(0, min(1023, int(math.floor(gy))))
        i = i0 if (-252 <= (i0 - 624) < 252) else (i0 & ~1)
        j = j0 if (-252 <= (j0 - 320) < 612) else (j0 & ~1)
        k = min(1024, i + (1 if (-252 <= (i - 624) < 252) else 2))
        l = min(1024, j + (1 if (-252 <= (j - 320) < 612) else 2))
        uf = (gx - i) / max(1, k - i)
        vf = (gy - j) / max(1, l - j)
        a = heights[j * 1025 + i]
        d = heights[l * 1025 + k]
        if uf >= vf:
            return float(a * (1.0 - uf) + heights[j * 1025 + k] * (uf - vf) + d * vf)
        return float(a * (1.0 - vf) + heights[l * 1025 + i] * (vf - uf) + d * uf)

    return gz_cm


def apply_occupied_state_in_memory(actor):
    if not actor:
        return
    for c in list(actor.get_components_by_class(u.ActorComponent)):
        tags = {str(t) for t in c.component_tags}
        is_wild = "WitchHut.Wild" in tags
        is_occ = "WitchHut.Occupied" in tags
        if not is_wild and not is_occ:
            continue
        if isinstance(c, u.SceneComponent):
            c.set_visibility(is_occ, False)
            c.set_hidden_in_game(not is_occ, False)


def spawn_posed(sk_mesh, anim_seq, anim_time, loc, actor_yaw_deg, helpers, prop_sm=None, prop_rel=None):
    # Note: AWitchHutResearcher has BodyMesh relative yaw=-90 so Actor yaw=Y faces +X_actor = (cosY, sinY).
    # Raw SkeletalMeshActor faces +Y at yaw=0, so matching AWitchHutResearcher yaw=Y requires SkeletalMeshActor yaw = Y - 90!
    a = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, loc)
    a.set_actor_rotation(u.Rotator(roll=0.0, pitch=0.0, yaw=actor_yaw_deg - 90.0), False)
    smc = a.skeletal_mesh_component
    smc.set_forced_lod(1)
    if hasattr(smc, "set_update_animation_in_editor"):
        smc.set_update_animation_in_editor(True)
    smc.visibility_based_anim_tick_option = u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES
    smc.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
    ad = smc.get_editor_property("animation_data")
    ad.set_editor_property("anim_to_play", anim_seq)
    ad.set_editor_property("saved_position", float(anim_time))
    ad.set_editor_property("saved_playing", False)
    ad.set_editor_property("saved_looping", True)
    smc.set_editor_property("animation_data", ad)
    smc.set_skeletal_mesh_asset(sk_mesh)
    smc.override_animation_data(anim_seq, is_looping=True, is_playing=False, position=float(anim_time), play_rate=1.0)
    helpers.append(a)

    if prop_sm and prop_rel:
        # Spawn a matching StaticMeshActor at exact hand_r socket world transform!
        hand_tf = smc.get_socket_transform("hand_r", u.RelativeTransformSpace.RTS_WORLD)
        rel_loc, rel_rot, rel_sc = prop_rel
        rel_tf = u.Transform(u.Vector(*rel_loc), u.Rotator(pitch=rel_rot[0], yaw=rel_rot[1], roll=rel_rot[2]), u.Vector(*rel_sc))
        w_tf = rel_tf * hand_tf
        pa = actors_sub.spawn_actor_from_class(u.StaticMeshActor, w_tf.translation)
        pa.set_actor_rotation(w_tf.rotation.rotator(), False)
        pa.set_actor_scale3d(w_tf.scale3d)
        pa.static_mesh_component.set_static_mesh(prop_sm)
        helpers.append(pa)
    return a


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    gz_cm = build_gz()

    sk_mesh = u.load_asset(MESH_PATH)
    a_brew = u.load_asset(ANIM_BREW)
    a_sort = u.load_asset(ANIM_SORT)
    a_scroll = u.load_asset(ANIM_SCROLL)
    a_rack = u.load_asset(ANIM_RACK)
    sm_flask = u.load_asset(PROP_FLASK)
    sm_herb = u.load_asset(PROP_HERB)
    sm_scroll = u.load_asset(PROP_SCROLL)

    world = save_utils.load_map(VILLAGE_MAP)
    for cmd in ("r.Shadow.Virtual.Enable 0", "r.AntiAliasingMethod 1", "r.Nanite 0", "r.ForceLOD 0"):
        u.SystemLibrary.execute_console_command(world, cmd)

    all_actors = list(actors_sub.get_all_level_actors())
    wh_actor = next((a for a in all_actors if a.get_actor_label() == "WitchHut_Compound"), None)
    fp_actor = next((a for a in all_actors if a.get_actor_label() == "WitchHut_OutpostFootpath"), None)
    apply_occupied_state_in_memory(wh_actor)
    apply_occupied_state_in_memory(fp_actor)

    helpers = []
    for a in all_actors:
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-36.0, yaw=-148.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(2.6)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_intensity(1.2)

    sky_fill = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(HUT_CX_CM, HUT_CY_CM, 5000.0))
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(0.95)
    helpers.append(sky_fill)

    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(HUT_CX_CM, HUT_CY_CM + 500.0, gz_cm(HUT_CX_CM, HUT_CY_CM) + 150.0))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    helpers.append(cap)
    cc = cap.capture_component2d
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc.texture_target = rt

    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", -0.20)
    cc.set_editor_property("post_process_settings", pp)

    def shoot(name, eye, target, fov=44.0, exp_bias=-0.20):
        cc.fov_angle = fov
        cap.set_actor_location(eye, False, True)
        cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, target), False)
        pp.set_editor_property("auto_exposure_bias", exp_bias)
        cc.set_editor_property("post_process_settings", pp)
        cc.capture_scene()
        if hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, 6)
        else:
            for _ in range(10):
                cc.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), name + ".png")
        u.log(f"[FR-WORK-QA] Exported {name}.png")

    # Resolve exact WitchHut_Compound workstation anchor locations from live level!
    anchors = {}
    if wh_actor:
        for sc in list(wh_actor.get_components_by_class(u.SceneComponent)):
            for t in sc.component_tags:
                ts = str(t)
                if ts.startswith("WitchHut.Researcher"):
                    anchors[ts] = (sc.get_world_location(), float(sc.get_world_rotation().yaw))
    u.log(f"[FR-WORK-QA] Found anchors: {list(anchors.keys())}")

    def pt_ground(dx, dy, extra_z=0.0):
        wx, wy = HUT_CX_CM + dx, HUT_CY_CM + dy
        return u.Vector(wx, wy, gz_cm(wx, wy) + extra_z)

    # Exact coordinates from newly installed WitchHut_Compound R3 anchors:
    caul_loc, caul_yaw = anchors.get("WitchHut.ResearcherCauldron", (pt_ground(181.0, 298.0), -35.0))
    spec_loc, spec_yaw = anchors.get("WitchHut.ResearcherSpecimenTable", (pt_ground(-281.0, 213.0, 62.0), 88.0))
    desk_loc, desk_yaw = anchors.get("WitchHut.ResearcherInteriorDesk", (pt_ground(42.0, -346.0, 28.0), -10.0))
    rack_loc, rack_yaw = anchors.get("WitchHut.ResearcherHerbRack", (pt_ground(-177.0, 533.0), 120.0))

    try:
        # 1. BrewCauldron (pouring/swirling AlchemyFlask at simmering amber cauldron, t=1.85s mid-pour!)
        a1 = spawn_posed(sk_mesh, a_brew, 1.85, caul_loc, caul_yaw, helpers,
                         sm_flask, ((-8.2, 3.6, -5.5), (0.0, 0.0, 0.0), (0.85, 0.85, 0.85)))
        if hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [a1], SCRATCH_PKG, u.Vector(caul_loc.x, caul_loc.y + 180.0, caul_loc.z + 150.0), 64)
            if lib.does_asset_exist(SCRATCH_PKG):
                lib.delete_asset(SCRATCH_PKG)
        shoot("01_work_brew_cauldron", u.Vector(caul_loc.x + 85.0, caul_loc.y + 195.0, caul_loc.z + 135.0),
              u.Vector(caul_loc.x + 32.0, caul_loc.y - 20.0, caul_loc.z + 98.0), 46.0, -0.20)

        # 2. SortSpecimens (holding HerbBundle at OccSpecimenTable on renovated dais, >= 50 cm clear of OccStool!)
        spawn_posed(sk_mesh, a_sort, 2.0, spec_loc, spec_yaw, helpers,
                    sm_herb, ((-8.2, 3.8, 9.5), (0.0, 0.0, 0.0), (0.52, 0.52, 0.52)))
        shoot("02_work_sort_specimens", u.Vector(spec_loc.x - 165.0, spec_loc.y + 165.0, spec_loc.z + 135.0),
              u.Vector(spec_loc.x + 5.0, spec_loc.y + 35.0, spec_loc.z + 96.0), 46.0, -0.20)

        # 3. StudyScroll (at Interior Apothecary Desk with warm fill light & SM_WHQ_medieval_scrolls in hand!)
        desk_fill = actors_sub.spawn_actor_from_class(u.PointLight, u.Vector(desk_loc.x - 50.0, desk_loc.y + 60.0, desk_loc.z + 170.0))
        desk_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
        desk_fill.light_component.set_intensity(14.0)
        desk_fill.light_component.set_attenuation_radius(600.0)
        helpers.append(desk_fill)
        spawn_posed(sk_mesh, a_scroll, 0.9, desk_loc, desk_yaw, helpers,
                    sm_scroll, ((-6.2, 3.8, 0.5), (82.0, 0.0, 0.0), (0.78, 0.78, 0.78)))
        shoot("03_work_study_scroll", u.Vector(desk_loc.x - 65.0, desk_loc.y + 135.0, desk_loc.z + 135.0),
              u.Vector(desk_loc.x + 25.0, desk_loc.y - 6.0, desk_loc.z + 105.0), 48.0, 0.25)

        # 4. CheckHerbRack (reaching gracefully up toward hanging herbs at OccDryingStand on flat N meadow lawn!)
        spawn_posed(sk_mesh, a_rack, 1.1, rack_loc, rack_yaw, helpers, None, None)
        shoot("04_work_check_herb_rack", u.Vector(rack_loc.x + 175.0, rack_loc.y - 135.0, rack_loc.z + 122.0),
              u.Vector(rack_loc.x - 15.0, rack_loc.y + 30.0, rack_loc.z + 100.0), 48.0, -0.20)
    finally:
        for h in reversed(helpers):
            if u.SystemLibrary.is_valid(h):
                actors_sub.destroy_actor(h)
        if lib.does_asset_exist(SCRATCH_PKG):
            lib.delete_asset(SCRATCH_PKG)
    u.log("FEMALE_RESEARCHER_WORK_QA_DONE")


if __name__ == "__main__":
    main()
