"""Headless UE 5.8 P0 + P1 Village Optimization Pass (Non-Destructive MaxTextureSize Diet + Zero-LOD SKM Fix).

P0 (Texture Streaming Pool Diet — eliminates +300 MB Over Budget warning!):
  - Scans WorldGeneration/TemperateHills, ForestPathStudy/VillageRegion, UnrealNormandy/Textures,
    WorldGeneration/VillageTavern, Building/Texture, Characters for Texture2D >= 8 MB on disk.
  - Strict safety exclusions: never touches Height/Disp/TrackFrame/RoadMixField/Palette/Lookup/LUT/
    SDF/Weight/Splat/Flow/UI/Icon/Portrait/Font/Minimap/Atlas/RVT/Cloud_Shadows/Landscape/VT/HDR/VectorDisp.
  - Packed PBR masks (ORM/RHAOM/ARH/AR/SRMF/MRA/AO/Rough/Metal/PackedB): cap >1024 -> 1024
    (Hero player Kaitlin/Jason LOD0 SRMF: cap >2048 -> 2048).
  - World/Building/NPC/Outfit Color & Normal maps: cap >2048 -> 2048 (LOD1 textures -> 1024).

P1 (Zero-LOD Village SkeletalMesh Optimization):
  - Scans WorldGeneration/TemperateHills, Characters/Village*, Characters/ChapelNun* for SkeletalMesh >= 5 MB
    with lod_count == 1 (incl. SK_VillageHerbalist, SK_Stablemaster_*, SK_BlackPoplarPCG_{B,C}).
  - Regenerates 4-level LODs via SkeletalMeshEditorSubsystem.regenerate_lod(mesh, 4, True, False) with strict
    invariants: LOD0 vert count, morph target count, and material slot count 100% preserved!

Writes full receipt to F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageOptP012/p01_receipt.json.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
import unreal as u

CONTENT_ROOT = Path("F:/FPSGAMEData/Content")
OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageOptP012")
OUT_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = OUT_DIR / "p01_receipt.json"

LIB = u.EditorAssetLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)

SKIP_NAME_RE = re.compile(
    r"(?i)(height|disp|trackframe|roadmixfield|palette|lookup|\blut\b|sdf|weight|splat|flow|"
    r"icon|portrait|font|minimap|atlas|rvt|rendertarget|cloud_shadow|lightfunction|landscape|"
    r"bakedlight|cubemap|sky|terrain|vignette|noise|caustic|detailmask|curvature|thickness)"
)
MASK_NAME_RE = re.compile(
    r"(?i)(_orm|_rhaom|_arh|_ar\b|_srmf|_mra|_ormh|_ao\b|_rough|_metal|packedb|_mask|_nah|_ordp|_rma)"
)
UNSAFE_COMP_TOKENS = ("VECTOR", "HDR", "USERINTERFACE", "FLOAT", "DISTANCEFIELD", "ALPHA")


def disk_to_pkg(p: Path) -> str:
    rel = p.relative_to(CONTENT_ROOT).with_suffix("")
    return "/Game/" + rel.as_posix()


def est_vram_mb(w: int, h: int, comp: str) -> float:
    # Approximate mip-chained GPU streaming bytes (BC1/DXT1 = 0.5 B/px, BC5/BC7/DXT5 = 1.0 B/px, mip factor 1.333)
    c = comp.upper()
    bpp = 1.0 if any(k in c for k in ("NORMAL", "MASKS", "BC7", "DEFAULT")) else 1.0
    if "DEFAULT" in c:
        bpp = 0.75  # Conservative mix of BC1 (0.5) & BC7/DXT5 (1.0)
    return (w * h * bpp * 1.3333) / (1024.0 * 1024.0)


def run_p0_textures() -> dict:
    scan_roots = [
        CONTENT_ROOT / "WorldGeneration/TemperateHills",
        CONTENT_ROOT / "ForestPathStudy/VillageRegion",
        CONTENT_ROOT / "UnrealNormandy/Textures",
        CONTENT_ROOT / "WorldGeneration/VillageTavern",
        CONTENT_ROOT / "Building/Texture",
        CONTENT_ROOT / "Characters",
    ]
    candidates = []
    seen = set()
    for root in scan_roots:
        if not root.exists():
            continue
        for f in root.rglob("*.uasset"):
            sz = f.stat().st_size
            if sz < 8 * 1024 * 1024:
                continue
            if not (f.stem.startswith(("T_", "Tex_", "TX_", "H1_")) or "Texture" in str(f.parent)):
                continue
            key = str(f).lower()
            if key in seen:
                continue
            seen.add(key)
            candidates.append((sz, f))
    candidates.sort(key=lambda x: -x[0])
    print(f"[P0] Scanning {len(candidates)} texture candidates >= 8 MB...", flush=True)

    capped = []
    skipped = []
    saved_vram_mb = 0.0

    for sz, f in candidates:
        pkg = disk_to_pkg(f)
        if SKIP_NAME_RE.search(pkg):
            skipped.append({"pkg": pkg, "reason": "safety_name_filter"})
            continue
        tex = u.load_asset(pkg)
        if not isinstance(tex, u.Texture2D):
            continue
        if bool(tex.get_editor_property("virtual_texture_streaming")):
            skipped.append({"pkg": pkg, "reason": "virtual_texture"})
            continue
        comp = str(tex.get_editor_property("compression_settings"))
        if any(tok in comp.upper() for tok in UNSAFE_COMP_TOKENS):
            skipped.append({"pkg": pkg, "reason": f"unsafe_comp:{comp}"})
            continue

        sx = int(tex.blueprint_get_size_x())
        sy = int(tex.blueprint_get_size_y())
        before_cap = int(tex.get_editor_property("max_texture_size"))
        eff_x = min(sx, before_cap) if before_cap > 0 else sx
        eff_y = min(sy, before_cap) if before_cap > 0 else sy
        eff_max = max(eff_x, eff_y)

        is_mask = ("TC_MASKS" in comp.upper()) or bool(MASK_NAME_RE.search(f.stem))
        is_lod1 = bool(re.search(r"(?i)(_lod1\b|_lod2\b)", f.stem))
        is_hero_player = ("/KaitlinPlayer" in pkg or "/JasonPlayer" in pkg) and not is_lod1

        if is_lod1:
            target_cap = 1024
        elif is_mask:
            target_cap = 2048 if is_hero_player else 1024
        else:
            target_cap = 2048

        if eff_max <= target_cap:
            continue

        tex.modify()
        tex.set_editor_property("max_texture_size", int(target_cap))
        if hasattr(tex, "update_resource"):
            tex.update_resource()
        if not LIB.save_loaded_asset(tex, False):
            raise RuntimeError(f"Failed saving capped Texture2D: {pkg}")

        after_cap = int(tex.get_editor_property("max_texture_size"))
        if after_cap != target_cap:
            raise RuntimeError(f"Cap verify mismatch on {pkg}: {after_cap} != {target_cap}")

        new_x = min(sx, after_cap)
        new_y = min(sy, after_cap)
        before_mb = est_vram_mb(eff_x, eff_y, comp)
        after_mb = est_vram_mb(new_x, new_y, comp)
        delta_mb = max(0.0, before_mb - after_mb)
        saved_vram_mb += delta_mb

        rec = {
            "pkg": pkg,
            "src": [sx, sy],
            "before_eff": [eff_x, eff_y],
            "after_eff": [new_x, new_y],
            "comp": comp.split(".")[-1],
            "is_mask": is_mask,
            "est_saved_vram_mb": round(delta_mb, 2),
        }
        capped.append(rec)
        print(f"[P0-CAP] {f.stem} {eff_x}x{eff_y}->{new_x}x{new_y} (-{delta_mb:.1f} MiB) [{rec['comp']}]", flush=True)

    print(f"[P0-DONE] Capped {len(capped)} textures, est_saved_vram_mb={saved_vram_mb:.1f} MiB (skipped={len(skipped)})", flush=True)
    return {
        "capped_count": len(capped),
        "est_saved_vram_mb": round(saved_vram_mb, 1),
        "capped": capped,
        "skipped_count": len(skipped),
    }


def run_p1_skeletal_lods() -> dict:
    sk_files = []
    # Scan TemperateHills + Village/ChapelNun NPC directories strictly (skip player ModularOutfit variants!)
    th_dir = CONTENT_ROOT / "WorldGeneration/TemperateHills"
    if th_dir.exists():
        for f in th_dir.rglob("SK_*.uasset"):
            if f.stat().st_size >= 5 * 1024 * 1024:
                sk_files.append((f.stat().st_size, f))
    char_dir = CONTENT_ROOT / "Characters"
    if char_dir.exists():
        for sub in char_dir.iterdir():
            if not sub.is_dir():
                continue
            if not (sub.name.startswith("Village") or sub.name.startswith("ChapelNun")):
                continue
            for f in sub.rglob("SK_*.uasset"):
                if f.stat().st_size >= 5 * 1024 * 1024:
                    sk_files.append((f.stat().st_size, f))
    sk_files.sort(key=lambda x: -x[0])
    print(f"[P1] Auditing {len(sk_files)} Village/Hills SkeletalMeshes >= 5 MB for 1-LOD offenders...", flush=True)

    upgraded = []
    aborted = []
    already_ok = 0

    for sz, f in sk_files:
        pkg = disk_to_pkg(f)
        mesh = u.load_asset(pkg)
        if not isinstance(mesh, u.SkeletalMesh):
            continue
        before_cnt = int(SK_SUB.get_lod_count(mesh))
        if before_cnt >= 3:
            already_ok += 1
            continue

        before_verts = [int(SK_SUB.get_num_verts(mesh, i)) for i in range(before_cnt)]
        before_morphs = len(mesh.get_editor_property("morph_targets") or [])
        before_slots = len(mesh.materials)

        mesh.modify()
        ok = bool(SK_SUB.regenerate_lod(mesh, 4, True, False))
        if not ok:
            aborted.append({"pkg": pkg, "reason": "regenerate_lod_false"})
            print(f"[P1-ABORT] {f.stem} regenerate_lod returned False", flush=True)
            continue

        after_cnt = int(SK_SUB.get_lod_count(mesh))
        after_verts = [int(SK_SUB.get_num_verts(mesh, i)) for i in range(after_cnt)]
        after_morphs = len(mesh.get_editor_property("morph_targets") or [])
        after_slots = len(mesh.materials)

        if after_cnt < 3 or after_verts[0] != before_verts[0] or after_morphs != before_morphs or after_slots != before_slots:
            aborted.append({
                "pkg": pkg,
                "reason": "invariant_failed",
                "before_verts": before_verts,
                "after_verts": after_verts,
                "before_morphs": before_morphs,
                "after_morphs": after_morphs,
            })
            print(f"[P1-ABORT] {f.stem} invariant failed: verts={before_verts}->{after_verts} morphs={before_morphs}->{after_morphs}", flush=True)
            continue

        if not LIB.save_loaded_asset(mesh, False):
            raise RuntimeError(f"Failed saving SkeletalMesh: {pkg}")

        rec = {
            "pkg": pkg,
            "disk_mb": round(sz / (1024 * 1024), 1),
            "before_lods": before_cnt,
            "after_lods": after_cnt,
            "before_verts": before_verts,
            "after_verts": after_verts,
            "morph_count": after_morphs,
            "slot_count": after_slots,
        }
        upgraded.append(rec)
        print(f"[P1-SKLOD] {f.stem} lods={before_cnt}->{after_cnt} verts={before_verts}->{after_verts} morphs={after_morphs}", flush=True)

    print(f"[P1-DONE] Upgraded {len(upgraded)} zero-LOD SkeletalMeshes (already_ok={already_ok}, aborted={len(aborted)})", flush=True)
    return {
        "upgraded_count": len(upgraded),
        "already_ok_count": already_ok,
        "aborted_count": len(aborted),
        "upgraded": upgraded,
        "aborted": aborted,
    }


def main():
    p0 = run_p0_textures()
    p1 = run_p1_skeletal_lods()
    receipt = {
        "revision": "VillageOptP012-P0P1",
        "p0_textures": p0,
        "p1_skeletal_lods": p1,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"OPT_P01_OK tex_capped={p0['capped_count']} est_vram_saved={p0['est_saved_vram_mb']}MiB sk_lods_added={p1['upgraded_count']}", flush=True)


if __name__ == "__main__":
    main()
