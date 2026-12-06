"""Download verified free Quixel Megascans surfaces & decals for IronMine-R1 (M1-M5) via Fab public API.

Follows FPSGAME storage rule 4.1:
  Source root: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R1/Fab
  Manifest:    F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R1/fab-manifest.json
"""
from __future__ import annotations

import hashlib
import json
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R1")
FAB_ROOT = SRC_ROOT / "Fab"
FAB_ROOT.mkdir(parents=True, exist_ok=True)

SELECTION = [
    # M1: Ironstone / Hematite Stratified Cliff Surfaces
    {"role": "m1_ironstone_cliff_layered", "uid": "735138b2-e1cc-4687-9099-9ca5bda4469d", "kind": "surface", "category": "M1_cliff"},
    {"role": "m1_sandstone_cliff_weathered", "uid": "509781eb-b28f-441f-ae60-b9cf9140bf6e", "kind": "surface", "category": "M1_cliff"},
    # M2: Red-Ochre Iron Ore Gravel & Quarry Dirt Ground
    {"role": "m2_icelandic_red_gravel", "uid": "e9ed6210-d2e4-49cf-9077-f065d4656de0", "kind": "surface", "category": "M2_ground"},
    {"role": "m2_gravel_on_soil", "uid": "d1f24f95-7093-4bb0-8aea-afeb7eec805d", "kind": "surface", "category": "M2_ground"},
    # M3: Coal Slag / Clinker & Ash Ground
    {"role": "m3_coal_debris", "uid": "6d4f763b-35c6-41be-9568-97923358950d", "kind": "surface", "category": "M3_slag"},
    {"role": "m3_coal_ash", "uid": "83550d6e-50a8-4493-ba20-09dbaa30ac4d", "kind": "surface", "category": "M3_slag"},
    # M4: Rust Debris & Oxide Leakage Decals
    {"role": "m4_rust_debris_decal", "uid": "9643892a-6039-4bad-bb3f-ae494e90d3c2", "kind": "surface", "category": "M4_decal"},
    {"role": "m4_oxide_leak_decal", "uid": "ff00c083-8e31-435e-8dfc-6b2c4528eea3", "kind": "surface", "category": "M4_decal"},
    # M5: Charred / Dark Weathered Mine Timber + Rusty Forged Iron
    {"role": "m5_burnt_wood_decal", "uid": "defd8566-a2ff-4206-9922-3280ec952901", "kind": "surface", "category": "M5_decal"},
    {"role": "m5_worn_wood_planks", "uid": "36a0fb15-fa6b-49a1-a56d-71d38d339c7f", "kind": "surface", "category": "M5_timber"},
    {"role": "m5_rusty_metal", "uid": "0f3590ca-1022-4590-8e2f-2d016df91b8a", "kind": "surface", "category": "M5_metal"},
]

BACKUPS = {
    "m1_ironstone_cliff_layered": ["e303637d-ac85-4b3b-8abd-856191b2e251", "22762313-071f-4017-a721-b29c5a2f1a87"],
    "m1_sandstone_cliff_weathered": ["7fd02ac5-ba9e-41e6-8735-56ae80206e20", "40961bd6-1210-42a4-a05b-66d46b08a2b6"],
    "m2_icelandic_red_gravel": ["f3542834-4a65-4eed-8d4c-4391efd32d64", "75f921ad-5237-48a4-af5d-0a75f3570272"],
    "m2_gravel_on_soil": ["bd7b30e4-3762-4bba-abd3-22c39aead831", "6fe7b621-ea13-4218-b2e4-ec70ddfda3b4"],
    "m3_coal_debris": ["264a13f1-81ec-4bc2-82b8-561a4958e2ab", "e6ffee46-3f45-4706-9c1d-37cf9116f5f4"],
    "m3_coal_ash": ["7e20967d-d073-46a6-a9c5-93a2efbac2e0", "0803fc58-69de-47aa-bf90-bc2e2fb73ed1"],
    "m4_rust_debris_decal": ["9aefe806-c01e-440a-8ab4-b3463cbc7107", "36df0588-bcd1-4036-8a89-335e21ce96d5"],
    "m4_oxide_leak_decal": ["222f00a8-11a2-4e82-b429-d40d836de0c7", "6b189208-daff-426c-8f04-69327aaa657b"],
    "m5_worn_wood_planks": ["2f3201b4-93a0-4c86-a154-ee31e35b2781", "8adf7249-6e50-4b27-b310-ac1dd0fcf1b7"],
    "m5_rusty_metal": ["b165d2ff-211a-46aa-87d9-cb19ce309b9e", "54c7decd-5aac-491c-ad3f-cdfde8d4b1c8"],
}

