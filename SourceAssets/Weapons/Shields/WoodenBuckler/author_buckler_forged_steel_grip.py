"""Author SM_WoodenBuckler_GripStrap_ForgedSteel (held) & SM_WoodenBuckler_GripOnly_ForgedSteel (thrown)
for the Wooden Buckler grip_strap Special customization 「锻钢皮革握把 (forged_steel_leather_grip)」.

Design (heavy defensive forged-steel + central oiled-leather grip + steel-reinforced forearm brace):
  * Heavy chamfered octagonal forged-steel structural grip bar centered strictly on the canonical Grip
    socket centerline (X = -0.35 cm, Y = 0.0 cm) so 1P/3P hand poses align with zero clipping/offset.
  * Twin stepped octagonal forged-steel guard bolster collars at Z = +-5.15 cm framing the leather grip.
  * Central thick corded/double-ribbed dark-brown oiled leather wrap (Z in [-4.95, +4.95] cm) with
    sculpted ergonomic palm swell, raised corded grip ridges, and subtle recessed stitching seams.
  * Heavy trapezoidal 3-rivet beveled forged-steel anchor plates top & bottom (6 rivets total, width
    5.4 cm, Z in [+-9.2..+-15.2] cm) seated solidly +3.4 mm into rear oak planks (zero air gap).
  * Held variant adds a heavy curved oiled-brown leather forearm brace matching the exact verified
    factory arm clearance envelope (Y in [+13.4..+17.5] cm, arch apex X = -7.25 cm), reinforced with
    a burnished forged-steel armor spine band, 5 arch rivets, and twin 2-rivet bolted steel brackets.
  * Thrown variant (SM_WoodenBuckler_GripOnly_ForgedSteel) cleanly omits the forearm brace for
    Avenger's Shield projectile flights.
  * Dual-slot zero-extra-VRAM material setup:
      - Slot 0: M_WoodenBuckler_GripIron    -> M_WoodenBuckler (burnished steel faces + dark recesses)
      - Slot 1: M_WoodenBuckler_GripLeather -> M_WoodenBuckler_GripLeather (existing TannedHide UV0)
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
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBucklerForgedSteelGrip20261206")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

WOOD_BODY_FBX = MOD_DIR / "SM_WoodenBuckler_WoodBody.fbx"
RIM_FBX = MOD_DIR / "SM_WoodenBuckler_Rim_Factory.fbx"
FACTORY_BOSS_FBX = MOD_DIR / "SM_WoodenBuckler_Boss_Factory.fbx"
LATTICE_BOSS_FBX = MOD_DIR / "SM_WoodenBuckler_Boss_Lattice.fbx"
FACTORY_GRIP_FBX = MOD_DIR / "SM_WoodenBuckler_GripStrap_Factory.fbx"
LIGHTWEIGHT_GRIP_FBX = MOD_DIR / "SM_WoodenBuckler_GripStrap_Lightweight.fbx"

OUT_HELD_FBX = MOD_DIR / "SM_WoodenBuckler_GripStrap_ForgedSteel.fbx"
OUT_THROWN_FBX = MOD_DIR / "SM_WoodenBuckler_GripOnly_ForgedSteel.fbx"
OUT_BLEND = MOD_DIR / "SM_WoodenBuckler_GripStrap_ForgedSteel.blend"
OUT_META = MOD_DIR / "buckler_forged_steel_grip_meta.json"

# Verified forged-steel UV patches on T_WoodenBuckler_BaseColor + ORM (met >= 0.65, zero wood)
STEEL_BURNISH_UV = (0.860, 0.915, 0.218, 0.270)   # brighter tempered forged steel (bevels, bolsters, spine, rivets)
STEEL_DARK_UV = (0.082, 0.138, 0.762, 0.832)      # darker hammered steel (flanks, undercuts, mounting bases)
# Verified pure oiled dark-brown full-grain leather UV patch on T_WoodenBuckler_TannedHide
LEATHER_PURE_UV = (0.195, 0.305, 0.415, 0.605)

# Exact canonical buckler coordinates (meters; +X=front, -X=back, +Z=up; Grip socket=(0,0,0))
GRIP_X = -0.0035
WOOD_REAR_X = 0.0338
WRAP_HALF_Z = 0.0495
TAB_REAR_X = 0.0258       # Slightly thicker (0.80 cm proud) heavy armored steel anchor plates
TAB_EMBED_X = 0.0372      # Seated +3.4 mm into oak planks for guaranteed zero gap

# Verified factory forearm strap centerline & clearance envelope
STRAP_Y_CENTER = 0.1548
STRAP_HALF_W = 0.0195     # 3.90 cm thick leather forearm cuff


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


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
    """Preview shader matching our UE 5.8 M_WoodenBuckler_GripLeather material."""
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
    mul_bc = nt.nodes.new("ShaderNodeMix")
    mul_bc.data_type = "RGBA"
    mul_bc.blend_type = "MULTIPLY"
    mul_bc.inputs["Factor"].default_value = 1.0
    mul_bc.inputs[7].default_value = (0.40, 0.29, 0.21, 1.0)
    nt.links.new(t_bc.outputs["Color"], mul_bc.inputs[6])
    nt.links.new(mul_bc.outputs[2], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    img_orm = bpy.data.images.load(str(MAT_TEX_DIR / "T_WoodenBuckler_TannedHide_ORM.png"), check_existing=True)
    img_orm.colorspace_settings.name = "Non-Color"
    t_orm.image = img_orm
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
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


def octagonal_profile(hx: float, hy: float, cham_frac: float = 0.32):
    """8-point crisp chamfered forged-steel rectangular bar cross-section in (dn, dl)."""
    cx = hx * cham_frac
    cy = hy * cham_frac
    return [
        (+hx, -(hy - cy)),
        (+hx, +(hy - cy)),
        (+(hx - cx), +hy),
        (-(hx - cx), +hy),
        (-hx, +(hy - cy)),
        (-hx, -(hy - cy)),
        (-(hx - cx), -hy),
        (+(hx - cx), -hy),
    ]


def build_forged_steel_bridge():
    """Beefy chamfered octagonal forged-steel grip bridge bar with bold structural cranked knees.

    Distinct from the slim round iron rod of lightweight_wrapped_grip: wide flat-chamfered steel
    beam with heavy angled buttress shoulders sweeping solidly into the 3-rivet anchor plates.
    """
    bm = bmesh.new()
    n_samples = 84
    z_total = 0.118

    spine = []
    for i in range(n_samples + 1):
        z = -z_total + 2.0 * z_total * (i / n_samples)
        az = abs(z)
        if az <= 0.052:
            # Core steel tang hidden inside the thick central leather wrap (keeps palm centered X=-0.35cm)
            x = GRIP_X
            hx = 0.0108
            hy = 0.0114
        elif az <= 0.072:
            # Exposed thick faceted forged-steel necks with sturdy rectangular-octagonal armor section
            t = smoothstep((az - 0.052) / 0.020)
            x = GRIP_X + 0.0012 * t
            hx = 0.0108 + 0.0008 * t    # 2.32 cm thick steel bar
            hy = 0.0114 + 0.0024 * t    # 2.76 cm wide faceted steel neck
        else:
            # Bold forged-steel cranked gusset sweeping into the 3-rivet anchor plate at Z=10.8cm
            u = smoothstep((az - 0.072) / (0.106 - 0.072))
            x = (GRIP_X + 0.0012) + (0.0315 - (GRIP_X + 0.0012)) * u
            hx = 0.0116 * (1.0 - 0.48 * u)  # flattens into heavy plate spine
            hy = 0.0138 + 0.0052 * u        # flares cleanly to 3.80 cm wide gusset foot
        spine.append((Vector((x, 0.0, z)), hx, hy))

    rings = []
    for i, (p, hx, hy) in enumerate(spine):
        if i == 0:
            tang = (spine[1][0] - spine[0][0]).normalized()
        elif i == len(spine) - 1:
            tang = (spine[-1][0] - spine[-2][0]).normalized()
        else:
            tang = (spine[i + 1][0] - spine[i - 1][0]).normalized()
        lat = Vector((0.0, 1.0, 0.0))
        nrm = lat.cross(tang).normalized()
        sec = octagonal_profile(hx, hy, cham_frac=0.30)
        rings.append([bm.verts.new(p + nrm * dn + lat * dl) for (dn, dl) in sec])

    n_s = 8
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for s in range(n_s):
            sn = (s + 1) % n_s
            bm.faces.new((a[s], a[sn], b[sn], b[s]))

    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("ForgedSteelBridge")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("ForgedSteelBridge", me)
    bpy.context.collection.objects.link(obj)
    return obj


def build_steel_bolster_collar(name: str, z_center: float):
    """Heavy stepped octagonal forged-steel guard bolster collar clamping each end of the leather grip."""
    bm = bmesh.new()
    # Profile of (dz, hx, hy) forming a bold beveled medieval steel ferrule collar
    profile = [
        (-0.0075, 0.0124, 0.0136),
        (-0.0058, 0.0156, 0.0172),
        (-0.0024, 0.0168, 0.0184),  # bold proud forged-steel guard flange
        (+0.0024, 0.0168, 0.0184),
        (+0.0058, 0.0156, 0.0172),
        (+0.0075, 0.0124, 0.0136),
    ]
    rings = []
    for dz, hx, hy in profile:
        sec = octagonal_profile(hx, hy, cham_frac=0.34)
        rings.append([bm.verts.new((GRIP_X + dn, dl, z_center + dz)) for (dn, dl) in sec])

    n_s = 8
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for s in range(n_s):
            sn = (s + 1) % n_s
            bm.faces.new((a[s], a[sn], b[sn], b[s]))

    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def build_armored_anchor_plate(name: str, z_sign: float):
    """Heavy shield-cut trapezoidal 3-rivet forged-steel anchor plate bolted flush to rear oak planks.

    Width 5.4 cm, Z span +-9.1..+-15.1 cm — completely seals factory mounting footprint and looks
    unmistakably heavier and more armored than the compact 1-rivet tongue tabs on lightweight grip.
    """
    bm = bmesh.new()
    # 2D armored shield-cut polygonal silhouette in (y, z_abs)
    outline_yz = [
        (0.0000, 0.1510),   # forged pointed-arch crown tip
        (+0.0135, 0.1470),
        (+0.0255, 0.1355),
        (+0.0272, 0.1200),  # wide armored steel wings (5.44 cm total)
        (+0.0245, 0.1020),
        (+0.0195, 0.0920),  # chamfered inner corners
        (0.0000, 0.0895),
        (-0.0195, 0.0920),
        (-0.0245, 0.1020),
        (-0.0272, 0.1200),
        (-0.0255, 0.1355),
        (-0.0135, 0.1470),
    ]
    pts = [(y, z * z_sign) for (y, z) in outline_yz]
    if z_sign < 0.0:
        pts.reverse()
    cy = sum(p[0] for p in pts) / len(pts)
    cz = sum(p[1] for p in pts) / len(pts)

    def make_layer(scale_xy: float, x_pos: float, ridge_boost: float = 0.0):
        out = []
        for y, z in pts:
            vy = cy + (y - cy) * scale_xy
            vz = cz + (z - cz) * scale_xy
            # Subtle forged central spine ridge along Y=0
            ridge = -ridge_boost * max(0.0, 1.0 - abs(vy) / 0.018)
            out.append(bm.verts.new((x_pos + ridge, vy, vz)))
        return out

    layers = [
        make_layer(0.98, TAB_EMBED_X, 0.0),          # embedded +3.4mm inside oak planks
        make_layer(1.00, WOOD_REAR_X - 0.0004, 0.0), # flush contact skirt
        make_layer(0.99, TAB_REAR_X + 0.0032, 0.0),  # lower armor step
        make_layer(0.87, TAB_REAR_X + 0.0010, 0.0008), # wide forged chamfer bevel
        make_layer(0.76, TAB_REAR_X, 0.0014),        # proud flat-crowned steel face
    ]

    n = len(pts)
    for li in range(len(layers) - 1):
        a, b = layers[li], layers[li + 1]
        for i in range(n):
            inext = (i + 1) % n
            bm.faces.new((a[i], a[inext], b[inext], b[i]))

    c_front = bm.verts.new((TAB_EMBED_X, cy, cz))
    c_rear = bm.verts.new((TAB_REAR_X - 0.0014, cy, cz))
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


def build_rivet_at(name: str, pos: Vector, normal: Vector, radius: float = 0.0054, height: float = 0.0042):
    """Forged steel domed rivet oriented along arbitrary outward normal (for tabs & curved forearm arch)."""
    nrm = normal.normalized()
    up = Vector((0.0, 0.0, 1.0)) if abs(nrm.z) < 0.9 else Vector((0.0, 1.0, 0.0))
    u = nrm.cross(up).normalized()
    v = nrm.cross(u).normalized()

    segs = 20
    profile = [
        (-0.0036, 0.0),
        (-0.0036, radius * 0.88),
        (-0.0002, radius * 1.06),
        (height * 0.25, radius * 0.96),
        (height * 0.62, radius * 0.74),
        (height * 0.88, radius * 0.42),
        (height, 0.0),
    ]
    bm = bmesh.new()
    rings = []
    for h_off, rad in profile:
        if rad <= 1e-6:
            rings.append([bm.verts.new(pos + nrm * h_off)])
        else:
            rv = []
            for s in range(segs):
                th = (2.0 * math.pi * s) / segs
                rv.append(bm.verts.new(pos + nrm * h_off + (u * math.cos(th) + v * math.sin(th)) * rad))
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


def build_corded_leather_grip():
    """Thick heavy corded + wrapped dark-brown oiled saddle-leather central grip (Z in [-4.95, +4.95] cm).

    Distinct from lightweight_wrapped_grip: features 5 pronounced ergonomic corded finger-grip
    annular leather ribs overlaid with a tight hand-wrapped leather grip texture & rear vertical seam.
    """
    bm = bmesh.new()
    segs = 48
    z_steps = 116
    z0, z1 = -WRAP_HALF_Z, +WRAP_HALF_Z
    z_span = z1 - z0
    end_taper = 0.0032

    rings = []
    # Bottom inner seal inside steel core
    rings.append([bm.verts.new((GRIP_X + 0.0092 * math.cos(2 * math.pi * s / segs),
                                0.0092 * math.sin(2 * math.pi * s / segs), z0 + 0.0008)) for s in range(segs)])

    for iz in range(z_steps + 1):
        tz = iz / z_steps
        z = z0 + tz * z_span
        dist_end = min(z - z0, z1 - z)
        end_env = smoothstep(dist_end / end_taper)

        # Ergonomic contoured swell (+1.1 mm fuller in palm center)
        palm_swell = 0.0011 * (math.cos(math.pi * (tz - 0.5)) ** 1.2)

        # 5 bold medieval corded leather finger ribs (like arming-sword corded leather grip!)
        cord_ribs = 0.00115 * (0.5 + 0.5 * math.cos(tz * 6.0 * 2.0 * math.pi)) ** 2.2

        ring = []
        for s in range(segs):
            th = (2.0 * math.pi * s) / segs
            # Fine diagonal leather wrap overlap superimposed across the corded ribs
            phase = (tz * 11.0 - th / (2.0 * math.pi)) % 1.0
            if phase < 0.14:
                lap = 0.35 + 0.65 * smoothstep(phase / 0.14)
            elif phase < 0.86:
                lap = 0.92 + 0.08 * ((phase - 0.14) / 0.72)
            else:
                lap = 1.00 - 0.65 * smoothstep((phase - 0.86) / 0.14)

            # Subtle stitched leather seam groove along front (+X, th=0) facing into the shield hole
            seam_d = abs(math.atan2(math.sin(th), math.cos(th)))
            seam = -0.00055 * math.exp(-((seam_d) / 0.12) ** 2)

            # Slight ergonomic oval (wider along Y = 1.48cm, front/back X = 1.34cm) matching heavy steel bar
            rx = 0.0114 + (0.0016 + palm_swell + cord_ribs * 0.75 + 0.00085 * lap + seam) * end_env
            ry = 0.0124 + (0.0018 + palm_swell + cord_ribs + 0.00095 * lap) * end_env

            ring.append(bm.verts.new((GRIP_X + rx * math.cos(th), ry * math.sin(th), z)))
        rings.append(ring)

    # Top inner seal inside steel core
    rings.append([bm.verts.new((GRIP_X + 0.0092 * math.cos(2 * math.pi * s / segs),
                                0.0092 * math.sin(2 * math.pi * s / segs), z1 - 0.0008)) for s in range(segs)])

    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((a[s], a[sn], b[sn], b[s]))

    c_bot = bm.verts.new((GRIP_X, 0.0, z0 + 0.0008))
    c_top = bm.verts.new((GRIP_X, 0.0, z1 - 0.0008))
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((c_bot, rings[0][sn], rings[0][s]))
        bm.faces.new((c_top, rings[-1][s], rings[-1][sn]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Assign pure oiled-leather UV0 inside LEATHER_PURE_UV
    uv_layer = bm.loops.layers.uv.verify()
    u0, u1, v0, v1 = LEATHER_PURE_UV
    du, dv = u1 - u0, v1 - v0
    for f in bm.faces:
        for l in f.loops:
            co = l.vert.co
            ang = math.atan2(co.y, co.x - GRIP_X)
            fold_u = abs(ang) / math.pi
            tz = max(0.0, min(1.0, (co.z - z0) / z_span))
            l[uv_layer].uv = (u0 + du * (0.04 + 0.92 * fold_u), v0 + dv * (0.04 + 0.92 * tz))

    me = bpy.data.meshes.new("CordedLeatherGrip")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("CordedLeatherGrip", me)
    bpy.context.collection.objects.link(obj)
    return obj


def forearm_arch_curve(t: float) -> Vector:
    """Smooth parametric forearm loop centerline matching factory strap clearance envelope 1:1.

    t=0 -> bottom wood plank anchor (X=+3.45cm, Z=-10.8cm)
    t=0.5 -> outer forearm arch apex (X=-6.95cm, Z=-2.4cm)
    t=1 -> top wood plank anchor (X=+3.45cm, Z=+3.2cm)
    """
    # Quadratic/cubic arch tuned directly to factory SM_WoodenBuckler_GripStrap_Factory probe:
    # z=-10 -> x=+3.5, z=-6 -> x=-5.0, z=-2 -> x=-7.1, z=+2 -> x=+2.2, z=+3.5 -> x=+3.45
    ang = math.pi * t  # 0..pi
    z_bot = -0.106
    z_top = +0.032
    z_mid = 0.5 * (z_bot + z_top)       # -0.037 m
    z_amp = 0.5 * (z_top - z_bot)       # 0.069 m
    # Slightly skew peak toward Z=-2.0 cm (matching factory forearm tilt)
    z = z_mid - z_amp * math.cos(ang) + 0.011 * math.sin(ang)
    # Arch protrusion toward -X: anchored at +0.0345, crest at -0.0695 (matches factory -7.24 cm outer face!)
    arch = math.sin(ang) ** 0.88
    x = 0.0345 - 0.1040 * arch
    return Vector((x, STRAP_Y_CENTER, z))


def build_swept_ribbon(name: str, pts: list, half_w: float, half_t: float, offset_out: float = 0.0,
                       cham_frac: float = 0.28, is_leather: bool = False):
    """Sweep a chamfered rectangular strap ribbon along a 3D curve in the XZ plane (constant Y)."""
    bm = bmesh.new()
    sec = octagonal_profile(half_t, half_w, cham_frac=cham_frac)
    lat = Vector((0.0, 1.0, 0.0))

    rings = []
    n_p = len(pts)
    for i, p in enumerate(pts):
        if i == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif i == n_p - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            tang = (pts[i + 1] - pts[i - 1]).normalized()
        # Outward normal points away from wood plank (-X at arch apex)
        nrm = tang.cross(lat).normalized()
        if nrm.x > 0.0 and 0.25 * n_p < i < 0.75 * n_p:
            nrm = -nrm
        center = p + nrm * offset_out
        rings.append([bm.verts.new(center + nrm * dn + lat * dl) for (dn, dl) in sec])

    n_s = len(sec)
    for i in range(n_p - 1):
        a, b = rings[i], rings[i + 1]
        for s in range(n_s):
            sn = (s + 1) % n_s
            bm.faces.new((a[s], a[sn], b[sn], b[s]))

    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    if is_leather:
        uv_layer = bm.loops.layers.uv.verify()
        u0, u1, v0, v1 = LEATHER_PURE_UV
        du, dv = u1 - u0, v1 - v0
        for f in bm.faces:
            for l in f.loops:
                co = l.vert.co
                ty = max(0.0, min(1.0, (co.y - (STRAP_Y_CENTER - STRAP_HALF_W)) / (2.0 * STRAP_HALF_W)))
                tz = max(0.0, min(1.0, (co.z + 0.12) / 0.20))
                l[uv_layer].uv = (u0 + du * (0.06 + 0.88 * ty), v0 + dv * (0.06 + 0.88 * tz))

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def build_forearm_bracket(name: str, z_min: float, z_max: float):
    """Heavy 2-rivet beveled forged-steel anchor bracket bolting forearm strap solidly to rear oak planks."""
    bm = bmesh.new()
    hw = 0.0225  # 4.5 cm wide, completely seals factory strap footprint
    yc = STRAP_Y_CENTER
    cz = 0.5 * (z_min + z_max)
    hz = 0.5 * (z_max - z_min)
    cham = 0.0055

    outline = [
        (yc - hw + cham, z_min),
        (yc + hw - cham, z_min),
        (yc + hw, z_min + cham),
        (yc + hw, z_max - cham),
        (yc + hw - cham, z_max),
        (yc - hw + cham, z_max),
        (yc - hw, z_max - cham),
        (yc - hw, z_min + cham),
    ]

    def layer(scale_xy: float, x_pos: float):
        return [bm.verts.new((x_pos, yc + (y - yc) * scale_xy, cz + (z - cz) * scale_xy)) for (y, z) in outline]

    layers = [
        layer(0.98, TAB_EMBED_X),
        layer(1.00, WOOD_REAR_X - 0.0004),
        layer(0.99, TAB_REAR_X + 0.0028),
        layer(0.84, TAB_REAR_X + 0.0005),
    ]
    n = len(outline)
    for li in range(len(layers) - 1):
        a, b = layers[li], layers[li + 1]
        for i in range(n):
            inext = (i + 1) % n
            bm.faces.new((a[i], a[inext], b[inext], b[i]))

    c_f = bm.verts.new((TAB_EMBED_X, yc, cz))
    c_r = bm.verts.new((TAB_REAR_X + 0.0004, yc, cz))
    for i in range(n):
        inext = (i + 1) % n
        bm.faces.new((c_f, layers[0][inext], layers[0][i]))
        bm.faces.new((c_r, layers[-1][i], layers[-1][inext]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def build_forearm_brace_parts():
    """Returns (steel_parts_list, leather_cuff_obj) for the heavy riveted steel-spined forearm brace."""
    # Sample 44 points along the forearm arch curve
    n_pts = 44
    pts = [forearm_arch_curve(i / (n_pts - 1)) for i in range(n_pts)]
    # Embed ends slightly deeper into wood brackets
    pts[0] = Vector((TAB_EMBED_X - 0.001, STRAP_Y_CENTER, pts[0].z))
    pts[-1] = Vector((TAB_EMBED_X - 0.001, STRAP_Y_CENTER, pts[-1].z))

    # 1. Thick curved oiled-brown saddle leather cuff (slot 1)
    leather_cuff = build_swept_ribbon("ForearmLeatherCuff", pts, half_w=STRAP_HALF_W, half_t=0.0036,
                                      offset_out=0.0, cham_frac=0.35, is_leather=True)

    # 2. Central burnished forged-steel armor spine band riveted across the outer curve of the cuff!
    steel_spine = build_swept_ribbon("ForearmSteelSpine", pts, half_w=0.0086, half_t=0.0024,
                                     offset_out=0.0034, cham_frac=0.30, is_leather=False)

    steel_parts = [steel_spine]

    # 3. Heavy top & bottom bolted forged-steel forearm brackets sealing the rear oak plank scars
    steel_parts.append(build_forearm_bracket("ForearmBracket_Top", +0.018, +0.070))
    steel_parts.append(build_forearm_bracket("ForearmBracket_Bot", -0.124, -0.092))

    # 4. Bracket rivets (2 per bracket)
    for z_r in (+0.056, +0.036, -0.114):
        for dy in (-0.0115, +0.0115):
            if z_r == +0.036 and abs(dy) > 0:
                continue  # keep top strap junction clean; 2 crown rivets on top bracket + 2 on bottom
            steel_parts.append(build_rivet_at(
                f"BrkRivet_{z_r:.3f}_{dy:.3f}",
                Vector((TAB_REAR_X + 0.0005, STRAP_Y_CENTER + dy, z_r)),
                Vector((-1.0, 0.0, 0.0)),
                radius=0.0046, height=0.0036,
            ))

    # 5. 5 proud forged-steel rivets pinning the steel armor spine along the curved leather forearm arch!
    lat = Vector((0.0, 1.0, 0.0))
    for frac in (0.18, 0.34, 0.50, 0.66, 0.82):
        idx = int(round(frac * (n_pts - 1)))
        p = pts[idx]
        tang = (pts[min(n_pts - 1, idx + 1)] - pts[max(0, idx - 1)]).normalized()
        nrm = tang.cross(lat).normalized()
        if nrm.x > 0.0:
            nrm = -nrm
        steel_parts.append(build_rivet_at(
            f"SpineRivet_{idx}",
            p + nrm * 0.0056,
            nrm,
            radius=0.0044, height=0.0034,
        ))

    return steel_parts, leather_cuff


def assign_forged_steel_uvs(obj):
    """Map steel faces cleanly into tempered burnished steel (proud bevels/bolsters/spines/rivets)
    and darker hammered steel (flanks & mounting recesses) using seamless isotropic tri-planar UVs."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.verify()

    for f in bm.faces:
        c = f.calc_center_median()
        n = f.normal
        # Burnished steel contrast on proud rear-facing faces, bolsters, spine & rivets; darker steel on deep flanks
        is_burnish = (
            (n.x < -0.58)
            or (0.044 < abs(c.z) < 0.060 and abs(c.y) < 0.025)  # stepped guard bolster collars
            or (c.y > 0.13 and abs(c.y - STRAP_Y_CENTER) < 0.011 and c.x < 0.020)  # forearm steel spine
        )
        u0, u1, v0, v1 = STEEL_BURNISH_UV if is_burnish else STEEL_DARK_UV
        du, dv = u1 - u0, v1 - v0
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for l in f.loops:
            co = l.vert.co
            if ax >= ay and ax >= az:
                pu, pv = (co.y + 0.04) / 0.08, (co.z + 0.16) / 0.32
            elif ay >= ax and ay >= az:
                pu, pv = (co.x + 0.08) / 0.12, (co.z + 0.16) / 0.32
            else:
                pu, pv = (co.y + 0.04) / 0.08, (co.x + 0.08) / 0.12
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


