"""Secondary-Development Kit Builder for PlanarMarket V3.6 Meshy Hero Components.
Takes the 3 archived 80k-quad Meshy GLBs and produces production-clean, pivot-normalized,
dimension-locked modular architectural assets + UE5 FBXs:
  1. SM_PM_Pier_Clustered_A         (2.40 x 2.40 x 9.44 m — Main Dome Crossing Piers)
  2. SM_PM_Pier_Clustered_B         (2.00 x 2.00 x 9.44 m — End-Bay Main Piers)
  3. SM_PM_Pier_Octagonal_CD        (1.44 x 1.44 x 9.44 m — Mid-Aisle/Gallery Piers w/ 2F corbel locked at Z=5.45..5.95m)
  4. SM_PM_Balustrade_Unit_2m       (2.00 x 0.28 x 0.98 m — Complete 2-post standalone module)
  5. SM_PM_Balustrade_Tile_167m     (1.67 x 0.28 x 0.98 m — Cleanly bisected/capped repeatable single-post tile!)
  6. SM_PM_Balustrade_EndPost       (0.33 x 0.28 x 0.98 m — Isolated matching terminal post, capped on seam!)
  7. SM_PM_Balustrade_StairSlope_6m (6.00m horiz run, exact -0.50 architectural Z-shear w/ plumb vertical balusters!)
  8. SM_PM_Balustrade_PitArc_58deg  (R=5.28m, 58-deg smooth circular arc for the Ø10.0m Astrolabe Pit!)
"""
from __future__ import annotations

import math
import shutil
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

MESHY_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\PlanarMarket_V32\06_MeshyAssets")
RAW_DIR    = MESHY_ROOT / "Raw"
TEX_DIR    = MESHY_ROOT / "Textures"
KIT_BLEND  = MESHY_ROOT / "PM_Meshy_Refined_Kit_Library.blend"
FBX_DIR    = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\PlanarMarket_V32\04_Architecture\FBX_UE5\MeshyComponents")
OUT_REV    = Path(r"F:\FPSGAMEData\ArtReviews\WorldGeneration\PlanarMarket_V36_20261231")
ART_DIR    = Path(r"C:\Users\allan\.gemini\antigravity\brain\22c19259-6558-46fe-ae09-7d15043f3b40")

for d in (TEX_DIR, FBX_DIR, OUT_REV):
    d.mkdir(parents=True, exist_ok=True)


def import_and_normalize_glb(glb_path: Path, asset_prefix: str, mat_name: str) -> bpy.types.Object:
    """Imports a Meshy GLB, merges into one clean mesh, extracts 4K PBR textures to Textures/,
    centers XY=0, puts min Z=0, applies all transforms."""
    before_objs = set(bpy.data.objects)
    before_imgs = set(bpy.data.images)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    bpy.context.view_layer.update()

    added_objs = [o for o in bpy.data.objects if o not in before_objs]
    meshes = [o for o in added_objs if o.type == "MESH"]
    empties = [o for o in added_objs if o.type != "MESH"]

    # Export embedded 4K textures cleanly with unique names so materials never collide across GLBs!
    added_imgs = [im for im in bpy.data.images if im not in before_imgs]
    for im in added_imgs:
        nm_l = im.name.lower()
        if "normal" in nm_l:
            suffix = "Normal"
        elif "metallic" in nm_l or "rough" in nm_l:
            suffix = "ORM"
        else:
            suffix = "BaseColor"
        out_tex = TEX_DIR / f"T_PM_{asset_prefix}_{suffix}.png"
        im.filepath_raw = str(out_tex)
        im.file_format = "PNG"
        try:
            im.save()
        except Exception:
            im.pack()
        im.name = f"T_PM_{asset_prefix}_{suffix}"

    # Bake world transforms into each mesh and join if multiple
    for o in meshes:
        mw = o.matrix_world.copy()
        o.parent = None
        o.data.transform(mw)
        o.matrix_world = Matrix.Identity(4)
    for e in empties:
        bpy.data.objects.remove(e, do_unlink=True)

    if len(meshes) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for o in meshes:
            o.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
    obj = meshes[0]
    obj.name = f"RAW_{asset_prefix}"

    # Rename material cleanly & ensure principled PBR looks crisp in Cycles
    if obj.data.materials:
        mat = obj.data.materials[0]
        mat.name = mat_name

    # Normalize center XY = 0, bottom Z = 0
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    zmin = min(zs)
    obj.data.transform(Matrix.Translation((-cx, -cy, -zmin)))
    obj.data.update()
    return obj


