"""Cold headless (-NullRHI) verification across ALL 3 player bows:
  - bow_frontier_compound (/Game/Weapons/FrontierBow_Apex_20261222/Animations/A_FrontierApex_*)
  - bow_dark              (/Game/Weapons/BowApexRetarget_20261223/Dark/A_DarkApex_*)
  - bow_woodsteel         (/Game/Weapons/BowApexRetarget_20261223/WoodSteel/A_WoodSteelApex_*)
Checks shared 93-bone SK_FrontierBow_Apex_Manny, all 81 AnimSequences, all sounds, bows.json & modular_outfits.json.
"""
import json
from pathlib import Path
import unreal

PRJ = Path(r"D:\FPS3D\FPSGAME")
WORK = PRJ / "Work/BowApexRetarget_20261223"
OUT_JSON = WORK / "all_three_bows_verify.json"

ROLES = [
    "Idle", "LoadedIdle", "Ready", "Equip", "EquipFirst", "Draw", "Hold",
    "LetDown", "Release", "Nock", "QuickNock", "ChainNock",
    "AdsIdle", "AdsIdleEmpty", "AdsDraw", "AdsHold", "AdsLetDown",
    "AdsRelease", "AdsNock", "AdsQuickNock", "AdsChainNock",
    "Walk", "LoadedWalk", "Run", "LoadedRun", "QuickCombat", "Inspect",
]
SHARED_MESH = "/Game/Weapons/FrontierBow_Apex_20261222/SK_FrontierBow_Apex_Manny.SK_FrontierBow_Apex_Manny"
BOW_PREFIXES = {
    "bow_frontier_compound": "/Game/Weapons/FrontierBow_Apex_20261222/Animations/A_FrontierApex_",
    "bow_dark": "/Game/Weapons/BowApexRetarget_20261223/Dark/A_DarkApex_",
    "bow_woodsteel": "/Game/Weapons/BowApexRetarget_20261223/WoodSteel/A_WoodSteelApex_",
}
HANDLING_SOUNDS = ["EquipFirst", "Equip", "Inspect", "Melee"]

report = {"errors": [], "shared_mesh": {}, "bows": {}, "handling_sounds": {}, "configs": {}}

skm = unreal.load_asset(SHARED_MESH)
if not skm:
    report["errors"].append(f"Failed to load shared mesh: {SHARED_MESH}")
    skel = None
else:
    skel = skm.get_editor_property("skeleton")
    report["shared_mesh"] = {"path": SHARED_MESH, "skeleton": skel.get_path_name() if skel else ""}
    if not skel:
        report["errors"].append("Shared mesh missing skeleton")

bows_cfg = json.loads((PRJ / "Content/ColdSteelData/bows.json").read_text(encoding="utf8"))

for bid, prefix in BOW_PREFIXES.items():
    b_rep = {"animations_loaded": 0, "sounds_loaded": 0}
    for role in ROLES:
        pkg = f"{prefix}{role}"
        name = pkg.rsplit("/", 1)[-1]
        seq = unreal.load_asset(f"{pkg}.{name}")
        if not seq:
            report["errors"].append(f"Missing anim {bid}:{role} -> {pkg}")
        elif skel and seq.get_skeleton() != skel:
            report["errors"].append(f"Skeleton mismatch {bid}:{role}")
        else:
            b_rep["animations_loaded"] += 1
    bc = bows_cfg[bid]
    if bc.get("bow_viewmodel") != SHARED_MESH:
        report["errors"].append(f"bows.json {bid} bow_viewmodel mismatch: {bc.get('bow_viewmodel')}")
    if bc.get("bow_animation_prefix") != prefix:
        report["errors"].append(f"bows.json {bid} bow_animation_prefix mismatch: {bc.get('bow_animation_prefix')}")
    for sk in ("bow_draw_sound", "bow_release_sound", "bow_nock_sound", "bow_take_arrow_sound"):
        sp = bc.get(sk, "")
        snd = unreal.load_asset(sp) if sp else None
        if not snd:
            report["errors"].append(f"Missing sound {bid}:{sk} -> {sp}")
        else:
            b_rep["sounds_loaded"] += 1
    b_rep["revision"] = bc.get("bow_presentation_revision")
    report["bows"][bid] = b_rep

for key in HANDLING_SOUNDS:
    sp = f"/Game/Weapons/FrontierBow_Apex_20261222/Audio/S_FrontierApex_{key}.S_FrontierApex_{key}"
    snd = unreal.load_asset(sp)
    if not snd:
        report["errors"].append(f"Missing handling sound {sp}")
    else:
        report["handling_sounds"][key] = round(float(snd.get_editor_property("duration")), 4)

outfits = json.loads((PRJ / "Content/ColdSteelData/modular_outfits.json").read_text(encoding="utf8"))
report["configs"]["outfits_jason"] = SHARED_MESH in outfits.get("profiles", {})
report["configs"]["outfits_kaitlin"] = SHARED_MESH in outfits.get("body_variants", {}).get("kaitlin", {}).get("profiles", {})
if not (report["configs"]["outfits_jason"] and report["configs"]["outfits_kaitlin"]):
    report["errors"].append("modular_outfits.json missing Jason/Kaitlin binding for shared mesh")

OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
total_loaded = sum(v["animations_loaded"] for v in report["bows"].values())
print(f"ALL3_VERIFY_DONE errors={len(report['errors'])} total_anims={total_loaded}/81")
for err in report["errors"]:
    unreal.log_error(f"[BowApexAll3Verify] {err}")
