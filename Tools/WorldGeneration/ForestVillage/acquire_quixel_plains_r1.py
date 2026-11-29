"""Download verified free Quixel Megascans high-grassland plains assets via Fab public API.

Follows FPSGAME storage rule 4.1:
  Source root: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1/Fab
  Manifest:    F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1/fab-manifest.json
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
    # 4 PBR Meadow Turf & Clover Surfaces for M_PlainsMeadowTile (seamless rolling velvety plains!)
    {"role": "plains_surf_wildgrass_a", "uid": "459a98c9-6424-4a96-a625-1d915f153c8b", "kind": "surface", "category": "surface"},
    {"role": "plains_surf_wildgrass_b", "uid": "a9413176-dfad-4554-b9bd-143d44191414", "kind": "surface", "category": "surface"},
    {"role": "plains_surf_clover",      "uid": "5dd0c992-c839-4f83-bc5b-c2ff04a99691", "kind": "surface", "category": "surface"},
    {"role": "plains_surf_flatmeadow",  "uid": "f4fe4460-1165-4138-8c08-c09b41d7f3e5", "kind": "surface", "category": "surface"},
    # 6 3D Tall Meadow Grasses (knee-to-waist high billowing blades + feathery seedheads!)
    {"role": "plains_tall_grass_a",     "uid": "d0e4e978-f881-4cc0-865e-faeb15ec70b9", "kind": "3d", "category": "grass_tall"},
    {"role": "plains_tall_grass_b",     "uid": "e7f99e78-4e0d-4096-8b83-7b6f21044091", "kind": "3d", "category": "grass_tall"},
    {"role": "plains_rough_meadow",     "uid": "82b4a272-5e9a-4113-a393-e513772da73f", "kind": "3d", "category": "grass_tall"},
    {"role": "plains_cocksfoot_grass",  "uid": "237bfa58-1039-4835-8970-be9505d47e07", "kind": "3d", "category": "grass_seed"},
    {"role": "plains_velvet_grass",     "uid": "19845a7b-bc09-4a34-8837-666f4d5f3e15", "kind": "3d", "category": "grass_seed"},
    {"role": "plains_wild_grass",       "uid": "50d9a417-73ed-4132-9421-6be3d4f7432e", "kind": "3d", "category": "grass_fill"},
    # 4 3D Meadow Wildflowers (golden-yellow buttercup/dandelion drifts + creamy-white chamomile/windflower drifts!)
    {"role": "plains_yellow_buttercup", "uid": "2023c45a-71c9-4865-9afe-86d1741a70e7", "kind": "3d", "category": "flower_yellow"},
    {"role": "plains_yellow_dandelion", "uid": "20172125-045a-40e0-9c7d-01908cf87aeb", "kind": "3d", "category": "flower_yellow"},
    {"role": "plains_white_chamomile",  "uid": "60c8edcc-9503-4160-bc58-167d213f54ac", "kind": "3d", "category": "flower_white"},
    {"role": "plains_white_windflower", "uid": "c424145b-871b-4053-8fc2-d8e635f8a6a4", "kind": "3d", "category": "flower_white"},
    # 1 3D Rounded Meadow Shrub (Dwarf Birch for swale/copse borders)
    {"role": "plains_dwarf_birch",      "uid": "7f125b9e-32c6-4fd2-a0eb-eecab72d7701", "kind": "3d", "category": "shrub_plains"},
    # 2 3D Pale-Gray Prairie Outcrop Rocks (steep slope & swale edge outcrops like reference 58%)
    {"role": "plains_rock_granite",     "uid": "f749d09f-9309-43cb-ae0d-41c39cab58d7", "kind": "3d", "category": "rock_outcrop"},
    {"role": "plains_rock_lichen",      "uid": "32315169-dc10-449c-b8ff-9c5c866e7d36", "kind": "3d", "category": "rock_outcrop"},
]

BACKUPS = {
    "plains_tall_grass_a":     ["cce05344-1e2b-4cba-a022-28fc5cab1781"],
    "plains_tall_grass_b":     ["9070350f-dea8-40ec-ba57-0777a2c1fb24"],
    "plains_yellow_buttercup": ["297473a0-b4d1-4b9d-bf70-e6dffa397624"],
    "plains_yellow_dandelion": ["d3fd133b-2160-4bbc-93b8-f8a0083e9689"],
    "plains_white_windflower": ["a70d2cf8-fddd-4615-8e4b-0fb78961f2f9"],
    "plains_surf_wildgrass_b": ["232355eb-d81a-426d-afb0-ab6afe01ab74"],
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


def pick_archive(formats, kind):
    if kind == "3d":
        group = next((k for k in formats if k["assetFormatType"]["code"] == "gltf"), None)
        if not group:
            raise ValueError(f"Missing gltf format in {[k['assetFormatType']['code'] for k in formats]}")
        fmt_code = "gltf"
        files = group["files"]
        for pat in ("_ue_mid.zip", "_mid.zip", "_ue_high.zip", "_high.zip", ".zip"):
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

    gltfs = sorted(str(p.relative_to(folder)).replace("\\", "/") for p in folder.rglob("*.gltf")) + sorted(
        str(p.relative_to(folder)).replace("\\", "/") for p in folder.rglob("*.glb")
    )
    texs = sorted(
        str(p.relative_to(folder)).replace("\\", "/")
        for p in folder.rglob("*")
        if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".exr", ".tif", ".tiff")
    )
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
        "texture_files": texs,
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
            print(
                f"[FAB-OK] {entry['role']:24s} | {uid} | {res['title']} | {res['archive']} | gltf={len(res['gltf_files'])} tex={res['texture_count']}",
                flush=True,
            )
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
    print(f"FAB_PLAINS_COMPLETE: {len(results)} assets -> {SRC_ROOT / 'fab-manifest.json'}")


if __name__ == "__main__":
    main()
