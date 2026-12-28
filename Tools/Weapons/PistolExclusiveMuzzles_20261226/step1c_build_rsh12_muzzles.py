r"""Step 1C — RSH-12 (12.7×55 mm Russian Heavy Bottom-Bore Assault Revolver) Exclusive Muzzles (Blender 5.1 Hi/Lo CAD).

100% faithful to Concept 03 (`Concept_03_RSH12_127mmMuzzles.jpg`) + REAL measured `SK_RSH12_Manny` geometry + Engineering Fix:
  - Real RSH-12 Host Geometry (in RSH12MuzzleAssets::Mount() local space):
      * Shroud vertical front wall sits at **`X = -14.139 mm`**, `Y ∈ [-12.18, +11.28] mm`, `Z ∈ [-16.22, +43.44] mm`
        (chunky front sight rises to `Z = +49.64 mm` at `X ≤ -14.14 mm`).
      * Protruding lower 12.7mm barrel spans `X ∈ [-14.139, +0.001] mm`, centered at `(Y=0, Z=0)`, OD = **`19.10 mm`** (`R=9.55`).
  - STRICT SINGLE ECCENTRIC LOWER 12.7mm BORE (Engineering Fix over AI concept's double-bore artifact):
      * Bore axis strictly at `(Y=0, Z=0)`, `Ø 14.2 mm` real 12.7×55 mm exit bore.
      * Upper expansion housing (`Z ∈ [+14, +46.8] mm`) has a **SOLID CNC-chamfered front endplate** (zero fake upper hole!).
      * Authentic military **recessed hex cross-lock bolts & stepped titanium-gray QD collar** (ZERO Phillips screws!).
  - Builds TWO dedicated 4K PBR models:
      1. **`RSH-B12`** (`rsh12_large_caliber_brake`, `X ∈ [-14.14, +75.55] mm`, `W=37.6 mm`, `Z ∈ [-15.9, +46.8] mm`):
         Brutalist Russian chamfered rectangular tank-style 12.7mm brake, stepped bead-blasted titanium-gray QD collar,
         3 massive 15°-swept lateral blast chambers with angled heat-blued internal baffles, top spine gas port,
         recessed hex lock hardware, and crisp `12.7×55 // RSH-B12` cheek markings.
      2. **`RSH-S12`** (`rsh12_heavy_suppressor`, `X ∈ [-14.14, +185.55] mm`, `W=37.6 mm`, `Z ∈ [-15.9, +46.8] mm`):
         Monolithic Russian eccentric-bore chamfered box suppressor, stepped titanium-gray QD collar + bold chamfered
         titanium reinforcing clamp band with twin recessed hex lock bolts, 5 longitudinal CNC top heat-dissipation ribs,
         twin milled side lightening channels echoing RSH-12 shroud aesthetic, deeply recessed **8-vane radial gas-bleed
         12.7mm muzzle endcap** at lower bore + solid chamfered CNC upper endplate, and crisp `12.7×55 // RSH-S12` markings.
"""
import json, math, sys, time
from pathlib import Path
import bpy
from mathutils import Vector

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from cad_helpers import (
    WORK_ROOT, PROD_ROOT, TRUTH_DIR,
    MAT_PARKER_DARK, MAT_TITANIUM_BEAD, MAT_HEAT_BLUED, MAT_CARBON_RECESS,
    MAT_HARDWARE_DARK, MAT_CAVITY_DEEP,
    reset_scene, ensure_col, import_truth_ref_to_col,
    chamfered_rect_yz, rounded_rect_yz, make_extruded_profile_x, make_loft_x,
    make_lathe_x, make_tube_x, make_box, make_cylinder_dir, make_hex_or_torx_bolt,
    apply_boolean_cut, apply_bevel, set_meta, tag_faces_by_fn,
    export_collection_to_npz_weighted, validate_fit_against_host,
)


