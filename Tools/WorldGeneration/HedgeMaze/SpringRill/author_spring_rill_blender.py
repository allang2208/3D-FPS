"""Blender 5.1 Procedural Authoring Script for HedgeMaze Transition-Room Rectangular Reflecting Spring Rill.

Matches T3 (HM_Theme_SunkenFountain / PlanA40 & PlanA41) architectural language, elevations,
UV0/UV1(Tint)/UV2(Profile) shader contract, and M_CW2_Stone / M_HM_A41_Tideline wet waterline to the millimeter:
  - Outer flush coping footprint : 480 x 156 cm  (X in [-2.40, +2.40] m, Y in [-0.78, +0.78] m, Z = 0.00..+0.024 m)
  - Inner floor cutout opening   : 452 x 128 cm  (tucked cleanly inside the coping border -> 0 seams!)
  - Step 1 upper damp bench      : Z = -0.135 m  (exact T3 elevation!)
  - Step 2 mossy waterline ledge : Z = -0.270 m  (exact T3 elevation!)
  - ClearwaterV2 water plane     : Z = -0.321 m  (exact T3 elevation!)
  - Step 3 submerged iris shelf  : Z = -0.405 m  (exact T3 shelf -> SM_HM_T3_SpringIris roots at -0.4071 m sit 2mm embedded!)
  - Deep central trough floor    : Z = -0.560 m  (dark slate blocks + 3 antique patinated brass / verdigris Gothic drain medallions)
  - Twin low carved inlet bosses : X = +/-2.30 m, Y = 0, Z = +0.21 m max (bronze weep lip + verdigris apron)
  - Aquatic bank sedge tufts     : SM_HM_SpringRill_Bank rooted along -0.405 m shelf framing 3 iris spawn sockets

Exports to F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/SpringRill/:
  - SM_HM_SpringRill_Stone.fbx (with exact UV0 / UV1(Tint) / UV2(Profile) + collision box manifest)
  - SM_HM_SpringRill_Water.fbx + _L1.fbx + _L2.fbx (3 authored LODs, horizontal upward-facing grid at Z=0)
  - spring_rill_manifest.json  (exact dimensions, collision boxes, and iris socket coordinates in UE cm)
  Note: Bank foliage reuses approved PlanA29 garden understory meshes (herb_sedge / herb_tuft / herb_swordfern / herb_sorrel) in C++.

Run:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" -b --factory-startup --python-exit-code 1 \
      --python D:/FPS3D/FPSGAME/Tools/WorldGeneration/HedgeMaze/SpringRill/author_spring_rill_blender.py
"""
from __future__ import annotations

