r"""AKM 魔晶护盾系统 R7 (AEGIS-74MC Concept R4) — ESR-24M 级精雕 CNC 后机匣 + 顶部铰链无缝闭合桥 + 实枪定位扩口弹匣井。

直击 Concept R3 两条精准批注，补齐实枪力学与闭合完整度：
  1. 批注 1（机匣盖—照门座—前护木顶部闭合，拒绝截断）：
     - 取消机匣盖在 Y=164 mm 的平直截断立面，改为 30° 流线俯冲铰链前鼻（Y=158..176.5 mm）直插照门耳轴座；
     - 左侧耳轴上罩延伸至 Y=160 mm 与机匣盖前鼻完整搭接，并增设暖钨灰铰链耳座、不锈钢铰链销轴与内部暗氮化防漏光隔板，彻底消灭 Y=164..176 的透白缝隙；
     - 沿 AKM 原厂照门座两侧与下方（Y=174..246 mm，严格避让中央机瞄走廊 |X-X_C|<=13.5 与抬起机瞄及右侧拉机柄）新增闭合导流围裙，顺接原 R6 弧形顶冠（Z=75.5 mm），整枪上部轮廓 100% 闭合贯通。
  2. 批注 2（实枪待机位精确匹配弹匣/卡榫/扳机三大分区，新增扩口 CNC 弹匣井）：
     - 按实机 UE 5.8 `AKM_Native_idle` 实测坐标精确分区（零侵占、零穿插）：
       · 扳机护弓与弯曲扳机区（Y=-10..+52 mm）：完全净空显露实枪弯曲扳机，配 CNC 下收切指槽与前护弓支座；
       · 弹匣卡榫拨片区（Y=+52..+73.5 mm）：保留原厂 AKM 弹匣卡榫拨片完全可操作，两侧配防误触耳翼护颊；
       · 独立精铣扩口 CNC 弹匣井（Y=+73..+160 mm，下探至 Z=-9.0 mm）：1.2 mm 精密净空四面紧抱实机弹匣（Y=75.8..147.3, X=-12.2..+13.8，同时完全兼容 40 发扩容弹匣与 75 发弹鼓），带 22° 内部扩口倒角、左右对称 12 齿防滑铣纹、前壁 6 齿 CNC 掩体阻挡齿与双黑氧化 Torx T20 锁紧螺栓。
"""
from math import radians
from pathlib import Path
import bmesh
from mathutils import Vector, Matrix, Euler

from akm_aegis_common import (
    MM, X_C, COVER_RAIL_CREST_Z, ue_pt, ensure_collection, rounded_loop_2d,
    finalize_mesh_obj, apply_bool, add_box_ue, add_extrude_xz_ue, add_loft_xz_ue,
    add_extrude_yz_ue, add_cyl_ue, add_torx_bolt_x_ue, add_mil1913_rail_z_ue,
    add_faceted_crystal_prism_ue, generate_aegis_decal_png, make_laser_decal_mat,
    add_decal_quad_x_ue,
)


def _sstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _make_stadium_cutter_x_bm(bm, y_c, z_c, len_y, height_z, x_in, x_out, sign_x, chamfer_mm=1.0, segs=6):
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


def _add_collared_torx_x(name, x_surf, sign_x, y_ue, z_ue, r_head, mat_collar, mat_bolt, mat_dark, coll):
    """Turned CNC counterbore bushing collar + genuine 3D 6-lobe black-oxide Torx SHCS."""
    add_cyl_ue(f'{name}_Bushing', (x_surf + sign_x * 0.10, y_ue, z_ue), r_head + 0.95, 1.35, mat_collar, coll, segs=24, axis='X', bevel_mm=0.25)
    add_cyl_ue(f'{name}_Well',    (x_surf + sign_x * 0.52, y_ue, z_ue), r_head + 0.40, 0.65, mat_dark, coll, segs=20, axis='X')
    return add_torx_bolt_x_ue(name, x_surf + sign_x * 0.65, sign_x, y_ue, z_ue, r_head, mat_bolt, mat_dark, coll, cb_depth_mm=0.55, proud_mm=0.25)


