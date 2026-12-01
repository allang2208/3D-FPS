"""Deterministic curator & layered composer for FPSGAME Sword Parry & Wooden Shield Parry SFX.

All source layers originate from Colab NVIDIA L4 MMAudio (hkchengrex/MMAudio large_44k_v2, MIT, 44.1 kHz).
Outputs:
  - CuratedCandidates/SP_01..SP_04.wav   (4 screened, trimmed, loudness-matched Sword Parry candidates)
  - CuratedCandidates/WSP_01..WSP_04.wav (4 Wooden Shield Parry candidates: 3 layered oak+iron + 1 direct)
  - PREVIEW_SwordParry_Top4.wav          (sequential A/B audition strip, 0.9s gap)
  - PREVIEW_WoodenShieldParry_Top4.wav   (sequential A/B audition strip, 0.9s gap)
  - curated_manifest.json                (full objective metrics + layer provenance)
"""
import hashlib
import json
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "CuratedCandidates"
OUT_DIR.mkdir(parents=True, exist_ok=True)
SR = 44100


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_mono(rel: str) -> np.ndarray:
    data, sr = sf.read(str(ROOT / rel), always_2d=True)
    x = data.mean(axis=1).astype(np.float64)
    if sr != SR:
        x = signal.resample_poly(x, SR, sr)
    return x


def find_onset(x: np.ndarray, db_below_peak: float = 34.0) -> int:
    pk = float(np.max(np.abs(x)))
    if pk <= 1e-9:
        return 0
    thresh = pk * (10.0 ** (-db_below_peak / 20.0))
    idx = np.flatnonzero(np.abs(x) >= thresh)
    return int(idx[0]) if len(idx) else 0


def trim_and_fade(x: np.ndarray, pre_ms: float = 1.5, max_dur_s: float = 1.35, tail_fade_ms: float = 45.0,
                  onset_db: float = 34.0, start_offset_s: float = 0.0) -> np.ndarray:
    if start_offset_s > 0.0:
        x = x[int(round(start_offset_s * SR)):]
    onset = find_onset(x, db_below_peak=onset_db)
    start = max(0, onset - int(round(pre_ms * SR / 1000.0)))
    y = x[start:].copy()
    max_n = int(round(max_dur_s * SR))
    if len(y) > max_n:
        y = y[:max_n]
    # Trim trailing dead silence below -56 dB
    pk = float(np.max(np.abs(y))) + 1e-12
    above = np.flatnonzero(np.abs(y) >= pk * (10.0 ** (-56.0 / 20.0)))
    if len(above):
        end = min(len(y), int(above[-1]) + int(round(0.06 * SR)))
        y = y[:end]
    # Short 1ms head fade to prevent click + clean tail fade
    head_n = min(len(y), max(1, int(round(0.001 * SR))))
    y[:head_n] *= np.linspace(0.0, 1.0, head_n)
    fade_n = min(len(y), max(1, int(round(tail_fade_ms * SR / 1000.0))))
    y[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)
    return y


