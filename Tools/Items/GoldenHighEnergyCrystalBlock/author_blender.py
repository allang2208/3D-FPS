"""Blender 5.1 Headless Authoring (V2.2 Cubic Relic): Golden High-Energy Crystal Block (金色高能魔晶块, 2x2 item).

Design:
  - Heavy 22 x 22 x 22 cm precision-cut cubic golden-amber energy monolith (正方体形态), grounded at Z=0.
  - Deep saturated royal-amber crystalline core with multi-faceted terraced relief, diagonal carved energy
    conduit channels, crystalline cellular internal micro-facets (Voronoi F1 crystal planes), fine growth
    striations, and glowing molten-gold internal fault lines.
  - Sleek bevelled dark forged-iron corner armor caps (45-deg chamfered corners, zero buried clipping),
    recessed iron edge rails, mid-edge antique-bronze lock buckles, and raised octagonal bronze conduit
    bezels + 4 stabilizer claws sitting strictly proud of every face with zero mesh intersection.
  - True PBR BaseColor baking (Metallic temporarily zeroed during DIFFUSE bake so UE5 gets exact metallic
    albedo for wrought iron & antique bronze) + DirectX Normal + ORM + Emissive at 2048x2048.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/GoldenHighEnergyCrystalBlock/20261213-V2")
FBX_DIR = SRC_ROOT / "FBX"
TEX_DIR = SRC_ROOT / "Textures"
ICON_PATH = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/golden_high_energy_crystal_block.png")
QA_DIR = Path(r"F:/FPSGAMEData/ArtReviews/Items/GoldenHighEnergyCrystalBlock/20261213-V2")

for d in (SRC_ROOT, FBX_DIR, TEX_DIR, ICON_PATH.parent, QA_DIR):
    d.mkdir(parents=True, exist_ok=True)

CUBE_HALF = 0.103
CUBE_CENTER = Vector((0.0, 0.0, 0.110))

FACE_BASES = [
    (Vector((1, 0, 0)),  Vector((0, 1, 0)),  Vector((0, 0, 1)), False),
    (Vector((-1, 0, 0)), Vector((0, -1, 0)), Vector((0, 0, 1)), False),
    (Vector((0, 1, 0)),  Vector((-1, 0, 0)), Vector((0, 0, 1)), False),
    (Vector((0, -1, 0)), Vector((1, 0, 0)),  Vector((0, 0, 1)), False),
    (Vector((0, 0, 1)),  Vector((1, 0, 0)),  Vector((0, 1, 0)), True),
    (Vector((0, 0, -1)), Vector((1, 0, 0)),  Vector((0, -1, 0)), False),
]


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def configure_cycles(scene, samples: int = 96, transparent: bool = True):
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
                print(f"[CYCLES] GPU={backend} ({devs[0].name})", flush=True)
                break
        except Exception:
            continue
    else:
        scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 6
    scene.render.film_transparent = transparent
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = -0.14
    scene.view_settings.gamma = 1.0


def face_matrix(normal: Vector, u: Vector, v: Vector, offset: float = 0.0) -> Matrix:
    return Matrix((
        (u.x, v.x, normal.x, CUBE_CENTER.x + normal.x * offset),
        (u.y, v.y, normal.y, CUBE_CENTER.y + normal.y * offset),
        (u.z, v.z, normal.z, CUBE_CENTER.z + normal.z * offset),
        (0.0, 0.0, 0.0, 1.0),
    ))


def add_prism_ring(bm: bmesh.types.BMesh, mat: Matrix, sides: int, r_in: float, r_out: float,
                   z0: float, z1: float, angle_offset: float = 0.0, chamfer_top: float = 0.0):
    ring_i0, ring_i1, ring_o0, ring_o1 = [], [], [], []
    r_in_top = r_in + chamfer_top * 0.45
    r_out_top = r_out - chamfer_top
    for i in range(sides):
        a = angle_offset + i * (math.tau / sides)
        ca, sa = math.cos(a), math.sin(a)
        ring_i0.append(bm.verts.new(mat @ Vector((ca * r_in, sa * r_in, z0))))
        ring_i1.append(bm.verts.new(mat @ Vector((ca * r_in_top, sa * r_in_top, z1))))
        ring_o0.append(bm.verts.new(mat @ Vector((ca * r_out, sa * r_out, z0))))
        ring_o1.append(bm.verts.new(mat @ Vector((ca * r_out_top, sa * r_out_top, z1))))
    for i in range(sides):
        j = (i + 1) % sides
        bm.faces.new((ring_o0[i], ring_o0[j], ring_o1[j], ring_o1[i]))
        bm.faces.new((ring_i1[i], ring_i1[j], ring_i0[j], ring_i0[i]))
        bm.faces.new((ring_o1[i], ring_o1[j], ring_i1[j], ring_i1[i]))
        bm.faces.new((ring_i0[i], ring_i0[j], ring_o0[j], ring_o0[i]))


def add_box(bm: bmesh.types.BMesh, mat: Matrix, sx: float, sy: float, sz: float,
            center: Vector = Vector((0, 0, 0)), top_taper_x: float = 1.0, top_taper_y: float = 1.0):
    ret = bmesh.ops.create_cube(bm, size=1.0)
    for v in ret["verts"]:
        p = v.co
        tx = top_taper_x if p.z > 0 else 1.0
        ty = top_taper_y if p.z > 0 else 1.0
        local = Vector((p.x * sx * tx, p.y * sy * ty, p.z * sz)) + center
        v.co = mat @ local


def add_hex_bolt(bm: bmesh.types.BMesh, mat: Matrix, center: Vector, radius: float, height: float):
    sides = 6
    z0 = center.z
    z1 = center.z + height * 0.68
    z2 = center.z + height
    r_top = radius * 0.68
    ring0, ring1, ring2 = [], [], []
    for i in range(sides):
        a = i * (math.tau / sides) + math.pi / 6.0
        ca, sa = math.cos(a), math.sin(a)
        ring0.append(bm.verts.new(mat @ Vector((center.x + ca * radius, center.y + sa * radius, z0))))
        ring1.append(bm.verts.new(mat @ Vector((center.x + ca * radius, center.y + sa * radius, z1))))
        ring2.append(bm.verts.new(mat @ Vector((center.x + ca * r_top, center.y + sa * r_top, z2))))
    for i in range(sides):
        j = (i + 1) % sides
        bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
        bm.faces.new((ring1[i], ring1[j], ring2[j], ring2[i]))
    bm.faces.new(ring2)


def make_cubic_crystal_monolith(rng: random.Random) -> bpy.types.Object:
    """Precision-cut cubic golden-amber crystal monolith with recessed geometric facet panels & central gem prisms.

    Every face stays cleanly bounded within <= CUBE_HALF + 0.0020 m outside the central core so surrounding
    bronze conduit bezels and forged-iron stabilizer claws NEVER clip!
    """
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=CUBE_HALF * 2.0)

    # 1. Macro 45-deg gemstone chamfer on all 12 cube edges
    bmesh.ops.bevel(
        bm,
        geom=list(bm.edges),
        offset=0.0155,
        segments=1,
        profile=0.5,
        affect="EDGES",
        clamp_overlap=True,
    )

    # 2. Carve recessed geometric energy window on all 6 faces (net face depth stays INSIDE CUBE_HALF!)
    bm.faces.ensure_lookup_table()
    main_faces = [f for f in bm.faces if len(f.verts) == 4 and f.calc_area() > 0.018]
    assert len(main_faces) == 6, f"Expected 6 main cube faces, got {len(main_faces)}"
    # Step 1: bevel inward into a crisp dark-amber recessed trough (-0.0060 m)
    bmesh.ops.inset_individual(bm, faces=main_faces, thickness=0.014, depth=-0.0062, use_even_offset=True)
    # Step 2: narrow inner step terrace (+0.0022 m -> net -0.0040 m below outer face)
    bmesh.ops.inset_individual(bm, faces=list(main_faces), thickness=0.010, depth=0.0022, use_even_offset=True)
    # Step 3: central raised faceted plateau (+0.0038 m -> net -0.0002 m flush with CUBE_HALF!)
    bmesh.ops.inset_individual(bm, faces=list(main_faces), thickness=0.014, depth=0.0038, use_even_offset=True)

    # 3. Subdivide to create dense crystalline facets + subtle diagonal cleavage ridges (never exceeding CUBE_HALF + 0.0015!)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=2, use_grid_fill=True)
    seed = Vector((23.1, -11.4, 7.7))
    for v in bm.verts:
        p = v.co.copy()
        ax, ay, az = abs(p.x), abs(p.y), abs(p.z)
        max_c = max(ax, ay, az)
        # Keep bottom face steady and keep center-ring mounting zone strictly flush (r_in..r_out ~ 0.032..0.052)
        coords_sorted = sorted([ax, ay, az])
        in_plane_r = math.hypot(coords_sorted[0], coords_sorted[1])
        ring_guard = 0.25 if (0.028 < in_plane_r < 0.056) else 1.0
        bottom_damp = 0.20 if p.z < -CUBE_HALF + 0.012 else 1.0

        # Stepped faceted mineral cleavage relief (crisp terraced micro-facets catching light at varied angles!)
        n1 = noise.noise(p * 26.0 + seed)
        n_terraced = math.floor(n1 * 4.5) / 4.5
        n2 = noise.noise(p * 62.0 + seed * 1.7)
        disp = (0.0011 * n_terraced + 0.00045 * n2) * ring_guard * bottom_damp
        # Subtle carved diagonal energy flutes along the 45-degree face diagonals (in_plane_r > 0.052)
        if max_c > CUBE_HALF - 0.010 and in_plane_r > 0.052:
            diag_dist = abs(coords_sorted[0] - coords_sorted[1])
            if diag_dist < 0.0085:
                flute = (1.0 - diag_dist / 0.0085)
                disp -= flute * 0.0024 * bottom_damp
        if p.length > 1e-5:
            q = p + p.normalized() * disp
            # Strictly clamp outside face coordinate so crystal NEVER clips through bezel rings!
            cap = CUBE_HALF + 0.0008
            q.x = max(-cap, min(cap, q.x))
            q.y = max(-cap, min(cap, q.y))
            q.z = max(-cap, min(cap, q.z))
            v.co = q

    # 4. Crisp secondary micro-bevel on architectural ridges
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    sharp_edges = [e for e in bm.edges if e.calc_face_angle(0.0) > 0.45]
    if sharp_edges:
        bmesh.ops.bevel(
            bm,
            geom=sharp_edges,
            offset=0.0011,
            segments=1,
            profile=0.55,
            affect="EDGES",
            clamp_overlap=True,
        )

    for v in bm.verts:
        v.co += CUBE_CENTER

    # 5. Faceted multi-tier amber crystal prism jewels set cleanly inside each face's octagonal conduit bezel!
    for normal, u, v, is_top in FACE_BASES:
        fmat = face_matrix(normal, u, v, offset=CUBE_HALF + 0.0012)
        sides = 8
        r_base = 0.0365 if is_top else 0.0320
        r_mid = r_base * 0.72
        r_top = r_base * 0.30
        h_mid = 0.0088 if is_top else 0.0066
        h_top = 0.0145 if is_top else 0.0108
        ring_b, ring_m, ring_t = [], [], []
        for i in range(sides):
            ang = math.pi / 8.0 + i * (math.tau / sides)
            ca, sa = math.cos(ang), math.sin(ang)
            ring_b.append(bm.verts.new(fmat @ Vector((ca * r_base, sa * r_base, -0.005))))
            ring_m.append(bm.verts.new(fmat @ Vector((ca * r_mid, sa * r_mid, h_mid))))
            ring_t.append(bm.verts.new(fmat @ Vector((ca * r_top, sa * r_top, h_top))))
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((ring_b[i], ring_b[j], ring_m[j], ring_m[i]))
            bm.faces.new((ring_m[i], ring_m[j], ring_t[j], ring_t[i]))
        # Sharp pyramidal crown apex on top jewel, faceted table on side jewels
        if is_top:
            apex = bm.verts.new(fmat @ Vector((0.0, 0.0, h_top + 0.0045)))
            for i in range(sides):
                j = (i + 1) % sides
                bm.faces.new((ring_t[i], ring_t[j], apex))
        else:
            bm.faces.new(ring_t)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("CubicCrystalMonolith")
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [False] * len(me.polygons))
    ob = bpy.data.objects.new("CubicCrystalMonolith", me)
    bpy.context.collection.objects.link(ob)
    return ob


def make_forged_containment_cage() -> tuple[bpy.types.Object, bpy.types.Object]:
    """Sleek chamfered dark forged-iron corner armor + edge tension straps + antique-bronze conduit rings & bolts.

    Zero buried/clipping studs; every bezel sits strictly proud of the clamped crystal face (+0.0012 m clearance).
    """
    bm_iron = bmesh.new()
    bm_bronze = bmesh.new()

    h = CUBE_HALF  # 0.103 m

    # 1. Eight sleek chamfered forged-iron corner armor brackets (clean bevelled octa-truncated vertex caps!)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                # Create a clean corner block and bevel its outer vertex so it wraps smoothly with zero blocky overhang
                c_bm = bmesh.new()
                bmesh.ops.create_cube(c_bm, size=0.032)
                # Bevel outer exposed edges of the corner cap
                outer_v = max(c_bm.verts, key=lambda vv: vv.co.x * sx + vv.co.y * sy + vv.co.z * sz)
                bmesh.ops.bevel(c_bm, geom=[outer_v], offset=0.0115, segments=1, profile=0.5, affect="VERTICES", clamp_overlap=True)
                offset_vec = CUBE_CENTER + Vector((sx * (h - 0.0105), sy * (h - 0.0105), sz * (h - 0.0105)))
                for v in c_bm.verts:
                    v.co += offset_vec
                # Merge cleanly into bm_iron
                vmap = {v: bm_iron.verts.new(v.co) for v in c_bm.verts}
                for f in c_bm.faces:
                    bm_iron.faces.new([vmap[v] for v in f.verts])
                c_bm.free()

                # Three stepped iron flange wings hugging each adjacent face + 1 flush antique-bronze hex bolt per face
                mat_x = face_matrix(Vector((sx, 0, 0)), Vector((0, sy, 0)), Vector((0, 0, sz)), offset=h + 0.0022)
                mat_y = face_matrix(Vector((0, sy, 0)), Vector((sx, 0, 0)), Vector((0, 0, sz)), offset=h + 0.0022)
                mat_z = face_matrix(Vector((0, 0, sz)), Vector((sx, 0, 0)), Vector((0, sy, 0)), offset=h + 0.0022)
                for fmat in (mat_x, mat_y, mat_z):
                    add_box(bm_iron, fmat, 0.028, 0.012, 0.0068, center=Vector((h - 0.025, h - 0.014, 0.0)), top_taper_x=0.84, top_taper_y=0.78)
                    add_box(bm_iron, fmat, 0.012, 0.028, 0.0068, center=Vector((h - 0.014, h - 0.025, 0.0)), top_taper_x=0.78, top_taper_y=0.84)
                    # Clean exposed bronze hex bolt centered on the iron corner face!
                    add_hex_bolt(bm_bronze, fmat, Vector((h - 0.017, h - 0.017, 0.0038)), radius=0.0038, height=0.0036)

                # Exposed triangular antique-bronze corner plate seated flush ON the 45-deg truncated corner facet!
                c_dir = Vector((sx, sy, sz)).normalized()
                up_ref = Vector((0, 0, 1)) if abs(c_dir.z) < 0.9 else Vector((1, 0, 0))
                cu = up_ref.cross(c_dir).normalized()
                cv = c_dir.cross(cu).normalized()
                # Exact distance of truncated corner facet from CUBE_CENTER
                # Cube corner before bevel is at (h+0.0055)*sqrt(3) along c_dir; bevel cuts back by 0.0115/sqrt(3)
                facet_dist = (h + 0.0055) * math.sqrt(3.0) - 0.0115 * (1.0 / math.sqrt(3.0)) - 0.0030
                f_pos = CUBE_CENTER + c_dir * facet_dist
                diag_mat = Matrix((
                    (cu.x, cv.x, c_dir.x, f_pos.x),
                    (cu.y, cv.y, c_dir.y, f_pos.y),
                    (cu.z, cv.z, c_dir.z, f_pos.z),
                    (0.0, 0.0, 0.0, 1.0),
                ))
                add_hex_bolt(bm_bronze, diag_mat, Vector((0, 0, 0.0)), radius=0.0052, height=0.0036)

    # 2. Twelve slim bevelled forged-iron tension rails + mid-edge antique-bronze lock buckles
    rail_len = 0.148
    rail_w = 0.0145
    rail_t = 0.0080
    edge_offset = h - 0.0052
    for a in (-1, 1):
        for b in (-1, 1):
            for axis in range(3):
                if axis == 0:
                    n_dir = Vector((a, b, 0)).normalized()
                    run_dir = Vector((0, 0, 1))
                    pos = CUBE_CENTER + Vector((a * edge_offset, b * edge_offset, 0.0))
                elif axis == 1:
                    n_dir = Vector((0, a, b)).normalized()
                    run_dir = Vector((1, 0, 0))
                    pos = CUBE_CENTER + Vector((0.0, a * edge_offset, b * edge_offset))
                else:
                    n_dir = Vector((a, 0, b)).normalized()
                    run_dir = Vector((0, 1, 0))
                    pos = CUBE_CENTER + Vector((a * edge_offset, 0.0, b * edge_offset))
                tan_dir = n_dir.cross(run_dir).normalized()
                m_rail = Matrix((
                    (tan_dir.x, run_dir.x, n_dir.x, pos.x),
                    (tan_dir.y, run_dir.y, n_dir.y, pos.y),
                    (tan_dir.z, run_dir.z, n_dir.z, pos.z),
                    (0.0, 0.0, 0.0, 1.0),
                ))
                add_box(bm_iron, m_rail, rail_w, rail_len, rail_t, top_taper_x=0.76)
                # Mid-edge cast antique-bronze buckle clamp + bolt
                add_box(bm_bronze, m_rail, rail_w * 1.24, 0.022, rail_t * 1.42, top_taper_x=0.80, top_taper_y=0.86)
                add_hex_bolt(bm_bronze, m_rail, Vector((0, 0, rail_t * 0.70)), radius=0.0036, height=0.0034)

    # 3. Face-centered octagonal antique-bronze conduit bezel + outer dark-iron collar + 4 proud diagonal iron claws
    for normal, u, v, is_top in FACE_BASES:
        # Strictly proud of clamped crystal face (cap = h + 0.0008 -> mount base at h + 0.0014!)
        fmat = face_matrix(normal, u, v, offset=h + 0.0014)
        r_in = 0.0365 if is_top else 0.0315
        r_out = 0.0455 if is_top else 0.0400
        ring_h = 0.0078 if is_top else 0.0062
        add_prism_ring(bm_bronze, fmat, sides=8, r_in=r_in, r_out=r_out,
                       z0=-0.0040, z1=ring_h, angle_offset=math.pi / 8.0, chamfer_top=0.0018)
        # Outer dark-iron stepped retaining bezel
        add_prism_ring(bm_iron, fmat, sides=8, r_in=r_out - 0.0006, r_out=r_out + 0.0068,
                       z0=-0.0040, z1=ring_h * 0.72, angle_offset=math.pi / 8.0, chamfer_top=0.0015)
        # 4 crisp forged-iron stabilizer claws physically locked into the octagonal iron bezel collar
        for k in range(4):
            ang = k * (math.tau / 4.0) + math.pi / 4.0
            ca, sa = math.cos(ang), math.sin(ang)
            rmat = fmat @ Matrix.Rotation(ang, 4, "Z")
            add_box(bm_iron, rmat, 0.028, 0.0094, 0.0056,
                    center=Vector((r_out + 0.0125, 0.0, 0.0014)), top_taper_x=0.84, top_taper_y=0.72)
            # Crisp bronze hex rivets at the 4 diagonal vertices of the octagonal bronze ring
            add_hex_bolt(bm_bronze, fmat,
                         Vector((ca * (r_in + r_out) * 0.5, sa * (r_in + r_out) * 0.5, ring_h - 0.0003)),
                         radius=0.0028, height=0.0026)

    # Bevel only larger iron/bronze architectural edges (skip tiny <2.5mm hex bolt edges to keep UV islands clean & dense!)
    for bm_part, bevel_w in ((bm_iron, 0.0011), (bm_bronze, 0.0007)):
        bmesh.ops.recalc_face_normals(bm_part, faces=bm_part.faces)
        edges = [e for e in bm_part.edges if e.calc_face_angle(0.0) > 0.55 and e.calc_length() > 0.0035]
        if edges:
            bmesh.ops.bevel(bm_part, geom=edges, offset=bevel_w, segments=1,
                            profile=0.5, affect="EDGES", clamp_overlap=True)

    me_iron = bpy.data.meshes.new("ForgedIronFrame")
    bm_iron.to_mesh(me_iron)
    bm_iron.free()
    me_iron.polygons.foreach_set("use_smooth", [False] * len(me_iron.polygons))
    ob_iron = bpy.data.objects.new("ForgedIronFrame", me_iron)
    bpy.context.collection.objects.link(ob_iron)

    me_bronze = bpy.data.meshes.new("AntiqueBronzeConduits")
    bm_bronze.to_mesh(me_bronze)
    bm_bronze.free()
    me_bronze.polygons.foreach_set("use_smooth", [False] * len(me_bronze.polygons))
    ob_bronze = bpy.data.objects.new("AntiqueBronzeConduits", me_bronze)
    bpy.context.collection.objects.link(ob_bronze)
    return ob_iron, ob_bronze


def build_aaa_materials():
    """Author rich museum-grade PBR materials: deep royal golden-amber crystal + hammered dark iron + antique bronze."""
    # =========================================================================
    # 1. Imperial Golden-Amber Crystal (Deep Saturated Amber + Crystalline Micro-Facets + Molten Veins)
    # =========================================================================
    m_cry = bpy.data.materials.new("Mat_GoldenCrystalCube")
    m_cry.use_nodes = True
    nt = m_cry.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.036

    # Crisp edge facet highlights via Pointiness
    edge_ramp = nt.nodes.new("ShaderNodeValToRGB")
    edge_ramp.color_ramp.elements[0].position = 0.506
    edge_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    edge_ramp.color_ramp.elements[1].position = 0.585
    edge_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(geom.outputs["Pointiness"], edge_ramp.inputs["Fac"])

    sub_center = nt.nodes.new("ShaderNodeVectorMath")
    sub_center.operation = "SUBTRACT"
    sub_center.inputs[1].default_value = (CUBE_CENTER.x, CUBE_CENTER.y, CUBE_CENTER.z)
    nt.links.new(tc.outputs["Object"], sub_center.inputs[0])

    vec_len = nt.nodes.new("ShaderNodeVectorMath")
    vec_len.operation = "LENGTH"
    nt.links.new(sub_center.outputs["Vector"], vec_len.inputs[0])

    # Central energy heart proximity (highest at face centers & central jewel!)
    heart_mask = nt.nodes.new("ShaderNodeMapRange")
    heart_mask.clamp = True
    heart_mask.inputs["From Min"].default_value = 0.145
    heart_mask.inputs["From Max"].default_value = 0.102
    heart_mask.inputs["To Min"].default_value = 0.0
    heart_mask.inputs["To Max"].default_value = 1.0
    nt.links.new(vec_len.outputs["Value"], heart_mask.inputs["Value"])

    # Layer 1: Rich internal mineral density clouding
    n_cloud = nt.nodes.new("ShaderNodeTexNoise")
    n_cloud.noise_dimensions = "3D"
    n_cloud.inputs["Scale"].default_value = 20.0
    n_cloud.inputs["Detail"].default_value = 11.0
    n_cloud.inputs["Roughness"].default_value = 0.65
    n_cloud.inputs["Distortion"].default_value = 2.1
    nt.links.new(sub_center.outputs["Vector"], n_cloud.inputs["Vector"])

    # Layer 2: Crystalline internal cellular facets (Voronoi F1 -> creates authentic sparkling compressed-crystal planes!)
    v_cells = nt.nodes.new("ShaderNodeTexVoronoi")
    v_cells.feature = "F1"
    v_cells.inputs["Scale"].default_value = 34.0
    v_cells.inputs["Randomness"].default_value = 0.92
    nt.links.new(sub_center.outputs["Vector"], v_cells.inputs["Vector"])

    cell_luma = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(v_cells.outputs["Color"], cell_luma.inputs["Color"])

    # Layer 3: Natural mineral growth striations
    w_stri = nt.nodes.new("ShaderNodeTexWave")
    w_stri.wave_type = "BANDS"
    w_stri.bands_direction = "DIAGONAL"
    w_stri.wave_profile = "SAW"
    w_stri.inputs["Scale"].default_value = 32.0
    w_stri.inputs["Distortion"].default_value = 2.8
    w_stri.inputs["Detail"].default_value = 4.0
    nt.links.new(sub_center.outputs["Vector"], w_stri.inputs["Vector"])

    # Layer 4: Domain-warped delicate internal molten-gold fault veins
    n_warp = nt.nodes.new("ShaderNodeTexNoise")
    n_warp.noise_dimensions = "3D"
    n_warp.inputs["Scale"].default_value = 18.0
    n_warp.inputs["Detail"].default_value = 6.0
    n_warp.inputs["Roughness"].default_value = 0.60
    nt.links.new(sub_center.outputs["Vector"], n_warp.inputs["Vector"])

    warp_mix = nt.nodes.new("ShaderNodeMix")
    warp_mix.data_type = "VECTOR"
    warp_mix.inputs["Factor"].default_value = 0.052
    nt.links.new(sub_center.outputs["Vector"], warp_mix.inputs["A"])
    nt.links.new(n_warp.outputs["Color"], warp_mix.inputs["B"])

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 26.0
    nt.links.new(warp_mix.outputs["Result"], vor.inputs["Vector"])

    vein_ramp = nt.nodes.new("ShaderNodeValToRGB")
    vein_ramp.color_ramp.elements[0].position = 0.0
    vein_ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    e_v1 = vein_ramp.color_ramp.elements.new(0.010)
    e_v1.color = (0.35, 0.35, 0.35, 1.0)
    vein_ramp.color_ramp.elements[2].position = 0.024
    vein_ramp.color_ramp.elements[2].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(vor.outputs["Distance"], vein_ramp.inputs["Fac"])

    vein_mod = nt.nodes.new("ShaderNodeMath")
    vein_mod.operation = "MULTIPLY"
    nt.links.new(vein_ramp.outputs["Color"], vein_mod.inputs[0])
    nt.links.new(n_cloud.outputs["Fac"], vein_mod.inputs[1])

    # Layer 5: Micro-crystalline grain
    n_micro = nt.nodes.new("ShaderNodeTexNoise")
    n_micro.noise_dimensions = "3D"
    n_micro.inputs["Scale"].default_value = 180.0
    n_micro.inputs["Detail"].default_value = 8.0
    n_micro.inputs["Roughness"].default_value = 0.68
    nt.links.new(sub_center.outputs["Vector"], n_micro.inputs["Vector"])

    # Mix cloud swirl + cellular crystal grain + heart warmth + AO crevice depth
    m_cell = nt.nodes.new("ShaderNodeMix")
    m_cell.data_type = "FLOAT"
    m_cell.inputs["Factor"].default_value = 0.32
    nt.links.new(n_cloud.outputs["Fac"], m_cell.inputs["A"])
    nt.links.new(cell_luma.outputs["Val"], m_cell.inputs["B"])

    body_fac = nt.nodes.new("ShaderNodeMix")
    body_fac.data_type = "FLOAT"
    body_fac.inputs["Factor"].default_value = 0.28
    nt.links.new(m_cell.outputs["Result"], body_fac.inputs["A"])
    nt.links.new(heart_mask.outputs["Result"], body_fac.inputs["B"])

    ao_mul = nt.nodes.new("ShaderNodeMath")
    ao_mul.operation = "MULTIPLY"
    nt.links.new(body_fac.outputs["Result"], ao_mul.inputs[0])
    nt.links.new(ao.outputs["AO"], ao_mul.inputs[1])

    # Ultra-rich DEEP IMPERIAL AMBER -> HONEY GOLD (deep saturated jewel amber, ZERO pale apricot!)
    col_ramp = nt.nodes.new("ShaderNodeValToRGB")
    col_ramp.color_ramp.elements[0].position = 0.14
    col_ramp.color_ramp.elements[0].color = (0.032, 0.007, 0.0002, 1.0)  # deep burnt cognac crevice
    e_m1 = col_ramp.color_ramp.elements.new(0.46)
    e_m1.color = (0.175, 0.052, 0.0012, 1.0)                             # rich imperial amber
    e_m2 = col_ramp.color_ramp.elements.new(0.76)
    e_m2.color = (0.37, 0.140, 0.0036, 1.0)                              # deep liquid gold-amber
    col_ramp.color_ramp.elements[3].position = 0.96
    col_ramp.color_ramp.elements[3].color = (0.52, 0.225, 0.0085, 1.0)   # rich sunlit gold crystal
    nt.links.new(ao_mul.outputs["Value"], col_ramp.inputs["Fac"])

    edge_bc = nt.nodes.new("ShaderNodeMix")
    edge_bc.data_type = "RGBA"
    edge_bc.inputs["B"].default_value = (0.58, 0.265, 0.014, 1.0)
    nt.links.new(edge_ramp.outputs["Color"], edge_bc.inputs["Factor"])
    nt.links.new(col_ramp.outputs["Color"], edge_bc.inputs["A"])

    final_bc = nt.nodes.new("ShaderNodeMix")
    final_bc.data_type = "RGBA"
    final_bc.inputs["B"].default_value = (0.68, 0.33, 0.020, 1.0)
    nt.links.new(vein_mod.outputs["Value"], final_bc.inputs["Factor"])
    nt.links.new(edge_bc.outputs["Result"], final_bc.inputs["A"])
    nt.links.new(final_bc.outputs["Result"], bsdf.inputs["Base Color"])

    # Glassy crystalline roughness with per-facet cellular micro-variation (0.085..0.17) + frosted bevels + crevices
    r_cell = nt.nodes.new("ShaderNodeMix")
    r_cell.data_type = "FLOAT"
    r_cell.inputs["Factor"].default_value = 0.45
    nt.links.new(n_micro.outputs["Fac"], r_cell.inputs["A"])
    nt.links.new(cell_luma.outputs["Val"], r_cell.inputs["B"])

    r_base = nt.nodes.new("ShaderNodeMapRange")
    r_base.inputs["To Min"].default_value = 0.085
    r_base.inputs["To Max"].default_value = 0.175
    nt.links.new(r_cell.outputs["Result"], r_base.inputs["Value"])

    r_edge = nt.nodes.new("ShaderNodeMix")
    r_edge.data_type = "FLOAT"
    r_edge.inputs["B"].default_value = 0.26
    nt.links.new(edge_ramp.outputs["Color"], r_edge.inputs["Factor"])
    nt.links.new(r_base.outputs["Result"], r_edge.inputs["A"])

    inv_ao = nt.nodes.new("ShaderNodeMath")
    inv_ao.operation = "SUBTRACT"
    inv_ao.inputs[0].default_value = 1.0
    nt.links.new(ao.outputs["AO"], inv_ao.inputs[1])

    r_crev = nt.nodes.new("ShaderNodeMix")
    r_crev.data_type = "FLOAT"
    r_crev.inputs["B"].default_value = 0.44
    nt.links.new(inv_ao.outputs["Value"], r_crev.inputs["Factor"])
    nt.links.new(r_edge.outputs["Result"], r_crev.inputs["A"])
    nt.links.new(r_crev.outputs["Result"], bsdf.inputs["Roughness"])

    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["IOR"].default_value = 1.56
    bsdf.inputs["Coat Weight"].default_value = 0.74
    bsdf.inputs["Coat Roughness"].default_value = 0.12

    # Controlled deep molten-gold emissive: crisp glowing fault filaments + subtle warm inner core (never washes out central jewel!)
    heart_pow = nt.nodes.new("ShaderNodeMath")
    heart_pow.operation = "POWER"
    heart_pow.inputs[1].default_value = 3.5
    nt.links.new(heart_mask.outputs["Result"], heart_pow.inputs[0])

    heart_em = nt.nodes.new("ShaderNodeMix")
    heart_em.data_type = "RGBA"
    heart_em.inputs["A"].default_value = (0.005, 0.0012, 0.0001, 1.0)
    heart_em.inputs["B"].default_value = (0.068, 0.020, 0.0004, 1.0)
    nt.links.new(heart_pow.outputs["Value"], heart_em.inputs["Factor"])

    em_mix = nt.nodes.new("ShaderNodeMix")
    em_mix.data_type = "RGBA"
    em_mix.inputs["B"].default_value = (1.0, 0.34, 0.008, 1.0)          # vivid molten gold fault filaments
    nt.links.new(vein_mod.outputs["Value"], em_mix.inputs["Factor"])
    nt.links.new(heart_em.outputs["Result"], em_mix.inputs["A"])
    nt.links.new(em_mix.outputs["Result"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.05

    # Rich multi-layer crystalline normal detail: cellular crystal cleavage planes + growth striations + engraved veins
    b_cell = nt.nodes.new("ShaderNodeBump")
    b_cell.inputs["Strength"].default_value = 0.19
    b_cell.inputs["Distance"].default_value = 0.0016
    nt.links.new(cell_luma.outputs["Val"], b_cell.inputs["Height"])

    b_stri = nt.nodes.new("ShaderNodeBump")
    b_stri.inputs["Strength"].default_value = 0.09
    b_stri.inputs["Distance"].default_value = 0.0008
    nt.links.new(w_stri.outputs["Fac"], b_stri.inputs["Height"])
    nt.links.new(b_cell.outputs["Normal"], b_stri.inputs["Normal"])

    b_vein = nt.nodes.new("ShaderNodeBump")
    b_vein.invert = True  # Recessed hairline crystal fracture grooves!
    b_vein.inputs["Strength"].default_value = 0.22
    b_vein.inputs["Distance"].default_value = 0.0014
    nt.links.new(vein_mod.outputs["Value"], b_vein.inputs["Height"])
    nt.links.new(b_stri.outputs["Normal"], b_vein.inputs["Normal"])

    b_micro = nt.nodes.new("ShaderNodeBump")
    b_micro.inputs["Strength"].default_value = 0.055
    b_micro.inputs["Distance"].default_value = 0.0004
    nt.links.new(n_micro.outputs["Fac"], b_micro.inputs["Height"])
    nt.links.new(b_vein.outputs["Normal"], b_micro.inputs["Normal"])
    nt.links.new(b_micro.outputs["Normal"], bsdf.inputs["Normal"])

    # =========================================================================
    # 2. Hammered Blackened Forged Wrought Iron (Deep Dark Iron + Crisp Steel Chamfer Wear + Forge Dimples)
    # =========================================================================
    m_iron = bpy.data.materials.new("Mat_ForgedIron")
    m_iron.use_nodes = True
    nt = m_iron.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    ao_i = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_i.samples = 12
    ao_i.inputs["Distance"].default_value = 0.022

    ni = nt.nodes.new("ShaderNodeTexNoise")
    ni.inputs["Scale"].default_value = 68.0
    ni.inputs["Detail"].default_value = 11.0
    ni.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], ni.inputs["Vector"])

    vh = nt.nodes.new("ShaderNodeTexVoronoi")
    vh.feature = "SMOOTH_F1"
    vh.inputs["Scale"].default_value = 105.0
    vh.inputs["Smoothness"].default_value = 0.30
    nt.links.new(tc.outputs["Object"], vh.inputs["Vector"])

    wear_i = nt.nodes.new("ShaderNodeValToRGB")
    wear_i.color_ramp.elements[0].position = 0.514
    wear_i.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    wear_i.color_ramp.elements[1].position = 0.578
    wear_i.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(geom.outputs["Pointiness"], wear_i.inputs["Fac"])

    ci = nt.nodes.new("ShaderNodeValToRGB")
    ci.color_ramp.elements[0].position = 0.22
    ci.color_ramp.elements[0].color = (0.015, 0.016, 0.020, 1.0)  # deep oil-quenched blackened iron
    ci.color_ramp.elements[1].position = 0.84
    ci.color_ramp.elements[1].color = (0.055, 0.057, 0.062, 1.0)  # dark forged charcoal steel
    nt.links.new(ni.outputs["Fac"], ci.inputs["Fac"])

    ao_iron = nt.nodes.new("ShaderNodeMix")
    ao_iron.data_type = "RGBA"
    ao_iron.blend_type = "MULTIPLY"
    ao_iron.inputs["Factor"].default_value = 0.78
    nt.links.new(ci.outputs["Color"], ao_iron.inputs["A"])
    nt.links.new(ao_i.outputs["Color"], ao_iron.inputs["B"])

    edge_iron = nt.nodes.new("ShaderNodeMix")
    edge_iron.data_type = "RGBA"
    edge_iron.inputs["B"].default_value = (0.145, 0.148, 0.156, 1.0)
    nt.links.new(wear_i.outputs["Color"], edge_iron.inputs["Factor"])
    nt.links.new(ao_iron.outputs["Result"], edge_iron.inputs["A"])
    nt.links.new(edge_iron.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = 0.92
    ri_map = nt.nodes.new("ShaderNodeMapRange")
    ri_map.inputs["To Min"].default_value = 0.50
    ri_map.inputs["To Max"].default_value = 0.74
    nt.links.new(ni.outputs["Fac"], ri_map.inputs["Value"])

    ri_wear = nt.nodes.new("ShaderNodeMix")
    ri_wear.data_type = "FLOAT"
    ri_wear.inputs["B"].default_value = 0.30
    nt.links.new(wear_i.outputs["Color"], ri_wear.inputs["Factor"])
    nt.links.new(ri_map.outputs["Result"], ri_wear.inputs["A"])
    nt.links.new(ri_wear.outputs["Result"], bsdf.inputs["Roughness"])

    b_ham = nt.nodes.new("ShaderNodeBump")
    b_ham.inputs["Strength"].default_value = 0.28
    b_ham.inputs["Distance"].default_value = 0.0018
    nt.links.new(vh.outputs["Distance"], b_ham.inputs["Height"])

    b_grain = nt.nodes.new("ShaderNodeBump")
    b_grain.inputs["Strength"].default_value = 0.22
    b_grain.inputs["Distance"].default_value = 0.0010
    nt.links.new(ni.outputs["Fac"], b_grain.inputs["Height"])
    nt.links.new(b_ham.outputs["Normal"], b_grain.inputs["Normal"])
    nt.links.new(b_grain.outputs["Normal"], bsdf.inputs["Normal"])

    # =========================================================================
    # 3. Burnished Antique Bronze Conduit Rings & Hex Rivets
    # =========================================================================
    m_brz = bpy.data.materials.new("Mat_AntiqueBronze")
    m_brz.use_nodes = True
    nt = m_brz.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    ao_b = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_b.samples = 12
    ao_b.inputs["Distance"].default_value = 0.018

    nb = nt.nodes.new("ShaderNodeTexNoise")
    nb.inputs["Scale"].default_value = 60.0
    nb.inputs["Detail"].default_value = 8.0
    nb.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], nb.inputs["Vector"])

    wear_b = nt.nodes.new("ShaderNodeValToRGB")
    wear_b.color_ramp.elements[0].position = 0.512
    wear_b.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    wear_b.color_ramp.elements[1].position = 0.575
    wear_b.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(geom.outputs["Pointiness"], wear_b.inputs["Fac"])

    cb = nt.nodes.new("ShaderNodeValToRGB")
    cb.color_ramp.elements[0].position = 0.22
    cb.color_ramp.elements[0].color = (0.095, 0.050, 0.012, 1.0)  # deep oxidized dark bronze
    cb.color_ramp.elements[1].position = 0.80
    cb.color_ramp.elements[1].color = (0.25, 0.142, 0.036, 1.0)   # rich burnished bronze
    nt.links.new(nb.outputs["Fac"], cb.inputs["Fac"])

    ao_brz = nt.nodes.new("ShaderNodeMix")
    ao_brz.data_type = "RGBA"
    ao_brz.blend_type = "MULTIPLY"
    ao_brz.inputs["Factor"].default_value = 0.72
    nt.links.new(cb.outputs["Color"], ao_brz.inputs["A"])
    nt.links.new(ao_b.outputs["Color"], ao_brz.inputs["B"])

    edge_brz = nt.nodes.new("ShaderNodeMix")
    edge_brz.data_type = "RGBA"
    edge_brz.inputs["B"].default_value = (0.42, 0.265, 0.072, 1.0)
    nt.links.new(wear_b.outputs["Color"], edge_brz.inputs["Factor"])
    nt.links.new(ao_brz.outputs["Result"], edge_brz.inputs["A"])
    nt.links.new(edge_brz.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = 0.92
    rb_map = nt.nodes.new("ShaderNodeMapRange")
    rb_map.inputs["To Min"].default_value = 0.30
    rb_map.inputs["To Max"].default_value = 0.48
    nt.links.new(nb.outputs["Fac"], rb_map.inputs["Value"])

    rb_wear = nt.nodes.new("ShaderNodeMix")
    rb_wear.data_type = "FLOAT"
    rb_wear.inputs["B"].default_value = 0.22
    nt.links.new(wear_b.outputs["Color"], rb_wear.inputs["Factor"])
    nt.links.new(rb_map.outputs["Result"], rb_wear.inputs["A"])
    nt.links.new(rb_wear.outputs["Result"], bsdf.inputs["Roughness"])

    bb = nt.nodes.new("ShaderNodeBump")
    bb.inputs["Strength"].default_value = 0.18
    bb.inputs["Distance"].default_value = 0.0012
    nt.links.new(nb.outputs["Fac"], bb.inputs["Height"])
    nt.links.new(bb.outputs["Normal"], bsdf.inputs["Normal"])

    return m_cry, m_iron, m_brz


def assemble_cubic_crystal_block() -> bpy.types.Object:
    rng = random.Random(202612132)
    m_cry, m_iron, m_brz = build_aaa_materials()

    crystal = make_cubic_crystal_monolith(rng)
    crystal.data.materials.append(m_cry)

    iron, bronze = make_forged_containment_cage()
    iron.data.materials.append(m_iron)
    bronze.data.materials.append(m_brz)

    parts = [crystal, iron, bronze]
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = "SM_GoldenEnergyCrystalBlock_Master"

    bbox = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    min_x, max_x = min(p.x for p in bbox), max(p.x for p in bbox)
    min_y, max_y = min(p.y for p in bbox), max(p.y for p in bbox)
    min_z, max_z = min(p.z for p in bbox), max(p.z for p in bbox)
    cur_span = max(max_x - min_x, max_y - min_y, max_z - min_z)
    scale_fix = 0.220 / cur_span if cur_span > 1e-5 else 1.0
    cx, cy = (min_x + max_x) * 0.5, (min_y + max_y) * 0.5
    for v in ob.data.vertices:
        v.co = Vector(((v.co.x - cx) * scale_fix, (v.co.y - cy) * scale_fix, (v.co.z - min_z) * scale_fix))
    ob.data.update()

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    # Tight 0.002 margin + 66 deg angle keeps crystal faces huge (~4x texel density in UE5!) while preserving crisp bake seams
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.002, area_weight=1.0, correct_aspect=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def bake_pbr_textures(ob: bpy.types.Object, res: int = 2048):
    """Bake 2K BC (true metallic+dielectric albedo!), DirectX Normal, ORM, and Emissive."""
    scene = bpy.context.scene
    configure_cycles(scene, samples=32, transparent=False)
    scene.cycles.use_denoising = False
    scene.render.bake.margin = 16
    scene.render.bake.use_clear = True

    def make_img(name: str, is_data: bool = False):
        img = bpy.data.images.new(name, width=res, height=res, alpha=False, float_buffer=False)
        img.colorspace_settings.name = "Non-Color" if is_data else "sRGB"
        return img

    def set_bake_target_all_mats(img):
        for mat in ob.data.materials:
            nt = mat.node_tree
            node = nt.nodes.get("__BAKE_TARGET__")
            if node is None:
                node = nt.nodes.new("ShaderNodeTexImage")
                node.name = "__BAKE_TARGET__"
            node.image = img
            for n in nt.nodes:
                n.select = False
            node.select = True
            nt.nodes.active = node

    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob

    # 1. True BaseColor: temporarily set Metallic=0 on all materials so Cycles DIFFUSE bake
    #    captures exact metallic BaseColor (instead of multiplying by 1-Metallic = 0.08)!
    saved_metal = []
    for mat in ob.data.materials:
        bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        saved_metal.append((bsdf, float(bsdf.inputs["Metallic"].default_value)))
        bsdf.inputs["Metallic"].default_value = 0.0

    img_bc = make_img("Bake_BC", is_data=False)
    set_bake_target_all_mats(img_bc)
    scene.render.bake.use_pass_direct = False
    scene.render.bake.use_pass_indirect = False
    scene.render.bake.use_pass_color = True
    bpy.ops.object.bake(type="DIFFUSE")

    for bsdf, mval in saved_metal:
        bsdf.inputs["Metallic"].default_value = mval

    # 2. Normal (Tangent Space OpenGL -> flip G for UE5 DirectX)
    img_n = make_img("Bake_N", is_data=True)
    set_bake_target_all_mats(img_n)
    bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT")

    # 3. Roughness
    img_r = make_img("Bake_R", is_data=True)
    set_bake_target_all_mats(img_r)
    bpy.ops.object.bake(type="ROUGHNESS")

    # 4. AO
    img_ao = make_img("Bake_AO", is_data=True)
    set_bake_target_all_mats(img_ao)
    bpy.ops.object.bake(type="AO")

    # 5. Emissive
    img_em = make_img("Bake_EM", is_data=False)
    set_bake_target_all_mats(img_em)
    bpy.ops.object.bake(type="EMIT")

    # 6. Metallic via temporary EMIT reroute
    saved_emit = []
    for mat in ob.data.materials:
        nt = mat.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        mval = float(bsdf.inputs["Metallic"].default_value)
        em_in = bsdf.inputs["Emission Color"]
        em_str = bsdf.inputs["Emission Strength"]
        old_links = [(l.from_socket, l.to_socket) for l in list(em_in.links)]
        old_col = tuple(em_in.default_value)
        old_s = float(em_str.default_value)
        for l in list(em_in.links):
            nt.links.remove(l)
        em_in.default_value = (mval, mval, mval, 1.0)
        em_str.default_value = 1.0
        saved_emit.append((nt, bsdf, old_links, old_col, old_s))
    img_m = make_img("Bake_M", is_data=True)
    set_bake_target_all_mats(img_m)
    bpy.ops.object.bake(type="EMIT")
    for nt, bsdf, old_links, old_col, old_s in saved_emit:
        bsdf.inputs["Emission Color"].default_value = old_col
        bsdf.inputs["Emission Strength"].default_value = old_s
        for fs, ts in old_links:
            nt.links.new(fs, ts)

    for mat in ob.data.materials:
        n = mat.node_tree.nodes.get("__BAKE_TARGET__")
        if n:
            mat.node_tree.nodes.remove(n)

    def to_arr(img):
        arr = np.empty(res * res * 4, dtype=np.float32)
        img.pixels.foreach_get(arr)
        return arr.reshape((res, res, 4))

    bc = to_arr(img_bc)
    nrm = to_arr(img_n)
    rgh = to_arr(img_r)
    ao = to_arr(img_ao)
    met = to_arr(img_m)
    em = to_arr(img_em)

    nrm[..., 1] = 1.0 - nrm[..., 1]

    orm = np.ones((res, res, 4), dtype=np.float32)
    orm[..., 0] = np.clip(ao[..., 0], 0.22, 1.0)
    orm[..., 1] = np.clip(rgh[..., 0], 0.09, 0.88)
    orm[..., 2] = np.clip(met[..., 0], 0.0, 1.0)

    def save_arr(arr, path: Path, is_data: bool = False):
        im = bpy.data.images.new(path.stem, width=res, height=res, alpha=False, float_buffer=False)
        im.colorspace_settings.name = "Non-Color" if is_data else "sRGB"
        im.pixels.foreach_set(np.clip(arr, 0.0, 1.0).ravel())
        im.filepath_raw = str(path)
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)

    save_arr(bc, TEX_DIR / "T_GoldenEnergyCrystalBlock_BC.png", is_data=False)
    save_arr(nrm, TEX_DIR / "T_GoldenEnergyCrystalBlock_N.png", is_data=True)
    save_arr(orm, TEX_DIR / "T_GoldenEnergyCrystalBlock_ORM.png", is_data=True)
    save_arr(em, TEX_DIR / "T_GoldenEnergyCrystalBlock_Emissive.png", is_data=False)

    rgb = np.clip(bc[..., :3], 0.0, 1.0)
    lin = np.power(rgb, 2.2)
    luma = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    mask = luma > 0.002
    stats = {
        "lin_luma_p50": float(np.percentile(luma[mask], 50)) if np.any(mask) else 0.0,
        "lin_luma_p95": float(np.percentile(luma[mask], 95)) if np.any(mask) else 0.0,
        "srgb_v_p98": float(np.percentile(np.max(rgb[mask], axis=-1), 98)) if np.any(mask) else 0.0,
        "roughness_p05": float(np.percentile(orm[..., 1][mask], 5)) if np.any(mask) else 0.0,
        "roughness_p95": float(np.percentile(orm[..., 1][mask], 95)) if np.any(mask) else 0.0,
    }
    stats["roughness_span"] = stats["roughness_p95"] - stats["roughness_p05"]
    print(f"[BAKE-STATS] {json.dumps(stats, indent=2)}", flush=True)
    return stats


def export_lods(master_ob: bpy.types.Object) -> dict:
    """Export LOD0/LOD1/LOD2 FBXs (exact 22.0 cm in UE5 via UnitScaleFactor=100, zero n-gon warnings)."""
    lods = {}
    targets = [("LOD0", 1.00), ("LOD1", 0.45), ("LOD2", 0.20)]
    uni_mat = bpy.data.materials.new("M_GoldenEnergyCrystalBlock")

    for tag, ratio in targets:
        dup = master_ob.copy()
        dup.data = master_ob.data.copy()
        dup.name = f"SM_GoldenEnergyCrystalBlock_{tag}"
        bpy.context.collection.objects.link(dup)

        dup.data.materials.clear()
        dup.data.materials.append(uni_mat)
        for p in dup.data.polygons:
            p.material_index = 0

        if ratio < 0.999:
            dec = dup.modifiers.new("DecimateLOD", "DECIMATE")
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            bpy.context.view_layer.objects.active = dup
            bpy.ops.object.modifier_apply(modifier=dec.name)

        tri = dup.modifiers.new("TriangulateClean", "TRIANGULATE")
        tri.quad_method = "BEAUTY"
        tri.ngon_method = "CLIP"
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.modifier_apply(modifier=tri.name)

        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        fbx_path = FBX_DIR / f"SM_GoldenEnergyCrystalBlock_{tag}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_path),
            use_selection=True,
            global_scale=1.0,
            apply_unit_scale=False,
            apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_tspace=True,
            add_leaf_bones=False,
        )
        dup.data.calc_loop_triangles()
        tris = len(dup.data.loop_triangles)
        lods[tag] = {"fbx": str(fbx_path), "tris": tris}
        print(f"[EXPORT] {tag}: tris={tris} -> {fbx_path}", flush=True)
        bpy.data.objects.remove(dup, do_unlink=True)
    return lods


def setup_studio_lights_and_render(ob: bpy.types.Object):
    """Render official 512x512 RGBA icon + multi-angle QA sheet with calibrated dark-atelier lighting."""
    scene = bpy.context.scene

    # Calibrated dark atelier reflection dome (rich golden-amber contrast, zero blown-out white top face!)
    world = bpy.data.worlds.new("StudioAtelierWorld")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    w_out = wnt.nodes.new("ShaderNodeOutputWorld")
    lp = wnt.nodes.new("ShaderNodeLightPath")

    bg_cam = wnt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (0.024, 0.026, 0.030, 1.0)
    bg_cam.inputs["Strength"].default_value = 1.0

    wtc = wnt.nodes.new("ShaderNodeTexCoord")
    wsep = wnt.nodes.new("ShaderNodeSeparateXYZ")
    wnt.links.new(wtc.outputs["Generated"], wsep.inputs["Vector"])

    wramp = wnt.nodes.new("ShaderNodeValToRGB")
    wramp.color_ramp.elements[0].position = 0.0
    wramp.color_ramp.elements[0].color = (0.018, 0.016, 0.020, 1.0)
    e1 = wramp.color_ramp.elements.new(0.45)
    e1.color = (0.075, 0.068, 0.072, 1.0)
    e2 = wramp.color_ramp.elements.new(0.66)
    e2.color = (0.58, 0.42, 0.24, 1.0)
    wramp.color_ramp.elements[3].position = 0.96
    wramp.color_ramp.elements[3].color = (0.18, 0.24, 0.34, 1.0)
    wnt.links.new(wsep.outputs["Z"], wramp.inputs["Fac"])

    bg_env = wnt.nodes.new("ShaderNodeBackground")
    bg_env.inputs["Strength"].default_value = 0.55
    wnt.links.new(wramp.outputs["Color"], bg_env.inputs["Color"])

    mix_sh = wnt.nodes.new("ShaderNodeMixShader")
    wnt.links.new(lp.outputs["Is Camera Ray"], mix_sh.inputs["Fac"])
    wnt.links.new(bg_env.outputs["Background"], mix_sh.inputs[1])
    wnt.links.new(bg_cam.outputs["Background"], mix_sh.inputs[2])
    wnt.links.new(mix_sh.outputs["Shader"], w_out.inputs["Surface"])

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.shape = "DISK"
        ld.energy = energy
        ld.size = size
        ld.color = color
        ld.spread = math.radians(95.0)
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        direction = (Vector(target) - Vector(loc)).normalized()
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lo

    center = Vector((0.0, 0.0, 0.110))
    # Lower side-raking warm key light + cool fill + warm edge rim -> reveals all carved crystal facets without blowing out top!
    add_area("KeyLight",  (0.84, -0.64, 0.56), center, 24.0, 0.72, (1.00, 0.90, 0.76))
    add_area("FillLight", (-0.82, -0.46, 0.40), center, 10.5, 0.95, (0.76, 0.86, 1.00))
    add_area("RimLight",  (-0.28, 0.80, 0.62),  center, 22.0, 0.68, (1.00, 0.80, 0.52))

    # Subtle internal amber refraction ONLY for Cycles preview/icon (deep jewel amber, zero milky washout)
    m_cry = bpy.data.materials.get("Mat_GoldenCrystalCube")
    if m_cry and m_cry.use_nodes:
        bsdf = next((n for n in m_cry.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf and "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 0.08

    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = 60.0
    cam = bpy.data.objects.new("StudioCam", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam

    def aim_cam(loc, target, lens=60.0):
        cam.data.lens = lens
        cam.location = Vector(loc)
        d = (Vector(target) - Vector(loc)).normalized()
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

    # 1. Official 512x512 RGBA transparent 2x2 inventory icon
    configure_cycles(scene, samples=96, transparent=True)
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    aim_cam((0.35, -0.41, 0.34), (0.0, 0.0, 0.108), lens=62.0)
    scene.render.filepath = str(ICON_PATH)
    bpy.ops.render.render(write_still=True)
    (QA_DIR / "05_Icon_512.png").write_bytes(ICON_PATH.read_bytes())
    print(f"[ICON-OK] {ICON_PATH}", flush=True)

    # 2. QA Multi-Angle Renders (opaque dark charcoal backdrop)
    configure_cycles(scene, samples=84, transparent=False)
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640

    views = [
        ("01_Hero_3Q.png",      (0.36, -0.42, 0.35), (0.0, 0.0, 0.108), 60.0),
        ("02_Rear_3Q.png",      (-0.38, 0.40, 0.33), (0.0, 0.0, 0.108), 60.0),
        ("03_Top_View.png",     (0.10, -0.18, 0.56), (0.0, 0.0, 0.110), 60.0),
        ("04_Macro_Detail.png", (0.24, -0.27, 0.24), (0.02, -0.02, 0.122), 62.0),
    ]
    for fname, loc, tgt, lens in views:
        aim_cam(loc, tgt, lens=lens)
        scene.render.filepath = str(QA_DIR / fname)
        bpy.ops.render.render(write_still=True)
        print(f"[QA-OK] {QA_DIR / fname}", flush=True)


def main():
    clear_scene()
    ob = assemble_cubic_crystal_block()
    stats = bake_pbr_textures(ob, res=2048)
    lods = export_lods(ob)

    master_blend = SRC_ROOT / "GoldenHighEnergyCrystalBlock_V2_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
    print(f"[BLEND-OK] {master_blend}", flush=True)

    setup_studio_lights_and_render(ob)

    bbox = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    meta = {
        "feature": "GoldenHighEnergyCrystalBlock_V2_Cubic_20261213",
        "item_id": "golden_high_energy_crystal_block",
        "grid_size": [2, 2],
        "bounds_m": {
            "min": [round(min(p.x for p in bbox), 4), round(min(p.y for p in bbox), 4), round(min(p.z for p in bbox), 4)],
            "max": [round(max(p.x for p in bbox), 4), round(max(p.y for p in bbox), 4), round(max(p.z for p in bbox), 4)],
        },
        "bake_stats": stats,
        "lods": lods,
        "icon_path": str(ICON_PATH),
        "qa_dir": str(QA_DIR),
    }
    (SRC_ROOT / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[DONE] GoldenHighEnergyCrystalBlock V2.2 Cubic authoring complete.", flush=True)


if __name__ == "__main__":
    main()
