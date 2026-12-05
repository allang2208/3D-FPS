"""Pack 18 Fab Quixel Megascans 3D asset PBR textures into clean UE5 ORM / BO / ORT PNGs
and compute per-asset average BaseColor RGB stats for secondary realistic tone calibration.

Output:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R3_MagnetCaveStudy/PackedTextures/
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R3_MagnetCaveStudy/packed-textures-manifest.json
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R3_MagnetCaveStudy")
FAB_ROOT = SRC_ROOT / "Fab"
PACK_ROOT = SRC_ROOT / "PackedTextures"
PACK_ROOT.mkdir(parents=True, exist_ok=True)


def find_map(tex_paths, tokens):
    for tok in tokens:
        tlo = tok.lower()
        for p in tex_paths:
            name = p.name.lower()
            if "billboard" in name:
                continue
            if name.endswith(tlo):
                return p
    return None


def load_gray(path, size, default_val=255):
    if path and path.exists():
        im = Image.open(path).convert("L")
        if im.size != size:
            im = im.resize(size, Image.Resampling.BILINEAR)
        return np.asarray(im, dtype=np.uint8)
    return np.full((size[1], size[0]), default_val, dtype=np.uint8)


def pick_fbx_files(role_dir: Path, entry: dict):
    meshes = [role_dir / m for m in entry["meshes"]]
    if len(meshes) == 1:
        return [meshes[0]]
    # Multi-variant foliage (English Ivy / Mile-a-Minute Vine): pick 4 distinct LOD0 variants
    lod0 = [m for m in meshes if "_lod0.fbx" in m.name.lower()]
    if not lod0:
        lod0 = meshes
    # Spread selection across variants (e.g., Ivy/VarA, VarC, VarE, VarG)
    if len(lod0) <= 4:
        return lod0
    idxs = [0, len(lod0) // 3, (2 * len(lod0)) // 3, len(lod0) - 1]
    seen = []
    for i in idxs:
        if lod0[i] not in seen:
            seen.append(lod0[i])
    return seen


def main():
    manifest = json.loads((SRC_ROOT / "fab-3d-manifest.json").read_text(encoding="utf-8"))
    out_entries = []

    for entry in manifest["assets"]:
        role = entry["role"]
        group = entry["group"]
        role_dir = FAB_ROOT / role
        tex_paths = [role_dir / t for t in entry["textures"]]

        bc_p = find_map(tex_paths, ("_BaseColor.jpg", "_BaseColor.png", "_Albedo.jpg", "_Albedo.png", "_Diffuse.jpg"))
        n_p = find_map(tex_paths, ("_Normal.jpg", "_Normal.png"))
        ao_p = find_map(tex_paths, ("_AO.jpg", "_AO.png"))
        rgh_p = find_map(tex_paths, ("_Roughness.jpg", "_Roughness.png"))
        met_p = find_map(tex_paths, ("_Metalness.jpg", "_Metalness.png"))
        opa_p = find_map(tex_paths, ("_Opacity.jpg", "_Opacity.png"))
        trn_p = find_map(tex_paths, ("_Translucency.jpg", "_Translucency.png"))

        if not (bc_p and n_p):
            raise RuntimeError(f"Missing BaseColor or Normal for {role}: bc={bc_p}, n={n_p}")

        role_pack = PACK_ROOT / role
        role_pack.mkdir(parents=True, exist_ok=True)

        bc_img = Image.open(bc_p).convert("RGB")
        # Measure average RGB of raw BaseColor (in sRGB 0..1) for tone calibration
        arr_bc = np.asarray(bc_img, dtype=np.float32) / 255.0
        if opa_p and opa_p.exists():
            opa_mask = np.asarray(Image.open(opa_p).convert("L").resize(bc_img.size, Image.Resampling.BILINEAR), dtype=np.float32) > 128
            mean_rgb = arr_bc[opa_mask].mean(axis=0).tolist() if opa_mask.any() else arr_bc.mean(axis=(0, 1)).tolist()
        else:
            mean_rgb = arr_bc.mean(axis=(0, 1)).tolist()

        # Cap packed mask resolution cleanly for VRAM budget (1024 for ORM/ORT, keep 2K for BaseColor/Normal on hero cliffs)
        is_masked = opa_p is not None and opa_p.exists()
        mask_size = (1024, 1024)
        fbx_list = [str(p) for p in pick_fbx_files(role_dir, entry)]

        rec = {
            "role": role,
            "group": group,
            "title": entry["title"],
            "uid": entry["uid"],
            "is_masked_foliage": is_masked,
            "raw_mean_srgb": [round(float(x), 3) for x in mean_rgb],
            "fbx_files": fbx_list,
            "normal": str(n_p),
        }

        if is_masked:
            # Pack BO (RGB=BaseColor, A=Opacity) at 2K or native, and ORT (R=AO, G=Roughness, B=Translucency) at 1K
            bo_size = (min(2048, bc_img.size[0]), min(2048, bc_img.size[1]))
            bc_res = bc_img.resize(bo_size, Image.Resampling.LANCZOS) if bc_img.size != bo_size else bc_img
            opa_arr = load_gray(opa_p, bo_size, 255)
            bo_rgba = np.dstack([np.asarray(bc_res, dtype=np.uint8), opa_arr])
            bo_out = role_pack / f"T_CAV_R3_{role}_BO.png"
            Image.fromarray(bo_rgba, mode="RGBA").save(bo_out, optimize=False)

            ao_arr = load_gray(ao_p, mask_size, 235)
            rgh_arr = load_gray(rgh_p, mask_size, 155)
            trn_arr = load_gray(trn_p, mask_size, 128)
            ort_rgb = np.dstack([ao_arr, rgh_arr, trn_arr])
            ort_out = role_pack / f"T_CAV_R3_{role}_ORT.png"
            Image.fromarray(ort_rgb, mode="RGB").save(ort_out, optimize=False)

            rec["bo"] = str(bo_out)
            rec["ort"] = str(ort_out)
        else:
            # Pack ORM (R=AO, G=Roughness, B=Metalness) at 1K
            ao_arr = load_gray(ao_p, mask_size, 240)
            rgh_arr = load_gray(rgh_p, mask_size, 195)
            met_arr = load_gray(met_p, mask_size, 0)
            orm_rgb = np.dstack([ao_arr, rgh_arr, met_arr])
            orm_out = role_pack / f"T_CAV_R3_{role}_ORM.png"
            Image.fromarray(orm_rgb, mode="RGB").save(orm_out, optimize=False)

            rec["basecolor"] = str(bc_p)
            rec["orm"] = str(orm_out)

        out_entries.append(rec)
        print(
            f"PACKED {role:24s} | masked={str(is_masked):5s} | fbx={len(fbx_list)} | "
            f"mean_sRGB=({mean_rgb[0]:.2f},{mean_rgb[1]:.2f},{mean_rgb[2]:.2f})"
        )

    out_path = SRC_ROOT / "packed-textures-manifest.json"
    out_path.write_text(json.dumps({"batch": "QuarryCavern-R3", "assets": out_entries}, indent=2), encoding="utf-8")
    print(f"\nPACK_COMPLETE: {len(out_entries)} assets -> {out_path}")


if __name__ == "__main__":
    main()
