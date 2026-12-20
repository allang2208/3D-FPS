"""Unified 2x1 Top-Down (768x384) AgX Metal Ingot Inventory Icon Authoring Pipeline (V2.1).
Matches the approved magicCrystalIngot.png top-down 3/4 view (azim=-68 deg, elev=32 deg, fill=0.89)
on the exact 24x9x5 cm beveled cast ingot geometry, with balanced studio metallic reflection gradient
(rich colored top deck + crisp stamped recess/grooves, zero blown-out white top face!).
"""
from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

OUT_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/IngotIcons20261220")
ICON_OUT = OUT_ROOT / "Icons"
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/IngotIcons20261220")
for d in (OUT_ROOT, ICON_OUT, REVIEW_DIR):
    d.mkdir(parents=True, exist_ok=True)


def srgb(c: str):
    c = c.lstrip("#")
    return tuple(((int(c[i:i + 2], 16) / 255.0 + 0.055) / 1.055) ** 2.4 for i in (0, 2, 4)) + (1.0,)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def configure_cycles(scene, samples: int = 48):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ("OPTIX", "CUDA"):
            prefs.compute_device_type = backend
            prefs.refresh_devices()
            devs = [d for d in prefs.devices if d.type == backend]
            if devs:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = "GPU"
                print(f"[INGOT-ICON] Using {backend} GPU ({devs[0].name})", flush=True)
                break
    except Exception:
        pass

    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.08
    scene.view_settings.gamma = 1.0


def setup_bullion_studio(scene):
    """Balanced studio environment for luxury cast metals: rich midtone metallic ceiling gradient
    (so flat top face keeps true metal hue/chroma!) + bright horizon rim + 4 grazing softboxes."""
    world = bpy.data.worlds.new("BullionStudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputWorld")
    bg = nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.92
    links.new(bg.outputs[0], out.inputs[0])

    tc = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(tc.outputs["Generated"], sep.inputs[0])

    # Controlled studio reflection gradient:
    # - Warm mid-dark lower bounce (so front sloped faces glow with true metal color, not dark olive/navy!)
    # - Luminous horizon rim band (crisp highlights on chamfered shoulders & groove lips)
    # - Moderated midtone zenith ceiling (prevents flat top face from washing out to pale white!)
    ramp_z = nodes.new("ShaderNodeValToRGB")
    cr = ramp_z.color_ramp
    cr.elements.remove(cr.elements[1])
    for i, (pos, hexcol) in enumerate([
        (0.00, "242830"),
        (0.32, "444b57"),
        (0.48, "9ea8b8"),
        (0.58, "cfd6e2"),
        (0.70, "5a6270"),
        (0.84, "3d434e"),
        (1.00, "4e5664"),
    ]):
        e = cr.elements[0] if i == 0 else cr.elements.new(pos)
        e.position = pos
        e.color = srgb(hexcol)
    links.new(sep.outputs["Z"], ramp_z.inputs[0])

    # Diagonal tonal sweep across X so top deck gets a clean gleaming metallic sheen band without blowing out!
    ramp_x = nodes.new("ShaderNodeValToRGB")
    crx = ramp_x.color_ramp
    crx.elements.remove(crx.elements[1])
    for i, (pos, hexcol) in enumerate([
        (0.12, "3c4350"),
        (0.44, "a8b2c2"),
        (0.68, "687182"),
        (0.92, "d8d2c6"),
    ]):
        e = crx.elements[0] if i == 0 else crx.elements.new(pos)
        e.position = pos
        e.color = srgb(hexcol)
    links.new(sep.outputs["X"], ramp_x.inputs[0])

    mix = nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MIX"
    mix.inputs[0].default_value = 0.36
    links.new(ramp_z.outputs[0], mix.inputs[1])
    links.new(ramp_x.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], bg.inputs["Color"])

    def add_area(name, loc, target, energy, sx, sy, color):
        ldata = bpy.data.lights.new(name, type="AREA")
        ldata.shape = "RECTANGLE"
        ldata.energy = energy
        ldata.size = sx
        ldata.size_y = sy
        ldata.color = color
        lobj = bpy.data.objects.new(name, ldata)
        bpy.context.collection.objects.link(lobj)
        lobj.location = Vector(loc)
        lobj.rotation_euler = (Vector(target) - lobj.location).to_track_quat("-Z", "Y").to_euler()
        return lobj

    # Front-right broad key (illuminates front & right sloped flanks warmly so gold/copper/platinum glow!)
    add_area("KeyFrontRight", (0.68, -0.74, 0.28), (0, 0, 0.024), energy=26.0, sx=0.68, sy=0.28, color=(1.00, 0.97, 0.92))
    # Front-left soft fill (keeps front-left bevel & flank sculpted and readable)
    add_area("FillFrontLeft", (-0.76, -0.58, 0.24), (0, 0, 0.024), energy=19.0, sx=0.66, sy=0.36, color=(0.88, 0.93, 1.00))
    # Rear rim strip (separates back-top edge crisply + lights inner rear wall of top recess/grooves!)
    add_area("RearRim",       (-0.16,  0.74, 0.36), (0, 0, 0.036), energy=28.0, sx=0.72, sy=0.14, color=(0.97, 0.99, 1.00))
    # High side-back raking accent (catches inner sloped lip of top recess & milled channels!)
    add_area("GrooveRim",     (0.80,  0.34, 0.44), (0, 0, 0.044), energy=20.0, sx=0.34, sy=0.16, color=(1.00, 0.98, 0.94))


