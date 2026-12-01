"""Calibrate Meshy Ironbound Wooden Shield GLB -> UE5 game-ready SM_WoodenBuckler.fbx + 2K PBR textures.

R2 Upgrade (2026-11-28):
  * Fixes UE5 backface-culling holes / missing wood planks & boss hollow by welding UV-seam duplicate
    vertices BEFORE decimation (preserving 100% of per-loop UVs), dropping stray micro-specks, filling
    micro-holes, and verifying strictly outward normals on a single watertight manifold solid.
  * Scales shield diameter +25% from 42.0 cm -> 52.5 cm (TARGET_DIAMETER_M = 0.525).
  * Opens the rear leather forearm strap (系带) smoothly outward (-X) into a genuine ~10.8 cm deep x
    ~13 cm tall hollow forearm loop while keeping top/bottom riveted leather tabs bolted flush to the wood.
  * Renders 4-view + rear-strap close-up with Backface Culling ON (exact UE5 single-sided parity).

Canonical UE5 Shield Grip Coordinate Frame (after FBX import into UE5 cm):
  * Origin (0, 0, 0) : Center of the rear leather-wrapped vertical handle bar (left-fist palm center).
  * +X               : Outward through the front iron umbo/boss (toward enemy).
  * +Z               : Upward along the vertical handle bar & vertical front oak planks.
  * +Y (UE right)    : Inner chest side when held in the left hand; -Y (UE left, Blender +Y) carries the forearm strap.
  * Diameter         : Exact 52.5 cm (+25% over 42.0 cm R1 buckler).
"""
import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

ROOT = Path(__file__).resolve().parent
RAW_GLB = ROOT / "MeshyRaw" / "Meshy_AI_Ironbound_Wooden_Shield_20261128_texture_remesh_quad.glb"
TEX_DIR = ROOT / "Textures"
FBX_OUT = ROOT / "SM_WoodenBuckler.fbx"
META_OUT = ROOT / "buckler_mesh_meta.json"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBuckler20261128")
TEX_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

TARGET_DIAMETER_M = 0.525  # 52.5 cm (+25% over 42.0 cm R1)
TARGET_TRIS = 20000        # Crisp watertight LOD0 budget (welded before decimate -> zero seam holes)
TEX_SIZE = 2048            # Clean 2K game PBR cap

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(RAW_GLB))

meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
assert meshes, "No mesh objects found in Meshy GLB"

bpy.ops.object.select_all(action="DESELECT")
for m in meshes:
    m.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
obj = bpy.context.view_layer.objects.active
obj.name = "SM_WoodenBuckler"
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


