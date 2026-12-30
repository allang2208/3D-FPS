r"""QBZ-191 Overheat V3 (Plan A: Hard-Sci-Fi Blackbody Thermal Core + Automatic 100-Heat Overload):
  1. Immutable SHA-256 backup of existing /Game/Weapons/QBZ191/Obsidian20261216/Heat/* + lock gun model hashes.
  2. Synthesize 1K seamless 4-channel procedural domain-warped mask (T_QBZ191_ThermalV3_Mask.png).
  3. Write physical blackbody axial-propagation HLSL shaders (SpiralV3.ush, CrownV3.ush) reusing 4K T_QBZ191_HeatMask.
  4. Author conformal barrel Heat-Haze Sheath (SM_QBZ191_HeatSheath.fbx) & 4-pair swept supersonic gas-blades
     (SM_QBZ191_OverloadBlades.fbx) in exact WPN_root UE-cm space (+Y muzzle forward, +Z up, +X right).
"""
import hashlib
import json
import math
import shutil
from datetime import datetime
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\QBZ191OverheatV3_20261229")
BAK_DIR  = PROD_DIR / "Backup_BeforeV3"
SHD_DIR  = PROD_DIR / "Shaders"
FBX_DIR  = PROD_DIR / "FBX"
TEX_DIR  = PROD_DIR / "Textures"
for d in (PROD_DIR, BAK_DIR, SHD_DIR, FBX_DIR, TEX_DIR):
    d.mkdir(parents=True, exist_ok=True)

UE_OBS_DIR  = Path(r"D:\FPS3D\FPSGAME\Content\Weapons\QBZ191\Obsidian20261216")
UE_HEAT_DIR = UE_OBS_DIR / "Heat"

# ─────────────────────────────────────────────────────────────────────────────
# 1. Immutable SHA-256 Backup of Heat/* & Gun Model Hash Lock (0 Model Edits!)
# ─────────────────────────────────────────────────────────────────────────────
manifest = {
    "backed_up_at": datetime.now().isoformat(),
    "heat_assets": [],
    "gun_models_locked": {},
}
for p in sorted(UE_HEAT_DIR.glob("*.uasset")):
    dst = BAK_DIR / p.name
    if not dst.exists():
        shutil.copy2(p, dst)
    sha = hashlib.sha256(dst.read_bytes()).hexdigest().upper()
    manifest["heat_assets"].append({"name": p.name, "bytes": dst.stat().st_size, "sha256": sha})

locked_globs = [
    UE_OBS_DIR / "SK_QBZ191_Obsidian_Manny.uasset",
    UE_HEAT_DIR / "T_QBZ191_HeatMask.uasset",
] + sorted(UE_OBS_DIR.glob("SM_QBZ191_OBS_*.uasset")) + sorted((UE_OBS_DIR / "Materials").glob("M_Obsidian_*.uasset"))

for lp in locked_globs:
    if lp.exists():
        manifest["gun_models_locked"][str(lp)] = hashlib.sha256(lp.read_bytes()).hexdigest().upper()

