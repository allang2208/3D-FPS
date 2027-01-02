"""Re-render horizontal 2:1 (768x384) AgX studio inventory icons for all 5 tiered leathers
(leather_t1..t5) and all 5 tailoring fabrics (tailor_fabric_*).

Follows FPSGAME SKILL standards:
  - ue5-item-asset-workflow + search-collectible-assets.md + collection-icon-layout-r2-20261013.md:
      * Single-row 2x1 horizontal items align their primary roll/bolt axis DEAD HORIZONTAL
        via Tools/AssetPipeline/collection_icon_orientation.py (`orient_collection_camera`),
        orthographic projection, equal-ratio framing, transparent RGBA background, clean margin
        without clipping protruding dowels, finials, straps, wax seals, or front aprons.
  - Docs/Art/prop-color-contrast-standard.md §4:
      * Cycles studio lighting with AgX / `AgX - Base Contrast`, 3-point + dual-rim warm/neutral
        softboxes, rendered directly from the active approved `.blend` source models without
        modifying any 3D world mesh geometry or UE `.uasset` meshes.

Set FPS_FABRIC_ICONS to a separate candidate directory. FPS_FABRIC_SOURCE and
FPS_LEATHER_SOURCE override the two source libraries independently. In an isolated
fabric rebuild without an explicit leather root, default to the five fabrics only.
Use -- --only id1,id2 to select either family explicitly.
"""
from __future__ import annotations

import json
import os
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

TOOLS_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS_ROOT / "AssetPipeline"))
from collection_icon_orientation import orient_collection_camera

APPROVED = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Items")
LEATHER_BLENDS = Path(os.getenv("FPS_LEATHER_SOURCE", APPROVED / "WildlifeLoot20261207")).resolve() / "Blends"
FABRIC_BLENDS = Path(os.getenv("FPS_FABRIC_SOURCE", APPROVED / "TailoringFabrics20261225")).resolve() / "Blends"
BATCH_ROOT = Path(os.environ["FPS_FABRIC_ICONS"]).resolve()
OUT_ICONS = BATCH_ROOT / "Icons"
REVIEW_ROOT = Path(os.getenv("FPS_FABRIC_REVIEW", BATCH_ROOT / "Review")).resolve()

ICON_W = 768
ICON_H = 384

# Each spec: (item_id, group, mesh_name, blend_path, cam_offset, exposure, fill_target)
# All 10 source models lie with their primary roll/bolt axis along world X, with straps/buckles/seals/apron
# facing +Y/+Z. A clean 3/4 view from (+X, +Y, +Z) exposes the spiral coiled left end, straps/hardware,
# and front drape; orient_collection_camera(..., 2, 1, forward=(1, 0, 0)) then rolls the camera cleanly
# around its view Z-axis so the roll axis is DEAD HORIZONTAL while keeping +Z strictly upright.
SPECS = [
    # 5 Tiered Leathers (leather_t1..t5 — Scheme B Sleek Strapped Rolls)
    ("leather_t1", "leather", "SM_Leather_T1", LEATHER_BLENDS / "SM_Leather_T1.blend", (0.42, 0.84, 0.40), -0.10, 0.91),
    ("leather_t2", "leather", "SM_Leather_T2", LEATHER_BLENDS / "SM_Leather_T2.blend", (0.42, 0.84, 0.40),  0.04, 0.91),
    ("leather_t3", "leather", "SM_Leather_T3", LEATHER_BLENDS / "SM_Leather_T3.blend", (0.42, 0.84, 0.40),  0.14, 0.91),
    ("leather_t4", "leather", "SM_Leather_T4", LEATHER_BLENDS / "SM_Leather_T4.blend", (0.42, 0.84, 0.40),  0.16, 0.91),
    ("leather_t5", "leather", "SM_Leather_T5", LEATHER_BLENDS / "SM_Leather_T5.blend", (0.42, 0.84, 0.40), -0.16, 0.91),
    # 5 Core Tailoring Fabrics (tailor_fabric_* — Scheme B Folded Cloth Stacks)
    ("tailor_fabric_linen",     "fabric", "SM_TailorFabric_Linen",     FABRIC_BLENDS / "SM_TailorFabric_Linen.blend",     (0.34, 0.84, 0.56), -0.06, 0.90),
    ("tailor_fabric_canvas",    "fabric", "SM_TailorFabric_Canvas",    FABRIC_BLENDS / "SM_TailorFabric_Canvas.blend",    (0.34, 0.84, 0.56),  0.02, 0.90),
    ("tailor_fabric_leather",   "fabric", "SM_TailorFabric_Leather",   FABRIC_BLENDS / "SM_TailorFabric_Leather.blend",   (0.34, 0.84, 0.56),  0.04, 0.90),
    ("tailor_fabric_runesilk",  "fabric", "SM_TailorFabric_Runesilk",  FABRIC_BLENDS / "SM_TailorFabric_Runesilk.blend",  (0.34, 0.84, 0.56),  0.06, 0.90),
    ("tailor_fabric_starweave", "fabric", "SM_TailorFabric_Starweave", FABRIC_BLENDS / "SM_TailorFabric_Starweave.blend", (0.34, 0.84, 0.56), -0.06, 0.90),
]


