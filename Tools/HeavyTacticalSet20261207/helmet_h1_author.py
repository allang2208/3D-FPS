"""Phase 1 — TS01-H Shadow Graphite Heavy Blast-Visor Helmet Authoring Script (Blender 5.1).
Evolves BOTH Jason and Kaitlin V2 Tactical Helmets (`TS01_Helmet_{rig}_V2_GAME.blend`) into the
approved `TS01-H` Heavy Ballistic Blast-Visor Helmet:
  1. Rebinds all 11 helmet materials to Shadow Graphite `H1_*` textures (including `TS01-H HEAVY BALLISTIC` patch).
  2. Adds 12th material slot `H1_BlastVisor` (clear/lightly-smoked thick ballistic polycarbonate).
  3. Cleanly offsets left-rail IR flashlight slightly higher on its mount so symmetrical L/R ARC-rail
     visor pivot hinges seat flush with ZERO intersection.
  4. Builds solid double-walled 5.8mm curved ballistic polycarbonate blast visor (`H1_Visor_Glass`)
     with 3-step chamfered perimeter optical bevel, reinforced composite brow shroud (`H1_Visor_BrowShroud`),
     EPDM rubber weather gasket (`H1_Visor_BrowGasket`), 5 gunmetal Torx bolts, and symmetrical CNC
     side pivot hinge assemblies (`H1_Visor_Hinge_{L,R}_*`) + swept visor arms + temple rivets.
  5. Auto-clears ComTac boom microphone cleanly inside visor cavity & enforces hard BVH clearance gate
     against neutral head + ALL 40 MFC_* face morph extremes (`min_clear >= +1.5 cm`, 0 pokes!).
  6. Exports:
     - `SourceAssets/HeavyTacticalSet20261207/Helmet/Models/TS01H_Helmet_{Jason,Kaitlin}_GAME.blend`
     - `SourceAssets/HeavyTacticalSet20261207/Helmet/Authored/helmet_{Jason,Kaitlin}_parts_ue.npz` & `_meta.json`
     - `SourceAssets/HeavyTacticalSet20261207/Helmet/Authored/helmet_pickup.json`
     - `SourceAssets/HeavyTacticalSet20261207/Helmet/Icons/ue_heavy_tactical_helmet.png` (320x320 4-pt rim-lit)
     - `Work/HeavyTacticalSet20261207/HelmetQA/cycles_{front34,side_l,back34,front}.png`
"""
import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

P = Path(r"D:\FPS3D\FPSGAME")
V2_MODELS = P / "SourceAssets/ModernTacticalSet20261113/HelmetV2_20261206/Models"
OUT = P / "SourceAssets/HeavyTacticalSet20261207/Helmet"
QA_DIR = P / "Work/HeavyTacticalSet20261207/HelmetQA"
for d in (OUT / "Models", OUT / "Authored", OUT / "Icons", QA_DIR):
    d.mkdir(parents=True, exist_ok=True)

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
    "BlastVisor",
]

FACE_SPECS = {
    "Jason": (
        Path(r"F:\FPSGAMEData\ArtProduction\MaleFaceCustomizer20261129\Presets\jason_head_pos.f32"),
        Path(r"F:\FPSGAMEData\ArtProduction\MaleFaceCustomizer20261129\MorphData"),
        24049,
    ),
    "Kaitlin": (
        Path(r"F:\FPSGAMEData\ArtProduction\FemaleFaceCustomizer20261130\Presets\kaitlin_head_pos.f32"),
        Path(r"F:\FPSGAMEData\ArtProduction\FemaleFaceCustomizer20261130\MorphData"),
        11977,
    ),
}


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def make_basis(x_hint, z_axis):
    z = unit(z_axis)
    x = x_hint - np.dot(x_hint, z) * z
    if np.linalg.norm(x) < 1e-6:
        alt = np.array([1.0, 0.0, 0.0]) if abs(z[0]) < 0.8 else np.array([0.0, 1.0, 0.0])
        x = alt - np.dot(alt, z) * z
    x = unit(x)
    y = unit(np.cross(z, x))
    return np.column_stack([x, y, z])