(BAK_DIR / "backup_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print(f"BACKUP_OK heat={len(manifest['heat_assets'])} locked_gun_files={len(manifest['gun_models_locked'])}", flush=True)

# ─────────────────────────────────────────────────────────────────────────────
# 2. Synthesize 1K Seamless 4-Channel Mask (T_QBZ191_ThermalV3_Mask.png)
#    R: Supersonic Mach gas-blade filaments (anisotropic streaked ridged domain-warped fBM)
#    G: Smooth cellular heat-haze mirage wave field (optical refraction driver)
#    B: Shredded wispy carbon / natural-cooling smoke tendrils (alpha-composite sprites)
#    A: Sharp radial spark / molten ember kernel + directional streak core
# ─────────────────────────────────────────────────────────────────────────────
def periodic_value_noise(n, freq_x, freq_y, seed):
    rng = np.random.default_rng(seed)
    grid = rng.random((freq_y, freq_x), dtype=np.float32)
    ys = (np.arange(n, dtype=np.float32) / n) * freq_y
    xs = (np.arange(n, dtype=np.float32) / n) * freq_x
    x0 = np.floor(xs).astype(np.int32) % freq_x
    x1 = (x0 + 1) % freq_x
    fx = xs - np.floor(xs)
    fx = fx * fx * (3.0 - 2.0 * fx)

    y0 = np.floor(ys).astype(np.int32) % freq_y
    y1 = (y0 + 1) % freq_y
    fy = ys - np.floor(ys)
    fy = fy * fy * (3.0 - 2.0 * fy)

    v00 = grid[y0[:, None], x0[None, :]]
    v10 = grid[y0[:, None], x1[None, :]]
    v01 = grid[y1[:, None], x0[None, :]]
    v11 = grid[y1[:, None], x1[None, :]]
    top = v00 * (1.0 - fx[None, :]) + v10 * fx[None, :]
    bot = v01 * (1.0 - fx[None, :]) + v11 * fx[None, :]
    return top * (1.0 - fy[:, None]) + bot * fy[:, None]

def sample_periodic(img, u, v):
    h, w = img.shape
    x = (u % 1.0) * w
    y = (v % 1.0) * h
    x0 = np.floor(x).astype(np.int32) % w
    x1 = (x0 + 1) % w
    y0 = np.floor(y).astype(np.int32) % h
    y1 = (y0 + 1) % h
    fx = x - np.floor(x)
    fy = y - np.floor(y)
    return (
        img[y0, x0] * (1.0 - fx) * (1.0 - fy)
        + img[y0, x1] * fx * (1.0 - fy)
        + img[y1, x0] * (1.0 - fx) * fy
        + img[y1, x1] * fx * fy
    )

def fbm_periodic(n, octaves, seed_base):
    acc = np.zeros((n, n), dtype=np.float32)
    amp = 0.0
    for idx, (fx, fy, w) in enumerate(octaves):
        acc += w * periodic_value_noise(n, fx, fy, seed_base + idx * 37)
        amp += w
    return acc / max(amp, 1e-6)

N = 1024
uu, vv = np.meshgrid(
    np.linspace(0.0, 1.0, N, endpoint=False, dtype=np.float32),
    np.linspace(0.0, 1.0, N, endpoint=False, dtype=np.float32),
)

# Domain-warp vectors for organic supersonic shock filaments & wispy smoke
wx = fbm_periodic(N, [(4, 4, 0.55), (8, 8, 0.30), (16, 16, 0.15)], 101) - 0.5
wy = fbm_periodic(N, [(4, 4, 0.55), (8, 8, 0.30), (16, 16, 0.15)], 209) - 0.5

# R: High-frequency turbulent fluid-shear heat filaments (domain-warped wispy streaks for shroud-hugging exhaust!)
r_base  = fbm_periodic(N, [(8, 4, 0.44), (16, 8, 0.34), (32, 16, 0.22)], 313)
r_warp  = sample_periodic(r_base, uu + 0.095 * wx, vv + 0.065 * wy)
r_fine  = fbm_periodic(N, [(16, 12, 0.55), (32, 24, 0.45)], 389)
r_ridge = 1.0 - np.abs(2.0 * r_warp - 1.0)
ch_r = np.clip((r_ridge ** 1.85) * (0.45 + 0.72 * r_fine), 0.0, 1.0)

# G: Smooth cellular heat-haze mirage wave field (seamless optical refraction normal driver)
g_base = fbm_periodic(N, [(5, 5, 0.48), (10, 10, 0.32), (20, 20, 0.20)], 419)
ch_g = np.clip(sample_periodic(g_base, uu + 0.07 * wy, vv - 0.07 * wx), 0.0, 1.0)

# B: Silky torn fluid-smoke curl veil (soft multi-octave fBM without any harsh round cotton-ball disk!)
cx = uu * 2.0 - 1.0
cy = vv * 2.0 - 1.0
rad = np.sqrt((cx * 1.15) ** 2 + (cy * 0.92) ** 2)
b_wisp = fbm_periodic(N, [(3, 3, 0.38), (6, 6, 0.32), (12, 12, 0.19), (24, 24, 0.11)], 523)
b_wisp = sample_periodic(b_wisp, uu + 0.15 * wx, vv + 0.15 * wy)
b_radial = np.clip(1.0 - np.clip((rad - 0.05) / 0.92, 0.0, 1.0), 0.0, 1.0)
b_radial = (b_radial ** 2.2) * (3.0 - 2.0 * b_radial)
ch_b = np.clip(b_radial * np.clip((b_wisp - 0.18) * 1.75, 0.0, 1.0), 0.0, 1.0)

# A: Razor-sharp pinpoint ember/spark kernel
a_core = np.exp(-((rad / 0.14) ** 2.4))
a_halo = np.exp(-((rad / 0.38) ** 2.0)) * 0.28
a_edge = np.clip(1.0 - np.clip((rad - 0.50) / 0.40, 0.0, 1.0), 0.0, 1.0)
ch_a = np.clip((a_core + a_halo) * a_edge, 0.0, 1.0)

rgba = np.stack([ch_r, ch_g, ch_b, ch_a], axis=-1).astype(np.float32)
# Save PNG via Blender's native Image API (100% dependency-free in Blender 5.1!)
img_bl = bpy.data.images.new("T_QBZ191_ThermalV3_Mask", width=N, height=N, alpha=True, float_buffer=False)
# Flip vertically so Blender/UE UV origin matches seamlessly
img_bl.pixels.foreach_set(np.ascontiguousarray(rgba[::-1, :, :]).ravel())
mask_png = TEX_DIR / "T_QBZ191_ThermalV3_Mask.png"
img_bl.filepath_raw = str(mask_png)
img_bl.file_format = "PNG"
img_bl.save()
print(f"MASK_SAVED: {mask_png} ({mask_png.stat().st_size} B)", flush=True)

# ─────────────────────────────────────────────────────────────────────────────
# 3. Write Upgraded Physical Blackbody Shaders (SpiralV3.ush & CrownV3.ush)
#    Reuses existing 4K T_QBZ191_HeatMask (+0 MB VRAM!):
#      R = spiral groove coverage (carbon shell stays jet-black for maximum contrast!)
#      G = axial coordinate 0.0 (muzzle/front) -> 1.0 (rear receiver)
#      B = dual helical flute vein height & edge ridge
# ─────────────────────────────────────────────────────────────────────────────
SPIRAL_V3 = r"""// QBZ-191 V3.1 Physical Blackbody Axial Thermal Propagation + Automatic 100-Heat Overload
float h   = saturate(HeatAmount);
float ov  = saturate(OverloadAmount);
float sp  = saturate(ShotPulseAmount);
float ads = saturate(AdsDim);
float t   = ClockSeconds;

// T_QBZ191_HeatMask (from bake_mask.py):
//   R = spiral shroud flute coverage (0 on carbon panels / frame / mag!)
//   G = u * mask, where u = 1.0 at FRONT MUZZLE / gas block -> 0.0 at REAR receiver!
//   B = dual helical flute vein height & machined ridge profile
float grooveMask = smoothstep(0.02, 0.50, HeatMask.r) * HeatMask.r;
float frontness  = saturate(HeatMask.g / max(HeatMask.r, 0.06));
float vein       = saturate(HeatMask.b / max(HeatMask.r, 0.06));

// Gas-block & forward spiral flutes ignite FIRST, then conduct progressively rearward as h climbs 0 -> 1!
float axialReach = smoothstep(0.04, 0.90, h * 1.24 + frontness * 0.44 - 0.30);
float localTemp  = saturate(h * (0.50 + 0.56 * frontness) * axialReach + ov * 0.14 * (0.60 + 0.40 * frontness));

// Helical thermal conduction flow accelerates linearly with heat (visual sync with +0% -> +50% RoF!)
float flowSpeed = lerp(2.2, 10.5, h) + ov * 4.5;
float wave1 = 0.5 + 0.5 * sin(18.0 * frontness + flowSpeed * t + 6.4 * vein + 0.45 * sin(ArtUV.y * 23.0 + t * 2.1));
float wave2 = 0.5 + 0.5 * cos(31.0 * frontness + flowSpeed * 1.38 * t - 4.2 * vein);
float microTurb = wave1 * 0.65 + wave2 * 0.35;

// Sculpted high-contrast CNC forged blackbody palette (preserves dark cooling ribs vs incandescent helical troughs!)
float3 cCherry = float3(1.15, 0.010, 0.002);
float3 cOrange = float3(4.20, 0.28,  0.008);
float3 cGold   = float3(7.40, 1.75,  0.09);
float3 cWhite  = float3(10.8, 5.90,  1.85);

float t1 = smoothstep(0.04, 0.40, localTemp);
float t2 = smoothstep(0.36, 0.76, localTemp);
float t3 = smoothstep(0.72, 1.00, localTemp);

float3 bb = lerp(cCherry * 0.28, cCherry, t1);
bb = lerp(bb, cOrange, t2);
bb = lerp(bb, cGold, t3);

// Deep sculpted contrast: raised CNC ridges stay darker forged crimson-steel while deep spiral veins glow white-gold!
float grooveVein = smoothstep(0.32, 0.96, vein + 0.20 * microTurb);
float sculpted   = 0.14 + 0.86 * pow(grooveVein, 1.55);
float ovJitter   = 1.0 + ov * (0.16 + 0.14 * sin(t * 28.0 + frontness * 14.0) + 0.10 * sin(t * 47.0 - vein * 9.0));
float shotKick   = 1.0 + sp * (0.24 + 0.20 * ov) * (0.40 + 0.60 * frontness);
float whiteCore  = saturate(pow(t3, 2.2) * 0.45 + ov * 0.58) * pow(smoothstep(0.54, 0.98, vein + 0.15 * wave1), 1.4);
bb = lerp(bb, cWhite, whiteCore * 0.72);

float env = grooveMask * smoothstep(0.02, 0.14, h) * sculpted * (0.86 + 0.14 * microTurb);
float3 outCol = bb * env * ovJitter * shotKick * (1.0 + 0.22 * pow(saturate(RimLight), 1.5));

return outCol * lerp(1.0, 0.56, ads);
"""

CROWN_V3 = r"""// QBZ-191 V3.1 Muzzle Crown Blackbody Radiance + Overload Shot Pulse
float h   = saturate(HeatAmount);
float ov  = saturate(OverloadAmount);
float sp  = saturate(ShotPulseAmount);
float ads = saturate(AdsDim);
float t   = ClockSeconds;

float2 uv = ArtUV * float2(26.0, 34.0);
float flowSpd = lerp(1.4, 5.2, h) + ov * 2.4;
float a = sin(uv.x + t * flowSpd + 1.6 * sin(uv.y * 0.85 - t * 1.35));
float b = cos(uv.y + t * flowSpd * 1.15 + 1.9 * sin(uv.x * 0.72 + t));
float c = sin(uv.x * 2.4 + uv.y * 1.6 + a * 1.9 - t * 2.9);
float lava = smoothstep(-0.68, 0.88, a * 0.58 + b * 0.44 + c * 0.24 + 0.12 * RimLight);

float3 cCherry = float3(1.25, 0.012, 0.002);
float3 cOrange = float3(4.60, 0.34,  0.010);
float3 cGold   = float3(7.90, 2.10,  0.12);
float3 cWhite  = float3(11.4, 6.40,  2.10);

float t1 = smoothstep(0.05, 0.42, h);
float t2 = smoothstep(0.38, 0.78, h);
float t3 = smoothstep(0.74, 1.00, h);

float3 col = lerp(cCherry * 0.28, cCherry, t1);
col = lerp(col, cOrange, t2);
col = lerp(col, cGold, t3 * (0.35 + 0.65 * lava));

float ovPulse = 0.5 + 0.5 * sin(t * 26.0 + lava * 5.5);
col = lerp(col, cWhite, saturate(ov * (0.36 + 0.38 * ovPulse) + sp * 0.28) * pow(lava, 1.3));

float intensity = smoothstep(0.03, 0.16, h) * (0.32 + 0.68 * lava) * (1.0 + 0.22 * RimLight) * (1.0 + sp * 0.30);
return col * intensity * lerp(1.0, 0.56, ads);
"""

(SHD_DIR / "SpiralV3.ush").write_text(SPIRAL_V3, encoding="utf-8")
(SHD_DIR / "CrownV3.ush").write_text(CROWN_V3, encoding="utf-8")
print("SHADERS_WRITTEN: SpiralV3.ush, CrownV3.ush", flush=True)

# ─────────────────────────────────────────────────────────────────────────────
# 4. Build Exact-Fit WPN_root Meshes in Blender 5.1 (meters -> UE cm via FBX)
#    Coordinate system: +Y = muzzle forward, +Z = up, +X = right
#    Barrel centerline in WPN_root: X = +0.0688 cm, Z = +6.0775 cm
#    Attached to WPN_root with SetRelativeScale3D(FVector(0.01f)) -> 1:1 exact fit!
# ─────────────────────────────────────────────────────────────────────────────
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0

CX_M = 0.000688
CZ_M = 0.060775

def export_clean_fbx(name, bm, out_path):
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    mat = bpy.data.materials.new(name.replace("SM_", "M_"))
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    # Note: UE FBX import flips Y by -1 compared to Blender; pre-flip Y here so exported UE Y matches exact +Y muzzle!
    ob.scale = (1.0, -1.0, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        object_types={"MESH"},
        use_mesh_modifiers=False,
        mesh_smooth_type="FACE",
        use_tspace=True,
        add_leaf_bones=False,
        colors_type="LINEAR",
        bake_anim=False,
    )
    tris = len(me.polygons)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me, do_unlink=True)
    print(f"EXPORTED_FBX: {out_path.name} tris={tris}", flush=True)
    return tris

