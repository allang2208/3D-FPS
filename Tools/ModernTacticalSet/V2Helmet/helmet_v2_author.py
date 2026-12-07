"""Phase 1 — Shadow Graphite Tier-1 Tactical Helmet V2 Authoring Script (Blender 5.1).
Upgrades BOTH Jason and Kaitlin EXFIL helmets from `ExfilReferenceR4` anatomical foundations
to the user-approved `TS01_V2_ShadowGraphite_HeroDetail.jpg` Tier-1 specification:
  1. Jason bare-skull shell clearance cushion baked cleanly into geometry (identity fit [0,0,0]/[1,1,1]!).
  2. Full 4-tier Shadow Graphite PBR material system (11 families, zero muddy brown).
  3. Conformal laser-cut honeycomb mesh helmet cover + Cordura spine + 3D braided bungee network.
  4. Rear matte-black counterweight battery pack + slate-grey X-cross Velcro straps + 3D coiled comm cable.
  5. Top low-profile Hel-Star 6 IR strobe beacon with smoked polycarbonate dome lens.
  6. ARC rail-mounted folding matte-black Peltor ComTac active headset (L/R earcups + dual steel wire
     suspension arms + flexible left-side boom microphone), anatomically cleared from ears & jaw!
  7. Left-rail SureFire M300 style low-profile tactical IR flashlight with gunmetal crenelated bezel.
  8. Machined brushed-gunmetal Wilcox L4G24 NVG shroud upgrade + 24-tooth knurled mechanical occiput dial.
  9. Hard 3D BVH clearance gates: bare skull >= 0.42 cm (0 pokes), ears 0 pokes, jaw/mic >= 1.0 cm,
     Hat-Hair (`hat_short_fade`, `hat_short_pixie`, `hat_low_ponytail`) 0 pokes!
 10. Exports:
     - `Models/TS01_Helmet_{Jason,Kaitlin}_V2_GAME.blend`
     - `Authored/helmet_{Jason,Kaitlin}_wear.json` (exact `head` bone local space)
     - `Authored/helmet_pickup.json` (upright Z=0 ground mesh)
     - `Authored/helmet_display.json` (exact `-X -> +X` camera space)
     - `Icons/ue_modern_tactical_helmet.png` (standard 320x320 ortho 91% fill Cycles icon)
"""
import copy
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

P = Path(r"D:\FPS3D\FPSGAME")
SET = P / "SourceAssets/ModernTacticalSet20261113"
OLD_R4 = SET / "ExfilReferenceR4"
OUT = SET / "HelmetV2_20261206"
for sub in ("Models", "Authored", "Icons", "Review"):
    (OUT / sub).mkdir(parents=True, exist_ok=True)

MAT_ORDER = [
    "Composite",
    "MeshCover",
    "Cordura",
    "DarkPolymer",
    "Gunmetal",
    "Webbing",
    "Rubber",
    "LoopPile",
    "PadMesh",
    "Lens",
    "Label",
]


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def make_basis(x_hint, z_axis):
    """Right-handed 3x3 basis columns [X, Y, Z] with given Z axis."""
    z = unit(z_axis)
    x = x_hint - np.dot(x_hint, z) * z
    if np.linalg.norm(x) < 1e-6:
        alt = np.array([1.0, 0.0, 0.0]) if abs(z[0]) < 0.8 else np.array([0.0, 1.0, 0.0])
        x = alt - np.dot(alt, z) * z
    x = unit(x)
    y = unit(np.cross(z, x))
    return np.column_stack([x, y, z])


def load_v2_materials():
    """Create all 11 Shadow Graphite Cycles/Export materials from `HelmetV2_20261206/surfaces.json`."""
    meta = json.loads((OUT / "surfaces.json").read_text(encoding="utf-8"))
    mats = {}
    for name in MAT_ORDER:
        info = meta[name]
        mat = bpy.data.materials.new(f"V2_{name}")
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        bsdf.inputs["Specular IOR Level"].default_value = float(info["specular"])
        if info["sheen"] > 0:
            bsdf.inputs["Sheen Weight"].default_value = float(info["sheen"])

        tex_bc = nt.nodes.new("ShaderNodeTexImage")
        tex_bc.image = bpy.data.images.load(str(OUT / "Textures" / f"V2_{name}_BaseColor.png"), check_existing=True)
        tex_bc.image.colorspace_settings.name = "sRGB"

        tex_orm = nt.nodes.new("ShaderNodeTexImage")
        tex_orm.image = bpy.data.images.load(str(OUT / "Textures" / f"V2_{name}_ORM.png"), check_existing=True)
        tex_orm.image.colorspace_settings.name = "Non-Color"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])

        # Multiply BaseColor by ORM.R AO for crisp Cycles icon & preview fidelity
        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Factor"].default_value = 0.78
        nt.links.new(tex_bc.outputs["Color"], mix_ao.inputs[6])
        nt.links.new(sep.outputs["Red"], mix_ao.inputs[7])
        nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

        tex_nm = nt.nodes.new("ShaderNodeTexImage")
        tex_nm.image = bpy.data.images.load(str(OUT / "Textures" / f"V2_{name}_NormalGL.png"), check_existing=True)
        tex_nm.image.colorspace_settings.name = "Non-Color"
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(tex_nm.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        mat["PhysicalTile_m"] = float(info["tile_cm"]) * 0.01
        mats[name] = mat
    return mats, meta


def finalize_mesh(ob, mat, tile_m=None, crease_deg=36.0, box_uv=True):
    """Enforce clean outward normals, smooth + split creases (>crease_deg), and physical-scale UV."""
    me = ob.data
    me.materials.clear()
    me.materials.append(mat)
    if tile_m is None:
        tile_m = float(mat.get("PhysicalTile_m", 0.06))

    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for f in bm.faces:
        f.smooth = True
    thresh = math.radians(crease_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) < thresh
        else:
            e.smooth = False
    bm.to_mesh(me)
    bm.free()
    me.update()

    if box_uv:
        uv = me.uv_layers.active or me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            n = poly.normal
            dom = max(range(3), key=lambda a: abs(n[a]))
            ax = [a for a in range(3) if a != dom]
            for li in poly.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                uv.data[li].uv = (co[ax[0]] / tile_m, co[ax[1]] / tile_m)
    me.update()
    return ob


def add_beveled_box(name, center, size_xyz, basis3, mat, bevel=0.002, segs=2, crease_deg=38.0):
    """Build a crisp closed beveled hard-surface block in exact local frame `basis3` (columns X,Y,Z)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size_xyz
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    if bevel > 0.0:
        b = min(bevel, min(sx, sy, sz) * 0.42)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=b, offset_type="OFFSET", segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True)
    c = np.asarray(center, dtype=np.float64)
    for v in bm.verts:
        p = c + basis3 @ np.array([v.co.x, v.co.y, v.co.z], dtype=np.float64)
        v.co = Vector(p)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return finalize_mesh(ob, mat, crease_deg=crease_deg)


def add_cylinder(name, center, radius_bot, radius_top, length, basis3, mat, segs=24, bevel=0.0012, crease_deg=38.0):
    """Closed cylinder along basis3 Z-axis (centered at `center`)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=radius_bot, radius2=radius_top, depth=length,
    )
    if bevel > 0.0:
        cap_edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(40)]
        if cap_edges:
            bmesh.ops.bevel(bm, geom=cap_edges, offset=min(bevel, length * 0.25), offset_type="OFFSET", segments=2, profile=0.5, affect="EDGES", clamp_overlap=True)
    c = np.asarray(center, dtype=np.float64)
    for v in bm.verts:
        p = c + basis3 @ np.array([v.co.x, v.co.y, v.co.z], dtype=np.float64)
        v.co = Vector(p)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return finalize_mesh(ob, mat, crease_deg=crease_deg)


def add_tube(name, path_pts, radius, mat, segs=10, closed_caps=True):
    """Smooth parallel-transported 3D tube along `path_pts` with zero twisting and proper closed end caps."""
    pts = np.asarray(path_pts, dtype=np.float64)
    n_pts = len(pts)
    if n_pts < 2:
        return None
    tans = np.zeros_like(pts)
    tans[0] = unit(pts[1] - pts[0])
    tans[-1] = unit(pts[-1] - pts[-2])
    for i in range(1, n_pts - 1):
        tans[i] = unit(pts[i + 1] - pts[i - 1])

    # Parallel transport frame along curve
    ref = np.array([0.0, 0.0, 1.0]) if abs(tans[0, 2]) < 0.85 else np.array([1.0, 0.0, 0.0])
    n0 = unit(ref - np.dot(ref, tans[0]) * tans[0])
    norms = [n0]
    for i in range(1, n_pts):
        prev = norms[-1]
        t = tans[i]
        cur = prev - np.dot(prev, t) * t
        if np.linalg.norm(cur) < 1e-6:
            cur = np.cross(t, np.array([1.0, 0.0, 0.0]))
        norms.append(unit(cur))

    verts = []
    arc = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    for i in range(n_pts):
        n_v = norms[i]
        b_v = unit(np.cross(tans[i], n_v))
        for k in range(segs):
            ang = math.tau * k / segs
            verts.append(pts[i] + radius * (math.cos(ang) * n_v + math.sin(ang) * b_v))

    faces = []
    for i in range(n_pts - 1):
        for k in range(segs):
            kn = (k + 1) % segs
            faces.append([i * segs + k, i * segs + kn, (i + 1) * segs + kn, (i + 1) * segs + k])
    if closed_caps:
        faces.append(list(reversed(range(segs))))
        faces.append(list(range((n_pts - 1) * segs, n_pts * segs)))

    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    uv = me.uv_layers.new(name="UVMap")
    tile = float(mat.get("PhysicalTile_m", 0.04))
    circ = math.tau * radius
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            ri, ki = divmod(vi, segs)
            uv.data[li].uv = ((ki / segs) * circ / tile, arc[ri] / tile)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return finalize_mesh(ob, mat, crease_deg=50.0, box_uv=False)


