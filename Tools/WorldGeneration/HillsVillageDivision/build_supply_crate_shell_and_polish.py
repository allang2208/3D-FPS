"""Blender 5.1 3A Sculptural Builder for the Outdoor Supply & Tool Crate Shell (SM_VDV2_SupplyCrateShell).

Designed specifically to host ALREADY-APPROVED project tools & supplies merged at EXACT 1.00x real-world scale
in UE 5.8 via GeometryScript (ZERO artificial shrinking!):
  - Lower closed heavy braced timber crate: X in [-62..+62 cm], Y in [-29..+29 cm], Z in [-1.5..+38.0 cm]
    -> Flat solid stepped left supply deck at X in [-62..-20 cm], Z = 38.0 cm (holds TavernPitcher, MasonHammer, MasonChisel, CoiledRope!)
  - Upper open-top heavy slatted tool & supply crate: X in [-20..+60 cm] (inner 74cm), Y in [-27..+27 cm] (inner 48cm),
    Z in [38.0..70.0 cm] (inner floor top EXACT Z = 40.5 cm! Holds 1.0x Quixel Burlap Sack, MillMeasure, GatheringSieve & CarpenterTools!)
  - Draped thick double-sided waxed canvas cloth padding the open crate floor & overhanging the front rim cleanly.
  - Thick 3-turn coiled braided hemp utility rope resting solidly on the lower crate front-left corner!

NOTE on Blender -> UE handedness (axis_forward='-Y'):
  - Mesh is symmetric in Y except canvas overhang (front UE -Y = Blender +Y!) and coiled rope (front-left UE (-36, -15) = Blender (-36, +15)!).
"""
from __future__ import annotations

import math
from pathlib import Path
import sys
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_village_p2_props_aaa as lib

OUT_FBX = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageOptP012/FBX")
OUT_FBX.mkdir(parents=True, exist_ok=True)
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/VillageOptP012/AAA_Studio")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)


