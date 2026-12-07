"""UE 5.8 Headless Atomic In-Place Texture + Material Polish Importer for TS01 Coyote Tan 5-Piece Set:
  1. HelmetV2_20261206: Re-imports all 33 Coyote Tan V2_*.png textures + updates M_V2_* sheen tint while
     preserving MATUSAGE_STATIC_MESH + MATUSAGE_SKELETAL_MESH + MATUSAGE_MORPH_TARGETS (Scheme A intact!).
  2. PatrolShirtR2 (Plate Carrier PC_* + Patrol Shirt PS_*): Re-imports 6 PC_* textures with
     `never_stream=True` & `TMGS_Sharpen2` (fixes mip-blur on laser-cut chest MOLLE!) + 21 PS_* textures,
     updating M_PC_Fabric & M_PS_* sheen tints.
  3. FieldTrousersR2 (FT_*): Re-imports all 18 polished textures in-place.
  4. CoyoteGlovesR2 (CG_*): Re-imports all 21 polished textures in-place.
  5. RidgeBootsR2 (RB_*): Re-imports all 24 polished textures in-place + ensures M_RB_Hardware connects
     ORM.B -> Metallic (so anodized dark FDE-bronze speed-lace hooks catch real metallic highlights!).
  6. Helmet Icon: Re-imports updated 320x320 Coyote Tan `ue_modern_tactical_helmet` UI texture.

Zero meshes, skeletons, morph targets, LODs, or JSON stats touched!
"""
import hashlib
import json
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
SRC = ROOT / "SourceAssets/ModernTacticalSet20261113"
BASE_GAME = "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113"
RECEIPT = Path(r"F:\FPSGAMEData\ArtProduction\ModernTacticalCoyotePolish_20261206\ue_polish_import_receipt.json")
RECEIPT.parent.mkdir(parents=True, exist_ok=True)

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary


def sha256_file(fp):
    return hashlib.sha256(Path(fp).read_bytes()).hexdigest()


def import_tex(fp, dest_folder, dest_name, channel, clamp=False, never_stream=False, sharpen=1):
    fp = Path(fp)
    if not fp.is_file():
        raise FileNotFoundError(f"Missing texture source: {fp}")
    digest = sha256_file(fp)
    asset_path = f"{dest_folder}/{dest_name}"
    existing = E.load_asset(asset_path) if E.does_asset_exist(asset_path) else None
    if existing is not None and E.get_metadata_tag(existing, "CoyotePolish20261206SHA") == digest:
        if bool(existing.get_editor_property("never_stream")) == bool(never_stream):
            return {"asset": asset_path, "sha256": digest, "never_stream": bool(never_stream), "cached": True}
    task = u.AssetImportTask()
    task.filename = str(fp)
    task.destination_path = dest_folder
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])
    tex = E.load_asset(asset_path)
    if not tex:
        raise RuntimeError(f"Failed importing {asset_path} from {fp}")
    addr = u.TextureAddress.TA_CLAMP if clamp else u.TextureAddress.TA_WRAP
    comp = {
        "BaseColor": u.TextureCompressionSettings.TC_DEFAULT,
        "NormalGL": u.TextureCompressionSettings.TC_NORMALMAP,
        "ORM": u.TextureCompressionSettings.TC_MASKS,
    }[channel]
    tex.set_editor_property("srgb", channel == "BaseColor")
    tex.set_editor_property("flip_green_channel", channel == "NormalGL")
    tex.set_editor_property("compression_no_alpha", True)
    tex.set_editor_property("address_x", addr)
    tex.set_editor_property("address_y", addr)
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("never_stream", bool(never_stream))
    if sharpen == 2 and hasattr(u.TextureMipGenSettings, "TMGS_SHARPEN2"):
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
    elif sharpen == 1 and hasattr(u.TextureMipGenSettings, "TMGS_SHARPEN1"):
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN1)
    E.set_metadata_tag(tex, "CoyotePolish20261206SHA", digest)
    if not E.save_loaded_asset(tex, False):
        raise RuntimeError(f"Failed saving {asset_path}")
    return {"asset": asset_path, "sha256": digest, "never_stream": bool(never_stream)}


def import_ui_icon(png_fp, dest_folder, dest_name):
    png_fp = Path(png_fp)
    asset_path = f"{dest_folder}/{dest_name}"
    task = u.AssetImportTask()
    task.filename = str(png_fp)
    task.destination_path = dest_folder
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])
    tex = E.load_asset(asset_path)
    if not tex:
        raise RuntimeError(f"Failed importing UI icon {asset_path}")
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("srgb", True)
    tex.set_editor_property("never_stream", True)
    if not E.save_loaded_asset(tex, False):
        raise RuntimeError(f"Failed saving UI icon {asset_path}")
    return {"asset": asset_path, "sha256": sha256_file(png_fp)}


