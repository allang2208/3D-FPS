"""Master Builder & RTX Cycles Studio Renderer for Priestess Guard High-Poly Sculpt V3
('秘陵祭卫重铠', PriestessGuardSet20261222 — HighPoly V3 Master).

Executes inside Blender 5.1 headless:
  1. Builds all 5 independently sculpted SubD/Bevel/Solidify/3D-Chainmail/Organic-Feather high-poly components
     strictly fitted to SK_Jason_Base (01_Helmet_HP .. 05_Boots_HP).
  2. Generates crisp 2K V3-faithful restrained antique-gold Gothic corner tracery mask for the tailored A-line surcoat.
  3. Builds photorealistic Cycles shaders with real AO crevice darkening + Geometry.Pointiness edge-wear + Bevel
     micro-highlights + physical refractive sea-green Convergence crystal glass over luminous turquoise core!
  4. Saves editable High-Poly Master: F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/HighPolyV3/PriestessGuard_V3_HighPoly_Master.blend
  5. Renders 9 photorealistic RTX OptiX Cycles frames & composes 3 review sheets mirroring V3 Concept Art & Turnaround!
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from hp_core import ART_REV, FAB_ROOT, HP_OUT, HP_REV, ensure_collection, load_jason_anatomy
from hp_part1_helmet import build_helmet_hp
from hp_part2_cuirass_and_arms import build_cuirass_hp
from hp_part3_legs_gauntlets_boots import build_boots_hp, build_gauntlets_hp, build_legs_hp


def bake_v3_surcoat_corner_filigree_png(out_path: Path, size: int = 2048):
    """Generate crisp restrained tarnished antique-gold Gothic corner tracery + thin edge border
    matching Turnaround_V3.jpg 1:1 (NO thick wavy yellow stripes up the slit!)."""
    # UV space: u in [0..1] (0=front slit, 1=rear slit), v in [0..1] (0=waist, 1=bottom hem)
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    # In Blender Image UV: image row 0 is bottom (v=0), row H-1 is top (v=1). We'll flip vertically when saving!
    UU, VV = np.meshgrid(u, v)

    d_hem = 1.0 - VV
    d_front = UU
    d_rear = 1.0 - UU
    d_side = np.minimum(d_front, d_rear)
    d_edge = np.minimum(d_hem, d_side)

    def band(d, center, half_w):
        return np.clip(1.0 - np.abs(d - center) / half_w, 0.0, 1.0) ** 1.5

    # 1. Restrained thin double gold piping strictly hugging bottom hem & lower front/rear corner trim!
    rail_outer = band(d_edge, 0.014, 0.0038) * np.clip((VV - 0.12) / 0.10, 0.0, 1.0)
    rail_inner = band(d_hem, 0.032, 0.0028) * (UU > 0.018) * (UU < 0.982)

    # 2. Intricate Cathedral Gothic Pointed-Arch Spire & Briar-Scroll Corner Embroidery (matched 1:1 to Concept_V3 & Turnaround_V3!)
    corner_mask = np.zeros_like(UU)
    for cx_u in (0.018, 0.982):
        dx = np.abs(UU - cx_u)
        dy = d_hem - 0.018
        in_box = (dx > 0.0) & (dx < 0.26) & (dy > 0.0) & (dy < 0.34)
        # Diagonal distance along corner bisector + perpendicular offset for ornate Gothic pointed-lancet finial!
        s_diag = (dx / 0.18 + dy / 0.24) * 0.5
        t_perp = np.abs(dx / 0.18 - dy / 0.24)
        # Pointed Gothic ogive arch curving into corner vertex
        ogive_outer = band(t_perp, 0.62 * (np.clip(1.0 - s_diag, 0.0, 1.0) ** 1.35), 0.026) * ((s_diag > 0.06) & (s_diag < 0.96))
        ogive_inner = band(t_perp, 0.34 * (np.clip(1.0 - s_diag, 0.0, 1.0) ** 1.45), 0.022) * ((s_diag > 0.12) & (s_diag < 0.84))
        # Central Gothic lance-spine & diamond quatrefoil bud
        spine_c = band(t_perp, 0.0, 0.016) * ((s_diag > 0.05) & (s_diag < 0.88))
        r_quat = np.sqrt((dx / 0.10 - 0.42) ** 2 + (dy / 0.14 - 0.42) ** 2)
        ang_q = np.arctan2(dy / 0.14 - 0.42, dx / 0.10 - 0.42)
        quat = band(r_quat, 0.24 + 0.09 * np.cos(4.0 * ang_q), 0.028)
        # Sweeping organic vine curl rising vertically along front/rear border & horizontally along hem
        vine_v = band(dx, 0.036 + 0.018 * np.sin(dy * 42.0), 0.0055) * ((dy > 0.02) & (dy < 0.30))
        vine_h = band(dy, 0.036 + 0.016 * np.sin(dx * 48.0), 0.0055) * ((dx > 0.02) & (dx < 0.23))
        m = np.maximum.reduce([
            ogive_outer.astype(np.float32),
            ogive_inner.astype(np.float32) * 0.88,
            spine_c.astype(np.float32) * 0.92,
            quat.astype(np.float32) * 0.95,
            vine_v.astype(np.float32) * 0.82,
            vine_h.astype(np.float32) * 0.82,
        ])
        corner_mask = np.maximum(corner_mask, np.where(in_box, m, 0.0))

    emb = np.clip(np.maximum.reduce([rail_outer, rail_inner * 0.82, corner_mask]), 0.0, 1.0)
    # Save via native Blender Image API (zero PIL dependency inside Blender! Row 0 = bottom = v=0 in Blender Image pixels!)
    img = bpy.data.images.new("PG_HP_V3_SurcoatFiligree", width=size, height=size, alpha=False)
    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, 0] = emb
    rgba[:, :, 1] = emb
    rgba[:, :, 2] = emb
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    return out_path


def build_cycles_hp_materials(filigree_png: Path):
    """Build museum-grade Cycles RTX PBR materials with REAL AO crevice grime + Geometry.Pointiness edge wear + Bevel highlights!"""

    def new_mat(name):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        out.location = (800, 0)
        bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bs.location = (450, 0)
        nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])
        return m, nt, bs, out

    def add_ao_and_edge(nt, ao_dist=0.045, edge_lo=0.502, edge_hi=0.558):
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 8
        ao.inputs["Distance"].default_value = ao_dist
        ao.location = (-600, 320)

        geo = nt.nodes.new("ShaderNodeNewGeometry")
        geo.location = (-820, 60)
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.location = (-560, 60)
        ramp.color_ramp.elements[0].position = edge_lo
        ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
        ramp.color_ramp.elements[1].position = edge_hi
        ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
        nt.links.new(geo.outputs["Pointiness"], ramp.inputs["Fac"])
        return ao, ramp

    def mix_rgb(nt, fac_out, col_a, col_b, loc=(0, 0)):
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.location = loc
        mx.inputs["A"].default_value = col_a
        mx.inputs["B"].default_value = col_b
        nt.links.new(fac_out, mx.inputs["Factor"])
        return mx

    # 1. HP_BlackenedSteel: Authentic battle-forged oil-blackened hammered Gothic iron (deep gunmetal patina + forged hammer dimples + burnished edge wear!)
    m, nt, bs, _ = new_mat("HP_BlackenedSteel")
    ao, edge_r = add_ao_and_edge(nt, ao_dist=0.060, edge_lo=0.503, edge_hi=0.548)
    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-950, -280)
    n_macro = nt.nodes.new("ShaderNodeTexNoise"); n_macro.location = (-700, -180)
    n_macro.inputs["Scale"].default_value = 14.0; n_macro.inputs["Detail"].default_value = 10.0; n_macro.inputs["Roughness"].default_value = 0.68
    nt.links.new(tc.outputs["Object"], n_macro.inputs["Vector"])
    n_hammer = nt.nodes.new("ShaderNodeTexVoronoi"); n_hammer.location = (-700, -400)
    n_hammer.inputs["Scale"].default_value = 52.0
    nt.links.new(tc.outputs["Object"], n_hammer.inputs["Vector"])
    # Directional forged micro-scratches (stretched object noise!)
    mp_sc = nt.nodes.new("ShaderNodeMapping"); mp_sc.inputs["Scale"].default_value = (1.0, 1.0, 9.0); mp_sc.location = (-860, -600)
    nt.links.new(tc.outputs["Object"], mp_sc.inputs["Vector"])
    n_micro = nt.nodes.new("ShaderNodeTexNoise"); n_micro.location = (-660, -600)
    n_micro.inputs["Scale"].default_value = 48.0; n_micro.inputs["Detail"].default_value = 8.0; n_micro.inputs["Roughness"].default_value = 0.72
    nt.links.new(mp_sc.outputs["Vector"], n_micro.inputs["Vector"])

    # Color: Rich oil-quenched blackened iron (dark charcoal-slate gunmetal -> soot grime in plate crevices -> sharp worn steel ridges!)
    c_body = mix_rgb(nt, n_macro.outputs["Fac"], (0.016, 0.018, 0.020, 1), (0.052, 0.055, 0.060, 1), (-300, 140))
    c_ao = nt.nodes.new("ShaderNodeMix"); c_ao.data_type = "RGBA"; c_ao.location = (-60, 220)
    c_ao.inputs["A"].default_value = (0.005, 0.006, 0.007, 1)
    nt.links.new(ao.outputs["AO"], c_ao.inputs["Factor"])
    nt.links.new(c_body.outputs["Result"], c_ao.inputs["B"])
    c_edge = nt.nodes.new("ShaderNodeMix"); c_edge.data_type = "RGBA"; c_edge.location = (180, 180)
    c_edge.inputs["B"].default_value = (0.28, 0.295, 0.315, 1)
    nt.links.new(edge_r.outputs["Color"], c_edge.inputs["Factor"])
    nt.links.new(c_ao.outputs["Result"], c_edge.inputs["A"])
    nt.links.new(c_edge.outputs["Result"], bs.inputs["Base Color"])

    # Roughness & Metallic: Oxidized dusty crevices (Met 0.35, Rough 0.84) -> mottled forged iron body (Rough 0.36..0.58) -> crisp burnished ridges (Rough 0.22)!
    r_base = nt.nodes.new("ShaderNodeMapRange"); r_base.location = (-280, -140)
    r_base.inputs["To Min"].default_value = 0.34; r_base.inputs["To Max"].default_value = 0.58
    nt.links.new(n_macro.outputs["Fac"], r_base.inputs["Value"])
    r_ao = nt.nodes.new("ShaderNodeMix"); r_ao.data_type = "FLOAT"; r_ao.location = (-40, -140)
    r_ao.inputs["A"].default_value = 0.84
    nt.links.new(ao.outputs["AO"], r_ao.inputs["Factor"])
    nt.links.new(r_base.outputs["Result"], r_ao.inputs["B"])
    r_ed = nt.nodes.new("ShaderNodeMix"); r_ed.data_type = "FLOAT"; r_ed.location = (180, -140)
    r_ed.inputs["B"].default_value = 0.22
    nt.links.new(edge_r.outputs["Color"], r_ed.inputs["Factor"])
    nt.links.new(r_ao.outputs["Result"], r_ed.inputs["A"])
    nt.links.new(r_ed.outputs["Result"], bs.inputs["Roughness"])

    met_ao = nt.nodes.new("ShaderNodeMix"); met_ao.data_type = "FLOAT"; met_ao.inputs["A"].default_value = 0.35; met_ao.inputs["B"].default_value = 0.90; met_ao.location = (180, -20)
    nt.links.new(ao.outputs["AO"], met_ao.inputs["Factor"])
    nt.links.new(met_ao.outputs["Result"], bs.inputs["Metallic"])

    # Tangible hand-forged hammer pitting + directional scratches + Cycles Bevel shader node!
    bev = nt.nodes.new("ShaderNodeBevel"); bev.samples = 4; bev.inputs["Radius"].default_value = 0.0020; bev.location = (-60, -480)
    bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.22; bmp.inputs["Distance"].default_value = 0.0018; bmp.location = (180, -420)
    h_mix = nt.nodes.new("ShaderNodeMath"); h_mix.operation = "MULTIPLY_ADD"; h_mix.inputs[1].default_value = 0.62; h_mix.location = (-280, -460)
    nt.links.new(n_hammer.outputs["Distance"], h_mix.inputs[0])
    nt.links.new(n_micro.outputs["Fac"], h_mix.inputs[2])
    nt.links.new(h_mix.outputs["Value"], bmp.inputs["Height"])
    nt.links.new(bev.outputs["Normal"], bmp.inputs["Normal"])
    nt.links.new(bmp.outputs["Normal"], bs.inputs["Normal"])

    # 2. HP_AntiqueBronze: Deep weathered dark cathedral bronze (oxidized dark patina in recesses, warm aged brass on worn rims — ZERO bright yellow plastic!)
    m, nt, bs, _ = new_mat("HP_AntiqueBronze")
    ao, edge_r = add_ao_and_edge(nt, ao_dist=0.036, edge_lo=0.504, edge_hi=0.555)
    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-900, -250)
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 32.0; nz.inputs["Detail"].default_value = 9.0; nz.location = (-660, -220)
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    cb = mix_rgb(nt, nz.outputs["Fac"], (0.075, 0.052, 0.026, 1), (0.165, 0.118, 0.056, 1), (-300, 120))
    c_ao = nt.nodes.new("ShaderNodeMix"); c_ao.data_type = "RGBA"; c_ao.location = (-60, 180)
    c_ao.inputs["A"].default_value = (0.018, 0.022, 0.016, 1)
    nt.links.new(ao.outputs["AO"], c_ao.inputs["Factor"]); nt.links.new(cb.outputs["Result"], c_ao.inputs["B"])
    c_ed = nt.nodes.new("ShaderNodeMix"); c_ed.data_type = "RGBA"; c_ed.location = (180, 160)
    c_ed.inputs["B"].default_value = (0.32, 0.24, 0.12, 1)
    nt.links.new(edge_r.outputs["Color"], c_ed.inputs["Factor"]); nt.links.new(c_ao.outputs["Result"], c_ed.inputs["A"])
    nt.links.new(c_ed.outputs["Result"], bs.inputs["Base Color"])
    bs.inputs["Metallic"].default_value = 0.90
    r_m = nt.nodes.new("ShaderNodeMix"); r_m.data_type = "FLOAT"; r_m.inputs["A"].default_value = 0.72; r_m.inputs["B"].default_value = 0.40; r_m.location = (140, -120)
    nt.links.new(ao.outputs["AO"], r_m.inputs["Factor"]); nt.links.new(r_m.outputs["Result"], bs.inputs["Roughness"])
    bev = nt.nodes.new("ShaderNodeBevel"); bev.samples = 4; bev.inputs["Radius"].default_value = 0.0014; bev.location = (0, -320)
    bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.16; bmp.inputs["Distance"].default_value = 0.0014; bmp.location = (220, -320)
    nt.links.new(nz.outputs["Fac"], bmp.inputs["Height"]); nt.links.new(bev.outputs["Normal"], bmp.inputs["Normal"]); nt.links.new(bmp.outputs["Normal"], bs.inputs["Normal"])

    # 3. HP_DarkMaille (Authentic blackened iron 3D interlocking rings — NOT bright silver!) & HP_MailleBacking & HP_ShadowCavity
    m, nt, bs, _ = new_mat("HP_DarkMaille")
    ao, _ = add_ao_and_edge(nt, ao_dist=0.020)
    c_ao = nt.nodes.new("ShaderNodeMix"); c_ao.data_type = "RGBA"; c_ao.inputs["A"].default_value = (0.008, 0.009, 0.011, 1); c_ao.inputs["B"].default_value = (0.095, 0.100, 0.110, 1)
    nt.links.new(ao.outputs["AO"], c_ao.inputs["Factor"]); nt.links.new(c_ao.outputs["Result"], bs.inputs["Base Color"])
    bs.inputs["Metallic"].default_value = 0.86; bs.inputs["Roughness"].default_value = 0.48

    m, nt, bs, _ = new_mat("HP_MailleBacking")
    bs.inputs["Base Color"].default_value = (0.012, 0.013, 0.015, 1); bs.inputs["Roughness"].default_value = 0.94

    m, nt, bs, _ = new_mat("HP_ShadowCavity")
    bs.inputs["Base Color"].default_value = (0.003, 0.003, 0.004, 1); bs.inputs["Roughness"].default_value = 0.98

    # 4. HP_DarkLeather: Rich dark oiled espresso-black full-grain leather (NO pale taupe!)
    m, nt, bs, _ = new_mat("HP_DarkLeather")
    ao, edge_r = add_ao_and_edge(nt, ao_dist=0.030, edge_lo=0.505, edge_hi=0.56)
    tc = nt.nodes.new("ShaderNodeTexCoord"); n_p = nt.nodes.new("ShaderNodeTexVoronoi"); n_p.inputs["Scale"].default_value = 220.0
    nt.links.new(tc.outputs["Object"], n_p.inputs["Vector"])
    c_ao = nt.nodes.new("ShaderNodeMix"); c_ao.data_type = "RGBA"; c_ao.inputs["A"].default_value = (0.008, 0.005, 0.004, 1); c_ao.inputs["B"].default_value = (0.024, 0.015, 0.010, 1)
    nt.links.new(ao.outputs["AO"], c_ao.inputs["Factor"])
    c_ed = nt.nodes.new("ShaderNodeMix"); c_ed.data_type = "RGBA"; c_ed.inputs["B"].default_value = (0.058, 0.038, 0.024, 1)
    nt.links.new(edge_r.outputs["Color"], c_ed.inputs["Factor"]); nt.links.new(c_ao.outputs["Result"], c_ed.inputs["A"])
    nt.links.new(c_ed.outputs["Result"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.62
    if "Specular IOR Level" in bs.inputs:
        bs.inputs["Specular IOR Level"].default_value = 0.25
    bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.16; bmp.inputs["Distance"].default_value = 0.0012
    nt.links.new(n_p.outputs["Distance"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], bs.inputs["Normal"])

    # 5. HP_ArmingCloth: Ribbed dark charcoal-slate quilted arming trousers & sleeves (Fab 4K Charcoal!)
    fab_char = next((FAB_ROOT / "Charcoal").glob("*_4K_BaseColor.jpg"))
    fab_nrm = next((FAB_ROOT / "Charcoal").glob("*_4K_Normal.jpg"))
    m, nt, bs, _ = new_mat("HP_ArmingCloth")
    ao, _ = add_ao_and_edge(nt, ao_dist=0.045)
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (3.5, 3.5, 3.5)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    img_bc = nt.nodes.new("ShaderNodeTexImage"); img_bc.image = bpy.data.images.load(str(fab_char))
    nt.links.new(mp.outputs["Vector"], img_bc.inputs["Vector"])
    # Vertical quilted arming ribbing wave
    wv = nt.nodes.new("ShaderNodeTexWave"); wv.wave_type = "BANDS"; wv.bands_direction = "X"; wv.inputs["Scale"].default_value = 18.0
    nt.links.new(tc.outputs["UV"], wv.inputs["Vector"])
    c_mul = nt.nodes.new("ShaderNodeMix"); c_mul.data_type = "RGBA"; c_mul.blend_type = "MULTIPLY"; c_mul.inputs["Factor"].default_value = 1.0
    c_mul.inputs["B"].default_value = (0.038, 0.042, 0.040, 1)
    nt.links.new(img_bc.outputs["Color"], c_mul.inputs["A"])
    c_ao = nt.nodes.new("ShaderNodeMix"); c_ao.data_type = "RGBA"; c_ao.inputs["A"].default_value = (0.008, 0.009, 0.010, 1)
    nt.links.new(ao.outputs["AO"], c_ao.inputs["Factor"]); nt.links.new(c_mul.outputs["Result"], c_ao.inputs["B"])
    nt.links.new(c_ao.outputs["Result"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.92
    if "Specular IOR Level" in bs.inputs:
        bs.inputs["Specular IOR Level"].default_value = 0.15
    bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.26; bmp.inputs["Distance"].default_value = 0.002
    nt.links.new(wv.outputs["Fac"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], bs.inputs["Normal"])

    # 6. HP_SurcoatWool: Heavy damp charcoal-slate wool + restrained tarnished antique-gold Gothic corner filigree!
    m, nt, bs, _ = new_mat("HP_SurcoatWool")
    ao, _ = add_ao_and_edge(nt, ao_dist=0.055)
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (3.2, 4.2, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    img_bc = nt.nodes.new("ShaderNodeTexImage"); img_bc.image = bpy.data.images.load(str(fab_char))
    nt.links.new(mp.outputs["Vector"], img_bc.inputs["Vector"])
    img_n = nt.nodes.new("ShaderNodeTexImage"); img_n.image = bpy.data.images.load(str(fab_nrm)); img_n.image.colorspace_settings.name = "Non-Color"
    nt.links.new(mp.outputs["Vector"], img_n.inputs["Vector"])
    img_fil = nt.nodes.new("ShaderNodeTexImage"); img_fil.image = bpy.data.images.load(str(filigree_png)); img_fil.image.colorspace_settings.name = "Non-Color"
    img_fil.extension = "CLIP"
    nt.links.new(tc.outputs["UV"], img_fil.inputs["Vector"])

    # Damp lower hem darkening + subtle earthy dust toward bottom hem (UV.y -> 1.0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])
    hem_w = nt.nodes.new("ShaderNodeMapRange"); hem_w.inputs["From Min"].default_value = 0.62; hem_w.inputs["From Max"].default_value = 0.98
    nt.links.new(sep.outputs["Y"], hem_w.inputs["Value"])

    c_dark = nt.nodes.new("ShaderNodeMix"); c_dark.data_type = "RGBA"; c_dark.blend_type = "MULTIPLY"; c_dark.inputs["Factor"].default_value = 1.0
    c_dark.inputs["B"].default_value = (0.032, 0.035, 0.040, 1)
    nt.links.new(img_bc.outputs["Color"], c_dark.inputs["A"])
    c_damp = nt.nodes.new("ShaderNodeMix"); c_damp.data_type = "RGBA"; c_damp.inputs["B"].default_value = (0.014, 0.012, 0.010, 1)
    nt.links.new(hem_w.outputs["Result"], c_damp.inputs["Factor"]); nt.links.new(c_dark.outputs["Result"], c_damp.inputs["A"])
    c_ao = nt.nodes.new("ShaderNodeMix"); c_ao.data_type = "RGBA"; c_ao.inputs["A"].default_value = (0.005, 0.006, 0.008, 1)
    nt.links.new(ao.outputs["AO"], c_ao.inputs["Factor"]); nt.links.new(c_damp.outputs["Result"], c_ao.inputs["B"])
    # Restrained aged antique-gold corner embroidery (exact Turnaround_V3.jpg moody tone!)
    c_emb = nt.nodes.new("ShaderNodeMix"); c_emb.data_type = "RGBA"; c_emb.inputs["B"].default_value = (0.22, 0.16, 0.078, 1)
    nt.links.new(img_fil.outputs["Color"], c_emb.inputs["Factor"]); nt.links.new(c_ao.outputs["Result"], c_emb.inputs["A"])
    nt.links.new(c_emb.outputs["Result"], bs.inputs["Base Color"])

    r_emb = nt.nodes.new("ShaderNodeMix"); r_emb.data_type = "FLOAT"; r_emb.inputs["A"].default_value = 0.92; r_emb.inputs["B"].default_value = 0.44
    nt.links.new(img_fil.outputs["Color"], r_emb.inputs["Factor"]); nt.links.new(r_emb.outputs["Result"], bs.inputs["Roughness"])
    if "Specular IOR Level" in bs.inputs:
        bs.inputs["Specular IOR Level"].default_value = 0.16
    m_emb = nt.nodes.new("ShaderNodeMix"); m_emb.data_type = "FLOAT"; m_emb.inputs["A"].default_value = 0.0; m_emb.inputs["B"].default_value = 0.55
    nt.links.new(img_fil.outputs["Color"], m_emb.inputs["Factor"]); nt.links.new(m_emb.outputs["Result"], bs.inputs["Metallic"])
    if "Sheen Weight" in bs.inputs:
        bs.inputs["Sheen Weight"].default_value = 0.35
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 0.65
    nt.links.new(img_n.outputs["Color"], nmap.inputs["Color"])
    bmp_e = nt.nodes.new("ShaderNodeBump"); bmp_e.inputs["Strength"].default_value = 0.22; bmp_e.inputs["Distance"].default_value = 0.0012
    nt.links.new(img_fil.outputs["Color"], bmp_e.inputs["Height"]); nt.links.new(nmap.outputs["Normal"], bmp_e.inputs["Normal"]); nt.links.new(bmp_e.outputs["Normal"], bs.inputs["Normal"])

    # 7. HP_GreyPlume: Weathered ash-grey feather crest with crisp angled fibrous barbs (charcoal roots -> ash-grey -> soft silver tips!)
    m, nt, bs, _ = new_mat("HP_GreyPlume")
    ao, _ = add_ao_and_edge(nt, ao_dist=0.040)
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])
    grad = nt.nodes.new("ShaderNodeValToRGB")
    grad.color_ramp.elements[0].position = 0.05; grad.color_ramp.elements[0].color = (0.032, 0.035, 0.038, 1)
    e_mid = grad.color_ramp.elements.new(0.45); e_mid.color = (0.145, 0.154, 0.165, 1)
    grad.color_ramp.elements[-1].position = 0.92; grad.color_ramp.elements[-1].color = (0.285, 0.298, 0.312, 1)
    nt.links.new(sep.outputs["Y"], grad.inputs["Fac"])
    wv_f = nt.nodes.new("ShaderNodeTexWave"); wv_f.wave_type = "BANDS"; wv_f.bands_direction = "DIAGONAL"
    wv_f.inputs["Scale"].default_value = 95.0; wv_f.inputs["Distortion"].default_value = 3.2; wv_f.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["UV"], wv_f.inputs["Vector"])
    c_barb = nt.nodes.new("ShaderNodeMix"); c_barb.data_type = "RGBA"; c_barb.inputs["A"].default_value = (0.022, 0.024, 0.028, 1)
    nt.links.new(wv_f.outputs["Fac"], c_barb.inputs["Factor"]); nt.links.new(grad.outputs["Color"], c_barb.inputs["B"])
    c_ao = nt.nodes.new("ShaderNodeMix"); c_ao.data_type = "RGBA"; c_ao.inputs["A"].default_value = (0.015, 0.016, 0.019, 1)
    nt.links.new(ao.outputs["AO"], c_ao.inputs["Factor"]); nt.links.new(c_barb.outputs["Result"], c_ao.inputs["B"])
    nt.links.new(c_ao.outputs["Result"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.78
    if "Specular IOR Level" in bs.inputs:
        bs.inputs["Specular IOR Level"].default_value = 0.18
    if "Sheen Weight" in bs.inputs:
        bs.inputs["Sheen Weight"].default_value = 0.42
    bmp_f = nt.nodes.new("ShaderNodeBump"); bmp_f.inputs["Strength"].default_value = 0.34; bmp_f.inputs["Distance"].default_value = 0.0014
    nt.links.new(wv_f.outputs["Fac"], bmp_f.inputs["Height"]); nt.links.new(bmp_f.outputs["Normal"], bs.inputs["Normal"])

    # 8. HP_PendulumGlass & HP_PendulumCoreGlow: Deep sea-emerald crystal glass + mystical slender internal cyan-teal core!
    m, nt, bs, _ = new_mat("HP_PendulumGlass")
    bs.inputs["Base Color"].default_value = (0.025, 0.25, 0.23, 1)
    bs.inputs["Roughness"].default_value = 0.06
    bs.inputs["IOR"].default_value = 1.56
    if "Transmission Weight" in bs.inputs:
        bs.inputs["Transmission Weight"].default_value = 0.90
    if "Coat Weight" in bs.inputs:
        bs.inputs["Coat Weight"].default_value = 0.60
    if "Emission Color" in bs.inputs:
        bs.inputs["Emission Color"].default_value = (0.02, 0.24, 0.22, 1)
        bs.inputs["Emission Strength"].default_value = 0.22

    m, nt, bs, _ = new_mat("HP_PendulumCoreGlow")
    bs.inputs["Base Color"].default_value = (0.20, 0.94, 0.88, 1)
    if "Emission Color" in bs.inputs:
        bs.inputs["Emission Color"].default_value = (0.18, 0.96, 0.88, 1)
        bs.inputs["Emission Strength"].default_value = 4.6


def setup_cycles_studio():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == backend]
            if devs:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = "GPU"
                print(f"CYCLES_GPU_ACTIVE={backend} ({devs[0].name})", flush=True)
                break
        except Exception:
            pass
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPTIX"
    except Exception:
        pass
    scene.cycles.max_bounces = 6
    scene.cycles.transmission_bounces = 6
    scene.cycles.glossy_bounces = 3
    scene.render.use_persistent_data = True
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.15

    # Moody dark-fantasy gallery cyclorama world (dramatic metallic bevel readability without flat white washout!)
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.62
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (0.07, 0.08, 0.095, 1)
    e1 = ramp.color_ramp.elements.new(0.48); e1.color = (0.24, 0.255, 0.28, 1)
    ramp.color_ramp.elements[-1].position = 1.0; ramp.color_ramp.elements[-1].color = (0.38, 0.40, 0.44, 1)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Dark matte slate-stone studio gallery floor (rich dark-fantasy contrast!)
    st_col = ensure_collection("99_Studio")
    bpy.ops.mesh.primitive_plane_add(size=14.0, location=(0.0, 0.0, 0.0))
    fl = bpy.context.active_object
    fl.name = "StudioFloor"
    for c in list(fl.users_collection):
        c.objects.unlink(fl)
    st_col.objects.link(fl)
    fm = bpy.data.materials.new("StudioFloorMat")
    fm.use_nodes = True
    bs = fm.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (0.20, 0.21, 0.23, 1)
    bs.inputs["Roughness"].default_value = 0.90
    fl.data.materials.append(fm)

    # High-Contrast Museum Dark-Fantasy Armor Rig (crisp directional warm key + restrained cool fill + razor rim highlights!)
    def add_area(name, loc, aim, energy, size, color):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        st_col.objects.link(lo)
        lo.location = Vector(loc)
        d = Vector(aim) - Vector(loc)
        lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        return lo

    add_area("KeyLight",   (-2.3, -2.6, 2.7), (0.0, 0.0, 1.05), 320.0, 1.25, (1.00, 0.96, 0.91))
    add_area("FillLight",  ( 2.8, -2.1, 1.8), (0.0, 0.0, 1.00), 115.0, 2.40, (0.82, 0.90, 1.00))
    add_area("RimLeft",    (-2.1,  2.4, 2.2), (0.0, 0.0, 1.15), 310.0, 1.10, (0.88, 0.95, 1.00))
    add_area("RimRight",   ( 2.1,  2.4, 2.0), (0.0, 0.0, 1.00), 230.0, 1.20, (1.00, 0.93, 0.85))
    add_area("TopSpec",    ( 0.0, -0.5, 3.4), (0.0, 0.0, 1.25),  95.0, 1.60, (0.96, 0.98, 1.00))

    cam_d = bpy.data.cameras.new("StudioCam")
    cam_d.clip_start = 0.02
    cam_o = bpy.data.objects.new("StudioCam", cam_d)
    st_col.objects.link(cam_o)
    scene.camera = cam_o
    return scene, cam_o


def render_shot(scene, cam_o, out_png: Path, loc, aim, lens_mm: float, res_x: int, res_y: int):
    cam_o.location = Vector(loc)
    d = Vector(aim) - Vector(loc)
    cam_o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam_o.data.lens = float(lens_mm)
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED_HP_SHOT {out_png.name} ({res_x}x{res_y})", flush=True)


def compose_review_sheets(frm_dir: Path):
    def load_f(sz):
        for fp in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
            if Path(fp).is_file():
                return ImageFont.truetype(fp, sz)
        return ImageFont.load_default()

    ft, fl = load_f(28), load_f(22)

    def make_row(out_name, title, items, cw=640, ch=854):
        pad, hdr, lh = 16, 56, 36
        n = len(items)
        W, H = pad + n * (cw + pad), hdr + ch + lh + pad
        cv = Image.new("RGB", (W, H), (22, 24, 28))
        dr = ImageDraw.Draw(cv)
        dr.text((pad, 12), title, fill=(235, 238, 244), font=ft)
        for i, (fn, lb) in enumerate(items):
            im = Image.open(frm_dir / fn).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
            x = pad + i * (cw + pad)
            cv.paste(im, (x, hdr))
            dr.rectangle([x, hdr + ch, x + cw, hdr + ch + lh], fill=(32, 35, 42))
            dr.text((x + 12, hdr + ch + 6), lb, fill=(224, 228, 236), font=fl)
        for dst in (HP_REV / out_name, ART_REV / out_name):
            cv.save(dst, quality=95)
        print("SAVED_HP_SHEET", out_name, cv.size, flush=True)

    make_row(
        "HP_Sheet1_Turnaround_4View.png",
        "Priestess Guard Armor [High-Poly Sculpt V3] - Blender 5.1 Cycles RTX 4-View Turnaround",
        [
            ("01_hp_front.png",  "Front View (1:1 Turnaround_V3)"),
            ("02_hp_hero3q.png", "Hero 3/4 View"),
            ("03_hp_side.png",   "Side Profile (Plume + Winged Knees + Sabatons)"),
            ("04_hp_back.png",   "Back View (2-Piece Backplate + X-Straps)"),
        ],
    )
    make_row(
        "HP_Sheet2_Macro_4Closeups.png",
        "Priestess Guard Armor [High-Poly Sculpt V3] - 4 Macro Detail Close-Ups",
        [
            ("05_hp_macro_helmet.png",    "Helmet: Brow Plate, 6 Open Slots, 3D Maille & Plume"),
            ("06_hp_macro_chest.png",     "Chest: 2-Piece Plackart, Bronze Chain, Crystal & Tassets"),
            ("07_hp_macro_gauntlet.png",  "Gauntlet: Riveted Bronze Cuff, Knuckle Gadling & Fingers"),
            ("08_hp_macro_legs_boots.png","Legs & Boots: Fluted Cuisses, Winged Knees & Sabatons"),
        ],
    )
    im5 = Image.open(frm_dir / "09_hp_5pieces_exploded.png").convert("RGB").resize((1568, 980), Image.Resampling.LANCZOS)
    c3 = Image.new("RGB", (1600, 1080), (22, 24, 28))
    d3 = ImageDraw.Draw(c3)
    d3.text((16, 12), "Priestess Guard Armor [High-Poly Sculpt V3] - 5 Independently Sculpted Modular Components", fill=(235, 238, 244), font=ft)
    c3.paste(im5, (16, 56))
    for lx, lb in zip((95, 395, 755, 1090, 1385), ("1. Helmet HP", "2. Cuirass + Surcoat HP", "3. Legs HP", "4. Gauntlets HP", "5. Boots HP")):
        d3.text((lx, 1042), lb, fill=(226, 214, 182), font=fl)
    for dst in (HP_REV / "HP_Sheet3_5Pieces_Exploded.png", ART_REV / "HP_Sheet3_5Pieces_Exploded.png"):
        c3.save(dst, quality=95)
    print("SAVED_HP_SHEET HP_Sheet3_5Pieces_Exploded.png", c3.size, flush=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    anat = load_jason_anatomy()
    filigree_png = bake_v3_surcoat_corner_filigree_png(HP_OUT / "PG_HP_V3_SurcoatFiligree.png", size=2048)
    build_cycles_hp_materials(filigree_png)

    c1 = build_helmet_hp(anat)
    c2 = build_cuirass_hp(anat)
    c3 = build_legs_hp(anat)
    c4 = build_gauntlets_hp(anat)
    c5 = build_boots_hp(anat)

    # Count evaluated high-poly triangles across all 5 sculpted collections!
    deps = bpy.context.evaluated_depsgraph_get()
    stats = {}
    total_tris = 0
    for col in (c1, c2, c3, c4, c5):
        ct = 0
        for obj in col.objects:
            if obj.type != "MESH":
                continue
            ev = obj.evaluated_get(deps)
            me = ev.to_mesh()
            me.calc_loop_triangles()
            ct += len(me.loop_triangles)
            ev.to_mesh_clear()
        stats[col.name] = {"objects": len(col.objects), "evaluated_tris": ct}
        total_tris += ct
    stats["TOTAL_EVALUATED_HP_TRIS"] = total_tris
    print("HIGHPOLY_V3_STATS:", json.dumps(stats), flush=True)

    scene, cam_o = setup_cycles_studio()

    blend_path = HP_OUT / "PriestessGuard_V3_HighPoly_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"SAVED_HP_BLEND {blend_path}", flush=True)

    frm_dir = HP_REV / "frames"
    frm_dir.mkdir(parents=True, exist_ok=True)

    # Note Blender coords: Front = -Y, Back = +Y, Character Left = -X (Viewer Right!), Character Right = +X (Viewer Left!)
    # 1-4. Full-Body 4-View Turnaround (generous head-to-toe framing, ZERO cropped boots!)
    render_shot(scene, cam_o, frm_dir / "01_hp_front.png",  ( 0.00, -3.65, 0.96), (0.00, 0.00, 0.92), 62.0, 768, 1024)
    render_shot(scene, cam_o, frm_dir / "02_hp_hero3q.png", (-1.75, -3.15, 1.02), (0.00, 0.00, 0.92), 60.0, 768, 1024)
    render_shot(scene, cam_o, frm_dir / "03_hp_side.png",   (-3.65,  0.00, 0.98), (0.00, 0.00, 0.92), 62.0, 768, 1024)
    render_shot(scene, cam_o, frm_dir / "04_hp_back.png",   ( 0.00,  3.65, 0.98), (0.00, 0.00, 0.92), 62.0, 768, 1024)

    # 5-8. 4 Museum-Grade Macro Sculpt Close-Ups (mirroring Concept_V3.jpg!)
    render_shot(scene, cam_o, frm_dir / "05_hp_macro_helmet.png",     (-0.58, -0.82, 1.66), (0.00, 0.05, 1.60), 66.0, 768, 1024)
    render_shot(scene, cam_o, frm_dir / "06_hp_macro_chest.png",      ( 0.24, -1.12, 1.24), (0.00, -0.06, 1.18), 64.0, 768, 1024)
    # Left Gauntlet dorsal-side macro showing wide riveted bronze cuff band + hourglass cuff + bronze knuckle gadling + fingers!
    render_shot(scene, cam_o, frm_dir / "07_hp_macro_gauntlet.png",   (-0.88, -0.44, 1.24), (-0.40, -0.07, 1.05), 62.0, 768, 1024)
    render_shot(scene, cam_o, frm_dir / "08_hp_macro_legs_boots.png", (-0.52, -1.72, 0.54), (0.00, -0.02, 0.42), 58.0, 768, 1024)

    # 9. 5-Component Exploded Modular Lineup (Camera at -Y looks +Y, so -X = Viewer LEFT, +X = Viewer RIGHT!)
    # First bring Gauntlets L/R hands neatly together to ±0.11 m before translating!
    for obj in c4.objects:
        if obj.name.endswith("_L"):
            obj.location.x += 0.32
        elif obj.name.endswith("_R"):
            obj.location.x -= 0.32
        else:
            # Split/compact inner leather glove vertices? Hide full wide A-pose glove mesh in exploded view or keep pairs clean!
            obj.hide_render = True
    offsets = [
        (c1, (-1.42, 0.0, -1.30)),  # 1. Helmet (viewer far left)
        (c2, (-0.64, 0.0, -0.52)),  # 2. Cuirass + Surcoat
        (c3, ( 0.16, 0.0, -0.04)),  # 3. Legs
        (c4, ( 0.84, 0.0, -0.78)),  # 4. Gauntlets (tidy pair!)
        (c5, ( 1.38, 0.0,  0.00)),  # 5. Boots (viewer far right)
    ]
    for col, (dx, dy, dz) in offsets:
        for obj in col.objects:
            obj.location.x += dx
            obj.location.y += dy
            obj.location.z += dz
    render_shot(scene, cam_o, frm_dir / "09_hp_5pieces_exploded.png", (0.0, -5.05, 1.06), (0.0, 0.0, 0.56), 54.0, 1280, 800)

    (HP_OUT / "highpoly_v3_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print("PG_HIGHPOLY_V3_ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
