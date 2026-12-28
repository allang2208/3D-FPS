r"""Step 1B — Dan-Wesson 715 (.357 Magnum) Exclusive Revolver Muzzle Family (HighPoly & LowPoly CAD in Blender 5.1).

100% faithful to Concept 02 (`Concept_02_DW715_MuzzleFamily.jpg`) + REAL measured `SK_DW715_Manny` geometry:
  - Real DW715 Host Geometry (in muzzle local UE-mm -> Blender-mm `y_bl = -y_ue`):
      * Barrel bore axis: `Y_ue = +0.07 mm` (`Y_bl = -0.07 mm`), `Z = +0.17 mm`, outer barrel OD `11.32 mm` (`R=5.66`) at `X = 0.00 mm`.
      * Heavy stainless shroud (`M_DW715_Hero_Frame`): ends at `X = -0.30 mm`, width `15.13 mm` (`Y_ue ∈ [-7.49, +7.63]`),
        body `Z ∈ [-17.07, +10.0]`, narrow top ventilated rib `Y_ue ∈ [-2.73, +2.87], Z ∈ [+10.0, +14.44]`.
      * Black ramped front sight (`M_DW715_Hero_Sights`): `X ∈ [-25.30, -5.34], Y_ue ∈ [-0.61, +0.85], Z ∈ [+14.39, +19.56]`.
  - All 3 muzzles are authored in ONE unified family atlas (`dw715_family`) so they share ONE ultra-crisp 4K PBR
    texture set (`>22 px/mm` texel density, only ~26.7 MB total VRAM for all 3 muzzles!) with cohesive Satin Stainless
    + Mirror Chamfer + Blued PVD Core + Tungsten Weight finish:
      1. `DW-357B` (`dw715_muzzle_brake`, `X ∈ [-0.55, +34.00] mm`): slab-sided octagonal dual-chamber through-ported
         stainless revolver brake + angled dark-PVD internal blast baffles + 3 top gas vents + recessed PVD crown + laser `DW-357B .357`.
      2. `DW-357C` (`dw715_compact_compensator`, `X ∈ [-0.55, +19.50] mm`): ultra-compact rounded-chamfer octagonal stainless
         carry comp + twin forward-raked top V-ports + milled side relief pockets + recessed PVD crown + laser `DW-357C`.
      3. `DW-357W` (`dw715_target_muzzle_weight`, `X ∈ [-40.00, +11.70] mm`): precision conformal wrap-around match target
         weight sleeve hugging the DW715 shroud (`X = -40..-0.25 mm`), open top U-channel cleanly clearing the ventilated
         rib & black ramped front sight (`Z_top = +10.25 mm`), brushed stainless clamp cheeks with twin recessed Torx T15
         cross-bolts on both sides, thickened dark-blued tungsten lower counterweight belly (`Z_min = -22.2 mm`) with
         longitudinal CNC lightening flutes + laser `DW-357W MATCH`.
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
    MAT_STAINLESS_SATIN, MAT_STAINLESS_POL, MAT_BLUED_PVD, MAT_TUNGSTEN_WEIGHT,
    MAT_HARDWARE_DARK, MAT_CAVITY_DEEP, MAT_CARBON_RECESS,
    reset_scene, ensure_col, import_truth_ref_to_col,
    chamfered_rect_yz, rounded_rect_yz, make_extruded_profile_x, make_loft_x,
    make_lathe_x, make_tube_x, make_box, make_cylinder_dir, make_hex_or_torx_bolt,
    apply_boolean_cut, apply_bevel, set_meta, tag_faces_by_fn,
    export_collection_to_npz_weighted, validate_fit_against_host,
)

W_DIR = WORK_ROOT / "dw715_family"
M_DIR = PROD_ROOT / "Model_R1" / "dw715_family"
for d in (W_DIR, M_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Exact measured DW715 barrel/shroud axis in Blender-mm (y_bl = -y_ue)
CY = -0.07
CZ = +0.17


def build_dw357b(col, high=True):
    """DW-357B — Match Dual-Chamber Octagonal Revolver Muzzle Brake (X = -0.55 .. +34.00 mm)."""
    segs_c = 44 if high else 28
    bev_w  = 0.45 if high else 0.30
    bev_s  = 3 if high else 2

    # 1) Main chamfered octagonal stainless body (X = +4.00 .. +34.00 mm, W=19.4 mm, H=19.4 mm, Z_max=+9.87 mm)
    # Rear stepped locking collar (X = -0.55 .. +4.00 mm, mating flush against DW715 shroud at X = -0.30 mm!)
    prof_body = chamfered_rect_yz(CY, CZ, 9.70, 9.70, c_top=2.95, c_bot=2.95)
    prof_nose = chamfered_rect_yz(CY, CZ, 8.95, 8.95, c_top=2.85, c_bot=2.85)
    body = make_loft_x(
        "DW357B_01_Body",
        [
            ( 4.00, chamfered_rect_yz(CY, CZ, 8.85, 8.85, c_top=2.70, c_bot=2.70)),
            ( 5.40, prof_body),
            (31.80, prof_body),
            (34.00, prof_nose),
        ],
        col, MAT_STAINLESS_SATIN,
    )

    # Rear stepped circular locking collar (X = -0.55 .. +4.50 mm, OD 16.4 mm tapering at rear to 14.8 mm flush to shroud!)
    collar = make_lathe_x(
        "DW357B_02_RearCollar",
        [
            (-0.55, 7.35),
            ( 0.40, 8.20),
            ( 3.20, 8.20),
            ( 4.40, 8.55),
        ],
        CY, CZ, segs_c, col, MAT_STAINLESS_SATIN,
    )
    # Bore through collar (clears .357 bore / muzzle shoulder)
    cut_cb = make_lathe_x("_tmp_cb", [(-0.80, 5.75), (1.20, 5.75), (2.20, 4.85), (4.80, 4.85)], CY, CZ, segs_c, col, MAT_BLUED_PVD)
    apply_boolean_cut(collar, cut_cb, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_BLUED_PVD)
    set_meta(collar, smooth_deg=34.0, uv_scale=1.0, cage=0.40, depth=1.40)
    collar["part_group"] = "dw357b"

    # Pre-bevel outer body silhouette BEFORE cutting ports so HighPoly has silky CNC edge highlights!
    apply_bevel(body, 0.55 if high else 0.30, segs=4 if high else 2, angle_deg=24.0, clamp=True)

    # Through-bore in body + crown bed recess (X = +30.5 .. +34.5 mm)
    cut_bore = make_lathe_x("_tmp_b", [(3.50, 4.85), (30.50, 4.85), (30.51, 6.75), (34.60, 6.85)], CY, CZ, segs_c, col, MAT_BLUED_PVD)
    apply_boolean_cut(body, cut_bore, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_BLUED_PVD)

    # TWO deep through-milled lateral blast chambers (X_centers = 17.5, 25.8 mm, swept slightly rearward 8°)
    # Leaves clean rear flat cheek (X = 5.5 .. 13.5 mm) for crisp `DW-357B .357` laser marking!
    for idx, xc in enumerate((17.8, 25.8)):
        cut_ch = make_box(f"_tmp_ch_{idx}", -2.55, 2.55, CY - 14.0, CY + 14.0, CZ - 5.90, CZ + 5.90,
                          col, MAT_BLUED_PVD, bevel_w=1.05, bevel_segs=3 if high else 2)
        cut_ch.rotation_euler = (0.0, math.radians(-6.0), 0.0)
        cut_ch.location = (xc, 0.0, 0.0)
        bpy.context.view_layer.update()
        apply_boolean_cut(body, cut_ch, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_BLUED_PVD)

    # 3 crisp circular top recoil-compensation vent ports along top flat (X = 12.2, 18.0, 24.6 mm)
    for idx, xc in enumerate((12.4, 18.2, 24.4)):
        cut_tv = make_cylinder_dir(f"_tmp_tv_{idx}", (xc, CY, CZ + 2.0), (xc + 1.2, CY, CZ + 13.5),
                                   1.45, 20 if high else 12, col, MAT_BLUED_PVD)
        apply_boolean_cut(body, cut_tv, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_BLUED_PVD)

    apply_bevel(body, bev_w, segs=bev_s, angle_deg=26.0, clamp=True)

    def tag_357b(c, n, cur):
        if cur == MAT_BLUED_PVD:
            return MAT_BLUED_PVD
        # Crisp mirror-chamfered 45° corners & front bevel
        if (abs(n.y) > 0.35 and abs(n.z) > 0.35) or (c.x > 31.8 and n.x > 0.35):
            return MAT_STAINLESS_POL
        return MAT_STAINLESS_SATIN
    tag_faces_by_fn(body, tag_357b)
    set_meta(body, smooth_deg=34.0, uv_scale=1.15, cage=0.45, depth=1.80)
    body["part_group"] = "dw357b"

    # 3) Recessed Dark-Blued PVD Target Muzzle Crown Insert (X = 30.6 .. 34.00 mm, >=1.3mm recessed step!)
    crown = make_tube_x(
        "DW357B_03_PVDCrown",
        [(30.60, 6.62), (33.15, 6.62), (33.85, 6.10)],
        [(30.60, 4.65), (32.50, 4.65), (33.85, 5.35)],
        CY, CZ, segs_c, col, MAT_BLUED_PVD,
    )
    set_meta(crown, smooth_deg=30.0, uv_scale=1.20, cage=0.30, depth=1.00)
    crown["part_group"] = "dw357b"


def build_dw357c(col, high=True):
    """DW-357C — Sleek Compact Octagonal Carry Compensator (X = -0.55 .. +19.50 mm)."""
    segs_c = 44 if high else 28
    bev_w  = 0.45 if high else 0.30
    bev_s  = 3 if high else 2

    # 1) Compact chamfered octagonal stainless body (X = +3.50 .. +19.50 mm, W=17.6 mm, H=17.6 mm)
    prof_body = chamfered_rect_yz(CY, CZ, 8.80, 8.80, c_top=2.75, c_bot=2.75)
    prof_nose = chamfered_rect_yz(CY, CZ, 8.05, 8.05, c_top=2.65, c_bot=2.65)
    body = make_loft_x(
        "DW357C_01_Body",
        [
            ( 3.50, chamfered_rect_yz(CY, CZ, 8.05, 8.05, c_top=2.45, c_bot=2.45)),
            ( 4.80, prof_body),
            (17.50, prof_body),
            (19.50, prof_nose),
        ],
        col, MAT_STAINLESS_SATIN,
    )

    # 2) Rear stepped locking collar (X = -0.55 .. +3.90 mm)
    collar = make_lathe_x(
        "DW357C_02_RearCollar",
        [(-0.55, 7.10), (0.35, 7.65), (3.10, 7.65), (3.90, 7.95)],
        CY, CZ, segs_c, col, MAT_STAINLESS_SATIN,
    )
    cut_cb = make_lathe_x("_tmp_cb", [(-0.80, 5.75), (1.10, 5.75), (2.00, 4.85), (4.20, 4.85)], CY, CZ, segs_c, col, MAT_BLUED_PVD)
    apply_boolean_cut(collar, cut_cb, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_BLUED_PVD)
    set_meta(collar, smooth_deg=34.0, uv_scale=1.0, cage=0.38, depth=1.20)
    collar["part_group"] = "dw357c"

    # Pre-bevel outer body BEFORE cutting V-ports & side flutes
    apply_bevel(body, 0.55 if high else 0.30, segs=4 if high else 2, angle_deg=24.0, clamp=True)

    # Through-bore + crown bed recess
    cut_bore = make_lathe_x("_tmp_b", [(3.00, 4.85), (16.40, 4.85), (16.41, 6.25), (20.10, 6.35)], CY, CZ, segs_c, col, MAT_BLUED_PVD)
    apply_boolean_cut(body, cut_bore, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_BLUED_PVD)

    # Twin forward-raked top recoil-taming V-ports (X_centers = 9.2, 13.8 mm)
    for idx, xc in enumerate((9.2, 13.8)):
        cut_vp = make_box(f"_tmp_vp_{idx}", -1.45, 1.45, CY - 5.10, CY + 5.10, CZ + 1.5, CZ + 13.0,
                          col, MAT_BLUED_PVD, bevel_w=0.55, bevel_segs=2)
        cut_vp.rotation_euler = (0.0, math.radians(-18.0), 0.0)
        cut_vp.location = (xc, 0.0, 0.0)
        bpy.context.view_layer.update()
        apply_boolean_cut(body, cut_vp, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_BLUED_PVD)

    # Milled side lightening flute pockets on BOTH flanks (X = 6.2 .. 15.8 mm, Z = CZ-1.6..CZ+2.2)
    for side in (+1.0, -1.0):
        y0, y1 = (CY + 7.75, CY + 11.5) if side > 0 else (CY - 11.5, CY - 7.75)
        cut_fl = make_box(f"_tmp_fl_{side}", 6.40, 15.60, y0, y1, CZ - 1.55, CZ + 2.05,
                          col, MAT_STAINLESS_SATIN, bevel_w=0.65, bevel_segs=2)
        apply_boolean_cut(body, cut_fl, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_STAINLESS_SATIN)

    apply_bevel(body, bev_w, segs=bev_s, angle_deg=26.0, clamp=True)

    def tag_357c(c, n, cur):
        if cur == MAT_BLUED_PVD:
            return MAT_BLUED_PVD
        if (abs(n.y) > 0.35 and abs(n.z) > 0.35) or (c.x > 17.5 and n.x > 0.35):
            return MAT_STAINLESS_POL
        return MAT_STAINLESS_SATIN
    tag_faces_by_fn(body, tag_357c)
    set_meta(body, smooth_deg=34.0, uv_scale=1.15, cage=0.40, depth=1.60)
    body["part_group"] = "dw357c"

    # 3) Recessed Dark-Blued PVD Crown Insert
    crown = make_tube_x(
        "DW357C_03_PVDCrown",
        [(16.50, 6.12), (18.70, 6.12), (19.38, 5.65)],
        [(16.50, 4.65), (18.10, 4.65), (19.38, 5.20)],
        CY, CZ, segs_c, col, MAT_BLUED_PVD,
    )
    set_meta(crown, smooth_deg=30.0, uv_scale=1.20, cage=0.28, depth=0.95)
    crown["part_group"] = "dw357c"


def build_dw357w(col, high=True):
    """DW-357W — Match Target Wrap-Around Muzzle Counterweight Sleeve (X = -40.00 .. +11.70 mm).
    EXACT conformal wrap around measured DW715 shroud (`Y_ue ∈ [-7.49, +7.63]`, `Z ∈ [-17.07, +14.44]`):
      - Open top U-channel (`Z_top = +10.25 mm`, channel open above `Z = +7.0 mm` at `Y ∈ [-3.9, +3.9]`)
        -> 100% ZERO overlap with ventilated top rib & black ramped front sight (`Z ∈ [+14.39, +19.56]`)!
      - Brushed stainless side clamp cheeks (`Z ∈ [-7.80, +10.25]`) with twin recessed Torx T15 cross-bolts!
      - Thickened dark-blued tungsten/steel lower counterweight belly (`Z ∈ [-22.10, -7.80]`) with longitudinal CNC flutes!
    """
    segs_c = 44 if high else 28
    bev_w  = 0.42 if high else 0.28
    bev_s  = 3 if high else 2

    # 1) UPPER BRUSHED STAINLESS CLAMP SLEEVE (X = -40.00 .. +11.70 mm, Z ∈ [-8.20, +10.25] mm)
    # Outer width: 19.30 mm (`Y ∈ [CY-9.65, CY+9.65]`), cleanly framing the 15.13 mm DW715 shroud with 2.08 mm wall cheeks!
    prof_up = chamfered_rect_yz(CY, 1.025, 9.65, 9.225, c_top=2.20, c_bot=0.80)  # Z in [-8.20, +10.25]
    prof_up_r = chamfered_rect_yz(CY, 1.025, 9.05, 8.75, c_top=2.05, c_bot=0.70)
    prof_up_f = chamfered_rect_yz(CY, 1.025, 9.05, 8.75, c_top=2.10, c_bot=0.70)
    upper = make_loft_x(
        "DW357W_01_StainlessSleeve",
        [
            (-40.00, prof_up_r),
            (-38.40, prof_up),
            ( 10.10, prof_up),
            ( 11.70, prof_up_f),
        ],
        col, MAT_STAINLESS_SATIN,
    )

    # Carve exact inner shroud pocket from X = -41.0 to X = -0.20 mm!
    # DW715 shroud near muzzle is Y_bl ∈ [-7.63, +7.49] (= CY ± 7.56 mm) -> cut pocket CY ± 7.66 mm (+0.10 mm conformal fit!)
    cut_shroud = make_box("_tmp_shroud", -41.5, -0.20, CY - 7.66, CY + 7.66, -12.0, 14.0, col, MAT_BLUED_PVD)
    apply_boolean_cut(upper, cut_shroud, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_BLUED_PVD)

    # Carve OPEN TOP U-CHANNEL across the forward bridge too (X = -41.5 .. +4.2 mm, Y ∈ [CY-3.85, CY+3.85], Z > +6.2 mm)
    cut_uchan = make_box("_tmp_uch", -41.5, 4.20, CY - 3.90, CY + 3.90, 6.20, 14.5, col, MAT_STAINLESS_SATIN, bevel_w=0.60, bevel_segs=2)
    apply_boolean_cut(upper, cut_uchan, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_STAINLESS_SATIN)

    # Through-bore & front PVD crown recess (X = -0.50 .. +12.20 mm, centered at CY, CZ)
    cut_bore = make_lathe_x("_tmp_wbore", [(-0.80, 5.75), (1.00, 5.75), (1.80, 4.85), (8.60, 4.85), (8.61, 6.45), (12.20, 6.55)],
                            CY, CZ, segs_c, col, MAT_BLUED_PVD)
    apply_boolean_cut(upper, cut_bore, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_BLUED_PVD)

    # Countersunk bolt bosses on BOTH flanks for twin Torx T15 cross-bolts (X = -28.0, -9.0 mm, Z = -2.2 mm)
    for side in (+1.0, -1.0):
        for bx in (-28.0, -9.0):
            cut_cb = make_cylinder_dir(
                f"_tmp_cb_{side}_{bx}",
                (bx, CY + side * 7.80, -2.20),
                (bx, CY + side * 12.0, -2.20),
                2.55, 20 if high else 12, col, MAT_BLUED_PVD,
            )
            apply_boolean_cut(upper, cut_cb, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_BLUED_PVD)

    apply_bevel(upper, bev_w, segs=bev_s, angle_deg=26.0, clamp=True)

    def tag_357w_up(c, n, cur):
        if cur == MAT_BLUED_PVD:
            return MAT_BLUED_PVD
        if (abs(n.y) > 0.35 and abs(n.z) > 0.35 and c.z > 7.5) or (c.x > 10.1 and n.x > 0.35):
            return MAT_STAINLESS_POL
        return MAT_STAINLESS_SATIN
    tag_faces_by_fn(upper, tag_357w_up)
    set_meta(upper, smooth_deg=34.0, uv_scale=1.15, cage=0.45, depth=1.80)
    upper["part_group"] = "dw357w"

    # 2) THICKENED DARK-BLUED TUNGSTEN LOWER COUNTERWEIGHT BELLY (X = -40.00 .. +11.70 mm, Z ∈ [-22.00, -7.80] mm)
    # Wraps seamlessly under the DW715 full-underlug (`Z_min = -17.07 mm`) with +4.93 mm solid tungsten counterweight keel!
    prof_wt   = chamfered_rect_yz(CY, -14.90, 9.15, 7.10, c_top=0.40, c_bot=2.40)   # Z in [-22.00, -7.80]
    prof_wt_e = chamfered_rect_yz(CY, -14.60, 8.45, 6.50, c_top=0.40, c_bot=2.20)
    weight = make_loft_x(
        "DW357W_02_TungstenBelly",
        [
            (-40.00, prof_wt_e),
            (-38.00, prof_wt),
            (  9.70, prof_wt),
            ( 11.70, prof_wt_e),
        ],
        col, MAT_TUNGSTEN_WEIGHT,
    )
    # Inner underlug clearance cradle (DW715 underlug at Z ∈ [-17.07, -7.8] has width <= 7.6 mm, tapers to 3.7 mm!)
    cut_lug = make_loft_x(
        "_tmp_wlug",
        [
            (-41.0, chamfered_rect_yz(CY, -12.40, 7.66, 4.75, c_top=0.10, c_bot=3.40)),
            ( -0.2, chamfered_rect_yz(CY, -12.40, 7.66, 4.75, c_top=0.10, c_bot=3.40)),
        ],
        col, MAT_CAVITY_DEEP,
    )
    apply_boolean_cut(weight, cut_lug, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CAVITY_DEEP)

    # Pure longitudinal CNC lightening flutes on BOTH sides & underside of the tungsten belly (per engineering note!)
    for side in (+1.0, -1.0):
        y0, y1 = (CY + 8.15, CY + 12.0) if side > 0 else (CY - 12.0, CY - 8.15)
        cut_sf = make_box(f"_tmp_wsf_{side}", -34.5, 6.5, y0, y1, -17.20, -12.60,
                          col, MAT_BLUED_PVD, bevel_w=0.65, bevel_segs=2)
        apply_boolean_cut(weight, cut_sf, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_BLUED_PVD)
    # Two clean longitudinal underside weight flutes
    for fy in (-3.2, +3.2):
        cut_bf = make_box(f"_tmp_wbf_{fy}", -34.5, 6.5, CY + fy - 1.05, CY + fy + 1.05, -24.0, -20.85,
                          col, MAT_BLUED_PVD, bevel_w=0.40, bevel_segs=2)
        apply_boolean_cut(weight, cut_bf, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_BLUED_PVD)

    apply_bevel(weight, bev_w, segs=bev_s, angle_deg=26.0, clamp=True)
    set_meta(weight, smooth_deg=34.0, uv_scale=1.15, cage=0.45, depth=1.80)
    weight["part_group"] = "dw357w"

    # 3) Recessed Dark-Blued PVD Muzzle Crown Insert on front of DW-357W
    crown = make_tube_x(
        "DW357W_03_PVDCrown",
        [(8.70, 6.32), (10.95, 6.32), (11.58, 5.85)],
        [(8.70, 4.65), (10.35, 4.65), (11.58, 5.25)],
        CY, CZ, segs_c, col, MAT_BLUED_PVD,
    )
    set_meta(crown, smooth_deg=30.0, uv_scale=1.20, cage=0.28, depth=0.95)
    crown["part_group"] = "dw357w"

    # 4) Twin Recessed Torx T15 Clamp Cross-Bolts on BOTH stainless cheeks (X = -28.0, -9.0 mm, Z = -2.20 mm)
    bidx = 0
    for side in (+1.0, -1.0):
        for bx in (-28.0, -9.0):
            bidx += 1
            bolt = make_hex_or_torx_bolt(
                f"DW357W_04_TorxBolt_{bidx:02d}",
                center=(bx, CY + side * 8.95, -2.20),
                outward_dir=(0.0, side, 0.0),
                head_r=2.42, head_h=1.35, socket_r=1.22, socket_d=0.95,
                col=col, mat_head=MAT_HARDWARE_DARK, mat_cavity=MAT_CAVITY_DEEP,
                high=high, torx=True,
            )
            set_meta(bolt, smooth_deg=30.0, uv_scale=0.85, cage=0.30, depth=1.00)
            bolt["part_group"] = "dw357w"


def main():
    t0 = time.time()
    reset_scene()
    col_ref  = ensure_col("RefHost_DW715")
    col_high = ensure_col("HighPoly")
    col_low  = ensure_col("LowPoly")

    import_truth_ref_to_col(TRUTH_DIR / "host_ue_dan_wesson715.bin", "Host_DW715", col_ref)
    for k in ("dw357b", "dw357c", "dw357w"):
        import_truth_ref_to_col(TRUTH_DIR / f"old_{k}.bin", f"Old_{k.upper()}_Ref", col_ref)

    for col, is_hi in ((col_high, True), (col_low, False)):
        build_dw357b(col, high=is_hi)
        build_dw357c(col, high=is_hi)
        build_dw357w(col, high=is_hi)

    export_collection_to_npz_weighted(col_high, W_DIR / "high.npz", W_DIR / "high_meta.json", apply_weighted=True)
    export_collection_to_npz_weighted(col_low,  W_DIR / "low.npz",  W_DIR / "low_meta.json",  apply_weighted=True)

    reps = {}
    for key, pfx, tip in (("dw357b", "DW357B_", 34.00), ("dw357c", "DW357C_", 19.50), ("dw357w", "DW357W_", 11.70)):
        reps[key] = validate_fit_against_host(
            W_DIR / "low.npz", TRUTH_DIR / "host_ue_dan_wesson715.bin",
            label=key.upper(),
            sight_slot_substr="Hero_Sights",
            expected_x_max_mm=tip,
            name_prefix=pfx,
        )
    (W_DIR / "fit_report.json").write_text(json.dumps(reps, indent=2), encoding="utf-8")

    blend_path = M_DIR / "DW715_MuzzleFamily_HiLo_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"DW715_FAMILY_BUILD_DONE in {time.time()-t0:.1f}s -> {blend_path}", flush=True)


if __name__ == "__main__":
    main()
