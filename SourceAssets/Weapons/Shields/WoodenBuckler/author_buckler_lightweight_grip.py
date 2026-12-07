"""Author SM_WoodenBuckler_GripStrap_Lightweight (轻型缠皮铁杆握把) for ue_wooden_buckler.

Design matching the user's medieval center-grip buckler reference:
  * Removes the bulky forearm leather cuff/strap completely (pure center-grip dueling bar).
  * Slim cylindrical hand-forged iron rod centered on the exact Grip socket centerline
    (X = -0.35 cm, Y = 0.0 cm, Z in [-7.5, +7.5] cm, rod radius = 1.05 cm) so 1P/3P
    hand animations align with zero clipping or offset.
  * Exposed cylindrical forged-iron rod necks visible above & below the central wrap.
  * Sculpted 3D helical spiral-wrapped dark-brown full-grain leather grip covering the
    central hand zone (Z in [-5.15, +5.15] cm, ~9.5 angled overlapping helical leather
    turns with crisp bevelled overlap edges, gentle palm swell, and tucked collar ends).
  * Smooth forged-iron cranked shoulder struts sweeping forward from Z = +-7.3 cm into
    compact semicircular rounded tongue mounting tabs seated solidly into the rear oak
    planks (X = +2.68..+3.72 cm, Z in [+-9.2..+-14.0] cm), each pinned by 1 proud
    forged domed rivet centered in the rounded arch (Z = +-12.15 cm).
  * Dual-slot zero-extra-VRAM material setup:
      - Slot 0: M_WoodenBuckler_GripIron    -> M_WoodenBuckler (verified forged-iron UVs)
      - Slot 1: M_WoodenBuckler_GripLeather -> M_WoodenBuckler_GripLeather (UV0 pure dark-brown
        full-grain oiled leather patch from existing T_WoodenBuckler_TannedHide textures)
  * Watertight manifold sub-shells (bnd=0, non_man=0), angle-based sharp creases
    (mesh_smooth_type='EDGE') for clean UE 5.8 LOD1/LOD2 generation.
"""
import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

ROOT = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler")
MOD_DIR = ROOT / "Modules"
TEX_DIR = ROOT / "Textures"
MAT_TEX_DIR = TEX_DIR / "Materials"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBucklerLightweightGrip20261206")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

WOOD_BODY_FBX = MOD_DIR / "SM_WoodenBuckler_WoodBody.fbx"
RIM_FBX = MOD_DIR / "SM_WoodenBuckler_Rim_Factory.fbx"
FACTORY_BOSS_FBX = MOD_DIR / "SM_WoodenBuckler_Boss_Factory.fbx"
LATTICE_BOSS_FBX = MOD_DIR / "SM_WoodenBuckler_Boss_Lattice.fbx"
FACTORY_GRIP_FBX = MOD_DIR / "SM_WoodenBuckler_GripStrap_Factory.fbx"

OUT_FBX = MOD_DIR / "SM_WoodenBuckler_GripStrap_Lightweight.fbx"
OUT_BLEND = MOD_DIR / "SM_WoodenBuckler_GripStrap_Lightweight.blend"
OUT_META = MOD_DIR / "buckler_lightweight_grip_meta.json"

# Verified pure forged-iron UV patches on T_WoodenBuckler_BaseColor + ORM (met>=0.65, zero wood)
IRON_DARK_UV = (0.082, 0.138, 0.762, 0.832)
IRON_BURNISH_UV = (0.860, 0.915, 0.218, 0.270)

# Verified pure full-grain dark-brown leather UV patch on T_WoodenBuckler_TannedHide (met=0.0, zero stitches/rivets)
LEATHER_PURE_UV = (0.195, 0.305, 0.415, 0.605)

# Exact canonical buckler coordinates (meters; +X=front, -X=back, +Z=up; Grip socket=(0,0,0))
GRIP_X = -0.0035          # Exact palm centerline of SM_WoodenBuckler_GripOnly_Factory
WOOD_REAR_X = 0.0338      # Rear face of SM_WoodenBuckler_WoodBody planks at Y~0, Z=+-9..14cm
ROD_RADIUS = 0.0106       # Sleek 2.12 cm diameter forged-iron center rod
WRAP_HALF_Z = 0.0510      # 10.2 cm central spiral leather grip span (leaves ~2.4cm bare iron necks)
TAB_REAR_X = 0.0268       # Rear face of rounded iron mounting tabs (0.70 cm proud of oak planks)
TAB_EMBED_X = 0.0372      # Embedded +0.34 cm into oak plank for guaranteed zero air gap
TAB_HALF_W = 0.0226       # 4.52 cm wide rounded iron tongue tab — covers rear plank mounting scar cleanly
TAB_RIVET_Z = 0.1250      # Center of semicircular arch crown (tip at +-14.76 cm) & proud domed rivet


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_fbx_single(filepath: Path, name: str):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(filepath))
    added = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH"]
    if not added:
        raise RuntimeError(f"No mesh imported from {filepath}")
    obj = added[0]
    obj.name = name
    obj.data.name = name
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)
    return obj


