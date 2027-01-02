"""Deterministic Active-RMS multi-band composition of 3 sharply differentiated,
heavy & bass-rich logging axe wood-chopping SFX candidates for user audition.

Follows FPSGAME ue5-audio-workflow standards:
- Built from real studio recordings in RawPool (FreeGameSoundsVol1, EasyBuildingSystem,
  HarvestTimber, DoorPush, WoodenBuckler, SupportBeamBrute, SiegeEngines).
- 48 kHz / 24-bit PCM WAV output, <2 ms sharp onset, -1.3 dBFS peak ceiling,
  zero brickwalling, smooth cosine tail fade (zero spectral cliff).
- Outputs single-hit candidates, 3-hit cadence previews, A/B/C comparison reel,
  provenance.json, manifest.json, and waveform/spectrogram QA sheet.
"""
import base64
import hashlib
import io
import json
import os
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import soundfile as sf
from scipy.signal import butter, resample_poly, sosfiltfilt

SR = 48000
ROOT = Path(r"d:\FPS3D\FPSGAME\SourceAssets\ProductionTools\AxeChopAudio_20270102")
RAW_DIR = ROOT / "RawPool"
OUT_DIR = ROOT / "Candidates"
OUT_DIR.mkdir(parents=True, exist_ok=True)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

SOURCES = {
    "fgs_axe_chop_tree": RAW_DIR / "fgs_axe_chop_tree.wav",
    "ebs_tree_chop_01": RAW_DIR / "ebs_tree_chop_01.wav",
    "ebs_tree_chop_02": RAW_DIR / "ebs_tree_chop_02.wav",
    "ebs_tree_chop_03": RAW_DIR / "ebs_tree_chop_03.wav",
    "ebs_tree_chop_04": RAW_DIR / "ebs_tree_chop_04.wav",
    "fgs_strip_bark": RAW_DIR / "fgs_strip_bark.wav",
    "fgs_bone_crack": RAW_DIR / "fgs_bone_crack.wav",
    "shield_shockwave": RAW_DIR / "shield_shockwave.wav",
    "wh_ground_impact": RAW_DIR / "wh_ground_impact.wav",
    "siege_treb_impact": RAW_DIR / "siege_treb_impact.wav",
    "tree_crack": Path(r"d:\FPS3D\FPSGAME\SourceAssets\HarvestTimber20260913\Delivery\S_TreeCrack.wav"),
    "tree_landing": Path(r"d:\FPS3D\FPSGAME\SourceAssets\HarvestTimber20260913\Delivery\S_TreeLanding.wav"),
    "door_impact": Path(r"d:\FPS3D\FPSGAME\SourceAssets\DoorPush20261002\UserAudio20261002\S_DoorPushImpact.wav"),
    "beam_break": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\Audio\FinalMasters_V3\S_SupportBeam_Break.wav"),
    "beam_slam": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\Audio\FinalMasters_V3\S_SupportBeam_FistSlam.wav"),
}


def load_mono_48k(path: Path) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp = tf.name
    try:
        subprocess.run(
            [FFMPEG, "-y", "-i", str(path), "-ac", "1", "-ar", str(SR), "-c:a", "pcm_f32le", tmp],
            check=True,
            capture_output=True,
        )
        x, sr = sf.read(tmp, dtype="float64")
        assert sr == SR
        return x
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def pitch_shift_resample(x: np.ndarray, ratio: float) -> np.ndarray:
    """Natural tape-style pitch/speed scaling (<1.0 = heavier/deeper, >1.0 = brighter/snappier)."""
    if abs(ratio - 1.0) < 1e-4:
        return x.copy()
    # Resample to length / ratio so playing at SR shifts pitch by ratio
    up = int(round(1000 / ratio))
    down = 1000
    g = int(np.gcd(up, down))
    return resample_poly(x, up // g, down // g)


def slice_ms(x: np.ndarray, start_ms: float, dur_ms: float, fade_in_ms: float = 1.0, fade_out_ms: float = 40.0) -> np.ndarray:
    i0 = max(0, int(round(start_ms * SR / 1000.0)))
    n = int(round(dur_ms * SR / 1000.0))
    seg = x[i0 : i0 + n].copy()
    if len(seg) < n:
        seg = np.pad(seg, (0, n - len(seg)))
    fi = min(len(seg) // 2, int(round(fade_in_ms * SR / 1000.0)))
    fo = min(len(seg) // 2, int(round(fade_out_ms * SR / 1000.0)))
    if fi > 1:
        seg[:fi] *= 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, fi)))
    if fo > 1:
        seg[-fo:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo)))
    return seg


