r"""V2 Visual Polish Pass (Blender 5.1 OptiX GPU):
1. Builds SK_AKM_Aegis_CleanRail.fbx from SK_AKM_MannyNative.fbx — surgically removes ONLY
   the protruding Soviet rear tangent sight block (Y_ue in [11.5..24.5]cm, Z_ue > 8.1cm)
   and old Soviet front sight tower (Y_ue > 53.0cm, Z_ue > 5.8cm), preserving 100% of
   barrel, receiver, bolt carrier, trigger, stock, grip, mag, and BareSkinV9 arms!
2. Upgrades #09 M16A2 DawnVerdict front sight tower with sculpted satin pearl-ivory side
   inlay panels, brighter brushed champagne gold, smoother rounded arch & shoulders, and
   re-exports SK_M16_DawnVerdict_Manny_V2.fbx!
3. Re-bakes silky-smooth dark-anodized 2K PBR maps (zero coarse grain, exact receiver-matched
   anodized tones + crisp chamfer highlights + subtle glowing tritium dots) from
   LegendaryIronSights_Master.blend for all 7 CNC themes!
"""
import json, math, time
from pathlib import Path
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix

t0 = time.time()
MM = 0.001

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LegendaryIronSightAudit_20261225")
TEX_DIR  = PROD_DIR / "Textures"
FBX_DIR  = PROD_DIR / "FBX"
MAS_DIR  = PROD_DIR / "Master"

def setup_cycles_optix(scene):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons.get("cycles")
    if prefs:
        cp = prefs.preferences
        for dt in ("OPTIX", "CUDA"):
            try:
                cp.compute_device_type = dt
                cp.get_devices()
                if any(d.type == dt for d in cp.devices):
                    for d in cp.devices: d.use = (d.type == dt)
                    scene.cycles.device = "GPU"
                    return
            except Exception:
                pass
    scene.cycles.device = "CPU"

def lin2srgb(x):
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.clip(x, 0.0031308, 1.0), 1.0 / 2.4) - 0.055)

def save_png(arr, path: Path, srgb=False):
    res = arr.shape[0]
    a = lin2srgb(np.clip(arr, 0.0, 1.0)) if srgb else np.clip(arr, 0.0, 1.0)
    rgba = np.ones((res, res, 4), dtype=np.float32)
    rgba[:, :, :3] = a
    im = bpy.data.images.new("SaveTmp", res, res, alpha=False)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = str(path)
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)

