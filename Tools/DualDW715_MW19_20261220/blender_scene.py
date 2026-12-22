"""Shared Blender 5.1 EEVEE Dual Dan Wesson 715 Scene Builder (Hero Chrome DW715 + Clean V9 Bare Hands).

Loads DW715_Basilisk_R2.blend directly (retaining all photoreal chrome/rubber/brass/copper hero PBR materials),
clones SK_DW715_Manny + hero gun meshes into independent Right & Left rigs, replaces the arm mesh with TRUE
clean symmetric V9 open-hand bare-arm meshes (NJ.raw), and provides fast frame posing from 60 Hz .npz clips.
"""
from pathlib import Path
import sys
import bpy
import numpy as np
from mathutils import Vector, Quaternion

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
CLIPS = WORK / "Clips"

DW715_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DW715_Basilisk_20261219\R2\DW715_Basilisk_R2.blend")

sys.path.insert(0, str(PROJECT / "Tools/DualAkimboMW19_20261220"))
from export_fbx import build_clean_v9_arm_object

SKIN_RGBA = (0.64, 0.44, 0.34, 1.0)
SLEEVE_RGBA = (0.11, 0.12, 0.14, 1.0)


def _configure_world_and_lights(sc):
    """Crisp ColdSteel studio softbox lighting + bright environment reflection lobes for photoreal chrome."""
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.render.image_settings.file_format = "PNG"

    # Rich studio reflection world (dark navy/slate floor + bright overhead softbox gradient for chrome reflections!)
    world = bpy.data.worlds.new("DW715_StudioWorld")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs[0].default_value = (0.045, 0.055, 0.072, 1.0)
    bg_cam.inputs[1].default_value = 1.0

    # Procedural studio HDRI-like reflection gradient for non-camera rays (chrome reflections!)
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.05, 0.06, 0.08, 1.0)
    ramp.color_ramp.elements[1].position = 0.55
    ramp.color_ramp.elements[1].color = (0.35, 0.39, 0.45, 1.0)
    e2 = ramp.color_ramp.elements.new(0.82)
    e2.color = (1.35, 1.38, 1.42, 1.0)
    e3 = ramp.color_ramp.elements.new(0.96)
    e3.color = (0.55, 0.60, 0.68, 1.0)
    bg_refl = nt.nodes.new("ShaderNodeBackground")
    bg_refl.inputs[1].default_value = 1.35

    lp = nt.nodes.new("ShaderNodeLightPath")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg_refl.inputs["Color"])
    nt.links.new(lp.outputs["Is Camera Ray"], mix_sh.inputs["Fac"])
    nt.links.new(bg_refl.outputs["Background"], mix_sh.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    # Remove old lights and place balanced dual-revolver studio softboxes
    for o in list(bpy.data.objects):
        if o.type == "LIGHT":
            bpy.data.objects.remove(o, do_unlink=True)

    for name, loc, tgt, energy, size, color in [
        ("StudioKey", (0.38, -0.55, 0.65), (0.0, -0.40, -0.10), 42.0, 0.65, (1.0, 0.96, 0.91)),
        ("StudioFill", (-0.52, -0.42, 0.32), (0.0, -0.40, -0.10), 24.0, 0.70, (0.86, 0.93, 1.0)),
        ("StudioRim", (0.0, -1.05, 0.42), (0.0, -0.35, -0.10), 40.0, 0.55, (0.98, 0.99, 1.0)),
        ("StudioUnder", (0.0, -0.20, -0.45), (0.0, -0.40, -0.05), 10.0, 0.80, (0.78, 0.85, 0.95)),
    ]:
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def _ensure_clean_hand_materials():
    """Create 3 clean dedicated materials for NJ.raw bare arms: 0=UpperSleeve, 1=ForearmSkin, 2=BareHandSkin."""
    skin_rgba = (0.42, 0.25, 0.18, 1.0)
    specs = [
        ("Mat_V9_UpperSleeve", (0.07, 0.08, 0.10, 1.0), 0.78, 0.0),
        ("Mat_V9_ForearmSkin", skin_rgba, 0.56, 0.12),
        ("Mat_V9_BareHandSkin", skin_rgba, 0.54, 0.14),
    ]
    out_names = []
    for mname, rgba, rough, sss in specs:
        m = bpy.data.materials.get(mname) or bpy.data.materials.new(mname)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = 0.0
        bsdf.inputs["Roughness"].default_value = rough
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.30 if sss > 0.0 else 0.40
        if sss > 0.0 and "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = sss
            if "Subsurface Radius" in bsdf.inputs:
                bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.32, 0.18)
            if "Subsurface Scale" in bsdf.inputs:
                bsdf.inputs["Subsurface Scale"].default_value = 0.006
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        out_names.append(mname)
    return out_names


