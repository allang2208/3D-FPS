"""Isolated headless UE 5.8 import for all 3 Pistol Fixes (2026-12-25):
1. G18 Single & Left animations (182 clips): flush 2-hand grip + 1:1 WPN_root idle/planted lock.
2. Pit Viper 2011 SK_PitViper2011_Manny (+N9_DisplayRound 9mm cartridge, +0 slots, +0 MB VRAM) + Single/Left A_PitViper2011_inspect.
3. Dual Pistol Quick Melee (120 clips across all 6 dual pistols): exact 1:1 MW19 79f @ 60Hz = 1.3000s.
"""
from pathlib import Path
import hashlib
import json
import os
import re
import unreal as u

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
WORK = PROJ / "Work/PistolFixes_20261225"
RECEIPT = WORK / "ue_import_receipt.json"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
LIB = u.AnimationLibrary
STATE = dict(saved=[], g18={}, viper={}, dual_melee={}, errors=[])


def record():
    RECEIPT.write_text(json.dumps(STATE, ensure_ascii=False, indent=2), encoding="utf8")


def load(path):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def save(obj):
    pkg = obj.get_path_name().split(".")[0]
    if not u.EditorLoadingAndSavingUtils.save_packages([obj.get_outermost()], False):
        raise RuntimeError(f"Failed to save: {obj.get_path_name()}")
    if pkg not in STATE["saved"]:
        STATE["saved"].append(pkg)


def import_file(path, folder, name, options):
    task = u.AssetImportTask()
    task.filename = str(path)
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = options
    task.factory = u.FbxFactory()
    A.import_asset_tasks([task])
    return load(f"{folder}/{name}")


def fbx_options(skeletal):
    o = u.FbxImportUI()
    o.automated_import_should_detect_type = False
    o.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH if skeletal else u.FBXImportType.FBXIT_ANIMATION
    o.import_as_skeletal = True
    o.import_mesh = skeletal
    o.import_animations = not skeletal
    o.import_materials = False
    o.import_textures = False
    o.create_physics_asset = False
    return o


def capture_float_curves(clip):
    """Capture all existing float/morph curves on a UAnimSequence before re-import so nothing is ever lost."""
    saved_curves = {}
    if not clip:
        return saved_curves
    try:
        names = LIB.get_animation_curve_names(clip, u.RawCurveTrackTypes.RCT_FLOAT)
        for cname in names:
            cstr = str(cname)
            times, vals = LIB.get_float_keys(clip, cname)
            if len(times):
                saved_curves[cstr] = ([float(t) for t in times], [float(v) for v in vals])
    except Exception as ex:
        u.log_warning(f"capture_float_curves fallback on {clip.get_name()}: {ex}")
    return saved_curves


def restore_float_curves(clip, skeleton, curves):
    if not curves:
        return 0
    restored = 0
    for cname, (times, vals) in curves.items():
        if LIB.does_curve_exist(clip, cname, u.RawCurveTrackTypes.RCT_FLOAT):
            LIB.remove_curve(clip, cname)
        LIB.add_curve(clip, cname)
        LIB.add_float_curve_keys(clip, cname, times, vals)
        if hasattr(skeleton, "set_curve_meta_data_morph_target"):
            skeleton.set_curve_meta_data_morph_target(cname, True)
        restored += 1
    return restored


