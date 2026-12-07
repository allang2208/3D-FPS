"""Phase 1 — UE 5.8 Headless Import & Atomic Config Publish for Shadow Graphite Tier-1 Helmet V2.
Creates:
  - /Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113/HelmetV2_20261206/
      Textures/V2_{11 families}_{BaseColor,NormalGL,ORM} (33 textures)
      Materials/M_V2_{11 families} (11 PBR materials, 0 compile errors)
      Wear/SM_TS01_Helmet_{Jason,Kaitlin}_V2 (3 LODs each)
      Pickups/SM_TS01_Helmet_V2 (3 LODs)
      Icons/SM_TS01_Helmet_Display_V2 (3 LODs, -X -> +X camera space)
      Icons/ue_modern_tactical_helmet (320x320 TC_EDITOR_ICON)
Publishes:
  - Backs up player_body.json, items.json, source-combat-items.json, and old PNG icons to Before/
  - Updates player_body.json (Jason & Kaitlin -> SM_TS01_Helmet_*_V2, clean identity fits, keeps hat_hair_mode="deep_helmet")
  - Updates items.json & source-combat-items.json (world_mesh, ue_equipment_icon_mesh, desc; ZERO stat changes!)
  - Mirrors 320x320 PNG icon to both Icons/ and Icons/ModernTacticalSet20261113/ (SHA-256 identical)
"""
import gc
import hashlib
import json
import runpy
import shutil
from pathlib import Path

import unreal as u

P = Path(r"D:\FPS3D\FPSGAME")
SRC = P / "SourceAssets/ModernTacticalSet20261113/HelmetV2_20261206"
DEST = "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113/HelmetV2_20261206"
PROD = Path(r"F:/FPSGAMEData/ArtProduction/ModernTacticalV2_20261206/Phase1_Helmet")
BEFORE = PROD / "Before"
BEFORE.mkdir(parents=True, exist_ok=True)

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
G = u.GeometryScript_AssetUtils
sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
dynamic = runpy.run_path(str(P / "Tools/FieldHat/save_icon.py"))["dynamic"]


def persist(asset):
    if not asset or not E.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed to save asset: {asset}")


def import_texture(name, ch, expected_sha):
    fp = SRC / "Textures" / f"V2_{name}_{ch}.png"
    if hashlib.sha256(fp.read_bytes()).hexdigest() != expected_sha:
        raise RuntimeError(f"SHA mismatch on {fp}")
    pkg = f"{DEST}/Textures/{fp.stem}"
    tex = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if tex is not None and E.get_metadata_tag(tex, "V2HelmetTexSHA") == expected_sha:
        return tex
    task = u.AssetImportTask()
    task.filename = str(fp)
    task.destination_path = f"{DEST}/Textures"
    task.destination_name = fp.stem
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])
    tex = E.load_asset(pkg)
    if not tex:
        raise RuntimeError(f"Failed to import texture: {fp}")
    clamp = u.TextureAddress.TA_CLAMP if name == "Label" else u.TextureAddress.TA_WRAP
    comp = {
        "BaseColor": u.TextureCompressionSettings.TC_DEFAULT,
        "NormalGL":  u.TextureCompressionSettings.TC_NORMALMAP,
        "ORM":       u.TextureCompressionSettings.TC_MASKS,
    }[ch]
    tex.set_editor_property("srgb", ch == "BaseColor")
    tex.set_editor_property("flip_green_channel", ch == "NormalGL")
    tex.set_editor_property("compression_no_alpha", True)
    tex.set_editor_property("address_x", clamp)
    tex.set_editor_property("address_y", clamp)
    tex.set_editor_property("compression_settings", comp)
    E.set_metadata_tag(tex, "V2HelmetTexSHA", expected_sha)
    persist(tex)
    return tex