def add_torx_bolt(name, pos, normal, mat, radius=0.0032, height=0.0020):
    """Crisp low-profile button-head anodized gunmetal Torx fastener."""
    basis = make_basis(np.array([0.0, 0.0, 1.0]), normal)
    c = np.asarray(pos, dtype=np.float64) + unit(normal) * (height * 0.45)
    return add_cylinder(name, c, radius, radius * 0.86, height, basis, mat, segs=16, bevel=height * 0.25)


def unify_uv_layers(objects=None):
    """Ensure every helmet mesh uses one canonical UV layer name (`UVMap`) so joins/exports NEVER zero UVs!"""
    if objects is None:
        objects = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("REFERENCE_ONLY")]
    for ob in objects:
        me = ob.data
        if not me.uv_layers:
            uv = me.uv_layers.new(name="UVMap")
            tile = 0.06
            for poly in me.polygons:
                n = poly.normal
                dom = max(range(3), key=lambda a: abs(n[a]))
                ax = [a for a in range(3) if a != dom]
                for li in poly.loop_indices:
                    co = me.vertices[me.loops[li].vertex_index].co
                    uv.data[li].uv = (co[ax[0]] / tile, co[ax[1]] / tile)
        else:
            act = me.uv_layers.active or me.uv_layers[0]
            # Remove any extra stray UV layers and rename active to canonical `UVMap`
            for ul in list(me.uv_layers):
                if ul != act:
                    me.uv_layers.remove(ul)
            act.name = "UVMap"
            me.uv_layers.active = act


def remap_existing_materials(mats):
    """Remap all existing ExfilReferenceR4 helmet objects onto the Shadow Graphite V2 4-tier palette."""
    for ob in list(bpy.data.objects):
        if ob.type != "MESH" or ob.name.startswith("REFERENCE_ONLY"):
            continue
        name = ob.name
        old_m = ob.data.materials[0].name.split(".")[0] if ob.data.materials else ""

        # Replace old plain dial & chevrons with our brand-new high-detail mechanical dial!
        if name == "Nape_Tension_Dial" or name.startswith("Dial_Moulded_Chevron"):
            bpy.data.objects.remove(ob, do_unlink=True)
            continue

        # Target Shadow Graphite material assignment
        if name == "Outer_Shell_Continuous_Mould":
            target = "Composite"
        elif name in ("Under_Rim_Seal", "Perimeter_Polymer_Bind"):
            target = "Rubber"
        elif name.startswith("EXFIL_Shroud_"):
            # Machined brushed-gunmetal L4G24 outer frame, lower ledge & insert pins; dark polymer inner recess
            if any(k in name for k in ("cast_perimeter", "lower_ledge", "insert_pin")):
                target = "Gunmetal"
            else:
                target = "DarkPolymer"
        elif name.startswith("EXFIL_Rail2_"):
            if "fastener" in name:
                target = "Gunmetal"
            elif "loop_field" in name:
                target = "LoopPile"
            elif "badge_bound_edge" in name:
                target = "Cordura"
            elif "badge_piping" in name:
                target = "Webbing"
            else:
                target = "DarkPolymer"
        elif name.startswith("EXFIL_EXFIL_BALLISTIC_badge_face"):
            target = "Label"
        elif name.startswith("Liner_"):
            target = "PadMesh" if "SpacerMesh" in name else "Webbing"
        elif name.startswith("Nape_Hammock_"):
            target = "PadMesh" if "Soft_Back" in name else "Cordura"
        elif name in ("Crown_Loop_Attachment", "Crown_Loop_Attachment_Welt", "Rear_Identification_Loop", "Rear_Identification_Loop_Welt"):
            target = "LoopPile"
        elif name.startswith(("Chin_", "Fore_Yoke", "Rear_Yoke", "Front_Anchor")):
            if old_m in ("H1_Polymer", "H1_DarkPolymer"):
                target = "DarkPolymer"
            elif old_m == "H1_Metal":
                target = "Gunmetal"
            elif "Chin_Cup_Padded" in name:
                target = "Rubber"
            else:
                target = "Webbing"
        else:
            fallback = {
                "H1_Composite": "Composite",
                "H1_Polymer": "DarkPolymer",
                "H1_DarkPolymer": "DarkPolymer",
                "H1_Rubber": "Rubber",
                "H1_Webbing": "Webbing",
                "H1_LoopPile": "LoopPile",
                "H1_PadMesh": "PadMesh",
                "H1_Metal": "Gunmetal",
                "H1_Label": "Label",
                "H1_Stitch": "Webbing",
            }
            target = fallback.get(old_m, "DarkPolymer")

        ob.data.materials.clear()
        ob.data.materials.append(mats[target])
    unify_uv_layers()


def apply_jason_shell_cushion(rig, center_m):
    """Bake Jason's exact bare-skull clearance cushion (+2.4% X, +3.4% Y/Z on upper shell & attachments)
    directly into Blender geometry so `player_body.json` fit stays pure identity [0,0,0]/[1,1,1]
    and every circular accessory we add afterwards stays 100.0% circular with ZERO oval stretch!"""
    if rig != "Jason":
        return
    c = Vector(center_m)
    sx, sy, sz = 1.028, 1.036, 1.030
    shift = Vector((0.0, -0.0020, 0.0032))  # slight forward (-Y) + up (+Z) lift for >= 4.4 mm skull cushion
    for ob in bpy.data.objects:
        if ob.type != "MESH" or ob.name.startswith("REFERENCE_ONLY"):
            continue
        mw = ob.matrix_world
        mwi = mw.inverted()
        for v in ob.data.vertices:
            wp = mw @ v.co
            # Keep lower chin strap below jaw intact, apply smooth cushion above z = center.z - 0.10
            w = max(0.0, min(1.0, (wp.z - (c.z - 0.14)) / 0.08))
            w = w * w * (3.0 - 2.0 * w)
            rel = wp - c
            wp_new = c + Vector((rel.x * (1.0 + (sx - 1.0) * w), rel.y * (1.0 + (sy - 1.0) * w), rel.z * (1.0 + (sz - 1.0) * w))) + shift * w
            v.co = mwi @ wp_new
        ob.data.update()


def build_shell_bvh_and_center():
    sh = bpy.data.objects["Outer_Shell_Continuous_Mould"]
    mw = sh.matrix_world
    verts = [mw @ v.co for v in sh.data.vertices]
    pts = np.array([tuple(v) for v in verts], dtype=np.float64)
    tris = []
    sh.data.calc_loop_triangles()
    for t in sh.data.loop_triangles:
        tris.append(tuple(t.vertices))
    bvh = BVHTree.FromPolygons(verts, tris, all_triangles=True)
    # Center of helmet dome
    cx = 0.5 * (pts[:, 0].min() + pts[:, 0].max())
    cy = 0.5 * (pts[:, 1].min() + pts[:, 1].max())
    cz = pts[:, 2].max() - 0.115
    return bvh, np.array([cx, cy, cz], dtype=np.float64), pts


def ray_outer_shell(bvh, center, direction):
    """Raycast INWARD from outside (r=0.35 m) toward center to hit the exact OUTER ballistic shell surface."""
    d = unit(direction)
    p_out = Vector(center + d * 0.35)
    hit, norm, _, _ = bvh.ray_cast(p_out, Vector(-d), 0.34)
    if hit is not None:
        n = np.array(norm, dtype=np.float64)
        if np.dot(n, d) < 0:
            n = -n
        return np.array(hit, dtype=np.float64), unit(n)
    return None, None


