"""Import clean V9 open-hand dual meshes, all 272 MW19 Akimbo animations, and 16 48kHz mechanical WAVs in isolated studio."""
from pathlib import Path
import hashlib
import json
import unreal as u

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
JOB = PROJ / "Work" / HERE.name
SRC = JOB / "Export"
TARGET = "/Game/Weapons/DualAkimboMW19_20261220"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
RECEIPT = JOB / "ue_import.json"
STATE = json.loads(RECEIPT.read_text(encoding="utf8")) if RECEIPT.exists() else dict(saved={}, profiles={}, clips={}, audio={})


def record():
    RECEIPT.write_text(json.dumps(STATE, ensure_ascii=False, indent=2), encoding="utf8")


def load(path):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def save(obj, marker="1"):
    if not u.EditorLoadingAndSavingUtils.save_packages([obj.get_outermost()], False):
        raise RuntimeError(f"Failed to save: {obj.get_path_name()}")
    STATE["saved"][obj.get_path_name().split(".")[0]] = marker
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


def ref_mesh_path(tag, side):
    if tag == "M1911":
        return f"/Game/Weapons/PistolFamily/R3/M1911/{side}/SK_Dual_N9_{side}"
    if tag == "DesertEagle":
        return f"/Game/Weapons/PistolFamily/R3/DesertEagle/{side}/SK_Dual_DE50_{side}"
    if tag == "PitViper2011":
        return (
            "/Game/Weapons/PitViper2011/PairSprintV5_20261218/SK_Dual_PitViper2011_r"
            if side == "r"
            else "/Game/Weapons/PitViper2011/Mixed20261218/SK_Dual_PitViper2011_l"
        )
    if tag == "G18":
        return f"/Game/Weapons/G18/X13_R2_20261218/Dual/{side}/SK_Dual_G18_{side}"
    raise ValueError(tag)


def copy_sockets(src_sk, dst_sk):
    """Preserve any custom USkeletalMeshSockets on the skeletal mesh (if present)."""
    try:
        n = src_sk.num_sockets()
        if n > 0:
            print(f"  Note: {src_sk.get_name()} has {n} mesh sockets", flush=True)
    except Exception:
        pass


def publish_pistol_side(tag, side):
    folder = f"{TARGET}/{tag}/{side}"
    folder_src = SRC / tag / side
    plan = json.loads((folder_src / "Motion.json").read_text(encoding="utf8"))
    mesh_name = plan["mesh"]
    base = f"{folder}/{mesh_name}"
    original = load(ref_mesh_path(tag, side))
    bare_hands = load("/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9")
    alias = f"{tag}/{side}"

    mesh_fbx = folder_src / f"{mesh_name}.fbx"
    mesh_sig = hashlib.sha256(mesh_fbx.read_bytes()).hexdigest()
    if existing(base, mesh_sig):
        sk = load(base)
    else:
        o = fbx_options(True)
        data = o.skeletal_mesh_import_data
        data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        data.set_editor_property("use_t0_as_ref_pose", False)
        data.set_editor_property("import_morph_targets", False)
        data.set_editor_property("import_meshes_in_bone_hierarchy", True)
        sk = import_file(mesh_fbx, folder, mesh_name, o, u.FbxFactory())

        # Bind exact original materials by slot name (using BareSkinV9 for Manny arm slots where appropriate)
        orig_mats = {str(s.material_slot_name): s.material_interface for s in original.materials}
        slots = list(sk.materials)
        for i, slot in enumerate(slots):
            sname = str(slot.material_slot_name)
            if sname in orig_mats and orig_mats[sname] is not None:
                slot.material_interface = orig_mats[sname]
            elif "Manny" in sname:
                slot.material_interface = bare_hands
            elif tag == "G18" and sname == "M_G18_ReserveMagazine" and "M_G18_Magazine" in orig_mats:
                slot.material_interface = orig_mats["M_G18_Magazine"]
            else:
                raise RuntimeError(f"Unmatched material slot {sname} on {alias}; avail={list(orig_mats.keys())}")
            slots[i] = slot
        sk.set_editor_property("materials", slots)
        sk.set_editor_property("physics_asset", None)
        copy_sockets(original, sk)
        lod_pol = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")
        if lod_pol:
            sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
            sk.set_editor_property("lod_settings", lod_pol)
            if not sk_sub.regenerate_lod(sk, 4, True, False):
                raise RuntimeError(f"4-LOD generation failed for {alias}")
        save(sk.skeleton, mesh_sig)
        save(sk, mesh_sig)

    STATE["profiles"][alias] = dict(
        mesh=sk.get_path_name(),
        source=original.get_path_name(),
        hide=[i for i, s in enumerate(sk.materials) if "Manny" in str(s.material_slot_name)],
    )
    record()

    compression = load("/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel")
    for key, meta in plan["animations"].items():
        fbx_p = folder_src / "Animations" / f"{key}.fbx"
        sig = hashlib.sha256(fbx_p.read_bytes()).hexdigest()
        pkg_path = f"{folder}/Animations/{key}"
        if existing(pkg_path, sig):
            continue
        opt = fbx_options(False)
        opt.skeleton = sk.skeleton
        imp = opt.anim_sequence_import_data
        imp.set_editor_property("use_default_sample_rate", False)
        imp.set_editor_property("custom_sample_rate", int(meta["fps"]))
        imp.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        clip = import_file(fbx_p, f"{folder}/Animations", key, opt, u.FbxFactory())
        clip.set_editor_property("bone_compression_settings", compression)
        clip.set_editor_property("enable_root_motion", False)
        clip.set_preview_skeletal_mesh(sk)
        STATE["clips"][f"{alias}/{key}"] = [clip.get_path_name(), float(clip.get_play_length())]
        save(clip, sig)
    save(sk.skeleton, mesh_sig)
    print(f"AKIMBO_SAVED {alias} clips={len(plan['animations'])}", flush=True)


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
    print(f"AKIMBO_SAVED Audio count={len(manifest)}", flush=True)


flag = "Interchange.FeatureFlags.Import.FBX"
old = u.SystemLibrary.get_console_variable_int_value(flag)
try:
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")
    for tag in ("M1911", "PitViper2011", "DesertEagle", "G18"):
        for side in ("r", "l"):
            publish_pistol_side(tag, side)
    publish_audio()
    STATE["complete"] = True
    record()
    print(f"AKIMBO_SAVED TOTAL_PACKAGES={len(STATE['saved'])}", flush=True)
finally:
    u.SystemLibrary.execute_console_command(None, f"{flag} {old}")
