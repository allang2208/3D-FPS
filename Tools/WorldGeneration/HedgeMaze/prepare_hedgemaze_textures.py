"""Calibrate & pack all 11 Fab Quixel Megascans assets for the Hedge Maze Dungeon Entry Camp.

Applies FPSGAME Docs/Art/prop-color-contrast-standard.md:
  - Linear-light albedo calibration (no neon/plastic foliage greens; dark moody Goblet-of-Fire forest yew/ivy & damp humic mud).
  - Packs surfaces into 2K BC / Normal / ARH (AO, Roughness, Height) + 2K 4-ch Hedge Core Displacement Atlas.
  - Packs 3D foliage plants into 1024px BO (RGBA: BaseColor + Opacity for Alpha Coverage Mipmap), N, ORT (AO, Roughness, Translucency).
  - Packs 3D structural meshes (roots, stone gate pillar) into 2K BC / N / ORM.

Output root (F drive SourceAssets per WORKFLOW.md §4.1):
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PreparedTextures/
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
MANIFEST_PATH = SRC_ROOT / "fab-manifest.json"
OUT_ROOT = SRC_ROOT / "PreparedTextures"
OUT_ROOT.mkdir(parents=True, exist_ok=True)


def srgb_to_lin(arr: np.ndarray) -> np.ndarray:
    a = np.clip(arr, 0.0, 1.0)
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(arr: np.ndarray) -> np.ndarray:
    a = np.clip(arr, 0.0, 1.0)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * (a ** (1.0 / 2.4)) - 0.055)


def load_rgb(path: Path, size: int) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def load_gray(path: Path | None, size: int, default_val: float = 0.5) -> np.ndarray:
    if path is None or not path.exists():
        return np.full((size, size), default_val, dtype=np.float32)
    im = Image.open(path)
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    arr = np.asarray(im, dtype=np.float32) / 255.0
    if arr.ndim == 2:
        return arr
    # Quixel Megascans Fab archives frequently pack Opacity/AO/Roughness/Disp into the Red channel only!
    # Using arr[..., 0] works identically for both standard grayscale RGB (R==G==B) and R-only packed JPGs.
    return arr[..., 0]


def find_tex(folder: Path, textures: list[str], key: str, exclude_billboard: bool = True) -> Path | None:
    key_l = f"_{key.lower()}."
    for rel in textures:
        low = rel.lower()
        if exclude_billboard and "billboard" in low:
            continue
        if low.endswith(key_l + "jpg") or low.endswith(key_l + "png") or key_l in low:
            return folder / rel
    return None


def calibrate_albedo(rgb_srgb: np.ndarray, profile: str) -> np.ndarray:
    """Calibrate Quixel albedo in linear light to match FPSGAME temperate realism & moody Goblet-of-Fire hedge palette."""
    lin = srgb_to_lin(rgb_srgb)
    luma = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    luma_3 = luma[..., None]

    if profile == "wet_mud":
        # Rich dark damp earth & humic mud (preserves Quixel scanned micro-contrast without crushing to black)
        lin = luma_3 + (lin - luma_3) * 0.88
        lin = lin * np.array([1.08, 1.04, 0.96], dtype=np.float32)
    elif profile == "forest_floor":
        # Dark woodland soil/twigs/humus
        lin = luma_3 + (lin - luma_3) * 0.85
        lin = lin * np.array([0.96, 0.96, 0.90], dtype=np.float32)
    elif profile == "hedge_foliage":
        # Quixel European Boxwood / Ivy / Bilberry scans are already very dark in raw PBR;
        # keep lush deep forest yew/emerald tone without crushing to black (target LinLuma_P50 ~ 0.025-0.055).
        lin = luma_3 + (lin - luma_3) * 0.84
        lin = lin * np.array([1.22, 1.38, 1.24], dtype=np.float32)
    elif profile == "dead_shrub":
        # Dark damp weathered woody twigs & bramble bark
        lin = luma_3 + (lin - luma_3) * 0.86
        lin = lin * np.array([1.25, 1.18, 1.08], dtype=np.float32)
    elif profile == "root_bark":
        # Mossy damp ancient root & bark
        lin = luma_3 + (lin - luma_3) * 0.88
        lin = lin * np.array([1.04, 1.06, 0.98], dtype=np.float32)
    elif profile == "mossy_stone":
        # Weathered ancient overcast ruin stone
        lin = luma_3 + (lin - luma_3) * 0.84
        lin = lin * np.array([0.92, 0.94, 0.92], dtype=np.float32)

    out_lin = np.clip(lin, 0.0, 0.72)
    return lin_to_srgb(out_lin)


def save_rgb_png(arr01: np.ndarray, path: Path):
    u8 = np.clip(np.round(arr01 * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode="RGB").save(path, compress_level=6)


def save_rgba_png(arr01: np.ndarray, path: Path):
    u8 = np.clip(np.round(arr01 * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode="RGBA").save(path, compress_level=6)


def main():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assets = manifest["assets"]
    packed = {}
    disp_channels = {}

    profile_map = {
        "surf_wet_soil": "wet_mud",
        "surf_soil_mud": "wet_mud",
        "surf_creeping_fig": "hedge_foliage",
        "surf_forest_floor": "forest_floor",
        "plant_boxwood": "hedge_foliage",
        "plant_english_ivy": "hedge_foliage",
        "plant_broom_creeper": "hedge_foliage",
        "plant_dead_shrubs": "dead_shrub",
        "plant_bilberry": "hedge_foliage",
        "root_nordic_ledge": "root_bark",
        "stone_gate_pillar": "mossy_stone",
    }

    for role, info in assets.items():
        folder = Path(info["folder"])
        texs = info["textures"]
        group = info["group"]
        prof = profile_map[role]

        bc_p = find_tex(folder, texs, "BaseColor")
        n_p = find_tex(folder, texs, "Normal")
        ao_p = find_tex(folder, texs, "AO")
        r_p = find_tex(folder, texs, "Roughness")
        d_p = find_tex(folder, texs, "Displacement") or find_tex(folder, texs, "Bump")
        op_p = find_tex(folder, texs, "Opacity")
        tr_p = find_tex(folder, texs, "Translucency")

        if group == "surface":
            sz = 2048
            bc = calibrate_albedo(load_rgb(bc_p, sz), prof)
            nrm = load_rgb(n_p, sz)
            ao = load_gray(ao_p, sz, 1.0)
            rough = load_gray(r_p, sz, 0.78)
            disp = load_gray(d_p, sz, 0.5)
            if prof == "wet_mud":
                # Keep damp mud slightly darker and moderately glossier in valleys while preserving crisp grit contrast
                rough = np.clip(rough * 0.88, 0.24, 0.94)
            elif prof == "hedge_foliage":
                rough = np.clip(rough * 1.04 + 0.06, 0.55, 0.95)

            bc_out = OUT_ROOT / f"T_HM_{role}_BC.png"
            n_out = OUT_ROOT / f"T_HM_{role}_N.png"
            arh_out = OUT_ROOT / f"T_HM_{role}_ARH.png"
            save_rgb_png(bc, bc_out)
            save_rgb_png(nrm, n_out)
            save_rgb_png(np.stack([ao, rough, disp], axis=-1), arh_out)
            disp_channels[role] = disp
            lin_p50 = float(np.median(0.2126 * srgb_to_lin(bc)[..., 0] + 0.7152 * srgb_to_lin(bc)[..., 1] + 0.0722 * srgb_to_lin(bc)[..., 2]))
            packed[role] = {"group": group, "size": sz, "bc": str(bc_out), "n": str(n_out), "arh": str(arh_out), "lin_p50": round(lin_p50, 4)}
            print(f"[SURF] {role:20s} 2K BC/N/ARH | LinLuma_P50={lin_p50:.4f}")

        elif group == "foliage":
            # 1024px RGBA BO + N + ORT matching Plains-R6 anti-shimmer foliage standard
            sz = 1024
            bc = calibrate_albedo(load_rgb(bc_p, sz), prof)
            op = load_gray(op_p, sz, 1.0)
            nrm = load_rgb(n_p, sz)
            ao = load_gray(ao_p, sz, 1.0)
            rough = np.clip(load_gray(r_p, sz, 0.84) * 1.02 + 0.06, 0.62, 0.95)
            trans = load_gray(tr_p, sz, 0.25)

            # Preserve Quixel's native optical edge dilation in RGB (far cleaner than flat fill at mip boundaries!)
            mask = op > 0.35
            bc_bled = bc

            bo_out = OUT_ROOT / f"T_HM_{role}_BO.png"
            n_out = OUT_ROOT / f"T_HM_{role}_N.png"
            ort_out = OUT_ROOT / f"T_HM_{role}_ORT.png"
            save_rgba_png(np.concatenate([bc_bled, op[..., None]], axis=-1), bo_out)
            save_rgb_png(nrm, n_out)
            save_rgb_png(np.stack([ao, rough, trans], axis=-1), ort_out)
            lin_p50 = float(np.median((0.2126 * srgb_to_lin(bc)[..., 0] + 0.7152 * srgb_to_lin(bc)[..., 1] + 0.0722 * srgb_to_lin(bc)[..., 2])[mask])) if np.any(mask) else 0.0
            packed[role] = {"group": group, "size": sz, "bo": str(bo_out), "n": str(n_out), "ort": str(ort_out), "lin_p50": round(lin_p50, 4)}
            print(f"[FOLI] {role:20s} 1K BO/N/ORT | LinLuma_P50={lin_p50:.4f}")

        else:
            sz = 2048
            bc = calibrate_albedo(load_rgb(bc_p, sz), prof)
            nrm = load_rgb(n_p, sz)
            ao = load_gray(ao_p, sz, 1.0)
            rough = np.clip(load_gray(r_p, sz, 0.82), 0.35, 0.96)
            metal = np.zeros_like(ao)

            bc_out = OUT_ROOT / f"T_HM_{role}_BC.png"
            n_out = OUT_ROOT / f"T_HM_{role}_N.png"
            orm_out = OUT_ROOT / f"T_HM_{role}_ORM.png"
            save_rgb_png(bc, bc_out)
            save_rgb_png(nrm, n_out)
            save_rgb_png(np.stack([ao, rough, metal], axis=-1), orm_out)
            lin_p50 = float(np.median(0.2126 * srgb_to_lin(bc)[..., 0] + 0.7152 * srgb_to_lin(bc)[..., 1] + 0.0722 * srgb_to_lin(bc)[..., 2]))
            packed[role] = {"group": group, "size": sz, "bc": str(bc_out), "n": str(n_out), "orm": str(orm_out), "lin_p50": round(lin_p50, 4)}
            print(f"[PROP] {role:20s} 2K BC/N/ORM | LinLuma_P50={lin_p50:.4f}")

    # Pack unified 2K 4-ch Hedge Core Displacement Atlas (R=WetSoil, G=SoilMud, B=CreepingFig, A=ForestFloor)
    disp_atlas = np.stack([
        disp_channels["surf_wet_soil"],
        disp_channels["surf_soil_mud"],
        disp_channels["surf_creeping_fig"],
        disp_channels["surf_forest_floor"],
    ], axis=-1)
    disp_atlas_path = OUT_ROOT / "T_HM_HedgeCore_DispAtlas.png"
    save_rgba_png(disp_atlas, disp_atlas_path)
    packed["hedge_core_disp_atlas"] = str(disp_atlas_path)

    out_manifest = SRC_ROOT / "prepared-textures-manifest.json"
    out_manifest.write_text(json.dumps(packed, indent=2), encoding="utf-8")
    print(f"[DONE] Calibrated & packed textures -> {out_manifest}")


if __name__ == "__main__":
    main()