def rebuild_v2_helmet_materials():
    """Refresh M_V2_* cloth sheen tints to match Coyote Tan while keeping Static/Skeletal/MorphTarget usages 100% enabled!"""
    surfaces = json.loads((SRC / "HelmetV2_20261206/surfaces.json").read_text(encoding="utf-8"))
    tex_dest = f"{BASE_GAME}/HelmetV2_20261206/Textures"
    mat_dest = f"{BASE_GAME}/HelmetV2_20261206/Materials"
    updated = []
    for name, info in surfaces.items():
        mat_path = f"{mat_dest}/M_V2_{name}"
        mat = E.load_asset(mat_path)
        if not mat:
            raise RuntimeError(f"Missing helmet material: {mat_path}")
        sheen = float(info.get("sheen", 0.0))
        lin = info["base_linear"]
        spec_val = float(info.get("specular", 0.4))
        mat.set_editor_property("two_sided", False)
        mat.set_editor_property("use_material_attributes", True)
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLOTH if sheen > 0 else u.MaterialShadingModel.MSM_DEFAULT_LIT)
        for usage in (u.MaterialUsage.MATUSAGE_STATIC_MESH, u.MaterialUsage.MATUSAGE_SKELETAL_MESH, u.MaterialUsage.MATUSAGE_MORPH_TARGETS):
            L.set_material_usage(mat, usage)
        L.delete_all_material_expressions(mat)
        attrs = L.create_material_expression(mat, u.MaterialExpressionMakeMaterialAttributes, 120, 0)
        L.connect_material_property(attrs, "", u.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
        for i, ch in enumerate(("BaseColor", "NormalGL", "ORM")):
            tex = E.load_asset(f"{tex_dest}/V2_{name}_{ch}")
            node = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -360, 230 * i)
            node.set_editor_property("parameter_name", ch)
            node.set_editor_property("texture", tex)
            node.set_editor_property("sampler_type", {
                "BaseColor": u.MaterialSamplerType.SAMPLERTYPE_COLOR,
                "NormalGL": u.MaterialSamplerType.SAMPLERTYPE_NORMAL,
                "ORM": u.MaterialSamplerType.SAMPLERTYPE_MASKS,
            }[ch])
            for out_pin, in_pin in {
                "BaseColor": [("RGB", "BaseColor")],
                "NormalGL": [("RGB", "Normal")],
                "ORM": [("R", "AmbientOcclusion"), ("G", "Roughness"), ("B", "Metallic")],
            }[ch]:
                L.connect_material_expressions(node, out_pin, attrs, in_pin)
        spec_c = L.create_material_expression(mat, u.MaterialExpressionConstant, -120, -100)
        spec_c.set_editor_property("r", spec_val)
        L.connect_material_expressions(spec_c, "", attrs, "Specular")
        if sheen > 0:
            amt = L.create_material_expression(mat, u.MaterialExpressionConstant, -120, -190)
            amt.set_editor_property("r", sheen)
            tint = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -120, -290)
            tint.set_editor_property("constant", u.LinearColor(lin[0] * 0.42, lin[1] * 0.42, lin[2] * 0.42, 1.0))
            L.connect_material_expressions(amt, "", attrs, "ClearCoat")
            L.connect_material_expressions(tint, "", attrs, "SubsurfaceColor")
        L.recompile_material(mat)
        E.save_loaded_asset(mat, False)
        updated.append(mat_path)
    return updated


def ensure_metallic_on_rb_hardware():
    """Ensure M_RB_Hardware (speed-lace hooks) uses ORM.B -> Metallic for anodized FDE-bronze sheen."""
    mat_path = f"{BASE_GAME}/RidgeBootsR2/Materials/M_RB_Hardware"
    mat = E.load_asset(mat_path)
    if not mat:
        return False
    tex_dest = f"{BASE_GAME}/RidgeBootsR2/Textures"
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_STATIC_MESH)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("use_material_attributes", True)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    L.delete_all_material_expressions(mat)
    attrs = L.create_material_expression(mat, u.MaterialExpressionMakeMaterialAttributes, 120, 0)
    L.connect_material_property(attrs, "", u.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
    for i, ch in enumerate(("BaseColor", "NormalGL", "ORM")):
        tex = E.load_asset(f"{tex_dest}/RB_Hardware_{ch}")
        node = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -360, 230 * i)
        node.set_editor_property("parameter_name", ch)
        node.set_editor_property("texture", tex)
        node.set_editor_property("sampler_type", {
            "BaseColor": u.MaterialSamplerType.SAMPLERTYPE_COLOR,
            "NormalGL": u.MaterialSamplerType.SAMPLERTYPE_NORMAL,
            "ORM": u.MaterialSamplerType.SAMPLERTYPE_MASKS,
        }[ch])
        for out_pin, in_pin in {
            "BaseColor": [("RGB", "BaseColor")],
            "NormalGL": [("RGB", "Normal")],
            "ORM": [("R", "AmbientOcclusion"), ("G", "Roughness"), ("B", "Metallic")],
        }[ch]:
            L.connect_material_expressions(node, out_pin, attrs, in_pin)
    spec_c = L.create_material_expression(mat, u.MaterialExpressionConstant, -120, -100)
    spec_c.set_editor_property("r", 0.56)
    L.connect_material_expressions(spec_c, "", attrs, "Specular")
    L.recompile_material(mat)
    E.save_loaded_asset(mat, False)
    return True


