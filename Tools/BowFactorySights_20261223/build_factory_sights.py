"""Build AAA 1x Factory Iron Sights with 2K baked Cycles PBR maps for:
  1) Hunter Longbow (`bow_dark`)      -> SM_DarkBow_HunterIronSight
     - Conformal teardrop dark-walnut + forged-bronze seat & twin 3-turn waxed-linen lashings
       fitted to all 4 shipped Dark Bow risers (Original/Swift/Heavy/Steady).
     - Swept double-rib bronze-wood cantilever bracket + knurled antique-brass windage dial.
     - Wide open dual-layer walnut & blackened-bronze hood (R_in=2.16cm, >90% clear view)
       with 3 ultra-slim blackened-steel pins (center warm amber-gold + 2 jade drop micro-dots).
     - Exact sight center: Blender (-3.500, +7.800, +16.500) -> UE (-3.500, -7.800, +16.500).

  2) Highland Longbow (`bow_woodsteel`) -> SM_WoodSteel_HighlandIronSight
     - Conformal forged-steel side saddle with recessed walnut inlay + 2 chamfered silver bolts
       fitted to the upper steel bolster (Z=14.9..20.2cm), identical across all 6 shipped risers
       (Original/Swift/Heavy/Steady/FarPeak/Cloudpiercer).
     - Skeletonized dual-spar steel cantilever arm + knurled brass elevation/windage drums.
     - Wide open forged-steel hood with brushed silver bevel rings (R_in=2.20cm, >91% clear view),
       micro horizon ticks, brass-bezel green spirit level, and 3 long-range pins
       (center emerald-green + 2 warm amber drop micro-dots).
     - Exact sight center: Blender (-0.400, +7.500, +17.600) -> UE (-0.400, -7.500, +17.600).

Outputs (per bow under F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BowFactorySights_20261223/):
  - Editable .blend master
  - Triangulated FBX with MikkTSpace tangents & clean UVs
  - 2K PBR PNGs: BaseColor (sRGB), NormalDX (DirectX -Y), ORM (R=AO, G=Roughness, B=Metallic)
  - 10-riser quantitative fit audit JSON
  - 1024x1024 Cycles renders for FramedBows workbench icons (Dark, WoodSteel, and Frontier!)
"""
import json
import math
from pathlib import Path
import numpy as np
import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


def save_rgb_png(arr_u8: np.ndarray, path: Path, is_srgb: bool = False):
    """Save HxWx3 or HxWx4 uint8 numpy array (top-down) as PNG via Blender's native image saver."""
    h, w, ch = arr_u8.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    f = arr_u8.astype(np.float32) / 255.0
    if is_srgb:
        # Blender's PNG writer applies linear->sRGB when view_settings / sRGB colorspace is used;
        # convert sRGB uint8 to linear float so Blender writes exact byte-accurate sRGB PNG!
        rgb_lin = np.where(f[:, :, :3] <= 0.04045, f[:, :, :3] / 12.92, np.power((f[:, :, :3] + 0.055) / 1.055, 2.4))
        rgba[:, :, :3] = rgb_lin
    else:
        rgba[:, :, :3] = f[:, :, :3]
    if ch == 4:
        rgba[:, :, 3] = f[:, :, 3]
    # Flip Y back to Blender bottom-up
    flat = rgba[::-1, :, :].reshape(-1)
    img = bpy.data.images.new(f"_tmp_{path.stem}", width=w, height=h, alpha=(ch == 4), float_buffer=False)
    img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    img.pixels.foreach_set(flat)
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    # Ensure raw save for Non-Color data maps (Normal/ORM) and clean Standard sRGB for BaseColor/Icons
    sc = bpy.context.scene
    prev_view = sc.view_settings.view_transform
    prev_fmt = sc.render.image_settings.color_mode
    sc.view_settings.view_transform = "Standard" if is_srgb else "Raw"
    sc.render.image_settings.color_mode = "RGBA" if ch == 4 else "RGB"
    img.save_render(str(path), scene=sc) if not is_srgb else img.save()
    sc.view_settings.view_transform = prev_view
    sc.render.image_settings.color_mode = prev_fmt
    bpy.data.images.remove(img)


def load_png_rgba_u8(path: Path) -> np.ndarray:
    """Load a PNG via Blender as top-down HxWx4 uint8 in sRGB byte space."""
    img = bpy.data.images.load(str(path), check_existing=False)
    img.colorspace_settings.name = "Non-Color"  # read raw encoded PNG bytes without gamma transform!
    w, h = img.size[0], img.size[1]
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    arr = buf.reshape((h, w, 4))[::-1, :, :]
    return np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8)

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROBE_DIR = ROOT / r"Work\BowFactorySights_20261223\Probe"
WORK_DIR = ROOT / r"Work\BowFactorySights_20261223"
SRC_OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BowFactorySights_20261223")
FRONTIER_SIGHT_FBX = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\FrontierBow_ApexBocek_20261222\Game_R1\Sight\SM_Frontier_ApexIronSight.fbx"
)
FRAME_PLATE = ROOT / r"SourceAssets\KukriRefinement20261027\StandardEmptyFrame.png"

for d in (WORK_DIR, SRC_OUT / "Dark" / "Textures", SRC_OUT / "WoodSteel" / "Textures", WORK_DIR / "Icons" / "Subjects", WORK_DIR / "Icons" / "Framed"):
    d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Mesh loading & BVHTree utilities
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.01


def load_fbx_bvh(fbx_path: Path):
    """Import an exported UE FBX into a fresh temp scene and return (verts, tris, BVHTree) in Blender cm."""
    clear_scene()
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    verts = []
    tris = []
    offset = 0
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        mesh = o.data
        mesh.calc_loop_triangles()
        M = o.matrix_world
        for v in mesh.vertices:
            verts.append(M @ v.co)
        for t in mesh.loop_triangles:
            tris.append((t.vertices[0] + offset, t.vertices[1] + offset, t.vertices[2] + offset))
        offset = len(verts)
    zspan = max(v.z for v in verts) - min(v.z for v in verts)
    if zspan < 5.0:
        verts = [v * 100.0 for v in verts]
    tree = BVHTree.FromPolygons(verts, tris, all_triangles=True)
    return verts, tris, tree


# ---------------------------------------------------------------------------
# BMesh procedural CAD helpers (with per-face ZoneID stored in VertexColor!)
# ---------------------------------------------------------------------------
def paint_faces(bm, faces, mat_idx, zone_rgba, col_layer):
    for f in faces:
        f.material_index = mat_idx
        f.smooth = True
        for loop in f.loops:
            loop[col_layer] = zone_rgba


def merge_sub(bm_dst, bm_src, mat_idx, zone_rgba, col_layer):
    vmap = {v: bm_dst.verts.new(v.co) for v in bm_src.verts}
    new_faces = []
    for f in bm_src.faces:
        try:
            nf = bm_dst.faces.new([vmap[v] for v in f.verts])
            new_faces.append(nf)
        except ValueError:
            pass
    bm_src.free()
    paint_faces(bm_dst, new_faces, mat_idx, zone_rgba, col_layer)
    return new_faces


def add_beveled_box(bm, center, size, mat_idx, zone_rgba, col_layer, rot_mat=None, bevel_w=0.05, segs=2):
    sub = bmesh.new()
    bmesh.ops.create_cube(sub, size=1.0)
    sx, sy, sz = size
    for v in sub.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    if bevel_w > 0:
        bmesh.ops.bevel(sub, geom=list(sub.edges), offset=bevel_w, segments=segs, affect="EDGES", clamp_overlap=True)
    M = Matrix.Translation(Vector(center))
    if rot_mat is not None:
        M = M @ rot_mat.to_4x4()
    bmesh.ops.transform(sub, matrix=M, verts=sub.verts)
    bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
    return merge_sub(bm, sub, mat_idx, zone_rgba, col_layer)


def add_cylinder(bm, p0, p1, r0, r1=None, segs=24, mat_idx=0, zone_rgba=(0, 0, 0, 1), col_layer=None, cap_bevel=0.0):
    if r1 is None:
        r1 = r0
    p0 = Vector(p0)
    p1 = Vector(p1)
    d = p1 - p0
    L = d.length
    if L < 1e-6:
        return []
    sub = bmesh.new()
    bmesh.ops.create_cone(sub, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=L)
    if cap_bevel > 0:
        cap_edges = [
            e for e in sub.edges
            if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4 and abs(abs(e.verts[0].co.z) - L * 0.5) < 1e-3
        ]
        if cap_edges:
            bmesh.ops.bevel(sub, geom=cap_edges, offset=cap_bevel, segments=2, affect="EDGES", clamp_overlap=True)
    z_axis = d.normalized()
    q = Vector((0, 0, 1)).rotation_difference(z_axis)
    M = Matrix.Translation((p0 + p1) * 0.5) @ q.to_matrix().to_4x4()
    bmesh.ops.transform(sub, matrix=M, verts=sub.verts)
    bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
    return merge_sub(bm, sub, mat_idx, zone_rgba, col_layer)


def add_sphere(bm, center, radius, mat_idx, zone_rgba, col_layer, u_segs=18, v_segs=12):
    sub = bmesh.new()
    bmesh.ops.create_uvsphere(sub, u_segments=u_segs, v_segments=v_segs, radius=radius)
    bmesh.ops.transform(sub, matrix=Matrix.Translation(Vector(center)), verts=sub.verts)
    bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
    return merge_sub(bm, sub, mat_idx, zone_rgba, col_layer)


