r"""AKM FireLance Realistic Spiral Flame V4 — Phase 1 (Blender 5.1 Background):
  Strictly VFX-only (ZERO modifications to any AKM gun/rotor/weapon models!).

  V4 Realistic & Delicate Long-Afterglow Upgrade:
    1. Re-synthesizes 1024x1024 seamless 4-channel high-frequency turbulent flame texture:
         R: Sharp anisotropic 4-octave domain-warped aerodynamic fire filaments (fine jet striations)
         G: Multi-octave turbulent curl breakup & flame tongue erosion field (organic tearing on cool-down)
         B: Ultra-delicate optically-feathered pressure shock wave (replaces thick bright hoops!)
         A: Soft organic starburst flash nucleus
    2. Builds 4 Non-Nanite zero-collision turbulent flame StaticMeshes with VertexColor RGBA metadata:
         - SM_AKM_FireLance_MachCone:
             Non-uniform decelerating pitch (tight furnace twist -> straightening licking tips),
             4 staggered asymmetric primary streams + 6 gossamer outer tendrils + slender organic
             perturbed core spine + inner translucent flame haze veil (eliminates regular "rope" look!).
         - SM_AKM_FireLance_RefractSheath:
             Whisper-thin aerodynamic optical heat-shroud.
         - SM_AKM_FireLance_JetPlume:
             3P/Mounted twin furnace turbulent helical exhausts (1.58 m).
         - SM_AKM_FireLance_Breakthrough:
             4.0 m realistic armor-piercing thermite/molten jet eruption — tight high-pressure core
             only in 0..2.2 m (NO straight 4 m neon light-rod!), transitioning into billowing
             turbulent staggered flame tongues & expanding vapor cloud!

Run:
  "E:\Program Files\Blender Foundation\Blender 5.1\blender.exe" --background --factory-startup --python-exit-code 1 ^
    --python "D:\FPS3D\FPSGAME\Tools\Weapons\AKMFireLanceKineticV2_20261225\step1_build_spiral_flame_v4_blender.py"
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector
import numpy as np

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMFireLanceKineticV2_20261225\SpiralFlameV4_20261227")
FBX_DIR  = PROD_DIR / "FBX"
TEX_DIR  = PROD_DIR / "Textures"
for d in (PROD_DIR, FBX_DIR, TEX_DIR):
    d.mkdir(parents=True, exist_ok=True)


# ─────────────────────────────────────────────────────────────────────────────
# 1) Periodic Seamless 1024x1024 High-Frequency Realistic Flame Texture
# ─────────────────────────────────────────────────────────────────────────────
def periodic_value_noise(u_grid, v_grid, pu: int, pv: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    tbl = rng.random((pv, pu), dtype=np.float32)
    x = (u_grid * pu) % pu
    y = (v_grid * pv) % pv
    x0 = np.floor(x).astype(np.int32)
    y0 = np.floor(y).astype(np.int32)
    x1 = (x0 + 1) % pu
    y1 = (y0 + 1) % pv
    fx = x - x0
    fy = y - y0
    # Quintic smoothstep for C2 continuous fluid derivatives
    sx = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
    sy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)
    n00 = tbl[y0, x0]
    n10 = tbl[y0, x1]
    n01 = tbl[y1, x0]
    n11 = tbl[y1, x1]
    nx0 = n00 * (1.0 - sx) + n10 * sx
    nx1 = n01 * (1.0 - sx) + n11 * sx
    return nx0 * (1.0 - sy) + nx1 * sy


def periodic_fbm(u_grid, v_grid, base_pu: int, base_pv: int, octaves: int, seed: int, ridged: bool = False) -> np.ndarray:
    acc = np.zeros_like(u_grid, dtype=np.float32)
    amp = 0.5
    norm = 0.0
    pu, pv = base_pu, base_pv
    for i in range(octaves):
        n = periodic_value_noise(u_grid, v_grid, pu, pv, seed + i * 131)
        if ridged:
            n = 1.0 - np.abs(2.0 * n - 1.0)
            n = n * n
        acc += n * amp
        norm += amp
        amp *= 0.52
        pu *= 2
        pv *= 2
    return acc / max(norm, 1e-6)


def build_v4_flame_mask_texture(out_png: Path):
    res = 1024
    lin = np.linspace(0.0, 1.0, res, endpoint=False, dtype=np.float32)
    u_g, v_g = np.meshgrid(lin, lin)

    # Second-order periodic domain warp (simulates turbulent supersonic shear eddies)
    wx1 = periodic_fbm(u_g, v_g, 6, 4, 4, 101) - 0.5
    wy1 = periodic_fbm(u_g, v_g, 6, 4, 4, 211) - 0.5
    u1 = (u_g + wx1 * 0.14) % 1.0
    v1 = (v_g + wy1 * 0.10) % 1.0

    wx2 = periodic_fbm(u1, v1, 14, 8, 3, 307) - 0.5
    wy2 = periodic_fbm(u1, v1, 14, 8, 3, 409) - 0.5
    u2 = (u1 + wx2 * 0.085) % 1.0
    v2 = (v1 + wy2 * 0.065) % 1.0

    # Channel R: High-frequency silky anisotropic flame filaments (fine sharp jet striations!)
    fil_coarse = periodic_fbm(u2, v2, 12, 4, 4, 503, ridged=True)
    fil_fine   = periodic_fbm(u2, v2, 28, 9, 4, 617, ridged=True)
    ch_r = np.clip((fil_coarse * 0.56 + fil_fine * 0.62) ** 1.18, 0.0, 1.0)

    # Channel G: Multi-scale billowing flame tongue breakup & cool-down dissolution mask
    tng_macro = periodic_fbm(u1, v1, 7, 5, 4, 733, ridged=False)
    tng_micro = periodic_fbm(u2, v2, 18, 12, 4, 857, ridged=True)
    ch_g = np.clip((tng_macro * 0.68 + tng_micro * 0.44 - 0.08) * 1.18, 0.0, 1.0)

    # Channel B: Ultra-delicate turbulent optical pressure-wave ring (polar coordinates, NO thick hoop!)
    px = u_g * 2.0 - 1.0
    py = v_g * 2.0 - 1.0
    r = np.sqrt(px * px + py * py)
    ang = (np.arctan2(py, px) / (2.0 * math.pi)) % 1.0
    ring_n1 = periodic_fbm(ang, np.clip(r * 1.5, 0.0, 0.999), 12, 4, 3, 919) - 0.5
    ring_n2 = periodic_fbm(ang, np.clip(r * 2.4, 0.0, 0.999), 24, 6, 3, 977) - 0.5
    r_warp = r + ring_n1 * 0.048 + ring_n2 * 0.022
    # Razor-thin feathery pressure crest at r ~ 0.74 with soft inward optical trail
    crest = np.exp(-((r_warp - 0.74) / 0.042) ** 2)
    wake  = np.exp(-((r_warp - 0.65) / 0.11) ** 2) * 0.36
    outer_clip = np.clip((0.94 - r) / 0.10, 0.0, 1.0) * np.clip((r - 0.25) / 0.16, 0.0, 1.0)
    ch_b = np.clip((crest + wake) * (0.65 + 0.55 * (ring_n2 + 0.5)) * outer_clip, 0.0, 1.0)

    # Channel A: Tight organic starburst impact core
    core_g = np.exp(-(r * r) * 8.5)
    corona = np.exp(-r * 3.8) * (0.55 + 0.60 * periodic_fbm(ang, np.clip(r, 0.0, 0.999), 14, 4, 3, 1061))
    ch_a = np.clip((core_g * 0.85 + corona * 0.45) * np.clip((0.95 - r) / 0.18, 0.0, 1.0), 0.0, 1.0)

    # Save via Blender's native PNG writer (exact RGBA linear 8-bit)
    rgba = np.stack([ch_r, ch_g, ch_b, ch_a], axis=-1).astype(np.float32)
    img = bpy.data.images.new("T_AKM_FireLance_MachMask_V4", width=res, height=res, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    # Flip Y so Blender image row 0 aligns cleanly with UV V=0
    img.pixels.foreach_set(rgba[::-1].ravel())
    img.filepath_raw = str(out_png)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    print(f"TEXTURE_GENERATED: {out_png} ({out_png.stat().st_size:,} B)", flush=True)


# ─────────────────────────────────────────────────────────────────────────────
# 2) Organic Turbulent Flame Mesh Builders
# ─────────────────────────────────────────────────────────────────────────────
def add_organic_shell(
    bm, uv_lay, col_lay,
    profile_fn,
    segs_u: int = 26,
    segs_v: int = 26,
    uv_u_tile: float = 2.0,
    uv_v_tile: float = 2.6,
    twist_rad: float = 2.2 * 2.0 * math.pi,
    twist_pow: float = 0.82,
    flute_amp: float = 0.16,
    flute_lobes: int = 3,
    wobble_amp: float = 0.0,
    layer_id: float = 1.0,
    phase_id: float = 0.0,
):
    """Build an organic asymmetrically-fluted & center-perturbed turbulent flame shell along +X."""
    grid = []
    for iv in range(segs_v + 1):
        s = iv / float(segs_v)
        x, r_base = profile_fn(s)
        # Subtle organic axis undulation so flame core NEVER reads like a rigid straight pipe!
        w_env = math.sin(s * math.pi) * (s ** 0.55)
        cy = wobble_amp * w_env * math.sin(s * 9.5 + phase_id * 6.283)
        cz = wobble_amp * w_env * math.cos(s * 12.2 - phase_id * 4.712)
        row = []
        for iu in range(segs_u + 1):
            fu = iu / float(segs_u)
            ang = fu * 2.0 * math.pi + (s ** twist_pow) * twist_rad
            f1 = math.sin(fu * flute_lobes * 2.0 * math.pi + s * 3.2)
            f2 = 0.52 * math.cos(fu * (flute_lobes + 2) * 2.0 * math.pi - s * 5.8)
            flute = 1.0 + flute_amp * (f1 + f2) * math.sin(s * math.pi)
            r = max(0.0005, r_base * flute)
            v = bm.verts.new(Vector((x, cy + r * math.cos(ang), cz + r * math.sin(ang))))
            row.append((v, fu * uv_u_tile, s * uv_v_tile, (layer_id, s, 1.0, phase_id)))
        grid.append(row)

    for iv in range(segs_v):
        for iu in range(segs_u):
            v00, u00, w00, c00 = grid[iv][iu]
            v10, u10, w10, c10 = grid[iv][iu + 1]
            v11, u11, w11, c11 = grid[iv + 1][iu + 1]
            v01, u01, w01, c01 = grid[iv + 1][iu]
            f = bm.faces.new([v00, v10, v11, v01])
            f.smooth = True
            for lp, (uu, vv, cc) in zip(f.loops, [(u00, w00, c00), (u10, w10, c10), (u11, w11, c11), (u01, w01, c01)]):
                lp[uv_lay].uv = (uu, vv)
                lp[col_lay] = cc


def add_turbulent_flame_ribbon(
    bm, uv_lay, col_lay,
    helix_fn,
    segs_s: int = 60,
    segs_w: int = 4,
    uv_v_tile: float = 3.8,
    cup_depth_ratio: float = 0.24,
    flare_tilt_rad: float = 0.28,
    layer_id: float = 0.65,
    phase_id: float = 0.0,
):
    """Build a non-uniform, organically-undulating 3D curved flame tongue ribbon along +X."""
    samples = []
    for iv in range(segs_s + 1):
        s = iv / float(segs_s)
        x, r, th, hw = helix_fn(s)
        pos = Vector((x, r * math.cos(th), r * math.sin(th)))
        rad_dir = Vector((0.0, math.cos(th), math.sin(th))).normalized()
        samples.append((s, pos, rad_dir, hw))

    grid = []
    for iv in range(segs_s + 1):
        s, pos, rad_dir, hw = samples[iv]
        p_prev = samples[max(0, iv - 1)][1]
        p_next = samples[min(segs_s, iv + 1)][1]
        tang = (p_next - p_prev)
        tang = Vector((1.0, 0.0, 0.0)) if tang.length < 1e-6 else tang.normalized()

        side = tang.cross(rad_dir)
        side = Vector((0.0, 1.0, 0.0)) if side.length < 1e-6 else side.normalized()
        out_n = side.cross(tang).normalized()
        if out_n.dot(rad_dir) < 0.0:
            out_n = -out_n
            side = -side

        # Dynamic slight roll flutter along ribbon so ribbons never look like stamped flat strips
        local_tilt = flare_tilt_rad + 0.16 * math.sin(s * 11.0 + phase_id * 6.283)
        w_axis = (side * math.cos(local_tilt) + out_n * math.sin(local_tilt)).normalized()
        n_axis = out_n

        row = []
        for iw in range(segs_w + 1):
            fw = iw / float(segs_w)
            lat = fw * 2.0 - 1.0
            cup = (1.0 - lat * lat) * (hw * cup_depth_ratio)
            edge_w = math.sin(fw * math.pi)
            p = pos + w_axis * (lat * hw) + n_axis * cup
            v = bm.verts.new(p)
            row.append((v, fw, s * uv_v_tile, (layer_id, s, edge_w, phase_id)))
        grid.append(row)

    for iv in range(segs_s):
        for iw in range(segs_w):
            v00, u00, w00, c00 = grid[iv][iw]
            v10, u10, w10, c10 = grid[iv][iw + 1]
            v11, u11, w11, c11 = grid[iv + 1][iw + 1]
            v01, u01, w01, c01 = grid[iv + 1][iw]
            f = bm.faces.new([v00, v10, v11, v01])
            f.smooth = True
            for lp, (uu, vv, cc) in zip(f.loops, [(u00, w00, c00), (u10, w10, c10), (u11, w11, c11), (u01, w01, c01)]):
                lp[uv_lay].uv = (uu, vv)
                lp[col_lay] = cc


def export_fbx(scene, name: str, bm, out_path: Path) -> dict:
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials.new(name.replace("SM_", "M_")))
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="X",
        axis_up="Z",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        global_scale=1.0,
        bake_anim=False,
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_tspace=True,
        add_leaf_bones=False,
        colors_type="LINEAR",
    )
    tris = len(me.polygons)
    bb = [Vector(c) for c in ob.bound_box]
    bmin = [round(min(v[i] for v in bb) * 100.0, 2) for i in range(3)]
    bmax = [round(max(v[i] for v in bb) * 100.0, 2) for i in range(3)]
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    info = {"name": name, "tris": tris, "bounds_cm_min": bmin, "bounds_cm_max": bmax, "fbx": str(out_path)}
    print("MESH_EXPORTED:", json.dumps(info), flush=True)
    return info


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    # 1) Generate upgraded 1K high-frequency turbulent flame texture
    tex_path = TEX_DIR / "T_AKM_FireLance_MachMask.png"
    build_v4_flame_mask_texture(tex_path)

    meshes_info = {}

    # ─────────────────────────────────────────────────────────────────────────
    # A) SM_AKM_FireLance_MachCone (V4: Realistic Decelerating-Pitch Turbulent Spiral Jet!)
    #    - Breaks regular compass-circle ribbon symmetry!
    #    - Tight furnace twist at collar -> straightening high-velocity licking flame tongues at tip
    #    - 1P clear of +6.69 cm iron sights (outer radius <= 4.35 cm)
    # ─────────────────────────────────────────────────────────────────────────
    bm_mach = bmesh.new()
    uv_mach = bm_mach.loops.layers.uv.new("UVMap")
    vc_mach = bm_mach.loops.layers.color.new("Col")

    # L1: Ultra-slender organic pressurized flame core (r_max = 0.92 cm -> razor 0.06 cm tip!)
    def mach_spine(s):
        x = -0.022 + 0.398 * s
        belly = math.sin(min(1.0, s * 1.35) * math.pi)
        r = 0.0076 * ((1.0 - s) ** 1.18) + 0.0044 * belly * ((1.0 - s) ** 0.85) + 0.0006
        return x, r
    add_organic_shell(
        bm_mach, uv_mach, vc_mach, mach_spine,
        segs_u=22, segs_v=24, uv_u_tile=1.8, uv_v_tile=3.0,
        twist_rad=2.4 * 2.0 * math.pi, twist_pow=0.78,
        flute_amp=0.22, flute_lobes=3, wobble_amp=0.0024, layer_id=1.0, phase_id=0.0,
    )

    # L4: Translucent inner volumetric flame vapor core (lush glowing fire body, zero solid shell!)
    def mach_veil(s):
        x = -0.088 + 0.435 * s
        r = 0.0018 + 0.0265 * ((1.0 - s) ** 0.86) * (0.76 + 0.32 * math.sin(min(1.0, s * 1.25) * math.pi))
        return x, r
    add_organic_shell(
        bm_mach, uv_mach, vc_mach, mach_veil,
        segs_u=24, segs_v=20, uv_u_tile=2.2, uv_v_tile=2.6,
        twist_rad=1.6 * 2.0 * math.pi, twist_pow=0.76,
        flute_amp=0.14, flute_lobes=4, wobble_amp=0.0032, layer_id=0.08, phase_id=0.47,
    )

    # L2: 4 Asymmetric Non-Uniform Primary Flame Streams (decelerating pitch s^0.78 -> wild realistic tongues!)
    prim_specs = [
        (-0.118, 0.376, 0.00, 2.35, 0.0295, 0.0094, 0.09),
        (-0.104, 0.348, 1.48, 2.05, 0.0315, 0.0086, 0.34),
        (-0.126, 0.388, 3.22, 2.55, 0.0275, 0.0082, 0.61),
        (-0.095, 0.330, 4.74, 1.90, 0.0305, 0.0090, 0.85),
    ]
    for x0, x1, th0, turns, r0, hw_pk, ph in prim_specs:
        def prim_helix(s, x0=x0, x1=x1, th0=th0, turns=turns, r0=r0, hw_pk=hw_pk, ph=ph):
            x = x0 + (x1 - x0) * s
            collar = math.exp(-((s - 0.22) / 0.19) ** 2) * 0.0072
            flutter = 0.0024 * math.sin(s * 13.5 + ph * 6.283) * math.sin(s * math.pi)
            r = max(0.0012, 0.0014 + r0 * ((1.0 - s) ** 0.94) + collar + flutter)
            # Decelerating pitch: rapid swirl out of collar -> straightens into sleek licking flame jet!
            th = th0 + turns * 2.0 * math.pi * (s ** 0.78) + 0.18 * math.sin(s * 8.0 + ph * 6.283)
            hw = (0.0028 + hw_pk * math.sin(min(1.0, s * 1.15) * math.pi)) * ((1.0 - s * 0.90) ** 0.56) + 0.0009
            return x, r, th, hw
        add_turbulent_flame_ribbon(
            bm_mach, uv_mach, vc_mach, prim_helix,
            segs_s=62, segs_w=4, uv_v_tile=4.4, cup_depth_ratio=0.24,
            flare_tilt_rad=0.26, layer_id=0.65, phase_id=ph,
        )

    # L3: 6 Gossamer Staggered Outer Filigree Flame Tendrils (r <= 4.35 cm -> 100% iron-sight clear!)
    wisp_specs = [
        (-0.145, 0.235, 0.42, 1.35, 0.0395, 0.0050, 0.13),
        (-0.132, 0.285, 1.56, 1.65, 0.0410, 0.0046, 0.29),
        (-0.150, 0.215, 2.58, 1.25, 0.0380, 0.0052, 0.46),
        (-0.120, 0.305, 3.74, 1.85, 0.0405, 0.0044, 0.63),
        (-0.138, 0.255, 4.68, 1.48, 0.0390, 0.0048, 0.79),
        (-0.112, 0.270, 5.72, 1.58, 0.0375, 0.0045, 0.94),
    ]
    for x0, x1, th0, turns, r0, hw_pk, ph in wisp_specs:
        def outer_wisp(s, x0=x0, x1=x1, th0=th0, turns=turns, r0=r0, hw_pk=hw_pk, ph=ph):
            x = x0 + (x1 - x0) * s
            flutter = 0.0028 * math.cos(s * 11.5 - ph * 6.283) * math.sin(s * math.pi)
            r = max(0.0025, 0.0038 + r0 * ((1.0 - s) ** 0.80) * (0.76 + 0.26 * math.sin(s * math.pi)) + flutter)
            th = th0 + turns * 2.0 * math.pi * (s ** 0.76)
            hw = (0.0018 + hw_pk * math.sin(s * math.pi)) * ((1.0 - s * 0.86) ** 0.48) + 0.0008
            return x, r, th, hw
        add_turbulent_flame_ribbon(
            bm_mach, uv_mach, vc_mach, outer_wisp,
            segs_s=44, segs_w=3, uv_v_tile=3.6, cup_depth_ratio=0.18,
            flare_tilt_rad=0.40, layer_id=0.28, phase_id=ph,
        )

    meshes_info["SM_AKM_FireLance_MachCone"] = export_fbx(
        scene, "SM_AKM_FireLance_MachCone", bm_mach, FBX_DIR / "SM_AKM_FireLance_MachCone.fbx"
    )

    # ─────────────────────────────────────────────────────────────────────────
    # B) SM_AKM_FireLance_RefractSheath (Whisper-Thin Aerodynamic Heat Shroud)
    # ─────────────────────────────────────────────────────────────────────────
    bm_ref = bmesh.new()
    uv_ref = bm_ref.loops.layers.uv.new("UVMap")
    vc_ref = bm_ref.loops.layers.color.new("Col")
    def refract_shroud(s):
        x = -0.15 + 0.56 * s
        r = 0.006 + 0.054 * ((1.0 - s) ** 0.74) * (0.86 + 0.16 * math.sin(s * math.pi))
        return x, r
    add_organic_shell(
        bm_ref, uv_ref, vc_ref, refract_shroud,
        segs_u=26, segs_v=14, uv_u_tile=1.5, uv_v_tile=1.8,
        twist_rad=1.1 * 2.0 * math.pi, twist_pow=0.85,
        flute_amp=0.04, flute_lobes=3, wobble_amp=0.002, layer_id=0.5, phase_id=0.0,
    )
    meshes_info["SM_AKM_FireLance_RefractSheath"] = export_fbx(
        scene, "SM_AKM_FireLance_RefractSheath", bm_ref, FBX_DIR / "SM_AKM_FireLance_RefractSheath.fbx"
    )

    # ─────────────────────────────────────────────────────────────────────────
    # C) SM_AKM_FireLance_JetPlume (3P/Horse Twin Turbulent Afterburner Jets, 1.58 m)
    # ─────────────────────────────────────────────────────────────────────────
    bm_jet = bmesh.new()
    uv_jet = bm_jet.loops.layers.uv.new("UVMap")
    vc_jet = bm_jet.loops.layers.color.new("Col")
    def jet_spine(s):
        x = 0.00 + 1.15 * s
        r = 0.020 * ((1.0 - s) ** 0.90) + 0.020 * math.sin(min(1.0, s * 1.25) * math.pi) * (1.0 - 0.62 * s)
        return x, max(0.0035, r)
    add_organic_shell(
        bm_jet, uv_jet, vc_jet, jet_spine,
        segs_u=20, segs_v=20, uv_u_tile=1.6, uv_v_tile=2.8,
        twist_rad=1.8 * 2.0 * math.pi, twist_pow=0.78,
        flute_amp=0.18, flute_lobes=3, wobble_amp=0.012, layer_id=1.0, phase_id=0.0,
    )
    def jet_veil(s):
        x = 0.01 + 1.38 * s
        r = 0.030 + 0.072 * math.sin(min(1.0, s * 1.08) * math.pi * 0.85) * (1.0 - 0.56 * s)
        return x, max(0.008, r)
    add_organic_shell(
        bm_jet, uv_jet, vc_jet, jet_veil,
        segs_u=20, segs_v=16, uv_u_tile=2.0, uv_v_tile=2.4,
        twist_rad=1.4 * 2.0 * math.pi, twist_pow=0.76,
        flute_amp=0.14, flute_lobes=4, wobble_amp=0.018, layer_id=0.08, phase_id=0.5,
    )
    for idx in range(4):
        th0 = idx * (0.5 * math.pi) + (idx % 2) * 0.22
        ph  = 0.11 + idx * 0.23
        turns = 1.85 + (idx % 2) * 0.42
        def jet_prim(s, th0=th0, turns=turns, ph=ph):
            x = 0.01 + (1.42 + (idx % 3) * 0.08) * s
            r = 0.028 + 0.078 * math.sin(min(1.0, s * 1.06) * math.pi * 0.85) * (1.0 - 0.50 * s) + 0.010 * math.sin(s * 10.0 + ph * 6.283) * s
            th = th0 + turns * 2.0 * math.pi * (s ** 0.78)
            hw = (0.013 + 0.028 * math.sin(s * math.pi)) * (1.0 - 0.54 * s) + 0.005
            return x, max(0.008, r), th, hw
        add_turbulent_flame_ribbon(
            bm_jet, uv_jet, vc_jet, jet_prim,
            segs_s=46, segs_w=4, uv_v_tile=3.8, cup_depth_ratio=0.22,
            flare_tilt_rad=0.28, layer_id=0.65, phase_id=ph,
        )
    for idx in range(4):
        th0 = idx * (0.5 * math.pi) + 0.48
        ph  = 0.21 + idx * 0.24
        def jet_wisp(s, th0=th0, ph=ph):
            x = 0.05 + (1.28 + (idx % 2) * 0.14) * s
            r = 0.042 + 0.108 * (s ** 0.70) * (1.0 - 0.44 * s)
            th = th0 + 1.25 * 2.0 * math.pi * (s ** 0.75)
            hw = (0.010 + 0.022 * math.sin(s * math.pi)) * (1.0 - 0.46 * s)
            return x, r, th, hw
        add_turbulent_flame_ribbon(
            bm_jet, uv_jet, vc_jet, jet_wisp,
            segs_s=34, segs_w=3, uv_v_tile=3.0, cup_depth_ratio=0.16,
            flare_tilt_rad=0.42, layer_id=0.28, phase_id=ph,
        )
    meshes_info["SM_AKM_FireLance_JetPlume"] = export_fbx(
        scene, "SM_AKM_FireLance_JetPlume", bm_jet, FBX_DIR / "SM_AKM_FireLance_JetPlume.fbx"
    )

    # ─────────────────────────────────────────────────────────────────────────
    # D) SM_AKM_FireLance_Breakthrough (4.0 m Realistic Armor-Piercing Thermite Eruption!)
    #    - ZERO rigid 4 m neon light-rod!
    #    - Tight pressurized core ONLY in first 0..2.35 m -> turbulent expanding flame-cloud & torn tongues!
    # ─────────────────────────────────────────────────────────────────────────
    bm_brk = bmesh.new()
    uv_brk = bm_brk.loops.layers.uv.new("UVMap")
    vc_brk = bm_brk.loops.layers.color.new("Col")

    # L1: Short-to-mid pressurized jet needle (0.02..2.45 m, tapers sharply before tail -> NO neon pole!)
    def brk_spine(s):
        x = 0.02 + 2.45 * s
        r = 0.016 + 0.072 * (s ** 0.45) * ((1.0 - s) ** 1.38)
        return x, max(0.004, r)
    add_organic_shell(
        bm_brk, uv_brk, vc_brk, brk_spine,
        segs_u=20, segs_v=22, uv_u_tile=1.8, uv_v_tile=3.0,
        twist_rad=2.2 * 2.0 * math.pi, twist_pow=0.78,
        flute_amp=0.24, flute_lobes=3, wobble_amp=0.028, layer_id=1.0, phase_id=0.0,
    )

    # L4: Turbulent billowing flame/vapor eruption body spanning 0.05..3.95 m!
    def brk_veil(s):
        x = 0.05 + 3.92 * s
        r = 0.032 + 0.315 * (s ** 0.65) * ((1.0 - s) ** 0.72)
        return x, max(0.014, r)
    add_organic_shell(
        bm_brk, uv_brk, vc_brk, brk_veil,
        segs_u=24, segs_v=22, uv_u_tile=2.4, uv_v_tile=3.4,
        twist_rad=1.5 * 2.0 * math.pi, twist_pow=0.74,
        flute_amp=0.22, flute_lobes=4, wobble_amp=0.065, layer_id=0.08, phase_id=0.45,
    )

    # L2: 5 Staggered Chaotic Thermite Flame Tongues (tight swirl near exit wound -> wild turbulent spread!)
    for idx in range(5):
        th0 = idx * (2.0 * math.pi / 5.0) + (idx % 2) * 0.25
        ph  = 0.07 + idx * 0.19
        x_end = 3.55 + (idx % 3) * 0.24
        turns = 1.95 + (idx % 3) * 0.38
        def brk_prim(s, th0=th0, ph=ph, x_end=x_end, turns=turns):
            x = 0.03 + x_end * s
            wob = 0.042 * math.sin(s * 12.0 + ph * 6.283) * math.sin(s * math.pi)
            r = max(0.010, 0.028 + 0.295 * (s ** 0.62) * ((1.0 - s) ** 0.88) + wob)
            th = th0 + turns * 2.0 * math.pi * (s ** 0.74)
            hw = (0.018 + 0.078 * math.sin(min(1.0, s * 1.12) * math.pi)) * ((1.0 - s * 0.80) ** 0.56) + 0.008
            return x, r, th, hw
        add_turbulent_flame_ribbon(
            bm_brk, uv_brk, vc_brk, brk_prim,
            segs_s=54, segs_w=4, uv_v_tile=4.8, cup_depth_ratio=0.24,
            flare_tilt_rad=0.30, layer_id=0.65, phase_id=ph,
        )

    # L3: 5 Wide Outer Billowing Flame/Soot Tendrils tearing outward across 0.12..3.75 m
    for idx in range(5):
        th0 = idx * (2.0 * math.pi / 5.0) + 0.58
        ph  = 0.16 + idx * 0.20
        def brk_wisp(s, th0=th0, ph=ph, idx=idx):
            x = 0.10 + (3.15 + (idx % 3) * 0.28) * s
            r = 0.052 + 0.425 * (s ** 0.74) * (1.0 - 0.50 * (s ** 1.75))
            th = th0 + 1.15 * 2.0 * math.pi * (s ** 0.72)
            hw = (0.016 + 0.054 * math.sin(s * math.pi)) * (1.0 - 0.48 * s) + 0.008
            return x, r, th, hw
        add_turbulent_flame_ribbon(
            bm_brk, uv_brk, vc_brk, brk_wisp,
            segs_s=38, segs_w=3, uv_v_tile=3.6, cup_depth_ratio=0.18,
            flare_tilt_rad=0.46, layer_id=0.28, phase_id=ph,
        )

    meshes_info["SM_AKM_FireLance_Breakthrough"] = export_fbx(
        scene, "SM_AKM_FireLance_Breakthrough", bm_brk, FBX_DIR / "SM_AKM_FireLance_Breakthrough.fbx"
    )

    receipt = {"version": "SpiralFlameV4_20261227", "texture": str(tex_path), "meshes": meshes_info}
    (PROD_DIR / "step1_blender_v4_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("STEP1_SPIRAL_FLAME_V4_BLENDER_ALL_PASS", flush=True)


if __name__ == "__main__":
    main()