def import_g18(compression):
    print("=== [1/3] Importing G18 Single & Left fixed animations (182 clips) ===", flush=True)
    base_ns = "/Game/Weapons/G18/X13_R2_20261218"
    for side in ("Single", "Left"):
        src_dir = WORK / "G18/Export" / side
        plan = json.loads((src_dir / "Motion.json").read_text(encoding="utf8"))
        folder = f"{base_ns}/{side}"
        sk = load(f"{folder}/SK_G18_Manny")
        count = 0
        for key, meta in plan["animations"].items():
            pkg = f"{folder}/Animations/{key}"
            existing_clip = u.load_asset(pkg) if E.does_asset_exist(pkg) else None
            prev_curves = capture_float_curves(existing_clip)

            fbx_p = src_dir / "Animations" / f"{key}.fbx"
            opt = fbx_options(False)
            opt.skeleton = sk.skeleton
            imp = opt.anim_sequence_import_data
            imp.set_editor_property("use_default_sample_rate", False)
            imp.set_editor_property("custom_sample_rate", int(meta["fps"]))
            imp.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
            clip = import_file(fbx_p, f"{folder}/Animations", key, opt)
            clip.set_editor_property("bone_compression_settings", compression)
            clip.set_editor_property("enable_root_motion", False)
            clip.set_preview_skeletal_mesh(sk)
            if prev_curves:
                restore_float_curves(clip, sk.skeleton, prev_curves)
            save(clip)
            STATE["g18"][f"{side}/{key}"] = round(float(clip.get_play_length()), 4)
            count += 1
        print(f"  G18_SAVED {side}: {count} clips", flush=True)
    record()


def import_pit_viper(compression):
    print("=== [2/3] Importing Pit Viper SK_PitViper2011_Manny (+N9_DisplayRound) & Single/Left inspect ===", flush=True)
    mesh_pkg = "/Game/Weapons/PitViper2011/Integrated20261002/Single/SK_PitViper2011_Manny"
    sk_pkg = "/Game/Weapons/PitViper2011/Integrated20261002/Single/SK_PitViper2011_Manny_Skeleton"
    old_mesh = load(mesh_pkg)
    skeleton = load(sk_pkg)

    # Capture exact original material bindings, LOD settings & LOD count, morph count, and inspect float curves!
    orig_mats = {str(s.material_slot_name).casefold(): s.material_interface for s in old_mesh.materials}
    orig_lod_settings = old_mesh.get_editor_property("lod_settings")
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.get_default_object(u.SkeletalMeshEditorSubsystem)
    orig_lod_count = int(sk_sub.get_lod_count(old_mesh)) if hasattr(sk_sub, "get_lod_count") else 1
    orig_morph_count = len(old_mesh.get_all_morph_target_names()) if hasattr(old_mesh, "get_all_morph_target_names") else -1
    print(f"  Viper before: mats={len(orig_mats)}, lods={orig_lod_count}, morphs={orig_morph_count}", flush=True)

    # Capture inspect float/morph curves BEFORE modifying skeleton/animations!
    inspect_paths = {
        "Single": "/Game/Weapons/PistolFamily/R3/PitViper2011/Single/Animations/A_PitViper2011_inspect",
        "Left": "/Game/Weapons/PistolFamily/R3/PitViper2011/Left/Animations/A_PitViper2011_inspect",
    }
    captured_curves = {}
    for side, pkg in inspect_paths.items():
        c = load(pkg)
        captured_curves[side] = capture_float_curves(c)
        print(f"  Captured {len(captured_curves[side])} morph/float curves on Viper {side} inspect", flush=True)

    # Re-import SK_PitViper2011_Manny.fbx targeting existing skeleton (adds N9_DisplayRound leaf bone under WPN_root!)
    opts = fbx_options(True)
    opts.skeleton = skeleton
    imp = opts.skeletal_mesh_import_data
    imp.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    imp.set_editor_property("use_t0_as_ref_pose", False)
    imp.set_editor_property("import_meshes_in_bone_hierarchy", True)
    imp.set_editor_property("import_morph_targets", True)

    folder, name = mesh_pkg.rsplit("/", 1)
    model = import_file(WORK / "Viper/SK_PitViper2011_Manny.fbx", folder, name, opts)

    # Re-assign exact original 14 material slots!
    slots = list(model.materials)
    if len(slots) != len(orig_mats):
        raise RuntimeError(f"PitViper material slot count mismatch: got {len(slots)}, expected {len(orig_mats)}")
    bound = {}
    for i, sec in enumerate(slots):
        lbl = str(sec.material_slot_name)
        key = re.sub(r"[._][0-9]{3}$", "", lbl.casefold()).replace("_h_190", "_h-190")
        if key not in orig_mats or orig_mats[key] is None:
            raise RuntimeError(f"Unmatched PitViper material slot: {lbl} (key={key})")
        sec.material_interface = orig_mats[key]
        slots[i] = sec
        bound[lbl] = orig_mats[key].get_path_name()
    model.set_editor_property("materials", slots)
    model.set_editor_property("physics_asset", None)

    if hasattr(sk_sub, "get_lod_build_settings"):
        bs = sk_sub.get_lod_build_settings(model, 0)
        bs.set_editor_property("use_full_precision_u_vs", True)
        bs.set_editor_property("use_high_precision_tangent_basis", True)
        bs.set_editor_property("recompute_normals", False)
        sk_sub.set_lod_build_settings(model, 0, bs)

    if orig_lod_settings is not None:
        model.set_editor_property("lod_settings", orig_lod_settings)
    if orig_lod_count > 1 and hasattr(sk_sub, "regenerate_lod"):
        if not sk_sub.regenerate_lod(model, orig_lod_count, True, False):
            raise RuntimeError(f"Failed to regenerate {orig_lod_count} LODs on SK_PitViper2011_Manny")

    new_lod_count = int(sk_sub.get_lod_count(model)) if hasattr(sk_sub, "get_lod_count") else 1
    new_morph_count = len(model.get_all_morph_target_names()) if hasattr(model, "get_all_morph_target_names") else -1
    save(skeleton)
    save(model)
    STATE["viper"]["mesh"] = dict(
        path=model.get_path_name(),
        slots=len(slots),
        lods=new_lod_count,
        morphs=new_morph_count,
        bindings=bound,
    )
    print(f"  VIPER_MESH_SAVED slots={len(slots)} lods={new_lod_count} morphs={new_morph_count}", flush=True)

    # Re-import Single & Left A_PitViper2011_inspect.fbx and restore ALL captured morph/float curves!
    for side, pkg in inspect_paths.items():
        anim_folder, anim_name = pkg.rsplit("/", 1)
        fbx_p = WORK / "Viper" / side / "Animations/A_PitViper2011_inspect.fbx"
        opt = fbx_options(False)
        opt.skeleton = skeleton
        aimp = opt.anim_sequence_import_data
        aimp.set_editor_property("use_default_sample_rate", False)
        aimp.set_editor_property("custom_sample_rate", 60)
        aimp.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        clip = import_file(fbx_p, anim_folder, anim_name, opt)
        clip.set_editor_property("bone_compression_settings", compression)
        clip.set_editor_property("enable_root_motion", False)
        clip.set_preview_skeletal_mesh(model)
        n_restored = restore_float_curves(clip, skeleton, captured_curves[side])
        save(clip)
        STATE["viper"][f"{side}_inspect"] = dict(
            path=clip.get_path_name(),
            length=round(float(clip.get_play_length()), 4),
            restored_curves=n_restored,
        )
        print(f"  VIPER_INSPECT_SAVED {side}: len={clip.get_play_length():.4f}s restored_curves={n_restored}", flush=True)

    save(skeleton)
    record()


