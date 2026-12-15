"""Acquire verified FREE Quixel Megascans 3D vines, gnarled roots, dead branches,
yew bark, and English Ivy 2 from Fab for Hedge Maze V7 Upgrade.

Storage (FPSGAME WORKFLOW.md §4.1):
  Source Root: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/FabV7
  Manifest:    F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/fab-v7-manifest.json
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
FAB_ROOT = SRC_ROOT / "FabV7"
FAB_ROOT.mkdir(parents=True, exist_ok=True)

SELECTION = [
    {"role": "liana_stem_long",       "uid": "b7d4c183-7a16-4ce9-8bde-c5af77048d9d", "kind": "mesh"},
    {"role": "root_american_med01",   "uid": "9397974a-bfc5-4539-96fe-8f8524bc54e6", "kind": "mesh"},
    {"role": "root_american_med02",   "uid": "a47b9f0f-2095-4df9-a0fc-7b3cbf7e619a", "kind": "mesh"},
    {"role": "root_broadleaf_ground", "uid": "5412f927-b457-4f29-ab8f-9f8d9b28ed4d", "kind": "mesh"},
    {"role": "root_dead_tree",        "uid": "1907e06d-41b8-4722-be9a-e7392d3dd005", "kind": "mesh"},
    {"role": "dead_branches",         "uid": "435c3ee4-35ad-4a83-b7a2-4113fe696bff", "kind": "mesh"},
    {"role": "english_ivy_rkeit",     "uid": "3b14e8ce-d4fe-4efa-af61-16335108b36f", "kind": "mesh"},
    {"role": "surf_yew_bark",         "uid": "e31b0233-4c99-4f07-a640-d5b17f87040a", "kind": "surface"},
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
    resp = TLS.session.get(url, timeout=(20, 240), **kw)
    resp.raise_for_status()
    return resp


def pick_archive(formats, kind):
    if kind == "surface":
        codes = ("texture-set", "gltf", "additional-files")
        pats = ("_2k.zip", "_mid.zip", "_ue_mid.zip", "_high.zip", ".zip")
    else:
        codes = ("fbx", "gltf", "additional-files")
        pats = ("_mid.zip", "_ue_mid.zip", "_high.zip", "_ue_high.zip", "_2k.zip", "_fbx.zip", ".zip")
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
    raise ValueError(f"No archive for kind={kind}")


def acquire_one(entry):
    uid = entry["uid"]
    d = req(f"{BASE}/{uid}").json()
    seller = (d.get("user") or {}).get("sellerName", "")
    if seller != "Quixel Megascans":
        raise ValueError(f"Unexpected seller {seller}")
    free = bool(d.get("isFree")) or all(
        ((x.get("priceTier") or {}).get("price", 1) == 0)
        for x in d.get("licenses", [])
        if isinstance(x, dict) and isinstance(x.get("priceTier"), dict)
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
    res = {
        "role": entry["role"],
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
    print(f"[OK] {entry['role']:22s} <- {res['title']} ({res['archive']}, meshes={len(meshes)}, tex={len(imgs)})")
    return res


def main():
    results = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        for res in ex.map(acquire_one, SELECTION):
            results.append(res)
    manifest_path = SRC_ROOT / "fab-v7-manifest.json"
    manifest_path.write_text(
        json.dumps({"feature": "HedgeMazeV7", "count": len(results), "assets": {r["role"]: r for r in results}}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"[DONE] Wrote {manifest_path}")


if __name__ == "__main__":
    main()
