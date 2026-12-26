r"""QBZ-191 Overheat V2 — Backup existing Heat shaders + Author 3D Vortex Cone & Slag Burst meshes (Blender 5.1) + Cold-Steel G-Slot Icon."""
import hashlib, json, math, shutil
from pathlib import Path
import bpy, bmesh
from mathutils import Vector

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\QBZ191OverheatV2_20261225")
BAK_DIR  = PROD_DIR / "Backup_BeforeV2"
SHD_DIR  = PROD_DIR / "Shaders"
FBX_DIR  = PROD_DIR / "FBX"
for d in (PROD_DIR, BAK_DIR, SHD_DIR, FBX_DIR):
    d.mkdir(parents=True, exist_ok=True)

# 1) Immutable SHA-256 Backup of existing Heat materials before in-place upgrade
UE_HEAT_DIR = Path(r"D:\FPS3D\FPSGAME\Content\Weapons\QBZ191\Obsidian20261216\Heat")
bak_manifest = {}
for fname in ("M_SpiralHeat.uasset", "M_MoltenCrown.uasset"):
    src = UE_HEAT_DIR / fname
    dst = BAK_DIR / fname
    if src.exists():
        if not dst.exists():
            shutil.copy2(src, dst)
        sha = hashlib.sha256(dst.read_bytes()).hexdigest()
        bak_manifest[fname] = {"src": str(src), "backup": str(dst), "bytes": dst.stat().st_size, "sha256": sha}
(BAK_DIR / "backup_manifest.json").write_text(json.dumps(bak_manifest, indent=2), encoding="utf-8")
print("BACKUP_OK:", list(bak_manifest.keys()), flush=True)

# 2) Write V2 Shaders (SpiralV2.ush, CrownV2.ush, ThermalVortex.ush, SlagBurst.ush)
SPIRAL_V2 = r"""float h = saturate(HeatAmount);
float ol = saturate(OverlimitAmount);
float q = saturate(QuenchAmount);
float ads = saturate(AdsDim);
float t = ClockSeconds;
float flow = HeatMask.b;
float along = HeatMask.g;
float shimmer = 0.5 + 0.5 * sin(16.0 * along - 3.4 * t + 5.8 * flow + 0.45 * sin(ArtUV.y * 19.0 + t * 1.4));
float coverage = smoothstep(0.012, 0.52, HeatMask.r) * HeatMask.r;
float surface = coverage * (0.52 + 0.48 * flow) * (0.86 + 0.14 * shimmer);

// Stage 1 (50-89): Deep cherry crimson -> molten orange inside spiral grooves
float3 stage1 = lerp(float3(1.15, 0.012, 0.002), float3(4.65, 0.15, 0.010), saturate(h * 1.35));
// Stage 2 (90-100): White-gold incandescent veins coursing along spiral flutes
float hotRamp = smoothstep(0.66, 1.0, h);
float veins = hotRamp * smoothstep(0.32, 0.96, flow + 0.28 * shimmer);
float olPulse = 1.0 + ol * (0.28 + 0.24 * sin(t * 18.0 + along * 10.0));
float3 stage2 = float3(5.8, 1.68, 0.14) * veins * (0.42 + 0.58 * along) * olPulse;
float3 whiteCore = float3(7.5, 4.4, 1.2) * (ol * 0.55 + pow(hotRamp, 3.0) * 0.35) * smoothstep(0.55, 0.98, flow) * (0.45 + 0.55 * along);
float3 heatCol = surface * h * (stage1 + stage2 + whiteCore) * (1.0 + 0.22 * RimLight);

// Post-Vent Quench (4s): Iridescent heat-treated tempered steel-blue / violet / cyan shimmer
float qWave = 0.5 + 0.5 * sin(12.0 * along + 2.6 * t + 4.5 * flow);
float3 temperBlue = lerp(float3(0.16, 0.42, 1.35), float3(0.42, 0.88, 1.85), qWave * 0.65 + RimLight * 0.35);
float3 temperViolet = float3(0.45, 0.22, 1.15) * (1.0 - qWave) * 0.45;
float3 quenchCol = coverage * q * (0.45 + 0.55 * flow) * (temperBlue + temperViolet) * (0.85 + 0.55 * RimLight);

float adsScale = lerp(1.0, 0.64, ads);
return (heatCol + quenchCol) * adsScale;
"""

