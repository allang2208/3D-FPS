"""Acquire verified FREE Quixel Megascans surfaces & 3D foliage/root/stone assets from Fab
for the Hedge Maze Dungeon Entry Camp (树篱迷宫入场营地).

Follows FPSGAME storage rule WORKFLOW.md §4.1:
  Source Root: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/Fab
  Manifest:    F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/fab-manifest.json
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

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
FAB_ROOT = SRC_ROOT / "Fab"
FAB_ROOT.mkdir(parents=True, exist_ok=True)

SELECTION = [
    # 1. PBR Surfaces (2K) for Hedge Wall Core & Damp Ground Blending
    {"role": "surf_wet_soil",      "uid": "1364e60e-b9d9-4fe1-b019-980272d78dde", "kind": "surface", "group": "surface",
     "backups": ["594f71d6-43c3-4b09-ba18-325a92f323ff", "bfae5e52-8e11-47b9-9863-efc977f70577"]},
    {"role": "surf_soil_mud",      "uid": "594f71d6-43c3-4b09-ba18-325a92f323ff", "kind": "surface", "group": "surface",
     "backups": ["a64ab663-9c55-44ef-aa07-5dbc6ef27d25", "1e81c984-6b2d-45b9-a74c-faaacee90e91"]},
    {"role": "surf_creeping_fig",  "uid": "0d9e05c2-7370-4203-852d-a113557fd3f9", "kind": "surface", "group": "surface",
     "backups": ["3463d6dc-43fb-4bb2-9d54-9590cf23257e"]},
    {"role": "surf_forest_floor",  "uid": "3463d6dc-43fb-4bb2-9d54-9590cf23257e", "kind": "surface", "group": "surface",
     "backups": ["1e81c984-6b2d-45b9-a74c-faaacee90e91"]},

    # 2. 3D Hedge Foliage, Climbing Vines & Twisted Deadwood
    {"role": "plant_boxwood",      "uid": "ae90090d-cafb-4431-a74f-8cded15f93e1", "kind": "mesh", "group": "foliage",
     "backups": ["0fe0b0f0-c39a-4162-808a-4aafea7a1d7b"]},
    {"role": "plant_english_ivy",  "uid": "03c1d983-769b-408e-b520-8e15b097390c", "kind": "mesh", "group": "foliage",
     "backups": ["3b14e8ce-d4fe-4efa-af61-16335108b36f"]},
    {"role": "plant_broom_creeper","uid": "6e8480da-eec3-430d-b7b2-cae4d47a9f4a", "kind": "mesh", "group": "foliage",
     "backups": ["c99712f4-0202-43fe-8b6f-9ad8d2d80d77"]},
    {"role": "plant_dead_shrubs",  "uid": "d8fbec55-5d03-41ba-bce3-1c7ee42512a4", "kind": "mesh", "group": "foliage",
     "backups": ["fd6fc816-8ede-469f-b900-60d3a1773971"]},
    {"role": "plant_bilberry",     "uid": "0fe0b0f0-c39a-4162-808a-4aafea7a1d7b", "kind": "mesh", "group": "foliage",
     "backups": ["d72dd7bb-d514-4a14-8b4b-3333c99057fb"]},

    # 3. Structural Roots & Ancient Gate Pillars
    {"role": "root_nordic_ledge",  "uid": "65aeab37-9ed4-43d4-9665-471c5d6be77a", "kind": "mesh", "group": "root",
     "backups": ["52f62a34-7159-48b8-bb26-d96b6681d67b"]},
    {"role": "stone_gate_pillar",  "uid": "f6cbbd02-0fed-4cd8-a7ac-4a9133a9fda3", "kind": "mesh", "group": "stone",
     "backups": ["cd1b866e-d690-4c24-9f3d-8f547a3d3823", "1d776d91-f246-4f88-ba00-38665fe48cc2"]},
]

BASE = "https://www.fab.com/i/listings"
TLS = threading.local()


def req(url, **kw):
    if not hasattr(TLS, "session"):
        s = requests.Session()
        s.headers["User-Agent"] = "Mozilla/5.0"
        s.mount(
            "https://",
            HTTPAdapter(max_retries=Retry(total=4, backoff_factor=1.2, status_forcelist=[429, 500, 502, 503, 504])),
        )
        TLS.session = s
    resp = TLS.session.get(url, timeout=(20, 180), **kw)
    resp.raise_for_status()
    return resp


def pick_archive(formats, kind):
    if kind == "surface":
        codes = ("texture-set", "gltf", "additional-files")
        pats = ("_2k.zip", "_ue_mid.zip", "_mid.zip", "_ue_high.zip", ".zip")
    else:
        codes = ("fbx", "gltf", "additional-files")
        pats = ("_ue_mid.zip", "_mid.zip", "_2k.zip", "_tier_2.zip", "_fbx.zip", "_gltf.zip", "_ue_high.zip", ".zip")

    for code in codes:
        group = next((k for k in formats if (k.get("assetFormatType") or {}).get("code") == code), None)
        if not group:
            continue
        files = group.get("files") or []
        for pat in pats:
            m = [t for t in files if t["name"].lower().endswith(pat)]
            if m:
                return code, m[0]
        if files:
            return code, files[0]
    raise ValueError(f"No usable archive for kind={kind}: {[(k.get('assetFormatType') or {}).get('code') for k in formats]}")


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

    all_files = sorted(str(p.relative_to(folder)).replace("\\", "/") for p in extract_dir.rglob("*") if p.is_file())
    meshes = [f for f in all_files if f.lower().endswith((".fbx", ".glb", ".gltf", ".obj"))]
    imgs = [f for f in all_files if f.lower().endswith((".jpg", ".jpeg", ".png", ".exr", ".tga"))]
    return {
        "role": entry["role"],
        "group": entry["group"],
        "kind": entry["kind"],
        "uid": uid,
        "title": d.get("title", ""),
        "seller": seller,
        "license": "Quixel Megascans Free via Fab",
        "format": fmt_code,
        "archive": fobj["name"],
        "size_bytes": zip_path.stat().st_size,
        "sha256": digest,
        "folder": str(folder).replace("\\", "/"),
        "meshes": meshes,
        "textures": imgs,
    }


def acquire_one(entry):
    candidates = [entry["uid"]] + list(entry.get("backups") or [])
    last_err = None
    for uid in candidates:
        try:
            res = download_uid(entry, uid)
            print(f"[OK] {entry['role']:20s} <- {res['title']} ({res['format']} {res['archive']}, meshes={len(res['meshes'])}, tex={len(res['textures'])})")
            return res
        except Exception as exc:
            print(f"[RETRY] {entry['role']} uid={uid}: {exc}")
            last_err = exc
    raise RuntimeError(f"Failed all candidates for {entry['role']}: {last_err}")


def main():
    results = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        for res in ex.map(acquire_one, SELECTION):
            results.append(res)
    manifest = {
        "feature": "HedgeMaze",
        "source_root": str(SRC_ROOT).replace("\\", "/"),
        "count": len(results),
        "assets": {r["role"]: r for r in results},
    }
    manifest_path = SRC_ROOT / "fab-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE] Wrote manifest ({len(results)} assets) -> {manifest_path}")


if __name__ == "__main__":
    main()
