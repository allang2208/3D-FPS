r"""M24 先进枪机系统升级优化 (ESR-24M Model R1) — 高/低模双套 4K PBR CNC CAD 正式生产建模脚本。

严格执行 FPSGAME 写实军工武器标准工作流（对标 LMG201Upgrade_V3 & SniperZhiming_20261223）：
  1. 双套独立 4K UV / PBR 纹理集（等效 8K 纹素密度，~120–140 px/cm）：
       - Set 1: ESR24M_Receiver (机匣座床 + Cadex 可拆 DBM + 贝塞尔冬用护弓 + 扩口弹匣井 + G2 圆弧下腹过渡 + 14 齿钢阻挡楔 + 原厂托流线托颈 + 后段顶轨)
       - Set 2: ESR24M_Forend   (重型耳轴 + G2 圆弧上肩导流罩 + 分体外骨骼护木 + 一体燕尾锁紧键 + 22 棱 G10 护片 + 全长 Arca 底轨 + 前段 1913 顶轨 + 右前 8 槽 1913 轨 + 螺栓圆角前鼻罩与浮置冠环)
  2. 精修重点（响应用户定稿指令）：
       - 衔接键细节：上下护木分型缝 6 组一体燕尾锁紧键（带倒角肩台 + 沉头 Torx T20）、耳轴-护木防转阶梯止口键、机匣-DBM 锁紧键凸台、原厂托哑光聚合物匹配内衬段 + 双阶防尘环。
       - 弧面构造：下腹机匣-护木过渡升级为 28 截面（高模）/ 14 截面（低模）逐面圆角 G2 放样曲线；上肩耳轴导流升级为 24/12 截面圆角放样；贝塞尔护弓 48/28 段连续曲线且后跟前移至 Y=58.0 mm（100% 避让全 4 款独立握把含 stable Y=56.8 mm）。
  3. 坐标系约定：
       - 内部几何以毫米 (mm) 在 Blender 空间建模（+Y 前、+X 右、+Z 上），与 UE M24AttachmentCoordinates (-Y 前 cm) 经标准 FBX 导出 1:1 零误差映射。
       - 输出：
           * Work/M24AdvancedAction_20261224/Model_R1/{Receiver,Forend}/{high,low}.npz + meta.json
           * F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M24AdvancedAction_20261224/Model_R1/M24_ESR24M_Production_Master.blend
"""
import json, math, sys, time
from math import cos, sin, pi, tau, radians
from pathlib import Path
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

t0 = time.time()

# Reuse proven battle-tested BMesh/NPZ helpers from LMG201Upgrade_V3
LMG_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\LMG201Upgrade_V3_20261221")
sys.path.insert(0, str(LMG_TOOLS))
from lmg201_v3_common import (
    clear_scene, ensure_col, dedup_loop, cubic_bezier, rounded_loop_2d,
    make_obj, set_obj_mat_id, apply_bevel, apply_bool,
    make_box, make_extruded_yz, make_extruded_xz, make_cyl, make_lathe,
    export_collection_to_npz,
)

# ==============================================================================
# 1. EXACT M24 UE 5.8 DATUMS (mm in Blender space: +Y forward, +X starboard, +Z up)
# ==============================================================================
BARREL_Z         = 113.91
TOP_RAIL_CREST_Z = 144.83
BELLY_Z          =  65.80
IND_CUT_Y        = 112.37
RIGHT_RAIL_X     =  36.00
RIGHT_RAIL_Z     = 120.00
RIGHT_RAIL_Y0    = 487.00
RIGHT_RAIL_Y1    = 575.00
FOREND_NOSE_Y    = 614.00

WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\M24AdvancedAction_20261224\Model_R1")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M24AdvancedAction_20261224\Model_R1")
(WORK_ROOT / "Receiver").mkdir(parents=True, exist_ok=True)
(WORK_ROOT / "Forend").mkdir(parents=True, exist_ok=True)
PROD_ROOT.mkdir(parents=True, exist_ok=True)

# Material IDs (synced 1:1 with bake_esr24m_pbr.py PALETTE)
MAT_CHASSIS_GRAPHITE = 1   # Mil-Spec Graphite Black Cerakote (H-146)
MAT_SHROUD_TUNGSTEN  = 2   # Warm Neutral Sniper Tungsten Cerakote (H-237)
MAT_NITRIDE_STEEL    = 3   # Black Nitride Hardened Steel (action, 1913 rails, Arca, collar)
MAT_PHOSPHATE_STEEL  = 4   # Manganese Phosphate Tool Steel (barricade, mag release, clamps, crown)
MAT_HARDWARE_OXIDE   = 5   # Black-Oxide Turned Steel (Torx SHCS, bolt release, mag wings, recoil pin)
MAT_HARDWARE_SS      = 6   # Satin 17-4PH Stainless (Cadex bedding pins, 8-scallop QD, pivot pins)
MAT_G10_POLYMER      = 7   # True Dielectric Matte G10 / PA66 Grip Skins (Metallic = 0.0!)
MAT_G10_VALLEY       = 8   # Deep Matte Groove Valleys (G10 flutes, serrations)
MAT_STOCK_MATCH      = 9   # Matte Polymer-Matched Rear Bedding Tenon (M24 factory stock harmony)
MAT_CAVITY_DARK      = 10  # Shadowed Inner Barrel Liner, Counterbore Floors, Torx Star Sockets
MAT_WITNESS_RED      = 11  # Functional Crimson Enamel Witness Dot


# ==============================================================================
# 2. PRECISION CNC HELPERS (mm-space directly, zero scaling round-trip!)
# ==============================================================================
def make_beveled_stadium_bm(bm_target, center_mm, sign_x, length_mm, width_mm, wall_x_out, wall_x_in,
                            rot_y_deg=0.0, chamfer_mm=0.85, segs=8):
    hy, hz = 0.5 * length_mm, 0.5 * width_mm
    r = min(hy * 0.90, hz * 0.96)
    pts_in = rounded_loop_2d([(-hy, -hz), (hy, -hz), (hy, hz), (-hy, hz)], r, segs=segs)
    cx, cy, cz = center_mm
    M = Matrix.Translation((cx, cy, cz)) @ Euler((0.0, radians(rot_y_deg), 0.0), 'XYZ').to_matrix().to_4x4()

    def push_prism(pts2d, x_a, x_b):
        va = [bm_target.verts.new(M @ Vector((x_a, y, z))) for y, z in pts2d]
        vb = [bm_target.verts.new(M @ Vector((x_b, y, z))) for y, z in pts2d]
        n = len(pts2d)
        bm_target.faces.new(list(reversed(va)))
        bm_target.faces.new(vb)
        for i in range(n):
            j = (i + 1) % n
            bm_target.faces.new((va[i], va[j], vb[j], vb[i]))

    push_prism(pts_in, min(wall_x_in, wall_x_out), max(wall_x_in, wall_x_out))
    if chamfer_mm > 0.05:
        n = len(pts_in)
        offs = []
        for i in range(n):
            p0 = Vector(pts_in[(i - 1) % n])
            p1 = Vector(pts_in[i])
            p2 = Vector(pts_in[(i + 1) % n])
            t1 = (p1 - p0).normalized()
            t2 = (p2 - p1).normalized()
            nn = (Vector((t1.y, -t1.x)) + Vector((t2.y, -t2.x))).normalized()
            if nn.dot(p1) < 0:
                nn = -nn
            offs.append((p1.x + nn.x * chamfer_mm, p1.y + nn.y * chamfer_mm))
        x_s0 = wall_x_out - sign_x * (chamfer_mm + 0.12)
        x_s1 = wall_x_out - sign_x * 0.04
        x_ex = wall_x_out + sign_x * 2.5
        va = [bm_target.verts.new(M @ Vector((x_s0, y, z))) for y, z in pts_in]
        vb = [bm_target.verts.new(M @ Vector((x_s1, y, z))) for y, z in offs]
        vc = [bm_target.verts.new(M @ Vector((x_ex, y, z))) for y, z in offs]
        bm_target.faces.new(list(reversed(va)))
        bm_target.faces.new(vc)
        for i in range(n):
            j = (i + 1) % n
            bm_target.faces.new((va[i], va[j], vb[j], vb[i]))
            bm_target.faces.new((vb[i], vb[j], vc[j], vc[i]))


def make_stadium_cutter(name, center_mm, axis, length_mm, width_mm, depth_mm, col, segs=8):
    hy, hz = 0.5 * length_mm, 0.5 * width_mm
    r = min(hy * 0.90, hz * 0.96)
    pts = rounded_loop_2d([(-hy, -hz), (hy, -hz), (hy, hz), (-hy, hz)], r, segs=segs)
    bm = bmesh.new()
    hd = 0.5 * depth_mm
    M = Matrix.Translation(center_mm)
    if axis == 'X':
        v0 = [bm.verts.new(M @ Vector((-hd, y, z))) for y, z in pts]
        v1 = [bm.verts.new(M @ Vector(( hd, y, z))) for y, z in pts]
    elif axis == 'Z':
        v0 = [bm.verts.new(M @ Vector((z, y, -hd))) for y, z in pts]
        v1 = [bm.verts.new(M @ Vector((z, y,  hd))) for y, z in pts]
    else:
        v0 = [bm.verts.new(M @ Vector((y, -hd, z))) for y, z in pts]
        v1 = [bm.verts.new(M @ Vector((y,  hd, z))) for y, z in pts]
    n = len(pts)
    bm.faces.new(list(reversed(v0)))
    bm.faces.new(v1)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v0[i], v0[j], v1[j], v1[i]))
    return make_obj(name, bm, mat_id=6, col=col)


_orig_apply_bool = apply_bool

def apply_bool(target, cutter, op='DIFFERENCE', **kw):
    """Automatically inherit target's mat_id on boolean cutters unless cutter explicitly requests MAT_G10_VALLEY(8) or MAT_CAVITY_DARK(10)."""
    cm = int(cutter.get("mat_id", 6))
    if cm not in (MAT_G10_VALLEY, MAT_CAVITY_DARK):
        set_obj_mat_id(cutter, int(target.get("mat_id", MAT_CHASSIS_GRAPHITE)))
    return _orig_apply_bool(target, cutter, op=op, **kw)

def bool_cut(target, cutter, cut_mat=None):
    mid = int(target.get("mat_id", MAT_CHASSIS_GRAPHITE)) if cut_mat is None else int(cut_mat)
    set_obj_mat_id(cutter, mid)
    return _orig_apply_bool(target, cutter, op='DIFFERENCE')


