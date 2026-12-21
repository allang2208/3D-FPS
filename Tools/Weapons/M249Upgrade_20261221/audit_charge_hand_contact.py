"""Measure exact 3D hand_r (palm/index/middle) vs REAL M249 charging handle knob (currently M249_Factory_Tray)
across draw_first, reload_empty, reload_smag_empty, and fire in live /Game/Weapons/M249_MW19_R2/Animations/!
Uses UE AnimationLibrary to sample exact component-space bone transforms at every frame (60Hz)."""
import json, math
from pathlib import Path
import unreal as u

OUT = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\Audit\m249_charge_hand_audit.json")
sk = u.load_asset("/Game/Weapons/M249/SK_M249_V7")
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
a = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 500), u.Rotator(), transient=True)
comp = a.skeletal_mesh_component
comp.set_skeletal_mesh_asset(sk)
n_bones = comp.get_num_bones()
all_bones = [str(comp.get_bone_name(i)) for i in range(n_bones)]
bidx = {bn: i for i, bn in enumerate(all_bones)}
parents = []
g_ref = {}
for i, bn in enumerate(all_bones):
    pn = str(comp.get_parent_bone(bn))
    parents.append(bidx[pn] if pn in bidx else -1)
    xf = comp.get_socket_transform(bn, u.RelativeTransformSpace.RTS_COMPONENT)
    g_ref[bn] = xf
actors_sub.destroy_actor(a)

# Exact real charging handle knob center in SK_M249_V7 component space (from Blender F3 audit:
# Blender world cm = [10.6, 29.8, -2.0] -> UE component cm = [10.6, -29.8, -2.0]!)
# Let us compute it relative to WPN_root and relative to PKM_Charge at ref pose!
# Note: verify WPN_root ref pos in UE vs Blender!
wpn_ref = g_ref["WPN_root"]
chg_ref = g_ref["PKM_Charge"]
tray_ref = g_ref["PKM_Tray"]
u.log(f"REF_UE WPN_root={wpn_ref.translation} PKM_Charge={chg_ref.translation} PKM_Tray={tray_ref.translation}")

# Real charging handle knob center in UE component space (Y flipped from Blender [10.6, 29.8, -2.0]):
knob_ref_ue = u.Vector(10.6, -29.8, -2.0)
knob_in_chg = u.MathLibrary.inverse_transform_location(chg_ref, knob_ref_ue)
knob_in_wpn = u.MathLibrary.inverse_transform_location(wpn_ref, knob_ref_ue)
u.log(f"KNOB_IN_PKM_CHARGE={knob_in_chg} KNOB_IN_WPN_ROOT={knob_in_wpn}")

report = {
    "wpn_ref": [wpn_ref.translation.x, wpn_ref.translation.y, wpn_ref.translation.z],
    "chg_ref": [chg_ref.translation.x, chg_ref.translation.y, chg_ref.translation.z],
    "knob_in_chg": [knob_in_chg.x, knob_in_chg.y, knob_in_chg.z],
    "clips": {},
}

for clip in ("draw_first", "reload_empty", "reload_smag_empty", "fire"):
    seq = u.load_asset(f"/Game/Weapons/M249_MW19_R2/Animations/A_M249_MW19_{clip}")
    dmi = seq.get_editor_property("data_model_interface")
    nkeys = int(dmi.get_number_of_keys())
    sec = float(seq.get_play_length())
    rows = []
    for k in range(nkeys):
        t = sec * (k / max(1, nkeys - 1))
        l_poses = u.AnimationLibrary.get_bone_poses_for_time(seq, all_bones, t, False, sk)
        g_poses = [None] * n_bones
        for i, l_xf in enumerate(l_poses):
            p = parents[i]
            g_poses[i] = l_xf if p < 0 else u.MathLibrary.compose_transforms(l_xf, g_poses[p])
        wpn_g = g_poses[bidx["WPN_root"]]
        chg_g = g_poses[bidx["PKM_Charge"]]
        # Right hand grip point: midpoint of index_01_r & middle_01_r (or hand_r)
        hr_g = g_poses[bidx["hand_r"]]
        idx_g = g_poses[bidx["index_02_r"]] if "index_02_r" in bidx else hr_g
        mid_g = g_poses[bidx["middle_02_r"]] if "middle_02_r" in bidx else hr_g
        finger_pos = u.Vector(
            0.5 * (idx_g.translation.x + mid_g.translation.x),
            0.5 * (idx_g.translation.y + mid_g.translation.y),
            0.5 * (idx_g.translation.z + mid_g.translation.z),
        )
        knob_pos = u.MathLibrary.transform_location(chg_g, knob_in_chg)
        # Express both in WPN_root local space (cm!)
        knob_w = u.MathLibrary.inverse_transform_location(wpn_g, knob_pos)
        fing_w = u.MathLibrary.inverse_transform_location(wpn_g, finger_pos)
        hand_w = u.MathLibrary.inverse_transform_location(wpn_g, hr_g.translation)
        chg_delta_y = (knob_w.y - knob_in_wpn.y) * 100.0  # convert WPN_root m-scale to cm!
        # Wait: check WPN_root scale!
        ws = wpn_g.scale3d.x
        dist_cm = u.MathLibrary.vector_distance(knob_pos, finger_pos)
        # Delta along gun longitudinal axis (WPN_root Y)
        dy_cm = (knob_w.y - knob_in_wpn.y) * ws
        fing_dy_cm = (fing_w.y - knob_in_wpn.y) * ws
        rows.append({
            "f": k, "t": round(t, 3),
            "chg_dy_cm": round(dy_cm, 2),
            "fing_dy_cm": round(fing_dy_cm, 2),
            "fing_knob_dist_cm": round(dist_cm, 2),
            "fing_w_cm": [round(fing_w.x * ws, 2), round(fing_w.y * ws, 2), round(fing_w.z * ws, 2)],
            "knob_w_cm": [round(knob_w.x * ws, 2), round(knob_w.y * ws, 2), round(knob_w.z * ws, 2)],
        })
    # Summarize active charging window (|chg_dy_cm| > 0.3)
    active = [r for r in rows if abs(r["chg_dy_cm"]) > 0.3]
    peak = max(rows, key=lambda r: abs(r["chg_dy_cm"]))
    min_dist = min(rows, key=lambda r: r["fing_knob_dist_cm"])
    report["clips"][clip] = {
        "nkeys": nkeys, "sec": round(sec, 3),
        "peak_charge": peak,
        "closest_hand": min_dist,
        "active_window": [active[0]["t"], active[-1]["t"]] if active else None,
        "active_samples": active[::max(1, len(active)//16)] if active else [],
    }
    u.log(f"CHARGE_HAND [{clip:17s}] peak_dy={peak['chg_dy_cm']:6.2f}cm @t={peak['t']:.2f}s "
          f"(fing_dy={peak['fing_dy_cm']:6.2f}cm dist={peak['fing_knob_dist_cm']:.2f}cm) "
          f"closest={min_dist['fing_knob_dist_cm']:.2f}cm @t={min_dist['t']:.2f}s")

OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
u.log("M249_CHARGE_HAND_AUDIT_DONE")
