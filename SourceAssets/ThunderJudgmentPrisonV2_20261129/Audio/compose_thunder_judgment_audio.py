"""R2 Cinema-Grade 100% Real-Recording Audio Composer for Thunder Judgment V2 (天劫雷狱 · 六柱封魔阵).

ZERO synthetic cartoon sine sweeps, laser zaps, or sci-fi UFO whines!
100% built from verified CC0-1.0 Freesound studio recordings + FPSGAME project-owned recordings:
  - Closeup Thunder Strike 01 (loganzsound, CC0-1.0)
  - Thunderclap (Fission9, CC0-1.0)
  - Thunder Dry Crack Rumble (cognito perceptu, CC0-1.0)
  - Boom with Rumble (Qvantor, CC0-1.0)
  - Heavy Rock Crumble / Earthquake (TheMinkman, RutgerMuller, CC0-1.0)
  - Deep Explosion Sub-Bass Impact (ROHHSADOTCOM, Za-Games, CC0-1.0)
  - FPSGAME own studio stems: S_Thunder_I..III, S_LightningCast1..2, S_MeteorLand, S_JiLei_Current_01..06

Produces 7 punchy 48 kHz / 24-bit Mono PCM masters with cinema headroom (-0.5 dBFS peak, -11..-13 dBFS RMS)
and wide ultimate attenuation (inner_radius=1600 cm, falloff_distance=9000 cm).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from math import gcd
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000
AUDIO_DIR = Path(__file__).resolve().parent
BATCH_DIR = AUDIO_DIR.parent
REPO_ROOT = BATCH_DIR.parents[1]
SCOUT_DIR = AUDIO_DIR / "CC0_Scout"
PREPARED_DIR = AUDIO_DIR / "Prepared"
MASTERS_DIR = AUDIO_DIR / "FinalMasters"
PREPARED_DIR.mkdir(parents=True, exist_ok=True)
MASTERS_DIR.mkdir(parents=True, exist_ok=True)

# Project-owned real recordings
SRC_THUNDER = [
    REPO_ROOT / "SourceAssets/Weather/Thunder/S_Thunder_I.wav",
    REPO_ROOT / "SourceAssets/Weather/Thunder/S_Thunder_II.wav",
    REPO_ROOT / "SourceAssets/Weather/Thunder/S_Thunder_III.wav",
]
SRC_CURRENT = [
    REPO_ROOT / f"SourceAssets/ThunderGodHammer20261028/JiLeiRecordedCurrentV2/Waves/S_JiLei_Current_0{i}.wav"
    for i in range(1, 7)
]
SRC_LIGHTNING = [
    REPO_ROOT / "SourceAssets/Lightning20260920/S_LightningCast1.wav",
    REPO_ROOT / "SourceAssets/Lightning20260920/S_LightningCast2.wav",
]
SRC_METEOR = REPO_ROOT / "SourceAssets/FireMagic20260921/S_MeteorLand.wav"

# Verified CC0-1.0 Freesound studio recordings
CC0_SOURCES = {
    "close_strike": (SCOUT_DIR / "01_thunder_crack/Wav48k/fs_840628_loganzsound.wav", "https://freesound.org/people/loganzsound/sounds/840628/", "Closeup Thunder Strike 01 by loganzsound"),
    "thunderclap": (SCOUT_DIR / "01_thunder_crack/Wav48k/fs_534023_Fission9.wav", "https://freesound.org/people/Fission9/sounds/534023/", "Thunderclap by Fission9"),
    "dry_crack": (SCOUT_DIR / "01_thunder_crack/Wav48k/fs_536903_cognito%20perceptu.wav", "https://freesound.org/people/cognito%20perceptu/sounds/536903/", "thunder dry crack rumble by cognito perceptu"),
    "rock_crumble": (SCOUT_DIR / "02_earth_rock_erupt/Wav48k/fs_199803_TheMinkman.wav", "https://freesound.org/people/TheMinkman/sounds/199803/", "Heavy rock crumble by TheMinkman"),
    "quake_metal": (SCOUT_DIR / "02_earth_rock_erupt/Wav48k/fs_51097_RutgerMuller.wav", "https://freesound.org/people/RutgerMuller/sounds/51097/", "Sounds For Earthquakes - Radiator Metal Rumbling by RutgerMuller"),
    "boom_rumble": (SCOUT_DIR / "02_earth_rock_erupt/Wav48k/fs_879263_Qvantor.wav", "https://freesound.org/people/Qvantor/sounds/879263/", "Boom with Rumble by Qvantor"),
    "sub_impact": (SCOUT_DIR / "03_explosion_boom/Wav48k/fs_826217_ROHHSADOTCOM.wav", "https://freesound.org/people/ROHHSADOTCOM/sounds/826217/", "Sub bass impact explosion by ROHHSADOTCOM"),
    "deep_blast": (SCOUT_DIR / "03_explosion_boom/Wav48k/fs_539968_Za-Games.wav", "https://freesound.org/people/Za-Games/sounds/539968/", "Explosion deep boom by Za-Games"),
}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_mono_48k(path: Path) -> np.ndarray:
    data, orig_sr = sf.read(str(path), always_2d=True)
    mono = data.mean(axis=1).astype(np.float64)
    mono -= float(np.mean(mono))
    if orig_sr != SR:
        d = gcd(orig_sr, SR)
        mono = signal.resample_poly(mono, SR // d, orig_sr // d).astype(np.float64)
    pk = float(np.max(np.abs(mono))) if len(mono) else 0.0
    if pk > 1e-8:
        mono /= pk
    return mono


def slice_peak_aligned(x: np.ndarray, pre_peak_s: float = 0.012) -> np.ndarray:
    """Align the true transient peak of a recording directly to pre_peak_s (zero sluggish lag!)."""
    pk_i = int(np.argmax(np.abs(x)))
    start = max(0, pk_i - int(pre_peak_s * SR))
    out = x[start:].copy()
    ramp = min(len(out), int(0.003 * SR))
    if ramp > 0:
        out[:ramp] *= np.linspace(0.0, 1.0, ramp)
    return out


def slice_from(x: np.ndarray, start_s: float) -> np.ndarray:
    s = min(len(x) - 1, max(0, int(start_s * SR)))
    return x[s:].copy()


def fit_len(x: np.ndarray, n: int, offset_s: float = 0.0) -> np.ndarray:
    out = np.zeros(n, dtype=np.float64)
    start = int(round(offset_s * SR))
    if start >= n or len(x) == 0:
        return out
    if start >= 0:
        avail = min(len(x), n - start)
        out[start : start + avail] = x[:avail]
    else:
        src_s = -start
        if src_s < len(x):
            avail = min(len(x) - src_s, n)
            out[:avail] = x[src_s : src_s + avail]
    return out


def pitch_shift(x: np.ndarray, ratio: float) -> np.ndarray:
    up = max(1, int(round(1000.0 / ratio)))
    down = 1000
    d = gcd(up, down)
    return signal.resample_poly(x, up // d, down // d).astype(np.float64)


def lp(x: np.ndarray, fc: float, order: int = 3) -> np.ndarray:
    sos = signal.butter(order, fc, btype="lowpass", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def hp(x: np.ndarray, fc: float, order: int = 2) -> np.ndarray:
    sos = signal.butter(order, fc, btype="highpass", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def bp(x: np.ndarray, lo: float, hi: float, order: int = 3) -> np.ndarray:
    sos = signal.butter(order, [lo, hi], btype="bandpass", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def smooth(x: np.ndarray) -> np.ndarray:
    c = np.clip(x, 0.0, 1.0)
    return c * c * (3.0 - 2.0 * c)


def soft_limit(x: np.ndarray, drive: float = 1.65) -> np.ndarray:
    """Warm analog tape-style peak saturation that preserves visceral low-end impact without harsh digital clipping."""
    return np.tanh(x * drive) / np.tanh(drive)


def save_prepared(name: str, x: np.ndarray, peak_target: float = 0.94) -> Path:
    x = x - float(np.mean(x))
    pk = float(np.max(np.abs(x))) if len(x) else 1.0
    if pk > 1e-8:
        x = x * (peak_target / pk)
    out = PREPARED_DIR / f"{name}.wav"
    sf.write(str(out), x.astype(np.float32), SR, subtype="PCM_24")
    return out


def main() -> None:
    thunders = [load_mono_48k(p) for p in SRC_THUNDER]
    currents = [load_mono_48k(p) for p in SRC_CURRENT]
    lightnings = [slice_peak_aligned(load_mono_48k(p), 0.008) for p in SRC_LIGHTNING]
    meteor = slice_peak_aligned(load_mono_48k(SRC_METEOR), 0.015)

    cc0 = {k: load_mono_48k(v[0]) for k, v in CC0_SOURCES.items()}
    strike_peak = slice_peak_aligned(cc0["close_strike"], 0.012)
    clap_peak = slice_peak_aligned(cc0["thunderclap"], 0.025)
    dry_peak = slice_peak_aligned(cc0["dry_crack"], 0.020)
    boom_peak = slice_peak_aligned(cc0["boom_rumble"], 0.010)
    sub_peak = slice_peak_aligned(cc0["sub_impact"], 0.008)
    blast_peak = slice_peak_aligned(cc0["deep_blast"], 0.020)
    rock = slice_from(cc0["rock_crumble"], 0.05)
    quake_m = slice_from(cc0["quake_metal"], 0.15)

    prepared_items = []

    # ── 1. STAGE 1: Six-Monolith Tectonic Earth Rupture + Thunder Lock-In (3.20 s) ──
    dur1 = 3.20
    n1 = int(dur1 * SR)
    t1 = np.arange(n1) / SR
    y1 = np.zeros(n1, dtype=np.float64)
    # 0 ms: Heavy tectonic ground slam (Qvantor boom + ROHHSADOTCOM sub + deeper Meteor rock fracture)
    y1 += 0.92 * fit_len(boom_peak, n1, 0.0) * np.exp(-t1 * 0.75)
    y1 += 0.68 * lp(fit_len(sub_peak, n1, 0.0), 180.0) * np.exp(-t1 * 1.4)
    y1 += 0.58 * lp(fit_len(pitch_shift(meteor, 0.78), n1, 0.0), 1600.0) * np.exp(-t1 * 1.6)
    # 0.04..1.10 s: Real heavy basalt rock crumbling & forged bronze earthquake grinding as 6 pillars rise!
    rise_env = smooth(t1 / 0.08) * (1.0 - smooth((t1 - 0.95) / 0.90))
    y1 += 0.64 * fit_len(rock, n1, 0.02) * rise_env
    y1 += 0.42 * bp(fit_len(pitch_shift(quake_m, 0.72), n1, 0.04), 90.0, 1400.0) * rise_env
    # 0.40 s: Closeup atmospheric lightning strike locking the 6 crystal hearts + real HV rail crackle!
    y1 += 0.88 * fit_len(strike_peak, n1, 0.40) * smooth((t1 - 0.38) / 0.015) * np.exp(-np.maximum(t1 - 0.40, 0.0) * 0.85)
    y1 += 0.44 * hp(fit_len(currents[0], n1, 0.42) + 0.75 * fit_len(currents[2], n1, 1.05), 650.0) * smooth((t1 - 0.40) / 0.05) * (1.0 - smooth((t1 - 2.2) / 0.85))
    # Deep storm pressure floor
    y1 += 0.52 * lp(fit_len(dry_peak, n1, 0.44), 320.0) * smooth((t1 - 0.40) / 0.12)
    y1 = soft_limit(y1, 1.55) * smooth(t1 / 0.004) * (1.0 - smooth((t1 - 2.75) / 0.45))
    p1 = save_prepared("S_TJ_Stage1_PrisonErupt", y1)
    prepared_items.append(("S_TJ_Stage1_PrisonErupt", p1, "sfx_spatial", False, "FORCE_INLINE", {"target_rms_db": -12.0, "true_peak_db": -0.5, "trim_head": False, "trim_tail": False}))

    # ── 2. STAGE 2: Three Distinct Real Close-Range Lightning Strike Thunderclaps (1.75 s each) ──
    crack_stems = [
        (strike_peak, lightnings[0], currents[1], 1.00, 0.94),
        (clap_peak,   lightnings[1], currents[3], 1.06, 0.88),
        (dry_peak,    lightnings[0], currents[5], 0.95, 1.02),
    ]
    for v_idx, (t_stem, l_stem, c_stem, p_t, p_l) in enumerate(crack_stems):
        dur2 = 1.75
        n2 = int(dur2 * SR)
        t2 = np.arange(n2) / SR
        y2 = np.zeros(n2, dtype=np.float64)
        # 0 ms: Razor-sharp real atmospheric lightning whip-crack (ZERO sine chirp!)
        y2 += 0.95 * fit_len(pitch_shift(t_stem, p_t), n2, 0.0)
        y2 += 0.72 * hp(fit_len(pitch_shift(l_stem, p_l), n2, 0.0), 420.0) * np.exp(-t2 * 2.2)
        # 0 ms: Chest-thump close thunder concussive pressure wave (real ROHHSADOTCOM sub low-passed)
        y2 += 0.68 * lp(fit_len(pitch_shift(sub_peak, 1.05 + v_idx * 0.06), n2, 0.0), 170.0) * np.exp(-t2 * 3.8)
        # 42 ms: Subtle real HV arc ricochet echo across opposite monolith crystal hearts
        y2 += 0.42 * bp(fit_len(c_stem, n2, 0.038), 1100.0, 8500.0) * np.exp(-np.maximum(t2 - 0.038, 0.0) * 3.6)
        # Natural rolling thunder tail
        y2 += 0.38 * fit_len(slice_from(thunders[v_idx], 0.35), n2, 0.14) * smooth((t2 - 0.10) / 0.10)
        y2 = soft_limit(y2, 1.65) * smooth(t2 / 0.002) * (1.0 - smooth((t2 - 1.40) / 0.35))
        nm = f"S_TJ_Stage2_RicochetCrack_0{v_idx + 1}"
        pv = save_prepared(nm, y2)
        prepared_items.append((nm, pv, "sfx_spatial", False, "FORCE_INLINE", {"target_rms_db": -12.0, "true_peak_db": -0.4, "trim_head": False, "trim_tail": False}))

    # ── 3. STAGE 3A: Real Reversed-Thunder Atmospheric Vacuum Swell + Crisp Cutout (0.82 s) ──
    # Plays at CollapseStart (CollapseSeconds = 0.95 s), cutting abruptly at 0.82 s -> 0.13 s COMPLETE EERIE SILENCE before detonation!
    dur3a = 0.82
    n3a = int(dur3a * SR)
    t3a = np.arange(n3a) / SR
    prog = np.clip(t3a / 0.79, 0.0, 1.0)
    cut_env = smooth(t3a / 0.06) * (1.0 - smooth((t3a - 0.785) / 0.028))

    # 100% REAL RECORDINGS REVERSED — ZERO synthetic sci-fi whine!
    rev_thunder = fit_len(clap_peak, n3a, 0.0)[::-1]
    rev_sub = lp(fit_len(sub_peak, n3a, 0.0), 190.0)[::-1]
    rev_boom = fit_len(blast_peak, n3a, 0.0)[::-1]
    rev_hv = hp(fit_len(np.concatenate([currents[4], currents[5]]), n3a, 0.0), 750.0)[::-1]

    swell = (0.18 + 0.82 * (prog ** 2.2)) * cut_env
    y3a = (0.85 * rev_thunder + 0.95 * rev_sub + 0.65 * rev_boom + 0.58 * rev_hv) * swell
    y3a = soft_limit(y3a, 1.50) * cut_env
    p3a = save_prepared("S_TJ_Stage3_VacuumInhale", y3a)
    prepared_items.append(("S_TJ_Stage3_VacuumInhale", p3a, "sfx_spatial", False, "FORCE_INLINE", {"target_rms_db": -13.0, "true_peak_db": -0.8, "trim_head": False, "trim_tail": False}))

    # ── 4. STAGE 3B: Cataclysmic Sky-Splitting Singularity Detonation + 6 s Mountain Thunder (6.20 s) ──
    dur3b = 6.20
    n3b = int(dur3b * SR)
    t3b = np.arange(n3b) / SR
    y3b = np.zeros(n3b, dtype=np.float64)
    # 0.000 s: Nuclear seismic chest-slam + razor closeup lightning strike crack!
    y3b += 1.15 * fit_len(sub_peak, n3b, 0.0)
    y3b += 1.05 * fit_len(boom_peak, n3b, 0.0)
    y3b += 0.85 * fit_len(blast_peak, n3b, 0.015)
    y3b += 1.10 * fit_len(strike_peak, n3b, 0.0)
    y3b += 0.72 * hp(fit_len(lightnings[0], n3b, 0.0), 500.0) * np.exp(-t3b * 1.8)
    y3b += 0.52 * lp(fit_len(pitch_shift(meteor, 0.75), n3b, 0.01), 1200.0) * np.exp(-t3b * 1.4)
    # 0.20..6.20 s: Enormous multi-layered real rolling mountain thunderstorm echoing across the world!
    y3b += 0.86 * fit_len(clap_peak, n3b, 0.16) * smooth((t3b - 0.10) / 0.14)
    y3b += 0.78 * fit_len(dry_peak, n3b, 0.42) * smooth((t3b - 0.30) / 0.20)
    y3b += 0.62 * fit_len(pitch_shift(slice_from(thunders[1], 0.25), 0.88), n3b, 0.90) * smooth((t3b - 0.75) / 0.30)
    # 0.15..3.8 s: Grounding Lichtenberg scorch fissure HV sizzle
    sizzle = fit_len(currents[3], n3b, 0.14) + 0.75 * fit_len(currents[5], n3b, 1.35)
    y3b += 0.34 * bp(sizzle, 1100.0, 8200.0) * smooth((t3b - 0.08) / 0.10) * np.exp(-t3b * 0.72)
    y3b = soft_limit(y3b, 1.85) * smooth(t3b / 0.0018) * (1.0 - smooth((t3b - 5.35) / 0.85))
    p3b = save_prepared("S_TJ_Stage3_SingularityDetonate", y3b)
    prepared_items.append(("S_TJ_Stage3_SingularityDetonate", p3b, "sfx_spatial", False, "RETAIN_ON_LOAD", {"target_rms_db": -11.0, "true_peak_db": -0.3, "trim_head": False, "trim_tail": False}))

    # ── 5. ETERNAL CORE SEAMLESS LOOP: Real Seismic Gravity Rumble + Deep Metal + HV Arcs (3.80 s) ──
    dur_loop = 4.35  # 0.55 s crossfade -> 3.80 s seamless loop!
    n_l = int(dur_loop * SR)
    bed_quake = lp(fit_len(pitch_shift(rock, 0.62), n_l, 0.0), 175.0)
    bed_metal = bp(fit_len(pitch_shift(quake_m, 0.52), n_l, 0.0), 55.0, 520.0)
    bed_hv = bp(fit_len(np.concatenate([currents[1], currents[4], currents[0], currents[2]]), n_l, 0.0), 850.0, 6200.0)
    yl = 0.85 * bed_quake + 0.62 * bed_metal + 0.40 * bed_hv
    xf = int(0.55 * SR)
    theta = np.linspace(0.0, 0.5 * np.pi, xf)
    yl[:xf] = yl[:xf] * np.sin(theta) + yl[-xf:] * np.cos(theta)
    yl = yl[:-xf]
    yl = soft_limit(yl, 1.30)
    p_loop = save_prepared("S_TJ_EternalCore_Hum", yl, peak_target=0.82)
    prepared_items.append(("S_TJ_EternalCore_Hum", p_loop, "sfx_spatial", True, "RETAIN_ON_LOAD", {"target_rms_db": -15.0, "true_peak_db": -1.5, "trim_head": False, "trim_tail": False, "loop_crossfade_sec": 0.45}))

    # Master via Tools/AudioPipeline/master_audio.py
    master_spec = {"manifest_out": str(AUDIO_DIR / "master_manifest.json"), "items": []}
    for name, src_wav, preset, is_loop, load_beh, dsp in prepared_items:
        master_spec["items"].append({
            "name": name,
            "preset": preset,
            "input": str(src_wav),
            "output": str(MASTERS_DIR / f"{name}.wav"),
            "dsp": dsp,
        })
    master_spec_path = AUDIO_DIR / "master_spec.json"
    master_spec_path.write_text(json.dumps(master_spec, indent=2, ensure_ascii=False), encoding="utf-8")
    subprocess.run([sys.executable, str(REPO_ROOT / "Tools/AudioPipeline/master_audio.py"), "--spec", str(master_spec_path)], check=True)

    # Full SHA-256 provenance ledger (CC0-1.0 Freesound + FPSGAME project stems)
    provenance = {
        "feature": "ThunderJudgmentPrisonV2_R2_20261129",
        "license": "CC0-1.0 Public Domain (Freesound studio recordings) + Project-owned FPSGAME studio stems (ZERO synthetic sweeps)",
        "cc0_sources": {
            k: {"title": title, "url": url, "license": "CC0-1.0", "file": str(p.relative_to(REPO_ROOT)), "sha256": sha256_file(p)}
            for k, (p, url, title) in CC0_SOURCES.items()
        },
        "project_sources": {
            str(p.relative_to(REPO_ROOT)): sha256_file(p)
            for p in [*SRC_THUNDER, *SRC_CURRENT, *SRC_LIGHTNING, SRC_METEOR]
        },
        "outputs": [name for name, *_ in prepared_items],
        "auditioned": False,
        "runtime_tested": False,
    }
    (AUDIO_DIR / "provenance.json").write_text(json.dumps(provenance, indent=2, ensure_ascii=False), encoding="utf-8")

    # Updated import_spec.json with cinema ultimate attenuation (16m full impact, 90m thunder carry!)
    import_spec = {
        "attenuations": {
            "tj_prison_3d": {
                "destination_path": "/Game/Skills/ThunderJudgment/Audio",
                "name": "ATT_TJ_Prison",
                "attenuate": True,
                "spatialize": True,
                "inner_radius": 1600.0,
                "falloff_distance": 9000.0,
            }
        },
        "concurrencies": {
            "tj_prison_limit": {
                "destination_path": "/Game/Skills/ThunderJudgment/Audio",
                "name": "CON_TJ_Prison",
                "max_count": 8,
                "limit_to_owner": False,
                "resolution_rule": "STOP_OLDEST",
            }
        },
        "sounds": [
            {
                "wav_path": str(MASTERS_DIR / f"{name}.wav"),
                "destination_path": "/Game/Skills/ThunderJudgment/Audio",
                "asset_name": name,
                "looping": is_loop,
                "volume": 1.0,
                "compression_quality": 90,
                "loading_behavior": load_beh,
                "attenuation": "tj_prison_3d",
                "concurrency": "tj_prison_limit",
                "force_reimport": True,
                "source_provenance": str(AUDIO_DIR / "provenance.json"),
            }
            for name, _, _, is_loop, load_beh, _ in prepared_items
        ],
    }
    (AUDIO_DIR / "import_spec.json").write_text(json.dumps(import_spec, indent=2, ensure_ascii=False), encoding="utf-8")
    print("TJ_R2_CINEMA_AUDIO_MASTERED count=", len(prepared_items))


if __name__ == "__main__":
    main()
