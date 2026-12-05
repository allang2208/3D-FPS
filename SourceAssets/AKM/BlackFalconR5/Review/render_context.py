"""Render the Black Falcon shell over the factory AKM render LOD, orthographic side view
matching the deskewed reference photo (selector side, muzzle to the right).

blender -b -P render_context.py -- <shell.glb> <out.png> [ortho_scale_cm]
"""
import bpy, sys, json, math
import numpy as np
from mathutils import Vector, Quaternion

argv = sys.argv[sys.argv.index("--") + 1:]
glb, out = argv[0], argv[1]
SIGHTS = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMBlackFalcon\R2\Sights"
NATIVE = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\R19_RailFit\NativeSightCheck"

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---- donor factory AKM (raised irons variant, same topology as native) ----
lod = json.load(open(NATIVE + r"\native_lod.json"))
root = lod["bones"]["WPN_root"]
x, y, z, w = root["rotation"]
rot = np.array(Quaternion((w, x, y, z)).to_matrix())
v = np.fromfile(SIGHTS + r"\derived.xyz", "<f4").reshape(-1, 3).astype(float)
t = np.fromfile(SIGHTS + r"\derived.tri", "<i4").reshape(-1, 3)
m = np.fromfile(SIGHTS + r"\derived.mat", "<i4")
v = (v - np.array(root["translation"])) @ rot
keep = m < 4 if "--hands" not in argv else m >= 0  # Manny hand slots only on request
tri = t[keep]; mat = m[keep]
verts = [(p[0] * .01, -p[1] * .01, p[2] * .01) for p in v]
mesh = bpy.data.meshes.new("DonorAKM")
mesh.from_pydata(verts, [], tri.tolist())
names = ["Mag", "Steel", "Stock", "Grip", "Hand", "Hand2"]
cols = [(.035, .036, .038), (.05, .052, .056), (.03, .03, .032), (.025, .025, .027), (.55, .38, .30), (.55, .38, .30)]
for n, c in zip(names, cols):
    mt = bpy.data.materials.new("Donor_" + n); mt.use_nodes = True
    b = mt.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*c, 1)
    b.inputs["Roughness"].default_value = .5
    b.inputs["Metallic"].default_value = .3 if n == "Steel" else 0
    mesh.materials.append(mt)
for f, mi in zip(mesh.polygons, mat.tolist()):
    f.material_index = mi
    f.use_smooth = True
donor = bpy.data.objects.new("DonorAKM", mesh)
scene.collection.objects.link(donor)

if glb.lower() != "none":
    bpy.ops.import_scene.gltf(filepath=glb)
EXTRA = []
if "--extra" in argv:                     # extra attachment FBX in the same art frame (e.g. foregrip)
    before = set(scene.objects)
    bpy.ops.import_scene.fbx(filepath=argv[argv.index("--extra") + 1])
    EXTRA = [o for o in scene.objects if o not in before and o.type == 'MESH']
    gm = bpy.data.materials.new("ExtraGrip"); gm.use_nodes = True
    gb = gm.node_tree.nodes["Principled BSDF"]
    gb.inputs["Base Color"].default_value = (.32, .16, .05, 1)   # warm tone so it reads apart from the black shell
    gb.inputs["Roughness"].default_value = .6
    for o in EXTRA:
        o.data.materials.clear(); o.data.materials.append(gm)
    if "--extra_dz" in argv:              # shift the attachment vertically (cm), e.g. seat test
        dz = float(argv[argv.index("--extra_dz") + 1]) * .01
        for o in EXTRA:
            o.matrix_world.translation.z += dz
shell = [o for o in scene.objects if o.type == 'MESH' and o is not donor and o not in EXTRA] or [donor]
SIDE = -1.0 if "--left" in argv else 1.0

def bounds(objs):
    mn = Vector((1e9,) * 3); mx = Vector((-1e9,) * 3)
    for o in objs:
        for c in o.bound_box:
            p = o.matrix_world @ Vector(c)
            mn = Vector(map(min, mn, p)); mx = Vector(map(max, mx, p))
    return mn, mx
smn, smx = bounds(shell); dmn, dmx = bounds([donor])
print("SHELL", tuple(smn), tuple(smx)); print("DONOR", tuple(dmn), tuple(dmx))

scene.render.engine = 'CYCLES'
scene.cycles.samples = 64
scene.cycles.use_denoising = True
try:
    pr = bpy.context.preferences.addons['cycles'].preferences
    pr.compute_device_type = 'OPTIX'; pr.get_devices()
    for d in pr.devices: d.use = True
    scene.cycles.device = 'GPU'
except Exception as e:
    print("GPU fallback", e)
scene.render.resolution_x = 2000
scene.render.resolution_y = 900
scene.view_settings.view_transform = 'AgX'
world = bpy.data.worlds.new("W"); scene.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (.32, .2, .11, 1)  # warm wood-ish bounce
world.node_tree.nodes["Background"].inputs[1].default_value = .35

center = (smn + smx) / 2
center.z = (smn.z + smx.z) / 2
if glb.lower() == "none":
    center = Vector((0.0, -0.21, 0.05))
cam_d = bpy.data.cameras.new("C"); cam_d.type = 'ORTHO'
cam_d.ortho_scale = float(argv[2]) * .01 if len(argv) > 2 and not argv[2].startswith("--") else (smx.y - smn.y) * 1.25
cam = bpy.data.objects.new("C", cam_d); scene.collection.objects.link(cam); scene.camera = cam
# view from +X (selector side) -> forward (-Y in Blender) appears to the right
cam.location = center + Vector((SIDE, 0, 0))
cam.rotation_euler = (math.pi / 2, 0, math.pi / 2 if SIDE > 0 else -math.pi / 2)
if "--persp" in argv:                     # field-photo view: right side, slightly forward and low
    cam_d.type = 'PERSP'; cam_d.lens = 55
    target = center + Vector((0, -.06, 0))
    far = 1.6 if "--wide" in argv else 1.0
    cam.location = target + Vector((-.62, -.20, -.03)) * far
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
if "--cam" in argv:                        # explicit camera in authoring cm: x,y(fwd),z  aim x,y,z  lens
    def pt(s):
        x_, y_, z_ = (float(c) for c in s.split(","))
        return Vector((x_ * .01, -y_ * .01, z_ * .01))
    cam_d.type = 'PERSP'
    cam_d.lens = float(argv[argv.index("--cam") + 3])
    cam.location = pt(argv[argv.index("--cam") + 1])
    aim = pt(argv[argv.index("--cam") + 2])
    cam.rotation_euler = (aim - cam.location).to_track_quat('-Z', 'Y').to_euler()

def area(loc, e, s):
    l = bpy.data.lights.new("A", 'AREA'); l.energy = e; l.size = s
    o = bpy.data.objects.new("A", l); scene.collection.objects.link(o); o.location = loc
    d = center - o.location; o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
area(center + Vector((.35 * SIDE, 0, .9)), 30, 1.2)   # overhead soft key (photo is shot from above)
area(center + Vector((.9 * SIDE, .2, .1)), 6, 1.0)
scene.render.filepath = out
if "--id" in argv:                       # visibility pass: factory gun red, shell grey, flat
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'FLAT'
    scene.display.shading.color_type = 'OBJECT'
    scene.view_settings.view_transform = 'Standard'
    world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    donor.color = (1, 0, 0, 1)
    for o in shell:
        if o is not donor:
            o.color = (.45, .45, .45, 1)
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = 'WORLD'
bpy.ops.render.render(write_still=True)
print("WROTE", out)