def build_shared_qd_collar(prefix, col, high=True):
    """Heavy stepped bead-blasted dark titanium-gray QD locking collar (`X = -14.14 .. +5.50 mm`).
    Abuts dead-flush (`0.00 mm`) against RSH-12 shroud front wall at `X = -14.139 mm` & slips cleanly over
    the protruding `Ø 19.10 mm` (`R=9.55 mm`) lower 12.7mm barrel (`R_in = 9.65 mm`)!"""
    segs_c = 44 if high else 28
    bev_w  = 0.55 if high else 0.35
    bev_s  = 3 if high else 2

    # Stepped octagonal collar transitioning from RSH-12 shroud (W=23.5 -> 32.0 -> 37.6 mm, Z in [-15.8, +45.8])
    c_rear = chamfered_rect_yz(0.0, 14.8, 14.20, 29.80, c_top=5.20, c_bot=4.40)   # Z in [-15.0, +44.6], W=28.4
    c_mid  = chamfered_rect_yz(0.0, 15.3, 17.60, 30.80, c_top=6.20, c_bot=5.20)   # Z in [-15.5, +46.1], W=35.2
    c_fwd  = chamfered_rect_yz(0.0, 15.4, 18.70, 31.20, c_top=6.60, c_bot=5.60)   # Z in [-15.8, +46.6], W=37.4
    collar = make_loft_x(
        f"{prefix}_02_TitaniumQDCollar",
        [
            (-14.14, c_rear),
            (-10.80, c_rear),
            ( -7.80, c_mid),
            (  1.20, c_mid),
            (  3.20, c_fwd),
            (  5.60, c_fwd),
        ],
        col, MAT_TITANIUM_BEAD,
    )

    # Lower barrel sleeve clearance bore (X = -14.6 .. +6.0 mm, R = 9.68 mm for X <= 0.4 mm, then 7.20 mm bore!)
    cut_b = make_lathe_x("_tmp_qdb", [(-14.6, 9.68), (0.50, 9.68), (1.80, 7.20), (6.20, 7.20)], 0.0, 0.0, segs_c, col, MAT_CARBON_RECESS)
    apply_boolean_cut(collar, cut_b, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CARBON_RECESS)

    # Recessed cylindrical mechanical step groove around rear lock neck (X = -11.4 .. -8.6 mm)
    for side in (+1.0, -1.0):
        y0, y1 = (13.3, 21.0) if side > 0 else (-21.0, -13.3)
        cut_st = make_box(f"_tmp_qds_{side}", -12.2, -9.2, y0, y1, -11.0, 40.5, col, MAT_TITANIUM_BEAD, bevel_w=0.45, bevel_segs=2)
        apply_boolean_cut(collar, cut_st, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_TITANIUM_BEAD)

    # Recessed countersink pockets for upper & lower hex cross-lock bolts on BOTH flanks (X = -3.4 mm, Z = -2.0 & +31.5 mm)
    for side in (+1.0, -1.0):
        for bz in (-2.0, 31.5):
            cut_hb = make_cylinder_dir(
                f"_tmp_qdh_{side}_{bz}",
                (-3.4, side * 15.8, bz),
                (-3.4, side * 22.0, bz),
                3.25, 20 if high else 12, col, MAT_CARBON_RECESS,
            )
            apply_boolean_cut(collar, cut_hb, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CARBON_RECESS)

    apply_bevel(collar, bev_w, segs=bev_s, angle_deg=26.0, clamp=True)
    set_meta(collar, smooth_deg=34.0, uv_scale=1.10, cage=0.60, depth=2.20)

    # Real military recessed hex cross-lock bolts (ZERO Phillips screws!)
    bidx = 0
    for side in (+1.0, -1.0):
        for bz in (-2.0, 31.5):
            bidx += 1
            b = make_hex_or_torx_bolt(
                f"{prefix}_03_HexLockBolt_{bidx:02d}",
                center=(-3.4, side * 16.9, bz),
                outward_dir=(0.0, side, 0.0),
                head_r=3.10, head_h=1.75, socket_r=1.60, socket_d=1.25,
                col=col, mat_head=MAT_HARDWARE_DARK, mat_cavity=MAT_CAVITY_DEEP,
                high=high, torx=False,
            )
            set_meta(b, smooth_deg=30.0, uv_scale=0.85, cage=0.35, depth=1.20)


