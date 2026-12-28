"""Step 9a (Desert Eagle Sovereign Pyre — Golden Bullet Audio Overhaul):
Compose 3 distinct epic, heavy, explosive 48 kHz / 24-bit Stereo audition candidates
for EACH of the 3 Golden Bullet gameplay events (9 candidates total) + A/B comparison
preview strips + Full-Combo rhythm preview + Waveform & Log-Spectrogram QA sheets + provenance.json.

Why overhaul:
  Previously, Sovereign Pyre's Golden Bullet had no dedicated launch layer (only normal
  S_DE50_FireLast), used SW_M16Dawn_ReadyChime@1.24x (0% sub / 0% low / 99.9% high-mid ding)
  for enemy embed hits, and reused SW_M16Dawn_PurificationWave (soft magic chime wash)
  for final detonation — making all three sound light/cartoonish instead of royal heavy firepower.

Categories & Candidates (3 per category = 9 total):
  [01 Launch — 射击出金色子弹 (Standalone Epic .50 AE Golden Shot)]
    01_Launch_A_SovereignCannon.wav   — 君王重炮·烈阳贯膛 (Overpressure .50 artillery + chest sub + molten flare + dark bronze ring)
    01_Launch_B_MoltenAnvilBlast.wav  — 熔金铁砧·重锤破膛 (Forged-steel anvil slam + tungsten breach punch + scorching spark rip)
    01_Launch_C_ThunderPyreRoar.wav   — 裁决天雷·金焰咆哮 (Thunderclap cannon crack + seismic pressure + rolling pyre thunder tail)

  [02 EmbedHit — 金色子弹命中/嵌入怪物 (Zero Cartoon Ding!)]
    02_EmbedHit_A_GoldSpikeImpale.wav — 熔金穿甲·重钉锁死 (0ms brutal armor-piercing crunch + sub-thud + heavy locked bronze-iron stake)
    02_EmbedHit_B_SovereignBrandToll.wav — 王权烙印·深钟震锚 (Armor shatter + molten flesh sear + solemn dark cathedral war-bell seal)
    02_EmbedHit_C_SeismicCoreLock.wav — 震心重楔·聚能蓄爆 (Concussive gut-slam + heavy metal wedge + ominous pressurized core swell)

  [03 SettlementDetonate — 最后金色子弹结算/引爆 (V4.5 Heavy Shockwave Gate)]
    03_Detonate_A_SovereignSolarBurst.wav     — 君王裁决·烈阳天爆 (0ms colossal shockwave + molten gold pillar + dark royal war-bell toll + debris)
    03_Detonate_B_CataclysmThunderBoom.wav    — 炮火裂穹·超重核震 (Pure AAA artillery devastation + dual seismic shockwaves + sky-splitting thunder)
    03_Detonate_C_ImperialExecutionCollapse.wav — 帝王处决·双段坍爆 (0ms razor golden-core fracture snap -> 48ms cataclysmic furnace detonation!)
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000

OUT_BASE = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleSovereignPyre_20261227\Audio")
CAND_DIR = OUT_BASE / "Candidates"
REV_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\DesertEagleSovereignPyre_20261227\Audio")
ART_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\1f8b08d5-9c97-4e8d-b0c8-864fc282b055\DesertEagleGoldenAudio")

CAND_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)
ART_DIR.mkdir(parents=True, exist_ok=True)

SOURCES: Dict[str, Path] = {
    "de50_fire": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleArt20261216\Game_R1\Export\Audio\S_DE50_Fire.wav"),
    "de50_last": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleArt20261216\Game_R1\Export\Audio\S_DE50_FireLast.wav"),
    "xm108":     Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\XM108Frag\Audio\S_XM108_BlastCrack.wav"),
    "m84x":      Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\M84XStun\Audio\S_M84X_StunDetonate.wav"),
    "m440_ign":  Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\M440Incendiary\Audio\S_M440_ThermiteIgnite.wav"),
    "cw_slam":   Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher\Audio\GroundSlamV2_20261218\FinalMasters\SW_ChainWatcher_GroundSlam_Impact.wav"),
    "treb_imp":  Path(r"F:\FPSGAMEData\ArtProduction\HighVillageDefense\TrebuchetAudio-20261124-A\Wav\S_TrebuchetImpact.wav"),
    "forge_ham": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ObeliskCourtLords\Loadbearer\Impact_V42_20261222\Raw\ForgeHammerImpact.wav"),
    "bell_ring": Path(r"D:\FPS3D\FPSGAME\SourceAssets\HangingBellM09Meshy20261003\AudioV01\Audio\S_M09_RingDown.wav"),
    "meteor_l":  Path(r"D:\FPS3D\FPSGAME\SourceAssets\FireMagic20260921\S_MeteorLand.wav"),
    "fb_comb":   Path(r"D:\FPS3D\FPSGAME\SourceAssets\FireballImpactRealistic20260914\Combustion.wav"),
    "fb_pres":   Path(r"D:\FPS3D\FPSGAME\SourceAssets\FireballImpactRealistic20260914\Pressure.wav"),
    "fb_emb":    Path(r"D:\FPS3D\FPSGAME\SourceAssets\FireballImpactRealistic20260914\Embers.wav"),
    "ft_cast":   Path(r"D:\FPS3D\FPSGAME\SourceAssets\FireTornado20261128\AudioR1\Masters\S_FireTornado_Cast.wav"),
    "ft_end":    Path(r"D:\FPS3D\FPSGAME\SourceAssets\FireTornado20261128\AudioR1\Masters\S_FireTornado_End.wav"),
    "sh_shock":  Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ObeliskCourtLords\Loadbearer\Impact_V42_20261222\Raw\S_Shield_Shockwave_01.wav"),
    "sh_guard":  Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ObeliskCourtLords\Loadbearer\Impact_V42_20261222\Raw\S_Shield_GuardBreak_01.wav"),
    "sh_boss":   Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ObeliskCourtLords\Loadbearer\Impact_V42_20261222\Raw\S_Shield_WallBossStop_01.wav"),
    "sh_parry":  Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ObeliskCourtLords\Loadbearer\Impact_V42_20261222\Raw\S_Shield_ParryTrigger_01.wav"),
    "p3_boom3":  Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ObeliskCourtLords\Loadbearer\Impact_V42_20261222\Raw\P3_ShockwaveSubBoom_03_s9303.wav"),
    "p2_tear":   Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ObeliskCourtLords\Loadbearer\Impact_V42_20261222\Raw\P2_SupersonicAirTear_01_s9201.wav"),
    "imp_met0":  Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ObeliskCourtLords\Loadbearer\Impact_V42_20261222\Raw\Impact_Metal_0.wav"),
    "imp_met1":  Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ObeliskCourtLords\Loadbearer\Impact_V42_20261222\Raw\Impact_Metal_1.wav"),
    "imp_flesh": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ObeliskCourtLords\Loadbearer\Impact_V42_20261222\Raw\Impact_Flesh_0.wav"),
    "stone_a":   Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Audio\StoneBreakDust_20261220\Masters\SW_Stone_Break_A.wav"),
    "stone_b":   Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Audio\StoneBreakDust_20261220\Masters\SW_Stone_Break_B.wav"),
    "sb_fist":   Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ObeliskCourtLords\Loadbearer\Impact_V42_20261222\Raw\S_SupportBeam_FistSlam.wav"),
    "sb_chg":    Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ObeliskCourtLords\Loadbearer\Impact_V42_20261222\Raw\S_SupportBeam_ChargeImpact.wav"),
    "astral_ig": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M16AstralOrrery_20261215\Audio\Masters\SW_M16Astral_CoreIgnite.wav"),
    "th1":       Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ObeliskCourtLords\Loadbearer\Impact_V42_20261222\Raw\S_Thunder_I.wav"),
    "th2":       Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ObeliskCourtLords\Loadbearer\Impact_V42_20261222\Raw\S_Thunder_II.wav"),
    "hp_snap":   Path(r"D:\FPS3D\FPSGAME\SourceAssets\HeartPiercingArrowAudioCandidates20261026\StrongV2\Singles\E_HeavySnap.wav"),
    "hp_siege":  Path(r"D:\FPS3D\FPSGAME\SourceAssets\HeartPiercingArrowAudioCandidates20261026\StrongV2\Singles\G_SiegeBurst.wav"),
    "crys_shat": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalOreSpider\Audio\Master48k\S_OreSpider_DeathShatter.wav"),
    # Old baselines for A/B preview & QA comparison only (not mixed into new candidates!)
    "OLD_chime": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M16DawnVerdict_20261214\Audio\Masters\SW_M16Dawn_ReadyChime.wav"),
    "OLD_wave":  Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M16DawnVerdict_20261214\Audio\Masters\SW_M16Dawn_PurificationWave.wav"),
}

_CACHE: Dict[str, np.ndarray] = {}


def db(g: float) -> float:
    return float(10.0 ** (g / 20.0))


def lin2db(v: float) -> float:
    return float(20.0 * math.log10(max(float(v), 1e-12)))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_mono(key: str) -> np.ndarray:
    if key in _CACHE:
        return _CACHE[key].copy()
    path = SOURCES[key]
    x, sr = sf.read(str(path), dtype="float64")
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != SR:
        g = math.gcd(SR, sr)
        x = signal.resample_poly(x, SR // g, sr // g)
    x = x - np.mean(x)
    _CACHE[key] = x
    return x.copy()


def hpf(x: np.ndarray, hz: float, order: int = 2) -> np.ndarray:
    sos = signal.butter(order, max(12.0, hz) / (SR * 0.5), btype="highpass", output="sos")
    return signal.sosfilt(sos, x, axis=0)


def lpf(x: np.ndarray, hz: float, order: int = 2) -> np.ndarray:
    sos = signal.butter(order, min(hz, SR * 0.48) / (SR * 0.5), btype="lowpass", output="sos")
    return signal.sosfilt(sos, x, axis=0)


def bpf(x: np.ndarray, lo_hz: float, hi_hz: float, order: int = 2) -> np.ndarray:
    sos = signal.butter(
        order,
        [max(12.0, lo_hz) / (SR * 0.5), min(hi_hz, SR * 0.48) / (SR * 0.5)],
        btype="bandpass",
        output="sos",
    )
    return signal.sosfilt(sos, x, axis=0)


def biquad_peaking(x: np.ndarray, fc: float, q: float, gain_db: float) -> np.ndarray:
    if abs(gain_db) < 0.05:
        return x
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * fc / SR
    alpha = math.sin(w0) / (2.0 * q)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * math.cos(w0)
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * math.cos(w0)
    a2 = 1.0 - alpha / A
    return signal.lfilter([b0 / a0, b1 / a0, b2 / a0], [1.0, a1 / a0, a2 / a0], x, axis=0)


def biquad_lowshelf(x: np.ndarray, fc: float, gain_db: float, s: float = 0.72) -> np.ndarray:
    if abs(gain_db) < 0.05:
        return x
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * fc / SR
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / 2.0 * math.sqrt((A + 1.0 / A) * (1.0 / s - 1.0) + 2.0)
    sq = 2.0 * math.sqrt(A) * alpha
    b0 = A * ((A + 1) - (A - 1) * cw + sq)
    b1 = 2 * A * ((A - 1) - (A + 1) * cw)
    b2 = A * ((A + 1) - (A - 1) * cw - sq)
    a0 = (A + 1) + (A - 1) * cw + sq
    a1 = -2 * ((A - 1) + (A + 1) * cw)
    a2 = (A + 1) + (A - 1) * cw - sq
    return signal.lfilter([b0 / a0, b1 / a0, b2 / a0], [1.0, a1 / a0, a2 / a0], x, axis=0)


def biquad_highshelf(x: np.ndarray, fc: float, gain_db: float, s: float = 0.72) -> np.ndarray:
    if abs(gain_db) < 0.05:
        return x
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * fc / SR
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / 2.0 * math.sqrt((A + 1.0 / A) * (1.0 / s - 1.0) + 2.0)
    sq = 2.0 * math.sqrt(A) * alpha
    b0 = A * ((A + 1) + (A - 1) * cw + sq)
    b1 = -2 * A * ((A - 1) + (A + 1) * cw)
    b2 = A * ((A + 1) + (A - 1) * cw - sq)
    a0 = (A + 1) - (A - 1) * cw + sq
    a1 = 2 * ((A - 1) - (A + 1) * cw)
    a2 = (A + 1) - (A - 1) * cw - sq
    return signal.lfilter([b0 / a0, b1 / a0, b2 / a0], [1.0, a1 / a0, a2 / a0], x, axis=0)


def slice_s(x: np.ndarray, t0: float = 0.0, t1: Optional[float] = None,
            fi_ms: float = 1.0, fo_ms: float = 280.0) -> np.ndarray:
    i0 = max(0, int(round(t0 * SR)))
    i1 = len(x) if t1 is None else min(len(x), int(round(t1 * SR)))
    y = x[i0:i1].copy()
    if len(y) < 16:
        return np.zeros(16, dtype=np.float64)
    fi = min(len(y) // 4, int(round(fi_ms * 0.001 * SR)))
    fo = min(len(y) // 2, int(round(fo_ms * 0.001 * SR)))
    if fi > 1:
        y[:fi] *= 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, fi)))
    if fo > 1:
        y[-fo:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo)))
    return y


def trim_lead(x: np.ndarray, thresh_ratio: float = 0.06, back_ms: float = 1.0) -> np.ndarray:
    pk = float(np.max(np.abs(x)) + 1e-12)
    idx = np.where(np.abs(x) >= pk * thresh_ratio)[0]
    if len(idx) == 0:
        return x
    start = max(0, int(idx[0]) - int(round(back_ms * 0.001 * SR)))
    y = x[start:].copy()
    fi = min(len(y) // 4, max(2, int(round(0.7 * 0.001 * SR))))
    y[:fi] *= np.linspace(0.0, 1.0, fi)
    return y


def pitch_shift(x: np.ndarray, ratio: float) -> np.ndarray:
    """Crisp varispeed shift (ratio < 1.0 = heavier/deeper, ratio > 1.0 = tighter/sharper)."""
    if abs(ratio - 1.0) < 1e-4 or len(x) < 16:
        return x.copy()
    new_len = max(16, int(round(len(x) / ratio)))
    t_in = np.linspace(0.0, len(x) - 1, new_len, dtype=np.float64)
    return np.interp(t_in, np.arange(len(x), dtype=np.float64), x)


def norm_active_rms(x: np.ndarray, target_rms_db: float = -16.0, max_gain_db: float = 24.0) -> np.ndarray:
    pk = float(np.max(np.abs(x)) + 1e-12)
    mask = np.abs(x) >= pk * 0.08
    rms = float(np.sqrt(np.mean(x[mask] ** 2)) + 1e-12) if np.count_nonzero(mask) >= 64 else float(np.sqrt(np.mean(x * x)) + 1e-12)
    g_db = min(max_gain_db, target_rms_db - lin2db(rms))
    y = x * db(g_db)
    pk2 = float(np.max(np.abs(y)) + 1e-12)
    if pk2 > 1.35:
        y = np.tanh(y / 1.35) * 1.35
    return y


def S(key: str, t0: float = 0.0, t1: Optional[float] = None, pitch: float = 1.0,
      do_trim: bool = True, fi: float = 1.0, fo: float = 300.0) -> np.ndarray:
    x = load_mono(key)
    if t0 > 0.0 or t1 is not None:
        x = slice_s(x, t0, t1, fi_ms=fi, fo_ms=fo)
    if do_trim:
        x = trim_lead(x, thresh_ratio=0.06, back_ms=1.0)
    if abs(pitch - 1.0) > 1e-3:
        x = pitch_shift(x, pitch)
    return norm_active_rms(x, target_rms_db=-16.0)


def F(sig: np.ndarray, target_db: float = -16.0) -> np.ndarray:
    return norm_active_rms(sig, target_rms_db=target_db)


# ───────────────────────────────────────────────────────────────────────────
# Physical DSP Primitives (Zero Cartoon Chimes! Heavy Bronze / Sub / Shock)
# ───────────────────────────────────────────────────────────────────────────
def synth_sub_drop(
    f_start: float = 148.0,
    f_end: float = 33.0,
    dur_s: float = 0.58,
    sweep_tau: float = 0.068,
    decay_tau: float = 0.22,
    harm_2: float = 0.24,
    harm_3: float = 0.11,
    drive: float = 1.65,
) -> np.ndarray:
    n = int(round(dur_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    inst_f = f_end + (f_start - f_end) * np.exp(-t / sweep_tau)
    phase = 2.0 * math.pi * np.cumsum(inst_f) / SR
    sig = np.sin(phase) + harm_2 * np.sin(2.0 * phase + 0.35) + harm_3 * np.sin(3.0 * phase + 0.8)
    atk = np.clip(t / 0.0010, 0.0, 1.0)
    env = atk * np.exp(-t / decay_tau)
    fo = min(n // 3, int(0.11 * SR))
    env[-fo:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo)))
    y = np.tanh(sig * env * drive) / math.tanh(drive)
    return norm_active_rms(y, -16.0)


def synth_dark_bronze_modal(
    f_root: float = 110.0,
    dur_s: float = 1.65,
    decay_scale: float = 1.0,
    brightness: float = 0.65,
    seed: int = 101,
) -> np.ndarray:
    """Heavy cathedral cast-bronze war-bell / imperial anvil modal resonance.
    Uses minor-third & heavy bronze hum/prime/quint ratios (dark, authoritative, epic —
    NEVER bright cartoon fairy chime!)."""
    rng = np.random.default_rng(seed)
    n = int(round(dur_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    # Authentic heavy bronze church/war bell partial ratios (Hum, Prime, Dark Minor 3rd, Quint, Nominal, Superquint)
    modes = [
        (0.500, 0.68, 0.58 * decay_scale),
        (1.000, 1.00, 0.44 * decay_scale),
        (1.189, 0.72, 0.36 * decay_scale),  # Dark minor-third bronze tension!
        (1.498, 0.52 * brightness, 0.28 * decay_scale),
        (2.004, 0.45 * brightness, 0.22 * decay_scale),
        (2.512, 0.28 * brightness, 0.14 * decay_scale),
        (2.996, 0.20 * brightness, 0.11 * decay_scale),
        (4.022, 0.12 * brightness, 0.065 * decay_scale),
    ]
    y = np.zeros(n, dtype=np.float64)
    # Initial impact pitch bend (+3.5% settling down in 14 ms like heavy metal struck hard)
    bend = 1.0 + 0.035 * np.exp(-t / 0.014)
    for ratio, amp, tau in modes:
        f_inst = f_root * ratio * bend
        # Dual slightly detuned oscillators for rich organic cast-bronze beating (1.1-2.4 Hz)
        det = rng.uniform(0.8, 2.2)
        p1 = 2.0 * math.pi * np.cumsum(f_inst) / SR + rng.uniform(0, 6.28)
        p2 = 2.0 * math.pi * np.cumsum(f_inst + det) / SR + rng.uniform(0, 6.28)
        env = (1.0 - np.exp(-t / 0.0012)) * np.exp(-t / max(0.025, tau))
        y += amp * 0.5 * (np.sin(p1) + np.sin(p2)) * env
    # Subtle metallic clapper scrape transient at 0 ms
    clapper = bpf(rng.standard_normal(n), 900.0, 4800.0, order=3) * np.exp(-t / 0.018)
    y = np.tanh((y + clapper * 0.42) * 1.35)
    fo = min(n // 2, int(0.38 * SR))
    y[-fo:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo)))
    return norm_active_rms(y, -16.0)


def synth_shockwave_air_burst(dur_s: float = 0.95, peak_t: float = 0.025, seed: int = 77) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(round(dur_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    noise = rng.standard_normal(n)
    b1 = bpf(noise, 1300.0, 5800.0) * np.exp(-np.maximum(0.0, t - 0.000) / 0.055)
    b2 = bpf(noise, 450.0, 1900.0) * np.exp(-np.maximum(0.0, t - 0.014) / 0.125)
    b3 = bpf(noise, 130.0, 620.0) * np.exp(-np.maximum(0.0, t - 0.040) / 0.245)
    b4 = bpf(noise, 50.0, 220.0) * np.exp(-np.maximum(0.0, t - 0.075) / 0.360)
    atk = np.clip(t / max(0.0018, peak_t * 0.22), 0.0, 1.0)
    y = (b1 * 0.65 + b2 * 0.88 + b3 * 1.00 + b4 * 0.80) * atk
    fo = min(n // 2, int(0.28 * SR))
    y[-fo:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo)))
    return norm_active_rms(y, -16.0)


def synth_molten_spark_rain(dur_s: float = 1.45, density: float = 0.9965, seed: int = 303) -> np.ndarray:
    """Incandescent molten-gold shrapnel & fiery cinder crackle tail (gives crisp 4k-14k air!)."""
    rng = np.random.default_rng(seed)
    n = int(round(dur_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    # Dense sizzling ember spray
    crackle_imp = (rng.random(n) > density).astype(np.float64) * rng.uniform(0.35, 1.0, n)
    kern = np.exp(-np.arange(int(0.006 * SR)) / (0.0011 * SR))
    grains = np.convolve(crackle_imp, kern, mode="same")
    hi_sizz = bpf(rng.standard_normal(n), 3200.0, 13500.0, order=3)
    body_hiss = bpf(rng.standard_normal(n), 1800.0, 7500.0, order=2)
    env = (1.0 - np.exp(-t / 0.012)) * np.exp(-t / (dur_s * 0.38))
    y = (grains * hi_sizz * 2.4 + body_hiss * 0.32) * env
    fo = min(n // 2, int(0.35 * SR))
    y[-fo:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo)))
    return norm_active_rms(y, -16.0)


def synth_vacuum_pull(dur_s: float = 0.048, seed: int = 909) -> np.ndarray:
    """Razor-tight 48 ms inward vacuum suction leading into the execution detonation (03_C)."""
    rng = np.random.default_rng(seed)
    n = int(round(dur_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur_s  # 0 -> 1
    noise = bpf(rng.standard_normal(n), 280.0, 4200.0, order=2)
    # Rising pitch implosion sweep (180 -> 920 Hz) accelerating right into t=48ms boom!
    f_up = 180.0 + 740.0 * (u ** 2.4)
    ph = 2.0 * math.pi * np.cumsum(f_up) / SR
    env = (u ** 1.7) * (1.0 - np.clip((u - 0.92) / 0.08, 0.0, 1.0))
    y = (0.55 * noise + 0.45 * np.sin(ph)) * env
    return norm_active_rms(y, -16.0)


def stereo_epic_space(
    mono: np.ndarray,
    wet_db: float = -15.0,
    width: float = 0.34,
    hp_side_hz: float = 240.0,
) -> np.ndarray:
    """Rich cinematic stereo early-reflection space keeping <240 Hz rock-solid mono centered
    while mid/hi shockwave & molten bronze ring bloom grandly across L/R!"""
    taps_l = [(0.015, 0.50), (0.029, -0.40), (0.048, 0.33), (0.074, -0.25), (0.108, 0.17), (0.152, -0.11)]
    taps_r = [(0.019, -0.48), (0.034, 0.38), (0.055, -0.31), (0.083, 0.24), (0.119, -0.16), (0.165, 0.10)]
    pad = int(0.20 * SR)
    n = len(mono)
    src_er = lpf(hpf(mono, 140.0), 6500.0)
    wl = np.zeros(n + pad, dtype=np.float64)
    wr = np.zeros(n + pad, dtype=np.float64)
    for dt, g in taps_l:
        o = int(round(dt * SR))
        wl[o : o + n] += src_er * g
    for dt, g in taps_r:
        o = int(round(dt * SR))
        wr[o : o + n] += src_er * g
    wl, wr = wl[:n], wr[:n]
    # Subtle Haas high-mid shimmer for 1P stereo grandeur without hurting mono sum
    hf = hpf(mono, hp_side_hz, order=2)
    d = max(1, int(round(0.00055 * SR)))
    hf_d = np.zeros_like(hf)
    hf_d[d:] = hf[:-d]
    side = (hf - hf_d) * width * 0.35
    g_wet = db(wet_db)
    L = mono + wl * g_wet + side
    R = mono + wr * g_wet - side
    return np.stack([L, R], axis=1)


def master_epic_stereo(
    layers: List[Tuple[float, np.ndarray, float]],
    total_dur_s: float,
    space_wet_db: float = -15.5,
    width: float = 0.34,
    low_shelf_db: float = 1.2,
    lo_body_hz: float = 210.0,
    lo_body_db: float = 2.0,
    presence_hz: float = 1700.0,
    presence_db: float = 1.0,
    air_shelf_db: float = -0.8,
    drive: float = 1.22,
    target_punch_db: float = -9.6,
    punch_win_s: float = 0.50,
    ceil_db: float = -1.35,
    tail_taper_start_frac: float = 0.52,
    end_fade_ms: float = 420.0,
    do_trim_lead: bool = True,
) -> np.ndarray:
    n_out = int(round(total_dur_s * SR))
    max_end = n_out
    for off_s, sig, _ in layers:
        max_end = max(max_end, int(round(off_s * SR)) + len(sig))
    buf = np.zeros(max_end, dtype=np.float64)
    for off_s, sig, g_db in layers:
        i0 = max(0, int(round(off_s * SR)))
        buf[i0 : i0 + len(sig)] += sig * db(g_db)
    y = buf[:n_out].copy()

    # Mastering EQ: tight 28Hz sub floor + warm heavy 120-450Hz chest body + controlled crisp air (zero hiss!)
    y = hpf(y, 28.0, order=2)
    y = biquad_lowshelf(y, 105.0, low_shelf_db)
    y = biquad_peaking(y, lo_body_hz, 0.72, lo_body_db)
    y = biquad_peaking(y, presence_hz, 0.90, presence_db)
    y = biquad_highshelf(y, 4600.0, air_shelf_db)

    if do_trim_lead:
        y = trim_lead(y, thresh_ratio=0.05, back_ms=0.8)
        if len(y) < n_out:
            y = np.pad(y, (0, n_out - len(y)))
        else:
            y = y[:n_out]

    # Stereo expansion (keeps <260Hz strictly mono-centered for maximum sub & chest punch!)
    st = stereo_epic_space(y, wet_db=space_wet_db, width=width, hp_side_hz=260.0)

    # Organic natural tail decay so spectrogram dissolves smoothly into black silence (zero cutoff cliff!)
    t_arr = np.arange(len(st), dtype=np.float64) / SR
    t_start = total_dur_s * tail_taper_start_frac
    tail_mask = t_arr > t_start
    if np.any(tail_mask):
        u = (t_arr[tail_mask] - t_start) / max(0.05, total_dur_s - t_start)
        # Smooth raised-cosine + exponential release
        decay_curve = np.exp(-2.1 * u) * (0.5 * (1.0 + np.cos(math.pi * np.clip((u - 0.35) / 0.65, 0.0, 1.0))))
        st[tail_mask, :] *= decay_curve[:, None]

    # Transparent dynamic bus punch: preserves sharp 0-60ms transient crest while keeping
    # 0.5s explosive body right at target_punch_db (-9.3..-10.2 dBFS) and total RMS ~ -14.5 dBFS!
    nw = min(len(st), int(round(punch_win_s * SR)))
    mono_w = st[:nw].mean(axis=1)
    rms_w = float(np.sqrt(np.mean(mono_w * mono_w)) + 1e-12)
    st = st * (db(target_punch_db) / rms_w)

    # Gentle knee soft-clip above 0.48 (lifts perceived punch +2.5 dB without brickwall flat-top!)
    d = max(1.08, min(drive, 1.48))
    knee = 0.48
    ab = np.abs(st)
    st = np.where(
        ab <= knee,
        st,
        np.sign(st) * (knee + (1.0 - knee) * np.tanh((ab - knee) * d / (1.0 - knee))),
    )

    # Final cosine safety fade-out
    fo = min(len(st) // 2, int(round(end_fade_ms * 0.001 * SR)))
    if fo > 1:
        fade = 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo)))
        st[-fo:, :] *= fade[:, None]

    # Exact true-peak ceiling
    pk = float(np.max(np.abs(st)) + 1e-12)
    st = st * (db(ceil_db) / pk)
    return st.astype(np.float32)


def analyze_metrics(st: np.ndarray) -> Dict[str, float]:
    mono = st.mean(axis=1).astype(np.float64) if st.ndim > 1 else st.astype(np.float64)
    dur = len(mono) / SR
    pk = float(np.max(np.abs(st)) + 1e-12)
    rms = float(np.sqrt(np.mean(mono * mono)) + 1e-12)
    n500 = min(len(mono), int(0.50 * SR))
    punch500 = float(np.sqrt(np.mean(mono[:n500] ** 2)) + 1e-12)
    above = np.where(np.abs(mono) >= float(np.max(np.abs(mono)) + 1e-12) * 0.08)[0]
    lead_ms = float(above[0] / SR * 1000.0) if len(above) else dur * 1000.0

    # 4-band distribution matching ue5-audio-workflow V4.5 (Sub 20-120 / Lo 120-500 / Mid 500-4k / Hi 4k-20k)
    freqs, psd = signal.welch(mono, SR, nperseg=min(4096, len(mono)))
    tot = float(np.sum(psd) + 1e-20)
    b_sub = float(np.sum(psd[(freqs >= 20) & (freqs < 120)]) / tot * 100.0)
    b_lo  = float(np.sum(psd[(freqs >= 120) & (freqs < 500)]) / tot * 100.0)
    b_mid = float(np.sum(psd[(freqs >= 500) & (freqs < 4000)]) / tot * 100.0)
    b_hi  = float(np.sum(psd[(freqs >= 4000) & (freqs <= 20000)]) / tot * 100.0)

    if st.ndim > 1:
        l, r = st[:, 0].astype(np.float64), st[:, 1].astype(np.float64)
        corr = float(np.dot(l, r) / (np.linalg.norm(l) * np.linalg.norm(r) + 1e-12))
    else:
        corr = 1.0
    clipped = int(np.sum(np.abs(st) >= 0.999))
    return {
        "dur_s": round(dur, 2),
        "lead_ms": round(lead_ms, 2),
        "pk_dbfs": round(lin2db(pk), 2),
        "rms_dbfs": round(lin2db(rms), 2),
        "punch500_dbfs": round(lin2db(punch500), 2),
        "crest_db": round(lin2db(pk / rms), 2),
        "sub_pct": round(b_sub, 1),
        "lo_pct": round(b_lo, 1),
        "mid_pct": round(b_mid, 1),
        "hi_pct": round(b_hi, 1),
        "stereo_corr": round(corr, 3),
        "clipped": clipped,
    }


# ═══════════════════════════════════════════════════════════════════════════
# CATEGORY 1 — 射击出金色子弹 (01_Launch): Standalone Epic .50 AE Golden Shot
# Target: Sub 35-44% | Lo 22-30% | Mid 20-28% | Hi 7-13% | RMS -14..-15.5 | p500 -9.4..-10.5
# ═══════════════════════════════════════════════════════════════════════════
def build_launch_a() -> np.ndarray:
    """01_A 君王重炮·烈阳贯膛 (Sovereign Cannon):
    Heavy overpressure .50 AE artillery blast + seismic chest drop + molten flash
    + dark royal bronze barrel resonance (NOT fairy chime!)."""
    return master_epic_stereo(
        [
            (0.000, S("de50_last", 0.018, 1.32, pitch=0.91, fo=420.0), 2.4),
            (0.000, F(bpf(S("xm108", 0.0, 1.18, pitch=0.92, fo=380.0), 55.0, 3200.0)), 1.4),
            (0.000, F(hpf(S("m84x", 0.0, 0.98, pitch=1.00, fo=340.0), 320.0)), 1.8),
            (0.000, synth_sub_drop(140.0, 34.0, dur_s=0.48, sweep_tau=0.052, decay_tau=0.18, drive=1.55), 0.2),
            (0.002, F(bpf(S("fb_comb", 0.0, 0.92, pitch=0.88, fo=360.0), 130.0, 520.0)), -0.8),
            (0.001, F(bpf(S("m440_ign", 0.0, 0.42, pitch=0.96, fo=220.0), 2400.0, 13000.0)), -3.0),
            (0.004, F(bpf(synth_dark_bronze_modal(146.8, dur_s=1.22, decay_scale=0.68, brightness=0.70, seed=11), 120.0, 2600.0)), -3.2),
            (0.006, F(bpf(S("bell_ring", 0.0, 1.25, pitch=1.08, fo=420.0), 110.0, 950.0)), -6.0),
            (0.016, F(bpf(S("p2_tear", 0.020, 0.52, pitch=1.06, fo=220.0), 1400.0, 9200.0)), -5.5),
            (0.022, synth_molten_spark_rain(dur_s=0.98, density=0.9964, seed=101), -8.8),
        ],
        total_dur_s=1.38,
        space_wet_db=-15.5,
        width=0.36,
        low_shelf_db=0.4,
        lo_body_hz=210.0,
        lo_body_db=0.2,
        presence_hz=1900.0,
        presence_db=2.2,
        air_shelf_db=1.5,
        drive=1.42,
        target_punch_db=-9.4,
        punch_win_s=0.45,
        ceil_db=-1.35,
        tail_taper_start_frac=0.52,
        end_fade_ms=380.0,
    )


def build_launch_b() -> np.ndarray:
    """01_B 熔金铁砧·重锤破膛 (Molten Anvil Blast):
    Raw forged-steel war-hammer slam fused with .50 AE blast + tungsten anvil ring + fiery shock blast."""
    return master_epic_stereo(
        [
            (0.000, S("de50_last", 0.018, 1.22, pitch=0.89, fo=380.0), 2.2),
            (0.000, F(hpf(S("forge_ham", 0.115, 0.78, pitch=0.84, do_trim=True, fo=280.0), 200.0)), 1.8),
            (0.000, F(hpf(S("sb_fist", 0.0, 0.85, pitch=0.90, fo=280.0), 280.0)), 1.2),
            (0.000, synth_sub_drop(152.0, 35.0, dur_s=0.46, sweep_tau=0.048, decay_tau=0.17, harm_2=0.30, drive=1.62), 0.2),
            (0.002, F(bpf(S("hp_siege", 0.0, 0.90, pitch=0.92, fo=320.0), 90.0, 3200.0)), 0.0),
            (0.006, F(bpf(S("sh_shock", 0.0, 0.62, pitch=0.84, fo=240.0), 100.0, 2200.0)), -1.8),
            (0.004, F(bpf(S("fb_comb", 0.0, 0.92, pitch=0.86, fo=340.0), 130.0, 600.0)), -0.6),
            (0.001, F(bpf(S("m440_ign", 0.0, 0.38, pitch=1.06, fo=190.0), 2600.0, 13000.0)), -3.0),
            (0.004, F(bpf(synth_dark_bronze_modal(174.6, dur_s=1.08, decay_scale=0.56, brightness=0.80, seed=22), 160.0, 3800.0)), -4.5),
            (0.018, synth_molten_spark_rain(dur_s=0.92, density=0.9964, seed=202), -9.2),
        ],
        total_dur_s=1.30,
        space_wet_db=-15.8,
        width=0.34,
        low_shelf_db=0.4,
        lo_body_hz=210.0,
        lo_body_db=0.4,
        presence_hz=2100.0,
        presence_db=2.2,
        air_shelf_db=1.6,
        drive=1.44,
        target_punch_db=-9.3,
        punch_win_s=0.45,
        ceil_db=-1.35,
        tail_taper_start_frac=0.50,
        end_fade_ms=360.0,
    )


def build_launch_c() -> np.ndarray:
    """01_C 裁决天雷·金焰咆哮 (Thunder Pyre Roar):
    Sky-splitting thunderclap .50 hand-cannon + pressurized molten gold pyre roar tail."""
    return master_epic_stereo(
        [
            (0.000, S("de50_last", 0.018, 1.40, pitch=0.90, fo=440.0), 1.8),
            (0.000, F(hpf(S("m84x", 0.0, 1.15, pitch=0.95, fo=380.0), 260.0)), 2.2),
            (0.000, F(lpf(S("fb_pres", 0.0, 0.95, pitch=0.92, fo=320.0), 190.0)), -1.4),
            (0.000, synth_sub_drop(158.0, 32.0, dur_s=0.54, sweep_tau=0.058, decay_tau=0.20, drive=1.58), -0.2),
            (0.003, F(bpf(S("ft_cast", 0.02, 1.22, pitch=1.04, fo=420.0), 180.0, 4800.0)), -1.4),
            (0.001, F(bpf(S("m440_ign", 0.0, 0.45, pitch=0.94, fo=220.0), 2400.0, 13000.0)), -2.8),
            (0.010, F(bpf(S("th1", 0.56, 1.98, pitch=0.94, do_trim=False, fi=8.0, fo=500.0), 65.0, 1100.0)), -0.8),
            (0.048, synth_shockwave_air_burst(dur_s=0.88, peak_t=0.022, seed=33), -3.5),
            (0.015, synth_molten_spark_rain(dur_s=1.15, density=0.9964, seed=303), -8.2),
        ],
        total_dur_s=1.50,
        space_wet_db=-14.5,
        width=0.38,
        low_shelf_db=0.2,
        lo_body_hz=200.0,
        lo_body_db=0.4,
        presence_hz=1800.0,
        presence_db=2.2,
        air_shelf_db=1.6,
        drive=1.42,
        target_punch_db=-9.3,
        punch_win_s=0.45,
        ceil_db=-1.35,
        tail_taper_start_frac=0.50,
        end_fade_ms=420.0,
    )


# ═══════════════════════════════════════════════════════════════════════════
# CATEGORY 2 — 金色子弹命中/嵌入怪物 (02_EmbedHit): Heavy Armor-Piercing Lock
# Target: Sub 28-38% | Lo 24-32% | Mid 24-34% | Hi 6-12% | RMS -13.5..-15.2
# ═══════════════════════════════════════════════════════════════════════════
def build_embed_a() -> np.ndarray:
    """02_A 熔金穿甲·重钉锁死 (Gold Spike Impale):
    0ms brutal metal-and-flesh penetration crunch + heavy sub-thud + dark locked bronze stake."""
    return master_epic_stereo(
        [
            (0.000, F(hpf(S("imp_met0", 0.0, 0.27, pitch=0.84, fo=90.0), 450.0)), 1.6),
            (0.000, F(bpf(S("imp_flesh", 0.0, 0.12, pitch=0.82, fo=35.0), 280.0, 7500.0)), 1.0),
            (0.000, F(bpf(S("sb_chg", 0.0, 0.72, pitch=0.90, fo=260.0), 100.0, 2400.0)), 1.8),
            (0.000, synth_sub_drop(128.0, 38.0, dur_s=0.40, sweep_tau=0.040, decay_tau=0.15, drive=1.55), 0.8),
            (0.004, F(hpf(S("forge_ham", 0.115, 0.78, pitch=0.78, do_trim=True, fo=280.0), 160.0)), 1.4),
            (0.005, F(bpf(synth_dark_bronze_modal(146.8, dur_s=0.84, decay_scale=0.52, brightness=0.68, seed=41), 115.0, 2600.0)), -2.2),
            (0.006, F(bpf(S("m440_ign", 0.0, 0.34, pitch=1.10, fo=180.0), 2800.0, 13000.0)), -3.6),
        ],
        total_dur_s=0.90,
        space_wet_db=-16.5,
        width=0.28,
        low_shelf_db=1.0,
        lo_body_hz=200.0,
        lo_body_db=0.8,
        presence_hz=2000.0,
        presence_db=1.6,
        air_shelf_db=1.6,
        drive=1.40,
        target_punch_db=-9.6,
        punch_win_s=0.40,
        ceil_db=-1.35,
        tail_taper_start_frac=0.50,
        end_fade_ms=300.0,
    )


def build_embed_b() -> np.ndarray:
    """02_B 王权烙印·深钟震锚 (Sovereign Brand Toll):
    Heavy shield-break impact + molten sear + solemn dark cathedral war-bell death-mark seal."""
    return master_epic_stereo(
        [
            (0.000, F(bpf(S("sh_boss", 0.0, 0.50, pitch=0.86, fo=200.0), 80.0, 2400.0)), 1.4),
            (0.000, F(hpf(S("sh_guard", 0.0, 0.65, pitch=0.92, fo=250.0), 400.0)), 1.4),
            (0.000, F(hpf(S("stone_a", 0.0, 0.50, pitch=1.08, fo=220.0), 900.0)), -0.6),
            (0.000, synth_sub_drop(122.0, 37.0, dur_s=0.42, sweep_tau=0.045, decay_tau=0.16, drive=1.48), -0.4),
            (0.003, F(bpf(synth_dark_bronze_modal(130.8, dur_s=0.96, decay_scale=0.62, brightness=0.78, seed=52), 105.0, 3200.0)), -0.4),
            (0.004, F(bpf(S("bell_ring", 0.0, 0.95, pitch=0.94, fo=380.0), 85.0, 1000.0)), -4.2),
            (0.005, F(bpf(S("m440_ign", 0.0, 0.38, pitch=1.02, fo=200.0), 2600.0, 13000.0)), -3.0),
        ],
        total_dur_s=1.00,
        space_wet_db=-15.2,
        width=0.35,
        low_shelf_db=0.4,
        lo_body_hz=195.0,
        lo_body_db=0.0,
        presence_hz=1850.0,
        presence_db=2.0,
        air_shelf_db=1.8,
        drive=1.38,
        target_punch_db=-9.7,
        punch_win_s=0.42,
        ceil_db=-1.35,
        tail_taper_start_frac=0.50,
        end_fade_ms=340.0,
    )


def build_embed_c() -> np.ndarray:
    """02_C 震心重楔·聚能蓄爆 (Seismic Core Lock):
    Concussive shock-thump + steel wedge clamp + ominous pressurized molten hum telegraphing the bomb."""
    return master_epic_stereo(
        [
            (0.000, F(hpf(S("imp_met1", 0.0, 0.26, pitch=0.92, fo=90.0), 650.0)), 2.4),
            (0.000, F(bpf(S("sh_parry", 0.0, 0.35, pitch=0.82, fo=130.0), 140.0, 4800.0)), 1.8),
            (0.000, F(bpf(S("hp_snap", 0.0, 0.55, pitch=0.96, fo=220.0), 180.0, 6200.0)), 1.2),
            (0.000, F(lpf(S("p3_boom3", 0.0, 0.65, pitch=0.95, fo=260.0), 150.0)), -3.2),
            (0.000, synth_sub_drop(142.0, 36.0, dur_s=0.42, sweep_tau=0.042, decay_tau=0.16, drive=1.52), -0.6),
            (0.002, F(bpf(S("m440_ign", 0.0, 0.36, pitch=1.08, fo=180.0), 2800.0, 13000.0)), -3.4),
            (0.014, F(bpf(S("astral_ig", 0.0, 0.58, pitch=0.80, fo=280.0), 85.0, 1400.0)), -3.0),
            (0.012, F(bpf(S("fb_comb", 0.0, 0.92, pitch=0.88, fo=420.0), 150.0, 2600.0)), -2.6),
            (0.008, synth_molten_spark_rain(dur_s=0.84, density=0.9956, seed=63), -6.8),
        ],
        total_dur_s=0.98,
        space_wet_db=-16.0,
        width=0.32,
        low_shelf_db=0.0,
        lo_body_hz=210.0,
        lo_body_db=0.2,
        presence_hz=2200.0,
        presence_db=2.4,
        air_shelf_db=2.0,
        drive=1.40,
        target_punch_db=-9.7,
        punch_win_s=0.42,
        ceil_db=-1.35,
        tail_taper_start_frac=0.48,
        end_fade_ms=340.0,
    )


# ═══════════════════════════════════════════════════════════════════════════
# CATEGORY 3 — 最后金色子弹结算/引爆 (03_SettlementDetonate): V4.5 Epic Gate
# Target: Sub 38-48% | Lo 22-28% | Mid 20-28% | Hi 7-13% | RMS -14..-15.5 | p500 -9..-10
# ═══════════════════════════════════════════════════════════════════════════
def build_detonate_a() -> np.ndarray:
    """03_A 君王裁决·烈阳天爆 (Sovereign Solar Burst):
    0ms colossal shockwave detonation + molten golden pillar eruption + monumental dark bronze
    cathedral war-bell toll + 72ms secondary radial blast + smooth ember/thunder decay."""
    return master_epic_stereo(
        [
            (0.000, S("xm108", 0.0, 2.05, pitch=0.86, fo=520.0), 1.4),
            (0.000, F(hpf(S("m84x", 0.0, 1.90, pitch=0.92, fo=500.0), 240.0)), 2.6),
            (0.000, F(bpf(S("cw_slam", 0.0, 1.85, pitch=0.92, fo=480.0), 90.0, 2400.0)), 0.8),
            (0.000, synth_sub_drop(152.0, 31.0, dur_s=0.62, sweep_tau=0.068, decay_tau=0.24, drive=1.58), -0.4),
            (0.002, F(bpf(S("meteor_l", 0.040, 1.75, pitch=0.92, do_trim=True, fo=480.0), 85.0, 1800.0)), -0.8),
            (0.002, F(bpf(S("fb_comb", 0.0, 1.25, pitch=0.86, fo=440.0), 130.0, 560.0)), 0.4),
            (0.001, F(bpf(S("m440_ign", 0.0, 0.58, pitch=0.92, fo=280.0), 2400.0, 13000.0)), -2.6),
            (0.004, F(hpf(S("stone_a", 0.0, 1.15, pitch=0.92, fo=380.0), 550.0)), 0.4),
            (0.008, F(bpf(synth_dark_bronze_modal(110.0, dur_s=2.05, decay_scale=1.02, brightness=0.72, seed=71), 95.0, 2200.0)), -1.4),
            (0.012, F(bpf(S("bell_ring", 0.0, 1.95, pitch=0.88, fo=550.0), 80.0, 650.0)), -4.2),
            (0.072, F(bpf(S("sh_shock", 0.0, 0.65, pitch=0.76, fo=280.0), 85.0, 2000.0)), 0.0),
            (0.068, synth_shockwave_air_burst(dur_s=1.00, peak_t=0.024, seed=72), -1.8),
            (0.095, F(bpf(S("th2", 0.72, 2.75, pitch=0.90, do_trim=False, fi=30.0, fo=600.0), 65.0, 480.0)), -2.8),
            (0.040, F(hpf(S("fb_emb", 0.14, 1.20, pitch=0.96, do_trim=False, fi=15.0, fo=420.0), 2600.0)), -4.8),
            (0.030, synth_molten_spark_rain(dur_s=1.65, density=0.9960, seed=73), -7.2),
        ],
        total_dur_s=2.22,
        space_wet_db=-14.2,
        width=0.40,
        low_shelf_db=0.0,
        lo_body_hz=205.0,
        lo_body_db=0.4,
        presence_hz=1800.0,
        presence_db=2.8,
        air_shelf_db=2.6,
        drive=1.48,
        target_punch_db=-8.0,
        punch_win_s=0.50,
        ceil_db=-1.35,
        tail_taper_start_frac=0.56,
        end_fade_ms=480.0,
    )


def build_detonate_b() -> np.ndarray:
    """03_B 炮火裂穹·超重核震 (Cataclysm Thunder Boom):
    Pure blockbuster AAA artillery/ordnance devastation — dual seismic shockwaves, shattered armor/stone,
    sky-splitting thunderclap & fiery shrapnel tail. Maximum visceral heaviness."""
    return master_epic_stereo(
        [
            (0.000, S("xm108", 0.0, 2.15, pitch=0.84, fo=520.0), 1.8),
            (0.000, F(hpf(S("m84x", 0.0, 2.05, pitch=0.90, fo=520.0), 220.0)), 2.8),
            (0.000, F(lpf(S("treb_imp", 0.0, 1.15, pitch=0.82, fo=380.0), 340.0)), -0.2),
            (0.000, F(hpf(S("sb_fist", 0.0, 1.05, pitch=0.86, fo=340.0), 320.0)), 1.6),
            (0.000, synth_sub_drop(148.0, 29.0, dur_s=0.65, sweep_tau=0.062, decay_tau=0.25, drive=1.62), -0.4),
            (0.002, F(bpf(S("fb_comb", 0.0, 1.25, pitch=0.82, fo=440.0), 120.0, 500.0)), 0.8),
            (0.004, F(hpf(S("stone_b", 0.0, 1.35, pitch=0.90, fo=420.0), 420.0)), 1.0),
            (0.001, F(bpf(S("m440_ign", 0.0, 0.55, pitch=0.96, fo=260.0), 2400.0, 13500.0)), -2.2),
            (0.082, synth_sub_drop(92.0, 30.0, dur_s=0.58, sweep_tau=0.085, decay_tau=0.24, drive=1.45), -2.6),
            (0.075, F(bpf(S("sh_shock", 0.0, 0.65, pitch=0.72, fo=280.0), 75.0, 1900.0)), 0.8),
            (0.056, synth_shockwave_air_burst(dur_s=1.08, peak_t=0.020, seed=82), -0.8),
            (0.042, F(bpf(S("th1", 0.56, 2.65, pitch=0.90, do_trim=False, fi=14.0, fo=580.0), 65.0, 800.0)), -0.8),
            (0.135, F(bpf(S("th2", 0.72, 2.85, pitch=0.86, do_trim=False, fi=40.0, fo=600.0), 55.0, 440.0)), -2.4),
            (0.035, synth_molten_spark_rain(dur_s=1.65, density=0.9960, seed=83), -6.2),
        ],
        total_dur_s=2.28,
        space_wet_db=-14.0,
        width=0.40,
        low_shelf_db=0.2,
        lo_body_hz=200.0,
        lo_body_db=0.6,
        presence_hz=1850.0,
        presence_db=2.8,
        air_shelf_db=2.5,
        drive=1.48,
        target_punch_db=-8.0,
        punch_win_s=0.50,
        ceil_db=-1.35,
        tail_taper_start_frac=0.56,
        end_fade_ms=480.0,
    )


def build_detonate_c() -> np.ndarray:
    """03_C 帝王处决·双段坍爆 (Imperial Execution Collapse):
    Iconic blockbuster two-stage execution rhythm:
      0–18 ms -> Razor-crisp golden-core fracture snap (-5 dB sharp crack)
     18–54 ms -> Dramatic brief vacuum-implosion dip & rising suction rush!
     54 ms    -> CATACLYSMIC molten furnace detonation + imperial bronze gong + molten gold shatter!"""
    n_s1 = int(0.056 * SR)
    s1 = np.zeros(n_s1, dtype=np.float64)
    snap1 = F(bpf(S("sh_guard", 0.0, 0.045, pitch=1.18, fo=22.0), 750.0, 8500.0))
    snap2 = F(bpf(S("imp_met1", 0.0, 0.036, pitch=0.95, fo=18.0), 600.0, 9000.0))
    snap_env = np.exp(-np.arange(len(snap1)) / (0.0075 * SR))
    s1[: len(snap1)] += snap1 * snap_env * db(-3.5)
    s1[: len(snap2)] += snap2 * np.exp(-np.arange(len(snap2)) / (0.006 * SR)) * db(-3.8)
    vac = synth_vacuum_pull(dur_s=0.038, seed=91)
    i_v = int(0.016 * SR)
    s1[i_v : i_v + len(vac)] += vac * db(-6.0)

    return master_epic_stereo(
        [
            (0.000, s1, 0.0),
            (0.054, S("xm108", 0.0, 2.05, pitch=0.84, fo=500.0), 2.4),
            (0.054, F(hpf(S("m84x", 0.0, 1.95, pitch=0.90, fo=500.0), 220.0)), 2.6),
            (0.054, F(bpf(S("cw_slam", 0.0, 1.90, pitch=0.88, fo=480.0), 85.0, 2200.0)), 1.4),
            (0.054, synth_sub_drop(160.0, 29.0, dur_s=0.68, sweep_tau=0.064, decay_tau=0.26, drive=1.66), 1.6),
            (0.055, F(bpf(S("fb_comb", 0.0, 1.25, pitch=0.84, fo=450.0), 120.0, 520.0)), 0.0),
            (0.056, F(bpf(S("ft_end", 0.12, 1.75, pitch=0.90, do_trim=False, fi=8.0, fo=480.0), 140.0, 3800.0)), -0.6),
            (0.058, F(bpf(synth_dark_bronze_modal(98.0, dur_s=1.95, decay_scale=1.08, brightness=0.70, seed=92), 75.0, 2100.0)), -1.2),
            (0.055, F(bpf(S("m440_ign", 0.0, 0.52, pitch=0.92, fo=250.0), 2500.0, 13500.0)), -2.6),
            (0.060, F(bpf(S("crys_shat", 0.0, 1.05, pitch=0.86, fo=400.0), 2600.0, 11500.0)), -4.5),
            (0.060, F(hpf(S("stone_a", 0.0, 1.10, pitch=0.92, fo=380.0), 520.0)), 0.4),
            (0.118, synth_shockwave_air_burst(dur_s=1.00, peak_t=0.022, seed=93), -1.2),
            (0.140, F(bpf(S("th2", 0.72, 2.75, pitch=0.88, do_trim=False, fi=35.0, fo=580.0), 55.0, 480.0)), -2.6),
            (0.070, synth_molten_spark_rain(dur_s=1.60, density=0.9958, seed=94), -6.8),
        ],
        total_dur_s=2.20,
        space_wet_db=-14.2,
        width=0.40,
        low_shelf_db=1.6,
        lo_body_hz=210.0,
        lo_body_db=-0.6,
        presence_hz=1850.0,
        presence_db=2.2,
        air_shelf_db=1.8,
        drive=1.48,
        target_punch_db=-8.0,
        punch_win_s=0.52,
        ceil_db=-1.35,
        tail_taper_start_frac=0.56,
        end_fade_ms=480.0,
        do_trim_lead=True,
    )


def render_qa_sheets(groups: List[Tuple[str, str, List[Tuple[str, str, np.ndarray, Dict[str, float]]]]]) -> List[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    saved: List[Path] = []
    # Single comprehensive high-res 3x3+3 QA board (actually 1 crisp 12-row or 3 separate category boards?
    # Let's render 1 unified 9-candidate tall crisp board so user & agent see all 9 waveforms & spectrograms at a glance!)
    fig, axes = plt.subplots(9, 2, figsize=(16.5, 21.5), dpi=125, gridspec_kw={"width_ratios": [1.0, 1.38]})
    fig.patch.set_facecolor("#0f1218")
    fig.suptitle(
        "Desert Eagle「金色子弹 Golden Bullet」Epic SFX Overhaul — 3×3 Candidates Acoustic QC (48 kHz / 24-bit Stereo)",
        color="#fde68a", fontsize=14.5, fontweight="bold", y=0.992,
    )

    cat_colors = {"01": "#f59e0b", "02": "#fb7185", "03": "#38bdf8"}
    r = 0
    for cat_code, cat_title, rows in groups:
        max_t = max(m["dur_s"] for _, _, _, m in rows) + 0.05
        for fname, label, st, m in rows:
            ax_w, ax_s = axes[r]
            r += 1
            for ax in (ax_w, ax_s):
                ax.set_facecolor("#161b24")
                ax.tick_params(colors="#cbd5e1", labelsize=8)
                for sp in ax.spines.values():
                    sp.set_color("#334155")

            mono = st.mean(axis=1)
            t = np.arange(len(mono)) / SR
            ax_w.plot(t, mono, color=cat_colors[cat_code], linewidth=0.55, alpha=0.94)
            ax_w.axhline(0.0, color="#475569", linewidth=0.45)
            ax_w.set_xlim(0.0, max_t)
            ax_w.set_ylim(-1.06, 1.06)
            ax_w.set_title(
                f"[{cat_title}] {label}  ({fname})\n"
                f"dur={m['dur_s']:.2f}s | lead={m['lead_ms']:.1f}ms | pk={m['pk_dbfs']:+.2f}dB | rms={m['rms_dbfs']:+.1f}dB | punch500={m['punch500_dbfs']:+.1f}dB | corr={m['stereo_corr']:.2f}",
                color="#f8fafc", fontsize=8.8, loc="left", pad=3,
            )
            ax_w.set_ylabel("Amp", color="#94a3b8", fontsize=7.5)

            f_sp, t_sp, Sxx = signal.spectrogram(mono, SR, window="hann", nperseg=1024, noverlap=768)
            Sdb = 10.0 * np.log10(Sxx + 1e-12)
            vmax = float(np.max(Sdb))
            ax_s.pcolormesh(t_sp, f_sp, Sdb, shading="gouraud", cmap="inferno", vmin=vmax - 68.0, vmax=vmax)
            ax_s.set_yscale("log")
            ax_s.set_ylim(25.0, 16000.0)
            ax_s.set_xlim(0.0, max_t)
            ax_s.set_ylabel("Hz", color="#94a3b8", fontsize=7.5)
            ax_s.set_title(
                f"Sub(20-120Hz) {m['sub_pct']:4.1f}% | Lo(120-500Hz) {m['lo_pct']:4.1f}% | Mid(0.5-4kHz) {m['mid_pct']:4.1f}% | Hi(4-20kHz) {m['hi_pct']:4.1f}% | clip={m['clipped']}",
                color="#fef08a", fontsize=8.4, loc="left", pad=3,
            )
            if r == 9:
                ax_w.set_xlabel("Time (s)", color="#94a3b8", fontsize=8.5)
                ax_s.set_xlabel("Time (s)", color="#94a3b8", fontsize=8.5)

    plt.tight_layout(rect=[0, 0, 1, 0.982])
    out_rev = REV_DIR / "GoldenBulletSFX_9Candidates_QA.png"
    out_art = ART_DIR / "GoldenBulletSFX_9Candidates_QA.png"
    fig.savefig(str(out_rev), facecolor=fig.get_facecolor())
    fig.savefig(str(out_art), facecolor=fig.get_facecolor())
    plt.close(fig)
    saved.extend([out_rev, out_art])
    print(f"QA_SHEET_SAVED: {out_rev}")
    return saved


def to_stereo(x: np.ndarray, target_peak_db: float = -2.0) -> np.ndarray:
    pk = float(np.max(np.abs(x)) + 1e-12)
    y = x * (db(target_peak_db) / pk)
    return np.stack([y, y], axis=1).astype(np.float32)


def make_compare_strip(old_st: np.ndarray, cands: List[np.ndarray], gap_s: float = 1.05) -> Tuple[np.ndarray, Dict[str, float]]:
    gap = np.zeros((int(round(gap_s * SR)), 2), dtype=np.float32)
    parts = [old_st, gap]
    cues: Dict[str, float] = {"OLD_Baseline": 0.0}
    cur = len(old_st) / SR + gap_s
    for idx, c in enumerate(cands):
        cues[["A", "B", "C"][idx]] = round(cur, 2)
        parts.append(c)
        cur += len(c) / SR
        parts.append(gap)
        cur += gap_s
    return np.concatenate(parts, axis=0), cues


def make_combo_clip(launch: np.ndarray, embed: np.ndarray, detonate: np.ndarray) -> np.ndarray:
    """In-game combat rhythm preview: Launch (0.00s) -> Bullet Embed Hit (0.14s) -> Settlement Detonation (1.35s)."""
    t_embed = 0.14
    t_det = 1.35
    total_n = int(round((t_det + len(detonate) / SR + 0.15) * SR))
    buf = np.zeros((total_n, 2), dtype=np.float64)
    buf[: len(launch)] += launch.astype(np.float64) * db(-0.5)
    i1 = int(round(t_embed * SR))
    buf[i1 : i1 + len(embed)] += embed.astype(np.float64) * db(-1.0)
    i2 = int(round(t_det * SR))
    buf[i2 : i2 + len(detonate)] += detonate.astype(np.float64)
    pk = float(np.max(np.abs(buf)) + 1e-12)
    if pk > db(-1.2):
        buf *= db(-1.2) / pk
    return buf.astype(np.float32)


def main() -> None:
    specs = [
        ("01", "射击出金色子弹 Launch", [
            ("01_Launch_A_SovereignCannon.wav",  "A. 君王重炮·烈阳贯膛 (Sovereign Cannon)",  build_launch_a),
            ("01_Launch_B_MoltenAnvilBlast.wav", "B. 熔金铁砧·重锤破膛 (Molten Anvil Blast)", build_launch_b),
            ("01_Launch_C_ThunderPyreRoar.wav",  "C. 裁决天雷·金焰咆哮 (Thunder Pyre Roar)",  build_launch_c),
        ]),
        ("02", "金色子弹命中嵌入 EmbedHit", [
            ("02_EmbedHit_A_GoldSpikeImpale.wav",    "A. 熔金穿甲·重钉锁死 (Gold Spike Impale)",    build_embed_a),
            ("02_EmbedHit_B_SovereignBrandToll.wav", "B. 王权烙印·深钟震锚 (Sovereign Brand Toll)", build_embed_b),
            ("02_EmbedHit_C_SeismicCoreLock.wav",    "C. 震心重楔·聚能蓄爆 (Seismic Core Lock)",    build_embed_c),
        ]),
        ("03", "金色子弹结算引爆 Detonate", [
            ("03_Detonate_A_SovereignSolarBurst.wav",       "A. 君王裁决·烈阳天爆 (Sovereign Solar Burst)",       build_detonate_a),
            ("03_Detonate_B_CataclysmThunderBoom.wav",      "B. 炮火裂穹·超重核震 (Cataclysm Thunder Boom)",      build_detonate_b),
            ("03_Detonate_C_ImperialExecutionCollapse.wav", "C. 帝王处决·双段坍爆 (Imperial Execution Collapse)", build_detonate_c),
        ]),
    ]

    qa_groups = []
    manifest_cands = []
    cat_audio: Dict[str, List[np.ndarray]] = {"01": [], "02": [], "03": []}

    for cat_code, cat_title, items in specs:
        rows = []
        print(f"\n=== {cat_code} {cat_title} ===")
        for fname, label, fn in items:
            st = fn()
            out_p = CAND_DIR / fname
            sf.write(str(out_p), st, SR, subtype="PCM_24")
            m = analyze_metrics(st)
            rows.append((fname, label, st, m))
            cat_audio[cat_code].append(st)
            manifest_cands.append({
                "category": cat_code,
                "filename": fname,
                "path": str(out_p),
                "label": label,
                "metrics": m,
                "bytes": out_p.stat().st_size,
                "sha256": sha256_file(out_p),
            })
            print(
                f"  {fname:44s} | dur={m['dur_s']:4.2f}s lead={m['lead_ms']:4.1f}ms "
                f"| pk={m['pk_dbfs']:+5.2f} rms={m['rms_dbfs']:+5.1f} p500={m['punch500_dbfs']:+5.1f} "
                f"| Sub={m['sub_pct']:4.1f}% Lo={m['lo_pct']:4.1f}% Mid={m['mid_pct']:4.1f}% Hi={m['hi_pct']:4.1f}% "
                f"| corr={m['stereo_corr']:.2f} clip={m['clipped']}"
            )
        qa_groups.append((cat_code, cat_title, rows))

    # Build A/B comparison strips (Old Baseline -> A -> B -> C)
    old_launch = to_stereo(slice_s(load_mono("de50_last"), 0.015, 1.25, fi_ms=1.0, fo_ms=250.0), -2.0)
    old_embed  = to_stereo(pitch_shift(load_mono("OLD_chime"), 1.24), -2.5)
    old_det    = to_stereo(load_mono("OLD_wave"), -2.0)

    strip_01, cues_01 = make_compare_strip(old_launch, cat_audio["01"], gap_s=0.95)
    strip_02, cues_02 = make_compare_strip(old_embed,  cat_audio["02"], gap_s=0.95)
    strip_03, cues_03 = make_compare_strip(old_det,    cat_audio["03"], gap_s=1.05)

    p_pre1 = CAND_DIR / "PREVIEW_01_Launch_Old_vs_ABC.wav"
    p_pre2 = CAND_DIR / "PREVIEW_02_EmbedHit_Old_vs_ABC.wav"
    p_pre3 = CAND_DIR / "PREVIEW_03_Detonate_Old_vs_ABC.wav"
    sf.write(str(p_pre1), strip_01, SR, subtype="PCM_24")
    sf.write(str(p_pre2), strip_02, SR, subtype="PCM_24")
    sf.write(str(p_pre3), strip_03, SR, subtype="PCM_24")

    # Full-combo combat showcase strip: Set A combo -> Set B combo -> Set C combo
    gap_combo = np.zeros((int(1.25 * SR), 2), dtype=np.float32)
    combo_a = make_combo_clip(cat_audio["01"][0], cat_audio["02"][0], cat_audio["03"][0])
    combo_b = make_combo_clip(cat_audio["01"][1], cat_audio["02"][1], cat_audio["03"][1])
    combo_c = make_combo_clip(cat_audio["01"][2], cat_audio["02"][2], cat_audio["03"][2])
    combo_all = np.concatenate([combo_a, gap_combo, combo_b, gap_combo, combo_c], axis=0)
    p_combo = CAND_DIR / "PREVIEW_FullCombo_SetA_SetB_SetC.wav"
    sf.write(str(p_combo), combo_all, SR, subtype="PCM_24")
    combo_cues = {
        "SetA": 0.0,
        "SetB": round((len(combo_a) + len(gap_combo)) / SR, 2),
        "SetC": round((len(combo_a) + len(combo_b) + 2 * len(gap_combo)) / SR, 2),
    }

    print(f"\nPREVIEW_01: {p_pre1} cues={cues_01}")
    print(f"PREVIEW_02: {p_pre2} cues={cues_02}")
    print(f"PREVIEW_03: {p_pre3} cues={cues_03}")
    print(f"PREVIEW_COMBO: {p_combo} cues={combo_cues}")

    qa_paths = render_qa_sheets(qa_groups)

    prov = {
        "feature": "DesertEagleSovereignPyre_GoldenBullet_EpicSFX_Overhaul",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "pipeline_note": (
            "Colab Ultra Audio Worker offline (WinError 10053); authored locally per ue5-audio-workflow "
            "(2026-12-06 Real-Lib Active-RMS Multi-Band Layering + V4.5 heavy shockwave gate) using "
            "100% licensed FPSGAME studio WAV stems + physical cast-bronze modal / sub-pressure DSP."
        ),
        "sample_rate": SR,
        "bit_depth": 24,
        "channels": 2,
        "sources": {k: {"path": str(p), "sha256": sha256_file(p)} for k, p in SOURCES.items() if p.exists()},
        "candidates": manifest_cands,
        "previews": {
            "01_launch": {"path": str(p_pre1), "cues_sec": cues_01},
            "02_embed_hit": {"path": str(p_pre2), "cues_sec": cues_02},
            "03_detonate": {"path": str(p_pre3), "cues_sec": cues_03},
            "full_combo": {"path": str(p_combo), "cues_sec": combo_cues},
        },
        "qa_sheets": [str(p) for p in qa_paths],
    }
    (OUT_BASE / "provenance.json").write_text(json.dumps(prov, indent=2, ensure_ascii=False), encoding="utf-8")
    print("STEP9A_ALL_9_CANDIDATES_OK")


if __name__ == "__main__":
    main()