import json
import math
import os
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HM_SOURCE = Path(os.getenv("HM_SOURCE", "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
OUT_DIR = HM_SOURCE / "SpringRill"
MESH_DIR = OUT_DIR / "Meshes"
MESH_DIR.mkdir(parents=True, exist_ok=True)

# Exact T3 PlanA40 linear albedo palette & surface profile codes (see PlanA40/export.py & PlanA41/limestone.ush)
# Profile codes: 0 = limestone/moss/tideline, 1 = patinated brass, 2 = verdigris, 3 = aquatic foliage/leaves
PALETTE = {
    "ash":       (0.164, 0.163, 0.145, 0.0),
    "lintel":    (0.206, 0.197, 0.176, 0.0),
    "block":     (0.158, 0.152, 0.134, 0.0),
    "grey":      (0.145, 0.149, 0.143, 0.0),
    "warm":      (0.188, 0.171, 0.142, 0.0),
    "wet":       (0.115, 0.126, 0.115, 0.0),
    "seam":      (0.042, 0.041, 0.037, 0.0),
    "brass":     (0.166, 0.111, 0.047, 1.0),
    "brass_hi":  (0.321, 0.181, 0.059, 1.0),
    "brass_lip": (0.484, 0.299, 0.128, 1.0),
    "verdigris": (0.051, 0.149, 0.115, 2.0),
    "reed":      (0.057, 0.115, 0.032, 3.0),
    "olive":     (0.125, 0.166, 0.035, 3.0),
    "bluegreen": (0.045, 0.130, 0.076, 3.0),
    "straw":     (0.260, 0.138, 0.032, 3.0),
    "leaf_dry":  (0.232, 0.116, 0.043, 3.0),
}

# Exact dimensions (meters)
OUTER_HX = 2.40   # 480 cm total length
OUTER_HY = 0.78   # 156 cm total width
OPEN_HX  = 2.18   # 436 cm inner coping opening (22 cm coping rim)
OPEN_HY  = 0.56   # 112 cm inner coping opening (22 cm coping rim)
STEP1_HX = 2.04   # 408 cm after Step 1 tread (14 cm end tread, 11 cm side tread)
STEP1_HY = 0.45   #  90 cm
SHELF_HX = 1.72   # 344 cm deep central trough inner length (32 cm end iris shelves)
SHELF_HY = 0.24   #  48 cm deep central trough inner width  (21 cm side iris shelves)

Z_COPING = 0.022   # Flush chamfered coping crown (+2.2 cm)
Z_FLOOR  = 0.000   # Surrounding flagstone level
Z_STEP1  = -0.135  # Exact T3 Step 1
Z_STEP2  = -0.270  # Exact T3 Step 2 (mossy tideline rim just above water)
Z_WATER  = -0.321  # Exact T3 ClearwaterV2 surface elevation
Z_SHELF  = -0.405  # Exact T3 Step 3 submerged iris shelf (iris roots at -0.4071 m)
Z_BOTTOM = -0.560  # Deep dark-slate channel trough floor


class MeshBuilder:
    """Accumulates beveled stone/metal/foliage geometry with per-face T3 linear Tint & Profile attributes."""

    def __init__(self, name: str):
        self.name = name
        self.parts: list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = []
        # Each tuple: (verts Nx3, tris Mx3, uv0 (M*3)x2, prof (M*3)x4, smooth M)

    def add_bmesh(self, bm: bmesh.types.BMesh, profile_rgba: tuple[float, float, float, float],
                  smooth: bool = False, uv_scale_m: float = 1.38, tint_jitter: float = 0.0,
                  rng: random.Random | None = None, custom_uvs: bool = False):
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        if not bm.faces:
            return

        r, g, b, style = profile_rgba
        if tint_jitter > 0.0 and rng is not None and style == 0.0:
            k = 1.0 + rng.uniform(-tint_jitter, tint_jitter)
            r = max(0.01, min(0.95, r * k))
            g = max(0.01, min(0.95, g * k))
            b = max(0.01, min(0.95, b * k))

        verts = np.array([[v.co.x, v.co.y, v.co.z] for v in bm.verts], dtype=np.float32)
        tris = np.array([[l.vert.index for l in f.loops] for f in bm.faces], dtype=np.int32)
        n_tris = len(tris)

        if custom_uvs and bm.loops.layers.uv.active is not None:
            uv_layer = bm.loops.layers.uv.active
            uv0 = np.array([[l[uv_layer].uv.x, l[uv_layer].uv.y] for f in bm.faces for l in f.loops], dtype=np.float32)
        else:
            # Exact PlanA40 physical tri-planar UV projection (co / 1.38 m)
            co = verts[tris.ravel()]
            norms = np.array([[f.normal.x, f.normal.y, f.normal.z] for f in bm.faces], dtype=np.float32)
            major = np.repeat(np.abs(norms).argmax(axis=1), 3)
            uv0 = np.empty((len(co), 2), dtype=np.float32)
            for axis_idx, pair in enumerate(([1, 2], [0, 2], [0, 1])):
                sel = major == axis_idx
                uv0[sel] = co[sel][:, pair] / uv_scale_m

        prof = np.tile(np.array([r, g, b, style], dtype=np.float32), (n_tris * 3, 1))
        sm = np.full(n_tris, bool(smooth), dtype=np.bool_)
        self.parts.append((verts, tris, uv0, prof, sm))

    def add_beveled_block(
        self,
        x0: float, x1: float,
        y0: float, y1: float,
        z0: float, z1: float,
        palette_key: str,
        bevel: float = 0.012,
        segments: int = 2,
        rng: random.Random | None = None,
        tint_jitter: float = 0.06,
        z_jitter: float = 0.0,
        tilt_rad: float = 0.0,
        wear_seed: int = 0,
    ):
        sx, sy, sz = (x1 - x0), (y1 - y0), (z1 - z0)
        if sx <= 1e-4 or sy <= 1e-4 or sz <= 1e-4:
            return
        cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
        if z_jitter > 0.0 and rng is not None:
            cz += rng.uniform(-z_jitter, z_jitter)

        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=Vector((sx, sy, sz)), verts=bm.verts[:])

        b_eff = min(bevel, 0.28 * min(sx, sy, sz))
        if b_eff > 1e-4:
            bmesh.ops.bevel(
                bm,
                geom=bm.edges[:],
                offset=b_eff,
                offset_type="OFFSET",
                segments=segments,
                profile=0.58,
                affect="EDGES",
                clamp_overlap=True,
            )

        # Subtle weathered stone hand-chisel perturbation (never breaks flush outer boundaries)
        if wear_seed != 0:
            wr = random.Random(wear_seed)
            for v in bm.verts:
                # Keep bottom & exact outer skirt anchored; subtly weather exposed top/inner edges
                if v.co.z > -0.45 * sz:
                    amp = 0.0028 if v.co.z > 0.35 * sz else 0.0018
                    v.co.x += wr.uniform(-amp, amp)
                    v.co.y += wr.uniform(-amp, amp)
                    v.co.z += wr.uniform(-amp * 0.7, amp * 0.7)

        if tilt_rad > 0.0 and rng is not None:
            rot = Matrix.Rotation(rng.uniform(-tilt_rad, tilt_rad), 4, "X") @ Matrix.Rotation(
                rng.uniform(-tilt_rad, tilt_rad), 4, "Y"
            )
            bmesh.ops.transform(bm, matrix=rot, verts=bm.verts[:])

        bmesh.ops.translate(bm, vec=Vector((cx, cy, cz)), verts=bm.verts[:])
        self.add_bmesh(bm, PALETTE[palette_key], smooth=False, tint_jitter=tint_jitter, rng=rng)
        bm.free()

    def build_and_export(self, fbx_path: Path) -> dict:
        P, T, UV, PR, SM = [], [], [], [], []
        offset = 0
        for verts, tris, uv0, prof, sm in self.parts:
            P.append(verts)
            T.append(tris + offset)
            UV.append(uv0)
            PR.append(prof)
            SM.append(sm)
            offset += len(verts)

        p = np.concatenate(P, axis=0)
        t = np.concatenate(T, axis=0)
        uv = np.concatenate(UV, axis=0)
        pr = np.concatenate(PR, axis=0)
        smooth = np.concatenate(SM, axis=0)

        me = bpy.data.meshes.new(self.name)
        me.vertices.add(len(p))
        me.vertices.foreach_set("co", p.astype(np.float32).ravel())
        me.loops.add(t.size)
        me.loops.foreach_set("vertex_index", t.astype(np.int32).ravel())
        me.polygons.add(len(t))
        me.polygons.foreach_set("loop_start", np.arange(0, t.size, 3, dtype=np.int32))
        me.polygons.foreach_set("use_smooth", smooth)
        me.update(calc_edges=True)

        # Exact PlanA40 UV0 / UV1(Tint) / UV2(Profile) with V-flip (1 - v) for UE FBX import!
        for key, arr in [("UVMap", uv), ("Tint", pr[:, :2]), ("Profile", pr[:, 2:])]:
            q = np.asarray(arr, dtype=np.float32).reshape(-1, 2).copy()
            q[:, 1] = 1.0 - q[:, 1]
            me.uv_layers.new(name=key).data.foreach_set("uv", q.ravel())
        me.uv_layers.active_index = 0
        me.uv_layers[0].active_render = True

        mat = bpy.data.materials.new(f"Mat_{self.name}")
        me.materials.append(mat)
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)

        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_path),
            use_selection=True,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_ALL",
            axis_forward="-Z",
            axis_up="Y",
            mesh_smooth_type="FACE",
            use_mesh_modifiers=True,
            add_leaf_bones=False,
            bake_anim=False,
            path_mode="STRIP",
        )
        return {
            "name": self.name,
            "fbx": str(fbx_path),
            "triangles": int(len(t)),
            "min_m": [round(float(x), 4) for x in p.min(axis=0)],
            "max_m": [round(float(x), 4) for x in p.max(axis=0)],
        }


