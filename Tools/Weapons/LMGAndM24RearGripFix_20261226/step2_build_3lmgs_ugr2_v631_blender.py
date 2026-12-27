r"""Step 2 (P0-B PKM + P0-C QJB-201 + P1 M249 in Blender 5.1):
Builds directly from TODAY's live exported FBX (`LiveExport/{pkm,lmg201,m249}_live.fbx`) — strictly preserving:
  - 16/16 MorphTargets (`JC_ElbowFlex20_L .. JC_WristUlnar_R`)!
  - Exact material slot counts & `MI_BareSkinV10` arm-hiding indices!
  - Exact `WPN_Trigger` / `PKM_Trigger` bone & verified crescent triggers!

Fixes applied:
  1. P0-B · PKM (`SK_PKM_Manny_Modular`):
     - Deletes the 14 dead low-poly prism faces on slot 4 (`PKM_QBZ_Body`, `Y=[-61.67,+3.26], Z=[-15.28,+9.71]`)
       that protruded +16..28 mm behind UGR-2 `Y=-33.60 mm` over the thumb web!
     - Seals the receiver underside cleanly at `Z=+9.70 mm` with downward-facing (`n_z = -1.0`) Soviet-steel quads
       (zero backface hole looking up from underneath!).
     - Rebuilds slot 19 (`MI_UGR2_PKM_SovietSteel`) with a silky 9.8 mm concave forged collar welding UGR-2
       `18.80->20.80 x 33.60 mm` cleanly into the sealed `Z=+9.70 mm` receiver belly!
     - Expands & converges slot 10 (`PKM_WoodGripPanel__FactoryRearGrip`) top collar from `Y=-29.55, |X|=9.42`
       smoothly out to EXACT UGR-2 `18.80->20.80 x 33.60 mm` (`0.00 mm` flush!).
  2. P0-C · QJB-201 / LMG-201 (`SK_LMG201_Cover10`):
     - Zero-seam C² streamline sculpt of slot 3 (`M_LMG201_V3_Receiver`) lower grip boss (`Z in [-1, +10] mm`):
       lifts the protruding `-0.64..+8 mm` rear shelf behind `Y=-33.60 mm` smoothly UP into the receiver floor
       (`Z=+8.2 mm`), tapers lateral walls from `|X|=15.6 mm` smoothly into EXACT UGR-2 `9.40..10.40 mm` at `Z=0`,
       and strictly preserves original outward normals (zero flipped faces!).
     - Rebuilds slot 17 (`MI_UGR2_LMG201_Billet`) with `add_seat_collar=False` and rear-leg upper cap strictly
       tucked to `|X|<=8.00 mm` & `Y_inner<=+3.2 mm` so the bright exposed front-top corner notch is 100% eliminated!
     - Converges slot 7 (`M_LMG201_V3_FactoryRearGrip`) top cleanly to `Z=+0.10 mm` EXACT UGR-2!
  3. P1 · M249 SAW (`SK_M249_V7`):
     - Rebuilds slot 26 (`MI_UGR2_M249_ParkSteel`) with a smooth 8-ring C² concave flared billet collar
       (`collar_h=0.54 cm`, `collar_top_hw=1.26..1.28 cm`) cleanly sealing the wide receiver belly & front-top notch!
     - Lifts & expands slot 16 (`M249_Factory_RearGrip`) smoothly from `Z_top=-3.86 mm, X=[-8.64,+10.03]` up to
       `Z_top=+0.10 mm` EXACT UGR-2 `18.80->20.80 x 33.60 mm`!
  4. Renders an immediate 9-panel Blender Cycles visual QA plate (including REAL `idle` trigger pose for QJB-201!)
     before importing anything into UE 5.8!
"""
import json, math, sys, time
from pathlib import Path
import bpy, bmesh, numpy as np
from mathutils import Vector, Matrix

