"""Import the 4 new V5 Spec-Ops Skeleton Concept B fitted StaticMeshes into UE 5.8:
  /Game/Weapons/LegendaryStock20261006/Fitted/SM_TacticalStock_M870
  /Game/Weapons/LegendaryStock20261006/Fitted/SM_TacticalStock_Super90
  /Game/Weapons/LegendaryStock20261006/Fitted/SM_TacticalStock_Saiga12K
  /Game/Weapons/LegendaryStock20261006/Fitted/SM_TacticalStock_SVCH

Reuses the 6 existing V5 materials under /Game/Weapons/LegendaryStock20261006/Materials/M_Stock_*
(+0 MB new textures) + preserved native adapter materials, generates 4 Non-Nanite LODs
(100% / 35% / 12% / 4%), sets metadata tags, and writes published.json receipt.
"""
import json
import re
from pathlib import Path
import unreal as u

SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LegendaryStockV5Upgrade_20261222")
PUB_DIR = Path(r"F:\FPSGAMEData\ArtProduction\LegendaryStockV5Upgrade_20261222")
PUB_DIR.mkdir(parents=True, exist_ok=True)
META_PATH = SRC_DIR / "fit_4weapons_v5_meta.json"

V5_ROOT = "/Game/Weapons/LegendaryStock20261006"
DEST_PATH = V5_ROOT + "/Fitted"

MAT_MAP = {
    "Stock_Graphite":          f"{V5_ROOT}/Materials/M_Stock_Graphite",
    "Stock_Polymer":           f"{V5_ROOT}/Materials/M_Stock_Polymer",
    "Stock_Steel":             f"{V5_ROOT}/Materials/M_Stock_Steel",
    "Stock_Champagne":         f"{V5_ROOT}/Materials/M_Stock_Champagne",
    "Stock_RedInset":          f"{V5_ROOT}/Materials/M_Stock_RedInset",
    "Stock_Rubber":            f"{V5_ROOT}/Materials/M_Stock_Rubber",
    "M870_AdapterSteel":       "/Game/Weapons/M870/Optics20261016/Materials/M_M870_AdapterSteel",
    "S90_StockNativePolymer":  "/Game/Weapons/Super90/CommonStocks20261013/Materials/MI_Super90_StockNativePolymer",
    "S90_StockAdapterMetal":   "/Game/Weapons/Super90/CommonStocks20261013/Materials/MI_Super90_StockAdapterMetal",
    "Saiga12K_InterfaceMetal": "/Game/Weapons/Saiga12K/Closure20261018/Materials/MI_Part_cbc48ccb599a",
}

LOD_SPEC = (
    (1.00, 1.00),
    (0.35, 0.30),
    (0.12, 0.12),
    (0.04, 0.04),
)

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

loaded_mats = {}
for k, mp in MAT_MAP.items():
    m = u.load_asset(mp)
    if m is None:
        raise RuntimeError(f"Missing required UE material for {k}: {mp}")
    loaded_mats[k] = m


def make_fbx_options():
    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_mesh = True
    opt.import_materials = False
    opt.import_textures = False
    opt.import_animations = False
    opt.override_full_name = True
    data = opt.static_mesh_import_data
    data.combine_meshes = True
    data.auto_generate_collision = False
    data.generate_lightmap_u_vs = False
    data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    return opt


meta = json.loads(META_PATH.read_text(encoding="utf-8"))
receipt = {
    "visual_revision": meta.get("visual_revision", "V5_specops_skeleton_conceptB_scale120"),
    "lod_spec": [{"lod": i, "percent_triangles": p, "screen_size": s} for i, (p, s) in enumerate(LOD_SPEC)],
    "imported": {},
    "saiga_surf_mi_referencers": {},
}