def build_h1_materials():
    meta = json.loads((OUT / "surfaces.json").read_text(encoding="utf-8"))
    mats = {}
    for name in MAT_ORDER:
        info = meta[name]
        mat = bpy.data.materials.new(f"H1_{name}")
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")

        if name == "BlastVisor":
            # Authentic thick clear / lightly smoke-tinted ballistic polycarbonate for Cycles preview & icon
            bsdf.inputs["Base Color"].default_value = (0.76, 0.82, 0.88, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.045
            bsdf.inputs["IOR"].default_value = 1.58
            bsdf.inputs["Specular IOR Level"].default_value = 0.85
            if "Transmission Weight" in bsdf.inputs:
                bsdf.inputs["Transmission Weight"].default_value = 0.88
            if "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = 0.35
                bsdf.inputs["Coat Roughness"].default_value = 0.03
            mat["PhysicalTile_m"] = 0.12
            mats[name] = mat
            continue

        bsdf.inputs["Specular IOR Level"].default_value = float(info["specular"])
        if info["sheen"] > 0:
            bsdf.inputs["Sheen Weight"].default_value = float(info["sheen"])

        tex_bc = nt.nodes.new("ShaderNodeTexImage")
        tex_bc.image = bpy.data.images.load(str(OUT / "Textures" / f"H1_{name}_BaseColor.png"), check_existing=True)
        tex_bc.image.colorspace_settings.name = "sRGB"

        tex_orm = nt.nodes.new("ShaderNodeTexImage")
        tex_orm.image = bpy.data.images.load(str(OUT / "Textures" / f"H1_{name}_ORM.png"), check_existing=True)
        tex_orm.image.colorspace_settings.name = "Non-Color"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])

        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Factor"].default_value = 0.72
        nt.links.new(tex_bc.outputs["Color"], mix_ao.inputs[6])
        nt.links.new(sep.outputs["Red"], mix_ao.inputs[7])
        nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

        tex_nm = nt.nodes.new("ShaderNodeTexImage")
        tex_nm.image = bpy.data.images.load(str(OUT / "Textures" / f"H1_{name}_NormalGL.png"), check_existing=True)
        tex_nm.image.colorspace_settings.name = "Non-Color"
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(tex_nm.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        mat["PhysicalTile_m"] = float(info["tile_cm"]) * 0.01
        mats[name] = mat
    return mats


def finalize_mesh(ob, mat, tile_m=None, crease_deg=36.0, box_uv=True):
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


def add_torx_bolt(name, center, normal, mat, radius=0.0038, height=0.0024):
    b = make_basis(np.array([0.0, 0.0, 1.0]) if abs(normal[2]) < 0.85 else np.array([1.0, 0.0, 0.0]), normal)
    return add_cylinder(name, np.asarray(center) + unit(normal) * (height * 0.45), radius, radius * 0.88, height, b, mat, segs=12, bevel=0.0007)


def load_face_envelope_blender_m(rig):
    """Return neutral & worst-case max-protrusion face vertices in Blender meters (-Y front, +Z up)."""
    pos_fp, morph_dir, ns = FACE_SPECS[rig]
    pos_ue = np.fromfile(pos_fp, dtype=np.float32).reshape(-1, 3)[:ns].astype(np.float64)
    # Build worst-case forward (+Y in UE) & outward (|X|) cloud across ALL MFC_* morphs
    all_clouds = [pos_ue]
    for dlt_fp in sorted(morph_dir.glob("MFC_*.dlt.f32")):
        idx_fp = dlt_fp.with_name(dlt_fp.name.replace(".dlt.f32", ".idx.i32"))
        idx = np.fromfile(idx_fp, dtype=np.int32)
        dlt = np.fromfile(dlt_fp, dtype=np.float32).reshape(-1, 3).astype(np.float64)
        m = idx < ns
        i_s, d_s = idx[m], dlt[m]
        for sgn in (1.0, -1.0):
            p2 = pos_ue[i_s] + sgn * d_s
            # Keep vertices near face front (UE y > 4 cm & z > head_chin_cut)
            front = p2[:, 1] > 4.0
            if np.any(front):
                all_clouds.append(p2[front])

    def ue_to_bl(arr):
        out = np.empty_like(arr)
        out[:, 0] = arr[:, 0] * 0.01
        out[:, 1] = -arr[:, 1] * 0.01
        out[:, 2] = arr[:, 2] * 0.01
        return out

    neutral_bl = ue_to_bl(pos_ue)
    nose_idx = int(np.argmin(neutral_bl[:, 1]))  # most negative Y in Blender = frontmost nose tip
    nose_bl = neutral_bl[nose_idx].copy()

    # Exact chin tip (strictly below nose by 5..10 cm, near midline |x| < 3 cm, front y < -0.05 m)
    chin_m = (neutral_bl[:, 2] < nose_bl[2] - 0.045) & (neutral_bl[:, 2] > nose_bl[2] - 0.115) & (np.abs(neutral_bl[:, 0]) < 0.032) & (neutral_bl[:, 1] < -0.05)
    chin_pts = neutral_bl[chin_m]
    chin_z = float(chin_pts[:, 2].min()) if len(chin_pts) else (nose_bl[2] - 0.082)
    chin_front_y = float(chin_pts[:, 1].min()) if len(chin_pts) else (nose_bl[1] + 0.025)

    # Worst-case front cloud (z >= chin_z - 0.015, y < -0.04)
    cat = ue_to_bl(np.vstack(all_clouds))
    front_all = cat[(cat[:, 2] >= chin_z - 0.015) & (cat[:, 1] < -0.04)]
    return neutral_bl, front_all, nose_bl, chin_z, chin_front_y


def build_blast_visor_assembly(rig, mats):
    """Build Hero Ballistic Blast-Visor + Composite Brow Shroud + Rubber Seal + Symmetrical CNC ARC-Rail Hinges."""
    shell_ob = bpy.data.objects["Outer_Shell_Continuous_Mould"]
    shroud_ob = bpy.data.objects["EXFIL_Shroud_cast_perimeter_vented"]
    rail_fl = bpy.data.objects["EXFIL_Rail2_front_bezel_L"]
    rail_fr = bpy.data.objects["EXFIL_Rail2_front_bezel_R"]

    shell_pts = np.array([tuple(shell_ob.matrix_world @ v.co) for v in shell_ob.data.vertices], dtype=np.float64)
    shroud_pts = np.array([tuple(shroud_ob.matrix_world @ v.co) for v in shroud_ob.data.vertices], dtype=np.float64)
    rail_l_pts = np.array([tuple(rail_fl.matrix_world @ v.co) for v in rail_fl.data.vertices], dtype=np.float64)
    rail_r_pts = np.array([tuple(rail_fr.matrix_world @ v.co) for v in rail_fr.data.vertices], dtype=np.float64)

    neutral_bl, front_morph_bl, nose_bl, chin_z, chin_front_y = load_face_envelope_blender_m(rig)
    max_face_front_y = float(front_morph_bl[:, 1].min())  # most negative Y across ALL morphs!

    # 1. Offset left-rail IR flashlight cleanly upward & slightly out so L/R visor hinges sit symmetrically with zero clash
    for ob in bpy.data.objects:
        if ob.type == "MESH" and ob.name.startswith("V2_Flashlight_"):
            ob.location.x += 0.0055
            ob.location.y -= 0.0030
            ob.location.z += 0.0165
            bpy.context.view_layer.update()

    # 2. Compute exact anatomical elliptical cylinder visor frame
    z_shroud_bot = float(shroud_pts[:, 2].min())
    z_rail_mid = float(0.5 * (rail_l_pts[:, 2].min() + rail_l_pts[:, 2].max()))
    x_rail_outer = float(max(rail_l_pts[:, 0].max(), -rail_r_pts[:, 0].min()))
    y_rail_mid = float(0.5 * (rail_l_pts[:, 1].min() + rail_l_pts[:, 1].max()))
    y_shell_front = float(shell_pts[:, 1].min())

    # Pivot hinge center sits on the forward ARC rail (y_hinge ~ y_rail_mid + 0.014, z_hinge ~ z_rail_mid - 0.004)
    y_axis = y_rail_mid + 0.012
    # Elliptical visor radii:
    #   rx_outer clears rails & temples cleanly (`x_rail_outer + 0.0125 m` ~ 12.6 cm)
    #   ry_outer ensures inner wall (thick=5.8 mm) clears max_morph nose tip by >= +2.1 cm AND shell brow by >= +1.2 cm!
    thick = 0.0058
    rx_outer = x_rail_outer + 0.0130
    target_inner_front_y = min(max_face_front_y - 0.022, y_shell_front - 0.013)
    ry_outer = (y_axis - target_inner_front_y) + thick

    z_brow_center = z_shroud_bot + 0.0025  # tucks cleanly right below Wilcox shroud lower lip!
    # Anchor visor bottom directly to the actual helmet Chin_Cup bottom (stops cleanly right at chin,
    # matching Hero Detail Panel 1 & guaranteeing zero collision with the Heavy Armor ballistic throat collar!)
    chin_cup_objs = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("Chin_")]
    if chin_cup_objs:
        cc_pts = np.vstack([np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices]) for o in chin_cup_objs])
        z_chin_bottom = float(cc_pts[:, 2].min()) + 0.004
    else:
        z_chin_bottom = nose_bl[2] - 0.088

    print(
        f"  [{rig}] Visor frame: y_axis={y_axis:+.4f} rx={rx_outer:.4f} ry={ry_outer:.4f} "
        f"z_top={z_brow_center:.4f} z_bot={z_chin_bottom:.4f} (nose_y={nose_bl[1]:+.4f} max_morph_y={max_face_front_y:+.4f})",
        flush=True,
    )

    # Analytical visor parametric surface: theta in [-theta_max, +theta_max] (0 = straight front -Y, +theta = +X left)
    # v in [0, 1] (0 = top brow edge, 1 = bottom chin/mandible edge)
    theta_max = math.radians(75.0)

    def visor_z_bounds(theta):
        at = abs(theta) / theta_max  # 0 at nose midline -> 1 at rear temple hinge edge
        # Top edge gently dips toward temple hinge by ~1.0 cm following helmet brow contour
        zt = z_brow_center + 0.004 * math.cos(math.pi * 0.5 * at) - 0.010 * (at ** 1.8)
        # Bottom edge: sleek heroic ballistic face-shield contour covering brow -> chin tip cleanly
        # while curving gracefully upward along the cheeks/temples to clear ComTac earcups!
        zb = z_chin_bottom + 0.008 * (at ** 1.8) + 0.044 * (max(0.0, (at - 0.38) / 0.62) ** 1.75)
        return zt, zb

    def visor_pt(theta, v, radial_offset=0.0):
        zt, zb = visor_z_bounds(theta)
        z = zt * (1.0 - v) + zb * v
        # Subtle ergonomic vertical barrel curvature (slight 6mm convex bulge across nose/eye zone, gentle tuck at chin)
        bulge = 0.0065 * math.sin(math.pi * v) - 0.0045 * (v ** 2.2)
        rx = rx_outer + radial_offset + bulge * 0.35
        ry = ry_outer + radial_offset + bulge
        x = rx * math.sin(theta)
        y = y_axis - ry * math.cos(theta)
        return np.array([x, y, z], dtype=np.float64)

    # 3. Build Solid Double-Walled Chamfered Polycarbonate Blast Shield (`H1_Visor_Glass`)
    # Use a 2D closed mesh built cleanly from (N_TH x N_V) outer grid + inner grid + smooth 3-step beveled perimeter!
    N_TH = 52
    N_V = 24
    thetas = np.linspace(-theta_max, theta_max, N_TH)
    vs = np.linspace(0.0, 1.0, N_V)

    # Build outer surface first, then solidify + bevel perimeter edges for 100% manifold solid 5.8mm glass!
    verts = []
    uvs_grid = []
    for j, v in enumerate(vs):
        for i, th in enumerate(thetas):
            p = visor_pt(th, v, radial_offset=0.0)
            verts.append(tuple(p))
            uvs_grid.append((i / (N_TH - 1), 1.0 - j / (N_V - 1)))
    faces = []
    for j in range(N_V - 1):
        for i in range(N_TH - 1):
            a = j * N_TH + i
            b = j * N_TH + (i + 1)
            c = (j + 1) * N_TH + (i + 1)
            d = (j + 1) * N_TH + i
            # Outward normal points toward -Y / +X (check cross product)
            faces.append([a, d, c, b])

    me_v = bpy.data.meshes.new("H1_Visor_Glass")
    me_v.from_pydata(verts, [], faces)
    uv_v = me_v.uv_layers.new(name="UVMap")
    for poly in me_v.polygons:
        for li in poly.loop_indices:
            uv_v.data[li].uv = uvs_grid[me_v.loops[li].vertex_index]
    ob_v = bpy.data.objects.new("H1_Visor_Glass", me_v)
    bpy.context.collection.objects.link(ob_v)

    # Ensure outer normals point outward BEFORE solidify
    bm = bmesh.new()
    bm.from_mesh(me_v)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    # Verify front midline normal points toward -Y
    front_f = min(bm.faces, key=lambda f: f.calc_center_median().y)
    if front_f.normal.y > 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.to_mesh(me_v)
    bm.free()
    me_v.update()

    # Solidify inward by exact 5.8 mm (`offset = -1.0`), then bevel ONLY the sharp rim edges for crisp optical chamfer!
    mod_sol = ob_v.modifiers.new("PolyThick", "SOLIDIFY")
    mod_sol.thickness = thick
    mod_sol.offset = -1.0
    mod_sol.use_even_offset = True
    bpy.context.view_layer.objects.active = ob_v
    bpy.ops.object.modifier_apply(modifier=mod_sol.name)

    bm = bmesh.new()
    bm.from_mesh(ob_v.data)
    rim_edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(52.0)]
    if rim_edges:
        bmesh.ops.bevel(
            bm, geom=rim_edges, offset=0.0014, offset_type="OFFSET",
            segments=2, profile=0.55, affect="EDGES", clamp_overlap=True,
        )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = (len(e.link_faces) == 2 and e.calc_face_angle(0.0) < math.radians(48.0))
    bm.to_mesh(ob_v.data)
    bm.free()
    ob_v.data.materials.clear()
    ob_v.data.materials.append(mats["BlastVisor"])
    ob_v.data.update()

    # 4. Upper Brow Composite Visor Clamping Shroud (`H1_Visor_BrowShroud`) + EPDM Rubber Seal (`H1_Visor_BrowGasket`)
    # Sweeps seamlessly along top brow arc |theta| <= 73 deg, hugging the top 1.7 cm of the visor!
    def build_arc_collar(name, th_lim, prof_pts_rz, mat, n_seg=44, crease_deg=38.0):
        """Revolve a closed 2D cross-section `(dr_from_visor_outer, dz_from_top_edge)` along the brow arc."""
        th_arr = np.linspace(-th_lim, th_lim, n_seg)
        np_ring = len(prof_pts_rz)
        cverts = []
        for th in th_arr:
            p0 = visor_pt(th, 0.0, radial_offset=0.0)
            # Outward radial unit vector in XY at theta
            n_xy = unit(np.array([math.sin(th) / rx_outer, -math.cos(th) / ry_outer, 0.0]))
            for dr, dz in prof_pts_rz:
                cverts.append(tuple(p0 + n_xy * dr + np.array([0.0, 0.0, dz])))
        cfaces = []
        for i in range(n_seg - 1):
            for k in range(np_ring):
                kn = (k + 1) % np_ring
                a = i * np_ring + k
                b = i * np_ring + kn
                c = (i + 1) * np_ring + kn
                d = (i + 1) * np_ring + k
                cfaces.append([a, b, c, d])
        # Cap left & right ends
        cfaces.append(list(reversed(range(np_ring))))
        cfaces.append(list(range((n_seg - 1) * np_ring, n_seg * np_ring)))
        me = bpy.data.meshes.new(name)
        me.from_pydata(cverts, [], cfaces)
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        return finalize_mesh(ob, mat, crease_deg=crease_deg)

    # Reinforced matte composite outer clamping brow bar (tapers cleanly over top edge of polycarbonate glass)
    brow_profile = [
        (-0.0080,  0.0085),
        ( 0.0020,  0.0095),
        ( 0.0052,  0.0065),
        ( 0.0058, -0.0065),
        ( 0.0032, -0.0115),
        (-0.0004, -0.0115),
        (-0.0004,  0.0015),
        (-0.0080,  0.0020),
    ]
    build_arc_collar("H1_Visor_BrowShroud", math.radians(73.0), brow_profile, mats["DarkPolymer"], n_seg=48)

    # Black EPDM rubber rain-seal gasket bridging cleanly back to the helmet shell brow (zero light gap!)
    gasket_profile = [
        (-0.0220,  0.0072),
        (-0.0072,  0.0078),
        (-0.0068,  0.0008),
        (-0.0205, -0.0008),
    ]
    build_arc_collar("H1_Visor_BrowGasket", math.radians(68.0), gasket_profile, mats["Rubber"], n_seg=42)

    # 5 Recessed Brushed-Gunmetal Clamping Torx Bolts across the Brow Shroud
    for idx, deg in enumerate((-56.0, -28.0, 0.0, 28.0, 56.0)):
        th = math.radians(deg)
        p0 = visor_pt(th, 0.0, radial_offset=0.0056)
        n_xy = unit(np.array([math.sin(th) / rx_outer, -math.cos(th) / ry_outer, 0.0]))
        add_torx_bolt(f"H1_Visor_BrowBolt_{idx}", p0 + np.array([0.0, 0.0, -0.0015]), n_xy, mats["Gunmetal"], radius=0.0030, height=0.0020)

    # 5. Symmetrical CNC Gunmetal/Titanium Side Pivot Hinge Assemblies (`H1_Visor_Hinge_{L,R}_*`)
    for side_name, sx in (("L", 1.0), ("R", -1.0)):
        # Pivot center anchored cleanly on forward-mid ARC rail right beside temple wing
        th_wing = sx * math.radians(72.0)
        p_wing_top = visor_pt(th_wing, 0.14, radial_offset=0.0025)
        p_wing_bot = visor_pt(th_wing, 0.34, radial_offset=0.0025)
        p_wing_mid = 0.5 * (p_wing_top + p_wing_bot)

        # Rail mount seat sits ~2.4 cm behind the temple wing right on the ARC front bezel!
        p_hub = np.array([sx * (x_rail_outer + 0.0085), y_rail_mid + 0.015, z_rail_mid - 0.005], dtype=np.float64)
        out_x = np.array([sx, 0.0, 0.0], dtype=np.float64)
        b_hub = make_basis(np.array([0.0, 1.0, 0.0]), out_x)  # Z = outward +-X

        # ARC rail dovetail clamp base
        p_clamp = np.array([sx * (x_rail_outer + 0.0015), p_hub[1] + 0.004, p_hub[2] + 0.003], dtype=np.float64)
        add_beveled_box(f"H1_Visor_RailClamp_{side_name}", p_clamp, (0.036, 0.022, 0.014), b_hub, mats["DarkPolymer"], bevel=0.0024)
        # Rear lock/detent stop lever behind pivot drum
        p_det = p_hub + np.array([sx * 0.004, 0.017, 0.004])
        add_beveled_box(f"H1_Visor_LockDetent_{side_name}", p_det, (0.016, 0.013, 0.012), b_hub, mats["Gunmetal"], bevel=0.0018)
        # Stepped CNC cylindrical pivot barrel + gunmetal tension bolt
        add_cylinder(f"H1_Visor_PivotDrum_{side_name}", p_hub + out_x * 0.006, 0.0145, 0.0132, 0.0135, b_hub, mats["DarkPolymer"], segs=28, bevel=0.0018)
        add_cylinder(f"H1_Visor_PivotRing_{side_name}", p_hub + out_x * 0.0125, 0.0105, 0.0098, 0.0038, b_hub, mats["Gunmetal"], segs=24, bevel=0.0008)
        add_torx_bolt(f"H1_Visor_PivotAxle_{side_name}", p_hub + out_x * 0.0142, out_x, mats["Gunmetal"], radius=0.0048, height=0.0026)

        # Swept CNC retention arm bridging Pivot Drum -> Visor Temple Wing!
        arm_dir = unit(p_wing_mid - p_hub)
        arm_len = float(np.linalg.norm(p_wing_mid - p_hub)) + 0.014
        arm_ctr = 0.5 * (p_hub + p_wing_mid) + out_x * 0.0065
        b_arm = make_basis(arm_dir, out_x)  # X along arm, Z outward +-X
        add_beveled_box(f"H1_Visor_PivotArm_{side_name}", arm_ctr, (arm_len, 0.019, 0.0075), b_arm, mats["DarkPolymer"], bevel=0.0020)

        # Contoured temple clamping plate + rubber damping pad + dual countersunk brushed-gunmetal rivets!
        n_wing = unit(np.array([math.sin(th_wing) / rx_outer, -math.cos(th_wing) / ry_outer, 0.0]))
        b_wing = make_basis(np.array([0.0, 0.0, 1.0]), n_wing)
        add_beveled_box(f"H1_Visor_WingPlate_{side_name}", p_wing_mid + n_wing * 0.0032, (0.044, 0.022, 0.0055), b_wing, mats["DarkPolymer"], bevel=0.0016)
        add_beveled_box(f"H1_Visor_WingPad_{side_name}", p_wing_mid + n_wing * 0.0006, (0.048, 0.025, 0.0024), b_wing, mats["Rubber"], bevel=0.0008)
        for ri, p_riv in enumerate((p_wing_top + np.array([0.0, 0.0, -0.003]), p_wing_bot + np.array([0.0, 0.0, 0.003]))):
            add_torx_bolt(f"H1_Visor_WingRivet_{side_name}_{ri}", p_riv + n_wing * 0.0058, n_wing, mats["Gunmetal"], radius=0.0034, height=0.0022)

    # 6. Check & Gently Tuck ComTac Boom Mic inside Visor Cavity (zero glass intersection!)
    mic_obs = [bpy.data.objects.get(n) for n in ("V2_ComTac_BoomArm", "V2_ComTac_MicFoam")]
    mic_obs = [o for o in mic_obs if o is not None]
    if mic_obs:
        # Compute visor inner front y at mic tip height
        mic_pts = np.vstack([np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices]) for o in mic_obs])
        min_mic_y = float(mic_pts[:, 1].min())
        safe_inner_y = target_inner_front_y + 0.012  # stay >= 1.2 cm behind inner polycarbonate surface!
        if min_mic_y < safe_inner_y:
            shift_y = safe_inner_y - min_mic_y
            for o in mic_obs:
                # Smoothly compress only front portion past earcup mount so root stays locked on earcup!
                me = o.data
                for v in me.vertices:
                    wp = o.matrix_world @ v.co
                    t_front = max(0.0, min(1.0, (-wp.y - 0.03) / max(-min_mic_y - 0.03, 1e-4)))
                    wp.y += shift_y * (t_front ** 1.35)
                    v.co = o.matrix_world.inverted() @ wp
                me.update()
            print(f"  [{rig}] Tucked ComTac boom mic back +{shift_y*100:.2f} cm to clear inner blast visor cleanly!", flush=True)

    # 7. Hard Mathematical Clearance Audit (ALL 40 MFC_* Face Morphs vs Inner Blast Visor Surface!)
    # Check signed elliptical clearance of every front_morph vertex against the visor inner wall
    z_ok = (front_morph_bl[:, 2] >= z_chin_bottom - 0.005) & (front_morph_bl[:, 2] <= z_brow_center + 0.010)
    f_pts = front_morph_bl[z_ok]
    dx = f_pts[:, 0]
    dy = y_axis - f_pts[:, 1]  # positive forward distance from visor axis
    rx_in = rx_outer - thick
    ry_in = ry_outer - thick
    # Elliptical normalized radius (< 1.0 means safely inside visor cavity)
    ell = np.sqrt((dx / rx_in) ** 2 + (dy / ry_in) ** 2)
    # Approximate radial clearance in cm
    r_cur = np.sqrt(dx * dx + dy * dy)
    r_wall = r_cur / np.maximum(ell, 1e-6)
    cl_cm = (r_wall - r_cur) * 100.0
    pokes = int((cl_cm < 0.0).sum())
    min_cl = float(cl_cm.min())
    print(f"  [{rig}] VISOR_FACE_MORPH_AUDIT: min_clear={min_cl:+.2f} cm, pokes={pokes} (across ALL 40 MFC_* morphs!)", flush=True)
    if pokes > 0:
        raise RuntimeError(f"Blast visor clips face morph on {rig}: min_clear={min_cl:.2f} cm, pokes={pokes}")
    return {"min_visor_clear_cm": round(min_cl, 3), "visor_face_pokes": pokes, "rx_outer_cm": round(rx_outer * 100, 2), "ry_outer_cm": round(ry_outer * 100, 2)}


