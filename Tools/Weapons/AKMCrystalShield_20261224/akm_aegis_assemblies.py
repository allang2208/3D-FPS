r"""AKM 魔晶护盾系统 R7 (AEGIS-74MC) — 8 大层级高精度写实军工 CNC 子装配建模器。

完全杜绝旧版 R6 的"圆筒塑料包壳 + 平面大理石蓝条贴纸"廉价感：
  01_Receiver_BilletBody           — 保留 AKM 真实机匣骨相（CNC 轻量化侧槽、跨销、抛壳窗/保险拨片精确净空、扩口双螺 CNC 弹匣井、QD 尾座）
  02_DustCover_ConduitAndTopRear   — 棱面铰链机匣盖 + 1P 尾侧三格蓝晶充能表 + 顶侧钛金卡扣导能棱柱 + 顶后 21 槽真 1913 轨 (Z=97.60)
  03_TrunnionBridge_SightBlock     — 重型钛钢阶梯燕尾衔接鞍座（完整避让原厂照门/抬起机瞄走廊 + 3 颗沉头 Torx T25 + 钴蓝定位键）
  04_Handguard_OctagonalExoskeleton— 分体八角 CNC 浮置护木（45°倒角深窗、下斜 8 段圆弧散热/M-LOK 槽、内层深磷化多孔隔热衬套）
  05_ClampingBridges_Hardware      — 前/中/后 3 组重型锁紧环桥 + 阶梯燕尾锁扣 + 全枪 6 瓣梅花 Torx 沉头螺栓阵列
  06_CrystalCores_ForwardProjectors— 多切面 3D 皇家蓝宝石魔晶棱柱芯 + 钛金抓爪压桥 + 枪口双侧 45° 护盾投射发射罩与六角蓝晶透镜
  07_ForwardAndTacticalRails       — 顶前 22 槽 (Z=98.60) + 全长下底 25 槽 (Z=7.60) + 右侧 3 点位螺栓锁紧 11 槽 (X=-30.90, Z=41.00) 真 1913 轨
  08_LaserMarkings                 — 军规激光蚀刻铭文（AEGIS-74MC // 7.62x39 · T25 45 IN-LBS）
"""
from math import cos, sin, radians
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

from akm_aegis_common import (
    MM, X_C, COVER_RAIL_CREST_Z, FORE_RAIL_CREST_Z, LOWER_RAIL_CREST_Z,
    RIGHT_RAIL_CREST_X, RIGHT_RAIL_CTR_Z, RIGHT_RAIL_Y0, RIGHT_RAIL_Y1,
    ue_pt, ensure_collection, rounded_loop_2d, finalize_mesh_obj, apply_bool,
    add_box_ue, add_extrude_xz_ue, add_loft_xz_ue, add_extrude_yz_ue, add_cyl_ue,
    add_torx_bolt_x_ue, add_mil1913_rail_z_ue, add_mil1913_rail_right_ue,
    add_faceted_crystal_prism_ue, generate_aegis_decal_png, make_laser_decal_mat,
    add_decal_quad_x_ue,
)


def _oct_profile(half_w, z_bot, z_top, bev_bot=10.5, bev_top=12.5, x_c=X_C):
    """Crisp chamfered 8-facet CNC octagonal cross-section (CCW in UE XZ plane)."""
    return [
        (x_c - half_w + bev_bot, z_bot),
        (x_c + half_w - bev_bot, z_bot),
        (x_c + half_w,           z_bot + bev_bot),
        (x_c + half_w,           z_top - bev_top),
        (x_c + half_w - bev_top, z_top),
        (x_c - half_w + bev_top, z_top),
        (x_c - half_w,           z_top - bev_top),
        (x_c - half_w,           z_bot + bev_bot),
    ]


def _make_stadium_cutter_x_bm(bm, y_c, z_c, len_y, height_z, x_in, x_out, sign_x, chamfer_mm=1.0, segs=6):
    """Add a CNC rounded stadium slot + 45-deg exterior chamfer flare along UE X into bm."""
    hy, hz = 0.5 * len_y, 0.5 * height_z
    r = min(hy * 0.85, hz * 0.94)
    pts_in = rounded_loop_2d([(-hy, -hz), (hy, -hz), (hy, hz), (-hy, hz)], r, segs=segs)

    def push_prism(pts, xa, xb):
        va = [bm.verts.new(ue_pt(xa, y_c + y, z_c + z)) for y, z in pts]
        vb = [bm.verts.new(ue_pt(xb, y_c + y, z_c + z)) for y, z in pts]
        n = len(pts)
        bm.faces.new(va)
        bm.faces.new(list(reversed(vb)))
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((va[i], vb[i], vb[j], va[j]))

    push_prism(pts_in, min(x_in, x_out), max(x_in, x_out))
    if chamfer_mm > 0.05:
        n = len(pts_in)
        offs = []
        for i in range(n):
            p0 = Vector(pts_in[(i - 1) % n])
            p1 = Vector(pts_in[i])
            p2 = Vector(pts_in[(i + 1) % n])
            t1 = (p1 - p0).normalized()
            t2 = (p2 - p1).normalized()
            n1 = Vector((t1.y, -t1.x))
            n2 = Vector((t2.y, -t2.x))
            nn = (n1 + n2).normalized()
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
        bm.faces.new(va)
        bm.faces.new(list(reversed(vc)))
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((va[i], vb[i], vb[j], va[j]))
            bm.faces.new((vb[i], vc[i], vc[j], vb[j]))


def _make_angled_slot_cutter(name, x_c, y_c, z_c, len_y, width_w, depth_d, roll_deg, coll):
    """Build a rounded stadium cutter rotated around UE +Y axis (for 45-deg octagonal upper/lower bevels!)."""
    hy, hw = 0.5 * len_y, 0.5 * width_w
    r = min(hy * 0.85, hw * 0.92)
    pts = rounded_loop_2d([(-hy, -hw), (hy, -hw), (hy, hw), (-hy, hw)], r, segs=6)
    bm = bmesh.new()
    hd = 0.5 * depth_d
    # In Blender local frame: X=thickness(d), Y=-len_y, Z=width(w), then rotate about Blender Y
    M = Matrix.Translation(ue_pt(x_c, y_c, z_c)) @ Euler((0.0, radians(roll_deg), 0.0), 'XYZ').to_matrix().to_4x4()
    v0 = [bm.verts.new(M @ Vector((-hd * MM, -y * MM, w * MM))) for y, w in pts]
    v1 = [bm.verts.new(M @ Vector(( hd * MM, -y * MM, w * MM))) for y, w in pts]
    n = len(pts)
    bm.faces.new(list(reversed(v0)))
    bm.faces.new(v1)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v0[i], v0[j], v1[j], v1[i]))
    return finalize_mesh_obj(name, bm, None, coll, smooth=False)


