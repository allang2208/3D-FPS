"""Acquire 15 verified FREE Quixel Megascans 3D photogrammetry assets from Fab for Quarry Cavern R3
(Magnet VFX Cave Design Language Replication).

Storage Rule 4.1:
  Source Root: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R3_MagnetCaveStudy/Fab
  Manifest:    F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R3_MagnetCaveStudy/fab-3d-manifest.json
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

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R3_MagnetCaveStudy")
FAB_ROOT = SRC_ROOT / "Fab"
FAB_ROOT.mkdir(parents=True, exist_ok=True)

SELECTION = [
    # 1. Monumental cave wall, ceiling & skylight enclosure cliffs
    {"role": "cliff_nordic_massive_a", "uid": "fea6c4dd-7005-4ca1-89b3-6fff4e35c5e8", "group": "cliff",
     "backups": ["08fc1d81-3d5b-463c-9110-bb95dfa6c53f", "8d6de755-d119-45d8-8062-8cbedaca1239"]},
    {"role": "cliff_nordic_massive_b", "uid": "93b50c63-e6e4-4508-8c03-bbedbae99b13", "group": "cliff",
     "backups": ["08fc1d81-3d5b-463c-9110-bb95dfa6c53f", "8a821f06-8f22-4cd4-853d-99791e5efeb4"]},
    {"role": "cliff_nordic_huge_c",    "uid": "b8f36286-30a9-4ed9-a770-bf27023505c1", "group": "cliff",
     "backups": ["8d6de755-d119-45d8-8062-8cbedaca1239", "975dd55b-a53f-4ce7-84f6-94a096250631"]},
    {"role": "cliff_forest_large",     "uid": "3a67a52f-0d3c-4f84-aa60-67b771062e0a", "group": "cliff",
     "backups": ["8a821f06-8f22-4cd4-853d-99791e5efeb4", "9253e224-5522-4052-82e2-2447e62ff80f"]},
    {"role": "cliff_quarry_strata",    "uid": "1184ba2c-4fde-49a2-b770-ba5de21fe91a", "group": "cliff",
     "backups": ["c88f7f3b-bb08-4e38-8ee5-67e120e99ae1", "b12a0295-8ce4-49fd-8d91-09cfc155a4f7"]},
    {"role": "cliff_sharp_overhang",   "uid": "975dd55b-a53f-4ce7-84f6-94a096250631", "group": "cliff",
     "backups": ["e4b55fd1-ffea-434d-8ea2-ee109450e9c0", "34b3862f-13bd-48f8-9dde-20ebe071f7a2"]},

    # 2. Walkable central island plateau, mossy rock wall & rocky shore formations
    {"role": "island_rock_formation",  "uid": "6a4ee255-9aa7-467e-a93c-a99b06d45409", "group": "rock",
     "backups": ["6ceb57e8-ba46-4d5b-8010-0fb43084bc7b", "c2288fef-0c83-4a4f-8a63-a089c0443e00"]},
    {"role": "rock_wall_mossy",        "uid": "e124ed69-bc22-4f8e-b991-2d42d916a8ac", "group": "rock",
     "backups": ["f9248c26-a88c-4921-b25a-e4fad746dd81", "6b4525bd-afe0-47d9-84e7-cdf4f5739f71"]},
    {"role": "boulder_mossy_wet",      "uid": "9fe77d07-75a8-43eb-afed-058b157fdcf9", "group": "rock",
     "backups": ["f922bf98-d52e-4f9d-99ef-93227c75fb3a", "e75cd1d5-d1b9-4cb9-81d3-ba9fe2870518"]},

    # 3. Ancient weathered stone stairs & medieval quarry sanctuary relics
    {"role": "stairs_castle_mossy",    "uid": "bb6f516f-48b5-4343-8884-1c300330ff95", "group": "stone_arch",
     "backups": ["0f91672d-0f98-40d5-b5fc-27836db1eb94", "1a4c1921-747a-4d72-b6fb-a658677c343f"]},
    {"role": "stairs_ruin_steps",      "uid": "a864b734-39d4-450e-8d26-464427b20eb0", "group": "stone_arch",
     "backups": ["5413d3d0-fb13-487a-b1f2-36ca76f6b576", "4fce076e-ed54-4dd6-9869-04a95c2c7dbb"]},
    {"role": "stone_sanctuary_ruin",   "uid": "8c60a16f-04e7-4c59-bef5-68ec948bbda6", "group": "stone_arch",
     "backups": ["16754e4c-74dd-4bc7-8833-025ef47df632", "677a5a0d-aac5-4104-a791-f1d16671715d"]},
    {"role": "stone_wall_medieval",    "uid": "16754e4c-74dd-4bc7-8833-025ef47df632", "group": "stone_arch",
     "backups": ["cf0a6982-f96f-4aef-97e6-7dc24b3a639c", "1ecfa17e-684c-42be-99de-65bd3183ba6e"]},

    # 4. Hanging skylight vines, lush moss clusters & cave mushrooms (exact Magnet VFX foliage accents)
    {"role": "vine_english_ivy",       "uid": "3b14e8ce-d4fe-4efa-af61-16335108b36f", "group": "foliage",
     "backups": ["03c1d983-769b-408e-b520-8e15b097390c", "c99712f4-0202-43fe-8b6f-9ad8d2d80d77"]},
    {"role": "vine_trailing_sfqns",    "uid": "c99712f4-0202-43fe-8b6f-9ad8d2d80d77", "group": "foliage",
     "backups": ["03c1d983-769b-408e-b520-8e15b097390c", "6e8480da-eec3-430d-b7b2-cae4d47a9f4a"]},
    {"role": "moss_icelandic_cluster", "uid": "d97d55d3-4dbb-4afd-be86-b42519f8ddb0", "group": "foliage",
     "backups": ["aa3c1bba-0534-46dc-99a0-1087c027f70f", "a47d5ce5-dd6f-42c1-b253-d75cc94301a0"]},
    {"role": "mushroom_scatter_rlms3", "uid": "b487aa43-7c30-4fdb-952e-164691c326b4", "group": "foliage",
     "backups": ["83c5683b-19c3-483f-bf9e-1e2c35de1ba8", "091e0e8b-95d4-483f-9639-7719dddb7b5e"]},

    # 5. Iron hanging lantern for quarry tunnel exit & campfire stone ring
    {"role": "lamp_medieval_iron",     "uid": "89908ebf-5f3e-44cb-8435-f49982319a47", "group": "prop",
     "backups": ["10fd720c-1282-4a14-a34f-00b363dec258"]},
]

BASE = "https://www.fab.com/i/listings"
TLS = threading.local()


def req(url, **kw):
    if not hasattr(TLS, "session"):
        s = requests.Session()
        s.mount(
            "https://",
            HTTPAdapter(max_retries=Retry(total=4, backoff_factor=1.2, status_forcelist=[429, 500, 502, 503, 504])),
        )
        TLS.session = s
    resp = TLS.session.get(url, timeout=(20, 180), **kw)
    resp.raise_for_status()
    return resp


def pick_archive(formats):
    # Prefer FBX or glTF mid/tier_2 (2K textures + clean LOD0/1 geometry) for fast UE5.8 import & balanced VRAM
    for code in ("fbx", "gltf", "unreal-engine", "additional-files"):
        group = next((k for k in formats if k["assetFormatType"]["code"] == code), None)
        if not group:
            continue
        files = group.get("files") or []
        for pat in ("_tier_2.zip", "_mid.zip", "_2k.zip", "_tier_1.zip", "_low.zip", "_high.zip", ".zip"):
            m = [t for t in files if t["name"].lower().endswith(pat)]
            if m:
                return code, m[0]
        if files:
            return code, files[0]
    raise ValueError(f"No usable 3D archive in formats: {[k['assetFormatType']['code'] for k in formats]}")


def download_uid(entry, uid):
    d = req(f"{BASE}/{uid}").json()
    seller = (d.get("user") or {}).get("sellerName", "")
    if seller != "Quixel Megascans":
        raise ValueError(f"Unexpected seller for {uid}: {seller}")
    lics = d.get("licenses") or []
    sp = d.get("startingPrice") or {}
    free = bool(d.get("isFree")) or (isinstance(sp, dict) and sp.get("price") == 0) or all(
        ((x.get("priceTier") or {}).get("price", 1) == 0 if isinstance(x.get("priceTier"), dict) else "_USD_0_" in str(x.get("priceTier", "")))
        for x in lics if isinstance(x, dict)
    )
    if not free:
        raise ValueError(f"Listing {uid} is not free")

    folder = FAB_ROOT / entry["role"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "listing.json").write_text(json.dumps(d, indent=2), encoding="utf-8")

    formats = req(f"{BASE}/{uid}/asset-formats").json()
    fmt_code, fobj = pick_archive(formats)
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

    meshes = sorted(
        str(p.relative_to(folder)).replace("\\", "/")
        for p in extract_dir.rglob("*")
        if p.suffix.lower() in (".fbx", ".gltf", ".glb", ".obj")
    )
    textures = sorted(
        str(p.relative_to(folder)).replace("\\", "/")
        for p in extract_dir.rglob("*")
        if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".exr", ".tga")
    )
    return {
        "role": entry["role"],
        "group": entry["group"],
        "uid": uid,
        "title": d.get("title", ""),
        "seller": seller,
        "format": fmt_code,
        "archive": fobj["name"],
        "sha256": digest,
        "bytes": zip_path.stat().st_size,
        "meshes": meshes,
        "textures": textures,
    }


def worker(entry):
    candidates = [entry["uid"]] + entry.get("backups", [])
    last_err = None
    for uid in candidates:
        try:
            res = download_uid(entry, uid)
            print(
                f"OK {entry['role']:24s} | {res['format']:4s} | {res['bytes']//1024:6d} KB | "
                f"meshes={len(res['meshes'])} tex={len(res['textures'])} | {res['title']}"
            )
            return res
        except Exception as e:
            last_err = e
            print(f"RETRY {entry['role']} ({uid}): {e}")
    raise RuntimeError(f"Failed {entry['role']}: {last_err}")


def main():
    with ThreadPoolExecutor(max_workers=6) as ex:
        results = list(ex.map(worker, SELECTION))
    manifest = {
        "batch": "QuarryCavern-R3-MagnetCaveStudy",
        "source_root": str(FAB_ROOT),
        "count": len(results),
        "assets": results,
    }
    mpath = SRC_ROOT / "fab-3d-manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nMANIFEST SAVED: {mpath} ({len(results)} Quixel 3D assets)")


if __name__ == "__main__":
    main()