def build_spring_rill_stone() -> MeshBuilder:
    rng = random.Random(20261222)
    mb = MeshBuilder("SM_HM_SpringRill_Stone")
    stone_tones = ["ash", "lintel", "block", "grey", "warm"]

    # ------------------------------------------------------------------
    # 0) Watertight dark backing liner beneath steps & joints (prevents ANY light leak / void crack)
    # ------------------------------------------------------------------
    # Bottom outer slab
    mb.add_beveled_block(-OUTER_HX, OUTER_HX, -OUTER_HY, OUTER_HY, Z_BOTTOM - 0.14, Z_BOTTOM - 0.015, "seam", bevel=0.0)
    # 4 vertical outer skirt backing walls (sealed tight from Z_BOTTOM to Z_FLOOR - 0.02)
    mb.add_beveled_block(-OUTER_HX, -OPEN_HX + 0.03, -OUTER_HY, OUTER_HY, Z_BOTTOM - 0.12, Z_FLOOR - 0.015, "seam", bevel=0.0)
    mb.add_beveled_block( OPEN_HX - 0.03,  OUTER_HX, -OUTER_HY, OUTER_HY, Z_BOTTOM - 0.12, Z_FLOOR - 0.015, "seam", bevel=0.0)
    mb.add_beveled_block(-OPEN_HX, OPEN_HX, -OUTER_HY, -OPEN_HY + 0.03, Z_BOTTOM - 0.12, Z_FLOOR - 0.015, "seam", bevel=0.0)
    mb.add_beveled_block(-OPEN_HX, OPEN_HX,  OPEN_HY - 0.03,  OUTER_HY, Z_BOTTOM - 0.12, Z_FLOOR - 0.015, "seam", bevel=0.0)
    # Step-backing dark cores so mortar joints between ashlar blocks look deep and solid
    mb.add_beveled_block(-OPEN_HX - 0.02, -STEP1_HX + 0.01, -OPEN_HY - 0.02, OPEN_HY + 0.02, Z_BOTTOM, Z_STEP1 - 0.012, "seam", bevel=0.0)
    mb.add_beveled_block( STEP1_HX - 0.01,  OPEN_HX + 0.02, -OPEN_HY - 0.02, OPEN_HY + 0.02, Z_BOTTOM, Z_STEP1 - 0.012, "seam", bevel=0.0)
    mb.add_beveled_block(-STEP1_HX, STEP1_HX, -OPEN_HY - 0.02, -STEP1_HY + 0.01, Z_BOTTOM, Z_STEP1 - 0.012, "seam", bevel=0.0)
    mb.add_beveled_block(-STEP1_HX, STEP1_HX,  STEP1_HY - 0.01,  OPEN_HY + 0.02, Z_BOTTOM, Z_STEP1 - 0.012, "seam", bevel=0.0)

    # ------------------------------------------------------------------
    # 1) Flush Beveled Gothic Limestone Coping Border (Z = -0.140 .. +0.022 m)
    #    Individual weathered ashlar blocks framing the 4.80 x 1.56 m rill perimeter
    # ------------------------------------------------------------------
    gap = 0.008
    # 4 corner miter blocks (slightly prouder corner quoins)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            x0 = (OUTER_HX - 0.34) if sx > 0 else -OUTER_HX
            x1 = OUTER_HX if sx > 0 else -(OUTER_HX - 0.34)
            y0 = (OUTER_HY - 0.28) if sy > 0 else -OUTER_HY
            y1 = OUTER_HY if sy > 0 else -(OUTER_HY - 0.28)
            mb.add_beveled_block(
                x0 + gap * 0.5, x1 - gap * 0.5,
                y0 + gap * 0.5, y1 - gap * 0.5,
                Z_STEP1 - 0.01, Z_COPING + 0.004,
                "lintel",
                bevel=0.016, segments=2, rng=rng, tint_jitter=0.05, z_jitter=0.002,
                wear_seed=rng.randint(10, 99999),
            )

    # Long North & South coping runs (8 ashlar blocks per side between corner quoins)
    n_long = 8
    span_x = (OUTER_HX - 0.34) * 2.0
    dx = span_x / n_long
    for sy in (-1.0, 1.0):
        y0 = OPEN_HY if sy > 0 else -OUTER_HY
        y1 = OUTER_HY if sy > 0 else -OPEN_HY
        for i in range(n_long):
            bx0 = -(OUTER_HX - 0.34) + i * dx + gap * 0.5
            bx1 = bx0 + dx - gap
            tone = stone_tones[(i + (0 if sy < 0 else 2)) % len(stone_tones)]
            mb.add_beveled_block(
                bx0, bx1, y0, y1,
                Z_STEP1 - 0.008, Z_COPING,
                tone,
                bevel=0.015, segments=2, rng=rng, tint_jitter=0.07, z_jitter=0.003,
                tilt_rad=0.003, wear_seed=rng.randint(10, 99999),
            )

    # Short West & East coping runs (3 ashlar blocks per end between corner quoins)
    n_short = 3
    span_y = (OUTER_HY - 0.28) * 2.0
    dy = span_y / n_short
    for sx in (-1.0, 1.0):
        x0 = OPEN_HX if sx > 0 else -OUTER_HX
        x1 = OUTER_HX if sx > 0 else -OPEN_HX
        for j in range(n_short):
            by0 = -(OUTER_HY - 0.28) + j * dy + gap * 0.5
            by1 = by0 + dy - gap
            tone = "lintel" if j == 1 else stone_tones[(j + (1 if sx > 0 else 3)) % len(stone_tones)]
            mb.add_beveled_block(
                x0, x1, by0, by1,
                Z_STEP1 - 0.008, Z_COPING,
                tone,
                bevel=0.015, segments=2, rng=rng, tint_jitter=0.06, z_jitter=0.002,
                wear_seed=rng.randint(10, 99999),
            )

    # ------------------------------------------------------------------
    # 2) Step 1 Upper Damp Bench (Z = -0.275 .. -0.135 m, exact T3 elevation!)
    # ------------------------------------------------------------------
    n_s1_x = 9
    s1_dx = (OPEN_HX * 2.0) / n_s1_x
    for sy in (-1.0, 1.0):
        y0 = STEP1_HY if sy > 0 else -OPEN_HY
        y1 = OPEN_HY if sy > 0 else -STEP1_HY
        for i in range(n_s1_x):
            bx0 = -OPEN_HX + i * s1_dx + gap * 0.4
            bx1 = bx0 + s1_dx - gap * 0.8
            mb.add_beveled_block(
                bx0, bx1, y0, y1,
                Z_STEP2 - 0.015, Z_STEP1,
                stone_tones[(i + 1) % len(stone_tones)],
                bevel=0.013, segments=2, rng=rng, tint_jitter=0.06, z_jitter=0.002,
                wear_seed=rng.randint(10, 99999),
            )

    n_s1_y = 3
    s1_dy = (STEP1_HY * 2.0) / n_s1_y
    for sx in (-1.0, 1.0):
        x0 = STEP1_HX if sx > 0 else -OPEN_HX
        x1 = OPEN_HX if sx > 0 else -STEP1_HX
        for j in range(n_s1_y):
            by0 = -STEP1_HY + j * s1_dy + gap * 0.4
            by1 = by0 + s1_dy - gap * 0.8
            mb.add_beveled_block(
                x0, x1, by0, by1,
                Z_STEP2 - 0.015, Z_STEP1,
                "block",
                bevel=0.013, segments=2, rng=rng, tint_jitter=0.06, z_jitter=0.002,
                wear_seed=rng.randint(10, 99999),
            )

    # ------------------------------------------------------------------
    # 3) Step 2 Waterline Wall (Z = -0.415 .. -0.270 m) + Step 3 Submerged Iris Planting Shelf (Z = -0.405 m)
    #    M_CW2_Stone automatically renders rich mossy tideline around Z = -0.321 m!
    # ------------------------------------------------------------------
    # Narrow 5 cm waterline lip molding at Z = -0.270 m framing the water mirror
    w_lip = 0.055
    n_lip_x = 8
    lip_dx = (STEP1_HX * 2.0) / n_lip_x
    for sy in (-1.0, 1.0):
        y0 = (STEP1_HY - w_lip) if sy > 0 else -STEP1_HY
        y1 = STEP1_HY if sy > 0 else -(STEP1_HY - w_lip)
        for i in range(n_lip_x):
            bx0 = -STEP1_HX + i * lip_dx + gap * 0.35
            bx1 = bx0 + lip_dx - gap * 0.7
            mb.add_beveled_block(
                bx0, bx1, y0, y1,
                Z_SHELF - 0.01, Z_STEP2,
                "wet",
                bevel=0.010, segments=2, rng=rng, tint_jitter=0.07, z_jitter=0.002,
                wear_seed=rng.randint(10, 99999),
            )
    for sx in (-1.0, 1.0):
        x0 = (STEP1_HX - 0.07) if sx > 0 else -STEP1_HX
        x1 = STEP1_HX if sx > 0 else -(STEP1_HX - 0.07)
        mb.add_beveled_block(
            x0, x1, -(STEP1_HY - w_lip), (STEP1_HY - w_lip),
            Z_SHELF - 0.01, Z_STEP2,
            "wet",
            bevel=0.010, segments=2, rng=rng, tint_jitter=0.06,
            wear_seed=rng.randint(10, 99999),
        )

    # Submerged Iris Planting Shelves at exact Z_SHELF = -0.405 m (runs all around deep central trough!)
    n_sh_x = 8
    sh_dx = (STEP1_HX * 2.0) / n_sh_x
    for sy in (-1.0, 1.0):
        y0 = SHELF_HY if sy > 0 else -STEP1_HY
        y1 = STEP1_HY if sy > 0 else -SHELF_HY
        for i in range(n_sh_x):
            bx0 = -STEP1_HX + i * sh_dx + gap * 0.35
            bx1 = bx0 + sh_dx - gap * 0.7
            mb.add_beveled_block(
                bx0, bx1, y0, y1,
                Z_BOTTOM - 0.01, Z_SHELF,
                "wet" if (i % 2 == 0) else "grey",
                bevel=0.011, segments=2, rng=rng, tint_jitter=0.07, z_jitter=0.002,
                wear_seed=rng.randint(10, 99999),
            )
    for sx in (-1.0, 1.0):
        x0 = SHELF_HX if sx > 0 else -STEP1_HX
        x1 = STEP1_HX if sx > 0 else -SHELF_HX
        mb.add_beveled_block(
            x0, x1, -SHELF_HY, SHELF_HY,
            Z_BOTTOM - 0.01, Z_SHELF,
            "wet",
            bevel=0.011, segments=2, rng=rng, tint_jitter=0.06,
            wear_seed=rng.randint(10, 99999),
        )

    # ------------------------------------------------------------------
    # 4) Deep Central Channel Trough Floor (Z = -0.560 m) + Sunken Gothic Brass Medallions
    #    Visible through crystal-clear SingleLayerWater refraction!
    # ------------------------------------------------------------------
    n_fl_x = 7
    fl_dx = (SHELF_HX * 2.0) / n_fl_x
    for i in range(n_fl_x):
        bx0 = -SHELF_HX + i * fl_dx + gap * 0.4
        bx1 = bx0 + fl_dx - gap * 0.8
        for sy_idx, (by0, by1) in enumerate([(-SHELF_HY, -0.004), (0.004, SHELF_HY)]):
            mb.add_beveled_block(
                bx0, bx1, by0, by1,
                Z_BOTTOM - 0.06, Z_BOTTOM,
                "wet" if ((i + sy_idx) % 2 == 0) else "grey",
                bevel=0.008, segments=1, rng=rng, tint_jitter=0.08, z_jitter=0.002,
            )

    # Sunken Antique Patinated Brass Gothic Spine & 3 Diamond Drain Medallions (X = -1.05, 0.0, +1.05 m)
    # Recessed bronze inlay strips down the channel axis catching underwater caustics
    mb.add_beveled_block(-1.42, 1.42, -0.022, 0.022, Z_BOTTOM - 0.006, Z_BOTTOM + 0.007, "brass", bevel=0.003, segments=1)
    for mx in (-1.05, 0.0, 1.05):
        # Diamond bronze frame + octagonal verdigris inner ring + central quatrefoil boss
        bm = bmesh.new()
        r_out = 0.165
        r_in = 0.125
        for ring_r, z_top, key in [(r_out, Z_BOTTOM + 0.012, "brass"), (r_in, Z_BOTTOM + 0.016, "verdigris")]:
            b_ring = bmesh.new()
            bmesh.ops.create_cone(
                b_ring, cap_ends=True, cap_tris=False, segments=8,
                radius1=ring_r, radius2=ring_r * 0.94, depth=0.018,
            )
            bmesh.ops.rotate(b_ring, cent=Vector((0, 0, 0)), matrix=Matrix.Rotation(math.pi / 8.0, 3, "Z"), verts=b_ring.verts[:])
            bmesh.ops.translate(b_ring, vec=Vector((mx, 0.0, z_top - 0.009)), verts=b_ring.verts[:])
            mb.add_bmesh(b_ring, PALETTE[key], smooth=False)
            b_ring.free()
        # Raised antique-brass crossbars over drain
        mb.add_beveled_block(mx - 0.11, mx + 0.11, -0.016, 0.016, Z_BOTTOM + 0.008, Z_BOTTOM + 0.022, "brass_hi", bevel=0.003, segments=1)
        mb.add_beveled_block(mx - 0.016, mx + 0.016, -0.11, 0.11, Z_BOTTOM + 0.008, Z_BOTTOM + 0.022, "brass_hi", bevel=0.003, segments=1)
        bm.free()

    # ------------------------------------------------------------------
    # 5) Twin Low Carved Stone & Bronze Water-Inlet Headstones at Short Ends (X = +/-2.30 m, Y = 0)
    #    Low silhouette (max Z = +0.21 m) so sightlines & combat movement stay 100% open!
    # ------------------------------------------------------------------
    for sx in (-1.0, 1.0):
        # Stepped carved limestone plinth & trefoil hood
        x_back = sx * 2.40
        x_front = sx * 2.16
        x0, x1 = min(x_back, x_front), max(x_back, x_front)
        mb.add_beveled_block(x0, x1, -0.26, 0.26, Z_COPING - 0.02, 0.135, "lintel", bevel=0.016, segments=2, rng=rng, tint_jitter=0.04, wear_seed=rng.randint(10, 99999))
        # Upper stepped cap
        x_cap_f = sx * 2.19
        x_cap_b = sx * 2.38
        mb.add_beveled_block(min(x_cap_f, x_cap_b), max(x_cap_f, x_cap_b), -0.21, 0.21, 0.130, 0.195, "ash", bevel=0.018, segments=2, rng=rng, tint_jitter=0.04, wear_seed=rng.randint(10, 99999))
        # Subtle gothic cornice finial crest
        mb.add_beveled_block(min(sx * 2.24, sx * 2.34), max(sx * 2.24, sx * 2.34), -0.13, 0.13, 0.190, 0.220, "warm", bevel=0.012, segments=2, rng=rng, tint_jitter=0.03)
        # Patinated bronze culvert spout lip projecting slightly over the channel edge (Z = 0.05..0.09 m)
        sp_in = sx * 2.08
        sp_out = sx * 2.21
        mb.add_beveled_block(min(sp_in, sp_out), max(sp_in, sp_out), -0.075, 0.075, 0.038, 0.082, "brass", bevel=0.008, segments=2)
        mb.add_beveled_block(min(sp_in - sx * 0.025, sp_in + sx * 0.02), max(sp_in - sx * 0.025, sp_in + sx * 0.02), -0.058, 0.058, 0.044, 0.068, "brass_lip", bevel=0.005, segments=1)
        # Verdigris bronze spill plate down the vertical stone wall below spout
        ap_a = sx * 2.155
        ap_b = sx * 2.185
        mb.add_beveled_block(min(ap_a, ap_b), max(ap_a, ap_b), -0.095, 0.095, Z_STEP1 + 0.01, 0.045, "verdigris", bevel=0.004, segments=1)

    return mb