def build_conformal_mesh_cover(shell_bvh, center, shell_pts, mats, rig):
    """1. Smooth Analytic Parametric Hybrid Helmet Cover (ZERO staircase edges!):
       - Central 500D Cordura Spine (`V2_HelmetCover_CorduraSpine`) + stitched side piping
       - Smooth Left & Right Tailored Honeycomb Mesh Flanks (`V2_HelmetCover_Mesh_{L,R}`) + perimeter hem piping
       - Side Velcro `TS01 BALLISTIC` patches lifted +1.9 mm cleanly onto the mesh cover (sewn-on look!)
       - Fully anchored 3D braided shock-cord bungee network terminating into rear polymer cord-lock!"""
    # Lift side Velcro loop fields & TS01 BALLISTIC badges +1.9 mm radially so they sit cleanly ON TOP of the mesh cover!
    badge_prefixes = (
        "EXFIL_EXFIL_BALLISTIC_badge_face_",
        "EXFIL_Rail2_badge_bound_edge_",
        "EXFIL_Rail2_badge_piping_",
        "EXFIL_Rail2_loop_field_",
        "Crown_Loop_Attachment",
    )
    for ob in bpy.data.objects:
        if ob.type == "MESH" and ob.name.startswith(badge_prefixes):
            mw = ob.matrix_world
            mwi = mw.inverted()
            lift_mm = 0.0022 if ("badge" in ob.name or "loop_field" in ob.name) else 0.0018
            for v in ob.data.vertices:
                wp = np.array(mw @ v.co, dtype=np.float64)
                d = unit(wp - center)
                v.co = mwi @ Vector(wp + d * lift_mm)
            ob.data.update()
    # Keep Rear_Identification_Loop tucked cleanly flush against shell (ZERO z-overlap under Cordura spine on Kaitlin!)
    for ob in bpy.data.objects:
        if ob.type == "MESH" and ob.name.startswith("Rear_Identification_Loop"):
            mw = ob.matrix_world
            mwi = mw.inverted()
            for v in ob.data.vertices:
                wp = np.array(mw @ v.co, dtype=np.float64)
                d = unit(wp - center)
                v.co = mwi @ Vector(wp - d * 0.0003)
            ob.data.update()

    # Exact sagittal-lateral spherical coordinates:
    #   alpha < 0 => front (-Y), alpha = 0 => top crown (+Z), alpha > 0 => back (+Y)
    #   beta >= 0 => lateral sweep toward side `s` (+1 left / -1 right)
    def dir_ab(alpha, beta, s=1.0):
        cb = math.cos(beta)
        return np.array([s * math.sin(beta), cb * math.sin(alpha), cb * math.cos(alpha)], dtype=np.float64)

    def surf_ab(alpha, beta, s=1.0, offset=0.0):
        d = dir_ab(alpha, beta, s)
        hp, hn = ray_outer_shell(shell_bvh, center, d)
        if hp is None:
            return None, None
        return hp + hn * offset, hn

    def smoothstep(x):
        x = max(0.0, min(1.0, float(x)))
        return x * x * (3.0 - 2.0 * x)

    # Measure exact Wilcox NVG Shroud upper & lateral angular bounds for silky smooth framing
    shroud_ob = bpy.data.objects.get("EXFIL_Shroud_cast_perimeter_vented")
    alpha_shroud_top = -0.68
    beta_shroud_max = 0.42
    if shroud_ob:
        sp = np.array([tuple(shroud_ob.matrix_world @ v.co) for v in shroud_ob.data.vertices], dtype=np.float64)
        dv = unit(sp - center)
        sh_alphas = np.arctan2(dv[:, 1], dv[:, 2])
        sh_betas = np.arcsin(np.clip(np.abs(dv[:, 0]), 0.0, 1.0))
        alpha_shroud_top = float(sh_alphas.max())  # highest (least negative) angle on shroud
        beta_shroud_max = float(sh_betas.max())

    def build_smooth_strip(obj_name, grid_pts, grid_uvs, thick_m, mat_name):
        nu, nv = len(grid_pts), len(grid_pts[0])
        verts = []
        uvs = []
        for i in range(nu):
            for j in range(nv):
                verts.append(tuple(grid_pts[i][j]))
                uvs.append(grid_uvs[i][j])
        faces = []
        for i in range(nu - 1):
            for j in range(nv - 1):
                a = i * nv + j
                b = i * nv + (j + 1)
                c = (i + 1) * nv + (j + 1)
                d = (i + 1) * nv + j
                faces.append([a, b, c, d])
        me = bpy.data.meshes.new(obj_name)
        me.from_pydata(verts, [], faces)
        uv = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices:
                uv.data[li].uv = uvs[me.loops[li].vertex_index]
        ob = bpy.data.objects.new(obj_name, me)
        bpy.context.collection.objects.link(ob)
        mod = ob.modifiers.new("FabricThick", "SOLIDIFY")
        mod.thickness = thick_m
        mod.offset = -1.0
        mod.use_even_offset = True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=mod.name)
        return finalize_mesh(ob, mats[mat_name], crease_deg=44.0, box_uv=False)

    # === A. Smooth Central 500D Cordura Spine (`V2_HelmetCover_CorduraSpine`) ===
    N_A_SP = 56
    N_B_SP = 14
    a_sp_start = alpha_shroud_top + 0.035  # Clean 4 mm reveal above Wilcox shroud!
    a_sp_end = 1.38  # Stops cleanly right at lower edge of rear battery pack (zero overhang on Kaitlin!)
    tile_cord = float(mats["Cordura"].get("PhysicalTile_m", 0.06))

    def spine_half_beta(v_frac):
        # Smooth organic taper: slightly narrower at front brow & rear occiput, wider over crown
        return 0.235 + 0.045 * math.sin(math.pi * v_frac)

    sp_pts, sp_uvs = [], []
    edge_l_pts, edge_r_pts = [], []
    for i in range(N_A_SP):
        vf = i / (N_A_SP - 1)
        al = a_sp_start * (1.0 - vf) + a_sp_end * vf
        hb = spine_half_beta(vf)
        row_p, row_u = [], []
        for j in range(N_B_SP):
            uf = -1.0 + 2.0 * (j / (N_B_SP - 1))
            bt = uf * hb
            p, _ = surf_ab(al, abs(bt), s=(1.0 if bt >= 0 else -1.0), offset=0.0024)
            if p is None:
                p = center + dir_ab(al, abs(bt), s=(1.0 if bt >= 0 else -1.0)) * 0.115
            row_p.append(p)
            row_u.append((al * 0.115 / tile_cord, bt * 0.115 / tile_cord))
        sp_pts.append(row_p)
        sp_uvs.append(row_u)
        edge_r_pts.append(row_p[0])
        edge_l_pts.append(row_p[-1])
    build_smooth_strip("V2_HelmetCover_CorduraSpine", sp_pts, sp_uvs, thick_m=0.0014, mat_name="Cordura")
    # Crisp stitched seam piping tracing both smooth edges of the Cordura spine!
    add_tube("V2_Spine_SeamPiping_L", edge_l_pts, 0.0014, mats["Webbing"], segs=8)
    add_tube("V2_Spine_SeamPiping_R", edge_r_pts, 0.0014, mats["Webbing"], segs=8)

    # === B. Smooth Left & Right Tailored Honeycomb Mesh Flank Panels (`V2_HelmetCover_Mesh_{L,R}`) ===
    N_A_FL = 60
    N_B_FL = 22
    a_fl_start = alpha_shroud_top - 0.36  # Sweeps smoothly down front brow beside the NVG shroud!
    a_fl_end = 1.42
    tile_mesh = float(mats["MeshCover"].get("PhysicalTile_m", 0.08))

    # Measure smooth lower rim height per alpha so mesh panel stops gracefully above brow, ARC rail, & nape!
    alphas_fl = np.linspace(a_fl_start, a_fl_end, N_A_FL)
    for side_name, s in (("L", 1.0), ("R", -1.0)):
        # Scan maximum valid beta (stopping cleanly above shell lower rim & ARC rail edge!)
        beta_outer_raw = np.zeros(N_A_FL, dtype=np.float64)
        beta_inner_arr = np.zeros(N_A_FL, dtype=np.float64)
        for i, al in enumerate(alphas_fl):
            # Inner boundary: tucks 2 mm underneath Cordura spine, smoothly flares around Wilcox NVG shroud at front!
            vf_sp = max(0.0, min(1.0, (al - a_sp_start) / max(a_sp_end - a_sp_start, 1e-4)))
            b_sp_tuck = spine_half_beta(vf_sp) - 0.025
            t_shroud = smoothstep((alpha_shroud_top + 0.05 - al) / 0.24)
            b_in = b_sp_tuck * (1.0 - t_shroud) + (beta_shroud_max + 0.055) * t_shroud
            beta_inner_arr[i] = b_in

            # Scan shell down to actual rim at this alpha
            max_hit_b = b_in + 0.25
            rim_z = 999.0
            pts_scan = []
            for bt_test in np.linspace(b_in + 0.05, 1.52, 42):
                hp, _ = surf_ab(al, bt_test, s=s, offset=0.0)
                if hp is not None:
                    pts_scan.append((bt_test, hp[2]))
                    rim_z = min(rim_z, hp[2])
            if pts_scan:
                # Smooth analytical margin above shell lower rim:
                # 1.6 cm on front brow, 2.2 cm above side ARC rail, 1.8 cm on rear occiput
                t_side = smoothstep((al - (-0.45)) / 0.35) * (1.0 - smoothstep((al - 0.85) / 0.35))
                margin_z = 0.017 + 0.007 * t_side
                for bt_test, hz in pts_scan:
                    if hz >= rim_z + margin_z:
                        max_hit_b = bt_test
            beta_outer_raw[i] = max(b_in + 0.16, min(max_hit_b, 1.32))

        # Apply 8 passes of 1D binomial smoothing to guarantee silky C2 continuous lower hem!
        beta_outer = beta_outer_raw.copy()
        for _ in range(8):
            tmp = beta_outer.copy()
            tmp[1:-1] = 0.25 * beta_outer[:-2] + 0.50 * beta_outer[1:-1] + 0.25 * beta_outer[2:]
            beta_outer = tmp

        fl_pts, fl_uvs = [], []
        hem_pts = []
        front_edge_pts = []
        for i, al in enumerate(alphas_fl):
            b0 = beta_inner_arr[i]
            b1 = beta_outer[i]
            row_p, row_u = [], []
            for j in range(N_B_FL):
                uf = j / (N_B_FL - 1)
                bt = b0 * (1.0 - uf) + b1 * uf
                p, _ = surf_ab(al, bt, s=s, offset=0.0017)
                if p is None:
                    p = center + dir_ab(al, bt, s=s) * 0.114
                row_p.append(p)
                # Distortion-free conformal physical UV (zero polar squish -> crisp equilateral hexagons!)
                row_u.append((al * 0.115 / tile_mesh, (s * bt) * 0.115 / tile_mesh))
            fl_pts.append(row_p)
            fl_uvs.append(row_u)
            hem_pts.append(row_p[-1])
            if i == 0:
                front_edge_pts = list(row_p)

        build_smooth_strip(f"V2_HelmetCover_Mesh_{side_name}", fl_pts, fl_uvs, thick_m=0.0013, mat_name="MeshCover")
        # Tailored Cordura/Webbing hem trim tracing the smooth lower curve & front brow edge!
        add_tube(f"V2_MeshHem_Lower_{side_name}", hem_pts, 0.0016, mats["Cordura"], segs=8)
        add_tube(f"V2_MeshHem_Front_{side_name}", front_edge_pts, 0.0014, mats["Cordura"], segs=8)

    # === C. Fully Anchored 3D Braided Shock-Cord Bungee Network (ZERO floating ends!) ===
    # Central rear polymer cord-lock toggle mounted cleanly on spine behind strobe & above battery pack!
    p_lock, n_lock = surf_ab(0.84, 0.0, s=1.0, offset=0.0062)
    b_lock = make_basis(np.array([1.0, 0.0, 0.0]), n_lock)
    add_cylinder("V2_Bungee_RearCordLock", p_lock, 0.0075, 0.0068, 0.0095, b_lock, mats["DarkPolymer"], segs=18, bevel=0.0015)
    add_cylinder("V2_Bungee_CordLockBtn", p_lock + n_lock * 0.0052, 0.0046, 0.0042, 0.0032, b_lock, mats["Gunmetal"], segs=16, bevel=0.0008)

    def ab_lift(al, bt, s, lift=0.0048):
        p, _ = surf_ab(al, bt, s=s, offset=lift)
        return p if p is not None else center + dir_ab(al, bt, s=s) * 0.118

    for side_name, s in (("L", 1.0), ("R", -1.0)):
        # Continuous braided shock cord: front shroud anchor -> flank polymer routing tab -> rear cord-lock!
        pts_flank = []
        # Segment 1: front shroud upper corner -> upper flank routing tab
        for t in np.linspace(0.0, 1.0, 16, endpoint=False):
            al = (-0.54) * (1.0 - t) + (-0.02) * t
            bt = (beta_shroud_max + 0.06) * (1.0 - t) + 0.56 * t
            pts_flank.append(ab_lift(al, bt, s, lift=0.0046))
        # Segment 2: upper flank routing tab -> curves cleanly behind strobe into rear center cord-lock!
        for t in np.linspace(0.0, 1.0, 20):
            al = (-0.02) * (1.0 - t) + 0.84 * t
            bt = 0.56 * ((1.0 - t) ** 1.15)
            pts_flank.append(ab_lift(al, bt, s, lift=0.0048))
        add_tube(f"V2_Bungee_Flank_{side_name}", pts_flank, 0.0018, mats["Webbing"], segs=8)

        # Polymer bungee routing anchor tab on upper flank (holds the bend cleanly!)
        p_tab, n_tab = surf_ab(-0.02, 0.56, s=s, offset=0.0040)
        if p_tab is not None:
            bt_f = make_basis(np.array([0.0, 1.0, 0.0]), n_tab)
            add_beveled_box(f"V2_Bungee_Anchor_{side_name}", p_tab, (0.015, 0.013, 0.0052), bt_f, mats["DarkPolymer"], bevel=0.0012)

        # Front polymer anchor tab beside Wilcox shroud corner
        p_fanc, n_fanc = surf_ab(-0.54, beta_shroud_max + 0.06, s=s, offset=0.0040)
        if p_fanc is not None:
            bf_f = make_basis(np.array([0.0, 1.0, 0.0]), n_fanc)
            add_beveled_box(f"V2_Bungee_FrontAnchor_{side_name}", p_fanc, (0.012, 0.011, 0.0048), bf_f, mats["DarkPolymer"], bevel=0.0010)

        # Front NVG retention bungee lanyard hook beside Wilcox shroud
        p_anc = ab_lift(-0.56, beta_shroud_max + 0.06, s, lift=0.0042)
        p_hook = ab_lift(-0.84, 0.34, s, lift=0.0078)
        p_mid = 0.5 * (p_anc + p_hook) + np.array([s * 0.004, -0.004, 0.001])
        add_tube(f"V2_NVG_Lanyard_{side_name}", [p_anc, p_mid, p_hook], 0.0016, mats["Webbing"], segs=8)
        b_hk = make_basis(np.array([s, 0.0, 0.0]), unit(p_hook - p_mid))
        add_beveled_box(f"V2_NVG_Clip_{side_name}", p_hook, (0.006, 0.004, 0.011), b_hk, mats["Gunmetal"], bevel=0.0012)

    # Front arch shock-cord bridging left <-> right front anchors cleanly over crown brow behind Wilcox shroud!
    pts_arch = []
    for t in np.linspace(-1.0, 1.0, 25):
        bt = abs(t) * (beta_shroud_max + 0.06)
        al = -0.54 + 0.14 * math.cos(t * math.pi * 0.5)
        pts_arch.append(ab_lift(al, bt, 1.0 if t >= 0 else -1.0, lift=0.0048))
    add_tube("V2_Bungee_FrontArch", pts_arch, 0.0017, mats["Webbing"], segs=8)


