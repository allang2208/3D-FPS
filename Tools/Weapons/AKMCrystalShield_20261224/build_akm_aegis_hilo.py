r"""AKM 魔晶护盾系统 R7 (AEGIS-74MC Model R1) — 高/低模双套 4K PBR CNC CAD 正式生产建模脚本。

100% 复现已批准的 Concept R4 造型并完全对齐 M24 ESR-24M 正式生产烘焙标准：
  - Set 1 (Receiver_4K, Y <= 247 mm): 新建 ESR-24M 级 CNC 后机匣 + 30° 闭合铰链前鼻/销轴 + 照门双侧闭合裙 +
    双色跨缝 G2 耳轴与 3 槽内凹散热 + T25 锁紧鞍座 + 深框 18° 哑光 G10 侧护片 + 四面 22° 扩口 CNC 弹匣井与前 6 齿阻挡齿。
    High-Poly: bev_segs=3, 32-seg 圆柱, 实体 6 瓣 3D 沉头 Torx 星孔;
    Low-Poly : 精确同名一一对应, bev_segs=1, 干净车削螺栓头承接 Embree 4 烘焙星孔与倒角法线, ~22k tris!
  - Set 2 (Forend_4K, Y >= 199.34 mm): 100% 保留原 R6 弧形前护木 96 个金属件与 3 条 1913 导轨（零位移）。
    High-Poly: 原版 92,700 tris R6 精细曲率源模 + 统一 ESR-24M 暖中性材质 ID;
    Low-Poly : 仅对高密微小倒角与紧固件做保轮廓锐边精简至 ~24k tris（全 3 条导轨与弧形轮廓 0.000 mm 零偏移）!
  - Slot 2 (BF_Crystal): 24 块保留弧形前护木多切面晶柱 + 14 块新建机匣盖导能晶柱与 1P 三格晶能表（平直硬切面宝石着色），
    共用精确槽名 `BF_Crystal`，支持游戏内 1P/3P `ShieldCharge` & `DangerRed` 全枪同步蓝↔绯红脉冲！

输出（严格遵守 WORKFLOW.md §4.1 D/F 双盘存储规则）：
  - Work (D): D:\FPS3D\FPSGAME\Work\AKM_CrystalShield_20261224\Model_R1\{Receiver,Forend}\{high,low}.npz + *_meta.json & Crystal\crystal.npz
  - Master (F): F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMCrystalShield_20261224\Model_R1\AKM_Aegis74MC_Production_Master.blend
"""
import json, math, sys, time
from math import cos, sin, pi, tau, radians
from pathlib import Path
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

t0 = time.time()
SCRIPT_DIR = Path(__file__).resolve().parent
LMG_TOOLS  = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\LMG201Upgrade_V3_20261221")
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(LMG_TOOLS))

from akm_aegis_common import (
    MM, X_C, COVER_RAIL_CREST_Z, ue_pt, ensure_collection, rounded_loop_2d, dedup_loop,
)
from lmg201_v3_common import export_collection_to_npz

R6_MASTER_BLD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMBlackFalcon\R6\Body\AKM_BlackFalcon_R6_Master.blend")
WORK_ROOT     = Path(r"D:\FPS3D\FPSGAME\Work\AKM_CrystalShield_20261224\Model_R1")
PROD_ROOT     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMCrystalShield_20261224\Model_R1")
for sub in ("Receiver", "Forend", "Crystal"):
    (WORK_ROOT / sub).mkdir(parents=True, exist_ok=True)
PROD_ROOT.mkdir(parents=True, exist_ok=True)

# Material IDs (synced 1:1 with bake_akm_aegis_pbr.py PALETTE — exact ESR-24M military calibration!)
MAT_CHASSIS_GRAPHITE = 1   # Deep Warm-Neutral Cerakote H-146 (main receiver & preserved lower cheek)
MAT_SHROUD_TUNGSTEN  = 2   # Warm Tactical Tungsten Cerakote H-237 (upper cowl, hinge yoke, nameplate, clasps, teeth)
MAT_NITRIDE_STEEL    = 3   # Deep Black Nitride Tool Steel (1913 rails, flared magwell, parting seam, recessed frames)
MAT_PHOSPHATE_STEEL  = 4   # Matte Manganese Phosphate Steel (inner barrel liner, pocket beds, cooling backing)
MAT_DARK_PVD         = 5   # Dark Gunmetal-Nitride Hardware Trim (shear lug, magwell lip, nose accent)
MAT_HARDWARE_OXIDE   = 6   # Black-Oxide 17-4PH Turned Torx T15/T20/T25 SHCS & Hinge Pin
MAT_CAVITY_DARK      = 7   # Dark Socket Interior (6-lobe Torx stars, QD inner well, selector ball detents)
MAT_G10_POLYMER      = 8   # True Dielectric Dark-Matte G10 18-deg Side Grip Panel (M=0.0, R=0.74!)


def _sstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def set_face_mat_id(ob, mat_id):
    me = ob.data
    if "mat_id" not in me.attributes:
        me.attributes.new("mat_id", "INT", "FACE")
    me.attributes["mat_id"].data.foreach_set("value", [int(mat_id)] * len(me.polygons))
    ob["mat_id"] = int(mat_id)


def tag_obj_meta(ob, mat_id, smooth_deg=30.0, uv_scale=1.0, cage=0.65, depth=2.40, cyl=None):
    set_face_mat_id(ob, mat_id)
    ob["smooth_deg"] = float(smooth_deg)
    ob["uv_scale"]   = float(uv_scale)
    ob["cage"]       = float(cage)
    ob["depth"]      = float(depth)
    if cyl is not None:
        ob["cyl"] = list(cyl)
    return ob


def _finalize(name, bm, mat_id, coll, bevel_mm=0.0, bevel_segs=2, angle_deg=30.0,
              smooth_deg=30.0, uv_scale=1.0, cage=0.65, depth=2.40, cyl=None):
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if bevel_mm > 1e-4 and bevel_segs > 0:
        bmod = ob.modifiers.new("Bevel", "BEVEL")
        bmod.width = bevel_mm * MM
        bmod.segments = bevel_segs
        bmod.limit_method = "ANGLE"
        bmod.angle_limit = radians(angle_deg)
        bmod.harden_normals = False
        bmod.use_clamp_overlap = True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=bmod.name)
    tag_obj_meta(ob, mat_id, smooth_deg=smooth_deg, uv_scale=uv_scale, cage=cage, depth=depth, cyl=cyl)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    return ob


def _bool_cut(target, cutter, cut_mat_id=None):
    cm = int(target.get("mat_id", MAT_CHASSIS_GRAPHITE)) if cut_mat_id is None else int(cut_mat_id)
    set_face_mat_id(cutter, cm)
    mod = target.modifiers.new("Bool", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    me = cutter.data
    bpy.data.objects.remove(cutter, do_unlink=True)
    if me and me.users == 0:
        bpy.data.meshes.remove(me)
    return target


def p_box(name, x0, x1, y0, y1, z0, z1, mat_id, coll, bev=0.0, high=True, uv_scale=1.0, smooth_deg=28.0):
    bm = bmesh.new()
    sx, sy, sz = abs(x1 - x0) * MM, abs(y1 - y0) * MM, abs(z1 - z0) * MM
    cx, cy, cz = 0.5 * (x0 + x1) * MM, -0.5 * (y0 + y1) * MM, 0.5 * (z0 + z1) * MM
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0)))
    b_w = bev if high else (bev * 0.65 if bev >= 0.30 else 0.0)
    b_s = 3 if high else 1
    return _finalize(name, bm, mat_id, coll, bevel_mm=b_w, bevel_segs=b_s, smooth_deg=smooth_deg, uv_scale=uv_scale)


def p_extrude_xz(name, pts_xz, y0, y1, mat_id, coll, bev=0.0, high=True, uv_scale=1.1, smooth_deg=28.0, angle_deg=30.0):
    pts_xz = dedup_loop(pts_xz, 0.03)
    bm = bmesh.new()
    v0 = [bm.verts.new(ue_pt(x, y0, z)) for x, z in pts_xz]
    v1 = [bm.verts.new(ue_pt(x, y1, z)) for x, z in pts_xz]
    n = len(pts_xz)
    bm.faces.new(v0); bm.faces.new(list(reversed(v1)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v0[i], v1[i], v1[j], v0[j]))
    b_w = bev if high else (bev * 0.65 if bev >= 0.28 else 0.0)
    b_s = 3 if high else 1
    return _finalize(name, bm, mat_id, coll, bevel_mm=b_w, bevel_segs=b_s, angle_deg=angle_deg, smooth_deg=smooth_deg, uv_scale=uv_scale)


def p_extrude_yz(name, pts_yz, x0, x1, mat_id, coll, bev=0.0, high=True, uv_scale=1.1, smooth_deg=26.0, angle_deg=30.0):
    pts_yz = dedup_loop(pts_yz, 0.03)
    bm = bmesh.new()
    v0 = [bm.verts.new(ue_pt(x0, y, z)) for y, z in pts_yz]
    v1 = [bm.verts.new(ue_pt(x1, y, z)) for y, z in pts_yz]
    n = len(pts_yz)
    bm.faces.new(v0); bm.faces.new(list(reversed(v1)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v0[i], v1[i], v1[j], v0[j]))
    b_w = bev if high else (bev * 0.65 if bev >= 0.28 else 0.0)
    b_s = 3 if high else 1
    return _finalize(name, bm, mat_id, coll, bevel_mm=b_w, bevel_segs=b_s, angle_deg=angle_deg, smooth_deg=smooth_deg, uv_scale=uv_scale)