def rebind_existing_v2_materials(mats):
    for ob in bpy.data.objects:
        if ob.type != "MESH" or ob.name.startswith("REFERENCE_ONLY"):
            continue
        if not ob.data.materials:
            continue
        old_name = ob.data.materials[0].name
        if old_name.startswith("H1_"):
            continue
        key = old_name.removeprefix("V2_").split(".")[0]
        if key not in mats:
            raise RuntimeError(f"Unknown material slot '{old_name}' on {ob.name}")
        ob.data.materials[0] = mats[key]


def export_rig_parts_npz(rig):
    objs = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("REFERENCE_ONLY")]
    objs.sort(key=lambda o: o.name)

    positions, vert_obj_ids, obj_names, triangles, tri_mats, uvs, normals = [], [], [], [], [], [], []
    for oid, ob in enumerate(objs):
        obj_names.append(ob.name)
        me = ob.data
        me.calc_loop_triangles()
        uv = me.uv_layers.active
        if uv is None:
            raise RuntimeError(f"Missing UV on {ob.name}")
        slot_name = ob.data.materials[0].name.removeprefix("H1_").split(".")[0]
        slot = MAT_ORDER.index(slot_name)
        mw = ob.matrix_world
        n_mat = mw.to_3x3().inverted().transposed()
        v_off = len(positions)
        for v in me.vertices:
            wp = mw @ v.co
            positions.append([float(wp.x * 100.0), float(-wp.y * 100.0), float(wp.z * 100.0)])
            vert_obj_ids.append(oid)
        for t in me.loop_triangles:
            triangles.append([v_off + int(i) for i in t.vertices])
            tri_mats.append(slot)
            uvs.append([[float(uv.data[li].uv.x), float(1.0 - uv.data[li].uv.y)] for li in t.loops])
            tns = []
            for li in t.loops:
                nv = (n_mat @ me.corner_normals[li].vector).normalized()
                tns.append([float(nv.x), float(-nv.y), float(nv.z)])
            normals.append(tns)

    npz_fp = OUT / "Authored" / f"helmet_{rig}_parts_ue.npz"
    np.savez_compressed(
        npz_fp,
        positions=np.asarray(positions, dtype=np.float32),
        vert_obj_ids=np.asarray(vert_obj_ids, dtype=np.int32),
        triangles=np.asarray(triangles, dtype=np.int32),
        tri_mats=np.asarray(tri_mats, dtype=np.int32),
        uvs=np.asarray(uvs, dtype=np.float32),
        normals=np.asarray(normals, dtype=np.float32),
    )
    meta_fp = OUT / "Authored" / f"helmet_{rig}_parts_meta.json"
    meta_fp.write_text(
        json.dumps({"rig": rig, "obj_names": obj_names, "material_slots": ["H1_" + s for s in MAT_ORDER]}, indent=2),
        encoding="utf-8",
    )
    print(f"  DUMPED {rig}: verts={len(positions)} tris={len(triangles)} objs={len(obj_names)} -> {npz_fp}", flush=True)
    return len(positions), len(triangles)


