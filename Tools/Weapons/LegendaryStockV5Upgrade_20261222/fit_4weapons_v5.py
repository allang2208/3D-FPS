"""Author official V5 Spec-Ops Skeleton Concept B (TacticalStock_Editable.blend)
for the 4 remaining firearms supporting legendary_adjustable_tactical_stock:
  1. M870     -> SM_TacticalStock_M870     (native bind cm frame, preserved M870_AdapterSteel shoulder/rod/socket)
  2. Super90  -> SM_TacticalStock_Super90  (native bind cm frame, preserved NativeStockNeck polymer + steel rod/socket)
  3. Saiga12K -> SM_TacticalStock_Saiga12K (WPN_root physical m, preserved Saiga12K_InterfaceMetal + graphite neck)
  4. SVCh     -> SM_TacticalStock_SVCH     (WPN_root physical m, -5.0 deg roll, preserved KVInhibitor_stock interface, 0.68x uniform scale)

Saves editable .blend masters + .fbx exports to:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/LegendaryStockV5Upgrade_20261222/
Renders host-mounted junction QA shots to:
  F:/FPSGAMEData/ArtReviews/Weapons/LegendaryStockV5Upgrade_20261222/
"""
import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector, Quaternion
from mathutils.geometry import convex_hull_2d

V5_MASTER = Path(r"D:\FPS3D\FPSGAME\SourceAssets\LegendaryStock20261006\Model\TacticalStock_Editable.blend")
V5_AUTH = Path(r"D:\FPS3D\FPSGAME\SourceAssets\LegendaryStock20261006\authoring.json")
LIVE_DIR = Path(r"D:\FPS3D\FPSGAME\Work\LegendaryStockV5All_20261222\LiveExports")

M870_NATIVE_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\M870CommonFurniture20261016\NativeFurniture.blend")
M870_HOST_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M870_MW19_GMod_20261221\MannyRig\SK_M870_MW19_Manny.blend")

S90_NECK_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Super90CommonStocks20261013\NativeStockNeck.blend")
S90_HOST_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Super90_MW22_20261222\MannyRig\SK_Super90_MW19_Manny.blend")

SAIGA_HOST_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Saiga12KDetail20261018\Authoring\Saiga12K_SurfaceRebuilt.blend")
SVCH_HOST_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\SVCHReplacement20261018\RealSights20261019\SVCH_RealFoldingSights_Editable.blend")

OUT_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LegendaryStockV5Upgrade_20261222")
QA_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\LegendaryStockV5Upgrade_20261222")
OUT_SRC.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)

V5_AUTH_DATA = json.loads(V5_AUTH.read_text(encoding="utf-8"))
V5_BODY_SCALE = float(V5_AUTH_DATA.get("uniform_scale", 1.2))
# Standard front-collar half-extents of V5 (same as fit_models.py & fit_m249_v5_legendary_stock.py)
V5_RW = 0.0125 * V5_BODY_SCALE   # 15.0 mm
V5_RH = 0.0120 * V5_BODY_SCALE   # 14.4 mm
V5_Z_OFFSET = 0.0030             # V5 front collar centerline sits at local Z = -3.0 mm

# ---------------------------------------------------------------------------
# Shared geometry helpers
# ---------------------------------------------------------------------------
def select_only(obs):
    if not isinstance(obs, (list, tuple)):
        obs = [obs]
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.hide_set(False)
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]


def make_basis(F_vec, L_vec, U_vec):
    """4x4 basis mapping Master (+X forward, +Y lateral, +Z up) -> target frame (det=+1)."""
    M = Matrix((
        (F_vec.x, L_vec.x, U_vec.x, 0.0),
        (F_vec.y, L_vec.y, U_vec.y, 0.0),
        (F_vec.z, L_vec.z, U_vec.z, 0.0),
        (0.0,     0.0,     0.0,     1.0),
    ))
    assert abs(M.determinant() - 1.0) < 1e-5, f"Non-proper basis det={M.determinant()}"
    return M


def hull_2d(points):
    pts = sorted(set((round(p[0], 7), round(p[1], 7)) for p in points))
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    low, high = [], []
    for p in pts:
        while len(low) > 1 and cross(low[-2], low[-1], p) <= 0:
            low.pop()
        low.append(p)
    for p in reversed(pts):
        while len(high) > 1 and cross(high[-2], high[-1], p) <= 0:
            high.pop()
        high.append(p)
    return [Vector(p) for p in low[:-1] + high[:-1]]


def radial_sample(poly, center, angle):
    ray = Vector((math.cos(angle), math.sin(angle)))
    def cross(a, b):
        return a.x * b.y - a.y * b.x
    ts = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        edge = b - a
        den = cross(ray, edge)
        if abs(den) < 1e-10:
            continue
        t = cross(a - center, edge) / den
        v = cross(a - center, ray) / den
        if t >= 0 and -1e-5 <= v <= 1.0 + 1e-5:
            ts.append(t)
    return center + ray * min(ts)