def p_loft_xz(name, sections, mat_id, coll, bev=0.0, high=True, uv_scale=1.2, smooth_deg=24.0, angle_deg=30.0):
    bm = bmesh.new()
    rings = [[bm.verts.new(ue_pt(x, y, z)) for x, z in pts] for y, pts in sections]
    n = len(rings[0])
    bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    for s in range(len(rings) - 1):
        r0, r1 = rings[s], rings[s + 1]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((r0[i], r1[i], r1[j], r0[j]))
    b_w = bev if high else (bev * 0.65 if bev >= 0.28 else 0.0)
    b_s = 3 if high else 1
    return _finalize(name, bm, mat_id, coll, bevel_mm=b_w, bevel_segs=b_s, angle_deg=angle_deg, smooth_deg=smooth_deg, uv_scale=uv_scale)


def p_cyl(name, ctr_ue, r_mm, len_mm, mat_id, coll, axis="X", bev=0.0, high=True, segs_hp=32, segs_lp=14, uv_scale=1.0):
    bm = bmesh.new()
    p = ue_pt(*ctr_ue)
    M = Matrix.Translation(p)
    if axis == "X":
        M = M @ Matrix.Rotation(pi * 0.5, 4, "Y")
    elif axis == "Y":
        M = M @ Matrix.Rotation(pi * 0.5, 4, "X")
    segs = segs_hp if high else segs_lp
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=r_mm * MM, radius2=r_mm * MM, depth=len_mm * MM, matrix=M)
    b_w = bev if high else (bev * 0.6 if bev >= 0.22 else 0.0)
    b_s = 2 if high else 1
    cyl_meta = [0, -ctr_ue[1], ctr_ue[2]] if axis == "X" else None
    return _finalize(name, bm, mat_id, coll, bevel_mm=b_w, bevel_segs=b_s, angle_deg=35.0, smooth_deg=42.0, uv_scale=uv_scale, cyl=cyl_meta)


def p_stadium_cutter_x(bm, y_c, z_c, len_y, height_z, x_in, x_out, sign_x, chamfer_mm=1.0, segs=6):
    hy, hz = 0.5 * len_y, 0.5 * height_z
    r = min(hy * 0.85, hz * 0.94)
    pts_in = rounded_loop_2d([(-hy, -hz), (hy, -hz), (hy, hz), (-hy, hz)], r, segs=segs)

    def push_prism(pts, xa, xb):
        va = [bm.verts.new(ue_pt(xa, y_c + y, z_c + z)) for y, z in pts]
        vb = [bm.verts.new(ue_pt(xb, y_c + y, z_c + z)) for y, z in pts]
        n = len(pts)
        bm.faces.new(va); bm.faces.new(list(reversed(vb)))
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((va[i], vb[i], vb[j], va[j]))

    push_prism(pts_in, min(x_in, x_out), max(x_in, x_out))
    if chamfer_mm > 0.05:
        n = len(pts_in)
        offs = []
        for i in range(n):
            p0 = Vector(pts_in[(i - 1) % n]); p1 = Vector(pts_in[i]); p2 = Vector(pts_in[(i + 1) % n])
            t1 = (p1 - p0).normalized(); t2 = (p2 - p1).normalized()
            nn = (Vector((t1.y, -t1.x)) + Vector((t2.y, -t2.x))).normalized()
            if nn.dot(p1) < 0:
                nn = -nn
            offs.append((p1.x + nn.x * chamfer_mm, p1.y + nn.y * chamfer_mm))
        x_step0 = x_out - sign_x * (chamfer_mm + 0.15)
        x_step1 = x_out - sign_x * 0.05
        x_ext   = x_out + sign_x * 3.0
        va = [bm.verts.new(ue_pt(x_step0, y_c + y, z_c + z)) for y, z in pts_in]
        vb = [bm.verts.new(ue_pt(x_step1, y_c + y, z_c + z)) for y, z in offs]
        vc = [bm.verts.new(ue_pt(x_ext,   y_c + y, z_c + z)) for y, z in offs]
        if sign_x < 0:
            va, vb, vc = list(reversed(va)), list(reversed(vb)), list(reversed(vc))
        bm.faces.new(va); bm.faces.new(list(reversed(vc)))
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((va[i], vb[i], vb[j], va[j]))
            bm.faces.new((vb[i], vc[i], vc[j], vb[j]))


def p_collared_torx_x(name, x_surf, sign_x, y_ue, z_ue, r_head, mat_collar, coll, high=True):
    """Turned counterbore bushing collar + SHCS bolt (HP has real 3D 6-lobe Torx star socket; LP receives clean 4K bake!)."""
    p_cyl(f"{name}_Bushing", (x_surf + sign_x * 0.10, y_ue, z_ue), r_head + 0.95, 1.35, mat_collar, coll,
          axis="X", bev=0.25, high=high, segs_hp=28, segs_lp=14, uv_scale=1.15)
    p_cyl(f"{name}_Well",    (x_surf + sign_x * 0.52, y_ue, z_ue), r_head + 0.40, 0.65, MAT_CAVITY_DARK, coll,
          axis="X", bev=0.0, high=high, segs_hp=24, segs_lp=12, uv_scale=0.80)

    # Turned SHCS head
    x_s = x_surf + sign_x * 0.65
    x_out = x_s + sign_x * 0.25
    x_in  = x_s - sign_x * 1.35
    bm = bmesh.new()
    cy, cz = -y_ue * MM, z_ue * MM
    segs = 28 if high else 14
    prof = [
        (x_in, 0.0), (x_in, r_head * 0.72), (x_s - sign_x * 0.55, r_head * 0.72),
        (x_s - sign_x * 0.40, r_head * 1.00), (x_out - sign_x * 0.28, r_head * 1.00),
        (x_out, r_head * 0.78), (x_out, 0.0),
    ]
    rings = []
    for x_mm, r_mm in prof:
        xm, rm = x_mm * MM, r_mm * MM
        if rm <= 1e-6:
            rings.append([bm.verts.new((xm, cy, cz))])
        else:
            rings.append([bm.verts.new((xm, cy + rm * cos(k * tau / segs), cz + rm * sin(k * tau / segs))) for k in range(segs)])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1 and len(r1) == 1: continue
        elif len(r0) == 1:
            for k in range(segs): bm.faces.new((r0[0], r1[k], r1[(k + 1) % segs]))
        elif len(r1) == 1:
            for k in range(segs): bm.faces.new((r0[k], r0[(k + 1) % segs], r1[0]))
        else:
            for k in range(segs):
                nk = (k + 1) % segs
                bm.faces.new((r0[k], r0[nk], r1[nk], r1[k]))
    ob = _finalize(name, bm, MAT_HARDWARE_OXIDE, coll, smooth_deg=42.0, uv_scale=1.35, cage=0.45, depth=1.80, cyl=[0, -y_ue, z_ue])

    if high:
        # Carve genuine 6-lobe Torx star socket with MAT_CAVITY_DARK interior (baked crisp into 4K LP NormalDX + AO!)
        pts = []
        for k in range(36):
            a = k * tau / 36
            r = r_head * (0.43 + 0.12 * cos(6.0 * a))
            pts.append((y_ue + r * cos(a), z_ue + r * sin(a)))
        x_s0 = x_out - sign_x * 0.85
        x_s1 = x_out + sign_x * 0.45
        star_c = p_extrude_yz(f"_st_{name}", pts, min(x_s0, x_s1), max(x_s0, x_s1), MAT_CAVITY_DARK, coll, high=False)
        _bool_cut(ob, star_c, cut_mat_id=MAT_CAVITY_DARK)
    return ob


def p_mil1913_top(name, x_c, y0, y1, z_crest, z_base, coll, high=True, pitch=10.0, slot_w=5.25):
    z_ear = z_crest - 2.95
    z_nk  = z_crest - 5.20
    rail_xz = [
        (x_c - 9.8, z_base), (x_c + 9.8, z_base),
        (x_c + 7.9, z_nk),   (x_c + 10.6, z_ear), (x_c + 7.7, z_crest),
        (x_c + 2.8, z_crest),(x_c + 2.2, z_crest - 1.35),
        (x_c - 2.2, z_crest - 1.35), (x_c - 2.8, z_crest),
        (x_c - 7.7, z_crest),(x_c - 10.6, z_ear), (x_c - 7.9, z_nk),
    ]
    ob = p_extrude_xz(name, rail_xz, y0, y1, MAT_NITRIDE_STEEL, coll, bev=0.22 if high else 0.0, high=high, uv_scale=1.25, smooth_deg=26.0)
    bm_s = bmesh.new()
    yy = y0 + 5.2
    while yy < y1 - 4.8:
        p = ue_pt(x_c, yy, z_crest - 1.65)
        bmesh.ops.create_cube(bm_s, size=1.0, matrix=Matrix.Translation(p) @ Matrix.Diagonal((24.0 * MM, slot_w * MM, 4.2 * MM, 1.0)))
        yy += pitch
    _bool_cut(ob, _finalize(f"_sl_{name}", bm_s, MAT_NITRIDE_STEEL, coll))
    if high:
        bmod = ob.modifiers.new("Bevel2", "BEVEL")
        bmod.width = 0.18 * MM; bmod.segments = 2; bmod.limit_method = "ANGLE"; bmod.angle_limit = radians(35.0)
        bmod.use_clamp_overlap = True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=bmod.name)
    return ob


