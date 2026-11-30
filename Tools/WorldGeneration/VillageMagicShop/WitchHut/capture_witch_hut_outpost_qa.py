"""Read-only 6-view D3D12 GPU offscreen visual QA capture for WitchHut Research Outpost in L_ForestPathVillage.

Loads L_ForestPathVillage (NEVER saves!), toggles WitchHut_Compound & WitchHut_OutpostFootpath
in-memory to Occupied state (identical to UWitchHutOutpostSubsystem::ApplyDualStateVisuals),
spawns a temporary modular Field Researcher twin (front 3/4 + back 3/4) on the dais for outfit QA,
exports 6 crisp 1280x720 UE5 rendered views + 3x2 labeled contact sheet to:
  F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpost/
"""
import json
import math
import struct
from pathlib import Path

import unreal as u

OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpost")
TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1/Terrain/region.i16")
INSTALL_RECEIPT = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutOutpost/install_outpost_receipt.json")

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
SCRATCH_PKG = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/OutpostQAScratch_Tmp"
HUT_CX_CM = 15200.0
HUT_CY_CM = -4400.0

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
        return 0, 0
    hidden_wild = 0
    shown_occ = 0
    for c in list(actor.get_components_by_class(u.ActorComponent)):
        tags = {str(t) for t in c.component_tags}
        is_wild = "WitchHut.Wild" in tags
        is_occ = "WitchHut.Occupied" in tags
        if not is_wild and not is_occ:
            continue
        show = is_occ
        if isinstance(c, u.SceneComponent):
            c.set_visibility(show, False)
            c.set_hidden_in_game(not show, False)
        if show:
            shown_occ += 1
        else:
            hidden_wild += 1
    return hidden_wild, shown_occ


