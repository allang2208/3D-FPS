r"""AKM FireLance Kinetic V2 — AAA VFX Upgrade Phase 1 (Blender 5.1):
  1. Generates 1024x1024 RGBA 4-channel aerodynamic VFX mask texture:
       T_AKM_FireLance_MachMask.png (<= 1.0 MB BC7 in UE 5.8, NeverStream=False)
         R: Standing Mach shock diamond lattice (oblique X-shock intersections + bright pressure nodes)
         G: Razor-thin supersonic shockwave ring profile (polar-tileable concentric compression wave)
         B: Seamlessly tileable high-velocity anisotropic aerodynamic shear filaments (multi-octave)
         A: Soft volumetric core + radial feather falloff
  2. Exports 4 precision Non-Nanite zero-collision aerodynamic StaticMeshes (+X forward, meters -> UE cm):
       - SM_AKM_FireLance_MachCone.fbx       (Razor-sharp supersonic Mach needle + tight inner shear cone)
       - SM_AKM_FireLance_RefractSheath.fbx  (Concave bow-shock optical heat-refraction shroud)
       - SM_AKM_FireLance_JetPlume.fbx       (Fighter-jet convergent-divergent afterburner with Mach diamond pinches)
       - SM_AKM_FireLance_Breakthrough.fbx   (4.0 m armor-piercing molten lance core + torn thermobaric mantle)

Run:
  "E:\Program Files\Blender Foundation\Blender 5.1\blender.exe" --background --factory-startup --python-exit-code 1 ^
    --python "D:\FPS3D\FPSGAME\Tools\Weapons\AKMFireLanceKineticV2_20261225\step1_build_aaa_vfx_meshes_and_tex.py"
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector
import numpy as np

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMFireLanceKineticV2_20261225\AAAVFX_20261226")
FBX_DIR  = PROD_DIR / "FBX"
TEX_DIR  = PROD_DIR / "Textures"
for d in (PROD_DIR, FBX_DIR, TEX_DIR):
    d.mkdir(parents=True, exist_ok=True)


# ─────────────────────────────────────────────────────────────────────────────
# 1) Generate 1024x1024 Seamlessly Tileable / Radial 4-Channel Packed Texture
# ─────────────────────────────────────────────────────────────────────────────
def periodic_fbm(u: np.ndarray, v: np.ndarray, freqs_u, freqs_v, weights, seed: int) -> np.ndarray:
    """Fast, strictly periodic (100% seamless in U and V!) multi-octave turbulence via Fourier modes."""
    rng = np.random.default_rng(seed)
    acc = np.zeros_like(u, dtype=np.float32)
    w_sum = 0.0
    for fu, fv, w in zip(freqs_u, freqs_v, weights):
        # Mix 3 random phase/orientation harmonics per octave for rich organic non-sinusoidal structure
        oct_val = np.zeros_like(u, dtype=np.float32)
        for _ in range(3):
            ku = int(rng.integers(max(1, fu // 2), fu + 1)) * (1 if rng.random() > 0.5 else -1)
            kv = int(rng.integers(max(1, fv // 2), fv + 1)) * (1 if rng.random() > 0.5 else -1)
            ph = float(rng.uniform(0.0, 2.0 * math.pi))
            oct_val += np.cos(2.0 * math.pi * (ku * u + kv * v) + ph).astype(np.float32)
        acc += (oct_val / 3.0) * float(w)
        w_sum += float(w)
    acc = acc / max(1e-5, w_sum)
    # Normalize cleanly into [0, 1]
    lo, hi = float(np.percentile(acc, 1.5)), float(np.percentile(acc, 98.5))
    return np.clip((acc - lo) / max(1e-5, hi - lo), 0.0, 1.0)


def generate_mach_mask_texture(out_path: Path, size: int = 1024) -> dict:
    # u in [0, 1) left->right, v in [0, 1) top->bottom (UE UV space; we flipud on Blender save)
    y_idx, x_idx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = x_idx / float(size)
    v = y_idx / float(size)

    # ── Channel R: Standing Mach Shock Diamonds (for JetPlume & MachNeedle) ──
    # 5 crisp standing diamond cells along V (tileable smoothly in U & V!)
    n_cells = 5.0
    vp = (v * n_cells) % 1.0            # [0, 1) per diamond cell
    cell_y = np.abs(vp - 0.5) * 2.0     # 0 at diamond center, 1 at waist
    # Radial/circumferential modulation + crisp oblique X-shock shear planes
    x_shock_1 = np.exp(-((np.abs(np.sin(math.pi * (v * n_cells + u * 2.0))) ) / 0.16) ** 2)
    x_shock_2 = np.exp(-((np.abs(np.sin(math.pi * (v * n_cells - u * 2.0))) ) / 0.16) ** 2)
    oblique_x = np.clip((x_shock_1 + x_shock_2) * 0.55, 0.0, 1.0)
    # Bright diamond pressure node cores (sharply peaked at vp=0.5, tapered longitudinally)
    diamond_core = np.exp(-((vp - 0.5) / 0.21) ** 2)
    # Fine turbulent edge modulation so diamonds feel superheated, not clinical
    turb_r = periodic_fbm(u, v, [4, 8, 16, 32], [3, 6, 12, 24], [0.45, 0.30, 0.16, 0.09], seed=107)
    ch_r = np.clip(diamond_core * (0.72 + 0.28 * turb_r) + oblique_x * 0.42 * (0.55 + 0.45 * turb_r), 0.0, 1.0)
    # Crisp gamma contrast for blazing standing shocks
    ch_r = np.clip(np.power(ch_r, 1.25), 0.0, 1.0)

    # ── Channel G: Razor-Thin Supersonic Shockwave Ring Profile (for radial sprites) ──
    px = u * 2.0 - 1.0
    py = v * 2.0 - 1.0
    rad = np.sqrt(px * px + py * py)
    ang = np.arctan2(py, px) / (2.0 * math.pi) + 0.5
    # Subtle polar shock-front breakup so expanding Mach rings shimmer like real compressed air
    polar_n1 = periodic_fbm(ang, np.clip(rad, 0.0, 1.0), [6, 12, 24], [2, 4, 8], [0.5, 0.32, 0.18], seed=211)
    rad_w = rad + (polar_n1 - 0.5) * 0.028
    # Razor-sharp leading shock crest at r=0.80 + faint inner secondary harmonic at r=0.67 + soft wake
    ring_main = np.exp(-((rad_w - 0.80) / 0.028) ** 2)
    ring_sub  = np.exp(-((rad_w - 0.67) / 0.036) ** 2) * 0.34
    wake_tail = np.clip((rad_w - 0.38) / 0.40, 0.0, 1.0) * (1.0 - np.clip((rad_w - 0.79) / 0.06, 0.0, 1.0)) * (0.16 + 0.22 * polar_n1)
    clip_g = 1.0 - np.clip((rad - 0.90) / 0.08, 0.0, 1.0)
    ch_g = np.clip((ring_main * (0.84 + 0.26 * polar_n1) + ring_sub + wake_tail) * clip_g, 0.0, 1.0)

    # ── Channel B: Seamlessly Tileable High-Velocity Aerodynamic Shear Filaments ──
    # Domain-warped anisotropic streaks stretched strongly along V (axial flow direction!)
    warp_u = periodic_fbm(u, v, [3, 6, 12], [2, 4, 8], [0.55, 0.30, 0.15], seed=313)
    u_warped = (u + (warp_u - 0.5) * 0.065) % 1.0
    streaks_hi = periodic_fbm(u_warped, v, [12, 24, 48, 72], [2, 4, 8, 14], [0.35, 0.32, 0.22, 0.11], seed=419)
    streaks_lo = periodic_fbm(u_warped, v, [5, 10, 20], [1, 2, 5], [0.50, 0.32, 0.18], seed=523)
    # Sharpen filaments into razor-clean supersonic shear fibers
    fil = np.clip(streaks_hi * 0.68 + streaks_lo * 0.32, 0.0, 1.0)
    ch_b = np.clip(np.power(fil, 1.45) * 1.15, 0.0, 1.0)

    # ── Channel A: Soft High-Dynamic-Range Radial Core + Micro-Eroded Glow Mask ──
    rad_a = rad + (polar_n1 - 0.5) * 0.075 * np.clip(rad * 1.4, 0.0, 1.0)
    core_a = np.exp(-(rad_a * rad_a) * 11.5)
    halo_a = np.exp(-(rad_a * rad_a) * 3.1) * (0.68 + 0.32 * polar_n1)
    edge_a = 1.0 - np.clip((rad - 0.76) / 0.22, 0.0, 1.0)
    ch_a = np.clip((core_a * 0.85 + halo_a * 0.62) * edge_a, 0.0, 1.0)

    rgba = np.stack([ch_r, ch_g, ch_b, ch_a], axis=-1).astype(np.float32)

    # Save via Blender image writer (flipud so row 0 = UV v=0 top in UE5!)
    bl_img = bpy.data.images.new("T_AKM_FireLance_MachMask", width=size, height=size, alpha=True)
    bl_img.colorspace_settings.name = "Non-Color"
    bl_img.pixels[:] = np.flipud(rgba).ravel().tolist()
    bl_img.filepath_raw = str(out_path)
    bl_img.file_format = "PNG"
    bl_img.save()
    bpy.data.images.remove(bl_img)

    stats = {
        "path": str(out_path),
        "size": [size, size],
        "bytes": out_path.stat().st_size,
        "R_mach_diamonds_mean_max": [round(float(ch_r.mean()), 4), round(float(ch_r.max()), 4)],
        "G_shock_ring_mean_max":    [round(float(ch_g.mean()), 4), round(float(ch_g.max()), 4)],
        "B_flow_streaks_mean_max":  [round(float(ch_b.mean()), 4), round(float(ch_b.max()), 4)],
        "A_soft_core_mean_max":     [round(float(ch_a.mean()), 4), round(float(ch_a.max()), 4)],
    }
    print("TEXTURE_SAVED:", json.dumps(stats), flush=True)
    return stats


# ─────────────────────────────────────────────────────────────────────────────
# 2) Build 4 Precision Non-Nanite Aerodynamic StaticMeshes (+X Forward, meters)
# ─────────────────────────────────────────────────────────────────────────────
def add_profile_tube_x(bm, uv_lay, profile_fn, segs_u: int, segs_v: int, uv_v0: float, uv_v1: float, twist: float = 0.0):
    """Build a smooth revolved aerodynamic surface along +X using profile_fn(fv) -> (x, r)."""
    grid = []
    for iv in range(segs_v + 1):
        fv = iv / float(segs_v)
        x, r = profile_fn(fv)
        row = []
        for iu in range(segs_u + 1):
            fu = iu / float(segs_u)
            ang = fu * 2.0 * math.pi + fv * twist
            v = bm.verts.new(Vector((x, r * math.cos(ang), r * math.sin(ang))))
            row.append((v, fu, uv_v0 + (uv_v1 - uv_v0) * fv))
        grid.append(row)
    for iv in range(segs_v):
        for iu in range(segs_u):
            v00, u00, w00 = grid[iv][iu]
            v10, u10, w10 = grid[iv][iu + 1]
            v11, u11, w11 = grid[iv + 1][iu + 1]
            v01, u01, w01 = grid[iv + 1][iu]
            f = bm.faces.new([v00, v10, v11, v01])
            f.smooth = True
            for lp, (uu, vv) in zip(f.loops, [(u00, w00), (u10, w10), (u11, w11), (u01, w01)]):
                lp[uv_lay].uv = (uu, vv)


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

    tex_stats = generate_mach_mask_texture(TEX_DIR / "T_AKM_FireLance_MachMask.png", size=1024)

    meshes_info = {}

    # ── A) SM_AKM_FireLance_MachCone (Re-engineered into Bold Razor Supersonic Mach Needle + Swept Shear Wings!) ──
    # Anchored at muzzle tip (barrel Y=56.0 cm): +X projects boldly 36 cm forward!
    # Outer oblique shear flares to 7.8 cm so left/right aerodynamic wings & forward needle read vividly in 1P
    # while M_AKM_FireLance_MachCone keeps the upper sightline channel clean!
    bm_mach = bmesh.new()
    uv_mach = bm_mach.loops.layers.uv.new("UVMap")
    # Layer 1 (bv in [0.00, 0.46]): Bold razor-sharp blue-white/white-gold plasma Mach needle (+36 cm ahead!)
    def needle_core(fv):
        x = 0.36 - 0.42 * fv
        r = 0.0022 + 0.032 * (fv ** 0.68) * (1.0 - 0.24 * (fv ** 2.2))
        return x, r
    add_profile_tube_x(bm_mach, uv_mach, needle_core, segs_u=36, segs_v=12, uv_v0=0.00, uv_v1=0.46, twist=0.35)
    # Layer 2 (bv in [0.54, 0.98]): Sleek swept supersonic oblique Mach shear cone
    def needle_shear(fv):
        x = 0.30 - 0.58 * fv
        r = 0.0055 + 0.078 * (fv ** 0.78)
        return x, r
    add_profile_tube_x(bm_mach, uv_mach, needle_shear, segs_u=44, segs_v=14, uv_v0=0.54, uv_v1=0.98, twist=-0.65)
    meshes_info["SM_AKM_FireLance_MachCone"] = export_fbx(
        scene, "SM_AKM_FireLance_MachCone", bm_mach, FBX_DIR / "SM_AKM_FireLance_MachCone.fbx"
    )

    # ── B) SM_AKM_FireLance_RefractSheath (Concave Bow-Shock Optical Refraction Shroud!) ──
    bm_ref = bmesh.new()
    uv_ref = bm_ref.loops.layers.uv.new("UVMap")
    def refract_bell(fv):
        x = 0.24 - 0.66 * fv
        # Concave hyperbolic bow shock sweeping back gracefully around muzzle & handguard
        r = 0.011 + 0.118 * (fv ** 0.70)
        return x, r
    add_profile_tube_x(bm_ref, uv_ref, refract_bell, segs_u=40, segs_v=12, uv_v0=0.00, uv_v1=1.00, twist=0.25)
    meshes_info["SM_AKM_FireLance_RefractSheath"] = export_fbx(
        scene, "SM_AKM_FireLance_RefractSheath", bm_ref, FBX_DIR / "SM_AKM_FireLance_RefractSheath.fbx"
    )

    # ── C) SM_AKM_FireLance_JetPlume (3P Twin Afterburner with Standing Mach Diamond Pinches!) ──
    bm_jet = bmesh.new()
    uv_jet = bm_jet.loops.layers.uv.new("UVMap")
    # Layer 1 (bv in [0.00, 0.46]): Outer convergent-divergent supersonic exhaust envelope
    def jet_outer(fv):
        x = 0.00 + 1.55 * fv
        # Expands from nozzle (3.6 cm) -> undulating Mach pressure bellies (14 cm) -> crisp supersonic tail (5.2 cm)
        env = 0.036 + 0.112 * math.sin(min(1.0, fv * 1.15) * math.pi * 0.78) * (1.0 - 0.42 * fv)
        pinch = 1.0 - 0.11 * math.sin(fv * 3.0 * 2.0 * math.pi) * (1.0 - fv)
        return x, max(0.016, env * pinch)
    add_profile_tube_x(bm_jet, uv_jet, jet_outer, segs_u=32, segs_v=14, uv_v0=0.00, uv_v1=0.46, twist=0.40)
    # Layer 2 (bv in [0.54, 0.98]): Inner blue-white standing Mach diamond spine
    def jet_core(fv):
        x = 0.00 + 1.18 * fv
        base_r = 0.024 * (1.0 - 0.35 * fv) + 0.022 * math.sin(fv * math.pi)
        diamond_pinch = 0.72 + 0.34 * (0.5 - 0.5 * math.cos(fv * 4.0 * 2.0 * math.pi))
        return x, max(0.008, base_r * diamond_pinch)
    add_profile_tube_x(bm_jet, uv_jet, jet_core, segs_u=24, segs_v=16, uv_v0=0.54, uv_v1=0.98, twist=0.0)
    meshes_info["SM_AKM_FireLance_JetPlume"] = export_fbx(
        scene, "SM_AKM_FireLance_JetPlume", bm_jet, FBX_DIR / "SM_AKM_FireLance_JetPlume.fbx"
    )

    # ── D) SM_AKM_FireLance_Breakthrough (4.0 m Rear-Exit Armor-Piercing Lance Core!) ──
    bm_brk = bmesh.new()
    uv_brk = bm_brk.loops.layers.uv.new("UVMap")
    # Layer 1 (bv in [0.00, 0.46]): Razor-focused blinding white-gold armor-piercing lance spear core (4.05 m!)
    def brk_core(fv):
        x = 0.02 + 4.03 * fv
        # Explosive narrow throat -> blazing piercing spear belly -> sharp supersonic lance tip at 4.05 m!
        r = 0.026 + 0.165 * (fv ** 0.58) * (1.0 - 0.78 * (fv ** 1.85))
        return x, max(0.010, r)
    add_profile_tube_x(bm_brk, uv_brk, brk_core, segs_u=32, segs_v=14, uv_v0=0.00, uv_v1=0.46, twist=-0.85)
    # Layer 2 (bv in [0.54, 0.98]): Outer torn turbulent thermobaric fire mantle (3.70 m)
    def brk_mantle(fv):
        x = 0.04 + 3.66 * fv
        r = 0.050 + 0.44 * (fv ** 0.76) * (1.0 - 0.32 * (fv ** 2.4))
        return x, r
    add_profile_tube_x(bm_brk, uv_brk, brk_mantle, segs_u=36, segs_v=14, uv_v0=0.54, uv_v1=0.98, twist=1.25)
    meshes_info["SM_AKM_FireLance_Breakthrough"] = export_fbx(
        scene, "SM_AKM_FireLance_Breakthrough", bm_brk, FBX_DIR / "SM_AKM_FireLance_Breakthrough.fbx"
    )

    receipt = {"texture": tex_stats, "meshes": meshes_info}
    (PROD_DIR / "step1_blender_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("STEP1_AAA_VFX_BLENDER_ALL_PASS", flush=True)


if __name__ == "__main__":
    main()