def add_torx_bolt_x(name, target_ob, x_surf, sign_x, y, z, r_head, col, high=True,
                    cb_depth=1.4, bolt_proud=0.22, mat_id=MAT_HARDWARE_OXIDE, variant_a=False):
    """Real cylindrical counterbore (BOTH HP & LP!) + turned SHCS bolt w/ 3D 6-lobe Torx star socket (HP -> baked to LP!)."""
    r_cb = r_head + 0.55
    x_cb_in = x_surf - sign_x * cb_depth
    x_cb_out = x_surf + sign_x * 2.5
    if target_ob is not None:
        cb = make_cyl(f"_cb_{name}", (x_cb_in, y, z), (x_cb_out, y, z), r_cb, segs=32 if high else 14, col=col)
        bool_cut(target_ob, cb)  # counterbore inherits parent billet mat_id (AO darkens recess naturally!)
    segs = 32 if high else 14
    x_out = x_surf + sign_x * bolt_proud
    x_in  = x_cb_in - sign_x * 1.1
    prof = [
        (x_in, 0.0), (x_in, r_head * 0.72), (x_cb_in, r_head * 0.72),
        (x_cb_in + sign_x * 0.14, r_head * 1.00), (x_out - sign_x * 0.30, r_head * 1.00),
        (x_out, r_head * 0.80), (x_out, 0.0),
    ]
    meta = {"cyl": [0, y, z], "uv_scale": 1.35, "cage": 0.45, "depth": 1.8}
    if variant_a:
        meta["variant_a_only"] = 1
    ob = make_lathe(name, prof, axis='X', center=(0.0, y, z), segs=segs, mat_id=mat_id, col=col, meta=meta)
    if high:
        # Carve genuine 6-lobe Torx star socket and tag recess interior MAT_CAVITY_DARK!
        n_s = 42
        ro, ri = r_head * 0.56, r_head * 0.33
        pts = [(y + (0.5 * (ro + ri) + 0.5 * (ro - ri) * cos(6.0 * k * tau / n_s)) * cos(k * tau / n_s),
                z + (0.5 * (ro + ri) + 0.5 * (ro - ri) * cos(6.0 * k * tau / n_s)) * sin(k * tau / n_s))
               for k in range(n_s)]
        xs0 = min(x_out - sign_x * 1.25, x_out + sign_x * 0.6)
        xs1 = max(x_out - sign_x * 1.25, x_out + sign_x * 0.6)
        bool_cut(ob, make_extruded_yz(f"_st_{name}", pts, xs0, xs1, mat_id=MAT_CAVITY_DARK, col=col), cut_mat=MAT_CAVITY_DARK)
    return ob


def add_flanged_qd_cup_x(name, target_ob, x_surf, sign_x, y, z, col, high=True):
    """Machined 8-scallop anti-rotation flush 17-4PH stainless QD sling cup seated in real counterbore."""
    if target_ob is not None:
        cb = make_cyl(f"_qdcb_{name}", (x_surf - sign_x * 4.2, y, z), (x_surf + sign_x * 2.5, y, z), 6.15, segs=32 if high else 18, col=col)
        bool_cut(target_ob, cb)
    x_in = x_surf - sign_x * 4.5
    x_out = x_surf + sign_x * 0.35
    prof = [
        (x_in, 0.0), (x_in, 6.0), (x_out - sign_x * 0.55, 6.0),
        (x_out, 5.45), (x_out, 4.75), (x_out - sign_x * 0.45, 4.65),
        (x_in + sign_x * 0.85, 4.65), (x_in + sign_x * 0.85, 0.0)
    ]
    ob = make_lathe(name, prof, axis='X', center=(0.0, y, z), segs=36 if high else 18,
                    mat_id=MAT_HARDWARE_SS, col=col, meta={"cyl": [0, y, z], "uv_scale": 1.30, "cage": 0.55, "depth": 2.2})
    if high:
        bm_sc = bmesh.new()
        for k in range(8):
            a = k * tau / 8.0
            sy, sz = y + 4.85 * cos(a), z + 4.85 * sin(a)
            M_s = Matrix.Translation((x_out - sign_x * 1.4, sy, sz)) @ Matrix.Rotation(pi * 0.5, 4, 'Y')
            bmesh.ops.create_cone(bm_sc, cap_ends=True, segments=12, radius1=0.62, radius2=0.62, depth=2.6, matrix=M_s)
        bool_cut(ob, make_obj(f"_qdsc_{name}", bm_sc, mat_id=MAT_HARDWARE_SS, col=col), cut_mat=MAT_HARDWARE_SS)
    make_cyl(f"{name}_Core", (x_in + sign_x * 0.4, y, z), (x_in + sign_x * 1.4, y, z), 4.55, segs=24 if high else 14,
             mat_id=MAT_CAVITY_DARK, col=col, meta={"uv_scale": 0.65})
    return ob


def add_mil1913_rail_top(name, y0, y1, z_crest, z_base, col, high=True, pitch=10.0, slot_w=5.25):
    """True MIL-STD-1913 45-deg hexagonal dovetail top rail with central longitudinal sight relief groove."""
    z_ear = z_crest - 2.95
    z_nk  = z_crest - 5.20
    rail_xz = [
        (-10.2, z_base), ( 10.2, z_base),
        (  8.0, z_nk),   ( 10.6, z_ear), (  7.7, z_crest),
        (  2.8, z_crest),(  2.2, z_crest - 1.45),
        ( -2.2, z_crest - 1.45), ( -2.8, z_crest),
        ( -7.7, z_crest),(-10.6, z_ear), ( -8.0, z_nk),
    ]
    ob = make_extruded_xz(name, rail_xz, y0, y1, mat_id=MAT_NITRIDE_STEEL, col=col,
                          bevel=0.28 if high else 0.16, segs=2 if high else 1,
                          meta={"uv_scale": 1.25, "cage": 0.50, "depth": 2.2})
    bm_s = bmesh.new()
    yy = y0 + 5.2
    while yy < y1 - 4.8:
        M = Matrix.Translation((0.0, yy, z_crest - 1.65)) @ Matrix.Diagonal((24.0, slot_w, 4.2, 1.0))
        bmesh.ops.create_cube(bm_s, size=1.0, matrix=M)
        yy += pitch
    bool_cut(ob, make_obj(f"_sl_{name}", bm_s, mat_id=MAT_NITRIDE_STEEL, col=col))
    if high:
        apply_bevel(ob, 0.22, segs=2, angle_deg=35.0)
    return ob


def add_mil1913_rail_side(name, x_base, x_crest, y0, y1, z_ctr, col, high=True, n_teeth=8, pitch=9.5, slot_w=4.9):
    """Exact starboard MIL-STD-1913 tactical rail (X_crest = +36.0 mm, 0.00 mm FL-01/RL-01/BL-01 clamp datum!)."""
    x_ear = x_crest - 2.65
    x_nk  = x_crest - 4.60
    rail_xz = [
        (x_base, z_ctr - 8.2), (x_nk, z_ctr - 7.8),
        (x_ear, z_ctr - 10.55), (x_crest, z_ctr - 7.7),
        (x_crest, z_ctr - 2.7), (x_crest - 1.35, z_ctr - 2.1),
        (x_crest - 1.35, z_ctr + 2.1), (x_crest, z_ctr + 2.7),
        (x_crest, z_ctr + 7.7), (x_ear, z_ctr + 10.55),
        (x_nk, z_ctr + 7.8), (x_base, z_ctr + 8.2),
    ]
    ob = make_extruded_xz(name, rail_xz, y0, y1, mat_id=MAT_NITRIDE_STEEL, col=col,
                          bevel=0.25 if high else 0.14, segs=2 if high else 1,
                          meta={"uv_scale": 1.25, "cage": 0.50, "depth": 2.2})
    bm_s = bmesh.new()
    span = y1 - y0
    start_y = y0 + 0.5 * (span - (n_teeth - 1) * pitch)
    for i in range(n_teeth):
        yy = start_y + i * pitch
        if yy - 0.5 * slot_w < y0 + 1.5 or yy + 0.5 * slot_w > y1 - 1.5:
            continue
        M = Matrix.Translation((x_crest - 1.60, yy, z_ctr)) @ Matrix.Diagonal((4.2, slot_w, 23.0, 1.0))
        bmesh.ops.create_cube(bm_s, size=1.0, matrix=M)
    bool_cut(ob, make_obj(f"_sl_{name}", bm_s, mat_id=MAT_NITRIDE_STEEL, col=col))
    if high:
        apply_bevel(ob, 0.18, segs=2, angle_deg=35.0)
    return ob


    # Use bool_cut everywhere in Receiver & Forend builders so every boolean pocket inherits its parent's exact mat_id!
    # (Done via global alias override right before builders)