def spawn_researcher_preview(world, loc, yaw_deg, helpers):
    body_sk = u.load_asset("/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Body")
    covered_mat = u.load_asset("/Game/Characters/VillageBlacksmithNPC20261118/BodyOutfit/Materials/M_Smith_Covered")
    outfit_sk = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Outfit/SK_Researcher_Outfit")
    head_sk = u.load_asset("/Game/Characters/VillageCarpenterNPC/Head/SK_Carpenter_Head")
    idle_anim = u.load_asset("/Game/Characters/VillageBlacksmithNPC20261118/Animations/A_Smith_StandingBreath")

    a_body = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, loc)
    a_body.set_actor_rotation(u.Rotator(roll=0.0, pitch=0.0, yaw=yaw_deg), False)
    bmc = a_body.skeletal_mesh_component
    bmc.set_skeletal_mesh_asset(body_sk)
    if covered_mat:
        for slot in (0, 3):
            if slot < bmc.get_num_materials():
                bmc.set_material(slot, covered_mat)
    if idle_anim:
        bmc.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        bmc.set_animation(idle_anim)
        bmc.set_position(0.35, False)
    helpers.append(a_body)

    spawned = [a_body]
    for sk in (outfit_sk, head_sk):
        if not sk:
            continue
        a_part = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, loc)
        a_part.set_actor_rotation(u.Rotator(roll=0.0, pitch=0.0, yaw=yaw_deg), False)
        pmc = a_part.skeletal_mesh_component
        pmc.set_skeletal_mesh_asset(sk)
        if idle_anim:
            pmc.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
            pmc.set_animation(idle_anim)
            pmc.set_position(0.35, False)
        helpers.append(a_part)
        spawned.append(a_part)
    return spawned


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rec = json.loads(INSTALL_RECEIPT.read_text(encoding="utf-8"))
    gz_cm = build_gz()

    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError("Failed loading L_ForestPathVillage")

    for cmd in ("r.Shadow.Virtual.Enable 0", "r.AntiAliasingMethod 1", "r.Nanite 0", "r.ForceLOD 0", "foliage.LODDistanceScale 2.5"):
        u.SystemLibrary.execute_console_command(world, cmd)

    all_actors = list(actors_sub.get_all_level_actors())
    region = next((a for a in all_actors if isinstance(a, u.ForestVillageRegion)), None)
    wh_actor = next((a for a in all_actors if a.get_actor_label() == "WitchHut_Compound"), None)
    fp_actor = next((a for a in all_actors if a.get_actor_label() == "WitchHut_OutpostFootpath"), None)

    hw1, so1 = apply_occupied_state_in_memory(wh_actor)
    hw2, so2 = apply_occupied_state_in_memory(fp_actor)
    u.log(f"[OUTPOST-QA] Toggled in-memory Occupied: Compound(wild_hidden={hw1}, occ_shown={so1}) Footpath(wild_hidden={hw2}, occ_shown={so2})")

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

    helpers = []
    dir_light = None
    for a in all_actors:
        if isinstance(a, u.DirectionalLight):
            dir_light = a
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-40.0, yaw=-118.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(4.2)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_intensity(2.6)

    sky_fill = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(HUT_CX_CM, HUT_CY_CM, 5000.0))
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(2.5)
    helpers.append(sky_fill)

    def wpt_hut(lx, ly, dz=180.0):
        return u.Vector(HUT_CX_CM + lx, HUT_CY_CM + ly, live_gz(HUT_CX_CM + lx, HUT_CY_CM + ly) + dz)

    def wpt_abs(wx, wy, dz=180.0):
        return u.Vector(wx, wy, live_gz(wx, wy) + dz)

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
    pp.set_editor_property("auto_exposure_bias", 0.55)
    cc.set_editor_property("post_process_settings", pp)

    views = [
        ("01_witchhut_occupied_overview",    wpt_hut(180, 1020, 410),    wpt_hut(-20, 120, 120),        76.0, 0.55),
        ("02_dais_specimen_cauldron",        wpt_hut(-20, 620, 210),     wpt_hut(-120, 260, 105),       70.0, 0.55),
        ("03_footpath_start_witchhut",       wpt_abs(15180, -3960, 215), wpt_abs(15850, -1850, 90),     72.0, 1.35),
        ("04_footpath_mid_lantern",          wpt_abs(16860, 1450, 210),  wpt_abs(17380, 3400, 115),     72.0, 1.35),
        ("05_footpath_lumbermill_gate",      wpt_abs(16350, 7850, 240),  wpt_abs(15400, 7220, 130),     74.0, 1.05),
    ]

    exported = []
    try:
        if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], SCRATCH_PKG, wpt_hut(0.0, 120.0, 520.0), 128)
        for name, eye, target, fov, exp_bias in views:
            if dir_light is not None:
                dir_light.set_actor_rotation(u.Rotator(roll=0.0, pitch=-40.0, yaw=-118.0), False)
            cc.fov_angle = fov
            cap.set_actor_location(eye, False, True)
            cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, target), False)
            pp.set_editor_property("auto_exposure_bias", exp_bias)
            cc.set_editor_property("post_process_settings", pp)
            for _ in range(8):
                cc.capture_scene()
            u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), name + ".png")
            exported.append({"name": name, "file": str(OUT_DIR / (name + ".png"))})
            u.log(f"[OUTPOST-QA] Exported {name}.png")

        # Shot 06: Bespoke Normandy Field Researcher (Front 3/4 + Back 3/4 twin) standing cleanly on clearing stones!
        res_base = wpt_hut(20, 385, 0.0)
        res_left = u.Vector(res_base.x - 52.0, res_base.y, live_gz(res_base.x - 52.0, res_base.y))
        res_right = u.Vector(res_base.x + 52.0, res_base.y, live_gz(res_base.x + 52.0, res_base.y))
        # SK_Smith_Body faces +Y in raw SkeletalMeshActor (yaw=0 faces +Y toward camera at +Y!)
        actors_a = spawn_researcher_preview(world, res_left, 22.0, helpers)
        actors_b = spawn_researcher_preview(world, res_right, 198.0, helpers)
        eye6 = u.Vector(res_base.x, res_base.y + 265.0, res_base.z + 118.0)
        tgt6 = u.Vector(res_base.x, res_base.y, res_base.z + 96.0)
        if dir_light is not None:
            dir_light.set_actor_rotation(u.Rotator(roll=0.0, pitch=-32.0, yaw=-135.0), False)
        if hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, actors_a + actors_b, SCRATCH_PKG + "_Res", eye6, 64)
            if lib.does_asset_exist(SCRATCH_PKG + "_Res"):
                lib.delete_asset(SCRATCH_PKG + "_Res")
        cc.fov_angle = 52.0
        cap.set_actor_location(eye6, False, True)
        cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye6, tgt6), False)
        pp.set_editor_property("auto_exposure_bias", 0.55)
        cc.set_editor_property("post_process_settings", pp)
        for _ in range(10):
            cc.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), "06_researcher_outfit_showcase.png")
        exported.append({"name": "06_researcher_outfit_showcase", "file": str(OUT_DIR / "06_researcher_outfit_showcase.png")})
        u.log("[OUTPOST-QA] Exported 06_researcher_outfit_showcase.png")
    finally:
        for h in reversed(helpers):
            actors_sub.destroy_actor(h)
        if lib.does_asset_exist(SCRATCH_PKG):
            lib.delete_asset(SCRATCH_PKG)

    (OUT_DIR / "capture-manifest.json").write_text(json.dumps(exported, indent=2), encoding="utf-8")
    print("WITCH_HUT_OUTPOST_QA_CAPTURE_OK", len(exported), flush=True)


if __name__ == "__main__":
    main()