def filt_sos(x: np.ndarray, btype: str, cutoff, order: int = 3) -> np.ndarray:
    sos = signal.butter(order, cutoff, btype=btype, fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def norm_peak(x: np.ndarray, target_dbfs: float = -1.5) -> np.ndarray:
    pk = float(np.max(np.abs(x))) + 1e-12
    return x * (10.0 ** (target_dbfs / 20.0) / pk)


def soft_limit(x: np.ndarray, ceiling_dbfs: float = -1.5) -> np.ndarray:
    # Gentle tanh soft clip above -3 dBFS then exact peak normalize
    drive = 1.15
    y = np.tanh(x * drive) / np.tanh(drive)
    return norm_peak(y, ceiling_dbfs)


def mix_layers(layers: list, ceiling_dbfs: float = -1.5) -> np.ndarray:
    # layers: list of (array_normed, gain_db, delay_ms)
    total_len = max(len(a) + int(round(d * SR / 1000.0)) for a, _g, d in layers)
    out = np.zeros(total_len, dtype=np.float64)
    for a, g_db, d_ms in layers:
        g = 10.0 ** (g_db / 20.0)
        off = int(round(d_ms * SR / 1000.0))
        out[off:off + len(a)] += a * g
    out = filt_sos(out, "highpass", 42.0, order=2)
    return soft_limit(out, ceiling_dbfs)


def analyze(path: Path, x: np.ndarray) -> dict:
    n = len(x)
    abs_x = np.abs(x)
    pk = float(np.max(abs_x)) + 1e-12
    rms = float(np.sqrt(np.mean(x * x))) + 1e-12
    onset = find_onset(x, 42.0)
    win = max(1, int(round(SR * 0.002)))
    env = np.sqrt(np.convolve(x * x, np.ones(win) / win, mode="same"))
    emax = float(np.max(env)) + 1e-12
    i10 = np.flatnonzero(env >= 0.1 * emax)
    i90 = np.flatnonzero(env >= 0.9 * emax)
    atk_ms = round(max(0.0, (int(i90[0]) - int(i10[0])) / SR * 1000.0), 2) if (len(i10) and len(i90)) else 0.0
    tot_e = float(np.sum(x * x)) + 1e-12
    e30 = float(np.sum(x[onset:min(n, onset + int(SR * 0.030))] ** 2))
    freqs, psd = signal.welch(x, fs=SR, nperseg=min(4096, n))
    psdt = float(np.sum(psd)) + 1e-12
    return dict(
        filename=path.name,
        local_path=str(path),
        duration_sec=round(n / SR, 3),
        sample_rate=SR,
        peak_dbfs=round(20.0 * np.log10(pk), 2),
        rms_dbfs=round(20.0 * np.log10(rms), 2),
        lead_silence_ms=round(onset / SR * 1000.0, 2),
        attack_10_90_ms=atk_ms,
        first_30ms_energy_pct=round(100.0 * e30 / tot_e, 1),
        hf_above_1500hz_pct=round(100.0 * float(np.sum(psd[freqs >= 1500.0]) / psdt), 1),
        hf_above_3000hz_pct=round(100.0 * float(np.sum(psd[freqs >= 3000.0]) / psdt), 1),
        lf_below_500hz_pct=round(100.0 * float(np.sum(psd[freqs <= 500.0]) / psdt), 1),
        centroid_hz=round(float(np.sum(freqs * psd) / psdt), 0),
        sha256=sha256_file(path),
    )


def build_all():
    # --- 1. Sword Parry Curated Candidates (SP_01..SP_04) ---
    sp_specs = [
        ("SP_01", "SwordParry/Candidates/sword_parry_01_s1128.wav",
         "清亮冷钢高频弹反鸣响（与现行 S_MeleeBlock 同族，明快高亢）", 1.25),
        ("SP_02", "SwordParry_R2/Candidates/sword_parry_r2_04_s5104.wav",
         "干脆单声一闪冷钢弹反（极快起音、30ms 冲击最集中）", 1.15),
        ("SP_03", "SwordParry/Candidates/sword_parry_03_s1130.wav",
         "厚实重刃硬碰冷钢弹反（金属中频更饱满、偏重剑手感）", 1.20),
        ("SP_04", "SwordParry_R2/Candidates/sword_parry_r2_01_s5101.wav",
         "灵动清脆高音单发剑鸣（短促明锐、偏弯刀/快刃手感）", 1.10),
    ]
    sp_entries = []
    sp_waves = []
    for cid, src_rel, desc, max_d in sp_specs:
        raw = load_mono(src_rel)
        y = norm_peak(filt_sos(trim_and_fade(raw, pre_ms=1.5, max_dur_s=max_d, tail_fade_ms=55.0), "highpass", 45.0, 2), -1.5)
        out_p = OUT_DIR / f"{cid}.wav"
        sf.write(str(out_p), y, SR, subtype="PCM_24")
        m = analyze(out_p, y)
        m["id"] = cid
        m["style"] = desc
        m["sources"] = [src_rel]
        m["engine"] = "mmaudio (hkchengrex/MMAudio:large_44k_v2, MIT)"
        sp_entries.append(m)
        sp_waves.append(y)

    # --- 2. Wooden Shield Parry Candidates (WSP_01..WSP_04) ---
    # Extract clean single-hit oak hardwood impact from oak_shield_hit_03 (thick solid oak thud)
    oak03_raw = load_mono("WoodenShieldOak_Layer/Candidates/oak_shield_hit_03_s6203.wav")
    oak03_full = norm_peak(trim_and_fade(oak03_raw, pre_ms=1.0, max_dur_s=0.72, tail_fade_ms=80.0, onset_db=28.0), -1.5)
    oak03_tight = norm_peak(trim_and_fade(oak03_raw, pre_ms=1.0, max_dur_s=0.48, tail_fade_ms=70.0, onset_db=28.0), -1.5)

    # Extract crisp woody crack knock transient from oak_shield_hit_04 (single peak around main hit)
    oak04_raw = load_mono("WoodenShieldOak_Layer/Candidates/oak_shield_hit_04_s6204.wav")
    # Find max energy hit in oak04 so we get a crisp single knock, not multiple taps
    pk04 = int(np.argmax(np.abs(oak04_raw)))
    oak04_slice = oak04_raw[max(0, pk04 - int(0.012 * SR)):min(len(oak04_raw), pk04 + int(0.28 * SR))]
    oak04_crack = norm_peak(trim_and_fade(oak04_slice, pre_ms=1.0, max_dur_s=0.28, tail_fade_ms=45.0, onset_db=26.0), -1.5)

    # Iron boss / rim parry rings (high-passed so wood body owns <850 Hz cleanly!)
    ring01_raw = load_mono("WoodenShieldParry/Candidates/wooden_shield_parry_01_s2228.wav")
    ring01 = norm_peak(filt_sos(trim_and_fade(ring01_raw, pre_ms=1.0, max_dur_s=1.05, tail_fade_ms=75.0, onset_db=30.0), "highpass", 950.0, 2), -1.5)

    ring04_raw = load_mono("WoodenShieldParry/Candidates/wooden_shield_parry_04_s2231.wav")
    ring04 = norm_peak(filt_sos(trim_and_fade(ring04_raw, pre_ms=1.0, max_dur_s=1.00, tail_fade_ms=85.0, onset_db=30.0), "highpass", 1100.0, 2), -1.5)

    steel_r2_04 = norm_peak(filt_sos(trim_and_fade(load_mono("SwordParry_R2/Candidates/sword_parry_r2_04_s5104.wav"), pre_ms=1.0, max_dur_s=0.95, tail_fade_ms=75.0), "highpass", 1400.0, 2), -1.5)

    direct_wsp_raw = load_mono("WoodenShieldParry_R2/Candidates/wood_shield_parry_r2_01_s7301.wav")
    # Keep the single main wood+metal parry peak cleanly
    pk_dir = int(np.argmax(np.abs(direct_wsp_raw)))
    direct_slice = direct_wsp_raw[max(0, pk_dir - int(0.020 * SR)):min(len(direct_wsp_raw), pk_dir + int(0.85 * SR))]
    wsp04 = norm_peak(filt_sos(trim_and_fade(direct_slice, pre_ms=1.5, max_dur_s=0.85, tail_fade_ms=65.0, onset_db=30.0), "highpass", 45.0, 2), -1.5)

    # Layer recipes:
    # WSP_01: Balanced Oak Buckler + Iron Boss Parry (solid oak body 0 dB + bright iron boss ring -3.5 dB @ +3ms)
    wsp01 = mix_layers([
        (oak03_full, 0.0, 0.0),
        (ring01, -3.5, 3.0),
    ], ceiling_dbfs=-1.5)

    # WSP_02: Snappy Hardwood Crack + Crisp Cold-Steel Deflection (tight oak 0 dB + crack -4 dB + steel ring -2.5 dB @ +2ms)
    wsp02 = mix_layers([
        (oak03_tight, 0.0, 0.0),
        (oak04_crack, -5.0, 0.0),
        (steel_r2_04, -2.5, 2.5),
    ], ceiling_dbfs=-1.5)

    # WSP_03: Heavy Wood-Dominant Buckler + Subtle Forged Iron Rim Ring (thick oak +1.5 dB + crack -3.5 dB + iron rim -6.5 dB @ +5ms)
    wsp03 = mix_layers([
        (oak03_full, 1.5, 0.0),
        (oak04_crack, -3.5, 0.0),
        (ring04, -6.5, 5.0),
    ], ceiling_dbfs=-1.5)

    wsp_specs = [
        ("WSP_01", wsp01, "均衡木盾弹反（厚橡木沉撞 + 铁盾脐清脆弹反金鸣，层次最均衡）",
         ["WoodenShieldOak_Layer/Candidates/oak_shield_hit_03_s6203.wav", "WoodenShieldParry/Candidates/wooden_shield_parry_01_s2228.wav"]),
        ("WSP_02", wsp02, "利落脆裂木盾弹反（紧致硬木脆撞 + 锐利冷钢弹开，节奏最干脆）",
         ["WoodenShieldOak_Layer/Candidates/oak_shield_hit_03_s6203.wav", "WoodenShieldOak_Layer/Candidates/oak_shield_hit_04_s6204.wav", "SwordParry_R2/Candidates/sword_parry_r2_04_s5104.wav"]),
        ("WSP_03", wsp03, "偏木质厚重圆盾弹反（厚实橡木主导 + 轻铁框余韵，木感最重）",
         ["WoodenShieldOak_Layer/Candidates/oak_shield_hit_03_s6203.wav", "WoodenShieldOak_Layer/Candidates/oak_shield_hit_04_s6204.wav", "WoodenShieldParry/Candidates/wooden_shield_parry_04_s2231.wav"]),
        ("WSP_04", wsp04, "Colab 单轨直出轻快木盾磕碰弹反（原始木铁一体单轨）",
         ["WoodenShieldParry_R2/Candidates/wood_shield_parry_r2_01_s7301.wav"]),
    ]
    wsp_entries = []
    wsp_waves = []
    for cid, y, desc, srcs in wsp_specs:
        out_p = OUT_DIR / f"{cid}.wav"
        sf.write(str(out_p), y, SR, subtype="PCM_24")
        m = analyze(out_p, y)
        m["id"] = cid
        m["style"] = desc
        m["sources"] = srcs
        m["engine"] = "mmaudio (hkchengrex/MMAudio:large_44k_v2, MIT)"
        wsp_entries.append(m)
        wsp_waves.append(y)

    # Save sequential A/B audition strips (0.90s silence gap between each candidate)
    gap = np.zeros(int(round(0.90 * SR)), dtype=np.float64)
    def save_strip(waves, fname):
        buf = []
        for i, w in enumerate(waves):
            buf.append(w)
            if i < len(waves) - 1:
                buf.append(gap)
        out = np.concatenate(buf)
        p = ROOT / fname
        sf.write(str(p), out, SR, subtype="PCM_24")
        return p, round(len(out) / SR, 2)

    p_sp, d_sp = save_strip(sp_waves, "PREVIEW_SwordParry_Top4.wav")
    p_wsp, d_wsp = save_strip(wsp_waves, "PREVIEW_WoodenShieldParry_Top4.wav")

    manifest = dict(
        schema_version=1,
        engine="mmaudio (hkchengrex/MMAudio:large_44k_v2)",
        license="MIT",
        reference_block_sfx=["S_MeleeBlock_01 (5565Hz, 98%>3k)", "S_MeleeBlock_02 (6044Hz, 99%>3k)"],
        preview_strips=dict(
            sword_parry=dict(path=str(p_sp), duration_sec=d_sp, order=["SP_01", "SP_02", "SP_03", "SP_04"]),
            wooden_shield_parry=dict(path=str(p_wsp), duration_sec=d_wsp, order=["WSP_01", "WSP_02", "WSP_03", "WSP_04"]),
        ),
        sword_parry=sp_entries,
        wooden_shield_parry=wsp_entries,
        user_auditioned=False,
        gameplay_tested=False,
    )
    (ROOT / "curated_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=== SWORD PARRY CURATED TOP 4 ===")
    for m in sp_entries:
        print(f"  {m['id']}: dur={m['duration_sec']:.2f}s peak={m['peak_dbfs']}dB rms={m['rms_dbfs']}dB "
              f"lead={m['lead_silence_ms']}ms atk={m['attack_10_90_ms']}ms 30ms={m['first_30ms_energy_pct']}% "
              f"<500={m['lf_below_500hz_pct']}% >3k={m['hf_above_3000hz_pct']}% cent={m['centroid_hz']:.0f}Hz")
    print("=== WOODEN SHIELD PARRY CURATED TOP 4 ===")
    for m in wsp_entries:
        print(f"  {m['id']}: dur={m['duration_sec']:.2f}s peak={m['peak_dbfs']}dB rms={m['rms_dbfs']}dB "
              f"lead={m['lead_silence_ms']}ms atk={m['attack_10_90_ms']}ms 30ms={m['first_30ms_energy_pct']}% "
              f"<500={m['lf_below_500hz_pct']}% >3k={m['hf_above_3000hz_pct']}% cent={m['centroid_hz']:.0f}Hz")
    print(f"PREVIEWS: {p_sp.name} ({d_sp}s), {p_wsp.name} ({d_wsp}s)")


if __name__ == "__main__":
    build_all()