def build_supply_crate_shell(coll, mats):
    mb = lib.AAABuilder("SM_VDV2_SupplyCrateShell", ["OakTimber", "SawnOak", "DarkOak", "WroughtIron", "CanvasTarp", "RopeHemp"], mats)
    bm = mb.bm
    uv_l = mb.uv_layer
    c_l = mb.custom_uv

    # -----------------------------------------------------------------------
    # 1) Lower Closed Heavy Normandy Timber Supply Crate (X=-0.62..+0.62, Y=-0.29..+0.29, Z=-0.015..0.380 m)
    # -----------------------------------------------------------------------
    LX0, LX1 = -0.62, 0.62
    LY0, LY1 = -0.29, 0.29
    LZ0, LZ1 = -0.015, 0.380
    # 4 corner framing posts + 2 mid stiles
    for px in (LX0 + 0.032, 0.0, LX1 - 0.032):
        for py in (LY0 + 0.030, LY1 - 0.030):
            mb.add_hewn_beam((px, py, LZ0), (px, py, LZ1 - 0.015), 0.058, 0.058, "DarkOak", segs=5, chamfer=0.007, seed=10 + int((px + py) * 50))
    # Recessed dark inner core box so slat gaps show real shadow depth (zero see-through!)
    mb.add_box((0.0, 0.0, 0.185), (1.17, 0.51, 0.34), mat="DarkOak", bevel=0.004)
    # 4 horizontal beveled side slats on Front (+Y Blender -> -Y UE) & Back (-Y Blender -> +Y UE)
    for sy in (-1, 1):
        py_s = sy * (0.29 - 0.014)
        for bi in range(4):
            bz = 0.042 + bi * 0.088
            mb.add_hewn_beam((LX0 + 0.015, py_s, bz), (LX1 - 0.015, py_s, bz), 0.026, 0.080, "SawnOak", segs=8, adze_amp=0.0018, chamfer=0.005, seed=30 + sy * 10 + bi)
        # Diagonal reinforcement battens on front/back faces (flush within rail margins — zero protruding corner tips!)
        mb.add_hewn_beam((LX0 + 0.085, sy * 0.281, 0.068), (-0.075, sy * 0.281, 0.308), 0.038, 0.016, "OakTimber", segs=5, chamfer=0.004, seed=50 + sy)
        mb.add_hewn_beam((0.075, sy * 0.281, 0.308), (LX1 - 0.085, sy * 0.281, 0.068), 0.038, 0.016, "OakTimber", segs=5, chamfer=0.004, seed=55 + sy)
    # 4 horizontal beveled end slats on Left (-X) & Right (+X)
    for sx in (-1, 1):
        px_s = sx * (0.62 - 0.014)
        for bi in range(4):
            bz = 0.042 + bi * 0.088
            mb.add_hewn_beam((px_s, LY0 + 0.015, bz), (px_s, LY1 - 0.015, bz), 0.026, 0.080, "SawnOak", segs=6, adze_amp=0.0018, chamfer=0.005, seed=60 + sx * 10 + bi)
        # Braided hemp end carrying rope handles!
        h_pts = [
            Vector((sx * 0.622, -0.095, 0.245)),
            Vector((sx * 0.655, -0.055, 0.200)),
            Vector((sx * 0.658,  0.055, 0.200)),
            Vector((sx * 0.622,  0.095, 0.245)),
        ]
        mb.add_rope_tube(h_pts, radius=0.010, segs=7, mat="RopeHemp", closed=False)
        for hy in (-0.095, 0.095):
            mb.add_box((sx * 0.622, hy, 0.245), (0.016, 0.028, 0.028), mat="WroughtIron", bevel=0.002)

    # Solid 6-plank beveled top deck — EXACT TOP SURFACE AT Z = 0.380 m!
    for di in range(6):
        dy = -0.240 + di * 0.096
        mb.add_hewn_beam((LX0, dy, 0.366), (LX1, dy, 0.366), 0.090, 0.028, "OakTimber", segs=8, adze_amp=0.0012, bow_amp=0.0008, chamfer=0.004, seed=80 + di)

    # Forged iron corner L-brackets & domed bolts on lower crate corners
    for sx in (-1, 1):
        for sy in (-1, 1):
            for bz in (0.055, 0.335):
                mb.add_box((sx * 0.618, sy * 0.288, bz), (0.048, 0.048, 0.042), mat="WroughtIron", bevel=0.003)

    # -----------------------------------------------------------------------
    # 2) Upper Open-Top Heavy Tool & Supply Crate (X=-0.20..+0.60, Y=-0.27..+0.27, Z=0.380..0.700 m)
    #    Inner cavity: X in [-0.16..+0.56] (72 cm), Y in [-0.23..+0.23] (46 cm), floor top EXACT Z = 0.405 m!
    # -----------------------------------------------------------------------
    UX0, UX1 = -0.20, 0.60
    UY0, UY1 = -0.27, 0.27
    UZ0, UZ1 = 0.380, 0.700
    for px in (UX0 + 0.028, UX1 - 0.028):
        for py in (UY0 + 0.028, UY1 - 0.028):
            mb.add_hewn_beam((px, py, UZ0), (px, py, UZ1), 0.052, 0.052, "DarkOak", segs=5, chamfer=0.007, seed=110 + int((px + py) * 40))
    # Solid recessed inner floor planks — TOP SURFACE AT EXACT Z = 0.405 m!
    for fi in range(5):
        fy = -0.192 + fi * 0.096
        mb.add_hewn_beam((UX0 + 0.022, fy, 0.393), (UX1 - 0.022, fy, 0.393), 0.088, 0.024, "DarkOak", segs=6, adze_amp=0.001, chamfer=0.003, seed=120 + fi)
    # 3 beveled horizontal side slats (leaving clean thin air-shadow lines between planks!)
    for sy in (-1, 1):
        py_s = sy * (0.27 - 0.013)
        for bi in range(3):
            bz = 0.432 + bi * 0.104
            mb.add_hewn_beam((UX0 + 0.010, py_s, bz), (UX1 - 0.010, py_s, bz), 0.024, 0.092, "SawnOak", segs=7, adze_amp=0.0016, chamfer=0.004, seed=130 + sy * 10 + bi)
    for sx_v in (UX0 + 0.013, UX1 - 0.013):
        for bi in range(3):
            bz = 0.432 + bi * 0.104
            mb.add_hewn_beam((sx_v, UY0 + 0.010, bz), (sx_v, UY1 - 0.010, bz), 0.024, 0.092, "SawnOak", segs=6, adze_amp=0.0016, chamfer=0.004, seed=150 + int(sx_v * 50) + bi)
    # Forged iron corner rim brackets on open top crate!
    for px in (UX0 + 0.004, UX1 - 0.004):
        for py in (UY0 + 0.004, UY1 - 0.004):
            mb.add_box((px, py, 0.675), (0.044, 0.044, 0.042), mat="WroughtIron", bevel=0.0025)
            mb.add_box((px, py, 0.425), (0.044, 0.044, 0.036), mat="WroughtIron", bevel=0.0025)

    # -----------------------------------------------------------------------
    # 3) Folded Thick Waxed-Canvas Tool Liner Cloth draped over front-right rim (Blender +Y -> UE -Y front!)
    #    Clears wooden slat top (Z=0.700, Y=0.270) by >= 6mm so ZERO wood clips through cloth!
    # -----------------------------------------------------------------------
    mi_cnv = mb.mat_idx["CanvasTarp"]
    cloth_yz = [
        (0.228, 0.520), (0.232, 0.610), (0.236, 0.685),
        (0.248, 0.708), (0.268, 0.711), (0.285, 0.702),
        (0.292, 0.640), (0.296, 0.560), (0.298, 0.485),
    ]
    nu, nv = 16, len(cloth_yz) - 1
    x_a, x_b = 0.12, 0.48
    ct = 0.0065
    pnorms = []
    for j in range(len(cloth_yz)):
        y0, z0 = cloth_yz[max(0, j - 1)]
        y1, z1 = cloth_yz[min(nv, j + 1)]
        dy, dz = y1 - y0, z1 - z0
        L = max(1e-6, math.hypot(dy, dz))
        pnorms.append((-dz / L, dy / L))
    tg, bg = [], []
    for j, (yc, zc) in enumerate(cloth_yz):
        v = j / nv
        ny, nz = pnorms[j]
        tr, br = [], []
        for i in range(nu + 1):
            u = i / nu
            x = x_a + u * (x_b - x_a)
            hw = max(0.0, (v - 0.55) / 0.45)
            pleat = (0.006 * (0.5 + 0.5 * math.sin(u * 3.0 * math.pi + 0.4)) + 0.0025 * (0.5 + 0.5 * math.cos(u * 7.0 * math.pi))) * (0.15 + 0.85 * hw)
            sag = -0.018 * math.sin(u * math.pi) * (hw ** 2)
            yi = yc + ny * pleat
            zi = zc + nz * pleat + sag
            br.append(bm.verts.new(Vector((x, yi, zi))))
            tr.append(bm.verts.new(Vector((x, yi + ny * ct, zi + nz * ct))))
        tg.append(tr)
        bg.append(br)
    for j in range(nv):
        for i in range(nu):
            f1 = bm.faces.new((tg[j][i], tg[j][i + 1], tg[j + 1][i + 1], tg[j + 1][i]))
            f1.material_index = mi_cnv; f1.smooth = True
            f2 = bm.faces.new((bg[j][i], bg[j + 1][i], bg[j + 1][i + 1], bg[j][i + 1]))
            f2.material_index = mi_cnv; f2.smooth = True
    for i in range(nu):
        for r_idx, fl in ((0, False), (nv, True)):
            vs = (tg[r_idx][i], bg[r_idx][i], bg[r_idx][i + 1], tg[r_idx][i + 1])
            bm.faces.new(vs[::-1] if fl else vs).material_index = mi_cnv
    for j in range(nv):
        for c_idx, fl in ((0, True), (nu, False)):
            vs = (tg[j][c_idx], bg[j][c_idx], bg[j + 1][c_idx], tg[j + 1][c_idx])
            bm.faces.new(vs[::-1] if fl else vs).material_index = mi_cnv

    # -----------------------------------------------------------------------
    # 4) Sculpted 3-Strand Coiled Braided Hemp Utility Rope resting FLUSH on Left Deck (Blender (-0.46, +0.10) -> UE (-46, -10, 38)!)
    #    High-res (N=144, segs=12) so 3-strand geometric twist ridges read sharply in Nanite, plus 2 cinch binding wraps!
    # -----------------------------------------------------------------------
    rcx, rcy, rz0 = -0.46, 0.10, 0.391
    r_pts = []
    N_C = 144
    for k in range(N_C):
        t = k / (N_C - 1)
        ang = t * 2.75 * 2.0 * math.pi
        rad = 0.056 + 0.030 * ((t * 2.0) % 1.0)
        rz = rz0 + (0.017 if t > 0.50 else 0.0) + 0.0018 * math.sin(ang * 2.0)
        r_pts.append(Vector((rcx + rad * math.cos(ang), rcy + rad * math.sin(ang), rz)))
    mb.add_rope_tube(r_pts, radius=0.0110, segs=12, mat="RopeHemp", closed=False)
    # 2 snug hemp cinch-tie loops binding opposite sides of the coiled rope
    for tie_ang in (0.4, 3.55):
        tx_c = rcx + 0.070 * math.cos(tie_ang)
        ty_c = rcy + 0.070 * math.sin(tie_ang)
        nx, ny = math.cos(tie_ang), math.sin(tie_ang)
        tie_pts = []
        for s in range(16):
            th = 2.0 * math.pi * s / 16
            rad_r = 0.026 * math.cos(th)
            rad_z = 0.020 * math.sin(th)
            tie_pts.append(Vector((tx_c + nx * rad_r, ty_c + ny * rad_r, rz0 + 0.009 + rad_z)))
        mb.add_rope_tube(tie_pts, radius=0.0055, segs=8, mat="RopeHemp", closed=True)

    return mb.finalize_object(coll, mud_height_cm=24.0)