def build_aegis74mc_chassis(mats, work_dir: Path):
    """Build all 8 hierarchical CAD sub-assemblies of AEGIS-74MC (Concept R1)."""
    root_col = ensure_collection('AEGIS74MC_R7_Chassis')
    sub_cols = {
        '01_Receiver_BilletBody':            ensure_collection('01_Receiver_BilletBody', root_col),
        '02_DustCover_ConduitAndTopRear':    ensure_collection('02_DustCover_ConduitAndTopRear', root_col),
        '03_TrunnionBridge_SightBlock':      ensure_collection('03_TrunnionBridge_SightBlock', root_col),
        '04_Handguard_OctagonalExoskeleton': ensure_collection('04_Handguard_OctagonalExoskeleton', root_col),
        '05_ClampingBridges_Hardware':       ensure_collection('05_ClampingBridges_Hardware', root_col),
        '06_CrystalCores_ForwardProjectors': ensure_collection('06_CrystalCores_ForwardProjectors', root_col),
        '07_ForwardAndTacticalRails':        ensure_collection('07_ForwardAndTacticalRails', root_col),
        '08_LaserMarkings':                  ensure_collection('08_LaserMarkings', root_col),
    }

    M_CH  = mats['GRAPHITE_CHASSIS']
    M_TI  = mats['TITANIUM_CLAMP']
    M_RL  = mats['RAIL_ANODIZE']
    M_LN  = mats['LINER_PHOSPHATE']
    M_CB  = mats['COBALT_KEY']
    M_TX  = mats['TORX_STEEL']
    M_TD  = mats['TORX_DARK']
    M_CR  = mats['BF_CRYSTAL']

    crystal_objs = []

    # ==========================================================================
    # 01. RECEIVER BILLET BODY (AUTHENTIC AKM GEOMETRY + CNC RELIEF + MAGWELL)
    # ==========================================================================
    c01 = sub_cols['01_Receiver_BilletBody']

    # Port (+X) full-height billet AKM receiver side armor slab (X = +17.5..+22.6, Y = -96..+196)
    port_wall_yz = rounded_loop_2d([
        (-96.0, 10.5), (196.0, 10.5), (196.0, 68.0),
        (164.0, 68.0), (156.0, 56.5), (-82.0, 56.5), (-96.0, 49.0),
    ], [2.5, 2.5, 2.5, 2.0, 3.0, 3.0, 3.0], segs=5)
    ob_rec_l = add_extrude_yz_ue('Rec_Wall_Port', port_wall_yz, X_C + 16.4, X_C + 21.8, M_CH, c01, bevel_mm=0.55, segs=2)

    # Mill deep CNC stepped lightening pockets on Port (+X) receiver wall
    bm_cut_l = bmesh.new()
    _make_stadium_cutter_x_bm(bm_cut_l, -28.0, 35.0, 74.0, 18.0, X_C + 19.6, X_C + 23.0, +1.0, chamfer_mm=1.0)
    _make_stadium_cutter_x_bm(bm_cut_l,  96.0, 38.0, 114.0, 20.0, X_C + 19.8, X_C + 23.0, +1.0, chamfer_mm=1.0)
    apply_bool(ob_rec_l, finalize_mesh_obj('_cut_rec_l', bm_cut_l, None, c01, smooth=False))

    # Port (+X) raised CNC nameplate boss & AKM side-rail dovetail reinforcing rib
    boss_l = rounded_loop_2d([(20.0, 26.5), (144.0, 26.5), (150.0, 31.5), (150.0, 47.0), (144.0, 50.0), (20.0, 50.0)], 2.2, segs=4)
    add_extrude_yz_ue('Rec_NameplateBoss_Port', boss_l, X_C + 19.4, X_C + 22.3, M_TI, c01, bevel_mm=0.45, segs=2)

    # Starboard (-X) AKM receiver wall: strictly clears ejection port (Y=62..196, Z>49.5) AND selector arm!
    stbd_wall_yz = rounded_loop_2d([
        (-96.0, 10.5), (196.0, 10.5), (196.0, 49.0),
        (56.0, 49.0), (46.0, 56.5), (-82.0, 56.5), (-96.0, 49.0),
    ], [2.5, 2.5, 2.5, 3.0, 3.0, 3.0, 3.0], segs=5)
    ob_rec_r = add_extrude_yz_ue('Rec_Wall_Stbd', stbd_wall_yz, X_C - 21.8, X_C - 16.4, M_CH, c01, bevel_mm=0.55, segs=2)

    # Mill authentic AKM dimple & CNC pocket on Starboard (-X) receiver wall
    bm_cut_r = bmesh.new()
    _make_stadium_cutter_x_bm(bm_cut_r, -32.0, 34.0, 68.0, 16.0, X_C - 19.8, X_C - 23.0, -1.0, chamfer_mm=0.9)
    _make_stadium_cutter_x_bm(bm_cut_r, 118.0, 34.0, 46.0, 11.0, X_C - 19.6, X_C - 23.0, -1.0, chamfer_mm=0.9)
    apply_bool(ob_rec_r, finalize_mesh_obj('_cut_rec_r', bm_cut_r, None, c01, smooth=False))

    # Starboard selector pivot collar + machined titanium ejection-port lower deflector rail
    add_cyl_ue('Rec_SelectorPivot_Stbd', (X_C - 22.0, -28.5, 47.8), 4.6, 2.0, M_TI, c01, segs=24, axis='X', bevel_mm=0.35)
    add_box_ue('Rec_EjectLowerLip_Stbd', X_C - 22.4, X_C - 18.0, 54.0, 194.0, 47.5, 51.0, M_TI, c01, bevel_mm=0.45)

    # Rear trunnion titanium stock collar & QD sling cup (both sides, Y=-97..-70)
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        x0 = X_C + sx * 21.0 if sx > 0 else X_C - 22.7
        x1 = X_C + sx * 22.7 if sx > 0 else X_C - 21.0
        rear_pad = rounded_loop_2d([(-95.5, 13.0), (-70.0, 13.0), (-70.0, 50.5), (-95.5, 46.5)], 2.4, segs=4)
        ob_rp = add_extrude_yz_ue(f'Rec_RearTrunnionPlate_{tag}', rear_pad, x0, x1, M_TI, c01, bevel_mm=0.40, segs=2)
        # Flush QD cup at rear trunnion (Y=-83, Z=36)
        add_cyl_ue(f'Rec_QDRing_{tag}', (X_C + sx * 22.5, -83.0, 36.0), 5.6, 1.4, M_TX, c01, segs=24, axis='X', bevel_mm=0.25)
        add_cyl_ue(f'Rec_QDCore_{tag}', (X_C + sx * 22.7, -83.0, 36.0), 3.8, 1.5, M_TD, c01, segs=20, axis='X')
        # Torx rear frame lock bolt + trigger axis pin boss
        add_torx_bolt_x_ue(f'Rec_RearBolt_{tag}', X_C + sx * 22.7, sx, -83.0, 21.0, 2.5, M_TX, M_TD, c01, target_ob=ob_rp, cb_depth_mm=0.9)
        add_torx_bolt_x_ue(f'Rec_TrigPinA_{tag}', X_C + sx * 21.8, sx,   9.5, 19.5, 2.3, M_TX, M_TD, c01, cb_depth_mm=0.6, proud_mm=0.35)
        add_torx_bolt_x_ue(f'Rec_TrigPinB_{tag}', X_C + sx * 21.8, sx,  34.0, 19.5, 2.1, M_TX, M_TD, c01, cb_depth_mm=0.6, proud_mm=0.35)

    # Rear receiver belly throat bridge (Y=-74..-6, Z=9.2..14.0 — clears all 4 rear grips!)
    add_box_ue('Rec_GripThroatBridge', X_C - 17.5, X_C + 17.5, -74.0, -6.0, 9.5, 13.5, M_LN, c01, bevel_mm=0.5)

    # CNC Flared Billet Magwell Cheek Guards (Y=58..184, Z=10.5..24.0 — clears 30-rd & 75-rd drum!)
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        mw_xz = [
            (X_C + sx * 17.5, 10.5), (X_C + sx * 22.9, 10.5),
            (X_C + sx * 23.8, 13.5), (X_C + sx * 23.2, 23.0),
            (X_C + sx * 21.6, 25.0), (X_C + sx * 17.5, 25.0),
        ]
        if sx < 0:
            mw_xz = list(reversed(mw_xz))
        ob_mw = add_extrude_xz_ue(f'Rec_MagwellCollar_{tag}', mw_xz, 58.0, 184.0, M_RL, c01, bevel_mm=0.55, segs=2)
        # Cobalt lock strip inset along magwell cheek
        x_cb0 = X_C + sx * 22.8 if sx > 0 else X_C - 24.0
        x_cb1 = X_C + sx * 24.0 if sx > 0 else X_C - 22.8
        add_box_ue(f'Rec_MagwellCobaltKey_{tag}', x_cb0, x_cb1, 74.0, 166.0, 13.2, 16.2, M_CB, c01, bevel_mm=0.30)
        # 9 vertical CNC anti-slip grip serrations on front magwell grab pad (Y=112..156)
        for k in range(8):
            yy = 114.0 + k * 5.6
            x_g0 = X_C + sx * 23.1 if sx > 0 else X_C - 24.1
            x_g1 = X_C + sx * 24.1 if sx > 0 else X_C - 23.1
            add_box_ue(f'Rec_MagwellGripRib_{tag}_{k}', x_g0, x_g1, yy, yy + 2.4, 17.2, 22.2, M_TI, c01, bevel_mm=0.22)
        # Twin countersunk Torx T20 magwell clamp bolts
        add_torx_bolt_x_ue(f'Rec_MagwellBoltA_{tag}', X_C + sx * 23.6, sx,  66.0, 17.5, 2.3, M_TX, M_TD, c01, target_ob=ob_mw, cb_depth_mm=0.8)
        add_torx_bolt_x_ue(f'Rec_MagwellBoltB_{tag}', X_C + sx * 23.6, sx, 175.0, 17.5, 2.3, M_TX, M_TD, c01, target_ob=ob_mw, cb_depth_mm=0.8)

    # ==========================================================================
    # 02. SCULPTED DUST COVER, 1P REAR CAPACITOR CORE & TOP REAR 1913 RAIL
    # ==========================================================================
    c02 = sub_cols['02_DustCover_ConduitAndTopRear']

    # Crisp angular beveled AKM dust cover loft (Y=-96..+164), tapering gracefully at rear tang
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
    dc_front = [
        (X_C - 21.4, 55.0), (X_C + 21.4, 55.0), (X_C + 21.8, 70.0),
        (X_C + 17.2, 85.4), (X_C + 10.6, 90.4), (X_C - 10.6, 90.4),
        (X_C - 17.2, 85.4), (X_C - 21.8, 70.0),
    ]
    ob_dc = add_loft_xz_ue('Cover_SculptedBillet', [
        (-96.0, dc_rear_cap), (-72.0, dc_main), (164.0, dc_front)
    ], M_CH, c02, bevel_mm=0.55, segs=2)

    # Boolean-cut authentic right-side (-X) AKM ejection port arch out of dust cover (Y=62..170, Z<73.0)!
    eject_cut_yz = rounded_loop_2d([(62.0, 48.0), (172.0, 48.0), (172.0, 73.5), (72.0, 73.5)], [2.0, 2.0, 3.0, 6.0], segs=5)
    ob_ejc = add_extrude_yz_ue('_cut_eject_port', eject_cut_yz, X_C - 26.0, X_C - 12.0, None, c02)
    apply_bool(ob_dc, ob_ejc, op='DIFFERENCE')

    # Machined titanium upper ejection-port deflector brow (right side, Y=68..162)
    add_box_ue('Cover_EjectBrow_Stbd', X_C - 22.4, X_C - 17.0, 68.0, 162.0, 72.5, 76.2, M_TI, c02, bevel_mm=0.45)

    # Rear dust-cover hinged recoil-button bezel & tang cap (Y=-101..-91)
    add_box_ue('Cover_RecoilLatchBezel', X_C - 12.5, X_C + 12.5, -100.5, -91.0, 46.0, 64.0, M_TI, c02, bevel_mm=0.65)
    add_box_ue('Cover_RecoilButton',     X_C - 6.8,  X_C + 6.8,  -102.2, -97.5, 51.5, 58.8, M_RL, c02, bevel_mm=0.45)

    # 1P Rear Shield-Charge 3-Cell Sapphire Capacitor Gauge (Y=-84..-48, Z=57.5..70.0, BOTH flanks!)
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        # Bezel housing proud of dust-cover cheek
        x_in  = X_C + sx * 19.6
        x_out = X_C + sx * 23.1
        bezel_yz = rounded_loop_2d([(-84.5, 57.5), (-48.5, 57.5), (-48.5, 70.0), (-84.5, 68.2)], 2.0, segs=4)
        ob_bz = add_extrude_yz_ue(f'Cover_CapGaugeBezel_{tag}', bezel_yz, min(x_in, x_out), max(x_in, x_out), M_TI, c02, bevel_mm=0.40)
        # Cut recessed window into bezel
        win_yz = rounded_loop_2d([(-81.2, 59.8), (-51.8, 59.8), (-51.8, 67.6), (-81.2, 66.4)], 1.2, segs=4)
        ob_wc = add_extrude_yz_ue(f'_wcut_{tag}', win_yz, min(x_in + sx*1.4, x_out + sx*2.0), max(x_in + sx*1.4, x_out + sx*2.0), None, c02)
        apply_bool(ob_bz, ob_wc, op='DIFFERENCE')
        # Dark recessed bed
        add_box_ue(f'Cover_CapBed_{tag}', min(x_in + sx*1.0, x_in + sx*1.8), max(x_in + sx*1.0, x_in + sx*1.8),
                   -81.0, -52.0, 59.8, 67.4, M_LN, c02)
        # 3 distinct faceted vertical sapphire charge cells + titanium dividers!
        for ci, cy in enumerate((-76.0, -66.5, -57.0)):
            cr = add_faceted_crystal_prism_ue(
                f'Cover_CapCrystal_{tag}_{ci}', (X_C + sx * 22.1, cy, 63.4),
                length_y_mm=6.4, width_x_mm=2.2, height_z_mm=6.2,
                mat_crys=M_CR, coll=c02, seed=100 + ci * 7 + (0 if sx > 0 else 50), taper=0.18
            )
            crystal_objs.append(cr)
        for dy in (-71.2, -61.8):
            add_box_ue(f'Cover_CapDiv_{tag}_{int(abs(dy))}',
                       min(x_in + sx*1.4, x_out + sx*0.1), max(x_in + sx*1.4, x_out + sx*0.1),
                       dy - 0.85, dy + 0.85, 59.4, 67.8, M_TI, c02, bevel_mm=0.18)

    # Dorsal Armored Crystal Waveguide Conduit + 4 Machined Titanium Bridge Clasps (Y=-42..+156)
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        # Recessed dark trough along upper dust-cover shoulder bevel (Z=76..84)
        add_box_ue(f'Cover_ConduitChannel_{tag}',
                   min(X_C + sx*17.2, X_C + sx*19.8), max(X_C + sx*17.2, X_C + sx*19.8),
                   -42.0, 156.0, 76.2, 83.4, M_LN, c02, bevel_mm=0.25)
        # 4 segmented sharp-cut faceted sapphire waveguide rods
        for seg_i, (sy0, sy1) in enumerate(((-38, 18), (34, 76), (92, 132), (144, 156))):
            cr = add_faceted_crystal_prism_ue(
                f'Cover_Waveguide_{tag}_{seg_i}',
                (X_C + sx * 19.6, 0.5 * (sy0 + sy1), 79.8),
                length_y_mm=(sy1 - sy0) - 2.0, width_x_mm=3.2, height_z_mm=5.4,
                mat_crys=M_CR, coll=c02, rot_euler_deg=(0.0, sx * 16.0, 0.0),
                seed=200 + seg_i * 11 + (0 if sx > 0 else 40), taper=0.12
            )
            crystal_objs.append(cr)
        # 4 heavy titanium waveguide bridge clasps + cobalt indexing pins
        for ci, cy in enumerate((-40.0, 26.0, 84.0, 138.0)):
            clasp_xz = [
                (X_C + sx * 15.8, 74.0), (X_C + sx * 21.8, 74.0),
                (X_C + sx * 21.2, 83.6), (X_C + sx * 17.0, 86.8),
                (X_C + sx * 13.5, 86.8), (X_C + sx * 13.5, 76.0),
            ]
            if sx < 0:
                clasp_xz = list(reversed(clasp_xz))
            add_extrude_xz_ue(f'Cover_ConduitClasp_{tag}_{ci}', clasp_xz, cy - 5.2, cy + 5.2, M_TI, c02, bevel_mm=0.35)
            add_box_ue(f'Cover_ClaspCobalt_{tag}_{ci}',
                       min(X_C + sx*20.6, X_C + sx*22.1), max(X_C + sx*20.6, X_C + sx*22.1),
                       cy - 2.2, cy + 2.2, 77.2, 81.2, M_CB, c02, bevel_mm=0.20)
            add_torx_bolt_x_ue(f'Cover_ClaspBolt_{tag}_{ci}', X_C + sx * 21.6, sx, cy, 75.8, 1.55, M_TX, M_TD, c02, cb_depth_mm=0.4, proud_mm=0.25)

    # RAIL 1: Rear Dust-Cover Top MIL-STD-1913 Rail (Y=-62..+160, Z_crest = 97.60 mm, 21 slots!)
    add_mil1913_rail_z_ue('Rail_01_TopRear_1913', X_C, -62.0, 160.0, COVER_RAIL_CREST_Z, 88.8, +1.0, M_RL, c02)

    # ==========================================================================
    # 03. TRUNNION BRIDGE & SIGHT-BLOCK LOCKING SADDLE (Y = +162..+252)
    # ==========================================================================
    c03 = sub_cols['03_TrunnionBridge_SightBlock']

    # Heavy Cold-Titanium Step-Dovetail Saddle Cheeks bridging Receiver (+22 mm) -> Handguard (+25.8 mm)
    # Strictly leaves central iron-sight corridor X in [-16.2, +17.8], Z > 66 mm 100% OPEN!
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        # Upper sight-block armor shroud (Port runs Y=162..248; Starboard starts aft of eject port at Y=194..248!)
        y_u0 = 162.0 if sx > 0 else 194.0
        shroud_yz = rounded_loop_2d([
            (y_u0, 56.0), (248.0, 56.0), (248.0, 88.5), (206.0, 88.5), (y_u0, 80.0)
        ], 2.5, segs=4)
        add_extrude_yz_ue(f'Bridge_SightArmor_{tag}', shroud_yz,
                          min(X_C + sx*18.5, X_C + sx*24.2), max(X_C + sx*18.5, X_C + sx*24.2),
                          M_TI, c03, bevel_mm=0.55)

        # Lower & Mid step-dovetail trunnion clamping block (Y=184..246, Z=12.5..62.0)
        trun_s0 = [
            (X_C + sx * 17.0, 12.5), (X_C + sx * 22.8, 12.5),
            (X_C + sx * 22.8, 56.5), (X_C + sx * 17.0, 56.5),
        ]
        trun_s1 = [
            (X_C + sx * 17.0, 12.5), (X_C + sx * 26.0, 19.0),
            (X_C + sx * 26.2, 62.0), (X_C + sx * 17.0, 62.0),
        ]
        if sx < 0:
            trun_s0, trun_s1 = list(reversed(trun_s0)), list(reversed(trun_s1))
        ob_tr = add_loft_xz_ue(f'Bridge_TrunnionSaddle_{tag}', [
            (184.0, trun_s0), (206.0, trun_s1), (244.0, trun_s1)
        ], M_TI, c03, bevel_mm=0.55, segs=2)

        # Stepped T-dovetail cobalt shear lock key + 3 countersunk Torx T25 shear bolts!
        add_box_ue(f'Bridge_CobaltShearKey_{tag}',
                   min(X_C + sx*24.8, X_C + sx*26.7), max(X_C + sx*24.8, X_C + sx*26.7),
                   208.0, 238.0, 44.0, 51.0, M_CB, c03, bevel_mm=0.35)
        for bi, (by, bz) in enumerate(((196.0, 34.0), (216.0, 31.0), (235.0, 31.0), (223.0, 68.0))):
            x_surf = X_C + sx * (24.4 if bi == 0 else (24.2 if bi == 3 else 26.1))
            add_torx_bolt_x_ue(f'Bridge_ShearBolt_{tag}_{bi}', x_surf, sx, by, bz, 2.55, M_TX, M_TD, c03,
                               target_ob=(ob_tr if bi in (1, 2) else None), cb_depth_mm=1.0, proud_mm=(0.0 if bi in (1, 2) else 0.3))

    # Swept lower handguard heel bridging magwell end (Y=184) cleanly into lower 1913 rail backbone (Y=226)
    heel_s0 = [(X_C - 16.5, 14.0), (X_C + 16.5, 14.0), (X_C + 21.0, 26.0), (X_C - 21.0, 26.0)]
    heel_s1 = [(X_C - 12.5, 11.2), (X_C + 12.5, 11.2), (X_C + 23.0, 24.0), (X_C - 23.0, 24.0)]
    add_loft_xz_ue('Bridge_LowerSweptHeel', [(184.0, heel_s0), (226.0, heel_s1)], M_RL, c03, bevel_mm=0.50)

    # ==========================================================================
    # 04. SPLIT OCTAGONAL CNC FREEFLOAT HANDGUARD EXOSKELETON (Y = +224..+520)
    # ==========================================================================
    c04 = sub_cols['04_Handguard_OctagonalExoskeleton']

    # Outer octagonal billet shell (gentle realistic taper from hw=25.8 at Y=224 -> 24.4 at Y=518)
    # Strictly inside R6 bounds (X in [-25.0, +26.6], Z in [13.0, 91.2])!
    hg_rear  = _oct_profile(25.8, 13.0, 91.2, bev_bot=10.2, bev_top=12.2)
    hg_mid   = _oct_profile(25.2, 13.0, 90.8, bev_bot=10.0, bev_top=12.0)
    hg_front = _oct_profile(24.5, 13.2, 89.8, bev_bot=9.6,  bev_top=11.6)
    hg_nose  = _oct_profile(22.2, 18.0, 74.0, bev_bot=8.2,  bev_top=9.8)
    ob_hg = add_loft_xz_ue('Handguard_OctagonShell', [
        (224.0, hg_rear), (362.0, hg_mid), (492.0, hg_front), (522.0, hg_nose)
    ], M_CH, c04, bevel_mm=0.60, segs=2)

    # Hollow out interior barrel/gas-tube tunnel so all CNC windows open into true 3D mechanical depth!
    in_rear  = _oct_profile(21.2, 17.5, 86.5, bev_bot=8.5, bev_top=9.8)
    in_front = _oct_profile(19.6, 17.8, 85.0, bev_bot=7.8, bev_top=9.0)
    ob_hollow = add_loft_xz_ue('_hg_hollow', [(220.0, in_rear), (526.0, in_front)], None, c04)
    apply_bool(ob_hg, ob_hollow, op='DIFFERENCE')

    # Cut deep CNC longitudinal split seam groove between Upper Gas-Tube Shroud & Lower Exoskeleton (Z=54.5)
    for sx in (+1, -1):
        ob_seam = add_box_ue(f'_seam_{sx}',
                             min(X_C + sx*21.8, X_C + sx*28.0), max(X_C + sx*21.8, X_C + sx*28.0),
                             242.0, 486.0, 53.6, 56.2, None, c04)
        apply_bool(ob_hg, ob_seam, op='DIFFERENCE')

    # Cut DEEP Mid-Flank Crystal Core Windows (45-deg exterior CNC counter-chamfers!):
    #   - Port (+X Left): 3 full crystal bays (Y=252..302, 316..366, 384..446)
    #   - Starboard (-X Right): 2 full crystal bays (Y=252..298, 308..352) — leaves Y=362..482 SOLID for bolted Right 1913 Rail!
    bm_win = bmesh.new()
    for y0, y1 in ((252.0, 300.0), (312.0, 354.0), (380.0, 444.0)):
        _make_stadium_cutter_x_bm(bm_win, 0.5*(y0+y1), 40.5, (y1-y0), 14.2, X_C + 18.0, X_C + 25.4, +1.0, chamfer_mm=1.35)
    for y0, y1 in ((252.0, 298.0), (310.0, 352.0)):
        _make_stadium_cutter_x_bm(bm_win, 0.5*(y0+y1), 40.5, (y1-y0), 14.2, X_C - 18.0, X_C - 25.4, -1.0, chamfer_mm=1.35)
    apply_bool(ob_hg, finalize_mesh_obj('_cut_mid_wins', bm_win, None, c04, smooth=False))

    # Cut DEEP Upper 45-deg Canted Crystal Emitter Bays (3 per side, Y=252..306, 322..376, 392..454)
    # Positioned on the upper bevels (Z=72..84) -> 100% unobstructed even with dual tacticals + foregrip!
    for sx in (+1, -1):
        for bi, (y0, y1) in enumerate(((254.0, 306.0), (324.0, 376.0), (394.0, 454.0))):
            cy = 0.5 * (y0 + y1)
            cut_u = _make_angled_slot_cutter(
                f'_cut_up_{sx}_{bi}', X_C + sx * 19.6, cy, 82.8,
                len_y=(y1 - y0), width_w=9.8, depth_d=14.0, roll_deg=(-sx * 45.0), coll=c04
            )
            apply_bool(ob_hg, cut_u, op='DIFFERENCE')
        # Cut Lower 45-deg M-LOK / Heat-Vent Stadium Slots (4 per side, Z=20..27)
        for vi, (y0, y1) in enumerate(((256.0, 292.0), (306.0, 342.0), (382.0, 418.0), (430.0, 464.0))):
            cy = 0.5 * (y0 + y1)
            cut_d = _make_angled_slot_cutter(
                f'_cut_dn_{sx}_{vi}', X_C + sx * 20.6, cy, 20.0,
                len_y=(y1 - y0), width_w=6.4, depth_d=12.0, roll_deg=(sx * 45.0), coll=c04
            )
            apply_bool(ob_hg, cut_d, op='DIFFERENCE')

    # Inner Perforated Dark Manganese-Phosphate Heat-Shield Barrel Liner (recessed 3.5 mm inside shell!)
    ln_rear  = _oct_profile(20.6, 18.2, 85.8, bev_bot=8.2, bev_top=9.4)
    ln_front = _oct_profile(19.1, 18.4, 84.4, bev_bot=7.6, bev_top=8.8)
    ob_liner = add_loft_xz_ue('Handguard_PhosphateLiner', [(230.0, ln_rear), (512.0, ln_front)], M_LN, c04, bevel_mm=0.20)
    # Hollow liner center so AKM factory barrel & gas tube pass cleanly inside
    ln_in_r = _oct_profile(17.8, 21.0, 83.0, bev_bot=7.0, bev_top=8.2)
    ln_in_f = _oct_profile(16.6, 21.2, 81.8, bev_bot=6.6, bev_top=7.6)
    apply_bool(ob_liner, add_loft_xz_ue('_ln_in', [(226.0, ln_in_r), (516.0, ln_in_f)], None, c04))

    # Longitudinal dark machined cooling ribs along the inner liner wall (visible through windows!)
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        for rz in (34.0, 40.5, 47.0):
            add_box_ue(f'Liner_CoolingRib_{tag}_{int(rz)}',
                       min(X_C + sx*19.2, X_C + sx*21.0), max(X_C + sx*19.2, X_C + sx*21.0),
                       245.0, 456.0, rz - 0.9, rz + 0.9, M_RL, c04)

    # ==========================================================================
    # 05. 3 HEAVY STRUCTURAL CLAMPING BRIDGES & TORX HARDWARE ARRAY
    # ==========================================================================
    c05 = sub_cols['05_ClampingBridges_Hardware']

    # Three precision Cold-Titanium structural C-clamping bridges wrapping the octagonal exoskeleton:
    #   Bridge A (Y=228..244, Trunnion Clamp)
    #   Bridge B (Y=356..374, Mid Stabilizer Clamp)
    #   Bridge C (Y=462..482, Front Projector Collar Clamp)
    bridges = [
        ('BridgeA_RearClamp',  228.0, 244.0, 26.8, 12.6, 91.6),
        ('BridgeB_MidClamp',   356.0, 374.0, 26.2, 12.6, 91.2),
        ('BridgeC_FrontClamp', 462.0, 482.0, 25.6, 12.8, 90.6),
    ]
    for bname, y0, y1, hw, zb, zt in bridges:
        ob_b = add_extrude_xz_ue(bname, _oct_profile(hw, zb, zt, bev_bot=10.2, bev_top=12.0), y0, y1, M_TI, c05, bevel_mm=0.55)
        # Cut inner bore matching outer handguard so collar sits like a real machined clamp ring!
        ob_bi = add_extrude_xz_ue(f'_{bname}_in', _oct_profile(hw - 3.0, zb + 3.2, zt - 3.2, bev_bot=8.8, bev_top=10.4), y0 - 2.0, y1 + 2.0, None, c05)
        apply_bool(ob_b, ob_bi, op='DIFFERENCE')
        # Cut clearance on starboard right rail zone for Bridge C (Y=462..482) so Right Rail seats flush!
        if 'Front' in bname:
            apply_bool(ob_b, add_box_ue('_cut_bc_r', X_C - 32.0, X_C - 24.4, 460.0, 484.0, 30.0, 52.0, None, c05))
        if 'Mid' in bname:
            apply_bool(ob_b, add_box_ue('_cut_bm_r', X_C - 32.0, X_C - 24.4, 364.0, 376.0, 30.0, 52.0, None, c05))

        cy = 0.5 * (y0 + y1)
        for sx, tag in ((+1, 'L'), (-1, 'R')):
            # Skip mid/front starboard center bolts where right 1913 rail sits (put bolts above/below instead!)
            if sx < 0 and ('Front' in bname):
                add_torx_bolt_x_ue(f'{bname}_BoltTop_{tag}', X_C + sx * (hw - 0.1), sx, cy, 62.5, 2.2, M_TX, M_TD, c05, target_ob=ob_b, cb_depth_mm=0.9)
                add_torx_bolt_x_ue(f'{bname}_BoltBot_{tag}', X_C + sx * (hw - 0.1), sx, cy, 24.5, 2.2, M_TX, M_TD, c05, target_ob=ob_b, cb_depth_mm=0.9)
            else:
                add_torx_bolt_x_ue(f'{bname}_BoltTop_{tag}', X_C + sx * (hw - 0.1), sx, cy, 60.5, 2.25, M_TX, M_TD, c05, target_ob=ob_b, cb_depth_mm=0.9)
                add_torx_bolt_x_ue(f'{bname}_BoltBot_{tag}', X_C + sx * (hw - 0.1), sx, cy, 27.5, 2.25, M_TX, M_TD, c05, target_ob=ob_b, cb_depth_mm=0.9)
                # Cobalt dovetail alignment key in center of bridge!
                if not (sx < 0 and 'Mid' in bname):
                    add_box_ue(f'{bname}_CobaltKey_{tag}',
                               min(X_C + sx*(hw - 0.4), X_C + sx*(hw + 0.7)), max(X_C + sx*(hw - 0.4), X_C + sx*(hw + 0.7)),
                               cy - 3.6, cy + 3.6, 40.0, 48.0, M_CB, c05, bevel_mm=0.25)

    # Longitudinal handguard spine Torx T15 fasteners along split seam (Z=55.0)
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        for fi, fy in enumerate((276.0, 332.0, 412.0)):
            if sx < 0 and fy > 350.0:
                continue
            hw_at_y = 25.6 - (fy - 224.0) * (1.2 / 270.0)
            add_torx_bolt_x_ue(f'Handguard_SplitBolt_{tag}_{fi}', X_C + sx * hw_at_y, sx, fy, 55.0, 1.85, M_TX, M_TD, c05, cb_depth_mm=0.5, proud_mm=0.30)

    # ==========================================================================
    # 06. FACETED 3D SAPPHIRE CRYSTAL CORES, TITANIUM CAGES & FORWARD PROJECTORS
    # ==========================================================================
    c06 = sub_cols['06_CrystalCores_ForwardProjectors']

    # A. Mid-Flank Deep Caged Faceted Sapphire Crystal Core Bars + Titanium Retaining Claws!
    mid_bays_port = [(252.0, 300.0), (312.0, 354.0), (380.0, 444.0)]
    mid_bays_stbd = [(252.0, 298.0), (310.0, 352.0)]
    for sx, tag, bays in ((+1, 'L', mid_bays_port), (-1, 'R', mid_bays_stbd)):
        for bi, (y0, y1) in enumerate(bays):
            cy = 0.5 * (y0 + y1)
            span = y1 - y0
            hw_at_y = 25.5 - (cy - 224.0) * (1.1 / 270.0)
            # Primary faceted multi-prism royal-sapphire crystal bar recessed inside window!
            cr_main = add_faceted_crystal_prism_ue(
                f'Crystal_MidCore_{tag}_{bi}',
                (X_C + sx * (hw_at_y - 2.3), cy, 40.5),
                length_y_mm=span - 4.0, width_x_mm=5.4, height_z_mm=11.6,
                mat_crys=M_CR, coll=c06, rot_euler_deg=(0.0, 0.0, 0.0),
                seed=300 + bi * 19 + (0 if sx > 0 else 77), taper=0.16
            )
            crystal_objs.append(cr_main)
            # Secondary interlocked twin crystal shard for rich natural geological cluster facets!
            cr_sub = add_faceted_crystal_prism_ue(
                f'Crystal_MidShard_{tag}_{bi}',
                (X_C + sx * (hw_at_y - 2.1), cy + 5.5, 42.2),
                length_y_mm=span * 0.48, width_x_mm=4.6, height_z_mm=6.6,
                mat_crys=M_CR, coll=c06, rot_euler_deg=(0.0, 0.0, sx * 4.5),
                seed=400 + bi * 23 + (0 if sx > 0 else 88), taper=0.25
            )
            crystal_objs.append(cr_sub)
            # Twin CNC Cold-Titanium Containment Claw Bridges locking the crystal into the window!
            for ki, dy in enumerate((-span * 0.24, +span * 0.24)):
                ky = cy + dy
                claw_xz = [
                    (X_C + sx * (hw_at_y - 3.2), 31.2),
                    (X_C + sx * (hw_at_y + 0.65), 32.8),
                    (X_C + sx * (hw_at_y + 1.15), 36.2),
                    (X_C + sx * (hw_at_y + 1.15), 44.8),
                    (X_C + sx * (hw_at_y + 0.65), 48.2),
                    (X_C + sx * (hw_at_y - 3.2), 49.8),
                    (X_C + sx * (hw_at_y - 3.2), 46.5),
                    (X_C + sx * (hw_at_y - 0.5), 45.2),
                    (X_C + sx * (hw_at_y - 0.5), 35.8),
                    (X_C + sx * (hw_at_y - 3.2), 34.5),
                ]
                if sx < 0:
                    claw_xz = list(reversed(claw_xz))
                add_extrude_xz_ue(f'Crystal_ClawBridge_{tag}_{bi}_{ki}', claw_xz, ky - 2.1, ky + 2.1, M_TI, c06, bevel_mm=0.25)
                # Tiny satin stainless M2.5 hex clamp screws at top & bottom of each claw
                add_torx_bolt_x_ue(f'Crystal_ClawScrewT_{tag}_{bi}_{ki}', X_C + sx * (hw_at_y + 0.5), sx, ky, 48.6, 1.35, M_TX, M_TD, c06, cb_depth_mm=0.35, proud_mm=0.25)
                add_torx_bolt_x_ue(f'Crystal_ClawScrewB_{tag}_{bi}_{ki}', X_C + sx * (hw_at_y + 0.5), sx, ky, 32.4, 1.35, M_TX, M_TD, c06, cb_depth_mm=0.35, proud_mm=0.25)

    # B. Upper 45-deg Canted Sapphire Conduit Bays (3 per side — 100% unobstructed above all rails!)
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        for bi, (y0, y1) in enumerate(((254.0, 306.0), (324.0, 376.0), (394.0, 454.0))):
            cy = 0.5 * (y0 + y1)
            span = y1 - y0
            cr_up = add_faceted_crystal_prism_ue(
                f'Crystal_UpperConduit_{tag}_{bi}',
                (X_C + sx * 18.6, cy, 82.0),
                length_y_mm=span - 3.5, width_x_mm=4.4, height_z_mm=7.4,
                mat_crys=M_CR, coll=c06, rot_euler_deg=(0.0, sx * 45.0, 0.0),
                seed=500 + bi * 31 + (0 if sx > 0 else 99), taper=0.15
            )
            crystal_objs.append(cr_up)
            # Angled titanium retention strap across center of each upper crystal bay
            bm_st = bmesh.new()
            M_st = Matrix.Translation(ue_pt(X_C + sx * 19.6, cy, 83.0)) @ Euler((0.0, radians(-sx * 45.0), 0.0), 'XYZ').to_matrix().to_4x4()
            bmesh.ops.create_cube(bm_st, size=1.0, matrix=M_st @ Matrix.Diagonal((2.2 * MM, 4.8 * MM, 11.8 * MM, 1.0)))
            finalize_mesh_obj(f'Crystal_UpperStrap_{tag}_{bi}', bm_st, M_TI, c06, bevel_mm=0.25)

    # C. TWIN FORWARD SHIELD PROJECTOR EMITTER COWLS (Y = +478..+530 mm, Left & Right)
    # The signature functional emitters that project the curved 180-deg ADS sapphire gun shield!
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        # Tapered aerospace CNC titanium projector housing flanking the AKM gas block
        em_s0 = [
            (X_C + sx * 14.5, 36.0), (X_C + sx * 24.4, 38.0),
            (X_C + sx * 25.0, 56.0), (X_C + sx * 22.8, 70.5),
            (X_C + sx * 13.8, 72.5), (X_C + sx * 13.8, 42.0),
        ]
        em_s1 = [
            (X_C + sx * 13.5, 39.0), (X_C + sx * 22.2, 41.5),
            (X_C + sx * 22.6, 54.5), (X_C + sx * 20.6, 65.5),
            (X_C + sx * 13.0, 67.0), (X_C + sx * 13.0, 44.0),
        ]
        if sx < 0:
            em_s0, em_s1 = list(reversed(em_s0)), list(reversed(em_s1))
        ob_em = add_loft_xz_ue(f'Emitter_ProjectorCowl_{tag}', [(480.0, em_s0), (528.5, em_s1)], M_TI, c06, bevel_mm=0.55)

        # Cut forward hexagonal emitter lens cavity into nose face (Y=518..532)
        em_cav = add_cyl_ue(f'_em_cav_{tag}', (X_C + sx * 18.2, 526.0, 53.0), 6.2, 16.0, None, c06, segs=6, axis='Y')
        apply_bool(ob_em, em_cav, op='DIFFERENCE')

        # Forward-pointing faceted sapphire emitter projector lens crystal (BF_Crystal!)
        cr_lens = add_faceted_crystal_prism_ue(
            f'Emitter_SapphireLens_{tag}',
            (X_C + sx * 18.2, 523.5, 53.0),
            length_y_mm=17.5, width_x_mm=8.8, height_z_mm=10.4,
            mat_crys=M_CR, coll=c06, rot_euler_deg=(0.0, 0.0, 0.0),
            seed=700 + (0 if sx > 0 else 13), taper=0.35
        )
        crystal_objs.append(cr_lens)

        # Cobalt anodized focusing bezel collar around emitter aperture
        add_cyl_ue(f'Emitter_CobaltBezel_{tag}', (X_C + sx * 18.2, 528.0, 53.0), 7.2, 2.4, M_CB, c06, segs=6, axis='Y', bevel_mm=0.25)

        # 5 crisp CNC cooling louver gills along side of projector cowl (Y=486..518)
        for gi in range(5):
            gy = 488.0 + gi * 6.5
            x_g = X_C + sx * (24.3 - gi * 0.45)
            add_box_ue(f'Emitter_HeatFin_{tag}_{gi}',
                       min(x_g - sx*1.0, x_g + sx*0.65), max(x_g - sx*1.0, x_g + sx*0.65),
                       gy - 1.4, gy + 1.4, 43.0, 62.5 - gi * 0.8, M_RL, c06, bevel_mm=0.20)

    # ==========================================================================
    # 07. ALL 3 FORWARD & TACTICAL MIL-STD-1913 PICATINNY RAILS (EXACT MM LOCK!)
    # ==========================================================================
    c07 = sub_cols['07_ForwardAndTacticalRails']

    # RAIL 2: Top Forward Handguard MIL-STD-1913 Rail (Y=252..484, Z_crest = 98.60 mm, 22 slots!)
    add_mil1913_rail_z_ue('Rail_02_TopForward_1913', X_C, 252.0, 484.0, FORE_RAIL_CREST_Z, 89.2, +1.0, M_RL, c07)
    # Aerodynamic sloped CNC gas-block crown ahead of top forward rail (Y=484..524, Z=89.5->69.0)
    cr_s0 = [(X_C - 11.2, 86.0), (X_C + 11.2, 86.0), (X_C + 8.6, 95.8), (X_C - 8.6, 95.8)]
    cr_s1 = [(X_C - 10.6, 72.0), (X_C + 10.6, 72.0), (X_C + 7.2, 76.5), (X_C - 7.2, 76.5)]
    add_loft_xz_ue('Handguard_GasBlockCrown', [(484.0, cr_s0), (522.0, cr_s1)], M_TI, c07, bevel_mm=0.45)

    # RAIL 3: Full-Length Lower Foregrip & Tactical Station 2_1 MIL-STD-1913 Rail
    # EXACT LOCK: X_C = +0.80, Z_crest = 7.60 mm (LowerRailFaceZ = 0.76 cm!), Y = 222..478 (25 slots!)
    add_mil1913_rail_z_ue('Rail_03_LowerFull_1913', X_C, 222.0, 478.0, LOWER_RAIL_CREST_Z, 14.5, -1.0, M_RL, c07)

    # RAIL 4: Dedicated Bolted Right 3-o'Clock Tactical Station 2_2 MIL-STD-1913 Rail
    # EXACT LOCK: X_crest = -30.90 mm (RightRailFaceX = -3.09 cm!), Z_ctr = 41.00 mm, Y = 365..478 (11 slots!)
    ob_rrail = add_mil1913_rail_right_ue(
        'Rail_04_Right3OClock_1913', X_C - 24.8, RIGHT_RAIL_CREST_X,
        RIGHT_RAIL_Y0, RIGHT_RAIL_Y1, RIGHT_RAIL_CTR_Z, M_RL, c07
    )
    # Machined titanium base spacer plate + 3 countersunk Torx T20 clamping screws locking Right Rail!
    add_box_ue('Rail_04_MountSpacer', X_C - 26.6, X_C - 23.6, RIGHT_RAIL_Y0 - 2.0, RIGHT_RAIL_Y1 + 2.0,
               RIGHT_RAIL_CTR_Z - 9.8, RIGHT_RAIL_CTR_Z + 9.8, M_TI, c07, bevel_mm=0.40)
    for ri, ry in enumerate((376.5, 421.5, 466.5)):
        add_torx_bolt_x_ue(f'Rail_04_ClampBolt_{ri}', RIGHT_RAIL_CREST_X + 1.4, -1.0, ry, RIGHT_RAIL_CTR_Z,
                           1.95, M_TX, M_TD, c07, cb_depth_mm=0.6, proud_mm=0.05)

    # ==========================================================================
    # 08. WORLD-SPACE MILITARY LASER-ETCHED ORDNANCE MARKINGS
    # ==========================================================================
    c08 = sub_cols['08_LaserMarkings']
    p_recv, p_torq = generate_aegis_decal_png(work_dir)
    mat_d_recv = make_laser_decal_mat('M_Aegis_Decal_Recv', p_recv)
    mat_d_torq = make_laser_decal_mat('M_Aegis_Decal_Torq', p_torq)
    # Left receiver nameplate boss (X = X_C + 22.3, Y = 28..136, Z = 29..47)
    add_decal_quad_x_ue('Decal_Receiver_Port', X_C + 22.3, +1.0, 28.0, 136.0, 29.0, 47.5, mat_d_recv, c08)
    # Front bridge collar torque engraving (Left & Right upper flank)
    add_decal_quad_x_ue('Decal_Torque_Port', X_C + 25.6, +1.0, 464.5, 479.5, 58.0, 65.5, mat_d_torq, c08)

    return root_col, sub_cols, crystal_objs


