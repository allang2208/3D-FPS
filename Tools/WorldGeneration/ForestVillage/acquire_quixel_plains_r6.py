"""Download verified free Quixel Megascans / Megaplants broad-crown trees & flowering forest-edge shrubs via Fab public API.

Follows FPSGAME storage rule 4.1:
  Source root: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1/Fab
  Manifest:    F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1/fab-manifest-r6.json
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
    # 3 Broad-Crown / Riparian Deciduous Trees (Megaplants USD binary packages)
    {"role": "plains_tree_english_oak",   "uid": "83642c38-7661-4df1-8629-0422e1898d26", "kind": "usd",  "category": "tree_oak"},
    {"role": "plains_tree_silver_birch",  "uid": "94262633-61ed-4f4b-993e-dbc24af3e6ba", "kind": "usd",  "category": "tree_birch"},
    {"role": "plains_tree_goat_willow",   "uid": "7186b73d-7bca-4095-b195-15f050262c64", "kind": "usd",  "category": "tree_willow"},
    # 3 Flowering Woodland-Edge Shrubs (Wild Rose x2 + Elderberry)
    {"role": "plains_shrub_beach_rose",   "uid": "d70e1181-f58e-4e8d-b22a-e6c1864770e8", "kind": "usd",  "category": "shrub_rose"},
    {"role": "plains_shrub_rose_hip",     "uid": "07e36f85-9470-44ef-a799-f7634aa0e62d", "kind": "gltf", "category": "shrub_rose_hip"},
    {"role": "plains_shrub_elderberry",   "uid": "d72dd7bb-d514-4a14-8b4b-3333c99057fb", "kind": "gltf", "category": "shrub_elderberry"},
]

BASE = "https://www.fab.com/i/listings"
TLS = threading.local()


def req(url, **kw):
    if not hasattr(TLS, "session"):
        s = requests.Session()
        s.headers.update({"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        s.mount(
            "https://",
            HTTPAdapter(max_retries=Retry(total=4, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])),
        )
        TLS.session = s
    resp = TLS.session.get(url, timeout=(20, 180), **kw)
    resp.raise_for_status()
    return resp


def pick_archive(formats, kind):
    group = next((k for k in formats if k["assetFormatType"]["code"] == kind), None)
    if not group:
        raise ValueError(f"Missing {kind} format in {[k['assetFormatType']['code'] for k in formats]}")
    files = group["files"]
    if kind == "gltf":
        for pat in ("_ue_mid.zip", "_mid.zip", "_ue_high.zip", "_high.zip", ".zip"):
            m = [t for t in files if t["name"].lower().endswith(pat)]
            if m:
                return kind, m[0]
    elif kind == "usd":
        m = [t for t in files if t["name"].lower().endswith(".zip")]
        if m:
            return kind, m[0]
    raise ValueError(f"No zip in {kind} files: {[t['name'] for t in files]}")


def download_entry(entry):
    uid = entry["uid"]
    d = req(f"{BASE}/{uid}").json()
    seller = (d.get("user") or {}).get("sellerName", "")
    if seller not in ("Quixel Megascans", "Quixel Megaplants"):
        raise ValueError(f"Unexpected seller for {uid}: {seller}")
    free = bool(d.get("isFree")) or all(
        ((x.get("priceTier") or {}).get("price", 1) == 0)
        for x in d.get("licenses", [])
        if isinstance(x, dict) and isinstance(x.get("priceTier"), dict)
    )
    if not free:
        raise ValueError(f"Listing {uid} is not free")

    folder = FAB_ROOT / entry["role"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "listing.json").write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")

    formats = req(f"{BASE}/{uid}/asset-formats").json()
    fmt_code, fobj = pick_archive(formats, entry["kind"])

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

    mesh_files = sorted(
        str(p.relative_to(folder)).replace("\\", "/")
        for p in folder.rglob("*")
        if p.suffix.lower() in (".gltf", ".glb", ".usd", ".usdc", ".usda", ".usdz", ".fbx")
    )
    tex_files = sorted(
        str(p.relative_to(folder)).replace("\\", "/")
        for p in folder.rglob("*")
        if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".exr", ".tif", ".tiff")
    )
    if not mesh_files:
        raise RuntimeError(f"No 3D files extracted for {uid}")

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
        "mesh_files": mesh_files,
        "texture_files": tex_files,
        "texture_count": len(tex_files),
    }
    (folder / "acquired.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"[FAB-R6-OK] {entry['role']:26s} | {uid} | {receipt['title']} | {dst.name} ({dst.stat().st_size/1e6:.1f}MB) | meshes={len(mesh_files)} tex={len(tex_files)}",
        flush=True,
    )
    return receipt


def main():
    (FAB_ROOT / "selection-r6.json").write_text(json.dumps(SELECTION, indent=2, ensure_ascii=False), encoding="utf-8")
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(download_entry, SELECTION))
    manifest = {"acquired": results, "count": len(results)}
    (SRC_ROOT / "fab-manifest-r6.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FAB_PLAINS_R6_COMPLETE: {len(results)} assets -> {SRC_ROOT / 'fab-manifest-r6.json'}")


if __name__ == "__main__":
    main()