def mark_sharp_by_angle(obj, angle_deg: float = 36.0):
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


def export_fbx(obj, path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(path),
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
    obj.select_set(False)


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
    scene.view_settings.exposure = 0.42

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

    add_area("RearKeyLight", (-0.95, 0.78, 0.85), (0.0, 0.04, 0.0), 185.0, 0.75, (1.0, 0.94, 0.86))
    add_area("RearFillLight", (-0.85, -0.95, 0.25), (0.0, 0.04, 0.0), 95.0, 1.1, (0.80, 0.89, 1.0))
    add_area("TopRimLight", (0.15, 0.40, 1.15), (0.0, 0.04, 0.0), 130.0, 0.80, (0.94, 0.96, 1.0))
    add_area("FrontKeyLight", (1.05, 0.75, 0.70), (0.05, 0.0, 0.0), 160.0, 0.85, (1.0, 0.95, 0.88))


def add_camera(name: str, loc, target, lens: float = 56.0):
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


def clean_mesh(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00012)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()


def main():
    clear_scene()
    mat_iron = build_iron_material("M_WoodenBuckler_GripIron")
    mat_leather = build_leather_material("M_WoodenBuckler_GripLeather")

    # === 1. Build core Grip-Only forged steel chassis (bridge + twin bolsters + 3-rivet armored plates) ===
    steel_grip = build_forged_steel_bridge()
    steel_grip.data.materials.append(mat_iron)

    core_steel_parts = [
        build_steel_bolster_collar("Bolster_Top", +0.0518),
        build_steel_bolster_collar("Bolster_Bot", -0.0518),
        build_armored_anchor_plate("AnchorPlate_Top", +1.0),
        build_armored_anchor_plate("AnchorPlate_Bot", -1.0),
    ]
    # 3 proud forged steel rivets per armored plate (6 total: crown + twin wings)
    for z_sign, tag in ((+1.0, "Top"), (-1.0, "Bot")):
        core_steel_parts.append(build_rivet_at(
            f"PlateRivet_{tag}_Crown", Vector((TAB_REAR_X - 0.0010, 0.0, z_sign * 0.1365)),
            Vector((-1.0, 0.0, 0.0)), radius=0.0056, height=0.0044))
        for y_s, ytag in ((-1.0, "L"), (+1.0, "R")):
            core_steel_parts.append(build_rivet_at(
                f"PlateRivet_{tag}_{ytag}", Vector((TAB_REAR_X - 0.0002, y_s * 0.0162, z_sign * 0.1145)),
                Vector((-1.0, 0.0, 0.0)), radius=0.0048, height=0.0038))

    for part in core_steel_parts:
        part.data.materials.append(mat_iron)
        apply_boolean(steel_grip, part, "UNION")
        bpy.data.objects.remove(part, do_unlink=True)

    clean_mesh(steel_grip)
    assign_forged_steel_uvs(steel_grip)

    # Central thick corded leather grip (Slot 1)
    leather_grip = build_corded_leather_grip()
    leather_grip.data.materials.append(mat_leather)
    clean_mesh(leather_grip)

    # Duplicate core steel + leather BEFORE adding forearm brace -> export Thrown GripOnly mesh!
    thrown_steel = steel_grip.copy()
    thrown_steel.data = steel_grip.data.copy()
    bpy.context.collection.objects.link(thrown_steel)
    thrown_leather = leather_grip.copy()
    thrown_leather.data = leather_grip.data.copy()
    bpy.context.collection.objects.link(thrown_leather)

    bpy.ops.object.select_all(action="DESELECT")
    thrown_steel.select_set(True)
    thrown_leather.select_set(True)
    bpy.context.view_layer.objects.active = thrown_steel
    bpy.ops.object.join()
    thrown_obj = thrown_steel
    thrown_obj.name = "SM_WoodenBuckler_GripOnly_ForgedSteel"
    thrown_obj.data.name = "SM_WoodenBuckler_GripOnly_ForgedSteel"
    mark_sharp_by_angle(thrown_obj, angle_deg=36.0)
    thrown_stats = mesh_stats(thrown_obj)
    export_fbx(thrown_obj, OUT_THROWN_FBX)
    bpy.data.objects.remove(thrown_obj, do_unlink=True)

    # === 2. Build Held variant (adds heavy steel-spined oiled leather forearm brace!) ===
    brace_steel_parts, brace_leather = build_forearm_brace_parts()
    brace_steel = brace_steel_parts[0]
    brace_steel.data.materials.append(mat_iron)
    for sp in brace_steel_parts[1:]:
        sp.data.materials.append(mat_iron)
        apply_boolean(brace_steel, sp, "UNION")
        bpy.data.objects.remove(sp, do_unlink=True)
    clean_mesh(brace_steel)
    assign_forged_steel_uvs(brace_steel)

    brace_leather.data.materials.append(mat_leather)
    clean_mesh(brace_leather)

    # Join steel_grip + brace_steel + leather_grip + brace_leather into final Held mesh (2 clean slots!)
    bpy.ops.object.select_all(action="DESELECT")
    for o in (steel_grip, brace_steel, leather_grip, brace_leather):
        o.select_set(True)
    bpy.context.view_layer.objects.active = steel_grip
    bpy.ops.object.join()
    held = steel_grip
    held.name = "SM_WoodenBuckler_GripStrap_ForgedSteel"
    held.data.name = "SM_WoodenBuckler_GripStrap_ForgedSteel"
    held.select_set(False)
    mark_sharp_by_angle(held, angle_deg=36.0)

    held_stats = mesh_stats(held)
    slot_names = [m.name for m in held.data.materials]
    export_fbx(held, OUT_HELD_FBX)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    meta = {
        "revision": "WoodenBucklerForgedSteelGrip20261206-V1",
        "part_id": "forged_steel_leather_grip",
        "slot": "grip_strap",
        "material_slots": slot_names,
        "held_fbx": str(OUT_HELD_FBX),
        "thrown_fbx": str(OUT_THROWN_FBX),
        "blend": str(OUT_BLEND),
        "held_mesh": held_stats,
        "thrown_mesh": thrown_stats,
        "grip_centerline_x_cm": round(GRIP_X * 100.0, 2),
        "forearm_brace_present_held": True,
        "forearm_brace_present_thrown": False,
    }
    OUT_META.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FORGED_STEEL_GRIP_V1_EXPORTED: {json.dumps(meta)}")

    # === 3. Transparent Hero Cold-Steel Medallion Icon Render ===
    setup_cycles_studio(transparent=True)
    bpy.context.scene.cycles.samples = 64
    icon_cam = add_camera("IconCamForgedSteel", (-0.50, 0.34, 0.14), (-0.012, 0.068, -0.005), lens=54.0)
    render_view(icon_cam, REVIEW_DIR / "icon_raw_grip_forged_steel.png", 1024, 1024)

    # === 4. Solo 4-View QA Renders ===
    bpy.context.scene.render.film_transparent = False
    bpy.context.scene.render.image_settings.color_mode = "RGB"
    bpy.context.scene.cycles.samples = 36
    solo_views = [
        ("solo_back", (-0.56, 0.07, 0.0), (0.0, 0.07, 0.0), 54.0),
        ("solo_34", (-0.44, 0.32, 0.12), (0.0, 0.065, 0.0), 54.0),
        ("solo_side", (0.00, 0.52, 0.0), (0.0, 0.06, 0.0), 54.0),
        ("solo_closeup", (-0.30, 0.14, 0.055), (0.008, 0.0, 0.045), 58.0),
    ]
    for vname, loc, tgt, lens in solo_views:
        cam = add_camera(vname, loc, tgt, lens)
        render_view(cam, REVIEW_DIR / f"_{vname}.png", 640, 640)

    # === 5. Full Assembled Buckler 6-View QA Renders ===
    wood = import_fbx_single(WOOD_BODY_FBX, "WoodBodyRef")
    rim = import_fbx_single(RIM_FBX, "RimRef")
    boss = import_fbx_single(FACTORY_BOSS_FBX, "BossFactoryRef")
    for o in (wood, rim, boss):
        o.data.materials.clear()
        o.data.materials.append(mat_iron)

    assembled_views = [
        ("asm_back", (-0.92, 0.0, 0.0), (0.02, 0.0, 0.0), 52.0),
        ("asm_back34", (-0.74, 0.48, 0.16), (0.02, 0.02, 0.0), 52.0),
        ("asm_side", (0.02, 0.92, 0.01), (0.02, 0.0, 0.0), 52.0),
        ("asm_closeup_back", (-0.42, 0.22, 0.05), (0.01, 0.055, 0.01), 54.0),
    ]
    for vname, loc, tgt, lens in assembled_views:
        cam = add_camera(vname, loc, tgt, lens)
        render_view(cam, REVIEW_DIR / f"_{vname}.png", 640, 640)

    # Tile 5: Front view WITH Openwork Lattice Boss to verify zero clipping & sturdy steel bolsters + corded leather peek!
    boss.hide_render = True
    lattice = import_fbx_single(LATTICE_BOSS_FBX, "BossLatticeRef")
    lattice.data.materials.clear()
    lattice.data.materials.append(mat_iron)
    cam_lat = add_camera("asm_front_lattice", (0.50, 0.22, 0.09), (0.06, 0.0, 0.0), 56.0)
    render_view(cam_lat, REVIEW_DIR / "_asm_front_lattice.png", 640, 640)
    bpy.data.objects.remove(lattice, do_unlink=True)
    boss.hide_render = False

    # Tile 6: 3-Way Rear Lineup (LEFT: Factory / CENTER: Lightweight Wrapped / RIGHT: Forged Steel Leather)
    # Camera at -X looking +X: +Y is viewer's LEFT, 0 is CENTER, -Y is viewer's RIGHT!
    for o in (held, wood, rim, boss):
        o.location = Vector((0.0, -0.58, 0.0))

    # Center: Lightweight Wrapped Grip (keep both its slots properly assigned!)
    wo_lw = import_fbx_single(WOOD_BODY_FBX, "WoodLw")
    ro_lw = import_fbx_single(RIM_FBX, "RimLw")
    bo_lw = import_fbx_single(FACTORY_BOSS_FBX, "BossLw")
    go_lw = import_fbx_single(LIGHTWEIGHT_GRIP_FBX, "GripLw")
    for o in (wo_lw, ro_lw, bo_lw):
        o.data.materials.clear()
        o.data.materials.append(mat_iron)
    for idx_m, m in enumerate(go_lw.data.materials):
        go_lw.data.materials[idx_m] = mat_leather if "Leather" in m.name else mat_iron

    # Left: Factory GripStrap
    wo_fa = import_fbx_single(WOOD_BODY_FBX, "WoodFac")
    ro_fa = import_fbx_single(RIM_FBX, "RimFac")
    bo_fa = import_fbx_single(FACTORY_BOSS_FBX, "BossFac")
    go_fa = import_fbx_single(FACTORY_GRIP_FBX, "GripFac")
    for o in (wo_fa, ro_fa, bo_fa, go_fa):
        o.data.materials.clear()
        o.data.materials.append(mat_iron)
        o.location = Vector((0.0, +0.58, 0.0))

    cam_cmp = add_camera("asm_compare", (-1.92, -0.46, 0.26), (0.02, 0.0, 0.0), 38.0)
    render_view(cam_cmp, REVIEW_DIR / "_asm_compare.png", 640, 640)
    print("FORGED_STEEL_GRIP_V1_RENDERS_DONE")


if __name__ == "__main__":
    main()
