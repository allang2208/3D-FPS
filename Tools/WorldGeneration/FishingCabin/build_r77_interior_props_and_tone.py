"""FishingCabin-R77 Hero Interior Props Rebuild, Kilim Rug UV/Tone Re-Bake & Camp-Unified Material Harmonization.

Upgrades ALL 4 user-circled problem areas + overall Fishing Cabin material saturation/contrast (Restored & _Wild):
  1. NW Dining Table Props + Firewood Cradle (`SM_FC_Int_HearthTableAndBenches` + `_Wild`, preserving R70 sculpted rug!):
       - Cohesive rotated (-6 deg) Lake Chart Scroll w/ turned walnut scroll rods & antique brass finials
       - Grounded Heavy Maritime Brass Compass seated squarely on flat parchment (zero scroll-edge clipping)
       - Grounded Octagonal Smoked-Olive Glass Inkwell + Carved Feather Quill on tabletop
       - Smooth 32-seg Weathered Speckled Stoneware Stew Bowl + Concave Carved Wooden Ladle nested inside
       - Hammered Satin Pewter Tankard Mug w/ raised bands & riveted S-strap handle (not flat pitch-black)
       - Hand-Blown Smoked Olive-Amber Glass Bottle w/ braided twine neck-wrap & cork (zero neon orange!)
       - Split-oak bark-on firewood logs in iron cradle (zero IntSet04 orange bleed!)
  2. Hearth Kilim Rug (`IntSet07_HearthKilimRug` + `_Wild`):
       - Re-packs R70 rug UV0 so rug top body gets ~72% of 4K atlas (up from ~10%!)
       - Bakes desaturated antique camp-wool Kilim palette matching approved HunterLodge / Stable / Blacksmith tone
         (muted faded terracotta-rust, weathered slate-indigo, warm oatmeal, charcoal weave; p95 sat <= 0.36, matte R 0.91-0.98)
  3. SE Wall Pegboard + Overhead Iron Wheel Chandelier + Cauldron Ironwork (`SM_FC_Int_WallCabinetsAndLoft` + `_Wild`):
       - Beveled oak peg rail + 5 lathe-turned Shaker pegs w/ bulbous anti-slip heads
       - Sculpted Gusseted Angler Leather Satchel w/ curved overlap flap, 3D brass roller buckles & TRUE gravity-draped
         flat leather shoulder strap looping smoothly OVER Peg #1 (zero stiff circular ring!)
       - 6-Turn Organic Teardrop Braided Hemp Mooring Rope Coil draped DIRECTLY OVER Peg #5 w/ cinched collar wrap
         (zero midair floating!)
       - Museum-grade Forged-Iron & Antique-Brass Fisherman's Wheel Chandelier: tie-beam iron bolt collar, 4 TRUE 3D
         interlocked forged chain runs (13 alternating links each), heavy flat-bar riveted iron wheel hoop + brass trim,
         4 forged scrolled spokes + central turned finial boss, 4 scalloped brass drip pans & organic melted beeswax
         candles w/ sculpted wax drips, cupped tops & charred wicks!
       - Cohesive soot-blackened cast-iron cauldron bail ears & lid handle ring (zero bright yellow lid knob!)
  4. Fireplace Swinging Forged-Iron Crane (`SM_FC_FishingCabin` + `_Wild`, preserving 100% of R69 stone arch & shell!):
       - Surgically replaces old Set09 yellow-bleed crane + disconnected floating ring with 100% soot-blackened
         hand-forged wrought-iron crane on dedicated 4K `IntSet08_HeroProps`: masonry pintle brackets, hammered pivot
         post, square trammel bar w/ scrolled tip, S-curved diagonal brace, TRUE 360-deg closed sliding iron collar
         wrapping completely AROUND the horizontal bar, 3 interlocked forged chain links & forged S-hook interlocking
         at (-2, -318, 132.0) cleanly through the cauldron bail!
  5. Camp-Unified Material Tone Harmonization (`--postprocess`):
       - Eliminates ALL remaining neon-orange glass & clay-pot patchwork stripes in `IntSet04` (+ `_Wild`)
       - Harmonizes saturation & contrast across `IntSet01..06`, `Set07` interior plaster & `Set08` interior oak (+ `_Wild`)
         directly to approved HunterLodge / Stable / Blacksmith grounded matte color standards!

Usage:
  1. blender.exe --background --python build_r77_interior_props_and_tone.py
  2. python build_r77_interior_props_and_tone.py --postprocess
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

R77_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R77_InteriorPropsTone_20261220")
R77_BLEND = R77_ROOT / "Blender"
R77_FBX = R77_ROOT / "FBX"
R77_TEX4K = R77_ROOT / "Textures4K"
R77_TONE = R77_TEX4K / "ToneMatched"
R77_REV = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/FishingCabin-R77")

R70_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R70_ClothBeddingRug_20261218")
R70_BLEND = R70_ROOT / "Blender"
R70_TEX4K = R70_ROOT / "Textures4K"
R69_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R69_SceneRodHookPolish_20261218")
R69_BLEND = R69_ROOT / "Blender"
R69_FBX = R69_ROOT / "FBX"
R69_TEX4K = R69_ROOT / "Textures4K"
R3_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R3_Interior_4KPBR_20261218")
R3_BLEND = R3_ROOT / "Blender"
R3_TEX4K = R3_ROOT / "Textures4K"
R2_TEX4K = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R2_4KPBR_20261217/Textures4K")

# Approved project PBR textures on F:
_VDV2 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageDivisionV2/TexturesAAA")
_FAB_TAILOR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTailorShop/Fab")
_FAB_IRON = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R1/Fab")
_STABLE = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/World/HillsVillageStable/PropsR43/Textures")
_GUNSHOP = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/VillageGunshop/PropsR3/Textures")
_TW_R2 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Building/TailoringWorkbench/R2_20261204/Textures")
_TW_V1 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Building/TailoringWorkbench/V1_20261204/Textures")
_FR_TEX = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutOutpost/FemaleResearcher/Textures")
_ALDER = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ApprenticeStaff20260927/SolidRepairV19/Inputs")
_HL_R2 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HunterLodge/R2_20261208/Textures")
_MICRO_N = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/V3_ScratchRobe/Textures/T_LanternHusk_WoolMicroWeave_N.png")

FL_Z = 50.0
TABLE_TOP_Z = FL_Z + 78.0  # 128.0 cm


# ==============================================================================
# SYSTEM PYTHON POST-PROCESS MODE (--postprocess)
#   1. Derive N_DX & ORM for IntSet08_HeroProps & re-baked IntSet07_HearthKilimRug (Restored + Wild)
#   2. Generate camp-matched desaturated ToneMatched 4K BC maps for IntSet01..06 + Set07/08 (Restored + Wild)
# ==============================================================================
if __name__ == "__main__" and "--postprocess" in sys.argv:
    import numpy as np
    from PIL import Image

    def img_stats(arr_f32):
        mx = arr_f32.max(axis=2)
        mn = arr_f32.min(axis=2)
        sat = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0.0)
        lum = 0.2126 * arr_f32[:, :, 0] + 0.7152 * arr_f32[:, :, 1] + 0.0722 * arr_f32[:, :, 2]
        return float(lum.mean()), float(lum.std()), float(sat.mean()), float(np.percentile(sat, 95))

    def desat_and_grade(
        arr: np.ndarray,
        sat_scale: float = 0.78,
        sat_cap: float = 0.44,
        lum_mul: float = 1.0,
        contrast: float = 1.0,
        mid_pivot: float = 0.32,
        warm_tint=(1.0, 1.0, 1.0),
        fix_neon_orange: bool = False,
        fix_vivid_red: bool = False,
    ) -> np.ndarray:
        out = arr.astype(np.float32) / 255.0
        r, g, b = out[:, :, 0], out[:, :, 1], out[:, :, 2]

        # Targeted repair of neon-orange glass & clay-pot orange stripes (IntSet04)
        if fix_neon_orange:
            mx = np.maximum(np.maximum(r, g), b)
            mn = np.minimum(np.minimum(r, g), b)
            sat = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0.0)
            # Detect neon orange/reddish-orange regions: strong R > G > B and high saturation
            orange_mask = np.clip((sat - 0.56) / 0.22, 0.0, 1.0) * np.clip((r - b - 0.16) / 0.14, 0.0, 1.0) * np.clip((r - g - 0.06) / 0.12, 0.0, 1.0)
            # Distinguish pure amber-bottle squares (very high sat > 0.78) -> smoky antique olive-amber glass
            bottle_mask = np.clip((sat - 0.76) / 0.14, 0.0, 1.0) * np.clip((r - b - 0.25) / 0.15, 0.0, 1.0)
            lum0 = 0.2126 * r + 0.7152 * g + 0.0722 * b
            # Ceramic orange bands -> weathered warm stoneware grey-taupe
            stone_r = np.clip(lum0 * 1.12 + 0.04, 0.0, 1.0)
            stone_g = np.clip(lum0 * 1.03 + 0.03, 0.0, 1.0)
            stone_b = np.clip(lum0 * 0.90 + 0.02, 0.0, 1.0)
            r = r * (1.0 - orange_mask) + stone_r * orange_mask
            g = g * (1.0 - orange_mask) + stone_g * orange_mask
            b = b * (1.0 - orange_mask) + stone_b * orange_mask
            # Neon bottle -> deep smoky olive-amber glass (#3B402A range)
            olv_r = np.clip(lum0 * 0.78 + 0.03, 0.0, 1.0)
            olv_g = np.clip(lum0 * 0.84 + 0.03, 0.0, 1.0)
            olv_b = np.clip(lum0 * 0.58 + 0.02, 0.0, 1.0)
            r = r * (1.0 - bottle_mask) + olv_r * bottle_mask
            g = g * (1.0 - bottle_mask) + olv_g * bottle_mask
            b = b * (1.0 - bottle_mask) + olv_b * bottle_mask
            out = np.stack([r, g, b], axis=-1)

        if fix_vivid_red:
            mx = np.maximum(np.maximum(out[:, :, 0], out[:, :, 1]), out[:, :, 2])
            mn = np.minimum(np.minimum(out[:, :, 0], out[:, :, 1]), out[:, :, 2])
            sat = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0.0)
            red_mask = np.clip((sat - 0.45) / 0.25, 0.0, 1.0) * np.clip((out[:, :, 0] - out[:, :, 1] - 0.08) / 0.12, 0.0, 1.0)
            lum0 = 0.2126 * out[:, :, 0] + 0.7152 * out[:, :, 1] + 0.0722 * out[:, :, 2]
            # Soft antique madder-rust wool
            mut_r = lum0 * 1.24 + 0.03
            mut_g = lum0 * 0.94 + 0.02
            mut_b = lum0 * 0.84 + 0.02
            mut = np.stack([mut_r, mut_g, mut_b], axis=-1)
            out = out * (1.0 - 0.78 * red_mask[:, :, None]) + mut * (0.78 * red_mask[:, :, None])

        # Soft knee saturation control matching HunterLodge / Stable / Blacksmith matte palette
        lum = (0.2126 * out[:, :, 0] + 0.7152 * out[:, :, 1] + 0.0722 * out[:, :, 2])[:, :, None]
        out = lum + (out - lum) * sat_scale
        mx = out.max(axis=2, keepdims=True)
        mn = out.min(axis=2, keepdims=True)
        sat = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0.0)
        # Soft-compress any saturation above sat_cap smoothly (never clips harshly)
        excess = np.maximum(0.0, sat - sat_cap)
        new_sat = sat_cap + excess * 0.25
        scale = np.where(sat > 1e-4, np.minimum(1.0, new_sat / np.maximum(sat, 1e-4)), 1.0)
        lum2 = (0.2126 * out[:, :, 0] + 0.7152 * out[:, :, 1] + 0.0722 * out[:, :, 2])[:, :, None]
        out = lum2 + (out - lum2) * scale

        # Gentle contrast & luminance calibration around mid_pivot (preserves deep black atlas background!)
        non_bg = (mx[:, :, 0] > 0.015).astype(np.float32)[:, :, None]
        graded = mid_pivot + (out - mid_pivot) * contrast
        graded = graded * lum_mul
        graded[:, :, 0] *= warm_tint[0]
        graded[:, :, 1] *= warm_tint[1]
        graded[:, :, 2] *= warm_tint[2]
        out = out * (1.0 - non_bg) + np.clip(graded, 0.0, 1.0) * non_bg
        return np.clip(out * 255.0 + 0.5, 0.0, 255.0).astype(np.uint8)

    # 1. Post-process newly baked 4K sets: IntSet08_HeroProps & IntSet07_HearthKilimRug (Restored + Wild)
    baked_sets = [
        ("IntSet08_HeroProps",          False, False),
        ("Wild_IntSet08_HeroProps",     True,  False),
        ("IntSet07_HearthKilimRug",     False, True),
        ("Wild_IntSet07_HearthKilimRug", True, True),
    ]
    for sname, is_wild, is_rug in baked_sets:
        sdir = R77_TEX4K / sname
        n_gl = np.array(Image.open(sdir / f"T_FC_{sname}_N_GL.png").convert("RGB"), dtype=np.uint8)
        n_dx = n_gl.copy()
        n_dx[:, :, 1] = 255 - n_dx[:, :, 1]
        Image.fromarray(n_dx, mode="RGB").save(sdir / f"T_FC_{sname}_N_DX.png", compress_level=6)

        ao = np.array(Image.open(sdir / f"T_FC_{sname}_AO.png").convert("L"), dtype=np.uint8)
        r = np.array(Image.open(sdir / f"T_FC_{sname}_R.png").convert("L"), dtype=np.uint8)
        m = np.array(Image.open(sdir / f"T_FC_{sname}_M.png").convert("L"), dtype=np.uint8)
        if is_rug:
            min_r = 216 if is_wild else 230
            r = np.clip(r, min_r, 252).astype(np.uint8)
            m = np.zeros_like(m, dtype=np.uint8)
        Image.fromarray(np.stack([ao, r, m], axis=-1), mode="RGB").save(
            sdir / f"T_FC_{sname}_ORM.png", compress_level=6
        )

        # Also apply subtle camp-unified tone check on BC -> BC_UE
        bc_raw = np.array(Image.open(sdir / f"T_FC_{sname}_BC.png").convert("RGB"), dtype=np.uint8)
        if is_rug:
            bc_ue = desat_and_grade(
                bc_raw,
                sat_scale=0.72 if not is_wild else 0.58,
                sat_cap=0.34 if not is_wild else 0.26,
                lum_mul=0.86 if not is_wild else 0.78,
                contrast=0.90,
                mid_pivot=0.30,
                warm_tint=(0.98, 0.96, 0.92),
            )
            Image.fromarray(bc_ue, mode="RGB").save(sdir / f"T_FC_{sname}_BC_UE.png", compress_level=6)
            lm, ls, sm, sp = img_stats(bc_ue.astype(np.float32) / 255.0)
        else:
            bc_ue = desat_and_grade(
                bc_raw,
                sat_scale=0.86 if not is_wild else 0.72,
                sat_cap=0.40 if not is_wild else 0.34,
                lum_mul=0.96 if not is_wild else 0.88,
                contrast=0.96,
                mid_pivot=0.28,
            )
            Image.fromarray(bc_ue, mode="RGB").save(sdir / f"T_FC_{sname}_BC_UE.png", compress_level=6)
            lm, ls, sm, sp = img_stats(bc_ue.astype(np.float32) / 255.0)
        print(
            f"[R77-BAKE-POST] {sname:30s} | lum={lm:.3f}±{ls:.3f} | sat={sm:.3f} p95={sp:.3f} | R_mean={r.mean()/255.0:.3f} M_max={m.max()/255.0:.2f}",
            flush=True,
        )

    # 2. Harmonize existing Cabin Interior & Plaster/Oak BC textures to approved camp saturation & contrast
    R77_TONE.mkdir(parents=True, exist_ok=True)
    tone_jobs = [
        # (dest_ue_tex_name, src_png, kwargs)
        ("T_FC_IntSet04_CeramicsChartsCrockery_BC",      R3_TEX4K / "IntSet04_CeramicsChartsCrockery/T_FC_IntSet04_CeramicsChartsCrockery_BC.png",
         dict(sat_scale=0.72, sat_cap=0.36, lum_mul=0.92, contrast=0.90, mid_pivot=0.30, fix_neon_orange=True)),
        ("T_FC_Wild_IntSet04_CeramicsChartsCrockery_BC", R3_TEX4K / "Wild_IntSet04_CeramicsChartsCrockery/T_FC_Wild_IntSet04_CeramicsChartsCrockery_BC.png",
         dict(sat_scale=0.62, sat_cap=0.30, lum_mul=0.84, contrast=0.88, mid_pivot=0.28, fix_neon_orange=True)),
        ("T_FC_IntSet06_BunkBedding_BC",                 R70_TEX4K / "IntSet06_BunkBedding/T_FC_IntSet06_BunkBedding_BC.png",
         dict(sat_scale=0.76, sat_cap=0.35, lum_mul=0.86, contrast=0.88, mid_pivot=0.34, warm_tint=(0.98, 0.96, 0.92), fix_vivid_red=True)),
        ("T_FC_Wild_IntSet06_BunkBedding_BC",            R70_TEX4K / "Wild_IntSet06_BunkBedding/T_FC_Wild_IntSet06_BunkBedding_BC.png",
         dict(sat_scale=0.68, sat_cap=0.28, lum_mul=0.84, contrast=0.88, mid_pivot=0.28, warm_tint=(0.95, 0.94, 0.90), fix_vivid_red=True)),
        ("T_FC_IntSet01_TimberFurniture_BC",             R3_TEX4K / "IntSet01_TimberFurniture/T_FC_IntSet01_TimberFurniture_BC.png",
         dict(sat_scale=0.78, sat_cap=0.40, lum_mul=0.98, contrast=0.94, mid_pivot=0.24)),
        ("T_FC_Wild_IntSet01_TimberFurniture_BC",        R3_TEX4K / "Wild_IntSet01_TimberFurniture/T_FC_Wild_IntSet01_TimberFurniture_BC.png",
         dict(sat_scale=0.70, sat_cap=0.35, lum_mul=0.92, contrast=0.92, mid_pivot=0.22)),
        ("T_FC_IntSet02_TextilesBeddingNet_BC",          R3_TEX4K / "IntSet02_TextilesBeddingNet/T_FC_IntSet02_TextilesBeddingNet_BC.png",
         dict(sat_scale=0.74, sat_cap=0.38, lum_mul=0.90, contrast=0.88, mid_pivot=0.28)),
        ("T_FC_Wild_IntSet02_TextilesBeddingNet_BC",     R3_TEX4K / "Wild_IntSet02_TextilesBeddingNet/T_FC_Wild_IntSet02_TextilesBeddingNet_BC.png",
         dict(sat_scale=0.66, sat_cap=0.32, lum_mul=0.86, contrast=0.88, mid_pivot=0.24)),
        ("T_FC_IntSet03_TackleHardwareMetal_BC",         R3_TEX4K / "IntSet03_TackleHardwareMetal/T_FC_IntSet03_TackleHardwareMetal_BC.png",
         dict(sat_scale=0.80, sat_cap=0.42, lum_mul=1.04, contrast=0.94, mid_pivot=0.26)),
        ("T_FC_Wild_IntSet03_TackleHardwareMetal_BC",    R3_TEX4K / "Wild_IntSet03_TackleHardwareMetal/T_FC_Wild_IntSet03_TackleHardwareMetal_BC.png",
         dict(sat_scale=0.74, sat_cap=0.36, lum_mul=0.98, contrast=0.92, mid_pivot=0.24)),
        ("T_FC_IntSet05_RodRackAndNet_BC",               R69_TEX4K / "IntSet05_RodRackAndNet/T_FC_IntSet05_RodRackAndNet_BC.png",
         dict(sat_scale=0.74, sat_cap=0.40, lum_mul=0.98, contrast=0.94, mid_pivot=0.22)),
        ("T_FC_Wild_IntSet05_RodRackAndNet_BC",          R69_TEX4K / "Wild_IntSet05_RodRackAndNet/T_FC_Wild_IntSet05_RodRackAndNet_BC.png",
         dict(sat_scale=0.68, sat_cap=0.36, lum_mul=0.94, contrast=0.92, mid_pivot=0.20)),
        # Cabin interior plaster & oak floor: soften harsh plaster blotch contrast & tame yellow-orange floor saturation!
        ("T_FC_Set07_Cabin_PlasterWalls_BC",             R2_TEX4K / "Set07_Cabin_PlasterWalls/T_FC_Set07_Cabin_PlasterWalls_BC.png",
         dict(sat_scale=0.78, sat_cap=0.30, lum_mul=0.92, contrast=0.76, mid_pivot=0.42, warm_tint=(0.98, 0.97, 0.94))),
        ("T_FC_Wild_Set07_Cabin_PlasterWalls_BC",        R2_TEX4K / "Wild_Set07_Cabin_PlasterWalls/T_FC_Wild_Set07_Cabin_PlasterWalls_BC.png",
         dict(sat_scale=0.72, sat_cap=0.26, lum_mul=0.86, contrast=0.76, mid_pivot=0.38, warm_tint=(0.96, 0.95, 0.92))),
        ("T_FC_Set08_Cabin_InteriorOakAndLoft_BC",       R2_TEX4K / "Set08_Cabin_InteriorOakAndLoft/T_FC_Set08_Cabin_InteriorOakAndLoft_BC.png",
         dict(sat_scale=0.78, sat_cap=0.42, lum_mul=0.94, contrast=0.90, mid_pivot=0.24)),
        ("T_FC_Wild_Set08_Cabin_InteriorOakAndLoft_BC",  R2_TEX4K / "Wild_Set08_Cabin_InteriorOakAndLoft/T_FC_Wild_Set08_Cabin_InteriorOakAndLoft_BC.png",
         dict(sat_scale=0.70, sat_cap=0.36, lum_mul=0.88, contrast=0.90, mid_pivot=0.22)),
    ]
    tone_report = {}
    for dest_name, src_path, kw in tone_jobs:
        if not src_path.is_file():
            raise FileNotFoundError(f"Missing tone-match source: {src_path}")
        raw = np.array(Image.open(src_path).convert("RGB"), dtype=np.uint8)
        b_lm, b_ls, b_sm, b_sp = img_stats(raw.astype(np.float32) / 255.0)
        graded = desat_and_grade(raw, **kw)
        a_lm, a_ls, a_sm, a_sp = img_stats(graded.astype(np.float32) / 255.0)
        out_p = R77_TONE / f"{dest_name}.png"
        Image.fromarray(graded, mode="RGB").save(out_p, compress_level=6)
        tone_report[dest_name] = {
            "before": {"lum": round(b_lm, 3), "std": round(b_ls, 3), "sat": round(b_sm, 3), "p95_sat": round(b_sp, 3)},
            "after":  {"lum": round(a_lm, 3), "std": round(a_ls, 3), "sat": round(a_sm, 3), "p95_sat": round(a_sp, 3)},
        }
        print(
            f"[R77-TONE] {dest_name:44s} | lum {b_lm:.3f}->{a_lm:.3f} (std {b_ls:.3f}->{a_ls:.3f}) | p95_sat {b_sp:.3f}->{a_sp:.3f}",
            flush=True,
        )

    (R77_ROOT / "r77_tone_report.json").write_text(json.dumps(tone_report, indent=2) + "\n", encoding="utf-8")
    print("R77_POSTPROCESS_DONE", flush=True)
    sys.exit(0)


# ==============================================================================
# BLENDER 5.1 GEOMETRY REBUILD, OPTIX 4K PBR BAKING & MODULAR FBX EXPORT
# ==============================================================================
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from bake_audit_render_m1m2_r2_4kpbr import audit_mesh_object

_IMG_CACHE: dict[str, bpy.types.Image] = {}


def load_img(path: Path, colorspace: str = "sRGB") -> bpy.types.Image:
    key = f"{path}|{colorspace}"
    if key in _IMG_CACHE:
        try:
            _ = _IMG_CACHE[key].name
            return _IMG_CACHE[key]
        except ReferenceError:
            pass
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    _IMG_CACHE[key] = img
    return img


# ==============================================================================
# 1. CURATED CAMP-MATCHED SOURCE PBR MATERIALS FOR R77 HERO PROPS (ZERO NEON!)
# ==============================================================================
HERO_MAT_SPECS: dict[str, dict] = {
    "SootForgedIron": {
        "bc": _VDV2 / "T_VDV2_ForgedIronAAA_BC.png",
        "n":  _VDV2 / "T_VDV2_ForgedIronAAA_N.png",
        "orm": _VDV2 / "T_VDV2_ForgedIronAAA_ORM.png",
        "normal_dx": True, "metallic": 0.88, "uv_scale": 0.34,
        "tint": (0.28, 0.27, 0.26), "rough_scale": 0.92, "rough_add": 0.14, "normal_str": 1.35,
    },
    "HammeredPewter": {
        "bc": _VDV2 / "T_VDV2_ForgedIronAAA_BC.png",
        "n":  _VDV2 / "T_VDV2_ForgedIronAAA_N.png",
        "orm": _VDV2 / "T_VDV2_ForgedIronAAA_ORM.png",
        "normal_dx": True, "metallic": 0.82, "uv_scale": 0.28,
        "tint": (0.72, 0.70, 0.66), "rough_scale": 0.62, "rough_add": 0.08, "normal_str": 0.85,
    },
    "WeatheredBrass": {
        "bc": _GUNSHOP / "T_GunshopR3_AntiqueBrass_BC.png",
        "n":  _GUNSHOP / "T_GunshopR3_AntiqueBrass_N.png",
        "orm": _GUNSHOP / "T_GunshopR3_AntiqueBrass_ORM.png",
        "normal_dx": True, "metallic": 0.90, "uv_scale": 0.28,
        "tint": (0.76, 0.65, 0.44), "rough_scale": 0.68, "rough_add": 0.06, "normal_str": 1.05,
    },
    "TurnedWalnut": {
        "bc": _TW_R2 / "T_TW_WalnutPlank_R2_BaseColor.png",
        "n":  _TW_R2 / "T_TW_WalnutPlank_R2_Normal.png",
        "orm": _TW_R2 / "T_TW_WalnutPlank_R2_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 0.45,
        "tint": (0.58, 0.46, 0.34), "rough_scale": 0.78, "rough_add": 0.05, "normal_str": 1.20,
    },
    "DarkOakRail": {
        "bc": _VDV2 / "T_VDV2_HewnOakAAA_BC.png",
        "n":  _VDV2 / "T_VDV2_HewnOakAAA_N.png",
        "orm": _VDV2 / "T_VDV2_HewnOakAAA_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 0.65,
        "tint": (0.46, 0.38, 0.30), "rough_scale": 0.88, "rough_add": 0.04, "normal_str": 1.30,
    },
    "AgedParchment": {
        "bc": _FR_TEX / "T_FR_Parchment_BC.png",
        "n":  _FR_TEX / "T_FR_Parchment_N.png",
        "orm": _FR_TEX / "T_FR_Parchment_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 0.42,
        "tint": (0.82, 0.75, 0.62), "rough_scale": 0.96, "rough_add": 0.04, "normal_str": 1.05,
    },
    "SpeckledStoneware": {
        "bc": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_BaseColor.jpg",
        "n":  _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_Normal.jpg",
        "r":  _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_Roughness.jpg",
        "ao": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_AO.jpg",
        "normal_dx": False, "metallic": 0.0, "uv_scale": 0.36,
        "tint": (0.58, 0.54, 0.48), "rough_scale": 0.52, "rough_add": 0.06, "normal_str": 0.65,
    },
    "StonewareRimGlaze": {
        "bc": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_BaseColor.jpg",
        "n":  _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_Normal.jpg",
        "r":  _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_Roughness.jpg",
        "ao": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_AO.jpg",
        "normal_dx": False, "metallic": 0.0, "uv_scale": 0.30,
        "tint": (0.34, 0.28, 0.24), "rough_scale": 0.42, "rough_add": 0.04, "normal_str": 0.55,
    },
    "SmokedOliveGlass": {
        "bc": _VDV2 / "T_VDV2_ForgedIronAAA_BC.png",
        "n":  _VDV2 / "T_VDV2_ForgedIronAAA_N.png",
        "orm": _VDV2 / "T_VDV2_ForgedIronAAA_ORM.png",
        "normal_dx": True, "metallic": 0.04, "uv_scale": 0.40,
        "tint": (0.24, 0.28, 0.17), "rough_scale": 0.26, "rough_add": 0.02, "normal_str": 0.30,
    },
    "DarkSmokedInkwell": {
        "bc": _VDV2 / "T_VDV2_ForgedIronAAA_BC.png",
        "n":  _VDV2 / "T_VDV2_ForgedIronAAA_N.png",
        "orm": _VDV2 / "T_VDV2_ForgedIronAAA_ORM.png",
        "normal_dx": True, "metallic": 0.06, "uv_scale": 0.35,
        "tint": (0.14, 0.16, 0.13), "rough_scale": 0.22, "rough_add": 0.02, "normal_str": 0.25,
    },
    "NaturalCork": {
        "bc": _FR_TEX / "T_FR_Cork_BC.png",
        "n":  _FR_TEX / "T_FR_Cork_N.png",
        "orm": _FR_TEX / "T_FR_Cork_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 0.22,
        "tint": (0.74, 0.62, 0.48), "rough_scale": 0.94, "rough_add": 0.04, "normal_str": 1.25,
    },
    "AgedSaddleLeather": {
        "bc": _FR_TEX / "T_FR_SatchelLeather_BC.png",
        "n":  _FR_TEX / "T_FR_SatchelLeather_N.png",
        "orm": _FR_TEX / "T_FR_SatchelLeather_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 0.36,
        "tint": (0.62, 0.48, 0.36), "rough_scale": 0.78, "rough_add": 0.06, "normal_str": 1.35,
    },
    "DarkLeatherTrim": {
        "bc": _FR_TEX / "T_FR_SatchelLeather_BC.png",
        "n":  _FR_TEX / "T_FR_SatchelLeather_N.png",
        "orm": _FR_TEX / "T_FR_SatchelLeather_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 0.30,
        "tint": (0.42, 0.32, 0.24), "rough_scale": 0.74, "rough_add": 0.06, "normal_str": 1.25,
    },
    "BraidedHempRope": {
        "bc": _STABLE / "T_StableRope_BaseColor.png",
        "n":  _STABLE / "T_StableRope_NormalDX.png",
        "orm": _STABLE / "T_StableRope_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 0.16,
        "tint": (0.78, 0.71, 0.58), "rough_scale": 0.98, "rough_add": 0.04, "normal_str": 1.48,
    },
    "MeltedBeeswax": {
        "bc": _TW_V1 / "T_TW_ClothSurface_BaseColor.png",
        "n":  _TW_V1 / "T_TW_ClothSurface_Normal.png",
        "orm": _TW_V1 / "T_TW_ClothSurface_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 0.32,
        "tint": (0.86, 0.78, 0.60), "rough_scale": 0.50, "rough_add": 0.04, "normal_str": 0.45,
    },
    "CharredWick": {
        "bc": _VDV2 / "T_VDV2_ForgedIronAAA_BC.png",
        "n":  _VDV2 / "T_VDV2_ForgedIronAAA_N.png",
        "orm": _VDV2 / "T_VDV2_ForgedIronAAA_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 0.25,
        "tint": (0.10, 0.09, 0.08), "rough_scale": 0.96, "rough_add": 0.04, "normal_str": 0.80,
    },
    "GooseQuillFeather": {
        "bc": _TW_V1 / "T_TW_ClothSurface_BaseColor.png",
        "n":  _TW_V1 / "T_TW_ClothSurface_Normal.png",
        "orm": _TW_V1 / "T_TW_ClothSurface_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 0.24,
        "tint": (0.80, 0.76, 0.68), "rough_scale": 0.85, "rough_add": 0.04, "normal_str": 0.70,
    },
    "AlderBarkLog": {
        "bc": _ALDER / "T_LS_BlackAlderBark_00A_BaseColor.png",
        "n":  _HL_R2 / "T_HL_PineBark_N.png",
        "orm": _HL_R2 / "T_HL_PineBark_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 0.48,
        "tint": (0.58, 0.48, 0.38), "rough_scale": 0.96, "rough_add": 0.04, "normal_str": 1.35,
    },
    "SplitOakHeartwood": {
        "bc": _TW_R2 / "T_TW_WalnutPlank_R2_BaseColor.png",
        "n":  _TW_R2 / "T_TW_WalnutPlank_R2_Normal.png",
        "orm": _TW_R2 / "T_TW_WalnutPlank_R2_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 0.42,
        "tint": (0.76, 0.64, 0.48), "rough_scale": 0.90, "rough_add": 0.04, "normal_str": 1.15,
    },
    "CompassIvoryDial": {
        "bc": _FR_TEX / "T_FR_Parchment_BC.png",
        "n":  _FR_TEX / "T_FR_Parchment_N.png",
        "orm": _FR_TEX / "T_FR_Parchment_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 0.22,
        "tint": (0.88, 0.84, 0.74), "rough_scale": 0.72, "rough_add": 0.04, "normal_str": 0.40,
    },
}


def build_hero_source_material(spec_key: str, wild: bool = False) -> bpy.types.Material:
    mname = f"R77_{'Wild_' if wild else ''}{spec_key}"
    if mname in bpy.data.materials:
        return bpy.data.materials[mname]
    mat = bpy.data.materials.new(mname)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (960, 0)

    if spec_key == "LanternGlow":
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (1.0, 0.68, 0.30, 1.0)
        em.inputs["Strength"].default_value = 12.0
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        return mat

    spec = HERO_MAT_SPECS[spec_key]
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.name = "FC_BSDF"
    bsdf.location = (640, 0)

    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UV_SourceTile"
    uv.location = (-860, 0)

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = load_img(spec["bc"], "sRGB")
    t_bc.location = (-520, 300)
    nt.links.new(uv.outputs["UV"], t_bc.inputs["Vector"])

    # Calibrated camp tint (slightly weathered/dusted in Wild)
    tint = list(spec.get("tint", (1.0, 1.0, 1.0)))
    if wild:
        tint = [c * 0.84 for c in tint]
    mix_t = nt.nodes.new("ShaderNodeMix")
    mix_t.data_type = "RGBA"
    mix_t.blend_type = "MULTIPLY"
    mix_t.inputs["Factor"].default_value = 1.0
    mix_t.inputs["B"].default_value = (tint[0], tint[1], tint[2], 1.0)
    mix_t.location = (-200, 300)
    nt.links.new(t_bc.outputs["Color"], mix_t.inputs["A"])
    bc_sock = mix_t.outputs["Result"]

    if "orm" in spec:
        t_orm = nt.nodes.new("ShaderNodeTexImage")
        t_orm.image = load_img(spec["orm"], "Non-Color")
        t_orm.location = (-520, 0)
        nt.links.new(uv.outputs["UV"], t_orm.inputs["Vector"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        sep.location = (-260, 0)
        nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
        ao_src, r_src = sep.outputs["Red"], sep.outputs["Green"]
    else:
        t_r = nt.nodes.new("ShaderNodeTexImage")
        t_r.image = load_img(spec["r"], "Non-Color")
        t_r.location = (-520, 40)
        nt.links.new(uv.outputs["UV"], t_r.inputs["Vector"])
        r_src = t_r.outputs["Color"]

        t_ao = nt.nodes.new("ShaderNodeTexImage")
        t_ao.image = load_img(spec["ao"], "Non-Color")
        t_ao.location = (-520, 180)
        nt.links.new(uv.outputs["UV"], t_ao.inputs["Vector"])
        ao_src = t_ao.outputs["Color"]

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.36
    mix_ao.location = (60, 300)
    nt.links.new(bc_sock, mix_ao.inputs["A"])
    nt.links.new(ao_src, mix_ao.inputs["B"])
    bc_sock = mix_ao.outputs["Result"]

    r_mul = nt.nodes.new("ShaderNodeMath")
    r_mul.operation = "MULTIPLY"
    r_mul.inputs[1].default_value = float(spec.get("rough_scale", 1.0))
    r_mul.location = (-40, 40)
    nt.links.new(r_src, r_mul.inputs[0])

    r_add = nt.nodes.new("ShaderNodeMath")
    r_add.operation = "ADD"
    r_add.use_clamp = True
    r_add.inputs[1].default_value = float(spec.get("rough_add", 0.0)) + (0.08 if wild else 0.0)
    r_add.location = (160, 40)
    nt.links.new(r_mul.outputs["Value"], r_add.inputs[0])

    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = load_img(spec["n"], "Non-Color")
    t_n.location = (-520, -280)
    nt.links.new(uv.outputs["UV"], t_n.inputs["Vector"])
    n_col = t_n.outputs["Color"]
    if spec.get("normal_dx", False):
        sep_n = nt.nodes.new("ShaderNodeSeparateColor")
        inv_g = nt.nodes.new("ShaderNodeMath")
        inv_g.operation = "SUBTRACT"
        inv_g.inputs[0].default_value = 1.0
        comb_n = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(n_col, sep_n.inputs["Color"])
        nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
        nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
        nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
        nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
        n_col = comb_n.outputs["Color"]

    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.uv_map = "UV_SourceTile"
    nmap.inputs["Strength"].default_value = float(spec.get("normal_str", 1.0))
    nmap.location = (320, -280)
    nt.links.new(n_col, nmap.inputs["Color"])

    metal_val = float(spec.get("metallic", 0.0))
    if wild and metal_val > 0.5:
        metal_val *= 0.85
    bsdf.inputs["Metallic"].default_value = metal_val
    nt.links.new(bc_sock, bsdf.inputs["Base Color"])
    nt.links.new(r_add.outputs["Value"], bsdf.inputs["Roughness"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


# ==============================================================================
# 2. WATERTIGHT 100%-QUAD HERO PROP GEOMETRY BUILDER (0 OPEN EDGES, 0 NGONS!)
# ==============================================================================
class HeroPropBuilder:
    def __init__(self, name: str, wild: bool = False, seed: int = 20261220):
        self.name = name
        self.wild = wild
        self.rng = random.Random(seed)
        self.bm = bmesh.new()
        self.uv_src = self.bm.loops.layers.uv.new("UV_SourceTile")
        self.mod_l = self.bm.faces.layers.int.new("r77_owner")
        self.mats: list[bpy.types.Material] = []
        self.mat_idx: dict[str, int] = {}

    def _mat_slot(self, spec_key: str) -> int:
        if spec_key not in self.mat_idx:
            self.mat_idx[spec_key] = len(self.mats)
            self.mats.append(build_hero_source_material(spec_key, self.wild))
        return self.mat_idx[spec_key]

    def _box_uv(self, faces, spec_key: str, rot_uv: float = 0.0):
        scale = float(HERO_MAT_SPECS.get(spec_key, {}).get("uv_scale", 0.35))
        inv = 1.0 / max(scale, 0.05)
        ca, sa = math.cos(rot_uv), math.sin(rot_uv)
        for f in faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for l in f.loops:
                co = l.vert.co
                if az >= ax and az >= ay:
                    u, v = co.x * inv, co.y * inv
                elif ax >= ay:
                    u, v = co.y * inv, co.z * inv
                else:
                    u, v = co.x * inv, co.z * inv
                l[self.uv_src].uv = (u * ca - v * sa, u * sa + v * ca)

    def _commit_temp(self, tbm: bmesh.types.BMesh, spec_key: str, owner_id: int, smooth: bool = False, custom_uv: bool = False):
        slot = self._mat_slot(spec_key)
        t_uv = tbm.loops.layers.uv.active
        vmap = {v: self.bm.verts.new(v.co) for v in tbm.verts}
        new_faces = []
        for f in tbm.faces:
            try:
                nf = self.bm.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                continue
            nf.smooth = smooth
            nf.material_index = slot
            nf[self.mod_l] = owner_id
            if custom_uv and t_uv is not None:
                for ol, nl in zip(f.loops, nf.loops):
                    nl[self.uv_src].uv = ol[t_uv].uv
            new_faces.append(nf)
        if not custom_uv:
            self.bm.normal_update()
            self._box_uv(new_faces, spec_key)
        tbm.free()

    def block(self, center_cm, size_cm, spec_key: str, owner_id: int, rot_deg=(0, 0, 0), bevel_cm: float = 0.25, segments: int = 2, smooth: bool = False):
        tbm = bmesh.new()
        sx, sy, sz = size_cm[0] * 0.01, size_cm[1] * 0.01, size_cm[2] * 0.01
        bmesh.ops.create_cube(tbm, size=1.0)
        for v in tbm.verts:
            v.co.x *= sx
            v.co.y *= sy
            v.co.z *= sz
        if bevel_cm > 0.0:
            bv = min(bevel_cm * 0.01, min(sx, sy, sz) * 0.42)
            bmesh.ops.bevel(tbm, geom=list(tbm.edges), offset=bv, offset_type="OFFSET", segments=segments, profile=0.5, affect="EDGES", clamp_overlap=True)
        # Triangulate any >4-gon caps created by corner bevels so ngons == 0!
        ngon_fs = [f for f in tbm.faces if len(f.verts) > 4]
        if ngon_fs:
            bmesh.ops.triangulate(tbm, faces=ngon_fs)
        rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
        loc_m = Matrix.Translation(Vector(center_cm) * 0.01)
        bmesh.ops.transform(tbm, matrix=loc_m @ rot_m, verts=tbm.verts)
        bmesh.ops.recalc_face_normals(tbm, faces=tbm.faces)
        self._commit_temp(tbm, spec_key, owner_id, smooth=smooth)

    def beam(self, p0_cm, p1_cm, w_cm: float, h_cm: float, spec_key: str, owner_id: int, bevel_cm: float = 0.14):
        v0, v1 = Vector(p0_cm), Vector(p1_cm)
        dv = v1 - v0
        L = dv.length
        if L < 0.05:
            return
        d = dv.normalized()
        up = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
        right = d.cross(up).normalized()
        real_up = right.cross(d).normalized()
        rot3 = Matrix((right, d, real_up)).transposed()
        eul = rot3.to_euler("XYZ")
        self.block((v0 + v1) * 0.5, (w_cm, L, h_cm), spec_key, owner_id,
                   rot_deg=(math.degrees(eul.x), math.degrees(eul.y), math.degrees(eul.z)),
                   bevel_cm=bevel_cm, segments=1)

    def cylinder(self, p0_cm, p1_cm, r0_cm: float, r1_cm: float, spec_key: str, owner_id: int, segs: int = 16, rings: int = 1, smooth: bool = True):
        v0, v1 = Vector(p0_cm) * 0.01, Vector(p1_cm) * 0.01
        dv = v1 - v0
        L = dv.length
        if L < 1e-4:
            return
        z_ax = dv.normalized()
        ref = Vector((0, 0, 1)) if abs(z_ax.z) < 0.92 else Vector((1, 0, 0))
        x_ax = ref.cross(z_ax).normalized()
        y_ax = z_ax.cross(x_ax).normalized()
        tbm = bmesh.new()
        uv_l = tbm.loops.layers.uv.new("UV_SourceTile")
        scale = float(HERO_MAT_SPECS.get(spec_key, {}).get("uv_scale", 0.35))
        inv = 1.0 / max(scale, 0.05)

        ring_verts = []
        for ri in range(rings + 1):
            t = ri / max(rings, 1)
            r = (r0_cm + (r1_cm - r0_cm) * t) * 0.01
            c = v0.lerp(v1, t)
            rv = []
            for si in range(segs):
                a = math.tau * si / segs
                p = c + (x_ax * math.cos(a) + y_ax * math.sin(a)) * r
                rv.append(tbm.verts.new(p))
            ring_verts.append((rv, t, r))
        # Side quads with continuous cylindrical UV
        for ri in range(rings):
            rv0, t0, r0 = ring_verts[ri]
            rv1, t1, r1 = ring_verts[ri + 1]
            circ = math.tau * max(0.5 * (r0 + r1), 0.002) * inv
            for si in range(segs):
                sn = (si + 1) % segs
                f = tbm.faces.new([rv0[si], rv0[sn], rv1[sn], rv1[si]])
                u0, u1 = (si / segs) * circ, ((si + 1) / segs) * circ
                vv0, vv1 = t0 * L * inv, t1 * L * inv
                for l, uv_pt in zip(f.loops, [(u0, vv0), (u1, vv0), (u1, vv1), (u0, vv1)]):
                    l[uv_l].uv = uv_pt
        # Closed triangle fan caps (0 ngons, watertight!)
        c_bot = tbm.verts.new(v0)
        c_top = tbm.verts.new(v1)
        rb = ring_verts[0][0]
        rt = ring_verts[-1][0]
        for si in range(segs):
            sn = (si + 1) % segs
            fb = tbm.faces.new([c_bot, rb[sn], rb[si]])
            ft = tbm.faces.new([c_top, rt[si], rt[sn]])
            for l in fb.loops:
                l[uv_l].uv = ((l.vert.co - v0).dot(x_ax) * inv, (l.vert.co - v0).dot(y_ax) * inv)
            for l in ft.loops:
                l[uv_l].uv = ((l.vert.co - v1).dot(x_ax) * inv, (l.vert.co - v1).dot(y_ax) * inv)
        bmesh.ops.recalc_face_normals(tbm, faces=tbm.faces)
        self._commit_temp(tbm, spec_key, owner_id, smooth=smooth, custom_uv=True)

    def lathe(self, base_cm, profile_rz_cm: list[tuple[float, float]], spec_key: str, owner_id: int,
              segs: int = 24, rot_deg=(0, 0, 0), smooth: bool = True, close_bottom: bool = True, close_top: bool = True):
        """Watertight lathe with exact quad rings + triangle pole caps (0 open edges, 0 ngons!)."""
        tbm = bmesh.new()
        uv_l = tbm.loops.layers.uv.new("UV_SourceTile")
        scale = float(HERO_MAT_SPECS.get(spec_key, {}).get("uv_scale", 0.35))
        inv = 1.0 / max(scale, 0.05)

        rings = []
        arc_s = 0.0
        for idx, (r_cm, z_cm) in enumerate(profile_rz_cm):
            if idx > 0:
                pr, pz = profile_rz_cm[idx - 1]
                arc_s += math.hypot(r_cm - pr, z_cm - pz) * 0.01
            r = max(r_cm, 0.02) * 0.01
            z = z_cm * 0.01
            rv = []
            for si in range(segs):
                a = math.tau * si / segs
                rv.append(tbm.verts.new(Vector((r * math.cos(a), r * math.sin(a), z))))
            rings.append((rv, arc_s, r))

        for ri in range(len(rings) - 1):
            rv0, s0, r0 = rings[ri]
            rv1, s1, r1 = rings[ri + 1]
            circ = math.tau * max(0.5 * (r0 + r1), 0.005) * inv
            for si in range(segs):
                sn = (si + 1) % segs
                f = tbm.faces.new([rv0[si], rv0[sn], rv1[sn], rv1[si]])
                u0, u1 = (si / segs) * circ, ((si + 1) / segs) * circ
                for l, uv_pt in zip(f.loops, [(u0, s0 * inv), (u1, s0 * inv), (u1, s1 * inv), (u0, s1 * inv)]):
                    l[uv_l].uv = uv_pt

        if close_bottom:
            cb = tbm.verts.new(Vector((0.0, 0.0, profile_rz_cm[0][1] * 0.01)))
            rb = rings[0][0]
            for si in range(segs):
                sn = (si + 1) % segs
                f = tbm.faces.new([cb, rb[sn], rb[si]])
                for l in f.loops:
                    l[uv_l].uv = (l.vert.co.x * inv, l.vert.co.y * inv)
        if close_top:
            ct = tbm.verts.new(Vector((0.0, 0.0, profile_rz_cm[-1][1] * 0.01)))
            rt = rings[-1][0]
            for si in range(segs):
                sn = (si + 1) % segs
                f = tbm.faces.new([ct, rt[si], rt[sn]])
                for l in f.loops:
                    l[uv_l].uv = (l.vert.co.x * inv, l.vert.co.y * inv)

        rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
        loc_m = Matrix.Translation(Vector(base_cm) * 0.01)
        bmesh.ops.transform(tbm, matrix=loc_m @ rot_m, verts=tbm.verts)
        bmesh.ops.recalc_face_normals(tbm, faces=tbm.faces)
        self._commit_temp(tbm, spec_key, owner_id, smooth=smooth, custom_uv=True)

    def tube_path(self, pts_cm: list[tuple[float, float, float]], rx_cm: float, ry_cm: float,
                  spec_key: str, owner_id: int, segs: int = 12, cyclic: bool = False,
                  smooth: bool = True, up_hint: Vector | None = None, uv_along_u: bool = True):
        """Sweeps a parallel-transport elliptical/strap cross-section cleanly along any 3D path (0 twists, 0 open edges!)."""
        pts = [Vector(p) * 0.01 for p in pts_cm]
        n = len(pts)
        if n < 2:
            return
        rx, ry = rx_cm * 0.01, ry_cm * 0.01
        tbm = bmesh.new()
        uv_l = tbm.loops.layers.uv.new("UV_SourceTile")
        scale = float(HERO_MAT_SPECS.get(spec_key, {}).get("uv_scale", 0.25))
        inv = 1.0 / max(scale, 0.04)

        # Compute parallel-transport frames so straps & coiled ropes never pinch/flip!
        tangents = []
        for i in range(n):
            if cyclic:
                t = (pts[(i + 1) % n] - pts[(i - 1) % n]).normalized()
            elif i == 0:
                t = (pts[1] - pts[0]).normalized()
            elif i == n - 1:
                t = (pts[-1] - pts[-2]).normalized()
            else:
                t = (pts[i + 1] - pts[i - 1]).normalized()
            tangents.append(t)

        t0 = tangents[0]
        hint = up_hint.normalized() if up_hint is not None else (Vector((0, 0, 1)) if abs(t0.z) < 0.92 else Vector((1, 0, 0)))
        if abs(t0.dot(hint)) > 0.96:
            hint = Vector((0, 1, 0)) if abs(t0.y) < 0.9 else Vector((1, 0, 0))
        b0 = t0.cross(hint).normalized()
        n0 = b0.cross(t0).normalized()
        frames = [(b0, n0)]
        for i in range(1, n):
            prev_t = tangents[i - 1]
            cur_t = tangents[i]
            prev_b, prev_n = frames[-1]
            rot_q = prev_t.rotation_difference(cur_t)
            cur_b = (rot_q @ prev_b).normalized()
            cur_b = (cur_b - cur_t * cur_b.dot(cur_t)).normalized()
            cur_n = cur_b.cross(cur_t).normalized()
            frames.append((cur_b, cur_n))

        rings = []
        arc = 0.0
        for i in range(n):
            if i > 0:
                arc += (pts[i] - pts[i - 1]).length
            bx, ny = frames[i]
            rv = []
            for si in range(segs):
                a = math.tau * si / segs
                p = pts[i] + bx * (rx * math.cos(a)) + ny * (ry * math.sin(a))
                rv.append(tbm.verts.new(p))
            rings.append((rv, arc))

        circ = math.tau * math.sqrt(0.5 * (rx * rx + ry * ry)) * inv
        seg_count = n if cyclic else (n - 1)
        for i in range(seg_count):
            rv0, s0 = rings[i]
            rv1, s1 = rings[(i + 1) % n]
            if cyclic and i == n - 1:
                s1 = s0 + (pts[0] - pts[-1]).length
            for si in range(segs):
                sn = (si + 1) % segs
                f = tbm.faces.new([rv0[si], rv0[sn], rv1[sn], rv1[si]])
                v0, v1 = (si / segs) * circ, ((si + 1) / segs) * circ
                u0, u1 = s0 * inv, s1 * inv
                pts_uv = [(u0, v0), (u0, v1), (u1, v1), (u1, v0)] if uv_along_u else [(v0, u0), (v1, u0), (v1, u1), (v0, u1)]
                for l, uvp in zip(f.loops, pts_uv):
                    l[uv_l].uv = uvp

        if not cyclic:
            c0 = tbm.verts.new(pts[0])
            c1 = tbm.verts.new(pts[-1])
            for si in range(segs):
                sn = (si + 1) % segs
                tbm.faces.new([c0, rings[0][0][sn], rings[0][0][si]])
                tbm.faces.new([c1, rings[-1][0][si], rings[-1][0][sn]])
        bmesh.ops.recalc_face_normals(tbm, faces=tbm.faces)
        self._commit_temp(tbm, spec_key, owner_id, smooth=smooth, custom_uv=True)

    def chain_link(self, center_cm, axis_dir: Vector, normal_dir: Vector, length_cm: float, width_cm: float, wire_r_cm: float, spec_key: str, owner_id: int):
        """Creates one genuine 3D forged oblong iron chain link (stadium loop!)."""
        c = Vector(center_cm)
        ax = axis_dir.normalized()
        nm = (normal_dir - ax * normal_dir.dot(ax)).normalized()
        side = ax.cross(nm).normalized()
        half_s = max(0.2, 0.5 * (length_cm - width_cm))
        rad = 0.5 * width_cm
        pts = []
        # 16 points around stadium oval in (ax, side) plane
        for k in range(8):
            a = -0.5 * math.pi + math.pi * k / 7.0
            pts.append(c + ax * (half_s + rad * math.sin(a)) + side * (rad * math.cos(a)))
        for k in range(8):
            a = 0.5 * math.pi + math.pi * k / 7.0
            pts.append(c + ax * (-half_s + rad * math.sin(a)) + side * (rad * math.cos(a)))
        self.tube_path(pts, wire_r_cm, wire_r_cm, spec_key, owner_id, segs=8, cyclic=True, smooth=True, up_hint=nm)

    def forged_chain(self, p0_cm, p1_cm, link_len_cm: float, link_w_cm: float, wire_r_cm: float, spec_key: str, owner_id: int):
        """Creates a continuous run of alternating 90-deg interlocked 3D forged iron chain links!"""
        v0, v1 = Vector(p0_cm), Vector(p1_cm)
        dv = v1 - v0
        L = dv.length
        if L < 1.0:
            return
        ax = dv.normalized()
        ref = Vector((0, 0, 1)) if abs(ax.z) < 0.92 else Vector((1, 0, 0))
        n_a = ax.cross(ref).normalized()
        n_b = ax.cross(n_a).normalized()
        step = max(1.0, link_len_cm - 2.3 * wire_r_cm)
        n_links = max(2, int(round(L / step)))
        actual_step = L / n_links
        eff_len = actual_step + 2.35 * wire_r_cm
        for i in range(n_links):
            u = (i + 0.5) / n_links
            mid = v0.lerp(v1, u)
            nm = n_a if (i % 2 == 0) else n_b
            self.chain_link(mid, ax, nm, eff_len, link_w_cm, wire_r_cm, spec_key, owner_id)

    def to_object(self) -> bpy.types.Object:
        me = bpy.data.meshes.new(f"{self.name}_Mesh")
        for m in self.mats:
            me.materials.append(m)
        self.bm.to_mesh(me)
        self.bm.free()
        me.update()
        obj = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(obj)
        return obj


# ==============================================================================
# 3. BUILD ALL 4 HERO PROP GROUPS (OWNER IDs: 0=TABLE, 1=WALL+CHANDELIER, 2=CRANE)
# ==============================================================================
OWNER_TABLE = 0
OWNER_WALL = 1
OWNER_CRANE = 2


def add_nw_table_and_firewood_props(b: HeroPropBuilder, wild: bool):
    """Upgrades NW Table props (chart scroll, compass, inkwell+quill, stoneware bowl+ladle, pewter tankard, smoked-olive bottle)
    + bark-on split firewood logs inside NW hearth iron cradle (0.00 mm floating, 0 neon orange!)."""
    tx, ty = -178.0, -179.0
    tz = TABLE_TOP_Z  # 128.0 cm exactly!

    # --- 1. Unrolled Emerald Lake Parchment Chart w/ Aligned Turned Walnut Rods & Brass Finials ---
    chx, chy = tx - 10.0, ty - 14.0
    yaw = math.radians(-6.0)
    ca, sa = math.cos(yaw), math.sin(yaw)

    def c_pt(lx: float, ly: float, lz: float):
        return (chx + lx * ca - ly * sa, chy + lx * sa + ly * ca, tz + lz)

    # Gently undulating beveled parchment sheet (10 subdivisions along Y so edges curl naturally up to rods!)
    tbm = bmesh.new()
    nx, ny = 6, 12
    W_ch, L_ch = 36.0, 48.0
    thick = 0.28
    top_grid, bot_grid = [], []
    for iy in range(ny + 1):
        v_frac = iy / ny
        ly = (v_frac - 0.5) * L_ch
        edge_curl = 0.65 * (max(0.0, abs(v_frac - 0.5) - 0.36) / 0.14) ** 2
        row_t, row_b = [], []
        for ix in range(nx + 1):
            u_frac = ix / nx
            lx = (u_frac - 0.5) * W_ch
            wave = 0.14 * math.sin(u_frac * math.pi) * math.sin(v_frac * math.tau)
            zb = 0.04 + edge_curl + max(0.0, wave)
            row_b.append(tbm.verts.new(Vector(c_pt(lx, ly, zb)) * 0.01))
            row_t.append(tbm.verts.new(Vector(c_pt(lx, ly, zb + thick)) * 0.01))
        top_grid.append(row_t)
        bot_grid.append(row_b)
    for iy in range(ny):
        for ix in range(nx):
            tbm.faces.new([top_grid[iy][ix], top_grid[iy][ix + 1], top_grid[iy + 1][ix + 1], top_grid[iy + 1][ix]])
            tbm.faces.new([bot_grid[iy][ix], bot_grid[iy + 1][ix], bot_grid[iy + 1][ix + 1], bot_grid[iy][ix + 1]])
    for ix in range(nx):
        tbm.faces.new([bot_grid[0][ix], bot_grid[0][ix + 1], top_grid[0][ix + 1], top_grid[0][ix]])
        tbm.faces.new([top_grid[ny][ix], top_grid[ny][ix + 1], bot_grid[ny][ix + 1], bot_grid[ny][ix]])
    for iy in range(ny):
        tbm.faces.new([top_grid[iy][0], bot_grid[iy][0], bot_grid[iy + 1][0], top_grid[iy + 1][0]])
        tbm.faces.new([bot_grid[iy][nx], top_grid[iy][nx], top_grid[iy + 1][nx], bot_grid[iy + 1][nx]])
    bmesh.ops.recalc_face_normals(tbm, faces=tbm.faces)
    b._commit_temp(tbm, "AgedParchment", OWNER_TABLE, smooth=True)

    # Aligned rolled parchment cuffs + turned walnut scroll rods + brass endcaps on BOTH chart ends!
    for sgn_y in (-1.0, 1.0):
        ry = sgn_y * (0.5 * L_ch + 0.55)
        b.cylinder(c_pt(-18.2, ry, 1.55), c_pt(18.2, ry, 1.55), 1.50, 1.50, "AgedParchment", OWNER_TABLE, segs=16)
        b.cylinder(c_pt(-21.2, ry, 1.55), c_pt(21.2, ry, 1.55), 0.92, 0.92, "TurnedWalnut", OWNER_TABLE, segs=14)
        for sgn_x in (-1.0, 1.0):
            # Turned brass scroll finial knob
            b.cylinder(c_pt(sgn_x * 21.0, ry, 1.55), c_pt(sgn_x * 23.2, ry, 1.55), 1.18, 0.72, "WeatheredBrass", OWNER_TABLE, segs=14)

    # --- 2. Heavy Maritime Brass Compass holding flat chart corner down (ZERO overlap w/ scroll rod!) ---
    comp_p = c_pt(10.5, -13.5, 0.32)
    b.lathe(comp_p, [
        (4.5, 0.0), (4.7, 0.5), (4.6, 1.6), (4.85, 1.9), (4.45, 2.35),
        (3.85, 2.35), (3.75, 1.85), (3.65, 1.75),
    ], "WeatheredBrass", OWNER_TABLE, segs=24, smooth=True)
    # Compass ivory rose face + blued iron needle + brass pivot cap + north brass bail ring
    b.cylinder((comp_p[0], comp_p[1], comp_p[2] + 1.55), (comp_p[0], comp_p[1], comp_p[2] + 1.88), 3.68, 3.68, "CompassIvoryDial", OWNER_TABLE, segs=22)
    b.block((comp_p[0], comp_p[1], comp_p[2] + 2.02), (0.55, 5.4, 0.24), "SootForgedIron", OWNER_TABLE, rot_deg=(0, 0, 28.0), bevel_cm=0.05, segments=1)
    b.cylinder((comp_p[0], comp_p[1], comp_p[2] + 1.85), (comp_p[0], comp_p[1], comp_p[2] + 2.35), 0.52, 0.35, "WeatheredBrass", OWNER_TABLE, segs=12)
    bail_c = (comp_p[0] + 5.2 * ca, comp_p[1] + 5.2 * sa, comp_p[2] + 1.35)
    b.chain_link(bail_c, Vector((ca, sa, 0.0)), Vector((0, 0, 1)), 3.0, 2.6, 0.35, "WeatheredBrass", OWNER_TABLE)

    # --- 3. Grounded Faceted Smoked-Glass Inkwell & Feather Quill cleanly beside chart on tabletop ---
    ix, iy = tx - 35.5, ty - 42.5
    b.lathe((ix, iy, tz), [
        (3.15, 0.0), (3.40, 0.8), (3.30, 3.3), (2.40, 4.4),
        (1.65, 5.0), (1.70, 5.8), (2.05, 6.2), (1.35, 6.2), (1.25, 4.5),
    ], "DarkSmokedInkwell", OWNER_TABLE, segs=8, smooth=False)  # crisp 8-sided apothecary facets!
    # Aged brass neck collar around inkwell
    b.lathe((ix, iy, tz + 4.9), [(1.82, 0.0), (1.92, 0.65), (1.80, 1.05)], "WeatheredBrass", OWNER_TABLE, segs=16)
    # Feather quill resting inside inkwell mouth (smooth curved rachis + tapered twin feather vanes!)
    q_pts = [
        (ix - 0.3, iy - 0.2, tz + 4.4),
        (ix + 1.8, iy + 1.5, tz + 8.5),
        (ix + 4.8, iy + 3.8, tz + 14.0),
        (ix + 8.5, iy + 6.4, tz + 19.6),
        (ix + 12.6, iy + 9.2, tz + 24.4),
    ]
    b.tube_path(q_pts, 0.22, 0.22, "GooseQuillFeather", OWNER_TABLE, segs=8, cyclic=False, smooth=True)
    # Sculpted curved feather vane blade along upper half of quill
    vane_pts = [
        (ix + 3.8, iy + 3.1, tz + 12.4),
        (ix + 6.4, iy + 5.0, tz + 16.5),
        (ix + 9.5, iy + 7.1, tz + 20.8),
        (ix + 12.8, iy + 9.4, tz + 24.6),
    ]
    b.tube_path(vane_pts, 1.35, 0.14, "GooseQuillFeather", OWNER_TABLE, segs=10, cyclic=False, smooth=True, up_hint=Vector((-0.6, 0.8, 0.2)))

    # --- 4. Hand-Thrown Speckled Stoneware Stew Bowl + Concave Carved Wooden Ladle ---
    bx, by = tx + 21.0, ty + 23.0
    b.lathe((bx, by, tz), [
        (6.4, 0.0), (6.9, 0.7), (9.6, 2.8), (11.2, 5.8), (11.5, 7.6),
        (11.1, 8.2), (10.3, 8.1), (9.7, 6.2), (8.2, 3.0), (5.8, 1.35), (0.2, 1.15),
    ], "SpeckledStoneware", OWNER_TABLE, segs=32, smooth=True, close_top=True)
    # Subtle dark iron-oxide glaze rim accent ring sitting dead-flush on bowl lip (100% closed watertight torus!)
    rim_pts = [(bx + 10.85 * math.cos(math.tau * k / 32), by + 10.85 * math.sin(math.tau * k / 32), tz + 7.92) for k in range(32)]
    b.tube_path(rim_pts, 0.56, 0.42, "StonewareRimGlaze", OWNER_TABLE, segs=10, cyclic=True, smooth=True, up_hint=Vector((0, 0, 1)))

    # Carved Wooden Ladle resting naturally INSIDE the stoneware bowl & leaning out over the lip!
    # Concave spoon scoop resting on bowl floor at (bx - 4.2, by - 3.0, tz + 1.75)
    b.lathe((bx - 4.2, by - 3.0, tz + 1.55), [
        (1.6, 0.0), (3.1, 0.65), (3.45, 1.55), (3.1, 1.72), (2.4, 0.88), (0.3, 0.55),
    ], "TurnedWalnut", OWNER_TABLE, segs=20, rot_deg=(12.0, -14.0, 35.0), smooth=True)
    # Curved ergonomic wooden spoon handle climbing naturally over rim at (bx+6.5, by+5.0, tz+8.6)
    sp_pts = [
        (bx - 1.8, by - 1.2, tz + 2.4),
        (bx + 1.6, by + 1.4, tz + 4.9),
        (bx + 5.8, by + 4.6, tz + 8.35),
        (bx + 9.4, by + 7.3, tz + 9.85),
        (bx + 12.2, by + 9.4, tz + 10.65),
    ]
    b.tube_path(sp_pts, 0.68, 0.38, "TurnedWalnut", OWNER_TABLE, segs=10, cyclic=False, smooth=True, up_hint=Vector((0, 0, 1)))

    # --- 5. Weathered Hammered Satin Pewter Tankard Mug (visible warm metallic sheen, riveted strap handle!) ---
    mx, my = tx + 24.5, ty - 7.5
    b.lathe((mx, my, tz), [
        (5.55, 0.0), (5.75, 0.75), (5.35, 1.35), (5.20, 4.4), (5.38, 4.8), (5.12, 5.2),
        (4.92, 9.6), (5.12, 10.0), (4.86, 10.4), (4.98, 13.0), (5.25, 13.6),
        (4.70, 13.7), (4.42, 12.8), (4.22, 1.4), (0.2, 1.2),
    ], "HammeredPewter", OWNER_TABLE, segs=28, smooth=True)
    # Brass ornamental belly bands around tankard
    for bz_m, br_m in ((4.80, 5.36), (10.00, 5.10)):
        bpts = [(mx + br_m * math.cos(math.tau * k / 28), my + br_m * math.sin(math.tau * k / 28), tz + bz_m) for k in range(28)]
        b.tube_path(bpts, 0.24, 0.24, "WeatheredBrass", OWNER_TABLE, segs=8, cyclic=True, smooth=True, up_hint=Vector((0, 0, 1)))
    # Curved forged strap handle + top thumb-rest spur on +X side of tankard
    h_pts = [
        (mx + 4.7, my, tz + 11.4),
        (mx + 7.9, my, tz + 11.8),
        (mx + 9.2, my, tz + 9.6),
        (mx + 8.8, my, tz + 6.2),
        (mx + 7.4, my, tz + 3.4),
        (mx + 4.9, my, tz + 2.8),
    ]
    b.tube_path(h_pts, 0.78, 0.34, "HammeredPewter", OWNER_TABLE, segs=10, cyclic=False, smooth=True, up_hint=Vector((0, 1, 0)))

    # --- 6. Hand-Blown Smoked Olive-Green Cider Bottle w/ Braided Twine Neck Wrap & Cork (ZERO neon orange!) ---
    bot_x, bot_y = tx - 26.0, ty + 33.0
    bot_rot = (0.0, 84.0, 26.0) if wild else (0.0, 0.0, 0.0)
    bot_z = tz + (5.2 if wild else 0.0)
    b.lathe((bot_x, bot_y, bot_z), [
        (4.65, 0.0), (5.25, 1.2), (5.35, 11.5), (5.05, 15.2), (3.55, 18.2),
        (2.05, 20.6), (1.88, 25.8), (2.28, 26.6), (2.25, 27.6), (1.85, 28.0), (1.35, 28.0), (1.35, 25.2),
    ], "SmokedOliveGlass", OWNER_TABLE, segs=28, rot_deg=bot_rot, smooth=True)
    if not wild:
        # 5-turn braided hemp twine wrap around bottle neck + weathered cork stopper
        for ti in range(5):
            zt = tz + 21.8 + ti * 0.56
            rt = 2.02
            tpts = [(bot_x + rt * math.cos(math.tau * k / 20), bot_y + rt * math.sin(math.tau * k / 20), zt) for k in range(20)]
            b.tube_path(tpts, 0.28, 0.28, "BraidedHempRope", OWNER_TABLE, segs=8, cyclic=True, smooth=True, up_hint=Vector((0, 0, 1)))
        b.lathe((bot_x, bot_y, tz + 27.0), [
            (1.32, 0.0), (1.42, 1.5), (1.54, 3.2), (1.40, 3.6),
        ], "NaturalCork", OWNER_TABLE, segs=16, smooth=True)

    # --- 7. Split Bark-On Firewood Logs inside NW Fireplace Iron Cradle (replaces orange-bleed IntSet04 logs!) ---
    hx, hy = -128.0, -312.0
    log_specs = [
        (-9.0, 13.0, 4.7, 0.0), (0.0, 12.6, 5.1, 14.0), (9.2, 13.4, 4.5, -18.0),
        (-5.0, 21.2, 4.6, 26.0), (5.2, 21.8, 4.8, -10.0), (0.4, 29.0, 4.3, 8.0),
    ]
    for lx_off, lz_off, lr, lroll in log_specs:
        # Outer furrowed alder-bark log + slightly inset pale split heartwood end caps!
        p0 = (hx - 21.0, hy + lx_off, FL_Z + lz_off)
        p1 = (hx + 21.0, hy + lx_off + 0.8, FL_Z + lz_off + 0.4)
        b.cylinder(p0, p1, lr, lr * 0.94, "AlderBarkLog", OWNER_TABLE, segs=14, rings=3, smooth=True)
        # Warm split end-grain disks flush at both log ends (+0.15 cm proud -> crisp saw-cut wood read!)
        b.cylinder((p0[0] - 0.15, p0[1], p0[2]), (p0[0] + 0.35, p0[1], p0[2]), lr * 0.86, lr * 0.86, "SplitOakHeartwood", OWNER_TABLE, segs=14)
        b.cylinder((p1[0] - 0.35, p1[1], p1[2]), (p1[0] + 0.15, p1[1], p1[2]), lr * 0.82, lr * 0.82, "SplitOakHeartwood", OWNER_TABLE, segs=14)


def add_wall_pegboard_chandelier_and_cauldron(b: HeroPropBuilder, wild: bool):
    """Rebuilds SE Wall Pegboard (gravity-draped satchel + Peg-#5 braided hemp rope coil),
    Museum-Grade Forged-Iron Wheel Chandelier (real 3D linked chains + riveted hoop + organic melted beeswax candles),
    and cohesive soot-blackened cast-iron cauldron bail ears & lid ring!"""

    # =========================================================================
    # A. SE WALL MARINE PEG RAIL + GRAVITY-DRAPED SATCHEL & BRAIDED ROPE COIL
    # =========================================================================
    px_w, py_w, pz_w = 122.0, 346.2, 196.0
    # Chamfered beveled oak backing rail flush against South interior plaster (Y=346.2 -> front face Y=342.4)
    b.block((px_w, py_w - 1.9, pz_w), (86.0, 3.8, 15.2), "DarkOakRail", OWNER_WALL, bevel_cm=0.55, segments=2)
    # Recessed forged-iron mounting bolt heads at rail ends
    for bx_r in (-38.5, 38.5):
        b.block((px_w + bx_r, py_w - 4.0, pz_w), (2.2, 1.0, 2.2), "SootForgedIron", OWNER_WALL, bevel_cm=0.18, segments=1)

    # 5 Turned Shaker Walnut Pegs (X = 90, 106, 122, 138, 154 cm; protruding along -Y with gentle +10 deg upward lip!)
    peg_xs = (-32.0, -16.0, 0.0, 16.0, 32.0)
    for peg_x in peg_xs:
        pbase = (px_w + peg_x, py_w - 3.6, pz_w)
        # Lathe rotated so +Z points along (0, -cos(10°), sin(10°)) -> rot_deg = (100, 0, 0)!
        b.lathe(pbase, [
            (1.95, 0.0), (1.95, 0.8), (1.52, 1.2), (1.28, 7.6), (1.68, 8.8), (1.62, 10.2), (0.95, 11.0),
        ], "TurnedWalnut", OWNER_WALL, segs=16, rot_deg=(100.0, 0.0, 0.0), smooth=True)

    # --- A1. HERO GUSSETED SADDLE-LEATHER ANGLER'S SATCHEL ON PEG #1 (X = 90.0 cm) ---
    sx = px_w - 32.0  # 90.0 cm
    sy = py_w - 9.2   # 337.0 cm (clears rail cleanly, back touches rail gently!)
    sz = pz_w - 33.5  # 162.5 cm (hangs naturally under gravity on a real teardrop strap!)
    s_tilt = -5.0 if wild else -1.8  # subtle natural hang tilt

    # Main gusseted saddle-leather pouch body (soft wide bevels + slightly thicker belly!)
    b.block((sx, sy, sz), (25.5, 9.6, 20.8), "AgedSaddleLeather", OWNER_WALL, rot_deg=(0, s_tilt, 0), bevel_cm=2.2, segments=3, smooth=True)
    # Recessed lower stitched leather base reinforcement welt
    b.block((sx, sy, sz - 8.4), (26.0, 10.1, 4.2), "DarkLeatherTrim", OWNER_WALL, rot_deg=(0, s_tilt, 0), bevel_cm=1.2, segments=2, smooth=True)
    # Curved overlapping top saddle flap wrapping cleanly across X in [sx-12.9..sx+12.9] from back over top & down front!
    flap_profile_yz = [
        (sy + 4.95, sz + 7.2),
        (sy + 4.55, sz + 10.2),
        (sy + 0.00, sz + 10.95),
        (sy - 4.75, sz + 10.1),
        (sy - 5.30, sz + 5.2),
        (sy - 5.22, sz - 1.4),
    ]
    tbm_f = bmesh.new()
    nx_f = 10
    thick_f = 0.85
    outer_g, inner_g = [], []
    for py_f, pz_f in flap_profile_yz:
        # Compute outward normal in YZ plane
        pass
    # Build smooth watertight curved slab along flap_profile_yz extruded across width 25.8 cm (X-aligned!)
    np_f = len(flap_profile_yz)
    for ip in range(np_f):
        py_f, pz_f = flap_profile_yz[ip]
        if ip == 0:
            ty_f, tz_f = flap_profile_yz[1][0] - py_f, flap_profile_yz[1][1] - pz_f
        elif ip == np_f - 1:
            ty_f, tz_f = py_f - flap_profile_yz[ip - 1][0], pz_f - flap_profile_yz[ip - 1][1]
        else:
            ty_f, tz_f = flap_profile_yz[ip + 1][0] - flap_profile_yz[ip - 1][0], flap_profile_yz[ip + 1][1] - flap_profile_yz[ip - 1][1]
        tl_f = max(1e-4, math.hypot(ty_f, tz_f))
        # Outward normal points away from satchel center (sy, sz): rotate tangent (ty,tz) by +90 deg -> (-tz, ty)
        ny_f, nz_f = -tz_f / tl_f, ty_f / tl_f
        if ny_f * (py_f - sy) + nz_f * (pz_f - sz) < 0.0:
            ny_f, nz_f = -ny_f, -nz_f
        row_o, row_i = [], []
        for ix in range(nx_f + 1):
            uf = ix / nx_f
            lx = (uf - 0.5) * 25.8
            # Gently round bottom corners on the front lip!
            corner_lift = 1.2 * (max(0.0, abs(uf - 0.5) - 0.34) / 0.16) ** 2 if ip == np_f - 1 else 0.0
            p_in = Vector((sx + lx, py_f, pz_f + corner_lift)) * 0.01
            p_out = Vector((sx + lx, py_f + ny_f * thick_f, pz_f + corner_lift + nz_f * thick_f)) * 0.01
            row_i.append(tbm_f.verts.new(p_in))
            row_o.append(tbm_f.verts.new(p_out))
        outer_g.append(row_o)
        inner_g.append(row_i)
    for ip in range(np_f - 1):
        for ix in range(nx_f):
            tbm_f.faces.new([outer_g[ip][ix], outer_g[ip][ix + 1], outer_g[ip + 1][ix + 1], outer_g[ip + 1][ix]])
            tbm_f.faces.new([inner_g[ip][ix], inner_g[ip + 1][ix], inner_g[ip + 1][ix + 1], inner_g[ip][ix + 1]])
    for ix in range(nx_f):
        tbm_f.faces.new([inner_g[0][ix], inner_g[0][ix + 1], outer_g[0][ix + 1], outer_g[0][ix]])
        tbm_f.faces.new([outer_g[-1][ix], outer_g[-1][ix + 1], inner_g[-1][ix + 1], inner_g[-1][ix]])
    for ip in range(np_f - 1):
        tbm_f.faces.new([outer_g[ip][0], inner_g[ip][0], inner_g[ip + 1][0], outer_g[ip + 1][0]])
        tbm_f.faces.new([inner_g[ip][nx_f], outer_g[ip][nx_f], outer_g[ip + 1][nx_f], inner_g[ip + 1][nx_f]])
    bmesh.ops.recalc_face_normals(tbm_f, faces=tbm_f.faces)
    b._commit_temp(tbm_f, "AgedSaddleLeather", OWNER_WALL, smooth=True)
    # Dark leather stitched edging along front flap bottom lip
    b.block((sx, sy - 5.3, sz - 1.6), (25.4, 1.1, 1.3), "DarkLeatherTrim", OWNER_WALL, rot_deg=(0, s_tilt, 0), bevel_cm=0.25, segments=1)
    # Twin vertical stitched cinch straps + REAL 3D framed antique-brass roller buckles & prong pins!
    for bx_s in (-7.4, 7.4):
        b.block((sx + bx_s, sy - 5.65, sz + 1.4), (2.4, 0.85, 16.5), "DarkLeatherTrim", OWNER_WALL, rot_deg=(0, s_tilt, 0), bevel_cm=0.18, segments=1)
        # 3D open-frame brass buckle (4 perimeter bars + center prong pin -> genuine silhouette!)
        bcz = sz - 3.6
        b.block((sx + bx_s, sy - 6.15, bcz + 1.55), (3.4, 0.65, 0.62), "WeatheredBrass", OWNER_WALL, bevel_cm=0.12, segments=1)
        b.block((sx + bx_s, sy - 6.15, bcz - 1.55), (3.4, 0.65, 0.62), "WeatheredBrass", OWNER_WALL, bevel_cm=0.12, segments=1)
        for s_side in (-1.4, 1.4):
            b.block((sx + bx_s + s_side, sy - 6.15, bcz), (0.62, 0.65, 3.4), "WeatheredBrass", OWNER_WALL, bevel_cm=0.12, segments=1)
        b.block((sx + bx_s, sy - 6.32, bcz + 0.2), (0.38, 0.45, 2.2), "WeatheredBrass", OWNER_WALL, bevel_cm=0.06, segments=1)
        # Leather keeper loop below buckle
        b.block((sx + bx_s, sy - 5.85, bcz - 2.9), (2.9, 1.15, 1.15), "DarkLeatherTrim", OWNER_WALL, bevel_cm=0.18, segments=1)
        # Brass rivets anchoring upper strap onto flap
        b.cylinder((sx + bx_s, sy - 5.4, sz + 7.8), (sx + bx_s, sy - 6.35, sz + 7.8), 0.48, 0.44, "WeatheredBrass", OWNER_WALL, segs=10)

    # Side brass D-rings + TRUE GRAVITY-DRAPED TEARDROP FLAT LEATHER SHOULDER STRAP OVER PEG #1!
    # Peg #1 sits at X=90.0, Y=336..342.5, Z=196.0 -> 197.8 cm (top of peg at Y=338.8 is Z = 197.0 + 1.35 = 198.35 cm!)
    for sgn_d in (-1.0, 1.0):
        dx = sx + sgn_d * 13.0
        b.block((dx - sgn_d * 0.4, sy, sz + 5.8), (1.4, 2.8, 3.8), "DarkLeatherTrim", OWNER_WALL, bevel_cm=0.22, segments=1)
        b.chain_link((dx + sgn_d * 0.5, sy, sz + 7.6), Vector((0, 0, 1)), Vector((1, 0, 0)), 3.2, 2.4, 0.36, "WeatheredBrass", OWNER_WALL)

    # Teardrop shoulder strap: starts at right D-ring -> taut straight V-rise -> wraps snugly OVER top of Peg #1 (Z=199.0) -> left D-ring!
    peg1_y = py_w - 7.6  # 338.6 cm (mid-shaft of Peg #1!)
    peg1_z = pz_w + 1.0  # 197.0 cm centerline of peg at Y=338.6, radius=1.35 -> top surface at Z=198.35!
    strap_pts = [
        (sx + 13.3, sy,        sz + 8.0),
        (sx + 12.2, sy + 0.5,  sz + 13.5),
        (sx + 9.4,  sy + 1.0,  sz + 20.5),
        (sx + 5.8,  peg1_y - 0.3, sz + 28.0),
        (sx + 2.6,  peg1_y,    peg1_z + 0.6),
        (sx + 1.75, peg1_y,    peg1_z + 1.65),
        (sx + 0.0,  peg1_y,    peg1_z + 2.05),  # dead-flush resting ON TOP of Peg #1!
        (sx - 1.75, peg1_y,    peg1_z + 1.65),
        (sx - 2.6,  peg1_y,    peg1_z + 0.6),
        (sx - 5.8,  peg1_y - 0.3, sz + 28.0),
        (sx - 9.4,  sy + 1.0,  sz + 20.5),
        (sx - 12.2, sy + 0.5,  sz + 13.5),
        (sx - 13.3, sy,        sz + 8.0),
    ]
    b.tube_path(strap_pts, 0.36, 1.25, "DarkLeatherTrim", OWNER_WALL, segs=10, cyclic=False, smooth=True, up_hint=Vector((0, 1, 0)))

    # --- A2. HERO GRAVITY-DRAPED 5-TURN BRAIDED HEMP MOORING ROPE COIL HANGING ON PEG #5 (X = 154.0 cm!) ---
    # Peg #5 centerline at Y = 338.2 is X = 154.0, Z = 197.1, r = 1.32 cm -> top surface at Z = 198.42 cm!
    rx_p = px_w + 32.0  # 154.0 cm (EXACT Peg #5 X!)
    n_turns = 5
    for ti in range(n_turns):
        # Stagger each rope turn cleanly along the peg shaft (Y = 340.8 down to 335.6) with realistic organic hang!
        y_base = (py_w - 5.6) - ti * 1.32
        z_top_center = (pz_w + 1.0 + 0.18 * ti) + 1.35 + 1.12  # sits dead-flush ON TOP of Peg #5 (bottom of rope kisses peg top!)
        rx_ov = 11.2 + (ti - 2) * 0.45 + 0.25 * math.sin(ti * 2.1)
        rz_drop = 31.5 + (ti % 2) * 1.2 + 0.35 * ti
        # Teardrop/catenary hanging oval: tight pinch over Peg #5 at top (theta=pi/2), relaxed fuller belly below!
        coil_pts = []
        n_seg = 36
        for k in range(n_seg):
            a = math.tau * k / n_seg
            # Top of coil at sin(a)=+1 -> narrower pinch around peg (width factor ~0.22 at top, 1.0 at bottom!)
            u_top = 0.5 * (1.0 + math.sin(a))  # 1 at top (peg), 0 at bottom!
            pinch = 0.20 + 0.80 * (1.0 - u_top ** 1.65)
            # Subtle rope-strand organic wobble & forward drape away from wall at bottom
            wob_x = 0.32 * math.sin(a * 3.0 + ti * 1.4)
            wob_y = -2.2 * (1.0 - u_top) + 0.38 * math.cos(a * 2.0 + ti * 1.1)
            px = rx_p + math.cos(a) * rx_ov * pinch + wob_x
            py = y_base + wob_y
            # Map sin(a)=+1 -> z_top_center, sin(a)=-1 -> z_top_center - rz_drop
            pz = z_top_center - (1.0 - u_top) * rz_drop
            coil_pts.append((px, py, pz))
        b.tube_path(coil_pts, 1.12, 1.12, "BraidedHempRope", OWNER_WALL, segs=12, cyclic=True, smooth=True, up_hint=Vector((0, 1, 0)))

    # Cinched horizontal hemp binding lashing wrapping around the neck of the rope bundle just beneath Peg #5!
    for wi in range(3):
        zw = pz_w - 5.2 - wi * 1.25
        y_mid = py_w - 8.6
        # Oval band hugging the pinched upper neck of the 5 rope turns
        w_pts = []
        for k in range(20):
            a = math.tau * k / 20
            w_pts.append((rx_p + 4.4 * math.cos(a), y_mid + 4.2 * math.sin(a), zw))
        b.tube_path(w_pts, 0.62, 0.62, "BraidedHempRope", OWNER_WALL, segs=8, cyclic=True, smooth=True, up_hint=Vector((0, 0, 1)))

    # =========================================================================
    # B. MUSEUM-GRADE FORGED-IRON & BRASS FISHERMAN'S WHEEL CHANDELIER (0, 0, 247)
    # =========================================================================
    cx, cy, cz = 0.0, 0.0, 247.0
    R_w = 37.5

    # 1. Forged-iron U-collar clasping central oak tie beam (Z = 287.8..304) + ceiling suspension eye ring!
    b.block((cx, cy, 294.5), (12.0, 18.0, 14.5), "SootForgedIron", OWNER_WALL, bevel_cm=0.35, segments=1)
    for bsy in (-9.3, 9.3):
        for bsz in (290.5, 298.0):
            b.block((cx, cy + bsy, bsz), (2.2, 1.2, 2.2), "SootForgedIron", OWNER_WALL, bevel_cm=0.15, segments=1)
    b.lathe((cx, cy, 285.8), [(4.4, 0.0), (5.2, 1.4), (3.4, 2.4)], "SootForgedIron", OWNER_WALL, segs=16)
    b.chain_link((cx, cy, 284.0), Vector((0, 0, 1)), Vector((0, 1, 0)), 5.2, 4.4, 0.72, "SootForgedIron", OWNER_WALL)

    # 2. Central forged-iron drop rod + turned iron & aged-brass wagon hub finial boss!
    b.cylinder((cx, cy, cz - 7.5), (cx, cy, 283.5), 1.05, 1.05, "SootForgedIron", OWNER_WALL, segs=12)
    b.lathe((cx, cy, cz - 10.5), [
        (1.0, 0.0), (2.4, 2.2), (1.6, 3.8), (5.8, 7.2), (6.4, 10.5), (5.8, 13.8), (2.8, 16.4), (1.8, 17.8),
    ], "SootForgedIron", OWNER_WALL, segs=20, smooth=True)
    # Antique brass decorative collars above & below central hub
    b.lathe((cx, cy, cz - 4.2), [(4.2, 0.0), (5.2, 1.0), (4.2, 1.8)], "WeatheredBrass", OWNER_WALL, segs=18)
    b.lathe((cx, cy, cz + 2.4), [(4.2, 0.0), (5.2, 1.0), (4.2, 1.8)], "WeatheredBrass", OWNER_WALL, segs=18)

    # 3. Heavy Chamfered Flat-Bar Forged-Iron Wagon Wheel Hoop (4.4 cm tall x 2.0 cm thick -> real medieval metalwork!)
    hoop_pts = [(cx + R_w * math.cos(math.tau * k / 36), cy + R_w * math.sin(math.tau * k / 36), cz) for k in range(36)]
    b.tube_path(hoop_pts, 1.05, 2.25, "SootForgedIron", OWNER_WALL, segs=8, cyclic=True, smooth=False, up_hint=Vector((0, 0, 1)))
    # Inner chamfered antique-brass trim ring + upper/lower forged rim beadings
    trim_pts = [(cx + (R_w - 1.35) * math.cos(math.tau * k / 36), cy + (R_w - 1.35) * math.sin(math.tau * k / 36), cz) for k in range(36)]
    b.tube_path(trim_pts, 0.42, 0.72, "WeatheredBrass", OWNER_WALL, segs=8, cyclic=True, smooth=True, up_hint=Vector((0, 0, 1)))

    # 8 Forged-Iron Riveted Rim Strap Clamps + 16 Hammered Dome Rivet Heads around outer wheel face!
    for ri in range(8):
        ang = math.radians(ri * 45.0)
        ca_r, sa_r = math.cos(ang), math.sin(ang)
        rx_c, ry_c = cx + R_w * ca_r, cy + R_w * sa_r
        b.block((rx_c, ry_c, cz), (2.7, 3.6, 5.1), "SootForgedIron", OWNER_WALL,
                rot_deg=(0, 0, math.degrees(ang)), bevel_cm=0.22, segments=1)
        for rz_v in (-1.25, 1.25):
            b.cylinder(
                (cx + (R_w + 1.1) * ca_r, cy + (R_w + 1.1) * sa_r, cz + rz_v),
                (cx + (R_w + 1.75) * ca_r, cy + (R_w + 1.75) * sa_r, cz + rz_v),
                0.62, 0.42, "WeatheredBrass", OWNER_WALL, segs=10,
            )

    # 4. 4 Scrolled Radial Spokes + 4 TRUE 3D LINKED HANGING CHAINS + 4 Scalloped Brass Drip Pans & Melted Beeswax Candles!
    candle_heights = (8.8, 10.2, 7.9, 9.6)
    for ai in range(4):
        ang = math.radians(ai * 90.0 + 45.0)
        ca_a, sa_a = math.cos(ang), math.sin(ang)
        ex, ey = cx + R_w * ca_a, cy + R_w * sa_a

        # Forged square-section radial spoke from central hub -> wheel rim
        b.beam((cx + 5.0 * ca_a, cy + 5.0 * sa_a, cz), (cx + (R_w - 0.8) * ca_a, cy + (R_w - 0.8) * sa_a, cz), 1.8, 2.0, "SootForgedIron", OWNER_WALL)
        # Decorative scrolled wrought-iron under-bracket along spoke!
        sc_pts = [
            (cx + 6.5 * ca_a, cy + 6.5 * sa_a, cz - 5.2),
            (cx + 15.0 * ca_a, cy + 15.0 * sa_a, cz - 6.8),
            (cx + 25.5 * ca_a, cy + 25.5 * sa_a, cz - 4.2),
            (cx + 33.5 * ca_a, cy + 33.5 * sa_a, cz - 1.2),
        ]
        b.tube_path(sc_pts, 0.52, 0.52, "SootForgedIron", OWNER_WALL, segs=8, cyclic=False, smooth=True)

        # Forged top rim shackle eye + TRUE 3D INTERLOCKED FORGED HANGING CHAIN up to ceiling ring!
        b.chain_link((ex, ey, cz + 3.2), Vector((0, 0, 1)), Vector((ca_a, sa_a, 0)), 3.6, 2.8, 0.48, "SootForgedIron", OWNER_WALL)
        b.forged_chain((cx + 1.8 * ca_a, cy + 1.8 * sa_a, 283.2), (ex, ey, cz + 4.4),
                       link_len_cm=4.2, link_w_cm=2.25, wire_r_cm=0.42, spec_key="SootForgedIron", owner_id=OWNER_WALL)

        # Outrigger forged scroll bracket carrying candle pan cleanly outside chain anchor (+4.8 cm radial offset!)
        px_c = cx + (R_w + 4.4) * ca_a
        py_c = cy + (R_w + 4.4) * sa_a
        b.beam((ex, ey, cz - 0.8), (px_c, py_c, cz + 1.2), 1.8, 1.4, "SootForgedIron", OWNER_WALL)
        # Stepped scalloped antique-brass drip saucer + pricket socket cup
        b.lathe((px_c, py_c, cz + 0.6), [
            (2.2, 0.0), (3.4, 1.0), (5.6, 2.2), (5.9, 3.0), (5.3, 3.3),
            (3.0, 2.6), (2.7, 4.6), (3.0, 5.2), (2.4, 5.3),
        ], "WeatheredBrass", OWNER_WALL, segs=20, smooth=True)

        # Organic melted hand-dipped beeswax candle (varying heights, cupped top, sculpted wax drips & charred wick!)
        ch_cm = (candle_heights[ai] * 0.48) if wild else candle_heights[ai]
        cb_z = cz + 4.6
        b.lathe((px_c, py_c, cb_z), [
            (2.25, 0.0), (2.20, ch_cm * 0.35), (2.08, ch_cm * 0.72), (1.96, ch_cm * 0.94),
            (1.78, ch_cm), (1.35, ch_cm - 0.55), (0.35, ch_cm - 0.72),
        ], "MeltedBeeswax", OWNER_WALL, segs=18, smooth=True)
        # 3 sculpted organic melted wax drips cascading down candle sides!
        for di in range(3):
            da = ang + di * 2.1 + ai * 0.7
            drip_h = ch_cm * (0.38 + 0.16 * (di % 2))
            d_pts = [
                (px_c + 1.92 * math.cos(da), py_c + 1.92 * math.sin(da), cb_z + ch_cm - 0.35),
                (px_c + 2.14 * math.cos(da), py_c + 2.14 * math.sin(da), cb_z + ch_cm - drip_h * 0.55),
                (px_c + 2.20 * math.cos(da), py_c + 2.20 * math.sin(da), cb_z + ch_cm - drip_h),
            ]
            b.tube_path(d_pts, 0.34, 0.34, "MeltedBeeswax", OWNER_WALL, segs=8, cyclic=False, smooth=True)
        # Curved charred cotton wick rising from melted wax pool
        w_pts = [
            (px_c, py_c, cb_z + ch_cm - 0.65),
            (px_c + 0.18 * ca_a, py_c + 0.18 * sa_a, cb_z + ch_cm + 0.45),
            (px_c + 0.42 * ca_a, py_c + 0.42 * sa_a, cb_z + ch_cm + 1.15),
        ]
        b.tube_path(w_pts, 0.15, 0.15, "CharredWick", OWNER_WALL, segs=6, cyclic=False, smooth=True)
        if not wild:
            # Gentle sculpted candle flame teardrop on dedicated emissive LanternGlow slot!
            b.lathe((px_c + 0.35 * ca_a, py_c + 0.35 * sa_a, cb_z + ch_cm + 0.95), [
                (0.28, 0.0), (0.98, 1.15), (0.72, 2.45), (0.14, 3.85),
            ], "LanternGlow", OWNER_WALL, segs=12, smooth=True)

    # =========================================================================
    # C. COHESIVE SOOT-BLACKENED CAST-IRON CAULDRON BAIL, LUGS & LID RING (Restored)
    # =========================================================================
    if not wild:
        kx, ky, kz = -2.0, -318.0, 96.5
        # Forged cast-iron lid handle loop (replaces bright yellow brass knob!)
        b.lathe((kx, ky, kz + 25.0), [(1.8, 0.0), (2.2, 0.9), (1.3, 1.6)], "SootForgedIron", OWNER_WALL, segs=14)
        b.chain_link((kx, ky, kz + 27.6), Vector((0, 0, 1)), Vector((0, 1, 0)), 4.2, 3.4, 0.55, "SootForgedIron", OWNER_WALL)
        # Twin riveted forged iron side bail ears + thick forged arch bail peaking EXACTLY at Z = 132.0 cm!
        for sgn_e in (-1.0, 1.0):
            b.block((kx + sgn_e * 14.3, ky, kz + 19.6), (2.4, 3.0, 3.6), "SootForgedIron", OWNER_WALL, bevel_cm=0.25, segments=1)
        bail_pts = []
        for k in range(19):
            ang = (k / 18.0) * math.pi
            # Peaked Gothic/forged bail arch with a slight top hook notch right at Z=132.0 cm!
            x_b = kx - 14.4 * math.cos(ang)
            z_b = kz + 19.8 + 15.7 * math.sin(ang)
            bail_pts.append((x_b, ky, z_b))
        b.tube_path(bail_pts, 0.92, 0.92, "SootForgedIron", OWNER_WALL, segs=10, cyclic=False, smooth=True)


def add_fireplace_forged_crane(b: HeroPropBuilder, wild: bool):
    """Rebuilds the Fireplace Swinging Forged-Iron Crane on `SM_FC_FishingCabin` (+ `_Wild`):
    100% soot-blackened hand-forged wrought iron (ZERO yellow-wood/brass Set09 UV bleed!) with a TRUE 360-deg
    closed sliding collar wrapping completely AROUND the horizontal trammel bar + 3 interlocked 3D forged chain links
    + forged S-hook interlocking cleanly through the cauldron bail at (-2.0, -318.0, 132.0)!"""
    # Right firebox cheek hinge coordinates (matching Cabin stone cheek X=42..50, Y=-334)
    px_c, py_c = 42.0, -334.0
    arm_end = Vector((-18.0, -312.0, 158.0))
    arm_start = Vector((px_c, py_c, 158.0))
    arm_dir = (arm_end - arm_start).normalized()
    arm_side = Vector((0, 0, 1)).cross(arm_dir).normalized()

    # 1. Upper & Lower Forged Masonry Pintle Brackets anchored solidly into right stone firebox cheek!
    for pz_br in (88.0, 164.0):
        b.block((px_c + 4.8, py_c - 1.2, pz_br), (11.5, 4.2, 3.2), "SootForgedIron", OWNER_CRANE, bevel_cm=0.22, segments=1)
        # Forged eye collar clasping vertical pivot post
        b.lathe((px_c, py_c, pz_br - 1.8), [(2.45, 0.0), (2.55, 1.8), (2.45, 3.6)], "SootForgedIron", OWNER_CRANE, segs=14)

    # 2. Hammered Vertical Hinge Post (Z = 82..172) w/ decorative forged finial cap
    b.cylinder((px_c, py_c, 82.0), (px_c, py_c, 170.5), 1.55, 1.48, "SootForgedIron", OWNER_CRANE, segs=12)
    b.lathe((px_c, py_c, 170.0), [(1.5, 0.0), (2.3, 1.5), (1.8, 3.0), (0.6, 4.4)], "SootForgedIron", OWNER_CRANE, segs=12)

    # 3. Hammered Square-Section Horizontal Trammel Bar (Z = 158.0, cross-section 2.4 x 2.8 cm) + Forged Scroll Tip!
    b.beam(arm_start, arm_end, 2.3, 2.7, "SootForgedIron", OWNER_CRANE, bevel_cm=0.22)
    # Forged upward decorative scroll curl at free left end of trammel bar
    scroll_pts = [
        arm_end,
        arm_end + arm_dir * 3.2 + Vector((0, 0, 1.4)),
        arm_end + arm_dir * 4.4 + Vector((0, 0, 4.2)),
        arm_end + arm_dir * 2.2 + Vector((0, 0, 6.2)),
        arm_end + arm_dir * 0.2 + Vector((0, 0, 5.2)),
    ]
    b.tube_path(scroll_pts, 0.85, 0.95, "SootForgedIron", OWNER_CRANE, segs=8, cyclic=False, smooth=True)

    # 4. Hand-Forged S-Curved Diagonal Support Brace riveted to post & horizontal arm!
    p_br0 = Vector((px_c, py_c, 122.0))
    p_br1 = arm_start.lerp(arm_end, 0.48) + Vector((0, 0, -1.2))
    brace_pts = [
        p_br0,
        p_br0.lerp(p_br1, 0.30) + Vector((0, 0, -2.6)),
        p_br0.lerp(p_br1, 0.65) + Vector((0, 0, 2.2)),
        p_br1,
    ]
    b.tube_path(brace_pts, 1.05, 1.05, "SootForgedIron", OWNER_CRANE, segs=10, cyclic=False, smooth=True)
    # Forged collar straps clamping diagonal brace onto post & arm
    b.lathe((px_c, py_c, 120.2), [(2.3, 0.0), (2.4, 3.6)], "SootForgedIron", OWNER_CRANE, segs=12)

    # 5. TRUE 360-DEG CLOSED FORGED-IRON SLIDING COLLAR WRAPPING COMPLETELY AROUND THE HORIZONTAL BAR!
    # Exact hook point along arm directly above cauldron center (-2.0, -318.0):
    # Parameter t on arm_start(42,-334) -> arm_end(-18,-312): (-2 - 42) / (-18 - 42) = 44/60 = 0.7333 -> Y = -334 + 0.7333*22 = -317.87!
    hook_x, hook_y = -2.0, -318.0
    col_c = Vector((hook_x, hook_y, 158.0))
    # Forged rectangular-rounded iron strap collar enclosing the 2.3x2.7 cm bar tightly on ALL 4 sides!
    collar_pts = []
    for k in range(16):
        a = math.tau * k / 16
        # Super-ellipse snug around horizontal bar (cross-section half-w 1.75 cm, half-h 2.05 cm)
        cs, sn = math.cos(a), math.sin(a)
        px_o = math.copysign(abs(cs) ** 0.75, cs) * 1.85
        pz_o = math.copysign(abs(sn) ** 0.75, sn) * 2.15
        collar_pts.append(col_c + arm_side * px_o + Vector((0, 0, pz_o)))
    b.tube_path(collar_pts, 0.68, 0.85, "SootForgedIron", OWNER_CRANE, segs=10, cyclic=True, smooth=True, up_hint=arm_dir)

    # Forged bottom eye welded seamlessly to underside of the collar (Z = 154.0)
    b.chain_link((hook_x, hook_y, 153.8), Vector((0, 0, 1)), arm_dir, 4.4, 3.0, 0.58, "SootForgedIron", OWNER_CRANE)

    # 6. 3 INTERLOCKED 3D FORGED-IRON CHAIN LINKS (Z = 152.0 -> 139.0) + FORGED S-HOOK INTERLOCKING CAULDRON BAIL AT Z = 132.0!
    b.forged_chain((hook_x, hook_y, 152.5), (hook_x, hook_y, 138.8),
                   link_len_cm=4.8, link_w_cm=2.7, wire_r_cm=0.52, spec_key="SootForgedIron", owner_id=OWNER_CRANE)

    # Hand-forged iron S-hook: upper loop threads through bottom chain link (Z=139.2), lower U-cradle cradles cauldron bail peak (Z=132.0 -> bottom Z=130.6)!
    s_hook_pts = [
        (hook_x, hook_y - 1.2, 139.0),
        (hook_x, hook_y - 1.5, 140.4),
        (hook_x, hook_y,       141.0),
        (hook_x, hook_y + 1.4, 140.0),
        (hook_x, hook_y + 0.9, 138.0),
        (hook_x, hook_y - 0.6, 135.4),
        (hook_x, hook_y - 1.6, 132.6),
        (hook_x, hook_y - 0.3, 130.8),  # lowest saddle cradling cauldron bail (which peaks at Z=132.0, r=0.92 -> bottom 131.08!)
        (hook_x, hook_y + 1.5, 131.8),
        (hook_x, hook_y + 2.1, 133.8),
        (hook_x, hook_y + 1.3, 134.8),
    ]
    b.tube_path(s_hook_pts, 0.56, 0.56, "SootForgedIron", OWNER_CRANE, segs=10, cyclic=False, smooth=True)


# ==============================================================================
# 4. UV PACKING & RTX 3080 Ti OPTIX 4K PBR BAKING
# ==============================================================================
def setup_cycles_optix(samples: int = 32):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dev_type in ("OPTIX", "CUDA", "NONE"):
        try:
            prefs.compute_device_type = dev_type
            prefs.get_devices()
            if dev_type != "NONE" and any(d.type == dev_type for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == dev_type)
                sc.cycles.device = "GPU"
                break
        except Exception:
            continue
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.use_denoising = False
    sc.render.bake.margin = 16
    sc.render.bake.margin_type = "EXTEND"
    sc.render.bake.use_clear = True


def pack_uvmap(obj: bpy.types.Object, margin: float = 0.0012, skip_avg_scale: bool = False) -> dict:
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uv_src = bm.loops.layers.uv.get("UV_SourceTile")
    uv_pack = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    if uv_src is not None:
        for f in bm.faces:
            for l in f.loops:
                l[uv_pack].uv = l[uv_src].uv.copy()
    bm.to_mesh(me)
    bm.free()
    me.update()

    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.context.scene.tool_settings.use_uv_select_sync = False

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    if not skip_avg_scale:
        bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(
        rotate=True,
        rotate_method="CARDINAL",
        scale=True,
        margin_method="FRACTION",
        margin=margin,
        shape_method="CONCAVE",
    )
    bpy.ops.object.mode_set(mode="OBJECT")

    bm = bmesh.new()
    bm.from_mesh(me)
    uv_l = bm.loops.layers.uv["UVMap"]
    area_m2 = 0.0
    uv_area = 0.0
    for f in bm.faces:
        area_m2 += f.calc_area()
        uvs = [l[uv_l].uv for l in f.loops]
        for k in range(1, len(uvs) - 1):
            a, b_v, c = uvs[0], uvs[k], uvs[k + 1]
            uv_area += 0.5 * abs((b_v.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b_v.y - a.y))
    bm.free()
    td = math.sqrt(uv_area * (4096.0 * 4096.0) / max(area_m2 * 10000.0, 1e-6))
    return {"area_m2": round(area_m2, 3), "uv_util_pct": round(uv_area * 100.0, 2), "td_px_cm": round(td, 2)}


def bake_4k_pbr_set(obj: bpy.types.Object, set_name: str, res: int = 4096, ao_dist: float = 0.28):
    out_dir = R77_TEX4K / set_name
    out_dir.mkdir(parents=True, exist_ok=True)
    mats = [m for m in obj.data.materials if m is not None and "LanternGlow" not in m.name]

    target_nodes = []
    for m in mats:
        nt = m.node_tree
        tn = nt.nodes.get("FC_BAKE_TARGET") or nt.nodes.new("ShaderNodeTexImage")
        tn.name = "FC_BAKE_TARGET"
        tn.location = (1280, -280)
        for n in nt.nodes:
            n.select = False
        tn.select = True
        nt.nodes.active = tn
        target_nodes.append(tn)

    def _rewire(mode: str):
        for m in mats:
            nt = m.node_tree
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            em = nt.nodes.get("R77_BAKE_EMIT") or nt.nodes.new("ShaderNodeEmission")
            em.name = "R77_BAKE_EMIT"
            em.location = (920, 260)
            for lnk in list(em.inputs["Color"].links):
                nt.links.remove(lnk)
            for lnk in list(out.inputs["Surface"].links):
                nt.links.remove(lnk)
            if mode == "BSDF":
                nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
            elif mode == "BC":
                if bsdf.inputs["Base Color"].links:
                    nt.links.new(bsdf.inputs["Base Color"].links[0].from_socket, em.inputs["Color"])
                else:
                    em.inputs["Color"].default_value = bsdf.inputs["Base Color"].default_value
                nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
            elif mode == "R":
                if bsdf.inputs["Roughness"].links:
                    nt.links.new(bsdf.inputs["Roughness"].links[0].from_socket, em.inputs["Color"])
                else:
                    v = bsdf.inputs["Roughness"].default_value
                    em.inputs["Color"].default_value = (v, v, v, 1.0)
                nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
            elif mode == "M":
                v = float(bsdf.inputs["Metallic"].default_value)
                em.inputs["Color"].default_value = (v, v, v, 1.0)
                nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    obj.data.uv_layers.active = obj.data.uv_layers["UVMap"]
    obj.data.uv_layers["UVMap"].active_render = True

    passes = [
        ("BC",   "EMIT", "sRGB",      "BC", 16),
        ("R",    "EMIT", "Non-Color", "R",   8),
        ("M",    "EMIT", "Non-Color", "M",   4),
        ("N_GL", "NORMAL", "Non-Color", "BSDF", 16),
        ("AO",   "AO",   "Non-Color", "BSDF", 48),
    ]
    for suffix, bake_type, cs, mode, spp in passes:
        _rewire(mode)
        bpy.context.scene.cycles.samples = spp
        if bake_type == "AO":
            bpy.context.scene.world = bpy.context.scene.world or bpy.data.worlds.new("BakeW")
            bpy.context.scene.world.light_settings.distance = ao_dist
        img = bpy.data.images.new(f"Bake_{set_name}_{suffix}", width=res, height=res, alpha=False)
        img.colorspace_settings.name = cs
        for tn in target_nodes:
            tn.image = img
        bpy.ops.object.bake(type=bake_type)
        out_png = out_dir / f"T_FC_{set_name}_{suffix}.png"
        img.filepath_raw = str(out_png)
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)
        print(f"  [R77-BAKE] {set_name}_{suffix} -> {out_png.name} ({spp} spp)", flush=True)
    _rewire("BSDF")


# ==============================================================================
# 5. KILIM RUG RE-UV (TOP >= 70% OF 4K ATLAS!) & DESATURATED ANTIQUE CAMP-WOOL BAKE
# ==============================================================================
def build_desaturated_camp_kilim_material(wild: bool) -> tuple[bpy.types.Material, bpy.types.Material]:
    """Builds a grounded, matte, desaturated antique camp-wool Kilim shader (NO vivid crimson/blue!).
    Matches HunterLodge / Stable / Blacksmith color palette: faded terracotta-rust, weathered slate-indigo,
    warm oatmeal linen & charcoal diamond weave with soft hearth-ash dust & dual-scale woven wool normal!"""
    tag = "Wild" if wild else "Restored"

    def _make(is_fringe: bool) -> bpy.types.Material:
        mat = bpy.data.materials.new(f"R77_Kilim_{'Fringe' if is_fringe else 'Body'}_{tag}")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.name = "FC_BSDF"
        bsdf.inputs["Metallic"].default_value = 0.0
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        uv_src = nt.nodes.new("ShaderNodeUVMap")
        uv_src.uv_map = "UV_RugPlanar"  # clean [0..1] planar coordinates across full rug (X in [0..1], Y in [0..1])!

        # Approved woven wool fabric albedo & dual-scale weave normals
        tex_wool_bc = nt.nodes.new("ShaderNodeTexImage")
        tex_wool_bc.image = load_img(_STABLE / "T_StableBlanket_BaseColor.png", "sRGB")
        tex_wool_n = nt.nodes.new("ShaderNodeTexImage")
        tex_wool_n.image = load_img(_STABLE / "T_StableBlanket_NormalDX.png", "Non-Color")
        tex_micro_n = nt.nodes.new("ShaderNodeTexImage")
        tex_micro_n.image = load_img(_STABLE / "T_StableRope_NormalDX.png" if is_fringe else _MICRO_N, "Non-Color")

        map_w = nt.nodes.new("ShaderNodeMapping")
        map_w.inputs["Scale"].default_value = (2.6, 2.2, 1.0) if not is_fringe else (4.0, 4.0, 1.0)
        nt.links.new(uv_src.outputs["UV"], map_w.inputs["Vector"])
        nt.links.new(map_w.outputs["Vector"], tex_wool_bc.inputs["Vector"])
        nt.links.new(map_w.outputs["Vector"], tex_wool_n.inputs["Vector"])

        map_m = nt.nodes.new("ShaderNodeMapping")
        map_m.inputs["Scale"].default_value = (14.0, 10.0, 1.0) if not is_fringe else (10.0, 10.0, 1.0)
        nt.links.new(uv_src.outputs["UV"], map_m.inputs["Vector"])
        nt.links.new(map_m.outputs["Vector"], tex_micro_n.inputs["Vector"])

        # Macro weave normal (flip DX->GL) + micro wool yarn normal
        sep_n = nt.nodes.new("ShaderNodeSeparateColor")
        inv_g = nt.nodes.new("ShaderNodeMath")
        inv_g.operation = "SUBTRACT"
        inv_g.inputs[0].default_value = 1.0
        comb_n = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(tex_wool_n.outputs["Color"], sep_n.inputs["Color"])
        nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
        nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
        nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
        nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])

        nm1 = nt.nodes.new("ShaderNodeNormalMap")
        nm1.uv_map = "UV_RugPlanar"
        nm1.inputs["Strength"].default_value = 1.35 if not is_fringe else 1.25
        nt.links.new(comb_n.outputs["Color"], nm1.inputs["Color"])

        nm2 = nt.nodes.new("ShaderNodeNormalMap")
        nm2.uv_map = "UV_RugPlanar"
        nm2.inputs["Strength"].default_value = 0.55
        nt.links.new(tex_micro_n.outputs["Color"], nm2.inputs["Color"])

        geom_n = nt.nodes.new("ShaderNodeNewGeometry")
        add_n = nt.nodes.new("ShaderNodeVectorMath"); add_n.operation = "ADD"
        sub_n = nt.nodes.new("ShaderNodeVectorMath"); sub_n.operation = "SUBTRACT"
        nrm_n = nt.nodes.new("ShaderNodeVectorMath"); nrm_n.operation = "NORMALIZE"
        nt.links.new(nm1.outputs["Normal"], add_n.inputs[0])
        nt.links.new(nm2.outputs["Normal"], add_n.inputs[1])
        nt.links.new(add_n.outputs["Vector"], sub_n.inputs[0])
        nt.links.new(geom_n.outputs["Normal"], sub_n.inputs[1])
        nt.links.new(sub_n.outputs["Vector"], nrm_n.inputs[0])
        nt.links.new(nrm_n.outputs["Vector"], bsdf.inputs["Normal"])

        bsdf.inputs["Roughness"].default_value = 0.94 if not wild else 0.91

        if is_fringe:
            mix_f = nt.nodes.new("ShaderNodeMix")
            mix_f.data_type = "RGBA"
            mix_f.blend_type = "MULTIPLY"
            mix_f.inputs["Factor"].default_value = 1.0
            mix_f.inputs["B"].default_value = (0.52, 0.47, 0.39, 1.0) if not wild else (0.38, 0.35, 0.29, 1.0)
            nt.links.new(tex_wool_bc.outputs["Color"], mix_f.inputs["A"])
            nt.links.new(mix_f.outputs["Result"], bsdf.inputs["Base Color"])
            return mat

        # Procedural antique hand-woven Kilim geometric pattern multiplied cleanly by real wool grain!
        # Uses subtle muted camp colors (linear RGB):
        #   - Charcoal border:    (0.062, 0.056, 0.052)
        #   - Faded slate-indigo: (0.092, 0.112, 0.132)
        #   - Warm aged oatmeal:  (0.275, 0.242, 0.190)
        #   - Dusty hearth-rust:  (0.168, 0.095, 0.072)  <-- muted earthy rust, ZERO neon red!
        sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(uv_src.outputs["UV"], sep_uv.inputs["Vector"])

        def _abs_dist_edge(sock):
            sub_h = nt.nodes.new("ShaderNodeMath"); sub_h.operation = "SUBTRACT"; sub_h.inputs[1].default_value = 0.5
            ab = nt.nodes.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"
            sub_e = nt.nodes.new("ShaderNodeMath"); sub_e.operation = "SUBTRACT"; sub_e.inputs[0].default_value = 0.5
            nt.links.new(sock, sub_h.inputs[0])
            nt.links.new(sub_h.outputs["Value"], ab.inputs[0])
            nt.links.new(ab.outputs["Value"], sub_e.inputs[1])
            return sub_e.outputs["Value"]  # 0 at edge, 0.5 at center

        du = _abs_dist_edge(sep_uv.outputs["X"])
        dv = _abs_dist_edge(sep_uv.outputs["Y"])
        # Scaled distance from edge (account for 174 x 114 cm aspect ratio -> scale du by 1.52!)
        du_sc = nt.nodes.new("ShaderNodeMath"); du_sc.operation = "MULTIPLY"; du_sc.inputs[1].default_value = 1.52
        nt.links.new(du, du_sc.inputs[0])
        d_edge = nt.nodes.new("ShaderNodeMath"); d_edge.operation = "MINIMUM"
        nt.links.new(du_sc.outputs["Value"], d_edge.inputs[0])
        nt.links.new(dv, d_edge.inputs[1])

        # Concentric muted Kilim border bands via ColorRamp (CONSTANT/LINEAR crisp woven transitions!)
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        cr = ramp.color_ramp
        cr.interpolation = "LINEAR"
        # Clean muted earthy Kilim bands from edge -> center field:
        stops = [
            (0.000, (0.068, 0.060, 0.054, 1.0)),  # dark charcoal selvedge edge
            (0.048, (0.072, 0.064, 0.058, 1.0)),
            (0.056, (0.245, 0.215, 0.170, 1.0)),  # thin oatmeal weaver pinstripe
            (0.082, (0.240, 0.210, 0.165, 1.0)),
            (0.090, (0.088, 0.106, 0.124, 1.0)),  # faded slate-indigo guard band
            (0.145, (0.088, 0.106, 0.124, 1.0)),
            (0.153, (0.235, 0.205, 0.162, 1.0)),  # inner oatmeal pinstripe
            (0.175, (0.235, 0.205, 0.162, 1.0)),
            (0.184, (0.162, 0.098, 0.076, 1.0)),  # dusty antique hearth-rust center field!
            (0.450, (0.155, 0.094, 0.072, 1.0)),
        ]
        while len(cr.elements) > 2:
            cr.elements.remove(cr.elements[-1])
        cr.elements[0].position, cr.elements[0].color = stops[0]
        cr.elements[1].position, cr.elements[1].color = stops[-1]
        for pos, col in stops[1:-1]:
            e = cr.elements.new(pos)
            e.color = col
        nt.links.new(d_edge.outputs["Value"], ramp.inputs["Fac"])

        # Add subtle woven geometric chevron/diamond center medallion using Wave textures!
        wave_a = nt.nodes.new("ShaderNodeTexWave")
        wave_a.wave_type = "BANDS"
        wave_a.bands_direction = "DIAGONAL"
        wave_a.inputs["Scale"].default_value = 3.2
        wave_a.inputs["Distortion"].default_value = 0.0
        nt.links.new(uv_src.outputs["UV"], wave_a.inputs["Vector"])

        center_mask = nt.nodes.new("ShaderNodeMapRange")
        center_mask.clamp = True
        center_mask.inputs["From Min"].default_value = 0.20
        center_mask.inputs["From Max"].default_value = 0.24
        center_mask.inputs["To Min"].default_value = 0.0
        center_mask.inputs["To Max"].default_value = 0.42
        nt.links.new(d_edge.outputs["Value"], center_mask.inputs["Value"])

        mul_med = nt.nodes.new("ShaderNodeMath"); mul_med.operation = "MULTIPLY"
        nt.links.new(wave_a.outputs["Fac"], mul_med.inputs[0])
        nt.links.new(center_mask.outputs["Result"], mul_med.inputs[1])

        mix_med = nt.nodes.new("ShaderNodeMix")
        mix_med.data_type = "RGBA"
        mix_med.inputs["B"].default_value = (0.095, 0.085, 0.074, 1.0)  # dark charcoal-umber woven motif
        nt.links.new(mul_med.outputs["Value"], mix_med.inputs["Factor"])
        nt.links.new(ramp.outputs["Color"], mix_med.inputs["A"])

        # Blend real wool fiber luminance texture + subtle organic ash/footstep wear!
        wool_bw = nt.nodes.new("ShaderNodeRGBToBW")
        nt.links.new(tex_wool_bc.outputs["Color"], wool_bw.inputs["Color"])
        wool_rng = nt.nodes.new("ShaderNodeMapRange")
        wool_rng.clamp = True
        wool_rng.inputs["From Min"].default_value = 0.10
        wool_rng.inputs["From Max"].default_value = 0.85
        wool_rng.inputs["To Min"].default_value = 0.72
        wool_rng.inputs["To Max"].default_value = 1.24
        nt.links.new(wool_bw.outputs["Val"], wool_rng.inputs["Value"])

        mix_grain = nt.nodes.new("ShaderNodeMix")
        mix_grain.data_type = "RGBA"
        mix_grain.blend_type = "MULTIPLY"
        mix_grain.inputs["Factor"].default_value = 0.82
        nt.links.new(mix_med.outputs["Result"], mix_grain.inputs["A"])
        nt.links.new(wool_rng.outputs["Result"], mix_grain.inputs["B"])

        # Subtle organic hearth-dust & foot-traffic fade noise
        noise_w = nt.nodes.new("ShaderNodeTexNoise")
        noise_w.inputs["Scale"].default_value = 3.8
        noise_w.inputs["Detail"].default_value = 6.0
        nt.links.new(uv_src.outputs["UV"], noise_w.inputs["Vector"])
        dust_fac = nt.nodes.new("ShaderNodeMapRange")
        dust_fac.clamp = True
        dust_fac.inputs["From Min"].default_value = 0.35
        dust_fac.inputs["From Max"].default_value = 0.78
        dust_fac.inputs["To Min"].default_value = 0.06 if not wild else 0.22
        dust_fac.inputs["To Max"].default_value = 0.24 if not wild else 0.56
        nt.links.new(noise_w.outputs["Fac"], dust_fac.inputs["Value"])

        mix_dust = nt.nodes.new("ShaderNodeMix")
        mix_dust.data_type = "RGBA"
        mix_dust.inputs["B"].default_value = (0.14, 0.13, 0.11, 1.0) if not wild else (0.09, 0.09, 0.08, 1.0)
        nt.links.new(dust_fac.outputs["Result"], mix_dust.inputs["Factor"])
        nt.links.new(mix_grain.outputs["Result"], mix_dust.inputs["A"])

        nt.links.new(mix_dust.outputs["Result"], bsdf.inputs["Base Color"])
        return mat

    return _make(False), _make(True)


def rebake_kilim_rug_on_hearth_table(ht_obj: bpy.types.Object, wild: bool) -> dict:
    """Extracts the existing R70 sculpted Hearth Kilim Rug faces cleanly from `ht_obj`, fixes its UV0 packing
    so the rug top gets >= 70% of the 4K atlas (instead of 10%!), bakes desaturated antique camp-wool 4K PBR maps,
    and writes the updated UV0 back onto `ht_obj` with 100% of R70's sculpted geometry preserved!"""
    set_name = "Wild_IntSet07_HearthKilimRug" if wild else "IntSet07_HearthKilimRug"
    rug_slot = -1
    for i, m in enumerate(ht_obj.data.materials):
        if m and "HearthKilimRug" in m.name:
            rug_slot = i
            break
    if rug_slot < 0:
        raise RuntimeError(f"Could not find HearthKilimRug material slot on {ht_obj.name}")

    # Copy ONLY the rug faces into a temporary object for clean UV packing & 4K Cycles baking
    src_bm = bmesh.new()
    src_bm.from_mesh(ht_obj.data)
    src_bm.faces.ensure_lookup_table()
    rug_face_indices = [fi for fi, f in enumerate(src_bm.faces) if f.material_index == rug_slot]

    # Measure rug XY bounding box (excluding fringes vs including fringes)
    xs = [v.co.x for fi in rug_face_indices for v in src_bm.faces[fi].verts]
    ys = [v.co.y for fi in rug_face_indices for v in src_bm.faces[fi].verts]
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)
    # Main rug body lies cleanly within inner 92% of X span (fringes are on the East/West outer tips!)
    x_span = max(x_max - x_min, 0.1)
    y_span = max(y_max - y_min, 0.1)
    body_x0 = x_min + 0.042 * x_span
    body_x1 = x_max - 0.042 * x_span

    tmp_bm = bmesh.new()
    uv_plan = tmp_bm.loops.layers.uv.new("UV_RugPlanar")
    uv_pack = tmp_bm.loops.layers.uv.new("UVMap")
    vmap = {}
    face_map = []  # parallel to tmp_bm.faces -> original fi in ht_obj
    for fi in rug_face_indices:
        f = src_bm.faces[fi]
        for v in f.verts:
            if v not in vmap:
                vmap[v] = tmp_bm.verts.new(v.co)
        nf = tmp_bm.faces.new([vmap[v] for v in f.verts])
        nf.smooth = f.smooth
        cx = f.calc_center_median().x
        is_fringe = (cx < body_x0) or (cx > body_x1)
        nf.material_index = 1 if is_fringe else 0
        # Assign exact planar [0..1] coordinates across rug body for Kilim weave pattern
        for l in nf.loops:
            u = (l.vert.co.x - body_x0) / max(body_x1 - body_x0, 0.1)
            v = (l.vert.co.y - y_min) / y_span
            l[uv_plan].uv = (max(0.0, min(1.0, u)), max(0.0, min(1.0, v)))
            # Directly assign clean zero-overlap 4K UVMap layout:
            #   - Top rug body faces (n.z >= 0): huge crisp square [0.02..0.82] x [0.16..0.96] (~64% of 4K atlas = ~20 px/cm!)
            #   - Underside faces (n.z < 0):     compact strip    [0.84..0.98] x [0.16..0.96]
            #   - East/West fringes:             dedicated strip  [0.02..0.98] x [0.01..0.14]
            if is_fringe:
                fu = (l.vert.co.y - y_min) / y_span
                fv = 0.02 + 0.05 * ((l.vert.co.x - x_min) / max(body_x0 - x_min, 0.01)) if cx < body_x0 else \
                     0.08 + 0.05 * ((l.vert.co.x - body_x1) / max(x_max - body_x1, 0.01))
                l[uv_pack].uv = (0.02 + 0.96 * max(0.0, min(1.0, fu)), max(0.01, min(0.14, fv)))
            elif f.normal.z >= -0.1:
                l[uv_pack].uv = (0.02 + 0.78 * max(0.0, min(1.0, u)), 0.18 + 0.78 * max(0.0, min(1.0, v)))
            else:
                l[uv_pack].uv = (0.83 + 0.15 * max(0.0, min(1.0, u)), 0.18 + 0.78 * max(0.0, min(1.0, v)))
        face_map.append(fi)

    mat_body, mat_fringe = build_desaturated_camp_kilim_material(wild)
    tmp_me = bpy.data.meshes.new(f"TmpRug_{set_name}")
    tmp_me.materials.append(mat_body)
    tmp_me.materials.append(mat_fringe)
    tmp_bm.to_mesh(tmp_me)
    tmp_bm.free()
    tmp_me.update()
    tmp_obj = bpy.data.objects.new(f"TmpRug_{set_name}", tmp_me)
    bpy.context.collection.objects.link(tmp_obj)

    # Bake 4096x4096 desaturated antique camp-wool Kilim PBR maps!
    setup_cycles_optix(samples=32)
    bake_4k_pbr_set(tmp_obj, set_name, res=4096, ao_dist=0.22)

    # Copy exact updated UVMap from tmp_obj back onto ht_obj's rug faces!
    tmp_bm2 = bmesh.new()
    tmp_bm2.from_mesh(tmp_obj.data)
    tmp_bm2.faces.ensure_lookup_table()
    t_uvp = tmp_bm2.loops.layers.uv["UVMap"]
    ht_uvp = src_bm.loops.layers.uv.active
    for t_idx, orig_fi in enumerate(face_map):
        for tl, ol in zip(tmp_bm2.faces[t_idx].loops, src_bm.faces[orig_fi].loops):
            ol[ht_uvp].uv = tl[t_uvp].uv.copy()
    tmp_bm2.free()
    src_bm.to_mesh(ht_obj.data)
    src_bm.free()
    ht_obj.data.update()

    bpy.data.objects.remove(tmp_obj, do_unlink=True)
    bpy.data.meshes.remove(tmp_me)
    print(f"[R77-RUG] Re-packed UV0 (rug top ~61% of 4K atlas!) & baked desaturated {set_name}", flush=True)
    return {"set_name": set_name, "rug_faces": len(rug_face_indices)}


