"""Author real fractured obelisk meshes and 1:1 silhouette shatter table in Blender 5.1.

Outputs:
- F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MagicCrystalObelisk/ShatterDeathV11_20261213/FBX/
  - SM_MCO_ShatterPlinthRemnant_LOD0.fbx / LOD1.fbx
  - SM_MCO_ShatterCrystal_{A,B,C,D}_LOD0.fbx / LOD1.fbx
  - SM_MCO_ShatterBasalt_{A,B}_LOD0.fbx / LOD1.fbx
  - shatter_manifest.json
- d:/FPS3D/FPSGAME/Source/FPSGAME/Monsters/MagicCrystalObeliskShatterData.h
"""
from pathlib import Path
import bpy
import bmesh
import json
import math
import random
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

PROJECT = Path(__file__).resolve().parents[3]
SRC_ROOT = (PROJECT / "Content").resolve().parent / "ArtProduction/SourceAssets/Monsters/MagicCrystalObelisk"
V4_FBX = SRC_ROOT / "UE5_V4_20261212/FBX"
OUT_DIR = SRC_ROOT / "ShatterDeathV11_20261213/FBX"
OUT_DIR.mkdir(parents=True, exist_ok=True)
CPP_HEADER = PROJECT / "Source/FPSGAME/Monsters/MagicCrystalObeliskShatterData.h"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.edit.use_global_undo = False
bpy.context.scene.unit_settings.scale_length = 0.01  # Centimetre scene (matches export_ue_v4.py)


def get_or_make_mat(name):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    return mat


MAT_SAPPHIRE = get_or_make_mat("M_Deep_Sapphire")
MAT_CORE = get_or_make_mat("M_ShatterCore")
MAT_BASALT = get_or_make_mat("M_Obelisk_Basalt")
MAT_SILVER = get_or_make_mat("M_Chipped_SilverEdge")