def _clone_rig_and_gun(src_rig, suffix):
    """Deep-clone SK_DW715_Manny armature and all hero DW715 mesh children (relinking Armature modifiers)."""
    sc = bpy.context.scene
    new_rig = src_rig.copy()
    new_rig.data = src_rig.data.copy()
    new_rig.data.name = f"SK_DW715_{suffix}"
    new_rig.name = f"Rig_DW715_{suffix}"
    sc.collection.objects.link(new_rig)
    new_rig.animation_data_clear()
    new_rig.matrix_world = src_rig.matrix_world.copy()
    bpy.context.view_layer.update()
    for pb in new_rig.pose.bones:
        pb.rotation_mode = "QUATERNION"

    gun_objs = []
    for ob in list(bpy.data.objects):
        if ob.parent != src_rig or ob.type != "MESH":
            continue
        if ob.name.startswith("DW715_Loader") or ob.name == "SK_Manny_Arms_Export":
            continue
        dup = ob.copy()
        dup.data = ob.data.copy()
        dup.name = f"{ob.name}_{suffix}"
        sc.collection.objects.link(dup)
        dup.parent = new_rig
        dup.matrix_parent_inverse = ob.matrix_parent_inverse.copy()
        for mod in dup.modifiers:
            if mod.type == "ARMATURE":
                mod.object = new_rig
        gun_objs.append(dup)
    return new_rig, gun_objs


def build_dual_dw715_scene(res_x=1280, res_y=720, lens=18.0):
    """Build complete Dual DW715 Blender 5.1 EEVEE scene with R & L hero chrome revolvers + clean V9 bare hands."""
    bpy.ops.wm.open_mainfile(filepath=str(DW715_BLEND))
    sc = bpy.context.scene

    # Clear all pre-existing actions/drivers/cameras on source rig
    src_rig = bpy.data.objects["SK_DW715_Manny"]
    src_rig.animation_data_clear()
    for o in list(bpy.data.objects):
        if o.type == "CAMERA":
            bpy.data.objects.remove(o, do_unlink=True)

    # Remove loader meshes and old arm mesh from source rig BEFORE cloning
    for o in list(bpy.data.objects):
        if o.type == "MESH" and (o.name.startswith("DW715_Loader") or o.name == "SK_Manny_Arms_Export"):
            bpy.data.objects.remove(o, do_unlink=True)

    mat_names = _ensure_clean_hand_materials()

    # Build L rig as full clone, then rename original rig as R rig
    rig_l, guns_l = _clone_rig_and_gun(src_rig, "L")
    rig_r = src_rig
    rig_r.name = "Rig_DW715_R"
    rig_r.data.name = "SK_DW715_R"
    for pb in rig_r.pose.bones:
        pb.rotation_mode = "QUATERNION"
    guns_r = [o for o in bpy.data.objects if o.parent == rig_r and o.type == "MESH"]

    # Attach TRUE clean symmetric V9 open-hand bare-arm meshes (NJ.raw!) to BOTH R and L rigs!
    arm_r = build_clean_v9_arm_object(rig_r, "r", mat_names)
    arm_l = build_clean_v9_arm_object(rig_l, "l", mat_names)

    # Setup crisp studio lighting + world reflections
    _configure_world_and_lights(sc)
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y

    # Main 1P GameCamera (UE export space: -Y forward, -X right, +Z up -> origin looking down -Y!)
    cam_d = bpy.data.cameras.new("Cam_1P")
    cam_d.lens = lens
    cam_d.sensor_width = 36.0
    cam_d.clip_start = 0.01
    cam_d.clip_end = 10.0
    cam = bpy.data.objects.new("Cam_1P", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = (0.0, 0.0, 0.0)
    cam.rotation_euler = (np.radians(90.0), 0.0, np.radians(180.0))

    rig_npz = np.load(CLIPS / "rig.npz")
    bone_names = rig_npz["names"].tolist()
    return dict(
        scene=sc,
        cam=cam,
        rig_r=rig_r,
        rig_l=rig_l,
        guns_r=guns_r,
        guns_l=guns_l,
        arm_r=arm_r,
        arm_l=arm_l,
        bone_names=bone_names,
    )


_CLIP_CACHE = {}


def load_clip(side, role):
    key = (side, role)
    if key not in _CLIP_CACHE:
        d = np.load(CLIPS / side / f"{role}.npz")
        _CLIP_CACHE[key] = (d["channels"], d["scales"])
    return _CLIP_CACHE[key]


def pose_rig_frame(rig, bone_names, channels, scales, frame_idx):
    """Apply exact 60 Hz channel pose & scale onto Blender armature pose bones."""
    f = int(np.clip(frame_idx, 0, len(channels) - 1))
    ch = channels[f]
    sc = scales[f]
    p_bones = rig.pose.bones
    for i, bn in enumerate(bone_names):
        pb = p_bones.get(bn)
        if pb is None:
            continue
        pb.location = (float(ch[i, 0]), float(ch[i, 1]), float(ch[i, 2]))
        pb.rotation_quaternion = Quaternion((float(ch[i, 3]), float(ch[i, 4]), float(ch[i, 5]), float(ch[i, 6])))
        s = float(sc[i])
        pb.scale = (s, s, s)


def set_side_visible(objs, vis):
    for o in objs:
        o.hide_render = not vis
        o.hide_viewport = not vis
