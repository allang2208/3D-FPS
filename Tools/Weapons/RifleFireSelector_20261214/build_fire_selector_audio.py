"""Deterministic 48 kHz / 24-bit mastering for Rifle Fire-Selector switch audio.

Sources (CC0 1.0, Ben Jaszczak Free Firearms SFX Library, 192 kHz / 24-bit Stereo):
  - AR-15/D_20.wav (safety off, take 0) -> SW_Rifle_FireSelector_Auto[_3D]
  - AR-15/D_19.wav (safety on,  take 1) -> SW_Rifle_FireSelector_Semi[_3D]

Outputs:
  - D:/FPS3D/FPSGAME/SourceAssets/RifleFireSelector_20261214/Masters/*.wav
  - D:/FPS3D/FPSGAME/SourceAssets/RifleFireSelector_20261214/provenance.json
  - D:/FPS3D/FPSGAME/SourceAssets/RifleFireSelector_20261214/import_spec.json
  - D:/FPS3D/FPSGAME/SourceAssets/RifleFireSelector_20261214/LICENSE_CC0.txt
"""

from __future__ import annotations

import hashlib
import json
import shutil
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
from scipy.signal import butter, resample_poly, sosfiltfilt

PROJECT_ROOT = Path(__file__).resolve().parents[3]
RAW_CC0_DIR = PROJECT_ROOT / "SourceAssets" / "M249Orpind20261107" / "AudioRealCC0_20261126" / "RawCC0"
OUT_ROOT = PROJECT_ROOT / "SourceAssets" / "RifleFireSelector_20261214"
MASTERS_DIR = OUT_ROOT / "Masters"

TARGET_SR = 48000
UE_DEST_DIR = "/Game/Weapons/RifleFireSelectorAudio_20261214"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_wav_float64(path: Path) -> Tuple[int, np.ndarray]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        nf = wf.getnframes()
        raw = wf.readframes(nf)
    if sw == 3:
        a = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        v = a[:, 0].astype(np.int32) | (a[:, 1].astype(np.int32) << 8) | (a[:, 2].astype(np.int32) << 16)
        v = np.where(v >= 0x800000, v - 0x1000000, v)
        x = v.astype(np.float64) / 8388608.0
    elif sw == 2:
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    else:
        raise ValueError(f"Unsupported sample width {sw} in {path}")
    return sr, x.reshape(-1, ch)


def write_wav_24bit(path: Path, sr: int, data: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(data, -0.999999, 0.999999)
    if clipped.ndim == 1:
        clipped = clipped[:, None]
    ch = clipped.shape[1]
    ints = np.round(clipped * 8388607.0).astype(np.int32)
    raw = np.empty((ints.shape[0], ch, 3), dtype=np.uint8)
    raw[:, :, 0] = ints & 0xFF
    raw[:, :, 1] = (ints >> 8) & 0xFF
    raw[:, :, 2] = (ints >> 16) & 0xFF
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(ch)
        wf.setsampwidth(3)
        wf.setframerate(sr)
        wf.writeframes(raw.tobytes())


def peaking_eq_sos(sr: int, f0: float, q: float, gain_db: float) -> np.ndarray:
    """RBJ Audio EQ Cookbook peaking filter as single second-order section."""
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * f0 / sr
    alpha = np.sin(w0) / (2.0 * q)
    cos_w0 = np.cos(w0)
    b0 = 1.0 + alpha * a
    b1 = -2.0 * cos_w0
    b2 = 1.0 - alpha * a
    a0 = 1.0 + alpha / a
    a1 = -2.0 * cos_w0
    a2 = 1.0 - alpha / a
    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)


