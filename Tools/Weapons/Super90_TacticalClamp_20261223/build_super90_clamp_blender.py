"""Build Super90 3 o'clock CNC Figure-8 Dual-Tube Tactical Clamp + upright side-rail mounted
FL-01 / RL-01 / BL-01 (3-LOD FBXs + editable .blend + manifest on F:).

Exact coordinate contract (verified against Flashlight_20261220/Game_R3/export_direct_fbx.py & fl_fitted.py):
  Export flags: axis_forward='-Y', axis_up='Z' (Blender 1 BU = 1 m -> UE 100 cm):
    X_ue_cm = +X_bl_m * 100   (+X_ue = barrel forward = -Y_bind)
    Y_ue_cm = -Y_bl_m * 100   (+Y_ue = shooter RIGHT / 3 o'clock = +X_bind)
    Z_ue_cm = +Z_bl_m * 100   (+Z_ue = gun UP = +Z_bind)
  Therefore in Blender right-handed space:
    - 3 o'clock right-side rail sits at Y_bl = -RAIL_CROWN_Y (-0.0225 m -> Y_ue = +2.25 cm RIGHT).
    - Proper rigid rotation R_bl (det = +1.0, ZERO mirroring!) maps device Master (-X fwd, -Z clamp, -Y port):
        X_bl = -X_m  (-X_m forward -> +X_bl / +X_ue barrel forward)
        Y_bl = -Z_m  (-Z_m clamp jaw -> +Y_bl / -Y_ue gripping LEFT onto 3 o'clock rail; +Z_m top faces RIGHT)
        Z_bl = -Y_m  (-Y_m port nameplate -> +Z_bl / +Z_ue UP, upright in 1P & top-3/4 views)
"""
import bpy, bmesh, math, json
from math import pi, sin, cos
from pathlib import Path
from mathutils import Matrix, Vector
import numpy as np

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Super90_TacticalClamp_20261223")
FBX_DIR = SRC_ROOT / "FBX"
FBX_DIR.mkdir(parents=True, exist_ok=True)
WORK_DIR = Path(r"D:\FPS3D\FPSGAME\Work\Super90_TacticalClamp_20261223")
WORK_DIR.mkdir(parents=True, exist_ok=True)

# Exact measured SK_Super90_MW19_Manny barrel & magazine tube geometry in Super90TacticalMount local meters:
BARREL_Z     = 0.09574   # +9.574 cm above mount origin (Z_bind = -74.426)
BARREL_R     = 0.01100   # Ø 22.0 mm
TUBE_Z       = 0.06724   # +6.724 cm above mount origin (Z_bind = -77.276)
TUBE_R       = 0.01328   # Ø 26.56 mm

# Clamp centered at X_s = +3.50 cm (Y_bind = -35.50 cm):
#   4.9 cm ahead of factory sling loop (-28.38 cm), 5.8 cm behind front sight base (-43.5 cm),
#   13.8 cm ahead of HRX-8M (-21.7 cm), zero clip with ExtTube (-47.42 cm) or any choke/suppressor!
CLAMP_XC     = 0.03500
CLAMP_LEN    = 0.04400   # 44 mm CNC clamp body (X in [+1.30, +5.70] cm)
RAIL_ZC      = 0.08150   # +8.15 cm (exact midpoint between barrel & tube)
RAIL_CROWN_Y = 0.02250   # UE +2.25 cm RIGHT (3 o'clock) -> Blender Y_bl = -0.02250 m
RAIL_LEN     = 0.06000   # 60 mm 5-slot MIL-STD-1913 side rail (X in [+0.50, +6.50] cm)

DEVICES = {
    "FL01": {
        "blend": r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Flashlight_20261220\Model_R2\FL01_Master.blend",
        "lods": ["SM_FL01_LOD0", "SM_FL01_LOD1", "SM_FL01_LOD2"],
        "ue_asset": "SM_FL01_SUPER90_1",
        "ue_pkg": "/Game/Weapons/TacticalDevices20260913/FL01_R3/Meshes/SM_FL01_SUPER90_1",
        "x_shift": 0.000,
    },
    "RL01": {
        "blend": r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RedLaser_20261219\Model_R2\RL01_Master.blend",
        "lods": ["SM_RL01_M4_1_LOD0", "SM_RL01_M4_1_LOD1", "SM_RL01_M4_1_LOD2"],
        "ue_asset": "SM_RL01_SUPER90_1",
        "ue_pkg": "/Game/Weapons/TacticalDevices20260913/RL01_R4/Meshes/SM_RL01_SUPER90_1",
        "x_shift": 0.000,
    },
    "BL01": {
        "blend": r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BlessedLaser_20261219\Model_R2\BL01_Master.blend",
        "lods": ["SM_BL01_LOD0", "SM_BL01_LOD1", "SM_BL01_LOD2"],
        "ue_asset": "SM_BL01_SUPER90_1",
        "ue_pkg": "/Game/Weapons/TacticalDevices20260913/BL01_R3/Meshes/SM_BL01_SUPER90_1",
        "x_shift": 0.000,
    },
}

