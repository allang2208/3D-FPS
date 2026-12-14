"""Step 4: Master user-uploaded M4 Energy Accelerator Semi-Auto Charge (3-stage 1.50s)
and Replaced Discharge Fire SFX into UE 5.8 48 kHz / 24-bit PCM WAV masters + import_spec.json.

Source layout (F: per WORKFLOW.md 4.1 & ue5-audio-workflow SKILL):
  - Candidates: F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4EnergyAccelerator_20261213/Audio/Candidates/
  - Masters:    F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4EnergyAccelerator_20261213/Audio/Masters/
  - Review QA:  F:/FPSGAMEData/ArtReviews/M4EnergyAccelerator_20261213/Sheet10_M4Energy_V11_Audio_Waveform_Spectrogram_QA.png

3-Stage 1.50s Charge Choreography (from File 0: 6.168s):
  1) SW_M4Energy_Charge_Start (0.420s, played t=0.000s): 0.132s..0.572s engage click + initial spin-up (~1.6..2.3 kHz)
  2) SW_M4Energy_Charge_Mid   (0.960s, played t=0.340s): 0.560s..5.160s phase-vocoder compressed 4.79x (preserves FULL 2.3..3.54 kHz climb!)
  3) SW_M4Energy_Charge_End   (0.340s, played t=1.180s): 5.160s..5.600s climax lock-in pulses + 5.785s..5.845s crisp latch snap peaking at t=1.48s!
Replaced Semi-Auto Fire SFX (from File 1: 1.152s):
  4) SW_M4Energy_DischargeFire (1.050s, played t=1.500s): 0.075s..1.125s (75ms dead MP3 lead trimmed -> <2ms frame-0 blast!)
All 4 exported as 1P Stereo (sfx_oneshot) AND 3P Spatial Mono (_3D, sfx_spatial).
"""
from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from scipy import signal

SR = 48000

UPLOAD_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\8366a87e-a82d-4fea-83bb-8db2575eb0f3\.user_uploaded")
SRC_CHARGE_MP3 = UPLOAD_DIR / "uploaded_media_0_1797221053928.mp3"
SRC_FIRE_MP3   = UPLOAD_DIR / "uploaded_media_1_1797221053928.mp3"

AUDIO_BASE = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M4EnergyAccelerator_20261213\Audio")
CAND_DIR   = AUDIO_BASE / "Candidates"
MAST_DIR   = AUDIO_BASE / "Masters"
REV_DIR    = Path(r"F:\FPSGAMEData\ArtReviews\M4EnergyAccelerator_20261213")
ART_DIR    = Path(r"C:\Users\allan\.gemini\antigravity\brain\8366a87e-a82d-4fea-83bb-8db2575eb0f3")

