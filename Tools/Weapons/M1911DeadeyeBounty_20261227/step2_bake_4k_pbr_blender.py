"""Step 2 (R3): Cycles 4K PBR bake of the M1911 "DEADEYE BOUNTY" R3 curved Class-A CAD + showcase + icon source.

Major R3 PBR material & micro-detail upgrades:
  - Direct calibrated Colt Charcoal-Royal-Blue steel (linear 0.018..0.029, 0.026..0.041, 0.050..0.076 -> live UE5 ACES
    sRGB ~[35, 43, 62] matching Concept Grip_B_Ivory 1:1 with zero post-grade hack!)
  - Crisp procedural 25-LPI 3D diamond pyramid checkering on the royal-blue frontstrap & backstrap/mainspring housing!
  - Crisp horizontal anti-slip hammer spur knurling + fine diamond mag-release button checkering on gold controls!
  - Warm antique creamy silk-polished ivory (pure creamy ivory white + whisper-fine edge sheen & AO warmth)
  - Separate R3 curved organic filigree masks (DE_Engrave_{Left,Right,Top}_R3.png)

Inputs : Model_R3/M1911_DE_CAD_R3_Master.blend (step1), Ornament/DE_Engrave_{Left,Right,Top}_R3.png (step2a)
Outputs: Textures_4K_R3/T_N9DE_{Crown,Chassis}_{BC,ORM,N}.png (4096), T_N9DE_Ivory_{BC,ORM,N}.png (2048)
         Model_R3/M1911_DE_BakedMaster.blend with merged objects DE_{Crown,Chassis,Walnut,Pips}_Merged
         ArtReviews/.../Model_R3/pbr_r3_*.png showcase, Model_R3/IconsOut/icon_m1911_deadeye_raw.png
"""
import math
import os
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227")
CAD = PROD / "Model_R3" / "M1911_DE_CAD_R3_Master.blend"
TEX = PROD / "Textures_4K_R3"
ORN = PROD / "Ornament"
ICONS = PROD / "Model_R3" / "IconsOut"
REV = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911DeadeyeBounty_20261227\Model_R3")
for d in (TEX, ICONS, REV):
    d.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(CAD))
scene = bpy.context.scene
for o in list(bpy.data.objects):
    if o.type in ("LIGHT", "CAMERA"):
        bpy.data.objects.remove(o, do_unlink=True)

scene.render.engine = "CYCLES"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in (() if os.environ.get("DE_BAKE_CPU") else ("OPTIX", "CUDA")):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == backend]
            if devs:
                for d in prefs.devices:
                    d.use = d.type == backend
                scene.cycles.device = "GPU"
                print("CYCLES_GPU", backend, [d.name for d in devs], flush=True)
                break
        except Exception:
            continue
except Exception as e:
    print("GPU_FALLBACK", e, flush=True)

# ---------------------------------------------------------------------------
# 1. Merge parts per UE slot
# ---------------------------------------------------------------------------
parts = [o for o in bpy.data.objects if o.type == "MESH" and o.get("de_slot")]
groups = {}
for o in parts:
    groups.setdefault(o["de_slot"], []).append(o)
merged = {}
for slot, objs in groups.items():
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    m = bpy.context.view_layer.objects.active
    m.name = f"DE_{slot}_Merged"
    m.data.name = m.name
    m["de_slot"] = slot
    merged[slot] = m
    print("MERGED", slot, len(m.data.polygons), [mt.name for mt in m.data.materials], flush=True)

for o in bpy.data.objects:
    if o.type in ("MESH", "ARMATURE") and o.name not in [m.name for m in merged.values()]:
        o.hide_render = True
        o.hide_set(True)


