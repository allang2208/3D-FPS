r"""Step 4 — UE 5.8 -NullRHI Formal Asset Importer for M1911 Grip Surface V3!

Imports in-place (preserving ALL existing UE package paths inside AlwaysCook!):
  1. 9 x 4K PBR textures (`T_M1911_Grip_{Granular,Diamond,QuickDot}_V2_{BC,ORM,N}` — TC_DEFAULT/TC_MASKS/TC_NORMALMAP flip_green=False, NeverStream=False)
  2. Updates 3 x MaterialInstanceConstant (`MI_M1911_Grip_{Granular,Diamond,QuickDot}_V2`, parent `M_UGR2_Guard_Master`, native `WeaponWetness`)
  3. Overwrites `/Game/Weapons/PistolGripSurface20260927/M1911/SM_M1911_GripSurface` (Non-Nanite, 4 explicit LODs, 0 collisions, 1 slot, FullPrecisionUVs + HighPrecisionTangentBasis)
  4. Copies & re-imports 6 dual-format M1911 grip icons (`1024^2` raw + `1254^2` FramedFirearms, PNG + .uasset)
  5. Writes receipt `ue5_import_receipt.json` (`PASS: true`).
"""
import json, shutil, sys
from pathlib import Path
import unreal as u

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
import step5_import_ue5_pistol_grips as imp

ROOT      = Path(r"D:\FPS3D\FPSGAME")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911GripUpgradeV3_20261227\Model_V3")
ICON_SRC  = PROD_ROOT / "IconsOut"
GAME_ICON_DIR   = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913"
GAME_FRAMED_DIR = GAME_ICON_DIR / "FramedFirearms"

imp.REV_TAG = "M1911GripUpgradeV3_20261227"

E  = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()

master = u.load_asset("/Game/Weapons/RearGripUGR2/Materials/M_UGR2_Guard_Master")
assert master is not None, "Missing M_UGR2_Guard_Master"

mat_dir = "/Game/Weapons/PistolGripSurface20260927/MaterialsV2"
tex_dir = "/Game/Weapons/PistolGripSurface20260927/TexturesV2"

mis = {}
for suf in ("Granular", "Diamond", "QuickDot"):
    mis[suf] = imp.create_or_update_mi(
        master, mat_dir, f"MI_M1911_Grip_{suf}_V2",
        tex_dir, f"T_M1911_Grip_{suf}_V2",
        PROD_ROOT / "Textures" / suf, f"M1911_Grip_{suf}_V3",
    )

sm_rec = imp.import_grip_sm(
    PROD_ROOT / "M1911_GripSurface_V3_LowPoly.bin",
    "/Game/Weapons/PistolGripSurface20260927/M1911/SM_M1911_GripSurface",
    mis["Diamond"],
    "M_M1911_GripSurface_V3",
)

# Re-import 6 dual-format M1911 grip icons (PNG + .uasset)
ref_tex = u.load_asset("/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/muzzle_brake")
ref_comp = ref_tex.get_editor_property("compression_settings") if ref_tex else u.TextureCompressionSettings.TC_EDITOR_ICON
ref_grp  = ref_tex.get_editor_property("lod_group") if ref_tex else u.TextureGroup.TEXTUREGROUP_UI
ref_mip  = ref_tex.get_editor_property("mip_gen_settings") if ref_tex else u.TextureMipGenSettings.TMGS_NO_MIPMAPS

icon_recs = []
for stem in (
    "ue_m1911_reargrip_pistol_grip_granular",
    "ue_m1911_reargrip_pistol_grip_diamond",
    "ue_m1911_reargrip_pistol_grip_quickdot",
):
    for sub, dest_ue, game_dir in [
        ("",               "/Game/ColdSteelData/AttachmentIcons20260913",                GAME_ICON_DIR),
        ("FramedFirearms", "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", GAME_FRAMED_DIR),
    ]:
        src_png = (ICON_SRC / sub / f"{stem}.png") if sub else (ICON_SRC / f"{stem}.png")
        assert src_png.exists(), f"Missing icon PNG: {src_png}"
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

receipt = {"PASS": True, "mesh": sm_rec, "materials": list(mis.keys()), "icons": icon_recs}
(PROD_ROOT / "ue5_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log("STEP4_M1911_GRIP_V3_UE5_IMPORT_OK")
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
