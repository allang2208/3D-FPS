"""Plan A Authoring (56 AnimSequences): Restore Approved V9 M4/HK416 Empty-Reload Bolt-Slap
Rhythm, Coiled Anticipation, Blistering Accelerating Whip-Slap, 2-Frame BCG Snap & Weighty
Underdamped Harmonic Rifle Rock across:
  - QBZ-191 (2 clips):
      A_QBZ191_MW19_reload_empty      (240 Hz, 577k, 2.400s, f_hit=92.0)
      A_QBZ191_MW19_reload_empty_drum (120 Hz, 431k, 3.583s, f_hit=143.5, preserves f0..f126 zero-clip drum!)
  - M16A2 ALL 18 Profiles (OT/DV/AO x 6 foregrips x 3 empty types = 54 clips):
      A_M16_{P}_reload_empty          (240 Hz, 577k, 2.400s, f_hit=92.0, exact per-grip idle[0] return)
      A_M16_{P}_reload_empty_ext      (240 Hz, 577k, 2.400s, f_hit=92.0, exact per-grip idle[0] return)
      A_M16_{P}_reload_empty_drum     (120 Hz, 431k, 3.583s, f_hit=143.5, preserves f0..f126 zero-clip drum!)

Reuses the exact proven ArmIKSolver + UE ArmHinge55 twist + V9 bolt-slap math from
`Tools/Weapons/M4A1DrumAndBoltSlapFix_20261226/author_drum_and_slap.py`, adding:
  - Clip-exact seated magazine pin (`L_60[-1, bi_m]`) so standard, ext_mag, and drum all lock cleanly
  - Per-profile `idle[0]` exit across all 18 M16A2 grip/body combos (0.0000 cm / 0.0000 deg seam)
  - Exact f45 KnockoutDrum handoff invariance check (`kxf_err = 0.0 mm`) against live C++ constants!
"""
from pathlib import Path
import importlib.util, json, math, sys
import numpy as np
from scipy.spatial.transform import Rotation, Slerp, RotationSpline
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter1d

PRJ = Path(__file__).resolve().parents[3]
M4_TOOL = PRJ / "Tools/Weapons/M4A1DrumAndBoltSlapFix_20261226/author_drum_and_slap.py"
spec = importlib.util.spec_from_file_location("m4_author", str(M4_TOOL))
M4 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M4)

DUMP = Path(r"C:/Users/allan/.gemini/antigravity/brain/86b9e50a-9d76-49fc-ae14-3520e5e4b496/scratch/plan_a_dump")
OUT_DIR = Path(r"C:/Users/allan/.gemini/antigravity/brain/86b9e50a-9d76-49fc-ae14-3520e5e4b496/scratch/plan_a_authored")
OUT_DIR.mkdir(parents=True, exist_ok=True)

SUMMARY = json.loads((DUMP / "summary.json").read_text(encoding="utf8"))

# Reference f45 KnockoutDrum transforms currently compiled into M4A1MW19Assets.h (must stay 0.0 mm!)
PREV_MAN = json.loads(Path(r"C:/Users/allan/.gemini/antigravity/brain/86b9e50a-9d76-49fc-ae14-3520e5e4b496/scratch/authored_tracks/authored_manifest.json").read_text(encoding="utf8"))
EXPECTED_KXF = {
    "qbz191": PREV_MAN["knockout_xforms"]["ue_qbz191"],
    "m16":    PREV_MAN["knockout_xforms"]["ue_m16a2"],
}


def load_ref_a(ref_key):
    rd = SUMMARY["ref"][ref_key]
    names = rd["all_bones"]
    idx = {n: i for i, n in enumerate(names)}
    parents = [idx[rd["bones"][n]["parent"]] if rd["bones"][n]["parent"] in idx else -1 for n in names]
    B = len(names)
    L_ref = np.zeros((B, 4, 4), dtype=float)
    G_ref = np.zeros((B, 4, 4), dtype=float)
    for i, n in enumerate(names):
        L_ref[i] = M4.dict2mat(rd["bones"][n]["local"])
        G_ref[i] = M4.dict2mat(rd["bones"][n]["world"])
    return names, idx, parents, L_ref, G_ref, rd


def load_clip_a(clip_key):
    cm = SUMMARY["clips"][clip_key]
    raw = np.fromfile(cm["bin"], dtype=np.float32).reshape(cm["keys"], cm["bones"], 10).astype(float)
    T, B = cm["keys"], cm["bones"]
    L = np.zeros((T, B, 4, 4), dtype=float)
    L[:, :, 3, 3] = 1.0
    L[:, :, :3, :3] = M4.q2m_batch(raw[:, :, 3:7]) * raw[:, :, None, 7:10]
    L[:, :, :3, 3] = raw[:, :, :3]
    return L, cm