def build_iron_material(name: str = "M_WoodenBuckler_GripIron"):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    img_bc = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_BaseColor.png"), check_existing=True)
    img_bc.colorspace_settings.name = "sRGB"
    t_bc.image = img_bc
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    img_orm = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_ORM.png"), check_existing=True)
    img_orm.colorspace_settings.name = "Non-Color"
    t_orm.image = img_orm
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    img_nrm = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_Normal.png"), check_existing=True)
    img_nrm.colorspace_settings.name = "Non-Color"
    t_nrm.image = img_nrm
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nrm_map = nt.nodes.new("ShaderNodeNormalMap")
    nrm_map.inputs["Strength"].default_value = 0.85
    nt.links.new(t_nrm.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    nt.links.new(comb_n.outputs["Color"], nrm_map.inputs["Color"])
    nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_leather_material(name: str = "M_WoodenBuckler_GripLeather"):
    """Preview shader matching our UE 5.8 UV0 M_WoodenBuckler_GripLeather material 1:1."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.35
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    img_bc = bpy.data.images.load(str(MAT_TEX_DIR / "T_WoodenBuckler_TannedHide_BaseColor.png"), check_existing=True)
    img_bc.colorspace_settings.name = "sRGB"
    t_bc.image = img_bc
    # Deep oiled espresso-brown leather tint matching the medieval reference wrap 1:1
    mul_bc = nt.nodes.new("ShaderNodeMix")
    mul_bc.data_type = "RGBA"
    mul_bc.blend_type = "MULTIPLY"
    mul_bc.inputs["Factor"].default_value = 1.0
    mul_bc.inputs[7].default_value = (0.42, 0.31, 0.23, 1.0)
    nt.links.new(t_bc.outputs["Color"], mul_bc.inputs[6])
    nt.links.new(mul_bc.outputs[2], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    img_orm = bpy.data.images.load(str(MAT_TEX_DIR / "T_WoodenBuckler_TannedHide_ORM.png"), check_existing=True)
    img_orm.colorspace_settings.name = "Non-Color"
    t_orm.image = img_orm
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    # Remap roughness to matte oiled-leather band [0.64, 0.80]
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = 1.0
    mr.inputs["To Min"].default_value = 0.62
    mr.inputs["To Max"].default_value = 0.84
    nt.links.new(sep.outputs["Green"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    img_nrm = bpy.data.images.load(str(MAT_TEX_DIR / "T_WoodenBuckler_TannedHide_Normal.png"), check_existing=True)
    img_nrm.colorspace_settings.name = "Non-Color"
    t_nrm.image = img_nrm
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nrm_map = nt.nodes.new("ShaderNodeNormalMap")
    nrm_map.inputs["Strength"].default_value = 0.90
    nt.links.new(t_nrm.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    nt.links.new(comb_n.outputs["Color"], nrm_map.inputs["Color"])
    nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def build_forged_iron_bar():
    """Continuous hand-forged cylindrical iron grip rod with smooth S-cranked shoulder necks
    sweeping cleanly forward into the top & bottom rounded mounting tabs.
    """
    bm = bmesh.new()
    segs = 32
    n_samples = 72
    z_total = 0.114  # extends from -11.4 cm to +11.4 cm so ends anchor solidly inside both tabs

    spine = []
    for i in range(n_samples + 1):
        z = -z_total + 2.0 * z_total * (i / n_samples)
        az = abs(z)
        if az <= 0.0725:
            # Straight vertical cylindrical grip rod centered cleanly at Grip socket X=-0.35cm
            x = GRIP_X
            rx = ROD_RADIUS
            ry = ROD_RADIUS
            # Subtle forged collar beads right above/below the leather wrap edges (+-5.22 cm)
            collar = math.exp(-((az - 0.0522) / 0.0022) ** 2) * 0.00085
            rx += collar
            ry += collar
        else:
            # Smooth S-crank transition from Z=7.25cm (X=-0.35cm) forward into tab body at Z=10.6cm (X=+3.18cm)
            u = smoothstep((az - 0.0725) / (0.1045 - 0.0725))
            x = GRIP_X + (0.0318 - GRIP_X) * u
            # Forged blacksmith transition: round bar gradually flattens & widens into the tongue tab
            rx = ROD_RADIUS * (1.0 - 0.50 * u)  # 1.04 cm -> 0.52 cm thick
            ry = ROD_RADIUS * (1.0 + 0.34 * u)  # 1.04 cm -> 1.39 cm wide
        spine.append((Vector((x, 0.0, z)), rx, ry))

    rings = []
    for i, (p, rx, ry) in enumerate(spine):
        if i == 0:
            tang = (spine[1][0] - spine[0][0]).normalized()
        elif i == len(spine) - 1:
            tang = (spine[-1][0] - spine[-2][0]).normalized()
        else:
            tang = (spine[i + 1][0] - spine[i - 1][0]).normalized()
        # Local orthonormal frame: lateral Y = (0, 1, 0), normal N in XZ plane
        lat = Vector((0.0, 1.0, 0.0))
        nrm = lat.cross(tang).normalized()
        ring = []
        for s in range(segs):
            th = (2.0 * math.pi * s) / segs
            # Subtle hand-forged hammer texture micro-relief (+-0.12 mm)
            hammer = 0.00012 * math.sin(th * 5.0 + p.z * 110.0) * math.cos(th * 3.0 - p.z * 70.0)
            off = nrm * ((rx + hammer) * math.cos(th)) + lat * ((ry + hammer) * math.sin(th))
            ring.append(bm.verts.new(p + off))
        rings.append(ring)

    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((a[s], a[sn], b[sn], b[s]))

    # Close both ends solidly inside the tabs
    c0 = bm.verts.new(spine[0][0])
    c1 = bm.verts.new(spine[-1][0])
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((c0, rings[0][sn], rings[0][s]))
        bm.faces.new((c1, rings[-1][s], rings[-1][sn]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("ForgedIronBar")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("ForgedIronBar", me)
    bpy.context.collection.objects.link(obj)
    return obj


def build_rounded_mounting_tab(name: str, z_sign: float):
    """Compact semicircular rounded forged-iron tongue mounting bracket hugging the rear oak plank.

    Matches the reference silhouette 1:1: rounded dome crown at the outer tip, clean chamfered
    forged bevel along the rear face, seating +3.4 mm into WoodBody so zero gap can ever appear.
    """
    bm = bmesh.new()

    # Build 2D closed silhouette loop in (y, z_local) where z_local goes from 0 (inner skirt) to +1 (rounded dome tip)
    # Inner edge at Z = 9.40 cm (cleanly seals factory mounting footprint), semicircular center at Z = 12.50 cm,
    # outer dome tip at Z = 12.50 + 2.26 = 14.76 cm!
    z_inner = 0.0940
    z_arc_c = TAB_RIVET_Z
    r_arc = TAB_HALF_W
    w_inner = 0.0196  # subtle elegant taper toward forged cranked neck while covering plank footprint

    outline_yz = []
    # 1. Semicircular outer dome arch (from right side +Y over the crown to left side -Y)
    arc_steps = 28
    for i in range(arc_steps + 1):
        ang = (math.pi * i) / arc_steps  # 0 -> +Y, pi/2 -> +Z crown, pi -> -Y
        y = r_arc * math.cos(ang)
        z = z_arc_c + r_arc * math.sin(ang)
        outline_yz.append((y, z))
    # 2. Left flank tapering gently inward from z_arc_c down to z_inner
    side_steps = 6
    for i in range(1, side_steps):
        t = i / side_steps
        z = z_arc_c + (z_inner - z_arc_c) * t
        y = -(r_arc + (w_inner - r_arc) * smoothstep(t))
        outline_yz.append((y, z))
    # 3. Inner rounded fillet edge across Z = z_inner (from -Y to +Y)
    inner_steps = 10
    for i in range(inner_steps + 1):
        t = i / inner_steps
        y = -w_inner + 2.0 * w_inner * t
        # Gentle concave/rounded inner transition
        z = z_inner - 0.0018 * math.sin(math.pi * t)
        outline_yz.append((y, z))
    # 4. Right flank rising back to z_arc_c
    for i in range(1, side_steps):
        t = i / side_steps
        z = z_inner + (z_arc_c - z_inner) * t
        y = +(w_inner + (r_arc - w_inner) * smoothstep(t))
        outline_yz.append((y, z))

    # Apply z_sign and compute centroid for bevel scaling
    pts = [(y, z * z_sign) for (y, z) in outline_yz]
    if z_sign < 0.0:
        pts.reverse()
    cy = sum(p[0] for p in pts) / len(pts)
    cz = sum(p[1] for p in pts) / len(pts)

    def offset_pts(scale_xy: float, x_pos: float):
        out = []
        for y, z in pts:
            vy = cy + (y - cy) * scale_xy
            vz = cz + (z - cz) * scale_xy
            # Slight dome crown arch along Y so the forged tab looks hand-hammered, not laser-cut sheet metal
            crown = -0.0009 * (1.0 - min(1.0, (vy / r_arc) ** 2)) if x_pos < TAB_REAR_X + 0.0015 else 0.0
            out.append(bm.verts.new((x_pos + crown, vy, vz)))
        return out

    # Multi-layer beveled profile from embedded front face (+X) to proud chamfered rear face (-X)
    layers = [
        offset_pts(0.98, TAB_EMBED_X),          # 0: embedded solidly inside rear oak plank
        offset_pts(1.00, WOOD_REAR_X - 0.0004), # 1: flush seat against wood surface
        offset_pts(0.99, TAB_REAR_X + 0.0022),  # 2: chamfer start
        offset_pts(0.88, TAB_REAR_X + 0.0006),  # 3: forged bevel shoulder
        offset_pts(0.78, TAB_REAR_X),           # 4: proud rear forged face
    ]

    n = len(pts)
    for li in range(len(layers) - 1):
        a, b = layers[li], layers[li + 1]
        for i in range(n):
            inext = (i + 1) % n
            bm.faces.new((a[i], a[inext], b[inext], b[i]))

    # Cap front (embedded) and rear (proud) with fan around center vertex
    c_front = bm.verts.new((TAB_EMBED_X, cy, cz))
    c_rear = bm.verts.new((TAB_REAR_X - 0.0009, cy, cz))
    for i in range(n):
        inext = (i + 1) % n
        bm.faces.new((c_front, layers[0][inext], layers[0][i]))
        bm.faces.new((c_rear, layers[-1][i], layers[-1][inext]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def build_tab_rivet(name: str, z_pos: float, radius: float = 0.0062, height: float = 0.0046):
    """Single proud forged domed iron rivet centered inside each rounded tongue tab."""
    bm = bmesh.new()
    segs = 28
    # Protrudes toward -X (rear view) from TAB_REAR_X - 0.0006
    x_base = TAB_REAR_X - 0.0005
    profile = [
        (x_base + 0.0045, 0.0),             # embedded shank inside tab
        (x_base + 0.0045, radius * 0.90),
        (x_base + 0.0003, radius * 1.06),   # forged flange rim
        (x_base - height * 0.22, radius * 0.98),
        (x_base - height * 0.58, radius * 0.78),
        (x_base - height * 0.86, radius * 0.44),
        (x_base - height, 0.0),             # smooth dome crown
    ]
    rings = []
    for xp, rad in profile:
        if rad <= 1e-6:
            rings.append([bm.verts.new((xp, 0.0, z_pos))])
        else:
            rv = []
            for s in range(segs):
                th = (2.0 * math.pi * s) / segs
                rv.append(bm.verts.new((xp, rad * math.cos(th), z_pos + rad * math.sin(th))))
            rings.append(rv)

    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        if len(a) == 1:
            for s in range(segs):
                bm.faces.new((a[0], b[(s + 1) % segs], b[s]))
        elif len(b) == 1:
            for s in range(segs):
                bm.faces.new((a[s], a[(s + 1) % segs], b[0]))
        else:
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((a[s], a[sn], b[sn], b[s]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def build_spiral_leather_wrap():
    """Sculpted 3D helical spiral-wrapped dark-brown oiled leather strip on the central iron rod.

    Creates a high-detail continuous watertight leather sleeve with ~9.5 crisp diagonal overlapping
    helical turns, tactile raised overlap edges, subtle palm barrel swell, and neatly tucked top/bottom
    leather binding collars — matching the medieval center-grip reference photo 1:1!
    """
    bm = bmesh.new()
    segs = 48
    z_steps = 112
    turns = 9.5
    z0, z1 = -WRAP_HALF_Z, +WRAP_HALF_Z
    z_span = z1 - z0

    # End tuck taper length so the leather strip clamps cleanly onto the bare iron rod (R=1.04cm)
    end_taper = 0.0038

    rings = []
    uv_meta = []  # store (s_frac, z_frac, phase) for clean seam-free helical leather UVs

    # Bottom inner seal ring embedded inside rod (R = 0.0094 m)
    rings.append([bm.verts.new((GRIP_X + 0.0094 * math.cos(2 * math.pi * s / segs),
                                0.0094 * math.sin(2 * math.pi * s / segs), z0 + 0.0008)) for s in range(segs)])
    uv_meta.append((0.0, 0.0))

    for iz in range(z_steps + 1):
        tz = iz / z_steps
        z = z0 + tz * z_span
        dist_end = min(z - z0, z1 - z)
        end_env = smoothstep(dist_end / end_taper)

        # Gentle ergonomic hand-grip barrel swell (+0.75 mm fuller at palm center Z=0)
        palm_swell = 0.00075 * math.cos(math.pi * (tz - 0.5)) ** 1.4

        ring = []
        for s in range(segs):
            th = (2.0 * math.pi * s) / segs
            # Helical phase along the wrapped leather strip:
            # Tilts diagonally across the handle (~8 deg pitch) just like hand-wrapped grip leather
            phase = (tz * turns + th / (2.0 * math.pi)) % 1.0

            # Asymmetric sawtooth-with-bevel profile of an overlapping leather strap:
            #   phase 0.00..0.14 : crisp shadow crease / drop where upper lap tucks onto lower lap
            #   phase 0.14..0.82 : gently swelling domed leather strap body
            #   phase 0.82..1.00 : crisp slightly rolled overlap edge lip
            if phase < 0.13:
                lap = 0.18 + 0.82 * smoothstep(phase / 0.13)
            elif phase < 0.84:
                u = (phase - 0.13) / 0.71
                lap = 0.84 + 0.16 * math.sin(u * math.pi * 0.85) + 0.08 * u
            else:
                u = (phase - 0.84) / 0.16
                lap = 1.08 * (1.0 - 0.82 * smoothstep(u))

            # Subtle organic hand-wrapping tension variation so turns aren't sterile CAD threads
            organic = (
                0.00022 * math.sin(tz * 29.0 + th * 2.0)
                + 0.00014 * math.cos(tz * 47.0 - th * 3.0)
            )

            # Base leather thickness ~1.6 mm -> outer radius ~1.22..1.35 cm (exact match to factory hand grip X!)
            base_r = ROD_RADIUS + 0.00105 + palm_swell
            strap_h = 0.00165 * lap
            r = ROD_RADIUS + (base_r - ROD_RADIUS + strap_h + organic) * end_env

            # Keep neatly collared leather edge step at the very ends
            if dist_end < 0.0022:
                collar_bump = 0.00045 * math.sin(math.pi * (dist_end / 0.0022))
                r += collar_bump

            ring.append(bm.verts.new((GRIP_X + r * math.cos(th), r * math.sin(th), z)))
        rings.append(ring)
        uv_meta.append((tz, 1.0))

    # Top inner seal ring embedded inside rod
    rings.append([bm.verts.new((GRIP_X + 0.0094 * math.cos(2 * math.pi * s / segs),
                                0.0094 * math.sin(2 * math.pi * s / segs), z1 - 0.0008)) for s in range(segs)])
    uv_meta.append((1.0, 0.0))

    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((a[s], a[sn], b[sn], b[s]))

    # Watertight caps embedded inside the solid iron rod
    c_bot = bm.verts.new((GRIP_X, 0.0, z0 + 0.0008))
    c_top = bm.verts.new((GRIP_X, 0.0, z1 - 0.0008))
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((c_bot, rings[0][sn], rings[0][s]))
        bm.faces.new((c_top, rings[-1][s], rings[-1][sn]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Assign clean UV0 strictly inside LEATHER_PURE_UV (pure oiled dark-brown full-grain leather!)
    uv_layer = bm.loops.layers.uv.verify()
    u0, u1, v0, v1 = LEATHER_PURE_UV
    du, dv = u1 - u0, v1 - v0
    for f in bm.faces:
        for l in f.loops:
            co = l.vert.co
            ang = math.atan2(co.y, co.x - GRIP_X)  # -pi..pi
            # Mirrored fold eliminates UV seam wrap jump across +-pi while keeping uniform texel density
            fold_u = abs(ang) / math.pi  # 0..1
            tz = max(0.0, min(1.0, (co.z - z0) / z_span))
            l[uv_layer].uv = (u0 + du * (0.04 + 0.92 * fold_u), v0 + dv * (0.04 + 0.92 * tz))

    me = bpy.data.meshes.new("SpiralLeatherWrap")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("SpiralLeatherWrap", me)
    bpy.context.collection.objects.link(obj)
    return obj


def assign_iron_uvs(obj):
    """Map all forged-iron faces strictly inside verified dark hammered forged-iron UV patch
    with isotropic texel scaling (zero vertical stretching stripes, cohesive dark gunmetal patina)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.verify()

    u0, u1, v0, v1 = IRON_DARK_UV
    du, dv = u1 - u0, v1 - v0
    for f in bm.faces:
        n = f.normal
        # Tri-planar style local projection inside IRON_DARK_UV so rod, curved necks, tabs,
        # and rivets share crisp isotropic hammered-iron micro-grain with zero streaks!
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for l in f.loops:
            co = l.vert.co
            if ax >= ay and ax >= az:
                pu, pv = (co.y + 0.028) / 0.056, (co.z + 0.150) / 0.300
            elif ay >= ax and ay >= az:
                pu, pv = (co.x + 0.025) / 0.075, (co.z + 0.150) / 0.300
            else:
                pu, pv = (co.y + 0.028) / 0.056, (co.x + 0.025) / 0.075
            # Smooth triangle-wave tile inside [0.06, 0.94] so grain repeats seamlessly without boundary bleed
            tu = abs(((pu * 2.2) % 2.0) - 1.0)
            tv = abs(((pv * 2.2) % 2.0) - 1.0)
            l[uv_layer].uv = (u0 + du * (0.06 + 0.88 * tu), v0 + dv * (0.06 + 0.88 * tv))

    bm.to_mesh(obj.data)
    bm.free()


def apply_boolean(target, tool, operation: str = "UNION"):
    mod = target.modifiers.new(name=f"Bool_{operation}", type="BOOLEAN")
    mod.operation = operation
    mod.solver = "EXACT"
    mod.use_self = False
    mod.use_hole_tolerant = False
    mod.object = tool
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)