def add_knurled_dial(bm, p0, p1, radius, teeth=22, tooth_depth=0.048, mat_idx=0, zone_rgba=(0, 0, 1, 1), col_layer=None):
    p0 = Vector(p0)
    p1 = Vector(p1)
    d = p1 - p0
    L = d.length
    sub = bmesh.new()
    n = teeth * 2
    # Add chamfered end rings so knurled drums look CNC-turned
    z_levels = [
        (-L * 0.50, radius * 0.86, False),
        (-L * 0.42, radius, True),
        (+L * 0.42, radius, True),
        (+L * 0.50, radius * 0.86, False),
    ]
    rings = []
    for z, rbase, knurl in z_levels:
        ring = []
        for i in range(n):
            ang = 2.0 * math.pi * i / n
            r = rbase + (tooth_depth if (knurl and i % 2 == 0) else 0.0)
            ring.append(sub.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
        rings.append(ring)
    for k in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            sub.faces.new((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]))
    sub.faces.new(list(reversed(rings[0])))
    sub.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
    z_axis = d.normalized()
    q = Vector((0, 0, 1)).rotation_difference(z_axis)
    M = Matrix.Translation((p0 + p1) * 0.5) @ q.to_matrix().to_4x4()
    bmesh.ops.transform(sub, matrix=M, verts=sub.verts)
    return merge_sub(bm, sub, mat_idx, zone_rgba, col_layer)


def add_swept_tube(bm, points, radii, segs=16, mat_idx=0, zone_rgba=(0, 0, 0, 1), col_layer=None, cap_ends=True):
    """Sweep a smooth circular or elliptical cross-section along 3D polyline points.
    radii can be float, list of floats, or list of (ry, rz) tuples."""
    pts = [Vector(p) for p in points]
    n_pts = len(pts)
    sub = bmesh.new()
    rings = []
    prev_n = None
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n_pts - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        if prev_n is None:
            up = Vector((0, 0, 1)) if abs(t.z) < 0.92 else Vector((1, 0, 0))
            n_vec = t.cross(up).normalized()
        else:
            # Parallel transport to prevent twist pinch
            n_vec = (prev_n - t * prev_n.dot(t)).normalized()
        b_vec = t.cross(n_vec).normalized()
        prev_n = n_vec

        r_item = radii[i] if isinstance(radii, list) else radii
        ra, rb = r_item if isinstance(r_item, tuple) else (r_item, r_item)
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            offset = n_vec * (ra * math.cos(ang)) + b_vec * (rb * math.sin(ang))
            ring.append(sub.verts.new(p + offset))
        rings.append(ring)

    for i in range(n_pts - 1):
        for s in range(segs):
            s2 = (s + 1) % segs
            sub.faces.new((rings[i][s], rings[i][s2], rings[i + 1][s2], rings[i + 1][s]))
    if cap_ends:
        sub.faces.new(list(reversed(rings[0])))
        sub.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
    return merge_sub(bm, sub, mat_idx, zone_rgba, col_layer)


def catmull_rom(ctrl, steps=10):
    q = [Vector(p) for p in ctrl]
    out = []
    for i in range(len(q) - 1):
        a, b, c, d = q[max(0, i - 1)], q[i], q[i + 1], q[min(len(q) - 1, i + 2)]
        for j in range(steps):
            t = j / steps
            p = 0.5 * (
                2 * b
                + (-a + c) * t
                + (2 * a - 5 * b + 4 * c - d) * t * t
                + (-a + 3 * b - 3 * c + d) * t * t * t
            )
            out.append(p)
    out.append(q[-1])
    return out