def build_ingot_mesh(name: str, style: str = "recess"):
    """Exact 24 x 9 x 5 cm beveled cast bullion bar matching magicCrystalIngot.png silhouette,
    with razor-crisp stamped top recess or machined top grooves (zero boolean hangs!)."""
    L_BOTTOM, W_BOTTOM = 0.24, 0.09
    L_TOP, W_TOP = 0.19, 0.068
    H = 0.05

    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    def rect(l, w, z):
        hw, hl = w * 0.5, l * 0.5
        return [
            bm.verts.new((-hl, -hw, z)),
            bm.verts.new((hl, -hw, z)),
            bm.verts.new((hl, hw, z)),
            bm.verts.new((-hl, hw, z)),
        ]

    rb = rect(L_BOTTOM, W_BOTTOM, 0.0)
    rt = rect(L_TOP, W_TOP, H)
    for i in range(4):
        bm.faces.new((rb[i], rb[(i + 1) % 4], rt[(i + 1) % 4], rt[i]))
    bm.faces.new(list(reversed(rb)))
    top = bm.faces.new(rt)
    bm.normal_update()  # CRITICAL: populate face normals before inset_individual depth!

    # Note: bmesh.ops.inset_individual keeps `top` (or `groove_faces`) as the INNER face,
    # while returning the newly created surrounding rim faces in res["faces"].
    if style == "recess":
        bmesh.ops.inset_individual(bm, faces=[top], thickness=0.0115, depth=0.0, use_even_offset=True)
        bm.normal_update()
        bmesh.ops.inset_individual(bm, faces=[top], thickness=0.0046, depth=-0.0068, use_even_offset=True)
        bm.normal_update()
        # Subtle raised inner bullion stamp boss inside the recessed trough
        bmesh.ops.inset_individual(bm, faces=[top], thickness=0.0080, depth=0.0, use_even_offset=True)
        bm.normal_update()
        bmesh.ops.inset_individual(bm, faces=[top], thickness=0.0020, depth=0.0022, use_even_offset=True)
    elif style == "recess_plain":
        # Rugged forged trough for cast iron
        bmesh.ops.inset_individual(bm, faces=[top], thickness=0.0125, depth=0.0, use_even_offset=True)
        bm.normal_update()
        bmesh.ops.inset_individual(bm, faces=[top], thickness=0.0052, depth=-0.0074, use_even_offset=True)
    elif style in ("double_groove", "single_groove"):
        # Pure BMesh machined parallel groove(s) on top deck — 100% manifold, zero boolean overhead!
        bm.faces.remove(top)
        hl_t, hw_t = L_TOP * 0.5, W_TOP * 0.5
        xs = [-hl_t, -0.072, 0.072, hl_t]
        if style == "double_groove":
            ys = [-hw_t, -0.0195, -0.0075, 0.0075, 0.0195, hw_t]
            groove_rows = {1, 3}
        else:
            ys = [-hw_t, -0.0085, 0.0085, hw_t]
            groove_rows = {1}

        # Reuse exact outer boundary verts rt = [(-hl,-hw), (hl,-hw), (hl,hw), (-hl,hw)]
        grid = [[None] * len(xs) for _ in range(len(ys))]
        grid[0][0] = rt[0]
        grid[0][-1] = rt[1]
        grid[-1][-1] = rt[2]
        grid[-1][0] = rt[3]
        for j, y in enumerate(ys):
            for i, x in enumerate(xs):
                if grid[j][i] is None:
                    grid[j][i] = bm.verts.new((x, y, H))

        # Rebuild 4 side faces cleanly with boundary subdivided verts so mesh stays 100% watertight
        for f in list(bm.faces):
            if f.calc_center_median().z > 0.001:
                bm.faces.remove(f)
        # Front (-Y), Right (+X), Back (+Y), Left (-X)
        bm.faces.new([rb[0], rb[1]] + [grid[0][i] for i in range(len(xs) - 1, -1, -1)])
        bm.faces.new([rb[1], rb[2]] + [grid[j][-1] for j in range(len(ys) - 1, -1, -1)])
        bm.faces.new([rb[2], rb[3]] + [grid[-1][i] for i in range(len(xs))])
        bm.faces.new([rb[3], rb[0]] + [grid[j][0] for j in range(len(ys))])

        groove_faces = []
        for j in range(len(ys) - 1):
            for i in range(len(xs) - 1):
                f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
                if i == 1 and j in groove_rows:
                    groove_faces.append(f)
        bm.normal_update()  # CRITICAL before inset_individual depth!
        bmesh.ops.inset_individual(bm, faces=groove_faces, thickness=0.0026, depth=-0.0066, use_even_offset=True)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.0014, segments=2, affect="EDGES", profile=0.70, clamp_overlap=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    # Keep crisp planar metallic faces with smooth chamfer transitions (WeightedNormal!)
    for p in mesh.polygons:
        p.use_smooth = True
    wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    wn.keep_sharp = False
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=wn.name)
    return obj