CROWN_V2 = r"""float h = saturate(HeatAmount);
float ol = saturate(OverlimitAmount);
float q = saturate(QuenchAmount);
float ads = saturate(AdsDim);
float t = ClockSeconds;
float2 uv = ArtUV * float2(29.0, 36.0);
float a = sin(uv.x + t * 1.55 + 1.8 * sin(uv.y * 0.9 - t * 1.25));
float b = cos(uv.y + t * 1.75 + 2.15 * sin(uv.x * 0.72 + t));
float c = sin(uv.x * 2.61 + uv.y * 1.61 + a * 2.1 - t * 2.8);
float lava = smoothstep(-0.78, 0.86, a * 0.61 + b * 0.46 + c * 0.23 + 0.14 * RimLight);

float3 red = float3(3.8, 0.048, 0.004);
float3 gold = float3(8.6, 2.75, 0.14);
float3 whiteGold = float3(11.0, 6.2, 1.8);
float3 liquid = lerp(red, gold, lava * lava);
float olPulse = 0.5 + 0.5 * sin(t * 20.0 + lava * 5.0);
liquid = lerp(liquid, whiteGold, ol * (0.35 + 0.45 * olPulse) * lava);

float3 early = float3(1.35, 0.015, 0.002) * (0.75 + 0.25 * lava);
float bloom = smoothstep(0.74, 1.0, h);
float3 heatCol = lerp(early * h * h, liquid * (1.0 + 0.22 * RimLight), bloom);

// Quench steel-blue temper glow on muzzle crown after active vent
float3 quenchCol = q * lerp(float3(0.18, 0.48, 1.55), float3(0.50, 0.92, 1.95), lava * 0.6 + RimLight * 0.4) * (0.75 + 0.45 * RimLight);

float adsScale = lerp(1.0, 0.62, ads);
return (heatCol + quenchCol) * adsScale;
"""

VORTEX_USH = (SHD_DIR / "ThermalVortex.ush").read_text(encoding="utf-8") if (SHD_DIR / "ThermalVortex.ush").exists() else ""
SLAG_USH = (SHD_DIR / "SlagBurst.ush").read_text(encoding="utf-8") if (SHD_DIR / "SlagBurst.ush").exists() else ""

(SHD_DIR / "SpiralV2.ush").write_text(SPIRAL_V2, encoding="utf-8")
(SHD_DIR / "CrownV2.ush").write_text(CROWN_V2, encoding="utf-8")
if VORTEX_USH: (SHD_DIR / "ThermalVortex.ush").write_text(VORTEX_USH, encoding="utf-8")
if SLAG_USH: (SHD_DIR / "SlagBurst.ush").write_text(SLAG_USH, encoding="utf-8")
print("SHADERS_WRITTEN:", [p.name for p in SHD_DIR.glob("*.ush")], flush=True)

# 3) Build 3D VFX StaticMeshes in Blender 5.1 (meters -> exact UE cm via FBX_SCALE_NONE, +X forward!)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0

def add_flared_cone_x(bm, uv_lay, x0_m, x1_m, r0_m, r1_m, segs_u=40, segs_v=14, uv_v0=0.0, uv_v1=0.70, twist_rad=1.2):
    grid = []
    for iv in range(segs_v + 1):
        fv = iv / segs_v
        x = x0_m + (x1_m - x0_m) * fv
        r = r0_m + (r1_m - r0_m) * (fv ** 0.85)
        row = []
        for iu in range(segs_u + 1):
            fu = iu / segs_u
            ang = fu * 2.0 * math.pi + fv * twist_rad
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

def add_torus_x(bm, uv_lay, cx_m, major_r_m, minor_r_m, segs_u=40, segs_w=12, uv_v_const=0.82):
    grid = []
    for iw in range(segs_w + 1):
        fw = iw / segs_w
        phi = fw * 2.0 * math.pi
        row = []
        for iu in range(segs_u + 1):
            fu = iu / segs_u
            theta = fu * 2.0 * math.pi
            rr = major_r_m + minor_r_m * math.cos(phi)
            xx = cx_m + minor_r_m * math.sin(phi)
            v = bm.verts.new(Vector((xx, rr * math.cos(theta), rr * math.sin(theta))))
            row.append((v, fu, uv_v_const))
        grid.append(row)
    for iw in range(segs_w):
        for iu in range(segs_u):
            v00, u00, w00 = grid[iw][iu]
            v10, u10, w10 = grid[iw][iu + 1]
            v11, u11, w11 = grid[iw + 1][iu + 1]
            v01, u01, w01 = grid[iw + 1][iu]
            f = bm.faces.new([v00, v10, v11, v01])
            f.smooth = True
            for lp, (uu, vv) in zip(f.loops, [(u00, w00), (u10, w10), (u11, w11), (u01, w01)]):
                lp[uv_lay].uv = (uu, vv)

