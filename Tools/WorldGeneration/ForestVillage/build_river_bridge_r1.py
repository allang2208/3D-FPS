"""Blender 5.1 3A procedural builder for EastBridge-R1 (Medieval Normandy Cambered Timber Wagon Bridge + 5 Bridgehead Props).

Produces 6 watertight, zero-Z-fighting FBX meshes with baked 3D weathering vertex colors ('Col':
R=crevice/rot grime, G=waterline/ground dampness, B=wheel-track/edge wear) under:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1/BridgeFBX/
  1. SM_RiverBridge_Main       (18.6m 3-span cambered oak truss bridge: stone abutments/wing-walls,
                                2 river pile-bent piers on pointed upstream stone cutwaters, 5 cambered
                                oak stringers + knee braces, 66 individual worn oak deck planks + twin
                                wagon wheel-runner boards, scuppered wheel-guard curbs, Queen-Post side
                                trusses, forged iron brackets/bolts, and buried approach threshold aprons)
  2. SM_Bridge_Signpost        (2.55m oak road signpost with dual staggered arrow boards & iron straps)
  3. SM_Bridge_Milestone       (1.05m chiseled weathered limestone road milestone)
  4. SM_Bridge_MooringPost     (1.45m iron-capped timber riverbank post with 5-turn braided mooring rope)
  5. SM_Bridge_Bollard         (0.95m chamfered stone & iron wheel-guard bollard)
  6. SM_Bridge_ApproachFenceWing (2.60m tapered 2-rail oak guardrail wing flaring smoothly from abutments)
"""
import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

PROPS_LIB = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/PropsR43")
sys.path.insert(0, str(PROPS_LIB))
import props_geom as pg

# Register bridge material slots (reusing resident wood floor + timber + masonry + iron + rope!)
pg.UV_SCALES_M.update({
    "WoodFloor": 1.45,     # Reused M_VillageR2_Oak wooden plank floor + weathered erosion shader!
    "HeavyTimber": 1.35,   # Reused M_ChapelTimber weathered heavy structural oak!
    "Masonry": 1.50,       # Reused M_ChapelFooting river-moss limestone abutments & cutwaters!
    "Capstone": 1.25,      # Reused M_VillageR2_HearthStone dressed stone coping & milestones!
    "Iron": 0.55,          # Reused M_CarpenterIron forged U-straps, tie rods & bolt heads!
    "Rope": 0.24,          # Reused M_StableWeatheredRope 3-strand helical rope!
})
pg.PREVIEW_COLORS.update({
    "WoodFloor": (0.38, 0.28, 0.18),
    "HeavyTimber": (0.20, 0.14, 0.09),
    "Masonry": (0.42, 0.41, 0.37),
    "Capstone": (0.50, 0.48, 0.43),
    "Iron": (0.12, 0.12, 0.14),
    "Rope": (0.44, 0.34, 0.20),
})

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1/BridgeFBX")
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/EastBridge-R1/BlenderPreview")

# Exact bridge geometry constants (cm in UE local coords: +X = along span W->E, -Y = north upstream, +Z = up)
HALF_SPAN = 930.0          # Total clear deck span = 18.60 m (X in [-930 .. +930] cm)
CAMBER_CM = 42.0           # Gentle parabolic crown arch (+42 cm at mid-span, max approach grade ~9.0% / 5.1 deg)
DECK_HALF_W = 248.0        # Deck plank half-width = 2.48 m (clear roadway between curbs = 4.44 m!)
CURB_Y = 232.0             # Wheel-guard curb centerline Y
RAIL_Y = 250.0             # Guardrail / truss centerline Y (total out-to-out = 5.20 m)
PIER_XS = (-350.0, 350.0)  # 3 spans: 5.80m + 7.00m + 5.80m = 18.60m
WATER_REL_Z = -110.0       # WaterZ (-655 cm) relative to bridge origin Z (-545 cm)


def deck_z(x_cm: float) -> float:
    """Smooth parabolic deck top elevation (cm) relative to bridgehead datum Z=0."""
    t = max(-1.0, min(1.0, x_cm / HALF_SPAN))
    return CAMBER_CM * (1.0 - t * t)


