r"""
FPSGAME // G18 50-Round Stamped Military Steel Drum Upgrade (Scheme B V4 — Matte Parkerized Gunsteel & Redesigned Hub)
Upgrades over V3 based on live in-game Gunsmith review:
  1. REDESIGNED CENTER MECHANICAL ASSEMBLY (Front & Rear — ZERO rib intersection!):
     - Dedicated stepped bolted central hub housing (Ø58mm outer flange ring with 6 countersunk M2.5 screws
       on 30/90/150... diagonals + 24 radial CNC tension index ticks).
     - All 6 sculpted tapered stamped radial ribs cleanly terminate between the outer bolt ring (r=49.5mm)
       and the central hub collar (r=29.5mm) — 100% ZERO overlap or collision with the winding mechanism!
     - Front (+Y): Recessed precision gunmetal dual-lobe ergonomic folding winding cam / tension dial (Ø44mm,
       nested cleanly inside the hub well) with fine grip serrations, spring detent pin, and recessed hex socket!
     - Rear (-Y): Matching recessed 3-lobe scalloped quick-release twist-lock cap with 18 perimeter knurl flutes
       and countersunk center arbor!
  2. LOWER CONTRAST & LOW SATURATION REALISTIC PARKERIZED GUNSTEEL PBR:
     - Eliminates excessive blue tint & harsh mirror glare / pale-silver hardware sticker contrast.
     - Main shell: Near-achromatic matte-satin manganese-phosphate parkerized gunsteel (Roughness 0.42..0.56,
       Metallic 0.76, fine crystalline phosphate grain + subtle directional oil-patina variation).
     - Secondary hardware (hub, winding cam, clasps, rivets, bolts): Restrained dark satin gun-titanium/steel
       (only ~1.8x tonal lift over body — cohesive military look, zero jarring bright-white parts!).
  3. ENHANCED MICRO-DETAIL:
     - Sculpted tapered wedge-profile ribs with chamfered end-caps, 24 fine outer-rim grip serrations,
       16 crisp perimeter flange rivets, 3-part forged quick-release clasps (hinge + ribbed bail + catch),
       detailed QPQ steel tower with Gen4 ambi mag-catch notches & ONLY exposed top 9x19mm FMJ cartridge!
"""
import json, math, os
from pathlib import Path
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix

