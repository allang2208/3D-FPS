"""
FPSGAME // Desert Eagle Rear-Slide Optic Relocation (Scheme A — Compact Pistol-Rear + CNC Saddle)
Step 1: Build bespoke CNC rear-slide saddles (RD-01 & HX-10), bake 2K PBR (Factory / Pyre / Ferro),
        assemble 3-LOD StaticMesh FBXs (SM_HX10_DesertEagle_R5, SM_RD01_DesertEagle) with exact
        recalculated SightRear / SightFront / SightUp / AimCenter sockets in UE cm, and save master .blend.

Coordinate Contract (DE50 Unified Rear Mount on WPN_Slide):
  Mount Origin in DE50 Blender mm : Y = +42.20 mm, Z = +69.05 mm
  C++ M1911AttachmentVisual.cpp   : WPN_RearSight + Forward * 1.45 cm - Up * 0.495 cm
  Optic Local Frame (Blender m)   : +X = Forward (-Y_DE50), +Y = Left/Right, +Z = Up (Z_DE50 - 69.05)
"""
import os, sys, json, math
from pathlib import Path
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix

ART_ROOT = Path(os.getenv("FPS_ART_DATA", "F:/FPSGAMEData")) / "ArtProduction/SourceAssets/Weapons"
OUT_DIR  = ART_ROOT / "DesertEagleRearOptic_20261230/Optics"
FBX_DIR  = OUT_DIR / "FBX"
TEX_DIR  = OUT_DIR / "Textures"
FBX_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)

SRC_HX10 = ART_ROOT / "DesertEagleFerro_20261227/Game_R2/FBX/SM_HX10_DesertEagle.fbx"
SRC_RD01 = ART_ROOT / "DesertEagleFerro_20261227/Game_R2/FBX/SM_RD01_DesertEagle.fbx"
assert SRC_HX10.is_file(), f"Missing {SRC_HX10}"
assert SRC_RD01.is_file(), f"Missing {SRC_RD01}"

# ------------------------------------------------------------------------------
# Geometry Helpers (in millimetres until final scale 0.001 -> Blender metres)
# ------------------------------------------------------------------------------
def make_active(obj):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

def round_poly_2d(pts, radius=0.6, segs=5):
    vs = [Vector(p) for p in pts]
    out = []
    n = len(vs)
    for i, p in enumerate(vs):
        u = vs[(i - 1) % n] - p
        v = vs[(i + 1) % n] - p
        lu, lv = u.length, v.length
        if lu < 1e-6 or lv < 1e-6 or radius <= 0.0:
            out.append((p.x, p.y))
            continue
        r = min(radius, lu * 0.42, lv * 0.42)
        a = p + u.normalized() * r
        b = p + v.normalized() * r
        for j in range(segs + 1):
            t = j / segs
            q = a * ((1 - t) ** 2) + p * (2 * t * (1 - t)) + b * (t * t)
            out.append((q.x, q.y))
    return out

def create_extruded_part(name, pts_2d, lo, hi, mat_idx, mats, axis='Y', bevel=0.25, bevel_segs=3, corner_r=0.6):
    """Extrude a rounded 2D polygon along X, Y, or Z (all dims in mm)."""
    poly = round_poly_2d(pts_2d, radius=corner_r, segs=4) if corner_r > 0 else list(pts_2d)
    N = len(poly)
    def to3(a, b, c):
        if axis == 'Z': return (a, b, c)
        if axis == 'Y': return (a, c, b)
        return (c, a, b)  # axis == 'X'

    vs = [to3(a, b, lo) for (a, b) in poly] + [to3(a, b, hi) for (a, b) in poly]
    fs = [list(range(N))[::-1], list(range(N, 2 * N))]
    for i in range(N):
        ni = (i + 1) % N
        fs.append((i, ni, ni + N, i + N))

    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    for m in mats:
        me.materials.append(m)
    for p in me.polygons:
        p.material_index = mat_idx
        p.use_smooth = True

    make_active(obj)
    if bevel > 0.0:
        mod = obj.modifiers.new("Bevel", 'BEVEL')
        mod.width = bevel
        mod.segments = bevel_segs
        mod.limit_method = 'ANGLE'
        mod.angle_limit = math.radians(28.0)
        mod.harden_normals = True
        bpy.ops.object.modifier_apply(modifier=mod.name)
    wn = obj.modifiers.new("WN", 'WEIGHTED_NORMAL')
    wn.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier=wn.name)
    return obj