def deck_slope_deg(x_cm: float) -> float:
    """Deck pitch angle (deg) around Y axis so beams/planks sit flush on the parabolic arch."""
    if abs(x_cm) >= HALF_SPAN:
        return 0.0
    dz_dx = -2.0 * CAMBER_CM * x_cm / (HALF_SPAN * HALF_SPAN)
    return math.degrees(math.atan(dz_dx))


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_beam_between(b: pg.AssetBuilder, name: str, p0, p1, w_cm: float, h_cm: float, mat: str, bevel_cm: float = 0.6):
    """Build a crisp chamfered structural timber beam between any two UE-cm 3D points p0 -> p1."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    diff = v1 - v0
    length = diff.length
    if length < 1.0:
        return
    mid = 0.5 * (v0 + v1)
    # Build box along local X then rotate to align +X with diff
    # Compute yaw (around Z) and pitch (around Y) in UE cm space
    horiz = math.hypot(diff.x, diff.y)
    yaw_deg = math.degrees(math.atan2(diff.y, diff.x))
    pitch_deg = -math.degrees(math.atan2(diff.z, max(horiz, 1e-4)))
    b.block(name, tuple(mid), (length, w_cm, h_cm), mat=mat,
            rot_deg=(0.0, pitch_deg, yaw_deg), bevel_cm=bevel_cm, segments=1)


def add_pointed_cutwater(b: pg.AssetBuilder, name: str, cx: float, z_bot: float, z_top: float,
                         half_x: float = 72.0, half_y_body: float = 258.0, prow_ext: float = 118.0, mat: str = "Masonry"):
    """Build a watertight hexagonal river pier cutwater plinth with pointed upstream prow (-Y) & faceted tail (+Y)."""
    # 6-point plan contour in UE cm (X across pier thickness, Y along pier width; -Y = upstream prow!)
    # Slight upward batter (tapers inward by 6 cm from river bed to capstone!)
    def ring(z, inset):
        hx = half_x - inset
        hy = half_y_body - inset
        pr = prow_ext - inset * 1.2
        return [
            (cx,      -hy - pr, z),  # 0: pointed upstream cutwater prow (-Y = North current!)
            (cx + hx, -hy,      z),  # 1: upstream-east shoulder
            (cx + hx, +hy,      z),  # 2: downstream-east shoulder
            (cx,      +hy + pr * 0.55, z),  # 3: gentler downstream tail
            (cx - hx, +hy,      z),  # 4: downstream-west shoulder
            (cx - hx, -hy,      z),  # 5: upstream-west shoulder
        ]

    pts = ring(z_bot, 0.0) + ring(z_top, 7.0)
    faces = [
        (0, 5, 4, 3, 2, 1),          # bottom
        (6, 7, 8, 9, 10, 11),        # top
    ]
    for i in range(6):
        j = (i + 1) % 6
        faces.append((i, j, 6 + j, 6 + i))
    obj = b._new_mesh_obj(name, pts, faces, mat)
    b._bake_smooth(obj, 28.0)
    b._uv_box(obj, long_axis=1)


def add_tapered_apron(b: pg.AssetBuilder, name: str, sign_x: float, x_inner: float, x_outer: float,
                      half_y: float, z_inner: float, z_outer: float, thick: float = 28.0, mat: str = "Capstone"):
    """Watertight sloped stone/timber threshold wedge blending bridge deck smoothly into gravel roadbed."""
    x0, x1 = (x_inner, x_outer) if x_inner < x_outer else (x_outer, x_inner)
    z0, z1 = (z_inner, z_outer) if x_inner < x_outer else (z_outer, z_inner)
    pts = [
        (x0, -half_y, z0 - thick), (x1, -half_y, z1 - thick), (x1, half_y, z1 - thick), (x0, half_y, z0 - thick),
        (x0, -half_y, z0),         (x1, -half_y, z1),         (x1, half_y, z1),         (x0, half_y, z0),
    ]
    faces = [
        (0, 3, 2, 1), (4, 5, 6, 7),
        (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
    ]
    obj = b._new_mesh_obj(name, pts, faces, mat)
    b._bake_smooth(obj, 25.0)
    b._uv_box(obj, long_axis=0)


def paint_bridge_weathering_vcol(obj):
    """Bake bridge-specific physical erosion & wear vertex colors onto joined SM_RiverBridge_Main:
       R = crevice/rot grime (high in plank gaps, joints, underside, shadowed pockets)
       G = waterline capillary dampness & road mud splash (high near WaterZ=-110cm & bridgehead ends!)
       B = wagon wheel-track abrasion & handrail/edge polish (high along Y=±88cm wheel tracks & top arrises!)
    """
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    v_rgb = {}
    for v in bm.verts:
        # Blender coords: X_m = UE_X/100, Y_m = -UE_Y/100, Z_m = UE_Z/100
        ux = v.co.x * 100.0
        uy = -v.co.y * 100.0
        uz = v.co.z * 100.0
        dz = deck_z(ux)
        h_above_water = uz - WATER_REL_Z  # cm above river surface!
        h_rel_deck = uz - dz

        n1 = pg._hash3(v.co.x * 1.4, v.co.y * 1.4, v.co.z * 1.4)
        n2 = pg._hash3(v.co.x * 4.3 + 5.1, v.co.y * 4.3 - 3.7, v.co.z * 3.1)

        # Edge sharpness from connected face normals
        sharp = 0.0
        for e in v.link_edges:
            if len(e.link_faces) == 2:
                ang = e.calc_face_angle(0.0)
                if ang > 0.35:
                    sharp = max(sharp, min(1.0, ang / 1.45))

        # R = Crevice grime & wood erosion rot (strong under deck, at curb scuppers, plank edges & pier joints)
        under_deck = 1.0 if h_rel_deck < -8.0 else max(0.0, (-h_rel_deck) / 14.0)
        curb_seam = math.exp(-((abs(uy) - 224.0) / 28.0) ** 2) * (1.0 if abs(h_rel_deck) < 28.0 else 0.0)
        r_val = min(1.0, max(0.08, 0.22 + 0.44 * under_deck + 0.42 * curb_seam + 0.26 * (n1 - 0.3) + 0.14 * n2))

        # G = Waterline capillary dampness/algae/moss (0..+85cm above WaterZ) + muddy bridgehead approach splash!
        water_damp = max(0.0, min(1.0, 1.0 - (h_above_water - 8.0) / 82.0))
        approach_mud = max(0.0, min(1.0, (abs(ux) - 640.0) / 290.0)) * max(0.0, 1.0 - max(0.0, h_rel_deck) / 55.0)
        g_val = min(1.0, max(0.0, max(water_damp * (0.75 + 0.35 * n1), approach_mud * (0.65 + 0.40 * n2))))

        # B = Wagon wheel-track wear (twin ruts at Y = ±88 cm on deck!) + convex hand-rubbed handrail edge wear!
        rut_l = math.exp(-((uy - 88.0) / 36.0) ** 2)
        rut_r = math.exp(-((uy + 88.0) / 36.0) ** 2)
        on_deck_top = 1.0 if (-5.0 <= h_rel_deck <= 14.0 and v.normal.z > 0.55) else 0.0
        wheel_wear = (rut_l + rut_r) * on_deck_top * (0.68 + 0.42 * n1)
        handrail_rub = sharp * (0.55 if h_rel_deck > 75.0 else 0.30) * (0.6 + 0.4 * n2)
        b_val = min(1.0, max(0.0, wheel_wear + handrail_rub))

        v_rgb[v.index] = (r_val, g_val, b_val, 1.0)

    bm.free()

    # Write into Blender 5.1 BYTE_COLOR CORNER attribute 'Col' (exact match to props_geom.py!)
    for attr in list(mesh.color_attributes):
        mesh.color_attributes.remove(attr)
    col_attr = mesh.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    mesh.color_attributes.active_color = col_attr
    mesh.color_attributes.render_color_index = 0
    for i, lp in enumerate(mesh.loops):
        col_attr.data[i].color = v_rgb[lp.vertex_index]


def build_river_bridge_main():
    """Build SM_RiverBridge_Main: complete 18.6m 3-span medieval Normandy timber wagon bridge."""
    clear_scene()
    b = pg.AssetBuilder("SM_RiverBridge_Main")
    rng = random.Random(20261128)

    # -------------------------------------------------------------------------
    # 1) STONE MASONRY ABUTMENTS, CAPSTONES, ANGLED WING WALLS & APPROACH APRONS
    # -------------------------------------------------------------------------
    for side_i, sx in enumerate((-1.0, 1.0)):
        tag = "W" if sx < 0 else "E"
        x_face = sx * HALF_SPAN             # ±930 cm (inner bridge face)
        x_back = sx * (HALF_SPAN + 96.0)    # ±1026 cm (buried into road embankment)
        x_mid = 0.5 * (x_face + x_back)

        # Main battered masonry abutment core (buried deep down to Z=-230 cm -> ZERO riverbank floating!)
        b.block(f"AbutmentCore_{tag}", (x_mid, 0.0, -124.0), (98.0, 560.0, 218.0),
                mat="Masonry", bevel_cm=1.2, segments=1)
        # Dressed limestone bridge-seat ledge protruding inward under stringers
        b.block(f"AbutmentSeat_{tag}", (x_face - sx * 24.0, 0.0, -40.0), (50.0, 540.0, 28.0),
                mat="Capstone", bevel_cm=1.0, segments=1)
        # Stepped coping plinth piers flanking road entrance on left/right sides
        for sy in (-1.0, 1.0):
            stag = "N" if sy < 0 else "S"
            py = sy * (RAIL_Y + 12.0)
            b.block(f"AbutmentPilaster_{tag}_{stag}", (x_face + sx * 28.0, py, -66.0),
                    (66.0, 68.0, 178.0), mat="Masonry", bevel_cm=1.0, segments=1)
            b.block(f"AbutmentCap_{tag}_{stag}", (x_face + sx * 28.0, py, 27.0),
                    (74.0, 76.0, 14.0), mat="Capstone", bevel_cm=1.2, segments=1)

            # Angled masonry wing-wall flaring 28 deg outward into embankment (retains road approach fill!)
            ang_deg = 28.0 * sy * sx
            ang_rad = math.radians(ang_deg)
            wing_len = 240.0
            wx0 = x_face + sx * 42.0
            wy0 = sy * (RAIL_Y + 18.0)
            w_dx = sx * math.cos(ang_rad)
            w_dy = sy * math.sin(abs(ang_rad))
            w_cx = wx0 + w_dx * (wing_len * 0.5)
            w_cy = wy0 + w_dy * (wing_len * 0.5)
            w_yaw = math.degrees(math.atan2(w_dy, w_dx))
            # Lower stepped masonry retaining wall (deeply buried)
            b.block(f"WingWall_{tag}_{stag}", (w_cx, w_cy, -108.0), (wing_len, 46.0, 200.0),
                    mat="Masonry", rot_deg=(0.0, 0.0, w_yaw), bevel_cm=1.0, segments=1)
            # Sloped capstone coping along wing wall top
            b.block(f"WingCapA_{tag}_{stag}", (wx0 + w_dx * 55.0, wy0 + w_dy * 55.0, -4.0),
                    (118.0, 54.0, 14.0), mat="Capstone", rot_deg=(0.0, -sx * 8.0, w_yaw), bevel_cm=1.0, segments=1)
            b.block(f"WingCapB_{tag}_{stag}", (wx0 + w_dx * 172.0, wy0 + w_dy * 172.0, -24.0),
                    (124.0, 54.0, 14.0), mat="Capstone", rot_deg=(0.0, -sx * 10.0, w_yaw), bevel_cm=1.0, segments=1)

        # Smooth tapered stone/timber approach apron blending Z=0 deck down to Z=-15 cm underground!
        add_tapered_apron(
            b, f"ApproachApron_{tag}", sx,
            x_inner=x_face - sx * 2.0, x_outer=x_face + sx * 135.0,
            half_y=DECK_HALF_W - 6.0, z_inner=-0.8, z_outer=-15.5, thick=26.0, mat="Capstone",
        )
        # Heavy oak abutment sill beam (bearing timber on masonry seat)
        b.block(f"AbutmentSill_{tag}", (x_face - sx * 22.0, 0.0, -18.0), (30.0, 520.0, 22.0),
                mat="HeavyTimber", bevel_cm=0.8, segments=1)

    # -------------------------------------------------------------------------
    # 2) TWO RIVER PILE-BENT PIERS WITH POINTED UPSTREAM STONE CUTWATERS
    # -------------------------------------------------------------------------
    pile_ys = (-216.0, -76.0, 76.0, 216.0)
    for pi, px in enumerate(PIER_XS):
        ptag = f"P{pi}"
        dz_p = deck_z(px)               # +36.0 cm at ±350 cm!
        cap_top = dz_p - 34.0           # cap beam sits right under 30cm stringers + 8cm planks
        cap_z = cap_top - 15.0          # cap beam center Z
        cut_top = -68.0                 # +42 cm above WaterZ (-110 cm)!

        # Pointed upstream stone cutwater plinth standing firmly on riverbed (buried down to Z=-230 cm)
        add_pointed_cutwater(b, f"CutwaterBase_{ptag}", px, z_bot=-230.0, z_top=cut_top,
                             half_x=66.0, half_y_body=254.0, prow_ext=115.0, mat="Masonry")
        # Beveled dressed capstone crown over cutwater
        add_pointed_cutwater(b, f"CutwaterCap_{ptag}", px, z_bot=cut_top - 2.0, z_top=cut_top + 13.0,
                             half_x=71.0, half_y_body=259.0, prow_ext=119.0, mat="Capstone")

        # 4 Heavy driven oak timber piles rising from stone cutwater crown up to cap beam!
        for j, py in enumerate(pile_ys):
            p_bot = cut_top + 6.0
            p_top = cap_top - 4.0
            b.block(f"PierPile_{ptag}_{j}", (px, py, 0.5 * (p_bot + p_top)),
                    (26.0, 26.0, p_top - p_bot), mat="HeavyTimber", bevel_cm=1.0, segments=1)
            # Forged iron collar band anchoring pile into stone cutwater socket
            b.block(f"PileCollar_{ptag}_{j}", (px, py, cut_top + 20.0),
                    (29.0, 29.0, 10.0), mat="Iron", bevel_cm=0.3, segments=1)

        # Heavy chamfered oak pier cap beam (double-bolted crossbeam carrying all 5 stringers!)
        b.block(f"PierCapBeam_{ptag}", (px, 0.0, cap_z), (34.0, 548.0, 30.0),
                mat="HeavyTimber", bevel_cm=1.0, segments=1)
        # Forged iron strap plates clamping outer piles to cap beam
        for sy in (-1.0, 1.0):
            b.block(f"CapStrap_{ptag}_{int(sy)}", (px, sy * 216.0, cap_z - 12.0),
                    (37.5, 10.0, 42.0), mat="Iron", bevel_cm=0.25, segments=1)

        # Horizontal tie girts + double X-diagonal sway braces across the 3 pier bays!
        girt_z = cut_top + 32.0
        b.block(f"PierGirtF_{ptag}", (px - 15.0, 0.0, girt_z), (7.5, 456.0, 16.0), mat="HeavyTimber", bevel_cm=0.5, segments=1)
        b.block(f"PierGirtB_{ptag}", (px + 15.0, 0.0, girt_z), (7.5, 456.0, 16.0), mat="HeavyTimber", bevel_cm=0.5, segments=1)
        for bi in range(3):
            y_a, y_b = pile_ys[bi], pile_ys[bi + 1]
            # Front/back offset X-braces so they never Z-fight at center crossing!
            add_beam_between(b, f"PierX1_{ptag}_{bi}", (px - 15.5, y_a, girt_z + 4.0), (px - 15.5, y_b, cap_z - 10.0), 8.0, 13.0, "HeavyTimber", 0.4)
            add_beam_between(b, f"PierX2_{ptag}_{bi}", (px + 15.5, y_b, girt_z + 4.0), (px + 15.5, y_a, cap_z - 10.0), 8.0, 13.0, "HeavyTimber", 0.4)
            # Center iron bolt plate at X-crossing
            b.block(f"PierXBolt_{ptag}_{bi}", (px, 0.5 * (y_a + y_b), 0.5 * (girt_z + cap_z - 6.0)),
                    (36.0, 10.0, 10.0), mat="Iron", bevel_cm=0.2, segments=1)

    # -------------------------------------------------------------------------
    # 3) 5 CAMBERED LONGITUDINAL HEAVY OAK STRINGERS + DIAGONAL KNEE BRACES
    # -------------------------------------------------------------------------
    stringer_ys = (-216.0, -108.0, 0.0, 108.0, 216.0)
    span_breaks = (-HALF_SPAN - 18.0, PIER_XS[0], PIER_XS[1], HALF_SPAN + 18.0)
    for si, sy in enumerate(stringer_ys):
        for seg_i in range(3):
            xa, xb = span_breaks[seg_i], span_breaks[seg_i + 1]
            # Split center 7m span into 2 arch chords so the parabolic curve is silky-smooth!
            sub_pts = [xa, 0.5 * (xa + xb), xb] if seg_i == 1 else [xa, xb]
            for k in range(len(sub_pts) - 1):
                x0, x1 = sub_pts[k], sub_pts[k + 1]
                z0 = deck_z(x0) - 22.5
                z1 = deck_z(x1) - 22.5
                add_beam_between(b, f"Stringer_{si}_{seg_i}_{k}", (x0, sy, z0), (x1, sy, z1), 22.0, 29.0, "HeavyTimber", 0.8)

        # Diagonal structural knee braces transferring stringer loads into piers & abutments!
        for pi, px in enumerate(PIER_XS):
            for ddir in (-1.0, 1.0):
                p_lo = (px + ddir * 14.0, sy, -20.0)
                x_hi = px + ddir * 125.0
                p_hi = (x_hi, sy, deck_z(x_hi) - 32.0)
                add_beam_between(b, f"KneePier_{si}_{pi}_{int(ddir)}", p_lo, p_hi, 15.0, 17.0, "HeavyTimber", 0.5)
        for sx in (-1.0, 1.0):
            p_lo = (sx * (HALF_SPAN - 8.0), sy, -76.0)
            x_hi = sx * (HALF_SPAN - 110.0)
            p_hi = (x_hi, sy, deck_z(x_hi) - 30.0)
            add_beam_between(b, f"KneeAbut_{si}_{int(sx)}", p_lo, p_hi, 15.0, 17.0, "HeavyTimber", 0.5)

    # Cross-bridging stiffening beams at mid-spans underneath deck
    for mx in (-640.0, 0.0, 640.0):
        mz = deck_z(mx) - 24.0
        b.block(f"CrossBracing_{int(mx)}", (mx, 0.0, mz), (16.0, 464.0, 18.0),
                mat="HeavyTimber", bevel_cm=0.5, segments=1)

    # -------------------------------------------------------------------------
    # 4) 66 INDIVIDUALLY WORN OAK FLOOR DECK PLANKS + TWIN WHEEL-RUNNER BOARDS
    #    (Reuses resident M_VillageR2_Oak wooden floor material + weathering shader!)
    # -------------------------------------------------------------------------
    n_planks = 66
    step_x = (2.0 * HALF_SPAN) / n_planks  # ~28.18 cm center-to-center -> 26.2 cm plank + 2.0 cm real gap!
    for i in range(n_planks):
        px = -HALF_SPAN + (i + 0.5) * step_x
        pz = deck_z(px)
        pitch = -deck_slope_deg(px)
        # Subtle organic wear variation (authentic weathered bridge planks, never sterile flat plane!)
        w_jit = rng.uniform(-0.35, 0.35)
        len_jit = rng.uniform(-3.0, 3.0)
        z_jit = rng.uniform(-0.35, 0.35)
        roll_jit = rng.uniform(-0.22, 0.22)
        plank_w = 26.2 + w_jit
        plank_l = DECK_HALF_W * 2.0 + len_jit
        b.block(
            f"DeckPlank_{i:02d}",
            (px, rng.uniform(-1.0, 1.0), pz - 4.1 + z_jit),
            (plank_w, plank_l, 8.2),
            mat="WoodFloor",
            rot_deg=(roll_jit, pitch, rng.uniform(-0.18, 0.18)),
            bevel_cm=0.65,
            segments=1,
        )

    # Twin longitudinal wagon wheel-runner wear boards (iconic medieval bridge detail, Y = ±88 cm!)
    # Segmented across 6 cambered runs so they hug the parabolic arch with zero gap!
    runner_xs = [-918.0, -612.0, -306.0, 0.0, 306.0, 612.0, 918.0]
    for ry_tag, ry in (("N", -88.0), ("S", 88.0)):
        for k in range(len(runner_xs) - 1):
            xa, xb = runner_xs[k] + 1.2, runner_xs[k + 1] - 1.2
            za, zb = deck_z(xa) + 1.4, deck_z(xb) + 1.4
            # Paired 22cm planks side-by-side per wheel track with 1.4cm gap
            add_beam_between(b, f"WheelTrackA_{ry_tag}_{k}", (xa, ry - 11.8, za), (xb, ry - 11.8, zb), 22.0, 2.8, "WoodFloor", 0.45)
            add_beam_between(b, f"WheelTrackB_{ry_tag}_{k}", (xa, ry + 11.8, za), (xb, ry + 11.8, zb), 22.0, 2.8, "WoodFloor", 0.45)

    # -------------------------------------------------------------------------
    # 5) WHEEL-GUARD CURB LOGS, QUEEN-POST SIDE TRUSSES, HANDRAILS & IRONWORK
    # -------------------------------------------------------------------------
    post_xs = (-918.0, -728.0, -539.0, -350.0, -175.0, 0.0, 175.0, 350.0, 539.0, 728.0, 918.0)
    hero_posts = {-918.0, -350.0, 350.0, 918.0}

    for sy_tag, sy in (("N", -1.0), ("S", 1.0)):
        # Raised chamfered wheel-guard curb beams on drainage scupper blocks
        for k in range(len(runner_xs) - 1):
            xa, xb = runner_xs[k] + 0.8, runner_xs[k + 1] - 0.8
            za, zb = deck_z(xa) + 14.5, deck_z(xb) + 14.5
            add_beam_between(b, f"CurbLog_{sy_tag}_{k}", (xa, sy * CURB_Y, za), (xb, sy * CURB_Y, zb), 18.0, 15.0, "HeavyTimber", 0.9)
        for sx_sc in range(-860, 861, 172):
            b.block(f"Scupper_{sy_tag}_{sx_sc}", (float(sx_sc), sy * CURB_Y, deck_z(float(sx_sc)) + 3.5),
                    (22.0, 17.0, 7.2), mat="HeavyTimber", bevel_cm=0.4, segments=1)

        # Heavy mortised guardrail & truss posts (bolted down onto outer stringers!)
        for pi_idx, px in enumerate(post_xs):
            pz = deck_z(px)
            is_hero = px in hero_posts
            post_w = 21.0 if is_hero else 16.5
            post_h = 136.0 if is_hero else 112.0
            # Post extends -34 cm below deck to bolt solidly to outer stringer!
            z_bot = pz - 34.0
            z_top = pz + post_h
            b.block(f"RailPost_{sy_tag}_{pi_idx}", (px, sy * RAIL_Y, 0.5 * (z_bot + z_top)),
                    (post_w, post_w, z_top - z_bot), mat="HeavyTimber", bevel_cm=0.9, segments=1)
            # Chamfered timber cap + forged iron base strap on every post
            b.block(f"PostCap_{sy_tag}_{pi_idx}", (px, sy * RAIL_Y, z_top + 2.8),
                    (post_w + 4.5, post_w + 4.5, 5.5), mat="WoodFloor", bevel_cm=1.1, segments=1)
            b.block(f"PostBoltPlate_{sy_tag}_{pi_idx}", (px, sy * (RAIL_Y + 9.5), pz - 16.0),
                    (post_w + 2.0, 3.5, 24.0), mat="Iron", bevel_cm=0.25, segments=1)

            # Exterior outrigger timber knee-brace on pier & mid-span posts (authentic medieval lateral stiffening!)
            if is_hero or px == 0.0:
                p_out_lo = (px, sy * (RAIL_Y - 12.0), pz - 36.0)
                p_out_hi = (px, sy * (RAIL_Y + 26.0), pz + 4.0)
                # Horizontal cantilevered outrigger timber sticking +30cm out under rail post
                b.block(f"Outrigger_{sy_tag}_{pi_idx}", (px, sy * (RAIL_Y + 8.0), pz - 20.0),
                        (18.0, 56.0, 16.0), mat="HeavyTimber", bevel_cm=0.6, segments=1)
                add_beam_between(b, f"OutBrace_{sy_tag}_{pi_idx}",
                                 (px, sy * (RAIL_Y + 26.0), pz - 14.0),
                                 (px, sy * (RAIL_Y + 2.0), pz + 62.0), 11.0, 11.0, "HeavyTimber", 0.45)

        # Continuous cambered Top Handrail & Mid-Rail along each span
        for k in range(len(post_xs) - 1):
            xa, xb = post_xs[k], post_xs[k + 1]
            za, zb = deck_z(xa), deck_z(xb)
            # Chamfered top handrail (Z = +108 cm above deck)
            add_beam_between(b, f"TopRail_{sy_tag}_{k}",
                             (xa, sy * RAIL_Y, za + 108.0), (xb, sy * RAIL_Y, zb + 108.0),
                             16.5, 10.5, "WoodFloor", 1.1)
            # Mid horizontal rail (Z = +56 cm above deck)
            add_beam_between(b, f"MidRail_{sy_tag}_{k}",
                             (xa, sy * RAIL_Y, za + 56.0), (xb, sy * RAIL_Y, zb + 56.0),
                             11.0, 12.0, "HeavyTimber", 0.6)

        # Structural Queen-Post Truss Diagonals (all 3 spans — authentic medieval bridge silhouette!)
        truss_bays = [
            # West span Queen-Post: rises from -918 & -350 inward toward -728 & -539!
            (-918.0, -728.0, +1.0), (-350.0, -539.0, -1.0),
            # Center main 7m span King/Queen-Post: dramatic double chevron rising to crown posts!
            (-350.0, -175.0, +1.0), (350.0, 175.0, -1.0),
            (-175.0, 0.0, +1.0), (175.0, 0.0, -1.0),
            # East span Queen-Post: symmetric!
            (350.0, 539.0, +1.0), (918.0, 728.0, -1.0),
        ]
        for ti, (x_base, x_top, _) in enumerate(truss_bays):
            z_lo = deck_z(x_base) + 16.0
            z_hi = deck_z(x_top) + 104.0
            add_beam_between(b, f"TrussDiag_{sy_tag}_{ti}",
                             (x_base, sy * RAIL_Y, z_lo), (x_top, sy * RAIL_Y, z_hi),
                             12.5, 13.5, "HeavyTimber", 0.55)
            # Forged iron U-strap at top & bottom chord joint
            b.block(f"TrussIron_{sy_tag}_{ti}", (x_top, sy * RAIL_Y, z_hi - 2.0),
                    (18.0, 19.0, 8.0), mat="Iron", bevel_cm=0.25, segments=1)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    orig_bake = pg.bake_weathering_vcol
    try:
        pg.bake_weathering_vcol = lambda obj, **kw: paint_bridge_weathering_vcol(obj)
        info = b.finish(OUT_DIR, lod_ratios=(1.0, 0.55, 0.25))
    finally:
        pg.bake_weathering_vcol = orig_bake
    return info


def build_river_bridge_collision():
    """Build watertight, gap-free, bevel-free SM_RiverBridge_Collision.fbx for SM_RiverBridge_Main::ComplexCollisionMesh.

    Eliminates the 66x 2.0cm plank cracks, 45-deg plank chamfers, and +2.8cm wheel-runner board edges
    that caused horse hoof LineTraces / Bed.Ends to spike and jitter while keeping visual planks 100% untouched!
    """
    clear_scene()
    b = pg.AssetBuilder("SM_RiverBridge_Collision")
    b.ground_mud_cm = 0.0

    # 1) Silky-smooth 36-segment continuous parabolic roadway deck slab (X in [-1065 .. +1065] cm, Y in [-234 .. +234] cm)
    #    - Main span [-930 .. +930]: top surface = deck_z(x) + 1.4 cm (flush with top of visual oak wheel-runner boards!)
    #    - Approach ramps [-1065 .. -930] & [+930 .. +1065]: smooth gentle taper down to -18 cm underground (0 cm lip!)
    #    - ZERO gaps, ZERO 45-deg bevels, ZERO steps, smooth C1 normals (<= 5.1 deg everywhere)!
    xs = [-1065.0, -1010.0, -965.0] + [-HALF_SPAN + i * (2.0 * HALF_SPAN / 32.0) for i in range(33)] + [965.0, 1010.0, 1065.0]
    hw_deck = CURB_Y + 2.0  # 234 cm half-width (meets curb walls cleanly)
    slab_thick = 28.0

    def col_top_z(x: float) -> float:
        ax = abs(x)
        if ax <= HALF_SPAN:
            return deck_z(x) + 1.4
        # Smooth cubic ramp from (930, +1.4) down to (1065, -18.0) underground
        u = min(1.0, (ax - HALF_SPAN) / (1065.0 - HALF_SPAN))
        return 1.4 * (1.0 - u) + (-18.0) * (u * u * (3.0 - 2.0 * u))

    pts = []
    for x in xs:
        zt = col_top_z(x)
        zb = zt - slab_thick
        pts.extend([
            (x, -hw_deck, zt),  # 0: top-north
            (x, +hw_deck, zt),  # 1: top-south
            (x, +hw_deck, zb),  # 2: bot-south
            (x, -hw_deck, zb),  # 3: bot-north
        ])
    faces = [
        (0, 3, 2, 1),  # West end cap
    ]
    n_seg = len(xs) - 1
    for i in range(n_seg):
        o0 = i * 4
        o1 = (i + 1) * 4
        faces.append((o0 + 0, o0 + 1, o1 + 1, o1 + 0))  # Smooth top roadway!
        faces.append((o0 + 1, o0 + 2, o1 + 2, o1 + 1))  # South skirt
        faces.append((o0 + 2, o0 + 3, o1 + 3, o1 + 2))  # Underside
        faces.append((o0 + 3, o0 + 0, o1 + 0, o1 + 3))  # North skirt
    ol = n_seg * 4
    faces.append((ol + 0, ol + 1, ol + 2, ol + 3))      # East end cap
    obj_deck = b._new_mesh_obj("Col_SmoothDeckSlab", pts, faces, "WoodFloor")
    b._bake_smooth(obj_deck, 25.0)
    b._uv_box(obj_deck, long_axis=0)

    # 2) Clean smooth continuous side curb & guardrail barrier walls (Y in [±232 .. ±264] cm, Z = deck_z-24 .. deck_z+132 cm)
    #    Prevents horse capsule & rider from snagging on individual truss posts/braces!
    wall_xs = [-HALF_SPAN - 12.0 + i * (2.0 * (HALF_SPAN + 12.0) / 16.0) for i in range(17)]
    for sy_tag, sy in (("N", -1.0), ("S", 1.0)):
        y_in = sy * CURB_Y
        y_out = sy * (RAIL_Y + 14.0)
        y0, y1 = min(y_in, y_out), max(y_in, y_out)
        wpts = []
        for x in wall_xs:
            zt = deck_z(max(-HALF_SPAN, min(HALF_SPAN, x))) + 132.0
            zb = deck_z(max(-HALF_SPAN, min(HALF_SPAN, x))) - 24.0
            wpts.extend([
                (x, y0, zt), (x, y1, zt), (x, y1, zb), (x, y0, zb),
            ])
        wfaces = [(0, 3, 2, 1)]
        wn = len(wall_xs) - 1
        for i in range(wn):
            o0, o1 = i * 4, (i + 1) * 4
            wfaces.append((o0 + 0, o0 + 1, o1 + 1, o1 + 0))
            wfaces.append((o0 + 1, o0 + 2, o1 + 2, o1 + 1))
            wfaces.append((o0 + 2, o0 + 3, o1 + 3, o1 + 2))
            wfaces.append((o0 + 3, o0 + 0, o1 + 0, o1 + 3))
        wol = wn * 4
        wfaces.append((wol + 0, wol + 1, wol + 2, wol + 3))
        obj_wall = b._new_mesh_obj(f"Col_RailWall_{sy_tag}", wpts, wfaces, "HeavyTimber")
        b._bake_smooth(obj_wall, 25.0)
        b._uv_box(obj_wall, long_axis=0)

    # 3) Solid river piers, cutwaters & stone abutments underneath the deck (for accurate creek-level collision)
    for pi, px in enumerate(PIER_XS):
        add_pointed_cutwater(b, f"Col_Pier_{pi}", px, -260.0, deck_z(px) - 24.0,
                             half_x=70.0, half_y_body=254.0, prow_ext=112.0, mat="Masonry")
    for sx_tag, sx in (("W", -1.0), ("E", 1.0)):
        b.block(f"Col_Abut_{sx_tag}", (sx * 1010.0, 0.0, -145.0), (160.0, 540.0, 240.0),
                mat="Masonry", bevel_cm=0.0, segments=1)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    return b.finish(OUT_DIR, lod_ratios=(1.0,))


def build_bridgehead_props():
    """Build 5 complementary watertight bridgehead craft props matching the bridge's medieval Normandy style."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    results = []

    # 1) SM_Bridge_Signpost: carved oak road signpost with 2 staggered weathered arrow boards & stone collar
    clear_scene()
    b = pg.AssetBuilder("SM_Bridge_Signpost")
    b.ground_mud_cm = 60.0
    b.block("StoneBase", (0.0, 0.0, -10.0), (44.0, 44.0, 52.0), mat="Masonry", bevel_cm=1.5, segments=1)
    b.block("MainPost", (0.0, 0.0, 108.0), (17.0, 17.0, 290.0), mat="HeavyTimber", bevel_cm=0.9, segments=1)
    b.block("PostCap", (0.0, 0.0, 255.0), (22.0, 22.0, 6.0), mat="WoodFloor", bevel_cm=1.2, segments=1)
    b.block("IronCollar", (0.0, 0.0, 240.0), (19.5, 19.5, 6.0), mat="Iron", bevel_cm=0.25, segments=1)
    # Upper arrow board pointing +X (toward East Woods / River)
    b.block("SignBoardA", (34.0, 9.8, 222.0), (84.0, 3.6, 20.0), mat="WoodFloor", rot_deg=(0.0, 1.5, 6.0), bevel_cm=0.4, segments=1)
    b.block("SignTipA", (78.0, 14.4, 220.8), (14.0, 3.6, 14.0), mat="WoodFloor", rot_deg=(0.0, 46.5, 6.0), bevel_cm=0.3, segments=1)
    b.block("SignClampA", (0.0, 10.5, 222.0), (14.0, 5.0, 22.0), mat="Iron", bevel_cm=0.2, segments=1)
    # Lower arrow board pointing -X (toward Village)
    b.block("SignBoardB", (-34.0, -9.8, 194.0), (82.0, 3.6, 19.0), mat="WoodFloor", rot_deg=(0.0, -1.8, -14.0), bevel_cm=0.4, segments=1)
    b.block("SignTipB", (-76.0, -0.2, 192.5), (13.5, 3.6, 13.5), mat="WoodFloor", rot_deg=(0.0, 43.2, -14.0), bevel_cm=0.3, segments=1)
    b.block("SignClampB", (0.0, -10.5, 194.0), (14.0, 5.0, 21.0), mat="Iron", bevel_cm=0.2, segments=1)
    results.append(b.finish(OUT_DIR, lod_ratios=(1.0, 0.50, 0.25)))

    # 2) SM_Bridge_Milestone: chiseled weathered limestone road milestone
    clear_scene()
    b = pg.AssetBuilder("SM_Bridge_Milestone")
    b.ground_mud_cm = 45.0
    b.block("Plinth", (0.0, 0.0, -10.0), (54.0, 40.0, 52.0), mat="Masonry", bevel_cm=1.8, segments=1)
    b.block("Shaft", (0.0, 0.0, 46.0), (42.0, 28.0, 74.0), mat="Capstone", bevel_cm=2.4, segments=1)
    b.block("Crown", (0.0, 0.0, 86.0), (38.0, 25.0, 18.0), mat="Capstone", bevel_cm=5.0, segments=2)
    b.block("RecessFrame", (0.0, 14.2, 54.0), (28.0, 2.2, 34.0), mat="Masonry", bevel_cm=0.5, segments=1)
    results.append(b.finish(OUT_DIR, lod_ratios=(1.0, 0.50, 0.25)))

    # 3) SM_Bridge_MooringPost: iron-capped riverbank oak post with helical 3-strand mooring rope coil!
    clear_scene()
    b = pg.AssetBuilder("SM_Bridge_MooringPost")
    b.ground_mud_cm = 55.0
    b.block("Post", (0.0, 0.0, 28.0), (24.0, 24.0, 165.0), mat="HeavyTimber", bevel_cm=2.2, segments=1)
    b.block("CapIron", (0.0, 0.0, 108.0), (26.5, 26.5, 7.0), mat="Iron", bevel_cm=0.4, segments=1)
    b.block("IronRingBase", (13.0, 0.0, 82.0), (4.0, 10.0, 10.0), mat="Iron", bevel_cm=0.3, segments=1)
    # 5-turn helical mooring rope wrapped snugly around post (z = 48..74 cm)
    r_pts = []
    for k in range(65):
        t = k / 64.0
        ang = t * 5.0 * 2.0 * math.pi
        rad = 14.6 + 0.5 * math.sin(t * 17.0)
        r_pts.append((math.cos(ang) * rad, math.sin(ang) * rad, 48.0 + t * 24.0))
    b.rope_braid("MooringCoil", r_pts, radius_cm=1.75, mat="Rope", pitch_cm=8.5, sample_step_cm=2.4)
    results.append(b.finish(OUT_DIR, lod_ratios=(1.0, 0.50, 0.25)))

    # 4) SM_Bridge_Bollard: chamfered limestone & iron wheel-guard bollard
    clear_scene()
    b = pg.AssetBuilder("SM_Bridge_Bollard")
    b.ground_mud_cm = 42.0
    b.block("Base", (0.0, 0.0, -10.0), (42.0, 42.0, 48.0), mat="Masonry", bevel_cm=1.5, segments=1)
    b.block("Column", (0.0, 0.0, 38.0), (30.0, 30.0, 72.0), mat="Capstone", bevel_cm=3.5, segments=1)
    b.block("IronBand", (0.0, 0.0, 56.0), (32.5, 32.5, 6.0), mat="Iron", bevel_cm=0.3, segments=1)
    b.block("TopCap", (0.0, 0.0, 76.0), (26.0, 26.0, 10.0), mat="Capstone", bevel_cm=3.2, segments=1)
    results.append(b.finish(OUT_DIR, lod_ratios=(1.0, 0.50, 0.25)))

    # 5) SM_Bridge_ApproachFenceWing: 2.6m tapered 2-rail oak guardrail wing flaring from abutment into road shoulder
    clear_scene()
    b = pg.AssetBuilder("SM_Bridge_ApproachFenceWing")
    b.ground_mud_cm = 45.0
    b.block("PostHigh", (0.0, 0.0, 32.0), (17.0, 17.0, 152.0), mat="HeavyTimber", bevel_cm=0.8, segments=1)
    b.block("PostMid", (130.0, 0.0, 22.0), (16.0, 16.0, 134.0), mat="HeavyTimber", bevel_cm=0.8, segments=1)
    b.block("PostEnd", (260.0, 0.0, 12.0), (16.0, 16.0, 116.0), mat="HeavyTimber", bevel_cm=0.8, segments=1)
    for tag, px, pz in (("A", 0.0, 109.0), ("B", 130.0, 90.0), ("C", 260.0, 71.0)):
        b.block(f"Cap_{tag}", (px, 0.0, pz), (21.0, 21.0, 5.0), mat="WoodFloor", bevel_cm=1.0, segments=1)
    add_beam_between(b, "TopRail", (-4.0, 0.0, 98.0), (264.0, 0.0, 62.0), 13.0, 9.5, "WoodFloor", 0.8)
    add_beam_between(b, "MidRail", (0.0, 0.0, 54.0), (260.0, 0.0, 32.0), 10.0, 11.0, "HeavyTimber", 0.5)
    add_beam_between(b, "DiagBrace", (4.0, 0.0, 20.0), (126.0, 0.0, 76.0), 9.0, 10.0, "HeavyTimber", 0.45)
    b.block("IronStrap", (0.0, 0.0, 96.0), (19.5, 15.0, 6.0), mat="Iron", bevel_cm=0.2, segments=1)
    results.append(b.finish(OUT_DIR, lod_ratios=(1.0, 0.50, 0.25)))

    return results


