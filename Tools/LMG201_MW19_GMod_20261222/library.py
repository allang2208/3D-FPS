"""Bake all 26 QJB-201 Wave 2 Multi-Source MW19 R6 animations at 60 Hz:
  - 01_Standard    (10): draw_first, idle, ads_in, aim_idle, fire_ads, ads_out, fire, inspect, draw, holster
  - 02_ReloadCloth  (2): reload_cloth (6.23s), reload_cloth_empty (7.10s w/ real right-hand WPN_BoltCatch rack!)
  - 03_ReloadMag40  (2): reload (3.00s), reload_empty (3.27s w/ real right-hand WPN_BoltCatch rack!)
  - 04_ReloadDrum75 (2): reload_drum (3.00s), reload_empty_drum (4.13s knockout drop + right-hand WPN_BoltCatch rack!)
  - 05_Movement     (7): walk_loop, jog_loop, jog_out, sprint_in, sprint_loop, sprint_out, super_sprint_in, super_sprint_loop, super_sprint_out (9 clips!)
  - 06_Tactical     (3): bipod_in, bipod_out, melee
Total = 28 clips @ 60 Hz!
"""
import sys, json
from pathlib import Path
import numpy as np

TOOL = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL))

import motion
import charge_rack
import belt_physics
import mag_drum_grasp

OUT = motion.WORK / "Animation"
CLIPS_DIR = OUT / "Poses"
CLIPS_DIR.mkdir(parents=True, exist_ok=True)
REVIEWS_DIR = motion.WORK / "Review"
REVIEWS_DIR.mkdir(parents=True, exist_ok=True)

GROUPS = {
    "01_Standard": [
        "draw_first", "idle", "ads_in", "aim_idle", "fire_ads", "ads_out",
        "fire", "inspect", "draw", "holster",
    ],
    "02_ReloadCloth": [
        "reload_cloth", "reload_cloth_empty",
    ],
    "03_ReloadMag40": [
        "reload", "reload_empty",
    ],
    "04_ReloadDrum75": [
        "reload_drum", "reload_empty_drum",
    ],
    "05_Movement": [
        "walk_loop", "jog_loop", "jog_out",
        "sprint_in", "sprint_loop", "sprint_out",
        "super_sprint_in", "super_sprint_loop", "super_sprint_out",
    ],
    "06_Tactical": [
        "bipod_in", "bipod_out", "melee",
    ],
}
ALL_KEYS = list(dict.fromkeys(k for sec in GROUPS.values() for k in sec))

TITLES = {
    "draw_first":        "首次装备 · 无提把顺握 + 右手拉动右前下折叠拉机柄",
    "idle":              "动态待机 · 轻量呼吸循环",
    "ads_in":            "进入机瞄",
    "aim_idle":          "机瞄保持 · V5 三角洲 O 型觇孔与护圈准星同轴对正",
    "fire_ads":          "机瞄开火 · 枪机往复与 5.8mm 软弹链微震",
    "ads_out":           "退出机瞄",
    "fire":              "腰射开火 · 枪机往复与 5.8mm 软弹链微震",
    "inspect":           "武器检视 · V7 镂空散热护木、双侧 CNC 皮轨与 5.8mm 弹链",
    "draw":              "普通拔枪 · 无提把快拔上肩",
    "holster":           "普通收枪 · 顺畅下放收枪",
    "reload_cloth":      "150发帆布弹袋战术换弹（6.23s）· 短前盖掀开/换袋/铺链合盖",
    "reload_cloth_empty":"150发帆布弹袋空仓换弹（7.10s）· 换袋铺链 + 右手拉动右前下拉机柄",
    "reload":            "40发原厂弯弹匣战术换弹（3.00s）· 底部直插换匣",
    "reload_empty":      "40发原厂弯弹匣空仓换弹（3.27s）· 换匣 + 右手拉动右前下拉机柄",
    "reload_drum":       "75发单圆弹鼓战术换弹（3.00s）· 底部弹鼓稳换（0穿模包握）",
    "reload_empty_drum": "75发单圆弹鼓空仓换弹（4.13s）· 新鼓击落旧鼓 + 右手拉动右前下拉机柄",
    "walk_loop":         "慢步/蹲步循环",
    "jog_loop":          "正常步行循环",
    "jog_out":           "步行收势",
    "sprint_in":         "进入普通冲刺",
    "sprint_loop":       "普通冲刺循环",
    "sprint_out":        "退出普通冲刺",
    "super_sprint_in":   "进入高位战术冲刺",
    "super_sprint_loop": "高位战术冲刺循环 · 左臂自然反相摆臂避让弹袋",
    "super_sprint_out":  "退出高位战术冲刺 · 无缝回握护木",
    "bipod_in":          "折叠双脚架展开稳枪（88°真实下摆）",
    "bipod_out":         "折叠双脚架收起复位",
    "melee":             "轻机枪猛砸近战",
}

