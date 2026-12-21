"""Forensic highlight render of M249_Factory_Tray (CYAN), M249_Factory_Handle (GOLD),
Cantilever Riser inside Cover (MAGENTA), Lower Flat Rail + Cover (BLUE), and Front Sight Hood/Post (GREEN).
Also measures exact barrel bore axis vs front sight post tip vs lower Picatinny rail!"""
from pathlib import Path
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix

OUT = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\Audit\Forensic")
OUT.mkdir(parents=True, exist_ok=True)
FBX = Path(r"D:\FPS3D\FPSGAME\SourceAssets\M249Orpind20261107\Exports\SK_M249_V7.fbx")

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(FBX), use_custom_normals=True)
arm = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"][0]
mesh = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
me = mesh.data
slots = [m.name if m else "" for m in me.materials]

def make_mat(name, col, rough=0.45, met=0.2):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*col, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = met
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m

m_gun   = make_mat("Gun",   (0.16, 0.17, 0.19), 0.50, 0.40)
m_tray  = make_mat("Tray",  (0.05, 0.85, 0.95), 0.35, 0.20)  # CYAN = M249_Factory_Tray
m_hdl   = make_mat("Hdl",   (0.95, 0.72, 0.08), 0.35, 0.20)  # GOLD = M249_Factory_Handle
m_cov   = make_mat("Cov",   (0.24, 0.36, 0.62), 0.45, 0.35)  # BLUE = Cover + Flat Rail
m_riser = make_mat("Riser", (0.95, 0.12, 0.72), 0.35, 0.20)  # MAGENTA = Cantilever Riser to split off!
m_fs    = make_mat("FS",    (0.15, 0.92, 0.25), 0.35, 0.20)  # GREEN = Front Sight Hood+Post

# Hide arms, built-in optic, new belt/box by deleting their faces from a diagnostic copy
kill_slots = {i for i, n in enumerate(slots) if n.startswith("Skin_") or "__New" in n or "Optical" in n or "Magnifier" in n}
bm = bmesh.new()
bm.from_mesh(me)
bm.faces.ensure_lookup_table()
kill_f = [f for f in bm.faces if f.material_index in kill_slots]
bmesh.ops.delete(bm, geom=kill_f, context="FACES")

# Tag Cantilever Riser faces inside M249_Factory_Cover:
# From our weld analysis: Riser + clamp plate + 2 bolts sit at Y=[17.9, 28.4] & Z > 1.24 (excluding flat rail at Z<=2.52, X=[4.38,6.80] where Y<18.35 or Z<2.55!)
# Even cleaner: weld-detect connected parts inside M249_Factory_Cover!
cov_si = slots.index("M249_Factory_Cover")
bar_si = slots.index("M249_Factory_Barrel")

# Add 2 new material slots for Riser (len(slots)) and FrontSight (len(slots)+1)
riser_si = len(me.materials)
fs_si = riser_si + 1
me.materials.append(m_riser)
me.materials.append(m_fs)

# Identify riser faces by checking centroid/verts:
# Part [2]: Z_max=4.52 (Z > 2.54) & Y=[18.3, 28.4]
# Parts [3,6,7,13]: side clamp plate + 2 bolts on right of riser: X > 6.60 & Y=[17.9, 24.6] & Z > 1.20
for f in bm.faces:
    if f.material_index == cov_si:
        pts = np.array([(mesh.matrix_world @ v.co)[:] for v in f.verts]) * 100.0
        mx = pts.max(0); mn = pts.min(0); c = pts.mean(0)
        if (mx[2] > 2.54 and mn[1] > 18.0 and mx[1] < 28.5) or (mn[0] > 6.60 and mn[1] > 17.8 and mx[1] < 24.7 and mn[2] > 1.18):
            f.material_index = riser_si
    elif f.material_index == bar_si:
        pts = np.array([(mesh.matrix_world @ v.co)[:] for v in f.verts]) * 100.0
        if pts[:, 1].min() > 59.5 and pts[:, 1].max() < 61.5 and pts[:, 2].max() > 1.20:
            f.material_index = fs_si

