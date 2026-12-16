import os
import json
import unreal

OUT_DIR = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\V1_WitchRobeBase\Refs"
TEX_DIR = os.path.join(OUT_DIR, "Textures")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(TEX_DIR, exist_ok=True)


def export_fbx(asset_path: str, out_fbx: str) -> bool:
    obj = unreal.load_asset(asset_path)
    if not obj:
        print(f"[WARN] Missing asset: {asset_path}")
        return False
    task = unreal.AssetExportTask()
    task.object = obj
    task.filename = out_fbx
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    opts = unreal.FbxExportOption()
    opts.fbx_export_compatibility = unreal.FbxExportCompatibility.FBX_2013
    opts.ascii = False
    opts.force_front_x_axis = False
    opts.vertex_color = True
    opts.level_of_detail = False
    opts.collision = False
    opts.export_morph_targets = True
    opts.export_preview_mesh = False
    task.options = opts
    ok = unreal.Exporter.run_asset_export_task(task)
    print(f"[EXPORT_FBX] {asset_path} -> {out_fbx} ok={ok}")
    return bool(ok)


def export_texture_png(tex_obj, out_base: str) -> str:
    if not tex_obj:
        return ""
    safe_name = tex_obj.get_name()
    out_path = os.path.join(TEX_DIR, f"{out_base}__{safe_name}.tga")
    task = unreal.AssetExportTask()
    task.object = tex_obj
    task.filename = out_path
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    ok = unreal.Exporter.run_asset_export_task(task)
    if ok and os.path.exists(out_path):
        print(f"[EXPORT_TEX] {tex_obj.get_path_name()} -> {out_path}")
        return out_path
    # fallback PNG
    out_png = os.path.join(TEX_DIR, f"{out_base}__{safe_name}.png")
    task.filename = out_png
    ok2 = unreal.Exporter.run_asset_export_task(task)
    print(f"[EXPORT_TEX_PNG] {tex_obj.get_path_name()} -> {out_png} ok={ok2}")
    return out_png if ok2 and os.path.exists(out_png) else ""


def inspect_material(mat, tag: str):
    if not mat:
        return {}
    info = {
        "path": mat.get_path_name(),
        "class": mat.get_class().get_name(),
        "textures": {},
    }
    try:
        tex_params = unreal.MaterialEditingLibrary.get_texture_parameter_names(mat)
    except Exception:
        tex_params = []
    if isinstance(mat, unreal.MaterialInstance):
        for p in tex_params:
            try:
                t = unreal.MaterialEditingLibrary.get_material_instance_texture_parameter_value(mat, p)
                if t:
                    exported = export_texture_png(t, f"{tag}_{p}")
                    info["textures"][str(p)] = {"asset": t.get_path_name(), "exported": exported}
            except Exception as e:
                info["textures"][str(p)] = {"error": str(e)}
        try:
            parent = mat.get_editor_property("parent")
            if parent:
                info["parent"] = parent.get_path_name()
        except Exception:
            pass
    # Also scan used textures via MaterialEditingLibrary
    try:
        used = unreal.MaterialEditingLibrary.get_used_textures(mat)
        info["used_textures"] = []
        for idx, t in enumerate(used):
            exp = export_texture_png(t, f"{tag}_used{idx}")
            info["used_textures"].append({"asset": t.get_path_name(), "exported": exp})
    except Exception as e:
        info["used_textures_error"] = str(e)
    return info


report = {}

# 1. Export FBXs
exports = [
    ("witch", "/Game/Monsters/WitchRebuilt/SK_WitchRebuilt", os.path.join(OUT_DIR, "SK_WitchRebuilt.fbx")),
    ("flesh_hand", "/Game/Monsters/FleshHand/SK_FleshHand_Green", os.path.join(OUT_DIR, "SK_FleshHand_Green.fbx")),
    ("flesh_hand_palm", "/Game/Monsters/FleshHand/SM_FleshHand_PalmFist", os.path.join(OUT_DIR, "SM_FleshHand_PalmFist.fbx")),
    ("lantern_ref", "/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A", os.path.join(OUT_DIR, "SM_Props_Lantern_02A.fbx")),
    ("bracket_ref", "/Game/Dungeons/HedgeMaze/MeshesV8/SM_HM_V8_GothicLanternBracket", os.path.join(OUT_DIR, "SM_HM_V8_GothicLanternBracket.fbx")),
]
for key, path, fbx in exports:
    report[key + "_fbx_ok"] = export_fbx(path, fbx)

# 2. Inspect WitchRebuilt skeletal mesh
witch_sk = unreal.load_asset("/Game/Monsters/WitchRebuilt/SK_WitchRebuilt")
if witch_sk:
    b = witch_sk.get_bounds()
    skel = witch_sk.get_editor_property("skeleton")
    mats = witch_sk.get_editor_property("materials")
    slot_infos = []
    for i, sm in enumerate(mats):
        m = sm.get_editor_property("material_interface")
        sname = str(sm.get_editor_property("material_slot_name"))
        slot_infos.append({
            "index": i,
            "slot_name": sname,
            "material": inspect_material(m, f"witch_s{i}_{sname}"),
        })
    # Inspect reference skeleton bone hierarchy via SkinWeightModifier or Skeleton
    bones = []
    try:
        mod = unreal.SkinWeightModifier()
        mod.set_skeletal_mesh(witch_sk)
        bnames = mod.get_all_bone_names()
        for bn in bnames:
            bones.append(str(bn))
    except Exception as e:
        bones = [f"ERR:{e}"]
    report["witch_mesh"] = {
        "path": witch_sk.get_path_name(),
        "skeleton": skel.get_path_name() if skel else None,
        "bounds_origin": [b.origin.x, b.origin.y, b.origin.z],
        "bounds_extent": [b.box_extent.x, b.box_extent.y, b.box_extent.z],
        "bone_count": len(bones),
        "bones": bones,
        "materials": slot_infos,
    }

# 3. Inspect FleshHand skeletal mesh materials
fh_sk = unreal.load_asset("/Game/Monsters/FleshHand/SK_FleshHand_Green")
if fh_sk:
    mats = fh_sk.get_editor_property("materials")
    slot_infos = []
    for i, sm in enumerate(mats):
        m = sm.get_editor_property("material_interface")
        sname = str(sm.get_editor_property("material_slot_name"))
        slot_infos.append({
            "index": i,
            "slot_name": sname,
            "material": inspect_material(m, f"fleshhand_s{i}_{sname}"),
        })
    report["flesh_hand_mesh"] = {
        "path": fh_sk.get_path_name(),
        "materials": slot_infos,
    }

# 4. Also inspect HedgeMaze V8 iron material textures
iron_mat = unreal.load_asset("/Game/Dungeons/HedgeMaze/Materials/M_HM_V8_ForgedGothicIron")
if iron_mat:
    report["hedgemaze_iron_mat"] = inspect_material(iron_mat, "hm_iron")

audit_path = os.path.join(OUT_DIR, "refs_audit.json")
with open(audit_path, "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False)
print("STEP1_EXPORT_COMPLETE:", audit_path)
