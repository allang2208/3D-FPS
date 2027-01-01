#!/usr/bin/env python3
"""
V3 Celebratory Ascending Percussion Fill ("从低音到高音持续敲击 · 1.15–1.55s 任务完成庆祝")
Audition Generator for FPSGAME.

Captures the user's exact design intent:
  - Continuous rapid percussion phrase (6–10 connected hits, NOT just 2 beats)
  - Musical low-to-high ascending pitch trajectory (major / pentatonic triumphant climb)
  - Dynamic crescendo momentum culminating in a crisp celebratory snare/rimshot +
    tasteful acoustic bronze splash/chime finish
  - Duration strictly 1.15–1.55 s (crisp, uplifting, zero gloom)
  - 48 kHz / 24-bit PCM Stereo, -1.4 dBFS peak, < 1 ms onset, 0 clipped samples.
"""

import json
import math
import shutil
import wave
from pathlib import Path
import numpy as np
from scipy import signal

SR = 48000

# Tuned concert/marching tom-snare modal ratios (clear musical pitch + authentic drumhead bite)
TUNED_DRUM_MODES = [
    (1.000, 1.00, 1.00),  # (0,1) clear pitched fundamental
    (1.500, 0.56, 0.72),  # tuned shell-coupled fifth overtone (gives clear musical lift!)
    (1.985, 0.34, 0.54),  # upper octave body
    (2.310, 0.22, 0.42),  # circular membrane skin character
    (2.920, 0.14, 0.32),  # crisp skin ring
    (3.540, 0.08, 0.24),  # attack definition
]


def bandpass(x: np.ndarray, lo: float, hi: float, order: int = 2) -> np.ndarray:
    nyq = SR * 0.5
    b, a = signal.butter(order, [max(30.0, lo) / nyq, min(nyq * 0.96, hi) / nyq], btype="band")
    return signal.lfilter(b, a, x)


def highpass(x: np.ndarray, cutoff: float, order: int = 2) -> np.ndarray:
    b, a = signal.butter(order, cutoff / (SR * 0.5), btype="high")
    return signal.lfilter(b, a, x)


def lowpass(x: np.ndarray, cutoff: float, order: int = 2) -> np.ndarray:
    b, a = signal.butter(order, min(cutoff, SR * 0.47) / (SR * 0.5), btype="low")
    return signal.lfilter(b, a, x)


def resonant_peak(x: np.ndarray, freq: float, q: float) -> np.ndarray:
    w0 = 2.0 * math.pi * freq / SR
    alpha = math.sin(w0) / (2.0 * max(0.5, q))
    b = np.array([alpha, 0.0, -alpha], dtype=np.float64)
    a = np.array([1.0 + alpha, -2.0 * math.cos(w0), 1.0 - alpha], dtype=np.float64)
    return signal.lfilter(b, a, x)


def active_rms(x: np.ndarray, window_s: float = 0.050) -> float:
    n = min(len(x), max(1, int(round(window_s * SR))))
    return float(np.sqrt(np.mean(x[:n] ** 2))) + 1e-12


def norm_layer(x: np.ndarray, window_s: float = 0.050) -> np.ndarray:
    return x / active_rms(x, window_s)


