"""Attach 4K PBR Material to M84X_Stun_V1.blend, Render Exact 1:1 Orthographic Front/Side/Top
Ref-Match Views + 6-Angle Dark Studio & Modular Exploded Views + 6-Frame 1P In-Hand Fit on V9 Bare Hand!

Uses AgX - Base Contrast color management per FPSGAME prop-color-contrast-standard.md.

Outputs (F:/FPSGAMEData/ArtReviews/Throwables/M84XStun_V1/_tmp/):
  - Ortho_Front.png, Ortho_Side.png, Ortho_Top.png
  - V1_Hero_FrontLeft.png .. V6_Modular_Exploded.png
  - H01_1P_Present_f04.png .. H06_Closeup_RightTopFingers_34.png

Run via Blender 5.1:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" -b --factory-startup ^
    --python D:/FPS3D/FPSGAME/Tools/Weapons/Throwables/render_m84x_review_blender.py
"""
import json
import math
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\M84XStun")
TEX_DIR = PROD_DIR / "Textures"
BLEND_PATH = PROD_DIR / "M84X_Stun_V1.blend"

REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Throwables\M84XStun_V1")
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
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.00


def build_m84x_pbr_material():
    mat = bpy.data.materials.new("MI_M84X_Stun")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_bc = nt.nodes.new("ShaderNodeTexImage")
    tex_bc.image = bpy.data.images.load(str(TEX_DIR / "T_M84X_Stun_BaseColor.png"), check_existing=True)
    tex_bc.image.colorspace_settings.name = "sRGB"

    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = bpy.data.images.load(str(TEX_DIR / "T_M84X_Stun_ORM.png"), check_existing=True)
    tex_orm.image.colorspace_settings.name = "Non-Color"

    tex_nrm = nt.nodes.new("ShaderNodeTexImage")
    tex_nrm.image = bpy.data.images.load(str(TEX_DIR / "T_M84X_Stun_Normal_GL.png"), check_existing=True)
    tex_nrm.image.colorspace_settings.name = "Non-Color"

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.34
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


def add_area(scene, name, loc, target, energy, size_x, size_y, color=(1.0, 1.0, 1.0)):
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


def setup_ortho_ref_studio(scene):
    """Balanced neutral light-grey drafting studio matching M84X_Ref.jpg (crisp steel speculars & inner cylinder readability!)."""
    scene.world = bpy.data.worlds.new("M84X_OrthoWorld")
    scene.world.use_nodes = True
    nt = scene.world.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.68, 0.69, 0.69, 1.0)
    bg.inputs["Strength"].default_value = 0.58

    add_area(scene, "O_KeyTop",    (-0.20, -0.34, 0.34), (0.0, 0.0, 0.000),  10.5, 0.38, 0.34, (1.00, 0.99, 0.97))
    add_area(scene, "O_FillFront", (+0.16, -0.42, 0.04), (0.0, 0.0, -0.004),  4.4, 0.40, 0.40, (0.94, 0.97, 1.00))
    add_area(scene, "O_SideRight", (+0.42, -0.14, 0.16), (0.0, 0.0, 0.000),   6.5, 0.30, 0.36, (1.00, 0.98, 0.94))
    add_area(scene, "O_SideLeft",  (-0.42, +0.08, 0.16), (0.0, 0.0, 0.000),   6.5, 0.30, 0.36, (0.95, 0.98, 1.00))
    add_area(scene, "O_RimBack",   (-0.14, +0.38, 0.28), (0.0, 0.0, 0.006),   6.8, 0.32, 0.30, (0.96, 0.98, 1.00))