def apply_box_uv(ob, uv_name="SurfaceUV", tile_m=0.035, triangulate=True):
    select_only(ob)
    if triangulate:
        tri = ob.modifiers.new("Tri", "TRIANGULATE")
        bpy.ops.object.modifier_apply(modifier=tri.name)
    me = ob.data
    for layer in list(me.uv_layers):
        me.uv_layers.remove(layer)
    uv = me.uv_layers.new(name=uv_name)
    for face in me.polygons:
        axes = [i for i in range(3) if i != max(range(3), key=lambda i: abs(face.normal[i]))]
        for li in face.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (v[axes[0]] / tile_m, v[axes[1]] / tile_m)


def ensure_uv_name(obs, uv_name="UVMap"):
    """Unify primary UV layer name across objects before join() so UVs never split or vanish."""
    for ob in obs:
        me = ob.data
        if not me.uv_layers:
            me.uv_layers.new(name=uv_name)
        else:
            me.uv_layers[0].name = uv_name
            while len(me.uv_layers) > 1:
                me.uv_layers.remove(me.uv_layers[-1])
        me.uv_layers.active_index = 0
        me.uv_layers[0].active_render = True


def make_mesh_obj(name, verts, faces, material, smooth_axis=None, uv_name="UVMap", tile_m=0.035):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    me.materials.append(material)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        if smooth_axis is not None:
            f.smooth = abs(f.normal.dot(smooth_axis)) < 0.75
        else:
            f.smooth = True
    bm.to_mesh(me)
    bm.free()
    apply_box_uv(ob, uv_name=uv_name, tile_m=tile_m, triangulate=True)
    return ob


def make_beveled_cylinder(name, start, end, radius, material, uv_name="UVMap"):
    axis = end - start
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=64, radius=radius, depth=axis.length, location=(start + end) * 0.5
    )
    ob = bpy.context.object
    ob.name = name
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(axis.normalized())
    ob.data.materials.append(material)
    select_only(ob)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mod = ob.modifiers.new("MachinedEdges", "BEVEL")
    mod.width = 0.0003
    mod.segments = 2
    bpy.ops.object.modifier_apply(modifier=mod.name)
    ob.data.transform(ob.matrix_world)
    ob.matrix_world = Matrix.Identity(4)
    for f in ob.data.polygons:
        f.use_smooth = True
    apply_box_uv(ob, uv_name=uv_name, tile_m=0.04, triangulate=True)
    return ob


def make_rod_to_v5_socket(name, pivot, F_vec, L_vec, U_vec, material,
                          rod_radius=0.0116, socket_len=0.010, v5_scale=1.0, uv_name="UVMap"):
    """Closed 64-seg smoothstep collar tapering from circular steel buffer rod (rod_radius)
    into V5's front mount housing rectangle (V5_RW * v5_scale x V5_RH * v5_scale)."""
    n = 64
    rw = V5_RW * v5_scale
    rh = V5_RH * v5_scale
    rect = [Vector((-rw, -rh)), Vector((rw, -rh)), Vector((rw, rh)), Vector((-rw, rh))]
    # Center of V5 front clamp sits at pivot - U_vec * (V5_Z_OFFSET * v5_scale)
    collar_center = pivot - U_vec * (V5_Z_OFFSET * v5_scale)
    verts = []
    faces = []
    levels = 5
    for lv in range(levels):
        t = lv / (levels - 1)
        s = t * t * (3.0 - 2.0 * t)
        # Travel from forward (toward rod, +F * socket_len) to slightly inside V5 front face (-F * 0.0015)
        along = socket_len * (1.0 - t) - 0.0015 * t
        for j in range(n):
            ang = math.tau * j / n
            a = Vector((math.cos(ang) * rod_radius, math.sin(ang) * rod_radius))
            b = radial_sample(rect, Vector((0.0, 0.0)), ang)
            pt2 = a.lerp(b, s)
            verts.append(tuple(collar_center + F_vec * along + L_vec * pt2.x + U_vec * pt2.y))
    for lv in range(levels - 1):
        faces.extend(
            (lv * n + j, lv * n + (j + 1) % n, (lv + 1) * n + (j + 1) % n, (lv + 1) * n + j)
            for j in range(n)
        )
    faces.append(tuple(range(n - 1, -1, -1)))
    faces.append(tuple(range((levels - 1) * n, levels * n)))
    return make_mesh_obj(name, verts, faces, material, smooth_axis=F_vec, uv_name=uv_name, tile_m=0.04)


def load_v5_scene():
    bpy.ops.wm.open_mainfile(filepath=str(V5_MASTER))
    bpy.context.preferences.filepaths.save_version = 0
    for ob in list(bpy.context.scene.objects):
        if ob.type != "MESH":
            bpy.data.objects.remove(ob, do_unlink=True)
    return [ob for ob in bpy.context.scene.objects if ob.type == "MESH"]


