"""Blender 5.1 EEVEE visual preview & 30fps GIF renderer for COD Quick-Throwable 1P Animations.

Uses the exact in-game V7 FrostArms rig (SK_FrostSword_Arms) at exact UE 1P vertical FOV (75 deg)
with clearly-labeled placeholder reference props (M67 Frag + spoon + pull ring, Molotov bottle,
Tactical Spear) so we can visually inspect every hand pose, finger wrap, pin-pull contact, 2-finger
aim guide, and whip trajectory against BV1oEbf6KE4p before UE5 import.

Run via Blender 5.1:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" -b --factory-startup ^
    --python render_throwable_preview.py -- <payload.json> <out_dir>
"""
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Quaternion, Vector

ROOT = Path(r"D:\FPS3D\FPSGAME\SourceAssets")
argv = sys.argv[sys.argv.index("--") + 1:]
PAYLOAD = json.loads(Path(argv[0]).read_text("utf-8"))
OUT = Path(argv[1]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
FRAMES_TMP = OUT / "_frames_tmp"
FRAMES_TMP.mkdir(parents=True, exist_ok=True)

ARMS = ROOT / "ModularOutfit20260925" / "BarePalmV7" / "Editable" / "FrostArms_BareArmsV7.blend"
DUMP = json.loads((ROOT / "Kukri20261020" / "Work" / "ue_sword_dump.json").read_text("utf-8"))

C = Matrix.Diagonal(Vector((1, -1, 1)))


def canonical(v, unit_scale=False):
    if len(v) == 3 and isinstance(v[0], (list, tuple)):
        p = Vector(v[0])
        q = Quaternion(v[1])
        s = Vector(v[2])
    else:
        p = Vector(v[0:3])
        q = Quaternion(v[3:7])
        s = Vector(v[7:10])
    r = (C @ q.to_matrix() @ C).to_quaternion()
    return Matrix.LocRotScale(C @ p * 0.01, r, Vector((1, 1, 1)) if unit_scale else s)


def make_mat(name, color, metallic=0.0, roughness=0.45, emission=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = (*emission[:3], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission[3]
    return m


# ---------------------------------------------------------------------------
# Open exact FrostArms rig & build placeholder reference throwable props
#   All props follow our exact UE cm Grenade Modeling Contract:
#     Origin=(0,0,0) grip center; +X forward/spoon; +Y right (into palm); -Y left (pull-ring); +Z up (fuse)
#   Note: in Blender local prop space (via canonical C = diag(1,-1,1) * 0.01 m):
#     UE (+X, +Y, +Z) cm -> Blender (+X, -Y, +Z) * 0.01 m!
#     So UE -Y (pull ring side!) is Blender +Y (+0.0255 m)!
# ---------------------------------------------------------------------------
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

# Skin material with clear tactile shading so fingers & nails read crisply
skin_mat = make_mat("PreviewSkin", (0.64, 0.43, 0.32), metallic=0.0, roughness=0.52)
skin.data.materials.clear()
skin.data.materials.append(skin_mat)

mat_olive = make_mat("RefOlive", (0.19, 0.23, 0.14), metallic=0.18, roughness=0.48)
mat_gunmetal = make_mat("RefGunmetal", (0.14, 0.15, 0.16), metallic=0.82, roughness=0.35)
mat_ring = make_mat("RefBlackRing", (0.04, 0.04, 0.05), metallic=0.85, roughness=0.28)
mat_spoon = make_mat("RefSpoon", (0.24, 0.28, 0.17), metallic=0.35, roughness=0.40)
mat_glass = make_mat("RefBottleGlass", (0.12, 0.34, 0.14), metallic=0.05, roughness=0.15)
mat_rag = make_mat("RefClothRag", (0.76, 0.68, 0.56), metallic=0.0, roughness=0.85)
mat_flame = make_mat("RefFlameTip", (1.0, 0.45, 0.08), metallic=0.0, roughness=0.2, emission=(1.0, 0.42, 0.06, 6.0))
mat_spear = make_mat("RefSpearCarbon", (0.09, 0.10, 0.12), metallic=0.65, roughness=0.32)
mat_blade = make_mat("RefSpearBlade", (0.58, 0.62, 0.68), metallic=0.95, roughness=0.20)
mat_accent = make_mat("RefHazardYellow", (0.85, 0.68, 0.08), metallic=0.1, roughness=0.40)


def create_empty(name):
    e = bpy.data.objects.new(name, None)
    scene.collection.objects.link(e)
    return e


def add_mesh_child(parent, name, bm_fn, mat, loc=(0, 0, 0), rot=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bm_fn(bm)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    obj.parent = parent
    obj.location = loc
    obj.rotation_euler = rot
    scene.collection.objects.link(obj)
    return obj


# 1. Placeholder Reference M67 Frag Grenade (Ø 6.35 cm sphere + fuse + safety spoon)
frag_root = create_empty("RefProp_FragRoot")
add_mesh_child(frag_root, "FragBody", lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.0318), mat_olive)
add_mesh_child(frag_root, "FragCollar", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=0.013, radius2=0.011, depth=0.018), mat_gunmetal, loc=(0.0, 0.0, 0.036))
add_mesh_child(frag_root, "FragFuseHead", lambda bm: bmesh.ops.create_cube(bm, size=0.016, matrix=Matrix.Diagonal((1.4, 1.1, 0.85, 1.0))), mat_gunmetal, loc=(0.004, 0.002, 0.047))
# Safety spoon curved along UE +X (Blender +X) top-front of sphere
add_mesh_child(frag_root, "FragSpoonTop", lambda bm: bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((0.030, 0.014, 0.004, 1.0))), mat_spoon, loc=(0.018, 0.0, 0.044), rot=(0.0, math.radians(22), 0.0))
add_mesh_child(frag_root, "FragSpoonSide", lambda bm: bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((0.004, 0.014, 0.046, 1.0))), mat_spoon, loc=(0.035, 0.0, 0.018), rot=(0.0, math.radians(-10), 0.0))
# Yellow tactical band for instant visual orientation readability
add_mesh_child(frag_root, "FragBand", lambda bm: bmesh.ops.create_cone(bm, cap_ends=False, segments=24, radius1=0.0323, radius2=0.0323, depth=0.006), mat_accent, loc=(0.0, 0.0, 0.012))

