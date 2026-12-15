"""Acquire & Secondary-Calibrate V3 Free Fab Quixel Megascans Assets for:
  Hedge Maze Dungeon Entry Camp V3 (Flat Architectural Clipped Topiary + Gnarled Dark Vines).

Follows FPSGAME storage rule WORKFLOW.md §4.1 & contrast/color standards from:
  - ue5-facility-photoreal-v31 (§2–§3 de-cartooning, albedo ceiling, roughness spread)
  - ue5-lighting-workflow (§3 Temperate Hills overcast/moody calibration)

Writes:
  Raw Fab archives:  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/FabV3/
  Calibrated PNGs:   F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PreparedTexturesV3/
  Manifests:         fab-v3-manifest.json & prepared-v3-manifest.json
"""
import hashlib
import json
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
FAB_V3 = SRC_ROOT / "FabV3"
PREP_V3 = SRC_ROOT / "PreparedTexturesV3"
FAB_V3.mkdir(parents=True, exist_ok=True)
PREP_V3.mkdir(parents=True, exist_ok=True)

V3_SELECTION = [
    # 1. 100% Solid Zero-Concrete Dense Clipped Hedge Surfaces (2K)
    {"role": "hedge_fig_dark",      "uid": "d3b48156-284c-49c7-8e2d-eb4e4f2c7953", "kind": "surface", "group": "hedge_surface"},
    {"role": "hedge_fig_mid",       "uid": "adf6d6d2-0dc7-4784-a6be-3ee7f8c1828a", "kind": "surface", "group": "hedge_surface"},
    {"role": "hedge_fig_rich",      "uid": "1e3cd86f-fefb-47bd-900b-0ee80f8d5d4e", "kind": "surface", "group": "hedge_surface"},

    # 2. 2D Alpha-Masked Micro-Sprig Atlases for Flush 6-12 cm Flat-Wall Edge Fringe (1K)
    {"role": "sprig_cypress",       "uid": "be8fdddc-c883-4920-803b-908d0e7672fa", "kind": "surface", "group": "sprig_atlas"},
    {"role": "sprig_juniper",       "uid": "e798fcd5-e06e-43e4-b991-6deadd465abe", "kind": "surface", "group": "sprig_atlas"},
    {"role": "sprig_boxwood",       "uid": "34464dec-b25f-4919-915d-670b106cbb25", "kind": "surface", "group": "sprig_atlas"},

    # 3. Gnarled Dark Vine Bark & Mossy Stone Walkway (2K) + 3D Mossy Tree Branch Accent
    {"role": "bark_banyan",         "uid": "7f005254-8cd3-4194-b5ae-dada270235b3", "kind": "surface", "group": "bark_surface"},
    {"role": "walkway_mossy_stone", "uid": "5af3e741-4aef-418b-91c3-046f813b6cfc", "kind": "surface", "group": "stone_surface"},
    {"role": "branch_mossy_3d",     "uid": "cb05c66b-0e28-418d-a0d2-e827b8771bfe", "kind": "mesh",    "group": "branch_3d"},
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
        pats = ("_ue_mid.zip", "_mid.zip", "_2k.zip", "_tier_2.zip", "_fbx.zip", "_gltf.zip", ".zip")
    for code in codes:
        grp = next((k for k in formats if (k.get("assetFormatType") or {}).get("code") == code), None)
        if not grp:
            continue
        files = grp.get("files") or []
        for pat in pats:
            m = [t for t in files if t["name"].lower().endswith(pat)]
            if m:
                return code, m[0]
        if files:
            return code, files[0]
    raise ValueError(f"No archive for kind={kind}: {[(k.get('assetFormatType') or {}).get('code') for k in formats]}")


def download_one(item):
    role = item["role"]
    uid = item["uid"]
    out_dir = FAB_V3 / role
    out_dir.mkdir(parents=True, exist_ok=True)
    # Check if already extracted
    existing_imgs = [p for p in out_dir.rglob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".tga", ".exr")]
    existing_fbx = [p for p in out_dir.rglob("*.fbx")]
    if existing_imgs and (item["kind"] == "surface" or existing_fbx):
        print(f"[FAB-V3] Reusing existing {role} ({len(existing_imgs)} imgs, {len(existing_fbx)} fbx)")
        meta = req(f"{BASE}/{uid}").json()
        return {
            "role": role,
            "uid": uid,
            "title": meta.get("title", role),
            "group": item["group"],
            "folder": str(out_dir),
            "files": sorted(str(p.relative_to(out_dir)) for p in out_dir.rglob("*") if p.is_file()),
            "meshes": sorted(str(p.relative_to(out_dir)) for p in out_dir.rglob("*.fbx")),
        }

    meta = req(f"{BASE}/{uid}").json()
    formats = req(f"{BASE}/{uid}/asset-formats").json()
    code, fobj = pick_archive(formats, item["kind"])
    fuid = fobj["uid"]
    fname = fobj["name"]
    links = req(f"{BASE}/{uid}/asset-formats/{code}/files/{fuid}/download-info").json().get("downloadInfo") or []
    dl_url = next((x["downloadUrl"] for x in links if x.get("type") == "binary"), None) or (links[0]["downloadUrl"] if links else None)
    if not dl_url:
        raise RuntimeError(f"No downloadUrl for {role} ({uid})")

    zpath = out_dir / fname
    h = hashlib.sha256()
    with req(dl_url, stream=True) as r, open(zpath, "wb") as fp:
        for chunk in r.iter_content(1 << 16):
            if chunk:
                fp.write(chunk)
                h.update(chunk)
    with zipfile.ZipFile(zpath, "r") as zf:
        zf.extractall(out_dir)
    zpath.unlink(missing_ok=True)
    files = sorted(str(p.relative_to(out_dir)) for p in out_dir.rglob("*") if p.is_file())
    meshes = sorted(str(p.relative_to(out_dir)) for p in out_dir.rglob("*.fbx"))
    print(f"[FAB-V3] Downloaded {role:20s} | {meta.get('title','')} | files={len(files)} | meshes={len(meshes)}")
    return {
        "role": role,
        "uid": uid,
        "title": meta.get("title", role),
        "group": item["group"],
        "archive": fname,
        "sha256": h.hexdigest(),
        "folder": str(out_dir),
        "files": files,
        "meshes": meshes,
    }


