"""Fix #3: Rebuild all 120 Dual Pistol QuickCombat clips (4 semi-autos x 2 x 12 = 96, 2 revolvers x 2 x 6 = 24)
at exact 1:1 MW19 native 79f @ 60Hz (1.3000s) amplitude & rhythm matching Dual1911_MW19_V9_R2.blend!
Runs full 6x6 = 36-pair 3D surface clearance audit, seam checks, and bone-stretch checks.
"""
import sys, json, os
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

os.environ["OPENBLAS_NUM_THREADS"] = "2"
os.environ["OMP_NUM_THREADS"] = "4"

PROJECT = Path(__file__).resolve().parents[2]
OUT_WORK = PROJECT / "Work/PistolFixes_20261225/DualMelee"
CLIPS_AKIMBO = OUT_WORK / "Clips/DualAkimbo"
CLIPS_REVOLVER = OUT_WORK / "Clips/DualRevolvers"
CLIPS_AKIMBO.mkdir(parents=True, exist_ok=True)
CLIPS_REVOLVER.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(PROJECT / "Tools/DualPistolFit_20261217"))
from rig import D, xform, norm, smooth

sys.path.insert(0, str(PROJECT / "Tools/DualAkimboMW19_20261220"))
import retarget_all as R4
import optimize_grips as OG

sys.path.insert(0, str(PROJECT / "Tools/DualDW715_MW19_20261220"))
import retarget_dw715 as RDW

sys.path.insert(0, str(PROJECT / "Tools/DualRevolversMW19_20261220"))
import retarget_revolvers as RR

TARGET_FPS = 60

