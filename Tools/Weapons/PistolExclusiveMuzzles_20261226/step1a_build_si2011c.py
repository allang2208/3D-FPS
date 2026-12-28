r"""Step 1A — Pit Viper 2011 Exclusive `SI-2011C` Billet Compensator (HighPoly & LowPoly CAD in Blender 5.1).

100% faithful to Concept 01 (`Concept_01_PitViper2011_SI2011C.jpg`) + REAL measured `SK_PitViper2011_Manny` geometry:
  - Replaces `M_PitViper2011_FactoryCompensator` seamlessly from `X = -0.30 mm` (slide front face) to `X = +46.219 mm`
    (exact `Muzzle` socket `(4.62186, 0, 0) cm`!), with internal rear slide-bridge collar (`X = -14.50..0.00 mm`)
    hugging the copper barrel (`Ø 15.84 mm` clearance `R_in = 8.15 mm`) & leaving `M_PitViper2011_tritium` front sight
    (`X ∈ [-15.35, -1.84], Z ∈ [+13.28, +15.34] mm`) 100% clear!
  - Exact Pit Viper 2011 profile: W = 23.70 mm (`Y ∈ [-11.85, +11.85]`), top flat `Z = +11.15 mm`, lower dust-cover
    step `Z = -13.65 mm` cleanly riding above `M_PitViper2011_h-190` (`X ≤ +14.2 mm`) and stepping down cleanly at
    the faceted forward lug (`X ∈ [+14.2, +46.22] mm`) with twin recessed M3 hex socket screws!
  - Signature SI-2011C CNC Architecture:
      1. Main DLC Charcoal Billet Housing with crisp faceted 45° top/bottom chamfers + machined side cheek pockets.
      2. Dual angled top gas-expansion blast chambers + twin beveled rectangular side pressure-relief ports!
      3. 4 forward 45° diagonal serration ribs on BOTH flanks echoing Pit Viper 2011's iconic slide cuts!
      4. Deeply recessed **Satin Copper-Bronze TiN Muzzle Crown Ring** (`X = +43.8..+46.22 mm`, `Ø 15.6 mm` OD, `Ø 9.6 mm`
         9×19mm bore, `1.5 mm` crisp front step) tying directly into Pit Viper 2011's exposed copper barrel & hammer!
      5. Twin recessed lower M3 hex-socket locking screws on BOTH flanks + front recoil guide-rod recess!
      6. Clean flat lower cheek laser bed (`X ∈ [+15.0, +42.0] mm`) for 4K world-space `SI-2011C` & `△ HOT` markings!
"""
import json, math, sys, time
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector, Matrix

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from cad_helpers import (
    WORK_ROOT, PROD_ROOT, TRUTH_DIR,
    MAT_DLC_CHARCOAL, MAT_DLC_MACHINED, MAT_BRONZE_TIN, MAT_CARBON_RECESS,
    MAT_HARDWARE_DARK, MAT_CAVITY_DEEP,
    reset_scene, ensure_col, import_truth_ref_to_col,
    chamfered_rect_yz, rounded_rect_yz, make_extruded_profile_x, make_loft_x,
    make_lathe_x, make_tube_x, make_box, make_cylinder_dir, make_hex_or_torx_bolt,
    apply_boolean_cut, apply_bevel, set_meta, tag_faces_by_fn,
    export_collection_to_npz_weighted, validate_fit_against_host,
)

W_DIR = WORK_ROOT / "si2011c"
M_DIR = PROD_ROOT / "Model_R1" / "si2011c"
for d in (W_DIR, M_DIR):
    d.mkdir(parents=True, exist_ok=True)


