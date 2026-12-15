"""Step 3C (Blender-side, zero PIL dependency):
1. Export 6 modular pivot-at-origin rotating ring & energy-trail FBXs ready for UE 5.8 WPN_root attachment.
2. Render 48-frame seamless loop Cycles OptiX Macro frames + 36-frame 1P Rear-Quarter frames
   showing the triple concentric gimbal rings + holographic cyan arc trails in motion!
"""
import math
from pathlib import Path
import bpy
from mathutils import Vector

PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16AstralOrrery_20261215")
SHADED_BLEND = PROD / "Source" / "M16_AstralOrrery_V4_Shaded.blend"
EXPORT_RINGS_DIR = PROD / "Exports" / "AnimRings"
FRAMES_DIR = PROD / "AnimFrames"
for d in (EXPORT_RINGS_DIR, FRAMES_DIR / "Macro", FRAMES_DIR / "1P"):
    d.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(SHADED_BLEND))
scene = bpy.context.scene
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type in ("OPTIX", "CUDA"))
    scene.cycles.device = "GPU"
except Exception:
    scene.cycles.device = "CPU"
scene.cycles.samples = 36
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 6
scene.cycles.transmission_bounces = 6
scene.cycles.transparent_max_bounces = 6
scene.render.image_settings.file_format = "PNG"

# Boost holographic spin trail emission slightly so the sweeping cyan rotation arcs read unmistakably in motion!
if "M_M16Astral_SpinTrail" in bpy.data.materials:
    nt = bpy.data.materials["M_M16Astral_SpinTrail"].node_tree
    for n in nt.nodes:
        if n.type == "EMISSION":
            n.inputs["Strength"].default_value = 5.2

# 1. Export clean pivot-centered modular FBXs (local origin 0,0,0, zero rotation) for direct UE 5.8 runtime!
MODULAR_EXPORT_MAP = {
    "SM_M16Astral_Ring1_InnerGold.fbx":   ["AO_GyroRing1_InnerGold"],
    "SM_M16Astral_Ring2_MidPlatinum.fbx": ["AO_GyroRing2_MidPlatinum"],
    "SM_M16Astral_Ring3_OuterHalo.fbx":   ["AO_GyroRing3_OuterHalo"],
    "SM_M16Astral_SpinTrail_Inner.fbx":   ["AO_GyroTrail_InnerA", "AO_GyroTrail_InnerB"],
    "SM_M16Astral_SpinTrail_Mid.fbx":     ["AO_GyroTrail_MidA", "AO_GyroTrail_MidB"],
    "SM_M16Astral_OrbCore.fbx":           ["AO_StarCore_InnerHeart", "AO_StarCore_OuterOrb"],
}
for fbx_name, ob_names in MODULAR_EXPORT_MAP.items():
    bpy.ops.object.select_all(action="DESELECT")
    clones = []
    for n in ob_names:
        if n in bpy.data.objects:
            src = bpy.data.objects[n]
            c = src.copy()
            c.data = src.data.copy()
            c.animation_data_clear()
            c.location = (0.0, 0.0, 0.0)
            c.rotation_euler = (0.0, 0.0, 0.0)
            bpy.context.scene.collection.objects.link(c)
            c.select_set(True)
            clones.append(c)
    if clones:
        bpy.context.view_layer.objects.active = clones[0]
        bpy.ops.export_scene.fbx(
            filepath=str(EXPORT_RINGS_DIR / fbx_name),
            use_selection=True,
            apply_unit_scale=True,
            global_scale=1.0,
            mesh_smooth_type="FACE",
            use_mesh_modifiers=False,
            bake_anim=False,
        )
        print(f"EXPORTED_MODULAR_RING_FBX: {EXPORT_RINGS_DIR / fbx_name}", flush=True)
        for c in clones:
            bpy.data.objects.remove(c, do_unlink=True)

core_light = bpy.data.objects.get("CoreStarlightBounce")
cam = scene.camera
cam_data = cam.data


def render_sequence(tag, cam_loc, target, lens, n_frames, res_x, res_y, frame_dir):
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    cam_data.lens = lens
    cam.location = Vector(cam_loc)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()

    for i in range(n_frames):
        f_exact = 1.0 + 48.0 * (i / float(n_frames))
        f_int = int(math.floor(f_exact))
        f_sub = f_exact - f_int
        scene.frame_set(f_int, subframe=f_sub)
        if core_light:
            phase = 2.0 * math.pi * (i / float(n_frames))
            core_light.data.energy = 2.8 + 0.85 * math.sin(phase * 2.0)
        p = frame_dir / f"frame_{i:03d}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
    print(f"RENDERED_SEQ[{tag}]: {n_frames} frames -> {frame_dir}", flush=True)


render_sequence(
    "Macro",
    cam_loc=(0.35, -0.255, 0.132),
    target=(0.0, -0.184, 0.0935),
    lens=58,
    n_frames=48,
    res_x=768,
    res_y=432,
    frame_dir=FRAMES_DIR / "Macro",
)
render_sequence(
    "1P",
    cam_loc=(0.38, 0.28, 0.245),
    target=(0.0, -0.23, 0.090),
    lens=48,
    n_frames=36,
    res_x=768,
    res_y=432,
    frame_dir=FRAMES_DIR / "1P",
)
print("STEP3C_BLENDER_FRAMES_COMPLETE", flush=True)