# -----------------------------------------------------------------------------
# Pixel-Level Secondary Color/Contrast Calibration (v3.1 + Temperate Hills Unity!)
# -----------------------------------------------------------------------------
def find_map(folder: Path, keywords):
    imgs = [p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".tga")]
    for kw in keywords:
        hits = [p for p in imgs if kw in p.stem.lower()]
        if hits:
            # Prefer 2K or highest-res non-thumb
            hits.sort(key=lambda p: p.stat().st_size, reverse=True)
            return hits[0]
    return None


def load_rgb(path: Path, size: int) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def load_gray(path: Path, size: int, default_val: float = 0.5) -> np.ndarray:
    if path is None or not path.exists():
        return np.full((size, size), default_val, dtype=np.float32)
    im = Image.open(path)
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    arr = np.asarray(im, dtype=np.float32) / 255.0
    if arr.ndim == 3:
        # Critical Quixel rule: Opacity/Roughness/AO JPGs can be packed in Red channel only!
        return arr[..., 0]
    return arr


def rgb_to_hsv(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    df = mx - mn
    h = np.zeros_like(mx)
    m = df > 1e-6
    mr = m & (mx == r)
    mg = m & (mx == g) & (~mr)
    mb = m & (~mr) & (~mg)
    h[mr] = ((g[mr] - b[mr]) / df[mr]) % 6.0
    h[mg] = ((b[mg] - r[mg]) / df[mg]) + 2.0
    h[mb] = ((r[mb] - g[mb]) / df[mb]) + 4.0
    h = (h / 6.0) % 1.0
    s = np.where(mx > 1e-6, df / np.maximum(mx, 1e-6), 0.0)
    return h, s, mx


def hsv_to_rgb(h, s, v):
    h6 = (h % 1.0) * 6.0
    hi = np.floor(h6).astype(int) % 6
    f = h6 - np.floor(h6)
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    out = np.zeros(h.shape + (3,), dtype=np.float32)
    for k, (c0, c1, c2) in enumerate([(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)]):
        m = (hi == k)
        out[..., 0] = np.where(m, c0, out[..., 0])
        out[..., 1] = np.where(m, c1, out[..., 1])
        out[..., 2] = np.where(m, c2, out[..., 2])
    return np.clip(out, 0.0, 1.0)


def calibrate_color(rgb: np.ndarray, target_lum: float, target_sat_scale: float,
                    cool_shift: tuple, contrast: float = 1.12, mask: np.ndarray = None) -> np.ndarray:
    """FPSGAME v3.1 + Temperate Hills Photoreal Color & Contrast Unification:
    - Normalizes mean perceptual luma into target dark-moody PBR envelope (prevents chalky >0.50 or crushed black)
    - Pulls saturation into restrained realistic botanical/mineral envelope (zero neon cartoon green)
    - Applies subtle cool damp shadow/midtone balance & crisp S-curve micro-contrast.
    """
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    ref_lum = float(lum[mask].mean()) if (mask is not None and mask.any()) else float(lum.mean())
    gain = target_lum / max(ref_lum, 0.03)
    gain = float(np.clip(gain, 0.45, 2.20))

    c = np.clip(rgb * gain, 0.0, 1.0)
    # Apply subtle contrast pivot around target_lum
    c = np.clip((c - target_lum) * contrast + target_lum, 0.008, 0.88)
    h, s, v = rgb_to_hsv(c)
    s = np.clip(s * target_sat_scale, 0.0, 0.52)
    c = hsv_to_rgb(h, s, v)
    c[..., 0] *= cool_shift[0]
    c[..., 1] *= cool_shift[1]
    c[..., 2] *= cool_shift[2]
    return np.clip(c, 0.008, 0.86)


def dilate_rgb_into_transparent(rgb: np.ndarray, alpha: np.ndarray, iters: int = 8) -> np.ndarray:
    """Bleeds opaque leaf colors into alpha=0 pixels so GPU mipmapping NEVER produces white/grey edge halos!"""
    out = rgb.copy()
    valid = alpha > 0.35
    for _ in range(iters):
        if valid.all():
            break
        acc = np.zeros_like(out)
        cnt = np.zeros(alpha.shape, dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sv = np.roll(np.roll(valid, dy, axis=0), dx, axis=1)
            sr = np.roll(np.roll(out, dy, axis=0), dx, axis=1)
            acc += sr * sv[..., None]
            cnt += sv.astype(np.float32)
        fill = (~valid) & (cnt > 0)
        if not fill.any():
            break
        out[fill] = acc[fill] / cnt[fill, None]
        valid[fill] = True
    return out


def stretch_height(h: np.ndarray) -> np.ndarray:
    lo, hi = float(np.percentile(h, 2)), float(np.percentile(h, 98))
    if hi - lo < 1e-4:
        return np.full_like(h, 0.5)
    return np.clip((h - lo) / (hi - lo), 0.02, 0.98)


def save_rgb(arr: np.ndarray, path: Path):
    Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(path)


def save_rgba(rgb: np.ndarray, a: np.ndarray, path: Path):
    rgba = np.concatenate([rgb, a[..., None]], axis=-1)
    Image.fromarray(np.clip(rgba * 255.0, 0, 255).astype(np.uint8), mode="RGBA").save(path)


def calibrate_all(manifest: dict) -> dict:
    out_manifest = {}
    for role, info in manifest.items():
        folder = Path(info["folder"])
        grp = info["group"]
        sz = 1024 if grp == "sprig_atlas" else 2048

        p_bc = find_map(folder, ("basecolor", "albedo", "diffuse", "_col", "_bc"))
        p_n  = find_map(folder, ("normal", "_nrm", "_n."))
        p_ao = find_map(folder, ("_ao", "ambientocclusion", "cavity"))
        p_r  = find_map(folder, ("roughness", "gloss"))
        p_h  = find_map(folder, ("displacement", "height", "bump"))
        p_op = find_map(folder, ("opacity", "alpha", "mask"))
        p_tr = find_map(folder, ("translucency", "subsurface"))

        if not p_bc:
            raise RuntimeError(f"Missing BaseColor map in {folder}: {info['files'][:10]}")

        bc = load_rgb(p_bc, sz)
        nrm = load_rgb(p_n, sz) if p_n else np.full((sz, sz, 3), [0.5, 0.5, 1.0], dtype=np.float32)
        ao = load_gray(p_ao, sz, 0.92)
        rgh = load_gray(p_r, sz, 0.78)
        if p_r and "gloss" in p_r.stem.lower():
            rgh = 1.0 - rgh
        hgt = stretch_height(load_gray(p_h, sz, 0.5)) if p_h else stretch_height(0.299*bc[...,0] + 0.587*bc[...,1] + 0.114*bc[...,2])

        rec = {"group": grp, "size": sz}

        if grp == "hedge_surface":
            # Unified deep cool-evergreen clipped topiary palette matching concept art & FPSGAME v3.1!
            # Target sRGB luma: dark=0.145, mid=0.175, rich=0.195; cool yew/boxwood green bias, zero neon yellow!
            t_lum = {"hedge_fig_dark": 0.148, "hedge_fig_mid": 0.176, "hedge_fig_rich": 0.196}[role]
            bc_cal = calibrate_color(bc, target_lum=t_lum, target_sat_scale=0.76, cool_shift=(0.86, 1.04, 0.88), contrast=1.18)
            # Deepen interior leaf-pocket AO & pull roughness into crisp damp-matte dynamic range (0.58..0.90)
            ao_cal = np.clip(ao ** 1.25 * (0.55 + 0.45 * hgt), 0.12, 1.0)
            rgh_cal = np.clip(0.56 + 0.34 * rgh, 0.48, 0.92)
            arh = np.stack([ao_cal, rgh_cal, hgt], axis=-1)

            f_bc, f_n, f_arh = PREP_V3 / f"T_HMV3_{role}_BC.png", PREP_V3 / f"T_HMV3_{role}_N.png", PREP_V3 / f"T_HMV3_{role}_ARH.png"
            save_rgb(bc_cal, f_bc)
            save_rgb(nrm, f_n)
            save_rgb(arh, f_arh)
            rec.update({"bc": str(f_bc), "n": str(f_n), "arh": str(f_arh)})
            print(f"[CAL-V3] {role:20s} srgb_mean=({bc_cal[...,0].mean():.3f},{bc_cal[...,1].mean():.3f},{bc_cal[...,2].mean():.3f}) h_std={hgt.std():.3f}")

        elif grp == "sprig_atlas":
            op = load_gray(p_op, sz, 1.0)
            # Ensure crisp binary-soft alpha mask & bleed calibrated RGB into transparent background
            fg = op > 0.35
            # Match exact cool-dark evergreen hue/value of hedge_fig_dark/mid so fringe blends 100% seamlessly!
            bc_cal = calibrate_color(bc, target_lum=0.170, target_sat_scale=0.74, cool_shift=(0.84, 1.05, 0.86), contrast=1.12, mask=fg)
            bc_dil = dilate_rgb_into_transparent(bc_cal, op, iters=10)
            tr = load_gray(p_tr, sz, 0.25)
            rgh_cal = np.clip(0.64 + 0.28 * rgh, 0.58, 0.94)
            ort = np.stack([ao, rgh_cal, tr], axis=-1)

            f_bo, f_n, f_ort = PREP_V3 / f"T_HMV3_{role}_BO.png", PREP_V3 / f"T_HMV3_{role}_N.png", PREP_V3 / f"T_HMV3_{role}_ORT.png"
            save_rgba(bc_dil, op, f_bo)
            save_rgb(nrm, f_n)
            save_rgb(ort, f_ort)
            rec.update({"bo": str(f_bo), "n": str(f_n), "ort": str(f_ort)})
            fg_m = bc_cal[fg] if fg.any() else bc_cal.reshape(-1, 3)
            print(f"[CAL-V3] {role:20s} opaque={fg.mean()*100:4.1f}% fg_mean=({fg_m[:,0].mean():.3f},{fg_m[:,1].mean():.3f},{fg_m[:,2].mean():.3f})")

        elif grp == "bark_surface":
            # Deep damp gnarled charcoal-umber vine bark (contrasts dramatically against flat green hedge walls!)
            bc_cal = calibrate_color(bc, target_lum=0.155, target_sat_scale=0.58, cool_shift=(0.94, 0.92, 0.88), contrast=1.24)
            ao_cal = np.clip(ao ** 1.30, 0.15, 1.0)
            rgh_cal = np.clip(0.55 + 0.36 * rgh, 0.50, 0.94)
            arh = np.stack([ao_cal, rgh_cal, hgt], axis=-1)

            f_bc, f_n, f_arh = PREP_V3 / f"T_HMV3_{role}_BC.png", PREP_V3 / f"T_HMV3_{role}_N.png", PREP_V3 / f"T_HMV3_{role}_ARH.png"
            save_rgb(bc_cal, f_bc)
            save_rgb(nrm, f_n)
            save_rgb(arh, f_arh)
            rec.update({"bc": str(f_bc), "n": str(f_n), "arh": str(f_arh)})
            print(f"[CAL-V3] {role:20s} srgb_mean=({bc_cal[...,0].mean():.3f},{bc_cal[...,1].mean():.3f},{bc_cal[...,2].mean():.3f})")

        elif grp == "stone_surface":
            # Damp cool slate-grey ancient mossy flagstones (v3.1 ground albedo ceiling 0.195-0.235, crisp wet stone contrast!)
            bc_cal = calibrate_color(bc, target_lum=0.205, target_sat_scale=0.68, cool_shift=(0.92, 0.98, 1.02), contrast=1.20)
            ao_cal = np.clip(ao ** 1.25, 0.15, 1.0)
            # Wet glossy stone tops vs matte mossy joints
            rgh_cal = np.clip(0.32 + 0.54 * rgh, 0.24, 0.92)
            arh = np.stack([ao_cal, rgh_cal, hgt], axis=-1)

            f_bc, f_n, f_arh = PREP_V3 / f"T_HMV3_{role}_BC.png", PREP_V3 / f"T_HMV3_{role}_N.png", PREP_V3 / f"T_HMV3_{role}_ARH.png"
            save_rgb(bc_cal, f_bc)
            save_rgb(nrm, f_n)
            save_rgb(arh, f_arh)
            rec.update({"bc": str(f_bc), "n": str(f_n), "arh": str(f_arh)})
            print(f"[CAL-V3] {role:20s} srgb_mean=({bc_cal[...,0].mean():.3f},{bc_cal[...,1].mean():.3f},{bc_cal[...,2].mean():.3f})")

        else:  # branch_3d
            bc_cal = calibrate_color(bc, target_lum=0.165, target_sat_scale=0.68, cool_shift=(0.90, 0.98, 0.88), contrast=1.20)
            orm = np.stack([ao, np.clip(0.58 + 0.34 * rgh, 0.50, 0.94), np.zeros_like(ao)], axis=-1)
            f_bc, f_n, f_orm = PREP_V3 / f"T_HMV3_{role}_BC.png", PREP_V3 / f"T_HMV3_{role}_N.png", PREP_V3 / f"T_HMV3_{role}_ORM.png"
            save_rgb(bc_cal, f_bc)
            save_rgb(nrm, f_n)
            save_rgb(orm, f_orm)
            rec.update({"bc": str(f_bc), "n": str(f_n), "orm": str(f_orm)})
            print(f"[CAL-V3] {role:20s} srgb_mean=({bc_cal[...,0].mean():.3f},{bc_cal[...,1].mean():.3f},{bc_cal[...,2].mean():.3f})")

        out_manifest[role] = rec
    return out_manifest


def main():
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(download_one, V3_SELECTION))
    fab_man = {"batch": "20261213-CampV3", "assets": {r["role"]: r for r in results}}
    (SRC_ROOT / "fab-v3-manifest.json").write_text(json.dumps(fab_man, indent=2, ensure_ascii=False), encoding="utf-8")
    prep_man = calibrate_all(fab_man["assets"])
    (SRC_ROOT / "prepared-v3-manifest.json").write_text(json.dumps(prep_man, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE-FAB-V3] Acquired & v3.1-calibrated {len(prep_man)} Fab Quixel V3 asset sets!")


if __name__ == "__main__":
    main()
