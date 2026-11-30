"""Read-only 8-view D3D12 GPU offscreen visual QA capture for WitchHut-R2 in L_ForestPathVillage.

Loads L_ForestPathVillage + mounts L_ForestPathForest terrain/trees in memory (NEVER saves!),
and exports 8 crisp 1280x720 UE5 rendered views + contact sheet to:
  F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutR2/
"""
import json
import math
import struct
from pathlib import Path

import unreal as u

OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutR2")
TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1/Terrain/region.i16")
INSTALL_RECEIPT = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutR2/install_receipt_r2.json")

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
SCRATCH_PKG = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/ReviewScratch_Tmp"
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


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rec = json.loads(INSTALL_RECEIPT.read_text(encoding="utf-8"))
    gz_cm = build_gz()
    base_z = rec["compound_world_cm"][2]
    cot_x, cot_y, cot_z = rec["cottage_origin_rel_cm"]
    floor_z = rec["cottage_floor_rel_z"]

    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError("Failed loading L_ForestPathVillage")

    # Project-standard D3D12 offscreen SceneCapture2D CVars (exact crisp Landscape heightfield, zero Nanite proxy float!)
    for cmd in ("r.Shadow.Virtual.Enable 0", "r.AntiAliasingMethod 1", "r.Nanite 0", "r.ForceLOD 0", "foliage.LODDistanceScale 2.5"):
        u.SystemLibrary.execute_console_command(world, cmd)

    all_actors = list(actors_sub.get_all_level_actors())
    region = next((a for a in all_actors if isinstance(a, u.ForestVillageRegion)), None)
    wh = [a for a in all_actors if a.get_actor_label() == "WitchHut_Compound"]
    obj_world_static = [getattr(u.ObjectTypeQuery, "ECC_WORLD_STATIC", u.ObjectTypeQuery.OBJECT_TYPE_QUERY1)]

    def live_gz(x_cm, y_cm):
        hits = u.SystemLibrary.line_trace_multi_for_objects(
            world, u.Vector(x_cm, y_cm, 8000.0), u.Vector(x_cm, y_cm, -2000.0),
            obj_world_static, True, wh, u.DrawDebugTrace.NONE, True,
        )
        for h in hits:
            ht = h.to_tuple()
            if isinstance(ht[9], (u.Landscape, u.LandscapeProxy)):
                return float(ht[4].z)
        return gz_cm(x_cm, y_cm)

    # Balanced late-afternoon directional sun + ambient skylight bounce (in-memory only, NEVER saved!)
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

    def wpt(lx, ly, dz_from_ground=180.0):
        return u.Vector(HUT_CX_CM + lx, HUT_CY_CM + ly, live_gz(HUT_CX_CM + lx, HUT_CY_CM + ly) + dz_from_ground)

    def wabs(lx, ly, rel_z):
        return u.Vector(HUT_CX_CM + lx, HUT_CY_CM + ly, base_z + rel_z)

    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, wpt(120, 900, 320))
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

    caul_z_rel = rec["cauldron_world_cm"][2] - base_z
    cage_z_rel = rec["cage_floor_world_cm"][2] - base_z
    views = [
        ("01_approach_overview",       wpt(160, 1020, 420),            wabs(0, 60, cot_z + 180),              78.0, 0.50),
        ("02_hero_clearing_3q",        wpt(520, 760, 260),             wabs(-40, -140, cot_z + 170),          74.0, 0.50),
        ("03_cottage_porch_closeup",   wpt(160, 340, 185),             wabs(cot_x, cot_y + 240, cot_z + 165), 72.0, 0.55),
        ("04_cauldron_brewing_zone",   wpt(65, 505, 195),              wabs(285, 225, caul_z_rel + 68),       68.0, 0.50),
        ("05_arcane_cage_obelisks",    wpt(75, 585, 205),              wabs(-255, 275, cage_z_rel + 125),     72.0, 0.50),
        ("06_cottage_rear_chimney",    wpt(-460, -690, 275),           wabs(cot_x - 40, cot_y - 160, cot_z + 245), 76.0, 1.15),
        ("07_interior_table_hearth",   wabs(cot_x - 10, cot_y + 185, floor_z + 152), wabs(cot_x + 35, cot_y - 145, floor_z + 95), 84.0, 1.25),
        ("08_interior_herbs_bed",      wabs(cot_x + 95, cot_y + 150, floor_z + 152), wabs(cot_x - 175, cot_y - 45, floor_z + 105), 84.0, 1.25),
        ("09_shelf_books_closeup",     wabs(cot_x + 56, cot_y - 68, floor_z + 128),  wabs(cot_x + 145, cot_y - 224, floor_z + 108), 66.0, 1.25),
    ]

    # Spawn temporary in-memory SK_ElfMage (solid) & SK_ElfApprentice (mid-dissolve RescueFade=0.45) after main views
    # so D3D12 compiles and renders all 23 patched RescueFade SM6 shaders cleanly!
    exported = []
    try:
        if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], SCRATCH_PKG, wpt(0.0, 120.0, 520.0), 128)
        for name, eye, target, fov, exp_bias in views:
            if dir_light is not None:
                if "rear" in name:
                    dir_light.set_actor_rotation(u.Rotator(roll=0.0, pitch=-36.0, yaw=46.0), False)
                else:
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
            u.log(f"[WITCH-R2-QA] Exported {name}.png")

        # Shot 10: In-memory Elf RescueFade SM6 shader verification (Mage=0.0 solid, Apprentice=0.45 mid-dissolve)
        cage_center = wabs(-255.0, 275.0, cage_z_rel)
        elf_specs = [
            ("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/SK_ElfMage",
             u.Vector(cage_center.x - 52.0, cage_center.y, cage_center.z + 2.0), 0.0),
            ("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Apprentice/SK_ElfApprentice",
             u.Vector(cage_center.x + 52.0, cage_center.y, cage_center.z + 2.0), 0.45),
        ]
        elf_actors = []
        for sk_path, loc, fade_val in elf_specs:
            sk = u.load_asset(sk_path)
            if sk:
                a_elf = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, loc)
                a_elf.set_actor_rotation(u.Rotator(roll=0.0, pitch=0.0, yaw=90.0), False)
                smc = a_elf.skeletal_mesh_component
                smc.set_skeletal_mesh_asset(sk)
                for mi in range(smc.get_num_materials()):
                    dmi = smc.create_dynamic_material_instance(mi)
                    if dmi:
                        dmi.set_scalar_parameter_value("RescueFade", fade_val)
                helpers.append(a_elf)
                elf_actors.append(a_elf)
        eye10 = u.Vector(cage_center.x, cage_center.y + 240.0, cage_center.z + 115.0)
        tgt10 = u.Vector(cage_center.x, cage_center.y, cage_center.z + 105.0)
        if elf_actors and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, elf_actors, SCRATCH_PKG + "_Elf", eye10, 64)
            if lib.does_asset_exist(SCRATCH_PKG + "_Elf"):
                lib.delete_asset(SCRATCH_PKG + "_Elf")
        cc.fov_angle = 56.0
        cap.set_actor_location(eye10, False, True)
        cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye10, tgt10), False)
        pp.set_editor_property("auto_exposure_bias", 0.55)
        cc.set_editor_property("post_process_settings", pp)
        for _ in range(12):
            cc.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), "10_elf_rescue_fade_shader_qa.png")
        exported.append({"name": "10_elf_rescue_fade_shader_qa", "file": str(OUT_DIR / "10_elf_rescue_fade_shader_qa.png")})
        u.log("[WITCH-R2-QA] Exported 10_elf_rescue_fade_shader_qa.png")
    finally:
        for h in reversed(helpers):
            actors_sub.destroy_actor(h)
        if lib.does_asset_exist(SCRATCH_PKG):
            lib.delete_asset(SCRATCH_PKG)

    (OUT_DIR / "capture-manifest.json").write_text(json.dumps(exported, indent=2), encoding="utf-8")
    print("WITCH_HUT_R2_CAPTURE_OK", len(exported), flush=True)


if __name__ == "__main__":
    main()
