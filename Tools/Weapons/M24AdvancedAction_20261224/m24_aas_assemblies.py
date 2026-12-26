r"""M24 先进枪机系统升级优化 (ESR-24M) — 8 大实枪层级 CNC CAD 子装配体构建模块。

严格遵循真实高端狙击底盘工程解剖（Cadex Dual Strike × Remington M2010 ESR × AI AXMC × MDT ACC Elite）：
  - 01_Receiver_BeddingBlock   : 整体 CNC 7075-T6 机匣座床（真圆角铣槽 + 滚珠/后坐耳钢销 + 枪机释放杆 + 激光蚀刻军规铭文）
  - 02_DBM_TriggerGuard_Magwell: Cadex 可拆下底金属 + 32 段平滑贝塞尔冬用护弓 + 扩口 AICS 弹匣井 + 铰接弧形弹匣释键 + 精铣细齿钢制阻挡楔
  - 03_TangTransition_VariantA : 原厂复合托专用平滑 CNC 托颈包覆 + 双侧人体工学曲面拇指托台（Variant B 一键剥离）
  - 04_Trunnion_ClampBlock     : 重型耳轴三螺栓夹紧套筒 + 沉头黑氧化 Torx T25 + 8 瓣防转不锈钢 QD 座 + 扭矩激光标
  - 05_Forend_ChassisTube      : 真实圆弧端面 M-LOK & 45° 斜切倒角散热槽八角分体护木 + 全长 Arca 燕尾轨 + 24 棱精雕防滑低矮 G10 战术护片
  - 06_TopRail_1913_Bridge     : 真 MIL-STD-1913 45° 燕尾 49 槽齐平顶轨（Z = 144.83 mm，6x 镜净空 +4.97 mm）+ 镂空拱桥
  - 07_RightRail_And_NoseCap   : 右前 8 槽真 1913 战术轨（X = +36.0 mm）+ 螺栓锁紧圆角前鼻罩 + 车削 Ø37.0 mm 同心浮置冠环
  - 08_Fasteners_Hardware      : 全枪车削 6 瓣星形 Torx 沉头螺栓、销轴、QD 座与限位件总成
"""
import math
from math import cos, sin, pi, tau, radians
from pathlib import Path
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix

from m24_aas_common import (
    MM, BARREL_Z, TOP_RAIL_CREST_Z, BELLY_Z, IND_CUT_Y,
    RIGHT_RAIL_X, RIGHT_RAIL_Z, RIGHT_RAIL_Y0, RIGHT_RAIL_Y1, FOREND_NOSE_Y,
    ensure_collection, rounded_loop_2d, cubic_bezier,
    finalize_mesh_obj, apply_bool, add_box, add_extrude_xz, add_extrude_yz, add_extrude_xy,
    add_cyl, add_lathe, make_stadium_cutter, make_beveled_stadium_pair_bm,
    add_counterbored_torx_x, add_flanged_qd_cup_x,
    add_mil1913_rail_top, add_mil1913_rail_side,
    generate_laser_etch_textures, make_laser_etch_decal_mat, add_decal_quad_x,
)


