"""
M4A1 Frost Arcane Legendary - Sculpted Ice Shard Projectile & Ballistic Trajectory Ribbon Authoring (V2 High-Detail Faceted Crystal)
Blender 5.1 headless script.

Outputs (F-drive production root per WORKFLOW.md 4.1):
  - F:/FPSGAMEData/ArtProduction/M4FrostArcane_20261213/VFX/M4Frost_IceShard_Master.blend
  - F:/FPSGAMEData/ArtProduction/M4FrostArcane_20261213/VFX/SM_M4Frost_IceShard.fbx
  - F:/FPSGAMEData/ArtProduction/M4FrostArcane_20261213/VFX/SM_M4Frost_IceShardTrail.fbx
  - F:/FPSGAMEData/ArtReviews/M4FrostArcane_20261213/ice_shard_blender_qa.png

Coordinate convention (UE 5.8 FBX import with uniform scale 100.0):
  - Exported in METERS so UE import scale 100 produces exact CENTIMETERS.
  - Projectile forward axis = +X (UE Actor ForwardVector / velocity axis!).
  - SM_M4Frost_IceShard:
      Tip at X = +0.135 m (+13.5 cm), arcane crystal core at X = 0.0, tapered icicle tail at X = -0.115 m (-11.5 cm).
      Total length ~25 cm, swept crystal span ~5.2 cm, height ~3.4 cm, ~360-440 crisp faceted tris.
      Architecture:
        1) 8-faceted razor glacial spearhead core with pinched central crystal fuller & beveled shoulder planes
        2) Stepped dorsal & ventral hexagonal ice-crest spurs (swept backwards like a glacial halberd)
        3) Twin asymmetrical swept-back crystalline wing blades (+Y/-Y) with secondary notched rear barbs
        4) Four angled crystal cluster spurs erupting from the waist collar (catch Fresnel rim highlights!)
        5) Three trailing micro-shard ice splinters orbiting cleanly in the slipstream
      UV0.x = 0.0 (spearhead tip) -> 1.0 (tail tip), UV0.y = radial wrap [0..1] for crystal fracture veins.
  - SM_M4Frost_IceShardTrail:
      Unit-length volumetric ballistic wake extending from X = +0.02 m (nested in shard waist) to X = -1.00 m (-100 cm).
      3-vane outer pale-blue fluorescent star-cross (0, 60, 120 deg) + 3-vane tight bright core filament (30, 90, 150 deg).
      UV0.x = 0.0 (hot front head) -> 1.0 (feathered trailing wake),
      UV0.y = 0.0 (edge) -> 0.5 (bright center axis) -> 1.0 (edge).
"""

import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

PROD_DIR = r"F:\FPSGAMEData\ArtProduction\M4FrostArcane_20261213\VFX"
REVIEW_DIR = r"F:\FPSGAMEData\ArtReviews\M4FrostArcane_20261213"
os.makedirs(PROD_DIR, exist_ok=True)
os.makedirs(REVIEW_DIR, exist_ok=True)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0


