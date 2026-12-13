"""Author SK_CrystalCorruptedMiner (55-bone Pickaxe Miner + Razor-Faceted Eye/Neck/Back Magic Crystals)
and SM_DungeonEvent_SingingMinerSack (overflowing miner's ore sack for Red Event #13) in Blender 5.1.

V2 Studio Art Upgrade:
  - Eye sockets preserve the miner's gaunt eyelids & brow ridge; razor-slender layered sapphire crystal
    needles & micro-splinters erupt from DEEP inside both orbital cavities with zero blobby clay plugs.
  - Neck outcrops sit organically along the lateral sternocleidomastoid tendons & collar seam (never
    blocking the throat midline) with low, sharp flat-shaded fractured mineral shale crusts.
  - Back geode eruption layers jagged flat-shaded host-rock fissures -> dense baby crystal base skirt ->
    towering tapered hexagonal hero spires with razor 34%-length pyramidal terminations.
  - Strictly preserves the exact 55-bone Armature of MinerZombie_Master_V2.blend (100% compatible with
    SK_MinerZombie_Base_Skeleton in UE 5.8, zero_weight_verts=0, max_influences<=4).
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Dict, List, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

MINER_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies")
MASTER_V2 = MINER_SRC / "BlenderMaster" / "MinerZombie_Master_V2.blend"

OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CrystalCorruptedMiner")
OUT_BLEND = OUT_ROOT / "BlenderMaster" / "CrystalCorruptedMiner_Master.blend"
OUT_CHAR_FBX = OUT_ROOT / "Exports" / "Character" / "SK_CrystalCorruptedMiner.fbx"
OUT_SACK_FBX = OUT_ROOT / "Exports" / "Props" / "SM_DungeonEvent_SingingMinerSack.fbx"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\CrystalCorruptedMiner_20261209")

for p in (OUT_BLEND.parent, OUT_CHAR_FBX.parent, OUT_SACK_FBX.parent, REV_DIR):
    p.mkdir(parents=True, exist_ok=True)


def make_preview_mat(name: str, base_rgba: Tuple[float, float, float, float], rough: float,
                     metal: float = 0.0, emis_rgba: Tuple[float, float, float, float] | None = None,
                     emis_strength: float = 0.0) -> bpy.types.Material:
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = base_rgba
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emis_rgba is not None and emis_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = emis_rgba
        bsdf.inputs["Emission Strength"].default_value = emis_strength
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def ortho_basis(axis: Vector) -> Tuple[Vector, Vector, Vector]:
    z = axis.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    x = ref.cross(z).normalized()
    y = z.cross(x).normalized()
    return x, y, z


def add_faceted_crystal(
    bm: bmesh.types.BMesh,
    uv_layer,
    root_pos: Vector,
    direction: Vector,
    length: float,
    radius: float,
    mat_idx: int,
    rng: random.Random,
    sides: int = 6,
    taper_mid: float = 0.72,
    tip_frac: float = 0.34,
    twist_deg: float = 0.0,
) -> List[bmesh.types.BMVert]:
    """Create a razor-tapered asymmetric hexagonal magic crystal spire with crisp flat facets."""
    bx, by, bz = ortho_basis(direction)
    rot_ang = rng.uniform(0.0, math.tau)
    # Asymmetric crystallographic facet widths
    rad_scales = [rng.uniform(0.72, 1.18) for _ in range(sides)]
    angle_jit = [rng.uniform(-0.10, 0.10) for _ in range(sides)]

    # Tapered crystalline profile: embedded root -> flared mineral base -> slender tapered shaft -> sharp chisel shoulder -> razor tip
    z_fracs = [0.0, 0.18, 0.62, 1.0 - tip_frac]
    r_mults = [0.92, 1.05, taper_mid, taper_mid * 0.68]
    tw_rad = math.radians(twist_deg)

    rings: List[List[bmesh.types.BMVert]] = []
    created_verts: List[bmesh.types.BMVert] = []

    for zf, rm in zip(z_fracs, r_mults):
        ring: List[bmesh.types.BMVert] = []
        tw = tw_rad * zf
        for i in range(sides):
            ang = rot_ang + (math.tau * i / sides) + angle_jit[i] + tw
            r = radius * rm * rad_scales[i]
            bow = math.sin(zf * math.pi) * radius * 0.10
            co = root_pos + bz * (zf * length) + (bx * math.cos(ang) + by * math.sin(ang)) * r + bx * bow
            v = bm.verts.new(co)
            ring.append(v)
            created_verts.append(v)
        rings.append(ring)

    tip_off = (bx * rng.uniform(-0.12, 0.12) + by * rng.uniform(-0.12, 0.12)) * radius
    v_tip = bm.verts.new(root_pos + bz * length + tip_off)
    v_bot = bm.verts.new(root_pos - bz * (radius * 0.40))
    created_verts.extend([v_tip, v_bot])

    def assign_face(verts, v_coords):
        try:
            f = bm.faces.new(verts)
        except ValueError:
            return
        f.material_index = mat_idx
        f.smooth = False
        for loop, uv in zip(f.loops, v_coords):
            loop[uv_layer].uv = uv

    for i in range(sides):
        j = (i + 1) % sides
        assign_face([rings[0][j], rings[0][i], v_bot], [(j / sides, 0.0), (i / sides, 0.0), (0.5, 0.0)])

    for r_i in range(len(rings) - 1):
        v0, v1 = z_fracs[r_i], z_fracs[r_i + 1]
        for i in range(sides):
            j = (i + 1) % sides
            u0, u1 = i / sides, (i + 1) / sides
            assign_face(
                [rings[r_i][i], rings[r_i][j], rings[r_i + 1][j], rings[r_i + 1][i]],
                [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
            )

    top_v = z_fracs[-1]
    for i in range(sides):
        j = (i + 1) % sides
        u0, u1 = i / sides, (i + 1) / sides
        assign_face(
            [rings[-1][i], rings[-1][j], v_tip],
            [(u0, top_v), (u1, top_v), (0.5 * (u0 + u1), 1.0)],
        )

    return created_verts


def add_shale_crust_plates(
    bm: bmesh.types.BMesh,
    uv_layer,
    center: Vector,
    normal: Vector,
    radius_xy: float,
    thickness_out: float,
    embed_in: float,
    mat_idx: int,
    rng: random.Random,
    num_plates: int = 5,
) -> List[bmesh.types.BMVert]:
    """Create sharp, flat-shaded fractured dark crystalline shale shards hugging the eruption seam
    (zero smooth clay/play-doh blobs — crisp interlocking rocky mineral plates!)."""
    bx, by, bz = ortho_basis(normal)
    created: List[bmesh.types.BMVert] = []

    for p_i in range(num_plates):
        ang = (math.tau * p_i / max(1, num_plates)) + rng.uniform(-0.35, 0.35)
        radial_d = radius_xy * rng.uniform(0.18, 0.62)
        p_root = center + (bx * math.cos(ang) + by * math.sin(ang)) * radial_d - bz * embed_in
        # Plate tilts slightly outward from center like cracked mineral bark around crystal roots
        tilt = (bx * math.cos(ang) + by * math.sin(ang)) * rng.uniform(0.28, 0.58) + bz * rng.uniform(0.78, 0.96)
        p_len = embed_in + thickness_out * rng.uniform(0.65, 1.25)
        p_rad = radius_xy * rng.uniform(0.32, 0.52)
        created += add_faceted_crystal(
            bm, uv_layer, p_root, tilt, p_len, p_rad, mat_idx, rng,
            sides=5, taper_mid=0.78, tip_frac=0.42, twist_deg=rng.uniform(-10, 10)
        )
    return created


def sample_surface(bvh: BVHTree, origin: Vector, ray_dir: Vector, fallback: Vector) -> Tuple[Vector, Vector]:
    loc, norm, idx, dist = bvh.ray_cast(origin, ray_dir.normalized(), 80.0)
    if loc is not None and norm is not None:
        n = norm.normalized()
        if n.dot(-ray_dir.normalized()) < 0.0:
            n = -n
        return loc.copy(), n
    return fallback.copy(), (-ray_dir).normalized()


def extract_vertex_weights(mesh_obj: bpy.types.Object, vert_idx: int,
                           allow_bones: set[str] | None = None) -> List[Tuple[str, float]]:
    v = mesh_obj.data.vertices[vert_idx]
    vg_names = {g.index: g.name for g in mesh_obj.vertex_groups}
    pairs: List[Tuple[str, float]] = []
    for g in v.groups:
        bn = vg_names.get(g.group)
        if not bn or g.weight <= 1e-4:
            continue
        if allow_bones is not None and bn not in allow_bones:
            continue
        pairs.append((bn, float(g.weight)))
    if not pairs and allow_bones:
        pairs = [(next(iter(allow_bones)), 1.0)]
    pairs.sort(key=lambda kv: kv[1], reverse=True)
    pairs = pairs[:4]
    tot = sum(w for _, w in pairs)
    if tot <= 1e-6:
        return [("Spine", 1.0)]
    return [(bn, w / tot) for bn, w in pairs]


def build_crystal_corrupted_miner() -> dict:
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_V2))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers))
    body.name = "SK_CrystalCorruptedMiner"
    body.data.name = "SK_CrystalCorruptedMiner"

    # Append 2 material slots (Slots 0..2 stay identical to SK_MinerZombie_Base!)
    m_host = make_preview_mat("MI_CrystalMiner_HostRock", (0.032, 0.044, 0.068, 1.0), rough=0.82, metal=0.14)
    m_crys = make_preview_mat(
        "MI_CrystalMiner_Crystal",
        (0.03, 0.24, 0.86, 1.0),
        rough=0.12,
        metal=0.06,
        emis_rgba=(0.06, 0.44, 1.0, 1.0),
        emis_strength=2.2,
    )
    body.data.materials.append(m_host)
    body.data.materials.append(m_crys)
    MAT_HOST = len(body.data.materials) - 2
    MAT_CRYS = len(body.data.materials) - 1

    base_bm = bmesh.new()
    base_bm.from_mesh(body.data)
    base_bm.verts.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(base_bm)
    kd = KDTree(len(body.data.vertices))
    for i, v in enumerate(body.data.vertices):
        kd.insert(v.co, i)
    kd.balance()
    base_bm.free()

    orig_vert_count = len(body.data.vertices)
    bm = bmesh.new()
    bm.from_mesh(body.data)
    uv_layer = bm.loops.layers.uv.verify()

    cluster_weight_records: List[Tuple[List[int], List[Tuple[str, float]]]] = []
    rng = random.Random(20261209)
    zone_stats: Dict[str, int] = {}

    def register_cluster(zone_name: str, verts: List[bmesh.types.BMVert], weights: List[Tuple[str, float]]):
        bm.verts.index_update()
        cluster_weight_records.append(([v.index for v in verts], weights))
        zone_stats[zone_name] = zone_stats.get(zone_name, 0) + len(verts)

    # =========================================================================
    # ZONE 1: BOTH EYE SOCKETS (Rigid Head = 1.0)
    # Zero clay blobs! Preserve gaunt eyelids/brow; erupt razor-sharp sapphire crystal needles
    # directly out of the sunken eye sockets with tiny fractured mineral root chips!
    # =========================================================================
    r_eye_pos, _ = sample_surface(bvh, Vector((-2.95, -18.0, 167.15)), Vector((0.0, 1.0, 0.0)), Vector((-2.95, -3.2, 167.15)))
    l_eye_pos, _ = sample_surface(bvh, Vector((+2.95, -18.0, 167.15)), Vector((0.0, 1.0, 0.0)), Vector((+2.95, -3.2, 167.15)))

    # Right Eye (-X): hero piercing sapphire crystal cluster bursting directly from the eyeball center!
    re_verts: List[bmesh.types.BMVert] = []
    re_verts += add_shale_crust_plates(
        bm, uv_layer, r_eye_pos + Vector((0.0, 0.45, 0.0)), Vector((-0.12, -0.99, 0.02)),
        radius_xy=0.95, thickness_out=0.38, embed_in=1.25, mat_idx=MAT_HOST, rng=rng, num_plates=5
    )
    for d_vec, length, rad, off in (
        (Vector((-0.26, -0.94, +0.06)), 5.4, 0.64, Vector((-0.02, 1.35, +0.02))),
        (Vector((-0.48, -0.84, +0.26)), 3.9, 0.45, Vector((-0.34, 1.25, +0.22))),
        (Vector((-0.08, -0.97, +0.24)), 3.2, 0.38, Vector((+0.26, 1.20, +0.22))),
        (Vector((-0.38, -0.88, -0.26)), 3.2, 0.38, Vector((-0.26, 1.20, -0.28))),
        (Vector((-0.14, -0.96, -0.22)), 2.5, 0.32, Vector((+0.22, 1.18, -0.22))),
        (Vector((-0.56, -0.82, -0.02)), 2.6, 0.33, Vector((-0.48, 1.20, -0.04))),
    ):
        re_verts += add_faceted_crystal(bm, uv_layer, r_eye_pos + off, d_vec, length, rad, MAT_CRYS, rng, sides=6, taper_mid=0.68, tip_frac=0.38)
    register_cluster("right_eye", re_verts, [("Head", 1.0)])

    # Left Eye (+X): tight crystalline bloom bursting directly out of the left eyeball/pupil!
    le_verts: List[bmesh.types.BMVert] = []
    le_verts += add_shale_crust_plates(
        bm, uv_layer, l_eye_pos + Vector((0.0, 0.45, 0.0)), Vector((+0.12, -0.99, 0.02)),
        radius_xy=0.92, thickness_out=0.36, embed_in=1.25, mat_idx=MAT_HOST, rng=rng, num_plates=5
    )
    for d_vec, length, rad, off in (
        (Vector((+0.20, -0.96, +0.12)), 4.2, 0.56, Vector((+0.04, 1.30, +0.04))),
        (Vector((+0.44, -0.86, -0.20)), 3.1, 0.42, Vector((+0.32, 1.22, -0.18))),
        (Vector((+0.06, -0.97, -0.22)), 2.7, 0.35, Vector((-0.20, 1.18, -0.20))),
        (Vector((+0.48, -0.84, +0.24)), 2.5, 0.34, Vector((+0.40, 1.20, +0.24))),
        (Vector((+0.12, -0.96, +0.30)), 2.3, 0.30, Vector((-0.14, 1.18, +0.24))),
    ):
        le_verts += add_faceted_crystal(bm, uv_layer, l_eye_pos + off, d_vec, length, rad, MAT_CRYS, rng, sides=6, taper_mid=0.68, tip_frac=0.38)
    register_cluster("left_eye", le_verts, [("Head", 1.0)])

    # =========================================================================
    # ZONE 2: LATERAL NECK CRYSTALS (strictly side-neck & behind collar — NOT front throat!)
    # =========================================================================
    neck_specs = [
        # Right side of neck (lateral tendon, x ~ -5.2, y ~ +3.0, z ~ 153.5)
        (
            "neck_right",
            Vector((-24.0, +2.5, 153.8)),
            Vector((+1.0, 0.0, 0.0)),
            Vector((-5.0, +2.8, 153.8)),
            {"neck", "Spine"},
            (1.9, 0.85, 1.5, 5),
            [
                (Vector((-0.82, -0.24, +0.52)), 6.8, 0.82, Vector((+1.5, +0.2, -0.2))),
                (Vector((-0.92, -0.10, +0.20)), 5.1, 0.64, Vector((+1.4, +0.3, -0.9))),
                (Vector((-0.72, -0.40, +0.56)), 4.4, 0.54, Vector((+1.3, -0.4, +0.5))),
                (Vector((-0.86, +0.26, +0.44)), 4.6, 0.56, Vector((+1.4, +0.8, +0.3))),
                (Vector((-0.78, -0.32, -0.15)), 3.2, 0.44, Vector((+1.3, -0.3, -1.2))),
            ],
        ),
        # Left side-rear of neck (curving up out of torn left collar seam, x ~ +5.4, y ~ +5.8, z ~ 152.5)
        (
            "neck_left",
            Vector((+24.0, +6.2, 152.5)),
            Vector((-1.0, 0.0, 0.0)),
            Vector((+5.2, +6.0, 152.5)),
            {"neck", "Spine"},
            (1.8, 0.80, 1.5, 5),
            [
                (Vector((+0.78, +0.20, +0.59)), 6.2, 0.76, Vector((-1.4, -0.2, -0.1))),
                (Vector((+0.90, +0.32, +0.28)), 4.8, 0.58, Vector((-1.4, +0.3, -0.8))),
                (Vector((+0.64, -0.05, +0.76)), 4.2, 0.50, Vector((-1.2, -0.4, +0.6))),
                (Vector((+0.84, +0.45, +0.10)), 3.5, 0.44, Vector((-1.3, +0.8, -0.5))),
            ],
        ),
    ]
    for zname, r_orig, r_dir, fb, allow_b, crust_sz, spires in neck_specs:
        surf_p, surf_n = sample_surface(bvh, r_orig, r_dir, fb)
        _, v_idx, _ = kd.find(surf_p)
        w = extract_vertex_weights(body, v_idx, allow_b)
        nv: List[bmesh.types.BMVert] = []
        nv += add_shale_crust_plates(
            bm, uv_layer, surf_p, surf_n,
            radius_xy=crust_sz[0], thickness_out=crust_sz[1], embed_in=crust_sz[2],
            mat_idx=MAT_HOST, rng=rng, num_plates=crust_sz[3]
        )
        for d_vec, length, rad, off in spires:
            nv += add_faceted_crystal(bm, uv_layer, surf_p + off, d_vec, length, rad, MAT_CRYS, rng, sides=6, taper_mid=0.68, tip_frac=0.36)
        register_cluster(zname, nv, w)

    # =========================================================================
    # ZONE 3: UPPER BACK & SPINE GEODE OUTCROPS (Rigid Spine / Spine01 weights)
    # Layered design: jagged flat-shaded shale plates -> dense baby crystal skirt -> towering razor spires!
    # =========================================================================
    back_specs = [
        # 3A. Hero Left Upper Scapula Crown (peeks dramatically above left shoulder from front 3/4!)
        (
            "back_left_scapula",
            Vector((+8.2, +44.0, 141.5)),
            Vector((-0.08, -1.0, -0.04)),
            Vector((+8.2, 20.5, 141.5)),
            {"Spine", "Spine01"},
            (6.8, 2.8, 3.0, 9),
            [
                # Hero towering spires
                (Vector((+0.36, +0.64, +0.68)), 31.0, 2.65, Vector((-0.5, -2.5, -0.4))),
                (Vector((+0.56, +0.58, +0.59)), 23.5, 2.10, Vector((+1.6, -2.3, +0.8))),
                (Vector((+0.14, +0.72, +0.68)), 20.0, 1.85, Vector((-2.0, -2.5, +1.5))),
                (Vector((+0.62, +0.70, +0.35)), 16.5, 1.55, Vector((+2.5, -2.1, -1.8))),
                # Dense baby base shards wrapping the seam cleanly
                (Vector((+0.26, +0.86, +0.44)), 12.0, 1.25, Vector((-0.2, -2.1, -2.6))),
                (Vector((+0.68, +0.68, +0.16)), 9.5,  1.05, Vector((+3.4, -1.8, -0.4))),
                (Vector((+0.02, +0.82, +0.57)), 10.5, 1.10, Vector((-2.8, -2.2, -0.8))),
                (Vector((+0.44, +0.78, +0.44)), 8.2,  0.92, Vector((+1.2, -2.0, -3.4))),
            ],
        ),
        # 3B. Right Upper-Mid Back Fan (angled cleanly back-right, clearing right-arm overhead pickaxe swing!)
        (
            "back_right_scapula",
            Vector((-7.8, +44.0, 136.5)),
            Vector((+0.08, -1.0, -0.02)),
            Vector((-7.8, 21.4, 136.5)),
            {"Spine", "Spine01"},
            (6.2, 2.5, 2.8, 8),
            [
                (Vector((-0.38, +0.70, +0.60)), 25.0, 2.30, Vector((+0.5, -2.5, +0.3))),
                (Vector((-0.56, +0.72, +0.40)), 18.8, 1.75, Vector((-1.8, -2.2, -0.6))),
                (Vector((-0.18, +0.76, +0.62)), 16.5, 1.55, Vector((+2.0, -2.3, +1.8))),
                (Vector((-0.44, +0.86, +0.24)), 12.2, 1.25, Vector((-0.6, -2.1, -2.4))),
                (Vector((-0.62, +0.76, +0.18)), 9.2,  1.02, Vector((-2.8, -1.9, -1.8))),
                (Vector((-0.12, +0.88, +0.46)), 9.8,  1.05, Vector((+1.4, -2.0, -2.6))),
            ],
        ),
        # 3C. Central Upper-Spine Ridge Bridge
        (
            "back_spine_bridge",
            Vector((+0.4, +44.0, 132.0)),
            Vector((0.0, -1.0, 0.0)),
            Vector((+0.4, 22.1, 132.0)),
            {"Spine", "Spine01"},
            (3.8, 1.7, 2.4, 5),
            [
                (Vector((+0.06, +0.80, +0.60)), 18.0, 1.75, Vector((0.0, -2.4, +0.4))),
                (Vector((-0.24, +0.84, +0.48)), 13.5, 1.35, Vector((-1.4, -2.2, -1.4))),
                (Vector((+0.26, +0.86, +0.44)), 12.0, 1.22, Vector((+1.5, -2.2, -1.8))),
                (Vector((+0.02, +0.92, +0.38)), 8.6,  0.96, Vector((+0.2, -2.0, -3.0))),
            ],
        ),
        # 3D. Lower Thoracic Spine Tail
        (
            "back_lower_spine",
            Vector((-1.0, +44.0, 120.5)),
            Vector((0.0, -1.0, 0.0)),
            Vector((-1.0, 22.3, 120.5)),
            {"Spine01", "Spine02"},
            (3.4, 1.5, 2.3, 5),
            [
                (Vector((-0.10, +0.88, +0.46)), 14.5, 1.48, Vector((0.0, -2.3, +0.3))),
                (Vector((+0.26, +0.90, +0.34)), 10.8, 1.15, Vector((+1.3, -2.1, -1.5))),
                (Vector((-0.34, +0.91, +0.24)), 9.0,  1.00, Vector((-1.4, -2.0, -2.2))),
                (Vector((-0.04, +0.94, +0.32)), 6.8,  0.80, Vector((+0.2, -1.9, -3.4))),
            ],
        ),
    ]
    for zname, r_orig, r_dir, fb, allow_b, crust_sz, spires in back_specs:
        surf_p, surf_n = sample_surface(bvh, r_orig, r_dir, fb)
        _, v_idx, _ = kd.find(surf_p)
        w = extract_vertex_weights(body, v_idx, allow_b)
        nv = []
        nv += add_shale_crust_plates(
            bm, uv_layer, surf_p, surf_n,
            radius_xy=crust_sz[0], thickness_out=crust_sz[1], embed_in=crust_sz[2],
            mat_idx=MAT_HOST, rng=rng, num_plates=crust_sz[3]
        )
        for d_vec, length, rad, off in spires:
            nv += add_faceted_crystal(bm, uv_layer, surf_p + off, d_vec, length, rad, MAT_CRYS, rng, sides=6, taper_mid=0.68, tip_frac=0.36)
        register_cluster(zname, nv, w)

    bm.normal_update()
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()

    # Assign rigid bone weights per crystal cluster!
    vg_by_name = {g.name: g for g in body.vertex_groups}
    for v_indices, weights in cluster_weight_records:
        for bn, weight in weights:
            vg = vg_by_name.get(bn)
            if vg is None:
                vg = body.vertex_groups.new(name=bn)
                vg_by_name[bn] = vg
            vg.add(v_indices, float(weight), "REPLACE")

    # Hard Skinning Gate
    zero_w = 0
    max_inf = 0
    for v in body.data.vertices:
        infs = [g for g in v.groups if g.weight > 1e-5]
        if not infs:
            zero_w += 1
        if len(infs) > max_inf:
            max_inf = len(infs)
    if zero_w > 0 or max_inf > 4:
        raise RuntimeError(f"Skinning QA FAILED: zero_w={zero_w}, max_inf={max_inf}")

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    # Export exact 1:1 cm FBX matching SK_MinerZombie_Base_Skeleton contract
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_CHAR_FBX),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        global_scale=1.0,
        apply_unit_scale=False,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        armature_nodetype="NULL",
        bake_anim=False,
    )

    total_tris = sum(max(1, len(p.vertices) - 2) for p in body.data.polygons)
    pts = np.array([v.co[:] for v in body.data.vertices])
    meta = {
        "mesh": body.name,
        "bones": len(arm.data.bones),
        "orig_verts": orig_vert_count,
        "added_crystal_verts": len(body.data.vertices) - orig_vert_count,
        "total_verts": len(body.data.vertices),
        "total_tris": total_tris,
        "zero_weight_verts": zero_w,
        "max_influences": max_inf,
        "materials": [m.name for m in body.data.materials],
        "bounds_min_cm": [round(float(x), 2) for x in pts.min(axis=0)],
        "bounds_max_cm": [round(float(x), 2) for x in pts.max(axis=0)],
        "zones": zone_stats,
        "fbx": str(OUT_CHAR_FBX),
    }

    render_miner_preview_views()
    return meta


def render_miner_preview_views() -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 768
    scene.render.resolution_y = 768
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("CrystalMinerQA")
    scene.world = world
    world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs[0].default_value = (0.04, 0.055, 0.08, 1.0)
        bg.inputs[1].default_value = 0.72

    def add_light(name, loc, target, energy, size, color=(1.0, 0.96, 0.92)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    add_light("Key", (140, -210, 210), (0, 5, 130), 2200000, 120, (1.0, 0.96, 0.90))
    add_light("Rim", (-160, 220, 200), (0, 15, 135), 2600000, 130, (0.68, 0.85, 1.0))

    cam_d = bpy.data.cameras.new("QACam")
    cam = bpy.data.objects.new("QACam", cam_d)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam

    views = [
        ("01_eyes_neck_macro_v2.png", (18, -56, 165), (0, 2, 160), 62),
        ("02_front_3q_hero_v2.png", (125, -195, 138), (0, 4, 118), 44),
        ("03_rear_back_crystals_v2.png", (-85, 175, 148), (0, 16, 132), 48),
        ("04_right_profile_v2.png", (-175, -25, 142), (0, 8, 132), 48),
    ]
    for fname, loc, tgt, lens in views:
        cam_d.lens = lens
        cam.location = loc
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(REV_DIR / fname)
        bpy.ops.render.render(write_still=True)


def build_ore_sack_prop() -> dict:
    """Author SM_DungeonEvent_SingingMinerSack: slumped canvas/burlap ore sack tied with hemp rope
    and overflowing with dark ore nuggets + glowing sapphire magic crystals (Z_min == 0.00 cm!)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01

    m_burlap = make_preview_mat("MI_Sack_Burlap", (0.24, 0.19, 0.14, 1.0), rough=0.88, metal=0.0)
    m_ore = make_preview_mat("MI_Sack_OreRock", (0.07, 0.08, 0.10, 1.0), rough=0.72, metal=0.22)
    m_crys = make_preview_mat(
        "MI_Sack_Crystal", (0.04, 0.28, 0.88, 1.0), rough=0.14, metal=0.05,
        emis_rgba=(0.08, 0.48, 1.0, 1.0), emis_strength=2.2
    )

    me = bpy.data.meshes.new("SM_DungeonEvent_SingingMinerSack")
    obj = bpy.data.objects.new("SM_DungeonEvent_SingingMinerSack", me)
    bpy.context.collection.objects.link(obj)
    me.materials.append(m_burlap)  # Slot 0
    me.materials.append(m_ore)     # Slot 1
    me.materials.append(m_crys)    # Slot 2

    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()
    rng = random.Random(20261210)

    rings_spec = [
        (0.0,  16.0, 14.0, 0.0),
        (3.5,  24.5, 21.5, 0.2),
        (11.0, 27.2, 23.8, 0.8),
        (20.0, 25.0, 22.0, 1.2),
        (29.0, 20.8, 18.5, 0.9),
        (36.0, 15.8, 14.5, 0.4),
        (39.5, 17.8, 16.5, 0.2),
        (43.5, 19.6, 18.2, 0.1),
        (41.5, 16.2, 15.0, 0.1),
        (35.0, 14.2, 13.0, 0.1),
    ]
    segs = 28
    sack_rings: List[List[bmesh.types.BMVert]] = []
    for ri, (z, rx, ry, lean_x) in enumerate(rings_spec):
        ring: List[bmesh.types.BMVert] = []
        for s in range(segs):
            ang = math.tau * s / segs
            fold = 1.0 + 0.055 * math.sin(ang * 5.0 + ri * 0.45) + 0.032 * math.cos(ang * 9.0 - ri * 0.6)
            if ri in (1, 2, 3):
                fold += 0.045 * math.sin(ang * 3.0 + 1.1)
            if ri == 0:
                fold = 1.0
            x = math.cos(ang) * rx * fold + lean_x
            y = math.sin(ang) * ry * fold
            z_j = z + (0.65 * math.sin(ang * 4.0) if ri in (6, 7) else 0.0)
            if ri == 0:
                z_j = 0.0
            ring.append(bm.verts.new(Vector((x, y, max(0.0, z_j)))))
        sack_rings.append(ring)

    v_bot = bm.verts.new(Vector((0.0, 0.0, 0.0)))
    v_in = bm.verts.new(Vector((0.0, 0.0, 34.5)))

    def make_f(vs, uvs, mat_i, smooth=True):
        try:
            f = bm.faces.new(vs)
        except ValueError:
            return
        f.material_index = mat_i
        f.smooth = smooth
        for lp, uvc in zip(f.loops, uvs):
            lp[uv].uv = uvc

    for ri in range(len(sack_rings) - 1):
        v0, v1 = ri / float(len(sack_rings) - 1), (ri + 1) / float(len(sack_rings) - 1)
        for s in range(segs):
            sn = (s + 1) % segs
            make_f(
                [sack_rings[ri][s], sack_rings[ri][sn], sack_rings[ri + 1][sn], sack_rings[ri + 1][s]],
                [(s / segs * 2.0, v0 * 2.0), ((s + 1) / segs * 2.0, v0 * 2.0),
                 ((s + 1) / segs * 2.0, v1 * 2.0), (s / segs * 2.0, v1 * 2.0)],
                0, smooth=True,
            )
    for s in range(segs):
        sn = (s + 1) % segs
        make_f([sack_rings[0][sn], sack_rings[0][s], v_bot], [(0, 0), (1, 0), (0.5, 0.5)], 0, smooth=True)
        make_f([sack_rings[-1][s], sack_rings[-1][sn], v_in], [(0, 0), (1, 0), (0.5, 0.5)], 1, smooth=False)

    for wrap_z in (35.0, 36.8):
        rope_segs, tube_segs = 28, 8
        rope_rings = []
        for s in range(rope_segs):
            ang = math.tau * s / rope_segs
            cx = math.cos(ang) * 16.4 + 0.4
            cy = math.sin(ang) * 15.1
            rad_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            tr = []
            for ts in range(tube_segs):
                ta = math.tau * ts / tube_segs
                r_tube = 1.05 + 0.12 * math.sin(ang * 14.0 + ta * 2.0)
                co = Vector((cx, cy, wrap_z)) + rad_dir * (math.cos(ta) * r_tube) + Vector((0, 0, math.sin(ta) * r_tube))
                tr.append(bm.verts.new(co))
            rope_rings.append(tr)
        for s in range(rope_segs):
            sn = (s + 1) % rope_segs
            for ts in range(tube_segs):
                tsn = (ts + 1) % tube_segs
                make_f(
                    [rope_rings[s][ts], rope_rings[sn][ts], rope_rings[sn][tsn], rope_rings[s][tsn]],
                    [(s / rope_segs * 4.0, ts / tube_segs), ((s + 1) / rope_segs * 4.0, ts / tube_segs),
                     ((s + 1) / rope_segs * 4.0, (ts + 1) / tube_segs), (s / rope_segs * 4.0, (ts + 1) / tube_segs)],
                    0, smooth=True,
                )

    ore_spots = [
        (Vector((0.0, 0.0, 38.5)), 7.2),
        (Vector((-6.5, 3.8, 39.2)), 5.8),
        (Vector((6.8, -3.2, 39.0)), 6.0),
        (Vector((2.2, 7.0, 38.6)), 5.4),
        (Vector((-4.2, -6.4, 38.8)), 5.2),
        (Vector((9.5, 4.5, 38.0)), 4.6),
        (Vector((-9.0, -1.5, 38.2)), 4.8),
        (Vector((28.5, -12.0, 3.2)), 4.6),
        (Vector((24.0, -19.5, 2.5)), 3.6),
        (Vector((-26.0, -14.0, 2.8)), 4.0),
    ]
    for pos, rad in ore_spots:
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad)
        for v in ret["verts"]:
            p = v.co
            n_bump = 0.78 + 0.34 * abs(math.sin(p.x * 0.45 + p.y * 0.37) * math.cos(p.z * 0.52))
            v.co = Vector((p.x * n_bump * 1.12, p.y * n_bump * 0.94, max(-pos.z + 0.1, p.z * n_bump * 0.78))) + pos
        for f in set(f for v in ret["verts"] for f in v.link_faces):
            f.material_index = 1
            f.smooth = False
            for lp in f.loops:
                lp[uv].uv = (lp.vert.co.x * 0.04 + 0.5, lp.vert.co.z * 0.04 + 0.5)

    for root_p, d_vec, length, rad in (
        (Vector((1.5, -1.0, 38.0)), Vector((0.18, -0.22, 0.96)), 15.0, 2.2),
        (Vector((-4.5, 2.5, 38.5)), Vector((-0.34, 0.20, 0.92)), 12.2, 1.8),
        (Vector((5.8, 3.4, 38.2)), Vector((0.40, 0.25, 0.88)), 10.8, 1.65),
        (Vector((-2.0, -5.2, 38.2)), Vector((-0.18, -0.44, 0.88)), 9.8, 1.55),
        (Vector((26.5, -15.8, 0.4)), Vector((0.68, -0.52, 0.52)), 9.5, 1.50),
    ):
        add_faceted_crystal(bm, uv, root_p, d_vec, length, rad, 2, rng, sides=6, taper_mid=0.68, tip_frac=0.36)

    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.update()

    min_z = min(v.co.z for v in me.vertices)
    for v in me.vertices:
        v.co.z -= min_z
    me.update()

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_SACK_FBX),
        use_selection=True,
        object_types={"MESH"},
        global_scale=1.0,
        apply_unit_scale=False,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        bake_anim=False,
    )

    # Quick Cycles render of Ore Sack
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 20
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 576
    scene.render.resolution_y = 576
    scene.view_settings.view_transform = "AgX"
    world = bpy.data.worlds.new("SackQA")
    scene.world = world
    world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs[0].default_value = (0.04, 0.055, 0.08, 1.0)
        bg.inputs[1].default_value = 0.72
    ld = bpy.data.lights.new("K", type="AREA"); ld.energy = 1200000; ld.size = 90
    lo = bpy.data.objects.new("K", ld); bpy.context.collection.objects.link(lo)
    lo.location = (80, -110, 120)
    lo.rotation_euler = (Vector((0, 0, 22)) - lo.location).to_track_quat("-Z", "Y").to_euler()
    cd = bpy.data.cameras.new("C"); cd.lens = 50
    co = bpy.data.objects.new("C", cd); bpy.context.collection.objects.link(co)
    co.location = (75, -95, 68)
    co.rotation_euler = (Vector((2, 0, 24)) - co.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = co
    scene.render.filepath = str(REV_DIR / "05_ore_sack_v2.png")
    bpy.ops.render.render(write_still=True)

    pts = np.array([v.co[:] for v in me.vertices])
    return {
        "mesh": obj.name,
        "verts": len(me.vertices),
        "tris": sum(max(1, len(p.vertices) - 2) for p in me.polygons),
        "materials": [m.name for m in me.materials],
        "bounds_min_cm": [round(float(x), 2) for x in pts.min(axis=0)],
        "bounds_max_cm": [round(float(x), 2) for x in pts.max(axis=0)],
        "fbx": str(OUT_SACK_FBX),
    }


def main() -> None:
    char_meta = build_crystal_corrupted_miner()
    sack_meta = build_ore_sack_prop()
    summary = {"character": char_meta, "ore_sack": sack_meta}
    (OUT_ROOT / "author_report.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("CRYSTAL_MINER_V2_OK:", json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