def export_vfx_mesh(name, bm, out_path):
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    mat = bpy.data.materials.new(name.replace("SM_", "M_"))
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(
        filepath=str(out_path), use_selection=True, object_types={"MESH"},
        axis_forward="X", axis_up="Z", apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
        global_scale=1.0, bake_anim=False, use_mesh_modifiers=True, mesh_smooth_type="FACE",
        use_tspace=True, add_leaf_bones=False,
    )
    print(f"EXPORTED {name}: tris={len(me.polygons)} -> {out_path}", flush=True)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)

# A) SM_QBZ191_ThermalVortex: 5.2 m forward (+X) outer + inner helical flame cones + 3 concentric shockwave rings!
bm = bmesh.new()
uv = bm.loops.layers.uv.new("UVMap")
# Outer flared flame vortex cone (55 deg half-angle ~27.5 deg -> tan(27.5)=0.52 -> at 5.0m R~1.45m; keep crisp silhouette R=1.35m)
add_flared_cone_x(bm, uv, 0.04, 5.10, 0.028, 1.35, segs_u=44, segs_v=16, uv_v0=0.0, uv_v1=0.70, twist_rad=1.8)
# Dense hot inner spiral core cone
add_flared_cone_x(bm, uv, 0.02, 3.60, 0.018, 0.52, segs_u=32, segs_v=12, uv_v0=0.0, uv_v1=0.68, twist_rad=-2.4)
# 3 concentric shockwave torus rings matching Concept Sheet Panel 3!
add_torus_x(bm, uv, 0.55, 0.24, 0.024, segs_u=36, segs_w=10, uv_v_const=0.78)
add_torus_x(bm, uv, 1.65, 0.58, 0.036, segs_u=40, segs_w=10, uv_v_const=0.87)
add_torus_x(bm, uv, 3.25, 1.05, 0.048, segs_u=44, segs_w=10, uv_v_const=0.96)
export_vfx_mesh("SM_QBZ191_ThermalVortex", bm, FBX_DIR / "SM_QBZ191_ThermalVortex.fbx")

# B) SM_QBZ191_SlagBurst: Unit-radius (1.0 m) radial molten slag burst shell + horizontal shockwave torus ring
bm2 = bmesh.new()
uv2 = bm2.loops.layers.uv.new("UVMap")
# Radial dome/burst shell (R=1.0 m, scaled at runtime to 1.8 m slag splash or 2.4 m burn detonation!)
segs_u, segs_v = 36, 12
grid = []
for iv in range(segs_v + 1):
    fv = iv / segs_v
    elev = -0.35 * math.pi + 0.80 * math.pi * fv
    row = []
    for iu in range(segs_u + 1):
        fu = iu / segs_u
        az = fu * 2.0 * math.pi
        r = 0.85 * math.cos(elev)
        z = 0.85 * math.sin(elev)
        v = bm2.verts.new(Vector((r * math.cos(az), r * math.sin(az), z)))
        row.append((v, fu, fv * 0.52))
    grid.append(row)
for iv in range(segs_v):
    for iu in range(segs_u):
        v00, u00, w00 = grid[iv][iu]
        v10, u10, w10 = grid[iv][iu + 1]
        v11, u11, w11 = grid[iv + 1][iu + 1]
        v01, u01, w01 = grid[iv + 1][iu]
        f = bm2.faces.new([v00, v10, v11, v01])
        f.smooth = True
        for lp, (uu, vv) in zip(f.loops, [(u00, w00), (u10, w10), (u11, w11), (u01, w01)]):
            lp[uv2].uv = (uu, vv)
# Horizontal shockwave ring in XY plane (UV.y = 0.80)
r_grid = []
for iw in range(11):
    phi = (iw / 10.0) * 2.0 * math.pi
    row = []
    for iu in range(41):
        fu = iu / 40.0
        th = fu * 2.0 * math.pi
        rr = 0.96 + 0.065 * math.cos(phi)
        zz = 0.065 * math.sin(phi)
        row.append((bm2.verts.new(Vector((rr * math.cos(th), rr * math.sin(th), zz))), fu, 0.80))
    r_grid.append(row)
