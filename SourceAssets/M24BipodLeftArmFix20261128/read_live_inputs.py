"""Read live M24 V9 skeleton, idle/bipod animations, and all 10 active M24 grip profiles (+ audit CarbonMelee)."""
import ast
import gzip
import hashlib
import json
from pathlib import Path
import unreal as u

OUT = Path(__file__).resolve().parent
CONTENT = Path(u.Paths.project_content_dir())

tree = ast.parse((OUT.parent / "M24ReloadRefine20261028/install.py").read_text())
exec(compile(ast.unparse(next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "packed")), "packed", "exec"))

MESH_PATH = "/Game/Weapons/M24/MotionMagazine20261027/SK_M24_MotionV9"
BIPOD_PROFILE_PATH = "/Game/Weapons/M24/ContactRepair20261101/DA_M24_Bipod"
BIPOD_CLIPS = {
    "base": "/Game/Weapons/M24/ContactRepair20261101/A_M24_Bipod_base",
    "mag10": "/Game/Weapons/M24/ContactRepair20261101/A_M24_Bipod_mag10",
}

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

CARBON_PATHS = {
    f: f"/Game/Weapons/M24/ReceiverGripRebuild20261031/Profiles/CarbonMelee/DA_M24_{f}"
    for f in PROFILE_PATHS
    if f.startswith("skeleton_")
}


def pkg_file(asset_path: str) -> Path:
    clean = asset_path.split(".")[0].removeprefix("/Game/")
    return CONTENT / (clean + ".uasset")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tr_list(t):
    p, q, s = t.translation, t.rotation, t.scale3d
    return [p.x, p.y, p.z, q.x, q.y, q.z, q.w, s.x, s.y, s.z]


# Reuse authoritative reference pose table + verify exact skeleton hierarchy from live host mesh
ref_src = json.loads((OUT.parent / "M24ArmRebuild20261027/source_after.json").read_text())
names = list(ref_src["rest"])
parents = ref_src["parents"]
rest = ref_src["rest"]

host = u.load_asset(MESH_PATH)
if not host:
    raise RuntimeError("Missing host mesh: " + MESH_PATH)

morph_names = [str(m.get_name()) for m in host.get_editor_property("morph_targets")]

profiles = {}
hashes = {}
hashes[MESH_PATH] = sha256_file(pkg_file(MESH_PATH))

for family, path in PROFILE_PATHS.items():
    asset = u.load_asset(path)
    if not asset:
        raise RuntimeError("Missing active profile: " + path)
    if any(c.get_editor_property("retained") for c in asset.get_editor_property("clips")):
        raise RuntimeError("Retained clip found in: " + path)
    profiles[family] = packed(asset, family)
    hashes[path] = sha256_file(pkg_file(path))

bipod_profile_asset = u.load_asset(BIPOD_PROFILE_PATH)
if not bipod_profile_asset:
    raise RuntimeError("Missing bipod profile: " + BIPOD_PROFILE_PATH)
bipod_profile_data = packed(bipod_profile_asset, "bipod")
hashes[BIPOD_PROFILE_PATH] = sha256_file(pkg_file(BIPOD_PROFILE_PATH))

carbon_audit = {}
for family, path in CARBON_PATHS.items():
    asset = u.load_asset(path)
    if asset:
        pdata = packed(asset, family)
        carbon_audit[family] = [c["base"] for c in pdata["clips"]]
        hashes[path] = sha256_file(pkg_file(path))
    else:
        carbon_audit[family] = None

# Collect idle clips + current live bipod clips
clip_targets = set(BIPOD_CLIPS.values())
for p in profiles.values():
    for c in p["clips"]:
        base_clean = c["base"].split(".")[0]
        if base_clean.endswith("/A_M24_idle") or "Bipod" in base_clean:
            clip_targets.add(base_clean)

clips = {}
for path in sorted(clip_targets):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError("Missing anim clip: " + path)
    dm = a.get_editor_property("data_model_interface")
    rate = dm.get_frame_rate()
    fps = rate.numerator / rate.denominator
    keys = dm.get_number_of_keys()
    # Record both key-0..N raw poses and float curve names
    curve_names = []
    try:
        curve_names = [str(c.get_editor_property("curve_name")) for c in dm.get_float_curves()]
    except Exception:
        try:
            curve_names = [str(c) for c in u.AnimationLibrary.get_animation_curve_names(a, u.RawCurveTrackTypes.RCT_FLOAT)]
        except Exception:
            curve_names = []
    poses = {}
    for i in range(keys):
        t_val = i / fps
        poses[str(i)] = [tr_list(t) for t in u.AnimationLibrary.get_bone_poses_for_time(a, names, t_val, False, host)]
    full_path = a.get_path_name()
    info = {
        "path": path,
        "full_path": full_path,
        "fps": fps,
        "keys": keys,
        "play_length": float(a.get_play_length()),
        "float_curves": curve_names,
        "poses": poses,
    }
    clips[path] = info
    clips[full_path] = info
    hashes[path] = sha256_file(pkg_file(path))

summary = {
    "mesh": MESH_PATH,
    "morph_count": len(morph_names),
    "bipod_morphs": [m for m in morph_names if "Bipod" in m or "Elbow" in m],
    "profiles": {f: [c["base"] for c in p["clips"]] for f, p in profiles.items()},
    "bipod_profile_clips": [c["base"] for c in bipod_profile_data["clips"]],
    "carbon_audit": carbon_audit,
    "clips": {k: {kk: vv for kk, vv in v.items() if kk != "poses"} for k, v in clips.items() if "." not in k},
    "hashes": hashes,
}
(OUT / "live_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

payload = {
    "names": names,
    "parents": parents,
    "rest": rest,
    "paths": PROFILE_PATHS,
    "profiles": profiles,
    "bipod_profile": bipod_profile_data,
    "clips": clips,
    "hashes": hashes,
}
with gzip.open(OUT / "live_inputs.json.gz", "wt", encoding="utf-8") as f:
    json.dump(payload, f)

print("M24_BIPOD_LIVE_INPUTS_READY", len(profiles), len(clip_targets), "bipod_morphs:", len(summary["bipod_morphs"]), flush=True)