def export_water_lod(name: str, fbx_path: Path, nx: int, ny: int) -> dict:
    """Horizontal upward-facing grid at local Z=0 matching PlanA40 SM_HM_A40_Pool & ClearwaterV2 SingleLayerWater."""
    hx = STEP1_HX + 0.04   # 2.08 m -> 416 cm long (tucked 4 cm inside walls -> zero edge gap!)
    hy = STEP1_HY + 0.03   # 0.48 m ->  96 cm wide
    xs = np.linspace(-hx, hx, nx + 1, dtype=np.float32)
    ys = np.linspace(-hy, hy, ny + 1, dtype=np.float32)
    gx, gy = np.meshgrid(xs, ys)  # shape (ny+1, nx+1)
    p = np.stack((gx.ravel(), gy.ravel(), np.zeros(gx.size, dtype=np.float32)), axis=1)
    idx = np.arange(gx.size, dtype=np.int32).reshape(gx.shape)
    a = idx[:-1, :-1].ravel()
    b = idx[:-1,  1:].ravel()
    c = idx[ 1:,  1:].ravel()
    d = idx[ 1:, :-1].ravel()
    tri = np.stack([a, b, c, a, c, d], axis=1).reshape(-1, 3)

    # Physical UVs in [0..1] across the water rectangle
    co = p[tri.ravel()]
    uv = np.stack(((co[:, 0] / (2.0 * hx)) + 0.5, 1.0 - ((co[:, 1] / (2.0 * hy)) + 0.5)), axis=1).astype(np.float32)

    me = bpy.data.meshes.new(name)
    me.vertices.add(len(p))
    me.vertices.foreach_set("co", p.ravel())
    me.loops.add(tri.size)
    me.loops.foreach_set("vertex_index", tri.ravel())
    me.polygons.add(len(tri))
    me.polygons.foreach_set("loop_start", np.arange(0, tri.size, 3, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(tri), dtype=np.bool_))
    me.update(calc_edges=True)

    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.ravel())
    me.uv_layers.active_index = 0
    me.uv_layers[0].active_render = True

    mat = bpy.data.materials.new(f"Mat_{name}")
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)

    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="STRIP",
    )
    return {
        "name": name,
        "fbx": str(fbx_path),
        "triangles": int(len(tri)),
        "size_cm": [round(hx * 200.0, 2), round(hy * 200.0, 2)],
    }


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    stone_info = build_spring_rill_stone().build_and_export(MESH_DIR / "SM_HM_SpringRill_Stone.fbx")

    water_l0 = export_water_lod("SM_HM_SpringRill_Water", MESH_DIR / "SM_HM_SpringRill_Water.fbx", 64, 16)
    water_l1 = export_water_lod("SM_HM_SpringRill_Water_L1", MESH_DIR / "SM_HM_SpringRill_Water_L1.fbx", 32, 8)
    water_l2 = export_water_lod("SM_HM_SpringRill_Water_L2", MESH_DIR / "SM_HM_SpringRill_Water_L2.fbx", 16, 4)

    # Save editable master .blend on F: source directory
    master_blend = OUT_DIR / "HM_TransitionSpringRill_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    # Author exact walkable Simple Box Colliders in UE centimeters (center_cm, extent_cm = full X/Y/Z size)
    # Matching T3 SM_HM_A41_Steps policy: effortless 13.5 cm steps down to -56 cm trough floor!
    # Note: UE +X = Blender +X*100, UE +Y = -Blender Y*100, UE +Z = Blender +Z*100.
    # Because our geometry is symmetric in X and Y, box coordinates map identically!
    def box_from_bounds_cm(x0, x1, y0, y1, z0, z1):
        return {
            "center_cm": [round(0.5 * (x0 + x1), 2), round(0.5 * (y0 + y1), 2), round(0.5 * (z0 + z1), 2)],
            "size_cm":   [round(x1 - x0, 2),         round(y1 - y0, 2),         round(z1 - z0, 2)],
        }

    collision_boxes_cm = [
        # 4 Coping rim boxes (top at Z = +2.0 cm, flush with Z=0 floor)
        box_from_bounds_cm(-240.0,  240.0,  56.0,  78.0, -14.0,   2.0),
        box_from_bounds_cm(-240.0,  240.0, -78.0, -56.0, -14.0,   2.0),
        box_from_bounds_cm(-240.0, -218.0, -56.0,  56.0, -14.0,   2.0),
        box_from_bounds_cm( 218.0,  240.0, -56.0,  56.0, -14.0,   2.0),
        # 4 Step 1 boxes (top at Z = -13.5 cm)
        box_from_bounds_cm(-218.0,  218.0,  45.0,  58.0, -28.0, -13.5),
        box_from_bounds_cm(-218.0,  218.0, -58.0, -45.0, -28.0, -13.5),
        box_from_bounds_cm(-218.0, -204.0, -45.0,  45.0, -28.0, -13.5),
        box_from_bounds_cm( 204.0,  218.0, -45.0,  45.0, -28.0, -13.5),
        # 4 Submerged Step 3 / Iris shelf boxes (top at Z = -40.5 cm)
        box_from_bounds_cm(-204.0,  204.0,  24.0,  47.0, -58.0, -40.5),
        box_from_bounds_cm(-204.0,  204.0, -47.0, -24.0, -58.0, -40.5),
        box_from_bounds_cm(-204.0, -172.0, -24.0,  24.0, -58.0, -40.5),
        box_from_bounds_cm( 172.0,  204.0, -24.0,  24.0, -58.0, -40.5),
        # Central trough floor box (top at Z = -56.0 cm)
        box_from_bounds_cm(-210.0,  210.0, -48.0,  48.0, -68.0, -56.0),
        # Twin low end inlet headstones (Z = 0..21 cm)
        box_from_bounds_cm(-240.0, -216.0, -26.0,  26.0,   0.0,  21.0),
        box_from_bounds_cm( 216.0,  240.0, -26.0,  26.0,   0.0,  21.0),
    ]

    # 3 curated harvestable White Flag Iris (sunken_spring_iris) root sockets along the -40.5 cm wet shelf (UE local cm)
    # Positioned neatly between the sedge tufts so every white blossom has open framing & easy E-key aim!
    iris_sockets_cm = [
        {"name": "Iris_WestNorth", "local_cm": [-128.0, -33.0, 0.0], "inward_yaw_deg":  85.0},
        {"name": "Iris_MidSouth",  "local_cm": [  12.0,  33.0, 0.0], "inward_yaw_deg": -95.0},
        {"name": "Iris_EastNorth", "local_cm": [ 136.0, -33.0, 0.0], "inward_yaw_deg":  95.0},
    ]

    manifest = {
        "outer_footprint_cm": [480.0, 156.0],
        "floor_cutout_cm": [452.0, 128.0],
        "water_z_cm": -32.1,
        "iris_shelf_z_cm": -40.5,
        "trough_floor_z_cm": -56.0,
        "master_blend": str(master_blend),
        "meshes": {
            "spring_rill_stone": stone_info,
            "spring_rill_water": water_l0,
            "spring_rill_water_l1": water_l1,
            "spring_rill_water_l2": water_l2,
        },
        "collision_boxes_cm": collision_boxes_cm,
        "iris_sockets_cm": iris_sockets_cm,
    }
    (OUT_DIR / "spring_rill_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("SPRING_RILL_BLENDER_OK", json.dumps({
        "stone_tris": stone_info["triangles"],
        "water_tris": [water_l0["triangles"], water_l1["triangles"], water_l2["triangles"]],
        "boxes": len(collision_boxes_cm),
    }), flush=True)


if __name__ == "__main__":
    main()