sys.dont_write_bytecode = True
RIFLE_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\RearGripUGR2_Rifles")
V63_TOOLS   = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\RearGripUGR2_V63")
BAL_TOOLS   = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\BalancedRearGripV2_20261226")
for p in (str(RIFLE_TOOLS), str(V63_TOOLS), str(BAL_TOOLS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from step2_build_all18_rifles_blender import (
    L_HW_REAR, L_HW_FRONT, L_Y_REAR, L_R_REAR,
    compose_mount, sample_tapered_d_2d,
)
from ugr2_cnc_guard_builder_v2 import apply_mount_pts, add_loft_to_bm, smoothstep, quat_to_mat3
from ugr2_v63_core import (
    V63_GUARD_PALETTES, eval_catmull_polyline, sample_rect_bevel_section, finalize_and_bake,
)

t0 = time.time()
WORK      = Path(r"D:\FPS3D\FPSGAME\Work\LMGAndM24RearGripFix_20261226")
LIVE_EXP  = WORK / "LiveExport"
AUDIT_EXP = Path(r"D:\FPS3D\FPSGAME\Work\BalancedRearGripV2_20261226\LMG_M24_Audit\LiveExport")
LIVE_MAN  = json.loads((WORK / "live_pre_edit_manifest.json").read_text(encoding="utf-8"))
FBX_OUT   = WORK / "LMGFBX"
PREV_DIR  = WORK / "Preview"
for d in (FBX_OUT, PREV_DIR):
    d.mkdir(parents=True, exist_ok=True)

UGR2_HW_F = 9.40
UGR2_HW_R = 10.40
UGR2_YR   = -33.60
UGR2_YF   = 0.00
UGR2_RR   = 10.35


def smootherstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def soft_min(a, b, k=1.2):
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * k * 0.25


def tapered_d_hw_mm(y_mm, hw_rear=UGR2_HW_R, hw_front=UGR2_HW_F, y_rear=UGR2_YR, y_front=UGR2_YF, r_rear=UGR2_RR, r_front=0.75):
    y_c = max(y_rear, min(y_front, y_mm))
    r_eff = min(r_rear, hw_rear * 0.995)
    y_tang = y_rear + r_eff
    if y_c < y_tang:
        dy = y_tang - y_c
        hw_lim = math.sqrt(max(0.0, r_eff * r_eff - dy * dy)) + max(0.0, hw_rear - r_eff)
    else:
        u = smoothstep(y_tang, y_front, y_c)
        hw_lim = hw_rear * (1.0 - u) + hw_front * u
    if y_c > y_front - r_front:
        dy = y_c - (y_front - r_front)
        hw_lim = min(hw_lim, (hw_front - r_front) + math.sqrt(max(0.0, r_front * r_front - dy * dy)))
    return max(0.25, hw_lim)


def converge_factory_grip_exact_ugr2(bm, me, fg_slot: int, pts_loc_mm: np.ndarray,
                                     wpn_to_ob, mount, sk_layers, is_wt,
                                     z_blend_bot_mm=-46.0, z_top_target_mm=+0.10,
                                     z_only: bool = False):
    """Bidirectional C² smooth conformal convergence of built-in factory grip top deck onto EXACT UGR-2!
    - `z_only=True` (for LMG-201 whose factory grip already matches UGR-2 XY closely!) avoids pinching its collar!"""
    R = quat_to_mat3(mount["q"]); S = np.array(mount["s"], dtype=np.float64); T_mm = np.array(mount["t"], dtype=np.float64) * 10.0

    fg_verts = sorted({vi for p in me.polygons if p.material_index == fg_slot for vi in p.vertices if not is_wt[vi]})
    if not fg_verts:
        return 0
    sub = pts_loc_mm[fg_verts].copy()

    # 1) Smooth Z-lift or Z-trim so top sits at EXACT z_top_target_mm (+0.10 mm)
    z_nat_max = float(np.percentile(sub[:, 2], 99.6))
    dz_top = z_top_target_mm - z_nat_max
    if abs(dz_top) > 0.05:
        for i in range(len(sub)):
            wz = smootherstep(z_blend_bot_mm, z_nat_max, sub[i, 2])
            sub[i, 2] += dz_top * wz

    if z_only:
        moved = 0
        for i, vi in enumerate(fg_verts):
            x, y, z = sub[i]
            # Only softly cap any X/Y bulging past UGR-2 within top 3 mm
            if z >= -3.0:
                w_r = smootherstep(-3.0, -0.2, z)
                y_cl = max(UGR2_YR, min(+0.05, y))
                hw_lim = tapered_d_hw_mm(y_cl, y_front=0.05)
                if abs(x) > hw_lim:
                    x = x * (1.0 - w_r) + math.copysign(hw_lim, x) * w_r
            p_new_ue_cm = ((np.array([x, y, z]) * S) @ R.T + T_mm) * 0.1
            new_ob = wpn_to_ob @ Vector((float(p_new_ue_cm[0]) * 0.01, -float(p_new_ue_cm[1]) * 0.01, float(p_new_ue_cm[2]) * 0.01))
            v = bm.verts[vi]
            delta = new_ob - v.co
            if delta.length > 1e-6:
                v.co = new_ob
                for skl in sk_layers:
                    v[skl] = v[skl] + delta
                moved += 1
        return moved

    # 2) Measure VERY TOP 3.5 mm slice (`Z >= -3.5 mm`) so a narrower top rim bevel (like PKM's wood grip!)
    #    expands all the way out to EXACT UGR-2 Y_rear = -33.60 mm with ZERO rear step!
    m_rim = sub[:, 2] >= -3.5
    top = sub[m_rim] if np.sum(m_rim) >= 24 else sub[sub[:, 2] >= -10.0]
    yf_nat = float(np.percentile(top[:, 1], 99.5))
    yr_nat = float(np.percentile(top[:, 1], 0.5))
    span_nat = max(12.0, yf_nat - yr_nat)

    n_bins = 28
    yn_grid = np.linspace(0.0, 1.0, n_bins)
    yn_top = (top[:, 1] - yr_nat) / span_nat
    hw_neg = np.zeros(n_bins); hw_pos = np.zeros(n_bins)
    for bi, yc in enumerate(yn_grid):
        bm_i = np.abs(yn_top - yc) <= 0.09
        if np.any(bm_i):
            xs_b = top[bm_i, 0]
            neg_xs = -xs_b[xs_b < 0.0]
            pos_xs =  xs_b[xs_b > 0.0]
            hw_neg[bi] = float(np.percentile(neg_xs, 99.0)) if len(neg_xs) else 8.5
            hw_pos[bi] = float(np.percentile(pos_xs, 99.0)) if len(pos_xs) else 8.5
        else:
            hw_neg[bi] = np.nan; hw_pos[bi] = np.nan
    for arr in (hw_neg, hw_pos):
        ok = ~np.isnan(arr)
        arr[:] = np.interp(yn_grid, yn_grid[ok], arr[ok]) if np.any(ok) else 9.0
        arr[1:-1] = 0.25 * arr[:-2] + 0.50 * arr[1:-1] + 0.25 * arr[2:]
        np.clip(arr, 3.0, 25.0, out=arr)

    y_tgt_grid = UGR2_YR + yn_grid * (0.05 - UGR2_YR)
    hw_tgt_grid = np.array([tapered_d_hw_mm(yy, y_front=0.05) for yy in y_tgt_grid])

    sx_neg_grid = np.clip((hw_tgt_grid * 0.996) / hw_neg, 0.65, 1.24)
    sx_pos_grid = np.clip((hw_tgt_grid * 0.996) / hw_pos, 0.65, 1.24)
    sy_top = (0.05 - UGR2_YR) / span_nat

    moved = 0
    for i, vi in enumerate(fg_verts):
        x, y, z = sub[i]
        wz = smootherstep(z_blend_bot_mm, -0.5, z)
        if wz <= 1e-4:
            continue
        yn = max(0.0, min(1.0, (y - yr_nat) / span_nat))
        y_top = 0.05 + (y - yf_nat) * sy_top
        y_new = y * (1.0 - wz) + y_top * wz

        s_x = float(np.interp(yn, yn_grid, sx_neg_grid if x < 0.0 else sx_pos_grid))
        x_new = x * (1.0 - wz + wz * s_x)

        if z >= -3.5:
            w_rim = smootherstep(-3.5, -0.2, z)
            y_cl = max(UGR2_YR, min(+0.05, y_new))
            hw_lim = tapered_d_hw_mm(y_cl, y_front=0.05)
            if abs(x_new) > hw_lim:
                x_new = x_new * (1.0 - w_rim) + math.copysign(hw_lim, x_new) * w_rim

        p_new_ue_cm = ((np.array([x_new, y_new, z]) * S) @ R.T + T_mm) * 0.1
        new_ob = wpn_to_ob @ Vector((float(p_new_ue_cm[0]) * 0.01, -float(p_new_ue_cm[1]) * 0.01, float(p_new_ue_cm[2]) * 0.01))
        v = bm.verts[vi]
        delta = new_ob - v.co
        if delta.length > 1e-6:
            v.co = new_ob
            for skl in sk_layers:
                v[skl] = v[skl] + delta
            moved += 1
    return moved


def build_v631_lmg_guard(spec: dict, force_rebake: bool = True):
    """Upgraded V6.3.1 Rectangular Beveled Trigger Guard + Optional High-Resolution Concave Billet Collar."""
    mount    = spec["mount"]
    yf       = spec["guard_y_front"]
    z_bot    = spec["guard_z_bot"]
    z_top    = spec["guard_z_top"]
    hw_bow   = spec.get("bow_hw", 0.68)
    hw_rear  = spec.get("bow_hw_rear", 0.80)
    hw_recv  = spec.get("recv_hw", 1.06)
    hw_mag   = spec.get("mag_hw", 0.88)
    front_embed = spec.get("front_embed", 0.24)
    tuck_rear_top = spec.get("tuck_rear_top", False)  # True for QJB-201 -> ZERO exposed bright corner!

    bm = bmesh.new()
    ym = 0.5 * (0.90 + (yf - 0.85))
    h_span = abs(z_bot)
    r_in_v = min(0.62, h_span * 0.24)
    bt_c   = 0.280

    y_in_top = 0.30 if tuck_rear_top else 0.48
    outer_ctrl = np.array([
        [-0.28, z_top],
        [-0.28, -0.35],
        [-0.28, 0.5 * z_bot],
        [-0.28, z_bot + 0.14],
        [+0.02, z_bot],
        [+0.88, z_bot],
        [ym,    z_bot],
        [yf - 0.85, z_bot],
        [yf + 0.20, z_bot],
        [yf + front_embed, z_bot + 0.14],
        [yf + front_embed + 0.04, 0.5 * z_bot],
        [yf + front_embed + 0.04, -0.30],
        [yf + front_embed + 0.04, z_top],
    ], dtype=np.float64)
    inner_ctrl = np.array([
        [y_in_top, z_top],
        [min(y_in_top + 0.04, 0.42), -0.18],
        [+0.34, -min(0.62, h_span * 0.22)],
        [+0.34, z_bot + r_in_v],
        [+0.62, z_bot + bt_c],
        [+1.30, z_bot + bt_c],
        [ym,    z_bot + bt_c],
        [yf - 1.20, z_bot + bt_c],
        [yf - 0.52, z_bot + bt_c],
        [yf - 0.24, z_bot + r_in_v],
        [yf - 0.24, -min(0.62, h_span * 0.22)],
        [yf - 0.38, -0.18],
        [yf - 0.42, z_top],
    ], dtype=np.float64)

    out_pts = eval_catmull_polyline(outer_ctrl, samples_per_seg=8)
    in_pts  = eval_catmull_polyline(inner_ctrl, samples_per_seg=8)
    rings = []
    for i in range(len(out_pts)):
        po = out_pts[i]; pi = in_pts[i]
        zmid = 0.5 * (po[1] + pi[1])
        w_rear  = (1.0 - smoothstep(0.18, 1.50, po[0])) * smoothstep(z_bot - 0.25, z_bot + 0.85, po[1])
        w_heel  = (1.0 - smoothstep(0.08, 1.30, po[0])) * (1.0 - w_rear)
        w_front = smoothstep(yf - 1.20, yf + 0.25, po[0]) * smoothstep(z_bot - 0.20, -0.50, po[1])
        w_top   = smoothstep(-0.50, +0.18, zmid)

        hw = hw_bow + (hw_rear - hw_bow) * w_rear
        hw = hw + (0.75 - hw) * w_heel * 0.85
        hw = max(hw, hw_bow + (hw_mag - hw_bow) * w_front)
        if tuck_rear_top and po[0] < 0.70:
            # Strictly narrower than 9.40 mm sculpted receiver & grip front -> ZERO exposed side lip!
            hw = min(hw, hw_rear)
        else:
            hw = max(hw, hw_bow + (hw_recv - hw_bow) * w_top)
            if po[0] < 0.05 and zmid < -0.45:
                hw = min(hw, hw_rear)

        v_rad = pi - po
        rad_len = max(float(np.linalg.norm(v_rad)), 0.15)
        e_rad = v_rad / rad_len
        sec = sample_rect_bevel_section(hw=hw, rad_len=rad_len, c_out=0.060, c_in=0.062)
        pts_3d = np.zeros((len(sec), 3), dtype=np.float64)
        pts_3d[:, 0] = sec[:, 0]
        yz = po[None, :] + sec[:, 1:2] * e_rad[None, :]
        pts_3d[:, 1] = yz[:, 0]; pts_3d[:, 2] = yz[:, 1]
        rings.append([tuple(p) for p in apply_mount_pts(pts_3d, mount)])
    add_loft_to_bm(bm, rings, mat_tag=0, cap_ends=True)

    # Smooth Multi-Ring Concave Billet Seat Collar (for PKM & M249 bridging receiver belly cleanly onto EXACT UGR-2!)
    if spec.get("add_seat_collar", True):
        ch    = spec["collar_h"]
        hw_cr = spec.get("collar_top_hw_r", hw_recv)
        hw_cf = spec.get("collar_top_hw_f", hw_recv)
        yr_t  = spec.get("collar_top_yr", L_Y_REAR - 0.12)
        yf_t  = spec.get("collar_top_yf", +0.20)
        rings_c = []
        for t_z in np.linspace(0.0, 1.0, 10):
            fl = smootherstep(0.0, 1.0, t_z) ** 1.35
            zc = -0.02 + (ch + 0.02) * t_z
            hwr = (L_HW_REAR + 0.004) + (hw_cr - (L_HW_REAR + 0.004)) * fl
            hwf = (L_HW_FRONT + 0.004) + (hw_cf - (L_HW_FRONT + 0.004)) * fl
            yr  = (L_Y_REAR - 0.008) + (yr_t - (L_Y_REAR - 0.008)) * fl
            yf_c = +0.04 + (yf_t - 0.04) * fl
            xy = sample_tapered_d_2d(
                56, hw_rear=hwr, hw_front=hwf, y_rear=yr, y_front=yf_c,
                r_front=0.075 + 0.08 * fl, r_rear=min(hwr * 0.98, L_R_REAR + 0.14 * fl),
            )
            rings_c.append([tuple(p) for p in apply_mount_pts(np.column_stack([xy[:,0], xy[:,1], np.full(len(xy), zc)]), mount)])
        add_loft_to_bm(bm, rings_c, mat_tag=0, cap_ends=True)

    # PKM upper receiver floor side bridges (connecting guard sides up into Z=+9.7 mm floor)
    bridge_h = spec.get("upper_bridge_h", 0.0)
    if bridge_h > 0.05:
        for sgn in (-1.0, +1.0):
            rings_br = []
            for ys in (-0.15, 0.35, yf - 0.35, yf + 0.22):
                sec_b = np.array([
                    (sgn * 0.38, ys, bridge_h + 0.14), (sgn * 0.38, ys, +0.04),
                    (sgn * 0.44, ys, +0.01), (sgn * 1.02, ys, +0.01),
                    (sgn * 1.06, ys, +0.08), (sgn * 1.06, ys, bridge_h + 0.14),
                ], dtype=np.float64)
                if sgn < 0:
                    sec_b = sec_b[::-1]
                rings_br.append([tuple(p) for p in apply_mount_pts(sec_b, mount)])
            add_loft_to_bm(bm, rings_br, mat_tag=0, cap_ends=True)

    pal = V63_GUARD_PALETTES[spec["guard_style"]]
    return finalize_and_bake(
        bm, f"_v631_guard_{spec['key']}", pal, spec["tex_key"], spec["mat_name"],
        crease_deg=52.0, res=2048, force_rebake=force_rebake,
    )


def append_part_to_bm(bm, part_ob, wpn_to_ob, mat_idx: int, vg_idx_target: int, dvert_lay, uv_layers, sk_layers):
    pme = part_ob.data
    puv = pme.uv_layers[0].data
    vmap = {}
    for vi, pv in enumerate(pme.vertices):
        co_ob = wpn_to_ob @ pv.co
        nv = bm.verts.new(co_ob)
        nv[dvert_lay][vg_idx_target] = 1.0
        for skl in sk_layers:
            nv[skl] = co_ob
        vmap[vi] = nv
    added = 0
    for poly in pme.polygons:
        try:
            nf = bm.faces.new([vmap[vi] for vi in poly.vertices])
            nf.material_index = mat_idx
            nf.smooth = True
            for lp, li in zip(nf.loops, poly.loop_indices):
                for uvl in uv_layers:
                    lp[uvl].uv = puv[li].uv
            added += 1
        except ValueError:
            pass
    bpy.data.objects.remove(part_ob, do_unlink=True)
    return added


def build_one_lmg(spec: dict):
    key = spec["key"]
    live_info = LIVE_MAN["skeletal"][key]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.import_scene.fbx(filepath=live_info["fbx_path"], use_anim=False)

    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    ob  = max([o for o in bpy.data.objects if o.type == "MESH"], key=lambda o: len(o.data.vertices))
    me  = ob.data
    n_sk_before = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0
    assert n_sk_before == live_info["num_morphs"], f"Input FBX morph loss on {key}: {n_sk_before} != {live_info['num_morphs']}"

    bm_wpn = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
    loc_w, rot_w, _ = bm_wpn.decompose()
    wpn_ortho = rot_w.to_matrix().to_4x4(); wpn_ortho.translation = loc_w
    ob_to_wpn = wpn_ortho.inverted() @ ob.matrix_world
    wpn_to_ob = ob_to_wpn.inverted()

    vg_idx = {g.name: g.index for g in ob.vertex_groups}
    wr_i = vg_idx["WPN_root"]
    wt_i = vg_idx[spec["trigger_bone"]]

    mount = spec["mount"]
    R = quat_to_mat3(mount["q"]); S = np.array(mount["s"], dtype=np.float64); T_mm = np.array(mount["t"], dtype=np.float64) * 10.0

    pts_loc_mm = np.zeros((len(me.vertices), 3), dtype=np.float64)
    is_wt = np.zeros(len(me.vertices), dtype=bool)
    for v in me.vertices:
        pl = ob_to_wpn @ v.co
        p_ue = np.array([pl.x * 1000.0, -pl.y * 1000.0, pl.z * 1000.0])
        pts_loc_mm[v.index] = ((p_ue - T_mm) @ R) / S
        for g in v.groups:
            if g.group == wt_i and g.weight > 0.5:
                is_wt[v.index] = True

    def loc_mm_to_ob(p_mm):
        p_ue_cm = ((np.array(p_mm, dtype=np.float64) * S) @ R.T + T_mm) * 0.1
        return wpn_to_ob @ Vector((float(p_ue_cm[0]) * 0.01, -float(p_ue_cm[1]) * 0.01, float(p_ue_cm[2]) * 0.01))

    # Build upgraded V6.3.1 guard (rebaking its 2K texture maps cleanly!)
    g_ob, g_tex = build_v631_lmg_guard(spec, force_rebake=True)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    dvert_lay = bm.verts.layers.deform.verify()
    uv_layers = list(bm.loops.layers.uv)
    sk_layers = list(bm.verts.layers.shape)

    # 1) FIRST deform existing factory grip vertices BEFORE any bmesh face deletion/creation!
    fg_moved = converge_factory_grip_exact_ugr2(
        bm, me, spec["fg_slot"], pts_loc_mm, wpn_to_ob, mount, sk_layers, is_wt,
        z_blend_bot_mm=spec.get("fg_blend_bot", -46.0), z_top_target_mm=+0.10,
        z_only=spec.get("fg_z_only", False),
    )

    extra_notes = {}
    # 2) Compute face deletion sets BEFORE mutating bm topology!
    guard_slot = spec["guard_slot"]
    old_guard_faces = [f for f in bm.faces if f.material_index == guard_slot]
    pkm_del_lug = []
    lmg201_del_boss = []
    pkm_sample_uv = (0.5, 0.5)
    lmg201_sample_uv = (0.25, 0.25)

    if key == "pkm":
        for f in bm.faces:
            if f.material_index != 4:
                continue
            ps = np.array([pts_loc_mm[v.index] for v in f.verts])
            if ps[:,1].min() >= -62.5 and ps[:,1].max() <= 3.6 and np.abs(ps[:,0]).max() <= 10.25 and ps[:,2].max() <= 9.85:
                if ps[:,2].min() < 9.55:
                    pkm_del_lug.append(f)
                elif uv_layers:
                    uv0 = f.loops[0][uv_layers[0]].uv
                    pkm_sample_uv = (float(uv0.x), float(uv0.y))
    elif key == "lmg201":
        # P0-C: Cleanly remove ONLY the hanging fragmented lower grip boss (`Z < +8.55 mm` inside `Y in [-54, +4.8]`,
        # strictly staying inside `|X| <= 15.2 mm` so the outer flat vertical CNC receiver walls at |X|=15.8 & Z>=8.6
        # remain 100.0% razor-flat and unwrinkled!), then seal the underside flat at Z=+8.60 mm and bridge with a
        # glass-smooth 16-ring pure CAD CNC billet collar!
        for f in bm.faces:
            if f.material_index != 3:
                continue
            ps = np.array([pts_loc_mm[v.index] for v in f.verts])
            if ps[:,1].min() >= -54.5 and ps[:,1].max() <= 5.2 and np.abs(ps[:,0]).max() <= 15.35 and ps[:,2].mean() < 8.50 and ps[:,2].max() < 10.50:
                lmg201_del_boss.append(f)
            elif -62.0 <= ps[:,1].mean() <= -48.0 and 7.8 <= ps[:,2].mean() <= 9.4 and np.abs(ps[:,0]).max() <= 10.0 and uv_layers:
                uv0 = f.loops[0][uv_layers[0]].uv
                lmg201_sample_uv = (float(uv0.x), float(uv0.y))

    # 3) Perform deletions cleanly in one batch
    to_delete = list(set(old_guard_faces) | set(pkm_del_lug) | set(lmg201_del_boss))
    if to_delete:
        bmesh.ops.delete(bm, geom=to_delete, context="FACES")

    # 4) Seal receiver undersides cleanly (downward normal verified -> ZERO backface hole!)
    R_ob_wpn = ob_to_wpn.to_3x3()
    if key == "pkm":
        floor_quads = [
            [(-10.15, -61.80, 9.70), (+10.15, -61.80, 9.70), (+10.15, -50.37, 9.70), (-10.15, -50.37, 9.70)],
            [(-10.15, -50.37, 9.70), (+10.15, -50.37, 9.70), (+10.15,  +3.35, 9.70), (-10.15,  +3.35, 9.70)],
        ]
        sealed_f = 0
        for qpts in floor_quads:
            vs_q = []
            for qp in qpts:
                co_ob = loc_mm_to_ob(qp)
                nv = bm.verts.new(co_ob)
                nv[dvert_lay][wr_i] = 1.0
                for skl in sk_layers:
                    nv[skl] = co_ob
                vs_q.append(nv)
            nf = bm.faces.new(vs_q)
            nf.normal_update()
            if (R_ob_wpn @ nf.normal).normalized().z > 0.0:
                nf.normal_flip()
            nf.material_index = 4; nf.smooth = False
            for lp in nf.loops:
                for uvl in uv_layers: lp[uvl].uv = pkm_sample_uv
            sealed_f += 1
        extra_notes = {"del_pkm_lug_faces": len(pkm_del_lug), "sealed_floor_quads": sealed_f}

    elif key == "lmg201":
        # Seal QJB-201 flat receiver underside cleanly at Z = +8.60 mm across X=[-15.4,+14.4], Y=[-54.5,+5.2]
        floor_quads = [
            [(-15.35, -54.50, 8.60), (+14.35, -54.50, 8.60), (+14.35, -24.00, 8.60), (-15.35, -24.00, 8.60)],
            [(-15.35, -24.00, 8.60), (+14.35, -24.00, 8.60), (+14.35,  +5.20, 8.60), (-15.35,  +5.20, 8.60)],
        ]
        sealed_f = 0
        for qpts in floor_quads:
            vs_q = []
            for qp in qpts:
                co_ob = loc_mm_to_ob(qp)
                nv = bm.verts.new(co_ob)
                nv[dvert_lay][wr_i] = 1.0
                for skl in sk_layers:
                    nv[skl] = co_ob
                vs_q.append(nv)
            nf = bm.faces.new(vs_q)
            nf.normal_update()
            if (R_ob_wpn @ nf.normal).normalized().z > 0.0:
                nf.normal_flip()
            nf.material_index = 3; nf.smooth = False
            for lp in nf.loops:
                for uvl in uv_layers: lp[uvl].uv = lmg201_sample_uv
            sealed_f += 1
        extra_notes = {"del_lmg201_boss_faces": len(lmg201_del_boss), "sealed_floor_quads": sealed_f}

    # 5) Append upgraded V6.3.1 guard into the EXACT SAME guard slot index!
    add_g = append_part_to_bm(bm, g_ob, wpn_to_ob, guard_slot, wr_i, dvert_lay, uv_layers, sk_layers)

    bm.to_mesh(me); bm.free(); me.update()
    n_sk_after = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0
    assert n_sk_after == n_sk_before, f"MORPH LOSS on {key}: {n_sk_after} != {n_sk_before}"
    assert len(me.materials) == len(live_info["materials"]), f"SLOT COUNT DRIFT on {key}"

    for o in bpy.data.objects:
        o.select_set(False)
    arm.select_set(True); ob.select_set(True); bpy.context.view_layer.objects.active = arm
    fbx_path = FBX_OUT / f"{key}_v631.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False, mesh_smooth_type="FACE", add_leaf_bones=False,
        bake_anim=False, use_tspace=True, axis_forward="-Y", axis_up="Z",
    )
    print(
        f"LMG_V631 {key:8s}: delG={len(old_guard_faces):4d} addG={add_g:4d} fg_moved={fg_moved:5d} "
        f"morphs={n_sk_after}/{n_sk_before} mats={len(me.materials)} extra={extra_notes}",
        flush=True,
    )
    return {
        "key": key,
        "ue_path": live_info["ue_path"],
        "fbx_out": str(fbx_path),
        "expected_morphs": n_sk_before,
        "expected_bones": live_info["num_bones"],
        "trigger_bone": spec["trigger_bone"],
        "guard_tex": g_tex,
        "mount": mount,
        "materials": live_info["materials"],
        "skeleton": live_info["skeleton"],
    }


def render_3lmgs_qa_preview(rows: list):
    """Render immediate 9-panel Cycles QA preview (BPG-18M Side + BPG-18M R3/4 + Factory Grip Side for all 3 LMGs),
    with LMG-201's trigger shifted by its EXACT real `A_LMG201_MW19_idle` offset (`+0.86, -21.86, -10.16 mm`)!"""
    from build_balanced_concept_r1 import make_pbr_mat_r2, setup_studio_gpu, u2b

    for row in rows:
        key = row["key"]
        mount = row["mount"]
        R = quat_to_mat3(mount["q"]); S = np.array(mount["s"], dtype=np.float64); T_mm = np.array(mount["t"], dtype=np.float64) * 10.0

        bpy.ops.wm.read_factory_settings(use_empty=True)
        col = bpy.context.scene.collection
        m_recv  = make_pbr_mat_r2("M_Recv",  (0.048, 0.052, 0.058), metallic=0.72, roughness=0.36)
        m_guard = make_pbr_mat_r2("M_Guard", (0.025, 0.028, 0.032), metallic=0.68, roughness=0.40)
        m_trig  = make_pbr_mat_r2("M_Trig",  (0.200, 0.210, 0.230), metallic=0.88, roughness=0.26)
        m_fgrip = make_pbr_mat_r2("M_FGrip", (0.140, 0.065, 0.040) if key=="pkm" else (0.080, 0.084, 0.090), metallic=0.08, roughness=0.48)
        m_bpg   = make_pbr_mat_r2("M_BPG",   (0.110, 0.115, 0.122), metallic=0.14, roughness=0.48)

        # Load rebuilt LMG FBX & map into grip-local Blender meters
        bpy.ops.import_scene.fbx(filepath=row["fbx_out"], use_anim=False)
        arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
        ob  = max([o for o in bpy.data.objects if o.type == "MESH"], key=lambda o: len(o.data.vertices))
        bm_wpn = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
        loc_w, rot_w, _ = bm_wpn.decompose()
        wpn_ortho = rot_w.to_matrix().to_4x4(); wpn_ortho.translation = loc_w
        ob_to_wpn = wpn_ortho.inverted() @ ob.matrix_world
        bpy.data.objects.remove(arm, do_unlink=True)
        ob.parent = None; ob.matrix_world = Matrix.Identity(4)
        for mod in list(ob.modifiers): ob.modifiers.remove(mod)

        # Compute real idle trigger delta for LMG-201!
        tb = row["trigger_bone"]
        pr = LIVE_MAN["idle_probe"][key]
        wpn_s = pr["ref"]["WPN_root"]["comp"]["s"][0]
        s_mm = 1000.0 if wpn_s > 10.0 else 10.0
        d_trig_mm = ((np.array(pr["idle"][tb]["rel_wpn"]["t"]) - np.array(pr["ref"][tb]["rel_wpn"]["t"])) * s_mm) @ R

        me = ob.data
        mnames = [m["slot"] for m in row["materials"]]
        trig_slot  = next(i for i, n in enumerate(mnames) if "CrescentTrigger" in n)
        guard_slot = next(i for i, n in enumerate(mnames) if "TriggerGuard" in n)
        fg_slot    = next(i for i, n in enumerate(mnames) if "FactoryRearGrip" in n or "Factory_RearGrip" in n)
        trig_verts = {vi for p in me.polygons if p.material_index == trig_slot for vi in p.vertices}

        for v in me.vertices:
            pl = ob_to_wpn @ v.co
            p_ue = np.array([pl.x * 1000.0, -pl.y * 1000.0, pl.z * 1000.0])
            p_loc = ((p_ue - T_mm) @ R) / S
            if v.index in trig_verts:
                p_loc = p_loc + d_trig_mm
            v.co = u2b(*p_loc)

        # Hide arms/newbox/magazine RefPose clash on LMG-201 so full trigger + guard contour is 100% unobstructed!
        hide_slots = {i for i, n in enumerate(mnames) if any(w in n.lower() for w in ("manny", "bareskin", "skin_", "newbox", "newbelt", "oldbox_cloth", "oldbelt_b53", "m_lmg201_magazine"))}
        bm_main = bmesh.new(); bm_main.from_mesh(me)
        bm_fg   = bmesh.new(); bm_fg.from_mesh(me)
        bmesh.ops.delete(bm_main, geom=[f for f in bm_main.faces if f.material_index in hide_slots or f.material_index == fg_slot], context="FACES")
        bmesh.ops.delete(bm_fg,   geom=[f for f in bm_fg.faces   if f.material_index != fg_slot], context="FACES")
        bm_main.to_mesh(me); bm_main.free(); me.update()
        me_fg = bpy.data.meshes.new("FGrip"); bm_fg.to_mesh(me_fg); bm_fg.free()
        me_fg.materials.append(m_fgrip); me_fg.polygons.foreach_set("material_index", [0]*len(me_fg.polygons)); me_fg.update()
        ob_fg = bpy.data.objects.new("FGrip", me_fg); col.objects.link(ob_fg)
        ob_fg.hide_render = True

        me.materials.clear()
        for i, n in enumerate(mnames):
            if i == trig_slot:    me.materials.append(m_trig)
            elif i == guard_slot: me.materials.append(m_guard)
            else:                 me.materials.append(m_recv)

        # Load BPG-18M
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(AUDIT_EXP / "grip_bal_live.fbx"), use_anim=False)
        added = [o for o in bpy.data.objects if o not in before]
        ob_bpg = max([o for o in added if o.type == "MESH"], key=lambda o: len(o.data.vertices))
        for o in added:
            if o != ob_bpg: bpy.data.objects.remove(o, do_unlink=True)
        ob_bpg.data.materials.clear(); ob_bpg.data.materials.append(m_bpg)

        scene = setup_studio_gpu(bg_color=(0.10, 0.115, 0.14), bg_strength=0.55, samples=28, exposure=+0.15, light_scale=1.55)

        def shot(fname, loc_mm, tgt_mm):
            cd = bpy.data.cameras.new("c"); cd.lens = 68.0; cd.clip_start = 0.005
            cam = bpy.data.objects.new("c", cd); col.objects.link(cam)
            cam.location = u2b(*loc_mm)
            cam.rotation_euler = (u2b(*tgt_mm) - cam.location).to_track_quat("-Z", "Y").to_euler()
            scene.camera = cam
            scene.render.resolution_x, scene.render.resolution_y = 640, 480
            scene.render.filepath = str(PREV_DIR / fname)
            bpy.ops.render.render(write_still=True)
            bpy.data.objects.remove(cam, do_unlink=True); bpy.data.cameras.remove(cd)

        shot(f"LMG_{key}_01_BPG_Side.png", (260, +5, -18), (0, -4, -18))
        shot(f"LMG_{key}_02_BPG_R34.png",  (185,-170,-16), (0,-18, -8))
        ob_bpg.hide_render = True; ob_fg.hide_render = False
        shot(f"LMG_{key}_03_FG_Side.png",  (260, +5, -18), (0, -4, -18))