def setup_dark_slate_studio(scene):
    """Photoreal dark tactical slate studio highlighting M-84X's nested perforated cylinder & gunmetal edge glint!"""
    scene.world = bpy.data.worlds.new("M84X_DarkStudioWorld")
    scene.world.use_nodes = True
    nt = scene.world.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.020, 0.022, 0.026, 1.0)
    bg.inputs["Strength"].default_value = 0.45

    bpy.ops.mesh.primitive_plane_add(size=1.8, location=(0.0, 0.0, -0.0613))
    floor = bpy.context.active_object
    floor.name = "Studio_SlateFloor"
    fm = bpy.data.materials.new("StudioSlate")
    fm.use_nodes = True
    fnt = fm.node_tree
    bsdf = next(n for n in fnt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.018, 0.020, 0.024, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.58
    tc = fnt.nodes.new("ShaderNodeTexCoord")
    ns1 = fnt.nodes.new("ShaderNodeTexNoise")
    ns1.inputs["Scale"].default_value = 22.0
    ns1.inputs["Detail"].default_value = 8.0
    fnt.links.new(tc.outputs["Object"], ns1.inputs["Vector"])
    mr = fnt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.25
    mr.inputs["From Max"].default_value = 0.78
    mr.inputs["To Min"].default_value = 0.40
    mr.inputs["To Max"].default_value = 0.76
    fnt.links.new(ns1.outputs["Fac"], mr.inputs["Value"])
    fnt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    bump = fnt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.07
    bump.inputs["Distance"].default_value = 0.002
    fnt.links.new(ns1.outputs["Fac"], bump.inputs["Height"])
    fnt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    floor.data.materials.append(fm)

    add_area(scene, "Key_TopSoftbox", (-0.18, -0.24, 0.36), (0.0, 0.0, 0.002), 13.0, 0.36, 0.28, (1.00, 0.98, 0.96))
    add_area(scene, "Fill_FrontLeft", (-0.34, -0.26, 0.10), (0.0, 0.0, -0.004), 5.6, 0.30, 0.26, (0.92, 0.96, 1.00))
    add_area(scene, "Rim_RightFront", (+0.32, -0.20, 0.18), (0.0, 0.0, 0.006),  8.8, 0.26, 0.32, (1.00, 0.97, 0.92))
    add_area(scene, "Rim_BackLeft",   (-0.14, +0.34, 0.24), (0.0, 0.0, 0.012),  6.6, 0.28, 0.26, (0.94, 0.97, 1.00))


def aim_camera(cam, pos, target, lens=82.0, ortho_scale=None, track_up="Y"):
    cam.data.clip_start = 0.005
    if ortho_scale is not None:
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = ortho_scale
    else:
        cam.data.type = "PERSP"
        cam.data.lens = lens
    cam.location = Vector(pos)
    cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", track_up).to_euler()


# ---------------------------------------------------------------------------
# PART 1: Open M84X_Stun_V1.blend, wire 4K PBR, save clean master, render 3 Ortho Views!
# ---------------------------------------------------------------------------
bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
scene = bpy.context.scene
mat_pbr = build_m84x_pbr_material()
parts = [bpy.data.objects[n] for n in ("SM_M84X_Stun_Body", "SM_M84X_Stun_Spoon", "SM_M84X_Stun_PinRing")]
for o in parts:
    o.data.materials.clear()
    o.data.materials.append(mat_pbr)

bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
print("M84X_SAVED_PBR_WIRED_BLEND", BLEND_PATH, flush=True)

enable_optix(scene, samples=56)
setup_ortho_ref_studio(scene)

cam = bpy.data.objects.new("OrthoCam", bpy.data.cameras.new("OrthoCam"))
scene.collection.objects.link(cam)
scene.camera = cam

scene.render.resolution_x = 680
scene.render.resolution_y = 780

# 1. Front View (-Y looking +Y: Hinge Left -X, Spoon Right +X, STUN GRENADE / WARNING dead center!)
aim_camera(cam, (0.004, -0.45, -0.0015), (0.004, 0.0, -0.0015), ortho_scale=0.144)
scene.render.filepath = str(TMP_DIR / "Ortho_Front.png")
bpy.ops.render.render(write_still=True)
print("RENDERED Ortho_Front.png", flush=True)

# 2. Side Truss View (True 90-deg Left Side -X looking +X -> ALL 3 visible faces are Chevron Truss Cage k=3,4,5!)
#    Wait: also check -45 deg? Looking from -X shows pure 3-face chevron truss cage cleanly!
#    Wait: looking from -135 deg (k=5 centered) or +45 deg (k=1 centered) shows truss + spoon silhouette!
#    Let's look from -135 deg? At -135 deg (-X,-Y), Front k=6 is on the right.
#    At +45 deg (+X,+Y), k=1 is center truss, k=0 is left truss (with spoon!), k=2 is right.
#    At -X (-180 deg), k=4 is center truss, k=3 is left truss, k=5 is right truss (ALL 3 TRUSS FACES!).
#    At -45 deg (+X,-Y), k=7 is center truss, k=6 is left (stencil), k=0 is right (truss + spoon!).
#    Best 1:1 match to M84X_Ref Side View (3 pure truss faces centered): -X (left side, k=3/4/5) OR +X (spoon side)!
#    Actually -X (looking +X) puts Hinge facing camera and ALL 3 truss faces + full inner perforated cylinder unobstructed!
aim_camera(cam, (-0.45, 0.0, -0.0015), (0.0, 0.0, -0.0015), ortho_scale=0.144)
scene.render.filepath = str(TMP_DIR / "Ortho_Side.png")
bpy.ops.render.render(write_still=True)
print("RENDERED Ortho_Side.png", flush=True)

# 3. Top View (+Z looking straight down -Z, matched 1:1 to M84X_Ref Top View orientation!):
#    In M84X_Ref Top View: Hinge = 9 o'clock (-X left), Spoon = 3 o'clock (+X right), Pull-Ring = 4:30 (+X/-Y bottom-right)!
#    That is EXACTLY identity rotation for a downward-looking camera: +X_cam = +X_world (right), +Y_cam = +Y_world (up), -Z_cam = -Z_world (down)!
scene.render.resolution_x = 720
scene.render.resolution_y = 720
cam.data.type = "ORTHO"
cam.data.ortho_scale = 0.098
cam.location = Vector((0.003, -0.002, 0.45))
cam.rotation_euler = Euler((0.0, 0.0, 0.0))
scene.render.filepath = str(TMP_DIR / "Ortho_Top.png")
bpy.ops.render.render(write_still=True)
print("RENDERED Ortho_Top.png", flush=True)


# ---------------------------------------------------------------------------
# PART 2: Re-open clean PBR master and render Dark Studio 6-View + Modular Exploded!
# ---------------------------------------------------------------------------
bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
scene = bpy.context.scene
enable_optix(scene, samples=56)
setup_dark_slate_studio(scene)

cam = bpy.data.objects.new("StudioCam", bpy.data.cameras.new("StudioCam"))
scene.collection.objects.link(cam)
scene.camera = cam

scene.render.resolution_x = 840
scene.render.resolution_y = 630

views = [
    ("V1_Hero_FrontLeft",   (-0.190, -0.345, 0.140), (0.004, -0.002, -0.001), 82.0),
    ("V2_Hero_FrontRight",  (+0.225, -0.320, 0.125), (0.004, -0.002, -0.001), 82.0),
    ("V3_Macro_PerfCage",   (-0.175, -0.175, 0.015), (-0.008, -0.008, -0.008), 95.0),
    ("V4_Macro_FuseRing",   (-0.070, -0.240, 0.135), (0.004, -0.006, 0.036), 95.0),
    ("V5_RearRight_Spoon",  (+0.290, +0.225, 0.120), (0.004, 0.000, -0.001), 80.0),
]
for vname, cpos, ctgt, lens in views:
    aim_camera(cam, cpos, ctgt, lens=lens)
    scene.render.filepath = str(TMP_DIR / f"{vname}.png")
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {vname}.png", flush=True)

# V6: 3-Part Modular Exploded View (Body, Spoon, PinRing)
bpy.data.objects["SM_M84X_Stun_Spoon"].location = Vector((0.036, 0.0, 0.014))
bpy.data.objects["SM_M84X_Stun_PinRing"].location = Vector((0.008, -0.038, 0.008))
aim_camera(cam, (-0.215, -0.325, 0.155), (0.012, -0.010, 0.002), lens=78.0)
scene.render.filepath = str(TMP_DIR / "V6_Modular_Exploded.png")
bpy.ops.render.render(write_still=True)
print("RENDERED V6_Modular_Exploded.png", flush=True)


# ---------------------------------------------------------------------------
# PART 3: 1P In-Hand Fit Check on V9 Bare Hand (SK_FrostSword_Arms + V16 Animations!)
# ---------------------------------------------------------------------------
bpy.ops.wm.open_mainfile(filepath=str(ARMS_BLEND))
scene = bpy.context.scene
enable_optix(scene, samples=32)

rig = next(o for o in scene.objects if o.type == "ARMATURE")
skin = next(o for o in scene.objects if o.type == "MESH")
rig.animation_data_clear()

with bpy.data.libraries.load(str(BLEND_PATH), link=False) as (data_from, data_to):
    data_to.objects = ["SM_M84X_Stun_Body", "SM_M84X_Stun_Spoon", "SM_M84X_Stun_PinRing"]
for obj in data_to.objects:
    scene.collection.objects.link(obj)

m_body = bpy.data.objects["SM_M84X_Stun_Body"]
m_spoon = bpy.data.objects["SM_M84X_Stun_Spoon"]
m_pin = bpy.data.objects["SM_M84X_Stun_PinRing"]

frag_root = bpy.data.objects.new("M84X_PropRoot", None)
scene.collection.objects.link(frag_root)
m_body.parent = frag_root
m_spoon.parent = frag_root

pin_root = bpy.data.objects.new("M84X_PinRoot", None)
scene.collection.objects.link(pin_root)
meta_cad = json.loads((PROD_DIR / "m84x_cad_meta.json").read_text("utf-8"))
boss_m = Vector(meta_cad["boss_pos_blender_m"])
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
add_area(scene, "Fill1P", (-0.25, -0.10, 0.35), (0.05, 0.25, -0.10), 12.0, 0.6, 0.6)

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
        m_pin.hide_render = False
        m_pin.parent = frag_root
        m_pin.matrix_local = Matrix.Identity(4)
    elif pmode == "in_left_hand" and pose.get("pin_tf") is not None:
        m_pin.hide_render = False
        m_pin.parent = pin_root
        m_pin.matrix_local = Matrix.Translation(-ring_center_offset)
        pin_root.matrix_world = canonical(pose["pin_tf"], unit_scale=True)
    else:
        m_pin.hide_render = True

    if cam_ov:
        cp, ct = Vector(cam_ov["cam_pos"]), Vector(cam_ov["cam_target"])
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

print("M84X_ALL_RENDERS_DONE", flush=True)
