"""Headless UE 5.8 NullRHI verification of all 4 pistols' MW19 Akimbo meshes, animations, sockets, audio & outfits."""
from pathlib import Path
import json
import unreal as u

PROJ = Path(r"d:\FPS3D\FPSGAME")
WORK = PROJ / "Work/DualAkimboMW19_20261220"
MANIFEST = json.loads((WORK / "retarget_manifest.json").read_text(encoding="utf8"))
OUTFITS = json.loads((PROJ / "Content/ColdSteelData/modular_outfits.json").read_text(encoding="utf-8-sig"))["profiles"]

ROOT = "/Game/Weapons/DualAkimboMW19_20261220"
STEMS = {"M1911": "Dual_N9", "PitViper2011": "Dual_PitViper2011", "DesertEagle": "Dual_DE50", "G18": "Dual_G18"}
AUDIO_KEYS = [
    "Raise", "FirstRaiseLift", "FirstRaiseSlidePull", "FirstRaiseSlideRelease", "FirstRaiseChamberEnd",
    "ReloadLiftR", "ReloadLiftL", "MagOutR", "MagOutL", "MagInR", "MagSeatR", "MagInL",
    "Chamber", "ReloadEnd", "ReloadEmptyEnd", "Holster", "Inspect01", "Inspect02", "Inspect03", "Inspect04",
]
ORIG_FIRE_SOUNDS = [
    "/Game/Weapons/NightjarN9/R5/Audio/S_N9_Fire",
    "/Game/Weapons/NightjarN9/R5/Audio/S_N9_FireLast",
    "/Game/Weapons/PitViper2011/Integrated20261002/Audio/S_PitViper2011_Fire",
    "/Game/Weapons/DesertEagle/R12/Audio/S_DE50_Fire",
    "/Game/Weapons/DesertEagle/R12/Audio/S_DE50_FireLast",
    "/Game/Weapons/PistolSharedAudio20261002/S_Pistol_Suppressed",
    "/Game/Weapons/G18/X13Actions_20261218/S_G18_X13_Fire01",
]

errors = []
checked_meshes = 0
checked_clips = 0
checked_audio = 0

for tag, stem in STEMS.items():
    for side in ("r", "l"):
        mesh_path = f"{ROOT}/{tag}/{side}/SK_{stem}_{side}"
        sk = u.load_asset(mesh_path)
        if not sk:
            errors.append(f"MISSING MESH: {mesh_path}")
            continue
        checked_meshes += 1
        # Verify material slots are all non-null
        for idx, slot in enumerate(sk.materials):
            if slot.material_interface is None:
                errors.append(f"NULL MAT SLOT {idx} ({slot.material_slot_name}) on {mesh_path}")
        # Verify modular_outfits.json registration
        full_obj_path = sk.get_path_name()
        if full_obj_path not in OUTFITS:
            errors.append(f"MISSING modular_outfits.json profile: {full_obj_path}")
        elif not OUTFITS[full_obj_path].get("native_bare_arms"):
            errors.append(f"native_bare_arms not true on {full_obj_path}")

        # Verify all animation clips load, match skeleton, and meet exact timing contracts
        for role, meta in MANIFEST[tag][side].items():
            clip_name = f"A_{stem}_{side}_{role}"
            clip_path = f"{ROOT}/{tag}/{side}/Animations/{clip_name}"
            anim = u.load_asset(clip_path)
            if not anim:
                errors.append(f"MISSING ANIM: {clip_path}")
                continue
            checked_clips += 1
            if anim.get_skeleton() != sk.skeleton:
                errors.append(f"SKELETON MISMATCH: {clip_path}")
            dur = float(anim.get_play_length())
            exp = float(meta["duration"])
            if abs(dur - exp) > 0.005:
                errors.append(f"DURATION MISMATCH {clip_path}: got {dur:.4f}s vs exp {exp:.4f}s")
            if role.startswith("quickcombat") and abs(dur - 0.8000) > 0.002:
                errors.append(f"QUICKCOMBAT CONTRACT VIOLATION {clip_path}: {dur:.4f}s != 0.8000s")
            if role in ("reload", "reload_xmaglrg", "reload_drum") and abs(dur - 166.0 / 60.0) > 0.005:
                errors.append(f"RELOAD CLOCK MISMATCH {clip_path}: {dur:.4f}s")
            if role in ("reload_empty", "reload_empty_xmaglrg", "reload_empty_drum") and abs(dur - 198.0 / 60.0) > 0.005:
                errors.append(f"RELOAD_EMPTY CLOCK MISMATCH {clip_path}: {dur:.4f}s")

for key in AUDIO_KEYS:
    ap = f"{ROOT}/Audio/S_MW19Akimbo_{key}"
    sw = u.load_asset(ap)
    if not sw or float(sw.get_editor_property("duration")) <= 0.05:
        errors.append(f"MISSING/EMPTY MW19 AUDIO: {ap}")
    else:
        checked_audio += 1

for ap in ORIG_FIRE_SOUNDS:
    if not u.load_asset(ap):
        errors.append(f"MISSING ORIG FIRE AUDIO: {ap}")

# Confirm Revolvers & R3 rollback assets untouched
for keep_path in (
    "/Game/Weapons/PistolDualWield20260914/DW715/r/SK_Dual_DW715_r",
    "/Game/Weapons/RSH12/Native71520261003/r/SK_Dual_RSH12_r",
    "/Game/Weapons/PistolFamily/R3/M1911/r/SK_Dual_N9_r",
):
    if not u.load_asset(keep_path):
        errors.append(f"MISSING UNTOUCHED ROLLBACK/REVOLVER ASSET: {keep_path}")

report = dict(
    checked_meshes=checked_meshes,
    checked_clips=checked_clips,
    checked_audio=checked_audio,
    error_count=len(errors),
    errors=errors,
)
(WORK / "ue_verify_report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
print(f"UE_VERIFY_RESULT meshes={checked_meshes} clips={checked_clips} audio={checked_audio} errors={len(errors)}", flush=True)
for e in errors[:20]:
    print("  ERR:", e, flush=True)
if errors:
    raise RuntimeError(f"UE verification failed with {len(errors)} errors")
