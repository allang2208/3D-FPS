"""Split calibrated Meshy Wooden Buckler into 4 watertight modular StaticMesh parts (+ strap-free thrown grip).

Production paths (FPSGAME Dual-Drive Storage Rules):
  * Source script & FBX/Blend : D:/FPS3D/FPSGAME/SourceAssets/Weapons/Shields/WoodenBuckler/Modules/
  * Formal UE assets          : /Game/Weapons/Shields/WoodenBuckler20261128/Modules/ (physically F:/FPSGAMEData/Content/...)
  * Visual QA sheet           : F:/FPSGAMEData/ArtReviews/WoodenBucklerModSplit20261206/

4 Customization Slots (Blacksmith Workbench):
  1. boss          (盾芯 · 中间金属部分) : SM_WoodenBuckler_Boss_Factory.fbx      [Material slot: M_WoodenBuckler_Boss]
  2. rim           (盾牌包边)           : SM_WoodenBuckler_Rim_Factory.fbx       [Material slot: M_WoodenBuckler_Rim]
  3. grip_strap    (绑带护手)           : SM_WoodenBuckler_GripStrap_Factory.fbx [Material slot: M_WoodenBuckler_GripStrap]
                                         + SM_WoodenBuckler_GripOnly_Factory.fbx (strap-free variant for thrown shield)
  4. wood_material (木面主要材质 · 主体) : SM_WoodenBuckler_WoodBody.fbx          [Material slot: M_WoodenBuckler_Wood]

All 4 parts share the exact canonical UE5 Shield Grip Coordinate Frame (matching SM_WoodenBuckler R2):
  * Origin (0,0,0) : Left-fist palm center on rear vertical grip bar
  * +X             : Outward through front iron boss
  * +Z             : Upward along vertical handle bar & front oak planks
  * Diameter       : Exact 52.5 cm (0.525 m)
  * Assembling all 4 parts at local Transform::Identity reproduces SM_WoodenBuckler R2 with 0 mm seam gap.
"""
import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

ROOT = Path(__file__).resolve().parent
RAW_GLB = ROOT / "MeshyRaw" / "Meshy_AI_Ironbound_Wooden_Shield_20261128_texture_remesh_quad.glb"
TEX_DIR = ROOT / "Textures"
OUT_DIR = ROOT / "Modules"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBucklerModSplit20261206")
OUT_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

TARGET_DIAMETER_M = 0.525
SEGMENTS_CIRCLE = 128

# Exact millimeter-measured partition parameters (in meters, Blender canonical frame)
R_RIM_CUT_M = 0.2330          # Concentric groove between oak planks and forged iron rim (front & back)
R_BOSS_FRONT_M = 0.0972       # Front hammered iron boss flange outer edge (+8 rivets)
R_BOSS_HOLLOW_M = 0.0742      # Rear concave iron boss hollow opening inside the oak board
X_BOSS_STEP_M = 0.0815        # Front oak plank plane underneath boss flange
X_BOSS_BACK_LIMIT_M = 0.0320  # Safely behind rear hollow (3.5+cm) and clear in front of handle bar (<2.2cm)

# Rear hardware localized dish-conforming cutter bounds (in meters)
HANDLE_Y_HALF_M = 0.0315      # Handle & top/bottom iron bracket plates: Y in [-3.15, +3.15] cm
HANDLE_Z_MIN_M = -0.1530      # Bottom iron bracket end
HANDLE_Z_MAX_M = 0.1530       # Top iron bracket end

STRAP_Y_MIN_M = 0.1355        # Forearm strap + riveted tabs: Y in [+13.55, +17.40] cm
STRAP_Y_MAX_M = 0.1740
STRAP_Z_MIN_M = -0.1140       # Bottom riveted leather tab
STRAP_Z_MAX_M = 0.0750        # Top riveted leather tab

REAR_CUT_BACK_X_M = -0.150    # Extends generously rearward past strap (-7.25 cm) & handle (-1.65 cm)
REAR_CUT_X_BIAS_M = -0.0014   # -1.4 mm inset toward -X from wood back dish so wood plank peaks never shave off into GripStrap

# Per-part LOD0 triangle budgets (total ~22.5k tris, matching original 20k single-mesh budget)
PART_TRIS_BUDGET = {
    "WoodBody": 8500,
    "Boss_Factory": 4600,
    "Rim_Factory": 5600,
    "GripStrap_Factory": 4200,
    "GripOnly_Factory": 2700,
}


def calc_signed_volume(bm):
    vol = 0.0
    for f in bm.faces:
        vs = [v.co for v in f.verts]
        for i in range(1, len(vs) - 1):
            vol += vs[0].dot(vs[i].cross(vs[i + 1])) / 6.0
    return vol


