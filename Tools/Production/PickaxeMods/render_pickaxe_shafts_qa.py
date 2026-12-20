"""Render multi-angle Cycles QA panels for all 3 custom Pickaxe shafts + real 1P Manny hand Grip x Shaft cross-combos.

Outputs panels into F:/FPSGAMEData/ArtReviews/PickaxeMods_20261220/shaft_panels/.
"""
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector

MASTER_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PickaxeMods20261220/PickaxeMods_Master.blend")
HANDS_BLEND = Path(r"D:/FPS3D/FPSGAME/SourceAssets/RusticPickaxe20260919/RusticPickaxe_TwoHand_Editable.blend")
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/PickaxeMods_20261220")
TMP_DIR = REVIEW_DIR / "shaft_panels"
TMP_DIR.mkdir(parents=True, exist_ok=True)
LONG_HEAD_OFFSET_Z = 0.120


def extract_posed_hands_wpn_space():
    bpy.ops.wm.open_mainfile(filepath=str(HANDS_BLEND))
    scene = bpy.context.scene
    rig = next(o for o in scene.objects if o.type == "ARMATURE")
    action = bpy.data.actions["A_RusticPickaxe_Idle"]
    rig.animation_data.action = action
    if hasattr(action, "slots") and action.slots:
        rig.animation_data.action_slot = action.slots[0]
    scene.frame_set(0)
    deps = bpy.context.evaluated_depsgraph_get()
    rig_eval = rig.evaluated_get(deps)
    arms_eval = bpy.data.objects["SK_Manny_Arms_Export"].evaluated_get(deps)
    arms_me = arms_eval.to_mesh()
    wpn_world = rig_eval.matrix_world @ rig_eval.pose.bones["WPN_root"].matrix
    to_wpn = wpn_world.inverted() @ arms_eval.matrix_world
    verts = [tuple(to_wpn @ v.co) for v in arms_me.vertices]
    faces = [tuple(p.vertices) for p in arms_me.polygons]
    arms_eval.to_mesh_clear()
    return verts, faces


def configure_cycles(scene, width: int, height: int, samples: int = 56):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dev_type in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dev_type
            prefs.get_devices()
            if any(d.type == dev_type for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == dev_type)
                scene.cycles.device = "GPU"
                break
        except Exception:
            pass
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.10


def setup_studio_lighting(scene):
    world = bpy.data.worlds.new("ShaftQAWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.045, 0.048, 0.056, 1.0)
    bg.inputs["Strength"].default_value = 0.85
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    def add_area(name, loc, rot_deg, energy, size, color):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)

    add_area("KeyLight", (-0.95, -1.25, 0.92), (62, 0, -36), 64.0, 0.85, (1.0, 0.95, 0.88))
    add_area("RimLight", (0.95, 0.95, 0.72), (68, 0, 138), 68.0, 0.65, (0.80, 0.89, 1.0))
    add_area("FillLight", (0.95, -1.05, 0.22), (84, 0, 42), 20.0, 1.10, (0.90, 0.94, 1.0))


def point_camera(cam_obj, loc: Vector, target: Vector, lens_mm: float):
    cam_obj.location = loc
    cam_obj.rotation_euler = (target - loc).to_track_quat("-Z", "Y").to_euler()
    cam_obj.data.lens = lens_mm
    cam_obj.data.clip_start = 0.01
    cam_obj.data.clip_end = 50.0


def clone_obj(src_obj, name: str, offset: Vector, rot_z_deg: float = 0.0, shaft_wood_override=None):
    if shaft_wood_override is not None:
        me = src_obj.data.copy()
        for i, m in enumerate(me.materials):
            if m and m.name == "ShaftWood":
                me.materials[i] = shaft_wood_override
        o = bpy.data.objects.new(name, me)
    else:
        o = bpy.data.objects.new(name, src_obj.data)
    bpy.context.collection.objects.link(o)
    o.location = offset
    o.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    return o


def set_visible(objs, vis: bool):
    for o in objs:
        o.hide_render = not vis
        o.hide_viewport = not vis


def make_hands_object(verts, faces):
    me = bpy.data.meshes.new("QA_MannyHands")
    me.from_pydata(verts, [], faces)
    for p in me.polygons:
        p.use_smooth = True
    me.update()
    mat = bpy.data.materials.new("M_QA_Hands")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.31, 0.21, 0.15, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.58
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    me.materials.append(mat)
    obj = bpy.data.objects.new("QA_MannyHands", me)
    bpy.context.collection.objects.link(obj)
    return obj