def finalize_and_export(family, asset_name, all_obs, host_source, assembly_frame, extra_meta=None):
    ensure_uv_name(all_obs, uv_name="UVMap")
    bpy.context.scene["WeaponFamily"] = family
    bpy.context.scene["HostSource"] = host_source
    bpy.context.scene["AssemblyFrame"] = assembly_frame

    blend_out = OUT_SRC / f"{family}_TacticalStock_V5.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))

    select_only(all_obs)
    bpy.ops.object.join()
    ob = bpy.context.object
    ob.name = asset_name
    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")

    # Verify non-empty slots
    slot_counts = {}
    for p in ob.data.polygons:
        slot_counts[p.material_index] = slot_counts.get(p.material_index, 0) + 1
    mats = [m.name for m in ob.data.materials]
    for si, mn in enumerate(mats):
        assert slot_counts.get(si, 0) > 0, f"{asset_name}: empty material slot {si} ({mn})"

    fbx_out = OUT_SRC / f"{asset_name}.fbx"
    res = bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        bake_space_transform=False,
        mesh_smooth_type="FACE",
        use_tspace=True,
        add_leaf_bones=False,
        bake_anim=False,
    )
    if "FINISHED" not in res:
        raise RuntimeError(f"FBX export failed for {asset_name}")

    pts = [v.co for v in ob.data.vertices]
    ue_min = [round(min(p.x for p in pts) * 100.0, 3), round(-max(p.y for p in pts) * 100.0, 3), round(min(p.z for p in pts) * 100.0, 3)]
    ue_max = [round(max(p.x for p in pts) * 100.0, 3), round(-min(p.y for p in pts) * 100.0, 3), round(max(p.z for p in pts) * 100.0, 3)]
    ue_sz = [round(ue_max[i] - ue_min[i], 3) for i in range(3)]
    ob.data.calc_loop_triangles()
    tris = len(ob.data.loop_triangles)
    meta = {
        "family": family,
        "asset": f"/Game/Weapons/LegendaryStock20261006/Fitted/{asset_name}",
        "blend": str(blend_out),
        "fbx": str(fbx_out),
        "tris": tris,
        "verts": len(pts),
        "materials": mats,
        "ue_min_cm": ue_min,
        "ue_max_cm": ue_max,
        "ue_size_cm": ue_sz,
        "frame": assembly_frame,
    }
    if extra_meta:
        meta.update(extra_meta)
    print(f"BUILT {asset_name}: tris={tris} size_cm={ue_sz} slots={mats}", flush=True)
    return meta


# ---------------------------------------------------------------------------
# 1. M870 V5
# ---------------------------------------------------------------------------
def build_m870_v5():
    v5_obs = load_v5_scene()

    # Load NativeFurniture.blend to compute exact CUT=-0.22 cross-section (100% matching SM_M870_factory_reargrip!)
    with bpy.data.libraries.load(str(M870_NATIVE_BLEND), link=False) as (_, d):
        d.objects = ["NativeFurniture"]
    native = d.objects[0]
    bpy.context.collection.objects.link(native)

    CUT = -0.22
    pts = []
    for e in native.data.edges:
        a, b = [native.data.vertices[i].co for i in e.vertices]
        if (a.y - CUT) * (b.y - CUT) < 0:
            pts.append(a.lerp(b, (CUT - a.y) / (b.y - a.y)))
    hull_pts = [pts[i] for i in convex_hull_2d([Vector((p.x, p.z)) for p in pts])]
    center = Vector((
        (min(p.x for p in hull_pts) + max(p.x for p in hull_pts)) * 0.5,
        CUT,
        (min(p.z for p in hull_pts) + max(p.z for p in hull_pts)) * 0.5,
    ))
    cross2 = lambda a, b: a.x * b.y - a.y * b.x
    count = 96
    rim = []
    for j in range(count):
        ang = math.tau * j / count
        ray = Vector((math.cos(ang), math.sin(ang)))
        ts = []
        for a, b in zip(hull_pts, hull_pts[1:] + hull_pts[:1]):
            a2 = Vector((a.x - center.x, a.z - center.z))
            b2 = Vector((b.x - center.x, b.z - center.z))
            edge = b2 - a2
            den = cross2(ray, edge)
            if abs(den) < 1e-10:
                continue
            t = cross2(a2, edge) / den
            u = cross2(a2, ray) / den
            if t > 0 and -1e-6 <= u <= 1.000001:
                ts.append(t)
        rim.append(center + Vector((ray.x, 0.0, ray.y)) * max(ts))
    bpy.data.objects.remove(native, do_unlink=True)

    ang6 = math.radians(6.0)
    rear = Vector((0.0, -math.cos(ang6), -math.sin(ang6)))
    F_m870 = -rear
    U_m870 = Vector((0.0, -math.sin(ang6), math.cos(ang6)))
    L_m870 = Vector((-1.0, 0.0, 0.0))
    B_m870 = make_basis(F_m870, L_m870, U_m870)

    # Distance from CUT=-0.22 along rear axis to V5 front housing face:
    # Shoulder tapers 0..45 mm, lock ring 46..52 mm, exposed rod + socket 52..62 mm -> pivot at 62 mm!
    distance = 0.062
    pivot = center + rear * distance + U_m870 * V5_Z_OFFSET
    frame = B_m870.copy()
    frame.translation = pivot
    for ob in v5_obs:
        ob.data.transform(frame @ ob.matrix_world)
        ob.parent = None
        ob.matrix_world = Matrix.Identity(4)

    steel = bpy.data.materials.new("M870_AdapterSteel")
    # Closed tapered shoulder (exact M870CommonFurniture20261016/author_models.py profile)
    verts, faces = [], []
    n = len(rim)
    for k in range(6):
        t = k / 5.0
        s = t * t * (3.0 - 2.0 * t)
        d = 0.045 * t
        for j, p in enumerate(rim):
            ang = math.tau * j / n
            q = center + rear * d + Vector((math.cos(ang), 0.0, 0.0)) * 0.0116 + U_m870 * (math.sin(ang) * 0.0116)
            verts.append(tuple((p + rear * d).lerp(q, s)))
    for k in range(5):
        faces.extend((k * n + j, k * n + (j + 1) % n, (k + 1) * n + (j + 1) % n, (k + 1) * n + j) for j in range(n))
    faces.extend([tuple(range(n - 1, -1, -1)), tuple(range(5 * n, 6 * n))])
    shoulder = make_mesh_obj("M870_ClosedStockShoulder", verts, faces, steel, smooth_axis=F_m870, tile_m=0.04)

    rod = make_beveled_cylinder("M870_ConnectionRod", center + rear * 0.043, center + rear * (distance + 0.010), 0.0116, steel)
    lock = make_beveled_cylinder("M870_RodLock", center + rear * 0.046, center + rear * 0.052, 0.0133, steel)
    socket = make_rod_to_v5_socket("M870_StockSocket", pivot, F_m870, L_m870, U_m870, steel, rod_radius=0.0116, socket_len=0.010)

    return finalize_and_export(
        family="M870",
        asset_name="SM_TacticalStock_M870",
        all_obs=v5_obs + [shoulder, rod, lock, socket],
        host_source="/Game/Weapons/M870_MW19_20261222/SK_M870_MW19_Manny.SK_M870_MW19_Manny",
        assembly_frame="Native M870 component bind centimetres; full WPN_root bind inverse at runtime",
        extra_meta={"distance_m": distance, "cut_y_m": CUT, "rod_down_deg": 6.0},
    )