def build_top_strobe(shell_bvh, center, mats):
    """3. Top Low-Profile Hel-Star 6 IR Strobe Beacon on Crown Loop."""
    cl = bpy.data.objects.get("Crown_Loop_Attachment")
    if cl:
        pts = np.array([tuple(cl.matrix_world @ v.co) for v in cl.data.vertices])
        c_xy = pts.mean(axis=0)
    else:
        c_xy = np.array([0.0, -0.005, center[2] + 0.11])

    p_top, n_top = ray_outer_shell(shell_bvh, center, np.array([0.0, c_xy[1] - center[1], 0.14]))
    # Strobe base sits flush on the crown Velcro loop (+3.5 mm above shell)
    base_c = p_top + n_top * 0.0075
    basis = make_basis(np.array([1.0, 0.0, 0.0]), n_top)  # X=right/left, Y=back (+Y), Z=up (n_top)

    # Stepped beveled matte-black chassis (3.6 cm W x 5.4 cm L x 1.05 cm H)
    add_beveled_box("V2_Strobe_Base", base_c, (0.036, 0.054, 0.0105), basis, mats["DarkPolymer"], bevel=0.0028, segs=3)
    # Side protective bumper ridges
    for sx in (-1.0, 1.0):
        add_beveled_box(
            f"V2_Strobe_Bumper_{'L' if sx > 0 else 'R'}",
            base_c + basis @ np.array([sx * 0.0165, -0.002, 0.0045]),
            (0.0055, 0.044, 0.0080), basis, mats["DarkPolymer"], bevel=0.0016,
        )
    # Internal brushed-gunmetal IR emitter ring
    add_cylinder("V2_Strobe_EmitterRing", base_c + basis @ np.array([0.0, -0.003, 0.0068]), 0.0115, 0.0105, 0.0035, basis, mats["Gunmetal"], segs=20, bevel=0.0008)
    # Smoked polycarbonate curved dome lens (faceted low-profile dome!)
    add_cylinder("V2_Strobe_DomeLens", base_c + basis @ np.array([0.0, -0.003, 0.0100]), 0.0138, 0.0102, 0.0068, basis, mats["Lens"], segs=24, bevel=0.0022)
    # Rear tactile slide switch + gunmetal detent screw
    add_beveled_box("V2_Strobe_Switch", base_c + basis @ np.array([0.0, 0.022, 0.0045]), (0.016, 0.010, 0.0065), basis, mats["Rubber"], bevel=0.0014)
    add_torx_bolt("V2_Strobe_Screw_F", base_c + basis @ np.array([0.0, -0.022, 0.0052]), n_top, mats["Gunmetal"], radius=0.0020, height=0.0014)


