"""Master the 2 user-supplied SymbioticHeart combat audio assets to 48kHz / 24-bit mono WAV + provenance.json.

Sources:
  - D:/FPS3D/资产/音效/怪物音效/共生心脏/心脏共振.mp3 -> S_SymbioticHeart_HeartResonance.wav
  - D:/FPS3D/资产/音效/怪物音效/共生心脏/投技.mp3     -> S_SymbioticHeart_GrabAttack.wav

Outputs (F-drive SourceAssets):
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SymbioticHeart/Audio/Raw/
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SymbioticHeart/Audio/Master/
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import imageio_ffmpeg
import soundfile as sf

SRC_DIR    = Path(r"D:/FPS3D/资产/音效/怪物音效/共生心脏")
AUDIO_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SymbioticHeart/Audio")
RAW_DIR    = AUDIO_ROOT / "Raw"
MASTER_DIR = AUDIO_ROOT / "Master"

MAPPING = [
    ("心脏共振.mp3", "S_SymbioticHeart_HeartResonance.wav", -12.5),
    ("投技.mp3",     "S_SymbioticHeart_GrabAttack.wav",     -12.5),
]


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    MASTER_DIR.mkdir(parents=True, exist_ok=True)

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    records = []

    for src_name, dst_name, lufs in MAPPING:
        sp = SRC_DIR / src_name
        if not sp.exists():
            raise FileNotFoundError(f"Missing original audio: {sp}")
        rp = RAW_DIR / src_name
        dp = MASTER_DIR / dst_name
        shutil.copy2(sp, rp)

        # Preserve full sub-bass weight (highpass=24Hz), normalize cleanly for 3D spatial combat playback
        cmd = [
            ffmpeg, "-y", "-i", str(rp),
            "-af", f"highpass=f=24,loudnorm=I={lufs:.1f}:TP=-1.5:LRA=9,aresample=48000",
            "-ac", "1", "-ar", "48000", "-c:a", "pcm_s24le",
            str(dp),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"ffmpeg failed for {src_name}: {res.stderr[-400:]}")

        info = sf.info(str(dp))
        data, _ = sf.read(str(dp), dtype="float32")
        peak = float(max(abs(data.min()), abs(data.max()))) if len(data) else 0.0
        rms  = float((data ** 2).mean() ** 0.5) if len(data) else 0.0
        sha  = hashlib.sha256(dp.read_bytes()).hexdigest()

        rec = {
            "source_file": str(sp),
            "raw_copy": str(rp),
            "master_wav": str(dp),
            "ue_asset": f"/Game/Monsters/MineZombies/SymbioticHeart/Audio/{dp.stem}",
            "duration_sec": round(float(info.duration), 3),
            "sample_rate": int(info.samplerate),
            "channels": int(info.channels),
            "subtype": str(info.subtype),
            "peak_linear": round(peak, 4),
            "rms_linear": round(rms, 4),
            "target_lufs": lufs,
            "sha256": sha,
        }
        records.append(rec)
        print("AUDIO_MASTER_OK=" + json.dumps(rec, ensure_ascii=False), flush=True)

    prov = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "tool": "Tools/Monsters/SymbioticHeart/master_symbiotic_heart_audio.py",
        "files": records,
    }
    (AUDIO_ROOT / "provenance.json").write_text(json.dumps(prov, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