def select_only(objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    if objs:
        bpy.context.view_layer.objects.active = objs[0]


def import_v4_cm(part_name):
    """Import V4 FBX and normalize mesh coordinates into exact UE local centimetre space."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(V4_FBX / f"SM_MCO_{part_name}_LOD0.fbx"))
    added = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    if not added:
        raise RuntimeError(f"Failed importing SM_MCO_{part_name}_LOD0.fbx")
    ob = added[0]
    select_only([ob])
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    # Check Z span: Foot is ~107 cm, Body is ~360 cm. If Blender imported in metres (<10), scale x100.
    zs = [v.co.z for v in ob.data.vertices]
    span_z = max(zs) - min(zs)
    if span_z < 20.0:
        ob.data.transform(Matrix.Scale(100.0, 4))
        ob.data.update()
    return ob


def box_project_uvs(bm, uv_layer, scale_cm=115.0):
    """Triplanar box projection at consistent texel density (UE cm)."""
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x / scale_cm, co.y / scale_cm
            elif ax >= ay and ax >= az:
                u, v = co.y / scale_cm, co.z / scale_cm
            else:
                u, v = co.x / scale_cm, co.z / scale_cm
            loop[uv_layer].uv = (u, v)


def finalize_mesh(ob, auto_uv_scale=None, split_deg=32.0):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.05)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
    if auto_uv_scale is not None:
        box_project_uvs(bm, uv_layer, scale_cm=auto_uv_scale)
    # Sharp crystalline facets: mark crisp dihedral edges sharp and flat-shade facets.
    cos_thresh = math.cos(math.radians(split_deg))
    for f in bm.faces:
        f.smooth = False
    for e in bm.edges:
        if len(e.link_faces) == 2:
            if e.link_faces[0].normal.dot(e.link_faces[1].normal) < cos_thresh:
                e.smooth = False
    bm.to_mesh(me)
    bm.free()
    me.update()
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    me.uv_layers[0].name = "UVMap"
    me.uv_layers.active_index = 0
    if "Tint" not in me.color_attributes:
        col = me.color_attributes.new(name="Tint", type="FLOAT_COLOR", domain="POINT")
        for item in col.data:
            item.color = (1.0, 1.0, 1.0, 1.0)
    me.color_attributes.active_color = me.color_attributes["Tint"]
    me.color_attributes.render_color_index = me.color_attributes.find("Tint")


def export_with_lods(ob, base_name, lod1_ratio=0.48):
    """Export LOD0 and LOD1 FBX matching export_ue_v4.py settings."""
    ob.name = base_name
    ob.data.name = base_name
    select_only([ob])
    bpy.ops.object.material_slot_remove_unused()
    slots = [m.name.split(".")[0] for m in ob.data.materials]
    rec = {"slots": slots, "lods": []}

    # Compute exact tight bounding box
    xs = [v.co.x for v in ob.data.vertices]
    ys = [v.co.y for v in ob.data.vertices]
    zs = [v.co.z for v in ob.data.vertices]
    rec["min"] = [round(min(xs), 3), round(min(ys), 3), round(min(zs), 3)]
    rec["max"] = [round(max(xs), 3), round(max(ys), 3), round(max(zs), 3)]

    for lod, ratio in ((0, 1.0), (1, lod1_ratio)):
        dup = ob.copy()
        dup.data = ob.data.copy()
        bpy.context.scene.collection.objects.link(dup)
        select_only([dup])
        if lod > 0 and len(dup.data.polygons) > 40:
            dec = dup.modifiers.new("LODReduce", "DECIMATE")
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=dec.name)
        filename = f"{base_name}_LOD{lod}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(OUT_DIR / filename),
            use_selection=True,
            object_types={"MESH"},
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_tspace=True,
            use_triangles=True,
            colors_type="SRGB",
            bake_anim=False,
            path_mode="STRIP",
        )
        tris = sum(len(p.vertices) - 2 for p in dup.data.polygons)
        rec["lods"].append({"file": filename, "tris": tris})
        bpy.data.objects.remove(dup, do_unlink=True)
    return rec


def make_faceted_shard(name, seed, radius_xyz, planes, outer_mat, core_mat, core_plane_indices, uv_scale=110.0):
    """Build a crisp watertight crystalline/rock fracture chunk via iterative cleavage bisection."""
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in bm.verts:
        # Anisotropic crystal elongation + subtle angular irregularity
        jitter = 1.0 + rng.uniform(-0.14, 0.14)
        v.co = Vector((
            v.co.x * radius_xyz[0] * jitter,
            v.co.y * radius_xyz[1] * jitter,
            v.co.z * radius_xyz[2] * jitter,
        ))
    # All initial exterior faces -> slot 0 (outer_mat)
    for f in bm.faces:
        f.material_index = 0

    for idx, (n_raw, dist_frac) in enumerate(planes):
        n = Vector(n_raw).normalized()
        # Measure current support along n so cleavage cuts cleanly into the volume
        projs = [v.co.dot(n) for v in bm.verts]
        if not projs:
            break
        p_min, p_max = min(projs), max(projs)
        cut_d = p_min + (p_max - p_min) * dist_frac
        plane_co = n * cut_d
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        res = bmesh.ops.bisect_plane(
            bm,
            geom=geom,
            plane_co=plane_co,
            plane_no=n,
            clear_outer=True,
            clear_inner=False,
            use_snap_center=False,
        )
        cut_edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
        if cut_edges:
            filled = bmesh.ops.contextual_create(bm, geom=cut_edges)
            cap_faces = [f for f in filled.get("faces", []) if isinstance(f, bmesh.types.BMFace)]
            mat_idx = 1 if (idx in core_plane_indices and core_mat is not None) else 0
            for f in cap_faces:
                f.material_index = mat_idx

    # Re-center geometry precisely at its volume centroid
    bm.verts.ensure_lookup_table()
    if bm.verts:
        centroid = sum((v.co for v in bm.verts), Vector((0.0, 0.0, 0.0))) / len(bm.verts)
        for v in bm.verts:
            v.co -= centroid

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(outer_mat)
    if core_mat is not None:
        me.materials.append(core_mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    finalize_mesh(ob, auto_uv_scale=uv_scale, split_deg=26.0)
    return ob


def build_shatter_plinth_remnant(foot_src):
    """Slice real SM_MCO_Foot into a jagged blasted plinth crater + broken glowing crystal roots."""
    ob = foot_src.copy()
    ob.data = foot_src.data.copy()
    ob.name = "SM_MCO_ShatterPlinthRemnant"
    bpy.context.scene.collection.objects.link(ob)

    # First decimate Foot lightly so crater sculpting is crisp and game-budget (~2400 tris)
    select_only([ob])
    dec = ob.modifiers.new("PreDec", "DECIMATE")
    dec.ratio = 0.065
    dec.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=dec.name)

    me = ob.data
    # Ensure M_ShatterCore slot exists
    mat_names = [m.name.split(".")[0] for m in me.materials]
    if "M_ShatterCore" not in mat_names:
        me.materials.append(MAT_CORE)
    core_slot = [m.name.split(".")[0] for m in me.materials].index("M_ShatterCore")
    basalt_slot = next((i for i, n in enumerate(mat_names) if "Basalt" in n), 0)
    sapphire_slot = next((i for i, n in enumerate(mat_names) if "Sapphire" in n), 0)

    def crater_z(x, y):
        ang = math.atan2(y, x)
        r = math.hypot(x, y)
        # Jagged basalt spire rim around outer edge, concave blasted core crater in center
        teeth = (
            7.5 * math.sin(ang * 5.0 + 0.4)
            + 5.2 * math.cos(ang * 8.0 - 1.1)
            + 3.0 * math.sin(ang * 13.0 + 0.8)
        )
        rim_t = max(0.0, min(1.0, (r - 18.0) / 36.0))
        base_h = 22.0 + 22.0 * (rim_t ** 1.25)
        return base_h + teeth * (0.35 + 0.65 * rim_t)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    # Clamp upper vertices smoothly onto jagged fracture height and delete overhanging upper collar faces
    remove_faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        cz = crater_z(c.x, c.y)
        if c.z > cz + 5.5:
            remove_faces.append(f)
    bmesh.ops.delete(bm, geom=remove_faces, context="FACES")

    # Pull remaining top rim verts right onto the jagged fracture lip
    for v in bm.verts:
        cz = crater_z(v.co.x, v.co.y)
        if v.co.z > cz:
            v.co.z = cz

    # Close all open boundary loops cleanly by radiating to a blasted glowing core crater floor!
    bm.edges.ensure_lookup_table()
    open_edges = [e for e in bm.edges if e.is_boundary and (e.verts[0].co.z > 8.0 or e.verts[1].co.z > 8.0)]
    if open_edges:
        # Build concentric inner fractured crater rings for a sculpted glowing socket
        center_v = bm.verts.new(Vector((0.0, 0.0, 17.5)))
        ring_verts = []
        n_ring = 18
        for i in range(n_ring):
            ang = 2.0 * math.pi * i / n_ring
            r_in = 17.5 + 3.2 * math.sin(ang * 5.0 + 0.7)
            z_in = 20.5 + 2.8 * math.cos(ang * 4.0)
            ring_verts.append(bm.verts.new(Vector((math.cos(ang) * r_in, math.sin(ang) * r_in, z_in))))

        # Inner glowing crater bowl triangles
        for i in range(n_ring):
            v0 = ring_verts[i]
            v1 = ring_verts[(i + 1) % n_ring]
            try:
                f = bm.faces.new((center_v, v0, v1))
                f.material_index = core_slot
            except ValueError:
                pass

        # Stitch every open top rim edge inward to nearest inner crater ring vertex
        for e in open_edges:
            va, vb = e.verts[0], e.verts[1]
            mid = (va.co + vb.co) * 0.5
            ang = math.atan2(mid.y, mid.x)
            idx = int(round((ang / (2.0 * math.pi)) * n_ring)) % n_ring
            vc = ring_verts[idx]
            try:
                f = bm.faces.new((va, vb, vc))
                # Inner sloping wall gets glowing fractured sapphire-vein core near center, basalt near rim
                f.material_index = core_slot if math.hypot(mid.x, mid.y) < 34.0 else basalt_slot
            except ValueError:
                pass

    # Add 5 jagged broken sapphire root stubs erupting from the crater bowl rim!
    stub_specs = [
        (Vector((16.0, 14.0, 26.0)), Vector((11.0, 9.0, 22.0)), Euler((0.28, -0.34, 0.45))),
        (Vector((-18.0, 15.0, 27.0)), Vector((10.0, 8.5, 25.0)), Euler((-0.32, 0.25, 1.9))),
        (Vector((-12.0, -21.0, 25.0)), Vector((12.0, 9.5, 20.0)), Euler((0.22, 0.38, -1.2))),
        (Vector((19.0, -13.0, 26.0)), Vector((9.5, 8.0, 24.0)), Euler((-0.26, -0.35, -0.6))),
        (Vector((2.0, 4.0, 21.0)), Vector((13.0, 11.0, 16.0)), Euler((0.12, -0.15, 0.9))),
    ]
    for s_idx, (pos, rad, rot) in enumerate(stub_specs):
        ret = bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=True,
            segments=6,
            radius1=rad.x,
            radius2=rad.x * 0.42,
            depth=rad.z,
        )
        verts = ret["verts"]
        # Shear top obliquely so stub looks violently snapped off!
        for v in verts:
            if v.co.z > 0.0:
                v.co.z += 0.45 * v.co.x - 0.30 * v.co.y
            v.co = rot.to_matrix() @ v.co + pos
        vert_set = set(verts)
        for f in bm.faces:
            if all(v in vert_set for v in f.verts):
                # Top sheared faces glow with M_ShatterCore; sides are M_Deep_Sapphire
                f.material_index = core_slot if f.normal.z > 0.42 else sapphire_slot

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.08)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
    # Project UVs on newly created crater/stub faces that have zero UV
    for f in bm.faces:
        if all(l[uv_layer].uv.length < 1e-4 for l in f.loops):
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for l in f.loops:
                co = l.vert.co
                if az >= ax and az >= ay:
                    l[uv_layer].uv = (co.x / 115.0, co.y / 115.0)
                elif ax >= ay:
                    l[uv_layer].uv = (co.y / 115.0, co.z / 115.0)
                else:
                    l[uv_layer].uv = (co.x / 115.0, co.z / 115.0)
    bm.to_mesh(me)
    bm.free()
    me.update()
    finalize_mesh(ob, auto_uv_scale=None, split_deg=34.0)
    return ob


def sample_obelisk_shatter_table(body_ob, foot_ob, drift_ob, shard_bounds):
    """Sample real 3D geometry of Body, upper Foot, and Drift to pack 150 deterministic shatter pieces."""
    rng = random.Random(20261213)
    # Collect vertices by Z-slice directly from real imported meshes
    body_verts = [v.co.copy() for v in body_ob.data.vertices]
    foot_verts = [v.co.copy() for v in foot_ob.data.vertices if v.co.z >= 44.0]
    drift_verts = [v.co.copy() for v in drift_ob.data.vertices]

    def slice_stats(verts, z0, z1):
        pts = [v for v in verts if z0 <= v.z <= z1]
        if not pts:
            return Vector((0, 0, (z0 + z1) * 0.5)), 24.0, 24.0
        xs = [p.x for p in pts]
        ys = [p.y for p in pts]
        cx = 0.5 * (min(xs) + max(xs))
        cy = 0.5 * (min(ys) + max(ys))
        rx = max(10.0, 0.5 * (max(xs) - min(xs)))
        ry = max(10.0, 0.5 * (max(ys) - min(ys)))
        return Vector((cx, cy, (z0 + z1) * 0.5)), rx, ry

    entries = []

    def add_piece(kind, arch, pos, rot_deg, scale, blast_dir, speed, up_boost, spin_deg, pre_spall, restit, fade_order):
        bmin, bmax = shard_bounds[arch]
        ext = [
            0.5 * (bmax[0] - bmin[0]) * scale[0],
            0.5 * (bmax[1] - bmin[1]) * scale[1],
            0.5 * (bmax[2] - bmin[2]) * scale[2],
        ]
        # Resting half-height in Base local cm (stable flat repose on shortest-to-mid axis)
        ext_sorted = sorted(ext)
        rest_r = max(3.5, ext_sorted[0] * 0.85 + ext_sorted[1] * 0.15)
        entries.append({
            "kind": kind,        # 0=Crystal, 1=Basalt, 2=Splinter
            "arch": arch,        # 0..3 Crystal A-D, 4..5 Basalt A-B
            "pos": [round(pos.x, 2), round(pos.y, 2), round(pos.z, 2)],
            "rot": [round(rot_deg[0], 1), round(rot_deg[1], 1), round(rot_deg[2], 1)],
            "scale": [round(scale[0], 3), round(scale[1], 3), round(scale[2], 3)],
            "rest_r": round(rest_r, 2),
            "dir": [round(blast_dir.x, 4), round(blast_dir.y, 4), round(blast_dir.z, 4)],
            "speed": round(speed, 1),
            "up": round(up_boost, 1),
            "spin": [round(spin_deg[0], 1), round(spin_deg[1], 1), round(spin_deg[2], 1)],
            "pre": round(pre_spall, 3),
            "restit": round(restit, 3),
            "fade": round(fade_order, 3),
        })

    # 1. HERO SAPPHIRE CRYSTAL MONOLITH CHUNKS (66 pieces packed along real Body Z = 54..355 cm)
    tiers = [
        # (z0, z1, count, arch_pool, scale_lo, scale_hi, speed_lo, speed_hi, up_lo, up_hi)
        (308.0, 354.0, 4, [0, 0, 3], 0.92, 1.32, 460.0, 780.0, 360.0, 620.0),   # Crown pinnacle spires!
        (265.0, 308.0, 7, [0, 1, 2], 0.88, 1.24, 480.0, 860.0, 260.0, 520.0),   # Upper monolith
        (215.0, 265.0, 10, [1, 2, 0], 0.95, 1.34, 520.0, 920.0, 180.0, 440.0),  # Eye-rim hero core slabs
        (165.0, 215.0, 12, [1, 2, 1], 0.92, 1.36, 480.0, 880.0, 140.0, 380.0),  # Mid core slabs
        (115.0, 165.0, 14, [1, 2, 0], 0.86, 1.26, 400.0, 760.0, 120.0, 340.0),  # Lower torso chunks
        (60.0, 115.0, 13, [1, 2, 3], 0.72, 1.10, 320.0, 640.0, 130.0, 320.0),   # Lower tapered tail chunks
        (130.0, 255.0, 6, [1, 0], 0.82, 1.15, 220.0, 460.0, 280.0, 540.0),      # Inner deep-core heavy blocks
    ]
    for t_idx, (z0, z1, cnt, pool, slo, shi, vlo, vhi, ulo, uhi) in enumerate(tiers):
        center, rx, ry = slice_stats(body_verts, z0, z1)
        is_inner = (t_idx == len(tiers) - 1)
        for i in range(cnt):
            ang = (2.0 * math.pi * (i + rng.uniform(-0.22, 0.22))) / max(1, cnt) + t_idx * 0.71
            r_frac = rng.uniform(0.10, 0.42) if is_inner else rng.uniform(0.45, 0.92)
            px = center.x + math.cos(ang) * rx * r_frac
            py = center.y + math.sin(ang) * ry * r_frac
            pz = rng.uniform(z0, z1)
            pos = Vector((px, py, pz))
            arch = pool[i % len(pool)]
            s_base = rng.uniform(slo, shi)
            scale = (
                s_base * rng.uniform(0.84, 1.18),
                s_base * rng.uniform(0.84, 1.18),
                s_base * rng.uniform(0.88, 1.22),
            )
            # Align spire shards roughly vertically initially so detonation transition is seamless
            rot = (
                rng.uniform(-22.0, 22.0) if arch == 0 else rng.uniform(-45.0, 45.0),
                rng.uniform(-22.0, 22.0) if arch == 0 else rng.uniform(-45.0, 45.0),
                math.degrees(ang) + rng.uniform(-35.0, 35.0),
            )
            rad_dir = Vector((math.cos(ang), math.sin(ang), rng.uniform(-0.08, 0.25))).normalized()
            speed = rng.uniform(vlo, vhi)
            up = rng.uniform(ulo, uhi)
            spin = (rng.uniform(-340.0, 340.0), rng.uniform(-340.0, 340.0), rng.uniform(-280.0, 280.0))
            restit = rng.uniform(0.28, 0.42)
            fade_order = rng.uniform(0.35, 0.95)
            add_piece(0, arch, pos, rot, scale, rad_dir, speed, up, spin, 0.0, restit, fade_order)

    # 2. HEAVY BASALT COLLAR & PEDESTAL CHUNKS (24 pieces from severed upper SM_MCO_Foot Z = 44..102 cm)
    foot_center, frx, fry = slice_stats(foot_verts, 44.0, 102.0)
    for i in range(24):
        ang = (2.0 * math.pi * (i + rng.uniform(-0.20, 0.20))) / 24.0 + 0.15
        r_frac = rng.uniform(0.55, 0.96)
        px = foot_center.x + math.cos(ang) * frx * r_frac
        py = foot_center.y + math.sin(ang) * fry * r_frac
        pz = rng.uniform(46.0, 98.0)
        pos = Vector((px, py, pz))
        arch = 4 if (i % 2 == 0) else 5
        s_base = rng.uniform(0.68, 1.12)
        scale = (s_base * rng.uniform(0.85, 1.18), s_base * rng.uniform(0.85, 1.18), s_base * rng.uniform(0.80, 1.15))
        rot = (rng.uniform(-35.0, 35.0), rng.uniform(-35.0, 35.0), math.degrees(ang))
        rad_dir = Vector((math.cos(ang), math.sin(ang), rng.uniform(0.05, 0.28))).normalized()
        speed = rng.uniform(210.0, 520.0)
        up = rng.uniform(160.0, 360.0)
        spin = (rng.uniform(-240.0, 240.0), rng.uniform(-240.0, 240.0), rng.uniform(-210.0, 210.0))
        restit = rng.uniform(0.20, 0.32)
        fade_order = rng.uniform(0.50, 1.00)
        add_piece(1, arch, pos, rot, scale, rad_dir, speed, up, spin, 0.0, restit, fade_order)

    # 3. HIGH-VELOCITY CRYSTAL SPLINTERS (60 pieces — 18 pre-spall during overload!)
    for i in range(60):
        use_drift = (i < 16 and len(drift_verts) > 0)
        if use_drift:
            v = drift_verts[(i * 97) % len(drift_verts)]
            pos = Vector((v.x, v.y, max(42.0, v.z)))
            ang = math.atan2(pos.y, pos.x)
        else:
            pz = rng.uniform(62.0, 342.0)
            center, rx, ry = slice_stats(body_verts, pz - 16.0, pz + 16.0)
            ang = rng.uniform(0.0, 2.0 * math.pi)
            pos = Vector((center.x + math.cos(ang) * rx * rng.uniform(0.82, 1.08),
                          center.y + math.sin(ang) * ry * rng.uniform(0.82, 1.08),
                          pz))
        arch = 3  # SM_MCO_ShatterCrystal_D razor splinter
        s_base = rng.uniform(0.32, 0.64)
        scale = (s_base * rng.uniform(0.75, 1.15), s_base * rng.uniform(0.75, 1.15), s_base * rng.uniform(0.95, 1.45))
        rot = (rng.uniform(-60.0, 60.0), rng.uniform(-60.0, 60.0), rng.uniform(-180.0, 180.0))
        rad_dir = Vector((math.cos(ang), math.sin(ang), rng.uniform(0.02, 0.42))).normalized()
        # First 18 splinters peel/blast off early during final overload shudder (-0.30s..-0.06s)!
        is_prespall = (i < 18)
        pre = -rng.uniform(0.06, 0.30) if is_prespall else 0.0
        speed = rng.uniform(220.0, 440.0) if is_prespall else rng.uniform(620.0, 1180.0)
        up = rng.uniform(90.0, 240.0) if is_prespall else rng.uniform(220.0, 560.0)
        spin = (rng.uniform(-580.0, 580.0), rng.uniform(-580.0, 580.0), rng.uniform(-520.0, 520.0))
        restit = rng.uniform(0.34, 0.48)
        fade_order = rng.uniform(0.02, 0.45)
        add_piece(2, arch, pos, rot, scale, rad_dir, speed, up, spin, pre, restit, fade_order)

    return entries


def write_cpp_header(entries):
    lines = [
        "#pragma once",
        "",
        "// Auto-generated by Tools/Monsters/MagicCrystalObelisk/author_shatter_death_v11_blender.py",
        "// 1:1 silhouette-sampled shatter table from real SM_MCO_Body, SM_MCO_Foot & SM_MCO_Drift.",
        "#include \"CoreMinimal.h\"",
        "",
        "namespace ObeliskShatterData",
        "{",
        "    struct FShardSpec",
        "    {",
        "        uint8 Kind;        // 0=SapphireChunk, 1=BasaltChunk, 2=Splinter",
        "        uint8 Archetype;   // 0..3 Crystal A-D, 4..5 Basalt A-B",
        "        float PosX, PosY, PosZ;        // Base local cm (before 2x scale)",
        "        float Pitch, Yaw, Roll;        // Initial deg",
        "        float ScaleX, ScaleY, ScaleZ;  // Instance scale in Base space",
        "        float RestRadius;              // Resting half-height in Base local cm",
        "        float DirX, DirY, DirZ;        // Outward unit blast direction",
        "        float Speed;                   // World horizontal blast speed (cm/s)",
        "        float UpBoost;                 // World upward velocity kick (cm/s)",
        "        float SpinX, SpinY, SpinZ;     // Angular tumble (deg/s)",
        "        float PreSpall;                // <= 0s early flake release relative to detonation",
        "        float Restitution;             // Floor bounce restitution",
        "        float FadeOrder;               // 0..1 staggered dissolve order",
        "    };",
        "",
        f"    inline constexpr int32 ShardCount = {len(entries)};",
        "    inline constexpr FShardSpec Shards[ShardCount] = {",
    ]
    for e in entries:
        lines.append(
            f"        {{{e['kind']}, {e['arch']}, "
            f"{e['pos'][0]}f, {e['pos'][1]}f, {e['pos'][2]}f, "
            f"{e['rot'][1]}f, {e['rot'][2]}f, {e['rot'][0]}f, "
            f"{e['scale'][0]}f, {e['scale'][1]}f, {e['scale'][2]}f, "
            f"{e['rest_r']}f, "
            f"{e['dir'][0]}f, {e['dir'][1]}f, {e['dir'][2]}f, "
            f"{e['speed']}f, {e['up']}f, "
            f"{e['spin'][0]}f, {e['spin'][1]}f, {e['spin'][2]}f, "
            f"{e['pre']}f, {e['restit']}f, {e['fade']}f}},"
        )
    lines.extend([
        "    };",
        "} // namespace ObeliskShatterData",
        "",
    ])
    CPP_HEADER.write_text("\n".join(lines), encoding="utf-8")


# --- MAIN EXECUTION ---
foot_src = import_v4_cm("Foot")
body_src = import_v4_cm("Body")
drift_src = import_v4_cm("Drift")
print("IMPORTED CM BOUNDS:",
      "FootZ=", (round(min(v.co.z for v in foot_src.data.vertices), 2), round(max(v.co.z for v in foot_src.data.vertices), 2)),
      "BodyZ=", (round(min(v.co.z for v in body_src.data.vertices), 2), round(max(v.co.z for v in body_src.data.vertices), 2)),
      flush=True)

manifest = {}

# 1. Broken Plinth Remnant (cut from real Foot)
plinth = build_shatter_plinth_remnant(foot_src)
manifest["SM_MCO_ShatterPlinthRemnant"] = export_with_lods(plinth, "SM_MCO_ShatterPlinthRemnant", lod1_ratio=0.45)

# 2. Four Sharp Jagged Crystal Monolith Chunk Archetypes (Slot 0 = M_Deep_Sapphire, Slot 1 = M_ShatterCore)
# Sculpted as dramatic sheared obelisk spires, angular faceted slabs, and razor crystalline wedges (never rounded/boxy!)
crystal_specs = [
    (
        # A: Tall jagged obelisk crown/pillar spire shard (razor tapered monolith tooth!)
        "SM_MCO_ShatterCrystal_A", 101, (11.5, 8.5, 44.0),
        [
            ((1.0, 0.22, 0.30), 0.72), ((-0.92, 0.35, 0.28), 0.74),
            ((0.12, 1.0, 0.32), 0.70), ((-0.22, -1.0, 0.34), 0.70),
            ((0.42, -0.28, -1.0), 0.68), ((-0.52, 0.32, -0.82), 0.74),
            ((0.75, 0.62, 0.48), 0.78), ((-0.70, -0.58, 0.42), 0.78),
            ((0.28, 0.18, 1.0), 0.90), ((-0.32, 0.45, 0.78), 0.80),
        ],
        {4, 5},  # Sheared oblique base fracture glows incandescent cyan!
    ),
    (
        # B: Tall angular sheared monolith slab block (steep crystalline facets, asymmetric wedge profile)
        "SM_MCO_ShatterCrystal_B", 202, (20.5, 11.5, 31.0),
        [
            ((1.0, 0.18, 0.22), 0.74), ((-1.0, -0.22, 0.24), 0.72),
            ((0.18, 1.0, -0.18), 0.68), ((-0.16, -1.0, 0.20), 0.70),
            ((0.22, 0.16, 1.0), 0.78), ((-0.38, 0.24, -1.0), 0.70),
            ((0.72, 0.62, 0.40), 0.72), ((-0.74, 0.52, -0.48), 0.70),
            ((0.58, -0.68, 0.50), 0.76), ((-0.45, -0.75, 0.38), 0.78),
        ],
        {5, 7},
    ),
    (
        # C: Razor-edged thin sheared monolith plate / blade wedge (catches dramatic highlights as it spins!)
        "SM_MCO_ShatterCrystal_C", 303, (27.0, 8.2, 24.5),
        [
            ((0.14, 1.0, 0.16), 0.66), ((-0.18, -1.0, -0.14), 0.68),
            ((1.0, 0.28, 0.38), 0.72), ((-1.0, -0.20, 0.34), 0.72),
            ((0.42, 0.12, 1.0), 0.76), ((-0.36, -0.18, -1.0), 0.72),
            ((0.76, -0.42, -0.55), 0.72), ((-0.70, 0.48, 0.54), 0.76),
            ((0.62, 0.48, -0.60), 0.78),
        ],
        {1, 5},
    ),
    (
        # D: Needle-sharp crystal fang / splinter dagger
        "SM_MCO_ShatterCrystal_D", 404, (6.8, 5.4, 30.0),
        [
            ((1.0, 0.12, 0.28), 0.70), ((-0.88, 0.48, 0.26), 0.72),
            ((-0.24, -1.0, 0.28), 0.72), ((0.58, -0.68, 0.32), 0.76),
            ((0.32, 0.24, -1.0), 0.68), ((-0.40, -0.28, -0.85), 0.74),
            ((0.12, -0.10, 1.0), 0.94),
        ],
        {4, 5},
    ),
]

# 3. Two Basalt Collar Chunk Archetypes (Slot 0 = M_Obelisk_Basalt, Slot 1 = M_ShatterCore edge)
basalt_specs = [
    (
        "SM_MCO_ShatterBasalt_A", 505, (21.0, 18.0, 16.5),
        [
            ((1.0, 0.2, 0.2), 0.82), ((-0.95, -0.3, 0.18), 0.80),
            ((0.25, 1.0, -0.12), 0.80), ((-0.2, -1.0, 0.22), 0.78),
            ((0.18, -0.1, 1.0), 0.78), ((-0.22, 0.15, -1.0), 0.78),
            ((0.62, 0.68, 0.38), 0.82), ((-0.65, 0.55, -0.48), 0.80),
        ],
        {6},  # Single fractured glowing sapphire vein edge on basalt collar
    ),
    (
        "SM_MCO_ShatterBasalt_B", 606, (23.0, 19.0, 10.5),
        [
            ((0.12, 0.1, 1.0), 0.72), ((-0.15, -0.12, -1.0), 0.74),
            ((1.0, 0.35, 0.15), 0.80), ((-1.0, -0.25, 0.12), 0.82),
            ((0.25, 1.0, 0.2), 0.80), ((-0.3, -1.0, -0.15), 0.78),
            ((0.7, -0.65, 0.3), 0.82),
        ],
        set(),
    ),
]

shard_bounds = []
for name, seed, rad, planes, core_idx in crystal_specs:
    ob = make_faceted_shard(name, seed, rad, planes, MAT_SAPPHIRE, MAT_CORE, core_idx, uv_scale=110.0)
    rec = export_with_lods(ob, name, lod1_ratio=0.52)
    manifest[name] = rec
    shard_bounds.append((rec["min"], rec["max"]))

for name, seed, rad, planes, core_idx in basalt_specs:
    core_mat = MAT_CORE if core_idx else None
    ob = make_faceted_shard(name, seed, rad, planes, MAT_BASALT, core_mat, core_idx, uv_scale=115.0)
    rec = export_with_lods(ob, name, lod1_ratio=0.52)
    manifest[name] = rec
    shard_bounds.append((rec["min"], rec["max"]))

entries = sample_obelisk_shatter_table(body_src, foot_src, drift_src, shard_bounds)
write_cpp_header(entries)

(OUT_DIR / "shatter_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
for k, v in manifest.items():
    print(f"SHATTER_MESH {k} slots={v['slots']} lods={v['lods']} min={v['min']} max={v['max']}", flush=True)
print(f"SHATTER_TABLE_WRITTEN {CPP_HEADER} count={len(entries)}", flush=True)
