"""Render diagnostic views of SK_M249_V7.fbx in Blender 5.1:
1. Full right-side & left-side overview WITH vs WITHOUT built-in M249_OpticalHousing/MagnifierGlass
2. Close-up of the top cover rail & front sight post + exact down-the-sights ADS view along WPN_RearSight -> WPN_FrontSight
3. Close-up of the right-side charging handle (M249_Factory_Handle / PKM_Charge) vs Receiver slot geometry!
"""
import math
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

OUT = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\Audit\DiagRenders")
OUT.mkdir(parents=True, exist_ok=True)
FBX = Path(r"D:\FPS3D\FPSGAME\SourceAssets\M249Orpind20261107\Exports\SK_M249_V7.fbx")

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(FBX), use_custom_normals=True)

arm = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"][0]
mesh = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
me = mesh.data

# Inspect exact bone positions in world space (meters)
def bpos(name):
    return arm.matrix_world @ arm.data.bones[name].head_local

p_rear = bpos("WPN_RearSight")
p_front = bpos("WPN_FrontSight")
p_charge = bpos("PKM_Charge")
p_muzzle = bpos("WPN_SOCKET_Muzzle")
p_root = bpos("WPN_root")
print("BONE_WORLD_CM:")
for nm, p in [("WPN_root", p_root), ("WPN_RearSight", p_rear), ("WPN_FrontSight", p_front), ("PKM_Charge", p_charge), ("Muzzle", p_muzzle)]:
    print(f"  {nm:18s}: {[round(c*100, 3) for c in p]}")

# Inspect which vertices are weighted to PKM_Charge vs M249_Factory_Handle slot!
vg_charge = mesh.vertex_groups.get("PKM_Charge")
charge_verts = set()
if vg_charge:
    for v in me.vertices:
        for g in v.groups:
            if g.group == vg_charge.index and g.weight > 0.01:
                charge_verts.add(v.index)

slot_names = [m.name if m else "" for m in me.materials]
handle_slot = slot_names.index("M249_Factory_Handle") if "M249_Factory_Handle" in slot_names else -1
handle_verts = set()
for poly in me.polygons:
    if poly.material_index == handle_slot:
        for vi in poly.vertices:
            handle_verts.add(vi)

print(f"PKM_Charge verts={len(charge_verts)}, M249_Factory_Handle verts={len(handle_verts)}, overlap={len(charge_verts & handle_verts)}")

# Hide Manny arm slots so gun is unobstructed
arm_slots = {i for i, n in enumerate(slot_names) if n.startswith("Skin_") or "__NewBelt" in n or "__NewBox" in n}
opt_slots = {i for i, n in enumerate(slot_names) if "Optical" in n or "Magnifier" in n}

# Assign clean distinct diagnostic colors so geometry is crystal clear
def make_mat(name, col, rough=0.45, met=0.2):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*col, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = met
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m

m_gun   = make_mat("DiagGun",    (0.18, 0.20, 0.23), 0.45, 0.55)
m_cover = make_mat("DiagCover",  (0.28, 0.34, 0.42), 0.42, 0.55)
m_barrl = make_mat("DiagBarrel", (0.14, 0.16, 0.18), 0.42, 0.65)
m_opt   = make_mat("DiagOptic",  (0.85, 0.25, 0.18), 0.35, 0.30)  # bright red = built-in optic!
m_hdl   = make_mat("DiagHandle", (0.95, 0.72, 0.10), 0.35, 0.60)  # bright gold = M249_Factory_Handle!
m_carry = make_mat("DiagCarry",  (0.22, 0.65, 0.40), 0.45, 0.40)  # green = carry handle
m_box   = make_mat("DiagBox",    (0.22, 0.28, 0.18), 0.60, 0.05)
m_trans = bpy.data.materials.new("DiagHide")
m_trans.use_nodes = True
tnt = m_trans.node_tree
tnt.nodes.clear()
tout = tnt.nodes.new("ShaderNodeOutputMaterial")
tbsdf = tnt.nodes.new("ShaderNodeBsdfTransparent")
tnt.links.new(tbsdf.outputs["BSDF"], tout.inputs["Surface"])