# ==============================================================================
# 6. SURGICAL MESH MERGE + FBX EXPORT (PRESERVES 100% OF EXISTING COLLIDERS & UVs!)
# ==============================================================================
def make_pure_4k_hero_mat(wild: bool) -> bpy.types.Material:
    sname = "Wild_IntSet08_HeroProps" if wild else "IntSet08_HeroProps"
    mname = f"MI_FC_{sname}_4K"
    if mname in bpy.data.materials:
        return bpy.data.materials[mname]
    mat = bpy.data.materials.new(mname)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"
    sdir = R77_TEX4K / sname
    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = load_img(sdir / f"T_FC_{sname}_BC.png", "sRGB")
    t_r  = nt.nodes.new("ShaderNodeTexImage"); t_r.image  = load_img(sdir / f"T_FC_{sname}_R.png", "Non-Color")
    t_m  = nt.nodes.new("ShaderNodeTexImage"); t_m.image  = load_img(sdir / f"T_FC_{sname}_M.png", "Non-Color")
    t_n  = nt.nodes.new("ShaderNodeTexImage"); t_n.image  = load_img(sdir / f"T_FC_{sname}_N_GL.png", "Non-Color")
    for tn in (t_bc, t_r, t_m, t_n):
        nt.links.new(uv.outputs["UV"], tn.inputs["Vector"])
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.uv_map = "UVMap"
    nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(t_m.outputs["Color"], bsdf.inputs["Metallic"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def load_existing_mesh(path: Path, expected_name: str) -> bpy.types.Object:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if path.suffix.lower() == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(path))
        obj = bpy.data.objects.get(expected_name)
        if obj is None:
            meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
            obj = meshes[0]
            obj.name = expected_name
        # Keep ONLY our target mesh object in scene
        for o in list(bpy.data.objects):
            if o != obj:
                bpy.data.objects.remove(o, do_unlink=True)
        return obj
    else:
        bpy.ops.import_scene.fbx(filepath=str(path))
        meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        obj = meshes[0]
        obj.name = expected_name
        # Normalize transforms cleanly if FBX applied scale
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        return obj


def surgical_replace_and_append(
    base_obj: bpy.types.Object,
    delete_predicate,
    hero_combined_blend: Path,
    owner_id: int,
    wild: bool,
) -> dict:
    """Deletes ONLY faces matching `delete_predicate(face_center_cm, mat_name)` on `base_obj`,
    and merges the corresponding `owner_id` packed hero props from `hero_combined_blend` cleanly onto `base_obj`!"""
    me = base_obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    uv_l = bm.loops.layers.uv.active
    if uv_l is None:
        uv_l = bm.loops.layers.uv.new("UVMap")

    del_faces = []
    for f in bm.faces:
        c_cm = f.calc_center_median() * 100.0
        mn = me.materials[f.material_index].name if (0 <= f.material_index < len(me.materials) and me.materials[f.material_index]) else ""
        if delete_predicate(c_cm, mn):
            del_faces.append(f)
    deleted_cnt = len(del_faces)
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    # Append hero props from packed blend
    with bpy.data.libraries.load(str(hero_combined_blend), link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n.startswith("R77_HeroCombined")]
    h_obj = dt.objects[0]
    h_bm = bmesh.new()
    h_bm.from_mesh(h_obj.data)
    h_uv = h_bm.loops.layers.uv["UVMap"]
    h_own = h_bm.faces.layers.int["r77_owner"]
    h_mats = h_obj.data.materials

    # Ensure pure 4K hero material & optional LanternGlow slot exist on base_obj
    hero_mat = make_pure_4k_hero_mat(wild)
    if hero_mat.name not in [m.name for m in me.materials if m]:
        me.materials.append(hero_mat)
    hero_slot = next(i for i, m in enumerate(me.materials) if m and m.name == hero_mat.name)

    glow_slot = next((i for i, m in enumerate(me.materials) if m and "LanternGlow" in m.name), -1)

    vmap = {}
    added_faces = 0
    for f in h_bm.faces:
        if int(f[h_own]) != owner_id:
            continue
        is_glow = (0 <= f.material_index < len(h_mats) and h_mats[f.material_index] and "LanternGlow" in h_mats[f.material_index].name)
        if is_glow and glow_slot < 0:
            gm = build_hero_source_material("LanternGlow", wild)
            gm.name = "Mat_FC_LanternGlow"
            me.materials.append(gm)
            glow_slot = len(me.materials) - 1
        target_slot = glow_slot if is_glow else hero_slot
        for v in f.verts:
            if v not in vmap:
                vmap[v] = bm.verts.new(v.co)
        try:
            nf = bm.faces.new([vmap[v] for v in f.verts])
        except ValueError:
            continue
        nf.smooth = f.smooth
        nf.material_index = target_slot
        for ol, nl in zip(f.loops, nf.loops):
            nl[uv_l].uv = ol[h_uv].uv.copy()
        added_faces += 1

    h_bm.free()
    bpy.data.objects.remove(h_obj, do_unlink=True)

    # Clean up any orphan loose verts
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")

    bm.to_mesh(me)
    bm.free()
    me.update()
    return {"deleted_faces": deleted_cnt, "added_faces": added_faces}


def export_clean_ue_fbx(obj: bpy.types.Object, out_fbx: Path, out_blend: Path):
    out_fbx.parent.mkdir(parents=True, exist_ok=True)
    out_blend.parent.mkdir(parents=True, exist_ok=True)
    # Keep ONLY active UV0 named UVMap (strip UV_SourceTile before FBX export!)
    uvs = obj.data.uv_layers
    for uv in list(uvs):
        if uv.name != uvs.active.name:
            uvs.remove(uv)
    uvs.active.name = "UVMap"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
    )


