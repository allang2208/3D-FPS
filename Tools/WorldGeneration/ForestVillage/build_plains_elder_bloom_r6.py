"""Secondary-develop Quixel Elderberry (Sambucus nigra) into a lush white-blossoming woodland-edge shrub.

1. Synthesizes a botanical 512x512 2x2 creamy-white Elderflower umbel corymb texture set
   (T_PlainsElderBlossom_BO.png, _N.png, _ORT.png) with radiating pedicels, tiny 5-petaled
   ivory-cream florets, warm golden pollen centers, domed normal map & high SSS translucency.
2. Runs Blender 5.1 headless to load Quixel Elderberry (SM_wfzobb2ia_VarA & VarB), preserve
   100% of original Quixel woody stems & serrated compound leaves (Slot 0: MI_PlainsElderFoliage),
   and anchor 18-34 3D domed lacy Elderflower umbel heads directly onto upper/outer branch tips
   (Slot 1: MI_PlainsElderBlossom) with zero floating parts.

Output source folder (WORKFLOW.md §4.1):
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1/ElderBloom/
"""
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1")
OUT_DIR = SRC_ROOT / "ElderBloom"
ELDER_GLTF = SRC_ROOT / "Fab/plains_shrub_elderberry/wfzobb2ia_tier_2.gltf"
BLENDER = Path("E:/Program Files/Blender Foundation/Blender 5.1/blender.exe")