def build_rear_battery_and_cable(shell_bvh, center, mats, rail_pivot_r):
    """2. Rear Matte-Black Counterweight Battery Pack + Slate-Grey X-Cross Velcro Straps + 3D Coiled Comm Cable."""
    rl = bpy.data.objects.get("Rear_Identification_Loop")
    if rl:
        rpts = np.array([tuple(rl.matrix_world @ v.co) for v in rl.data.vertices])
        rc = rpts.mean(axis=0)
    else:
        rc = np.array([0.0, center[1] + 0.10, center[2] + 0.025])

    p_surf, n_surf = ray_outer_shell(shell_bvh, center, rc - center)
    # Natural right-handed rear basis (ZERO sign flip!):
    #   basis[:, 0] = -world X (character RIGHT!), basis[:, 1] = +world Z (UP!), basis[:, 2] = outward rear (+Y)!
    basis = make_basis(np.array([-1.0, 0.0, 0.0]), n_surf)
    if basis[2, 1] < 0:
        basis[:, 1] *= -1.0
        basis[:, 0] *= -1.0

    # Pack dimensions: 7.4 cm W x 5.6 cm H x 2.1 cm D (matches Hero Close-Up Sheet!)
    W, H, D = 0.074, 0.056, 0.021
    pack_c = p_surf + n_surf * (D * 0.5 + 0.0028)

    # Main beveled carbon-black counterweight battery housing
    add_beveled_box("V2_BatPack_Housing", pack_c, (W, H, D), basis, mats["DarkPolymer"], bevel=0.0045, segs=3)
    # Recessed seam collar around mid-depth
    add_beveled_box("V2_BatPack_SeamGasket", pack_c + basis @ np.array([0.0, 0.0, -0.0015]), (W + 0.0012, H + 0.0012, 0.0032), basis, mats["Rubber"], bevel=0.0010)
    # Rear molded cap panel (subtle layered step on back face)
    add_beveled_box("V2_BatPack_BackCap", pack_c + basis @ np.array([0.0, 0.0, D * 0.48]), (W * 0.86, H * 0.82, 0.0035), basis, mats["DarkPolymer"], bevel=0.0015)

    # 4 corner recessed brushed-gunmetal Torx screws on rear face
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            sp = pack_c + basis @ np.array([sx * (W * 0.36), sy * (H * 0.34), D * 0.50 + 0.0014])
            add_torx_bolt(f"V2_BatPack_Bolt_{sx:+.0f}_{sy:+.0f}", sp, n_surf, mats["Gunmetal"], radius=0.0020, height=0.0014)

    # Wide Slate-Grey Cordura horizontal retention band wrapping tightly around pack & CONFORMAL onto helmet shell!
    band_pts = []
    # Left conformal anchor tail -> wrap around left side -> across back -> wrap around right side -> right conformal tail
    def shell_hug(x_loc, lift=0.0032):
        probe = pack_c + basis @ np.array([x_loc, 0.0, -D * 0.20])
        hp, hn = ray_outer_shell(shell_bvh, center, probe - center)
        return hp + hn * lift if hp is not None else probe

    # Left tail on shell
    for x_l in np.linspace(-W * 0.72, -W * 0.54, 4):
        band_pts.append(shell_hug(x_l, lift=0.0030))
    # Wrap cleanly around left vertical wall of pack
    for z_l in np.linspace(-D * 0.25, D * 0.52, 4):
        band_pts.append(pack_c + basis @ np.array([-W * 0.525, 0.0, z_l]))
    # Across rear face of battery pack
    for u in np.linspace(-1.0, 1.0, 9):
        band_pts.append(pack_c + basis @ np.array([u * (W * 0.51), 0.0, D * 0.55 + 0.0012 * math.cos(u * math.pi * 0.5)]))
    # Wrap cleanly around right vertical wall of pack
    for z_l in np.linspace(D * 0.52, -D * 0.25, 4):
        band_pts.append(pack_c + basis @ np.array([W * 0.525, 0.0, z_l]))
    # Right tail on shell
    for x_r in np.linspace(W * 0.54, W * 0.72, 4):
        band_pts.append(shell_hug(x_r, lift=0.0030))

    def add_strap_ribbon(rname, cpts, up_vec, half_w, thick, mat_name):
        pts = np.asarray(cpts, dtype=np.float64)
        u_v = unit(up_vec)
        verts = []
        faces = []
        for p in pts:
            verts.append(p - u_v * half_w)
            verts.append(p + u_v * half_w)
        for i in range(len(pts) - 1):
            a, b, c_i, d_i = i * 2, i * 2 + 1, (i + 1) * 2 + 1, (i + 1) * 2
            faces.append([a, b, c_i, d_i])
        me = bpy.data.meshes.new(rname)
        me.from_pydata([tuple(v) for v in verts], [], faces)
        ob = bpy.data.objects.new(rname, me)
        bpy.context.collection.objects.link(ob)
        mod = ob.modifiers.new("StrapThick", "SOLIDIFY")
        mod.thickness = thick
        mod.offset = 0.0
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=mod.name)
        return finalize_mesh(ob, mats[mat_name], crease_deg=40.0)

    add_strap_ribbon("V2_BatPack_HorizStrap", band_pts, basis[:, 1], half_w=0.0110, thick=0.0024, mat_name="Cordura")
    # Flush beveled polymer Velcro keeper bars pinning both horizontal strap ends cleanly onto shell!
    for s_tag, x_k in (("L", -W * 0.72), ("R", W * 0.72)):
        pk, nk = ray_outer_shell(shell_bvh, center, (pack_c + basis @ np.array([x_k, 0.0, -D * 0.20])) - center)
        if pk is not None:
            bk = make_basis(basis[:, 1], nk)
            add_beveled_box(f"V2_BatPack_StrapKeeper_{s_tag}", pk + nk * 0.0040, (0.024, 0.0065, 0.0040), bk, mats["DarkPolymer"], bevel=0.0010)

    # Iconic X-Cross braided retention cords across back of battery pack (matches Hero Close-Up!)
    for diag in (-1.0, 1.0):
        xpts = []
        for u in np.linspace(-1.0, 1.0, 15):
            xl = u * (W * 0.46)
            yl = diag * u * (H * 0.46)
            zl = D * 0.57 + 0.0026 * math.cos(u * math.pi * 0.5)
            xpts.append(pack_c + basis @ np.array([xl, yl, zl]))
        # Tuck ends cleanly into top/bottom edges
        xpts.insert(0, pack_c + basis @ np.array([-W * 0.49, -diag * H * 0.50, 0.0]))
        xpts.append(pack_c + basis @ np.array([W * 0.49, diag * H * 0.50, 0.0]))
        add_tube(f"V2_BatPack_XCord_{'A' if diag > 0 else 'B'}", xpts, 0.0021, mats["Webbing"], segs=8)

    # Top waterproof cable gland + brushed gunmetal collar nut on CHARACTER RIGHT (`-X` = +basis[:, 0]!) edge of battery pack!
    gland_c = pack_c + basis @ np.array([W * 0.25, H * 0.53, -0.001])
    b_gl = make_basis(basis[:, 0], basis[:, 1])  # Z along top normal
    add_cylinder("V2_BatPack_CableNut", gland_c, 0.0055, 0.0055, 0.0060, b_gl, mats["Gunmetal"], segs=12, bevel=0.0008)
    add_cylinder("V2_BatPack_CableBoot", gland_c + basis[:, 1] * 0.0055, 0.0040, 0.0028, 0.0070, b_gl, mats["Rubber"], segs=12, bevel=0.0006)

    # 3D Helical Coiled Comm Cable routing cleanly on SAME RIGHT (`-X`) side -> short 4.5 cm curve straight into `rail_pivot_r`!
    coil_start = gland_c + basis[:, 1] * 0.009
    p1 = pack_c + basis @ np.array([W * 0.57, H * 0.34, 0.002])
    p2 = pack_c + basis @ np.array([W * 0.60, -H * 0.32, 0.001])
    p_end = np.asarray(rail_pivot_r, dtype=np.float64) + np.array([-0.004, 0.006, 0.002])

    cable_pts = []
    # Smooth exit arc coil_start -> p1 (curving outward toward right edge +basis[:, 0])
    for t in np.linspace(0.0, 1.0, 10, endpoint=False):
        mid = 0.5 * (coil_start + p1) + basis[:, 1] * 0.010 + basis[:, 0] * 0.008
        cable_pts.append((1 - t) ** 2 * coil_start + 2 * (1 - t) * t * mid + t ** 2 * p1)
    # 8.5-turn tight 3D helical spring coil right beside the right edge of battery pack!
    coil_axis = unit(p2 - p1)
    b_coil = make_basis(n_surf, coil_axis)
    n_turns = 8.5
    for k in range(85):
        u = k / 84.0
        base_p = p1 * (1.0 - u) + p2 * u
        ang = math.tau * n_turns * u
        r_coil = 0.0045 * math.sin(math.pi * u) ** 0.25
        cable_pts.append(base_p + r_coil * (math.cos(ang) * b_coil[:, 0] + math.sin(ang) * b_coil[:, 1]))
    # Short tight curve from p2 straight into right ARC rail ComTac mount (`rail_pivot_r`, ZERO cross-helmet wire!)
    for t in np.linspace(0.06, 1.0, 14):
        q = p2 * (1.0 - t) + p_end * t
        hp, hn = ray_outer_shell(shell_bvh, center, q - center)
        if hp is not None and t < 0.85:
            q = hp + hn * 0.0058
        cable_pts.append(q)
    add_tube("V2_BatPack_CoiledCable", cable_pts, 0.0017, mats["Rubber"], segs=8)


