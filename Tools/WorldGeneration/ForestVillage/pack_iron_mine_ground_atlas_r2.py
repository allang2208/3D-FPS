"""Pack 4 downloaded Fab Quixel Megascans surface packs (INCLUDING real 2K *_Displacement.jpg heightmaps!)
into 3 mip-safe 2x2 wrapped-gutter 2048x2048 PBR atlases for M_IM_WorkGround_Displaced (6-step POM +
height-contrast 4-layer interlocking) and Blender 3D heightmap vertex micro-displacement.

Quadrant layout (matches river_shore.ush pattern -> only 3 atlas textures + 1 zone mask = 4 samplers!):
  Q(0,0) = Icelandic Red Gravel        (Yard crushed ironstone gravel)
  Q(1,0) = Layered Rock Cliff          (Pit fractured ironstone bedrock & cut-banks)
  Q(0,1) = Gravel on Soil              (Haulage ramps & compacted work tracks)
  Q(1,1) = Coal Debris                 (Blast furnace slag, rail ballast & crusher apron)
"""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
from PIL import Image

FAB_MANIFEST = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\IronMine-R1\fab-manifest.json")
OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\IronMine-R2\GroundAtlas")

TILE = 1024
GUTTER = 16
INNER = TILE - 2 * GUTTER  # 992 px usable interior, 16 px wrapped border on every side!

QUADRANTS = [
    # (role, qx, qy, label)
    ("m2_icelandic_red_gravel",    0, 0, "RedGravel"),
    ("m1_ironstone_cliff_layered", 1, 0, "IronstoneBedrock"),
    ("m2_gravel_on_soil",          0, 1, "SoilGravel"),
    ("m3_coal_debris",             1, 1, "CoalSlag"),
]