def build_rsh_b12(col, high=True):
    """RSH-B12 — 12.7×55 mm Heavy Eccentric Tank-Style Muzzle Brake (X = -14.14 .. +75.55 mm)."""
    segs_c = 44 if high else 28
    bev_w  = 0.65 if high else 0.42
    bev_s  = 3 if high else 2

    # 1) Monolithic Russian parkerized-steel chamfered rectangular brake body (X = +5.20 .. +75.55 mm)
    # Cross-section: W = 37.6 mm (`Y ∈ [-18.8, +18.8]`), H = 62.7 mm (`Z ∈ [-15.9, +46.8]`, safely below +49.64 sight!)
    p_main = chamfered_rect_yz(0.0, 15.45, 18.80, 31.35, c_top=6.60, c_bot=5.60)   # Z in [-15.9, +46.8]
    p_nose = chamfered_rect_yz(0.0, 15.45, 16.80, 29.35, c_top=6.00, c_bot=5.00)
    body = make_loft_x(
        "RSHB12_01_ParkerBody",
        [
            ( 5.20, chamfered_rect_yz(0.0, 15.45, 18.30, 30.85, c_top=6.40, c_bot=5.40)),
            ( 7.60, p_main),
            (71.80, p_main),
            (75.55, p_nose),
        ],
        col, MAT_PARKER_DARK,
    )

    # Pre-bevel outer monolithic tank brake silhouette cleanly BEFORE cutting 3 blast windows!
    apply_bevel(body, 0.85 if high else 0.45, segs=4 if high else 2, angle_deg=24.0, clamp=True)

    # SINGLE LOWER ECCENTRIC 12.7x55mm THROUGH-BORE (Y=0, Z=0, Ø 14.2 mm + recessed crown chamfer at X=75.55!)
    cut_bore = make_lathe_x(
        "_tmp_rbore",
        [(4.50, 7.20), (70.50, 7.20), (70.51, 9.55), (76.20, 9.75)],
        0.0, 0.0, segs_c, col, MAT_CARBON_RECESS,
    )
    apply_boolean_cut(body, cut_bore, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CARBON_RECESS)

    # THREE MASSIVE SWEPT-BACK (15° rearward rake!) LATERAL BLAST CHAMBERS cutting cleanly across Y!
    # Vertical span Z ∈ [-9.5, +34.5] mm leaves solid thick lower beam (6.4 mm) + solid upper cheek beam (12.3 mm)
    # for bold `12.7×55 // RSH-B12` stenciling and heavy tank-brake rigidity!
    for idx, xc in enumerate((21.5, 38.5, 55.5)):
        cut_win = make_box(
            f"_tmp_win_{idx}", -4.85, 4.85, -24.0, 24.0, -9.2, 33.8,
            col, MAT_HEAT_BLUED, bevel_w=1.80, bevel_segs=3 if high else 2,
        )
        cut_win.rotation_euler = (0.0, math.radians(-15.0), 0.0)
        cut_win.location = (xc, 0.0, 0.0)
        bpy.context.view_layer.update()
        apply_boolean_cut(body, cut_win, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_HEAT_BLUED)

    # Top recoil-taming expansion vent slot along the upper spine (X = 24.0 .. 52.0 mm, Y ∈ [-5.2, +5.2])
    cut_top = make_box("_tmp_rtop", 25.0, 51.0, -5.0, 5.0, 26.0, 52.0, col, MAT_HEAT_BLUED, bevel_w=1.20, bevel_segs=2)
    apply_boolean_cut(body, cut_top, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_HEAT_BLUED)

    # Solid CNC upper front-face weight-relief recess (shallow 2.2 mm chamfered vertical pocket at Z ∈ [+16, +39] —
    # clearly a SOLID machined endplate, NOT a fake second gun barrel!)
    cut_uf = make_box("_tmp_uf", 73.20, 78.00, -7.8, 7.8, 17.5, 38.0, col, MAT_PARKER_DARK, bevel_w=1.40, bevel_segs=2)
    apply_boolean_cut(body, cut_uf, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_PARKER_DARK)

    apply_bevel(body, bev_w, segs=bev_s, angle_deg=26.0, clamp=True)
    set_meta(body, smooth_deg=34.0, uv_scale=1.15, cage=0.75, depth=2.80)

    # 2) Shared Titanium-Gray Stepped QD Locking Collar + Recessed Hex Bolts
    build_shared_qd_collar("RSHB12", col, high=high)

    # 3) Recessed Carbon-Blued 12.7mm Lower Bore Crown Ring (`X = 70.6 .. 75.55 mm`, >= 1.5 mm crown step!)
    crown = make_tube_x(
        "RSHB12_04_EccentricCrown",
        [(70.60, 9.40), (74.20, 9.40), (75.40, 8.65)],
        [(70.60, 7.05), (73.40, 7.05), (75.40, 7.85)],
        0.0, 0.0, segs_c, col, MAT_CARBON_RECESS,
    )
    set_meta(crown, smooth_deg=32.0, uv_scale=1.15, cage=0.35, depth=1.20)


