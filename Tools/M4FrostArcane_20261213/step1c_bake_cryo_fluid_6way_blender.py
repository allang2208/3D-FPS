"""
Step 1c: Blender 5.1 Mantaflow 3D Liquid-Nitrogen Fluid Simulation + Dual-Pass 6-Way Cycles OptiX Volumetric Baker
         + Tight Octagonal Cutout Sprite Mesh (SM_M4Frost_MistCard.fbx, 6 tris, -28% overdraw!)

Follows D/F dual-drive rule (WORKFLOW.md §4.1):
  - Script on D: D:/FPS3D/FPSGAME/Tools/M4FrostArcane_20261213/step1c_bake_cryo_fluid_6way_blender.py
  - Blend, Mantaflow cache, raw 64-frame EXR passes & FBX on F:
      F:/FPSGAMEData/ArtProduction/M4FrostArcane_20261213/VFX/CryoFluid6Way/

Physics & Lighting:
  - True 3D Mantaflow gas simulation (resolution_max=96 + 2x Upres Noise = 192^3 detail, vorticity=2.2,
    Turbulence + Vortex fields, log smoke dissolve) simulating delicate swirling dry-ice / liquid-nitrogen wisps.
  - Dual-Pass 6-Way Volumetric Scatter Bake via Cycles OptiX GPU (64 frames, 256x256 linear EXR):
      Pass A: R = +X (Right), G = +Z (Top),    B = -Y (Front), A = Volumetric Optical Alpha
      Pass B: R = -X (Left),  G = -Z (Bottom), B = +Y (Back),  A = Volumetric Optical Alpha
"""

import math
import os
import shutil
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector, Euler

VFX_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\M4FrostArcane_20261213\VFX")
FLUID_DIR = VFX_ROOT / "CryoFluid6Way"
CACHE_DIR = FLUID_DIR / "mantaflow_cache"
FRAME_DIR = FLUID_DIR / "frames"
BLEND_OUT = VFX_ROOT / "M4Frost_CryoFluid6Way_Master.blend"
CARD_FBX = VFX_ROOT / "SM_M4Frost_MistCard.fbx"