def find_target_mesh(mesh_name: str):
    ob = bpy.data.objects.get(mesh_name)
    if ob and ob.type == "MESH":
        return ob
    if mesh_name.startswith("SM_TailorFabric_"):
        raise RuntimeError(f"Expected the precise source mesh {mesh_name}")
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and len(o.data.vertices) > 0]
    if not meshes:
        raise RuntimeError(f"No mesh object found in blend for {mesh_name}")
    meshes.sort(key=lambda o: len(o.data.vertices), reverse=True)
    return meshes[0]


def measure_icon_stats(png_path: Path):
    img = bpy.data.images.load(str(png_path), check_existing=False)
    w, h = img.size
    arr = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    bpy.data.images.remove(img)
    mask = arr[:, :, 3] > 0.10
    if not np.any(mask):
        return 0.0, 0.0, 0.0, 0.0, [0, 0, 0, 0]
    rgb = arr[mask, :3]
    luma_mean = float(np.mean(0.2126 * rgb[:, 0] + 0.7152 * rgb[:, 1] + 0.0722 * rgb[:, 2]))
    luma_p95 = float(np.percentile(0.2126 * rgb[:, 0] + 0.7152 * rgb[:, 1] + 0.0722 * rgb[:, 2], 95))
    ys, xs = np.where(mask)
    fill_x = float(xs.max() - xs.min() + 1) / float(w)
    fill_y = float(ys.max() - ys.min() + 1) / float(h)
    # Note: Blender pixel rows are bottom-to-top
    bbox = [int(xs.min()), int(h - 1 - ys.max()), int(xs.max() + 1), int(h - ys.min())]
    return luma_mean, luma_p95, fill_x, fill_y, bbox


def render_horizontal_2x1_icon(item_id: str, mesh_name: str, blend_path: Path, cam_offset, exposure: float, fill_target: float):
    if not blend_path.is_file():
        raise FileNotFoundError(f"Missing source blend: {blend_path}")

    bpy.ops.wm.open_mainfile(filepath=str(blend_path), use_scripts=False)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    if not item_id.startswith("tailor_fabric_"):
        sc.cycles.use_denoising = True
        sc.cycles.adaptive_threshold = 0.010

    ob = find_target_mesh(mesh_name)
    for o in list(sc.objects):
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.type == "MESH":
            o.hide_render = (o != ob)
            o.hide_viewport = (o != ob)
    ob.hide_render = False
    ob.hide_viewport = False
    bpy.context.view_layer.update()

    coords = np.array([tuple(ob.matrix_world @ v.co) for v in ob.data.vertices], dtype=np.float64)
    center = Vector((coords.min(0) + coords.max(0)) * 0.5)
    dims = coords.max(0) - coords.min(0)
    span = float(np.max(dims))

    cd = bpy.data.cameras.new("IconCam2x1")
    cd.type = "ORTHO"
    cd.clip_start = 0.001
    cd.clip_end = 100.0
    cam = bpy.data.objects.new("IconCam2x1", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam

    cam.location = center + Vector(cam_offset).normalized() * (span * 3.4)
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()

    # Align primary roll/bolt X-axis strictly horizontal per collection_icon_orientation.py.
    # Camera looks from (+X,+Y,+Z) toward center, so world +X points screen-left (angle ~pi).
    orient_info = orient_collection_camera(cam, 2, 1, forward=(1, 0, 0), dimensions=tuple(float(d) for d in dims))

    # Recompute exact tight projected vertex bounds AFTER camera roll, then center & fit
    inv = cam.matrix_world.inverted()
    proj = np.array([tuple(inv @ Vector(p)) for p in coords], dtype=np.float64)
    lo, hi = proj.min(0), proj.max(0)
    aspect = float(ICON_W) / float(ICON_H)
    span_x = float(hi[0] - lo[0])
    span_y = float(hi[1] - lo[1])
    cd.ortho_scale = float(max(span_x, span_y * aspect) / fill_target)
    cam.location += cam.matrix_world.to_3x3() @ Vector(((lo[0] + hi[0]) * 0.5, (lo[1] + hi[1]) * 0.5, 0.0))
    bpy.context.view_layer.update()

    # The approved folded stacks use the authoring script's later Scheme B lighting.
    fabric = item_id.startswith("tailor_fabric_")
    # Standard FPSGAME 3-point + dual-rim warm/neutral studio softbox rig (prop-color-contrast-standard.md §4)
    basis = cam.matrix_world.to_3x3()
    fabric_lights = (
        ("Key",  (-0.88,  0.60,  1.22), 56.0, 1.12, (1.00, 0.95, 0.87)),
        ("Fill", ( 0.96,  0.12,  1.32), 16.0, 1.85, (0.80, 0.88, 0.98)),
        ("RimR", ( 0.86,  0.66, -0.82), 42.0, 0.95, (1.00, 0.90, 0.76)),
        ("RimL", (-0.84,  0.54, -0.82), 28.0, 1.00, (0.90, 0.95, 1.00)),
    )
    leather_lights = (
        ("Key",  (-0.78,  0.72,  1.45), 48.0, 1.35, (1.00, 0.95, 0.88)),
        ("Fill", ( 0.92,  0.16,  1.28), 26.0, 1.75, (0.84, 0.90, 0.98)),
        ("RimR", ( 0.85,  0.65, -0.82), 38.0, 1.05, (1.00, 0.89, 0.74)),
        ("RimL", (-0.82,  0.55, -0.82), 28.0, 1.10, (0.94, 0.96, 1.00)),
    )
    for lname, off, power, lsize, rgb in (fabric_lights if fabric else leather_lights):
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = power * span * span
        ld.size = lsize * span
        ld.color = rgb
        lo_l = bpy.data.objects.new(lname, ld)
        sc.collection.objects.link(lo_l)
        lo_l.location = center + basis @ (Vector(off) * span)
        lo_l.rotation_euler = (center - lo_l.location).to_track_quat("-Z", "Y").to_euler()

    world = bpy.data.worlds.new("AgXStudioWorld2x1")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.36, 0.39, 0.45, 1.0) if fabric else (0.42, 0.44, 0.48, 1.0)
        bg.inputs[1].default_value = 0.17 if fabric else 0.36
    sc.world = world

    sc.render.resolution_x = ICON_W
    sc.render.resolution_y = ICON_H
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"
    sc.view_settings.exposure = float(exposure)
    sc.view_settings.gamma = 1.0
    sc.cycles.samples = 96

    out_png = OUT_ICONS / f"{item_id}.png"
    sc.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)

    luma_mean, luma_p95, fx, fy, bbox = measure_icon_stats(out_png)
    return {
        "item_id": item_id,
        "mesh_name": mesh_name,
        "blend": str(blend_path),
        "icon": str(out_png),
        "icon_px": [ICON_W, ICON_H],
        "cam_offset": list(cam_offset),
        "exposure": float(exposure),
        "fill_target": float(fill_target),
        "camera_roll_deg": round(float(orient_info["camera_roll_delta_degrees"]), 3),
        "proj_aspect": round(span_x / max(span_y, 1e-6), 3),
        "icon_fill": [round(fx, 4), round(fy, 4)],
        "bbox": bbox,
        "luma_mean": round(luma_mean, 4),
        "luma_p95": round(luma_p95, 4),
    }