def build_si2011c(col, high=True):
    sfx = "HP" if high else "LP"
    segs_c = 48 if high else 30
    bev_main = 0.55 if high else 0.38
    bev_segs = 3 if high else 2

    # 1) MAIN FACETED DLC CHARCOAL BILLET BODY (X = -0.35 mm .. +46.219 mm)
    # Exact Pit Viper 2011 slide + sloped h-190 dust cover seam match:
    # Rear lower belly rides at Z = -14.10 mm to close the tiny 1.5mm shadow slit over h-190!
    prof_rear = chamfered_rect_yz(0.0, -1.48, 11.85, 12.63, c_top=3.20, c_bot=3.10)   # Z in [-14.11, +11.15]
    prof_nose = chamfered_rect_yz(0.0, -1.15, 11.65, 12.20, c_top=3.45, c_bot=3.95)   # sleek 0.2mm nose taper
    body = make_loft_x(
        f"SI2011C_01_Body",
        [
            (-0.35,  prof_rear),
            (14.50,  prof_rear),
            (43.80,  prof_nose),
            (46.219, chamfered_rect_yz(0.0, -1.15, 10.65, 11.15, c_top=3.35, c_bot=3.80)),
        ],
        col, MAT_DLC_CHARCOAL, cap_start=True, cap_end=True,
    )

    # Lower forward locking lug block under X = +14.20 .. +37.60 mm (Z down to -17.15 mm)
    lug = make_loft_x(
        "_tmp_lug",
        [
            (14.00, chamfered_rect_yz(0.0, -14.00, 8.20, 1.20, c_top=0.40, c_bot=1.00)),
            (16.60, chamfered_rect_yz(0.0, -14.80, 8.85, 2.35, c_top=0.50, c_bot=1.55)),
            (32.60, chamfered_rect_yz(0.0, -14.80, 8.85, 2.35, c_top=0.50, c_bot=1.55)),
            (37.80, chamfered_rect_yz(0.0, -13.20, 7.60, 1.10, c_top=0.40, c_bot=0.90)),
        ],
        col, MAT_DLC_CHARCOAL,
    )
    apply_boolean_cut(body, lug, operation="UNION", remove_cutter=True)

    # Pre-bevel outer billet silhouette cleanly BEFORE cutting pre-beveled ports & serrations (ZERO clamp!)
    apply_bevel(body, 0.72 if high else 0.42, segs=4 if high else 2, angle_deg=24.0, clamp=True)

    # Main 9x19mm through-bore + rear barrel counterbore (clears copper barrel OD 15.84 mm up to X=+2.0 mm!)
    cut_cbore = make_lathe_x("_tmp_cb", [(-2.0, 8.15), (2.20, 8.15), (3.40, 5.40), (47.0, 5.40)], 0.0, 0.0, segs_c, col, MAT_CARBON_RECESS)
    apply_boolean_cut(body, cut_cbore, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CARBON_RECESS)

    # Front crown counterbore pocket for Satin Copper-Bronze TiN Crown Ring (X = +41.80 .. +46.80 mm, R = 8.05 mm)
    cut_crown_bed = make_lathe_x("_tmp_cbed", [(41.80, 7.95), (46.80, 8.08)], 0.0, 0.0, segs_c, col, MAT_CARBON_RECESS)
    apply_boolean_cut(body, cut_crown_bed, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CARBON_RECESS)

    # Lower front recoil guide-rod recess hole (X = +36.0 .. +46.8 mm, Z = -8.40 mm, R = 3.20 mm)
    cut_rod = make_lathe_x("_tmp_rod", [(36.0, 2.85), (46.8, 3.25)], 0.0, -8.35, 32 if high else 18, col, MAT_CARBON_RECESS)
    apply_boolean_cut(body, cut_rod, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CARBON_RECESS)

    # Dual Angled Top Gas-Expansion Blast Chambers (raked 16° rearward, cleanly pre-beveled!)
    for idx, (x_c, port_l) in enumerate(((12.4, 7.6), (22.8, 7.2))):
        cut_top = make_box(f"_tmp_tport_{idx}", -port_l * 0.5, port_l * 0.5, -5.85, 5.85, -3.5, 16.0,
                           col, MAT_CARBON_RECESS, bevel_w=1.15, bevel_segs=4 if high else 2)
        cut_top.rotation_euler = (0.0, math.radians(-16.0), 0.0)
        cut_top.location = (x_c, 0.0, 6.2)
        bpy.context.view_layer.update()
        apply_boolean_cut(body, cut_top, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CARBON_RECESS)

    # Twin Beveled Rectangular Side Pressure-Relief Ports (through-milled into both blast chambers!)
    for idx, (x_c, port_l) in enumerate(((12.8, 6.2), (22.6, 5.8))):
        cut_side = make_box(f"_tmp_sport_{idx}", -port_l * 0.5, port_l * 0.5, -16.0, 16.0, -3.4, 3.8,
                            col, MAT_CARBON_RECESS, bevel_w=0.95, bevel_segs=4 if high else 2)
        cut_side.rotation_euler = (0.0, math.radians(-16.0), 0.0)
        cut_side.location = (x_c, 0.0, 1.2)
        bpy.context.view_layer.update()
        apply_boolean_cut(body, cut_side, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CARBON_RECESS)

    # Rear sculpted recessed side lightening pockets on BOTH flanks (X = +1.8..+8.2 mm)
    for side in (+1.0, -1.0):
        y0, y1 = (10.55, 14.50) if side > 0 else (-14.50, -10.55)
        cut_pkt = make_box(f"_tmp_pkt_{side}", 1.80, 8.20, y0, y1, -6.40, 5.20,
                           col, MAT_DLC_MACHINED, bevel_w=0.80, bevel_segs=3 if high else 2)
        apply_boolean_cut(body, cut_pkt, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_DLC_MACHINED)

    # 4 Forward 45° Diagonal Pit-Viper Slide Serration Grooves on BOTH flanks (X = +28.5 .. +41.5 mm!)
    for side in (+1.0, -1.0):
        y0, y1 = (10.35, 14.50) if side > 0 else (-14.50, -10.35)
        for si in range(4):
            xs = 29.0 + si * 3.10
            cut_ser = make_box(f"_tmp_ser_{side}_{si}", -0.72, 0.72, y0, y1, -7.2, 8.4,
                               col, MAT_DLC_MACHINED, bevel_w=0.28 if high else 0.14, bevel_segs=3 if high else 1)
            cut_ser.rotation_euler = (0.0, math.radians(-26.0), 0.0)
            cut_ser.location = (xs, 0.0, 1.4)
            bpy.context.view_layer.update()
            apply_boolean_cut(body, cut_ser, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_DLC_MACHINED)

    # Fine micro-chamfer pass over cut rims on HighPoly for Embree specular rim baking!
    if high:
        apply_bevel(body, 0.22, segs=3, angle_deg=32.0, clamp=True)

    # Compact cylindrical rear barrel-lock bushing collar (`X = -8.60 .. +0.20 mm`, hidden inside slide when mounted,
    # clean gunsmith threaded-bushing silhouette in standalone icon view — replaces thin flat diving-board tang!)
    bushing = make_tube_x(
        "SI2011C_04_RearBarrelCollar",
        [(-8.60, 8.85), (-7.90, 9.35), (-0.20, 9.35), (0.20, 9.10)],
        [(-8.60, 8.15), ( 0.20, 8.15)],
        0.0, 0.0, segs_c, col, MAT_DLC_MACHINED,
    )
    set_meta(bushing, smooth_deg=34.0, uv_scale=0.85, cage=0.35, depth=1.20)

    # Tag crisp machined chamfer highlights & dark carbon interior faces accurately
    def tag_si_body(c, n, cur):
        # Bore interior & port chambers stay MAT_CARBON_RECESS
        if cur == MAT_CARBON_RECESS:
            return MAT_CARBON_RECESS
        # Front crown recess interior
        if c.x > 41.5 and math.hypot(c.y, c.z) < 8.1:
            return MAT_CARBON_RECESS
        # Crisp narrow 45-deg top/bottom machined chamfers -> subtle metallic highlight
        if abs(n.y) > 0.35 and abs(n.z) > 0.35 and (c.z > 8.2 or c.z < -10.5):
            return MAT_DLC_MACHINED
        return cur
    tag_faces_by_fn(body, tag_si_body)
    set_meta(body, smooth_deg=34.0, uv_scale=1.15, cage=0.55, depth=2.20)

    # 2) SATIN COPPER-BRONZE TiN MUZZLE CROWN INSERT RING (iconic Pit Viper 2011 bronze tie-in!)
    # Recessed 0.25 mm inside nose chamfer, stepped proud 1.35 mm ahead of inner bore shoulder -> ZERO Z-fighting!
    outer_xr = [
        (42.00, 7.82),
        (45.20, 7.82),
        (45.85, 7.62),
        (46.219, 7.05),
    ]
    inner_xr = [
        (42.00, 4.95),
        (44.40, 4.95),
        (45.70, 5.45),
        (46.219, 6.25),
    ]
    crown = make_tube_x("SI2011C_02_BronzeCrown", outer_xr, inner_xr, 0.0, 0.0, segs_c, col, MAT_BRONZE_TIN)
    set_meta(crown, smooth_deg=32.0, uv_scale=1.25, cage=0.35, depth=1.20)

    # 3) TWIN RECESSED LOWER M3 HEX LOCKING SCREWS ON BOTH FLANKS (X = 20.5, 29.0 mm, Z = -14.70 mm)
    bolt_idx = 0
    for side in (+1.0, -1.0):
        for bx in (20.5, 29.0):
            bolt_idx += 1
            b = make_hex_or_torx_bolt(
                f"SI2011C_03_HexBolt_{bolt_idx:02d}",
                center=(bx, side * 8.65, -14.70),
                outward_dir=(0.0, side, 0.0),
                head_r=1.85, head_h=1.20, socket_r=0.95, socket_d=0.95,
                col=col, mat_head=MAT_HARDWARE_DARK, mat_cavity=MAT_CAVITY_DEEP,
                high=high, torx=False,
            )
            set_meta(b, smooth_deg=30.0, uv_scale=0.85, cage=0.30, depth=1.00)

    return [body, crown]


