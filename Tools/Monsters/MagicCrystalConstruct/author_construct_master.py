"""Blender 5.1 Photorealistic Geological Master Authoring Script
for QuarryCavern Boss 「魔晶构造体 (MagicCrystalConstruct)」 — Dual-Phase Production V1.

Authors & exports strictly to F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MagicCrystalConstruct/:
  1. Phase 1 Mountain-Shaped Crystal Mound (StaticMesh, 3 explicit LODs, Non-Nanite):
       - SM_MagicCrystalConstruct_Phase1Mound_LOD{0,1,2}.fbx
       - ~430 cm wide x ~365 cm tall grounded mountain monolith:
         * Layered sheared dark quarry basalt strata + scree boulder base skirt (Z=0 grounded)
         * Asymmetric towering raw hexagonal quartz crystal crown peak + flanking clusters
         * Deep front fractured geode rift with inward-curving crystal fangs & recessed vortex core
         * Rear craggy basalt wall with fault fissures & glowing rear pressure vent
  2. Phase 1 / Death Shatter Rigid Chunks (4 unique fractured basalt + crystal StaticMeshes):
       - SM_MagicCrystalConstruct_Debris_{01..04}.fbx (each w/ explicit LOD1)
  3. Phase 2 Awakened Floating Construct (SkeletalMesh, 39 semantic rigid bones, 3 explicit LODs):
       - SK_MagicCrystalConstruct_Phase2_LOD{0,1,2}.fbx
       - ~310 cm hovering total height (Z=24..334 cm above Root Z=0):
         * Anti-cartoon raw geological sculpting: craggy fractured basalt inner spine/ribcage/collar/
           pelvis/joint-sockets fused with rough asymmetric multi-tiered cleaved sapphire quartz
           crystal clusters (ZERO smooth toy armor slabs, ZERO cartoonish flat wrist rings!)
         * 12 independently rigged floating wing-spires (Wing_L1..L6, Wing_R1..R6) with secondary
           parasitic crystal buds & fractured mineral roots
         * Detached floating bicep shards, jagged crested forearm gauntlets, articulated 5-fingered
           basalt-and-quartz clawed hands, hovering stalactite-like tapered crystal leg blades,
           and orbiting suspended basalt/crystal debris specks
         * 100% RIGID per-segment skinning -> ZERO rubbery crystal deformation!
  4. Ethereal Orbiting Blue Glow Aura Shells (StaticMeshes, CastShadow=False, Additive HLSL):
       - SM_MagicCrystalConstruct_Phase1Aura.fbx (layered misty ethereal blue ribbons & crown haze)
       - SM_MagicCrystalConstruct_Phase2Aura.fbx (swirling ethereal blue aura filaments around torso,
         wing-roots, detached wrists & hovering lower legs)

Material Slot & Vertex Color Contracts (100% zero-new-VRAM reuse of approved project shaders!):
  - Mat_HostRock    -> /Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_HostRock
                       VC: R=EdgeWear (>38 deg ridge), G=BVH CreviceAO, B=BlockSeed, A=CrystalProx
                       UV: continuous world-meter box projection (~100 cm/tile -> crisp 4K quarry cliff!)
  - Mat_BlueCrystal -> /Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_Crystal
                       VC: R=root_proximity (1=basalt seam -> 0=tip), G=edge_sharpness,
                           B=spire_seed, A=tip_thinness (0=root -> 1=tip; guarantees R*A <= 0.14!)
                       UV: world-meter planar facet projection (~85 cm/tile -> crisp internal fractures!)
  - Mat_VortexCore  -> /Game/Monsters/MineZombies/MagicCrystalConstruct/Materials/M_MagicCrystalConstruct_VortexCore
                       UV: polar/radial disk centered at (0.5, 0.5)
  - Mat_EtherealAura-> /Game/Monsters/MineZombies/MagicCrystalConstruct/Materials/M_MagicCrystalConstruct_EtherealAura

Coordinate Convention (1:1 identical to BlueCrystalOreSpider):
  - Blender Metric scale_length = 0.01 (1 BU = 1 cm = 1 UE cm)
  - Front = -Y, Left = +X, Right = -X, Up = +Z
  - Export axis_forward='-Y', axis_up='Z' -> mount in UE with Yaw = -90 deg to face Actor +X.

Run:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python-exit-code 1 ^
      --python D:/FPS3D/FPSGAME/Tools/Monsters/MagicCrystalConstruct/author_construct_master.py
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SRC_ROOT     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MagicCrystalConstruct")
MASTER_DIR   = SRC_ROOT / "BlenderMaster"
EXP_P1_DIR   = SRC_ROOT / "Exports" / "Phase1"
EXP_P2_DIR   = SRC_ROOT / "Exports" / "Phase2"
EXP_PROP_DIR = SRC_ROOT / "Exports" / "Props"
EXP_VFX_DIR  = SRC_ROOT / "Exports" / "VFX"
PROD_DIR     = Path(r"F:\FPSGAMEData\ArtProduction\MagicCrystalConstruct\V1_20261209")

for _d in (MASTER_DIR, EXP_P1_DIR, EXP_P2_DIR, EXP_PROP_DIR, EXP_VFX_DIR, PROD_DIR):
    _d.mkdir(parents=True, exist_ok=True)

MAT_ROCK   = "Mat_HostRock"
MAT_CRY    = "Mat_BlueCrystal"
MAT_VORTEX = "Mat_VortexCore"
MAT_AURA   = "Mat_EtherealAura"


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


# ---------------------------------------------------------------------------
# Deterministic 3D Geological Noise (Strata + Ridged Cleavage + Fractures)
# ---------------------------------------------------------------------------
def _hash3(ix: int, iy: int, iz: int, seed: int) -> float:
    n = (ix * 374761393 + iy * 668265263 + iz * 2147483647 + seed * 1597334677) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF) / float(0x1000000)


def value_noise_3d(p: Vector, freq: float, seed: int) -> float:
    x, y, z = p.x * freq, p.y * freq, p.z * freq
    ix, iy, iz = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = x - ix, y - iy, z - iz
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    uz = fz * fz * (3.0 - 2.0 * fz)
    c000 = _hash3(ix,     iy,     iz,     seed)
    c100 = _hash3(ix + 1, iy,     iz,     seed)
    c010 = _hash3(ix,     iy + 1, iz,     seed)
    c110 = _hash3(ix + 1, iy + 1, iz,     seed)
    c001 = _hash3(ix,     iy,     iz + 1, seed)
    c101 = _hash3(ix + 1, iy,     iz + 1, seed)
    c011 = _hash3(ix,     iy + 1, iz + 1, seed)
    c111 = _hash3(ix + 1, iy + 1, iz + 1, seed)
    x00 = c000 + (c100 - c000) * ux
    x10 = c010 + (c110 - c010) * ux
    x01 = c001 + (c101 - c001) * ux
    x11 = c011 + (c111 - c011) * ux
    y0 = x00 + (x10 - x00) * uy
    y1 = x01 + (x11 - x01) * uy
    return (y0 + (y1 - y0) * uz) * 2.0 - 1.0


def ridged_rock_fbm(p: Vector, base_freq: float, seed: int) -> float:
    """Multi-octave sharp-ridged cleavage + horizontal quarry strata."""
    v1 = 1.0 - abs(value_noise_3d(p, base_freq, seed))
    v2 = 1.0 - abs(value_noise_3d(p, base_freq * 2.15, seed + 17))
    v3 = value_noise_3d(p, base_freq * 4.5, seed + 53)
    # Stratified quarry bedding planes tilted slightly
    strata_z = p.z * 0.085 + p.x * 0.012 - p.y * 0.015
    strata = math.sin(strata_z) * 0.35 + math.sin(strata_z * 2.3 + 0.9) * 0.18
    return (v1 * v1 * 0.52 + v2 * v2 * 0.28 + v3 * 0.20) * 2.0 - 1.0 + strata * 0.42


def make_ortho_basis(axis: Vector) -> tuple[Vector, Vector, Vector]:
    z = axis.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    x = ref.cross(z).normalized()
    y = z.cross(x).normalized()
    return x, y, z


# ---------------------------------------------------------------------------
# Blender Material Setup (Clean viewport/blend preview + exact UE slot names)
# ---------------------------------------------------------------------------
def create_preview_materials() -> dict[str, bpy.types.Material]:
    mats = {}
    specs = [
        (MAT_ROCK,   (0.11, 0.12, 0.135, 1.0), 0.88, 0.02, (0.0, 0.0, 0.0), 0.0),
        (MAT_CRY,    (0.03, 0.10, 0.30,  1.0), 0.24, 0.04, (0.04, 0.20, 0.60), 0.35),
        (MAT_VORTEX, (0.12, 0.42, 0.85,  1.0), 0.15, 0.00, (0.20, 0.65, 1.00), 2.5),
        (MAT_AURA,   (0.08, 0.45, 0.95,  1.0), 0.20, 0.00, (0.12, 0.55, 1.00), 1.6),
    ]
    for name, col, rough, met, em_col, em_str in specs:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = met
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (em_col[0], em_col[1], em_col[2], 1.0)
            bsdf.inputs["Emission Strength"].default_value = em_str
        mats[name] = m
    return mats


# ---------------------------------------------------------------------------
# Geological BMesh Builders (Watertight, Zero Cartoon Smoothness!)
# ---------------------------------------------------------------------------
def _get_vc_layers(bm: bmesh.types.BMesh):
    fl = bm.verts.layers.float
    return (
        fl.get("vc_r") or fl.new("vc_r"),
        fl.get("vc_g") or fl.new("vc_g"),
        fl.get("vc_b") or fl.new("vc_b"),
        fl.get("vc_a") or fl.new("vc_a"),
    )


def _get_bone_layer(bm: bmesh.types.BMesh):
    il = bm.verts.layers.int
    return il.get("bone_id") or il.new("bone_id")


def add_quarry_basalt_slab(
    bm: bmesh.types.BMesh,
    center: Vector,
    radii: Vector,
    rot_mat: Matrix,
    rng: random.Random,
    bone_id: int = 0,
    subdiv: int = 3,
    cleave_planes: int = 7,
    disp_amp: float = 0.16,
    mat_idx: int = 0,
    flatten_bottom_z: float | None = None,
) -> list[bmesh.types.BMVert]:
    """Sculpts a hyper-realistic angular chiseled quarry basalt rock block:
    - Subdivided geodesic hull sheared by oblique geological fracture cleavage planes
    - Ridged multifractal + stratified bedding displacement
    - Sharp chiseled rock planes & realistic scree flat-base option (zero cartoon blobs!)
    """
    lr, lg, lb, la = _get_vc_layers(bm)
    l_bone = _get_bone_layer(bm)
    seed = rng.randint(100, 999999)
    block_seed = rng.uniform(0.08, 0.92)

    ret = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    verts = ret["verts"]
    # Random geological fracture cleavage planes in local unit sphere space
    planes = []
    for _ in range(cleave_planes):
        n = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)))
        if n.length < 1e-4:
            n = Vector((0.0, 0.0, 1.0))
        n.normalize()
        d = rng.uniform(0.64, 0.88)
        planes.append((n, d))

    # Shear & sculpt in local space, then transform to world
    for v in verts:
        p = v.co.copy()
        # Apply oblique planar cleavage cuts (creates realistic sharp quarry slab faces!)
        for pn, pd in planes:
            proj = p.dot(pn)
            if proj > pd:
                # Flatten strongly onto cleavage plane with tiny rough step
                p -= pn * (proj - pd) * 0.86
        # Non-uniform radii
        p = Vector((p.x * radii.x, p.y * radii.y, p.z * radii.z))
        # Rotate to world orientation & translate
        wp = center + (rot_mat @ p)
        # Ridged rock strata + micro fracture displacement along local normal
        n_dir = (rot_mat @ v.co.normalized()).normalized()
        avg_r = (radii.x + radii.y + radii.z) / 3.0
        nval = ridged_rock_fbm(wp, base_freq=0.042 / max(0.35, avg_r / 35.0), seed=seed)
        wp += n_dir * (nval * avg_r * disp_amp)
        if flatten_bottom_z is not None and wp.z < flatten_bottom_z:
            # Grounded scree skirt flares slightly outward at Z=0
            depth = flatten_bottom_z - wp.z
            xy = Vector((wp.x - center.x, wp.y - center.y, 0.0))
            if xy.length > 1e-3:
                wp += xy.normalized() * min(depth * 0.45, 18.0)
            wp.z = flatten_bottom_z
        v.co = wp
        v[lr] = 0.0
        v[lg] = 1.0
        v[lb] = block_seed
        v[la] = 0.0
        v[l_bone] = bone_id

    vset = set(verts)
    for f in bm.faces:
        if f.verts[0] in vset:
            f.material_index = mat_idx
            f.smooth = False  # Crisp faceted quarry rock normal breaks!
    return verts


def add_geological_quartz_spire(
    bm: bmesh.types.BMesh,
    base_pos: Vector,
    direction: Vector,
    radius: float,
    length: float,
    rng: random.Random,
    bone_id: int = 0,
    recess_cm: float = 4.0,
    sides: int = 6,
    taper: float = 0.82,
    mat_idx: int = 1,
    chip_intensity: float = 0.14,
    double_terminated: bool = False,
    root_crust_strength: float = 1.0,
) -> list[bmesh.types.BMVert]:
    """Sculpts a natural, raw, anti-cartoon geological hexagonal sapphire quartz prism:
    - Asymmetric natural quartz cross-section (irregular prism face widths)
    - Multi-ring stepped quartz growth striations & subtle organic lean/twist
    - Multi-facet oblique chisel termination (NEVER a single cartoon cone!)
    - Localized ridge chips & micro fracture bevels
    - Exact M_BlueCrystalKnight_Crystal V3 Vertex Colors (R*A <= 0.14 guaranteed!)
    """
    lr, lg, lb, la = _get_vc_layers(bm)
    l_bone = _get_bone_layer(bm)
    x_ax, y_ax, z_ax = make_ortho_basis(direction)
    spire_seed = rng.uniform(0.05, 0.95)
    root_pos = base_pos - z_ax * recess_cm
    total_len = length + recess_cm

    # Asymmetric irregular quartz face angles & radii (natural crystal habit)
    base_ang = rng.uniform(0.0, math.tau)
    ang_offsets = sorted([base_ang + (i + rng.uniform(-0.14, 0.14)) * (math.tau / sides) for i in range(sides)])
    radii_mult = [rng.uniform(0.76, 1.24) for _ in range(sides)]
    # Slight asymmetric natural bend/lean along shaft
    lean_vec = (x_ax * rng.uniform(-0.07, 0.07) + y_ax * rng.uniform(-0.07, 0.07)) * length
    twist_total = rng.uniform(-0.14, 0.14)

    # 6 longitudinal rings for crisp stepped quartz growth striae + oblique chisel crown!
    # Strictly inverse VC.r vs VC.a -> r*a <= 0.12 everywhere (triggers custom basalt-to-sapphire fusion!)
    if double_terminated:
        ring_h   = [0.07, 0.18, 0.44, 0.72, 0.86, 0.94]
        ring_s   = [0.62, 1.06, 1.12 * taper, 1.00 * taper, 0.78 * taper, 0.42 * taper]
        ring_vcr = [0.18 * root_crust_strength, 0.34 * root_crust_strength, 0.14 * root_crust_strength, 0.00, 0.00, 0.00]
        ring_vcg = [0.78, 0.46, 0.62, 0.82, 0.92, 0.97]
        ring_vca = [0.42, 0.24, 0.56, 0.78, 0.90, 0.97]
    else:
        ring_h   = [0.00, 0.13, 0.36, 0.64, 0.83, 0.93]
        ring_s   = [1.18, 1.08, 1.04 * taper, 0.94 * taper, 0.72 * taper, 0.36 * taper]
        ring_vcr = [1.00 * root_crust_strength, 0.84 * root_crust_strength, 0.28 * root_crust_strength, 0.04 * root_crust_strength, 0.00, 0.00]
        ring_vcg = [0.04, 0.20, 0.52, 0.78, 0.92, 0.97]
        ring_vca = [0.00, 0.08, 0.36, 0.70, 0.88, 0.96]

    # Pick 1-2 oblique chisel planes on the upper crown (gives authentic asymmetric natural crystal tip!)
    chisel_ang = rng.uniform(0.0, math.tau)
    chisel_tilt = rng.uniform(0.10, 0.22)
    # Optional chipped ridge index
    chip_side = rng.randrange(sides)
    chip_ring = rng.choice([2, 3, 4])

    rings: list[list[bmesh.types.BMVert]] = []
    created: list[bmesh.types.BMVert] = []
    for ri, (hf, sf, vr, vg, va) in enumerate(zip(ring_h, ring_s, ring_vcr, ring_vcg, ring_vca)):
        ring = []
        # Subtle quartz growth step-ridge irregularity
        step_jit = rng.uniform(-0.045, 0.045) if 1 <= ri <= 4 else 0.0
        for si in range(sides):
            ang = ang_offsets[si] + twist_total * hf
            r_loc = radius * sf * radii_mult[si] * (1.0 + step_jit)
            h_loc = hf
            # Oblique crystal termination height asymmetry on top rings
            if ri >= 4:
                h_loc = clamp(h_loc + math.cos(ang - chisel_ang) * chisel_tilt * (ri - 3) * 0.35, 0.62, 0.985)
            # Localized geological chip notch on one ridge (kills cartoon perfection!)
            if si == chip_side and ri == chip_ring:
                r_loc *= (1.0 - chip_intensity * rng.uniform(0.6, 1.25))
            p = (
                root_pos
                + z_ax * (total_len * h_loc)
                + lean_vec * (hf * hf)
                + (x_ax * math.cos(ang) + y_ax * math.sin(ang)) * r_loc
            )
            v = bm.verts.new(p)
            v[lr], v[lg], v[lb], v[la] = vr, vg, spire_seed, va
            v[l_bone] = bone_id
            ring.append(v)
            created.append(v)
        rings.append(ring)

    # Skewed chisel apex (not dead-center cone!)
    tip_skew = (x_ax * math.cos(chisel_ang) + y_ax * math.sin(chisel_ang)) * (radius * rng.uniform(0.14, 0.32))
    v_tip = bm.verts.new(root_pos + z_ax * total_len + lean_vec + tip_skew)
    v_tip[lr], v_tip[lg], v_tip[lb], v_tip[la] = 0.0, 1.0, spire_seed, 1.0
    v_tip[l_bone] = bone_id

    if double_terminated:
        bot_skew = -(x_ax * math.cos(chisel_ang) + y_ax * math.sin(chisel_ang)) * (radius * 0.16)
        v_bot = bm.verts.new(root_pos - z_ax * (length * 0.04) + bot_skew)
        v_bot[lr], v_bot[lg], v_bot[lb], v_bot[la] = 0.0, 0.94, spire_seed, 0.85
    else:
        v_bot = bm.verts.new(root_pos - z_ax * (radius * 0.55))
        v_bot[lr], v_bot[lg], v_bot[lb], v_bot[la] = 1.0 * root_crust_strength, 0.0, spire_seed, 0.0
    v_bot[l_bone] = bone_id
    created.extend([v_tip, v_bot])

    new_faces = []
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for si in range(sides):
            sn = (si + 1) % sides
            f = bm.faces.new((r0[si], r0[sn], r1[sn], r1[si]))
            f.material_index = mat_idx
            f.smooth = False
            new_faces.append(f)

    # Top & bottom watertight caps
    top_r = rings[-1]
    bot_r = rings[0]
    for si in range(sides):
        sn = (si + 1) % sides
        ft = bm.faces.new((top_r[si], top_r[sn], v_tip))
        ft.material_index = mat_idx
        ft.smooth = False
        new_faces.append(ft)
        fb = bm.faces.new((bot_r[sn], bot_r[si], v_bot))
        fb.material_index = mat_idx
        fb.smooth = False
        new_faces.append(fb)

    # True geometric micro-bevel on sharp quartz prism ridges so UE5 ClearCoat catches realistic mineral edges!
    c_edges = list({e for f in new_faces for e in f.edges if e.calc_face_angle(0.0) > math.radians(24.0)})
    if c_edges and radius >= 3.2:
        try:
            bev = bmesh.ops.bevel(
                bm, geom=c_edges, offset=min(radius * 0.085, 1.35),
                offset_type="OFFSET", segments=1, profile=0.5,
                affect="EDGES", clamp_overlap=True,
            )
            for nv in bev.get("verts", []):
                nv[l_bone] = bone_id
                nv[lb] = spire_seed
                nv[lg] = clamp(nv[lg] + 0.16)
            for nf in bev.get("faces", []):
                nf.material_index = mat_idx
                nf.smooth = False
        except Exception:
            pass

    return created


def add_crystal_cluster_with_buds(
    bm: bmesh.types.BMesh,
    base_pos: Vector,
    direction: Vector,
    radius: float,
    length: float,
    rng: random.Random,
    bone_id: int = 0,
    n_buds: int = 3,
    recess_cm: float = 4.0,
    double_terminated: bool = False,
    root_crust_strength: float = 1.0,
    mat_idx: int = 1,
) -> list[bmesh.types.BMVert]:
    """Creates a realistic main quartz prism flanked by asymmetric parasitic micro-crystal buds
    growing out of the root seam (key to breaking smooth cartoon silhouettes!)."""
    all_v = add_geological_quartz_spire(
        bm, base_pos, direction, radius, length, rng,
        bone_id=bone_id, recess_cm=recess_cm, sides=rng.choice([6, 6, 7]),
        taper=rng.uniform(0.76, 0.90), mat_idx=mat_idx,
        double_terminated=double_terminated, root_crust_strength=root_crust_strength,
    )
    x_ax, y_ax, z_ax = make_ortho_basis(direction)
    for bi in range(n_buds):
        ang = (bi + rng.uniform(-0.32, 0.32)) * (math.tau / max(1, n_buds)) + rng.uniform(0, 0.6)
        radial = x_ax * math.cos(ang) + y_ax * math.sin(ang)
        tilt = rng.uniform(0.16, 0.42)
        b_dir = (z_ax + radial * tilt).normalized()
        b_off = radial * (radius * rng.uniform(0.42, 0.78)) + z_ax * (length * rng.uniform(-0.04, 0.14))
        b_rad = radius * rng.uniform(0.32, 0.56)
        b_len = length * rng.uniform(0.28, 0.54)
        all_v.extend(add_geological_quartz_spire(
            bm, base_pos + b_off, b_dir, b_rad, b_len, rng,
            bone_id=bone_id, recess_cm=recess_cm * 0.75, sides=6,
            taper=rng.uniform(0.74, 0.88), mat_idx=mat_idx,
            double_terminated=False, root_crust_strength=min(1.0, root_crust_strength * 1.05),
        ))
    return all_v


def add_vortex_core_mesh(
    bm: bmesh.types.BMesh,
    center: Vector,
    normal_dir: Vector,
    radius: float,
    depth: float,
    bone_id: int,
    mat_idx: int = 2,
    is_sphere_volume: bool = False,
) -> list[bmesh.types.BMVert]:
    """Creates recessed volumetric multi-layered swirling vortex core geometry with clean polar UV."""
    lr, lg, lb, la = _get_vc_layers(bm)
    l_bone = _get_bone_layer(bm)
    x_ax, y_ax, z_ax = make_ortho_basis(normal_dir)
    created = []
    if is_sphere_volume:
        # Concave-dished double-layered volumetric core shell (reads richly from front, 3/4, side & back vent!)
        for layer_scale, z_off in ((1.0, 0.0), (0.68, 0.0)):
            ret = bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=radius * layer_scale)
            vs = ret["verts"]
            for v in vs:
                v.co = center + Vector((v.co.x, v.co.y * 0.82, v.co.z * 1.08))
                v[lr], v[lg], v[lb], v[la] = 0.0, 1.0, 0.5, 1.0 if layer_scale < 0.9 else 0.75
                v[l_bone] = bone_id
            vset = set(vs)
            for f in bm.faces:
                if f.verts[0] in vset:
                    f.material_index = mat_idx
                    f.smooth = True
            created.extend(vs)
        return created

    # 2 nested watertight flattened biconvex energy-core lenses inside geode cavity (0 open edges!)
    for layer_idx, (r_mul, d_off) in enumerate([(1.0, 0.0), (0.74, -depth * 0.42)]):
        ret = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=radius * r_mul)
        vs = ret["verts"]
        for v in vs:
            p = v.co
            rad_frac = clamp(math.hypot(p.x, p.y) / max(1e-4, radius * r_mul))
            wp = center + x_ax * p.x + y_ax * p.y + z_ax * (d_off + p.z * 0.24)
            v.co = wp
            v[lr], v[lg], v[lb], v[la] = 1.0 - rad_frac * 0.85, 1.0, float(layer_idx) * 0.5, 1.0 - rad_frac
            v[l_bone] = bone_id
        vset = set(vs)
        for f in bm.faces:
            if f.verts[0] in vset:
                f.material_index = mat_idx
                f.smooth = True
        created.extend(vs)
    return created


# ---------------------------------------------------------------------------
# Geological Post-Process: Outward Normals + World-Scale UVs + BVH Rock AO/Wear
# ---------------------------------------------------------------------------
def finalize_geological_bmesh(
    bm: bmesh.types.BMesh,
    rock_mat_idx: int = 0,
    cry_mat_idx: int = 1,
    vortex_mat_idx: int = 2,
    vortex_center: Vector | None = None,
    vortex_radius: float = 40.0,
    rock_uv_scale_cm: float = 110.0,
    cry_uv_scale_cm: float = 82.0,
    bake_rock_bvh: bool = True,
):
    """Computes outward normals, crisp world-scale non-stretched UVs, and real BVH-raycasted
    CreviceAO / EdgeWear / CrystalProx vertex colors for M_BlueCrystalSpider_HostRock."""
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    lr, lg, lb, la = _get_vc_layers(bm)
    uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")

    # Classify rock vs crystal vertices
    rock_verts = set()
    cry_verts = set()
    for f in bm.faces:
        if f.material_index == rock_mat_idx:
            for v in f.verts:
                rock_verts.add(v)
        elif f.material_index == cry_mat_idx:
            for v in f.verts:
                cry_verts.add(v)

    # 1. Rock EdgeWear (>38 deg chiseled slab edges) + BVH CreviceAO + CrystalProx staining
    if bake_rock_bvh and rock_verts:
        # Build BVH for full mesh (occlusion) and crystal-only faces (crystal proximity staining)
        bvh_all = BVHTree.FromBMesh(bm)
        cry_coords = [v.co.copy() for v in cry_verts]
        cry_bvh = None
        if cry_verts:
            bm_c = bmesh.new()
            vmap = {}
            for f in bm.faces:
                if f.material_index == cry_mat_idx:
                    fvs = []
                    for v in f.verts:
                        if v.index not in vmap:
                            vmap[v.index] = bm_c.verts.new(v.co)
                        fvs.append(vmap[v.index])
                    try:
                        bm_c.faces.new(fvs)
                    except ValueError:
                        pass
            bm_c.verts.ensure_lookup_table()
            bm_c.faces.ensure_lookup_table()
            if len(bm_c.faces) > 0:
                cry_bvh = BVHTree.FromBMesh(bm_c)
            bm_c.free()

        # 12 Fibonacci hemisphere directions for fast authentic BVH Crevice AO
        fib_dirs = []
        golden = math.pi * (3.0 - math.sqrt(5.0))
        for i in range(12):
            y = 1.0 - (i / 11.0) * 0.85  # upper hemisphere bias
            r = math.sqrt(max(0.0, 1.0 - y * y))
            th = golden * i
            fib_dirs.append(Vector((math.cos(th) * r, math.sin(th) * r, y)).normalized())

        for v in rock_verts:
            # Edge wear from max dihedral angle of adjacent edges (>36 deg sharp ridge)
            max_ang = 0.0
            for e in v.link_edges:
                if len(e.link_faces) == 2:
                    ang = e.calc_face_angle(0.0)
                    if ang > max_ang:
                        max_ang = ang
            wear = smoothstep(math.radians(34.0), math.radians(78.0), max_ang)
            v[lr] = clamp(wear)

            # BVH Crevice AO
            n = v.normal.normalized() if v.normal.length > 1e-5 else Vector((0, 0, 1))
            tx, ty, tz = make_ortho_basis(n)
            orig = v.co + n * 0.65
            hits = 0
            for fd in fib_dirs:
                ray_d = (tx * fd.x + ty * fd.y + tz * fd.z).normalized()
                loc, _, _, dist = bvh_all.ray_cast(orig, ray_d, 42.0)
                if loc is not None and dist < 42.0:
                    hits += 1
            ao = clamp(1.0 - (hits / float(len(fib_dirs))) * 0.84, 0.16, 1.0)
            v[lg] = ao

            # Crystal proximity staining (dark damp slate-blue rock collars right where crystals erupt!)
            if cry_bvh is not None:
                near_loc, _, _, dist = cry_bvh.find_nearest(v.co, 28.0)
                prox = clamp(1.0 - (dist / 28.0)) if (near_loc is not None and dist is not None) else 0.0
                v[la] = prox * prox
            else:
                v[la] = 0.0

    # 2. Continuous World-Scale Box/Planar UVs (zero stretching across slabs & spires!)
    for f in bm.faces:
        if f.material_index == vortex_mat_idx and vortex_center is not None:
            for loop in f.loops:
                rel = loop.vert.co - vortex_center
                u_c = 0.5 + clamp(rel.x / max(1.0, vortex_radius * 2.0), -0.5, 0.5)
                v_c = 0.5 + clamp(rel.z / max(1.0, vortex_radius * 2.0), -0.5, 0.5)
                loop[uv_layer].uv = (u_c, v_c)
        else:
            scale = rock_uv_scale_cm if f.material_index == rock_mat_idx else cry_uv_scale_cm
            fn = f.normal
            ax, ay, az = abs(fn.x), abs(fn.y), abs(fn.z)
            for loop in f.loops:
                co = loop.vert.co
                if az >= ax and az >= ay:
                    uv = (co.x / scale, co.y / scale)
                elif ax >= ay:
                    uv = (co.y / scale, co.z / scale)
                else:
                    uv = (co.x / scale, co.z / scale)
                loop[uv_layer].uv = uv

    # 3. Transfer float VC layers into standard Blender Color Attribute "Col" (exported via FBX colors_type='SRGB')
    col_layer = bm.loops.layers.color.get("Col") or bm.loops.layers.color.new("Col")
    for f in bm.faces:
        for loop in f.loops:
            v = loop.vert
            loop[col_layer] = (clamp(v[lr]), clamp(v[lg]), clamp(v[lb]), clamp(v[la]))


def bmesh_to_object(name: str, bm: bmesh.types.BMesh, mat_list: list[bpy.types.Material]) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    for m in mat_list:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def export_static_lods(obj: bpy.types.Object, out_dir: Path, base_name: str, lod_ratios=(0.52, 0.26)) -> dict:
    def _exp(target_obj, path: Path):
        bpy.ops.object.select_all(action="DESELECT")
        target_obj.select_set(True)
        bpy.context.view_layer.objects.active = target_obj
        bpy.ops.export_scene.fbx(
            filepath=str(path), use_selection=True, object_types={"MESH"},
            global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", use_tspace=True,
            bake_anim=False, colors_type="SRGB",
        )

    tris0 = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    verts0 = len(obj.data.vertices)
    p0 = out_dir / f"{base_name}_LOD0.fbx" if lod_ratios else out_dir / f"{base_name}.fbx"
    _exp(obj, p0)
    stats = {"LOD0": {"verts": verts0, "tris": tris0, "fbx": str(p0)}}

    for idx, ratio in enumerate(lod_ratios, start=1):
        dup = obj.copy()
        dup.data = obj.data.copy()
        dup.name = f"{base_name}_LOD{idx}"
        bpy.context.scene.collection.objects.link(dup)
        dec = dup.modifiers.new("SafeDecimate", "DECIMATE")
        dec.ratio = ratio
        dec.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.modifier_apply(modifier="SafeDecimate")
        lt = sum(len(p.vertices) - 2 for p in dup.data.polygons)
        lv = len(dup.data.vertices)
        lp = out_dir / f"{base_name}_LOD{idx}.fbx"
        _exp(dup, lp)
        stats[f"LOD{idx}"] = {"verts": lv, "tris": lt, "fbx": str(lp)}
        bpy.data.objects.remove(dup, do_unlink=True)
    return stats


# ---------------------------------------------------------------------------
# 1. PHASE 1: Mountain-Shaped Crystal Mound (~430 cm wide x ~365 cm tall, Z=0 grounded)
# ---------------------------------------------------------------------------
def build_phase1_crystal_mound(mats: dict[str, bpy.types.Material]) -> tuple[bpy.types.Object, dict]:
    rng = random.Random(202612091)
    bm = bmesh.new()

    # A. Heavy stratified quarry basalt mountain core & flanking buttress ledges (grounded Z=0)
    #    Leaves a dramatic recessed hollow geode cavity on the FRONT (-Y) around (0, -78, 138)!
    basalt_blocks = [
        # (center, radii, euler_deg, subdiv, disp) — subdiv=4 (~1,280 tris/slab) for AAA fractured quarry cliff detail!
        (Vector((   0,   42,  92)), Vector((126, 94,  96)), (  4,  -3,   8), 4, 0.19),
        (Vector((   0,   68, 168)), Vector(( 98, 76,  86)), ( -8,   5,  -6), 4, 0.19),
        (Vector((   0,   32, 224)), Vector(( 74, 62,  62)), (-14,   4,  12), 4, 0.18),
        (Vector((-108,  -12, 110)), Vector(( 74, 72,  82)), ( 10,  16, -24), 4, 0.20),
        (Vector(( 112,  -10, 114)), Vector(( 76, 70,  84)), ( 12, -18,  22), 4, 0.20),
        (Vector(( -86,  -56, 152)), Vector(( 54, 48,  52)), ( 18,  22, -32), 4, 0.19),
        (Vector((  88,  -52, 156)), Vector(( 56, 46,  54)), ( 16, -20,  28), 4, 0.19),
        (Vector((  -8,  -46, 212)), Vector(( 78, 52,  42)), ( 22,   6,  -8), 4, 0.19),
        (Vector((   0,  -82,  36)), Vector((118, 68,  42)), (  8,  -4,   5), 4, 0.20),
        (Vector((-162,   16,  54)), Vector(( 76, 68,  58)), (  6,  24, -18), 4, 0.21),
        (Vector(( 165,   14,  56)), Vector(( 78, 70,  60)), (  8, -22,  16), 4, 0.21),
        (Vector((-132,  -72,  46)), Vector(( 68, 58,  48)), ( 14,  18, -36), 4, 0.21),
        (Vector(( 136,  -68,  48)), Vector(( 70, 56,  50)), ( 12, -16,  34), 4, 0.21),
        (Vector((-124,   92,  66)), Vector(( 78, 68,  68)), (-12,  18,  24), 4, 0.20),
        (Vector(( 128,   88,  68)), Vector(( 80, 66,  70)), (-10, -20, -22), 4, 0.20),
        (Vector((   0,  118,  72)), Vector((106, 66,  76)), (-16,   3,   4), 4, 0.20),
    ]
    for ctr, rad, eul, sd, amp in basalt_blocks:
        rm = Matrix.Rotation(math.radians(eul[2]), 3, "Z") @ Matrix.Rotation(math.radians(eul[1]), 3, "Y") @ Matrix.Rotation(math.radians(eul[0]), 3, "X")
        add_quarry_basalt_slab(bm, ctr, rad, rm, rng, bone_id=0, subdiv=sd, cleave_planes=8, disp_amp=amp, mat_idx=0, flatten_bottom_z=0.0)

    # Ring of 22 grounded rough scree boulders & broken quarry rock chunks around base perimeter (Z=0)
    for i in range(22):
        ang = i * (math.tau / 22.0) + rng.uniform(-0.11, 0.11)
        # Slightly wider on sides (mountain base), slightly indented in front of core
        rad_xy = rng.uniform(165.0, 212.0) * (0.86 if math.sin(ang) < -0.5 else 1.04)
        bx, by = math.cos(ang) * rad_xy, math.sin(ang) * rad_xy
        br = Vector((rng.uniform(22, 46), rng.uniform(18, 40), rng.uniform(14, 30)))
        rm = Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z") @ Matrix.Rotation(rng.uniform(-0.4, 0.4), 3, "X")
        add_quarry_basalt_slab(bm, Vector((bx, by, br.z * 0.45)), br, rm, rng, bone_id=0, subdiv=2, cleave_planes=6, disp_amp=0.18, mat_idx=0, flatten_bottom_z=0.0)

    # B. Colossal Weathered Sapphire Quartz Peak & Flanking Mountain Crystal Clusters!
    #    1) Towering central mountain crown spires (rising to Z ~ 365 cm!)
    crown_spires = [
        # (base, dir, radius, length, buds)
        (Vector((   0,   12, 212)), Vector(( 0.03, -0.06, 1.00)), 32.0, 152.0, 4),  # Master central peak!
        (Vector(( -36,   16, 202)), Vector((-0.24, -0.08, 0.96)), 24.0, 118.0, 3),
        (Vector((  38,   18, 200)), Vector(( 0.25, -0.04, 0.96)), 23.0, 114.0, 3),
        (Vector(( -14,   48, 208)), Vector((-0.08,  0.22, 0.97)), 22.0, 108.0, 2),
        (Vector((  22,   44, 206)), Vector(( 0.14,  0.20, 0.97)), 21.0, 104.0, 2),
        # Sweeping upper-shoulder dramatic flanking crystal ridges (echoing Phase 2 wing silhouettes!)
        (Vector(( -84,    4, 178)), Vector((-0.52, -0.10, 0.85)), 21.0, 108.0, 3),
        (Vector((  88,    6, 180)), Vector(( 0.54, -0.08, 0.84)), 22.0, 112.0, 3),
        (Vector((-116,   14, 148)), Vector((-0.68, -0.05, 0.73)), 18.0,  92.0, 2),
        (Vector(( 118,   12, 150)), Vector(( 0.66, -0.06, 0.75)), 19.0,  96.0, 2),
        # Lower mountain foothill crystal outcrops (left/right & rear flanks)
        (Vector((-162,  -38,  58)), Vector((-0.62, -0.22, 0.75)), 17.0,  86.0, 3),
        (Vector(( 166,  -34,  60)), Vector(( 0.64, -0.20, 0.74)), 18.0,  88.0, 3),
        (Vector((-138,   82,  76)), Vector((-0.54,  0.42, 0.73)), 17.0,  84.0, 2),
        (Vector(( 142,   78,  78)), Vector(( 0.56,  0.40, 0.72)), 18.0,  86.0, 2),
        (Vector(( -44,  112,  94)), Vector((-0.24,  0.58, 0.78)), 16.0,  82.0, 2),
        (Vector((  48,  108,  98)), Vector(( 0.26,  0.55, 0.79)), 17.0,  84.0, 2),
        (Vector((  -6,   86, 168)), Vector((-0.04,  0.48, 0.87)), 19.0,  96.0, 2),
    ]
    for bpos, dvec, rad, ln, nb in crown_spires:
        add_crystal_cluster_with_buds(bm, bpos, dvec, rad, ln, rng, bone_id=0, n_buds=nb, recess_cm=14.0, mat_idx=1)

    #    2) Front Geode Cavity Inward-Curving Crystal Fangs (framing the recessed swirling core!)
    core_ctr = Vector((0.0, -76.0, 124.0))
    n_fangs = 14
    for fi in range(n_fangs):
        ang = fi * (math.tau / n_fangs) + rng.uniform(-0.08, 0.08)
        rx = math.cos(ang) * 62.0
        rz = math.sin(ang) * 68.0
        f_base = core_ctr + Vector((rx, 14.0 + abs(math.cos(ang)) * 10.0, rz))
        # Point inward & forward-outward like menacing geode teeth cradling the vortex!
        inward = Vector((-math.cos(ang) * 0.58, -0.68, -math.sin(ang) * 0.45)).normalized()
        add_geological_quartz_spire(
            bm, f_base, inward,
            radius=rng.uniform(9.0, 13.5), length=rng.uniform(34.0, 48.0),
            rng=rng, bone_id=0, recess_cm=10.0, sides=6, taper=0.76, mat_idx=1,
        )

    # C. Recessed Swirling Geode Core (Front cavity + small Rear pressure fissure vent)
    add_vortex_core_mesh(bm, core_ctr + Vector((0.0, 14.0, 0.0)), Vector((0.0, -1.0, 0.0)), radius=52.0, depth=22.0, bone_id=0, mat_idx=2)
    add_vortex_core_mesh(bm, Vector((0.0, 118.0, 122.0)), Vector((0.0, 1.0, 0.0)), radius=18.0, depth=8.0, bone_id=0, mat_idx=2)

    finalize_geological_bmesh(
        bm, rock_mat_idx=0, cry_mat_idx=1, vortex_mat_idx=2,
        vortex_center=core_ctr, vortex_radius=52.0,
        rock_uv_scale_cm=115.0, cry_uv_scale_cm=88.0, bake_rock_bvh=True,
    )
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) < 2)
    obj = bmesh_to_object("SM_MagicCrystalConstruct_Phase1Mound", bm, [mats[MAT_ROCK], mats[MAT_CRY], mats[MAT_VORTEX]])
    bm.free()

    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    lods = export_static_lods(obj, EXP_P1_DIR, "SM_MagicCrystalConstruct_Phase1Mound", lod_ratios=(0.50, 0.25))
    info = {
        "name": obj.name,
        "open_edges": open_edges,
        "dims_cm": [round(max(xs) - min(xs), 1), round(max(ys) - min(ys), 1), round(max(zs) - min(zs), 1)],
        "min_z": round(min(zs), 2),
        "max_z": round(max(zs), 2),
        "lods": lods,
    }
    print("[PHASE1 MOUND]", json.dumps(info, ensure_ascii=False))
    return obj, info


# ---------------------------------------------------------------------------
# 2. SHATTER DEBRIS CHUNKS (4 Unique Basalt + Sapphire Crystal Exploding Chunks)
# ---------------------------------------------------------------------------
def build_shatter_debris_chunks(mats: dict[str, bpy.types.Material]) -> list[dict]:
    specs = [
        ("SM_MagicCrystalConstruct_Debris_01", 2026121, Vector((28, 22, 18)), [(( 0, 0,  6), ( 0.12, -0.10, 0.98), 11.0, 42.0), ((10, 4, 4), (0.48, 0.18, 0.85), 6.5, 24.0)]),
        ("SM_MagicCrystalConstruct_Debris_02", 2026122, Vector((34, 24, 20)), [(( 0, 0,  8), (-0.15,  0.14, 0.97), 13.0, 48.0), ((-12, -5, 4), (-0.52, -0.24, 0.82), 7.2, 26.0)]),
        ("SM_MagicCrystalConstruct_Debris_03", 2026123, Vector((22, 18, 16)), [(( 2, 0,  5), ( 0.22,  0.08, 0.97),  9.5, 36.0)]),
        ("SM_MagicCrystalConstruct_Debris_04", 2026124, Vector((38, 28, 22)), [((-4, 2, 10), (-0.08, -0.16, 0.98), 14.0, 52.0), ((12, -6, 6), (0.42, -0.30, 0.85), 8.0, 30.0), ((-10, 8, 5), (-0.45, 0.32, 0.83), 6.8, 25.0)]),
    ]
    results = []
    for name, seed, r_rock, c_specs in specs:
        rng = random.Random(seed)
        bm = bmesh.new()
        add_quarry_basalt_slab(bm, Vector((0, 0, 0)), r_rock, Matrix.Identity(3), rng, bone_id=0, subdiv=2, cleave_planes=7, disp_amp=0.19, mat_idx=0)
        for bp, dr, cr, cl in c_specs:
            add_geological_quartz_spire(bm, Vector(bp), Vector(dr), cr, cl, rng, bone_id=0, recess_cm=8.0, sides=6, taper=0.80, mat_idx=1)
        finalize_geological_bmesh(bm, rock_mat_idx=0, cry_mat_idx=1, bake_rock_bvh=True)
        obj = bmesh_to_object(name, bm, [mats[MAT_ROCK], mats[MAT_CRY]])
        bm.free()
        lods = export_static_lods(obj, EXP_PROP_DIR, name, lod_ratios=(0.45,))
        results.append({"name": name, "lods": lods})
        bpy.data.objects.remove(obj, do_unlink=True)
    return results


# ---------------------------------------------------------------------------
# 3. PHASE 2: Awakened Floating Magic Crystal Construct (39-Bone Rigid SkeletalMesh!)
#    Total Hover Height: ~310 cm (Z = 24..334 cm above Root Z = 0)
#    Anti-cartoon raw geological basalt + jagged multi-prism sapphire crystal clusters!
# ---------------------------------------------------------------------------
def build_phase2_construct(mats: dict[str, bpy.types.Material]) -> tuple[bpy.types.Object, bpy.types.Object, dict]:
    rng = random.Random(202612092)

    # 39 Semantic Bones (every crystal & basalt cluster binds 100% RIGIDLY to its bone!)
    # Format: (bone_name, parent_name, head_xyz_cm, tail_xyz_cm)
    BONES_SPEC = [
        ("Root",           None,            (  0.0,   0.0,   0.0), (  0.0,   0.0,  22.0)),
        ("Body_Pivot",     "Root",          (  0.0,   0.0, 174.0), (  0.0,   0.0, 198.0)),
        ("Core_Chest",     "Body_Pivot",    (  0.0,   0.0, 184.0), (  0.0,   0.0, 242.0)),
        ("Neck_Collar",    "Core_Chest",    (  0.0,   2.0, 244.0), (  0.0,  -2.0, 260.0)),
        ("Head_Crown",     "Neck_Collar",   (  0.0,  -2.0, 262.0), (  0.0,  -6.0, 326.0)),
        # Pelvis & Detached Hovering Legs
        ("Pelvis",         "Body_Pivot",    (  0.0,   2.0, 146.0), (  0.0,   2.0, 124.0)),
        ("Thigh_L",        "Pelvis",        ( 24.0,  -2.0, 134.0), ( 28.0,  -4.0,  82.0)),
        ("ShinBlade_L",    "Thigh_L",       ( 27.0,   0.0,  72.0), ( 22.0,   2.0,  24.0)),
        ("Thigh_R",        "Pelvis",        (-24.0,  -2.0, 134.0), (-28.0,  -4.0,  82.0)),
        ("ShinBlade_R",    "Thigh_R",       (-27.0,   0.0,  72.0), (-22.0,   2.0,  24.0)),
        # Floating Orbiting Rock/Crystal Debris Chips around waist & knees
        ("DebrisOrbit_A",  "Body_Pivot",    (  0.0,   0.0, 158.0), ( 30.0,   0.0, 158.0)),
        ("DebrisOrbit_B",  "Body_Pivot",    (  0.0,   0.0,  84.0), (-30.0,   0.0,  84.0)),
        # Detached Left Arm (Pauldron -> Floating Bicep Shard -> Crested Forearm -> Clawed Hand -> Fingers/Thumb)
        ("Shoulder_L",     "Core_Chest",    ( 44.0,   4.0, 232.0), ( 64.0,   2.0, 224.0)),
        ("BicepShard_L",   "Shoulder_L",    ( 66.0,   0.0, 200.0), ( 74.0,  -2.0, 180.0)),
        ("Forearm_L",      "BicepShard_L",  ( 78.0,  -4.0, 174.0), ( 88.0, -10.0, 132.0)),
        ("Hand_L",         "Forearm_L",     ( 89.0, -11.0, 126.0), ( 92.0, -14.0, 108.0)),
        ("ClawFingers_L",  "Hand_L",        ( 93.0, -13.0, 110.0), ( 88.0, -18.0,  88.0)),
        ("Thumb_L",        "Hand_L",        ( 82.0, -16.0, 116.0), ( 76.0, -24.0, 102.0)),
        # Detached Right Arm (Mirror across X)
        ("Shoulder_R",     "Core_Chest",    (-44.0,   4.0, 232.0), (-64.0,   2.0, 224.0)),
        ("BicepShard_R",   "Shoulder_R",    (-66.0,   0.0, 200.0), (-74.0,  -2.0, 180.0)),
        ("Forearm_R",      "BicepShard_R",  (-78.0,  -4.0, 174.0), (-88.0, -10.0, 132.0)),
        ("Hand_R",         "Forearm_R",     (-89.0, -11.0, 126.0), (-92.0, -14.0, 108.0)),
        ("ClawFingers_R",  "Hand_R",        (-93.0, -13.0, 110.0), (-88.0, -18.0,  88.0)),
        ("Thumb_R",        "Hand_R",        (-82.0, -16.0, 116.0), (-76.0, -24.0, 102.0)),
        # 6 Pairs of Independent Articulated Floating Crystal Wing-Spires (swept back in +Y!)
        ("Wing_L1",        "Core_Chest",    ( 52.0,  26.0, 256.0), (112.0,  58.0, 332.0)),  # Colossal upper blade
        ("Wing_L2",        "Core_Chest",    ( 64.0,  30.0, 238.0), (126.0,  56.0, 276.0)),  # Mid-upper blade
        ("Wing_L3",        "Core_Chest",    ( 68.0,  28.0, 218.0), (122.0,  48.0, 230.0)),  # Mid blade
        ("Wing_L4",        "Core_Chest",    ( 58.0,  26.0, 200.0), ( 98.0,  42.0, 194.0)),  # Lower blade
        ("Wing_L5",        "Core_Chest",    ( 38.0,  34.0, 264.0), ( 68.0,  56.0, 304.0)),  # Inner upper splinter
        ("Wing_L6",        "Core_Chest",    ( 82.0,  36.0, 254.0), (110.0,  52.0, 280.0)),  # Outer floating splinter
        ("Wing_R1",        "Core_Chest",    (-52.0,  26.0, 256.0), (-112.0, 58.0, 332.0)),
        ("Wing_R2",        "Core_Chest",    (-64.0,  30.0, 238.0), (-126.0, 56.0, 276.0)),
        ("Wing_R3",        "Core_Chest",    (-68.0,  28.0, 218.0), (-122.0, 48.0, 230.0)),
        ("Wing_R4",        "Core_Chest",    (-58.0,  26.0, 200.0), (-98.0,  42.0, 194.0)),
        ("Wing_R5",        "Core_Chest",    (-38.0,  34.0, 264.0), (-68.0,  56.0, 304.0)),
        ("Wing_R6",        "Core_Chest",    (-82.0,  36.0, 254.0), (-110.0, 52.0, 280.0)),
        # Extra Floating Forearm Crests / Core Anchor
        ("ChestVortex",    "Core_Chest",    (  0.0,  -8.0, 206.0), (  0.0, -24.0, 206.0)),
        ("SpineCore_Upper","Core_Chest",    (  0.0,  16.0, 224.0), (  0.0,  18.0, 246.0)),
        ("SpineCore_Lower","Body_Pivot",    (  0.0,  10.0, 174.0), (  0.0,  12.0, 152.0)),
    ]
    bone_id_map = {b[0]: idx for idx, b in enumerate(BONES_SPEC)}
    bone_names = [b[0] for b in BONES_SPEC]

    bm = bmesh.new()

    # ------------------------------------------------------------------
    # A. HEAD CROWN MONOLITH (Faceless scarred raw sapphire quartz crown + basalt occiput!)
    # ------------------------------------------------------------------
    bid_neck = bone_id_map["Neck_Collar"]
    bid_head = bone_id_map["Head_Crown"]
    add_quarry_basalt_slab(bm, Vector((0, 4, 252)), Vector((11.5, 11.0, 12.0)), Matrix.Identity(3), rng, bone_id=bid_neck, subdiv=2, disp_amp=0.17, mat_idx=0)
    # Rugged basalt cranial occiput (subdiv=4 for sharp chiseled stone planes)
    add_quarry_basalt_slab(bm, Vector((0, 7, 274)), Vector((15.0, 14.0, 16.5)), Matrix.Rotation(math.radians(-12), 3, "X"), rng, bone_id=bid_head, subdiv=4, disp_amp=0.19, mat_idx=0)
    # Central faceless angular crystal brow/mask blade + swept-back raw quartz crown horns
    add_geological_quartz_spire(bm, Vector(( 0.0, -4.0, 254.0)), Vector(( 0.00, -0.14, 0.99)), 14.5, 68.0, rng, bone_id=bid_head, recess_cm=4.0, sides=6, taper=0.84, mat_idx=1, double_terminated=True, root_crust_strength=0.65)
    for sx in (-1.0, 1.0):
        # Swept-back upper lateral crown horns
        add_geological_quartz_spire(bm, Vector((sx * 10.5,  2.0, 276.0)), Vector((sx * 0.36, 0.28, 0.89)), 8.2, 40.0, rng, bone_id=bid_head, recess_cm=6.0, sides=6, taper=0.78, mat_idx=1)
        add_geological_quartz_spire(bm, Vector((sx * 13.0,  8.0, 268.0)), Vector((sx * 0.48, 0.42, 0.77)), 6.6, 30.0, rng, bone_id=bid_head, recess_cm=6.0, sides=6, taper=0.76, mat_idx=1)
        # Angular crystal jaw/cheek plates flanking faceless brow
        add_geological_quartz_spire(bm, Vector((sx *  9.0, -5.0, 264.0)), Vector((sx * 0.16, -0.22, 0.96)), 7.2, 34.0, rng, bone_id=bid_head, recess_cm=4.0, sides=6, taper=0.74, mat_idx=1, double_terminated=True, root_crust_strength=0.5)

    # ------------------------------------------------------------------
    # B. CHEST RIBCAGE, BASALT DORSAL SPINE & RECESSED VORTEX CORE
    # ------------------------------------------------------------------
    bid_chest = bone_id_map["Core_Chest"]
    bid_vort  = bone_id_map["ChestVortex"]
    bid_sp_u  = bone_id_map["SpineCore_Upper"]
    bid_sp_l  = bone_id_map["SpineCore_Lower"]

    # Rugged fractured quarry basalt dorsal spine & rear thorax cradle (subdiv=4 for photoreal cliff strata!)
    add_quarry_basalt_slab(bm, Vector(( 0, 18, 228)), Vector((28.0, 16.0, 22.0)), Matrix.Rotation(math.radians(8), 3, "X"), rng, bone_id=bid_sp_u, subdiv=4, disp_amp=0.20, mat_idx=0)
    add_quarry_basalt_slab(bm, Vector(( 0, 20, 200)), Vector((24.0, 14.0, 20.0)), Matrix.Identity(3), rng, bone_id=bid_chest, subdiv=4, disp_amp=0.20, mat_idx=0)
    add_quarry_basalt_slab(bm, Vector(( 0, 12, 174)), Vector((14.0, 12.0, 18.0)), Matrix.Identity(3), rng, bone_id=bid_sp_l, subdiv=4, disp_amp=0.20, mat_idx=0)
    # Lateral basalt rib-roots framing the hollow chest cavity
    for sx in (-1.0, 1.0):
        add_quarry_basalt_slab(bm, Vector((sx * 24,  4, 224)), Vector((16.0, 15.0, 18.0)), Matrix.Rotation(math.radians(sx * 18), 3, "Z"), rng, bone_id=bid_chest, subdiv=4, disp_amp=0.19, mat_idx=0)
        add_quarry_basalt_slab(bm, Vector((sx * 21,  2, 194)), Vector((14.0, 14.0, 16.0)), Matrix.Rotation(math.radians(sx * 12), 3, "Z"), rng, bone_id=bid_chest, subdiv=4, disp_amp=0.19, mat_idx=0)

    # Interlocking jagged raw sapphire crystal ribcage fangs curving around the front chest cavity!
    for sx in (-1.0, 1.0):
        rib_specs = [
            # (base, dir, rad, len)
            (Vector((sx * 28,  -2, 232)), Vector((-sx * 0.56, -0.52,  0.64)), 9.5, 36.0),  # Upper collar rib
            (Vector((sx * 31,  -4, 218)), Vector((-sx * 0.62, -0.56,  0.54)), 9.0, 34.0),  # Mid-upper rib
            (Vector((sx * 28,  -6, 202)), Vector((-sx * 0.68, -0.56,  0.46)), 8.2, 32.0),  # Mid rib
            (Vector((sx * 23,  -5, 188)), Vector((-sx * 0.66, -0.54,  0.52)), 7.4, 28.0),  # Lower rib
            (Vector((sx * 16,  -3, 176)), Vector((-sx * 0.42, -0.45,  0.78)), 6.6, 24.0),  # Bottom sternum fang
            # Dorsal erupting shoulder-back sapphire ridges (visible on Back View!)
            (Vector((sx * 18,  24, 228)), Vector(( sx * 0.48,  0.52,  0.70)), 8.2, 30.0),
            (Vector((sx * 14,  24, 204)), Vector(( sx * 0.44,  0.62,  0.64)), 6.8, 24.0),
        ]
        for bp, dr, cr, cl in rib_specs:
            add_geological_quartz_spire(bm, bp, dr, cr, cl, rng, bone_id=bid_chest, recess_cm=8.0, sides=6, taper=0.76, mat_idx=1)

    # Recessed Swirling Chest Core (visible from Front + Side + small Rear spine vent!)
    add_vortex_core_mesh(bm, Vector((0.0, -10.0, 206.0)), Vector((0.0, -1.0, 0.0)), radius=23.5, depth=12.0, bone_id=bid_vort, mat_idx=2, is_sphere_volume=True)
    add_vortex_core_mesh(bm, Vector((0.0,  26.0, 208.0)), Vector((0.0,  1.0, 0.0)), radius=10.5, depth=5.0,  bone_id=bid_vort, mat_idx=2, is_sphere_volume=False)

    # ------------------------------------------------------------------
    # C. 6 PAIRS OF INDEPENDENT FLOATING CRYSTAL WING-SPIRES (12 BONES!)
    # ------------------------------------------------------------------
    wing_defs = [
        # (idx, base_pos_L, dir_L, radius, length, buds)
        (1, Vector((52.0, 26.0, 256.0)), Vector((0.56, 0.30, 0.77)), 14.0, 102.0, 3),  # Colossal outer-top blade
        (2, Vector((64.0, 30.0, 238.0)), Vector((0.76, 0.32, 0.56)), 12.5,  84.0, 2),  # Sweeping mid-upper blade
        (3, Vector((68.0, 28.0, 218.0)), Vector((0.88, 0.30, 0.36)), 10.8,  66.0, 2),  # Mid wing blade
        (4, Vector((58.0, 26.0, 200.0)), Vector((0.92, 0.34, 0.14)),  8.5,  46.0, 1),  # Lower horizontal shard
        (5, Vector((38.0, 34.0, 264.0)), Vector((0.46, 0.36, 0.81)),  8.4,  54.0, 1),  # Inner upper splinter
        (6, Vector((82.0, 36.0, 254.0)), Vector((0.64, 0.36, 0.68)),  7.2,  44.0, 1),  # Floating outer splinter
    ]
    for w_i, bp_l, dr_l, cr, cl, nb in wing_defs:
        for side, sx in (("L", 1.0), ("R", -1.0)):
            bid_w = bone_id_map[f"Wing_{side}{w_i}"]
            bp = Vector((bp_l.x * sx, bp_l.y, bp_l.z))
            dr = Vector((dr_l.x * sx, dr_l.y, dr_l.z)).normalized()
            # Tiny fractured basalt mineral root kernel at base of main wing-spires 1-3
            if w_i <= 3:
                add_quarry_basalt_slab(bm, bp - dr * 4.0, Vector((cr * 0.72, cr * 0.65, cr * 0.82)), Matrix.Identity(3), rng, bone_id=bid_w, subdiv=2, disp_amp=0.18, mat_idx=0)
            add_crystal_cluster_with_buds(
                bm, bp, dr, cr, cl, rng, bone_id=bid_w, n_buds=nb,
                recess_cm=5.0, double_terminated=True, root_crust_strength=0.68 if w_i <= 3 else 0.25, mat_idx=1,
            )

    # ------------------------------------------------------------------
    # D. DETACHED ARMS: Pauldrons -> Floating Bicep Shards -> Crested Forearms -> Clawed Hands!
    #    (NO smooth cartoon wrist ring — rugged fractured dark basalt socket collars!)
    # ------------------------------------------------------------------
    for side, sx in (("L", 1.0), ("R", -1.0)):
        bid_sh  = bone_id_map[f"Shoulder_{side}"]
        bid_bi  = bone_id_map[f"BicepShard_{side}"]
        bid_fa  = bone_id_map[f"Forearm_{side}"]
        bid_ha  = bone_id_map[f"Hand_{side}"]
        bid_fg  = bone_id_map[f"ClawFingers_{side}"]
        bid_th  = bone_id_map[f"Thumb_{side}"]

        # 1) Layered jagged crystal-and-basalt pauldron
        add_quarry_basalt_slab(bm, Vector((sx * 45, 4, 232)), Vector((16.0, 14.5, 13.0)), Matrix.Rotation(math.radians(sx * -22), 3, "Y"), rng, bone_id=bid_sh, subdiv=3, disp_amp=0.19, mat_idx=0)
        add_crystal_cluster_with_buds(bm, Vector((sx * 46, 2, 234)), Vector((sx * 0.72, 0.14, 0.68)), 13.5, 46.0, rng, bone_id=bid_sh, n_buds=3, recess_cm=8.0, mat_idx=1)
        add_geological_quartz_spire(bm, Vector((sx * 54, -2, 226)), Vector((sx * 0.88, -0.10, 0.46)), 9.5, 34.0, rng, bone_id=bid_sh, recess_cm=6.0, sides=6, mat_idx=1)

        # 2) Detached floating bicep crystal-and-basalt shard cluster (suspended cleanly in air gap!)
        add_quarry_basalt_slab(bm, Vector((sx * 67, 1, 198)), Vector((8.0, 7.5, 9.5)), Matrix.Identity(3), rng, bone_id=bid_bi, subdiv=2, disp_amp=0.18, mat_idx=0)
        add_geological_quartz_spire(bm, Vector((sx * 68, -1, 190)), Vector((sx * 0.28, -0.06, 0.96)), 9.2, 32.0, rng, bone_id=bid_bi, recess_cm=2.0, sides=6, double_terminated=True, root_crust_strength=0.55, mat_idx=1)
        add_geological_quartz_spire(bm, Vector((sx * 74,  3, 184)), Vector((sx * 0.42,  0.14, 0.90)), 5.4, 18.0, rng, bone_id=bid_bi, recess_cm=2.0, sides=6, double_terminated=True, root_crust_strength=0.35, mat_idx=1)

        # 3) Heavy weathered crested forearm crystal gauntlet + rugged basalt inner core & fractured wrist socket
        fa_axis = (Vector((sx * 88, -10, 132)) - Vector((sx * 78, -4, 174))).normalized()
        add_quarry_basalt_slab(bm, Vector((sx * 83, -6, 152)), Vector((11.5, 11.5, 22.0)), Matrix.Rotation(math.radians(sx * -12), 3, "Y"), rng, bone_id=bid_fa, subdiv=3, disp_amp=0.18, mat_idx=0)
        # Main faceted crystal vambrace shell + dramatic upward-swept jagged elbow crystal crest!
        add_geological_quartz_spire(bm, Vector((sx * 88, -11, 130)), (-fa_axis + Vector((sx * 0.14, 0.08, 0.18))).normalized(), 14.2, 60.0, rng, bone_id=bid_fa, recess_cm=4.0, sides=6, taper=0.88, mat_idx=1, root_crust_strength=0.45)
        add_geological_quartz_spire(bm, Vector((sx * 84,  -2, 156)), Vector((sx * 0.42, 0.24, 0.87)), 10.5, 44.0, rng, bone_id=bid_fa, recess_cm=8.0, sides=6, taper=0.76, mat_idx=1)
        add_geological_quartz_spire(bm, Vector((sx * 89,  -8, 146)), Vector((sx * 0.56, -0.10, 0.82)), 7.6, 28.0, rng, bone_id=bid_fa, recess_cm=6.0, sides=6, taper=0.74, mat_idx=1)
        # Fractured irregular dark basalt wrist socket (anti-cartoon replacement for flat toy ring!)
        add_quarry_basalt_slab(bm, Vector((sx * 89, -11, 128)), Vector((10.8, 10.2, 6.2)), Matrix.Rotation(math.radians(sx * -14), 3, "Y"), rng, bone_id=bid_fa, subdiv=2, cleave_planes=8, disp_amp=0.20, mat_idx=0)

        # 4) Articulated 5-Fingered Basalt-and-Quartz Clawed Hand
        add_quarry_basalt_slab(bm, Vector((sx * 90, -13, 117)), Vector((9.5, 8.8, 10.5)), Matrix.Identity(3), rng, bone_id=bid_ha, subdiv=2, disp_amp=0.17, mat_idx=0)
        add_geological_quartz_spire(bm, Vector((sx * 94, -12, 122)), Vector((sx * 0.16, -0.22, -0.96)), 8.2, 20.0, rng, bone_id=bid_ha, recess_cm=4.0, sides=6, taper=0.80, mat_idx=1, root_crust_strength=0.6)
        # 4 sharp curved quartz claw-fingers
        for fi, (fy_off, fx_off, flen) in enumerate([(-6.5, 0.0, 24.0), (-2.2, 2.0, 27.0), (2.2, 1.5, 25.0), (6.0, -0.5, 20.0)]):
            f_base = Vector((sx * (93.0 + fx_off), -13.0 + fy_off, 109.0))
            f_dir  = Vector((-sx * 0.24, -0.22 + fy_off * 0.02, -0.94)).normalized()
            add_geological_quartz_spire(bm, f_base, f_dir, 3.6, flen, rng, bone_id=bid_fg, recess_cm=3.5, sides=6, taper=0.62, mat_idx=1, root_crust_strength=0.65)
        # Opposable razor quartz thumb
        t_base = Vector((sx * 82.0, -17.0, 115.0))
        t_dir  = Vector((-sx * 0.36, -0.42, -0.83)).normalized()
        add_geological_quartz_spire(bm, t_base, t_dir, 4.2, 21.0, rng, bone_id=bid_th, recess_cm=3.5, sides=6, taper=0.64, mat_idx=1, root_crust_strength=0.65)

    # ------------------------------------------------------------------
    # E. COMPACT PELVIS & DETACHED HOVERING TAPERED CRYSTAL LEGS (NO FEET!)
    # ------------------------------------------------------------------
    bid_pel = bone_id_map["Pelvis"]
    add_quarry_basalt_slab(bm, Vector((0, 4, 144)), Vector((21.0, 16.0, 16.5)), Matrix.Identity(3), rng, bone_id=bid_pel, subdiv=4, disp_amp=0.20, mat_idx=0)
    add_geological_quartz_spire(bm, Vector((0, -8, 148)), Vector((0.0, -0.20, -0.98)), 13.5, 34.0, rng, bone_id=bid_pel, recess_cm=6.0, sides=6, taper=0.68, mat_idx=1)
    for sx in (-1.0, 1.0):
        add_geological_quartz_spire(bm, Vector((sx * 14, -4, 144)), Vector((sx * 0.62, -0.22, 0.75)), 9.5, 30.0, rng, bone_id=bid_pel, recess_cm=6.0, sides=6, taper=0.76, mat_idx=1)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        bid_th = bone_id_map[f"Thigh_{side}"]
        bid_sh = bone_id_map[f"ShinBlade_{side}"]

        # Sculpted heavy fractured basalt-core + thick multi-faceted sapphire thigh monolith
        add_quarry_basalt_slab(bm, Vector((sx * 24, 2, 114)), Vector((14.0, 13.5, 22.0)), Matrix.Rotation(math.radians(sx * 6), 3, "Y"), rng, bone_id=bid_th, subdiv=4, disp_amp=0.20, mat_idx=0)
        add_crystal_cluster_with_buds(bm, Vector((sx * 26, -3, 132)), Vector((sx * 0.08, -0.06, -0.99)), 16.5, 58.0, rng, bone_id=bid_th, n_buds=2, recess_cm=6.0, double_terminated=True, root_crust_strength=0.58, mat_idx=1)
        # Outer hip-crest blade flaring slightly upward
        add_geological_quartz_spire(bm, Vector((sx * 31, -1, 126)), Vector((sx * 0.28, -0.08, 0.96)), 9.5, 34.0, rng, bone_id=bid_th, recess_cm=8.0, sides=6, taper=0.76, mat_idx=1)

        # Detached hovering stalactite-like tapered lower-leg crystal blade (ends at Z ~ 24 cm above ground!)
        add_quarry_basalt_slab(bm, Vector((sx * 26, 2, 68)), Vector((9.5, 9.5, 11.5)), Matrix.Identity(3), rng, bone_id=bid_sh, subdiv=2, disp_amp=0.19, mat_idx=0)
        add_geological_quartz_spire(bm, Vector((sx * 26, -3, 76)), Vector((-sx * 0.10, 0.04, -0.99)), 12.8, 54.0, rng, bone_id=bid_sh, recess_cm=4.0, sides=6, taper=0.68, mat_idx=1, double_terminated=True, root_crust_strength=0.52)
        # Sharp floating crystal knee-cap shard crest
        add_geological_quartz_spire(bm, Vector((sx * 26, -9, 68)), Vector((sx * 0.04, -0.20, 0.98)), 8.0, 22.0, rng, bone_id=bid_sh, recess_cm=5.0, sides=6, taper=0.72, mat_idx=1)

    # ------------------------------------------------------------------
    # F. SUSPENDED FLOATING BASALT & SAPPHIRE GRAVEL CHIPS IN DETACHED GAPS!
    # ------------------------------------------------------------------
    for orbit_bid, chips in [
        (bone_id_map["DebrisOrbit_A"], [
            (Vector(( 34, -14, 166)), True,  4.2), (Vector((-36, -10, 162)), False, 3.8),
            (Vector(( 58,  -8, 186)), False, 3.4), (Vector((-60,  -6, 184)), True,  3.6),
            (Vector(( 18,  20, 164)), False, 4.0), (Vector((-22,  18, 160)), True,  3.5),
        ]),
        (bone_id_map["DebrisOrbit_B"], [
            (Vector(( 36, -10,  82)), False, 3.6), (Vector((-38,  -8,  80)), True,  3.4),
            (Vector(( 16,  10,  76)), True,  3.2), (Vector((-18,  12,  74)), False, 3.5),
            (Vector(( 40,   4,  58)), False, 2.8), (Vector((-42,   2,  60)), True,  3.0),
        ]),
    ]:
        for cpos, is_cry, sz in chips:
            if is_cry:
                d = Vector((rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), 1.0)).normalized()
                add_geological_quartz_spire(bm, cpos, d, sz * 0.72, sz * 2.4, rng, bone_id=orbit_bid, recess_cm=0.5, sides=6, double_terminated=True, root_crust_strength=0.1, mat_idx=1)
            else:
                add_quarry_basalt_slab(bm, cpos, Vector((sz, sz * 0.85, sz * 0.75)), Matrix.Identity(3), rng, bone_id=orbit_bid, subdiv=1, cleave_planes=5, disp_amp=0.18, mat_idx=0)

    # Finalize geological normals, UVs & BVH vertex colors
    finalize_geological_bmesh(
        bm, rock_mat_idx=0, cry_mat_idx=1, vortex_mat_idx=2,
        vortex_center=Vector((0.0, -10.0, 206.0)), vortex_radius=24.0,
        rock_uv_scale_cm=88.0, cry_uv_scale_cm=76.0, bake_rock_bvh=True,
    )
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) < 2)

    # Extract per-vertex rigid bone ID before freeing bmesh
    bm.verts.ensure_lookup_table()
    l_bone = _get_bone_layer(bm)
    vert_bone_ids = [v[l_bone] for v in bm.verts]

    mesh_obj = bmesh_to_object("SK_MagicCrystalConstruct_Phase2", bm, [mats[MAT_ROCK], mats[MAT_CRY], mats[MAT_VORTEX]])
    bm.free()

    # Build 39-Bone Armature (strictly clean rest hierarchy!)
    arm_data = bpy.data.armatures.new("Armature_MagicCrystalConstruct")
    arm_obj = bpy.data.objects.new("Armature_MagicCrystalConstruct", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb_map = {}
    for bname, pname, head, tail in BONES_SPEC:
        eb = arm_data.edit_bones.new(bname)
        eb.head = Vector(head)
        eb.tail = Vector(tail)
        if pname is not None:
            eb.parent = eb_map[pname]
            eb.use_connect = False
        eb_map[bname] = eb
    bpy.ops.object.mode_set(mode="OBJECT")

    # Assign 100% rigid 1.0 vertex group weights (ZERO rubbery stretching on rocks or crystals!)
    vg_list = [mesh_obj.vertex_groups.new(name=bn) for bn in bone_names]
    by_bone: dict[int, list[int]] = {}
    for vi, bid in enumerate(vert_bone_ids):
        by_bone.setdefault(bid, []).append(vi)
    for bid, vis in by_bone.items():
        vg_list[bid].add(vis, 1.0, "REPLACE")

    mesh_obj.parent = arm_obj
    am = mesh_obj.modifiers.new("Armature", "ARMATURE")
    am.object = arm_obj

    # Export LOD0 + explicit safe LOD1 (52%) & LOD2 (26%)
    def export_sk(target_obj, out_fbx: Path):
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        target_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx), use_selection=True, object_types={"ARMATURE", "MESH"},
            global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", use_tspace=True,
            add_leaf_bones=False, bake_anim=False, armature_nodetype="NULL", colors_type="SRGB",
        )

    tris0 = sum(len(p.vertices) - 2 for p in mesh_obj.data.polygons)
    verts0 = len(mesh_obj.data.vertices)
    p0 = EXP_P2_DIR / "SK_MagicCrystalConstruct_Phase2_LOD0.fbx"
    export_sk(mesh_obj, p0)
    lods = {"LOD0": {"verts": verts0, "tris": tris0, "fbx": str(p0)}}

    for idx, ratio in [(1, 0.52), (2, 0.26)]:
        dup = mesh_obj.copy()
        dup.data = mesh_obj.data.copy()
        dup.name = f"SK_MagicCrystalConstruct_Phase2_LOD{idx}"
        dup.modifiers.clear()
        bpy.context.scene.collection.objects.link(dup)
        dec = dup.modifiers.new("SafeDecimate", "DECIMATE")
        dec.ratio = ratio
        dec.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.modifier_apply(modifier="SafeDecimate")
        dup.parent = arm_obj
        dam = dup.modifiers.new("Armature", "ARMATURE")
        dam.object = arm_obj
        lt = sum(len(p.vertices) - 2 for p in dup.data.polygons)
        lv = len(dup.data.vertices)
        lp = EXP_P2_DIR / f"SK_MagicCrystalConstruct_Phase2_LOD{idx}.fbx"
        export_sk(dup, lp)
        lods[f"LOD{idx}"] = {"verts": lv, "tris": lt, "fbx": str(lp)}
        bpy.data.objects.remove(dup, do_unlink=True)

    xs = [v.co.x for v in mesh_obj.data.vertices]
    ys = [v.co.y for v in mesh_obj.data.vertices]
    zs = [v.co.z for v in mesh_obj.data.vertices]
    info = {
        "name": mesh_obj.name,
        "bones": len(bone_names),
        "bone_names": bone_names,
        "open_edges": open_edges,
        "dims_cm": [round(max(xs) - min(xs), 1), round(max(ys) - min(ys), 1), round(max(zs) - min(zs), 1)],
        "min_z": round(min(zs), 2),
        "max_z": round(max(zs), 2),
        "lods": lods,
    }
    print("[PHASE2 CONSTRUCT]", json.dumps(info, ensure_ascii=False))
    return arm_obj, mesh_obj, info


# ---------------------------------------------------------------------------
# 4. ETHEREAL ORBITING BLUE GLOW AURA MESHES (Phase 1 & Phase 2, CastShadow=False)
# ---------------------------------------------------------------------------
def build_ethereal_aura_ribbon_mesh(
    name: str,
    ribbons: list[tuple[float, float, float, float, float, float, float]],
    mat: bpy.types.Material,
    out_fbx: Path,
) -> dict:
    """Creates soft sweeping spiral ribbons with clean continuous UV (U=along arc, V=across ribbon width)
    for procedural HLSL ethereal blue glow wisps (M_MagicCrystalConstruct_EtherealAura).
    Each ribbon spec: (r_bot, r_top, z_bot, z_top, turns, phase_rad, width_cm).
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    segs = 44
    for r_bot, r_top, z_bot, z_top, turns, phase, width in ribbons:
        cols = []
        for si in range(segs + 1):
            t = si / float(segs)
            ang = phase + t * turns * math.tau
            r = r_bot + (r_top - r_bot) * t + math.sin(t * math.pi * 2.0) * (width * 0.32)
            z = z_bot + (z_top - z_bot) * t
            # Taper width smoothly to narrow feather at both ends
            w_loc = width * (0.28 + 0.72 * math.sin(t * math.pi))
            c = Vector((math.cos(ang) * r, math.sin(ang) * r, z))
            # Tilt ribbon slightly outward so it reads cleanly from all camera angles
            out_dir = Vector((math.cos(ang), math.sin(ang), 0.35)).normalized()
            up_dir  = Vector((-math.cos(ang) * 0.25, -math.sin(ang) * 0.25, 1.0)).normalized()
            v0 = bm.verts.new(c - up_dir * (w_loc * 0.5) - out_dir * (w_loc * 0.14))
            v1 = bm.verts.new(c + up_dir * (w_loc * 0.5) + out_dir * (w_loc * 0.14))
            cols.append((v0, v1, t))
        for si in range(segs):
            v00, v01, t0 = cols[si]
            v10, v11, t1 = cols[si + 1]
            f = bm.faces.new((v00, v10, v11, v01))
            f.material_index = 0
            f.smooth = True
            uvs = [(t0, 0.0), (t1, 0.0), (t1, 1.0), (t0, 1.0)]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    obj = bmesh_to_object(name, bm, [mat])
    bm.free()
    stats = export_static_lods(obj, out_fbx.parent, out_fbx.stem, lod_ratios=())
    bpy.data.objects.remove(obj, do_unlink=True)
    return stats