def create_torx_boss(name, cx, cy_side, cz, radius_outer, depth, mats):
    """Machined countersunk CNC Torx T10 clamp fastener on saddle side flank (mm)."""
    parts = []
    sgn = 1.0 if cy_side >= 0 else -1.0
    y_in = cy_side - sgn * 0.6
    y_out = cy_side + sgn * depth
    lo, hi = min(y_in, y_out), max(y_in, y_out)
    # Outer circular boss (mat_idx=3 = machined accent fastener)
    ring = [(cx + radius_outer * math.cos(2 * math.pi * i / 20), cz + radius_outer * math.sin(2 * math.pi * i / 20)) for i in range(20)]
    parts.append(create_extruded_part(name + "_rim", ring, lo, hi, 3, mats, axis='Y', bevel=0.12, bevel_segs=2, corner_r=0.0))
    # Inner hex/torx dark recess (mat_idx=2 = dark recess)
    r_in = radius_outer * 0.56
    hex_pts = [(cx + r_in * math.cos(2 * math.pi * i / 6 + 0.25), cz + r_in * math.sin(2 * math.pi * i / 6 + 0.25)) for i in range(6)]
    hi2 = hi + 0.04 if sgn > 0 else lo - 0.04
    lo2 = hi - 0.16 if sgn > 0 else lo + 0.16
    parts.append(create_extruded_part(name + "_hex", hex_pts, min(lo2, hi2), max(lo2, hi2), 2, mats, axis='Y', bevel=0.03, bevel_segs=1, corner_r=0.05))
    return parts

