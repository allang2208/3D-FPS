"""Headless UE5 publisher + Before backup + compressed readback verifier for M24BipodLeftArmFix20261128.

Updates ONLY:
  - /Game/Weapons/M24/ContactRepair20261101/A_M24_Bipod_base
  - /Game/Weapons/M24/ContactRepair20261101/A_M24_Bipod_mag10
  - /Game/Weapons/M24/ContactRepair20261101/DA_M24_Bipod
  - The single ContactRepair20261101 bipod clip entry inside all 10 active M24 WeaponGripProfiles
    (leaving idle/aim/equip/fire/reload/inspect/quick_melee/sprint 100% byte-identical!).
"""
import ast
import copy
import gzip
import hashlib
import json
import math
import shutil
from pathlib import Path
import unreal as u

OUT = Path(__file__).resolve().parent
CONTENT = Path(u.Paths.project_content_dir())
PROD = Path("F:/FPSGAMEData/ArtProduction/M24BipodLeftArmFix20261128")
BEFORE_DIR = PROD / "Before"
PROD.mkdir(parents=True, exist_ok=True)
BEFORE_DIR.mkdir(parents=True, exist_ok=True)

if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    ed = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    if ed and ed.get_game_world():
        raise RuntimeError("PIE_ACTIVE: aborting publish")

tree = ast.parse((OUT.parent / "M24ReloadRefine20261028/install.py").read_text())
exec(compile(ast.unparse(next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "packed")), "packed", "exec"))

summary = json.loads((OUT / "live_summary.json").read_text(encoding="utf-8"))
authored = json.load(gzip.open(OUT / "authored_bipod.json.gz", "rt", encoding="utf-8"))

PROFILE_PATHS = {
    "base": "/Game/Weapons/M24/MotionPolish20261027/DA_M24_SupportGrip",
    "mag10": "/Game/Weapons/M24/MotionPolish20261027/DA_M24_Mag10",
    "skeleton_base": "/Game/Weapons/M24/ReceiverGripRebuild20261031/Profiles/DA_M24_skeleton_base",
    "skeleton_base_balanced": "/Game/Weapons/M24/ReceiverGripRebuild20261031/Profiles/DA_M24_skeleton_base_balanced",
    "skeleton_base_phantom": "/Game/Weapons/M24/ReceiverGripRebuild20261031/Profiles/DA_M24_skeleton_base_phantom",
    "skeleton_base_stable": "/Game/Weapons/M24/ReceiverGripRebuild20261031/Profiles/DA_M24_skeleton_base_stable",
    "skeleton_mag10": "/Game/Weapons/M24/ReceiverGripRebuild20261031/Profiles/DA_M24_skeleton_mag10",
    "skeleton_mag10_balanced": "/Game/Weapons/M24/ReceiverGripRebuild20261031/Profiles/DA_M24_skeleton_mag10_balanced",
    "skeleton_mag10_phantom": "/Game/Weapons/M24/ReceiverGripRebuild20261031/Profiles/DA_M24_skeleton_mag10_phantom",
    "skeleton_mag10_stable": "/Game/Weapons/M24/ReceiverGripRebuild20261031/Profiles/DA_M24_skeleton_mag10_stable",
}
BIPOD_DEST = "/Game/Weapons/M24/ContactRepair20261101"
BIPOD_CLIPS = {
    "base": BIPOD_DEST + "/A_M24_Bipod_base",
    "mag10": BIPOD_DEST + "/A_M24_Bipod_mag10",
}
BIPOD_PROFILE = BIPOD_DEST + "/DA_M24_Bipod"
MESH_PATH = authored["mesh"]
NAMES = authored["names"]

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()


def pkg_file(asset_path: str) -> Path:
    rel = asset_path.split(".")[0].removeprefix("/Game/")
    return CONTENT / (rel + ".uasset")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# 1. Verify no dirty packages & verify SHA-256 baseline matches live_summary.json
