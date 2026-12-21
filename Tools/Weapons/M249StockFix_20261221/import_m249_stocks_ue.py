"""Import SM_TacticalStock_M249 (V5 Spec-Ops Skeleton, 4 LODs, +0 MB textures)
and dump detailed material expression comparison for M249 core_stock diagnosis."""
import json
import os
import re
from pathlib import Path
import unreal as u

FBX_PATH = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249StockFix_20261221\SM_TacticalStock_M249.fbx"
BLEND_PATH = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249StockFix_20261221\M249_TacticalStock_V5.blend"
OUT_JSON = r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\StockFix\import_v5_and_core_diag.json"
V5_ROOT = "/Game/Weapons/LegendaryStock20261006"
DEST_PATH = V5_ROOT + "/Fitted"
DEST_NAME = "SM_TacticalStock_M249"
DEST_ASSET = DEST_PATH + "/" + DEST_NAME

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

V5_MAT_NAMES = (
    "Stock_Graphite",
    "Stock_Polymer",
    "Stock_Steel",
    "Stock_Champagne",
    "Stock_RedInset",
    "Stock_Rubber",
)

materials = {}
for name in V5_MAT_NAMES:
    mat = u.load_asset(f"{V5_ROOT}/Materials/M_{name}")
    if mat is None:
        raise RuntimeError(f"Missing saved V5 material M_{name}")
    materials[name] = mat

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

LOD_SPEC = (
    (1.00, 1.00),
    (0.35, 0.30),
    (0.12, 0.12),
    (0.04, 0.04),
)

old_cvar = u.SystemLibrary.get_console_variable_int_value("Interchange.FeatureFlags.Import.FBX")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
try:
    task = u.AssetImportTask()
    task.filename = FBX_PATH
    task.destination_name = DEST_NAME
    task.destination_path = DEST_PATH
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.options = make_fbx_options()
    task.factory = u.FbxFactory()
    task.save = False
    A.import_asset_tasks([task])

    mesh = u.load_asset(DEST_ASSET)
    if mesh is None or not task.imported_object_paths:
        raise RuntimeError("Failed importing " + DEST_ASSET)

    slots = list(mesh.static_materials)
    bound_slots = []
    for idx, slot in enumerate(slots):
        raw = str(slot.material_slot_name)
        key = re.sub(r"[._]\d{3}$", "", raw)
        if key not in materials:
            raise RuntimeError(f"Unexpected material slot {raw} (key={key})")
        slot.material_interface = materials[key]
        slots[idx] = slot
        bound_slots.append({"slot": raw, "material": materials[key].get_path_name()})
    mesh.set_editor_property("static_materials", slots)

    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    red.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=frac, screen_size=sz)
        for frac, sz in LOD_SPEC
    ]
    lod_count = int(SM_SUB.set_lods(mesh, red))
    if lod_count != 4:
        raise RuntimeError(f"Expected 4 LODs, got {lod_count}")

    E.set_metadata_tag(mesh, "DisplayName", "可调式战术后托")
    E.set_metadata_tag(mesh, "PartId", "legendary_adjustable_tactical_stock")
    E.set_metadata_tag(mesh, "WeaponFamily", "M249")
    E.set_metadata_tag(mesh, "Frame", "WPN_root physical centimetres; relative scale 0.01")
    E.set_metadata_tag(mesh, "Source", BLEND_PATH)
    E.set_metadata_tag(mesh, "VisualRevision", "V5_specops_skeleton_conceptB")

    if not u.EditorLoadingAndSavingUtils.save_packages([mesh.get_outermost()], False):
        raise RuntimeError("Failed saving " + DEST_ASSET)
finally:
    u.SystemLibrary.execute_console_command(None, f"Interchange.FeatureFlags.Import.FBX {old_cvar}")