def build_metal_material(name: str, spec: dict):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    p = next((nd for nd in nodes if nd.type == "BSDF_PRINCIPLED"), None) or nodes.new("ShaderNodeBsdfPrincipled")
    out_nd = next((nd for nd in nodes if nd.type == "OUTPUT_MATERIAL"), None) or nodes.new("ShaderNodeOutputMaterial")
    if not out_nd.inputs[0].is_linked:
        links.new(p.outputs[0], out_nd.inputs[0])

    tc = nodes.new("ShaderNodeTexCoord")

    mp_brush = nodes.new("ShaderNodeMapping")
    mp_brush.inputs["Scale"].default_value = (12.0, 95.0, 95.0)
    links.new(tc.outputs["Object"], mp_brush.inputs["Vector"])

    n_brush = nodes.new("ShaderNodeTexNoise")
    n_brush.inputs["Scale"].default_value = 3.2
    n_brush.inputs["Detail"].default_value = 5.0
    n_brush.inputs["Roughness"].default_value = 0.60
    links.new(mp_brush.outputs["Vector"], n_brush.inputs["Vector"])

    n_cast = nodes.new("ShaderNodeTexNoise")
    n_cast.inputs["Scale"].default_value = 46.0
    n_cast.inputs["Detail"].default_value = 4.5
    n_cast.inputs["Roughness"].default_value = 0.56
    n_cast.inputs["Distortion"].default_value = 0.32
    links.new(tc.outputs["Object"], n_cast.inputs["Vector"])

    # Fast 2-sample local AO darkens recesses & grooves cleanly without bogging down Cycles!
    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 2
    ao.only_local = True
    ao.inputs["Distance"].default_value = 0.022

    col_ramp = nodes.new("ShaderNodeValToRGB")
    cr = col_ramp.color_ramp
    cr.elements.remove(cr.elements[1])
    for i, (pos, hx) in enumerate(spec["albedo_stops"]):
        e = cr.elements[0] if i == 0 else cr.elements.new(pos)
        e.position = pos
        e.color = srgb(hx)
    links.new(n_cast.outputs["Fac"], col_ramp.inputs[0])

    inv_ao = nodes.new("ShaderNodeMath")
    inv_ao.operation = "SUBTRACT"
    inv_ao.use_clamp = True
    inv_ao.inputs[0].default_value = 1.0
    links.new(ao.outputs["AO"], inv_ao.inputs[1])

    ao_pow = nodes.new("ShaderNodeMath")
    ao_pow.operation = "MULTIPLY"
    ao_pow.use_clamp = True
    ao_pow.inputs[1].default_value = spec.get("ao_strength", 0.62)
    links.new(inv_ao.outputs[0], ao_pow.inputs[0])

    mix_ao = nodes.new("ShaderNodeMixRGB")
    mix_ao.blend_type = "MIX"
    mix_ao.inputs[2].default_value = srgb(spec["crevice_hex"])
    links.new(ao_pow.outputs[0], mix_ao.inputs[0])
    links.new(col_ramp.outputs[0], mix_ao.inputs[1])
    links.new(mix_ao.outputs[0], p.inputs["Base Color"])

    p.inputs["Metallic"].default_value = spec["metallic"]

    r_mix = nodes.new("ShaderNodeMixRGB")
    r_mix.inputs[0].default_value = 0.45
    links.new(n_brush.outputs["Fac"], r_mix.inputs[1])
    links.new(n_cast.outputs["Fac"], r_mix.inputs[2])

    r_map = nodes.new("ShaderNodeMapRange")
    r_map.inputs["From Min"].default_value = 0.25
    r_map.inputs["From Max"].default_value = 0.78
    r_map.inputs["To Min"].default_value = spec["rough_min"]
    r_map.inputs["To Max"].default_value = spec["rough_max"]
    links.new(r_mix.outputs[0], r_map.inputs["Value"])

    r_ao = nodes.new("ShaderNodeMath")
    r_ao.operation = "ADD"
    r_ao.use_clamp = True
    links.new(r_map.outputs["Result"], r_ao.inputs[0])
    ao_r_add = nodes.new("ShaderNodeMath")
    ao_r_add.operation = "MULTIPLY"
    ao_r_add.inputs[1].default_value = 0.22
    links.new(ao_pow.outputs[0], ao_r_add.inputs[0])
    links.new(ao_r_add.outputs[0], r_ao.inputs[1])
    links.new(r_ao.outputs[0], p.inputs["Roughness"])

    b_cast = nodes.new("ShaderNodeMath")
    b_cast.operation = "MULTIPLY"
    b_cast.inputs[1].default_value = spec.get("cast_bump", 0.00042)
    links.new(n_cast.outputs["Fac"], b_cast.inputs[0])

    b_brush = nodes.new("ShaderNodeMath")
    b_brush.operation = "MULTIPLY"
    b_brush.inputs[1].default_value = spec.get("brush_bump", 0.00016)
    links.new(n_brush.outputs["Fac"], b_brush.inputs[0])

    b_sum = nodes.new("ShaderNodeMath")
    b_sum.operation = "ADD"
    links.new(b_cast.outputs[0], b_sum.inputs[0])
    links.new(b_brush.outputs[0], b_sum.inputs[1])

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 1.0
    bump.inputs["Strength"].default_value = 0.70
    links.new(b_sum.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], p.inputs["Normal"])
    return mat


