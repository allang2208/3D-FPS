r"""Step 9d (M1911SplitBolt_20261227 — SB2 Forged Carbon Grip V2):
UE 5.8 -NullRHI Formal Asset Importer for Upgraded Uniform-Bezel SB2 Forged-Carbon Grip V2!
  1. Imports dedicated 4K PBR texture set (`T_SB2_GripSurface_V2_{BC,ORM,N}_4K`) inside AlwaysCook
     `/Game/Weapons/M1911/SplitBolt_20261227/Textures/`:
       - BC:  sRGB=True,  TC_BC7,       TEXTUREGROUP_WEAPON,            NeverStream=False
       - ORM: sRGB=False, TC_MASKS,     TEXTUREGROUP_WEAPON,            NeverStream=False
       - N:   sRGB=False, TC_NORMALMAP, TEXTUREGROUP_WEAPON_NORMAL_MAP, FlipGreen=False (DX -Y), NeverStream=False
  2. Creates/updates `/Game/Weapons/M1911/SplitBolt_20261227/Materials/MI_SB2_GripSurface_V2_4K`
     (parent `/Game/Weapons/RearGripUGR2/Materials/M_UGR2_Guard_Master`, native `WeaponWetness`!).
     Leaves `MI_SB2_GripPanels_2K` 100% untouched for Split-Bolt body native grip panels!
  3. Overwrites `/Game/Weapons/M1911/SplitBolt_20261227/Meshes/SM_M1911_SB2_GripSurface` via GeometryScript:
       - Non-Nanite, 4 explicit LODs `[1.00, 0.50, 0.24, 0.10]` (`[1.00, 0.22, 0.08, 0.03]`), 0 collisions, 1 slot
       - `FullPrecisionUVs=True`, `HighPrecisionTangentBasis=True`, `recompute_normals=False`, `recompute_tangents=True`
  4. Copies & imports dual-format Gunsmith/Inventory icons (`ue_m1911_reargrip_m1911_sb2_grip` 1024^2 + 1254^2 FramedFirearms).
  5. Writes cold-readback receipt `grip_v2_import_receipt.json` (`PASS: true`).
"""
import json
import shutil
import sys
from pathlib import Path
import unreal as u

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
import step5_import_ue5_pistol_grips as imp

ROOT      = Path(r"D:\FPS3D\FPSGAME")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\GripV2_20261228")
TEX_SRC   = PROD_ROOT / "Textures_4K"
ICON_SRC  = PROD_ROOT / "IconsOut"
GAME_ICON_DIR   = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913"
GAME_FRAMED_DIR = GAME_ICON_DIR / "FramedFirearms"

imp.REV_TAG = "M1911SplitBolt_GripV2_20261228"

E   = u.EditorAssetLibrary
AT  = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary

master = u.load_asset("/Game/Weapons/RearGripUGR2/Materials/M_UGR2_Guard_Master")
assert master is not None, "Missing M_UGR2_Guard_Master"

tex_dir = "/Game/Weapons/M1911/SplitBolt_20261227/Textures"
mat_dir = "/Game/Weapons/M1911/SplitBolt_20261227/Materials"

# Import dedicated 4K textures with high-precision TC_BC7 on BaseColor for razor-sharp forged carbon & diamond micro-relief!
t_bc  = imp.import_pbr_tex(TEX_SRC / "T_M1911_SB2_GripV2_BaseColor_4K.png", tex_dir, "T_SB2_GripSurface_V2_BC_4K",  "BC",  4096)
t_bc.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
assert E.save_loaded_asset(t_bc, False), "Failed saving TC_BC7 BaseColor"

t_orm = imp.import_pbr_tex(TEX_SRC / "T_M1911_SB2_GripV2_ORM_4K.png",       tex_dir, "T_SB2_GripSurface_V2_ORM_4K", "ORM", 4096)
t_n   = imp.import_pbr_tex(TEX_SRC / "T_M1911_SB2_GripV2_NormalDX_4K.png",  tex_dir, "T_SB2_GripSurface_V2_N_4K",   "N",   4096)

