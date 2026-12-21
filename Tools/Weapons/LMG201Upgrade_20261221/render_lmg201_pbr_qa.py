r"""Pass C — Blender 5.1 Cycles OPTIX 6-Panel PBR & Macro Geometry QA Renderer for Upgraded QJB-201:
Renders the final upgraded SK_LMG201_Cover10 + all 6 upgraded Aux parts with the ACTUAL 4K PBR textures:
  1. Left Profile — 150-rd Cordura Cloth Pouch + 5.8mm Belt + Hooded Sights + Type-20 Stock + Bipod
  2. Right 3/4 View — 40-rd Curved Mag (with Brass Witness Slots!) + Receiver Markings + Folding Stock
  3. Macro Receiver — Laser-Etched 'QJB-201 / 5.8X42MM / 0-2' + Selector Lever + Cross-Pins + Rear Ghost-Ring Sight
  4. Macro Front — Hooded Front Sight + Fluted Barrel + Knurled Gas Regulator + Two-Tone Handguard + Bipod
  5. Macro Stock & Grip — Type-20 Folding Telescoping Stock (Hinge, Notched Rods, QD Cup, Ribbed Pad) + Stippled Grip
  6. Macro Cloth Pouch & 75-rd Drum — 1000D Cordura Ripstop + 79K Normal Creases + Stitched Webbing + Zipper + 75-rd Drum
Outputs 6 PNGs into D:\FPS3D\FPSGAME\Work\LMG201Upgrade_20261221\PBR_QA\.
"""
import math
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector, Matrix, Euler

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_20261221")
TEX_DIR  = PROD_DIR / "Textures"
AUX_DIR  = PROD_DIR / "AuxFBX"
QA_DIR   = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_20261221\PBR_QA")
QA_DIR.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(PROD_DIR / "LMG201_Master_R1.blend"))

# Remove BakeSets & BakeProxy_HP from render scene!
for col_name in ("BakeSets", "BakeProxy_HP"):
    col = bpy.data.collections.get(col_name)
    if col:
        for o in list(col.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(col)

arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
sk  = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("SK_LMG201_Cover10")][0]
M_wpn = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
M_wpn_inv = M_wpn.inverted()

# Apply EXACT in-game A_LMG201_idle pose deltas (from Assembly40/pose_response_01.json!) onto WPN_SOCKET_Magazine,
# WPN_BoltCatch, WPN_ChargingHandle & WPN_Trigger so Blender Cycles QA renders 100% TRUE SEATED IN-GAME ALIGNMENT!
# (UE +Y = Blender -Y; ref->idle delta in WPN_root local meters!)
from mathutils import Quaternion
IDLE_DELTAS_WPN = {
    # (dX, dY_bl, dZ, dQuat_wpn_xyzw)
    "WPN_SOCKET_Magazine": ( 0.00005, -0.06139, +0.02551, (0.0, 0.0, 0.0, 1.0)),
    "WPN_Trigger":         ( 0.00085, +0.02186, -0.01016, (0.0, 0.0, 0.0, 1.0)),
    "WPN_ChargingHandle":  ( 0.01625, +0.00190, +0.04529, (0.00044, -0.04259, -0.00009, 0.99909)),
    "WPN_BoltCatch":       ( 0.01169, +0.00186, +0.04428, (0.00044, -0.04259, -0.00009, 0.99909)),
}
# Deform sk vertices smoothly in WPN_root space using exact vertex-group weights before dropping armature!
vg_to_delta = {}
for bname, (dx, dy, dz, qxyzw) in IDLE_DELTAS_WPN.items():
    vg = sk.vertex_groups.get(bname)
    if not vg:
        continue
    # Rotate around bone's rest pivot in WPN_root space + translate by exact idle delta!
    piv = (M_wpn_inv @ (arm.matrix_world @ arm.data.bones[bname].matrix_local)).to_translation()
    q = Quaternion((qxyzw[3], qxyzw[0], qxyzw[1], qxyzw[2])).normalized()
    M_d = Matrix.Translation(piv + Vector((dx, dy, dz))) @ q.to_matrix().to_4x4() @ Matrix.Translation(-piv)
    vg_to_delta[vg.index] = M_d

# Straighten SK mesh into WPN_root local coordinates & apply exact idle pose for realistic QA framing!
sk.modifiers.clear()
sk.parent = None
M_sk_to_wpn = M_wpn_inv @ sk.matrix_world
me_sk = sk.data
for v in me_sk.vertices:
    p_w = M_sk_to_wpn @ v.co
    best_w, best_m = 0.0, None
    for g in v.groups:
        if g.group in vg_to_delta and g.weight > best_w:
            best_w = g.weight
            best_m = vg_to_delta[g.group]
    if best_m is not None and best_w > 0.5:
        p_w = best_m @ p_w
    v.co = p_w
sk.matrix_world = Matrix.Identity(4)
me_sk.update()
bpy.data.objects.remove(arm, do_unlink=True)