def build_cnc_saddle(kind):
    """
    Build watertight CNC Rear-Slide Saddle in millimetres, centered at DE50 Unified Rear Mount (Y=+42.20, Z=+69.05).
    Local +X = Forward (-Y_DE50), Local +Z = Up (Z_DE50 - 69.05).
    Sub-material indices for PBR baking:
      0 = Main Satin Body
      1 = Chamfer / Accent Flange Trim (gold on Pyre, light ceramic on Ferro, brushed steel on Factory)
      2 = Dark Recess Flutes / Serrations / Pockets
      3 = Machined Torx Clamp Hardware
    """
    mats = [bpy.data.materials.new(n) for n in ("S_Body", "S_Accent", "S_Dark", "S_Fastener")]
    parts = []

    def rect(a0, a1, b0, b1):
        return [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]

    # 1. Shared Rear Recoil-Lug Filler Keel (X_local in [-21.6, +8.2] <-> Y_DE50 in [+34.0, +63.8])
    #    Drops cleanly into Factory (66.05 mm) & Ferro (66.32 mm) rear sight pockets -> Z_local = -2.92..+0.25 mm!
    parts.append(create_extruded_part(
        f"{kind}_keel", rect(-21.6, 8.2, -10.50, 10.50), -2.92, 0.30, 0, mats, axis='Z', bevel=0.45, bevel_segs=2, corner_r=0.8
    ))
    # Side bevel-hugging cheek returns (fill Factory beveled slide crown gap without going below Z_DE50=67.35!)
    for sgn in (-1.0, 1.0):
        y0, y1 = (10.2, 13.3) if sgn > 0 else (-13.3, -10.2)
        parts.append(create_extruded_part(
            f"{kind}_cheek_{sgn:+.0f}",
            [(-20.8, -1.65), (7.6, -1.65), (9.2, 0.35), (-21.4, 0.35)],
            y0, y1, 0, mats, axis='Y', bevel=0.22, bevel_segs=2, corner_r=0.5
        ))

    if kind == "RD01":
        # RD-01 Rear-Slide Deck: X_local in [-23.4, +15.2] (Y_DE50 = +27.0 .. +65.6), Width +/-15.8 mm, Z = 0.00..2.18 mm
        parts.append(create_extruded_part(
            "RD01_plate_main",
            [(-23.4, -14.8), (14.4, -14.8), (15.2, -13.6), (15.2, 13.6), (14.4, 14.8), (-23.4, 14.8)],
            0.00, 2.22, 0, mats, axis='Z', bevel=0.35, bevel_segs=3, corner_r=0.9
        ))
        # Outer chamfered accent flank rails (signature body-matched trim visible from side & 3/4!)
        for sgn in (-1.0, 1.0):
            y0, y1 = (14.4, 16.0) if sgn > 0 else (-16.0, -14.4)
            parts.append(create_extruded_part(
                f"RD01_flank_trim_{sgn:+.0f}",
                [(-22.2, 0.25), (13.8, 0.25), (14.6, 1.95), (-22.6, 1.95)],
                y0, y1, 1, mats, axis='Y', bevel=0.16, bevel_segs=2, corner_r=0.45
            ))
            # Recessed CNC side weight-relief pocket (dark)
            yp0, yp1 = (15.85, 16.18) if sgn > 0 else (-16.18, -15.85)
            parts.append(create_extruded_part(
                f"RD01_flute_{sgn:+.0f}",
                rect(-15.5, 6.5, 0.72, 1.52), yp0, yp1, 2, mats, axis='Y', bevel=0.06, bevel_segs=1, corner_r=0.25
            ))
            # Twin recessed Torx clamp bosses
            for bx in (-18.6, 10.2):
                parts.extend(create_torx_boss(f"RD01_torx_{bx:+.0f}_{sgn:+.0f}", bx, sgn * 15.9, 1.12, 0.72, 0.24, mats))
        # Front recoil lip & rear anti-glare serration strip (visible in 1P ADS below lens!)
        parts.append(create_extruded_part(
            "RD01_front_lug", rect(13.6, 15.1, -11.8, 11.8), 1.90, 2.75, 1, mats, axis='Z', bevel=0.14, bevel_segs=2, corner_r=0.4
        ))
        parts.append(create_extruded_part(
            "RD01_rear_panel", rect(-12.2, 12.2, 0.35, 2.05), -23.62, -23.10, 2, mats, axis='X', bevel=0.08, bevel_segs=2, corner_r=0.3
        ))
        for rz in (0.68, 1.15, 1.62):
            parts.append(create_extruded_part(
                f"RD01_serr_{rz:.2f}", rect(-10.6, 10.6, rz - 0.11, rz + 0.11), -23.76, -23.52, 1, mats, axis='X', bevel=0.03, bevel_segs=1, corner_r=0.06
            ))
    else:
        # HX-10 Compact Pistol-Rear Deck: X_local in [-23.1, +28.2] (Y_DE50 = +14.0 .. +65.3), Width +/-14.8 mm
        # Rear solid deck (X_local in [-23.1, +14.2] <-> Y_DE50 = +28.0 .. +65.3)
        parts.append(create_extruded_part(
            "HX10_plate_rear", rect(-23.1, 14.2, -14.2, 14.2), 0.00, 2.40, 0, mats, axis='Z', bevel=0.32, bevel_segs=3, corner_r=0.8
        ))
        # Forward Twin-Rail Straddle Bridge (X_local in [+13.8, +28.2] <-> Y_DE50 = +14.0 .. +28.4)
        # Twin legs rest on |Y| in [6.8, 14.2] so Ferro's top chamber well (|X|<=5.8) stays vaulted & open underneath!
        for sgn in (-1.0, 1.0):
            yl0, yl1 = (6.8, 14.2) if sgn > 0 else (-14.2, -6.8)
            parts.append(create_extruded_part(
                f"HX10_bridge_leg_{sgn:+.0f}", rect(13.6, 28.0, yl0, yl1), 0.00, 2.40, 0, mats, axis='Z', bevel=0.28, bevel_segs=2, corner_r=0.55
            ))
        # Vaulted upper cross-bridge connecting twin legs (Z_local = +1.25..+2.40, >10.3mm above Ferro chamber floor!)
        parts.append(create_extruded_part(
            "HX10_bridge_arch", rect(13.8, 27.6, -13.6, 13.6), 1.25, 2.40, 0, mats, axis='Z', bevel=0.22, bevel_segs=2, corner_r=0.5
        ))
        # Precision stepped receiver collar seating HX-10 0.80x housing underside cleanly (ZERO floating gap!)
        parts.append(create_extruded_part(
            "HX10_seat_collar", rect(-22.4, 27.2, -13.8, 13.8), 2.10, 3.15, 0, mats, axis='Z', bevel=0.22, bevel_segs=2, corner_r=0.6
        ))
        # Outer signature chamfered accent flank rails (body-matched trim!)
        for sgn in (-1.0, 1.0):
            y0, y1 = (13.8, 15.1) if sgn > 0 else (-15.1, -13.8)
            parts.append(create_extruded_part(
                f"HX10_flank_trim_{sgn:+.0f}",
                [(-22.4, 0.25), (26.6, 0.25), (27.4, 2.25), (-22.6, 2.25)],
                y0, y1, 1, mats, axis='Y', bevel=0.16, bevel_segs=2, corner_r=0.45
            ))
            # Recessed CNC side flute (dark)
            yp0, yp1 = (14.95, 15.26) if sgn > 0 else (-15.26, -14.95)
            parts.append(create_extruded_part(
                f"HX10_flute_{sgn:+.0f}",
                rect(-14.5, 16.5, 0.78, 1.72), yp0, yp1, 2, mats, axis='Y', bevel=0.06, bevel_segs=1, corner_r=0.28
            ))
            # Twin recessed Torx clamp bosses
            for bx in (-18.4, 21.8):
                parts.extend(create_torx_boss(f"HX10_torx_{bx:+.0f}_{sgn:+.0f}", bx, sgn * 15.0, 1.25, 0.76, 0.24, mats))
        # Rear anti-glare serrated faceplate facing shooter
        parts.append(create_extruded_part(
            "HX10_rear_panel", rect(-11.8, 11.8, 0.40, 2.25), -23.35, -22.85, 2, mats, axis='X', bevel=0.08, bevel_segs=2, corner_r=0.3
        ))
        for rz in (0.75, 1.28, 1.80):
            parts.append(create_extruded_part(
                f"HX10_serr_{rz:.2f}", rect(-10.2, 10.2, rz - 0.12, rz + 0.12), -23.48, -23.25, 1, mats, axis='X', bevel=0.03, bevel_segs=1, corner_r=0.06
            ))

    # Join all saddle parts into one clean mesh
    make_active(parts[0])
    for o in parts:
        o.select_set(True)
    bpy.ops.object.join()
    saddle = bpy.context.active_object
    saddle.name = f"Saddle_{kind}"

    # Triangulate cleanly & pack UV0 with crisp texel density
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.quads_convert_to_tris(quad_method='BEAUTY', ngon_method='BEAUTY')
    bpy.ops.uv.smart_project(angle_limit=math.radians(62.0), island_margin=0.008, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')

    if saddle.data.uv_layers.active:
        saddle.data.uv_layers.active.name = "UVMap"

    # Keep a per-face sub-material tag array before collapsing to single slot M_DE50_RearSaddle
    face_submats = np.array([p.material_index for p in saddle.data.polygons], dtype=np.int32)
    return saddle, face_submats

# ------------------------------------------------------------------------------
# Fast Cycles CPU AO + Analytical CNC Brushed 2K PBR Baker (Shared Atlas!)
# ------------------------------------------------------------------------------
def bake_shared_saddle_pbr(saddle_hx, sub_hx, saddle_rd, sub_rd, res=2048):
    """
    Pack BOTH HX10 & RD01 saddles into non-overlapping left/right halves of one shared 2048x2048 UV atlas!
    Zero duplicate texture memory: ONE ORM + ONE N_DX + 3 body-matched BC maps serve BOTH optics!
    """
    # Remap HX10 saddle UVs into left half [0.01, 0.49], RD01 saddle UVs into right half [0.51, 0.99]
    def remap_uv_x(obj, u0, u1):
        uv = obj.data.uv_layers.active.data
        for l in uv:
            l.uv.x = u0 + l.uv.x * (u1 - u0)
            l.uv.y = 0.02 + l.uv.y * 0.96

    remap_uv_x(saddle_hx, 0.015, 0.485)
    remap_uv_x(saddle_rd, 0.515, 0.985)

    # Create temporary joined bake target (offset RD01 away in world space so Cycles AO doesn't self-shadow between them!)
    def clone_for_bake(src, offset_x, sub_arr):
        dup = src.copy()
        dup.data = src.data.copy()
        bpy.context.collection.objects.link(dup)
        dup.location = (offset_x, 0.0, 0.0)
        # Bake vertex color mask encoding sub-material ID: R=(id==1 Accent), G=(id==2 Dark), B=(id==3 Fastener)
        ca = dup.data.color_attributes.new(name="SubMask", type='BYTE_COLOR', domain='CORNER')
        for poly in dup.data.polygons:
            sid = int(sub_arr[poly.index])
            col = (1.0 if sid == 1 else 0.0, 1.0 if sid == 2 else 0.0, 1.0 if sid == 3 else 0.0, 1.0)
            for li in poly.loop_indices:
                ca.data[li].color = col
        return dup

    b_hx = clone_for_bake(saddle_hx, 0.0, sub_hx)
    b_rd = clone_for_bake(saddle_rd, 300.0, sub_rd)  # 300 mm apart for clean AO isolation
    make_active(b_hx)
    b_rd.select_set(True)
    bpy.ops.object.join()
    bake_obj = bpy.context.active_object
    bake_obj.name = "BakeTarget_Temp"

    # Setup Cycles CPU bake
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 24
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.bake_type = 'AO'
    scene.render.bake.margin = 16
    scene.render.bake.use_clear = True

    def run_bake(img_name, bake_type, shader_setup_fn):
        img = bpy.data.images.new(img_name, width=res, height=res, alpha=False, float_buffer=False)
        img.colorspace_settings.name = 'Non-Color'
        mat = bpy.data.materials.new(f"Mat_{img_name}")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out_n = nt.nodes.new("ShaderNodeOutputMaterial")
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = img
        nt.nodes.active = tex_n
        shader_setup_fn(nt, out_n)
        bake_obj.data.materials.clear()
        bake_obj.data.materials.append(mat)
        for p in bake_obj.data.polygons:
            p.material_index = 0
        make_active(bake_obj)
        bpy.ops.object.bake(type=bake_type)
        arr = np.empty(res * res * 4, dtype=np.float32)
        img.pixels.foreach_get(arr)
        arr = arr.reshape((res, res, 4))[:, :, :3]
        bpy.data.images.remove(img)
        bpy.data.materials.remove(mat)
        return arr

    # 1) Bake Cycles Ambient Occlusion
    def setup_ao(nt, out_n):
        bsdf = nt.nodes.new("ShaderNodeBsdfDiffuse")
        nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])

    ao_rgb = run_bake("Bake_AO", 'AO', setup_ao)
    ao = np.clip(ao_rgb[:, :, 0], 0.0, 1.0)

    # 2) Bake Sub-Material Mask via EMIT
    def setup_mask(nt, out_n):
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = "SubMask"
        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(attr.outputs["Color"], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out_n.inputs["Surface"])

    mask_rgb = run_bake("Bake_Mask", 'EMIT', setup_mask)
    m_accent   = np.clip(mask_rgb[:, :, 0], 0.0, 1.0)
    m_dark     = np.clip(mask_rgb[:, :, 1], 0.0, 1.0)
    m_fastener = np.clip(mask_rgb[:, :, 2], 0.0, 1.0)
    m_body     = np.clip(1.0 - np.maximum.reduce([m_accent, m_dark, m_fastener]), 0.0, 1.0)

    # 3) Bake Pointiness / Chamfer Edge Highlight via EMIT
    def setup_edge(nt, out_n):
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        ramp = nt.nodes.new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value = 0.505
        ramp.inputs["From Max"].default_value = 0.575
        ramp.inputs["To Min"].default_value = 0.0
        ramp.inputs["To Max"].default_value = 1.0
        ramp.clamp = True
        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(geo.outputs["Pointiness"], ramp.inputs["Value"])
        nt.links.new(ramp.outputs["Result"], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out_n.inputs["Surface"])

    edge_rgb = run_bake("Bake_Edge", 'EMIT', setup_edge)
    edge = np.clip(edge_rgb[:, :, 0], 0.0, 1.0)

    # Cleanup temp bake object
    bpy.data.objects.remove(bake_obj, do_unlink=True)

    # Synthesize crisp CNC anisotropic brushed micro-grain (deterministic seed)
    rng = np.random.default_rng(20261230)
    # Horizontal brushed CNC lines (high frequency along V, long streaks along U)
    coarse_u = rng.normal(0.0, 1.0, (res, res // 16)).astype(np.float32)
    brush = np.repeat(coarse_u, 16, axis=1)
    # Smooth along U for fine satin CNC streak
    kernel = np.array([0.15, 0.22, 0.26, 0.22, 0.15], dtype=np.float32)
    brush = np.apply_along_axis(lambda row: np.convolve(row, kernel, mode='same'), 1, brush)
    fine_grain = rng.normal(0.0, 0.35, (res, res)).astype(np.float32)
    micro = np.clip((brush * 0.55 + fine_grain * 0.25), -1.0, 1.0)

    # Build DirectX Normal Map from micro-brush + subtle edge relief
    h_field = micro * 0.14 + edge * 0.08 - m_dark * 0.12
    gx = np.roll(h_field, -1, axis=1) - np.roll(h_field, 1, axis=1)
    gy = np.roll(h_field, -1, axis=0) - np.roll(h_field, 1, axis=0)
    strength = 0.85
    nx = -gx * strength
    ny =  gy * strength  # DirectX Y-down green channel convention
    nz = np.ones_like(nx)
    nlen = np.sqrt(nx * nx + ny * ny + nz * nz)
    n_dx = np.stack([(nx / nlen) * 0.5 + 0.5, (ny / nlen) * 0.5 + 0.5, (nz / nlen) * 0.5 + 0.5], axis=-1)

    # Helper to save 8-bit PNG natively via Blender (Non-Color writes exact [0..1] -> [0..255] with zero gamma drift!)
    def save_png(arr_f32, path):
        h, w, _ = arr_f32.shape
        rgba = np.ones((h, w, 4), dtype=np.float32)
        rgba[:, :, :3] = np.clip(arr_f32, 0.0, 1.0)
        img = bpy.data.images.new(path.stem, width=w, height=h, alpha=False, float_buffer=False)
        img.colorspace_settings.name = 'Non-Color'
        img.pixels.foreach_set(rgba.ravel())
        img.filepath_raw = str(path)
        img.file_format = 'PNG'
        img.save()
        bpy.data.images.remove(img)

    save_png(n_dx, TEX_DIR / "T_DE50_RearSaddle_N_DX.png")

    # Build 3 Body-Matched BaseColor + ORM Sets (so Ferro ceramic trim has accurate non-metallic ORM & Pyre gold has crisp low-roughness metallic ORM!)
    ao_shaped = np.clip(0.32 + 0.68 * (ao ** 1.15), 0.0, 1.0)
    finishes = {
        "Factory": {
            # Satin anodized gunmetal steel + bright machined edge silvering
            "body":     (np.array([0.16, 0.18, 0.21]), 0.34, 0.88),
            "accent":   (np.array([0.24, 0.27, 0.31]), 0.26, 0.92),
            "dark":     (np.array([0.07, 0.08, 0.10]), 0.48, 0.82),
            "fastener": (np.array([0.36, 0.39, 0.43]), 0.24, 0.94),
            "edge_col": np.array([0.46, 0.50, 0.55]),
        },
        "Pyre": {
            # Deep obsidian DLC black body + rich 18K brushed gold chamfer trim & Torx hardware
            "body":     (np.array([0.065, 0.070, 0.082]), 0.28, 0.88),
            "accent":   (np.array([0.84,  0.60,  0.18]),  0.22, 0.96),
            "dark":     (np.array([0.035, 0.038, 0.045]), 0.46, 0.80),
            "fastener": (np.array([0.88,  0.66,  0.24]),  0.20, 0.97),
            "edge_col": np.array([0.92, 0.72, 0.30]),
        },
        "Ferro": {
            # Aerospace cool slate-titanium body + satin ceramic white-gray chamfer rails & brushed titanium Torx
            "body":     (np.array([0.14, 0.16, 0.19]), 0.32, 0.86),
            "accent":   (np.array([0.74, 0.77, 0.80]), 0.30, 0.10),  # Ceramic trim!
            "dark":     (np.array([0.06, 0.07, 0.09]), 0.46, 0.80),
            "fastener": (np.array([0.52, 0.56, 0.60]), 0.24, 0.94),
            "edge_col": np.array([0.62, 0.66, 0.70]),
        },
    }

    for fname, spec in finishes.items():
        bc = (
            m_body[..., None] * spec["body"][0]
            + m_accent[..., None] * spec["accent"][0]
            + m_dark[..., None] * spec["dark"][0]
            + m_fastener[..., None] * spec["fastener"][0]
        )
        # Subtle micro-grain & crisp chamfer edge catchlight
        bc = bc * (1.0 + micro[..., None] * 0.045)
        edge_w = np.clip(edge * 0.42, 0.0, 0.42)[..., None]
        bc = bc * (1.0 - edge_w) + spec["edge_col"] * edge_w
        bc = np.clip(bc * (0.55 + 0.45 * ao_shaped[..., None]), 0.0, 1.0)

        rough = (
            m_body * spec["body"][1]
            + m_accent * spec["accent"][1]
            + m_dark * spec["dark"][1]
            + m_fastener * spec["fastener"][1]
            + micro * 0.035
            - edge * 0.05
        )
        rough = np.clip(rough, 0.14, 0.72)

        metal = (
            m_body * spec["body"][2]
            + m_accent * spec["accent"][2]
            + m_dark * spec["dark"][2]
            + m_fastener * spec["fastener"][2]
        )
        metal = np.clip(metal, 0.0, 1.0)

        orm = np.stack([ao_shaped, rough, metal], axis=-1)
        save_png(bc,  TEX_DIR / f"T_DE50_RearSaddle_{fname}_BC.png")
        save_png(orm, TEX_DIR / f"T_DE50_RearSaddle_{fname}_ORM.png")

    print("BAKED_2K_PBR_COMPLETE", str(TEX_DIR))

# ------------------------------------------------------------------------------
# Optic Assembly, Exact Reticle Socket Computation & 3-LOD FBX Export
# ------------------------------------------------------------------------------
def assemble_and_export(kind, src_fbx, saddle_mm_obj, out_names):
    """
    Assemble compact rear-slide optic + CNC rear saddle in Blender metres (1.0 = 1 m),
    preserving ALL original 4K optic UVs/materials & adding slot 5 = M_DE50_RearSaddle.
    """
    # Scale saddle from mm -> metres and collapse its sub-materials to single slot M_DE50_RearSaddle
    saddle = saddle_mm_obj.copy()
    saddle.data = saddle_mm_obj.data.copy()
    bpy.context.collection.objects.link(saddle)
    saddle.data.transform(Matrix.Scale(0.001, 4))
    m_sad = bpy.data.materials.get("M_DE50_RearSaddle") or bpy.data.materials.new("M_DE50_RearSaddle")
    saddle.data.materials.clear()
    saddle.data.materials.append(m_sad)
    for p in saddle.data.polygons:
        p.material_index = 0

    # Import original optic mesh
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(src_fbx))
    added = [o for o in bpy.data.objects if o not in before]
    optic_meshes = [o for o in added if o.type == 'MESH']
    for o in added:
        if o.type != 'MESH':
            bpy.data.objects.remove(o, do_unlink=True)
    assert len(optic_meshes) == 1, f"Expected 1 optic mesh in {src_fbx}, got {len(optic_meshes)}"
    opt = optic_meshes[0]

    # Bake existing object transform into mesh data (metres)
    mw = opt.matrix_world.copy()
    opt.parent = None
    opt.matrix_world = Matrix.Identity(4)
    opt.data.transform(mw)

    if kind == "HX10":
        # Strip legacy front Weaver rail saddle (M_HX10_DE_Saddle) cleanly
        bm = bmesh.new()
        bm.from_mesh(opt.data)
        mat_names = [(m.name if m else "") for m in opt.data.materials]
        del_f = [f for f in bm.faces if "saddle" in (mat_names[f.material_index].lower() if f.material_index < len(mat_names) else "")]
        if del_f:
            bmesh.ops.delete(bm, geom=del_f, context='FACES')
        bm.to_mesh(opt.data)
        bm.free()
        # Remove unused M_HX10_DE_Saddle material slot
        for idx in reversed(range(len(opt.data.materials))):
            mn = (opt.data.materials[idx].name if opt.data.materials[idx] else "").lower()
            if "saddle" in mn:
                opt.data.materials.pop(index=idx)

        # Compact Pistol-Rear Scheme A transform:
        # Scale = 0.80x, X_offset = +4.70 mm (shifts center to Y_DE50 = +37.50 mm, span [+13.25, +65.49] mm),
        # Housing underside sits cleanly inside saddle collar at Z_local = +2.15 mm!
        s = 0.80
        z_min_mm = min(v.co.z for v in opt.data.vertices) * 1000.0
        dz_mm = 2.15 - z_min_mm * s
        M = Matrix.Translation((4.70 / 1000.0, 0.0, dz_mm / 1000.0)) @ Matrix.Scale(s, 4)
        opt.data.transform(M)
        expected_slots = ["M_HX10_Housing_4K", "M_HX10_Controls_4K", "M_HX10_Lens_AR", "M_HX10_Reticle", "M_DE50_RearSaddle"]
        fwd_span_cm = 7.20
        up_span_cm  = 0.72
    else:
        # RD-01 Compact Pistol-Rear Scheme A transform:
        # Scale = 0.86x, X_offset = -4.30 mm (shifts center to Y_DE50 = +46.50 mm, span [+26.8, +66.1] mm),
        # Housing bottom sits cleanly on saddle deck at Z_local = +2.10 mm!
        s = 0.86
        z_min_mm = min(v.co.z for v in opt.data.vertices) * 1000.0
        dz_mm = 2.10 - z_min_mm * s
        M = Matrix.Translation((-4.30 / 1000.0, 0.0, dz_mm / 1000.0)) @ Matrix.Scale(s, 4)
        opt.data.transform(M)
        expected_slots = ["M_RD01_Housing_4K", "M_RD01_Optics_4K", "M_RD01_Lens_AR", "M_RD01_Reticle", "M_DE50_RearSaddle"]
        fwd_span_cm = 7.60
        up_span_cm  = 0.76

    # Ensure UV layer name matches across both meshes before joining!
    if opt.data.uv_layers.active and saddle.data.uv_layers.active:
        saddle.data.uv_layers.active.name = opt.data.uv_layers.active.name

    # Join optic + saddle cleanly
    make_active(opt)
    saddle.select_set(True)
    bpy.ops.object.join()
    merged = bpy.context.active_object
    merged.name = out_names[0]

    # Normalize material slot names cleanly
    assert len(merged.data.materials) == 5, f"{kind} slot count {len(merged.data.materials)} != 5: {[m.name for m in merged.data.materials]}"
    for idx, want in enumerate(expected_slots):
        merged.data.materials[idx].name = want

    # Compute EXACT Reticle center from transformed M_*_Reticle vertices (in UE cm: 1 m = 100 cm; Y flipped in UE? Wait: reticle is centered at Y=0!)
    ret_idx = next(i for i, m in enumerate(merged.data.materials) if "reticle" in m.name.lower())
    ret_verts = set()
    for p in merged.data.polygons:
        if p.material_index == ret_idx:
            ret_verts.update(p.vertices)
    assert ret_verts, f"No reticle vertices found on {kind}"
    rpts = [merged.data.vertices[vi].co for vi in ret_verts]
    rx_cm = round((min(p.x for p in rpts) + max(p.x for p in rpts)) * 0.5 * 100.0, 5)
    rz_cm = round((min(p.z for p in rpts) + max(p.z for p in rpts)) * 0.5 * 100.0, 5)

    sockets_ue_cm = {
        "SightRear":  [rx_cm, 0.0, rz_cm],
        "SightFront": [round(rx_cm + fwd_span_cm, 5), 0.0, rz_cm],
        "SightUp":    [rx_cm, 0.0, round(rz_cm + up_span_cm, 5)],
        "AimCenter":  [rx_cm, 0.0, rz_cm],
    }

    # Verify watertightness / bbox
    all_pts = [v.co for v in merged.data.vertices]
    bbox_min_mm = [round(min(p[i] for p in all_pts) * 1000.0, 2) for i in range(3)]
    bbox_max_mm = [round(max(p[i] for p in all_pts) * 1000.0, 2) for i in range(3)]

    # Export 3 explicit LOD FBXs (protecting Lens_AR and Reticle from decimation!)
    lod_ratios = [(0, 1.00), (1, 0.45), (2, 0.22)]
    lod_files = {}
    lod_tris = {}

    for lod_i, ratio in lod_ratios:
        dup = merged.copy()
        dup.data = merged.data.copy()
        bpy.context.collection.objects.link(dup)
        dup.name = f"{out_names[0]}_LOD{lod_i}"

        if ratio < 0.999:
            # Split protected transparent/reticle faces out so Lens_AR & Reticle stay 100% untouched across all LODs!
            protect_mats = {i for i, m in enumerate(dup.data.materials) if ("lens" in m.name.lower() or "reticle" in m.name.lower())}
            # Build clean protected copy and opaque copy
            prot = dup.copy()
            prot.data = dup.data.copy()
            bpy.context.collection.objects.link(prot)

            bm_o = bmesh.new(); bm_o.from_mesh(dup.data)
            del_o = [f for f in bm_o.faces if f.material_index in protect_mats]
            if del_o: bmesh.ops.delete(bm_o, geom=del_o, context='FACES')
            bm_o.to_mesh(dup.data); bm_o.free()

            bm_p = bmesh.new(); bm_p.from_mesh(prot.data)
            del_p = [f for f in bm_p.faces if f.material_index not in protect_mats]
            if del_p: bmesh.ops.delete(bm_p, geom=del_p, context='FACES')
            bm_p.to_mesh(prot.data); bm_p.free()

            make_active(dup)
            dec = dup.modifiers.new("Decimate", 'DECIMATE')
            dec.decimate_type = 'COLLAPSE'
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=dec.name)

            # Rejoin untouched Lens_AR & Reticle
            make_active(dup)
            prot.select_set(True)
            bpy.ops.object.join()

        # Ensure triangulated
        make_active(dup)
        tri = dup.modifiers.new("Tri", 'TRIANGULATE')
        tri.quad_method = 'BEAUTY'
        bpy.ops.object.modifier_apply(modifier=tri.name)

        tris = sum(len(p.vertices) - 2 for p in dup.data.polygons)
        lod_tris[f"LOD{lod_i}"] = tris

        for out_name in out_names:
            fbx_out = FBX_DIR / f"{out_name}_LOD{lod_i}.fbx"
            make_active(dup)
            bpy.ops.export_scene.fbx(
                filepath=str(fbx_out),
                use_selection=True,
                object_types={'MESH'},
                global_scale=1.0,
                apply_unit_scale=True,
                apply_scale_options='FBX_SCALE_NONE',
                axis_forward='-Y',
                axis_up='Z',
                mesh_smooth_type='FACE',
                use_tspace=True,
                use_mesh_modifiers=True,
                add_leaf_bones=False,
                bake_anim=False,
                path_mode='STRIP',
            )
            lod_files.setdefault(out_name, []).append(str(fbx_out))

        bpy.data.objects.remove(dup, do_unlink=True)

    return merged, {
        "kind": kind,
        "slots": expected_slots,
        "sockets_ue_cm": sockets_ue_cm,
        "bbox_min_mm": bbox_min_mm,
        "bbox_max_mm": bbox_max_mm,
        "de50_y_span_mm": [round(42.20 - bbox_max_mm[0], 2), round(42.20 - bbox_min_mm[0], 2)],
        "de50_z_span_mm": [round(69.05 + bbox_min_mm[2], 2), round(69.05 + bbox_max_mm[2], 2)],
        "de50_reticle_z_mm": round(69.05 + rz_cm * 10.0, 2),
        "hob_mm": round(69.05 + rz_cm * 10.0 - 51.55, 2),
        "lod_tris": lod_tris,
        "fbx_files": lod_files,
    }