def find_tex(folder: Path, keys: tuple[str, ...]) -> Path | None:
    files = [p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png")]
    for k in keys:
        for p in files:
            if k in p.name.lower():
                return p
    return None


def wrap_pad(arr: np.ndarray, pad: int) -> np.ndarray:
    """Wrap-pad (H, W, C) or (H, W) array by `pad` pixels on all 4 sides for seamless mip gutters."""
    if arr.ndim == 3:
        return np.pad(arr, ((pad, pad), (pad, pad), (0, 0)), mode="wrap")
    return np.pad(arr, ((pad, pad), (pad, pad)), mode="wrap")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mf = json.loads(FAB_MANIFEST.read_text(encoding="utf-8"))
    by_role = {a["role"]: Path(a["folder"]) for a in mf["assets"]}

    atlas_bc = np.zeros((TILE * 2, TILE * 2, 3), dtype=np.uint8)
    atlas_n = np.zeros((TILE * 2, TILE * 2, 3), dtype=np.uint8)
    atlas_arh = np.zeros((TILE * 2, TILE * 2, 3), dtype=np.uint8)

    meta = {"tile_px": TILE, "gutter_px": GUTTER, "inner_px": INNER, "quadrants": {}}

    for role, qx, qy, label in QUADRANTS:
        folder = by_role[role]
        p_b = find_tex(folder, ("_basecolor", "basecolor", "albedo"))
        p_n = find_tex(folder, ("_normal", "normal"))
        p_ao = find_tex(folder, ("_ao.", "_ao_"))
        p_r = find_tex(folder, ("_roughness", "roughness"))
        p_d = find_tex(folder, ("_displacement", "displacement"))
        p_bp = find_tex(folder, ("_bump", "bump"))
        assert p_b and p_n and p_d, f"Missing BC/Normal/Displacement in {folder}"

        bc = np.asarray(Image.open(p_b).convert("RGB").resize((INNER, INNER), Image.Resampling.LANCZOS), dtype=np.float32)
        # Mildly enrich ironstone warmth on RedGravel & Bedrock so iron mine identity reads crisply
        if label == "RedGravel":
            bc[:, :, 0] *= 1.06
            bc[:, :, 1] *= 0.96
            bc[:, :, 2] *= 0.88
        elif label == "IronstoneBedrock":
            bc[:, :, 0] *= 1.08
            bc[:, :, 1] *= 0.90
            bc[:, :, 2] *= 0.82
        elif label == "SoilGravel":
            bc[:, :, 0] *= 1.02
            bc[:, :, 1] *= 0.97
            bc[:, :, 2] *= 0.92
        bc_u8 = np.rint(np.clip(bc, 0, 255)).astype(np.uint8)

        # Convert Quixel OpenGL normal -> DirectX UE5 normal (flip G channel once here!)
        nrm = np.asarray(Image.open(p_n).convert("RGB").resize((INNER, INNER), Image.Resampling.LANCZOS), dtype=np.uint8).copy()
        nrm[:, :, 1] = 255 - nrm[:, :, 1]

        ao = np.asarray(Image.open(p_ao).convert("L").resize((INNER, INNER), Image.Resampling.BILINEAR), dtype=np.float32) if p_ao else np.full((INNER, INNER), 255.0, dtype=np.float32)
        rgh = np.asarray(Image.open(p_r).convert("L").resize((INNER, INNER), Image.Resampling.BILINEAR), dtype=np.float32) if p_r else np.full((INNER, INNER), 215.0, dtype=np.float32)

        # True 2K Displacement Heightmap (percentile contrast-normalized + 22% Bump micro-edge sharpening!)
        disp = np.asarray(Image.open(p_d).convert("L").resize((INNER, INNER), Image.Resampling.LANCZOS), dtype=np.float32)
        p02, p98 = float(np.percentile(disp, 2.0)), float(np.percentile(disp, 98.0))
        disp_n = np.clip((disp - p02) / max(1.0, p98 - p02), 0.0, 1.0)
        if p_bp:
            bump = np.asarray(Image.open(p_bp).convert("L").resize((INNER, INNER), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
            disp_n = np.clip(0.78 * disp_n + 0.22 * bump, 0.0, 1.0)
        h_u8 = np.rint(disp_n * 255.0).clip(0, 255).astype(np.uint8)
        arh_u8 = np.stack([np.rint(ao).clip(0, 255).astype(np.uint8), np.rint(rgh).clip(0, 255).astype(np.uint8), h_u8], axis=2)

        # Also save standalone 1024x1024 seamless heightmap PNG for Blender 3D physical micro-displacement!
        Image.fromarray(h_u8, mode="L").save(OUT_DIR / f"H_{label}_1K.png")

        y0, y1 = qy * TILE, (qy + 1) * TILE
        x0, x1 = qx * TILE, (qx + 1) * TILE
        atlas_bc[y0:y1, x0:x1] = wrap_pad(bc_u8, GUTTER)
        atlas_n[y0:y1, x0:x1] = wrap_pad(nrm, GUTTER)
        atlas_arh[y0:y1, x0:x1] = wrap_pad(arh_u8, GUTTER)

        meta["quadrants"][label] = {
            "role": role, "qx": qx, "qy": qy,
            "disp_src": p_d.name, "disp_p02_p98": [round(p02, 1), round(p98, 1)],
            "height_1k": str(OUT_DIR / f"H_{label}_1K.png"),
        }
        print(f"[ATLAS-OK] Q({qx},{qy}) {label:<18s} disp={p_d.name} p02..98=[{p02:.0f}..{p98:.0f}]", flush=True)

    Image.fromarray(atlas_bc, mode="RGB").save(OUT_DIR / "T_IM_GroundAtlas_BC.png")
    Image.fromarray(atlas_n, mode="RGB").save(OUT_DIR / "T_IM_GroundAtlas_N.png")
    Image.fromarray(atlas_arh, mode="RGB").save(OUT_DIR / "T_IM_GroundAtlas_ARH.png")
    (OUT_DIR / "ground_atlas_manifest.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(f"PACK_GROUND_ATLAS_R2_OK -> {OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