def import_dual_melee(compression):
    print("=== [3/3] Importing 120 Dual Pistol QuickCombat animations (79f @ 60Hz = 1.3000s) ===", flush=True)
    # A. 4 Semi-Autos under /Game/Weapons/DualAkimboMW19_20261220
    semi_stems = {
        "M1911": "Dual_N9",
        "PitViper2011": "Dual_PitViper2011",
        "DesertEagle": "Dual_DE50",
        "G18": "Dual_G18",
    }
    semi_total = 0
    for tag, stem in semi_stems.items():
        for side in ("r", "l"):
            folder = f"/Game/Weapons/DualAkimboMW19_20261220/{tag}/{side}"
            sk = load(f"{folder}/SK_{stem}_{side}")
            src_dir = WORK / "DualMelee/Export/DualAkimbo" / tag / side
            plan = json.loads((src_dir / "Motion.json").read_text(encoding="utf8"))
            for key, meta in plan["animations"].items():
                fbx_p = src_dir / "Animations" / f"{key}.fbx"
                opt = fbx_options(False)
                opt.skeleton = sk.skeleton
                imp = opt.anim_sequence_import_data
                imp.set_editor_property("use_default_sample_rate", False)
                imp.set_editor_property("custom_sample_rate", int(meta["fps"]))
                imp.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
                clip = import_file(fbx_p, f"{folder}/Animations", key, opt)
                clip.set_editor_property("bone_compression_settings", compression)
                clip.set_editor_property("enable_root_motion", False)
                clip.set_preview_skeletal_mesh(sk)
                dur = float(clip.get_play_length())
                if abs(dur - 1.3000) > 0.002:
                    raise RuntimeError(f"Bad duration on {key}: {dur:.4f}s (expected 1.3000s)")
                save(clip)
                STATE["dual_melee"][f"Semi/{tag}/{side}/{key}"] = round(dur, 4)
                semi_total += 1
        print(f"  DUAL_SEMI_SAVED {tag}: 24 clips (1.3000s)", flush=True)

    # B. 2 Revolvers under /Game/Weapons/DualRevolversMW19_20261220 (NEVER save SK_DW715_Manny_Skeleton!)
    rev_skeleton = load("/Game/Weapons/DanWesson715/Integrated20260913/SK_DW715_Manny_Skeleton")
    preview_meshes = {
        ("DW715", "r"): "/Game/Weapons/PistolDualWield20260914/DW715/r/SK_Dual_DW715_r",
        ("DW715", "l"): "/Game/Weapons/PistolDualWield20260914/DW715/l/SK_Dual_DW715_l",
        ("RSH12", "r"): "/Game/Weapons/RSH12/Native71520261003/r/SK_Dual_RSH12_r",
        ("RSH12", "l"): "/Game/Weapons/RSH12/Native71520261003/l/SK_Dual_RSH12_l",
    }
    rev_total = 0
    for tag in ("DW715", "RSH12"):
        for side in ("r", "l"):
            folder = f"/Game/Weapons/DualRevolversMW19_20261220/{tag}/{side}"
            preview_sk = load(preview_meshes[(tag, side)])
            src_dir = WORK / "DualMelee/Export/DualRevolvers" / tag / side
            plan = json.loads((src_dir / "Motion.json").read_text(encoding="utf8"))
            for key, meta in plan["animations"].items():
                fbx_p = src_dir / "Animations" / f"{key}.fbx"
                opt = fbx_options(False)
                opt.skeleton = rev_skeleton
                imp = opt.anim_sequence_import_data
                imp.set_editor_property("use_default_sample_rate", False)
                imp.set_editor_property("custom_sample_rate", int(meta["fps"]))
                imp.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
                clip = import_file(fbx_p, f"{folder}/Animations", key, opt)
                clip.set_editor_property("bone_compression_settings", compression)
                clip.set_editor_property("enable_root_motion", False)
                clip.set_preview_skeletal_mesh(preview_sk)
                dur = float(clip.get_play_length())
                if abs(dur - 1.3000) > 0.002:
                    raise RuntimeError(f"Bad duration on {key}: {dur:.4f}s (expected 1.3000s)")
                save(clip)
                STATE["dual_melee"][f"Rev/{tag}/{side}/{key}"] = round(dur, 4)
                rev_total += 1
        print(f"  DUAL_REV_SAVED {tag}: 12 clips (1.3000s)", flush=True)

    record()
    print(f"  DUAL_MELEE_ALL_SAVED: semi={semi_total} + rev={rev_total} = {semi_total + rev_total}", flush=True)


flag = "Interchange.FeatureFlags.Import.FBX"
old_flag = u.SystemLibrary.get_console_variable_int_value(flag)
only = os.environ.get("PISTOL_FIX_ONLY", "").strip().lower()
try:
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")
    compression = load("/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel")
    if only in ("", "all", "g18"):
        import_g18(compression)
    if only in ("", "all", "viper"):
        import_pit_viper(compression)
    if only in ("", "all", "dual", "dual_melee"):
        import_dual_melee(compression)
    STATE["complete"] = True
    record()
    print(f"PISTOL_FIXES_IMPORT_SUCCESS only={only or 'all'} TOTAL_SAVED={len(STATE['saved'])}", flush=True)
finally:
    u.SystemLibrary.execute_console_command(None, f"{flag} {old_flag}")