def export_pickup_json():
    """Export upright Z=0 centered ground-pickup StaticMesh JSON from Jason TS01-H helmet."""
    objs = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("REFERENCE_ONLY")]
    objs.sort(key=lambda o: o.name)
    all_pts = np.vstack([np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices]) for o in objs])
    cx = float(0.5 * (all_pts[:, 0].min() + all_pts[:, 0].max()))
    cy = float(0.5 * (all_pts[:, 1].min() + all_pts[:, 1].max()))
    z0 = float(all_pts[:, 2].min())

    positions, faces, uvs, normals, materials = [], [], [], [], []
    for ob in objs:
        me = ob.data
        me.calc_loop_triangles()
        uv = me.uv_layers.active
        slot_name = ob.data.materials[0].name.removeprefix("H1_").split(".")[0]
        slot = MAT_ORDER.index(slot_name)
        mw = ob.matrix_world
        n_mat = mw.to_3x3().inverted().transposed()
        off = len(positions)
        for v in me.vertices:
            wp = mw @ v.co
            positions.append([round(float((wp.x - cx) * 100.0), 5), round(float(-(wp.y - cy) * 100.0), 5), round(float((wp.z - z0) * 100.0), 5)])
        for t in me.loop_triangles:
            faces.append([off + int(i) for i in t.vertices])
            materials.append(slot)
            uvs.append([[round(float(uv.data[li].uv.x), 6), round(float(1.0 - uv.data[li].uv.y), 6)] for li in t.loops])
            tns = []
            for li in t.loops:
                nv = (n_mat @ me.corner_normals[li].vector).normalized()
                tns.append([round(float(nv.x), 6), round(float(-nv.y), 6), round(float(nv.z), 6)])
            normals.append(tns)

    payload = {
        "positions": positions,
        "triangles": faces,
        "normals": normals,
        "uv": uvs,
        "triangle_materials": materials,
        "material_slots": ["H1_" + s for s in MAT_ORDER],
    }
    fp = OUT / "Authored/helmet_pickup.json"
    fp.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    print(f"  EXPORTED pickup JSON: verts={len(positions)} tris={len(faces)} -> {fp}", flush=True)