def build_esr24m_r3_chassis(mats, work_dir: Path):
    """Build the complete ESR-24M Concept R3 modular CNC chassis across 8 hierarchical Blender collections.
    Returns (root_main_col, variant_a_tang_col, sub_cols_dict).
    """
    root_main = ensure_collection('ESR24M_R3_MainChassis')
    c01_recv  = ensure_collection('01_Receiver_BeddingBlock',    root_main)
    c02_dbm   = ensure_collection('02_DBM_TriggerGuard_Magwell', root_main)
    c04_trun  = ensure_collection('04_Trunnion_ClampBlock',      root_main)
    c05_fore  = ensure_collection('05_Forend_ChassisTube',       root_main)
    c06_top   = ensure_collection('06_TopRail_1913_Bridge',      root_main)
    c07_nose  = ensure_collection('07_RightRail_And_NoseCap',    root_main)
    c08_hw    = ensure_collection('08_Fasteners_Hardware',       root_main)

    # Variant A rear factory-stock adapter lives in its own top-level toggleable collection!
    c03_tang  = ensure_collection('03_TangTransition_VariantA')

    # Generate crisp PIL laser-etch military markings
    p_recv_decal, p_trun_decal = generate_laser_etch_textures(work_dir)
    mat_decal_recv = make_laser_etch_decal_mat('ESR3_LaserMark_Receiver', p_recv_decal)
    mat_decal_trun = make_laser_etch_decal_mat('ESR3_LaserMark_Torque',   p_trun_decal)

    M_CHASSIS = mats['CHASSIS_GRAPHITE']
    M_SHROUD  = mats['SHROUD_TUNGSTEN']
    M_NITRIDE = mats['NITRIDE_STEEL']
    M_PHOS    = mats['PHOSPHATE_STEEL']
    M_OXIDE   = mats['HARDWARE_OXIDE']
    M_SS      = mats['HARDWARE_SATIN_SS']
    M_G10     = mats['G10_POLYMER']
    M_DARK    = mats['CAVITY_DARK']
    M_RED     = mats['WITNESS_RED']

    # ==========================================================================
    # 01. RECEIVER & CYLINDRICAL ACTION BEDDING BLOCK (Y = 112.37..268.0 mm)
    # ==========================================================================
    # 1A) Lathe-turned Remington 700 / M24 cylindrical nitride steel action housing (Ø34.3 mm)
    act_prof = [
        (104.0, 12.0), (104.0, 17.2), (105.5, 17.9), (259.5, 17.9),
        (260.2, 19.6), (266.8, 19.6), (267.5, 17.6), (267.5, 12.0)
    ]
    act_cyl = add_lathe('Recv_ActionCylinderTube', act_prof, 'Y', (0.0, 0.0, BARREL_Z), M_NITRIDE, c01_recv, segs=48)
    # True concentric bolt raceway bore (Ø22.4 mm)
    apply_bool(act_cyl, add_cyl('_bolt_bore', (0.0, 186.0, BARREL_Z), 11.2, 180.0, None, c01_recv, segs=40, axis='Y'))
    # Smooth radiused Starboard (+X) Ejection Port Window (Y = 117..235 mm — 100% MW19 SP-R 208 bolt clearance!)
    ej_yz = rounded_loop_2d([(118.0, 105.8), (235.0, 105.8), (235.0, 129.0), (118.0, 129.0)], 6.5, segs=8)
    apply_bool(act_cyl, add_extrude_yz('_ej_cut', ej_yz, -2.0, 32.0, None, c01_recv))
    # Rear Bolt-Handle Lift Notch (+X, Y = 82..106.5 mm)
    apply_bool(act_cyl, add_box('_bolt_notch', 0.0, 32.0, 82.0, 106.5, 103.0, 134.0, None, c01_recv))
    # Lower Magazine Feed Opening through action bottom
    apply_bool(act_cyl, add_box('_mag_feed', -10.8, 10.8, 140.0, 236.0, 82.0, 114.0, None, c01_recv))

    # 1B) Main CNC-Milled 7075-T6 Billet Action Cradle (Y = 112.37..268.0 mm, Z = 58.3..107.2 mm)
    #     Clean, understated military-grade sculpted cross-section with smooth R=2.4 mm bevel radii!
    cradle_xz = rounded_loop_2d([
        (-22.2,  58.3), ( 22.2,  58.3),
        ( 26.2,  63.0), ( 26.2, 101.2),
        ( 22.0, 107.2), (-22.0, 107.2),
        (-26.2, 101.2), (-26.2,  63.0),
    ], [1.4, 1.4, 2.2, 2.0, 2.4, 2.4, 2.0, 2.2], segs=6)
    cradle = add_extrude_xz('Recv_BilletCradle', cradle_xz, IND_CUT_Y, 268.0, M_CHASSIS, c01_recv, bevel_mm=0.75, segs=3)

    # Bore exact action cylinder bedding saddle & internal AICS magwell cavity
    apply_bool(cradle, add_cyl('_cr_actbore', (0.0, 190.0, BARREL_Z), 18.05, 180.0, None, c01_recv, segs=44, axis='Y'))
    apply_bool(cradle, add_box('_cr_magcav', -13.6, 13.6, 140.0, 238.0, 50.0, 106.0, None, c01_recv))
    apply_bool(cradle, add_box('_cr_trigcav', -9.2, 9.2, 72.0, 134.0, 50.0, 96.0, None, c01_recv))

    # Genuine End-Mill Radiused CNC Side Weight-Relief Pockets (R = 4.2 mm circular end-mill corners! ZERO fake sci-fi bars!)
    for sign in (-1.0, 1.0):
        x_in  = 23.6 if sign > 0 else -28.5
        x_out = 28.5 if sign > 0 else -23.6
        # Rear Precision Datum Pocket (Y = 122..188 mm, Z = 67.5..98.5 mm, smooth R=4.2 mm end-mill corners!)
        pkt_rear_yz = rounded_loop_2d([
            (122.0, 68.5), (188.0, 68.5), (188.0, 98.0), (122.0, 98.0)
        ], 4.2, segs=8)
        apply_bool(cradle, add_extrude_yz(f'_rpkt_r_{sign}', pkt_rear_yz, x_in, x_out, None, c01_recv, bevel_mm=0.65, segs=2))

        # Forward Sculpted Recoil-Lug & Bedding Pocket (Y = 197..258 mm, Z = 68.5..98.0 mm, R=4.5 mm!)
        # Two-step concentric pocket depth simulating real 5-axis CNC aerospace milling!
        pkt_fwd1_yz = rounded_loop_2d([
            (197.0, 68.5), (258.0, 68.5), (258.0, 98.0), (197.0, 98.0)
        ], 4.5, segs=8)
        apply_bool(cradle, add_extrude_yz(f'_rpkt_f1_{sign}', pkt_fwd1_yz,
                                          24.2 if sign > 0 else -28.5, 28.5 if sign > 0 else -24.2, None, c01_recv, bevel_mm=0.55, segs=2))
        pkt_fwd2_yz = rounded_loop_2d([
            (204.0, 74.0), (251.0, 74.0), (251.0, 92.5), (204.0, 92.5)
        ], 3.8, segs=8)
        apply_bool(cradle, add_extrude_yz(f'_rpkt_f2_{sign}', pkt_fwd2_yz,
                                          22.6 if sign > 0 else -28.5, 28.5 if sign > 0 else -22.6, None, c01_recv, bevel_mm=0.45, segs=2))

        # Clean sculpted Cadex Roller-Bedding Cross-Pin Bosses & Stainless Bedding Rollers inside Forward Pocket!
        for pi, py in enumerate((214.0, 241.0)):
            add_cyl(f'Recv_BeddingBoss_{sign}_{pi}', (sign * 23.1, py, 83.2), 5.0, 1.4, M_SHROUD, c01_recv, segs=28, axis='X', bevel_mm=0.35)
            add_lathe(f'Recv_BeddingPin_{sign}_{pi}', [
                (sign * 22.0, 0.0), (sign * 22.0, 2.7), (sign * 24.1, 2.7), (sign * 24.5, 2.1), (sign * 24.5, 0.0)
            ], 'X', (0.0, py, 83.2), M_SS, c08_hw, segs=28)

        # Real Steel Recoil-Lug Indexing Cross-Pin at Y = 263.0 mm (functional M24 / Rem700 recoil lug!)
        add_lathe(f'Recv_RecoilLugPin_{sign}', [
            (sign * 22.0, 0.0), (sign * 22.0, 2.2), (sign * 26.0, 2.2), (sign * 26.3, 1.7), (sign * 26.3, 0.0)
        ], 'X', (0.0, 263.0, 94.0), M_OXIDE, c08_hw, segs=24)

        # Real Counterbored Black-Oxide Torx T25 DBM-Locking Bolts along lower flange (Y = 127 & 234 mm — clear of curved front sweep!)
        add_counterbored_torx_x(f'HW_RecvDBM_Rear_{sign}', cradle, sign * 25.4, sign, 127.0, 62.8, 2.3, M_OXIDE, M_DARK, c08_hw, cb_depth_mm=1.2, bolt_proud_mm=-0.10)
        add_counterbored_torx_x(f'HW_RecvDBM_Fwd_{sign}',  cradle, sign * 25.4, sign, 234.0, 62.8, 2.3, M_OXIDE, M_DARK, c08_hw, cb_depth_mm=1.2, bolt_proud_mm=-0.10)

        # Subtle Laser-Etched Mil-Spec Ordnance Nomenclature seated cleanly on the flat milled rear datum floor!
        add_decal_quad_x(f'Recv_LaserMarking_{sign}', sign * 23.62, sign, 127.5, 183.5, 74.0, 91.5, mat_decal_recv, c01_recv)

    # 1C) Functional Port-Side (-X) Remington 700 / M24 Machined Bolt-Stop Housing & Serrated Release Paddle!
    bs_yz = rounded_loop_2d([(108.0, 105.5), (126.0, 105.5), (126.0, 121.0), (108.0, 118.5)], 2.0, segs=6)
    ob_bs = add_extrude_yz('Recv_BoltStopHousing', bs_yz, -23.6, -17.0, M_PHOS, c01_recv, bevel_mm=0.60, segs=3)
    # Recessed serrated steel bolt-release button + crisp red mechanical witness indicator
    btn_yz = rounded_loop_2d([(111.5, 108.5), (122.5, 108.5), (122.5, 116.5), (111.5, 115.5)], 1.4, segs=6)
    ob_btn = add_extrude_yz('Recv_BoltReleaseButton', btn_yz, -24.8, -21.5, M_OXIDE, c01_recv, bevel_mm=0.35, segs=2)
    for k in range(5):
        gy = 113.2 + k * 1.85
        apply_bool(ob_btn, add_box(f'_bsg_{k}', -25.4, -24.1, gy - 0.35, gy + 0.35, 109.2, 115.6, None, c01_recv))
    add_cyl('Recv_BoltStopRollPin', (-20.8, 123.5, 113.0), 1.25, 6.2, M_SS, c08_hw, segs=20, axis='X', bevel_mm=0.12)
    add_box('Recv_BoltStopWitnessDot', -23.85, -23.1, 109.2, 110.6, 115.8, 117.4, M_RED, c01_recv, bevel_mm=0.15, segs=2)

    # Smooth concave bottom-front fillet cut on Recv_BilletCradle (Y=244..270 mm) so the receiver lower cheek
    # sweeps continuously UP into BELLY_Z=65.80 mm with ZERO 90-deg stair-step drop under the trunnion!
    cr_belly_arc = (
        [(244.0, 56.0), (272.0, 56.0), (272.0, 66.2)]
        + list(reversed(cubic_bezier((244.0, 56.8), (255.0, 57.5), (263.0, 64.8), (272.0, 66.2), n=12, include_end=True)))
    )
    apply_bool(cradle, add_extrude_yz('_cr_front_arc', cr_belly_arc, -30.0, 30.0, None, c01_recv))

    # ==========================================================================
    # 02. CADEX DETACHABLE BOTTOM METAL (DBM), 32-SEG BEZIER WINTER TRIGGER GUARD,
    #     FLARED AICS MAGWELL & SMOOTH CONCAVE BELLY-TO-FOREND BARRICADE TRANSITION
    # ==========================================================================
    # 2A) Removable Lower DBM Chassis Spine Plate — terminates cleanly at Y = 243.5 mm (ZERO blunt box under trunnion!)
    dbm_xz = rounded_loop_2d([
        (-19.2, 48.2), ( 19.2, 48.2),
        ( 23.0, 51.6), ( 23.0, 57.6),
        (-23.0, 57.6), (-23.0, 51.6),
    ], [1.6, 1.6, 1.8, 0.8, 0.8, 1.8], segs=6)
    ob_dbm = add_extrude_xz('DBM_RemovableBaseplate', dbm_xz, 112.4, 243.5, M_SHROUD, c02_dbm, bevel_mm=0.55, segs=3)
    apply_bool(ob_dbm, add_box('_dbm_magcav', -14.2, 14.2, 142.0, 236.0, 44.0, 62.0, None, c02_dbm))
    apply_bool(ob_dbm, add_box('_dbm_trigslot', -5.2, 5.2, 74.0, 124.0, 44.0, 62.0, None, c02_dbm))

    # 2B) Flared Competition AICS Magwell Collar (Y = 136..244 mm, Z = 44.8..57.6 mm — clean bevelled funnel, ZERO cartoon stripes!)
    mw_xz = rounded_loop_2d([
        (-21.6, 44.8), ( 21.6, 44.8),
        ( 24.4, 48.8), ( 24.4, 57.5),
        (-24.4, 57.5), (-24.4, 48.8),
    ], [2.2, 2.2, 2.0, 0.9, 0.9, 2.0], segs=6)
    ob_mw = add_extrude_xz('DBM_FlaredAICSMagwell', mw_xz, 136.0, 244.0, M_CHASSIS, c02_dbm, bevel_mm=0.80, segs=3)
    # Tapered funnel inner magazine chute!
    apply_bool(ob_mw, add_box('_mw_inner', -15.0, 15.0, 141.5, 237.5, 40.0, 62.0, None, c02_dbm))
    # Subtle sculpted ergonomic thumb-index bevel scallops on both magwell flanks (real MDT/AI detail!)
    for sign in (-1.0, 1.0):
        sc_yz = rounded_loop_2d([(146.0, 47.4), (232.0, 47.4), (232.0, 54.4), (146.0, 54.4)], 2.8, segs=6)
        apply_bool(ob_mw, add_extrude_yz(f'_mw_sc_{sign}', sc_yz,
                                         23.2 if sign > 0 else -26.5, 26.5 if sign > 0 else -23.2, None, c02_dbm, bevel_mm=0.45, segs=2))
        # Fine machined anti-slip micro-grooves inside lower magwell grip zone (ONLY subtle 0.5 mm fine CNC flutes!)
        for k in range(14):
            gy = 152.0 + k * 5.6
            apply_bool(ob_mw, add_box(f'_mw_fl_{sign}_{k}',
                                      22.85 if sign > 0 else -23.6, 23.6 if sign > 0 else -22.85,
                                      gy - 0.65, gy + 0.65, 48.8, 53.0, None, c02_dbm))
    # Starboard countersunk magazine-tension hex set screw
    add_counterbored_torx_x('HW_MagwellTensionScrew', ob_mw, 23.4, 1.0, 189.0, 50.9, 1.65, M_OXIDE, M_DARK, c08_hw, cb_depth_mm=0.9, bolt_proud_mm=-0.10)

    # 2C) TRUE 32-SEGMENT SMOOTH BEZIER CNC WINTER TRIGGER GUARD (Cadex × MDT ACC Elite!)
    #     100% organic flowing CNC curves — ZERO polygonal bends!
    tg_outer = (
        [(56.5, 51.0), (56.5, 45.2)]
        + cubic_bezier((56.5, 45.2), (56.5, 30.5), (61.5, 19.2), (76.0, 19.0), n=12, include_end=True)
        + cubic_bezier((76.0, 19.0), (92.0, 18.8), (108.0, 19.4), (118.5, 22.8), n=10, include_end=True)
        + cubic_bezier((118.5, 22.8), (130.0, 26.6), (137.5, 36.2), (139.0, 48.0), n=12, include_end=True)
        + [(139.0, 52.2), (130.5, 52.2)]
    )
    tg_inner = (
        cubic_bezier((130.5, 52.2), (129.8, 39.2), (123.5, 30.8), (112.5, 27.6), n=12, include_end=True)
        + cubic_bezier((112.5, 27.6), (102.0, 25.4), (88.0, 25.0), (77.0, 25.4), n=10, include_end=True)
        + cubic_bezier((77.0, 25.4), (66.5, 25.8), (63.4, 33.8), (63.4, 46.2), n=12, include_end=True)
        + [(63.4, 51.0)]
    )
    tg_loop = tg_outer + tg_inner
    ob_tg = add_extrude_yz('DBM_BezierWinterTriggerGuard', tg_loop, -7.4, 7.4, M_SHROUD, c02_dbm, bevel_mm=1.15, segs=3)
    # Smooth radiused side lightening channels milled along the thick curved winter trigger guard bow!
    for sign in (-1.0, 1.0):
        fl_yz = rounded_loop_2d([(74.0, 20.6), (111.0, 21.0), (111.0, 24.4), (74.0, 24.0)], 1.4, segs=6)
        apply_bool(ob_tg, add_extrude_yz(f'_tg_fl_{sign}', fl_yz,
                                         6.2 if sign > 0 else -8.5, 8.5 if sign > 0 else -6.2, None, c02_dbm, bevel_mm=0.35, segs=2))
    # Authentic MDT ACC Elite trigger-weight adjustment access port drilled through bottom arch!
    apply_bool(ob_tg, add_cyl('_tg_adj', (0.0, 86.0, 22.0), 2.4, 14.0, None, c02_dbm, segs=24, axis='Z'))
    # Rear tang bridge & visible turned 17-4PH stainless pivot pins!
    add_box('DBM_TriggerGuardRearTang', -10.5, 10.5, 55.5, 136.0, 48.2, 52.8, M_PHOS, c02_dbm, bevel_mm=0.65, segs=3)
    add_lathe('HW_TGPivotFront', [(-8.0, 0.0), (-8.0, 1.5), (-7.5, 1.8), (7.5, 1.8), (8.0, 1.5), (8.0, 0.0)], 'X', (0.0, 134.8, 46.5), M_SS, c08_hw, segs=24)
    add_lathe('HW_TGPivotRear',  [(-8.0, 0.0), (-8.0, 1.5), (-7.5, 1.8), (7.5, 1.8), (8.0, 1.5), (8.0, 0.0)], 'X', (0.0,  59.8, 46.8), M_SS, c08_hw, segs=24)

    # 2D) Real Clevis-Mounted Swept Curved Steel Ambidextrous Mag-Release Paddle (nestled smoothly inside guard arch!)
    mr_pts = (
        [(131.5, 50.5), (138.0, 50.5)]
        + cubic_bezier((138.0, 50.5), (137.0, 40.5), (132.5, 33.2), (125.0, 29.2), n=10, include_end=True)
        + [(122.2, 31.8)]
        + cubic_bezier((122.2, 31.8), (128.4, 35.6), (131.2, 41.5), (131.5, 50.5), n=10, include_end=False)
    )
    ob_mr = add_extrude_yz('DBM_CurvedMagRelease', mr_pts, -9.8, 9.8, M_PHOS, c02_dbm, bevel_mm=0.45, segs=3)
    # Contoured tactile serrated release finger wings (fine 1.1 mm horizontal grip grooves)
    wing_yz = rounded_loop_2d([(122.4, 29.8), (128.8, 32.5), (127.0, 36.8), (120.8, 33.6)], 1.1, segs=5)
    ob_mwg = add_extrude_yz('DBM_MagReleasePaddleWing', wing_yz, -12.4, 12.4, M_OXIDE, c02_dbm, bevel_mm=0.35, segs=2)
    for k in range(4):
        gz = 30.8 + k * 1.35
        apply_bool(ob_mwg, add_box(f'_mrg_{k}', -13.2, 13.2, 119.5, 123.4, gz - 0.25, gz + 0.25, None, c02_dbm))
    add_lathe('HW_MagReleasePin', [(-10.6, 0.0), (-10.6, 1.15), (10.6, 1.15), (10.6, 0.0)], 'X', (0.0, 134.8, 41.5), M_SS, c08_hw, segs=20)

    # 2E) SMOOTH G1-TANGENT CONCAVE BELLY-TO-FOREND CNC TRANSITION & RECESSED CURVED STEEL BARRICADE STOP!
    #     Directly eliminates the abrupt 90-deg cliff between AICS magwell (Z=44.8 mm) and forend belly (Z=65.80 mm):
    #     18-station smooth Bezier lofted fairing sweeps organically from magwell width (±21.6/±24.4) into trunnion belly (±20.2/±27.4)
    #     and merges 100% horizontally tangent into Z=65.80 mm at Y=302 mm!
    arc_curve = cubic_bezier((240.0, 44.8), (257.0, 45.2), (271.0, 65.3), (302.0, BELLY_Z), n=16, include_end=True)
    bm_chin = bmesh.new()
    chin_rings = []
    for idx_c, (cy, cz_bot) in enumerate(arc_curve):
        t = idx_c / (len(arc_curve) - 1)
        # Smoothly blend cross-section width from flared magwell (t=0) -> trunnion lower bevel (t=1)
        w_bot = 21.4 * (1.0 - t) + 19.8 * t
        w_mid = 24.1 * (1.0 - t) + 24.4 * t
        w_top = 24.3 * (1.0 - t) + 26.8 * t
        cz_top = 58.2 * (1.0 - t) + 74.5 * t
        cz_mid = cz_bot + (cz_top - cz_bot) * 0.34
        ring_pts = [
            (-w_bot, cz_bot), ( w_bot, cz_bot),
            ( w_mid, cz_mid), ( w_top, cz_top),
            (-w_top, cz_top), (-w_mid, cz_mid),
        ]
        chin_rings.append([bm_chin.verts.new((x * MM, cy * MM, z * MM)) for x, z in ring_pts])
    bm_chin.faces.new(list(reversed(chin_rings[0])))
    bm_chin.faces.new(chin_rings[-1])
    for i in range(len(chin_rings) - 1):
        r0, r1 = chin_rings[i], chin_rings[i + 1]
        nr = len(r0)
        for k in range(nr):
            kn = (k + 1) % nr
            bm_chin.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    ob_chin = finalize_mesh_obj('DBM_SweptBellyTransition', bm_chin, M_CHASSIS, c02_dbm, bevel_mm=0.85, bevel_segs=3)
    # Bore top clean so chin never intrudes into action/trunnion interior
    apply_bool(ob_chin, add_cyl('_chin_bore', (0.0, 275.0, BARREL_Z), 20.5, 90.0, None, c02_dbm, segs=36, axis='Y'))
    # Carve central curved barricade-stop pocket into the swept chin (X = ±15.2 mm)
    bp_slot_pts = (
        [(243.5, 44.0), (288.0, 64.0), (288.0, 67.2), (243.5, 58.0)]
    )
    apply_bool(ob_chin, add_extrude_yz('_chin_bpcut', bp_slot_pts, -15.2, 15.2, None, c02_dbm))

    # Recessed Hardened Phosphate-Steel Curved Barricade Stop Insert following the EXACT smooth concave arc!
    bp_arc = cubic_bezier((243.5, 45.2), (257.5, 46.2), (270.0, 64.2), (294.0, 65.8), n=14, include_end=True)
    bp_pts = bp_arc + [(294.0, 69.2), (243.5, 62.0)]
    ob_bp = add_extrude_yz('DBM_SteelBarricadeStop', bp_pts, -14.8, 14.8, M_PHOS, c02_dbm, bevel_mm=0.55, segs=3)
    # Cut 12 razor-crisp fine-pitched (1.6 mm) CNC horizontal barricade engagement serrations along the smooth concave curve!
    bm_teeth = bmesh.new()
    for ti in range(12):
        # Sample along the active front engagement arc (indices 2..12 of bp_arc)
        f_idx = 1.6 + (ti / 11.0) * 9.8
        i0 = min(len(bp_arc) - 2, int(f_idx))
        frac = f_idx - i0
        y0, z0 = bp_arc[i0]
        y1, z1 = bp_arc[i0 + 1]
        ty = y0 + (y1 - y0) * frac
        tz = z0 + (z1 - z0) * frac
        dy, dz = y1 - y0, z1 - z0
        ang_x = math.atan2(dz, dy)
        # Outward normal points down-forward (+dz, -dy) normalized
        nl = math.hypot(dy, dz) + 1e-9
        ny, nz = dz / nl, -dy / nl
        M_t = Matrix.Translation((0.0, (ty + ny * 0.25) * MM, (tz + nz * 0.25) * MM)) @ Matrix.Rotation(ang_x + radians(45.0), 4, 'X')
        bmesh.ops.create_cube(bm_teeth, size=1.0, matrix=M_t @ Matrix.Diagonal((23.0 * MM, 1.05 * MM, 1.05 * MM, 1.0)))
    apply_bool(ob_bp, finalize_mesh_obj('_bp_teeth', bm_teeth, None, c02_dbm, smooth=False))
    # Twin side-bolted black-oxide Torx T15 cross-bolts cleanly locking the curved chin & steel barricade insert!
    for sign in (-1.0, 1.0):
        add_counterbored_torx_x(f'HW_BarricadeBolt_{sign}', ob_chin, sign * 24.0, sign, 257.0, 56.8, 1.85, M_OXIDE, M_DARK, c08_hw, cb_depth_mm=1.1, bolt_proud_mm=-0.10)

    # ==========================================================================
    # 03. VARIANT A FACTORY-STOCK SWEPT CNC TANG ADAPTER & ERGONOMIC THUMB SHELF
    #     Cleanly isolated in `03_TangTransition_VariantA` (100% smooth CNC curves!)
    # ==========================================================================
    wrist_xz = [
        (  0.0, 94.0), (  7.5, 93.8), ( 15.2, 92.6), ( 20.4, 88.8), ( 23.2, 82.0),
        ( 23.4, 71.0), ( 22.8, 63.0), ( 20.6, 56.5), ( 14.5, 50.0), (  6.4, 45.4),
        (  0.0, 44.9), ( -6.4, 45.4), (-14.5, 50.0), (-20.6, 56.5), (-22.8, 63.0),
        (-23.4, 71.0), (-23.2, 82.0), (-20.4, 88.8), (-15.2, 92.6), ( -7.5, 93.8)
    ]
    s0 = [Vector((x * 0.960 * MM, (20.2 + (94.0 - z) * 0.025) * MM, z * MM)) for x, z in wrist_xz]
    s1 = [Vector((x * 1.005 * MM, 32.0 * MM, (z + (0.6 if z < 55.0 else 0.0)) * MM)) for x, z in wrist_xz]
    s2 = [Vector((max(-24.0, min(24.0, x * 1.030)) * MM, 37.0 * MM, max(47.4, min(91.5, z)) * MM)) for x, z in wrist_xz]
    s3 = [Vector((max(-25.0, min(25.0, x * 1.060)) * MM, 76.0 * MM, max(48.6, min(99.5, z + (z - 70.0) * 0.16)) * MM)) for x, z in wrist_xz]
    s4 = [Vector((max(-25.8, min(25.8, x * 1.095)) * MM, 113.0 * MM, max(48.8, min(106.2, z + (z - 70.0) * 0.34)) * MM)) for x, z in wrist_xz]

    bm_fa = bmesh.new()
    vs = [[bm_fa.verts.new(p) for p in st] for st in (s0, s1, s2, s3, s4)]
    n_r = len(wrist_xz)
    bm_fa.faces.new(list(reversed(vs[0])))
    bm_fa.faces.new(vs[-1])
    for st_i in range(len(vs) - 1):
        for k in range(n_r):
            kn = (k + 1) % n_r
            bm_fa.faces.new((vs[st_i][k], vs[st_i][kn], vs[st_i + 1][kn], vs[st_i + 1][k]))
    finalize_mesh_obj('Tang_SweptBilletShroud', bm_fa, M_CHASSIS, c03_tang, bevel_mm=0.65, bevel_segs=3)

    # Precision Machined Nitride Interface Dust-Seal Ring (Y = 32.2..36.8 mm)
    bm_rg = bmesh.new()
    vr0 = [bm_rg.verts.new(Vector((x * 1.028 * MM, 32.2 * MM, max(46.2, min(93.8, z)) * MM))) for x, z in wrist_xz]
    vr1 = [bm_rg.verts.new(Vector((x * 1.048 * MM, 36.8 * MM, max(47.2, min(92.0, z)) * MM))) for x, z in wrist_xz]
    bm_rg.faces.new(list(reversed(vr0)))
    bm_rg.faces.new(vr1)
    for k in range(n_r):
        kn = (k + 1) % n_r
        bm_rg.faces.new((vr0[k], vr0[kn], vr1[kn], vr1[k]))
    finalize_mesh_obj('Tang_InterfaceCollar', bm_rg, M_NITRIDE, c03_tang, bevel_mm=0.45, bevel_segs=2)

    # Smooth Curved Sculpted Tang Side Cheek Bolsters + Flowing Cadex Ergonomic Thumb-Rest Shelf!
    tb_pts = (
        [(37.0, 52.8), (112.4, 49.0), (112.4, 106.2)]
        + cubic_bezier((112.4, 106.2), (94.0, 104.2), (68.0, 91.5), (37.0, 80.0), n=12, include_end=True)
    )
    tb_loop = rounded_loop_2d(tb_pts, [2.0, 1.4, 1.8] + [0.0] * 13, segs=5)
    for sign in (-1.0, 1.0):
        x0_t, x1_t = (20.8, 25.6) if sign > 0 else (-25.6, -20.8)
        ob_tb = add_extrude_yz(f'Tang_SculptedBolster_{sign}', tb_loop, x0_t, x1_t, M_SHROUD, c03_tang, bevel_mm=0.95, segs=3)
        # Smooth radiused CNC relief pocket inside tang bolster (R = 3.5 mm!)
        tp_yz = rounded_loop_2d([(50.0, 59.5), (103.0, 58.0), (103.0, 91.5), (62.0, 79.5)], 3.5, segs=7)
        apply_bool(ob_tb, add_extrude_yz(f'_tbp_{sign}', tp_yz,
                                         24.0 if sign > 0 else -27.5, 27.5 if sign > 0 else -24.0, None, c03_tang, bevel_mm=0.50, segs=2))
        # Flowing Bezier Ergonomic Thumb-Rest Shelf curving smoothly into the receiver line!
        th_pts = (
            cubic_bezier((68.0, 88.5), (84.0, 94.8), (98.0, 99.6), (111.5, 101.2), n=10, include_end=True)
            + [(111.5, 105.6)]
            + cubic_bezier((111.5, 105.6), (96.0, 104.0), (82.0, 99.2), (69.5, 93.0), n=10, include_end=True)
        )
        add_extrude_yz(f'Tang_ErgonomicThumbShelf_{sign}', th_pts,
                       min(sign * 23.8, sign * 26.8), max(sign * 23.8, sign * 26.8), M_CHASSIS, c03_tang, bevel_mm=0.75, segs=3)
        # Real Counterbored Black-Oxide Bedding Bolt + Satin 17-4PH Cross-Dowel Pin
        add_counterbored_torx_x(f'HW_TangBedBolt_{sign}', ob_tb, sign * 24.1, sign, 84.5, 73.5, 2.2, M_OXIDE, M_DARK, c03_tang, cb_depth_mm=1.1, bolt_proud_mm=-0.10)
        add_lathe(f'HW_TangDowel_{sign}', [
            (sign * 22.0, 0.0), (sign * 22.0, 1.55), (sign * 24.4, 1.55), (sign * 24.7, 1.15), (sign * 24.7, 0.0)
        ], 'X', (0.0, 62.5, 69.0), M_SS, c03_tang, segs=22)

    # ==========================================================================
    # 04. HEAVY PRECISION SPLIT-CLAMP BARREL-NUT TRUNNION BLOCK (Y = 268.0..320.0 mm)
    # ==========================================================================
    tr_xz = rounded_loop_2d([
        (-20.2, BELLY_Z), ( 20.2, BELLY_Z),
        ( 28.4,  75.0),   ( 28.4, 127.0),
        ( 22.4, 138.4),   ( 11.2, 141.0),
        (-11.2, 141.0),   (-22.4, 138.4),
        (-28.4, 127.0),   (-28.4,  75.0),
    ], [1.6, 1.6, 2.4, 2.4, 2.6, 1.6, 1.6, 2.6, 2.4, 2.4], segs=6)
    ob_trun = add_extrude_xz('Trun_BarrelNutClampBlock', tr_xz, 268.0, 320.0, M_SHROUD, c04_trun, bevel_mm=0.80, segs=3)
    apply_bool(ob_trun, add_cyl('_tr_bore', (0.0, 294.0, BARREL_Z), 20.5, 62.0, None, c04_trun, segs=48, axis='Y'))

    # Smooth Sculpted Concave Upper Action-to-Trunnion Shoulder Fairing (Y = 250..271 mm, Z = 104..139 mm!)
    # Eliminates the sheer 90-deg cliff where the round steel action cylinder enters the front trunnion shroud!
    # Clear of Starboard Ejection Port (ends at Y = 235 mm -> +15 mm safety clearance!)
    uf_curve = cubic_bezier((250.0, 105.0), (261.0, 106.5), (265.0, 127.0), (271.5, 138.8), n=12, include_end=True)
    bm_uf = bmesh.new()
    uf_rings = []
    for idx_u, (uy, uz_hi) in enumerate(uf_curve):
        t = idx_u / (len(uf_curve) - 1)
        w_out = 26.1 * (1.0 - t) + 28.1 * t
        w_sh  = 21.8 * (1.0 - t) + 22.4 * t
        w_top = 10.6 * (1.0 - t) + 11.2 * t
        uz_mid = 102.0 * (1.0 - t) + 126.0 * t
        uz_lo  = 101.2 * (1.0 - t) + 101.2 * t
        pts_u = [
            (-w_out, uz_lo), ( w_out, uz_lo),
            ( w_out, min(uz_mid, uz_hi - 0.5)), ( w_sh, uz_hi - 1.2), ( w_top, uz_hi),
            (-w_top, uz_hi), (-w_sh, uz_hi - 1.2), (-w_out, min(uz_mid, uz_hi - 0.5)),
        ]
        uf_rings.append([bm_uf.verts.new((x * MM, uy * MM, z * MM)) for x, z in pts_u])
    bm_uf.faces.new(list(reversed(uf_rings[0])))
    bm_uf.faces.new(uf_rings[-1])
    for i in range(len(uf_rings) - 1):
        r0, r1 = uf_rings[i], uf_rings[i + 1]
        nr = len(r0)
        for k in range(nr):
            kn = (k + 1) % nr
            bm_uf.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    ob_uf = finalize_mesh_obj('Trun_SweptUpperFairing', bm_uf, M_SHROUD, c04_trun, bevel_mm=0.65, bevel_segs=3)
    # Bore cleanly around the round steel action cylinder (Ø35.8 mm) so fairing hugs the action tube seamlessly!
    apply_bool(ob_uf, add_cyl('_uf_bore', (0.0, 260.0, BARREL_Z), 18.0, 40.0, None, c04_trun, segs=48, axis='Y'))
    # Keep top Picatinny rail zone crisp & flat
    apply_bool(ob_uf, add_box('_uf_topcut', -10.8, 10.8, 246.0, 274.0, 138.6, 146.0, None, c04_trun))

    # True crisp horizontal clamping split-seam groove + deep radiused clamping bolt pockets + 3 rounded stadium cooling gills!
    bm_tr_cuts = bmesh.new()
    for sign in (-1.0, 1.0):
        # 3 crisp rounded-stadium chamber cooling slots on 45° upper trunnion shoulders (ZERO sharp rectangles!)
        for gy in (279.0, 294.0, 309.0):
            make_beveled_stadium_pair_bm(
                bm_tr_cuts, (sign * 23.6, gy, 133.2), sign,
                length_mm=7.6, width_mm=6.2, wall_x_out=sign * 3.8, wall_x_in=-sign * 8.0,
                rot_y_deg=-sign * 34.0, chamfer_mm=0.65, segs=6
            )
    apply_bool(ob_trun, finalize_mesh_obj('_tr_gills', bm_tr_cuts, None, c04_trun))

    for sign in (-1.0, 1.0):
        # Crisp machined horizontal parting groove separating upper clamp & lower pinch saddle (Z = 96.5..98.3 mm)
        apply_bool(ob_trun, add_box(f'_tr_seam_{sign}',
                                    25.0 if sign > 0 else -31.0, 31.0 if sign > 0 else -25.0,
                                    266.0, 322.0, 96.6, 98.2, None, c04_trun))
        # Radiused Lower Pinch-Bolt Recess Pocket (Y = 274..314 mm, Z = 76.5..92.5 mm, R = 3.2 mm!)
        lp_yz = rounded_loop_2d([(274.5, 77.0), (313.5, 77.0), (313.5, 92.2), (274.5, 92.2)], 3.2, segs=7)
        apply_bool(ob_trun, add_extrude_yz(f'_tr_lp_{sign}', lp_yz,
                                           26.2 if sign > 0 else -31.0, 31.0 if sign > 0 else -26.2, None, c04_trun, bevel_mm=0.45, segs=2))
        # Upper radiused alignment flute beside the QD cup (Y = 274..294 mm, Z = 104..118 mm)
        up_yz = rounded_loop_2d([(274.5, 105.0), (293.0, 105.0), (293.0, 118.5), (274.5, 118.5)], 3.0, segs=7)
        apply_bool(ob_trun, add_extrude_yz(f'_tr_up_{sign}', up_yz,
                                           26.8 if sign > 0 else -31.0, 31.0 if sign > 0 else -26.8, None, c04_trun, bevel_mm=0.45, segs=2))

        # 2x Heavy Counterbored Black-Oxide Torx T25 Pinch Bolts + 1x Upper Anti-Rotation Shear Bolt!
        add_counterbored_torx_x(f'HW_TrunPinch1_{sign}', ob_trun, sign * 26.2, sign, 284.5, 84.6, 3.3, M_OXIDE, M_DARK, c08_hw, cb_depth_mm=1.6, bolt_proud_mm=-0.10)
        add_counterbored_torx_x(f'HW_TrunPinch2_{sign}', ob_trun, sign * 26.2, sign, 303.5, 84.6, 3.3, M_OXIDE, M_DARK, c08_hw, cb_depth_mm=1.6, bolt_proud_mm=-0.10)
        add_counterbored_torx_x(f'HW_TrunShear_{sign}',  ob_trun, sign * 26.8, sign, 283.8, 111.8, 2.2, M_OXIDE, M_DARK, c08_hw, cb_depth_mm=1.1, bolt_proud_mm=-0.10)
        # Genuine Machined 8-Scallop 17-4PH Stainless Anti-Rotation Flush QD Sling Cup!
        add_flanged_qd_cup_x(f'HW_TrunQD_{sign}', ob_trun, sign * 28.2, sign, 305.5, 111.2, M_SS, M_DARK, c08_hw)
        # Subtle Laser-Etched Torque Spec Decal ("T25 · 45 IN-LBS") right on trunnion flat shoulder!
        add_decal_quad_x(f'Trun_TorqueMark_{sign}', sign * 28.42, sign, 276.0, 302.0, 98.8, 104.2, mat_decal_trun, c04_trun)

    # Stepped Dark Nitride Barrel-Nut Lock Collar nestled cleanly at Y = 319.0..321.5 mm
    bn_prof = [
        (318.0, 17.5), (318.0, 23.0), (321.5, 23.0), (322.2, 21.8), (322.2, 17.5)
    ]
    add_lathe('Trun_InternalBarrelNut', bn_prof, 'Y', (0.0, 0.0, BARREL_Z), M_NITRIDE, c04_trun, segs=48)

    # ==========================================================================
    # 05. PRECISION OCTAGONAL SPLIT-SEAM FOREND CHASSIS TUBE (Y = 320.0..591.0 mm)
    #     ZERO silver bandage patches! ZERO sharp polygonal vents! ZERO cartoon grip pillows!
    # ==========================================================================
    # 5A) Concentric Dark Nitride Inner Thermal Barrel Liner (visible as deep mechanical layer through vents!)
    ob_lin = add_cyl('Fore_InnerThermalLiner', (0.0, 455.0, BARREL_Z), 21.4, 264.0, M_DARK, c05_fore, segs=48, axis='Y')
    apply_bool(ob_lin, add_cyl('_lin_bore', (0.0, 455.0, BARREL_Z), 19.3, 276.0, None, c05_fore, segs=48, axis='Y'))
    bm_lc = bmesh.new()
    for ly in (348.0, 396.0, 444.0, 492.0, 540.0):
        make_beveled_stadium_pair_bm(bm_lc, (0.0, ly, BARREL_Z + 3.5), 1.0, 32.0, 11.5, 26.0, -26.0, chamfer_mm=0.0, segs=6)
    apply_bool(ob_lin, finalize_mesh_obj('_lin_slots', bm_lc, None, c05_fore))

    # 5B) Lower Monolithic 7075-T6 Billet Forend Spine (Matte Graphite Cerakote, Z = 65.80..103.6 mm)
    #     Smooth R=2.2 mm outer octagonal radii + exact Z=65.80 mm Arca-Swiss flat sole!
    lo_outer = rounded_loop_2d([
        (-19.6, BELLY_Z), ( 19.6, BELLY_Z),
        ( 25.0,  71.4),   ( 27.6,  79.8),
        ( 27.6, 103.6),   ( 23.4, 103.6),
        ( 23.4,  81.2),   ( 20.6,  73.8),
        ( 16.4,  70.0),   (-16.4,  70.0),
        (-20.6,  73.8),   (-23.4,  81.2),
        (-23.4, 103.6),   (-27.6, 103.6),
        (-27.6,  79.8),   (-25.0,  71.4),
    ], [1.2, 1.2, 2.2, 2.2, 0.5, 0.5, 1.5, 1.5, 1.2, 1.2, 1.5, 1.5, 0.5, 0.5, 2.2, 2.2], segs=5)
    ob_lo = add_extrude_xz('Fore_LowerBilletSpine', lo_outer, 320.0, 591.0, M_CHASSIS, c05_fore, bevel_mm=0.55, segs=3)

    # Dedicated Smooth Radiused CNC Channels on Lower Spine Flanks (R = 3.6 mm circular end-mill corners!)
    for sign in (-1.0, 1.0):
        # Mid Grip Panel Recess (Y = 328..448 mm, Z = 80.5..98.8 mm, 2.0 mm recessed seat for low-profile G10 skin!)
        gb_yz = rounded_loop_2d([(328.0, 80.5), (448.0, 80.5), (448.0, 98.8), (328.0, 98.8)], 3.8, segs=8)
        apply_bool(ob_lo, add_extrude_yz(f'_lo_gb_{sign}', gb_yz,
                                         25.6 if sign > 0 else -30.5, 30.5 if sign > 0 else -25.6, None, c05_fore, bevel_mm=0.45, segs=2))
        # Forward MIL-STD M-LOK Recessed Track (Y = 458..582 mm, Z = 82.0..97.4 mm, R = 3.6 mm!)
        mt_yz = rounded_loop_2d([(458.0, 82.0), (582.0, 82.0), (582.0, 97.4), (458.0, 97.4)], 3.6, segs=8)
        apply_bool(ob_lo, add_extrude_yz(f'_lo_mt_{sign}', mt_yz,
                                         25.8 if sign > 0 else -30.5, 30.5 if sign > 0 else -25.8, None, c05_fore, bevel_mm=0.45, segs=2))

    # TRUE Rounded-Stadium MIL-STD M-LOK Slots with 45° Exterior CNC Chamfers ONLY inside Forward Track (Y = 480, 520, 560 mm)!
    bm_lo_ml = bmesh.new()
    for sign in (-1.0, 1.0):
        for fy in (480.0, 520.0, 560.0):
            make_beveled_stadium_pair_bm(
                bm_lo_ml, (0.0, fy, 89.7), sign,
                length_mm=31.6, width_mm=7.0, wall_x_out=sign * 25.8, wall_x_in=sign * 19.5,
                rot_y_deg=0.0, chamfer_mm=0.80, segs=8
            )
    apply_bool(ob_lo, finalize_mesh_obj('_lo_mlok', bm_lo_ml, None, c05_fore))

    # Underside 6 o'clock Rounded Stadium Cooling Ports (strictly fore/aft of solid Y=415..495 mm Bipod Pad!)
    for by in (344.0, 384.0, 524.0, 564.0):
        apply_bool(ob_lo, make_stadium_cutter(f'_bport_{by}', (0.0, by, BELLY_Z + 2.5), 'Z', 28.0, 11.5, 16.0, c05_fore, segs=8))

    # Integrated Full-Length Hard-Anodized Arca-Swiss 45° Dovetail Track + Stainless Safety Stop Screws (EXACT Z = 65.80 mm!)
    for sign in (-1.0, 1.0):
        arca_xz = [(sign * 15.2, BELLY_Z + 0.03), (sign * 20.6, BELLY_Z + 0.03), (sign * 18.6, BELLY_Z + 3.2), (sign * 15.2, BELLY_Z + 3.2)]
        add_extrude_xz(f'Fore_ArcaDovetail_{sign}', arca_xz if sign > 0 else list(reversed(arca_xz)), 322.0, 588.0, M_NITRIDE, c05_fore, bevel_mm=0.20, segs=2)
    for ay in (328.0, 582.0):
        add_cyl(f'HW_ArcaSafetyStop_{ay}', (0.0, ay, BELLY_Z + 1.0), 2.1, 2.0, M_SS, c08_hw, segs=20, axis='Z', bevel_mm=0.15)

    # 5C) TRUE CONTOURED LOW-PROFILE G10 / NYLON-66 TACTICAL HANDGUARD GRIP SKINS (Y = 330..446 mm!)
    #     Replaces R2's 3 cheap cartoon blocks! Smooth sweeping R=3.4 mm radiused contoured panel per side,
    #     precision-milled with 22 FINE forward-canted (18°) 1.6 mm tactical traction ribs + circular stainless M-LOK screw bushings!
    for sign in (-1.0, 1.0):
        # Smooth contoured ergonomic grip skin profile fitting snugly inside the milled bay (X <= +/-28.25 mm -> preserves MW19 grip!)
        skin_yz = rounded_loop_2d([(330.5, 81.4), (445.5, 81.4), (445.5, 97.9), (330.5, 97.9)], 3.4, segs=8)
        x0_s, x1_s = (25.4, 28.15) if sign > 0 else (-28.15, -25.4)
        ob_skin = add_extrude_yz(f'Fore_G10GripSkin_{sign}', skin_yz, x0_s, x1_s, M_G10, c05_fore, bevel_mm=0.85, segs=3)
        # Sculpt subtle longitudinal ergonomic thumb/finger bevel along top & bottom edges of the G10 skin
        # Cut 22 dense fine-pitched (18° canted) tactical traction flutes (identical realism to QJB-201 V7!)
        bm_ribs = bmesh.new()
        for ry in np.linspace(338.0, 438.0, 22):
            # Keep clean circular mounting islands around the 2 real M-LOK screw stations (Y=358 & Y=418 mm)
            if abs(ry - 358.0) < 6.2 or abs(ry - 418.0) < 6.2:
                continue
            r_yz = rounded_loop_2d([
                (float(ry) - 0.55 - 1.6, 83.2), (float(ry) + 0.55 - 1.6, 83.2),
                (float(ry) + 0.55 + 1.6, 96.1), (float(ry) - 0.55 + 1.6, 96.1),
            ], 0.35, segs=3)
            rx0 = (26.90) if sign > 0 else (-29.2)
            rx1 = (29.20) if sign > 0 else (-26.90)
            v0 = [bm_ribs.verts.new((rx0 * MM, y * MM, z * MM)) for y, z in r_yz]
            v1 = [bm_ribs.verts.new((rx1 * MM, y * MM, z * MM)) for y, z in r_yz]
            n = len(r_yz)
            bm_ribs.faces.new(list(reversed(v0)))
            bm_ribs.faces.new(v1)
            for i in range(n):
                j = (i + 1) % n
                bm_ribs.faces.new((v0[i], v0[j], v1[j], v1[i]))
        apply_bool(ob_skin, finalize_mesh_obj(f'_g10_ribs_{sign}', bm_ribs, None, c05_fore))
        # 2x Recessed Flanged Stainless M-LOK Bushings + Counterbored Black-Oxide Torx T15 Fasteners!
        for sy in (358.0, 418.0):
            # Precision circular steel escutcheon ring seated flush in the G10 panel
            cb_s = add_cyl(f'_g10_cb_{sign}_{sy}', (sign * 27.6, sy, 89.65), 3.6, 2.2, None, c05_fore, segs=28, axis='X')
            apply_bool(ob_skin, cb_s)
            add_lathe(f'HW_G10Escutcheon_{sign}_{sy}', [
                (sign * 26.6, 2.2), (sign * 26.6, 3.5), (sign * 28.05, 3.5), (sign * 28.22, 3.15), (sign * 28.22, 2.35), (sign * 26.6, 2.2)
            ], 'X', (0.0, sy, 89.65), M_PHOS, c08_hw, segs=28)
            add_counterbored_torx_x(f'HW_G10Screw_{sign}_{sy}', None, sign * 28.15, sign, sy, 89.65, 2.15, M_OXIDE, M_DARK, c08_hw, cb_depth_mm=1.2, bolt_proud_mm=-0.12)

    # 5D) Upper Contoured Warm-Tungsten Cerakote Thermal Shroud Bridge (Z = 104.7..140.8 mm, Y = 320..591 mm)
    #     Crisp 1.1 mm horizontal precision lap-joint seam with integral machined clamping bosses (ZERO stuck-on postage stamps!)
    up_outer = rounded_loop_2d([
        (-27.6, 104.7), (-27.6, 126.8), (-22.0, 137.8), (-10.6, 140.8),
        ( 10.6, 140.8), ( 22.0, 137.8), ( 27.6, 126.8), ( 27.6, 104.7),
        ( 23.4, 104.7), ( 23.4, 125.0), ( 18.8, 134.2), (  9.2, 136.6),
        ( -9.2, 136.6), (-18.8, 134.2), (-23.4, 125.0), (-23.4, 104.7),
    ], [0.5, 2.2, 2.4, 1.4, 1.4, 2.4, 2.2, 0.5, 0.5, 1.6, 1.6, 1.0, 1.0, 1.6, 1.6, 0.5], segs=5)
    ob_up = add_extrude_xz('Fore_UpperTungstenShroud', up_outer, 320.0, 591.0, M_SHROUD, c05_fore, bevel_mm=0.55, segs=3)

    # Smooth Radiused Recessed Upper Flank Channel (Y = 328..582 mm, Z = 110.2..125.4 mm, R = 3.6 mm!)
    for sign in (-1.0, 1.0):
        # Keep Port forward QD boss zone (Y=542..576) SOLID billet — ZERO stuck-on patches!
        y_end_ch = 582.0 if sign > 0 else 538.0
        uc_yz = rounded_loop_2d([(328.0, 110.2), (y_end_ch, 110.2), (y_end_ch, 125.4), (328.0, 125.4)], 3.6, segs=8)
        apply_bool(ob_up, add_extrude_yz(f'_up_ch_{sign}', uc_yz,
                                         25.8 if sign > 0 else -30.5, 30.5 if sign > 0 else -25.8, None, c05_fore, bevel_mm=0.45, segs=2))

    # TRUE Rounded-Stadium Cooling Vents with Crisp 45° Exterior CNC Chamfers (3/9 o'clock + 10:30/1:30 o'clock!)
    bm_up_vents = bmesh.new()
    for vy in (350.0, 392.0, 434.0, 476.0, 518.0, 560.0):
        # 10:30 & 1:30 o'clock 45° beveled upper shoulder stadium ports (visible in 1P ADS!)
        for sign in (-1.0, 1.0):
            make_beveled_stadium_pair_bm(
                bm_up_vents, (sign * 22.8, vy, 132.8), sign,
                length_mm=27.0, width_mm=7.2, wall_x_out=sign * 3.2, wall_x_in=-sign * 8.0,
                rot_y_deg=-sign * 34.0, chamfer_mm=0.75, segs=8
            )
            # 3 & 9 o'clock main flank stadium ports (skip right tactical rail zone Y>=470 on +X, skip left QD rib Y>=540 on -X!)
            if sign > 0 and vy >= 470.0:
                continue
            if sign < 0 and vy >= 540.0:
                continue
            make_beveled_stadium_pair_bm(
                bm_up_vents, (0.0, vy, 117.8), sign,
                length_mm=28.0, width_mm=7.6, wall_x_out=sign * 25.8, wall_x_in=sign * 19.5,
                rot_y_deg=0.0, chamfer_mm=0.80, segs=8
            )
    apply_bool(ob_up, finalize_mesh_obj('_up_vents', bm_up_vents, None, c05_fore))

    # Integral Flush 8-Scallop Stainless Forward QD Cup machined directly into solid Port (-X) upper rib (Y = 558 mm)!
    add_flanged_qd_cup_x('HW_ForePortQD', ob_up, -27.4, -1.0, 558.0, 117.6, M_SS, M_DARK, c08_hw)

    # INTEGRAL CNC LAP-JOINT LOCKING TABS & COUNTERBORED TORX T20 SCREWS along the horizontal split seam!
    # (Replaces R2's 3 ugly silver square postage stamps with real recessed dark billet clamping hardware!)
    for sign in (-1.0, 1.0):
        for ly in (330.0, 452.0, 578.0):
            # Sleek radiused integral dark billet locking rib recessed cleanly across the parting seam
            lk_yz = rounded_loop_2d([(ly - 5.2, 99.6), (ly + 5.2, 99.6), (ly + 5.2, 108.8), (ly - 5.2, 108.8)], 2.2, segs=6)
            ob_lk = add_extrude_yz(f'Fore_SeamClampBoss_{sign}_{ly}', lk_yz,
                                   25.4 if sign > 0 else -27.95, 27.95 if sign > 0 else -25.4, M_PHOS, c05_fore, bevel_mm=0.40, segs=2)
            # Single clean counterbored black-oxide Torx T20 clamping screw centered on each integral lug!
            add_counterbored_torx_x(f'HW_SeamLock_{sign}_{ly}', ob_lk, sign * 27.90, sign, ly, 104.2, 1.9, M_OXIDE, M_DARK, c08_hw, cb_depth_mm=1.0, bolt_proud_mm=-0.10)

    # ==========================================================================
    # 06. TRUE MIL-STD-1913 FLUSH MONOLITHIC TOP RAIL & ARCHED BRIDGE (EXACT Z = 144.83 mm!)
    # ==========================================================================
    add_mil1913_rail_top('TopRail_MIL1913_Monolithic', 108.0, FOREND_NOSE_Y, TOP_RAIL_CREST_Z, 138.8, M_NITRIDE, c06_top, pitch=10.0, slot_w=5.25)

    # Sculpted Arched Receiver Top Rail Riser Bridge (connects round action tube cleanly to top rail at Z=139.2!)
    rb_xz = rounded_loop_2d([
        (-10.8, 127.0), (10.8, 127.0), (10.2, 139.2), (-10.2, 139.2)
    ], 1.2, segs=4)
    ob_rb = add_extrude_xz('TopRail_ReceiverBridge', rb_xz, 108.0, 270.0, M_NITRIDE, c06_top, bevel_mm=0.45, segs=2)
    apply_bool(ob_rb, add_cyl('_rb_bore', (0.0, 189.0, BARREL_Z), 17.6, 180.0, None, c06_top, segs=44, axis='Y'))
    # Crisp arched side lightening scallops under the receiver scope bridge (AI AXMC signature!)
    for ry in (152.0, 189.0, 226.0):
        apply_bool(ob_rb, make_stadium_cutter(f'_rb_arch_{ry}', (0.0, ry, 134.8), 'X', 24.0, 4.4, 28.0, c06_top, segs=8))
    # 4x Receiver Top-Rail Base Screws visible on side boss
    for sign in (-1.0, 1.0):
        for ry in (118.0, 256.0):
            add_counterbored_torx_x(f'HW_BridgePin_{sign}_{ry}', ob_rb, sign * 10.4, sign, ry, 135.2, 1.5, M_OXIDE, M_DARK, c08_hw, cb_depth_mm=0.8, bolt_proud_mm=-0.10)

    # ==========================================================================
    # 07. EXACT STARBOARD 8-SLOT MIL-STD-1913 RAIL (X=+36.0 mm) & PRECISION CNC NOSE CAP
    # ==========================================================================
    # 7A) Real Bolted MIL-STD-1913 Starboard Forward Tactical Rail (0.00 mm flush with FL-01 / RL-01 / BL-01!)
    ob_sr = add_mil1913_rail_side('RightRail_MIL1913_8Slot', 25.8, RIGHT_RAIL_X, RIGHT_RAIL_Y0, RIGHT_RAIL_Y1, RIGHT_RAIL_Z, M_NITRIDE, c07_nose, n_teeth=8, pitch=9.5, slot_w=4.9)
    # 2x Flush Countersunk Black-Oxide M-LOK Rail Fasteners inside the central longitudinal rail trough!
    for ry in (500.5, 561.5):
        add_counterbored_torx_x(f'HW_RightRailBolt_{ry}', None, RIGHT_RAIL_X - 1.35, 1.0, ry, RIGHT_RAIL_Z, 2.0, M_OXIDE, M_DARK, c08_hw, cb_depth_mm=1.0, bolt_proud_mm=-0.12)

    # 7B) Precision Bolted Twin-Tier Aerospace Front Nose Cap (Y = 591.0..614.0 mm — ZERO diagonal shading creases!)
    nc_base_xz = rounded_loop_2d([
        (-19.8, BELLY_Z), ( 19.8, BELLY_Z),
        ( 25.4,  71.8),   ( 28.2,  80.2),
        ( 28.2, 127.0),   ( 22.4, 138.2),
        ( 10.8, 141.0),   (-10.8, 141.0),
        (-22.4, 138.2),   (-28.2, 127.0),
        (-28.2,  80.2),   (-25.4,  71.8),
    ], [1.6, 1.6, 2.4, 2.4, 2.4, 2.4, 1.4, 1.4, 2.4, 2.4, 2.4, 2.4], segs=6)
    ob_nc = add_extrude_xz('Nose_BoltedBilletCap', nc_base_xz, 591.0, 610.0, M_SHROUD, c07_nose, bevel_mm=0.95, segs=3)
    apply_bool(ob_nc, add_cyl('_nc_bore', (0.0, 602.0, BARREL_Z), 20.6, 36.0, None, c07_nose, segs=48, axis='Y'))
    # Subtle stepped front lower bevel recess (adds crisp multi-tier aerospace nose depth!)
    apply_bool(ob_nc, add_box('_nc_step', -15.5, 15.5, 605.0, 616.0, 65.0, 86.0, None, c07_nose, bevel_mm=1.0, segs=2))

    # Sculpted Front Concentric Muzzle Brow Cap (Y = 609.0..614.0 mm)
    brow_xz = rounded_loop_2d([
        (-21.0,  91.0), ( 21.0,  91.0),
        ( 26.2, 101.0), ( 26.2, 125.5),
        ( 20.8, 136.2), ( 10.6, 139.2),
        (-10.6, 139.2), (-20.8, 136.2),
        (-26.2, 125.5), (-26.2, 101.0),
    ], [2.4, 2.4, 2.6, 2.6, 2.4, 1.4, 1.4, 2.4, 2.6, 2.6], segs=6)
    ob_brow = add_extrude_xz('Nose_FrontMuzzleBrow', brow_xz, 608.5, FOREND_NOSE_Y, M_CHASSIS, c07_nose, bevel_mm=0.80, segs=3)
    apply_bool(ob_brow, add_cyl('_br_bore', (0.0, 611.0, BARREL_Z), 20.6, 16.0, None, c07_nose, segs=48, axis='Y'))

    # Precision Lathe-Turned Hardened Phosphate Steel Concentric Floating Collar (EXACT ID = Ø37.0 mm, >= 5.0 mm radial gap!)
    crown_prof = [
        (593.0, 18.5), (593.0, 21.2), (610.5, 21.2), (613.5, 20.5),
        (614.0, 19.6), (614.0, 19.0), (613.0, 18.5), (593.0, 18.5)
    ]
    ob_cr = add_lathe('Nose_ConcentricMuzzleCrown', crown_prof, 'Y', (0.0, 0.0, BARREL_Z), M_PHOS, c07_nose, segs=56)
    # 6 subtle radial machined spanner/cooling notches milled around the front concentric crown lip!
    bm_sp = bmesh.new()
    for k in range(6):
        a = k * tau / 6.0 + pi / 6.0
        M_sp = Matrix.Translation((20.8 * cos(a) * MM, 613.2 * MM, (BARREL_Z + 20.8 * sin(a)) * MM)) @ Matrix.Rotation(a, 4, 'Y')
        bmesh.ops.create_cube(bm_sp, size=1.0, matrix=M_sp @ Matrix.Diagonal((3.4 * MM, 3.6 * MM, 2.6 * MM, 1.0)))
    apply_bool(ob_cr, finalize_mesh_obj('_cr_notches', bm_sp, None, c07_nose, smooth=False))

    # 4x Counterbored Black-Oxide Torx T15 Radial Nose-Cap Locking Bolts!
    for sign in (-1.0, 1.0):
        add_counterbored_torx_x(f'HW_NoseBoltTop_{sign}', ob_nc, sign * 28.1, sign, 600.5, 117.5, 2.0, M_OXIDE, M_DARK, c08_hw, cb_depth_mm=1.2, bolt_proud_mm=-0.10)
        add_counterbored_torx_x(f'HW_NoseBoltBot_{sign}', ob_nc, sign * 28.1, sign, 600.5,  89.5, 2.0, M_OXIDE, M_DARK, c08_hw, cb_depth_mm=1.2, bolt_proud_mm=-0.10)

    sub_cols = {
        '01_Receiver_BeddingBlock':    c01_recv,
        '02_DBM_TriggerGuard_Magwell': c02_dbm,
        '03_TangTransition_VariantA':  c03_tang,
        '04_Trunnion_ClampBlock':      c04_trun,
        '05_Forend_ChassisTube':       c05_fore,
        '06_TopRail_1913_Bridge':      c06_top,
        '07_RightRail_And_NoseCap':    c07_nose,
        '08_Fasteners_Hardware':       c08_hw,
    }
    return root_main, c03_tang, sub_cols