def align_to_onset(x: np.ndarray, threshold_rel: float = 0.06, pre_ms: float = 1.0) -> np.ndarray:
    pk = float(np.max(np.abs(x)) + 1e-12)
    idx = int(np.argmax(np.abs(x) > pk * threshold_rel))
    pre = int(round(pre_ms * SR / 1000.0))
    start = max(0, idx - pre)
    return x[start:].copy()


def bp(x: np.ndarray, lo_hz: float, hi_hz: float, order: int = 4) -> np.ndarray:
    nyq = 0.5 * SR
    if lo_hz <= 0 and hi_hz >= nyq:
        return x.copy()
    if lo_hz <= 0:
        sos = butter(order, hi_hz / nyq, btype="low", output="sos")
    elif hi_hz >= nyq:
        sos = butter(order, lo_hz / nyq, btype="high", output="sos")
    else:
        sos = butter(order, [lo_hz / nyq, hi_hz / nyq], btype="band", output="sos")
    return sosfiltfilt(sos, x)


def norm_active_rms(x: np.ndarray, target_dbfs: float = -16.0) -> np.ndarray:
    pk = float(np.max(np.abs(x)) + 1e-12)
    active = x[np.abs(x) > pk * 0.02]
    rms = float(np.sqrt(np.mean(active * active)) + 1e-12) if len(active) > 16 else float(np.sqrt(np.mean(x * x)) + 1e-12)
    target = 10.0 ** (target_dbfs / 20.0)
    return x * (target / rms)


def norm_peak(x: np.ndarray, target_dbfs: float = -3.0) -> np.ndarray:
    pk = float(np.max(np.abs(x)) + 1e-12)
    return x * ((10.0 ** (target_dbfs / 20.0)) / pk)


def exp_decay(x: np.ndarray, tau_ms: float, hold_ms: float = 0.0) -> np.ndarray:
    t_ms = np.arange(len(x)) * 1000.0 / SR
    env = np.where(t_ms <= hold_ms, 1.0, np.exp(-(t_ms - hold_ms) / max(1.0, tau_ms)))
    return x * env


def add_layer(buf: np.ndarray, layer: np.ndarray, offset_ms: float = 0.0, gain_db: float = 0.0) -> None:
    i0 = max(0, int(round(offset_ms * SR / 1000.0)))
    g = 10.0 ** (gain_db / 20.0)
    end = min(len(buf), i0 + len(layer))
    if end > i0:
        buf[i0:end] += layer[: end - i0] * g


def add_forest_early_reflections(x: np.ndarray, taps_ms_db, lpf_hz: float = 1600.0) -> np.ndarray:
    wet = bp(x, 60.0, lpf_hz, order=2)
    out = x.copy()
    for d_ms, db in taps_ms_db:
        add_layer(out, wet, offset_ms=d_ms, gain_db=db)
    return out


def master_one_shot(raw: np.ndarray, target_dur_s: float, ceiling_dbfs: float = -1.3, fade_out_ms: float = 140.0) -> np.ndarray:
    # 1) Remove DC & sub-30 Hz rumble
    x = bp(raw, 34.0, 18500.0, order=2)
    # 2) Align crisp onset within ~1 ms of sample 0
    x = align_to_onset(x, threshold_rel=0.05, pre_ms=1.0)
    n = int(round(target_dur_s * SR))
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    else:
        x = x[:n]
    # 3) Gentle attack ramp (0.8 ms) to prevent click, smooth cosine tail fade
    fi = int(round(0.0008 * SR))
    if fi > 1:
        x[:fi] *= np.linspace(0.0, 1.0, fi)
    fo = min(len(x) // 2, int(round(fade_out_ms * SR / 1000.0)))
    if fo > 1:
        x[-fo:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo)))
    # 4) Soft analog saturation only on extreme micro-peaks (preserves dynamic punch without brickwalling)
    pk = float(np.max(np.abs(x)) + 1e-12)
    x = x / pk
    x = np.tanh(x * 1.35) / np.tanh(1.35)
    # 5) Final true-peak ceiling normalize
    pk2 = float(np.max(np.abs(x)) + 1e-12)
    x = x * ((10.0 ** (ceiling_dbfs / 20.0)) / pk2)
    return x


