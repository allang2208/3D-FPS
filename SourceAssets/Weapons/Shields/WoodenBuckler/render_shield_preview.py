"""First-person & grip-closeup Blender EEVEE renderer for Wooden Buckler left-hand animations.

Run via Blender 5.1:
  blender -b --factory-startup --python render_shield_preview.py -- <poses.json> <out_dir> [width]

Uses the exact in-game V7 FrostArms rig (SK_FrostSword_Arms), SM_WoodenBuckler_Calibrated.blend,
and SM_Kukri (for AttackYield zero-collision proof against a live right-hand Kukri swing!).
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

ROOT = Path(r"D:\FPS3D\FPSGAME\SourceAssets")
argv = sys.argv[sys.argv.index("--") + 1:]
POSES = json.loads(Path(argv[0]).read_text("utf-8"))
OUT = Path(argv[1]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
WIDTH = int(argv[2]) if len(argv) > 2 else 640

ARMS = ROOT / "ModularOutfit20260925" / "BarePalmV7" / "Editable" / "FrostArms_BareArmsV7.blend"
DUMP = json.loads((ROOT / "Kukri20261020" / "Work" / "ue_sword_dump.json").read_text("utf-8"))
BUCKLER_BLEND = ROOT / "Weapons" / "Shields" / "WoodenBuckler" / "SM_WoodenBuckler_Calibrated.blend"
KUKRI_BLEND = ROOT / "Kukri20261020" / "Kukri_Editable.blend"

C = Matrix.Diagonal(Vector((1, -1, 1)))


def canonical(v, unit_scale=False):
    p = Vector(v[0:3])
    q = Quaternion(v[3:7])
    s = Vector(v[7:10])
    r = (C @ q.to_matrix() @ C).to_quaternion()
    return Matrix.LocRotScale(C @ p * 0.01, r, Vector((1, 1, 1)) if unit_scale else s)


bpy.ops.wm.open_mainfile(filepath=str(ARMS))
scene = bpy.context.scene
rig = next(o for o in scene.objects if o.type == "ARMATURE")
skin = next(o for o in scene.objects if o.type == "MESH")
rig.animation_data_clear()
rest = {b.name: b.matrix_local.copy() for b in rig.data.bones}
local_rest = {
    b.name: (b.parent.matrix_local.inverted() @ b.matrix_local) if b.parent else b.matrix_local.copy()
    for b in rig.data.bones
}
reference = {n: canonical(DUMP["ref_world"][n]) for n in rest}
correction = {n: reference[n].inverted() @ rest[n] for n in rest}

# Load Wooden Buckler mesh
with bpy.data.libraries.load(str(BUCKLER_BLEND)) as (src, dst):
    dst.objects = ["SM_WoodenBuckler"]
buckler = dst.objects[0]
scene.collection.objects.link(buckler)
# Re-ensure textures resolve cleanly in Blender & enforce Backface Culling for UE5 single-sided parity
for slot in buckler.material_slots:
    if slot.material:
        slot.material.use_backface_culling = True
    tree = slot.material.node_tree if slot.material else None
    if not tree:
        continue
    for node in tree.nodes:
        if node.type == "TEX_IMAGE" and node.image:
            if not Path(node.image.filepath).exists():
                cand = BUCKLER_BLEND.parent / "Textures" / Path(node.image.filepath).name
                if cand.exists():
                    node.image = bpy.data.images.load(str(cand), check_existing=True)
                    if "BaseColor" not in cand.name:
                        node.image.colorspace_settings.name = "Non-Color"

# Load Kukri mesh for paired right-hand AttackYield / Guard visual checks
with bpy.data.libraries.load(str(KUKRI_BLEND)) as (src, dst):
    dst.objects = ["SM_Kukri"]
kukri = dst.objects[0]
scene.collection.objects.link(kukri)
kukri.hide_render = True
for slot in kukri.material_slots:
    tree = slot.material.node_tree if slot.material else None
    if not tree:
        continue
    for node in list(tree.nodes):
        if node.type == "TEX_IMAGE" and node.image and not node.image.packed_file and not Path(node.image.filepath).exists():
            for key, fname in (("BaseColor", "T_Kukri_BaseColor.png"), ("Normal", "T_Kukri_Normal.png"), ("Rough", "T_Kukri_ORM.png"), ("Metal", "T_Kukri_ORM.png")):
                if key in node.image.name:
                    p = KUKRI_BLEND.parent / "Textures" / fname
                    if p.exists():
                        node.image = bpy.data.images.load(str(p), check_existing=True)
                        if key != "BaseColor":
                            node.image.colorspace_settings.name = "Non-Color"
                    break

# Right-arm mask for lone-offhand shield views
right_bones = set()
def collect(b):
    right_bones.add(b.name)
    for ch in b.children:
        collect(ch)
collect(rig.data.bones["clavicle_r"])
group_bones = {g.index: g.name for g in skin.vertex_groups}
mask_group = skin.vertex_groups.new(name="PreviewRightArm")
for v in skin.data.vertices:
    weights = {group_bones[g.group]: g.weight for g in v.groups if g.group in group_bones}
    tot = sum(weights.values())
    rw = sum(w for n, w in weights.items() if n in right_bones)
    if tot > 0 and rw / tot > 0.5:
        mask_group.add([v.index], 1.0, "REPLACE")
mask = skin.modifiers.new("PreviewHideRight", "MASK")
mask.vertex_group = mask_group.name
mask.invert_vertex_group = True
mask.show_render = False

skin_mat = bpy.data.materials.new("PreviewSkin")
skin_mat.use_nodes = True
bsdf = skin_mat.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Base Color"].default_value = (0.62, 0.42, 0.32, 1.0)
bsdf.inputs["Roughness"].default_value = 0.55
skin.data.materials.clear()
skin.data.materials.append(skin_mat)

scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x, scene.render.resolution_y = WIDTH, WIDTH * 9 // 16
scene.render.film_transparent = False
scene.view_settings.view_transform = "AgX"
scene.world = bpy.data.worlds.new("PreviewSky")
scene.world.use_nodes = True
bg = next(nd for nd in scene.world.node_tree.nodes if nd.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.28, 0.33, 0.40, 1.0)
bg.inputs["Strength"].default_value = 1.0
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 3.6
sun.rotation_euler = (math.radians(50), math.radians(-20), math.radians(30))
scene.collection.objects.link(sun)
fill = bpy.data.objects.new("Fill", bpy.data.lights.new("Fill", "POINT"))
fill.data.energy = 35.0
fill.location = (-0.4, -0.3, 0.3)
scene.collection.objects.link(fill)

bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 10, -1.62))
ground = bpy.context.active_object
gm = bpy.data.materials.new("Ground")
gm.use_nodes = True
gm.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.34, 0.31, 0.27, 1.0)
ground.data.materials.append(gm)

cam = bpy.data.objects.new("GameCamera", bpy.data.cameras.new("GameCamera"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.sensor_fit = "VERTICAL"
cam.data.angle_y = math.radians(75)
cam.data.clip_start = 0.02
GAME_CAM_MAT = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0))).to_4x4()

for name, pose in POSES["poses"].items():
    world = {n: canonical(pose["bones"][n]) @ correction[n] for n in rest if n in pose["bones"]}
    for bone in rig.pose.bones:
        if bone.name not in world:
            continue
        parent = world[bone.parent.name] if bone.parent and bone.parent.name in world else Matrix.Identity(4)
        bone.matrix_basis = local_rest[bone.name].inverted() @ parent.inverted() @ world[bone.name]
    mask.show_render = bool(pose.get("hide_right", False))
    buckler.hide_render = "shield_l" not in pose
    if "shield_l" in pose:
        buckler.matrix_world = canonical(pose["shield_l"], unit_scale=True)
    kukri.hide_render = "weapon_r" not in pose
    if "weapon_r" in pose:
        kukri.matrix_world = canonical(pose["weapon_r"], unit_scale=True)

    if "cam_pos" in pose and "cam_target" in pose:
        cp = Vector(pose["cam_pos"])
        ct = Vector(pose["cam_target"])
        cam.data.angle_y = math.radians(pose.get("cam_fov", 50.0))
        cam.location = cp
        cam.rotation_euler = (ct - cp).to_track_quat("-Z", "Y").to_euler()
    else:
        cam.data.angle_y = math.radians(75.0)
        cam.matrix_world = GAME_CAM_MAT

    bpy.context.view_layer.update()
    scene.render.filepath = str(OUT / (name + ".png"))
    bpy.ops.render.render(write_still=True)
    print("SHIELD_PREVIEW " + name, flush=True)
