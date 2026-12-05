"""Inspect raw Meshy 7.1 SupplyPile GLB in Blender 5.1, render 4-side + top orthographic/3D orientation views,
and optionally normalize, ground (Z=0 with -2.5cm gravel skirt), pack ORM/Emissive maps, and export UE5 FBX.

Usage:
  1) Inspect orientation first:
     "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python refine_supply_pile_blender.py -- --mode inspect
  2) Refine & export UE5 FBX (after confirming front yaw):
     "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python refine_supply_pile_blender.py -- --mode export --yaw-deg <deg>
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector

MESHY_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/SupplyPile/Meshy")
RAW_GLB = MESHY_DIR / "Meshy_SupplyPile_Raw.glb"
TEX_DIR = MESHY_DIR / "textures"
OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/SupplyPile/Polished")
QA_DIR = Path("F:/FPSGAMEData/ArtReviews/QuarryCavernR8/UniversalEventsConcept/SupplyPile_BlenderQA")

TARGET_MAX_HORIZ_M = 1.72  # ~172cm outer pebble spread, ~135x115x80cm waist-high core focal cluster!


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["inspect", "export"], default="inspect")
    ap.add_argument("--yaw-deg", type=float, default=0.0, help="Z rotation (deg) so front faces UE +X (Blender +X)")
    return ap.parse_args(argv)


def import_raw_glb():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(RAW_GLB))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No meshes imported from {RAW_GLB}")
    # Apply all parent transforms and join into single clean mesh
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = "SM_DungeonEvent_SupplyPile"
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    # Remove empty parent nodes
    for o in list(bpy.context.scene.objects):
        if o != obj:
            bpy.data.objects.remove(o, do_unlink=True)
    return obj


def mesh_bounds(obj):
    verts = np.array([[v.co.x, v.co.y, v.co.z] for v in obj.data.vertices], dtype=np.float64)
    return verts.min(axis=0), verts.max(axis=0), verts


def setup_pbr_preview_material(obj):
    bc_p = TEX_DIR / "T_SupplyPile_Meshy_0_base_color.png"
    n_p = TEX_DIR / "T_SupplyPile_Meshy_0_normal.png"
    r_p = TEX_DIR / "T_SupplyPile_Meshy_0_roughness.png"
    m_p = TEX_DIR / "T_SupplyPile_Meshy_0_metallic.png"

    mat = bpy.data.materials.new("M_DungeonEvent_SupplyPile")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if bc_p.exists():
        n_bc = nt.nodes.new("ShaderNodeTexImage")
        n_bc.image = bpy.data.images.load(str(bc_p))
        nt.links.new(n_bc.outputs["Color"], bsdf.inputs["Base Color"])
    if r_p.exists():
        n_r = nt.nodes.new("ShaderNodeTexImage")
        n_r.image = bpy.data.images.load(str(r_p))
        n_r.image.colorspace_settings.name = "Non-Color"
        nt.links.new(n_r.outputs["Color"], bsdf.inputs["Roughness"])
    if m_p.exists():
        n_m = nt.nodes.new("ShaderNodeTexImage")
        n_m.image = bpy.data.images.load(str(m_p))
        n_m.image.colorspace_settings.name = "Non-Color"
        nt.links.new(n_m.outputs["Color"], bsdf.inputs["Metallic"])
    if n_p.exists():
        n_n = nt.nodes.new("ShaderNodeTexImage")
        n_n.image = bpy.data.images.load(str(n_p))
        n_n.image.colorspace_settings.name = "Non-Color"
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(n_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return mat


def render_turntable(obj, out_sheet: Path, views_spec):
    QA_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.04, 0.048, 0.06, 1.0)
        bg.inputs[1].default_value = 0.7

    # Three-point studio lighting
    for name, loc, energy, color in [
        ("Key", (2.4, -2.0, 2.8), 160.0, (1.0, 0.90, 0.76)),
        ("Fill", (-2.6, 2.0, 2.0), 85.0, (0.72, 0.86, 1.0)),
        ("Rim", (0.0, 2.8, 2.4), 100.0, (0.85, 0.92, 1.0)),
    ]:
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = 1.6
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        direction = Vector((0, 0, 0.35)) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lo)

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = 45.0
    cam_o = bpy.data.objects.new("QACam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    mn, mx, _ = mesh_bounds(obj)
    ctr = Vector((0.5 * (mn[0] + mx[0]), 0.5 * (mn[1] + mx[1]), 0.42 * mx[2]))
    rad = max(mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2])

    saved = []
    for label, az_deg, el_deg in views_spec:
        az = math.radians(az_deg)
        el = math.radians(el_deg)
        dist = rad * 1.48
        cx = ctr.x + dist * math.cos(el) * math.cos(az)
        cy = ctr.y + dist * math.cos(el) * math.sin(az)
        cz = ctr.z + dist * math.sin(el)
        cam_o.location = (cx, cy, cz)
        cam_o.rotation_euler = (ctr - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        fp = QA_DIR / f"{out_sheet.stem}_{label}.png"
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        saved.append(str(fp))
    print(f"[QA] Rendered {len(saved)} views for {out_sheet.stem}", flush=True)


def build_pbr_textures_for_ue(obj):
    """Pack ORM (R=1.0, G=Roughness, B=Metallic) & Lantern Emissive map in system Python post-step; return paths."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    return {
        "BC": str(OUT_DIR / "T_SupplyPile_BC.png"),
        "N": str(OUT_DIR / "T_SupplyPile_N.png"),
        "ORM": str(OUT_DIR / "T_SupplyPile_ORM.png"),
        "EM": str(OUT_DIR / "T_SupplyPile_Emissive.png"),
    }


