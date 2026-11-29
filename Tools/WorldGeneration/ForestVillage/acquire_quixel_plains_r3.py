"""Download 13 verified free Quixel Megascans 3D meadow wildflowers & pond aquatic plants via Fab public API.

Follows FPSGAME storage rule 4.1:
  Source root: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1/Fab
  Manifest:    F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1/fab-manifest-r3.json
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

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1")
FAB_ROOT = SRC_ROOT / "Fab"
FAB_ROOT.mkdir(parents=True, exist_ok=True)

SELECTION = [
    # 9 New Diverse 3D Meadow Wildflowers (Blue/Purple, Crimson/Pink, Golden Plumes, Lacy White, Shade Blooms)
    {"role": "plains_fl_blue_lupin",       "uid": "e652a744-2003-407e-abdf-745de209776a", "kind": "3d", "category": "flower_blue"},
    {"role": "plains_fl_field_poppy",      "uid": "66cb2706-bc30-4f26-92ec-cad48723bd4a", "kind": "3d", "category": "flower_red"},
    {"role": "plains_fl_goldenrods",       "uid": "d3fd133b-2160-4bbc-93b8-f8a0083e9689", "kind": "3d", "category": "flower_yellow"},
    {"role": "plains_fl_sea_campion",      "uid": "ea4f9fd0-1f35-43d9-a6a5-2958007e5b55", "kind": "3d", "category": "flower_white"},
    {"role": "plains_fl_herb_robert",      "uid": "b0a21363-4fc4-498b-8eca-bcf7c4e8466d", "kind": "3d", "category": "flower_pink"},
    {"role": "plains_fl_native_violet",    "uid": "5b73fe69-2911-4412-bcbf-787c46ddaf9e", "kind": "3d", "category": "flower_purple"},
    {"role": "plains_fl_rush_daffodil",    "uid": "dc7775d0-4839-4fbd-9357-806218064850", "kind": "3d", "category": "flower_yellow"},
    {"role": "plains_fl_wall_iris",        "uid": "b932351a-ae3b-498d-be42-d9f85222bcc5", "kind": "3d", "category": "flower_pond_iris"},
    {"role": "plains_fl_lily_valley",      "uid": "3528efbe-e631-4ad0-9ae1-0b977b7ea547", "kind": "3d", "category": "flower_shade"},
    # 4 New Pond Aquatic & Wetland Shore 3D Plants (Floating Water Lilies + Pond Margin Herbs)
    {"role": "plains_pond_lily_carolana",  "uid": "8eed0e35-6320-4611-a9a3-d28bd78550eb", "kind": "3d", "category": "pond_lily"},
    {"role": "plains_pond_lily_rembrandt", "uid": "96391dd8-2556-47cf-a3ff-de5634adf19d", "kind": "3d", "category": "pond_lily"},
    {"role": "plains_pond_arrowhead",      "uid": "8456d717-3c4e-4398-8bb4-95d47dcce345", "kind": "3d", "category": "pond_shore"},
    {"role": "plains_pond_marshcress",     "uid": "3f4d341e-fd84-4ae1-91d6-e0727a857ff7", "kind": "3d", "category": "pond_shore"},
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
    group = next((k for k in formats if k["assetFormatType"]["code"] == "gltf"), None)
    if not group:
        raise ValueError(f"Missing gltf format in {[k['assetFormatType']['code'] for k in formats]}")
    files = group["files"]
    for pat in ("_ue_mid.zip", "_mid.zip", "_ue_high.zip", "_high.zip", ".zip"):
        m = [t for t in files if t["name"].lower().endswith(pat)]
        if m:
            return "gltf", m[0]
    raise ValueError(f"No zip in gltf files: {[t['name'] for t in files]}")


def download_entry(entry):
    uid = entry["uid"]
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

    gltfs = sorted(str(p.relative_to(folder)).replace("\\", "/") for p in folder.rglob("*.gltf")) + sorted(
        str(p.relative_to(folder)).replace("\\", "/") for p in folder.rglob("*.glb")
    )
    texs = sorted(
        str(p.relative_to(folder)).replace("\\", "/")
        for p in folder.rglob("*")
        if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".exr", ".tif", ".tiff")
    )
    if not gltfs or not texs:
        raise RuntimeError(f"Incomplete 3D extraction for {uid}: gltfs={len(gltfs)}, texs={len(texs)}")

    receipt = {
        "role": entry["role"],
        "kind": entry["kind"],
        "category": entry["category"],
        "listing": uid,
        "title": d.get("title", ""),
        "seller": seller,
        "url": f"https://www.fab.com/listings/{uid}",
        "format": fmt_code,
        "archive": dst.name,
        "sha256": sha,
        "bytes": dst.stat().st_size,
        "gltf_files": gltfs,
        "texture_files": texs,
        "texture_count": len(texs),
    }
    (folder / "acquired.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[FAB-R3-OK] {entry['role']:26s} | {uid} | {receipt['title']} | gltf={len(gltfs)} tex={len(texs)}", flush=True)
    return receipt


def main():
    (FAB_ROOT / "selection-r3.json").write_text(json.dumps(SELECTION, indent=2, ensure_ascii=False), encoding="utf-8")
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(download_entry, SELECTION))
    manifest = {"acquired": results, "count": len(results)}
    (SRC_ROOT / "fab-manifest-r3.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FAB_PLAINS_R3_COMPLETE: {len(results)} assets -> {SRC_ROOT / 'fab-manifest-r3.json'}")


if __name__ == "__main__":
    main()