bb = mesh.get_bounding_box()
v5_report = {
    "asset": mesh.get_path_name(),
    "lods": int(SM_SUB.get_lod_count(mesh)),
    "tris_per_lod": [int(mesh.get_num_triangles(i)) for i in range(int(SM_SUB.get_lod_count(mesh)))],
    "verts_lod0": int(SM_SUB.get_number_verts(mesh, 0)),
    "slots": bound_slots,
    "min_cm": [round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
    "max_cm": [round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
    "size_cm": [round(bb.max.x - bb.min.x, 3), round(bb.max.y - bb.min.y, 3), round(bb.max.z - bb.min.z, 3)],
}

# Detailed diagnosis of M249 core_stock vs M249 qr_performance vs PKM core_stock materials
def dump_mat_detail(mi_path):
    mi = u.load_asset(mi_path)
    if not mi:
        return {"exists": False}
    out = {"path": mi.get_path_name(), "class": mi.get_class().get_name()}
    base = mi
    if isinstance(mi, u.MaterialInstance):
        out["referencers"] = list(E.find_package_referencers_for_asset(mi_path, load_assets_to_confirm=False))
        out["mi_scalars"] = {str(p.parameter_info.name): float(p.parameter_value) for p in mi.get_editor_property("scalar_parameter_values")}
        out["mi_vectors"] = {str(p.parameter_info.name): [round(p.parameter_value.r, 4), round(p.parameter_value.g, 4), round(p.parameter_value.b, 4), round(p.parameter_value.a, 4)] for p in mi.get_editor_property("vector_parameter_values")}
        out["mi_textures"] = {str(p.parameter_info.name): (p.parameter_value.get_path_name() if p.parameter_value else None) for p in mi.get_editor_property("texture_parameter_values")}
        cur = mi.get_editor_property("parent")
        while isinstance(cur, u.MaterialInstance):
            cur = cur.get_editor_property("parent")
        base = cur
    if base and isinstance(base, u.Material):
        out["base"] = base.get_path_name()
        try:
            errs = MEL.recompile_material(base)
            out["recompile_errors"] = list(errs) if errs else []
        except Exception as exc:
            out["recompile_errors"] = [str(exc)]
        exprs = []
        try:
            for ex in MEL.get_material_expressions(base):
                cn = ex.get_class().get_name()
                rec = {"name": ex.get_name(), "class": cn}
                if cn == "MaterialExpressionTextureSample" or cn == "MaterialExpressionTextureSampleParameter2D":
                    t = ex.get_editor_property("texture")
                    rec["texture"] = t.get_path_name() if t else None
                    if cn.endswith("Parameter2D"):
                        rec["param"] = str(ex.get_editor_property("parameter_name"))
                elif cn == "MaterialExpressionCustom":
                    rec["desc"] = str(ex.get_editor_property("description"))
                    rec["code"] = str(ex.get_editor_property("code"))[:600]
                elif cn == "MaterialExpressionConstant":
                    rec["r"] = float(ex.get_editor_property("r"))
                elif cn == "MaterialExpressionConstant3Vector":
                    c = ex.get_editor_property("constant")
                    rec["rgb"] = [round(c.r, 4), round(c.g, 4), round(c.b, 4)]
                elif cn == "MaterialExpressionScalarParameter":
                    rec["param"] = str(ex.get_editor_property("parameter_name"))
                    rec["default"] = float(ex.get_editor_property("default_value"))
                elif cn == "MaterialExpressionVectorParameter":
                    rec["param"] = str(ex.get_editor_property("parameter_name"))
                    c = ex.get_editor_property("default_value")
                    rec["default"] = [round(c.r, 4), round(c.g, 4), round(c.b, 4), round(c.a, 4)]
                else:
                    continue
                exprs.append(rec)
        except Exception as exc:
            out["expr_err"] = str(exc)
        out["key_exprs"] = exprs
    return out

diag = {
    "M249_core_slot1_body": dump_mat_detail("/Game/Weapons/M249/FinishUnified20261108/Materials/MI_M249_05f357112ad3"),
    "M249_core_slot3_hw": dump_mat_detail("/Game/Weapons/M249/FinishUnified20261108/Materials/MI_M249_f330ba5fe7eb"),
    "M249_qr_slot1_body": dump_mat_detail("/Game/Weapons/M249/FinishUnified20261108/Materials/MI_M249_f0cf560145e7"),
    "PKM_core_slot1_body": dump_mat_detail("/Game/Weapons/PKMLowpoly20260922/SurfaceStandard20261001/Materials/MI_PKM_R01_stock_metal_02d084b612"),
    "PKM_core_slot3_hw": dump_mat_detail("/Game/Weapons/PKMLowpoly20260922/SurfaceStandard20261001/Materials/MI_PKM_R01_stock_metal_b176676df9"),
}

report = {"v5_m249_import": v5_report, "core_mat_diag": diag}
Path(OUT_JSON).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print("V5_IMPORT_AND_DIAG_OK", json.dumps(v5_report))
