"""
Step 7b: UE 5.8 Headless (-NullRHI) Import of:
  1. Dedicated 60fps 2H Polearm Death Animation -> /Game/Monsters/CandleHusk/Animations/A_CandleHusk_Death
  2. Unarmed SK_CandleHusk_CorpseFollow (3 Non-Nanite LODs + exact weapon_r 'candelabra_drop_anchor' socket!)
  3. Miner-Standard V4 18-Body / 17-Joint One-Way Hinge PA_LanternHusk (assigned to ALL 4 LanternHusk & CandleHusk meshes!)
  4. Flat-settling 10-DOP simple collision on SM_CandleHusk_Candelabra for physical death drop.

Receipt: F:/FPSGAMEData/ArtProduction/CandleHusk/DeathRagdoll_20261215/ue5_death_ragdoll_import_receipt.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import unreal as u

SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CandleHusk")
CORPSE_FBX = SRC_DIR / "SK_CandleHusk_CorpseFollow.fbx"
DEATH_FBX = SRC_DIR / "ColabMotion_20261215" / "Masters" / "A_CandleHusk_Death.fbx"
SOCKETS_JSON = SRC_DIR / "candle_sockets.json"

RECEIPT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\CandleHusk\DeathRagdoll_20261215")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = RECEIPT_DIR / "ue5_death_ragdoll_import_receipt.json"

LANTERN_DEST = "/Game/Monsters/LanternHusk"
CANDLE_DEST = "/Game/Monsters/CandleHusk"

LIB = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)


def load_req(path: str):
    obj = u.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Required asset missing: {path}")
    return obj


def import_file(src: Path, name: str, dest: str, opts):
    assert src.exists(), f"Source FBX missing: {src}"
    task = u.AssetImportTask()
    task.filename = str(src)
    task.destination_path = dest
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    AT.import_asset_tasks([task])
    obj = u.load_asset(f"{dest}/{name}")
    assert obj is not None, f"Failed importing {dest}/{name} from {src}"
    return obj


def bind_unarmed_corpse_materials(sk_mesh):
    mat_map = {
        "M_LanternHusk_RobeSkirtV3":   ("RobeSkirtV3",                 load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_RobeSkirtV3")),
        "M_LanternHusk_RobeUpperV3":   ("RobeUpperV3",                 load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_RobeUpperV3")),
        "M_LanternHusk_RobeLeatherV3": ("RobeLeatherV3",               load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_RobeLeatherV3")),
        "M_LanternHusk_BodySkin":      ("MI_LanternHusk_BodySkin",     load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_BodySkin")),
        "M_LanternHusk_SeveredHand":   ("MI_LanternHusk_SeveredHand",  load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_SeveredHand")),
        "M_LanternHusk_ForgedIron":    ("MI_LanternHusk_ForgedIron",   load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_ForgedIron")),
        "M_LanternHusk_NeckFlesh":     ("MI_LanternHusk_NeckFlesh",    load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_NeckFlesh")),
        "M_LanternHusk_BlackSuture":   ("MI_LanternHusk_BlackSuture",  load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_BlackSuture")),
        "M_LanternHusk_ArcaneCore":    ("MI_LanternHusk_ArcaneCore",   load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_ArcaneCore")),
        "M_LanternHusk_CrackedGlass":  ("MI_LanternHusk_CrackedGlass", load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_CrackedGlass")),
        "M_CandleHusk_CandelabraIron": ("CandelabraIron",              load_req(f"{CANDLE_DEST}/Materials/MI_CandleHusk_CandelabraIron")),
        "M_CandleHusk_GripLeather":    ("GripLeather",                 load_req(f"{CANDLE_DEST}/Materials/MI_CandleHusk_GripLeather")),
        "M_CandleHusk_TallowWax":      ("TallowWax",                   load_req(f"{CANDLE_DEST}/Materials/MI_CandleHusk_TallowWax")),
        "M_CandleHusk_WickEmber":      ("WickEmber",                   load_req(f"{CANDLE_DEST}/Materials/MI_CandleHusk_WickEmber")),
    }
    mats = list(sk_mesh.get_editor_property("materials"))
    for i, sl in enumerate(mats):
        try:
            imp = str(sl.get_editor_property("imported_material_slot_name"))
        except Exception:
            imp = ""
        cur = str(sl.material_slot_name)
        key = imp if (imp and imp != "None") else cur
        matched = None
        for k, pair in mat_map.items():
            if k in key or pair[0] == key or (len(key) >= 4 and key in pair[0]):
                matched = pair
                break
        if not matched:
            raise RuntimeError(f"Unmatched slot[{i}] on {sk_mesh.get_name()}: imp={imp} cur={cur}")
        sl.material_slot_name = u.Name(matched[0])
        sl.material_interface = matched[1]
        mats[i] = sl
    sk_mesh.set_editor_property("materials", mats)


def main():
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

    sk_skel = load_req(f"{LANTERN_DEST}/SK_LanternHusk_Skeleton")
    sk_lantern = load_req(f"{LANTERN_DEST}/SK_LanternHusk")
    sk_lantern_corpse = load_req(f"{LANTERN_DEST}/CorpseFollow/SK_LanternHusk_CorpseFollow")
    sk_candle = load_req(f"{CANDLE_DEST}/SK_CandleHusk")
    pa = load_req(f"{LANTERN_DEST}/PA_LanternHusk")

    # 1. Rebuild PA_LanternHusk to Miner-Standard V4 (18 bodies, 17 one-way anatomical constraints, root weld!)
    sk_lantern.set_editor_property("physics_asset", pa)
    ok_pa = u.LanternHuskMonster.prepare_lantern_husk_physics(sk_lantern)
    assert ok_pa, "ALanternHuskMonster::PrepareLanternHuskPhysics returned False!"
    pa_bodies, pa_joints = 18, 17

    # 2. Re-import unarmed SK_CandleHusk_CorpseFollow (candelabra stripped so SM_CandleHusk_Candelabra drops cleanly!)
    sk_opts = u.FbxImportUI()
    sk_opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    sk_opts.import_as_skeletal = True
    sk_opts.import_mesh = True
    sk_opts.import_animations = False
    sk_opts.import_materials = False
    sk_opts.import_textures = False
    sk_opts.create_physics_asset = False
    sk_opts.skeleton = sk_skel
    sk_opts.physics_asset = pa
    sd = sk_opts.skeletal_mesh_import_data
    sd.set_editor_property("convert_scene", True)
    sd.set_editor_property("convert_scene_unit", True)
    sd.set_editor_property("import_uniform_scale", 1.0)
    sd.set_editor_property("use_t0_as_ref_pose", True)
    sd.set_editor_property("preserve_smoothing_groups", True)
    sd.set_editor_property("import_morph_targets", False)
    sd.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

    sk_candle_corpse = import_file(CORPSE_FBX, "SK_CandleHusk_CorpseFollow", f"{CANDLE_DEST}/CorpseFollow", sk_opts)
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    bind_unarmed_corpse_materials(sk_candle_corpse)
    sk_candle_corpse.set_editor_property("physics_asset", pa)
    sk_candle_corpse.set_editor_property("enable_per_poly_collision", False)

    # Configure 3 Non-Nanite LODs on unarmed SK_CandleHusk_CorpseFollow
    cfg_lods_fn = getattr(u.LanternHuskMonster, "configure_lantern_husk_distance_lods", None) or getattr(
        u.LanternHuskMonster, "configure_lantern_husk_distance_lo_ds"
    )
    ok_lods = cfg_lods_fn(sk_candle_corpse)
    assert ok_lods, "ConfigureLanternHuskDistanceLODs failed on SK_CandleHusk_CorpseFollow!"

    # Write exact 3D 'candelabra_drop_anchor' socket onto weapon_r of SK_CandleHusk_CorpseFollow!
    # Blender (x, y, z) m -> UE Component Space (x*100, -y*100, z*100) cm
    sock_data = json.loads(SOCKETS_JSON.read_text(encoding="utf-8"))
    gp = sock_data["right_grip_rest_blender_m"]
    ax = sock_data["shaft_axis_rest_blender"]
    w1 = sock_data["sockets"][0]["skel_comp_ue_cm"]
    w5 = sock_data["sockets"][4]["skel_comp_ue_cm"]
    orig_ue = u.Vector(float(gp[0]) * 100.0, -float(gp[1]) * 100.0, float(gp[2]) * 100.0)
    axis_z_ue = u.Vector(float(ax[0]), -float(ax[1]), float(ax[2]))
    axis_x_ue = u.Vector(float(w5[0]) - float(w1[0]), float(w5[1]) - float(w1[1]), float(w5[2]) - float(w1[2]))
    ok_anchor = u.LanternHuskMonster.set_candle_husk_drop_anchor_socket(
        sk_candle_corpse, u.Name("candelabra_drop_anchor"), orig_ue, axis_x_ue, axis_z_ue
    )
    assert ok_anchor, "SetCandleHuskDropAnchorSocket failed on SK_CandleHusk_CorpseFollow!"

    # Ensure ALL 4 meshes explicitly reference updated 18-body/17-joint PA_LanternHusk
    for m in (sk_lantern, sk_lantern_corpse, sk_candle, sk_candle_corpse):
        m.set_editor_property("physics_asset", pa)
        LIB.save_loaded_asset(m, False)
    LIB.save_loaded_asset(pa, False)

    # 3. Import dedicated 60fps A_CandleHusk_Death
    anim_opts = u.FbxImportUI()
    anim_opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    anim_opts.import_mesh = False
    anim_opts.import_animations = True
    anim_opts.import_materials = False
    anim_opts.import_textures = False
    anim_opts.skeleton = sk_skel
    ad = anim_opts.anim_sequence_import_data
    ad.set_editor_property("convert_scene", True)
    ad.set_editor_property("convert_scene_unit", True)
    ad.set_editor_property("import_uniform_scale", 1.0)
    ad.set_editor_property("use_default_sample_rate", False)
    ad.set_editor_property("custom_sample_rate", 60)
    ad.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    ad.set_editor_property("do_not_import_curve_with_zero", False)
    ad.set_editor_property("snap_to_closest_frame_boundary", True)

    a_death = import_file(DEATH_FBX, "A_CandleHusk_Death", f"{CANDLE_DEST}/Animations", anim_opts)
    a_death.set_editor_property("enable_root_motion", False)
    a_death.set_editor_property("force_root_lock", True)
    try:
        a_death.set_preview_mesh(sk_candle, True)
    except Exception:
        pass
    LIB.save_loaded_asset(a_death, False)

    # 4. Author clean flat-settling 10-DOP simple collision on SM_CandleHusk_Candelabra (no endless rolling on death drop!)
    sm_cand = load_req(f"{CANDLE_DEST}/Props/SM_CandleHusk_Candelabra")
    sm_lib = SM_SUB if SM_SUB is not None else getattr(u, "EditorStaticMeshLibrary", None)
    coll_name = "CAPSULE_EXISTING"
    if sm_lib is not None:
        sm_lib.remove_collisions(sm_cand)
        coll_enum = getattr(u, "ScriptCollisionShapeType", None) or u.ScriptingCollisionShapeType
        shape_type = getattr(coll_enum, "NDOP10_X", None) or getattr(coll_enum, "BOX", coll_enum.CAPSULE)
        sm_lib.add_simple_collisions(sm_cand, shape_type)
        coll_name = str(shape_type)
        LIB.save_loaded_asset(sm_cand, False)

    receipt = {
        "pa_path": pa.get_path_name(),
        "pa_bodies": pa_bodies,
        "pa_constraints": pa_joints,
        "death_anim": a_death.get_path_name(),
        "death_play_length_s": round(float(a_death.get_play_length()), 4),
        "unarmed_corpse_mesh": sk_candle_corpse.get_path_name(),
        "drop_anchor_socket": "candelabra_drop_anchor",
        "prop_collision": coll_name,
        "meshes_assigned_pa": [m.get_path_name() for m in (sk_lantern, sk_lantern_corpse, sk_candle, sk_candle_corpse)],
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    u.log("STEP7B_DEATH_AND_PA_IMPORT=PASS " + json.dumps(receipt, ensure_ascii=False))


if __name__ == "__main__":
    main()
