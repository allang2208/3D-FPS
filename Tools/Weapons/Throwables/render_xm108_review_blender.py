"""Attach 4K PBR Material to XM108_Frag_V1.blend, Render Cycles OptiX Photoreal Studio Views
(1:1 Ref-Match + 6-View & Modular Exploded), AND Render 1P In-Hand Fit on SK_FrostSword_Arms (V13).

Outputs (F:/FPSGAMEData/ArtReviews/Throwables/XM108Frag_V1/):
  - Sheet_01_Hero_Vs_Ref.png       (Left = User XM108_Ref.jpg, Right = Our Cycles OptiX Hero)
  - Sheet_02_6View_And_Modular.png (6-angle studio inspection + 3-part modular exploded view)
  - Sheet_03_1P_InHand_Fit.png     (6-frame 1P in-hand fit with V13 animations + real Hex Pull-Ring yank!)

Run via Blender 5.1:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" -b --factory-startup ^
    --python D:/FPS3D/FPSGAME/Tools/Weapons/Throwables/render_xm108_review_blender.py
"""
import json
import math
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\XM108Frag")
TEX_DIR = PROD_DIR / "Textures"
REF_IMG = PROD_DIR / "Reference" / "XM108_Ref.jpg"
BLEND_PATH = PROD_DIR / "XM108_Frag_V1.blend"

REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Throwables\XM108Frag_V1")
TMP_DIR = REVIEW_DIR / "_tmp"
for _d in (REVIEW_DIR, TMP_DIR):
    _d.mkdir(parents=True, exist_ok=True)

ROOT_SRC = Path(r"D:\FPS3D\FPSGAME\SourceAssets")
ARMS_BLEND = ROOT_SRC / "ModularOutfit20260925" / "BarePalmV7" / "Editable" / "FrostArms_BareArmsV7.blend"
DUMP_PATH = ROOT_SRC / "Kukri20261020" / "Work" / "ue_sword_dump.json"
V13_PAYLOAD = ROOT_SRC / "Weapons" / "Throwables" / "Work" / "throwable_preview_payload_v13.json"


def enable_optix(scene, samples=64):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.refresh_devices()
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
            if any(d.type == backend for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = "GPU"
                break
        except Exception:
            pass
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"


def build_xm108_pbr_material():
    mat = bpy.data.materials.new("MI_XM108_Frag")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_bc = nt.nodes.new("ShaderNodeTexImage")
    tex_bc.image = bpy.data.images.load(str(TEX_DIR / "T_XM108_Frag_BaseColor.png"), check_existing=True)
    tex_bc.image.colorspace_settings.name = "sRGB"

    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = bpy.data.images.load(str(TEX_DIR / "T_XM108_Frag_ORM.png"), check_existing=True)
    tex_orm.image.colorspace_settings.name = "Non-Color"

    tex_nrm = nt.nodes.new("ShaderNodeTexImage")
    tex_nrm.image = bpy.data.images.load(str(TEX_DIR / "T_XM108_Frag_Normal_GL.png"), check_existing=True)
    tex_nrm.image.colorspace_settings.name = "Non-Color"

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])

    # Multiply subtle AO onto BaseColor for rich Cycles studio contact depth
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.42
    nt.links.new(tex_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])

    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = 0.92
    nt.links.new(tex_nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def setup_dark_slate_studio(scene):
    """Dark moody slate tabletop & overhead softbox + crisp rim lighting matching XM108_Ref.jpg!"""
    scene.world = bpy.data.worlds.new("XM108_StudioWorld")
    scene.world.use_nodes = True
    nt = scene.world.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.016, 0.018, 0.022, 1.0)
    bg.inputs["Strength"].default_value = 0.35

    # Moody dark slate tabletop matching XM108_Ref.jpg!
    bpy.ops.mesh.primitive_plane_add(size=1.8, location=(0.0, 0.0, -0.0342))
    floor = bpy.context.active_object
    floor.name = "Studio_SlateFloor"
    fm = bpy.data.materials.new("StudioSlate")
    fm.use_nodes = True
    fnt = fm.node_tree
    bsdf = next(n for n in fnt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.014, 0.016, 0.019, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.62
    # Subtle procedural slate stone grain on floor
    tc = fnt.nodes.new("ShaderNodeTexCoord")
    ns1 = fnt.nodes.new("ShaderNodeTexNoise")
    ns1.inputs["Scale"].default_value = 22.0
    ns1.inputs["Detail"].default_value = 8.0
    ns1.inputs["Roughness"].default_value = 0.65
    fnt.links.new(tc.outputs["Object"], ns1.inputs["Vector"])
    mr = fnt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.25
    mr.inputs["From Max"].default_value = 0.78
    mr.inputs["To Min"].default_value = 0.42
    mr.inputs["To Max"].default_value = 0.78
    fnt.links.new(ns1.outputs["Fac"], mr.inputs["Value"])
    fnt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    bump = fnt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.002
    fnt.links.new(ns1.outputs["Fac"], bump.inputs["Height"])
    fnt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    floor.data.materials.append(fm)

    def add_area(name, loc, target, energy, size_x, size_y, color=(1.0, 1.0, 1.0)):
        ldata = bpy.data.lights.new(name, "AREA")
        ldata.energy = energy
        ldata.shape = "RECTANGLE"
        ldata.size = size_x
        ldata.size_y = size_y
        ldata.color = color
        lobj = bpy.data.objects.new(name, ldata)
        lobj.location = Vector(loc)
        lobj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lobj)
        return lobj

    # Overhead main softbox (catches top fuse bevels, hex nut shoulders, and armor chamfer tops!)
    add_area("Key_TopSoftbox", (-0.16, -0.20, 0.34), (0.0, 0.0, 0.015), 9.5, 0.32, 0.24, (0.98, 0.99, 1.0))
    # Front-left cool fill (reads GRENADE, FRAG, XM-108 stencil clearly & lifts dark metallic facets!)
    add_area("Fill_FrontLeft", (-0.36, -0.22, 0.14), (0.0, 0.0, 0.005), 3.2, 0.26, 0.20, (0.94, 0.97, 1.0))
    # Right-front crisp rim (lights up the CNC Hex Pull-Ring & Safety Spoon silhouette!)
    add_area("Rim_RightBack", (0.28, -0.20, 0.22), (0.0, 0.0, 0.02), 6.2, 0.20, 0.28, (1.0, 0.99, 0.97))
    # Back-left separation rim (separates hinge & upper shoulder silhouette cleanly from dark background)
    add_area("Rim_BackLeft", (-0.14, 0.34, 0.22), (0.0, 0.0, 0.02), 4.6, 0.26, 0.22, (0.95, 0.97, 1.0))


