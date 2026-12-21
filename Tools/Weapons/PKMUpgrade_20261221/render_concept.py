"""Render all studio shots for PKM Concept R1 + exact same-camera Legacy PKM comparison using Cycles AgX GPU."""
import os
import math
import bpy
from mathutils import Vector

CONCEPT_BLEND = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PKMUpgrade_20261221\Concept_R2\PKM_Concept_R2.blend"
LEGACY_BLEND = r"D:\FPS3D\FPSGAME\Work\PKMUpgrade_20261221\Audit\legacy_pkm_rest.blend"
OUT_DIR = r"D:\FPS3D\FPSGAME\Work\PKMUpgrade_20261221\Renders_R2"
os.makedirs(OUT_DIR, exist_ok=True)


def setup_cycles_gpu(samples=64):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    sc.cycles.max_bounces = 8
    sc.cycles.diffuse_bounces = 4
    sc.cycles.glossy_bounces = 4
    sc.cycles.transparent_max_bounces = 8

    # Enable OPTIX/CUDA GPU on RTX 3080 Ti
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for dev_type in ('OPTIX', 'CUDA'):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == dev_type]
                if gpus:
                    for d in prefs.devices:
                        d.use = (d.type == dev_type)
                    sc.cycles.device = 'GPU'
                    print(f"CYCLES_GPU_ENABLED: {dev_type} ({len(gpus)} device(s))")
                    break
            except Exception:
                pass
    except Exception as e:
        print(f"GPU setup fallback to CPU: {e}")

    sc.view_settings.view_transform = 'AgX'
    try:
        sc.view_settings.look = 'AgX - Base Contrast'
    except Exception:
        pass
    sc.view_settings.exposure = 0.14
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'


def setup_studio_world_and_lights():
    sc = bpy.context.scene
    # Clean previous lights & cameras
    for o in list(bpy.data.objects):
        if o.type in ('LIGHT', 'CAMERA'):
            bpy.data.objects.remove(o, do_unlink=True)

    # Rich studio reflection environment (bright overhead strip highlights for metallic steel & copper!)
    w = bpy.data.worlds.new("PKM_StudioWorld")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    mix_cam = nt.nodes.new("ShaderNodeMixShader")
    lp = nt.nodes.new("ShaderNodeLightPath")

    # Background visible to camera: crisp dark charcoal-slate gradient
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (0.042, 0.048, 0.058, 1.0)
    bg_cam.inputs["Strength"].default_value = 1.0

    # Reflection/GI world for metals: bright studio softbox sky dome so blued steel & copper gleam naturally!
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.08, 0.09, 0.11, 1.0)
    e1 = ramp.color_ramp.elements.new(0.45)
    e1.color = (0.28, 0.30, 0.34, 1.0)
    e2 = ramp.color_ramp.elements.new(0.68)
    e2.color = (0.95, 0.94, 0.90, 1.0)
    ramp.color_ramp.elements[3].position = 0.95
    ramp.color_ramp.elements[3].color = (1.35, 1.32, 1.25, 1.0)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])

    bg_env = nt.nodes.new("ShaderNodeBackground")
    bg_env.inputs["Strength"].default_value = 0.48
    nt.links.new(ramp.outputs["Color"], bg_env.inputs["Color"])

    nt.links.new(lp.outputs["Is Camera Ray"], mix_cam.inputs["Fac"])
    nt.links.new(bg_env.outputs["Background"], mix_cam.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix_cam.inputs[2])
    nt.links.new(mix_cam.outputs["Shader"], out.inputs["Surface"])

    # Studio 4-Point Area Softbox Rig (cm scale! Weapon is ~120 cm long centered around Y=25, Z=3)
    def add_area(name, loc, target, energy, color, size_x, size_y):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.shape = 'RECTANGLE'
        ld.size = size_x
        ld.size_y = size_y
        ld.energy = energy
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lo.location = Vector(loc)
        direction = Vector(target) - lo.location
        lo.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        return lo

    # Neutral balanced studio softbox rig (lower glare, richer shadow separation, authentic desaturated metal/wood!)
    add_area("Key_OverheadStrip", (-40, 26, 135), (0, 26, 5), 210000.0, (1.0, 0.98, 0.96), 190.0, 55.0)
    add_area("Key_PortSide", (-145, 5, 58), (0, 22, 4), 135000.0, (1.0, 0.98, 0.95), 115.0, 75.0)
    add_area("Key_StbdSide", (145, 42, 58), (0, 22, 4), 135000.0, (0.96, 0.98, 1.0), 115.0, 75.0)
    add_area("Fill_UnderBounce", (-35, 25, -85), (0, 25, 2), 38000.0, (0.92, 0.94, 0.98), 160.0, 80.0)