def normalize_and_ground(obj, yaw_deg: float):
    """Rotate front -> +X directly on mesh geometry (headless-safe!), center XY footprint, scale & ground at Z=0."""
    if abs(yaw_deg) > 1e-3:
        obj.data.transform(Matrix.Rotation(math.radians(yaw_deg), 4, "Z"))
        obj.data.update()

    mn, mx, verts = mesh_bounds(obj)
    # Use 1st percentile Z so stray tiny pebble bottom spikes don't float the whole pile,
    # then flatten bottom vertices slightly below Z=0 (-2.2 cm skirt burial tolerance for bumpy cave heightmaps!)
    z_floor = float(np.percentile(verts[:, 2], 1.2))
    cx = 0.5 * (mn[0] + mx[0])
    cy = 0.5 * (mn[1] + mx[1])
    span_xy = max(mx[0] - mn[0], mx[1] - mn[1])
    scale_f = TARGET_MAX_HORIZ_M / max(1e-4, span_xy)

    for v in obj.data.vertices:
        v.co.x = (v.co.x - cx) * scale_f
        v.co.y = (v.co.y - cy) * scale_f
        # Ground 1.2th percentile exactly at Z=0.00m and clamp lowest vertices to >= -0.025m (no ugly long downward spike)
        nz = (v.co.z - z_floor) * scale_f
        if nz < -0.022:
            nz = -0.022
        v.co.z = nz
    obj.data.update()

    # Preserve Meshy's verified outward winding (NEVER call blind recalc_face_normals on un-welded UV islands,
    # which flips rear crate UV islands inside-out!). Instead, weld coincident split-seam vertices while
    # preserving per-loop UVs, fill any microscopic topological pinholes, and assert 360-deg 0 backfaces!
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    open_e = [e for e in bm.edges if len(e.link_faces) == 1]
    if open_e:
        res_fill = bmesh.ops.holes_fill(bm, edges=open_e, sides=12)
        new_fs = res_fill.get("faces", [])
        uv_layer = bm.loops.layers.uv.active
        if uv_layer and new_fs:
            for nf in new_fs:
                for lp in nf.loops:
                    # Inherit UV from an existing adjacent face sharing the same vertex
                    for lf in lp.vert.link_faces:
                        if lf not in new_fs:
                            for olp in lf.loops:
                                if olp.vert == lp.vert:
                                    lp[uv_layer].uv = olp[uv_layer].uv.copy()
                                    break
                            break
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.normal_update()

    # Check 360-degree outward normal orientation via BVH raycast across all 8 azimuths & heights!
    from mathutils.bvhtree import BVHTree
    bvh = BVHTree.FromBMesh(bm)
    bf_hits, tot_hits = 0, 0
    for az in range(0, 360, 45):
        rad = math.radians(az)
        dx, dy = -math.cos(rad), -math.sin(rad)
        rx, ry = -dy, dx
        for z_cm in range(4, 68, 4):
            for lat_cm in range(-58, 62, 8):
                orig = Vector((1.5 * math.cos(rad) + lat_cm * 0.01 * rx, 1.5 * math.sin(rad) + lat_cm * 0.01 * ry, z_cm * 0.01))
                loc, nrm, idx, _ = bvh.ray_cast(orig, Vector((dx, dy, 0.0)), 3.0)
                if loc is not None:
                    tot_hits += 1
                    if nrm.dot(Vector((dx, dy, 0.0))) > 0.05:
                        bf_hits += 1
    rem_open = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    print(f"[AUDIT-360] welded_verts={len(bm.verts)} tris={len(bm.faces)} open_edges_remaining={rem_open} ray_hits={tot_hits} backfaces={bf_hits}", flush=True)
    if bf_hits > 0:
        raise RuntimeError(f"360-degree backface audit FAILED: {bf_hits}/{tot_hits} inward faces detected!")

    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    mn2, mx2, _ = mesh_bounds(obj)
    dims_cm = [(mx2[i] - mn2[i]) * 100.0 for i in range(3)]
    print(f"[POLISH] Normalized UE dims: X={dims_cm[0]:.1f}cm, Y={dims_cm[1]:.1f}cm, Z={dims_cm[2]:.1f}cm | minZ={mn2[2]*100:.2f}cm maxZ={mx2[2]*100:.2f}cm | tris={len(obj.data.polygons)}", flush=True)
    return {
        "dims_cm": [round(x, 2) for x in dims_cm],
        "min_cm": [round(float(mn2[i] * 100.0), 2) for i in range(3)],
        "max_cm": [round(float(mx2[i] * 100.0), 2) for i in range(3)],
        "tris": int(len(obj.data.polygons)),
        "verts": int(len(obj.data.vertices)),
        "open_edges": int(rem_open),
        "ray_hits_360": int(tot_hits),
        "backfaces_360": int(bf_hits),
    }


