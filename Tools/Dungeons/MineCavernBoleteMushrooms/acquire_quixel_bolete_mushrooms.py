"""Download both official FREE Quixel Megascans 'Bolete Mushrooms' packs via Fab public API.

Follows FPSGAME WORKFLOW.md §4.1:
  Source root: F:/FPSGAMEData/ArtProduction/SourceAssets/MineCavernBoleteMushrooms/Fab
  Manifest:    F:/FPSGAMEData/ArtProduction/SourceAssets/MineCavernBoleteMushrooms/fab-manifest.json
"""
from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/MineCavernBoleteMushrooms")
FAB_ROOT = SRC_ROOT / "Fab"
FAB_ROOT.mkdir(parents=True, exist_ok=True)

PACKS = [
    {"role": "bolete_qdzrt", "uid": "6c750219-c6fb-437c-8db2-209c4e90ac8a"},
    {"role": "bolete_pdvcb", "uid": "83c5683b-19c3-483f-bf9e-1e2c35de1ba8"},
]

BASE = "https://www.fab.com/i/listings"


def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    s.mount(
        "https://",
        HTTPAdapter(max_retries=Retry(total=4, backoff_factor=1.0, status_forcelist=[429, 500, 502, 503, 504])),
    )
    return s


def pick_archive(formats: list[dict]):
    # Prefer gltf UE mid/high zip (contains clean LOD0..N glTF + 2K/4K BaseColor/Normal/ORM maps!)
    # Fallback to fbx mid/high zip if needed.
    for code in ("gltf", "fbx"):
        group = next((g for g in formats if g["assetFormatType"]["code"] == code), None)
        if not group:
            continue
        files = group.get("files", [])
        for pat in ("_ue_mid.zip", "_mid.zip", "_ue_high.zip", "_high.zip", ".zip"):
            m = [fi for fi in files if fi["name"].lower().endswith(pat)]
            if m:
                return code, m[0]
    raise RuntimeError(f"No suitable zip found in {[g['assetFormatType']['code'] for g in formats]}")


def download_pack(s: requests.Session, spec: dict) -> dict:
    uid = spec["uid"]
    role = spec["role"]
    listing = s.get(f"{BASE}/{uid}", timeout=20).json()
    seller = (listing.get("user") or {}).get("sellerName", "")
    if seller != "Quixel Megascans":
        raise RuntimeError(f"Unexpected seller {seller} for {uid}")
    prices = [((x.get("priceTier") or {}).get("price", 1)) for x in listing.get("licenses", []) if isinstance(x, dict)]
    if not (listing.get("isFree") or (prices and all(p == 0 for p in prices))):
        raise RuntimeError(f"Listing {uid} is not free: prices={prices}")

    fmts = s.get(f"{BASE}/{uid}/asset-formats", timeout=20).json()
    fmt_code, fobj = pick_archive(fmts)
    di = s.get(f"{BASE}/{uid}/asset-formats/{fmt_code}/files/{fobj['uid']}/download-info", timeout=20).json()
    links = di["downloadInfo"]
    dl_url = next((x["downloadUrl"] for x in links if x.get("type") == "binary"), links[0]["downloadUrl"])

    out_dir = FAB_ROOT / role
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / fobj["name"]

    if not zip_path.is_file() or zip_path.stat().st_size == 0:
        print(f"[FAB-DL] {role} ({uid}) -> {fobj['name']} ...", flush=True)
        with s.get(dl_url, stream=True, timeout=(15, 180)) as resp:
            resp.raise_for_status()
            with open(zip_path, "wb") as fp:
                for chunk in resp.iter_content(chunk_size=1 << 18):
                    if chunk:
                        fp.write(chunk)
    sha256 = hashlib.sha256(zip_path.read_bytes()).hexdigest()

    ext_dir = out_dir / "extracted"
    ext_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(ext_dir)
        members = zf.namelist()

    print(f"[FAB-OK] {role}: {zip_path.name} ({zip_path.stat().st_size / 1e6:.2f} MB, {len(members)} files)", flush=True)
    for m in members:
        print(f"    {m}", flush=True)
    return {
        "role": role,
        "uid": uid,
        "title": listing.get("title", ""),
        "seller": seller,
        "format": fmt_code,
        "archive": str(zip_path),
        "extracted_dir": str(ext_dir),
        "size_bytes": zip_path.stat().st_size,
        "sha256": sha256,
        "members": members,
    }


def main():
    s = make_session()
    results = [download_pack(s, spec) for spec in PACKS]
    manifest_p = SRC_ROOT / "fab-manifest.json"
    manifest_p.write_text(json.dumps({"acquired": results}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FAB_BOLETE_DOWNLOAD_COMPLETE -> {manifest_p}")


if __name__ == "__main__":
    main()
