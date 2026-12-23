"""Surgical UE 5.8 Fix for M249 Ammo Box Flickering / Detachment / Melee Spike:
Locks PKM_Box & New_PKM_Box (plus corrupted non-reload mechanical tracks) to exact
idle[0] L_ref across all 24 non-reload A_M249_MW19_* AnimSequences:
  - Fixes melee_hit_01 / melee_miss_01 single-frame 11.75 cm / 41.53 deg box, cover,
    tray, trigger, charge & 15.51 cm belt teleport spikes (f1, f3, f13, f15, f19).
  - Fixes sprint_loop 2.80 cm (4.13 cm p2p) bouncing box & 7.23 cm detached belt +
    sprint_in/sprint_out 0.54 cm seam.
  - Fixes holster 2.51 cm box drop & 4.36 cm detached belt.
  - Fixes fire 0.29 cm / 1.86 deg hipfire box rattle & 0.68 deg cover rattle (matching
    fire_ads rock-solid 0.00 deg box while preserving authentic firing belt whip).
  - Fixes jog_out / jog_loop / super_sprint_* / draw / inspect / walk_loop micro-drift.
  - Preserves all 54 arm/hand/finger bones + WPN_root 100% untouched, preserves
    draw_first & reload_smag_empty -11.5 cm charging-handle travel, preserves fire &
    fire_ads trigger pull and belt whip, and leaves reload & reload_empty untouched.
"""
import json, math
from datetime import datetime
from pathlib import Path
import unreal as u

SK_PATH = "/Game/Weapons/M249/SK_M249_V7"
ANIM_ROOT = "/Game/Weapons/M249_MW19_R2/Animations"
BC_PATH = "/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel"
RECEIPT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249_MW19_GMod_20261221\Game_R1\ue_box_flicker_fix_receipt.json")

NON_RELOAD_CLIPS = [
    "ads_in", "ads_out", "aim_idle", "draw", "draw_first",
    "fire", "fire_ads", "holster", "idle", "inspect", "inspect_smag",
    "jog_loop", "jog_out", "melee_hit_01", "melee_miss_01",
    "reload_smag", "reload_smag_empty",
    "sprint_in", "sprint_loop", "sprint_out",
    "super_sprint_in", "super_sprint_loop", "super_sprint_out",
    "walk_loop",
]
CHARGE_ACTIVE_CLIPS = {"draw_first", "reload_smag_empty"}
FIRE_CLIPS = {"fire", "fire_ads"}
LOCK_BELT_CLIPS = {
    "melee_hit_01", "melee_miss_01",
    "sprint_in", "sprint_loop", "sprint_out",
    "jog_out", "holster",
    "super_sprint_in", "super_sprint_loop", "super_sprint_out",
}

BELT_BONES = (
    [f"PKM_Belt_{i:02d}" for i in range(9)]
    + [f"PKM_Belt_Link_{i:02d}" for i in range(8)]
    + [f"New_PKM_Belt_{i:02d}" for i in range(9)]
    + [f"New_PKM_Belt_Link_{i:02d}" for i in range(8)]
)
CORE_LOCK_BONES = ["PKM_Box", "New_PKM_Box", "PKM_Cover", "PKM_Tray"]
CHARGE_BONES = ["PKM_Charge", "PKM_InnerCarrier", "WPN_bolt"]
TRIGGER_BONES = ["PKM_Trigger", "WPN_Trigger"]


def vsub(a, b): return (a.x - b.x, a.y - b.y, a.z - b.z)
def vlen(v): return math.sqrt(v[0]*v[0] + v[1]*v[1] + v[2]*v[2])
def qang(a, b):
    d = abs(a.x*b.x + a.y*b.y + a.z*b.z + a.w*b.w)
    return math.degrees(2.0 * math.acos(min(1.0, max(0.0, d))))


EAL = u.EditorAssetLibrary
sk = u.load_asset(SK_PATH)
bc = u.load_asset(BC_PATH)
idle = u.load_asset(f"{ANIM_ROOT}/A_M249_MW19_idle")
assert sk and bc and idle, "Missing SK_M249_V7, BC_M4Viewmodel, or A_M249_MW19_idle"

