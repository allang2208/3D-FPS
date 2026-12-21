"""Audit ALL 26 A_M249_MW19_* clips for PKM_Charge excursion + hand_r/hand_l proximity,
AND audit auxiliary M249 meshes (Bipod, SideMag 30/45, DropMag, CommonRail) materials."""
import json
from pathlib import Path
import unreal as u

OUT = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\Audit\m249_full_clips_and_aux_audit.json")
sk = u.load_asset("/Game/Weapons/M249/SK_M249_V7")
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
a = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 500), u.Rotator(), transient=True)
comp = a.skeletal_mesh_component
comp.set_skeletal_mesh_asset(sk)
n_bones = comp.get_num_bones()
all_bones = [str(comp.get_bone_name(i)) for i in range(n_bones)]
bidx = {bn: i for i, bn in enumerate(all_bones)}
parents = [bidx[str(comp.get_parent_bone(bn))] if str(comp.get_parent_bone(bn)) in bidx else -1 for bn in all_bones]
g_ref = {bn: comp.get_socket_transform(bn, u.RelativeTransformSpace.RTS_COMPONENT) for bn in all_bones}
actors_sub.destroy_actor(a)

wpn_ref = g_ref["WPN_root"]
chg_ref = g_ref["PKM_Charge"]
# Real charging handle outer knob (Blender [11.6, 29.8, -2.0] cm -> UE [11.6, -29.8, -2.0] cm)
knob_ref_ue = u.Vector(11.6, -29.8, -2.0)
knob_in_chg = u.MathLibrary.inverse_transform_location(chg_ref, knob_ref_ue)
knob_in_wpn = u.MathLibrary.inverse_transform_location(wpn_ref, knob_ref_ue)

# Check exact WPN_root local unit scale & orientation!
wpn_scale = wpn_ref.scale3d.x
u.log(f"WPN_ROOT_SCALE={wpn_scale} KNOB_IN_WPN_CM=({knob_in_wpn.x*wpn_scale:.2f}, {knob_in_wpn.y*wpn_scale:.2f}, {knob_in_wpn.z*wpn_scale:.2f})")

clips = [
    "draw_first", "idle", "ads_in", "aim_idle", "fire_ads",
    "ads_out", "fire", "reload", "reload_empty", "reload_smag",
    "reload_smag_empty", "inspect", "inspect_smag", "draw", "holster",
    "walk_loop", "jog_loop", "jog_out", "sprint_in", "sprint_loop",
    "sprint_out", "super_sprint_in", "super_sprint_loop", "super_sprint_out",
    "melee_miss_01", "melee_hit_01",
]

def mid_finger(g_poses, side):
    i_b = bidx.get(f"index_02_{side}", bidx[f"hand_{side}"])
    m_b = bidx.get(f"middle_02_{side}", bidx[f"hand_{side}"])
    p1 = g_poses[i_b].translation
    p2 = g_poses[m_b].translation
    return u.Vector(0.5*(p1.x+p2.x), 0.5*(p1.y+p2.y), 0.5*(p1.z+p2.z))