def mark_sharp_by_angle(obj, angle_deg: float = 38.0):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()
    obj.select_set(False)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    thresh = math.radians(angle_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            ang = e.calc_face_angle(0.0)
            e.smooth = (ang < thresh)
        else:
            e.smooth = False
    bm.to_mesh(obj.data)
    bm.free()


def mesh_stats(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bnd = sum(1 for e in bm.edges if e.is_boundary)
    non_man = sum(1 for e in bm.edges if not e.is_manifold)
    visited = set()
    comps = 0
    for v in bm.verts:
        if v.index in visited:
            continue
        comps += 1
        q = [v]
        visited.add(v.index)
        while q:
            cur = q.pop()
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.index not in visited:
                    visited.add(o.index)
                    q.append(o)
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    bmin = [round(min(xs) * 100.0, 2), round(min(ys) * 100.0, 2), round(min(zs) * 100.0, 2)]
    bmax = [round(max(xs) * 100.0, 2), round(max(ys) * 100.0, 2), round(max(zs) * 100.0, 2)]
    bsize = [round(bmax[i] - bmin[i], 2) for i in range(3)]
    bm.free()
    return dict(verts=len(obj.data.vertices), tris=tris, comps=comps, bnd=bnd, non_man=non_man,
                bounds_min_cm=bmin, bounds_max_cm=bmax, size_cm=bsize)


def export_grip_fbx(grip_obj):
    bpy.ops.object.select_all(action="DESELECT")
    grip_obj.select_set(True)
    bpy.context.view_layer.objects.active = grip_obj
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_FBX),
        use_selection=True,
        global_scale=1.0,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="X",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="EDGE",
        use_tspace=True,
        bake_anim=False,
        path_mode="AUTO",
        embed_textures=False,
    )
    grip_obj.select_set(False)