# ---------------------------------------------------------------------------
# 2. Super90 V5
# ---------------------------------------------------------------------------
def build_super90_v5():
    v5_obs = load_v5_scene()

    # Load exact preserved NativeStockNeck (S90_StockNativePolymer + S90_StockAdapterMetal)
    with bpy.data.libraries.load(str(S90_NECK_BLEND), link=False) as (_, d):
        d.objects = ["Super90_NativeStockNeck"]
    neck = d.objects[0]
    bpy.context.collection.objects.link(neck)
    # Normalize material slot names (strip any .001 suffixes)
    for m in neck.data.materials:
        if m.name.startswith("S90_StockNativePolymer"):
            m.name = "S90_StockNativePolymer"
        elif m.name.startswith("S90_StockAdapterMetal"):
            m.name = "S90_StockAdapterMetal"
    steel = next(m for m in neck.data.materials if m.name == "S90_StockAdapterMetal")

    CUT = -0.225
    ORIGIN = Vector((0.0, CUT, -0.7749))
    ang6 = math.radians(6.0)
    rear = Vector((0.0, -math.cos(ang6), -math.sin(ang6)))
    F_s90 = -rear
    U_s90 = Vector((0.0, -math.sin(ang6), math.cos(ang6)))
    L_s90 = Vector((-1.0, 0.0, 0.0))
    B_s90 = make_basis(F_s90, L_s90, U_s90)

    # Exact Super90CommonStocks20261013/author_models.py distance = 0.040 m:
    # Metal taper ends at 20 mm, lock ring 21..27 mm, socket 30..40 mm -> pivot at 40 mm!
    distance = 0.040
    pivot = ORIGIN + rear * distance + U_s90 * V5_Z_OFFSET
    frame = B_s90.copy()
    frame.translation = pivot
    for ob in v5_obs:
        ob.data.transform(frame @ ob.matrix_world)
        ob.parent = None
        ob.matrix_world = Matrix.Identity(4)

    rod = make_beveled_cylinder("S90_ConnectionRod", ORIGIN + rear * 0.019, ORIGIN + rear * (distance + 0.010), 0.0116, steel)
    lock = make_beveled_cylinder("S90_RodLockRing", ORIGIN + rear * 0.021, ORIGIN + rear * 0.027, 0.0133, steel)
    socket = make_rod_to_v5_socket("S90_StockSocket", pivot, F_s90, L_s90, U_s90, steel, rod_radius=0.0116, socket_len=0.010)

    return finalize_and_export(
        family="Super90",
        asset_name="SM_TacticalStock_Super90",
        all_obs=v5_obs + [neck, rod, lock, socket],
        host_source="/Game/Weapons/Super90_MW22_20261222/SK_Super90_MW19_Manny.SK_Super90_MW19_Manny",
        assembly_frame="Native Super90 component bind centimetres; full WPN_root bind inverse at runtime",
        extra_meta={"distance_m": distance, "cut_y_m": CUT, "rod_down_deg": 6.0},
    )


