"""Inspect downloaded Plains-R1 Quixel Megascans assets and build calibrated 2x2 2K PBR Meadow Atlas.

Outputs under F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1/MeadowAtlas/:
  - T_PlainsAtlas_Color.png   (2048x2048 RGB sRGB, Chlorophyll-Engine lush sunlit chartreuse/emerald palette)
  - T_PlainsAtlas_Normal.png  (2048x2048 RGB DirectX tangent normal, auto-verified vs Displacement)
  - T_PlainsAtlas_ARH.png     (2048x2048 RGB linear: R=AO, G=Roughness, B=Height/Displacement)
  - meadow_atlas_preview.png  (visual QA contact sheet: 4 surfaces + grass & wildflower albedo cards)
  - quixel_inspection.json    (glTF node/bounds/tris audit & surface calibration stats)
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1")
FAB_ROOT = SRC_ROOT / "Fab"
ATLAS_DIR = SRC_ROOT / "MeadowAtlas"
ATLAS_DIR.mkdir(parents=True, exist_ok=True)

TILE = 1024  # 2x2 -> 2048x2048


def inspect_gltf_bounds(gltf_path: Path):
    data = json.loads(gltf_path.read_text(encoding="utf-8-sig"))
    accessors = data.get("accessors", [])
    meshes = data.get("meshes", [])
    nodes = data.get("nodes", [])
    out_nodes = []
    for ni, node in enumerate(nodes):
        nm = node.get("name", f"node_{ni}")
        if "mesh" not in node:
            continue
        lo = nm.lower()
        if "billboard" in lo or any(t in lo for t in ("_lod1", "_lod2", "_lod3", "_lod4")):
            continue
        mesh = meshes[node["mesh"]]
        bmin = np.array([1e9, 1e9, 1e9], dtype=np.float64)
        bmax = np.array([-1e9, -1e9, -1e9], dtype=np.float64)
        tris = 0
        for prim in mesh.get("primitives", []):
            pos_i = prim.get("attributes", {}).get("POSITION")
            if pos_i is not None:
                acc = accessors[pos_i]
                if "min" in acc and "max" in acc:
                    bmin = np.minimum(bmin, np.array(acc["min"], dtype=np.float64))
                    bmax = np.maximum(bmax, np.array(acc["max"], dtype=np.float64))
            idx_i = prim.get("indices")
            if idx_i is not None:
                tris += accessors[idx_i].get("count", 0) // 3
        ext = bmax - bmin
        out_nodes.append({
            "name": nm,
            "size_m_gltf_xyz": [round(float(v), 3) for v in ext],
            "min_m_gltf_xyz": [round(float(v), 3) for v in bmin],
            "max_m_gltf_xyz": [round(float(v), 3) for v in bmax],
            "tris": int(tris),
        })
    return out_nodes


def find_map(folder: Path, suffix: str, required=True):
    for p in sorted(folder.rglob("*")):
        if p.is_file() and p.name.lower().endswith(suffix.lower()) and "billboard" not in p.name.lower():
            return p
    if required:
        raise FileNotFoundError(f"Missing *{suffix} in {folder}")
    return None


def load_rgb(path: Path, size: int) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if im.size != (size, size):
        im = im.resize((size, size), Image.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def load_gray(path: Path, size: int, default=0.5) -> np.ndarray:
    if path is None:
        return np.full((size, size), default, dtype=np.float32)
    im = Image.open(path).convert("L")
    if im.size != (size, size):
        im = im.resize((size, size), Image.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def srgb_to_lin(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c: np.ndarray) -> np.ndarray:
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * (c ** (1.0 / 2.4)) - 0.055)


def calibrate_albedo(rgb_srgb: np.ndarray, target_luma: float, tint_rgb: tuple, sat_scale: float) -> np.ndarray:
    lin = srgb_to_lin(rgb_srgb)
    lum = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    gain = float(np.clip(target_luma / max(float(np.mean(lum)), 1e-4), 0.40, 4.5))
    lin = lin * gain
    lum2 = (0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2])[..., None]
    lin = lum2 + (lin - lum2) * sat_scale
    lin = lin * np.array(tint_rgb, dtype=np.float32)[None, None, :]
    return lin_to_srgb(np.clip(lin, 0.004, 0.88))


def verify_dx_normal(nrm: np.ndarray, disp: np.ndarray):
    nx = nrm[..., 0] * 2.0 - 1.0
    ny = nrm[..., 1] * 2.0 - 1.0
    dh_dy, dh_dx = np.gradient(disp)
    corr_x = float(np.corrcoef(nx.ravel()[::16], (-dh_dx).ravel()[::16])[0, 1])
    corr_y_dx = float(np.corrcoef(ny.ravel()[::16], (-dh_dy).ravel()[::16])[0, 1])
    flipped = False
    out = nrm.copy()
    if corr_y_dx < -0.05:
        out[..., 1] = 1.0 - out[..., 1]
        flipped = True
    return out, round(corr_x, 3), round(corr_y_dx, 3), flipped


def main():
    manifest = json.loads((SRC_ROOT / "fab-manifest.json").read_text(encoding="utf-8"))["acquired"]

    # 1) Inspect all 13 3D glTF assets
    inspect_3d = {}
    for item in manifest:
        if item["kind"] != "3d":
            continue
        role = item["role"]
        folder = FAB_ROOT / role
        gltfs = [folder / g for g in item["gltf_files"] if "nonue" not in g.lower()]
        gltf_p = gltfs[0] if gltfs else (folder / item["gltf_files"][0])
        nodes = inspect_gltf_bounds(gltf_p)
        inspect_3d[role] = {
            "title": item["title"],
            "category": item["category"],
            "gltf": str(gltf_p.relative_to(folder)).replace("\\", "/"),
            "variant_count": len(nodes),
            "nodes": nodes[:8],
        }
        dims = nodes[0]["size_m_gltf_xyz"] if nodes else []
        tris = nodes[0]["tris"] if nodes else 0
        print(f"[3D] {role:24s} | vars={len(nodes):2d} | node0_m={dims} | tris={tris} | {item['title']}")

    # 2) Build 2x2 2K Calibrated PBR Meadow Atlas (Chlorophyll-Engine lush green turf palette!)
    # TL (0,0): Sunlit vibrant chartreuse-emerald open meadow turf (Clover-on-grass calibrated bright chartreuse!)
    # TR (1,0): Rich mid-emerald wild grass meadow variation
    # BL (0,1): Shaded deep woodland-grove understory turf
    # BR (1,1): Warm sunlit compacted meadow footpath (seamless earth/dry-grass blend, never an opacity card!)
    QUAD_SPECS = [
        (0, 0, "plains_surf_clover",      "SunlitMeadow",  0.128, (0.98, 1.18, 0.48), 1.16, 0.04, 1.05),
        (1, 0, "plains_surf_wildgrass_a", "EmeraldSward",  0.095, (0.86, 1.16, 0.50), 1.18, 0.04, 1.08),
        (0, 1, "plains_surf_wildgrass_b", "GroveFloor",    0.048, (0.78, 0.96, 0.58), 0.96, 0.06, 1.05),
        (1, 1, "plains_surf_wildgrass_a", "MeadowTrail",   0.138, (1.32, 1.04, 0.66), 0.52, 0.02, 1.02),
    ]

    atlas_col = np.zeros((TILE * 2, TILE * 2, 3), dtype=np.uint8)
    atlas_nrm = np.zeros((TILE * 2, TILE * 2, 3), dtype=np.uint8)
    atlas_arh = np.zeros((TILE * 2, TILE * 2, 3), dtype=np.uint8)
    surf_stats = {}

    for qx, qy, role, label, tluma, tint, sat, rbias, hgain in QUAD_SPECS:
        folder = FAB_ROOT / role
        col_raw = load_rgb(find_map(folder, "_BaseColor.jpg"), TILE)
        nrm_raw = load_rgb(find_map(folder, "_Normal.jpg"), TILE)
        ao_raw = load_gray(find_map(folder, "_AO.jpg", required=False), TILE, default=0.88)
        rgh_raw = load_gray(find_map(folder, "_Roughness.jpg", required=False), TILE, default=0.82)
        disp_raw = load_gray(find_map(folder, "_Displacement.jpg", required=False), TILE, default=0.5)
        cav_raw = load_gray(find_map(folder, "_Cavity.jpg", required=False), TILE, default=0.85)

        col_cal = calibrate_albedo(col_raw, tluma, tint, sat)
        ao_comb = np.clip(ao_raw * (0.82 + 0.18 * cav_raw), 0.25, 1.0)
        rgh_cal = np.clip(rgh_raw + rbias, 0.45, 0.96)
        p2, p98 = np.percentile(disp_raw, [2, 98])
        h_norm = np.clip((disp_raw - p2) / max(p98 - p2, 1e-4), 0.0, 1.0)
        h_norm = np.clip(0.5 + (h_norm - 0.5) * hgain, 0.02, 0.98)
        nrm_dx, cx, cy, flipped = verify_dx_normal(nrm_raw, h_norm)

        y0, y1 = qy * TILE, (qy + 1) * TILE
        x0, x1 = qx * TILE, (qx + 1) * TILE
        atlas_col[y0:y1, x0:x1] = np.rint(col_cal * 255.0).clip(0, 255).astype(np.uint8)
        atlas_nrm[y0:y1, x0:x1] = np.rint(nrm_dx * 255.0).clip(0, 255).astype(np.uint8)
        atlas_arh[y0:y1, x0:x1, 0] = np.rint(ao_comb * 255.0).clip(0, 255).astype(np.uint8)
        atlas_arh[y0:y1, x0:x1, 1] = np.rint(rgh_cal * 255.0).clip(0, 255).astype(np.uint8)
        atlas_arh[y0:y1, x0:x1, 2] = np.rint(h_norm * 255.0).clip(0, 255).astype(np.uint8)

        surf_stats[role] = {
            "quad": [qx, qy],
            "label": label,
            "raw_luma_lin": round(float(np.mean(srgb_to_lin(col_raw))), 4),
            "cal_luma_lin": round(float(np.mean(srgb_to_lin(col_cal))), 4),
            "rough_mean": round(float(np.mean(rgh_cal)), 3),
            "normal_green_flipped": flipped,
        }
        print(f"[SURF] {role:24s} | linLuma {surf_stats[role]['raw_luma_lin']:.3f}->{surf_stats[role]['cal_luma_lin']:.3f} | rgh={surf_stats[role]['rough_mean']:.2f} | flip={flipped}")

    Image.fromarray(atlas_col).save(ATLAS_DIR / "T_PlainsAtlas_Color.png")
    Image.fromarray(atlas_nrm).save(ATLAS_DIR / "T_PlainsAtlas_Normal.png")
    Image.fromarray(atlas_arh).save(ATLAS_DIR / "T_PlainsAtlas_ARH.png")

    # 3) Visual QA sheet: 2x2 Meadow Atlas + 4 key plant albedo cards
    sheet = Image.new("RGB", (1536, 1024), (18, 22, 18))
    sheet.paste(Image.fromarray(atlas_col).resize((512, 512), Image.LANCZOS), (0, 0))
    sheet.paste(Image.fromarray(atlas_nrm).resize((512, 512), Image.LANCZOS), (512, 0))
    sheet.paste(Image.fromarray(atlas_arh).resize((512, 512), Image.LANCZOS), (1024, 0))
    dr = ImageDraw.Draw(sheet)
    dr.text((10, 8), "2x2 Plains Meadow Atlas (TL:Sunlit TR:Clover BL:Grove BR:Trail)", fill=(255, 255, 255))
    dr.text((522, 8), "DirectX Normal Atlas", fill=(255, 255, 255))
    dr.text((1034, 8), "ARH (R=AO G=Rough B=Height)", fill=(255, 255, 255))

    sample_roles = ["plains_tall_grass_a", "plains_cocksfoot_grass", "plains_yellow_buttercup", "plains_white_chamomile"]
    for idx, rname in enumerate(sample_roles):
        bf = find_map(FAB_ROOT / rname, "_b.png", required=False) or find_map(FAB_ROOT / rname, "_b-o.png", required=False)
        if bf:
            im = Image.open(bf).convert("RGB").resize((384, 512), Image.LANCZOS)
            sheet.paste(im, (idx * 384, 512))
            dr.text((idx * 384 + 8, 520), rname, fill=(255, 255, 80))

    sheet.save(ATLAS_DIR / "meadow_atlas_preview.png")
    (ATLAS_DIR / "quixel_inspection.json").write_text(
        json.dumps({"surfaces": surf_stats, "models_3d": inspect_3d}, indent=2), encoding="utf-8"
    )
    print(f"PLAINS_ATLAS_COMPLETE -> {ATLAS_DIR}")


if __name__ == "__main__":
    main()
