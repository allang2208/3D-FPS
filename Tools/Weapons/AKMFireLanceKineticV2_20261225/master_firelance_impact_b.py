r"""Master user-selected Candidate B (FireLance_Impact_B_JetDetonation.wav) into UE 5.8 1P Stereo & 3D Mono WAV masters
and emit master_manifest.json + import_spec.json for V3.5 headless UE5 import.

Preserves Candidate B's approved transient, punch500, pitch, and tail per ue5-audio-workflow.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000
ROOT = Path(r"D:\FPS3D\FPSGAME")
BATCH_DIR = ROOT / "SourceAssets" / "AKMFireLanceAudio_20261228"
CAND_B = BATCH_DIR / "Candidates" / "FireLance_Impact_B_JetDetonation.wav"
MASTERS_DIR = BATCH_DIR / "Masters"
MASTERS_DIR.mkdir(parents=True, exist_ok=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def metrics(y: np.ndarray) -> dict:
    mono = np.mean(y, axis=1) if y.ndim == 2 else y
    pk = float(np.max(np.abs(y)))
    rms = float(np.sqrt(np.mean(mono * mono)))
    n500 = min(len(mono), int(0.5 * SR))
    p500 = float(np.sqrt(np.mean(mono[:n500] ** 2)))
    idx_atk = np.flatnonzero(np.abs(mono) >= pk * 0.50)
    atk_ms = (float(idx_atk[0]) / SR * 1000.0) if len(idx_atk) > 0 else 0.0
    return {
        "channels": 1 if y.ndim == 1 else y.shape[1],
        "sample_rate": SR,
        "duration_s": round(len(mono) / float(SR), 4),
        "peak_dbfs": round(20.0 * math.log10(max(pk, 1e-12)), 2),
        "rms_dbfs": round(20.0 * math.log10(max(rms, 1e-12)), 2),
        "punch500_dbfs": round(20.0 * math.log10(max(p500, 1e-12)), 2),
        "attack_ms": round(atk_ms, 2),
        "trimmed_lead_ms": 0.0,
    }


def main():
    assert CAND_B.is_file(), f"Missing Candidate B: {CAND_B}"
    x, sr = sf.read(str(CAND_B), dtype="float64", always_2d=True)
    assert sr == SR and x.shape[1] == 2, f"Expected 48kHz stereo, got {sr}Hz {x.shape[1]}ch"

    # 1) 1P Stereo Master (sfx_oneshot): preserve user-selected Candidate B identically, ceiling -1.3 dBFS
    pk_1p = float(np.max(np.abs(x)))
    y_1p = x * ((10.0 ** (-1.3 / 20.0)) / max(pk_1p, 1e-12))
    out_1p = MASTERS_DIR / "SW_AKM_FireLance_Impact_1P.wav"
    sf.write(str(out_1p), y_1p, SR, subtype="PCM_24")

    # 2) 3D Spatial Mono Master (sfx_spatial): dominant-L folddown (0.76 L + 0.24 R avoids 2.2ms Haas comb dip), 45Hz HPF, -1.5 dBFS
    mono = 0.76 * x[:, 0] + 0.24 * x[:, 1]
    sos = signal.butter(2, 45.0 / (0.5 * SR), btype="highpass", output="sos")
    y_3d = signal.sosfilt(sos, mono)
    pk_3d = float(np.max(np.abs(y_3d)))
    y_3d = y_3d * ((10.0 ** (-1.5 / 20.0)) / max(pk_3d, 1e-12))
    out_3d = MASTERS_DIR / "SW_AKM_FireLance_Impact_3D.wav"
    sf.write(str(out_3d), y_3d, SR, subtype="PCM_24")

    manifest = {
        "batch": "AKMFireLanceAudio_20261228",
        "selected_candidate": str(CAND_B),
        "selected_candidate_sha256": sha256_file(CAND_B),
        "masters": [
            {"name": "SW_AKM_FireLance_Impact_1P", "preset": "sfx_oneshot", "path": str(out_1p), "sha256": sha256_file(out_1p), **metrics(y_1p)},
            {"name": "SW_AKM_FireLance_Impact_3D", "preset": "sfx_spatial", "path": str(out_3d), "sha256": sha256_file(out_3d), **metrics(y_3d)},
        ],
    }
    (BATCH_DIR / "master_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    # Emit UE5 audio import spec (1P stereo 2D without concurrency theft + 3D spatial mono with ATT + CON!)
    dest_ue = "/Game/Weapons/AKMIronSturgeon/KineticV2/Audio"
    spec = {
        "attenuations": {
            "firelance_impact_3d": {
                "destination_path": dest_ue,
                "name": "ATT_AKM_FireLance_Impact_3D",
                "attenuate": True,
                "spatialize": True,
                "inner_radius": 240.0,
                "falloff_distance": 2800.0,
            }
        },
        "concurrencies": {
            "firelance_impact_con": {
                "destination_path": dest_ue,
                "name": "CON_AKM_FireLance_Impact",
                "max_count": 4,
                "limit_to_owner": False,
                "resolution_rule": "STOP_OLDEST",
            }
        },
        "sounds": [
            {
                "wav_path": str(out_1p),
                "destination_path": dest_ue,
                "asset_name": "SW_AKM_FireLance_Impact_1P",
                "looping": False,
                "volume": 1.0,
                "compression_quality": 90,
                "loading_behavior": "FORCE_INLINE",
                "sound_class_from": "/Game/Audio/WeaponHit20260916/S_MeleeHit_Quick",
                "force_reimport": True,
                "source_provenance": "SourceAssets/AKMFireLanceAudio_20261228/Candidates/provenance.json",
            },
            {
                "wav_path": str(out_3d),
                "destination_path": dest_ue,
                "asset_name": "SW_AKM_FireLance_Impact_3D",
                "looping": False,
                "volume": 1.0,
                "compression_quality": 85,
                "loading_behavior": "FORCE_INLINE",
                "sound_class_from": "/Game/Audio/WeaponHit20260916/S_MeleeHit_Quick",
                "attenuation": "firelance_impact_3d",
                "concurrency": "firelance_impact_con",
                "force_reimport": True,
                "source_provenance": "SourceAssets/AKMFireLanceAudio_20261228/Candidates/provenance.json",
            },
        ],
    }
    (BATCH_DIR / "import_spec.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False), encoding="utf-8")
    for m in manifest["masters"]:
        print(f"MASTER_OK {m['name']}: ch={m['channels']} dur={m['duration_s']}s peak={m['peak_dbfs']}dB rms={m['rms_dbfs']}dB punch500={m['punch500_dbfs']}dB atk={m['attack_ms']}ms", flush=True)


if __name__ == "__main__":
    main()