def make_mat(name, col, met, rough):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*col, 1.0)
        bsdf.inputs["Metallic"].default_value = met
        bsdf.inputs["Roughness"].default_value = rough
    return m

def _merge_tmp(bm, b_tmp):
    bmesh.ops.recalc_face_normals(b_tmp, faces=b_tmp.faces)
    me_tmp = bpy.data.meshes.new("_tmp")
    b_tmp.to_mesh(me_tmp)
    b_tmp.free()
    bm.from_mesh(me_tmp)
    bpy.data.meshes.remove(me_tmp)

def add_ring(bm, xc, length, cy, cz, r_in, r_out, segs, bevel=0.0011, mat_idx=0):
    b_tmp = bmesh.new()
    x0, x1 = xc - length * 0.5, xc + length * 0.5
    v_in0, v_out0, v_in1, v_out1 = [], [], [], []
    for i in range(segs):
        a = 2.0 * pi * i / segs
        ca, sa = cos(a), sin(a)
        v_in0.append(b_tmp.verts.new((x0, cy + r_in * ca, cz + r_in * sa)))
        v_out0.append(b_tmp.verts.new((x0, cy + r_out * ca, cz + r_out * sa)))
        v_in1.append(b_tmp.verts.new((x1, cy + r_in * ca, cz + r_in * sa)))
        v_out1.append(b_tmp.verts.new((x1, cy + r_out * ca, cz + r_out * sa)))
    for i in range(segs):
        j = (i + 1) % segs
        f1 = b_tmp.faces.new((v_out0[i], v_out1[i], v_out1[j], v_out0[j]))
        f2 = b_tmp.faces.new((v_in0[j], v_in1[j], v_in1[i], v_in0[i]))
        f3 = b_tmp.faces.new((v_in0[i], v_out0[i], v_out0[j], v_in0[j]))
        f4 = b_tmp.faces.new((v_in1[j], v_out1[j], v_out1[i], v_in1[i]))
        for f in (f1, f2, f3, f4):
            f.material_index = mat_idx
    bmesh.ops.recalc_face_normals(b_tmp, faces=b_tmp.faces)
    if bevel > 0.0 and segs >= 24:
        rim_edges = [
            e for e in b_tmp.edges
            if (all(abs(v.co.x - x0) < 1e-5 for v in e.verts) or all(abs(v.co.x - x1) < 1e-5 for v in e.verts))
            and all(math.hypot(v.co.y - cy, v.co.z - cz) > 0.5 * (r_in + r_out) for v in e.verts)
        ]
        bmesh.ops.bevel(b_tmp, geom=rim_edges, offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)
    _merge_tmp(bm, b_tmp)

def add_box(bm, x0, x1, y0, y1, z0, z1, bevel=0.0009, segs=2, mat_idx=0):
    b_tmp = bmesh.new()
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    sx, sy, sz = abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)
    bmesh.ops.create_cube(
        b_tmp, size=1.0,
        matrix=Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
    )
    for f in b_tmp.faces:
        f.material_index = mat_idx
    if bevel > 0.0 and segs > 0:
        bmesh.ops.bevel(b_tmp, geom=list(b_tmp.edges), offset=bevel, segments=segs, affect='EDGES', clamp_overlap=True)
    _merge_tmp(bm, b_tmp)

def add_bolt_y(bm, x, y0, y1, z, r_head, segs=16, mat_idx=1):
    b_tmp = bmesh.new()
    mat = Matrix.Translation((x, 0.5 * (y0 + y1), z)) @ Matrix.Rotation(pi * 0.5, 4, 'X')
    bmesh.ops.create_cone(
        b_tmp, cap_ends=True, cap_tris=False, segments=segs,
        radius1=r_head, radius2=r_head, depth=abs(y1 - y0), matrix=mat
    )
    for f in b_tmp.faces:
        f.material_index = mat_idx
    _merge_tmp(bm, b_tmp)