def build_rsh_s12(col, high=True):
    """RSH-S12 — 12.7×55 mm Monolithic Eccentric Box Suppressor (X = -14.14 .. +185.55 mm)."""
    segs_c = 44 if high else 28
    bev_w  = 0.65 if high else 0.42
    bev_s  = 3 if high else 2

    # 1) Bold Chamfered Titanium-Gray Reinforcing Clamp Band (`X = +5.20 .. +24.00 mm`)
    p_band = chamfered_rect_yz(0.0, 15.45, 19.25, 31.80, c_top=6.80, c_bot=5.80)   # proud 0.45mm reinforcing collar!
    p_band_e = chamfered_rect_yz(0.0, 15.45, 18.75, 31.30, c_top=6.60, c_bot=5.60)
    band = make_loft_x(
        "RSHS12_04_TitaniumClampBand",
        [
            ( 5.20, p_band_e),
            ( 6.80, p_band),
            (22.40, p_band),
            (24.00, p_band_e),
        ],
        col, MAT_TITANIUM_BEAD,
    )
    cut_bb = make_lathe_x("_tmp_bb", [(4.8, 7.20), (24.4, 7.20)], 0.0, 0.0, segs_c, col, MAT_CARBON_RECESS)
    apply_boolean_cut(band, cut_bb, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CARBON_RECESS)
    apply_bevel(band, 0.45 if high else 0.30, segs=bev_s, angle_deg=26.0, clamp=True)
    set_meta(band, smooth_deg=34.0, uv_scale=1.10, cage=0.60, depth=2.00)

    # 2) Monolithic Parkerized-Steel Eccentric Box Suppressor Housing (`X = +23.80 .. +185.55 mm`)
    p_main = chamfered_rect_yz(0.0, 15.45, 18.80, 31.35, c_top=6.60, c_bot=5.60)   # Z in [-15.9, +46.8], W=37.6
    p_nose = chamfered_rect_yz(0.0, 15.45, 16.50, 29.05, c_top=5.90, c_bot=4.90)
    body = make_loft_x(
        "RSHS12_01_ParkerHousing",
        [
            ( 23.80, p_main),
            (172.00, p_main),
            (175.00, chamfered_rect_yz(0.0, 15.45, 18.10, 30.65, c_top=6.40, c_bot=5.40)),
            (182.20, chamfered_rect_yz(0.0, 15.45, 18.10, 30.65, c_top=6.40, c_bot=5.40)),
            (185.55, p_nose),
        ],
        col, MAT_PARKER_DARK,
    )

    # Pre-bevel outer monolithic suppressor box silhouette cleanly BEFORE cutting ribs & side channels!
    apply_bevel(body, 0.85 if high else 0.45, segs=4 if high else 2, angle_deg=24.0, clamp=True)

    # SINGLE ECCENTRIC LOWER 12.7mm BORE + DEEP MUZZLE ENDCAP RECESS (X = +176.5 .. +186.2 mm, R = 11.4 mm!)
    cut_bore = make_lathe_x(
        "_tmp_sbore",
        [(23.0, 7.20), (176.50, 7.20), (176.51, 11.45), (186.20, 11.65)],
        0.0, 0.0, segs_c, col, MAT_CARBON_RECESS,
    )
    apply_boolean_cut(body, cut_bore, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CARBON_RECESS)

    # 4 Longitudinal CNC Top Spine Heat-Dissipation Grooves (`Z = +45.4..+48.5 mm`, `X = 32..168 mm`)
    for gy in (-8.4, -2.8, +2.8, +8.4):
        cut_rib = make_box(f"_tmp_rib_{gy}", 32.0, 168.0, gy - 1.15, gy + 1.15, 45.45, 49.5,
                           col, MAT_PARKER_DARK, bevel_w=0.30, bevel_segs=2 if high else 1)
        apply_boolean_cut(body, cut_rib, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_PARKER_DARK)

    # Twin Longitudinal Milled Side Lightening Channels on BOTH flanks (upper channel + lower accent groove,
    # echoing RSH-12's heavy industrial shroud aesthetic and leaving clean flat mid-panel for `12.7×55 // RSH-S12`!)
    for side in (+1.0, -1.0):
        y0_u, y1_u = (17.25, 22.0) if side > 0 else (-22.0, -17.25)
        # Upper machined lightening pocket (Z ∈ [+20.0, +35.0] mm, X ∈ [34, 166] mm)
        cut_up = make_box(f"_tmp_sup_{side}", 34.0, 166.0, y0_u, y1_u, 20.5, 34.5,
                          col, MAT_PARKER_DARK, bevel_w=1.20, bevel_segs=2)
        apply_boolean_cut(body, cut_up, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_PARKER_DARK)
        # Lower sleek chamfered index groove (Z ∈ [-7.5, -3.5] mm, X ∈ [34, 166] mm)
        y0_l, y1_l = (17.65, 22.0) if side > 0 else (-22.0, -17.65)
        cut_lo = make_box(f"_tmp_slo_{side}", 34.0, 166.0, y0_l, y1_l, -7.2, -3.6,
                          col, MAT_PARKER_DARK, bevel_w=0.55, bevel_segs=2)
        apply_boolean_cut(body, cut_lo, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_PARKER_DARK)

    # Solid CNC upper front endplate acoustic step pocket (shallow 2.0 mm flat-bottomed bevel recess at Z ∈ [+18, +38],
    # unmistakable solid closed expansion-chamber cap — ZERO fake second gun barrel!)
    cut_uf = make_box("_tmp_suf", 183.40, 187.50, -8.2, 8.2, 18.5, 38.0, col, MAT_PARKER_DARK, bevel_w=1.40, bevel_segs=2)
    apply_boolean_cut(body, cut_uf, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_PARKER_DARK)

    apply_bevel(body, bev_w, segs=bev_s, angle_deg=26.0, clamp=True)
    set_meta(body, smooth_deg=34.0, uv_scale=1.15, cage=0.80, depth=3.00)

    # 3) Shared Titanium-Gray Stepped QD Locking Collar + Recessed Hex Bolts
    build_shared_qd_collar("RSHS12", col, high=high)

    # 4) Deeply Recessed 8-Vane Radial Gas-Bleed 12.7mm Muzzle Endcap (`X = 176.6 .. 185.55 mm` at lower bore Y=0, Z=0!)
    cap = make_tube_x(
        "RSHS12_05_RadialMuzzleCap",
        [(176.60, 11.25), (184.20, 11.25), (185.45, 10.35)],
        [(176.60,  7.05), (183.40,  7.05), (185.45,  7.95)],
        0.0, 0.0, segs_c, col, MAT_HEAT_BLUED,
    )
    # Mill 8 radial gas-bleed crown flutes into front face of muzzle endcap (matching Concept 03's turbine crown!)
    for vi in range(8):
        ang = math.tau * (vi / 8.0)
        cut_v = make_box(f"_tmp_vane_{vi}", 181.20, 186.50, -0.75, 0.75, 7.60, 10.65,
                         col, MAT_CARBON_RECESS, bevel_w=0.22 if high else 0.0, bevel_segs=1)
        cut_v.rotation_euler = (ang, 0.0, 0.0)
        bpy.context.view_layer.update()
        apply_boolean_cut(cap, cut_v, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CARBON_RECESS)
    set_meta(cap, smooth_deg=32.0, uv_scale=1.15, cage=0.40, depth=1.40)


