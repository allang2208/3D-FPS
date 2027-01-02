"""Build 4 anti-fatigue 48 kHz / 24-bit Mono masters derived from the user-approved
Scheme 2 (02_HeavyWedge_TimberSplit — 重斧劈裂硬木崩丝型) recipe.

Each take preserves the exact Scheme 2 tonal DNA (heavy chest-punching sub-bass +
~14ms two-stage crisp hardwood fiber wedge split, -1.3 dBFS peak, <0.8 ms onset,
smooth cosine tail fade with zero spectral cliffs) while drawing from distinct
real-recording takes (fgs_axe_chop_tree Takes 1/2/3, ebs_tree_chop 01..04) and
micro-varied wedge timing (12..16 ms) so consecutive swings never sound robotic.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import soundfile as sf

ROOT = Path(r"d:\FPS3D\FPSGAME\SourceAssets\ProductionTools\AxeChopAudio_20270102")
sys.path.insert(0, str(ROOT))
import compose_axe_chop_candidates as cc  # noqa: E402

SR = cc.SR
_ISO_OUT = os.environ.get("FPSGAME_ISOLATED_OUT_DIR", "").strip()
MASTERS_DIR = Path(_ISO_OUT) if _ISO_OUT else (ROOT / "Masters")
MASTERS_DIR.mkdir(parents=True, exist_ok=True)


def build_scheme2_take(
    S: dict,
    *,
    axe_stem: np.ndarray,
    axe_pitch: float,
    ebs_stem: np.ndarray,
    ebs_pitch: float,
    shield_pitch: float,
    beam_crack_start_ms: float,
    beam_crack_pitch: float,
    tree_crack_start_ms: float,
    split_delay_ms: float,
    crack_delay_ms: float,
    snap_gain_db: float,
    bark_gain_db: float,
) -> np.ndarray:
    buf = np.zeros(int(0.95 * SR), dtype="float64")
    shield_low = cc.align_to_onset(cc.slice_ms(S["shield_shockwave"], 0.0, 580.0, 0.5, 260.0), 0.05, 1.0)
    beam_slam = cc.align_to_onset(cc.slice_ms(S["beam_slam"], 0.0, 560.0, 0.5, 260.0), 0.05, 1.0)
    beam_crack = cc.align_to_onset(cc.slice_ms(S["beam_break"], beam_crack_start_ms, 460.0, 2.0, 210.0), 0.08, 1.5)
    tree_crack = cc.align_to_onset(cc.slice_ms(S["tree_crack"], tree_crack_start_ms, 420.0, 2.0, 190.0), 0.08, 1.5)
    bark_tear = cc.align_to_onset(cc.slice_ms(S["fgs_strip_bark"], 470.0, 280.0, 2.0, 140.0), 0.08, 1.0)
    bone_snap = cc.align_to_onset(cc.slice_ms(S["fgs_bone_crack"], 445.0, 220.0, 1.0, 110.0), 0.08, 1.0)

    bite = cc.exp_decay(cc.norm_active_rms(cc.bp(cc.pitch_shift_resample(axe_stem, axe_pitch), 240.0, 7800.0), -12.2), tau_ms=105.0, hold_ms=14.0)
    ebs = cc.exp_decay(cc.norm_active_rms(cc.bp(cc.pitch_shift_resample(ebs_stem, ebs_pitch), 160.0, 5000.0), -15.8), tau_ms=100.0, hold_ms=12.0)
    sub = cc.exp_decay(cc.norm_active_rms(cc.bp(cc.pitch_shift_resample(shield_low, shield_pitch), 44.0, 175.0), -12.8), tau_ms=115.0, hold_ms=15.0)
    slam = cc.exp_decay(cc.norm_active_rms(cc.bp(beam_slam, 60.0, 420.0), -14.5), tau_ms=105.0, hold_ms=12.0)
    split = cc.exp_decay(cc.norm_active_rms(cc.bp(cc.pitch_shift_resample(beam_crack, beam_crack_pitch), 420.0, 6400.0), -13.6), tau_ms=135.0, hold_ms=22.0)
    crack = cc.exp_decay(cc.norm_active_rms(cc.bp(tree_crack, 520.0, 5400.0), -16.2), tau_ms=125.0, hold_ms=18.0)
    snap = cc.exp_decay(cc.norm_active_rms(cc.bp(bone_snap, 1400.0, 7000.0), -20.5), tau_ms=55.0, hold_ms=6.0)
    bark = cc.exp_decay(cc.norm_active_rms(cc.bp(bark_tear, 1800.0, 8400.0), -22.0), tau_ms=68.0, hold_ms=8.0)

    cc.add_layer(buf, bite, offset_ms=0.0, gain_db=0.8)
    cc.add_layer(buf, ebs, offset_ms=1.0, gain_db=-2.2)
    cc.add_layer(buf, sub, offset_ms=0.0, gain_db=0.4)
    cc.add_layer(buf, slam, offset_ms=2.0, gain_db=-1.0)
    cc.add_layer(buf, split, offset_ms=split_delay_ms, gain_db=0.8)
    cc.add_layer(buf, crack, offset_ms=crack_delay_ms, gain_db=-1.8)
    cc.add_layer(buf, snap, offset_ms=max(9.0, split_delay_ms - 3.0), gain_db=snap_gain_db)
    cc.add_layer(buf, bark, offset_ms=crack_delay_ms + 4.0, gain_db=bark_gain_db)
    return cc.master_one_shot(buf, target_dur_s=0.68, ceiling_dbfs=-1.3, fade_out_ms=220.0)


def main():
    S = {k: cc.load_mono_48k(p) for k, p in cc.SOURCES.items()}

    axe_take1 = cc.align_to_onset(cc.slice_ms(S["fgs_axe_chop_tree"], 275.0, 420.0, 0.5, 180.0), 0.06, 1.0)
    axe_take2 = cc.align_to_onset(cc.slice_ms(S["fgs_axe_chop_tree"], 1165.0, 420.0, 0.5, 180.0), 0.06, 1.0)
    axe_take3 = cc.align_to_onset(cc.slice_ms(S["fgs_axe_chop_tree"], 1670.0, 160.0, 0.5, 70.0), 0.06, 1.0)
    ebs1 = cc.align_to_onset(cc.slice_ms(S["ebs_tree_chop_01"], 0.0, 480.0, 0.5, 220.0), 0.06, 1.0)
    ebs2 = cc.align_to_onset(cc.slice_ms(S["ebs_tree_chop_02"], 0.0, 480.0, 0.5, 220.0), 0.06, 1.0)
    ebs3 = cc.align_to_onset(cc.slice_ms(S["ebs_tree_chop_03"], 0.0, 480.0, 0.5, 220.0), 0.06, 1.0)
    ebs4 = cc.align_to_onset(cc.slice_ms(S["ebs_tree_chop_04"], 0.0, 480.0, 0.5, 220.0), 0.06, 1.0)

    specs = [
        # 01 = Exact approved Scheme 2 (02_HeavyWedge_TimberSplit)
        ("SW_Axe_ChopWood_01", dict(axe_stem=axe_take2, axe_pitch=0.96, ebs_stem=ebs4, ebs_pitch=0.92, shield_pitch=1.00, beam_crack_start_ms=365.0, beam_crack_pitch=1.00, tree_crack_start_ms=335.0, split_delay_ms=14.0, crack_delay_ms=22.0, snap_gain_db=-1.8, bark_gain_db=-2.8)),
        # 02 = Real axe_take1 + ebs1, slightly tighter heavier oak split
        ("SW_Axe_ChopWood_02", dict(axe_stem=axe_take1, axe_pitch=0.98, ebs_stem=ebs1, ebs_pitch=0.94, shield_pitch=0.97, beam_crack_start_ms=382.0, beam_crack_pitch=1.03, tree_crack_start_ms=348.0, split_delay_ms=16.0, crack_delay_ms=24.0, snap_gain_db=-2.2, bark_gain_db=-2.4)),
        # 03 = Real axe_take2 (deeper) + ebs2, punchy 12 ms crisp snap
        ("SW_Axe_ChopWood_03", dict(axe_stem=axe_take2, axe_pitch=0.93, ebs_stem=ebs2, ebs_pitch=0.90, shield_pitch=1.02, beam_crack_start_ms=352.0, beam_crack_pitch=0.96, tree_crack_start_ms=325.0, split_delay_ms=12.5, crack_delay_ms=20.0, snap_gain_db=-1.4, bark_gain_db=-3.2)),
        # 04 = Real axe_take3 + ebs3, fibrous bark-heavy wedge cleave
        ("SW_Axe_ChopWood_04", dict(axe_stem=axe_take3, axe_pitch=0.97, ebs_stem=ebs3, ebs_pitch=0.95, shield_pitch=0.95, beam_crack_start_ms=374.0, beam_crack_pitch=1.01, tree_crack_start_ms=340.0, split_delay_ms=15.0, crack_delay_ms=23.0, snap_gain_db=-2.0, bark_gain_db=-2.0)),
    ]

    manifest = {"approved_candidate": "02_HeavyWedge_TimberSplit", "sample_rate": SR, "bit_depth": 24, "channels": 1, "masters": []}
    audios = []
    for name, kw in specs:
        y = build_scheme2_take(S, **kw)
        out_wav = MASTERS_DIR / f"{name}.wav"
        sf.write(str(out_wav), y, SR, subtype="PCM_24")
        m = cc.metrics(y)
        sha = hashlib.sha256(out_wav.read_bytes()).hexdigest().upper()
        manifest["masters"].append({"asset_name": name, "wav": str(out_wav), "sha256": sha, "metrics": m})
        audios.append((name, y))
        print(
            f"{name:22s} dur={m['duration_s']:.3f}s onset={m['onset_ms']:.2f}ms "
            f"peak={m['peak_dbfs']:+.1f}dB rms={m['rms_dbfs']:+.1f}dB active={m['active_rms_dbfs']:+.1f}dB | "
            f"Sub={m['band_pct']['sub_20_90']:4.1f}% Lo={m['band_pct']['lo_90_300']:4.1f}% "
            f"Mid={m['band_pct']['mid_300_2k']:4.1f}% Hi={m['band_pct']['hi_2k_12k']:4.1f}% sha={sha[:16]}"
        )

    (MASTERS_DIR / "master_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    # Quick QA spectrogram check for all 4 final masters
    fig, axes = plt.subplots(4, 2, figsize=(12, 9.5), dpi=120)
    fig.patch.set_facecolor("#10141c")
    for idx, (name, y) in enumerate(audios):
        t = np.arange(len(y)) / SR
        axes[idx, 0].set_facecolor("#161b26")
        axes[idx, 0].plot(t, y, color="#f6c177", lw=0.7)
        axes[idx, 0].set_ylim(-1.05, 1.05)
        axes[idx, 0].set_title(f"{name} — Waveform", color="#e6edf3", fontsize=9)
        axes[idx, 0].tick_params(colors="#9aa6b8", labelsize=7)
        axes[idx, 1].set_facecolor("#161b26")
        axes[idx, 1].specgram(y, NFFT=1024, Fs=SR, noverlap=768, cmap="inferno", vmin=-95, vmax=-15)
        axes[idx, 1].set_yscale("symlog", linthresh=80)
        axes[idx, 1].set_ylim(25, 12000)
        axes[idx, 1].set_title(f"{name} — Spectrogram", color="#e6edf3", fontsize=9)
        axes[idx, 1].tick_params(colors="#9aa6b8", labelsize=7)
    plt.tight_layout()
    plt.savefig(str(MASTERS_DIR / "QA_Masters_01_04.png"), facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == "__main__":
    main()