# Independent Pin + Ø 2.1 cm Black Pull Ring (driven by pin_tf so it stays on fuse then yanks away in left hand!)
pin_root = create_empty("RefProp_PinRoot")
bpy.ops.mesh.primitive_torus_add(major_radius=0.0102, minor_radius=0.0018, major_segments=24, minor_segments=10, location=(0, 0, 0))
torus_obj = bpy.context.active_object
torus_obj.name = "FragPullRing"
torus_obj.data.materials.append(mat_ring)
torus_obj.parent = pin_root
torus_obj.rotation_euler = (math.radians(82), 0.0, math.radians(15))
add_mesh_child(pin_root, "FragCotterPin", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.0014, radius2=0.0014, depth=0.016), mat_gunmetal, loc=(0.0, -0.012, 0.0), rot=(math.radians(90), 0.0, 0.0))

# 2. Placeholder Reference Molotov Bottle (grip center at mid-upper bottle, total height ~24 cm)
mol_root = create_empty("RefProp_MolotovRoot")
add_mesh_child(mol_root, "MolBody", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=0.033, radius2=0.031, depth=0.135), mat_glass, loc=(0.0, 0.0, -0.048))
add_mesh_child(mol_root, "MolShoulder", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=0.031, radius2=0.014, depth=0.045), mat_glass, loc=(0.0, 0.0, 0.040))
add_mesh_child(mol_root, "MolNeck", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.014, radius2=0.013, depth=0.055), mat_glass, loc=(0.0, 0.0, 0.088))
add_mesh_child(mol_root, "MolLabel", lambda bm: bmesh.ops.create_cone(bm, cap_ends=False, segments=20, radius1=0.0325, radius2=0.0322, depth=0.050), mat_accent, loc=(0.0, 0.0, -0.042))
add_mesh_child(mol_root, "MolRag", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.015, radius2=0.024, depth=0.055), mat_rag, loc=(0.0, 0.0, 0.132), rot=(0.0, math.radians(14), 0.0))
add_mesh_child(mol_root, "MolFlame", lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=10, radius=0.022), mat_flame, loc=(0.008, 0.0, 0.165))

# 3. Placeholder Reference Tactical Spear (wide tactical blade head matching step_252, length ~95 cm)
spear_root = create_empty("RefProp_SpearRoot")
add_mesh_child(spear_root, "SpearShaft", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.017, radius2=0.017, depth=0.68), mat_spear, loc=(0.04, 0.0, 0.0), rot=(0.0, math.radians(90), 0.0))
add_mesh_child(spear_root, "SpearGripRing", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.019, radius2=0.019, depth=0.14), mat_gunmetal, loc=(0.0, 0.0, 0.0), rot=(0.0, math.radians(90), 0.0))
add_mesh_child(spear_root, "SpearBlade", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.045, radius2=0.002, depth=0.22), mat_spear, loc=(0.46, 0.0, 0.0), rot=(0.0, math.radians(90), 0.0))
add_mesh_child(spear_root, "SpearEdge", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.046, radius2=0.003, depth=0.18), mat_blade, loc=(0.48, 0.0, 0.0), rot=(0.0, math.radians(90), 0.0))
add_mesh_child(spear_root, "SpearTail", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.020, radius2=0.009, depth=0.08), mat_gunmetal, loc=(-0.34, 0.0, 0.0), rot=(0.0, math.radians(-90), 0.0))