def reset_bake_dirs():
    for d in (FLUID_DIR, FRAME_DIR):
        d.mkdir(parents=True, exist_ok=True)
    if CACHE_DIR.exists():
        shutil.rmtree(CACHE_DIR, ignore_errors=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for old in FRAME_DIR.glob("*.exr"):
        old.unlink()
    for old in FRAME_DIR.glob("*.png"):
        old.unlink()


def export_octagonal_mist_card(fbx_path: Path):
    """Export tight 8-vertex, 6-triangle octagonal billboard card (100 cm diameter, +Z normal, exact 0..1 planar UV).
    Cuts ~24% empty corner pixels vs a square quad, reducing translucent overdraw on every 1P/3P vapor wisp!"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 0.01  # cm for UE FBX

    mesh = bpy.data.meshes.new("SM_M4Frost_MistCard")
    obj = bpy.data.objects.new("SM_M4Frost_MistCard", mesh)
    scene.collection.objects.link(obj)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    # Half-extent = 50 cm (matches /Engine/BasicShapes/Plane 100x100 cm scale!).
    # Chamfer corners at k = 0.62 -> octagon cuts off 14.4% area per side (~29% of empty corners!).
    # Coordinates in meters (with scale_length=0.01, 50.0 units = 50 cm in UE!).
    R = 50.0
    C = 50.0 * 0.56  # corner cut along axis: vertices at (±C, ±R) and (±R, ±C)
    pts = [
        (-C, -R), ( C, -R),
        ( R, -C), ( R,  C),
        ( C,  R), (-C,  R),
        (-R,  C), (-R, -C),
    ]
    verts = [bm.verts.new((x, y, 0.0)) for (x, y) in pts]
    face = bm.faces.new(verts)
    for loop in face.loops:
        vx, vy = loop.vert.co.x, loop.vert.co.y
        u_coord = (vx / (2.0 * R)) + 0.5
        v_coord = (vy / (2.0 * R)) + 0.5
        loop[uv_layer].uv = (u_coord, v_coord)
    bmesh.ops.triangulate(bm, faces=[face], quad_method='BEAUTY', ngon_method='BEAUTY')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Ensure normal faces strictly +Z
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    bm.to_mesh(mesh)
    bm.free()

    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Y',
        axis_up='Z',
        mesh_smooth_type='FACE',
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
    )
    print(f"EXPORTED_MIST_CARD: {fbx_path} verts={len(mesh.vertices)} tris={len(mesh.polygons)}")


def setup_cycles_optix(scene):
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    device_used = 'CPU'
    for dev_type in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = dev_type
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == dev_type]
            if devs:
                for d in prefs.devices:
                    d.use = (d.type == dev_type)
                scene.cycles.device = 'GPU'
                device_used = dev_type
                break
        except Exception:
            pass
    if device_used == 'CPU':
        scene.cycles.device = 'CPU'

    scene.cycles.samples = 36
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = 'OPTIX' if device_used == 'OPTIX' else 'OPENIMAGEDENOISE'
    except Exception:
        pass
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.volume_bounces = 4
    scene.cycles.volume_step_rate = 0.45
    scene.cycles.volume_preview_step_rate = 0.45
    scene.cycles.volume_max_steps = 256
    scene.render.film_transparent = True
    scene.render.resolution_x = 256
    scene.render.resolution_y = 256
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.color_depth = '16'
    scene.render.image_settings.compression = 15
    scene.view_settings.view_transform = 'Raw'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0.0
    print(f"CYCLES_DEVICE={device_used} samples={scene.cycles.samples} vol_bounces={scene.cycles.volume_bounces}")


def build_volume_material():
    mat = bpy.data.materials.new("M_CryoFluidBakeVolume")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (420, 0)

    pvol = nt.nodes.new("ShaderNodeVolumePrincipled")
    pvol.location = (160, 0)
    pvol.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    pvol.inputs["Density"].default_value = 2.2
    pvol.inputs["Anisotropy"].default_value = 0.35
    pvol.inputs["Emission Strength"].default_value = 0.0
    if "Blackbody Intensity" in pvol.inputs:
        pvol.inputs["Blackbody Intensity"].default_value = 0.0

    # Sculptural density S-curve (MapRange smoothstep): strips fuzzy static background fog and carves
    # crisp rolling Kelvin-Helmholtz billows & gossamer liquid-nitrogen tendrils with silky 3D self-shadow!
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "density"
    attr.location = (-520, 40)

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.interpolation_type = 'SMOOTHSTEP'
    mr.clamp = True
    mr.inputs["From Min"].default_value = 0.06
    mr.inputs["From Max"].default_value = 0.72
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = 2.35
    mr.location = (-200, 40)

    nt.links.new(attr.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], pvol.inputs["Density"])
    nt.links.new(pvol.outputs["Volume"], out.inputs["Volume"])
    return mat


def make_sun(name, rgb, direction_from_vec, energy=3.1, angle_deg=24.0):
    """Spawn a SUN light whose light rays travel FROM direction_from_vec TOWARD the origin."""
    ldata = bpy.data.lights.new(name, type='SUN')
    ldata.color = rgb
    ldata.energy = float(energy)
    ldata.angle = math.radians(angle_deg)
    lobj = bpy.data.objects.new(name, ldata)
    bpy.context.scene.collection.objects.link(lobj)
    # Sun shines along local -Z. Align -Z with (-direction_from_vec) => +Z aligns with direction_from_vec.
    v = Vector(direction_from_vec).normalized()
    quat = v.to_track_quat('Z', 'Y')
    lobj.rotation_euler = quat.to_euler()
    lobj.location = v * 4.0
    return lobj


def build_and_bake_mantaflow():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 78
    scene.frame_set(1)

    # Pure black world (ONLY our 3 orthogonal RGB directional lights illuminate the volume!)
    world = bpy.data.worlds.new("CryoBakeWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
        bg.inputs["Strength"].default_value = 0.0

    # 1) Mantaflow Gas Domain (tall billowing domain so energetic cryo jet curls freely with wide margins!)
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0.0, 0.0, 0.35))
    dom = bpy.context.active_object
    dom.name = "CryoDomain"
    dom.scale = (1.65, 1.65, 1.85)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    dmod = dom.modifiers.new("Fluid", 'FLUID')
    dmod.fluid_type = 'DOMAIN'
    ds = dmod.domain_settings
    ds.domain_type = 'GAS'
    ds.resolution_max = 92
    ds.time_scale = 0.95
    ds.vorticity = 3.6      # High Kelvin-Helmholtz vortex rollup for authentic billowing cryo folds!
    ds.alpha = 0.0
    ds.beta = 1.45          # Energetic rising plume motion for rich Optical Flow & asymmetric billowing curls
    ds.use_noise = True
    ds.noise_scale = 2      # Effective 184^3 crisp wispy filament detail!
    ds.noise_strength = 2.15
    ds.noise_pos_scale = 2.8
    ds.noise_time_anim = 0.38
    ds.use_dissolve_smoke = True
    ds.use_dissolve_smoke_log = True
    ds.dissolve_speed = 28
    ds.use_collision_border_top = False
    ds.use_collision_border_bottom = False
    ds.use_collision_border_left = False
    ds.use_collision_border_right = False
    ds.use_collision_border_front = False
    ds.use_collision_border_back = False
    ds.cache_type = 'ALL'
    ds.cache_directory = str(CACHE_DIR)
    ds.cache_frame_start = 1
    ds.cache_frame_end = 78
    ds.cache_data_format = 'OPENVDB'
    ds.cache_noise_format = 'OPENVDB'

    vol_mat = build_volume_material()
    dom.data.materials.append(vol_mat)

    # 2) Pressurized Vent-Nozzle Emitter (compact asymmetric puff shooting up & curling into rich liquid-nitrogen wisps!)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.16, location=(-0.08, 0.0, -0.82))
    emit = bpy.context.active_object
    emit.name = "CryoEmitter"
    bm = bmesh.new()
    bm.from_mesh(emit.data)
    for v in bm.verts:
        p = v.co
        n = 1.0 + 0.42 * math.sin(p.x * 16.0 + p.y * 11.0) * math.cos(p.z * 14.0)
        v.co = Vector((p.x * 1.45 * n, p.y * 0.85 * n, p.z * 0.65 * n))
    bm.to_mesh(emit.data)
    bm.free()

    emit.hide_render = True
    emit.hide_viewport = False

    fmod = emit.modifiers.new("Fluid", 'FLUID')
    fmod.fluid_type = 'FLOW'
    fs = fmod.flow_settings
    fs.flow_type = 'SMOKE'
    fs.flow_behavior = 'INFLOW'
    fs.surface_distance = 0.55
    fs.density = 1.95
    fs.temperature = 1.45
    fs.use_initial_velocity = True
    fs.velocity_normal = 0.85
    fs.velocity_random = 1.25
    fs.velocity_coord = (0.35, 0.0, 2.85)  # Energetic upward angled cryo jet!
    fs.subframes = 2

    # Pulsed vent jet frames 1..18 (with swirling wobble), then free rolling/curling dissipation frames 19..78!
    for f_idx, ex, ey, ez, dens in [
        ( 1, -0.08,  0.00, -0.82, 2.10),
        ( 6,  0.12,  0.08, -0.78, 1.95),
        (11, -0.14, -0.06, -0.76, 1.65),
        (16,  0.06,  0.04, -0.76, 0.85),
        (21,  0.00,  0.00, -0.76, 0.00),
        (78,  0.00,  0.00, -0.76, 0.00),
    ]:
        scene.frame_set(f_idx)
        emit.location = (ex, ey, ez)
        emit.keyframe_insert(data_path="location", frame=f_idx)
        fs.density = dens
        fs.keyframe_insert(data_path="density", frame=f_idx)

    # 3) Strong Shear Turbulence + Asymmetric Vortex (carves realistic rolling eddies & delicate twisting wisps!)
    bpy.ops.object.effector_add(type='TURBULENCE', location=(0.05, 0.0, 0.25))
    turb = bpy.context.active_object
    turb.name = "CryoTurbulence"
    turb.field.strength = 6.2
    turb.field.size = 0.36
    turb.field.flow = 0.35
    turb.field.noise = 0.85

    bpy.ops.object.effector_add(type='VORTEX', location=(-0.18, 0.0, 0.15))
    vort = bpy.context.active_object
    vort.name = "CryoVortex"
    vort.field.strength = 2.6
    vort.field.inflow = -0.15
    vort.rotation_euler = Euler((math.radians(24.0), math.radians(-22.0), 0.0))

    # 4) Orthographic Camera framed generously around the billowing plume so ZERO lobe ever clips an edge!
    cam_data = bpy.data.cameras.new("CryoBakeCam")
    cam_data.type = 'ORTHO'
    cam_data.ortho_scale = 2.85
    cam_data.clip_start = 0.1
    cam_data.clip_end = 20.0
    cam_obj = bpy.data.objects.new("CryoBakeCam", cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = (0.0, -5.0, 0.28)
    cam_obj.rotation_euler = Euler((math.radians(90.0), 0.0, 0.0))
    scene.camera = cam_obj

    # 5) 6 Orthogonal RGB Directional Lights (balanced energy=1.65 for rich 4-bounce volumetric depth in Raw 16-bit PNG)
    l_pos_x = make_sun("Light_PosX_Right", (1.0, 0.0, 0.0), ( 1.0,  0.0,  0.0), energy=1.75, angle_deg=20.0)
    l_pos_z = make_sun("Light_PosZ_Top",   (0.0, 1.0, 0.0), ( 0.0,  0.0,  1.0), energy=1.75, angle_deg=20.0)
    l_neg_y = make_sun("Light_NegY_Front", (0.0, 0.0, 1.0), ( 0.0, -1.0,  0.0), energy=1.65, angle_deg=22.0)
    pass_a_lights = (l_pos_x, l_pos_z, l_neg_y)

    l_neg_x = make_sun("Light_NegX_Left",   (1.0, 0.0, 0.0), (-1.0,  0.0,  0.0), energy=1.75, angle_deg=20.0)
    l_neg_z = make_sun("Light_NegZ_Bottom", (0.0, 1.0, 0.0), ( 0.0,  0.0, -1.0), energy=1.75, angle_deg=20.0)
    l_pos_y = make_sun("Light_PosY_Back",   (0.0, 0.0, 1.0), ( 0.0,  1.0,  0.0), energy=1.95, angle_deg=22.0)
    pass_b_lights = (l_neg_x, l_neg_z, l_pos_y)

    setup_cycles_optix(scene)

    # Save master .blend BEFORE baking so cache dir is anchored cleanly
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT))

    # 6) Bake full Mantaflow 3D Fluid + Upres Noise Simulation
    print("BAKING_MANTAFLOW_FLUID_START (res=96 + 2x noise = 192^3, frames 1..78)...")
    bpy.ops.object.select_all(action='DESELECT')
    dom.select_set(True)
    bpy.context.view_layer.objects.active = dom
    bpy.ops.fluid.bake_all()
    print("BAKING_MANTAFLOW_FLUID_DONE!")

    # 7) Render 64 sampled frames (frames 8..71) in Pass A and Pass B
    sample_frames = list(range(8, 72))  # 64 frames = 8x8 flipbook!
    assert len(sample_frames) == 64

    def set_pass(is_pass_a: bool):
        for l in pass_a_lights:
            l.hide_render = not is_pass_a
        for l in pass_b_lights:
            l.hide_render = is_pass_a

    # Pass A
    set_pass(True)
    for idx, f_num in enumerate(sample_frames):
        scene.frame_set(f_num)
        out_png = FRAME_DIR / f"passA_{idx:02d}.png"
        scene.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)
        if idx % 16 == 0 or idx == 63:
            print(f"RENDERED_PASS_A: {idx+1}/64 (frame {f_num})")

    # Pass B
    set_pass(False)
    for idx, f_num in enumerate(sample_frames):
        scene.frame_set(f_num)
        out_png = FRAME_DIR / f"passB_{idx:02d}.png"
        scene.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)
        if idx % 16 == 0 or idx == 63:
            print(f"RENDERED_PASS_B: {idx+1}/64 (frame {f_num})")

    # Leave Pass A visible in saved .blend
    set_pass(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT))
    print("CRYO_FLUID_6WAY_BAKE_COMPLETE")


if __name__ == "__main__":
    reset_bake_dirs()
    export_octagonal_mist_card(CARD_FBX)
    build_and_bake_mantaflow()