def render_topdown_icon(obj, out_path: Path, width: int = 768, height: int = 384,
                        azim_deg: float = -68.0, elev_deg: float = 32.0, fill_ratio: float = 0.89):
    scene = bpy.context.scene
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = (o is not obj)

    cam_data = bpy.data.cameras.new("IconCam")
    cam_data.type = "ORTHO"
    cam_obj = bpy.data.objects.new("IconCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    center = sum(corners, Vector()) / 8.0

    az = math.radians(azim_deg)
    el = math.radians(elev_deg)
    cam_dir = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))).normalized()
    cam_obj.location = center + cam_dir * 1.6
    rot_q = (-cam_dir).to_track_quat("-Z", "Y")
    cam_obj.rotation_euler = rot_q.to_euler()

    cam_right = rot_q @ Vector((1, 0, 0))
    cam_up = rot_q @ Vector((0, 1, 0))
    xs, ys = [], []
    mw = obj.matrix_world
    for v in obj.data.vertices:
        d = (mw @ v.co) - center
        xs.append(d.dot(cam_right))
        ys.append(d.dot(cam_up))
    cam_obj.location += cam_right * (0.5 * (min(xs) + max(xs))) + cam_up * (0.5 * (min(ys) + max(ys)))

    span_x = max(xs) - min(xs)
    span_y = max(ys) - min(ys)
    aspect = width / float(height)
    cam_data.ortho_scale = max(span_x, span_y * aspect) / fill_ratio

    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)

    bpy.data.objects.remove(cam_obj, do_unlink=True)
    bpy.data.cameras.remove(cam_data, do_unlink=True)
    print(f"[INGOT-ICON-OK] {out_path.name} ({width}x{height})", flush=True)