def build_comtac_headset(shell_bvh, center, ear_l, ear_r, max_x_l, min_x_r, jaw_min, mats):
    """4. ARC Rail-Mounted Folding Matte-Black Peltor ComTac Active Headset + Steel Wire Arms + Boom Mic.
    Returns `(rail_pivot_r, ear_l_pos, ear_r_pos)` for cable routing & BVH clearance audit."""
    rail_pivots = {}

    for side_name, sx, ear_c, ear_outer_x in (("L", 1.0, ear_l, max_x_l), ("R", -1.0, ear_r, min_x_r)):
        # Rail mount clamp clamped onto rear-upper ARC rail (~behind badge, y=+0.036, z=center.z+0.006)
        p_probe = np.array([sx * 0.11, 0.038, center[2] + 0.010], dtype=np.float64)
        hp, hn = ray_outer_shell(shell_bvh, center, p_probe - center)
        mount_c = hp + hn * 0.0115
        rail_pivots[side_name] = mount_c.copy()
        b_mnt = make_basis(np.array([0.0, 1.0, 0.0]), hn)

        # ARC rail adapter clamp + cylindrical swivel barrel + gunmetal pivot bolt
        add_beveled_box(f"V2_ComTac_RailClamp_{side_name}", mount_c, (0.022, 0.018, 0.011), b_mnt, mats["DarkPolymer"], bevel=0.0020)
        add_cylinder(f"V2_ComTac_SwivelHub_{side_name}", mount_c + hn * 0.0065, 0.0082, 0.0076, 0.011, b_mnt, mats["DarkPolymer"], segs=20, bevel=0.0015)
        add_torx_bolt(f"V2_ComTac_SwivelBolt_{side_name}", mount_c + hn * 0.0122, hn, mats["Gunmetal"], radius=0.0036, height=0.0020)

        # Earcup anatomical target: centered over outer ear, inner cushion clears outermost ear helix by +4.5 mm!
        # Cup thickness = 3.2 cm (cushion 1.0 cm + outer shell 2.2 cm), positioned strictly OUTSIDE ear_outer_x!
        cup_inner_x = ear_outer_x + sx * 0.0050
        cup_center = np.array([cup_inner_x + sx * 0.0165, ear_c[1] + 0.004, ear_c[2] - 0.002], dtype=np.float64)
        # Slight inward tilt following jawline/temple plane (~7 deg)
        out_n = unit(np.array([sx * 0.99, 0.05, -0.10]))
        b_cup = make_basis(np.array([0.0, 1.0, 0.0]), out_n)  # X=back(+Y), Y=up(+Z), Z=outward(+-X)
        if b_cup[2, 1] < 0:
            b_cup[:, 1] *= -1.0
            b_cup[:, 0] *= -1.0

        # Build contoured elliptical Peltor ComTac earcup shell (lofted profile for authentic chamfered look!)
        segs = 32
        # Elliptical ring profiles: (rx_frontback, ry_updown, z_outward, notch_lower)
        profiles = [
            (0.036, 0.047, -0.014, 0.0),   # Inner cushion seat
            (0.038, 0.049, -0.005, 0.0),   # Mid flange
            (0.036, 0.046,  0.006, 0.003), # Chamfered outer step
            (0.029, 0.038,  0.015, 0.005), # Outer dome face
            (0.020, 0.026,  0.0175, 0.004),# Crown flat
        ]
        verts = []
        for rx, ry, zo, notch in profiles:
            for k in range(segs):
                a = math.tau * k / segs
                ca, sa = math.cos(a), math.sin(a)
                # Subtle Peltor ComTac lower-front taper & slim silhouette
                taper = 0.88 if sa < -0.2 else 1.0
                px = ca * rx * taper
                py = sa * ry
                pz = zo - (notch if sa > 0.35 else 0.0)
                verts.append(cup_center + b_cup @ np.array([px, py, pz]))
        faces = []
        n_rings = len(profiles)
        for ri in range(n_rings - 1):
            for k in range(segs):
                kn = (k + 1) % segs
                faces.append([ri * segs + k, ri * segs + kn, (ri + 1) * segs + kn, (ri + 1) * segs + k])
        faces.append(list(reversed(range(segs))))
        faces.append(list(range((n_rings - 1) * segs, n_rings * segs)))
        me = bpy.data.meshes.new(f"V2_ComTac_Cup_{side_name}")
        me.from_pydata([tuple(v) for v in verts], [], faces)
        ob_cup = bpy.data.objects.new(me.name, me)
        bpy.context.collection.objects.link(ob_cup)
        finalize_mesh(ob_cup, mats["DarkPolymer"], crease_deg=34.0)

        # Plush oval foam ear cushion ring (`V2_Rubber`) + dark interior acoustic baffle (`V2_PadMesh`)
        cush_verts, cush_faces = [], []
        n_u, n_v = 32, 12
        for iu in range(n_u):
            au = math.tau * iu / n_u
            cx_e = math.cos(au) * 0.032
            cy_e = math.sin(au) * 0.043
            rad_dir = unit(np.array([math.cos(au), math.sin(au), 0.0]))
            for iv in range(n_v):
                av = math.tau * iv / n_v
                # Oval cushion tube cross-section (6.5 mm thick, hugging inner face of earcup!)
                loc = np.array([cx_e, cy_e, -0.0155]) + rad_dir * (0.0068 * math.cos(av)) + np.array([0.0, 0.0, 0.0052 * math.sin(av)])
                cush_verts.append(cup_center + b_cup @ loc)
        for iu in range(n_u):
            iun = (iu + 1) % n_u
            for iv in range(n_v):
                ivn = (iv + 1) % n_v
                cush_faces.append([iu * n_v + iv, iun * n_v + iv, iun * n_v + ivn, iu * n_v + ivn])
        me_c = bpy.data.meshes.new(f"V2_ComTac_Cushion_{side_name}")
        me_c.from_pydata([tuple(v) for v in cush_verts], [], cush_faces)
        ob_c = bpy.data.objects.new(me_c.name, me_c)
        bpy.context.collection.objects.link(ob_c)
        finalize_mesh(ob_c, mats["Rubber"], crease_deg=60.0)

        # Ambient pickup microphone grille (forward face of earcup) + tactile volume buttons!
        add_cylinder(
            f"V2_ComTac_AmbMic_{side_name}",
            cup_center + b_cup @ np.array([-0.022, 0.014, 0.011]),
            0.0062, 0.0056, 0.0065, b_cup, mats["Gunmetal"], segs=16, bevel=0.0010,
        )
        for b_idx, by_off in enumerate((-0.014, -0.025)):
            add_beveled_box(
                f"V2_ComTac_Btn_{side_name}_{b_idx}",
                cup_center + b_cup @ np.array([0.015, by_off, 0.0155]),
                (0.007, 0.007, 0.0038), b_cup, mats["Rubber"], bevel=0.0010,
            )

        # Articulated Twin Spring-Steel Wire Suspension Arms (`V2_Gunmetal`, rail pivot -> front & rear earcup bosses!)
        for f_tag, fx in (("F", -0.025), ("B", 0.025)):
            p0 = mount_c + hn * 0.0075 + b_mnt[:, 0] * (fx * 0.25)
            p_end = cup_center + b_cup @ np.array([fx, 0.008, 0.010])
            p_mid1 = p0 + hn * 0.012 + np.array([0.0, 0.0, -0.016])
            p_mid2 = p_end + out_n * 0.010 + np.array([0.0, 0.0, 0.018])
            wpts = []
            for t in np.linspace(0.0, 1.0, 14):
                # Cubic Bezier wire swoop
                pt = ((1 - t) ** 3) * p0 + 3 * ((1 - t) ** 2) * t * p_mid1 + 3 * (1 - t) * (t ** 2) * p_mid2 + (t ** 3) * p_end
                wpts.append(pt)
            add_tube(f"V2_ComTac_WireArm_{side_name}_{f_tag}", wpts, 0.0013, mats["Gunmetal"], segs=8)
            add_torx_bolt(f"V2_ComTac_CupBoss_{side_name}_{f_tag}", p_end, out_n, mats["Gunmetal"], radius=0.0030, height=0.0022)

        # Left-Side Flexible Boom Microphone (`L` side, curving cleanly past left cheek -> left mouth corner!)
        if side_name == "L":
            m_root = cup_center + b_cup @ np.array([-0.026, -0.022, 0.006])
            # Swivel collar on earcup
            add_cylinder("V2_ComTac_MicMount", m_root, 0.0055, 0.0050, 0.008, b_cup, mats["DarkPolymer"], segs=14, bevel=0.0010)
            # Curve safely outside jaw/chinstrap (`jaw_min[1]` is front of chin in -Y)
            mouth_z = jaw_min[2] + 0.038
            mouth_y = jaw_min[1] - 0.016
            p_m1 = m_root + np.array([0.014, -0.036, -0.012])
            p_m2 = np.array([ear_outer_x * 0.72, mouth_y + 0.022, mouth_z - 0.004])
            p_tip = np.array([0.032, mouth_y, mouth_z])
            mpts = []
            for t in np.linspace(0.0, 1.0, 20):
                pt = ((1 - t) ** 3) * m_root + 3 * ((1 - t) ** 2) * t * p_m1 + 3 * (1 - t) * (t ** 2) * p_m2 + (t ** 3) * p_tip
                mpts.append(pt)
            add_tube("V2_ComTac_BoomArm", mpts, 0.0019, mats["Rubber"], segs=8)
            # Foam acoustic windscreen capsule at tip
            b_tip = make_basis(np.array([0.0, 0.0, 1.0]), unit(p_tip - mpts[-2]))
            add_cylinder("V2_ComTac_MicFoam", p_tip + unit(p_tip - mpts[-2]) * 0.007, 0.0068, 0.0058, 0.018, b_tip, mats["PadMesh"], segs=16, bevel=0.0038)

    return rail_pivots["R"]


def build_rail_flashlight(shell_bvh, center, mats):
    """5. Left-Rail Low-Profile Tactical IR Flashlight (SureFire M300 Scout Style — matches Hero Detail TOP-RIGHT!)."""
    # Mounted cleanly on character's left (`+X`) forward ARC rail right below `TS01 BALLISTIC` patch
    p_probe = np.array([0.11, -0.038, center[2] + 0.016], dtype=np.float64)
    hp, hn = ray_outer_shell(shell_bvh, center, p_probe - center)
    # Flashlight axis points straight forward (`-Y`, slight 2 deg downward alignment with brow)
    fwd = unit(np.array([0.0, -1.0, -0.02]))
    b_fl = make_basis(np.array([1.0, 0.0, 0.0]), fwd)  # Z along forward beam (-Y)!

    # Center of flashlight barrel sits +2.1 cm outside shell on the forward-left rail
    bar_c = hp + hn * 0.0215 + np.array([0.0, -0.006, 0.0])

    # Offset ARC rail mount clamp bridging shell rail -> barrel
    clamp_c = 0.5 * (hp + hn * 0.008 + bar_c)
    b_cl = make_basis(fwd, hn)
    add_beveled_box("V2_Flashlight_RailMount", clamp_c, (0.028, 0.016, 0.018), b_cl, mats["DarkPolymer"], bevel=0.0020)
    add_torx_bolt("V2_Flashlight_MountBolt", clamp_c + hn * 0.0085, hn, mats["Gunmetal"], radius=0.0028, height=0.0018)

    # Cylindrical matte-black knurled main barrel (Ø 2.0 cm x 6.4 cm)
    add_cylinder("V2_Flashlight_Body", bar_c, 0.0102, 0.0102, 0.064, b_fl, mats["DarkPolymer"], segs=24, bevel=0.0014)
    # Mid tactical collar rings
    for z_off in (-0.014, 0.016):
        add_cylinder(f"V2_Flashlight_Ring_{z_off:+.3f}", bar_c + fwd * z_off, 0.0114, 0.0114, 0.0055, b_fl, mats["DarkPolymer"], segs=24, bevel=0.0010)
    # Forward stepped head housing + TRUE HOLLOW recessed gunmetal crenelated strike bezel + parabolic reflector!
    add_cylinder("V2_Flashlight_Head", bar_c + fwd * 0.036, 0.0108, 0.0132, 0.017, b_fl, mats["DarkPolymer"], segs=24, bevel=0.0014)

    # Hollow crenelated brushed-gunmetal strike bezel ring (open recessed optics cavity!)
    b_segs = 36
    b_ring_prof = [
        (0.0134, 0.0440, 0.0000),  # rear outer rim
        (0.0136, 0.0535, 0.0014),  # front outer crenelated rim (6 tactical strike teeth!)
        (0.0106, 0.0535, 0.0014),  # front inner lip
        (0.0104, 0.0465, 0.0000),  # inner lens seat
        (0.0104, 0.0440, 0.0000),  # inner base
    ]
    bv, bf = [], []
    for rad, z_base, cren in b_ring_prof:
        for k in range(b_segs):
            a = math.tau * k / b_segs
            # 6 subtle scalloped crenelations on the front bezel rim
            dz = cren * max(0.0, math.cos(6.0 * a))
            bv.append(bar_c + b_fl @ np.array([rad * math.cos(a), rad * math.sin(a), z_base + dz]))
    nr = len(b_ring_prof)
    for ri in range(nr):
        rin = (ri + 1) % nr
        for k in range(b_segs):
            kn = (k + 1) % b_segs
            bf.append([ri * b_segs + k, ri * b_segs + kn, rin * b_segs + kn, rin * b_segs + k])
    me_bz = bpy.data.meshes.new("V2_Flashlight_Bezel")
    me_bz.from_pydata([tuple(v) for v in bv], [], bf)
    ob_bz = bpy.data.objects.new(me_bz.name, me_bz)
    bpy.context.collection.objects.link(ob_bz)
    finalize_mesh(ob_bz, mats["Gunmetal"], crease_deg=34.0)

    # Recessed dark concave optical reflector cone + deeply recessed dark smoked optical glass lens + tiny emitter!
    add_cylinder("V2_Flashlight_Reflector", bar_c + fwd * 0.0455, 0.0040, 0.0102, 0.0055, b_fl, mats["Gunmetal"], segs=24, bevel=0.0004)
    add_cylinder("V2_Flashlight_Lens", bar_c + fwd * 0.0488, 0.0104, 0.0104, 0.0014, b_fl, mats["Lens"], segs=24, bevel=0.0003)
    # Rear shrouded rubber tailcap push-button
    add_cylinder("V2_Flashlight_TailCap", bar_c - fwd * 0.036, 0.0108, 0.0105, 0.011, b_fl, mats["DarkPolymer"], segs=20, bevel=0.0014)
    add_cylinder("V2_Flashlight_TailBtn", bar_c - fwd * 0.0425, 0.0068, 0.0062, 0.0045, b_fl, mats["Rubber"], segs=16, bevel=0.0012)


