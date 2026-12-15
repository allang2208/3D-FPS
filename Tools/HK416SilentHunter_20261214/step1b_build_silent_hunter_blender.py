"""
Step 1B: Build HK416 Legendary Receiver "寂静猎手消音一体化系统" (HK416SilentHunter_20261214)
         in Blender 5.1 based on the live HK416_ModularSights_Editable.blend.

Architecture (Scheme A — Hybrid Native HK416 Base + Pure Analytic CAD Hard-Surface Overhaul):
  - Preserves 100% of HK416_Manny skeleton, arms (M4_BareArmsV6), FactoryStock, FactoryRearGrip,
    FactorySights, Magazine_low (WPN_SOCKET_Magazine), Lower_body_low rear/trigger/selector/pins,
    Back_Rail_low + Front_up_Rail_low, Reload_Bar_low, Piston_low, Chamber_Cover_low, push_button_low.
  - Removes old boxy quad-rail handguard, gas block, side rails, exposed barrel & flash hider.
  - Constructs in pure orthogonal rifle millimeters (X=Right+, Y=Front+, Z=Up+, X=0 centerline,
    bore Z=+79.55mm), then maps via exact authoring.json T_ortho into SK_HK416_Manny world space:
      1. SH_Suppressor     (Y=+297..+520mm): Tapered stealth octagonal suppressor with diagonal facet
         crease, transverse CNC seam at Y=+454, 3 angled through/stepped side exhaust ports + 3 upper
         bevel exhaust ports, recessed muzzle crown + internal baffle core, rear V-chevron glow cut,
         alignment chevrons, and micro tactical stencils.
      2. SH_Handguard      (Y=+56..+297mm): Faceted forged-carbon + satin gunmetal stealth handguard,
         dual upper-side cooling windows (rear window with internal orange LED glow), horizontal CNC
         gunmetal mid-flank armor rib, front-lower recessed pocket + machined stainless hex bolt,
         mid-rear V-chevron orange groove + vertical indicator tick, rear gunmetal collar with twin
         angled '//' vents, rear V-chevron glowing tongue pocket, dark internal fluted barrel sleeve,
         and flush recessed underside 1913 compatibility rail for all 5 foregrips & flashlight.
      3. SH_UpperReceiver  (Y=-138..+58mm): Left diamond-faceted stealth triangulated wall with
         alternating planar pyramidal apexes, forged-carbon rear corner patch, continuous dual-segment
         upper diagonal glowing orange seam, and right-side stealth fairing clearing ejection port /
         brass deflector / forward assist.
      4. SH_MagwellArmor   (Y=-34..+58mm): Faceted forged-carbon magwell side panels, flared beveled
         lower lip, recessed diagonal glowing orange magwell slash, and bolt-catch framing cheeks.
  - Runs strict hard-surface integrity checks (zero bowtie quads, zero degenerate faces, valid UV0,
    24-ray BVHTree hemisphere AO baked to BYTE_COLOR "Color"), saves editable .blend, exports
    SK_HK416_SilentHunter_Manny.fbx, and renders Cycles OPTIX multi-angle verification sheets!
"""

import json
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(r"D:\FPS3D\FPSGAME")
HK_REWORK = ROOT / r"SourceAssets\HK416Reworked20260930"
HK_SLAP = ROOT / r"SourceAssets\HK416SlapSights20261001"
PROD = Path(r"F:\FPSGAMEData\ArtProduction\HK416SilentHunter_20261214")
TEX_DIR = PROD / "Textures"
EXP_DIR = PROD / "Exports"
BLEND_DIR = PROD / "Blend"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HK416SilentHunter_20261214")