def main():
    valid = {spec[0] for spec in SPECS}
    only_ids = None
    if "--only" in sys.argv:
        only_ids = {s.strip() for s in sys.argv[sys.argv.index("--only") + 1].split(",")}
        if not only_ids.issubset(valid):
            raise ValueError(f"Unknown or retired items: {sorted(only_ids - valid)}")
    elif "FPS_FABRIC_SOURCE" in os.environ and "FPS_LEATHER_SOURCE" not in os.environ:
        only_ids = {spec[0] for spec in SPECS if spec[1] == "fabric"}

    if not os.environ["FPS_FABRIC_ICONS"].strip() or BATCH_ROOT.is_relative_to(APPROVED.resolve()):
        raise ValueError("FPS_FABRIC_ICONS must be a separate candidate directory")
    if OUT_ICONS.resolve() != OUT_ICONS or OUT_ICONS in (LEATHER_BLENDS.parent / "Icons", FABRIC_BLENDS.parent / "Icons"):
        raise ValueError(f"Unsafe candidate directory: {OUT_ICONS}")
    for item_id, _, _, source, *_ in SPECS:
        if only_ids and item_id not in only_ids:
            continue
        if not source.is_file():
            raise FileNotFoundError(source)
        dest = OUT_ICONS / f"{item_id}.png"
        if os.path.lexists(dest):
            raise FileExistsError(f"Use a clean build directory: {dest}")
    OUT_ICONS.mkdir(parents=True, exist_ok=True)
    manifest_fp = BATCH_ROOT / "render_manifest.json"
    existing = {}
    if only_ids and manifest_fp.is_file():
        for row in json.loads(manifest_fp.read_text(encoding="utf-8")).get("items", []):
            existing[row["item_id"]] = row

    results = []
    for item_id, group, mesh_name, blend_path, cam_off, exp, fill_t in SPECS:
        if only_ids and item_id not in only_ids:
            if item_id in existing:
                results.append(existing[item_id])
            continue
        row = render_horizontal_2x1_icon(item_id, mesh_name, blend_path, cam_off, exp, fill_t)
        row["group"] = group
        results.append(row)
        print(
            f"RENDERED {item_id:24s} roll={row['camera_roll_deg']:+6.2f}deg "
            f"proj_ar={row['proj_aspect']:.2f} fill=({row['icon_fill'][0]*100:.1f}%,{row['icon_fill'][1]*100:.1f}%) "
            f"luma={row['luma_mean']:.3f} p95={row['luma_p95']:.3f}",
            flush=True,
        )

    manifest_fp.write_text(json.dumps({"items": results}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"REPROCESS_2X1_ICONS_OK count={len(results)}", flush=True)


if __name__ == "__main__":
    main()