def synth_pitched_drum(
    f0: float,
    duration_s: float,
    head_decay_s: float,
    snare_amount: float,
    snare_decay_s: float,
    rim_amount: float,
    stick_amount: float,
    rng: np.random.Generator,
) -> np.ndarray:
    """Synthesize a crisp, musically pitched marching tenor / snare drum strike."""
    n = int(round(duration_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    onset = np.minimum(1.0, t / 0.0003)

    # Tight fast tension pop (9 ms) into clean pitched fundamental
    pitch_drop = 0.34
    drop_tau = 0.009
    phase_base = 2.0 * math.pi * f0 * (
        t + pitch_drop * drop_tau * (1.0 - np.exp(-t / drop_tau))
    )

    body = np.zeros(n, dtype=np.float64)
    for idx, (ratio, amp, dscale) in enumerate(TUNED_DRUM_MODES):
        tau = max(0.012, head_decay_s * dscale)
        jitter = 1.0 + rng.uniform(-0.003, 0.003) if idx > 1 else 1.0
        ph = phase_base * ratio * jitter + (0.0 if idx == 0 else rng.uniform(0, 1.5))
        body += amp * np.exp(-t / tau) * np.sin(ph)

    # Warm woody/maple shell resonance
    sh_f = f0 * 1.82
    shell = (
        np.sin(2.0 * math.pi * sh_f * t)
        + 0.50 * np.sin(2.0 * math.pi * (sh_f * 1.48) * t + 0.6)
    ) * np.exp(-t / max(0.020, head_decay_s * 0.55))
    body = highpass(body + 0.24 * shell, max(75.0, f0 * 0.62), order=2)

    # Crisp hickory drumstick impact transient
    stick_n = bandpass(rng.standard_normal(n), 1100.0, 4800.0, order=2)
    stick_w = (
        np.sin(2.0 * math.pi * (f0 * 5.2 + 450.0) * t)
        + 0.60 * np.sin(2.0 * math.pi * (f0 * 7.8 + 700.0) * t + 0.8)
    ) * np.exp(-t / 0.0045)
    stick = stick_n * np.exp(-t / 0.0038) + 0.55 * stick_w

    sig = 1.05 * norm_layer(body, 0.055) + stick_amount * norm_layer(stick, 0.010)

    # Optional crisp steel snare-wire bed (scales up as hits climb into snare!)
    if snare_amount > 0.01:
        raw = rng.standard_normal(n)
        chatter = np.where(rng.random(n) < 0.06, rng.standard_normal(n) * 3.0, 0.0)
        exc = raw * 0.65 + chatter * 0.55
        t_w = np.maximum(0.0, t - 0.001)
        w_env = np.minimum(1.0, t_w / 0.0018) * (
            0.70 * np.exp(-t_w / max(0.014, snare_decay_s * 0.36))
            + 0.35 * np.exp(-t_w / max(0.028, snare_decay_s))
        )
        w_mid = bandpass(exc, 800.0, 2400.0, order=2)
        w_hi = bandpass(exc, 2200.0, 5800.0, order=2)
        w_res = 0.45 * resonant_peak(exc, 1650.0, 5.5) + 0.35 * resonant_peak(exc, 3150.0, 6.5)
        wires = lowpass((1.25 * w_mid + 0.72 * w_hi + 0.40 * w_res) * w_env, 7200.0, order=2)
        sig += snare_amount * norm_layer(wires, 0.045)

    # Optional crisp rimshot hoop ping on accented climax hit
    if rim_amount > 0.01:
        rf = f0 * 3.6
        rim = (
            np.sin(2.0 * math.pi * rf * t)
            + 0.62 * np.sin(2.0 * math.pi * (rf * 1.52) * t + 0.5)
            + 0.35 * np.sin(2.0 * math.pi * (rf * 2.18) * t + 1.2)
        ) * np.exp(-t / 0.024)
        sig += rim_amount * norm_layer(rim, 0.018)

    sig *= onset
    sig = np.tanh(sig * 0.85) / math.tanh(0.85)
    return sig


def synth_bronze_splash_and_chime(
    root_hz: float,
    duration_s: float,
    splash_gain: float,
    chime_gain: float,
    rng: np.random.Generator,
) -> tuple[np.ndarray, np.ndarray]:
    """Tasteful celebratory orchestral splash cymbal + warm subtle bronze victory overtone."""
    n = int(round(duration_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    onset = np.minimum(1.0, t / 0.0025)

    splash_l = np.zeros(n, dtype=np.float64)
    splash_r = np.zeros(n, dtype=np.float64)
    if splash_gain > 0.01:
        # Realistic bronze splash cymbal: 16 inharmonic metallic disc modes + shaped shimmer
        raw_l = rng.standard_normal(n)
        raw_r = rng.standard_normal(n)
        shimmer_l = bandpass(raw_l, 2600.0, 9200.0, order=2)
        shimmer_r = bandpass(raw_r, 2600.0, 9200.0, order=2)
        sh_env = onset * (0.65 * np.exp(-t / 0.075) + 0.45 * np.exp(-t / 0.240))
        modes_l = np.zeros(n, dtype=np.float64)
        modes_r = np.zeros(n, dtype=np.float64)
        # Inharmonic bronze cymbal cluster (2.4–7.8 kHz)
        cym_ratios = [1.0, 1.19, 1.37, 1.58, 1.81, 2.09, 2.34, 2.67, 2.98, 3.31]
        base_cym = 2150.0
        for r in cym_ratios:
            fl = base_cym * r * (1.0 + rng.uniform(-0.006, 0.006))
            fr = base_cym * r * (1.0 + rng.uniform(-0.006, 0.006))
            env_m = np.exp(-t / rng.uniform(0.11, 0.26))
            modes_l += np.sin(2.0 * math.pi * fl * t + rng.uniform(0, 6.28)) * env_m
            modes_r += np.sin(2.0 * math.pi * fr * t + rng.uniform(0, 6.28)) * env_m
        s_l = lowpass(shimmer_l * sh_env * 0.85 + modes_l * 0.14 * onset, 9600.0, order=2)
        s_r = lowpass(shimmer_r * sh_env * 0.85 + modes_r * 0.14 * onset, 9600.0, order=2)
        splash_l = splash_gain * norm_layer(s_l, 0.08)
        splash_r = splash_gain * norm_layer(s_r, 0.08)

    chime_l = np.zeros(n, dtype=np.float64)
    chime_r = np.zeros(n, dtype=np.float64)
    if chime_gain > 0.01:
        # Subtle victorious warm bronze major-fifth bell harmonic (clean, never arcade-y!)
        # Uses root*2 (octave) and root*3 (octave+fifth) with gentle organic detuning
        f1 = root_hz * 2.0
        f2 = root_hz * 3.0
        f3 = root_hz * 4.0
        env1 = onset * np.exp(-t / 0.28)
        env2 = onset * np.exp(-t / 0.21)
        env3 = onset * np.exp(-t / 0.14)
        c_l = (
            1.00 * np.sin(2.0 * math.pi * (f1 * 0.999) * t) * env1
            + 0.52 * np.sin(2.0 * math.pi * (f2 * 1.001) * t + 0.4) * env2
            + 0.22 * np.sin(2.0 * math.pi * f3 * t + 1.1) * env3
        )
        c_r = (
            1.00 * np.sin(2.0 * math.pi * (f1 * 1.001) * t + 0.15) * env1
            + 0.52 * np.sin(2.0 * math.pi * (f2 * 0.999) * t + 0.8) * env2
            + 0.22 * np.sin(2.0 * math.pi * (f3 * 1.0015) * t + 1.5) * env3
        )
        chime_l = chime_gain * norm_layer(c_l, 0.08)
        chime_r = chime_gain * norm_layer(c_r, 0.08)

    return splash_l + chime_l, splash_r + chime_r


def make_hall_ir(rt60_s: float, bright_hz: float, seed: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    ir_len = int(round(max(0.20, rt60_s * 1.15) * SR))
    ir_l = np.zeros(ir_len, dtype=np.float64)
    ir_r = np.zeros(ir_len, dtype=np.float64)

    early_l = [(0.0065, 0.32), (0.0130, -0.25), (0.0205, 0.18), (0.0295, -0.14), (0.0410, 0.10)]
    early_r = [(0.0078, -0.30), (0.0148, 0.26), (0.0230, -0.17), (0.0325, 0.13), (0.0445, -0.09)]
    for d_s, g in early_l:
        idx = int(round(d_s * SR))
        if idx < ir_len:
            ir_l[idx] += g
    for d_s, g in early_r:
        idx = int(round(d_s * SR))
        if idx < ir_len:
            ir_r[idx] += g

    t = np.arange(ir_len, dtype=np.float64) / SR
    decay = np.exp(-6.907755 * t / max(0.08, rt60_s))
    late_start = int(round(0.018 * SR))
    step = 26
    for pos in range(late_start, ir_len - step, step):
        p_l = pos + int(rng.integers(0, step))
        p_r = pos + int(rng.integers(0, step))
        ir_l[p_l] += rng.choice([-1.0, 1.0]) * 0.18 * decay[p_l]
        ir_r[p_r] += rng.choice([-1.0, 1.0]) * 0.18 * decay[p_r]

    ir_l = lowpass(highpass(ir_l, 150.0, 2), bright_hz, 2)
    ir_r = lowpass(highpass(ir_r, 150.0, 2), bright_hz, 2)
    norm = math.sqrt(np.sum(ir_l ** 2 + ir_r ** 2) * 0.5) + 1e-9
    return ir_l / norm, ir_r / norm


def compose_ascending_fill(cfg: dict) -> np.ndarray:
    rng = np.random.default_rng(cfg["seed"])
    total_s = cfg["total_s"]
    n_total = int(round(total_s * SR))
    dry_l = np.zeros(n_total, dtype=np.float64)
    dry_r = np.zeros(n_total, dtype=np.float64)

    def pan_gains(pan: float) -> tuple[float, float]:
        ang = (pan + 1.0) * 0.25 * math.pi
        return math.cos(ang), math.sin(ang)

    hits = cfg["hits"]
    for idx, h in enumerate(hits):
        t_s, f0, vel, head_dec, snare_amt, snare_dec, rim_amt, pan = h
        off = int(round(t_s * SR))
        if off >= n_total:
            continue
        rem_s = max(0.12, (n_total - off) / SR)
        sig = synth_pitched_drum(
            f0=f0,
            duration_s=rem_s,
            head_decay_s=head_dec,
            snare_amount=snare_amt,
            snare_decay_s=snare_dec,
            rim_amount=rim_amt,
            stick_amount=cfg["stick_amount"],
            rng=rng,
        ) * vel
        gl, gr = pan_gains(pan)
        n_copy = min(n_total - off, len(sig))
        dry_l[off : off + n_copy] += sig[:n_copy] * gl
        dry_r[off : off + n_copy] += sig[:n_copy] * gr

    # Add tasteful celebratory splash/bronze finish right on the final climax beat
    climax_t = hits[-1][0]
    climax_f0 = hits[-1][1]
    off_c = int(round(climax_t * SR))
    if off_c < n_total and (cfg["splash_gain"] > 0.01 or cfg["chime_gain"] > 0.01):
        rem_c = max(0.20, (n_total - off_c) / SR)
        cl, cr = synth_bronze_splash_and_chime(
            root_hz=climax_f0,
            duration_s=rem_c,
            splash_gain=cfg["splash_gain"],
            chime_gain=cfg["chime_gain"],
            rng=rng,
        )
        nc = min(n_total - off_c, len(cl))
        dry_l[off_c : off_c + nc] += cl[:nc]
        dry_r[off_c : off_c + nc] += cr[:nc]

    ir_l, ir_r = make_hall_ir(cfg["room_rt60"], cfg["room_bright_hz"], cfg["seed"] + 55)
    mono_sum = 0.5 * (dry_l + dry_r)
    wet_l = signal.fftconvolve(mono_sum, ir_l, mode="full")[:n_total]
    wet_r = signal.fftconvolve(mono_sum, ir_r, mode="full")[:n_total]

    wet = cfg["room_wet"]
    out_l = highpass(dry_l + wet * wet_l, 75.0, order=2)
    out_r = highpass(dry_r + wet * wet_r, 75.0, order=2)
    stereo = np.stack([out_l, out_r], axis=1)

    # Gentle bus glue so the ascending buildup feels cohesive & punchy
    pre_peak = float(np.max(np.abs(stereo)))
    if pre_peak > 1e-9:
        stereo /= pre_peak
        drive = 1.65
        stereo = np.tanh(stereo * drive) / math.tanh(drive)

    # Smooth raised-cosine tail fade-out (zero cliff)
    fade_n = min(int(round(cfg["tail_fade_s"] * SR)), n_total // 2)
    if fade_n > 0:
        fade = 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fade_n)))
        stereo[-fade_n:, :] *= fade[:, None]

    # Peak normalize to -1.4 dBFS
    peak = float(np.max(np.abs(stereo)))
    target_linear = 10.0 ** (-1.4 / 20.0)
    if peak > 1e-9:
        stereo *= target_linear / peak

    return stereo


def write_wav_24bit(path: Path, stereo: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(stereo, -1.0, 0.99999988)
    scaled = np.round(clipped * 8388607.0).astype(np.int32)
    raw = np.empty((scaled.shape[0], scaled.shape[1], 3), dtype=np.uint8)
    raw[:, :, 0] = scaled & 0xFF
    raw[:, :, 1] = (scaled >> 8) & 0xFF
    raw[:, :, 2] = (scaled >> 16) & 0xFF
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(3)
        wf.setframerate(sr)
        wf.writeframes(raw.tobytes())


def analyze_audio(stereo: np.ndarray) -> dict:
    mono = np.mean(stereo, axis=1)
    n = len(mono)
    dur_s = n / SR
    peak = float(np.max(np.abs(stereo)))
    peak_dbfs = 20.0 * math.log10(max(peak, 1e-9))
    rms = float(np.sqrt(np.mean(mono ** 2)))
    rms_dbfs = 20.0 * math.log10(max(rms, 1e-9))

    thresh = peak * (10.0 ** (-24.0 / 20.0))
    above = np.nonzero(np.abs(mono) >= thresh)[0]
    onset_ms = float(above[0] / SR * 1000.0) if len(above) else 0.0

    spec = np.abs(np.fft.rfft(mono)) ** 2
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    total_e = float(np.sum(spec)) + 1e-12
    sub_pct = float(np.sum(spec[freqs < 120.0]) / total_e * 100.0)
    lo_pct = float(np.sum(spec[(freqs >= 120.0) & (freqs < 400.0)]) / total_e * 100.0)
    mid_pct = float(np.sum(spec[(freqs >= 400.0) & (freqs < 2500.0)]) / total_e * 100.0)
    hi_pct = float(np.sum(spec[freqs >= 2500.0]) / total_e * 100.0)

    return {
        "duration_s": round(dur_s, 3),
        "sample_rate": SR,
        "bit_depth": 24,
        "channels": 2,
        "peak_dbfs": round(peak_dbfs, 2),
        "rms_dbfs": round(rms_dbfs, 2),
        "onset_ms": round(onset_ms, 2),
        "bands_pct": {
            "sub_lt120": round(sub_pct, 1),
            "lo_120_400": round(lo_pct, 1),
            "mid_400_2500": round(mid_pct, 1),
            "hi_gt2500": round(hi_pct, 1),
        },
        "clipped_samples": int(np.sum(np.abs(stereo) >= 0.999)),
    }


# Each hit tuple: (time_s, f0_hz, velocity, head_decay_s, snare_amount, snare_decay_s, rim_amount, pan)
CANDIDATES = [
    {
        "id": "01_marching_tenor_ascending_roll",
        "filename": "01_marching_tenor_ascending_roll.wav",
        "title_zh": "01 行军鼓队低→高七连击凯旋收尾（1.40 s）",
        "style_note": "经典行军鼓队从低音中鼓一路爬升到高音军鼓（D 大调五声上行 7 连击 + 结尾响弦压边与轻铜钹亮尾），干脆振奋、一眼听出“任务完成”。",
        "seed": 20270301,
        "total_s": 1.40,
        "tail_fade_s": 0.34,
        "stick_amount": 0.62,
        "splash_gain": 0.38,
        "chime_gain": 0.20,
        "room_rt60": 0.36,
        "room_bright_hz": 5200.0,
        "room_wet": 0.22,
        "hits": [
            (0.000, 146.83, 0.56, 0.090, 0.08, 0.045, 0.04, -0.22),  # D3
            (0.115, 164.81, 0.62, 0.085, 0.14, 0.045, 0.06, -0.16),  # E3
            (0.220, 185.00, 0.68, 0.080, 0.24, 0.050, 0.08, -0.10),  # F#3
            (0.320, 220.00, 0.75, 0.075, 0.36, 0.055, 0.12, -0.04),  # A3
            (0.415, 246.94, 0.82, 0.070, 0.52, 0.060, 0.18, +0.04),  # B3
            (0.505, 277.18, 0.90, 0.068, 0.72, 0.068, 0.26, +0.10),  # C#4 (leading tone!)
            (0.625, 293.66, 1.10, 0.105, 0.92, 0.115, 0.46,  0.00),  # D4 triumphant tonic resolution!
        ],
    },
    {
        "id": "02_snare_crescendo_fanfare_run",
        "filename": "02_snare_crescendo_fanfare_run.wav",
        "title_zh": "02 军鼓渐强滚奏低→高加速冲顶（1.55 s）",
        "style_note": "10 声由低到高持续加速的军鼓渐强滚奏（哒哒哒哒哒哒—啪！），结尾落点带清脆响弦重音与亮铜微韵，最有“过关庆祝”仪式感。",
        "seed": 20270302,
        "total_s": 1.55,
        "tail_fade_s": 0.38,
        "stick_amount": 0.66,
        "splash_gain": 0.44,
        "chime_gain": 0.26,
        "room_rt60": 0.40,
        "room_bright_hz": 5400.0,
        "room_wet": 0.24,
        "hits": [
            (0.000, 155.0, 0.44, 0.075, 0.25, 0.045, 0.05, -0.18),
            (0.095, 168.0, 0.49, 0.072, 0.30, 0.045, 0.06, -0.14),
            (0.185, 182.0, 0.54, 0.068, 0.36, 0.048, 0.08, -0.10),
            (0.270, 198.0, 0.60, 0.065, 0.44, 0.050, 0.10, -0.06),
            (0.350, 215.0, 0.66, 0.062, 0.52, 0.052, 0.14, -0.02),
            (0.425, 234.0, 0.72, 0.060, 0.62, 0.055, 0.18, +0.02),
            (0.495, 255.0, 0.78, 0.058, 0.72, 0.058, 0.22, +0.06),
            (0.560, 278.0, 0.85, 0.056, 0.82, 0.062, 0.26, +0.10),
            (0.622, 302.0, 0.92, 0.055, 0.90, 0.068, 0.32, +0.06),
            (0.730, 329.6, 1.12, 0.092, 1.00, 0.115, 0.48,  0.00),  # triumphant accent!
        ],
    },
    {
        "id": "03_triumphant_war_toms_cascade",
        "filename": "03_triumphant_war_toms_cascade.wav",
        "title_zh": "03 凯旋大调鼓阶梯连敲（1.50 s · RPG 庆典感）",
        "style_note": "浑厚而明快的 C 大调凯旋鼓点阶梯（低音定音鼓起手→中鼓→清亮军鼓与冷钢暖铜铃共鸣落点），贴合林道村庄中世纪冒险气质。",
        "seed": 20270303,
        "total_s": 1.50,
        "tail_fade_s": 0.40,
        "stick_amount": 0.55,
        "splash_gain": 0.30,
        "chime_gain": 0.36,
        "room_rt60": 0.44,
        "room_bright_hz": 4800.0,
        "room_wet": 0.26,
        "hits": [
            (0.000, 130.81, 0.62, 0.125, 0.04, 0.040, 0.03, -0.24),  # C3
            (0.135, 164.81, 0.68, 0.115, 0.08, 0.045, 0.05, -0.15),  # E3
            (0.265, 196.00, 0.76, 0.105, 0.18, 0.050, 0.09, -0.06),  # G3
            (0.385, 220.00, 0.82, 0.095, 0.32, 0.055, 0.14, +0.05),  # A3
            (0.500, 261.63, 0.90, 0.090, 0.55, 0.068, 0.24, +0.12),  # C4
            (0.640, 329.63, 1.08, 0.120, 0.80, 0.105, 0.42,  0.00),  # E4 bright victory!
        ],
    },
    {
        "id": "04_brisk_tactical_ascend_fill",
        "filename": "04_brisk_tactical_ascend_fill.wav",
        "title_zh": "04 紧凑利落低→高短促军鼓六连（1.18 s · 最干脆）",
        "style_note": "1.18 秒极干爽的战术军鼓六连上行（纯鼓为主、极轻铜尾），明快昂扬且毫不拖沓，新手教程连续完成多个小步骤时体验最顺滑。",
        "seed": 20270304,
        "total_s": 1.18,
        "tail_fade_s": 0.28,
        "stick_amount": 0.70,
        "splash_gain": 0.22,
        "chime_gain": 0.16,
        "room_rt60": 0.26,
        "room_bright_hz": 5600.0,
        "room_wet": 0.16,
        "hits": [
            (0.000, 164.81, 0.58, 0.070, 0.18, 0.042, 0.08, -0.18),  # E3
            (0.088, 207.65, 0.65, 0.066, 0.28, 0.044, 0.12, -0.11),  # G#3 (bright major 3rd!)
            (0.172, 246.94, 0.73, 0.062, 0.42, 0.048, 0.16, -0.04),  # B3 (dominant 5th)
            (0.254, 277.18, 0.80, 0.058, 0.58, 0.052, 0.22, +0.04),  # C#4
            (0.334, 311.13, 0.88, 0.056, 0.76, 0.060, 0.30, +0.10),  # D#4 (leading tone!)
            (0.435, 329.63, 1.10, 0.088, 0.94, 0.098, 0.46,  0.00),  # E4 triumphant major tonic!
        ],
    },
]


def main() -> None:
    repo_root = Path(__file__).resolve().parent
    cand_dir = repo_root / "Candidates_AscendV3"
    cand_dir.mkdir(parents=True, exist_ok=True)

    mirror_root = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Audio/QuestCompleteDrum_20270101")
    mirror_cand = mirror_root / "Candidates_AscendV3"
    mirror_cand.mkdir(parents=True, exist_ok=True)

    manifest_items = []
    preview_chunks = []
    pause = np.zeros((int(round(1.05 * SR)), 2), dtype=np.float64)

    for idx, cfg in enumerate(CANDIDATES):
        stereo = compose_ascending_fill(cfg)
        out_path = cand_dir / cfg["filename"]
        write_wav_24bit(out_path, stereo, SR)
        shutil.copy2(out_path, mirror_cand / cfg["filename"])

        stats = analyze_audio(stereo)
        manifest_items.append(
            {
                "index": idx + 1,
                "id": cfg["id"],
                "filename": cfg["filename"],
                "path": str(out_path).replace("\\", "/"),
                "mirror_path": str(mirror_cand / cfg["filename"]).replace("\\", "/"),
                "title_zh": cfg["title_zh"],
                "style_note": cfg["style_note"],
                "hit_count": len(cfg["hits"]),
                "seed": cfg["seed"],
                **stats,
            }
        )
        preview_chunks.append(stereo)
        if idx < len(CANDIDATES) - 1:
            preview_chunks.append(pause)

    preview_wav = np.concatenate(preview_chunks, axis=0)
    preview_path = cand_dir / "PREVIEW_all_4_ascend_v3.wav"
    write_wav_24bit(preview_path, preview_wav, SR)
    shutil.copy2(preview_path, mirror_cand / "PREVIEW_all_4_ascend_v3.wav")

    manifest = {
        "batch": "QuestCompleteDrum_20270101_AscendV3",
        "purpose": "1.18–1.55 s celebratory low-to-high ascending continuous percussion SFX audition candidates (V3)",
        "status": "awaiting_user_audition",
        "preview_strip": str(preview_path).replace("\\", "/"),
        "preview_duration_s": round(len(preview_wav) / SR, 3),
        "candidates": manifest_items,
    }
    manifest_path = repo_root / "manifest_ascend_v3.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.copy2(manifest_path, mirror_root / "manifest_ascend_v3.json")

    provenance = {
        "batch": "QuestCompleteDrum_20270101_AscendV3",
        "created_date": "2027-01-01",
        "method": "Deterministic pitched marching-tenor + military snare + bronze splash/chime ascending celebratory fill synthesis (Python/NumPy/SciPy)",
        "script": "SourceAssets/QuestCompleteDrum_20270101/compose_celebratory_ascending_drums_v3.py",
        "colab_audio_worker_status": "offline_at_generation_time",
        "license": "Original project work (100% commercial-safe, zero third-party samples)",
        "seeds": {c["id"]: c["seed"] for c in CANDIDATES},
        "user_selected_candidate": None,
        "ue5_imported": False,
    }
    prov_path = repo_root / "provenance_ascend_v3.json"
    prov_path.write_text(json.dumps(provenance, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.copy2(prov_path, mirror_root / "provenance_ascend_v3.json")

    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