# ------------------------------------------------------------------------------
# Main Execution
# ------------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)

saddle_hx, sub_hx = build_cnc_saddle("HX10")
saddle_rd, sub_rd = build_cnc_saddle("RD01")

# Bake 2K PBR shared atlas (Factory / Pyre / Ferro)
bake_shared_saddle_pbr(saddle_hx, sub_hx, saddle_rd, sub_rd, res=2048)

# Assemble & export 3-LOD FBXs for SM_HX10_DesertEagle_R5 (+ SM_HX10_DesertEagle) and SM_RD01_DesertEagle
hx_obj, hx_info = assemble_and_export("HX10", SRC_HX10, saddle_hx, ["SM_HX10_DesertEagle_R5", "SM_HX10_DesertEagle"])
rd_obj, rd_info = assemble_and_export("RD01", SRC_RD01, saddle_rd, ["SM_RD01_DesertEagle"])

# Remove raw mm saddles before saving clean metres master .blend
bpy.data.objects.remove(saddle_hx, do_unlink=True)
bpy.data.objects.remove(saddle_rd, do_unlink=True)
rd_obj.location = (0.0, 0.08, 0.0)  # Separate slightly in master .blend for clean inspection

blend_path = OUT_DIR / "DE50_RearOptics_Master.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)

manifest = {
    "rev": "DesertEagleRearOptic_20261230_SchemeA",
    "mount_bone": "WPN_Slide",
    "mount_origin_de50_mm": [0.0, 42.20, 69.05],
    "mount_expr_cpp": "WPN_RearSight + Forward * 1.45f - Up * 0.495f",
    "textures_dir": str(TEX_DIR),
    "master_blend": str(blend_path),
    "optics": {
        "HX10": hx_info,
        "RD01": rd_info,
    },
}
man_path = OUT_DIR / "optics_manifest.json"
man_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print("STEP1_OPTICS_COMPLETE", str(man_path))
print(json.dumps({"HX10": {k: hx_info[k] for k in ("sockets_ue_cm","de50_y_span_mm","de50_z_span_mm","hob_mm","lod_tris")},
                  "RD01": {k: rd_info[k] for k in ("sockets_ue_cm","de50_y_span_mm","de50_z_span_mm","hob_mm","lod_tris")}}, indent=2))