def metrics(x: np.ndarray) -> dict:
    pk = float(np.max(np.abs(x)) + 1e-12)
    rms = float(np.sqrt(np.mean(x * x)) + 1e-12)
    act = x[np.abs(x) > pk * 0.02]
    arms = float(np.sqrt(np.mean(act * act)) + 1e-12) if len(act) else rms
    n500 = min(len(x), int(0.35 * SR))
    p350 = float(np.sqrt(np.mean(x[:n500] ** 2)) + 1e-12)
    onset_ms = float(int(np.argmax(np.abs(x) > pk * 0.08)) * 1000.0 / SR)
    spec = np.abs(np.fft.rfft(x)) ** 2
    freqs = np.fft.rfftfreq(len(x), 1.0 / SR)
    tot = float(spec.sum() + 1e-18)
    sub = float(spec[(freqs >= 20) & (freqs < 90)].sum() / tot * 100.0)
    lo = float(spec[(freqs >= 90) & (freqs < 300)].sum() / tot * 100.0)
    mid = float(spec[(freqs >= 300) & (freqs < 2000)].sum() / tot * 100.0)
    hi = float(spec[(freqs >= 2000) & (freqs < 12000)].sum() / tot * 100.0)
    return {
        "duration_s": round(len(x) / SR, 3),
        "onset_ms": round(onset_ms, 2),
        "peak_dbfs": round(20.0 * np.log10(pk), 2),
        "rms_dbfs": round(20.0 * np.log10(rms), 2),
        "active_rms_dbfs": round(20.0 * np.log10(arms), 2),
        "punch350_dbfs": round(20.0 * np.log10(p350), 2),
        "band_pct": {
            "sub_20_90": round(sub, 1),
            "lo_90_300": round(lo, 1),
            "mid_300_2k": round(mid, 1),
            "hi_2k_12k": round(hi, 1),
        },
    }


def make_3hit_preview(single: np.ndarray, interval_s: float = 0.92) -> np.ndarray:
    """3-swing realistic chopping preview with slight natural pitch/gain variation."""
    specs = [(0.0, 1.00, 0.0), (interval_s, 0.965, -0.6), (interval_s * 2.0, 1.025, 0.3)]
    total = int((interval_s * 2.0 + len(single) / SR + 0.35) * SR)
    buf = np.zeros(total, dtype="float64")
    for t_s, pitch, db in specs:
        v = pitch_shift_resample(single, pitch)
        add_layer(buf, v, offset_ms=t_s * 1000.0, gain_db=db)
    pk = float(np.max(np.abs(buf)) + 1e-12)
    if pk > 10.0 ** (-1.0 / 20.0):
        buf *= (10.0 ** (-1.0 / 20.0)) / pk
    return buf