# Pre-sample exact FiNN idle[0] reference once for 0.0000 cm multi-source bridging!
_c_idle0 = motion.make_clip("idle")
_finn_b0, _finn_a0, _, _ = motion.get_clip(_c_idle0, np.array([0.0]))
FINN_B0 = _finn_b0[0].astype("d")
FINN_A0 = _finn_a0[0].astype("d")


_M249_POSES_DIR = motion.BASE / "Work/M249_MW19_GMod_20261221/Animation/Poses"
_CACHED_REFS_DIR = motion.WORK / "Refs"


def apply_super_sprint_left_swing(k, bones_arr, actors_arr, t):
    """Directly reuse USER-APPROVED M249 tactical sprint (`super_sprint_{in,loop,out}.npz`) left arm!
    Exact 1:1 frame & stride match (21 / 121 / 21 frames), camera-space transferred cleanly with 0.0000 cm
    idle/loop seams and outward clearance arc on in/out transit!
    """
    T = len(t)
    out = bones_arr.copy()
    p_m = _M249_POSES_DIR / f"{k}.npz"
    if not p_m.exists():
        p_m = _CACHED_REFS_DIR / f"m249_baked_{k}.npz"
    z_m = np.load(p_m)
    bm = z_m["bones"].astype("d")
    am = z_m["actors"].astype("d")
    idx = np.round(np.linspace(0, len(bm) - 1, T)).astype(int)
    bm = bm[idx]; am = am[idx]

    cam_q = actors_arr[:, motion.CAM_IDX]
    cam_m = am[:, -1]
    T_cam = cam_q @ motion.inv(cam_m)

    jl_h = motion.bidx["hand_l"]; jl_e = motion.bidx["lowerarm_l"]
    hw_m = T_cam @ bm[:, jl_h]
    el_m = (T_cam @ np.concatenate([bm[:, jl_e, :3, 3], np.ones((T, 1))], axis=-1)[..., None])[:, :3, 0]

    # Exact finger rotations from approved M249 tactical sprint
    f_m = {}
    for bn in charge_rack._LEFT_FINGER_ORDER:
        fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
        f_m[bn] = np.einsum("tji,tjk->tik", bm[:, pj, :3, :3], bm[:, fj, :3, :3])

    if k == "super_sprint_loop":
        hw = hw_m
        el_h = el_m
        f_seq = f_m
    else:
        u = np.linspace(0.0, 1.0, T)
        # Blend smoothly at idle end (`u=0` for in, `u=1` for out) into QJB-201's exact FINN_B0 handguard pose
        w_m = motion.quintic(u) if k == "super_sprint_in" else (1.0 - motion.quintic(u))
        # Subtle outward-left (-X_cam) arc during transit so wrist clears QJB-201's left Cordura pouch cleanly
        arc = np.sin(np.pi * u)
        cam_r = cam_q[:, :3, 0]; cam_u = cam_q[:, :3, 1]
        arc_off = cam_r * (-8.0 * arc)[:, None] + cam_u * (-2.0 * arc)[:, None]

        # Match QJB-201's exact idle/endpoint left arm at the idle boundary
        hw = np.zeros((T, 4, 4), dtype="d"); hw[:, 3, 3] = 1.0
        hw[:, :3, 3] = out[:, jl_h, :3, 3] * (1.0 - w_m[:, None]) + hw_m[:, :3, 3] * w_m[:, None] + arc_off
        hw[:, :3, :3] = motion.turn(out[:, jl_h, :3, :3], hw_m[:, :3, :3], w_m)
        el_h = out[:, jl_e, :3, 3] * (1.0 - w_m[:, None]) + el_m * w_m[:, None] + arc_off * 0.55

        f_seq = {}
        for bn in charge_rack._LEFT_FINGER_ORDER:
            fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
            R_src = np.einsum("tji,tjk->tik", out[:, pj, :3, :3], out[:, fj, :3, :3])
            f_seq[bn] = motion.turn(R_src, f_m[bn], w_m)

    # Also transfer M249 left clavicle/upperarm shoulder anchors smoothly on loop so runner reach matches M249 1:1
    for k_up in ("clavicle_l", "upperarm_l"):
        ji = motion.bidx[k_up]
        p_m = (T_cam @ np.concatenate([bm[:, ji, :3, 3], np.ones((T, 1))], axis=-1)[..., None])[:, :3, 0]
        if k == "super_sprint_loop":
            out[:, ji, :3, 3] = p_m
        else:
            w_m = motion.quintic(np.linspace(0.0, 1.0, T)) if k == "super_sprint_in" else (1.0 - motion.quintic(np.linspace(0.0, 1.0, T)))
            out[:, ji, :3, 3] = out[:, ji, :3, 3] * (1.0 - w_m[:, None]) + p_m * w_m[:, None]

    out = charge_rack.solve_arm_from_wrist(out, "l", hw, el_h, charge_rack._fk_fingers(hw, f_seq, "l"))
    if k == "super_sprint_in":
        out[0] = bones_arr[0]
    elif k == "super_sprint_out":
        out[-1] = bones_arr[-1]
    elif k == "super_sprint_loop":
        out[-1] = out[0]
    return out


