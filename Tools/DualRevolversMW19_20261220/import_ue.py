"""Import all 152 MW19 Dual Revolver animations (targeting live SK_DW715_Manny_Skeleton) + 22 48kHz Foley WAVs in isolated studio.

STRICT ISOLATION: Never saves SK_DW715_Manny_Skeleton or any existing asset outside /Game/Weapons/DualRevolversMW19_20261220/.
"""
from pathlib import Path
import hashlib
import json
import unreal as u

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
JOB = PROJ / "Work" / HERE.name
SRC = JOB / "Export"
TARGET = "/Game/Weapons/DualRevolversMW19_20261220"
SHARED_SKELETON = "/Game/Weapons/DanWesson715/Integrated20260913/SK_DW715_Manny_Skeleton"

PREVIEW_MESHES = {
    ("DW715", "r"): "/Game/Weapons/PistolDualWield20260914/DW715/r/SK_Dual_DW715_r",
    ("DW715", "l"): "/Game/Weapons/PistolDualWield20260914/DW715/l/SK_Dual_DW715_l",
    ("RSH12", "r"): "/Game/Weapons/RSH12/Native71520261003/r/SK_Dual_RSH12_r",
    ("RSH12", "l"): "/Game/Weapons/RSH12/Native71520261003/l/SK_Dual_RSH12_l",
}

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
RECEIPT = JOB / "ue_import.json"
STATE = json.loads(RECEIPT.read_text(encoding="utf8")) if RECEIPT.exists() else dict(saved={}, clips={}, audio={})


def record():
    RECEIPT.write_text(json.dumps(STATE, ensure_ascii=False, indent=2), encoding="utf8")


def load(path):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def save(obj, marker="1"):
    pkg_name = obj.get_path_name().split(".")[0]
    if not pkg_name.startswith(TARGET + "/"):
        raise RuntimeError(f"Refusing to save outside namespace: {pkg_name}")
    if not u.EditorLoadingAndSavingUtils.save_packages([obj.get_outermost()], False):
        raise RuntimeError(f"Failed to save: {obj.get_path_name()}")
    STATE["saved"][pkg_name] = marker
    record()


def existing(path, version="1"):
    return STATE["saved"].get(path) == version and E.does_asset_exist(path)


def import_file(path, folder, name, options=None, factory=None):
    task = u.AssetImportTask()
    task.filename = str(path)
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    if options is not None:
        task.options = options
    if factory is not None:
        task.factory = factory
    A.import_asset_tasks([task])
    return load(f"{folder}/{name}")


def fbx_anim_options(skeleton):
    o = u.FbxImportUI()
    o.automated_import_should_detect_type = False
    o.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    o.import_as_skeletal = True
    o.import_mesh = False
    o.import_animations = True
    o.import_materials = False
    o.import_textures = False
    o.create_physics_asset = False
    o.skeleton = skeleton
    return o


def publish_revolver_side(tag, side, skeleton, compression):
    folder = f"{TARGET}/{tag}/{side}"
    folder_src = SRC / tag / side
    plan = json.loads((folder_src / "Motion.json").read_text(encoding="utf8"))
    preview_sk = load(PREVIEW_MESHES[(tag, side)])
    alias = f"{tag}/{side}"

    for key, meta in plan["animations"].items():
        fbx_p = folder_src / "Animations" / f"{key}.fbx"
        sig = hashlib.sha256(fbx_p.read_bytes()).hexdigest()
        pkg_path = f"{folder}/Animations/{key}"
        if existing(pkg_path, sig):
            continue
        opt = fbx_anim_options(skeleton)
        imp = opt.anim_sequence_import_data
        imp.set_editor_property("use_default_sample_rate", False)
        imp.set_editor_property("custom_sample_rate", int(meta["fps"]))
        imp.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        clip = import_file(fbx_p, f"{folder}/Animations", key, opt, u.FbxFactory())
        clip.set_editor_property("bone_compression_settings", compression)
        clip.set_editor_property("enable_root_motion", False)
        clip.set_preview_skeletal_mesh(preview_sk)
        STATE["clips"][f"{alias}/{key}"] = [clip.get_path_name(), float(clip.get_play_length())]
        save(clip, sig)
    print(f"REVOLVER_SAVED {alias} clips={len(plan['animations'])}", flush=True)


def publish_audio():
    audio_dir = SRC / "Audio"
    manifest = json.loads((audio_dir / "audio_manifest.json").read_text(encoding="utf8"))
    dest = f"{TARGET}/Audio"
    for name in sorted(manifest.keys()):
        wav_p = audio_dir / f"{name}.wav"
        sig = hashlib.sha256(wav_p.read_bytes()).hexdigest()
        pkg_path = f"{dest}/{name}"
        if existing(pkg_path, sig):
            continue
        sw = import_file(wav_p, dest, name)
        STATE["audio"][name] = [sw.get_path_name(), float(sw.get_editor_property("duration"))]
        save(sw, sig)
    print(f"REVOLVER_SAVED Audio count={len(manifest)}", flush=True)


flag = "Interchange.FeatureFlags.Import.FBX"
old = u.SystemLibrary.get_console_variable_int_value(flag)
try:
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")
    skeleton = load(SHARED_SKELETON)
    compression = load("/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel")
    for tag in ("DW715", "RSH12"):
        for side in ("r", "l"):
            publish_revolver_side(tag, side, skeleton, compression)
    publish_audio()
    STATE["complete"] = True
    record()
    print(f"REVOLVER_SAVED TOTAL_PACKAGES={len(STATE['saved'])}", flush=True)
finally:
    u.SystemLibrary.execute_console_command(None, f"{flag} {old}")
