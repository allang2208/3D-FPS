"""Download official FREE UE 5.8 Quixel Megaplants packs via Fab public download-info API
with strict per-file SHA-1 verification (BuildPatchServices ChunksV4 format).

Packs acquired:
  1. Megaplants: English Oak  (83642c38-7661-4df1-8629-0422e1898d26) -> Tree_English_Oak
  2. Megaplants: Silver Birch (94262633-61ed-4f4b-993e-dbc24af3e6ba) -> Tree_Silver_Birch
  3. Megaplants: Goat Willow  (7186b73d-7bca-4095-b195-15f050262c64) -> Tree_Goat_Willow
  4. Megaplants: Beach Rose   (d70e1181-f58e-4e8d-b22a-e6c1864770e8) -> Shrub_Beach_Rose

Storage (FPSGAME WORKFLOW.md §4.1):
  Source archive: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1/FabUE/
  Manifest receipt: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1/fab-megaplants-ue58-r6.json
"""
import hashlib
import json
import struct
import threading
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1")
OUT_ROOT = SRC_ROOT / "FabUE"
OUT_ROOT.mkdir(parents=True, exist_ok=True)

PACKS = [
    {"role": "plains_tree_english_oak",  "uid": "83642c38-7661-4df1-8629-0422e1898d26", "folder": "Tree_English_Oak"},
    {"role": "plains_tree_silver_birch", "uid": "94262633-61ed-4f4b-993e-dbc24af3e6ba", "folder": "Tree_Silver_Birch"},
    {"role": "plains_tree_goat_willow",  "uid": "7186b73d-7bca-4095-b195-15f050262c64", "folder": "Tree_Goat_Willow"},
    {"role": "plains_shrub_beach_rose",  "uid": "d70e1181-f58e-4e8d-b22a-e6c1864770e8", "folder": "Shrub_Beach_Rose"},
]

BASE = "https://www.fab.com/i/listings"
TLS = threading.local()