def build_aegis74mc_rear_receiver_r2(mats, work_dir: Path):
    """Concept R2: KEEP R6 curved/arched front half (Y>=199.3) 100% untouched in silhouette,
    and craft a museum-grade realistic CNC military AKM Receiver + Billet Dust Cover + Magwell
    + Swept Curved Transition Saddle (Y=-102..+242) that mates tangentially onto the R6 front rim!
    """
    root_col = ensure_collection('AEGIS74MC_R2_RearReceiver')
    sub_cols = {
        '01_Receiver_BilletBody':          ensure_collection('01_Receiver_BilletBody', root_col),
        '02_DustCover_ConduitAndTopRear':  ensure_collection('02_DustCover_ConduitAndTopRear', root_col),
        '03_SweptTransition_SightBridge':  ensure_collection('03_SweptTransition_SightBridge', root_col),
        '04_LaserMarkings':                ensure_collection('04_LaserMarkings', root_col),
    }

    M_CH = mats['GRAPHITE_CHASSIS']
    M_TI = mats['TITANIUM_CLAMP']
    M_RL = mats['RAIL_ANODIZE']
    M_LN = mats['LINER_PHOSPHATE']
    M_CB = mats['COBALT_KEY']
    M_TX = mats['TORX_STEEL']
    M_TD = mats['TORX_DARK']
    M_CR = mats['BF_CRYSTAL']

    crystal_objs = []

    # ==========================================================================
    # 01. ENHANCED CNC BILLET AKM RECEIVER BODY (Y = -98..+200 mm)
    # ==========================================================================
    c01 = sub_cols['01_Receiver_BilletBody']

    # Port (+X) sculpted multi-tier AKM billet receiver flank
    port_wall_yz = rounded_loop_2d([
        (-96.0, 10.5), (200.5, 10.5), (200.5, 69.0),
        (164.0, 69.0), (156.0, 56.5), (-82.0, 56.5), (-96.0, 49.0),
    ], [2.5, 2.5, 2.5, 2.0, 3.0, 3.0, 3.0], segs=5)
    ob_rec_l = add_extrude_yz_ue('RecR2_Wall_Port', port_wall_yz, X_C + 16.4, X_C + 21.8, M_CH, c01, bevel_mm=0.55, segs=2)

    # Mill deep CNC stepped lightening pockets + subtle lower bevel channel on Port wall
    bm_cut_l = bmesh.new()
    _make_stadium_cutter_x_bm(bm_cut_l, -28.0, 35.5, 72.0, 18.5, X_C + 19.3, X_C + 23.0, +1.0, chamfer_mm=1.15)
    _make_stadium_cutter_x_bm(bm_cut_l,  96.0, 38.5, 118.0, 21.0, X_C + 19.5, X_C + 23.0, +1.0, chamfer_mm=1.15)
    apply_bool(ob_rec_l, finalize_mesh_obj('_cut_rec2_l', bm_cut_l, None, c01, smooth=False))

    # Port (+X) recessed dark-phosphate inner pocket liner + stepped AKM CNC side rail & laser boss
    add_box_ue('RecR2_InnerPocketBed_Port', X_C + 18.8, X_C + 19.8, -62.0, 4.0, 27.5, 43.5, M_LN, c01)
    # Rear sculpted AKM side-rail dovetail rib inside rear pocket (authentic AKM side-mount visual cue!)
    rail_rib_l = rounded_loop_2d([(-58.0, 31.0), (-2.0, 31.0), (2.0, 35.5), (-2.0, 40.0), (-58.0, 40.0), (-62.0, 35.5)], 1.6, segs=4)
    ob_srib = add_extrude_yz_ue('RecR2_SideDovetailRib_Port', rail_rib_l, X_C + 19.6, X_C + 22.1, M_TI, c01, bevel_mm=0.40)
    add_torx_bolt_x_ue('RecR2_SideRibBoltA', X_C + 22.1, +1.0, -50.0, 35.5, 1.85, M_TX, M_TD, c01, target_ob=ob_srib, cb_depth_mm=0.7)
    add_torx_bolt_x_ue('RecR2_SideRibBoltB', X_C + 22.1, +1.0, -10.0, 35.5, 1.85, M_TX, M_TD, c01, target_ob=ob_srib, cb_depth_mm=0.7)

    # Port (+X) raised beveled titanium ordnance nameplate boss (Y=20..150) + cobalt accent line
    boss_l = rounded_loop_2d([(20.0, 26.5), (144.0, 26.5), (150.0, 31.5), (150.0, 47.0), (144.0, 50.0), (20.0, 50.0)], 2.2, segs=4)
    add_extrude_yz_ue('RecR2_NameplateBoss_Port', boss_l, X_C + 19.4, X_C + 22.3, M_TI, c01, bevel_mm=0.45, segs=2)
    add_box_ue('RecR2_BossAccentPin_Port', X_C + 21.8, X_C + 22.7, 149.5, 157.5, 36.0, 40.5, M_CB, c01, bevel_mm=0.22)

    # Starboard (-X) AKM receiver wall: strictly clears ejection port (Y=62..200, Z>49.5) AND safety selector!
    stbd_wall_yz = rounded_loop_2d([
        (-96.0, 10.5), (200.5, 10.5), (200.5, 49.0),
        (56.0, 49.0), (46.0, 56.5), (-82.0, 56.5), (-96.0, 49.0),
    ], [2.5, 2.5, 2.5, 3.0, 3.0, 3.0, 3.0], segs=5)
    ob_rec_r = add_extrude_yz_ue('RecR2_Wall_Stbd', stbd_wall_yz, X_C - 21.8, X_C - 16.4, M_CH, c01, bevel_mm=0.55, segs=2)

    # Deep CNC pockets on Starboard wall (authentic AKM receiver dimple + rear selector pocket)
    bm_cut_r = bmesh.new()
    _make_stadium_cutter_x_bm(bm_cut_r, -32.0, 34.0, 68.0, 16.5, X_C - 19.6, X_C - 23.0, -1.0, chamfer_mm=1.0)
    _make_stadium_cutter_x_bm(bm_cut_r, 120.0, 34.0, 48.0, 11.5, X_C - 19.4, X_C - 23.0, -1.0, chamfer_mm=1.0)
    apply_bool(ob_rec_r, finalize_mesh_obj('_cut_rec2_r', bm_cut_r, None, c01, smooth=False))

    # Starboard dimple titanium inlay + cobalt micro-core + selector pivot collar + machined lower ejection lip
    dimp_r = rounded_loop_2d([(104.0, 29.8), (136.0, 29.8), (136.0, 38.2), (104.0, 38.2)], 3.8, segs=5)
    add_extrude_yz_ue('RecR2_DimpleBezel_Stbd', dimp_r, X_C - 21.4, X_C - 19.0, M_TI, c01, bevel_mm=0.30)
    add_box_ue('RecR2_DimpleCobalt_Stbd', X_C - 21.6, X_C - 20.4, 112.0, 128.0, 32.5, 35.5, M_CB, c01, bevel_mm=0.20)
    add_cyl_ue('RecR2_SelectorPivot_Stbd', (X_C - 22.0, -28.5, 47.8), 4.6, 2.0, M_TI, c01, segs=24, axis='X', bevel_mm=0.35)
    add_box_ue('RecR2_EjectLowerLip_Stbd', X_C - 22.4, X_C - 18.0, 54.0, 198.0, 47.5, 51.0, M_TI, c01, bevel_mm=0.45)

    # Rear trunnion titanium stock collar, flush QD sling cup & authentic AKM cross-pin Torx array
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        x0 = X_C + sx * 21.0 if sx > 0 else X_C - 22.7
        x1 = X_C + sx * 22.7 if sx > 0 else X_C - 21.0
        rear_pad = rounded_loop_2d([(-95.5, 13.0), (-68.5, 13.0), (-68.5, 51.0), (-95.5, 46.5)], 2.4, segs=4)
        ob_rp = add_extrude_yz_ue(f'RecR2_RearTrunnionPlate_{tag}', rear_pad, x0, x1, M_TI, c01, bevel_mm=0.40, segs=2)
        add_cyl_ue(f'RecR2_QDRing_{tag}', (X_C + sx * 22.5, -83.0, 36.0), 5.6, 1.4, M_TX, c01, segs=24, axis='X', bevel_mm=0.25)
        add_cyl_ue(f'RecR2_QDCore_{tag}', (X_C + sx * 22.7, -83.0, 36.0), 3.8, 1.5, M_TD, c01, segs=20, axis='X')
        add_torx_bolt_x_ue(f'RecR2_RearBolt_{tag}', X_C + sx * 22.7, sx, -83.0, 21.0, 2.45, M_TX, M_TD, c01, target_ob=ob_rp, cb_depth_mm=0.9)
        add_torx_bolt_x_ue(f'RecR2_TrigPinA_{tag}', X_C + sx * 21.8, sx,   9.5, 19.5, 2.30, M_TX, M_TD, c01, cb_depth_mm=0.6, proud_mm=0.35)
        add_torx_bolt_x_ue(f'RecR2_TrigPinB_{tag}', X_C + sx * 21.8, sx,  34.0, 19.5, 2.10, M_TX, M_TD, c01, cb_depth_mm=0.6, proud_mm=0.35)
        add_torx_bolt_x_ue(f'RecR2_FrontRivet_{tag}', X_C + sx * 21.8, sx, 174.0, 38.0, 2.25, M_TX, M_TD, c01, cb_depth_mm=0.6, proud_mm=0.35)

    # Rear receiver belly throat bridge (Y=-74..-6, Z=9.2..13.5 — clears all 4 rear grips!)
    add_box_ue('RecR2_GripThroatBridge', X_C - 17.5, X_C + 17.5, -74.0, -6.0, 9.5, 13.5, M_LN, c01, bevel_mm=0.5)

    # CNC Flared Billet Magwell Cheek Guards (Y=58..188, Z=10.5..24.5 — clears 30-rd & 75-rd drum!)
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        mw_xz = [
            (X_C + sx * 17.5, 10.5), (X_C + sx * 22.9, 10.5),
            (X_C + sx * 23.8, 13.5), (X_C + sx * 23.2, 23.0),
            (X_C + sx * 21.6, 25.0), (X_C + sx * 17.5, 25.0),
        ]
        if sx < 0:
            mw_xz = list(reversed(mw_xz))
        ob_mw = add_extrude_xz_ue(f'RecR2_MagwellCollar_{tag}', mw_xz, 58.0, 188.0, M_RL, c01, bevel_mm=0.55, segs=2)
        x_cb0 = X_C + sx * 22.8 if sx > 0 else X_C - 24.0
        x_cb1 = X_C + sx * 24.0 if sx > 0 else X_C - 22.8
        add_box_ue(f'RecR2_MagwellCobaltKey_{tag}', x_cb0, x_cb1, 74.0, 168.0, 13.2, 16.2, M_CB, c01, bevel_mm=0.30)
        for k in range(8):
            yy = 114.0 + k * 5.6
            x_g0 = X_C + sx * 23.1 if sx > 0 else X_C - 24.1
            x_g1 = X_C + sx * 24.1 if sx > 0 else X_C - 23.1
            add_box_ue(f'RecR2_MagwellGripRib_{tag}_{k}', x_g0, x_g1, yy, yy + 2.4, 17.2, 22.2, M_TI, c01, bevel_mm=0.22)
        add_torx_bolt_x_ue(f'RecR2_MagwellBoltA_{tag}', X_C + sx * 23.6, sx,  66.0, 17.5, 2.3, M_TX, M_TD, c01, target_ob=ob_mw, cb_depth_mm=0.8)
        add_torx_bolt_x_ue(f'RecR2_MagwellBoltB_{tag}', X_C + sx * 23.6, sx, 178.0, 17.5, 2.3, M_TX, M_TD, c01, target_ob=ob_mw, cb_depth_mm=0.8)

    # ==========================================================================
    # 02. SCULPTED DUST COVER, 1P 3-CELL CRYSTAL GAUGE, DORSAL CONDUIT & TOP REAR RAIL
    # ==========================================================================
    c02 = sub_cols['02_DustCover_ConduitAndTopRear']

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
    dc_front = [
        (X_C - 21.4, 55.0), (X_C + 21.4, 55.0), (X_C + 21.8, 70.0),
        (X_C + 17.2, 85.4), (X_C + 10.6, 90.4), (X_C - 10.6, 90.4),
        (X_C - 17.2, 85.4), (X_C - 21.8, 70.0),
    ]
    ob_dc = add_loft_xz_ue('CoverR2_SculptedBillet', [
        (-96.0, dc_rear_cap), (-72.0, dc_main), (164.0, dc_front)
    ], M_CH, c02, bevel_mm=0.55, segs=2)

    # Boolean-cut authentic right-side (-X) AKM ejection port arch
    eject_cut_yz = rounded_loop_2d([(62.0, 48.0), (172.0, 48.0), (172.0, 73.5), (72.0, 73.5)], [2.0, 2.0, 3.0, 6.0], segs=5)
    apply_bool(ob_dc, add_extrude_yz_ue('_cut_ej2', eject_cut_yz, X_C - 26.0, X_C - 12.0, None, c02))

    # Machined titanium upper ejection deflector brow + rear recoil-latch cap
    add_box_ue('CoverR2_EjectBrow_Stbd', X_C - 22.4, X_C - 17.0, 68.0, 162.0, 72.5, 76.2, M_TI, c02, bevel_mm=0.45)
    add_box_ue('CoverR2_RecoilLatchBezel', X_C - 12.5, X_C + 12.5, -100.5, -91.0, 46.0, 64.0, M_TI, c02, bevel_mm=0.65)
    add_box_ue('CoverR2_RecoilButton',     X_C - 6.8,  X_C + 6.8,  -102.2, -97.5, 51.5, 58.8, M_RL, c02, bevel_mm=0.45)

    # 1P Rear 3-Cell Faceted Crystal Capacitor Gauge (turns Sapphire Blue <-> Crimson Red!)
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        x_in  = X_C + sx * 19.6
        x_out = X_C + sx * 23.1
        bezel_yz = rounded_loop_2d([(-84.5, 57.5), (-48.5, 57.5), (-48.5, 70.0), (-84.5, 68.2)], 2.0, segs=4)
        ob_bz = add_extrude_yz_ue(f'CoverR2_CapGaugeBezel_{tag}', bezel_yz, min(x_in, x_out), max(x_in, x_out), M_TI, c02, bevel_mm=0.40)
        win_yz = rounded_loop_2d([(-81.2, 59.8), (-51.8, 59.8), (-51.8, 67.6), (-81.2, 66.4)], 1.2, segs=4)
        apply_bool(ob_bz, add_extrude_yz_ue(f'_wcut2_{tag}', win_yz, min(x_in + sx*1.4, x_out + sx*2.0), max(x_in + sx*1.4, x_out + sx*2.0), None, c02))
        add_box_ue(f'CoverR2_CapBed_{tag}', min(x_in + sx*1.0, x_in + sx*1.8), max(x_in + sx*1.0, x_in + sx*1.8),
                   -81.0, -52.0, 59.8, 67.4, M_LN, c02)
        for ci, cy in enumerate((-76.0, -66.5, -57.0)):
            cr = add_faceted_crystal_prism_ue(
                f'CoverR2_CapCrystal_{tag}_{ci}', (X_C + sx * 22.1, cy, 63.4),
                length_y_mm=6.4, width_x_mm=2.2, height_z_mm=6.2,
                mat_crys=M_CR, coll=c02, seed=100 + ci * 7 + (0 if sx > 0 else 50), taper=0.18
            )
            crystal_objs.append(cr)
        for dy in (-71.2, -61.8):
            add_box_ue(f'CoverR2_CapDiv_{tag}_{int(abs(dy))}',
                       min(x_in + sx*1.4, x_out + sx*0.1), max(x_in + sx*1.4, x_out + sx*0.1),
                       dy - 0.85, dy + 0.85, 59.4, 67.8, M_TI, c02, bevel_mm=0.18)

    # Dorsal Recessed Faceted Crystal Waveguide Conduit + 4 Titanium Bridge Clasps
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        add_box_ue(f'CoverR2_ConduitChannel_{tag}',
                   min(X_C + sx*17.2, X_C + sx*19.8), max(X_C + sx*17.2, X_C + sx*19.8),
                   -42.0, 156.0, 76.2, 83.4, M_LN, c02, bevel_mm=0.25)
        for seg_i, (sy0, sy1) in enumerate(((-38, 18), (34, 76), (92, 132), (144, 156))):
            cr = add_faceted_crystal_prism_ue(
                f'CoverR2_Waveguide_{tag}_{seg_i}',
                (X_C + sx * 19.6, 0.5 * (sy0 + sy1), 79.8),
                length_y_mm=(sy1 - sy0) - 2.0, width_x_mm=3.2, height_z_mm=5.4,
                mat_crys=M_CR, coll=c02, rot_euler_deg=(0.0, sx * 16.0, 0.0),
                seed=200 + seg_i * 11 + (0 if sx > 0 else 40), taper=0.12
            )
            crystal_objs.append(cr)
        for ci, cy in enumerate((-40.0, 26.0, 84.0, 138.0)):
            clasp_xz = [
                (X_C + sx * 15.8, 74.0), (X_C + sx * 21.8, 74.0),
                (X_C + sx * 21.2, 83.6), (X_C + sx * 17.0, 86.8),
                (X_C + sx * 13.5, 86.8), (X_C + sx * 13.5, 76.0),
            ]
            if sx < 0:
                clasp_xz = list(reversed(clasp_xz))
            add_extrude_xz_ue(f'CoverR2_ConduitClasp_{tag}_{ci}', clasp_xz, cy - 5.2, cy + 5.2, M_TI, c02, bevel_mm=0.35)
            add_box_ue(f'CoverR2_ClaspCobalt_{tag}_{ci}',
                       min(X_C + sx*20.6, X_C + sx*22.1), max(X_C + sx*20.6, X_C + sx*22.1),
                       cy - 2.2, cy + 2.2, 77.2, 81.2, M_CB, c02, bevel_mm=0.20)
            add_torx_bolt_x_ue(f'CoverR2_ClaspBolt_{tag}_{ci}', X_C + sx * 21.6, sx, cy, 75.8, 1.55, M_TX, M_TD, c02, cb_depth_mm=0.4, proud_mm=0.25)

    # RAIL 1: Rear Dust-Cover Top MIL-STD-1913 Rail (Y=-62..+160, Z_crest = 97.60 mm, 21 slots)
    add_mil1913_rail_z_ue('RailR2_01_TopRear_1913', X_C, -62.0, 160.0, COVER_RAIL_CREST_Z, 88.8, +1.0, M_RL, c02)

    # ==========================================================================
    # 03. SWEPT CURVED TRANSITION SADDLE (SEAMLESS MATE INTO PRESERVED R6 FRONT!)
    # ==========================================================================
    c03 = sub_cols['03_SweptTransition_SightBridge']

    # Matches the exact R6 arched front rim at Y = 199.3..244.0 mm with swept CNC chamfered cheeks,
    # keeping central AKM rear sight / raised iron-sight corridor (X in [-16.2, +17.8], Z > 66) 100% OPEN!
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        y_u0 = 162.0 if sx > 0 else 196.0
        # Sleek swept sight-block armor wing tapering smoothly into the R6 curved handguard shoulder
        shroud_yz = rounded_loop_2d([
            (y_u0, 58.0), (242.0, 58.0), (242.0, 86.5), (206.0, 86.5), (y_u0, 79.0)
        ], 3.0, segs=5)
        ob_sh = add_extrude_yz_ue(f'BridgeR2_SightArmor_{tag}', shroud_yz,
                                  min(X_C + sx*18.6, X_C + sx*23.4), max(X_C + sx*18.6, X_C + sx*23.4),
                                  M_TI, c03, bevel_mm=0.55)
        # Recessed cobalt-lined accent pocket on sight armor wing
        if sx > 0:
            add_box_ue('BridgeR2_SightCobalt_L', X_C + 22.8, X_C + 23.8, 174.0, 224.0, 72.0, 76.2, M_CB, c03, bevel_mm=0.25)
            add_torx_bolt_x_ue('BridgeR2_SightBolt_L0', X_C + 23.4, +1.0, 174.0, 65.5, 2.0, M_TX, M_TD, c03, target_ob=ob_sh, cb_depth_mm=0.7)
            add_torx_bolt_x_ue('BridgeR2_SightBolt_L1', X_C + 23.4, +1.0, 228.0, 68.0, 2.0, M_TX, M_TD, c03, target_ob=ob_sh, cb_depth_mm=0.7)
        else:
            add_box_ue('BridgeR2_SightCobalt_R', X_C - 23.8, X_C - 22.8, 202.0, 232.0, 74.0, 77.8, M_CB, c03, bevel_mm=0.25)
            add_torx_bolt_x_ue('BridgeR2_SightBolt_R0', X_C - 23.4, -1.0, 212.0, 68.0, 2.0, M_TX, M_TD, c03, target_ob=ob_sh, cb_depth_mm=0.7)

        # Clean CNC trunnion collar bridging Receiver (X=±21.8, Y=182) flush into Preserved R6 Front Rim (Y=201.5)!
        # Uses planar flat side cheeks (ZERO diagonal boolean pinch!) tapering tangentially into R6's exact arched profile.
        trun_s0_6 = [
            (X_C + sx * 17.5, 13.0), (X_C + sx * 22.0, 14.5),
            (X_C + sx * 22.2, 26.0), (X_C + sx * 22.2, 52.0),
            (X_C + sx * 21.8, 59.0), (X_C + sx * 17.5, 59.0),
        ]
        trun_s1_6 = [
            (X_C + sx * 17.5, 14.0), (X_C + sx * 23.6, 20.5),
            (X_C + sx * 25.0, 30.0), (X_C + sx * 25.0, 52.5),
            (X_C + sx * 23.6, 63.0), (X_C + sx * 17.5, 63.0),
        ]
        if sx < 0:
            trun_s0_6, trun_s1_6 = list(reversed(trun_s0_6)), list(reversed(trun_s1_6))
        add_loft_xz_ue(f'BridgeR2_SweptTrunnion_{tag}', [
            (182.0, trun_s0_6), (195.0, trun_s1_6), (202.5, trun_s1_6)
        ], M_TI, c03, bevel_mm=0.45, segs=2)

        # Clean vertical CNC clamping collar strap seated squarely at Y=193..203 over the seam
        strap_yz = rounded_loop_2d([(191.5, 22.0), (203.5, 22.0), (203.5, 57.0), (191.5, 57.0)], 2.2, segs=4)
        add_extrude_yz_ue(f'BridgeR2_SeamStrap_{tag}', strap_yz,
                          min(X_C + sx*23.2, X_C + sx*25.7), max(X_C + sx*23.2, X_C + sx*25.7),
                          M_CH, c03, bevel_mm=0.35, segs=2)
        # Cobalt seam lock inlay + twin flush Torx T20 bolts cleanly seated on the flat vertical strap (ZERO boolean pinch!)
        add_box_ue(f'BridgeR2_JunctionCobalt_{tag}',
                   min(X_C + sx*24.8, X_C + sx*26.1), max(X_C + sx*24.8, X_C + sx*26.1),
                   195.2, 199.8, 34.5, 44.5, M_CB, c03, bevel_mm=0.22)
        add_torx_bolt_x_ue(f'BridgeR2_TrunBoltT_{tag}', X_C + sx * 25.6, sx, 197.5, 51.2, 2.05, M_TX, M_TD, c03, cb_depth_mm=0.5, proud_mm=0.35)
        add_torx_bolt_x_ue(f'BridgeR2_TrunBoltB_{tag}', X_C + sx * 25.6, sx, 197.5, 27.8, 2.05, M_TX, M_TD, c03, cb_depth_mm=0.5, proud_mm=0.35)

    # ==========================================================================
    # 04. WORLD-SPACE LASER-ETCHED RECEIVER MARKINGS
    # ==========================================================================
    c04 = sub_cols['04_LaserMarkings']
    p_recv, _ = generate_aegis_decal_png(work_dir)
    mat_d_recv = make_laser_decal_mat('M_AegisR2_Decal_Recv', p_recv)
    add_decal_quad_x_ue('DecalR2_Receiver_Port', X_C + 22.3, +1.0, 28.0, 136.0, 29.0, 47.5, mat_d_recv, c04)

    return root_col, sub_cols, crystal_objs