def build_material(name, info):
    maps = {ch: import_texture(name, ch, sha) for ch, sha in info["sha256"].items()}
    mat_name = f"M_V2_{name}"
    pkg = f"{DEST}/Materials/{mat_name}"
    mat = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    fp_hash = hashlib.sha256(("ts01-v2-helmet-mat-1" + json.dumps(info, sort_keys=True)).encode()).hexdigest()
    if mat is not None and E.get_metadata_tag(mat, "V2HelmetMatSHA") == fp_hash:
        return mat, maps

    mat = mat or A.create_asset(mat_name, f"{DEST}/Materials", u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("use_material_attributes", True)
    is_cloth = float(info.get("sheen", 0.0)) > 0.0
    mat.set_editor_property(
        "shading_model",
        u.MaterialShadingModel.MSM_CLOTH if is_cloth else u.MaterialShadingModel.MSM_DEFAULT_LIT,
    )
    L.delete_all_material_expressions(mat)
    attrs = L.create_material_expression(mat, u.MaterialExpressionMakeMaterialAttributes, 120, 0)
    L.connect_material_property(attrs, "", u.MaterialProperty.MP_MATERIAL_ATTRIBUTES)

    for i, (ch, tex) in enumerate(maps.items()):
        n = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -380, 240 * i)
        n.set_editor_property("parameter_name", ch)
        n.set_editor_property("texture", tex)
        n.set_editor_property(
            "sampler_type",
            {
                "BaseColor": u.MaterialSamplerType.SAMPLERTYPE_COLOR,
                "NormalGL":  u.MaterialSamplerType.SAMPLERTYPE_NORMAL,
                "ORM":       u.MaterialSamplerType.SAMPLERTYPE_MASKS,
            }[ch],
        )
        links = {
            "BaseColor": [("RGB", "BaseColor")],
            "NormalGL":  [("RGB", "Normal")],
            "ORM":       [("R", "AmbientOcclusion"), ("G", "Roughness"), ("B", "Metallic")],
        }[ch]
        for out_pin, in_pin in links:
            if not L.connect_material_expressions(n, out_pin, attrs, in_pin):
                raise RuntimeError(f"Failed link {mat_name}: {ch}.{out_pin} -> {in_pin}")

    spec = L.create_material_expression(mat, u.MaterialExpressionConstant, -120, -100)
    spec.set_editor_property("r", float(info["specular"]))
    L.connect_material_expressions(spec, "", attrs, "Specular")

    if is_cloth:
        amt = L.create_material_expression(mat, u.MaterialExpressionConstant, -120, -190)
        amt.set_editor_property("r", float(info["sheen"]))
        tint = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -120, -290)
        lin = [c * 0.42 for c in info["base_linear"]]
        tint.set_editor_property("constant", u.LinearColor(lin[0], lin[1], lin[2], 1.0))
        L.connect_material_expressions(amt, "", attrs, "ClearCoat")
        L.connect_material_expressions(tint, "", attrs, "SubsurfaceColor")

    errs = L.recompile_material(mat)
    if errs:
        raise RuntimeError(f"Material compile failed on {mat_name}: {errs}")
    E.set_metadata_tag(mat, "V2HelmetMatSHA", fp_hash)
    persist(mat)
    u.log(f"V2_MAT_SAVED: {pkg}")
    return mat, maps