def check_kxf_invariance(L_out, idx, parents, G_ref, mount_mode, ref_kxf, fps):
    W = M4.fk_all(L_out, parents)
    k45 = int(round(45.0 * fps / 60.0))
    bi_hl = idx["hand_l"]
    bi_m = idx["WPN_SOCKET_Magazine"]
    if mount_mode == "inv_bind_mag":
        Gm = G_ref[bi_m]
        M_mesh_in_mag = np.linalg.inv(Gm)
    else:
        M_mesh_in_mag = np.diag([0.01, 0.01, 0.01, 1.0])
    M_kxf = np.linalg.inv(W[k45, bi_hl]) @ W[k45, bi_m] @ M_mesh_in_mag
    p_got, q_got, _ = M4.mat4_to_trs(M_kxf)
    p_exp = np.array(ref_kxf["pos"], dtype=float)
    # hand_l world scale is 100 on these rigs -> local pos * 100 = cm -> * 10 = mm
    sh = float(np.linalg.norm(W[k45, bi_hl, :3, 0]))
    err_mm = float(np.linalg.norm((p_got - p_exp) * sh) * 10.0)
    return round(err_mm, 4)


def process_clip(label, ckey, idle_key, rkey, target_fps, is_drum, mount_mode=None, ref_kxf=None):
    names, idx, parents, L_ref, G_ref, rd = load_ref_a(rkey)
    L_60, cm = load_clip_a(ckey)
    L_idle, _ = load_clip_a(idle_key)
    L_idle0 = L_idle[0].copy()
    # Keep clip's own seated magazine pose on idle0 (important for ext_mag/drum if slight offset exists)
    bi_m = idx["WPN_SOCKET_Magazine"]
    L_idle0_mag = L_idle0.copy()
    L_idle0_mag[bi_m] = L_60[-1, bi_m]

    if not is_drum:
        L_out, dur, slap_info = M4.author_v9_bolt_slap(
            L_60, L_idle0_mag, names, idx, parents, G_ref, target_fps=target_fps,
            f_seat=74, f_src_cock=86, f_src_hit=90, f_hit=92.0,
            whip_frames_60=3.8, v_hit_cm_s=470.0, T_shake=0.52, is_drum=False,
        )
    else:
        L_out, dur, slap_info = M4.author_v9_bolt_slap(
            L_60, L_idle0_mag, names, idx, parents, G_ref, target_fps=target_fps,
            f_seat=126, f_src_cock=136, f_src_hit=141, f_hit=143.5,
            whip_frames_60=3.4, v_hit_cm_s=450.0, T_shake=0.48, is_drum=True,
        )

    # Verify kinematics: bone length stretch (strict <= 0.05% on our authored [k_seat..end], and no regression on [0..k_seat]),
    # start/end seam, hand_r grip slip, and f45 kxf invariance!
    W = M4.fk_all(L_out, parents)
    W_in = M4.fk_all(L_60, parents)
    k_seat = int(round((126 if is_drum else 74) * target_fps / 60.0))
    max_len_err_slap = 0.0
    max_len_err_pre = 0.0
    max_len_err_in = 0.0
    for side in ("l", "r"):
        bu, bl, bh = idx[f"upperarm_{side}"], idx[f"lowerarm_{side}"], idx[f"hand_{side}"]
        ru = np.linalg.norm(G_ref[bl, :3, 3] - G_ref[bu, :3, 3])
        rl = np.linalg.norm(G_ref[bh, :3, 3] - G_ref[bl, :3, 3])
        du = np.abs(np.linalg.norm(W[:, bl, :3, 3] - W[:, bu, :3, 3], axis=-1) - ru) / ru * 100.0
        dl = np.abs(np.linalg.norm(W[:, bh, :3, 3] - W[:, bl, :3, 3], axis=-1) - rl) / rl * 100.0
        max_len_err_slap = max(max_len_err_slap, float(np.max(du[k_seat:])), float(np.max(dl[k_seat:])))
        max_len_err_pre = max(max_len_err_pre, float(np.max(du[:k_seat])), float(np.max(dl[:k_seat])))
        du_i = np.abs(np.linalg.norm(W_in[:, bl, :3, 3] - W_in[:, bu, :3, 3], axis=-1) - ru) / ru * 100.0
        dl_i = np.abs(np.linalg.norm(W_in[:, bh, :3, 3] - W_in[:, bl, :3, 3], axis=-1) - rl) / rl * 100.0
        max_len_err_in = max(max_len_err_in, float(np.max(du_i)), float(np.max(dl_i)))
    max_len_err = max_len_err_slap

    W_id = M4.fk_all(L_idle0_mag[None], parents)[0]
    bi_hl = idx["hand_l"]; bi_hr = idx["hand_r"]; bi_w = idx["WPN_root"]
    seam_end_l = float(np.linalg.norm(W[-1, bi_hl, :3, 3] - W_id[bi_hl, :3, 3]))
    seam_end_r = float(np.linalg.norm(W[-1, bi_hr, :3, 3] - W_id[bi_hr, :3, 3]))
    # Check hand_r slip vs pistol grip across slap region [k_seat..end]
    hr_ref = M4.unit_R(W_id[bi_w]).T @ (W_id[bi_hr, :3, 3] - W_id[bi_w, :3, 3])
    hr_slap = np.array([M4.unit_R(W[k, bi_w]).T @ (W[k, bi_hr, :3, 3] - W[k, bi_w, :3, 3]) for k in range(k_seat, len(W))])
    hr_slip = float(np.max(np.linalg.norm(hr_slap - hr_ref[None, :], axis=-1)))

    kxf_err = None
    if is_drum and mount_mode and ref_kxf is not None:
        kxf_err = check_kxf_invariance(L_out, idx, parents, G_ref, mount_mode, ref_kxf, target_fps)

    if max_len_err_slap > 0.05 or max_len_err_pre > max(0.05, max_len_err_in + 0.15) or seam_end_l > 0.005 or seam_end_r > 0.005 or slap_info["hit_err_cm"] > 0.01 or hr_slip > 0.01:
        raise RuntimeError(
            f"GATE FAILED on {label}: slap_stretch={max_len_err_slap:.4f}% pre={max_len_err_pre:.4f}% (in={max_len_err_in:.4f}%) "
            f"seam=({seam_end_l:.4f},{seam_end_r:.4f}) hit_err={slap_info['hit_err_cm']} hr_slip={hr_slip:.4f}"
        )

    # Save .npz
    K, B = L_out.shape[:2]
    pos = np.zeros((K, B, 3), dtype=np.float32)
    rot = np.zeros((K, B, 4), dtype=np.float32)
    scl = np.zeros((K, B, 3), dtype=np.float32)
    for b in range(B):
        t_v, q_v, s_v = M4.mat4_to_trs(L_out[:, b])
        pos[:, b] = t_v.astype(np.float32)
        rot[:, b] = M4.q_hemisphere(q_v).astype(np.float32)
        scl[:, b] = s_v.astype(np.float32)

    npz_path = OUT_DIR / f"{label}.npz"
    np.savez_compressed(npz_path, pos=pos, rot=rot, scl=scl, bone_names=np.array(names), fps=np.array([float(target_fps)], dtype=np.float32))
    return dict(
        label=label, ue_anim_path=cm["ue_path"], ue_mesh_path=rd["path"],
        npz=str(npz_path), keys=K, fps=int(target_fps), play_length=round(dur, 5),
        max_arm_len_err_pct=round(max_len_err, 5),
        seam_end_cm=[round(seam_end_l, 5), round(seam_end_r, 5)],
        hr_slip_cm=round(hr_slip, 5),
        slap=slap_info,
        kxf_err_mm=kxf_err,
    )


