"""Headless UE 5.8 NullRHI verification of all 152 MW19 Dual Revolver animations, 22 WAVs, and 4 live revolver meshes."""
from pathlib import Path
import json
import unreal as u

PROJ = Path(r"d:\FPS3D\FPSGAME")
WORK = PROJ / "Work/DualRevolversMW19_20261220"
MANIFEST = json.loads((WORK / "retarget_manifest.json").read_text(encoding="utf8"))
OUTFITS = json.loads((PROJ / "Content/ColdSteelData/modular_outfits.json").read_text(encoding="utf-8-sig"))["profiles"]

ROOT = "/Game/Weapons/DualRevolversMW19_20261220"
SHARED_SKELETON = "/Game/Weapons/DanWesson715/Integrated20260913/SK_DW715_Manny_Skeleton"
STEMS = {"DW715": "Dual_DW715", "RSH12": "Dual_RSH12"}
LIVE_MESHES = {
    ("DW715", "r"): "/Game/Weapons/PistolDualWield20260914/DW715/r/SK_Dual_DW715_r",
    ("DW715", "l"): "/Game/Weapons/PistolDualWield20260914/DW715/l/SK_Dual_DW715_l",
    ("RSH12", "r"): "/Game/Weapons/RSH12/Native71520261003/r/SK_Dual_RSH12_r",
    ("RSH12", "l"): "/Game/Weapons/RSH12/Native71520261003/l/SK_Dual_RSH12_l",
}
AUDIO_KEYS = sorted(json.loads((WORK / "Export/Audio/audio_manifest.json").read_text(encoding="utf8")).keys())
ORIG_SOUNDS = [
    "/Game/Weapons/DanWesson715/RecordedAudio20260914/S_DW715_Fire_Recorded",
    "/Game/Weapons/DanWesson715/BasiliskR2/Audio/S_DW715_SingleSeat",
    "/Game/Weapons/RSH12/DoubleAction20261003/Audio/S_RSH12_Fire",
]

errors = []
checked_meshes = 0
checked_clips = 0
checked_audio = 0

skel = u.load_asset(SHARED_SKELETON)
if not skel:
    errors.append(f"MISSING SHARED SKELETON: {SHARED_SKELETON}")

for tag, stem in STEMS.items():
    for side in ("r", "l"):
        mesh_path = LIVE_MESHES[(tag, side)]
        sk = u.load_asset(mesh_path)
        if not sk:
            errors.append(f"MISSING LIVE MESH: {mesh_path}")
            continue
        checked_meshes += 1
        if sk.skeleton != skel:
            errors.append(f"LIVE MESH SKELETON MISMATCH: {mesh_path}")
        for idx, slot in enumerate(sk.materials):
            if slot.material_interface is None:
                errors.append(f"NULL MAT SLOT {idx} ({slot.material_slot_name}) on {mesh_path}")
        full_obj_path = sk.get_path_name()
        if full_obj_path not in OUTFITS or not OUTFITS[full_obj_path].get("native_bare_arms"):
            errors.append(f"MISSING/INVALID modular_outfits.json profile: {full_obj_path}")

        for role, meta in MANIFEST[tag][side].items():
            clip_name = f"A_{stem}_{side}_{role}"
            clip_path = f"{ROOT}/{tag}/{side}/Animations/{clip_name}"
            anim = u.load_asset(clip_path)
            if not anim:
                errors.append(f"MISSING ANIM: {clip_path}")
                continue
            checked_clips += 1
            if anim.get_skeleton() != skel:
                errors.append(f"SKELETON MISMATCH: {clip_path}")
            dur = float(anim.get_play_length())
            exp = float(meta["duration"])
            if abs(dur - exp) > 0.005:
                errors.append(f"DURATION MISMATCH {clip_path}: got {dur:.4f}s vs exp {exp:.4f}s")
            if role.startswith("quickcombat") and abs(dur - 0.8000) > 0.002:
                errors.append(f"QUICKCOMBAT CONTRACT VIOLATION {clip_path}: {dur:.4f}s != 0.8000s")
            if role == "speed_0" and abs(dur - 218.0 / 60.0) > 0.005:
                errors.append(f"SPEEDLOADER CLOCK MISMATCH {clip_path}: {dur:.4f}s")
            if role.startswith("single_"):
                cnt = int(role.split("_")[2])
                exp_s = (181.0 + cnt * 36.0) / 60.0
                if abs(dur - exp_s) > 0.005:
                    errors.append(f"PLAN-A SINGLE CLOCK MISMATCH {clip_path}: {dur:.4f}s vs {exp_s:.4f}s")

for name in AUDIO_KEYS:
    ap = f"{ROOT}/Audio/{name}"
    sw = u.load_asset(ap)
    if not sw or float(sw.get_editor_property("duration")) <= 0.02:
        errors.append(f"MISSING/EMPTY MW19 REVOLVER AUDIO: {ap}")
    else:
        checked_audio += 1

for ap in ORIG_SOUNDS:
    if not u.load_asset(ap):
        errors.append(f"MISSING ORIG APPROVED AUDIO: {ap}")

# Verify live Content/Weapons/DualRevolversMW19_20261220 disk SHA-256 matches published.json 1:1
import hashlib
pub = json.loads((WORK / "published.json").read_text(encoding="utf8"))
live_ok = 0
for row in pub["files"]:
    p = PROJ / "Content" / row["path"]
    if not p.exists():
        errors.append(f"MISSING LIVE FILE: {p}")
    else:
        with p.open("rb") as f:
            sha = hashlib.file_digest(f, "sha256").hexdigest()
        if sha != row["sha256"]:
            errors.append(f"SHA MISMATCH LIVE FILE: {p}")
        else:
            live_ok += 1

report = dict(
    checked_meshes=checked_meshes,
    checked_clips=checked_clips,
    checked_audio=checked_audio,
    live_files_verified=live_ok,
    error_count=len(errors),
    errors=errors,
)
(WORK / "ue_verify_report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
print(f"REVOLVER_VERIFY_RESULT meshes={checked_meshes} clips={checked_clips} audio={checked_audio} live_files={live_ok} errors={len(errors)}", flush=True)
for e in errors[:20]:
    print("  ERR:", e, flush=True)
if errors:
    raise RuntimeError(f"UE verification failed with {len(errors)} errors")