# ---------------------------------------------------------------------------
# 3. Saiga-12K V5
# ---------------------------------------------------------------------------
def build_saiga12k_v5():
    v5_obs = load_v5_scene()

    # Import Saiga_Detail.fbx and extract ONLY slot 6 (Saiga12K_InterfaceMetal, seated inside receiver rear)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(LIVE_DIR / "Saiga_Detail.fbx"), use_anim=False)
    imported = [ob for ob in bpy.data.objects if ob not in before and ob.type == "MESH"]
    assert len(imported) == 1
    donor = imported[0]
    donor.data.transform(donor.matrix_world)
    donor.parent = None
    donor.matrix_world = Matrix.Identity(4)
    donor.modifiers.clear()

    bm = bmesh.new()
    bm.from_mesh(donor.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index != 6], context="FACES")
    bm.to_mesh(donor.data)
    bm.free()

    # Build a flush CNC AK/Saiga receiver trunnion interface block tucked cleanly inside
    # the Saiga-12K rear trunnion recess (rear wall Y=0.0786, X=[-0.0120,+0.0133], Z=[0.007,0.050])
    # while fully enclosing the receiver rear tang (Y=0.078..0.108, Z=0.005..0.048).
    bpy.data.objects.remove(donor, do_unlink=True)
    F = Vector((0.0, -1.0, 0.0))
    L = Vector((1.0, 0.0, 0.0))
    U = Vector((0.0, 0.0, 1.0))
    B = make_basis(F, L, U)

    min_x, max_x = -0.0114, 0.0130
    min_y, max_y = 0.0740, 0.0812
    min_z, max_z = 0.0195, 0.0495
    center = Vector(((min_x + max_x) * 0.5, (min_z + max_z) * 0.5))
    outline = [
        Vector((min_x, min_z)),
        Vector((max_x, min_z)),
        Vector((max_x, max_z)),
        Vector((min_x, max_z)),
    ]

    # Cut sits at rear face of Saiga12K_InterfaceMetal (Y = 0.0812 m)
    cut_y = max_y
    transition = 0.0045  # tight flush CNC transition from receiver trunnion into V5 front clamp
    pivot = Vector((center.x, cut_y + transition, center.y + V5_Z_OFFSET))
    frame = B.copy()
    frame.translation = pivot
    for ob in v5_obs:
        ob.data.transform(frame @ ob.matrix_world)
        ob.parent = None
        ob.matrix_world = Matrix.Identity(4)

    iface_mat = bpy.data.materials.new("Saiga12K_InterfaceMetal")
    box_verts = [
        (min_x, min_y, min_z), (max_x, min_y, min_z), (max_x, min_y, max_z), (min_x, min_y, max_z),
        (min_x, max_y, min_z), (max_x, max_y, min_z), (max_x, max_y, max_z), (min_x, max_y, max_z),
    ]
    box_faces = [
        (0, 3, 2, 1), (4, 5, 6, 7),
        (0, 1, 5, 4), (2, 3, 7, 6),
        (0, 4, 7, 3), (1, 2, 6, 5),
    ]
    donor = make_mesh_obj("Saiga12K_RetainedInterface", box_verts, box_faces, iface_mat, smooth_axis=None, tile_m=0.035)
    for f in donor.data.polygons:
        f.use_smooth = False

    # Smooth 64-seg Stock_Graphite transition collar from trunnion block -> V5 front clamp
    mat_graphite = bpy.data.materials["Stock_Graphite"]
    rect = [Vector((-V5_RW, -V5_RH)), Vector((V5_RW, -V5_RH)), Vector((V5_RW, V5_RH)), Vector((-V5_RW, V5_RH))]
    n = 64
    source, target = [], []
    for j in range(n):
        ang = math.tau * j / n
        p = radial_sample(outline, center, ang)
        q = radial_sample(rect, Vector((0.0, 0.0)), ang)
        source.append(tuple(Vector((p.x, cut_y - 0.0005, p.y))))
        target.append(tuple(pivot + Vector((q.x, 0.0012, q.y - V5_Z_OFFSET))))
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, n * 2))]
    faces.extend((j, (j + 1) % n, (j + 1) % n + n, j + n) for j in range(n))
    neck = make_mesh_obj("Saiga12K_ContinuousTransition", source + target, faces, mat_graphite, smooth_axis=F, tile_m=0.035)

    return finalize_and_export(
        family="Saiga12K",
        asset_name="SM_TacticalStock_Saiga12K",
        all_obs=v5_obs + [donor, neck],
        host_source="/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny.SK_Saiga12K_Manny",
        assembly_frame="WPN_root physical centimetres; relative scale 0.01",
        extra_meta={"interface_y_m": [round(min_y, 5), round(max_y, 5)], "pivot_m": [round(c, 5) for c in pivot]},
    )