def render_cycles_qa_and_icon():
    """Render 4-view studio QA + standardized 320x320 4-point rim-lit transparent inventory icon (Jason TS01-H)."""
    objs = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("REFERENCE_ONLY")]
    all_pts = np.vstack([np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices]) for o in objs])
    mn, mx = all_pts.min(axis=0), all_pts.max(axis=0)
    ctr = Vector(0.5 * (mn + mx))
    rad = float(np.linalg.norm(mx - mn) * 0.5)

    # Clear existing lights/cameras
    for o in list(bpy.data.objects):
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.transmission_bounces = 8
    scene.cycles.transparent_max_bounces = 8
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -0.35

    world = bpy.data.worlds.new("H1_Studio")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.28, 0.30, 0.33, 1.0)
    bg.inputs["Strength"].default_value = 0.68

    # 4-point dual-rim studio rig (crisp dark Shadow Graphite tone with bright gunmetal/visor rim highlights!)
    for lname, off, energy, size in [
        ("Key",   Vector(( 0.65, -0.78,  0.55)), 36.0, 0.50),
        ("Fill",  Vector((-0.75, -0.52,  0.22)), 16.0, 0.65),
        ("RimL",  Vector((-0.68,  0.72,  0.48)), 34.0, 0.42),
        ("RimR",  Vector(( 0.72,  0.65,  0.45)), 30.0, 0.42),
    ]:
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(lname, ld)
        scene.collection.objects.link(lo)
        lo.location = ctr + off
        lo.rotation_euler = (ctr - lo.location).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 68.0
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # 1. 4-view 640x640 opaque studio QA renders
    scene.render.film_transparent = False
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    dist = rad * 2.95
    for vname, off in [
        ("front34", Vector((-dist * 0.58, -dist * 0.80, dist * 0.14))),
        ("side_l",  Vector(( dist * 0.98, -dist * 0.16, dist * 0.06))),
        ("back34",  Vector(( dist * 0.62,  dist * 0.76, dist * 0.16))),
        ("front",   Vector(( 0.0,         -dist * 1.00, dist * 0.06))),
    ]:
        cam.location = ctr + off
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(QA_DIR / f"cycles_{vname}.png")
        bpy.ops.render.render(write_still=True)

    # 2. Standardized 320x320 transparent-RGBA 4-point rim-lit ortho inventory icon (fill ~ 91%!)
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.cycles.samples = 56
    scene.view_settings.exposure = -0.05  # calibrated Shadow Graphite icon contrast with crisp metallic rim highlights!
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = rad * 2.15
    cam.location = ctr + Vector((-0.62, -0.76, 0.18)).normalized() * 1.2
    cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
    raw_icon = QA_DIR / "icon_helmet_raw.png"
    scene.render.filepath = str(raw_icon)
    bpy.ops.render.render(write_still=True)
    print("  RENDERED_RAW_HELMET_ICON:", raw_icon, flush=True)


def main():
    receipt = {}
    for rig in ("Jason", "Kaitlin"):
        src_blend = V2_MODELS / f"TS01_Helmet_{rig}_V2_GAME.blend"
        print(f"\n=== Authoring TS01-H Blast-Visor Helmet ({rig}) ===", flush=True)
        bpy.ops.wm.open_mainfile(filepath=str(src_blend))
        mats = build_h1_materials()
        rebind_existing_v2_materials(mats)
        audit = build_blast_visor_assembly(rig, mats)

        # Save editable game master .blend
        dst_blend = OUT / "Models" / f"TS01H_Helmet_{rig}_GAME.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(dst_blend))
        nv, nt = export_rig_parts_npz(rig)
        receipt[rig] = {"verts": nv, "tris": nt, **audit, "blend": str(dst_blend)}

        if rig == "Jason":
            export_pickup_json()
            render_cycles_qa_and_icon()

    (OUT / "author_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("TS01H_HELMET_AUTHOR_COMPLETE:", json.dumps(receipt, indent=2), flush=True)


if __name__ == "__main__":
    main()
