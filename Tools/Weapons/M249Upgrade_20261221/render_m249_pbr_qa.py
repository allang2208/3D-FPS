"""Render Pure-4K PBR Material QA views of Upgraded M249 in Blender 5.1 Cycles AgX:
1. Full Left-side & Right-side Factory Profiles (with upgraded 4K PBR matte phosphate steel, charcoal polymer, USGI OD ammo box, 5.56 NATO brass belt, CNC Rear Iron Sight!)
2. Macro close-up of Receiver + Charging Handle + USGI Ammo Box + 5.56 Belt (check dry matte texture, low saturation/contrast, zero glossy glare!)
3. Macro close-up of Flat Rail + FN M249 Rear Iron Sight (with baked 2K PBR!)
4. 1P ADS Down-The-Sights Textured Sight Picture!
"""
import math
from pathlib import Path
import bpy, bmesh
from mathutils import Vector, Matrix

BLEND_IN = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249Upgrade_20261221\M249_Master_R1.blend")
TEX_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249Upgrade_20261221\Textures")
OUT_DIR  = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\PBR_QA")
OUT_DIR.mkdir(parents=True, exist_ok=True)

P_FRONT_M = Vector((0.059867, 0.607503, 0.044826))
P_REAR_M  = Vector((0.057500, 0.178500, 0.044826))

bpy.ops.wm.open_mainfile(filepath=str(BLEND_IN))
arm = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"][0]
mesh_obj = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.name != "M249_RearIron_BakeSource"][0]
me = mesh_obj.data
bpy.data.objects["M249_RearIron_BakeSource"].hide_render = True

# Delete non-factory hidden slots in-memory for clean factory QA render
slots = [m.name for m in me.materials]
hide_names = {"Skin_UpperArm", "Skin_Forearm", "Skin_Hand", "M249_OpticRiser", "M249_Surface__NewBox",
              "FeedCase__NewBelt", "FeedLink__NewBelt", "FeedCopper__NewBelt", "M249_Factory_Foregrip"}
hide_si = {i for i, n in enumerate(slots) if n in hide_names}
bm = bmesh.new()
bm.from_mesh(me)
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in hide_si], context="FACES")
bm.to_mesh(me)
bm.free()

def build_pbr_mat(name, bc_path, nrm_path, orm_path):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def tex(p, cs):
        im = bpy.data.images.load(str(p), check_existing=True)
        im.colorspace_settings.name = cs
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = im
        return n

    t_bc  = tex(bc_path, "sRGB")
    t_orm = tex(orm_path, "Non-Color")
    t_nrm = tex(nrm_path, "Non-Color")

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])

    # Flip DirectX -Y back to OpenGL +Y for Blender viewport preview!
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_nrm.outputs["Color"], sep_n.inputs["Color"])
    inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    cmb_n = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sep_n.outputs["Red"], cmb_n.inputs["Red"])
    nt.links.new(inv_g.outputs["Value"], cmb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], cmb_n.inputs["Blue"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(cmb_n.outputs["Color"], nmap.inputs["Color"])

    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return m

def build_solid_mat(name, col, rough, met):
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

m_main = build_pbr_mat(
    "QA_M249_Main",
    TEX_DIR / "T_M249_26_Main_BaseColor_4K.png",
    TEX_DIR / "T_M249_26_Main_NormalDX_4K.png",
    TEX_DIR / "T_M249_26_Main_ORM_4K.png",
)
m_iron = build_pbr_mat(
    "QA_M249_RearIron",
    TEX_DIR / "T_M249_26_RearIron_BaseColor_2K.png",
    TEX_DIR / "T_M249_26_RearIron_NormalDX_2K.png",
    TEX_DIR / "T_M249_26_RearIron_ORM_2K.png",
)
m_case = build_solid_mat("QA_556_Brass",  (0.28, 0.21, 0.09), 0.42, 0.86)
m_link = build_solid_mat("QA_M27_Link",   (0.028, 0.030, 0.033), 0.52, 0.82)
m_copp = build_solid_mat("QA_556_Copper", (0.26, 0.12, 0.06), 0.42, 0.88)

for i, n in enumerate(slots):
    if n == "M249_Factory_RearIron":
        me.materials[i] = m_iron
    elif "FeedCase" in n:
        me.materials[i] = m_case
    elif "FeedLink" in n:
        me.materials[i] = m_link
    elif "FeedCopper" in n:
        me.materials[i] = m_copp
    else:
        me.materials[i] = m_main

# Neutral balanced AgX studio lighting (matching PKM review lighting!)
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.samples = 48; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Base Contrast"
sc.view_settings.exposure = 0.0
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
wbg = wnt.nodes.new("ShaderNodeBackground"); wbg.inputs["Color"].default_value = (0.14, 0.16, 0.19, 1); wbg.inputs["Strength"].default_value = 0.70
wnt.links.new(wbg.outputs["Background"], wnt.nodes.new("ShaderNodeOutputWorld").inputs["Surface"])

for lname, loc, en, sz in [
    ("KeyR", (0.95, 0.45, 0.75), 82, 0.9),
    ("FillL", (-0.95, 0.25, 0.65), 62, 1.0),
    ("RimTop", (0.08, 0.35, 1.05), 48, 0.8),
]:
    ld = bpy.data.lights.new(lname, type="AREA"); ld.energy = en; ld.size = sz
    lo = bpy.data.objects.new(lname, ld); sc.collection.objects.link(lo); lo.location = loc
    lo.rotation_euler = (Vector((0.055, 0.30, -0.02)) - lo.location).to_track_quat("-Z", "Y").to_euler()

cam_d = bpy.data.cameras.new("C"); cam_o = bpy.data.objects.new("C", cam_d)
sc.collection.objects.link(cam_o); sc.camera = cam_o
sc.render.resolution_x = 1280; sc.render.resolution_y = 720; sc.render.image_settings.file_format = "PNG"

def shoot(name, loc, target, lens=60.0):
    cam_d.lens = lens; cam_o.location = Vector(loc)
    fwd = (Vector(target) - Vector(loc)).normalized()
    right = fwd.cross(Vector((0.0, 0.0, 1.0))).normalized()
    up = right.cross(fwd).normalized()
    cam_o.matrix_world = Matrix(((right.x, up.x, -fwd.x, loc[0]), (right.y, up.y, -fwd.y, loc[1]), (right.z, up.z, -fwd.z, loc[2]), (0,0,0,1)))
    sc.render.filepath = str(OUT_DIR / name)
    bpy.ops.render.render(write_still=True)

shoot("PBR01_Left_Profile.png",       (-1.12, 0.31, 0.02), (0.05, 0.31, -0.04), 52.0)
shoot("PBR02_Right_Profile.png",      ( 1.22, 0.31, 0.02), (0.05, 0.31, -0.04), 52.0)
shoot("PBR03_Receiver_Charge_Macro.png", (0.44, 0.22, 0.06), (0.06, 0.25, -0.03), 58.0)
shoot("PBR04_RearIron_Macro.png",     (0.155, 0.085, 0.11), (0.057, 0.182, 0.035), 68.0)
s_axis = (P_FRONT_M - P_REAR_M).normalized()
shoot("PBR05_1P_ADS_Textured.png",    P_REAR_M - s_axis * 0.14, P_FRONT_M, 55.0)
print("M249_PBR_QA_DONE")