def master_selector_take(
    src_path: Path,
    search_window_s: Tuple[float, float],
    duration_ms: float,
    body_hz: float,
    body_db: float,
    snap_hz: float,
    snap_db: float,
    target_peak_dbfs: float = -1.8,
) -> Tuple[np.ndarray, np.ndarray, Dict[str, float]]:
    sr, stereo_192 = read_wav_float64(src_path)
    if sr != 192000:
        raise RuntimeError(f"Expected 192kHz studio source, got {sr}Hz in {src_path}")

    # Extract wide margin around event before decimation to prevent filter edge artifacts
    i0 = max(0, int((search_window_s[0] - 0.04) * sr))
    i1 = min(len(stereo_192), int((search_window_s[1] + 0.08) * sr))
    pad_seg = stereo_192[i0:i1]

    # Exact 4:1 polyphase anti-aliased decimation (192 kHz -> 48 kHz)
    stereo_48 = np.stack(
        [resample_poly(pad_seg[:, c], 1, 4) for c in range(pad_seg.shape[1])],
        axis=1,
    )

    # Locate exact main transient peak inside the requested search window
    w0 = int(0.04 * TARGET_SR)
    w1 = int((0.04 + (search_window_s[1] - search_window_s[0])) * TARGET_SR)
    mono_search = np.mean(stereo_48[w0:w1], axis=1)
    peak_local = int(np.argmax(np.abs(mono_search)))
    peak_idx = w0 + peak_local

    # Keep 1.2 ms tight pre-roll before main snap peak for instant tactile lock
    pre_samples = int(round(0.0012 * TARGET_SR))
    total_samples = int(round(duration_ms * 0.001 * TARGET_SR))
    start_idx = max(0, peak_idx - pre_samples)
    end_idx = start_idx + total_samples
    if end_idx > len(stereo_48):
        pad_n = end_idx - len(stereo_48)
        stereo_48 = np.pad(stereo_48, ((0, pad_n), (0, 0)), mode="constant")
    clip = stereo_48[start_idx:end_idx].copy()

    # DC remove + 85 Hz HPF + surgical tactile body/detent EQ (zero-phase sosfiltfilt preserves 0ms transient sharpness)
    clip -= np.mean(clip, axis=0, keepdims=True)
    hpf = butter(2, 85.0 / (TARGET_SR * 0.5), btype="highpass", output="sos")
    eq_body = peaking_eq_sos(TARGET_SR, body_hz, 1.1, body_db)
    eq_snap = peaking_eq_sos(TARGET_SR, snap_hz, 1.2, snap_db)
    for c in range(clip.shape[1]):
        y = sosfiltfilt(hpf, clip[:, c])
        y = sosfiltfilt(eq_body, y)
        y = sosfiltfilt(eq_snap, y)
        clip[:, c] = y

    # Ultra-clean 0.4 ms raised-cosine ramp-in + 36 ms smooth raised-cosine fade-out
    rin = int(round(0.0004 * TARGET_SR))
    rout = int(round(0.036 * TARGET_SR))
    if rin > 1:
        clip[:rin] *= (0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, rin)))[:, None]
    if rout > 1:
        clip[-rout:] *= (0.5 + 0.5 * np.cos(np.linspace(0.0, np.pi, rout)))[:, None]

    # Subtle stereo width tightening (65% width) so 1P click sits solidly center-right on the rifle receiver
    mid = 0.5 * (clip[:, 0] + clip[:, 1])
    side = 0.5 * (clip[:, 0] - clip[:, 1]) * 0.65
    stereo_out = np.stack([mid + side, mid - side], axis=1)

    target_lin = 10.0 ** (target_peak_dbfs / 20.0)
    pk_stereo = float(np.max(np.abs(stereo_out))) + 1e-12
    stereo_out *= target_lin / pk_stereo

    mono_out = np.mean(stereo_out, axis=1)
    pk_mono = float(np.max(np.abs(mono_out))) + 1e-12
    mono_out *= target_lin / pk_mono

    # Acoustic telemetry
    active = mono_out[: int(0.035 * TARGET_SR)]
    rms_active = float(np.sqrt(np.mean(active ** 2))) + 1e-12
    spec = np.abs(np.fft.rfft(active * np.hanning(len(active))))
    freqs = np.fft.rfftfreq(len(active), 1.0 / TARGET_SR)
    centroid = float(np.sum(freqs * spec) / (np.sum(spec) + 1e-12))
    attack_ms = float(np.argmax(np.abs(mono_out))) / TARGET_SR * 1000.0
    metrics = {
        "duration_ms": round(duration_ms, 1),
        "peak_dbfs": round(20.0 * np.log10(float(np.max(np.abs(stereo_out))) + 1e-12), 2),
        "active_35ms_rms_dbfs": round(20.0 * np.log10(rms_active), 2),
        "peak_time_ms": round(attack_ms, 2),
        "spectral_centroid_hz": round(centroid, 1),
    }
    return stereo_out, mono_out, metrics