# ---------------------------------------------------------------------------
# Main Orchestrator
# ---------------------------------------------------------------------------
def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01

    mats = create_preview_materials()

    # 1. Phase 1 Mountain Mound
    p1_obj, p1_info = build_phase1_crystal_mound(mats)
    # Move Phase 1 aside inside Master .blend only AFTER exporting at origin so Master .blend inspects both!

    # 2. 4 Exploding Basalt + Sapphire Shatter Debris Chunks
    debris_info = build_shatter_debris_chunks(mats)

    # 3. Phase 2 Awakened Floating Construct (39-Bone SkeletalMesh)
    arm_obj, p2_obj, p2_info = build_phase2_construct(mats)

    # 4. Ethereal Orbiting Blue Glow Aura Shells (Phase 1 & Phase 2)
    p1_aura_info = build_ethereal_aura_ribbon_mesh(
        "SM_MagicCrystalConstruct_Phase1Aura",
        [
            (195.0, 118.0,  26.0, 290.0, 1.25, 0.00, 28.0),
            (182.0, 102.0,  42.0, 315.0, 1.15, 2.09, 24.0),
            (168.0,  86.0,  18.0, 268.0, 1.30, 4.19, 22.0),
            ( 88.0,  64.0,  72.0, 205.0, 0.85, 1.20, 18.0),
        ],
        mats[MAT_AURA],
        EXP_VFX_DIR / "SM_MagicCrystalConstruct_Phase1Aura.fbx",
    )
    p2_aura_info = build_ethereal_aura_ribbon_mesh(
        "SM_MagicCrystalConstruct_Phase2Aura",
        [
            ( 58.0,  84.0,  44.0, 262.0, 1.40, 0.00, 16.0),
            ( 52.0,  76.0,  58.0, 274.0, 1.35, 3.14, 15.0),
            ( 94.0, 108.0, 118.0, 232.0, 0.95, 1.57, 13.0),
            ( 42.0,  52.0, 162.0, 244.0, 1.10, 4.71, 14.0),
        ],
        mats[MAT_AURA],
        EXP_VFX_DIR / "SM_MagicCrystalConstruct_Phase2Aura.fbx",
    )

    # Save Clean Dual-Phase Master .blend (Phase 2 stays at origin for animation authoring; Phase 1 offset -520X in .blend only!)
    p1_obj.location = Vector((-520.0, 0.0, 0.0))
    master_blend = MASTER_DIR / "MagicCrystalConstruct_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    meta = {
        "feature": "MagicCrystalConstruct_DualPhase_V1_20261209",
        "master_blend": str(master_blend),
        "phase1_mound": p1_info,
        "phase2_construct": p2_info,
        "shatter_debris": debris_info,
        "aura_shells": {"phase1": p1_aura_info, "phase2": p2_aura_info},
    }
    meta_path = PROD_DIR / "blender_master_manifest.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[BLENDER MASTER COMPLETE]", meta_path)


if __name__ == "__main__":
    main()