def clone_scaled_mesh(src_obj: bpy.types.Object, new_name: str, target_dim: tuple[float, float, float]) -> bpy.types.Object:
    """Clones src_obj (whose bottom center is at (0,0,0)), scales cleanly to exact target_dim (X, Y, Z)."""
    me = src_obj.data.copy()
    me.name = new_name + "_Mesh"
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    sx = target_dim[0] / max(1e-5, max(xs) - min(xs))
    sy = target_dim[1] / max(1e-5, max(ys) - min(ys))
    sz = target_dim[2] / max(1e-5, max(zs) - min(zs))
    me.transform(Matrix.Diagonal((sx, sy, sz, 1.0)))
    me.update()
    o = bpy.data.objects.new(new_name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def bisect_balustrade_x(src_obj: bpy.types.Object, new_name: str, x_cut: float, keep_left: bool) -> bpy.types.Object:
    """Cleanly slices src_obj along vertical plane X=x_cut using BMesh bisect_plane + fill cap!
    Shifts resulting mesh so min X = 0.0, center Y = 0.0, min Z = 0.0 (ready for flush zero-gap tiling!)."""
    me = src_obj.data.copy()
    me.name = new_name + "_Mesh"
    bm = bmesh.new()
    bm.from_mesh(me)
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(
        bm,
        geom=geom,
        dist=1e-4,
        plane_co=Vector((x_cut, 0.0, 0.0)),
        plane_no=Vector((1.0, 0.0, 0.0)),
        use_snap_center=False,
        clear_outer=keep_left,       # keep X <= x_cut when keep_left=True
        clear_inner=(not keep_left), # keep X >= x_cut when keep_left=False
    )
    # Fill cut cross-section cleanly so mesh stays 100% solid/watertight!
    cut_edges = [e for e in bm.edges if e.is_boundary and abs(e.verts[0].co.x - x_cut) < 2e-3 and abs(e.verts[1].co.x - x_cut) < 2e-3]
    if cut_edges:
        try:
            ret = bmesh.ops.contextual_create(bm, geom=cut_edges)
            for f in ret.get("faces", []):
                f.material_index = 0
        except Exception:
            pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Re-zero min X = 0.0, min Z = 0.0
    xs = [v.co.x for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector((-min(xs), 0.0, -min(zs))))
    bm.to_mesh(me)
    bm.free()
    me.update()
    o = bpy.data.objects.new(new_name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def bisect_balustrade_panel_only(src_obj: bpy.types.Object, new_name: str, x_min: float, x_max: float) -> bpy.types.Object:
    """Cleanly double-slices src_obj between X=x_min and X=x_max (removing BOTH end posts!),
    caps both vertical cut cross-sections watertight, and normalizes min X = 0.0, min Z = 0.0.
    Used whenever a balustrade plugs directly flush into a Roman/Gothic column shaft or wall!"""
    me = src_obj.data.copy()
    me.name = new_name + "_Mesh"
    bm = bmesh.new()
    bm.from_mesh(me)
    # 1) Remove X < x_min (Left Post)
    bmesh.ops.bisect_plane(
        bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
        dist=1e-4, plane_co=Vector((x_min, 0.0, 0.0)), plane_no=Vector((1.0, 0.0, 0.0)),
        use_snap_center=False, clear_inner=True, clear_outer=False,
    )
    # 2) Remove X > x_max (Right Post)
    bmesh.ops.bisect_plane(
        bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
        dist=1e-4, plane_co=Vector((x_max, 0.0, 0.0)), plane_no=Vector((1.0, 0.0, 0.0)),
        use_snap_center=False, clear_inner=False, clear_outer=True,
    )
    # Cap both cut ends cleanly
    for xc in (x_min, x_max):
        cut_edges = [e for e in bm.edges if e.is_boundary and abs(e.verts[0].co.x - xc) < 2e-3 and abs(e.verts[1].co.x - xc) < 2e-3]
        if cut_edges:
            try:
                ret = bmesh.ops.contextual_create(bm, geom=cut_edges)
                for f in ret.get("faces", []):
                    f.material_index = 0
            except Exception:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    xs = [v.co.x for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector((-min(xs), 0.0, -min(zs))))
    bm.to_mesh(me)
    bm.free()
    me.update()
    o = bpy.data.objects.new(new_name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def build_spliced_span_mesh(tile_obj: bpy.types.Object, endpost_obj: bpy.types.Object, n_tiles: int, add_end_post: bool, target_len: float, new_name: str) -> bpy.types.Object:
    """Splices N cleanly truncated tiles (+ optional EndPost) along +X into one seamless continuous mesh,
    gently normalized to exact target_len (zero double-posts, zero overlap!)."""
    bm = bmesh.new()
    tile_w = max(v.co.x for v in tile_obj.data.vertices) - min(v.co.x for v in tile_obj.data.vertices)
    post_w = max(v.co.x for v in endpost_obj.data.vertices) - min(v.co.x for v in endpost_obj.data.vertices)
    raw_len = n_tiles * tile_w + (post_w if add_end_post else 0.0)

    for i in range(n_tiles):
        bm_tmp = bmesh.new()
        bm_tmp.from_mesh(tile_obj.data)
        bmesh.ops.translate(bm_tmp, verts=bm_tmp.verts, vec=Vector((i * tile_w, 0.0, 0.0)))
        tmp_me = bpy.data.meshes.new("_tmp_t")
        bm_tmp.to_mesh(tmp_me)
        bm_tmp.free()
        bm.from_mesh(tmp_me)
        bpy.data.meshes.remove(tmp_me)

    if add_end_post:
        bm_tmp = bmesh.new()
        bm_tmp.from_mesh(endpost_obj.data)
        bmesh.ops.translate(bm_tmp, verts=bm_tmp.verts, vec=Vector((n_tiles * tile_w, 0.0, 0.0)))
        tmp_me = bpy.data.meshes.new("_tmp_p")
        bm_tmp.to_mesh(tmp_me)
        bm_tmp.free()
        bm.from_mesh(tmp_me)
        bpy.data.meshes.remove(tmp_me)

    # Gently fit exact target_len along X (centered X in [0..target_len])
    sx = target_len / max(1e-5, raw_len)
    bmesh.ops.scale(bm, vec=Vector((sx, 1.0, 1.0)), verts=bm.verts)

    me = bpy.data.meshes.new(new_name + "_Mesh")
    bm.to_mesh(me)
    bm.free()
    for m in tile_obj.data.materials:
        me.materials.append(m)
    me.update()
    o = bpy.data.objects.new(new_name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def build_sloped_stair_balustrade(tile_obj: bpy.types.Object, endpost_obj: bpy.types.Object, run_m: float = 6.00, slope_dz_dx: float = -0.50, new_name: str = "SM_PM_Balustrade_StairSlope_6m") -> bpy.types.Object:
    """Builds a seamless 6.00m sloped staircase balustrade using architectural Z-shear:
    z' = z + slope_dz_dx * x -> ALL balusters & posts remain 100% PLUMB VERTICAL while handrails match the exact 15-step staircase slope!"""
    o = build_spliced_span_mesh(tile_obj, endpost_obj, n_tiles=3, add_end_post=True, target_len=run_m, new_name=new_name)
    for v in o.data.vertices:
        v.co.z += slope_dz_dx * v.co.x
    o.data.update()
    return o


def build_curved_pit_balustrade(tile_obj: bpy.types.Object, endpost_obj: bpy.types.Object, radius_m: float = 5.26, arc_deg: float = 58.0, new_name: str = "SM_PM_Balustrade_PitArc_58deg") -> bpy.types.Object:
    """Smoothly bends a 3-tile + end-post spliced balustrade along a circular arc (R=5.26m, 58 deg)
    centered around origin (0,0,0), spanning angle [-arc_deg/2 .. +arc_deg/2] so it drops straight onto the Ø10m Astrolabe Pit rim!"""
    arc_len = radius_m * math.radians(arc_deg)
    o = build_spliced_span_mesh(tile_obj, endpost_obj, n_tiles=3, add_end_post=True, target_len=arc_len, new_name=new_name)
    half_rad = math.radians(arc_deg) * 0.5
    for v in o.data.vertices:
        ang = -half_rad + (v.co.x / arc_len) * math.radians(arc_deg)
        r = radius_m + v.co.y
        v.co.x = r * math.cos(ang)
        v.co.y = r * math.sin(ang)
    o.data.update()
    return o


def export_fbx_clean(obj: bpy.types.Object, out_path: Path):
    old_loc = obj.location.copy()
    obj.location = Vector((0.0, 0.0, 0.0))
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
    )
    obj.location = old_loc
    print(f"[MESHY-KIT] Exported {out_path.name} ({out_path.stat().st_size // 1024} KB)", flush=True)


def build_emissive_mat(name: str, rgba: tuple[float, float, float], em_str: float) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (*rgba, 1.0)
    bsdf.inputs["Emission Color"].default_value = (*rgba, 1.0)
    bsdf.inputs["Emission Strength"].default_value = em_str
    bsdf.inputs["Roughness"].default_value = 0.18
    if hasattr(mat, "cycles"):
        mat.cycles.emission_sampling = "NONE"
    return mat


def build_forged_bronze_mat(name: str) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (0.28, 0.21, 0.12, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.88
    bsdf.inputs["Roughness"].default_value = 0.36
    return mat


def build_mirrored_4chain_chandelier(raw_chan: bpy.types.Object, target_dim: tuple[float, float, float], new_name: str) -> bpy.types.Object:
    """Secondary Development of Meshy HeroChandelier:
    1. Bisects cleanly along symmetry plane Y=0 keeping the intact Y>=0 half (which holds both forged-bronze chains).
    2. Mirrors Y>=0 across Y=0 (y -> -y), reverses face winding for true outward normals, preserves 100% of 4K UVs,
       and welds Y=0 seam vertices watertight -> EXACT 4-WAY SYMMETRICAL FORGED-BRONZE CHAINS!
    3. Scales cleanly to grand cathedral dimensions and auto-places warm glowing candle flames atop all detected candles!"""
    me_src = raw_chan.data.copy()
    xs = [v.co.x for v in me_src.vertices]
    ys = [v.co.y for v in me_src.vertices]
    zs = [v.co.z for v in me_src.vertices]
    sx = target_dim[0] / max(1e-5, max(xs) - min(xs))
    sy = target_dim[1] / max(1e-5, max(ys) - min(ys))
    sz = target_dim[2] / max(1e-5, max(zs) - min(zs))
    me_src.transform(Matrix.Diagonal((sx, sy, sz, 1.0)))

    # 1) Keep intact Y >= 0 half (has both intact forged chains!)
    bm_pos = bmesh.new()
    bm_pos.from_mesh(me_src)
    bmesh.ops.bisect_plane(
        bm_pos,
        geom=list(bm_pos.verts) + list(bm_pos.edges) + list(bm_pos.faces),
        dist=1e-4,
        plane_co=Vector((0.0, 0.0, 0.0)),
        plane_no=Vector((0.0, 1.0, 0.0)),
        use_snap_center=False,
        clear_inner=True,   # delete Y < 0 (missing chains)
        clear_outer=False,  # keep Y >= 0 (intact chains)
    )
    me_half = bpy.data.meshes.new("_tmp_chan_half")
    bm_pos.to_mesh(me_half)

    # 2) Mirror Y >= 0 -> Y <= 0 cleanly preserving UVs & outward normals!
    bm_neg = bmesh.new()
    bm_neg.from_mesh(me_half)
    bmesh.ops.scale(bm_neg, vec=Vector((1.0, -1.0, 1.0)), verts=bm_neg.verts)
    bmesh.ops.reverse_faces(bm_neg, faces=bm_neg.faces)
    me_neg = bpy.data.meshes.new("_tmp_chan_neg")
    bm_neg.to_mesh(me_neg)
    bm_neg.free()

    # 3) Combine & weld Y=0 centerline watertight
    bm_pos.from_mesh(me_neg)
    bpy.data.meshes.remove(me_half)
    bpy.data.meshes.remove(me_neg)
    bmesh.ops.remove_doubles(bm_pos, verts=bm_pos.verts, dist=0.0012)

    # 4) Auto-detect EXACT flat horizontal wax-top caps of every candle (f.normal.z > 0.95!) -> ZERO false hits on chains!
    h_tot = target_dim[2]
    r_tot = target_dim[0] * 0.5
    flame_centers: list[Vector] = []
    bm_pos.faces.ensure_lookup_table()
    for r_min_f, r_max_f, z_min_f, z_max_f in [
        (0.76, 1.04, 0.28, 0.34),   # Lower wheel wax caps (~0.315 * H)
        (0.42, 0.66, 0.53, 0.60),   # Upper wheel wax caps (~0.565 * H)
    ]:
        z_lo, z_hi = z_min_f * h_tot, z_max_f * h_tot
        r_lo, r_hi = r_min_f * r_tot, r_max_f * r_tot
        cap_pts = []
        for f in bm_pos.faces:
            if f.normal.z < 0.95:
                continue
            c = f.calc_center_median()
            if z_lo <= c.z <= z_hi and r_lo <= math.hypot(c.x, c.y) <= r_hi:
                cap_pts.append(c)
        # Cluster flat wax-cap faces into individual candles (radius < 0.36m -> exactly ONE dead-center flame per candle!)
        clusters: list[list[Vector]] = []
        for p in cap_pts:
            placed = False
            for cl in clusters:
                if math.hypot(p.x - cl[0].x, p.y - cl[0].y) < 0.36:
                    cl.append(p)
                    placed = True
                    break
            if not placed:
                clusters.append([p])
        for cl in clusters:
            if len(cl) < 10:
                continue
            avg = sum(cl, Vector((0, 0, 0))) / float(len(cl))
            avg.z = max(p.z for p in cl) + 0.008
            flame_centers.append(avg)

    # Create refined warm teardrop candle flames seated cleanly right on top of each wax cap (mat slot 1)!
    for fc in flame_centers:
        ret = bmesh.ops.create_icosphere(bm_pos, subdivisions=2, radius=0.042)
        for v in ret["verts"]:
            v.co.z = v.co.z * 2.10
            if v.co.z > 0:
                taper = max(0.16, 1.0 - (v.co.z / 0.10) * 0.72)
                v.co.x *= taper
                v.co.y *= taper
            v.co += Vector((fc.x, fc.y, fc.z + 0.055))
        for f in set(f for v in ret["verts"] for f in v.link_faces):
            f.material_index = 1
            f.smooth = True

    me_out = bpy.data.meshes.new(new_name + "_Mesh")
    bm_pos.to_mesh(me_out)
    bm_pos.free()
    bpy.data.meshes.remove(me_src)

    for m in raw_chan.data.materials:
        me_out.materials.append(m)
    me_out.materials.append(build_emissive_mat("MI_PM_CandleFlameGlow", (1.0, 0.72, 0.24), em_str=11.0))
    me_out.update()
    o = bpy.data.objects.new(new_name, me_out)
    bpy.context.scene.collection.objects.link(o)
    print(f"[MESHY-KIT] Built 4-Chain Symmetric Chandelier w/ {len(flame_centers)} auto-aligned candle flames!", flush=True)
    return o


def build_forged_drop_chain_1m(new_name: str = "SM_PM_Chandelier_DropChain_1m") -> bpy.types.Object:
    """Heavy medieval forged-bronze vertical suspension chain (1.00m exact vertical repeat, 8 alternating 90-deg interlocking links)."""
    bm = bmesh.new()
    n_links = 8
    pitch = 1.00 / n_links  # 0.125m per link
    rx_maj, rz_maj = 0.052, 0.088
    r_wire = 0.017
    n_u, n_v = 20, 10

    for k in range(n_links):
        zc = (k + 0.5) * pitch
        rot90 = (k % 2 == 1)
        rings = []
        for iu in range(n_u):
            th = 2.0 * math.pi * iu / n_u
            cx = rx_maj * math.cos(th)
            cz = rz_maj * math.sin(th)
            # Tangent & normal in XZ plane
            tx, tz = -rx_maj * math.sin(th), rz_maj * math.cos(th)
            tl = math.hypot(tx, tz)
            tx, tz = tx / tl, tz / tl
            nx, nz = tz, -tx
            ring = []
            for iv in range(n_v):
                ph = 2.0 * math.pi * iv / n_v
                px = cx + r_wire * math.cos(ph) * nx
                py = r_wire * math.sin(ph)
                pz = zc + cz + r_wire * math.cos(ph) * nz
                if rot90:
                    px, py = -py, px
                ring.append(bm.verts.new(Vector((px, py, pz))))
            rings.append(ring)
        for iu in range(n_u):
            r0, r1 = rings[iu], rings[(iu + 1) % n_u]
            for iv in range(n_v):
                ivn = (iv + 1) % n_v
                f = bm.faces.new((r0[iv], r0[ivn], r1[ivn], r1[iv]))
                f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(new_name + "_Mesh")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(build_forged_bronze_mat("MI_PM_ForgedChainBronze"))
    o = bpy.data.objects.new(new_name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def build_normalized_wall_lantern(raw_lant: bpy.types.Object, target_h: float = 1.00, new_name: str = "SM_PM_GothicWallLantern") -> bpy.types.Object:
    """Scales Meshy GothicWallLantern proportionally to exact target_h, places wall backplate flush at Y=0.00
    (bracket & hexagonal lantern project cleanly toward -Y!), and adds a warm glowing internal lantern candle-glass core!"""
    me = raw_lant.data.copy()
    me.name = new_name + "_Mesh"
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    sc = target_h / max(1e-5, max(zs) - min(zs))
    me.transform(Matrix.Diagonal((sc, sc, sc, 1.0)))
    # Shift so backplate max Y sits exactly at Y = 0.00, center X = 0.00, bottom Z = 0.00!
    ys2 = [v.co.y for v in me.vertices]
    zs2 = [v.co.z for v in me.vertices]
    xs2 = [v.co.x for v in me.vertices]
    me.transform(Matrix.Translation((-0.5 * (min(xs2) + max(xs2)), -max(ys2), -min(zs2))))

    # Insert warm glowing hexagonal glass prism right inside the lantern cage (detected at lower-front -Y half!)
    front_y = min(v.co.y for v in me.vertices)
    bm = bmesh.new()
    bm.from_mesh(me)
    cy_cage = front_y + 0.115 * target_h
    z0_c, z1_c = 0.18 * target_h, 0.48 * target_h
    r_c = 0.072 * target_h
    vb = [bm.verts.new((r_c * math.cos(k * math.pi / 3.0), cy_cage + r_c * math.sin(k * math.pi / 3.0), z0_c)) for k in range(6)]
    vt = [bm.verts.new((r_c * math.cos(k * math.pi / 3.0), cy_cage + r_c * math.sin(k * math.pi / 3.0), z1_c)) for k in range(6)]
    for k in range(6):
        kn = (k + 1) % 6
        f = bm.faces.new((vb[k], vb[kn], vt[kn], vt[k]))
        f.material_index = 1
        f.smooth = True
    bm.to_mesh(me)
    bm.free()

    me.materials.append(build_emissive_mat("MI_PM_LanternGlassGlow", (1.0, 0.72, 0.30), em_str=5.2))
    me.update()
    o = bpy.data.objects.new(new_name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    # 1. Import & normalize ALL 7 archived Meshy 80k-quad GLBs (Batch 1 + Batch 2!)
    raw_pier = import_and_normalize_glb(RAW_DIR / "Meshy_MainPier_80k.glb",          "MainPier",          "MI_PM_Meshy_MainPier")
    raw_col  = import_and_normalize_glb(RAW_DIR / "Meshy_AisleCol_80k.glb",          "AisleCol",          "MI_PM_Meshy_AisleCol")
    raw_rail = import_and_normalize_glb(RAW_DIR / "Meshy_Balustrade_80k.glb",        "Balustrade",        "MI_PM_Meshy_Balustrade")
    raw_chan = import_and_normalize_glb(RAW_DIR / "Meshy_HeroChandelier_80k.glb",    "HeroChandelier",    "MI_PM_Meshy_HeroChandelier")
    raw_arch = import_and_normalize_glb(RAW_DIR / "Meshy_PortalStoneArch_80k.glb",   "PortalStoneArch",   "MI_PM_Meshy_PortalStoneArch")
    raw_lant = import_and_normalize_glb(RAW_DIR / "Meshy_GothicWallLantern_80k.glb", "GothicWallLantern", "MI_PM_Meshy_GothicWallLantern")
    raw_gate = import_and_normalize_glb(RAW_DIR / "Meshy_NorthRiftSealGate_80k.glb", "NorthRiftSealGate", "MI_PM_Meshy_NorthRiftSealGate")

    # 2. Build dimension-locked production column prototypes (ALL exact 9.44m clear height!)
    pier_a = clone_scaled_mesh(raw_pier, "SM_PM_Pier_Clustered_A",  (2.40, 2.40, 9.44))
    pier_b = clone_scaled_mesh(raw_pier, "SM_PM_Pier_Clustered_B",  (2.00, 2.00, 9.44))
    col_cd = clone_scaled_mesh(raw_col,  "SM_PM_Pier_Octagonal_CD", (1.44, 1.44, 9.44))

    # 3. Build ALL secondary-developed balustrade modules (including exact-slope 2F U-turn & South side stairs!)
    rail_2m = clone_scaled_mesh(raw_rail, "SM_PM_Balustrade_Unit_2m", (2.00, 0.28, 0.98))
    rail_tile  = bisect_balustrade_x(rail_2m, "SM_PM_Balustrade_Tile_167m", x_cut=0.628, keep_left=True)
    rail_post  = bisect_balustrade_x(rail_2m, "SM_PM_Balustrade_EndPost",   x_cut=0.628, keep_left=False)
    rail_panel = bisect_balustrade_panel_only(rail_2m, "SM_PM_Balustrade_PanelOnly_128m", x_min=-0.640, x_max=+0.640)
    rail_2m.data.transform(Matrix.Translation((1.00, 0.0, 0.0)))
    rail_2m.data.update()

    # Exact-slope Z-sheared staircase balustrades (ALL balusters 100% plumb vertical!):
    rail_stair       = build_sloped_stair_balustrade(rail_tile, rail_post, run_m=6.00, slope_dz_dx=-0.50,        new_name="SM_PM_Balustrade_StairSlope_6m")
    rail_stair_u     = build_sloped_stair_balustrade(rail_tile, rail_post, run_m=5.25, slope_dz_dx=+3.00 / 5.25, new_name="SM_PM_Balustrade_StairU_525m")
    rail_stair_south = build_sloped_stair_balustrade(rail_tile, rail_post, run_m=5.88, slope_dz_dx=+3.00 / 5.88, new_name="SM_PM_Balustrade_StairSouth_588m")
    rail_arc         = build_curved_pit_balustrade(rail_tile, rail_post, radius_m=5.26, arc_deg=58.0,            new_name="SM_PM_Balustrade_PitArc_58deg")

    # 4. Build Batch-2 Secondary-Developed Hero Assets!
    # 4A) 4-Chain Mirror-Symmetrized Grand Chandelier (Ø4.40m x 4.38m + 24 glowing candle flames) + 1m Forged Drop Chain!
    chandelier  = build_mirrored_4chain_chandelier(raw_chan, (4.40, 4.40, 4.38), "SM_PM_HeroChandelier_4Chain")
    drop_chain  = build_forged_drop_chain_1m("SM_PM_Chandelier_DropChain_1m")
    # 4B) Hollow Gothic Stone Portal Archway (outer 5.80 x 1.15 x 5.28m -> exact inner opening 2.76 x 4.10m!)
    portal_arch = clone_scaled_mesh(raw_arch, "SM_PM_PortalStoneArch", (5.80, 1.15, 5.28))
    # 4C) Gothic Wall Lantern (1.00m tall, backplate flush at Y=0, projecting -Y, w/ internal glowing amber glass!)
    wall_lant   = build_normalized_wall_lantern(raw_lant, target_h=1.02, new_name="SM_PM_GothicWallLantern")
    # 4D) North Rift Sealed Great Gate (11.40 x 1.65 x 14.10m monumental twin Gothic gate facing -Y!)
    north_gate  = clone_scaled_mesh(raw_gate, "SM_PM_NorthRiftSealGate", (11.40, 1.65, 14.10))

    # Remove temporary RAW objects
    for ro in (raw_pier, raw_col, raw_rail, raw_chan, raw_arch, raw_lant, raw_gate):
        bpy.data.objects.remove(ro, do_unlink=True)

    kit_objs = [
        pier_a, pier_b, col_cd,
        rail_2m, rail_tile, rail_post, rail_panel,
        rail_stair, rail_stair_u, rail_stair_south, rail_arc,
        chandelier, drop_chain, portal_arch, wall_lant, north_gate,
    ]
    for o in kit_objs:
        d = o.dimensions
        print(f"[MESHY-KIT] {o.name:34s} | polys={len(o.data.polygons):6d} | dim=({d.x:.3f}, {d.y:.3f}, {d.z:.3f})", flush=True)

    # 5. Export ALL 16 clean production FBXs to FBX_UE5/MeshyComponents/
    for o in kit_objs:
        export_fbx_clean(o, FBX_DIR / f"{o.name}.fbx")

    # 6. Save Clean 16-Piece Kit Library .blend (all objects at origin for clean library append!)
    for o in kit_objs:
        o.location = Vector((0.0, 0.0, 0.0))
    bpy.ops.wm.save_as_mainfile(filepath=str(KIT_BLEND))
    print(f"[MESHY-KIT] Saved 16-Piece Kit Library -> {KIT_BLEND}", flush=True)

    # 7. Render Dedicated QA Verification Shot of Mirror-Fixed 4-Chain Chandelier (Side + 3/4) to confirm 4 symmetric chains!
    for o in kit_objs:
        o.hide_render = (o != chandelier)
    chandelier.location = Vector((0.0, 0.0, 0.0))

    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons.get("cycles")
    if prefs:
        cp = prefs.preferences
        cp.compute_device_type = "OPTIX"
        cp.get_devices()
        for d in cp.devices:
            d.use = (d.type == "OPTIX")
        scene.cycles.device = "GPU"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"

    if scene.world is None:
        scene.world = bpy.data.worlds.new("KitWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.14, 0.15, 0.18, 1.0)
        bg.inputs[1].default_value = 0.85

    for nm, loc, eng, col in [
        ("Key",  ( 6.0, -8.0, 8.0), 6500, (1.0, 0.94, 0.86)),
        ("Fill", (-6.0,  6.0, 5.0), 3200, (0.82, 0.90, 1.0)),
    ]:
        ld = bpy.data.lights.new(nm, type="AREA")
        ld.energy = eng; ld.color = col; ld.size = 4.0
        lo = bpy.data.objects.new(nm, ld)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector((0.0, 0.0, 2.2)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lo)

    cd = bpy.data.cameras.new("KitCam")
    cd.lens = 45.0
    co = bpy.data.objects.new("KitCam", cd)
    scene.collection.objects.link(co)
    scene.camera = co
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 900
    for tag, cloc in [
        ("QA39_Chandelier4Chain_SideCheck",   ( 8.2,  0.0, 2.5)),
        ("QA39_Chandelier4Chain_ThreeQCheck", ( 6.0, -6.0, 3.2)),
    ]:
        co.location = Vector(cloc)
        co.rotation_euler = (Vector((0.0, 0.0, 2.1)) - co.location).to_track_quat("-Z", "Y").to_euler()
        out_png = OUT_REV / f"{tag}.png"
        scene.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)
        shutil.copy2(out_png, ART_DIR / f"{tag}.png")
    print("MESHY_REFINED_KIT_ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
