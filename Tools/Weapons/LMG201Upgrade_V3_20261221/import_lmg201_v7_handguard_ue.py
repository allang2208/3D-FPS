r"""Targeted Live-Editor MCP / Headless Importer for QJB-201 V7 (Delta Force CNC Handguard + Vented Heatshield + Upgraded Set 3/4 4K PBR).
Updates ONLY the 7 modified packages in-place (preserving exact 17 slots, SK_LMG201_FeedSkeleton, 4 LODs & all live refs!):
  - 3x 4K textures: /Game/Weapons/LMG201Upgrade_20261221/Textures/T_LMG201_V3_Receiver_{BaseColor,NormalDX,ORM}_4K
  - 3x 4K textures: /Game/Weapons/LMG201Upgrade_20261221/Textures/T_LMG201_V3_BarrelHandguard_{BaseColor,NormalDX,ORM}_4K
  - 1x 17-slot 4-LOD SkeletalMesh: /Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10
"""
import json
from pathlib import Path
import unreal as u

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_V3_20261221")
TEX_SRC  = PROD_DIR / "Textures"
FBX_SK   = PROD_DIR / "SK_LMG201_Cover10_V3.fbx"
OUT_REC  = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_V3_20261221\lmg201_v7_handguard_import_receipt.json")
OUT_REC.parent.mkdir(parents=True, exist_ok=True)

TEX_DST   = "/Game/Weapons/LMG201Upgrade_20261221/Textures"
MAT_BASE  = "/Game/Weapons/LMG201Upgrade_20261221/Materials"
SK_PATH   = "/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10"
SKEL_PATH = "/Game/Weapons/LMG201/BeltFeed08/SK_LMG201_FeedSkeleton"
BARE_SKIN = "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9"

EXPECTED_SLOTS = [
    "M_LMG201_MannySkin_0", "M_LMG201_MannySkin_1", "M_LMG201_MannySkin_2",
    "M_LMG201_Receiver", "M_LMG201_HandguardBarrel", "M_LMG201_FactoryMuzzle",
    "M_LMG201_FactoryStock", "M_LMG201_FactoryRearGrip", "M_LMG201_Magazine",
    "M_LMG201_Cloth33__OldBox_Cloth", "M_LMG201_Cloth33__NewBox_Cloth",
    "M_LMG201_Cloth33__OldBelt_B53_Case", "M_LMG201_Cloth33__OldBelt_B53_Copper", "M_LMG201_Cloth33__OldBelt_B53_Link",
    "M_LMG201_Cloth33__NewBelt_B53_Case", "M_LMG201_Cloth33__NewBelt_B53_Copper", "M_LMG201_Cloth33__NewBelt_B53_Link",
]

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

saved = []


def persist(asset):
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())
    saved.append(asset.get_path_name().split(".")[0])


def import_one(src_file, dst_path, dst_name, options=None, factory=None):
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = dst_path
    task.destination_name = dst_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    if options is not None:
        task.options = options
    if factory is not None:
        task.factory = factory
    A.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError(f"Import failed: {src_file}")
    obj = u.load_asset(dst_path + "/" + dst_name)
    if not obj:
        raise RuntimeError(f"Load failed: {dst_path}/{dst_name}")
    return obj


# 1. Re-import 6x 4K textures (Receiver + BarrelHandguard)
tex_rep = {}
for set_name in ("Receiver", "BarrelHandguard"):
    for ch, is_srgb, comp, lod_grp in (
        ("BaseColor", True,  "TC_DEFAULT",   "TEXTUREGROUP_WEAPON"),
        ("NormalDX",  False, "TC_NORMALMAP", "TEXTUREGROUP_WEAPON_NORMAL_MAP"),
        ("ORM",       False, "TC_MASKS",     "TEXTUREGROUP_WEAPON"),
    ):
        tname = f"T_LMG201_V3_{set_name}_{ch}_4K"
        fn = TEX_SRC / set_name / f"{tname}.png"
        assert fn.exists(), f"Missing texture: {fn}"
        t = import_one(fn, TEX_DST, tname)
        t.set_editor_property("srgb", is_srgb)
        t.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, comp))
        t.set_editor_property("lod_group", getattr(u.TextureGroup, lod_grp))
        t.set_editor_property("never_stream", False)
        if ch == "NormalDX":
            t.set_editor_property("flip_green_channel", False)
        persist(t)
        tex_rep[tname] = {
            "w": int(t.blueprint_get_size_x()),
            "h": int(t.blueprint_get_size_y()),
            "never_stream": bool(t.get_editor_property("never_stream")),
        }

