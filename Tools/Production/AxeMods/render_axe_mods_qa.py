"""Render comprehensive Cycles QA panels for all 12 modular Lumber Axe parts + 3 full 3-slot dream builds in real 1P Manny right hand."""
import math
from pathlib import Path

import bpy
from mathutils import Vector

MASTER_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/AxeMods20261220/AxeMods_Master.blend")
SPLIT_BLEND = Path(r"D:/FPS3D/FPSGAME/SourceAssets/ToolEnhance20260925/Viewmodel/BattleAxe_SingleHand_Split.blend")
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/AxeMods_20261220")
TMP_DIR = REVIEW_DIR / "qa_panels"
TMP_DIR.mkdir(parents=True, exist_ok=True)
LONG_HEAD_OFFSET_Z = 0.120


def extract_posed_hands_wpn_space():
    bpy.ops.wm.open_mainfile(filepath=str(SPLIT_BLEND))
    scene = bpy.context.scene
    rig = bpy.data.objects["SK_Harvest_Axe_Rig"]
    arms = bpy.data.objects["SK_Manny_Arms_Export"]
    idle_act = next((a for a in bpy.data.actions if "Idle" in a.name), None)
    if idle_act:
        rig.animation_data_create()
        rig.animation_data.action = idle_act
        if hasattr(idle_act, "slots") and idle_act.slots:
            rig.animation_data.action_slot = idle_act.slots[0]
    scene.frame_set(0)
    deps = bpy.context.evaluated_depsgraph_get()
    rig_ev = rig.evaluated_get(deps)
    arms_ev = arms.evaluated_get(deps)
    arms_me = arms_ev.to_mesh()
    wpn_pose = rig_ev.matrix_world @ rig_ev.pose.bones["WPN_root"].matrix
    to_wpn = wpn_pose.inverted() @ arms_ev.matrix_world
    verts = [tuple(to_wpn @ v.co) for v in arms_me.vertices]
    faces = [tuple(p.vertices) for p in arms_me.polygons]
    arms_ev.to_mesh_clear()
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
    scene.view_settings.exposure = -0.05