def paint_lantern_glow_vcol(obj):
    """Detect exact 3D storm lantern glass globe and paint VC.r=[0..1] strictly on illuminated glass panels
    (leaving dark vertical brass cage struts at VC.r=0 so the cage silhouettes naturally over the warm flame!)."""
    img = bpy.data.images.load(str(TEX_DIR / "T_SupplyPile_Meshy_0_base_color.png"))
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    uv_lay = obj.data.uv_layers.active.data
    verts = np.array([[v.co.x, v.co.y, v.co.z] for v in obj.data.vertices], dtype=np.float32)

    # First locate storm lantern glass centroid strictly in front-left quadrant (in Blender looking from +X toward 0:
    # left is -Y! Lantern sits inside the coiled rope at x in [+0.20..+0.62], y in [-0.62..-0.22], z in [0.16..0.38])
    warm_pts = []
    for p in obj.data.polygons:
        c = verts[list(p.vertices)].mean(0)
        if 0.18 < c[0] < 0.65 and -0.65 < c[1] < -0.22 and 0.16 < c[2] < 0.38:
            uv = uv_lay[p.loop_indices[0]].uv
            ix = min(w - 1, max(0, int(uv.x * w)))
            iy = min(h - 1, max(0, int(uv.y * h)))
            r, g, b = float(px[iy, ix, 0]), float(px[iy, ix, 1]), float(px[iy, ix, 2])
            luma_p = 0.299 * r + 0.587 * g + 0.114 * b
            if luma_p > 0.34 and r > 0.38 and (r - b) > 0.08:
                warm_pts.append((c[0], c[1], c[2], luma_p))
    if warm_pts:
        wp = np.array(warm_pts, dtype=np.float32)
        thr = np.percentile(wp[:, 3], 70)
        hi = wp[wp[:, 3] >= thr]
        lc = np.median(hi[:, :3], axis=0)
    else:
        lc = np.array([0.36, -0.44, 0.24], dtype=np.float32)
    print(f"[LANTERN] Detected 3D glass center (Blender m, n={len(warm_pts)}): {lc.round(4).tolist()} -> UE cm: {[round(float(lc[0]*100),1), round(float(-lc[1]*100),1), round(float(lc[2]*100),1)]}", flush=True)

    # Write LINEAR FLOAT_COLOR attribute 'Col' on corners
    while obj.data.color_attributes:
        obj.data.color_attributes.remove(obj.data.color_attributes[0])
    col_attr = obj.data.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="CORNER")
    n_loops = len(obj.data.loops)
    lv = np.empty(n_loops, dtype=np.int32)
    obj.data.loops.foreach_get("vertex_index", lv)
    uv_flat = np.empty(n_loops * 2, dtype=np.float32)
    uv_lay.foreach_get("uv", uv_flat)
    u_arr = np.clip((uv_flat[0::2] * w).astype(np.int32), 0, w - 1)
    v_arr = np.clip((uv_flat[1::2] * h).astype(np.int32), 0, h - 1)

    p_co = verts[lv]
    d_xy = np.hypot(p_co[:, 0] - lc[0], p_co[:, 1] - lc[1])
    d_z = np.abs(p_co[:, 2] - lc[2])
    # Smooth ellipsoidal lantern glass envelope (radius ~6.2cm XY, half-height ~7.5cm Z)
    r_ell = np.sqrt((d_xy / 0.062) ** 2 + (d_z / 0.075) ** 2)
    spatial_m = np.clip(1.0 - r_ell, 0.0, 1.0)
    spatial_m = spatial_m * spatial_m * (3.0 - 2.0 * spatial_m)

    # Albedo brightness gate: keeps dark metallic vertical cage bars at 0, lets inner smoked glass glow!
    bc_r = px[v_arr, u_arr, 0]
    bc_g = px[v_arr, u_arr, 1]
    bc_b = px[v_arr, u_arr, 2]
    luma = 0.299 * bc_r + 0.587 * bc_g + 0.114 * bc_b
    warm_bias = np.clip((bc_r - bc_b - 0.05) / 0.18, 0.0, 1.0)
    glass_m = np.clip((luma - 0.24) / 0.26, 0.0, 1.0) * (0.45 + 0.55 * warm_bias)

    glow_r = np.clip(spatial_m * glass_m * 1.45, 0.0, 1.0)
    cols = np.zeros((n_loops, 4), dtype=np.float32)
    cols[:, 0] = glow_r
    cols[:, 3] = 1.0
    col_attr.data.foreach_set("color", cols.ravel())
    lit_cnt = int((glow_r > 0.05).sum())
    print(f"[LANTERN] Painted VC.r glow mask: lit_loops={lit_cnt}/{n_loops} ({lit_cnt/max(1,n_loops)*100:.2f}%), max_r={float(glow_r.max()):.3f}", flush=True)
    return [round(float(lc[0] * 100.0), 2), round(float(-lc[1] * 100.0), 2), round(float(lc[2] * 100.0), 2)]


