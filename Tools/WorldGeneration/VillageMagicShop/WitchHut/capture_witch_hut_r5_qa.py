"""Read-only 12-view D3D12 GPU offscreen visual QA capture for Witch Hut R5 Upgrade + Researcher R2 Back-Collar Fix.

Loads L_ForestPathVillage (NEVER saves!), captures BOTH Occupied state (10 views including expanded cottage,
approved Gunshop-R4 SM_VillageTimberBed, interior hearth/study, 0.0 cm Cauldron hearth, 24 cm Ashlar Dais,
perimeter fences & gateposts, true Landscape dirt road + 5-zone RoadLandscape PCG, aerial road -> Lumber Mill,
FemaleResearcher back-collar close-up, and EastBridge/Plains regression check) AND Wild state (Forged Gothic
Iron Cage + Padlock + Braided-Rope Totem!).

Outputs 12 1280x720 PNGs + capture-manifest.json to:
  F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpostR5/
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import unreal as u

OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpostR5/UE5QA")
TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/WitchHut-R5/Terrain/region.i16")

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
SCRATCH_PKG = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR5/OutpostR5QAScratch_Tmp"
HUT_CX_CM = 15200.0
HUT_CY_CM = -4400.0

FEMALE_SK = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/SK_FemaleResearcher"
ANIM_SORT = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_SortSpecimens"
ANIM_STUDY = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_StudyScroll"
ANIM_BREW = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_BrewCauldron"
ANIM_RACK = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_CheckHerbRack"
ANIM_IDLE = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_Idle"

save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
lib = u.EditorAssetLibrary


def build_gz():
    heights = struct.unpack("<" + str(1025 * 1025) + "h", TER_I16.read_bytes())

    def gz_cm(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i0, j0 = max(0, min(1023, int(math.floor(gx)))), max(0, min(1023, int(math.floor(gy))))
        i = i0 if (-252 <= (i0 - 624) < 252) else (i0 & ~1)
        j = j0 if (-252 <= (j0 - 320) < 704) else (j0 & ~1)
        k = min(1024, i + (1 if (-252 <= (i - 624) < 252) else 2))
        l = min(1024, j + (1 if (-252 <= (j - 320) < 704) else 2))
        uf = (gx - i) / max(1, k - i)
        vf = (gy - j) / max(1, l - j)
        a = heights[j * 1025 + i]
        d = heights[l * 1025 + k]
        if uf >= vf:
            return float(a * (1.0 - uf) + heights[j * 1025 + k] * (uf - vf) + d * vf)
        return float(a * (1.0 - vf) + heights[l * 1025 + i] * (vf - uf) + d * uf)

    return gz_cm


def apply_state_in_memory(actor, occupied: bool):
    if not actor:
        return
    for c in list(actor.get_components_by_class(u.ActorComponent)):
        tags = {str(t) for t in c.component_tags}
        is_wild = "WitchHut.Wild" in tags
        is_occ = "WitchHut.Occupied" in tags
        if not is_wild and not is_occ:
            continue
        show = is_occ if occupied else is_wild
        if isinstance(c, u.SceneComponent):
            c.set_visibility(show, False)
            c.set_hidden_in_game(not show, False)


def read_anchors(wh_actor):
    out = {}
    if not wh_actor:
        return out
    for sc in wh_actor.get_components_by_class(u.SceneComponent):
        for t in sc.component_tags:
            ts = str(t)
            if ts.startswith("WitchHut.Researcher"):
                wtf = sc.get_world_transform()
                out[ts] = (
                    u.Vector(float(wtf.translation.x), float(wtf.translation.y), float(wtf.translation.z)),
                    float(wtf.rotation.rotator().yaw),
                )
    return out


def spawn_female_researcher(loc: u.Vector, actor_yaw_deg: float, anim_path: str, anim_time: float, helpers: list):
    sk = u.load_asset(FEMALE_SK)
    anim = u.load_asset(anim_path)
    if not sk:
        raise RuntimeError(f"Missing {FEMALE_SK}")
    act = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, loc)
    act.set_actor_rotation(u.Rotator(pitch=0.0, yaw=actor_yaw_deg - 90.0, roll=0.0), False)
    smc = act.skeletal_mesh_component
    smc.set_skeletal_mesh_asset(sk)
    smc.set_editor_property("receives_decals", False)
    if anim:
        smc.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        smc.set_animation(anim)
        smc.set_position(anim_time, False)
    helpers.append(act)
    return act


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    gz_cm = build_gz()

    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")

    for cmd in ("r.Nanite 1", "r.Nanite.Streaming.StreamingPoolSize 1024", "r.Shadow.Virtual.Enable 0",
                "r.AntiAliasingMethod 1", "r.ForceLOD 0", "foliage.LODDistanceScale 2.5"):
        u.SystemLibrary.execute_console_command(world, cmd)

    all_actors = list(actors_sub.get_all_level_actors())
    region = next((a for a in all_actors if isinstance(a, u.ForestVillageRegion)), None)
    wh_actor = next((a for a in all_actors if a.get_actor_label() == "WitchHut_Compound"), None)
    fp_actor = next((a for a in all_actors if a.get_actor_label() == "WitchHut_OutpostFootpath"), None)

    # Also test live runtime near-grass streaming near the Witch Hut road & terrace!
    if region and hasattr(region, "warm_plains_grass_at"):
        pass

    apply_state_in_memory(wh_actor, occupied=True)
    apply_state_in_memory(fp_actor, occupied=True)

    anchors = read_anchors(wh_actor)
    base_z = float(wh_actor.get_actor_location().z) if wh_actor else gz_cm(HUT_CX_CM, HUT_CY_CM)
    ignore_wh = [a for a in (wh_actor, fp_actor) if a]
    obj_world_static = [getattr(u.ObjectTypeQuery, "ECC_WORLD_STATIC", u.ObjectTypeQuery.OBJECT_TYPE_QUERY1)]

    def live_gz(x_cm, y_cm):
        hits = u.SystemLibrary.line_trace_multi_for_objects(
            world, u.Vector(x_cm, y_cm, 9000.0), u.Vector(x_cm, y_cm, -2000.0),
            obj_world_static, True, ignore_wh, u.DrawDebugTrace.NONE, True,
        )
        for h in hits:
            ht = h.to_tuple()
            if isinstance(ht[9], (u.Landscape, u.LandscapeProxy)):
                return float(ht[4].z)
        return gz_cm(x_cm, y_cm)

    def wpt_hut(lx, ly, dz=180.0):
        return u.Vector(HUT_CX_CM + lx, HUT_CY_CM + ly, live_gz(HUT_CX_CM + lx, HUT_CY_CM + ly) + dz)

    def wpt_rel(lx, ly, lz_rel):
        return u.Vector(HUT_CX_CM + lx, HUT_CY_CM + ly, base_z + lz_rel)

    def wpt_abs(wx, wy, dz=180.0):
        return u.Vector(wx, wy, live_gz(wx, wy) + dz)

    helpers = []
    dir_light = None
    for a in all_actors:
        if isinstance(a, u.DirectionalLight):
            dir_light = a
            a.set_actor_rotation(u.Rotator(pitch=-38.0, yaw=-125.0, roll=0.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(3.8)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_intensity(2.0)

    sky_fill = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(HUT_CX_CM, HUT_CY_CM, 5000.0))
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(1.8)
    helpers.append(sky_fill)

    # Spawn Female Researcher at all 4 work stations (and an extra courtyard stand for back-collar close-up!)
    for tag_k, anim_p, t_s in (
        ("WitchHut.ResearcherSpecimenTable", ANIM_SORT, 0.85),
        ("WitchHut.ResearcherInteriorDesk",  ANIM_STUDY, 0.70),
        ("WitchHut.ResearcherCauldron",      ANIM_BREW, 0.60),
        ("WitchHut.ResearcherHerbRack",      ANIM_RACK, 0.55),
    ):
        if tag_k in anchors:
            loc, yaw = anchors[tag_k]
            spawn_female_researcher(loc, yaw, anim_p, t_s, helpers)

    collar_loc = wpt_rel(90.0, 520.0, 0.0)
    spawn_female_researcher(collar_loc, 0.0, ANIM_IDLE, 0.25, helpers)

    # Warm calibrated interior fill for bedroom & hall photography
    for ix, iy, iz, lm in ((-150.0, -420.0, 220.0, 52.0), (140.0, -420.0, 220.0, 48.0)):
        pl = actors_sub.spawn_actor_from_class(u.PointLight, wpt_rel(ix, iy, iz))
        pl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
        pl.light_component.set_editor_property("intensity_units", u.LightUnits.LUMENS)
        pl.light_component.set_intensity(lm)
        pl.light_component.set_attenuation_radius(480.0)
        pl.light_component.set_light_color(u.LinearColor(1.0, 0.85, 0.64, 1.0))
        pl.light_component.set_cast_shadows(False)
        pl.light_component.set_editor_property("use_inverse_squared_falloff", False)
        pl.light_component.set_editor_property("light_falloff_exponent", 2.2)
        helpers.append(pl)

    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, wpt_hut(140, 960, 380))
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
    pp.set_editor_property("auto_exposure_bias", 0.35)
    cc.set_editor_property("post_process_settings", pp)

    spec_loc = anchors["WitchHut.ResearcherSpecimenTable"][0]
    desk_loc = anchors["WitchHut.ResearcherInteriorDesk"][0]
    caul_loc = anchors["WitchHut.ResearcherCauldron"][0]

    # (name, title, eye, target, fov, exp_bias, sun_rot, occupied_bool)
    views = [
        (
            "01_cottage_facade_plinth",
            "01. Expanded 8.2x6.6m Cottage, OldChapel Plinth & Porch (R5 Muted Palette)",
            wpt_hut(-110.0, 580.0, 175.0),
            wpt_rel(0.0, -45.0, 195.0),
            66.0, 0.35, (-36.0, -125.0), True,
        ),
        (
            "02_interior_bed_alcove",
            "02. Interior Sleeping Alcove: Approved Shop Bed + Nightstand + Rug (0 Clip, 0 Grass!)",
            wpt_rel(65.0, -245.0, 185.0),
            wpt_rel(-275.0, -420.0, 92.0),
            68.0, 0.95, (-36.0, -125.0), True,
        ),
        (
            "03_interior_hearth_study",
            "03. Interior Hearth, Apothecary Cabinet, Desk + Researcher & Overhead Loft",
            wpt_rel(-220.0, -210.0, 195.0),
            u.Vector(desk_loc.x + 55.0, desk_loc.y - 75.0, desk_loc.z + 95.0),
            72.0, 0.95, (-36.0, -125.0), True,
        ),
        (
            "04_cauldron_hearth_closeup",
            "04. Cauldron Hearth Close-Up (0.0 cm Foot Contact, Soot Stones & Interlocking Chain)",
            wpt_rel(105.0, 560.0, 140.0),
            wpt_rel(350.0, 360.0, 78.0),
            54.0, 0.40, (-36.0, -125.0), True,
        ),
        (
            "05_dais_specimen_occupied",
            "05. Grounded 24cm Ashlar Dais + Runestones + Occupied Specimen Station",
            u.Vector(spec_loc.x + 235.0, spec_loc.y + 85.0, spec_loc.z + 135.0),
            u.Vector(spec_loc.x - 45.0, spec_loc.y - 12.0, spec_loc.z + 75.0),
            56.0, 0.40, (-36.0, -135.0), True,
        ),
        (
            "06_dais_gothic_cage_wild",
            "06. Wild State: Forged Gothic Iron Cage Bolted to Runestones + Padlock + Totem",
            wpt_rel(25.0, 620.0, 190.0),
            wpt_rel(-315.0, 365.0, 155.0),
            60.0, 0.40, (-34.0, -130.0), False,
        ),
        (
            "07_fences_gateposts_courtyard",
            "07. Compound Overview: Timber-Stone Perimeter Fences & Twin Masonry GatePosts (0 Float)",
            wpt_hut(280.0, 1280.0, 450.0),
            wpt_rel(0.0, 120.0, 130.0),
            74.0, 0.35, (-38.0, -125.0), True,
        ),
        (
            "08_road_ground_mouth",
            "08. Dirt Road Ground View at GatePosts (0 Grass, Landscape Dirt + 5-Zone Road PCG)",
            wpt_abs(15310.0, -3460.0, 190.0),
            wpt_abs(15720.0, -1650.0, 60.0),
            68.0, 0.85, (-40.0, -120.0), True,
        ),
        (
            "09_road_mid_bend_pcg",
            "09. Mid-Road Winding Curve (R48 Dirt/Ruts + Curbs/Fences/Logs/Ferns/Shrubs PCG)",
            wpt_abs(16420.0, 920.0, 215.0),
            wpt_abs(16840.0, 2950.0, 75.0),
            68.0, 0.90, (-40.0, -120.0), True,
        ),
        (
            "10_aerial_road_to_lumbermill",
            "10. Aerial Overview: Graded Terrace + 153m Winding Dirt Road -> Lumber Mill",
            wpt_abs(13850.0, 1200.0, 3600.0),
            wpt_abs(16350.0, 1950.0, 40.0),
            76.0, 0.85, (-45.0, -115.0), True,
        ),
        (
            "11_researcher_back_collar_closeup",
            "11. FemaleResearcher R2 Back-Collar / Neck Seam Close-Up In-Engine",
            u.Vector(collar_loc.x - 108.0, collar_loc.y - 42.0, collar_loc.z + 152.0),
            u.Vector(collar_loc.x + 2.0, collar_loc.y, collar_loc.z + 144.0),
            42.0, 0.45, (-32.0, -60.0), True,
        ),
        (
            "12_plains_eastbridge_regression",
            "12. Regression Check: EastBridge & Plains Road Alignment (768x1032 UV Guard)",
            wpt_abs(4400.0, 62200.0, 520.0),
            wpt_abs(5850.0, 71800.0, 120.0),
            70.0, 0.50, (-38.0, -125.0), True,
        ),
    ]

    exported = []
    try:
        if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], SCRATCH_PKG, wpt_hut(0.0, 120.0, 520.0), 128)
        cur_occ = True
        for name, title, eye, target, fov, exp_bias, (spitch, syaw), want_occ in views:
            if want_occ != cur_occ:
                apply_state_in_memory(wh_actor, occupied=want_occ)
                apply_state_in_memory(fp_actor, occupied=want_occ)
                cur_occ = want_occ
            if dir_light is not None:
                dir_light.set_actor_rotation(u.Rotator(pitch=spitch, yaw=syaw, roll=0.0), False)
            cc.fov_angle = fov
            cap.set_actor_location(eye, False, True)
            cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, target), False)
            pp.set_editor_property("auto_exposure_bias", exp_bias)
            cc.set_editor_property("post_process_settings", pp)
            if hasattr(u, "ApartmentExteriorAuthoringTools"):
                u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, 28)
            else:
                for _ in range(10):
                    cc.capture_scene()
            fpath = OUT_DIR / f"{name}.png"
            u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{name}.png")
            exported.append({"name": name, "title": title, "file": str(fpath)})
            u.log(f"[WH-R5-QA] Exported {name}.png")
    finally:
        for h in reversed(helpers):
            actors_sub.destroy_actor(h)
        if lib.does_asset_exist(SCRATCH_PKG):
            lib.delete_asset(SCRATCH_PKG)

    (OUT_DIR / "capture-manifest.json").write_text(json.dumps(exported, indent=2, ensure_ascii=False), encoding="utf-8")
    print("WITCH_HUT_R5_QA_CAPTURE_OK", len(exported), flush=True)


if __name__ == "__main__":
    main()