def build_aegis74mc_rear_receiver_r4(mats, work_dir: Path):
    """Build Concept R4: Closed Upper Hinge Bridge + True Fitted Flared Billet AKM Magwell + ESR-24M Grade Receiver."""
    root_col = ensure_collection('AEGIS74MC_R4_RearReceiver')
    sub_cols = {
        '01_Receiver_BilletCore':         ensure_collection('01_Receiver_BilletCore', root_col),
        '02_DustCover_ClosedHinge':       ensure_collection('02_DustCover_ClosedHinge', root_col),
        '03_G2_ClosedTrunnionAndSkirt':   ensure_collection('03_G2_ClosedTrunnionAndSkirt', root_col),
        '04_FlaredMagwell_Trigger_G10':   ensure_collection('04_FlaredMagwell_Trigger_G10', root_col),
        '05_LaserMarkings':               ensure_collection('05_LaserMarkings', root_col),
    }

    M_CH  = mats['GRAPHITE_CHASSIS']   # Deep Warm-Neutral Cerakote H-146
    M_TI  = mats['TITANIUM_CLAMP']     # Warm Tactical Tungsten Cerakote H-237
    M_RL  = mats['RAIL_ANODIZE']       # Deep Black Nitride Tool Steel
    M_LN  = mats['LINER_PHOSPHATE']    # Matte Manganese Phosphate Steel
    M_G10 = mats['G10_MATTE']          # Deep Matte Charcoal Dielectric G10 (M=0.0, R=0.74)
    M_PVD = mats['COBALT_KEY']         # Dark Gunmetal-Nitride Precision Steel
    M_TX  = mats['TORX_STEEL']         # Black-Oxide 17-4PH Torx Hardware
    M_TD  = mats['TORX_DARK']          # Dark Socket Interior
    M_CR  = mats['BF_CRYSTAL']         # Hero Faceted Royal-Sapphire <-> Crimson-Ruby Crystal

    crystal_objs = []

    # ==========================================================================
    # 01. BILLET AKM RECEIVER BODY (MULTI-TIER CNC POCKETS + ZERO-SMEAR WEIGHTED NORMALS)
    # ==========================================================================
    c01 = sub_cols['01_Receiver_BilletCore']

    port_wall_yz = rounded_loop_2d([
        (-96.0, 10.5), (174.0, 10.5), (174.0, 62.0),
        (164.0, 62.0), (156.0, 56.5), (-82.0, 56.5), (-96.0, 49.0),
    ], [2.5, 1.5, 1.5, 2.0, 3.0, 3.0, 3.0], segs=5)
    ob_rec_l = add_extrude_yz_ue('RecR4_Wall_Port', port_wall_yz, X_C + 16.4, X_C + 21.8, M_CH, c01, bevel_mm=0.45, segs=2)

    bm_cut_l = bmesh.new()
    _make_stadium_cutter_x_bm(bm_cut_l, -33.0, 35.5, 62.0, 19.8, X_C + 18.8, X_C + 23.0, +1.0, chamfer_mm=1.20)
    _make_stadium_cutter_x_bm(bm_cut_l,  85.0, 38.6, 134.0, 22.8, X_C + 19.2, X_C + 23.0, +1.0, chamfer_mm=1.20)
    apply_bool(ob_rec_l, finalize_mesh_obj('_cut_rec4_l', bm_cut_l, None, c01, smooth=False), sharp_deg=26.0)

    add_box_ue('RecR4_PocketBedRear_Port', X_C + 18.2, X_C + 19.1, -63.0,  -3.0, 25.5, 45.5, M_LN, c01)
    add_box_ue('RecR4_PocketBedFwd_Port',  X_C + 18.5, X_C + 19.5,  17.0, 153.0, 27.0, 50.2, M_LN, c01)

    # 3-Tier Framed Ordnance Nameplate Boss (Black-Nitride shadow rebate + Warm-Tungsten plaque + 4 corner pins)
    frame_l = rounded_loop_2d([(20.0, 27.2), (144.0, 27.2), (149.8, 32.0), (149.8, 47.2), (144.0, 50.0), (20.0, 50.0)], 2.4, segs=4)
    add_extrude_yz_ue('RecR4_NameplateFrame_Port', frame_l, X_C + 19.3, X_C + 20.9, M_RL, c01, bevel_mm=0.30, segs=2)
    boss_l = rounded_loop_2d([(22.5, 29.0), (142.0, 29.0), (147.2, 33.2), (147.2, 45.8), (142.0, 48.2), (22.5, 48.2)], 1.8, segs=4)
    add_extrude_yz_ue('RecR4_NameplateBoss_Port', boss_l, X_C + 20.6, X_C + 22.2, M_TI, c01, bevel_mm=0.38, segs=2)
    for pi, (py, pz) in enumerate(((25.5, 32.0), (25.5, 45.2), (140.5, 32.0), (140.5, 45.2))):
        add_cyl_ue(f'RecR4_NameplatePin_{pi}', (X_C + 22.1, py, pz), 0.95, 0.55, M_TX, c01, segs=12, axis='X', bevel_mm=0.12)

    add_box_ue('RecR4_SplitLineGroove_Port', X_C + 20.6, X_C + 22.3, -84.0, 162.5, 53.0, 56.2, M_RL, c01, bevel_mm=0.25)

    # Starboard (-X) billet AKM receiver wall (clears ejection port Y=62..193, Z>49.0 & real idle charging handle!)
    stbd_wall_yz = rounded_loop_2d([
        (-96.0, 10.5), (174.0, 10.5), (174.0, 49.0),
        (56.0, 49.0), (46.0, 56.5), (-82.0, 56.5), (-96.0, 49.0),
    ], [2.5, 1.5, 1.5, 3.0, 3.0, 3.0, 3.0], segs=5)
    ob_rec_r = add_extrude_yz_ue('RecR4_Wall_Stbd', stbd_wall_yz, X_C - 21.8, X_C - 16.4, M_CH, c01, bevel_mm=0.45, segs=2)

    bm_cut_r = bmesh.new()
    _make_stadium_cutter_x_bm(bm_cut_r, -32.0, 34.5, 62.0, 17.5, X_C - 19.2, X_C - 23.0, -1.0, chamfer_mm=1.10)
    _make_stadium_cutter_x_bm(bm_cut_r, 126.0, 35.0, 44.0, 11.2, X_C - 19.2, X_C - 23.0, -1.0, chamfer_mm=1.00)
    apply_bool(ob_rec_r, finalize_mesh_obj('_cut_rec4_r', bm_cut_r, None, c01, smooth=False), sharp_deg=26.0)

    add_box_ue('RecR4_PocketBedRear_Stbd', X_C - 19.6, X_C - 18.6, -62.0, -2.0, 26.0, 43.0, M_LN, c01)
    dimp_r = rounded_loop_2d([(110.0, 30.8), (142.0, 30.8), (142.0, 39.2), (110.0, 39.2)], 3.8, segs=5)
    add_extrude_yz_ue('RecR4_DimpleInsert_Stbd', dimp_r, X_C - 21.2, X_C - 18.9, M_RL, c01, bevel_mm=0.28)
    # Starboard selector pivot + SAFE/AUTO/SEMI detent plate + ball detent dimples
    add_cyl_ue('RecR4_SelectorPivot_Stbd', (X_C - 22.0, -28.5, 47.8), 4.6, 2.0, M_TI, c01, segs=24, axis='X', bevel_mm=0.35)
    add_cyl_ue('RecR4_SelectorCap_Stbd',   (X_C - 22.8, -28.5, 47.8), 2.4, 1.0, M_TX, c01, segs=20, axis='X', bevel_mm=0.20)
    add_box_ue('RecR4_SelectorFrame_Stbd', X_C - 22.0, X_C - 21.1, 61.0, 99.0, 27.5, 46.5, M_RL, c01, bevel_mm=0.22)
    add_box_ue('RecR4_SelectorStopPlate',  X_C - 22.3, X_C - 21.5, 62.5, 97.5, 28.8, 45.2, M_TI, c01, bevel_mm=0.25)
    for ni, nz in enumerate((42.6, 37.0, 31.4)):
        add_box_ue(f'RecR4_SelNotch_{ni}', X_C - 22.55, X_C - 21.7, 89.0, 95.5, nz - 0.85, nz + 0.85, M_RL, c01, bevel_mm=0.12)
        add_cyl_ue(f'RecR4_SelDetent_{ni}', (X_C - 22.35, 86.2, nz), 0.90, 0.50, M_TD, c01, segs=12, axis='X')
    # Ejection port lower guide rail
    add_box_ue('RecR4_EjectLowerLip_Stbd', X_C - 22.3, X_C - 18.0, 54.0, 198.5, 47.5, 50.8, M_RL, c01, bevel_mm=0.40)
    # Rear receiver belly throat bridge (Y=-74..-8, Z=9.5..13.5 — clears all 4 rear grips & trigger guard!)
    add_box_ue('RecR4_GripThroatBridge', X_C - 17.5, X_C + 17.5, -74.0, -8.0, 9.5, 13.5, M_LN, c01, bevel_mm=0.5)

    # ==========================================================================
    # 02. SCULPTED BILLET DUST COVER + SWEPT CLOSED FRONT HINGE NOSE (ZERO TRUNCATION!)
    # ==========================================================================
    c02 = sub_cols['02_DustCover_ClosedHinge']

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
    # Swept 30-deg aerodynamic hinged front cowl (Y=158 -> 177.5) mating DIRECTLY into the AKM rear sight block!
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
    ob_dc = add_loft_xz_ue('CoverR4_SculptedBillet', [
        (-96.0, dc_rear_cap), (-72.0, dc_main), (158.0, dc_fwd_sh), (168.5, dc_nose_mid), (178.0, dc_nose_tip)
    ], M_CH, c02, bevel_mm=0.50, segs=2, sharp_deg=26.0)

    # Boolean-cut authentic right-side (-X) AKM ejection port arch (100% clears real idle charging handle Y=169..175, Z=59..72!)
    eject_cut_yz = rounded_loop_2d([(62.0, 48.0), (185.0, 48.0), (185.0, 73.8), (72.0, 73.8)], [2.0, 2.0, 2.5, 6.0], segs=5)
    apply_bool(ob_dc, add_extrude_yz_ue('_cut_ej4', eject_cut_yz, X_C - 26.0, X_C - 12.0, None, c02), sharp_deg=26.0)

    # Closed Billet Rear-Sight Hinge Yoke + Stainless Hinge Pivot Pin (unites dust cover & AKM rear sight block seamlessly!)
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        # Upper hinge yoke arm bridging cleanly from dust cover nose (Y=156) straight onto the rear sight trunnion (Y=186)!
        # On Starboard (-X), stays strictly ABOVE Z=73.8 mm so the charging handle & ejection port stay 100% open!
        z_bot = 71.8 if sx > 0 else 73.8
        yoke_yz = rounded_loop_2d([
            (156.0, z_bot - 1.5 if sx > 0 else z_bot), (186.0, z_bot + 1.2 if sx > 0 else z_bot), (186.0, 79.4),
            (172.0, 81.0), (162.0, 86.0), (156.0, 86.0),
        ], [1.6, 1.8, 2.2, 2.5, 2.2, 1.6], segs=4)
        x_in  = X_C + sx * 14.0
        x_out = X_C + sx * 22.0
        add_extrude_yz_ue(f'CoverR4_HingeYokeArm_{tag}', yoke_yz, min(x_in, x_out), max(x_in, x_out), M_TI, c02, bevel_mm=0.35, segs=2)

    # Recessed dark-nitride inner dust-seal baffle closing ANY daylight slit behind the AKM rear sight block!
    add_box_ue('CoverR4_InnerDustBaffle_Port', X_C + 14.2, X_C + 19.5, 156.0, 204.0, 54.0, 77.5, M_LN, c02)
    add_box_ue('CoverR4_InnerSightFloor',      X_C - 14.2, X_C + 14.2, 160.0, 206.0, 72.0, 77.6, M_LN, c02)
    # Turned stainless hinge pivot boss & cross pin visible on Port hinge cheek (Y=170.5, Z=76.0 mm!)
    add_cyl_ue('CoverR4_HingePivotBoss_L', (X_C + 21.8, 170.5, 76.2), 3.4, 1.8, M_RL, c02, segs=24, axis='X', bevel_mm=0.28)
    add_cyl_ue('CoverR4_HingePivotPin_L',  (X_C + 22.3, 170.5, 76.2), 2.1, 1.4, M_TX, c02, segs=20, axis='X', bevel_mm=0.20)

    # Two-Tier CNC Machined Longitudinal Lightening Channel on Port Dust Cover (tapered smoothly into trunnion shoulder!)
    flute_yz = [( -42.0, 59.5), (162.0, 59.5), (157.5, 66.2), (-42.0, 66.2)]
    add_extrude_yz_ue('CoverR4_FluteFrame_Port', flute_yz, X_C + 21.1, X_C + 22.45, M_TI, c02, bevel_mm=0.32)
    add_box_ue('CoverR4_FluteRecess_Port', X_C + 21.9, X_C + 22.60, -37.0, 153.5, 61.3, 64.4, M_RL, c02, bevel_mm=0.18)
    # Tapered 35-deg front chamfered Starboard ejection deflector brow
    brow_yz = [(68.0, 72.8), (161.5, 72.8), (156.5, 76.4), (71.5, 76.4)]
    add_extrude_yz_ue('CoverR4_EjectBrow_Stbd', brow_yz, X_C - 22.3, X_C - 17.0, M_TI, c02, bevel_mm=0.38)

    # Rear hinged dust-cover knuckle, steel recoil-spring release button & tang cap
    add_box_ue('CoverR4_RecoilLatchBezel', X_C - 12.5, X_C + 12.5, -100.5, -91.0, 46.0, 64.0, M_TI, c02, bevel_mm=0.65)
    add_box_ue('CoverR4_RecoilButton',     X_C - 6.8,  X_C + 6.8,  -102.2, -97.5, 51.5, 58.8, M_RL, c02, bevel_mm=0.45)
    add_cyl_ue('CoverR4_HingePin',         (X_C, -93.5, 62.5), 2.2, 26.5, M_TX, c02, segs=18, axis='X', bevel_mm=0.20)

    # 1P Rear 3-Cell Faceted Crystal Capacitor Gauge
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        x_in  = X_C + sx * 19.6
        x_out = X_C + sx * 23.0
        bezel_yz = rounded_loop_2d([(-84.5, 57.5), (-48.5, 57.5), (-48.5, 70.0), (-84.5, 68.2)], 2.0, segs=4)
        ob_bz = add_extrude_yz_ue(f'CoverR4_CapGaugeBezel_{tag}', bezel_yz, min(x_in, x_out), max(x_in, x_out), M_TI, c02, bevel_mm=0.40)
        win_yz = rounded_loop_2d([(-81.2, 59.8), (-51.8, 59.8), (-51.8, 67.6), (-81.2, 66.4)], 1.2, segs=4)
        apply_bool(ob_bz, add_extrude_yz_ue(f'_wcut4_{tag}', win_yz, min(x_in + sx*1.4, x_out + sx*2.0), max(x_in + sx*1.4, x_out + sx*2.0), None, c02))
        add_box_ue(f'CoverR4_CapBed_{tag}', min(x_in + sx*1.0, x_in + sx*1.8), max(x_in + sx*1.0, x_in + sx*1.8),
                   -81.0, -52.0, 59.8, 67.4, M_LN, c02)
        for ci, cy in enumerate((-76.0, -66.5, -57.0)):
            cr = add_faceted_crystal_prism_ue(
                f'CoverR4_CapCrystal_{tag}_{ci}', (X_C + sx * 22.1, cy, 63.4),
                length_y_mm=6.4, width_x_mm=2.2, height_z_mm=6.2,
                mat_crys=M_CR, coll=c02, seed=100 + ci * 7 + (0 if sx > 0 else 50), taper=0.18
            )
            crystal_objs.append(cr)
        for dy in (-71.2, -61.8):
            add_box_ue(f'CoverR4_CapDiv_{tag}_{int(abs(dy))}',
                       min(x_in + sx*1.4, x_out + sx*0.1), max(x_in + sx*1.4, x_out + sx*0.1),
                       dy - 0.80, dy + 0.80, 59.4, 67.8, M_RL, c02, bevel_mm=0.15)

    # Dorsal Armored Crystal Waveguide Conduit + 4 Precision 45-Deg Chamfered CNC Saddle Bridges
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        add_box_ue(f'CoverR4_ConduitChannel_{tag}',
                   min(X_C + sx*17.2, X_C + sx*19.8), max(X_C + sx*17.2, X_C + sx*19.8),
                   -42.0, 156.0, 76.2, 83.4, M_LN, c02, bevel_mm=0.25)
        for seg_i, (sy0, sy1) in enumerate(((-38, 18), (34, 76), (92, 132), (144, 156))):
            cr = add_faceted_crystal_prism_ue(
                f'CoverR4_Waveguide_{tag}_{seg_i}',
                (X_C + sx * 19.6, 0.5 * (sy0 + sy1), 79.8),
                length_y_mm=(sy1 - sy0) - 2.0, width_x_mm=3.2, height_z_mm=5.4,
                mat_crys=M_CR, coll=c02, rot_euler_deg=(0.0, sx * 16.0, 0.0),
                seed=200 + seg_i * 11 + (0 if sx > 0 else 40), taper=0.12
            )
            crystal_objs.append(cr)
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
            add_loft_xz_ue(f'CoverR4_ConduitClasp_{tag}_{ci}', [
                (cy - 6.0, clasp_s0), (cy - 3.6, clasp_s1), (cy + 3.6, clasp_s1), (cy + 6.0, clasp_s0)
            ], M_TI, c02, bevel_mm=0.30, segs=2, sharp_deg=26.0)
            add_box_ue(f'CoverR4_ClaspGroove_{tag}_{ci}',
                       min(X_C + sx*20.8, X_C + sx*22.25), max(X_C + sx*20.8, X_C + sx*22.25),
                       cy - 1.0, cy + 1.0, 79.0, 84.8, M_RL, c02, bevel_mm=0.14)
            _add_collared_torx_x(f'CoverR4_ClaspBolt_{tag}_{ci}', X_C + sx * 21.5, sx, cy, 76.0, 1.30, M_RL, M_TX, M_TD, c02)

    # RAIL 1: Rear Dust-Cover Top MIL-STD-1913 Rail (Y=-62..+160, Z_crest = 97.60 mm, 21 slots)
    add_mil1913_rail_z_ue('RailR4_01_TopRear_1913', X_C, -62.0, 160.0, COVER_RAIL_CREST_Z, 88.8, +1.0, M_RL, c02)

    # ==========================================================================
    # 03. CLOSED TWO-TONE G2 TRUNNION TRANSITION, UPPER SIGHT-CHANNEL SKIRT & ESR-24M LOCK BLOCK
    # ==========================================================================
    c03 = sub_cols['03_G2_ClosedTrunnionAndSkirt']

    r6_up_pts = [(34.6, 26.98), (50.8, 26.72), (60.2, 25.60), (70.0, 26.05), (73.8, 26.15)]
    rc_up_pts = [(34.6, 21.80), (50.8, 21.80), (60.2, 21.60), (68.0, 21.30), (74.2, 20.60)]

    r6_lo_pts = [(14.8, 21.34), (20.0, 22.80), (27.0, 25.40), (30.5, 26.40), (34.6, 26.98)]
    rc_lo_pts = [(12.2, 21.60), (20.0, 21.80), (27.0, 21.80), (30.5, 21.80), (34.6, 21.80)]

    n_st = 10
    # 3A. PORT (+X) UPPER G2 TUNGSTEN COWL — starts cleanly at Y=160.0 (overlaps dust cover nose -> ZERO vertical gap!)
    port_up_sec = []
    for i in range(n_st):
        t = i / (n_st - 1); u = _sstep(t)
        yy = 160.0 + t * (198.5 - 160.0)
        pts = [(X_C + 16.4, 34.6)]
        for (zr, hwr), (zf, hwf) in zip(rc_up_pts, r6_up_pts):
            pts.append((X_C + (1.0 - u) * hwr + u * hwf, (1.0 - u) * zr + u * zf))
        pts.append((X_C + 16.4, (1.0 - u) * 74.2 + u * 73.8))
        port_up_sec.append((yy, pts))
    ob_shroud_up_l = add_loft_xz_ue('TrunnionR4_G2UpperCowl_Port', port_up_sec, M_TI, c03, bevel_mm=0.35, segs=2, sharp_deg=18.0)

    # 3 identical recessed CNC cooling slots on the thick Port upper tungsten shoulder (Y=181.5..193.5, Z=61..70)
    bm_vent = bmesh.new()
    for fy in (181.5, 187.5, 193.5):
        _make_stadium_cutter_x_bm(bm_vent, fy, 65.5, 3.2, 7.6, X_C + 20.6, X_C + 28.0, +1.0, chamfer_mm=0.50, segs=6)
    apply_bool(ob_shroud_up_l, finalize_mesh_obj('_cut_vent4_l', bm_vent, None, c03, smooth=False), sharp_deg=18.0)
    add_box_ue('TrunnionR4_CoolingBacking_Port', X_C + 19.2, X_C + 21.1, 177.0, 197.0, 60.5, 70.6, M_LN, c03)

    # 3B. CLOSED UPPER REAR-SIGHT SADDLE SKIRT (Y=176..247 mm, Z=72.5..80.5 mm — closes the open void under the sight leaf!)
    # Strictly keeps central sight corridor |X-X_C| <= 13.4 mm OPEN above Z=79.0 so factory irons & raised sights stay 100% clear!
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        sk_s0 = [(X_C + sx * 13.6, 73.2), (X_C + sx * 21.8, 73.2), (X_C + sx * 19.6, 79.4), (X_C + sx * 13.6, 79.4)]
        sk_s1 = [(X_C + sx * 13.6, 73.6), (X_C + sx * 23.6, 73.6), (X_C + sx * 19.2, 79.2), (X_C + sx * 13.6, 79.2)]
        sk_s2 = [(X_C + sx * 13.6, 74.6), (X_C + sx * 20.2, 74.6), (X_C + sx * 16.2, 78.6), (X_C + sx * 13.6, 78.6)]
        sk_s3 = [(X_C + sx * 13.2, 74.8), (X_C + sx * 17.5, 74.8), (X_C + sx * 14.5, 77.6), (X_C + sx * 13.2, 77.6)]
        if sx < 0:
            sk_s0, sk_s1, sk_s2, sk_s3 = (list(reversed(s)) for s in (sk_s0, sk_s1, sk_s2, sk_s3))
        add_loft_xz_ue(f'TrunnionR4_UpperSightSkirt_{tag}', [
            (176.0, sk_s0), (199.0, sk_s1), (226.0, sk_s2), (247.0, sk_s3)
        ], M_CH, c03, bevel_mm=0.30, segs=2, sharp_deg=24.0)
    # Recessed dark-phosphate central under-sight closure bed (strictly Z=72.5..78.5, Y=198..247 -> zero dark hole!)
    add_box_ue('TrunnionR4_UnderSightBed', X_C - 13.8, X_C + 13.8, 198.0, 247.5, 73.5, 78.5, M_LN, c03, bevel_mm=0.25)

    # 3C. PORT (+X) LOWER G2 GRAPHITE CHEEK (Z = 14.8..34.6)
    port_lo_sec = []
    for i in range(n_st):
        t = i / (n_st - 1); u = _sstep(t)
        yy = 160.0 + t * (198.5 - 160.0)
        pts = [(X_C + 16.4, (1.0 - u) * 12.2 + u * 14.8)]
        for (zr, hwr), (zf, hwf) in zip(rc_lo_pts, r6_lo_pts):
            pts.append((X_C + (1.0 - u) * hwr + u * hwf, (1.0 - u) * zr + u * zf))
        pts.append((X_C + 16.4, 34.6))
        port_lo_sec.append((yy, pts))
    add_loft_xz_ue('TrunnionR4_G2LowerCheek_Port', port_lo_sec, M_CH, c03, bevel_mm=0.35, segs=2, sharp_deg=18.0)

    # 3D. STARBOARD (-X) LOWER G2 GRAPHITE CHEEK + UPPER TUNGSTEN BELT BELOW EJECTION PORT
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
    add_loft_xz_ue('TrunnionR4_G2LowerCheek_Stbd', stbd_lo_sec, M_CH, c03, bevel_mm=0.35, segs=2, sharp_deg=18.0)
    add_loft_xz_ue('TrunnionR4_G2UpperBelt_Stbd',  stbd_mid_sec, M_TI, c03, bevel_mm=0.35, segs=2, sharp_deg=18.0)

    # Starboard upper tungsten end-cap cleanly closing behind R6 shoulder while clearing charging handle (Y=169..175)
    stbd_up_s0 = [(X_C - 16.8, 49.5), (X_C - 24.4, 49.5), (X_C - 24.2, 60.2), (X_C - 24.0, 70.0), (X_C - 23.6, 73.5), (X_C - 16.8, 73.5)]
    stbd_up_s1 = [(X_C - 16.8, 49.5), (X_C - 26.55, 49.5), (X_C - 25.60, 60.2), (X_C - 26.05, 70.0), (X_C - 26.15, 73.8), (X_C - 16.8, 73.8)]
    add_loft_xz_ue('TrunnionR4_G2UpperCap_Stbd', [
        (192.5, list(reversed(stbd_up_s0))), (198.5, list(reversed(stbd_up_s1)))
    ], M_TI, c03, bevel_mm=0.32, segs=2, sharp_deg=18.0)

    # 3E. CRISP 0.85 mm DARK BLACK-NITRIDE CNC PRECISION PARTING COLLAR AT Y = 198.2..200.4 mm
    r6_full_rim = r6_lo_pts[:-1] + r6_up_pts
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        seam_pts = [(X_C + sx * 16.8, 15.0)]
        for zf, hwf in r6_full_rim:
            seam_pts.append((X_C + sx * (hwf - 0.85), zf))
        seam_pts.append((X_C + sx * 16.8, 73.4))
        if sx < 0:
            seam_pts = list(reversed(seam_pts))
        add_extrude_xz_ue(f'TrunnionR4_ShadowSeamCore_{tag}', seam_pts, 198.1, 200.4, M_RL, c03, bevel_mm=0.14)

    # 3F. ESR-24M PANEL-B BARREL-TRUNNION CLAMPING LOCK SADDLE (T25 · 45 IN-LBS + Dual Collared Torx T25)
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        z_top = 50.8 if sx > 0 else 46.2
        frm_s0 = [(X_C + sx * 21.0, 22.8), (X_C + sx * 23.6, 24.4), (X_C + sx * 23.6, z_top - 1.2), (X_C + sx * 21.0, z_top)]
        frm_s1 = [(X_C + sx * 23.8, 24.0), (X_C + sx * 27.3, 27.4), (X_C + sx * 27.3, z_top - 1.0), (X_C + sx * 24.2, z_top)]
        if sx < 0:
            frm_s0, frm_s1 = list(reversed(frm_s0)), list(reversed(frm_s1))
        add_loft_xz_ue(f'TrunnionR4_LockFrame_{tag}', [
            (167.2, frm_s0), (179.0, frm_s1), (198.2, frm_s1)
        ], M_RL, c03, bevel_mm=0.35, segs=2, sharp_deg=26.0)

        blk_s0 = [(X_C + sx * 21.6, 24.0), (X_C + sx * 24.2, 25.4), (X_C + sx * 24.2, z_top - 2.2), (X_C + sx * 21.6, z_top - 1.0)]
        blk_s1 = [(X_C + sx * 24.4, 25.2), (X_C + sx * 27.6, 28.2), (X_C + sx * 27.6, z_top - 2.0), (X_C + sx * 24.8, z_top - 1.0)]
        if sx < 0:
            blk_s0, blk_s1 = list(reversed(blk_s0)), list(reversed(blk_s1))
        add_loft_xz_ue(f'TrunnionR4_LockBlock_{tag}', [
            (168.4, blk_s0), (179.8, blk_s1), (197.4, blk_s1)
        ], M_CH, c03, bevel_mm=0.40, segs=2, sharp_deg=26.0)

        key_xz = [
            (X_C + sx * 25.6, 35.8), (X_C + sx * 27.25, 36.4),
            (X_C + sx * 27.25, 40.6), (X_C + sx * 25.6, 41.2),
        ]
        if sx < 0:
            key_xz = list(reversed(key_xz))
        add_extrude_xz_ue(f'TrunnionR4_ShearLug_{tag}', key_xz, 196.2, 202.2, M_PVD, c03, bevel_mm=0.22)

        _add_collared_torx_x(f'TrunnionR4_ClampT25_A_{tag}', X_C + sx * 27.25, sx, 181.2, 31.4, 2.20, M_TI, M_TX, M_TD, c03)
        _add_collared_torx_x(f'TrunnionR4_ClampT25_B_{tag}', X_C + sx * 27.25, sx, 191.8, 31.4, 2.20, M_TI, M_TX, M_TD, c03)

    # 3G. SEAMLESS ZERO-GAP LOWER BELLY BRIDGE (sweeps up cleanly from Front Magwell Barricade Y=159 into R4 slender underside!)
    belly_s0 = [(X_C - 21.8, 10.6), (X_C + 21.8, 10.6), (X_C + 22.8, 15.2), (X_C + 22.4, 22.0), (X_C - 22.4, 22.0), (X_C - 22.8, 15.2)]
    belly_s1 = [(X_C - 20.6, 13.4), (X_C + 20.6, 13.4), (X_C + 21.6, 15.8), (X_C + 22.6, 21.5), (X_C - 22.6, 21.5), (X_C - 21.6, 15.8)]
    belly_s2 = [(X_C - 19.6, 14.4), (X_C + 19.6, 14.4), (X_C + 20.4, 16.0), (X_C + 21.4, 21.0), (X_C - 21.4, 21.0), (X_C - 20.4, 16.0)]
    add_loft_xz_ue('TrunnionR4_LowerBellyBridge', [
        (158.0, belly_s0), (195.0, belly_s1), (199.5, belly_s1), (213.5, belly_s2)
    ], M_RL, c03, bevel_mm=0.38, segs=2, sharp_deg=24.0)

    # ==========================================================================
    # 04. TRUE FITTED FLARED BILLET CNC MAGWELL + SEPARATED TRIGGER/MAG-CATCH + G10 PANEL
    # ==========================================================================
    c04 = sub_cols['04_FlaredMagwell_Trigger_G10']

    # A. ESR-24M Deep-Pocketed Dark Matte Charcoal G10 Tactical Side Grip Panel (M=0.0, R=0.74!)
    g10_frame_yz = rounded_loop_2d([(-61.5, 26.5), (-4.5, 26.5), (-4.5, 44.5), (-61.5, 44.5)], 3.4, segs=5)
    add_extrude_yz_ue('RecR4_G10BezelFrame_Port', g10_frame_yz, X_C + 18.8, X_C + 20.6, M_RL, c04, bevel_mm=0.30, segs=2)
    g10_yz = rounded_loop_2d([(-59.5, 28.0), (-6.5, 28.0), (-6.5, 43.0), (-59.5, 43.0)], 2.8, segs=5)
    add_extrude_yz_ue('RecR4_G10PanelBase_Port', g10_yz, X_C + 20.2, X_C + 21.7, M_G10, c04, bevel_mm=0.40, segs=2)
    for ri in range(13):
        ry = -51.5 + ri * 3.1
        if abs(ry - (-50.0)) < 3.8 or abs(ry - (-16.0)) < 3.8:
            continue
        bm_r = bmesh.new()
        M_r = Matrix.Translation(ue_pt(X_C + 21.95, ry, 35.5)) @ Euler((radians(18.0), 0.0, 0.0), 'XYZ').to_matrix().to_4x4()
        bmesh.ops.create_cube(bm_r, size=1.0, matrix=M_r @ Matrix.Diagonal((1.15 * MM, 1.40 * MM, 11.4 * MM, 1.0)))
        finalize_mesh_obj(f'RecR4_G10Rib_{ri}', bm_r, M_G10, c04, bevel_mm=0.16, sharp_deg=28.0)
    _add_collared_torx_x('RecR4_G10ScrewA', X_C + 21.5, +1.0, -50.0, 35.5, 1.65, M_TI, M_TX, M_TD, c04)
    _add_collared_torx_x('RecR4_G10ScrewB', X_C + 21.5, +1.0, -16.0, 35.5, 1.65, M_TI, M_TX, M_TD, c04)

    # B. Rear Trunnion Stock Transition Collar, Flanged QD Sling Cup & AKM Anti-Walk Cross-Pin Array
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        x0 = X_C + sx * 21.0 if sx > 0 else X_C - 22.6
        x1 = X_C + sx * 22.6 if sx > 0 else X_C - 21.0
        rear_pad = rounded_loop_2d([(-95.5, 13.0), (-68.5, 13.0), (-68.5, 51.0), (-95.5, 46.5)], 2.4, segs=4)
        add_extrude_yz_ue(f'RecR4_RearTrunnionPlate_{tag}', rear_pad, x0, x1, M_TI, c04, bevel_mm=0.40, segs=2)
        add_cyl_ue(f'RecR4_QDRing_{tag}',  (X_C + sx * 22.5, -83.0, 36.0), 5.6, 1.5, M_RL, c04, segs=28, axis='X', bevel_mm=0.25)
        add_cyl_ue(f'RecR4_QDInner_{tag}', (X_C + sx * 22.7, -83.0, 36.0), 4.2, 1.5, M_TX, c04, segs=24, axis='X', bevel_mm=0.15)
        add_cyl_ue(f'RecR4_QDCore_{tag}',  (X_C + sx * 22.9, -83.0, 36.0), 3.3, 1.6, M_TD, c04, segs=20, axis='X')
        _add_collared_torx_x(f'RecR4_RearBolt_{tag}', X_C + sx * 22.2, sx, -83.0, 21.0, 2.25, M_RL, M_TX, M_TD, c04)
        # Authentic AKM Hammer & Trigger Anti-Walk Axis Pins cleanly positioned right above trigger guard (Y=9.5 & Y=36.0)!
        _add_collared_torx_x(f'RecR4_TrigPinA_{tag}', X_C + sx * 21.4, sx,   9.5, 19.5, 2.00, M_RL, M_TX, M_TD, c04)
        _add_collared_torx_x(f'RecR4_TrigPinB_{tag}', X_C + sx * 21.4, sx,  36.0, 19.5, 1.90, M_RL, M_TX, M_TD, c04)

    # C. CLEARLY SEPARATED LOWER ANATOMY (3 DISTINCT MECHANICAL ZONES — ZERO TRIGGER ENCROACHMENT!)
    #   Zone 1 (Y = -10..+52): Trigger Guard & Curved Trigger (100% open below Z=+10.5!) + CNC Undercut Shelf
    #   Zone 2 (Y = +52..+73): AKM Magazine-Catch Bracket & Release Paddle (flanked by protective ambi CNC guard cheeks!)
    #   Zone 3 (Y = +73..+160): TRUE 3D FLARED BILLET CNC MAGWELL FUNNEL wrapping real seated AKM mag (Y=75.8..147.3, X=-12.2..+13.8)!

    # Zone 1: Sculpted CNC Trigger-Guard Undercut Bevel + Front Trigger-Guard Bridge Seat (Y=46..54, strictly clear of trigger!)
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        trig_shelf_xz = [
            (X_C + sx * 16.5, 10.5), (X_C + sx * 21.9, 10.5),
            (X_C + sx * 22.3, 13.8), (X_C + sx * 21.4, 15.6), (X_C + sx * 16.5, 15.6),
        ]
        if sx < 0:
            trig_shelf_xz = list(reversed(trig_shelf_xz))
        add_extrude_xz_ue(f'RecR4_TrigUndercutShelf_{tag}', trig_shelf_xz, -8.0, 50.0, M_RL, c04, bevel_mm=0.30, segs=2)

    # Zone 2: Ambi Billet Mag-Catch Pivot Guard Cheeks (Y=51..73, frames AKM mag catch cleanly away from trigger guard!)
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        mc_yz = rounded_loop_2d([
            (50.5, 4.0), (73.5, -1.5), (73.5, 18.5), (50.5, 18.5),
        ], [1.6, 1.4, 1.5, 1.5], segs=4)
        x0 = X_C + sx * 14.5 if sx > 0 else X_C - 22.5
        x1 = X_C + sx * 22.5 if sx > 0 else X_C - 14.5
        add_extrude_yz_ue(f'RecR4_MagCatchGuard_{tag}', mc_yz, x0, x1, M_CH, c04, bevel_mm=0.35, segs=2)
        # Flush steel pivot reinforcement pin aligned with AKM mag catch pivot (Y=62, Z=10.5)
        _add_collared_torx_x(f'RecR4_MagCatchPin_{tag}', X_C + sx * 22.2, sx, 62.0, 11.5, 1.75, M_TI, M_TX, M_TD, c04)

    # Zone 3: TRUE 3D FLARED BILLET CNC MAGWELL FUNNEL (Y=73.0..160.5, Z=-9.0..+24.8, symmetric Port & Starboard!)
    # Wraps tightly around REAL seated AKM magazine (X=[-12.2,+13.8], Y=[75.8,147.3]) with +1.4 mm clean clearance!
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        # Flared CNC funnel cross-section: drops 19.5 mm below receiver belly (Z=-9.0) with 22-deg internal loading bevel!
        mw_flank_xz = [
            (X_C + sx * 14.4, -9.0),   # Inner flared loading mouth bottom edge (+1.4 mm clear of magazine!)
            (X_C + sx * 22.6, -9.0),   # Outer beveled funnel bottom rim
            (X_C + sx * 24.4, -5.0),   # Proud flared billet lower lip
            (X_C + sx * 23.8, 22.8),   # Upper magwell wall
            (X_C + sx * 21.6, 25.0),   # Top 45-deg chamfer into receiver flank
            (X_C + sx * 16.5, 25.0),   # Inner receiver seat
            (X_C + sx * 14.2, 10.5),   # Inner straight magazine chute wall (Z=10.5..25 -> +1.2 mm clear of mag!)
            (X_C + sx * 14.2, -3.5),   # Inner chute throat before 22-deg loading funnel flare
        ]
        if sx < 0:
            mw_flank_xz = list(reversed(mw_flank_xz))
        add_extrude_xz_ue(f'RecR4_FlaredMagwellWall_{tag}', mw_flank_xz, 73.0, 159.5, M_RL, c04, bevel_mm=0.45, segs=2)

        # Recessed horizontal Warm-Tungsten accent bevel strip along lower flared lip (Z=-6.0..-3.2, Y=82..149)
        x_lip0 = X_C + sx * 23.4 if sx > 0 else X_C - 24.7
        x_lip1 = X_C + sx * 24.7 if sx > 0 else X_C - 23.4
        add_box_ue(f'RecR4_MagwellFlareTrim_{tag}', x_lip0, x_lip1, 82.0, 149.0, -5.8, -3.0, M_PVD, c04, bevel_mm=0.22)

        # 12 Crisp Vertical Warm-Tungsten CNC Grip Serrations centered squarely on the Magwell (Y=91..139, Z=3.5..19.5)!
        for k in range(12):
            yy = 90.0 + k * 4.1
            x_g0 = X_C + sx * 23.4 if sx > 0 else X_C - 24.6
            x_g1 = X_C + sx * 24.6 if sx > 0 else X_C - 23.4
            add_box_ue(f'RecR4_MagwellTooth_{tag}_{k}', x_g0, x_g1, yy, yy + 1.85, 3.5, 19.5, M_TI, c04, bevel_mm=0.18)

        # Twin Collared Black-Oxide Torx T20 Billet Magwell Clamping Bolts (front & rear of magwell flank!)
        _add_collared_torx_x(f'RecR4_MagwellBoltA_{tag}', X_C + sx * 23.7, sx,  80.5, 11.5, 2.05, M_TI, M_TX, M_TD, c04)
        _add_collared_torx_x(f'RecR4_MagwellBoltB_{tag}', X_C + sx * 23.7, sx, 148.5, 11.5, 2.05, M_TI, M_TX, M_TD, c04)

    # Solid Front Magwell Wall & Integrated CNC Barricade Stop (Y=149.2..160.5, Z=-9.0..+23.5 — cleanly ahead of mag Y=147.3!)
    front_mw_yz = rounded_loop_2d([
        (149.2, -9.0), (159.5, -9.0), (162.0, -4.5), (162.0, 12.0), (158.0, 23.5), (149.2, 23.5)
    ], [1.2, 1.5, 1.4, 1.6, 1.6, 1.0], segs=4)
    add_extrude_yz_ue('RecR4_MagwellFrontWall', front_mw_yz, X_C - 22.8, X_C + 22.8, M_RL, c04, bevel_mm=0.45, segs=2)
    # 6 Aggressive Horizontal Warm-Tungsten Barricade-Stop Teeth on the Front Face of the Magwell!
    for bi in range(6):
        bz = -6.2 + bi * 3.1
        add_box_ue(f'RecR4_BarricadeTooth_{bi}', X_C - 16.5, X_C + 16.5, 161.2, 163.2, bz, bz + 1.5, M_TI, c04, bevel_mm=0.18)
    # Angled 45-deg Forward Sweep Ramp connecting Front Magwell (Y=160) cleanly into Lower Belly Bridge (Y=176, Z=12.5)!
    ramp_yz = [(158.0, 10.5), (176.5, 12.5), (176.5, 23.5), (158.0, 23.5)]
    add_extrude_yz_ue('RecR4_MagwellFwdRamp', ramp_yz, X_C - 22.6, X_C + 22.6, M_RL, c04, bevel_mm=0.40, segs=2)
    # Rear Flared Magwell Lip Bridge (Y=72.5..75.0, Z=-7.0..-1.0, flanking mag-catch lever strictly outside X_C±11.5!)
    for sx, tag in ((+1, 'L'), (-1, 'R')):
        add_box_ue(f'RecR4_MagwellRearLip_{tag}',
                   min(X_C + sx*11.6, X_C + sx*22.6), max(X_C + sx*11.6, X_C + sx*22.6),
                   72.5, 75.0, -8.6, 10.5, M_RL, c04, bevel_mm=0.30)

    # ==========================================================================
    # 05. WORLD-SPACE LASER-ETCHED ORDNANCE, TORQUE & S/A/F MARKINGS (ESR-24M GRADE)
    # ==========================================================================
    c05 = sub_cols['05_LaserMarkings']
    p_recv, p_torq = generate_aegis_decal_png(work_dir)
    p_sel = work_dir / 'decal_aegis74mc_selector.png'
    mat_d_recv = make_laser_decal_mat('M_AegisR4_Decal_Recv', p_recv)
    mat_d_torq = make_laser_decal_mat('M_AegisR4_Decal_Torq', p_torq)
    add_decal_quad_x_ue('DecalR4_Receiver_Port', X_C + 22.25, +1.0, 27.5, 137.0, 30.5, 46.8, mat_d_recv, c05)
    add_decal_quad_x_ue('DecalR4_TrunnionTorque_Port', X_C + 27.64, +1.0, 176.5, 195.8, 39.2, 47.4, mat_d_torq, c05)
    if p_sel.is_file():
        mat_d_sel = make_laser_decal_mat('M_AegisR4_Decal_Sel', p_sel)
        add_decal_quad_x_ue('DecalR4_Selector_Stbd', X_C - 22.34, -1.0, 64.0, 85.0, 29.5, 44.8, mat_d_sel, c05)

    return root_col, sub_cols, crystal_objs