# ---------------------------------------------------------------------------
# 4. SVCh V5
# ---------------------------------------------------------------------------
def build_svch_v5():
    v5_obs = load_v5_scene()

    # Import SM_SniperSkeleton_SVCH.fbx and retain ONLY slot 1 (M_KVInhibitor_stock receiver interface)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(LIVE_DIR / "SM_SniperSkeleton_SVCH.fbx"), use_anim=False)
    imported = [ob for ob in bpy.data.objects if ob not in before and ob.type == "MESH"]
    assert len(imported) == 1
    donor = imported[0]
    donor.data.transform(donor.matrix_world)
    donor.parent = None
    donor.matrix_world = Matrix.Identity(4)
    donor.modifiers.clear()

    bm = bmesh.new()
    bm.from_mesh(donor.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index != 1], context="FACES")
    bm.to_mesh(donor.data)
    bm.free()

    # Exact SVCh -5.0 deg receiver roll in WPN_root physical metres (verified in SVCHWeaponAssets.h & SVCH_blend!)
    cos5 = math.cos(math.radians(5.0))
    sin5 = math.sin(math.radians(5.0))
    F = Vector((0.0, -1.0, 0.0))
    L = Vector((cos5, 0.0, sin5))
    U = Vector((-sin5, 0.0, cos5))
    B_svch = make_basis(F, L, U)

    # Compact uniform scale matching SVCh's shorter receiver/LOP (height 9.54 cm vs SM_SVCH_skeleton 9.38 cm & SM_SniperSkeleton 9.74 cm!)
    svch_scale = 0.68

    points = [v.co.copy() for v in donor.data.vertices]
    front = max(p.dot(F) for p in points)  # ~ -0.02519 (Y_bl = +0.02519 m)
    depth = 0.015  # 15 mm receiver interface block
    cut = front - depth

    crossings = []
    for edge in donor.data.edges:
        a, b = [donor.data.vertices[n].co for n in edge.vertices]
        sa, sb = a.dot(F) - cut, b.dot(F) - cut
        if sa * sb <= 0 and abs(sa - sb) > 1e-9:
            p = a.lerp(b, sa / (sa - sb))
            crossings.append((p.dot(L), p.dot(U)))
    outline = hull_2d(crossings)
    assert len(outline) >= 3, "Failed to extract SVCh interface cross section"
    center = Vector((
        (min(p.x for p in outline) + max(p.x for p in outline)) * 0.5,
        (min(p.y for p in outline) + max(p.y for p in outline)) * 0.5,
    ))

    # Align scaled V5 front clamp onto the upper-center of SVCh's rear receiver block
    # (cheek weld matches SVCh's rail & SM_SVCH_skeleton top line!)
    transition = 0.006
    pivot = F * (cut - transition) + L * center.x + U * (center.y + V5_Z_OFFSET * svch_scale)
    frame = B_svch @ Matrix.Diagonal((svch_scale, svch_scale, svch_scale, 1.0))
    frame.translation = pivot
    for ob in v5_obs:
        ob.data.transform(frame @ ob.matrix_world)
        ob.parent = None
        ob.matrix_world = Matrix.Identity(4)

    # Trim retained SVCh interface cleanly at cut plane & unify into Stock_Graphite
    bm = bmesh.new()
    bm.from_mesh(donor.data)
    bmesh.ops.bisect_plane(
        bm,
        geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
        dist=1e-7,
        plane_co=F * cut,
        plane_no=F,
        clear_inner=True,
        clear_outer=False,
    )
    border = [e for e in bm.edges if e.is_boundary and all(abs(v.co.dot(F) - cut) < 2e-6 for v in e.verts)]
    if border:
        bmesh.ops.holes_fill(bm, edges=border, sides=0)
    bm.to_mesh(donor.data)
    bm.free()

    mat_graphite = bpy.data.materials["Stock_Graphite"]
    donor.name = "SVCH_RetainedReceiverInterface"
    donor.data.materials.clear()
    donor.data.materials.append(mat_graphite)
    for poly in donor.data.polygons:
        poly.material_index = 0
    apply_box_uv(donor, uv_name="UVMap", tile_m=0.035, triangulate=True)

    # Smooth 64-seg Stock_Graphite transition neck from SVCh interface -> scaled V5 front housing
    rw, rh = V5_RW * svch_scale, V5_RH * svch_scale
    rect = [Vector((-rw, -rh)), Vector((rw, -rh)), Vector((rw, rh)), Vector((-rw, rh))]
    n = 64
    source, target = [], []
    for j in range(n):
        ang = math.tau * j / n
        p = radial_sample(outline, center, ang)
        q = radial_sample(rect, Vector((0.0, 0.0)), ang)
        source.append(tuple(F * (cut + 0.0003) + L * p.x + U * p.y))
        target.append(tuple(pivot - F * 0.0010 + L * q.x + U * (q.y - V5_Z_OFFSET * svch_scale)))
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, n * 2))]
    faces.extend((j, (j + 1) % n, (j + 1) % n + n, j + n) for j in range(n))
    neck = make_mesh_obj("SVCH_ContinuousTransition", source + target, faces, mat_graphite, smooth_axis=F, tile_m=0.035)

    return finalize_and_export(
        family="SVCH",
        asset_name="SM_TacticalStock_SVCH",
        all_obs=v5_obs + [donor, neck],
        host_source="/Game/Weapons/SVCH/Replacement20261018/RealSights20261019/SK_SVCH_RealFoldingSights.SK_SVCH_RealFoldingSights",
        assembly_frame="WPN_root physical centimetres; -5.0 deg SVCh receiver roll; relative scale 0.01",
        extra_meta={"svch_uniform_scale": svch_scale, "receiver_roll_deg": -5.0, "front_f": round(front, 5), "cut_f": round(cut, 5)},
    )