def build_receiver_set(col, high=True):
    bev_s = 3 if high else 1
    arc_s = 8 if high else 4
    cyl_s = 64 if high else 36

    # 1A) Lathe-turned Remington 700 / M24 cylindrical black-nitride steel action housing (Ø35.8 mm)
    act_prof = [
        (104.0, 12.0), (104.0, 17.2), (105.5, 17.9), (259.5, 17.9),
        (260.2, 19.6), (266.8, 19.6), (267.5, 17.6), (267.5, 12.0),
    ]
    ob_act = make_lathe("Recv_ActionCylinderTube", act_prof, axis='Y', center=(0.0, 0.0, BARREL_Z),
                        segs=cyl_s, mat_id=MAT_NITRIDE_STEEL, col=col,
                        meta={"cyl": [1, 0.0, BARREL_Z], "uv_scale": 1.30, "cage": 0.55, "depth": 2.2})
    apply_bool(ob_act, make_cyl("_abore", (0.0, 96.0, BARREL_Z), (0.0, 276.0, BARREL_Z), 11.2, segs=40 if high else 24, col=col))
    ej_yz = rounded_loop_2d([(118.0, 105.8), (235.0, 105.8), (235.0, 129.0), (118.0, 129.0)], 6.5, segs=arc_s)
    apply_bool(ob_act, make_extruded_yz("_ej", ej_yz, -2.0, 32.0, col=col))
    apply_bool(ob_act, make_box("_bn", 0.0, 32.0, 82.0, 106.5, 103.0, 134.0, col=col))
    apply_bool(ob_act, make_box("_mf", -10.8, 10.8, 140.0, 236.0, 82.0, 114.0, col=col))

    # 1B) Main CNC-Milled 7075-T6 Billet Action Cradle (Y = 112.37..268.0 mm)
    cr_xz = rounded_loop_2d([
        (-22.2,  58.3), ( 22.2,  58.3),
        ( 26.2,  63.0), ( 26.2, 101.2),
        ( 22.0, 107.2), (-22.0, 107.2),
        (-26.2, 101.2), (-26.2,  63.0),
    ], [1.4, 1.4, 2.2, 2.0, 2.4, 2.4, 2.0, 2.2], segs=6 if high else 3)
    ob_cr = make_extruded_xz("Recv_BilletCradle", cr_xz, IND_CUT_Y, 268.0,
                             mat_id=MAT_CHASSIS_GRAPHITE, col=col, bevel=0.80 if high else 0.45, segs=bev_s,
                             meta={"uv_scale": 1.55, "cage": 0.75, "depth": 2.8})
    apply_bool(ob_cr, make_cyl("_cab", (0.0, 100.0, BARREL_Z), (0.0, 280.0, BARREL_Z), 18.05, segs=44 if high else 24, col=col))
    apply_bool(ob_cr, make_box("_cmc", -13.6, 13.6, 140.0, 238.0, 50.0, 106.0, col=col))
    apply_bool(ob_cr, make_box("_ctc", -9.2, 9.2, 72.0, 134.0, 50.0, 96.0, col=col))

    # Smooth concave bottom-front fillet sweep on Recv_BilletCradle (Y=244..270 mm -> continuous into BELLY_Z=65.80 mm!)
    cr_arc = (
        [(244.0, 55.5), (272.0, 55.5), (272.0, 66.2)]
        + list(reversed(cubic_bezier((244.0, 56.8), (255.0, 57.5), (263.0, 64.8), (272.0, 66.2), n=16 if high else 8, include_end=True)))
    )
    apply_bool(ob_cr, make_extruded_yz("_cr_arc", cr_arc, -30.0, 30.0, col=col))

    # Deep End-Mill Radiused CNC Side Weight-Relief Pockets (R = 4.2..4.5 mm!) + Interlocking DBM Key Bosses!
    for sign in (-1.0, 1.0):
        x_in  = 23.6 if sign > 0 else -28.5
        x_out = 28.5 if sign > 0 else -23.6
        pkt_r = rounded_loop_2d([(122.0, 68.5), (188.0, 68.5), (188.0, 98.0), (122.0, 98.0)], 4.2, segs=arc_s)
        apply_bool(ob_cr, make_extruded_yz(f"_pr_{sign}", pkt_r, x_in, x_out, col=col, bevel=0.65 if high else 0.0, segs=2))

        pkt_f1 = rounded_loop_2d([(197.0, 68.5), (258.0, 68.5), (258.0, 98.0), (197.0, 98.0)], 4.5, segs=arc_s)
        apply_bool(ob_cr, make_extruded_yz(f"_pf1_{sign}", pkt_f1,
                                           24.2 if sign > 0 else -28.5, 28.5 if sign > 0 else -24.2, col=col, bevel=0.55 if high else 0.0, segs=2))
        pkt_f2 = rounded_loop_2d([(204.0, 74.0), (251.0, 74.0), (251.0, 92.5), (204.0, 92.5)], 3.8, segs=arc_s)
        apply_bool(ob_cr, make_extruded_yz(f"_pf2_{sign}", pkt_f2,
                                           22.6 if sign > 0 else -28.5, 28.5 if sign > 0 else -22.6, col=col, bevel=0.45 if high else 0.0, segs=2))

        # Cadex Roller-Bedding Cross-Pin Bosses + 17-4PH Stainless Rollers
        for pi_i, py in enumerate((214.0, 241.0)):
            make_cyl(f"Recv_BeddingBoss_{sign}_{pi_i}", (sign * 22.4, py, 83.2), (sign * 23.8, py, 83.2), 5.0,
                     segs=32 if high else 16, bevel=0.40 if high else 0.20, bevel_segs=2,
                     mat_id=MAT_SHROUD_TUNGSTEN, col=col, meta={"cyl": [0, py, 83.2], "uv_scale": 1.25})
            make_lathe(f"Recv_BeddingPin_{sign}_{pi_i}", [
                (sign * 22.0, 0.0), (sign * 22.0, 2.7), (sign * 24.1, 2.7), (sign * 24.5, 2.1), (sign * 24.5, 0.0)
            ], axis='X', center=(0.0, py, 83.2), segs=32 if high else 14, mat_id=MAT_HARDWARE_SS, col=col, meta={"cyl": [0, py, 83.2], "uv_scale": 1.15})

        # Steel Recoil-Lug Indexing Cross-Pin (Y=263 mm) + Twin Recoil-Key Registration Grooves flanking DBM bolts!
        make_lathe(f"Recv_RecoilLugPin_{sign}", [
            (sign * 22.0, 0.0), (sign * 22.0, 2.2), (sign * 26.0, 2.2), (sign * 26.3, 1.7), (sign * 26.3, 0.0)
        ], axis='X', center=(0.0, 263.0, 94.0), segs=28 if high else 14, mat_id=MAT_HARDWARE_OXIDE, col=col, meta={"cyl": [0, 263.0, 94.0], "uv_scale": 1.1})

        # Precision Interlocking DBM Registration Bosses + Counterbored Torx T25 DBM Locking Bolts (Y=127 & 234 mm!)
        for tag, by in (("Rear", 127.0), ("Fwd", 234.0)):
            key_yz = rounded_loop_2d([(by - 6.8, 58.3), (by + 6.8, 58.3), (by + 5.6, 66.2), (by - 5.6, 66.2)], 1.6, segs=4)
            ob_kb = make_extruded_yz(f"Recv_DBMKeyBoss_{tag}_{sign}", key_yz,
                                     24.8 if sign > 0 else -26.55, 26.55 if sign > 0 else -24.8,
                                     mat_id=MAT_PHOSPHATE_STEEL, col=col, bevel=0.45 if high else 0.22, segs=2,
                                     meta={"uv_scale": 1.20})
            add_torx_bolt_x(f"HW_RecvDBM_{tag}_{sign}", ob_kb, sign * 26.50, sign, by, 62.6, 2.25, col, high=high, cb_depth=1.15)

    # 1C) Functional Port-Side (-X) Bolt-Stop Housing, 5-Rib Serrated Release Button & Crimson Witness Dot
    bs_yz = rounded_loop_2d([(108.0, 105.5), (126.0, 105.5), (126.0, 121.0), (108.0, 118.5)], 2.0, segs=6 if high else 3)
    make_extruded_yz("Recv_BoltStopHousing", bs_yz, -23.6, -17.0, mat_id=MAT_PHOSPHATE_STEEL, col=col,
                     bevel=0.60 if high else 0.30, segs=bev_s, meta={"uv_scale": 1.35})
    btn_yz = rounded_loop_2d([(111.5, 108.5), (122.5, 108.5), (122.5, 116.5), (111.5, 115.5)], 1.4, segs=6 if high else 3)
    ob_btn = make_extruded_yz("Recv_BoltReleaseButton", btn_yz, -24.8, -21.5, mat_id=MAT_HARDWARE_OXIDE, col=col,
                              bevel=0.35 if high else 0.18, segs=2, meta={"uv_scale": 1.40, "cage": 0.45, "depth": 1.6})
    if high:
        for k in range(5):
            gy = 113.2 + k * 1.85
            apply_bool(ob_btn, make_box(f"_bsg_{k}", -25.4, -24.05, gy - 0.35, gy + 0.35, 109.2, 115.6, col=col))
    make_cyl("Recv_BoltStopRollPin", (-23.9, 123.5, 113.0), (-17.5, 123.5, 113.0), 1.25, segs=24 if high else 12,
             bevel=0.14 if high else 0.0, mat_id=MAT_HARDWARE_SS, col=col, meta={"cyl": [0, 123.5, 113.0]})
    make_box("Recv_BoltStopWitnessDot", -23.85, -23.1, 109.2, 110.6, 115.8, 117.4,
             mat_id=MAT_WITNESS_RED, col=col, bevel=0.15 if high else 0.0, segs=2, meta={"uv_scale": 1.4})

    # ==========================================================================
    # 2. CADEX DETACHABLE DBM, 48/28-SEG BEZIER WINTER TRIGGER GUARD, FLARED AICS MAGWELL,
    #    28/14-STATION G2 CURVED BELLY CHIN TRANSITION & 14-TOOTH STEEL BARRICADE STOP!
    # ==========================================================================
    # 2A) Removable Lower DBM Spine Plate (cleanly terminated at Y = 243.5 mm — ZERO step under trunnion!)
    dbm_xz = rounded_loop_2d([
        (-19.2, 48.2), ( 19.2, 48.2),
        ( 23.0, 51.6), ( 23.0, 57.6),
        (-23.0, 57.6), (-23.0, 51.6),
    ], [1.6, 1.6, 1.8, 0.8, 0.8, 1.8], segs=6 if high else 3)
    ob_dbm = make_extruded_xz("DBM_RemovableBaseplate", dbm_xz, 112.4, 243.5,
                              mat_id=MAT_SHROUD_TUNGSTEN, col=col, bevel=0.55 if high else 0.28, segs=bev_s,
                              meta={"uv_scale": 1.35, "cage": 0.60, "depth": 2.2})
    apply_bool(ob_dbm, make_box("_dbmc", -14.2, 14.2, 142.0, 236.0, 44.0, 62.0, col=col))
    apply_bool(ob_dbm, make_box("_dbmt", -5.2, 5.2, 74.0, 124.0, 44.0, 62.0, col=col))

    # 2B) Flared Competition AICS Magwell Collar (Y = 136..244 mm, Z = 44.8..57.6 mm)
    mw_xz = rounded_loop_2d([
        (-21.6, 44.8), ( 21.6, 44.8),
        ( 24.4, 48.8), ( 24.4, 57.5),
        (-24.4, 57.5), (-24.4, 48.8),
    ], [2.2, 2.2, 2.0, 0.9, 0.9, 2.0], segs=6 if high else 3)
    ob_mw = make_extruded_xz("DBM_FlaredAICSMagwell", mw_xz, 136.0, 244.0,
                             mat_id=MAT_CHASSIS_GRAPHITE, col=col, bevel=0.80 if high else 0.40, segs=bev_s,
                             meta={"uv_scale": 1.40, "cage": 0.65, "depth": 2.4})
    apply_bool(ob_mw, make_box("_mwi", -15.0, 15.0, 141.5, 237.5, 40.0, 62.0, col=col))
    for sign in (-1.0, 1.0):
        sc_yz = rounded_loop_2d([(146.0, 47.4), (232.0, 47.4), (232.0, 54.4), (146.0, 54.4)], 2.8, segs=6 if high else 3)
        apply_bool(ob_mw, make_extruded_yz(f"_mwsc_{sign}", sc_yz,
                                           23.2 if sign > 0 else -26.5, 26.5 if sign > 0 else -23.2, col=col, bevel=0.45 if high else 0.0, segs=2))
        if high:
            # Fine 14-rib micro-fluting baked cleanly from High-Poly into 4K NormalDX + AO!
            for k in range(14):
                gy = 152.0 + k * 5.6
                apply_bool(ob_mw, make_box(f"_mwfl_{sign}_{k}",
                                           22.75 if sign > 0 else -23.6, 23.6 if sign > 0 else -22.75,
                                           gy - 0.65, gy + 0.65, 48.8, 53.0, col=col))
    add_torx_bolt_x("HW_MagwellTensionScrew", ob_mw, 23.4, 1.0, 189.0, 50.9, 1.65, col, high=high, cb_depth=0.90)

    # 2C) SMOOTH 48/28-SEGMENT BEZIER WINTER TRIGGER GUARD (rear heel Y = 58.0 mm -> clears ALL 4 independent pistol grips!)
    n_b1 = 16 if high else 9
    n_b2 = 12 if high else 7
    tg_outer = (
        [(58.0, 51.0), (58.0, 45.2)]
        + cubic_bezier((58.0, 45.2), (58.0, 30.5), (62.8, 19.2), (77.0, 19.0), n=n_b1, include_end=True)
        + cubic_bezier((77.0, 19.0), (92.5, 18.8), (108.0, 19.4), (118.5, 22.8), n=n_b2, include_end=True)
        + cubic_bezier((118.5, 22.8), (130.0, 26.6), (137.5, 36.2), (139.0, 48.0), n=n_b1, include_end=True)
        + [(139.0, 52.2), (130.5, 52.2)]
    )
    tg_inner = (
        cubic_bezier((130.5, 52.2), (129.8, 39.2), (123.5, 30.8), (112.5, 27.6), n=n_b1, include_end=True)
        + cubic_bezier((112.5, 27.6), (102.0, 25.4), (88.5, 25.0), (77.8, 25.4), n=n_b2, include_end=True)
        + cubic_bezier((77.8, 25.4), (67.6, 25.8), (64.6, 33.8), (64.6, 46.2), n=n_b1, include_end=True)
        + [(64.6, 51.0)]
    )
    ob_tg = make_extruded_yz("DBM_BezierWinterTriggerGuard", tg_outer + tg_inner, -7.4, 7.4,
                             mat_id=MAT_SHROUD_TUNGSTEN, col=col, bevel=1.20 if high else 0.65, segs=4 if high else 2,
                             meta={"uv_scale": 1.45, "cage": 0.65, "depth": 2.4})
    for sign in (-1.0, 1.0):
        fl_yz = rounded_loop_2d([(75.0, 20.6), (111.0, 21.0), (111.0, 24.4), (75.0, 24.0)], 1.4, segs=6 if high else 3)
        if high:
            apply_bool(ob_tg, make_extruded_yz(f"_tgfl_{sign}", fl_yz,
                                               6.2 if sign > 0 else -8.5, 8.5 if sign > 0 else -6.2, col=col, bevel=0.35, segs=2))
    apply_bool(ob_tg, make_cyl("_tgadj", (0.0, 86.5, 16.0), (0.0, 86.5, 29.0), 2.4, segs=28 if high else 14, col=col))
    make_box("DBM_TriggerGuardRearTang", -10.5, 10.5, 57.2, 136.0, 48.2, 52.8,
             mat_id=MAT_PHOSPHATE_STEEL, col=col, bevel=0.65 if high else 0.30, segs=bev_s, meta={"uv_scale": 1.25})
    make_lathe("HW_TGPivotFront", [(-8.0, 0.0), (-8.0, 1.5), (-7.5, 1.8), (7.5, 1.8), (8.0, 1.5), (8.0, 0.0)],
               axis='X', center=(0.0, 134.8, 46.5), segs=28 if high else 14, mat_id=MAT_HARDWARE_SS, col=col, meta={"cyl": [0, 134.8, 46.5]})
    make_lathe("HW_TGPivotRear",  [(-8.0, 0.0), (-8.0, 1.5), (-7.5, 1.8), (7.5, 1.8), (8.0, 1.5), (8.0, 0.0)],
               axis='X', center=(0.0,  61.2, 46.8), segs=28 if high else 14, mat_id=MAT_HARDWARE_SS, col=col, meta={"cyl": [0, 61.2, 46.8]})

    # 2D) Swept Curved Clevis-Mounted Steel Ambidextrous Mag-Release Paddle
    n_mr = 14 if high else 8
    mr_pts = (
        [(131.5, 50.5), (138.0, 50.5)]
        + cubic_bezier((138.0, 50.5), (137.0, 40.5), (132.5, 33.2), (125.0, 29.2), n=n_mr, include_end=True)
        + [(122.2, 31.8)]
        + cubic_bezier((122.2, 31.8), (128.4, 35.6), (131.2, 41.5), (131.5, 50.5), n=n_mr, include_end=False)
    )
    make_extruded_yz("DBM_CurvedMagRelease", mr_pts, -9.8, 9.8, mat_id=MAT_PHOSPHATE_STEEL, col=col,
                     bevel=0.48 if high else 0.24, segs=bev_s, meta={"uv_scale": 1.30})
    wing_yz = rounded_loop_2d([(122.4, 29.8), (128.8, 32.5), (127.0, 36.8), (120.8, 33.6)], 1.1, segs=5 if high else 3)
    ob_mwg = make_extruded_yz("DBM_MagReleasePaddleWing", wing_yz, -12.4, 12.4, mat_id=MAT_HARDWARE_OXIDE, col=col,
                              bevel=0.35 if high else 0.18, segs=2, meta={"uv_scale": 1.35, "cage": 0.45, "depth": 1.6})
    if high:
        for k in range(4):
            gz = 30.8 + k * 1.35
            apply_bool(ob_mwg, make_box(f"_mrg_{k}", -13.2, 13.2, 119.5, 123.4, gz - 0.25, gz + 0.25, col=col))
    make_lathe("HW_MagReleasePin", [(-10.6, 0.0), (-10.6, 1.15), (10.6, 1.15), (10.6, 0.0)],
               axis='X', center=(0.0, 134.8, 41.5), segs=24 if high else 12, mat_id=MAT_HARDWARE_SS, col=col, meta={"cyl": [0, 134.8, 41.5]})

    # 2E) 28/14-STATION G2 CURVED BELLY-TO-FOREND CONCAVE TRANSITION (PER-STATION ROUNDED CROSS-SECTIONS!)
    #     Silky liquid-metal concave sweep from AICS magwell (Z=44.8) -> 100% tangent into Arca-Swiss forend belly (Z=65.80)!
    n_chin = 28 if high else 14
    arc_curve = cubic_bezier((240.0, 44.8), (257.0, 45.2), (271.0, 65.3), (302.0, BELLY_Z), n=n_chin, include_end=True)
    bm_chin = bmesh.new()
    chin_rings = []
    cs_segs = 4 if high else 2
    for idx_c, (cy, cz_bot) in enumerate(arc_curve):
        t = idx_c / (len(arc_curve) - 1)
        # Smoothstep cross-section width blend so cheek bevel glides with ZERO kink!
        ts = t * t * (3.0 - 2.0 * t)
        w_bot = 21.4 * (1.0 - ts) + 19.8 * ts
        w_mid = 24.1 * (1.0 - ts) + 24.6 * ts
        w_top = 24.3 * (1.0 - ts) + 27.0 * ts
        cz_top = 58.2 * (1.0 - ts) + 74.5 * ts
        cz_mid = cz_bot + (cz_top - cz_bot) * 0.36
        # Fixed-count smooth filleted 2D cross-section per station (exact 24/12 verts per ring for clean quads!)
        base_6 = [(-w_bot, cz_bot), (w_bot, cz_bot), (w_mid, cz_mid), (w_top, cz_top), (-w_top, cz_top), (-w_mid, cz_mid)]
        ring_2d = []
        for i6 in range(6):
            p_pr = Vector(base_6[(i6 - 1) % 6])
            p_cu = Vector(base_6[i6])
            p_nx = Vector(base_6[(i6 + 1) % 6])
            r_c = 1.9 if i6 in (0, 1) else (1.8 if i6 in (2, 5) else 0.7)
            u1, u2 = (p_pr - p_cu).normalized(), (p_nx - p_cu).normalized()
            ang = math.acos(max(-0.999, min(0.999, u1.dot(u2))))
            d_c = min(r_c / math.tan(ang * 0.5), (p_pr - p_cu).length * 0.42, (p_nx - p_cu).length * 0.42)
            r_eff = d_c * math.tan(ang * 0.5)
            t1, t2 = p_cu + u1 * d_c, p_cu + u2 * d_c
            ctr = p_cu + (u1 + u2).normalized() * (r_eff / math.sin(ang * 0.5))
            a1, a2 = math.atan2(t1.y - ctr.y, t1.x - ctr.x), math.atan2(t2.y - ctr.y, t2.x - ctr.x)
            da = a2 - a1
            while da > pi: da -= tau
            while da < -pi: da += tau
            for k in range(cs_segs + 1):
                a = a1 + da * (k / cs_segs)
                ring_2d.append((ctr.x + r_eff * cos(a), ctr.y + r_eff * sin(a)))
        chin_rings.append([bm_chin.verts.new((x, cy, z)) for x, z in ring_2d])
    bm_chin.faces.new(list(reversed(chin_rings[0])))
    bm_chin.faces.new(chin_rings[-1])
    for i in range(len(chin_rings) - 1):
        r0, r1 = chin_rings[i], chin_rings[i + 1]
        nr = len(r0)
        for k in range(nr):
            kn = (k + 1) % nr
            bm_chin.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    ob_chin = make_obj("DBM_SweptBellyTransition", bm_chin, mat_id=MAT_CHASSIS_GRAPHITE, col=col,
                       meta={"uv_scale": 1.45, "cage": 0.70, "depth": 2.6, "smooth_deg": 55.0})
    apply_bool(ob_chin, make_cyl("_chb", (0.0, 230.0, BARREL_Z), (0.0, 320.0, BARREL_Z), 20.5, segs=36 if high else 20, col=col))
    bp_slot = [(243.5, 44.0), (288.0, 64.0), (288.0, 67.2), (243.5, 58.0)]
    apply_bool(ob_chin, make_extruded_yz("_chbp", bp_slot, -15.2, 15.2, col=col))

    # Recessed Hardened Phosphate-Steel Curved Barricade Stop Insert (14 fine 1.45 mm CNC teeth on HP -> baked crisp to LP!)
    bp_arc = cubic_bezier((243.5, 45.2), (257.5, 46.2), (270.0, 64.2), (294.0, 65.8), n=22 if high else 12, include_end=True)
    ob_bp = make_extruded_yz("DBM_SteelBarricadeStop", bp_arc + [(294.0, 69.2), (243.5, 62.0)], -14.8, 14.8,
                             mat_id=MAT_PHOSPHATE_STEEL, col=col, bevel=0.55 if high else 0.25, segs=bev_s,
                             meta={"uv_scale": 1.45, "cage": 0.85, "depth": 2.8, "smooth_deg": 52.0})
    if high:
        bm_t = bmesh.new()
        for ti in range(14):
            f_idx = 1.8 + (ti / 13.0) * (len(bp_arc) - 4.2)
            i0 = min(len(bp_arc) - 2, int(f_idx))
            frac = f_idx - i0
            y0, z0 = bp_arc[i0]; y1, z1 = bp_arc[i0 + 1]
            ty, tz = y0 + (y1 - y0) * frac, z0 + (z1 - z0) * frac
            dy, dz = y1 - y0, z1 - z0
            ang_x = math.atan2(dz, dy)
            nl = math.hypot(dy, dz) + 1e-9
            ny, nz = dz / nl, -dy / nl
            M_t = Matrix.Translation((0.0, ty + ny * 0.22, tz + nz * 0.22)) @ Matrix.Rotation(ang_x + radians(45.0), 4, 'X')
            bmesh.ops.create_cube(bm_t, size=1.0, matrix=M_t @ Matrix.Diagonal((23.4, 0.96, 0.96, 1.0)))
        apply_bool(ob_bp, make_obj("_bpt", bm_t, mat_id=MAT_PHOSPHATE_STEEL, col=col), op='DIFFERENCE')
    for sign in (-1.0, 1.0):
        add_torx_bolt_x(f"HW_BarricadeBolt_{sign}", ob_chin, sign * 24.0, sign, 257.0, 56.8, 1.85, col, high=high, cb_depth=1.10)

    # ==========================================================================
    # 3. VARIANT A FACTORY-STOCK SWEPT CNC TANG ADAPTER & ERGONOMIC THUMB SHELF (variant_a_only=1!)
    #    Polymer-matched matte bedding sleeve (Y=20..32 mm) + double-stepped nitride dust-seal collar!
    # ==========================================================================
    wrist_xz = [
        (  0.0, 94.0), (  7.5, 93.8), ( 15.2, 92.6), ( 20.4, 88.8), ( 23.2, 82.0),
        ( 23.4, 71.0), ( 22.8, 63.0), ( 20.6, 56.5), ( 14.5, 50.0), (  6.4, 45.4),
        (  0.0, 44.9), ( -6.4, 45.4), (-14.5, 50.0), (-20.6, 56.5), (-22.8, 63.0),
        (-23.4, 71.0), (-23.2, 82.0), (-20.4, 88.8), (-15.2, 92.6), ( -7.5, 93.8)
    ]
    # 3A) Matte polymer-matched rear bedding tenon (Y=20.0..32.4 mm — seamless harmony w/ M24 factory stock!)
    bm_ten = bmesh.new()
    vt0 = [bm_ten.verts.new((x * 0.962, 20.0 + (94.0 - z) * 0.024, z)) for x, z in wrist_xz]
    vt1 = [bm_ten.verts.new((x * 1.006, 32.4, z + (0.6 if z < 55.0 else 0.0))) for x, z in wrist_xz]
    bm_ten.faces.new(list(reversed(vt0)))
    bm_ten.faces.new(vt1)
    nr = len(wrist_xz)
    for k in range(nr):
        kn = (k + 1) % nr
        bm_ten.faces.new((vt0[k], vt0[kn], vt1[kn], vt1[k]))
    make_obj("Tang_RearBeddingTenon", bm_ten, mat_id=MAT_STOCK_MATCH, col=col,
             meta={"cyl": [1, 0.0, 70.0], "uv_scale": 1.05, "variant_a_only": 1, "smooth_deg": 55.0})

    # 3B) Double-Stepped Nitride Steel Dust-Seal Interface Collar Ring (Y = 32.0..37.4 mm!)
    bm_rg = bmesh.new()
    vr_st = [
        [(x * 1.018, 32.0, max(45.8, min(94.2, z))) for x, z in wrist_xz],
        [(x * 1.044, 33.4, max(46.5, min(93.4, z))) for x, z in wrist_xz],
        [(x * 1.044, 35.8, max(46.8, min(92.8, z))) for x, z in wrist_xz],
        [(x * 1.052, 37.4, max(47.2, min(92.0, z))) for x, z in wrist_xz],
    ]
    vrs = [[bm_rg.verts.new(p) for p in st] for st in vr_st]
    bm_rg.faces.new(list(reversed(vrs[0])))
    bm_rg.faces.new(vrs[-1])
    for si in range(len(vrs) - 1):
        for k in range(nr):
            kn = (k + 1) % nr
            bm_rg.faces.new((vrs[si][k], vrs[si][kn], vrs[si + 1][kn], vrs[si + 1][k]))
    make_obj("Tang_InterfaceCollar", bm_rg, mat_id=MAT_NITRIDE_STEEL, col=col,
             meta={"cyl": [1, 0.0, 70.0], "uv_scale": 1.25, "variant_a_only": 1, "smooth_deg": 48.0})

    # 3C) Smooth Multi-Station CNC Swept Billet Tang Neck (Y = 36.8..112.4 mm!)
    n_ts = 14 if high else 7
    bm_fa = bmesh.new()
    t_rings = []
    for si in range(n_ts + 1):
        u = si / n_ts
        us = u * u * (3.0 - 2.0 * u)
        yy = 36.8 + (112.4 - 36.8) * u
        sc_x = 1.032 * (1.0 - us) + 1.095 * us
        z_hi = 91.5 * (1.0 - us) + 106.2 * us
        z_lo = 47.4 * (1.0 - us) + 48.8 * us
        z_ex = 0.0 * (1.0 - us) + 0.34 * us
        ring_v = [bm_fa.verts.new((max(-25.8, min(25.8, x * sc_x)), yy, max(z_lo, min(z_hi, z + (z - 70.0) * z_ex)))) for x, z in wrist_xz]
        t_rings.append(ring_v)
    bm_fa.faces.new(list(reversed(t_rings[0])))
    bm_fa.faces.new(t_rings[-1])
    for si in range(len(t_rings) - 1):
        for k in range(nr):
            kn = (k + 1) % nr
            bm_fa.faces.new((t_rings[si][k], t_rings[si][kn], t_rings[si + 1][kn], t_rings[si + 1][k]))
    make_obj("Tang_SweptBilletShroud", bm_fa, mat_id=MAT_CHASSIS_GRAPHITE, col=col,
             meta={"cyl": [1, 0.0, 72.0], "uv_scale": 1.30, "variant_a_only": 1, "smooth_deg": 55.0})

    # 3D) Sculpted Curved Tang Cheek Bolsters & Ergonomic Cadex Bilateral Thumb-Rest Shelves
    tb_pts = (
        [(37.0, 52.8), (112.35, 49.0), (112.35, 106.2)]
        + cubic_bezier((112.35, 106.2), (94.0, 104.2), (68.0, 91.5), (37.0, 80.0), n=16 if high else 8, include_end=True)
    )
    tb_loop = rounded_loop_2d(tb_pts, [2.0, 1.4, 1.8] + [0.0] * (17 if high else 9), segs=5 if high else 3)
    for sign in (-1.0, 1.0):
        x0_t, x1_t = (20.8, 25.6) if sign > 0 else (-25.6, -20.8)
        ob_tb = make_extruded_yz(f"Tang_SculptedBolster_{sign}", tb_loop, x0_t, x1_t,
                                 mat_id=MAT_SHROUD_TUNGSTEN, col=col, bevel=0.95 if high else 0.48, segs=bev_s,
                                 meta={"uv_scale": 1.35, "variant_a_only": 1, "cage": 0.60, "depth": 2.2})
        tp_yz = rounded_loop_2d([(50.0, 59.5), (103.0, 58.0), (103.0, 91.5), (62.0, 79.5)], 3.5, segs=arc_s)
        apply_bool(ob_tb, make_extruded_yz(f"_tbp_{sign}", tp_yz,
                                           24.0 if sign > 0 else -27.5, 27.5 if sign > 0 else -24.0, col=col, bevel=0.50 if high else 0.0, segs=2))
        th_pts = (
            cubic_bezier((68.0, 88.5), (84.0, 94.8), (98.0, 99.6), (111.5, 101.2), n=12 if high else 7, include_end=True)
            + [(111.5, 105.6)]
            + cubic_bezier((111.5, 105.6), (96.0, 104.0), (82.0, 99.2), (69.5, 93.0), n=12 if high else 7, include_end=True)
        )
        make_extruded_yz(f"Tang_ErgonomicThumbShelf_{sign}", th_pts,
                         min(sign * 23.8, sign * 26.8), max(sign * 23.8, sign * 26.8),
                         mat_id=MAT_CHASSIS_GRAPHITE, col=col, bevel=0.75 if high else 0.35, segs=bev_s,
                         meta={"uv_scale": 1.30, "variant_a_only": 1})
        add_torx_bolt_x(f"HW_TangBedBolt_{sign}", ob_tb, sign * 24.1, sign, 84.5, 73.5, 2.2, col, high=high, cb_depth=1.10, variant_a=True)
        make_lathe(f"HW_TangDowel_{sign}", [
            (sign * 22.0, 0.0), (sign * 22.0, 1.55), (sign * 24.4, 1.55), (sign * 24.7, 1.15), (sign * 24.7, 0.0)
        ], axis='X', center=(0.0, 62.5, 69.0), segs=24 if high else 12, mat_id=MAT_HARDWARE_SS, col=col,
                   meta={"cyl": [0, 62.5, 69.0], "variant_a_only": 1})

    # 3E) Rear MIL-STD-1913 Top Rail & Arched AI AXMC Receiver Bridge (Y = 108.0..268.0 mm — EXACT Z = 144.83 mm!)
    add_mil1913_rail_top("TopRail_Rear_MIL1913", 108.0, 268.0, TOP_RAIL_CREST_Z, 138.8, col, high=high)
    rb_xz = rounded_loop_2d([(-10.8, 127.0), (10.8, 127.0), (10.2, 139.2), (-10.2, 139.2)], 1.2, segs=4 if high else 2)
    ob_rb = make_extruded_xz("TopRail_ReceiverBridge", rb_xz, 108.0, 268.0, mat_id=MAT_NITRIDE_STEEL, col=col,
                             bevel=0.45 if high else 0.20, segs=2 if high else 1, meta={"uv_scale": 1.25})
    apply_bool(ob_rb, make_cyl("_rbb", (0.0, 100.0, BARREL_Z), (0.0, 276.0, BARREL_Z), 17.6, segs=44 if high else 24, col=col))
    for ry in (152.0, 189.0, 226.0):
        apply_bool(ob_rb, make_stadium_cutter(f"_rba_{ry}", (0.0, ry, 134.8), 'X', 24.0, 4.4, 28.0, col, segs=8 if high else 4))
    for sign in (-1.0, 1.0):
        for ry in (118.0, 256.0):
            add_torx_bolt_x(f"HW_BridgePin_{sign}_{ry}", ob_rb, sign * 10.4, sign, ry, 135.2, 1.5, col, high=high, cb_depth=0.80)


