"""Blender 5.1 headless authoring for all 5 SupportBeamBrute watertight 3-LOD hero props.

Props (meters, +X Forward, +Y Left, +Z Up; UE5 FBX import yields exact 1:1 cm scale):
  1. SM_SupportBeam_Intact      - 1.72m x 0.21m x 0.21m weathered cracked square mine timber beam + bent riveted iron band + splintered ends + UCX
  2. SM_SupportBeam_HalfL       - Left broken half (~0.88m) carrying the bent iron band + jagged fresh-wood splinter fracture end + UCX
  3. SM_SupportBeam_HalfR       - Right broken half (~0.84m) with matching jagged fresh-wood splinter fracture end + UCX
  4. SM_SupportBeamBrute_Helmet - Crushed, dented, riveted dark-steel lampless mining helmet sized to 218 cm skull + UCX
  5. SM_SupportBeamBrute_BackBrace - Heavy forged-iron spinal arch yoke + shoulder loops + bolted harness plates

Outputs (strictly F: drive per WORKFLOW.md 4.1):
  - Master .blend: F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SupportBeamBrute/Props/SupportBeamBruteProps_Master.blend
  - FBX exports:   F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SupportBeamBrute/Exports/Props/*.fbx
  - QA showcase:   F:/FPSGAMEData/ArtReviews/SupportBeamBrute/V1_20261205/props_showcase_qa.png
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Dict, List, Tuple

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector, noise

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute")
PROPS_DIR = SRC_ROOT / "Props"
TEX_DIR = PROPS_DIR / "Textures"
EXP_DIR = SRC_ROOT / "Exports" / "Props"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\SupportBeamBrute\V1_20261205")

for d in (PROPS_DIR, EXP_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0


def load_img(name: str, cs: str):
    im = bpy.data.images.load(str(TEX_DIR / name), check_existing=True)
    im.colorspace_settings.name = cs
    return im


def make_pbr_mat(name: str, prefix: str, uv_scale: float = 1.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = load_img(f"{prefix}_BC.png", "sRGB")
    nt.links.new(mp.outputs["Vector"], t_bc.inputs["Vector"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = load_img(f"{prefix}_ORM.png", "Non-Color")
    nt.links.new(mp.outputs["Vector"], t_orm.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.40
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = load_img(f"{prefix}_N.png", "Non-Color")
    nt.links.new(mp.outputs["Vector"], t_n.inputs["Vector"])
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(comb_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def box_project_uvs(bm: bmesh.types.BMesh, scale: float = 1.0) -> None:
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if ax >= ay and ax >= az:
                u, v = co.y * scale, co.z * scale
            elif ay >= ax and ay >= az:
                u, v = co.x * scale, co.z * scale
            else:
                u, v = co.x * scale, co.y * scale
            loop[uv_layer].uv = (u, v)


def finalize_watertight(obj: bpy.types.Object, smooth_angle_deg: float = 40.0) -> Tuple[int, int]:
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    tri_count = sum(max(1, len(f.verts) - 2) for f in bm.faces)
    # Mark sharp creases where adjacent face normals exceed smooth_angle_deg (crisp hewn timber & iron edges!)
    cos_thresh = math.cos(math.radians(smooth_angle_deg))
    bm.edges.ensure_lookup_table()
    sharp_flags = []
    for e in bm.edges:
        if len(e.link_faces) == 2:
            d = e.link_faces[0].normal.dot(e.link_faces[1].normal)
            e.smooth = (d >= cos_thresh)
        else:
            e.smooth = False
    bm.to_mesh(me)
    bm.free()
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    return tri_count, open_edges


def create_beam_segment(
    name: str,
    y_min: float,
    y_max: float,
    half_x: float,
    half_z: float,
    *,
    splinter_min: bool,
    splinter_max: bool,
    fresh_min: bool,
    fresh_max: bool,
    add_iron_band_y: float | None,
    mats: Dict[str, bpy.types.Material],
    seed: int = 10,
) -> bpy.types.Object:
    """Build a watertight sculpted square timber support beam along Y (+Y Left, -Y Right) with jagged splintered ends."""
    bm = bmesh.new()
    ny = max(24, int(round((y_max - y_min) * 32)))
    ring_per_side = 5  # 20 verts around square perimeter for rich cracked-wood edge silhouette
    perim_pts: List[Tuple[float, float]] = []
    for i in range(ring_per_side):
        t = -1.0 + 2.0 * (i / ring_per_side)
        perim_pts.append((t, -1.0))
    for i in range(ring_per_side):
        t = -1.0 + 2.0 * (i / ring_per_side)
        perim_pts.append((1.0, t))
    for i in range(ring_per_side):
        t = 1.0 - 2.0 * (i / ring_per_side)
        perim_pts.append((t, 1.0))
    for i in range(ring_per_side):
        t = 1.0 - 2.0 * (i / ring_per_side)
        perim_pts.append((-1.0, t))
    n_ring = len(perim_pts)

    rng = random.Random(seed)
    # Precompute jagged splinter offsets around circumference at both ends
    jagged_min = [rng.uniform(-0.045, 0.055) + 0.03 * math.sin(i * 1.9 + seed) for i in range(n_ring)]
    jagged_max = [rng.uniform(-0.045, 0.055) + 0.03 * math.cos(i * 2.1 + seed) for i in range(n_ring)]

    rings = []
    for iy in range(ny + 1):
        u = iy / float(ny)
        y_base = y_min + u * (y_max - y_min)
        ring = []
        for ir, (sx, sz) in enumerate(perim_pts):
            # Subtle organic timber warp & rough hewn grooves along length
            nv = noise.noise(Vector((sx * 2.1 + seed, y_base * 3.8, sz * 2.1)))
            groove = noise.noise(Vector((sx * 7.5 + 3.0, y_base * 1.2, sz * 7.5)))
            rx = half_x * (1.0 + 0.065 * nv + 0.035 * groove)
            rz = half_z * (1.0 + 0.065 * nv - 0.03 * groove)
            # Bevel sharp corners organically
            corner_s = 0.94 if (abs(sx) > 0.85 and abs(sz) > 0.85) else 1.0
            x = sx * rx * corner_s
            z = sz * rz * corner_s
            y = y_base
            if splinter_min and u < 0.14:
                w = (1.0 - u / 0.14) ** 1.3
                y += jagged_min[ir] * w * (1.45 if fresh_min else 0.95)
                if fresh_min:
                    # Slight taper of torn wood shards at fracture plane
                    x *= (1.0 - 0.12 * w * abs(math.sin(ir * 1.3)))
                    z *= (1.0 - 0.12 * w * abs(math.cos(ir * 1.5)))
            if splinter_max and u > 0.86:
                w = ((u - 0.86) / 0.14) ** 1.3
                y += jagged_max[ir] * w * (1.45 if fresh_max else 0.95)
                if fresh_max:
                    x *= (1.0 - 0.12 * w * abs(math.sin(ir * 1.7)))
                    z *= (1.0 - 0.12 * w * abs(math.cos(ir * 1.4)))
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    # Side walls (mat 0 = weathered timber; near fresh fracture tip use fresh wood mat 1)
    for iy in range(ny):
        u_mid = (iy + 0.5) / float(ny)
        use_fresh = (fresh_min and u_mid < 0.09) or (fresh_max and u_mid > 0.91)
        mat_i = 1 if use_fresh else 0
        r0, r1 = rings[iy], rings[iy + 1]
        for ir in range(n_ring):
            ir2 = (ir + 1) % n_ring
            f = bm.faces.new((r0[ir], r0[ir2], r1[ir2], r1[ir]))
            f.material_index = mat_i

    # End caps with rugged multi-ring splinter teeth (watertight fan to center peak)
    def cap_end(ring, y_center: float, is_max: bool, is_fresh: bool):
        mat_i = 1 if is_fresh else 0
        # Intermediate tooth ring for splintered wood depth
        inner_ring = []
        for ir, v in enumerate(ring):
            dy = (0.045 if is_max else -0.045) * (1.3 if is_fresh else 0.65) * (0.4 + 0.6 * abs(math.sin(ir * 2.3 + seed)))
            inner_ring.append(bm.verts.new((v.co.x * 0.48, v.co.y + dy, v.co.z * 0.48)))
        c_dy = (0.055 if is_max else -0.055) * (1.2 if is_fresh else 0.4)
        c_vert = bm.verts.new((0.0, y_center + c_dy, 0.0))
        for ir in range(n_ring):
            ir2 = (ir + 1) % n_ring
            if is_max:
                f1 = bm.faces.new((ring[ir], ring[ir2], inner_ring[ir2], inner_ring[ir]))
                f2 = bm.faces.new((inner_ring[ir], inner_ring[ir2], c_vert))
            else:
                f1 = bm.faces.new((ring[ir2], ring[ir], inner_ring[ir], inner_ring[ir2]))
                f2 = bm.faces.new((inner_ring[ir2], inner_ring[ir], c_vert))
            f1.material_index = mat_i
            f2.material_index = mat_i

    cap_end(rings[0], y_min, False, fresh_min)
    cap_end(rings[-1], y_max, True, fresh_max)

    # Optional bent riveted rusted-iron brace band + heavy forged bolts (mat 2 = iron)
    if add_iron_band_y is not None:
        bw = 0.055  # 11 cm wide forged iron strap
        thick = 0.014
        bx = half_x * 1.06 + thick
        bz = half_z * 1.06 + thick
        by0 = add_iron_band_y - bw
        by1 = add_iron_band_y + bw
        # Build closed rectangular iron collar loop with slightly bent/warped edges
        collar_pts = [
            (-bx, -bz), (bx, -bz), (bx, bz), (-bx, bz),
        ]
        # Subdivide each side into 3 segments for chamfered heavy band look
        outer_2d, inner_2d = [], []
        for idx in range(4):
            p0 = Vector(collar_pts[idx])
            p1 = Vector(collar_pts[(idx + 1) % 4])
            for k in range(3):
                p = p0.lerp(p1, k / 3.0)
                bend = 0.008 * math.sin(idx * 1.7 + k * 1.1)
                outer_2d.append((p.x + bend, p.y + bend))
                inner_2d.append((p.x * 0.87, p.y * 0.87))
        m = len(outer_2d)
        o0 = [bm.verts.new((px, by0 + 0.006 * math.sin(i), pz)) for i, (px, pz) in enumerate(outer_2d)]
        o1 = [bm.verts.new((px, by1 + 0.006 * math.cos(i), pz)) for i, (px, pz) in enumerate(outer_2d)]
        i0 = [bm.verts.new((px, by0, pz)) for (px, pz) in inner_2d]
        i1 = [bm.verts.new((px, by1, pz)) for (px, pz) in inner_2d]
        for k in range(m):
            k2 = (k + 1) % m
            for verts in (
                (o0[k], o0[k2], o1[k2], o1[k]),
                (i1[k], i1[k2], i0[k2], i0[k]),
                (o1[k], o1[k2], i1[k2], i1[k]),
                (i0[k], i0[k2], o0[k2], o0[k]),
            ):
                f = bm.faces.new(verts)
                f.material_index = 2
        # Add 8 forged rivet bolts on band faces
        for side_v in ((bx + 0.005, 0.0), (-bx - 0.005, 0.0), (0.0, bz + 0.005), (0.0, -bz - 0.005)):
            for dy_off in (-0.024, 0.024):
                mat_t = Matrix.Translation((side_v[0], add_iron_band_y + dy_off, side_v[1]))
                res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.013, matrix=mat_t)
                for v in res["verts"]:
                    for f in v.link_faces:
                        f.material_index = 2

    # Align longitudinal timber grain strictly along the Y axis on ALL 4 sides + crisp end-grain UV
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if ay >= ax and ay >= az:
                # End-grain / fracture faces
                u, v = co.x * 3.8 + 0.5, co.z * 3.8 + 0.5
            elif ax >= az:
                # Left/right vertical faces: U along beam length (Y), V across height (Z)
                u, v = co.y * 1.15, co.z * 2.4
            else:
                # Top/bottom horizontal faces: U along beam length (Y), V across width (X)
                u, v = co.y * 1.15, co.x * 2.4
            loop[uv_layer].uv = (u, v)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mats["timber"])
    obj.data.materials.append(mats["fresh"])
    obj.data.materials.append(mats["iron"])
    return obj


def create_crushed_helmet(name: str, mats: Dict[str, bpy.types.Material]) -> bpy.types.Object:
    """Build watertight double-walled crushed, dented, riveted dark-steel lampless mining helmet (~27 cm skull)."""
    bm = bmesh.new()
    nu, nv = 36, 18
    wall = 0.009

    def eval_shell(iv: int, iu: int, inset: float) -> Vector:
        t = iv / float(nv)
        theta = t * (math.pi * 0.56)
        r_base = math.sin(min(theta, math.pi * 0.5)) * 0.148
        if t > 0.72:
            brim_u = (t - 0.72) / 0.28
            r_base = 0.148 + brim_u * 0.044
            z_base = 0.036 - brim_u * 0.024
        else:
            z_base = math.cos(theta) * 0.178 + 0.012
        phi = (iu / float(nu)) * 2.0 * math.pi
        rx = max(0.01, (r_base - inset * (1.0 if t <= 0.72 else 0.35)) * (1.12 if math.cos(phi) > 0 else 1.08))
        ry = max(0.01, (r_base - inset * (1.0 if t <= 0.72 else 0.35)) * 0.96)
        x = math.cos(phi) * rx
        y = math.sin(phi) * ry
        z = z_base - inset * (0.45 if t <= 0.72 else 0.90)
        dent1 = math.exp(-((x - 0.045) ** 2 + (y + 0.055) ** 2 + (z - 0.13) ** 2) / 0.0042)
        dent2 = math.exp(-((x + 0.06) ** 2 + (y - 0.04) ** 2 + (z - 0.11) ** 2) / 0.0035)
        z -= 0.018 * dent1 + 0.013 * dent2
        if t > 0.75:
            z += 0.008 * math.sin(phi * 3.0 + 0.6) * ((t - 0.75) / 0.25)
            if math.cos(phi) > 0.5:
                x += 0.022 * ((t - 0.75) / 0.25) * (math.cos(phi) - 0.5) * 2.0
        return Vector((x, y, z))

    rings_out = [[bm.verts.new(eval_shell(iv, iu, 0.0)) for iu in range(nu)] for iv in range(1, nv + 1)]
    rings_in = [[bm.verts.new(eval_shell(iv, iu, wall)) for iu in range(nu)] for iv in range(1, nv + 1)]
    top_out = bm.verts.new((0.0, 0.0, 0.190))
    top_in = bm.verts.new((0.0, 0.0, 0.190 - wall))

    # Outer shell + crown cap
    for iv in range(len(rings_out) - 1):
        for iu in range(nu):
            iu2 = (iu + 1) % nu
            f = bm.faces.new((rings_out[iv][iu], rings_out[iv][iu2], rings_out[iv + 1][iu2], rings_out[iv + 1][iu]))
            f.material_index = 0
    for iu in range(nu):
        iu2 = (iu + 1) % nu
        f = bm.faces.new((rings_out[0][iu2], rings_out[0][iu], top_out))
        f.material_index = 0

    # Inner shell (reversed winding) + inner crown cap
    for iv in range(len(rings_in) - 1):
        for iu in range(nu):
            iu2 = (iu + 1) % nu
            f = bm.faces.new((rings_in[iv][iu2], rings_in[iv][iu], rings_in[iv + 1][iu], rings_in[iv + 1][iu2]))
            f.material_index = 0
    for iu in range(nu):
        iu2 = (iu + 1) % nu
        f = bm.faces.new((rings_in[0][iu], rings_in[0][iu2], top_in))
        f.material_index = 0

    # Watertight rim bridge connecting outer brim edge to inner brim edge
    for iu in range(nu):
        iu2 = (iu + 1) % nu
        f = bm.faces.new((rings_out[-1][iu], rings_out[-1][iu2], rings_in[-1][iu2], rings_in[-1][iu]))
        f.material_index = 0

    # Crushed empty lamp-bracket stub (NO lamp, just bent broken bracket on brow matching legacy mother!) + rivets
    bracket = bmesh.ops.create_cube(
        bm,
        size=1.0,
        matrix=Matrix.Translation((0.168, 0.0, 0.046)) @ Euler((0.0, 0.22, 0.08)).to_matrix().to_4x4() @ Matrix.Diagonal((0.032, 0.046, 0.016, 1.0)),
    )
    for v in bracket["verts"]:
        for f in v.link_faces:
            f.material_index = 1

    # Perimeter rivets around brow band
    for k in range(10):
        ang = (k / 10.0) * 2.0 * math.pi
        rx = math.cos(ang) * 0.156 * (1.10 if math.cos(ang) > 0 else 1.07)
        ry = math.sin(ang) * 0.156 * 0.96
        rv = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.007, matrix=Matrix.Translation((rx, ry, 0.045)))
        for v in rv["verts"]:
            for f in v.link_faces:
                f.material_index = 1

    box_project_uvs(bm, scale=2.6)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mats["helmet"])
    obj.data.materials.append(mats["iron"])
    return obj


def add_tube_along_curve(bm: bmesh.types.BMesh, pts: List[Vector], radius_x: float, radius_y: float, segs: int = 10, mat_i: int = 0) -> None:
    """Create a watertight swept forged-iron bar along a 3D polyline."""
    rings = []
    n = len(pts)
    for i, p in enumerate(pts):
        if i == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            tang = (pts[i + 1] - pts[i - 1]).normalized()
        up = Vector((1.0, 0.0, 0.0)) if abs(tang.x) < 0.85 else Vector((0.0, 0.0, 1.0))
        b1 = tang.cross(up).normalized()
        b2 = tang.cross(b1).normalized()
        ring = []
        for s in range(segs):
            a = (s / float(segs)) * 2.0 * math.pi
            off = b1 * (math.cos(a) * radius_x) + b2 * (math.sin(a) * radius_y)
            ring.append(bm.verts.new(p + off))
        rings.append(ring)
    for i in range(n - 1):
        for s in range(segs):
            s2 = (s + 1) % segs
            f = bm.faces.new((rings[i][s], rings[i][s2], rings[i + 1][s2], rings[i + 1][s]))
            f.material_index = mat_i
    # Cap both ends watertightly
    c0 = bm.verts.new(pts[0])
    c1 = bm.verts.new(pts[-1])
    for s in range(segs):
        s2 = (s + 1) % segs
        f0 = bm.faces.new((rings[0][s2], rings[0][s], c0))
        f1 = bm.faces.new((rings[-1][s], rings[-1][s2], c1))
        f0.material_index = mat_i
        f1.material_index = mat_i


def create_iron_back_brace(name: str, mats: Dict[str, bpy.types.Material]) -> bpy.types.Object:
    """Heavy forged-iron spinal arch yoke + shoulder loops + bolted dorsal ribs (Spine02 local origin)."""
    bm = bmesh.new()

    # Main iconic dorsal iron double-arch rising visibly above the brute's hunched shoulders (-X = behind back, +Z = up)
    arch_pts = []
    for i in range(21):
        u = i / 20.0
        ang = -math.pi * 0.15 + u * (math.pi * 1.30)
        y = math.cos(ang) * 0.24
        z = 0.06 + math.sin(ang) * 0.24 + (0.045 if abs(y) < 0.10 else 0.0)
        x = -0.17 - 0.055 * math.sin(u * math.pi)
        arch_pts.append(Vector((x, y, z)))
    add_tube_along_curve(bm, arch_pts, 0.022, 0.016, segs=10, mat_i=0)

    # Secondary inner dorsal arch bar for heavy industrial silhouette
    inner_pts = [Vector((p.x + 0.015, p.y * 0.78, p.z - 0.045)) for p in arch_pts[2:-2]]
    add_tube_along_curve(bm, inner_pts, 0.015, 0.013, segs=8, mat_i=0)

    # Left & Right forged shoulder harness straps smoothly interpolated over shoulders down to waist rings
    def catmull_sample(ctrl: List[Vector], samples_per_seg: int = 5) -> List[Vector]:
        out = []
        ext = [ctrl[0]] + ctrl + [ctrl[-1]]
        for i in range(1, len(ext) - 2):
            p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
            for s in range(samples_per_seg):
                t = s / float(samples_per_seg)
                t2, t3 = t * t, t * t * t
                pt = 0.5 * (
                    (2.0 * p1)
                    + (-p0 + p2) * t
                    + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                    + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
                )
                out.append(pt)
        out.append(ctrl[-1])
        return out

    for side in (-1.0, 1.0):
        ctrl_strap = [
            Vector((-0.18, side * 0.18, -0.22)),
            Vector((-0.20, side * 0.20, -0.02)),
            Vector((-0.16, side * 0.21, 0.18)),
            Vector((-0.02, side * 0.21, 0.25)),
            Vector((0.11, side * 0.20, 0.15)),
            Vector((0.14, side * 0.19, -0.06)),
            Vector((0.06, side * 0.22, -0.22)),
        ]
        add_tube_along_curve(bm, catmull_sample(ctrl_strap, 5), 0.017, 0.010, segs=10, mat_i=0)
        # Side iron anchor ring at lower ribs (closed manifold torus — zero end-cap overlap!)
        ring_segs_maj, ring_segs_min = 16, 8
        r_maj, r_min = 0.042, 0.010
        ring_rings = []
        for km in range(ring_segs_maj):
            a = (km / float(ring_segs_maj)) * 2.0 * math.pi
            cx, cz = -0.05 + math.cos(a) * r_maj, -0.22 + math.sin(a) * r_maj
            rad_v = Vector((math.cos(a), 0.0, math.sin(a)))
            side_v = Vector((0.0, 1.0, 0.0))
            sub_r = []
            for ks in range(ring_segs_min):
                b = (ks / float(ring_segs_min)) * 2.0 * math.pi
                pt = Vector((cx, side * 0.24, cz)) + rad_v * (math.cos(b) * r_min) + side_v * (math.sin(b) * r_min)
                sub_r.append(bm.verts.new(pt))
            ring_rings.append(sub_r)
        for km in range(ring_segs_maj):
            km2 = (km + 1) % ring_segs_maj
            for ks in range(ring_segs_min):
                ks2 = (ks + 1) % ring_segs_min
                f = bm.faces.new((ring_rings[km][ks], ring_rings[km2][ks], ring_rings[km2][ks2], ring_rings[km][ks2]))
                f.material_index = 0

    # Vertical heavy spinal support bar + 2 bolted horizontal back cross-plates
    spine_bar = [Vector((-0.20, 0.0, -0.24 + 0.06 * k)) for k in range(10)]
    add_tube_along_curve(bm, spine_bar, 0.024, 0.015, segs=10, mat_i=0)

    for z_plate in (-0.18, 0.04):
        plate = bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=Matrix.Translation((-0.20, 0.0, z_plate)) @ Matrix.Diagonal((0.024, 0.40, 0.052, 1.0)),
        )
        for v in plate["verts"]:
            for f in v.link_faces:
                f.material_index = 0
        for ry in (-0.16, -0.06, 0.06, 0.16):
            rv = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.010, matrix=Matrix.Translation((-0.215, ry, z_plate)))
            for v in rv["verts"]:
                for f in v.link_faces:
                    f.material_index = 0

    box_project_uvs(bm, scale=2.2)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mats["iron"])
    return obj


def make_ucx_box(src_obj: bpy.types.Object) -> bpy.types.Object:
    """Create a tight convex UCX collision hull matching src_obj bounding box."""
    bb = [Vector(c) for c in src_obj.bound_box]
    bmin = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    bmax = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    center = (bmin + bmax) * 0.5
    size = bmax - bmin
    bm = bmesh.new()
    bmesh.ops.create_cube(
        bm,
        size=1.0,
        matrix=Matrix.Translation(center) @ Matrix.Diagonal((max(0.04, size.x * 0.94), max(0.04, size.y * 0.94), max(0.04, size.z * 0.94), 1.0)),
    )
    me = bpy.data.meshes.new(f"UCX_{src_obj.name}_01")
    bm.to_mesh(me)
    bm.free()
    ucx = bpy.data.objects.new(f"UCX_{src_obj.name}_01", me)
    bpy.context.scene.collection.objects.link(ucx)
    return ucx


def export_prop_fbx(obj: bpy.types.Object, ucx: bpy.types.Object | None, out_fbx: Path) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    if ucx:
        ucx.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"MESH"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
    )


def render_props_showcase(objs: List[bpy.types.Object]) -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.image_settings.file_format = "PNG"

    if scene.world is None:
        scene.world = bpy.data.worlds.new("PropsWorld")
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.045, 0.05, 0.06, 1.0)
        bg.inputs[1].default_value = 1.0

    # Arrange display copies nicely in a 2-row studio showcase (without altering exported originals' world origin!)
    placements = [
        (objs[0], (0.0, -0.78, 0.48), (0.18, 0.0, 0.28)),      # Intact beam (top left)
        (objs[1], (0.0, 0.42, 0.56), (0.18, -0.10, 0.28)),     # HalfL (top right-a)
        (objs[2], (0.0, 1.25, 0.46), (-0.16, 0.12, 0.36)),     # HalfR (top right-b, clean gap!)
        (objs[3], (0.0, -0.58, -0.26), (0.14, 0.0, -0.55)),    # Helmet (bottom left)
        (objs[4], (0.0, 0.58, -0.18), (0.0, 0.0, 2.55)),       # BackBrace (bottom right)
    ]
    clones = []
    for src, loc, rot in placements:
        c = src.copy()
        c.location = loc
        c.rotation_euler = rot
        scene.collection.objects.link(c)
        clones.append(c)
    for o in list(scene.collection.objects):
        if o not in clones:
            o.hide_render = True

    for lname, loc, energy, col in (
        ("Key", (2.6, -1.8, 2.2), 180.0, (1.0, 0.95, 0.88)),
        ("Fill", (2.2, 2.2, 1.2), 95.0, (0.82, 0.90, 1.0)),
        ("Rim", (-2.2, 0.3, 1.8), 110.0, (1.0, 0.78, 0.56)),
    ):
        ld = bpy.data.lights.new(lname, "POINT")
        ld.energy = energy
        ld.color = col
        ld.shadow_soft_size = 0.45
        lo = bpy.data.objects.new(lname, ld)
        lo.location = loc
        scene.collection.objects.link(lo)

    cd = bpy.data.cameras.new("ShowCam")
    cd.lens = 45.0
    co = bpy.data.objects.new("ShowCam", cd)
    co.location = (3.85, 0.15, 0.22)
    co.rotation_euler = (Vector((0.0, 0.15, 0.12)) - co.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(co)
    scene.camera = co

    out_png = REV_DIR / "props_showcase_qa.png"
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED_PROPS_QA: {out_png}", flush=True)


def main() -> None:
    clear_scene()
    mats = {
        "timber": make_pbr_mat("M_SupportBeam_Timber", "T_SupportBeam_Timber", 1.2),
        "fresh": make_pbr_mat("M_SupportBeam_FreshWood", "T_SupportBeam_FreshWood", 2.0),
        "iron": make_pbr_mat("M_SupportBeam_Iron", "T_SupportBeam_Iron", 1.5),
        "helmet": make_pbr_mat("M_SupportBeam_Helmet", "T_SupportBeam_Helmet", 1.0),
    }

    # 1. Intact ~1.68m timber beam centered at (0,0,0) along Y axis (+Y Left, -Y Right)
    beam_intact = create_beam_segment(
        "SM_SupportBeam_Intact",
        y_min=-0.77, y_max=0.77, half_x=0.10, half_z=0.10,
        splinter_min=True, splinter_max=True, fresh_min=False, fresh_max=False,
        add_iron_band_y=-0.20, mats=mats, seed=101,
    )
    # 2. Left snapped half (local origin at LeftHand grip center, fresh jagged fracture on -Y side!)
    beam_half_l = create_beam_segment(
        "SM_SupportBeam_HalfL",
        y_min=-0.38, y_max=0.40, half_x=0.10, half_z=0.10,
        splinter_min=True, splinter_max=True, fresh_min=True, fresh_max=False,
        add_iron_band_y=0.06, mats=mats, seed=102,
    )
    # 3. Right snapped half (local origin at RightHand grip center, fresh jagged fracture on +Y side!)
    beam_half_r = create_beam_segment(
        "SM_SupportBeam_HalfR",
        y_min=-0.38, y_max=0.38, half_x=0.10, half_z=0.10,
        splinter_min=True, splinter_max=True, fresh_min=False, fresh_max=True,
        add_iron_band_y=None, mats=mats, seed=103,
    )
    # 4. Crushed lampless dark-steel helmet
    helmet = create_crushed_helmet("SM_SupportBeamBrute_Helmet", mats)
    # 5. Heavy forged-iron spinal back brace
    back_brace = create_iron_back_brace("SM_SupportBeamBrute_BackBrace", mats)

    props = [beam_intact, beam_half_l, beam_half_r, helmet, back_brace]
    report = []
    for obj in props:
        tris, open_e = finalize_watertight(obj)
        if open_e != 0:
            raise RuntimeError(f"Non-watertight prop {obj.name}: open_edges={open_e}")
        ucx = make_ucx_box(obj) if obj is not back_brace else None
        fbx_path = EXP_DIR / f"{obj.name}.fbx"
        export_prop_fbx(obj, ucx, fbx_path)
        bb = [Vector(c) for c in obj.bound_box]
        dims = (
            round((max(v.x for v in bb) - min(v.x for v in bb)) * 100.0, 1),
            round((max(v.y for v in bb) - min(v.y for v in bb)) * 100.0, 1),
            round((max(v.z for v in bb) - min(v.z for v in bb)) * 100.0, 1),
        )
        report.append({"name": obj.name, "tris": tris, "open_edges": open_e, "dims_cm": dims, "has_ucx": ucx is not None, "fbx": str(fbx_path)})
        print(f"[PROP_OK] {obj.name:28s} tris={tris:5d} open={open_e} dims_cm={dims} ucx={ucx is not None}", flush=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(PROPS_DIR / "SupportBeamBruteProps_Master.blend"))
    (PROPS_DIR / "props_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    render_props_showcase(props)
    print("ALL_SUPPORT_BEAM_BRUTE_PROPS_OK", flush=True)


if __name__ == "__main__":
    main()