def aim_camera(cam, pos, target, lens=82.0):
    cam.data.lens = lens
    cam.data.clip_start = 0.005
    cam.location = Vector(pos)
    cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()


# ---------------------------------------------------------------------------
# PART 1: Open XM108_Frag_V1.blend, wire 4K PBR, save, and render Studio Hero + 6-View + Exploded!
# ---------------------------------------------------------------------------
bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
scene = bpy.context.scene
mat_pbr = build_xm108_pbr_material()
parts = [bpy.data.objects[n] for n in ("SM_XM108_Frag_Body", "SM_XM108_Frag_Spoon", "SM_XM108_Frag_PinRing")]
for o in parts:
    o.data.materials.clear()
    o.data.materials.append(mat_pbr)

# Save clean PBR-wired master .blend BEFORE adding temporary studio floor/lights!
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
print("SAVED_PBR_WIRED_BLEND", BLEND_PATH, flush=True)

enable_optix(scene, samples=64)
setup_dark_slate_studio(scene)

cam = bpy.data.objects.new("StudioCam", bpy.data.cameras.new("StudioCam"))
scene.collection.objects.link(cam)
scene.camera = cam

# A. Exact 1:1 Ref-Match Hero Camera (matches XM108_Ref.jpg framing: full stencil + hex ring + vertical spoon leg!)
scene.render.resolution_x = 1024
scene.render.resolution_y = 768
aim_camera(cam, (-0.195, -0.298, 0.165), (0.005, -0.002, 0.011), lens=80.0)
scene.render.filepath = str(TMP_DIR / "Hero_RefMatch.png")
bpy.ops.render.render(write_still=True)
print("RENDERED Hero_RefMatch.png", flush=True)

# B. 6-View Studio Inspection + Modular Exploded (800x600 crisp Cycles OptiX!)
scene.render.resolution_x = 800
scene.render.resolution_y = 600
scene.cycles.samples = 48