def main():
    hands_verts, hands_faces = extract_posed_hands_wpn_space()

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    scene = bpy.context.scene
    setup_studio_lighting(scene)

    head = bpy.data.objects["SM_Pickaxe_head_factory"]
    s_factory = bpy.data.objects["SM_Pickaxe_shaft_factory"]
    s_long = bpy.data.objects["SM_Pickaxe_shaft_long_haft"]
    s_ash = bpy.data.objects["SM_Pickaxe_shaft_ash_haft"]
    s_iron = bpy.data.objects["SM_Pickaxe_shaft_ironbound_haft"]

    g_factory = bpy.data.objects["SM_Pickaxe_grip_factory"]
    g_cushion = bpy.data.objects["SM_Pickaxe_grip_cushion_wrap"]
    g_quick = bpy.data.objects["SM_Pickaxe_grip_quick_hands"]
    g_firm = bpy.data.objects["SM_Pickaxe_grip_firm_hands"]

    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = True
            o.hide_viewport = True

    cam_data = bpy.data.cameras.new("ShaftQACam")
    cam = bpy.data.objects.new("ShaftQACam", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam

    mat_walnut = bpy.data.materials["M_PickaxeShaft_Walnut"]
    mat_ash = bpy.data.materials["M_PickaxeShaft_Ash"]
    mat_ironwood = bpy.data.materials["M_PickaxeShaft_Ironwood"]

    # --- SHOT 1: Full 4-Way Length & Silhouette Lineup (Factory Grip + 4 Shafts, unified ShaftWood!) ---
    lineup_objs = []
    spacing = 0.35
    xs = [-1.5 * spacing, -0.5 * spacing, 0.5 * spacing, 1.5 * spacing]
    specs = [
        ("factory", s_factory, 0.0, None),
        ("long", s_long, LONG_HEAD_OFFSET_Z, mat_walnut),
        ("ash", s_ash, 0.0, mat_ash),
        ("iron", s_iron, 0.0, mat_ironwood),
    ]
    for xi, (tag, s_obj, head_dz, sw_mat) in zip(xs, specs):
        off = Vector((xi, 0.0, 0.0))
        lineup_objs.append(clone_obj(head, f"L_h_{tag}", off + Vector((0.0, 0.0, head_dz)), rot_z_deg=24.0))
        lineup_objs.append(clone_obj(s_obj, f"L_s_{tag}", off, rot_z_deg=24.0))
        lineup_objs.append(clone_obj(g_factory, f"L_g_{tag}", off, rot_z_deg=24.0, shaft_wood_override=sw_mat))

    configure_cycles(scene, 1888, 720, samples=56)
    point_camera(cam, Vector((0.0, -2.75, 0.31)), Vector((0.0, 0.0, 0.29)), lens_mm=34.0)
    scene.render.filepath = str(TMP_DIR / "panel_lineup.png")
    bpy.ops.render.render(write_still=True)
    set_visible(lineup_objs, False)

    # --- SHOTS 2-4: Macro Close-ups of Upper Shaft + Head/Grip Joints ---
    configure_cycles(scene, 640, 520, samples=56)
    macro_specs = [
        ("long", s_long, g_cushion, LONG_HEAD_OFFSET_Z, mat_walnut, 28.0, Vector((0.20, -0.62, 0.56)), Vector((0.0, 0.0, 0.53)), 56.0),
        ("ash", s_ash, g_quick, 0.0, mat_ash, 34.0, Vector((0.16, -0.44, 0.50)), Vector((0.0, 0.0, 0.485)), 62.0),
        ("iron", s_iron, g_firm, 0.0, mat_ironwood, 32.0, Vector((0.16, -0.44, 0.50)), Vector((0.0, 0.0, 0.485)), 62.0),
    ]
    for tag, s_obj, g_obj, head_dz, sw_mat, yaw, cam_loc, cam_tgt, lens in macro_specs:
        grp = [
            clone_obj(head, f"M_h_{tag}", Vector((0.0, 0.0, head_dz)), rot_z_deg=yaw),
            clone_obj(s_obj, f"M_s_{tag}", Vector((0.0, 0.0, 0.0)), rot_z_deg=yaw),
            clone_obj(g_obj, f"M_g_{tag}", Vector((0.0, 0.0, 0.0)), rot_z_deg=yaw, shaft_wood_override=sw_mat),
        ]
        point_camera(cam, cam_loc, cam_tgt, lens_mm=lens)
        scene.render.filepath = str(TMP_DIR / f"panel_macro_{tag}.png")
        bpy.ops.render.render(write_still=True)
        set_visible(grp, False)

    # --- SHOTS 5-7: Real 1P Manny Hands Holding 3 Grip x Shaft Synergy Builds ---
    hands_obj = make_hands_object(hands_verts, hands_faces)
    configure_cycles(scene, 640, 520, samples=48)
    combo_specs = [
        ("long", s_long, g_cushion, LONG_HEAD_OFFSET_Z, mat_walnut),
        ("ash", s_ash, g_quick, 0.0, mat_ash),
        ("iron", s_iron, g_firm, 0.0, mat_ironwood),
    ]
    for tag, s_obj, g_obj, head_dz, sw_mat in combo_specs:
        grp = [
            clone_obj(head, f"H_h_{tag}", Vector((0.0, 0.0, head_dz)), rot_z_deg=0.0),
            clone_obj(s_obj, f"H_s_{tag}", Vector((0.0, 0.0, 0.0)), rot_z_deg=0.0),
            clone_obj(g_obj, f"H_g_{tag}", Vector((0.0, 0.0, 0.0)), rot_z_deg=0.0, shaft_wood_override=sw_mat),
        ]
        # Frame both 1P hands + upper custom shaft + pickaxe head seamlessly!
        point_camera(cam, Vector((0.68, -0.68, 0.44)), Vector((-0.01, 0.0, 0.36)), lens_mm=44.0)
        scene.render.filepath = str(TMP_DIR / f"panel_combo_{tag}.png")
        bpy.ops.render.render(write_still=True)
        set_visible(grp, False)

    print("SHAFT_QA_PANELS_OK")


if __name__ == "__main__":
    main()