# ---------------------------------------------------------------------------
# Visual Junction QA renders on ACTUAL host weapon meshes
# ---------------------------------------------------------------------------
def setup_qa_materials(stock_ob):
    palette = {
        "Stock_Graphite":          ((0.12, 0.13, 0.15), 0.85, 0.34),
        "Stock_Champagne":         ((0.68, 0.58, 0.42), 0.90, 0.28),
        "Stock_Polymer":           ((0.08, 0.085, 0.095), 0.05, 0.55),
        "Stock_RedInset":          ((0.72, 0.09, 0.08), 0.70, 0.30),
        "Stock_Steel":             ((0.36, 0.38, 0.42), 0.92, 0.28),
        "Stock_Rubber":            ((0.05, 0.05, 0.055), 0.0, 0.78),
        "M870_AdapterSteel":       ((0.28, 0.30, 0.33), 0.88, 0.35),
        "S90_StockNativePolymer":  ((0.10, 0.105, 0.115), 0.05, 0.52),
        "S90_StockAdapterMetal":   ((0.30, 0.32, 0.35), 0.88, 0.34),
        "Saiga12K_InterfaceMetal": ((0.30, 0.32, 0.35), 0.88, 0.35),
    }
    for idx, m in enumerate(stock_ob.data.materials):
        if not m:
            continue
        base_key = m.name.split(".")[0]
        col, met, rough = palette.get(base_key, ((0.35, 0.35, 0.38), 0.5, 0.4))
        mat = bpy.data.materials.new(f"QA_{base_key}")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (*col, 1.0)
            bsdf.inputs["Metallic"].default_value = met
            bsdf.inputs["Roughness"].default_value = rough
        stock_ob.data.materials[idx] = mat


def setup_host_matte_material(ob, col=(0.24, 0.26, 0.29)):
    mat = bpy.data.materials.new("QA_HostGun")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*col, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.55
        bsdf.inputs["Roughness"].default_value = 0.42
    for i in range(len(ob.data.materials)):
        ob.data.materials[i] = mat


def delete_slots_by_predicate(ob, pred):
    mats = [m.name if m else "" for m in ob.data.materials]
    hide_idx = {i for i, mn in enumerate(mats) if pred(mn)}
    if not hide_idx:
        return
    select_only(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(ob.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in hide_idx], context="FACES")
    bmesh.update_edit_mesh(ob.data)
    bpy.ops.object.mode_set(mode="OBJECT")


def render_qa_view(target, cam_loc, out_path, lens=55.0):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720
    sc.render.image_settings.file_format = "PNG"
    if not sc.world:
        sc.world = bpy.data.worlds.new("QAWorld")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.14, 0.16, 0.19, 1.0)
        bg.inputs[1].default_value = 0.6
    for o in list(bpy.data.objects):
        if o.type in ("CAMERA", "LIGHT"):
            bpy.data.objects.remove(o, do_unlink=True)

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = lens
    cam = bpy.data.objects.new("QACam", cam_d)
    sc.collection.objects.link(cam)
    cam.location = cam_loc
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam

    view_dir = (cam_loc - target).normalized()
    side_v = Vector((0.0, 0.0, 1.0)).cross(view_dir).normalized()
    lights = [
        ("Key",  target + view_dir * 0.50 + side_v * 0.35 + Vector((0, 0, 0.45)), 12.0),
        ("Fill", target + view_dir * 0.45 - side_v * 0.40 + Vector((0, 0, 0.10)), 5.0),
        ("Rim",  target - view_dir * 0.45 + Vector((0, 0, 0.40)), 9.0),
    ]
    for name, loc, energy in lights:
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = 0.35
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (target - lo.location).to_track_quat("-Z", "Y").to_euler()

    sc.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    print(f"QA_RENDERED {out_path}", flush=True)