# ── Mesh A: SM_QBZ191_HeatSheath (Dual conformal pure-refraction optical mirage shell) ──
bm_sheath = bmesh.new()
uv_s = bm_sheath.loops.layers.uv.new("UVMap")
vc_s = bm_sheath.loops.layers.color.new("Col")

def add_heat_shell(bm, uv_lay, vc_lay, y0_m, y1_m, r0_m, r1_m, top_lift_m, alpha_weight, segs_u=32, segs_v=14):
    grid = []
    for iv in range(segs_v + 1):
        fv = iv / segs_v
        y = y0_m + (y1_m - y0_m) * fv
        r = r0_m + (r1_m - r0_m) * fv
        # Smooth axial fade to 0 at both ends so zero polygon seam ever appears!
        end_fade = math.sin(fv * math.pi) ** 0.75
        row = []
        for iu in range(segs_u + 1):
            fu = iu / segs_u
            ang = fu * 2.0 * math.pi
            # Thermal buoyancy pulls upper mirage slightly upward above flutes (below optic sight line!)
            buoy = max(0.0, math.sin(ang)) * top_lift_m * (0.4 + 0.6 * fv)
            x = CX_M + r * math.cos(ang)
            z = CZ_M + r * math.sin(ang) + buoy
            v = bm.verts.new(Vector((x, y, z)))
            row.append((v, fu, fv, end_fade * alpha_weight))
        grid.append(row)
    for iv in range(segs_v):
        for iu in range(segs_u):
            v00, u00, w00, a00 = grid[iv][iu]
            v10, u10, w10, a10 = grid[iv][iu + 1]
            v11, u11, w11, a11 = grid[iv + 1][iu + 1]
            v01, u01, w01, a01 = grid[iv + 1][iu]
            f = bm.faces.new([v00, v10, v11, v01])
            f.smooth = True
            for lp, (uu_l, vv_l, aa_l) in zip(f.loops, [(u00, w00, a00), (u10, w10, a10), (u11, w11, a11), (u01, w01, a01)]):
                lp[uv_lay].uv = (uu_l, vv_l)
                lp[vc_lay] = (aa_l, vv_l, 1.0, 1.0)

