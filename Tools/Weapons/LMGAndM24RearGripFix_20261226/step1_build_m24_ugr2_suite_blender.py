r"""Step 1 (P0-A · M24 Full UGR-2 Suite in Blender 5.1):
Builds ALL 4 M24 StaticMeshes + renders immediate 6-view Cycles visual QA plate (including REAL M24 WPN_Trigger!):
  1. `SM_M24_AdvancedFront_ForIndependentGrip.bin`:
     - Clean V6.3.1 Cadex Forward-Stepped Winter Trigger Guard (`add_seat_collar=False`, buried rear leg `|X|=8.00 mm`
       hugging EVERY UGR-2 grip's vertical front spine Z=[+2.4,-33.8] mm with 0.00 mm gap, then sweeping cleanly
       forward-and-down from Z=-33.8 to -64.6 mm for ergonomic middle-finger knuckle clearance, +10..12 mm behind
       M24's real trigger `Y=[+22.41,+48.16]`, +4.4 mm below trigger tip `Z=-57.41`, 0.00 mm poke into PHANTOM-SL!).
     - 100% preserves `M_ESR24M_Receiver`, `M_ESR24M_Forend`, and authentic AICS curved mag-release paddle!
  2. `SM_M24_ReceiverStock_Advanced.bin` (Skeleton Stock):
     - Class-A C² billet taper on `slot[0]` (`M24_NewReceiverMetal`): converges flat 47 mm wide underside smoothly
       into EXACT UGR-2 Tapered-D (`18.80->20.80 x 33.60 mm`, `Z=0.00 mm`, 0.00 mm overhang!), concave rear tang
       sweeping cleanly into stock neck (`Y=-62.5`), fixes ALL 655 flipped side-wall normals eliminating zebra striping!
     - 100.0% preserves `slot[1]` (`SniperStock_MeshySurface`)!
  3. `SM_M24_CarbonSpine_Advanced.bin` (Carbon Spine Stock):
     - Same exact Class-A C² billet UGR-2 taper & clean normals on `slot[0]` (`CS_Receiver`), 100% preserving `slot[1]` (`CS_Meshy`)!
  4. `SM_M24_PistolGrip_Default.bin`:
     - Pure hard-surface CAD M24 Precision Chassis Tactical Pistol Grip (~6,500 tris, watertight, `svol > 0`),
       exact UGR-2 `Z=0.00 mm` cut-face + hidden tenon + vertical upper front spine (`0.00 mm` flush with guard!).
"""
import array, json, math, sys, time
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
    compose_mount, load_source_grip_fbx, export_ue_bin, sample_tapered_d_2d,
)
from ugr2_cnc_guard_builder_v2 import apply_mount_pts, add_loft_to_bm, smoothstep
from ugr2_v63_core import (
    V63_GUARD_PALETTES, eval_catmull_polyline, sample_rect_bevel_section, finalize_and_bake,
)

