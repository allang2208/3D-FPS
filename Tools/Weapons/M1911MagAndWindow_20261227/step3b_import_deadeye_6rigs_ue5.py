"""Step 3B (M1911MagAndWindow_20261227):
Fresh-import all 6 upgraded 19.2-deg Deadeye Bounty SkeletalMeshes (delete_asset first so UE 5.8
imports all 40/8 MorphTargets instead of hitting atomic-reimport morph stripping), then audit ALL
assets (3 StaticMeshes, 6 Icons, 6 Split-Bolt rigs, 6 Deadeye Bounty rigs) into ue5_import_receipt.json.
"""
import json
from pathlib import Path
import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911MagAndWindow_20261227")
DE_FBX_SRC = PROD / "FBX_Deadeye_Upgraded"

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
DEFAULT_WEAPON_LOD = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")


def bone_names(mesh):
    act = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    c = act.skeletal_mesh_component
    c.set_skeletal_mesh_asset(mesh)
    names = [str(c.get_bone_name(i)) for i in range(int(c.get_num_bones()))]
    ACT_SUB.destroy_actor(act)
    return names


de_mat_root = "/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials"
M_ext_steel = u.load_asset("/Game/Weapons/M1911/PolymerMag_20261227/Materials/M_M1911_ExtMag_Steel")
DE_OVERRIDES = {
    "M_N9_Crown": u.load_asset(f"{de_mat_root}/MI_N9DE_Crown"),
    "M_N9_Chassis": u.load_asset(f"{de_mat_root}/MI_N9DE_Chassis"),
    "M_N9_Walnut": u.load_asset(f"{de_mat_root}/MI_N9DE_Ivory"),
    "M_N9_Magazine": M_ext_steel,
    "M_N9_DeadeyePips": u.load_asset(f"{de_mat_root}/M_N9DE_TallyPips"),
}
assert all(v is not None for v in DE_OVERRIDES.values()), "Missing Deadeye material"

DE_SPECS = [
    ("SK_N9_DeadeyeBounty_Manny",       "/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny"),
    ("SK_N9_DeadeyeBounty_Left",        "/Game/Weapons/PistolFamily/R3/M1911/Left/SK_N9_Manny"),
    ("SK_Dual_N9_DeadeyeBounty_r",      "/Game/Weapons/PistolFamily/R3/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_DeadeyeBounty_l",      "/Game/Weapons/PistolFamily/R3/M1911/l/SK_Dual_N9_l"),
    ("SK_Dual_N9_DeadeyeBounty_MW19_r", "/Game/Weapons/DualAkimboMW19_20261220/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_DeadeyeBounty_MW19_l", "/Game/Weapons/DualAkimboMW19_20261220/M1911/l/SK_Dual_N9_l"),
]

dest_dir = "/Game/Weapons/M1911/DeadeyeBounty_20261227"
for dest_name, ref_path in DE_SPECS:
    fbx_path = DE_FBX_SRC / f"{dest_name}.fbx"
    assert fbx_path.is_file(), fbx_path
    ref = u.load_asset(ref_path)
    skel = ref.get_editor_property("skeleton")
    dest_pkg = f"{dest_dir}/{dest_name}"
    if E.does_asset_exist(dest_pkg):
        E.delete_asset(dest_pkg)

    opts = u.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_animations", False)
    opts.set_editor_property("create_physics_asset", False)
    opts.set_editor_property("skeleton", skel)
    so = opts.skeletal_mesh_import_data
    so.set_editor_property("import_morph_targets", True)
    so.set_editor_property("update_skeleton_reference_pose", False)
    so.set_editor_property("preserve_smoothing_groups", True)
    so.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    task = u.AssetImportTask()
    task.set_editor_property("filename", str(fbx_path))
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sk = u.load_asset(dest_pkg)
    assert isinstance(sk, u.SkeletalMesh), dest_pkg
    sk.set_editor_property("lod_settings", ref.get_editor_property("lod_settings") or DEFAULT_WEAPON_LOD)
    for prop in ("physics_asset", "post_process_anim_blueprint"):
        if ref.get_editor_property(prop) is not None:
            sk.set_editor_property(prop, ref.get_editor_property(prop))
    sk.set_editor_property("positive_bounds_extension", ref.get_editor_property("positive_bounds_extension"))
    sk.set_editor_property("negative_bounds_extension", ref.get_editor_property("negative_bounds_extension"))

    ref_mats = {str(m.material_slot_name): m.material_interface for m in ref.materials}
    mats = list(sk.materials)
    for i, m in enumerate(mats):
        sn = str(m.material_slot_name)
        if sn in DE_OVERRIDES:
            m.material_interface = DE_OVERRIDES[sn]
        elif sn in ref_mats:
            m.material_interface = ref_mats[sn]
        mats[i] = m
    sk.set_editor_property("materials", mats)
    if int(SK_SUB.get_lod_count(sk)) < 4:
        SK_SUB.regenerate_lod(sk, 4, True)
    assert E.save_loaded_asset(sk, False)

    got_b = bone_names(sk); ref_b = bone_names(ref)
    bad001 = [b for b in got_b if b.endswith("_001")]
    morphs = len(sk.get_all_morph_target_names())
    ref_morphs = len(ref.get_all_morph_target_names())
    assert got_b == ref_b, f"Bone mismatch {dest_name}"
    assert not bad001, f"Bad _001 bones {dest_name}: {bad001}"
    assert morphs == ref_morphs, f"Morph mismatch {dest_name}: {morphs} vs {ref_morphs}"
    u.log(f"DE_SK_IMPORT_OK {dest_name} bones={len(got_b)} morphs={morphs} lods={int(SK_SUB.get_lod_count(sk))}")