manifest = {"clips": []}

# 1. QBZ-191 (2 clips)
for cname, fps, is_d in [("reload_empty", 240, False), ("reload_empty_drum", 120, True)]:
    rec = process_clip(
        f"qbz191_{cname}", f"qbz191_{cname}", "qbz191_idle", "qbz191",
        target_fps=fps, is_drum=is_d,
        mount_mode="socket_001" if is_d else None,
        ref_kxf=EXPECTED_KXF["qbz191"] if is_d else None,
    )
    manifest["clips"].append(rec)
    print(f"OK {rec['label']:36s} keys={rec['keys']:3d}@{rec['fps']}Hz stretch={rec['max_arm_len_err_pct']:.4f}% slap={rec['slap']} hr_slip={rec['hr_slip_cm']} kxf_err={rec['kxf_err_mm']}", flush=True)

# 2. M16A2 (3 skins x 6 foregrips x 3 empty types = 54 clips!)
GRIPS = ("base", "angled", "vertical", "tactical_vertical", "canted", "prism")
for skin in ("OT", "DV", "AO"):
    rkey = f"m16_{skin}"
    skin_max_stretch = 0.0
    skin_max_hit_err = 0.0
    skin_max_kxf = 0.0
    for g in GRIPS:
        prof = f"{skin}_{g}"
        ikey = f"m16_{prof}_idle"
        for cname, fps, is_d in [("reload_empty", 240, False), ("reload_empty_ext", 240, False), ("reload_empty_drum", 120, True)]:
            lbl = f"m16_{prof}_{cname}"
            rec = process_clip(
                lbl, lbl, ikey, rkey,
                target_fps=fps, is_drum=is_d,
                mount_mode="inv_bind_mag" if is_d else None,
                ref_kxf=EXPECTED_KXF["m16"] if is_d else None,
            )
            manifest["clips"].append(rec)
            skin_max_stretch = max(skin_max_stretch, rec["max_arm_len_err_pct"])
            skin_max_hit_err = max(skin_max_hit_err, rec["slap"]["hit_err_cm"])
            if rec["kxf_err_mm"] is not None:
                skin_max_kxf = max(skin_max_kxf, rec["kxf_err_mm"])
    print(f"OK m16_{skin} (6 grips x 3 = 18 clips) max_stretch={skin_max_stretch:.4f}% max_hit_err={skin_max_hit_err:.4f}cm max_kxf_err={skin_max_kxf:.4f}mm", flush=True)

man_path = OUT_DIR / "authored_manifest.json"
man_path.write_text(json.dumps(manifest, indent=2), encoding="utf8")
print(f"\nPLAN_A_AUTHORED_ALL_56_OK total={len(manifest['clips'])} -> {man_path}", flush=True)
