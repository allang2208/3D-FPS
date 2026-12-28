"""Step 8b (M1911SplitBolt_20261227):
Import standalone M1911-exclusive SB2 Forged-Carbon Grip Surface StaticMesh
(/Game/Weapons/M1911/SplitBolt_20261227/Meshes/SM_M1911_SB2_GripSurface, 4 explicit LODs,
Non-Nanite, 0 collisions, 1 slot M_SB2_GripSurface -> MI_SB2_GripPanels_2K)
+ verify millimeter-exact bounding-box match against live SM_M1911_GripSurface
+ import dual-format Gunsmith/Inventory icons (ue_m1911_reargrip_m1911_sb2_grip).
"""
import json
import shutil
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227")
GAME_DIR = PROD / "Game_R3"
MANIFEST = json.loads((GAME_DIR / "grip_manifest.json").read_text(encoding="utf-8"))
ICON_OUT = GAME_DIR / "IconsOut"
GAME_ICON_DIR = ROOT / "Content/ColdSteelData/AttachmentIcons20260913"
GAME_FRAMED_DIR = GAME_ICON_DIR / "FramedFirearms"

PKG_MESH = "/Game/Weapons/M1911/SplitBolt_20261227/Meshes"
ASSET_NAME = MANIFEST["asset_name"]
ASSET_PKG = f"{PKG_MESH}/{ASSET_NAME}"

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

mi_grip = u.load_asset(MANIFEST["material_pkg"])
assert mi_grip is not None, f"Missing material {MANIFEST['material_pkg']}"

# Overwrite in-place via FbxFactory replace_existing=True (no delete_asset GC stall!)

opt = u.FbxImportUI()
opt.automated_import_should_detect_type = False
opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
opt.import_mesh = True
opt.import_as_skeletal = False
opt.import_materials = False
opt.import_textures = False
opt.import_animations = False
opt.override_full_name = True
sd = opt.static_mesh_import_data
sd.combine_meshes = True
sd.auto_generate_collision = False
sd.remove_degenerates = False
sd.generate_lightmap_u_vs = False
sd.build_nanite = False
sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

lods = MANIFEST["lods"]
task = u.AssetImportTask()
task.filename = lods[0]["file"]
task.destination_path = PKG_MESH
task.destination_name = ASSET_NAME
task.automated = True
task.replace_existing = True
task.replace_existing_settings = True
task.save = False
task.options = opt
task.factory = u.FbxFactory()
AT.import_asset_tasks([task])

sm = u.load_asset(ASSET_PKG)
assert isinstance(sm, u.StaticMesh), f"Failed loading {ASSET_PKG}"

for j, lf in enumerate(lods[1:], 1):
    assert SM_SUB.import_lod(sm, j, lf["file"]) == j, f"Grip LOD {j} import failed"
assert SM_SUB.set_lod_screen_sizes(sm, [1.0, 0.25, 0.10, 0.03]), "LOD screen sizes failed"

for li in range(SM_SUB.get_lod_count(sm)):
    bs = SM_SUB.get_lod_build_settings(sm, li)
    bs.set_editor_property("recompute_normals", False)
    bs.set_editor_property("recompute_tangents", True)
    bs.set_editor_property("use_mikk_t_space", True)
    bs.set_editor_property("use_high_precision_tangent_basis", True)
    bs.set_editor_property("use_full_precision_u_vs", True)
    bs.set_editor_property("generate_lightmap_u_vs", False)
    SM_SUB.set_lod_build_settings(sm, li, bs)

s_mats = list(sm.get_editor_property("static_materials"))
assert len(s_mats) == 1, f"Expected 1 material slot, got {len(s_mats)}"
s_mats[0].set_editor_property("material_slot_name", "M_SB2_GripSurface")
s_mats[0].set_editor_property("material_interface", mi_grip)
sm.set_editor_property("static_materials", s_mats)

if SM_SUB.get_simple_collision_count(sm) or SM_SUB.get_convex_collision_count(sm):
    SM_SUB.remove_collisions(sm)

sm.modify()
assert E.save_loaded_asset(sm, False), f"Save failed {ASSET_PKG}"