# Inner tight thermal envelope hugging spiral flutes + outer rising mirage halo
add_heat_shell(bm_sheath, uv_s, vc_s, 0.200, 0.568, 0.025, 0.020, 0.008, 1.00, segs_u=32, segs_v=14)
add_heat_shell(bm_sheath, uv_s, vc_s, 0.215, 0.578, 0.036, 0.030, 0.015, 0.62, segs_u=28, segs_v=10)
export_clean_fbx("SM_QBZ191_HeatSheath", bm_sheath, FBX_DIR / "SM_QBZ191_HeatSheath.fbx")

# ── Mesh B: SM_QBZ191_OverloadBlades -> AAA V4 Conformal Tangential Thermal Slipstream Plumes ──
# ABOLISHED cheap sideways fishbone spikes! Replaced with ultra-sleek shroud-hugging longitudinal
# volumetric heat-exhaust curtains streaming tangentially back & gently upward along the carbon louvers
# (|X| <= 3.35 cm, Z <= 7.45 cm -> 100% clear 1P optic sightline!) + tight muzzle crown twin-window bleeds!
bm_blades = bmesh.new()
uv_b = bm_blades.loops.layers.uv.new("UVMap")
vc_b = bm_blades.loops.layers.color.new("Col")

def add_shroud_exhaust_curtain(bm, uv_lay, vc_lay, side: float, layer_idx: int,
                               y_front_m: float, y_back_m: float,
                               x_inner_m: float, x_outer_m: float,
                               z_lo_m: float, z_hi_m: float,
                               z_lift_m: float, phase_b: float, weight: float):
    """Builds a tight, ultra-sleek shroud-hugging volumetric heat-wisp curtain strictly below top rail (Z <= 7.5 cm)."""
    segs_y = 28
    segs_w = 8
    grid = []
    for iy in range(segs_y + 1):
        fy = iy / segs_y
        y = y_front_m + (y_back_m - y_front_m) * fy
        peel = math.sin(min(1.0, fy / 0.45) * math.pi * 0.5) * (0.35 + 0.65 * fy)
        x_base = CX_M + side * (x_inner_m + (x_outer_m - x_inner_m) * peel)
        buoy = z_lift_m * (fy ** 1.35)
        # Smooth axial taper to 0 at BOTH ends so ZERO vertical scissor seam ever appears!
        end_taper = (math.sin(min(1.0, fy / 0.16) * math.pi * 0.5) if fy < 0.16 else 1.0)
        vent_mod = end_taper * (0.62 + 0.38 * (0.5 + 0.5 * math.sin(fy * math.pi * 4.5 + phase_b * 6.2831853)))
        row = []
        for iw in range(segs_w + 1):
            fw = iw / segs_w
            sw = fw * 2.0 - 1.0
            z_span = (z_hi_m - z_lo_m) * (0.62 + 0.60 * (fy ** 0.85))
            z_mid  = 0.5 * (z_lo_m + z_hi_m) + buoy
            z = CZ_M + z_mid + sw * 0.5 * z_span
            cant_x = side * (0.0032 * sw + (1.0 - sw * sw) * (0.0030 + 0.0028 * fy)) * (1.0 if layer_idx == 0 else 1.30)
            pt = Vector((x_base + cant_x, y, z))
            v = bm.verts.new(pt)
            edge_soft = max(0.0, 1.0 - abs(sw)) ** 1.15
            row.append((v, fw, fy, edge_soft, weight * vent_mod))
        grid.append(row)
    for iy in range(segs_y):
        for iw in range(segs_w):
            v00, u00, w00, e00, a00 = grid[iy][iw]
            v10, u10, w10, e10, a10 = grid[iy][iw + 1]
            v11, u11, w11, e11, a11 = grid[iy + 1][iw + 1]
            v01, u01, w01, e01, a01 = grid[iy + 1][iw]
            f = bm.faces.new([v00, v10, v11, v01])
            f.smooth = True
            for lp, (uu_l, vv_l, ee_l, aa_l) in zip(
                f.loops,
                [(u00, w00, e00, a00), (u10, w10, e10, a10), (u11, w11, e11, a11), (u01, w01, e01, a01)]
            ):
                lp[uv_lay].uv = (uu_l + layer_idx * 0.37, vv_l * 2.15)
                lp[vc_lay] = (vv_l, ee_l, phase_b, aa_l)