clip_results = {}
for clip in clips:
    seq = u.load_asset(f"/Game/Weapons/M249_MW19_R2/Animations/A_M249_MW19_{clip}")
    if not seq:
        continue
    dmi = seq.get_editor_property("data_model_interface")
    nkeys = int(dmi.get_number_of_keys())
    sec = float(seq.get_play_length())
    max_dy = 0.0
    max_dy_t = 0.0
    min_r = (999.0, 0.0, 0.0)
    min_l = (999.0, 0.0, 0.0)
    detail = []
    # Check every frame (fast for 26 clips, ~3500 total frames)
    step = 1 if clip in ("draw_first", "reload", "reload_empty", "reload_smag", "reload_smag_empty", "fire", "fire_ads", "inspect", "inspect_smag") else 4
    for k in range(0, nkeys, step):
        t = sec * (k / max(1, nkeys - 1))
        l_poses = u.AnimationLibrary.get_bone_poses_for_time(seq, all_bones, t, False, sk)
        g_poses = [None] * n_bones
        for i, l_xf in enumerate(l_poses):
            p = parents[i]
            g_poses[i] = l_xf if p < 0 else u.MathLibrary.compose_transforms(l_xf, g_poses[p])
        wpn_g = g_poses[bidx["WPN_root"]]
        chg_g = g_poses[bidx["PKM_Charge"]]
        ws = wpn_g.scale3d.x
        knob_pos = u.MathLibrary.transform_location(chg_g, knob_in_chg)
        knob_w = u.MathLibrary.inverse_transform_location(wpn_g, knob_pos)
        dy_cm = (knob_w.y - knob_in_wpn.y) * ws
        fr = mid_finger(g_poses, "r")
        fl = mid_finger(g_poses, "l")
        dr = u.MathLibrary.vector_distance(knob_pos, fr)
        dl = u.MathLibrary.vector_distance(knob_pos, fl)
        if abs(dy_cm) > abs(max_dy):
            max_dy = dy_cm
            max_dy_t = t
        if dr < min_r[0]:
            min_r = (dr, t, dy_cm)
        if dl < min_l[0]:
            min_l = (dl, t, dy_cm)
        if clip in ("reload_smag_empty", "draw_first", "reload_empty") and (abs(dy_cm) > 0.2 or dr < 8.0 or dl < 8.0):
            fr_w = u.MathLibrary.inverse_transform_location(wpn_g, fr)
            fl_w = u.MathLibrary.inverse_transform_location(wpn_g, fl)
            detail.append({
                "f": k, "t": round(t, 3), "dy": round(dy_cm, 2),
                "dr": round(dr, 2), "dl": round(dl, 2),
                "fr_dy": round((fr_w.y - knob_in_wpn.y) * ws, 2),
                "fl_dy": round((fl_w.y - knob_in_wpn.y) * ws, 2),
            })
    clip_results[clip] = {
        "nkeys": nkeys, "sec": round(sec, 3),
        "max_dy_cm": round(max_dy, 2), "max_dy_t": round(max_dy_t, 3),
        "min_r_cm": [round(min_r[0], 2), round(min_r[1], 3), round(min_r[2], 2)],
        "min_l_cm": [round(min_l[0], 2), round(min_l[1], 3), round(min_l[2], 2)],
        "detail_count": len(detail),
        "detail": detail[:60],
    }
    if abs(max_dy) > 0.2 or min_r[0] < 8.0 or min_l[0] < 8.0:
        u.log(f"CLIP {clip:18s} max_dy={max_dy:6.2f}cm@t={max_dy_t:.2f}s minR={min_r[0]:.2f}cm@t={min_r[1]:.2f}s minL={min_l[0]:.2f}cm@t={min_l[1]:.2f}s")

# Audit auxiliary M249 meshes
aux_paths = [
    "/Game/Weapons/M249/Bipod/SM_M249_Bipod_Base",
    "/Game/Weapons/M249/Bipod/SM_M249_Bipod_LegA",
    "/Game/Weapons/M249/Bipod/SM_M249_Bipod_LegB",
    "/Game/Weapons/M249/SideMagazine20261108/Meshes/SM_m249_side_mag_30",
    "/Game/Weapons/M249/SideMagazine20261108/Meshes/SM_m249_side_mag_45",
    "/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_m249",
    "/Game/Weapons/M249/CommonOptics20261108/SM_M249_CommonRail",
]
aux_info = {}
for p in aux_paths:
    sm = u.load_asset(p)
    if not sm:
        aux_info[p] = None
        continue
    mats = []
    for i, smat in enumerate(sm.static_materials):
        mi = smat.material_interface
        mats.append({
            "idx": i,
            "slot": str(smat.material_slot_name),
            "mat": mi.get_path_name() if mi else None,
        })
    aux_info[p] = {"num_lods": sm.get_num_lods(), "mats": mats}
    u.log(f"AUX {p}: {mats}")

OUT.write_text(json.dumps({"clips": clip_results, "aux": aux_info}, indent=2), encoding="utf-8")
u.log("FULL_AUDIT_OK")