def save_static_mesh(key, json_fp, rel_path, mat_lookup):
    raw = json_fp.read_bytes()
    d = json.loads(raw)
    sha = hashlib.sha256(raw).hexdigest()
    pkg = f"{DEST}/{rel_path}"
    mesh = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if mesh is None or E.get_metadata_tag(mesh, "V2HelmetMeshSHA") != sha:
        dm = dynamic(d)
        if dm.get_triangle_count() != len(d["triangles"]):
            raise RuntimeError(f"Triangle count mismatch for {key}: {dm.get_triangle_count()} != {len(d['triangles'])}")
        mats = []
        for s in d["material_slots"]:
            clean_key = s.removeprefix("V2_")
            mats.append(mat_lookup[clean_key])
        if mesh is None:
            mesh, status = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(
                dm, pkg,
                u.GeometryScriptCreateNewStaticMeshAssetOptions(
                    enable_recompute_normals=False, enable_recompute_tangents=True, enable_collision=False
                ),
            )
            if status != u.GeometryScriptOutcomePins.SUCCESS or not mesh:
                raise RuntimeError(f"Create static mesh failed: {pkg}")
            mesh.set_editor_property(
                "static_materials",
                [u.StaticMaterial(material_interface=m, material_slot_name=n) for m, n in zip(mats, d["material_slots"])],
            )
        else:
            opts = u.GeometryScriptCopyMeshToAssetOptions(
                enable_recompute_normals=False, enable_recompute_tangents=True,
                replace_materials=True, new_materials=mats, new_material_slot_names=d["material_slots"],
            )
            _, status = G.copy_mesh_to_static_mesh(dm, mesh, opts, u.GeometryScriptMeshWriteLOD())
            if status != u.GeometryScriptOutcomePins.SUCCESS:
                raise RuntimeError(f"Copy mesh to static mesh failed: {pkg}")
        red = u.StaticMeshReductionOptions()
        red.auto_compute_lod_screen_size = False
        red.reduction_settings = [
            u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00),
            u.StaticMeshReductionSettings(percent_triangles=0.45, screen_size=0.18),
            u.StaticMeshReductionSettings(percent_triangles=0.18, screen_size=0.06),
        ]
        if sub.set_lods(mesh, red) != 3:
            raise RuntimeError(f"Failed setting 3 LODs on {pkg}")
        E.set_metadata_tag(mesh, "V2HelmetMeshSHA", sha)
        persist(mesh)
        del dm
    u.log(f"V2_MESH_SAVED: {key} -> {mesh.get_path_name()} tris={len(d['triangles'])}")
    res = {"asset": mesh.get_path_name(), "tris": len(d["triangles"]), "lods": 3, "sha256": sha}
    del d, mesh
    gc.collect()
    u.SystemLibrary.collect_garbage()
    return res


def publish_configs(meshes, icon_png_src):
    data_dir = P / "Content/ColdSteelData"
    pb_fp = data_dir / "player_body.json"
    it_fp = data_dir / "items.json"
    sci_fp = data_dir / "source-combat-items.json"
    icon_root = data_dir / "Icons/ue_modern_tactical_helmet.png"
    icon_fam = data_dir / "Icons/ModernTacticalSet20261113/ue_modern_tactical_helmet.png"

    # Backup before modifying
    for fp in (pb_fp, it_fp, sci_fp, icon_root, icon_fam):
        if fp.is_file():
            dst = BEFORE / fp.name
            if not dst.exists():
                shutil.copy2(fp, dst)

    # Mirror 320x320 icon PNG to both ColdSteelData paths
    shutil.copy2(icon_png_src, icon_root)
    icon_fam.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(icon_png_src, icon_fam)
    sha_i = hashlib.sha256(icon_png_src.read_bytes()).hexdigest()
    assert hashlib.sha256(icon_root.read_bytes()).hexdigest() == sha_i
    assert hashlib.sha256(icon_fam.read_bytes()).hexdigest() == sha_i

    # Update player_body.json (preserve BOM if present!)
    raw_pb = pb_fp.read_bytes()
    pb_bom = raw_pb.startswith(b"\xef\xbb\xbf")
    pb = json.loads(raw_pb.decode("utf-8-sig"))
    pb["head_equipment"]["ue_modern_tactical_helmet"]["static_mesh"] = meshes["Jason"]["asset"]
    pb["head_equipment"]["ue_modern_tactical_helmet"]["fits"]["jason"] = {
        "location": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]
    }
    pb["head_equipment"]["ue_modern_tactical_helmet"]["hat_hair_mode"] = "deep_helmet"

    k_he = pb["body_variants"]["kaitlin"]["head_equipment"]["ue_modern_tactical_helmet"]
    k_he["static_mesh"] = meshes["Kaitlin"]["asset"]
    k_he["fits"]["kaitlin"] = {"location": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]}
    k_he["hat_hair_mode"] = "deep_helmet"

    tmp = pb_fp.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(pb, indent=2, ensure_ascii=False) + "\n", encoding="utf-8-sig" if pb_bom else "utf-8")
    tmp.replace(pb_fp)

    # Update items.json & source-combat-items.json (ONLY world_mesh, ue_equipment_icon_mesh="", desc; ZERO stat edits!)
    new_desc = (
        "暗影石墨 Tier-1 高切防弹战术头盔。哑光芳纶壳体配蜂窝网眼盔布与弹力绑绳、"
        "枪灰金属夜视仪支座、导轨挂装 ComTac 战术降噪耳机与麦克风、侧轨 IR 战术灯、"
        "顶部频闪信标、后脑电池配重包螺旋线缆及机械旋钮四点悬架。"
    )
    for cfg_fp in (it_fp, sci_fp):
        if not cfg_fp.is_file():
            continue
        raw = cfg_fp.read_bytes()
        bom = raw.startswith(b"\xef\xbb\xbf")
        doc = json.loads(raw.decode("utf-8-sig"))
        found = False
        if isinstance(doc, dict) and "ue_modern_tactical_helmet" in doc and isinstance(doc["ue_modern_tactical_helmet"], dict):
            item = doc["ue_modern_tactical_helmet"]
            item["world_mesh"] = meshes["pickup"]["asset"]
            item["ue_equipment_icon_mesh"] = ""
            item["desc"] = new_desc
            found = True
        else:
            seq = doc if isinstance(doc, list) else (doc["items"] if isinstance(doc, dict) and "items" in doc else list(doc.values()))
            for item in seq:
                if isinstance(item, dict) and item.get("id") == "ue_modern_tactical_helmet":
                    item["world_mesh"] = meshes["pickup"]["asset"]
                    item["ue_equipment_icon_mesh"] = ""
                    item["desc"] = new_desc
                    found = True
        if not found:
            raise RuntimeError(f"ue_modern_tactical_helmet not found in {cfg_fp}")
        t2 = cfg_fp.with_suffix(".json.tmp")
        t2.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8-sig" if bom else "utf-8")
        t2.replace(cfg_fp)

    return {"icon_sha256": sha_i, "configs_updated": ["player_body.json", "items.json", "source-combat-items.json"]}