def bake_one(k):
    fps = 60
    c = motion.make_clip(k)
    dur = c.duration
    n_samples = max(2, round(dur * fps) + 1)
    t = np.linspace(0.0, dur, n_samples)

    chunks_b, chunks_a, chunks_g = [], [], []
    for z in range(0, len(t), 200):
        d, m, _, g = motion.get_clip(c, t[z:z + 200])
        chunks_b.append(d.astype("d"))
        chunks_a.append(m.astype("d"))
        chunks_g.append(g.astype("d"))
    bones_arr = np.vstack(chunks_b)
    actors_arr = np.vstack(chunks_a)
    grips_arr = np.vstack(chunks_g)

    # 1. Multi-source exact 0.0000 cm bridge for AK-47 Mag40 & Drum75 clips + micro-seam closure on FiNN cloth/holster!
    if k in motion.AK_KEYS:
        bones_arr, actors_arr = charge_rack.bridge_to_finn_idle(bones_arr, actors_arr, t, FINN_B0, FINN_A0)
    elif k in ("reload_cloth", "reload_cloth_empty"):
        bones_arr, actors_arr = charge_rack.bridge_to_finn_idle(bones_arr, actors_arr, t, FINN_B0, FINN_A0, edge_sec=0.10)
    elif k == "holster":
        bones_arr[0] = FINN_B0
        actors_arr[0, 0] = FINN_A0[0]

    # 2. Exact Magwell-Aligned Insertion + Flush Left-Hand Surface Wrap for 40-rd Mag & 75-rd Drum reloads!
    if k in motion.AK_KEYS:
        bones_arr, actors_arr = mag_drum_grasp.apply_mag_and_drum_grasp(k, bones_arr, actors_arr, t, finn_b0=FINN_B0, finn_a0=FINN_A0)

    # 3. Exact Left-Hand-Pinned Belt Contact + Project C++ `FPKMSoftChain`/`FLMG201BeltDynamics` Soft-Belt Physics!
    if k not in motion.AK_KEYS:
        bones_arr, actors_arr = belt_physics.apply_cloth_reload_and_belt_physics(k, bones_arr, actors_arr, t)

    # 4. REAL 2-Part Right-Side Folding Charging Handle (`WPN_ChargingHandle` slide + `WPN_BoltCatch` 82 deg unfold!)
    #    Full 86-frame 60 Hz MW19 AKM right-hand charging motion transfer (anticipation lift/cant, spring pull dip,
    #    crisp 67 ms bolt slam + backward-outward release whip, camera recoil, and organic gun settle overshoot!).
    #    Left hand ALWAYS seats firmly onto V7 handguard bottom edge BEFORE right hand leaves pistol grip to rack!
    if k == "draw_first":
        # FiNN native raise_first lifts gun cleanly; lock right hand onto QJB-201 pistol grip after 0.36s
        # (erasing FiNN's +13.9cm top-cover ghost hand!) then layer 0.35x AKM spring pull/slam + full right-hand whip!
        bones_arr, actors_arr = charge_rack.apply_bolt_catch_rack(
            bones_arr, actors_arr, t,
            t_start=0.50, t_grab=0.86, t_back=1.02, t_fwd=1.14, t_end=1.36, t_settle=1.96,
            stroke_cm=9.6, gun_scale=0.35, cam_scale=0.45,
            lock_right_grip_after=0.36, finn_b0=FINN_B0, finn_a0=FINN_A0,
        )
    elif k == "reload_cloth_empty":
        # Extended FiNN tail is idle; transfer 0.78x full MW19 AKM anticipation/pull/slam/overshoot + right hand!
        bones_arr, actors_arr = charge_rack.apply_bolt_catch_rack(
            bones_arr, actors_arr, t,
            t_start=5.68, t_grab=6.08, t_back=6.24, t_fwd=6.36, t_end=6.52, t_settle=7.06,
            stroke_cm=9.6, gun_scale=0.78, cam_scale=0.75,
        )
    elif k == "reload_empty":
        # Mag seats at 1.65s -> Left hand returns up LEFT side onto V7 handguard (1.66..1.98s) ->
        # ONLY AFTER left hand supports handguard (1.98s), right hand racks 82 deg lever (audio synced @ 2.34s!)
        # with 0.78x full MW19 AKM anticipation lift/cant, spring dip, 67ms bolt slam, whip & overshoot!
        bones_arr, actors_arr = charge_rack.apply_bolt_catch_rack(
            bones_arr, actors_arr, t,
            t_start=1.98, t_grab=2.34, t_back=2.49, t_fwd=2.60, t_end=2.76, t_settle=3.24,
            stroke_cm=9.6, gun_scale=0.78, cam_scale=0.75,
            keep_left_on_hg=True, t_lh_start=1.66, t_lh_done=1.98, calm_ak_gun_after=1.66,
            finn_b0=FINN_B0, finn_a0=FINN_A0,
        )
    elif k == "reload_empty_drum":
        # Native AK-47 drum empty ALREADY contains authentic MW19 gun+camera rack motion (`f143..f228`)!
        # Preserve native gun+camera 100% (`gun_scale=0.0, cam_scale=0.0`) and sync full AKM right-hand & 67ms slam!
        bones_arr, actors_arr = charge_rack.apply_bolt_catch_rack(
            bones_arr, actors_arr, t,
            t_start=2.38, t_grab=2.78, t_back=2.93, t_fwd=3.05, t_end=3.22, t_settle=3.80,
            stroke_cm=9.6, gun_scale=0.0, cam_scale=0.0,
            keep_left_on_hg=True, t_lh_start=2.05, t_lh_done=2.36,
            finn_b0=FINN_B0, finn_a0=FINN_A0,
        )

    # 5. Biomechanical single-arc tactical sprint left-arm counter-swing clearing Cordura pouch!
    if k in ("super_sprint_in", "super_sprint_loop", "super_sprint_out"):
        bones_arr = apply_super_sprint_left_swing(k, bones_arr, actors_arr, t)

    # Enforce exact boundary closure on cyclic/idle-anchored clips
    if k in ("idle", "walk_loop", "jog_loop", "sprint_loop"):
        bones_arr[-1] = bones_arr[0]
        actors_arr[-1] = actors_arr[0]

    vis_parts = motion.compute_part_visibility(k, t).astype(np.uint8)
    np.savez_compressed(
        CLIPS_DIR / f"{k}.npz",
        bones=bones_arr.astype("f4"),
        actors=actors_arr.astype("f4"),
        t=t.astype("f4"),
        vis_parts=vis_parts,
        grip=grips_arr.astype("f4"),
    )
    print(f"BAKED {k:22s} dur={dur:6.3f}s src={c.label:34s} frames60={len(t):4d}", flush=True)
    return dict(
        name=k, title=TITLES.get(k, k), source=c.label, anim_index=c.num,
        layers=c.layers, src_rate=c.playback, duration=round(float(dur), 6),
        samples=int(len(t)), fps=fps,
    )