def add_picatinny_side_rail_bl(bm, xc, length, y_base_bl, y_crown_bl, zc, detail_lod=0, mat_idx=0):
    """MIL-STD-1913 3 o'clock rail in Blender coordinates:
    y_base_bl > y_crown_bl (rail projects toward -Y_bl, which is UE +Y_s = shooter's RIGHT!)."""
    b_tmp = bmesh.new()
    x0, x1 = xc - length * 0.5, xc + length * 0.5
    # Crown faces -Y_bl; stem attaches at y_base_bl (closer to 0).
    y_stem  = y_base_bl
    y_shld  = y_crown_bl + 0.0048
    y_floor = y_crown_bl + 0.0030
    y_wide  = y_crown_bl + 0.0024
    y_top   = y_crown_bl

    prof_full = [
        (y_stem, zc - 0.0076),
        (y_shld, zc - 0.0076),
        (y_wide, zc - 0.0106),
        (y_top,  zc - 0.0078),
        (y_top,  zc + 0.0078),
        (y_wide, zc + 0.0106),
        (y_shld, zc + 0.0076),
        (y_stem, zc + 0.0076),
    ]
    prof_low = [
        (y_stem,  zc - 0.0076),
        (y_shld,  zc - 0.0076),
        (y_floor, zc - 0.0094),
        (y_floor, zc + 0.0094),
        (y_shld,  zc + 0.0076),
        (y_stem,  zc + 0.0076),
    ]
    prof_tooth = [
        (y_floor + 0.0002, zc - 0.0094),
        (y_wide,           zc - 0.0106),
        (y_top,            zc - 0.0078),
        (y_top,            zc + 0.0078),
        (y_wide,           zc + 0.0106),
        (y_floor + 0.0002, zc + 0.0094),
    ]

    def extrude_prof(pr, xa, xb):
        v0 = [b_tmp.verts.new((xa, y, z)) for (y, z) in pr]
        v1 = [b_tmp.verts.new((xb, y, z)) for (y, z) in pr]
        n = len(pr)
        for i in range(n):
            j = (i + 1) % n
            f = b_tmp.faces.new((v0[i], v1[i], v1[j], v0[j]))
            f.material_index = mat_idx
        f0 = b_tmp.faces.new(list(reversed(v0))); f0.material_index = mat_idx
        f1 = b_tmp.faces.new(v1); f1.material_index = mat_idx

    if detail_lod >= 2:
        extrude_prof(prof_full, x0, x1)
    else:
        extrude_prof(prof_low, x0, x1)
        for k in range(6):
            tx = xc + (-0.025 + k * 0.010)
            extrude_prof(prof_tooth, tx - 0.0024, tx + 0.0024)

    _merge_tmp(bm, b_tmp)