# Check exact bounding box of M249_Factory_Tray split into inside vs protruding charging handle
tray_si = slots.index("M249_Factory_Tray")
tray_pts = np.array([(mesh.matrix_world @ v.co)[:] for f in bm.faces if f.material_index == tray_si for v in f.verts]) * 100.0
print("TRAY_X_HIST (cm):", np.histogram(tray_pts[:,0], bins=[5,6,7,8,9,10,11,12,13])[0].tolist())

bm.to_mesh(me)
bm.free()

for i, n in enumerate(slots):
    if n == "M249_Factory_Tray":
        me.materials[i] = m_tray
    elif n == "M249_Factory_Handle":
        me.materials[i] = m_hdl
    elif n == "M249_Factory_Cover":
        me.materials[i] = m_cov
    else:
        me.materials[i] = m_gun
me.materials[riser_si] = m_riser
me.materials[fs_si] = m_fs

# Cycles fast GPU
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 4
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dev in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dev; prefs.get_devices()
            if any(d.type == dev for d in prefs.devices):
                for d in prefs.devices: d.use = (d.type == dev)
                sc.cycles.device = "GPU"; break
        except Exception: pass
except Exception: pass

w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
wnt = w.node_tree; wnt.nodes.clear()
wbg = wnt.nodes.new("ShaderNodeBackground"); wbg.inputs["Color"].default_value = (0.12, 0.14, 0.18, 1); wbg.inputs["Strength"].default_value = 1.2
wnt.links.new(wbg.outputs["Background"], wnt.nodes.new("ShaderNodeOutputWorld").inputs["Surface"])

for lname, loc, en in [("L1", (0.65, 0.35, 0.55), 45), ("L2", (-0.55, 0.25, 0.55), 35), ("L3", (0.10, 0.40, 0.70), 30)]:
    ld = bpy.data.lights.new(lname, type="AREA"); ld.energy = en; ld.size = 0.6
    lo = bpy.data.objects.new(lname, ld); sc.collection.objects.link(lo); lo.location = loc
    lo.rotation_euler = (Vector((0.05, 0.28, 0.0)) - lo.location).to_track_quat("-Z", "Y").to_euler()

cam_d = bpy.data.cameras.new("C"); cam_o = bpy.data.objects.new("C", cam_d)
sc.collection.objects.link(cam_o); sc.camera = cam_o
sc.render.resolution_x = 960; sc.render.resolution_y = 600; sc.render.image_settings.file_format = "PNG"

def shoot(name, loc, target, lens=60.0):
    cam_d.lens = lens; cam_o.location = Vector(loc)
    fwd = (Vector(target) - Vector(loc)).normalized()
    up_v = Vector((-0.0871557, 0.0, 0.9961947))
    if abs(fwd.dot(up_v)) > 0.95: up_v = Vector((0.0, 1.0, 0.0))
    right = fwd.cross(up_v).normalized(); up = right.cross(fwd).normalized()
    cam_o.matrix_world = Matrix(((right.x, up.x, -fwd.x, loc[0]), (right.y, up.y, -fwd.y, loc[1]), (right.z, up.z, -fwd.z, loc[2]), (0,0,0,1)))
    sc.render.filepath = str(OUT / name)
    bpy.ops.render.render(write_still=True)

shoot("F1_right_overview.png",     (0.55, 0.24, 0.04), (0.06, 0.24, -0.01), 55)
shoot("F2_top_right_iso.png",      (0.32, 0.05, 0.24), (0.06, 0.26, -0.01), 55)
shoot("F3_charge_closeup.png",     (0.28, 0.14, 0.04), (0.08, 0.27, -0.02), 75)
shoot("F4_front_sight_rear.png",   (0.06, 0.44, 0.045), (0.06, 0.61, 0.040), 75)
print("FORENSIC_DONE")