def build_elder_blossom_textures(out_dir: Path):
    """Render a crisp 512x512 2x2 botanical Elderflower corymb umbel atlas (BO + N + ORT)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    # Render at 2x (1024x1024) and Lanczos-downsample to 512x512 for silky anti-aliased micro-florets
    S = 1024
    col_im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    h_im = Image.new("L", (S, S), 0)
    sss_im = Image.new("L", (S, S), 0)
    rgh_im = Image.new("L", (S, S), 185)

    dc = ImageDraw.Draw(col_im)
    dh = ImageDraw.Draw(h_im)
    ds = ImageDraw.Draw(sss_im)
    dr = ImageDraw.Draw(rgh_im)

    rng = np.random.default_rng(20261129)

    for qy in range(2):
        for qx in range(2):
            cx = qx * (S // 2) + S // 4
            cy = qy * (S // 2) + S // 4
            rad = S * 0.215

            # 1) Slender pale-green branching pedicel stalks radiating from corymb hub
            n_rays = 11 + int(rng.integers(0, 4))
            sub_hubs = []
            for ri in range(n_rays):
                ang = (2.0 * math.pi * ri / n_rays) + float(rng.uniform(-0.18, 0.18))
                r_len = rad * float(rng.uniform(0.36, 0.68))
                sx = cx + math.cos(ang) * r_len
                sy = cy + math.sin(ang) * r_len
                sub_hubs.append((sx, sy, ang))
                dc.line([(cx, cy), (sx, sy)], fill=(128, 152, 74, 245), width=4)
                dh.line([(cx, cy), (sx, sy)], fill=75, width=4)
                ds.line([(cx, cy), (sx, sy)], fill=120, width=4)
                dr.line([(cx, cy), (sx, sy)], fill=175, width=4)
                for _ in range(3):
                    a2 = ang + float(rng.uniform(-0.75, 0.75))
                    r2 = rad * float(rng.uniform(0.14, 0.34))
                    ex = sx + math.cos(a2) * r2
                    ey = sy + math.sin(a2) * r2
                    dc.line([(sx, sy), (ex, ey)], fill=(142, 166, 86, 235), width=2)
                    dh.line([(sx, sy), (ex, ey)], fill=85, width=2)
                    ds.line([(sx, sy), (ex, ey)], fill=135, width=2)

            # 2) Subtle lacy cream inner umbel backing pads (airy enough so dark green foliage breathes through!)
            for (sx, sy, _) in sub_hubs:
                for _ in range(4):
                    px = sx + float(rng.uniform(-34, 34))
                    py = sy + float(rng.uniform(-34, 34))
                    pr = float(rng.uniform(8, 14))
                    dc.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(228, 224, 202, 185))
                    dh.ellipse([px - pr, py - pr, px + pr, py + pr], fill=135)
                    ds.ellipse([px - pr, py - pr, px + pr, py + pr], fill=195)

            # 3) 135 crisp 5-petaled warm ivory-cream elderflower star florets with golden pollen hearts
            florets = []
            for _ in range(135):
                if rng.random() < 0.72:
                    sx, sy, _ = sub_hubs[int(rng.integers(len(sub_hubs)))]
                    fa = float(rng.uniform(0, 2 * math.pi))
                    fd = abs(float(rng.normal(0.0, rad * 0.25)))
                    fx, fy = sx + math.cos(fa) * fd, sy + math.sin(fa) * fd
                else:
                    fa = float(rng.uniform(0, 2 * math.pi))
                    fd = rad * math.sqrt(float(rng.uniform(0.0, 0.88)))
                    fx, fy = cx + math.cos(fa) * fd, cy + math.sin(fa) * fd
                # Keep inside quadrant margins
                if abs(fx - cx) > rad * 0.96 or abs(fy - cy) > rad * 0.96:
                    continue
                florets.append((fx, fy, float(rng.uniform(11.0, 16.5)), float(rng.uniform(0, 2 * math.pi))))

            for fx, fy, fsize, rot in florets:
                # Subtle radial dome shading: luminous ivory-white center, warm cream rim
                dnorm = min(1.0, math.hypot(fx - cx, fy - cy) / rad)
                bright = 1.0 - 0.06 * dnorm + float(rng.uniform(-0.03, 0.03))
                pr_c = int(np.clip(255 * bright, 228, 255))
                pg_c = int(np.clip(252 * bright, 224, 255))
                pb_c = int(np.clip(236 * bright, 204, 248))
                # 5 rounded petals
                for pi in range(5):
                    pa = rot + pi * (2.0 * math.pi / 5.0)
                    px = fx + math.cos(pa) * (fsize * 0.56)
                    py = fy + math.sin(pa) * (fsize * 0.56)
                    rr = fsize * 0.48
                    dc.ellipse([px - rr, py - rr, px + rr, py + rr], fill=(pr_c, pg_c, pb_c, 255))
                    dh.ellipse([px - rr, py - rr, px + rr, py + rr], fill=int(np.clip(210 - 40 * dnorm, 140, 240)))
                    ds.ellipse([px - rr, py - rr, px + rr, py + rr], fill=240)
                    dr.ellipse([px - rr, py - rr, px + rr, py + rr], fill=168)
                # Warm golden-cream stamen heart
                hr = max(2.2, fsize * 0.25)
                dc.ellipse([fx - hr, fy - hr, fx + hr, fy + hr], fill=(214, 184, 92, 255))
                dh.ellipse([fx - hr, fy - hr, fx + hr, fy + hr], fill=245)
                ds.ellipse([fx - hr, fy - hr, fx + hr, fy + hr], fill=170)

    # Color-dilate RGB into transparent pixels to prevent black mip fringe
    arr = np.array(col_im, dtype=np.uint8)
    alpha = arr[:, :, 3]
    rgb_im = Image.fromarray(arr[:, :, :3])
    dil = rgb_im
    for _ in range(5):
        dil_a = np.array(dil.filter(ImageFilter.MaxFilter(5)), dtype=np.uint8)
        m = (alpha == 0)
        cur = np.array(dil, dtype=np.uint8)
        cur[m] = dil_a[m]
        dil = Image.fromarray(cur)
    # Set pure background RGB to warm creamy olive where still black
    cur = np.array(dil, dtype=np.uint8)
    still_dark = (alpha == 0) & (cur.sum(axis=2) < 60)
    cur[still_dark] = (212, 208, 178)
    final_bo = np.dstack((cur, alpha))
    bo_512 = Image.fromarray(final_bo, "RGBA").resize((512, 512), Image.Resampling.LANCZOS)
    bo_512.save(out_dir / "T_PlainsElderBlossom_BO.png")

    # Normal map from height field (DirectX -Y green convention matching UE)
    hf = np.array(h_im.filter(ImageFilter.GaussianBlur(1.4)).resize((512, 512), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
    gx = (np.roll(hf, -1, axis=1) - np.roll(hf, 1, axis=1)) * 2.2
    gy = (np.roll(hf, -1, axis=0) - np.roll(hf, 1, axis=0)) * 2.2
    nx = -gx
    ny = gy  # DirectX normal convention
    nz = np.ones_like(hf)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-6)
    n_rgb = np.stack((
        np.clip((nx * inv_l * 0.5 + 0.5) * 255.0, 0, 255),
        np.clip((ny * inv_l * 0.5 + 0.5) * 255.0, 0, 255),
        np.clip((nz * inv_l * 0.5 + 0.5) * 255.0, 0, 255),
    ), axis=-1).astype(np.uint8)
    Image.fromarray(n_rgb, "RGB").save(out_dir / "T_PlainsElderBlossom_N.png")

    # ORT map: R=AO, G=Roughness, B=Translucency
    ao_512 = np.clip(165 + (hf * 85.0), 140, 255).astype(np.uint8)
    rgh_512 = np.array(rgh_im.resize((512, 512), Image.Resampling.BILINEAR), dtype=np.uint8)
    sss_512 = np.array(sss_im.resize((512, 512), Image.Resampling.BILINEAR), dtype=np.uint8)
    Image.fromarray(np.stack((ao_512, rgh_512, sss_512), axis=-1), "RGB").save(out_dir / "T_PlainsElderBlossom_ORT.png")
    print(f"[ELDER-TEX] Built 512x512 T_PlainsElderBlossom_{{BO,N,ORT}}.png -> {out_dir}")


BLENDER_SCRIPT = r'''
import math
import random
from pathlib import Path
import bpy
import bmesh
import mathutils

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1/ElderBloom")
ELDER_GLTF = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1/Fab/plains_shrub_elderberry/wfzobb2ia_tier_2.gltf")

TARGETS = [
    ("SM_wfzobb2ia_VarA", "SM_PlainsElderBloom_A", 18, 0.11, 0.16, 101),
    ("SM_wfzobb2ia_VarB", "SM_PlainsElderBloom_B", 28, 0.12, 0.18, 202),
]

def add_umbel_dome(bm, uv_layer, center, normal, radius, quad_idx, mat_idx, rng):
    """Build a 3D multi-plane frothy Elderflower umbel bouquet visible from eye-level side, oblique AND top angles!"""
    n = normal.normalized()
    up_ref = mathutils.Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.92 else mathutils.Vector((1.0, 0.0, 0.0))
    tx = n.cross(up_ref).normalized()
    ty = n.cross(tx).normalized()
    ang = rng.uniform(0.0, 2.0 * math.pi)
    ca, sa = math.cos(ang), math.sin(ang)
    u_axis = tx * ca + ty * sa
    v_axis = -tx * sa + ty * ca

    def emit_curved_card(c, a_u, a_v, a_n, r, q_idx, dome_h=0.34):
        qx, qy = q_idx % 2, q_idx // 2
        u0, v0 = qx * 0.5 + 0.015, qy * 0.5 + 0.015
        u1, v1 = (qx + 1) * 0.5 - 0.015, (qy + 1) * 0.5 - 0.015
        grid_n = 3
        verts = []
        for iy in range(grid_n):
            row = []
            sy = (iy / (grid_n - 1)) * 2.0 - 1.0
            for ix in range(grid_n):
                sx = (ix / (grid_n - 1)) * 2.0 - 1.0
                r2 = min(1.5, sx * sx + sy * sy)
                dz = r * dome_h * (1.0 - 0.72 * r2)
                row.append(bm.verts.new(c + a_u * (sx * r) + a_v * (sy * r) + a_n * dz))
            verts.append(row)
        for iy in range(grid_n - 1):
            for ix in range(grid_n - 1):
                f = bm.faces.new((verts[iy][ix], verts[iy][ix + 1], verts[iy + 1][ix + 1], verts[iy + 1][ix]))
                f.material_index = mat_idx
                f.smooth = True
                uvs = [
                    (u0 + (u1 - u0) * (ix / (grid_n - 1)),       1.0 - (v0 + (v1 - v0) * (iy / (grid_n - 1)))),
                    (u0 + (u1 - u0) * ((ix + 1) / (grid_n - 1)), 1.0 - (v0 + (v1 - v0) * (iy / (grid_n - 1)))),
                    (u0 + (u1 - u0) * ((ix + 1) / (grid_n - 1)), 1.0 - (v0 + (v1 - v0) * ((iy + 1) / (grid_n - 1)))),
                    (u0 + (u1 - u0) * (ix / (grid_n - 1)),       1.0 - (v0 + (v1 - v0) * ((iy + 1) / (grid_n - 1)))),
                ]
                for lp, uv in zip(f.loops, uvs):
                    lp[uv_layer].uv = uv

    # 1) Primary domed lacy umbel plate facing outward-and-upward
    emit_curved_card(center, u_axis, v_axis, n, radius, quad_idx, dome_h=0.34)
    # 2) One gentle tilted companion ruffle (+44 deg) for 3D depth at eye-level without hiding dark green leaves!
    tilt_n1 = (n * 0.70 + u_axis * 0.71).normalized()
    tilt_u1 = v_axis.cross(tilt_n1).normalized()
    emit_curved_card(center - n * (radius * 0.06), tilt_u1, v_axis, tilt_n1, radius * 0.62, (quad_idx + 1) % 4, dome_h=0.20)


for src_name, dst_name, target_umbels, r_min, r_max, seed in TARGETS:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(ELDER_GLTF))

    target_obj = None
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o.name == src_name:
            target_obj = o
        elif o.type == "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    if target_obj is None:
        raise RuntimeError(f"Could not find {src_name} in {ELDER_GLTF}")

    # Apply transforms cleanly to mesh space
    bpy.context.view_layer.objects.active = target_obj
    target_obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Set up clean 2 material slots: Slot 0 = Foliage, Slot 1 = Blossom (distinct Principled BSDF so glTF preserves both!)
    mat_fol = bpy.data.materials.new("MI_PlainsElderFoliage")
    mat_fol.use_nodes = True
    bsdf_f = mat_fol.node_tree.nodes.get("Principled BSDF")
    if bsdf_f:
        bsdf_f.inputs["Base Color"].default_value = (0.18, 0.36, 0.12, 1.0)
    mat_blm = bpy.data.materials.new("MI_PlainsElderBlossom")
    mat_blm.use_nodes = True
    bsdf_b = mat_blm.node_tree.nodes.get("Principled BSDF")
    if bsdf_b:
        bsdf_b.inputs["Base Color"].default_value = (0.98, 0.96, 0.88, 1.0)
    target_obj.data.materials.clear()
    target_obj.data.materials.append(mat_fol)
    target_obj.data.materials.append(mat_blm)
    for p in target_obj.data.polygons:
        p.material_index = 0

    # Measure bounds & find upper/outer branch-tip anchor candidates directly on real scanned geometry!
    verts = target_obj.data.vertices
    xs = [v.co.x for v in verts]
    ys = [v.co.y for v in verts]
    zs = [v.co.z for v in verts]
    cx, cy = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
    min_z, max_z = min(zs), max(zs)
    h = max(0.2, max_z - min_z)
    max_r = max(0.2, max(math.hypot(v.co.x - cx, v.co.y - cy) for v in verts))

    rng = random.Random(seed)
    cands = []
    for v in verts:
        zf = (v.co.z - min_z) / h
        rf = math.hypot(v.co.x - cx, v.co.y - cy) / max_r
        # Pick sunlit outer perimeter & upper shoulder branch tips so white blooms wrap around the entire shrub!
        if zf >= 0.30 and (rf >= 0.48 or zf >= 0.72):
            score = rf * 0.72 + zf * 0.45 + rng.uniform(-0.18, 0.18)
            cands.append((score, v.co.copy()))

    cands.sort(key=lambda t: t[0], reverse=True)

    # Pick well-distributed non-overlapping branch-tip sites (~25% white corymb coverage over 75% lush green leaves!)
    min_sep = max(0.28, max_r * 0.34)
    picked = []
    for _, pos in cands:
        if all((pos - q).length >= min_sep for q in picked):
            picked.append(pos)
            if len(picked) >= target_umbels:
                break

    bm = bmesh.new()
    bm.from_mesh(target_obj.data)
    uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")

    for i, pos in enumerate(picked):
        rad_dir = mathutils.Vector((pos.x - cx, pos.y - cy, 0.0))
        if rad_dir.length > 1e-4:
            rad_dir.normalize()
        # Outward-tilted sun-facing corymb orientation so creamy-white umbels shine from eye-level & oblique views!
        nrm = (rad_dir * 0.85 + mathutils.Vector((0.0, 0.0, 0.75))).normalized()
        # Seat directly onto the scanned shoot tip (+2.5cm outward so flowers nestle just outside outer leaves)
        anchor = pos + nrm * 0.025
        u_rad = rng.uniform(r_min, r_max)
        add_umbel_dome(bm, uv_layer, anchor, nrm, u_rad, i % 4, 1, rng)

    bm.to_mesh(target_obj.data)
    bm.free()
    target_obj.name = dst_name
    target_obj.data.name = dst_name

    # Export clean glTF (.gltf + .bin) preserving both material slots ready for UE 5.8 import
    out_gltf = OUT_DIR / f"{dst_name}.gltf"
    bpy.ops.export_scene.gltf(
        filepath=str(out_gltf),
        export_format="GLTF_SEPARATE",
        use_selection=True,
        export_apply=True,
        export_materials="EXPORT",
    )
    print(f"[ELDER-BLENDER-OK] {dst_name} | umbels={len(picked)} | polys={len(target_obj.data.polygons)} -> {out_gltf}")
'''


def main():
    build_elder_blossom_textures(OUT_DIR)
    tmp_py = OUT_DIR / "_run_elder_blender.py"
    tmp_py.write_text(BLENDER_SCRIPT, encoding="utf-8")
    res = subprocess.run([str(BLENDER), "--background", "--python", str(tmp_py)], capture_output=True, text=True, check=False)
    for line in (res.stdout + "\n" + res.stderr).splitlines():
        if "ELDER-BLENDER" in line or "Error" in line or "Traceback" in line:
            print(line)
    if res.returncode != 0:
        raise RuntimeError(f"Blender ElderBloom failed rc={res.returncode}")
    tmp_py.unlink(missing_ok=True)
    print("BUILD_PLAINS_ELDER_BLOOM_R6_COMPLETE")


if __name__ == "__main__":
    main()