def main():
    lib.clear_scene()
    mats = lib.make_all_mats()
    mats["CanvasTarp"] = lib.make_pbr_mat("CanvasTarp", lib.VDV2_TEX, "T_VDV2_CanvasAAA", uv_scale=2.2, tint=(0.86, 0.88, 0.78, 1.0))
    coll = bpy.context.scene.collection

    # Build polished HayCrib + polished PowderKegs + brand-new SupplyCrateShell!
    objs = {
        "SM_Stable_HayCrib":         lib.build_stable_hay_crib(coll, mats),
        "SM_Gunshop_PowderKegs_R3":  lib.build_gunshop_powder_kegs(coll, mats),
        "SM_VDV2_SupplyCrateShell":  build_supply_crate_shell(coll, mats),
    }
    for name, obj in objs.items():
        fbx_path = OUT_FBX / f"{name}.fbx"
        lib.export_fbx(obj, fbx_path)
        verts = [Vector(v.co) for v in obj.data.vertices]
        mn = Vector((min(v.x for v in verts), min(v.y for v in verts), min(v.z for v in verts)))
        mx = Vector((max(v.x for v in verts), max(v.y for v in verts), max(v.z for v in verts)))
        tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        print(f"[CRATE-POLISH] {name} tris={tris:,} min_cm={[round(x*100,2) for x in mn]} max_cm={[round(x*100,2) for x in mx]}", flush=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_FBX.parent / "SupplyCrateShell_And_Polish.blend"))
    print("SUPPLY_SHELL_AND_POLISH_OK", flush=True)


if __name__ == "__main__":
    main()
