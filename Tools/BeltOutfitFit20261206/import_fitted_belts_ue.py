"""UE 5.8 Headless Atomic Importer for ALL 48 Outfit-Fitted Belt SkeletalMeshes (4 Belts x 2 Bodies x 6 Profiles).
Reuses 100% of each belt's existing UE 5.8 materials & 2K PBR textures (+0 MB extra texture VRAM!).
Preserves all 3 authored LODs (screen sizes 1.0 / 0.18 / 0.065), full-precision UVs, Quiver WPO motion_mask
vertex colors, clean pelvis/spine_01 structural skinning, and materializes RenderData before save.
Writes SHA-256 skip-cache receipt to F:/FPSGAMEData/ArtProduction/BeltOutfitFit20261206/ue_import_receipt.json.
"""
import gc
import hashlib
import importlib.util
import json
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\BeltOutfitFit20261206")
MANIFEST_FP = PROD / "refit_manifest.json"
RECEIPT_FP = PROD / "ue_import_receipt.json"
DEST_ROOT = "/Game/Characters/ModularOutfit20260924/BeltOutfitFit20261206"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
G = u.GeometryScript_AssetUtils
B = u.GeometryScript_BoneWeights
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)


def load_module(name, rel_path):
    spec = importlib.util.spec_from_file_location(name, str(ROOT / rel_path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


io_writer = load_module("belt_native_io", "Tools/ChainmailPants/save_assets.py")
quiver_motion_mod = load_module("belt_quiver_mask", "Tools/LeatherQuiverBelt/motion_material.py")


def sha256_file(fp):
    h = hashlib.sha256()
    with open(fp, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_lod_policy(folder, name):
    path = f"{folder}/{name}_LODPolicy"
    policy = u.load_asset(path)
    if policy is None:
        E.make_directory(folder)
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
        policy = A.create_asset(f"{name}_LODPolicy", folder, u.SkeletalMeshLODSettings, factory)
    groups = []
    for screen in (1.0, 0.18, 0.065):
        group = u.SkeletalMeshLODGroupSettings()
        settings = group.get_editor_property("reduction_settings")
        for key, value in dict(
            num_of_triangles_percentage=1.0,
            num_of_vert_percentage=1.0,
            max_bones_per_vertex=8,
            lock_edges=True,
            enforce_bone_boundaries=True,
            merge_coincident_vert_bones=False,
            welding_threshold=0.0,
            recalc_normals=False,
        ).items():
            settings.set_editor_property(key, value)
        group.set_editor_property("reduction_settings", settings)
        group.set_editor_property("screen_size", u.PerPlatformFloat(default=screen))
        groups.append(group)
    policy.set_editor_property("lod_groups", groups)
    E.save_loaded_asset(policy, False)
    return policy, groups


def save_fitted_belt(rec, native_cache, mat_cache, policy_cache):
    short_name = rec["short_name"]
    body = rec["body"]
    prof = rec["profile"]
    belt_id = rec["belt_id"]
    src_path = rec["source_skel_mesh"]
    lods = rec["lods"]

    folder = f"{DEST_ROOT}/{short_name}/{body}"
    E.make_directory(folder)
    asset_name = f"SK_{short_name}Belt_{body}_{prof}"
    dest_path = f"{folder}/{asset_name}"
    lod_hashes = [sha256_file(fp) for fp in lods]
    sig = hashlib.sha256(("|".join(lod_hashes) + "|BeltOutfitFit20261206_v1").encode("utf-8")).hexdigest()

    existing = u.load_asset(dest_path) if E.does_asset_exist(dest_path) else None
    if existing is not None and E.get_metadata_tag(existing, "BeltOutfitFit20261206SHA") == sig:
        return {"asset": existing.get_path_name(), "sha": sig, "cached": True}

    # Cache native DynamicMesh skeleton & exact existing material slots per (belt_id, body)
    ck = (belt_id, body)
    if ck not in native_cache:
        src_asset = u.load_asset(src_path)
        if not src_asset:
            raise RuntimeError(f"Cannot load existing belt asset: {src_path}")
        native_dm, status = G.copy_mesh_from_skeletal_mesh(
            src_asset, u.DynamicMesh(), u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD()
        )
        if status != u.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError(f"Cannot read native skeleton from: {src_path}")
        _, bones = B.get_all_bones_info(native_dm)
        by_name = {str(b.name): int(i) for i, b in enumerate(bones)}
        skel_mats = list(src_asset.get_editor_property("materials"))
        mats = [m.get_editor_property("material_interface") for m in skel_mats]
        slots = [str(m.get_editor_property("material_slot_name")) for m in skel_mats]
        native_cache[ck] = (src_path.split(".")[0], native_dm, by_name)
        mat_cache[ck] = (mats, slots)

    src_pkg, native_dm, by_name = native_cache[ck]
    mats, slots = mat_cache[ck]

    if "shared" not in policy_cache:
        policy_cache["shared"] = ensure_lod_policy(DEST_ROOT, "BeltOutfitFit_Shared")
    policy, groups = policy_cache["shared"]

    asset = existing or E.duplicate_asset(src_pkg, dest_path)
    if not asset:
        raise RuntimeError(f"Failed creating fitted belt asset: {dest_path}")

    asset.set_editor_property("lod_settings", policy)
    if S.get_lod_count(asset) < 3 and not S.regenerate_lod(asset, 3, False, False):
        raise RuntimeError(f"Cannot allocate 3 LODs on {dest_path}")
    if S.get_lod_count(asset) > 3:
        S.remove_lods(asset, list(range(3, S.get_lod_count(asset))))
    models = list(asset.get_editor_property("source_models"))
    for i, model in enumerate(models):
        model.set_editor_property("reduction_settings", groups[min(i, 2)].get_editor_property("reduction_settings"))
    asset.set_editor_property("source_models", models)

    is_quiver = (belt_id == "ue_leather_quiver_belt")
    for lod_i, fp in enumerate(lods):
        d = json.loads(Path(fp).read_text(encoding="utf-8"))
        remap = {i: by_name[b["name"]] for i, b in enumerate(d["bones"]) if b["name"] in by_name}
        d["weights"] = [[[remap[bi], w] for bi, w in ws if bi in remap] for ws in d["weights"]]
        dm = io_writer.dynamic(d, native_dm)
        if is_quiver and "motion_mask" in d:
            quiver_motion_mod.apply_mask(dm, d)
        opts = u.GeometryScriptCopyMeshToAssetOptions(
            replace_materials=True,
            new_materials=mats,
            new_material_slot_names=slots,
            enable_recompute_normals=False,
            enable_recompute_tangents=True,
            bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
        )
        _, status = G.copy_mesh_to_skeletal_mesh(dm, asset, opts, u.GeometryScriptMeshWriteLOD(lod_index=lod_i))
        if status != u.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError(f"Failed writing LOD{lod_i} to {dest_path}")
        build = S.get_lod_build_settings(asset, lod_i)
        build.set_editor_property("use_full_precision_u_vs", True)
        S.set_lod_build_settings(asset, lod_i, build)
        del dm, d
        gc.collect()

    if is_quiver:
        asset.set_editor_property("positive_bounds_extension", u.Vector(3.5, 3.5, 3.5))
        asset.set_editor_property("negative_bounds_extension", u.Vector(3.5, 3.5, 3.5))
    asset.set_editor_property("physics_asset", None)
    E.set_metadata_tag(asset, "EquipmentDefinition", belt_id)
    E.set_metadata_tag(asset, "BeltOutfitFitProfile", prof)
    E.set_metadata_tag(asset, "BeltOutfitFit20261206SHA", sig)

    # Materialize every RenderData LOD before save so zero runtime section rebuild warnings occur
    for lod_i in range(len(lods)):
        built, status = G.copy_mesh_from_skeletal_mesh(
            asset,
            u.DynamicMesh(),
            u.GeometryScriptCopyMeshFromAssetOptions(),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=lod_i),
        )
        if status != u.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError(f"Failed materializing RenderData LOD{lod_i} on {dest_path}")
        del built

    if not E.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {dest_path}")
    return {"asset": asset.get_path_name(), "sha": sig, "cached": False, "lods": len(lods)}


def main():
    manifest = json.loads(MANIFEST_FP.read_text(encoding="utf-8"))
    native_cache, mat_cache, policy_cache = {}, {}, {}
    receipt = {"dest_root": DEST_ROOT, "saved": []}
    for i, rec in enumerate(manifest["records"], 1):
        res = save_fitted_belt(rec, native_cache, mat_cache, policy_cache)
        entry = {
            "belt_id": rec["belt_id"],
            "short_name": rec["short_name"],
            "body": rec["body"],
            "profile": rec["profile"],
            "shirt_id": rec["shirt_id"],
            "asset": res["asset"],
            "sha": res["sha"],
            "cached": res["cached"],
            "quiver_motion": rec.get("quiver_motion"),
        }
        receipt["saved"].append(entry)
        u.log(f"BELT_FIT_SAVED [{i:2d}/{len(manifest['records'])}] {rec['short_name']:8s} {rec['body']:7s} {rec['profile']:26s} cached={res['cached']} -> {res['asset']}")
        if i % 8 == 0:
            gc.collect()
            u.SystemLibrary.collect_garbage()

    RECEIPT_FP.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"BELT_OUTFIT_FIT_UE_IMPORT_COMPLETE: total={len(receipt['saved'])}")
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
