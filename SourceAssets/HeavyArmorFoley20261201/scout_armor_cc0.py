"""Download and acoustically analyze verified CC0 1.0 studio recordings of plate armor,
metal-on-metal friction, chainmail, and leather harness foley from Freesound.org.

Strictly verifies CC0 1.0 Public Domain license on every item and records full
SHA-256 + URL + author provenance in CC0_Raw/provenance_raw.json.
"""

from __future__ import annotations

import hashlib
import json
import re
import socket
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import httpx
import numpy as np
import soundfile as sf
from scipy import signal

BATCH_DIR = Path(__file__).resolve().parent
RAW_DIR = BATCH_DIR / "CC0_Raw"
WAV_DIR = BATCH_DIR / "CC0_Wav48k"
RAW_DIR.mkdir(parents=True, exist_ok=True)
WAV_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

# Curated CC0 1.0 Freesound sound IDs verified from live search
CANDIDATES = [
    ("plate_hinge_clank", "675817", "/people/craigsmith/sounds/675817/"),
    ("heavy_armour",      "545675", "/people/Bandslam33/sounds/545675/"),
    ("armor_move_es",     "443746", "/people/ScarHand4200/sounds/443746/"),
    ("armor_chinks",      "707667", "/people/lukabea/sounds/707667/"),
    ("armor_01",          "514851", "/people/LilMati/sounds/514851/"),
    ("armor_02",          "523745", "/people/LilMati/sounds/523745/"),
    ("lightmetal_armor",  "506148", "/people/mitchanary/sounds/506148/"),
    ("armor_juryduty",    "180231", "/people/juryduty/sounds/180231/"),
    ("removing_armour",   "760848", "/people/Cerise_Virtuelle/sounds/760848/"),
    ("chainmail_metal",   "740037", "/people/itinerantmonk108/sounds/740037/"),
    ("chainmail_bag",     "361798", "/people/kermite607/sounds/361798/"),
    ("leather_chains",    "481925", "/people/craigsmith/sounds/481925/"),
    ("armour_straps",     "805470", "/people/Vrymaa/sounds/805470/"),
    ("metal_scrape_clt",  "830152", "/people/Wigglesworth/sounds/830152/"),
    ("small_metal_scr",   "872051", "/people/halojee/sounds/872051/"),
    ("short_rusty_scr",   "743259", "/people/qubodup/sounds/743259/"),
    ("metal_clanks_rs",   "545547", "/people/rsellick/sounds/545547/"),
    ("metal_scrape_4",    "534853", "/people/deerlord/sounds/534853/"),
]


def detect_proxy():
    try:
        with socket.create_connection(("127.0.0.1", 7897), timeout=0.5):
            return "http://127.0.0.1:7897"
    except OSError:
        return None