# ==============================================================================
# 4. SET 2 BUILDER: ESR24M_Forend (4K UV SET 2 — TRUNNION + FAIRING + FOREND + G10 + RAILS + NOSE)
# ==============================================================================
def build_forend_set(col, high=True):
    bev_s = 3 if high else 1
    arc_s = 8 if high else 4
    st_s  = 8 if high else 4

    # 4A) Heavy Precision Split-Clamp Barrel-Nut Trunnion Block (Y = 268.0..320.0 mm)
    tr_xz = rounded_loop_2d([
        (-20.2, BELLY_Z), ( 20.2, BELLY_Z),
        ( 28.4,  75.0),   ( 28.4, 127.0),
        ( 22.4, 138.4),   ( 11.2, 141.0),
        (-11.2, 141.0),   (-22.4, 138.4),
        (-28.4, 127.0),   (-28.4,  75.0),
    ], [1.6, 1.6, 2.4, 2.4, 2.6, 1.6, 1.6, 2.6, 2.4, 2.4], segs=6 if high else 3)
    ob_trun = make_extruded_xz("Trun_BarrelNutClampBlock", tr_xz, 268.0, 320.0,
                               mat_id=MAT_SHROUD_TUNGSTEN, col=col, bevel=0.85 if high else 0.42, segs=bev_s,
                               meta={"uv_scale": 1.45, "cage": 0.70, "depth": 2.6})
    apply_bool(ob_trun, make_cyl("_trb", (0.0, 260.0, BARREL_Z), (0.0, 330.0, BARREL_Z), 20.5, segs=48 if high else 24, col=col))

    # 3 Crisp Rounded-Stadium Chamber Cooling Gills w/ 45-deg CNC Chamfers on Upper Trunnion Shoulders
    bm_tg = bmesh.new()
    for sign in (-1.0, 1.0):
        for gy in (279.0, 294.0, 309.0):
            make_beveled_stadium_bm(bm_tg, (sign * 23.6, gy, 133.2), sign, 7.6, 6.2,
                                    sign * 3.8, -sign * 8.0, rot_y_deg=-sign * 34.0, chamfer_mm=0.65 if high else 0.0, segs=st_s)
    apply_bool(ob_trun, make_obj("_tgills", bm_tg, mat_id=MAT_SHROUD_TUNGSTEN, col=col))

    for sign in (-1.0, 1.0):
        apply_bool(ob_trun, make_box(f"_trs_{sign}", 25.0 if sign > 0 else -31.0, 31.0 if sign > 0 else -25.0, 266.0, 322.0, 96.6, 98.2, col=col))
        lp_yz = rounded_loop_2d([(274.5, 77.0), (313.5, 77.0), (313.5, 92.2), (274.5, 92.2)], 3.2, segs=arc_s)
        apply_bool(ob_trun, make_extruded_yz(f"_trlp_{sign}", lp_yz, 26.2 if sign > 0 else -31.0, 31.0 if sign > 0 else -26.2, col=col, bevel=0.45 if high else 0.0, segs=2))
        up_yz = rounded_loop_2d([(274.5, 105.0), (293.0, 105.0), (293.0, 118.5), (274.5, 118.5)], 3.0, segs=arc_s)
        apply_bool(ob_trun, make_extruded_yz(f"_trup_{sign}", up_yz, 26.8 if sign > 0 else -31.0, 31.0 if sign > 0 else -26.8, col=col, bevel=0.45 if high else 0.0, segs=2))

        add_torx_bolt_x(f"HW_TrunPinch1_{sign}", ob_trun, sign * 26.2, sign, 284.5, 84.6, 3.3, col, high=high, cb_depth=1.6)
        add_torx_bolt_x(f"HW_TrunPinch2_{sign}", ob_trun, sign * 26.2, sign, 303.5, 84.6, 3.3, col, high=high, cb_depth=1.6)
        add_torx_bolt_x(f"HW_TrunShear_{sign}",  ob_trun, sign * 26.8, sign, 283.8, 111.8, 2.2, col, high=high, cb_depth=1.1)
        add_flanged_qd_cup_x(f"HW_TrunQD_{sign}", ob_trun, sign * 28.2, sign, 305.5, 111.2, col, high=high)

        # Precision Anti-Rotation Interlocking Index Tab bridging Trunnion -> Forend at Y = 319.5 mm!
        tab_yz = rounded_loop_2d([(315.0, 98.4), (324.5, 98.4), (324.5, 104.5), (315.0, 104.5)], 1.2, segs=4)
        make_extruded_yz(f"Trun_AntiRotKey_{sign}", tab_yz,
                         26.0 if sign > 0 else -28.45, 28.45 if sign > 0 else -26.0,
                         mat_id=MAT_PHOSPHATE_STEEL, col=col, bevel=0.35 if high else 0.16, segs=2, meta={"uv_scale": 1.20})

    # 4B) 24/12-STATION G2 CURVED UPPER ACTION-TO-TRUNNION SHOULDER FAIRING (Y = 250..271.5 mm, per-station rounded!)
    n_uf = 24 if high else 12
    uf_curve = cubic_bezier((250.0, 105.0), (261.0, 106.5), (265.0, 127.0), (271.5, 138.8), n=n_uf, include_end=True)
    bm_uf = bmesh.new()
    uf_rings = []
    uf_cseg = 3 if high else 1
    for idx_u, (uy, uz_hi) in enumerate(uf_curve):
        t = idx_u / (len(uf_curve) - 1)
        ts = t * t * (3.0 - 2.0 * t)
        w_out = 26.1 * (1.0 - ts) + 28.1 * ts
        w_sh  = 21.8 * (1.0 - ts) + 22.4 * ts
        w_top = 10.6 * (1.0 - ts) + 11.2 * ts
        uz_mid = 102.0 * (1.0 - ts) + 126.0 * ts
        uz_lo  = 101.2
        base_8 = [
            (-w_out, uz_lo), (w_out, uz_lo),
            (w_out, min(uz_mid, uz_hi - 0.6)), (w_sh, uz_hi - 1.2), (w_top, uz_hi),
            (-w_top, uz_hi), (-w_sh, uz_hi - 1.2), (-w_out, min(uz_mid, uz_hi - 0.6)),
        ]
        ring_2d = []
        for i8 in range(8):
            p_pr, p_cu, p_nx = Vector(base_8[(i8 - 1) % 8]), Vector(base_8[i8]), Vector(base_8[(i8 + 1) % 8])
            r_c = 1.6 if i8 in (2, 3, 6, 7) else 0.6
            u1, u2 = (p_pr - p_cu).normalized(), (p_nx - p_cu).normalized()
            ang = math.acos(max(-0.999, min(0.999, u1.dot(u2))))
            d_c = min(r_c / math.tan(ang * 0.5), (p_pr - p_cu).length * 0.38, (p_nx - p_cu).length * 0.38)
            r_eff = d_c * math.tan(ang * 0.5)
            t1, t2 = p_cu + u1 * d_c, p_cu + u2 * d_c
            ctr = p_cu + (u1 + u2).normalized() * (r_eff / math.sin(ang * 0.5))
            a1, a2 = math.atan2(t1.y - ctr.y, t1.x - ctr.x), math.atan2(t2.y - ctr.y, t2.x - ctr.x)
            da = a2 - a1
            while da > pi: da -= tau
            while da < -pi: da += tau
            for k in range(uf_cseg + 1):
                a = a1 + da * (k / uf_cseg)
                ring_2d.append((ctr.x + r_eff * cos(a), ctr.y + r_eff * sin(a)))
        uf_rings.append([bm_uf.verts.new((x, uy, z)) for x, z in ring_2d])
    bm_uf.faces.new(list(reversed(uf_rings[0])))
    bm_uf.faces.new(uf_rings[-1])
    for i in range(len(uf_rings) - 1):
        r0, r1 = uf_rings[i], uf_rings[i + 1]
        nr = len(r0)
        for k in range(nr):
            kn = (k + 1) % nr
            bm_uf.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    ob_uf = make_obj("Trun_SweptUpperFairing", bm_uf, mat_id=MAT_SHROUD_TUNGSTEN, col=col,
                     meta={"uv_scale": 1.35, "cage": 0.60, "depth": 2.2, "smooth_deg": 55.0})
    apply_bool(ob_uf, make_cyl("_ufb", (0.0, 244.0, BARREL_Z), (0.0, 278.0, BARREL_Z), 18.0, segs=48 if high else 24, col=col))
    apply_bool(ob_uf, make_box("_uft", -10.8, 10.8, 246.0, 274.0, 138.6, 146.0, col=col))

    # Internal Nitride Barrel-Nut Lock Collar
    make_lathe("Trun_InternalBarrelNut", [(318.0, 17.5), (318.0, 23.0), (321.5, 23.0), (322.2, 21.8), (322.2, 17.5)],
               axis='Y', center=(0.0, 0.0, BARREL_Z), segs=44 if high else 20, mat_id=MAT_NITRIDE_STEEL, col=col,
               meta={"cyl": [1, 0.0, BARREL_Z], "uv_scale": 0.70})

    # 4C) Inner Concentric Dark Thermal Barrel Liner
    ob_lin = make_cyl("Fore_InnerThermalLiner", (0.0, 323.0, BARREL_Z), (0.0, 587.0, BARREL_Z), 21.4,
                      segs=44 if high else 20, mat_id=MAT_CAVITY_DARK, col=col,
                      meta={"cyl": [1, 0.0, BARREL_Z], "uv_scale": 0.55})
    apply_bool(ob_lin, make_cyl("_lbore", (0.0, 318.0, BARREL_Z), (0.0, 594.0, BARREL_Z), 19.3, segs=44 if high else 20, col=col))
    bm_lc = bmesh.new()
    for ly in (348.0, 396.0, 444.0, 492.0, 540.0):
        make_beveled_stadium_bm(bm_lc, (0.0, ly, BARREL_Z + 3.5), 1.0, 32.0, 11.5, 26.0, -26.0, chamfer_mm=0.0, segs=6 if high else 3)
    apply_bool(ob_lin, make_obj("_lslots", bm_lc, mat_id=MAT_CAVITY_DARK, col=col))

    # 4D) Lower Monolithic 7075-T6 Billet Forend Spine (Z = 65.80..103.6 mm, Y = 320..591 mm)
    lo_xz = rounded_loop_2d([
        (-19.6, BELLY_Z), ( 19.6, BELLY_Z),
        ( 25.0,  71.4),   ( 27.6,  79.8),
        ( 27.6, 103.6),   ( 23.4, 103.6),
        ( 23.4,  81.2),   ( 20.6,  73.8),
        ( 16.4,  70.0),   (-16.4,  70.0),
        (-20.6,  73.8),   (-23.4,  81.2),
        (-23.4, 103.6),   (-27.6, 103.6),
        (-27.6,  79.8),   (-25.0,  71.4),
    ], [1.2, 1.2, 2.2, 2.2, 0.5, 0.5, 1.5, 1.5, 1.2, 1.2, 1.5, 1.5, 0.5, 0.5, 2.2, 2.2], segs=5 if high else 3)
    ob_lo = make_extruded_xz("Fore_LowerBilletSpine", lo_xz, 320.0, 591.0,
                             mat_id=MAT_CHASSIS_GRAPHITE, col=col, bevel=0.58 if high else 0.28, segs=bev_s,
                             meta={"uv_scale": 1.40, "cage": 0.70, "depth": 2.6})
    for sign in (-1.0, 1.0):
        gb_yz = rounded_loop_2d([(328.0, 80.5), (448.0, 80.5), (448.0, 98.8), (328.0, 98.8)], 3.8, segs=arc_s)
        apply_bool(ob_lo, make_extruded_yz(f"_lgb_{sign}", gb_yz, 25.6 if sign > 0 else -30.5, 30.5 if sign > 0 else -25.6, col=col, bevel=0.45 if high else 0.0, segs=2))
        mt_yz = rounded_loop_2d([(458.0, 82.0), (582.0, 82.0), (582.0, 97.4), (458.0, 97.4)], 3.6, segs=arc_s)
        apply_bool(ob_lo, make_extruded_yz(f"_lmt_{sign}", mt_yz, 25.8 if sign > 0 else -30.5, 30.5 if sign > 0 else -25.8, col=col, bevel=0.45 if high else 0.0, segs=2))

    bm_lm = bmesh.new()
    for sign in (-1.0, 1.0):
        for fy in (480.0, 520.0, 560.0):
            make_beveled_stadium_bm(bm_lm, (0.0, fy, 89.7), sign, 31.6, 7.0,
                                    sign * 25.8, sign * 19.5, chamfer_mm=0.80 if high else 0.0, segs=st_s)
    apply_bool(ob_lo, make_obj("_lmlok", bm_lm, mat_id=MAT_CHASSIS_GRAPHITE, col=col))
    for by in (344.0, 384.0, 524.0, 564.0):
        apply_bool(ob_lo, make_stadium_cutter(f"_bp_{by}", (0.0, by, BELLY_Z + 2.5), 'Z', 28.0, 11.5, 16.0, col, segs=st_s))

    # Integrated Full-Length 45-deg Arca-Swiss Dovetail Rails + Stainless Safety Stop Screws (EXACT Z = 65.80 mm!)
    for sign in (-1.0, 1.0):
        arca_xz = [(sign * 15.2, BELLY_Z + 0.03), (sign * 20.6, BELLY_Z + 0.03), (sign * 18.6, BELLY_Z + 3.2), (sign * 15.2, BELLY_Z + 3.2)]
        make_extruded_xz(f"Fore_ArcaDovetail_{sign}", arca_xz if sign > 0 else list(reversed(arca_xz)),
                         322.0, 588.0, mat_id=MAT_NITRIDE_STEEL, col=col, bevel=0.22 if high else 0.0, segs=2, meta={"uv_scale": 1.05})
    for ay in (328.0, 582.0):
        make_cyl(f"HW_ArcaSafetyStop_{ay}", (0.0, ay, BELLY_Z), (0.0, ay, BELLY_Z + 2.0), 2.1, segs=20 if high else 10,
                 bevel=0.16 if high else 0.0, mat_id=MAT_HARDWARE_SS, col=col, meta={"cyl": [2, 0.0, ay]})

    # 4E) Contoured Low-Profile Matte Dielectric G10 Grip Skins (22 fine 18° ribs on HP -> baked crisp into 4K NormalDX + AO!)
    for sign in (-1.0, 1.0):
        skin_yz = rounded_loop_2d([(330.5, 81.4), (445.5, 81.4), (445.5, 97.9), (330.5, 97.9)], 3.4, segs=arc_s)
        x0_s, x1_s = (25.4, 28.15) if sign > 0 else (-28.15, -25.4)
        ob_sk = make_extruded_yz(f"Fore_G10GripSkin_{sign}", skin_yz, x0_s, x1_s,
                                 mat_id=MAT_G10_POLYMER, col=col, bevel=0.85 if high else 0.45, segs=bev_s,
                                 meta={"uv_scale": 1.65, "cage": 0.90, "depth": 3.0})
        if high:
            bm_r = bmesh.new()
            for ry in np.linspace(338.0, 438.0, 22):
                if abs(ry - 358.0) < 6.2 or abs(ry - 418.0) < 6.2:
                    continue
                r_yz = rounded_loop_2d([
                    (float(ry) - 0.55 - 1.6, 83.2), (float(ry) + 0.55 - 1.6, 83.2),
                    (float(ry) + 0.55 + 1.6, 96.1), (float(ry) - 0.55 + 1.6, 96.1),
                ], 0.35, segs=3)
                rx0, rx1 = (26.85, 29.20) if sign > 0 else (-29.20, -26.85)
                v0 = [bm_r.verts.new((rx0, y, z)) for y, z in r_yz]
                v1 = [bm_r.verts.new((rx1, y, z)) for y, z in r_yz]
                nr = len(r_yz)
                bm_r.faces.new(list(reversed(v0)))
                bm_r.faces.new(v1)
                for i in range(nr):
                    j = (i + 1) % nr
                    bm_r.faces.new((v0[i], v0[j], v1[j], v1[i]))
            apply_bool(ob_sk, make_obj(f"_gr_{sign}", bm_r, mat_id=MAT_G10_VALLEY, col=col))
            # Tag recessed groove valleys as MAT_G10_VALLEY for crisp dark tactical groove contrast!
            me_s = ob_sk.data
            m_arr = np.full(len(me_s.polygons), MAT_G10_POLYMER, dtype=np.int32)
            for pi_i, poly in enumerate(me_s.polygons):
                cx = abs(poly.center.x)
                if 26.6 < cx < 27.65 and 82.8 < poly.center.z < 96.5:
                    m_arr[pi_i] = MAT_G10_VALLEY
            me_s.attributes["mat_id"].data.foreach_set("value", m_arr)

        for sy in (358.0, 418.0):
            if high:
                apply_bool(ob_sk, make_cyl(f"_gcb_{sign}_{sy}", (sign * 26.5, sy, 89.65), (sign * 29.0, sy, 89.65), 3.6, segs=28, col=col))
            make_lathe(f"HW_G10Escutcheon_{sign}_{sy}", [
                (sign * 26.6, 2.2), (sign * 26.6, 3.5), (sign * 28.05, 3.5), (sign * 28.22, 3.15), (sign * 28.22, 2.35), (sign * 26.6, 2.2)
            ], axis='X', center=(0.0, sy, 89.65), segs=28 if high else 14, mat_id=MAT_PHOSPHATE_STEEL, col=col, meta={"cyl": [0, sy, 89.65], "uv_scale": 1.20})
            add_torx_bolt_x(f"HW_G10Screw_{sign}_{sy}", None, sign * 28.15, sign, sy, 89.65, 2.15, col, high=high, cb_depth=1.20)

    # 4F) Upper Warm-Tungsten Exoskeleton Thermal Shroud (Z = 104.7..140.8 mm, Y = 320..591 mm)
    up_xz = rounded_loop_2d([
        (-27.6, 104.7), (-27.6, 126.8), (-22.0, 137.8), (-10.6, 140.8),
        ( 10.6, 140.8), ( 22.0, 137.8), ( 27.6, 126.8), ( 27.6, 104.7),
        ( 23.4, 104.7), ( 23.4, 125.0), ( 18.8, 134.2), (  9.2, 136.6),
        ( -9.2, 136.6), (-18.8, 134.2), (-23.4, 125.0), (-23.4, 104.7),
    ], [0.5, 2.2, 2.4, 1.4, 1.4, 2.4, 2.2, 0.5, 0.5, 1.6, 1.6, 1.0, 1.0, 1.6, 1.6, 0.5], segs=5 if high else 3)
    ob_up = make_extruded_xz("Fore_UpperTungstenShroud", up_xz, 320.0, 591.0,
                             mat_id=MAT_SHROUD_TUNGSTEN, col=col, bevel=0.58 if high else 0.28, segs=bev_s,
                             meta={"uv_scale": 1.40, "cage": 0.70, "depth": 2.6})
    for sign in (-1.0, 1.0):
        y_ec = 582.0 if sign > 0 else 538.0
        uc_yz = rounded_loop_2d([(328.0, 110.2), (y_ec, 110.2), (y_ec, 125.4), (328.0, 125.4)], 3.6, segs=arc_s)
        apply_bool(ob_up, make_extruded_yz(f"_uch_{sign}", uc_yz, 25.8 if sign > 0 else -30.5, 30.5 if sign > 0 else -25.8, col=col, bevel=0.45 if high else 0.0, segs=2))

    bm_uv = bmesh.new()
    for vy in (350.0, 392.0, 434.0, 476.0, 518.0, 560.0):
        for sign in (-1.0, 1.0):
            make_beveled_stadium_bm(bm_uv, (sign * 22.8, vy, 132.8), sign, 27.0, 7.2,
                                    sign * 3.2, -sign * 8.0, rot_y_deg=-sign * 34.0, chamfer_mm=0.75 if high else 0.0, segs=st_s)
            if sign > 0 and vy >= 470.0: continue
            if sign < 0 and vy >= 540.0: continue
            make_beveled_stadium_bm(bm_uv, (0.0, vy, 117.8), sign, 28.0, 7.6,
                                    sign * 25.8, sign * 19.5, chamfer_mm=0.80 if high else 0.0, segs=st_s)
    apply_bool(ob_up, make_obj("_uvents", bm_uv, mat_id=MAT_SHROUD_TUNGSTEN, col=col))
    add_flanged_qd_cup_x("HW_ForePortQD", ob_up, -27.4, -1.0, 558.0, 117.6, col, high=high)

    # 4G) REFINED INTERLOCKING T-KEY DOVETAIL SEAM CLAMPS (衔接键精修: 6 组带倒角肩台与微限位槽的一体锁紧键!)
    for sign in (-1.0, 1.0):
        for ly in (330.0, 452.0, 578.0):
            # Stepped octagonal/T-key precision clamping boss bridging upper shroud <-> lower spine across Z=104.2 mm!
            lk_yz = rounded_loop_2d([
                (ly - 6.4, 100.2), (ly - 4.2, 99.0), (ly + 4.2, 99.0), (ly + 6.4, 100.2),
                (ly + 6.4, 108.2), (ly + 4.2, 109.4), (ly - 4.2, 109.4), (ly - 6.4, 108.2),
            ], 1.1, segs=4 if high else 2)
            ob_lk = make_extruded_yz(f"Fore_SeamInterlockKey_{sign}_{ly}", lk_yz,
                                     25.4 if sign > 0 else -28.05, 28.05 if sign > 0 else -25.4,
                                     mat_id=MAT_PHOSPHATE_STEEL, col=col, bevel=0.42 if high else 0.20, segs=2,
                                     meta={"uv_scale": 1.35, "cage": 0.55, "depth": 2.0})
            if high:
                # Subtle precision alignment witness groove cut across upper/lower mating centerline
                apply_bool(ob_lk, make_box(f"_lkw_{sign}_{ly}",
                                           27.6 if sign > 0 else -28.5, 28.5 if sign > 0 else -27.6,
                                           ly - 6.8, ly + 6.8, 103.85, 104.55, col=col))
            add_torx_bolt_x(f"HW_SeamLock_{sign}_{ly}", ob_lk, sign * 28.00, sign, ly, 104.2, 1.9, col, high=high, cb_depth=1.05)

    # 4H) Forward MIL-STD-1913 Top Rail (Y = 268.0..614.0 mm — EXACT Z = 144.83 mm!) & Starboard 8-Slot 1913 Rail (X = +36.0 mm!)
    add_mil1913_rail_top("TopRail_Forend_MIL1913", 268.0, FOREND_NOSE_Y, TOP_RAIL_CREST_Z, 138.8, col, high=high)
    add_mil1913_rail_side("RightRail_MIL1913_8Slot", 25.8, RIGHT_RAIL_X, RIGHT_RAIL_Y0, RIGHT_RAIL_Y1, RIGHT_RAIL_Z, col, high=high)
    for ry in (500.5, 561.5):
        add_torx_bolt_x(f"HW_RightRailBolt_{ry}", None, RIGHT_RAIL_X - 1.35, 1.0, ry, RIGHT_RAIL_Z, 2.0, col, high=high, cb_depth=1.0)

    # 4I) Precision Bolted Twin-Tier Rounded Aerospace Nose Cap + 6-Notch Turned Ø37.0 mm Muzzle Crown!
    nc_xz = rounded_loop_2d([
        (-19.8, BELLY_Z), ( 19.8, BELLY_Z),
        ( 25.4,  71.8),   ( 28.2,  80.2),
        ( 28.2, 127.0),   ( 22.4, 138.2),
        ( 10.8, 141.0),   (-10.8, 141.0),
        (-22.4, 138.2),   (-28.2, 127.0),
        (-28.2,  80.2),   (-25.4,  71.8),
    ], [1.6, 1.6, 2.4, 2.4, 2.4, 2.4, 1.4, 1.4, 2.4, 2.4, 2.4, 2.4], segs=6 if high else 3)
    ob_nc = make_extruded_xz("Nose_BoltedBilletCap", nc_xz, 591.0, 610.0,
                             mat_id=MAT_SHROUD_TUNGSTEN, col=col, bevel=0.95 if high else 0.45, segs=bev_s,
                             meta={"uv_scale": 1.40, "cage": 0.65, "depth": 2.4})
    apply_bool(ob_nc, make_cyl("_ncb", (0.0, 584.0, BARREL_Z), (0.0, 620.0, BARREL_Z), 20.6, segs=48 if high else 24, col=col))
    apply_bool(ob_nc, make_box("_ncs", -15.5, 15.5, 605.0, 616.0, 65.0, 86.0, col=col, bevel=1.0 if high else 0.4, segs=2))

    br_xz = rounded_loop_2d([
        (-21.0,  91.0), ( 21.0,  91.0),
        ( 26.2, 101.0), ( 26.2, 125.5),
        ( 20.8, 136.2), ( 10.6, 139.2),
        (-10.6, 139.2), (-20.8, 136.2),
        (-26.2, 125.5), (-26.2, 101.0),
    ], [2.4, 2.4, 2.6, 2.6, 2.4, 1.4, 1.4, 2.4, 2.6, 2.6], segs=6 if high else 3)
    ob_br = make_extruded_xz("Nose_FrontMuzzleBrow", br_xz, 608.5, FOREND_NOSE_Y,
                             mat_id=MAT_CHASSIS_GRAPHITE, col=col, bevel=0.80 if high else 0.40, segs=bev_s,
                             meta={"uv_scale": 1.35})
    apply_bool(ob_br, make_cyl("_brb", (0.0, 604.0, BARREL_Z), (0.0, 620.0, BARREL_Z), 20.6, segs=48 if high else 24, col=col))

    crown_prof = [
        (593.0, 18.5), (593.0, 21.2), (610.5, 21.2), (613.5, 20.5),
        (614.0, 19.6), (614.0, 19.0), (613.0, 18.5), (593.0, 18.5),
    ]
    ob_cr = make_lathe("Nose_ConcentricMuzzleCrown", crown_prof, axis='Y', center=(0.0, 0.0, BARREL_Z),
                       segs=56 if high else 28, mat_id=MAT_PHOSPHATE_STEEL, col=col,
                       meta={"cyl": [1, 0.0, BARREL_Z], "uv_scale": 1.35, "cage": 0.55, "depth": 2.2})
    if high:
        bm_sp = bmesh.new()
        for k in range(6):
            a = k * tau / 6.0 + pi / 6.0
            M_sp = Matrix.Translation((20.8 * cos(a), 613.2, BARREL_Z + 20.8 * sin(a))) @ Matrix.Rotation(a, 4, 'Y')
            bmesh.ops.create_cube(bm_sp, size=1.0, matrix=M_sp @ Matrix.Diagonal((3.4, 3.6, 2.6, 1.0)))
        apply_bool(ob_cr, make_obj("_crn", bm_sp, mat_id=MAT_PHOSPHATE_STEEL, col=col), op='DIFFERENCE')

    for sign in (-1.0, 1.0):
        add_torx_bolt_x(f"HW_NoseBoltTop_{sign}", ob_nc, sign * 28.1, sign, 600.5, 117.5, 2.0, col, high=high, cb_depth=1.2)
        add_torx_bolt_x(f"HW_NoseBoltBot_{sign}", ob_nc, sign * 28.1, sign, 600.5,  89.5, 2.0, col, high=high, cb_depth=1.2)