PROP_ROOTS = {"frag": frag_root, "molotov": mol_root, "spear": spear_root}


def set_hierarchy_hidden(root_obj, hidden: bool):
    root_obj.hide_render = hidden
    for ch in root_obj.children:
        ch.hide_render = hidden


# ---------------------------------------------------------------------------
# Studio Lighting & Exact UE 1P Camera (Vertical FOV = 75 deg, matching GM_PLAYGROUND look!)
# ---------------------------------------------------------------------------
scene.render.engine = "BLENDER_EEVEE"
scene.render.film_transparent = False
scene.view_settings.view_transform = "AgX"

scene.world = bpy.data.worlds.new("PlaygroundStudio")
scene.world.use_nodes = True
bg = next(nd for nd in scene.world.node_tree.nodes if nd.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.16, 0.18, 0.21, 1.0)
bg.inputs["Strength"].default_value = 0.85

sun = bpy.data.objects.new("KeySun", bpy.data.lights.new("KeySun", "SUN"))
sun.data.energy = 3.2
sun.rotation_euler = (math.radians(52), math.radians(-18), math.radians(28))
scene.collection.objects.link(sun)

fill = bpy.data.objects.new("FillLight", bpy.data.lights.new("FillLight", "POINT"))
fill.data.energy = 28.0
fill.location = (-0.35, -0.20, 0.30)
scene.collection.objects.link(fill)

rim = bpy.data.objects.new("RimLight", bpy.data.lights.new("RimLight", "POINT"))
rim.data.energy = 22.0
rim.location = (0.35, 0.65, 0.25)
scene.collection.objects.link(rim)

# Grid reference floor & back wall (helps judge hand trajectory & screen space like GM_PLAYGROUND!)
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 8, -1.55))
floor_obj = bpy.context.active_object
floor_obj.data.materials.append(make_mat("RefFloor", (0.24, 0.25, 0.27), roughness=0.75))

cam = bpy.data.objects.new("GameCamera", bpy.data.cameras.new("GameCamera"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.sensor_fit = "VERTICAL"
cam.data.angle_y = math.radians(75.0)
cam.data.clip_start = 0.02
GAME_CAM_MAT = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0))).to_4x4()


def apply_and_render(pose: dict, out_png: Path, width: int):
    scene.render.resolution_x = width
    scene.render.resolution_y = width * 9 // 16

    world = {n: canonical(pose["bones"][n]) @ correction[n] for n in rest if n in pose["bones"]}
    for bone in rig.pose.bones:
        if bone.name not in world:
            continue
        parent = world[bone.parent.name] if bone.parent and bone.parent.name in world else Matrix.Identity(4)
        bone.matrix_basis = local_rest[bone.name].inverted() @ parent.inverted() @ world[bone.name]

    pkind = pose.get("prop_kind", "none")
    for k, root_obj in PROP_ROOTS.items():
        if k == pkind:
            set_hierarchy_hidden(root_obj, False)
            root_obj.matrix_world = canonical(pose["prop_tf"], unit_scale=True)
        else:
            set_hierarchy_hidden(root_obj, True)

    if pose.get("pin_tf") is not None and pkind == "frag":
        set_hierarchy_hidden(pin_root, False)
        pin_root.matrix_world = canonical(pose["pin_tf"], unit_scale=True)
    else:
        set_hierarchy_hidden(pin_root, True)

    if "cam_pos" in pose and "cam_target" in pose:
        cp = Vector(pose["cam_pos"])
        ct = Vector(pose["cam_target"])
        cam.data.angle_y = math.radians(float(pose.get("cam_fov", 45.0)))
        cam.location = cp
        cam.rotation_euler = (ct - cp).to_track_quat("-Z", "Y").to_euler()
    else:
        cam.data.angle_y = math.radians(75.0)
        cam.matrix_world = GAME_CAM_MAT

    bpy.context.view_layer.update()
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)


# Render contact-sheet stills (640x360 crisp)
for group in ("sheet_a", "sheet_b", "sbs_poses", "closeups"):
    if group not in PAYLOAD:
        continue
    for name, pose in PAYLOAD[group].items():
        apply_and_render(pose, FRAMES_TMP / f"{name}.png", 640)
        print(f"RENDERED_STILL {group}/{name}", flush=True)

# Render 30fps GIF frames (480x270 fast & super smooth!)
for gif_name, seq in PAYLOAD["gifs"].items():
    gdir = FRAMES_TMP / gif_name
    gdir.mkdir(parents=True, exist_ok=True)
    for idx, pose in enumerate(seq):
        apply_and_render(pose, gdir / f"f_{idx:03d}.png", 480)
    print(f"RENDERED_GIF_SEQ {gif_name} ({len(seq)} frames)", flush=True)

print("BLENDER_PREVIEW_ALL_DONE", flush=True)