# Full audit receipt across all static meshes, icons, Split-Bolt rigs, and Deadeye Bounty rigs!
receipt = {"rev": "M1911MagAndWindow_20261227", "static_meshes": {}, "skeletal": {}, "icons": [], "errors": []}
for pkg in (
    "/Game/Weapons/PistolFamily/R3/M1911/SM_M1911_Ext",
    "/Game/Weapons/M1911/PolymerMag_20261227/Meshes/SM_M1911_Polymer_Standard",
    "/Game/Weapons/M1911/PolymerMag_20261227/Meshes/SM_M1911_Polymer_Long",
):
    sm = u.load_asset(pkg)
    assert isinstance(sm, u.StaticMesh), pkg
    receipt["static_meshes"][sm.get_name()] = {
        "pkg": sm.get_path_name(),
        "lods": int(SM_SUB.get_lod_count(sm)),
        "nanite": bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled")),
        "slots": [f"{m.material_slot_name} -> {m.material_interface.get_path_name()}" for m in sm.static_materials],
    }

for stem in ("ue_m1911_magazine_ext_mag", "ue_m1911_magazine_m1911_polymer_mag", "ue_m1911_magazine_m1911_polymer_ext_mag"):
    for pdir in ("/Game/ColdSteelData/AttachmentIcons20260913", "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms"):
        tx = u.load_asset(f"{pdir}/{stem}")
        assert isinstance(tx, u.Texture2D), f"{pdir}/{stem}"
        receipt["icons"].append(tx.get_path_name())

ALL_SK = [
    ("/Game/Weapons/M1911/SplitBolt_20261227", "SK_N9_SplitBolt_Manny", "/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny"),
    ("/Game/Weapons/M1911/SplitBolt_20261227", "SK_N9_SplitBolt_Left", "/Game/Weapons/PistolFamily/R3/M1911/Left/SK_N9_Manny"),
    ("/Game/Weapons/M1911/SplitBolt_20261227", "SK_Dual_N9_SplitBolt_r", "/Game/Weapons/PistolFamily/R3/M1911/r/SK_Dual_N9_r"),
    ("/Game/Weapons/M1911/SplitBolt_20261227", "SK_Dual_N9_SplitBolt_l", "/Game/Weapons/PistolFamily/R3/M1911/l/SK_Dual_N9_l"),
    ("/Game/Weapons/M1911/SplitBolt_20261227", "SK_Dual_N9_SplitBolt_MW19_r", "/Game/Weapons/DualAkimboMW19_20261220/M1911/r/SK_Dual_N9_r"),
    ("/Game/Weapons/M1911/SplitBolt_20261227", "SK_Dual_N9_SplitBolt_MW19_l", "/Game/Weapons/DualAkimboMW19_20261220/M1911/l/SK_Dual_N9_l"),
] + [(dest_dir, n, r) for n, r in DE_SPECS]

for pdir, name, ref_p in ALL_SK:
    sk = u.load_asset(f"{pdir}/{name}")
    ref = u.load_asset(ref_p)
    assert isinstance(sk, u.SkeletalMesh), f"{pdir}/{name}"
    gb, rb = bone_names(sk), bone_names(ref)
    bad001 = [b for b in gb if b.endswith("_001")]
    m_got = len(sk.get_all_morph_target_names())
    m_ref = len(ref.get_all_morph_target_names())
    assert gb == rb and not bad001 and m_got == m_ref, (name, len(gb), len(rb), bad001, m_got, m_ref)
    receipt["skeletal"][name] = {
        "pkg": sk.get_path_name(),
        "bones": len(gb),
        "morphs": m_got,
        "lods": int(SK_SUB.get_lod_count(sk)),
        "bad_001": bad001,
        "slots": [str(m.material_slot_name) for m in sk.materials],
    }

(PROD / "ue5_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log("STEP3B_ALL_12_RIGS_AND_MAGS_AUDIT_COMPLETE")
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
