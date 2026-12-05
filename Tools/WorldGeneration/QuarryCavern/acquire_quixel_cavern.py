"""Download 5 verified free Quixel Megascans subterranean cave & mine PBR surfaces via Fab public API.

Follows FPSGAME storage rule 4.1:
  Source root: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R1/Fab
  Manifest:    F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R1/fab-manifest.json
"""
import hashlib
import json
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R1")
FAB_ROOT = SRC_ROOT / "Fab"
FAB_ROOT.mkdir(parents=True, exist_ok=True)

SELECTION = [
    {"role": "cavern_stone_wall",  "uid": "00945050-c221-494f-bb1f-79df3f4090a9", "kind": "surface", "category": "cave_wall"},
    {"role": "cavern_rock_raw",    "uid": "4de392b5-2e2c-4025-8667-ae8a95f2293f", "kind": "surface", "category": "cave_rock"},
    {"role": "cavern_coal_floor",  "uid": "161fb180-8eee-4c23-9119-afcd9090d010", "kind": "surface", "category": "mine_floor"},
    {"role": "cavern_dark_cliff",  "uid": "7caa5113-fc45-4a91-9683-a942c7c21e78", "kind": "surface", "category": "dark_bedrock"},
    {"role": "cavern_coal_debris", "uid": "6d4f763b-35c6-41be-9568-97923358950d", "kind": "surface", "category": "ore_seam"},
]

BACKUPS = {
    "cavern_stone_wall":  ["1184ba2c-4fde-49a2-b770-ba5de21fe91a", "c88f7f3b-bb08-4e38-8ee5-67e120e99ae1"],
    "cavern_rock_raw":    ["5fc66c1c-7dfd-4e4c-ae11-882c25c1d9e4", "181fafb5-46e5-41bf-af3b-d4a5ad768682"],
    "cavern_coal_floor":  ["83550d6e-50a8-4493-ba20-09dbaa30ac4d", "0315400f-1177-4b25-a538-852dabdd416a"],
    "cavern_dark_cliff":  ["975dd55b-a53f-4ce7-84f6-94a096250631", "f53f0b71-fd1e-4c8b-9e65-bda485469f86"],
    "cavern_coal_debris": ["83550d6e-50a8-4493-ba20-09dbaa30ac4d"],
}

BASE = "https://www.fab.com/i/listings"
TLS = threading.local()


def req(url, **kw):
    if not hasattr(TLS, "session"):
        s = requests.Session()
        s.mount(
            "https://",
            HTTPAdapter(max_retries=Retry(total=4, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])),
        )
        TLS.session = s
    resp = TLS.session.get(url, timeout=(15, 120), **kw)
    resp.raise_for_status()
    return resp


def pick_archive(formats):
    for code in ("texture-set", "gltf", "additional-files"):
        group = next((k for k in formats if k["assetFormatType"]["code"] == code), None)
        if not group:
            continue
        files = group["files"]
        for pat in ("_2k.zip", "_ue_mid.zip", "_mid.zip", "_ue_high.zip", ".zip"):
            m = [t for t in files if t["name"].lower().endswith(pat)]
            if m:
                return code, m[0]
    raise ValueError(f"No surface zip in formats: {[k['assetFormatType']['code'] for k in formats]}")


def download_uid(entry, uid):
    d = req(f"{BASE}/{uid}").json()
    seller = (d.get("user") or {}).get("sellerName", "")
    if seller != "Quixel Megascans":
        raise ValueError(f"Unexpected seller for {uid}: {seller}")
    free = bool(d.get("isFree")) or all(
        ((x.get("priceTier") or {}).get("price", 1) == 0) for x in d.get("licenses", []) if isinstance(x, dict)
    )
    if not free:
        raise ValueError(f"Listing {uid} is not free")

    folder = FAB_ROOT / entry["role"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "listing.json").write_text(json.dumps(d, indent=2), encoding="utf-8")

    formats = req(f"{BASE}/{uid}/asset-formats").json()
    fmt_code, fobj = pick_archive(formats)
    fid = fobj["uid"]
    links = req(f"{BASE}/{uid}/asset-formats/{fmt_code}/files/{fid}/download-info").json()["downloadInfo"]
    url = next(x["downloadUrl"] for x in links if x["type"] == "binary")
    zip_path = folder / fobj["name"]
    extract_dir = folder / "extracted"

    if not zip_path.exists() or zip_path.stat().st_size < 1024:
        r = req(url, stream=True)
        h = hashlib.sha256()
        with open(zip_path, "wb") as out:
            for chunk in r.iter_content(chunk_size=131072):
                if chunk:
                    out.write(chunk)
                    h.update(chunk)
        digest = h.hexdigest()
    else:
        digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()

    if not extract_dir.exists() or not any(extract_dir.rglob("*.*")):
        extract_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)

    imgs = sorted(
        str(p.relative_to(folder))
        for p in extract_dir.rglob("*")
        if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".exr", ".tga")
    )
    return {
        "role": entry["role"],
        "uid": uid,
        "title": d.get("title", ""),
        "seller": seller,
        "format": fmt_code,
        "archive": fobj["name"],
        "sha256": digest,
        "bytes": zip_path.stat().st_size,
        "textures": imgs,
    }


def worker(entry):
    candidates = [entry["uid"]] + BACKUPS.get(entry["role"], [])
    last_err = None
    for uid in candidates:
        try:
            res = download_uid(entry, uid)
            print(f"OK {entry['role']:20s} <- {res['title']} ({len(res['textures'])} textures, {res['bytes']//1024} KB)")
            return res
        except Exception as e:
            last_err = e
            print(f"RETRY {entry['role']} ({uid}): {e}")
    raise RuntimeError(f"Failed {entry['role']}: {last_err}")


def main():
    with ThreadPoolExecutor(max_workers=5) as ex:
        results = list(ex.map(worker, SELECTION))
    manifest = {"batch": "QuarryCavern-R1", "source_root": str(FAB_ROOT), "assets": results}
    mpath = SRC_ROOT / "fab-manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"MANIFEST SAVED: {mpath} ({len(results)} Quixel surfaces)")


if __name__ == "__main__":
    main()