dirty = {p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
all_targets = [MESH_PATH, BIPOD_PROFILE] + list(BIPOD_CLIPS.values()) + list(PROFILE_PATHS.values())
for p in all_targets:
    if p in dirty:
        raise RuntimeError("Dirty target package: " + p)
    f = pkg_file(p)
    if not f.exists():
        raise RuntimeError("Missing package file: " + str(f))
    expected_sha = summary["hashes"].get(p)
    if expected_sha and sha256_file(f) != expected_sha:
        raise RuntimeError(f"Concurrent modification detected on {p}")

# 2. Back up ALL target .uasset files into F:/FPSGAMEData/ArtProduction/M24BipodLeftArmFix20261128/Before/
backup_hashes = {}
for p in [BIPOD_PROFILE] + list(BIPOD_CLIPS.values()) + list(PROFILE_PATHS.values()):
    src = pkg_file(p)
    rel = p.removeprefix("/Game/") + ".uasset"
    dst = BEFORE_DIR / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copy2(src, dst)
    backup_hashes[p] = {"file": str(dst), "sha256": sha256_file(dst)}
(PROD / "before_hashes.json").write_text(json.dumps(backup_hashes, indent=2), encoding="utf-8")

# 3. Publish A_M24_Bipod_base & A_M24_Bipod_mag10 (200 Hz, 97 keys, BC_M4Viewmodel)
mesh = u.load_asset(MESH_PATH)
bc = u.load_asset("/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel")
if not mesh or not bc:
    raise RuntimeError("Missing SK_M24_MotionV9 or BC_M4Viewmodel")

receipt = {
    "batch": "M24BipodLeftArmFix20261128",
    "complete": False,
    "runtime_tested": False,
    "before_backup_dir": str(BEFORE_DIR),
    "saved": {},
    "readback": {},
    "non_bipod_preserved": {},
}

anim_factory = u.AnimSequenceFactory()
anim_factory.set_editor_property("target_skeleton", mesh.skeleton)
anim_factory.set_editor_property("preview_skeletal_mesh", mesh)

bipod_profile_clips = []
saved_clips = {}

for fam in ("base", "mag10"):
    path = BIPOD_CLIPS[fam]
    name = path.rsplit("/", 1)[-1]
    clip = u.load_asset(path) if E.does_asset_exist(path) else AT.create_asset(name, BIPOD_DEST, u.AnimSequence, anim_factory)
    if not clip or not u.WeaponAnimationAuthoring.finalize_authored_animation(clip):
        raise RuntimeError("Init clip failed: " + path)
    ctl = clip.get_editor_property("controller")
    ctl.open_bracket("M24BipodLeftArmFix20261128 anatomical left-arm bipod deployment", False)
    try:
        # Remove any existing tracks/curves cleanly before writing exact 200 Hz keys
        ctl.remove_all_bone_tracks(False)
        ctl.set_frame_rate(u.FrameRate(600, 1), False)
        ctl.set_number_of_frames(u.FrameNumber(288), False)
        ctl.set_frame_rate(u.FrameRate(200, 1), False)
        ctl.set_number_of_frames(u.FrameNumber(96), False)
        frames = authored["clips"][fam]["frames"]
        for j, bn in enumerate(NAMES):
            rows = [f[j] for f in frames]
            ctl.add_bone_curve(bn, False)
            ok = ctl.set_bone_track_keys(
                bn,
                [u.Vector(k[0], k[1], k[2]) for k in rows],
                [u.Quat(k[3], k[4], k[5], k[6]) for k in rows],
                [u.Vector(k[7], k[8], k[9]) for k in rows],
                False,
            )
            if not ok:
                raise RuntimeError(f"Bone write failed: {fam}/{bn}")
        if not u.WeaponAnimationAuthoring.finalize_authored_animation(clip):
            raise RuntimeError("Populate finalize failed: " + fam)
    finally:
        ctl.close_bracket(False)

    clip.set_preview_skeletal_mesh(mesh)
    clip.set_editor_property("enable_root_motion", False)
    clip.set_editor_property("force_root_lock", True)
    clip.set_editor_property("root_motion_root_lock", u.RootMotionRootLock.REF_POSE)
    clip.set_editor_property("bone_compression_settings", bc)
    if not u.WeaponAnimationAuthoring.finalize_authored_animation(clip):
        raise RuntimeError("Compression finalize failed: " + fam)
    E.set_metadata_tag(clip, "M24BipodLeftArmAuthor", "M24BipodLeftArmFix20261128")
    if not E.save_loaded_asset(clip, False):
        raise RuntimeError("Save failed: " + path)
    saved_clips[fam] = clip
    receipt["saved"][path] = {"sha256": sha256_file(pkg_file(path)), "keys": len(frames), "fps": 200}
    bipod_profile_clips.append({"base": clip.get_path_name(), "duration": 0.48, "tracks": []})
    print("M24_BIPOD_CLIP_SAVED", fam, path, flush=True)

# 4. Verify & save DA_M24_Bipod (index 0 = base, index 1 = mag10)
da_bipod = u.load_asset(BIPOD_PROFILE)
if not da_bipod:
    raise RuntimeError("Missing DA_M24_Bipod")
if not da_bipod.set_shared_clips_from_json(json.dumps({"family": "bipod", "clips": bipod_profile_clips}, separators=(",", ":"))):
    raise RuntimeError("Failed updating DA_M24_Bipod")
E.set_metadata_tag(da_bipod, "M24BipodLeftArmAuthor", "M24BipodLeftArmFix20261128")
if not E.save_loaded_asset(da_bipod, False):
    raise RuntimeError("Save failed: " + BIPOD_PROFILE)
receipt["saved"][BIPOD_PROFILE] = {"sha256": sha256_file(pkg_file(BIPOD_PROFILE)), "clips": 2}
print("M24_BIPOD_DA_SAVED", BIPOD_PROFILE, flush=True)

# 5. Merge ONLY the ContactRepair20261101 bipod clip inside all 10 active WeaponGripProfiles
for fam, path in PROFILE_PATHS.items():
    asset = u.load_asset(path)
    if not asset:
        raise RuntimeError("Missing profile: " + path)
    if any(c.get_editor_property("retained") for c in asset.get_editor_property("clips")):
        raise RuntimeError("Unexpected retained clip in: " + path)
    before_data = packed(asset, fam)
    after_data = copy.deepcopy(before_data)
    patch_entry = authored["profile_patches"][fam]
    target_base = patch_entry["base"]
    replaced = False
    for idx_c, c in enumerate(after_data["clips"]):
        if c["base"] == target_base:
            after_data["clips"][idx_c] = patch_entry
            replaced = True
            break
    if not replaced:
        after_data["clips"].append(patch_entry)

    # Strict invariant check: every non-bipod clip must remain 100% identical!
    for cb, ca in zip(before_data["clips"], after_data["clips"]):
        if cb["base"] != target_base and cb != ca:
            raise RuntimeError(f"Non-bipod clip mutated in {fam}: {cb['base']}")

    if not asset.set_shared_clips_from_json(json.dumps(after_data, separators=(",", ":"))):
        raise RuntimeError("Profile JSON update failed: " + path)
    E.set_metadata_tag(asset, "M24BipodLeftArmAuthor", "M24BipodLeftArmFix20261128")
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError("Profile save failed: " + path)

    # Read back immediately and verify non-bipod clips preserved
    readback_data = packed(asset, fam)
    preserved = True
    for cb in before_data["clips"]:
        if cb["base"] == target_base:
            continue
        match = next((x for x in readback_data["clips"] if x["base"] == cb["base"]), None)
        if match != cb:
            preserved = False
            raise RuntimeError(f"Post-save non-bipod drift in {fam}: {cb['base']}")

    receipt["non_bipod_preserved"][fam] = preserved
    receipt["saved"][path] = {
        "sha256": sha256_file(pkg_file(path)),
        "bipod_tracks": len(patch_entry["tracks"]),
        "total_clips": len(readback_data["clips"]),
    }
    print("M24_PROFILE_SAVED", fam, "bipod_tracks=", len(patch_entry["tracks"]), flush=True)

# 6. Compressed & raw readback verification on A_M24_Bipod_base and A_M24_Bipod_mag10
def quat_angle_deg(q1, q2):
    dot = abs(q1[0] * q2[0] + q1[1] * q2[1] + q1[2] * q2[2] + q1[3] * q2[3])
    dot = max(0.0, min(1.0, dot))
    return math.degrees(2.0 * math.acos(dot))


for fam in ("base", "mag10"):
    clip = saved_clips[fam]
    frames = authored["clips"][fam]["frames"]
    dm = clip.get_editor_property("data_model_interface")
    rate = dm.get_frame_rate()
    fps = rate.numerator / rate.denominator
    keys = dm.get_number_of_keys()
    max_raw_pos_mm = 0.0
    max_raw_rot_deg = 0.0
    max_cmp_pos_mm = 0.0
    max_cmp_rot_deg = 0.0
    for i in range(keys):
        t = i / fps
        raw_poses = u.AnimationLibrary.get_bone_poses_for_time(clip, NAMES, t, False, mesh)
        cmp_poses = u.AnimationLibrary.get_bone_poses_for_time(clip, NAMES, t, True, mesh)
        for j, bn in enumerate(NAMES):
            exp = frames[i][j]
            for is_cmp, tr_pose in ((False, raw_poses[j]), (True, cmp_poses[j])):
                p = tr_pose.translation
                q = tr_pose.rotation
                dp_mm = math.sqrt((p.x - exp[0]) ** 2 + (p.y - exp[1]) ** 2 + (p.z - exp[2]) ** 2) * 10.0
                da_deg = quat_angle_deg((q.x, q.y, q.z, q.w), exp[3:7])
                if is_cmp:
                    max_cmp_pos_mm = max(max_cmp_pos_mm, dp_mm)
                    max_cmp_rot_deg = max(max_cmp_rot_deg, da_deg)
                else:
                    max_raw_pos_mm = max(max_raw_pos_mm, dp_mm)
                    max_raw_rot_deg = max(max_raw_rot_deg, da_deg)
    receipt["readback"][fam] = {
        "fps": fps,
        "keys": keys,
        "play_length_s": round(float(clip.get_play_length()), 6),
        "max_raw_pos_err_mm": round(max_raw_pos_mm, 5),
        "max_raw_rot_err_deg": round(max_raw_rot_deg, 5),
        "max_compressed_pos_err_mm": round(max_cmp_pos_mm, 5),
        "max_compressed_rot_err_deg": round(max_cmp_rot_deg, 5),
    }
    print("M24_READBACK", fam, json.dumps(receipt["readback"][fam]), flush=True)

receipt["complete"] = True
(PROD / "publish_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
print("M24_BIPOD_PUBLISH_COMPLETE", len(receipt["saved"]), "assets", flush=True)