def build_clamp_object(lod_idx, mat_anod, mat_steel):
    """Build CNC Figure-8 Dual-Tube Barrel+Mag Clamp + 3 o'clock (-Y_bl -> +Y_ue) 5-slot Picatinny rail."""
    segs = [48, 24, 14][lod_idx]
    bev_segs = [2, 1, 0][lod_idx]
    bm = bmesh.new()

    # 1. Barrel upper ring (0.2 mm snug grip inside Ø22.0 mm, outer R=14.6 mm)
    add_ring(bm, CLAMP_XC, CLAMP_LEN, 0.0, BARREL_Z, BARREL_R - 0.0002, BARREL_R + 0.0036, segs,
             bevel=0.0011 if bev_segs else 0.0, mat_idx=0)
    # 2. Magazine tube lower ring (0.2 mm snug grip inside Ø26.56 mm, outer R=16.9 mm)
    add_ring(bm, CLAMP_XC, CLAMP_LEN, 0.0, TUBE_Z, TUBE_R - 0.0002, TUBE_R + 0.0036, segs,
             bevel=0.0011 if bev_segs else 0.0, mat_idx=0)
    # 3. Solid CNC Figure-8 waist web bridging barrel & tube
    add_box(bm, CLAMP_XC - CLAMP_LEN * 0.48, CLAMP_XC + CLAMP_LEN * 0.48,
            -0.0162, 0.0142, TUBE_Z + 0.006, BARREL_Z - 0.004, bevel=0.0009, segs=bev_segs, mat_idx=0)
    # 4. Shooter's LEFT (9 o'clock = +Y_bl) split-clamp pinch block
    add_box(bm, CLAMP_XC - CLAMP_LEN * 0.43, CLAMP_XC + CLAMP_LEN * 0.43,
            0.0124, 0.0196, RAIL_ZC - 0.0056, RAIL_ZC + 0.0056, bevel=0.0011, segs=bev_segs, mat_idx=0)
    # 5. Shooter's RIGHT (3 o'clock = -Y_bl) tapered gusset + 5-slot MIL-STD-1913 side rail
    add_box(bm, CLAMP_XC - CLAMP_LEN * 0.46, CLAMP_XC + CLAMP_LEN * 0.46,
            -(RAIL_CROWN_Y - 0.0072), -0.0110, RAIL_ZC - 0.0076, RAIL_ZC + 0.0076,
            bevel=0.0010, segs=bev_segs, mat_idx=0)
    add_picatinny_side_rail_bl(bm, CLAMP_XC, RAIL_LEN, -(RAIL_CROWN_Y - 0.0078), -RAIL_CROWN_Y,
                               RAIL_ZC, detail_lod=lod_idx, mat_idx=0)
    # 6. Satin stainless Torx clamping bolts (on left pinch block + waist)
    if lod_idx <= 1:
        bsegs = 18 if lod_idx == 0 else 10
        for bx in (CLAMP_XC - 0.0115, CLAMP_XC + 0.0115):
            add_bolt_y(bm, bx, 0.0185, 0.0205, RAIL_ZC, 0.0029, segs=bsegs, mat_idx=1)
            add_bolt_y(bm, bx, -0.0156, 0.0156, 0.5 * (BARREL_Z + TUBE_Z), 0.0019, segs=bsegs, mat_idx=1)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda k: abs(n[k]))
        for loop in f.loops:
            co = loop.vert.co
            if ax == 0:
                u, v = co.y * 12.0, co.z * 12.0
            elif ax == 1:
                u, v = co.x * 12.0, co.z * 12.0
            else:
                u, v = co.x * 12.0, co.y * 12.0
            loop[uv_layer].uv = (u, v)

    me = bpy.data.meshes.new(f"ClampRaw_LOD{lod_idx}")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_anod)
    me.materials.append(mat_steel)
    for p in me.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new(f"Clamp_LOD{lod_idx}", me)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new("EdgeSplit", 'EDGE_SPLIT')
    mod.split_angle = math.radians(38.0)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj

def measure_master_rail_seat_z(dev_obj):
    """Measure the exact Picatinny rail-crown bearing Z in Master frame (-Z clamp jaw inner flat)."""
    pts = np.array([dev_obj.matrix_world @ v.co for v in dev_obj.data.vertices], dtype='d')
    # Clamp throat center (|X| < 18 mm, |Y| < 5.5 mm, Z < -14 mm)
    mask = (np.abs(pts[:, 0]) < 0.018) & (np.abs(pts[:, 1]) < 0.0055) & (pts[:, 2] < -0.014)
    if mask.any():
        # Lowest surface in the throat center is the inner rail-crown seat!
        z_seat = float(np.percentile(pts[mask, 2], 15))
    else:
        z_seat = float(pts[:, 2].min()) + 0.0035
    return z_seat, float(pts[:, 2].min())

def build_device_matrix_bl(rail_z_master, x_shift):
    """Proper rotation (det = +1.0) in Blender meters:
      X_bl = -X_m + tx  (forward -> +X_bl / +X_ue)
      Y_bl = -Z_m + ty  (clamp -Z_m -> +Y_bl gripping rail at Y_bl = -RAIL_CROWN_Y)
      Z_bl = -Y_m + tz  (port -Y_m -> +Z_bl / +Z_ue UP)
    Seat point (0, 0, rail_z_master) maps to (tx, -rail_z_master + ty, tz) == (CLAMP_XC+x_shift, -RAIL_CROWN_Y, RAIL_ZC).
    """
    R = Matrix((
        (-1.0,  0.0,  0.0, 0.0),
        ( 0.0,  0.0, -1.0, 0.0),
        ( 0.0, -1.0,  0.0, 0.0),
        ( 0.0,  0.0,  0.0, 1.0),
    ))
    assert abs(R.determinant() - 1.0) < 1e-6, f"Non-proper rotation det={R.determinant()}"
    tx = CLAMP_XC + x_shift
    ty = -RAIL_CROWN_Y + rail_z_master  # -rail_z_master + ty = -RAIL_CROWN_Y!
    tz = RAIL_ZC
    return Matrix.Translation((tx, ty, tz)) @ R

