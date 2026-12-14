"""
Quantitative simulation of exact C++ continuous-fire ADS scope axial motion & screen-space bezel diameter pumping:
  - Compares BEFORE (raw GunKickPosition.Z*3.2 + ClipADSPosition.Z + AimFireAnimation WPN_root 1.9cm punch)
    vs AFTER Plan-A (overdamped ScopeSettledAxialCM + AimFireAnimation axial counter-stabilization)
    across 800 RPM M4A1 (6x LPVO & 4x) and 600 RPM AKM (4x PSO-1) 15-round bursts!
"""
import math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

REV = Path(r"F:\FPSGAMEData\ArtReviews\ScopeADSPolish_20261214")
REV.mkdir(parents=True, exist_ok=True)

EYE_RELIEF_CM = 7.0
ADS_AXIAL_SCALE = 3.2
VIEWMODEL_GAIN = 0.35


def clip_wave(sec):
    if sec < 0.0:
        return 0.0
    if sec < 0.033:
        a = sec / 0.033
        return a * a * (3.0 - 2.0 * a)
    return math.exp(-(sec - 0.033) / 0.11)


def simulate_burst(rpm: float, shots: int, has_anim_bone: bool, anim_peak_cm: float, clip_ads_m: float, zoom: float,
                   stiff=300.0, damp=24.0, pos_z_prof=1.16):
    dt = 1.0 / 240.0
    interval = 60.0 / rpm
    total_t = shots * interval + 0.45
    steps = int(total_t / dt)

    z = 0.0
    vz = 0.0
    settled_cm = 0.0
    pulse = 0.0
    last_shot = -10.0
    recover_at = -10.0
    shot_idx = 0

    zoom_t = max(0.0, min(1.0, (zoom - 1.0) / 5.0))
    axial_gain = 0.28 + (0.13 - 0.28) * zoom_t
    max_axial_cm = 0.95 + (0.35 - 0.95) * zoom_t
    cancel_ratio = 0.76 + (0.90 - 0.76) * zoom_t

    ts, before_cm, after_cm, before_diam_pct, after_diam_pct, eye_pulse = [], [], [], [], [], []
    for i in range(steps):
        t = i * dt
        if shot_idx < shots and t >= shot_idx * interval:
            burst_gain = 1.12 if shot_idx == 0 else (1.0 + (0.86 - 1.0) * min(shot_idx, 8) / 8.0)
            vz += 0.70 * pos_z_prof * VIEWMODEL_GAIN * burst_gain
            pulse = min(0.72, pulse + 0.27 * burst_gain)
            last_shot = t
            recover_at = t + max(0.065, min(0.12, interval * 0.8))
            shot_idx += 1

        # Exact C++ spring advance
        recovering = t >= recover_at
        d = (1.94 * math.sqrt(stiff)) if recovering else damp
        az = -stiff * z - d * vz
        vz += az * dt
        z += vz * dt

        age = (t - last_shot) if last_shot >= 0.0 else -1.0
        cw = clip_wave(age)
        raw_spring_clip_cm = max(-1.0, min(5.5, (z * ADS_AXIAL_SCALE + clip_ads_m * cw) * 100.0))
        anim_back_cm = (anim_peak_cm * cw) if has_anim_bone else 0.0

        # BEFORE total backward push toward 7cm eye
        tot_before = raw_spring_clip_cm + anim_back_cm

        # AFTER Plan-A overdamped axial seat + bone counter-stabilization
        target_scope_cm = max(-0.08, min(max_axial_cm, raw_spring_clip_cm * axial_gain))
        rate = 18.0 if target_scope_cm >= settled_cm else 6.2
        settled_cm += (target_scope_cm - settled_cm) * (1.0 - math.exp(-rate * dt))
        tot_after = settled_cm + anim_back_cm * (1.0 - cancel_ratio)

        pulse *= math.exp(-9.5 * dt)

        # Projected angular diameter change (%) of bezel at 7.0cm eye relief: 100*(7/(7-d) - 1)
        d_b = max(1.2, EYE_RELIEF_CM - tot_before)
        d_a = max(1.2, EYE_RELIEF_CM - tot_after)
        ts.append(t)
        before_cm.append(tot_before)
        after_cm.append(tot_after)
        before_diam_pct.append((EYE_RELIEF_CM / d_b - 1.0) * 100.0)
        after_diam_pct.append((EYE_RELIEF_CM / d_a - 1.0) * 100.0)
        eye_pulse.append(pulse * 100.0)

    return (np.array(ts), np.array(before_cm), np.array(after_cm),
            np.array(before_diam_pct), np.array(after_diam_pct), np.array(eye_pulse))