def main() -> None:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    MASTERS_DIR.mkdir(parents=True, exist_ok=True)

    lic_src = RAW_CC0_DIR / "LICENSE_CC0.txt"
    if lic_src.exists():
        shutil.copy2(lic_src, OUT_ROOT / "LICENSE_CC0.txt")

    jobs = [
        {
            "key": "Auto",
            "source_rel": "AR-15/D_20.wav",
            "description": "Real AR-15/M4 safety-off selector lever detent click (switching to Full-Auto)",
            "window": (0.355, 0.420),
            "duration_ms": 120.0,
            "body_hz": 1350.0,
            "body_db": 1.6,
            "snap_hz": 5200.0,
            "snap_db": 1.8,
        },
        {
            "key": "Semi",
            "source_rel": "AR-15/D_19.wav",
            "description": "Real AR-15/M4 safety-on selector lever detent click take 1 (switching to Semi-Auto)",
            "window": (1.085, 1.150),
            "duration_ms": 115.0,
            "body_hz": 1600.0,
            "body_db": 1.4,
            "snap_hz": 5800.0,
            "snap_db": 1.8,
        },
    ]

    provenance = {
        "feature": "RifleFireSelector_20261214",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "license": "CC0-1.0 (Ben Jaszczak - Free Firearms SFX Library, 192kHz/24-bit studio foley)",
        "target_format": "48000 Hz / 24-bit PCM WAV",
        "assets": [],
    }
    import_sounds = []

    for job in jobs:
        src_path = RAW_CC0_DIR / job["source_rel"]
        if not src_path.exists():
            raise FileNotFoundError(f"Missing CC0 source: {src_path}")
        stereo, mono, metrics = master_selector_take(
            src_path=src_path,
            search_window_s=job["window"],
            duration_ms=job["duration_ms"],
            body_hz=job["body_hz"],
            body_db=job["body_db"],
            snap_hz=job["snap_hz"],
            snap_db=job["snap_db"],
        )
        name_2d = f"SW_Rifle_FireSelector_{job['key']}"
        name_3d = f"SW_Rifle_FireSelector_{job['key']}_3D"
        p_2d = MASTERS_DIR / f"{name_2d}.wav"
        p_3d = MASTERS_DIR / f"{name_3d}.wav"
        write_wav_24bit(p_2d, TARGET_SR, stereo)
        write_wav_24bit(p_3d, TARGET_SR, mono)

        provenance["assets"].append(
            {
                "name_2d": name_2d,
                "name_3d": name_3d,
                "source_file": str(src_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                "source_sha256": sha256_file(src_path),
                "description": job["description"],
                "metrics": metrics,
                "master_2d_sha256": sha256_file(p_2d),
                "master_3d_sha256": sha256_file(p_3d),
            }
        )

        import_sounds.append(
            {
                "wav_path": str(p_2d.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                "destination_path": UE_DEST_DIR,
                "asset_name": name_2d,
                "looping": False,
                "volume": 1.0,
                "compression_quality": 95,
                "loading_behavior": "FORCE_INLINE",
                "sound_class_from": "/Game/Weapons/M4HK416Audio/S_HK416_BoltRelease",
                "concurrency": "selector_con",
                "force_reimport": True,
                "source_provenance": f"CC0-1.0 FreeFirearmsSFXLibrary {job['source_rel']} -> 48kHz/24bit stereo",
            }
        )
        import_sounds.append(
            {
                "wav_path": str(p_3d.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                "destination_path": UE_DEST_DIR,
                "asset_name": name_3d,
                "looping": False,
                "volume": 1.0,
                "compression_quality": 95,
                "loading_behavior": "FORCE_INLINE",
                "sound_class_from": "/Game/Weapons/M4HK416Audio/S_HK416_BoltRelease",
                "attenuation": "selector_3d",
                "concurrency": "selector_con",
                "force_reimport": True,
                "source_provenance": f"CC0-1.0 FreeFirearmsSFXLibrary {job['source_rel']} -> 48kHz/24bit mono 3D",
            }
        )
        print(f"Mastered {name_2d} & {name_3d}: {metrics}")

    (OUT_ROOT / "provenance.json").write_text(json.dumps(provenance, indent=2, ensure_ascii=False), encoding="utf-8")

    import_spec = {
        "attenuations": {
            "selector_3d": {
                "destination_path": UE_DEST_DIR,
                "name": "ATT_Rifle_FireSelector_3D",
                "attenuate": True,
                "spatialize": True,
                "inner_radius": 140.0,
                "falloff_distance": 1100.0,
            }
        },
        "concurrencies": {
            "selector_con": {
                "destination_path": UE_DEST_DIR,
                "name": "CON_Rifle_FireSelector",
                "max_count": 4,
                "limit_to_owner": False,
                "resolution_rule": "STOP_OLDEST",
            }
        },
        "sounds": import_sounds,
    }
    (OUT_ROOT / "import_spec.json").write_text(json.dumps(import_spec, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Wrote provenance.json and import_spec.json cleanly.")


if __name__ == "__main__":
    main()