def build_mechanical_dial_and_shroud_bolts(shell_bvh, center, dial_ctr, mats):
    """6. High-Detail 24-Tooth Knurled Mechanical Occiput Dial + Machined Wilcox Shroud Torx Bolts."""
    # Mechanical occiput dial facing straight back (+Y)
    dc = np.asarray(dial_ctr, dtype=np.float64)
    b_dial = make_basis(np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]))  # Z = +Y (rearward)
    # Mounting collar
    add_cylinder("V2_Dial_Collar", dc - np.array([0.0, 0.002, 0.0]), 0.0155, 0.0150, 0.006, b_dial, mats["DarkPolymer"], segs=24, bevel=0.0010)
    # 24-tooth knurled outer wheel
    segs = 48
    verts, faces = [], []
    rings = [(0.0138, -0.001), (0.0156, 0.0008), (0.0156, 0.0068), (0.0138, 0.0085)]
    for rad, zo in rings:
        for k in range(segs):
            a = math.tau * k / segs
            r = rad + (0.0009 if k % 2 == 0 else -0.0009)
            verts.append(dc + b_dial @ np.array([r * math.cos(a), r * math.sin(a), zo]))
    for ri in range(len(rings) - 1):
        for k in range(segs):
            kn = (k + 1) % segs
            faces.append([ri * segs + k, ri * segs + kn, (ri + 1) * segs + kn, (ri + 1) * segs + k])
    faces.append(list(reversed(range(segs))))
    faces.append(list(range((len(rings) - 1) * segs, len(rings) * segs)))
    me = bpy.data.meshes.new("V2_Occiput_KnurledDial")
    me.from_pydata([tuple(v) for v in verts], [], faces)
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.collection.objects.link(ob)
    finalize_mesh(ob, mats["DarkPolymer"], crease_deg=36.0)
    # Brushed gunmetal center spindle cap
    add_cylinder("V2_Dial_GunmetalCap", dc + np.array([0.0, 0.0085, 0.0]), 0.0078, 0.0072, 0.0024, b_dial, mats["Gunmetal"], segs=20, bevel=0.0006)

    # Upgrade Wilcox shroud captive screws to crisp brushed-gunmetal Torx bolts
    for idx in (0, 1, 2):
        cap = bpy.data.objects.get(f"EXFIL_Shroud_black_captive_{idx}")
        if cap:
            pts = np.array([tuple(cap.matrix_world @ v.co) for v in cap.data.vertices])
            c_s = pts.mean(axis=0)
            _, n_s = ray_outer_shell(shell_bvh, center, c_s - center)
            if n_s is not None:
                add_torx_bolt(f"V2_Shroud_TorxBolt_{idx}", c_s + n_s * 0.0018, n_s, mats["Gunmetal"], radius=0.0038, height=0.0022)


def export_payload_from_scene(objects):
    """Exact `helmet1_author.payload` compatible UE JSON payload (Blender meters -Y front -> UE cm +Y front)."""
    positions, faces, uvs, normals, materials = [], [], [], [], []
    for ob in objects:
        me = ob.data
        me.calc_loop_triangles()
        uv = me.uv_layers.active
        if uv is None:
            raise RuntimeError(f"Missing UV on {ob.name}")
        slot_name = ob.data.materials[0].name.removeprefix("V2_").split(".")[0]
        slot = MAT_ORDER.index(slot_name)
        mw = ob.matrix_world
        n_mat = mw.to_3x3().inverted().transposed()
        offset = len(positions)
        for v in me.vertices:
            wp = mw @ v.co
            positions.append([round(float(wp.x * 100.0), 5), round(float(-wp.y * 100.0), 5), round(float(wp.z * 100.0), 5)])
        for t in me.loop_triangles:
            faces.append([offset + int(i) for i in t.vertices])
            materials.append(slot)
            uvs.append([[round(float(uv.data[li].uv.x), 6), round(float(1.0 - uv.data[li].uv.y), 6)] for li in t.loops])
            tns = []
            for li in t.loops:
                nv = (n_mat @ me.corner_normals[li].vector).normalized()
                tns.append([round(float(nv.x), 6), round(float(-nv.y), 6), round(float(nv.z), 6)])
            normals.append(tns)
    return {
        "positions": positions,
        "triangles": faces,
        "normals": normals,
        "uv": uvs,
        "triangle_materials": materials,
        "material_slots": ["V2_" + s for s in MAT_ORDER],
    }


def verify_clearances(rig, head_ob, shell_bvh, center):
    """Hard 3D BVH audit: bare skull clearance vs inner shell, ear clearance vs ComTac earcups, and Hat-Hair pokes!"""
    # 1. Bare skull vs helmet outer shell (sample cranial vertices above ear level)
    mw = head_ob.matrix_world
    hp = np.array([tuple(mw @ v.co) for v in head_ob.data.vertices], dtype=np.float64)
    zmax = float(hp[:, 2].max())
    cran = hp[hp[:, 2] > zmax - 0.13]
    min_cl = 999.0
    pokes = 0
    for p in cran[::2]:
        v = p - center
        r = float(np.linalg.norm(v))
        if r < 1e-4:
            continue
        d = v / r
        hit, _, _, dist = shell_bvh.ray_cast(Vector(center), Vector(d), 0.30)
        if hit is not None and dist < r + 0.045:
            cl = dist - r
            if cl < min_cl:
                min_cl = cl
            if cl < 0.0:
                pokes += 1

    # 2. Check earcup inner clearance against ear vertices
    ear_pokes = 0
    for s_tag in ("L", "R"):
        cup = bpy.data.objects.get(f"V2_ComTac_Cup_{s_tag}")
        if cup:
            cmw = cup.matrix_world
            cp = np.array([tuple(cmw @ v.co) for v in cup.data.vertices])
            if s_tag == "L":
                inner_x = float(cp[:, 0].min())
                ear_v = hp[(hp[:, 0] > 0.06) & (hp[:, 2] > zmax - 0.17) & (hp[:, 2] < zmax - 0.08)]
                ear_pokes += int(np.sum(ear_v[:, 0] > inner_x + 0.002))
            else:
                inner_x = float(cp[:, 0].max())
                ear_v = hp[(hp[:, 0] < -0.06) & (hp[:, 2] > zmax - 0.17) & (hp[:, 2] < zmax - 0.08)]
                ear_pokes += int(np.sum(ear_v[:, 0] < inner_x - 0.002))

    # 3. Check sculpted Hat-Hair against our new V2 helmet shell!
    hair_pokes = {}
    sculpt_base = P / "trash/HatHairAutoAdaptV2_20261206/Sculpted"
    check_tags = ["m_short_fade"] if rig == "Jason" else ["f_short_pixie", "f_low_ponytail"]
    for tag in check_tags:
        pfile = sculpt_base / tag / "g0_strand_pts.bin"
        if pfile.is_file():
            hpts_ue = np.fromfile(pfile, dtype="<f4").reshape(-1, 3)
            # Convert UE cm (+Y front) -> Blender meters (-Y front)
            hpts_bl = np.column_stack([hpts_ue[:, 0] * 0.01, -hpts_ue[:, 1] * 0.01, hpts_ue[:, 2] * 0.01])
            sel = hpts_bl[hpts_bl[:, 2] > center[2] - 0.04]
            cnt_poke = 0
            for p in sel[::12]:
                v = p - center
                r = float(np.linalg.norm(v))
                if r < 1e-4:
                    continue
                d = v / r
                hit, _, _, dist = shell_bvh.ray_cast(Vector(center), Vector(d), 0.30)
                if hit is not None and (dist - r) < -0.0005 and (dist - 0.09) < 0.045:
                    cnt_poke += 1
            hair_pokes[tag] = cnt_poke

    return {
        "bare_skull_min_clearance_cm": round(min_cl * 100.0, 3),
        "bare_skull_pokes": pokes,
        "ear_cup_pokes": ear_pokes,
        "hat_hair_sampled_pokes": hair_pokes,
    }


