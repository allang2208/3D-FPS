"""Download 16 verified free Quixel Megascans dark-woodland & medieval witch props via Fab public API.

Follows FPSGAME storage rule 4.1:
  Source root: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutR2/Fab
  Manifest:    F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutR2/fab-manifest.json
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

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutR2")
FAB_ROOT = SRC_ROOT / "Fab"
FAB_ROOT.mkdir(parents=True, exist_ok=True)

SELECTION = [
    # 1. Roof surface: 2K photogrammetry mossy thatch PBR
    {"role": "surf_mossy_thatch",    "uid": "5ffc00ed-d5f5-4910-8294-22a19c062051", "kind": "surface", "category": "surface",  "target_cm": 0.0},
    # 2. Hero outdoor iron cauldron & secondary iron pot
    {"role": "cauldron_iron_hero",   "uid": "e7cfffbf-72cc-49f8-8595-4bc5f7781817", "kind": "3d",      "category": "hero",     "target_cm": 106.0},
    {"role": "cauldron_iron_side",   "uid": "c5ad6044-4e65-46ce-a557-31af9c1435b9", "kind": "3d",      "category": "prop",     "target_cm": 62.0},
    # 3. Interior medieval stone fireplace & apothecary table
    {"role": "medieval_fireplace",   "uid": "2a9894f9-f98a-46c2-9a0b-da3d1b2ac212", "kind": "3d",      "category": "hero",     "target_cm": 190.0},
    {"role": "medieval_table",       "uid": "e6698560-65ae-48d7-b66d-4520e6f22922", "kind": "3d",      "category": "hero",     "target_cm": 168.0},
    # 4. Hanging wrought-iron medieval lantern & beeswax ritual candles
    {"role": "hanging_iron_lamp",    "uid": "89908ebf-5f3e-44cb-8435-f49982319a47", "kind": "3d",      "category": "prop",     "target_cm": 48.0},
    {"role": "beeswax_candle_a",     "uid": "81966cc5-11f7-44fa-8ce0-ff1213121b2f", "kind": "3d",      "category": "small",    "target_cm": 24.0},
    {"role": "beeswax_candle_b",     "uid": "52832808-cbdb-48d6-9c28-b11d44c2471c", "kind": "3d",      "category": "small",    "target_cm": 22.0},
    # 5. Witch ritual & apothecary storytelling props (skull, bones, ceramic jars/bottles, scrolls, wicker basket)
    {"role": "horned_animal_skull",  "uid": "1e0fe4e2-276d-43c6-b799-6b9c8dd640ba", "kind": "3d",      "category": "prop",     "target_cm": 54.0},
    {"role": "animal_bones_set",     "uid": "b79b7001-9637-4d4a-bd8b-0afc02449251", "kind": "3d",      "category": "small",    "target_cm": 46.0},
    {"role": "old_ceramic_jar",      "uid": "b3589952-3454-4b68-baf8-6e420d2796e8", "kind": "3d",      "category": "small",    "target_cm": 36.0},
    {"role": "ceramic_bottles_pack", "uid": "e5cbf324-a0bd-4f9c-8175-ec4c9edade5e", "kind": "3d",      "category": "small",    "target_cm": 26.0},
    {"role": "medieval_scrolls",     "uid": "c0663306-de90-42b4-aba7-b1484cc5d74a", "kind": "3d",      "category": "small",    "target_cm": 34.0},
    {"role": "old_wicker_basket",    "uid": "ced46ddf-404d-47c6-934c-577a85f6b27e", "kind": "3d",      "category": "prop",     "target_cm": 52.0},
    # 6. Firepit burnt wood, mossy woodland stumps, mushrooms & climbing ivy
    {"role": "burnt_firepit_wood",   "uid": "f59de7c3-d968-40a6-a0b6-a92bb925dbf7", "kind": "3d",      "category": "prop",     "target_cm": 78.0},
    {"role": "mossy_tree_stump",     "uid": "6c32e10b-e715-4910-93a1-6d8d2fb5323c", "kind": "3d",      "category": "hero",     "target_cm": 120.0},
    {"role": "bolete_mushrooms",     "uid": "83c5683b-19c3-483f-bf9e-1e2c35de1ba8", "kind": "3d",      "category": "small",    "target_cm": 28.0},
    {"role": "english_ivy",          "uid": "3b14e8ce-d4fe-4efa-af61-16335108b36f", "kind": "3d",      "category": "foliage",  "target_cm": 145.0},
]

BACKUPS = {
    "surf_mossy_thatch":  ["cd7e835b-a992-4c2b-a816-a7829282d46c", "3c4e15b5-c47e-47ca-bd39-7dfe225fb029"],
    "cauldron_iron_hero": ["a65ea51a-2266-4cf7-a67e-6871adb205d2", "c5ad6044-4e65-46ce-a557-31af9c1435b9"],
    "cauldron_iron_side": ["a65ea51a-2266-4cf7-a67e-6871adb205d2", "782e7804-eee5-44bb-9705-6b8e4e84e6c7"],
    "medieval_fireplace": ["745bb6fa-0704-4235-971c-7eb006410d9e", "d4adac99-bb71-4bea-8820-c77c047b6ecd"],
    "medieval_table":     ["5a482ac3-5bf8-4735-8bcf-e66563b992fe", "4e9a2f2a-9f47-485a-bd60-05e951c4a12c"],
    "beeswax_candle_a":   ["9046b203-59c7-47cf-be0e-7266c63893ca", "3a0d76b4-3489-48e0-8a93-f99f96e1a059"],
    "beeswax_candle_b":   ["fec56e77-ee8b-40f1-99f3-a0ff7ee27b20", "721a0743-c4ba-4c23-80c5-564d6208f558"],
    "horned_animal_skull":["9d015984-3816-4289-b4c2-3680892a4aaf", "b9b11113-4a79-44cb-922c-0eccd48b0135"],
    "animal_bones_set":   ["7245f228-7b82-4c70-bccb-4667bff6e5ef", "01fbc1fc-2ef7-4479-a11d-b4c43c0c1630"],
    "ceramic_bottles_pack":["2f4fab86-19f5-43d0-9d0f-38ac6c100e8d", "bb2e9b5c-89d0-4f87-9b6b-29daf030bd2c"],
    "medieval_scrolls":   ["11f29cf3-4980-4ee8-b560-4d9596d30f6b", "97be92ab-9e71-4cd8-b401-a9826464ca2a"],
    "old_wicker_basket":  ["a5e01184-ac55-4a27-91de-3b7d0690b0d9", "04f729f5-8bc0-486f-9d5b-3add4ca27570"],
    "burnt_firepit_wood": ["4421ab3d-1d1a-4571-bb2f-0eb849e2e49c", "00ecbd1a-072a-4d7e-957a-c6fd5b9798f1"],
    "mossy_tree_stump":   ["d6c068bb-fceb-46b2-9841-008b9b999c58", "022c92d0-a0c5-4d85-baee-070b269d81d8"],
    "bolete_mushrooms":   ["6c750219-c6fb-437c-8db2-209c4e90ac8a", "b487aa43-7c30-4fdb-952e-164691c326b4"],
    "english_ivy":        ["03c1d983-769b-408e-b520-8e15b097390c", "c99712f4-0202-43fe-8b6f-9ad8d2d80d77"],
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
        "target_cm": entry["target_cm"],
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
                f"[FAB-OK] {entry['role']:22s} | {uid} | {res['title']} | gltf={len(res['gltf_files'])} tex={res['texture_count']}",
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
    print(f"FAB_WITCH_HUT_R2_COMPLETE: {len(results)} assets -> {SRC_ROOT / 'fab-manifest.json'}")


if __name__ == "__main__":
    main()