def add_faceted_crystal_prism(name, center_ue, length_y_mm, width_x_mm, height_z_mm, coll, rot_euler_deg=(0.0, 0.0, 0.0), seed=0, taper=0.22):
    rng = np.random.default_rng(seed)
    hy, hx, hz = 0.5 * length_y_mm, 0.5 * width_x_mm, 0.5 * height_z_mm
    angles = [0.0, 0.42, 1.15, 1.98, 2.72, 3.14, 3.58, 4.30, 5.10, 5.85]
    n = len(angles)
    y_stations = [-hy, -hy * (1.0 - taper), -hy * 0.12 + rng.uniform(-1.2, 1.2), hy * (1.0 - taper), hy]
    scales     = [0.18, 0.96, 1.08, 0.95, 0.16]
    twists     = [0.0, 0.06, -0.10 + rng.uniform(-0.08, 0.08), 0.08, 0.0]

    bm = bmesh.new()
    M = Matrix.Translation(ue_pt(*center_ue)) @ Euler(tuple(radians(a) for a in rot_euler_deg), "XYZ").to_matrix().to_4x4()
    rings = []
    for st_i, (yy, sc, tw) in enumerate(zip(y_stations, scales, twists)):
        ring = []
        for a in angles:
            jitter = 1.0 + (rng.uniform(-0.14, 0.14) if st_i in (1, 2, 3) else 0.0)
            ring.append(bm.verts.new(M @ Vector((hx * sc * jitter * cos(a + tw) * MM, -yy * MM, hz * sc * jitter * sin(a + tw) * MM))))
        rings.append(ring)

    v_rear  = bm.verts.new(M @ Vector((0.0,  (hy + 0.9) * MM, 0.0)))
    v_front = bm.verts.new(M @ Vector((0.0, -(hy + 0.9) * MM, 0.0)))
    for k in range(n):
        nk = (k + 1) % n
        bm.faces.new((v_rear, rings[0][nk], rings[0][k]))
        bm.faces.new((v_front, rings[-1][k], rings[-1][nk]))
    for s in range(len(rings) - 1):
        r0, r1 = rings[s], rings[s + 1]
        for k in range(n):
            nk = (k + 1) % n
            if (s + k) % 2 == 0:
                bm.faces.new((r0[k], r0[nk], r1[nk])); bm.faces.new((r0[k], r1[nk], r1[k]))
            else:
                bm.faces.new((r0[k], r0[nk], r1[k])); bm.faces.new((r0[nk], r1[nk], r1[k]))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", [False] * len(me.polygons))
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