for i, n in enumerate(slot_names):
    if i in arm_slots:
        me.materials[i] = m_trans
    elif i in opt_slots:
        me.materials[i] = m_opt
    elif n == "M249_Factory_Handle":
        me.materials[i] = m_hdl
    elif n == "M249_Factory_Cover":
        me.materials[i] = m_cover
    elif n == "M249_Factory_Barrel":
        me.materials[i] = m_barrl
    elif n == "M249_Factory_Carry":
        me.materials[i] = m_carry
    elif "Box" in n:
        me.materials[i] = m_box
    else:
        me.materials[i] = m_gun

# Setup Cycles GPU fast diagnostic render
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 24
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 4
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dev in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dev
            prefs.get_devices()
            if any(d.type == dev for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == dev)
                sc.cycles.device = "GPU"
                break
        except Exception:
            pass
except Exception:
    pass

w = bpy.data.worlds.new("W")
sc.world = w
w.use_nodes = True
wnt = w.node_tree
wnt.nodes.clear()
wbg = wnt.nodes.new("ShaderNodeBackground")
wbg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
wbg.inputs["Strength"].default_value = 1.2
wout = wnt.nodes.new("ShaderNodeOutputWorld")
wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

# Add 2 crisp studio lights
for lname, loc, en in [("L1", (0.6, 0.4, 0.6), 45), ("L2", (-0.6, 0.1, 0.5), 35)]:
    ld = bpy.data.lights.new(lname, type="AREA")
    ld.energy = en
    ld.size = 0.6
    lo = bpy.data.objects.new(lname, ld)
    sc.collection.objects.link(lo)
    lo.location = loc
    lo.rotation_euler = (Vector((0.05, 0.25, -0.02)) - lo.location).to_track_quat("-Z", "Y").to_euler()

cam_d = bpy.data.cameras.new("C")
cam_o = bpy.data.objects.new("C", cam_d)
sc.collection.objects.link(cam_o)
sc.camera = cam_o
sc.render.resolution_x = 960
sc.render.resolution_y = 600
sc.render.image_settings.file_format = "PNG"

def shoot(name, loc, target, lens=65.0, up_vec=Vector((-0.0871557, 0.0, 0.9961947))):
    cam_d.type = "PERSP"
    cam_d.lens = lens
    cam_o.location = Vector(loc)
    fwd = (Vector(target) - Vector(loc)).normalized()
    # Construct exact camera matrix with custom SightUp!
    right = fwd.cross(up_vec).normalized()
    up = right.cross(fwd).normalized()
    from mathutils import Matrix
    M = Matrix((
        (right.x, up.x, -fwd.x, loc[0]),
        (right.y, up.y, -fwd.y, loc[1]),
        (right.z, up.z, -fwd.z, loc[2]),
        (0, 0, 0, 1),
    ))
    cam_o.matrix_world = M
    sc.render.filepath = str(OUT / name)
    bpy.ops.render.render(write_still=True)

# 1. Right side WITH built-in red optic + gold charging handle
shoot("01_right_with_optic.png", (0.68, 0.28, 0.02), (0.05, 0.28, -0.02), lens=55)
# 2. Charging handle macro close-up (right side)
shoot("02_charge_handle_macro.png", (0.32, 0.26, -0.03), (0.075, 0.275, -0.042), lens=85)

# Now hide built-in optic slots to inspect what's underneath on the top cover & iron sights!
for i in opt_slots:
    me.materials[i] = m_trans

# 3. Right side WITHOUT built-in optic (inspect top rail, rear sight area, front sight!)
shoot("03_right_no_optic.png", (0.68, 0.28, 0.02), (0.05, 0.28, -0.02), lens=55)
# 4. Top-rear 3/4 view of top cover & front sight without optic
shoot("04_top_cover_no_optic.png", (0.28, -0.08, 0.16), (0.05, 0.28, 0.02), lens=60)
# 5. Exact Down-The-Sights ADS view along WPN_RearSight -> WPN_FrontSight!
sight_axis = (p_front - p_rear).normalized()
eye_pos = p_rear - sight_axis * 0.16  # 16 cm behind WPN_RearSight
# Place a tiny bright cyan crosshair dot at WPN_FrontSight & WPN_RearSight? Better: shoot raw first so we see exact center pixel!
shoot("05_ads_sightline_no_optic.png", eye_pos, p_front, lens=55)
# 6. Front sight macro (side-3/4)
shoot("06_front_sight_macro.png", (0.25, 0.50, 0.06), (0.05, 0.50, 0.02), lens=85)

print("DIAG_RENDERS_DONE")
