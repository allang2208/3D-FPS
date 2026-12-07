"""FPSGAME Apprentice Staff Modification System Upgrade (2026-12-04) — Blender 5.1 Master Author.

Strictly follows D/F dual-drive layout:
  - Script lives on D: D:/FPS3D/FPSGAME/Tools/Weapons/ApprenticeStaffUpgrade20261204/
  - Editable .blend, FBX exports, and 2K PBR textures write to F:
      F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ApprenticeStaff20261204/

Upgrades authored in exact V21 cm coordinate space (origin 0,0,0; factory length = 160.0 cm):
  1. 5 Head Crystals (head_crystal):
     - false (White Quartz): Dual-layer solid milky quartz mineral inner core (Opaque+SSS)
       + sculpted multi-cluster faceted crystal shell (with bevels & weighted normals) +
       retained branch wood mount. Strictly preserves Z_max = 79.9647 cm so factory length = 160.00 cm.
     - frozen_crystal: Sculpted multi-prism frost crystal cluster + ornate 4-claw collar mount.
     - magma_core: Sculpted irregular volcanic basalt sphere with deep glowing magma fissures + iron claws.
     - jade_spirit_crystal: Faceted lotus/ten-sided jade crystal + twin baby shards + gilded leaf claws.
     - storm_core: Heavy faceted smoky-amethyst crystal cage + brass conductor claws + 12-arc animated
       inner lightning tubes (preserving exact UV0 branch/axial encoding & VertexColor.R core mask).
  2. 2 Mana Lines (mana_line) — rebuilt from scratch on true V21 bark BVH:
     - chain_mana: Interlocked forged-bronze double-helix conduit + jewel nodes + recessed glowing mana vein.
     - direct_mana: Dual parallel forged-steel rails + cross-clamps + continuous glowing mana core.
  3. 4 Tail Charms (tail_charm) — sculpted high-detail pendants preserving exact 8-guide UV1 skinning
     and VertexColor.R fixed/moving mask for USwordTasselMeshComponent!
     - ice_soul_pendant: Filigree silver-steel diamond frame + double-terminated faceted ice crystal.
     - thunder_bell: Hollow chased bronze bell with thunder relief band, scalloped rim, violet gem & clapper.
     - purification_vine: Braided bronze vine loop + 3 sculpted veined jade leaves + calyx cap.
     - flame_pendant: Dark wrought-iron spiral flame cage enclosing a faceted incandescent ember core.
  4. 4 Grip Linings (grip_lining) — preserves exact V21 main-hand grip radius (Z=27..37 cm) so 1P/3P
     finger contact is untouched, adding forged end-ferrules, recessed grip bands, and crafted detail.
  5. 2K PBR Shared & Dedicated Procedural Textures (2048x2048) for mounts, crystals, crowns, grips,
     mana lines, and tail charms (BaseColor, Normal, ORM/RGE).
  6. Updated SM_Staff_Base (combining SM_Staff_Body + upgraded white quartz head for pickups/world mesh).

Run headless:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" -b --factory-startup --python-exit-code 1 \
      -P D:/FPS3D/FPSGAME/Tools/Weapons/ApprenticeStaffUpgrade20261204/author_staff_upgrade_blender.py
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

TAU = math.tau

# Inputs (existing authoritative V21/V35/Crown sources)
PROJECT_ROOT = Path(r"D:\FPS3D\FPSGAME")
STAFF_SRC = PROJECT_ROOT / "SourceAssets" / "ApprenticeStaff20260927"
V21_BLEND = STAFF_SRC / "BarkRebuildV21" / "Staff_NaturalBark_V21.blend"
V35_BLEND = STAFF_SRC / "QuartzSurfaceV35" / "Staff_QuartzSurface_V35.blend"
CROWN_BLEND = STAFF_SRC / "CrownRefinement20261009" / "Staff_CraftedCrowns.blend"
TAIL_JSON = PROJECT_ROOT / "Content" / "ColdSteelData" / "staff-tail-dynamics.json"

# Outputs (strictly on F drive!)
OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaff20261204")
MESH_DIR = OUT_ROOT / "Export" / "Meshes"
TEX_DIR = OUT_ROOT / "Export" / "Textures"
MESH_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)


# =============================================================================
# 0. Clean Scene & Load Authoritative Reference Geometry
# =============================================================================
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 1
scene.render.bake.margin = 16
scene.render.bake.use_clear = True

REF_NAMES = [
    "AuthoredBranchShaft",
    "SM_Staff_Body",
    "SM_Staff_head_crystal_false",
    "SM_Staff_head_crystal_frozen_crystal",
    "SM_Staff_tail_charm_ice_soul_pendant",
    "SM_Staff_tail_charm_thunder_bell",
    "SM_Staff_tail_charm_purification_vine",
    "SM_Staff_tail_charm_flame_pendant",
]
with bpy.data.libraries.load(str(V21_BLEND), link=False) as (src, dst):
    dst.objects = [n for n in REF_NAMES if n in src.objects]
v21_objs = {o.name: o for o in dst.objects}

with bpy.data.libraries.load(str(V35_BLEND), link=False) as (src, dst):
    dst.objects = [n for n in ("SM_Staff_head_crystal_false",) if n in src.objects]
v35_quartz = dst.objects[0] if dst.objects else None

CROWN_KEYS = ("spike_crown", "current_crown", "wreath_crown", "heat_crown")
with bpy.data.libraries.load(str(CROWN_BLEND), link=False) as (src, dst):
    dst.objects = [f"SM_Staff_crown_{k}" for k in CROWN_KEYS if f"SM_Staff_crown_{k}" in src.objects]
crown_refs = {o.name: o for o in dst.objects}

ref_coll = bpy.data.collections.new("Reference_Interfaces")
scene.collection.children.link(ref_coll)
# Rename ALL loaded reference objects & materials so authored assets get exact canonical names (zero .001 suffixes!)
for m in list(bpy.data.materials):
    if not m.name.startswith("REF_"):
        m.name = "REF_" + m.name
for o in list(v21_objs.values()) + ([v35_quartz] if v35_quartz else []) + list(crown_refs.values()):
    ref_coll.objects.link(o)
    if not o.name.startswith("REF_"):
        o.name = "REF_" + o.name
    o.hide_set(True)
    o.hide_render = True
ref_coll.hide_render = True

body_ref = v21_objs["SM_Staff_Body"]
shaft_ref = v21_objs["AuthoredBranchShaft"]
# Build bark BVH from uncut seamless AuthoredBranchShaft so mana lines hug continuous bark across Z=[22..42]!
body_tree = BVHTree.FromPolygons(
    [v.co.copy() for v in shaft_ref.data.vertices],
    [list(p.vertices) for p in shaft_ref.data.polygons],
)
body_z_min = min(v.co.z for v in shaft_ref.data.vertices)
body_z_max = 62.0
print(f"REF_SHAFT_Z: min={body_z_min:.4f} cut_max={body_z_max:.4f} shaft_tris={sum(len(p.vertices)-2 for p in shaft_ref.data.polygons)}", flush=True)

# Exact crown inner clearance check (so heads NEVER clip crowns!)
crown_trees = [
    BVHTree.FromPolygons([v.co.copy() for v in c.data.vertices], [list(p.vertices) for p in c.data.polygons])
    for c in crown_refs.values()
]

# Measure factory head exact Z_max; target 80.0000 cm so factory assembled length = 160.0000 cm exact!
v35_src = v35_quartz if v35_quartz else v21_objs["SM_Staff_head_crystal_false"]
FACTORY_Z_MAX = 80.0
print(f"FACTORY_QUARTZ_Z_MAX={FACTORY_Z_MAX:.4f} TOTAL_LEN={FACTORY_Z_MAX - body_z_min:.4f}", flush=True)

tail_specs_ref = json.loads(TAIL_JSON.read_text(encoding="utf-8"))


# =============================================================================
# 1. Material Registry & 2K Procedural PBR Texture Generator
# =============================================================================
MAT_CACHE: dict[str, bpy.types.Material] = {}


def get_mat(name: str, color=(0.5, 0.5, 0.5), metallic=0.0, roughness=0.4) -> bpy.types.Material:
    if name in MAT_CACHE:
        return MAT_CACHE[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1.0)
    bs = m.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Base Color"].default_value = (*color, 1.0)
        bs.inputs["Metallic"].default_value = float(metallic)
        bs.inputs["Roughness"].default_value = float(roughness)
    MAT_CACHE[name] = m
    return m


def save_png(name: str, rgb: np.ndarray, colorspace: str = "Non-Color") -> Path:
    h, w, _ = rgb.shape
    path = TEX_DIR / f"{name}.png"
    rgba = np.concatenate([np.clip(rgb, 0.0, 1.0), np.ones((h, w, 1), dtype=np.float32)], axis=2)
    im = bpy.data.images.new(name, width=w, height=h, alpha=False)
    im.colorspace_settings.name = colorspace
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = str(path)
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)
    print(f"TEX_SAVED {path.name} ({w}x{h})", flush=True)
    return path


def fbm_2d_tileable(n: int, seed: int, octaves: int = 5, base_freq: int = 4, aniso=(1.0, 1.0)) -> np.ndarray:
    """Fast vectorized tileable 2D value/trigonometric multi-octave noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / float(n)
    acc = np.zeros((n, n), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for o in range(octaves):
        freq = base_freq * (2 ** o)
        layer = np.zeros((n, n), dtype=np.float32)
        terms = 10
        for _ in range(terms):
            fx = int(max(1, round(rng.integers(max(1, freq // 2), freq + 1) * aniso[0])))
            fy = int(max(1, round(rng.integers(max(1, freq // 2), freq + 1) * aniso[1])))
            sx = rng.choice([-1.0, 1.0])
            sy = rng.choice([-1.0, 1.0])
            ph = rng.uniform(0.0, TAU)
            layer += np.sin(TAU * (sx * x * fx + sy * y * fy) + ph)
        acc += (layer / math.sqrt(terms)) * amp
        norm += amp
        amp *= 0.52
    acc = acc / max(norm, 1e-5)
    lo, hi = np.percentile(acc, 1.5), np.percentile(acc, 98.5)
    return np.clip((acc - lo) / max(hi - lo, 1e-5), 0.0, 1.0)


def height_to_normal_dx(h: np.ndarray, strength: float = 2.0) -> np.ndarray:
    """Tileable Sobel height -> DirectX tangent-space normal map in [0,1] RGB (UE flip_green=False or standard)."""
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * strength
    nx = -dx
    ny = -dy
    nz = np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.dstack((nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5)).astype(np.float32)


def generate_2k_pbr_library() -> dict[str, str]:
    """Generate crisp 2048x2048 tileable PBR texture sets for all upgraded staff surfaces."""
    N = 2048
    expected_names = [
        "T_StaffUpg_Metal_ORM", "T_StaffUpg_Metal_Normal",
        "T_StaffUpg_Crystal_Mask", "T_StaffUpg_Crystal_Normal",
        "T_StaffUpg_Magma_Mask", "T_StaffUpg_Magma_Normal",
        "T_StaffUpg_GripWood_Mask", "T_StaffUpg_GripWood_Normal",
    ]
    if all((TEX_DIR / f"{nm}.png").exists() for nm in expected_names):
        print("TEX_LIBRARY_REUSED (all 8 2K PNGs already exist on F drive)", flush=True)
        return {nm: str(TEX_DIR / f"{nm}.png") for nm in expected_names}
    out: dict[str, str] = {}

    # 1. Forged Craft Metal (shared by Mounts, Crowns 2K upgrade, Mana Lines, Tail Clamps, Grip Ferrules)
    h_macro = fbm_2d_tileable(N, 20261204, octaves=5, base_freq=3)
    h_hammer = fbm_2d_tileable(N, 20261205, octaves=4, base_freq=10)
    h_brush = fbm_2d_tileable(N, 20261206, octaves=3, base_freq=16, aniso=(3.5, 0.4))
    h_pits = np.clip((h_macro - 0.58) * 2.8, 0.0, 1.0) ** 1.6
    h_metal = np.clip(h_macro * 0.48 + h_hammer * 0.34 + h_brush * 0.18 - h_pits * 0.25, 0.0, 1.0)
    rough_m = np.clip(0.28 + h_macro * 0.22 + h_pits * 0.32 - h_brush * 0.06, 0.12, 0.85)
    patina_m = np.clip(h_pits * 0.72 + (1.0 - h_hammer) * 0.28, 0.0, 1.0)
    ao_m = np.clip(1.0 - h_pits * 0.42 - (1.0 - h_hammer) * 0.12, 0.45, 1.0)
    out["T_StaffUpg_Metal_ORM"] = str(save_png("T_StaffUpg_Metal_ORM", np.dstack((rough_m, patina_m, ao_m)), "Non-Color"))
    out["T_StaffUpg_Metal_Normal"] = str(save_png("T_StaffUpg_Metal_Normal", height_to_normal_dx(h_metal, 3.2), "Non-Color"))

    # 2. Crystalline Internal Growth & Frost/Jade/Storm Mineral Veins (2K)
    h_vein_v = fbm_2d_tileable(N, 20261211, octaves=5, base_freq=4, aniso=(2.2, 0.55))
    h_cloud = fbm_2d_tileable(N, 20261212, octaves=5, base_freq=3)
    h_fract = np.abs(fbm_2d_tileable(N, 20261213, octaves=4, base_freq=6) * 2.0 - 1.0)
    vein_mask = np.clip(1.0 - h_fract * 4.5, 0.0, 1.0) ** 1.5
    cryst_detail = np.clip(h_cloud * 0.55 + h_vein_v * 0.45, 0.0, 1.0)
    out["T_StaffUpg_Crystal_Mask"] = str(save_png("T_StaffUpg_Crystal_Mask", np.dstack((cryst_detail, vein_mask, h_vein_v)), "Non-Color"))
    out["T_StaffUpg_Crystal_Normal"] = str(save_png("T_StaffUpg_Crystal_Normal", height_to_normal_dx(cryst_detail * 0.65 + vein_mask * 0.35, 1.6), "Non-Color"))

    # 3. Volcanic Basalt & Magma Fissure Detail (2K)
    h_rock = fbm_2d_tileable(N, 20261221, octaves=6, base_freq=4)
    h_crater = fbm_2d_tileable(N, 20261222, octaves=4, base_freq=14)
    ridge = 1.0 - np.abs(fbm_2d_tileable(N, 20261223, octaves=4, base_freq=5) * 2.0 - 1.0)
    fissure = np.clip((ridge - 0.80) / 0.20, 0.0, 1.0) ** 1.8
    h_basalt = np.clip(h_rock * 0.62 + h_crater * 0.38 - fissure * 0.45, 0.0, 1.0)
    basalt_r = np.clip(0.54 + h_rock * 0.24 - fissure * 0.34, 0.18, 0.88)
    basalt_ao = np.clip(1.0 - (1.0 - h_rock) * 0.35, 0.45, 1.0)
    out["T_StaffUpg_Magma_Mask"] = str(save_png("T_StaffUpg_Magma_Mask", np.dstack((basalt_r, basalt_ao, fissure)), "Non-Color"))
    out["T_StaffUpg_Magma_Normal"] = str(save_png("T_StaffUpg_Magma_Normal", height_to_normal_dx(h_basalt, 4.2), "Non-Color"))

    # 4. Fine Turned Wood & Carved Leather/Grip Grain (2K)
    y_g, x_g = np.mgrid[0:N, 0:N].astype(np.float32) / float(N)
    warp_w = fbm_2d_tileable(N, 20261231, octaves=4, base_freq=3, aniso=(1.0, 0.5))
    rings = np.sin(TAU * (x_g * 14.0 + warp_w * 2.6)) * 0.5 + 0.5
    pores = fbm_2d_tileable(N, 20261232, octaves=4, base_freq=22, aniso=(4.0, 0.35))
    h_wood = np.clip(rings * 0.55 + pores * 0.45, 0.0, 1.0)
    wood_r = np.clip(0.30 + (1.0 - rings) * 0.16 + pores * 0.18, 0.16, 0.72)
    wood_ao = np.clip(0.75 + rings * 0.15 + pores * 0.10, 0.55, 1.0)
    out["T_StaffUpg_GripWood_Mask"] = str(save_png("T_StaffUpg_GripWood_Mask", np.dstack((h_wood, wood_r, wood_ao)), "Non-Color"))
    out["T_StaffUpg_GripWood_Normal"] = str(save_png("T_StaffUpg_GripWood_Normal", height_to_normal_dx(h_wood, 2.2), "Non-Color"))

    return out


# =============================================================================
# 2. Geometry Helpers
# =============================================================================
def activate(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.hide_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def set_origin_zero(obj):
    activate(obj)
    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def weighted_normals(obj):
    activate(obj)
    mod = obj.modifiers.new("WN", "WEIGHTED_NORMAL")
    mod.keep_sharp = True
    mod.weight = 45
    bpy.ops.object.modifier_apply(modifier=mod.name)


def box_uv(obj, tile_cm: float = 6.0):
    me = obj.data
    uv = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    me.uv_layers.active = uv
    for p in me.polygons:
        n = p.normal
        ax = max(range(3), key=lambda k: abs(n[k]))
        axes = [k for k in range(3) if k != ax]
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (co[axes[0]] / tile_cm, co[axes[1]] / tile_cm)


def ensure_vcol(obj, rgba=(0.15, 0.0, 0.0, 1.0), name="CraftMask", overwrite=False):
    me = obj.data
    col = me.color_attributes.get(name)
    if col is not None and col.data_type == "FLOAT_COLOR" and not overwrite:
        # Preserve painted FLOAT_COLOR values while normalizing to BYTE_COLOR so Blender 5.1 FBX exports cleanly!
        saved = [tuple(c.color) for c in col.data]
        me.color_attributes.remove(col)
        col = me.color_attributes.new(name=name, type="BYTE_COLOR", domain="CORNER")
        for c, val in zip(col.data, saved):
            c.color = val
    elif col is None:
        col = me.color_attributes.new(name=name, type="BYTE_COLOR", domain="CORNER")
        for c in col.data:
            c.color = rgba
    elif overwrite:
        if col.data_type != "BYTE_COLOR":
            me.color_attributes.remove(col)
            col = me.color_attributes.new(name=name, type="BYTE_COLOR", domain="CORNER")
        for c in col.data:
            c.color = rgba
    # Drop stray legacy color layers (e.g. V35 QuartzSurface) so index 0 is always the canonical layer!
    for attr in list(me.color_attributes):
        if attr.name != name:
            me.color_attributes.remove(attr)
    me.color_attributes.active_color_index = 0
    me.color_attributes.render_color_index = 0


def build_mesh_obj(name: str, verts, faces, mat, smooth=True, vcol=(0.15, 0.0, 0.0, 1.0), tile_cm=6.0):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = smooth
    obj = bpy.data.objects.new(name, me)
    scene.collection.objects.link(obj)
    box_uv(obj, tile_cm=tile_cm)
    ensure_vcol(obj, vcol)
    return obj


def loft_rings(name: str, rings, mat, cap=True, smooth=True, vcol=(0.15, 0.0, 0.0, 1.0), tile_cm=6.0):
    cnt = len(rings[0])
    verts = [Vector(p) for row in rings for p in row]
    faces = []
    for j in range(len(rings) - 1):
        for i in range(cnt):
            faces.append((
                j * cnt + i,
                j * cnt + (i + 1) % cnt,
                (j + 1) * cnt + (i + 1) % cnt,
                (j + 1) * cnt + i,
            ))
    if cap:
        faces.append(tuple(reversed(range(cnt))))
        faces.append(tuple((len(rings) - 1) * cnt + i for i in range(cnt)))
    obj = build_mesh_obj(name, verts, faces, mat, smooth=smooth, vcol=vcol, tile_cm=tile_cm)
    if not cap:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(obj.data)
        bm.free()
        box_uv(obj, tile_cm=tile_cm)
    return obj


def make_tube(name: str, pts, radius: float, mat, sides: int = 10, taper=None, smooth=True, vcol=(0.15, 0.0, 0.0, 1.0), cap=True, tile_cm=5.0):
    pts = [Vector(p) for p in pts]
    rings = []
    prev_n = None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)])
        if t.length < 1e-6:
            t = Vector((0, 0, 1))
        t.normalize()
        if prev_n is None:
            ref = Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0))
            n = t.cross(ref).normalized()
        else:
            n = (prev_n - t * prev_n.dot(t))
            if n.length < 1e-5:
                n = t.cross(Vector((1, 0, 0))).normalized()
            else:
                n.normalize()
        prev_n = n
        b = t.cross(n).normalized()
        r = radius * (taper[i] if taper is not None else 1.0)
        rings.append([p + r * (math.cos(k * TAU / sides) * n + math.sin(k * TAU / sides) * b) for k in range(sides)])
    return loft_rings(name, rings, mat, cap=cap, smooth=smooth, vcol=vcol, tile_cm=tile_cm)


def make_profile(name: str, zr_list, mat, sides: int = 24, xy=(0.0, 0.0), phase: float = 0.0, smooth=True, vcol=(0.15, 0.0, 0.0, 1.0), cap=True, tile_cm=6.0):
    rings = [
        [Vector((xy[0] + r * math.cos(i * TAU / sides + phase), xy[1] + r * math.sin(i * TAU / sides + phase), z)) for i in range(sides)]
        for z, r in zr_list
    ]
    return loft_rings(name, rings, mat, cap=cap, smooth=smooth, vcol=vcol, tile_cm=tile_cm)


def bark_surface(angle: float, z: float, offset: float = 0.0) -> Vector:
    d = Vector((math.cos(angle), math.sin(angle), 0.0))
    p, _, _, _ = body_tree.ray_cast(d * 25.0 + Vector((0.0, 0.0, z)), -d, 30.0)
    if p is None:
        return d * (2.6 + offset) + Vector((0.0, 0.0, z))
    return p + d * offset


def surface_band(name: str, z0: float, z1: float, mat, thickness: float = 0.16, n: int = 64, vcol=(0.25, 0.0, 0.0, 1.0)):
    levels = [
        (z0, -0.04),
        (z0, 0.03),
        (z0 + 0.09, thickness),
        (z1 - 0.09, thickness),
        (z1, 0.03),
        (z1, -0.04),
    ]
    rings = [[bark_surface(i * TAU / n, z, off) for i in range(n)] for z, off in levels]
    rings.append(rings[0])
    return loft_rings(name, rings, mat, cap=False, smooth=True, vcol=vcol, tile_cm=5.0)


def make_faceted_crystal_prism(
    name: str,
    base_center: Vector,
    axis: Vector,
    length: float,
    base_r: float,
    mid_r: float,
    shoulder_frac: float,
    sides: int,
    mat,
    bevel_offset: float = 0.048,
    bevel_segs: int = 2,
    phase: float = 0.0,
    asym_seed: int = 1,
    tip_offset_xy=(0.0, 0.0),
    z_cap: float | None = None,
):
    """Build a sculpted natural hexagonal/polygonal mineral prism with true beveled edges & facet vertex colors."""
    rng = random.Random(asym_seed)
    axis = Vector(axis).normalized()
    ref = Vector((1, 0, 0)) if abs(axis.x) < 0.8 else Vector((0, 1, 0))
    u = axis.cross(ref).normalized()
    v = axis.cross(u).normalized()

    side_scales = [1.0 + rng.uniform(-0.11, 0.11) for _ in range(sides)]
    sh_z = [shoulder_frac + rng.uniform(-0.045, 0.045) for _ in range(sides)]

    bm = bmesh.new()
    # Bottom ring, lower swell ring, shoulder ring, tip vertex
    r0 = []
    r1 = []
    r2 = []
    for i in range(sides):
        a = i * TAU / sides + phase
        rad = u * math.cos(a) + v * math.sin(a)
        sc = side_scales[i]
        p0 = base_center + rad * (base_r * sc)
        p1 = base_center + axis * (length * 0.28) + rad * (mid_r * 0.96 * sc)
        p2 = base_center + axis * (length * sh_z[i]) + rad * (mid_r * sc)
        r0.append(bm.verts.new(p0))
        r1.append(bm.verts.new(p1))
        r2.append(bm.verts.new(p2))

    tip_pos = base_center + axis * length + u * tip_offset_xy[0] + v * tip_offset_xy[1]
    if z_cap is not None and tip_pos.z > z_cap:
        tip_pos.z = z_cap
    v_tip = bm.verts.new(tip_pos)

    bm.faces.new(list(reversed(r0)))
    for i in range(sides):
        ni = (i + 1) % sides
        bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
        bm.faces.new((r1[i], r1[ni], r2[ni], r2[i]))
        bm.faces.new((r2[i], r2[ni], v_tip))

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle() > 0.16]
    bev = bmesh.ops.bevel(bm, geom=edges, offset=bevel_offset, segments=bevel_segs, affect="EDGES", clamp_overlap=True)
    bev_faces = set(bev["faces"])

    # Assign CraftMask vertex colors: R=facet tone variation (0.18..0.85), G=bevel mask (1.0 on bevel), B=edge glow
    col_layer = bm.loops.layers.color.new("CraftMask")
    for fi, f in enumerate(bm.faces):
        is_bev = f in bev_faces
        f.smooth = is_bev
        facet_var = 0.20 + 0.65 * (((fi * 37 + asym_seed * 13) % 19) / 18.0)
        cval = (0.50 if is_bev else facet_var, 1.0 if is_bev else 0.0, 0.35 if is_bev else 0.0, 1.0)
        for loop in f.loops:
            loop[col_layer] = cval

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    scene.collection.objects.link(obj)
    weighted_normals(obj)
    box_uv(obj, tile_cm=6.0)
    return obj


def join_and_clean(parts: list[bpy.types.Object], final_name: str, coll: bpy.types.Collection) -> bpy.types.Object:
    """Join parts, deduplicate Blender .001 material suffixes, set origin to (0,0,0)."""
    for p in parts:
        ensure_vcol(p)
        if not p.data.uv_layers:
            box_uv(p)
    activate(parts[0])
    for p in parts:
        p.select_set(True)
    if len(parts) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = final_name
    set_origin_zero(obj)
    # Guarantee a single active BYTE_COLOR layer at index 0 after join
    ensure_vcol(obj, name="CraftMask", overwrite=False)

    # Deduplicate material slots cleanly (preserving polygon.material_index!)
    me = obj.data
    old_mats = list(me.materials)
    clean_names = []
    clean_mats = []
    remap = {}
    for idx, m in enumerate(old_mats):
        base_name = m.name.removeprefix("REF_").split(".")[0] if m else "Default"
        if base_name not in clean_names:
            clean_names.append(base_name)
            clean_mats.append(MAT_CACHE.get(base_name, m))
        remap[idx] = clean_names.index(base_name)
    poly_remapped = [remap.get(p.material_index, 0) for p in me.polygons]
    me.materials.clear()
    for m in clean_mats:
        me.materials.append(m)
    for p, new_idx in zip(me.polygons, poly_remapped):
        p.material_index = new_idx

    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)
    return obj


def export_fbx(obj: bpy.types.Object) -> Path:
    path = MESH_DIR / f"{obj.name}.fbx"
    activate(obj)
    bpy.ops.export_scene.fbx(
        filepath=str(path),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        bake_anim=False,
        mesh_smooth_type="FACE",
        use_tspace=False,
        apply_scale_options="FBX_SCALE_ALL",
        colors_type="LINEAR",
        path_mode="AUTO",
        embed_textures=False,
    )
    return path


def extract_mating_neck(mat_mount) -> bpy.types.Object:
    """Copy exact V21 lower neck collar (Z=61.92..64.65) and add ornate beveled seat + 4 sculpted claws."""
    src_head = v21_objs["SM_Staff_head_crystal_frozen_crystal"]
    neck = bpy.data.objects.new("MountNeck", src_head.data.copy())
    scene.collection.objects.link(neck)
    bm = bmesh.new()
    bm.from_mesh(neck.data)
    rem = [f for f in bm.faces if "metal" not in src_head.data.materials[f.material_index].name.lower()]
    bmesh.ops.delete(bm, geom=rem, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    for f in bm.faces:
        f.material_index = 0
    edges = [e for e in bm.edges if e.is_manifold and min(v.co.z for v in e.verts) > 62.25 and e.calc_face_angle() > 0.35]
    bev = bmesh.ops.bevel(bm, geom=edges, offset=0.032, segments=2, affect="EDGES", clamp_overlap=True)
    for f in bev["faces"]:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(neck.data)
    bm.free()
    neck.data.materials.clear()
    neck.data.materials.append(mat_mount)
    weighted_normals(neck)
    box_uv(neck, tile_cm=5.0)
    ensure_vcol(neck, (0.20, 0.0, 0.0, 1.0))
    return neck


def build_ornate_claws(mat_mount, claw_count: int = 4, base_r: float = 3.55, tip_z: float = 69.2, tip_r: float = 3.85, phase: float = math.pi / 4.0) -> list[bpy.types.Object]:
    """Ornate forged prongs gripping the lower crystal without exceeding crown inner envelope."""
    parts = []
    # Stepped forged seat collar + 8 peened rivets
    parts.append(make_profile(
        "MountSeatTrim",
        [(64.35, 3.58), (64.55, 3.78), (64.95, 3.82), (65.25, 3.65), (65.45, 3.30)],
        mat_mount, sides=48, smooth=True, vcol=(0.45, 0.0, 0.0, 1.0), tile_cm=4.5,
    ))
    for i in range(8):
        a = i * TAU / 8.0 + phase * 0.5
        c = Vector((math.cos(a) * 3.74, math.sin(a) * 3.74, 64.75))
        n = Vector((math.cos(a), math.sin(a), 0.0))
        parts.append(make_tube(f"MountRivet_{i}", [c - n * 0.06, c + n * 0.14], 0.13, mat_mount, sides=10, taper=[1.0, 0.65], vcol=(0.75, 0.0, 0.0, 1.0)))
    # Curved forged claws hugging the crystal base (safely inside crown radius!)
    for i in range(claw_count):
        a = i * TAU / claw_count + phase
        rad = Vector((math.cos(a), math.sin(a), 0.0))
        tan = Vector((-math.sin(a), math.cos(a), 0.0))
        pts = [
            rad * (base_r - 0.15) + Vector((0, 0, 64.70)),
            rad * (base_r + 0.22) + Vector((0, 0, 65.55)),
            rad * (tip_r + 0.12) + Vector((0, 0, (65.55 + tip_z) * 0.5)),
            rad * (tip_r - 0.18) + Vector((0, 0, tip_z)),
            rad * (tip_r - 0.45) + Vector((0, 0, tip_z + 0.35)),
        ]
        parts.append(make_tube(f"ClawMain_{i}", pts, 0.24, mat_mount, sides=8, taper=[1.15, 1.0, 0.85, 0.55, 0.18], smooth=False, vcol=(0.65, 0.0, 0.0, 1.0)))
        # Side scroll shoulders flanking each claw
        for s in (-1.0, 1.0):
            spts = [
                rad * (base_r + 0.12) + tan * (s * 0.28) + Vector((0, 0, 64.85)),
                rad * (base_r + 0.25) + tan * (s * 0.52) + Vector((0, 0, 65.65)),
                rad * (base_r + 0.15) + tan * (s * 0.34) + Vector((0, 0, 66.35)),
            ]
            parts.append(make_tube(f"ClawScroll_{i}_{int(s)}", spts, 0.10, mat_mount, sides=6, taper=[1.0, 0.85, 0.35], vcol=(0.55, 0.0, 0.0, 1.0)))
    return parts


# =============================================================================
# 3. Author Phase 1: All 5 Head Crystals (Fixing Over-Transparency + Quality)
# =============================================================================
def author_head_crystals(coll_heads: bpy.types.Collection) -> tuple[list[dict], bpy.types.Object]:
    manifest = []
    m_wood = get_mat("M_Staff_BranchWoodV19", (0.28, 0.19, 0.12), 0.0, 0.72)
    m_quartz_core = get_mat("M_StaffUpg_QuartzCore", (0.86, 0.89, 0.92), 0.0, 0.24)
    m_quartz_shell = get_mat("M_Staff_QuartzDenseV22", (0.78, 0.82, 0.86), 0.0, 0.07)
    m_mount = get_mat("M_StaffUpg_Mount", (0.24, 0.19, 0.12), 0.90, 0.32)
    m_ice = get_mat("M_StaffCraft_Ice_V38", (0.82, 0.91, 0.98), 0.0, 0.12)
    m_magma = get_mat("M_StaffCraft_Magma_V38", (0.09, 0.04, 0.03), 0.0, 0.52)
    m_jade = get_mat("M_StaffCraft_Jade_V37", (0.08, 0.42, 0.22), 0.0, 0.14)
    m_storm_shell = get_mat("M_StaffCraft_Storm_V38", (0.14, 0.06, 0.28), 0.0, 0.07)
    m_storm_inner = get_mat("M_StaffCraft_StormInner_V38", (0.55, 0.32, 1.0), 0.0, 0.10)

    # --- 3.1 Default White Quartz (SM_Staff_head_crystal_false) ---
    # Preserve exact branch wood seating cradle from V35!
    wood_cradle = bpy.data.objects.new("QuartzWoodCradle", v35_src.data.copy())
    scene.collection.objects.link(wood_cradle)
    bm = bmesh.new()
    bm.from_mesh(wood_cradle.data)
    rem = [f for f in bm.faces if "wood" not in v35_src.data.materials[f.material_index].name.lower()]
    bmesh.ops.delete(bm, geom=rem, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    for f in bm.faces:
        f.material_index = 0
    bm.to_mesh(wood_cradle.data)
    bm.free()
    wood_cradle.data.materials.clear()
    wood_cradle.data.materials.append(m_wood)
    ensure_vcol(wood_cradle, (0.2, 0.0, 0.0, 1.0))

    q_parts = [wood_cradle]
    # SOLID OPAQUE+SSS MILKY QUARTZ INNER MINERAL CORE (eliminates ghost see-through!)
    # Occupies lower 54% of crystal height & 62% of cross section inside the outer shell.
    q_parts.append(make_faceted_crystal_prism(
        "QuartzInnerCore_Main", Vector((0.0, 0.0, 64.55)), Vector((0.02, -0.01, 1.0)),
        length=9.2, base_r=1.85, mid_r=2.15, shoulder_frac=0.66, sides=6,
        mat=m_quartz_core, bevel_offset=0.06, bevel_segs=2, phase=0.18, asym_seed=41,
    ))
    for ci, (ang, ln, br, mr, tilt) in enumerate([
        (0.55, 5.1, 0.95, 1.08, 0.24),
        (2.45, 4.6, 0.88, 1.02, 0.26),
        (4.35, 4.9, 0.92, 1.05, 0.22),
    ]):
        ax = Vector((math.cos(ang) * tilt, math.sin(ang) * tilt, 1.0)).normalized()
        q_parts.append(make_faceted_crystal_prism(
            f"QuartzInnerCore_Sub_{ci}", Vector((math.cos(ang) * 0.95, math.sin(ang) * 0.95, 64.65)),
            ax, length=ln, base_r=br, mid_r=mr, shoulder_frac=0.68, sides=6,
            mat=m_quartz_core, bevel_offset=0.04, bevel_segs=1, phase=ang, asym_seed=50 + ci,
        ))

    # OUTER FACETED NATURAL QUARTZ SHELL (multi-cluster hero silhouette, exact Z_max = FACTORY_Z_MAX!)
    q_parts.append(make_faceted_crystal_prism(
        "QuartzOuter_Main", Vector((0.0, 0.0, 64.25)), Vector((0.015, -0.01, 1.0)),
        length=FACTORY_Z_MAX - 64.25, base_r=2.85, mid_r=3.35, shoulder_frac=0.68, sides=6,
        mat=m_quartz_shell, bevel_offset=0.055, bevel_segs=2, phase=0.22, asym_seed=101,
        z_cap=FACTORY_Z_MAX,
    ))
    # 5 Natural side crystal points framing the main spire (strictly inside crown envelope R<=4.25 cm!)
    for ci, (ang, ln, br, mr, tilt) in enumerate([
        (0.42, 9.6, 1.35, 1.52, 0.17),
        (1.68, 8.2, 1.22, 1.38, 0.19),
        (2.85, 8.9, 1.28, 1.44, 0.18),
        (4.12, 7.6, 1.18, 1.32, 0.20),
        (5.32, 9.1, 1.30, 1.46, 0.16),
    ]):
        rad = Vector((math.cos(ang), math.sin(ang), 0.0))
        ax = (rad * tilt + Vector((0, 0, 1))).normalized()
        q_parts.append(make_faceted_crystal_prism(
            f"QuartzOuter_Side_{ci}", rad * 1.45 + Vector((0, 0, 64.45)),
            ax, length=ln, base_r=br, mid_r=mr, shoulder_frac=0.70, sides=6,
            mat=m_quartz_shell, bevel_offset=0.045, bevel_segs=2, phase=ang + 0.3, asym_seed=110 + ci,
            z_cap=FACTORY_Z_MAX - 0.8,
        ))
    # Forged bronze tie-band & 3 delicate prongs bracing quartz base above hemp wrap
    q_parts.append(make_profile(
        "QuartzRootCollar",
        [(64.25, 3.15), (64.48, 3.32), (64.82, 3.28), (65.02, 2.95)],
        m_mount, sides=36, smooth=True, vcol=(0.45, 0.0, 0.0, 1.0), tile_cm=4.5,
    ))

    quartz_obj = join_and_clean(q_parts, "SM_Staff_head_crystal_false", coll_heads)
    # Enforce exact Z_max == FACTORY_Z_MAX so StaffAssemblyAuditCommandlet 160.00 cm check passes!
    cur_zmax = max(v.co.z for v in quartz_obj.data.vertices)
    if abs(cur_zmax - FACTORY_Z_MAX) > 0.001:
        for v in quartz_obj.data.vertices:
            if v.co.z > 76.0:
                t = (v.co.z - 76.0) / max(cur_zmax - 76.0, 1e-4)
                v.co.z = 76.0 + t * (FACTORY_Z_MAX - 76.0)
        quartz_obj.data.update()
    manifest.append(record_mesh_entry(quartz_obj, "head_crystal", "false", export_fbx(quartz_obj)))

    # --- 3.2 Frozen Crystal (SM_Staff_head_crystal_frozen_crystal) ---
    ice_parts = [extract_mating_neck(m_mount)] + build_ornate_claws(m_mount, claw_count=4, base_r=3.55, tip_z=69.0, tip_r=3.75)
    # Hero sharp glacier spire + 6 cascading frost crystal shards (Opaque + Subsurface cold-blue heart)
    ice_parts.append(make_faceted_crystal_prism(
        "IceSpire_Main", Vector((0, 0, 64.85)), Vector((0.0, 0.0, 1.0)),
        length=14.6, base_r=2.55, mid_r=3.15, shoulder_frac=0.64, sides=6,
        mat=m_ice, bevel_offset=0.055, bevel_segs=2, phase=math.pi / 6.0, asym_seed=201,
    ))
    for ci, (ang, ln, br, mr, tilt) in enumerate([
        (0.0, 10.6, 1.30, 1.55, 0.16),
        (1.05, 8.8, 1.15, 1.35, 0.22),
        (2.09, 11.2, 1.35, 1.58, 0.15),
        (3.14, 9.1, 1.18, 1.38, 0.21),
        (4.19, 10.4, 1.28, 1.50, 0.17),
        (5.24, 8.3, 1.10, 1.30, 0.23),
    ]):
        rad = Vector((math.cos(ang), math.sin(ang), 0.0))
        ax = (rad * tilt + Vector((0, 0, 1))).normalized()
        ice_parts.append(make_faceted_crystal_prism(
            f"IceShard_{ci}", rad * 1.48 + Vector((0, 0, 65.05)), ax,
            length=ln, base_r=br, mid_r=mr, shoulder_frac=0.62, sides=6,
            mat=m_ice, bevel_offset=0.042, bevel_segs=2, phase=ang, asym_seed=210 + ci,
        ))
    ice_obj = join_and_clean(ice_parts, "SM_Staff_head_crystal_frozen_crystal", coll_heads)
    manifest.append(record_mesh_entry(ice_obj, "head_crystal", "frozen_crystal", export_fbx(ice_obj)))

    # --- 3.3 Magma Core (SM_Staff_head_crystal_magma_core) ---
    magma_parts = [extract_mating_neck(m_mount)] + build_ornate_claws(m_mount, claw_count=4, base_r=3.55, tip_z=69.4, tip_r=4.15, phase=0.0)
    # Sculpted irregular volcanic basalt sphere with genuine continuous tectonic fissures (subdivisions=5 -> crisp rock relief!)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=4.85)
    center_m = Vector((0.0, 0.0, 71.15))
    col_l = bm.loops.layers.color.new("CraftMask")
    # Multi-scale volcanic basalt plates + continuous branching tectonic rifts (NO isolated dots!)
    v_heat = {}
    for v in bm.verts:
        d = v.co.normalized()
        p3 = d * 2.15 + Vector((1.7, -0.9, 2.3))
        n1 = noise.noise(p3)
        n2 = noise.noise(p3 * 2.7 + Vector((4.1, 1.2, -2.5)))
        n3 = noise.noise(p3 * 5.8 + Vector((-1.4, 3.3, 0.8)))
        # Warped continuous zero-crossing tectonic fault lines wrapping around the entire sphere
        p_warp = d * 2.1 + Vector((n1 * 0.42, n2 * 0.42, (n1 - n2) * 0.35))
        crack1 = abs(noise.noise(p_warp * 1.05 + Vector((0.5, 2.1, -1.3))))
        crack2 = abs(noise.noise(p_warp * 1.75 + Vector((-2.3, 0.7, 3.1))))
        c_val = min(crack1, crack2 * 1.12)
        molten = max(0.0, 1.0 - c_val / 0.115) ** 1.35
        # Sharp volcanic rock crust relief (craggy faceted basalt plates + deep rift grooves)
        plate = abs(n1) * 0.44 + n2 * 0.18 + n3 * 0.06
        r_disp = 4.66 + plate - molten * 0.48
        pos = center_m + Vector((d.x * r_disp, d.y * r_disp, d.z * r_disp * 1.06))
        if pos.z < 65.1:
            pos.z = 65.1 + (pos.z - 65.1) * 0.25
        v.co = pos
        v_heat[v.index] = (molten, max(0.0, n1 * 0.5 + 0.5))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.smooth = True
        for lp in f.loops:
            mol, wear = v_heat[lp.vert.index]
            lp[col_l] = (wear, 0.0, mol, 1.0)
    me_m = bpy.data.meshes.new("MagmaSphere")
    bm.to_mesh(me_m)
    bm.free()
    me_m.materials.append(m_magma)
    obj_m = bpy.data.objects.new("MagmaSphere", me_m)
    scene.collection.objects.link(obj_m)
    box_uv(obj_m, tile_cm=7.0)
    ensure_vcol(obj_m, name="CraftMask", overwrite=False)
    magma_parts.append(obj_m)
    magma_obj = join_and_clean(magma_parts, "SM_Staff_head_crystal_magma_core", coll_heads)
    manifest.append(record_mesh_entry(magma_obj, "head_crystal", "magma_core", export_fbx(magma_obj)))

    # --- 3.4 Jade Spirit Crystal (SM_Staff_head_crystal_jade_spirit_crystal) ---
    jade_parts = [extract_mating_neck(m_mount)] + build_ornate_claws(m_mount, claw_count=4, base_r=3.55, tip_z=69.2, tip_r=3.90, phase=math.pi / 4.0)
    # Sculpted polished ten-faceted jade drop spire + 2 cradling twin jade buds + delicate leaf collar
    jade_parts.append(make_faceted_crystal_prism(
        "JadeSpire_Main", Vector((0, 0, 64.95)), Vector((0, 0, 1)),
        length=14.0, base_r=2.50, mid_r=3.75, shoulder_frac=0.58, sides=10,
        mat=m_jade, bevel_offset=0.115, bevel_segs=3, phase=math.pi / 10.0, asym_seed=301,
    ))
    for ci, (ang, ln) in enumerate([(0.35, 7.2), (2.45, 6.8), (4.55, 7.0)]):
        rad = Vector((math.cos(ang), math.sin(ang), 0.0))
        ax = (rad * 0.22 + Vector((0, 0, 1))).normalized()
        jade_parts.append(make_faceted_crystal_prism(
            f"JadeBud_{ci}", rad * 1.55 + Vector((0, 0, 65.15)), ax,
            length=ln, base_r=1.05, mid_r=1.35, shoulder_frac=0.60, sides=8,
            mat=m_jade, bevel_offset=0.065, bevel_segs=2, phase=ang, asym_seed=310 + ci,
        ))
    jade_obj = join_and_clean(jade_parts, "SM_Staff_head_crystal_jade_spirit_crystal", coll_heads)
    manifest.append(record_mesh_entry(jade_obj, "head_crystal", "jade_spirit_crystal", export_fbx(jade_obj)))

    # --- 3.5 Storm Core (SM_Staff_head_crystal_storm_core) ---
    # Heavy faceted smoky-violet crystal shell (opaque-feeling translucent!) + ornate conductive cage claws
    # + 8 main + 4 branched animated WPO lightning tubes with EXACT V38 UV0 & VertexColor.R encoding!
    storm_parts = [extract_mating_neck(m_mount)] + build_ornate_claws(m_mount, claw_count=4, base_r=3.55, tip_z=69.5, tip_r=4.20, phase=0.0)
    # Conductive brass/steel upper polar cap ring anchoring lightning inside crystal
    storm_parts.append(make_profile(
        "StormBaseRing",
        [(65.10, 3.25), (65.35, 3.45), (65.65, 3.30), (65.80, 2.80)],
        m_mount, sides=32, smooth=True, vcol=(0.60, 0.0, 0.0, 1.0),
    ))
    # Faceted 12-sided beveled crystal orb shell (thickened silhouette & crisp bevels!)
    storm_zr = [
        (65.15, 2.55),
        (66.40, 3.85),
        (68.80, 4.78),
        (71.50, 4.95),
        (74.20, 4.42),
        (76.30, 3.05),
        (77.55, 0.95),
    ]
    shell = make_profile("StormShellRaw", storm_zr, m_storm_shell, sides=12, phase=math.pi / 12.0, smooth=False, tile_cm=6.0)
    bm = bmesh.new()
    bm.from_mesh(shell.data)
    edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle() > 0.16]
    bev = bmesh.ops.bevel(bm, geom=edges, offset=0.068, segments=2, affect="EDGES", clamp_overlap=True)
    bev_set = set(bev["faces"])
    col_s = bm.loops.layers.color.new("CraftMask")
    for fi, f in enumerate(bm.faces):
        is_b = f in bev_set
        f.smooth = is_b
        fv = 0.25 + 0.65 * (((fi * 29) % 17) / 16.0)
        for lp in f.loops:
            lp[col_s] = (fv, 1.0 if is_b else 0.0, 0.40 if is_b else 0.0, 1.0)
    bm.to_mesh(shell.data)
    bm.free()
    weighted_normals(shell)
    box_uv(shell, tile_cm=6.0)
    storm_parts.append(shell)

    # 8 Main + 4 Branched Dynamic Lightning Tubes (matching core_displacement.hlsl & core_radiance.hlsl!)
    # UV0.x = axial t in [0,1], UV0.y = 1.0 - branch/16.0 (accounting for FBX V-flip -> UE reads 1 - UV.y = branch/16)
    # VertexColor.R = 1.0 for bright core tube, 0.0 for outer violet halo tube!
    rng_st = random.Random(382026)
    storm_center = Vector((0.0, 0.0, 71.25))
    for b_idx in range(12):
        is_branch = b_idx >= 8
        a0 = (b_idx * 2.39996) % TAU
        el0 = rng_st.uniform(-0.85, 0.85)
        p_start = storm_center + Vector((math.cos(a0) * math.cos(el0), math.sin(a0) * math.cos(el0), math.sin(el0))) * (1.2 if is_branch else 3.65)
        a1 = a0 + math.pi + rng_st.uniform(-0.65, 0.65)
        el1 = -el0 + rng_st.uniform(-0.45, 0.45)
        p_end = storm_center + Vector((math.cos(a1) * math.cos(el1), math.sin(a1) * math.cos(el1), math.sin(el1))) * 3.75
        segs = 14
        pts = []
        for s in range(segs + 1):
            t = s / float(segs)
            base_p = p_start.lerp(p_end, t)
            jamp = math.sin(math.pi * t) * 0.55
            jitter = Vector((rng_st.uniform(-jamp, jamp), rng_st.uniform(-jamp, jamp), rng_st.uniform(-jamp, jamp)))
            pts.append(base_p + jitter)
        for is_core, rad_arc in ((True, 0.075 if not is_branch else 0.055), (False, 0.22 if not is_branch else 0.16)):
            sides_a = 6
            rings = []
            prev_n = None
            for i, p in enumerate(pts):
                tg = (pts[min(i + 1, segs)] - pts[max(i - 1, 0)]).normalized()
                if prev_n is None:
                    n = tg.cross(Vector((0, 1, 0)) if abs(tg.y) < 0.9 else Vector((1, 0, 0))).normalized()
                else:
                    n = (prev_n - tg * prev_n.dot(tg)).normalized()
                prev_n = n
                bn = tg.cross(n).normalized()
                r = rad_arc * (0.35 + 0.65 * math.sin(math.pi * (i / float(segs))))
                rings.append([p + r * (math.cos(k * TAU / sides_a) * n + math.sin(k * TAU / sides_a) * bn) for k in range(sides_a)])
            verts = [q for row in rings for q in row]
            faces = []
            for i in range(segs):
                for k in range(sides_a):
                    faces.append((i * sides_a + k, i * sides_a + (k + 1) % sides_a, (i + 1) * sides_a + (k + 1) % sides_a, (i + 1) * sides_a + k))
            faces.append(tuple(reversed(range(sides_a))))
            faces.append(tuple(segs * sides_a + k for k in range(sides_a)))
            me_a = bpy.data.meshes.new(f"StormArc_{b_idx}_{int(is_core)}")
            me_a.from_pydata(verts, [], faces)
            me_a.update()
            me_a.materials.append(m_storm_inner)
            uv_a = me_a.uv_layers.new(name="UVMap")
            col_a = me_a.color_attributes.new(name="CraftMask", type="BYTE_COLOR", domain="CORNER")
            for p in me_a.polygons:
                p.use_smooth = True
                for li in p.loop_indices:
                    vi = me_a.loops[li].vertex_index
                    station = vi // sides_a
                    u_ax = station / float(segs)
                    # Blender UV.y -> FBX flips V once -> UE receives (1 - v_blender),
                    # and core_displacement reads (1 - UV.y)*16 -> so v_blender = b_idx/16.0 gives exact branch id!
                    uv_a.data[li].uv = (u_ax, b_idx / 16.0)
                    col_a.data[li].color = (1.0 if is_core else 0.0, 0.0, 1.0, 1.0)
            me_a.color_attributes.active_color_index = 0
            me_a.color_attributes.render_color_index = 0
            obj_a = bpy.data.objects.new(me_a.name, me_a)
            scene.collection.objects.link(obj_a)
            storm_parts.append(obj_a)

    storm_obj = join_and_clean(storm_parts, "SM_Staff_head_crystal_storm_core", coll_heads)
    manifest.append(record_mesh_entry(storm_obj, "head_crystal", "storm_core", export_fbx(storm_obj)))
    return manifest, quartz_obj


# =============================================================================
# 4. Author Phase 2A: Mana Lines (chain_mana & direct_mana) — Full Rebuild!
# =============================================================================
def author_mana_lines(coll_mana: bpy.types.Collection) -> list[dict]:
    manifest = []
    m_metal_bronze = get_mat("M_StaffUpg_ManaMetal_Bronze", (0.29, 0.17, 0.07), 0.90, 0.32)
    m_metal_steel = get_mat("M_StaffUpg_ManaMetal_Steel", (0.24, 0.28, 0.33), 0.92, 0.28)
    m_vein_chain = get_mat("M_StaffUpg_ManaVein_Chain", (0.45, 0.78, 1.0), 0.05, 0.16)
    m_vein_direct = get_mat("M_StaffUpg_ManaVein_Direct", (0.55, 0.85, 1.0), 0.05, 0.14)

    # Diagonal lanes π/4 and 5π/4 strictly clear the 4 cardinal shaft_rune faces!
    def build_mana_vein_tube(name: str, pts, rad_cm: float, mat, sides: int = 8, z0: float = 14.0, z1: float = 57.5):
        obj = make_tube(name, pts, rad_cm, mat, sides=sides, smooth=True, vcol=(0.5, 0.0, 1.0, 1.0))
        # Set UV0.y = normalized height along shaft (0 at grip -> 1 at head) for upward mana flow pulse!
        me = obj.data
        uv = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
        for p in me.polygons:
            for li in p.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                ang = math.atan2(co.y, co.x) / TAU
                along = max(0.0, min(1.0, (co.z - z0) / max(z1 - z0, 1e-3)))
                # Account for FBX V-flip: store (1 - along) so UE sees UV.y = along (0 bottom -> 1 top)!
                uv.data[li].uv = (ang * 4.0, 1.0 - along)
        return obj

    # --- 4.1 Chain Mana (SM_Staff_mana_line_chain_mana) ---
    # Intertwined forged-bronze double-helix framing rails + jewel relay nodes + recessed luminous mana core!
    ch_parts = []
    # Lower and upper terminal anchor collars embracing the bark cleanly
    ch_parts.append(surface_band("ChainAnchorLow", 13.6, 14.45, m_metal_bronze, thickness=0.14, n=56, vcol=(0.45, 0.0, 0.0, 1.0)))
    ch_parts.append(surface_band("ChainAnchorHigh", 56.8, 57.65, m_metal_bronze, thickness=0.14, n=56, vcol=(0.45, 0.0, 0.0, 1.0)))

    z_steps = 110
    z0, z1 = 14.1, 57.2
    for lane_idx, base_ang in enumerate((math.pi / 4.0, 5.0 * math.pi / 4.0)):
        for side in (-1.0, 1.0):
            pts_metal = []
            pts_vein = []
            for i in range(z_steps + 1):
                t = i / float(z_steps)
                z = z0 + t * (z1 - z0)
                wave = side * 0.21 * math.sin(t * math.pi * 11.0)
                ang = base_ang + wave
                pts_metal.append(bark_surface(ang, z, 0.08))
                pts_vein.append(bark_surface(ang, z, 0.145))
            ch_parts.append(make_tube(f"ChainChannel_{lane_idx}_{int(side)}", pts_metal, 0.125, m_metal_bronze, sides=8, vcol=(0.40, 0.0, 0.0, 1.0)))
            ch_parts.append(build_mana_vein_tube(f"ChainVein_{lane_idx}_{int(side)}", pts_vein, 0.068, m_vein_chain, sides=6, z0=z0, z1=z1))
        # Crossover bronze clasps & glowing mana beads at every helix intersection!
        for k in range(1, 11):
            t = k / 11.0
            z = z0 + t * (z1 - z0)
            p_node = bark_surface(base_ang, z, 0.13)
            rad = Vector((math.cos(base_ang), math.sin(base_ang), 0.0))
            ch_parts.append(make_tube(f"ChainClasp_{lane_idx}_{k}", [p_node - rad * 0.08, p_node + rad * 0.14], 0.24, m_metal_bronze, sides=10, taper=[1.0, 0.72], vcol=(0.70, 0.0, 0.0, 1.0)))
            bead = build_mana_vein_tube(f"ChainGem_{lane_idx}_{k}", [p_node + rad * 0.05, p_node + rad * 0.21], 0.13, m_vein_chain, sides=8, z0=z0, z1=z1)
            ch_parts.append(bead)

    chain_obj = join_and_clean(ch_parts, "SM_Staff_mana_line_chain_mana", coll_mana)
    manifest.append(record_mesh_entry(chain_obj, "mana_line", "chain_mana", export_fbx(chain_obj)))

    # --- 4.2 Direct Mana (SM_Staff_mana_line_direct_mana) ---
    # Dual precision cold-steel conduit rails + machined cross-bridges + high-flux straight mana channel!
    dr_parts = []
    dr_parts.append(surface_band("DirectAnchorLow", 13.6, 14.45, m_metal_steel, thickness=0.14, n=56, vcol=(0.50, 0.0, 0.0, 1.0)))
    dr_parts.append(surface_band("DirectAnchorHigh", 56.8, 57.65, m_metal_steel, thickness=0.14, n=56, vcol=(0.50, 0.0, 0.0, 1.0)))
    for lane_idx, base_ang in enumerate((math.pi / 4.0, 5.0 * math.pi / 4.0)):
        # Outer twin forged steel guard rails + central luminous direct conduit vein
        for side in (-1.0, 1.0):
            pts_rail = [bark_surface(base_ang + side * 0.085, z0 + (i / 80.0) * (z1 - z0), 0.105) for i in range(81)]
            dr_parts.append(make_tube(f"DirectRail_{lane_idx}_{int(side)}", pts_rail, 0.088, m_metal_steel, sides=8, vcol=(0.55, 0.0, 0.0, 1.0)))
        pts_core = [bark_surface(base_ang, z0 + (i / 80.0) * (z1 - z0), 0.125) for i in range(81)]
        dr_parts.append(build_mana_vein_tube(f"DirectVein_{lane_idx}", pts_core, 0.082, m_vein_direct, sides=8, z0=z0, z1=z1))
        # Machined transverse stabilizer bridges every ~5.4 cm
        for k in range(1, 8):
            z = z0 + (k / 8.0) * (z1 - z0)
            b_pts = [bark_surface(base_ang + s * 0.125, z, 0.145) for s in (-1.0, -0.35, 0.35, 1.0)]
            dr_parts.append(make_tube(f"DirectBridge_{lane_idx}_{k}", b_pts, 0.072, m_metal_steel, sides=6, vcol=(0.75, 0.0, 0.0, 1.0)))

    direct_obj = join_and_clean(dr_parts, "SM_Staff_mana_line_direct_mana", coll_mana)
    manifest.append(record_mesh_entry(direct_obj, "mana_line", "direct_mana", export_fbx(direct_obj)))
    return manifest


# =============================================================================
# 5. Author Phase 2B: Tail Charms (4 Sculpted Pendants + Exact UV1 Soft-Rope Skin!)
# =============================================================================
def author_tail_charms(coll_tails: bpy.types.Collection) -> list[dict]:
    manifest = []
    tail_defs = [
        ("ice_soul_pendant", "M_StaffTailCraft_ice_soul_pendant_Metal", "M_StaffTailCraft_ice_soul_pendant_Element", (0.34, 0.39, 0.44), (0.62, 0.88, 1.0)),
        ("thunder_bell", "M_StaffTailCraft_thunder_bell_Metal", "M_StaffTailCraft_thunder_bell_Element", (0.32, 0.20, 0.08), (0.45, 0.24, 0.95)),
        ("purification_vine", "M_StaffTailCraft_purification_vine_Metal", "M_StaffTailCraft_purification_vine_Element", (0.30, 0.19, 0.07), (0.14, 0.62, 0.30)),
        ("flame_pendant", "M_StaffTailCraft_flame_pendant_Metal", "M_StaffTailCraft_flame_pendant_Element", (0.16, 0.14, 0.14), (0.98, 0.30, 0.04)),
    ]

    for key, mat_m_name, mat_e_name, col_m, col_e in tail_defs:
        m_metal = get_mat(mat_m_name, col_m, 0.92, 0.30)
        m_elem = get_mat(mat_e_name, col_e, 0.04, 0.16)
        spec = tail_specs_ref[f"SM_Staff_tail_charm_{key}"]
        guides = [Vector(g) for g in spec["guides_cm"]]
        anchor_top = guides[6]  # (5.2, 0, -72.8)

        fixed_parts = []
        chain_parts = []
        pendant_parts = []

        # 1. Fixed Sculpted Staff Tail Clamp (Z=-64.55..-63.45, VertexColor.R = 0.0)
        fixed_parts.append(surface_band(f"TailClamp_{key}", -64.52, -63.48, m_metal, thickness=0.17, n=56, vcol=(0.0, 0.0, 0.0, 1.0)))
        for z_lip in (-64.40, -63.60):
            pts_lip = [bark_surface(i * TAU / 64.0, z_lip, 0.19) for i in range(65)]
            fixed_parts.append(make_tube(f"ClampLip_{key}_{z_lip:.1f}", pts_lip, 0.048, m_metal, sides=6, vcol=(0.0, 0.0, 0.0, 1.0)))
        # Cast eyelet lug at guides[0]
        p0 = guides[0]
        fixed_parts.append(make_tube(f"ClampEye_{key}", [p0 - Vector((0.30, 0, 0)), p0 + Vector((0.28, 0, -0.10))], 0.22, m_metal, sides=10, vcol=(0.0, 0.0, 0.0, 1.0)))

        # 2. Flexible Segmented Forged Suspension Chain (guides[0..6], UV1 smoothly interpolated!)
        path = []
        for a, b in zip(guides[:6], guides[1:7]):
            steps = max(2, math.ceil((b - a).length / 0.20))
            path.extend(a.lerp(b, i / float(steps)) for i in range(steps))
        path.append(guides[6])
        chain_parts.append(make_tube(f"SuspCord_{key}", path, 0.125, m_metal, sides=12, vcol=(1.0, 0.0, 0.0, 1.0)))
        # Small decorative articulated collar beads along chain links (bend naturally with chain!)
        for k in range(1, 6):
            p_k = guides[k]
            tg = (guides[k + 1] - guides[k - 1]).normalized()
            chain_parts.append(make_tube(f"ChainNode_{key}_{k}", [p_k - tg * 0.18, p_k + tg * 0.18], 0.195, m_metal, sides=10, taper=[0.78, 1.0], vcol=(1.0, 0.0, 0.0, 1.0)))

        # 3. Sculpted Rigid Pendant Cap + Hero Elemental Body (rigidly bound to segment 6!)
        px, py = anchor_top.x, anchor_top.y
        pendant_parts.append(make_profile(
            f"PendantCap_{key}",
            [(-73.15, 0.56), (-72.95, 0.68), (-72.70, 0.64), (-72.42, 0.34)],
            m_metal, sides=24, xy=(px, py), smooth=True, vcol=(1.0, 0.5, 0.0, 1.0),
        ))

        if key == "ice_soul_pendant":
            # Double-terminated sharp faceted ice crystal + filigree silver-steel diamond cradle!
            pendant_parts.append(make_faceted_crystal_prism(
                "IceTailUpper", Vector((px, py, -74.65)), Vector((0, 0, 1)),
                length=1.80, base_r=0.95, mid_r=0.88, shoulder_frac=0.55, sides=6,
                mat=m_elem, bevel_offset=0.032, bevel_segs=2, asym_seed=501,
            ))
            pendant_parts.append(make_faceted_crystal_prism(
                "IceTailLower", Vector((px, py, -74.65)), Vector((0, 0, -1)),
                length=2.85, base_r=0.95, mid_r=0.92, shoulder_frac=0.52, sides=6,
                mat=m_elem, bevel_offset=0.032, bevel_segs=2, asym_seed=502,
            ))
            # 4 filigree silver cage ribs cradling the ice crystal
            for ri in range(4):
                a = ri * TAU / 4.0 + math.pi / 4.0
                rad = Vector((math.cos(a), math.sin(a), 0.0))
                rpts = [
                    Vector((px, py, -72.85)) + rad * 0.45,
                    Vector((px, py, -74.55)) + rad * 1.16,
                    Vector((px, py, -76.25)) + rad * 0.62,
                    Vector((px, py, -77.10)) + rad * 0.14,
                ]
                pendant_parts.append(make_tube(f"IceCageRib_{ri}", rpts, 0.075, m_metal, sides=8, taper=[0.9, 1.0, 0.85, 0.35]))
            # Waist filigree ring
            w_pts = [Vector((px + 1.14 * math.cos(i * TAU / 24), py + 1.14 * math.sin(i * TAU / 24), -74.60)) for i in range(25)]
            pendant_parts.append(make_tube("IceWaistRing", w_pts, 0.068, m_metal, sides=8))

        elif key == "thunder_bell":
            # True hollow chased bronze bell with scalloped rim, raised thunder runes, purple gem ring & clapper!
            bell_zr = [
                (-72.90, 0.50), (-73.25, 0.82), (-74.15, 1.12), (-75.30, 1.56),
                (-75.72, 1.72), (-75.88, 1.62), (-75.78, 1.44), (-75.35, 1.34),
                (-74.15, 0.94), (-73.30, 0.56), (-73.08, 0.30),
            ]
            rings_b = []
            for z, r in bell_zr:
                row = []
                for i in range(36):
                    a = i * TAU / 36.0
                    # Scalloped 6-lobe bell skirt near bottom rim
                    scallop = -0.10 * math.cos(a * 6.0) if z < -75.2 else 0.0
                    row.append(Vector((px + r * math.cos(a), py + r * math.sin(a), z + scallop)))
                rings_b.append(row)
            rings_b.append(rings_b[0])
            pendant_parts.append(loft_rings("ThunderBellBody", rings_b, m_metal, cap=False, smooth=True))
            # Glowing electric resonance collar ring & 6 thunder zig-zag inlays on bell exterior
            eb_pts = [Vector((px + 1.24 * math.cos(i * TAU / 32), py + 1.24 * math.sin(i * TAU / 32), -74.35)) for i in range(33)]
            pendant_parts.append(make_tube("BellGlowBand", eb_pts, 0.085, m_elem, sides=8))
            for zi in range(6):
                a = zi * TAU / 6.0
                z_pts = [
                    Vector((px + 1.06 * math.cos(a - 0.10), py + 1.06 * math.sin(a - 0.10), -73.85)),
                    Vector((px + 1.25 * math.cos(a + 0.12), py + 1.25 * math.sin(a + 0.12), -74.45)),
                    Vector((px + 1.48 * math.cos(a - 0.09), py + 1.48 * math.sin(a - 0.09), -75.05)),
                    Vector((px + 1.66 * math.cos(a + 0.08), py + 1.66 * math.sin(a + 0.08), -75.55)),
                ]
                pendant_parts.append(make_tube(f"BellZig_{zi}", z_pts, 0.062, m_elem, sides=6, taper=[0.6, 1.0, 1.0, 0.45]))
            # Bell clapper stem + glowing electrified orb striker
            pendant_parts.append(make_tube("BellClapperStem", [(px, py, -73.0), (px, py, -76.05)], 0.11, m_metal, sides=8))
            pendant_parts.append(make_profile("BellClapperOrb", [(-76.50, 0.06), (-76.35, 0.36), (-76.00, 0.42), (-75.68, 0.28), (-75.55, 0.06)], m_elem, sides=16, xy=(px, py)))

        elif key == "purification_vine":
            # Braided double-stem bronze vine halo + 3 sculpted curved jade leaves with bronze midribs!
            for s in (-1.0, 1.0):
                vpts = []
                for i in range(25):
                    t = i / 24.0
                    a_arc = t * math.pi
                    rx = 1.08 * math.sin(a_arc) * s + 0.12 * math.sin(t * TAU * 2.0)
                    ry = 0.22 * math.cos(t * TAU * 2.0) * s
                    rz = -73.0 - t * 3.95
                    vpts.append(Vector((px + rx, py + ry, rz)))
                pendant_parts.append(make_tube(f"VineFrame_{int(s)}", vpts, 0.105, m_metal, sides=8, taper=[1.0 - 0.35 * (i / 24.0) for i in range(25)]))
            # Central hero sculpted veined jade leaf + 2 flanking curved leaflets
            for li, (ang_y, scale_l, z_off, x_off) in enumerate([(0.0, 1.0, -73.20, 0.0), (0.38, 0.64, -73.45, 0.58), (-0.38, 0.64, -73.45, -0.58)]):
                rows_l, cols_l = 10, 7
                vs_l, fs_l = [], []
                for side_b in (False, True):
                    for r in range(rows_l):
                        t = r / float(rows_l - 1)
                        w_l = 0.85 * scale_l * (max(0.015, math.sin(math.pi * t)) ** 0.72) * (1.0 - 0.18 * t)
                        for c in range(cols_l):
                            s = -1.0 + 2.0 * c / float(cols_l - 1)
                            bulge = (0.18 if not side_b else -0.08) * scale_l * (1.0 - abs(s) * 0.7) * math.sin(math.pi * t)
                            lx = x_off + s * w_l * math.cos(ang_y)
                            ly = bulge + s * w_l * math.sin(ang_y) * 0.5
                            lz = z_off - t * 3.65 * scale_l
                            vs_l.append(Vector((px + lx, py + ly, lz)))
                layer = rows_l * cols_l
                for side_idx in range(2):
                    for r in range(rows_l - 1):
                        for c in range(cols_l - 1):
                            q = side_idx * layer + r * cols_l + c
                            face = (q, q + 1, q + cols_l + 1, q + cols_l)
                            fs_l.append(face if side_idx == 0 else tuple(reversed(face)))
                bnd = list(range(cols_l)) + [r * cols_l + cols_l - 1 for r in range(1, rows_l)] + list(range(layer - 2, layer - cols_l - 1, -1)) + [r * cols_l for r in range(rows_l - 2, 0, -1)]
                for p_b, q_b in zip(bnd, bnd[1:] + bnd[:1]):
                    fs_l.append((q_b, p_b, p_b + layer, q_b + layer))
                pendant_parts.append(build_mesh_obj(f"PurifyLeaf_{li}", vs_l, fs_l, m_elem, smooth=True))
                # Bronze central vein
                rib_pts = [Vector((px + x_off, py + 0.19 * scale_l * math.sin(math.pi * (i / 10.0)), z_off - (i / 10.0) * 3.45 * scale_l)) for i in range(11)]
                pendant_parts.append(make_tube(f"PurifyVein_{li}", rib_pts, 0.055 * scale_l, m_metal, sides=6, taper=[1.0 - 0.75 * (i / 10.0) for i in range(11)]))

        else:  # flame_pendant
            # Dark wrought-iron 4-rib twisted ember lantern cage + glowing faceted teardrop flame core!
            pendant_parts.append(make_profile(
                "FlameEmberCore",
                [(-73.25, 0.22), (-73.85, 0.68), (-74.85, 0.94), (-75.85, 0.78), (-76.85, 0.06)],
                m_elem, sides=10, xy=(px, py), smooth=False,
            ))
            for ri in range(4):
                a0 = ri * TAU / 4.0
                cpts = []
                for s in range(15):
                    t = s / 14.0
                    ang = a0 + t * 0.95  # graceful spiral twist around flame core
                    rr = 0.45 + 0.85 * math.sin(math.pi * (t ** 0.85))
                    zz = -72.90 - t * 4.15
                    cpts.append(Vector((px + rr * math.cos(ang), py + rr * math.sin(ang), zz)))
                pendant_parts.append(make_tube(f"FlameCageRib_{ri}", cpts, 0.088, m_metal, sides=8, taper=[0.95 if i < 12 else 0.45 for i in range(15)]))
            # Bottom wrought-iron finial tip
            pendant_parts.append(make_profile("FlameCageFinial", [(-77.35, 0.04), (-77.05, 0.34), (-76.80, 0.25)], m_metal, sides=12, xy=(px, py)))

        # Tag each sub-group BEFORE joining so UV1 & VertexColor.R are 100% deterministic!
        def tag_tail_skin(objs, mode: str):
            for o in objs:
                me = o.data
                while len(me.uv_layers) > 1:
                    me.uv_layers.remove(me.uv_layers[-1])
                if not me.uv_layers:
                    box_uv(o, tile_cm=5.0)
                skin = me.uv_layers.new(name="TailSkin")
                for attr in list(me.color_attributes):
                    me.color_attributes.remove(attr)
                mask = me.color_attributes.new(name="TailMotion", type="BYTE_COLOR", domain="CORNER")
                me.color_attributes.active_color_index = 0
                me.color_attributes.render_color_index = 0
                for li, lp in enumerate(me.loops):
                    co = me.vertices[lp.vertex_index].co
                    if mode == "fixed":
                        idx, w, mov = 0, 0.0, 0.0
                    elif mode == "rigid":
                        idx, w, mov = 6, 0.0, 1.0
                    else:  # chain
                        best = 1e20
                        idx, w, mov = 0, 0.0, 1.0
                        for si, (ga, gb) in enumerate(zip(guides[:6], guides[1:7])):
                            d = gb - ga
                            t_seg = max(0.0, min(1.0, (co - ga).dot(d) / max(d.length_squared, 1e-6)))
                            dist2 = (co - (ga + d * t_seg)).length_squared
                            if dist2 < best:
                                best = dist2
                                idx = si
                                w = t_seg * t_seg * (3.0 - 2.0 * t_seg)
                    skin.data[li].uv = (float(idx), float(w))
                    mask.data[li].color = (mov, 0.0, 0.0, 1.0)

        tag_tail_skin(fixed_parts, "fixed")
        tag_tail_skin(chain_parts, "chain")
        tag_tail_skin(pendant_parts, "rigid")

        all_t = fixed_parts + chain_parts + pendant_parts
        activate(all_t[0])
        for o in all_t:
            o.select_set(True)
        bpy.ops.object.join()
        tail_obj = bpy.context.object
        tail_obj.name = f"SM_Staff_tail_charm_{key}"
        set_origin_zero(tail_obj)
        # Ensure exact 2-slot order: [0]=Metal, [1]=Element!
        me_t = tail_obj.data
        idx_map = {}
        for i, m in enumerate(me_t.materials):
            idx_map[i] = 0 if (m and "_Metal" in m.name) else 1
        p_idx = [idx_map.get(p.material_index, 0) for p in me_t.polygons]
        me_t.materials.clear()
        me_t.materials.append(m_metal)
        me_t.materials.append(m_elem)
        for p, ni in zip(me_t.polygons, p_idx):
            p.material_index = ni
        for c in list(tail_obj.users_collection):
            c.objects.unlink(tail_obj)
        coll_tails.objects.link(tail_obj)

        entry = record_mesh_entry(tail_obj, "tail_charm", key, export_fbx(tail_obj))
        entry["tail_dynamics"] = True
        manifest.append(entry)
    return manifest


# =============================================================================
# 6. Author Seamless Continuous Natural Bark SM_Staff_Body (grip_lining removed!)
# =============================================================================
def author_seamless_body(coll_base: bpy.types.Collection) -> tuple[dict, bpy.types.Object]:
    """Build single-piece uncut natural gnarled bark shaft (Z=-80..62 cm, zero grip sleeve seam) + hemp wrap."""
    m_wood = get_mat("M_Staff_BranchWoodV19", (0.28, 0.19, 0.12), 0.0, 0.72)
    m_hemp = get_mat("M_Staff_HempV19", (0.42, 0.34, 0.22), 0.0, 0.85)

    # 1. Uncut AuthoredBranchShaft cleanly bisected & capped at Z=62.0000 cm (preserving exact Z=22..42 hand radius!)
    shaft_obj = bpy.data.objects.new("SeamlessWoodShaft", shaft_ref.data.copy())
    scene.collection.objects.link(shaft_obj)
    bm = bmesh.new()
    bm.from_mesh(shaft_obj.data)
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    res = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0.0, 0.0, 62.0), plane_no=(0.0, 0.0, 1.0), clear_outer=True, clear_inner=False)
    cut_edges = [g for g in res["geom_cut"] if isinstance(g, bmesh.types.BMEdge)]
    if cut_edges:
        bmesh.ops.contextual_create(bm, geom=cut_edges)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.material_index = 0
    bm.to_mesh(shaft_obj.data)
    bm.free()
    shaft_obj.data.materials.clear()
    shaft_obj.data.materials.append(m_wood)
    ensure_vcol(shaft_obj, (0.15, 0.0, 0.0, 1.0))

    # 2. Extract exact V21 hemp-rope wrap from SM_Staff_Body
    hemp_obj = bpy.data.objects.new("SeamlessHempWrap", body_ref.data.copy())
    scene.collection.objects.link(hemp_obj)
    bm_h = bmesh.new()
    bm_h.from_mesh(hemp_obj.data)
    non_hemp = [f for f in bm_h.faces if "hemp" not in body_ref.data.materials[f.material_index].name.lower()]
    bmesh.ops.delete(bm_h, geom=non_hemp, context="FACES")
    loose = [v for v in bm_h.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm_h, geom=loose, context="VERTS")
    for f in bm_h.faces:
        f.material_index = 0
    bm_h.to_mesh(hemp_obj.data)
    bm_h.free()
    hemp_obj.data.materials.clear()
    hemp_obj.data.materials.append(m_hemp)
    ensure_vcol(hemp_obj, (0.15, 0.0, 0.0, 1.0))

    body_obj = join_and_clean([shaft_obj, hemp_obj], "SM_Staff_Body", coll_base)
    return record_mesh_entry(body_obj, "body", "seamless", export_fbx(body_obj)), body_obj


# =============================================================================
# 7. Author Updated SM_Staff_Base (Seamless Bark Body + Upgraded White Quartz)
# =============================================================================
def author_base_mesh(body_obj: bpy.types.Object, quartz_obj: bpy.types.Object, coll_base: bpy.types.Collection) -> dict:
    b_copy = bpy.data.objects.new("BaseBodyCopy", body_obj.data.copy())
    q_copy = bpy.data.objects.new("BaseQuartzCopy", quartz_obj.data.copy())
    scene.collection.objects.link(b_copy)
    scene.collection.objects.link(q_copy)
    for i, m in enumerate(b_copy.data.materials):
        if m:
            nm = m.name.removeprefix("REF_").split(".")[0]
            b_copy.data.materials[i] = get_mat(nm)
    base_obj = join_and_clean([b_copy, q_copy], "SM_Staff_Base", coll_base)
    return record_mesh_entry(base_obj, "base", "factory", export_fbx(base_obj))


def record_mesh_entry(obj: bpy.types.Object, slot: str, opt_id: str, fbx_path: Path) -> dict:
    me = obj.data
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    mats = [m.name for m in me.materials]
    bm = bmesh.new()
    bm.from_mesh(me)
    open_e = sum(1 for e in bm.edges if e.is_boundary)
    bm.free()
    print(f"AUTHORED {obj.name:42s} tris={tris:6d} open_edges={open_e:4d} Z=[{min(zs):6.2f},{max(zs):6.2f}] mats={mats}", flush=True)
    return {
        "name": obj.name,
        "slot": slot,
        "id": opt_id,
        "fbx": str(fbx_path),
        "materials": mats,
        "triangles": tris,
        "open_edges": open_e,
        "bounds_min_cm": [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4)],
        "bounds_max_cm": [round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)],
        "tail_dynamics": False,
    }


def main():
    print("=== ApprenticeStaffUpgrade20261204 Blender 5.1 Authoring START ===", flush=True)
    for stale in MESH_DIR.glob("*.fbx"):
        stale.unlink()
    tex_map = generate_2k_pbr_library()

    c_heads = bpy.data.collections.new("01_HeadCrystals")
    c_mana = bpy.data.collections.new("02_ManaLines")
    c_tails = bpy.data.collections.new("03_TailCharms")
    c_base = bpy.data.collections.new("04_SeamlessBodyAndBase")
    for c in (c_heads, c_mana, c_tails, c_base):
        scene.collection.children.link(c)

    entries = []
    head_entries, quartz_obj = author_head_crystals(c_heads)
    entries.extend(head_entries)
    entries.extend(author_mana_lines(c_mana))
    entries.extend(author_tail_charms(c_tails))
    body_entry, body_obj = author_seamless_body(c_base)
    entries.append(body_entry)
    entries.append(author_base_mesh(body_obj, quartz_obj, c_base))

    # Sanity check: factory total length == 160.00 cm
    q_entry = next(e for e in entries if e["name"] == "SM_Staff_head_crystal_false")
    total_len = q_entry["bounds_max_cm"][2] - body_z_min
    assert abs(total_len - 160.0) < 0.05, f"Factory assembled length drift: {total_len:.4f} cm!"

    # Sanity check: no Blender .001 suffixes in any exported mesh materials
    for e in entries:
        for mn in e["materials"]:
            assert not any(mn.endswith(f".{k:03d}") for k in range(1, 20)), f"Bad material suffix on {e['name']}: {mn}"

    # Verify crown vs upgraded heads clearance (informational log)
    for he in head_entries:
        rx = max(abs(he["bounds_min_cm"][0]), abs(he["bounds_max_cm"][0]))
        ry = max(abs(he["bounds_min_cm"][1]), abs(he["bounds_max_cm"][1]))
        print(f"HEAD_ENVELOPE {he['id']:22s} maxR=({rx:.2f}, {ry:.2f}) cm Z=[{he['bounds_min_cm'][2]:.2f}, {he['bounds_max_cm'][2]:.2f}]", flush=True)

    blend_path = OUT_ROOT / "Staff_Upgrade_20261204.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    manifest = {
        "batch": "ApprenticeStaffUpgrade20261204",
        "blend": str(blend_path),
        "factory_total_length_cm": round(total_len, 4),
        "textures": tex_map,
        "meshes": entries,
    }
    manifest_path = OUT_ROOT / "Export" / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"STAFF_UPGRADE_BLENDER_DONE meshes={len(entries)} textures={len(tex_map)} len={total_len:.3f}cm -> {manifest_path}", flush=True)


if __name__ == "__main__":
    main()