# ==============================================================================
# 5. BUILD BOTH HIGH & LOW FOR RECEIVER & FOREND, EXPORT NPZ + MASTER .BLEND!
# ==============================================================================
def main():
    clear_scene()
    c_rh = ensure_col("ESR24M_Receiver_High")
    c_rl = ensure_col("ESR24M_Receiver_Low")
    c_fh = ensure_col("ESR24M_Forend_High")
    c_fl = ensure_col("ESR24M_Forend_Low")

    print("[1/4] Building ESR24M_Receiver High-Poly...", flush=True)
    build_receiver_set(c_rh, high=True)
    print("[2/4] Building ESR24M_Receiver Low-Poly...", flush=True)
    build_receiver_set(c_rl, high=False)
    print("[3/4] Building ESR24M_Forend High-Poly...", flush=True)
    build_forend_set(c_fh, high=True)
    print("[4/4] Building ESR24M_Forend Low-Poly...", flush=True)
    build_forend_set(c_fl, high=False)

    # Save clean editable Production Master .blend on F: drive BEFORE NPZ export!
    master_blend = PROD_ROOT / "M24_ESR24M_Production_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
    print(f"SAVED_MASTER_BLEND: {master_blend} ({time.time()-t0:.1f}s)", flush=True)

    # Export clean triangulated NPZ + metadata for both sets (preserving variant_a_only flag!)
    def export_set(col_hi, col_lo, out_dir):
        t_hi = export_collection_to_npz(col_hi, out_dir / "high.npz", out_dir / "high_meta.json")
        t_lo = export_collection_to_npz(col_lo, out_dir / "low.npz",  out_dir / "low_meta.json")
        # Persist variant_a_only flag into low_meta.json so Variant B export cleanly drops Tang!
        va_names = {ob.name.split(".")[0] for ob in col_lo.objects if ob.get("variant_a_only", 0)}
        lm = json.loads((out_dir / "low_meta.json").read_text(encoding="utf-8"))
        for r in lm:
            r["variant_a_only"] = 1 if r["name"] in va_names else 0
        (out_dir / "low_meta.json").write_text(json.dumps(lm, indent=2), encoding="utf-8")
        return t_hi, t_lo

    rh_t, rl_t = export_set(c_rh, c_rl, WORK_ROOT / "Receiver")
    fh_t, fl_t = export_set(c_fh, c_fl, WORK_ROOT / "Forend")

    # Verify exact combined bounds of Low-Poly Variant A!
    dr = np.load(WORK_ROOT / "Receiver" / "low.npz")["p"]
    df = np.load(WORK_ROOT / "Forend"   / "low.npz")["p"]
    all_p = np.vstack([dr, df])
    summary = {
        "Receiver": {"high_tris": rh_t, "low_tris": rl_t},
        "Forend":   {"high_tris": fh_t, "low_tris": fl_t},
        "Total_VariantA_Low_Tris": rl_t + fl_t,
        "Total_High_Tris": rh_t + fh_t,
        "bounds_mm": {
            "X": [round(float(all_p[:, 0].min()), 2), round(float(all_p[:, 0].max()), 2)],
            "Y": [round(float(all_p[:, 1].min()), 2), round(float(all_p[:, 1].max()), 2)],
            "Z": [round(float(all_p[:, 2].min()), 2), round(float(all_p[:, 2].max()), 2)],
        },
        "seconds": round(time.time() - t0, 1),
    }
    (PROD_ROOT / "hilo_build_manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("HILO_BUILD_DONE " + json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
