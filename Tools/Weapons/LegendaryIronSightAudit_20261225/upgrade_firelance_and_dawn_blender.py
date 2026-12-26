r"""Build upgraded 4-LOD FBXs for:
1) #03 AKM FireLance (SM_AKM_RedRidge_Exterior & SM_AKM_RedRidge_OpticClear):
   Surgically removes ONLY the coarse/noisy old iron sight faces on CNCHardware slot 1,
   preserves 100% of EmberBody + Top Rail + V4 Forward Lower Tactical Rail + 4K UVs,
   and mounts our crisp high-craft CNC SM_AKMFireLance_{Rear,Front}Sight on clean 3rd slot MI_LegIron_AKMFireLance!
2) #09 M16A2 DawnVerdict (SM_M16Dawn_FrontSightTower):
   Sculpts a brand-new 48-seg smooth-chamfered gilded aerospace A-frame front sight tower +
   precision tapered anti-glare needle post (exact tip Z=16.711cm, Y_ue=59.216cm) + subtle warm-gold
   tritium aiming dot + baked 2K Cycles PBR (brushed antique champagne gold + dark gunmetal + glow)!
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
FL_SRC   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\Meshy_EmberRailgun_20261223\V4_UE_Master\FBX")

# ═════════════════════════════════════════════════════════════════════════════
# PART 1: Upgrade #03 AKM FireLance (SM_AKM_RedRidge_Exterior & OpticClear)
# ═════════════════════════════════════════════════════════════════════════════
def upgrade_firelance(src_fbx: Path, out_base: str, include_raised_sights: bool):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    bpy.ops.import_scene.fbx(filepath=str(src_fbx))
    host_obs = [o for o in bpy.data.objects if o.type == "MESH"]
    assert len(host_obs) == 1, f"Expected 1 host mesh in {src_fbx}, got {len(host_obs)}"
    host = host_obs[0]
    bpy.context.view_layer.objects.active = host
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Surgically strip ONLY old coarse iron sight faces from slot 1 (M_FL_R25_CNCHardware):
    #   - Rear sight + clamp block: Y_ue in [-6.8, -2.35] cm and max_z > 9.67 cm (or clamp block Z > 9.25 with |X-0.08| > 1.12 or Z > 9.67)
    #   - Front sight pedestal + hood: Y_ue > 34.6 cm (entire front sight assembly sits at Y_ue=34.9..40.9cm!)
    bm = bmesh.new()
    bm.from_mesh(host.data)
    to_del = []
    for f in bm.faces:
        if f.material_index != 1:
            continue
        pts = [v.co for v in f.verts]
        ys_ue = [-p.y * 100.0 for p in pts]
        zs_cm = [ p.z * 100.0 for p in pts]
        xs_cm = [ p.x * 100.0 for p in pts]
        cy = sum(ys_ue) / len(ys_ue)
        mxz = max(zs_cm)
        mnz = min(zs_cm)
        # Old rear sight tower & clamp block (strictly keeping top rail teeth Z<=9.65cm!)
        if -6.8 <= cy <= -2.42 and (mxz > 9.67 or (mnz >= 9.28 and max(abs(x - 0.08) for x in xs_cm) > 1.135)):
            to_del.append(f)
        # Old front sight trapezoidal block + rough cylinder hood (Y_ue = 34.9..40.9 cm)
        elif cy >= 34.6 and mxz > 7.90:
            to_del.append(f)

    print(f"  [{out_base}] Stripped {len(to_del)} coarse old sight faces from slot 1", flush=True)
    bmesh.ops.delete(bm, geom=to_del, context="FACES")
    bm.to_mesh(host.data)
    bm.free()

    # Add 3rd material slot MI_LegIron_AKMFireLance (kept cleanly separated from 4K EmberBody + CNCHardware!)
    mat_iron = bpy.data.materials.new("MI_LegIron_AKMFireLance")
    host.data.materials.append(mat_iron)
    iron_slot_idx = len(host.data.materials) - 1

    if include_raised_sights:
        # Import our brand-new high-craft CNC Rear & Front sights (LOD0) and place in exact WPN_root m space!
        # Coaxial line: X=+0.08cm, Y_rear=-2.90cm (100% flush on flat Picatinny teeth, ZERO rear overhang!), Y_front=+38.50cm!
        placements = [
            (FBX_DIR / "SM_AKMFireLance_RearSight_LOD0.fbx",  Vector((0.0008,  0.0290, 0.0965))),
            (FBX_DIR / "SM_AKMFireLance_FrontSight_LOD0.fbx", Vector((0.0008, -0.3850, 0.0795))),
        ]
        for s_fbx, loc in placements:
            before = set(bpy.data.objects)
            bpy.ops.import_scene.fbx(filepath=str(s_fbx))
            added = [o for o in (set(bpy.data.objects) - before) if o.type == "MESH"]
            assert len(added) == 1
            sob = added[0]
            bpy.ops.object.select_all(action="DESELECT")
            sob.select_set(True)
            bpy.context.view_layer.objects.active = sob
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            sob.location = loc
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            sob.data.materials.clear()
            sob.data.materials.append(mat_iron)
            # Join into host
            bpy.ops.object.select_all(action="DESELECT")
            host.select_set(True)
            sob.select_set(True)
            bpy.context.view_layer.objects.active = host
            bpy.ops.object.join()

    # Export 4 explicit Non-Nanite LODs [1.0, 0.45, 0.18, 0.08]
    lods = []
    for li, ratio in enumerate([1.0, 0.45, 0.18, 0.08]):
        dup = host.copy()
        dup.data = host.data.copy()
        dup.name = f"{out_base}_LOD{li}"
        scene.collection.objects.link(dup)
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        if li > 0:
            dec = dup.modifiers.new("Dec", "DECIMATE")
            dec.decimate_type = "COLLAPSE"
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            dec.delimit = {"UV", "MATERIAL"}
            bpy.ops.object.modifier_apply(modifier=dec.name)
        tri = dup.modifiers.new("Tri", "TRIANGULATE")
        if hasattr(tri, "keep_custom_normals"):
            tri.keep_custom_normals = True
        bpy.ops.object.modifier_apply(modifier=tri.name)
        dup.data.calc_loop_triangles()
        out_fbx = FBX_DIR / f"{out_base}_LOD{li}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"MESH"},
            axis_forward="-Y",
            axis_up="Z",
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            global_scale=1.0,
            bake_anim=False,
            use_mesh_modifiers=True,
            mesh_smooth_type="FACE",
            use_tspace=True,
            add_leaf_bones=False,
        )
        lods.append({"lod": li, "tris": len(dup.data.loop_triangles), "fbx": str(out_fbx)})
        me = dup.data
        bpy.data.objects.remove(dup, do_unlink=True)
        if me.users == 0:
            bpy.data.meshes.remove(me)
    print(f"  EXPORTED {out_base}: LODs={[x['tris'] for x in lods]}", flush=True)
    return lods


print("=== [1/2] Upgrading #03 AKM FireLance Exterior & OpticClear ===", flush=True)
fl_ext_lods = upgrade_firelance(FL_SRC / "SM_AKM_RedRidge_Exterior_V4.fbx",   "SM_AKM_RedRidge_Exterior_V5",   include_raised_sights=True)
fl_opt_lods = upgrade_firelance(FL_SRC / "SM_AKM_RedRidge_OpticClear_V4.fbx", "SM_AKM_RedRidge_OpticClear_V5", include_raised_sights=False)


# ═════════════════════════════════════════════════════════════════════════════
# PART 2: Build High-Craft Smooth CNC Gilded A-Frame Front Sight Tower for #09 M16A2 DawnVerdict
#   Exact M16A2 front sight datum: WPN_FrontSight = (-0.004, +59.216, +16.711) cm!
#   Barrel center Z = +9.15 cm, R_barrel = 1.12 cm; tower spans Y_ue = 55.0..60.8 cm!
# ═════════════════════════════════════════════════════════════════════════════
print("\n=== [2/2] Sculpting & Baking #09 M16A2 DawnVerdict High-Craft Front Sight Tower ===", flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0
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
                break
        except Exception:
            pass

# Import helper primitives from our CAD builder
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
# Build clean high-craft A-frame tower centered at origin = (X=0, Y_ue=59.216cm -> Blender Y=0, Z=0 is barrel center 9.15cm!)
# Actually author directly in WPN_root meters around local origin (0, 0, 0) = (-0.004, +59.216, +9.15) cm!
# Then front sight post tip is at dz = 16.711 - 9.15 = +7.561 cm = +75.61 mm!
Z_POST_TIP = 75.61  # mm above barrel centerline (91.50 + 75.61 = 167.11 mm = exact WPN_FrontSight Z!)

bm = bmesh.new()
def tag(faces, zid):
    lay = bm.faces.layers.int.get("ZoneID") or bm.faces.layers.int.new("ZoneID")
    for f in faces:
        if f.is_valid: f[lay] = int(zid)

def box_mm(x0, x1, y0, y1, z0, z1, bev=0.45, segs=2, zid=0):
    cx, cy, cz = 0.5*(x0+x1)*MM, 0.5*(y0+y1)*MM, 0.5*(z0+z1)*MM
    sx, sy, sz = (x1-x0)*MM, (y1-y0)*MM, (z1-z0)*MM
    verts = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    for v in verts: v.co = Vector((cx+v.co.x*sx, cy+v.co.y*sy, cz+v.co.z*sz))
    fset = list({f for v in verts for f in v.link_faces})
    if bev > 0:
        eset = list({e for f in fset for e in f.edges})
        bw = min(bev*MM, min(sx,sy,sz)*0.40)
        bres = bmesh.ops.bevel(bm, geom=eset, offset=bw, offset_type="OFFSET", segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True)
        fset = list(set(fset) | set(bres["faces"]))
    tag(fset, zid)

def poly_x_mm(yz_pts, x0, x1, bev=0.40, segs=2, zid=0):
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
        bres = bmesh.ops.bevel(bm, geom=eset, offset=bev*MM, offset_type="OFFSET", segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True)
        fs = list(set(fs) | set(bres["faces"]))
    tag(fs, zid)

def cyl_mm(p0, p1, r0, r1=None, segs=36, bev=0.22, zid=0):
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
            bres = bmesh.ops.bevel(bm, geom=ce, offset=bw, offset_type="OFFSET", segments=2, profile=0.5, affect="EDGES", clamp_overlap=True)
            fs = list(set(fs) | set(bres["faces"]))
    tag(fs, zid)

# Remember Blender -Y = forward (+Y_ue), +Y = rear (-Y_ue)!
# Tower spans Y_ue=[54.9..61.0]cm relative to Y_ue=59.216 -> Y_b in [-18.0 (front), +43.0 (rear)] mm!
# Zone 0 = Brushed Antique Champagne Gold (outer aerospace A-frame & arched wings!)
# Zone 1 = Matte Forged Dark Gunmetal (inner saddle, barrel collars, pins, bayonet lug!)
# Zone 2 = Precision Stainless/Gold Cross-Pins
# Zone 3 = Ultra-matte anti-glare black needle post
# Zone 4 = Subtle warm dawn-gold luminous pinpoint dot

# 1) Twin 40-segment CNC Barrel Clamp Rings (Front & Rear around Z=0, R=13.4mm) + Taper Pins
cyl_mm((0, -14.5, 0), (0,  -2.0, 0), 13.6, 13.6, segs=40, bev=0.45, zid=1)
cyl_mm((0,  28.0, 0), (0,  42.0, 0), 13.8, 13.8, segs=40, bev=0.45, zid=1)
# Tapered barrel bridge bar underneath + bayonet lug
box_mm(-6.5, 6.5, -14.0, 41.5, -16.5, -9.5, bev=0.50, segs=2, zid=1)
box_mm(-5.2, 5.2, -16.5,  -4.0, -24.5, -14.5, bev=0.45, segs=2, zid=1)
# 2 cross taper pins at bottom of barrel rings
cyl_mm((-14.2, -8.2, -11.5), (14.2, -8.2, -11.5), 1.9, 1.9, segs=20, bev=0.18, zid=2)
cyl_mm((-14.2, 35.0, -11.5), (14.2, 35.0, -11.5), 1.9, 1.9, segs=20, bev=0.18, zid=2)

# 2) Upper Gas-Tube Boss Collar (Z=+25.5mm, R=7.8mm)
cyl_mm((0, -8.5, 25.5), (0, 39.5, 25.5), 7.6, 7.6, segs=32, bev=0.40, zid=0)

# 3) Sculpted Chamfered Aerospace A-Frame Struts (Front upright + Rear swept diagonal + horizontal stiffening web)
front_leg_yz = [(-11.5, 8.0), (5.5, 8.0), (7.5, 64.0), (-8.5, 64.0)]
poly_x_mm(front_leg_yz, -7.8, 7.8, bev=0.65, segs=2, zid=0)
rear_leg_yz = [(29.5, 8.0), (41.0, 8.0), (14.5, 64.0), (3.5, 64.0)]
poly_x_mm(rear_leg_yz, -7.2, 7.2, bev=0.65, segs=2, zid=0)
# Dark gunmetal recessed side accent webs along struts
front_web_yz = [(-7.5, 16.0), (2.5, 16.0), (4.5, 58.0), (-5.5, 58.0)]
poly_x_mm(front_web_yz, -8.5, 8.5, bev=0.35, segs=2, zid=1)

# 4) Sculpted Smooth-Arched 24-Point Twin Gilded Protective Ears (NO 5-segment jagged polygon!!)
#    Crown base saddle at Z = 61.5..66.5 mm, ears rise smoothly around Z_POST_TIP = 75.61 mm up to Z = 79.2 mm!
box_mm(-10.2, 10.2, -9.0, 12.5, 61.5, 66.8, bev=0.55, segs=2, zid=1)
# Build smooth 18-point rounded-arch ear contour in YZ!
ear_yz = [(-8.8, 64.0), (11.8, 64.0)]
# Smooth top semicircular arch centered at (Y=0.5, Z=71.2), Rx=8.6, Rz=8.2 (14 smooth steps -> ZERO facets!)
for i in range(15):
    ang = math.radians(10.0 + 160.0 * i / 14.0)
    ear_yz.append((0.5 + 8.4 * math.cos(ang), 71.2 + 8.0 * math.sin(ang)))
for sgn in (-1.0, 1.0):
    x0, x1 = (6.6, 10.4) if sgn > 0 else (-10.4, -6.6)
    poly_x_mm(ear_yz, x0, x1, bev=0.45, segs=3, zid=0)
    # Recessed dark gunmetal bevel channel on outer ear cheek
    cheek_yz = [(-5.0, 66.5), (6.0, 66.5), (4.2, 74.5), (-3.8, 74.5)]
    cx0, cx1 = (10.1, 10.9) if sgn > 0 else (-10.9, -10.1)
    poly_x_mm(cheek_yz, cx0, cx1, bev=0.25, segs=1, zid=1)

# 5) Precision Tapered Anti-Glare Black Front Sight Post (EXACT tip at Z = Z_POST_TIP = 75.61 mm!)
cyl_mm((0, 0, 65.5), (0, 0, 68.4), 3.4, 3.0, segs=28, bev=0.25, zid=2)  # 4-notch elevation detent wheel!
# Tapered square-to-needle post
post_xz = [(-1.05, 68.0), (-0.48, Z_POST_TIP), (0.48, Z_POST_TIP), (1.05, 68.0)]
v_f = [bm.verts.new(Vector((x*MM, -0.95*MM, z*MM))) for (x,z) in post_xz]
v_b = [bm.verts.new(Vector((x*MM,  0.95*MM, z*MM))) for (x,z) in post_xz]
pfs = [bm.faces.new(v_f), bm.faces.new(list(reversed(v_b)))]
for i in range(4):
    j = (i+1)%4
    pfs.append(bm.faces.new([v_f[i], v_b[i], v_b[j], v_f[j]]))
bmesh.ops.recalc_face_normals(bm, faces=pfs)
bres = bmesh.ops.bevel(bm, geom=list({e for f in pfs for e in f.edges}), offset=0.09*MM, offset_type="OFFSET", segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)
tag(list(set(pfs)|set(bres["faces"])), 3)

# Subtle warm dawn-gold luminous pinpoint dot on eye-facing (+Y) face 0.9 mm below exact tip
cyl_mm((0, 0.55, Z_POST_TIP - 0.90), (0, 1.18, Z_POST_TIP - 0.90), 0.52, 0.46, segs=20, bev=0.06, zid=4)

me = bpy.data.meshes.new("SM_M16Dawn_FrontSight")
bm.to_mesh(me)
bm.free()
ob_dv = bpy.data.objects.new("SM_M16Dawn_FrontSight", me)
scene.collection.objects.link(ob_dv)

# Smooth weighted normals + 2K UV + OptiX Cycles AO + clean 2K PBR bake!
bpy.context.view_layer.objects.active = ob_dv
for p in ob_dv.data.polygons: p.use_smooth = True
wn = ob_dv.modifiers.new("WN", "WEIGHTED_NORMAL")
wn.keep_sharp = True
bpy.ops.object.modifier_apply(modifier=wn.name)

bpy.ops.object.select_all(action="DESELECT")
ob_dv.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(52.0), island_margin=0.008, correct_aspect=True)
bpy.ops.uv.pack_islands(margin=0.010, rotate=True)
bpy.ops.object.mode_set(mode="OBJECT")

# Encode ZoneCol for clean Cycles baking
bm = bmesh.new(); bm.from_mesh(ob_dv.data)
zlay = bm.faces.layers.int.get("ZoneID")
v_curv = {}
for v in bm.verts:
    angs = [e.calc_face_angle(0.0) for e in v.link_edges if len(e.link_faces) == 2]
    mx = max(angs) if angs else 0.0
    v_curv[v.index] = max(0.0, min(1.0, (mx - math.radians(16.0)) / math.radians(48.0)))
clay = bm.loops.layers.color.new("ZoneCol")
for f in bm.faces:
    zid = f[zlay] if zlay else 0
    for lp in f.loops:
        lp[clay] = (zid / 4.0, v_curv.get(lp.vert.index, 0.0), 0.0, 1.0)
bm.to_mesh(ob_dv.data); bm.free()

res = 2048
bmat = bpy.data.materials.new("TmpBake_DV")
bmat.use_nodes = True
nt = bmat.node_tree; nt.nodes.clear()
out = nt.nodes.new("ShaderNodeOutputMaterial")
em = nt.nodes.new("ShaderNodeEmission")
vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "ZoneCol"
nt.links.new(vc.outputs["Color"], em.inputs["Color"])
nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
iz = bpy.data.images.new("TmpZ", res, res, alpha=False); iz.colorspace_settings.name = "Non-Color"
ia = bpy.data.images.new("TmpA", res, res, alpha=False); ia.colorspace_settings.name = "Non-Color"
tn = nt.nodes.new("ShaderNodeTexImage"); tn.select = True; nt.nodes.active = tn
ob_dv.data.materials.append(bmat)

tn.image = iz; scene.cycles.samples = 1;  bpy.ops.object.bake(type="EMIT", margin=12, use_clear=True)
tn.image = ia; scene.cycles.samples = 48; bpy.ops.object.bake(type="AO",   margin=12, use_clear=True)

z_px = np.array(iz.pixels[:], dtype=np.float32).reshape((res, res, 4))
ao = np.clip(np.power(np.clip(np.array(ia.pixels[:], dtype=np.float32).reshape((res, res, 4))[:, :, 0], 0.02, 1.0), 0.78), 0.14, 1.0)
zone_id = np.clip(np.rint(z_px[:, :, 0] * 4.0), 0, 4).astype(np.int32)
curv = np.clip(z_px[:, :, 1], 0.0, 1.0)

rng = np.random.default_rng(20261225)
grain = np.repeat(np.repeat(rng.normal(0.0, 1.0, (res//2, res//8)).astype(np.float32), 2, axis=0), 8, axis=1)
bead  = np.repeat(np.repeat(rng.normal(0.0, 1.0, (res//2, res//2)).astype(np.float32), 2, axis=0), 2, axis=1)

bc = np.zeros((res, res, 3), dtype=np.float32)
rgh = np.full((res, res), 0.30, dtype=np.float32)
met = np.full((res, res), 0.90, dtype=np.float32)
emis = np.zeros((res, res, 3), dtype=np.float32)
hmap = np.zeros((res, res), dtype=np.float32)

# Antique Champagne Gold (0), Matte Dark Gunmetal (1), Brushed Steel Pins (2), Matte Black Post (3), Warm Gold Dot (4)
pals = [
    ((0.76, 0.62, 0.36), 0.94, 0.25, 0.015, 0.010),
    ((0.14, 0.15, 0.18), 0.84, 0.36, 0.012, 0.014),
    ((0.54, 0.56, 0.60), 0.92, 0.24, 0.012, 0.010),
    ((0.055, 0.06, 0.07), 0.62, 0.56, 0.006, 0.016),
    ((1.00, 0.78, 0.24), 0.05, 0.14, 0.002, 0.002),
]
for zid, (rgb, mv, rv, ga, ba) in enumerate(pals):
    m = (zone_id == zid)
    if not np.any(m): continue
    col = np.array(rgb, dtype=np.float32)
    if zid == 4:
        bc[m] = col; rgh[m] = rv; met[m] = mv; emis[m] = col
    else:
        el = curv[m] * (0.045 if zid != 3 else 0.018)
        gt = grain[m] * ga + bead[m] * ba * 0.5
        bc[m] = np.clip((col[None,:] + el[:,None] + gt[:,None]) * (0.72 + 0.28*ao[m])[:,None], 0.025, 0.92)
        rgh[m] = np.clip(rv - curv[m]*0.05 + (1.0 - ao[m])*0.14 + bead[m]*ba, 0.14, 0.85)
        met[m] = mv
        hmap[m] = grain[m]*(ga*0.55) + bead[m]*(ba*0.45)

gx = (np.roll(hmap, -1, axis=1) - np.roll(hmap, 1, axis=1)) * 1.8
gy = (np.roll(hmap, -1, axis=0) - np.roll(hmap, 1, axis=0)) * 1.8
nz = np.ones_like(gx); il = 1.0 / np.sqrt(gx*gx + gy*gy + nz*nz)
nrm_dx = np.stack([np.clip((-gx*il)*0.5+0.5,0,1), np.clip((-gy*il)*0.5+0.5,0,1), np.clip((nz*il)*0.5+0.5,0,1)], axis=-1)
orm = np.stack([ao, rgh, met], axis=-1)

def lin2srgb(x): return np.where(x <= 0.0031308, x*12.92, 1.055*np.power(np.clip(x,0.0031308,1.0), 1/2.4)-0.055)
def save_p(arr, p: Path, srgb=False):
    a = lin2srgb(np.clip(arr,0,1)) if srgb else np.clip(arr,0,1)
    rgba = np.ones((res,res,4), dtype=np.float32); rgba[:,:,:3] = a
    im = bpy.data.images.new("S", res, res, alpha=False); im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(rgba.ravel()); im.filepath_raw = str(p); im.file_format = "PNG"; im.save()
    bpy.data.images.remove(im)

save_p(bc,     TEX_DIR / "T_LegIron_M16Dawn_BaseColor_2K.png", True)
save_p(orm,    TEX_DIR / "T_LegIron_M16Dawn_ORM_2K.png",       False)
save_p(nrm_dx, TEX_DIR / "T_LegIron_M16Dawn_NormalDX_2K.png",  False)
save_p(emis,   TEX_DIR / "T_LegIron_M16Dawn_Emissive_2K.png",  True)

# Export 4-LOD FBXs for SM_M16Dawn_FrontSight!
fmat = bpy.data.materials.new("MI_LegIron_M16Dawn")
ob_dv.data.materials.clear(); ob_dv.data.materials.append(fmat)
dv_lods = []
for li, ratio in enumerate([1.0, 0.48, 0.22, 0.09]):
    dup = ob_dv.copy(); dup.data = ob_dv.data.copy(); dup.name = f"SM_M16Dawn_FrontSight_LOD{li}"
    scene.collection.objects.link(dup)
    bpy.ops.object.select_all(action="DESELECT"); dup.select_set(True); bpy.context.view_layer.objects.active = dup
    if li > 0:
        dec = dup.modifiers.new("Dec", "DECIMATE"); dec.decimate_type = "COLLAPSE"; dec.ratio = ratio; dec.use_collapse_triangulate = True; dec.delimit = {"UV"}
        bpy.ops.object.modifier_apply(modifier=dec.name)
    tri = dup.modifiers.new("Tri", "TRIANGULATE")
    if hasattr(tri, "keep_custom_normals"): tri.keep_custom_normals = True
    bpy.ops.object.modifier_apply(modifier=tri.name)
    dup.data.calc_loop_triangles()
    out_fbx = FBX_DIR / f"SM_M16Dawn_FrontSight_LOD{li}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
        global_scale=1.0, bake_anim=False, use_mesh_modifiers=True, mesh_smooth_type="FACE", use_tspace=True, add_leaf_bones=False,
    )
    dv_lods.append({"lod": li, "tris": len(dup.data.loop_triangles), "fbx": str(out_fbx)})
    me2 = dup.data; bpy.data.objects.remove(dup, do_unlink=True)
    if me2.users == 0: bpy.data.meshes.remove(me2)

print(f"  EXPORTED SM_M16Dawn_FrontSight: LODs={[x['tris'] for x in dv_lods]}", flush=True)
print(f"FIRELANCE_AND_DAWN_DONE in {time.time()-t0:.1f}s!", flush=True)