for d in (EXP_DIR, BLEND_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Coordinate transform: Orthogonal Rifle MM (+X=Right, +Y=Front, +Z=Up) -> Blender World Meters
AUTH = json.loads((HK_REWORK / "authoring.json").read_text(encoding="utf-8"))
R_MAT = Matrix(AUTH["root_matrix"])
A_MAT = Matrix(AUTH["source_to_weapon_root"])
T_ORTHO_M = R_MAT @ Matrix.Translation((A_MAT[0][3], A_MAT[1][3], A_MAT[2][3])) @ Matrix.Rotation(math.pi, 4, "Z")
T_MM_TO_WORLD = T_ORTHO_M @ Matrix.Scale(0.001, 4)
T_WORLD_TO_MM = T_MM_TO_WORLD.inverted()

BORE_Z = 79.55

# UV Atlas region definitions: (u0, v0, u1, v1) in Blender UV space (V=0 bottom, V=1 top)
UV_REGIONS = {
    "gunmetal":    (0.015, 0.515, 0.485, 0.985),  # Quadrant A: Stealth CNC Gunmetal
    "carbon":      (0.515, 0.515, 0.985, 0.985),  # Quadrant B: Forged Carbon Composite
    "dark_steel":  (0.015, 0.015, 0.325, 0.485),  # Sub C1: Dark Matte Parkerized Steel
    "bright_bolt": (0.375, 0.015, 0.485, 0.225),  # Sub C2: Bright Machined Stainless Steel
    "bore_black":  (0.375, 0.275, 0.485, 0.485),  # Sub C3: Ultra-Dark Interior Shadow
    "spine_metal": (0.515, 0.275, 0.985, 0.485),  # Sub D3: Lighter Anodized Gunmetal (top spine)
    "emissive":    (0.510, 0.010, 0.730, 0.230),  # Sub D1: Orange Emissive Strip (V-profile core)
    "stencil_ora": (0.770, 0.130, 0.990, 0.230),  # Sub D2 top: Orange tactical micro-stencil
    "stencil_gry": (0.770, 0.015, 0.990, 0.115),  # Sub D2 bot: Grey tactical micro-stencil
}


# ---------------------------------------------------------------------------
# Material builders (Cycles preview + UE slot naming parity)
# ---------------------------------------------------------------------------
def build_silent_hunter_materials():
    def load_img(name: str, cs: str):
        p = TEX_DIR / name
        im = bpy.data.images.load(str(p), check_existing=True)
        im.colorspace_settings.name = cs
        return im

    im_bc = load_img("T_HK416_SilentHunter_BC.png", "sRGB")
    im_orm = load_img("T_HK416_SilentHunter_ORM.png", "Non-Color")
    im_n = load_img("T_HK416_SilentHunter_N.png", "Non-Color")
    im_em = load_img("T_HK416_SilentHunter_Emissive.png", "Non-Color")

    # Slot 1: M_HK416_SilentHunter_Armor (PBR + baked Vertex Color AO multiply)
    mat_a = bpy.data.materials.new("M_HK416_SilentHunter_Armor")
    mat_a.use_nodes = True
    nt = mat_a.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    n_bc = nt.nodes.new("ShaderNodeTexImage"); n_bc.image = im_bc
    n_orm = nt.nodes.new("ShaderNodeTexImage"); n_orm.image = im_orm
    n_n = nt.nodes.new("ShaderNodeTexImage"); n_n.image = im_n
    n_sep = nt.nodes.new("ShaderNodeSeparateColor")
    n_nrm = nt.nodes.new("ShaderNodeNormalMap"); n_nrm.inputs["Strength"].default_value = 0.85
    n_vc = nt.nodes.new("ShaderNodeVertexColor"); n_vc.layer_name = "Color"
    n_ao_mul = nt.nodes.new("ShaderNodeMix"); n_ao_mul.data_type = "RGBA"; n_ao_mul.blend_type = "MULTIPLY"
    n_ao_mul.inputs["Factor"].default_value = 0.18

    nt.links.new(n_bc.outputs["Color"], n_ao_mul.inputs["A"])
    nt.links.new(n_vc.outputs["Color"], n_ao_mul.inputs["B"])
    nt.links.new(n_ao_mul.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(n_orm.outputs["Color"], n_sep.inputs["Color"])
    nt.links.new(n_sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(n_sep.outputs["Blue"], bsdf.inputs["Metallic"])
    nt.links.new(n_n.outputs["Color"], n_nrm.inputs["Color"])
    nt.links.new(n_nrm.outputs["Normal"], bsdf.inputs["Normal"])
    # High-gloss automotive/aerospace clearcoat topcoat matching UE 5.8 MSM_ClearCoat!
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.85
        bsdf.inputs["Coat Roughness"].default_value = 0.065
        bsdf.inputs["Coat IOR"].default_value = 1.54
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.72

    # Slot 2: M_HK416_SilentHunter_Emissive (V7 Weightless Additive Volumetric Orange Pulse FX in Cycles!)
    mat_e = bpy.data.materials.new("M_HK416_SilentHunter_Emissive")
    mat_e.use_nodes = True
    nte = mat_e.node_tree
    nte.nodes.clear()
    oute = nte.nodes.new("ShaderNodeOutputMaterial")
    add_sh = nte.nodes.new("ShaderNodeAddShader")
    trans = nte.nodes.new("ShaderNodeBsdfTransparent")
    emi_halo = nte.nodes.new("ShaderNodeEmission")
    emi_core = nte.nodes.new("ShaderNodeEmission")
    add_em = nte.nodes.new("ShaderNodeAddShader")
    n_emi = nte.nodes.new("ShaderNodeTexImage"); n_emi.image = im_em
    sep_e = nte.nodes.new("ShaderNodeSeparateColor")
    vc_e = nte.nodes.new("ShaderNodeVertexColor"); vc_e.layer_name = "Color"
    sep_vc = nte.nodes.new("ShaderNodeSeparateColor")

    # Halo strength = R * VertexColor.G * 4.8; Core strength = G * VertexColor.G * 10.5
    mul_h1 = nte.nodes.new("ShaderNodeMath"); mul_h1.operation = "MULTIPLY"
    mul_h2 = nte.nodes.new("ShaderNodeMath"); mul_h2.operation = "MULTIPLY"; mul_h2.inputs[1].default_value = 4.8
    mul_c1 = nte.nodes.new("ShaderNodeMath"); mul_c1.operation = "MULTIPLY"
    mul_c2 = nte.nodes.new("ShaderNodeMath"); mul_c2.operation = "MULTIPLY"; mul_c2.inputs[1].default_value = 10.5

    emi_halo.inputs["Color"].default_value = (1.0, 0.11, 0.003, 1.0)
    emi_core.inputs["Color"].default_value = (1.0, 0.42, 0.055, 1.0)

    nte.links.new(n_emi.outputs["Color"], sep_e.inputs["Color"])
    nte.links.new(vc_e.outputs["Color"], sep_vc.inputs["Color"])
    nte.links.new(sep_e.outputs["Red"], mul_h1.inputs[0])
    nte.links.new(sep_vc.outputs["Green"], mul_h1.inputs[1])
    nte.links.new(mul_h1.outputs["Value"], mul_h2.inputs[0])
    nte.links.new(mul_h2.outputs["Value"], emi_halo.inputs["Strength"])

    nte.links.new(sep_e.outputs["Green"], mul_c1.inputs[0])
    nte.links.new(sep_vc.outputs["Green"], mul_c1.inputs[1])
    nte.links.new(mul_c1.outputs["Value"], mul_c2.inputs[0])
    nte.links.new(mul_c2.outputs["Value"], emi_core.inputs["Strength"])

    nte.links.new(emi_halo.outputs["Emission"], add_em.inputs[0])
    nte.links.new(emi_core.outputs["Emission"], add_em.inputs[1])
    nte.links.new(trans.outputs["BSDF"], add_sh.inputs[0])
    nte.links.new(add_em.outputs["Shader"], add_sh.inputs[1])
    nte.links.new(add_sh.outputs["Shader"], oute.inputs["Surface"])

    return mat_a, mat_e


# ---------------------------------------------------------------------------
# Pure Analytic CAD BMesh Helpers (in Orthogonal Rifle MM)
# ---------------------------------------------------------------------------
def add_lofted_prism(bm, rings, cap_start=True, cap_end=True, mat_idx=0, region="gunmetal",
                     diag_triangulate=None, sharp_rings=None, sharp_long=None):
    """
    Create a watertight lofted polygonal solid from ordered closed 2D/3D rings (all CCW when viewed from +Y).
    rings: list of list of Vector((x, y, z)) with identical ring length N.
    diag_triangulate: optional dict {(ring_seg_idx, edge_idx): 0 or 1} to force explicit stealth crease diagonal!
    """
    v_rings = [[bm.verts.new(p) for p in ring] for ring in rings]
    n_rings = len(v_rings)
    n_pts = len(v_rings[0])
    created_faces = []

    for r in range(n_rings - 1):
        r0 = v_rings[r]
        r1 = v_rings[r + 1]
        for i in range(n_pts):
            j = (i + 1) % n_pts
            v00, v01 = r0[i], r0[j]
            v10, v11 = r1[i], r1[j]
            diag = None if diag_triangulate is None else diag_triangulate.get((r, i))
            if diag == 0:
                f1 = bm.faces.new((v00, v01, v11))
                f2 = bm.faces.new((v00, v11, v10))
                for f in (f1, f2):
                    f.material_index = mat_idx
                    created_faces.append((f, region))
            elif diag == 1:
                f1 = bm.faces.new((v00, v01, v10))
                f2 = bm.faces.new((v01, v11, v10))
                for f in (f1, f2):
                    f.material_index = mat_idx
                    created_faces.append((f, region))
            else:
                f = bm.faces.new((v00, v01, v11, v10))
                f.material_index = mat_idx
                created_faces.append((f, region))

    if cap_start:
        f = bm.faces.new(list(reversed(v_rings[0])))
        f.material_index = mat_idx
        created_faces.append((f, region))
    if cap_end:
        f = bm.faces.new(list(v_rings[-1]))
        f.material_index = mat_idx
        created_faces.append((f, region))

    return v_rings, created_faces


def add_box_prism(bm, x0, x1, y0, y1, z0, z1, mat_idx=0, region="gunmetal"):
    """Closed axis-aligned box with clean perimeter vertex ordering (zero bowtie quads)."""
    pts = [
        Vector((x0, y0, z0)), Vector((x1, y0, z0)), Vector((x1, y1, z0)), Vector((x0, y1, z0)),
        Vector((x0, y0, z1)), Vector((x1, y0, z1)), Vector((x1, y1, z1)), Vector((x0, y1, z1)),
    ]
    v = [bm.verts.new(p) for p in pts]
    quads = [
        (v[0], v[3], v[2], v[1]),  # -Z
        (v[4], v[5], v[6], v[7]),  # +Z
        (v[0], v[1], v[5], v[4]),  # -Y
        (v[2], v[3], v[7], v[6]),  # +Y
        (v[0], v[4], v[7], v[3]),  # -X
        (v[1], v[2], v[6], v[5]),  # +X
    ]
    faces = []
    for q in quads:
        f = bm.faces.new(q)
        f.material_index = mat_idx
        faces.append((f, region))
    return faces


def add_extruded_poly_x(bm, poly_yz, x_in, x_out, mat_idx=0, region="gunmetal", bevel_out=0.0):
    """
    Extrude a 2D (y, z) CCW polygon along X from x_in to x_out.
    Optionally add a clean CNC 45-deg perimeter chamfer on the x_out face (bevel_out > 0).
    Handles both Left (-X, x_out < x_in) and Right (+X, x_out > x_in) cleanly!
    """
    n = len(poly_yz)
    cy = sum(p[0] for p in poly_yz) / n
    cz = sum(p[1] for p in poly_yz) / n

    if bevel_out > 0.0:
        # Shrink outer polygon inward by bevel_out mm along vertex radial direction
        inner_poly = []
        for y, z in poly_yz:
            dy, dz = y - cy, z - cz
            L = math.hypot(dy, dz)
            if L > 1e-4:
                scale = max(0.25, (L - bevel_out) / L)
                inner_poly.append((cy + dy * scale, cz + dz * scale))
            else:
                inner_poly.append((y, z))
        sign = 1.0 if x_out > x_in else -1.0
        x_shoulder = x_out - sign * bevel_out
        rings = [
            [Vector((x_in, y, z)) for (y, z) in poly_yz],
            [Vector((x_shoulder, y, z)) for (y, z) in poly_yz],
            [Vector((x_out, y, z)) for (y, z) in inner_poly],
        ]
    else:
        rings = [
            [Vector((x_in, y, z)) for (y, z) in poly_yz],
            [Vector((x_out, y, z)) for (y, z) in poly_yz],
        ]

    v_rings = [[bm.verts.new(p) for p in r] for r in rings]
    faces = []
    for r in range(len(v_rings) - 1):
        r0, r1 = v_rings[r], v_rings[r + 1]
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = mat_idx
            faces.append((f, region))
    f_in = bm.faces.new(list(reversed(v_rings[0])))
    f_in.material_index = mat_idx
    faces.append((f_in, region))
    f_out = bm.faces.new(list(v_rings[-1]))
    f_out.material_index = mat_idx
    faces.append((f_out, region))
    return faces


def add_pulse_fx_ribbon(bm, p0: Vector, p1: Vector, normal_out: Vector, half_w: float, depth: float = 2.0,
                        mat_idx_em: int = 1, taper0: float = 0.28, taper1: float = 0.28,
                        recess: float = 0.55, add_depth_fin: bool = True, halo_scale: float = 1.72):
    """
    V7 Weightless Multi-Layer Volumetric Additive Pulse Light-Band VFX Ribbon:
    - ZERO solid walls, ZERO backplates, ZERO end caps, ZERO opaque 3D plastic-rod geometry!
    - Layer 1 (Core, G=1.00): Recessed paper-thin plasma filament ribbon inside dark CNC trench.
    - Layer 2 (Volumetric Halo, G=0.40): Wider soft atmospheric glow sheet hovering slightly above core
      (still recessed cleanly inside the CNC chamfer!), fading smoothly to 0.000 at all 4 UV borders.
    - Layer 3 (Grazing Depth Fin, G=0.56): Optional perpendicular energy ribbon along groove centerline
      so 1P/grazing angles see genuine 3D volumetric pulse depth floating in air inside the slot!
    """
    tangent = (p1 - p0)
    L = tangent.length
    if L < 1e-4:
        return []
    t_dir = tangent / L
    n_dir = normal_out.normalized()
    w_dir = t_dir.cross(n_dir).normalized()

    ts = [0.0, 0.16, 0.50, 0.84, 1.0]
    w_scales = [
        taper0,
        0.84 + 0.16 * taper0,
        1.00,
        0.84 + 0.16 * taper1,
        taper1,
    ]

    out = []

    def emit_sheet(pts_a, pts_b, layer_w: float):
        va = [bm.verts.new(p) for p in pts_a]
        vb = [bm.verts.new(p) for p in pts_b]
        for i in range(len(ts) - 1):
            f = bm.faces.new((va[i], vb[i], vb[i + 1], va[i + 1]))
            f.material_index = mat_idx_em
            out.append((f, ("pulse_fx", ts[i], ts[i + 1], layer_w)))

    # Layer 1: Recessed Plasma Core Energy Ribbon (G = 1.00)
    core_l, core_r = [], []
    for t, ws in zip(ts, w_scales):
        pt = p0.lerp(p1, t) - n_dir * recess
        hw = half_w * 1.15 * ws
        core_l.append(pt - w_dir * hw)
        core_r.append(pt + w_dir * hw)
    emit_sheet(core_l, core_r, 1.00)

    # Layer 2: Wide Soft Volumetric Halo Sheet hovering gently inside CNC groove (G = 0.40)
    halo_recess = max(0.08, recess - 0.52)
    halo_l, halo_r = [], []
    for t, ws in zip(ts, w_scales):
        pt = p0.lerp(p1, t) - n_dir * halo_recess
        hw = half_w * halo_scale * ws
        halo_l.append(pt - w_dir * hw)
        halo_r.append(pt + w_dir * hw)
    emit_sheet(halo_l, halo_r, 0.40)

    # Layer 3: Perpendicular Grazing-Angle Depth Fin along groove center (G = 0.56)
    if add_depth_fin and depth >= 1.2:
        fin_bot, fin_top = [], []
        d_in = recess + min(depth * 0.72, 1.65)
        d_out = max(0.05, recess - 0.42)
        for t, ws in zip(ts, w_scales):
            pt = p0.lerp(p1, t)
            mid_d = 0.5 * (d_in + d_out)
            half_d = 0.5 * (d_in - d_out) * max(0.45, ws)
            fin_bot.append(pt - n_dir * (mid_d + half_d))
            fin_top.append(pt - n_dir * (mid_d - half_d))
        emit_sheet(fin_bot, fin_top, 0.56)

    return out


def make_pulse_fx_obj(name, bm, mats, face_fx_map, y_min_mm=-48.0, y_max_mm=312.0):
    """
    Finalize a weightless Additive Volumetric Pulse VFX ribbon mesh:
    - Maps UV0 to full [0..1] x [0..1] for T_HK416_SilentHunter_Emissive (R=halo, G=core, B=flow).
    - Encodes BYTE_COLOR 'Color' per corner:
        R = global rifle longitudinal phase Y_norm in [0..1] (rear -> suppressor pulse sweep!)
        G = layer energy weight (1.00 core / 0.40 wide halo / 0.56 depth fin)
        B = 1.0, A = 1.0
    - Zero bevel, zero edge-split, visible_shadow = False!
    """
    uv_layer = bm.loops.layers.uv.verify()
    face_weights = []
    for f in bm.faces:
        info = face_fx_map.get(f, ("pulse_fx", 0.0, 1.0, 1.0))
        _, ua, ub, lw = info
        loops = list(f.loops)
        if len(loops) == 4:
            for lp, uv in zip(loops, [(ua, 0.0), (ua, 1.0), (ub, 1.0), (ub, 0.0)]):
                lp[uv_layer].uv = uv
        face_weights.append(float(lw))

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if me.uv_layers:
        me.uv_layers[0].name = "UVMap"

    if "Color" in me.color_attributes:
        me.color_attributes.remove(me.color_attributes["Color"])
    col_attr = me.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
    inv_span = 1.0 / max(y_max_mm - y_min_mm, 1e-4)
    for pi, poly in enumerate(me.polygons):
        lw = face_weights[pi] if pi < len(face_weights) else 1.0
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            vy = me.vertices[vi].co.y
            yn = max(0.0, min(1.0, (vy - y_min_mm) * inv_span))
            col_attr.data[li].color = (yn, lw, 1.0, 1.0)

    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.visible_shadow = False
    return ob


def add_cylinder_y(bm, cx, cz, y0, y1, radius, segs=32, mat_idx=0, region="dark_steel", cap0=True, cap1=True):
    """Watertight cylinder along Y axis (closed ring reusing index 0!)."""
    r0, r1 = [], []
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        x = cx + math.cos(ang) * radius
        z = cz + math.sin(ang) * radius
        r0.append(bm.verts.new(Vector((x, y0, z))))
        r1.append(bm.verts.new(Vector((x, y1, z))))
    faces = []
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
        f.material_index = mat_idx
        faces.append((f, region))
    if cap0:
        f = bm.faces.new(list(reversed(r0))); f.material_index = mat_idx; faces.append((f, region))
    if cap1:
        f = bm.faces.new(list(r1)); f.material_index = mat_idx; faces.append((f, region))
    return faces


def add_cylinder_x(bm, cy, cz, x0, x1, radius, segs=18, mat_idx=0, region="bright_bolt"):
    """Watertight cylinder/hex bolt along X axis."""
    r0, r1 = [], []
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        y = cy + math.cos(ang) * radius
        z = cz + math.sin(ang) * radius
        r0.append(bm.verts.new(Vector((x0, y, z))))
        r1.append(bm.verts.new(Vector((x1, y, z))))
    faces = []
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
        f.material_index = mat_idx
        faces.append((f, region))
    f0 = bm.faces.new(list(reversed(r0))); f0.material_index = mat_idx; faces.append((f0, region))
    f1 = bm.faces.new(list(r1)); f1.material_index = mat_idx; faces.append((f1, region))
    return faces


def apply_box_uvs(bm, face_region_map, scale_mm=160.0):
    """
    Assign crisp non-overlapping box-projected UVs into each face's designated 4K atlas region.
    Special handling for 'emissive_left'/'emissive_right' so the glowing filament core runs
    exactly down the center of every orange light strip!
    """
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        reg = face_region_map.get(f, "gunmetal")
        if isinstance(reg, tuple) and reg[0] in ("emissive_left", "emissive_right"):
            kind, fa, fb = reg
            u0, v0, u1, v1 = UV_REGIONS["emissive"]
            ua = u0 + (u1 - u0) * fa
            ub = u0 + (u1 - u0) * fb
            vm = 0.5 * (v0 + v1)
            loops = list(f.loops)
            if len(loops) == 4:
                uvs = [(ua, v0), (ua, vm), (ub, vm), (ub, v0)] if kind == "emissive_left" else [(ua, vm), (ua, v1), (ub, v1), (ub, vm)]
                for lp, uv in zip(loops, uvs):
                    lp[uv_layer].uv = uv
            else:
                for lp in loops:
                    lp[uv_layer].uv = (0.5 * (ua + ub), vm)
            continue
        if reg in ("emissive_left", "emissive_right"):
            u0, v0, u1, v1 = UV_REGIONS["emissive"]
            vm = 0.5 * (v0 + v1)
            loops = list(f.loops)
            if len(loops) == 4:
                if reg == "emissive_left":
                    uvs = [(u0, v0), (u0, vm), (u1, vm), (u1, v0)]
                else:
                    uvs = [(u0, vm), (u0, v1), (u1, v1), (u1, vm)]
                for lp, uv in zip(loops, uvs):
                    lp[uv_layer].uv = uv
            else:
                for lp in loops:
                    lp[uv_layer].uv = (0.5 * (u0 + u1), vm)
            continue

        u0, v0, u1, v1 = UV_REGIONS.get(reg, UV_REGIONS["gunmetal"])
        du, dv = u1 - u0, v1 - v0
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        # Tile within region with clean repeat clamping (wrap cleanly inside sub-quadrant)
        # Use local face centroid to anchor tiling inside quadrant without crossing quadrant boundary!
        pts2d = []
        for lp in f.loops:
            co = lp.vert.co
            if ax >= ay and ax >= az:
                pts2d.append((co.y, co.z))
            elif ay >= ax and ay >= az:
                pts2d.append((co.x, co.z))
            else:
                pts2d.append((co.y, co.x))

        # Normalize per-face coordinates cleanly into [0.05..0.95] of the target region using fixed physical scale
        sc = 115.0 if reg == "carbon" else scale_mm
        if reg in ("stencil_ora", "stencil_gry"):
            # Map face bbox directly onto stencil patch
            mn0 = min(p[0] for p in pts2d); mx0 = max(p[0] for p in pts2d)
            mn1 = min(p[1] for p in pts2d); mx1 = max(p[1] for p in pts2d)
            sp0 = max(mx0 - mn0, 1e-4); sp1 = max(mx1 - mn1, 1e-4)
            for lp, (p0, p1) in zip(f.loops, pts2d):
                fu = (p0 - mn0) / sp0
                fv = (p1 - mn1) / sp1
                lp[uv_layer].uv = (u0 + fu * du, v0 + fv * dv)
        else:
            # Deterministic physical-scale mapping anchored to face center so adjacent coplanar faces align seamlessly!
            c0 = sum(p[0] for p in pts2d) / len(pts2d)
            c1 = sum(p[1] for p in pts2d) / len(pts2d)
            # Hash-free continuous wrap: place face span inside region around ((c/sc) % 0.55 + 0.22)
            base_u = ((c0 / sc) % 0.52) + 0.24
            base_v = ((c1 / sc) % 0.52) + 0.24
            for lp, (p0, p1) in zip(f.loops, pts2d):
                fu = max(0.02, min(0.98, base_u + (p0 - c0) / sc))
                fv = max(0.02, min(0.98, base_v + (p1 - c1) / sc))
                lp[uv_layer].uv = (u0 + fu * du, v0 + fv * dv)


def run_boolean_diff(target_obj, cutter_obj, solver="EXACT"):
    """Apply clean Boolean DIFFERENCE on a watertight solid (BEFORE EdgeSplit!) and verify non-empty."""
    pre_verts = len(target_obj.data.vertices)
    mod = target_obj.modifiers.new("BoolCut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cutter_obj
    mod.solver = solver
    bpy.context.view_layer.objects.active = target_obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter_obj, do_unlink=True)
    bm = bmesh.new()
    bm.from_mesh(target_obj.data)
    bmesh.ops.dissolve_degenerate(bm, dist=0.03, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(target_obj.data)
    bm.free()
    post_verts = len(target_obj.data.vertices)
    if post_verts == 0:
        raise RuntimeError(f"Boolean collapsed {target_obj.name} from {pre_verts} to 0 verts!")


def create_solid_obj(name, bm, mats, face_region_map=None):
    """Create a watertight manifold mesh object with UVs assigned — ready for safe Booleans BEFORE Bevel/EdgeSplit."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.dissolve_degenerate(bm, dist=0.02, edges=bm.edges)
    if face_region_map is not None:
        apply_box_uvs(bm, face_region_map)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.uv_layers[0].name = "UVMap"
    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    mesh.update()
    return obj


def finalize_cnc_obj(obj, bevel_width=0.0, bevel_segs=2, bevel_angle_deg=32.0, edge_split_angle_deg=26.0):
    """Apply CNC Bevel + Smooth Shading + Hard-Edge Split AFTER all Booleans are finished."""
    if bevel_width > 0.0:
        bev = obj.modifiers.new("CNC_Bevel", "BEVEL")
        bev.width = bevel_width
        bev.segments = bevel_segs
        bev.limit_method = "ANGLE"
        bev.angle_limit = math.radians(bevel_angle_deg)
        bev.use_clamp_overlap = True
        bev.harden_normals = False
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=bev.name)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.dissolve_degenerate(bm, dist=0.02, edges=bm.edges)
    bm.to_mesh(obj.data)
    bm.free()

    mesh = obj.data
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    if edge_split_angle_deg > 0:
        es = obj.modifiers.new("HardEdge", "EDGE_SPLIT")
        es.use_edge_angle = True
        es.split_angle = math.radians(edge_split_angle_deg)
        es.use_edge_sharp = True
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=es.name)

    mesh.update()
    assert len(obj.data.vertices) > 0, f"Empty mesh after finalize: {obj.name}"
    return obj


def make_mesh_obj(name, bm, mats, face_region_map=None, bevel_width=0.0, bevel_segs=2,
                  bevel_angle_deg=32.0, edge_split_angle_deg=26.0):
    """Single-step helper for parts that do NOT need downstream Boolean cuts."""
    obj = create_solid_obj(name, bm, mats, face_region_map)
    return finalize_cnc_obj(obj, bevel_width, bevel_segs, bevel_angle_deg, edge_split_angle_deg)


def apply_cutter_bm(target_obj, bm_cutter, label="Cut"):
    """Helper to convert a single watertight cutter BMesh and subtract from target_obj."""
    bmesh.ops.recalc_face_normals(bm_cutter, faces=bm_cutter.faces)
    m = bpy.data.meshes.new(label)
    bm_cutter.to_mesh(m)
    bm_cutter.free()
    o = bpy.data.objects.new(label, m)
    bpy.context.scene.collection.objects.link(o)
    run_boolean_diff(target_obj, o, solver="EXACT")


# ---------------------------------------------------------------------------
# MODULE 1: Integrated Tapered Stealth Suppressor (Y = +297..+520 mm)
# ---------------------------------------------------------------------------
def build_suppressor(mats):
    bm = bmesh.new()
    fmap = {}

    def sup_ring(y, x_top, z_top, x_um, z_um, x_mid, z_mid, x_lm, z_lm, x_bot, z_bot,
                 y_top_off=0.0, y_mid_off=0.0, y_bot_off=0.0):
        # 10-point CCW ring when looking from +Y towards -Y (Wait: CCW in XZ plane -> normal outward!)
        # Order: top-right, upper-right, mid-right, lower-right, bot-right,
        #        bot-left, lower-left, mid-left, upper-left, top-left
        return [
            Vector((+x_top, y + y_top_off, z_top)),
            Vector((+x_um,  y + (y_top_off + y_mid_off) * 0.5, z_um)),
            Vector((+x_mid, y + y_mid_off, z_mid)),
            Vector((+x_lm,  y + (y_bot_off + y_mid_off) * 0.5, z_lm)),
            Vector((+x_bot, y + y_bot_off, z_bot)),
            Vector((-x_bot, y + y_bot_off, z_bot)),
            Vector((-x_lm,  y + (y_bot_off + y_mid_off) * 0.5, z_lm)),
            Vector((-x_mid, y + y_mid_off, z_mid)),
            Vector((-x_um,  y + (y_top_off + y_mid_off) * 0.5, z_um)),
            Vector((-x_top, y + y_top_off, z_top)),
        ]

    # Key Y stations matching Side & Top Reference Crops:
    # Station 0: Rear V-chevron rim (mid-flank extends back to +298.5; upper & lower bevel corners step forward to +307.5!)
    # Station 1: Rear collar shoulder (+311.0)
    # Station 2..4: Hairline CNC transverse seam at Y=+456 (top) slanting slightly forward-back to Y=+447 (bottom)
    # Station 5..6: Front brake nose (+518.5..+520.0)
    rings = [
        sup_ring(298.5, 11.8, 106.2, 21.0, 99.0, 24.4, 86.2, 22.8, 69.8, 11.4, 58.6,
                 y_top_off=+9.0, y_mid_off=0.0, y_bot_off=+9.0),
        sup_ring(311.0, 11.4, 105.8, 20.6, 98.8, 24.1, 86.3, 22.5, 70.0, 11.2, 59.0),
        sup_ring(454.8,  7.2,  99.2, 16.5, 94.8, 19.3, 87.6, 17.8, 71.8,  9.2, 63.4,
                 y_top_off=+2.0, y_mid_off=-1.5, y_bot_off=-8.0),
        sup_ring(455.8,  6.3,  98.2, 15.3, 93.8, 18.0, 87.4, 16.7, 72.5,  8.3, 64.2,
                 y_top_off=+2.0, y_mid_off=-1.5, y_bot_off=-8.0),
        sup_ring(456.8,  7.2,  99.1, 16.5, 94.7, 19.3, 87.6, 17.8, 71.8,  9.2, 63.5,
                 y_top_off=+2.0, y_mid_off=-1.5, y_bot_off=-8.0),
        sup_ring(518.5,  7.1,  97.2, 15.6, 93.4, 18.0, 86.8, 16.6, 72.5,  8.8, 65.2),
        sup_ring(520.0,  6.2,  96.0, 14.4, 92.4, 16.8, 86.4, 15.5, 73.2,  7.8, 66.2),
    ]

    # Force explicit diagonal stealth crease on main body (segment r=1: Y=311..455.2)!
    diag_map = {
        (1, 0): 1,  # right top-bevel diagonal crease
        (1, 1): 0,  # right upper-side diagonal crease (rear upper-shoulder -> front mid-ridge!)
        (1, 7): 1,  # left upper-side diagonal crease (rear upper-shoulder -> front mid-ridge!)
        (1, 8): 0,  # left top-bevel diagonal crease
    }
    _, faces = add_lofted_prism(bm, rings, cap_start=True, cap_end=True, mat_idx=0,
                                region="gunmetal", diag_triangulate=diag_map)
    for f, reg in faces:
        f.normal_update()
        if f.normal.z > 0.90 and f.calc_center_median().y > 305.0:
            fmap[f] = "spine_metal"
        else:
            fmap[f] = reg

    # Create WATERTIGHT solid FIRST (NO Bevel/EdgeSplit yet!) so Booleans stay 100% manifold!
    sup_obj = create_solid_obj("SH_Suppressor_Shell", bm, mats, fmap)

    # --- Boolean Cut 1: Stepped front muzzle crown & deep hollow bore at Y = +520 ---
    for rad, y0 in [(10.2, 513.5), (6.2, 456.0)]:
        bm_c = bmesh.new()
        add_cylinder_y(bm_c, 0.0, BORE_Z, y0, 526.0, rad, segs=32)
        apply_cutter_bm(sup_obj, bm_c, f"Cut_Bore_{rad}")

    # --- Boolean Cut 2: 3 Taller Sleeker Angled Side Exhaust Ports (Y = +459..+513 mm) ---
    slant = 7.0  # top edge leans forward (+Y) by 7.0mm vs bottom edge!
    z_lo, z_hi = 70.8, 87.2
    slot_specs = [
        (498.5, 505.5,  0.0),  # Slot 1 (front): through-cut!
        (483.0, 491.0,  0.0),  # Slot 2 (middle): through-cut!
        (458.5, 476.0, 13.0),  # Slot 3 (rear wide trapezoid bay): 5mm crisp recess!
    ]
    for idx, (yb0, yb1, x_in) in enumerate(slot_specs):
        poly = [(yb0, z_lo), (yb1, z_lo), (yb1 + slant, z_hi), (yb0 + slant, z_hi)]
        if x_in == 0.0:
            bm_v = bmesh.new()
            add_extruded_poly_x(bm_v, poly, -28.0, +28.0)
            apply_cutter_bm(sup_obj, bm_v, f"Cut_SidePort_{idx}")
        else:
            for sx in (-1.0, +1.0):
                bm_v = bmesh.new()
                x_a, x_b = (sx * 28.0, sx * x_in) if sx < 0 else (sx * x_in, sx * 28.0)
                add_extruded_poly_x(bm_v, poly, x_a, x_b)
                apply_cutter_bm(sup_obj, bm_v, f"Cut_SideBay_{idx}_{int(sx)}")

    # --- Boolean Cut 3: 3 Matching Upper-Bevel Angled Vents visible in TOP VIEW ---
    for idx, (yb0, yb1) in enumerate([(501.0, 507.5), (485.5, 493.0), (467.0, 478.0)]):
        for sx in (-1.0, +1.0):
            bm_u = bmesh.new()
            pts_u = [
                Vector((sx * 9.6,  yb0 + 3.2, 91.2)),
                Vector((sx * 19.5, yb0,       91.2)),
                Vector((sx * 19.5, yb1,       91.2)),
                Vector((sx * 9.6,  yb1 + 3.2, 91.2)),
                Vector((sx * 9.6,  yb0 + 3.2, 102.0)),
                Vector((sx * 19.5, yb0,       102.0)),
                Vector((sx * 19.5, yb1,       102.0)),
                Vector((sx * 9.6,  yb1 + 3.2, 102.0)),
            ]
            vs = [bm_u.verts.new(p) for p in pts_u]
            for q in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(2,3,7,6),(0,4,7,3),(1,2,6,5)]:
                bm_u.faces.new([vs[i] for i in q])
            apply_cutter_bm(sup_obj, bm_u, f"Cut_TopVent_{idx}_{int(sx)}")

    # --- Boolean Cut 4: Recessed Rear Alignment Triangles (◄) on Mid-Flanks (Y=303..314, Z=78..85.5) ---
    for sx in (-1.0, +1.0):
        bm_t = bmesh.new()
        tri_yz = [(303.5, 78.2), (313.5, 81.8), (303.5, 85.4)]
        x_a, x_b = (sx * 27.0, sx * 22.4) if sx < 0 else (sx * 22.4, sx * 27.0)
        add_extruded_poly_x(bm_t, tri_yz, x_a, x_b)
        apply_cutter_bm(sup_obj, bm_t, f"Cut_SupTri_{int(sx)}")

    # Paint newly created Boolean inner faces dark bore_black / dark_steel cleanly
    bm_fix = bmesh.new()
    bm_fix.from_mesh(sup_obj.data)
    uv_l = bm_fix.loops.layers.uv.verify()
    u0, v0, u1, v1 = UV_REGIONS["bore_black"]
    u0d, v0d, u1d, v1d = UV_REGIONS["dark_steel"]
    for f in bm_fix.faces:
        c = f.calc_center_median()
        in_bore = (c.y > 455.0 and math.hypot(c.x, c.z - BORE_Z) < 10.6)
        in_vent = (c.y > 456.0 and c.y < 516.0 and abs(c.x) < 17.5 and c.z > 70.0 and c.z < 96.5)
        in_tri = (c.y > 302.5 and c.y < 314.5 and abs(c.x) > 21.5 and abs(c.x) < 23.8 and c.z > 77.5 and c.z < 86.2)
        if in_bore or in_vent or in_tri:
            for lp in f.loops:
                lp[uv_l].uv = (0.5 * (u0 + u1), 0.5 * (v0 + v1)) if in_bore else (0.5 * (u0d + u1d), 0.5 * (v0d + v1d))
    bm_fix.to_mesh(sup_obj.data); bm_fix.free()

    # Finalize Suppressor with crisp glossy CNC Bevel (0.55mm catches clean specular rim highlights!)
    finalize_cnc_obj(sup_obj, bevel_width=0.55, bevel_segs=2, bevel_angle_deg=32.0, edge_split_angle_deg=18.0)

    # Add inner dark steel suppressor baffle core + angled port divider fins + crisp flush laser stencils
    bm_in = bmesh.new()
    fmap_in = {}
    # Inner dark junction core + faceted matte CNC mechanical bulkhead bridging Y=292..309
    # strictly inside the outer suppressor/handguard shell so V-seam trench has ZERO sky see-through!
    for f, rg in add_cylinder_y(bm_in, 0.0, BORE_Z, 290.0, 312.0, 15.2, segs=24, mat_idx=0, region="bore_black"):
        fmap_in[f] = rg
    sup_bulk_rings = []
    for by in (292.0, 309.0):
        sup_bulk_rings.append([
            Vector((+10.5, by, 102.5)),
            Vector((+19.0, by,  96.2)),
            Vector((+20.6, by,  86.0)),
            Vector((+20.6, by,  73.5)),
            Vector((+18.4, by,  62.5)),
            Vector((+10.5, by,  57.5)),
            Vector((-10.5, by,  57.5)),
            Vector((-18.4, by,  62.5)),
            Vector((-20.6, by,  73.5)),
            Vector((-20.6, by,  86.0)),
            Vector((-19.0, by,  96.2)),
            Vector((-10.5, by, 102.5)),
        ])
    _, f_sbulk = add_lofted_prism(bm_in, sup_bulk_rings, cap_start=True, cap_end=True, mat_idx=0, region="bore_black")
    for f, rg in f_sbulk:
        fmap_in[f] = rg
    # Machined stainless front muzzle crown ring inset slightly at Y=513.5..515.8
    segs = 24
    r_out, r_in = 10.4, 6.2
    for r_y0, r_y1 in [(458.0, 483.0), (493.0, 514.0)]:
        ring_o0, ring_o1, ring_i0, ring_i1 = [], [], [], []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            ca, sa = math.cos(ang), math.sin(ang)
            ring_o0.append(bm_in.verts.new(Vector((ca * r_out, r_y0, BORE_Z + sa * r_out))))
            ring_o1.append(bm_in.verts.new(Vector((ca * r_out, r_y1, BORE_Z + sa * r_out))))
            ring_i0.append(bm_in.verts.new(Vector((ca * r_in,  r_y0, BORE_Z + sa * r_in))))
            ring_i1.append(bm_in.verts.new(Vector((ca * r_in,  r_y1, BORE_Z + sa * r_in))))
        for i in range(segs):
            j = (i + 1) % segs
            for q, rg in [
                ((ring_o0[i], ring_o0[j], ring_o1[j], ring_o1[i]), "dark_steel"),
                ((ring_i0[j], ring_i0[i], ring_i1[i], ring_i1[j]), "bore_black"),
                ((ring_i0[i], ring_i0[j], ring_o0[j], ring_o0[i]), "dark_steel"),
                ((ring_o1[i], ring_o1[j], ring_i1[j], ring_i1[i]), "dark_steel"),
            ]:
                f = bm_in.faces.new(q); f.material_index = 0; fmap_in[f] = rg
    # Precision internal angled baffle divider blades inside exhaust ports (Y=485, 501)
    for by in (487.0, 502.5):
        for f, rg in add_box_prism(bm_in, -12.5, +12.5, by - 1.1, by + 1.1, 71.5, 87.5, mat_idx=0, region="gunmetal"):
            fmap_in[f] = rg

    # Keep suppressor flanks 100% monolithic seamless glossy anodized titanium-gunmetal (zero decal seam box!)
    in_obj = make_mesh_obj("SH_Suppressor_CoreAndDecals", bm_in, mats, fmap_in,
                           bevel_width=0.0, edge_split_angle_deg=30.0)

    # --- V7 Weightless Additive Volumetric Pulse Light-Band VFX inside Suppressor-Handguard V-Seam ---
    bm_g = bmesh.new()
    fmap_g = {}
    for sx in (-1.0, +1.0):
        # Upper side bevel pulse FX ribbon
        for f, rg in add_pulse_fx_ribbon(
            bm_g,
            Vector((sx * 22.8, 297.2, 87.6)),
            Vector((sx * 20.1, 305.5, 98.4)),
            Vector((sx * 0.90, -0.32, 0.28)),
            half_w=1.35, depth=2.4, taper0=0.28, taper1=0.38, recess=0.68
        ):
            fmap_g[f] = rg
        # Top 45-deg bevel pulse FX ribbon (continuous into top view!)
        for f, rg in add_pulse_fx_ribbon(
            bm_g,
            Vector((sx * 20.1, 298.4, 99.1)),
            Vector((sx * 11.8, 306.0, 105.3)),
            Vector((sx * 0.45, -0.20, 0.86)),
            half_w=1.35, depth=2.2, taper0=0.38, taper1=0.22, recess=0.68
        ):
            fmap_g[f] = rg
        # Lower side bevel pulse FX ribbon
        for f, rg in add_pulse_fx_ribbon(
            bm_g,
            Vector((sx * 22.6, 297.2, 73.6)),
            Vector((sx * 19.7, 305.2, 62.0)),
            Vector((sx * 0.90, -0.32, -0.28)),
            half_w=1.35, depth=2.4, taper0=0.28, taper1=0.24, recess=0.68
        ):
            fmap_g[f] = rg

    glow_sup = make_pulse_fx_obj("SH_Suppressor_PulseFX", bm_g, mats, fmap_g)
    return [sup_obj, in_obj, glow_sup]


# ---------------------------------------------------------------------------
# MODULE 2: Faceted Stealth Handguard (Y = +56..+297 mm)
# ---------------------------------------------------------------------------
def build_handguard(mats):
    bm = bmesh.new()
    fmap = {}

    def hg_ring(y, x_top, z_top, x_ub, z_ub, x_mid, z_mid_hi, z_mid_lo, x_lb, z_lb, x_bot, z_bot,
                y_top_off=0.0, y_mid_off=0.0, y_bot_off=0.0):
        # 12-point symmetric faceted handguard cross-section
        return [
            Vector((+x_top, y + y_top_off, z_top)),
            Vector((+x_ub,  y + (y_top_off + y_mid_off) * 0.5, z_ub)),
            Vector((+x_mid, y + y_mid_off, z_mid_hi)),
            Vector((+x_mid, y + y_mid_off, z_mid_lo)),
            Vector((+x_lb,  y + (y_bot_off + y_mid_off) * 0.5, z_lb)),
            Vector((+x_bot, y + y_bot_off, z_bot)),
            Vector((-x_bot, y + y_bot_off, z_bot)),
            Vector((-x_lb,  y + (y_bot_off + y_mid_off) * 0.5, z_lb)),
            Vector((-x_mid, y + y_mid_off, z_mid_lo)),
            Vector((-x_mid, y + y_mid_off, z_mid_hi)),
            Vector((-x_ub,  y + (y_top_off + y_mid_off) * 0.5, z_ub)),
            Vector((-x_top, y + y_top_off, z_top)),
        ]

    # Segment A: Front Forged-Carbon Handguard Body (Y = +126..+304 mm)
    # Front nose extends smoothly to meet suppressor rear V-chevron (mid-flank Y=+296.0, upper/lower Y=+304.5!)
    rings_front = [
        # Rear V-chevron edge of carbon section (mid-flank Y=+134; top/bottom sweep back to Y=+116!)
        hg_ring(126.0, 11.4, 111.9, 23.0, 108.5, 25.5, 91.5, 71.0, 23.2, 55.8, 12.2, 52.0,
                y_top_off=-10.0, y_mid_off=+8.0, y_bot_off=-10.0),
        hg_ring(146.0, 11.4, 111.9, 23.0, 108.5, 25.5, 91.5, 71.0, 23.2, 55.8, 12.2, 52.0),
        hg_ring(280.0, 11.4, 111.9, 23.0, 108.5, 25.5, 91.5, 71.0, 23.2, 55.8, 12.2, 52.0),
        # Front beveled nose matching suppressor rear V-chevron (only 2.5mm recessed orange seam between them!)
        hg_ring(296.2, 11.6, 106.2, 21.2, 99.2, 24.5, 87.2, 73.5, 21.8, 61.5, 11.4, 58.6,
                y_top_off=+7.8, y_mid_off=0.0, y_bot_off=+7.8),
    ]
    _, f_front = add_lofted_prism(bm, rings_front, cap_start=True, cap_end=True, mat_idx=0, region="carbon")
    for f, rg in f_front:
        f.normal_update()
        if abs(f.normal.z) > 0.94:
            fmap[f] = "gunmetal"
        else:
            fmap[f] = "carbon"

    # WATERTIGHT SOLID FIRST (NO Bevel/EdgeSplit yet!)
    hg_front = create_solid_obj("SH_Handguard_FrontCarbon", bm, mats, fmap)

    # Sequential watertight Boolean cuts on Front Carbon Handguard!
    # 1) Dual ENCLOSED upper-side cooling windows (Y=+232..+268 & Y=+180..+216) — framed solidly on ALL 4 SIDES!
    #    Side wall cut: Z=+94.0..+103.5 (leaves crisp 6.5mm forged-carbon top bridge intact!)
    #    Top-bevel cut: slanted through the 45-deg bevel (X=±15.8..±23.2) so Top View shows crisp enclosed trapezoid windows!
    for w_idx, (y0, y1) in enumerate([(232.0, 268.0), (180.0, 216.0)]):
        for sx in (-1.0, +1.0):
            # Side-angled trapezoidal window cutter (stays cleanly below Z=104.2 so top carbon border NEVER breaks!)
            bm_w = bmesh.new()
            poly_side = [(y0, 94.2), (y1, 94.2), (y1 - 4.8, 103.6), (y0 - 4.8, 103.6)]
            x_a, x_b = (sx * 29.0, sx * 15.2) if sx < 0 else (sx * 15.2, sx * 29.0)
            add_extruded_poly_x(bm_w, poly_side, x_a, x_b)
            apply_cutter_bm(hg_front, bm_w, f"Cut_HGWinSide_{w_idx}_{int(sx)}")

            # Matching enclosed trapezoidal skylight through the 45-deg upper bevel (X=±14.8..±21.8, cleanly inside rail & shoulder!)
            bm_wt = bmesh.new()
            pts_wt = [
                Vector((sx * 14.8, y0 - 2.0,  96.0)),
                Vector((sx * 21.8, y0 + 2.0,  96.0)),
                Vector((sx * 21.8, y1 - 2.0,  96.0)),
                Vector((sx * 14.8, y1 - 6.0,  96.0)),
                Vector((sx * 14.8, y0 - 2.0, 113.5)),
                Vector((sx * 21.8, y0 + 2.0, 113.5)),
                Vector((sx * 21.8, y1 - 2.0, 113.5)),
                Vector((sx * 14.8, y1 - 6.0, 113.5)),
            ]
            vs = [bm_wt.verts.new(p) for p in pts_wt]
            for q in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(2,3,7,6),(0,4,7,3),(1,2,6,5)]:
                bm_wt.faces.new([vs[i] for i in q])
            apply_cutter_bm(hg_front, bm_wt, f"Cut_HGWinTop_{w_idx}_{int(sx)}")

    # 2) Front-lower octagonal locking bolt pocket (Y=+248..+268, Z=+60..+69.5)
    poly_p = [(250.5, 60.2), (265.5, 60.2), (268.0, 63.0), (268.0, 67.2),
              (265.5, 69.8), (250.5, 69.8), (248.0, 67.2), (248.0, 63.0)]
    for sx in (-1.0, +1.0):
        bm_p = bmesh.new()
        x_a, x_b = (sx * 29.0, sx * 21.2) if sx < 0 else (sx * 21.2, sx * 29.0)
        add_extruded_poly_x(bm_p, poly_p, x_a, x_b)
        apply_cutter_bm(hg_front, bm_p, f"Cut_HGBoltPocket_{int(sx)}")

    # 3) Front alignment triangle (►) at Y=+281..+292, Z=+78..+85.5
    for sx in (-1.0, +1.0):
        bm_t = bmesh.new()
        tri_f = [(291.5, 78.2), (291.5, 85.4), (281.5, 81.8)]
        x_a, x_b = (sx * 28.0, sx * 22.8) if sx < 0 else (sx * 22.8, sx * 28.0)
        add_extruded_poly_x(bm_t, tri_f, x_a, x_b)
        apply_cutter_bm(hg_front, bm_t, f"Cut_HGTri_{int(sx)}")

    # Set recessed window/pocket inner walls to dark bore_black / dark_steel
    bm_f = bmesh.new()
    bm_f.from_mesh(hg_front.data)
    uv_l = bm_f.loops.layers.uv.verify()
    u0d, v0d, u1d, v1d = UV_REGIONS["dark_steel"]
    u0b, v0b, u1b, v1b = UV_REGIONS["bore_black"]
    for f in bm_f.faces:
        c = f.calc_center_median()
        if (174.0 < c.y < 273.0 and c.z > 94.0 and c.z < 109.5 and abs(c.x) < 24.2) or \
           (247.0 < c.y < 269.0 and 59.5 < c.z < 70.5 and abs(c.x) < 24.4):
            for lp in f.loops:
                lp[uv_l].uv = (0.5 * (u0b + u1b), 0.5 * (v0b + v1b))
        elif 280.5 < c.y < 292.5 and 77.5 < c.z < 86.2 and abs(c.x) < 24.4:
            for lp in f.loops:
                lp[uv_l].uv = (0.5 * (u0d + u1d), 0.5 * (v0d + v1d))
    bm_f.to_mesh(hg_front.data); bm_f.free()

    # Finalize Front Carbon Handguard with glossy 0.55mm 2-seg CNC bevel LAST!
    finalize_cnc_obj(hg_front, bevel_width=0.55, bevel_segs=2, bevel_angle_deg=32.0, edge_split_angle_deg=24.0)

    # --- Segment B: Rear Gunmetal Handguard Collar (Y = +56..+126 mm) ---
    # Match Y=+56.0 upper & side shoulder to SH_UpperReceiver (x_ub=22.4 @ z=95.0, x_top=14.8 @ z=110.2) for zero step!
    bm_r = bmesh.new()
    fmap_r = {}
    rings_rear = [
        hg_ring(56.0, 11.4, 110.5, 22.2, 96.5, 24.2, 89.5, 70.5, 21.4, 57.5, 12.2, 53.2),
        hg_ring(88.0, 11.4, 111.9, 23.0, 108.5, 25.5, 91.5, 71.0, 23.2, 55.8, 12.2, 52.0),
        hg_ring(121.0, 11.4, 111.9, 23.0, 108.5, 25.5, 91.5, 71.0, 23.2, 55.8, 12.2, 52.0,
                y_top_off=-10.0, y_mid_off=+8.0, y_bot_off=-10.0),
    ]
    _, f_rear = add_lofted_prism(bm_r, rings_rear, cap_start=True, cap_end=True, mat_idx=0, region="gunmetal")
    for f, rg in f_rear:
        fmap_r[f] = rg

    hg_rear = create_solid_obj("SH_Handguard_RearCollar", bm_r, mats, fmap_r)

    # Sequential watertight Booleans on Rear Gunmetal Collar:
    # 1) Twin parallel angled vent slashes ('//') on upper bevel (visible in BOTH Side & Top views!)
    for s_idx, y_base in enumerate((93.0, 102.0)):
        for sx in (-1.0, +1.0):
            bm_s = bmesh.new()
            pts_s = [
                Vector((sx * 16.5, y_base - 5.5,  96.5)),
                Vector((sx * 16.5, y_base - 2.0,  96.5)),
                Vector((sx * 16.5, y_base - 6.0, 113.5)),
                Vector((sx * 16.5, y_base - 9.5, 113.5)),
                Vector((sx * 28.5, y_base + 0.5,  96.5)),
                Vector((sx * 28.5, y_base + 4.0,  96.5)),
                Vector((sx * 28.5, y_base - 0.5, 113.5)),
                Vector((sx * 28.5, y_base - 4.0, 113.5)),
            ]
            vs = [bm_s.verts.new(p) for p in pts_s]
            for q in [(0,1,2,3),(4,7,6,5),(0,4,5,1),(2,6,7,3),(0,3,7,4),(1,5,6,2)]:
                bm_s.faces.new([vs[i] for i in q])
            apply_cutter_bm(hg_rear, bm_s, f"Cut_Slash_{s_idx}_{int(sx)}")

    # 2) Rear forward-pointing glowing V-pocket recesses (widened +0.8mm for bolder orange V-chevron glow!)
    poly_up_v = [(54.5, 90.8), (87.5, 85.8), (85.5, 90.8), (54.5, 97.6)]
    poly_lo_v = [(54.5, 61.4), (85.5, 70.6), (87.5, 75.2), (54.5, 68.4)]
    for v_idx, poly_v in enumerate((poly_up_v, poly_lo_v)):
        for sx in (-1.0, +1.0):
            bm_v = bmesh.new()
            x_a, x_b = (sx * 29.0, sx * 21.0) if sx < 0 else (sx * 21.0, sx * 29.0)
            add_extruded_poly_x(bm_v, poly_v, x_a, x_b)
            apply_cutter_bm(hg_rear, bm_v, f"Cut_RearV_{v_idx}_{int(sx)}")

    # 3) Vertical recessed micro-slot on Rear Collar center (Y=113.4..115.6, Z=77.2..85.0) for glowing '|' indicator!
    for sx in (-1.0, +1.0):
        bm_tick = bmesh.new()
        poly_tick = [(113.4, 77.2), (115.6, 77.2), (115.6, 85.0), (113.4, 85.0)]
        x_a, x_b = (sx * 28.0, sx * 23.0) if sx < 0 else (sx * 23.0, sx * 28.0)
        add_extruded_poly_x(bm_tick, poly_tick, x_a, x_b)
        apply_cutter_bm(hg_rear, bm_tick, f"Cut_RearTick_{int(sx)}")

    bm_rf = bmesh.new(); bm_rf.from_mesh(hg_rear.data)
    uv_l = bm_rf.loops.layers.uv.verify()
    u0b, v0b, u1b, v1b = UV_REGIONS["bore_black"]
    for f in bm_rf.faces:
        c = f.calc_center_median()
        if (82.0 < c.y < 109.0 and c.z > 96.0 and abs(c.x) < 24.8) or \
           (54.0 < c.y < 88.5 and (85.0 < c.z < 98.2 or 60.8 < c.z < 76.0) and abs(c.x) < 25.0) or \
           (113.0 < c.y < 116.0 and 76.8 < c.z < 85.4 and abs(c.x) < 25.2):
            for lp in f.loops:
                lp[uv_l].uv = (0.5 * (u0b + u1b), 0.5 * (v0b + v1b))
    bm_rf.to_mesh(hg_rear.data); bm_rf.free()

    finalize_cnc_obj(hg_rear, bevel_width=0.55, bevel_segs=2, bevel_angle_deg=32.0, edge_split_angle_deg=24.0)

    # --- Segment C: Horizontal Raised Gunmetal Armor Rib + Stainless Hex Bolt & Collar + Micro Screws + Internal Barrel + Flush Bottom 1913 Rail ---
    bm_det = bmesh.new()
    fmap_det = {}

    # 1) Precision CNC glossy-gunmetal mid-flank armor rib across forged-carbon front (crisp 0.95mm bevel!)
    rib_poly = [
        (134.5, 73.0),
        (142.0, 75.8),
        (225.0, 75.8),
        (231.5, 81.2),
        (225.0, 86.4),
        (142.0, 86.4),
        (134.5, 89.2),
        (129.2, 81.2),
    ]
    for sx in (-1.0, +1.0):
        for f, rg in add_extruded_poly_x(bm_det, rib_poly, sx * 24.8, sx * 26.6,
                                         mat_idx=0, region="gunmetal", bevel_out=0.95):
            fmap_det[f] = rg

    # 2) Front-lower machined stainless hex-socket locking bolt + CNC chamfered retaining collar inside pocket (Y=+258, Z=+65.0)
    for sx in (-1.0, +1.0):
        # Stepped dark-gunmetal retaining washer ring
        for f, rg in add_cylinder_x(bm_det, 258.0, 65.0, sx * 21.0, sx * 23.6, 4.4, segs=20, mat_idx=0, region="gunmetal"):
            fmap_det[f] = rg
        # Mirror-chrome CNC bolt head
        for f, rg in add_cylinder_x(bm_det, 258.0, 65.0, sx * 22.8, sx * 24.75, 3.6, segs=18, mat_idx=0, region="bright_bolt"):
            fmap_det[f] = rg
        # Deep dark recessed Allen hex socket
        for f, rg in add_cylinder_x(bm_det, 258.0, 65.0, sx * 24.3, sx * 24.95, 1.85, segs=6, mat_idx=0, region="bore_black"):
            fmap_det[f] = rg
        # Flush miniature titanium CNC hex retention screws on rear collar flange (Y=78, Z=59.5) & front carbon lower cheek (Y=279, Z=65.5)
        for fy, fz, fx_out in ((78.0, 59.5, 24.0), (279.0, 65.5, 24.85)):
            for f, rg in add_cylinder_x(bm_det, fy, fz, sx * (fx_out - 2.0), sx * fx_out, 1.45, segs=12, mat_idx=0, region="bright_bolt"):
                fmap_det[f] = rg
            for f, rg in add_cylinder_x(bm_det, fy, fz, sx * (fx_out - 0.25), sx * (fx_out + 0.14), 0.72, segs=6, mat_idx=0, region="bore_black"):
                fmap_det[f] = rg

    # 3) Dark internal fluted barrel sleeve & gas block core (visible cleanly through the dual upper cooling windows!)
    for f, rg in add_cylinder_y(bm_det, 0.0, BORE_Z, 56.0, 304.0, 12.2, segs=24, mat_idx=0, region="dark_steel"):
        fmap_det[f] = rg
    # Upper gas piston rod inside cooling windows (Z=+100.5, R=4.2mm — authentic HK416 short-stroke piston look!)
    for f, rg in add_cylinder_y(bm_det, 0.0, 100.0, 56.0, 272.0, 4.4, segs=16, mat_idx=0, region="dark_steel"):
        fmap_det[f] = rg
    # Machined gas block collar visible inside front window (Y=+242..+268)
    for f, rg in add_box_prism(bm_det, -11.5, +11.5, 240.0, 268.0, 74.0, 104.5, mat_idx=0, region="bore_black"):
        fmap_det[f] = rg

    # 4) Low-profile flush underside MIL-STD-1913 compatibility rail (Y=+68..+268, Z=+48.5..+52.5, X=±10.4mm)
    #    Ensures ALL 5 foregrips & flashlight seat rock-solidly while keeping side silhouette razor sleek!
    for f, rg in add_box_prism(bm_det, -8.2, +8.2, 68.0, 268.0, 50.2, 52.8, mat_idx=0, region="dark_steel"):
        fmap_det[f] = rg
    for lug_y in range(72, 266, 10):
        for f, rg in add_box_prism(bm_det, -10.5, +10.5, float(lug_y), float(lug_y) + 5.2, 48.5, 50.6,
                                   mat_idx=0, region="dark_steel"):
            fmap_det[f] = rg

    # 3b) Recessed dark matte structural chassis bulkhead behind Mid-Rear Handguard V-Seam (Y=114..134)
    #     Ensures solid dark mechanical trench backing behind weightless additive pulse FX ribbons!
    hg_bulk_rings = []
    for by in (114.0, 134.0):
        hg_bulk_rings.append([
            Vector((+11.2, by, 107.2)),
            Vector((+20.2, by, 103.5)),
            Vector((+21.8, by,  88.5)),
            Vector((+21.8, by,  72.0)),
            Vector((+19.8, by,  57.5)),
            Vector((+11.2, by,  53.8)),
            Vector((-11.2, by,  53.8)),
            Vector((-19.8, by,  57.5)),
            Vector((-21.8, by,  72.0)),
            Vector((-21.8, by,  88.5)),
            Vector((-20.2, by, 103.5)),
            Vector((-11.2, by, 107.2)),
        ])
    _, f_hbulk = add_lofted_prism(bm_det, hg_bulk_rings, cap_start=True, cap_end=True, mat_idx=0, region="bore_black")
    for f, rg in f_hbulk:
        fmap_det[f] = rg

    # Clean monolithic rear collar — no floating micro-decal quads!

    hg_details = make_mesh_obj("SH_Handguard_Details", bm_det, mats, fmap_det,
                               bevel_width=0.35, bevel_segs=2, bevel_angle_deg=36.0, edge_split_angle_deg=26.0)

    # --- Segment D: V7 Weightless Additive Volumetric Orange Pulse Light-Band VFX (ZERO solid glow models!) ---
    bm_hg_g = bmesh.new()
    fmap_hg_g = {}
    for sx in (-1.0, +1.0):
        # 1) Rear Cooling Window DEEP INTERNAL VOLUMETRIC PULSE AURA (X=±16.8mm, 8.7mm inside shell!)
        for f, rg in add_pulse_fx_ribbon(
            bm_hg_g,
            Vector((sx * 16.8, 181.5, 98.8)),
            Vector((sx * 16.8, 211.5, 98.8)),
            Vector((sx * 0.65, 0.0, 0.76)),
            half_w=2.40, depth=2.2, taper0=0.38, taper1=0.38, recess=0.35, halo_scale=1.90
        ):
            fmap_hg_g[f] = rg

        # 2) Mid-Rear Diagonal V-Chevron Seam Pulse FX Ribbon
        for f, rg in add_pulse_fx_ribbon(
            bm_hg_g,
            Vector((sx * 24.4, 130.8, 89.2)),
            Vector((sx * 22.3, 117.2, 106.8)),
            Vector((sx * 0.92, 0.25, 0.28)),
            half_w=1.40, depth=2.4, taper0=0.25, taper1=0.35, recess=0.78
        ):
            fmap_hg_g[f] = rg
        # Top 45-deg bevel continuation (outer-forward -> inner-rear)
        for f, rg in add_pulse_fx_ribbon(
            bm_hg_g,
            Vector((sx * 22.2, 130.0, 107.6)),
            Vector((sx * 12.2, 116.2, 110.8)),
            Vector((sx * 0.40, 0.22, 0.88)),
            half_w=1.40, depth=2.2, taper0=0.35, taper1=0.22, recess=0.78
        ):
            fmap_hg_g[f] = rg
        # Side lower diagonal
        for f, rg in add_pulse_fx_ribbon(
            bm_hg_g,
            Vector((sx * 24.4, 130.8, 72.4)),
            Vector((sx * 22.3, 117.2, 56.2)),
            Vector((sx * 0.92, 0.25, -0.28)),
            half_w=1.40, depth=2.4, taper0=0.25, taper1=0.22, recess=0.78
        ):
            fmap_hg_g[f] = rg
        # Crisp vertical orange pulse indicator spark '|' inside Boolean vertical slot at Y=114.5!
        for f, rg in add_pulse_fx_ribbon(
            bm_hg_g,
            Vector((sx * 24.5, 114.5, 77.8)),
            Vector((sx * 24.5, 114.5, 84.4)),
            Vector((sx * 1.0, 0.0, 0.0)),
            half_w=0.92, depth=1.4, taper0=0.28, taper1=0.28, recess=0.58
        ):
            fmap_hg_g[f] = rg

        # 3) Rear Forward-Pointing V-Chevron Pocket Pulse FX Ribbon (collinear with Upper Receiver!)
        for f, rg in add_pulse_fx_ribbon(
            bm_hg_g,
            Vector((sx * 22.7, 84.5, 88.4)),
            Vector((sx * 21.8, 56.5, 94.6)),
            Vector((sx * 0.88, 0.12, 0.45)),
            half_w=1.45, depth=2.2, taper0=0.22, taper1=0.58, recess=0.78
        ):
            fmap_hg_g[f] = rg
        for f, rg in add_pulse_fx_ribbon(
            bm_hg_g,
            Vector((sx * 22.7, 84.5, 72.8)),
            Vector((sx * 21.6, 56.5, 65.4)),
            Vector((sx * 0.90, 0.12, -0.42)),
            half_w=1.45, depth=2.2, taper0=0.22, taper1=0.38, recess=0.78
        ):
            fmap_hg_g[f] = rg

    hg_glow = make_pulse_fx_obj("SH_Handguard_PulseFX", bm_hg_g, mats, fmap_hg_g)
    return [hg_front, hg_rear, hg_details, hg_glow]


# ---------------------------------------------------------------------------
# MODULE 3: Diamond-Faceted Stealth Upper Receiver (Y = -138..+58 mm)
# ---------------------------------------------------------------------------
def build_upper_receiver(mats):
    bm = bmesh.new()
    fmap = {}

    # === LEFT UPPER RECEIVER DIAMOND FACET WALL (Exact stealth triangulation matching side_receiver_magwell.png!) ===
    # 4 longitudinal vertex rows from top rail deck (Z=+111.5) down to lower receiver parting line (Z=+63..+65):
    # Row T (top edge under Back_Rail_low): X ~ -13.5..-16.0
    # Row U (upper-mid stealth ridge / diagonal seam): X ~ -20.0..-23.5
    # Row M (central hero diamond pyramidal peaks!): X ~ -22.0..-25.2
    # Row L (lower receiver parting line seam): X ~ -17.4..-19.8
    # Plus closed inner back wall at X = -12.5 so the shell is 100% solid & watertight!

    T = [
        Vector((-15.0,  +57.5, 110.2)),  # T0: crisp 2mm shadow ledge below Back_Rail_low!
        Vector((-13.6,  +24.0, 110.2)),  # T1
        Vector((-13.4,  -16.0, 110.2)),  # T2
        Vector((-13.4,  -56.0, 110.2)),  # T3: front of rear carbon transition
        Vector((-13.8,  -98.0, 110.2)),  # T4: under HK rear sight
        Vector((-14.5, -135.0, 107.0)),  # T5: tapered rear receiver shoulder
    ]
    U = [
        Vector((-22.4,  +57.5,  94.8)),  # U0: meets handguard upper V-glow
        Vector((-18.4,  +20.0,  97.8)),  # U1: deep recessed stealth valley!
        Vector((-23.2,  -18.0,  94.2)),  # U2: outward crest catching overhead light!
        Vector((-18.8,  -56.0,  97.8)),  # U3: deep recessed stealth valley ahead of rear sight!
        Vector((-22.6,  -90.0,  93.2)),  # U4: rear stealth shoulder (forged carbon zone!)
        Vector((-16.2, -135.5,  89.5)),  # U5: tapers cleanly into buffer tower
    ]
    M = [
        Vector((-24.2,  +57.5,  80.5)),  # M0: meets handguard central gunmetal tongue
        Vector((-26.2,  +14.0,  79.8)),  # M1: HERO front diamond pyramidal apex (high relief!)
        Vector((-21.4,  -30.0,  78.5)),  # M2: sculpted dip right above WPN_BoltCatch!
        Vector((-25.8,  -72.0,  81.2)),  # M3: HERO rear diamond pyramidal apex!
        Vector((-21.6, -108.0,  76.5)),  # M4: rear carbon taper
        Vector((-16.5, -136.5,  73.5)),  # M5: merges cleanly with rear receiver wall
    ]
    L = [
        Vector((-19.4,  +57.5,  64.5)),  # L0: meets handguard lower V-glow
        Vector((-17.6,  +20.0,  64.0)),  # L1: steeply beveled down -> deep obsidian shadow!
        Vector((-17.2,  -20.0,  64.0)),  # L2: just ahead of bolt catch paddle
        Vector((-17.2,  -42.0,  65.0)),  # L3: just behind bolt catch paddle
        Vector((-17.6,  -82.0,  64.5)),  # L4: above selector rear
        Vector((-16.8, -136.5,  64.0)),  # L5: flush rear lower corner
    ]

    vT = [bm.verts.new(p) for p in T]
    vU = [bm.verts.new(p) for p in U]
    vM = [bm.verts.new(p) for p in M]
    vL = [bm.verts.new(p) for p in L]

    # Inner closing spine vertices (at X = -12.0, cleanly tucked inside upper receiver!)
    vTi = [bm.verts.new(Vector((-11.8, p.y, p.z))) for p in T]
    vLi = [bm.verts.new(Vector((-12.5, p.y, p.z))) for p in L]

    def add_tri(a, b, c, reg="gunmetal"):
        f = bm.faces.new((a, b, c))
        f.material_index = 0
        fmap[f] = reg
        return f

    # Triangulate each strip with alternating stealth diamond diagonals!
    # Notice: for left wall (outward normal = -X), looking from -X toward +X:
    # +Y is to the LEFT, +Z is UP. CCW from -X is (front-upper -> back-upper -> back-lower) or check normal!
    # Wait: recalc_face_normals fixes global orientation if closed watertight!
    for i in range(5):
        # Keep the sculptural rear stealth facets mostly sleek dark gunmetal, placing dark forged carbon
        # specifically on the upper-rear shoulder under the rear sight (i==3,4 top) and rear-lower panel (i==4 bot)
        # matching side_receiver_magwell.png!
        reg_tu = "carbon" if i >= 3 else "gunmetal"
        reg_um = "gunmetal" if i <= 3 else "carbon"
        reg_ml = "carbon" if i >= 3 else "gunmetal"

        # Strip T-U
        if i % 2 == 0:
            add_tri(vT[i], vU[i], vU[i+1], reg_tu)
            add_tri(vT[i], vU[i+1], vT[i+1], reg_tu)
        else:
            add_tri(vT[i], vU[i], vT[i+1], reg_tu)
            add_tri(vT[i+1], vU[i], vU[i+1], reg_tu)

        # Strip U-M (hero central diamond band!)
        if i % 2 == 0:
            add_tri(vU[i], vM[i], vM[i+1], reg_um)
            add_tri(vU[i], vM[i+1], vU[i+1], reg_um)
        else:
            add_tri(vU[i], vM[i], vU[i+1], reg_um)
            add_tri(vU[i+1], vM[i], vM[i+1], reg_um)

        # Strip M-L
        if i % 2 == 0:
            add_tri(vM[i], vL[i], vL[i+1], reg_ml)
            add_tri(vM[i], vL[i+1], vM[i+1], reg_ml)
        else:
            add_tri(vM[i], vL[i], vM[i+1], reg_ml)
            add_tri(vM[i+1], vL[i], vL[i+1], reg_ml)

        # Close top shelf, bottom shelf, and inner back wall for watertight solid!
        f_top = bm.faces.new((vTi[i], vT[i], vT[i+1], vTi[i+1])); f_top.material_index = 0; fmap[f_top] = "gunmetal"
        f_bot = bm.faces.new((vL[i], vLi[i], vLi[i+1], vL[i+1])); f_bot.material_index = 0; fmap[f_bot] = "gunmetal"
        f_bak = bm.faces.new((vLi[i], vTi[i], vTi[i+1], vLi[i+1])); f_bak.material_index = 0; fmap[f_bak] = "dark_steel"

    # Close front end cap (i=0) and rear end cap (i=5)
    f_fr = bm.faces.new((vTi[0], vLi[0], vL[0], vM[0], vU[0], vT[0])); f_fr.material_index = 0; fmap[f_fr] = "gunmetal"
    f_rr = bm.faces.new((vT[5], vU[5], vM[5], vL[5], vLi[5], vTi[5])); f_rr.material_index = 0; fmap[f_rr] = "gunmetal"

    # === RIGHT UPPER RECEIVER STEALTH FAIRING (+X side — preserves 100% ejection port, dust cover, brass deflector, forward assist!) ===
    # 1) Front collar fairing ahead of ejection port (Y=+42..+57.5, Z=+64..+111.6)
    R_T = [Vector((+16.2, +57.5, 111.6)), Vector((+14.6, +42.5, 111.6)), Vector((+14.2, -44.0, 111.6)), Vector((+14.6, -104.0, 111.6))]
    R_U = [Vector((+22.8, +57.5,  95.0)), Vector((+19.8, +42.5,  95.5)), Vector((+18.2, -44.0,  96.0)), Vector((+18.5, -104.0,  96.0))]
    # Upper rail skirt running cleanly above the ejection port & brass deflector (Z=+95..+111.6)
    vRT = [bm.verts.new(p) for p in R_T]
    vRU = [bm.verts.new(p) for p in R_U]
    vRTi = [bm.verts.new(Vector((+11.5, p.y, p.z))) for p in R_T]
    vRUi = [bm.verts.new(Vector((+11.5, p.y, p.z))) for p in R_U]
    for i in range(3):
        rg = "carbon" if i == 2 else "gunmetal"
        add_tri(vRT[i], vRT[i+1], vRU[i+1], rg)
        add_tri(vRT[i], vRU[i+1], vRU[i], rg)
        ft = bm.faces.new((vRT[i], vRTi[i], vRTi[i+1], vRT[i+1])); ft.material_index = 0; fmap[ft] = "gunmetal"
        fb = bm.faces.new((vRUi[i], vRU[i], vRU[i+1], vRUi[i+1])); fb.material_index = 0; fmap[fb] = "gunmetal"
        fk = bm.faces.new((vRTi[i], vRUi[i], vRUi[i+1], vRTi[i+1])); fk.material_index = 0; fmap[fk] = "dark_steel"
    bm.faces.new((vRT[0], vRU[0], vRUi[0], vRTi[0])).material_index = 0
    bm.faces.new((vRTi[3], vRUi[3], vRU[3], vRT[3])).material_index = 0

    # Front-right lower transition fairing ahead of dust cover (Y=+42.5..+57.5, Z=+64..+95.5)
    for f, rg in add_extruded_poly_x(
        bm,
        [(43.0, 64.5), (57.5, 64.5), (57.5, 95.5), (43.0, 95.5)],
        +13.5, +22.5, mat_idx=0, region="gunmetal", bevel_out=1.8
    ):
        fmap[f] = rg

    # Create watertight solid FIRST, cut recessed diagonal CNC groove for the upper glowing seam, THEN finalize!
    ur_obj = create_solid_obj("SH_UpperReceiver_Facets", bm, mats, fmap)

    # Boolean-cut crisp 3.7mm wide x 3.4mm deep recessed CNC groove along the upper receiver diagonal!
    bm_gr = bmesh.new()
    g_p0 = Vector((-22.4, +59.0,  94.5))
    g_p1 = Vector((-14.6, -48.0, 110.2))
    gt = (g_p1 - g_p0).normalized()
    gn = Vector((-0.88, 0.0, 0.46)).normalized()
    gw = gt.cross(gn).normalized()
    hw_g = 1.85
    pts_g = [
        g_p0 - gw * hw_g - gn * 3.4, g_p0 + gw * hw_g - gn * 3.4,
        g_p1 + gw * hw_g - gn * 3.4, g_p1 - gw * hw_g - gn * 3.4,
        g_p0 - gw * hw_g + gn * 5.0, g_p0 + gw * hw_g + gn * 5.0,
        g_p1 + gw * hw_g + gn * 5.0, g_p1 - gw * hw_g + gn * 5.0,
    ]
    vs_g = [bm_gr.verts.new(p) for p in pts_g]
    for q in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(2,3,7,6),(0,4,7,3),(1,2,6,5)]:
        bm_gr.faces.new([vs_g[i] for i in q])
    apply_cutter_bm(ur_obj, bm_gr, "Cut_UpperGlowGroove")

    # Darken recessed groove interior faces cleanly
    bm_uf = bmesh.new(); bm_uf.from_mesh(ur_obj.data)
    uv_l = bm_uf.loops.layers.uv.verify()
    u0b, v0b, u1b, v1b = UV_REGIONS["bore_black"]
    for f in bm_uf.faces:
        c = f.calc_center_median()
        if c.x < -14.0 and -49.0 < c.y < 59.0:
            t_param = max(0.0, min(1.0, (59.0 - c.y) / 107.0))
            z_line = 94.5 + t_param * (110.2 - 94.5)
            if abs(c.z - z_line) < 2.2:
                for lp in f.loops:
                    lp[uv_l].uv = (0.5 * (u0b + u1b), 0.5 * (v0b + v1b))
    bm_uf.to_mesh(ur_obj.data); bm_uf.free()

    # Finalize crisp 0.45mm 2-seg glossy CNC diamond facet ridges LAST!
    finalize_cnc_obj(ur_obj, bevel_width=0.45, bevel_segs=2, bevel_angle_deg=14.0, edge_split_angle_deg=14.0)

    # --- Upper Receiver Dual-Segment Weightless Additive Volumetric Pulse FX Ribbon (tucked inside Boolean trench!) ---
    bm_ug = bmesh.new()
    fmap_ug = {}
    # Segment 1 (front-lower pulse streak)
    for f, rg in add_pulse_fx_ribbon(
        bm_ug,
        Vector((-21.6, +56.8,  94.7)),
        Vector((-18.8, +16.0, 100.7)),
        Vector((-0.88, 0.0, 0.46)),
        half_w=1.32, depth=2.0, taper0=0.55, taper1=0.24, recess=1.12
    ):
        fmap_ug[f] = rg
    # Segment 2 (upper-rear pulse streak)
    for f, rg in add_pulse_fx_ribbon(
        bm_ug,
        Vector((-17.8,  +2.5, 102.7)),
        Vector((-14.5, -45.0, 109.7)),
        Vector((-0.85, 0.0, 0.52)),
        half_w=1.32, depth=2.0, taper0=0.24, taper1=0.20, recess=1.12
    ):
        fmap_ug[f] = rg
    # Right front upper streak (recessed flush into right front collar)
    for f, rg in add_pulse_fx_ribbon(
        bm_ug,
        Vector((+21.6, +56.5,  94.8)),
        Vector((+19.2, +41.5,  97.8)),
        Vector((+0.88, 0.0, 0.46)),
        half_w=1.28, depth=1.8, taper0=0.52, taper1=0.24, recess=1.02
    ):
        fmap_ug[f] = rg

    ur_glow = make_pulse_fx_obj("SH_UpperReceiver_PulseFX", bm_ug, mats, fmap_ug)
    return [ur_obj, ur_glow]


# ---------------------------------------------------------------------------
# MODULE 4: Faceted Magwell Stealth Armor & Orange Slash (Y = -30..+58 mm)
# V6.1: Split into disjoint SH_Magwell_FrontCarbon (NO Booleans!),
#       SH_Magwell_RearPlate (clean Boolean-only solid), SH_Magwell_Fasteners,
#       and SH_Magwell_Glow so Blender EXACT Boolean never drops front shells!
# ---------------------------------------------------------------------------
def build_magwell_armor(mats):
    # --- 4A) Front Forged-Carbon Magwell Cheek + Continuous Flared Rim + Front Nose (NO Booleans!) ---
    bm_front = bmesh.new()
    fmap_front = {}

    for sx in (-1.0, +1.0):
        # 1) Main beveled Forged-Carbon magwell front cheek panel (covers 100% of bare HK 416 markings!)
        #    Sits +0.5mm proud over rear gunmetal plate (X=±20.5 vs ±20.0) for crisp stepped CNC seam!
        poly_carb = [
            (10.0,  6.5),
            (53.2,  4.5),
            (53.2, 51.5),
            (13.8, 51.5),
            ( 4.0, 29.0),
        ]
        for f, rg in add_extruded_poly_x(bm_front, poly_carb, sx * 16.2, sx * 20.5,
                                         mat_idx=0, region="carbon", bevel_out=1.1):
            fmap_front[f] = rg

        # 2) Flared beveled stealth gunmetal magwell lower collar rim — FLUSH with front wrap at Y=53.2!
        poly_rim = [
            (-24.0, -8.5),
            ( 12.5,  3.5),
            ( 53.2, -3.2),
            ( 53.2,  5.0),
            ( 10.5, 11.5),
            (-16.5, -1.0),
        ]
        for f, rg in add_extruded_poly_x(bm_front, poly_rim, sx * 15.8, sx * 21.6,
                                         mat_idx=0, region="gunmetal", bevel_out=1.4):
            fmap_front[f] = rg

    # 3) Sculpted chamfered stealth front magwell nose (flush behind poly_carb bevel -> sleek front taper)
    rings_front_mag = [
        [
            Vector((+19.4, 52.0,  3.8)), Vector((+19.4, 52.0, 51.5)),
            Vector((-19.4, 52.0, 51.5)), Vector((-19.4, 52.0,  3.8)),
        ],
        [
            Vector((+13.0, 56.2,  4.2)), Vector((+13.2, 55.4, 51.2)),
            Vector((-13.2, 55.4, 51.2)), Vector((-13.0, 56.2,  4.2)),
        ],
    ]
    _, f_fm = add_lofted_prism(bm_front, rings_front_mag, cap_start=True, cap_end=True, mat_idx=0, region="gunmetal")
    for f, rg in f_fm:
        fmap_front[f] = rg

    # 4) Continuous flared front lower magwell collar uniting left & right poly_rim (ZERO split prongs!)
    rings_front_rim = [
        [
            Vector((+20.8, 52.4, -3.2)), Vector((+20.6, 52.4,  5.0)),
            Vector((-20.6, 52.4,  5.0)), Vector((-20.8, 52.4, -3.2)),
        ],
        [
            Vector((+14.2, 56.8, -2.8)), Vector((+13.8, 56.4,  4.6)),
            Vector((-13.8, 56.4,  4.6)), Vector((-14.2, 56.8, -2.8)),
        ],
    ]
    _, f_fr = add_lofted_prism(bm_front, rings_front_rim, cap_start=True, cap_end=True, mat_idx=0, region="gunmetal")
    for f, rg in f_fr:
        fmap_front[f] = rg

    mag_front_obj = make_mesh_obj("SH_Magwell_FrontCarbon", bm_front, mats, fmap_front,
                                  bevel_width=0.45, bevel_segs=2, bevel_angle_deg=32.0, edge_split_angle_deg=22.0)

    # --- 4B) Flush Miniature Titanium CNC Hex Fasteners on Forged-Carbon Cheek ---
    bm_fast = bmesh.new()
    fmap_fast = {}
    for sx in (-1.0, +1.0):
        for my, mz in ((45.5, 45.5), (45.5, 12.0)):
            for f, rg in add_cylinder_x(bm_fast, my, mz, sx * 19.0, sx * 20.75, 1.35, segs=12, mat_idx=0, region="bright_bolt"):
                fmap_fast[f] = rg
            for f, rg in add_cylinder_x(bm_fast, my, mz, sx * 20.5, sx * 20.88, 0.68, segs=6, mat_idx=0, region="bore_black"):
                fmap_fast[f] = rg
    mag_fast_obj = make_mesh_obj("SH_Magwell_Fasteners", bm_fast, mats, fmap_fast,
                                 bevel_width=0.20, bevel_segs=2, bevel_angle_deg=35.0, edge_split_angle_deg=28.0)

    # --- 4C) Monolithic Rear Magwell Stealth Armor Plate (Disjoint L/R Solids + Boolean Diagonal Groove!) ---
    bm_rear = bmesh.new()
    fmap_rear = {}
    for sx in (-1.0, +1.0):
        poly_rear = [
            (-19.5,  3.5),
            ( 10.5, 11.2),
            ( 15.0, 51.5),
            (-16.0, 51.0),
            (-21.5, 36.0),
            (-20.2, 20.0),
        ]
        for f, rg in add_extruded_poly_x(bm_rear, poly_rear, sx * 16.0, sx * 20.0,
                                         mat_idx=0, region="gunmetal", bevel_out=0.85):
            fmap_rear[f] = rg

    mag_rear_obj = create_solid_obj("SH_Magwell_RearPlate", bm_rear, mats, fmap_rear)

    for sx in (-1.0, +1.0):
        bm_ms = bmesh.new()
        mp0 = Vector((sx * 20.0,  -3.5, 23.0))
        mp1 = Vector((sx * 20.0, -19.2,  2.8))
        mt = (mp1 - mp0).normalized()
        mn = Vector((sx * 1.0, 0.0, 0.0))
        mw = mt.cross(mn).normalized()
        hw_m = 1.75
        pts_m = [
            mp0 - mw * hw_m - mn * 3.4, mp0 + mw * hw_m - mn * 3.4,
            mp1 + mw * hw_m - mn * 3.4, mp1 - mw * hw_m - mn * 3.4,
            mp0 - mw * hw_m + mn * 4.5, mp0 + mw * hw_m + mn * 4.5,
            mp1 + mw * hw_m + mn * 4.5, mp1 - mw * hw_m + mn * 4.5,
        ]
        vs_m = [bm_ms.verts.new(p) for p in pts_m]
        for q in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(2,3,7,6),(0,4,7,3),(1,2,6,5)]:
            bm_ms.faces.new([vs_m[i] for i in q])
        apply_cutter_bm(mag_rear_obj, bm_ms, f"Cut_MagSlash_{int(sx)}")

    # Darken recessed magwell slash groove interior cleanly
    bm_mf = bmesh.new(); bm_mf.from_mesh(mag_rear_obj.data)
    uv_l = bm_mf.loops.layers.uv.verify()
    u0b, v0b, u1b, v1b = UV_REGIONS["bore_black"]
    for f in bm_mf.faces:
        c = f.calc_center_median()
        if -20.0 < c.y < -2.5 and 2.0 < c.z < 24.0 and 16.3 < abs(c.x) < 19.4:
            for lp in f.loops:
                lp[uv_l].uv = (0.5 * (u0b + u1b), 0.5 * (v0b + v1b))
    bm_mf.to_mesh(mag_rear_obj.data); bm_mf.free()

    finalize_cnc_obj(mag_rear_obj, bevel_width=0.45, bevel_segs=2, bevel_angle_deg=32.0, edge_split_angle_deg=22.0)

    # --- 4D) Weightless Additive Volumetric Pulse FX Ribbon inside Boolean Magwell Trench ---
    bm_mg = bmesh.new()
    fmap_mg = {}
    for sx in (-1.0, +1.0):
        for f, rg in add_pulse_fx_ribbon(
            bm_mg,
            Vector((sx * 19.1,  -4.8, 21.3)),
            Vector((sx * 19.1, -17.6,  4.8)),
            Vector((sx * 1.0, 0.0, 0.0)),
            half_w=1.35, depth=1.9, taper0=0.24, taper1=0.24, recess=1.20
        ):
            fmap_mg[f] = rg
    mag_glow = make_pulse_fx_obj("SH_Magwell_PulseFX", bm_mg, mats, fmap_mg)
    return [mag_front_obj, mag_fast_obj, mag_rear_obj, mag_glow]


# ---------------------------------------------------------------------------
# 24-Ray Cosine-Weighted BVHTree Hemisphere AO Baking -> BYTE_COLOR "Color"
# ---------------------------------------------------------------------------
def bake_bvh_ao(objects, max_dist_mm=18.0, n_rays=24):
    """Offline 24-ray hemisphere AO across all Silent Hunter hard-surface parts (pure mm space)."""
    # Build combined BVH of all custom CAD meshes for accurate self & cross-part contact occlusion!
    all_verts = []
    all_tris = []
    offset = 0
    for ob in objects:
        me = ob.data
        me.calc_loop_triangles()
        for v in me.vertices:
            all_verts.append(ob.matrix_world @ v.co)
        for lt in me.loop_triangles:
            all_tris.append((lt.vertices[0] + offset, lt.vertices[1] + offset, lt.vertices[2] + offset))
        offset += len(me.vertices)

    bvh = BVHTree.FromPolygons(all_verts, all_tris)

    # Golden-angle Fibonacci hemisphere sample directions in tangent space
    dirs_local = []
    ga = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n_rays):
        z = (i + 0.5) / n_rays  # cosine-like stratified elevation
        r = math.sqrt(max(0.0, 1.0 - z * z))
        theta = ga * i
        dirs_local.append(Vector((math.cos(theta) * r, math.sin(theta) * r, z)))

    ao_min = 1.0
    ao_sum = 0.0
    ao_cnt = 0

    for ob in objects:
        me = ob.data
        if "Color" in me.color_attributes:
            me.color_attributes.remove(me.color_attributes["Color"])
        col_attr = me.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
        # Compute per-vertex AO using vertex normal (fast & smooth within each split hard-edge island!)
        v_ao = [1.0] * len(me.vertices)
        for vi, v in enumerate(me.vertices):
            p = ob.matrix_world @ v.co
            n = v.normal.normalized()
            if n.length < 1e-4:
                continue
            up = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
            t1 = n.cross(up).normalized()
            t2 = n.cross(t1).normalized()
            orig = p + n * 0.15
            occ = 0.0
            for d_loc in dirs_local:
                d_w = (t1 * d_loc.x + t2 * d_loc.y + n * d_loc.z).normalized()
                hit = bvh.ray_cast(orig, d_w, max_dist_mm)
                if hit[0] is not None:
                    dist = hit[3]
                    occ += (1.0 - dist / max_dist_mm) ** 1.3
            ao_val = max(0.28, min(1.0, 1.0 - (occ / n_rays) * 1.15))
            v_ao[vi] = ao_val
            ao_min = min(ao_min, ao_val)
            ao_sum += ao_val
            ao_cnt += 1

        for poly in me.polygons:
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                a = v_ao[vi]
                col_attr.data[li].color = (a, a, a, 1.0)

    return {"ao_min": round(ao_min, 4), "ao_mean": round(ao_sum / max(ao_cnt, 1), 4), "verts": ao_cnt}


# ---------------------------------------------------------------------------
# Integrity Audit (blender-hardsurface-checklist.md)
# ---------------------------------------------------------------------------
def audit_meshes(objects):
    report = {}
    for ob in objects:
        me = ob.data
        tris = sum(len(p.vertices) - 2 for p in me.polygons)
        # Check degenerate zero-area faces
        degen = sum(1 for p in me.polygons if p.area < 1e-5)
        # Check slot distribution
        slot_polys = {}
        for p in me.polygons:
            sn = me.materials[p.material_index].name if p.material_index < len(me.materials) else "NONE"
            slot_polys[sn] = slot_polys.get(sn, 0) + 1
        # Check UV0 validity
        uv0_ok = len(me.uv_layers) > 0 and me.uv_layers[0].name == "UVMap"
        report[ob.name] = {
            "verts": len(me.vertices),
            "tris": tris,
            "degen": degen,
            "uv0_ok": uv0_ok,
            "slot_polys": slot_polys,
        }
    return report


# ---------------------------------------------------------------------------
# Cycles OPTIX Multi-Angle Verification Renders (Orthographic Side/Top + 3/4 + Macros!)
# ---------------------------------------------------------------------------
def render_cycles_verification(rifle_objs, review_dir: Path):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = (dev.type in ("OPTIX", "CUDA"))
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"

    # Neutral studio grey world calibrated for true dark stealth gunmetal & forged carbon contrast!
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Punchy"
    scene.view_settings.exposure = 0.0
    world = bpy.data.worlds.new("SH_StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.215, 0.215, 0.215, 1.0)
        bg.inputs["Strength"].default_value = 0.30

    # Calibrated 3-point softbox studio lighting (proper inverse-square wattages for 0.6–0.9m range!)
    lights = []
    light_specs = [
        ("SH_Key",   Vector((-750, +180, +720)), Vector((0, +80, +60)), 52.0, 0.85, (1.0, 0.98, 0.96)),
        ("SH_Fill",  Vector((+700, +120, +520)), Vector((0, +80, +60)), 26.0, 1.05, (0.92, 0.96, 1.0)),
        ("SH_Rim",   Vector((-220, -650, +480)), Vector((0, +80, +60)), 24.0, 0.65, (1.0, 0.97, 0.94)),
        ("SH_Under", Vector((-500, +180, -520)), Vector((0, +80, +60)), 10.0, 1.10, (0.94, 0.96, 1.0)),
    ]
    for lname, pos_mm, tgt_mm, energy, sz, col in light_specs:
        ldata = bpy.data.lights.new(lname, type="AREA")
        ldata.energy = energy
        ldata.size = sz
        ldata.color = col
        lobj = bpy.data.objects.new(lname, ldata)
        scene.collection.objects.link(lobj)
        pw = T_MM_TO_WORLD @ pos_mm
        tw = T_MM_TO_WORLD @ tgt_mm
        lobj.location = pw
        lobj.rotation_euler = (tw - pw).to_track_quat("-Z", "Y").to_euler()
        lights.append(lobj)

    # Hide bare arms & helpers during pure weapon renders
    hidden_prev = []
    for ob in list(bpy.data.objects):
        if ob.type == "MESH" and ob not in rifle_objs:
            hidden_prev.append((ob, ob.hide_render))
            ob.hide_render = True
        elif ob in rifle_objs:
            hidden_prev.append((ob, ob.hide_render))
            ob.hide_render = False

    cam_data = bpy.data.cameras.new("SH_Cam")
    cam_obj = bpy.data.objects.new("SH_Cam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    def point_cam(pos_mm, tgt_mm, up_mm, ortho=True, ortho_scale_m=1.0, lens=55.0, res=(1280, 720)):
        scene.render.resolution_x, scene.render.resolution_y = res
        cam_data.type = "ORTHO" if ortho else "PERSP"
        cam_data.ortho_scale = ortho_scale_m
        cam_data.lens = lens
        cam_data.clip_start = 0.01
        cam_data.clip_end = 50.0
        pw = T_MM_TO_WORLD @ pos_mm
        tw = T_MM_TO_WORLD @ tgt_mm
        upw = (T_MM_TO_WORLD.to_3x3() @ up_mm).normalized()
        z_ax = (pw - tw).normalized()
        x_ax = upw.cross(z_ax).normalized()
        y_ax = z_ax.cross(x_ax).normalized()
        rot = Matrix((
            (x_ax.x, y_ax.x, z_ax.x, pw.x),
            (x_ax.y, y_ax.y, z_ax.y, pw.y),
            (x_ax.z, y_ax.z, z_ax.z, pw.z),
            (0, 0, 0, 1),
        ))
        cam_obj.matrix_world = rot

    shots = [
        # 1) Exact Orthographic Left Side View (matches Image 2!)
        ("01_ortho_left.png",  Vector((-1200, +70, +25)), Vector((0, +70, +25)), Vector((0, 0, 1)), True, 0.96, 55, (1280, 720)),
        # 2) Exact Orthographic Top View (matches Image 1! Right side +X is UP in image, Muzzle +Y is LEFT!)
        ("02_ortho_top.png",   Vector((0, +70, +1200)),   Vector((0, +70, +75)), Vector((1, 0, 0)), True, 0.96, 55, (1280, 560)),
        # 3) Exact Orthographic Right Side View (verify ejection port / brass deflector / forward assist clearance!)
        ("03_ortho_right.png", Vector((+1200, +70, +25)), Vector((0, +70, +25)), Vector((0, 0, 1)), True, 0.96, 55, (1280, 720)),
        # 4) Hero 3/4 Front-Left Perspective
        ("04_hero_3q_fl.png",  Vector((-480, +580, +220)), Vector((0, +120, +60)), Vector((0, 0, 1)), False, 1.0, 58, (1280, 720)),
        # 5) Hero 3/4 Rear-Left Perspective (1P inspection angle — shows diamond receiver facets!)
        ("05_hero_3q_rl.png",  Vector((-360, -240, +185)), Vector((0, +120, +75)), Vector((0, 0, 1)), False, 1.0, 52, (1280, 720)),
        # 6) 4x Macro Left Muzzle & Handguard
        ("06_macro_muzzle_hg.png", Vector((-650, +300, +82)), Vector((0, +300, +82)), Vector((0, 0, 1)), True, 0.48, 55, (1280, 540)),
        # 7) 4x Macro Left Diamond Receiver & Magwell
        ("07_macro_receiver.png",  Vector((-650,  -15, +55)), Vector((0,  -15, +55)), Vector((0, 0, 1)), True, 0.34, 55, (1280, 720)),
    ]

    # Preview-only stealth matte charcoal tint on preserved FDE HK416 stock/grip/mag/lower
    # (mirrors the published dark stealth UE5.8 materials for accurate side-by-side comparison!)
    saved_links = []
    for mat in bpy.data.materials:
        if mat.name.startswith("M_HK416_") and "SilentHunter" not in mat.name and "Manny" not in mat.name and mat.use_nodes:
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf and bsdf.inputs["Base Color"].is_linked:
                orig_sock = bsdf.inputs["Base Color"].links[0].from_socket
                hue = nt.nodes.new("ShaderNodeHueSaturation")
                hue.inputs["Saturation"].default_value = 0.08
                hue.inputs["Value"].default_value = 0.16 if ("Stock" in mat.name or "RearGrip" in mat.name or "Mag" in mat.name) else 0.34
                nt.links.new(orig_sock, hue.inputs["Color"])
                nt.links.new(hue.outputs["Color"], bsdf.inputs["Base Color"])
                saved_links.append((nt, hue, orig_sock, bsdf.inputs["Base Color"]))

    rendered = []
    for fname, p, t, u, is_o, oscl, lens, res in shots:
        point_cam(p, t, u, ortho=is_o, ortho_scale_m=oscl, lens=lens, res=res)
        fp = review_dir / fname
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        rendered.append(str(fp))
        print("RENDERED:", fp, flush=True)

    # Restore preview-only tint nodes & scene
    for nt, hue, orig_sock, dst_in in saved_links:
        nt.links.new(orig_sock, dst_in)
        nt.nodes.remove(hue)
    for ob, prev in hidden_prev:
        ob.hide_render = prev
    bpy.data.objects.remove(cam_obj, do_unlink=True)
    for lobj in lights:
        bpy.data.objects.remove(lobj, do_unlink=True)
    return rendered


# ---------------------------------------------------------------------------
# MAIN BUILD PIPELINE
# ---------------------------------------------------------------------------
def main():
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.open_mainfile(filepath=str(HK_SLAP / "HK416_ModularSights_Editable.blend"))

    rig = bpy.data.objects["SK_M4_Infima"]
    rig.data.pose_position = "REST"
    rig.animation_data_clear()
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)

    # 1) Remove old HK416 front quad-rail, side rails, gas block, exposed barrel & flash hider
    remove_names = {
        "center_Arm_low", "Side_L_Rail_low", "Side_R_Rail_low",
        "Front_down_Rail_low", "Knife_holder_low", "Bolt_low", "Muzzle_low",
    }
    kept_hk_objs = []
    arm_objs = []
    mat_upper = None

    for ob in list(bpy.context.scene.objects):
        if ob.type != "MESH":
            continue
        if ob.get("inspect_skin_source"):
            arm_objs.append(ob)
            continue
        src_name = ob.get("HK416_SourceObject")
        if not src_name:
            continue
        if src_name in remove_names:
            bpy.data.objects.remove(ob, do_unlink=True)
            continue
        if src_name == "Back_Rail_low" and ob.data.materials:
            mat_upper = ob.data.materials[0]
        kept_hk_objs.append(ob)

    # 2) Unify Front_up_Rail_low material -> M_HK416_Upper_body, and trim its front tip past Y=+284mm
    #    so it clears the sloped front stealth nose cleanly without poking out!
    for ob in kept_hk_objs:
        src_name = ob.get("HK416_SourceObject")
        if src_name == "Front_up_Rail_low":
            if mat_upper:
                ob.data.materials.clear()
                ob.data.materials.append(mat_upper)
                for p in ob.data.polygons:
                    p.material_index = 0
            # Trim vertices protruding past Y = +284.5mm on Front_up_Rail_low
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            cut_pt = T_MM_TO_WORLD @ Vector((0.0, 284.0, 115.0))
            cut_no = (T_MM_TO_WORLD.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
            bmesh.ops.bisect_plane(
                bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
                plane_co=cut_pt, plane_no=cut_no, clear_outer=True, use_snap_center=False
            )
            bm.to_mesh(ob.data); bm.free()

        elif src_name == "upper_body_low":
            # Gently inset left curved wall (X < -13.2mm inside covered stealth facet zone) so old curved
            # upper receiver NEVER pokes through or Z-fights our razor-sharp diamond facets!
            # Right side (+X: ejection port, brass deflector) remains 100% untouched!
            for v in ob.data.vertices:
                p_mm = T_WORLD_TO_MM @ (ob.matrix_world @ v.co)
                if p_mm.x < -13.2 and -134.0 < p_mm.y < 60.0 and 65.0 < p_mm.z < 110.5:
                    p_mm.x = -13.2
                    v.co = ob.matrix_world.inverted() @ (T_MM_TO_WORLD @ p_mm)
            ob.data.update()

    # 3) Build the 2 Silent Hunter Materials & all 4 Hero CAD Hard-Surface Modules (in mm space!)
    mat_armor, mat_emissive = build_silent_hunter_materials()
    sh_mats = [mat_armor, mat_emissive]

    custom_objs = []
    custom_objs.extend(build_suppressor(sh_mats))
    custom_objs.extend(build_handguard(sh_mats))
    custom_objs.extend(build_upper_receiver(sh_mats))
    custom_objs.extend(build_magwell_armor(sh_mats))

    # 4) Bake 24-ray BVHTree hemisphere AO ONLY on opaque armor CAD parts (in exact mm space!)
    #    Exclude weightless *_PulseFX ribbons so they never cast fake AO shadows & keep their encoded
    #    (R=global Y_norm pulse phase, G=layer weight) vertex colors intact!
    armor_objs = [ob for ob in custom_objs if not ob.name.endswith("_PulseFX")]
    ao_stats = bake_bvh_ao(armor_objs, max_dist_mm=18.0, n_rays=24)
    print("AO_BAKED:", json.dumps(ao_stats), flush=True)

    # 5) Run integrity audit before transforming into HK416 armature world space
    audit = audit_meshes(custom_objs)
    total_custom_tris = sum(v["tris"] for v in audit.values())
    print(f"CUSTOM_CAD_AUDIT: total_tris={total_custom_tris}", json.dumps(audit, indent=2), flush=True)

    # 6) Transform all custom CAD meshes from Orthogonal Rifle MM -> SK_HK416_Manny World Space
    #    and skin 100% to WPN_root on SK_M4_Infima!
    for ob in custom_objs:
        ob.data.transform(T_MM_TO_WORLD)
        ob.data.update()
        ob.matrix_world = Matrix.Identity(4)
        ob.parent = rig
        ob.matrix_parent_inverse = Matrix.Identity(4)
        ob.matrix_basis = Matrix.Identity(4)
        ob.vertex_groups.clear()
        vg = ob.vertex_groups.new(name="WPN_root")
        vg.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
        mod = ob.modifiers.new("HK416_MechanicalSkin", "ARMATURE")
        mod.object = rig
        ob["HK416_SilentHunterPart"] = True

    # 7) Save editable Blender master file (V7 Weightless Additive Orange Pulse Light-Band VFX)
    blend_out = BLEND_DIR / "HK416_SilentHunter_V7_Editable.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print("SAVED_BLEND:", blend_out, flush=True)

    # 8) Render Cycles OPTIX Multi-Angle Verification Shots!
    rifle_render_objs = kept_hk_objs + custom_objs
    rendered = render_cycles_verification(rifle_render_objs, REV_DIR)

    # 9) Export UE 5.8 FBX (Armature + BareArms + Preserved HK416 Parts + Silent Hunter CAD Parts)
    export_objs = [rig] + arm_objs + kept_hk_objs + custom_objs
    bpy.ops.object.select_all(action="DESELECT")
    for ob in export_objs:
        ob.hide_set(False)
        ob.select_set(True)
    bpy.context.view_layer.objects.active = rig
    fbx_out = EXP_DIR / "SK_HK416_SilentHunter_Manny.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        axis_forward="-Y",
        axis_up="Z",
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type="FACE",
        use_tspace=False,
    )
    print("EXPORTED_FBX:", fbx_out, flush=True)

    receipt = {
        "blend": str(blend_out),
        "fbx": str(fbx_out),
        "ao_stats": ao_stats,
        "custom_total_tris": total_custom_tris,
        "audit": audit,
        "rendered_views": rendered,
        "muzzle_tip_ortho_mm": [0.0, 520.0, BORE_Z],
        "muzzle_delta_from_factory_socket_mm": round(520.0 - 374.74, 2),
    }
    (PROD / "blender_build_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("SILENT_HUNTER_BLENDER_V1_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
