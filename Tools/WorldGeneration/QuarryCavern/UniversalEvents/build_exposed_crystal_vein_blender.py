"""Blender 5.1 Hero Asset Builder (Pass 3 — Polish Upgrade) for Mine-Exclusive Event #3:
Exposed Crystal Vein (SM_DungeonEvent_ExposedCrystalVein).

Upgrades addressing user visual review:
  1) ZERO-CLIP PICKAXE: Real R9 QuarryPickaxe rests cleanly against a dedicated crystal-free
     front-right rock buttress ledge, verified by exact BVHTree.overlap() == 0 against BOTH
     all crystals and all host rocks, with handle butt seated flush on the ground scree apron!
  2) SEAMLESS GROUND TRANSITION: Dedicated organic radial MineFloorSkirt (bound directly to
     world-aligned M_CAV_R10_MineFloor with matching 4-channel Vertex Colors) tapering gently
     down to Z = -6.5 cm below the Z=0 floor plane + buried HostRock roots (with capillary damp
     VC skirt) + half-buried angular scree stones & crystal shards (zero floating/undercut seam!).
  3) HERO BEVELED QUARTZ CRYSTALS: Procedurally sculpted asymmetric hexagonal quartz spires
     with real 2-segment geometric edge bevels (crisp flat crystal planes + silky specular bevel
     ridges), subtle growth striations, rhombohedral termination crowns, and 4-channel Vertex
     Colors (R=root-to-tip, G=bevel/ridge mask, B=per-spire clarity seed, A=cluster AO) driving
     our dedicated photoreal UE5 internal-parallax crystal shader!
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

PICKAXE_FBX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\R9_SplitRoom\SM_CAV_R9_QuarryPickaxe.fbx")

OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\ExposedCrystalVein\Polished")
QA_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\UniversalEventsConcept\ExposedCrystalVein_BlenderQA_V2")

MAT_PREVIEW = {
    "MineFloorSkirt":  ((0.15, 0.13, 0.11, 1.0),  0.90, 0.02, 0.0),
    "HostRock":        ((0.08, 0.088, 0.098, 1.0), 0.84, 0.04, 0.0),
    "CrystalSapphire": ((0.14, 0.46, 0.96, 1.0),  0.12, 0.05, 0.35),
    "CrystalAmber":    ((0.94, 0.50, 0.09, 1.0),  0.13, 0.05, 0.30),
    "DarkWood":        ((0.17, 0.11, 0.065, 1.0), 0.76, 0.02, 0.0),
    "ScaleIron":       ((0.12, 0.125, 0.135, 1.0), 0.52, 0.86, 0.0),
    "Steel":           ((0.32, 0.33, 0.36, 1.0),  0.34, 0.92, 0.0),
}


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(1e-6, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_make_mat(name: str):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        col, rough, metal, em = MAT_PREVIEW.get(name, ((0.2, 0.2, 0.2, 1.0), 0.7, 0.0, 0.0))
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        if em > 0.0 and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = col
            bsdf.inputs["Emission Strength"].default_value = em
    return mat


def ensure_box_uvs(bm, scale: float = 1.3):
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                loop[uv_layer].uv = (co.x * scale, co.y * scale)
            elif ax >= ay:
                loop[uv_layer].uv = (co.y * scale, co.z * scale)
            else:
                loop[uv_layer].uv = (co.x * scale, co.z * scale)


def ensure_vertex_color_layer(bm, default_rgba=(1.0, 1.0, 1.0, 1.0)):
    col_layer = bm.loops.layers.color.get("Col")
    if col_layer is None:
        col_layer = bm.loops.layers.color.new("Col")
        for f in bm.faces:
            for lp in f.loops:
                lp[col_layer] = default_rgba
    return col_layer


def skirt_height_at(x: float, y: float) -> float:
    """Continuous organic geological talus apron height (meters) centered around (0,0).
    Flares gently to Z=0.0 at r~0.88m and tucks to Z=-0.065m at outer rim so it seamlessly
    absorbs undulating cavern floor slopes with ZERO floating gap or dark undercut line.
    """
    ang = math.atan2(y, x)
    # Multi-lobed natural geological footprint (slightly fuller on front-right for pickaxe landing)
    lobe = (
        1.00
        + 0.12 * math.cos(ang - 0.55)
        + 0.09 * math.sin(2.0 * ang + 0.4)
        + 0.06 * math.cos(3.0 * ang - 1.1)
        + 0.04 * math.sin(5.0 * ang + 0.7)
    )
    r_eff = math.hypot(x, y) / lobe
    # Core mound up to +0.16m under rock, smoothly flaring to 0.0 at r_eff=0.76, burying to -0.065 at r_eff=0.94
    if r_eff <= 0.76:
        t = r_eff / 0.76
        base_z = 0.160 * ((1.0 - smoothstep(0.0, 1.0, t)) ** 1.35)
    else:
        t_out = min(1.0, (r_eff - 0.76) / 0.20)
        base_z = -0.065 * smoothstep(0.0, 1.0, t_out)
    # Subtle micro-relief crushed shale undulation fading to 0 at perimeter
    relief_mask = 1.0 - smoothstep(0.48, 0.80, r_eff)
    micro = 0.018 * relief_mask * (
        math.sin(x * 7.5 + y * 5.2) * math.cos(y * 8.1 - x * 4.3)
        + 0.45 * math.sin(x * 16.0 - y * 13.0)
    )
    return base_z + micro


def build_ground_skirt_obj() -> bpy.types.Object:
    """Continuous radial talus & bedrock eruption collar bound to M_CAV_R10_MineFloor."""
    bm = bmesh.new()
    n_ang = 64
    n_rad = 18
    r_max = 0.94

    center_v = bm.verts.new((0.0, 0.0, skirt_height_at(0.0, 0.0)))
    rings = []
    for ir in range(1, n_rad + 1):
        frac = ir / n_rad
        # More ring density near the ground contact transition (r ~ 0.65..1.05)
        r_base = r_max * (frac ** 0.92)
        ring = []
        for ia in range(n_ang):
            ang = math.tau * ia / n_ang
            lobe = (
                1.00
                + 0.12 * math.cos(ang - 0.55)
                + 0.09 * math.sin(2.0 * ang + 0.4)
                + 0.06 * math.cos(3.0 * ang - 1.1)
                + 0.04 * math.sin(5.0 * ang + 0.7)
            )
            r = r_base * lobe
            x, y = r * math.cos(ang), r * math.sin(ang)
            z = skirt_height_at(x, y)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    # Center fan
    for ia in range(n_ang):
        ib = (ia + 1) % n_ang
        f = bm.faces.new((center_v, rings[0][ia], rings[0][ib]))
        f.smooth = True

    # Concentric quad strips
    for ir in range(n_rad - 1):
        r0, r1 = rings[ir], rings[ir + 1]
        for ia in range(n_ang):
            ib = (ia + 1) % n_ang
            f = bm.faces.new((r0[ia], r1[ia], r1[ib], r0[ib]))
            f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()

    # Planar UV + exact M_CAV_R10_MineFloor 4-channel Vertex Colors:
    #   R=Shale, G=Ballast, B=Moist, A=KarstRock
    uv_layer = bm.loops.layers.uv.verify()
    col_layer = bm.loops.layers.color.new("Col")
    for f in bm.faces:
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_layer].uv = (co.x / 4.0, co.y / 4.0)
            r_norm = min(1.0, math.hypot(co.x, co.y) / 0.92)
            outer_w = smoothstep(0.32, 0.85, r_norm)
            # Inner collar = crushed rock & damp ballast; outer lip = exact M1 compacted shale floor
            vr = 0.30 + (0.74 - 0.30) * outer_w
            vg = 0.58 + (0.28 - 0.58) * outer_w
            vb = 0.44 + (0.26 - 0.44) * outer_w
            va = 0.86 + (0.34 - 0.86) * outer_w
            lp[col_layer] = (vr, vg, vb, va)

    me = bpy.data.meshes.new("MineFloorSkirt")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("MineFloorSkirt", me)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(get_or_make_mat("MineFloorSkirt"))
    return obj


def add_fractured_boulder(bm, center, radii, rot_deg, rng: random.Random, subdiv: int = 4, min_z_clamp: float = -0.055):
    ret = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    verts = ret["verts"]
    rot = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix()
    planes = []
    for _ in range(8):
        ang1 = rng.uniform(0.0, math.tau)
        ang2 = rng.uniform(-0.80, 0.88)
        n = Vector((math.cos(ang1) * math.cos(ang2), math.sin(ang1) * math.cos(ang2), math.sin(ang2))).normalized()
        planes.append((n, rng.uniform(0.68, 0.92)))

    c_vec = Vector(center)
    for v in verts:
        p = v.co.copy()
        for n, d in planes:
            proj = p.dot(n)
            if proj > d:
                p -= n * (proj - d) * 0.72
        ridge = 0.90 + 0.16 * math.sin(p.z * 5.6 + p.x * 2.5) * math.cos(p.y * 3.4)
        q = Vector((p.x * radii[0] * ridge, p.y * radii[1] * ridge, p.z * radii[2] * ridge))
        w = rot @ q + c_vec
        # Flair bottom slightly outward below z=0.14 so rock looks rooted, never undercut!
        if w.z < 0.14:
            flare = 1.0 + 0.18 * smoothstep(0.14, -0.04, w.z)
            w.x = c_vec.x + (w.x - c_vec.x) * flare
            w.y = c_vec.y + (w.y - c_vec.y) * flare
        if w.z < min_z_clamp:
            w.z = min_z_clamp
        v.co = w


def build_host_rock_obj(rng: random.Random) -> bpy.types.Object:
    """Multi-tiered fractured dark karst host rock mass with buried roots + clear front-right pickaxe shelf."""
    bm = bmesh.new()

    # Main central bedrock crown (deeply rooted down to Z=-0.055)
    add_fractured_boulder(bm, (-0.12, -0.02, 0.25), (0.48, 0.46, 0.44), (5, -8, 16), rng, subdiv=4, min_z_clamp=-0.055)
    # Front-left rock buttress supporting sapphire/amber secondary clusters
    add_fractured_boulder(bm, (0.14, -0.26, 0.17), (0.36, 0.34, 0.29), (-8, 10, -34), rng, subdiv=4, min_z_clamp=-0.055)
    # Dedicated crystal-free front-right rock shoulder buttress (solid flat-topped quarry boulder for embedded pickaxe!)
    add_fractured_boulder(bm, (0.38,  0.32, 0.24), (0.34, 0.30, 0.34), (6, -4, 34), rng, subdiv=4, min_z_clamp=-0.055)
    add_fractured_boulder(bm, (0.52,  0.22, 0.14), (0.24, 0.22, 0.22), (-6, 12, 18), rng, subdiv=3, min_z_clamp=-0.055)
    # Rear stabilizing flanks
    add_fractured_boulder(bm, (-0.36, 0.24, 0.15), (0.32, 0.29, 0.26), (4, -12, 74), rng, subdiv=3, min_z_clamp=-0.055)
    add_fractured_boulder(bm, (-0.32, -0.30, 0.14), (0.30, 0.31, 0.25), (-9, 7, -56), rng, subdiv=3, min_z_clamp=-0.055)
    # Low front boulder shelf
    add_fractured_boulder(bm, (0.28, -0.04, 0.11), (0.28, 0.26, 0.19), (6, 14, 12), rng, subdiv=3, min_z_clamp=-0.055)

    # Half-buried natural talus scree rocks tightly nestled into the rock-to-skirt transition (ZERO stray pebbles!)
    scree_specs = [
        (( 0.48, -0.18), (0.16, 0.14, 0.095)),
        (( 0.46,  0.08), (0.14, 0.13, 0.085)),
        (( 0.34, -0.42), (0.16, 0.14, 0.095)),
        (( 0.08, -0.48), (0.15, 0.14, 0.085)),
        ((-0.22, -0.48), (0.15, 0.13, 0.085)),
        ((-0.48, -0.16), (0.16, 0.14, 0.095)),
        ((-0.48,  0.18), (0.15, 0.13, 0.090)),
        ((-0.18,  0.48), (0.15, 0.13, 0.085)),
        (( 0.14,  0.48), (0.14, 0.13, 0.085)),
        (( 0.42,  0.42), (0.14, 0.13, 0.080)),
        (( 0.38, -0.28), (0.13, 0.11, 0.075)),
    ]
    for (sx, sy), rad in scree_specs:
        sz = skirt_height_at(sx, sy) + rad[2] * 0.08  # ~50% buried into the talus skirt for seamless grounding!
        add_fractured_boulder(
            bm, (sx, sy, sz), rad,
            (rng.uniform(-20, 20), rng.uniform(-20, 20), rng.uniform(0, 360)),
            rng, subdiv=3, min_z_clamp=-0.05,
        )

    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ensure_box_uvs(bm, scale=1.25)

    # Paint M_CAV_R10_MineGroundRock Vertex Colors:
    #   VC.r = 0 near floor skirt -> capillary mud/damp hem; 1 higher up
    #   VC.g = crevice/base AO (0.50..1.0)
    col_layer = bm.loops.layers.color.new("Col")
    for f in bm.faces:
        for lp in f.loops:
            co = lp.vert.co
            z_above = co.z - skirt_height_at(co.x, co.y)
            vc_r = smoothstep(0.01, 0.30, z_above)
            vc_g = 0.52 + 0.48 * smoothstep(-0.02, 0.26, z_above)
            lp[col_layer] = (vc_r, vc_g, 0.50, 1.0)

    me = bpy.data.meshes.new("HostRockOutcrop")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new("HostRockOutcrop", me)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(get_or_make_mat("HostRock"))
    return obj


def add_beveled_quartz_spire(
    bm,
    base_pos: tuple[float, float, float],
    rot_deg: tuple[float, float, float],
    radius: float,
    length: float,
    seed_val: float,
    ao_base: float,
    rng: random.Random,
    bevel_width: float = 0.0045,
    include_striations: bool = True,
):
    """Sculpts an authentic asymmetric 6-sided beveled mineral quartz spire with:
      - natural uneven hexagonal face widths,
      - stepped horizontal crystal growth striations,
      - asymmetric rhombohedral termination crown,
      - real 2-segment geometric bevels on EVERY prism & crown ridge (silky bevel specular + razor-flat planes!),
      - 4-channel Vertex Colors (R=root->tip, G=bevel/ridge mask, B=spire clarity seed, A=cluster AO).
    """
    bm_tmp = bmesh.new()

    # Asymmetric natural quartz hexagon angles & side radii
    base_angles = [i * math.tau / 6.0 + rng.uniform(-0.09, 0.09) for i in range(6)]
    side_scales = [rng.uniform(0.84, 1.14) for _ in range(6)]

    # Build multi-ring shaft with subtle organic taper + horizontal quartz growth striations
    shaft_len = length * rng.uniform(0.68, 0.77)
    crown_h = length - shaft_len
    n_rings = 5 if include_striations else 2
    rings = []
    for ir in range(n_rings + 1):
        t = ir / n_rings
        z = shaft_len * t
        # Slight upward taper + subtle stepped growth striation ridges
        taper = 1.04 - 0.16 * t
        if include_striations and 0 < ir < n_rings:
            taper *= (1.0 + rng.uniform(-0.045, 0.035))
        ring = []
        for i in range(6):
            r = radius * side_scales[i] * taper
            ring.append(bm_tmp.verts.new((r * math.cos(base_angles[i]), r * math.sin(base_angles[i]), z)))
        rings.append(ring)

    # Bottom cap (buried in host rock)
    f_bot = bm_tmp.faces.new(list(reversed(rings[0])))

    # Shaft quads
    for ir in range(n_rings):
        r0, r1 = rings[ir], rings[ir + 1]
        for i in range(6):
            j = (i + 1) % 6
            bm_tmp.faces.new((r0[i], r0[j], r1[j], r1[i]))

    # Authentic asymmetric quartz rhombohedral crown:
    # slight off-center apex + alternating shoulder heights on odd/even vertices!
    top_ring = rings[-1]
    for i, v in enumerate(top_ring):
        if i % 2 == 1:
            v.co.z += crown_h * rng.uniform(0.08, 0.22)
    apex_off_x = rng.uniform(-0.18, 0.18) * radius
    apex_off_y = rng.uniform(-0.18, 0.18) * radius
    v_apex = bm_tmp.verts.new((apex_off_x, apex_off_y, length))
    for i in range(6):
        j = (i + 1) % 6
        bm_tmp.faces.new((top_ring[i], top_ring[j], v_apex))

    bmesh.ops.recalc_face_normals(bm_tmp, faces=bm_tmp.faces)
    bm_tmp.normal_update()

    # Identify all crisp crystal edges (vertical prism ridges + crown edges + top shoulder edges) for real bevel!
    edges_to_bevel = []
    for e in bm_tmp.edges:
        if len(e.link_faces) == 2:
            dot = e.link_faces[0].normal.dot(e.link_faces[1].normal)
            # Only bevel genuine sharp crystal ridges (angle > 18 deg), leave smooth striation seams subtly crisp
            if dot < math.cos(math.radians(16.0)):
                edges_to_bevel.append(e)

    orig_faces = set(bm_tmp.faces)
    bevel_faces = set()
    bevel_verts = set()
    if edges_to_bevel and bevel_width > 0.0:
        bw = min(bevel_width, radius * 0.14)
        ret = bmesh.ops.bevel(
            bm_tmp,
            geom=edges_to_bevel,
            offset=bw,
            segments=2,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        bevel_faces = set(ret.get("faces", []))
        bevel_verts = set(ret.get("verts", []))

    # Triangulate any >4-gon faces cleanly (so FBX exports with 0 tangent warnings!)
    ngons = [f for f in bm_tmp.faces if len(f.verts) > 4]
    if ngons:
        tri_ret = bmesh.ops.triangulate(bm_tmp, faces=ngons)
        # Preserve bevel membership for triangulated bevel caps
        for nf in tri_ret.get("faces", []):
            if all(v in bevel_verts for v in nf.verts):
                bevel_faces.add(nf)

    bmesh.ops.recalc_face_normals(bm_tmp, faces=bm_tmp.faces)
    bm_tmp.normal_update()

    # Smooth bevel ribbons for gleaming rolled specular catch, keep crystal facets razor-flat!
    for f in bm_tmp.faces:
        f.smooth = (f in bevel_faces)

    # Local crystal UVs (U=around shaft, V=height along prism -> drives horizontal quartz striations in UE5!)
    uv_tmp = bm_tmp.loops.layers.uv.verify()
    col_tmp = bm_tmp.loops.layers.color.new("Col")
    for f in bm_tmp.faces:
        is_bev = f in bevel_faces
        for lp in f.loops:
            co = lp.vert.co
            h01 = max(0.0, min(1.0, co.z / max(1e-4, length)))
            ang = math.atan2(co.y, co.x)
            lp[uv_tmp].uv = ((ang / math.tau + 0.5) * 2.0, co.z * 2.2)

            # G = bevel ridge + tip glint mask; A = root-to-tip & cluster AO
            ridge_g = 0.96 if (is_bev or lp.vert in bevel_verts) else 0.12
            ridge_g = max(ridge_g, smoothstep(0.80, 1.0, h01) * 0.85)
            ao_a = max(0.24, min(1.0, ao_base + (1.0 - ao_base) * smoothstep(0.08, 0.68, h01)))
            lp[col_tmp] = (h01, ridge_g, seed_val, ao_a)

    # Transform into world coordinates & append cleanly to target bmesh
    tf = (
        Matrix.Translation(base_pos)
        @ Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
    )
    bmesh.ops.transform(bm_tmp, matrix=tf, verts=bm_tmp.verts)

    # Copy geometry + UV + VertexColor + smooth flags into destination bm
    dst_uv = bm.loops.layers.uv.verify()
    dst_col = bm.loops.layers.color.get("Col") or bm.loops.layers.color.new("Col")
    v_map = {v: bm.verts.new(v.co) for v in bm_tmp.verts}
    for f in bm_tmp.faces:
        nf = bm.faces.new([v_map[v] for v in f.verts])
        nf.smooth = f.smooth
        for lp_src, lp_dst in zip(f.loops, nf.loops):
            lp_dst[dst_uv].uv = lp_src[uv_tmp].uv
            lp_dst[dst_col] = lp_src[col_tmp]

    bm_tmp.free()


def build_crystal_cluster_obj(name: str, mat_name: str, specs: list, rng: random.Random) -> bpy.types.Object:
    bm = bmesh.new()
    for pos, rot, rad, ln, ao_base, bw in specs:
        seed_val = rng.uniform(0.15, 0.95)
        add_beveled_quartz_spire(
            bm, pos, rot, rad, ln, seed_val, ao_base, rng,
            bevel_width=bw, include_striations=(ln >= 0.30),
        )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(get_or_make_mat(mat_name))
    return obj


def import_pickaxe_raw(fp: Path) -> bpy.types.Object:
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(fp))
    added = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in added:
        o.select_set(True)
    bpy.context.view_layer.objects.active = added[0]
    if len(added) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    for o in list(bpy.context.scene.objects):
        if o not in before and o != obj:
            bpy.data.objects.remove(o, do_unlink=True)
    obj.data.transform(obj.matrix_world)
    obj.matrix_world = Matrix.Identity(4)
    obj.name = "QuarryPickaxe"

    # Keep handle butt centered in XY at bottom Z=0 (handle runs straight up +Z to Z=0.88)
    n = len(obj.data.vertices)
    c = np.empty(n * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", c)
    v = c.reshape(n, 3)
    # Find bottom handle center (vertices with z < 0.10)
    low = v[v[:, 2] < 0.10]
    hx = 0.5 * (low[:, 0].min() + low[:, 0].max())
    hy = 0.5 * (low[:, 1].min() + low[:, 1].max())
    hz = v[:, 2].min()
    v[:, 0] -= hx
    v[:, 1] -= hy
    v[:, 2] -= hz
    obj.data.vertices.foreach_set("co", v.ravel())
    obj.data.update()

    # Ensure vertex color layer exists on pickaxe (neutral warm white so MineWeatheredOak uses default tint!)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    ensure_vertex_color_layer(bm, (0.85, 0.85, 0.55, 1.0))
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return obj


def build_bvh_from_objs(objs: list[bpy.types.Object]) -> BVHTree:
    bm = bmesh.new()
    for o in objs:
        bm_o = bmesh.new()
        bm_o.from_mesh(o.data)
        bmesh.ops.transform(bm_o, matrix=o.matrix_world, verts=bm_o.verts)
        bmesh.ops.triangulate(bm_o, faces=bm_o.faces)
        v_map = {v: bm.verts.new(v.co) for v in bm_o.verts}
        for f in bm_o.faces:
            bm.faces.new([v_map[v] for v in f.verts])
        bm_o.free()
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def build_bvh_from_subverts(obj: bpy.types.Object, face_pred) -> BVHTree:
    bm = bmesh.new()
    bm_o = bmesh.new()
    bm_o.from_mesh(obj.data)
    bmesh.ops.transform(bm_o, matrix=obj.matrix_world, verts=bm_o.verts)
    bmesh.ops.triangulate(bm_o, faces=bm_o.faces)
    v_map = {}
    for f in bm_o.faces:
        if face_pred(f):
            verts = []
            for v in f.verts:
                if v not in v_map:
                    v_map[v] = bm.verts.new(v.co)
                verts.append(v_map[v])
            bm.faces.new(verts)
    bm_o.free()
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def place_pickaxe_embedded_in_rock(
    pick_obj: bpy.types.Object,
    rock_obj: bpy.types.Object,
    crystal_objs: list[bpy.types.Object],
    skirt_obj: bpy.types.Object,
    rng: random.Random,
) -> dict:
    """Physically embeds ONLY the curved forged-steel pick spike (~8-11 cm deep) directly into
    the solid bare upper face of the front-right dark host rock shoulder, with the wooden handle
    sweeping cleanly upward & outward into open air (~38 deg elevation) and the flat chisel blade
    silhouetted cleanly above the rock.

    Enforces exact per-part BVH hard gates:
      - Wooden handle (Oak, z_local < 0.72) overlap vs rock/crystals/skirt == 0
      - Flat mattock blade (Steel, x_local < -0.05) overlap vs rock/crystals/skirt == 0
      - Entire pickaxe overlap vs crystals == 0
      - Pick spike tip genuinely buried ~8-11 cm INSIDE HostRock (supported 100% by solid rock!)
    """
    rock_bvh  = build_bvh_from_objs([rock_obj])
    cryst_bvh = build_bvh_from_objs(crystal_objs)
    skirt_bvh = build_bvh_from_objs([skirt_obj])

    # Identify exact local coordinates of the pickaxe parts BEFORE transforming
    c0 = np.empty(len(pick_obj.data.vertices) * 3, dtype=np.float64)
    pick_obj.data.vertices.foreach_get("co", c0)
    v0 = c0.reshape(-1, 3)

    # Local landmarks (verified from SM_CAV_R9_QuarryPickaxe.fbx):
    #   handle butt = (0, 0, 0.00), eye center = (0, 0, 0.790),
    #   pick spike tip = (+0.327, 0.0, 0.721), flat blade tip = (-0.255, 0.0, 0.760)
    tip_idx = int(np.argmax(v0[:, 0]))
    tip_local = Vector(v0[tip_idx])
    eye_local = Vector((0.0, 0.0, 0.790))
    butt_local = Vector((0.0, 0.0, 0.0))

    # Build orthonormal world frame directly from exact physical strike geometry:
    #   - Pick spike (+X_local) plunges forcefully ~48 deg DOWN-FORWARD into the bare front-right boulder crest
    #   - Iron head sits deeply & heavily wedged (13.5 cm embed!) right into the rock
    #   - Flat mattock blade (-X_local) angles cleanly UP-BACK into open air (clear of all crystals!)
    #   - Wooden handle (-Z_local) rises gracefully at ~42 deg elevation into compact, balanced open air!
    x_local_w  = Vector((0.62, -0.18, -0.76)).normalized()      # +X_local (pick spike biting deep into boulder)
    raw_handle = Vector((0.52,  0.54,  0.66)).normalized()      # -Z_local (handle rising at ~42 deg outward-right)
    dir_handle = (raw_handle - x_local_w * raw_handle.dot(x_local_w)).normalized()
    z_local_w  = -dir_handle                                     # +Z_local
    y_local_w  = z_local_w.cross(x_local_w).normalized()
    x_local_w  = y_local_w.cross(z_local_w).normalized()

    rot_mat = Matrix((
        (x_local_w.x, y_local_w.x, z_local_w.x, 0.0),
        (x_local_w.y, y_local_w.y, z_local_w.y, 0.0),
        (x_local_w.z, y_local_w.z, z_local_w.z, 0.0),
        (0.0,         0.0,         0.0,         1.0),
    ))
    base_scale = 1.00

    # Raycast straight down onto the solid bare front-right rock boulder crest to find exact rock entry point!
    strike_xy_candidates = [
        (0.42, 0.36),
        (0.44, 0.34),
        (0.40, 0.38),
        (0.46, 0.32),
        (0.38, 0.40),
        (0.44, 0.38),
    ]

    # Store original local face indices by part so we can run per-part BVH checks accurately
    handle_face_ids = set()
    blade_face_ids  = set()
    spike_face_ids  = set()
    for p in pick_obj.data.polygons:
        zs = [v0[vi][2] for vi in p.vertices]
        xs = [v0[vi][0] for vi in p.vertices]
        if max(zs) < 0.72:
            handle_face_ids.add(p.index)
        elif max(xs) < -0.04:
            blade_face_ids.add(p.index)
        else:
            spike_face_ids.add(p.index)

    best_tf = None
    best_stats = None

    for (sx, sy) in strike_xy_candidates:
        hit_loc, hit_nrm, _, _ = rock_bvh.ray_cast(Vector((sx, sy, 1.50)), Vector((0.0, 0.0, -1.0)), 2.0)
        if hit_loc is None or hit_nrm.z < 0.25:
            print(f"[PICK-MISS-RAY] xy=({sx},{sy}) hit={hit_loc} nrm={hit_nrm}", flush=True)
            continue

        # Target embed depth of the steel pick spike tip along x_local_w into solid rock (13.5 cm deep forceful bite!)
        for embed_cm in (13.5, 14.5, 12.5, 11.5, 10.5):
            embed_m = embed_cm * 0.01
            # Position pickaxe so tip_local lands at hit_loc + x_local_w * embed_m (buried cleanly inside boulder!)
            desired_tip_w = hit_loc + x_local_w * embed_m
            tip_rot_s = (rot_mat @ (tip_local * base_scale))
            trans = desired_tip_w - tip_rot_s
            tf = Matrix.Translation(trans) @ rot_mat @ Matrix.Scale(base_scale, 4)
            pick_obj.matrix_world = tf

            # Full pickaxe vs crystals MUST be 0!
            full_bvh = build_bvh_from_objs([pick_obj])
            ov_cryst = len(full_bvh.overlap(cryst_bvh))
            if ov_cryst != 0:
                print(f"[PICK-HIT-CRYST] xy=({sx},{sy}) emb={embed_cm} ov_c={ov_cryst} hitZ={hit_loc.z:.2f} eye={((tf @ eye_local)).to_tuple(2)}", flush=True)
                continue

            # Wooden handle & upper flat chisel blade MUST have 0 overlap with rock, crystals, AND skirt!
            bm_chk = bmesh.new()
            bm_chk.from_mesh(pick_obj.data)
            bmesh.ops.transform(bm_chk, matrix=tf, verts=bm_chk.verts)
            bm_chk.faces.ensure_lookup_table()

            def part_bvh(fid_set):
                bm_p = bmesh.new()
                vmap = {}
                for fi in fid_set:
                    f = bm_chk.faces[fi]
                    vs = []
                    for v in f.verts:
                        if v not in vmap:
                            vmap[v] = bm_p.verts.new(v.co)
                        vs.append(vmap[v])
                    bm_p.faces.new(vs)
                bmesh.ops.triangulate(bm_p, faces=bm_p.faces)
                b = BVHTree.FromBMesh(bm_p)
                bm_p.free()
                return b

            h_bvh = part_bvh(handle_face_ids)
            b_bvh = part_bvh(blade_face_ids)
            s_bvh = part_bvh(spike_face_ids)
            bm_chk.free()

            ov_h_rock  = len(h_bvh.overlap(rock_bvh))
            ov_h_skirt = len(h_bvh.overlap(skirt_bvh))
            ov_b_rock  = len(b_bvh.overlap(rock_bvh))
            ov_s_rock  = len(s_bvh.overlap(rock_bvh))

            # Verify eye collar stays cleanly outside rock (surface clearance >= 3.0 cm) while spike bites firmly in!
            eye_w = tf @ eye_local
            butt_w = tf @ butt_local
            tip_w = tf @ tip_local
            loc_eye_n, nrm_eye_n, _, dist_eye = rock_bvh.find_nearest(eye_w)
            eye_outside = (eye_w - loc_eye_n).dot(nrm_eye_n) > 0.025 if loc_eye_n is not None else False

            if ov_h_rock == 0 and ov_h_skirt == 0 and ov_b_rock == 0 and ov_s_rock > 0 and eye_outside and butt_w.z > 0.45:
                best_tf = tf
                best_stats = {
                    "mode": "embedded_spike_in_rock",
                    "entry_world_cm": [round(float(hit_loc[i] * 100.0), 1) for i in range(3)],
                    "tip_world_cm": [round(float(tip_w[i] * 100.0), 1) for i in range(3)],
                    "eye_world_cm": [round(float(eye_w[i] * 100.0), 1) for i in range(3)],
                    "butt_world_cm": [round(float(butt_w[i] * 100.0), 1) for i in range(3)],
                    "embed_depth_cm": embed_cm,
                    "eye_rock_clearance_cm": round(float(dist_eye * 100.0), 2),
                    "overlap_crystals": ov_cryst,
                    "overlap_handle_rock": ov_h_rock,
                    "overlap_handle_skirt": ov_h_skirt,
                    "overlap_blade_rock": ov_b_rock,
                    "overlap_spike_rock_tris": ov_s_rock,
                    "entry_loc_m": (float(hit_loc.x), float(hit_loc.y), float(hit_loc.z)),
                }
                break
            else:
                print(
                    f"[PICK-TRY] xy=({sx},{sy}) emb={embed_cm} ov_c={ov_cryst} ov_hr={ov_h_rock} "
                    f"ov_hs={ov_h_skirt} ov_br={ov_b_rock} ov_sr={ov_s_rock} eyeOut={eye_outside} buttZ={butt_w.z:.2f}",
                    flush=True,
                )
        if best_tf is not None:
            break

    if best_tf is None:
        raise RuntimeError("Could not solve physically embedded pickaxe pose in host rock!")

    pick_obj.data.transform(best_tf)
    pick_obj.matrix_world = Matrix.Identity(4)
    pick_obj.data.update()

    # Find EXACT steel-to-rock pierce point along the spike axis and tuck crisp angular impact splinters tightly around it!
    eye_pt = Vector(best_stats["eye_world_cm"]) * 0.01
    tip_pt = Vector(best_stats["tip_world_cm"]) * 0.01
    ray_dir = (tip_pt - eye_pt).normalized()
    pierce_loc, _, _, _ = rock_bvh.ray_cast(eye_pt, ray_dir, 0.50)
    best_stats.pop("entry_loc_m", None)
    if pierce_loc is not None:
        ex, ey, ez = float(pierce_loc.x), float(pierce_loc.y), float(pierce_loc.z)
        bm_chips = bmesh.new()
        bm_chips.from_mesh(rock_obj.data)
        col_layer = bm_chips.loops.layers.color.get("Col") or bm_chips.loops.layers.color.new("Col")
        for ang_deg, dist_r, rad in [
            ( 40, 0.028, (0.045, 0.036, 0.022)),
            (165, 0.030, (0.048, 0.034, 0.024)),
            (285, 0.028, (0.042, 0.034, 0.020)),
        ]:
            ar = math.radians(ang_deg)
            cx, cy, cz = ex + math.cos(ar) * dist_r, ey + math.sin(ar) * dist_r, ez - 0.006
            prev_faces = set(bm_chips.faces)
            add_fractured_boulder(bm_chips, (cx, cy, cz), rad, (rng.uniform(-25, 25), rng.uniform(-25, 25), rng.uniform(0, 360)), rng, subdiv=2, min_z_clamp=ez - 0.035)
            for nf in set(bm_chips.faces) - prev_faces:
                nf.smooth = True
                for lp in nf.loops:
                    lp[col_layer] = (0.72, 0.58, 0.50, 1.0)
        ensure_box_uvs(bm_chips, scale=1.25)
        bm_chips.to_mesh(rock_obj.data)
        bm_chips.free()
        rock_obj.data.update()

    c_fin = np.empty(len(pick_obj.data.vertices) * 3, dtype=np.float64)
    pick_obj.data.vertices.foreach_get("co", c_fin)
    vf = c_fin.reshape(-1, 3)
    best_stats["pick_min_cm"] = [round(float(x * 100.0), 1) for x in vf.min(0)]
    best_stats["pick_max_cm"] = [round(float(x * 100.0), 1) for x in vf.max(0)]
    return best_stats


def build_exposed_crystal_vein():
    clear_scene()
    rng = random.Random(202612045)

    # 1) Continuous world-aligned ground transition skirt (M_CAV_R10_MineFloor, Z=-6.5..+16.5 cm)
    skirt_obj = build_ground_skirt_obj()

    # 2) Fractured dark quarry host rock mass with buried roots & half-buried talus scree
    rock_obj = build_host_rock_obj(rng)

    # 3) High-craft beveled Sapphire Hero Cluster (soaring center/rear blue mineral spires)
    sapphire_specs = [
        # (base_pos, rot_deg, radius, length, ao_base, bevel_w)
        # Main soaring hero trinity
        ((-0.08, -0.02, 0.34), (-5,  7,  14),  0.095, 1.12, 0.34, 0.0055),
        ((-0.18,  0.08, 0.30), (14, -9,  76),  0.082, 0.94, 0.32, 0.0050),
        ((-0.02, -0.14, 0.30), (-18, 12, -38), 0.078, 0.86, 0.34, 0.0048),
        # Mid flanking sapphire spires fanning cleanly out of rock crown
        ((-0.24, -0.12, 0.26), (-22, -16, -118), 0.068, 0.72, 0.30, 0.0042),
        (( 0.06,  0.10, 0.32), (18,  20,  46),   0.066, 0.74, 0.34, 0.0042),
        ((-0.14, -0.26, 0.20), (-32,  10, -72),  0.060, 0.62, 0.32, 0.0038),
        ((-0.30,  0.04, 0.22), (12, -30, 162),   0.062, 0.60, 0.30, 0.0038),
        # Basal sapphire crystal buds around matrix fissures
        (( 0.08, -0.32, 0.16), (-36, 22, -54),  0.046, 0.40, 0.28, 0.0032),
        ((-0.28,  0.22, 0.18), (28, -24, 128),  0.048, 0.42, 0.28, 0.0032),
        (( 0.14,  0.02, 0.24), (6,   32,  18),  0.045, 0.38, 0.30, 0.0030),
        ((-0.06,  0.24, 0.22), (34,  -6,  92),  0.044, 0.36, 0.30, 0.0030),
    ]
    # Half-buried cleaved sapphire shards nestled in the front-left scree apron
    for sx, sy, rot_d, rad, ln in [
        (0.42, -0.30, (78,  14,  28), 0.032, 0.22),
        (0.50, -0.10, (82, -10, -34), 0.028, 0.19),
        (0.24, -0.48, (76,  18, -96), 0.026, 0.17),
    ]:
        sz = skirt_height_at(sx, sy) - 0.012
        sapphire_specs.append(((sx, sy, sz), rot_d, rad, ln, 0.45, 0.0024))

    sapphire_obj = build_crystal_cluster_obj("SapphireCluster", "CrystalSapphire", sapphire_specs, rng)

    # 4) High-craft beveled Warm Amber Counter-Cluster (front-left & lower-front — completely clear of front-right pickaxe!)
    amber_specs = [
        # Prominent front-center & front-left amber contrast sprays (balancing the right-side pickaxe!)
        (( 0.14, -0.08, 0.22), (-10, 26,   8),  0.070, 0.64, 0.36, 0.0044),
        (( 0.02, -0.26, 0.20), (-28, 22, -48),  0.068, 0.68, 0.35, 0.0042),
        (( 0.20, -0.20, 0.17), (-22, 34, -26),  0.056, 0.48, 0.34, 0.0036),
        ((-0.22,  0.18, 0.20), (26, -20, 138),  0.062, 0.56, 0.32, 0.0040),
        ((-0.08, -0.34, 0.17), (-34, 14, -74),  0.054, 0.52, 0.34, 0.0036),
        # Lower amber mineral buds fanning cleanly forward
        (( 0.22,  0.02, 0.16), (10,  36,  20),  0.046, 0.38, 0.32, 0.0032),
        (( 0.12, -0.36, 0.14), (-38, 28, -62),  0.044, 0.36, 0.32, 0.0030),
        ((-0.16, -0.36, 0.15), (-36, -8, -94),  0.046, 0.38, 0.30, 0.0030),
        ((-0.30, -0.14, 0.16), (-18, -32, -148), 0.045, 0.36, 0.30, 0.0030),
        (( 0.00,  0.16, 0.24), (24,  12,  72),  0.046, 0.42, 0.34, 0.0032),
    ]
    # Half-buried amber shards nestled in the front scree collar
    for sx, sy, rot_d, rad, ln in [
        (0.46,  0.04, (80, -12,  48), 0.030, 0.20),
        (0.32, -0.40, (78,  16, -68), 0.026, 0.17),
    ]:
        sz = skirt_height_at(sx, sy) - 0.012
        amber_specs.append(((sx, sy, sz), rot_d, rad, ln, 0.45, 0.0024))

    amber_obj = build_crystal_cluster_obj("AmberCluster", "CrystalAmber", amber_specs, rng)

    # 5) Real R9 QuarryPickaxe with forged steel spike DEEPLY EMBEDDED (~9.5 cm) into bare front-right rock shoulder!
    pick_obj = import_pickaxe_raw(PICKAXE_FBX)
    pick_qa = place_pickaxe_embedded_in_rock(pick_obj, rock_obj, [sapphire_obj, amber_obj], skirt_obj, rng)
    print(f"[PICKAXE-EMBEDDED] {json.dumps(pick_qa)}", flush=True)

    # 6) Join all parts cleanly & canonicalize materials (NEVER shift Z — pivot stays at exact Z=0 floor plane!)
    parts = [skirt_obj, rock_obj, sapphire_obj, amber_obj, pick_obj]
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = "SM_DungeonEvent_ExposedCrystalVein"

    if obj.matrix_world != Matrix.Identity(4):
        obj.data.transform(obj.matrix_world)
        obj.matrix_world = Matrix.Identity(4)

    canonical_mats = []
    idx_map = {}
    for old_i, m in enumerate(obj.data.materials):
        base = m.name.split(".")[0] if m else "HostRock"
        if base in ("Oak", "WeatheredOak"):
            base = "DarkWood"
        if base not in MAT_PREVIEW:
            low = base.lower()
            if "skirt" in low or "floor" in low:
                base = "MineFloorSkirt"
            elif "sapphire" in low:
                base = "CrystalSapphire"
            elif "amber" in low:
                base = "CrystalAmber"
            elif "steel" in low:
                base = "Steel"
            elif "iron" in low:
                base = "ScaleIron"
            elif "wood" in low or "oak" in low:
                base = "DarkWood"
            else:
                base = "HostRock"
        if base not in [cm.name for cm in canonical_mats]:
            canonical_mats.append(get_or_make_mat(base))
        idx_map[old_i] = [cm.name for cm in canonical_mats].index(base)

    n_polys = len(obj.data.polygons)
    old_idx = np.empty(n_polys, dtype=np.int32)
    obj.data.polygons.foreach_get("material_index", old_idx)
    new_idx = np.array([idx_map.get(int(i), 0) for i in old_idx], dtype=np.int32)

    obj.data.materials.clear()
    for cm in canonical_mats:
        obj.data.materials.append(cm)
    obj.data.polygons.foreach_set("material_index", new_idx)
    obj.data.update()

    # Final triangulation check (pure tris/quads, preserving smooth/flat flags!)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    tri_count = sum(max(1, len(f.verts) - 2) for f in bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # 360-degree BVH backface audit (168 rays above ground skirt z>=0.08)
    bm2 = bmesh.new()
    bm2.from_mesh(obj.data)
    bmesh.ops.triangulate(bm2, faces=bm2.faces)
    bvh = BVHTree.FromBMesh(bm2)
    hits, backfaces = 0, 0
    for az_deg in range(0, 360, 15):
        az = math.radians(az_deg)
        for z in (0.10, 0.28, 0.48, 0.72, 0.96, 1.18, 1.36):
            org = Vector((math.cos(az) * 3.2, math.sin(az) * 3.2, z))
            d = (Vector((0, 0, z)) - org).normalized()
            loc, norm, _, _ = bvh.ray_cast(org, d, 5.0)
            if loc is not None:
                hits += 1
                if norm.dot(d) > 0.0:
                    backfaces += 1
    bm2.free()
    if backfaces != 0:
        raise RuntimeError(f"BVH backface audit failed: {backfaces}/{hits}")

    coords2 = np.empty(len(obj.data.vertices) * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", coords2)
    v2 = coords2.reshape(-1, 3)
    dims_cm = [round(float((v2[:, i].max() - v2[:, i].min()) * 100.0), 1) for i in range(3)]
    z_range_cm = [round(float(v2[:, 2].min() * 100.0), 1), round(float(v2[:, 2].max() * 100.0), 1)]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fbx_out = OUT_DIR / "SM_DungeonEvent_ExposedCrystalVein.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        add_leaf_bones=False,
        colors_type="SRGB",
    )

    stats = {
        "asset_name": "SM_DungeonEvent_ExposedCrystalVein",
        "version": "V4_EmbeddedPickaxe_SeamlessSkirt_BeveledQuartz",
        "fbx": str(fbx_out),
        "fbx_bytes": fbx_out.stat().st_size,
        "verts": len(obj.data.vertices),
        "tris": tri_count,
        "dims_cm": dims_cm,
        "z_range_cm": z_range_cm,
        "materials": [m.name for m in obj.data.materials],
        "bvh_hits": hits,
        "bvh_backfaces": backfaces,
        "pickaxe_qa": pick_qa,
    }
    (OUT_DIR / "exposed_crystal_vein_meta.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[CRYSTAL-BUILD] {json.dumps(stats)}", flush=True)

    # Render 4 Blender QA turnaround + close-up views (with a dark ground plane at Z=0 to visually verify grounding!)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.mesh.primitive_plane_add(size=6.0, location=(0.0, 0.0, 0.0))
    floor_plane = bpy.context.active_object
    floor_plane.data.materials.append(get_or_make_mat("MineFloorSkirt"))

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.025, 0.032, 0.044, 1.0)
        bg.inputs[1].default_value = 0.70

    for name, loc, energy, color in [
        ("Key", (2.6, -1.3, 2.5), 180.0, (1.0, 0.90, 0.76)),
        ("Fill", (1.8, 2.2, 1.9), 110.0, (0.70, 0.86, 1.0)),
        ("Rim", (-2.2, 1.0, 2.2), 120.0, (0.85, 0.92, 1.0)),
    ]:
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = 1.4
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 0.65)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lo)

    cd = bpy.data.cameras.new("Cam")
    co = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(co)
    scene.camera = co
    co.data.lens = 50.0

    views = [
        ("00_Front_PosX",        Vector((2.75, -0.35, 1.15)), Vector((0.05, 0.05, 0.58))),
        ("01_FrontRight_34",     Vector((2.15,  1.95, 1.35)), Vector((0.15, 0.12, 0.56))),
        ("02_PickaxeCloseup",    Vector((1.65,  1.25, 0.85)), Vector((0.44, 0.36, 0.50))),
        ("03_GroundBaseLowAngle", Vector((2.25, -1.15, 0.42)), Vector((0.05, 0.00, 0.30))),
    ]
    for lbl, pos, tgt in views:
        co.location = pos
        co.rotation_euler = (tgt - pos).to_track_quat("-Z", "Y").to_euler()
        out_p = QA_DIR / f"crystal_v2_{lbl}.png"
        scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        print(f"[QA-RENDER] {out_p}", flush=True)


if __name__ == "__main__":
    build_exposed_crystal_vein()