def unwrap(o, margin):
    for ob in bpy.context.selected_objects:
        ob.select_set(False)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    while o.data.uv_layers:
        o.data.uv_layers.remove(o.data.uv_layers[0])
    o.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(52.0), island_margin=margin, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=True)
    bpy.ops.uv.pack_islands(margin=margin, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")


for slot, m in merged.items():
    unwrap(m, 0.0024 if slot != "Pips" else 0.02)

# ---------------------------------------------------------------------------
# 2. Dedicated R3 Left / Right / Top fine-line engraving + 25-LPI Checkering & Knurling Shaders
# ---------------------------------------------------------------------------
left_img = bpy.data.images.load(str(ORN / "DE_Engrave_Left_R3.png")); left_img.colorspace_settings.name = "Non-Color"
right_img = bpy.data.images.load(str(ORN / "DE_Engrave_Right_R3.png")); right_img.colorspace_settings.name = "Non-Color"
top_img = bpy.data.images.load(str(ORN / "DE_Engrave_Top_R3.png")); top_img.colorspace_settings.name = "Non-Color"


def N(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def math_n(nt, op, a=None, b=None, va=0.0, vb=0.0, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    if a is not None:
        nt.links.new(a, n.inputs[0])
    else:
        n.inputs[0].default_value = va
    if b is not None:
        nt.links.new(b, n.inputs[1])
    else:
        n.inputs[1].default_value = vb
    return n.outputs[0]


def mix_rgb(nt, fac, a, b):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    nt.links.new(fac, n.inputs["Factor"])
    for sock, val in ((n.inputs["A"], a), (n.inputs["B"], b)):
        if isinstance(val, tuple):
            sock.default_value = val
        else:
            nt.links.new(val, sock)
    return n.outputs["Result"]


def mix_f(nt, fac, a, b):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "FLOAT"
    nt.links.new(fac, n.inputs["Factor"])
    for idx, val in ((2, a), (3, b)):
        if isinstance(val, (int, float)):
            n.inputs[idx].default_value = val
        else:
            nt.links.new(val, n.inputs[idx])
    return n.outputs[0]


def smooth01(nt, x, lo, hi):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.interpolation_type = "SMOOTHSTEP"
    n.clamp = True
    nt.links.new(x, n.inputs["Value"])
    n.inputs["From Min"].default_value = lo
    n.inputs["From Max"].default_value = hi
    return n.outputs["Result"]


def band_mask(nt, x, lo, hi, f=1.2):
    """Smooth 0->1->0 window on [lo, hi] with feather f."""
    return math_n(nt, "MULTIPLY", smooth01(nt, x, lo, lo + f),
                  math_n(nt, "SUBTRACT", va=1.0, b=smooth01(nt, x, hi - f, hi)))


def tri_wave(nt, x, pitch):
    """0..1 crisp triangle wave with period `pitch`."""
    t = math_n(nt, "FRACT", math_n(nt, "MULTIPLY", x, vb=1.0 / pitch))
    return math_n(nt, "SUBTRACT", va=1.0, b=math_n(nt, "ABSOLUTE", math_n(nt, "SUBTRACT", math_n(nt, "MULTIPLY", t, vb=2.0), vb=1.0)))


def obj_xyz_mm(nt):
    tc = N(nt, "ShaderNodeTexCoord")
    sep = N(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    x = math_n(nt, "MULTIPLY", sep.outputs[0], vb=1000.0)
    y = math_n(nt, "MULTIPLY", sep.outputs[1], vb=1000.0)
    z = math_n(nt, "MULTIPLY", sep.outputs[2], vb=1000.0)
    geo = N(nt, "ShaderNodeNewGeometry")
    nsep = N(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], nsep.inputs[0])
    return x, y, z, nsep.outputs[0], nsep.outputs[1], nsep.outputs[2]


def engraving(nt):
    """Return (line, field, border) from separate R3 Left (+X) / Right (-X) / Top (+Z) projections."""
    x, y, z, nx, ny, nz = obj_xyz_mm(nt)

    su = math_n(nt, "MULTIPLY", math_n(nt, "ADD", y, vb=222.0), vb=1.0 / 304.0)
    sv = math_n(nt, "MULTIPLY", math_n(nt, "ADD", z, vb=106.0), vb=1.0 / 156.0)
    cs = N(nt, "ShaderNodeCombineXYZ"); nt.links.new(su, cs.inputs[0]); nt.links.new(sv, cs.inputs[1])

    ti_l = N(nt, "ShaderNodeTexImage"); ti_l.image = left_img; ti_l.extension = "CLIP"; ti_l.interpolation = "Cubic"
    ti_r = N(nt, "ShaderNodeTexImage"); ti_r.image = right_img; ti_r.extension = "CLIP"; ti_r.interpolation = "Cubic"
    nt.links.new(cs.outputs[0], ti_l.inputs["Vector"])
    nt.links.new(cs.outputs[0], ti_r.inputs["Vector"])

    tu = math_n(nt, "MULTIPLY", math_n(nt, "ADD", x, vb=16.0), vb=1.0 / 32.0)
    tv = math_n(nt, "MULTIPLY", math_n(nt, "ADD", y, vb=222.0), vb=1.0 / 304.0)
    ct = N(nt, "ShaderNodeCombineXYZ"); nt.links.new(tu, ct.inputs[0]); nt.links.new(tv, ct.inputs[1])
    ti_t = N(nt, "ShaderNodeTexImage"); ti_t.image = top_img; ti_t.extension = "CLIP"; ti_t.interpolation = "Cubic"
    nt.links.new(ct.outputs[0], ti_t.inputs["Vector"])

    # Strict directional weights (+X -> Left only, -X -> Right only, +Z -> curved dome Top only)
    w_left = math_n(nt, "MULTIPLY", smooth01(nt, nx, 0.55, 0.85), math_n(nt, "GREATER_THAN", x, vb=4.0))
    w_right = math_n(nt, "MULTIPLY", smooth01(nt, math_n(nt, "MULTIPLY", nx, vb=-1.0), 0.55, 0.85),
                     math_n(nt, "LESS_THAN", x, vb=-4.0))
    w_top = math_n(nt, "MULTIPLY", smooth01(nt, nz, 0.65, 0.90), math_n(nt, "GREATER_THAN", z, vb=39.2))

    l_rgb = N(nt, "ShaderNodeSeparateColor"); nt.links.new(ti_l.outputs["Color"], l_rgb.inputs[0])
    r_rgb = N(nt, "ShaderNodeSeparateColor"); nt.links.new(ti_r.outputs["Color"], r_rgb.inputs[0])
    t_rgb = N(nt, "ShaderNodeSeparateColor"); nt.links.new(ti_t.outputs["Color"], t_rgb.inputs[0])

    outs = []
    for ch in range(3):
        al = math_n(nt, "MULTIPLY", l_rgb.outputs[ch], w_left)
        ar = math_n(nt, "MULTIPLY", r_rgb.outputs[ch], w_right)
        at = math_n(nt, "MULTIPLY", t_rgb.outputs[ch], w_top)
        outs.append(math_n(nt, "MAXIMUM", math_n(nt, "MAXIMUM", al, ar), at))
    return outs


def grip_checkering(nt):
    """Crisp 25-LPI 3D diamond pyramid checkering on 1911 frontstrap & backstrap (returns mask, height_0_1)."""
    x, y, z, nx, ny, nz = obj_xyz_mm(nt)
    # Grip frame basis: GRIP_C=(32.75, -43.3), U_DIR=(0.3383, -0.9410), V_DIR=(0.9410, 0.3383)
    dy = math_n(nt, "SUBTRACT", y, vb=32.75)
    dz = math_n(nt, "SUBTRACT", z, vb=-43.30)
    u = math_n(nt, "ADD", math_n(nt, "MULTIPLY", dy, vb=0.3383), math_n(nt, "MULTIPLY", dz, vb=-0.9410))
    v = math_n(nt, "ADD", math_n(nt, "MULTIPLY", dy, vb=0.9410), math_n(nt, "MULTIPLY", dz, vb=0.3383))
    nv = math_n(nt, "ADD", math_n(nt, "MULTIPLY", ny, vb=0.9410), math_n(nt, "MULTIPLY", nz, vb=0.3383))
    ax = math_n(nt, "ABSOLUTE", x)

    # Frontstrap panel: u in [-41, +47], v in [-26, -15.5], |x| < 10.2, facing -v (nv < -0.25)
    fs_u = band_mask(nt, u, -41.5, 47.5, 1.5)
    fs_v = band_mask(nt, v, -26.5, -15.2, 1.2)
    fs_x = math_n(nt, "SUBTRACT", va=1.0, b=smooth01(nt, ax, 8.6, 10.3))
    fs_n = smooth01(nt, math_n(nt, "MULTIPLY", nv, vb=-1.0), 0.25, 0.55)
    m_fs = math_n(nt, "MULTIPLY", math_n(nt, "MULTIPLY", fs_u, fs_v), math_n(nt, "MULTIPLY", fs_x, fs_n))

    # Backstrap / mainspring housing: u in [-18, +52], v in [+15.5, +28], |x| < 10.0, facing +v (nv > 0.25)
    bs_u = band_mask(nt, u, -18.5, 52.0, 1.5)
    bs_v = band_mask(nt, v, 15.2, 28.0, 1.2)
    bs_x = math_n(nt, "SUBTRACT", va=1.0, b=smooth01(nt, ax, 8.2, 10.0))
    bs_n = smooth01(nt, nv, 0.25, 0.55)
    m_bs = math_n(nt, "MULTIPLY", math_n(nt, "MULTIPLY", bs_u, bs_v), math_n(nt, "MULTIPLY", bs_x, bs_n))

    mask = math_n(nt, "MAXIMUM", m_fs, m_bs)
    # Cylindrical wrap coordinate s = x * 1.15 around strap + u along strap -> 25-LPI 45 deg diamond pyramids!
    s = math_n(nt, "MULTIPLY", x, vb=1.12)
    d1 = math_n(nt, "ADD", u, s)
    d2 = math_n(nt, "SUBTRACT", u, s)
    # 25 LPI -> diagonal spacing ~1.44 mm -> crisp pyramid diamonds!
    h_pyr = math_n(nt, "MINIMUM", tri_wave(nt, d1, 1.44), tri_wave(nt, d2, 1.44))
    return mask, h_pyr


def noise(nt, scale, detail=2.0, rough=0.5, coord="Object"):
    tc = N(nt, "ShaderNodeTexCoord")
    nz = N(nt, "ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    nz.inputs["Roughness"].default_value = rough
    nt.links.new(tc.outputs[coord], nz.inputs["Vector"])
    return nz.outputs["Fac"]


def base_mat(name):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = N(nt, "ShaderNodeOutputMaterial")
    bsdf = N(nt, "ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m, nt, bsdf


def bump_from(nt, bsdf, height, strength, dist_mm):
    bp = N(nt, "ShaderNodeBump")
    bp.inputs["Strength"].default_value = strength
    bp.inputs["Distance"].default_value = dist_mm * 0.001
    nt.links.new(height, bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])


GOLD_WIRE = (0.86, 0.64, 0.27, 1.0)

# --- Colt Charcoal-Royal-Blue Steel + Airy Gold-Wire Engraving + 25-LPI Strap Checkering ---
m, nt, b = base_mat("DE_BLUED")
line, field, border = engraving(nt)
chk_mask, chk_h = grip_checkering(nt)
gold = math_n(nt, "MINIMUM", math_n(nt, "ADD", math_n(nt, "MULTIPLY", line, vb=0.95), border), vb=1.0)
# Zero engraving overlap where frontstrap/backstrap checkering lives
gold = math_n(nt, "MULTIPLY", gold, math_n(nt, "SUBTRACT", va=1.0, b=chk_mask))
stip = smooth01(nt, noise(nt, 4800.0, 1.5, 0.45), 0.40, 0.65)
polish = noise(nt, 45.0, 3.0, 0.55)
# Direct UE 5.8 D3D12 ACES calibrated Colt charcoal-royal-blue (sRGB ~[35, 43, 62] directly!)
blued = mix_rgb(nt, polish, (0.019, 0.028, 0.054, 1.0), (0.030, 0.042, 0.078, 1.0))
matte = math_n(nt, "MULTIPLY", field, math_n(nt, "SUBTRACT", va=1.0, b=gold))
punched = mix_rgb(nt, stip, (0.011, 0.017, 0.032, 1.0), (0.018, 0.026, 0.048, 1.0))
c1 = mix_rgb(nt, math_n(nt, "MULTIPLY", matte, vb=0.72), blued, punched)
# Darken checkering grooves slightly for tactile 3D diamond depth
c_chk = mix_rgb(nt, chk_h, (0.009, 0.014, 0.027, 1.0), (0.026, 0.038, 0.070, 1.0))
c1b = mix_rgb(nt, chk_mask, c1, c_chk)
c2 = mix_rgb(nt, gold, c1b, GOLD_WIRE)
nt.links.new(c2, b.inputs["Base Color"])
nt.links.new(mix_f(nt, gold, 0.80, 0.96), b.inputs["Metallic"])
r0 = mix_f(nt, matte, 0.22, 0.42)
r_chk = mix_f(nt, chk_h, 0.44, 0.25)
r1 = mix_f(nt, chk_mask, r0, r_chk)
nt.links.new(mix_f(nt, gold, r1, 0.21), b.inputs["Roughness"])
h_eng = math_n(nt, "SUBTRACT", math_n(nt, "ADD", gold, math_n(nt, "MULTIPLY", border, vb=0.25)),
               math_n(nt, "MULTIPLY", matte, math_n(nt, "ADD", math_n(nt, "MULTIPLY", stip, vb=0.22), vb=0.20)))
# Combine engraving height + crisp 25-LPI pyramid checkering height!
h_all = math_n(nt, "ADD", h_eng, math_n(nt, "MULTIPLY", chk_mask, math_n(nt, "MULTIPLY", chk_h, vb=2.6)))
bump_from(nt, b, h_all, 0.62, 0.14)

# --- Satin-Polished 18K Gold Controls, Sights, Bezel & Sheriff Star (+ Hammer Knurling & Mag-Release Checkering!) ---
m, nt, b = base_mat("DE_GOLD")
x, y, z, nx, ny, nz = obj_xyz_mm(nt)
gn = noise(nt, 75.0, 2.5)
# Hammer spur top horizontal anti-slip grooves (Y>47, Z>28, nz>0.30)
m_ham = math_n(nt, "MULTIPLY", math_n(nt, "MULTIPLY", smooth01(nt, y, 47.0, 49.0), smooth01(nt, z, 28.0, 30.0)),
               smooth01(nt, nz, 0.30, 0.55))
h_ham = tri_wave(nt, y, 1.05)
# Mag release button fine 30-LPI diamond checkering (Y in [-13.5,-4.5], Z in [-13.5,-4.5], X>11.5, nx>0.65)
m_mag = math_n(nt, "MULTIPLY",
               math_n(nt, "MULTIPLY", band_mask(nt, y, -13.5, -4.5, 0.8), band_mask(nt, z, -13.5, -4.5, 0.8)),
               math_n(nt, "MULTIPLY", smooth01(nt, x, 11.4, 12.1), smooth01(nt, nx, 0.65, 0.85)))
h_mag = math_n(nt, "MINIMUM", tri_wave(nt, math_n(nt, "ADD", y, z), 1.10),
               tri_wave(nt, math_n(nt, "SUBTRACT", y, z), 1.10))
h_gold_det = math_n(nt, "ADD", math_n(nt, "MULTIPLY", m_ham, h_ham), math_n(nt, "MULTIPLY", m_mag, h_mag))
m_det = math_n(nt, "MAXIMUM", m_ham, m_mag)

g_col = mix_rgb(nt, gn, (0.82, 0.59, 0.24, 1.0), (0.92, 0.70, 0.32, 1.0))
g_col = mix_rgb(nt, math_n(nt, "MULTIPLY", m_det, math_n(nt, "SUBTRACT", va=1.0, b=h_gold_det)),
                g_col, (0.50, 0.34, 0.12, 1.0))
nt.links.new(g_col, b.inputs["Base Color"])
b.inputs["Metallic"].default_value = 0.96
g_rgh = mix_f(nt, gn, 0.18, 0.24)
nt.links.new(mix_f(nt, m_det, g_rgh, mix_f(nt, h_gold_det, 0.38, 0.20)), b.inputs["Roughness"])
bump_from(nt, b, h_gold_det, 0.58, 0.14)

# --- Satin-Brushed Fluted Nickel Barrel & Muzzle Bushing ---
m, nt, b = base_mat("DE_NICKEL")
nn = noise(nt, 120.0, 2.5)
nt.links.new(mix_rgb(nt, nn, (0.74, 0.735, 0.72, 1.0), (0.83, 0.825, 0.81, 1.0)), b.inputs["Base Color"])
b.inputs["Metallic"].default_value = 0.96
nt.links.new(mix_f(nt, nn, 0.14, 0.20), b.inputs["Roughness"])

# --- Turned Cartridge Brass & Bright Brass Primer ---
m, nt, b = base_mat("DE_BRASS")
bn = noise(nt, 160.0, 2.0)
nt.links.new(mix_rgb(nt, bn, (0.76, 0.53, 0.22, 1.0), (0.86, 0.63, 0.29, 1.0)), b.inputs["Base Color"])
b.inputs["Metallic"].default_value = 0.96
nt.links.new(mix_f(nt, bn, 0.19, 0.28), b.inputs["Roughness"])

m, nt, b = base_mat("DE_PRIMER")
pn = noise(nt, 180.0, 2.0)
nt.links.new(mix_rgb(nt, pn, (0.88, 0.72, 0.42, 1.0), (0.94, 0.80, 0.50, 1.0)), b.inputs["Base Color"])
b.inputs["Metallic"].default_value = 0.96
nt.links.new(mix_f(nt, pn, 0.15, 0.22), b.inputs["Roughness"])

# --- Deep Bore, Spandrel Recess & Screw Cup Backing ---
m, nt, b = base_mat("DE_DARK")
b.inputs["Base Color"].default_value = (0.015, 0.021, 0.038, 1.0)
b.inputs["Metallic"].default_value = 0.72
b.inputs["Roughness"].default_value = 0.46

# --- Warm Silk-Polished Pure Creamy Ivory (Class-A carved organic warmth, never flat chalk!) ---
m, nt, b = base_mat("DE_IVORY")
tc = N(nt, "ShaderNodeTexCoord")
wv = N(nt, "ShaderNodeTexWave")
wv.wave_type = "BANDS"; wv.bands_direction = "Z"
wv.inputs["Scale"].default_value = 185.0
wv.inputs["Distortion"].default_value = 4.2
wv.inputs["Detail"].default_value = 2.5
nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
grain = smooth01(nt, wv.outputs["Fac"], 0.28, 0.86)
inz = noise(nt, 22.0, 2.5)
# Subtle warm creamy patina near curved rolled edges via Geometry normal tilt (1 - |nx|)
geo_i = N(nt, "ShaderNodeNewGeometry")
nsep_i = N(nt, "ShaderNodeSeparateXYZ"); nt.links.new(geo_i.outputs["Normal"], nsep_i.inputs[0])
edge_tilt = math_n(nt, "SUBTRACT", va=1.0, b=math_n(nt, "ABSOLUTE", nsep_i.outputs[0]), clamp=True)
iv1 = mix_rgb(nt, math_n(nt, "MULTIPLY", grain, vb=0.22), (0.80, 0.735, 0.598, 1.0), (0.745, 0.678, 0.535, 1.0))
iv2 = mix_rgb(nt, math_n(nt, "MULTIPLY", inz, vb=0.18), iv1, (0.835, 0.778, 0.650, 1.0))
# Whisper-subtle warm honey-cream glow around the silky rolled perimeter edges!
iv3 = mix_rgb(nt, math_n(nt, "MULTIPLY", edge_tilt, vb=0.35), iv2, (0.695, 0.615, 0.468, 1.0))
nt.links.new(iv3, b.inputs["Base Color"])
b.inputs["Metallic"].default_value = 0.0
nt.links.new(mix_f(nt, grain, 0.24, 0.30), b.inputs["Roughness"])
bump_from(nt, b, math_n(nt, "MULTIPLY", grain, vb=0.10), 0.08, 0.03)

# --- Bright Warm Ivory-Gold Front Sight Target Bead (high-contrast against dark anti-glare rear blade!) ---
m, nt, b = base_mat("DE_DOT")
b.inputs["Base Color"].default_value = (0.98, 0.93, 0.78, 1.0)
b.inputs["Metallic"].default_value = 0.0
b.inputs["Roughness"].default_value = 0.14

# --- Amber Pips ---
m, nt, b = base_mat("DE_PIP")
b.inputs["Base Color"].default_value = (1.0, 0.56, 0.12, 1.0)
b.inputs["Roughness"].default_value = 0.20

# ---------------------------------------------------------------------------
# 3. Bake 4K Crown + 4K Chassis + 2K Ivory (DirectX -Y tangent normal!)
# ---------------------------------------------------------------------------
world = bpy.data.worlds.new("BakeWorld"); scene.world = world
world.use_nodes = True
_wnt = world.node_tree
_bg = _wnt.nodes.get("Background") or _wnt.nodes.new("ShaderNodeBackground")
_wo = next((n for n in _wnt.nodes if n.type == "OUTPUT_WORLD"), None) or _wnt.nodes.new("ShaderNodeOutputWorld")
if not _wo.inputs["Surface"].is_linked:
    _wnt.links.new(_bg.outputs["Background"], _wo.inputs["Surface"])
_bg.name = "Background"
_bg.inputs["Color"].default_value = (1, 1, 1, 1)


def bake_np(obj, res, kind, target=None, samples=4, color=False):
    img = bpy.data.images.new(f"Bake_{obj.name}_{kind}_{target}", res, res, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "sRGB" if color else "Non-Color"
    saved, temp = [], []
    for mat in obj.data.materials:
        nt = mat.node_tree
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img
        for n in nt.nodes:
            n.select = False
        tn.select = True; nt.nodes.active = tn
        temp.append((nt, tn))
        if target:
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            orig = out.inputs["Surface"].links[0].from_socket
            saved.append((nt, out, orig))
            em = nt.nodes.new("ShaderNodeEmission"); temp.append((nt, em))
            inp = bs.inputs[target]
            if inp.is_linked:
                nt.links.new(inp.links[0].from_socket, em.inputs["Color"])
            else:
                dv = inp.default_value
                em.inputs["Color"].default_value = (dv, dv, dv, 1.0) if isinstance(dv, float) else tuple(dv)
            nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    scene.cycles.samples = samples
    scene.render.bake.margin = 16 if res >= 4096 else 10
    scene.render.bake.margin_type = "EXTEND"
    scene.render.bake.use_clear = True
    if kind == "NORMAL":
        scene.render.bake.normal_space = "TANGENT"
        scene.render.bake.normal_r = "POS_X"
        scene.render.bake.normal_g = "NEG_Y"
        scene.render.bake.normal_b = "POS_Z"
    bpy.ops.object.bake(type=kind)
    arr = np.empty(res * res * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    for nt, out, orig in saved:
        nt.links.new(orig, out.inputs["Surface"])
    for nt, n in temp:
        nt.nodes.remove(n)
    bpy.data.images.remove(img)
    return arr.reshape((res, res, 4))


def save_png(arr, path, srgb):
    h, w, _ = arr.shape
    img = bpy.data.images.new(path.stem, w, h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    rgba = np.ones((h, w, 4), np.float32)
    rgba[:, :, :3] = np.clip(arr[:, :, :3], 0, 1)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(path); img.file_format = "PNG"
    old = scene.view_settings.view_transform
    scene.view_settings.view_transform = "Standard"
    img.save()
    scene.view_settings.view_transform = old
    bpy.data.images.remove(img)


def bake_set(obj, prefix, res, slot_key=""):
    paths = [TEX / f"{prefix}_{k}.png" for k in ("BC", "ORM", "N")]
    only = os.environ.get("DE_REBAKE_SLOTS", "").strip()
    force = bool(os.environ.get("DE_REBAKE")) and (not only or slot_key in only.split(","))
    if all(p.is_file() for p in paths) and not force:
        print("BAKE_CACHED", prefix, flush=True)
        return paths
    print("BAKE_START", prefix, res, flush=True)
    bc = bake_np(obj, res, "EMIT", "Base Color", 4, True)
    rg = bake_np(obj, res, "EMIT", "Roughness", 4)
    mt = bake_np(obj, res, "EMIT", "Metallic", 4)
    ao = bake_np(obj, res, "AO", None, 16)
    nm = bake_np(obj, res, "NORMAL", None, 6)
    orm = np.ones_like(bc)
    orm[:, :, 0] = np.clip(ao[:, :, 0] * 0.78 + 0.22, 0.22, 1.0)
    orm[:, :, 1] = np.clip(rg[:, :, 0], 0.06, 0.95)
    orm[:, :, 2] = np.clip(mt[:, :, 0], 0, 1)
    save_png(bc, paths[0], True)
    save_png(orm, paths[1], False)
    save_png(nm, paths[2], False)
    print("BAKED", prefix, [p.stat().st_size for p in paths], flush=True)
    return paths


baked = {
    "Crown": bake_set(merged["Crown"], "T_N9DE_Crown", 4096, "Crown"),
    "Chassis": bake_set(merged["Chassis"], "T_N9DE_Chassis", 4096, "Chassis"),
    "Walnut": bake_set(merged["Walnut"], "T_N9DE_Ivory", 2048, "Walnut"),
}

# ---------------------------------------------------------------------------
# 4. Swap to baked materials + balanced studio Cycles showcase + transparent icon source
# ---------------------------------------------------------------------------
def baked_mat(name, paths):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = N(nt, "ShaderNodeOutputMaterial"); bs = N(nt, "ShaderNodeBsdfPrincipled")
    nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])
    def img(p, cs):
        i = bpy.data.images.load(str(p)); i.colorspace_settings.name = cs
        n = N(nt, "ShaderNodeTexImage"); n.image = i
        return n
    bc = img(paths[0], "sRGB"); orm = img(paths[1], "Non-Color"); nrm = img(paths[2], "Non-Color")
    nt.links.new(bc.outputs["Color"], bs.inputs["Base Color"])
    sep = N(nt, "ShaderNodeSeparateColor"); nt.links.new(orm.outputs["Color"], sep.inputs[0])
    nt.links.new(sep.outputs[1], bs.inputs["Roughness"]); nt.links.new(sep.outputs[2], bs.inputs["Metallic"])
    sepn = N(nt, "ShaderNodeSeparateColor"); nt.links.new(nrm.outputs["Color"], sepn.inputs[0])
    inv = math_n(nt, "SUBTRACT", va=1.0, b=sepn.outputs[1])
    comb = N(nt, "ShaderNodeCombineColor")
    nt.links.new(sepn.outputs[0], comb.inputs[0]); nt.links.new(inv, comb.inputs[1]); nt.links.new(sepn.outputs[2], comb.inputs[2])
    nm = N(nt, "ShaderNodeNormalMap"); nt.links.new(comb.outputs[0], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    return m


final_names = {"Crown": "M_N9_Crown", "Chassis": "M_N9_Chassis", "Walnut": "M_N9_Walnut"}
for slot, paths in baked.items():
    o = merged[slot]
    fm = baked_mat(final_names[slot] + "_DEBaked", paths)
    o.data.materials.clear()
    o.data.materials.append(fm)

pip_m = bpy.data.materials.new("M_N9_DeadeyePips_Preview")
pip_m.use_nodes = True
_pnt = pip_m.node_tree; _pnt.nodes.clear()
_po = N(_pnt, "ShaderNodeOutputMaterial"); pb = N(_pnt, "ShaderNodeBsdfPrincipled")
_pnt.links.new(pb.outputs["BSDF"], _po.inputs["Surface"])
pb.inputs["Base Color"].default_value = (1.0, 0.56, 0.12, 1)
pb.inputs["Emission Color"].default_value = (1.0, 0.50, 0.08, 1)
pb.inputs["Emission Strength"].default_value = 3.8
merged["Pips"].data.materials.clear(); merged["Pips"].data.materials.append(pip_m)

wn = world.node_tree.nodes["Background"]
wn.inputs["Color"].default_value = (0.34, 0.35, 0.38, 1); wn.inputs["Strength"].default_value = 0.72
for nm_, loc, energy, size in (
    ("Key", (0.45, -0.25, 0.38), 65.0, 0.55),
    ("Fill", (-0.42, 0.15, 0.28), 48.0, 0.60),
    ("Top", (0.05, -0.08, 0.55), 42.0, 0.80),
    ("FrontRim", (0.18, -0.45, -0.10), 22.0, 0.45),
):
    L = bpy.data.objects.new(nm_, bpy.data.lights.new(nm_, "AREA"))
    L.data.energy = energy; L.data.size = size
    L.location = loc
    L.rotation_euler = (Vector((0, -0.07, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(L)

cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); scene.collection.objects.link(cam)
scene.camera = cam
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = 1800, 1012
scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = -0.10
CEN = Vector((0.0, -0.075, -0.02))
shots = {
    "pbr_r3_01_left": ("ORTHO", CEN + Vector((0.6, 0, 0)), CEN, 0.31),
    "pbr_r3_02_hero": ("PERSP", CEN + Vector((0.33, -0.34, 0.14)), CEN, 50),
    "pbr_r3_03_right": ("ORTHO", CEN + Vector((-0.6, 0, 0)), CEN, 0.31),
    "pbr_r3_04_macro_slide": ("PERSP", Vector((0.15, -0.10, 0.062)), Vector((0.0, -0.062, 0.026)), 70),
    "pbr_r3_05_macro_comp": ("PERSP", Vector((0.13, -0.31, 0.085)), Vector((0.0, -0.185, 0.022)), 70),
    "pbr_r3_06_macro_grip": ("PERSP", Vector((0.16, 0.005, -0.036)), Vector((0.012, 0.030, -0.043)), 68),
}
for name, (kind, loc, tgt, p) in shots.items():
    cam.data.type = kind
    if kind == "ORTHO":
        cam.data.ortho_scale = p
    else:
        cam.data.lens = p
    cam.location = loc
    cam.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(REV / f"{name}.png")
    bpy.ops.render.render(write_still=True)

# Transparent 1024x1024 Gunsmith Icon Source (clean left-profile silhouette)
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = 1024
cam.data.type = "ORTHO"; cam.data.ortho_scale = 0.305
cam.location = CEN + Vector((0.6, 0, 0)); cam.rotation_euler = (CEN - cam.location).to_track_quat("-Z", "Y").to_euler()
scene.render.filepath = str(ICONS / "icon_m1911_deadeye_raw.png")
bpy.ops.render.render(write_still=True)
scene.render.film_transparent = False

bpy.ops.wm.save_as_mainfile(filepath=str(PROD / "Model_R3" / "M1911_DE_BakedMaster.blend"))
print("STEP2_DEADEYE_R3_BAKE_DONE", flush=True)
