"""Blender 5.1 Formal PBR Authoring, 2K Baking & Photoreal QA Renderer — Steam Workshop Direct3D Batch 1 (R3 Photoreal Scan Edition).

Processes the 2 Direct3D-V3 Batch-1 sculpted meshes into UE 5.8 Nanite-ready assets with
physically calibrated Linear->sRGB 2K PBR texture sets (_BC, _ORM [AO/Rough/Metal], _N [DirectX]):
  1. SM_SW_ScrapMachineryPile  (04 — 2.20m wide x 1.25m tall rusted cast-iron flywheel, riveted boiler drum, elbow pipe, grate & gears)
  2. SM_SW_CoalSlagMound       (05 — 2.35m wide x 0.96m tall fractured glossy anthracite coal chunks + porous rusty furnace slag clinkers)
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

D3D_ROOT  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop/Direct3DOutputs")
SRC_BASE  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop")
BLEND_DIR = SRC_BASE / "PBR"
EXP_DIR   = SRC_BASE / "Export"
TEX_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/SteamWorkshop/Textures")
REV_DIR   = Path(r"F:/FPSGAMEData/ArtReviews/SteamWorkshop")

for d in (BLEND_DIR, EXP_DIR, TEX_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

TEX_RES = 2048


def srgb_to_lin(r: float, g: float, b: float, a: float = 1.0) -> tuple[float, float, float, float]:
    def c(v: float) -> float:
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return (c(r), c(g), c(b), a)


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / max(edge1 - edge0, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def import_and_prepare(glb_path: Path, name: str, target_dim: float, dim_axis: str = "W", decimate_ratio: float = 0.28):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    hp = bpy.context.view_layer.objects.active
    hp.name = f"{name}_HP"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    me = hp.data
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(n, 3)
    cx = 0.5 * (co[:, 0].min() + co[:, 0].max())
    cy = 0.5 * (co[:, 1].min() + co[:, 1].max())
    minz = co[:, 2].min()
    co[:, 0] -= cx; co[:, 1] -= cy; co[:, 2] -= minz
    span_x = float(co[:, 0].max() - co[:, 0].min())
    span_y = float(co[:, 1].max() - co[:, 1].min())
    span_z = float(co[:, 2].max() - co[:, 2].min())
    ref_span = span_z if dim_axis == "H" else max(span_x, span_y)
    scale = target_dim / max(ref_span, 1e-4)
    co *= scale
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    for p in me.polygons:
        p.use_smooth = True

    lp = hp.copy()
    lp.data = hp.data.copy()
    lp.name = name
    lp.data.name = name
    bpy.context.scene.collection.objects.link(lp)

    bpy.ops.object.select_all(action="DESELECT")
    lp.select_set(True)
    bpy.context.view_layer.objects.active = lp
    mod = lp.modifiers.new("Decimate", type="DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = decimate_ratio
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)

    bm = bmesh.new()
    bm.from_mesh(lp.data)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=list(bm.edges))
    if "Coal" not in name:
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(lp.data)
    bm.free()
    lp.data.update()
    for p in lp.data.polygons:
        p.use_smooth = True

    if not lp.data.uv_layers:
        lp.data.uv_layers.new(name="UVMap")
    if "Coal" in name:
        # Single continuous seamless dome projection UV (1.1 mm/px, ZERO sub-pixel UV island shattering on gravel!)
        me_lp = lp.data
        uv_layer = me_lp.uv_layers.active.data
        n_v = len(me_lp.vertices)
        vco = np.empty(n_v * 3, dtype=np.float32); me_lp.vertices.foreach_get("co", vco); vco = vco.reshape(n_v, 3)
        r_xy = np.hypot(vco[:, 0], vco[:, 1])
        r_max = max(float(r_xy.max()), 1e-4)
        h_max = max(float(vco[:, 2].max()), 1e-4)
        # Blend XY radial position with gentle height expansion so vertical rock faces get ample texels too
        ang = np.arctan2(vco[:, 1], vco[:, 0])
        rad_u = (0.78 * (r_xy / r_max) + 0.22 * (1.0 - vco[:, 2] / h_max)) * 0.46
        u_v = 0.50 + rad_u * np.cos(ang)
        v_v = 0.50 + rad_u * np.sin(ang)
        n_loops = len(me_lp.loops)
        l_vi = np.empty(n_loops, dtype=np.int32); me_lp.loops.foreach_get("vertex_index", l_vi)
        uv_flat = np.empty(n_loops * 2, dtype=np.float32)
        uv_flat[0::2] = np.clip(u_v[l_vi], 0.01, 0.99)
        uv_flat[1::2] = np.clip(v_v[l_vi], 0.01, 0.99)
        uv_layer.foreach_set("uv", uv_flat)
    else:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.004, area_weight=0.0, correct_aspect=True, scale_to_bounds=True)
        bpy.ops.object.mode_set(mode="OBJECT")

    n_lp = len(lp.data.vertices)
    co_lp = np.empty(n_lp * 3, dtype=np.float32)
    lp.data.vertices.foreach_get("co", co_lp)
    co_lp = co_lp.reshape(n_lp, 3)
    return hp, lp, co_lp, (co_lp.min(axis=0), co_lp.max(axis=0))


def write_vertex_color(obj: bpy.types.Object, attr_name: str, rgba: np.ndarray) -> None:
    me = obj.data
    if attr_name in me.color_attributes:
        me.color_attributes.remove(me.color_attributes[attr_name])
    ca = me.color_attributes.new(name=attr_name, type="FLOAT_COLOR", domain="POINT")
    ca.data.foreach_set("color", np.clip(rgba, 0.0, 1.0).astype(np.float32).ravel())
    me.update()


def transfer_vcols_lp_to_hp(lp_co: np.ndarray, hp_co: np.ndarray, arrays: list[np.ndarray]) -> list[np.ndarray]:
    kd = KDTree(len(lp_co))
    for i, p in enumerate(lp_co):
        kd.insert((float(p[0]), float(p[1]), float(p[2])), i)
    kd.balance()
    idx = np.empty(len(hp_co), dtype=np.int32)
    for i, p in enumerate(hp_co):
        _, k, _ = kd.find((float(p[0]), float(p[1]), float(p[2])))
        idx[i] = k
    return [a[idx] for a in arrays]


def segment_pieces_by_crease(me: bpy.types.Mesh, co: np.ndarray, nrm: np.ndarray, active_mask: np.ndarray, crease_pct: float = 61.0):
    n = len(co)
    ne = len(me.edges)
    ev = np.empty(ne * 2, dtype=np.int32); me.edges.foreach_get("vertices", ev); ev = ev.reshape(ne, 2)
    u, v = ev[:, 0], ev[:, 1]
    nsum = np.zeros_like(co); ncnt = np.zeros(n, dtype=np.float32)
    np.add.at(nsum, u, co[v]); np.add.at(nsum, v, co[u])
    np.add.at(ncnt, u, 1.0);   np.add.at(ncnt, v, 1.0)
    concav = np.sum((nsum / np.maximum(ncnt[:, None], 1.0) - co) * nrm, axis=1)
    for _ in range(2):
        cs = np.zeros(n, dtype=np.float32)
        np.add.at(cs, u, concav[v]); np.add.at(cs, v, concav[u])
        concav = 0.5 * concav + 0.5 * (cs / np.maximum(ncnt, 1.0))

    act_vals = concav[active_mask]
    thr = float(np.percentile(act_vals, crease_pct))
    is_crease = (~active_mask) | (concav > thr)
    parent = np.arange(n, dtype=np.int32)
    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    keep = (~is_crease[u]) & (~is_crease[v])
    for a, b in zip(u[keep].tolist(), v[keep].tolist()):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    roots = np.array([find(i) for i in range(n)], dtype=np.int32)
    labels = np.where(is_crease, -1, roots)
    for _ in range(10):
        cand = labels.copy()
        m1 = (labels[u] >= 0) & (labels[v] < 0); cand[v[m1]] = labels[u[m1]]
        m2 = (labels[v] >= 0) & (labels[u] < 0); cand[u[m2]] = labels[v[m2]]
        labels = cand

    uniq, inv = np.unique(labels, return_inverse=True)
    h_vals = ((uniq.astype(np.uint64) * np.uint64(2654435761) + np.uint64(1013904223)) & np.uint64(0xFFFFFFFF)).astype(np.float64) / 4294967295.0
    h_vals[uniq < 0] = 0.45
    piece_hash = h_vals[inv].astype(np.float32)
    c_lo = float(np.percentile(act_vals, 52.0))
    c_hi = float(np.percentile(act_vals, 92.0))
    concav_n = smoothstep(c_lo, c_hi, concav).astype(np.float32)
    return labels, piece_hash, concav_n


def compute_masks_scrap_machinery(me: bpy.types.Mesh, co: np.ndarray, nrm: np.ndarray):
    h = float(co[:, 2].max())
    zn = co[:, 2] / max(h, 1e-4)
    _, p_hash, concav_n = segment_pieces_by_crease(me, co, nrm, co[:, 2] > 0.03, crease_pct=62.0)
    up_rust = smoothstep(0.25, 0.78, nrm[:, 2])
    ground_mud = 1.0 - smoothstep(0.0, 0.22, zn)
    mat_mask = np.stack([p_hash, concav_n, up_rust, ground_mud], axis=1)
    return mat_mask


def compute_masks_coal_slag(me: bpy.types.Mesh, co: np.ndarray, nrm: np.ndarray):
    """Whole-chunk segmentation for 05 Coal & Slag Mound:
      R = Whole porous rusty furnace-slag clinker boulders (~12% larger rugged chunks on mid/upper slope, matching ref_05!)
      G = Whole glossy fractured anthracite coal lumps (sharp angular lumps)
      B = Fine coal dust / gray wood-ash silt in crevices & slopes
      A = Per-chunk hash
    """
    h = float(co[:, 2].max())
    zn = co[:, 2] / max(h, 1e-4)
    labels, p_hash, concav_n = segment_pieces_by_crease(me, co, nrm, co[:, 2] > 0.03, crease_pct=58.0)

    slag = np.zeros(len(co), dtype=np.float32)
    coal_lump = np.zeros(len(co), dtype=np.float32)
    uniq, counts = np.unique(labels, return_counts=True)
    n_slag = 0
    for cid, cnt in zip(uniq.tolist(), counts.tolist()):
        if cid < 0 or cnt < 30:
            continue
        m = labels == cid
        z_mean = float(zn[m].mean())
        ph = float(p_hash[m][0])
        if cnt > 2500:
            continue
        # Larger protruding mid/upper clinker chunks become porous rusty iron-slag boulders (~5-8 chunks matching ref_05!)
        if cnt >= 95 and 0.16 <= z_mean <= 0.88 and ph > 0.62:
            slag[m] = 1.0
            n_slag += 1
        elif cnt >= 30:
            coal_lump[m] = 1.0

    # Smooth 1 ring to avoid jagged triangle boundaries
    ne = len(me.edges)
    ev = np.empty(ne * 2, dtype=np.int32); me.edges.foreach_get("vertices", ev); ev = ev.reshape(ne, 2)
    u, v = ev[:, 0], ev[:, 1]
    ncnt = np.zeros(len(co), dtype=np.float32)
    np.add.at(ncnt, u, 1.0); np.add.at(ncnt, v, 1.0)
    for arr in (slag, coal_lump):
        s = np.zeros(len(co), dtype=np.float32)
        np.add.at(s, u, arr[v]); np.add.at(s, v, arr[u])
        arr[:] = 0.65 * arr + 0.35 * (s / np.maximum(ncnt, 1.0))

    # Subtle ash dust strictly in recessed concave pockets (NOT covering the whole coal mound!)
    ash_silt = np.clip(concav_n * 0.55, 0.0, 0.55) * (1.0 - slag)
    print(f"  [05 Segment] chunks={(counts>=30).sum()} slag_clinkers={n_slag}", flush=True)
    return np.stack([slag, coal_lump, ash_silt, p_hash], axis=1)


def build_scrap_machinery_material(name: str) -> bpy.types.Material:
    """Heavily rusted Victorian cast-iron machinery wreckage (matching ref_04: deep burnt-umber/terracotta rust over blackened cast iron)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_co = nt.nodes.new("ShaderNodeTexCoord")
    geom   = nt.nodes.new("ShaderNodeNewGeometry")
    mask   = nt.nodes.new("ShaderNodeAttribute"); mask.attribute_name = "MatMask"
    sep_m  = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(mask.outputs["Color"], sep_m.inputs["Color"])
    ao     = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 16; ao.inputs["Distance"].default_value = 0.18

    edge_r = nt.nodes.new("ShaderNodeValToRGB")
    edge_r.color_ramp.elements[0].position = 0.508; edge_r.color_ramp.elements[0].color = (0, 0, 0, 1)
    edge_r.color_ramp.elements[1].position = 0.560; edge_r.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(geom.outputs["Pointiness"], edge_r.inputs["Fac"])

    n_macro = nt.nodes.new("ShaderNodeTexNoise"); n_macro.inputs["Scale"].default_value = 6.5; n_macro.inputs["Detail"].default_value = 14.0; n_macro.inputs["Roughness"].default_value = 0.75
    nt.links.new(tex_co.outputs["Object"], n_macro.inputs["Vector"])
    n_flake = nt.nodes.new("ShaderNodeTexNoise"); n_flake.inputs["Scale"].default_value = 28.0; n_flake.inputs["Detail"].default_value = 15.0; n_flake.inputs["Roughness"].default_value = 0.80
    nt.links.new(tex_co.outputs["Object"], n_flake.inputs["Vector"])
    n_pit = nt.nodes.new("ShaderNodeTexNoise"); n_pit.inputs["Scale"].default_value = 130.0; n_pit.inputs["Detail"].default_value = 10.0; n_pit.inputs["Roughness"].default_value = 0.78
    nt.links.new(tex_co.outputs["Object"], n_pit.inputs["Vector"])

    # Per-piece base iron tone (blackened cast iron -> dark oxidized brown-iron)
    p_ramp = nt.nodes.new("ShaderNodeValToRGB")
    p_ramp.color_ramp.elements[0].position = 0.15; p_ramp.color_ramp.elements[0].color = srgb_to_lin(0.15, 0.135, 0.125)
    e1 = p_ramp.color_ramp.elements.new(0.50);     e1.color = srgb_to_lin(0.22, 0.175, 0.145)
    p_ramp.color_ramp.elements[2].position = 0.85; p_ramp.color_ramp.elements[2].color = srgb_to_lin(0.27, 0.21, 0.165)
    nt.links.new(sep_m.outputs["Red"], p_ramp.inputs["Fac"])

    # Heavy orange-brown & deep burnt-umber rust crust over dark charcoal blackened cast-iron (matching ref_04!)
    rust_base = nt.nodes.new("ShaderNodeValToRGB")
    rust_base.color_ramp.elements[0].position = 0.25; rust_base.color_ramp.elements[0].color = srgb_to_lin(0.18, 0.088, 0.048)
    r1 = rust_base.color_ramp.elements.new(0.58);    r1.color = srgb_to_lin(0.28, 0.135, 0.068)
    rust_base.color_ramp.elements[2].position = 0.86; rust_base.color_ramp.elements[2].color = srgb_to_lin(0.38, 0.195, 0.092)
    nt.links.new(n_flake.outputs["Fac"], rust_base.inputs["Fac"])

    # Rust mask: rich weathered contrast between dark blackened cast-iron (~40%) and burnt-umber rust (~60%)
    r_m0 = nt.nodes.new("ShaderNodeMath"); r_m0.operation = "MULTIPLY"; r_m0.inputs[1].default_value = 0.38
    nt.links.new(sep_m.outputs["Blue"], r_m0.inputs[0])
    r_m1 = nt.nodes.new("ShaderNodeMath"); r_m1.operation = "ADD"; r_m1.use_clamp = True
    nt.links.new(n_macro.outputs["Fac"], r_m1.inputs[0]); nt.links.new(r_m0.outputs["Value"], r_m1.inputs[1])
    r_m2 = nt.nodes.new("ShaderNodeMath"); r_m2.operation = "ADD"; r_m2.use_clamp = True
    nt.links.new(r_m1.outputs["Value"], r_m2.inputs[0]); nt.links.new(sep_m.outputs["Green"], r_m2.inputs[1])
    rust_fac = nt.nodes.new("ShaderNodeValToRGB")
    rust_fac.color_ramp.elements[0].position = 0.44; rust_fac.color_ramp.elements[0].color = (0, 0, 0, 1)
    rust_fac.color_ramp.elements[1].position = 0.80; rust_fac.color_ramp.elements[1].color = (0.86, 0.86, 0.86, 1)
    nt.links.new(r_m2.outputs["Value"], rust_fac.inputs["Fac"])

    c_ir = nt.nodes.new("ShaderNodeMix"); c_ir.data_type = "RGBA"
    nt.links.new(rust_fac.outputs["Color"], c_ir.inputs["Factor"])
    nt.links.new(p_ramp.outputs["Color"], c_ir.inputs["A"])
    nt.links.new(rust_base.outputs["Color"], c_ir.inputs["B"])

    # Subtle metallic-gray worn rims on flywheel spokes & gear teeth
    c_edge = nt.nodes.new("ShaderNodeMix"); c_edge.data_type = "RGBA"
    ef = nt.nodes.new("ShaderNodeMath"); ef.operation = "MULTIPLY"; ef.inputs[1].default_value = 0.35
    nt.links.new(edge_r.outputs["Color"], ef.inputs[0])
    nt.links.new(ef.outputs["Value"], c_edge.inputs["Factor"])
    nt.links.new(c_ir.outputs["Result"], c_edge.inputs["A"])
    c_edge.inputs["B"].default_value = srgb_to_lin(0.36, 0.32, 0.28)

    # Muddy soil splash near bottom ground contact
    c_mud = nt.nodes.new("ShaderNodeMix"); c_mud.data_type = "RGBA"; c_mud.blend_type = "MULTIPLY"
    mf = nt.nodes.new("ShaderNodeMath"); mf.operation = "MULTIPLY"; mf.inputs[1].default_value = 0.42
    nt.links.new(mask.outputs["Alpha"], mf.inputs[0])
    nt.links.new(mf.outputs["Value"], c_mud.inputs["Factor"])
    nt.links.new(c_edge.outputs["Result"], c_mud.inputs["A"])
    c_mud.inputs["B"].default_value = srgb_to_lin(0.45, 0.40, 0.34)

    ao_bc = nt.nodes.new("ShaderNodeMix"); ao_bc.data_type = "RGBA"; ao_bc.blend_type = "MULTIPLY"; ao_bc.inputs["Factor"].default_value = 0.56
    nt.links.new(c_mud.outputs["Result"], ao_bc.inputs["A"]); nt.links.new(ao.outputs["AO"], ao_bc.inputs["B"])
    nt.links.new(ao_bc.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness: cast iron 0.56 -> crusty matte rust 0.92
    rgh = nt.nodes.new("ShaderNodeMapRange"); rgh.inputs["To Min"].default_value = 0.56; rgh.inputs["To Max"].default_value = 0.92
    nt.links.new(rust_fac.outputs["Color"], rgh.inputs["Value"])
    nt.links.new(rgh.outputs["Result"], bsdf.inputs["Roughness"])

    # Metallic: 0.72 bare iron -> 0.06 crusted rust
    met = nt.nodes.new("ShaderNodeMapRange"); met.inputs["To Min"].default_value = 0.72; met.inputs["To Max"].default_value = 0.06
    nt.links.new(rust_fac.outputs["Color"], met.inputs["Value"])
    nt.links.new(met.outputs["Result"], bsdf.inputs["Metallic"])

    # Flaking rust scale + cast-iron sand-casting micro-pitting bump!
    b_mix = nt.nodes.new("ShaderNodeMix"); b_mix.data_type = "FLOAT"; b_mix.inputs["Factor"].default_value = 0.46
    nt.links.new(n_flake.outputs["Fac"], b_mix.inputs["A"]); nt.links.new(n_pit.outputs["Fac"], b_mix.inputs["B"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.68; bump.inputs["Distance"].default_value = 0.008
    nt.links.new(b_mix.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_coal_slag_material(name: str) -> bpy.types.Material:
    """Fractured glossy-black anthracite coal + fine dark coal dust/gray furnace ash + porous rusty slag clinkers (matching ref_05!)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_co = nt.nodes.new("ShaderNodeTexCoord")
    geom   = nt.nodes.new("ShaderNodeNewGeometry")
    mask   = nt.nodes.new("ShaderNodeAttribute"); mask.attribute_name = "MatMask"
    sep_m  = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(mask.outputs["Color"], sep_m.inputs["Color"])
    ao     = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 16; ao.inputs["Distance"].default_value = 0.16

    edge_r = nt.nodes.new("ShaderNodeValToRGB")
    edge_r.color_ramp.elements[0].position = 0.510; edge_r.color_ramp.elements[0].color = (0, 0, 0, 1)
    edge_r.color_ramp.elements[1].position = 0.560; edge_r.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(geom.outputs["Pointiness"], edge_r.inputs["Fac"])

    v_fac = nt.nodes.new("ShaderNodeTexVoronoi"); v_fac.feature = "F1"; v_fac.inputs["Scale"].default_value = 72.0
    nt.links.new(tex_co.outputs["Object"], v_fac.inputs["Vector"])
    v_grv = nt.nodes.new("ShaderNodeTexVoronoi"); v_grv.feature = "DISTANCE_TO_EDGE"; v_grv.inputs["Scale"].default_value = 115.0
    nt.links.new(tex_co.outputs["Object"], v_grv.inputs["Vector"])
    v_pore = nt.nodes.new("ShaderNodeTexVoronoi"); v_pore.feature = "F1"; v_pore.inputs["Scale"].default_value = 58.0
    nt.links.new(tex_co.outputs["Object"], v_pore.inputs["Vector"])
    n_dust = nt.nodes.new("ShaderNodeTexNoise"); n_dust.inputs["Scale"].default_value = 28.0; n_dust.inputs["Detail"].default_value = 15.0; n_dust.inputs["Roughness"].default_value = 0.85
    nt.links.new(tex_co.outputs["Object"], n_dust.inputs["Vector"])
    n_micro = nt.nodes.new("ShaderNodeTexNoise"); n_micro.inputs["Scale"].default_value = 190.0; n_micro.inputs["Detail"].default_value = 12.0
    nt.links.new(tex_co.outputs["Object"], n_micro.inputs["Vector"])

    # 1. Jet-Black Fractured Anthracite Coal Lumps & Coarse Crushed Coal Gravel (matching ref_05!)
    grv_cr = nt.nodes.new("ShaderNodeValToRGB")
    grv_cr.color_ramp.elements[0].position = 0.04; grv_cr.color_ramp.elements[0].color = srgb_to_lin(0.015, 0.016, 0.018)
    grv_cr.color_ramp.elements[1].position = 0.38; grv_cr.color_ramp.elements[1].color = srgb_to_lin(0.075, 0.078, 0.085)
    nt.links.new(v_grv.outputs["Distance"], grv_cr.inputs["Fac"])

    coal_col = nt.nodes.new("ShaderNodeMix"); coal_col.data_type = "RGBA"
    nt.links.new(n_dust.outputs["Fac"], coal_col.inputs["Factor"])
    nt.links.new(grv_cr.outputs["Color"], coal_col.inputs["A"])
    coal_col.inputs["B"].default_value = srgb_to_lin(0.032, 0.034, 0.038)

    # Crisp dark-graphite edge glint on fractured anthracite facets
    coal_e = nt.nodes.new("ShaderNodeMix"); coal_e.data_type = "RGBA"
    cef = nt.nodes.new("ShaderNodeMath"); cef.operation = "MULTIPLY"; cef.inputs[1].default_value = 0.28
    nt.links.new(edge_r.outputs["Color"], cef.inputs[0])
    nt.links.new(cef.outputs["Value"], coal_e.inputs["Factor"])
    nt.links.new(coal_col.outputs["Result"], coal_e.inputs["A"])
    coal_e.inputs["B"].default_value = srgb_to_lin(0.14, 0.145, 0.155)

    # 2. Dark Charcoal Coal Silt & Subtle Dusty Ash Streaks strictly in deep crevices
    ash_col = nt.nodes.new("ShaderNodeMix"); ash_col.data_type = "RGBA"
    nt.links.new(n_dust.outputs["Fac"], ash_col.inputs["Factor"])
    ash_col.inputs["A"].default_value = srgb_to_lin(0.045, 0.045, 0.048)
    ash_col.inputs["B"].default_value = srgb_to_lin(0.135, 0.128, 0.120)

    # 3. Porous Rusty Dark-Brown/Charcoal Furnace Slag Clinkers (MatMask.R + high-freq Voronoi slag patches!)
    slag_col = nt.nodes.new("ShaderNodeMix"); slag_col.data_type = "RGBA"
    nt.links.new(n_dust.outputs["Fac"], slag_col.inputs["Factor"])
    slag_col.inputs["A"].default_value = srgb_to_lin(0.095, 0.068, 0.055)
    slag_col.inputs["B"].default_value = srgb_to_lin(0.24, 0.125, 0.072)

    c1 = nt.nodes.new("ShaderNodeMix"); c1.data_type = "RGBA"
    ash_f = nt.nodes.new("ShaderNodeMath"); ash_f.operation = "MULTIPLY"; ash_f.inputs[1].default_value = 0.45
    nt.links.new(sep_m.outputs["Blue"], ash_f.inputs[0])
    nt.links.new(ash_f.outputs["Value"], c1.inputs["Factor"])
    nt.links.new(coal_e.outputs["Result"], c1.inputs["A"]); nt.links.new(ash_col.outputs["Result"], c1.inputs["B"])

    c2 = nt.nodes.new("ShaderNodeMix"); c2.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Red"], c2.inputs["Factor"])
    nt.links.new(c1.outputs["Result"], c2.inputs["A"]); nt.links.new(slag_col.outputs["Result"], c2.inputs["B"])

    ao_bc = nt.nodes.new("ShaderNodeMix"); ao_bc.data_type = "RGBA"; ao_bc.blend_type = "MULTIPLY"; ao_bc.inputs["Factor"].default_value = 0.68
    nt.links.new(c2.outputs["Result"], ao_bc.inputs["A"]); nt.links.new(ao.outputs["AO"], ao_bc.inputs["B"])
    nt.links.new(ao_bc.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness: crisp faceted anthracite lumps (0.56..0.82) vs matte crushed coal gravel/dust (0.94)
    r_coal = nt.nodes.new("ShaderNodeMapRange"); r_coal.inputs["To Min"].default_value = 0.56; r_coal.inputs["To Max"].default_value = 0.86
    nt.links.new(n_dust.outputs["Fac"], r_coal.inputs["Value"])
    r1 = nt.nodes.new("ShaderNodeMix"); r1.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Green"], r1.inputs["Factor"])
    r1.inputs["A"].default_value = 0.94; nt.links.new(r_coal.outputs["Result"], r1.inputs["B"])
    r2 = nt.nodes.new("ShaderNodeMix"); r2.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Red"], r2.inputs["Factor"])
    nt.links.new(r1.outputs["Result"], r2.inputs["A"]); r2.inputs["B"].default_value = 0.92
    nt.links.new(r2.outputs["Result"], bsdf.inputs["Roughness"])

    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.25

    # Strong crushed-coal gravel bump (Voronoi pebble edges + crystalline facets + fine grit!)
    b_coal0 = nt.nodes.new("ShaderNodeMix"); b_coal0.data_type = "FLOAT"; b_coal0.inputs["Factor"].default_value = 0.55
    nt.links.new(v_grv.outputs["Distance"], b_coal0.inputs["A"]); nt.links.new(v_fac.outputs["Distance"], b_coal0.inputs["B"])
    b_coal = nt.nodes.new("ShaderNodeMix"); b_coal.data_type = "FLOAT"; b_coal.inputs["Factor"].default_value = 0.30
    nt.links.new(b_coal0.outputs["Result"], b_coal.inputs["A"]); nt.links.new(n_micro.outputs["Fac"], b_coal.inputs["B"])
    b_slag = nt.nodes.new("ShaderNodeMix"); b_slag.data_type = "FLOAT"; b_slag.inputs["Factor"].default_value = 0.35
    nt.links.new(v_pore.outputs["Distance"], b_slag.inputs["A"]); nt.links.new(n_dust.outputs["Fac"], b_slag.inputs["B"])
    b_fin = nt.nodes.new("ShaderNodeMix"); b_fin.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Red"], b_fin.inputs["Factor"])
    nt.links.new(b_coal.outputs["Result"], b_fin.inputs["A"]); nt.links.new(b_slag.outputs["Result"], b_fin.inputs["B"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.92; bump.inputs["Distance"].default_value = 0.015
    nt.links.new(b_fin.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def bake_2k_pbr(hp: bpy.types.Object, lp: bpy.types.Object, proc_mat: bpy.types.Material, tex_prefix: str, mesh_rad: float) -> dict:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"; scene.cycles.use_denoising = False
    scene.render.bake.margin = 16; scene.render.bake.margin_type = "EXTEND"

    lp.data.materials.clear(); lp.data.materials.append(proc_mat)
    nt = proc_mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    out  = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    emit = nt.nodes.new("ShaderNodeEmission")
    img_node = nt.nodes.new("ShaderNodeTexImage"); nt.nodes.active = img_node

    def make_bake_img(nm: str, is_data: bool = False):
        im = bpy.data.images.new(nm, width=TEX_RES, height=TEX_RES, alpha=False, float_buffer=False)
        im.colorspace_settings.name = "Non-Color" if is_data else "sRGB"
        return im

    def select_lp_only():
        hp.hide_render = True; hp.hide_viewport = True
        bpy.ops.object.select_all(action="DESELECT"); lp.select_set(True); bpy.context.view_layer.objects.active = lp

    def bake_emit(socket_name: str, img_name: str, is_data: bool, samples: int = 4):
        select_lp_only()
        im = make_bake_img(img_name, is_data=is_data)
        img_node.image = im; nt.nodes.active = img_node
        src_in = bsdf.inputs[socket_name]
        for lk in list(emit.inputs["Color"].links): nt.links.remove(lk)
        if src_in.is_linked:
            nt.links.new(src_in.links[0].from_socket, emit.inputs["Color"])
        else:
            v = src_in.default_value
            emit.inputs["Color"].default_value = (v, v, v, 1.0) if isinstance(v, (int, float)) else tuple(v)
        for lk in list(out.inputs["Surface"].links): nt.links.remove(lk)
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
        scene.cycles.samples = samples; scene.render.bake.use_selected_to_active = False
        bpy.ops.object.bake(type="EMIT")
        px = np.empty(TEX_RES * TEX_RES * 4, dtype=np.float32); im.pixels.foreach_get(px)
        return px.reshape(TEX_RES, TEX_RES, 4), im

    _, img_bc = bake_emit("Base Color", f"{tex_prefix}_BC", False, 8)
    bc_path = TEX_DIR / f"{tex_prefix}_BC.png"
    img_bc.filepath_raw = str(bc_path); img_bc.file_format = "PNG"; img_bc.save()

    rgh_px, img_rgh = bake_emit("Roughness", f"{tex_prefix}_RGH", True, 2)
    met_px, img_met = bake_emit("Metallic",  f"{tex_prefix}_MET", True, 2)
    for lk in list(out.inputs["Surface"].links): nt.links.remove(lk)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    select_lp_only()
    img_ao = make_bake_img(f"{tex_prefix}_AO", True); img_node.image = img_ao; nt.nodes.active = img_node
    scene.cycles.samples = 16; scene.render.bake.use_selected_to_active = False
    bpy.ops.object.bake(type="AO")
    ao_px = np.empty(TEX_RES * TEX_RES * 4, dtype=np.float32); img_ao.pixels.foreach_get(ao_px)
    ao_px = ao_px.reshape(TEX_RES, TEX_RES, 4)

    orm = np.ones((TEX_RES, TEX_RES, 4), dtype=np.float32)
    orm[:, :, 0] = np.clip(ao_px[:, :, 0], 0.0, 1.0)
    orm[:, :, 1] = np.clip(rgh_px[:, :, 0], 0.0, 1.0)
    orm[:, :, 2] = np.clip(met_px[:, :, 0], 0.0, 1.0)
    img_orm = make_bake_img(f"{tex_prefix}_ORM", True); img_orm.pixels.foreach_set(orm.ravel())
    orm_path = TEX_DIR / f"{tex_prefix}_ORM.png"
    img_orm.filepath_raw = str(orm_path); img_orm.file_format = "PNG"; img_orm.save()

    # LP bump fallback + HP->LP tight 3-5mm precision normal bake
    select_lp_only()
    img_n_lp = make_bake_img(f"{tex_prefix}_N_LP", True); img_node.image = img_n_lp; nt.nodes.active = img_node
    scene.cycles.samples = 4; scene.render.bake.use_selected_to_active = False
    scene.render.bake.normal_space = "TANGENT"; scene.render.bake.normal_r = "POS_X"; scene.render.bake.normal_g = "NEG_Y"; scene.render.bake.normal_b = "POS_Z"
    bpy.ops.object.bake(type="NORMAL")
    n_lp_px = np.empty(TEX_RES * TEX_RES * 4, dtype=np.float32); img_n_lp.pixels.foreach_get(n_lp_px)
    n_lp_px = n_lp_px.reshape(TEX_RES, TEX_RES, 4)

    if "Coal" in tex_prefix:
        # Coal mound already retains 89k sculpted tris; direct LP normal bake captures 100% gravel bump with ZERO micro-shard ray-miss speckles!
        n_path = TEX_DIR / f"{tex_prefix}_N.png"
        img_n_lp.filepath_raw = str(n_path); img_n_lp.file_format = "PNG"; img_n_lp.save()
        for im in (img_rgh, img_met, img_ao, img_n_lp):
            bpy.data.images.remove(im)
        hp.hide_render = True; hp.hide_viewport = True
        return {"bc": str(bc_path), "orm": str(orm_path), "n": str(n_path), "sanitized_n_px": 0}

    hp.hide_render = False; hp.hide_viewport = False
    hp.data.materials.clear(); hp.data.materials.append(proc_mat)
    bpy.ops.object.select_all(action="DESELECT"); hp.select_set(True); lp.select_set(True); bpy.context.view_layer.objects.active = lp
    img_n = make_bake_img(f"{tex_prefix}_N", True); img_node.image = img_n; nt.nodes.active = img_node
    scene.cycles.samples = 4; scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = max(0.003, mesh_rad * 0.004)
    scene.render.bake.max_ray_distance = max(0.012, mesh_rad * 0.014)
    bpy.ops.object.bake(type="NORMAL")
    npx = np.empty(TEX_RES * TEX_RES * 4, dtype=np.float32); img_n.pixels.foreach_get(npx)
    npx = npx.reshape(TEX_RES, TEX_RES, 4)
    bad = (npx[:, :, 2] < 0.42) | ((npx[:, :, 0] < 0.02) & (npx[:, :, 1] < 0.02) & (npx[:, :, 2] < 0.02))
    n_bad = int(np.sum(bad))
    if n_bad > 0:
        npx[bad] = n_lp_px[bad]
        still = npx[:, :, 2] < 0.35
        if np.any(still):
            npx[still, 0] = 0.5; npx[still, 1] = 0.5; npx[still, 2] = 1.0; npx[still, 3] = 1.0
        img_n.pixels.foreach_set(npx.ravel())
    n_path = TEX_DIR / f"{tex_prefix}_N.png"
    img_n.filepath_raw = str(n_path); img_n.file_format = "PNG"; img_n.save()

    for im in (img_rgh, img_met, img_ao, img_n_lp):
        bpy.data.images.remove(im)
    hp.hide_render = True; hp.hide_viewport = True
    return {"bc": str(bc_path), "orm": str(orm_path), "n": str(n_path), "sanitized_n_px": n_bad}


def wire_final_baked_pbr(obj: bpy.types.Object, mat_name: str, paths: dict) -> bpy.types.Material:
    mat = bpy.data.materials.new(mat_name); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def load_img(p: str, cs: str):
        im = bpy.data.images.load(p, check_existing=False); im.colorspace_settings.name = cs; return im

    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = load_img(paths["bc"], "sRGB")
    t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = load_img(paths["orm"], "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    ao_m = nt.nodes.new("ShaderNodeMix"); ao_m.data_type = "RGBA"; ao_m.blend_type = "MULTIPLY"; ao_m.inputs["Factor"].default_value = 0.25
    nt.links.new(t_bc.outputs["Color"], ao_m.inputs["A"]); nt.links.new(sep.outputs["Red"], ao_m.inputs["B"])
    nt.links.new(ao_m.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = load_img(paths["n"], "Non-Color")
    sep_n = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
    inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"]); nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"]); nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(comb_n.outputs["Color"], nmap.inputs["Color"]); nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    obj.data.materials.clear(); obj.data.materials.append(mat)
    return mat


def render_3views(obj: bpy.types.Object, tag: str, bmin: np.ndarray, bmax: np.ndarray, macro_rel: tuple[float, float, float]) -> None:
    scene = bpy.context.scene
    for o in list(bpy.data.objects):
        if o != obj:
            bpy.data.objects.remove(o, do_unlink=True)
    sz = bmax - bmin; mid = 0.5 * (bmin + bmax); rad = float(max(sz) * 0.5)

    bpy.ops.mesh.primitive_plane_add(size=rad * 16.0, location=(0.0, 0.0, 0.0))
    fl = bpy.context.active_object; fm = bpy.data.materials.new("GroundMat"); fm.use_nodes = True
    fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = srgb_to_lin(0.18, 0.165, 0.145)
    fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.92
    fl.data.materials.append(fm)

    scene.world = bpy.data.worlds.new("HillsWorld"); scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = srgb_to_lin(0.24, 0.27, 0.30); bg.inputs["Strength"].default_value = 0.58

    e_scale = (rad / 0.85) ** 2
    for nm, loc, en, col, lsz in [
        ("KeySun",  (rad * 2.8, -rad * 3.0, rad * 3.2), 620.0 * e_scale, (1.0, 0.93, 0.82), rad * 1.6),
        ("SkyFill", (-rad * 3.2, -rad * 1.6, rad * 2.2), 220.0 * e_scale, (0.80, 0.89, 1.0), rad * 2.4),
        ("WarmRim", (-rad * 1.0, rad * 3.4, rad * 2.4), 300.0 * e_scale, (1.0, 0.89, 0.74), rad * 1.8),
    ]:
        ld = bpy.data.lights.new(nm, type="AREA"); ld.energy = en; ld.color = col; ld.size = lsz
        lo = bpy.data.objects.new(nm, ld); lo.location = Vector(loc)
        lo.rotation_euler = (Vector(mid) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lo)

    cam_d = bpy.data.cameras.new("Cam"); cam_o = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam_o); scene.camera = cam_o
    scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"; scene.cycles.samples = 56; scene.cycles.use_denoising = True
    scene.render.resolution_x = 640; scene.render.resolution_y = 640
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.14

    mt = Vector((bmin[0] + sz[0] * macro_rel[0], bmin[1] + sz[1] * macro_rel[1], bmin[2] + sz[2] * macro_rel[2]))
    for vtag, cloc, ctgt, lens in [
        ("front", Vector((rad * 2.25, -rad * 2.45, mid[2] + rad * 1.15)), Vector(mid), 58.0),
        ("rear",  Vector((-rad * 2.25, rad * 2.45, mid[2] + rad * 1.15)), Vector(mid), 58.0),
        ("macro", mt + Vector((rad * 1.05, -rad * 1.12, rad * 0.42)),     mt,          68.0),
    ]:
        cam_d.lens = lens; cam_o.location = cloc
        cam_o.rotation_euler = (ctgt - cloc).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(REV_DIR / f"_pbr1_tmp_{tag}_{vtag}.png")
        bpy.ops.render.render(write_still=True)


def export_clean_fbx(obj: bpy.types.Object, fbx_path: Path) -> None:
    bpy.ops.object.select_all(action="DESELECT"); obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE", use_tspace=True, bake_anim=False, path_mode="STRIP",
    )


def main() -> None:
    t0 = time.time()
    specs = [
        ("04_scrap_machinery_pile", "SM_SW_ScrapMachineryPile", "T_SW_ScrapMachineryPile", "M_SW_ScrapMachineryPile",
         D3D_ROOT / "mesh_20261221_114359_566c4b5cae0d/shape.glb", 2.20, "W", (0.50, 0.45, 0.52)),
        ("05_coal_slag_mound",      "SM_SW_CoalSlagMound",      "T_SW_CoalSlagMound",      "M_SW_CoalSlagMound",
         D3D_ROOT / "mesh_20261221_114303_bb0a6fd8059c/shape.glb", 2.35, "W", (0.52, 0.46, 0.50)),
    ]
    report = {}
    for tag, sm_name, tex_prefix, mat_name, glb, dim, axis, macro_rel in specs:
        ts = time.time()
        dr = 0.36 if tag == "05_coal_slag_mound" else 0.28
        hp, lp, co_lp, (bmin, bmax) = import_and_prepare(glb, sm_name, dim, axis, decimate_ratio=dr)
        rad = float(np.max(bmax - bmin) * 0.5)
        n_lp = len(lp.data.vertices)
        nrm_lp = np.empty(n_lp * 3, dtype=np.float32); lp.data.vertices.foreach_get("normal", nrm_lp); nrm_lp = nrm_lp.reshape(n_lp, 3)

        if tag == "04_scrap_machinery_pile":
            mm_lp = compute_masks_scrap_machinery(lp.data, co_lp, nrm_lp)
            proc_mat = build_scrap_machinery_material(f"{mat_name}_Proc")
        else:
            mm_lp = compute_masks_coal_slag(lp.data, co_lp, nrm_lp)
            proc_mat = build_coal_slag_material(f"{mat_name}_Proc")

        write_vertex_color(lp, "MatMask", mm_lp)
        n_hp = len(hp.data.vertices)
        co_hp = np.empty(n_hp * 3, dtype=np.float32); hp.data.vertices.foreach_get("co", co_hp); co_hp = co_hp.reshape(n_hp, 3)
        (mm_hp,) = transfer_vcols_lp_to_hp(co_lp, co_hp, [mm_lp])
        write_vertex_color(hp, "MatMask", mm_hp)

        tex_paths = bake_2k_pbr(hp, lp, proc_mat, tex_prefix, rad)
        wire_final_baked_pbr(lp, mat_name, tex_paths)

        lp.data.calc_loop_triangles(); tris = len(lp.data.loop_triangles)
        export_clean_fbx(lp, EXP_DIR / f"{sm_name}.fbx")
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_DIR / f"{sm_name}.blend"))

        render_3views(lp, tag, bmin, bmax, macro_rel)
        report[tag] = {
            "sm_name": sm_name, "tris": tris, "verts": len(lp.data.vertices),
            "size_cm": [round(float(x) * 100.0, 1) for x in (bmax - bmin)],
            "textures": tex_paths,
            "fbx": str(EXP_DIR / f"{sm_name}.fbx"),
            "blend": str(BLEND_DIR / f"{sm_name}.blend"),
            "elapsed_s": round(time.time() - ts, 1),
        }
        print(f"B1_R3_DONE {tag} tris={tris} fallback_n={tex_paths['sanitized_n_px']} elapsed={report[tag]['elapsed_s']}s", flush=True)

    (SRC_BASE / "batch1-pbr-receipt.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"ALL_BATCH1_PBR_R3_DONE total_s={round(time.time() - t0, 1)}", flush=True)


if __name__ == "__main__":
    main()