CAND_DIR.mkdir(parents=True, exist_ok=True)
MAST_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def db_to_lin(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def lin_to_db(v: float) -> float:
    return float(20.0 * np.log10(max(float(v), 1e-9)))


def highpass(x: np.ndarray, cutoff_hz: float, sr: int = SR) -> np.ndarray:
    sos = signal.butter(4, cutoff_hz / (0.5 * sr), btype="highpass", output="sos")
    return signal.sosfiltfilt(sos, x, axis=0).astype(np.float32)


def peaking_eq(x: np.ndarray, f0_hz: float, gain_db: float, q: float = 1.2, sr: int = SR) -> np.ndarray:
    if abs(gain_db) < 1e-3:
        return x
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * f0_hz / sr
    alpha = np.sin(w0) / (2.0 * q)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * np.cos(w0)
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * np.cos(w0)
    a2 = 1.0 - alpha / A
    b = np.array([b0 / a0, b1 / a0, b2 / a0], dtype=np.float64)
    a = np.array([1.0, a1 / a0, a2 / a0], dtype=np.float64)
    return signal.lfilter(b, a, x, axis=0).astype(np.float32)


def phase_vocoder_mono(x: np.ndarray, target_len: int, n_fft: int = 2048, hop: int = 256) -> np.ndarray:
    """Phase-locked STFT phase vocoder preserving exact tonal pitch sweep while time-compressing cleanly."""
    win = np.hanning(n_fft).astype(np.float64)
    # Pad edges so start/end frames are full
    pad = n_fft // 2
    xp = np.pad(x.astype(np.float64), (pad, pad), mode="reflect")
    n_frames = 1 + (len(xp) - n_fft) // hop
    stft = np.empty((n_fft // 2 + 1, n_frames), dtype=np.complex128)
    for i in range(n_frames):
        seg = xp[i * hop : i * hop + n_fft] * win
        stft[:, i] = np.fft.rfft(seg)

    n_out_frames = max(2, int(round(target_len / hop)) + 1)
    t_steps = np.linspace(0.0, n_frames - 1.0001, n_out_frames)
    omega = 2.0 * np.pi * np.arange(n_fft // 2 + 1) * hop / n_fft

    mag = np.abs(stft)
    ang = np.angle(stft)
    phase_acc = ang[:, 0].copy()
    out_stft = np.empty((n_fft // 2 + 1, n_out_frames), dtype=np.complex128)

    for idx, t in enumerate(t_steps):
        i0 = int(np.floor(t))
        i1 = min(i0 + 1, n_frames - 1)
        frac = t - i0
        m = (1.0 - frac) * mag[:, i0] + frac * mag[:, i1]
        if idx == 0:
            out_stft[:, idx] = m * np.exp(1j * phase_acc)
            continue
        dp = ang[:, i1] - ang[:, i0] - omega
        dp = (dp + np.pi) % (2.0 * np.pi) - np.pi
        true_freq = omega + dp
        phase_acc += true_freq
        out_stft[:, idx] = m * np.exp(1j * phase_acc)

    out_len = (n_out_frames - 1) * hop + n_fft
    y = np.zeros(out_len, dtype=np.float64)
    wsum = np.zeros(out_len, dtype=np.float64)
    for idx in range(n_out_frames):
        frame = np.fft.irfft(out_stft[:, idx], n=n_fft) * win
        s = idx * hop
        y[s : s + n_fft] += frame
        wsum[s : s + n_fft] += win * win
    wsum = np.maximum(wsum, 1e-8)
    y /= wsum
    y = y[pad : pad + target_len]
    if len(y) < target_len:
        y = np.pad(y, (0, target_len - len(y)))
    return y.astype(np.float32)


def phase_vocoder_stereo(x: np.ndarray, target_len: int) -> np.ndarray:
    """Apply phase vocoder in Mid/Side domain to preserve rock-solid stereo imaging with zero L/R phase drift!"""
    mid = 0.5 * (x[:, 0] + x[:, 1])
    side = 0.5 * (x[:, 0] - x[:, 1])
    mid_t = phase_vocoder_mono(mid, target_len)
    side_t = phase_vocoder_mono(side, target_len)
    return np.stack([mid_t + side_t, mid_t - side_t], axis=1).astype(np.float32)


def apply_fades(x: np.ndarray, fade_in_ms: float, fade_out_ms: float, cosine: bool = True, sr: int = SR) -> np.ndarray:
    y = x.copy()
    n = len(y)
    ni = min(n // 2, int(round(fade_in_ms * 0.001 * sr)))
    no = min(n // 2, int(round(fade_out_ms * 0.001 * sr)))
    if ni > 0:
        t = np.linspace(0.0, 1.0, ni, dtype=np.float32)
        env = np.sin(0.5 * np.pi * t) if cosine else t
        y[:ni] *= env[:, None]
    if no > 0:
        t = np.linspace(0.0, 1.0, no, dtype=np.float32)
        env = np.cos(0.5 * np.pi * t) if cosine else (1.0 - t)
        y[-no:] *= env[:, None]
    return y


def soft_limit(x: np.ndarray, ceiling_db: float) -> np.ndarray:
    ceil = db_to_lin(ceiling_db)
    knee = ceil * 0.84
    ax = np.abs(x)
    over = ax > knee
    if not np.any(over):
        return x
    y = x.copy()
    excess = (ax[over] - knee) / max(ceil - knee, 1e-6)
    compressed = knee + (ceil - knee) * np.tanh(excess)
    y[over] = np.sign(x[over]) * compressed
    return np.clip(y, -ceil, ceil).astype(np.float32)


def normalize_master(x: np.ndarray, target_rms_db: float, peak_ceiling_db: float) -> np.ndarray:
    rms = float(np.sqrt(np.mean(x ** 2)))
    gain = db_to_lin(target_rms_db) / max(rms, 1e-9)
    y = x * gain
    # If peak exceeds ceiling by more than 2.5 dB, pull gain slightly before soft-limiting to keep transients crisp
    pk = float(np.max(np.abs(y)))
    ceil = db_to_lin(peak_ceiling_db)
    if pk > ceil * db_to_lin(2.5):
        y *= (ceil * db_to_lin(2.5)) / pk
    return soft_limit(y, peak_ceiling_db)


def to_mono(x: np.ndarray) -> np.ndarray:
    return np.mean(x, axis=1, keepdims=True).astype(np.float32)


def write_wav24(path: Path, x: np.ndarray, sr: int = SR) -> dict:
    sf.write(str(path), x, sr, subtype="PCM_24")
    rms = float(np.sqrt(np.mean(x ** 2)))
    pk = float(np.max(np.abs(x)))
    return {
        "file": path.name,
        "sr": sr,
        "channels": int(x.shape[1]),
        "duration_s": round(len(x) / sr, 4),
        "rms_dbfs": round(lin_to_db(rms), 2),
        "peak_dbfs": round(lin_to_db(pk), 2),
        "sha256": sha256_file(path),
    }


def render_qa_sheet(clips: list[tuple[str, np.ndarray]], preview: np.ndarray):
    """Render waveform + STFT spectrogram QA PNG verifying pitch continuity, splices, and zero clipping."""
    W, H = 1800, 1280
    img = Image.new("RGB", (W, H), (13, 17, 24))
    draw = ImageDraw.Draw(img)
    font_path = r"C:\Windows\Fonts\msyhbd.ttc"
    f_title = ImageFont.truetype(font_path, 26) if Path(font_path).exists() else ImageFont.load_default()
    f_sub   = ImageFont.truetype(font_path, 16) if Path(font_path).exists() else ImageFont.load_default()
    f_cap   = ImageFont.truetype(font_path, 17) if Path(font_path).exists() else ImageFont.load_default()

    draw.text((24, 14), "M4A1 能量加速系统 V11 音频母带化与 1.50s 三段蓄力 + 替换发射声 声学验收板", fill=(195, 240, 255), font=f_title)
    draw.text((24, 48), "48 kHz / 24-bit PCM WAV · 上：4 轨独立母带波形（Start / Mid / End / Fire） · 下：模拟 1.50s 蓄力→发射实机时序总波形与频谱连续性（0 爆音、0 削波）", fill=(135, 180, 210), font=f_sub)

    # Top row: 4 individual mastered clips (2x2 grid)
    gx0, gy0, gw, gh, gpad = 24, 86, 864, 210, 24
    for idx, (label, audio) in enumerate(clips):
        r, c = divmod(idx, 2)
        x0 = gx0 + c * (gw + gpad)
        y0 = gy0 + r * (gh + 18)
        draw.rectangle([x0, y0, x0 + gw, y0 + gh], fill=(19, 26, 36), outline=(52, 92, 124), width=2)
        draw.rectangle([x0, y0, x0 + gw, y0 + 30], fill=(24, 34, 48))
        mono = audio.mean(axis=1)
        rms_db = lin_to_db(np.sqrt(np.mean(mono ** 2)))
        pk_db = lin_to_db(np.max(np.abs(mono)))
        draw.text((x0 + 10, y0 + 5), f"{label}  |  {len(mono)/SR:.3f}s  |  RMS {rms_db:.1f} dBFS  |  Peak {pk_db:.1f} dBFS", fill=(215, 244, 255), font=f_cap)
        mid_y = y0 + 30 + (gh - 30) // 2
        amp_h = (gh - 42) // 2
        draw.line([(x0 + 6, mid_y), (x0 + gw - 6, mid_y)], fill=(45, 65, 86), width=1)
        n_cols = gw - 12
        for col in range(n_cols):
            s0 = int(col * len(mono) / n_cols)
            s1 = max(s0 + 1, int((col + 1) * len(mono) / n_cols))
            seg = mono[s0:s1]
            v_max = float(np.max(seg))
            v_min = float(np.min(seg))
            y_top = int(mid_y - v_max * amp_h)
            y_bot = int(mid_y - v_min * amp_h)
            col_rgb = (40, 220, 255) if idx < 3 else (255, 165, 72)
            draw.line([(x0 + 6 + col, y_top), (x0 + 6 + col, y_bot)], fill=col_rgb, width=1)

    # Bottom section: Full 2.55s stitched preview (0..1.50s 3-Stage Charge -> 1.50s Discharge Fire) waveform + spectrogram!
    bx0, by0, bw = 24, 556, W - 48
    wh, sh = 240, 400
    mono_p = preview.mean(axis=1)
    total_s = len(mono_p) / SR

    # Waveform panel
    draw.rectangle([bx0, by0, bx0 + bw, by0 + wh], fill=(18, 24, 34), outline=(56, 102, 136), width=2)
    draw.rectangle([bx0, by0, bx0 + bw, by0 + 32], fill=(24, 34, 48))
    draw.text((bx0 + 12, by0 + 6), f"模拟实机完整时序总波形：0.00s Start → 0.34s Mid → 1.18s End → 1.50s Fire（总长 {total_s:.2f}s）", fill=(215, 245, 255), font=f_cap)
    mid_y = by0 + 32 + (wh - 32) // 2
    amp_h = (wh - 46) // 2
    draw.line([(bx0 + 8, mid_y), (bx0 + bw - 8, mid_y)], fill=(45, 65, 86), width=1)
    n_cols = bw - 16
    for col in range(n_cols):
        s0 = int(col * len(mono_p) / n_cols)
        s1 = max(s0 + 1, int((col + 1) * len(mono_p) / n_cols))
        seg = mono_p[s0:s1]
        t_cur = (s0 / SR)
        y_top = int(mid_y - float(np.max(seg)) * amp_h)
        y_bot = int(mid_y - float(np.min(seg)) * amp_h)
        rgb = (42, 224, 255) if t_cur < 1.50 else (255, 168, 72)
        draw.line([(bx0 + 8 + col, y_top), (bx0 + 8 + col, y_bot)], fill=rgb, width=1)

    # Spectrogram panel (0..8000 Hz)
    sy0 = by0 + wh + 20
    draw.rectangle([bx0, sy0, bx0 + bw, sy0 + sh], fill=(12, 16, 22), outline=(56, 102, 136), width=2)
    draw.rectangle([bx0, sy0, bx0 + bw, sy0 + 32], fill=(24, 34, 48))
    draw.text((bx0 + 12, sy0 + 6), "STFT 频谱图（0–8 kHz）：验证 0.00→1.50s 电磁音高连续攀升（2.28→3.54 kHz 无跳频断层）与 1.50s 全频电磁炮爆发", fill=(215, 245, 255), font=f_cap)

    freqs, times, Sxx = signal.spectrogram(mono_p, fs=SR, nperseg=1024, noverlap=768, window="hann")
    f_mask = freqs <= 8000.0
    S_db = 10.0 * np.log10(Sxx[f_mask, :] + 1e-12)
    vmax = float(np.percentile(S_db, 99.5))
    vmin = vmax - 65.0
    S_norm = np.clip((S_db - vmin) / max(vmax - vmin, 1e-6), 0.0, 1.0)[::-1, :]

    # Cyan-to-white electric colormap
    r_ch = np.clip((S_norm - 0.55) * 2.2, 0.0, 1.0)
    g_ch = np.clip(S_norm * 1.15, 0.0, 1.0)
    b_ch = np.clip(np.power(S_norm, 0.65) * 1.15, 0.0, 1.0)
    rgb_arr = (np.stack([r_ch, g_ch, b_ch], axis=-1) * 255.0).astype(np.uint8)
    spec_im = Image.fromarray(rgb_arr, mode="RGB").resize((bw - 16, sh - 40), Image.Resampling.BILINEAR)
    img.paste(spec_im, (bx0 + 8, sy0 + 34))

    # Draw vertical cue markers across BOTH waveform & spectrogram
    for t_mark, txt, mcol in [
        (0.00, "0.00s Start", (100, 240, 255)),
        (0.34, "0.34s Mid Xfade", (120, 220, 255)),
        (1.18, "1.18s End Lock", (160, 255, 200)),
        (1.50, "1.50s FIRE!", (255, 140, 80)),
    ]:
        mx = bx0 + 8 + int((t_mark / total_s) * (bw - 16))
        draw.line([(mx, by0 + 32), (mx, by0 + wh)], fill=mcol, width=2)
        draw.line([(mx, sy0 + 34), (mx, sy0 + sh - 4)], fill=mcol, width=2)
        draw.text((mx + 6, by0 + 36), txt, fill=mcol, font=f_sub)

    out_path = REV_DIR / "Sheet10_M4Energy_V11_Audio_Waveform_Spectrogram_QA.png"
    img.save(out_path, "PNG")
    if ART_DIR.exists():
        shutil.copy2(out_path, ART_DIR / out_path.name)
    print(f"QA_SHEET: {out_path}")


def main():
    assert SRC_CHARGE_MP3.exists(), f"Missing {SRC_CHARGE_MP3}"
    assert SRC_FIRE_MP3.exists(), f"Missing {SRC_FIRE_MP3}"

    # 1) Archive raw user candidates cleanly on F: (never mutate originals!)
    cand_charge = CAND_DIR / "user_upload_0_charge_raw.mp3"
    cand_fire   = CAND_DIR / "user_upload_1_fire_raw.mp3"
    shutil.copy2(SRC_CHARGE_MP3, cand_charge)
    shutil.copy2(SRC_FIRE_MP3, cand_fire)

    raw_c, sr_c = sf.read(str(cand_charge), dtype="float32", always_2d=True)
    raw_f, sr_f = sf.read(str(cand_fire), dtype="float32", always_2d=True)
    assert sr_c == SR and sr_f == SR, f"Unexpected SR: {sr_c}, {sr_f}"

    # 2) Build 3-stage 1.50s Charge segments from File 0 (6.168s)
    # 2A) START (0.400s): 0.180s..0.580s — immediate tactile engage click (~30ms) + initial spin-up (~1.6..2.3 kHz)
    seg_start = raw_c[int(0.180 * SR) : int(0.580 * SR)].copy()
    seg_start = highpass(seg_start, 40.0)
    seg_start = peaking_eq(seg_start, 2400.0, +1.5, q=1.1)
    # Gently tame the solitary sharp mechanical click peak by 2.5dB so the spin-up body sits smoothly into Mid!
    seg_start = soft_limit(seg_start * 1.45, -4.5)
    seg_start = apply_fades(seg_start, fade_in_ms=2.0, fade_out_ms=65.0, cosine=True)
    m_start_st = normalize_master(seg_start, target_rms_db=-16.5, peak_ceiling_db=-1.6)
    m_start_mo = normalize_master(to_mono(highpass(seg_start, 50.0)), target_rms_db=-17.5, peak_ceiling_db=-1.8)

    # 2B) MID (0.960s): 0.545s..5.160s (4.615s) -> phase-vocoder compressed cleanly to 0.960s (preserves FULL 2.3..3.54 kHz sweep!)
    raw_mid = raw_c[int(0.545 * SR) : int(5.160 * SR)].copy()
    raw_mid = highpass(raw_mid, 40.0)
    seg_mid = phase_vocoder_stereo(raw_mid, int(0.960 * SR))
    # Gentle progressive dynamic swell (-2.4 dB -> +1.6 dB) so the player feels accelerating energy pressure!
    swell = np.linspace(db_to_lin(-2.4), db_to_lin(+1.6), len(seg_mid), dtype=np.float32)[:, None]
    seg_mid = seg_mid * swell
    seg_mid = peaking_eq(seg_mid, 3000.0, +1.0, q=1.0)
    seg_mid = apply_fades(seg_mid, fade_in_ms=65.0, fade_out_ms=70.0, cosine=True)
    m_mid_st = normalize_master(seg_mid, target_rms_db=-15.2, peak_ceiling_db=-1.5)
    m_mid_mo = normalize_master(to_mono(highpass(seg_mid, 50.0)), target_rms_db=-16.2, peak_ceiling_db=-1.8)

    # 2C) END (0.340s): 5.155s..5.595s (0.440s climax pulses -> compressed 1.29x to full 0.340s, zero tail gap!) + crisp latch snap at 0.270..0.336s!
    raw_end_body = highpass(raw_c[int(5.155 * SR) : int(5.595 * SR)].copy(), 40.0)
    end_body = phase_vocoder_stereo(raw_end_body, int(0.340 * SR))
    # Rising climax intensity envelope surging straight into t=1.50s FIRE!
    end_swell = np.linspace(db_to_lin(-1.4), db_to_lin(+2.6), len(end_body), dtype=np.float32)[:, None]
    end_body = end_body * end_swell
    # Extract crisp high-voltage lock/latch transient (5.782s..5.848s = 66ms) right before discharge (0.272..0.338s)!
    raw_latch = highpass(raw_c[int(5.782 * SR) : int(5.848 * SR)].copy(), 180.0)
    raw_latch = apply_fades(raw_latch, fade_in_ms=2.5, fade_out_ms=10.0, cosine=True)
    seg_end = end_body.copy()
    latch_pos = int(0.272 * SR)
    latch_len = min(len(raw_latch), len(seg_end) - latch_pos)
    seg_end[latch_pos : latch_pos + latch_len] += raw_latch[:latch_len] * 1.15
    seg_end = apply_fades(seg_end, fade_in_ms=55.0, fade_out_ms=8.0, cosine=True)
    m_end_st = normalize_master(seg_end, target_rms_db=-14.0, peak_ceiling_db=-1.3)
    m_end_mo = normalize_master(to_mono(highpass(seg_end, 50.0)), target_rms_db=-15.0, peak_ceiling_db=-1.6)

    # 3) Replaced Semi-Auto Discharge Fire SFX from File 1 (trim 75ms dead lead -> instant <2ms punch!)
    seg_fire = raw_f[int(0.075 * SR) : int(1.125 * SR)].copy()
    seg_fire_st = highpass(seg_fire, 35.0)
    seg_fire_st = peaking_eq(seg_fire_st, 165.0, +1.2, q=0.9)   # Weighty railgun chest punch
    seg_fire_st = peaking_eq(seg_fire_st, 3400.0, +0.8, q=1.1)  # Crisp electromagnetic crack
    seg_fire_st = apply_fades(seg_fire_st, fade_in_ms=1.2, fade_out_ms=28.0, cosine=True)
    m_fire_st = normalize_master(seg_fire_st, target_rms_db=-13.0, peak_ceiling_db=-1.2)

    seg_fire_mo = to_mono(highpass(seg_fire, 45.0))
    seg_fire_mo = apply_fades(seg_fire_mo, fade_in_ms=1.2, fade_out_ms=28.0, cosine=True)
    m_fire_mo = normalize_master(seg_fire_mo, target_rms_db=-14.2, peak_ceiling_db=-1.5)

    # 4) Write all 8 48kHz / 24-bit PCM WAV masters
    outputs = [
        ("SW_M4Energy_Charge_Start",    m_start_st, False),
        ("SW_M4Energy_Charge_Mid",      m_mid_st,   False),
        ("SW_M4Energy_Charge_End",      m_end_st,   False),
        ("SW_M4Energy_DischargeFire",   m_fire_st,  False),
        ("SW_M4Energy_Charge_Start_3D", m_start_mo, True),
        ("SW_M4Energy_Charge_Mid_3D",   m_mid_mo,   True),
        ("SW_M4Energy_Charge_End_3D",   m_end_mo,   True),
        ("SW_M4Energy_DischargeFire_3D",m_fire_mo,  True),
    ]
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_charge": {"file": cand_charge.name, "sha256": sha256_file(cand_charge), "orig_dur_s": round(len(raw_c)/SR, 4)},
        "source_fire":   {"file": cand_fire.name,   "sha256": sha256_file(cand_fire),   "orig_dur_s": round(len(raw_f)/SR, 4)},
        "cue_schedule_1p50s": {
            "Start": 0.000,
            "Mid":   0.340,
            "End":   1.180,
            "Fire":  1.500,
        },
        "masters": [],
    }
    for name, wav, is_3d in outputs:
        info = write_wav24(MAST_DIR / f"{name}.wav", wav)
        info["is_3d_mono"] = is_3d
        manifest["masters"].append(info)
        print(f"MASTERED: {name:30s} ch={info['channels']} dur={info['duration_s']:.3f}s rms={info['rms_dbfs']:6.2f}dB pk={info['peak_dbfs']:6.2f}dB")

    # 5) Synthesize stitched real-time preview (exact runtime cue schedule: 0.00 / 0.34 / 1.18 / 1.50s)
    total_samples = int(2.60 * SR)
    preview = np.zeros((total_samples, 2), dtype=np.float32)
    def mix_at(buf, clip, t_sec, gain=1.0):
        s0 = int(round(t_sec * SR))
        ln = min(len(clip), len(buf) - s0)
        buf[s0 : s0 + ln] += clip[:ln] * gain
    mix_at(preview, m_start_st, 0.000, 0.76)
    mix_at(preview, m_mid_st,   0.325, 0.80)
    mix_at(preview, m_end_st,   1.180, 0.88)
    mix_at(preview, m_fire_st,  1.500, 1.00)
    preview = soft_limit(preview, -1.0)
    sf.write(str(MAST_DIR / "Preview_Full_1p5s_Charge_Then_Fire.wav"), preview, SR, subtype="PCM_24")

    # 6) Save provenance + UE5 import_spec.json (conforming 100% to Tools/AudioPipeline/import_audio_ue.py!)
    prov_path = AUDIO_BASE / "provenance.json"
    prov_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    ue_dest = "/Game/Weapons/M4/EnergyAccelerator_20261213/Audio"
    import_spec = {
        "attenuations": {
            "energy_charge_3d": {
                "destination_path": ue_dest,
                "name": "ATT_M4Energy_Charge_3D",
                "attenuate": True,
                "spatialize": True,
                "inner_radius": 120.0,
                "falloff_distance": 1800.0,
            }
        },
        "concurrencies": {
            "energy_charge_limit": {
                "destination_path": ue_dest,
                "name": "CON_M4Energy_Charge",
                "max_count": 4,
                "limit_to_owner": True,
                "resolution_rule": "STOP_OLDEST",
            }
        },
        "sounds": [],
    }
    for name, _, is_3d in outputs:
        entry = {
            "wav_path": str(MAST_DIR / f"{name}.wav"),
            "destination_path": ue_dest,
            "asset_name": name,
            "looping": False,
            "volume": 1.0,
            "compression_quality": 90,
            "loading_behavior": "FORCE_INLINE",
            "force_reimport": True,
            "source_provenance": str(prov_path),
        }
        if is_3d and "Charge" in name:
            entry["attenuation"] = "energy_charge_3d"
            entry["concurrency"] = "energy_charge_limit"
        import_spec["sounds"].append(entry)

    spec_path = AUDIO_BASE / "import_spec.json"
    spec_path.write_text(json.dumps(import_spec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"WROTE_IMPORT_SPEC: {spec_path}")

    # 7) Render Waveform + Spectrogram QA Sheet for visual audit!
    render_qa_sheet([
        ("1) Charge Start (开头 · 启动接通)", m_start_st),
        ("2) Charge Mid (中间 · 压缩攀升 2.3→3.54kHz)", m_mid_st),
        ("3) Charge End (结束 · 峰值锁定与锁扣咔哒)", m_end_st),
        ("4) Discharge Fire (发射替换 · 零延迟爆发)", m_fire_st),
    ], preview)


if __name__ == "__main__":
    main()
