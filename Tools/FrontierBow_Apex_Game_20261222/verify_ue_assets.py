"""Cold headless (-NullRHI) verification of all formal Frontier Bow Apex UE 5.8 assets,
modular_outfits.json bindings, and bows.json integrity."""
import json
from pathlib import Path
import unreal

PRJ = Path(r"D:\FPS3D\FPSGAME")
WORK = PRJ / "Work/FrontierBow_Apex_Game_20261222"
OUT_JSON = WORK / "ue_asset_verify.json"

ROLES = [
    "Idle", "LoadedIdle", "Ready", "Equip", "EquipFirst", "Draw", "Hold",
    "LetDown", "Release", "Nock", "QuickNock", "ChainNock",
    "AdsIdle", "AdsIdleEmpty", "AdsDraw", "AdsHold", "AdsLetDown",
    "AdsRelease", "AdsNock", "AdsQuickNock", "AdsChainNock",
    "Walk", "LoadedWalk", "Run", "LoadedRun", "QuickCombat", "Inspect",
]
SOUNDS = ["Draw", "Release", "Nock", "TakeArrow", "EquipFirst", "Equip", "Inspect", "Melee"]

report = {"errors": [], "mesh": {}, "animations": {}, "sounds": {}, "configs": {}}

mesh_path = "/Game/Weapons/FrontierBow_Apex_20261222/SK_FrontierBow_Apex_Manny.SK_FrontierBow_Apex_Manny"
skm = unreal.load_asset(mesh_path)
if not skm:
    report["errors"].append(f"Failed to load mesh: {mesh_path}")
else:
    skel = skm.get_editor_property("skeleton")
    mats = [str(m.material_slot_name) for m in skm.get_editor_property("materials")]
    report["mesh"] = {
        "path": mesh_path,
        "skeleton": skel.get_path_name() if skel else "",
        "materials": mats,
        "lod_count": int(skm.get_num_lods()) if hasattr(skm, "get_num_lods") else -1,
    }
    if not skel:
        report["errors"].append("Mesh missing skeleton")

sight_path = "/Game/Weapons/FrontierBow_Apex_20261222/Sight/SM_Frontier_ApexIronSight.SM_Frontier_ApexIronSight"
sight_sm = unreal.load_asset(sight_path)
if not sight_sm:
    report["errors"].append(f"Failed to load iron sight: {sight_path}")
else:
    sm_mats = [str(m.material_slot_name) for m in sight_sm.get_editor_property("static_materials")]
    report["iron_sight"] = {
        "path": sight_path,
        "lod_count": int(sight_sm.get_num_lods()) if hasattr(sight_sm, "get_num_lods") else -1,
        "materials": sm_mats,
    }

for role in ROLES:
    ap = f"/Game/Weapons/FrontierBow_Apex_20261222/Animations/A_FrontierApex_{role}.A_FrontierApex_{role}"
    seq = unreal.load_asset(ap)
    if not seq:
        report["errors"].append(f"Failed to load anim: {ap}")
    else:
        report["animations"][role] = {
            "length": round(float(seq.get_play_length()), 4),
            "skeleton": seq.get_skeleton().get_path_name() if seq.get_skeleton() else "",
        }
        if skm and seq.get_skeleton() != skm.get_editor_property("skeleton"):
            report["errors"].append(f"Skeleton mismatch on {role}")

for key in SOUNDS:
    sp = f"/Game/Weapons/FrontierBow_Apex_20261222/Audio/S_FrontierApex_{key}.S_FrontierApex_{key}"
    snd = unreal.load_asset(sp)
    if not snd:
        report["errors"].append(f"Failed to load sound: {sp}")
    else:
        cur_lb = snd.get_editor_property("loading_behavior")
        if cur_lb != unreal.SoundWaveLoadingBehavior.FORCE_INLINE:
            snd.set_editor_property("loading_behavior", unreal.SoundWaveLoadingBehavior.FORCE_INLINE)
            unreal.EditorAssetLibrary.save_loaded_asset(snd, False)
        report["sounds"][key] = {
            "duration": round(float(snd.get_editor_property("duration")), 4),
            "loading_behavior": str(snd.get_editor_property("loading_behavior")),
        }

bows = json.loads((PRJ / "Content/ColdSteelData/bows.json").read_text(encoding="utf8"))
fc = bows["bow_frontier_compound"]
report["configs"]["bows_viewmodel"] = fc.get("bow_viewmodel", "")
report["configs"]["bows_scale"] = fc.get("bow_scale")
report["configs"]["bows_draw_anchor"] = fc.get("draw_anchor_cm")
if fc.get("bow_viewmodel") != mesh_path:
    report["errors"].append("bows.json bow_viewmodel mismatch")

outfits = json.loads((PRJ / "Content/ColdSteelData/modular_outfits.json").read_text(encoding="utf8"))
base_has = mesh_path in outfits.get("profiles", {})
kait_has = mesh_path in outfits.get("body_variants", {}).get("kaitlin", {}).get("profiles", {})
report["configs"]["outfits_jason"] = base_has
report["configs"]["outfits_kaitlin"] = kait_has
if not (base_has and kait_has):
    report["errors"].append("modular_outfits.json missing Jason/Kaitlin entry")

OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
print(f"VERIFY_DONE errors={len(report['errors'])} anims={len(report['animations'])} sounds={len(report['sounds'])}")
for err in report["errors"]:
    unreal.log_error(f"[FrontierBowVerify] {err}")
