"""Scout verified CC0-1.0 real studio recordings from Freesound for Thunder Judgment V2 R2.

Replaces synthetic cartoon sweeps with authentic atmospheric lightning cracks, deep tectonic
earth/rock eruption rumbles, colossal thunder booms, and real high-voltage electrical discharge.
Strictly verifies CC0-1.0 Public Domain license on every item and logs full SHA-256 provenance.
"""
from __future__ import annotations

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List

import httpx
import numpy as np
import soundfile as sf
from scipy import signal

AUDIO_DIR = Path(__file__).resolve().parent
SCOUT_DIR = AUDIO_DIR / "CC0_Scout"
PROXY = "http://127.0.0.1:7897"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}


def resample_audio(data: np.ndarray, orig_sr: int, target_sr: int = 48000) -> np.ndarray:
    if orig_sr == target_sr:
        return data
    from math import gcd
    g = gcd(orig_sr, target_sr)
    up, down = target_sr // g, orig_sr // g
    cols = [signal.resample_poly(data[:, ch], up, down) for ch in range(data.shape[1])]
    return np.stack(cols, axis=1)


def analyze_wav(data: np.ndarray, sr: int) -> Dict[str, Any]:
    mono = data.mean(axis=1)
    dur = len(mono) / float(sr)
    rms = float(np.sqrt(np.mean(mono * mono))) + 1e-12
    pk = float(np.max(np.abs(mono))) + 1e-12
    f, psd = signal.welch(mono, fs=sr, nperseg=min(4096, len(mono)))
    tot = float(psd.sum()) + 1e-12
    return {
        "duration_sec": round(dur, 2),
        "rms_dbfs": round(20.0 * float(np.log10(rms)), 2),
        "peak_dbfs": round(20.0 * float(np.log10(pk)), 2),
        "low_pct": round(100.0 * float(psd[f < 250.0].sum()) / tot, 1),
        "mid_pct": round(100.0 * float(psd[(f >= 250.0) & (f < 2500.0)].sum()) / tot, 1),
        "hi_pct": round(100.0 * float(psd[f >= 2500.0].sum()) / tot, 1),
    }