old_cvar = u.SystemLibrary.get_console_variable_int_value("Interchange.FeatureFlags.Import.FBX")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
try:
    for family, info in meta["models"].items():
        asset_name = info["asset"].rsplit("/", 1)[-1]
        dest_asset = f"{DEST_PATH}/{asset_name}"

        task = u.AssetImportTask()
        task.filename = info["fbx"]
        task.destination_name = asset_name
        task.destination_path = DEST_PATH
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.options = make_fbx_options()
        task.factory = u.FbxFactory()
        task.save = False
        A.import_asset_tasks([task])

        mesh = u.load_asset(dest_asset)
        if mesh is None or not task.imported_object_paths:
            raise RuntimeError(f"Failed importing {dest_asset}")

        slots = list(mesh.static_materials)
        bound = []
        for idx, slot in enumerate(slots):
            raw = str(slot.material_slot_name)
            key = re.sub(r"[._]\d{3}$", "", raw)
            if key not in loaded_mats:
                raise RuntimeError(f"{asset_name}: unexpected material slot '{raw}' (key='{key}')")
            slot.material_interface = loaded_mats[key]
            slots[idx] = slot
            bound.append({"index": idx, "slot": raw, "material": loaded_mats[key].get_path_name()})
        mesh.set_editor_property("static_materials", slots)

        # Ensure Non-Nanite (matching all 10 existing V5 weapon stocks; weapon attachments are skeletal-socketed 1P/3P!)
        try:
            ns = mesh.get_editor_property("nanite_settings")
            if ns and ns.enabled:
                ns.enabled = False
                mesh.set_editor_property("nanite_settings", ns)
        except Exception:
            pass

        red = u.StaticMeshReductionOptions()
        red.auto_compute_lod_screen_size = False
        red.reduction_settings = [
            u.StaticMeshReductionSettings(percent_triangles=frac, screen_size=sz)
            for frac, sz in LOD_SPEC
        ]
        lod_count = int(SM_SUB.set_lods(mesh, red))
        if lod_count != 4:
            raise RuntimeError(f"{asset_name}: expected 4 LODs, got {lod_count}")

        E.set_metadata_tag(mesh, "DisplayName", "可调式战术后托")
        E.set_metadata_tag(mesh, "PartId", "legendary_adjustable_tactical_stock")
        E.set_metadata_tag(mesh, "WeaponFamily", family)
        E.set_metadata_tag(mesh, "Frame", info["frame"])
        E.set_metadata_tag(mesh, "Source", info["blend"])
        E.set_metadata_tag(mesh, "VisualRevision", receipt["visual_revision"])

        if not u.EditorLoadingAndSavingUtils.save_packages([mesh.get_outermost()], False):
            raise RuntimeError(f"Failed saving {dest_asset}")

        bb = mesh.get_bounding_box()
        rec = {
            "asset": mesh.get_path_name(),
            "lods": int(SM_SUB.get_lod_count(mesh)),
            "tris_per_lod": [int(mesh.get_num_triangles(i)) for i in range(int(SM_SUB.get_lod_count(mesh)))],
            "verts_lod0": int(SM_SUB.get_number_verts(mesh, 0)),
            "slots": bound,
            "min_cm": [round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
            "max_cm": [round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
            "size_cm": [round(bb.max.x - bb.min.x, 3), round(bb.max.y - bb.min.y, 3), round(bb.max.z - bb.min.z, 3)],
        }
        receipt["imported"][family] = rec
        print(f"UE_V5_IMPORTED {asset_name}: lods={rec['lods']} tris={rec['tris_per_lod']} size_cm={rec['size_cm']}", flush=True)
finally:
    u.SystemLibrary.execute_console_command(None, f"Interchange.FeatureFlags.Import.FBX {old_cvar}")

# Check referencers of Saiga SurfaceRebuild MI_Part_* materials that referenced MI_Saiga12K_legendary_*
for mi_pkg in (
    "/Game/Weapons/Saiga12K/SurfaceRebuild20261018/Materials/MI_Part_dae0b32c48af",
    "/Game/Weapons/Saiga12K/SurfaceRebuild20261018/Materials/MI_Part_86f231f0aca6",
    "/Game/Weapons/Saiga12K/SurfaceRebuild20261018/Materials/MI_Part_a5523a0b16b1",
    "/Game/Weapons/Saiga12K/SurfaceRebuild20261018/Materials/MI_Part_cd6e75bce3fa",
    "/Game/Weapons/Saiga12K/SurfaceRebuild20261018/Materials/MI_Part_7c80bc39737d",
):
    refs = [str(r) for r in E.find_package_referencers_for_asset(mi_pkg, False)]
    receipt["saiga_surf_mi_referencers"][mi_pkg] = refs

out_path = PUB_DIR / "published.json"
out_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
print("UE_V5_ALL_4_DONE", out_path, flush=True)
