"""SulfurMine-R1 V3 AAA Barracks Interior Props Builder:
  1. SM_SM_MinerDiningSpread_V3.blend/.fbx:
     High-detail sculpted 1F miners' mess table spread replacing crude SM_Bakery_BreadBasket_R2:
     - Woven linen table runner w/ hemmed border
     - Carved oval oak bread board + scored artisan crusty sourdough loaf + 2 cut slices + forged bread knife
     - 3 hand-thrown glazed stoneware stew bowls filled w/ hearty miners' stew + carved wooden spoons
     - 3 turned glazed ceramic dinner plates + folded linen napkins + forged iron forks
     - 3 coopered oak & brass-hooped ale tankards (filled w/ frothy ale) + 1 tall glazed ceramic pitcher
     - Forged wrought-iron chamber candlestick w/ dripping beeswax candle & glowing flame!
  2. SM_SM_MinerBunkBed_V3_{Burgundy,Olive,Indigo}.blend/.fbx:
     AAA sculpted double-decker miners' bunk beds replacing coarse flat SM_LM_BunkBed:
     - Heavy beveled timber frame + vertical headboard slats + forged iron L-brackets w/ 3D bolt heads + round oak ladder rungs
     - High-subdiv (48x26) diamond-tufted quilted ticking-stripe linen mattresses w/ piped welt seams
     - High-subdiv (36x28) plump slumped feather pillows w/ pinched corner ears, flange hem & head-crease
     - High-subdiv (56x44) sculpted wool blankets w/ folded-back cuff revealing linen sheet, diagonal rumples,
       organic pleated gravity folds overhanging rails, and true woven herringbone/twill wool PBR shaders w/ border stripes!

Every mesh is 100% identity-baked before saving .blend & .fbx so scene instancing has ZERO transform drift.
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

V2_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\SulfurMine-R1\HeroesV2")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\SulfurMine_R1")
SW_TEX  = Path(r"F:\FPSGAMEData\ArtProduction\SteamWorkshop\Textures")

V2_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0


def setup_cycles_gpu(samples=48):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            en = 0
            for d in prefs.devices:
                d.use = (d.type == backend)
                en += int(d.use)
            if en > 0:
                sc.cycles.device = "GPU"
                break
        except Exception:
            pass
    sc.cycles.samples = samples
    sc.cycles.max_bounces = 8
    sc.cycles.diffuse_bounces = 4
    sc.cycles.glossy_bounces = 4
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.view_settings.exposure = 0.08


def _load_img(path: Path, cs: str):
    im = bpy.data.images.load(str(path), check_existing=True)
    im.colorspace_settings.name = cs
    return im


def _connect_dx_normal(nt, img_node, strength=1.0):
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(img_node.outputs["Color"], sep.inputs["Color"])
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
    nt.links.new(sep.outputs["Green"], inv.inputs[1])
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(inv.outputs["Value"], comb.inputs["Green"])
    nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = strength
    nt.links.new(comb.outputs["Color"], nm.inputs["Color"])
    return nm


def make_photo_pbr(name, bc_p, orm_p, n_p, scale=1.0, box_proj=False, tint=(1, 1, 1, 1),
                   rough_bias=0.0, metal_scale=1.0, normal_str=1.0, ao_darken=0.45):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["Object" if box_proj else "UV"], mp.inputs["Vector"])
    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = _load_img(bc_p, "sRGB")
    t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = _load_img(orm_p, "Non-Color")
    t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = _load_img(n_p, "Non-Color")
    for tn in (t_bc, t_orm, t_n):
        if box_proj:
            tn.projection = "BOX"; tn.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1.0
    nt.links.new(t_bc.outputs["Color"], mul.inputs["A"]); mul.inputs["B"].default_value = tint
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 12; ao.inputs["Distance"].default_value = 0.22
    am = nt.nodes.new("ShaderNodeMix"); am.data_type = "RGBA"; am.blend_type = "MULTIPLY"; am.inputs["Factor"].default_value = ao_darken
    nt.links.new(mul.outputs["Result"], am.inputs["A"]); nt.links.new(ao.outputs["Color"], am.inputs["B"])
    nt.links.new(am.outputs["Result"], bsdf.inputs["Base Color"])
    sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    ra = nt.nodes.new("ShaderNodeMath"); ra.operation = "ADD"; ra.use_clamp = True
    nt.links.new(sep.outputs["Green"], ra.inputs[0]); ra.inputs[1].default_value = rough_bias
    nt.links.new(ra.outputs["Value"], bsdf.inputs["Roughness"])
    mm = nt.nodes.new("ShaderNodeMath"); mm.operation = "MULTIPLY"; mm.use_clamp = True
    nt.links.new(sep.outputs["Blue"], mm.inputs[0]); mm.inputs[1].default_value = metal_scale
    nt.links.new(mm.outputs["Value"], bsdf.inputs["Metallic"])
    nm = _connect_dx_normal(nt, t_n, strength=normal_str)
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


# =============================================================================
# TRUE WOVEN FABRIC, STONEWARE, BREAD & FOOD PBR SHADERS
# =============================================================================
def make_woven_fabric_pbr(
    name: str,
    base_col_a,
    base_col_b,
    stripe_col=None,
    weave_scale: float = 140.0,
    stripe_axis: str = "U",
    stripe_mode: str = "border",  # "border" | "ticking" | "none"
    roughness: float = 0.90,
    sheen: float = 0.55,
    bump_str: float = 0.34,
    ao_darken: float = 0.58,
):
    """True orthogonal warp x weft woven fabric shader with crisp thread micro-relief,
    optional frontier blanket border stripes or vintage mattress ticking stripes, organic tonal wear & crevice AO!"""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep_uv.inputs["Vector"])

    # Orthogonal warp & weft thread sine waves (crisp woven basket/twill micro-structure!)
    w_u = nt.nodes.new("ShaderNodeTexWave")
    w_u.wave_type = "BANDS"; w_u.bands_direction = "X"; w_u.wave_profile = "SIN"
    w_u.inputs["Scale"].default_value = weave_scale; w_u.inputs["Distortion"].default_value = 0.6; w_u.inputs["Detail"].default_value = 2.0
    nt.links.new(tc.outputs["UV"], w_u.inputs["Vector"])

    w_v = nt.nodes.new("ShaderNodeTexWave")
    w_v.wave_type = "BANDS"; w_v.bands_direction = "Y"; w_v.wave_profile = "SIN"
    w_v.inputs["Scale"].default_value = weave_scale; w_v.inputs["Distortion"].default_value = 0.6; w_v.inputs["Detail"].default_value = 2.0
    nt.links.new(tc.outputs["UV"], w_v.inputs["Vector"])

    # Combine warp + weft into authentic woven heightfield
    w_avg = nt.nodes.new("ShaderNodeMath"); w_avg.operation = "ADD"
    nt.links.new(w_u.outputs["Fac"], w_avg.inputs[0]); nt.links.new(w_v.outputs["Fac"], w_avg.inputs[1])
    w_half = nt.nodes.new("ShaderNodeMath"); w_half.operation = "MULTIPLY"; w_half.inputs[1].default_value = 0.5
    nt.links.new(w_avg.outputs["Value"], w_half.inputs[0])

    # Subtle fabric macro-wear / heathering mottling so fabric looks hand-loomed, never flat plastic!
    n_mac = nt.nodes.new("ShaderNodeTexNoise")
    n_mac.inputs["Scale"].default_value = 5.5; n_mac.inputs["Detail"].default_value = 8.0; n_mac.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["UV"], n_mac.inputs["Vector"])

    # Mix warp/weft yarn color variation
    yarn_fac = nt.nodes.new("ShaderNodeMix"); yarn_fac.data_type = "FLOAT"; yarn_fac.inputs["Factor"].default_value = 0.35
    nt.links.new(w_half.outputs["Value"], yarn_fac.inputs["A"]); nt.links.new(n_mac.outputs["Fac"], yarn_fac.inputs["B"])

    col_base = nt.nodes.new("ShaderNodeMix"); col_base.data_type = "RGBA"
    nt.links.new(yarn_fac.outputs["Result"], col_base.inputs["Factor"])
    col_base.inputs["A"].default_value = base_col_a
    col_base.inputs["B"].default_value = base_col_b
    cur_col = col_base.outputs["Result"]

    # Optional Authentic Woven Stripes (Frontier Wool Border Stripes OR Vintage Mattress Ticking!)
    if stripe_col is not None and stripe_mode != "none":
        coord_s = sep_uv.outputs["X"] if stripe_axis == "U" else sep_uv.outputs["Y"]
        if stripe_mode == "ticking":
            # Crisp thin blue-grey mattress ticking stripes running lengthwise
            st_w = nt.nodes.new("ShaderNodeTexWave")
            st_w.wave_type = "BANDS"; st_w.bands_direction = "Y" if stripe_axis == "V" else "X"
            st_w.inputs["Scale"].default_value = 11.0; st_w.inputs["Distortion"].default_value = 0.12
            nt.links.new(tc.outputs["UV"], st_w.inputs["Vector"])
            cr = nt.nodes.new("ShaderNodeValToRGB")
            cr.color_ramp.elements[0].position = 0.78; cr.color_ramp.elements[0].color = (0, 0, 0, 1)
            cr.color_ramp.elements[1].position = 0.85; cr.color_ramp.elements[1].color = (0.65, 0.65, 0.65, 1)
            nt.links.new(st_w.outputs["Fac"], cr.inputs["Fac"])
            s_mix = nt.nodes.new("ShaderNodeMix"); s_mix.data_type = "RGBA"
            nt.links.new(cr.outputs["Color"], s_mix.inputs["Factor"])
            nt.links.new(cur_col, s_mix.inputs["A"]); s_mix.inputs["B"].default_value = stripe_col
            cur_col = s_mix.outputs["Result"]
        elif stripe_mode == "border":
            # Classic Hudson-Bay / Frontier wool blanket twin woven bands near head/foot edges (u ~ 0.14..0.24 & 0.80..0.88)!
            cr = nt.nodes.new("ShaderNodeValToRGB")
            cr.color_ramp.interpolation = "CONSTANT"
            els = cr.color_ramp.elements
            els[0].position = 0.0;  els[0].color = (0, 0, 0, 1)
            els[1].position = 0.12; els[1].color = (0.88, 0.88, 0.88, 1)
            e2 = els.new(0.155); e2.color = (0, 0, 0, 1)
            e3 = els.new(0.178); e3.color = (0.88, 0.88, 0.88, 1)
            e4 = els.new(0.228); e4.color = (0, 0, 0, 1)
            e5 = els.new(0.790); e5.color = (0.88, 0.88, 0.88, 1)
            e6 = els.new(0.840); e6.color = (0, 0, 0, 1)
            e7 = els.new(0.862); e7.color = (0.88, 0.88, 0.88, 1)
            e8 = els.new(0.892); e8.color = (0, 0, 0, 1)
            nt.links.new(coord_s, cr.inputs["Fac"])
            s_mix = nt.nodes.new("ShaderNodeMix"); s_mix.data_type = "RGBA"
            nt.links.new(cr.outputs["Color"], s_mix.inputs["Factor"])
            nt.links.new(cur_col, s_mix.inputs["A"]); s_mix.inputs["B"].default_value = stripe_col
            cur_col = s_mix.outputs["Result"]

    # Deep Fold / Tuft Crevice Ambient Occlusion!
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 16; ao.inputs["Distance"].default_value = 0.18
    am = nt.nodes.new("ShaderNodeMix"); am.data_type = "RGBA"; am.blend_type = "MULTIPLY"; am.inputs["Factor"].default_value = ao_darken
    nt.links.new(cur_col, am.inputs["A"]); nt.links.new(ao.outputs["Color"], am.inputs["B"])
    nt.links.new(am.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = roughness
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen
    if "Sheen Roughness" in bsdf.inputs:
        bsdf.inputs["Sheen Roughness"].default_value = 0.55

    # Fine micro-crease noise + woven warp/weft thread bump!
    n_wr = nt.nodes.new("ShaderNodeTexNoise"); n_wr.inputs["Scale"].default_value = 18.0; n_wr.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["UV"], n_wr.inputs["Vector"])
    b_mix = nt.nodes.new("ShaderNodeMix"); b_mix.data_type = "FLOAT"; b_mix.inputs["Factor"].default_value = 0.30
    nt.links.new(w_half.outputs["Value"], b_mix.inputs["A"]); nt.links.new(n_wr.outputs["Fac"], b_mix.inputs["B"])
    bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = bump_str; bmp.inputs["Distance"].default_value = 0.004
    nt.links.new(b_mix.outputs["Result"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_glazed_stoneware_mat(name, col_lo, col_hi, rough=0.22, coat=0.55):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 12.0; n1.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.28; cr.color_ramp.elements[0].color = col_lo
    cr.color_ramp.elements[1].position = 0.78; cr.color_ramp.elements[1].color = col_hi
    nt.links.new(n1.outputs["Fac"], cr.inputs["Fac"])
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 12; ao.inputs["Distance"].default_value = 0.08
    am = nt.nodes.new("ShaderNodeMix"); am.data_type = "RGBA"; am.blend_type = "MULTIPLY"; am.inputs["Factor"].default_value = 0.48
    nt.links.new(cr.outputs["Color"], am.inputs["A"]); nt.links.new(ao.outputs["Color"], am.inputs["B"])
    nt.links.new(am.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.14
    # Subtle wheel-thrown pottery turning rings!
    wv = nt.nodes.new("ShaderNodeTexWave"); wv.wave_type = "BANDS"; wv.bands_direction = "Z"; wv.inputs["Scale"].default_value = 55.0; wv.inputs["Distortion"].default_value = 0.4
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.08; bmp.inputs["Distance"].default_value = 0.002
    nt.links.new(wv.outputs["Fac"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_crusty_bread_mat(name="M_Dining_SourdoughCrust"):
    m = bpy.data.materials.new(name)
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 22.0; n1.inputs["Detail"].default_value = 12.0; n1.inputs["Roughness"].default_value = 0.78
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.24; cr.color_ramp.elements[0].color = (0.14, 0.055, 0.012, 1.0)
    e1 = cr.color_ramp.elements.new(0.56); e1.color = (0.42, 0.19, 0.045, 1.0)
    cr.color_ramp.elements[2].position = 0.82; cr.color_ramp.elements[2].color = (0.76, 0.64, 0.44, 1.0)  # rustic flour dusting!
    nt.links.new(n1.outputs["Fac"], cr.inputs["Fac"])
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 12; ao.inputs["Distance"].default_value = 0.06
    am = nt.nodes.new("ShaderNodeMix"); am.data_type = "RGBA"; am.blend_type = "MULTIPLY"; am.inputs["Factor"].default_value = 0.55
    nt.links.new(cr.outputs["Color"], am.inputs["A"]); nt.links.new(ao.outputs["Color"], am.inputs["B"])
    nt.links.new(am.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.88
    bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.42; bmp.inputs["Distance"].default_value = 0.008
    nt.links.new(n1.outputs["Fac"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_simple_pbr(name, rgba, rough=0.45, metal=0.0, bump_scale=24.0, bump_str=0.08, emit_col=None, emit_str=0.0):
    m = bpy.data.materials.new(name)
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emit_col and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emit_col
        bsdf.inputs["Emission Strength"].default_value = emit_str
    if bump_str > 0.0:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = bump_scale; n.inputs["Detail"].default_value = 7.0
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
        bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = bump_str; bmp.inputs["Distance"].default_value = 0.004
        nt.links.new(n.outputs["Fac"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


# =============================================================================
# GEOMETRY PRIMITIVES (HIGH-RES LATHE, SCULPTED CLOTH GRID, BEVELED JOINERY)
# =============================================================================
def add_box(bm, center, size, mat_idx=0, rot=(0.0, 0.0, 0.0), bevel=0.005, segs=1):
    m = (Matrix.Translation(center)
         @ Matrix.Rotation(rot[2], 4, "Z")
         @ Matrix.Rotation(rot[1], 4, "Y")
         @ Matrix.Rotation(rot[0], 4, "X")
         @ Matrix.Diagonal((size[0], size[1], size[2], 1.0)))
    vs = bmesh.ops.create_cube(bm, size=1.0, matrix=m)["verts"]
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mat_idx; f.smooth = False
    if bevel > 0.0:
        edges = list({e for v in vs for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(size) * 0.25), segments=segs, affect="EDGES", clamp_overlap=True)
    return vs


def add_lathe(bm, origin, profile_zr, mat_idx=0, sides=36, rot=(0.0, 0.0, 0.0), scale_xy=(1.0, 1.0), smooth=True):
    """Profile is list of (z, radius). Builds watertight revolved surface with smooth normals."""
    m = Matrix.Translation(origin) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    rings = []
    for z, r in profile_zr:
        if r <= 1e-5:
            rings.append([bm.verts.new(m @ Vector((0.0, 0.0, z)))])
        else:
            row = []
            for k in range(sides):
                a = k * math.tau / sides
                row.append(bm.verts.new(m @ Vector((math.cos(a) * r * scale_xy[0], math.sin(a) * r * scale_xy[1], z))))
            rings.append(row)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1 and len(r1) == sides:
            for k in range(sides):
                kn = (k + 1) % sides
                f = bm.faces.new((r0[0], r1[kn], r1[k])); f.material_index = mat_idx; f.smooth = smooth
        elif len(r0) == sides and len(r1) == 1:
            for k in range(sides):
                kn = (k + 1) % sides
                f = bm.faces.new((r0[k], r0[kn], r1[0])); f.material_index = mat_idx; f.smooth = smooth
        elif len(r0) == sides and len(r1) == sides:
            for k in range(sides):
                kn = (k + 1) % sides
                f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k])); f.material_index = mat_idx; f.smooth = smooth


def add_tube(bm, pts, radii, mat_idx=0, sides=14, cap_ends=True, smooth=True):
    """Sweep smooth cylindrical/tapered tube along 3D polyline pts."""
    if isinstance(radii, (int, float)):
        radii = [float(radii)] * len(pts)
    vecs = [Vector(p) for p in pts]
    rings = []
    prev_n = None
    for i, p in enumerate(vecs):
        if i == 0:
            t = (vecs[1] - vecs[0]).normalized()
        elif i == len(vecs) - 1:
            t = (vecs[-1] - vecs[-2]).normalized()
        else:
            t = (vecs[i + 1] - vecs[i - 1]).normalized()
        if prev_n is None:
            ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            n = t.cross(ref).normalized()
        else:
            n = (prev_n - t * prev_n.dot(t))
            n = n.normalized() if n.length > 1e-5 else t.cross(Vector((0, 1, 0))).normalized()
        b_v = t.cross(n).normalized()
        prev_n = n
        r = radii[i]
        row = [bm.verts.new(p + (n * math.cos(k * math.tau / sides) + b_v * math.sin(k * math.tau / sides)) * r) for k in range(sides)]
        rings.append(row)
    for i in range(len(rings) - 1):
        for k in range(sides):
            kn = (k + 1) % sides
            f = bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
            f.material_index = mat_idx; f.smooth = smooth
    if cap_ends:
        f0 = bm.faces.new(list(reversed(rings[0]))); f0.material_index = mat_idx
        f1 = bm.faces.new(rings[-1]); f1.material_index = mat_idx


def add_sculpted_closed_cloth_shell(bm, top_grid, bot_grid, mat_idx, uv_scale=(1.0, 1.0)):
    """Build a watertight high-subdiv 2-sided smooth cloth/cushion mesh with clean parametric [0..1] UVs!"""
    nu = len(top_grid)
    nv = len(top_grid[0])
    uv_l = bm.loops.layers.uv.verify()
    vt = [[bm.verts.new(top_grid[i][j]) for j in range(nv)] for i in range(nu)]
    vb = [[bm.verts.new(bot_grid[i][j]) for j in range(nv)] for i in range(nu)]

    def set_uv(f, coords):
        for lp, uv in zip(f.loops, coords):
            lp[uv_l].uv = (uv[0] * uv_scale[0], uv[1] * uv_scale[1])

    for i in range(nu - 1):
        u0, u1 = i / (nu - 1), (i + 1) / (nu - 1)
        for j in range(nv - 1):
            v0, v1 = j / (nv - 1), (j + 1) / (nv - 1)
            ft = bm.faces.new((vt[i][j], vt[i + 1][j], vt[i + 1][j + 1], vt[i][j + 1]))
            ft.material_index = mat_idx; ft.smooth = True
            set_uv(ft, ((u0, v0), (u1, v0), (u1, v1), (u0, v1)))
            fb = bm.faces.new((vb[i][j], vb[i][j + 1], vb[i + 1][j + 1], vb[i + 1][j]))
            fb.material_index = mat_idx; fb.smooth = True
            set_uv(fb, ((u0, v0), (u0, v1), (u1, v1), (u1, v0)))

    # Stitch all 4 perimeter hems watertight!
    for i in range(nu - 1):
        u0, u1 = i / (nu - 1), (i + 1) / (nu - 1)
        f1 = bm.faces.new((vb[i][0], vb[i + 1][0], vt[i + 1][0], vt[i][0]))
        f1.material_index = mat_idx; f1.smooth = True; set_uv(f1, ((u0, 0), (u1, 0), (u1, 0.02), (u0, 0.02)))
        f2 = bm.faces.new((vt[i][nv - 1], vt[i + 1][nv - 1], vb[i + 1][nv - 1], vb[i][nv - 1]))
        f2.material_index = mat_idx; f2.smooth = True; set_uv(f2, ((u0, 0.98), (u1, 0.98), (u1, 1), (u0, 1)))
    for j in range(nv - 1):
        v0, v1 = j / (nv - 1), (j + 1) / (nv - 1)
        f3 = bm.faces.new((vt[0][j], vt[0][j + 1], vb[0][j + 1], vb[0][j]))
        f3.material_index = mat_idx; f3.smooth = True; set_uv(f3, ((0, v0), (0, v1), (0.02, v1), (0.02, v0)))
        f4 = bm.faces.new((vb[nu - 1][j], vb[nu - 1][j + 1], vt[nu - 1][j + 1], vt[nu - 1][j]))
        f4.material_index = mat_idx; f4.smooth = True; set_uv(f4, ((0.98, v0), (0.98, v1), (1, v1), (1, v0)))


def box_uv_unassigned(obj, scale_m=0.85, skip_mat_indices=()):
    bm = bmesh.new(); bm.from_mesh(obj.data)
    uv_l = bm.loops.layers.uv.verify()
    for f in bm.faces:
        if f.material_index in skip_mat_indices:
            continue
        n = f.normal; ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay: u, v = co.x / scale_m, co.y / scale_m
            elif ax >= ay: u, v = co.y / scale_m, co.z / scale_m
            else: u, v = co.x / scale_m, co.z / scale_m
            lp[uv_l].uv = (u, v)
    bm.to_mesh(obj.data); bm.free()


def save_identity_asset(name: str, objs: list):
    bpy.context.view_layer.update()
    for o in objs:
        if o.type != "MESH":
            continue
        mw = o.matrix_world.copy()
        if o.data.users > 1:
            o.data = o.data.copy()
        o.parent = None
        o.data.transform(mw)
        o.location = (0.0, 0.0, 0.0)
        o.rotation_mode = "XYZ"
        o.rotation_euler = (0.0, 0.0, 0.0)
        o.scale = (1.0, 1.0, 1.0)
        o.matrix_world = Matrix.Identity(4)
        o.data.update()
    bpy.context.view_layer.update()
    blend_p = V2_DIR / f"{name}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_p))
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    fbx_p = V2_DIR / f"{name}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_p), use_selection=True, global_scale=1.0, apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL", axis_forward="-Y", axis_up="Z",
        use_mesh_modifiers=True, mesh_smooth_type="FACE", object_types={"MESH"}, add_leaf_bones=False,
    )
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs)
    print(f"[AAA-INT-SAVE] {name}: tris={tris:,} -> {blend_p.name}", flush=True)
    return tris


def render_studio_shot(objs, out_png: Path, cam_mult=(-1.35, -1.20, 0.72), lens=50.0, bg_col=(0.11, 0.12, 0.15, 1.0)):
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    setup_cycles_gpu(samples=48)
    w = bpy.data.worlds.new("StudioW"); sc.world = w
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = bg_col
        bg.inputs["Strength"].default_value = 0.85

    pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
    arr = np.array([[p.x, p.y, p.z] for p in pts])
    bmin, bmax = arr.min(axis=0), arr.max(axis=0)
    span = bmax - bmin
    ctr = Vector(((bmin[0] + bmax[0]) * 0.5, (bmin[1] + bmax[1]) * 0.5, bmin[2] + span[2] * 0.44))
    rad = max(span[0], span[1], span[2])

    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=rad * 1.4, fill_type="NGON", location=(ctr.x, ctr.y, bmin[2] - 0.002))
    flr = bpy.context.active_object
    fm = make_photo_pbr("M_QA_OakTableTop", SW_TEX / "T_SW_FineHardwood_BC.png", SW_TEX / "T_SW_FineHardwood_ORM.png",
                        SW_TEX / "T_SW_FineHardwood_N.png", scale=1.2, box_proj=True, tint=(0.45, 0.34, 0.24, 1.0))
    flr.data.materials.append(fm)

    sun = bpy.data.lights.new("KeySun", "SUN"); sun.energy = 3.8; sun.color = (1.0, 0.92, 0.80); sun.angle = math.radians(4.0)
    so = bpy.data.objects.new("KeySun", sun); so.rotation_euler = (math.radians(48), math.radians(16), math.radians(-35))
    sc.collection.objects.link(so)

    rim = bpy.data.lights.new("RimArea", "AREA"); rim.energy = rad * rad * 18.0; rim.color = (0.76, 0.88, 1.0); rim.size = rad * 1.1
    ro = bpy.data.objects.new("RimArea", rim); ro.location = ctr + Vector((rad * 1.3, rad * 1.1, rad * 1.0))
    ro.rotation_euler = (ctr - ro.location).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(ro)

    cam_d = bpy.data.cameras.new("QACam"); cam_d.lens = lens
    cam_o = bpy.data.objects.new("QACam", cam_d)
    cam_o.location = ctr + Vector((rad * cam_mult[0], rad * cam_mult[1], rad * cam_mult[2]))
    cam_o.rotation_euler = (ctr - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(cam_o); sc.camera = cam_o
    sc.render.resolution_x = 1200; sc.render.resolution_y = 840
    sc.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    for lo in (flr, so, ro, cam_o):
        bpy.data.objects.remove(lo, do_unlink=True)
    print(f"[AAA-INT-QA] Rendered {out_png.name}", flush=True)


# =============================================================================
# 1. AAA 1F MINERS' DINING TABLEWARE SPREAD (`SM_SM_MinerDiningSpread_V3`)
# =============================================================================
def build_dining_spread_v3():
    clear_scene()
    m_oak    = make_photo_pbr("M_Din_CarvedOak", SW_TEX / "T_SW_FineHardwood_BC.png", SW_TEX / "T_SW_FineHardwood_ORM.png", SW_TEX / "T_SW_FineHardwood_N.png", scale=2.2, box_proj=True, tint=(0.68, 0.50, 0.34, 1.0), rough_bias=0.04)
    m_walnut = make_photo_pbr("M_Din_DarkWalnut", SW_TEX / "T_SW_FineHardwood_BC.png", SW_TEX / "T_SW_FineHardwood_ORM.png", SW_TEX / "T_SW_FineHardwood_N.png", scale=2.6, box_proj=True, tint=(0.34, 0.22, 0.14, 1.0), rough_bias=0.02)
    m_iron   = make_photo_pbr("M_Din_ForgeIron", SW_TEX / "T_SW_ForgeIron_BC.png", SW_TEX / "T_SW_ForgeIron_ORM.png", SW_TEX / "T_SW_ForgeIron_N.png", scale=3.0, box_proj=True, tint=(0.36, 0.34, 0.32, 1.0), rough_bias=-0.06, metal_scale=1.0)
    m_steel  = make_simple_pbr("M_Din_KnifeSteel", (0.72, 0.71, 0.70, 1.0), rough=0.22, metal=0.96, bump_str=0.04)
    m_brass  = make_simple_pbr("M_Din_AgedBrass", (0.74, 0.54, 0.20, 1.0), rough=0.30, metal=0.95, bump_str=0.05)
    m_runner = make_woven_fabric_pbr("M_Din_TableRunner", (0.58, 0.51, 0.39, 1.0), (0.48, 0.41, 0.31, 1.0),
                                     stripe_col=(0.32, 0.14, 0.10, 1.0), weave_scale=150.0, stripe_axis="V", stripe_mode="border", roughness=0.92, sheen=0.45, bump_str=0.30)
    m_bowl   = make_glazed_stoneware_mat("M_Din_StonewareOlive", (0.14, 0.16, 0.12, 1.0), (0.28, 0.30, 0.22, 1.0), rough=0.22, coat=0.65)
    m_plate  = make_glazed_stoneware_mat("M_Din_StonewareCream", (0.46, 0.41, 0.33, 1.0), (0.64, 0.58, 0.48, 1.0), rough=0.28, coat=0.55)
    m_pitch  = make_glazed_stoneware_mat("M_Din_PitcherAmber", (0.24, 0.12, 0.05, 1.0), (0.46, 0.24, 0.10, 1.0), rough=0.18, coat=0.75)
    m_stew   = make_simple_pbr("M_Din_HeartyStew", (0.22, 0.09, 0.03, 1.0), rough=0.16, metal=0.0, bump_scale=35.0, bump_str=0.26)
    m_crust  = make_crusty_bread_mat("M_Din_SourdoughCrust")
    m_crumb  = make_simple_pbr("M_Din_BreadCrumb", (0.74, 0.62, 0.42, 1.0), rough=0.92, bump_scale=75.0, bump_str=0.32)
    m_ale    = make_simple_pbr("M_Din_FrothyAle", (0.82, 0.68, 0.44, 1.0), rough=0.42, bump_scale=48.0, bump_str=0.20)
    m_wax    = make_simple_pbr("M_Din_Beeswax", (0.82, 0.70, 0.42, 1.0), rough=0.38, bump_scale=18.0, bump_str=0.10)
    m_flame  = make_simple_pbr("M_Din_CandleFlame", (1.0, 0.80, 0.28, 1.0), rough=0.2, bump_str=0.0, emit_col=(1.0, 0.64, 0.16, 1.0), emit_str=26.0)
    # 0=Oak, 1=Walnut, 2=Iron, 3=Steel, 4=Brass, 5=Runner, 6=Bowl, 7=Plate, 8=Pitcher, 9=Stew, 10=Crust, 11=Crumb, 12=Ale, 13=Wax, 14=Flame
    mats = [m_oak, m_walnut, m_iron, m_steel, m_brass, m_runner, m_bowl, m_plate, m_pitch, m_stew, m_crust, m_crumb, m_ale, m_wax, m_flame]

    bm = bmesh.new()

    # 1) Woven Linen Table Runner (1.16 x 0.34 m, thin sculpted cloth resting flush at Z=0.001..0.006 m!)
    nu_r, nv_r = 32, 14
    rt, rb = [], []
    for i in range(nu_r):
        u = -1.0 + 2.0 * i / (nu_r - 1)
        row_t, row_b = [], []
        for j in range(nv_r):
            v = -1.0 + 2.0 * j / (nv_r - 1)
            px = u * 0.58
            py = v * 0.17
            ripple = 0.0016 * math.sin(u * 7.5 + v * 3.0) + 0.0010 * math.cos(v * 9.0 - u * 4.0)
            hem = 0.0012 if (abs(u) > 0.92 or abs(v) > 0.88) else 0.0
            row_t.append((px, py, 0.0045 + ripple + hem))
            row_b.append((px, py, 0.0005))
        rt.append(row_t); rb.append(row_b)
    add_sculpted_closed_cloth_shell(bm, rt, rb, mat_idx=5, uv_scale=(1.0, 1.0))

    # 2) Carved Oval Oak Bread Board (at (-0.06, +0.02, 0.005)) + Artisan Scored Sourdough Loaf + 2 Cut Slices + Bread Knife!
    bx, by, bz = -0.06, 0.02, 0.005
    add_lathe(bm, (bx, by, bz), [
        (0.0, 0.0), (0.0, 0.135), (0.004, 0.145), (0.018, 0.146), (0.022, 0.140),
        (0.022, 0.128), (0.019, 0.124), (0.021, 0.118), (0.021, 0.0),
    ], mat_idx=0, sides=40, scale_xy=(1.32, 0.86), rot=(0, 0, math.radians(8)))
    # Carved oak thumb handle tab on left end of cutting board
    add_box(bm, (bx - 0.21, by - 0.03, bz + 0.011), (0.075, 0.048, 0.018), mat_idx=0, rot=(0, 0, math.radians(8)), bevel=0.006)

    # High-subdiv Sculpted Scored Sourdough Loaf sitting on board (Z = bz + 0.021)!
    loaf_bm_vs = bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)["verts"]
    loaf_m = Matrix.Translation((bx - 0.04, by + 0.01, bz + 0.021)) @ Matrix.Rotation(math.radians(12), 4, "Z")
    for v in loaf_bm_vs:
        p = v.co.copy()
        # Flatten bottom cleanly so loaf rests flush on cutting board!
        if p.z < 0.0:
            p.z *= 0.12
        else:
            p.z = (p.z ** 0.82) * 0.92
        # 3 Diagonal baker's expansion score slashes across top crust!
        slash = 0.0
        if p.z > 0.30:
            for sc_u in (-0.42, 0.0, 0.42):
                d = abs((p.x - sc_u) * 0.85 + p.y * 0.52)
                if d < 0.095:
                    slash -= 0.12 * (1.0 - d / 0.095) ** 1.5
        bumpy = 1.0 + 0.045 * math.sin(p.x * 9.0 + p.y * 7.0) * math.cos(p.z * 8.0)
        p.x *= 0.115 * bumpy
        p.y *= 0.078 * bumpy
        p.z = max(0.0, (p.z + slash) * 0.082 * bumpy)
        v.co = loaf_m @ p
    for f in {f for v in loaf_bm_vs for f in v.link_faces}:
        f.material_index = 10; f.smooth = True

    # 2 Cut Sourdough Bread Slices (authentic flat half-dome bread slices w/ dark toasted crust rim & airy crumb!)
    for si, (sx_o, sy_o, rot_y, rot_z) in enumerate(((0.088, -0.008, 0.42, 0.16), (0.116, -0.016, 0.74, 0.22))):
        sm = Matrix.Translation((bx + sx_o, by + sy_o, bz + 0.021)) @ Euler((0.0, rot_y, rot_z), "XYZ").to_matrix().to_4x4()
        # Build flat-bottomed arched sourdough slice cross-section extruded 1.4 cm thick along local X
        n_arc = 14
        ring_a, ring_b = [], []
        for ia in range(n_arc + 1):
            a = math.pi * (ia / n_arc)
            sy_p = -0.058 * math.cos(a)
            sz_p = 0.056 * (math.sin(a) ** 0.82)
            ring_a.append(bm.verts.new(sm @ Vector((-0.007, sy_p, sz_p))))
            ring_b.append(bm.verts.new(sm @ Vector((+0.007, sy_p, sz_p))))
        # Cut crumb faces (front & back = mat 11), outer arched crust rim = mat 10!
        fa = bm.faces.new(list(reversed(ring_a))); fa.material_index = 11
        fb = bm.faces.new(ring_b); fb.material_index = 11
        for ia in range(n_arc):
            fr = bm.faces.new((ring_a[ia], ring_a[ia + 1], ring_b[ia + 1], ring_b[ia]))
            fr.material_index = 10; fr.smooth = True
        fbot = bm.faces.new((ring_a[-1], ring_a[0], ring_b[0], ring_b[-1])); fbot.material_index = 10
        # Clamp lowest vertices cleanly onto cutting board top
        for v in ring_a + ring_b:
            if v.co.z < bz + 0.021:
                v.co.z = bz + 0.021

    # Forged Carbon-Steel Bread Knife resting diagonally on cutting board edge!
    kx, ky, kz, krz = bx + 0.06, by - 0.095, bz + 0.025, math.radians(-18)
    add_box(bm, (kx + 0.055 * math.cos(krz), ky + 0.055 * math.sin(krz), kz + 0.002), (0.145, 0.022, 0.003), mat_idx=3, rot=(0, 0, krz), bevel=0.001)
    add_box(bm, (kx - 0.022 * math.cos(krz), ky - 0.022 * math.sin(krz), kz + 0.005), (0.014, 0.024, 0.014), mat_idx=4, rot=(0, 0, krz), bevel=0.002)
    add_lathe(bm, (kx - 0.028 * math.cos(krz), ky - 0.028 * math.sin(krz), kz + 0.008),
              [(0.0, 0.0), (0.002, 0.010), (0.045, 0.012), (0.092, 0.013), (0.100, 0.008), (0.104, 0.0)],
              mat_idx=1, sides=16, rot=(0, -math.pi * 0.5, krz))

    # 3) Helper for Turned Glazed Stoneware Stew Bowl + Hearty Stew + Carved Wooden Spoon!
    def add_stew_bowl(px, py, pz, spoon_ang=0.4, filled=True):
        # Smooth 36-sided thick-walled wheel-thrown stoneware bowl (diameter 17.5 cm, height 7.4 cm)
        add_lathe(bm, (px, py, pz), [
            (0.0, 0.0), (0.0, 0.046), (0.008, 0.050), (0.022, 0.072), (0.048, 0.086),
            (0.068, 0.089), (0.074, 0.086), (0.074, 0.078), (0.064, 0.078),
            (0.042, 0.073), (0.020, 0.056), (0.010, 0.036), (0.009, 0.0),
        ], mat_idx=6, sides=36)
        if filled:
            # Glossy bubbling rich beef-and-root-veg stew surface + 4 hearty stew chunks!
            add_lathe(bm, (px, py, pz + 0.054), [(0.0, 0.076), (0.004, 0.052), (0.005, 0.0)], mat_idx=9, sides=28)
            for ci, (dx, dy, cr) in enumerate(((-0.022, 0.016, 0.012), (0.018, -0.014, 0.010), (0.012, 0.024, 0.009), (-0.014, -0.022, 0.011))):
                cvs = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=cr,
                                                 matrix=Matrix.Translation((px + dx, py + dy, pz + 0.056)) @ Matrix.Diagonal((1.2, 0.9, 0.65, 1.0)))["verts"]
                for f in {f for v in cvs for f in v.link_faces}:
                    f.material_index = 10 if ci % 2 == 0 else 1; f.smooth = True
        # Carved wooden spoon resting leaning out over the bowl rim!
        ca, sa = math.cos(spoon_ang), math.sin(spoon_ang)
        sp_pts = [
            (px - ca * 0.018, py - sa * 0.018, pz + 0.038),
            (px + ca * 0.032, py + sa * 0.032, pz + 0.058),
            (px + ca * 0.088, py + sa * 0.088, pz + 0.084),
            (px + ca * 0.145, py + sa * 0.145, pz + 0.106),
        ]
        add_tube(bm, sp_pts, [0.014, 0.006, 0.0055, 0.0075], mat_idx=0, sides=10)

    # 4) Helper for Turned Ceramic Dinner Plate (diameter 24.5 cm) + Folded Napkin + Forged Iron Fork!
    def add_dinner_plate(px, py, pz, seat_yaw=0.0):
        add_lathe(bm, (px, py, pz), [
            (0.0, 0.0), (0.0, 0.068), (0.006, 0.075), (0.016, 0.118), (0.022, 0.124),
            (0.024, 0.118), (0.018, 0.095), (0.009, 0.068), (0.008, 0.0),
        ], mat_idx=7, sides=36)
        # Folded linen napkin + forged iron fork neatly placed beside plate
        ca, sa = math.cos(seat_yaw), math.sin(seat_yaw)
        nx, ny = px + ca * 0.155, py + sa * 0.155
        add_box(bm, (nx, ny, pz + 0.006), (0.075, 0.155, 0.010), mat_idx=5, rot=(0, 0, seat_yaw + 0.08), bevel=0.003)
        add_box(bm, (nx, ny, pz + 0.013), (0.008, 0.138, 0.003), mat_idx=2, rot=(0, 0, seat_yaw + 0.05), bevel=0.001)
        for ti in (-0.007, 0.0, 0.007):
            add_box(bm, (nx + ti * ca - 0.072 * sa, ny + ti * sa + 0.072 * ca, pz + 0.013), (0.0025, 0.036, 0.0025), mat_idx=2, rot=(0, 0, seat_yaw + 0.05), bevel=0.0005)

    # 5) Helper for Coopered Oak & Brass-Hooped Miners' Ale Tankard (height 14.2 cm)!
    def add_tankard(px, py, pz, handle_yaw=0.0):
        add_lathe(bm, (px, py, pz), [
            (0.0, 0.0), (0.0, 0.048), (0.010, 0.051), (0.065, 0.048), (0.134, 0.042),
            (0.142, 0.041), (0.142, 0.036), (0.125, 0.037), (0.015, 0.042), (0.012, 0.0),
        ], mat_idx=0, sides=20)
        # 2 Forged brass cooper hoops hugging barrel staves!
        for hz, hr in ((0.032, 0.0512), (0.106, 0.0458)):
            add_lathe(bm, (px, py, pz + hz), [(-0.009, hr), (0.009, hr)], mat_idx=4, sides=28)
        # Frothy amber ale inside mug
        add_lathe(bm, (px, py, pz + 0.124), [(0.0, 0.037), (0.005, 0.022), (0.006, 0.0)], mat_idx=12, sides=24)
        # Smooth curved oak C-handle (9 points -> silky artisan curve, zero sharp bends!)
        ca, sa = math.cos(handle_yaw), math.sin(handle_yaw)
        hpts = [
            (px + ca * (0.042 + 0.041 * math.sin(math.pi * (k / 8.0)) ** 0.75),
             py + sa * (0.042 + 0.041 * math.sin(math.pi * (k / 8.0)) ** 0.75),
             pz + 0.118 - 0.092 * (k / 8.0))
            for k in range(9)
        ]
        add_tube(bm, hpts, [0.0075] * 9, mat_idx=1, sides=12)

    # 6) Tall Hand-Thrown Glazed Ceramic Ale Pitcher (height 26.5 cm) at (+0.34, +0.06)!
    px_p, py_p = 0.34, 0.06
    add_lathe(bm, (px_p, py_p, 0.005), [
        (0.0, 0.0), (0.0, 0.058), (0.015, 0.064), (0.075, 0.095), (0.140, 0.088),
        (0.195, 0.054), (0.235, 0.052), (0.262, 0.064), (0.268, 0.060), (0.265, 0.054),
        (0.220, 0.046), (0.140, 0.076), (0.020, 0.050), (0.018, 0.0),
    ], mat_idx=8, sides=36)
    # Smooth curved ceramic strap handle on pitcher (10 smooth spline points!)
    pa = math.radians(-35)
    ca, sa = math.cos(pa), math.sin(pa)
    p_hpts = []
    for k in range(10):
        tk = k / 9.0
        r_arc = 0.054 + 0.076 * (math.sin(tk * math.pi) ** 0.72) + 0.032 * tk
        z_arc = 0.240 - 0.158 * tk + 0.016 * math.sin(tk * math.pi)
        p_hpts.append((px_p + ca * r_arc, py_p + sa * r_arc, z_arc))
    add_tube(bm, p_hpts, [0.0095] * 10, mat_idx=8, sides=12)

    # 7) Forged Wrought-Iron Chamber Candlestick + Melting Beeswax Pillar Candle + Glowing Flame at (+0.18, +0.02)!
    cx, cy, cz = 0.18, 0.01, 0.005
    add_lathe(bm, (cx, cy, cz), [
        (0.0, 0.0), (0.0, 0.064), (0.005, 0.072), (0.016, 0.076), (0.018, 0.070),
        (0.008, 0.058), (0.008, 0.020), (0.042, 0.016), (0.055, 0.026),
        (0.060, 0.028), (0.060, 0.020), (0.025, 0.018), (0.022, 0.0),
    ], mat_idx=2, sides=32)
    # Iron thumb-loop handle
    add_tube(bm, [
        (cx + 0.072, cy, cz + 0.014), (cx + 0.096, cy, cz + 0.024), (cx + 0.098, cy, cz + 0.046),
        (cx + 0.082, cy, cz + 0.052), (cx + 0.068, cy, cz + 0.036), (cx + 0.068, cy, cz + 0.016),
    ], 0.0042, mat_idx=2, sides=10, cap_ends=False)
    # Dripping Beeswax Candle
    add_lathe(bm, (cx, cy, cz + 0.044), [
        (0.0, 0.017), (0.055, 0.017), (0.115, 0.016), (0.132, 0.014), (0.128, 0.008), (0.124, 0.0),
    ], mat_idx=13, sides=24)
    # 3 organic melted wax drips running down candle body
    for da, dl in ((0.4, 0.042), (2.2, 0.058), (4.5, 0.032)):
        add_tube(bm, [
            (cx + math.cos(da) * 0.016, cy + math.sin(da) * 0.016, cz + 0.172),
            (cx + math.cos(da) * 0.0175, cy + math.sin(da) * 0.0175, cz + 0.172 - dl * 0.6),
            (cx + math.cos(da) * 0.018, cy + math.sin(da) * 0.018, cz + 0.172 - dl),
        ], [0.0028, 0.0032, 0.0038], mat_idx=13, sides=8)
    # Glowing teardrop flame!
    add_lathe(bm, (cx, cy, cz + 0.174), [
        (0.0, 0.0), (0.006, 0.0065), (0.015, 0.0072), (0.028, 0.0035), (0.036, 0.0),
    ], mat_idx=14, sides=16)

    # 8) Arrange 3 Lived-In Miners' Mess Place Settings cleanly across the 1.76 x 0.88 m table (ZERO prop overlap!)
    # Seat 1 (South-Left): Dinner Plate + Stew Bowl + Tankard placed cleanly left of plate (0 cutting board overlap!)
    add_dinner_plate(-0.46, -0.24, 0.0, seat_yaw=0.0)
    add_stew_bowl(-0.46, -0.24, 0.009, spoon_ang=0.55, filled=True)
    add_tankard(-0.66, -0.18, 0.0, handle_yaw=-2.4)

    # Seat 2 (North-Center): Dinner Plate + Stew Bowl + Tankard
    add_dinner_plate(-0.08, +0.25, 0.0, seat_yaw=math.pi)
    add_stew_bowl(-0.08, +0.25, 0.009, spoon_ang=-2.3, filled=True)
    add_tankard(+0.13, +0.25, 0.0, handle_yaw=2.4)

    # Seat 3 (South-Right): Dinner Plate + Stew Bowl + Tankard placed cleanly clear above napkin!
    add_dinner_plate(+0.38, -0.24, 0.0, seat_yaw=0.1)
    add_stew_bowl(+0.38, -0.24, 0.009, spoon_ang=0.85, filled=True)
    add_tankard(+0.58, -0.08, 0.0, handle_yaw=-0.8)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SM_SM_MinerDiningSpread_V3")
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new("SM_SM_MinerDiningSpread_V3", me)
    bpy.context.collection.objects.link(obj)
    for m in mats:
        obj.data.materials.append(m)
    box_uv_unassigned(obj, scale_m=0.60, skip_mat_indices=(5,))

    render_studio_shot([obj], REV_DIR / "QA_V33_MinerDiningSpread.png", cam_mult=(-1.10, -1.05, 0.72), lens=48.0)
    save_identity_asset("SM_SM_MinerDiningSpread_V3", [obj])


# =============================================================================
# 2. AAA 2F MINERS' BUNK BEDS WITH SCULPTED BEDDING & WOVEN FABRIC PBR (`SM_SM_MinerBunkBed_V3_*`)
# =============================================================================
def build_bunk_bed_v3(variant: str, blnk_col_a, blnk_col_b, blnk_stripe, seed: int, render_qa: bool = False):
    clear_scene()
    rng = random.Random(seed)

    m_dark_w  = make_photo_pbr("M_Bunk_DarkTimber", SW_TEX / "T_SW_V32_Timber_BC.png", SW_TEX / "T_SW_V32_Timber_ORM.png", SW_TEX / "T_SW_V32_Timber_Crisp_N.png", scale=1.0, box_proj=True, tint=(0.38, 0.29, 0.21, 1.0), rough_bias=0.06, normal_str=1.20)
    m_oak     = make_photo_pbr("M_Bunk_OiledOak", SW_TEX / "T_SW_FineHardwood_BC.png", SW_TEX / "T_SW_FineHardwood_ORM.png", SW_TEX / "T_SW_FineHardwood_N.png", scale=1.1, box_proj=True, tint=(0.68, 0.52, 0.36, 1.0), rough_bias=0.0, normal_str=1.05)
    m_sawn    = make_photo_pbr("M_Bunk_SawnSlats", SW_TEX / "T_SW_WorkshopTimber_BC.png", SW_TEX / "T_SW_WorkshopTimber_ORM.png", SW_TEX / "T_SW_WorkshopTimber_N.png", scale=1.2, box_proj=True, tint=(0.64, 0.50, 0.36, 1.0), rough_bias=0.08)
    m_iron    = make_photo_pbr("M_Bunk_ForgeIron", SW_TEX / "T_SW_ForgeIron_BC.png", SW_TEX / "T_SW_ForgeIron_ORM.png", SW_TEX / "T_SW_ForgeIron_N.png", scale=2.2, box_proj=True, tint=(0.34, 0.32, 0.30, 1.0), rough_bias=-0.04, metal_scale=0.95)
    m_matt    = make_woven_fabric_pbr(f"M_Bunk_TickingMattress_{variant}", (0.66, 0.60, 0.49, 1.0), (0.56, 0.50, 0.40, 1.0),
                                      stripe_col=(0.24, 0.28, 0.34, 1.0), weave_scale=180.0, stripe_axis="V", stripe_mode="ticking", roughness=0.92, sheen=0.45, bump_str=0.34, ao_darken=0.62)
    m_pillow  = make_woven_fabric_pbr(f"M_Bunk_LinenPillow_{variant}", (0.76, 0.70, 0.59, 1.0), (0.65, 0.59, 0.48, 1.0),
                                      stripe_col=None, weave_scale=195.0, stripe_mode="none", roughness=0.88, sheen=0.52, bump_str=0.28, ao_darken=0.56)
    m_sheet   = make_woven_fabric_pbr(f"M_Bunk_FoldedSheet_{variant}", (0.72, 0.66, 0.55, 1.0), (0.62, 0.56, 0.46, 1.0),
                                      stripe_col=None, weave_scale=210.0, stripe_mode="none", roughness=0.90, sheen=0.48, bump_str=0.26, ao_darken=0.52)
    m_blanket = make_woven_fabric_pbr(f"M_Bunk_WoolBlanket_{variant}", blnk_col_a, blnk_col_b,
                                      stripe_col=blnk_stripe, weave_scale=88.0, stripe_axis="U", stripe_mode="border", roughness=0.95, sheen=0.42, bump_str=0.58, ao_darken=0.72)
    # 0=DarkTimber, 1=OiledOak, 2=SawnSlats, 3=ForgeIron, 4=TickingMattress, 5=LinenPillow, 6=FoldedSheet, 7=WoolBlanket
    mats = [m_dark_w, m_oak, m_sawn, m_iron, m_matt, m_pillow, m_sheet, m_blanket]

    bm = bmesh.new()
    lx, ly = 1.02, 0.47

    # 1) Handcrafted Heavy Mortised Timber Bunk Frame + Headboard Tongue-and-Groove Slats + Forged Iron L-Brackets & Bolts!
    for sx in (-lx, lx):
        for sy in (-ly, ly):
            add_box(bm, (sx, sy, 0.96), (0.105, 0.105, 1.92), mat_idx=0, bevel=0.005)
            # Decorative turned finial cap atop each corner post
            add_box(bm, (sx, sy, 1.935), (0.126, 0.126, 0.036), mat_idx=1, bevel=0.005)
            add_box(bm, (sx, sy, 1.962), (0.092, 0.092, 0.024), mat_idx=0, bevel=0.007)
            for bz in (0.44, 1.38):
                # Heavy forged iron corner binding collar + hex bolts
                add_box(bm, (sx, sy, bz), (0.118, 0.118, 0.088), mat_idx=3, bevel=0.002)
                for bdz in (-0.022, 0.022):
                    add_box(bm, (sx + math.copysign(0.062, sx), sy, bz + bdz), (0.008, 0.016, 0.016), mat_idx=3, bevel=0.001)
                    add_box(bm, (sx, sy + math.copysign(0.062, sy), bz + bdz), (0.016, 0.008, 0.016), mat_idx=3, bevel=0.001)

    for bi, bz in enumerate((0.44, 1.38)):
        # Side rails & footboard/headboard frame rails + vertical plank infill slats!
        for sy in (-ly, ly):
            add_box(bm, (0.0, sy, bz), (1.94, 0.052, 0.142), mat_idx=1, bevel=0.004)
        for sx in (-lx, lx):
            add_box(bm, (sx, 0.0, bz + 0.02), (0.052, 0.84, 0.09), mat_idx=1, bevel=0.004)
            add_box(bm, (sx, 0.0, bz + 0.34), (0.058, 0.86, 0.068), mat_idx=0, bevel=0.005)
            for hs in range(-3, 4):
                add_box(bm, (sx, hs * 0.112, bz + 0.18), (0.030, 0.092, 0.28), mat_idx=1, bevel=0.003)
        # Sawn bed slats supporting mattress
        for sl in range(-8, 9):
            add_box(bm, (sl * 0.11, 0.0, bz - 0.025), (0.088, 0.85, 0.026), mat_idx=2, bevel=0.002)

        # ---------------------------------------------------------------------
        # A) HIGH-SUBDIV SCULPTED DIAMOND-TUFTED QUILTED MATTRESS (48 x 26 grid!)
        # ---------------------------------------------------------------------
        nu_m, nv_m = 48, 26
        mt, mb = [], []
        z_m_base = bz + 0.005
        m_thick = 0.145
        for i in range(nu_m):
            u = -1.0 + 2.0 * i / (nu_m - 1)
            rt_row, rb_row = [], []
            for j in range(nv_m):
                v = -1.0 + 2.0 * j / (nv_m - 1)
                px = u * 0.945
                py = v * 0.420
                # Soft rounded mattress bullnose edges + double-piped perimeter welt ridge!
                ex = max(0.0, (abs(u) - 0.86) / 0.14)
                ey = max(0.0, (abs(v) - 0.82) / 0.18)
                edge_r = min(1.0, math.hypot(ex, ey))
                bullnose = math.sqrt(max(0.0, 1.0 - edge_r * edge_r * 0.92))
                welt = 0.007 * math.exp(-((edge_r - 0.55) * 6.0) ** 2)
                # Diamond quilted tufting dimples (authentic stuffed straw/cotton ticking mattress!)
                tuft = 0.011 * (math.cos(u * math.pi * 6.0) * math.cos(v * math.pi * 3.0))
                # Gentle sleeper weight depression in middle
                sag = -0.016 * math.exp(-((u - 0.04) * 2.1) ** 2 - (v * 2.0) ** 2)
                micro = 0.003 * math.sin(u * 13.0 + bi * 2.1 + seed) * math.cos(v * 9.0)
                zt = z_m_base + m_thick * (0.36 + 0.64 * bullnose) + welt + tuft * bullnose + sag + micro
                zb = z_m_base + m_thick * 0.16 * (1.0 - bullnose)
                rt_row.append((px, py, zt))
                rb_row.append((px, py, zb))
            mt.append(rt_row); mb.append(rb_row)
        add_sculpted_closed_cloth_shell(bm, mt, mb, mat_idx=4, uv_scale=(1.0, 1.0))

        # ---------------------------------------------------------------------
        # B) HIGH-SUBDIV SCULPTED SLUMPED FEATHER PILLOWS (36 x 28 grid, main + casual bolster!)
        # ---------------------------------------------------------------------
        def add_sculpted_pillow(pcx, pcy, pcz, rx_p, ry_p, thick_p, yaw_p, p_seed):
            nu_p, nv_p = 36, 28
            pt, pb = [], []
            ca, sa = math.cos(yaw_p), math.sin(yaw_p)
            for i in range(nu_p):
                u = -1.0 + 2.0 * i / (nu_p - 1)
                rt_row, rb_row = [], []
                for j in range(nv_p):
                    v = -1.0 + 2.0 * j / (nv_p - 1)
                    # Flanged pillowcase seam skirt around outer 10% + plump domed body + head-rest crease + pinched corner ears!
                    r_sq = max(abs(u), abs(v))
                    flange = 1.0 if r_sq < 0.88 else max(0.0, (1.0 - r_sq) / 0.12)
                    dome = max(0.0, (1.0 - (u * 0.92) ** 2) * (1.0 - (v * 0.92) ** 2)) ** 0.62
                    # Natural soft head indentation & diagonal fabric creases radiating from center!
                    head_dent = -0.26 * math.exp(-((u + 0.04) * 2.3) ** 2 - ((v - 0.03) * 2.1) ** 2)
                    ang = math.atan2(v, u)
                    crease = 0.055 * math.sin(ang * 5.0 + p_seed) * (1.0 - dome) * dome * 3.5
                    # Soft upward pinch on pillow corner ears
                    corner = 0.014 * ((abs(u) * abs(v)) ** 3.2)
                    lx_v = u * rx_p * (1.0 + 0.06 * (abs(u) * abs(v)) ** 2)
                    ly_v = v * ry_p * (1.0 + 0.06 * (abs(u) * abs(v)) ** 2)
                    wx = pcx + lx_v * ca - ly_v * sa
                    wy = pcy + lx_v * sa + ly_v * ca
                    # Slight headboard tilt so pillow leans naturally against the oak headboard!
                    tilt_z = -0.022 * u
                    zt = pcz + thick_p * (0.14 + 0.86 * (dome + head_dent + crease) * (0.25 + 0.75 * flange)) + tilt_z + corner
                    zb = pcz + 0.004 + tilt_z * 0.4 + thick_p * 0.12 * (1.0 - dome)
                    rt_row.append((wx, wy, zt))
                    rb_row.append((wx, wy, zb))
                pt.append(rt_row); pb.append(rb_row)
            add_sculpted_closed_cloth_shell(bm, pt, pb, mat_idx=5, uv_scale=(1.0, 1.0))

        # Main plump pillow + slightly offset rested look per bunk
        py_off = rng.uniform(-0.04, 0.04)
        add_sculpted_pillow(-0.71, py_off, z_m_base + m_thick - 0.008, rx_p=0.195, ry_p=0.315, thick_p=0.125,
                            yaw_p=rng.uniform(-0.09, 0.09), p_seed=seed + bi * 17)

        # ---------------------------------------------------------------------
        # C) LINEN SHEET TURNOVER CUFF peeking cleanly above blanket top fold!
        # ---------------------------------------------------------------------
        x_blnk_start = -0.34 + (0.06 if bi == 1 else 0.0) + rng.uniform(-0.03, 0.03)
        nu_s, nv_s = 16, 28
        st, sb = [], []
        for i in range(nu_s):
            tu = i / (nu_s - 1)
            px = (x_blnk_start - 0.13) + 0.19 * tu
            rt_row, rb_row = [], []
            for j in range(nv_s):
                tv = j / (nv_s - 1)
                py = -0.425 + 0.850 * tv
                cuff_arch = 0.014 * math.sin(tu * math.pi)
                wrinkle = 0.006 * math.sin(tv * 14.0 + bi * 2.0 + seed) + 0.004 * math.cos(tv * 25.0 + tu * 6.0)
                edge_drop = -0.025 * (max(0.0, abs(2.0 * tv - 1.0) - 0.84) / 0.16) ** 2
                zt = z_m_base + m_thick + 0.008 + cuff_arch + wrinkle + edge_drop
                rt_row.append((px, py, zt))
                rb_row.append((px, py, zt - 0.008))
            st.append(rt_row); sb.append(rb_row)
        add_sculpted_closed_cloth_shell(bm, st, sb, mat_idx=6, uv_scale=(1.0, 1.0))

        # ---------------------------------------------------------------------
        # D) HIGH-SUBDIV SCULPTED DRAPED WOOL BLANKET (56 x 44 grid!)
        #    100% ZERO mattress poke-through & 100% ZERO side-rail clipping:
        #    - Top rides cleanly +2.6..+4.2 cm above mattress crown
        #    - Curves smoothly UP & OVER the front wooden side rail (Y=+0.496, top Z=bz+0.071)
        #      and drapes down cleanly OUTSIDE the rail at Y=+0.508..+0.538 m in soft vertical pleats!
        # ---------------------------------------------------------------------
        nu_b, nv_b = 56, 44
        bt, bb = [], []
        x_end = 0.955
        phase = seed * 0.37 + bi * 2.7
        for i in range(nu_b):
            tu = i / (nu_b - 1)
            px = x_blnk_start + (x_end - x_blnk_start) * tu
            rt_row, rb_row = [], []
            top_pull = 0.042 * math.sin(tu * math.pi) * (1.0 if bi == 0 else -1.0)
            for j in range(nv_b):
                tv = j / (nv_b - 1)
                # tv in [0.00..0.68]: mattress top (Y in [-0.432..+0.440])
                # tv in [0.68..0.78]: smooth arch rounding OVER the front oak side rail (Y: +0.440 -> +0.512)!
                # tv in [0.78..1.00]: hanging vertical pleated drape strictly OUTSIDE side rail (Y >= +0.512)!
                rumple = (
                    0.013 * math.sin(tu * 8.5 + tv * 5.0 + phase)
                    + 0.008 * math.cos(tu * 17.0 - tv * 9.5 + phase * 1.4)
                    + 0.004 * math.sin(tu * 29.0 + tv * 14.0)
                ) * math.sin(tu * math.pi * 0.92 + 0.12)
                hem_roll = 0.015 * math.exp(-((tu - 0.04) * 14.0) ** 2)
                if tv <= 0.68:
                    sv = tv / 0.68
                    py = -0.430 + 0.872 * sv
                    # Smooth crown hugging mattress with STRICT positive clearance above tuft peaks!
                    edge_curve = -0.012 * ((2.0 * sv - 1.0) ** 4)
                    foot_tuck = -0.018 * (max(0.0, (tu - 0.90) / 0.10) ** 2)
                    pz = z_m_base + m_thick + 0.028 + edge_curve + foot_tuck + max(-0.008, rumple) + hem_roll
                    n_off = Vector((0.0, 0.0, -0.012))
                elif tv <= 0.78:
                    # Smooth arched bend clearing front rail outer edge (Y=+0.496, top=bz+0.071) cleanly!
                    ra = (tv - 0.68) / 0.10  # 0 -> 1
                    ang = ra * (math.pi * 0.5)
                    py = 0.442 + 0.074 * math.sin(ang)  # reaches Y=+0.516 (> 0.496 rail face by 2.0 cm!)
                    z_start = z_m_base + m_thick + 0.016 + max(-0.006, rumple * 0.6)
                    z_lip   = bz + 0.088
                    pz = z_lip + (z_start - z_lip) * math.cos(ang)
                    n_off = Vector((0.0, -0.011 * math.sin(ang), -0.011 * math.cos(ang)))
                else:
                    dr = (tv - 0.78) / 0.22  # 0 at outside of rail top -> 1 at bottom pleated hem!
                    pleat = (
                        0.018 * math.sin(tu * 14.0 + phase)
                        + 0.009 * math.cos(tu * 26.0 - phase * 0.8)
                    ) * (dr ** 1.1)
                    # Clear the ladder uprights cleanly on lower bunk (px > 0.40) and upper bunk!
                    ladder_clear = 0.25 if px > 0.36 else 1.0
                    drop_len = (0.21 + 0.045 * math.sin(tu * 6.0 + phase)) * ladder_clear
                    # Stay strictly outside rail outer face (Y >= +0.506 even on inward pleat troughs!)
                    py = 0.516 + 0.014 * math.sin(dr * math.pi * 0.65) + max(-0.008, pleat)
                    pz = (bz + 0.088) - (dr ** 1.10) * drop_len + 0.006 * math.sin(tu * 11.0 + phase)
                    n_off = Vector((0.0, -0.012, 0.0))
                p_top = Vector((px + top_pull * (1.0 - tu) * 0.35, py, pz))
                rt_row.append(p_top)
                rb_row.append(p_top + n_off)
            bt.append(rt_row); bb.append(rb_row)
        add_sculpted_closed_cloth_shell(bm, bt, bb, mat_idx=7, uv_scale=(1.0, 1.0))

    # 2) Upper Bunk Safety Guard Rail anchored squarely from Headboard Post (-1.00) to Vertical End Stanchion (+0.45)!
    add_box(bm, (-0.275, ly, 1.68), (1.46, 0.044, 0.082), mat_idx=1, bevel=0.004)
    add_box(bm, (-0.275, ly, 1.56), (1.46, 0.036, 0.042), mat_idx=0, bevel=0.003)
    # Vertical oak guard-rail end stanchion seated squarely onto the upper side rail at X=+0.45 (ZERO floating rail end!)
    add_box(bm, (0.45, ly, 1.56), (0.056, 0.056, 0.34), mat_idx=0, bevel=0.004)
    for ldx in (0.48, 0.86):
        add_box(bm, (ldx, ly + 0.082, 0.90), (0.048, 0.056, 1.76), mat_idx=1, bevel=0.005)
        add_box(bm, (ldx, ly + 0.042, 1.44), (0.038, 0.095, 0.028), mat_idx=3, bevel=0.002)
    for rz in (0.34, 0.68, 1.02, 1.36):
        add_tube(bm, [(0.48, ly + 0.082, rz), (0.86, ly + 0.082, rz)], 0.021, mat_idx=1, sides=14)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    asset_name = f"SM_SM_MinerBunkBed_V3_{variant}"
    me = bpy.data.meshes.new(asset_name)
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new(asset_name, me)
    bpy.context.collection.objects.link(obj)
    for m in mats:
        obj.data.materials.append(m)
    box_uv_unassigned(obj, scale_m=0.85, skip_mat_indices=(4, 5, 6, 7))

    if render_qa:
        render_studio_shot([obj], REV_DIR / f"QA_V33_MinerBunkBed_{variant}.png", cam_mult=(-1.25, +1.35, 0.55), lens=44.0)
    save_identity_asset(asset_name, [obj])


def main():
    build_dining_spread_v3()
    # 3 Distinct Rich Frontier Wool Blanket Colorways (calibrated deep earthy wool under AgX!)
    build_bunk_bed_v3(
        "Burgundy",
        blnk_col_a=(0.24, 0.036, 0.030, 1.0),
        blnk_col_b=(0.12, 0.016, 0.014, 1.0),
        blnk_stripe=(0.74, 0.62, 0.42, 1.0),
        seed=801, render_qa=True,
    )
    build_bunk_bed_v3(
        "Olive",
        blnk_col_a=(0.12, 0.17, 0.075, 1.0),
        blnk_col_b=(0.06, 0.095, 0.038, 1.0),
        blnk_stripe=(0.68, 0.50, 0.18, 1.0),
        seed=802, render_qa=False,
    )
    build_bunk_bed_v3(
        "Indigo",
        blnk_col_a=(0.07, 0.105, 0.18, 1.0),
        blnk_col_b=(0.035, 0.055, 0.10, 1.0),
        blnk_stripe=(0.62, 0.30, 0.14, 1.0),
        seed=803, render_qa=False,
    )
    print("[AAA-INTERIOR-ALL-DONE] Dining spread + 3 sculpted woven bunk bed variants built!", flush=True)


if __name__ == "__main__":
    main()