def main():
    surf_meta = json.loads((SRC / "surfaces.json").read_text(encoding="utf-8"))
    mat_lookup = {}
    tex_paths = {}
    for name, info in surf_meta.items():
        mat, maps = build_material(name, info)
        mat_lookup[name] = mat
        tex_paths.update({t.get_name(): t.get_path_name() for t in maps.values()})

    meshes = {}
    for key, jname, rel in (
        ("Jason",   "helmet_Jason_wear.json",   "Wear/SM_TS01_Helmet_Jason_V2"),
        ("Kaitlin", "helmet_Kaitlin_wear.json", "Wear/SM_TS01_Helmet_Kaitlin_V2"),
        ("pickup",  "helmet_pickup.json",       "Pickups/SM_TS01_Helmet_V2"),
        ("display", "helmet_display.json",      "Icons/SM_TS01_Helmet_Display_V2"),
    ):
        meshes[key] = save_static_mesh(key, SRC / "Authored" / jname, rel, mat_lookup)

    # Import UI icon texture into UE package
    icon_src = SRC / "Icons/ue_modern_tactical_helmet.png"
    task = u.AssetImportTask()
    task.filename = str(icon_src)
    task.destination_path = f"{DEST}/Icons"
    task.destination_name = icon_src.stem
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])
    icon_tex = E.load_asset(f"{DEST}/Icons/{icon_src.stem}")
    icon_tex.set_editor_property("srgb", True)
    icon_tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    icon_tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    icon_tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    persist(icon_tex)

    pub = publish_configs(meshes, icon_src)
    receipt = {
        "phase": "Phase1_ShadowGraphite_Tier1_Helmet_V2",
        "dest": DEST,
        "materials_count": len(mat_lookup),
        "textures_count": len(tex_paths),
        "meshes": meshes,
        "ue_icon": icon_tex.get_path_name(),
        "publish": pub,
        "runtime_tested": False,
    }
    rec_fp = PROD / "helmet_v2_import_receipt.json"
    rec_fp.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"HELMET_V2_UE_IMPORT_COMPLETE: mats={len(mat_lookup)} tex={len(tex_paths)} meshes={len(meshes)} receipt={rec_fp}")


if __name__ == "__main__":
    main()
