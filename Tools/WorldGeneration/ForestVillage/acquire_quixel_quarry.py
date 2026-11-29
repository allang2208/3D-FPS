"""Download verified free Quixel Megascans quarry assets (15 3D scans + 1 gravel ground surface) via Fab public API.

Follows FPSGAME storage rule 4.1:
  Source root: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryCamp-R1/Fab
  Manifest:    F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryCamp-R1/fab-manifest.json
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

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryCamp-R1")
FAB_ROOT = SRC_ROOT / "Fab"
FAB_ROOT.mkdir(parents=True, exist_ok=True)

SELECTION = [
    # Dressed / cut medieval limestone slabs & masonry blocks
    {"role": "quarry_limestone_slab_a", "uid": "e02988c0-9120-43d1-a1be-4eb1b83e5b84", "kind": "3d", "category": "stone_hero"},
    {"role": "quarry_limestone_slab_b", "uid": "6fb71592-9db4-440c-bbab-b76bad7e6be5", "kind": "3d", "category": "stone_hero"},
    {"role": "quarry_historic_slab",    "uid": "096ea935-1af5-415b-a745-e95e8d24f5d0", "kind": "3d", "category": "stone_hero"},
    {"role": "quarry_stone_step",       "uid": "86075fa8-b0bd-4bcb-a05e-35b6406f4dcd", "kind": "3d", "category": "stone_hero"},
    {"role": "quarry_wall_block",       "uid": "dfc2b341-e226-4507-a5a4-05b391365db9", "kind": "3d", "category": "stone_hero"},
    # Natural quarry limestone rocks & spoil rubble
    {"role": "quarry_limestone_rocks",  "uid": "796fb016-84b1-4920-82b1-ebde6dd40910", "kind": "3d", "category": "stone_scatter"},
    {"role": "quarry_limestone_rubble", "uid": "6a6bfa70-8307-4b76-b55f-7fad9cbfcdea", "kind": "3d", "category": "stone_scatter"},
    # Authentic medieval stonemason & quarry tools
    {"role": "quarry_mason_mallet",     "uid": "383cf543-d4ce-4b32-95cb-da7d89a59108", "kind": "3d", "category": "tool"},
    {"role": "quarry_iron_hammer",      "uid": "96ee40c5-f23b-4930-b4f6-255ff406b38b", "kind": "3d", "category": "tool"},
    {"role": "quarry_iron_shovel",      "uid": "15acc8f0-72cb-48bd-a182-4a97aea0ced9", "kind": "3d", "category": "tool"},
    {"role": "quarry_prybar",           "uid": "3741ac44-279b-4ba9-abaa-cdab2561abaa", "kind": "3d", "category": "tool"},
    # Rigging, haulage & camp utility props
    {"role": "quarry_double_pulley",    "uid": "e2c3b48e-15bb-416a-9b6d-d8913cbc1a20", "kind": "3d", "category": "prop"},
    {"role": "quarry_rope_coil",        "uid": "546b4c29-e884-4202-b77c-4a97d8e19d6e", "kind": "3d", "category": "prop"},
    {"role": "quarry_wheelbarrow",      "uid": "8c26b0e8-ff72-498b-bba2-f43c98643f77", "kind": "3d", "category": "prop_hero"},
    {"role": "quarry_wood_bucket",      "uid": "e533d240-129e-4fbf-9c64-68337093d714", "kind": "3d", "category": "prop"},
    # Crushed limestone gravel ground surface for rain-reactive stone dust decal
    {"role": "quarry_gravel_surface",   "uid": "c19d425f-4957-4238-b1d7-34c984e9867f", "kind": "surface", "category": "surface"},
]

BACKUPS = {
    "quarry_limestone_slab_b": ["d1613201-373d-4403-92a6-fa43e2673c83"],
    "quarry_historic_slab":    ["b864cedb-46ea-4c44-92bb-a78facf5d081"],
    "quarry_stone_step":       ["8f7d9fea-b0fa-4079-8d92-f09e8a80a209"],
    "quarry_wall_block":       ["1a117f26-677e-4ad9-ab4b-f2177b6cda9c"],
    "quarry_limestone_rocks":  ["def04cd0-311d-4d3e-a61a-5a420c7de44b", "bff5d0ba-f0ea-4393-ab93-07ee475f789a"],
    "quarry_mason_mallet":     ["516fc9ff-c27b-49f8-9fa3-e4462b7a02b7"],
    "quarry_iron_hammer":      ["aa75734c-dde3-4afe-9836-67c2a630b00b"],
    "quarry_iron_shovel":      ["ca1c1dc2-f18a-4015-babc-b46ad869ff0d", "85bfeb99-4fb4-4574-b195-ddf29efcd040"],
    "quarry_double_pulley":    ["971ee6c1-d715-4550-a017-83478e24aa6c", "e289f16e-ba18-4fe6-b0d3-f9147c55f598"],
    "quarry_wheelbarrow":      ["7b7ed04a-c4e2-48a0-95f4-fb2049062eea", "8f945fbe-00e4-4fc3-b363-81cdc4ad1653"],
    "quarry_wood_bucket":      ["5926b83c-555d-4fa6-903a-9b2571ea996e", "9c2c26fc-8d38-4bd2-a922-69174c3b20b5"],
    "quarry_gravel_surface":   ["d8e4cf18-01f7-4e5c-bc6a-be51f317905c", "6bc35f28-1843-425b-978f-e343b85a1cb3"],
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
    resp = TLS.session.get(url, timeout=(12, 90), **kw)
    resp.raise_for_status()
    return resp


def pick_archive(formats, kind):
    if kind == "3d":
        group = next((k for k in formats if k["assetFormatType"]["code"] == "gltf"), None)
        if not group:
            raise ValueError("Missing gltf format")
        fmt_code = "gltf"
        files = group["files"]
        for pat in ("_ue_mid.zip", "_ue_high.zip", "_mid.zip", "_high.zip", ".zip"):
            m = [t for t in files if t["name"].lower().endswith(pat)]
            if m:
                return fmt_code, m[0]
        raise ValueError(f"No zip in gltf files: {[t['name'] for t in files]}")
    else:
        for code in ("texture-set", "gltf", "additional-files"):
            group = next((k for k in formats if k["assetFormatType"]["code"] == code), None)
            if not group:
                continue
            files = group["files"]
            for pat in ("_ue_mid.zip", "_mid.zip", "_2k.zip", "_ue_high.zip", ".zip"):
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

    gltfs = sorted(p.name for p in folder.rglob("*.gltf")) + sorted(p.name for p in folder.rglob("*.glb"))
    texs = sorted(p.name for p in folder.rglob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".exr"))
    if entry["kind"] == "3d" and (not gltfs or not texs):
        raise RuntimeError(f"Incomplete 3D extraction for {uid}: gltfs={len(gltfs)}, texs={len(texs)}")
    if entry["kind"] == "surface" and not texs:
        raise RuntimeError(f"Incomplete surface extraction for {uid}: texs=0")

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
        "texture_count": len(texs),
    }
    (folder / "acquired.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    return receipt


def process(entry):
    candidates = [entry["uid"]] + BACKUPS.get(entry["role"], [])
    last_err = None
    for uid in candidates:
        try:
            res = download_uid(entry, uid)
            print(f"[FAB-OK] {entry['role']:24s} | {uid} | {res['title']} | {res['archive']}", flush=True)
            return res
        except Exception as exc:
            last_err = f"{uid}: {str(exc).split('?')[0][:180]}"
            print(f"[FAB-RETRY] {entry['role']} -> {last_err}", flush=True)
    raise RuntimeError(f"All candidates failed for {entry['role']}: {last_err}")


def main():
    (FAB_ROOT / "selection.json").write_text(json.dumps(SELECTION, indent=2, ensure_ascii=False), encoding="utf-8")
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(process, SELECTION))
    manifest = {"acquired": results, "count": len(results)}
    (SRC_ROOT / "fab-manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FAB_QUARRY_COMPLETE: {len(results)} assets -> {SRC_ROOT / 'fab-manifest.json'}")


if __name__ == "__main__":
    main()