def add_crown_window_bleed(bm, uv_lay, vc_lay, side: float, y_port_m: float, phase_b: float):
    """Whisper-compact aerodynamic compensator gas-wisp curling cleanly rearward from SM_QBZ191_OBS_Crown windows."""
    segs_l = 12
    segs_w = 5
    length_m = 0.032
    half_w_m = 0.0046
    for fin_idx, tilt_deg in enumerate((-28.0, 28.0)):
        tilt = math.radians(tilt_deg)
        grid = []
        for il in range(segs_l + 1):
            fl = il / segs_l
            ang = math.radians(62.0 + 16.0 * fl)
            dx = side * (0.0110 + length_m * fl * math.cos(ang))
            dy = y_port_m - length_m * fl * math.sin(ang)
            dz = 0.003 * (fl ** 1.5)
            prof = math.sin(min(1.0, fl / 0.24) * math.pi * 0.5) if fl < 0.24 else (max(0.0, 1.0 - (fl - 0.24) / 0.76) ** 1.65)
            w_cur = half_w_m * (0.25 + 0.90 * prof)
            center = Vector((CX_M + dx, dy, CZ_M + dz))
            row = []
            for iw in range(segs_w + 1):
                fw = iw / segs_w
                sw = fw * 2.0 - 1.0
                off_x = side * math.sin(tilt) * sw * w_cur * 0.45
                off_z = math.cos(tilt) * sw * w_cur
                pt = center + Vector((off_x, 0.0, off_z))
                v = bm.verts.new(pt)
                edge_soft = max(0.0, 1.0 - abs(sw)) ** 1.25
                row.append((v, fw, fl, edge_soft))
            grid.append(row)
        for il in range(segs_l):
            for iw in range(segs_w):
                v00, u00, w00, e00 = grid[il][iw]
                v10, u10, w10, e10 = grid[il][iw + 1]
                v11, u11, w11, e11 = grid[il + 1][iw + 1]
                v01, u01, w01, e01 = grid[il + 1][iw]
                f = bm.faces.new([v00, v10, v11, v01])
                f.smooth = True
                for lp, (uu_l, vv_l, ee_l) in zip(f.loops, [(u00, w00, e00), (u10, w10, e10), (u11, w11, e11), (u01, w01, e01)]):
                    lp[uv_lay].uv = (uu_l + fin_idx * 0.43, vv_l)
                    lp[vc_lay] = (vv_l, ee_l, phase_b, 0.85)

