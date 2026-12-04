"""Master the 4 original E: drive ForemanZombie sound assets to 48kHz / 24-bit mono WAV + provenance.json."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import imageio_ffmpeg
import soundfile as sf

SRC_DIR = Path(r"E:/无尽轮回/长期备份/2026-7-13-1/game-dev/assets/sounds/enemies/foreman_zombie")
AUDIO_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForemanZombie/Audio")
RAW_DIR = AUDIO_ROOT / "Raw"
MASTER_DIR = AUDIO_ROOT / "Master"

MAPPING = [
    ("walking.mp3", "S_ForemanZombie_Walk.wav", -17.0),
    ("attacking.mp3", "S_ForemanZombie_Whip.wav", -13.0),
    ("howling.mp3", "S_ForemanZombie_Howl.wav", -12.0),
    ("dying.mp3", "S_ForemanZombie_Death.wav", -14.0),
]


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    MASTER_DIR.mkdir(parents=True, exist_ok=True)

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    print(f"Using ffmpeg: {ffmpeg}", flush=True)

    records = []
    for src_name, dst_name, lufs in MAPPING:
        sp = SRC_DIR / src_name
        if not sp.exists():
            raise FileNotFoundError(f"Missing original audio: {sp}")
        rp = RAW_DIR / src_name
        dp = MASTER_DIR / dst_name
        shutil.copy2(sp, rp)

        cmd = [
            ffmpeg, "-y", "-i", str(rp),
            "-af", f"highpass=f=30,loudnorm=I={lufs:.1f}:TP=-1.5:LRA=9,aresample=48000",
            "-ac", "1", "-ar", "48000", "-c:a", "pcm_s24le",
            str(dp),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"ffmpeg failed for {src_name}: {res.stderr[-400:]}")

        sf_info = sf.info(str(dp))
        dur = round(float(sf_info.duration), 3)
        sr = int(sf_info.samplerate)
        ch = int(sf_info.channels)
        bits = sf_info.subtype
        sha = hashlib.sha256(dp.read_bytes()).hexdigest()
        rec = {
            "source_file": str(sp),
            "raw_copy": str(rp),
            "master_wav": str(dp),
            "ue_asset": f"/Game/Monsters/ForemanZombie/Audio/{dp.stem}",
            "target_lufs": lufs,
            "duration_s": dur,
            "sample_rate": sr,
            "channels": ch,
            "bits": bits,
            "bytes": dp.stat().st_size,
            "sha256": sha,
        }
        records.append(rec)
        print(f"[OK] {dst_name}: {dur}s, {sr}Hz, {ch}ch, {bits}bit, {rec['bytes']:,}B", flush=True)

    prov = {
        "feature": "ForemanZombie",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "origin": "Reused and mastered from original E:/无尽轮回/长期备份/2026-7-13-1/game-dev foreman_zombie audio assets",
        "files": records,
    }
    (AUDIO_ROOT / "provenance.json").write_text(json.dumps(prov, indent=2, ensure_ascii=False), encoding="utf-8")
    print("AUDIO_MASTER_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