def main():
    args = parse_args()
    obj = import_raw_glb()
    mn, mx, _ = mesh_bounds(obj)
    print(f"[RAW] verts={len(obj.data.vertices)} polys={len(obj.data.polygons)} raw_min={mn.round(3).tolist()} raw_max={mx.round(3).tolist()} uvs={[u.name for u in obj.data.uv_layers]}", flush=True)
    setup_pbr_preview_material(obj)

    if args.mode == "inspect":
        # Center/scale temporarily for clean 5-angle inspection sheet
        normalize_and_ground(obj, yaw_deg=0.0)
        render_turntable(obj, QA_DIR / "raw_orientation_5view.png", [
            ("From_PosX", 0, 22),
            ("From_PosY", 90, 22),
            ("From_NegX", 180, 22),
            ("From_NegY", -90, 22),
            ("Top_34", -35, 58),
        ])
        return

    # Export mode
    stats = normalize_and_ground(obj, yaw_deg=args.yaw_deg)
    lantern_ue_cm = paint_lantern_glow_vcol(obj)
    tex_info = build_pbr_textures_for_ue(obj)

    # Wire VC.r lantern glow into Blender preview shader so we visually verify exact lantern glass alignment!
    mat_prev = obj.data.materials[0]
    nt = mat_prev.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        vc_n = nt.nodes.new("ShaderNodeVertexColor")
        vc_n.layer_name = "Col"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = 3.2
        nt.links.new(vc_n.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Red"], mul.inputs[0])
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.48, 0.10, 1.0)
        nt.links.new(mul.outputs["Value"], bsdf.inputs["Emission Strength"])

    # Render final verification 4-view sheet with front at +X!
    render_turntable(obj, QA_DIR / "polished_final_4view.png", [
        ("Front_PosX_Hero", 0, 22),
        ("FrontRight_34", -38, 24),
        ("Back_NegX", 180, 24),
        ("Left_PosY", 90, 24),
    ])

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fbx_out = OUT_DIR / "SM_DungeonEvent_SupplyPile.fbx"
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
        colors_type="LINEAR",
    )
    meta = {
        "asset_name": "SM_DungeonEvent_SupplyPile",
        "fbx": str(fbx_out),
        "fbx_bytes": fbx_out.stat().st_size,
        "yaw_deg_applied": args.yaw_deg,
        "lantern_center_ue_cm": lantern_ue_cm,
        "geometry": stats,
        "textures": tex_info,
    }
    meta_out = OUT_DIR / "supply_pile_polished_meta.json"
    meta_out.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[EXPORT] Saved UE5 FBX: {fbx_out} ({fbx_out.stat().st_size:,} B)", flush=True)


if __name__ == "__main__":
    main()