def make_crystal_preview_material(name):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (420, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (120, 0)
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.location = (-360, 80)
    lw.inputs["Blend"].default_value = 0.32
    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = 'RGBA'
    mix_col.location = (-120, 160)
    mix_col.inputs["A"].default_value = (0.09, 0.34, 0.72, 1.0)
    mix_col.inputs["B"].default_value = (0.58, 0.94, 1.00, 1.0)
    nt.links.new(lw.outputs["Facing"], mix_col.inputs["Factor"])
    nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.09
    bsdf.inputs["Metallic"].default_value = 0.08
    if "Emission Color" in bsdf.inputs:
        nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Emission Color"])
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 0.95
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_trail_preview_material(name):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (420, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (120, 0)
    bsdf.inputs["Base Color"].default_value = (0.32, 0.80, 1.0, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.2
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (0.40, 0.88, 1.0, 1.0)
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 2.0
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = 0.25
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def add_faceted_crystal_prism(bm, stations, uv_layer, u_min=0.0, u_max=1.0, twist_deg=0.0,
                              xform=None, fluted=False):
    """
    Build a closed, cleanly triangulated multi-station crystal spearhead/prism along +X.
    stations: list of (x, ry, rz, n_sides, phase_deg, asym_z)
    """
    if xform is None:
        xform = Matrix.Identity(4)

    rings = []
    xs = [s[0] for s in stations]
    x_hi, x_lo = max(xs), min(xs)
    x_span = max(x_hi - x_lo, 1e-6)

    for (x, ry, rz, n_sides, phase_deg, asym_z) in stations:
        u_val = u_min + (u_max - u_min) * ((x_hi - x) / x_span)
        if ry <= 1e-6 and rz <= 1e-6:
            p = xform @ Vector((x, 0.0, asym_z))
            v = bm.verts.new(p)
            rings.append(("apex", [v], u_val))
        else:
            ring_verts = []
            frac = (x_hi - x) / x_span
            tw = math.radians(twist_deg * frac + phase_deg)
            for k in range(n_sides):
                ang = (2.0 * math.pi * k) / n_sides + tw
                # Crisp diamond-fluted crystal ridges when fluted=True
                if fluted and (k % 2 == 1):
                    facet_mod = 0.84
                else:
                    facet_mod = 1.0 + 0.08 * math.cos(2.0 * ang) + 0.03 * math.sin(3.0 * ang)
                py = math.cos(ang) * ry * facet_mod
                pz = math.sin(ang) * rz * facet_mod + asym_z
                p = xform @ Vector((x, py, pz))
                ring_verts.append(bm.verts.new(p))
            rings.append(("ring", ring_verts, u_val))

    for i in range(len(rings) - 1):
        t0, v0, u0 = rings[i]
        t1, v1, u1 = rings[i + 1]
        if t0 == "apex" and t1 == "ring":
            n = len(v1)
            for k in range(n):
                kn = (k + 1) % n
                f = bm.faces.new((v0[0], v1[kn], v1[k]))
                f.smooth = False
                for lp in f.loops:
                    if lp.vert == v0[0]:
                        lp[uv_layer].uv = (u0, (k + 0.5) / n)
                    elif lp.vert == v1[kn]:
                        lp[uv_layer].uv = (u1, (k + 1) / n)
                    else:
                        lp[uv_layer].uv = (u1, k / n)
        elif t0 == "ring" and t1 == "apex":
            n = len(v0)
            for k in range(n):
                kn = (k + 1) % n
                f = bm.faces.new((v0[k], v0[kn], v1[0]))
                f.smooth = False
                for lp in f.loops:
                    if lp.vert == v1[0]:
                        lp[uv_layer].uv = (u1, (k + 0.5) / n)
                    elif lp.vert == v0[kn]:
                        lp[uv_layer].uv = (u0, (k + 1) / n)
                    else:
                        lp[uv_layer].uv = (u0, k / n)
        elif t0 == "ring" and t1 == "ring":
            n = len(v0)
            assert len(v1) == n
            for k in range(n):
                kn = (k + 1) % n
                f = bm.faces.new((v0[k], v0[kn], v1[kn], v1[k]))
                f.smooth = False
                for lp, uv in zip(f.loops, [(u0, k / n), (u0, (k + 1) / n), (u1, (k + 1) / n), (u1, k / n)]):
                    lp[uv_layer].uv = uv


def add_swept_crystal_barb(bm, uv_layer, side_sign, x_front, x_mid, x_back, y_root, y_tip, z_offset, thickness):
    """Sharp multifaceted swept-back crystalline wing fin with notched rear bevel."""
    s = float(side_sign)
    p_front = Vector((x_front, s * y_root * 0.72, z_offset))
    p_shoulder = Vector((x_mid + 0.012, s * (y_root + (y_tip - y_root) * 0.62), z_offset + 0.0005))
    p_tip = Vector((x_back, s * y_tip, z_offset + 0.0014))
    p_notch = Vector((x_mid - 0.018, s * (y_root + (y_tip - y_root) * 0.34), z_offset + 0.0004))
    p_root_back = Vector((x_mid - 0.028, s * y_root * 0.48, z_offset))
    p_ridge_top = Vector((x_mid + 0.004, s * (y_root + (y_tip - y_root) * 0.40), z_offset + thickness))
    p_ridge_bot = Vector((x_mid + 0.004, s * (y_root + (y_tip - y_root) * 0.40), z_offset - thickness * 0.88))
    p_inner_top = Vector((x_mid + 0.012, s * y_root * 0.28, z_offset + thickness * 0.72))
    p_inner_bot = Vector((x_mid + 0.012, s * y_root * 0.28, z_offset - thickness * 0.72))

    vf = bm.verts.new(p_front)
    vs = bm.verts.new(p_shoulder)
    vt = bm.verts.new(p_tip)
    vn = bm.verts.new(p_notch)
    vb = bm.verts.new(p_root_back)
    vrt = bm.verts.new(p_ridge_top)
    vrb = bm.verts.new(p_ridge_bot)
    vit = bm.verts.new(p_inner_top)
    vib = bm.verts.new(p_inner_bot)

    tris = [
        # Upper beveled facets
        (vf, vrt, vs),
        (vs, vrt, vt),
        (vt, vrt, vn),
        (vn, vrt, vb),
        (vf, vit, vrt),
        (vrt, vit, vb),
        # Lower beveled facets
        (vf, vs, vrb),
        (vs, vt, vrb),
        (vt, vn, vrb),
        (vn, vb, vrb),
        (vf, vrb, vib),
        (vrb, vb, vib),
        # Front closure
        (vf, vib, vit),
    ]
    if s < 0.0:
        tris = [(a, c, b) for (a, b, c) in tris]

    x_hi, x_lo = 0.135, -0.115
    for tri in tris:
        f = bm.faces.new(tri)
        f.smooth = False
        for lp in f.loops:
            co = lp.vert.co
            u = max(0.0, min(1.0, (x_hi - co.x) / (x_hi - x_lo)))
            v = max(0.0, min(1.0, 0.5 + (co.y / 0.055) * 0.5))
            lp[uv_layer].uv = (u, v)


def build_ice_shard_mesh():
    """Build SM_M4Frost_IceShard (~25 cm high-detail faceted arcane ice spearhead)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1. Primary 8-faceted diamond-fluted glacial lance core
    core_stations = [
        ( 0.135, 0.0000, 0.0000, 8,  0.0,  0.0000),  # razor spearhead apex
        ( 0.102, 0.0074, 0.0056, 8,  0.0,  0.0003),  # needle tip bevel
        ( 0.058, 0.0148, 0.0112, 8,  3.0,  0.0007),  # wide shoulder blade
        ( 0.022, 0.0168, 0.0130, 8,  5.0,  0.0005),  # central arcane crystal heart
        (-0.018, 0.0132, 0.0102, 8,  3.0,  0.0000),  # stepped crystalline waist
        (-0.058, 0.0082, 0.0064, 8,  1.5, -0.0002),  # tapered icicle shaft
        (-0.092, 0.0038, 0.0030, 8,  0.0, -0.0003),  # tail needle
        (-0.115, 0.0000, 0.0000, 8,  0.0, -0.0003),  # sharp icicle tail apex
    ]
    add_faceted_crystal_prism(bm, core_stations, uv_layer, u_min=0.0, u_max=1.0, twist_deg=10.0, fluted=True)

    # 2. Stepped dorsal crystalline crest (swept back)
    dorsal_stations = [
        ( 0.088, 0.0000, 0.0000, 4, 45.0, 0.0068),
        ( 0.044, 0.0052, 0.0062, 4, 45.0, 0.0118),
        ( 0.004, 0.0060, 0.0074, 4, 45.0, 0.0138),
        (-0.036, 0.0034, 0.0046, 4, 45.0, 0.0098),
        (-0.074, 0.0000, 0.0000, 4, 45.0, 0.0056),
    ]
    add_faceted_crystal_prism(bm, dorsal_stations, uv_layer, u_min=0.16, u_max=0.84)

    # 3. Ventral crystal keel (asymmetric counter-ridge)
    ventral_stations = [
        ( 0.074, 0.0000, 0.0000, 4, 45.0, -0.0062),
        ( 0.026, 0.0046, 0.0052, 4, 45.0, -0.0108),
        (-0.018, 0.0038, 0.0045, 4, 45.0, -0.0098),
        (-0.056, 0.0000, 0.0000, 4, 45.0, -0.0052),
    ]
    add_faceted_crystal_prism(bm, ventral_stations, uv_layer, u_min=0.22, u_max=0.78)

    # 4. Twin primary swept-back crystal wing blades (+Y and -Y)
    add_swept_crystal_barb(bm, uv_layer, +1.0, x_front=0.074, x_mid=0.016, x_back=-0.048,
                           y_root=0.0108, y_tip=0.0285, z_offset=0.0006, thickness=0.0048)
    add_swept_crystal_barb(bm, uv_layer, -1.0, x_front=0.074, x_mid=0.016, x_back=-0.048,
                           y_root=0.0108, y_tip=0.0285, z_offset=0.0006, thickness=0.0048)

    # 5. Four angled collar crystal spurs erupting backward around the waist (glacial halo silhouette)
    spur_specs = [
        (Vector((-0.010,  0.0115,  0.0095)), Euler((0.0, math.radians(-22.0), math.radians( 18.0)), 'XYZ'), 0.036, 0.0040),
        (Vector((-0.010, -0.0115,  0.0095)), Euler((0.0, math.radians(-22.0), math.radians(-18.0)), 'XYZ'), 0.036, 0.0040),
        (Vector((-0.014,  0.0105, -0.0085)), Euler((0.0, math.radians( 20.0), math.radians( 16.0)), 'XYZ'), 0.032, 0.0036),
        (Vector((-0.014, -0.0105, -0.0085)), Euler((0.0, math.radians( 20.0), math.radians(-16.0)), 'XYZ'), 0.032, 0.0036),
    ]
    for pos, rot, length, rad in spur_specs:
        xf = Matrix.Translation(pos) @ rot.to_matrix().to_4x4()
        st = [
            ( length * 0.25, 0.0, 0.0, 5, 10.0, 0.0),
            ( 0.0,           rad, rad * 0.88, 5, 10.0, 0.0),
            (-length * 0.55, rad * 0.65, rad * 0.58, 5, 10.0, 0.0),
            (-length,        0.0, 0.0, 5, 10.0, 0.0),
        ]
        add_faceted_crystal_prism(bm, st, uv_layer, u_min=0.45, u_max=0.88, xform=xf)

    # 6. Three trailing detached frost micro-splinters in the slipstream
    sliver_specs = [
        (Vector((-0.064,  0.0185,  0.0088)), 0.028, 0.0030),
        (Vector((-0.078, -0.0165, -0.0072)), 0.025, 0.0028),
        (Vector((-0.095,  0.0040,  0.0135)), 0.020, 0.0022),
    ]
    for off, half_l, rad in sliver_specs:
        xf = Matrix.Translation(off)
        st = [
            ( half_l,        0.0, 0.0, 4, 22.0, 0.0),
            ( half_l * 0.25, rad, rad * 0.85, 4, 22.0, 0.0),
            (-half_l * 0.35, rad * 0.72, rad * 0.65, 4, 22.0, 0.0),
            (-half_l,        0.0, 0.0, 4, 22.0, 0.0),
        ]
        add_faceted_crystal_prism(bm, st, uv_layer, u_min=0.70, u_max=0.98, twist_deg=10.0, xform=xf)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("SM_M4Frost_IceShard")
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = False

    mesh.materials.append(make_crystal_preview_material("MI_M4Frost_IceShard"))
    obj = bpy.data.objects.new("SM_M4Frost_IceShard", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def build_ice_shard_trail_mesh():
    """
    Build SM_M4Frost_IceShardTrail:
      Unit-length volumetric ballistic wake extending along -X:
        X = +0.02 m -> X = -1.00 m (-100 cm).
      3-vane outer pale-blue fluorescent star-cross + 3-vane tight inner core filament.
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    n_seg = 14
    x_head = 0.02
    x_tail = -1.00

    def blade_half_width(u, base_hw):
        lead = min(1.0, u / 0.06) if u < 0.06 else 1.0
        taper = max(0.06, (1.0 - u) ** 0.70)
        return base_hw * (0.42 + 0.58 * lead) * taper

    plane_specs = [
        (0.0,   0.046),
        (60.0,  0.046),
        (120.0, 0.046),
        (30.0,  0.018),
        (90.0,  0.018),
        (150.0, 0.018),
    ]

    for deg, base_hw in plane_specs:
        ang = math.radians(deg)
        dir_vec = Vector((0.0, math.cos(ang), math.sin(ang)))
        cols = []
        for s in range(n_seg + 1):
            u = s / float(n_seg)
            x = x_head + (x_tail - x_head) * u
            hw = blade_half_width(u, base_hw)
            v_lo = bm.verts.new(Vector((x, 0.0, 0.0)) - dir_vec * hw)
            v_md = bm.verts.new(Vector((x, 0.0, 0.0)))
            v_hi = bm.verts.new(Vector((x, 0.0, 0.0)) + dir_vec * hw)
            cols.append((v_lo, v_md, v_hi, u))

        for s in range(n_seg):
            a0, a1, a2, u0 = cols[s]
            b0, b1, b2, u1 = cols[s + 1]
            f1 = bm.faces.new((a0, b0, b1, a1))
            f1.smooth = True
            for lp, uv in zip(f1.loops, [(u0, 0.0), (u1, 0.0), (u1, 0.5), (u0, 0.5)]):
                lp[uv_layer].uv = uv
            f2 = bm.faces.new((a1, b1, b2, a2))
            f2.smooth = True
            for lp, uv in zip(f2.loops, [(u0, 0.5), (u1, 0.5), (u1, 1.0), (u0, 1.0)]):
                lp[uv_layer].uv = uv

    bmesh.ops.triangulate(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("SM_M4Frost_IceShardTrail")
    bm.to_mesh(mesh)
    bm.free()

    mesh.materials.append(make_trail_preview_material("M_M4Frost_IceShardTrail"))
    obj = bpy.data.objects.new("SM_M4Frost_IceShardTrail", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def export_single_fbx(obj, filepath):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    # Standard Blender->UE static mesh FBX export: axis_forward='-Y', axis_up='Z' keeps Blender +X as UE +X!
    bpy.ops.export_scene.fbx(
        filepath=filepath,
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_NONE',
        axis_forward='-Y',
        axis_up='Z',
        use_mesh_modifiers=True,
        mesh_smooth_type='FACE',
        add_leaf_bones=False,
        bake_anim=False,
        path_mode='AUTO',
    )
    print(f"[EXPORT] {obj.name} -> {filepath} (tris={len(obj.data.polygons)}, verts={len(obj.data.vertices)})")


def render_qa_preview(shard_obj, trail_obj):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 24
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.file_format = 'PNG'

    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.012, 0.022, 0.048, 1.0)
        bg.inputs["Strength"].default_value = 0.50

    # Hide trail during shard sculpture macro QA so every facet & spur is clearly inspectable!
    trail_obj.hide_render = True

    key_data = bpy.data.lights.new("KeyLight", type='AREA')
    key_data.energy = 16.0
    key_data.color = (0.78, 0.94, 1.0)
    key_data.size = 0.25
    key_obj = bpy.data.objects.new("KeyLight", key_data)
    bpy.context.collection.objects.link(key_obj)
    key_obj.location = (0.24, -0.26, 0.24)
    key_obj.rotation_euler = (Vector((0.0, 0.0, 0.0)) - key_obj.location).to_track_quat('-Z', 'Y').to_euler()

    rim_data = bpy.data.lights.new("RimLight", type='AREA')
    rim_data.energy = 14.0
    rim_data.color = (0.35, 0.80, 1.0)
    rim_data.size = 0.30
    rim_obj = bpy.data.objects.new("RimLight", rim_data)
    bpy.context.collection.objects.link(rim_obj)
    rim_obj.location = (-0.22, 0.24, -0.14)
    rim_obj.rotation_euler = (Vector((0.0, 0.0, 0.0)) - rim_obj.location).to_track_quat('-Z', 'Y').to_euler()

    cam_data = bpy.data.cameras.new("QACam")
    cam_data.lens = 68.0
    cam_obj = bpy.data.objects.new("QACam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = (0.16, -0.25, 0.11)
    cam_obj.rotation_euler = (Vector((0.01, 0.0, 0.0)) - cam_obj.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam_obj

    out_png = os.path.join(REVIEW_DIR, "ice_shard_blender_qa.png")
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)
    print(f"[QA_RENDER] {out_png}")

    bpy.data.objects.remove(cam_obj, do_unlink=True)
    bpy.data.objects.remove(key_obj, do_unlink=True)
    bpy.data.objects.remove(rim_obj, do_unlink=True)
    trail_obj.hide_render = False


def main():
    reset_scene()
    shard = build_ice_shard_mesh()
    trail = build_ice_shard_trail_mesh()

    for o in (shard, trail):
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        xs = [p.x for p in bb]
        ys = [p.y for p in bb]
        zs = [p.z for p in bb]
        print(
            f"[BBOX] {o.name}: X=[{min(xs)*100:.2f}, {max(xs)*100:.2f}]cm "
            f"Y=[{min(ys)*100:.2f}, {max(ys)*100:.2f}]cm "
            f"Z=[{min(zs)*100:.2f}, {max(zs)*100:.2f}]cm "
            f"tris={len(o.data.polygons)}"
        )

    export_single_fbx(shard, os.path.join(PROD_DIR, "SM_M4Frost_IceShard.fbx"))
    export_single_fbx(trail, os.path.join(PROD_DIR, "SM_M4Frost_IceShardTrail.fbx"))
    render_qa_preview(shard, trail)

    blend_path = os.path.join(PROD_DIR, "M4Frost_IceShard_Master.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[SAVED] {blend_path}")


if __name__ == "__main__":
    main()