def main():
    print("Loading studio audio stems...")
    S = {k: load_mono_48k(p) for k, p in SOURCES.items()}

    # Extract clean single-hit slices with generous natural decay tails (zero spectral cutoff cliffs!)
    axe_take1 = align_to_onset(slice_ms(S["fgs_axe_chop_tree"], 275.0, 420.0, 0.5, 180.0), 0.06, 1.0)
    axe_take2 = align_to_onset(slice_ms(S["fgs_axe_chop_tree"], 1165.0, 420.0, 0.5, 180.0), 0.06, 1.0)
    ebs1 = align_to_onset(slice_ms(S["ebs_tree_chop_01"], 0.0, 480.0, 0.5, 220.0), 0.06, 1.0)
    ebs2 = align_to_onset(slice_ms(S["ebs_tree_chop_02"], 0.0, 480.0, 0.5, 220.0), 0.06, 1.0)
    ebs4 = align_to_onset(slice_ms(S["ebs_tree_chop_04"], 0.0, 480.0, 0.5, 220.0), 0.06, 1.0)
    door_thud = align_to_onset(slice_ms(S["door_impact"], 28.0, 560.0, 0.5, 260.0), 0.06, 1.0)
    shield_low = align_to_onset(slice_ms(S["shield_shockwave"], 0.0, 580.0, 0.5, 260.0), 0.05, 1.0)
    tree_land = align_to_onset(slice_ms(S["tree_landing"], 0.0, 560.0, 0.5, 260.0), 0.05, 1.0)
    treb_boom = align_to_onset(slice_ms(S["siege_treb_impact"], 0.0, 740.0, 0.5, 320.0), 0.05, 1.0)
    beam_slam = align_to_onset(slice_ms(S["beam_slam"], 0.0, 560.0, 0.5, 260.0), 0.05, 1.0)
    beam_crack = align_to_onset(slice_ms(S["beam_break"], 365.0, 460.0, 2.0, 210.0), 0.08, 1.5)
    tree_crack = align_to_onset(slice_ms(S["tree_crack"], 335.0, 420.0, 2.0, 190.0), 0.08, 1.5)
    bark_tear = align_to_onset(slice_ms(S["fgs_strip_bark"], 470.0, 280.0, 2.0, 140.0), 0.08, 1.0)
    bone_snap = align_to_onset(slice_ms(S["fgs_bone_crack"], 445.0, 220.0, 1.0, 110.0), 0.08, 1.0)

    # =========================================================================
    # CANDIDATE 01: DeepOakThud_SolidBite (沉重古木实心闷砸型)
    # Dense, tight, weighty solid-oak thud with heavy blade embed and tight low-end punch.
    # =========================================================================
    buf1 = np.zeros(int(0.85 * SR), dtype="float64")
    c1_bite = exp_decay(norm_active_rms(bp(pitch_shift_resample(axe_take1, 0.88), 180.0, 4600.0), -13.0), tau_ms=95.0, hold_ms=14.0)
    c1_ebs = exp_decay(norm_active_rms(bp(pitch_shift_resample(ebs1, 0.85), 120.0, 3000.0), -16.0), tau_ms=95.0, hold_ms=12.0)
    c1_oak_body = exp_decay(norm_active_rms(bp(pitch_shift_resample(door_thud, 0.90), 44.0, 310.0), -11.8), tau_ms=105.0, hold_ms=16.0)
    c1_sub_punch = exp_decay(norm_active_rms(bp(tree_land, 38.0, 115.0), -12.8), tau_ms=90.0, hold_ms=12.0)
    c1_compress = exp_decay(norm_active_rms(bp(tree_crack, 260.0, 2600.0), -20.5), tau_ms=85.0, hold_ms=10.0)
    add_layer(buf1, c1_bite, offset_ms=0.0, gain_db=0.8)
    add_layer(buf1, c1_ebs, offset_ms=1.5, gain_db=-2.0)
    add_layer(buf1, c1_oak_body, offset_ms=0.0, gain_db=1.0)
    add_layer(buf1, c1_sub_punch, offset_ms=0.5, gain_db=0.2)
    add_layer(buf1, c1_compress, offset_ms=14.0, gain_db=-1.5)
    cand1 = master_one_shot(buf1, target_dur_s=0.56, ceiling_dbfs=-1.3, fade_out_ms=190.0)

    # =========================================================================
    # CANDIDATE 02: HeavyWedge_TimberSplit (重斧劈裂硬木崩丝型)
    # Two-stage tactile power: heavy bass punch on contact -> crisp hardwood fiber wedge split!
    # =========================================================================
    buf2 = np.zeros(int(0.95 * SR), dtype="float64")
    c2_bite = exp_decay(norm_active_rms(bp(pitch_shift_resample(axe_take2, 0.96), 240.0, 7800.0), -12.2), tau_ms=105.0, hold_ms=14.0)
    c2_ebs = exp_decay(norm_active_rms(bp(pitch_shift_resample(ebs4, 0.92), 160.0, 5000.0), -15.8), tau_ms=100.0, hold_ms=12.0)
    c2_sub = exp_decay(norm_active_rms(bp(shield_low, 44.0, 175.0), -12.8), tau_ms=115.0, hold_ms=15.0)
    c2_slam = exp_decay(norm_active_rms(bp(beam_slam, 60.0, 420.0), -14.5), tau_ms=105.0, hold_ms=12.0)
    c2_split = exp_decay(norm_active_rms(bp(beam_crack, 420.0, 6400.0), -13.6), tau_ms=135.0, hold_ms=22.0)
    c2_crack = exp_decay(norm_active_rms(bp(tree_crack, 520.0, 5400.0), -16.2), tau_ms=125.0, hold_ms=18.0)
    c2_snap = exp_decay(norm_active_rms(bp(bone_snap, 1400.0, 7000.0), -20.5), tau_ms=55.0, hold_ms=6.0)
    c2_bark = exp_decay(norm_active_rms(bp(bark_tear, 1800.0, 8400.0), -22.0), tau_ms=68.0, hold_ms=8.0)
    add_layer(buf2, c2_bite, offset_ms=0.0, gain_db=0.8)
    add_layer(buf2, c2_ebs, offset_ms=1.0, gain_db=-2.2)
    add_layer(buf2, c2_sub, offset_ms=0.0, gain_db=0.4)
    add_layer(buf2, c2_slam, offset_ms=2.0, gain_db=-1.0)
    add_layer(buf2, c2_split, offset_ms=14.0, gain_db=0.8)
    add_layer(buf2, c2_crack, offset_ms=22.0, gain_db=-1.8)
    add_layer(buf2, c2_snap, offset_ms=11.0, gain_db=-1.8)
    add_layer(buf2, c2_bark, offset_ms=26.0, gain_db=-2.8)
    cand2 = master_one_shot(buf2, target_dur_s=0.68, ceiling_dbfs=-1.3, fade_out_ms=220.0)

    # =========================================================================
    # CANDIDATE 03: GiantTrunk_SubResonance (百年巨木深沉低鸣型)
    # Massive ancient-trunk deep sub-bass "THOOM" resonance + unmistakable heavy axe-bite onset + forest reflection.
    # =========================================================================
    buf3 = np.zeros(int(1.15 * SR), dtype="float64")
    c3_bite = exp_decay(norm_active_rms(bp(pitch_shift_resample(axe_take1, 0.82), 160.0, 5200.0), -12.0), tau_ms=110.0, hold_ms=16.0)
    c3_ebs = exp_decay(norm_active_rms(bp(pitch_shift_resample(ebs2, 0.78), 110.0, 3200.0), -15.0), tau_ms=110.0, hold_ms=14.0)
    c3_sub_boom = exp_decay(norm_active_rms(bp(treb_boom, 36.0, 125.0), -11.4), tau_ms=205.0, hold_ms=24.0)
    c3_trunk_res = exp_decay(norm_active_rms(bp(pitch_shift_resample(shield_low, 0.84), 95.0, 290.0), -13.2), tau_ms=180.0, hold_ms=20.0)
    c3_land = exp_decay(norm_active_rms(bp(tree_land, 38.0, 160.0), -13.5), tau_ms=155.0, hold_ms=18.0)
    c3_groan = exp_decay(norm_active_rms(bp(pitch_shift_resample(tree_crack, 0.80), 220.0, 2800.0), -17.0), tau_ms=175.0, hold_ms=22.0)
    add_layer(buf3, c3_bite, offset_ms=0.0, gain_db=2.8)
    add_layer(buf3, c3_ebs, offset_ms=1.5, gain_db=0.0)
    add_layer(buf3, c3_sub_boom, offset_ms=0.0, gain_db=1.2)
    add_layer(buf3, c3_trunk_res, offset_ms=3.0, gain_db=-0.6)
    add_layer(buf3, c3_land, offset_ms=1.0, gain_db=-0.8)
    add_layer(buf3, c3_groan, offset_ms=20.0, gain_db=0.0)
    buf3 = add_forest_early_reflections(
        buf3,
        [(22.0, -14.5), (41.0, -16.8), (63.0, -19.0), (88.0, -21.5), (118.0, -24.0)],
        lpf_hz=1750.0,
    )
    cand3 = master_one_shot(buf3, target_dur_s=0.86, ceiling_dbfs=-1.3, fade_out_ms=290.0)

    candidates = [
        (
            "01_DeepOakThud_SolidBite",
            "沉重古木实心闷砸型（紧致厚重低频冲击 + 实心老橡木深楔咬合，干脆不散）",
            cand1,
        ),
        (
            "02_HeavyWedge_TimberSplit",
            "重斧劈裂硬木崩丝型（沉重低音底盘 + 15ms 双阶硬木崩裂撕纤维，打击爽感最强）",
            cand2,
        ),
        (
            "03_GiantTrunk_SubResonance",
            "百年巨木深沉低鸣型（40-125Hz 超深低频轰鸣 + 粗树干木腔共振 + 克制林间早反射，气势最雄浑）",
            cand3,
        ),
    ]

    manifest = {"sample_rate": SR, "bit_depth": 24, "channels": 1, "candidates": []}
    reel_parts = []
    gap_short = np.zeros(int(0.55 * SR), dtype="float64")
    gap_long = np.zeros(int(1.25 * SR), dtype="float64")

    for stem_name, desc, audio in candidates:
        wav_path = OUT_DIR / f"{stem_name}.wav"
        sf.write(str(wav_path), audio, SR, subtype="PCM_24")

        prev3 = make_3hit_preview(audio, interval_s=0.90)
        prev3_path = OUT_DIR / f"PREVIEW_{stem_name}_3Hits.wav"
        sf.write(str(prev3_path), prev3, SR, subtype="PCM_24")

        # 2 hits per candidate in A/B/C comparison reel
        v2 = pitch_shift_resample(audio, 0.97)
        reel_parts.extend([audio, gap_short, v2, gap_long])

        m = metrics(audio)
        sha = hashlib.sha256(wav_path.read_bytes()).hexdigest().upper()
        manifest["candidates"].append(
            {
                "id": stem_name,
                "description": desc,
                "wav": str(wav_path),
                "preview_3hits": str(prev3_path),
                "sha256": sha,
                "metrics": m,
            }
        )
        print(
            f"{stem_name:28s} dur={m['duration_s']:.3f}s onset={m['onset_ms']:.2f}ms "
            f"peak={m['peak_dbfs']:+.1f}dB rms={m['rms_dbfs']:+.1f}dB active={m['active_rms_dbfs']:+.1f}dB "
            f"punch350={m['punch350_dbfs']:+.1f}dB | "
            f"Sub={m['band_pct']['sub_20_90']:4.1f}% Lo={m['band_pct']['lo_90_300']:4.1f}% "
            f"Mid={m['band_pct']['mid_300_2k']:4.1f}% Hi={m['band_pct']['hi_2k_12k']:4.1f}%"
        )

    reel = np.concatenate(reel_parts)
    reel_path = OUT_DIR / "PREVIEW_ABC_Compare.wav"
    sf.write(str(reel_path), reel, SR, subtype="PCM_24")
    manifest["compare_reel"] = str(reel_path)
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    provenance = {
        "batch": "AxeChopAudio_20270102",
        "method": "Deterministic Active-RMS multi-band layering from local licensed UE5 studio audio pools",
        "sources": {k: str(v) for k, v in SOURCES.items()},
        "license_note": "Project-internal licensed Marketplace packs (FreeGameSoundsVol1, EasyBuildingSystem) and FPSGAME authored masters (HarvestTimber, DoorPush, WoodenBuckler, SupportBeamBrute, SiegeEngines).",
    }
    (ROOT / "provenance.json").write_text(json.dumps(provenance, indent=2, ensure_ascii=False), encoding="utf-8")

    # Render QA waveform + log-spectrogram figure
    fig, axes = plt.subplots(3, 2, figsize=(13, 8.5), dpi=130)
    fig.patch.set_facecolor("#10141c")
    for idx, (stem_name, _, audio) in enumerate(candidates):
        t = np.arange(len(audio)) / SR
        ax_w = axes[idx, 0]
        ax_w.set_facecolor("#161b26")
        ax_w.plot(t, audio, color="#5de4c7" if idx == 0 else ("#f6c177" if idx == 1 else "#c4a7e7"), lw=0.7)
        ax_w.set_ylim(-1.05, 1.05)
        ax_w.set_xlim(0, max(0.88, t[-1]))
        ax_w.set_title(f"{stem_name} — Waveform", color="#e6edf3", fontsize=10)
        ax_w.tick_params(colors="#9aa6b8", labelsize=8)
        ax_w.grid(color="#283244", alpha=0.5)

        ax_s = axes[idx, 1]
        ax_s.set_facecolor("#161b26")
        ax_s.specgram(audio, NFFT=1024, Fs=SR, noverlap=768, cmap="inferno", vmin=-95, vmax=-15)
        ax_s.set_yscale("symlog", linthresh=80)
        ax_s.set_ylim(25, 12000)
        ax_s.set_xlim(0, max(0.88, t[-1]))
        ax_s.set_title(f"{stem_name} — Log Spectrogram (25 Hz - 12 kHz)", color="#e6edf3", fontsize=10)
        ax_s.tick_params(colors="#9aa6b8", labelsize=8)
    plt.tight_layout()
    qa_png = OUT_DIR / "QA_Waveforms_And_Spectrograms.png"
    plt.savefig(str(qa_png), facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"Saved QA sheet: {qa_png}")
    print(f"Saved comparison reel: {reel_path}")

    # Build self-contained offline HTML audition page
    def b64_wav16(p: Path) -> str:
        x, sr = sf.read(str(p))
        buf = io.BytesIO()
        sf.write(buf, x, sr, format="WAV", subtype="PCM_16")
        return "data:audio/wav;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

    cards = []
    for idx, c in enumerate(manifest["candidates"], 1):
        m = c["metrics"]
        b = m["band_pct"]
        s_uri = b64_wav16(Path(c["wav"]))
        p3_uri = b64_wav16(Path(c["preview_3hits"]))
        cards.append(
            f'<div class="card">'
            f'<div class="title">方案 {idx} · {c["id"]}</div>'
            f'<div class="desc">{c["description"]}</div>'
            f'<div class="meta">时长 {m["duration_s"]}s · 起音 {m["onset_ms"]}ms · 峰值 {m["peak_dbfs"]} dBFS · '
            f'活跃RMS {m["active_rms_dbfs"]} dBFS · Sub {b["sub_20_90"]}% / Lo {b["lo_90_300"]}% / '
            f'Mid {b["mid_300_2k"]}% / Hi {b["hi_2k_12k"]}%</div>'
            f'<div class="row">'
            f'<div><label>单斧重击</label><audio controls preload="auto" src="{s_uri}"></audio></div>'
            f'<div><label>三连挥砍实感</label><audio controls preload="auto" src="{p3_uri}"></audio></div>'
            f'</div></div>'
        )
    reel_uri = b64_wav16(reel_path)
    html = (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<title>FPSGAME 伐木斧重低音砍木音效 · 三款候选试听</title><style>'
        'body{background:#0d1117;color:#e6edf3;font-family:"Microsoft YaHei",system-ui,sans-serif;max-width:960px;margin:28px auto;padding:0 18px;}'
        'h1{font-size:20px;color:#f0c674;margin-bottom:6px;}'
        '.sub{color:#8b949e;font-size:13px;margin-bottom:18px;}'
        '.reel,.card{background:#161b22;border:1px solid #30363d;border-radius:10px;padding:16px 18px;margin-bottom:14px;}'
        '.reel{border-color:#d29922;}'
        '.title{font-size:16px;font-weight:700;color:#79c0ff;margin-bottom:4px;}'
        '.desc{font-size:13.5px;color:#c9d1d9;margin-bottom:6px;}'
        '.meta{font-size:12px;color:#8b949e;margin-bottom:12px;font-family:Consolas,monospace;}'
        '.row{display:grid;grid-template-columns:1fr 1fr;gap:14px;}'
        'label{display:block;font-size:12px;color:#a5d6ff;margin-bottom:4px;}'
        'audio{width:100%;height:38px;}'
        '</style></head><body>'
        '<h1>FPSGAME 伐木斧砍木重低音音效 · 三款候选试听</h1>'
        '<div class="sub">48 kHz / 24-bit 实录底材分层母带 · 试听后告知偏好方案（1 / 2 / 3 或混搭微调），定稿后再制多变体母带并后台导入 UE5。</div>'
        f'<div class="reel"><div class="title">A / B / C 连续对比条（每款 2 斧，依次播放方案 1 → 方案 2 → 方案 3）</div><audio controls preload="auto" src="{reel_uri}"></audio></div>'
        + "".join(cards)
        + "</body></html>"
    )
    html_path = OUT_DIR / "Audition_AxeChop.html"
    html_path.write_text(html, encoding="utf-8")
    print(f"Saved HTML audition player: {html_path} ({html_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