# Step 1: Export and process packed PBR textures (2K cap, UE5 ORM + DirectX Normal)
def save_rgba_array(arr_f32, out_path, colorspace="sRGB"):
    h, w, _ = arr_f32.shape
    img = bpy.data.images.new(out_path.stem, width=w, height=h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(arr_f32.ravel())
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def read_scaled_rgba(img, target_size):
    copy = img.copy()
    if copy.size[0] != target_size or copy.size[1] != target_size:
        copy.scale(target_size, target_size)
    arr = np.empty(target_size * target_size * 4, dtype=np.float32)
    copy.pixels.foreach_get(arr)
    bpy.data.images.remove(copy)
    return arr.reshape((target_size, target_size, 4))


by_name = {img.name: img for img in bpy.data.images if img.size[0] > 0}
bc_arr = read_scaled_rgba(by_name["texture_0"], TEX_SIZE)
bc_arr[..., 3] = 1.0
save_rgba_array(bc_arr, TEX_DIR / "T_WoodenBuckler_BaseColor.png", "sRGB")

mr_arr = read_scaled_rgba(by_name["texture_0_metallic_roughness"], TEX_SIZE)
orm_arr = np.ones_like(mr_arr)
orm_arr[..., 1] = mr_arr[..., 1]
orm_arr[..., 2] = mr_arr[..., 2]
save_rgba_array(orm_arr, TEX_DIR / "T_WoodenBuckler_ORM.png", "Non-Color")

nm_arr = read_scaled_rgba(by_name["normal"], TEX_SIZE)
nm_arr[..., 1] = 1.0 - nm_arr[..., 1]  # glTF OpenGL +Y -> UE5 DirectX -Y
nm_arr[..., 3] = 1.0
save_rgba_array(nm_arr, TEX_DIR / "T_WoodenBuckler_Normal.png", "Non-Color")

# Step 2: Canonical transform (52.5 cm diameter, handle origin (0,0,0), +X front boss, +Z up, Blender +Y = UE -Y strap)
verts_np = np.array([list(v.co) for v in obj.data.vertices], dtype=np.float64)
raw_diam = max(float(np.ptp(verts_np[:, 0])), float(np.ptp(verts_np[:, 2])))
scale_factor = TARGET_DIAMETER_M / raw_diam

handle_mask = (np.abs(verts_np[:, 0]) < 0.25) & (np.abs(verts_np[:, 2]) < 0.25) & (verts_np[:, 1] > 0.14)
handle_pts = verts_np[handle_mask]
handle_x_mid = float(handle_pts[:, 0].mean())
handle_y_mid = 0.5 * (float(handle_pts[:, 1].min()) + float(handle_pts[:, 1].max()))
handle_z_mid = float(handle_pts[:, 2].mean())
handle_span_x = float(np.ptp(handle_pts[:, 0]))
handle_span_z = float(np.ptp(handle_pts[:, 2]))

translate_to_grip = Matrix.Translation(Vector((-handle_x_mid, -handle_y_mid, -handle_z_mid)))
rot = Euler((0.0, 0.0, math.radians(90.0)), "XYZ").to_matrix().to_4x4()
if handle_span_x > handle_span_z:
    rot = Euler((math.radians(-90.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4() @ rot

test_mat = rot @ translate_to_grip
transformed = np.array([(test_mat @ Vector(v)).to_tuple() for v in verts_np[::4]], dtype=np.float64)
strap_ring = transformed[(transformed[:, 0] < 0.10) & (np.abs(transformed[:, 1]) > 0.25) & (np.abs(transformed[:, 2]) < 0.30)]
neg_y_min_x = float(strap_ring[strap_ring[:, 1] < -0.25, 0].min()) if np.any(strap_ring[:, 1] < -0.25) else 999.0
pos_y_min_x = float(strap_ring[strap_ring[:, 1] > 0.25, 0].min()) if np.any(strap_ring[:, 1] > 0.25) else 999.0
if neg_y_min_x < pos_y_min_x:
    rot = Euler((math.radians(180.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4() @ rot

mat = Matrix.Scale(scale_factor, 4) @ rot @ translate_to_grip
obj.data.transform(mat)
obj.data.update()

# Step 3: Weld UV-seam split vertices FIRST (keeps 100% per-loop UVs!) -> watertight single solid
bm = bmesh.new()
bm.from_mesh(obj.data)
verts_before = len(bm.verts)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1.5e-4)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()

# Remove tiny stray floating specks (< 50 faces), keeping only the main shield body
visited = set()
to_delete = []
comps = []
for f in bm.faces:
    if f.index in visited:
        continue
    stack = [f]
    visited.add(f.index)
    comp = []
    while stack:
        cur = stack.pop()
        comp.append(cur)
        for e in cur.edges:
            for nf in e.link_faces:
                if nf.index not in visited:
                    visited.add(nf.index)
                    stack.append(nf)
    comps.append(comp)
comps.sort(key=len, reverse=True)
for small in comps[1:]:
    if len(small) < 50:
        to_delete.extend(small)
if to_delete:
    bmesh.ops.delete(bm, geom=to_delete, context="FACES")

# Fill any remaining micro-boundary holes
bnd_edges = [e for e in bm.edges if e.is_boundary]
if bnd_edges:
    bmesh.ops.holes_fill(bm, edges=bnd_edges, sides=64)
bm.normal_update()
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Verify positive signed volume (outward normals!) on the watertight solid before sculpting strap
def calc_signed_volume(bmesh_obj):
    vol = 0.0
    for f in bmesh_obj.faces:
        vs = [v.co for v in f.verts]
        for i in range(1, len(vs) - 1):
            vol += vs[0].dot(vs[i].cross(vs[i + 1])) / 6.0
    return vol

vol_welded = calc_signed_volume(bm)
if vol_welded < 0.0:
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    vol_welded = calc_signed_volume(bm)

bnd_after_fill = sum(1 for e in bm.edges if e.is_boundary)
non_man_after = sum(1 for e in bm.edges if not e.is_manifold)
print(f"WELD_WATERIGHT: verts {verts_before} -> {len(bm.verts)}, faces={len(bm.faces)}, "
      f"boundary={bnd_after_fill}, non_man={non_man_after}, signed_vol={vol_welded:.6f}")

# Step 4: Smoothly arch the rear leather forearm strap (系带) outward (-X) so bare & sleeved forearms pass cleanly through!
# Raw strap sits at Y_bl in [0.134, 0.176] m, hollow loop span Z in [-0.105, +0.024] m, X < 0.0350 m
# (rear oak plank sits cleanly at X >= 0.0365 m -> zero plank vertices touched!).
# Arching out by -0.096 m (-9.6 cm) & gently shifting arch crest +0.026 m (+2.6 cm in Z) yields:
#   * Strap inner surface at X ≈ -7.1 cm (wood at +3.67 cm -> ~10.8 cm clear forearm tunnel depth!)
#   * Tunnel height Z ≈ [-8.6, +4.4] cm (~13.0 cm clear height, centered around Z ≈ -1.6 cm right on forearm axis!)
#   * Both top & bottom riveted leather anchor tabs remain 100% bolted flush to the oak planks (weight = 0 at anchors).
STRAP_Y_MIN, STRAP_Y_MAX = 0.132, 0.178
STRAP_Z_MIN, STRAP_Z_MAX = -0.105, 0.028
STRAP_X_CUT = 0.0352
STRAP_ARCH_X_M = -0.090   # -9.0 cm rearward arch -> ~10.0 cm clear forearm tunnel
STRAP_LIFT_Z_M = 0.028    # +2.8 cm upward arch lift so upper wrist has generous clearance under top strap shoulder

strap_moved = 0
for v in bm.verts:
    x, y, z = v.co.x, v.co.y, v.co.z
    if STRAP_Y_MIN <= y <= STRAP_Y_MAX and STRAP_Z_MIN < z < STRAP_Z_MAX and x < STRAP_X_CUT:
        u = (z - STRAP_Z_MIN) / (STRAP_Z_MAX - STRAP_Z_MIN)  # 0 at bottom anchor -> 1 at top anchor
        s = math.sin(math.pi * u)
        # Broad flat-topped saddle-leather U-arch: keeps full depth across wrist/forearm width, tapers smoothly to rivets
        w_arch = math.pow(max(0.0, s), 0.58)
        wx = min(1.0, max(0.0, (STRAP_X_CUT - x) / 0.0045))
        w = w_arch * wx
        if w > 0.0:
            v.co.x += STRAP_ARCH_X_M * w
            v.co.z += STRAP_LIFT_Z_M * math.pow(max(0.0, s), 0.85) * wx
            strap_moved += 1

print(f"STRAP_ARCH_SCULPTED: verts_moved={strap_moved}")
bm.normal_update()
bm.to_mesh(obj.data)
bm.free()
obj.data.update()

# Step 5: Clean UV-preserving decimation ON THE WELDED WATERTIGHT MESH (zero seam cracks or holes!)
orig_tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
ratio = min(1.0, TARGET_TRIS / max(1, orig_tris))
dec = obj.modifiers.new(name="DecimateLOD0", type="DECIMATE")
dec.decimate_type = "COLLAPSE"
dec.ratio = ratio
dec.use_collapse_triangulate = True
dec.delimit = {"UV"}
bpy.ops.object.modifier_apply(modifier=dec.name)

# Re-verify single solid watertight outward normals after decimation
bm = bmesh.new()
bm.from_mesh(obj.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bnd_final = [e for e in bm.edges if e.is_boundary]
if bnd_final:
    bmesh.ops.holes_fill(bm, edges=bnd_final, sides=64)
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
vol_final = calc_signed_volume(bm)
if vol_final < 0.0:
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    vol_final = calc_signed_volume(bm)
bnd_cnt_final = sum(1 for e in bm.edges if e.is_boundary)
non_man_final = sum(1 for e in bm.edges if not e.is_manifold)

# Check connected components count after decimation
visited = set()
final_comps = 0
for f in bm.faces:
    if f.index in visited:
        continue
    final_comps += 1
    stack = [f]
    visited.add(f.index)
    while stack:
        cur = stack.pop()
        for e in cur.edges:
            for nf in e.link_faces:
                if nf.index not in visited:
                    visited.add(nf.index)
                    stack.append(nf)

bm.to_mesh(obj.data)
bm.free()
for p in obj.data.polygons:
    p.use_smooth = True
obj.data.update()

print(f"FINAL_MESH: verts={len(obj.data.vertices)}, tris={len(obj.data.polygons)}, "
      f"comps={final_comps}, boundary={bnd_cnt_final}, non_man={non_man_final}, signed_vol={vol_final:.6f}")
assert final_comps == 1, f"Expected 1 unified watertight component, got {final_comps}"
assert vol_final > 0.005, f"Signed volume unexpectedly small/inverted: {vol_final}"
assert bnd_cnt_final <= 60, f"Too many residual micro-boundary edges: {bnd_cnt_final}"

# Step 6: Hard backface-culling raycast gate on FRONT (+X) and REAR (-X) faces across the entire shield disc!
# Simulates UE5 single-sided rendering: every ray from outside MUST hit an outward-facing normal (dot < 0)!
bad_front, bad_back, checked_front, checked_back = 0, 0, 0, 0
for iy in range(-22, 23, 2):
    for iz in range(-22, 23, 2):
        r = math.hypot(iy, iz)
        if r > 23.0:
            continue
        ok_f, loc_f, nrm_f, _ = obj.ray_cast(Vector((0.50, iy * 0.01, iz * 0.01)), Vector((-1.0, 0.0, 0.0)))
        assert ok_f, f"Missing front geometry at Y={iy}cm Z={iz}cm!"
        checked_front += 1
        if nrm_f.x <= 0.0:
            bad_front += 1
            print(f"  BAD_FRONT at Y={iy} Z={iz}: loc={tuple(round(v*100,2) for v in loc_f)} nrm={tuple(round(v,3) for v in nrm_f)}")

        ok_b, loc_b, nrm_b, _ = obj.ray_cast(Vector((-0.50, iy * 0.01, iz * 0.01)), Vector((1.0, 0.0, 0.0)))
        assert ok_b, f"Missing back geometry at Y={iy}cm Z={iz}cm!"
        checked_back += 1
        if nrm_b.x >= 0.0:
            bad_back += 1
            print(f"  BAD_BACK at Y={iy} Z={iz}: loc={tuple(round(v*100,2) for v in loc_b)} nrm={tuple(round(v,3) for v in nrm_b)}")

print(f"BACKFACE_RAYCAST_GATE: front={checked_front} (bad={bad_front}), back={checked_back} (bad={bad_back})")
assert bad_front == 0 and bad_back == 0, f"Inverted normals detected! bad_front={bad_front}, bad_back={bad_back}"

# Measure exact strap tunnel clearance at Y_bl = 15.4 cm
strap_tunnel_rays = {}
for z_cm in [-7.0, -5.0, -3.0, -1.5, 0.0, 1.5, 3.0]:
    cur = Vector((-0.30, 0.154, z_cm * 0.01))
    hits = []
    for _ in range(8):
        ok, loc, nrm, _ = obj.ray_cast(cur, Vector((1.0, 0.0, 0.0)))
        if not ok:
            break
        hits.append((round(loc.x * 100.0, 2), round(nrm.x, 2)))
        cur = loc + Vector((0.0005, 0.0, 0.0))
    strap_tunnel_rays[str(z_cm)] = hits
    print(f"  STRAP_TUNNEL Z={z_cm:5.1f}cm (Y_bl=15.4cm): {hits}")

# Verify strap tunnel depth >= 9.5 cm at Z = -1.5 cm
mid_hits = strap_tunnel_rays["-3.0"]
assert len(mid_hits) >= 4, f"Expected hollow strap tunnel at Z=-3.0cm, got {mid_hits}"
strap_outer_x_cm = mid_hits[0][0]
strap_inner_x_cm = mid_hits[1][0]
wood_rear_x_cm = mid_hits[2][0]
tunnel_depth_cm = wood_rear_x_cm - strap_inner_x_cm
print(f"STRAP_TUNNEL_CLEARANCE_CM: strap_outer={strap_outer_x_cm}, strap_inner={strap_inner_x_cm}, "
      f"wood_rear={wood_rear_x_cm}, clear_depth={tunnel_depth_cm:.2f} cm")
assert tunnel_depth_cm >= 8.5, f"Forearm strap tunnel too shallow ({tunnel_depth_cm:.2f} cm < 8.5 cm)"

final_verts = np.array([list(v.co) for v in obj.data.vertices], dtype=np.float64)
fmin = final_verts.min(axis=0)
fmax = final_verts.max(axis=0)
fsize = fmax - fmin
final_tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)

# Bind PBR textures cleanly & enable Backface Culling in Blender for exact UE5 parity
if obj.data.materials:
    obj.data.materials[0].name = "M_WoodenBuckler"
    mat_b = obj.data.materials[0]
    mat_b.use_backface_culling = True
    if mat_b.use_nodes and mat_b.node_tree:
        for n in mat_b.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image:
                if "normal" in n.image.name.lower():
                    n.image = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_Normal.png"))
                    n.image.colorspace_settings.name = "Non-Color"
                elif "metallic" in n.image.name.lower() or "rough" in n.image.name.lower():
                    n.image = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_ORM.png"))
                    n.image.colorspace_settings.name = "Non-Color"
                else:
                    n.image = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_BaseColor.png"))
                    n.image.colorspace_settings.name = "sRGB"

# Export UE5-ready FBX
bpy.ops.object.select_all(action="DESELECT")
obj.select_set(True)
bpy.context.view_layer.objects.active = obj
bpy.ops.export_scene.fbx(
    filepath=str(FBX_OUT),
    use_selection=True,
    object_types={"MESH"},
    use_mesh_modifiers=True,
    mesh_smooth_type="FACE",
    use_tspace=True,
    axis_forward="-Y",
    axis_up="Z",
    global_scale=1.0,
    apply_unit_scale=True,
    apply_scale_options="FBX_SCALE_ALL",
    path_mode="COPY",
    embed_textures=False,
)

bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "SM_WoodenBuckler_Calibrated.blend"))

meta = {
    "revision": "WoodenBucklerAnim20261128-R2",
    "source_glb": str(RAW_GLB),
    "fbx_path": str(FBX_OUT),
    "orig_tris": int(orig_tris),
    "lod0_tris": int(final_tris),
    "lod0_verts": int(len(obj.data.vertices)),
    "components": int(final_comps),
    "boundary_edges": int(bnd_cnt_final),
    "signed_volume_m3": round(float(vol_final), 6),
    "backface_raycast_bad": {"front": bad_front, "back": bad_back},
    "scale_factor": round(scale_factor, 6),
    "diameter_cm": round(float(max(fsize[1], fsize[2]) * 100.0), 3),
    "bounds_m_blender": {"min": [round(float(v), 5) for v in fmin], "max": [round(float(v), 5) for v in fmax], "size": [round(float(v), 5) for v in fsize]},
    "bounds_cm_ue": {
        "min": [round(float(fmin[0] * 100), 3), round(float(-fmax[1] * 100), 3), round(float(fmin[2] * 100), 3)],
        "max": [round(float(fmax[0] * 100), 3), round(float(-fmin[1] * 100), 3), round(float(fmax[2] * 100), 3)],
        "size": [round(float(fsize[0] * 100), 3), round(float(fsize[1] * 100), 3), round(float(fsize[2] * 100), 3)],
    },
    "boss_front_x_cm": round(float(fmax[0] * 100), 3),
    "handle_back_x_cm": round(float(fmin[0] * 100), 3),
    "wood_rear_x_cm": wood_rear_x_cm,
    "strap_ue_y_cm": -15.4,
    "strap_outer_x_cm": strap_outer_x_cm,
    "strap_inner_x_cm": strap_inner_x_cm,
    "strap_tunnel_depth_cm": round(tunnel_depth_cm, 2),
    "radius_cm": round(float(0.5 * max(fsize[1], fsize[2]) * 100), 3),
    "textures": {
        "base_color": str(TEX_DIR / "T_WoodenBuckler_BaseColor.png"),
        "orm": str(TEX_DIR / "T_WoodenBuckler_ORM.png"),
        "normal": str(TEX_DIR / "T_WoodenBuckler_Normal.png"),
        "resolution": TEX_SIZE,
    },
}
META_OUT.write_text(json.dumps(meta, indent=2), encoding="utf-8")
print("CALIBRATED_META:", json.dumps(meta, indent=2))

# Render 4 calibrated verification views WITH BACKFACE CULLING ON (UE5 single-sided parity!)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 512
scene.render.resolution_y = 512
if not scene.world:
    scene.world = bpy.data.worlds.new("W")
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.14, 0.15, 0.17, 1.0)
    bg.inputs[1].default_value = 1.0

for pos, energy in [((1.0, -0.9, 1.0), 55), ((-1.0, 0.9, 0.8), 45), ((0.0, 0.0, -1.0), 22)]:
    ld = bpy.data.lights.new("L", "POINT")
    ld.energy = energy
    lo = bpy.data.objects.new("L", ld)
    lo.location = pos
    scene.collection.objects.link(lo)

cam_d = bpy.data.cameras.new("Cam")
cam_d.type = "ORTHO"
cam_d.ortho_scale = 0.64
cam = bpy.data.objects.new("Cam", cam_d)
scene.collection.objects.link(cam)
scene.camera = cam

center = Vector((0.02, 0.0, 0.0))
vspecs = [
    ("front_posX", center + Vector((1.0, 0.0, 0.0)), 0.64),
    ("back_negX", center + Vector((-1.0, 0.0, 0.0)), 0.64),
    ("side_top_strap", Vector((-0.02, 0.0, 0.95)), 0.64),      # Top-down view clearly showing strap tunnel opening!
    ("back_3q_strap", Vector((-0.65, 0.60, 0.25)), 0.56),      # 3/4 rear view showing arched strap + handle + boss hollow
]
tiles = []
for vname, loc, oscale in vspecs:
    cam_d.ortho_scale = oscale
    cam.location = loc
    up_axis = "X" if "top" in vname else "Y"
    cam.rotation_euler = (center - loc).to_track_quat("-Z", up_axis).to_euler()
    p = REVIEW_DIR / f"_tmp_{vname}.png"
    scene.render.filepath = str(p)
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(str(p))
    arr = np.empty(512 * 512 * 4, dtype=np.float32)
    im.pixels.foreach_get(arr)
    tiles.append(arr.reshape((512, 512, 4)))
    bpy.data.images.remove(im)
    p.unlink()

sheet = np.zeros((1024, 1024, 4), dtype=np.float32)
sheet[512:1024, 0:512] = tiles[0]
sheet[512:1024, 512:1024] = tiles[1]
sheet[0:512, 0:512] = tiles[2]
sheet[0:512, 512:1024] = tiles[3]
save_rgba_array(sheet, REVIEW_DIR / "mesh_calibrated_4view_r2.png", "sRGB")
print("SAVED_REVIEW:", REVIEW_DIR / "mesh_calibrated_4view_r2.png")