for iw in range(10):
    for iu in range(40):
        v00, u00, w00 = r_grid[iw][iu]
        v10, u10, w10 = r_grid[iw][iu + 1]
        v11, u11, w11 = r_grid[iw + 1][iu + 1]
        v01, u01, w01 = r_grid[iw + 1][iu]
        f = bm2.faces.new([v00, v10, v11, v01])
        f.smooth = True
        for lp, (uu, vv) in zip(f.loops, [(u00, w00), (u10, w10), (u11, w11), (u01, w01)]):
            lp[uv2].uv = (uu, vv)
export_vfx_mesh("SM_QBZ191_SlagBurst", bm2, FBX_DIR / "SM_QBZ191_SlagBurst.fbx")

# 4) Author crisp 128x128 Cold-Steel G-Slot Icon (qbz191_thermal_vent.png) using pure numpy + Blender image save!
import numpy as np
S = 128
yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
nx = (xx - (S - 1) * 0.5) / (S * 0.5)
ny = ((S - 1) * 0.5 - yy) / (S * 0.5)
r = np.sqrt(nx * nx + ny * ny)
ang = np.arctan2(ny, nx)

# Dark metallic radial medallion backdrop (transparent outside rounded rect/circle)
bg_mask = np.clip((0.94 - r) * 14.0, 0.0, 1.0)
rim = np.exp(-((r - 0.86) / 0.055) ** 2)

# Three glowing molten-amber spiral vortex blades radiating from hot white-gold core + outer quench-cyan steam arc
spiral_phase = 3.0 * ang - 6.8 * r + 0.55
blade = np.power(np.clip(0.5 + 0.5 * np.cos(spiral_phase), 0.0, 1.0), 2.4)
blade_env = np.clip((r - 0.14) * 5.0, 0.0, 1.0) * np.clip((0.82 - r) * 4.5, 0.0, 1.0)
vortex = blade * blade_env

core = np.exp(-(r / 0.24) ** 2)
quench_arc = np.exp(-((r - 0.72) / 0.06) ** 2) * np.clip(0.5 + 0.5 * np.cos(3.0 * ang - 2.2), 0.0, 1.0)

rgb = np.zeros((S, S, 3), dtype=np.float32)
# Charcoal metallic base
rgb[:, :, 0] = 0.09 + 0.05 * (1.0 - r)
rgb[:, :, 1] = 0.10 + 0.05 * (1.0 - r)
rgb[:, :, 2] = 0.13 + 0.06 * (1.0 - r)
# Quench steel-blue outer vent jets
rgb[:, :, 0] += quench_arc * 0.22
rgb[:, :, 1] += quench_arc * 0.68
rgb[:, :, 2] += quench_arc * 0.96
# Molten orange-gold vortex blades
rgb[:, :, 0] += vortex * 1.15
rgb[:, :, 1] += vortex * 0.48
rgb[:, :, 2] += vortex * 0.06
# Incandescent core
rgb[:, :, 0] += core * 1.10
rgb[:, :, 1] += core * 0.86
rgb[:, :, 2] += core * 0.42
# Cold-steel warm gold outer rim
rgb[:, :, 0] += rim * 0.78
rgb[:, :, 1] += rim * 0.54
rgb[:, :, 2] += rim * 0.24
rgb = np.clip(rgb, 0.0, 1.0)
alpha = np.clip(bg_mask + rim * 0.85, 0.0, 1.0)

rgba = np.zeros((S, S, 4), dtype=np.float32)
# Blender image pixels are bottom-up
rgba[:, :, :3] = rgb[::-1, :, :]
rgba[:, :, 3]  = alpha[::-1, :]

icon_dst = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\Skills\qbz191_thermal_vent.png")
icon_dst.parent.mkdir(parents=True, exist_ok=True)
im = bpy.data.images.new("QBZ191ThermalVentIcon", S, S, alpha=True)
im.pixels.foreach_set(rgba.ravel())
im.filepath_raw = str(icon_dst)
im.file_format = "PNG"
im.save()
bpy.data.images.remove(im)
shutil.copy2(icon_dst, PROD_DIR / "qbz191_thermal_vent.png")
print(f"ICON_SAVED: {icon_dst} ({icon_dst.stat().st_size} B)", flush=True)
print("BUILD_VFX_MESHES_AND_ICON_DONE", flush=True)