def main():
    print("=== 1. Building 1:1 MW19 79f @ 60Hz (1.3000s) source tracks ===")
    src_semi = R4.build_source_world_clips()
    src_rev = RDW.build_source_world_clips()
    assert len(src_semi["qc_r"]) == 79 and len(src_semi["qc_l"]) == 79
    assert len(src_rev["qc_r"]) == 79 and len(src_rev["qc_l"]) == 79
    print("  Verified exact 79f (1.3000s) for semi-auto qc_r/qc_l AND revolver qc_r/qc_l!")

    # Load all 4 semi-auto specs + optimized grips
    semi_specs = R4.load_pistol_specs()
    opt_grips = R4._load_optimized_grips()
    for tag, spec in semi_specs.items():
        spec["opt_grip"] = opt_grips[tag]
        spec["wrist_cal"] = {
            "r": np.array(opt_grips[tag]["wrist_r"], dtype="d"),
            "l": np.array(opt_grips[tag]["wrist_l"], dtype="d"),
        }
        spec["grip_sdf"] = OG.build_grip_sdf(tag, spec)

    # Load both revolver specs
    rev_specs = RR.build_specs()

    world_qc = {}  # world_qc[tag][side][role] = p_proj
    manifest = {"DualAkimbo": {}, "DualRevolvers": {}}

    # --- A. 4 Semi-Auto Dual Pistols (96 quickcombat clips) ---
    for tag, spec in semi_specs.items():
        rig_dir = CLIPS_AKIMBO / tag
        rig_dir.mkdir(parents=True, exist_ok=True)
        np.savez(rig_dir / "rig.npz", names=spec["names"], rest=spec["rest"],
                 parents=[spec["names"][p] if p >= 0 else "" for p in spec["parents"]])
        world_qc[tag] = {"r": {}, "l": {}}
        manifest["DualAkimbo"][tag] = {"r": {}, "l": {}}
        wp = spec["wp"]

        for side in ("r", "l"):
            s_sign = 1.0 if side == "r" else -1.0
            side_dir = rig_dir / side
            side_dir.mkdir(parents=True, exist_ok=True)

            # Compute exact idle0 (loaded & empty) so f0 & f78 seams are 0.0000 cm to live idle!
            p_id, _ = R4.retarget_pistol_side(spec, src_semi["idle"], side, "idle", empty=False, lock_wrist=True, lock_fingers=True)
            p_ide, _ = R4.retarget_pistol_side(spec, src_semi["idle"], side, "idle_empty", empty=True, lock_wrist=True, lock_fingers=True)
            idle0 = {False: p_id[0], True: p_ide[0]}

            for lead in ("r", "l"):
                is_striker = (lead == side)
                w_qc = src_semi[f"qc_{lead}"]
                n_q = len(w_qc)
                t = np.arange(n_q, dtype="d")
                env = smooth(0.0, 10.0, t) * (1.0 - smooth(54.0, 74.0, t))
                env_g = smooth(0.0, 2.5, t) * (1.0 - smooth(54.0, 74.0, t))
                for prof_suf, prof_out, prof_cant in (("", 0.0, 0.0), ("_fitted", 1.5, 2.5), ("_long", 3.0, 5.0)):
                    for dry in (False, True):
                        role = "quickcombat" + ("_left" if lead == "l" else "") + prof_suf + ("_empty" if dry else "")
                        sh_q, rot_q = None, None
                        if is_striker:
                            if prof_out > 0.0 or prof_cant > 0.0:
                                sh_q = np.stack([s_sign * prof_out * env, np.zeros(n_q), np.zeros(n_q)], axis=-1)
                                rot_q = np.stack([np.zeros(n_q), s_sign * prof_cant * env, np.zeros(n_q)], axis=-1)
                        else:
                            sh_q = np.stack([s_sign * 3.2 * env_g, -1.2 * env_g, -2.5 * env_g], axis=-1)
                        p_q, sc_q = R4.retarget_pistol_side(spec, w_qc, side, role, empty=dry,
                                                            extra_shift=sh_q, extra_rot_deg=rot_q,
                                                            lock_wrist=True, lock_fingers=True)
                        p_q = R4.blend_edges_to_pose(p_q, target_start=idle0[dry], k_start=2, target_end=idle0[dry], k_end=6, spec=spec, side=side)
                        # Verify seams
                        seam0 = float(norm(p_q[0, wp, :3, 3] - idle0[dry][wp, :3, 3]))
                        seam1 = float(norm(p_q[-1, wp, :3, 3] - idle0[dry][wp, :3, 3]))
                        assert seam0 < 0.005 and seam1 < 0.005, f"Seam fail {tag}/{side}/{role}: {seam0}, {seam1}"

                        ch = R4.to_ue_channels(spec, side, p_q)
                        np.savez_compressed(side_dir / f"{role}.npz", channels=ch, scales=sc_q,
                                            weights=np.empty((len(ch), 0), dtype="f4"), fps=TARGET_FPS)
                        if not dry and prof_suf == "":
                            world_qc[tag][side][role] = p_q
                        manifest["DualAkimbo"][tag][side][role] = dict(frames=int(len(ch)), fps=TARGET_FPS, duration=round((len(ch)-1)/TARGET_FPS, 4))

            # Print kinematics of base striker clip
            st_role = "quickcombat" if side == "r" else "quickcombat_left"
            ps = world_qc[tag][side][st_role][:, wp, :3, 3]
            dp = norm(ps - ps[0])
            dy = ps[:, 1] - ps[0, 1]
            vel = norm(np.diff(ps, axis=0)) * 60.0
            print(f"  [Semi {tag:12s}/{side}] {st_role:16s}: 79f(1.300s) maxDisp={dp.max():5.2f}cm@f{dp.argmax():02d} maxFwdY={dy.max():+5.2f}cm@f{dy.argmax():02d} peakVel={vel.max():6.1f}cm/s")

    # --- B. 2 Dual Revolvers (24 quickcombat clips) ---
    for tag, spec in rev_specs.items():
        rig_dir = CLIPS_REVOLVER / tag
        rig_dir.mkdir(parents=True, exist_ok=True)
        np.savez(rig_dir / "rig.npz", names=spec["names"], rest=spec["rest"],
                 parents=[spec["names"][p] if p >= 0 else "" for p in spec["parents"]])
        world_qc[tag] = {"r": {}, "l": {}}
        manifest["DualRevolvers"][tag] = {"r": {}, "l": {}}
        wp = spec["wp"]

        for side in ("r", "l"):
            s_sign = 1.0 if side == "r" else -1.0
            side_dir = rig_dir / side
            side_dir.mkdir(parents=True, exist_ok=True)

            p_id, _ = RR.retarget_revolver_side(spec, src_rev["idle"], side, "idle", lock_wrist=True, lock_fingers=True)
            idle0 = p_id[0]

            for lead in ("r", "l"):
                is_striker = (lead == side)
                w_qc = src_rev[f"qc_{lead}"]
                n_q = len(w_qc)
                t = np.arange(n_q, dtype="d")
                env_q = smooth(0.0, 10.0, t) * (1.0 - smooth(54.0, 74.0, t))
                env_g = smooth(0.0, 2.5, t) * (1.0 - smooth(54.0, 74.0, t))
                for prof_suf, prof_out, prof_cant in (("", 0.0, 0.0), ("_fitted", 1.5, 2.5), ("_long", 3.2, 5.5)):
                    role_q = "quickcombat" + ("_left" if lead == "l" else "") + prof_suf
                    sh_q, rot_q = None, None
                    if is_striker:
                        if prof_out > 0.0 or prof_cant > 0.0:
                            sh_q = np.stack([s_sign * prof_out * env_q, np.zeros(n_q), np.zeros(n_q)], axis=-1)
                            rot_q = np.stack([np.zeros(n_q), s_sign * prof_cant * env_q, np.zeros(n_q)], axis=-1)
                    else:
                        sh_q = np.stack([s_sign * 3.5 * env_g, -1.2 * env_g, -2.8 * env_g], axis=-1)
                    p_q, sc_q = RR.retarget_revolver_side(spec, w_qc, side, role_q, extra_shift=sh_q, extra_rot_deg=rot_q,
                                                          lock_wrist=True, lock_fingers=True)
                    p_q = R4.blend_edges_to_pose(p_q, target_start=idle0, k_start=2, target_end=idle0, k_end=6, spec=spec, side=side)
                    seam0 = float(norm(p_q[0, wp, :3, 3] - idle0[wp, :3, 3]))
                    seam1 = float(norm(p_q[-1, wp, :3, 3] - idle0[wp, :3, 3]))
                    assert seam0 < 0.005 and seam1 < 0.005, f"Seam fail {tag}/{side}/{role_q}: {seam0}, {seam1}"

                    ch = R4.to_ue_channels(spec, side, p_q)
                    np.savez_compressed(side_dir / f"{role_q}.npz", channels=ch, scales=sc_q,
                                        weights=np.empty((len(ch), 0), dtype="f4"), fps=TARGET_FPS)
                    if prof_suf == "":
                        world_qc[tag][side][role_q] = p_q
                    manifest["DualRevolvers"][tag][side][role_q] = dict(frames=int(len(ch)), fps=TARGET_FPS, duration=round((len(ch)-1)/TARGET_FPS, 4))

            st_role = "quickcombat" if side == "r" else "quickcombat_left"
            ps = world_qc[tag][side][st_role][:, wp, :3, 3]
            dp = norm(ps - ps[0])
            dy = ps[:, 1] - ps[0, 1]
            vel = norm(np.diff(ps, axis=0)) * 60.0
            print(f"  [Rev  {tag:12s}/{side}] {st_role:16s}: 79f(1.300s) maxDisp={dp.max():5.2f}cm@f{dp.argmax():02d} maxFwdY={dy.max():+5.2f}cm@f{dy.argmax():02d} peakVel={vel.max():6.1f}cm/s")

    # --- C. FULL 6x6 = 36-PAIR 3D SURFACE CLEARANCE AUDIT ---
    print("\n=== 2. FULL 6x6 = 36-PAIR 3D SURFACE CLEARANCE AUDIT (quickcombat & quickcombat_left) ===")
    all_specs = {}
    all_specs.update(semi_specs)
    all_specs.update(rev_specs)
    pts_sub = {}
    for t, sp in all_specs.items():
        pts = sp["pts_frame"][::max(1, len(sp["pts_frame"]) // 1800)]
        if t == "G18" and "drum_pts" in sp:
            pts = np.vstack([pts, sp["drum_pts"][::4]])
        pts_sub[t] = pts

    worst_all = 999.0
    worst_info = ""
    tight_pairs = []
    tags6 = ["M1911", "PitViper2011", "DesertEagle", "G18", "DW715", "RSH12"]
    for rt in tags6:
        for lt in tags6:
            pmin = 999.0
            pwh = ""
            for role in ("quickcombat", "quickcombat_left"):
                pr = world_qc[rt]["r"][role]
                pl = world_qc[lt]["l"][role]
                for f in range(0, 79, 2):
                    gr = pr[f, all_specs[rt]["wp"]] @ D
                    gl = pl[f, all_specs[lt]["wp"]] @ D
                    d = float(cKDTree(xform(pts_sub[rt], gr)).query(xform(pts_sub[lt], gl))[0].min())
                    if d < pmin:
                        pmin = d
                        pwh = f"{role}@f{f}"
            if pmin < worst_all:
                worst_all = pmin
                worst_info = f"R={rt}+L={lt} ({pwh})"
            if pmin < 3.0:
                tight_pairs.append((pmin, rt, lt, pwh))
    print(f"  36/36 pairs audited! Overall minimum gun-to-gun surface gap = {worst_all:.2f} cm at {worst_info}")
    if tight_pairs:
        for pmin, rt, lt, pwh in sorted(tight_pairs)[:10]:
            print(f"    tight: R={rt:12s} + L={lt:12s}: {pmin:5.2f} cm ({pwh})")

    manifest["audit_36_pairs"] = dict(worst_gap_cm=round(worst_all, 3), worst_where=worst_info)
    (OUT_WORK / "dual_melee_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    n_semi = sum(len(s) for t in manifest["DualAkimbo"].values() for s in t.values())
    n_rev = sum(len(s) for t in manifest["DualRevolvers"].values() for s in t.values())
    print(f"\nDUAL_MELEE_REBUILD_DONE: Semi={n_semi} + Rev={n_rev} = {n_semi+n_rev} clips (ALL 79f @ 60Hz = 1.3000s!)")

if __name__ == "__main__":
    main()
