"""Download 17 curated free Quixel Megascans roadside gravel/pebble & curbside weed 3D scans via Fab public API.

Follows FPSGAME storage rule 4.1:
  Source root: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadVerge-R58/Fab
  Manifest:    F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadVerge-R58/fab-manifest.json
"""
from __future__ import annotations

import hashlib
import json
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadVerge-R58")
FAB_ROOT = SRC_ROOT / "Fab"
FAB_ROOT.mkdir(parents=True, exist_ok=True)

SELECTION = [
    # --- 8 Clean Roadside Gravel / Pebble / Cobble / Mossy Verge Stone Packs (ZERO mud skirts!) ---
    {"role": "gravel_pebbles_pack_e",   "uid": "b49b80a7-9d64-4f0e-942a-e0c7eb1213d6", "kind": "3d", "category": "gravel_cluster"},
    {"role": "gravel_small_stones",     "uid": "0e92ccfa-fe1b-404a-adf5-41cae0952539", "kind": "3d", "category": "gravel_cluster"},
    {"role": "gravel_jagged_pack",      "uid": "3aeaa063-c37f-4f85-b010-73e3f65e8e59", "kind": "3d", "category": "gravel_cluster"},
    {"role": "gravel_stones_mix",       "uid": "c156acca-c95e-4554-a561-83e428656806", "kind": "3d", "category": "gravel_cluster"},
    {"role": "curb_stone_grey",         "uid": "70af2b7f-3897-40cd-b2ba-3880a7adc0f4", "kind": "3d", "category": "curb_cobble"},
    {"role": "curb_cobble_flint",       "uid": "58b13451-ff16-4c99-9e3b-0a00e4d5614c", "kind": "3d", "category": "curb_cobble"},
    {"role": "curb_mossy_nordic_01",    "uid": "116f8f78-4d17-4762-9019-ab8f839493ae", "kind": "3d", "category": "curb_mossy"},
    {"role": "curb_mossy_nordic_small", "uid": "8a4a9ccd-ab58-44ed-9ec1-d8609d2fe50a", "kind": "3d", "category": "curb_mossy"},
    # --- 9 Roadside Curbside Weeds, Low Rosettes, Verge Grass Tufts & Bank Scrub ---
    {"role": "weed_curbside_a",         "uid": "539d8f07-1517-4a91-a4ff-7f1c9fc010ea", "kind": "3d", "category": "fol_curb_weed"},
    {"role": "weed_curbside_b",         "uid": "d87922e7-3131-49b3-bcd7-ae05f3731721", "kind": "3d", "category": "fol_curb_weed"},
    {"role": "weed_plantain",           "uid": "86df4da9-aaed-4518-8d7e-4b933fc507c6", "kind": "3d", "category": "fol_curb_weed"},
    {"role": "weed_leafy_a",            "uid": "e91cd481-2704-45e2-8a53-d5f2883e425a", "kind": "3d", "category": "fol_curb_weed"},
    {"role": "weed_wood_sorrel",        "uid": "c30ed226-e544-4a10-9314-6c9601afdaec", "kind": "3d", "category": "fol_curb_moss"},
    {"role": "grass_tundra_verge",      "uid": "3d87458a-9492-4098-94e9-e45cc593f00f", "kind": "3d", "category": "fol_verge_grass"},
    {"role": "grass_dry_tuft",          "uid": "472c99c7-2d67-4190-9ad4-3bb04cfc80f3", "kind": "3d", "category": "fol_verge_grass"},
    {"role": "grass_clumps_a",          "uid": "e6d0a66a-3db0-4049-a1db-a1cfe1c1073b", "kind": "3d", "category": "fol_verge_grass"},
    {"role": "scrub_dead_bank",         "uid": "d8fbec55-5d03-41ba-bce3-1c7ee42512a4", "kind": "3d", "category": "fol_bank_scrub"},
]

BACKUPS = {
    "gravel_pebbles_pack_e":   ["b09127ea-6576-4692-8b63-5d2f4d717711", "d961e15c-0843-43da-824c-3d96e4ea9816"],
    "curb_stone_grey":         ["e33d580c-1624-438c-a79f-ca595e9e65d7"],
    "curb_cobble_flint":       ["2f9b427f-5c01-4195-a032-2859f582418c", "4b72c301-7d90-4e78-b5f6-8dd51b8868ac"],
    "curb_mossy_nordic_01":    ["54fb3182-6b1e-4b7d-945d-61102114c22d"],
    "weed_leafy_a":            ["850cd660-4a20-4a96-ae4d-837d0d3cb14d"],
    "grass_clumps_a":          ["70b6ac17-a842-48d9-81e4-41f80fe160d9", "971ee9b9-7680-45f1-84bd-013b5e518b23"],
}

BASE = "https://www.fab.com/i/listings"
TLS = threading.local()


def req(url: str, **kw):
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
    # Prefer _ue_mid / _mid (2K textures, clean tier_2 LOD0) for optimal VRAM & fast download
    for pat in ("_ue_mid.zip", "_mid.zip", "_ue_high.zip", "_high.zip", ".zip"):
        m = [t for t in files if t["name"].lower().endswith(pat)]
        if m:
            return "gltf", m[0]
    raise ValueError(f"No zip in gltf files: {[t['name'] for t in files]}")


def download_uid(entry: dict, uid: str) -> dict:
    d = req(f"{BASE}/{uid}").json()
    seller = (d.get("user") or {}).get("sellerName", "")
    if seller != "Quixel Megascans":
        raise ValueError(f"Unexpected seller for {uid}: {seller}")
    free = bool(d.get("isFree")) or all(
        ((x.get("priceTier") or {}).get("price", 1) == 0)
        for x in d.get("licenses", [])
        if isinstance(x, dict)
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
    return receipt


def process(entry: dict) -> dict:
    candidates = [entry["uid"]] + BACKUPS.get(entry["role"], [])
    last_err = None
    for uid in candidates:
        try:
            res = download_uid(entry, uid)
            print(
                f"[FAB-OK] {entry['role']:24s} | {uid} | {res['title']:36s} | "
                f"{res['bytes']/(1024*1024):5.1f}MB | gltf={len(res['gltf_files'])} tex={res['texture_count']}",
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
    manifest = {"batch": "RoadVerge-R58", "acquired": results, "count": len(results)}
    (SRC_ROOT / "fab-manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    total_mb = sum(r["bytes"] for r in results) / (1024 * 1024)
    print(f"FAB_ROAD_VERGE_R58_COMPLETE: {len(results)} assets ({total_mb:.1f} MB) -> {SRC_ROOT / 'fab-manifest.json'}")


if __name__ == "__main__":
    main()
