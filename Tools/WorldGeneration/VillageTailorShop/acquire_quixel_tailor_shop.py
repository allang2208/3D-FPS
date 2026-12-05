"""Download 9 verified free Quixel Megascans PBR surfaces for Village Tailor Shop (Plot 08) via Fab public API.

Follows FPSGAME storage rule 4.1:
  Source root: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTailorShop/Fab
  Manifest:    F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTailorShop/fab-manifest.json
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

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTailorShop")
FAB_ROOT = SRC_ROOT / "Fab"
FAB_ROOT.mkdir(parents=True, exist_ok=True)

SELECTION = [
    {"role": "stone_dado",         "uid": "b07ba8c2-9def-42fe-994b-a46d28aa0c56", "backups": ["590fa9e2-eb48-4131-8d4d-4eea87d496ac", "c75d016c-c908-40dd-9a07-4e2e4edc719d"]},
    {"role": "stone_rubble",       "uid": "590fa9e2-eb48-4131-8d4d-4eea87d496ac", "backups": ["aae0ce79-85b8-429e-a684-81ab699e5563", "d8158c0d-8df2-46c8-8b2f-04e4fa8310ad"]},
    {"role": "lime_plaster",       "uid": "1297b8b6-c073-4d18-a834-c4c52893d7f6", "backups": ["e4513a33-b69e-442e-b3c6-355e1e937ee1", "13f43901-adf4-4706-9dcd-8e83bb6e150e"]},
    {"role": "oak_floor",          "uid": "01d89ade-2ad8-4140-9727-7386dc3a6a32", "backups": ["a516fdd3-7ca5-4b1a-8435-6249a4366b46", "b76e2f6f-4462-43ef-8ab9-2a27ad972dc8"]},
    {"role": "dark_timber",        "uid": "36a0fb15-fa6b-49a1-a56d-71d38d339c7f", "backups": ["8adf7249-6e50-4b27-b310-ac1dd0fcf1b7", "2f3201b4-93a0-4c86-a154-ee31e35b2781"]},
    {"role": "roof_tiles",         "uid": "92cabbd6-4518-4243-92fa-ae5e3b88ba4b", "backups": ["9303c8fc-27ac-4681-ba19-8538254c09ec", "96b8ae5a-3ab7-4055-80c9-fc358f428996"]},
    {"role": "fabric_wool",        "uid": "100cc139-f92f-4068-a369-0576899a480d", "backups": ["bb875143-5df0-42be-a8f7-5937b25660e4", "b9ad9534-9f0e-447f-bd1e-a55a2f49aa17"]},
    {"role": "fabric_linen",       "uid": "5b36dee7-0dfc-4d85-929f-85e07554b807", "backups": ["c8bdbf72-6b2d-45be-a6bf-a9f2fac235eb", "60b9ca37-09eb-4393-b90e-f1d9c474f8b9"]},
    {"role": "fabric_twill",       "uid": "b69fccb7-5e91-4d23-9c21-4dc6ff691cbe", "backups": ["ba9267de-441e-4cd5-9b85-cc279fd9634f", "83ff7c89-d525-4fae-bd8c-4f18dac106a8"]},
    {"role": "leather_worn",       "uid": "029834fd-606a-4661-9129-92e31106ab76", "backups": ["e54015f4-d8b5-41bc-9ba5-e346e02fe14c", "b4286750-a32f-48ed-9401-169fa7590016"]},
]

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
        for pat in ("_2k.zip", "_ue_mid.zip", "_mid.zip", "_4k.zip", "_ue_high.zip", ".zip"):
            m = [t for t in files if t["name"].lower().endswith(pat)]
            if m:
                return code, m[0]
    raise ValueError(f"No surface zip in formats: {[k['assetFormatType']['code'] for k in formats]}")


def download_uid(role, uid):
    d = req(f"{BASE}/{uid}").json()
    seller = (d.get("user") or {}).get("sellerName", "")
    if seller != "Quixel Megascans":
        raise ValueError(f"Unexpected seller for {uid}: {seller}")
    free = bool(d.get("isFree")) or all(
        ((x.get("priceTier") or {}).get("price", 1) == 0) for x in d.get("licenses", []) if isinstance(x, dict)
    )
    if not free:
        raise ValueError(f"Listing {uid} is not free")

    folder = FAB_ROOT / role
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

    texs = sorted(
        str(p.relative_to(folder)).replace("\\", "/")
        for p in folder.rglob("*")
        if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".exr", ".tif", ".tiff")
    )
    if not texs:
        raise RuntimeError(f"Incomplete surface extraction for {uid}: texs=0")

    receipt = {
        "role": role,
        "listing": uid,
        "title": d.get("title", ""),
        "seller": seller,
        "url": f"https://www.fab.com/listings/{uid}",
        "format": fmt_code,
        "archive": dst.name,
        "sha256": sha,
        "bytes": dst.stat().st_size,
        "texture_files": texs,
        "texture_count": len(texs),
    }
    (folder / "acquired.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    return receipt


def process_entry(entry):
    role = entry["role"]
    candidates = [entry["uid"]] + list(entry.get("backups", []))
    last_err = None
    for uid in candidates:
        try:
            r = download_uid(role, uid)
            print(f"[OK] {role:16s} | {r['title'][:36]:36s} | {r['bytes']/1e6:5.1f} MB | {r['texture_count']} texs | {uid}")
            return r
        except Exception as e:
            print(f"[RETRY] {role} uid={uid}: {e}")
            last_err = e
    raise RuntimeError(f"All candidates failed for {role}: {last_err}")


def main():
    with ThreadPoolExecutor(max_workers=5) as ex:
        results = list(ex.map(process_entry, SELECTION))
    manifest = {
        "project": "HillsVillageTailorShop",
        "source": "Fab Quixel Megascans (Free)",
        "count": len(results),
        "surfaces": results,
    }
    out = SRC_ROOT / "fab-manifest.json"
    out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FAB_MANIFEST_WRITTEN count={len(results)} path={out}")


if __name__ == "__main__":
    main()