fig, axes = plt.subplots(2, 2, figsize=(16, 9), facecolor="#10151d")
cases = [
    ("M4A1 800 RPM Full-Auto · LPVO 6x (15-Round Burst)", 800.0, 15, True, 1.93, 0.0, 6.0, 300.0, 24.0, 1.16),
    ("AKM / A762 600 RPM Full-Auto · PSO-1 4x (15-Round Burst)", 600.0, 15, False, 0.0, 0.015, 4.0, 275.0, 22.0, 1.22),
]

for col, (title, rpm, shots, has_bone, bone_cm, clip_m, zoom, st, dp, pz) in enumerate(cases):
    ts, b_cm, a_cm, b_pct, a_pct, ep = simulate_burst(rpm, shots, has_bone, bone_cm, clip_m, zoom, st, dp, pz)
    b_rip = float(np.ptp(b_cm[(ts>0.2)&(ts<1.0)]))
    a_rip = float(np.ptp(a_cm[(ts>0.2)&(ts<1.0)]))
    bp_rip = float(np.ptp(b_pct[(ts>0.2)&(ts<1.0)]))
    ap_rip = float(np.ptp(a_pct[(ts>0.2)&(ts<1.0)]))
    # Row 0: Axial displacement (cm)
    ax = axes[0, col]
    ax.set_facecolor("#161c26")
    ax.plot(ts, b_cm, color="#ff5c5c", lw=1.8, alpha=0.90, label=f"BEFORE raw axial kick (peak {b_cm.max():.2f} cm, p2p burst {b_rip:.2f} cm)")
    ax.plot(ts, a_cm, color="#38e8ff", lw=2.2, label=f"AFTER Plan-A stabilized (peak {a_cm.max():.2f} cm, p2p burst {a_rip:.2f} cm)")
    ax.set_title(f"{title}\nAxial Scope Displacement Toward 7.0cm Eye (cm)", color="white", fontsize=11)
    ax.set_ylabel("Rearward Travel (cm)", color="#ccc")
    ax.tick_params(colors="#aaa")
    ax.grid(True, alpha=0.18)
    ax.legend(fontsize=8.5, loc="upper right")

    # Row 1: Projected bezel screen diameter expansion % + optical eyebox pulse %
    ax2 = axes[1, col]
    ax2.set_facecolor("#161c26")
    ax2.plot(ts, b_pct, color="#ff5c5c", lw=1.8, alpha=0.90, label=f"BEFORE Bezel Diameter Pump % (peak +{b_pct.max():.0f}%)")
    ax2.plot(ts, a_pct, color="#38e8ff", lw=2.2, label=f"AFTER Plan-A Bezel Diameter Change % (peak +{a_pct.max():.1f}%)")
    ax2.plot(ts, ep * 0.25, color="#f5b841", lw=1.5, ls="--", label="AFTER Optical Eyebox Recoil Pulse (scaled 0.25x, max 72%, center r<=0.69 clear)")
    ax2.set_title("Screen-Space 3D Scope Bezel Diameter Pumping (%) & Optical Eyebox Response", color="white", fontsize=10.5)
    ax2.set_xlabel("Time (seconds)", color="#ccc")
    ax2.set_ylabel("Bezel Diameter Expansion (%)", color="#ccc")
    ax2.tick_params(colors="#aaa")
    ax2.grid(True, alpha=0.18)
    ax2.legend(fontsize=8.5, loc="upper right")

    print(f"[{title}]")
    print(f"  Axial peak: {b_cm.max():.2f}cm -> {a_cm.max():.2f}cm | Burst ripple p2p: {b_rip:.2f}cm -> {a_rip:.2f}cm")
    print(f"  Bezel screen diameter pump peak: +{b_pct.max():.1f}% -> +{a_pct.max():.1f}% | Burst pump ripple: {bp_rip:.1f}% -> {ap_rip:.1f}%")

fig.tight_layout()
out = REV / "Sheet1_PlanA_Axial_And_Bezel_Pump_Analysis.png"
fig.savefig(out, dpi=150)
print("SAVED:", out)