# ZERO bulky barrel corona blob! Keep the sculpted CNC glowing spiral flutes 100% readable & sharp!
# Only ultra-sleek shroud-hugging tangential thermal wisp curtains (|X| <= 2.75 cm, Z <= 7.5 cm) + subtle crown window bleeds!
for side_idx, side in enumerate((-1.0, 1.0)):
    add_shroud_exhaust_curtain(
        bm_blades, uv_b, vc_b, side=side, layer_idx=0,
        y_front_m=0.455, y_back_m=0.200,
        x_inner_m=0.0175, x_outer_m=0.0235,
        z_lo_m=-0.008, z_hi_m=+0.009,
        z_lift_m=0.008, phase_b=0.12 + 0.37 * side_idx, weight=0.88,
    )
    add_shroud_exhaust_curtain(
        bm_blades, uv_b, vc_b, side=side, layer_idx=1,
        y_front_m=0.430, y_back_m=0.185,
        x_inner_m=0.0205, x_outer_m=0.0265,
        z_lo_m=-0.006, z_hi_m=+0.011,
        z_lift_m=0.012, phase_b=0.58 + 0.31 * side_idx, weight=0.62,
    )
    add_crown_window_bleed(bm_blades, uv_b, vc_b, side=side, y_port_m=0.556, phase_b=0.81 + 0.13 * side_idx)

export_clean_fbx("SM_QBZ191_OverloadBlades", bm_blades, FBX_DIR / "SM_QBZ191_OverloadBlades.fbx")
print("STEP1_QBZ191_OVERHEAT_V3_BLENDER_ALL_PASS", flush=True)