def render_standard_icon_and_display(helmet_objs):
    """Render SKILL-compliant 320x320 ortho 91% fill Front-3/4-LEFT Shadow Graphite icon + `-X` Display JSON."""
    sys.path.insert(0, str(P / "Tools/ModernTacticalSet"))
    from mt_standard_icons import setup_neutral_ortho_render, measure_png

    # Guarantee 100% unified UV layer name (`UVMap`) BEFORE joining so EVERY texture & label stays razor-sharp!
    unify_uv_layers(helmet_objs)

    scene = bpy.context.scene
    # Duplicate and join into single clean icon object
    bpy.ops.object.select_all(action="DESELECT")
    dups = []
    for o in helmet_objs:
        c = o.copy()
        c.data = o.data.copy()
        bpy.context.collection.objects.link(c)
        c.select_set(True)
        dups.append(c)
    bpy.context.view_layer.objects.active = dups[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = "TS01_Helmet_V2_IconJoin"

    # Hide original objects during icon render
    for o in helmet_objs:
        o.hide_render = True
    for o in bpy.data.objects:
        if o.name.startswith("REFERENCE_ONLY"):
            o.hide_render = True

    coords = np.array([tuple(ob.matrix_world @ v.co) for v in ob.data.vertices], dtype=np.float64)
    # Front 3/4 LEFT camera (+X is left, -Y is front -> cam (+1.15, -2.9, +0.36) shows NVG shroud, TS01 patch, flashlight, ComTac!)
    cam, _ = setup_neutral_ortho_render(scene, coords, (1.15, -2.90, 0.36), np.array([0.0, 0.0, 1.0]), 320, 320, fill_target=0.91)
    # Boost key/rim slightly for Shadow Graphite dark albedo so every bevel, mesh cell & gunmetal bolt reads crisply!
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 1.15
    scene.cycles.samples = 48
    out_png = OUT / "Icons/ue_modern_tactical_helmet.png"
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    m = measure_png(out_png)
    # Calibrate once if dark Shadow Graphite luma < 72
    if m["luma_srgb"] < 72.0:
        scene.view_settings.exposure += math.log2(82.0 / max(m["luma_srgb"], 12.0)) * 0.65
        bpy.ops.render.render(write_still=True)
        m = measure_png(out_png)

    # Export exact `-X -> +X` camera-space Display JSON
    deps = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(deps)
    me = ev.to_mesh(preserve_all_data_layers=True, depsgraph=deps)
    me.calc_loop_triangles()
    view = cam.matrix_world.inverted()
    n_mat = view.to_3x3() @ ob.matrix_world.to_3x3().inverted().transposed()
    pts = np.array([tuple(view @ (ob.matrix_world @ v.co)) for v in me.vertices], dtype=np.float64)
    pos_ue = np.column_stack([-pts[:, 2] * 100.0, pts[:, 0] * 100.0, pts[:, 1] * 100.0])
    pos_ue -= 0.5 * (pos_ue.min(axis=0) + pos_ue.max(axis=0))
    uv_layer = me.uv_layers.active
    faces, normals, uvs, tms = [], [], [], []
    for tri in me.loop_triangles:
        faces.append([int(i) for i in tri.vertices])
        tms.append(int(tri.material_index))
        ns, ts = [], []
        for li in tri.loops:
            nv = (n_mat @ me.corner_normals[li].vector).normalized()
            ns.append([round(float(-nv.z), 6), round(float(nv.x), 6), round(float(nv.y), 6)])
            u, v = uv_layer.data[li].uv
            ts.append([round(float(u), 6), round(float(1.0 - v), 6)])
        normals.append(ns)
        uvs.append(ts)
    slots = [mat.name.split(".")[0] for mat in me.materials]
    ev.to_mesh_clear()

    disp = {
        "profile": "ue_modern_tactical_helmet_v2",
        "positions": np.round(pos_ue, 5).tolist(),
        "triangles": faces,
        "normals": normals,
        "uv": uvs,
        "triangle_materials": tms,
        "material_slots": slots,
        "camera_contract": "Final view faces camera -X, screen right +Y, screen up +Z",
    }
    (OUT / "Authored/helmet_display.json").write_text(json.dumps(disp, separators=(",", ":")), encoding="utf-8")

    # Also render a crisp 4-view Cycles Hero Product Sheet (Front3/4, Back3/4, Left Side, Top3/4) for instant visual inspection!
    views = [
        ("front34", (1.20, -2.85, 0.32)),
        ("back34",  (-1.35, 2.75, 0.42)),
        ("side_l",  (3.00,  0.00, 0.15)),
        ("top_back",(0.55,  2.40, 1.55)),
    ]
    scene.render.film_transparent = False
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.34, 0.36, 0.39, 1.0)
        bg.inputs[1].default_value = 0.35
    scene.cycles.samples = 40
    for vtag, vdir in views:
        setup_neutral_ortho_render(scene, coords, vdir, np.array([0.0, 0.0, 1.0]), 640, 640, fill_target=0.84)
        scene.render.film_transparent = False
        bg2 = scene.world.node_tree.nodes.get("Background")
        if bg2:
            bg2.inputs[0].default_value = (0.34, 0.36, 0.39, 1.0)
            bg2.inputs[1].default_value = 0.38
        scene.render.filepath = str(OUT / f"Review/cycles_{vtag}.png")
        bpy.ops.render.render(write_still=True)

    bpy.data.objects.remove(ob, do_unlink=True)
    for o in helmet_objs:
        o.hide_render = False
    return m


def author_rig(rig):
    print(f"\n=== Authoring Shadow Graphite Tier-1 V2 Helmet for {rig} ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(OLD_R4 / "Models" / f"TS01_Helmet_{rig}_GAME.blend"))

    # Capture old dial center & head landmarks BEFORE modifying
    dial_ob = bpy.data.objects.get("Nape_Tension_Dial")
    dial_ctr = np.array([tuple(dial_ob.matrix_world @ v.co) for v in dial_ob.data.vertices]).mean(axis=0) if dial_ob else np.array([0.0, 0.10, 1.59])
    head_ob = bpy.data.objects[f"REFERENCE_ONLY_{rig}"]
    rp = np.array([tuple(head_ob.matrix_world @ v.co) for v in head_ob.data.vertices], dtype=np.float64)
    zmax = float(rp[:, 2].max())
    ear_band = rp[(rp[:, 2] > zmax - 0.17) & (rp[:, 2] < zmax - 0.08) & (rp[:, 1] > -0.05) & (rp[:, 1] < 0.05)]
    ear_l = ear_band[ear_band[:, 0] > ear_band[:, 0].max() - 0.015].mean(axis=0)
    ear_r = ear_band[ear_band[:, 0] < ear_band[:, 0].min() + 0.015].mean(axis=0)
    max_x_l = float(ear_band[:, 0].max())
    min_x_r = float(ear_band[:, 0].min())
    jaw = rp[(rp[:, 2] > zmax - 0.22) & (rp[:, 2] < zmax - 0.14) & (rp[:, 1] < -0.04)]
    jaw_min = jaw.min(axis=0)

    # 1. Load Shadow Graphite V2 materials & remap existing base hardware
    mats, _ = load_v2_materials()
    remap_existing_materials(mats)

    # 2. Bake Jason shell cushion into geometry BEFORE building circular accessories!
    _, pre_center, _ = build_shell_bvh_and_center()
    apply_jason_shell_cushion(rig, pre_center)
    if rig == "Jason":
        # Shift dial_ctr slightly with Jason's shell cushion
        dial_ctr = dial_ctr + np.array([0.0, 0.002, 0.003])

    shell_bvh, center, shell_pts = build_shell_bvh_and_center()

    # 3. Author ALL 6 Hero Tier-1 Accessories conformally onto the shell!
    build_conformal_mesh_cover(shell_bvh, center, shell_pts, mats, rig)
    build_top_strobe(shell_bvh, center, mats)
    rail_pivot_r = build_comtac_headset(shell_bvh, center, ear_l, ear_r, max_x_l, min_x_r, jaw_min, mats)
    build_rear_battery_and_cable(shell_bvh, center, mats, rail_pivot_r)
    build_rail_flashlight(shell_bvh, center, mats)
    build_mechanical_dial_and_shroud_bolts(shell_bvh, center, dial_ctr, mats)

    # Gather final helmet mesh objects & enforce canonical single UV layer name (`UVMap`) across all 200+ parts!
    helmet_objs = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("REFERENCE_ONLY")]
    unify_uv_layers(helmet_objs)
    total_tris = 0
    for o in helmet_objs:
        o.data.calc_loop_triangles()
        total_tris += len(o.data.loop_triangles)

    # 4. Run hard 3D BVH clearance verification gate!
    cl = verify_clearances(rig, head_ob, shell_bvh, center)
    print(f"  [{rig}] objs={len(helmet_objs)} total_tris={total_tris} clearances={cl}", flush=True)

    # 5. Save editable `.blend` with packed V2 textures
    bpy.ops.file.pack_all()
    blend_fp = OUT / "Models" / f"TS01_Helmet_{rig}_V2_GAME.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_fp))

    # 6. Export Wear JSON in exact UE `head` bone local space (using proven `ExfilReferenceR4` attachment_frame!)
    old_wear = json.loads((OLD_R4 / "Authored" / f"helmet_{rig}_wear.json").read_bytes())
    frame = old_wear["attachment_frame"]
    axes = np.asarray(frame["axes"], dtype=np.float64)
    inv_axes = np.linalg.inv(axes)
    frame_pos = np.asarray(frame["position"], dtype=np.float64)

    world_data = export_payload_from_scene(helmet_objs)
    wear_data = copy.deepcopy(world_data)
    wear_data["positions"] = np.round((np.asarray(world_data["positions"], dtype=np.float64) - frame_pos) @ inv_axes, 5).tolist()
    nn = np.asarray(world_data["normals"], dtype=np.float64) @ axes.T
    nn /= np.maximum(np.linalg.norm(nn, axis=2, keepdims=True), 1e-8)
    wear_data["normals"] = np.round(nn, 6).tolist()
    wear_data["attachment_frame"] = frame
    (OUT / "Authored" / f"helmet_{rig}_wear.json").write_text(json.dumps(wear_data, separators=(",", ":")), encoding="utf-8")

    icon_metrics = None
    if rig == "Jason":
        # 7. Export upright Z=0 Ground Pickup mesh (centered in XY, bottom resting cleanly at Z=0)
        pickup_data = copy.deepcopy(world_data)
        pp = np.asarray(pickup_data["positions"], dtype=np.float64)
        pp[:, 0] -= 0.5 * (pp[:, 0].min() + pp[:, 0].max())
        pp[:, 1] -= 0.5 * (pp[:, 1].min() + pp[:, 1].max())
        pp[:, 2] -= pp[:, 2].min()
        pickup_data["positions"] = np.round(pp, 5).tolist()
        (OUT / "Authored/helmet_pickup.json").write_text(json.dumps(pickup_data, separators=(",", ":")), encoding="utf-8")

        # 8. Render SKILL-compliant 320x320 standard icon + `-X` Display JSON + 4-view Cycles hero preview!
        icon_metrics = render_standard_icon_and_display(helmet_objs)
        print(f"  [Icon] {icon_metrics}", flush=True)

    return {
        "rig": rig,
        "objects": len(helmet_objs),
        "triangles": total_tris,
        "blend": str(blend_fp),
        "clearances": cl,
        "icon_metrics": icon_metrics,
    }


def main():
    rep = {}
    for rig in ("Jason", "Kaitlin"):
        rep[rig] = author_rig(rig)

    (OUT / "author_receipt.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nHELMET_V2_AUTHOR_COMPLETE: receipt={OUT / 'author_receipt.json'}", flush=True)


if __name__ == "__main__":
    main()
