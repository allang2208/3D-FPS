"""Step 3d (M1911DeadeyeHUD_20261227 — Finalize User-Selected Candidates A & D):
Master user-selected Candidates A (Classic Garand Steel Ping) & D (Bounty Verdict Resonant Ping)
into Dual-Format 48 kHz / 24-bit PCM WAV masters:
  - 1P Stereo (sfx_oneshot @ -1.3 dBFS): SW_N9DE_FinalePing_A.wav, SW_N9DE_FinalePing_D.wav
  - 3P Spatial Mono (sfx_spatial @ -1.5 dBFS): SW_N9DE_FinalePing_A_3D.wav, SW_N9DE_FinalePing_D_3D.wav
Outputs import_spec.json + master_manifest.json for UE 5.8 background import into
/Game/Weapons/M1911/DeadeyeBounty_20261227/Audio/ (with ATT + CON local/world).
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step3a_compose_garand_ping_candidates as s3a

SR = s3a.SR
OUT_BASE    = s3a.OUT_BASE
MASTERS_DIR = OUT_BASE / "FinalMasters"
MASTERS_DIR.mkdir(parents=True, exist_ok=True)


def to_spatial_mono(st: np.ndarray, target_peak_db: float = -1.5) -> np.ndarray:
    """Clean mono sum for UE 3D spatialization (sfx_spatial @ -1.5 dBFS, 48 kHz / 24-bit)."""
    m = 0.5 * (st[:, 0].astype(np.float64) + st[:, 1].astype(np.float64))
    m -= np.mean(m)
    m = s3a.highpass(m, 320.0, order=2)
    pk = np.max(np.abs(m)) + 1e-12
    m = m * (s3a.db_to_lin(target_peak_db) / pk)
    return m.astype(np.float32)


def main() -> None:
    raw = {k: s3a.load_mono(p) for k, p in s3a.SOURCES.items()}

    # Bit-faithful recreation of user-selected Candidate A & Candidate D!
    selected = [
        ("A", "01_A_ClassicGarand_SteelPing.wav",    s3a.build_candidate_a(raw)),
        ("D", "04_D_BountyVerdict_ResonantPing.wav", s3a.build_candidate_d(raw)),
    ]

    dest_pkg = "/Game/Weapons/M1911/DeadeyeBounty_20261227/Audio"
    prov_path = str(OUT_BASE / "provenance.json")
    import_sounds = []
    master_records = []

    for tag, src_cand, st in selected:
        mo = to_spatial_mono(st, -1.5)
        name_1p = f"SW_N9DE_FinalePing_{tag}"
        name_3p = f"SW_N9DE_FinalePing_{tag}_3D"
        p_1p = MASTERS_DIR / f"{name_1p}.wav"
        p_3p = MASTERS_DIR / f"{name_3p}.wav"

        sf.write(str(p_1p), st, SR, subtype="PCM_24")
        sf.write(str(p_3p), mo, SR, subtype="PCM_24")

        m_1p = s3a.analyze_metrics(st)
        m_3p = s3a.analyze_metrics(np.stack([mo, mo], axis=1))
        master_records.append({
            "variant": tag,
            "source_candidate": src_cand,
            "1p_stereo": {"file": str(p_1p), "sha256": s3a.sha256_file(p_1p), "metrics": m_1p},
            "3p_mono":   {"file": str(p_3p), "sha256": s3a.sha256_file(p_3p), "metrics": m_3p},
        })
        print(f"MASTER {name_1p:24s} dur={m_1p['duration_s']}s dom={m_1p['dominant_hz']}Hz pk={m_1p['peak_dbfs']}dBFS corr={m_1p['stereo_corr']}", flush=True)
        print(f"MASTER {name_3p:24s} dur={m_3p['duration_s']}s dom={m_3p['dominant_hz']}Hz pk={m_3p['peak_dbfs']}dBFS", flush=True)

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
                "name": "ATT_N9DE_FinalePing",
                "attenuate": True,
                "spatialize": True,
                "inner_radius": 220.0,
                "falloff_distance": 2800.0,
            }
        },
        "concurrencies": {
            "local_con": {
                "destination_path": dest_pkg,
                "name": "CON_N9DE_FinalePing_Local",
                "max_count": 2,
                "limit_to_owner": True,
                "resolution_rule": "STOP_OLDEST",
            },
            "world_con": {
                "destination_path": dest_pkg,
                "name": "CON_N9DE_FinalePing_World",
                "max_count": 4,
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
        "selected_candidates": ["01_A_ClassicGarand_SteelPing.wav", "04_D_BountyVerdict_ResonantPing.wav"],
        "playback_mode": "random_A_or_D",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "sample_rate": SR,
        "bit_depth": 24,
        "dest_package": dest_pkg,
        "masters": master_records,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"STEP3D_MASTERS_OK spec={spec_path}", flush=True)


if __name__ == "__main__":
    main()