all_lock_candidates = CORE_LOCK_BONES + CHARGE_BONES + TRIGGER_BONES + BELT_BONES
ref_poses = dict(zip(
    all_lock_candidates,
    u.AnimationLibrary.get_bone_poses_for_time(idle, all_lock_candidates, 0.0, False, sk),
))

# Snapshot untouched guard bones (WPN_root, hand_l, hand_r) before patch to guarantee 0.000 drift!
guard_bones = ["WPN_root", "hand_l", "hand_r"]
results = {}

for cname in NON_RELOAD_CLIPS:
    ap = f"{ANIM_ROOT}/A_M249_MW19_{cname}"
    seq = u.load_asset(ap)
    assert seq is not None, f"Missing {ap}"
    dmi = seq.get_editor_property("data_model_interface")
    nkeys = int(dmi.get_number_of_keys())
    dur = float(seq.get_play_length())

    lock_list = list(CORE_LOCK_BONES)
    if cname not in CHARGE_ACTIVE_CLIPS:
        lock_list.extend(CHARGE_BONES)
    if cname not in FIRE_CLIPS:
        lock_list.extend(TRIGGER_BONES)
    if cname in LOCK_BELT_CLIPS:
        lock_list.extend(BELT_BONES)

    # Check if any lock bone actually deviates (> 0.002 cm or > 0.01 deg) before modifying
    before_max_box_dp = 0.0
    before_max_box_dr = 0.0
    before_max_any_dp = 0.0
    before_max_any_dr = 0.0
    for f in range(nkeys):
        t = min(dur, f / 60.0) if nkeys > 1 else 0.0
        ps = u.AnimationLibrary.get_bone_poses_for_time(seq, lock_list, t, False, sk)
        for bn, p in zip(lock_list, ps):
            r = ref_poses[bn]
            dp = vlen(vsub(p.translation, r.translation)) * 100.0
            dr = qang(p.rotation, r.rotation)
            if dp > before_max_any_dp: before_max_any_dp = dp
            if dr > before_max_any_dr: before_max_any_dr = dr
            if bn == "PKM_Box":
                if dp > before_max_box_dp: before_max_box_dp = dp
                if dr > before_max_box_dr: before_max_box_dr = dr

    if before_max_any_dp < 0.005 and before_max_any_dr < 0.02:
        results[cname] = {
            "modified": False, "nkeys": nkeys,
            "before_box_cm": round(before_max_box_dp, 4), "before_box_deg": round(before_max_box_dr, 3),
            "after_box_cm": round(before_max_box_dp, 4), "after_box_deg": round(before_max_box_dr, 3),
        }
        u.log(f"SKIP_CLEAN {cname:20s}: box=({before_max_box_dp:.4f}cm,{before_max_box_dr:.3f}d)")
        continue

    # Capture guard bones at f0, mid, end before edit
    sample_ts = [0.0, dur * 0.5, dur]
    guards_before = [u.AnimationLibrary.get_bone_poses_for_time(seq, guard_bones, t, False, sk) for t in sample_ts]

    seq.set_editor_property("bone_compression_settings", bc)
    ctrl = seq.get_editor_property("controller")
    ctrl.open_bracket(f"Lock M249 box & mechanical tracks ({cname})", False)
    try:
        for bn in lock_list:
            r = ref_poses[bn]
            ok = ctrl.set_bone_track_keys(
                bn,
                [r.translation] * nkeys,
                [r.rotation] * nkeys,
                [r.scale3d] * nkeys,
                False,
            )
            assert ok, f"set_bone_track_keys failed: {cname}.{bn}"
    finally:
        ctrl.close_bracket(False)

    if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
        assert u.WeaponAnimationAuthoring.finalize_authored_animation(seq), f"finalize failed: {ap}"
    assert EAL.save_loaded_asset(seq, False), f"save failed: {ap}"

    # Readback verify AFTER save!
    after_max_box_dp = 0.0
    after_max_box_dr = 0.0
    after_max_any_dp = 0.0
    after_max_any_dr = 0.0
    for f in range(nkeys):
        t = min(dur, f / 60.0) if nkeys > 1 else 0.0
        ps = u.AnimationLibrary.get_bone_poses_for_time(seq, lock_list, t, False, sk)
        for bn, p in zip(lock_list, ps):
            r = ref_poses[bn]
            dp = vlen(vsub(p.translation, r.translation)) * 100.0
            dr = qang(p.rotation, r.rotation)
            if dp > after_max_any_dp: after_max_any_dp = dp
            if dr > after_max_any_dr: after_max_any_dr = dr
            if bn == "PKM_Box":
                if dp > after_max_box_dp: after_max_box_dp = dp
                if dr > after_max_box_dr: after_max_box_dr = dr

    guard_err_cm = 0.0
    guard_err_deg = 0.0
    for ti, t in enumerate(sample_ts):
        ga = u.AnimationLibrary.get_bone_poses_for_time(seq, guard_bones, t, False, sk)
        for pb, pa in zip(guards_before[ti], ga):
            guard_err_cm = max(guard_err_cm, vlen(vsub(pb.translation, pa.translation)) * 100.0)
            guard_err_deg = max(guard_err_deg, qang(pb.rotation, pa.rotation))

    assert after_max_box_dp < 0.005 and after_max_box_dr < 0.05, f"Box readback fail on {cname}: {after_max_box_dp}cm {after_max_box_dr}d"
    assert after_max_any_dp < 0.005 and after_max_any_dr < 0.05, f"Mech readback fail on {cname}: {after_max_any_dp}cm {after_max_any_dr}d"
    assert guard_err_cm < 0.005 and guard_err_deg < 0.05, f"Guard bone drift on {cname}: {guard_err_cm}cm {guard_err_deg}d"

    results[cname] = {
        "modified": True, "nkeys": nkeys, "locked_bones": len(lock_list),
        "before_box_cm": round(before_max_box_dp, 3), "before_box_deg": round(before_max_box_dr, 2),
        "before_any_cm": round(before_max_any_dp, 3), "before_any_deg": round(before_max_any_dr, 2),
        "after_box_cm": round(after_max_box_dp, 4), "after_box_deg": round(after_max_box_dr, 3),
        "after_any_cm": round(after_max_any_dp, 4), "after_any_deg": round(after_max_any_dr, 3),
        "guard_drift_cm": round(guard_err_cm, 5), "guard_drift_deg": round(guard_err_deg, 4),
    }
    u.log(f"FIXED {cname:20s}: Box ({before_max_box_dp:5.2f}cm,{before_max_box_dr:5.1f}d) -> ({after_max_box_dp:.4f}cm,{after_max_box_dr:.3f}d) | Any ({before_max_any_dp:5.2f}cm,{before_max_any_dr:5.1f}d) -> ({after_max_any_dp:.4f}cm) | guard=({guard_err_cm:.5f}cm)")

# Sanity-verify draw_first & reload_smag_empty charging handle excursion survived 100%!
for cname in ("draw_first", "reload_smag_empty"):
    seq = u.load_asset(f"{ANIM_ROOT}/A_M249_MW19_{cname}")
    dmi = seq.get_editor_property("data_model_interface")
    nkeys = int(dmi.get_number_of_keys())
    dur = float(seq.get_play_length())
    mx_chg = max(
        vlen(vsub(u.AnimationLibrary.get_bone_poses_for_time(seq, ["PKM_Charge"], min(dur, f/60.0), False, sk)[0].translation, ref_poses["PKM_Charge"].translation)) * 100.0
        for f in range(0, nkeys, 2)
    )
    assert mx_chg > 10.5, f"Charging handle lost on {cname}: {mx_chg:.2f}cm"
    results[cname]["verified_charge_cm"] = round(mx_chg, 2)
    u.log(f"CHARGE_OK {cname}: {mx_chg:.2f}cm")

RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH.write_text(json.dumps({
    "timestamp": datetime.now().isoformat(),
    "modified_count": sum(1 for v in results.values() if v.get("modified")),
    "clips": results,
}, indent=2), encoding="utf-8")
u.log("M249_BOX_FLICKER_FIX_ALL_OK")
