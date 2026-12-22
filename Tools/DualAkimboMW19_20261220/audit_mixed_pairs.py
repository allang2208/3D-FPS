"""Automated 16-pair mixed-gun clearance, finger-trigger alignment, bone-length, and state-seam auditor."""
from pathlib import Path
import json
import sys
import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
WORLD = WORK / "WorldCache"
CLIPS = WORK / "Clips"

sys.path.insert(0, str(HERE))
from retarget_all import load_pistol_specs, D, inv, xform, norm, V9_NAMES, V9_PAR, V9_REST

def audit():
    specs = load_pistol_specs()
    # Subsample gun surface points to ~600 pts per gun for fast exact surface-to-surface KDTree checks
    surf = {}
    for tag, sp in specs.items():
        pts = sp["pts_frame"]
        sub = pts[:: max(1, len(pts) // 600)].copy()
        if tag == "G18":
            # Also include standard mag points + separate drum shell cloud
            drum = sp["drum_pts"]
            surf["G18_drum"] = np.vstack([sub, drum[:: max(1, len(drum) // 250)]])
        surf[tag] = sub

    print("=== 1. PER-PISTOL FINGER LENGTH, TRIGGER ALIGNMENT & SEAM CONTINUITY ===")
    # Check bone lengths, index trigger proximity, and clip boundary continuity
    per_gun_report = {}
    finger_bones = [
        (i, V9_NAMES[i], int(V9_PAR[i]))
        for i in range(88)
        if any(V9_NAMES[i].startswith(d + "_") for d in ("thumb", "index", "middle", "ring", "pinky"))
        and int(V9_PAR[i]) >= 0
    ]
    rest_lens = {i: float(norm(V9_REST[i, :3, 3] - V9_REST[p, :3, 3])) for i, _, p in finger_bones}

    for tag, sp in specs.items():
        wp = sp["wp"]
        names = sp["names"]
        trig_local = sp["trig_pos"]
        per_gun_report[tag] = {}
        for side in ("r", "l"):
            s_ax = -1.0 if side == "r" else 1.0
            idle = np.load(WORLD / tag / side / "idle.npz")["p"].astype("d")
            idle_e = np.load(WORLD / tag / side / "idle_empty.npz")["p"].astype("d")
            fire = np.load(WORLD / tag / side / "fire.npz")["p"].astype("d")
            re_e = np.load(WORLD / tag / side / "reload_empty.npz")["p"].astype("d")
            sp_c = np.load(WORLD / tag / side / "sprint.npz")["p"].astype("d")

            # Check bone length deviation across idle, fire, reload_empty
            max_len_pct = 0.0
            for arr in (idle[::20], fire[::5], re_e[::10]):
                for bi, bn, pi in finger_bones:
                    if not bn.endswith(f"_{side}"):
                        continue
                    L = norm(arr[:, bi, :3, 3] - arr[:, pi, :3, 3])
                    pct = float(np.abs(L - rest_lens[bi]).max() / max(rest_lens[bi], 1e-4) * 100.0)
                    max_len_pct = max(max_len_pct, pct)

            # Check index fingertip distance to trigger on idle & fire[2] (pull)
            j3 = names.index(f"index_03_{side}")
            def tip_to_trig(frame_pose):
                g = frame_pose[wp] @ D
                tip_w = frame_pose[j3, :3, 3] + frame_pose[j3, :3, 0] * (s_ax * 2.45)
                tip_g = (inv(g) @ np.append(tip_w, 1.0))[:3]
                return tip_g, float(norm(tip_g - trig_local))

            tip_i, dist_i = tip_to_trig(idle[0])
            tip_f, dist_f = tip_to_trig(fire[2])

            # Check clip seam closure in UE channel space
            def ch_diff(a_name, f_a, b_name, f_b):
                ca = np.load(CLIPS / tag / side / f"{a_name}.npz")["channels"][f_a, :, :3] * 100.0
                cb = np.load(CLIPS / tag / side / f"{b_name}.npz")["channels"][f_b, :, :3] * 100.0
                return float(norm(ca - cb).max())

            seams = dict(
                idle_loop=ch_diff("idle", -1, "idle", 0),
                sprint_loop=ch_diff("sprint", -1, "sprint", 0),
                sp_in_start=ch_diff("sprint_in", 0, "idle", 0),
                sp_in_end=ch_diff("sprint_in", -1, "sprint", 0),
                sp_out_start=ch_diff("sprint_out", 0, "sprint", 0),
                sp_out_end=ch_diff("sprint_out", -1, "idle", 0),
                super_loop=ch_diff("super_sprint", -1, "super_sprint", 0),
                super_in_start=ch_diff("super_sprint_in", 0, "sprint", 0),
                super_in_end=ch_diff("super_sprint_in", -1, "super_sprint", 0),
                super_out_start=ch_diff("super_sprint_out", 0, "super_sprint", 0),
                super_out_end=ch_diff("super_sprint_out", -1, "idle", 0),
                fire_end=ch_diff("fire", -1, "idle", 0),
                fire_last_end=ch_diff("fire_last", -1, "idle_empty", 0),
                equip_first_end=ch_diff("equip_first", -1, "idle", 0),
                equip_first_e_end=ch_diff("equip_first_empty", -1, "idle_empty", 0),
                reload_start=ch_diff("reload", 0, "idle", 0),
                reload_end=ch_diff("reload", -1, "idle", 0),
                reload_e_start=ch_diff("reload_empty", 0, "idle_empty", 0),
                reload_e_end=ch_diff("reload_empty", -1, "idle", 0),
                qc_start=ch_diff("quickcombat", 0, "idle", 0),
                qc_end=ch_diff("quickcombat", -1, "idle", 0),
            )
            max_seam = max(seams.values())
            print(f"  {tag:12s}/{side}: lenErr={max_len_pct:.4f}% | tip@idle={tip_i.round(2)} (dTrig={dist_i:.2f}cm) tip@fire={tip_f.round(2)} (dTrig={dist_f:.2f}cm) | maxSeam={max_seam:.4f}cm")
            per_gun_report[tag][side] = dict(len_err_pct=round(max_len_pct, 5), tip_idle=tip_i.round(3).tolist(),
                                             d_trig_idle=round(dist_i, 3), d_trig_fire=round(dist_f, 3),
                                             max_seam_cm=round(max_seam, 5))

    print("\n=== 2. ALL 16 MIXED-GUN PAIR (+ G18 DRUM50) SURFACE CLEARANCE AUDIT ===")
    models = ["M1911", "PitViper2011", "DesertEagle", "G18", "G18_drum"]
    roles_check = ["idle", "equip", "equip_first", "fire", "reload", "reload_empty", "sprint", "super_sprint", "inspect", "quickcombat", "quickcombat_left"]
    worst_global = 999.0
    worst_case = ""
    pair_summary = []

    for r_key in models:
        r_tag = "G18" if r_key == "G18_drum" else r_key
        r_drum = (r_key == "G18_drum")
        for l_key in models:
            l_tag = "G18" if l_key == "G18_drum" else l_key
            l_drum = (l_key == "G18_drum")
            min_pair_gap = 999.0
            min_pair_role = ""
            for role in roles_check:
                r_role = f"{role}_drum" if (r_drum and role in ("reload", "reload_empty", "inspect")) else role
                l_role = f"{role}_drum" if (l_drum and role in ("reload", "reload_empty", "inspect")) else role
                pr = np.load(WORLD / r_tag / "r" / f"{r_role}.npz")["p"].astype("d")
                pl = np.load(WORLD / l_tag / "l" / f"{l_role}.npz")["p"].astype("d")
                n_min = min(len(pr), len(pl))
                wp_r = specs[r_tag]["wp"]
                wp_l = specs[l_tag]["wp"]
                pts_r = surf[r_key]
                pts_l = surf[l_key]
                # Sample every 2nd frame (and every frame for quickcombat/fire)
                step = 1 if role.startswith(("quickcombat", "fire")) else 3
                for f in range(0, n_min, step):
                    gr = pr[f, wp_r] @ D
                    gl = pl[f, wp_l] @ D
                    # Fast reject if centers > 45cm apart
                    if norm(gr[:3, 3] - gl[:3, 3]) > 48.0:
                        continue
                    wr = xform(pts_r, gr)
                    wl = xform(pts_l, gl)
                    dmin = float(cKDTree(wl).query(wr)[0].min())
                    if dmin < min_pair_gap:
                        min_pair_gap = dmin
                        min_pair_role = f"{role}@f{f}"
            status = "PASS" if min_pair_gap >= 2.0 else ("TIGHT" if min_pair_gap >= 0.8 else "COLLIDE")
            if min_pair_gap < worst_global:
                worst_global = min_pair_gap
                worst_case = f"{r_key} + {l_key} ({min_pair_role})"
            pair_summary.append(dict(right=r_key, left=l_key, min_gap_cm=round(min_pair_gap, 2), at=min_pair_role, status=status))
            if r_key == l_key or "DesertEagle" in (r_key, l_key) or "G18_drum" in (r_key, l_key) or status != "PASS":
                print(f"  R={r_key:12s} + L={l_key:12s} : minGap={min_pair_gap:5.2f} cm @ {min_pair_role:22s} [{status}]")

    print(f"\nGLOBAL WORST MIXED-PAIR CLEARANCE across all 25 combos (16 base + drum50): {worst_global:.2f} cm @ {worst_case}")
    (WORK / "mixed_pair_audit.json").write_text(
        json.dumps(dict(per_gun=per_gun_report, pairs=pair_summary, worst_cm=round(worst_global, 3), worst_case=worst_case), indent=2),
        encoding="utf8",
    )


if __name__ == "__main__":
    audit()