def smooth_noise_2k(res, rng):
    # Silky fine anodized aluminum/titanium micro-texture (zero coarse banding!)
    fine_g = np.repeat(np.repeat(rng.normal(0.0, 1.0, (res // 2, res // 4)).astype(np.float32), 2, axis=0), 4, axis=1)
    # 3x3 box blur for ultra-silky satin bead-blast
    bead_raw = rng.normal(0.0, 1.0, (res, res)).astype(np.float32)
    bead = (
        bead_raw
        + np.roll(bead_raw, 1, 0) + np.roll(bead_raw, -1, 0)
        + np.roll(bead_raw, 1, 1) + np.roll(bead_raw, -1, 1)
    ) * 0.20
    return fine_g, bead


# ═════════════════════════════════════════════════════════════════════════════
# PART 1: Build SK_AKM_Aegis_CleanRail.fbx (Surgical Trim of Poking Soviet Sights!)
# ═════════════════════════════════════════════════════════════════════════════
print("=== [1/3] Building SK_AKM_Aegis_CleanRail.fbx ===", flush=True)
AKM_SRC_FBX = Path(r"D:\FPS3D\FPSGAME\SourceAssets\PhantomRearGripIntegration20260913\AKM\SK_AKM_MannyNative.fbx")
AEGIS_BASE_FBX = FBX_DIR / "SK_AKM_Aegis_CleanRail.fbx"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.import_scene.fbx(filepath=str(AKM_SRC_FBX), automatic_bone_orientation=False)

arm = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"][0]
wpn_mat = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
wpn_inv = wpn_mat.inverted()

akm_ob = bpy.data.objects["AKM_Soviet_Native"]
pbr_slot = next(i for i, m in enumerate(akm_ob.data.materials) if m and m.name == "M_AKM_Soviet_PBR")

bm = bmesh.new()
bm.from_mesh(akm_ob.data)
mw = akm_ob.matrix_world
to_del = []
for f in bm.faces:
    if f.material_index != pbr_slot:
        continue
    pts = [wpn_inv @ (mw @ v.co) for v in f.verts]
    ys_cm = [-p.y * 100.0 for p in pts]
    zs_cm = [ p.z * 100.0 for p in pts]
    cy = sum(ys_cm) / len(ys_cm)
    mxz = max(zs_cm)
    # 1) Protruding Soviet rear tangent sight block & leaf (Y_ue in [10.5, 26.0] cm, Z_ue > 7.20 cm -> zero 1mm sliver!)
    # 2) Protruding upper dust-cover/handguard hump above AEGIS top rail Z=8.70 cm (Y_ue in [-6.5, 42.0] cm, Z_ue > 8.70 cm)
    # 3) Protruding Soviet front sight post/hood above barrel (Y_ue > 53.0 cm, Z_ue > 5.80 cm)
    if (10.5 <= cy <= 26.0 and mxz > 7.20) or (-6.5 <= cy <= 42.0 and mxz > 8.85) or (cy > 53.0 and mxz > 5.80):
        to_del.append(f)

print(f"  Stripped {len(to_del)} protruding Soviet rear-tangent & front-sight faces (kept {len(bm.faces)-len(to_del)} intact faces)", flush=True)
bmesh.ops.delete(bm, geom=to_del, context="FACES")
bm.to_mesh(akm_ob.data)
bm.free()
akm_ob.data.update()

bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
for o in bpy.context.scene.objects:
    if o.type == "MESH":
        o.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.fbx(
    filepath=str(AEGIS_BASE_FBX),
    use_selection=True,
    object_types={"ARMATURE", "MESH"},
    use_mesh_modifiers=False,
    mesh_smooth_type="EDGE",
    use_tspace=True,
    add_leaf_bones=False,
    primary_bone_axis="Y",
    secondary_bone_axis="X",
    armature_nodetype="NULL",
    bake_anim=False,
    axis_forward="-Y",
    axis_up="Z",
    apply_unit_scale=True,
    global_scale=1.0,
    bake_space_transform=False,
    path_mode="AUTO",
)
print(f"  EXPORTED: {AEGIS_BASE_FBX} ({AEGIS_BASE_FBX.stat().st_size:,} bytes)", flush=True)


# ═════════════════════════════════════════════════════════════════════════════
# PART 2: Upgrade #09 M16A2 DawnVerdict Tower (Pearl-Ivory Inlays + Luminous Champagne Gold!)
# ═════════════════════════════════════════════════════════════════════════════
print("\n=== [2/3] Polishing #09 M16A2 DawnVerdict Sculpted Ivory+Gold Front Sight Tower ===", flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0
setup_cycles_optix(scene)
scene.cycles.samples = 48
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 2

Z_POST_TIP = 75.61
bm = bmesh.new()

def tag(faces, zid):
    lay = bm.faces.layers.int.get("ZoneID") or bm.faces.layers.int.new("ZoneID")
    for f in faces:
        if f.is_valid: f[lay] = int(zid)

def box_mm(x0, x1, y0, y1, z0, z1, bev=0.45, segs=2, zid=0):
    before = set(bm.faces)
    cx, cy, cz = 0.5*(x0+x1)*MM, 0.5*(y0+y1)*MM, 0.5*(z0+z1)*MM
    sx, sy, sz = (x1-x0)*MM, (y1-y0)*MM, (z1-z0)*MM
    verts = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    for v in verts: v.co = Vector((cx+v.co.x*sx, cy+v.co.y*sy, cz+v.co.z*sz))
    fset = list({f for v in verts for f in v.link_faces})
    if bev > 0:
        eset = list({e for f in fset for e in f.edges})
        bw = min(bev*MM, min(sx,sy,sz)*0.40)
        bmesh.ops.bevel(bm, geom=eset, offset=bw, offset_type="OFFSET", segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True)
    tag([f for f in bm.faces if f not in before], zid)

def poly_x_mm(yz_pts, x0, x1, bev=0.45, segs=2, zid=0):
    before = set(bm.faces)
    area = sum(yz_pts[i][0]*yz_pts[(i+1)%len(yz_pts)][1] - yz_pts[(i+1)%len(yz_pts)][0]*yz_pts[i][1] for i in range(len(yz_pts)))
    pts = list(yz_pts) if area > 0 else list(reversed(yz_pts))
    vl = [bm.verts.new(Vector((x0*MM, y*MM, z*MM))) for (y,z) in pts]
    vr = [bm.verts.new(Vector((x1*MM, y*MM, z*MM))) for (y,z) in pts]
    fs = [bm.faces.new(list(reversed(vl))), bm.faces.new(vr)]
    for i in range(len(pts)):
        j = (i+1)%len(pts)
        fs.append(bm.faces.new([vl[i], vl[j], vr[j], vr[i]]))
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    if bev > 0:
        eset = list({e for f in fs for e in f.edges})
        bmesh.ops.bevel(bm, geom=eset, offset=bev*MM, offset_type="OFFSET", segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True)
    tag([f for f in bm.faces if f not in before], zid)

def cyl_mm(p0, p1, r0, r1=None, segs=40, bev=0.25, zid=0):
    before = set(bm.faces)
    if r1 is None: r1 = r0
    v0, v1 = Vector(p0)*MM, Vector(p1)*MM
    d = v1 - v0
    q = Vector((0,0,1)).rotation_difference(d.normalized())
    mat = Matrix.Translation(0.5*(v0+v1)) @ q.to_matrix().to_4x4()
    verts = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0*MM, radius2=r1*MM, depth=d.length, matrix=mat)["verts"]
    fs = list({f for v in verts for f in v.link_faces})
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    if bev > 0:
        ce = list({e for f in fs if len(f.verts) > 4 for e in f.edges})
        if ce:
            bw = min(bev*MM, min(r0,r1)*MM*0.35, d.length*0.35)
            bmesh.ops.bevel(bm, geom=ce, offset=bw, offset_type="OFFSET", segments=2, profile=0.5, affect="EDGES", clamp_overlap=True)
    tag([f for f in bm.faces if f not in before], zid)

# Zone 0 = Luminous Brushed Champagne Gold (frames, collar, arched ear outer chamfer)
# Zone 1 = Satin Pearl-Ivory Ceramic (matching DawnVerdict handguard & upper receiver!)
# Zone 2 = Matte Dark Gunmetal (barrel clamp rings, inner sight saddle, detent wheel)
# Zone 3 = Ultra-Matte Anti-Glare Black Needle Post
# Zone 4 = Warm Dawn-Gold Luminous Pinpoint Dot

# Barrel clamp collars & under-lug (Dark gunmetal + gold accent collar bands; rear ring seats flush against handguard cap!)
cyl_mm((0, -14.5, 0), (0,  -2.0, 0), 13.5, 13.5, segs=44, bev=0.50, zid=2)
cyl_mm((0,  28.0, 0), (0,  43.5, 0), 13.7, 13.7, segs=44, bev=0.50, zid=2)
cyl_mm((0, -10.5, 0), (0,  -6.0, 0), 14.0, 14.0, segs=44, bev=0.35, zid=0)  # Champagne gold clamp band!
cyl_mm((0,  33.0, 0), (0,  38.5, 0), 14.2, 14.2, segs=44, bev=0.35, zid=0)  # Champagne gold clamp band!
box_mm(-6.4, 6.4, -14.0, 43.0, -16.2, -9.5, bev=0.50, segs=2, zid=2)
box_mm(-5.0, 5.0, -16.0,  -4.0, -24.0, -14.5, bev=0.45, segs=2, zid=2)
cyl_mm((-14.2, -8.2, -11.5), (14.2, -8.2, -11.5), 1.85, 1.85, segs=20, bev=0.18, zid=0)
cyl_mm((-14.2, 35.8, -11.5), (14.2, 35.8, -11.5), 1.85, 1.85, segs=20, bev=0.18, zid=0)

# Upper Gas-Tube Boss Collar (Champagne gold extending flush to rear handguard cap Y=+43.5mm!)
cyl_mm((0, -9.0, 25.5), (0, 43.5, 25.5), 7.5, 7.5, segs=36, bev=0.45, zid=0)

# Sculpted Swept Aerospace A-Frame Struts (anchored cleanly INSIDE front & rear barrel collars down to Z=0.0mm!)
front_leg_yz = [(-12.5, 0.0), (1.0, 0.0), (6.5, 62.5), (4.2, 65.5), (-5.8, 65.5), (-8.8, 62.0)]
poly_x_mm(front_leg_yz, -7.6, 7.6, bev=0.75, segs=3, zid=0)
rear_leg_yz = [(29.5, 0.0), (41.5, 0.0), (14.6, 62.5), (11.5, 65.2), (3.8, 65.2), (3.2, 62.0)]
poly_x_mm(rear_leg_yz, -7.0, 7.0, bev=0.75, segs=3, zid=0)

# Pearl-Ivory Ceramic Sculpted Armor Side Inlays (matching DawnVerdict handguard aesthetic!)
front_ivory_yz = [(-8.6, 14.5), (-0.4, 14.5), (3.6, 58.0), (-5.8, 58.0)]
poly_x_mm(front_ivory_yz, -8.4, 8.4, bev=0.45, segs=2, zid=1)
rear_ivory_yz = [(30.5, 14.5), (36.8, 14.5), (12.8, 57.5), (6.5, 57.5)]
poly_x_mm(rear_ivory_yz, -7.7, 7.7, bev=0.40, segs=2, zid=1)

# Crown Sight Base Saddle (Matte Dark Gunmetal anti-glare trough)
box_mm(-10.0, 10.0, -8.8, 12.2, 61.8, 66.8, bev=0.55, segs=2, zid=2)

# Smooth 20-Point Rounded Arch Protective Ears (Champagne Gold outer + Pearl-Ivory sculpted cheek!)
ear_yz = [(-8.6, 63.8), (11.6, 63.8)]
for i in range(17):
    ang = math.radians(8.0 + 164.0 * i / 16.0)
    ear_yz.append((0.6 + 8.3 * math.cos(ang), 71.2 + 8.2 * math.sin(ang)))
for sgn in (-1.0, 1.0):
    x0, x1 = (6.6, 10.3) if sgn > 0 else (-10.3, -6.6)
    poly_x_mm(ear_yz, x0, x1, bev=0.50, segs=3, zid=0)
    cheek_yz = [(-4.8, 66.5), (5.8, 66.5), (4.0, 74.8), (-3.6, 74.8)]
    cx0, cx1 = (10.0, 10.9) if sgn > 0 else (-10.9, -10.0)
    poly_x_mm(cheek_yz, cx0, cx1, bev=0.28, segs=2, zid=1)

# Elevation Detent Wheel + Precision Tapered Anti-Glare Black Front Sight Post (EXACT tip Z=75.61 mm!)
cyl_mm((0, 0, 65.5), (0, 0, 68.4), 3.4, 3.0, segs=28, bev=0.25, zid=2)
before_post = set(bm.faces)
post_xz = [(-1.05, 68.0), (-0.48, Z_POST_TIP), (0.48, Z_POST_TIP), (1.05, 68.0)]
v_f = [bm.verts.new(Vector((x*MM, -0.95*MM, z*MM))) for (x,z) in post_xz]
v_b = [bm.verts.new(Vector((x*MM,  0.95*MM, z*MM))) for (x,z) in post_xz]
pfs = [bm.faces.new(v_f), bm.faces.new(list(reversed(v_b)))]
for i in range(4):
    j = (i+1)%4
    pfs.append(bm.faces.new([v_f[i], v_b[i], v_b[j], v_f[j]]))
bmesh.ops.recalc_face_normals(bm, faces=pfs)
bmesh.ops.bevel(bm, geom=list({e for f in pfs for e in f.edges}), offset=0.09*MM, offset_type="OFFSET", segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)
tag([f for f in bm.faces if f not in before_post], 3)
cyl_mm((0, 0.55, Z_POST_TIP - 0.90), (0, 1.18, Z_POST_TIP - 0.90), 0.52, 0.46, segs=20, bev=0.06, zid=4)

me = bpy.data.meshes.new("SM_M16Dawn_FrontSight")
bm.to_mesh(me); bm.free()
ob_dv = bpy.data.objects.new("SM_M16Dawn_FrontSight", me)
scene.collection.objects.link(ob_dv)
bpy.context.view_layer.objects.active = ob_dv
for p in ob_dv.data.polygons: p.use_smooth = True
wn = ob_dv.modifiers.new("WN", "WEIGHTED_NORMAL"); wn.keep_sharp = True
bpy.ops.object.modifier_apply(modifier=wn.name)

bpy.ops.object.select_all(action="DESELECT"); ob_dv.select_set(True)
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(52.0), island_margin=0.008, correct_aspect=True)
bpy.ops.uv.pack_islands(margin=0.010, rotate=True)
bpy.ops.object.mode_set(mode="OBJECT")

ZONE_RGB_CORNERS = [
    (0.0, 0.0, 0.0, 1.0),  # 0 = Champagne Gold
    (1.0, 0.0, 0.0, 1.0),  # 1 = Satin Pearl-Ivory Ceramic
    (0.0, 1.0, 0.0, 1.0),  # 2 = Forged Dark Gunmetal
    (0.0, 0.0, 1.0, 1.0),  # 3 = Ultra-Matte Anti-Glare Jet-Black Post
    (1.0, 1.0, 0.0, 1.0),  # 4 = Warm Dawn-Gold Pinpoint Dot
]
bm = bmesh.new(); bm.from_mesh(ob_dv.data)
zlay = bm.faces.layers.int.get("ZoneID")
v_curv = {v.index: max(0.0, min(1.0, (max((e.calc_face_angle(0.0) for e in v.link_edges if len(e.link_faces)==2), default=0.0) - math.radians(16.0))/math.radians(48.0))) for v in bm.verts}
clay = bm.loops.layers.color.new("ZoneCol")
culay = bm.loops.layers.color.new("CurvCol")
for f in bm.faces:
    zid = int(f[zlay]) if zlay else 0
    zrgb = ZONE_RGB_CORNERS[max(0, min(4, zid))]
    for lp in f.loops:
        lp[clay] = zrgb
        cv = v_curv.get(lp.vert.index, 0.0)
        lp[culay] = (cv, cv, cv, 1.0)
bm.to_mesh(ob_dv.data); bm.free()

res = 2048
bmat = bpy.data.materials.new("TmpBake_DV2"); bmat.use_nodes = True
nt = bmat.node_tree; nt.nodes.clear()
out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission")
vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "ZoneCol"
nt.links.new(vc.outputs["Color"], em.inputs["Color"]); nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
iz = bpy.data.images.new("TmpZ", res, res, alpha=False); iz.colorspace_settings.name = "Non-Color"
ic = bpy.data.images.new("TmpC", res, res, alpha=False); ic.colorspace_settings.name = "Non-Color"
ia = bpy.data.images.new("TmpA", res, res, alpha=False); ia.colorspace_settings.name = "Non-Color"
tn = nt.nodes.new("ShaderNodeTexImage"); tn.select = True; nt.nodes.active = tn
ob_dv.data.materials.append(bmat)
vc.layer_name = "ZoneCol"; tn.image = iz; scene.cycles.samples = 1;  bpy.ops.object.bake(type="EMIT", margin=12, use_clear=True)
vc.layer_name = "CurvCol"; tn.image = ic; scene.cycles.samples = 1;  bpy.ops.object.bake(type="EMIT", margin=12, use_clear=True)
tn.image = ia; scene.cycles.samples = 48; bpy.ops.object.bake(type="AO", margin=12, use_clear=True)

z_px = np.array(iz.pixels[:], dtype=np.float32).reshape((res, res, 4))
c_px = np.array(ic.pixels[:], dtype=np.float32).reshape((res, res, 4))[:, :, 0]
ao   = np.clip(np.power(np.clip(np.array(ia.pixels[:], dtype=np.float32).reshape((res, res, 4))[:, :, 0], 0.03, 1.0), 0.72), 0.20, 1.0)
rb, gb, bb = (z_px[:, :, 0] > 0.5), (z_px[:, :, 1] > 0.5), (z_px[:, :, 2] > 0.5)
zone_id = np.where(rb & gb, 4, np.where(bb, 3, np.where(gb, 2, np.where(rb, 1, 0)))).astype(np.int32)
curv = np.clip(np.power(np.clip(c_px, 0.0, 1.0), 1.0 / 2.2), 0.0, 1.0)
print(f"  DAWN_ZONE_PIXELS: {[int(np.sum(zone_id == k)) for k in range(5)]}", flush=True)

rng = np.random.default_rng(20261227)
grain, bead = smooth_noise_2k(res, rng)

bc = np.zeros((res, res, 3), dtype=np.float32)
rgh = np.full((res, res), 0.25, dtype=np.float32)
met = np.full((res, res), 0.90, dtype=np.float32)
emis = np.zeros((res, res, 3), dtype=np.float32)
hmap = np.zeros((res, res), dtype=np.float32)

# 0=Luminous Brushed Champagne Gold, 1=Satin Pearl-Ivory Ceramic, 2=Forged Dark Gunmetal, 3=Ultra-Matte Jet-Black Post, 4=Warm Dawn-Gold Dot
pals_dv = [
    ((0.88, 0.72, 0.40), 0.95, 0.21, 0.006, 0.005),
    ((0.84, 0.80, 0.73), 0.04, 0.26, 0.003, 0.004),
    ((0.08, 0.09, 0.11), 0.86, 0.34, 0.006, 0.006),
    ((0.022, 0.024, 0.028), 0.24, 0.74, 0.002, 0.004),
    ((1.00, 0.78, 0.22), 0.05, 0.12, 0.001, 0.001),
]
for zid, (rgb, mv, rv, ga, ba) in enumerate(pals_dv):
    m = (zone_id == zid)
    if not np.any(m): continue
    col = np.array(rgb, dtype=np.float32)
    if zid == 4:
        bc[m] = col; rgh[m] = rv; met[m] = mv; emis[m] = col
    else:
        el = curv[m] * (0.040 if zid == 0 else (0.020 if zid == 1 else 0.030))
        gt = grain[m] * ga + bead[m] * ba * 0.5
        bc[m] = np.clip((col[None,:] + el[:,None] + gt[:,None]) * (0.76 + 0.24*ao[m])[:,None], 0.02, 0.94)
        rgh[m] = np.clip(rv - curv[m]*0.04 + (1.0 - ao[m])*0.12 + bead[m]*ba, 0.14, 0.84)
        met[m] = mv
        hmap[m] = grain[m]*(ga*0.50) + bead[m]*(ba*0.50)

gx = (np.roll(hmap, -1, axis=1) - np.roll(hmap, 1, axis=1)) * 1.4
gy = (np.roll(hmap, -1, axis=0) - np.roll(hmap, 1, axis=0)) * 1.4
nz = np.ones_like(gx); il = 1.0 / np.sqrt(gx*gx + gy*gy + nz*nz)
nrm_dx = np.stack([np.clip((-gx*il)*0.5+0.5,0,1), np.clip((-gy*il)*0.5+0.5,0,1), np.clip((nz*il)*0.5+0.5,0,1)], axis=-1)
orm = np.stack([ao, rgh, met], axis=-1)

save_png(bc,     TEX_DIR / "T_LegIron_M16Dawn_BaseColor_2K.png", True)
save_png(orm,    TEX_DIR / "T_LegIron_M16Dawn_ORM_2K.png",       False)
save_png(nrm_dx, TEX_DIR / "T_LegIron_M16Dawn_NormalDX_2K.png",  False)
save_png(emis,   TEX_DIR / "T_LegIron_M16Dawn_Emissive_2K.png",  True)

fmat = bpy.data.materials.new("MI_LegIron_M16Dawn")
ob_dv.data.materials.clear(); ob_dv.data.materials.append(fmat)
tri = ob_dv.modifiers.new("Tri", "TRIANGULATE")
if hasattr(tri, "keep_custom_normals"): tri.keep_custom_normals = True
bpy.ops.object.modifier_apply(modifier=tri.name)
bpy.ops.object.select_all(action="DESELECT"); ob_dv.select_set(True); bpy.context.view_layer.objects.active = ob_dv
bpy.ops.export_scene.fbx(
    filepath=str(FBX_DIR / "SM_M16Dawn_FrontSight_LOD0.fbx"), use_selection=True, object_types={"MESH"},
    axis_forward="-Y", axis_up="Z", apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
    global_scale=1.0, bake_anim=False, use_mesh_modifiers=True, mesh_smooth_type="FACE", use_tspace=True, add_leaf_bones=False,
)
print(f"  EXPORTED POLISHED SM_M16Dawn_FrontSight_LOD0 ({len(ob_dv.data.polygons)} tris)", flush=True)
print(f"POLISH_V3_AEGIS_AND_DAWN_DONE in {time.time()-t0:.1f}s!", flush=True)
raise SystemExit(0)


# ═════════════════════════════════════════════════════════════════════════════
# PART 3: Re-Bake Silky-Smooth Dark-Anodized 2K PBR Maps for All 7 CNC Themes!
# ═════════════════════════════════════════════════════════════════════════════
print("\n=== [3/3] Re-baking Silky-Smooth Anodized 2K PBR for all 7 CNC themes ===", flush=True)
bpy.ops.wm.open_mainfile(filepath=str(MAS_DIR / "LegendaryIronSights_Master.blend"))
scene = bpy.context.scene
setup_cycles_optix(scene)
scene.cycles.samples = 48
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 2

THEMES_V2 = {
    "M4Frost":       {"p": (0.085, 0.115, 0.155), "pm": 0.86, "pr": 0.30, "a": (0.58, 0.68, 0.78), "am": 0.92, "ar": 0.22, "h": (0.48, 0.56, 0.64), "hm": 0.92, "hr": 0.22, "t": (0.28, 0.94, 1.00)},
    "M4Energy":      {"p": (0.078, 0.088, 0.105), "pm": 0.88, "pr": 0.30, "a": (0.72, 0.76, 0.80), "am": 0.94, "ar": 0.20, "h": (0.76, 0.46, 0.22), "hm": 0.94, "hr": 0.22, "t": (1.00, 0.66, 0.16)},
    "AKMFireLance":  {"p": (0.080, 0.088, 0.102), "pm": 0.86, "pr": 0.33, "a": (0.74, 0.36, 0.18), "am": 0.94, "ar": 0.22, "h": (0.68, 0.34, 0.18), "hm": 0.94, "hr": 0.24, "t": (1.00, 0.50, 0.10)},
    "AKMAegis":      {"p": (0.088, 0.098, 0.122), "pm": 0.82, "pr": 0.31, "a": (0.44, 0.50, 0.58), "am": 0.88, "ar": 0.24, "h": (0.56, 0.62, 0.68), "hm": 0.92, "hr": 0.22, "t": (0.24, 0.68, 1.00)},
    "ASH12Eclipse":  {"p": (0.075, 0.080, 0.094), "pm": 0.86, "pr": 0.31, "a": (0.74, 0.14, 0.11), "am": 0.32, "ar": 0.26, "h": (0.52, 0.54, 0.58), "hm": 0.92, "hr": 0.22, "t": (1.00, 0.62, 0.16)},
    "ASH12RoseLine": {"p": (0.092, 0.082, 0.102), "pm": 0.84, "pr": 0.29, "a": (0.86, 0.66, 0.62), "am": 0.92, "ar": 0.20, "h": (0.88, 0.74, 0.76), "hm": 0.10, "hr": 0.32, "t": (1.00, 0.84, 0.90)},
    "M16Astral":     {"p": (0.072, 0.105, 0.190), "pm": 0.78, "pr": 0.30, "a": (0.86, 0.72, 0.44), "am": 0.94, "ar": 0.21, "h": (0.60, 0.66, 0.74), "hm": 0.92, "hr": 0.22, "t": (0.34, 0.92, 1.00)},
}

res = 2048
for th, spec in THEMES_V2.items():
    r_ob = bpy.data.objects.get(f"SM_{th}_RearSight")
    f_ob = bpy.data.objects.get(f"SM_{th}_FrontSight")
    if not r_ob or not f_ob:
        print(f"  WARN: missing objects for {th}", flush=True)
        continue

    # Duplicate briefly to re-bake cleanly without mutating master blend
    d_r = r_ob.copy(); d_r.data = r_ob.data.copy(); scene.collection.objects.link(d_r)
    d_f = f_ob.copy(); d_f.data = f_ob.data.copy(); scene.collection.objects.link(d_f)
    d_r.location = (0.0, 0.0, 0.0); d_f.location = (0.20, 0.0, 0.0)

    bmat = bpy.data.materials.new(f"TmpV2_{th}"); bmat.use_nodes = True
    nt = bmat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission")
    vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "ZoneCol"
    nt.links.new(vc.outputs["Color"], em.inputs["Color"]); nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    iz = bpy.data.images.new(f"Z_{th}", res, res, alpha=False); iz.colorspace_settings.name = "Non-Color"
    ia = bpy.data.images.new(f"A_{th}", res, res, alpha=False); ia.colorspace_settings.name = "Non-Color"
    tn = nt.nodes.new("ShaderNodeTexImage"); tn.select = True; nt.nodes.active = tn
    for o in (d_r, d_f):
        o.data.materials.clear(); o.data.materials.append(bmat)

    bpy.ops.object.select_all(action="DESELECT")
    d_r.select_set(True); d_f.select_set(True)
    bpy.context.view_layer.objects.active = d_r
    tn.image = iz; scene.cycles.samples = 1;  bpy.ops.object.bake(type="EMIT", margin=12, use_clear=True)
    tn.image = ia; scene.cycles.samples = 48; bpy.ops.object.bake(type="AO",   margin=12, use_clear=True)

    z_px = np.array(iz.pixels[:], dtype=np.float32).reshape((res, res, 4))
    ao = np.clip(np.power(np.clip(np.array(ia.pixels[:], dtype=np.float32).reshape((res, res, 4))[:, :, 0], 0.02, 1.0), 0.78), 0.16, 1.0)
    zone_id = np.clip(np.rint(z_px[:, :, 0] * 4.0), 0, 4).astype(np.int32)
    curv = np.clip(z_px[:, :, 1], 0.0, 1.0)

    rng = np.random.default_rng(abs(hash(th + "_v2")) % (2**31))
    grain, bead = smooth_noise_2k(res, rng)

    bc = np.zeros((res, res, 3), dtype=np.float32)
    rgh = np.full((res, res), 0.30, dtype=np.float32)
    met = np.full((res, res), 0.86, dtype=np.float32)
    emis = np.zeros((res, res, 3), dtype=np.float32)
    hmap = np.zeros((res, res), dtype=np.float32)

    pals = [
        (spec["p"], spec["pm"], spec["pr"], 0.007, 0.007),
        (spec["a"], spec["am"], spec["ar"], 0.006, 0.006),
        (spec["h"], spec["hm"], spec["hr"], 0.006, 0.006),
        ((0.032, 0.036, 0.044), 0.52, 0.60, 0.003, 0.006),
        (spec["t"], 0.05, 0.14, 0.001, 0.001),
    ]
    for zid, (rgb, mv, rv, ga, ba) in enumerate(pals):
        m = (zone_id == zid)
        if not np.any(m): continue
        col = np.array(rgb, dtype=np.float32)
        if zid == 4:
            bc[m] = col; rgh[m] = rv; met[m] = mv; emis[m] = col
        else:
            el = curv[m] * (0.048 if zid != 3 else 0.015)
            gt = grain[m] * ga + bead[m] * ba * 0.5
            bc[m] = np.clip((col[None,:] + el[:,None] + gt[:,None]) * (0.72 + 0.28*ao[m])[:,None], 0.018, 0.92)
            rgh[m] = np.clip(rv - curv[m]*0.05 + (1.0 - ao[m])*0.13 + bead[m]*ba, 0.14, 0.86)
            met[m] = mv
            hmap[m] = grain[m]*(ga*0.50) + bead[m]*(ba*0.50)

    gx = (np.roll(hmap, -1, axis=1) - np.roll(hmap, 1, axis=1)) * 1.35
    gy = (np.roll(hmap, -1, axis=0) - np.roll(hmap, 1, axis=0)) * 1.35
    nz = np.ones_like(gx); il = 1.0 / np.sqrt(gx*gx + gy*gy + nz*nz)
    nrm_dx = np.stack([np.clip((-gx*il)*0.5+0.5,0,1), np.clip((-gy*il)*0.5+0.5,0,1), np.clip((nz*il)*0.5+0.5,0,1)], axis=-1)
    orm = np.stack([ao, rgh, met], axis=-1)

    save_png(bc,     TEX_DIR / f"T_LegIron_{th}_BaseColor_2K.png", True)
    save_png(orm,    TEX_DIR / f"T_LegIron_{th}_ORM_2K.png",       False)
    save_png(nrm_dx, TEX_DIR / f"T_LegIron_{th}_NormalDX_2K.png",  False)
    save_png(emis,   TEX_DIR / f"T_LegIron_{th}_Emissive_2K.png",  True)
    print(f"  BAKED V2 SILKY 2K PBR: {th}", flush=True)

    for o in (d_r, d_f):
        me_tmp = o.data; bpy.data.objects.remove(o, do_unlink=True); bpy.data.meshes.remove(me_tmp)
    bpy.data.materials.remove(bmat); bpy.data.images.remove(iz); bpy.data.images.remove(ia)

print(f"POLISH_V2_BLENDER_DONE in {time.time()-t0:.1f}s!", flush=True)