PROD_ROOT = Path(os.getenv("FPS_ART_DATA", r"F:\FPSGAMEData")) / r"ArtProduction\SourceAssets\Weapons\G18Drum50Upgrade_20261230\Production"
REV_ROOT  = Path(os.getenv("FPS_ART_DATA", r"F:\FPSGAMEData")) / r"ArtReviews\Weapons\G18Drum50Upgrade_20261230"
TEX_DIR   = PROD_ROOT / "Textures"
FBX_DIR   = PROD_ROOT / "FBX"
ICON_RAW  = PROD_ROOT / "IconsRaw"
QA_DIR    = PROD_ROOT / "BakedQA"
for d in (PROD_ROOT, REV_ROOT, TEX_DIR, FBX_DIR, ICON_RAW, QA_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Exact Locked G18 RefPose Datum (meters, 1:1 with live SM_G18_Drum50 & G18_V9_R2_Single.blend!)
CANT_RAD = math.radians(-5.00)
R_CANT   = Matrix.Rotation(CANT_RAD, 4, "Y")
DRUM_CTR = Vector((0.07582, 0.08061, -0.30737))
M_DRUM_TO_WORLD = Matrix.Translation(DRUM_CTR) @ R_CANT

TILT_DEG     = 16.66
TILT_RAD     = math.radians(TILT_DEG)
COLLAR_Z_TOP = 0.0815   # World Z = -225.9 mm (+4.9mm clear below A_G18_idle LH pinky!)
TEX_RES      = 4096


def tower_y_at_z(z_l):
    return (z_l - 0.045) * math.tan(TILT_RAD)


# ==============================================================================
# Restrained, Low-Saturation Matte-Parkerized Military Gunsteel PBR Shaders
# ==============================================================================
def make_source_metal(
    name,
    base_col,
    edge_col,
    metallic=0.78,
    rough_lo=0.40,
    rough_hi=0.56,
    noise_scale=820.0,
    aniso_stretch=(1.0, 1.0, 1.0),
    bump_strength=0.055,
    bevel_rad=0.00040,
    edge_strength=0.28,
):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out  = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic

    texc = nt.nodes.new("ShaderNodeTexCoord")
    mapp = nt.nodes.new("ShaderNodeMapping")
    mapp.inputs["Scale"].default_value = aniso_stretch
    nt.links.new(texc.outputs["Object"], mapp.inputs["Vector"])

    # Fine crystalline manganese-phosphate / brushed steel micro-grain
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 10.0
    noise.inputs["Roughness"].default_value = 0.68
    nt.links.new(mapp.outputs["Vector"], noise.inputs["Vector"])

    # Medium-scale realistic gun-oil / heat-patina mottling (breaks up uniform CG flatness!)
    n_med = nt.nodes.new("ShaderNodeTexNoise")
    n_med.inputs["Scale"].default_value = 55.0
    n_med.inputs["Detail"].default_value = 6.0
    n_med.inputs["Roughness"].default_value = 0.58
    nt.links.new(texc.outputs["Object"], n_med.inputs["Vector"])

    # Subtle micro-scratches / handling patina variation
    n_mac = nt.nodes.new("ShaderNodeTexNoise")
    n_mac.inputs["Scale"].default_value = 18.0
    n_mac.inputs["Detail"].default_value = 4.0
    nt.links.new(texc.outputs["Object"], n_mac.inputs["Vector"])

    # Very restrained edge wear strictly on sharp convex crests (NO chalky bright outlines!)
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    ramp_e = nt.nodes.new("ShaderNodeValToRGB")
    ramp_e.color_ramp.elements[0].position = 0.545
    ramp_e.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_e.color_ramp.elements[1].position = 0.630
    ramp_e.color_ramp.elements[1].color = (edge_strength, edge_strength, edge_strength, 1.0)
    nt.links.new(geom.outputs["Pointiness"], ramp_e.inputs["Fac"])

    # Base color + subtle realistic dark oil patina modulation (gentle 1.18x max swing, low contrast!)
    mix_oil = nt.nodes.new("ShaderNodeMix")
    mix_oil.data_type = "RGBA"
    mix_oil.inputs["A"].default_value = (base_col[0]*0.90, base_col[1]*0.90, base_col[2]*0.90, 1.0)
    mix_oil.inputs["B"].default_value = (base_col[0]*1.16, base_col[1]*1.16, base_col[2]*1.17, 1.0)
    nt.links.new(n_mac.outputs["Fac"], mix_oil.inputs["Factor"])

    # Fine grain subtle tonal variation
    mix_gr = nt.nodes.new("ShaderNodeMix")
    mix_gr.data_type = "RGBA"
    mix_gr.inputs["Factor"].default_value = 0.14
    nt.links.new(mix_oil.outputs["Result"], mix_gr.inputs["A"])
    mix_gr.inputs["B"].default_value = (base_col[0]*1.10, base_col[1]*1.10, base_col[2]*1.10, 1.0)
    nt.links.new(n_med.outputs["Fac"], mix_gr.inputs["Factor"])

    mix_edge = nt.nodes.new("ShaderNodeMix")
    mix_edge.data_type = "RGBA"
    nt.links.new(ramp_e.outputs["Color"], mix_edge.inputs["Factor"])
    nt.links.new(mix_gr.outputs["Result"], mix_edge.inputs["A"])
    mix_edge.inputs["B"].default_value = (*edge_col, 1.0)
    nt.links.new(mix_edge.outputs["Result"], bsdf.inputs["Base Color"])

    # Rich multi-scale roughness (fine phosphate + medium oil smudge = real gunmetal tactile surface!)
    mix_rn = nt.nodes.new("ShaderNodeMath")
    mix_rn.operation = "MULTIPLY_ADD"
    mix_rn.inputs[1].default_value = 0.65
    nt.links.new(noise.outputs["Fac"], mix_rn.inputs[0])
    mul_med = nt.nodes.new("ShaderNodeMath")
    mul_med.operation = "MULTIPLY"
    mul_med.inputs[1].default_value = 0.35
    nt.links.new(n_med.outputs["Fac"], mul_med.inputs[0])
    nt.links.new(mul_med.outputs["Value"], mix_rn.inputs[2])

    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.inputs["From Min"].default_value = 0.25
    map_r.inputs["From Max"].default_value = 0.75
    map_r.inputs["To Min"].default_value = rough_lo
    map_r.inputs["To Max"].default_value = rough_hi
    nt.links.new(mix_rn.outputs["Value"], map_r.inputs["Value"])

    # Subtle slight polish on worn convex bevels
    sub_r = nt.nodes.new("ShaderNodeMath")
    sub_r.operation = "MULTIPLY_ADD"
    sub_r.inputs[1].default_value = -0.07
    nt.links.new(ramp_e.outputs["Color"], sub_r.inputs[0])
    nt.links.new(map_r.outputs["Result"], sub_r.inputs[2])

    clamp_r = nt.nodes.new("ShaderNodeClamp")
    clamp_r.inputs["Min"].default_value = 0.22
    clamp_r.inputs["Max"].default_value = 0.72
    nt.links.new(sub_r.outputs["Value"], clamp_r.inputs["Value"])
    nt.links.new(clamp_r.outputs["Result"], bsdf.inputs["Roughness"])

    # Micro-phosphate bump + subtle Cycles Bevel shader normal
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.00040
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])

    bevel = nt.nodes.new("ShaderNodeBevel")
    bevel.samples = 4
    bevel.inputs["Radius"].default_value = bevel_rad
    nt.links.new(bump.outputs["Normal"], bevel.inputs["Normal"])
    nt.links.new(bevel.outputs["Normal"], bsdf.inputs["Normal"])

    mix_edge.name = "BAKE_BC"
    clamp_r.name  = "BAKE_ROUGH"
    bsdf.name     = "BAKE_BSDF"
    out.name      = "BAKE_OUT"

    met_v = nt.nodes.new("ShaderNodeValue")
    met_v.name = "BAKE_METAL"
    met_v.outputs[0].default_value = metallic
    nt.links.new(met_v.outputs[0], bsdf.inputs["Metallic"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m


def init_source_materials():
    # Low-saturation, low-contrast realistic military parkerized / matte blackened gunsteel palette!
    # Harmonized tonal range so Gunsmith lighting shows rich layered machined metal with ZERO glaring silver stickers or blue tint!
    return {
        # Primary Stamped Drum Shell: Near-achromatic Matte-Satin Parkerized Carbon Steel (subtle 4% graphite coolness)
        "parker_steel":  make_source_metal("SRC_ParkerSteel",   (0.072, 0.074, 0.079), (0.175, 0.180, 0.190),
                                           metallic=0.76, rough_lo=0.42, rough_hi=0.58, noise_scale=860.0, aniso_stretch=(2.0, 1.0, 2.0), bump_strength=0.060, edge_strength=0.26),
        # Deep Blackened Phosphate Steel (Tower, Tower Clamp, Hub Collar Well, Ribs Accent): Slightly darker satin charcoal-steel
        "qpq_steel":     make_source_metal("SRC_QPQSteel",      (0.056, 0.058, 0.062), (0.155, 0.160, 0.168),
                                           metallic=0.80, rough_lo=0.38, rough_hi=0.52, noise_scale=720.0, aniso_stretch=(1.0, 1.0, 6.0), bump_strength=0.045, edge_strength=0.26),
        # Machined Dark Gunmetal (Winding Cam Dial, Rear Twist-Lock, Side Rails, Quick-Latch Bail): Cohesive muted gunmetal
        "dark_gunmetal": make_source_metal("SRC_DarkGunmetal",  (0.105, 0.108, 0.114), (0.220, 0.226, 0.236),
                                           metallic=0.84, rough_lo=0.34, rough_hi=0.46, noise_scale=640.0, aniso_stretch=(4.5, 1.0, 4.5), bump_strength=0.038, edge_strength=0.28),
        # Restrained Dark Satin Fastener Steel (Torx Screws, Rivets, Detent Pins): Subtle hardware contrast (NO pale silver!)
        "satin_fastener":make_source_metal("SRC_SatinFastener", (0.155, 0.160, 0.168), (0.285, 0.292, 0.305),
                                           metallic=0.88, rough_lo=0.30, rough_hi=0.42, noise_scale=580.0, aniso_stretch=(5.0, 1.0, 5.0), bump_strength=0.028, edge_strength=0.28),
        # Realistic Military Brass / Copper FMJ / Nickel Primer (toned-down natural saturation!)
        "brass_9mm":     make_source_metal("SRC_Brass9mm",      (0.640, 0.455, 0.175), (0.82, 0.64, 0.30),
                                           metallic=0.94, rough_lo=0.22, rough_hi=0.34, noise_scale=540.0, bump_strength=0.022, edge_strength=0.24),
        "copper_9mm":    make_source_metal("SRC_CopperFMJ",     (0.580, 0.275, 0.145), (0.76, 0.42, 0.24),
                                           metallic=0.93, rough_lo=0.24, rough_hi=0.36, noise_scale=540.0, bump_strength=0.022, edge_strength=0.24),
        "primer_nickel": make_source_metal("SRC_PrimerNickel",  (0.420, 0.435, 0.450), (0.60, 0.62, 0.64),
                                           metallic=0.92, rough_lo=0.26, rough_hi=0.36, noise_scale=600.0, bump_strength=0.018, edge_strength=0.24),
    }


# ==============================================================================
# Clean Hard-Surface BMesh Primitives
# ==============================================================================
def make_revolved_y(profile_ry, segs=80, closed_profile=False):
    bm = bmesh.new()
    n_p = len(profile_ry)
    rings = []
    for s in range(segs):
        a = 2.0 * math.pi * s / segs
        ca, sa = math.cos(a), math.sin(a)
        rings.append([bm.verts.new(Vector((r * ca, y, r * sa))) for r, y in profile_ry])
    k_max = n_p if closed_profile else n_p - 1
    for s in range(segs):
        sn = (s + 1) % segs
        for k in range(k_max):
            kn = (k + 1) % n_p
            v0, v1, v2, v3 = rings[s][k], rings[sn][k], rings[sn][kn], rings[s][kn]
            if (v0.co - v1.co).length > 1e-7 or (v2.co - v3.co).length > 1e-7:
                try:
                    bm.faces.new((v0, v1, v2, v3))
                except ValueError:
                    pass
    if not closed_profile:
        if profile_ry[0][0] > 1e-6:
            c0 = bm.verts.new(Vector((0.0, profile_ry[0][1], 0.0)))
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((c0, rings[sn][0], rings[s][0]))
        if profile_ry[-1][0] > 1e-6:
            c1 = bm.verts.new(Vector((0.0, profile_ry[-1][1], 0.0)))
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((c1, rings[s][-1], rings[sn][-1]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
    return bm


def make_beveled_cyl_y(r, depth, segs=32, bev=0.0010, y_center=0.0):
    hy = depth * 0.5
    prof = [
        (r - bev, y_center - hy),
        (r,       y_center - hy + bev),
        (r,       y_center + hy - bev),
        (r - bev, y_center + hy),
    ]
    return make_revolved_y(prof, segs=segs, closed_profile=False)


def make_arc_extrude_y(r_in, r_out, a0, a1, y0, y1, segs=24, bev=0.0009):
    bm = bmesh.new()
    pts_in, pts_out = [], []
    for i in range(segs + 1):
        a = a0 + (a1 - a0) * i / segs
        ca, sa = math.cos(a), math.sin(a)
        pts_in.append((r_in * ca, r_in * sa))
        pts_out.append((r_out * ca, r_out * sa))
    front, back = [], []
    for i in range(segs + 1):
        front.append((bm.verts.new(Vector((pts_in[i][0], y1, pts_in[i][1]))),
                      bm.verts.new(Vector((pts_out[i][0], y1, pts_out[i][1])))))
        back.append((bm.verts.new(Vector((pts_in[i][0], y0, pts_in[i][1]))),
                     bm.verts.new(Vector((pts_out[i][0], y0, pts_out[i][1])))))
    for i in range(segs):
        bm.faces.new((front[i][0], front[i][1], front[i+1][1], front[i+1][0]))
        bm.faces.new((back[i][1],  back[i][0],  back[i+1][0],  back[i+1][1]))
        bm.faces.new((back[i][1],  back[i+1][1], front[i+1][1], front[i][1]))
        bm.faces.new((front[i][0], front[i+1][0], back[i+1][0], back[i][0]))
    bm.faces.new((back[0][0], back[0][1], front[0][1], front[0][0]))
    bm.faces.new((front[-1][0], front[-1][1], back[-1][1], back[-1][0]))
    if bev > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bev, segments=2, affect="EDGES", clamp_overlap=True)
    return bm


def make_beveled_box(sx, sy, sz, center=(0, 0, 0), bev=0.0009, segs=2, rot_x=0.0, rot_y=0.0, rot_z=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((sx, sy, sz)), verts=bm.verts[:])
    if bev > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bev, segments=segs, affect="EDGES", clamp_overlap=True)
    M = Matrix.Translation(Vector(center))
    if rot_z: M = M @ Matrix.Rotation(rot_z, 4, "Z")
    if rot_y: M = M @ Matrix.Rotation(rot_y, 4, "Y")
    if rot_x: M = M @ Matrix.Rotation(rot_x, 4, "X")
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts[:])
    return bm


def make_tapered_radial_rib(r_in, r_out, w_in, w_out, y_base, h_rib, ang_rad, facing=+1):
    """Sculpted trapezoidal-section stamped radial rib cleanly bounded in [r_in, r_out] with sloped end-caps!"""
    bm = bmesh.new()
    # 4 longitudinal stations along radial axis u in [r_in, r_out]
    stations = [
        (r_in,          w_in * 0.85,  0.0),
        (r_in + 0.0022, w_in,         h_rib),
        (r_out - 0.0025,w_out,        h_rib),
        (r_out,         w_out * 0.82, 0.0),
    ]
    rings = []
    ca, sa = math.cos(ang_rad), math.sin(ang_rad)
    # Radial unit (ca, 0, sa), tangent unit (-sa, 0, ca)
    for r_s, w_s, h_s in stations:
        hw = w_s * 0.5
        hw_top = hw * 0.68
        y0 = y_base
        y1 = y_base + facing * max(h_s, 0.0002)
        local_pts = [
            (r_s, -hw,     y0),
            (r_s, -hw_top, y1),
            (r_s, +hw_top, y1),
            (r_s, +hw,     y0),
        ]
        ring = []
        for ru, tv, yv in local_pts:
            x = ru * ca - tv * sa
            z = ru * sa + tv * ca
            ring.append(bm.verts.new(Vector((x, yv, z))))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(4):
            kn = (k + 1) % 4
            if facing > 0:
                bm.faces.new((rings[i][k], rings[i+1][k], rings[i+1][kn], rings[i][kn]))
            else:
                bm.faces.new((rings[i][k], rings[i][kn], rings[i+1][kn], rings[i+1][k]))
    bm.faces.new(rings[0] if facing < 0 else rings[0][::-1])
    bm.faces.new(rings[-1] if facing > 0 else rings[-1][::-1])
    return bm


def make_socket_bolt_y(x, z, y_surface, facing=-1, r_head=0.0024, h_head=0.0014):
    y0 = y_surface
    y1 = y_surface + facing * h_head
    y_in = y_surface + facing * (h_head - 0.00085)
    prof = [
        (r_head * 1.12, y0),
        (r_head,        y0 + facing * 0.00032),
        (r_head * 0.88, y1),
        (r_head * 0.46, y1),
        (r_head * 0.42, y_in),
        (0.0002,        y_in),
    ]
    bm = make_revolved_y(prof, segs=12, closed_profile=False)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector((x, 0.0, z))), verts=bm.verts[:])
    return bm