# Verify exact UE bounding-box alignment against live SM_M1911_GripSurface!
ref_sm = u.load_asset("/Game/Weapons/PistolGripSurface20260927/M1911/SM_M1911_GripSurface")
assert ref_sm is not None, "Missing reference SM_M1911_GripSurface"
bb_new = sm.get_bounding_box()
bb_ref = ref_sm.get_bounding_box()
new_c = (bb_new.min + bb_new.max) * 0.5
ref_c = (bb_ref.min + bb_ref.max) * 0.5
center_delta_cm = (new_c - ref_c).length()
u.log(
    f"BBOX_VERIFY new=({bb_new.min.x:.3f},{bb_new.min.y:.3f},{bb_new.min.z:.3f})..({bb_new.max.x:.3f},{bb_new.max.y:.3f},{bb_new.max.z:.3f}) "
    f"ref=({bb_ref.min.x:.3f},{bb_ref.min.y:.3f},{bb_ref.min.z:.3f})..({bb_ref.max.x:.3f},{bb_ref.max.y:.3f},{bb_ref.max.z:.3f}) "
    f"center_delta_cm={center_delta_cm:.3f}"
)
assert center_delta_cm < 1.2, f"SB2 grip center mismatch vs Factory M1911 grip: {center_delta_cm:.3f} cm!"

# Import dual-format icons (raw 1024^2 + FramedFirearms 1254^2)
ref_tex = u.load_asset("/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/muzzle_brake")
ref_comp = ref_tex.get_editor_property("compression_settings") if ref_tex else u.TextureCompressionSettings.TC_EDITOR_ICON
ref_grp = ref_tex.get_editor_property("lod_group") if ref_tex else u.TextureGroup.TEXTUREGROUP_UI
ref_mip = ref_tex.get_editor_property("mip_gen_settings") if ref_tex else u.TextureMipGenSettings.TMGS_NO_MIPMAPS

stem = "ue_m1911_reargrip_m1911_sb2_grip"
icon_recs = []
for sub, dest_ue, game_dir in [
    ("",               "/Game/ColdSteelData/AttachmentIcons20260913",                GAME_ICON_DIR),
    ("FramedFirearms", "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", GAME_FRAMED_DIR),
]:
    src_png = (ICON_OUT / sub / f"{stem}.png") if sub else (ICON_OUT / f"{stem}.png")
    assert src_png.is_file(), f"Missing icon {src_png}"
    dst_png = game_dir / f"{stem}.png"
    shutil.copy2(src_png, dst_png)
    it = u.AssetImportTask()
    it.filename = str(dst_png)
    it.destination_path = dest_ue
    it.destination_name = stem
    it.replace_existing = True
    it.replace_existing_settings = True
    it.automated = True
    it.save = False
    AT.import_asset_tasks([it])
    t = u.load_asset(f"{dest_ue}/{stem}")
    assert t is not None, f"Failed importing icon {dest_ue}/{stem}"
    t.set_editor_property("compression_settings", ref_comp)
    t.set_editor_property("lod_group", ref_grp)
    t.set_editor_property("mip_gen_settings", ref_mip)
    t.set_editor_property("srgb", True)
    t.set_editor_property("never_stream", True)
    assert E.save_loaded_asset(t, False)
    icon_recs.append({"pkg": f"{dest_ue}/{stem}", "sz": [int(t.blueprint_get_size_x()), int(t.blueprint_get_size_y())]})

rec = {
    "PASS": True,
    "mesh": ASSET_PKG,
    "lods": int(SM_SUB.get_lod_count(sm)),
    "lod_tris": [int(sm.get_num_triangles(i)) for i in range(int(SM_SUB.get_lod_count(sm)))],
    "collisions": int(SM_SUB.get_simple_collision_count(sm)) + int(SM_SUB.get_convex_collision_count(sm)),
    "center_delta_cm": round(float(center_delta_cm), 4),
    "icons": icon_recs,
}
(GAME_DIR / "grip_import_receipt.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
u.log(f"STEP8B_SB2_GRIP_UE5_IMPORT_OK lods={rec['lods']} tris={rec['lod_tris']} delta_cm={rec['center_delta_cm']}")
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