INGOT_SPECS = [
    ("ironIngot", "recess_plain", {
        "albedo_stops": [(0.20, "2b2e35"), (0.52, "3d424b"), (0.84, "525864")],
        "crevice_hex": "121418",
        "ao_strength": 0.78,
        "metallic": 0.84,
        "rough_min": 0.40,
        "rough_max": 0.56,
        "cast_bump": 0.00086,
        "brush_bump": 0.00022,
    }),
    ("copperIngot", "recess", {
        "albedo_stops": [(0.18, "7d351c"), (0.52, "b05432"), (0.86, "d4744c")],
        "crevice_hex": "2c1008",
        "ao_strength": 0.74,
        "metallic": 0.93,
        "rough_min": 0.24,
        "rough_max": 0.36,
        "cast_bump": 0.00046,
        "brush_bump": 0.00018,
    }),
    ("silverIngot", "recess", {
        "albedo_stops": [(0.18, "cfd6e0"), (0.52, "ebeff6"), (0.86, "ffffff")],
        "crevice_hex": "474e5c",
        "ao_strength": 0.70,
        "metallic": 0.98,
        "rough_min": 0.13,
        "rough_max": 0.23,
        "cast_bump": 0.00024,
        "brush_bump": 0.00014,
    }),
    ("platinumIngot", "double_groove", {
        "albedo_stops": [(0.18, "4a86c4"), (0.52, "7ab4e8"), (0.86, "bfe4ff")],
        "crevice_hex": "122c4d",
        "ao_strength": 0.76,
        "metallic": 0.96,
        "rough_min": 0.15,
        "rough_max": 0.25,
        "cast_bump": 0.00024,
        "brush_bump": 0.00014,
    }),
    ("goldIngot", "recess", {
        "albedo_stops": [(0.16, "c98d1a"), (0.52, "edb334"), (0.86, "ffdc64")],
        "crevice_hex": "4d2e06",
        "ao_strength": 0.72,
        "metallic": 0.97,
        "rough_min": 0.15,
        "rough_max": 0.25,
        "cast_bump": 0.00030,
        "brush_bump": 0.00015,
    }),
    ("steelIngot", "single_groove", {
        "albedo_stops": [(0.20, "4d5868"), (0.52, "6c7a8e"), (0.84, "8f9eb3")],
        "crevice_hex": "1b2029",
        "ao_strength": 0.74,
        "metallic": 0.91,
        "rough_min": 0.24,
        "rough_max": 0.36,
        "cast_bump": 0.00036,
        "brush_bump": 0.00022,
    }),
]


def main():
    clear_scene()
    scene = bpy.context.scene
    configure_cycles(scene, samples=48)
    setup_bullion_studio(scene)

    objs = []
    for def_id, style, spec in INGOT_SPECS:
        obj = build_ingot_mesh(f"SM_Icon_{def_id}", style=style)
        mat = build_metal_material(f"Mat_Icon_{def_id}", spec)
        obj.data.materials.clear()
        obj.data.materials.append(mat)
        objs.append((def_id, obj))
        render_topdown_icon(obj, ICON_OUT / f"{def_id}.png", 768, 384, azim_deg=-68.0, elev_deg=32.0, fill_ratio=0.89)

    for idx, (_, obj) in enumerate(objs):
        obj.hide_render = False
        obj.location = (0.0, (idx - 2.5) * 0.14, 0.0)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_ROOT / "UnifiedIngotIcons_Master.blend"), compress=True)
    print("[INGOT-ICON] ALL 6 RENDERED & MASTER SAVED", flush=True)


if __name__ == "__main__":
    main()