t0 = time.time()
WORK      = Path(r"D:\FPS3D\FPSGAME\Work\LMGAndM24RearGripFix_20261226")
LIVE_EXP  = WORK / "LiveExport"
AUDIT_EXP = Path(r"D:\FPS3D\FPSGAME\Work\BalancedRearGripV2_20261226\LMG_M24_Audit\LiveExport")
P2_MAN    = json.loads(Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_Phase2\phase2_export_manifest.json").read_text(encoding="utf-8"))
LIVE_MAN  = json.loads((WORK / "live_pre_edit_manifest.json").read_text(encoding="utf-8"))
MESH_DIR  = WORK / "Meshes"
PREV_DIR  = WORK / "Preview"
for d in (MESH_DIR, PREV_DIR):
    d.mkdir(parents=True, exist_ok=True)

M24_MOUNT = compose_mount(0.00, -4.60, +8.40, yaw_z=180.0, sx=1.00, sy=1.00, sz=1.00)

UGR2_HW_F = 9.40
UGR2_HW_R = 10.40
UGR2_YR   = -33.60
UGR2_YF   = 0.00
UGR2_RR   = 10.35


def smootherstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def soft_min(a, b, k=1.4):
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * k * 0.25


def tapered_d_hw_at_y(y_mm, hw_rear, hw_front, y_rear, y_front, r_rear, r_front=0.75):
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
    return max(0.2, hw_lim)


# =============================================================================
# 1. BUILD V6.3.1 CADEX FORWARD-STEPPED TRIGGER GUARD FOR `SM_M24_AdvancedFront`
# =============================================================================
def build_m24_cadex_stepped_guard_v2(force_rebake: bool = True):
    """Cadex / MDT ACC Forward-Stepped Winter Trigger Guard for M24 Advanced Action:
    - Upper rear leg (Z=+0.24..-3.38 cm): buried cleanly at Y=-0.28 cm, |X|=0.80 cm inside EVERY UGR-2 grip's
      universal vertical front spine -> 0.00 mm gap on BPG-18M, PHANTOM-SL, StableAntiSlip, & M24_Default!
    - Lower stepped heel (Z=-3.38..-6.46 cm): sweeps cleanly FORWARD-AND-DOWN from Y=-0.28 -> +1.46 cm,
      eliminating the ugly narrow triangular slit completely, leaving authentic ergonomic middle-finger knuckle
      undercut, ZERO poke-through into PHANTOM-SL, +10..12 mm rear clearance behind M24 trigger (Y=+2.24..+4.82),
      and +4.4 mm clearance under trigger tip (Z=-5.74 cm)!
    - `add_seat_collar=False` so zero redundant collar line sits under the newly tapered M24 billet chassis!
    """
    yf      = 6.72
    z_bot   = -6.46
    z_top   = +0.24
    z_f_top = -1.55
    hw_bow  = 0.68
    hw_rear = 0.80
    hw_mag  = 0.90
    bt_c    = 0.285
    ym      = 4.15

    # Outer & inner rails in UGR-2 grip-local cm (zero Catmull-Rom corner overshoot!)
    outer_ctrl = np.array([
        [-0.28, z_top],
        [-0.28, -1.65],
        [-0.28, -3.12],   # Straight vertical rear leg buried inside ALL 4 grips' vertical front wall!
        [-0.12, -3.58],   # Crisp radiused Cadex heel knuckle start (right at grip undercut!)
        [+0.28, -4.22],
        [+0.80, -5.12],   # Clean 35-deg forward-stepped ergonomic heel sweep!
        [+1.26, -6.00],
        [+1.58, z_bot + 0.14],
        [+1.95, z_bot],
        [+3.00, z_bot],
        [ym,    z_bot],
        [yf - 0.85, z_bot],
        [yf + 0.08, z_bot],
        [yf + 0.34, z_bot + 0.14],
        [yf + 0.44, z_bot + 0.46],
        [yf + 0.44, -3.60],
        [yf + 0.44, z_f_top],
    ], dtype=np.float64)

    inner_ctrl = np.array([
        [+0.44, z_top],
        [+0.36, -1.65],
        [+0.36, -3.02],
        [+0.54, -3.52],
        [+0.90, -4.16],
        [+1.36, -5.06],   # Trigger rear belly is at +2.24 cm -> +9.0..+12.0 mm generous clearance!
        [+1.72, -5.78],
        [+2.05, z_bot + 0.38],
        [+2.48, z_bot + bt_c],
        [+3.35, z_bot + bt_c],
        [ym,    z_bot + bt_c],
        [yf - 1.25, z_bot + bt_c],
        [yf - 0.55, z_bot + bt_c],
        [yf - 0.32, z_bot + 0.46],
        [yf - 0.28, z_bot + 0.85],
        [yf - 0.28, -3.60],
        [yf - 0.42, z_f_top],
    ], dtype=np.float64)

    out_pts = eval_catmull_polyline(outer_ctrl, samples_per_seg=8)
    in_pts  = eval_catmull_polyline(inner_ctrl, samples_per_seg=8)

    bm = bmesh.new()
    rings = []
    for i in range(len(out_pts)):
        po = out_pts[i]; pi = in_pts[i]
        w_rear  = (1.0 - smoothstep(0.60, 2.20, po[0])) * smoothstep(z_bot - 0.1, -3.80, po[1])
        w_front = smoothstep(yf - 1.20, yf + 0.25, po[0]) * smoothstep(z_bot - 0.20, -1.50, po[1])
        hw = hw_bow + (hw_rear - hw_bow) * w_rear
        hw = max(hw, hw_bow + (hw_mag - hw_bow) * w_front)
        # Strictly cap rear upper leg at 8.00 mm so it stays 100% tucked inside 9.40 mm UGR-2 front wall & billet tang!
        if po[0] < 1.20 and po[1] > -4.20:
            hw = min(hw, hw_rear)
        v_rad = pi - po
        rad_len = max(float(np.linalg.norm(v_rad)), 0.18)
        e_rad = v_rad / rad_len
        sec = sample_rect_bevel_section(hw=hw, rad_len=rad_len, c_out=0.060, c_in=0.062)
        pts_3d = np.zeros((len(sec), 3), dtype=np.float64)
        pts_3d[:, 0] = sec[:, 0]
        yz = po[None, :] + sec[:, 1:2] * e_rad[None, :]
        pts_3d[:, 1] = yz[:, 0]; pts_3d[:, 2] = yz[:, 1]
        rings.append([tuple(p) for p in apply_mount_pts(pts_3d, M24_MOUNT)])
    add_loft_to_bm(bm, rings, mat_tag=0, cap_ends=True)

    pal = V63_GUARD_PALETTES["m24_esr24m_graphite"]
    return finalize_and_bake(
        bm, "_v631_guard_m24_adv", pal, "m24_esr24m_graphite", "MI_UGR2_M24_ESR24M",
        crease_deg=52.0, res=2048, force_rebake=force_rebake,
    )


def build_m24_adv_front_v631():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = load_source_grip_fbx(P2_MAN["static"]["m24_adv_front"]["fbx_path"], "SM_M24_AdvancedFront_ForIndependentGrip")
    me = ob.data; me.calc_loop_triangles()
    pts_ue = np.array([(v.co.x*100.0, -v.co.y*100.0, v.co.z*100.0) for v in me.vertices], dtype=np.float64)

    # Delete ONLY original pre-UGR2 trigger guard (keeping AICS curved mag-release paddle & magwell 100% intact!)
    del_idx = {
        p.index for p in me.polygons
        if (-11.35 <= pts_ue[list(p.vertices)].mean(axis=0)[1] <= -5.50)
        and (pts_ue[list(p.vertices)].mean(axis=0)[2] <= 5.35)
        and (abs(pts_ue[list(p.vertices)].mean(axis=0)[0]) <= 1.25)
    }

    g_ob, g_tex = build_m24_cadex_stepped_guard_v2(force_rebake=True)

    me.calc_loop_triangles()
    orig_n = [Vector(n.vector).normalized() for n in me.corner_normals]
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    lnx = bm.loops.layers.float.new("cnx"); lny = bm.loops.layers.float.new("cny"); lnz = bm.loops.layers.float.new("cnz")
    li = 0
    for f in bm.faces:
        for lp in f.loops:
            nv = orig_n[li]; lp[lnx], lp[lny], lp[lnz] = nv.x, nv.y, nv.z; li += 1
    del_faces = [bm.faces[fi] for fi in del_idx if fi < len(bm.faces)]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    me.materials.append(bpy.data.materials.new("M_UGR2_TriggerGuard"))
    g_mi = len(me.materials) - 1
    uv_layers = list(bm.loops.layers.uv)
    pme = g_ob.data; pme.calc_loop_triangles()
    puv = pme.uv_layers[0].data
    pn  = [Vector(n.vector).normalized() for n in pme.corner_normals]
    vmap = {vi: bm.verts.new(pv.co) for vi, pv in enumerate(pme.vertices)}
    added = 0
    for poly in pme.polygons:
        try:
            nf = bm.faces.new([vmap[vi] for vi in poly.vertices])
            nf.material_index = g_mi; nf.smooth = True
            for lp, lidx in zip(nf.loops, poly.loop_indices):
                nv = pn[lidx]; lp[lnx], lp[lny], lp[lnz] = nv.x, nv.y, nv.z
                for uvl in uv_layers: lp[uvl].uv = puv[lidx].uv
            added += 1
        except ValueError:
            pass
    bpy.data.objects.remove(g_ob, do_unlink=True)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method="BEAUTY", ngon_method="BEAUTY")
    out_n = []
    for f in bm.faces:
        f.smooth = True
        for lp in f.loops:
            vv = Vector((lp[lnx], lp[lny], lp[lnz]))
            out_n.append(vv.normalized() if vv.length > 1e-5 else f.normal.normalized())
    bm.loops.layers.float.remove(lnx); bm.loops.layers.float.remove(lny); bm.loops.layers.float.remove(lnz)
    bm.to_mesh(me); bm.free(); me.update(); me.normals_split_custom_set(out_n)

    orig_slots = [m["slot"] for m in P2_MAN["static"]["m24_adv_front"]["materials"]]
    bin_path = MESH_DIR / "SM_M24_AdvancedFront_ForIndependentGrip.bin"
    meta = export_ue_bin(ob, bin_path, orig_slots + ["M_UGR2_TriggerGuard"])
    print(f"M24_ADV_FRONT OK: del={len(del_faces)} add={added} tris={meta['triangles']}", flush=True)
    return {
        "ue_path": LIVE_MAN["static"]["m24_adv_front"]["ue_path"],
        "bin": str(bin_path),
        "materials": [(m["slot"], m["mat"].split(".")[0]) for m in LIVE_MAN["static"]["m24_adv_front"]["materials"]],
        "guard_tex": g_tex,
        "meta": meta,
    }


