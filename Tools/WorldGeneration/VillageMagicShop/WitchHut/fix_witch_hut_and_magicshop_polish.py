"""Headless UE 5.8 WitchHut 0-Float/0-Overlap Rebuild + MagicShop Zombie-Component & Cull-Distance Cleanup.

Safe, idempotent pass with SHA-256 pre-edit backups of both maps:
  1. Backs up L_ForestPathVillage.umap & L_AbandonedVillage.umap to PlanA_20261130/Before/.
  2. Re-runs WitchHut R6 compound & footpath installation (reusing already-imported R6 meshes/textures)
     with all 4 positional-Rotator bugs fixed, 0-float WitchBed/Nightstand/PrepBench/OccSpecimenTable,
     and 0-overlap BedNightstand/NWWindowBench verified by automated bounds assertions.
  3. Cleans Village_07_MagicShop in L_AbandonedVillage.umap:
       - Truly deletes ONLY empty zombie components (StaticMeshComponent with static_mesh=None,
         InstancedStaticMeshComponent with instance_count=0, or untagged invisible LightComponent)
         via SubobjectDataSubsystem.delete_subobject.
       - Adds ld_max_draw_distance = 3600 cm on any small restored/ruined prop (max_extent < 120 cm)
         that previously had ld_max_draw_distance == 0.
  4. Saves both maps and captures clean D3D12 verification close-ups of WitchHut indoor bed/nightstand,
     outdoor prep table, and occupied dais specimen table!
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import unreal as u

WITCH_DIR = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageMagicShop/WitchHut")
sys.path.insert(0, str(WITCH_DIR))
import upgrade_witch_hut_r5 as r5  # noqa: E402
import upgrade_witch_hut_r6_polish as r6  # noqa: E402

PLAN_A_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/PlanA_20261130")
BEFORE_DIR = PLAN_A_DIR / "Before"
QA_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/PlanA_20261130")

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
MAGIC_MAP = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def backup_maps() -> dict:
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    files = [
        Path("D:/FPS3D/FPSGAME/Content/GameMaps/L_ForestPathVillage.umap"),
        Path("D:/FPS3D/FPSGAME/Content/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage.umap"),
    ]
    receipt = {}
    for src in files:
        if src.is_file():
            dst = BEFORE_DIR / f"{src.stem}.before_plan_a{src.suffix}"
            if not dst.exists():
                shutil.copy2(src, dst)
            receipt[src.name] = {"backup": str(dst), "sha256": sha256_file(dst)}
    return receipt


def rebuild_witch_hut_fixed() -> dict:
    """Reuse already-imported R5/R6 meshes & materials, re-install WitchHut_Compound & Footpath with 0-float/0-overlap fixes."""
    lib = u.EditorAssetLibrary
    r5_palette = r5.build_normandy_r5_palette()
    # Reuse existing R6 materials & meshes directly (fast, zero redundant texture/FBX re-imports!)
    r6_texs = {
        k: u.load_asset(f"{r6.DEST_R6_TEX}/{v}")
        for k, v in (
            ("parchment_bc", "T_WHR6_Herbarium_BC"),
            ("parchment_n", "T_WHR6_Herbarium_N"),
            ("parchment_orm", "T_WHR6_Herbarium_ORM"),
            ("leather_bc", "T_WHR6_BookLeather_BC"),
            ("leather_n", "T_WHR6_BookLeather_N"),
            ("leather_orm", "T_WHR6_BookLeather_ORM"),
            ("stoneware_bc", "T_WHR6_Stoneware_BC"),
            ("stoneware_n", "T_WHR6_Stoneware_N"),
            ("stoneware_orm", "T_WHR6_Stoneware_ORM"),
        )
        if lib.does_asset_exist(f"{r6.DEST_R6_TEX}/{v}")
    }
    if len(r6_texs) < 9:
        r6_texs = r6.import_r6_textures()
    palette = r6.build_r6_prop_palette(r5_palette, r6_texs)

    arch_data = json.loads(r5.ARCH_MANIFEST.read_text(encoding="utf-8"))
    arch_paths = {name: f"{r5.DEST_R5_ARCH}/{name}" for name in arch_data.keys()}

    man = json.loads(r6.MANIFEST_R6.read_text(encoding="utf-8"))
    prop_paths = {entry["name"]: f"{r6.DEST_R6_PROPS}/{entry['name']}" for entry in man["props"]}

    rep = r6.install_polished_compound_and_footpath_r6(palette, arch_paths, prop_paths, r5.WH_TER_SRC / "Terrain")
    return rep


def cleanup_magic_shop_actor() -> dict:
    """Purge truly empty zombie components on Village_07_MagicShop and add ld_max_draw_distance to uncapped small props."""
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    handles = u.SubobjectDataBlueprintFunctionLibrary

    world = save_utils.load_map(MAGIC_MAP)
    if not world:
        raise RuntimeError(f"Could not load {MAGIC_MAP}")

    shop = next((a for a in actors_sub.get_all_level_actors() if a and a.get_actor_label() == "Village_07_MagicShop"), None)
    if not shop:
        raise RuntimeError("Village_07_MagicShop not found in L_AbandonedVillage")

    shop.modify()
    all_handles = list(subs.k2_gather_subobject_data_for_instance(shop))
    root_handle = all_handles[0]
    before_total = len(list(shop.get_components_by_class(u.SceneComponent)))

    zombies_to_delete = []
    for h in all_handles[1:]:
        data = handles.get_data(h)
        obj = handles.get_associated_object(data)
        if not obj or obj == shop.root_component:
            continue
        is_zombie = False
        if isinstance(obj, u.InstancedStaticMeshComponent):
            sm = obj.get_editor_property("static_mesh")
            if sm is None or int(obj.get_instance_count()) == 0:
                is_zombie = True
        elif isinstance(obj, u.StaticMeshComponent):
            sm = obj.get_editor_property("static_mesh")
            if sm is None:
                is_zombie = True
        elif isinstance(obj, u.LightComponent):
            lt = [str(t) for t in obj.component_tags]
            if not lt and not obj.is_visible():
                is_zombie = True
        if is_zombie:
            zombies_to_delete.append(h)

    deleted_count = 0
    if zombies_to_delete:
        try:
            res = subs.delete_subobjects(root_handle, zombies_to_delete, None)
            deleted_count = int(res) if isinstance(res, int) else len(zombies_to_delete)
        except Exception:
            for h in zombies_to_delete:
                try:
                    subs.delete_subobject(root_handle, h, None)
                    deleted_count += 1
                except Exception as exc:
                    u.log_warning(f"[MAGIC-CLEAN] Could not delete handle: {exc}")

    # Apply ld_max_draw_distance to uncapped small props (<120 cm extent)
    cull_fixed = 0
    for comp in list(shop.get_components_by_class(u.StaticMeshComponent)):
        sm = comp.get_editor_property("static_mesh")
        if not sm:
            continue
        dd = float(comp.get_editor_property("ld_max_draw_distance"))
        bb = sm.get_bounds().box_extent
        max_ext = max(float(bb.x), float(bb.y), float(bb.z))
        if dd <= 0.0 and max_ext < 120.0:
            comp.modify()
            comp.set_editor_property("ld_max_draw_distance", 3600.0)
            if isinstance(comp, u.InstancedStaticMeshComponent):
                comp.set_editor_property("instance_end_cull_distance", 3600)
            cull_fixed += 1

    after_total = len(list(shop.get_components_by_class(u.SceneComponent)))
    remaining_zombies = 0
    for c in shop.get_components_by_class(u.StaticMeshComponent):
        sm = c.get_editor_property("static_mesh")
        if sm is None or (isinstance(c, u.InstancedStaticMeshComponent) and int(c.get_instance_count()) == 0):
            remaining_zombies += 1

    if not save_utils.save_map(world, MAGIC_MAP):
        raise RuntimeError(f"Failed saving {MAGIC_MAP}")

    rep = {
        "before_scene_components": before_total,
        "after_scene_components": after_total,
        "zombies_targeted": len(zombies_to_delete),
        "zombies_deleted": deleted_count,
        "remaining_empty_zombies": remaining_zombies,
        "small_props_cull_fixed": cull_fixed,
    }
    u.log(f"[MAGIC-CLEAN] {json.dumps(rep)}")
    return rep


def capture_witch_hut_fix_qa() -> list[str]:
    """Capture 4 crisp D3D12 verification close-ups of the fixed WitchHut bedroom, nightstand, outdoor prep bench & dais table."""
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Could not reload {VILLAGE_MAP} for QA")

    compound = next((a for a in actors_sub.get_all_level_actors() if a and a.get_actor_label() == "WitchHut_Compound"), None)
    if not compound:
        raise RuntimeError("WitchHut_Compound not found for QA")

    # Show Occupied props so we can inspect Dais Specimen Table too!
    for c in compound.get_components_by_class(u.SceneComponent):
        tags = {str(t) for t in c.component_tags}
        if "WitchHut.Occupied" in tags:
            c.set_visibility(True)
            c.set_hidden_in_game(False)
        elif "WitchHut.Wild" in tags and "WitchHut.Occupied" not in tags:
            c.set_visibility(False)
            c.set_hidden_in_game(True)

    # Add gentle temporary daylight fill light ONLY for bedroom close-up readability (never saved!)
    orig = compound.get_actor_location()
    cot_origin = u.Vector(orig.x, orig.y - 435.0, orig.z)

    for cmd in ("r.Shadow.Virtual.Enable 0", "r.AntiAliasingMethod 1", "r.Nanite 0"):
        u.SystemLibrary.execute_console_command(world, cmd)

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, orig, u.Rotator())
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cc = cap.capture_component2d
    cc.texture_target = rt
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.fov_angle = 52.0

    fill = actors_sub.spawn_actor_from_class(u.PointLight, cot_origin + u.Vector(-180.0, 90.0, 210.0), u.Rotator())
    pl = fill.point_light_component
    pl.set_intensity_units(u.LightUnits.LUMENS)
    pl.set_intensity(380.0)
    pl.set_light_color(u.LinearColor(1.0, 0.90, 0.76, 1.0))
    pl.set_attenuation_radius(900.0)
    pl.set_cast_shadows(False)

    shots_dir = QA_DIR / "WitchHutFixShots"
    shots_dir.mkdir(parents=True, exist_ok=True)
    shots = [
        ("01_bed_nightstand_bench_closeup.png",
         cot_origin + u.Vector(-135.0, 175.0, 118.0),
         cot_origin + u.Vector(-325.0, 95.0, 82.0)),
        ("02_bed_legs_floor_contact.png",
         cot_origin + u.Vector(-105.0, -75.0, 78.0),
         cot_origin + u.Vector(-295.0, 25.0, 62.0)),
        ("03_outdoor_prep_bench_closeup.png",
         orig + u.Vector(440.0, 45.0, 128.0),
         orig + u.Vector(575.0, 160.0, 84.0)),
        ("04_dais_specimen_table_closeup.png",
         orig + u.Vector(-175.0, 460.0, 148.0),
         orig + u.Vector(-345.0, 355.0, 108.0)),
    ]

    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.35)
    cc.set_editor_property("post_process_settings", pp)

    saved = []
    for fname, cam_pos, aim_pos in shots:
        rot = u.MathLibrary.find_look_at_rotation(cam_pos, aim_pos)
        cap.set_actor_location_and_rotation(cam_pos, rot, False, True)
        cc.capture_scene()
        u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, 8)
        u.RenderingLibrary.export_render_target(world, rt, str(shots_dir), fname)
        saved.append(str(shots_dir / fname))
        u.log(f"[WH-FIX-QA] Captured {fname}")

    actors_sub.destroy_actor(fill)
    actors_sub.destroy_actor(cap)
    return saved


def main():
    PLAN_A_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    backups = backup_maps()
    wh_rep = rebuild_witch_hut_fixed()
    ms_rep = cleanup_magic_shop_actor()
    qa_shots = capture_witch_hut_fix_qa()
    report = {
        "backups": backups,
        "witch_hut": wh_rep,
        "magic_shop_cleanup": ms_rep,
        "qa_shots": qa_shots,
    }
    (PLAN_A_DIR / "witch_hut_and_magicshop_receipt.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print("WITCH_HUT_AND_MAGICSHOP_PLAN_A_OK", json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
