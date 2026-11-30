"""Unified headless UE 5.8 R7 pipeline:
1. Back up existing SK_ElfMage, SM_MagicShop_Floors & L_AbandonedVillage.umap into MAGICSHOP_LEVEL_RUN/Before/
2. Re-import SK_ElfMage (seamless standing collar + smooth shoulders, 4 LODs, A_ElfMage_Idle) via import_elf_mage.py
3. Re-apply RescueFade (IGN dither + arcane shimmer) to all M_EM_* & M_EA_* materials via patch_elf_rescue_fade_materials.py
4. Re-import SM_MagicShop_Floors (Astrolabe celestial carpet removed, Sapphire carpet re-centered on N-S axis) with 3 LODs,
   Normandy masonry vertex colors, Nanite & Complex-as-Simple collision, preserving all existing R5/R6 materials
5. Install R7 2F Magic Shop layout into L_AbandonedVillage.umap, run strict audit_magic_shop PASS gate, and save!
"""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import unreal as ue

HERE = Path(__file__).resolve().parent
CHARS = HERE / "Characters"
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(CHARS))
sys.path.insert(0, str(HERE.parent / "VillageMasonry"))

import import_elf_mage  # noqa: E402
import patch_elf_rescue_fade_materials  # noqa: E402
from stone_reference import StoneReference  # noqa: E402
import import_magic_shop_assets as imsa  # noqa: E402
from install_magic_shop import install_magic_shop  # noqa: E402
from audit_magic_shop import run_audit  # noqa: E402

RUN_DIR = Path(os.environ.get("MAGICSHOP_LEVEL_RUN", r"F:\FPSGAMEData\ArtProduction\HillsVillageMagicShop\R7_2FLayout20261129"))
BEFORE_DIR = RUN_DIR / "Before"
BEFORE_DIR.mkdir(parents=True, exist_ok=True)