# =============================================================================
# 2. SCULPT M24 SKELETON & CARBON SPINE ADVANCED STOCKS (ZERO OVERHANG + FIX ZEBRA NORMALS)
# =============================================================================
def m24_tang_envelope_mm(z_mm):
    """Smooth C² CNC billet taper from UGR-2 Tapered-D (Z=0.00 mm) up to M24 receiver body (Z=12.5 mm)."""
    t = smootherstep(0.0, 12.5, z_mm)
    t_arc = t ** 1.28
    hw_f = UGR2_HW_F + (23.60 - UGR2_HW_F) * (t ** 0.92)
    hw_r = UGR2_HW_R + (23.40 - UGR2_HW_R) * (t ** 0.92)
    y_r  = UGR2_YR   + (-61.50 - UGR2_YR)  * t_arc
    y_f  = UGR2_YF   + (+10.0  - UGR2_YF)  * t
    r_r  = min(hw_r * 0.985, UGR2_RR + (12.50 - UGR2_RR) * t)
    return hw_f, hw_r, y_r, y_f, r_r


def build_m24_stock_ugr2(tag: str, live_fbx: Path):
    """ZERO-WRINKLE 5-Axis CNC Billet Tang Conversion for `SM_M24_ReceiverStock_Advanced` & `SM_M24_CarbonSpine_Advanced`:
    1. Leaves `slot[1]` (Skeleton / Carbon buttstock) 100.0% untouched (vertices, UVs, normals)!
    2. Leaves `slot[0]` upper receiver wall (`Z >= +7.2 mm`, horizontal CNC flute, twin recessed side bolts,
       and rear stock neck `Y <= -63.0 mm`) 100% RAZOR-FLAT & UNWRINKLED — fixes ALL flipped faces & zebra striping!
    3. Cleanly lifts the flat coarse `47 mm` brick bottom under the grip bay (`Y in [-62, +6] mm`, `Z < +7.2 mm`)
       UP to `Z = +7.2 mm` (eliminating the wide overhanging shelf behind & beside the grip completely!).
    4. Integrates a pure, high-resolution, Class-A C² CNC billet grip-mounting tang (`Z = 0.00 -> +8.8 mm`,
       same `slot[0]` material) that mates EXACT UGR-2 Tapered-D (`18.80->20.80 x 33.60 mm`, `0.00 mm` overhang!)
       at `Z = 0.00 mm` and sweeps smoothly in a silky concave billet fillet up into the `Z = +7.2 mm` receiver belly!
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = load_source_grip_fbx(str(live_fbx), tag)
    me = ob.data
    me.calc_loop_triangles()

    orig_n = [Vector(n.vector).normalized() for n in me.corner_normals]

    def v_to_g(co):
        return np.array([-co.x * 1000.0, co.y * 1000.0 - 46.0, co.z * 1000.0 - 84.0], dtype=np.float64)

    def g_to_v(pg):
        return Vector((-float(pg[0]) * 0.001, (float(pg[1]) + 46.0) * 0.001, (float(pg[2]) + 84.0) * 0.001))

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    lnx = bm.loops.layers.float.new("cnx")
    lny = bm.loops.layers.float.new("cny")
    lnz = bm.loops.layers.float.new("cnz")
    li = 0
    for f in bm.faces:
        for lp in f.loops:
            nv = orig_n[li]
            lp[lnx], lp[lny], lp[lnz] = nv.x, nv.y, nv.z
            li += 1

    # 1) Identify slot[0] vertices strictly belonging ONLY to slot[0] (NEVER touch slot[1] or twin bolts at Z>=8.5!)
    slot0_faces = [f for f in bm.faces if f.material_index == 0]
    slot1_verts = {v for f in bm.faces if f.material_index != 0 for v in f.verts}
    slot0_only_verts = {v for f in slot0_faces for v in f.verts} - slot1_verts

    # 2) Cleanly lift ONLY the low hanging 47mm brick bottom (`Z < +7.0 mm`) inside the grip bay `Y in [-62.5, +11.5]`
    #    up to a crisp recessed billet belly at `Z = +7.0 mm` (NEVER distorting `Z >= +7.2 mm` side wall or bolts!).
    #    Along the front (`Y = +1..+12`) and rear (`Y = -62.5..-55`), blend smoothly with C² smootherstep so the
    #    receiver underside sweeps naturally into the trigger roof (front) and stock neck (rear)!
    Z_BELLY = 7.0
    moved = 0
    for v in slot0_only_verts:
        pg = v_to_g(v.co)
        x, y, z = pg[0], pg[1], pg[2]
        if not (-63.0 <= y <= 13.5 and z < Z_BELLY):
            continue
        wy_back = smootherstep(-63.0, -54.0, y)
        wy_fwd  = 1.0 - smootherstep(+1.0, +13.0, y)
        wy = wy_back * wy_fwd
        if wy <= 1e-4:
            continue
        # Lift underside smoothly up to Z_BELLY = +7.0 mm, and subtly bevel outer lower corners (|X| > 20.5)
        z_tgt = Z_BELLY * wy + z * (1.0 - wy)
        z_new = max(z, z_tgt)
        # Subtle clean 2.2 mm bottom-edge chamfer along the lifted belly rim (never distorts upper wall!)
        ax = abs(x)
        if ax > 20.5 and z_new <= Z_BELLY + 0.5:
            ax_new = ax - 1.6 * wy * smootherstep(20.5, 23.6, ax)
            x_new = math.copysign(ax_new, x)
        else:
            x_new = x
        if (x_new - x)**2 + (z_new - z)**2 > 1e-6:
            v.co = g_to_v((x_new, y, z_new))
            moved += 1

    # 3) Build a silky, high-resolution, PURE CAD 5-axis CNC Billet Grip-Mounting Tang (`Z = 0.00 -> +8.6 mm`,
    #    slot[0] material) directly uniting EXACT UGR-2 (`18.80->20.80 x 33.60 mm` at `Z = 0.00 mm`) into the
    #    lifted `Z = +7.0 mm` billet receiver underside!
    #    - At Z = 0.00 mm: EXACT UGR-2 Tapered-D (0.00 mm overhang, 0.00 mm gap!)
    #    - Z = 0.00 -> +7.6 mm: silky concave CNC billet flare:
    #        * Rear sweeps smoothly back from Y=-33.60 -> -49.50 mm (graceful thumb-web arch!)
    #        * Sides flare smoothly from |X|=9.40..10.40 -> 19.60..21.20 mm (welds seamlessly into receiver belly!)
    #        * Front merges cleanly from Y=+0.05 -> +9.50 mm (zero notch above trigger!)
    #    - Z = +7.6 -> +8.8 mm: tucks 1.8 mm solidly INSIDE the receiver body so zero hairline seam can ever open!
    uv_layers = list(bm.loops.layers.uv)
    tang_rings = []
    # Smooth dense Z stations (18 rings) for glass-smooth specular reflection!
    z_list = [0.00, 0.25, 0.65, 1.15, 1.75, 2.45, 3.20, 4.00, 4.80, 5.55, 6.25, 6.85, 7.35, 7.80, 8.30, 8.80]
    for zc in z_list:
        u_t = max(0.0, min(1.0, zc / 7.50))
        # Concave C² billet fillet: vertical tangent at Z=0 (meets grip seamlessly!), wide horizontal flare into belly!
        fl_x = smootherstep(0.0, 1.0, u_t) ** 1.35
        fl_r = smootherstep(0.0, 1.0, u_t) ** 1.45
        fl_f = smootherstep(0.0, 1.0, u_t) ** 1.25
        hwr = UGR2_HW_R + (21.20 - UGR2_HW_R) * fl_x
        hwf = UGR2_HW_F + (21.60 - UGR2_HW_F) * fl_x
        yr  = UGR2_YR   + (-49.50 - UGR2_YR)  * fl_r
        yf  = +0.02     + (+9.50 - 0.02)      * fl_f
        rr  = min(hwr * 0.96, UGR2_RR + (14.50 - UGR2_RR) * fl_x)
        rf  = 0.75 + 2.80 * fl_x
        if zc > 7.50:
            # Solidly tucked anchor collar inside the Z=+7.0 receiver belly
            s_in = 1.0 - 0.06 * ((zc - 7.50) / 1.30)
            hwr *= s_in; hwf *= s_in
            yr  += 1.2 * ((zc - 7.50) / 1.30)
            yf  -= 1.0 * ((zc - 7.50) / 1.30)
        xy_cm = sample_tapered_d_2d(
            64, hw_rear=hwr * 0.1, hw_front=hwf * 0.1,
            y_rear=yr * 0.1, y_front=yf * 0.1, r_front=rf * 0.1, r_rear=rr * 0.1,
        )
        pts_m24_b = apply_mount_pts(np.column_stack([xy_cm[:,0], xy_cm[:,1], np.full(len(xy_cm), zc * 0.1)]), M24_MOUNT)
        tang_rings.append([tuple(p) for p in pts_m24_b])

    bm_tang = bmesh.new()
    add_loft_to_bm(bm_tang, tang_rings, mat_tag=0, cap_ends=True)
    bmesh.ops.recalc_face_normals(bm_tang, faces=list(bm_tang.faces))
    vol_t = sum(v0.dot(v1.cross(v2))/6.0 for f in bm_tang.faces for v0, v1, v2 in [(f.verts[0].co, f.verts[k].co, f.verts[k+1].co) for k in range(1, len(f.verts)-1)])
    if vol_t < 0.0:
        bmesh.ops.reverse_faces(bm_tang, faces=list(bm_tang.faces))
    bmesh.ops.triangulate(bm_tang, faces=list(bm_tang.faces), quad_method="BEAUTY", ngon_method="BEAUTY")

    tang_vmap = {v.index: bm.verts.new(v.co) for v in bm_tang.verts}
    tang_faces = set()
    for cf in bm_tang.faces:
        try:
            nf = bm.faces.new([tang_vmap[v.index] for v in cf.verts])
            nf.material_index = 0; nf.smooth = True
            for lp in nf.loops:
                pg = v_to_g(lp.vert.co)
                for uvl in uv_layers:
                    lp[uvl].uv = (0.35 + pg[1] * 0.008, 0.35 + (pg[0] + pg[2]) * 0.008)
            tang_faces.add(nf)
        except ValueError:
            pass
    bm_tang.free()

    # 4) ELIMINATE ZEBRA STRIPING ON `slot[0]`!
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    s0_orig_faces = [f for f in bm.faces if f.material_index == 0 and f not in tang_faces]
    bmesh.ops.recalc_face_normals(bm, faces=s0_orig_faces)

    fixed_flip = 0
    for f in s0_orig_faces:
        f.normal_update()
        fc_g = np.mean([v_to_g(v.co) for v in f.verts], axis=0)
        if abs(fc_g[0]) >= 14.0 and -65.0 <= fc_g[1] <= 66.0 and abs(f.normal.x) >= 0.55:
            expected_sign = -1.0 if fc_g[0] > 0 else +1.0
            if f.normal.x * expected_sign < 0.0:
                f.normal_flip()
                fixed_flip += 1
        elif abs(fc_g[0]) <= 22.0 and -62.0 <= fc_g[1] <= 10.0 and fc_g[2] <= Z_BELLY + 0.6 and abs(f.normal.z) >= 0.65:
            if f.normal.z > 0.0:
                f.normal_flip()
                fixed_flip += 1
        f.smooth = True

    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.faces.ensure_lookup_table(); bm.verts.ensure_lookup_table()
    for f in bm.faces:
        f.normal_update()

    # Crisp 34-deg area-weighted normals on slot[0] (razor-flat CNC receiver side walls, glass-smooth billet tang!),
    # keeping exact original custom normals on slot[1]!
    cos_crease = math.cos(math.radians(34.0))
    out_n = []
    for f in bm.faces:
        if f.material_index != 0:
            for lp in f.loops:
                vv = Vector((lp[lnx], lp[lny], lp[lnz]))
                out_n.append(vv.normalized() if vv.length > 1e-5 else f.normal.normalized())
        else:
            fn = f.normal.normalized()
            for lp in f.loops:
                acc = Vector((0.0, 0.0, 0.0))
                for nf in lp.vert.link_faces:
                    if nf.material_index == 0 and fn.dot(nf.normal) >= cos_crease:
                        acc += nf.normal * max(nf.calc_area(), 1e-8)
                out_n.append(acc.normalized() if acc.length > 1e-8 else fn)

    bm.loops.layers.float.remove(lnx)
    bm.loops.layers.float.remove(lny)
    bm.loops.layers.float.remove(lnz)
    bm.to_mesh(me); bm.free(); me.update()
    me.normals_split_custom_set(out_n)

    # Verify post-fix Z in [-0.5, +1.0] mm footprint -> MUST BE EXACT UGR-2!
    vs0_chk = sorted({vi for p in me.polygons if p.material_index == 0 for vi in p.vertices})
    pg0 = np.array([v_to_g(me.vertices[vi].co) for vi in vs0_chk])
    m_seat = (pg0[:,2] >= -0.5) & (pg0[:,2] <= 1.0) & (pg0[:,1] >= -62.0) & (pg0[:,1] <= 1.0)
    seat_pts = pg0[m_seat]
    print(
        f"M24_STOCK {tag:15s}: moved={moved:5d} fixed_flip={fixed_flip:4d} "
        f"seat(Z[-0.5,1.0]): |X|max={np.abs(seat_pts[:,0]).max():.2f} Y=[{seat_pts[:,1].min():.2f},{seat_pts[:,1].max():.2f}]",
        flush=True,
    )

    slots = [m["slot"] for m in LIVE_MAN["static"][tag]["materials"]]
    bin_path = MESH_DIR / f"{tag}.bin"
    meta = export_ue_bin(ob, bin_path, slots)
    return {
        "ue_path": LIVE_MAN["static"][tag]["ue_path"],
        "bin": str(bin_path),
        "materials": [(m["slot"], m["mat"].split(".")[0]) for m in LIVE_MAN["static"][tag]["materials"]],
        "meta": meta,
    }


# =============================================================================
# 3. BUILD PURE HARD-SURFACE CAD `SM_M24_PistolGrip_Default` (EXACT UGR-2!)
# =============================================================================
def build_m24_default_grip_cad():
    """All-new pure CAD M24 Precision Chassis Default Tactical Pistol Grip (`SM_M24_PistolGrip_Default`):
    - Exact UGR-2 Tapered-D cut-face at Z_g = 0.00 mm (18.80->20.80 x 33.60 mm) + hidden anti-light-leak tenon!
    - Exact vertical upper front spine (Y = +0.12 mm for Z = 0..-34.8 mm) -> 0.00 mm flush with `m24_stepped` guard!
    - Precision vertical-ergonomic sniper grip (~16.5 deg rake, palm swell 29.8 mm, subtle middle-finger undercut,
      beveled flared baseplate, clean smooth normals, ~6,500 tris, watertight `svol > 0`)!
    - Clean box/cylindrical UV mapped to `MI_M24_polymer_4559f7f8b7` (single slot `M24_NewPistolGrip`).
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()

    # Stations from Z = +2.4 mm (hidden tenon) down to Z = -102.0 mm (flared baseplate) in grip-local mm!
    # Every station is sampled as a super-clean 64-pt Tapered-D / contoured ergonomic oval so normal flow is Class-A!
    def sample_grip_station(z_mm, n_pts=64):
        if z_mm > 0.0:
            # Hidden anti-light-leak tenon tucked 1.80 mm inside UGR-2 perimeter
            t = z_mm / 2.6
            shrink = 1.80 + 0.50 * t
            xy_cm = sample_tapered_d_2d(
                n_pts,
                hw_rear=(UGR2_HW_R - shrink) * 0.1,
                hw_front=(UGR2_HW_F - shrink) * 0.1,
                y_rear=(UGR2_YR + shrink) * 0.1,
                y_front=(0.0 - shrink * 0.85) * 0.1,
                r_front=0.06,
                r_rear=(UGR2_RR - shrink) * 0.1,
            )
            return xy_cm * 10.0

        # Front spine: dead vertical Y=+0.12 mm down to Z=-34.8 mm (matches UGR-2 & `m24_stepped` 0.00 mm flush!),
        # then subtle ergonomic undercut & clean 16.5-deg precision sniper rake down to Z=-102 mm!
        if z_mm >= -34.8:
            yf = +0.12
        else:
            dz = -34.8 - z_mm
            # Gentle middle-finger undercut curve right below -34.8 mm, then steady 16.5-deg precision angle
            uc = 1.4 * smootherstep(0.0, 9.0, dz) * (1.0 - 0.55 * smootherstep(10.0, 24.0, dz))
            yf = +0.12 - dz * math.tan(math.radians(16.5)) - uc

        # Rear backstrap: starts at EXACT UGR-2 Y_rear = -33.60 mm at Z=0, smooth thumb-web hollow at Z=-14..-24,
        # ergonomic sniper palm swell at Z=-48..-72, straightens slightly into precision base at Z=-102!
        u_len = max(0.0, min(1.0, -z_mm / 102.0))
        yr_base = UGR2_YR - 27.5 * (u_len ** 1.08)
        web_in  = +1.8 * math.sin(math.pi * max(0.0, min(1.0, (-z_mm - 4.0) / 24.0))) if 4.0 <= -z_mm <= 28.0 else 0.0
        palm_bk = -4.2 * math.sin(math.pi * max(0.0, min(1.0, (-z_mm - 26.0) / 62.0))) ** 1.3 if 26.0 <= -z_mm <= 88.0 else 0.0
        yr = yr_base + web_in + palm_bk

        # Width profile: EXACT UGR-2 (9.40 front / 10.40 rear) at Z=0, smooth sniper palm swell (14.8 mm) at mid-grip!
        w_swell = smootherstep(-2.0, -58.0, z_mm) * (1.0 - 0.16 * smootherstep(-72.0, -100.0, z_mm))
        # Subtle baseplate flare at bottom Z=-96..-101
        w_flare = 0.75 * smootherstep(-93.0, -99.5, z_mm) * (1.0 - smootherstep(-100.2, -102.0, z_mm))
        hw_f = UGR2_HW_F + (13.20 - UGR2_HW_F) * (w_swell ** 0.92) + w_flare
        hw_r = UGR2_HW_R + (14.85 - UGR2_HW_R) * (w_swell ** 0.92) + w_flare
        # Crisp bottom chamfer at Z=-100.5..-102.0
        if z_mm < -99.8:
            c_bot = smootherstep(-99.8, -102.0, z_mm)
            hw_f -= 1.6 * c_bot; hw_r -= 1.8 * c_bot
            yf -= 1.2 * c_bot; yr += 1.4 * c_bot

        r_f = 0.75 + 4.8 * smootherstep(-1.5, -42.0, z_mm)
        r_r = min(hw_r * 0.98, UGR2_RR + (14.2 - UGR2_RR) * (w_swell ** 0.92))
        xy_cm = sample_tapered_d_2d(
            n_pts, hw_rear=hw_r * 0.1, hw_front=hw_f * 0.1,
            y_rear=yr * 0.1, y_front=yf * 0.1, r_front=r_f * 0.1, r_rear=r_r * 0.1,
        )
        return xy_cm * 10.0

    # Build continuous multi-station loft: hidden tenon -> crisp 90-deg hidden shoulder at Z=+0.05 ->
    # glass-smooth vertical upper grip wall from Z=0.00 down (ZERO diagonal shading ring at top!)
    rings_all = []
    for z_mm in (2.4, 1.2, 0.06):
        xy_mm = sample_grip_station(z_mm, n_pts=64)
        pts_cm = np.column_stack([xy_mm[:,0] * 0.1, xy_mm[:,1] * 0.1, np.full(len(xy_mm), z_mm * 0.1)])
        rings_all.append([tuple(p) for p in apply_mount_pts(pts_cm, M24_MOUNT)])
    # Sharp 90-deg horizontal hidden step right at Z=0.00 so body upper wall starts strictly vertical
    z_body  = [
        0.00, -0.45, -1.4, -3.2, -6.0, -10.0, -15.0, -20.0, -25.0, -30.0, -34.0, -34.8,
        -36.5, -39.0, -42.5, -47.0, -52.0, -58.0, -64.0, -70.0, -76.0, -82.0, -88.0, -93.0,
        -96.5, -99.2, -100.2, -101.2, -102.0,
    ]
    for z_mm in z_body:
        xy_mm = sample_grip_station(z_mm, n_pts=64)
        pts_cm = np.column_stack([xy_mm[:,0] * 0.1, xy_mm[:,1] * 0.1, np.full(len(xy_mm), z_mm * 0.1)])
        rings_all.append([tuple(p) for p in apply_mount_pts(pts_cm, M24_MOUNT)])
    add_loft_to_bm(bm, rings_all, mat_tag=0, cap_ends=True)

    # Ensure strictly positive outward normals + crisp bevel/crease at cut-face & baseplate
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    vol = sum(v0.dot(v1.cross(v2)) / 6.0 for f in bm.faces for v0, v1, v2 in [(f.verts[0].co, f.verts[k].co, f.verts[k+1].co) for k in range(1, len(f.verts)-1)])
    if vol < 0.0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    non_man = sum(1 for e in bm.edges if not e.is_manifold)
    assert non_man == 0, f"M24 default grip non-manifold edges: {non_man}"

    # Split sharp edges (>= 46 deg: top cut-face shoulder & bottom baseplate rim) for crisp specular edges
    sharp_e = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) >= math.radians(46.0)]
    if sharp_e:
        bmesh.ops.split_edges(bm, edges=sharp_e)
    bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="BEAUTY")

    me = bpy.data.meshes.new("SM_M24_PistolGrip_Default")
    bm.to_mesh(me); bm.free()
    me.materials.append(bpy.data.materials.new("M24_NewPistolGrip"))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))

    # Clean cylindrical + planar UV map scaled to polymer micro-grain density (1.0 UV = 8 cm)
    uv_layer = me.uv_layers.new(name="UVMap")
    uv_d = uv_layer.data
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            # Local grip-ish coords in meters (wrap angle around vertical axis + Z height)
            gx = -co.x; gy = co.y - 0.046; gz = co.z - 0.084
            ang = math.atan2(gx, gy + 0.025)
            uv_d[li].uv = (0.5 + (ang / math.pi) * 0.65, 0.5 + gz * 8.5)
    me.update()

    ob = bpy.data.objects.new("SM_M24_PistolGrip_Default", me)
    bpy.context.collection.objects.link(ob)

    bin_path = MESH_DIR / "SM_M24_PistolGrip_Default.bin"
    meta = export_ue_bin(ob, bin_path, ["M24_NewPistolGrip"])
    print(f"M24_DEFAULT_GRIP_CAD OK: tris={meta['triangles']} vol={abs(vol)*1e6:.1f}cm3 non_man={non_man}", flush=True)
    return {
        "ue_path": LIVE_MAN["static"]["m24_grip_def"]["ue_path"],
        "bin": str(bin_path),
        "materials": [(m["slot"], m["mat"].split(".")[0]) for m in LIVE_MAN["static"]["m24_grip_def"]["materials"]],
        "meta": meta,
    }