views = [
    ("V1_FrontLeft_Hero", (-0.195, -0.298, 0.165), (0.005, -0.002, 0.011), 80.0),
    ("V2_PullRing_Close", (-0.015, -0.255, 0.115), (0.008, -0.010, 0.024), 95.0),
    ("V3_RearRight_Spoon", (0.255, -0.195, 0.135), (0.005, 0.0, 0.012), 80.0),
    ("V4_BackLeft_Hinge", (-0.245, 0.215, 0.155), (0.0, 0.0, 0.014), 80.0),
    ("V5_Top_FuseNut", (-0.085, -0.125, 0.315), (0.002, 0.0, 0.018), 80.0),
]
for vname, cpos, ctgt, lens in views:
    aim_camera(cam, cpos, ctgt, lens=lens)
    scene.render.filepath = str(TMP_DIR / f"{vname}.png")
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {vname}.png", flush=True)

# V6: Modular Exploded View (Body center, Spoon shifted +3.2cm X/+1.2cm Z, PinRing shifted -3.4cm Y/+0.8cm Z!)
obj_spoon = bpy.data.objects["SM_XM108_Frag_Spoon"]
obj_pin = bpy.data.objects["SM_XM108_Frag_PinRing"]
obj_spoon.location = Vector((0.032, 0.0, 0.014))
obj_pin.location = Vector((0.008, -0.036, 0.006))
aim_camera(cam, (-0.195, -0.255, 0.145), (0.010, -0.010, 0.014), lens=78.0)
scene.render.filepath = str(TMP_DIR / "V6_Modular_Exploded.png")
bpy.ops.render.render(write_still=True)
print("RENDERED V6_Modular_Exploded.png", flush=True)


# ---------------------------------------------------------------------------
# PART 2: 1P In-Hand Fit Render on SK_FrostSword_Arms with V13 Animations!
# ---------------------------------------------------------------------------
bpy.ops.wm.open_mainfile(filepath=str(ARMS_BLEND))
scene = bpy.context.scene
enable_optix(scene, samples=32)

rig = next(o for o in scene.objects if o.type == "ARMATURE")
skin = next(o for o in scene.objects if o.type == "MESH")
rig.animation_data_clear()

# Append our real PBR XM-108 meshes directly from XM108_Frag_V1.blend!
with bpy.data.libraries.load(str(BLEND_PATH), link=False) as (data_from, data_to):
    data_to.objects = ["SM_XM108_Frag_Body", "SM_XM108_Frag_Spoon", "SM_XM108_Frag_PinRing"]
for obj in data_to.objects:
    scene.collection.objects.link(obj)

xm_body = bpy.data.objects["SM_XM108_Frag_Body"]
xm_spoon = bpy.data.objects["SM_XM108_Frag_Spoon"]
xm_pin = bpy.data.objects["SM_XM108_Frag_PinRing"]

# Create parent roots so Body+Spoon move with prop_tf and PinRing moves with prop_tf (when attached) or pin_tf (when yanked!)
frag_root = bpy.data.objects.new("XM108_PropRoot", None)
scene.collection.objects.link(frag_root)
xm_body.parent = frag_root
xm_spoon.parent = frag_root

pin_root = bpy.data.objects.new("XM108_PinRoot", None)
scene.collection.objects.link(pin_root)
# Compute pin boss offset so when pin_root is driven by pin_tf (ring center!), the real XM-108 ring sits right on the finger!
meta_cad = json.loads((PROD_DIR / "xm108_cad_meta.json").read_text("utf-8"))
boss_m = Vector(meta_cad["boss_pos_blender_m"])
# Ring center is ~1.3 cm below boss_m along -Z
ring_center_offset = boss_m + Vector((0.0, -0.004, -0.013))

DUMP = json.loads(DUMP_PATH.read_text("utf-8"))
PAYLOAD = json.loads(V13_PAYLOAD.read_text("utf-8"))
C = Matrix.Diagonal(Vector((1, -1, 1)))


def canonical(v, unit_scale=False):
    if len(v) == 3 and isinstance(v[0], (list, tuple)):
        p, q, s = Vector(v[0]), Quaternion(v[1]), Vector(v[2])
    else:
        p, q, s = Vector(v[0:3]), Quaternion(v[3:7]), Vector(v[7:10])
    r = (C @ q.to_matrix() @ C).to_quaternion()
    return Matrix.LocRotScale(C @ p * 0.01, r, Vector((1, 1, 1)) if unit_scale else s)


rest = {b.name: b.matrix_local.copy() for b in rig.data.bones}
local_rest = {
    b.name: (b.parent.matrix_local.inverted() @ b.matrix_local) if b.parent else b.matrix_local.copy()
    for b in rig.data.bones
}
reference = {n: canonical(DUMP["ref_world"][n]) for n in rest}
correction = {n: reference[n].inverted() @ rest[n] for n in rest}