if __name__ == "__main__":
    cal = motion.load_cal()
    target_keys = sys.argv[1:] or ALL_KEYS
    records = [bake_one(k) for k in target_keys]
    if len(records) == len(ALL_KEYS):
        np.savez_compressed(
            OUT / "Bind.npz",
            vertices=motion.ref.astype("f4"),
            weights=motion.wts.astype("f4"),
            bind=motion.bind.astype("f4"),
        )
        data = dict(
            model="FPSGAME QJB-201 (V7+Dual CNC Side Rails + V5 Delta Force Irons + Upgraded 11.35mm M27 Belt + 3 Feeds · Multi-Source MW19 FiNN + AK-47 R6 · R5)",
            sources={"primary_lmg": motion.SRC_FINN.sdata["model"], "mag_drum": motion.SRC_AK47.sdata["model"]},
            sha256={"finn": motion.SRC_FINN.sdata["model_sha256"], "ak47": motion.SRC_AK47.sdata["model_sha256"]},
            package=motion.SRC_FINN.sdata["package"],
            audio_policy="Hybrid: Project Approved S_LMG201_Fire_01.wav for firing + MW19 FiNN/AK-47 original mechanical Foley synced to events (48 kHz / 24-bit)",
            hand_rig_basis="True UE5 V9 open-hand rest + Approved M249 Left-Hand V7 Grip + Upgraded 11.35mm M27 Belt & M249/PKM Soft-Chain Physics + 82deg Unfolding WPN_BoltCatch + Native AK47 Mag40 & R5 Shape-Conformal Two-Phase Under-Drum75 Cradle",
            belt_physics=dict(
                source_cpp="Source/FPSGAME/Weapons/M249BeltDynamics.cpp + PKMSoftBeltDynamics.cpp + LMG201BeltDynamics.cpp",
                pitch_mm=11.35,
                seated_profile=belt_physics.PROFILE_SEATED,
                reload_drape_profile=belt_physics.PROFILE_RELOAD,
                substep_hz=belt_physics.SUBSTEP_HZ,
                pbd_iterations=belt_physics.PBD_ITERS,
            ),
            calibration=cal,
            parts=motion.PART_NAMES,
            tracks=motion.bones,
            groups=GROUPS,
            library=records,
        )
        (OUT / "Library.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8")
        print(f"LIBRARY_ALL_28_CLIPS_OK total_frames={sum(r['samples'] for r in records)} total_sec={sum(r['duration'] for r in records):.2f}s", flush=True)