# 2. In-place re-import of 17-slot SK_LMG201_Cover10 preserving skeleton, bindings & 4 LODs!
skel = u.load_asset(SKEL_PATH)
bare = u.load_asset(BARE_SKIN)
assert skel is not None and bare is not None and FBX_SK.exists()

opts = u.FbxImportUI()
opts.automated_import_should_detect_type = False
opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
opts.import_mesh = True
opts.import_as_skeletal = True
opts.import_animations = False
opts.import_materials = False
opts.import_textures = False
opts.create_physics_asset = False
opts.reset_to_fbx_on_material_conflict = True
opts.skeleton = skel
sdata = opts.skeletal_mesh_import_data
sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
sdata.set_editor_property("update_skeleton_reference_pose", False)
sdata.set_editor_property("use_t0_as_ref_pose", False)
sdata.set_editor_property("import_morph_targets", False)
sdata.set_editor_property("preserve_smoothing_groups", True)
sdata.set_editor_property("reorder_material_to_fbx_order", True)

sk = import_one(FBX_SK, "/Game/Weapons/LMG201/Cover10", "SK_LMG201_Cover10", options=opts, factory=u.FbxFactory())
assert sk.skeleton == skel, "Skeleton drifted!"
sk_mats = list(sk.get_editor_property("materials"))
actual_names = [str(s.material_slot_name) for s in sk_mats]
assert actual_names == EXPECTED_SLOTS, f"Slot mismatch: {actual_names}"

def lm(name):
    m = u.load_asset(f"{MAT_BASE}/{name}")
    assert m is not None, f"Missing material: {name}"
    return m

BIND = {
    "M_LMG201_MannySkin_0":                 bare,
    "M_LMG201_MannySkin_1":                 bare,
    "M_LMG201_MannySkin_2":                 bare,
    "M_LMG201_Receiver":                    lm("M_LMG201_V3_Receiver"),
    "M_LMG201_HandguardBarrel":             lm("M_LMG201_V3_BarrelHandguard"),
    "M_LMG201_FactoryMuzzle":               lm("M_LMG201_V3_BarrelHandguard"),
    "M_LMG201_FactoryStock":                lm("M_LMG201_V3_FactoryStock"),
    "M_LMG201_FactoryRearGrip":             lm("M_LMG201_V3_FactoryRearGrip"),
    "M_LMG201_Magazine":                    lm("M_LMG201_V3_Magazine40"),
    "M_LMG201_Cloth33__OldBox_Cloth":       lm("M_LMG201_V3_ClothPouch"),
    "M_LMG201_Cloth33__NewBox_Cloth":       lm("M_LMG201_V3_ClothPouch"),
    "M_LMG201_Cloth33__OldBelt_B53_Case":   lm("M_LMG201_26_BeltCase"),
    "M_LMG201_Cloth33__OldBelt_B53_Copper": lm("M_LMG201_26_BeltCopper"),
    "M_LMG201_Cloth33__OldBelt_B53_Link":   lm("M_LMG201_26_BeltLink"),
    "M_LMG201_Cloth33__NewBelt_B53_Case":   lm("M_LMG201_26_BeltCase"),
    "M_LMG201_Cloth33__NewBelt_B53_Copper": lm("M_LMG201_26_BeltCopper"),
    "M_LMG201_Cloth33__NewBelt_B53_Link":   lm("M_LMG201_26_BeltLink"),
}
for i, smat in enumerate(sk_mats):
    smat.material_interface = BIND[str(smat.material_slot_name)]
    sk_mats[i] = smat
sk.set_editor_property("materials", sk_mats)

sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
lod_da = u.load_asset("/Game/Weapons/DA_FactoryWeapon_LOD")
if lod_da:
    sk.set_editor_property("lod_settings", lod_da)
ok_lod = sk_sub.regenerate_lod(sk, new_lod_count=4, regenerate_even_if_imported=True, generate_base_lod=False)
sk_lods = int(sk_sub.get_lod_count(sk))
assert sk_lods == 4, f"Expected 4 SK LODs, got {sk_lods}"
persist(sk)

receipt = {"ok": True, "sk_slots": len(sk_mats), "sk_lods": sk_lods, "textures": tex_rep, "saved": saved}
OUT_REC.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
print("LMG201_V7_HANDGUARD_IMPORT_OK:", json.dumps({"slots": len(sk_mats), "lods": sk_lods, "saved": len(saved)}))