def build_one(key, build_fn, expected_tip_mm):
    t0 = time.time()
    w_dir = WORK_ROOT / key
    m_dir = PROD_ROOT / "Model_R1" / key
    w_dir.mkdir(parents=True, exist_ok=True)
    m_dir.mkdir(parents=True, exist_ok=True)

    reset_scene()
    col_ref  = ensure_col("RefHost_RSH12")
    col_high = ensure_col("HighPoly")
    col_low  = ensure_col("LowPoly")

    import_truth_ref_to_col(TRUTH_DIR / "host_ue_rsh12.bin", "Host_RSH12", col_ref)
    import_truth_ref_to_col(TRUTH_DIR / f"old_{key}.bin", f"Old_{key.upper()}_Ref", col_ref)

    build_fn(col_high, high=True)
    build_fn(col_low,  high=False)

    export_collection_to_npz_weighted(col_high, w_dir / "high.npz", w_dir / "high_meta.json", apply_weighted=True)
    export_collection_to_npz_weighted(col_low,  w_dir / "low.npz",  w_dir / "low_meta.json",  apply_weighted=True)

    rep = validate_fit_against_host(
        w_dir / "low.npz", TRUTH_DIR / "host_ue_rsh12.bin",
        label=key.upper(),
        expected_x_max_mm=expected_tip_mm,
    )
    (w_dir / "fit_report.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")

    blend_path = m_dir / f"{key.upper()}_HiLo_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"{key.upper()}_BUILD_DONE in {time.time()-t0:.1f}s -> {blend_path}", flush=True)


def main():
    build_one("rshb12", build_rsh_b12, 75.55)
    build_one("rshs12", build_rsh_s12, 185.55)


if __name__ == "__main__":
    main()