def get_session():
    if not hasattr(TLS, "session"):
        s = requests.Session()
        s.headers.update({"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        s.mount(
            "https://",
            HTTPAdapter(max_retries=Retry(total=5, backoff_factor=0.6, status_forcelist=[429, 500, 502, 503, 504])),
        )
        TLS.session = s
    return TLS.session


def parse_bpt_manifest(blob: bytes):
    magic, header_sz, uncomp_sz, comp_sz = struct.unpack_from("<IIII", blob, 0)
    if magic != 0x44BEC00C:
        raise ValueError(f"Unsupported manifest magic {hex(magic)}")
    stored_as = blob[36]
    payload = zlib.decompress(blob[header_sz:]) if (stored_as & 1) else blob[header_sz:]
    pos = 0

    def rd_u32():
        nonlocal pos
        v = struct.unpack_from("<I", payload, pos)[0]
        pos += 4
        return v

    def rd_i32():
        nonlocal pos
        v = struct.unpack_from("<i", payload, pos)[0]
        pos += 4
        return v

    def rd_str():
        nonlocal pos
        n = rd_i32()
        if n == 0:
            return ""
        if n > 0:
            s = payload[pos:pos + n - 1].decode("utf-8", "replace")
            pos += n
            return s
        n = -n
        s = payload[pos:pos + (n - 1) * 2].decode("utf-16-le", "replace")
        pos += n * 2
        return s

    # 1. Meta
    meta_sz = struct.unpack_from("<I", payload, pos)[0]
    pos += meta_sz

    # 2. ChunkDataList
    cdl_start = pos
    cdl_sz = rd_u32()
    cdl_ver = payload[pos]
    pos += 1
    chunk_cnt = rd_u32()
    guids = [struct.unpack_from("<IIII", payload, pos + i * 16) for i in range(chunk_cnt)]
    pos += chunk_cnt * 16
    hashes = [struct.unpack_from("<Q", payload, pos + i * 8)[0] for i in range(chunk_cnt)]
    pos += chunk_cnt * 8
    shas = [payload[pos + i * 20:pos + (i + 1) * 20] for i in range(chunk_cnt)]
    pos += chunk_cnt * 20
    groups = [payload[pos + i] for i in range(chunk_cnt)]
    pos += chunk_cnt
    win_sizes = [struct.unpack_from("<I", payload, pos + i * 4)[0] for i in range(chunk_cnt)]
    pos += chunk_cnt * 4
    file_sizes = [struct.unpack_from("<q", payload, pos + i * 8)[0] for i in range(chunk_cnt)]
    pos = cdl_start + cdl_sz

    chunks = {}
    for i in range(chunk_cnt):
        chunks[guids[i]] = {
            "guid": guids[i],
            "guid_str": f"{guids[i][0]:08X}{guids[i][1]:08X}{guids[i][2]:08X}{guids[i][3]:08X}",
            "hash": hashes[i],
            "hash_str": f"{hashes[i]:016X}",
            "sha1": shas[i],
            "group": groups[i],
            "win_size": win_sizes[i],
            "file_size": file_sizes[i],
        }

    # 3. FileManifestList
    fml_start = pos
    fml_sz = rd_u32()
    fml_ver = payload[pos]
    pos += 1
    file_cnt = rd_u32()
    filenames = [rd_str() for _ in range(file_cnt)]
    _symlinks = [rd_str() for _ in range(file_cnt)]
    file_shas = [payload[pos + i * 20:pos + (i + 1) * 20] for i in range(file_cnt)]
    pos += file_cnt * 20
    _meta_flags = [payload[pos + i] for i in range(file_cnt)]
    pos += file_cnt
    for _ in range(file_cnt):
        tc = rd_u32()
        for _ in range(tc):
            rd_str()
    file_parts = []
    for _ in range(file_cnt):
        pc = rd_u32()
        parts = []
        for _ in range(pc):
            p_sz = rd_u32()
            p_start = pos - 4
            cg = struct.unpack_from("<IIII", payload, pos)
            pos += 16
            off = rd_u32()
            sz = rd_u32()
            pos = p_start + p_sz
            parts.append((cg, off, sz))
        file_parts.append(parts)
    pos = fml_start + fml_sz

    files = []
    for i in range(file_cnt):
        files.append({
            "filename": filenames[i],
            "sha1": file_shas[i],
            "parts": file_parts[i],
        })
    return chunks, files


def decode_chunk(raw: bytes) -> bytes:
    magic, ver, hdr_sz, comp_sz = struct.unpack_from("<IIII", raw, 0)
    if magic != 0xB1FE3AA2:
        raise ValueError(f"Bad chunk magic {hex(magic)}")
    stored_as = raw[40]
    data = raw[hdr_sz:hdr_sz + comp_sz]
    if stored_as & 1:
        data = zlib.decompress(data)
    return data


def acquire_pack(spec):
    s = get_session()
    uid = spec["uid"]
    listing = s.get(f"{BASE}/{uid}", timeout=20).json()
    seller = (listing.get("user") or {}).get("sellerName", "")
    if seller not in ("Quixel Megascans", "Quixel Megaplants"):
        raise ValueError(f"Unexpected seller {seller}")
    free = bool(listing.get("isFree")) or all(
        ((x.get("priceTier") or {}).get("price", 1) == 0)
        for x in listing.get("licenses", [])
        if isinstance(x, dict) and isinstance(x.get("priceTier"), dict)
    )
    if not free:
        raise ValueError(f"Listing {uid} is not free")

    fmts = s.get(f"{BASE}/{uid}/asset-formats", timeout=20).json()
    ue_fmt = next(f for f in fmts if f["assetFormatType"]["code"] == "unreal-engine")
    chosen_ent = None
    chosen_name = None
    for fi in ue_fmt["files"]:
        di = s.get(f"{BASE}/{uid}/asset-formats/unreal-engine/files/{fi['uid']}/download-info", timeout=20).json()
        ent = di["downloadInfo"][0]
        if "5.8" in ent["downloadUrl"]:
            chosen_ent = ent
            chosen_name = fi["name"]
            break
    if not chosen_ent:
        raise RuntimeError(f"No UE 5.8 manifest found for {spec['role']}")

    mblob = s.get(chosen_ent["downloadUrl"], timeout=30).content
    chunks, files = parse_bpt_manifest(mblob)
    base_urls = [u.rstrip("/") for u in chosen_ent["distributionPointBaseUrls"]]

    # Skip giant editor-only PVE_*_Data.uasset blobs (we use SK_* Nanite Assemblies + Instances + Materials + Textures)
    want_files = [
        f for f in files
        if not f["filename"].endswith("_Data.uasset") and "/PVE_" not in f["filename"]
    ]

    # Check which files still need extraction (skip already verified files!)
    todo_files = []
    for f in want_files:
        dst = OUT_ROOT / f["filename"]
        if dst.is_file():
            h = hashlib.sha1(dst.read_bytes()).digest()
            if h == f["sha1"]:
                continue
        todo_files.append(f)

    needed_guids = sorted({cg for f in todo_files for (cg, _, _) in f["parts"]})
    total_dl_mb = sum(chunks[g]["file_size"] for g in needed_guids) / 1e6
    print(
        f"[MP-UE58] {spec['role']:26s} | {chosen_name} | files={len(want_files)} (todo={len(todo_files)}) | chunks={len(needed_guids)} ({total_dl_mb:.1f} MB)",
        flush=True,
    )

    chunk_data = {}
    def fetch_one(g):
        c = chunks[g]
        rel = f"ChunksV4/{c['group']:02d}/{c['hash_str']}_{c['guid_str']}.chunk"
        last_err = None
        for b in base_urls:
            try:
                r = get_session().get(f"{b}/{rel}", timeout=(15, 60))
                r.raise_for_status()
                dec = decode_chunk(r.content)
                if hashlib.sha1(dec).digest() != c["sha1"]:
                    raise IOError(f"Chunk SHA1 mismatch {c['guid_str']}")
                return g, dec
            except Exception as exc:
                last_err = exc
        raise RuntimeError(f"Failed fetching chunk {rel}: {last_err}")

    if needed_guids:
        with ThreadPoolExecutor(16) as pool:
            for g, dec in pool.map(fetch_one, needed_guids):
                chunk_data[g] = dec

    written = 0
    for f in todo_files:
        dst = OUT_ROOT / f["filename"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        buf = bytearray()
        for cg, off, sz in f["parts"]:
            buf.extend(chunk_data[cg][off:off + sz])
        if hashlib.sha1(buf).digest() != f["sha1"]:
            raise IOError(f"Reconstructed file SHA1 mismatch: {f['filename']}")
        dst.write_bytes(buf)
        written += 1

    print(f"[MP-UE58-OK] {spec['role']:26s} | verified={len(want_files)} written={written}", flush=True)
    return {
        "role": spec["role"],
        "uid": uid,
        "title": listing.get("title", ""),
        "seller": seller,
        "manifest_name": chosen_name,
        "folder": spec["folder"],
        "file_count": len(want_files),
        "files": [f["filename"] for f in want_files],
    }


def main():
    results = [acquire_pack(p) for p in PACKS]
    out_p = SRC_ROOT / "fab-megaplants-ue58-r6.json"
    out_p.write_text(json.dumps({"acquired": results, "count": len(results)}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FAB_MEGAPLANTS_UE58_R6_COMPLETE: {len(results)} packs -> {out_p}")


if __name__ == "__main__":
    main()