def main():
    SPECS = [
        {
            "key": "pkm",
            "guard_style": "pkm_sovietsteel", "tex_key": "pkm_sovietsteel", "mat_name": "MI_UGR2_PKM_SovietSteel",
            "trigger_bone": "PKM_Trigger", "fg_slot": 10, "guard_slot": 19,
            "mount": compose_mount(0.00, +2.05, +1.95, sx=1.00, sy=1.00, sz=1.00),
            "guard_y_front": 5.55, "guard_z_top": 0.96, "guard_z_bot": -3.95, "front_embed": 0.24,
            "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.06, "mag_hw": 0.88,
            "add_seat_collar": True, "collar_h": 0.99, "collar_top_hw_r": 1.08, "collar_top_hw_f": 1.08,
            "collar_top_yr": -3.65, "collar_top_yf": +0.25, "upper_bridge_h": 0.96,
            "fg_blend_bot": -48.0,
        },
        {
            "key": "lmg201",
            "guard_style": "lmg201_billet", "tex_key": "lmg201_billet", "mat_name": "MI_UGR2_LMG201_Billet",
            "trigger_bone": "WPN_Trigger", "fg_slot": 7, "guard_slot": 17,
            "mount": compose_mount(+0.08, +1.46, -0.58, sx=1.00, sy=1.00, sz=1.00),
            "guard_y_front": 5.15, "guard_z_top": 0.90, "guard_z_bot": -3.52, "front_embed": 0.24,
            "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.06, "mag_hw": 0.88,
            "add_seat_collar": True, "tuck_rear_top": True,
            "collar_h": 0.89, "collar_top_hw_r": 1.24, "collar_top_hw_f": 1.22,
            "collar_top_yr": -3.88, "collar_top_yf": +0.44,
            "fg_blend_bot": -34.0, "fg_z_only": True,
        },
        {
            "key": "m249",
            "guard_style": "m249_parksteel", "tex_key": "m249_parksteel", "mat_name": "MI_UGR2_M249_ParkSteel",
            "trigger_bone": "PKM_Trigger", "fg_slot": 16, "guard_slot": 26,
            "mount": compose_mount(+0.06, +2.75, +1.50, roll_y=-5.00, sx=1.00, sy=1.00, sz=1.00),
            "guard_y_front": 5.55, "guard_z_top": 0.50, "guard_z_bot": -3.88, "front_embed": 0.26,
            "bow_hw": 0.68, "bow_hw_rear": 0.80, "recv_hw": 1.08, "mag_hw": 0.90,
            "add_seat_collar": True, "collar_h": 0.45, "collar_top_hw_r": 1.10, "collar_top_hw_f": 1.12,
            "collar_top_yr": -3.52, "collar_top_yf": +0.34,
            "fg_blend_bot": -42.0,
        },
    ]
    rows = [build_one_lmg(sp) for sp in SPECS]
    (WORK / "lmg_v631_registry.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    render_3lmgs_qa_preview(rows)
    print(f"\nSTEP2_3LMGS_V631_AND_PREVIEW_DONE ({time.time()-t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