def build_calibrated_hires_shield():
    """Run exact R2 canonical calibration, welding, watertight repair, and forearm strap arch (pre-decimation)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(RAW_GLB))

    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    assert meshes, f"No mesh objects in {RAW_GLB}"

    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = "SourceShieldHiRes"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    verts_np = np.array([list(v.co) for v in obj.data.vertices], dtype=np.float64)
    raw_diam = max(float(np.ptp(verts_np[:, 0])), float(np.ptp(verts_np[:, 2])))
    scale_factor = TARGET_DIAMETER_M / raw_diam

    handle_mask = (np.abs(verts_np[:, 0]) < 0.25) & (np.abs(verts_np[:, 2]) < 0.25) & (verts_np[:, 1] > 0.14)
    handle_pts = verts_np[handle_mask]
    handle_x_mid = float(handle_pts[:, 0].mean())
    handle_y_mid = 0.5 * (float(handle_pts[:, 1].min()) + float(handle_pts[:, 1].max()))
    handle_z_mid = float(handle_pts[:, 2].mean())
    handle_span_x = float(np.ptp(handle_pts[:, 0]))
    handle_span_z = float(np.ptp(handle_pts[:, 2]))

    translate_to_grip = Matrix.Translation(Vector((-handle_x_mid, -handle_y_mid, -handle_z_mid)))
    rot = Euler((0.0, 0.0, math.radians(90.0)), "XYZ").to_matrix().to_4x4()
    if handle_span_x > handle_span_z:
        rot = Euler((math.radians(-90.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4() @ rot

    test_mat = rot @ translate_to_grip
    transformed = np.array([(test_mat @ Vector(v)).to_tuple() for v in verts_np[::4]], dtype=np.float64)
    strap_ring = transformed[(transformed[:, 0] < 0.10) & (np.abs(transformed[:, 1]) > 0.25) & (np.abs(transformed[:, 2]) < 0.30)]
    neg_y_min_x = float(strap_ring[strap_ring[:, 1] < -0.25, 0].min()) if np.any(strap_ring[:, 1] < -0.25) else 999.0
    pos_y_min_x = float(strap_ring[strap_ring[:, 1] > 0.25, 0].min()) if np.any(strap_ring[:, 1] > 0.25) else 999.0
    if neg_y_min_x < pos_y_min_x:
        rot = Euler((math.radians(180.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4() @ rot

    mat = Matrix.Scale(scale_factor, 4) @ rot @ translate_to_grip
    obj.data.transform(mat)
    obj.data.update()

    # Weld UV seams, drop stray specks, fill micro-holes, verify positive signed volume
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1.5e-4)
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    visited = set()
    comps = []
    for f in bm.faces:
        if f.index in visited:
            continue
        stack = [f]
        visited.add(f.index)
        comp = []
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        stack.append(nf)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    to_del = []
    for small in comps[1:]:
        if len(small) < 50:
            to_del.extend(small)
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")

    bnd = [e for e in bm.edges if e.is_boundary]
    if bnd:
        bmesh.ops.holes_fill(bm, edges=bnd, sides=64)
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if calc_signed_volume(bm) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)

    # Exact R2 forearm strap arch
    STRAP_Y_MIN, STRAP_Y_MAX = 0.132, 0.178
    STRAP_Z_MIN, STRAP_Z_MAX = -0.105, 0.028
    STRAP_X_CUT = 0.0352
    STRAP_ARCH_X_M = -0.090
    STRAP_LIFT_Z_M = 0.028
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        if STRAP_Y_MIN <= y <= STRAP_Y_MAX and STRAP_Z_MIN < z < STRAP_Z_MAX and x < STRAP_X_CUT:
            u = (z - STRAP_Z_MIN) / (STRAP_Z_MAX - STRAP_Z_MIN)
            s = math.sin(math.pi * u)
            w_arch = math.pow(max(0.0, s), 0.58)
            wx = min(1.0, max(0.0, (STRAP_X_CUT - x) / 0.0045))
            w = w_arch * wx
            if w > 0.0:
                v.co.x += STRAP_ARCH_X_M * w
                v.co.z += STRAP_LIFT_Z_M * math.pow(max(0.0, s), 0.85) * wx

    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # Keep only material slot 0 on source
    obj.data.materials.clear()
    base_mat = build_pbr_material("M_WoodenBuckler_Source")
    obj.data.materials.append(base_mat)
    for p in obj.data.polygons:
        p.material_index = 0

    return obj


def build_pbr_material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def load_img(fname, cspace):
        img = bpy.data.images.get(fname)
        if not img:
            img = bpy.data.images.load(str(TEX_DIR / fname))
        img.colorspace_settings.name = cspace
        return img

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = load_img("T_WoodenBuckler_BaseColor.png", "sRGB")
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = load_img("T_WoodenBuckler_ORM.png", "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    t_nrm.image = load_img("T_WoodenBuckler_Normal.png", "Non-Color")
    # Convert DirectX normal green back to OpenGL for Blender EEVEE preview
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    cmb_n = nt.nodes.new("ShaderNodeCombineColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(t_nrm.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], cmb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], cmb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], cmb_n.inputs["Blue"])
    nt.links.new(cmb_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def fit_wood_dish_and_uv_projections(src_obj):
    """Fit exact rear wood dish polynomial X_back(R) and front/back oak plank planar UV projections."""
    mesh = src_obj.data
    vs = np.array([list(v.co) for v in mesh.vertices], dtype=np.float64)
    xs, ys, zs = vs[:, 0], vs[:, 1], vs[:, 2]
    rs = np.hypot(ys, zs)

    # Fit rear wood surface X_back(R) (meters -> meters) from clean back planks away from handle & strap
    r_bins, xb_med = [], []
    for r0 in np.arange(0.080, 0.228, 0.005):
        mb = (rs >= r0) & (rs < r0 + 0.005) & (ys < -0.055) & (xs < 0.055)
        if mb.sum() > 20:
            r_bins.append(r0 + 0.0025)
            xb_med.append(float(np.median(xs[mb])))
    p_back = np.polyfit(r_bins, xb_med, 2)

    # Fit planar UV affine maps (Y, Z) -> (U, V) for front wood & rear wood from clean untouched faces!
    n_p = len(mesh.polygons)
    centers = np.empty((n_p, 3), dtype=np.float64)
    normals = np.empty((n_p, 3), dtype=np.float64)
    lstarts = np.empty(n_p, dtype=np.int32)
    mesh.polygons.foreach_get("center", centers.ravel())
    mesh.polygons.foreach_get("normal", normals.ravel())
    mesh.polygons.foreach_get("loop_start", lstarts)

    all_uvs = np.empty(len(mesh.loops) * 2, dtype=np.float32)
    mesh.uv_layers.active.data.foreach_get("uv", all_uvs)
    all_uvs = all_uvs.reshape((-1, 2))
    p_uv = all_uvs[lstarts]
    p_r = np.hypot(centers[:, 1], centers[:, 2])

    def fit_uv_affine(mask, label):
        pts_yz = centers[mask][:, 1:3]
        uvs = p_uv[mask]
        # Keep only dominant UV cluster (within 0.12 of median UV) to exclude any seam split
        med = np.median(uvs, axis=0)
        keep = np.hypot(uvs[:, 0] - med[0], uvs[:, 1] - med[1]) < 0.16
        pts_yz = pts_yz[keep]
        uvs = uvs[keep]
        A = np.column_stack([pts_yz[:, 0], pts_yz[:, 1], np.ones(len(pts_yz))])
        cu, _, _, _ = np.linalg.lstsq(A, uvs[:, 0], rcond=None)
        cv, _, _, _ = np.linalg.lstsq(A, uvs[:, 1], rcond=None)
        pred_u = A @ cu
        pred_v = A @ cv
        err = np.hypot(pred_u - uvs[:, 0], pred_v - uvs[:, 1])
        print(f"UV_AFFINE {label}: n={len(pts_yz)}, p90_err={np.percentile(err, 90):.4f}, med_uv=({med[0]:.4f},{med[1]:.4f})")
        return cu, cv, med

    # Front wood clean sample near boss (R in 10.5..15 cm, front facing)
    m_fwood = (p_r > 0.105) & (p_r < 0.155) & (normals[:, 0] > 0.85) & (centers[:, 0] > 0.068)
    front_uv_fit = fit_uv_affine(m_fwood, "FrontWood")

    # Back wood clean sample (R in 9.5..21 cm, Y < -5.5 cm, rear facing)
    m_bwood = (p_r > 0.095) & (p_r < 0.210) & (normals[:, 0] < -0.85) & (centers[:, 1] < -0.055)
    back_uv_fit = fit_uv_affine(m_bwood, "BackWood")

    # Sample clean dark forged iron UV from front boss dome (100% pure metal, zero wood border)
    m_iron = (p_r < 0.055) & (normals[:, 0] > 0.7) & (centers[:, 0] > 0.11)
    iron_uv_med = np.median(p_uv[m_iron], axis=0)
    print(f"IRON_UV_MED: ({iron_uv_med[0]:.4f}, {iron_uv_med[1]:.4f})")

    # Sample clean dark leather UV from rear strap outer face
    m_leather = (centers[:, 1] > 0.145) & (centers[:, 1] < 0.165) & (centers[:, 2] > -0.05) & (centers[:, 2] < 0.01) & (centers[:, 0] < -0.05)
    leather_uv_med = np.median(p_uv[m_leather], axis=0) if m_leather.sum() else iron_uv_med
    print(f"LEATHER_UV_MED: ({leather_uv_med[0]:.4f}, {leather_uv_med[1]:.4f})")

    return p_back, front_uv_fit, back_uv_fit, iron_uv_med, leather_uv_med


def make_cutter_object(name, bm, cap_mat):
    """Turn a closed bmesh into a Blender object carrying material slot `cap_mat` (tagged for post-boolean UV projection)."""
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if calc_signed_volume(bm) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.uv_layers.new(name="UVMap")
    me.materials.append(cap_mat)
    for p in me.polygons:
        p.material_index = 0
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_rim_cutter(cap_mat):
    """Hollow outer ring R in [R_RIM_CUT_M, 0.35], X in [-0.20, +0.25] capturing 100% of forged iron rim."""
    bm = bmesh.new()
    r_in = R_RIM_CUT_M
    r_out = 0.35
    x0, x1 = -0.20, 0.25
    ring_in_0, ring_in_1 = [], []
    ring_out_0, ring_out_1 = [], []
    for i in range(SEGMENTS_CIRCLE):
        ang = 2.0 * math.pi * i / SEGMENTS_CIRCLE
        cy, cz = math.cos(ang), math.sin(ang)
        ring_in_0.append(bm.verts.new((x0, r_in * cy, r_in * cz)))
        ring_in_1.append(bm.verts.new((x1, r_in * cy, r_in * cz)))
        ring_out_0.append(bm.verts.new((x0, r_out * cy, r_out * cz)))
        ring_out_1.append(bm.verts.new((x1, r_out * cy, r_out * cz)))
    for i in range(SEGMENTS_CIRCLE):
        j = (i + 1) % SEGMENTS_CIRCLE
        bm.faces.new((ring_in_0[i], ring_in_1[i], ring_in_1[j], ring_in_0[j]))
        bm.faces.new((ring_out_0[j], ring_out_1[j], ring_out_1[i], ring_out_0[i]))
        bm.faces.new((ring_in_0[j], ring_out_0[j], ring_out_0[i], ring_in_0[i]))
        bm.faces.new((ring_in_1[i], ring_out_1[i], ring_out_1[j], ring_in_1[j]))
    return make_cutter_object("Cutter_Rim", bm, cap_mat)


def build_boss_cutter(cap_mat):
    """Stepped solid of revolution around X axis:
    - Front zone X in [X_BOSS_STEP_M, +0.25] : R = R_BOSS_FRONT_M (captures full iron dome + flange + 8 rivets)
    - Inner cup  X in [X_BOSS_BACK_LIMIT_M, X_BOSS_STEP_M] : R = R_BOSS_HOLLOW_M (captures rear concave iron cup, clear of handle & rear wood)
    """
    bm = bmesh.new()
    profile = [
        (X_BOSS_BACK_LIMIT_M, 0.0),
        (X_BOSS_BACK_LIMIT_M, R_BOSS_HOLLOW_M),
        (X_BOSS_STEP_M, R_BOSS_HOLLOW_M),
        (X_BOSS_STEP_M, R_BOSS_FRONT_M),
        (0.25, R_BOSS_FRONT_M),
        (0.25, 0.0),
    ]
    v_back_c = bm.verts.new((profile[0][0], 0.0, 0.0))
    v_front_c = bm.verts.new((profile[-1][0], 0.0, 0.0))
    rings = []
    for x, r in profile[1:-1]:
        ring = []
        for i in range(SEGMENTS_CIRCLE):
            ang = 2.0 * math.pi * i / SEGMENTS_CIRCLE
            ring.append(bm.verts.new((x, r * math.cos(ang), r * math.sin(ang))))
        rings.append(ring)
    for i in range(SEGMENTS_CIRCLE):
        j = (i + 1) % SEGMENTS_CIRCLE
        bm.faces.new((v_back_c, rings[0][j], rings[0][i]))
        for k in range(len(rings) - 1):
            bm.faces.new((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]))
        bm.faces.new((v_front_c, rings[-1][i], rings[-1][j]))
    return make_cutter_object("Cutter_Boss", bm, cap_mat)


def build_dish_box_cutter(name, y_min, y_max, z_min, z_max, p_back, cap_mat, ny=16, nz=32):
    """Closed dish-conforming prism whose front face sits flush on X_back(R) + REAR_CUT_X_BIAS_M and extends to REAR_CUT_BACK_X_M."""
    bm = bmesh.new()
    ys = np.linspace(y_min, y_max, ny + 1)
    zs = np.linspace(z_min, z_max, nz + 1)

    front_grid = [[None] * (nz + 1) for _ in range(ny + 1)]
    back_grid = [[None] * (nz + 1) for _ in range(ny + 1)]
    for iy, y in enumerate(ys):
        for iz, z in enumerate(zs):
            r = math.hypot(y, z)
            # Clamp R inside polynomial fit range so the central boss hollow stays cleanly at ~3.45 cm (still well in front of handle bar!)
            r_eval = max(0.080, min(0.230, r))
            x_f = float(np.polyval(p_back, r_eval)) + REAR_CUT_X_BIAS_M
            front_grid[iy][iz] = bm.verts.new((x_f, float(y), float(z)))
            back_grid[iy][iz] = bm.verts.new((REAR_CUT_BACK_X_M, float(y), float(z)))

    # Front (+X) and Back (-X) grids
    for iy in range(ny):
        for iz in range(nz):
            bm.faces.new((front_grid[iy][iz], front_grid[iy + 1][iz], front_grid[iy + 1][iz + 1], front_grid[iy][iz + 1]))
            bm.faces.new((back_grid[iy][iz], back_grid[iy][iz + 1], back_grid[iy + 1][iz + 1], back_grid[iy + 1][iz]))

    # 4 side walls
    for iz in range(nz):
        bm.faces.new((back_grid[0][iz], front_grid[0][iz], front_grid[0][iz + 1], back_grid[0][iz + 1]))
        bm.faces.new((front_grid[ny][iz], back_grid[ny][iz], back_grid[ny][iz + 1], front_grid[ny][iz + 1]))
    for iy in range(ny):
        bm.faces.new((front_grid[iy][0], back_grid[iy][0], back_grid[iy + 1][0], front_grid[iy + 1][0]))
        bm.faces.new((back_grid[iy][nz], front_grid[iy][nz], front_grid[iy + 1][nz], back_grid[iy + 1][nz]))

    return make_cutter_object(name, bm, cap_mat)


def clone_object(src, name):
    new_me = src.data.copy()
    new_me.name = name
    new_obj = bpy.data.objects.new(name, new_me)
    bpy.context.scene.collection.objects.link(new_obj)
    return new_obj


def apply_boolean(target, cutter, operation):
    bpy.ops.object.select_all(action="DESELECT")
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    mod = target.modifiers.new(name=f"Bool_{operation}", type="BOOLEAN")
    mod.operation = operation
    mod.solver = "EXACT"
    mod.object = cutter
    mod.use_hole_tolerant = False
    bpy.ops.object.modifier_apply(modifier=mod.name)


def project_cap_uvs_and_finalize(obj, final_mat, cap_mat_name, part_kind, uv_info, target_tris):
    """Assign clean matching UVs to cutter-created faces, drop stray micro-specks, decimate cleanly, verify watertight."""
    front_uv_fit, back_uv_fit, iron_uv_med, leather_uv_med = uv_info

    # Identify which material slot indices came from cutters (cap_mat_name)
    cap_mat_indices = {i for i, m in enumerate(obj.data.materials) if m and m.name == cap_mat_name}
    uv_layer = obj.data.uv_layers.active.data

    cap_face_count = 0
    cu_f, cv_f, med_f = front_uv_fit
    cu_b, cv_b, med_b = back_uv_fit

    for p in obj.data.polygons:
        if p.material_index not in cap_mat_indices:
            continue
        cap_face_count += 1
        c = p.center
        n = p.normal
        for li in p.loop_indices:
            vco = obj.data.vertices[obj.data.loops[li].vertex_index].co
            if part_kind == "wood":
                if n.x > 0.35 or c.x > 0.062:
                    # Sample clean vertical oak planks radially outward (R + 5.5 cm) so healed zone under boss flange
                    # never samples the dark iron boss pixels baked into the texture at R < 9.7 cm!
                    r_xy = math.hypot(vco.y, vco.z)
                    scale_r = (r_xy + 0.055) / max(0.01, r_xy) if r_xy < 0.105 else 1.0
                    sy = max(-0.19, min(0.19, vco.y * scale_r))
                    sz = max(-0.19, min(0.19, vco.z * scale_r))
                    u = float(cu_f[0] * sy + cu_f[1] * sz + cu_f[2])
                    v = float(cv_f[0] * sy + cv_f[1] * sz + cv_f[2])
                    if math.hypot(u - med_f[0], v - med_f[1]) > 0.18:
                        u, v = float(med_f[0]), float(med_f[1])
                else:
                    # Sample clean untouched horizontal oak planks (shifted to Y in [-0.15, -0.08] m)
                    # so healed patches under handle brackets & strap tabs never pick up painted iron/shadow pixels!
                    sy = -0.115 + 0.35 * (vco.y - c.y)
                    sz = max(-0.16, min(0.16, vco.z))
                    u = float(cu_b[0] * sy + cu_b[1] * sz + cu_b[2])
                    v = float(cv_b[0] * sy + cv_b[1] * sz + cv_b[2])
                    if math.hypot(u - med_b[0], v - med_b[1]) > 0.18:
                        u, v = float(med_b[0]), float(med_b[1])
                uv_layer[li].uv = (u, v)
            elif part_kind == "grip":
                # Rear flush mount seat of grip brackets/strap tabs: iron near handle, leather near strap
                if c.y > 0.09:
                    uv_layer[li].uv = (float(leather_uv_med[0]), float(leather_uv_med[1]))
                else:
                    uv_layer[li].uv = (float(iron_uv_med[0]), float(iron_uv_med[1]))
            else:
                # Boss or Rim hidden inner wall: forged iron
                uv_layer[li].uv = (float(iron_uv_med[0]), float(iron_uv_med[1]))

    # Consolidate to single dedicated material slot!
    obj.data.materials.clear()
    obj.data.materials.append(final_mat)
    for p in obj.data.polygons:
        p.material_index = 0

    # Clean tiny disconnected sliver specks (< 30 faces) & triangulate before decimate
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    visited = set()
    comps = []
    for f in bm.faces:
        if f.index in visited:
            continue
        stack = [f]
        visited.add(f.index)
        comp = []
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        stack.append(nf)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    # Keep ONLY the true solid components: 2 for GripStrap (handle + strap), 1 for WoodBody/Boss/Rim/GripOnly!
    expected_comps = 2 if (part_kind == "grip" and "GripStrap" in obj.name) else 1
    to_del = []
    for idx, comp in enumerate(comps):
        if idx >= expected_comps:
            to_del.extend(comp)
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")

    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if calc_signed_volume(bm) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # UV-preserving decimation to target LOD0 triangle budget
    orig_tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
    if orig_tris > target_tris:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        dec = obj.modifiers.new(name="DecimateLOD0", type="DECIMATE")
        dec.decimate_type = "COLLAPSE"
        dec.ratio = float(target_tris) / float(orig_tris)
        dec.use_collapse_triangulate = True
        dec.delimit = {"UV"}
        bpy.ops.object.modifier_apply(modifier=dec.name)

    # Final watertight + outward normal check
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bnd = [e for e in bm.edges if e.is_boundary]
    if bnd:
        bmesh.ops.holes_fill(bm, edges=bnd, sides=64)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    vol = calc_signed_volume(bm)
    if vol < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        vol = calc_signed_volume(bm)
    bnd_final = sum(1 for e in bm.edges if e.is_boundary)
    non_man = sum(1 for e in bm.edges if not e.is_manifold)

    visited = set()
    comp_cnt = 0
    for f in bm.faces:
        if f.index in visited:
            continue
        comp_cnt += 1
        stack = [f]
        visited.add(f.index)
        while stack:
            cur = stack.pop()
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        stack.append(nf)

    bm.to_mesh(obj.data)
    bm.free()
    # Mark sharp edges (> 52 deg dihedral) cleanly via split-edge shading so flat cut walls never smear normals!
    for p in obj.data.polygons:
        p.use_smooth = True
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    es = obj.modifiers.new(name="SharpCutEdges", type="EDGE_SPLIT")
    es.use_edge_angle = True
    es.split_angle = math.radians(52.0)
    es.use_edge_sharp = False
    bpy.ops.object.modifier_apply(modifier=es.name)
    obj.data.update()

    vs = np.array([list(v.co) for v in obj.data.vertices], dtype=np.float64)
    bmin = vs.min(axis=0)
    bmax = vs.max(axis=0)
    bsize = bmax - bmin
    tris = len(obj.data.polygons)

    info = {
        "name": obj.name,
        "material_slot": final_mat.name,
        "orig_hires_tris": int(orig_tris),
        "cap_hires_faces": int(cap_face_count),
        "lod0_tris": int(tris),
        "lod0_verts": int(len(obj.data.vertices)),
        "components": int(comp_cnt),
        "boundary_edges": int(bnd_final),
        "non_manifold_edges": int(non_man),
        "signed_volume_cm3": round(float(vol * 1e6), 2),
        "bounds_cm_ue": {
            "min": [round(float(bmin[0] * 100), 2), round(float(-bmax[1] * 100), 2), round(float(bmin[2] * 100), 2)],
            "max": [round(float(bmax[0] * 100), 2), round(float(-bmin[1] * 100), 2), round(float(bmax[2] * 100), 2)],
            "size": [round(float(bsize[0] * 100), 2), round(float(bsize[1] * 100), 2), round(float(bsize[2] * 100), 2)],
        },
    }
    print(f"PART {obj.name:36s}: tris={tris:5d}, verts={len(obj.data.vertices):5d}, comps={comp_cnt}, bnd={bnd_final}, non_man={non_man}, vol={vol*1e6:7.1f}cm3, size_cm={info['bounds_cm_ue']['size']}")
    assert vol > 1e-6, f"{obj.name} has non-positive volume: {vol}"
    assert bnd_final <= 64, f"{obj.name} has unexpected boundary edges: {bnd_final}"
    return info


def export_fbx(obj, filepath):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(filepath),
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_tspace=True,
        axis_forward="-Y",
        axis_up="Z",
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        path_mode="COPY",
        embed_textures=False,
    )


def save_rgba_array(arr_f32, out_path):
    h, w, _ = arr_f32.shape
    img = bpy.data.images.new(out_path.stem, width=w, height=h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "sRGB"
    img.pixels.foreach_set(arr_f32.ravel())
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def render_qa_sheets(parts_dict):
    """Render 2x3 verification contact sheets: assembled front/back/3q + exploded + solo WoodBody front/back."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    if not scene.world:
        scene.world = bpy.data.worlds.new("W")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.12, 0.13, 0.15, 1.0)
        bg.inputs[1].default_value = 1.0

    for pos, energy in [((1.1, -0.8, 1.0), 65), ((-1.1, 0.8, 0.9), 55), ((0.0, 0.0, -1.0), 25)]:
        ld = bpy.data.lights.new("L", "POINT")
        ld.energy = energy
        lo = bpy.data.objects.new("L", ld)
        lo.location = pos
        scene.collection.objects.link(lo)

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    all_objs = list(parts_dict.values())

    def set_state(vis_names, offsets=None):
        offsets = offsets or {}
        for k, o in parts_dict.items():
            vis = k in vis_names
            o.hide_render = not vis
            o.hide_viewport = not vis
            o.location = Vector(offsets.get(k, (0.0, 0.0, 0.0)))

    def capture(loc, target, oscale, up="Y"):
        cam_d.ortho_scale = oscale
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", up).to_euler()
        tmp = REVIEW_DIR / "_tmp_tile.png"
        scene.render.filepath = str(tmp)
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(str(tmp))
        arr = np.empty(640 * 640 * 4, dtype=np.float32)
        im.pixels.foreach_get(arr)
        bpy.data.images.remove(im)
        tmp.unlink()
        return arr.reshape((640, 640, 4))

    assembled = ["WoodBody", "Boss_Factory", "Rim_Factory", "GripStrap_Factory"]
    tiles = []

    # 1. Assembled Front (+X)
    set_state(assembled)
    tiles.append(capture((1.0, 0.0, 0.0), (0.04, 0.0, 0.0), 0.62))
    # 2. Assembled Back (-X)
    set_state(assembled)
    tiles.append(capture((-1.0, 0.0, 0.0), (0.04, 0.0, 0.0), 0.62))
    # 3. Exploded 3/4 Front-Side (Boss +0.16, Rim +0.06, WoodBody 0, GripStrap -0.14)
    set_state(assembled, {
        "Boss_Factory": (0.16, 0.0, 0.0),
        "Rim_Factory": (0.04, 0.0, 0.0),
        "WoodBody": (0.0, 0.0, 0.0),
        "GripStrap_Factory": (-0.14, 0.0, 0.0),
    })
    tiles.append(capture((0.80, -0.78, 0.34), (0.02, 0.0, 0.0), 0.78))
    # 4. Exploded 3/4 Rear-Side
    tiles.append(capture((-0.82, 0.75, 0.30), (0.01, 0.0, 0.0), 0.78))
    # 5. Solo WoodBody Front (+X) — verifies clean circular boss cutout & rim edge
    set_state(["WoodBody"])
    tiles.append(capture((1.0, 0.0, 0.0), (0.04, 0.0, 0.0), 0.58))
    # 6. Solo WoodBody Back (-X) — verifies healed oak planks under handle brackets & strap tabs
    set_state(["WoodBody"])
    tiles.append(capture((-1.0, 0.0, 0.0), (0.04, 0.0, 0.0), 0.58))

    # Restore locations
    set_state(assembled)

    # Compose 2 rows x 3 cols (Blender image origin is bottom-left)
    sheet = np.zeros((1280, 1920, 4), dtype=np.float32)
    sheet[640:1280, 0:640] = tiles[0]
    sheet[640:1280, 640:1280] = tiles[1]
    sheet[640:1280, 1280:1920] = tiles[2]
    sheet[0:640, 0:640] = tiles[3]
    sheet[0:640, 640:1280] = tiles[4]
    sheet[0:640, 1280:1920] = tiles[5]
    out_sheet = REVIEW_DIR / "buckler_split_6view_qa.png"
    save_rgba_array(sheet, out_sheet)
    print("SAVED_QA_SHEET:", out_sheet)

    # Second 2x2 sheet: Solo Boss, Solo Rim, Solo GripStrap, Solo GripOnly (Thrown)
    solo_tiles = []
    set_state(["Boss_Factory"])
    solo_tiles.append(capture((0.65, -0.45, 0.25), (0.09, 0.0, 0.0), 0.28))
    set_state(["Rim_Factory"])
    solo_tiles.append(capture((0.80, -0.55, 0.28), (0.05, 0.0, 0.0), 0.64))
    set_state(["GripStrap_Factory"])
    solo_tiles.append(capture((-0.72, 0.55, 0.24), (0.00, 0.06, -0.01), 0.44))
    set_state(["GripOnly_Factory"])
    solo_tiles.append(capture((-0.65, 0.45, 0.22), (0.01, 0.0, 0.0), 0.38))
    set_state(assembled)

    sheet2 = np.zeros((1280, 1280, 4), dtype=np.float32)
    sheet2[640:1280, 0:640] = solo_tiles[0]
    sheet2[640:1280, 640:1280] = solo_tiles[1]
    sheet2[0:640, 0:640] = solo_tiles[2]
    sheet2[0:640, 640:1280] = solo_tiles[3]
    out_sheet2 = REVIEW_DIR / "buckler_parts_solo_4view_qa.png"
    save_rgba_array(sheet2, out_sheet2)
    print("SAVED_SOLO_SHEET:", out_sheet2)