def render_all_qa():
    # 1. M870 MW19 + factory_reargrip + SM_TacticalStock_M870
    bpy.ops.wm.open_mainfile(filepath=str(M870_HOST_BLEND))
    host = bpy.data.objects["SK_M870_MW19_Manny"]
    delete_slots_by_predicate(host, lambda n: n in ("M870_FactoryFurniture", "BareUpperArms", "BareLowerArms", "BareHandsOriginalGrip", "M_S90_12gauge"))
    setup_host_matte_material(host)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(LIVE_DIR / "SM_M870_factory_reargrip.fbx"), use_anim=False)
    grip = next(o for o in bpy.data.objects if o not in before and o.type == "MESH")
    setup_host_matte_material(grip, col=(0.14, 0.145, 0.155))
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(OUT_SRC / "SM_TacticalStock_M870.fbx"), use_anim=False)
    stock = next(o for o in bpy.data.objects if o not in before and o.type == "MESH")
    setup_qa_materials(stock)
    render_qa_view(Vector((0.0, -0.32, -0.80)), Vector((0.62, -0.36, -0.71)), QA_DIR / "QA_M870_MW19_V5.png", lens=55.0)
    render_qa_view(Vector((0.0, -0.26, -0.79)), Vector((0.28, -0.38, -0.73)), QA_DIR / "QA_M870_Junction_V5.png", lens=65.0)

    # 2. Super90 MW19 + SM_TacticalStock_Super90
    bpy.ops.wm.open_mainfile(filepath=str(S90_HOST_BLEND))
    host = bpy.data.objects["SK_Super90_MW19_Manny"]
    delete_slots_by_predicate(host, lambda n: n.startswith("S90_FactoryStock_") or n in ("BareUpperArms", "BareLowerArms", "BareHandsOriginalGrip", "12gauge"))
    setup_host_matte_material(host)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(OUT_SRC / "SM_TacticalStock_Super90.fbx"), use_anim=False)
    stock = next(o for o in bpy.data.objects if o not in before and o.type == "MESH")
    setup_qa_materials(stock)
    render_qa_view(Vector((0.0, -0.30, -0.80)), Vector((0.62, -0.34, -0.71)), QA_DIR / "QA_Super90_MW19_V5.png", lens=55.0)
    render_qa_view(Vector((0.0, -0.24, -0.78)), Vector((0.28, -0.36, -0.72)), QA_DIR / "QA_Super90_Junction_V5.png", lens=65.0)

    # 3. Saiga-12K + SM_TacticalStock_Saiga12K (load into clean metre scene so FBX scale matches 1:1!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(SAIGA_HOST_BLEND), link=False) as (_, d):
        d.objects = ["Saiga12K_SurfaceRebuilt"]
    host = d.objects[0]
    bpy.context.collection.objects.link(host)
    host.data.transform(Matrix.Scale(0.01, 4))
    host.matrix_world = Matrix.Identity(4)
    delete_slots_by_predicate(host, lambda n: n in ("Saiga12K_Stock", "Saiga12K_StockPad"))
    setup_host_matte_material(host)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(OUT_SRC / "SM_TacticalStock_Saiga12K.fbx"), use_anim=False)
    stock = next(o for o in bpy.data.objects if o not in before and o.type == "MESH")
    setup_qa_materials(stock)
    render_qa_view(Vector((0.0, 0.20, 0.01)), Vector((-0.62, 0.22, 0.08)), QA_DIR / "QA_Saiga12K_V5.png", lens=52.0)
    render_qa_view(Vector((0.0, 0.10, 0.03)), Vector((-0.26, 0.22, 0.09)), QA_DIR / "QA_Saiga12K_Junction_V5.png", lens=60.0)

    # 4. SVCh + SM_TacticalStock_SVCH (transform WPN_root stock into SVCh world using exact WPN_root bind!)
    bpy.ops.wm.open_mainfile(filepath=str(SVCH_HOST_BLEND))
    for nm in ("SVCH_BareArmsV9", "SVCH_New_stock"):
        if nm in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[nm], do_unlink=True)
    for o in bpy.context.scene.objects:
        if o.type == "MESH":
            setup_host_matte_material(o)
    arm = bpy.data.objects["SK_M4_Infima"]
    wpn_root_world = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
    # Convert UE WPN_root bone matrix (exact same convention as fit_m249_v5_legendary_stock.py!)
    q_ue = Quaternion((1e-6, -0.043619, -1e-6, 0.999048)).normalized()
    t_ue = Vector((5.7687, -14.3748, -9.8353))
    M_bl2ue = Matrix.Diagonal((100.0, -100.0, 100.0, 1.0))
    M_ue2bl = Matrix.Diagonal((0.01, -0.01, 0.01, 1.0))
    M_wpn = Matrix.Translation(t_ue) @ q_ue.to_matrix().to_4x4()
    M_stock_world = M_ue2bl @ M_wpn @ M_bl2ue

    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(OUT_SRC / "SM_TacticalStock_SVCH.fbx"), use_anim=False)
    stock = next(o for o in bpy.data.objects if o not in before and o.type == "MESH")
    stock.matrix_world = M_stock_world
    setup_qa_materials(stock)
    render_qa_view(Vector((0.06, 0.06, -0.06)), Vector((0.64, 0.02, 0.03)), QA_DIR / "QA_SVCH_V5.png", lens=55.0)
    render_qa_view(Vector((0.06, 0.11, -0.05)), Vector((0.32, 0.02, 0.01)), QA_DIR / "QA_SVCH_Junction_V5.png", lens=65.0)


def main():
    results = {
        "visual_revision": V5_AUTH_DATA.get("visual_revision", "V5_specops_skeleton_conceptB_scale120"),
        "v5_master": str(V5_MASTER),
        "models": {},
    }
    results["models"]["M870"] = build_m870_v5()
    results["models"]["Super90"] = build_super90_v5()
    results["models"]["Saiga12K"] = build_saiga12k_v5()
    results["models"]["SVCH"] = build_svch_v5()
    (OUT_SRC / "fit_4weapons_v5_meta.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    render_all_qa()
    print("ALL_4_V5_STOCKS_AND_QA_DONE", flush=True)


if __name__ == "__main__":
    main()