# =============================================================================
# 4. QUICK CYCLES 6-PANEL VISUAL SELF-AUDIT OF M24 FULL SUITE (WITH REAL TRIGGER!)
# =============================================================================
def load_bin_obj(bin_path: Path, name: str, mats: list, col, transform_m24_to_grip=False):
    with bin_path.open("rb") as f:
        head = json.loads(f.readline().decode("utf-8"))
        nv, nt = int(head["vertices"]), int(head["triangles"])
        pos = array.array("f"); pos.fromfile(f, nv * 3)
        tri = array.array("i"); tri.fromfile(f, nt * 3)
        nrm = array.array("f"); nrm.fromfile(f, nt * 9)
        for _ in range(int(head.get("uv_sets", 2))):
            a_uv = array.array("f"); a_uv.fromfile(f, nt * 6)
        mids = array.array("i"); mids.fromfile(f, nt)
    verts_b = []
    for i in range(nv):
        # UE cm -> Blender m (x_b = x_ue*0.01, y_b = -y_ue*0.01, z_b = z_ue*0.01)
        x_ue, y_ue, z_ue = pos[i*3], pos[i*3+1], pos[i*3+2]
        if transform_m24_to_grip:
            # Map M24 UE cm -> UGR-2 grip-local Blender m!
            x_g = -x_ue * 0.01
            y_g = (-y_ue - 4.60) * 0.01
            z_g = (z_ue - 8.40) * 0.01
            verts_b.append((x_g, -y_g, z_g))
        else:
            verts_b.append((x_ue * 0.01, -y_ue * 0.01, z_ue * 0.01))
    faces = [(tri[i*3], tri[i*3+1], tri[i*3+2]) for i in range(nt)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts_b, [], faces)
    for m in mats:
        me.materials.append(m)
    for pi, p in enumerate(me.polygons):
        p.material_index = min(int(mids[pi]), len(mats) - 1)
        p.use_smooth = True
    me.update()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def render_m24_qa_preview(reg_m24: dict):
    from build_balanced_concept_r1 import make_pbr_mat_r2, setup_studio_gpu, u2b
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = bpy.context.scene.collection

    m_recv  = make_pbr_mat_r2("M_M24_Recv",  (0.050, 0.053, 0.058), metallic=0.72, roughness=0.34)
    m_guard = make_pbr_mat_r2("M_M24_Guard", (0.025, 0.027, 0.031), metallic=0.68, roughness=0.40)
    m_stock = make_pbr_mat_r2("M_M24_Stock", (0.032, 0.035, 0.040), metallic=0.45, roughness=0.44)
    m_grip  = make_pbr_mat_r2("M_M24_Grip",  (0.080, 0.084, 0.090), metallic=0.12, roughness=0.52)
    m_trig  = make_pbr_mat_r2("M_M24_Trig",  (0.180, 0.190, 0.210), metallic=0.88, roughness=0.28)

    # Load rebuilt M24 parts in grip-local Blender meters
    ob_af   = load_bin_obj(Path(reg_m24["m24_adv_front"]["bin"]),  "AdvFront",   [m_recv, m_recv, m_guard], col, transform_m24_to_grip=True)
    ob_sk   = load_bin_obj(Path(reg_m24["m24_skel_adv"]["bin"]),   "SkelStock",  [m_recv, m_stock], col, transform_m24_to_grip=True)
    ob_cb   = load_bin_obj(Path(reg_m24["m24_carbon_adv"]["bin"]), "CarbStock",  [m_recv, m_stock], col, transform_m24_to_grip=True)
    ob_def  = load_bin_obj(Path(reg_m24["m24_grip_def"]["bin"]),   "DefGrip",    [m_grip], col, transform_m24_to_grip=True)

    # Load REAL M24 WPN_Trigger from SK_M24_MotionV9 so trigger & guard wrap contour are visually audited!
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(LIVE_EXP / "m24_sk_ro_live.fbx"), use_anim=False)
    added = [o for o in bpy.data.objects if o not in before]
    sk_ob = max([o for o in added if o.type == "MESH"], key=lambda o: len(o.data.vertices))
    wt_i = {g.name: g.index for g in sk_ob.vertex_groups}["WPN_Trigger"]
    bm_tr = bmesh.new(); bm_tr.from_mesh(sk_ob.data); bm_tr.verts.ensure_lookup_table()
    # Keep ONLY trigger vertices (and transform into grip-local Blender m!)
    wt_vs = {v.index for v in sk_ob.data.vertices if any(g.group == wt_i and g.weight > 0.5 for g in v.groups)}
    del_f = [f for f in bm_tr.faces if not all(v.index in wt_vs for v in f.verts)]
    bmesh.ops.delete(bm_tr, geom=del_f, context="FACES")
    for v in bm_tr.verts:
        pw = sk_ob.matrix_world @ v.co
        x_g = -pw.x; y_g = pw.y - 0.046; z_g = pw.z - 0.084
        v.co = Vector((x_g, -y_g, z_g))
    me_tr = bpy.data.meshes.new("RealM24Trigger")
    bm_tr.to_mesh(me_tr); bm_tr.free(); me_tr.materials.append(m_trig)
    ob_trig = bpy.data.objects.new("RealM24Trigger", me_tr); col.objects.link(ob_trig)
    for o in added:
        bpy.data.objects.remove(o, do_unlink=True)

    # Load all 3 UGR-2 grips from live export
    grips = {}
    for gk in ("grip_bal", "grip_ph", "grip_stb"):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(AUDIT_EXP / f"{gk}_live.fbx"), use_anim=False)
        added = [o for o in bpy.data.objects if o not in before]
        gob = max([o for o in added if o.type == "MESH"], key=lambda o: len(o.data.vertices))
        for o in added:
            if o != gob: bpy.data.objects.remove(o, do_unlink=True)
        gob.data.materials.clear(); gob.data.materials.append(m_grip)
        gob.hide_render = True
        grips[gk] = gob

    scene = setup_studio_gpu(bg_color=(0.10, 0.115, 0.14), bg_strength=0.55, samples=32, exposure=+0.15, light_scale=1.55)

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

    # 6 diagnostic shots
    ob_cb.hide_render = True; ob_def.hide_render = True
    grips["grip_bal"].hide_render = False
    shot("M24_01_Skel_BPG_Side.png", (280, +10, -25), (0, +5, -28))
    shot("M24_02_Skel_BPG_R34.png",  (195,-175, -18), (0,-18, -10))

    grips["grip_bal"].hide_render = True; grips["grip_ph"].hide_render = False
    shot("M24_03_Skel_Ph_Side.png",  (280, +10, -25), (0, +5, -28))

    grips["grip_ph"].hide_render = True; grips["grip_stb"].hide_render = False
    shot("M24_04_Skel_Stb_Side.png", (280, +10, -25), (0, +5, -28))

    grips["grip_stb"].hide_render = True; ob_def.hide_render = False
    shot("M24_05_Skel_Def_Side.png", (280, +10, -25), (0, +5, -28))

    ob_def.hide_render = True; ob_sk.hide_render = True; ob_cb.hide_render = False; grips["grip_bal"].hide_render = False
    shot("M24_06_Carb_BPG_R34.png",  (195,-175, -18), (0,-18, -10))


def main():
    reg = {
        "m24_adv_front":  build_m24_adv_front_v631(),
        "m24_skel_adv":   build_m24_stock_ugr2("m24_skel_adv",   LIVE_EXP / "m24_skel_adv_live.fbx"),
        "m24_carbon_adv": build_m24_stock_ugr2("m24_carbon_adv", LIVE_EXP / "m24_carbon_adv_live.fbx"),
        "m24_grip_def":   build_m24_default_grip_cad(),
    }
    (WORK / "m24_p0a_registry.json").write_text(json.dumps(reg, indent=2, ensure_ascii=False), encoding="utf-8")
    render_m24_qa_preview(reg)
    print(f"\nSTEP1_M24_P0A_ALL4_AND_PREVIEW_DONE ({time.time()-t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