BASE = "https://www.fab.com/i/listings"
TLS = threading.local()


def req(url, **kw):
    if not hasattr(TLS, "session"):
        s = requests.Session()
        s.headers["User-Agent"] = "Mozilla/5.0"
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
        for pat in ("_ue_mid.zip", "_mid.zip", "_2k.zip", "_ue_high.zip", "_high.zip", ".zip"):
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

    dst = folder / fobj["name"]
    if not dst.exists():
        links = req(f"{BASE}/{uid}/asset-formats/{fmt_code}/files/{fobj['uid']}/download-info").json()["downloadInfo"]
        link = next(x["downloadUrl"] for x in links if x["type"] == "binary")
        tmp = dst.with_suffix(".part")
        with req(link, stream=True) as rr, tmp.open("wb") as out:
            for chunk in rr.iter_content(1024 * 1024):
                out.write(chunk)
        if fobj.get("fileSize") and tmp.stat().st_size != fobj["fileSize"]:
            raise IOError(f"Size mismatch for {uid}: {tmp.stat().st_size} != {fobj['fileSize']}")
        tmp.replace(dst)

    with zipfile.ZipFile(dst) as z:
        for member in z.namelist():
            if not (folder / member).resolve().is_relative_to(folder.resolve()):
                raise ValueError(f"Unsafe zip member: {member}")
        z.extractall(folder)

    with dst.open("rb") as fh:
        sha = hashlib.file_digest(fh, "sha256").hexdigest()

    tex_files = sorted(
        str(p.relative_to(folder)).replace("\\", "/")
        for p in folder.rglob("*")
        if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png", ".exr", ".tga")
    )
    return {
        "role": entry["role"],
        "category": entry["category"],
        "uid": uid,
        "title": d.get("title", ""),
        "seller": seller,
        "format": fmt_code,
        "archive": fobj["name"],
        "bytes": dst.stat().st_size,
        "sha256": sha,
        "textures": tex_files,
        "folder": str(folder),
    }


def process(entry):
    candidates = [entry["uid"]] + BACKUPS.get(entry["role"], [])
    last_err = None
    for uid in candidates:
        try:
            rec = download_uid(entry, uid)
            print(f"[FAB-OK] {entry['role']:<30} | {rec['title']:<28} | {rec['bytes']/1e6:5.1f} MB | tex={len(rec['textures'])}", flush=True)
            return rec
        except Exception as exc:
            last_err = exc
            print(f"[FAB-RETRY] {entry['role']} uid={uid} failed: {exc}", flush=True)
    raise RuntimeError(f"All candidates failed for {entry['role']}: {last_err}")


def main():
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(process, SELECTION))
    manifest = {
        "batch": "IronMine-R1",
        "acquired_utc": datetime.now(timezone.utc).isoformat(),
        "count": len(results),
        "assets": results,
    }
    mpath = SRC_ROOT / "fab-manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[FAB-DONE] Acquired {len(results)}/{len(SELECTION)} Quixel Megascans packs -> {mpath}", flush=True)


if __name__ == "__main__":
    main()