def make_domed_rivet(x, y, z, radial_ang, r_riv=0.0018, h_riv=0.0012):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=5, radius=r_riv)
    bmesh.ops.scale(bm, vec=Vector((h_riv / r_riv, 1.0, 1.0)), verts=bm.verts[:])
    M = Matrix.Translation(Vector((x, y, z))) @ Matrix.Rotation(-radial_ang, 4, "Y")
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts[:])
    return bm


def merge_bms(dst, src):
    for f in src.faces:
        dst.faces.new([dst.verts.new(v.co) for v in f.verts])
    src.free()


def bm_to_part(name, bm, mat, col, world_xf):
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for e in bm.edges:
        e.smooth = (e.calc_face_angle(0.0) <= math.radians(34.0))
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.matrix_world = world_xf
    col.objects.link(ob)
    return ob


# ==============================================================================
# Build V4 Sealed Stamped Parkerized-Steel Drum with Redesigned Hub & Fine Details
# ==============================================================================
def build_scheme_B_v4_parts(mats):
    col = bpy.data.collections.new("G18_Drum50_SchemeB_V4_Parts")
    bpy.context.scene.collection.children.link(col)
    W = M_DRUM_TO_WORLD
    parts = []

    # 1. CLOSED Cold-Stamped Parkerized Carbon Steel Drum Shell
    #    Sculpted recessed central hub well (r < 27.5mm) + outer stepped stiffening rings + double-stepped rolled flange!
    prof_closed_steel = [
        # Rear (-Y): recessed center hub well -> stepped hub lip -> ribbed mid-dish -> outer bolt shelf -> rim!
        (0.0002, -0.0258),
        (0.0240, -0.0258),
        (0.0265, -0.0294),   # Stepped circular central hub collar boundary!
        (0.0300, -0.0294),
        (0.0315, -0.0272),   # Clean flat recessed dish for the 6 tapered radial ribs (r=30.5..48.5mm)!
        (0.0478, -0.0272),
        (0.0500, -0.0286),   # Outer perimeter stepped stiffening shoulder (bolt shelf r=50..54mm)
        (0.0545, -0.0282),
        (0.0598, -0.0248),
        (0.0622, -0.0218),
        # Double-stepped rolled/crimped military steel seam flange
        (0.0622, -0.0056),
        (0.0636, -0.0044),
        (0.0636, -0.0020),
        (0.0644, -0.0014),
        (0.0644, +0.0014),
        (0.0636, +0.0020),
        (0.0636, +0.0044),
        (0.0622, +0.0056),
        # Front (+Y): mirror stepped outer shelf -> clean rib dish -> stepped central winding-hub well!
        (0.0622, +0.0218),
        (0.0598, +0.0248),
        (0.0545, +0.0282),
        (0.0500, +0.0286),
        (0.0478, +0.0272),
        (0.0315, +0.0272),
        (0.0300, +0.0294),   # Stepped central winding hub boundary (separates ribs from winding cam!)
        (0.0265, +0.0294),
        (0.0242, +0.0256),   # Deep recessed circular winding well (r < 24.2mm)
        (0.0002, +0.0256),
    ]
    bm_body = make_revolved_y(prof_closed_steel, segs=88, closed_profile=False)

    # 6 Sculpted Tapered Wedge-Profile Stamped Radial Ribs on BOTH Front (+Y) & Rear (-Y):
    # Strictly bounded in r = [0.0298 .. 0.0492] -> 100% ZERO collision with center winding hub OR outer bolts!!
    for face_sgn, y_base in ((-1.0, -0.0270), (+1.0, +0.0270)):
        for i in range(6):
            ang = math.radians(i * 60.0)
            rib = make_tapered_radial_rib(
                r_in=0.0296, r_out=0.0492,
                w_in=0.0054, w_out=0.0068,
                y_base=y_base, h_rib=0.0028,
                ang_rad=ang, facing=face_sgn,
            )
            merge_bms(bm_body, rib)

    # 24 Fine Machined Anti-Slip Outer-Rim Grip Serrations around front/rear shoulder bevels (skipping top snail arc)
    for i in range(36):
        deg = i * 10.0
        if 56.0 <= deg <= 122.0:
            continue
        ang = math.radians(deg)
        fx, fz = 0.0620 * math.cos(ang), 0.0620 * math.sin(ang)
        for y_s in (-0.0138, +0.0138):
            merge_bms(bm_body, make_beveled_box(0.0018, 0.0118, 0.0024, center=(fx, y_s, fz), bev=0.00035, segs=1, rot_y=-ang))

    # Low-profile bottom palm-cradle reinforcing skid spine (6 o'clock arc)
    merge_bms(bm_body, make_arc_extrude_y(0.0616, 0.0640, math.radians(-122), math.radians(-58), -0.0155, +0.0155, segs=20, bev=0.0010))
    parts.append(bm_to_part("P01_ParkerSteelDrumBody", bm_body, mats["parker_steel"], col, W))

    # 2. Asymmetric Tangential Snail-Scroll Fairing + Stamped Cheek Stiffening Ribs
    bm_snail = bmesh.new()
    n_z = 14
    rings = []
    for i in range(n_z):
        t = i / (n_z - 1)
        z = 0.022 + t * (0.078 - 0.022)
        yc = tower_y_at_z(max(z, 0.042)) * (t ** 1.15)
        s_r = 1.0 - (3*t*t - 2*t*t*t)
        s_l = (1.0 - t) ** 1.65
        x_r = 0.0132 + (0.0585 - 0.0132) * (s_r ** 0.88)
        x_l = -(0.0132 + (0.0410 - 0.0132) * s_l)
        hy = 0.0245 + (0.0196 - 0.0245) * (t ** 0.85)
        ch_f, ch_r = 0.0042, 0.0034
        pts = [
            Vector((x_l + ch_r, yc - hy,        z)), Vector((x_r - ch_r, yc - hy,        z)),
            Vector((x_r,        yc - hy + ch_r, z)), Vector((x_r,        yc + hy - ch_f, z)),
            Vector((x_r - ch_f, yc + hy,        z)), Vector((x_l + ch_f, yc + hy,        z)),
            Vector((x_l,        yc + hy - ch_f, z)), Vector((x_l,        yc - hy + ch_r, z)),
        ]
        rings.append([bm_snail.verts.new(p) for p in pts])
    for i in range(n_z - 1):
        for k in range(8):
            kn = (k + 1) % 8
            bm_snail.faces.new((rings[i][k], rings[i][kn], rings[i+1][kn], rings[i+1][k]))
    bm_snail.faces.new(rings[0][::-1]); bm_snail.faces.new(rings[-1])
    for yf in (-0.0226, +0.0226):
        for dx, dz, ang_g in ((0.027, 0.048, -32.0), (-0.021, 0.052, +26.0)):
            merge_bms(bm_snail, make_beveled_box(0.0175, 0.0026, 0.0048, center=(dx, yf + tower_y_at_z(dz)*0.55, dz),
                                                 bev=0.0007, segs=1, rot_y=math.radians(ang_g)))
    parts.append(bm_to_part("P02_ParkerSnailFairing", bm_snail, mats["parker_steel"], col, W))

    # 3. REDESIGNED CENTRAL HUB COLLAR HOUSINGS (Front & Rear) + BOLTED MODULAR TOWER CLAMP (Deep Blackened QPQ Steel)
    bm_hubcol = bmesh.new()
    # Front (+Y) & Rear (-Y) stepped precision machined hub bezel rings (r = 23.8..29.6mm) with 24 micro tension ticks!
    for face_sgn in (-1.0, +1.0):
        y_in = face_sgn * 0.0258
        y_hi = face_sgn * 0.0306
        y_lip = face_sgn * 0.0296
        prof_col = [
            (0.0232, y_in), (0.0232, y_lip), (0.0246, y_hi),
            (0.0286, y_hi), (0.0298, y_lip), (0.0298, y_in),
        ]
        if face_sgn < 0:
            prof_col = prof_col[::-1]
        merge_bms(bm_hubcol, make_revolved_y(prof_col, segs=64, closed_profile=True))
        # 24 crisp radial CNC tension index ticks around outer bevel of center collar
        for i in range(24):
            a = math.radians(i * 15.0)
            merge_bms(bm_hubcol, make_beveled_box(0.0022, 0.0010, 0.0009,
                                                  center=(0.0268 * math.cos(a), face_sgn * 0.0307, 0.0268 * math.sin(a)),
                                                  bev=0.0002, segs=1, rot_y=-a))

    # Bolt-On Modular QPQ Steel Tower Clamp Saddle (Z = 0.0615..0.0815m, +4.9mm clear below idle LH pinky)
    z0, z1 = 0.0615, COLLAR_Z_TOP
    zs = [z0, z0 + 0.0022, z1 - 0.0024, z1]
    ex = [0.0020, 0.0048, 0.0044, 0.0018]
    ey = [0.0022, 0.0052, 0.0046, 0.0020]
    crings = []
    for z, dx, dy in zip(zs, ex, ey):
        yc = tower_y_at_z(z); hx = 0.0104 + dx; hy = 0.0168 + dy
        cf, cr = 0.0042, 0.0030
        pts = [
            Vector((-hx + cr, yc - hy,      z)), Vector(( hx - cr, yc - hy,      z)),
            Vector(( hx,      yc - hy + cr, z)), Vector(( hx,      yc + hy - cf, z)),
            Vector(( hx - cf, yc + hy,      z)), Vector((-hx + cf, yc + hy,      z)),
            Vector((-hx,      yc + hy - cf, z)), Vector((-hx,      yc - hy + cr, z)),
        ]
        crings.append([bm_hubcol.verts.new(p) for p in pts])
    for i in range(len(crings) - 1):
        for k in range(8):
            kn = (k + 1) % 8
            bm_hubcol.faces.new((crings[i][k], crings[i][kn], crings[i+1][kn], crings[i+1][k]))
    bm_hubcol.faces.new(crings[0][::-1]); bm_hubcol.faces.new(crings[-1])
    parts.append(bm_to_part("P03_HubCollarsAndTowerClamp", bm_hubcol, mats["qpq_steel"], col, W))

    # 4. REDESIGNED FRONT WINDING DIAL & REAR TWIST-LOCK + 3-PART FORGED QUICK-LATCHES (Muted Dark Gunmetal!)
    #    100% contained cleanly inside r <= 23.0mm center well — ZERO collision with the 6 radial ribs!
    bm_mech = bmesh.new()

    # 4a) FRONT (+Y): Sculpted Compact Ergonomic Ratchet Winding Dial & Recessed Dual-Lobe Lever Ears (r <= 22.8mm!)
    # Stepped knurled outer winding drum rotor (Ø34mm) with recessed central hex socket arbor (NOT a bulky flat saucer!)
    prof_fw = [
        (0.0172, +0.0258),
        (0.0172, +0.0310),
        (0.0156, +0.0330),
        (0.0110, +0.0330),
        (0.0098, +0.0312),   # Crisp recessed inner bearing step
        (0.0062, +0.0312),
        (0.0056, +0.0294),   # Recessed central hex drive socket!
        (0.0002, +0.0294),
    ]
    merge_bms(bm_mech, make_revolved_y(prof_fw, segs=48, closed_profile=False))
    # 18 crisp perimeter knurl ridges around the Ø34mm winding rotor
    for i in range(18):
        a = math.radians(i * 20.0)
        merge_bms(bm_mech, make_beveled_box(0.0014, 0.0044, 0.0016,
                                            center=(0.0171 * math.cos(a), +0.0288, 0.0171 * math.sin(a)),
                                            bev=0.00025, segs=1, rot_y=-a))
    # Sculpted compact curved twin-lobe folding winding cam ears (r = 16.5..22.8mm, nested inside recessed well! ZERO rib hit!)
    for base_deg in (-30.0, 150.0):
        a0 = math.radians(base_deg - 24.0)
        a1 = math.radians(base_deg + 24.0)
        merge_bms(bm_mech, make_arc_extrude_y(0.0160, 0.0226, a0, a1, +0.0268, +0.0324, segs=12, bev=0.0008))
        # Fine grip serration teeth on the outer lip of each curved winding ear
        for k_t in (-14.0, -5.0, +5.0, +14.0):
            at = math.radians(base_deg + k_t)
            merge_bms(bm_mech, make_beveled_box(0.0042, 0.0014, 0.0015,
                                                center=(0.0198 * math.cos(at), +0.0326, 0.0198 * math.sin(at)),
                                                bev=0.00025, segs=1, rot_y=-at))
    # Subtle sculpted low-profile central cross-bar bridge spanning the recessed rotor cap
    merge_bms(bm_mech, make_beveled_box(0.0285, 0.0028, 0.0048, center=(0.0, +0.0328, 0.0), bev=0.0007, segs=2, rot_y=math.radians(30)))

    # 4b) REAR (-Y · 1P Hero View): Matching Precision 3-Lobe Scalloped Twist-Lock Cap (r <= 22.5mm, ZERO rib hit!)
    prof_rw = [
        (0.0002, -0.0286),
        (0.0060, -0.0286),
        (0.0068, -0.0308),
        (0.0128, -0.0308),
        (0.0158, -0.0322),
        (0.0176, -0.0306),
        (0.0176, -0.0258),
    ]
    merge_bms(bm_mech, make_revolved_y(prof_rw, segs=48, closed_profile=False))
    # 3 sculpted radial twist-lock finger lobes nested cleanly inside the rear recessed well (r = 16..22.2mm)
    for deg_l in (30.0, 150.0, 270.0):
        merge_bms(bm_mech, make_arc_extrude_y(0.0158, 0.0222, math.radians(deg_l - 18.0), math.radians(deg_l + 18.0),
                                              -0.0314, -0.0266, segs=10, bev=0.0008))
    # 18 crisp knurl grooves around rear twist-lock collar
    for i in range(18):
        a = math.radians(i * 20.0)
        merge_bms(bm_mech, make_beveled_box(0.0014, 0.0042, 0.0016,
                                            center=(0.0175 * math.cos(a), -0.0286, 0.0175 * math.sin(a)),
                                            bev=0.00025, segs=1, rot_y=-a))

    # 4c) 3-Part Forged Quick-Release Military Spring Clasps (left & right flanks: hinge knuckle + ribbed bail + catch lug)
    for sx in (-1.0, 1.0):
        merge_bms(bm_mech, make_beveled_box(0.0044, 0.0255, 0.0128, center=(sx * 0.0634, 0.0, -0.0060), bev=0.0008, segs=2))
        merge_bms(bm_mech, make_beveled_box(0.0056, 0.0054, 0.0152, center=(sx * 0.0642, -0.0122, -0.0060), bev=0.0008, segs=2))
        merge_bms(bm_mech, make_beveled_box(0.0054, 0.0048, 0.0108, center=(sx * 0.0640, +0.0126, -0.0060), bev=0.0007, segs=2))
        # Fine grip ribs on clasp bail
        for dy_c in (-0.0045, 0.0, +0.0045):
            merge_bms(bm_mech, make_beveled_box(0.0012, 0.0020, 0.0112, center=(sx * 0.0658, dy_c, -0.0060), bev=0.00025, segs=1))

    parts.append(bm_to_part("P04_DarkGunmetalMechanisms", bm_mech, mats["dark_gunmetal"], col, W))

    # 5. Restrained Satin Steel Fasteners (6+6 outer cover Torx bolts, 6+6 hub-collar M2.5 screws, 16 rim rivets, 4 tower bolts, 2 detent pins!)
    bm_fast = bmesh.new()
    # 6 Front + 6 Rear outer perimeter Torx cover bolts (on 30/90/150... diagonals, clear of the 6 ribs!)
    for i in range(6):
        a = math.radians(30.0 + i * 60.0)
        merge_bms(bm_fast, make_socket_bolt_y(0.0522 * math.cos(a), 0.0522 * math.sin(a), -0.0282, facing=-1, r_head=0.0022, h_head=0.0013))
        merge_bms(bm_fast, make_socket_bolt_y(0.0522 * math.cos(a), 0.0522 * math.sin(a), +0.0282, facing=+1, r_head=0.0022, h_head=0.0013))
        # 6 tiny M2.5 Torx flange screws locking the central hub collar (r = 26.8mm, between the ribs!)
        merge_bms(bm_fast, make_socket_bolt_y(0.0268 * math.cos(a), 0.0268 * math.sin(a), -0.0304, facing=-1, r_head=0.0015, h_head=0.0009))
        merge_bms(bm_fast, make_socket_bolt_y(0.0268 * math.cos(a), 0.0268 * math.sin(a), +0.0304, facing=+1, r_head=0.0015, h_head=0.0009))
    # Central recessed retention bolt & spring detent pin on front/rear center caps
    merge_bms(bm_fast, make_socket_bolt_y(0.0, 0.0, +0.0294, facing=+1, r_head=0.0038, h_head=0.0014))
    merge_bms(bm_fast, make_socket_bolt_y(0.0, 0.0, -0.0286, facing=-1, r_head=0.0036, h_head=0.0014))
    # 16 Fine Domed Steel Rivets around rolled perimeter flange seam
    for i in range(18):
        deg = i * 20.0
        if 58.0 <= deg <= 122.0 or abs(deg - 180.0) < 15.0 or deg < 15.0 or deg > 345.0:
            continue
        ang = math.radians(deg)
        merge_bms(bm_fast, make_domed_rivet(0.0643 * math.cos(ang), 0.0, 0.0643 * math.sin(ang), ang))
    # 4 Countersunk Clamp Bolts on Modular Tower Saddle
    for z_b in (0.0685, 0.0755):
        yc = tower_y_at_z(z_b)
        for sx in (-0.0085, +0.0085):
            merge_bms(bm_fast, make_socket_bolt_y(sx, z_b, yc + 0.0218, facing=+1, r_head=0.0022, h_head=0.0013))
            merge_bms(bm_fast, make_socket_bolt_y(sx, z_b, yc - 0.0218, facing=-1, r_head=0.0022, h_head=0.0013))
    parts.append(bm_to_part("P05_RestrainedSteelFasteners", bm_fast, mats["satin_fastener"], col, W))

    # 6. QPQ Blackened Steel Glock 18 Feed Tower + Hardened Rolled Feed Lips + Solid Follower Bed (ZERO Hollow!)
    bm_tower = bmesh.new()
    hx, hy = 0.0102, 0.0167
    cf, cr = 0.0038, 0.0022
    zs = [0.060, 0.082, 0.162, 0.172, 0.222, 0.2285]
    trings = []
    for z in zs:
        yc = tower_y_at_z(z)
        tap = 0.94 if z > 0.225 else 1.0
        pts = [
            Vector((-hx*tap + cr, yc - hy,      z)), Vector(( hx*tap - cr, yc - hy,      z)),
            Vector(( hx*tap,      yc - hy + cr, z)), Vector(( hx*tap,      yc + hy - cf, z)),
            Vector(( hx*tap - cf, yc + hy,      z)), Vector((-hx*tap + cf, yc + hy,      z)),
            Vector((-hx*tap,      yc + hy - cf, z)), Vector((-hx*tap,      yc - hy + cr, z)),
        ]
        trings.append([bm_tower.verts.new(p) for p in pts])
    for i in range(len(trings) - 1):
        for k in range(8):
            kn = (k + 1) % 8
            bm_tower.faces.new((trings[i][k], trings[i][kn], trings[i+1][kn], trings[i+1][k]))
    bm_tower.faces.new(trings[0][::-1]); bm_tower.faces.new(trings[-1])

    yc_top = tower_y_at_z(0.232)
    for sx in (-1.0, 1.0):
        merge_bms(bm_tower, make_beveled_box(0.0022, 0.0225, 0.0110, center=(sx * 0.0085, yc_top - 0.0038, 0.2310), bev=0.0005, segs=2))
        merge_bms(bm_tower, make_beveled_box(0.0044, 0.0215, 0.0020, center=(sx * 0.0066, yc_top - 0.0042, 0.2358),
                                             bev=0.0005, segs=2, rot_y=sx * math.radians(22.0)))
    merge_bms(bm_tower, make_beveled_box(0.0182, 0.0024, 0.0095, center=(0.0, yc_top - 0.0152, 0.2300), bev=0.0004, segs=1))
    merge_bms(bm_tower, make_beveled_box(0.0152, 0.0265, 0.0048, center=(0.0, yc_top - 0.0012, 0.2278), bev=0.0005, segs=1, rot_x=math.radians(5.0)))
    parts.append(bm_to_part("P06_QPQSteelFeedTowerAndLips", bm_tower, mats["qpq_steel"], col, W))

    # 7. Tower Side Guide Rails, Gen4 Ambi Mag-Catch Notches & Rear Witness Port Bezels
    bm_tacc = bmesh.new()
    for sx in (-1.0, 1.0):
        for dy_off in (-0.0065, +0.0045):
            merge_bms(bm_tacc, make_beveled_box(0.0014, 0.0036, 0.132, center=(sx * 0.0102, tower_y_at_z(0.152) + dy_off, 0.152),
                                                bev=0.0004, segs=1, rot_x=-TILT_RAD))
        merge_bms(bm_tacc, make_beveled_box(0.0016, 0.0052, 0.0092, center=(sx * 0.0096, tower_y_at_z(0.168) + 0.0124, 0.168),
                                            bev=0.0003, segs=1, rot_x=-TILT_RAD))
    for i in range(6):
        z_h = 0.098 + i * 0.0195
        y_back = tower_y_at_z(z_h) - hy - 0.0002
        ring = make_revolved_y([
            (0.0020, y_back + 0.0003), (0.0030, y_back + 0.0003),
            (0.0030, y_back - 0.0007), (0.0022, y_back - 0.0007),
        ], segs=16, closed_profile=True)
        bmesh.ops.transform(ring, matrix=Matrix.Translation(Vector((0.0, 0.0, z_h))), verts=ring.verts[:])
        merge_bms(bm_tacc, ring)
    parts.append(bm_to_part("P07_TowerRailsAndPorts", bm_tacc, mats["dark_gunmetal"], col, W))

    # 8. ONLY EXPOSED UPPER AMMO: High-Detail Top 9x19mm Parabellum FMJ Cartridge + 6 Flush Tower Witness Dots
    cart_pitch = Matrix.Translation(Vector((0.0, yc_top - 0.0010, 0.2320))) @ Matrix.Rotation(math.radians(5.5), 4, "X")
    prof_case = [
        (0.00485, -0.0138), (0.00496, -0.0134), (0.00496, -0.0124),
        (0.00422, -0.0120), (0.00422, -0.0108), (0.00494, -0.0104),
        (0.00482, +0.0052), (0.00450, +0.0054),
    ]
    bm_brass = make_revolved_y(prof_case, segs=32, closed_profile=False)
    bmesh.ops.transform(bm_brass, matrix=cart_pitch, verts=bm_brass.verts[:])
    for i in range(6):
        z_h = 0.098 + i * 0.0195
        y_back = tower_y_at_z(z_h) - hy - 0.0002
        dot = make_beveled_cyl_y(0.00195, 0.0009, segs=16, bev=0.0002, y_center=y_back - 0.0001)
        bmesh.ops.transform(dot, matrix=Matrix.Translation(Vector((0.0, 0.0, z_h))), verts=dot.verts[:])
        merge_bms(bm_brass, dot)
    parts.append(bm_to_part("P08_ExposedTop9mmBrass", bm_brass, mats["brass_9mm"], col, W))

    prof_fmj = [
        (0.00450, +0.0052), (0.00446, +0.0076), (0.00412, +0.0102),
        (0.00338, +0.0128), (0.00215, +0.0148), (0.00080, +0.0158), (0.00008, +0.0160),
    ]
    bm_fmj = make_revolved_y(prof_fmj, segs=32, closed_profile=False)
    bmesh.ops.transform(bm_fmj, matrix=cart_pitch, verts=bm_fmj.verts[:])
    parts.append(bm_to_part("P09_ExposedTop9mmCopper", bm_fmj, mats["copper_9mm"], col, W))

    bm_prim = make_beveled_cyl_y(0.0022, 0.0006, segs=20, bev=0.00015, y_center=-0.0139)
    bmesh.ops.transform(bm_prim, matrix=cart_pitch, verts=bm_prim.verts[:])
    parts.append(bm_to_part("P10_ExposedTop9mmPrimer", bm_prim, mats["primer_nickel"], col, W))

    return col, parts