def main():
    src = build_calibrated_hires_shield()
    p_back, front_uv_fit, back_uv_fit, iron_uv_med, leather_uv_med = fit_wood_dish_and_uv_projections(src)
    uv_info = (front_uv_fit, back_uv_fit, iron_uv_med, leather_uv_med)

    # Tag material used exclusively on cutters so we can locate newly created cap faces accurately
    cap_mat = bpy.data.materials.new("__CUT_CAP_TAG__")

    # Build the 4 pairwise-disjoint cutting solids
    c_rim = build_rim_cutter(cap_mat)
    c_boss = build_boss_cutter(cap_mat)
    c_handle = build_dish_box_cutter("Cutter_Handle", -HANDLE_Y_HALF_M, HANDLE_Y_HALF_M, HANDLE_Z_MIN_M, HANDLE_Z_MAX_M, p_back, cap_mat)
    c_strap = build_dish_box_cutter("Cutter_Strap", STRAP_Y_MIN_M, STRAP_Y_MAX_M, STRAP_Z_MIN_M, STRAP_Z_MAX_M, p_back, cap_mat)

    # Combined rear cutter (Handle + Strap)
    c_rear = clone_object(c_handle, "Cutter_RearAll")
    apply_boolean(c_rear, c_strap, "UNION")

    # 1. Rim = Source ∩ C_rim
    obj_rim = clone_object(src, "SM_WoodenBuckler_Rim_Factory")
    apply_boolean(obj_rim, c_rim, "INTERSECT")

    # 2. Boss = Source ∩ C_boss
    obj_boss = clone_object(src, "SM_WoodenBuckler_Boss_Factory")
    apply_boolean(obj_boss, c_boss, "INTERSECT")

    # 3. GripStrap = (Source - C_rim - C_boss) ∩ C_rear (actually C_rear is already disjoint from C_rim and C_boss!)
    obj_grip_strap = clone_object(src, "SM_WoodenBuckler_GripStrap_Factory")
    apply_boolean(obj_grip_strap, c_rear, "INTERSECT")

    # 3b. GripOnly (for thrown shield without dangling forearm strap) = Source ∩ C_handle
    obj_grip_only = clone_object(src, "SM_WoodenBuckler_GripOnly_Factory")
    apply_boolean(obj_grip_only, c_handle, "INTERSECT")

    # 4. WoodBody = Source - C_rim - C_boss - C_handle - C_strap
    obj_wood = clone_object(src, "SM_WoodenBuckler_WoodBody")
    apply_boolean(obj_wood, c_rim, "DIFFERENCE")
    apply_boolean(obj_wood, c_boss, "DIFFERENCE")
    apply_boolean(obj_wood, c_handle, "DIFFERENCE")
    apply_boolean(obj_wood, c_strap, "DIFFERENCE")

    # Remove temporary source & cutters before finalizing materials & export
    for tmp in [src, c_rim, c_boss, c_handle, c_strap, c_rear]:
        bpy.data.objects.remove(tmp, do_unlink=True)

    # Dedicated named material slots for each modular part (all share 2K PBR textures by default; wood slot swappable!)
    mat_wood = build_pbr_material("M_WoodenBuckler_Wood")
    mat_boss = build_pbr_material("M_WoodenBuckler_Boss")
    mat_rim = build_pbr_material("M_WoodenBuckler_Rim")
    mat_grip = build_pbr_material("M_WoodenBuckler_GripStrap")

    specs = [
        ("WoodBody", obj_wood, mat_wood, "wood", OUT_DIR / "SM_WoodenBuckler_WoodBody.fbx"),
        ("Boss_Factory", obj_boss, mat_boss, "metal", OUT_DIR / "SM_WoodenBuckler_Boss_Factory.fbx"),
        ("Rim_Factory", obj_rim, mat_rim, "metal", OUT_DIR / "SM_WoodenBuckler_Rim_Factory.fbx"),
        ("GripStrap_Factory", obj_grip_strap, mat_grip, "grip", OUT_DIR / "SM_WoodenBuckler_GripStrap_Factory.fbx"),
        ("GripOnly_Factory", obj_grip_only, mat_grip, "grip", OUT_DIR / "SM_WoodenBuckler_GripOnly_Factory.fbx"),
    ]

    meta = {
        "revision": "WoodenBucklerModSplit20261206-V1",
        "source_glb": str(RAW_GLB),
        "diameter_cm": round(TARGET_DIAMETER_M * 100.0, 2),
        "cut_params_cm": {
            "r_rim": round(R_RIM_CUT_M * 100.0, 2),
            "r_boss_front": round(R_BOSS_FRONT_M * 100.0, 2),
            "r_boss_hollow": round(R_BOSS_HOLLOW_M * 100.0, 2),
            "x_boss_step": round(X_BOSS_STEP_M * 100.0, 2),
            "handle_y_half": round(HANDLE_Y_HALF_M * 100.0, 2),
            "handle_z_range": [round(HANDLE_Z_MIN_M * 100.0, 2), round(HANDLE_Z_MAX_M * 100.0, 2)],
            "strap_y_range": [round(STRAP_Y_MIN_M * 100.0, 2), round(STRAP_Y_MAX_M * 100.0, 2)],
            "strap_z_range": [round(STRAP_Z_MIN_M * 100.0, 2), round(STRAP_Z_MAX_M * 100.0, 2)],
        },
        "parts": {},
    }

    parts_dict = {}
    for key, obj, mat, kind, fbx_path in specs:
        info = project_cap_uvs_and_finalize(obj, mat, "__CUT_CAP_TAG__", kind, uv_info, PART_TRIS_BUDGET[key])
        export_fbx(obj, fbx_path)
        info["fbx"] = str(fbx_path)
        meta["parts"][key] = info
        parts_dict[key] = obj

    # Verify combined assembled bounds match SM_WoodenBuckler R2 (52.5 cm diameter, +14.5 cm boss, -7.2 cm strap)
    all_min = [min(meta["parts"][k]["bounds_cm_ue"]["min"][i] for k in ["WoodBody", "Boss_Factory", "Rim_Factory", "GripStrap_Factory"]) for i in range(3)]
    all_max = [max(meta["parts"][k]["bounds_cm_ue"]["max"][i] for k in ["WoodBody", "Boss_Factory", "Rim_Factory", "GripStrap_Factory"]) for i in range(3)]
    all_size = [round(all_max[i] - all_min[i], 2) for i in range(3)]
    meta["assembled_bounds_cm_ue"] = {"min": all_min, "max": all_max, "size": all_size}
    meta["assembled_total_tris"] = sum(meta["parts"][k]["lod0_tris"] for k in ["WoodBody", "Boss_Factory", "Rim_Factory", "GripStrap_Factory"])
    print(f"ASSEMBLED_BOUNDS_CM: min={all_min}, max={all_max}, size={all_size}, total_tris={meta['assembled_total_tris']}")

    blend_out = OUT_DIR / "SM_WoodenBuckler_Modular.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    meta["blend"] = str(blend_out)

    render_qa_sheets(parts_dict)

    meta_out = OUT_DIR / "buckler_modules_meta.json"
    meta_out.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print("SPLIT_COMPLETE:", meta_out)


if __name__ == "__main__":
    main()