def backup_file(src: Path, rel_name: str):
    if src.exists():
        dst = BEFORE_DIR / rel_name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def reimport_magic_shop_floors():
    manifest = json.loads(imsa.MANIFEST_PATH.read_text(encoding="utf-8"))
    row = next(a for a in manifest["assets"] if a["name"] == "SM_MagicShop_Floors")
    dest_folder = f"{imsa.ROOT_PKG}/{row['dest_subdir']}"
    name = row["name"]
    lod0_file = Path(row["lods"][0]["file"])

    # Resolve existing R5/R6 materials directly (zero unnecessary material/texture rebuild!)
    mat_dir = f"{imsa.ROOT_PKG}/Materials"
    mats = {k: imsa.require(v) for k, v in imsa.RESIDENT_MATS.items()}
    mats.update({
        "HerringboneWalnut": imsa.require(f"{mat_dir}/M_MagicShop_HerringboneWalnut"),
        "Brass": imsa.require(f"{mat_dir}/M_MagicShop_AntiqueBronze"),
        "CarpetRunner": imsa.require(f"{mat_dir}/M_MagicShop_CarpetRunner"),
        "CarpetSapphire": imsa.require(f"{mat_dir}/M_MagicShop_CarpetSapphire"),
        "CarpetCelestial": imsa.require(f"{mat_dir}/M_MagicShop_CarpetCelestial"),
    })

    # Re-import LOD0 in-place (preserving package path & references!)
    opts = ue.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    opts.static_mesh_import_data.generate_lightmap_u_vs = True
    opts.static_mesh_import_data.convert_scene = True
    opts.static_mesh_import_data.convert_scene_unit = True
    opts.static_mesh_import_data.vertex_color_import_option = ue.VertexColorImportOption.REPLACE

    task = ue.AssetImportTask()
    task.filename = str(lod0_file)
    task.destination_path = dest_folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    task.factory = ue.FbxFactory()
    imsa.TOOLS.import_asset_tasks([task])

    imported = task.get_objects()
    if len(imported) != 1 or not isinstance(imported[0], ue.StaticMesh):
        raise RuntimeError(f"Expected 1 StaticMesh for {lod0_file}, got {imported}")
    mesh = imported[0]

    slot_order = []
    slot_bindings = {}
    for idx, slot in enumerate(mesh.static_materials):
        sname = str(slot.get_editor_property("imported_material_slot_name"))
        if sname not in mats:
            sname = str(slot.material_slot_name)
        if sname not in mats:
            raise RuntimeError(f"Unmapped material slot {sname!r} on {name}")
        mesh.set_material(idx, mats[sname])
        slot_bindings[sname] = mats[sname].get_path_name()
        slot_order.append(sname)

    for lod in row["lods"][1:]:
        lvl = int(lod["level"])
        res = imsa.MESH_SUB.import_lod(mesh, lvl, str(lod["file"]))
        if res != lvl:
            raise RuntimeError(f"Failed importing LOD{lvl} for {name}: got {res}")
    imsa.MESH_SUB.set_lod_screen_sizes(mesh, [1.0, 0.25, 0.08])

    stone_ref = StoneReference()
    painted = imsa.paint_normandy_masonry_vcol(mesh, stone_ref, slot_order)

    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", True)
    mesh.set_editor_property("nanite_settings", ns)
    imsa.MESH_SUB.set_nanite_settings(mesh, ns, True)

    body = mesh.get_editor_property("body_setup")
    agg = body.get_editor_property("agg_geom")
    for k in ("box_elems", "convex_elems", "sphere_elems", "sphyl_elems"):
        agg.set_editor_property(k, [])
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)

    src_sha = hashlib.sha256(lod0_file.read_bytes()).hexdigest()
    imsa.ASSETS.set_metadata_tag(mesh, "MagicShopR4Sha", src_sha)
    imsa.save(mesh)

    rec = {
        "name": name,
        "package": f"{dest_folder}/{name}",
        "lod_count": int(imsa.MESH_SUB.get_lod_count(mesh)),
        "lod_triangles": [int(l["triangles"]) for l in row["lods"]],
        "masonry_painted_verts": painted,
        "nanite_enabled": True,
        "materials": slot_bindings,
        "sha256": src_sha,
    }
    (RUN_DIR / "floors-reimported.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"R7_FLOORS_REIMPORTED {rec['package']} lods={rec['lod_count']} slots={slot_order}")
    return rec


def main():
    # Step 0: Back up touched files before modifying!
    content_root = ROOT / "Content"
    backup_file(content_root / "WorldGeneration/TemperateHills/VillageMagicShop/Architecture/SM_MagicShop_Floors.uasset", "SM_MagicShop_Floors.uasset")
    backup_file(content_root / "WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/SK_ElfMage.uasset", "SK_ElfMage.uasset")
    backup_file(content_root / "WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/A_ElfMage_Idle.uasset", "A_ElfMage_Idle.uasset")
    level = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
    level_pkg = content_root / "WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage.umap"
    stamp = level_pkg.stat().st_mtime_ns
    shutil.copy2(level_pkg, RUN_DIR / "Village.before.umap")

    if os.environ.get("SKIP_ELF_IMPORT", "0") != "1":
        # Step 1: Re-import SK_ElfMage (seamless collar & smooth shoulders, 4 LODs)
        import_elf_mage.main()
        # Step 2: Immediately re-apply RescueFade (IGN dither + arcane shimmer) on all M_EM_* & M_EA_* materials!
        patch_elf_rescue_fade_materials.main()

    # Step 3: Re-import SM_MagicShop_Floors (Astrolabe celestial rug removed, Sapphire carpet re-centered)
    floors_rec = reimport_magic_shop_floors()

    # Step 4: Load L_AbandonedVillage, apply R7 2F Magic Shop layout, audit PASS & save!
    source = ROOT / "SourceAssets/TemperateHillsVillage"
    plan = json.loads((source / "layout.json").read_text(encoding="utf-8"))
    kit = json.loads((source / "house-pieces.json").read_text(encoding="utf-8"))

    world = ue.EditorLoadingAndSavingUtils.load_map(level)
    if not world:
        raise RuntimeError("Could not load " + level)

    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem) or ue.new_object(ue.EditorActorSubsystem)
    report = install_magic_shop(actors, plan, kit)
    site = next(a for a in actors.get_all_level_actors() if "VillageMagicShop.Site" in map(str, a.tags))
    audit = run_audit(actors, site)
    report["audit"] = audit
    report["floors_reimport"] = floors_rec
    if audit["status"] != "PASS":
        (RUN_DIR / "audit-failed.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        raise RuntimeError(f"MagicShop R7 audit failed with {audit['error_count']} errors: {audit['errors'][:5]}")

    if level_pkg.stat().st_mtime_ns != stamp:
        raise RuntimeError("Village map changed on disk during authoring. Reload the latest package.")
    if not ue.EditorLoadingAndSavingUtils.save_map(world, level):
        raise RuntimeError("Failed to save " + level)

    report["level"] = level
    report["backup_umap"] = str(RUN_DIR / "Village.before.umap")
    (RUN_DIR / "level-saved.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"R7_ALL_SAVED level={level} audit={audit['status']} "
        f"books={report['total_custom_books']} staffs={report['modular_staffs_placed']} "
        f"windows={report['interactive_windows']} zombies={report['zombie_components_neutralized']}"
    )


if __name__ == "__main__":
    main()