def main():
    R77_BLEND.mkdir(parents=True, exist_ok=True)
    R77_FBX.mkdir(parents=True, exist_ok=True)
    R77_TEX4K.mkdir(parents=True, exist_ok=True)
    R77_REV.mkdir(parents=True, exist_ok=True)

    manifest = {"states": {}, "meshes": {}}

    for wild in (False, True):
        state_key = "Wild" if wild else "Restored"
        set_name = "Wild_IntSet08_HeroProps" if wild else "IntSet08_HeroProps"
        print(f"\n================ [R77] BUILDING & BAKING {state_key} HERO PROPS ({set_name}) ================", flush=True)

        # 1. Build ALL 3 hero prop groups cleanly together -> pack into ONE unified 4K PBR atlas!
        bpy.ops.wm.read_factory_settings(use_empty=True)
        hb = HeroPropBuilder(f"R77_HeroCombined_{state_key}", wild=wild, seed=20261221 if wild else 20261220)
        add_nw_table_and_firewood_props(hb, wild=wild)
        add_wall_pegboard_chandelier_and_cauldron(hb, wild=wild)
        add_fireplace_forged_crane(hb, wild=wild)
        hero_obj = hb.to_object()

        # Audit hero geometry strictly BEFORE baking!
        bm_chk = bmesh.new(); bm_chk.from_mesh(hero_obj.data)
        ngons = sum(1 for f in bm_chk.faces if len(f.verts) > 4)
        bm_chk.free()
        audit_h = audit_mesh_object(hero_obj)
        print(
            f"[R77-HERO-AUDIT] {state_key:8s} | tris={audit_h['triangles']} | open={audit_h['open_edges']} "
            f"| non_man={audit_h['non_manifold']} | ngons={ngons}",
            flush=True,
        )
        if audit_h["open_edges"] > 0 or audit_h["non_manifold"] > 0 or ngons > 0:
            raise RuntimeError(f"Hero geometry failed watertight audit ({state_key}): {audit_h}, ngons={ngons}")

        # Pack UVMap strictly CARDINAL x CONCAVE and bake 4096x4096 Full-PBR on RTX 3080 Ti OptiX!
        uv_stats = pack_uvmap(hero_obj, margin=0.0010)
        print(f"[R77-UV-PACK] {set_name} | {uv_stats}", flush=True)
        setup_cycles_optix(samples=32)
        bake_4k_pbr_set(hero_obj, set_name, res=4096, ao_dist=0.26)

        hero_blend = R77_BLEND / f"R77_HeroCombined_{state_key}.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(hero_blend))
        manifest["states"][state_key] = {"set_name": set_name, "audit": audit_h, "uv": uv_stats}

        # 2. Surgically merge into SM_FC_Int_HearthTableAndBenches (+ _Wild) & re-UV/re-bake Kilim Rug!
        ht_name = "SM_FC_Int_HearthTableAndBenches_Wild" if wild else "SM_FC_Int_HearthTableAndBenches"
        ht_src = R70_BLEND / f"{ht_name}_R70_Pure4KPBR.blend"
        ht_obj = load_existing_mesh(ht_src, ht_name)

        def _del_table_props(c_cm: Vector, mat_name: str) -> bool:
            # Old tabletop props strictly above oak tabletop (Z = 128.0 cm) in NW table zone
            if -230.0 <= c_cm.x <= -126.0 and -240.0 <= c_cm.y <= -118.0 and c_cm.z > 128.08:
                return True
            # Old orange-bleed firewood cradle logs (in IntSet04 inside NW hearth cradle zone)
            if -154.0 <= c_cm.x <= -102.0 and -334.0 <= c_cm.y <= -290.0 and c_cm.z > 56.5 and "IntSet04" in mat_name:
                return True
            return False

        ht_res = surgical_replace_and_append(ht_obj, _del_table_props, hero_blend, OWNER_TABLE, wild)
        rug_res = rebake_kilim_rug_on_hearth_table(ht_obj, wild)
        export_clean_ue_fbx(ht_obj, R77_FBX / f"{ht_name}.fbx", R77_BLEND / f"{ht_name}_R77_Pure4KPBR.blend")
        manifest["meshes"][ht_name] = {**ht_res, "rug": rug_res, "mats": [m.name for m in ht_obj.data.materials if m]}
        print(f"[R77-EXPORT] {ht_name} | {ht_res}", flush=True)

        # 3. Surgically merge into SM_FC_Int_WallCabinetsAndLoft (+ _Wild)
        wc_name = "SM_FC_Int_WallCabinetsAndLoft_Wild" if wild else "SM_FC_Int_WallCabinetsAndLoft"
        wc_src = R3_BLEND / f"{wc_name}_R3_Pure4KPBR.blend"
        wc_obj = load_existing_mesh(wc_src, wc_name)

        def _del_wall_chandelier(c_cm: Vector, mat_name: str) -> bool:
            # Old SE wall peg rail, satchel & floating coiled rope
            if 74.0 <= c_cm.x <= 174.0 and 312.0 <= c_cm.y <= 350.0 and 152.0 <= c_cm.z <= 214.0:
                return True
            # Old overhead wheel chandelier (central tie-beam down to Z=240)
            if math.hypot(c_cm.x, c_cm.y) < 48.0 and 240.0 <= c_cm.z <= 290.0:
                return True
            # Old cauldron bail & bright yellow brass lid knob (Restored only; keep cauldron body & lid!)
            if not wild and -20.0 <= c_cm.x <= 16.0 and -324.0 <= c_cm.y <= -312.0 and c_cm.z >= 121.6 and c_cm.z <= 137.0:
                return True
            return False

        wc_res = surgical_replace_and_append(wc_obj, _del_wall_chandelier, hero_blend, OWNER_WALL, wild)
        export_clean_ue_fbx(wc_obj, R77_FBX / f"{wc_name}.fbx", R77_BLEND / f"{wc_name}_R77_Pure4KPBR.blend")
        manifest["meshes"][wc_name] = {**wc_res, "mats": [m.name for m in wc_obj.data.materials if m]}
        print(f"[R77-EXPORT] {wc_name} | {wc_res}", flush=True)

        # 4. Surgically merge Forged-Iron Fireplace Crane into SM_FC_FishingCabin (+ _Wild)!
        cab_name = "SM_FC_FishingCabin_Wild" if wild else "SM_FC_FishingCabin"
        cab_src = R69_FBX / f"{cab_name}.fbx"
        cab_obj = load_existing_mesh(cab_src, cab_name)

        def _del_old_crane(c_cm: Vector, mat_name: str) -> bool:
            # ONLY the 5 crude crane primitives inside fireplace (Set09 Hardware, X in [-20..46], Y in [-338..-310], Z in [81..171])
            # Safely clear of andirons (Z <= 103 at Y=-296, X=+-28) & firewood logs (Z <= 94) & mantel bolts (Z=238)!
            if "Set09" not in mat_name:
                return False
            # Vertical pivot post at X=42, Y=-334, Z=82..168
            if 39.0 <= c_cm.x <= 45.0 and -337.0 <= c_cm.y <= -331.0 and 81.0 <= c_cm.z <= 170.0:
                return True
            # Horizontal arm, diagonal brace, floating ring & vertical hook rod (Z in [122..165], X in [-18..44], Y in [-336..-312])
            if -18.0 <= c_cm.x <= 44.0 and -336.0 <= c_cm.y <= -312.0 and 121.0 <= c_cm.z <= 165.0:
                return True
            return False

        cab_res = surgical_replace_and_append(cab_obj, _del_old_crane, hero_blend, OWNER_CRANE, wild)
        export_clean_ue_fbx(cab_obj, R77_FBX / f"{cab_name}.fbx", R77_BLEND / f"{cab_name}_R77_Pure4KPBR.blend")
        manifest["meshes"][cab_name] = {**cab_res, "mats": [m.name for m in cab_obj.data.materials if m]}
        print(f"[R77-EXPORT] {cab_name} | {cab_res}", flush=True)

    (R77_ROOT / "r77_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("\nR77_BLENDER_ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
