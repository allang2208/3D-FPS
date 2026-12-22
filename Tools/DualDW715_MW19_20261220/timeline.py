"""Deterministic 60 Hz Showcase Timeline + Live HUD Metadata (including Plan A Phase 1/2/3 & 6-Chamber Indicators)
for Dual Dan Wesson 715 (.357 Chrome) Offline Review Video."""
from pathlib import Path
import json
import numpy as np

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
FPS = 60


def build_timeline():
    """Return full frame-by-frame playback plan, chapter marks, audio cue schedule, and SlowMo slices."""
    manifest = json.loads((WORK / "retarget_manifest.json").read_text(encoding="utf8"))

    def nlen(role, side="r"):
        return int(manifest[side][role]["frames"])

    frames = []   # list of dicts: (r_role, r_f, l_role, l_f, ch_idx, sub_tag, r_ammo, l_ammo, cyl_offset_r, cyl_offset_l)
    marks = []    # chapter metadata
    cues = []     # (time_s, cue_name, pan, gain)

    def add_chapter(zh, en, sub, role_seq_fn):
        start = len(frames)
        ch_idx = len(marks)
        role_seq_fn(ch_idx, start)
        end = len(frames)
        marks.append(dict(index=ch_idx, zh=zh, en=en, sub=sub, start=start, end=end,
                          start_s=round(start / FPS, 4), end_s=round(end / FPS, 4)))

    # Helper to append a synchronized pair of clips
    def push_sync(r_role, l_role, ch_idx, sub_fn, ammo_fn, f_start=0, f_end=None):
        n = min(nlen(r_role, "r"), nlen(l_role, "l")) if f_end is None else f_end
        for f in range(f_start, n):
            ra, la = ammo_fn(f)
            frames.append(dict(
                r_role=r_role, r_f=f, l_role=l_role, l_f=f,
                ch=ch_idx, sub=sub_fn(f), r_ammo=ra, l_ammo=la,
            ))

    # 1. Draw First (73f = 1.22s): Open Cylinders -> Spin Check -> Simultaneous Wrist-Flick Close!
    def ch_draw_first(ci, st):
        t0 = st / FPS
        cues.extend([
            (t0 + 0.067, "first_raise_start", 0.0, 0.85),
            (t0 + 0.100, "first_raise_open", 0.0, 0.90),
            (t0 + 0.560, "first_raise_close", 0.0, 1.00),
            (t0 + 0.650, "first_raise_end", 0.0, 0.85),
        ])
        push_sync(
            "draw_first", "draw_first", ci,
            lambda f: "双转轮开巢检查 → 同步甩腕闭合" if f < 46 else "归位待机",
            lambda f: (6, 6),
        )
    add_chapter("首次装备 · 开巢甩合", "DRAW_FIRST", "开巢检查 + 同步甩合", ch_draw_first)

    # 2. Idle Breathing (90f = 1.50s)
    def ch_idle(ci, st):
        push_sync("idle", "idle", ci, lambda f: "对称裸手十指 SDF 实握 · 呼吸循环", lambda f: (6, 6), 0, 90)
    add_chapter("双持待机", "IDLE", "对称裸手十指贴合", ch_idle)

    # 3. Alternating Double-Action Fire & Salvo (168f = 2.80s: R -> L -> R -> L -> R+L!)
    def ch_fire(ci, st):
        # Shots at local frames: R@4, L@24, R@46, L@68, R@92 & L@98 (rapid salvo!)
        shots_r = [4, 46, 92]
        shots_l = [24, 68, 98]
        n_fire = nlen("fire", "r")
        tot = 156
        for s_f in shots_r:
            cues.append(((st + s_f) / FPS, "hammer", +0.30, 0.72))
            cues.append(((st + s_f + 2) / FPS, "fire_357", +0.34, 0.95))
        for s_f in shots_l:
            cues.append(((st + s_f) / FPS, "hammer", -0.30, 0.72))
            cues.append(((st + s_f + 2) / FPS, "fire_357", -0.34, 0.95))

        for f in range(tot):
            # Active fire frame on R
            r_role, r_f = "idle", f % 90
            for sf in shots_r:
                if sf <= f < sf + n_fire:
                    r_role, r_f = "fire", f - sf
            l_role, l_f = "idle", f % 90
            for sf in shots_l:
                if sf <= f < sf + n_fire:
                    l_role, l_f = "fire", f - sf
            ra = 6 - sum(1 for sf in shots_r if f >= sf + 2)
            la = 6 - sum(1 for sf in shots_l if f >= sf + 2)
            sub = "双动击锤压落 + 转轮 60° 索引 + 后坐力" if f < 88 else "左右连发齐射 (各剩 3 发)"
            frames.append(dict(r_role=r_role, r_f=r_f, l_role=l_role, l_f=l_f, ch=ci, sub=sub, r_ammo=ra, l_ammo=la))
    add_chapter("交替射击与连发", "FIRE_COMBO", "击锤 + 60° 转轮索引", ch_fire)

    # 4. Speedloader Reload (speed_0: 219f = 3.65s — Full MW19 Reload Template!)
    def ch_speed(ci, st):
        t0 = st / FPS
        cues.extend([
            (t0 + 0.000, "rel_start", 0.0, 0.80),
            (t0 + 0.420, "rel_open_r", +0.28, 0.92),
            (t0 + 0.620, "rel_open_l", -0.28, 0.90),
            (t0 + 0.800, "rel_shake", 0.0, 0.75),
            (t0 + 1.020, "rel_ejector_r", +0.28, 0.92),
            (t0 + 1.150, "rel_ejector_l", -0.28, 0.88),
            (t0 + 1.120, "rel_shell_1", +0.25, 0.85),
            (t0 + 1.240, "rel_shell_2", -0.25, 0.85),
            (t0 + 1.480, "case_drop_1", +0.30, 0.72),
            (t0 + 1.620, "case_drop_2", -0.30, 0.72),
            (t0 + 1.880, "rel_speedloader", 0.0, 0.98),
            (t0 + 2.580, "rel_arm_raise", 0.0, 0.82),
            (t0 + 2.940, "rel_close", +0.30, 1.00),
            (t0 + 3.100, "rel_close", -0.30, 0.98),
            (t0 + 3.220, "rel_end", 0.0, 0.75),
        ])
        def sub_sp(f):
            if f < 60:
                return "快装器换弹 · 推开转轮"
            if f < 102:
                return "快装器换弹 · 推杆抛壳 (6 枚黄铜弹壳)"
            if f < 146:
                return "快装器换弹 · 屏下快装器一次入弹"
            if f < 194:
                return "快装器换弹 · 抬枪展示新弹 → 错峰甩合"
            return "快装器换弹 · 无缝归位待机"
        def ammo_sp(f):
            if f < 74:
                return (0, 0)
            if f < 142:
                return (0, 0)
            return (6, 6)
        push_sync("speed_0", "speed_0", ci, sub_sp, ammo_sp)
    add_chapter("快装器换弹 (6 发)", "SPEEDLOADER_6", "MW19 完整范式模板", ch_speed)

    # 5. Plan A Single-Round Reload — Partial 3 Rounds (single_3_3: 289f = 4.82s!)
    def ch_single_3_3(ci, st):
        t0 = st / FPS
        seats_r = manifest["plan_a_seat_times"]["r"]["single_3_3"]
        seats_l = manifest["plan_a_seat_times"]["l"]["single_3_3"]
        n_open = 109
        n_mid = 3 * 36
        # Phase 1 reused opening Foley
        cues.extend([
            (t0 + 0.000, "rel_start", 0.0, 0.80),
            (t0 + 0.420, "rel_open_r", +0.28, 0.92),
            (t0 + 0.620, "rel_open_l", -0.28, 0.90),
            (t0 + 1.020, "rel_ejector_r", +0.28, 0.90),
            (t0 + 1.150, "rel_ejector_l", -0.28, 0.86),
            (t0 + 1.120, "rel_shell_1", +0.25, 0.78),
            (t0 + 1.480, "case_drop_1", +0.28, 0.65),
            (t0 + 1.600, "case_drop_2", -0.28, 0.65),
        ])
        # Phase 2 Plan A SingleSeat clicks (using project's approved S_DW715_SingleSeat.wav!)
        for sr in seats_r:
            cues.append((t0 + sr, "single_seat", +0.30, 0.96))
        for sl in seats_l:
            cues.append((t0 + sl, "single_seat", -0.30, 0.92))
        # Phase 3 reused recovery Foley (shifted cleanly by n_open + n_mid - 146!)
        shift_s = (n_open + n_mid - 146) / FPS
        cues.extend([
            (t0 + 2.580 + shift_s, "rel_arm_raise", 0.0, 0.82),
            (t0 + 2.940 + shift_s, "rel_close", +0.30, 1.00),
            (t0 + 3.100 + shift_s, "rel_close", -0.30, 0.98),
            (t0 + 3.220 + shift_s, "rel_end", 0.0, 0.75),
        ])

        def sub_s3(f):
            if f < n_open:
                return "[复用范式 Phase 1] 开巢 · 仅退 3 枚空壳 (保留 3 发实弹) → 收下屏幕"
            if f < n_open + n_mid:
                idx = min(3, (f - n_open) // 36 + 1)
                return f"[方案 A Phase 2] 屏下逐发装填 · 第 {idx}/3 发 (转轮 +60° 步进)"
            return "[复用范式 Phase 3] 抬枪展示 6 发满弹 → 错峰甩合 → 无缝归位"

        def ammo_s3(f):
            if f < n_open:
                return (3, 3)
            ra = 3 + sum(1 for sr in seats_r if f >= int(round(sr * FPS)))
            la = 3 + sum(1 for sl in seats_l if f >= int(round(sl * FPS)))
            return (min(6, ra), min(6, la))

        push_sync("single_3_3", "single_3_3", ci, sub_s3, ammo_s3)
    add_chapter("方案 A 逐发换弹 · 半仓 3 发", "PLAN_A_SINGLE_3_3", "复用收下/恢复范式模板", ch_single_3_3)

    # 6. Plan A Single-Round Reload — Empty 6 Rounds (single_0_6: 397f = 6.62s!)
    def ch_single_0_6(ci, st):
        t0 = st / FPS
        seats_r = manifest["plan_a_seat_times"]["r"]["single_0_6"]
        seats_l = manifest["plan_a_seat_times"]["l"]["single_0_6"]
        n_open = 109
        n_mid = 6 * 36
        cues.extend([
            (t0 + 0.000, "rel_start", 0.0, 0.80),
            (t0 + 0.420, "rel_open_r", +0.28, 0.92),
            (t0 + 0.620, "rel_open_l", -0.28, 0.90),
            (t0 + 1.020, "rel_ejector_r", +0.28, 0.92),
            (t0 + 1.150, "rel_ejector_l", -0.28, 0.88),
            (t0 + 1.120, "rel_shell_1", +0.25, 0.85),
            (t0 + 1.240, "rel_shell_2", -0.25, 0.85),
            (t0 + 1.480, "case_drop_1", +0.30, 0.72),
            (t0 + 1.620, "case_drop_2", -0.30, 0.72),
        ])
        for sr in seats_r:
            cues.append((t0 + sr, "single_seat", +0.30, 0.96))
        for sl in seats_l:
            cues.append((t0 + sl, "single_seat", -0.30, 0.92))
        shift_s = (n_open + n_mid - 146) / FPS
        cues.extend([
            (t0 + 2.580 + shift_s, "rel_arm_raise", 0.0, 0.82),
            (t0 + 2.940 + shift_s, "rel_close", +0.30, 1.00),
            (t0 + 3.100 + shift_s, "rel_close", -0.30, 0.98),
            (t0 + 3.220 + shift_s, "rel_end", 0.0, 0.75),
        ])

        def sub_s6(f):
            if f < n_open:
                return "[复用范式 Phase 1] 开巢 · 退尽 6 枚空壳 → 收下屏幕"
            if f < n_open + n_mid:
                idx = min(6, (f - n_open) // 36 + 1)
                return f"[方案 A Phase 2] 屏下逐发装填 · 第 {idx}/6 发 (转轮 +60° 步进)"
            return "[复用范式 Phase 3] 抬枪展示 6 发满弹 → 错峰甩合 → 无缝归位"

        def ammo_s6(f):
            if f < n_open:
                return (0, 0)
            ra = sum(1 for sr in seats_r if f >= int(round(sr * FPS)))
            la = sum(1 for sl in seats_l if f >= int(round(sl * FPS)))
            return (min(6, ra), min(6, la))

        push_sync("single_0_6", "single_0_6", ci, sub_s6, ammo_s6)
    add_chapter("方案 A 逐发换弹 · 空仓 6 发", "PLAN_A_SINGLE_0_6", "全空 6 发逐粒入弹", ch_single_0_6)

    # 7. Normal Sprint (sprint_in + sprint loop: 29 + 119 = 148f = 2.47s)
    def ch_sprint(ci, st):
        push_sync("sprint_in", "sprint_in", ci, lambda f: "无缝切入普通奔跑", lambda f: (6, 6))
        push_sync("sprint", "sprint", ci, lambda f: "普通奔跑四步周期循环 (零抽动平滑节奏)", lambda f: (6, 6))
    add_chapter("普通奔跑", "NORMAL_SPRINT", "平滑四步循环", ch_sprint)

    # 8. Tactical Super Sprint (super_sprint_in + super_sprint + super_sprint_out: 29 + 117 + 21 = 167f = 2.78s)
    def ch_supersprint(ci, st):
        push_sync("super_sprint_in", "super_sprint_in", ci, lambda f: "持续奔跑晋升 → 战术冲刺高位举枪", lambda f: (6, 6))
        push_sync("super_sprint", "super_sprint", ci, lambda f: "战术冲刺四步高位交替摆臂 (对齐步枪逻辑)", lambda f: (6, 6))
        push_sync("super_sprint_out", "super_sprint_out", ci, lambda f: "退出战术冲刺 → 0.00cm 无缝回待机", lambda f: (6, 6))
    add_chapter("战术冲刺 (高举位)", "TACTICAL_SUPER_SPRINT", "持续奔跑无缝晋升", ch_supersprint)

    # 9. Stereo Dual Inspect (281f = 4.68s)
    def ch_inspect(ci, st):
        t0 = st / FPS
        cues.extend([
            (t0 + 0.000, "inspect_1", 0.0, 0.88),
            (t0 + 1.133, "inspect_2", 0.0, 0.88),
            (t0 + 2.067, "inspect_3", 0.0, 0.88),
            (t0 + 3.800, "inspect_4", 0.0, 0.88),
        ])
        push_sync("inspect", "inspect", ci, lambda f: "双持镀铬左轮立体检视 · 细看转轮与枪身", lambda f: (6, 6))
    add_chapter("双持检视", "INSPECT", "立体双枪检视", ch_inspect)

    # 10. QuickCombat Right & Left Whip (49 + 12 + 49 = 110f = 1.83s)
    def ch_qc(ci, st):
        t0 = st / FPS
        cues.append((t0 + 0.08, "melee_swing_1", +0.25, 0.90))
        cues.append((t0 + 0.18, "melee_hit_1", +0.25, 0.90))
        push_sync("quickcombat", "quickcombat", ci, lambda f: "快速近战 · 右手枪身甩击 (0.80s 契约)", lambda f: (6, 6))
        push_sync("idle", "idle", ci, lambda f: "衔接过渡", lambda f: (6, 6), 0, 12)
        t1 = (st + 61) / FPS
        cues.append((t1 + 0.08, "melee_swing_2", -0.25, 0.90))
        cues.append((t1 + 0.18, "melee_hit_2", -0.25, 0.90))
        push_sync("quickcombat_left", "quickcombat_left", ci, lambda f: "快速近战 · 左手枪身甩击 (0.80s 契约)", lambda f: (6, 6))
    add_chapter("快速近战 (右/左甩击)", "QUICKCOMBAT", "0.80s 契约 · 零穿模", ch_qc)

    # 11. Holster -> Cowboy Cross-Draw -> Settle (23 + 12 + 59 + 30 = 124f = 2.07s)
    def ch_holster_draw(ci, st):
        t0 = st / FPS
        cues.append((t0 + 0.02, "holster", 0.0, 0.85))
        push_sync("holster", "holster", ci, lambda f: "双枪快速收枪", lambda f: (6, 6))
        # Hold last holster frame briefly offscreen (12f)
        last_h = nlen("holster", "r") - 1
        for _ in range(12):
            frames.append(dict(r_role="holster", r_f=last_h, l_role="holster", l_f=last_h, ch=ci, sub="腰间拔枪准备", r_ammo=6, l_ammo=6))
        t_dr = (st + 35) / FPS
        cues.append((t_dr + 0.02, "draw_raise", 0.0, 0.95))
        push_sync("draw", "draw", ci, lambda f: "经典牛仔交叉双拔 (3D 间隙 6.01cm 零穿模!)", lambda f: (6, 6))
        push_sync("idle", "idle", ci, lambda f: "归位待机 · 全套演示完", lambda f: (6, 6), 0, 30)
    add_chapter("收枪 → 交叉双拔", "HOLSTER_AND_DRAW", "牛仔交叉拔枪零碰撞", ch_holster_draw)

    # Define 5 SlowMo (0.5x = playing exact 60Hz source frames at 30fps!) inspection highlights
    m_by_en = {m["en"]: m for m in marks}
    slow_defs = [
        ("首次装备 · 开巢检查与同步甩合", m_by_en["DRAW_FIRST"]["start"], m_by_en["DRAW_FIRST"]["end"]),
        ("双动开火 · 击锤压落 + 转轮 60° 索引", m_by_en["FIRE_COMBO"]["start"], m_by_en["FIRE_COMBO"]["start"] + 90),
        ("快装器换弹 · 推杆抛壳与抬枪甩合", m_by_en["SPEEDLOADER_6"]["start"] + 24, m_by_en["SPEEDLOADER_6"]["end"] - 10),
        ("方案 A 逐发换弹 (3发) · 复用收下/恢复衔接", m_by_en["PLAN_A_SINGLE_3_3"]["start"] + 24, m_by_en["PLAN_A_SINGLE_3_3"]["end"] - 10),
        ("牛仔交叉双拔 · 零穿模交叉精查", m_by_en["HOLSTER_AND_DRAW"]["start"] + 34, m_by_en["HOLSTER_AND_DRAW"]["end"] - 18),
    ]
    slow_marks = []
    cur_s = 0.0
    for title, lo, hi in slow_defs:
        dur_slow = (hi - lo) / 30.0  # 60Hz source played at 30fps = exact 0.5x!
        slow_marks.append(dict(title=title, lo=int(lo), hi=int(hi), slow_t=round(cur_s, 3), dur=round(dur_slow, 3)))
        cur_s += dur_slow

    tl = dict(
        fps=FPS,
        total_frames=len(frames),
        duration_s=round(len(frames) / FPS, 4),
        marks=marks,
        slow_marks=slow_marks,
        cues=cues,
    )
    return frames, tl


if __name__ == "__main__":
    fr, tl = build_timeline()
    print(f"Timeline built: {tl['total_frames']} frames ({tl['duration_s']:.2f}s @ {FPS}fps), {len(tl['marks'])} chapters, {len(tl['cues'])} audio cues")
    for m in tl["marks"]:
        print(f"  {m['index']+1:02d}. {m['zh']:24s} [{m['start']:4d}..{m['end']:4d}] ({m['start_s']:5.2f}s..{m['end_s']:5.2f}s)")
    print("SlowMo 0.5x highlights:", sum(s["dur"] for s in tl["slow_marks"]), "s total")