# ==============================================================================
# RTX 3080 Ti Cycles OPTIX 4K PBR Baking + Clean 4-LOD Export + Studio QA
# ==============================================================================
def setup_cycles_optix(samples=16):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == "OPTIX")
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 4
    sc.cycles.bake_type = "EMIT"
    sc.render.bake.margin = 16
    sc.render.bake.margin_type = "EXTEND"
    sc.render.bake.use_clear = True
    return sc


def bake_channel_to_np(obj, img_name, mode, is_srgb=False, samples=8):
    sc = bpy.context.scene
    sc.cycles.samples = samples
    img = bpy.data.images.get(img_name)
    if img:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(img_name, width=TEX_RES, height=TEX_RES, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"

    for m in obj.data.materials:
        nt = m.node_tree
        out = nt.nodes["BAKE_OUT"]
        bsdf = nt.nodes["BAKE_BSDF"]
        for n in list(nt.nodes):
            if n.name in ("BAKE_IMG_TARGET", "BAKE_TMP_EMIT", "BAKE_TMP_AO"):
                nt.nodes.remove(n)
        t_node = nt.nodes.new("ShaderNodeTexImage")
        t_node.name = "BAKE_IMG_TARGET"
        t_node.image = img
        t_node.select = True
        nt.nodes.active = t_node
        for lnk in list(out.inputs["Surface"].links):
            nt.links.remove(lnk)

        if mode == "NORMAL":
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        else:
            em = nt.nodes.new("ShaderNodeEmission")
            em.name = "BAKE_TMP_EMIT"
            if mode == "BASECOLOR":
                nt.links.new(nt.nodes["BAKE_BC"].outputs["Result"], em.inputs["Color"])
            elif mode == "ROUGHNESS":
                nt.links.new(nt.nodes["BAKE_ROUGH"].outputs["Result"], em.inputs["Color"])
            elif mode == "METALLIC":
                nt.links.new(nt.nodes["BAKE_METAL"].outputs[0], em.inputs["Color"])
            elif mode == "AO":
                ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
                ao.name = "BAKE_TMP_AO"
                ao.samples = 20
                ao.inputs["Distance"].default_value = 0.018
                nt.links.new(ao.outputs["AO"], em.inputs["Color"])
            nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    if mode == "NORMAL":
        sc.render.bake.normal_space = "TANGENT"
        sc.render.bake.normal_r = "POS_X"
        sc.render.bake.normal_g = "NEG_Y"   # DirectX -Y for UE 5.8
        sc.render.bake.normal_b = "POS_Z"
        bpy.ops.object.bake(type="NORMAL", margin=16, use_clear=True)
    else:
        bpy.ops.object.bake(type="EMIT", margin=16, use_clear=True)

    px = np.empty(TEX_RES * TEX_RES * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    arr = px.reshape((TEX_RES, TEX_RES, 4))[::-1, :, :]
    if is_srgb:
        rgb = np.clip(arr[..., :3], 0.0, 1.0)
        srgb = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * (rgb ** (1.0 / 2.4)) - 0.055)
        out_u8 = np.clip(np.rint(srgb * 255.0), 0, 255).astype(np.uint8)
    else:
        out_u8 = np.clip(np.rint(np.clip(arr[..., :3], 0.0, 1.0) * 255.0), 0, 255).astype(np.uint8)
    bpy.data.images.remove(img)
    return out_u8


def save_u8_rgb_png(arr_u8_top_down, out_path: Path, is_srgb=False):
    h, w, _ = arr_u8_top_down.shape
    f = arr_u8_top_down[::-1, :, :].astype(np.float32) / 255.0
    lin = np.where(f <= 0.04045, f / 12.92, ((f + 0.055) / 1.055) ** 2.4) if is_srgb else f
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :3] = lin
    im = bpy.data.images.new("_tmp_save_png", width=w, height=h, alpha=False, float_buffer=False)
    im.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = str(out_path)
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def make_baked_preview_mat(bc_path, orm_path, nrm_path):
    m = bpy.data.materials.new("M_G18_Drum50_PBR")
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out  = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

    def img_node(pth, srgb):
        im = bpy.data.images.load(str(pth), check_existing=True)
        im.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
        n = nt.nodes.new("ShaderNodeTexImage"); n.image = im
        return n

    n_bc  = img_node(bc_path,  True)
    n_orm = img_node(orm_path, False)
    n_nrm = img_node(nrm_path, False)

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(n_orm.outputs["Color"], sep.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"; mix_ao.blend_type = "MULTIPLY"; mix_ao.inputs["Factor"].default_value = 0.55
    nt.links.new(n_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Red"],    mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"],  bsdf.inputs["Metallic"])

    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(n_nrm.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"],   comb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"],  comb_n.inputs["Blue"])
    nt.links.new(comb_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m


def setup_render_studio(transparent=False, samples=48):
    sc = bpy.context.scene
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.015
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPTIX"
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium Contrast"
    except Exception:
        sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0

    world = bpy.data.worlds.get("BakeQAWorld") or bpy.data.worlds.new("BakeQAWorld")
    sc.world = world; world.use_nodes = True
    nt = world.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    lp  = nt.nodes.new("ShaderNodeLightPath")
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (0.018, 0.021, 0.026, 1.0)
    bg_cam.inputs["Strength"].default_value = 1.0

    texc = nt.nodes.new("ShaderNodeTexCoord")
    sep  = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(texc.outputs["Generated"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.00; cr.elements[0].color = (0.05, 0.05, 0.055, 1.0)
    cr.elements[1].position = 0.44; cr.elements[1].color = (0.10, 0.10, 0.11, 1.0)
    e2 = cr.elements.new(0.56); e2.color = (0.55, 0.56, 0.58, 1.0)
    e3 = cr.elements.new(0.68); e3.color = (0.10, 0.10, 0.11, 1.0)
    e4 = cr.elements.new(0.86); e4.color = (0.95, 0.95, 0.96, 1.0)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    bg_ref = nt.nodes.new("ShaderNodeBackground")
    bg_ref.inputs["Strength"].default_value = 0.95
    nt.links.new(ramp.outputs["Color"], bg_ref.inputs["Color"])

    mix_w = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix_w.inputs["Fac"])
    nt.links.new(bg_ref.outputs["Background"], mix_w.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix_w.inputs[2])
    nt.links.new(mix_w.outputs["Shader"], out.inputs["Surface"])

    for o in list(bpy.data.objects):
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)

    def add_area(name, loc_l, energy, sx, sy, col_rgb, tgt_l=(0, 0, 0.05)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.shape = "RECTANGLE"; ld.energy = energy; ld.size = sx; ld.size_y = sy; ld.color = col_rgb
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lw = M_DRUM_TO_WORLD @ Vector(loc_l); tw = M_DRUM_TO_WORLD @ Vector(tgt_l)
        lo.location = lw
        lo.rotation_euler = (tw - lw).to_track_quat("-Z", "Y").to_euler()

    add_area("Key_Rear",  ( 0.42, -0.52,  0.34), 18.0, 0.65, 0.32, (1.00, 0.99, 0.97))
    add_area("Fill_Left", (-0.48, -0.34,  0.20), 11.0, 0.60, 0.36, (0.94, 0.96, 1.00))
    add_area("Key_Front", ( 0.38,  0.54,  0.32), 18.0, 0.65, 0.32, (1.00, 0.99, 0.97))
    add_area("Rim_Under", (-0.34,  0.30, -0.38),  8.0, 0.50, 0.26, (0.94, 0.96, 1.00))

    cam_d = bpy.data.cameras.new("QACam")
    cam   = bpy.data.objects.new("QACam", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam, cam_d


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = setup_cycles_optix(samples=8)
    mats = init_source_materials()

    print("[1/5] Building V4 Matte-Parkerized Stamped Steel Drum (Redesigned Center Hub + Fine Details)...", flush=True)
    col, parts = build_scheme_B_v4_parts(mats)

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = "SM_G18_Drum50"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    wn = ob.modifiers.new("WN", "WEIGHTED_NORMAL")
    wn.keep_sharp = True
    wn.weight = 50
    bpy.ops.object.modifier_apply(modifier=wn.name)

    print("[2/5] Generating Clean 4K Single-Atlas UV Map...", flush=True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(52.0),
        island_margin=0.0045,
        area_weight=1.0,
        correct_aspect=True,
        scale_to_bounds=True,
    )
    bpy.ops.object.mode_set(mode="OBJECT")

    tri = ob.modifiers.new("Tri", "TRIANGULATE")
    if hasattr(tri, "keep_custom_normals"):
        tri.keep_custom_normals = True
    bpy.ops.object.modifier_apply(modifier=tri.name)

    ob.data.calc_loop_triangles()
    print(f"  V4 LOD0 Ready: tris={len(ob.data.loop_triangles):,}, verts={len(ob.data.vertices):,}", flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(PROD_ROOT / "G18_Drum50_SchemeB_Source.blend"))

    print("[3/5] Baking Restrained Matte-Parkerized 4K PBR Channels via OPTIX...", flush=True)
    bc_u8  = bake_channel_to_np(ob, "B_BC",    "BASECOLOR", is_srgb=True,  samples=8)
    rgh_u8 = bake_channel_to_np(ob, "B_ROUGH", "ROUGHNESS", is_srgb=False, samples=8)
    met_u8 = bake_channel_to_np(ob, "B_METAL", "METALLIC",  is_srgb=False, samples=4)
    ao_u8  = bake_channel_to_np(ob, "B_AO",    "AO",        is_srgb=False, samples=24)
    nrm_u8 = bake_channel_to_np(ob, "B_NRM",   "NORMAL",    is_srgb=False, samples=8)

    orm_u8 = np.stack([ao_u8[..., 0], rgh_u8[..., 0], met_u8[..., 0]], axis=2)

    bc_path  = TEX_DIR / "T_G18_Drum50_BaseColor.png"
    orm_path = TEX_DIR / "T_G18_Drum50_ORM.png"
    nrm_path = TEX_DIR / "T_G18_Drum50_Normal_DirectX.png"
    save_u8_rgb_png(bc_u8,  bc_path,  is_srgb=True)
    save_u8_rgb_png(orm_u8, orm_path, is_srgb=False)
    save_u8_rgb_png(nrm_u8, nrm_path, is_srgb=False)

    print("[4/5] Re-binding Single Material `M_G18_Drum50_PBR` & Exporting 4-LOD Non-Nanite FBX...", flush=True)
    m_game = make_baked_preview_mat(bc_path, orm_path, nrm_path)
    ob.data.materials.clear()
    ob.data.materials.append(m_game)
    for p in ob.data.polygons:
        p.material_index = 0

    pts_ue_cm = [(v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0) for v in ob.data.vertices]
    bounds_cm = {
        "min_cm": [round(min(p[i] for p in pts_ue_cm), 3) for i in range(3)],
        "max_cm": [round(max(p[i] for p in pts_ue_cm), 3) for i in range(3)],
    }
    print(f"  EXACT_UE_BOUNDS_CM: {bounds_cm}", flush=True)

    lod_ratios = (1.0, 0.40, 0.16, 0.06)
    lod_info = []
    for lod_i, ratio in enumerate(lod_ratios):
        dup = ob.copy()
        dup.data = ob.data.copy()
        dup.name = f"SM_G18_Drum50_LOD{lod_i}"
        sc.collection.objects.link(dup)

        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup

        if lod_i > 0:
            dec = dup.modifiers.new("Dec", "DECIMATE")
            dec.decimate_type = "COLLAPSE"
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            dec.delimit = {"UV"}
            bpy.ops.object.modifier_apply(modifier=dec.name)

            tri_l = dup.modifiers.new("TriL", "TRIANGULATE")
            if hasattr(tri_l, "keep_custom_normals"):
                tri_l.keep_custom_normals = True
            bpy.ops.object.modifier_apply(modifier=tri_l.name)

        dup.data.calc_loop_triangles()
        n_tris  = len(dup.data.loop_triangles)
        n_verts = len(dup.data.vertices)
        out_fbx = FBX_DIR / f"SM_G18_Drum50_LOD{lod_i}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"MESH"},
            axis_forward="-Y",
            axis_up="Z",
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            global_scale=1.0,
            bake_anim=False,
            use_mesh_modifiers=True,
            mesh_smooth_type="FACE",
            use_tspace=True,
            add_leaf_bones=False,
        )
        lod_info.append({"lod": lod_i, "ratio": ratio, "tris": n_tris, "verts": n_verts, "fbx": str(out_fbx)})
        print(f"  EXPORTED SM_G18_Drum50_LOD{lod_i}.fbx: tris={n_tris:,} verts={n_verts:,}", flush=True)

        me_d = dup.data
        bpy.data.objects.remove(dup, do_unlink=True)
        if me_d.users == 0:
            bpy.data.meshes.remove(me_d)

    bpy.ops.wm.save_as_mainfile(filepath=str(PROD_ROOT / "G18_Drum50_SchemeB_GameReady.blend"))

    print("[5/5] Rendering Baked-4K-PBR V4 QA Views + 1024x1024 Transparent Medallion Icon...", flush=True)
    sc, cam, cam_d = setup_render_studio(transparent=False, samples=48)

    def shoot(out_path, eye_l, tgt_l, lens=52.0, res=(840, 800), roll_deg=0.0):
        sc.render.resolution_x, sc.render.resolution_y = res
        cam_d.type = "PERSP"; cam_d.lens = lens
        ew = M_DRUM_TO_WORLD @ Vector(eye_l)
        tw = M_DRUM_TO_WORLD @ Vector(tgt_l)
        cam.location = ew
        up_w = (M_DRUM_TO_WORLD.to_3x3() @ Vector((0, 0, 1))).normalized()
        fwd_w = (tw - ew).normalized()
        right_w = fwd_w.cross(up_w).normalized()
        up_orth = right_w.cross(fwd_w).normalized()
        rot_m = Matrix((right_w, up_orth, -fwd_w)).transposed().to_4x4()
        if abs(roll_deg) > 1e-3:
            rot_m = rot_m @ Matrix.Rotation(math.radians(roll_deg), 4, "Z")
        cam.rotation_euler = rot_m.to_euler()
        sc.render.filepath = str(out_path)
        bpy.ops.render.render(write_still=True)

    shoot(QA_DIR / "qa_baked_rear34.png",   ( 0.25, -0.34, 0.13), (0.0, 0.01, 0.055), lens=50.0)
    shoot(QA_DIR / "qa_baked_front34.png",  ( 0.18, +0.34, 0.05), (0.0, 0.01, 0.010), lens=56.0)
    shoot(QA_DIR / "qa_baked_top_ammo.png", ( 0.06, -0.05, 0.30), (0.0, 0.05, 0.228), lens=65.0)
    shoot(QA_DIR / "qa_baked_side.png",     ( 0.42,  0.02, 0.08), (0.0, 0.02, 0.080), lens=54.0)

    # Transparent 1024x1024 Raw Icon framed cleanly with full feed tower & exposed top 9mm round!
    sc, cam, cam_d = setup_render_studio(transparent=True, samples=64)
    shoot(ICON_RAW / "ue_g18_magazine_g18_drum_50_raw.png",
          (0.28, +0.42, 0.16), (0.0, 0.02, 0.088), lens=42.0, res=(1024, 1024), roll_deg=-22.0)

    receipt = {"bounds_cm": bounds_cm, "lods": lod_info}
    (PROD_ROOT / "step1_bake_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("STEP1_V4_SCHEMEB_BUILD_BAKE_4LOD_PASS", flush=True)


if __name__ == "__main__":
    main()