def setup_studio_lighting(scene):
    world = bpy.data.worlds.new("AxeQAWorld")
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

    add_area("KeyLight", (-1.10, -1.45, 1.05), (58, 0, -34), 80.0, 0.95, (1.0, 0.95, 0.88))
    add_area("RimLight", (1.10, 1.05, 0.85), (65, 0, 138), 85.0, 0.70, (0.80, 0.89, 1.0))
    add_area("FillLight", (1.05, -1.15, 0.30), (80, 0, 42), 26.0, 1.20, (0.90, 0.94, 1.0))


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

    head = bpy.data.objects["SM_Axe_head_factory"]
    s_factory = bpy.data.objects["SM_Axe_shaft_factory"]
    s_long = bpy.data.objects["SM_Axe_shaft_long_haft"]
    s_ash = bpy.data.objects["SM_Axe_shaft_ash_haft"]
    s_iron = bpy.data.objects["SM_Axe_shaft_ironbound_haft"]

    g_factory = bpy.data.objects["SM_Axe_grip_factory"]
    g_cushion = bpy.data.objects["SM_Axe_grip_cushion_wrap"]
    g_quick = bpy.data.objects["SM_Axe_grip_quick_hands"]
    g_firm = bpy.data.objects["SM_Axe_grip_firm_hands"]

    f_wedge = bpy.data.objects["SM_Axe_fitting_wedge_kit"]
    f_whet = bpy.data.objects["SM_Axe_fitting_whetstone_kit"]
    f_lucky = bpy.data.objects["SM_Axe_fitting_lucky_charm"]

    mat_walnut = bpy.data.materials["M_PickaxeShaft_Walnut"]
    mat_ash = bpy.data.materials["M_PickaxeShaft_Ash"]
    mat_ironwood = bpy.data.materials["M_PickaxeShaft_Ironwood"]

    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = True
            o.hide_viewport = True

    cam_data = bpy.data.cameras.new("AxeQACam")
    cam = bpy.data.objects.new("AxeQACam", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam

    # =========================================================================
    # ROW 1: 4 Grips Closeup Lineup (full grip + top/bottom bronze/iron bolsters)
    # =========================================================================
    grip_objs = []
    g_space = 0.175
    g_xs = [-1.5 * g_space, -0.5 * g_space, 0.5 * g_space, 1.5 * g_space]
    for xi, (tag, g_obj) in zip(g_xs, (("factory", g_factory), ("cushion", g_cushion), ("quick", g_quick), ("firm", g_firm))):
        off = Vector((xi, 0.0, 0.0))
        grip_objs.append(clone_obj(s_factory, f"GR_s_{tag}", off, rot_z_deg=-14.0))
        grip_objs.append(clone_obj(g_obj, f"GR_g_{tag}", off, rot_z_deg=-14.0))
    set_visible(grip_objs, True)
    configure_cycles(scene, 1888, 520, samples=56)
    point_camera(cam, Vector((0.0, -1.04, 0.032)), Vector((0.0, 0.0, 0.022)), lens_mm=50.0)
    scene.render.filepath = str(TMP_DIR / "panel_grips_lineup.png")
    bpy.ops.render.render(write_still=True)
    set_visible(grip_objs, False)

    # =========================================================================
    # ROW 2: 4 Full Axe Shafts Lineup (full blade tip to counterweight butt!)
    # =========================================================================
    shaft_objs = []
    s_space = 0.40
    s_xs = [-1.5 * s_space, -0.5 * s_space, 0.5 * s_space, 1.5 * s_space]
    shaft_defs = [
        ("factory", s_factory, 0.0, None),
        ("long",    s_long,    LONG_HEAD_OFFSET_Z, mat_walnut),
        ("ash",     s_ash,     0.0, mat_ash),
        ("iron",    s_iron,    0.0, mat_ironwood),
    ]
    for xi, (tag, s_obj, dz, sw_mat) in zip(s_xs, shaft_defs):
        off = Vector((xi, 0.0, 0.0))
        shaft_objs.append(clone_obj(s_obj, f"SH_s_{tag}", off))
        shaft_objs.append(clone_obj(g_factory, f"SH_g_{tag}", off, shaft_wood_override=sw_mat))
        shaft_objs.append(clone_obj(head, f"SH_h_{tag}", off + Vector((0.0, 0.0, dz))))
    set_visible(shaft_objs, True)
    configure_cycles(scene, 1888, 660, samples=56)
    point_camera(cam, Vector((0.05, -2.55, 0.34)), Vector((0.05, 0.0, 0.28)), lens_mm=48.0)
    scene.render.filepath = str(TMP_DIR / "panel_shafts_lineup.png")
    bpy.ops.render.render(write_still=True)
    set_visible(shaft_objs, False)

    # =========================================================================
    # ROW 3: 3 Fitting Macros (wedge_kit, whetstone_kit, lucky_charm)
    # =========================================================================
    configure_cycles(scene, 640, 520, samples=64)
    macro_specs = [
        ("wedge", f_wedge, Vector((-0.05, -0.36, 0.62)), Vector((0.025, 0.0, 0.575)), 50.0),
        ("whet",  f_whet,  Vector((-0.11, -0.34, 0.51)), Vector((0.015, 0.0, 0.490)), 50.0),
        ("lucky", f_lucky, Vector((-0.13, -0.38, 0.45)), Vector((0.005, 0.0, 0.435)), 48.0),
    ]
    for tag, f_obj, cam_loc, cam_tgt, lens in macro_specs:
        m_objs = [
            clone_obj(head, f"MC_h_{tag}", Vector((0, 0, 0))),
            clone_obj(s_factory, f"MC_s_{tag}", Vector((0, 0, 0))),
            clone_obj(f_obj, f"MC_f_{tag}", Vector((0, 0, 0))),
        ]
        set_visible(m_objs, True)
        point_camera(cam, cam_loc, cam_tgt, lens_mm=lens)
        scene.render.filepath = str(TMP_DIR / f"panel_macro_{tag}.png")
        bpy.ops.render.render(write_still=True)
        set_visible(m_objs, False)

    # =========================================================================
    # ROW 4: 3 Complete 3-Slot Dream Builds in Real 1P Manny Right Hand!
    # =========================================================================
    hands = make_hands_object(hands_verts, hands_faces)
    hands.hide_render = True
    hands.hide_viewport = True

    dream_specs = [
        ("power",   g_firm,    s_iron, f_wedge, 0.0,                mat_ironwood),
        ("speed",   g_quick,   s_ash,  f_whet,  0.0,                mat_ash),
        ("fortune", g_cushion, s_long, f_lucky, LONG_HEAD_OFFSET_Z, mat_walnut),
    ]
    configure_cycles(scene, 640, 540, samples=56)
    for tag, g_obj, s_obj, f_obj, dz, sw_mat in dream_specs:
        d_objs = [
            clone_obj(head, f"DR_h_{tag}", Vector((0, 0, dz))),
            clone_obj(s_obj, f"DR_s_{tag}", Vector((0, 0, 0))),
            clone_obj(g_obj, f"DR_g_{tag}", Vector((0, 0, 0)), shaft_wood_override=sw_mat),
            clone_obj(f_obj, f"DR_f_{tag}", Vector((0, 0, dz))),
            hands,
        ]
        set_visible(d_objs, True)
        z_mid = 0.25 + dz * 0.45
        cam_dist = -1.42 if dz > 0.0 else -1.28
        point_camera(cam, Vector((-0.24, cam_dist, z_mid + 0.14)), Vector((0.02, 0.0, z_mid)), lens_mm=48.0)
        scene.render.filepath = str(TMP_DIR / f"panel_dream_{tag}.png")
        bpy.ops.render.render(write_still=True)
        set_visible(d_objs, False)

    print("AXE_MODS_QA_PANELS_RENDERED_OK")


if __name__ == "__main__":
    main()