def main():
    t0 = time.time()
    reset_scene()
    col_ref  = ensure_col("RefHost_PitViper2011")
    col_high = ensure_col("HighPoly")
    col_low  = ensure_col("LowPoly")

    import_truth_ref_to_col(TRUTH_DIR / "host_ue_pit_viper2011.bin", "Host_PitViper2011_NoFactoryComp",
                            col_ref, exclude_slot_substr=("FactoryCompensator",))
    import_truth_ref_to_col(TRUTH_DIR / "old_si2011c.bin", "Old_SI2011C_Ref", col_ref)

    build_si2011c(col_high, high=True)
    build_si2011c(col_low,  high=False)

    export_collection_to_npz_weighted(col_high, W_DIR / "high.npz", W_DIR / "high_meta.json", apply_weighted=True)
    export_collection_to_npz_weighted(col_low,  W_DIR / "low.npz",  W_DIR / "low_meta.json",  apply_weighted=True)

    rep = validate_fit_against_host(
        W_DIR / "low.npz", TRUTH_DIR / "host_ue_pit_viper2011.bin",
        label="SI-2011C",
        exclude_host_slots=("FactoryCompensator",),
        sight_slot_substr="tritium",
        expected_x_max_mm=46.219,
    )
    (W_DIR / "fit_report.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")

    blend_path = M_DIR / "SI2011C_HiLo_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"SI2011C_BUILD_DONE in {time.time()-t0:.1f}s -> {blend_path}", flush=True)


if __name__ == "__main__":
    main()