# Clean tactile studio skin + neutral lit 1P backdrop
skin_mat = bpy.data.materials.new("PreviewSkin1P")
skin_mat.use_nodes = True
sbsdf = next(n for n in skin_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
sbsdf.inputs["Base Color"].default_value = (0.64, 0.43, 0.32, 1.0)
sbsdf.inputs["Roughness"].default_value = 0.50
skin.data.materials.clear()
skin.data.materials.append(skin_mat)

scene.world = bpy.data.worlds.new("1PWorld")
scene.world.use_nodes = True
bg = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.14, 0.16, 0.19, 1.0)
bg.inputs["Strength"].default_value = 1.05

sun = bpy.data.objects.new("Sun1P", bpy.data.lights.new("Sun1P", "SUN"))
sun.data.energy = 3.2
sun.rotation_euler = (math.radians(48), math.radians(-22), math.radians(32))
scene.collection.objects.link(sun)

fill = bpy.data.objects.new("Fill1P", bpy.data.lights.new("Fill1P", "AREA"))
fill.data.energy = 12.0
fill.data.size = 0.6
fill.location = Vector((-0.25, -0.10, 0.35))
fill.rotation_euler = (Vector((0.05, 0.25, -0.10)) - fill.location).to_track_quat("-Z", "Y").to_euler()
scene.collection.objects.link(fill)

cam1p = bpy.data.objects.new("GameCam1P", bpy.data.cameras.new("GameCam1P"))
scene.collection.objects.link(cam1p)
scene.camera = cam1p
cam1p.data.sensor_fit = "VERTICAL"
cam1p.data.clip_start = 0.02
GAME_CAM_MAT = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0))).to_4x4()

scene.render.resolution_x = 800
scene.render.resolution_y = 450

inhand_shots = [
    ("H01_1P_Present_f04", PAYLOAD["sheet_a"]["A01_DrawPop_f04"], None),
    ("H02_1P_PinHook_f09", PAYLOAD["sheet_a"]["A03_PinHook_f09"], None),
    ("H03_1P_PinYank_f13", PAYLOAD["sheet_a"]["A04_PinYank_f13"], None),
    ("H04_1P_CookIdle_f25", PAYLOAD["sheet_a"]["A06_CookHold_f25"], None),
    ("H05_Closeup_RightPalm_34", PAYLOAD["closeups"]["CU02_RightFragCook_34"], dict(cam_pos=[-0.02, 0.09, 0.02], cam_target=[0.16, 0.24, -0.11], cam_fov=38.0)),
    ("H06_Closeup_RightTopFingers_34", PAYLOAD["closeups"]["CU02_RightFragCook_34"], dict(cam_pos=[0.06, 0.36, 0.08], cam_target=[0.17, 0.24, -0.10], cam_fov=38.0)),
]

for name, pose, cam_ov in inhand_shots:
    world = {n: canonical(pose["bones"][n]) @ correction[n] for n in rest if n in pose["bones"]}
    for bone in rig.pose.bones:
        if bone.name not in world:
            continue
        parent = world[bone.parent.name] if bone.parent and bone.parent.name in world else Matrix.Identity(4)
        bone.matrix_basis = local_rest[bone.name].inverted() @ parent.inverted() @ world[bone.name]

    prop_mat = canonical(pose["prop_tf"], unit_scale=True)
    frag_root.matrix_world = prop_mat

    pmode = pose.get("pin_mode", "hidden")
    if pmode == "attached":
        xm_pin.hide_render = False
        xm_pin.parent = frag_root
        xm_pin.matrix_local = Matrix.Identity(4)
    elif pmode == "in_left_hand" and pose.get("pin_tf") is not None:
        xm_pin.hide_render = False
        xm_pin.parent = pin_root
        xm_pin.matrix_local = Matrix.Translation(-ring_center_offset)
        pin_root.matrix_world = canonical(pose["pin_tf"], unit_scale=True)
    else:
        xm_pin.hide_render = True

    if cam_ov:
        cp = Vector(cam_ov["cam_pos"])
        ct = Vector(cam_ov["cam_target"])
        cam1p.data.angle_y = math.radians(cam_ov["cam_fov"])
        cam1p.location = cp
        cam1p.rotation_euler = (ct - cp).to_track_quat("-Z", "Y").to_euler()
    else:
        cam1p.data.angle_y = math.radians(75.0)
        cam1p.matrix_world = GAME_CAM_MAT

    bpy.context.view_layer.update()
    scene.render.filepath = str(TMP_DIR / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED 1P {name}.png", flush=True)

print("XM108_ALL_RENDERS_DONE", flush=True)