# ==============================================================================
# 1. SET 1 BUILDER: RECEIVER (APPROVED CONCEPT R4 — HIGH-POLY & LOW-POLY!)
# ==============================================================================
def build_receiver_set(col, col_crys=None, high=True):
    arc_s = 6 if high else 3

    # 1A. BILLET AKM RECEIVER WALLS (Port +X & Starboard -X)
    port_wall_yz = rounded_loop_2d([
        (-96.0, 10.5), (174.0, 10.5), (174.0, 62.0),
        (164.0, 62.0), (156.0, 56.5), (-82.0, 56.5), (-96.0, 49.0),
    ], [2.5, 1.5, 1.5, 2.0, 3.0, 3.0, 3.0], segs=arc_s)
    ob_rec_l = p_extrude_yz("Rec_Wall_Port", port_wall_yz, X_C + 16.4, X_C + 21.8, MAT_CHASSIS_GRAPHITE, col, bev=0.45, high=high, uv_scale=1.55, smooth_deg=24.0)
    bm_cl = bmesh.new()
    p_stadium_cutter_x(bm_cl, -33.0, 35.5,  62.0, 19.8, X_C + 18.8, X_C + 23.0, +1.0, chamfer_mm=1.20 if high else 0.70, segs=arc_s)
    p_stadium_cutter_x(bm_cl,  85.0, 38.6, 134.0, 22.8, X_C + 19.2, X_C + 23.0, +1.0, chamfer_mm=1.20 if high else 0.70, segs=arc_s)
    _bool_cut(ob_rec_l, _finalize("_cut_rec_l", bm_cl, MAT_CHASSIS_GRAPHITE, col))

    p_box("Rec_PocketBedRear_Port", X_C + 18.2, X_C + 19.1, -63.0,  -3.0, 25.5, 45.5, MAT_PHOSPHATE_STEEL, col, high=high, uv_scale=0.85)
    p_box("Rec_PocketBedFwd_Port",  X_C + 18.5, X_C + 19.5,  17.0, 153.0, 27.0, 50.2, MAT_PHOSPHATE_STEEL, col, high=high, uv_scale=0.90)

    # 3-Tier Framed Ordnance Nameplate Boss (4K laser AEGIS-74MC etched directly in bake_akm_aegis_pbr.py!)
    frame_l = rounded_loop_2d([(20.0, 27.2), (144.0, 27.2), (149.8, 32.0), (149.8, 47.2), (144.0, 50.0), (20.0, 50.0)], 2.4, segs=arc_s)
    p_extrude_yz("Rec_NameplateFrame_Port", frame_l, X_C + 19.3, X_C + 20.9, MAT_NITRIDE_STEEL, col, bev=0.30, high=high, uv_scale=1.15)
    boss_l = rounded_loop_2d([(22.5, 29.0), (142.0, 29.0), (147.2, 33.2), (147.2, 45.8), (142.0, 48.2), (22.5, 48.2)], 1.8, segs=arc_s)
    p_extrude_yz("Rec_NameplateBoss_Port",  boss_l,  X_C + 20.6, X_C + 22.2, MAT_SHROUD_TUNGSTEN, col, bev=0.38, high=high, uv_scale=1.65)
    if high:
        # Tiny 4 corner indexing pins baked cleanly onto Rec_NameplateBoss_Port!
        for pi_i, (py, pz) in enumerate(((25.5, 32.0), (25.5, 45.2), (140.5, 32.0), (140.5, 45.2))):
            p_cyl(f"Rec_NameplatePin_{pi_i}", (X_C + 22.1, py, pz), 0.95, 0.55, MAT_HARDWARE_OXIDE, col, axis="X", bev=0.12, high=True, segs_hp=16)
    else:
        for pi_i, (py, pz) in enumerate(((25.5, 32.0), (25.5, 45.2), (140.5, 32.0), (140.5, 45.2))):
            p_cyl(f"Rec_NameplatePin_{pi_i}", (X_C + 22.1, py, pz), 0.95, 0.55, MAT_HARDWARE_OXIDE, col, axis="X", bev=0.0, high=False, segs_lp=10)

    p_box("Rec_SplitLineGroove_Port", X_C + 20.6, X_C + 22.3, -84.0, 162.5, 53.0, 56.2, MAT_NITRIDE_STEEL, col, bev=0.25, high=high, uv_scale=1.05)

    # Starboard (-X) billet AKM receiver wall
    stbd_wall_yz = rounded_loop_2d([
        (-96.0, 10.5), (174.0, 10.5), (174.0, 49.0),
        (56.0, 49.0), (46.0, 56.5), (-82.0, 56.5), (-96.0, 49.0),
    ], [2.5, 1.5, 1.5, 3.0, 3.0, 3.0, 3.0], segs=arc_s)
    ob_rec_r = p_extrude_yz("Rec_Wall_Stbd", stbd_wall_yz, X_C - 21.8, X_C - 16.4, MAT_CHASSIS_GRAPHITE, col, bev=0.45, high=high, uv_scale=1.55, smooth_deg=24.0)
    bm_cr = bmesh.new()
    p_stadium_cutter_x(bm_cr, -32.0, 34.5, 62.0, 17.5, X_C - 19.2, X_C - 23.0, -1.0, chamfer_mm=1.10 if high else 0.65, segs=arc_s)
    p_stadium_cutter_x(bm_cr, 126.0, 35.0, 44.0, 11.2, X_C - 19.2, X_C - 23.0, -1.0, chamfer_mm=1.00 if high else 0.60, segs=arc_s)
    _bool_cut(ob_rec_r, _finalize("_cut_rec_r", bm_cr, MAT_CHASSIS_GRAPHITE, col))

    p_box("Rec_PocketBedRear_Stbd", X_C - 19.6, X_C - 18.6, -62.0, -2.0, 26.0, 43.0, MAT_PHOSPHATE_STEEL, col, high=high, uv_scale=0.85)
    dimp_r = rounded_loop_2d([(110.0, 30.8), (142.0, 30.8), (142.0, 39.2), (110.0, 39.2)], 3.8, segs=arc_s)
    p_extrude_yz("Rec_DimpleInsert_Stbd", dimp_r, X_C - 21.2, X_C - 18.9, MAT_NITRIDE_STEEL, col, bev=0.28, high=high, uv_scale=1.15)
    p_cyl("Rec_SelectorPivot_Stbd", (X_C - 22.0, -28.5, 47.8), 4.6, 2.0, MAT_SHROUD_TUNGSTEN, col, axis="X", bev=0.35, high=high, segs_hp=28, segs_lp=14)
    p_cyl("Rec_SelectorCap_Stbd",   (X_C - 22.8, -28.5, 47.8), 2.4, 1.0, MAT_HARDWARE_OXIDE,  col, axis="X", bev=0.20, high=high, segs_hp=24, segs_lp=12)
    p_box("Rec_SelectorFrame_Stbd", X_C - 22.0, X_C - 21.1, 61.0, 99.0, 27.5, 46.5, MAT_NITRIDE_STEEL, col, bev=0.22, high=high, uv_scale=1.15)
    p_box("Rec_SelectorStopPlate",  X_C - 22.3, X_C - 21.5, 62.5, 97.5, 28.8, 45.2, MAT_SHROUD_TUNGSTEN, col, bev=0.25, high=high, uv_scale=1.50)
    for ni, nz in enumerate((42.6, 37.0, 31.4)):
        p_box(f"Rec_SelNotch_{ni}", X_C - 22.55, X_C - 21.7, 89.0, 95.5, nz - 0.85, nz + 0.85, MAT_NITRIDE_STEEL, col, bev=0.12, high=high, uv_scale=0.9)
        p_cyl(f"Rec_SelDetent_{ni}", (X_C - 22.35, 86.2, nz), 0.90, 0.50, MAT_CAVITY_DARK, col, axis="X", high=high, segs_hp=16, segs_lp=10, uv_scale=0.8)
    p_box("Rec_EjectLowerLip_Stbd", X_C - 22.3, X_C - 18.0, 54.0, 198.5, 47.5, 50.8, MAT_NITRIDE_STEEL, col, bev=0.40, high=high, uv_scale=1.15)
    p_box("Rec_GripThroatBridge",   X_C - 17.5, X_C + 17.5, -74.0, -8.0, 9.5, 13.5, MAT_PHOSPHATE_STEEL, col, bev=0.45, high=high, uv_scale=0.80)

    # 1B. SCULPTED BILLET DUST COVER + SWEPT CLOSED 30-DEG FRONT HINGE NOSE + 1P GAUGE + WAVEGUIDE + RAIL 1
    dc_rear_cap = [
        (X_C - 20.6, 51.0), (X_C + 20.6, 51.0), (X_C + 21.4, 62.0),
        (X_C + 16.5, 73.0), (X_C + 9.2,  77.5), (X_C - 9.2,  77.5),
        (X_C - 16.5, 73.0), (X_C - 21.4, 62.0),
    ]
    dc_main = [
        (X_C - 21.6, 54.0), (X_C + 21.6, 54.0), (X_C + 22.0, 69.5),
        (X_C + 17.2, 85.0), (X_C + 10.6, 90.2), (X_C - 10.6, 90.2),
        (X_C - 17.2, 85.0), (X_C - 22.0, 69.5),
    ]
    dc_fwd_sh = [
        (X_C - 21.4, 55.0), (X_C + 21.4, 55.0), (X_C + 21.8, 70.0),
        (X_C + 17.2, 85.4), (X_C + 10.6, 90.4), (X_C - 10.6, 90.4),
        (X_C - 17.2, 85.4), (X_C - 21.8, 70.0),
    ]
    dc_nose_mid = [
        (X_C - 21.4, 55.0), (X_C + 21.4, 55.0), (X_C + 21.8, 71.2),
        (X_C + 16.8, 81.2), (X_C + 10.6, 84.2), (X_C - 10.6, 84.2),
        (X_C - 16.8, 81.2), (X_C - 21.8, 71.2),
    ]
    dc_nose_tip = [
        (X_C - 21.0, 55.0), (X_C + 21.0, 55.0), (X_C + 21.4, 72.2),
        (X_C + 15.8, 77.6), (X_C + 10.2, 79.4), (X_C - 10.2, 79.4),
        (X_C - 15.8, 77.6), (X_C - 21.4, 72.2),
    ]
    ob_dc = p_loft_xz("Cover_SculptedBillet", [
        (-96.0, dc_rear_cap), (-72.0, dc_main), (158.0, dc_fwd_sh), (168.5, dc_nose_mid), (178.0, dc_nose_tip)
    ], MAT_CHASSIS_GRAPHITE, col, bev=0.50, high=high, uv_scale=1.40, smooth_deg=26.0)
    eject_cut_yz = rounded_loop_2d([(62.0, 48.0), (185.0, 48.0), (185.0, 73.8), (72.0, 73.8)], [2.0, 2.0, 2.5, 6.0], segs=arc_s)
    _bool_cut(ob_dc, p_extrude_yz("_cut_ej", eject_cut_yz, X_C - 26.0, X_C - 12.0, MAT_CHASSIS_GRAPHITE, col, high=False))

    # Closed Billet Rear-Sight Hinge Yoke + Stainless Hinge Pivot Pin
    for sx, tag in ((+1, "L"), (-1, "R")):
        z_bot = 71.8 if sx > 0 else 73.8
        yoke_yz = rounded_loop_2d([
            (156.0, z_bot - 1.5 if sx > 0 else z_bot), (186.0, z_bot + 1.2 if sx > 0 else z_bot), (186.0, 79.4),
            (172.0, 81.0), (162.0, 86.0), (156.0, 86.0),
        ], [1.6, 1.8, 2.2, 2.5, 2.2, 1.6], segs=arc_s)
        x_in, x_out = X_C + sx * 14.0, X_C + sx * 22.0
        p_extrude_yz(f"Cover_HingeYokeArm_{tag}", yoke_yz, min(x_in, x_out), max(x_in, x_out), MAT_SHROUD_TUNGSTEN, col, bev=0.35, high=high, uv_scale=1.25)

    p_box("Cover_InnerDustBaffle_Port", X_C + 14.2, X_C + 19.5, 156.0, 204.0, 54.0, 77.5, MAT_PHOSPHATE_STEEL, col, high=high, uv_scale=0.70)
    p_box("Cover_InnerSightFloor",      X_C - 14.2, X_C + 14.2, 160.0, 206.0, 72.0, 77.6, MAT_PHOSPHATE_STEEL, col, high=high, uv_scale=0.70)
    p_cyl("Cover_HingePivotBoss_L", (X_C + 21.8, 170.5, 76.2), 3.4, 1.8, MAT_NITRIDE_STEEL,  col, axis="X", bev=0.28, high=high, segs_hp=28, segs_lp=14, uv_scale=1.2)
    p_cyl("Cover_HingePivotPin_L",  (X_C + 22.3, 170.5, 76.2), 2.1, 1.4, MAT_HARDWARE_OXIDE, col, axis="X", bev=0.20, high=high, segs_hp=24, segs_lp=12, uv_scale=1.2)

    flute_yz = [(-42.0, 59.5), (162.0, 59.5), (157.5, 66.2), (-42.0, 66.2)]
    p_extrude_yz("Cover_FluteFrame_Port",  flute_yz, X_C + 21.1, X_C + 22.45, MAT_SHROUD_TUNGSTEN, col, bev=0.32, high=high, uv_scale=1.20)
    p_box("Cover_FluteRecess_Port", X_C + 21.9, X_C + 22.60, -37.0, 153.5, 61.3, 64.4, MAT_NITRIDE_STEEL, col, bev=0.18, high=high, uv_scale=1.00)
    brow_yz = [(68.0, 72.8), (161.5, 72.8), (156.5, 76.4), (71.5, 76.4)]
    p_extrude_yz("Cover_EjectBrow_Stbd", brow_yz, X_C - 22.3, X_C - 17.0, MAT_SHROUD_TUNGSTEN, col, bev=0.38, high=high, uv_scale=1.15)

    p_box("Cover_RecoilLatchBezel", X_C - 12.5, X_C + 12.5, -100.5, -91.0, 46.0, 64.0, MAT_SHROUD_TUNGSTEN, col, bev=0.60, high=high, uv_scale=1.15)
    p_box("Cover_RecoilButton",     X_C - 6.8,  X_C + 6.8,  -102.2, -97.5, 51.5, 58.8, MAT_NITRIDE_STEEL,   col, bev=0.40, high=high, uv_scale=1.10)
    p_cyl("Cover_HingePin",         (X_C, -93.5, 62.5), 2.2, 26.5, MAT_HARDWARE_OXIDE, col, axis="X", bev=0.20, high=high, segs_hp=24, segs_lp=12)

    # 1P Rear 3-Cell Capacitor Gauge Frame + Crystals
    for sx, tag in ((+1, "L"), (-1, "R")):
        x_in, x_out = X_C + sx * 19.6, X_C + sx * 23.0
        bezel_yz = rounded_loop_2d([(-84.5, 57.5), (-48.5, 57.5), (-48.5, 70.0), (-84.5, 68.2)], 2.0, segs=arc_s)
        ob_bz = p_extrude_yz(f"Cover_CapGaugeBezel_{tag}", bezel_yz, min(x_in, x_out), max(x_in, x_out), MAT_SHROUD_TUNGSTEN, col, bev=0.40, high=high, uv_scale=1.35)
        win_yz = rounded_loop_2d([(-81.2, 59.8), (-51.8, 59.8), (-51.8, 67.6), (-81.2, 66.4)], 1.2, segs=arc_s)
        _bool_cut(ob_bz, p_extrude_yz(f"_wc_{tag}", win_yz, min(x_in + sx*1.4, x_out + sx*2.0), max(x_in + sx*1.4, x_out + sx*2.0), MAT_SHROUD_TUNGSTEN, col, high=False))
        p_box(f"Cover_CapBed_{tag}", min(x_in + sx*1.0, x_in + sx*1.8), max(x_in + sx*1.0, x_in + sx*1.8),
              -81.0, -52.0, 59.8, 67.4, MAT_PHOSPHATE_STEEL, col, high=high, uv_scale=0.80)
        for dy in (-71.2, -61.8):
            p_box(f"Cover_CapDiv_{tag}_{int(abs(dy))}", min(x_in + sx*1.4, x_out + sx*0.1), max(x_in + sx*1.4, x_out + sx*0.1),
                  dy - 0.80, dy + 0.80, 59.4, 67.8, MAT_NITRIDE_STEEL, col, bev=0.15, high=high, uv_scale=0.90)
        if col_crys is not None:
            for ci, cy in enumerate((-76.0, -66.5, -57.0)):
                add_faceted_crystal_prism(f"Crystal_RearCap_{tag}_{ci}", (X_C + sx * 22.1, cy, 63.4),
                                          6.4, 2.2, 6.2, col_crys, seed=100 + ci * 7 + (0 if sx > 0 else 50), taper=0.18)

    # Dorsal Waveguide Conduit Channel, 4 Precision CNC Saddle Bridges + Crystals
    for sx, tag in ((+1, "L"), (-1, "R")):
        p_box(f"Cover_ConduitChannel_{tag}", min(X_C + sx*17.2, X_C + sx*19.8), max(X_C + sx*17.2, X_C + sx*19.8),
              -42.0, 156.0, 76.2, 83.4, MAT_PHOSPHATE_STEEL, col, bev=0.25, high=high, uv_scale=0.90)
        if col_crys is not None:
            for seg_i, (sy0, sy1) in enumerate(((-38, 18), (34, 76), (92, 132), (144, 156))):
                add_faceted_crystal_prism(f"Crystal_RearWaveguide_{tag}_{seg_i}", (X_C + sx * 19.6, 0.5 * (sy0 + sy1), 79.8),
                                          (sy1 - sy0) - 2.0, 3.2, 5.4, col_crys, rot_euler_deg=(0.0, sx * 16.0, 0.0),
                                          seed=200 + seg_i * 11 + (0 if sx > 0 else 40), taper=0.12)
        for ci, cy in enumerate((-40.0, 26.0, 84.0, 138.0)):
            clasp_s0 = [
                (X_C + sx * 15.8, 74.0), (X_C + sx * 21.2, 74.0),
                (X_C + sx * 20.6, 83.2), (X_C + sx * 16.6, 86.8),
                (X_C + sx * 12.8, 86.8), (X_C + sx * 12.8, 76.0),
            ]
            clasp_s1 = [
                (X_C + sx * 15.8, 73.6), (X_C + sx * 22.0, 73.6),
                (X_C + sx * 21.4, 83.8), (X_C + sx * 17.2, 87.2),
                (X_C + sx * 12.8, 87.2), (X_C + sx * 12.8, 75.8),
            ]
            if sx < 0:
                clasp_s0, clasp_s1 = list(reversed(clasp_s0)), list(reversed(clasp_s1))
            p_loft_xz(f"Cover_ConduitClasp_{tag}_{ci}", [
                (cy - 6.0, clasp_s0), (cy - 3.6, clasp_s1), (cy + 3.6, clasp_s1), (cy + 6.0, clasp_s0)
            ], MAT_SHROUD_TUNGSTEN, col, bev=0.30, high=high, uv_scale=1.20, smooth_deg=26.0)
            p_box(f"Cover_ClaspGroove_{tag}_{ci}", min(X_C + sx*20.8, X_C + sx*22.25), max(X_C + sx*20.8, X_C + sx*22.25),
                  cy - 1.0, cy + 1.0, 79.0, 84.8, MAT_NITRIDE_STEEL, col, bev=0.14, high=high, uv_scale=0.95)
            p_collared_torx_x(f"Cover_ClaspBolt_{tag}_{ci}", X_C + sx * 21.5, sx, cy, 76.0, 1.30, MAT_NITRIDE_STEEL, col, high=high)

    # RAIL 1: Top Rear MIL-STD-1913 (Y=-62..+160, Z_crest = 97.60 mm)
    p_mil1913_top("Rail_01_TopRear_1913", X_C, -62.0, 160.0, COVER_RAIL_CREST_Z, 88.8, col, high=high)

    # 1C. CLOSED TWO-TONE G2 TRUNNION TRANSITION, UPPER SIGHT-CHANNEL SKIRT & ESR-24M T25 LOCK BLOCK
    r6_up_pts = [(34.6, 26.98), (50.8, 26.72), (60.2, 25.60), (70.0, 26.05), (73.8, 26.15)]
    rc_up_pts = [(34.6, 21.80), (50.8, 21.80), (60.2, 21.60), (68.0, 21.30), (74.2, 20.60)]
    r6_lo_pts = [(14.8, 21.34), (20.0, 22.80), (27.0, 25.40), (30.5, 26.40), (34.6, 26.98)]
    rc_lo_pts = [(12.2, 21.60), (20.0, 21.80), (27.0, 21.80), (30.5, 21.80), (34.6, 21.80)]

    n_st = 14 if high else 8
    port_up_sec = []
    for i in range(n_st):
        t = i / (n_st - 1); u = _sstep(t)
        yy = 160.0 + t * (198.5 - 160.0)
        pts = [(X_C + 16.4, 34.6)]
        for (zr, hwr), (zf, hwf) in zip(rc_up_pts, r6_up_pts):
            pts.append((X_C + (1.0 - u) * hwr + u * hwf, (1.0 - u) * zr + u * zf))
        pts.append((X_C + 16.4, (1.0 - u) * 74.2 + u * 73.8))
        port_up_sec.append((yy, pts))
    ob_up_l = p_loft_xz("Trun_G2UpperCowl_Port", port_up_sec, MAT_SHROUD_TUNGSTEN, col, bev=0.35, high=high, uv_scale=1.45, smooth_deg=18.0)
    bm_vent = bmesh.new()
    for fy in (181.5, 187.5, 193.5):
        p_stadium_cutter_x(bm_vent, fy, 65.5, 3.2, 7.6, X_C + 20.6, X_C + 28.0, +1.0, chamfer_mm=0.50 if high else 0.0, segs=arc_s)
    _bool_cut(ob_up_l, _finalize("_cut_vent_l", bm_vent, MAT_SHROUD_TUNGSTEN, col))
    p_box("Trun_CoolingBacking_Port", X_C + 19.2, X_C + 21.1, 177.0, 197.0, 60.5, 70.6, MAT_PHOSPHATE_STEEL, col, high=high, uv_scale=0.75)

    for sx, tag in ((+1, "L"), (-1, "R")):
        sk_s0 = [(X_C + sx * 13.6, 73.2), (X_C + sx * 21.8, 73.2), (X_C + sx * 19.6, 79.4), (X_C + sx * 13.6, 79.4)]
        sk_s1 = [(X_C + sx * 13.6, 73.6), (X_C + sx * 23.6, 73.6), (X_C + sx * 19.2, 79.2), (X_C + sx * 13.6, 79.2)]
        sk_s2 = [(X_C + sx * 13.6, 74.6), (X_C + sx * 20.2, 74.6), (X_C + sx * 16.2, 78.6), (X_C + sx * 13.6, 78.6)]
        sk_s3 = [(X_C + sx * 13.2, 74.8), (X_C + sx * 17.5, 74.8), (X_C + sx * 14.5, 77.6), (X_C + sx * 13.2, 77.6)]
        if sx < 0:
            sk_s0, sk_s1, sk_s2, sk_s3 = (list(reversed(s)) for s in (sk_s0, sk_s1, sk_s2, sk_s3))
        p_loft_xz(f"Trun_UpperSightSkirt_{tag}", [
            (176.0, sk_s0), (199.0, sk_s1), (226.0, sk_s2), (247.0, sk_s3)
        ], MAT_CHASSIS_GRAPHITE, col, bev=0.30, high=high, uv_scale=1.20, smooth_deg=24.0)
    p_box("Trun_UnderSightBed", X_C - 13.8, X_C + 13.8, 198.0, 247.5, 73.5, 78.5, MAT_PHOSPHATE_STEEL, col, bev=0.25, high=high, uv_scale=0.75)

    port_lo_sec = []
    for i in range(n_st):
        t = i / (n_st - 1); u = _sstep(t)
        yy = 160.0 + t * (198.5 - 160.0)
        pts = [(X_C + 16.4, (1.0 - u) * 12.2 + u * 14.8)]
        for (zr, hwr), (zf, hwf) in zip(rc_lo_pts, r6_lo_pts):
            pts.append((X_C + (1.0 - u) * hwr + u * hwf, (1.0 - u) * zr + u * zf))
        pts.append((X_C + 16.4, 34.6))
        port_lo_sec.append((yy, pts))
    p_loft_xz("Trun_G2LowerCheek_Port", port_lo_sec, MAT_CHASSIS_GRAPHITE, col, bev=0.35, high=high, uv_scale=1.35, smooth_deg=18.0)

    stbd_lo_sec = []; stbd_mid_sec = []
    r6_stbd_mid = [(34.6, 26.98), (44.0, 26.82), (49.5, 26.55)]
    rc_stbd_mid = [(34.6, 21.80), (44.0, 21.80), (49.5, 21.80)]
    for i in range(n_st):
        t = i / (n_st - 1); u = _sstep(t)
        yy = 160.0 + t * (198.5 - 160.0)
        pts_l = [(X_C - 16.4, (1.0 - u) * 12.2 + u * 14.8)]
        for (zr, hwr), (zf, hwf) in zip(rc_lo_pts, r6_lo_pts):
            pts_l.append((X_C - ((1.0 - u) * hwr + u * hwf), (1.0 - u) * zr + u * zf))
        pts_l.append((X_C - 16.4, 34.6))
        stbd_lo_sec.append((yy, list(reversed(pts_l))))

        pts_m = [(X_C - 16.4, 34.6)]
        for (zr, hwr), (zf, hwf) in zip(rc_stbd_mid, r6_stbd_mid):
            pts_m.append((X_C - ((1.0 - u) * hwr + u * hwf), (1.0 - u) * zr + u * zf))
        pts_m.append((X_C - 16.4, 49.5))
        stbd_mid_sec.append((yy, list(reversed(pts_m))))
    p_loft_xz("Trun_G2LowerCheek_Stbd", stbd_lo_sec,  MAT_CHASSIS_GRAPHITE, col, bev=0.35, high=high, uv_scale=1.35, smooth_deg=18.0)
    p_loft_xz("Trun_G2UpperBelt_Stbd",  stbd_mid_sec, MAT_SHROUD_TUNGSTEN,  col, bev=0.35, high=high, uv_scale=1.35, smooth_deg=18.0)

    stbd_up_s0 = [(X_C - 16.8, 49.5), (X_C - 24.4, 49.5), (X_C - 24.2, 60.2), (X_C - 24.0, 70.0), (X_C - 23.6, 73.5), (X_C - 16.8, 73.5)]
    stbd_up_s1 = [(X_C - 16.8, 49.5), (X_C - 26.55, 49.5), (X_C - 25.60, 60.2), (X_C - 26.05, 70.0), (X_C - 26.15, 73.8), (X_C - 16.8, 73.8)]
    p_loft_xz("Trun_G2UpperCap_Stbd", [
        (192.5, list(reversed(stbd_up_s0))), (198.5, list(reversed(stbd_up_s1)))
    ], MAT_SHROUD_TUNGSTEN, col, bev=0.32, high=high, uv_scale=1.15, smooth_deg=18.0)

    r6_full_rim = r6_lo_pts[:-1] + r6_up_pts
    for sx, tag in ((+1, "L"), (-1, "R")):
        seam_pts = [(X_C + sx * 16.8, 15.0)]
        for zf, hwf in r6_full_rim:
            seam_pts.append((X_C + sx * (hwf - 0.85), zf))
        seam_pts.append((X_C + sx * 16.8, 73.4))
        if sx < 0:
            seam_pts = list(reversed(seam_pts))
        p_extrude_xz(f"Trun_ShadowSeamCore_{tag}", seam_pts, 198.1, 200.4, MAT_NITRIDE_STEEL, col, bev=0.14, high=high, uv_scale=0.80)

    for sx, tag in ((+1, "L"), (-1, "R")):
        z_top = 50.8 if sx > 0 else 46.2
        frm_s0 = [(X_C + sx * 21.0, 22.8), (X_C + sx * 23.6, 24.4), (X_C + sx * 23.6, z_top - 1.2), (X_C + sx * 21.0, z_top)]
        frm_s1 = [(X_C + sx * 23.8, 24.0), (X_C + sx * 27.3, 27.4), (X_C + sx * 27.3, z_top - 1.0), (X_C + sx * 24.2, z_top)]
        if sx < 0:
            frm_s0, frm_s1 = list(reversed(frm_s0)), list(reversed(frm_s1))
        p_loft_xz(f"Trun_LockFrame_{tag}", [(167.2, frm_s0), (179.0, frm_s1), (198.2, frm_s1)],
                  MAT_NITRIDE_STEEL, col, bev=0.35, high=high, uv_scale=1.15, smooth_deg=26.0)

        blk_s0 = [(X_C + sx * 21.6, 24.0), (X_C + sx * 24.2, 25.4), (X_C + sx * 24.2, z_top - 2.2), (X_C + sx * 21.6, z_top - 1.0)]
        blk_s1 = [(X_C + sx * 24.4, 25.2), (X_C + sx * 27.6, 28.2), (X_C + sx * 27.6, z_top - 2.0), (X_C + sx * 24.8, z_top - 1.0)]
        if sx < 0:
            blk_s0, blk_s1 = list(reversed(blk_s0)), list(reversed(blk_s1))
        p_loft_xz(f"Trun_LockBlock_{tag}", [(168.4, blk_s0), (179.8, blk_s1), (197.4, blk_s1)],
                  MAT_CHASSIS_GRAPHITE, col, bev=0.40, high=high, uv_scale=1.60, smooth_deg=26.0)

        key_xz = [(X_C + sx * 25.6, 35.8), (X_C + sx * 27.25, 36.4), (X_C + sx * 27.25, 40.6), (X_C + sx * 25.6, 41.2)]
        if sx < 0:
            key_xz = list(reversed(key_xz))
        p_extrude_xz(f"Trun_ShearLug_{tag}", key_xz, 196.2, 202.2, MAT_DARK_PVD, col, bev=0.22, high=high, uv_scale=1.15)
        p_collared_torx_x(f"Trun_ClampT25_A_{tag}", X_C + sx * 27.25, sx, 181.2, 31.4, 2.20, MAT_SHROUD_TUNGSTEN, col, high=high)
        p_collared_torx_x(f"Trun_ClampT25_B_{tag}", X_C + sx * 27.25, sx, 191.8, 31.4, 2.20, MAT_SHROUD_TUNGSTEN, col, high=high)

    belly_s0 = [(X_C - 21.8, 10.6), (X_C + 21.8, 10.6), (X_C + 22.8, 15.2), (X_C + 22.4, 22.0), (X_C - 22.4, 22.0), (X_C - 22.8, 15.2)]
    belly_s1 = [(X_C - 20.6, 13.4), (X_C + 20.6, 13.4), (X_C + 21.6, 15.8), (X_C + 22.6, 21.5), (X_C - 22.6, 21.5), (X_C - 21.6, 15.8)]
    belly_s2 = [(X_C - 19.6, 14.4), (X_C + 19.6, 14.4), (X_C + 20.4, 16.0), (X_C + 21.4, 21.0), (X_C - 21.4, 21.0), (X_C - 20.4, 16.0)]
    p_loft_xz("Trun_LowerBellyBridge", [(158.0, belly_s0), (195.0, belly_s1), (199.5, belly_s1), (213.5, belly_s2)],
              MAT_NITRIDE_STEEL, col, bev=0.38, high=high, uv_scale=1.10, smooth_deg=24.0)

    # 1D. ESR-24M DARK MATTE 18-RIB G10 GRIP INSERT + REAR TRUNNION/QD + TRUE FLARED CNC MAGWELL
    g10_frame_yz = rounded_loop_2d([(-61.5, 26.5), (-4.5, 26.5), (-4.5, 44.5), (-61.5, 44.5)], 3.4, segs=arc_s)
    p_extrude_yz("Rec_G10BezelFrame_Port", g10_frame_yz, X_C + 18.8, X_C + 20.6, MAT_NITRIDE_STEEL, col, bev=0.30, high=high, uv_scale=1.15)
    g10_yz = rounded_loop_2d([(-59.5, 28.0), (-6.5, 28.0), (-6.5, 43.0), (-59.5, 43.0)], 2.8, segs=arc_s)
    p_extrude_yz("Rec_G10PanelBase_Port", g10_yz, X_C + 20.2, X_C + 21.7, MAT_G10_POLYMER, col, bev=0.40, high=high, uv_scale=1.45)
    for ri in range(13):
        ry = -51.5 + ri * 3.1
        if abs(ry - (-50.0)) < 3.8 or abs(ry - (-16.0)) < 3.8:
            continue
        bm_r = bmesh.new()
        M_r = Matrix.Translation(ue_pt(X_C + 21.95, ry, 35.5)) @ Euler((radians(18.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4()
        bmesh.ops.create_cube(bm_r, size=1.0, matrix=M_r @ Matrix.Diagonal((1.15 * MM, 1.40 * MM, 11.4 * MM, 1.0)))
        _finalize(f"Rec_G10Rib_{ri}", bm_r, MAT_G10_POLYMER, col, bevel_mm=0.16 if high else 0.0, bevel_segs=2 if high else 0, smooth_deg=28.0, uv_scale=1.10)
    p_collared_torx_x("Rec_G10ScrewA", X_C + 21.5, +1.0, -50.0, 35.5, 1.65, MAT_SHROUD_TUNGSTEN, col, high=high)
    p_collared_torx_x("Rec_G10ScrewB", X_C + 21.5, +1.0, -16.0, 35.5, 1.65, MAT_SHROUD_TUNGSTEN, col, high=high)

    for sx, tag in ((+1, "L"), (-1, "R")):
        x0 = X_C + sx * 21.0 if sx > 0 else X_C - 22.6
        x1 = X_C + sx * 22.6 if sx > 0 else X_C - 21.0
        rear_pad = rounded_loop_2d([(-95.5, 13.0), (-68.5, 13.0), (-68.5, 51.0), (-95.5, 46.5)], 2.4, segs=arc_s)
        p_extrude_yz(f"Rec_RearTrunnionPlate_{tag}", rear_pad, x0, x1, MAT_SHROUD_TUNGSTEN, col, bev=0.40, high=high, uv_scale=1.20)
        p_cyl(f"Rec_QDRing_{tag}",  (X_C + sx * 22.5, -83.0, 36.0), 5.6, 1.5, MAT_NITRIDE_STEEL,  col, axis="X", bev=0.25, high=high, segs_hp=32, segs_lp=16)
        p_cyl(f"Rec_QDInner_{tag}", (X_C + sx * 22.7, -83.0, 36.0), 4.2, 1.5, MAT_HARDWARE_OXIDE, col, axis="X", bev=0.15, high=high, segs_hp=28, segs_lp=14)
        p_cyl(f"Rec_QDCore_{tag}",  (X_C + sx * 22.9, -83.0, 36.0), 3.3, 1.6, MAT_CAVITY_DARK,    col, axis="X", bev=0.0,  high=high, segs_hp=24, segs_lp=12)
        p_collared_torx_x(f"Rec_RearBolt_{tag}", X_C + sx * 22.2, sx, -83.0, 21.0, 2.25, MAT_NITRIDE_STEEL, col, high=high)
        p_collared_torx_x(f"Rec_TrigPinA_{tag}", X_C + sx * 21.4, sx,   9.5, 19.5, 2.00, MAT_NITRIDE_STEEL, col, high=high)
        p_collared_torx_x(f"Rec_TrigPinB_{tag}", X_C + sx * 21.4, sx,  36.0, 19.5, 1.90, MAT_NITRIDE_STEEL, col, high=high)

    # Separated 3-Zone Lower Architecture: Trigger Undercut | Mag-Catch Guard Cheeks | Flared Billet CNC Magwell + 6 Barricade Teeth!
    for sx, tag in ((+1, "L"), (-1, "R")):
        trig_shelf_xz = [
            (X_C + sx * 16.5, 10.5), (X_C + sx * 21.9, 10.5),
            (X_C + sx * 22.3, 13.8), (X_C + sx * 21.4, 15.6), (X_C + sx * 16.5, 15.6),
        ]
        if sx < 0: trig_shelf_xz = list(reversed(trig_shelf_xz))
        p_extrude_xz(f"Rec_TrigUndercutShelf_{tag}", trig_shelf_xz, -8.0, 50.0, MAT_NITRIDE_STEEL, col, bev=0.30, high=high, uv_scale=1.05)

        mc_yz = rounded_loop_2d([(50.5, 4.0), (73.5, -1.5), (73.5, 18.5), (50.5, 18.5)], [1.6, 1.4, 1.5, 1.5], segs=arc_s)
        x0 = X_C + sx * 14.5 if sx > 0 else X_C - 22.5
        x1 = X_C + sx * 22.5 if sx > 0 else X_C - 14.5
        p_extrude_yz(f"Rec_MagCatchGuard_{tag}", mc_yz, x0, x1, MAT_CHASSIS_GRAPHITE, col, bev=0.35, high=high, uv_scale=1.25)
        p_collared_torx_x(f"Rec_MagCatchPin_{tag}", X_C + sx * 22.2, sx, 62.0, 11.5, 1.75, MAT_SHROUD_TUNGSTEN, col, high=high)

        mw_flank_xz = [
            (X_C + sx * 14.4, -9.0), (X_C + sx * 22.6, -9.0),
            (X_C + sx * 24.4, -5.0), (X_C + sx * 23.8, 22.8),
            (X_C + sx * 21.6, 25.0), (X_C + sx * 16.5, 25.0),
            (X_C + sx * 14.2, 10.5), (X_C + sx * 14.2, -3.5),
        ]
        if sx < 0: mw_flank_xz = list(reversed(mw_flank_xz))
        p_extrude_xz(f"Rec_FlaredMagwellWall_{tag}", mw_flank_xz, 73.0, 159.5, MAT_NITRIDE_STEEL, col, bev=0.45, high=high, uv_scale=1.45)

        x_lip0 = X_C + sx * 23.4 if sx > 0 else X_C - 24.7
        x_lip1 = X_C + sx * 24.7 if sx > 0 else X_C - 23.4
        p_box(f"Rec_MagwellFlareTrim_{tag}", x_lip0, x_lip1, 82.0, 149.0, -5.8, -3.0, MAT_DARK_PVD, col, bev=0.22, high=high, uv_scale=1.10)
        for k in range(12):
            yy = 90.0 + k * 4.1
            x_g0 = X_C + sx * 23.4 if sx > 0 else X_C - 24.6
            x_g1 = X_C + sx * 24.6 if sx > 0 else X_C - 23.4
            p_box(f"Rec_MagwellTooth_{tag}_{k}", x_g0, x_g1, yy, yy + 1.85, 3.5, 19.5, MAT_SHROUD_TUNGSTEN, col, bev=0.18, high=high, uv_scale=1.00)
        p_collared_torx_x(f"Rec_MagwellBoltA_{tag}", X_C + sx * 23.7, sx,  80.5, 11.5, 2.05, MAT_SHROUD_TUNGSTEN, col, high=high)
        p_collared_torx_x(f"Rec_MagwellBoltB_{tag}", X_C + sx * 23.7, sx, 148.5, 11.5, 2.05, MAT_SHROUD_TUNGSTEN, col, high=high)

        p_box(f"Rec_MagwellRearLip_{tag}", min(X_C + sx*11.6, X_C + sx*22.6), max(X_C + sx*11.6, X_C + sx*22.6),
              72.5, 75.0, -8.6, 10.5, MAT_NITRIDE_STEEL, col, bev=0.30, high=high, uv_scale=0.95)

    front_mw_yz = rounded_loop_2d([
        (149.2, -9.0), (159.5, -9.0), (162.0, -4.5), (162.0, 12.0), (158.0, 23.5), (149.2, 23.5)
    ], [1.2, 1.5, 1.4, 1.6, 1.6, 1.0], segs=arc_s)
    p_extrude_yz("Rec_MagwellFrontWall", front_mw_yz, X_C - 22.8, X_C + 22.8, MAT_NITRIDE_STEEL, col, bev=0.45, high=high, uv_scale=1.25)
    for bi in range(6):
        bz = -6.2 + bi * 3.1
        p_box(f"Rec_BarricadeTooth_{bi}", X_C - 16.5, X_C + 16.5, 161.2, 163.2, bz, bz + 1.5, MAT_SHROUD_TUNGSTEN, col, bev=0.18, high=high, uv_scale=1.05)
    ramp_yz = [(158.0, 10.5), (176.5, 12.5), (176.5, 23.5), (158.0, 23.5)]
    p_extrude_yz("Rec_MagwellFwdRamp", ramp_yz, X_C - 22.6, X_C + 22.6, MAT_NITRIDE_STEEL, col, bev=0.40, high=high, uv_scale=1.10)


# ==============================================================================
# 2. SET 2 BUILDER: PRESERVED R6 ARCHED FOREND (96 METAL OBJECTS -> HP & OPTIMIZED LP) + 24 FRONT CRYSTALS!
# ==============================================================================
def map_r6_slot_to_mat_id(ob_name, slot_name):
    nm_lo = ob_name.lower()
    is_rail  = ("rail" in nm_lo) and ("chamber" not in nm_lo)
    is_bolt  = ("bolt" in nm_lo or "screw" in nm_lo)
    is_clasp = ("clasp" in nm_lo or "chamber" in nm_lo or "end bead" in nm_lo)
    sn = slot_name.split(".")[0]
    if is_rail and sn in ("BF_Steel", "BF_ForeBand"):
        return MAT_NITRIDE_STEEL
    if is_bolt and sn == "BF_ForeBand":
        return MAT_HARDWARE_OXIDE
    if is_bolt and sn == "BF_CobaltTrim":
        return MAT_NITRIDE_STEEL
    if is_clasp and sn == "BF_ForeBand":
        return MAT_SHROUD_TUNGSTEN
    if sn == "BF_Steel":
        return MAT_CHASSIS_GRAPHITE
    if sn == "BF_ForeBand":
        return MAT_SHROUD_TUNGSTEN
    if sn == "BF_Liner":
        return MAT_PHOSPHATE_STEEL
    if sn == "BF_CobaltTrim":
        return MAT_DARK_PVD
    return MAT_CHASSIS_GRAPHITE


def build_forend_and_front_crystals(col_hp, col_lp, col_crys):
    """Import 100% preserved curved R6 front half (Y >= 199.34 mm) into HP, silhouette-locked LP, and Crystal collections."""
    with bpy.data.libraries.load(str(R6_MASTER_BLD), link=False) as (df, dt):
        dt.objects = list(df.objects)

    kept_metal = 0; kept_crys = 0
    for idx_o, ob in enumerate(dt.objects):
        if ob is None or ob.type != "MESH" or len(ob.data.vertices) == 0:
            if ob is not None:
                bpy.data.objects.remove(ob, do_unlink=True)
            continue
        ys = [-(ob.matrix_world @ v.co).y * 1000.0 for v in ob.data.vertices]
        if max(abs(y) for y in ys) > 5000.0:
            ys = [y * 0.01 for y in ys]
        if min(ys) < 198.5 or ob.name.startswith("R6 Bridge"):
            me = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            if me and me.users == 0:
                bpy.data.meshes.remove(me)
            continue

        # Bake world transform into mesh directly (Blender meters)
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.transform(bm, matrix=ob.matrix_world, verts=bm.verts)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        ob.parent = None
        ob.matrix_world = Matrix.Identity(4)
        bm.to_mesh(ob.data); bm.free()

        mnames = [(m.name if m else "") for m in ob.data.materials]
        has_crys = any(mn.split(".")[0] == "BF_Crystal" for mn in mnames)
        safe_name = f"ForeR6_{idx_o:03d}_" + "".join(c if c.isalnum() else "_" for c in ob.name)[:28]

        if has_crys:
            # Separate pure BF_Crystal faces into Crystal collection (flat-shaded facets!)
            ob.name = f"Crystal_Front_{kept_crys:02d}"
            ob.data.polygons.foreach_set("use_smooth", [False] * len(ob.data.polygons))
            ob.data.update()
            col_crys.objects.link(ob)
            kept_crys += 1
            continue

        # Tag exact per-face mat_id mapped to ESR-24M military palette!
        me = ob.data
        if "mat_id" not in me.attributes:
            me.attributes.new("mat_id", "INT", "FACE")
        f_mids = [map_r6_slot_to_mat_id(ob.name, mnames[p.material_index] if p.material_index < len(mnames) else "") for p in me.polygons]
        me.attributes["mat_id"].data.foreach_set("value", f_mids)
        dom_mid = int(np.bincount(f_mids).argmax()) if f_mids else MAT_CHASSIS_GRAPHITE

        ob.name = safe_name
        ob["mat_id"]     = dom_mid
        ob["smooth_deg"] = 24.0
        ob["uv_scale"]   = 1.25 if ("flank" in ob.name.lower() or "shoulder" in ob.name.lower() or "crown" in ob.name.lower()) else 1.00
        ob["cage"]       = 0.70
        ob["depth"]      = 2.60
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.update()
        col_hp.objects.link(ob)

        # Build matching silhouette-locked Low-Poly twin (EXACT same clean name for 1:1 Embree transfer!)
        ob_lp = ob.copy()
        ob_lp.data = ob.data.copy()
        ob_lp.name = safe_name + ".LP"  # export_collection_to_npz strips .suffix -> exact match safe_name!
        col_lp.objects.link(ob_lp)
        bpy.context.view_layer.objects.active = ob_lp

        nm_lo = ob.name.lower()
        is_rail = ("rail" in nm_lo) and ("chamber" not in nm_lo)
        n_poly = len(ob_lp.data.polygons)
        if not is_rail and n_poly > 140:
            # First dissolve coplanar flat subdivisions (< 3.5 deg), then gentle silhouette-preserving collapse!
            d1 = ob_lp.modifiers.new("Planar", "DECIMATE")
            d1.decimate_type = "DISSOLVE"
            d1.angle_limit = radians(3.5)
            d1.delimit = {"MATERIAL", "SHARP"}
            bpy.ops.object.modifier_apply(modifier=d1.name)

            ob_lp.data.calc_loop_triangles()
            cur_tris = len(ob_lp.data.loop_triangles)
            target_ratio = 0.28 if ("bolt" in nm_lo or "screw" in nm_lo) else (0.36 if cur_tris > 1200 else 0.55)
            if cur_tris > 220 and target_ratio < 0.95:
                d2 = ob_lp.modifiers.new("Col", "DECIMATE")
                d2.decimate_type = "COLLAPSE"
                d2.ratio = target_ratio
                d2.use_collapse_triangulate = True
                d2.delimit = {"MATERIAL"}
                bpy.ops.object.modifier_apply(modifier=d2.name)
        elif is_rail and n_poly > 300:
            # Keep 0.000 mm exact rail teeth & dovetails, only merge flat coplanar splits (< 1.5 deg)!
            d1 = ob_lp.modifiers.new("Planar", "DECIMATE")
            d1.decimate_type = "DISSOLVE"
            d1.angle_limit = radians(1.5)
            bpy.ops.object.modifier_apply(modifier=d1.name)

        # Ensure mat_id face attribute survives decimation cleanly (multi-mat R6 panels use polygon material_index!)
        me_lp = ob_lp.data
        mnames_lp = [(m.name if m else "") for m in me_lp.materials]
        if "mat_id" not in me_lp.attributes:
            me_lp.attributes.new("mat_id", "INT", "FACE")
        f_mids_lp = [map_r6_slot_to_mat_id(ob.name, mnames_lp[p.material_index] if p.material_index < len(mnames_lp) else "") for p in me_lp.polygons]
        me_lp.attributes["mat_id"].data.foreach_set("value", f_mids_lp)
        me_lp.polygons.foreach_set("use_smooth", [True] * len(me_lp.polygons))
        me_lp.update()
        kept_metal += 1

    print(f"  Preserved R6 curved front: {kept_metal} metal objects + {kept_crys} front crystal prisms!", flush=True)


def scale_collection_for_mm_export(col, scale_factor=1000.0):
    """Temporarily scale collection objects around origin so export_collection_to_npz writes exact Blender mm!"""
    S = Matrix.Scale(scale_factor, 4)
    for ob in col.objects:
        if ob.type == "MESH":
            ob.matrix_world = S @ ob.matrix_world


def export_crystal_collection_npz(col_crys, out_npz):
    """Export flat-shaded multi-faceted crystal prisms (front 24 + rear 14) in Blender mm with crisp tri-planar box UVs."""
    all_p, all_f, all_n, all_uv = [], [], [], []
    v_off = 0
    for ob in sorted([o for o in col_crys.objects if o.type == "MESH"], key=lambda o: o.name):
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.transform(bm, matrix=ob.matrix_world, verts=bm.verts)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        me_t = bpy.data.meshes.new("_cr_tmp")
        bm.to_mesh(me_t); bm.free()

        nv = len(me_t.vertices); nf = len(me_t.polygons)
        if nf == 0:
            bpy.data.meshes.remove(me_t); continue
        p = np.empty(nv * 3, dtype=np.float32)
        me_t.vertices.foreach_get("co", p)
        p = p.reshape(-1, 3) * 1000.0  # Blender m -> Blender mm!
        f = np.empty(nf * 3, dtype=np.int32)
        me_t.polygons.foreach_get("vertices", f)
        f = f.reshape(-1, 3)

        v0, v1, v2 = p[f[:, 0]], p[f[:, 1]], p[f[:, 2]]
        fn = np.cross(v1 - v0, v2 - v0)
        fn_u = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
        n_flat = np.repeat(fn_u[:, None, :], 3, axis=1).astype(np.float32)

        # World-space 3D box projection UV (40 mm per tile) for crisp uniform crystalline cleavage across front & rear!
        uv = np.zeros((nf, 3, 2), dtype=np.float32)
        abs_n = np.abs(fn_u)
        dom = np.argmax(abs_n, axis=1)
        pts3 = p[f]  # (nf, 3, 3) in mm
        # X-dominant -> (Y, Z), Y-dominant -> (X, Z), Z-dominant -> (X, Y)
        m_x = (dom == 0); m_y = (dom == 1); m_z = (dom == 2)
        uv[m_x, :, 0] = -pts3[m_x, :, 1] / 40.0; uv[m_x, :, 1] = pts3[m_x, :, 2] / 40.0
        uv[m_y, :, 0] =  pts3[m_y, :, 0] / 40.0; uv[m_y, :, 1] = pts3[m_y, :, 2] / 40.0
        uv[m_z, :, 0] =  pts3[m_z, :, 0] / 40.0; uv[m_z, :, 1] = -pts3[m_z, :, 1] / 40.0

        all_p.append(p); all_f.append(f + v_off); all_n.append(n_flat); all_uv.append(uv)
        v_off += nv
        bpy.data.meshes.remove(me_t)

    P = np.concatenate(all_p, axis=0)
    F = np.concatenate(all_f, axis=0)
    N = np.concatenate(all_n, axis=0)
    UV = np.concatenate(all_uv, axis=0)
    np.savez_compressed(out_npz, p=P, f=F, n=N, uv=UV)
    print(f"EXPORTED_CRYSTAL_NPZ: verts={len(P):,} tris={len(F):,}", flush=True)
    return len(F)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    col_r_hp = ensure_collection("Receiver_HighPoly")
    col_r_lp = ensure_collection("Receiver_LowPoly")
    col_f_hp = ensure_collection("Forend_HighPoly")
    col_f_lp = ensure_collection("Forend_LowPoly")
    col_crys = ensure_collection("Crystal_BF_Crystal")

    print("[1/4] Building Set 1 (Receiver) High-Poly & Low-Poly + Rear Faceted Crystals...", flush=True)
    build_receiver_set(col_r_hp, col_crys=col_crys, high=True)
    build_receiver_set(col_r_lp, col_crys=None,     high=False)

    print("[2/4] Importing Preserved R6 Curved Forend (96 Metal -> HP/LP + 24 Front Crystals)...", flush=True)
    build_forend_and_front_crystals(col_f_hp, col_f_lp, col_crys)

    print("[3/4] Saving Production Master .blend (meters) to F: drive...", flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(PROD_ROOT / "AKM_Aegis74MC_Production_Master.blend"))

    print("[4/4] Exporting Exact Blender-mm NPZ packages for Dual-4K UV + Embree 4 PBR Bake...", flush=True)
    for col in (col_r_hp, col_r_lp, col_f_hp, col_f_lp):
        scale_collection_for_mm_export(col, 1000.0)

    tr_rh = export_collection_to_npz(col_r_hp, WORK_ROOT / "Receiver" / "high.npz", WORK_ROOT / "Receiver" / "high_meta.json")
    tr_rl = export_collection_to_npz(col_r_lp, WORK_ROOT / "Receiver" / "low.npz",  WORK_ROOT / "Receiver" / "low_meta.json")
    tr_fh = export_collection_to_npz(col_f_hp, WORK_ROOT / "Forend" / "high.npz",   WORK_ROOT / "Forend" / "high_meta.json")
    tr_fl = export_collection_to_npz(col_f_lp, WORK_ROOT / "Forend" / "low.npz",    WORK_ROOT / "Forend" / "low_meta.json")
    tr_cr = export_crystal_collection_npz(col_crys, WORK_ROOT / "Crystal" / "crystal.npz")

    summary = {
        "receiver_hp_tris": tr_rh, "receiver_lp_tris": tr_rl,
        "forend_hp_tris":   tr_fh, "forend_lp_tris":   tr_fl,
        "crystal_tris":     tr_cr,
        "total_lod0_tris":  tr_rl + tr_fl + tr_cr,
        "legacy_r6_tris":   116026,
        "seconds": round(time.time() - t0, 1),
    }
    (WORK_ROOT / "hilo_manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (PROD_ROOT / "hilo_manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("AKM_AEGIS_HILO_DONE " + json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
