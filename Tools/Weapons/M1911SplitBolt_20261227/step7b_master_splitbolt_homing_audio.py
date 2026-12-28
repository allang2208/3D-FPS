"""Step 7b (M1911 Split-Bolt Audio): Finalize user-selected Candidate A (01_A_SplitArc_Needle)
into 3 anti-fatigue variants x Dual-Format Masters (1P Stereo sfx_oneshot @ -1.3 dBFS +
3P Spatial Mono sfx_spatial @ -1.5 dBFS, 48 kHz / 24-bit PCM WAV) + UE5 import_spec.json.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

# Reuse deterministic synthesis primitives from step7a so Variant 01 is bit-faithful to approved Candidate A!
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import step7a_compose_homing_sfx_candidates as s7a

SR = s7a.SR
OUT_BASE    = s7a.OUT_BASE
MASTERS_DIR = OUT_BASE / "FinalMasters"
MASTERS_DIR.mkdir(parents=True, exist_ok=True)


def build_splitarc_variant(raw: dict[str, np.ndarray], pitch_mul: float, seed: int, tail_scale: float) -> np.ndarray:
    """Variant of user-approved Candidate A (01_A_SplitArc_Needle) with subtle anti-fatigue variation."""
    dur_s = 0.34
    n = int(SR * dur_s)
    t = np.arange(n, dtype=np.float64) / SR
    buf = np.zeros((n, 2), dtype=np.float64)

    # Layer 1 (0 ms): Keep exact <1.6 ms razor metallic split-bolt impulse consistent across all 3 variants
    s_slice = s7a.highpass(s7a.pitch_speed(s7a.slice_env(raw["blade_slice"], 0.0, 95.0, 0.2, 30.0), 1.35), 1400.0)
    s_latch = s7a.highpass(s7a.slice_env(raw["energy_latch"], 294.0, 46.0, 0.3, 18.0), 900.0)
    s7a.place_layer(buf, s7a.norm_peak(s_slice, -4.5), 0.0, 1.0, 0.96)
    s7a.place_layer(buf, s7a.norm_peak(s_latch, -3.5), 0.0, 0.95, 1.0)

    # Layer 2 (2 ms): Accelerated crystalline needle zip
    s_needle = s7a.highpass(s7a.pitch_speed(s7a.slice_env(raw["needle_fire"], 96.0, 210.0, 1.0, 80.0), 1.32 * pitch_mul), 1100.0)
    s_needle = s7a.peaking_eq(s_needle, 3600.0, -2.5, q=1.8)
    s7a.place_layer(buf, s7a.stereo_micro_widen(s7a.norm_peak(s_needle, -6.0), 0.55, 2200.0, 0.30), 2.0, 1.0)

    # Layer 3 (0 ms): Curved-arc supersonic plasma chirp + subtle ionized wake crackle
    f_inst = (2950.0 + 4900.0 * np.exp(-t / (0.020 * tail_scale))
              + 1950.0 * (1.0 - np.exp(-t / 0.042)) * np.exp(-t / (0.110 * tail_scale))) * pitch_mul
    phase = 2.0 * np.pi * np.cumsum(f_inst) / SR
    fm_mod = 0.72 * np.sin(2.0 * np.pi * 1.49 * np.cumsum(f_inst) / SR) * np.exp(-t / (0.042 * tail_scale))
    arc_env = (1.0 - np.exp(-t / 0.0006)) * np.exp(-t / (0.048 * tail_scale))
    arc_sig = (np.sin(phase + fm_mod) + 0.35 * np.sin(2.0 * phase + 0.4)) * arc_env

    rng = np.random.default_rng(seed)
    spark_noise = s7a.bandpass(rng.standard_normal(n), 4200.0, 13500.0, order=3)
    crackle_gate = (rng.random(n) > 0.9960).astype(np.float64)
    crackle_kern = np.exp(-np.arange(int(0.004 * SR)) / (0.0007 * SR))
    crackle = np.convolve(crackle_gate, crackle_kern, mode="same") * spark_noise * np.exp(-t / 0.088) * (t > 0.005)
    snap_burst = spark_noise * np.exp(-t / 0.0050)

    arc_mix = s7a.norm_peak(arc_sig, -6.8) + s7a.norm_peak(snap_burst, -5.8) + s7a.norm_peak(crackle, -12.5)
    s7a.place_layer(buf, s7a.stereo_micro_widen(arc_mix, 0.72, 2400.0, 0.36), 0.0, 1.0)

    buf = s7a.peaking_eq(buf, 3400.0, -2.0, q=1.6)
    buf = s7a.peaking_eq(buf, 6800.0, +2.4, q=1.1)
    fo = int(0.055 * SR)
    buf[-fo:, :] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo))))[:, None]
    return s7a.soft_limit_master(buf, -1.3, drive=1.15)


def to_spatial_mono(st: np.ndarray, target_peak_db: float = -1.5) -> np.ndarray:
    """Clean mono sum for UE 3D spatialization (sfx_spatial @ -1.5 dBFS, 48 kHz / 24-bit)."""
    m = 0.5 * (st[:, 0].astype(np.float64) + st[:, 1].astype(np.float64))
    m -= np.mean(m)
    m = s7a.highpass(m, 220.0, order=2)
    pk = np.max(np.abs(m)) + 1e-12
    m = m * (s7a.db_to_lin(target_peak_db) / pk)
    return m.astype(np.float32)


def main() -> None:
    raw = {k: s7a.load_mono(p) for k, p in s7a.SOURCES.items()}

    # Variant 01 = exact approved Candidate A; Variants 02 & 03 = subtle ±1.8% anti-fatigue takes
    specs = [
        ("01", 1.000, 20261227, 1.00),
        ("02", 1.018, 20261231, 0.96),
        ("03", 0.984, 20261237, 1.04),
    ]

    dest_pkg = "/Game/Weapons/M1911/SplitBolt_20261227/Audio"
    prov_path = str(OUT_BASE / "provenance.json")
    import_sounds = []
    master_records = []

    for tag, pmul, seed, tscale in specs:
        st = build_splitarc_variant(raw, pmul, seed, tscale)
        mo = to_spatial_mono(st, -1.5)

        name_1p = f"SW_SB2_HomingLaunch_{tag}"
        name_3p = f"SW_SB2_HomingLaunch_{tag}_3D"
        p_1p = MASTERS_DIR / f"{name_1p}.wav"
        p_3p = MASTERS_DIR / f"{name_3p}.wav"

        sf.write(str(p_1p), st, SR, subtype="PCM_24")
        sf.write(str(p_3p), mo, SR, subtype="PCM_24")

        m_1p = s7a.analyze_metrics(st)
        m_3p = s7a.analyze_metrics(np.stack([mo, mo], axis=1))
        master_records.append({
            "variant": tag, "pitch_mul": pmul, "seed": seed,
            "1p_stereo": {"file": str(p_1p), "sha256": s7a.sha256_file(p_1p), "metrics": m_1p},
            "3p_mono":   {"file": str(p_3p), "sha256": s7a.sha256_file(p_3p), "metrics": m_3p},
        })
        print(f"MASTER {name_1p}: pk={m_1p['peak_dbfs']} punch100={m_1p['punch100_dbfs']} atk={m_1p['attack_10_90_ms']}ms corr={m_1p['stereo_corr']}")
        print(f"MASTER {name_3p}: pk={m_3p['peak_dbfs']} punch100={m_3p['punch100_dbfs']} atk={m_3p['attack_10_90_ms']}ms")

        import_sounds.append({
            "wav_path": str(p_1p),
            "destination_path": dest_pkg,
            "asset_name": name_1p,
            "looping": False,
            "volume": 1.0,
            "compression_quality": 90,
            "loading_behavior": "FORCE_INLINE",
            "concurrency": "local_con",
            "force_reimport": True,
            "source_provenance": prov_path,
        })
        import_sounds.append({
            "wav_path": str(p_3p),
            "destination_path": dest_pkg,
            "asset_name": name_3p,
            "looping": False,
            "volume": 1.0,
            "compression_quality": 90,
            "loading_behavior": "FORCE_INLINE",
            "attenuation": "spatial_att",
            "concurrency": "world_con",
            "force_reimport": True,
            "source_provenance": prov_path,
        })

    import_spec = {
        "attenuations": {
            "spatial_att": {
                "destination_path": dest_pkg,
                "name": "ATT_SB2_HomingLaunch",
                "attenuate": True,
                "spatialize": True,
                "inner_radius": 180.0,
                "falloff_distance": 2600.0,
            }
        },
        "concurrencies": {
            "local_con": {
                "destination_path": dest_pkg,
                "name": "CON_SB2_HomingLaunch_Local",
                "max_count": 4,
                "limit_to_owner": True,
                "resolution_rule": "STOP_OLDEST",
            },
            "world_con": {
                "destination_path": dest_pkg,
                "name": "CON_SB2_HomingLaunch_World",
                "max_count": 6,
                "limit_to_owner": False,
                "resolution_rule": "STOP_OLDEST",
            },
        },
        "sounds": import_sounds,
    }

    spec_path = OUT_BASE / "import_spec.json"
    spec_path.write_text(json.dumps(import_spec, indent=2, ensure_ascii=False), encoding="utf-8")

    manifest_path = OUT_BASE / "master_manifest.json"
    manifest_path.write_text(json.dumps({
        "selected_candidate": "01_A_SplitArc_Needle.wav",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "sample_rate": SR,
        "bit_depth": 24,
        "dest_package": dest_pkg,
        "masters": master_records,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"STEP7B_MASTERS_OK spec={spec_path}")


if __name__ == "__main__":
    main()