def scout_role(client: httpx.Client, role: str, queries: List[str], min_dur: float, max_dur: float, limit: int = 5):
    raw_dir = SCOUT_DIR / role / "Raw"
    wav_dir = SCOUT_DIR / role / "Wav48k"
    raw_dir.mkdir(parents=True, exist_ok=True)
    wav_dir.mkdir(parents=True, exist_ok=True)

    links: List[str] = []
    for q in queries:
        try:
            r = client.get(q)
            if r.status_code == 200:
                links.extend(re.findall(r'href="(/people/[^"]+/sounds/\d+/)"', r.text))
        except Exception as exc:
            print(f"  [{role}] search err: {exc}", flush=True)
    links = list(dict.fromkeys(links))[:16]
    print(f"\n=== [{role}] candidates: {len(links)} ===", flush=True)

    found = []
    seen = set()
    cand_rels = []
    for rel in links:
        m_id = re.search(r"/sounds/(\d+)/", rel)
        if not m_id or m_id.group(1) in seen:
            continue
        seen.add(m_id.group(1))
        cand_rels.append((m_id.group(1), rel))

    def fetch_one(sid: str, rel: str):
        page_url = "https://freesound.org" + rel
        try:
            pr = client.get(page_url)
            if pr.status_code != 200:
                return None
        except Exception:
            return None
        html = pr.text
        if "creativecommons.org/publicdomain/zero/1.0" not in html:
            return None
        m_ogg = re.search(r"(https://cdn\.freesound\.org/previews/\d+/\d+_\d+-hq\.ogg)", html)
        m_mp3 = re.search(r"(https://cdn\.freesound\.org/previews/\d+/\d+_\d+-hq\.mp3)", html)
        dl_url = m_ogg.group(1) if m_ogg else (m_mp3.group(1) if m_mp3 else None)
        if not dl_url:
            return None
        title_m = re.search(r"<title>([^<]+)</title>", html)
        title = title_m.group(1).replace("Freesound - ", "").strip() if title_m else rel
        if any(bad in title.lower() for bad in ("8bit", "8-bit", "retro", "cartoon", "laser", "synth", "chiptune", "gameboy")):
            return None
        author = rel.split("/")[2]
        ext = ".ogg" if dl_url.endswith(".ogg") else ".mp3"
        raw_path = raw_dir / f"fs_{sid}_{author}{ext}"
        wav_path = wav_dir / f"fs_{sid}_{author}.wav"

        if raw_path.exists() and raw_path.stat().st_size >= 2000:
            raw_bytes = raw_path.read_bytes()
        else:
            try:
                dr = client.get(dl_url)
                if dr.status_code != 200 or len(dr.content) < 2000:
                    return None
            except Exception:
                return None
            raw_bytes = dr.content
            raw_path.write_bytes(raw_bytes)
        sha = hashlib.sha256(raw_bytes).hexdigest()

        try:
            data, sr = sf.read(str(raw_path), always_2d=True)
            data = data.astype(np.float64)
            dur = len(data) / float(sr)
            if dur < min_dur or dur > max_dur:
                raw_path.unlink(missing_ok=True)
                return None
            mono = data.mean(axis=1, keepdims=True)
            data48 = resample_audio(mono, sr, 48000)
            sf.write(str(wav_path), data48.astype(np.float32), 48000, subtype="PCM_24")
            stats = analyze_wav(data48, 48000)
        except Exception:
            raw_path.unlink(missing_ok=True)
            return None

        return {
            "source": "Freesound",
            "id": sid,
            "author": author,
            "title": title,
            "page_url": page_url,
            "download_url": dl_url,
            "license": "CC0-1.0",
            "raw_file": str(raw_path.relative_to(AUDIO_DIR).as_posix()),
            "wav_file": str(wav_path.relative_to(AUDIO_DIR).as_posix()),
            "sha256": sha,
            **stats,
        }

    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(fetch_one, sid, rel) for sid, rel in cand_rels[:14]]
        for fut in as_completed(futs):
            entry = fut.result()
            if entry:
                found.append(entry)
                print(
                    f"  OK #{len(found)} {Path(entry['wav_file']).name:34s} {entry['duration_sec']:5.2f}s "
                    f"rms={entry['rms_dbfs']:6.1f} L/M/H={entry['low_pct']:.0f}/{entry['mid_pct']:.0f}/{entry['hi_pct']:.0f} | {entry['title'][:52]}",
                    flush=True,
                )
                if len(found) >= limit:
                    break
    return found


def main():
    SCOUT_DIR.mkdir(parents=True, exist_ok=True)
    roles = {
        "01_thunder_crack": (
            [
                "https://freesound.org/search/?q=lightning+strike+crack&f=license%3A%22Creative+Commons+0%22",
                "https://freesound.org/search/?q=thunderclap+close&f=license%3A%22Creative+Commons+0%22",
            ],
            1.0, 20.0, 4,
        ),
        "02_earth_rock_erupt": (
            [
                "https://freesound.org/search/?q=rock+crumble+heavy&f=license%3A%22Creative+Commons+0%22",
                "https://freesound.org/search/?q=earthquake+rumble&f=license%3A%22Creative+Commons+0%22",
            ],
            1.2, 22.0, 4,
        ),
        "03_explosion_boom": (
            [
                "https://freesound.org/search/?q=explosion+deep+boom&f=license%3A%22Creative+Commons+0%22",
                "https://freesound.org/search/?q=cannon+boom+impact&f=license%3A%22Creative+Commons+0%22",
            ],
            1.2, 18.0, 4,
        ),
        "04_hv_tesla_hum": (
            [
                "https://freesound.org/search/?q=electric+arc+high+voltage&f=license%3A%22Creative+Commons+0%22",
                "https://freesound.org/search/?q=transformer+hum+electricity&f=license%3A%22Creative+Commons+0%22",
            ],
            1.5, 25.0, 4,
        ),
    }

    manifest = {}
    with httpx.Client(proxy=PROXY, headers=HEADERS, timeout=9.0, follow_redirects=True) as client:
        for role, (qs, lo, hi, lim) in roles.items():
            manifest[role] = scout_role(client, role, qs, lo, hi, lim)
    out = SCOUT_DIR / "cc0_scout_manifest.json"
    out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nSCOUT_DONE", out, flush=True)


if __name__ == "__main__":
    main()