def render_cam(filepath, loc, target, res_x, res_y, lens=55.0, ortho=False, ortho_scale=130.0, roll_deg=0.0):
    sc = bpy.context.scene
    cam_data = bpy.data.cameras.new("ShotCam")
    cam_data.clip_start = 0.5
    cam_data.clip_end = 2000.0
    if ortho:
        cam_data.type = 'ORTHO'
        cam_data.ortho_scale = ortho_scale
    else:
        cam_data.type = 'PERSP'
        cam_data.lens = lens
    cam_obj = bpy.data.objects.new("ShotCam", cam_data)
    sc.collection.objects.link(cam_obj)
    cam_obj.location = Vector(loc)
    direction = Vector(target) - cam_obj.location
    rot_q = direction.to_track_quat('-Z', 'Y')
    if abs(roll_deg) > 1e-4:
        from mathutils import Quaternion
        rot_q = rot_q @ Quaternion((0, 0, 1), math.radians(roll_deg))
    cam_obj.rotation_euler = rot_q.to_euler()
    sc.camera = cam_obj
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.filepath = filepath
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam_obj, do_unlink=True)
    bpy.data.cameras.remove(cam_data)
    print(f"RENDERED: {os.path.basename(filepath)}")


def render_concept_shots():
    bpy.ops.wm.open_mainfile(filepath=CONCEPT_BLEND)
    setup_cycles_gpu(samples=64)
    setup_studio_world_and_lights()

    # --- Plate 1: Hero Dual-Angle (FULL 120.9cm weapon framed cleanly buttplate-to-flash-hider!) ---
    render_cam(os.path.join(OUT_DIR, "hero_port.png"),
               loc=(-158, -12, 26), target=(0, 24.5, 2.2), res_x=2048, res_y=760, lens=46.0)
    render_cam(os.path.join(OUT_DIR, "hero_stbd.png"),
               loc=(158, 60, 25), target=(0, 24.5, 2.2), res_x=2048, res_y=760, lens=46.0)

    # --- Plate 2: Orthographic 3-View (all HORIZONTAL!) + Full-Frame 1P Gameplay View ---
    render_cam(os.path.join(OUT_DIR, "ortho_port.png"),
               loc=(-180, 24.5, 2.2), target=(0, 24.5, 2.2), res_x=2000, res_y=640, ortho=True, ortho_scale=128.0)
    render_cam(os.path.join(OUT_DIR, "ortho_stbd.png"),
               loc=(180, 24.5, 2.2), target=(0, 24.5, 2.2), res_x=2000, res_y=640, ortho=True, ortho_scale=128.0)
    # Top view rolled +90 deg so the full 120.9 cm PKM lies HORIZONTALLY across the 2000x560 strip!
    render_cam(os.path.join(OUT_DIR, "ortho_top.png"),
               loc=(0, 24.5, 180), target=(0, 24.5, 2.2), res_x=2000, res_y=560, ortho=True, ortho_scale=128.0, roll_deg=90.0)
    # 1P FPS Gameplay View (near-square 1200x1120 filling Plate 02 right panel cleanly!)
    render_cam(os.path.join(OUT_DIR, "fp_view.png"),
               loc=(-6.2, -21.5, 18.6), target=(0.0, 17.5, 10.6), res_x=1200, res_y=1120, lens=40.0)

    # --- Plate 3: Exact Same-Camera Full-Silhouette Comparison (Upgraded Half) ---
    render_cam(os.path.join(OUT_DIR, "cmp_port_new.png"),
               loc=(-168, -6, 18), target=(0, 24.5, 2.2), res_x=1600, res_y=620, lens=48.0)
    render_cam(os.path.join(OUT_DIR, "cmp_stbd_new.png"),
               loc=(168, 55, 18), target=(0, 24.5, 2.2), res_x=1600, res_y=620, lens=48.0)
    render_cam(os.path.join(OUT_DIR, "cmp_fp_new.png"),
               loc=(-9.5, -21.0, 18.8), target=(-0.5, 18.0, 9.5), res_x=1300, res_y=700, lens=42.0)

    # --- Plate 4: 4 Extreme Industrial Macro Close-Ups (96 samples, every hero detail framed cleanly!) ---
    bpy.context.scene.cycles.samples = 96
    # Macro 01: Stamped Receiver Port Flank (rivets, ZiD ПКМ 1974 stamp, safety П/О, dust-cover coil spring, rear sight П-15 & windage drum!)
    render_cam(os.path.join(OUT_DIR, "macro_01_receiver.png"),
               loc=(-33.5, -3.8, 14.8), target=(-0.5, 7.8, 8.6), res_x=1280, res_y=860, lens=58.0)
    # Macro 02: Full 5-Slot Pierced Flash Hider + Front Sight Hood/Drum + 3-Pos Gas Regulator (1-2-3) + Fluted Barrel + Folded Bipod!
    render_cam(os.path.join(OUT_DIR, "macro_02_front_gas.png"),
               loc=(44.0, 99.0, 17.0), target=(0.0, 68.5, 7.2), res_x=1280, res_y=860, lens=46.0)
    # Macro 03: Diamond-Checkered AG-4S Bakelite Grip + Chipped 4BO Olive Box (non-mirrored 7,62 ЛПС stencil) + Silver-Tip Belt!
    render_cam(os.path.join(OUT_DIR, "macro_03_box_belt_grip.png"),
               loc=(43.0, -14.0, 2.0), target=(1.5, 11.2, -1.6), res_x=1280, res_y=860, lens=45.0)
    # Macro 04: Full Laminated Birchwood Skeleton Stock + Steel Ferrule + Flip-Up Shoulder Rest + Ribbed Steel Buttplate + Sling Swivel!
    render_cam(os.path.join(OUT_DIR, "macro_04_stock_buttplate.png"),
               loc=(-41.0, -56.0, 15.0), target=(0.0, -21.5, 3.0), res_x=1280, res_y=860, lens=50.0)


def render_legacy_comparison_shots():
    bpy.ops.wm.open_mainfile(filepath=LEGACY_BLEND)
    setup_cycles_gpu(samples=48)
    setup_studio_world_and_lights()

    # Exact identical camera positions as cmp_*_new.png!
    render_cam(os.path.join(OUT_DIR, "cmp_port_old.png"),
               loc=(-168, -6, 18), target=(0, 24.5, 2.2), res_x=1600, res_y=620, lens=48.0)
    render_cam(os.path.join(OUT_DIR, "cmp_stbd_old.png"),
               loc=(168, 55, 18), target=(0, 24.5, 2.2), res_x=1600, res_y=620, lens=48.0)
    render_cam(os.path.join(OUT_DIR, "cmp_fp_old.png"),
               loc=(-9.5, -21.0, 18.8), target=(-0.5, 18.0, 9.5), res_x=1300, res_y=700, lens=42.0)


if __name__ == "__main__":
    render_concept_shots()
    render_legacy_comparison_shots()
    print("ALL_PKM_CONCEPT_RENDERS_DONE")