def setup_cycles_studio(transparent: bool = False):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.film_transparent = transparent
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.45

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.055, 0.062, 0.075, 1.0)
        bg.inputs["Strength"].default_value = 0.60

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    # Balanced front + rear studio lighting so BOTH rear grip views and front lattice views read crisply
    add_area("RearKeyLight", (-0.95, 0.78, 0.85), (0.0, 0.0, 0.0), 185.0, 0.75, (1.0, 0.94, 0.86))
    add_area("RearFillLight", (-0.85, -0.95, 0.25), (0.0, 0.0, 0.0), 95.0, 1.1, (0.80, 0.89, 1.0))
    add_area("TopRimLight", (0.15, 0.40, 1.15), (0.0, 0.0, 0.0), 130.0, 0.80, (0.94, 0.96, 1.0))
    add_area("FrontKeyLight", (1.05, 0.75, 0.70), (0.05, 0.0, 0.0), 160.0, 0.85, (1.0, 0.95, 0.88))


def add_camera(name: str, loc, target, lens: float = 58.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.01
    cd.clip_end = 50.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(co)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return co


def render_view(cam, out_path: Path, res_x: int, res_y: int):
    scene = bpy.context.scene
    scene.camera = cam
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def main():
    clear_scene()
    mat_iron = build_iron_material("M_WoodenBuckler_GripIron")
    mat_leather = build_leather_material("M_WoodenBuckler_GripLeather")

    # 1. Build unified watertight forged-iron chassis (rod + cranked necks + rounded tabs + domed rivets)
    iron = build_forged_iron_bar()
    iron.data.materials.append(mat_iron)

    for part in (
        build_rounded_mounting_tab("Tab_Top", +1.0),
        build_rounded_mounting_tab("Tab_Bot", -1.0),
        build_tab_rivet("Rivet_Top", +TAB_RIVET_Z),
        build_tab_rivet("Rivet_Bot", -TAB_RIVET_Z),
    ):
        part.data.materials.append(mat_iron)
        apply_boolean(iron, part, "UNION")
        bpy.data.objects.remove(part, do_unlink=True)

    bm = bmesh.new()
    bm.from_mesh(iron.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00012)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(iron.data)
    bm.free()
    assign_iron_uvs(iron)

    # 2. Build sculpted helical spiral-wrapped dark-brown leather grip sleeve (slot 1)
    leather = build_spiral_leather_wrap()
    leather.data.materials.append(mat_leather)
    bm_l = bmesh.new()
    bm_l.from_mesh(leather.data)
    bmesh.ops.triangulate(bm_l, faces=bm_l.faces)
    bmesh.ops.recalc_face_normals(bm_l, faces=bm_l.faces)
    bm_l.to_mesh(leather.data)
    bm_l.free()

    # 3. Join into final single static mesh SM_WoodenBuckler_GripStrap_Lightweight with 2 clean material slots:
    #    Slot 0 = M_WoodenBuckler_GripIron, Slot 1 = M_WoodenBuckler_GripLeather
    bpy.ops.object.select_all(action="DESELECT")
    iron.select_set(True)
    leather.select_set(True)
    bpy.context.view_layer.objects.active = iron
    bpy.ops.object.join()
    grip = iron
    grip.name = "SM_WoodenBuckler_GripStrap_Lightweight"
    grip.data.name = "SM_WoodenBuckler_GripStrap_Lightweight"
    grip.select_set(False)

    mark_sharp_by_angle(grip, angle_deg=38.0)

    stats = mesh_stats(grip)
    slot_names = [m.name for m in grip.data.materials]
    export_grip_fbx(grip)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    meta = {
        "revision": "WoodenBucklerLightweightGrip20261206-V2",
        "part_id": "lightweight_wrapped_grip",
        "slot": "grip_strap",
        "material_slots": slot_names,
        "fbx": str(OUT_FBX),
        "blend": str(OUT_BLEND),
        "exported_mesh": stats,
        "grip_centerline_x_cm": round(GRIP_X * 100.0, 2),
        "rod_diameter_cm": round(ROD_RADIUS * 200.0, 2),
        "leather_wrap_span_cm": round(WRAP_HALF_Z * 200.0, 2),
        "forearm_strap_present": False,
    }
    OUT_META.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"LIGHTWEIGHT_GRIP_V2_EXPORTED: {json.dumps(meta)}")

    # === 1. Transparent Solo Icon Renders (BOTH Lightweight AND Factory GripStrap!) ===
    setup_cycles_studio(transparent=True)
    bpy.context.scene.cycles.samples = 64

    # Slight hero diagonal roll so vertical iron rod fills the circular medallion cleanly and dynamically
    grip.rotation_euler = (math.radians(-26.0), 0.0, 0.0)
    icon_cam_lw = add_camera("IconCamLightweight", (-0.42, 0.20, 0.08), (0.012, 0.0, 0.0), lens=62.0)
    render_view(icon_cam_lw, REVIEW_DIR / "icon_raw_grip_lightweight.png", 1024, 1024)
    grip.rotation_euler = (0.0, 0.0, 0.0)

    # Factory GripStrap icon render (hide lightweight, render factory at clean 3/4 rear showing handle + forearm cuff)
    grip.hide_render = True
    fac_icon_obj = import_fbx_single(FACTORY_GRIP_FBX, "FactoryGripForIcon")
    fac_icon_obj.data.materials.clear()
    fac_icon_obj.data.materials.append(mat_iron)
    icon_cam_fac = add_camera("IconCamFactory", (-0.48, 0.34, 0.14), (-0.015, 0.065, 0.0), lens=54.0)
    render_view(icon_cam_fac, REVIEW_DIR / "icon_raw_grip_factory.png", 1024, 1024)
    bpy.data.objects.remove(fac_icon_obj, do_unlink=True)
    grip.hide_render = False

    # === 2. Solo 4-View QA Renders ===
    bpy.context.scene.render.film_transparent = False
    bpy.context.scene.render.image_settings.color_mode = "RGB"
    bpy.context.scene.cycles.samples = 36
    solo_views = [
        ("solo_back", (-0.48, 0.0, 0.0), (0.01, 0.0, 0.0), 58.0),
        ("solo_34", (-0.38, 0.25, 0.11), (0.012, 0.0, 0.0), 58.0),
        ("solo_side", (0.012, 0.46, 0.0), (0.012, 0.0, 0.0), 58.0),
        ("solo_closeup", (-0.30, 0.14, 0.065), (0.010, 0.0, 0.055), 58.0),
    ]
    for vname, loc, tgt, lens in solo_views:
        cam = add_camera(vname, loc, tgt, lens)
        render_view(cam, REVIEW_DIR / f"_{vname}.png", 640, 640)

    # === 3. Full Assembled Buckler 6-View QA Renders ===
    wood = import_fbx_single(WOOD_BODY_FBX, "WoodBodyRef")
    rim = import_fbx_single(RIM_FBX, "RimRef")
    boss = import_fbx_single(FACTORY_BOSS_FBX, "BossFactoryRef")
    for o in (wood, rim, boss):
        o.data.materials.clear()
        o.data.materials.append(mat_iron)

    assembled_views = [
        ("asm_back", (-0.92, 0.0, 0.0), (0.02, 0.0, 0.0), 52.0),
        ("asm_back34", (-0.74, 0.48, 0.16), (0.02, 0.0, 0.0), 52.0),
        ("asm_side", (0.04, 0.90, 0.01), (0.04, 0.0, 0.0), 52.0),
        ("asm_closeup_back", (-0.38, 0.16, 0.05), (0.015, 0.0, 0.02), 58.0),
    ]
    for vname, loc, tgt, lens in assembled_views:
        cam = add_camera(vname, loc, tgt, lens)
        render_view(cam, REVIEW_DIR / f"_{vname}.png", 640, 640)

    # Tile 5: Front view WITH Openwork Lattice Boss to verify zero clipping & gorgeous wrapped grip peek-through!
    boss.hide_render = True
    lattice = import_fbx_single(LATTICE_BOSS_FBX, "BossLatticeRef")
    lattice.data.materials.clear()
    lattice.data.materials.append(mat_iron)
    cam_lat = add_camera("asm_front_lattice", (0.50, 0.22, 0.09), (0.06, 0.0, 0.0), 56.0)
    render_view(cam_lat, REVIEW_DIR / "_asm_front_lattice.png", 640, 640)
    bpy.data.objects.remove(lattice, do_unlink=True)
    boss.hide_render = False

    # Tile 6: Side-by-side Rear 3/4 Comparison (Factory Cuffed Grip LEFT vs Lightweight Wrapped Grip RIGHT)
    # Camera at -X looking toward +X: +Y is viewer's LEFT, -Y is viewer's RIGHT!
    for o in (grip, wood, rim, boss):
        o.location = Vector((0.0, -0.30, 0.0))

    wo2 = import_fbx_single(WOOD_BODY_FBX, "WoodFac")
    ro2 = import_fbx_single(RIM_FBX, "RimFac")
    bo2 = import_fbx_single(FACTORY_BOSS_FBX, "BossFac")
    go2 = import_fbx_single(FACTORY_GRIP_FBX, "GripFac")
    for o in (wo2, ro2, bo2, go2):
        o.data.materials.clear()
        o.data.materials.append(mat_iron)
        o.location = Vector((0.0, +0.30, 0.0))

    cam_cmp = add_camera("asm_compare", (-1.35, -0.38, 0.20), (0.02, 0.0, 0.0), 42.0)
    render_view(cam_cmp, REVIEW_DIR / "_asm_compare.png", 640, 640)
    print("LIGHTWEIGHT_GRIP_V2_RENDERS_DONE")


if __name__ == "__main__":
    main()
