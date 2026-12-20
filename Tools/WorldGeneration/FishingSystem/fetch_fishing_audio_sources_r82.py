"""FishingCabin-R82: Fetch & Strictly Verify CC0-1.0 Real-Recorded Fishing Foley Sources from Freesound.

Checks every Freesound HTML page for exact `creativecommons.org/publicdomain/zero/1.0` declaration,
downloads public HQ previews cleanly via local proxy (127.0.0.1:7897 if active), computes SHA-256,
decodes to 48 kHz analysis metrics, and writes `sources_manifest.json` + `LICENSE_CC0.txt`.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

import imageio_ffmpeg
import numpy as np
import requests

OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\FishingSystem\R82_RealisticAudio_20261220")
SRC_DIR = OUT_ROOT / "Sources"
SRC_DIR.mkdir(parents=True, exist_ok=True)

CANDIDATES = [
    # 1. Real Bamboo Fishing Rod Cast Whip / Air-Cut Whoosh
    ("whoosh_cast_725426",     "mwchristian95",        725426),  # Fishing Rod Cast - Swoosh
    ("whoosh_cast_725425",     "mwchristian95",        725425),  # Fishing Reel Cast W/ Splash
    ("whoosh_bamboo_855844",   "Sadiquecat",           855844),  # Whoosh - Long Bamboo stick - OS ST 13
    ("whoosh_throw_464697",    "BranndyBottle",        464697),  # fishingreel_throw.wav
    ("whoosh_bamboo_60013",    "qubodup",              60013),   # Whoosh (bamboo stick)
    ("whoosh_bamboo_60030",    "qubodup",              60030),   # Swosh / Whoosh / Air Cut (bamboo stick)
    # 2. Real Bait / Lure / Sinker Water Plop & Splash
    ("plop_lure_853279",       "el_boss",              853279),  # Fishing Lure Plop Water - Game SFX
    ("plop_cast_853287",       "el_boss",              853287),  # Casting Fishing Rod for Game Fishing SFX
    ("plop_stone_420227",      "14FPanska_Nemec_Petr", 420227),  # 37 - 2 Water drop - stone.WAV
    ("plop_stone_342457",      "reklamacja",           342457),  # stone in the water 080117-002 drop
    ("plop_splash_164596",     "deleted_user_2104797", 164596),  # Water splash 5.wav
    ("plop_stream_873316",     "CAT-FOX_ALEX",         873316),  # Water_Throw Stone In Stream
    ("plop_zoomh2_212143",     "qubodup",              212143),  # SPLASH (Zoom H2)
    # 3. Real Spinning / Brass Fly Fishing Reel Metal Ratchet & Winding
    ("reel_flywind_507078",    "paulprit",             507078),  # Angel Fly Fish Reel Slow Wind_1.wav
    ("reel_flyrun_507099",     "paulprit",             507099),  # Fly Fishing Reel Running_5.wav
    ("reel_wind_831928",       "1bob",                 831928),  # Fishing reel winding
    ("reel_field_725424",      "mwchristian95",        725424),  # Fishing Reel
    ("reel_zoomh6_408252",     "170129",               408252),  # fishing reel.wav (Zoom H6)
    ("reel_spin_708225",       "Mythmazter",           708225),  # Fishing_Reel_1
    ("reel_spin_466205",       "Harrisando",           466205),  # FishingReel.wav
    ("ratchet_metal_181634",   "CapsLok",              181634),  # Tools Ratchet.wav
]

PROXIES = {"http": "http://127.0.0.1:7897", "https": "http://127.0.0.1:7897"}
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) FPSGAMEAudioCollector/1.0"}


def fetch_url(url: str, timeout: int = 40) -> requests.Response:
    try:
        r = requests.get(url, proxies=PROXIES, headers=HEADERS, timeout=timeout)
        r.raise_for_status()
        return r
    except Exception:
        r = requests.get(url, headers=HEADERS, timeout=timeout)
        r.raise_for_status()
        return r


def probe_audio(path: Path) -> dict:
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    res = subprocess.run(
        [ff, "-hide_banner", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", "48000", "-f", "f32le", "pipe:1"],
        check=True, capture_output=True,
    )
    x = np.frombuffer(res.stdout, dtype="<f4").astype(np.float64)
    dur = len(x) / 48000.0
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    rms = float(np.sqrt(np.mean(x * x))) if len(x) else 0.0
    return {
        "duration_s": round(dur, 3),
        "peak_dbfs": round(20.0 * np.log10(max(peak, 1e-9)), 2),
        "rms_dbfs": round(20.0 * np.log10(max(rms, 1e-9)), 2),
    }


def main():
    records = []
    for role, author, sid in CANDIDATES:
        page_url = f"https://freesound.org/people/{author}/sounds/{sid}/"
        html_path = SRC_DIR / f"{sid}_{role}_page.html"
        try:
            if html_path.is_file():
                html = html_path.read_text(encoding="utf-8", errors="ignore")
            else:
                resp = fetch_url(page_url)
                html = resp.text
                html_path.write_text(html, encoding="utf-8")

            is_cc0 = "creativecommons.org/publicdomain/zero/1.0" in html
            title_m = re.search(r"<title>(.*?)</title>", html, re.S)
            title = re.sub(r"\s+", " ", title_m.group(1)).strip() if title_m else f"sound_{sid}"
            # Find HQ preview URL (mp3 or ogg)
            mp3_m = re.search(r"https://cdn\.freesound\.org/previews/\d+/\d+_\d+-hq\.mp3", html)
            if not mp3_m:
                mp3_m = re.search(r"https://cdn\.freesound\.org/previews/\d+/\d+_\d+-lq\.mp3", html)
            if not is_cc0:
                print(f"[SKIP-NOT-CC0] {role} ({sid}): {title}", flush=True)
                continue
            if not mp3_m:
                print(f"[SKIP-NO-PREVIEW] {role} ({sid}): {title}", flush=True)
                continue

            dl_url = mp3_m.group(0)
            audio_path = SRC_DIR / f"{sid}_{role}_hq.mp3"
            if not audio_path.is_file():
                ar = fetch_url(dl_url)
                audio_path.write_bytes(ar.content)

            metrics = probe_audio(audio_path)
            sha = hashlib.sha256(audio_path.read_bytes()).hexdigest()
            rec = {
                "role": role,
                "sound_id": sid,
                "author": author,
                "title": title,
                "page_url": page_url,
                "download_url": dl_url,
                "license": "CC0-1.0",
                "original_lossless_master": False,
                "file": str(audio_path),
                "sha256": sha,
                **metrics,
            }
            records.append(rec)
            print(f"[OK-CC0] {role:22s} | dur={metrics['duration_s']:6.2f}s | peak={metrics['peak_dbfs']:6.1f}dB | rms={metrics['rms_dbfs']:6.1f}dB | {title[:55]}", flush=True)
        except Exception as ex:
            print(f"[ERR] {role} ({sid}): {ex}", flush=True)

    (OUT_ROOT / "sources_manifest.json").write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    lic_lines = [
        "FishingCabin-R82 Realistic Fishing Audio — CC0 1.0 Public Domain Source Provenance",
        "All downloaded Freesound pages were programmatically verified to carry CC0 1.0",
        "(https://creativecommons.org/publicdomain/zero/1.0/) declarations.",
        "Public HQ previews are retained honestly as lossy field/studio sources.",
        "",
    ]
    for r in records:
        lic_lines.append(f"- [{r['role']}] {r['title']} by {r['author']} | {r['page_url']} | CC0-1.0 | SHA256={r['sha256'][:16]}...")
    (OUT_ROOT / "LICENSE_CC0.txt").write_text("\n".join(lic_lines) + "\n", encoding="utf-8")
    print(f"\nFETCHED {len(records)}/{len(CANDIDATES)} verified CC0-1.0 sources -> {OUT_ROOT}", flush=True)


def search_cc0():
    queries = ["fishing reel", "fishing cast", "water plop", "stone drop water", "bamboo whoosh", "whip swish"]
    for q in queries:
        try:
            r = requests.get(
                "https://freesound.org/search/",
                params={"q": q, "f": 'license:"Creative Commons 0"', "s": "Score (default)"},
                proxies=PROXIES, headers=HEADERS, timeout=30,
            )
            r.raise_for_status()
            seen, hits = set(), []
            for m in re.finditer(r'href="(/people/([^/"]+)/sounds/(\d+)/)"[^>]*>([^<]+)<', r.text):
                _, user, sid, txt = m.group(1), m.group(2), int(m.group(3)), m.group(4).strip()
                if sid not in seen and txt and not txt.isdigit():
                    seen.add(sid)
                    hits.append((sid, user, txt))
                    if len(hits) >= 8:
                        break
            print(f"\n=== CC0 SEARCH: {q} ({len(hits)} hits) ===", flush=True)
            for sid, u, t in hits:
                print(f"  {sid:7d} | {u:22s} | {t}", flush=True)
        except Exception as ex:
            print(f"[SEARCH-ERR] {q}: {ex}", flush=True)


if __name__ == "__main__":
    import sys
    if "--search" in sys.argv:
        search_cc0()
    else:
        main()