mi_name = "MI_SB2_GripSurface_V2_4K"
mi_path = f"{mat_dir}/{mi_name}"
mi = u.load_asset(mi_path) if E.does_asset_exist(mi_path) else AT.create_asset(
    mi_name, mat_dir, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
)
assert mi is not None, f"Failed creating {mi_path}"
MEL.set_material_instance_parent(mi, master)
MEL.set_material_instance_texture_parameter_value(mi, u.Name("BaseColorMap"), t_bc)
MEL.set_material_instance_texture_parameter_value(mi, u.Name("ORMMap"),       t_orm)
MEL.set_material_instance_texture_parameter_value(mi, u.Name("NormalMap"),    t_n)
MEL.update_material_instance(mi)
E.set_metadata_tag(mi, "PistolGripRev", imp.REV_TAG)
assert E.save_loaded_asset(mi, False), f"Save failed on {mi_path}"
sp = [str(n) for n in MEL.get_scalar_parameter_names(mi)]
assert "WeaponWetness" in sp, f"Missing WeaponWetness on {mi_path}!"
u.log(f"MI_V2_OK {mi_path} WeaponWetness=True")

# Overwrite SM_M1911_SB2_GripSurface cleanly via GeometryScript (4 LODs, Non-Nanite, 0 collisions, 1 slot)
sm_rec = imp.import_grip_sm(
    PROD_ROOT / "SM_M1911_SB2_GripSurface_V2_LowPoly.bin",
    "/Game/Weapons/M1911/SplitBolt_20261227/Meshes/SM_M1911_SB2_GripSurface",
    mi,
    "M_SB2_GripSurface",
)

# Re-import dual-format icons (raw 1024^2 + FramedFirearms 1254^2)
ref_tex = u.load_asset("/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/muzzle_brake")
ref_comp = ref_tex.get_editor_property("compression_settings") if ref_tex else u.TextureCompressionSettings.TC_EDITOR_ICON
ref_grp  = ref_tex.get_editor_property("lod_group") if ref_tex else u.TextureGroup.TEXTUREGROUP_UI
ref_mip  = ref_tex.get_editor_property("mip_gen_settings") if ref_tex else u.TextureMipGenSettings.TMGS_NO_MIPMAPS

stem = "ue_m1911_reargrip_m1911_sb2_grip"
icon_recs = []
for sub, dest_ue, game_dir in [
    ("",               "/Game/ColdSteelData/AttachmentIcons20260913",                GAME_ICON_DIR),
    ("FramedFirearms", "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", GAME_FRAMED_DIR),
]:
    src_png = (ICON_SRC / sub / f"{stem}.png") if sub else (ICON_SRC / f"{stem}.png")
    assert src_png.is_file(), f"Missing icon PNG: {src_png}"
    dst_png = game_dir / f"{stem}.png"
    shutil.copy2(src_png, dst_png)
    task = u.AssetImportTask()
    task.set_editor_property("filename", str(dst_png))
    task.set_editor_property("destination_path", dest_ue)
    task.set_editor_property("destination_name", stem)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    AT.import_asset_tasks([task])
    t = u.load_asset(f"{dest_ue}/{stem}")
    assert t is not None, f"Failed importing icon {dest_ue}/{stem}"
    t.set_editor_property("compression_settings", ref_comp)
    t.set_editor_property("lod_group", ref_grp)
    t.set_editor_property("mip_gen_settings", ref_mip)
    t.set_editor_property("srgb", True)
    t.set_editor_property("never_stream", True)
    assert E.save_loaded_asset(t, False)
    icon_recs.append({"pkg": f"{dest_ue}/{stem}", "sz": [int(t.blueprint_get_size_x()), int(t.blueprint_get_size_y())]})

receipt = {
    "PASS": True,
    "mesh": sm_rec,
    "material": mi_path,
    "textures": [
        f"{tex_dir}/T_SB2_GripSurface_V2_BC_4K",
        f"{tex_dir}/T_SB2_GripSurface_V2_ORM_4K",
        f"{tex_dir}/T_SB2_GripSurface_V2_N_4K",
    ],
    "icons": icon_recs,
}
(PROD_ROOT / "grip_v2_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
u.log(f"STEP9D_SB2_GRIP_V2_UE5_IMPORT_OK lods={sm_rec['lods']}")
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