def join_and_export(dev_obj, clamp_obj, out_name, fpath, sockets_bl=None):
    # Apply world transforms to mesh data cleanly before joining
    for o in (dev_obj, clamp_obj):
        bpy.ops.object.select_all(action='DESELECT')
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Ensure both have UVMap named identically so UV0 stays intact on join!
    dev_uv_name = dev_obj.data.uv_layers[0].name if dev_obj.data.uv_layers else "UVMap"
    if clamp_obj.data.uv_layers:
        clamp_obj.data.uv_layers[0].name = dev_uv_name

    # Join clamp INTO dev_obj so dev_obj's exact material slot order [0..k-1] comes first!
    bpy.ops.object.select_all(action='DESELECT')
    dev_obj.select_set(True)
    clamp_obj.select_set(True)
    bpy.context.view_layer.objects.active = dev_obj
    bpy.ops.object.join()
    dev_obj.name = out_name
    dev_obj.data.name = out_name

    # Triangulate safely for clean UE MikkTSpace tangents
    bm = bmesh.new()
    bm.from_mesh(dev_obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(dev_obj.data)
    bm.free()
    dev_obj.data.update()

    # Export selected mesh (+ LOD0 sockets)
    bpy.ops.object.select_all(action='DESELECT')
    dev_obj.select_set(True)
    bpy.context.view_layer.objects.active = dev_obj
    marks = []
    if sockets_bl:
        for sname, loc in sockets_bl.items():
            em = bpy.data.objects.new("SOCKET_" + sname, None)
            bpy.context.scene.collection.objects.link(em)
            em.parent = dev_obj
            em.location = Vector(loc)
            em.empty_display_type = 'PLAIN_AXES'
            em.empty_display_size = 0.005
            em.select_set(True)
            marks.append(em)

    res = bpy.ops.export_scene.fbx(
        filepath=str(fpath),
        use_selection=True,
        object_types={'MESH', 'EMPTY'},
        axis_forward='-Y',
        axis_up='Z',
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type='FACE',
        use_tspace=True,
        path_mode='RELATIVE',
        embed_textures=False,
    )
    if 'FINISHED' not in res:
        raise RuntimeError(f"FBX export failed: {fpath}")

    tris = len(dev_obj.data.polygons)
    pts_bl = np.array([v.co for v in dev_obj.data.vertices], dtype='d')
    pts_ue_cm = np.stack([pts_bl[:, 0], -pts_bl[:, 1], pts_bl[:, 2]], axis=-1) * 100.0
    mn_ue = np.round(pts_ue_cm.min(0), 3).tolist()
    mx_ue = np.round(pts_ue_cm.max(0), 3).tolist()
    mats = [m.name for m in dev_obj.data.materials]
    return tris, mn_ue, mx_ue, mats, marks

def main():
    # Master editable .blend holds LOD0 of all 3 assemblies in separate collections
    master_scene_exports = {}
    manifest = {"clamp_cm": {"xc": CLAMP_XC * 100, "len": CLAMP_LEN * 100, "rail_crown_y_ue": RAIL_CROWN_Y * 100, "rail_zc": RAIL_ZC * 100}, "devices": {}}

    for key, cfg in DEVICES.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.unit_settings.system = 'METRIC'
        bpy.context.scene.unit_settings.scale_length = 1.0

        with bpy.data.libraries.load(cfg["blend"], link=False) as (data_from, data_to):
            want = set(cfg["lods"] + ["SOCKET_Emitter", "SOCKET_AimGuide"])
            data_to.objects = [n for n in data_from.objects if n in want]
        for o in data_to.objects:
            if o:
                bpy.context.scene.collection.objects.link(o)
        bpy.context.view_layer.update()

        mat_anod = make_mat("M_Super90_TacticalClamp_Body", (0.032, 0.035, 0.040), 0.90, 0.38)
        mat_bolt = make_mat("M_Super90_TacticalClamp_Steel", (0.26, 0.28, 0.30), 0.96, 0.25)

        lod0_src = bpy.data.objects[cfg["lods"][0]]
        rail_z_meas, z_min_meas = measure_master_rail_seat_z(lod0_src)
        # Ensure clamp jaw tips engage Picatinny dovetail cleanly without touching magazine tube (Y_bl=-0.0133)
        # Jaw tip is at z_min_meas; under R_bl it lands at Y_bl = -z_min_meas + ty = -RAIL_CROWN_Y + (rail_z_meas - z_min_meas).
        # Target jaw tip penetration past rail crown = 3.6 mm (dovetail depth = 4.8 mm, rail base = 7.8 mm).
        rail_z_use = min(rail_z_meas, z_min_meas + 0.0036)
        M_dev = build_device_matrix_bl(rail_z_use, cfg["x_shift"])

        em_src = bpy.data.objects["SOCKET_Emitter"].matrix_world.translation.copy()
        ag_src = bpy.data.objects["SOCKET_AimGuide"].matrix_world.translation.copy()
        em_bl = M_dev @ em_src
        ag_bl = M_dev @ ag_src
        em_ue_cm = [round(em_bl.x * 100.0, 4), round(-em_bl.y * 100.0, 4), round(em_bl.z * 100.0, 4)]
        ag_ue_cm = [round(ag_bl.x * 100.0, 4), round(-ag_bl.y * 100.0, 4), round(ag_bl.z * 100.0, 4)]
        fwd = [round(ag_ue_cm[i] - em_ue_cm[i], 4) for i in range(3)]
        assert abs(fwd[0] - 3.0) < 0.02 and abs(fwd[1]) < 1e-3 and abs(fwd[2]) < 1e-3, f"Bad Emitter->AimGuide dir for {key}: {fwd}"

        # Remove imported empty sockets before LOD loop
        for sn in ("SOCKET_Emitter", "SOCKET_AimGuide"):
            so = bpy.data.objects.get(sn)
            if so:
                bpy.data.objects.remove(so, do_unlink=True)

        dev_dir = FBX_DIR / key
        dev_dir.mkdir(exist_ok=True)
        files = []
        lod0_meta = None
        for lod_idx, lod_name in enumerate(cfg["lods"]):
            dev_obj = bpy.data.objects[lod_name]
            dev_obj.matrix_world = M_dev @ dev_obj.matrix_world
            clamp_obj = build_clamp_object(lod_idx, mat_anod, mat_bolt)
            out_name = f"{cfg['ue_asset']}_LOD{lod_idx}"
            fpath = dev_dir / f"{out_name}.fbx"
            socks = {"Emitter": em_bl, "AimGuide": ag_bl} if lod_idx == 0 else None
            tris, mn_ue, mx_ue, mats, marks = join_and_export(dev_obj, clamp_obj, out_name, fpath, socks)
            files.append({"lod": lod_idx, "file": fpath.relative_to(SRC_ROOT).as_posix(), "triangles": tris})
            if lod_idx == 0:
                lod0_meta = {"bbox_min_ue_cm": mn_ue, "bbox_max_ue_cm": mx_ue, "materials": mats}
            for em in marks:
                bpy.data.objects.remove(em, do_unlink=True)

        # Save per-device editable .blend on F:
        blend_out = SRC_ROOT / f"Super90_TacticalClamp_{key}.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_out), relative_remap=False)

        manifest["devices"][key] = {
            "ue_asset": cfg["ue_asset"],
            "ue_pkg": cfg["ue_pkg"],
            "rail_z_measured_m": round(rail_z_meas, 5),
            "z_min_measured_m": round(z_min_meas, 5),
            "rail_z_used_m": round(rail_z_use, 5),
            "sockets_ue_cm": {"Emitter": em_ue_cm, "AimGuide": ag_ue_cm},
            "forward_delta_cm": fwd,
            "bbox_min_ue_cm": lod0_meta["bbox_min_ue_cm"],
            "bbox_max_ue_cm": lod0_meta["bbox_max_ue_cm"],
            "materials": lod0_meta["materials"],
            "files": files,
            "blend": blend_out.name,
        }
        print(f"BUILT {key:4s} tris={[f['triangles'] for f in files]} "
              f"ue_min={lod0_meta['bbox_min_ue_cm']} ue_max={lod0_meta['bbox_max_ue_cm']} "
              f"Emitter={em_ue_cm} fwd={fwd}", flush=True)

    (SRC_ROOT / "super90_clamp_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("SUPER90_CLAMP_BLENDER_DONE", flush=True)

if __name__ == "__main__":
    main()
