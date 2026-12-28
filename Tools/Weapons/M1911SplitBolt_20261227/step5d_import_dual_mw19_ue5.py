"""Step 5d (Game R3): Import MW19 Akimbo Dual-Wield SkeletalMeshes SK_Dual_N9_SplitBolt_MW19_{r,l}
bound directly to /Game/Weapons/DualAkimboMW19_20261220/M1911/{r,l}/SK_Dual_N9_{r,l}_Skeleton
so Akimbo dual-wield animations (H.bMW19Akimbo=true) have 100% native skeleton parity alongside
Staff/Blade mixed offhand (SK_Dual_N9_SplitBolt_{r,l} on PistolFamily/R3)!
"""
import json
from pathlib import Path
import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227")
SK_FBX_SRC = PROD / "Game_R3" / "FBX_Skeletal"
REC_PATH = PROD / "Game_R3" / "ue5_import_receipt.json"
receipt = json.loads(REC_PATH.read_text(encoding="utf-8"))

PKG_ROOT = "/Game/Weapons/M1911/SplitBolt_20261227"
PKG_MAT  = f"{PKG_ROOT}/Materials"

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
DEFAULT_WEAPON_LOD = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

mi_main = u.load_asset(f"{PKG_MAT}/MI_SB2_MainBody_4K")
mi_grip = u.load_asset(f"{PKG_MAT}/MI_SB2_GripPanels_2K")
me      = u.load_asset(f"{PKG_MAT}/M_SB2_Emissive")
mo      = u.load_asset(f"{PKG_MAT}/M_SB2_OLED_Display")
mw      = u.load_asset(f"{PKG_MAT}/M_SB2_WitnessGlass")
assert all([mi_main, mi_grip, me, mo, mw]), "Missing Split-Bolt materials!"

SK_OVERRIDE = {
    "M_N9_Crown":         mi_main,
    "M_N9_Chassis":       mi_main,
    "M_N9_Walnut":        mi_grip,
    "M_N9_Magazine":      mi_main,
    "M_SB2_Emissive":     me,
    "M_SB2_OLED_Display": mo,
    "M_SB2_WitnessGlass": mw,
}

def get_bone_names(mesh):
    act = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    c = act.skeletal_mesh_component
    c.set_skeletal_mesh_asset(mesh)
    names = [str(c.get_bone_name(i)) for i in range(int(c.get_num_bones()))]
    ACT_SUB.destroy_actor(act)
    return names

MW19_SPECS = [
    ("SK_Dual_N9_SplitBolt_MW19_r", "SK_Dual_N9_SplitBolt_r.fbx", "/Game/Weapons/DualAkimboMW19_20261220/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_SplitBolt_MW19_l", "SK_Dual_N9_SplitBolt_l.fbx", "/Game/Weapons/DualAkimboMW19_20261220/M1911/l/SK_Dual_N9_l"),
]

for dest, fbx_name, ref_path in MW19_SPECS:
    fbx = SK_FBX_SRC / fbx_name
    assert fbx.is_file(), fbx
    ref = u.load_asset(ref_path)
    assert isinstance(ref, u.SkeletalMesh), ref_path
    skel = ref.get_editor_property("skeleton")
    dest_pkg = f"{PKG_ROOT}/{dest}"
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
    task.set_editor_property("filename", str(fbx))
    task.set_editor_property("destination_path", PKG_ROOT)
    task.set_editor_property("destination_name", dest)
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
    for i, mslot in enumerate(mats):
        sn = str(mslot.material_slot_name)
        mslot.material_interface = SK_OVERRIDE.get(sn, ref_mats.get(sn))
        assert mslot.material_interface is not None, f"{dest} slot[{i}] {sn} has None material!"
    sk.materials = mats

    if int(SK_SUB.get_lod_count(sk)) < 4:
        SK_SUB.regenerate_lod(sk, 4, True)
    assert E.save_loaded_asset(sk, False)

    rb, gb = get_bone_names(ref), get_bone_names(sk)
    morphs = (len(ref.get_all_morph_target_names()), len(sk.get_all_morph_target_names()))
    rec = {
        "pkg": dest_pkg, "ref": ref_path, "skeleton": skel.get_path_name(),
        "bones": [len(rb), len(gb)], "bone_parity": (rb == gb),
        "bad_001": [b for b in gb if b.endswith("_001")],
        "morphs": list(morphs), "lods": int(SK_SUB.get_lod_count(sk)),
        "slots": [str(m.material_slot_name) for m in sk.materials],
        "slot_materials": [m.material_interface.get_path_name() for m in sk.materials],
    }
    assert rec["bone_parity"] and not rec["bad_001"], rec
    assert morphs[0] == morphs[1], rec
    receipt["skeletal"][dest] = rec
    u.log(f"STEP5D_MW19_OK {dest} bones={len(gb)} morphs={morphs} lods={rec['lods']}")

REC_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP5D_DUAL_MW19_ALL_OK")
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