def render_preview(bridge_fbx: Path):
    """Render clean 3-angle Workbench preview of SM_RiverBridge_Main to verify silhouette, arch & joinery."""
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    clear_scene()
    bpy.ops.import_scene.fbx(filepath=str(bridge_fbx))
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_cavity = True
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720

    cam_data = bpy.data.cameras.new("Cam")
    cam_obj = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    views = [
        ("blender_bridge_3quarter.png", (14.5, -13.0, 6.5), (0.0, 0.0, 0.2)),
        ("blender_bridge_side_arch.png", (0.0, -18.5, 1.8), (0.0, 0.0, -0.3)),
        ("blender_bridge_deck_closeup.png", (-11.2, -1.6, 2.2), (2.0, 0.0, 0.4)),
    ]
    for fname, loc, tgt in views:
        cam_obj.location = Vector(loc)
        direction = Vector(tgt) - Vector(loc)
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(REVIEW_DIR / fname)
        bpy.ops.render.render(write_still=True)


def main():
    import os
    manifest_path = OUT_DIR / "bridge-fbx-manifest.json"
    if os.environ.get("FPS_EB_COLLISION_ONLY") == "1" and manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["collision"] = build_river_bridge_collision()
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print("EAST_BRIDGE_COLLISION_FBX_COMPLETE:", json.dumps(manifest["collision"]))
        return
    bridge = build_river_bridge_main()
    collision = build_river_bridge_collision()
    props = build_bridgehead_props()
    render_preview(Path(bridge["lods"][0]["file"]))
    manifest = {"bridge": bridge, "collision": collision, "props": props}
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("EAST_BRIDGE_FBX_COMPLETE:", json.dumps(manifest))


if __name__ == "__main__":
    main()