def main():
    receipt = {"textures": [], "materials": [], "icons": []}

    # 1. HelmetV2_20261206 (33 Coyote Tan textures + 11 materials w/ Scheme A usages preserved!)
    h_surfaces = json.loads((SRC / "HelmetV2_20261206/surfaces.json").read_text(encoding="utf-8"))
    for name in h_surfaces:
        for ch in ("BaseColor", "NormalGL", "ORM"):
            fp = SRC / "HelmetV2_20261206/Textures" / f"V2_{name}_{ch}.png"
            receipt["textures"].append(
                import_tex(fp, f"{BASE_GAME}/HelmetV2_20261206/Textures", f"V2_{name}_{ch}", ch,
                           clamp=(name == "Label"), never_stream=(name == "Label"), sharpen=1)
            )
    receipt["materials"].extend(rebuild_v2_helmet_materials())

    # 2. CarrierR5 (PC_Fabric & PC_Hardware — never_stream=True + TMGS_Sharpen2 fixes UE5 mip-blur bug!)
    for name in ("PC_Fabric", "PC_Hardware"):
        for ch in ("BaseColor", "NormalGL", "ORM"):
            fp = SRC / "CarrierR5/Textures" / f"{name}_{ch}.png"
            receipt["textures"].append(
                import_tex(fp, f"{BASE_GAME}/PatrolShirtR2/Textures", f"{name}_{ch}", ch,
                           clamp=True, never_stream=True, sharpen=2)
            )

    # 3. PatrolShirtR2 (21 textures — TMGS_Sharpen2 keeps 16-cell ripstop & micro-pique crisp across mips!)
    for name in ("Ripstop", "Jersey", "Reinforcement", "Loop", "Binding", "Thread", "Hardware"):
        for ch in ("BaseColor", "NormalGL", "ORM"):
            fp = SRC / "PatrolShirtR2/Textures" / f"PS_{name}_{ch}.png"
            receipt["textures"].append(
                import_tex(fp, f"{BASE_GAME}/PatrolShirtR2/Textures", f"PS_{name}_{ch}", ch,
                           clamp=False, never_stream=False, sharpen=2 if name in ("Ripstop", "Jersey", "Reinforcement") else 1)
            )

    # 4. FieldTrousersR2 (18 textures)
    for name in ("Ripstop", "Reinforcement", "Stretch", "Webbing", "Thread", "Hardware"):
        for ch in ("BaseColor", "NormalGL", "ORM"):
            fp = SRC / "FieldTrousersR2/Textures" / f"FT_{name}_{ch}.png"
            receipt["textures"].append(
                import_tex(fp, f"{BASE_GAME}/FieldTrousersR2/Textures", f"FT_{name}_{ch}", ch,
                           clamp=False, never_stream=False, sharpen=2 if name in ("Ripstop", "Reinforcement", "Stretch") else 1)
            )

    # 5. CoyoteGlovesR2 (21 textures)
    for name in ("Knit", "Stretch", "Suede", "Rubber", "Webbing", "Thread", "Label"):
        for ch in ("BaseColor", "NormalGL", "ORM"):
            fp = SRC / "CoyoteGlovesR2/Textures" / f"CG_{name}_{ch}.png"
            receipt["textures"].append(
                import_tex(fp, f"{BASE_GAME}/CoyoteGlovesR2/Textures", f"CG_{name}_{ch}", ch,
                           clamp=(name == "Label"), never_stream=(name == "Label"), sharpen=2 if name in ("Knit", "Suede", "Stretch") else 1)
            )

    # 6. RidgeBootsR2 (24 textures + M_RB_Hardware metallic fix)
    for name in ("Suede", "Textile", "Frame", "Outsole", "Lace", "Lining", "Hardware", "Thread"):
        for ch in ("BaseColor", "NormalGL", "ORM"):
            fp = SRC / "RidgeBootsR2/Textures" / f"RB_{name}_{ch}.png"
            receipt["textures"].append(
                import_tex(fp, f"{BASE_GAME}/RidgeBootsR2/Textures", f"RB_{name}_{ch}", ch,
                           clamp=False, never_stream=False, sharpen=2 if name in ("Suede", "Textile", "Outsole") else 1)
            )
    if ensure_metallic_on_rb_hardware():
        receipt["materials"].append(f"{BASE_GAME}/RidgeBootsR2/Materials/M_RB_Hardware")

    # 7. Updated Coyote Tan Helmet 320x320 standard icon (if already rendered!)
    helm_icon = ROOT / "Content/ColdSteelData/Icons/ModernTacticalSet20261113/ue_modern_tactical_helmet.png"
    if helm_icon.is_file():
        receipt["icons"].append(import_ui_icon(helm_icon, f"{BASE_GAME}/HelmetV2_20261206/Icons", "ue_modern_tactical_helmet"))

    RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"COYOTE_POLISH_UE_IMPORT_COMPLETE: textures={len(receipt['textures'])} materials={len(receipt['materials'])} icons={len(receipt['icons'])}")
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