# ---------------------------------------------------------------------------
# Procedural multi-zone PBR shader & 2K Cycles texture baking
# ---------------------------------------------------------------------------
def build_zone_bake_material(name: str, zones: list):
    """Build a rich Cycles procedural PBR material blending up to 4 material zones via VertexColor 'ZoneMask':
    Zone 0 = (1,0,0) Red, Zone 1 = (0,1,0) Green, Zone 2 = (0,0,1) Blue, Zone 3 = (0,0,0) residual 1-(R+G+B).
    Each zone dict:
      base_a, base_b (RGB), rough_a, rough_b, metallic, noise_scale, noise_detail, stretch=(1,1,1), bump_strength
    Also multiplies crevice Cycles AO into BaseColor gently and builds full Roughness/Metallic/Normal outputs.
    Returns (material, bsdf, metal_out_socket) so we can bake BaseColor, Normal, AO, Roughness, Metallic cleanly!
    """
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    texcoord = nt.nodes.new("ShaderNodeTexCoord")
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "ZoneMask"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(vc.outputs["Color"], sep.inputs["Color"])

    # Zone 3 weight = max(0, 1 - R - G - B)
    add_rg = nt.nodes.new("ShaderNodeMath"); add_rg.operation = "ADD"
    nt.links.new(sep.outputs["Red"], add_rg.inputs[0])
    nt.links.new(sep.outputs["Green"], add_rg.inputs[1])
    add_rgb = nt.nodes.new("ShaderNodeMath"); add_rgb.operation = "ADD"
    nt.links.new(add_rg.outputs[0], add_rgb.inputs[0])
    nt.links.new(sep.outputs["Blue"], add_rgb.inputs[1])
    sub_w3 = nt.nodes.new("ShaderNodeMath"); sub_w3.operation = "SUBTRACT"; sub_w3.use_clamp = True
    sub_w3.inputs[0].default_value = 1.0
    nt.links.new(add_rgb.outputs[0], sub_w3.inputs[1])

    weights = [sep.outputs["Red"], sep.outputs["Green"], sep.outputs["Blue"], sub_w3.outputs[0]]

    # Subtle edge wear via Geometry Pointiness (adds crisp metallic/wood bevel glint!)
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    edge_ramp = nt.nodes.new("ShaderNodeMapRange")
    edge_ramp.clamp = True
    edge_ramp.inputs["From Min"].default_value = 0.515
    edge_ramp.inputs["From Max"].default_value = 0.585
    edge_ramp.inputs["To Min"].default_value = 0.0
    edge_ramp.inputs["To Max"].default_value = 1.0
    nt.links.new(geom.outputs["Pointiness"], edge_ramp.inputs["Value"])

    # Cycles AO node for subtle base-color crevice darkening
    ao_node = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_node.samples = 16
    ao_node.inputs["Distance"].default_value = 1.4

    zone_cols, zone_rghs, zone_mets, zone_heights = [], [], [], []
    for idx, z in enumerate(zones):
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = z["stretch"]
        nt.links.new(texcoord.outputs["Object"], mapping.inputs["Vector"])

        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = z["noise_scale"]
        noise.inputs["Detail"].default_value = z["noise_detail"]
        noise.inputs["Roughness"].default_value = z.get("noise_rough", 0.62)
        noise.inputs["Distortion"].default_value = z.get("distortion", 0.25)
        nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])

        # Fine micro-grain layer
        micro = nt.nodes.new("ShaderNodeTexNoise")
        micro.inputs["Scale"].default_value = z["noise_scale"] * 4.5
        micro.inputs["Detail"].default_value = 6.0
        micro.inputs["Roughness"].default_value = 0.65
        nt.links.new(mapping.outputs["Vector"], micro.inputs["Vector"])

        blend_n = nt.nodes.new("ShaderNodeMath"); blend_n.operation = "MULTIPLY_ADD"
        blend_n.inputs[1].default_value = 0.35
        nt.links.new(micro.outputs["Fac"], blend_n.inputs[0])
        nt.links.new(noise.outputs["Fac"], blend_n.inputs[2])

        # Base color mix between base_a and base_b
        mix_col = nt.nodes.new("ShaderNodeMix"); mix_col.data_type = "RGBA"
        mix_col.inputs["A"].default_value = (*z["base_a"], 1.0)
        mix_col.inputs["B"].default_value = (*z["base_b"], 1.0)
        nt.links.new(noise.outputs["Fac"], mix_col.inputs["Factor"])

        # Slight edge-wear lift
        if z.get("edge_col"):
            edge_mix = nt.nodes.new("ShaderNodeMix"); edge_mix.data_type = "RGBA"
            edge_mix.inputs["B"].default_value = (*z["edge_col"], 1.0)
            edge_mul = nt.nodes.new("ShaderNodeMath"); edge_mul.operation = "MULTIPLY"
            edge_mul.inputs[1].default_value = z.get("edge_strength", 0.35)
            nt.links.new(edge_ramp.outputs["Result"], edge_mul.inputs[0])
            nt.links.new(edge_mul.outputs[0], edge_mix.inputs["Factor"])
            nt.links.new(mix_col.outputs["Result"], edge_mix.inputs["A"])
            col_out = edge_mix.outputs["Result"]
        else:
            col_out = mix_col.outputs["Result"]

        # Roughness range
        rgh_map = nt.nodes.new("ShaderNodeMapRange"); rgh_map.clamp = True
        rgh_map.inputs["From Min"].default_value = 0.25
        rgh_map.inputs["From Max"].default_value = 0.80
        rgh_map.inputs["To Min"].default_value = z["rough_a"]
        rgh_map.inputs["To Max"].default_value = z["rough_b"]
        nt.links.new(noise.outputs["Fac"], rgh_map.inputs["Value"])

        met_val = nt.nodes.new("ShaderNodeValue")
        met_val.outputs[0].default_value = z["metallic"]

        # Bump height scaled by zone bump strength
        h_mul = nt.nodes.new("ShaderNodeMath"); h_mul.operation = "MULTIPLY"
        h_mul.inputs[1].default_value = z["bump_strength"]
        nt.links.new(blend_n.outputs[0], h_mul.inputs[0])

        zone_cols.append(col_out)
        zone_rghs.append(rgh_map.outputs["Result"])
        zone_mets.append(met_val.outputs[0])
        zone_heights.append(h_mul.outputs[0])

    # Weighted sum across 4 zones
    def combine_scalar(socks):
        acc = None
        for w, s in zip(weights, socks):
            p = nt.nodes.new("ShaderNodeMath"); p.operation = "MULTIPLY"
            nt.links.new(w, p.inputs[0]); nt.links.new(s, p.inputs[1])
            if acc is None:
                acc = p.outputs[0]
            else:
                a = nt.nodes.new("ShaderNodeMath"); a.operation = "ADD"
                nt.links.new(acc, a.inputs[0]); nt.links.new(p.outputs[0], a.inputs[1])
                acc = a.outputs[0]
        return acc

    def combine_color(socks):
        # Mix chain: start with zone3, then blend zone2, zone1, zone0 by their weights
        acc = socks[3]
        for k in (2, 1, 0):
            mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.clamp_factor = True
            nt.links.new(weights[k], mx.inputs["Factor"])
            nt.links.new(acc, mx.inputs["A"])
            nt.links.new(socks[k], mx.inputs["B"])
            acc = mx.outputs["Result"]
        return acc

    final_col = combine_color(zone_cols)
    final_rgh = combine_scalar(zone_rghs)
    final_met = combine_scalar(zone_mets)
    final_h = combine_scalar(zone_heights)

    # Gentle crevice AO tint into BaseColor (keep 0.72..1.0 so it never crushes blacks!)
    ao_lift = nt.nodes.new("ShaderNodeMapRange"); ao_lift.clamp = True
    ao_lift.inputs["From Min"].default_value = 0.0
    ao_lift.inputs["From Max"].default_value = 1.0
    ao_lift.inputs["To Min"].default_value = 0.68
    ao_lift.inputs["To Max"].default_value = 1.0
    nt.links.new(ao_node.outputs["AO"], ao_lift.inputs["Value"])

    col_ao = nt.nodes.new("ShaderNodeMix"); col_ao.data_type = "RGBA"; col_ao.blend_type = "MULTIPLY"
    col_ao.inputs["Factor"].default_value = 1.0
    nt.links.new(final_col, col_ao.inputs["A"])
    nt.links.new(ao_lift.outputs["Result"], col_ao.inputs["B"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.035
    nt.links.new(final_h, bump.inputs["Height"])

    nt.links.new(col_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(final_rgh, bsdf.inputs["Roughness"])
    nt.links.new(final_met, bsdf.inputs["Metallic"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m, bsdf, final_met, col_ao.outputs["Result"], final_rgh


def build_emissive_mat(name: str, base_rgb, emis_rgb, strength: float, roughness: float = 0.14):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*base_rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Emission Color"].default_value = (*emis_rgb, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m


def bake_2k_pbr(obj, body_mat, met_socket, col_socket, rgh_socket, out_dir: Path, prefix: str, res: int = 2048):
    """Bake crisp 2K BaseColor, NormalDX, and ORM (R=AO, G=Roughness, B=Metallic) using Cycles CPU."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 16
    sc.cycles.use_denoising = False
    sc.render.bake.margin = 12
    sc.render.bake.use_clear = True
    sc.render.bake.use_selected_to_active = False

    # Select only our sight mesh (body faces use material index 0)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    nt = body_mat.node_tree
    out_node = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.select = True
    nt.nodes.active = tex_node

    def make_img(tag, colorspace="Non-Color"):
        img = bpy.data.images.new(f"{prefix}_{tag}", width=res, height=res, alpha=False, float_buffer=(colorspace == "Non-Color"))
        img.colorspace_settings.name = colorspace
        return img

    def img_to_np(img):
        arr = np.empty(res * res * 4, dtype=np.float32)
        img.pixels.foreach_get(arr)
        return arr.reshape((res, res, 4))[::-1, :, :]  # flip Y for PIL top-down

    # Helper: temporarily wire an Emission shader to bake pure exact data (zero lighting dependence)
    emit_node = nt.nodes.new("ShaderNodeEmission")

    # 1) BaseColor (exact albedo + gentle crevice AO, baked in 32-bit float LINEAR -> single sRGB encode!)
    img_bc = make_img("BaseColor", "Non-Color")  # float_buffer=True -> strict linear scene-referred floats!
    tex_node.image = img_bc
    nt.links.new(col_socket, emit_node.inputs["Color"])
    nt.links.new(emit_node.outputs["Emission"], out_node.inputs["Surface"])
    bpy.ops.object.bake(type="EMIT")
    bc_arr = np.clip(img_to_np(img_bc)[:, :, :3], 0.0, 1.0)
    srgb = np.where(bc_arr <= 0.0031308, bc_arr * 12.92, 1.055 * np.power(np.maximum(bc_arr, 1e-8), 1.0 / 2.4) - 0.055)
    bc_u8 = np.clip(np.round(srgb * 255.0), 0, 255).astype(np.uint8)
    # Print non-black mean sRGB to verify rich dark PBR values (no double-gamma!)
    mask = (bc_u8.sum(axis=-1) > 12)
    mean_rgb = bc_u8[mask].mean(axis=0).tolist() if mask.any() else [0, 0, 0]
    print(f"  BAKE_BC_MEAN {prefix}: sRGB={[round(x, 1) for x in mean_rgb]}")
    bc_path = out_dir / f"{prefix}_BaseColor_2K.png"
    save_rgb_png(bc_u8, bc_path, is_srgb=False)  # srgb bytes written verbatim with Raw view_transform!

    # 2) Roughness (EMIT exact scalar)
    img_rgh = make_img("Roughness", "Non-Color")
    tex_node.image = img_rgh
    nt.links.new(rgh_socket, emit_node.inputs["Color"])
    nt.links.new(emit_node.outputs["Emission"], out_node.inputs["Surface"])
    bpy.ops.object.bake(type="EMIT")
    rgh_f = np.clip(img_to_np(img_rgh)[:, :, 0], 0.04, 1.0)

    # 3) Metallic (EMIT exact scalar)
    img_met = make_img("Metallic", "Non-Color")
    tex_node.image = img_met
    nt.links.new(met_socket, emit_node.inputs["Color"])
    nt.links.new(emit_node.outputs["Emission"], out_node.inputs["Surface"])
    bpy.ops.object.bake(type="EMIT")
    met_f = np.clip(img_to_np(img_met)[:, :, 0], 0.0, 1.0)

    # Restore BSDF for AO & Normal passes
    nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    # 4) Cycles AO pass
    img_ao = make_img("AO", "Non-Color")
    tex_node.image = img_ao
    bpy.ops.object.bake(type="AO")
    ao_f = np.clip(img_to_np(img_ao)[:, :, 0], 0.0, 1.0)

    # Pack ORM (R=AO, G=Roughness, B=Metallic)
    orm_u8 = np.stack([
        np.clip(np.round(ao_f * 255.0), 0, 255),
        np.clip(np.round(rgh_f * 255.0), 0, 255),
        np.clip(np.round(met_f * 255.0), 0, 255),
    ], axis=-1).astype(np.uint8)
    orm_path = out_dir / f"{prefix}_ORM_2K.png"
    save_rgb_png(orm_u8, orm_path, is_srgb=False)

    # 5) Tangent-space Normal (DirectX -Y directly for UE!)
    img_nrm = make_img("Normal", "Non-Color")
    tex_node.image = img_nrm
    sc.render.bake.normal_space = "TANGENT"
    sc.render.bake.normal_r = "POS_X"
    sc.render.bake.normal_g = "NEG_Y"
    sc.render.bake.normal_b = "POS_Z"
    bpy.ops.object.bake(type="NORMAL")
    nrm_f = np.clip(img_to_np(img_nrm)[:, :, :3], 0.0, 1.0)
    nrm_u8 = np.clip(np.round(nrm_f * 255.0), 0, 255).astype(np.uint8)
    nrm_path = out_dir / f"{prefix}_NormalDX_2K.png"
    save_rgb_png(nrm_u8, nrm_path, is_srgb=False)

    # Clean up temporary bake nodes & rewire Body material cleanly to the baked 2K textures for .blend preview
    nt.nodes.remove(emit_node)
    nt.nodes.remove(tex_node)
    return {"basecolor": str(bc_path), "normal": str(nrm_path), "orm": str(orm_path)}


def rewire_material_to_baked_textures(mat, tex_paths: dict):
    """Replace procedural bake graph with clean image-texture PBR graph in saved editable .blend."""
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(tex_paths["basecolor"])
    t_bc.image.colorspace_settings.name = "sRGB"
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(tex_paths["orm"])
    t_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    t_nrm.image = bpy.data.images.load(tex_paths["normal"])
    t_nrm.image.colorspace_settings.name = "Non-Color"
    # Invert G back for Blender OpenGL viewport preview
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(t_nrm.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs[0], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(comb_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])


# ---------------------------------------------------------------------------
# 1) HUNTER LONGBOW (`bow_dark`) — SM_DarkBow_HunterIronSight
# ---------------------------------------------------------------------------
def build_dark_bow_sight():
    print("[1/2] Building Hunter Longbow 1x Factory Sight (SM_DarkBow_HunterIronSight)...")
    # Load real UE Dark Bow riser BVH (all 4 risers identical at Z=13.5..19.0)
    _, _, riser_bvh = load_fbx_bvh(PROBE_DIR / "dark_riser_original.fbx")

    # Sight aperture center in Blender cm (+X fwd, +Y left, +Z up) -> UE (-3.500, -7.800, +16.500)
    CX, CY, CZ = -3.500, 7.800, 16.500
    R_IN = 2.16
    R_OUT = 2.52
    SEAT_Z = (13.75, 18.70)
    BINDINGS_Z = (14.32, 18.02)

    # Zone encoding in ZoneMask RGB:
    Z_WALNUT = (1.0, 0.0, 0.0, 1.0)    # Zone 0: Aged dark hunter walnut
    Z_BRONZE = (0.0, 1.0, 0.0, 1.0)    # Zone 1: Forged blackened antique bronze
    Z_BRASS  = (0.0, 0.0, 1.0, 1.0)    # Zone 2: Warm knurled aged brass
    Z_LINEN  = (0.0, 0.0, 0.0, 1.0)    # Zone 3: Waxed hunter linen cord

    clear_scene()
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("ZoneMask")

    def surface_left(x, z):
        # Raycast from +Y toward -Y onto left face of Dark Bow riser
        p, n, _, _ = riser_bvh.ray_cast(Vector((x, 12.0, z)), Vector((0.0, -1.0, 0.0)), 24.0)
        if p is None:
            raise RuntimeError(f"Dark riser left surface miss at ({x:.2f}, {z:.2f})")
        return p, n

    def seat_half_w(t):
        return 0.10 + 1.02 * (math.sin(math.pi * t) ** 0.65) * (1.18 - 0.40 * t)

    def seat_thick(x, z):
        t = (z - SEAT_Z[0]) / (SEAT_Z[1] - SEAT_Z[0])
        if not 0.0 <= t <= 1.0:
            return 0.0
        half = seat_half_w(t)
        s = (x + 0.65) / half
        if abs(s) > 1.0:
            return 0.0
        th = 0.08 + 0.50 * (math.sin(math.pi * t) ** 0.78) * (math.cos(s * math.pi * 0.5) ** 0.72)
        groove = sum(0.085 * math.exp(-((z - c) / 0.17) ** 6) for c in BINDINGS_Z)
        return max(0.06, th - groove * (math.cos(s * math.pi * 0.5) ** 0.75))

    # A. Conformal teardrop dark-walnut mounting seat (embedded 0.025cm into riser surface for 0.00mm gap)
    nz, nx = 44, 17
    sub = bmesh.new()
    inner_grid, outer_grid = [], []
    for iz in range(nz):
        t = iz / (nz - 1)
        z = SEAT_Z[0] + (SEAT_Z[1] - SEAT_Z[0]) * t
        half = seat_half_w(t)
        ri, ro = [], []
        for ix in range(nx):
            u = ix / (nx - 1) * 2.0 - 1.0
            x = -0.65 + u * half
            p, _ = surface_left(x, z)
            th = seat_thick(x, z)
            ri.append(sub.verts.new(Vector((p.x, p.y - 0.03, p.z))))
            ro.append(sub.verts.new(Vector((p.x, p.y + th, p.z))))
        inner_grid.append(ri)
        outer_grid.append(ro)
    for iz in range(nz - 1):
        for ix in range(nx - 1):
            sub.faces.new((outer_grid[iz][ix], outer_grid[iz][ix + 1], outer_grid[iz + 1][ix + 1], outer_grid[iz + 1][ix]))
            sub.faces.new((inner_grid[iz][ix], inner_grid[iz + 1][ix], inner_grid[iz + 1][ix + 1], inner_grid[iz][ix + 1]))
    # Stitch perimeter edges
    for ix in range(nx - 1):
        sub.faces.new((inner_grid[0][ix], inner_grid[0][ix + 1], outer_grid[0][ix + 1], outer_grid[0][ix]))
        sub.faces.new((outer_grid[-1][ix], outer_grid[-1][ix + 1], inner_grid[-1][ix + 1], inner_grid[-1][ix]))
    for iz in range(nz - 1):
        sub.faces.new((inner_grid[iz][0], outer_grid[iz][0], outer_grid[iz + 1][0], inner_grid[iz + 1][0]))
        sub.faces.new((outer_grid[iz][-1], inner_grid[iz][-1], inner_grid[iz + 1][-1], outer_grid[iz + 1][-1]))
    bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
    merge_sub(bm, sub, 0, Z_WALNUT, col_layer)

    # B. Twin 3-turn waxed-linen lashings wrapping 360° around riser & seated in grooves
    for zc in BINDINGS_Z:
        pts = []
        n_steps = 120
        for i in range(n_steps + 1):
            t = i / n_steps
            ang = math.tau * 3.0 * t
            zz = zc + (t - 0.5) * 0.25
            radial = Vector((math.cos(ang), math.sin(ang), 0.0))
            center = Vector((-0.70, 0.0, zz))
            hit, _, _, _ = riser_bvh.ray_cast(center + radial * 12.0, -radial, 24.0)
            if hit is None:
                continue
            if hit.y > 0.0:
                hit.y += seat_thick(hit.x, hit.z) * min(1.0, radial.y * 1.45)
            pts.append(hit + radial * 0.048)
        add_swept_tube(bm, pts, 0.056, segs=8, mat_idx=0, zone_rgba=Z_LINEN, col_layer=col_layer, cap_ends=True)

    # C. Forged-bronze central escutcheon plate + 2 countersunk brass rivets on the walnut seat
    p_root, _ = surface_left(-0.65, 16.15)
    root_y = p_root.y + seat_thick(-0.65, 16.15)
    add_beveled_box(bm, (-0.68, root_y + 0.08, 16.15), (1.35, 0.34, 2.35), 0, Z_BRONZE, col_layer, bevel_w=0.07, segs=2)
    for dz in (-0.82, +0.82):
        add_cylinder(bm, (-0.68, root_y + 0.14, 16.15 + dz), (-0.68, root_y + 0.32, 16.15 + dz),
                     0.15, 0.14, segs=16, mat_idx=0, zone_rgba=Z_BRASS, col_layer=col_layer, cap_bevel=0.03)

    # D. Swept double-rib forged-bronze cantilever bracket arm (sturdy, graceful hunter curve)
    # Upper & lower swept ribs from seat escutcheon to sight ring right boss (Y = CY - R_OUT + 0.08 = 5.36)
    arm_y0 = root_y + 0.16
    arm_y1 = CY - R_OUT + 0.14
    upper_ctrl = [
        (-0.55, arm_y0, 16.65),
        (-1.45, arm_y0 + (arm_y1 - arm_y0) * 0.36, 17.02),
        (-2.65, arm_y0 + (arm_y1 - arm_y0) * 0.72, 17.08),
        (CX + 0.05, arm_y1, CZ + 0.42),
    ]
    lower_ctrl = [
        (-0.55, arm_y0, 15.65),
        (-1.45, arm_y0 + (arm_y1 - arm_y0) * 0.36, 15.62),
        (-2.65, arm_y0 + (arm_y1 - arm_y0) * 0.72, 15.86),
        (CX + 0.05, arm_y1, CZ - 0.42),
    ]
    add_swept_tube(bm, catmull_rom(upper_ctrl, 8), (0.16, 0.13), segs=14, mat_idx=0, zone_rgba=Z_BRONZE, col_layer=col_layer)
    add_swept_tube(bm, catmull_rom(lower_ctrl, 8), (0.16, 0.13), segs=14, mat_idx=0, zone_rgba=Z_BRONZE, col_layer=col_layer)

    # Cross-brace gusset & machined windage bridge block at midpoint of cantilever
    mid_x, mid_y, mid_z = -2.25, arm_y0 + (arm_y1 - arm_y0) * 0.58, 16.46
    add_beveled_box(bm, (mid_x, mid_y, mid_z), (0.68, 0.72, 1.24), 0, Z_BRONZE, col_layer, bevel_w=0.06)
    # Knurled antique-brass elevation micro-dial on top of bridge + windage thumb-knob on front
    add_cylinder(bm, (mid_x, mid_y, mid_z + 0.52), (mid_x, mid_y, mid_z + 0.74), 0.16, 0.16, 16, 0, Z_BRONZE, col_layer)
    add_knurled_dial(bm, (mid_x, mid_y, mid_z + 0.72), (mid_x, mid_y, mid_z + 1.18), 0.30, teeth=20, tooth_depth=0.04,
                     mat_idx=0, zone_rgba=Z_BRASS, col_layer=col_layer)
    add_knurled_dial(bm, (mid_x + 0.30, mid_y, mid_z), (mid_x + 0.66, mid_y, mid_z), 0.24, teeth=18, tooth_depth=0.035,
                     mat_idx=0, zone_rgba=Z_BRASS, col_layer=col_layer)
    # Ring mount lug where arm joins hood at 3 o'clock (Y = CY - R_OUT)
    add_beveled_box(bm, (CX + 0.02, CY - R_OUT + 0.04, CZ), (1.15, 0.52, 1.18), 0, Z_BRONZE, col_layer, bevel_w=0.06)

    # E. Wide Open Dual-Layer Wood & Forged-Bronze Sight Hood (R_in=2.16cm, R_out=2.52cm)
    N = 48
    # Inner forged-bronze thin anti-glare liner + front/rear chamfer lips
    stations_bronze = [
        (-0.98, R_IN + 0.05, R_OUT - 0.10),
        (-0.84, R_IN,        R_OUT - 0.02),
        (-0.55, R_IN,        R_OUT - 0.06),
        (+0.55, R_IN,        R_OUT - 0.06),
        (+0.86, R_IN,        R_OUT - 0.02),
        (+1.02, R_IN + 0.06, R_OUT - 0.11),
    ]
    prof = [(x, ro, True) for x, _, ro in stations_bronze] + [(x, ri, False) for x, ri, _ in reversed(stations_bronze)]
    sub = bmesh.new()
    rings = []
    for x_off, rad, is_out in prof:
        ring = []
        for i in range(N):
            th = math.tau * i / N
            x_eff = x_off
            # Subtle hunter visor peak at top (+X around 12 o'clock)
            if x_off > 0.5 and math.sin(th) > 0.25:
                x_eff += 0.34 * ((math.sin(th) - 0.25) / 0.75) ** 1.4
            ring.append(sub.verts.new((CX + x_eff, CY + rad * math.cos(th), CZ + rad * math.sin(th))))
        rings.append(ring)
    M_p = len(prof)
    for p in range(M_p):
        p2 = (p + 1) % M_p
        for i in range(N):
            i2 = (i + 1) % N
            sub.faces.new((rings[p][i], rings[p][i2], rings[p2][i2], rings[p2][i]))
    bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
    merge_sub(bm, sub, 0, Z_BRONZE, col_layer)

    # Sculpted dark walnut inlaid outer collar band wrapped cleanly around mid-body (X in [-0.56, +0.56])
    collar_prof = [
        (-0.56, R_OUT - 0.09),
        (-0.46, R_OUT + 0.05),
        ( 0.00, R_OUT + 0.09),
        (+0.46, R_OUT + 0.05),
        (+0.56, R_OUT - 0.09),
    ]
    sub_w = bmesh.new()
    wrings = []
    for x_off, rad in collar_prof:
        ring = []
        for i in range(N):
            th = math.tau * i / N
            # Slightly proud around top/left/bottom, tapered seamlessly into right bronze lug
            rad_eff = rad + (0.02 if math.cos(th) < 0.7 else -0.05)
            ring.append(sub_w.verts.new((CX + x_off, CY + rad_eff * math.cos(th), CZ + rad_eff * math.sin(th))))
        wrings.append(ring)
    for p in range(len(collar_prof) - 1):
        for i in range(N):
            i2 = (i + 1) % N
            sub_w.faces.new((wrings[p][i], wrings[p][i2], wrings[p + 1][i2], wrings[p + 1][i]))
    bmesh.ops.recalc_face_normals(sub_w, faces=sub_w.faces)
    merge_sub(bm, sub_w, 0, Z_WALNUT, col_layer)

    # Subtle cardinal index ticks (12 / 6 / 9 o'clock) on inner rim for instant cant awareness
    for ang_deg, length in [(90, 0.22), (270, 0.22), (0, 0.26)]:  # 0 deg is +Y (left 9 o'clock in rear view!)
        th = math.radians(ang_deg)
        p_out = Vector((CX, CY + (R_IN + 0.03) * math.cos(th), CZ + (R_IN + 0.03) * math.sin(th)))
        p_in  = Vector((CX, CY + (R_IN - length) * math.cos(th), CZ + (R_IN - length) * math.sin(th)))
        add_cylinder(bm, p_out, p_in, 0.038, 0.024, segs=10, mat_idx=0, zone_rgba=Z_BRASS, col_layer=col_layer)

    # F. 3 Precision Fiber-Optic Aiming Pins (entering from 3 o'clock = -Y side of ring = CY - R_IN)
    # Right-side internal pin rail clamp
    add_beveled_box(bm, (CX, CY - R_IN + 0.06, CZ - 0.54), (0.36, 0.16, 1.56), 0, Z_BRONZE, col_layer, bevel_w=0.025)
    pins = [
        (0.00, 1, 0.088, 0.034),   # Main center pin (exact CX, CY, CZ -> warm amber-gold)
        (-0.56, 2, 0.062, 0.026),  # Mid-range drop pin (jade)
        (-1.12, 2, 0.062, 0.026),  # Long-range drop pin (jade)
    ]
    for dz, mat_i, bead_r, stalk_r in pins:
        z_pin = CZ + dz
        # Ultra-slim blackened bronze pin stalk
        add_cylinder(bm, (CX, CY - R_IN + 0.02, z_pin), (CX, CY - bead_r * 0.65, z_pin),
                     stalk_r * 1.15, stalk_r, segs=12, mat_idx=0, zone_rgba=Z_BRONZE, col_layer=col_layer)
        # Tiny brass ferrule collar behind bead
        add_cylinder(bm, (CX, CY - bead_r * 1.6, z_pin), (CX, CY - bead_r * 0.55, z_pin),
                     bead_r * 0.62, bead_r * 0.62, segs=12, mat_idx=0, zone_rgba=Z_BRASS, col_layer=col_layer)
        # Glowing fiber-optic aiming bead centered at exact (CX, CY, z_pin)
        add_sphere(bm, (CX, CY, z_pin), bead_r, mat_i, (1, 1, 1, 1), col_layer, u_segs=18, v_segs=12)

    # Create final Blender mesh object
    mesh = bpy.data.meshes.new("SM_DarkBow_HunterIronSight")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("SM_DarkBow_HunterIronSight", mesh)
    bpy.context.collection.objects.link(obj)

    # Build 3 materials (Slot 0: procedural 4-zone bake shader; Slots 1-2: emissive fiber beads)
    zones_dark = [
        # 0: Aged dark hunter walnut (warm reddish dark brown, fine elongated wood grain)
        dict(base_a=(0.085, 0.034, 0.016), base_b=(0.175, 0.072, 0.032), edge_col=(0.24, 0.11, 0.05), edge_strength=0.28,
             rough_a=0.44, rough_b=0.62, metallic=0.0, noise_scale=18.0, noise_detail=8.0, stretch=(1.2, 1.2, 0.22), distortion=0.85, bump_strength=0.42),
        # 1: Forged blackened antique bronze (matte dark gunmetal-bronze with warm rubbed edges)
        dict(base_a=(0.070, 0.062, 0.056), base_b=(0.125, 0.108, 0.092), edge_col=(0.36, 0.28, 0.18), edge_strength=0.48,
             rough_a=0.34, rough_b=0.48, metallic=0.86, noise_scale=28.0, noise_detail=7.0, stretch=(1.0, 1.0, 1.0), distortion=0.20, bump_strength=0.28),
        # 2: Warm knurled aged brass (dials, rivets, index ticks)
        dict(base_a=(0.46, 0.33, 0.15), base_b=(0.64, 0.48, 0.23), edge_col=(0.82, 0.66, 0.36), edge_strength=0.35,
             rough_a=0.26, rough_b=0.40, metallic=0.92, noise_scale=35.0, noise_detail=5.0, stretch=(1.0, 1.0, 1.0), distortion=0.12, bump_strength=0.22),
        # 3: Waxed hunter linen lashing cord (matte fibrous dark olive-brown hemp)
        dict(base_a=(0.065, 0.052, 0.034), base_b=(0.135, 0.105, 0.064), edge_col=(0.18, 0.14, 0.09), edge_strength=0.20,
             rough_a=0.76, rough_b=0.90, metallic=0.0, noise_scale=52.0, noise_detail=10.0, stretch=(2.5, 2.5, 0.6), distortion=0.45, bump_strength=0.65),
    ]
    m_body, _, met_sock, col_sock, rgh_sock = build_zone_bake_material("M_DarkSight_Body", zones_dark)
    m_pin_main = build_emissive_mat("M_DarkSight_PinMain", (1.0, 0.72, 0.22), (1.0, 0.66, 0.16), 2.8, 0.14)
    m_pin_sub  = build_emissive_mat("M_DarkSight_PinSub",  (0.22, 0.90, 0.56), (0.20, 0.94, 0.52), 2.0, 0.16)
    for m in (m_body, m_pin_main, m_pin_sub):
        mesh.materials.append(m)

    # Smart UV unwrap & bake 2K PBR maps
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(52.0), island_margin=0.012, area_weight=1.0)
    bpy.ops.object.mode_set(mode="OBJECT")

    tex_dir = SRC_OUT / "Dark" / "Textures"
    tex_paths = bake_2k_pbr(obj, m_body, met_sock, col_sock, rgh_sock, tex_dir, "T_DarkSight_Body", res=2048)
    rewire_material_to_baked_textures(m_body, tex_paths)

    # Export triangulated FBX & editable .blend
    blend_path = SRC_OUT / "Dark" / "SM_DarkBow_HunterIronSight.blend"
    fbx_path = SRC_OUT / "Dark" / "SM_DarkBow_HunterIronSight.fbx"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    # Triangulate copy for clean FBX export with explicit tangents
    tri_mod = obj.modifiers.new("Triangulate", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier=tri_mod.name)
    tri_count = len(obj.data.polygons)
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        bake_anim=False,
        use_tspace=True,
        mesh_smooth_type="FACE",
        colors_type="SRGB",
    )
    print(f"  DARK_SIGHT_OK tris={tri_count} fbx={fbx_path}")
    return {
        "name": "SM_DarkBow_HunterIronSight",
        "tris": tri_count,
        "center_ue_cm": [CX, -CY, CZ],
        "r_in_cm": R_IN,
        "r_out_cm": R_OUT,
        "blend": str(blend_path),
        "fbx": str(fbx_path),
        "textures": tex_paths,
        "materials": ["M_DarkSight_Body", "M_DarkSight_PinMain", "M_DarkSight_PinSub"],
    }


# ---------------------------------------------------------------------------
# 2) HIGHLAND LONGBOW (`bow_woodsteel`) — SM_WoodSteel_HighlandIronSight
# ---------------------------------------------------------------------------
def build_woodsteel_bow_sight():
    print("[2/2] Building Highland Longbow 1x Factory Sight (SM_WoodSteel_HighlandIronSight)...")
    # Upper steel bolster Z=14.5..20.5 is 100% identical across all 6 shipped WoodSteel risers
    _, _, riser_bvh = load_fbx_bvh(PROBE_DIR / "ws_riser_original.fbx")

    # Sight aperture center in Blender cm -> UE (-0.400, -7.500, +17.600)
    CX, CY, CZ = -0.400, 7.500, 17.600
    R_IN = 2.20
    R_OUT = 2.56
    # Strictly on the flat-curved central face of the upper steel bolster (zero neck flare!)
    SEAT_Z = (16.05, 19.90)

    # Zone encoding in ZoneMask RGB:
    Z_DSTEEL = (1.0, 0.0, 0.0, 1.0)    # Zone 0: Hammered dark Highland forged steel
    Z_SSTEEL = (0.0, 1.0, 0.0, 1.0)    # Zone 1: Brushed silver-steel trim/bevels/bolts
    Z_BRASS  = (0.0, 0.0, 1.0, 1.0)    # Zone 2: Knurled Highland brass adjustment drums
    Z_WALNUT = (0.0, 0.0, 0.0, 1.0)    # Zone 3: Recessed walnut grip/accent inlay

    clear_scene()
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("ZoneMask")

    def surface_left(x, z):
        p, n, _, _ = riser_bvh.ray_cast(Vector((x, 12.0, z)), Vector((0.0, -1.0, 0.0)), 24.0)
        if p is None:
            raise RuntimeError(f"WoodSteel riser left surface miss at ({x:.2f}, {z:.2f})")
        return p, n

    def saddle_half_w(t):
        # Compact armored shield saddle strictly inside bolster X bounds (zero edge whisker!)
        return 0.42 + 0.48 * (math.sin(math.pi * t) ** 0.65)

    def saddle_thick(x, z):
        t = (z - SEAT_Z[0]) / (SEAT_Z[1] - SEAT_Z[0])
        if not 0.0 <= t <= 1.0:
            return 0.0
        half = saddle_half_w(t)
        s = (x + 0.35) / half
        if abs(s) > 1.0:
            return 0.0
        return 0.14 + 0.28 * (math.sin(math.pi * t) ** 0.55) * (math.cos(s * math.pi * 0.5) ** 0.60)

    # A. Conformal Forged-Steel Side Saddle on the upper steel bolster (all 6 risers 100% flush)
    nz, nx = 32, 15
    sub = bmesh.new()
    inner_grid, outer_grid = [], []
    for iz in range(nz):
        t = iz / (nz - 1)
        z = SEAT_Z[0] + (SEAT_Z[1] - SEAT_Z[0]) * t
        half = saddle_half_w(t)
        ri, ro = [], []
        for ix in range(nx):
            u = ix / (nx - 1) * 2.0 - 1.0
            x = -0.35 + u * half
            p, _ = surface_left(x, z)
            th = saddle_thick(x, z)
            ri.append(sub.verts.new(Vector((p.x, p.y - 0.04, p.z))))
            ro.append(sub.verts.new(Vector((p.x, p.y + th, p.z))))
        inner_grid.append(ri)
        outer_grid.append(ro)
    for iz in range(nz - 1):
        for ix in range(nx - 1):
            sub.faces.new((outer_grid[iz][ix], outer_grid[iz][ix + 1], outer_grid[iz + 1][ix + 1], outer_grid[iz + 1][ix]))
            sub.faces.new((inner_grid[iz][ix], inner_grid[iz + 1][ix], inner_grid[iz + 1][ix + 1], inner_grid[iz][ix + 1]))
    for ix in range(nx - 1):
        sub.faces.new((inner_grid[0][ix], inner_grid[0][ix + 1], outer_grid[0][ix + 1], outer_grid[0][ix]))
        sub.faces.new((outer_grid[-1][ix], outer_grid[-1][ix + 1], inner_grid[-1][ix + 1], inner_grid[-1][ix]))
    for iz in range(nz - 1):
        sub.faces.new((inner_grid[iz][0], outer_grid[iz][0], outer_grid[iz + 1][0], inner_grid[iz + 1][0]))
        sub.faces.new((outer_grid[iz][-1], inner_grid[iz][-1], inner_grid[iz + 1][-1], outer_grid[iz + 1][-1]))
    bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
    merge_sub(bm, sub, 0, Z_DSTEEL, col_layer)

    # Recessed walnut inlay plaque & 2 brushed-silver chamfered hex bolts on saddle face
    p_mid, _ = surface_left(-0.35, CZ + 0.25)
    saddle_y = p_mid.y + saddle_thick(-0.35, CZ + 0.25)
    add_beveled_box(bm, (-0.35, saddle_y + 0.04, CZ + 0.25), (1.06, 0.20, 2.50), 0, Z_WALNUT, col_layer, bevel_w=0.045)
    # Brushed silver dovetail base rail bolted over walnut plaque
    add_beveled_box(bm, (-0.38, saddle_y + 0.20, CZ), (0.90, 0.34, 1.65), 0, Z_SSTEEL, col_layer, bevel_w=0.05)
    for dz in (-1.05, +1.50):
        p_b, _ = surface_left(-0.35, CZ + dz)
        by = p_b.y + saddle_thick(-0.35, CZ + dz)
        add_cylinder(bm, (-0.35, by - 0.05, CZ + dz), (-0.35, by + 0.24, CZ + dz),
                     0.17, 0.16, segs=6, mat_idx=0, zone_rgba=Z_SSTEEL, col_layer=col_layer, cap_bevel=0.03)
        add_cylinder(bm, (-0.35, by + 0.22, CZ + dz), (-0.35, by + 0.27, CZ + dz),
                     0.075, 0.075, segs=6, mat_idx=0, zone_rgba=Z_DSTEEL, col_layer=col_layer)

    # B. Skeletonized Dual-Spar Steel Cantilever Arm + Brass Elevation & Windage Drums
    arm_y0 = saddle_y + 0.24
    arm_y1 = CY - R_OUT + 0.12
    arm_len = arm_y1 - arm_y0
    arm_ym = 0.5 * (arm_y0 + arm_y1)
    # Upper & lower machined forged-steel spars
    add_beveled_box(bm, (CX, arm_ym, CZ + 0.50), (0.64, arm_len + 0.28, 0.28), 0, Z_DSTEEL, col_layer, bevel_w=0.04)
    add_beveled_box(bm, (CX, arm_ym, CZ - 0.50), (0.64, arm_len + 0.28, 0.28), 0, Z_DSTEEL, col_layer, bevel_w=0.04)
    # Brushed-silver inner rib accents along spar top/bottom edges
    add_beveled_box(bm, (CX, arm_ym, CZ + 0.64), (0.30, arm_len + 0.04, 0.08), 0, Z_SSTEEL, col_layer, bevel_w=0.015)
    add_beveled_box(bm, (CX, arm_ym, CZ - 0.64), (0.30, arm_len + 0.04, 0.08), 0, Z_SSTEEL, col_layer, bevel_w=0.015)
    # Vertical cross-stiffener & elevation tower at arm midpoint
    add_beveled_box(bm, (CX, arm_ym, CZ), (0.72, 0.56, 1.32), 0, Z_DSTEEL, col_layer, bevel_w=0.05)
    # Top knurled brass elevation drum (signature Peakwatch Highland DNA!)
    add_cylinder(bm, (CX, arm_ym, CZ + 0.62), (CX, arm_ym, CZ + 0.84), 0.18, 0.18, 18, 0, Z_SSTEEL, col_layer)
    add_knurled_dial(bm, (CX, arm_ym, CZ + 0.82), (CX, arm_ym, CZ + 1.32), 0.34, teeth=22, tooth_depth=0.042,
                     mat_idx=0, zone_rgba=Z_BRASS, col_layer=col_layer)
    add_cylinder(bm, (CX, arm_ym, CZ + 1.30), (CX, arm_ym, CZ + 1.38), 0.20, 0.16, 16, 0, Z_SSTEEL, col_layer)
    # Forward knurled brass windage thumbscrew
    add_knurled_dial(bm, (CX + 0.32, arm_ym, CZ), (CX + 0.72, arm_ym, CZ), 0.26, teeth=18, tooth_depth=0.036,
                     mat_idx=0, zone_rgba=Z_BRASS, col_layer=col_layer)
    # Ring mount saddle block at 3 o'clock
    add_beveled_box(bm, (CX, CY - R_OUT + 0.06, CZ), (1.16, 0.54, 1.30), 0, Z_DSTEEL, col_layer, bevel_w=0.06)

    # C. Wide Open Highland Forged-Steel Sight Hood (R_in=2.20cm, R_out=2.56cm) + Brushed Silver Bevel Rings
    N = 48
    stations_body = [
        (-1.05, R_IN + 0.04, R_OUT - 0.08),
        (-0.88, R_IN,        R_OUT),
        ( 0.00, R_IN,        R_OUT + 0.05),
        (+0.86, R_IN,        R_OUT),
        (+1.06, R_IN + 0.06, R_OUT - 0.09),
    ]
    prof = [(x, ro, True) for x, _, ro in stations_body] + [(x, ri, False) for x, ri, _ in reversed(stations_body)]
    sub = bmesh.new()
    rings = []
    for x_off, rad, is_out in prof:
        ring = []
        for i in range(N):
            th = math.tau * i / N
            # Crisp subtle 12-facet Highland forged flats on outer shell
            oct_r = rad / max(0.92, math.cos(((th + math.pi / 8.0) % (math.pi / 4.0)) - math.pi / 8.0))
            r_eff = (rad * 0.55 + min(rad * 1.05, oct_r) * 0.45) if is_out else rad
            # Extended top sun-visor brow at +X 12 o'clock
            x_eff = x_off
            if x_off > 0.5 and math.sin(th) > 0.25:
                x_eff += 0.36 * ((math.sin(th) - 0.25) / 0.75) ** 1.4
            # Slight reinforced bottom cradle boss at 6 o'clock for spirit level
            if is_out and math.sin(th) < -0.58:
                r_eff += 0.16 * ((-math.sin(th) - 0.58) / 0.42) ** 1.4
            ring.append(sub.verts.new((CX + x_eff, CY + r_eff * math.cos(th), CZ + r_eff * math.sin(th))))
        rings.append(ring)
    M_p = len(prof)
    for p in range(M_p):
        p2 = (p + 1) % M_p
        for i in range(N):
            i2 = (i + 1) % N
            sub.faces.new((rings[p][i], rings[p][i2], rings[p2][i2], rings[p2][i]))
    bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
    merge_sub(bm, sub, 0, Z_DSTEEL, col_layer)

    # Brushed silver-steel front & rear trim rings (instant Highland visual read in 1P ADS!)
    for x_trim in (-0.98, +0.94):
        sub_t = bmesh.new()
        t_prof = [
            (x_trim - 0.08, R_IN + 0.04),
            (x_trim - 0.04, R_OUT - 0.02),
            (x_trim + 0.04, R_OUT - 0.02),
            (x_trim + 0.08, R_IN + 0.04),
        ]
        trings = []
        for xt, rt in t_prof:
            trings.append([sub_t.verts.new((CX + xt, CY + rt * math.cos(math.tau * i / N), CZ + rt * math.sin(math.tau * i / N))) for i in range(N)])
        for p in range(len(t_prof)):
            p2 = (p + 1) % len(t_prof)
            for i in range(N):
                i2 = (i + 1) % N
                sub_t.faces.new((trings[p][i], trings[p][i2], trings[p2][i2], trings[p2][i]))
        bmesh.ops.recalc_face_normals(sub_t, faces=sub_t.faces)
        merge_sub(bm, sub_t, 0, Z_SSTEEL, col_layer)

    # Micro brushed-silver horizon stadia ticks at 9 o'clock (+Y) and 12 o'clock (+Z)
    for ang_deg, length in [(0, 0.34), (90, 0.24)]:
        th = math.radians(ang_deg)
        p_out = Vector((CX, CY + (R_IN + 0.03) * math.cos(th), CZ + (R_IN + 0.03) * math.sin(th)))
        p_in  = Vector((CX, CY + (R_IN - length) * math.cos(th), CZ + (R_IN - length) * math.sin(th)))
        add_cylinder(bm, p_out, p_in, 0.036, 0.020, segs=10, mat_idx=0, zone_rgba=Z_SSTEEL, col_layer=col_layer)

    # D. Bottom Brass-Bezel Green Spirit-Level Vial (at 6 o'clock inside bottom cradle)
    lv_z = CZ - R_IN + 0.16
    add_beveled_box(bm, (CX - 0.04, CY, lv_z - 0.06), (0.48, 1.18, 0.28), 0, Z_DSTEEL, col_layer, bevel_w=0.04)
    # Brass end caps on spirit level
    for sy in (-0.48, +0.48):
        add_cylinder(bm, (CX - 0.04, CY + sy - 0.07, lv_z + 0.04), (CX - 0.04, CY + sy + 0.07, lv_z + 0.04),
                     0.135, 0.135, segs=14, mat_idx=0, zone_rgba=Z_BRASS, col_layer=col_layer, cap_bevel=0.02)
    # Glowing emerald liquid vial (slot 3)
    add_cylinder(bm, (CX - 0.04, CY - 0.41, lv_z + 0.04), (CX - 0.04, CY + 0.41, lv_z + 0.04),
                 0.105, 0.105, segs=16, mat_idx=3, zone_rgba=(1, 1, 1, 1), col_layer=col_layer)
    # Center black index rings on vial
    for sy in (-0.11, +0.11):
        add_cylinder(bm, (CX - 0.04, CY + sy - 0.015, lv_z + 0.04), (CX - 0.04, CY + sy + 0.015, lv_z + 0.04),
                     0.116, 0.116, segs=16, mat_idx=0, zone_rgba=Z_DSTEEL, col_layer=col_layer)

    # E. Precision Long-Range 3-Pin Assembly (center emerald green + 2 warm amber drop beads)
    add_beveled_box(bm, (CX, CY - R_IN + 0.06, CZ - 0.52), (0.38, 0.16, 1.54), 0, Z_DSTEEL, col_layer, bevel_w=0.025)
    pins = [
        ( 0.00, 1, 0.088, 0.032),  # Center emerald-green main aiming dot (exact CX, CY, CZ)
        (-0.54, 2, 0.062, 0.024),  # 150m drop dot (warm amber)
        (-1.08, 2, 0.062, 0.024),  # 280m drop dot (warm amber)
    ]
    for dz, mat_i, bead_r, stalk_r in pins:
        z_pin = CZ + dz
        add_cylinder(bm, (CX, CY - R_IN + 0.02, z_pin), (CX, CY - bead_r * 0.65, z_pin),
                     stalk_r * 1.15, stalk_r, segs=12, mat_idx=0, zone_rgba=Z_SSTEEL, col_layer=col_layer)
        add_cylinder(bm, (CX, CY - bead_r * 1.6, z_pin), (CX, CY - bead_r * 0.55, z_pin),
                     bead_r * 0.60, bead_r * 0.60, segs=12, mat_idx=0, zone_rgba=Z_BRASS, col_layer=col_layer)
        add_sphere(bm, (CX, CY, z_pin), bead_r, mat_i, (1, 1, 1, 1), col_layer, u_segs=18, v_segs=12)

    mesh = bpy.data.meshes.new("SM_WoodSteel_HighlandIronSight")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("SM_WoodSteel_HighlandIronSight", mesh)
    bpy.context.collection.objects.link(obj)

    zones_ws = [
        # 0: Hammered dark Highland steel (deep slate-blue blackened steel with crisp silver edge glint)
        dict(base_a=(0.065, 0.072, 0.082), base_b=(0.115, 0.125, 0.140), edge_col=(0.42, 0.45, 0.50), edge_strength=0.45,
             rough_a=0.32, rough_b=0.46, metallic=0.88, noise_scale=30.0, noise_detail=7.0, stretch=(1.0, 1.0, 1.0), distortion=0.18, bump_strength=0.26),
        # 1: Brushed satin silver-steel (chamfer rings, hex bolts, dovetail rail, stadia wings)
        dict(base_a=(0.38, 0.40, 0.44), base_b=(0.56, 0.59, 0.63), edge_col=(0.76, 0.79, 0.84), edge_strength=0.35,
             rough_a=0.22, rough_b=0.34, metallic=0.94, noise_scale=42.0, noise_detail=6.0, stretch=(0.4, 2.5, 1.0), distortion=0.08, bump_strength=0.18),
        # 2: Knurled Highland brass (elevation/windage drums, level bezel)
        dict(base_a=(0.48, 0.35, 0.16), base_b=(0.68, 0.52, 0.24), edge_col=(0.86, 0.70, 0.38), edge_strength=0.35,
             rough_a=0.24, rough_b=0.38, metallic=0.92, noise_scale=36.0, noise_detail=5.0, stretch=(1.0, 1.0, 1.0), distortion=0.10, bump_strength=0.22),
        # 3: Recessed walnut inlay plaque (matches Highland wood laminate & Peakwatch walnut trim)
        dict(base_a=(0.11, 0.055, 0.025), base_b=(0.22, 0.115, 0.052), edge_col=(0.28, 0.15, 0.07), edge_strength=0.25,
             rough_a=0.42, rough_b=0.58, metallic=0.0, noise_scale=20.0, noise_detail=8.0, stretch=(1.2, 1.2, 0.20), distortion=0.75, bump_strength=0.36),
    ]
    m_body, _, met_sock, col_sock, rgh_sock = build_zone_bake_material("M_WoodSteelSight_Body", zones_ws)
    m_green = build_emissive_mat("M_WoodSteelSight_PinGreen", (0.16, 0.96, 0.44), (0.16, 0.98, 0.42), 3.0, 0.14)
    m_amber = build_emissive_mat("M_WoodSteelSight_PinAmber", (1.0, 0.66, 0.18),  (1.0, 0.62, 0.14),  2.4, 0.16)
    m_level = build_emissive_mat("M_WoodSteelSight_Level",    (0.24, 0.90, 0.40), (0.24, 0.94, 0.40), 1.5, 0.12)
    for m in (m_body, m_green, m_amber, m_level):
        mesh.materials.append(m)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(52.0), island_margin=0.012, area_weight=1.0)
    bpy.ops.object.mode_set(mode="OBJECT")

    tex_dir = SRC_OUT / "WoodSteel" / "Textures"
    tex_paths = bake_2k_pbr(obj, m_body, met_sock, col_sock, rgh_sock, tex_dir, "T_WoodSteelSight_Body", res=2048)
    rewire_material_to_baked_textures(m_body, tex_paths)

    blend_path = SRC_OUT / "WoodSteel" / "SM_WoodSteel_HighlandIronSight.blend"
    fbx_path = SRC_OUT / "WoodSteel" / "SM_WoodSteel_HighlandIronSight.fbx"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    tri_mod = obj.modifiers.new("Triangulate", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier=tri_mod.name)
    tri_count = len(obj.data.polygons)
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        bake_anim=False,
        use_tspace=True,
        mesh_smooth_type="FACE",
        colors_type="SRGB",
    )
    print(f"  WOODSTEEL_SIGHT_OK tris={tri_count} fbx={fbx_path}")
    return {
        "name": "SM_WoodSteel_HighlandIronSight",
        "tris": tri_count,
        "center_ue_cm": [CX, -CY, CZ],
        "r_in_cm": R_IN,
        "r_out_cm": R_OUT,
        "blend": str(blend_path),
        "fbx": str(fbx_path),
        "textures": tex_paths,
        "materials": ["M_WoodSteelSight_Body", "M_WoodSteelSight_PinGreen", "M_WoodSteelSight_PinAmber", "M_WoodSteelSight_Level"],
    }


# ---------------------------------------------------------------------------
# 3) 10-Riser Quantitative Fit Audit (4 Dark + 6 WoodSteel)
# ---------------------------------------------------------------------------
def audit_multi_riser_fit(sight_fbx: Path, riser_keys: list, seat_y_limit: float, hood_center_bl: tuple, r_in: float):
    """Measure exact contact between sight mount & every riser variant + guarantee zero riser intrusion into sight bore."""
    _, _, _ = load_fbx_bvh(sight_fbx)
    sight_verts = []
    for o in bpy.data.objects:
        if o.type == "MESH":
            for v in o.data.vertices:
                sight_verts.append(o.matrix_world @ v.co)
    if max(v.z for v in sight_verts) - min(v.z for v in sight_verts) < 1.0:
        sight_verts = [v * 100.0 for v in sight_verts]
    mount_verts = [v for v in sight_verts if v.y <= seat_y_limit]

    results = {}
    cx, cy, cz = hood_center_bl
    for rk in riser_keys:
        r_verts, _, r_bvh = load_fbx_bvh(PROBE_DIR / f"{rk}.fbx")
        # 1) Nearest distance from mount seat vertices to riser surface (verifies flush seating)
        dists = []
        for mv in mount_verts[::4]:
            loc, _, _, d = r_bvh.find_nearest(mv)
            if loc is not None:
                dists.append(d)
        min_d = min(dists) if dists else 999.0
        p10_d = float(np.percentile(dists, 10)) if dists else 999.0
        # 2) Clearance from riser to the sight aperture bore (CY - R_IN)
        band_r = [v for v in r_verts if cz - 3.0 <= v.z <= cz + 3.0]
        riser_max_y = max(v.y for v in band_r) if band_r else 0.0
        bore_clearance = (cy - r_in) - riser_max_y
        results[rk] = {
            "seat_min_dist_cm": round(min_d, 4),
            "seat_p10_dist_cm": round(p10_d, 4),
            "riser_max_left_y_cm": round(riser_max_y, 3),
            "bore_clearance_cm": round(bore_clearance, 3),
            "passed": (min_d <= 0.08 and bore_clearance >= 1.50),
        }
        print(f"  FIT {rk:22s}: seat_min={min_d:.4f}cm p10={p10_d:.4f}cm bore_clear={bore_clearance:.2f}cm OK={results[rk]['passed']}")
    return results


# ---------------------------------------------------------------------------
# 4) FramedBows Workbench Icons for ALL 3 Factory Sights (Dark, WoodSteel, Frontier)
# ---------------------------------------------------------------------------
def render_framed_sight_icon(fbx_path: Path, out_name: str, eye_dir=(-0.95, 0.22, 0.14)):
    """Render standardized 1024x1024 dramatic silver-relief workbench icon on StandardEmptyFrame.png,
    matching bow_woodsteel_sight_highland_peakwatch_3_6x.png & bow_dark_sight_false.png tonal contrast."""
    clear_scene()
    sc = bpy.context.scene
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    objs = [o for o in bpy.data.objects if o.type == "MESH"]
    assert objs, f"No mesh in {fbx_path}"

    # Dramatic gunmetal-silver metallic relief shader with strong AO crevices & crisp edge specular
    relief_mat = bpy.data.materials.new("ReliefStudioMetal")
    relief_mat.use_nodes = True
    nt = relief_mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value = 0.78
    bsdf.inputs["Roughness"].default_value = 0.30
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 1.8
    ao_pow = nt.nodes.new("ShaderNodeMath"); ao_pow.operation = "POWER"
    ao_pow.inputs[1].default_value = 1.8
    nt.links.new(ao.outputs["AO"], ao_pow.inputs[0])
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    edge = nt.nodes.new("ShaderNodeMapRange"); edge.clamp = True
    edge.inputs["From Min"].default_value = 0.51
    edge.inputs["From Max"].default_value = 0.58
    edge.inputs["To Min"].default_value = 0.26
    edge.inputs["To Max"].default_value = 0.72
    nt.links.new(geom.outputs["Pointiness"], edge.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
    nt.links.new(edge.outputs["Result"], mul.inputs[0])
    nt.links.new(ao_pow.outputs[0], mul.inputs[1])
    comb = nt.nodes.new("ShaderNodeCombineColor")
    for ch in ("Red", "Green", "Blue"):
        nt.links.new(mul.outputs[0], comb.inputs[ch])
    nt.links.new(comb.outputs["Color"], bsdf.inputs["Base Color"])

    for o in objs:
        o.data.materials.clear()
        o.data.materials.append(relief_mat)

    sc.world = bpy.data.worlds.new("IconStudio")
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.14, 0.14, 0.15, 1.0)
    bg.inputs["Strength"].default_value = 0.35

    cam_data = bpy.data.cameras.new("IconCam")
    cam_data.type = "ORTHO"
    cam_data.clip_end = 900.0
    cam = bpy.data.objects.new("IconCam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam

    # Near rear-sightline 3/4 view: aperture + 3 pins cleanly on LEFT, cantilever + knurled dials in CENTER, mount on RIGHT!
    direction = Vector(eye_dir).normalized()
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    rot = cam.rotation_euler.to_matrix()
    bpy.context.view_layer.update()

    pts = []
    for o in objs:
        for v in o.data.vertices:
            pts.append(rot.transposed() @ (o.matrix_world @ v.co))
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    mid = (lo + hi) * 0.5
    radius = max(math.hypot(p.x - mid.x, p.y - mid.y) for p in pts)
    cam_data.ortho_scale = radius / 0.340
    center = rot @ mid
    cam.location = center + direction * 200.0

    # Calibrated bright metallic studio rig matching FramedBows silver-relief card look
    for offset, energy, size in [
        ((-18.0, +16.0, +24.0), 850.0, 18.0),
        ((-22.0, -18.0,  -8.0), 320.0, 22.0),
        ((+14.0, +10.0, +18.0), 680.0, 14.0),
    ]:
        ldata = bpy.data.lights.new("Softbox", "AREA")
        ldata.energy = energy
        ldata.size = size
        lobj = bpy.data.objects.new("Softbox", ldata)
        sc.collection.objects.link(lobj)
        lobj.location = center + Vector(offset)
        lobj.rotation_euler = (-Vector(offset)).to_track_quat("-Z", "Y").to_euler()

    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 32
    sc.cycles.use_denoising = True
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = 1024
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    subj_path = WORK_DIR / "Icons" / "Subjects" / f"{out_name}.png"
    sc.render.filepath = str(subj_path)
    bpy.ops.render.render(write_still=True)

    # Composite onto official StandardEmptyFrame.png with auto-calibrated silver-relief dynamic range
    plate_img = bpy.data.images.load(str(FRAME_PLATE), check_existing=False)
    plate_img.colorspace_settings.name = "Non-Color"
    if plate_img.size[0] != 1024 or plate_img.size[1] != 1024:
        plate_img.scale(1024, 1024)
    pbuf = np.empty(1024 * 1024 * 4, dtype=np.float32)
    plate_img.pixels.foreach_get(pbuf)
    bpy.data.images.remove(plate_img)
    plate = pbuf.reshape((1024, 1024, 4))[::-1, :, :]

    subj = load_png_rgba_u8(subj_path).astype(np.float32) / 255.0
    luma_s = 0.299 * subj[:, :, 0] + 0.587 * subj[:, :, 1] + 0.114 * subj[:, :, 2]
    a_s = subj[:, :, 3:4]
    fg = a_s[:, :, 0] > 0.25
    if fg.any():
        p05 = float(np.percentile(luma_s[fg], 5))
        p95 = float(np.percentile(luma_s[fg], 95))
        span = max(p95 - p05, 0.08)
        norm_s = np.clip((luma_s - p05) / span, 0.0, 1.0)
        # Map subject into crisp silver-steel card range [0.22 .. 0.88] matching Peakwatch / FramedBows
        tone_s = 0.22 + 0.66 * np.power(norm_s, 0.82)
    else:
        tone_s = luma_s
    a_p = plate[:, :, 3:4]
    out_a = a_s + a_p * (1.0 - a_s)
    luma_p = (0.299 * plate[:, :, 0] + 0.587 * plate[:, :, 1] + 0.114 * plate[:, :, 2])[:, :, None]
    out_g = np.where(out_a > 1e-6, (tone_s[:, :, None] * a_s + luma_p * a_p * (1.0 - a_s)) / np.maximum(out_a, 1e-6), 0.0)
    out_rgba = np.concatenate([out_g, out_g, out_g, out_a], axis=-1)
    out_u8 = np.clip(np.round(out_rgba * 255.0), 0, 255).astype(np.uint8)
    framed_path = WORK_DIR / "Icons" / "Framed" / f"{out_name}.png"
    save_rgb_png(out_u8, framed_path, is_srgb=False)
    print(f"  ICON_FRAMED_OK {framed_path}")
    return str(framed_path)


def main():
    import os
    skip_dark = os.environ.get("SKIP_DARK_BUILD", "0") == "1"
    if skip_dark and (WORK_DIR / "build_manifest.json").exists():
        dark_info = json.loads((WORK_DIR / "build_manifest.json").read_text(encoding="utf8"))["dark"]
        print("[1/2] Reusing already-verified Dark Bow sight build.")
    else:
        dark_info = build_dark_bow_sight()
    ws_info = build_woodsteel_bow_sight()

    print("[3/4] Running 10-Riser Quantitative Fit Audit (4 Dark + 6 WoodSteel)...")
    dark_fit = audit_multi_riser_fit(
        Path(dark_info["fbx"]),
        ["dark_riser_original", "dark_riser_swift", "dark_riser_heavy", "dark_riser_steady"],
        seat_y_limit=3.8,
        hood_center_bl=(-3.500, 7.800, 16.500),
        r_in=2.16,
    )
    ws_fit = audit_multi_riser_fit(
        Path(ws_info["fbx"]),
        ["ws_riser_original", "ws_riser_swift", "ws_riser_heavy", "ws_riser_steady", "ws_riser_farpeak", "ws_riser_cloudpiercer"],
        seat_y_limit=4.2,
        hood_center_bl=(-0.400, 7.500, 17.600),
        r_in=2.20,
    )
    assert all(v["passed"] for v in dark_fit.values()), f"Dark fit failed: {dark_fit}"
    assert all(v["passed"] for v in ws_fit.values()), f"WoodSteel fit failed: {ws_fit}"

    print("[4/4] Rendering FramedBows Workbench Icons for all 3 Factory Sights...")
    icons = {
        "bow_dark_sight_false": render_framed_sight_icon(Path(dark_info["fbx"]), "bow_dark_sight_false", eye_dir=(-0.95, 0.20, 0.14)),
        "bow_woodsteel_sight_false": render_framed_sight_icon(Path(ws_info["fbx"]), "bow_woodsteel_sight_false", eye_dir=(-0.94, 0.24, 0.15)),
        "bow_frontier_compound_sight_false_r4": render_framed_sight_icon(FRONTIER_SIGHT_FBX, "bow_frontier_compound_sight_false_r4", eye_dir=(-0.94, 0.24, 0.15)),
    }

    manifest = {
        "dark": dark_info,
        "woodsteel": ws_info,
        "fit_audit": {"dark": dark_fit, "woodsteel": ws_fit},
        "framed_icons": icons,
    }
    (WORK_DIR / "build_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    (SRC_OUT / "build_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print("BUILD_FACTORY_SIGHTS_COMPLETE")


if __name__ == "__main__":
    main()