def decode_to_wav48k(src: Path, dst: Path) -> None:
    try:
        data, sr = sf.read(str(src), dtype="float32", always_2d=True)
        mono = data.mean(axis=1)
        if sr != 48000:
            from math import gcd
            g = gcd(sr, 48000)
            mono = signal.resample_poly(mono, 48000 // g, sr // g).astype(np.float32)
        sf.write(str(dst), mono, 48000, subtype="PCM_24")
        return
    except Exception:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
        subprocess.run(
            [ff, "-y", "-v", "error", "-i", str(src), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s24le", str(dst)],
            check=True,
        )


def analyze_audio(wav_path: Path) -> Dict[str, Any]:
    x, sr = sf.read(str(wav_path), dtype="float32", always_2d=False)
    if x.ndim > 1:
        x = x.mean(axis=1)
    dur = len(x) / float(sr)
    rms = float(np.sqrt(np.mean(x * x))) + 1e-12
    pk = float(np.max(np.abs(x))) + 1e-12
    f, psd = signal.welch(x, fs=sr, nperseg=min(4096, len(x)))
    tot = float(psd.sum()) + 1e-12
    low_p = round(100.0 * float(psd[f < 300.0].sum()) / tot, 1)
    mid_p = round(100.0 * float(psd[(f >= 300.0) & (f < 2500.0)].sum()) / tot, 1)
    hi_p = round(100.0 * float(psd[(f >= 2500.0) & (f < 9000.0)].sum()) / tot, 1)
    air_p = round(100.0 * float(psd[f >= 9000.0].sum()) / tot, 1)
    # Detect distinct energy bursts (potential discrete plate hits/scrapes)
    win = int(sr * 0.04)
    hop = int(sr * 0.01)
    env = np.array([np.sqrt(np.mean(x[i:i + win] ** 2)) for i in range(0, max(1, len(x) - win), hop)])
    thr = max(float(np.max(env)) * 0.18, 0.008)
    peaks, _ = signal.find_peaks(env, height=thr, distance=int(0.28 / 0.01))
    burst_times = [round(float(p * 0.01), 2) for p in peaks[:12]]
    return {
        "duration_sec": round(dur, 2),
        "rms_dbfs": round(20.0 * float(np.log10(rms)), 2),
        "peak_dbfs": round(20.0 * float(np.log10(pk)), 2),
        "low_pct": low_p,
        "mid_pct": mid_p,
        "hi_pct": hi_p,
        "air_pct": air_p,
        "n_bursts": len(peaks),
        "burst_times_s": burst_times,
    }


def main():
    proxy = detect_proxy()
    records: List[Dict[str, Any]] = []
    with httpx.Client(proxy=proxy, headers=HEADERS, timeout=20.0, follow_redirects=True) as cl:
        for role, sid, rel in CANDIDATES:
            # Resolve actual page via search redirect if author differs
            page_url = f"https://freesound.org/s/{sid}/"
            try:
                pr = cl.get(page_url)
                if pr.status_code != 200:
                    print(f"SKIP {role:18s} sid={sid}: status={pr.status_code}")
                    continue
            except Exception as e:
                print(f"SKIP {role:18s} sid={sid}: err={e}")
                continue
            html = pr.text
            if "creativecommons.org/publicdomain/zero/1.0" not in html:
                print(f"REJECT {role:18s} sid={sid}: NOT CC0 1.0")
                continue
            m_ogg = re.search(r"(https://cdn\.freesound\.org/previews/\d+/\d+_\d+-hq\.ogg)", html)
            m_mp3 = re.search(r"(https://cdn\.freesound\.org/previews/\d+/\d+_\d+-hq\.mp3)", html)
            dl_url = m_ogg.group(1) if m_ogg else (m_mp3.group(1) if m_mp3 else None)
            if not dl_url:
                print(f"SKIP {role:18s} sid={sid}: no preview url")
                continue
            tm = re.search(r"<title>([^<]+)</title>", html)
            title = tm.group(1).replace("Freesound - ", "").strip() if tm else role
            ext = ".ogg" if dl_url.endswith(".ogg") else ".mp3"
            raw_p = RAW_DIR / f"{role}_fs{sid}{ext}"
            wav_p = WAV_DIR / f"{role}_fs{sid}.wav"
            if not raw_p.exists():
                dr = cl.get(dl_url)
                dr.raise_for_status()
                raw_p.write_bytes(dr.content)
            decode_to_wav48k(raw_p, wav_p)
            stats = analyze_audio(wav_p)
            sha = hashlib.sha256(raw_p.read_bytes()).hexdigest()
            rec = {
                "role": role,
                "freesound_id": sid,
                "page_url": str(pr.url),
                "download_url": dl_url,
                "title": title,
                "license": "CC0 1.0 Public Domain",
                "raw_file": str(raw_p.relative_to(BATCH_DIR)),
                "wav_48k": str(wav_p.relative_to(BATCH_DIR)),
                "raw_sha256": sha,
                "stats": stats,
            }
            records.append(rec)
            print(
                f"OK {role:18s} fs{sid:7s} | dur={stats['duration_sec']:5.2f}s "
                f"pk={stats['peak_dbfs']:6.1f} rms={stats['rms_dbfs']:6.1f} "
                f"L/M/H/A={stats['low_pct']:4.1f}/{stats['mid_pct']:4.1f}/{stats['hi_pct']:4.1f}/{stats['air_pct']:4.1f}% "
                f"bursts={stats['n_bursts']:2d} | {title[:44]}",
                flush=True,
            )

    (RAW_DIR / "provenance_raw.json").write_text(
        json.dumps(
            {
                "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "license_policy": "Strict CC0 1.0 Public Domain only",
                "count": len(records),
                "items": records,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"\nSCOUT_DONE total={len(records)}", flush=True)


if __name__ == "__main__":
    main()