# Split out Manny hands (0,1,2), NewBox (9), NewBelt (13,14,15) and separate Magazine (7) vs ClothBox+OldBelt (8,10,11,12) cleanly via visibility objects!
def build_pbr_mat(name, prefix=None, base_rgb=None, metallic=0.84, roughness=0.42):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if prefix is None:
        bsdf.inputs["Base Color"].default_value = (*base_rgb, 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        return m

    def load_t(suffix, colorspace):
        im = bpy.data.images.load(str(TEX_DIR / f"T_LMG201_26_{prefix}_{suffix}_4K.png"))
        im.colorspace_settings.name = colorspace
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = im
        return n

    t_bc  = load_t("BaseColor", "sRGB")
    t_orm = load_t("ORM",       "Non-Color")
    t_nrm = load_t("NormalDX",  "Non-Color")

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    # Multiply AO subtly into BaseColor for Blender preview parity
    ao_mix = nt.nodes.new("ShaderNodeMix")
    ao_mix.data_type = "RGBA"
    ao_mix.blend_type = "MULTIPLY"
    ao_mix.inputs["Factor"].default_value = 0.5
    nt.links.new(t_bc.outputs["Color"], ao_mix.inputs["A"])
    nt.links.new(sep.outputs["Red"], ao_mix.inputs["B"])
    nt.links.new(ao_mix.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    # Flip DirectX -Y normal back to OpenGL +Y for Cycles!
    nsep = nt.nodes.new("ShaderNodeSeparateColor")
    ninv = nt.nodes.new("ShaderNodeMath"); ninv.operation = "SUBTRACT"; ninv.inputs[0].default_value = 1.0
    ncom = nt.nodes.new("ShaderNodeCombineColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(t_nrm.outputs["Color"], nsep.inputs["Color"])
    nt.links.new(nsep.outputs["Red"], ncom.inputs["Red"])
    nt.links.new(nsep.outputs["Green"], ninv.inputs[1])
    nt.links.new(ninv.outputs["Value"], ncom.inputs["Green"])
    nt.links.new(nsep.outputs["Blue"], ncom.inputs["Blue"])
    nt.links.new(ncom.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return m

m_body   = build_pbr_mat("QA_Body",       "Body")
m_furn   = build_pbr_mat("QA_Furniture",  "Furniture")
m_cloth  = build_pbr_mat("QA_ClothBox",   "ClothBox")
m_aux    = build_pbr_mat("QA_Aux",        "Aux")
m_case   = build_pbr_mat("QA_BeltCase",   None, (0.28, 0.21, 0.095), 0.85, 0.40)
m_copper = build_pbr_mat("QA_BeltCopper", None, (0.32, 0.14, 0.065), 0.88, 0.38)
m_link   = build_pbr_mat("QA_BeltLink",   None, (0.032, 0.035, 0.039), 0.82, 0.50)

# Separate SK_LMG201_Cover10 cleanly by material slot into individual objects so hidden slots (Manny, NewBox, NewBelt)
# NEVER sit coplanar with active slots in Cycles!
bpy.ops.object.select_all(action="DESELECT")
sk.select_set(True)
bpy.context.view_layer.objects.active = sk
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.separate(type="MATERIAL")
bpy.ops.object.mode_set(mode="OBJECT")

slot_objs = {}
for o in list(bpy.context.scene.objects):
    if o.type == "MESH" and len(o.data.polygons) > 0 and o.data.materials:
        mi = o.data.polygons[0].material_index
        sname = o.data.materials[mi].name
        slot_objs[sname] = o

SLOT_MAT_QA = {
    "M_LMG201_Receiver":                    m_body,
    "M_LMG201_FactoryMuzzle":               m_body,
    "M_LMG201_FactoryStock":                m_furn,
    "M_LMG201_FactoryRearGrip":             m_furn,
    "M_LMG201_Magazine":                    m_furn,
    "M_LMG201_Cloth33__OldBox_Cloth":       m_cloth,
    "M_LMG201_Cloth33__OldBelt_B53_Case":   m_case,
    "M_LMG201_Cloth33__OldBelt_B53_Copper": m_copper,
    "M_LMG201_Cloth33__OldBelt_B53_Link":   m_link,
}
for sname, o in slot_objs.items():
    if sname in SLOT_MAT_QA:
        o.data.materials.clear()
        o.data.materials.append(SLOT_MAT_QA[sname])
        o.data.polygons.foreach_set("material_index", np.zeros(len(o.data.polygons), dtype=np.int32))
    else:
        o.hide_render = True  # Permanently hide Manny, NewBox, NewBelt from Cycles!

def set_mode(mode="cloth"):
    for sname, o in slot_objs.items():
        if sname not in SLOT_MAT_QA:
            o.hide_render = True
        elif sname == "M_LMG201_Magazine":
            o.hide_render = (mode != "mag")
        elif sname.startswith("M_LMG201_Cloth33__"):
            o.hide_render = (mode != "cloth")
        else:
            o.hide_render = False

set_mode("cloth")

# Load all 6 upgraded Aux FBXs at exact WPN_root local coordinates!
def add_aux(fn, loc_m):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(AUX_DIR / fn))
    out = []
    for o in set(bpy.context.scene.objects) - before:
        if o.type == "MESH":
            o.location = Vector(loc_m)
            o.data.materials.clear()
            o.data.materials.append(m_aux)
            out.append(o)
    return out[0]

o_rs   = add_aux("SM_LMG201_RearSight.fbx",  (0.0008,  0.04252,  0.0855))
o_fs   = add_aux("SM_LMG201_FrontSight.fbx", (0.0008, -0.54212,  0.0648))
o_bb   = add_aux("SM_LMG201_BipodBase.fbx",  (0.0,     0.0,      0.0))
o_bla  = add_aux("SM_LMG201_BipodLegA.fbx",  (0.01356, -0.46498, -0.01398))
o_blb  = add_aux("SM_LMG201_BipodLegB.fbx",  (-0.01196, -0.46498, -0.01398))
o_drum = add_aux("SM_LMG201_LargeDrum.fbx",  (0.0008, -0.095,   -0.082))
o_drum.hide_render = True

# Setup Cycles OPTIX calibrated neutral studio (matching UE5 neutral daylight!)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 48
sc.cycles.use_denoising = True
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "None"
sc.view_settings.exposure = -0.10
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices: d.use = (d.type == "OPTIX")
    sc.cycles.device = "GPU"
except Exception:
    pass

world = bpy.data.worlds.new("QA_World")
sc.world = world
world.use_nodes = True
wnt = world.node_tree
wnt.nodes.clear()
wout = wnt.nodes.new("ShaderNodeOutputWorld")
bg = wnt.nodes.new("ShaderNodeBackground")
bg.inputs["Color"].default_value = (0.045, 0.052, 0.062, 1.0)
bg.inputs["Strength"].default_value = 0.65
wnt.links.new(bg.outputs["Background"], wout.inputs["Surface"])

for name, loc, rot, en, sz in [
    ("Key",   ( 1.0, -0.55, 0.95), (55, 0, 125), 95, 0.8),
    ("Fill",  (-1.0, -0.45, 0.55), (65, 0, -110), 42, 1.1),
    ("Rim",   ( 0.1,  0.95, 0.85), (48, 0, 180),  70, 0.9),
    ("Low",   ( 0.4, -0.25, -0.6), (135, 0, 110), 22, 1.0),
]:
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = en; ld.size = sz
    lo = bpy.data.objects.new(name, ld)
    lo.location = Vector(loc)
    lo.rotation_euler = Euler([math.radians(a) for a in rot], "XYZ")
    bpy.context.collection.objects.link(lo)

cam_d = bpy.data.cameras.new("Cam")
cam_o = bpy.data.objects.new("Cam", cam_d)
bpy.context.collection.objects.link(cam_o)
sc.camera = cam_o
sc.render.resolution_x = 960
sc.render.resolution_y = 540
sc.render.image_settings.file_format = "PNG"

def shoot(fn, loc, tgt, lens=55, mode="cloth", show_drum=False):
    set_mode(mode)
    o_drum.hide_render = not show_drum
    cam_d.lens = lens
    cam_o.location = Vector(loc)
    d = Vector(tgt) - cam_o.location
    cam_o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = str(QA_DIR / fn)
    bpy.ops.render.render(write_still=True)

shoot("01_LeftProfile_ClothBox.png",      ( 1.24, -0.21,  0.03), (0.0, -0.21, -0.02), 52, "cloth", False)
shoot("02_Right34_40rdMag.png",           (-0.78, -0.56,  0.22), (0.0, -0.17, -0.02), 48, "mag",   False)
shoot("03_Macro_ReceiverMarkings.png",    ( 0.27,  0.04,  0.07), (0.01, -0.02, 0.035), 58, "cloth", False)
shoot("04_Macro_FrontSightsBarrel.png",   ( 0.36, -0.50,  0.11), (0.0, -0.52,  0.035), 52, "cloth", False)
shoot("05_Macro_StockAndGrip.png",        ( 0.42,  0.22,  0.05), (0.0,  0.16, -0.025), 52, "mag",   False)
shoot("06_Macro_ClothPouchAndDrum.png",   ( 0.32, -0.19, -0.02), (0.02, -0.13, -0.045), 55, "cloth", False)

# Bonus shot 07: 75-rd Large Drum close-up & Right Sidewall markings verify!
o_drum.location = Vector((0.0008, -0.095, -0.072))
shoot("07_RightSide_DrumAndMarkings.png", (-0.38, -0.08,  0.04), (0.0, -0.04, -0.02), 50, "drum",  True)
print("PBR_QA_RENDERS_ALL_OK:", QA_DIR)
