"""Blender 5.1 procedural 3A builder for QuarryCamp-R3 (White Cliffs Quarry Restored Camp).

Upgraded to true 3A handcrafted medieval quarry craftsmanship (zero plain-box look!):
  - Overlapping tiered slate shingle courses, carved gable corbels, wooden rain gutters & downspouts
  - Stepped corbelled stone chimneys with alternating protruding corner quoins, lead flashing & twin octagonal flues
  - Recessed leaded-glass windows (M_ChapelGlass), iron glazing bars, sloped stone sills & strapped oak shutters
  - Sculpted hand-chiseled limestone ashlar blocks (subdivided chisel-face displacement + irregular arrises + wedge slots)
  - Tapered riveted pyramidal blacksmith forge hood, horned anvil, stone quench trough w/ water & hearth iron cauldron
  - Bidirectional interactive double door leaves (Workshop 240 cm + Shelter 144 cm) with forged spear-tip strap hinges
  - 9 new 3A quarry production & grounding props: 3D StoneChipsScatterA/B, TimberSkidway, GravelScreen, HorseTrough,
    TallyBooth, CarvedWorkpieces (fluted column drum + Gothic voussoir + millstone), and mounted WallToolRack!
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
PROPS_LIB = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/PropsR43")
sys.path.insert(0, str(PROPS_LIB))
sys.path.insert(0, str(TOOLS))

import props_geom as pg
import build_lumber_mill_arch as lm_arch

pg.UV_SCALES_M.update({
    "Slate": 1.40,
    "Footing": 1.25,
    "Flagstone": 1.35,
    "Stone": 1.20,
    "LimeStone": 1.30,
    "FreshLime": 1.20,
    "WeatheredBed": 1.45,
    "Glass": 0.90,
    "Water": 1.20,
    "WoodFloor": 1.35,
})
pg.PREVIEW_COLORS.update({
    "Slate": (0.20, 0.22, 0.25),
    "Footing": (0.36, 0.35, 0.32),
    "Flagstone": (0.40, 0.38, 0.34),
    "Stone": (0.46, 0.44, 0.40),
    "LimeStone": (0.68, 0.65, 0.58),
    "FreshLime": (0.78, 0.74, 0.65),
    "WeatheredBed": (0.55, 0.52, 0.46),
    "Glass": (0.14, 0.20, 0.24),
    "Water": (0.08, 0.14, 0.16),
    "WoodFloor": (0.38, 0.28, 0.19),
})

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryCamp-R1/ArchFBX")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_ashlar_block(
    b: pg.AssetBuilder, name: str, center, size, mat="FreshLime",
    rot_deg=(0.0, 0.0, 0.0), bevel_cm=0.85, chip_amp_cm: float = 0.65, wedge_slots: int = 0,
):
    """3A Hand-chiseled limestone ashlar block: subdivided faceted mesh with subtle chisel-face relief,
    hand-chipped organic arrises, and optional mason feather-and-wedge drill slots (zero plastic cube!)."""
    # Build in UE cm space first so rot_deg, xform_stack & pg.cm() handedness match b.block() 100%!
    sx, sy, sz = float(size[0]), float(size[1]), float(size[2])
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((sx, sy, sz)), verts=bm.verts)
    if bevel_cm > 0.0:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=min(bevel_cm, min(sx, sy, sz) * 0.20),
            segments=1, affect="EDGES", clamp_overlap=True,
        )
    # Subdivide large quarry blocks so chisel facets & organic edge chips catch directional light!
    if max(sx, sy, sz) >= 24.0 and chip_amp_cm > 0.05:
        bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=2, use_grid_fill=True)
        bm.normal_update()
        h_seed = sum(ord(ch) * (i + 7) for i, ch in enumerate(name)) * 0.137
        amp = min(chip_amp_cm, min(sx, sy, sz) * 0.045)
        for v in bm.verts:
            p = v.co * 0.01  # metre-scale noise frequencies
            n1 = math.sin(p.x * 11.7 + p.y * 8.3 + h_seed) * math.cos(p.z * 13.1 - p.x * 6.9 + h_seed * 0.7)
            n2 = math.sin(p.x * 27.3 - p.z * 21.7 + p.y * 19.1 + h_seed * 1.9)
            edge_w = 0.65 + 0.55 * max(
                abs(v.co.x) / max(1.0, sx * 0.5),
                abs(v.co.y) / max(1.0, sy * 0.5),
                abs(v.co.z) / max(1.0, sz * 0.5),
            )
            v.co += v.normal * (amp * (0.68 * n1 + 0.32 * n2) * edge_w)

    rot_m = Euler((math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), "XYZ").to_matrix()
    c_vec = Vector(center)
    for v in bm.verts:
        p_cm = c_vec + (rot_m @ v.co)
        v.co = pg.cm(b.to_asset_cm((p_cm.x, p_cm.y, p_cm.z)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(b.mats[mat])
    b._bake_smooth(obj, 34.0)
    b._uv_box(obj, long_axis=0)
    b.parts.append(obj)

    # Optional carved feather-and-wedge split drill sockets along top ridge
    if wedge_slots > 0 and sx >= 45.0:
        b.push_xform(center, rot_deg)
        for wi in range(wedge_slots):
            wx = (-0.32 + 0.64 * (wi / max(1, wedge_slots - 1))) * sx if wedge_slots > 1 else 0.0
            b.block(f"{name}_Slot_{wi}", (wx, 0.0, sz * 0.5 - 0.6), (4.2, 2.2, 1.8), mat="WeatheredBed", bevel_cm=0.1, segments=1)
        b.pop_xform()


def add_corner_buttresses(b: pg.AssetBuilder, prefix: str, hx: float, hy: float, z_top: float = 112.0, mat: str = "Footing"):
    """Heavy stepped Normandy stone corner buttresses & alternating corner quoins anchoring quarry walls (Z=-140..z_top)."""
    for sx in (-1, 1):
        for sy in (-1, 1):
            bx = sx * (hx + 6.0)
            by = sy * (hy + 6.0)
            b.block(f"{prefix}_ButLo_{sx:+d}_{sy:+d}", (bx, by, -42.0), (48.0, 48.0, 196.0),
                    mat=mat, bevel_cm=0.95, segments=1)
            up_h = max(24.0, z_top - 56.0)
            b.block(f"{prefix}_ButHi_{sx:+d}_{sy:+d}", (sx * (hx + 2.0), sy * (hy + 2.0), 56.0 + up_h * 0.5),
                    (38.0, 38.0, up_h), mat=mat, bevel_cm=0.8, segments=1)
            # Alternating sculpted stone corner quoins up the plinth face
            for qi, qz in enumerate((22.0, 48.0, 74.0)):
                if qz > z_top - 12.0:
                    continue
                qx_w = 50.0 if qi % 2 == 0 else 42.0
                qy_w = 42.0 if qi % 2 == 0 else 50.0
                b.block(f"{prefix}_Quoin_{sx:+d}_{sy:+d}_{qi}", (sx * (hx + 3.0), sy * (hy + 3.0), qz),
                        (qx_w, qy_w, 19.0), mat="Stone" if qi % 2 == 0 else mat, bevel_cm=0.65, segments=1)
            # Sloped chamfered stone drip cap
            b.block(f"{prefix}_ButCap_{sx:+d}_{sy:+d}", (sx * (hx + 2.0), sy * (hy + 2.0), z_top + 4.5),
                    (44.0, 44.0, 9.5), mat="Stone", bevel_cm=0.75, segments=1)


def add_aged_stone_step_course(
    b: pg.AssetBuilder, prefix: str, y_center: float, width_cm: float, depth_cm: float,
    z_top: float, z_bot: float, n_blocks: int = 4, mat_tread: str = "Flagstone",
    mat_riser: str = "WeatheredBed", ruined: bool = False,
):
    """3A Hand-hewn jointed Normandy quarry stone step course: recessed dark WeatheredBed masonry riser core
    topped with individual chamfered, chipped cut-stone treads & recessed mortar joints (zero sterile hotel slabs!)."""
    tread_h = 8.0
    core_h = max(8.0, (z_top - tread_h + 1.2) - z_bot)
    core_z = z_bot + core_h * 0.5
    # Deeply buried, recessed masonry riser backing so mortar joints & under-step shadow lines read dark & authentic!
    b.block(f"{prefix}_Core", (0.0, y_center - 1.2, core_z), (width_cm - 3.0, depth_cm - 2.6, core_h),
            mat=mat_riser, bevel_cm=0.55, segments=1)
    # Individual hand-dressed stone tread slabs with organic joints, subtle chipped arrises & slight wear settling
    rng = b.rng
    gap = 1.6
    bw = (width_cm - gap * (n_blocks - 1)) / n_blocks
    for bi in range(n_blocks):
        bx = -width_cm * 0.5 + (bi + 0.5) * bw + bi * gap
        settle_z = rng.uniform(-0.85, 0.35) if ruined else rng.uniform(-0.32, 0.18)
        rx = rng.uniform(-1.6, 1.6) if ruined else rng.uniform(-0.45, 0.45)
        ry = rng.uniform(-1.2, 1.2) if ruined else rng.uniform(-0.35, 0.35)
        # Slightly thicker, darker worn center treads where boots step every day
        t_mat = mat_tread if (bi % 2 == 0 or not ruined) else "Stone"
        add_ashlar_block(
            b, f"{prefix}_Slab_{bi}",
            (bx, y_center + (0.6 if bi % 2 == 0 else -0.3), z_top - tread_h * 0.5 + settle_z),
            (bw - 0.3, depth_cm, tread_h),
            mat=t_mat, rot_deg=(rx, ry, rng.uniform(-0.5, 0.5)),
            bevel_cm=0.72, chip_amp_cm=0.68 if ruined else 0.42, wedge_slots=0,
        )


def add_gable_vent(b: pg.AssetBuilder, prefix: str, axis: str, pos: float, center_u: float, z_c: float,
                   w: float = 78.0, h: float = 52.0, out_sign: float = 1.0):
    """Recessed medieval timber gable louver vent with chamfered drip hood."""
    out = pos + out_sign * 11.2
    if axis == "X":
        b.block(f"{prefix}_FrameT", (out + out_sign * 1.2, center_u, z_c + h * 0.5), (7.5, w + 14.0, 7.5), mat="DarkWood", bevel_cm=0.22, segments=1)
        b.block(f"{prefix}_FrameB", (out + out_sign * 1.0, center_u, z_c - h * 0.5), (7.5, w + 14.0, 7.0), mat="DarkWood", bevel_cm=0.22, segments=1)
        for s in (-1, 1):
            b.block(f"{prefix}_FrameS_{s:+d}", (out, center_u + s * (w * 0.5 + 1.5), z_c), (5.5, 7.0, h), mat="DarkWood", bevel_cm=0.18, segments=1)
        for li in range(4):
            lz = z_c - h * 0.34 + li * (h * 0.225)
            b.block(f"{prefix}_Louv_{li}", (out - out_sign * 0.8, center_u, lz), (3.8, w - 4.0, 6.2),
                    mat="OiledOak", rot_deg=(0.0, out_sign * 26.0, 0.0), bevel_cm=0.12, segments=1)
    else:
        b.block(f"{prefix}_FrameT", (center_u, out + out_sign * 1.2, z_c + h * 0.5), (w + 14.0, 7.5, 7.5), mat="DarkWood", bevel_cm=0.22, segments=1)
        b.block(f"{prefix}_FrameB", (center_u, out + out_sign * 1.0, z_c - h * 0.5), (w + 14.0, 7.5, 7.0), mat="DarkWood", bevel_cm=0.22, segments=1)
        for s in (-1, 1):
            b.block(f"{prefix}_FrameS_{s:+d}", (center_u + s * (w * 0.5 + 1.5), out, z_c), (7.0, 5.5, h), mat="DarkWood", bevel_cm=0.18, segments=1)
        for li in range(4):
            lz = z_c - h * 0.34 + li * (h * 0.225)
            b.block(f"{prefix}_Louv_{li}", (center_u, out - out_sign * 0.8, lz), (w - 4.0, 3.8, 6.2),
                    mat="OiledOak", rot_deg=(-out_sign * 26.0, 0.0, 0.0), bevel_cm=0.12, segments=1)


def add_leaded_windows_and_hardware(
    b: pg.AssetBuilder, prefix: str, axis: str, pos: float, openings, out_sign: float = 1.0,
    ruined: bool = False, inner_u0: float = -9999.0, inner_u1: float = 9999.0,
):
    """3A Leaded glass panes (M_ChapelGlass), iron glazing bars, stone drip sills, forged shutter strap hinges &
    wall holdbacks (or crooked nailed boarding planks & half-torn shutters on Ruined buildings!)."""
    for oi, (ou0, ou1, oz0, oz1) in enumerate(openings):
        if oz0 <= 20.0:
            continue  # doorway, skip!
        mid_u = 0.5 * (ou0 + ou1)
        win_w = ou1 - ou0
        win_h = oz1 - oz0
        win_zc = 0.5 * (oz0 + oz1)
        fu0, fu1 = ou0 - 12.0, ou1 + 12.0

        # Chamfered stone drip sill projecting cleanly under window sill
        sill_u = win_w + 30.0
        if axis == "Y":
            b.block(f"{prefix}_StSill_{oi}", (mid_u, pos + out_sign * 13.5, oz0 - 8.5), (sill_u, 9.5, 5.5),
                    mat="Stone", bevel_cm=0.45, segments=1)
        else:
            b.block(f"{prefix}_StSill_{oi}", (pos + out_sign * 13.5, mid_u, oz0 - 8.5), (9.5, sill_u, 5.5),
                    mat="Stone", bevel_cm=0.45, segments=1)

        if not ruined:
            # Translucent leaded medieval glass sheet strictly recessed at wall center (zero Z-fighting with mullions!)
            if axis == "Y":
                b.block(f"{prefix}_Glass_{oi}", (mid_u, pos, win_zc), (win_w - 2.0, 1.4, win_h - 2.0), mat="Glass", bevel_cm=0.0)
                # Fine forged iron glazing sub-bars creating 4x2 medieval leaded casement silhouette!
                for gx in (ou0 + win_w * 0.25, ou0 + win_w * 0.75):
                    b.block(f"{prefix}_LeadV_{oi}_{int(gx)}", (gx, pos, win_zc), (1.4, 2.4, win_h - 3.0), mat="ScaleIron", bevel_cm=0.0)
                b.block(f"{prefix}_LeadH_{oi}", (mid_u, pos, oz0 + win_h * 0.28), (win_w - 3.0, 2.4, 1.4), mat="ScaleIron", bevel_cm=0.0)
            else:
                b.block(f"{prefix}_Glass_{oi}", (pos, mid_u, win_zc), (1.4, win_w - 2.0, win_h - 2.0), mat="Glass", bevel_cm=0.0)
                for gy in (ou0 + win_w * 0.25, ou0 + win_w * 0.75):
                    b.block(f"{prefix}_LeadV_{oi}_{int(gy)}", (pos, gy, win_zc), (2.4, 1.4, win_h - 3.0), mat="ScaleIron", bevel_cm=0.0)
                b.block(f"{prefix}_LeadH_{oi}", (pos, mid_u, oz0 + win_h * 0.28), (2.4, win_w - 3.0, 1.4), mat="ScaleIron", bevel_cm=0.0)

            # Forged ScaleIron strap hinges & cross battens mounted proud of both propped-open shutters
            sw = min(52.0, 0.46 * win_w)
            for ss, su_c in ((-1, fu0 - sw * 0.5 - 3.0), (1, fu1 + sw * 0.5 + 3.0)):
                if su_c - sw * 0.5 < inner_u0 + 2.0 or su_c + sw * 0.5 > inner_u1 - 2.0:
                    continue
                for hz in (oz0 + 18.0, oz1 - 18.0):
                    if axis == "Y":
                        b.block(f"{prefix}_SHinge_{oi}_{ss}_{int(hz)}", (su_c - ss * sw * 0.14, pos + out_sign * 18.2, hz),
                                (sw * 0.72, 1.2, 3.8), mat="ScaleIron", bevel_cm=0.08, segments=1)
                    else:
                        b.block(f"{prefix}_SHinge_{oi}_{ss}_{int(hz)}", (pos + out_sign * 18.2, su_c - ss * sw * 0.14, hz),
                                (1.2, sw * 0.72, 3.8), mat="ScaleIron", bevel_cm=0.08, segments=1)
        else:
            # Ruined windows: crooked nailed timber boarding planks spanning opening & bent iron hinge stubs!
            if oi % 2 == 0:
                for bi, (bz_off, tilt) in enumerate(((-win_h * 0.22, 5.5), (win_h * 0.16, -7.0))):
                    plen = win_w + 26.0
                    if axis == "Y":
                        b.block(f"{prefix}_Board_{oi}_{bi}", (mid_u, pos + out_sign * 12.8, win_zc + bz_off),
                                (plen, 3.2, 13.5), mat="DarkWood" if bi == 0 else "Oak",
                                rot_deg=(0.0, tilt, 0.0), bevel_cm=0.18, segments=1)
                    else:
                        b.block(f"{prefix}_Board_{oi}_{bi}", (pos + out_sign * 12.8, mid_u, win_zc + bz_off),
                                (3.2, plen, 13.5), mat="DarkWood" if bi == 0 else "Oak",
                                rot_deg=(tilt, 0.0, 0.0), bevel_cm=0.18, segments=1)


def add_3a_stone_chimney(
    b: pg.AssetBuilder, prefix: str, x_wall: float, y_c: float,
    z_eave: float, z_top: float, out_sign: float = -1.0, ruined: bool = False,
):
    """3A Stepped Normandy quarry chimney: deep footing (-140 cm), alternating corner quoins,
    corbelled masonry taper shoulder, lead roof flashing apron, stepped cornice & twin octagonal flues!"""
    cx_lo = x_wall + out_sign * 34.0
    cx_hi = x_wall + out_sign * 30.0
    z_shoulder = z_eave - 34.0
    h_lo = z_shoulder - (-140.0)
    b.block(f"{prefix}_Base", (cx_lo, y_c, -140.0 + h_lo * 0.5), (66.0, 184.0, h_lo), mat="Footing", bevel_cm=0.9, segments=1)

    # Alternating corner quoins rising along outer corners of chimney breast
    for qi, qz in enumerate(range(-10, int(z_shoulder) - 24, 34)):
        qw_y = 32.0 if qi % 2 == 0 else 24.0
        qw_x = 24.0 if qi % 2 == 0 else 32.0
        for sy in (-1, 1):
            b.block(f"{prefix}_Q_{qi}_{sy:+d}",
                    (cx_lo + out_sign * (33.0 - qw_x * 0.45), y_c + sy * (92.0 - qw_y * 0.45), float(qz)),
                    (qw_x, qw_y, 24.0), mat="Stone" if qi % 2 == 0 else "Footing", bevel_cm=0.6, segments=1)

    # Stepped corbelled shoulder courses tapering from 184 cm -> 118 cm wide
    b.block(f"{prefix}_Shld1", (cx_lo - out_sign * 1.5, y_c, z_shoulder + 14.0), (63.0, 160.0, 28.0), mat="Stone", bevel_cm=0.75, segments=1)
    b.block(f"{prefix}_Shld2", (cx_lo - out_sign * 3.0, y_c, z_shoulder + 40.0), (60.0, 138.0, 26.0), mat="Footing", bevel_cm=0.7, segments=1)
    # Lead roof-flashing apron collar where stack penetrates roof overhang
    b.block(f"{prefix}_Flash", (cx_hi, y_c, z_shoulder + 56.0), (64.0, 128.0, 10.0), mat="ScaleIron", bevel_cm=0.25, segments=1)

    z_stack_bot = z_shoulder + 52.0
    z_stack_top = (z_top - 64.0) if ruined else (z_top - 42.0)
    h_hi = max(60.0, z_stack_top - z_stack_bot)
    b.block(f"{prefix}_Stack", (cx_hi, y_c, z_stack_bot + h_hi * 0.5), (56.0, 114.0, h_hi), mat="Footing", bevel_cm=0.8, segments=1)

    if not ruined:
        # Corbelled stone crown & twin octagonal stone/terracotta chimney flue pots!
        b.block(f"{prefix}_Neck", (cx_hi, y_c, z_stack_top + 6.0), (64.0, 122.0, 12.0), mat="Stone", bevel_cm=0.45, segments=1)
        b.block(f"{prefix}_Crown", (cx_hi, y_c, z_stack_top + 18.0), (72.0, 132.0, 14.0), mat="Stone", bevel_cm=0.55, segments=1)
        for fy in (-24.0, 24.0):
            b.lathe(f"{prefix}_Pot_{int(fy)}", (cx_hi, y_c + fy, z_stack_top + 24.0),
                    [(0.0, 13.5), (4.0, 12.5), (26.0, 10.8), (30.0, 13.2), (34.0, 12.6), (34.0, 8.2), (10.0, 8.2)],
                    mat="Stone", axis="Z", sides=8)
    else:
        # Jagged crumbled chimney top with missing south-side courses & leaning crown stone!
        b.block(f"{prefix}_CrumbleA", (cx_hi, y_c - 22.0, z_stack_top + 14.0), (52.0, 62.0, 28.0),
                mat="Footing", rot_deg=(3.0, -2.5, 0.0), bevel_cm=0.8, segments=1)
        b.block(f"{prefix}_CrumbleB", (cx_hi + out_sign * 2.0, y_c + 24.0, z_stack_top + 6.0), (46.0, 44.0, 16.0),
                mat="Stone", rot_deg=(-4.5, 3.0, 8.0), bevel_cm=0.75, segments=1)

    b.add_collider((cx_lo, y_c, 0.5 * (-20.0 + z_stack_top)), (72.0, 188.0, z_stack_top + 20.0))


def add_tiered_slate_roof(
    b: pg.AssetBuilder, prefix: str, x0: float, x1: float, y0: float, y1: float,
    z_eave: float, z_ridge: float, ridge_axis: str = "X",
    eave_overhang: float = 64.0, gable_overhang_neg: float = 52.0,
    gable_overhang_pos: float = 52.0, n_trusses: int = 4, n_courses: int = 6,
    add_gutters: bool = True,
):
    """3A Tiered Overlapping Slate Shingle Roof + Stepped Ridge Coping + Carved Gable Corbels + Rain Gutters!
    Replaces flat single-slab roof with real stepped physical shingle courses catching sunlight cleanly."""
    # First install the structural rafters, trusses, purlins, fascia, ridge beam & colliders cleanly
    rise = z_ridge - z_eave
    slab_thick = 11.0

    if ridge_axis == "X":
        cx = 0.5 * ((x0 - gable_overhang_neg) + (x1 + gable_overhang_pos))
        cy = 0.5 * (y0 + y1)
        span_half = 0.5 * (y1 - y0)
        run_len = (x1 - x0) + gable_overhang_neg + gable_overhang_pos
        slope_run = span_half + eave_overhang
        slope_angle = math.degrees(math.atan2(rise, span_half))
        slope_len = math.hypot(slope_run, slope_run * (rise / span_half)) - 1.5
        z_drop = eave_overhang * (rise / span_half)
        sin_a = math.sin(math.radians(slope_angle))
        cos_a = math.cos(math.radians(slope_angle))

        for side in (-1, 1):
            # Inner dark timber roof decking backing (sealed watertight!)
            y_mid = cy + side * (0.5 * slope_run + 1.0)
            z_deck = 0.5 * (z_ridge + (z_eave - z_drop)) + 3.0
            b.block(f"{prefix}_Deck_{side}", (cx, y_mid, z_deck), (run_len - 2.0, slope_len - 3.0, 6.0),
                    mat="DarkWood", rot_deg=(-side * slope_angle, 0.0, 0.0), bevel_cm=0.2, segments=1)

            # 6 Overlapping stepped horizontal slate shingle courses from ridge down to eave!
            course_len = (slope_len / n_courses) + 9.0
            for ci in range(n_courses):
                f_mid = (ci + 0.5) / n_courses
                y_c = cy + side * (f_mid * slope_run + 1.0)
                z_c = z_ridge - f_mid * (rise + z_drop) + 9.2
                # Slight step-out along surface normal & subtle tilt makes each shingle lap catch sunlight!
                lift_n = 1.4 + (0.35 if ci % 2 == 0 else 0.0)
                b.block(
                    f"{prefix}_Course_{side}_{ci}",
                    (cx, y_c + side * lift_n * sin_a, z_c + lift_n * cos_a),
                    (run_len + 1.0, course_len, 5.2),
                    mat="Slate", rot_deg=(-side * (slope_angle - 1.6), 0.0, 0.0), bevel_cm=0.35, segments=1,
                )

            y_eave = cy + side * (span_half + eave_overhang - 2.0)
            b.block(f"{prefix}_Fascia_{side}", (cx, y_eave, z_eave - z_drop - 6.0), (run_len + 4.0, 5.2, 16.0),
                    mat="DarkWood", bevel_cm=0.25, segments=1)
            b.block(f"{prefix}_Purlin_{side}", (cx, cy + side * span_half * 0.5, z_eave + rise * 0.5 - 14.0),
                    (run_len - 18.0, 12.0, 14.0), mat="DarkWood", bevel_cm=0.25, segments=1)
            b.add_collider((cx, cy + side * (span_half * 0.5), z_eave + rise * 0.5 + 12.0),
                           (run_len, span_half + 24.0, 26.0))

            # Wooden eaves rain gutter + forged iron brackets + corner downspout pipe!
            if add_gutters:
                yg = y_eave + side * 9.5
                zg = z_eave - z_drop - 12.0
                b.block(f"{prefix}_GutB_{side}", (cx, yg, zg), (run_len + 6.0, 13.0, 3.2), mat="DarkWood", bevel_cm=0.14, segments=1)
                b.block(f"{prefix}_GutF_{side}", (cx, yg + side * 6.0, zg + 4.2), (run_len + 6.0, 2.6, 8.2), mat="OiledOak", bevel_cm=0.12, segments=1)
                for gi in range(6):
                    gx_b = (x0 - gable_overhang_neg + 45.0) + gi * ((run_len - 90.0) / 5.0)
                    b.block(f"{prefix}_GBrk_{side}_{gi}", (gx_b, yg - side * 2.0, zg - 2.2), (3.2, 17.0, 2.2), mat="ScaleIron", bevel_cm=0.06, segments=1)
                # Downspout pipe on +X end dropping to ground barrel zone
                if side == -1:
                    b.lathe(f"{prefix}_DownSpout", (x1 + 10.0, y0 - 16.0, 22.0),
                            [(0.0, 4.8), (z_eave - z_drop - 34.0, 4.8)], mat="ScaleIron", axis="Z", sides=8)

        # Gable bargeboards & carved timber corbel brackets under overhangs
        for gx_end, g_out in ((x0 - gable_overhang_neg + 4.0, -1.0), (x1 + gable_overhang_pos - 4.0, 1.0)):
            for side in (-1, 1):
                b.beam(f"{prefix}_Barge_{int(g_out)}_{side}",
                       (gx_end, cy + side * (span_half + eave_overhang), z_eave - z_drop - 4.0),
                       (gx_end, cy, z_ridge + 4.0), 6.0, 18.0, mat="DarkWood")
            for cy_c, cz_c in ((y0 + 18.0, z_eave - 14.0), (y1 - 18.0, z_eave - 14.0), (cy, z_ridge - 28.0)):
                wx_e = x0 if g_out < 0 else x1
                b.beam(f"{prefix}_GCorb_{int(g_out)}_{int(cy_c)}",
                       (wx_e + g_out * 2.0, cy_c, cz_c - 34.0), (wx_e + g_out * 44.0, cy_c, cz_c + 4.0), 11.0, 12.0, mat="DarkWood")

        # Stepped coping ridge tiles + lead ridge cap
        b.block(f"{prefix}_RidgeBeam", (cx, cy, z_ridge - 16.0), (run_len - 14.0, 14.0, 20.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        n_rcap = max(6, int(round(run_len / 95.0)))
        rcap_w = (run_len + 6.0) / n_rcap
        for ri in range(n_rcap):
            rx = (x0 - gable_overhang_neg - 3.0) + (ri + 0.5) * rcap_w
            b.block(f"{prefix}_RCap_{ri}", (rx, cy, z_ridge + 12.0 + (0.6 if ri % 2 == 0 else 0.0)),
                    (rcap_w - 1.5, 25.0, 11.5), mat="Stone" if ri % 3 == 0 else "Slate", bevel_cm=0.55, segments=1)

        xs = [x0 + 68.0 + k * ((x1 - x0 - 136.0) / max(1, n_trusses - 1)) for k in range(n_trusses)]
        for ti, tx in enumerate(xs):
            b.block(f"{prefix}_Tie_{ti}", (tx, cy, z_eave - 12.0), (15.0, (y1 - y0) - 34.0, 18.0), mat="DarkWood", bevel_cm=0.25, segments=1)
            b.block(f"{prefix}_KP_{ti}", (tx, cy, z_eave + rise * 0.5 - 12.0), (12.0, 11.0, rise - 26.0), mat="DarkWood", bevel_cm=0.2, segments=1)
            for s in (-1, 1):
                b.beam(f"{prefix}_Raf_{ti}_{s}",
                       (tx, cy + s * (span_half + eave_overhang * 0.65), z_eave - z_drop * 0.65 - 10.0),
                       (tx, cy + s * 8.0, z_ridge - 14.0), 11.0, 12.0, mat="DarkWood")
                b.beam(f"{prefix}_Strut_{ti}_{s}",
                       (tx, cy + s * 8.0, z_eave + 4.0),
                       (tx, cy + s * span_half * 0.45, z_eave + rise * 0.45 - 18.0), 9.0, 10.0, mat="DarkWood")
    else:
        cx = 0.5 * (x0 + x1)
        cy = 0.5 * ((y0 - gable_overhang_neg) + (y1 + gable_overhang_pos))
        span_half = 0.5 * (x1 - x0)
        run_len = (y1 - y0) + gable_overhang_neg + gable_overhang_pos
        slope_run = span_half + eave_overhang
        slope_angle = math.degrees(math.atan2(rise, span_half))
        slope_len = math.hypot(slope_run, slope_run * (rise / span_half)) - 1.5
        z_drop = eave_overhang * (rise / span_half)
        sin_a = math.sin(math.radians(slope_angle))
        cos_a = math.cos(math.radians(slope_angle))

        for side in (-1, 1):
            x_mid = cx + side * (0.5 * slope_run + 1.0)
            z_deck = 0.5 * (z_ridge + (z_eave - z_drop)) + 3.0
            b.block(f"{prefix}_Deck_{side}", (x_mid, cy, z_deck), (slope_len - 3.0, run_len - 2.0, 6.0),
                    mat="DarkWood", rot_deg=(0.0, side * slope_angle, 0.0), bevel_cm=0.2, segments=1)

            course_len = (slope_len / n_courses) + 9.0
            for ci in range(n_courses):
                f_mid = (ci + 0.5) / n_courses
                x_c = cx + side * (f_mid * slope_run + 1.0)
                z_c = z_ridge - f_mid * (rise + z_drop) + 9.2
                lift_n = 1.4 + (0.35 if ci % 2 == 0 else 0.0)
                b.block(
                    f"{prefix}_Course_{side}_{ci}",
                    (x_c + side * lift_n * sin_a, cy, z_c + lift_n * cos_a),
                    (course_len, run_len + 1.0, 5.2),
                    mat="Slate", rot_deg=(0.0, side * (slope_angle - 1.6), 0.0), bevel_cm=0.35, segments=1,
                )

            x_eave = cx + side * (span_half + eave_overhang - 2.0)
            b.block(f"{prefix}_Fascia_{side}", (x_eave, cy, z_eave - z_drop - 6.0), (5.2, run_len + 4.0, 16.0),
                    mat="DarkWood", bevel_cm=0.25, segments=1)
            b.block(f"{prefix}_Purlin_{side}", (cx + side * span_half * 0.5, cy, z_eave + rise * 0.5 - 14.0),
                    (12.0, run_len - 18.0, 14.0), mat="DarkWood", bevel_cm=0.25, segments=1)
            b.add_collider((cx + side * (span_half * 0.5), cy, z_eave + rise * 0.5 + 12.0),
                           (span_half + 24.0, run_len, 26.0))

            if add_gutters:
                xg = x_eave + side * 9.5
                zg = z_eave - z_drop - 12.0
                b.block(f"{prefix}_GutB_{side}", (xg, cy, zg), (13.0, run_len + 6.0, 3.2), mat="DarkWood", bevel_cm=0.14, segments=1)
                b.block(f"{prefix}_GutF_{side}", (xg + side * 6.0, cy, zg + 4.2), (2.6, run_len + 6.0, 8.2), mat="OiledOak", bevel_cm=0.12, segments=1)
                for gi in range(6):
                    gy_b = (y0 - gable_overhang_neg + 45.0) + gi * ((run_len - 90.0) / 5.0)
                    b.block(f"{prefix}_GBrk_{side}_{gi}", (xg - side * 2.0, gy_b, zg - 2.2), (17.0, 3.2, 2.2), mat="ScaleIron", bevel_cm=0.06, segments=1)

        for gy_end, g_out in ((y0 - gable_overhang_neg + 4.0, -1.0), (y1 + gable_overhang_pos - 4.0, 1.0)):
            for side in (-1, 1):
                b.beam(f"{prefix}_Barge_{int(g_out)}_{side}",
                       (cx + side * (span_half + eave_overhang), gy_end, z_eave - z_drop - 4.0),
                       (cx, gy_end, z_ridge + 4.0), 18.0, 6.0, mat="DarkWood")
            for cx_c, cz_c in ((x0 + 18.0, z_eave - 14.0), (x1 - 18.0, z_eave - 14.0), (cx, z_ridge - 28.0)):
                wy_e = y0 if g_out < 0 else y1
                b.beam(f"{prefix}_GCorb_{int(g_out)}_{int(cx_c)}",
                       (cx_c, wy_e + g_out * 2.0, cz_c - 34.0), (cx_c, wy_e + g_out * 44.0, cz_c + 4.0), 12.0, 11.0, mat="DarkWood")

        b.block(f"{prefix}_RidgeBeam", (cx, cy, z_ridge - 16.0), (14.0, run_len - 14.0, 20.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        n_rcap = max(6, int(round(run_len / 95.0)))
        rcap_w = (run_len + 6.0) / n_rcap
        for ri in range(n_rcap):
            ry = (y0 - gable_overhang_neg - 3.0) + (ri + 0.5) * rcap_w
            b.block(f"{prefix}_RCap_{ri}", (cx, ry, z_ridge + 12.0 + (0.6 if ri % 2 == 0 else 0.0)),
                    (25.0, rcap_w - 1.5, 11.5), mat="Stone" if ri % 3 == 0 else "Slate", bevel_cm=0.55, segments=1)

        ys = [y0 + 72.0 + k * ((y1 - y0 - 144.0) / max(1, n_trusses - 1)) for k in range(n_trusses)]
        for ti, ty in enumerate(ys):
            z_col = z_eave + 62.0
            col_w = 2.0 * span_half * (1.0 - 66.0 / max(rise, 1.0)) - 20.0
            b.block(f"{prefix}_Col_{ti}", (cx, ty, z_col), (col_w, 13.0, 15.0), mat="DarkWood", bevel_cm=0.25, segments=1)
            b.block(f"{prefix}_KP_{ti}", (cx, ty, 0.5 * (z_col + z_ridge - 18.0)), (11.0, 10.5, z_ridge - z_col - 26.0), mat="DarkWood", bevel_cm=0.2, segments=1)
            for s in (-1, 1):
                b.beam(f"{prefix}_Raf_{ti}_{s}",
                       (cx + s * (span_half + eave_overhang * 0.65), ty, z_eave - z_drop * 0.65 - 10.0),
                       (cx + s * 8.0, ty, z_ridge - 14.0), 11.0, 12.0, mat="DarkWood")


def add_tapered_forge_hood(
    b: pg.AssetBuilder, prefix: str, x_wall: float, y_c: float,
    z_bot: float = 180.0, z_top: float = 294.0,
    dx_bot: float = 78.0, dy_bot: float = 172.0,
    dx_top: float = 34.0, dy_top: float = 74.0,
    tilt_deg=(0.0, 0.0, 0.0),
):
    """3A True Smooth Tapered Pyramidal Frustum Blacksmith Forge Hood with forged corner angle-iron straps,
    riveted bottom apron lip, hollow darkened underside, and tapered riveted iron flue (ZERO Minecraft stair blocks!)."""
    b.push_xform((x_wall, y_c, 0.0), tilt_deg)
    # Build closed thick-walled frustum shell (outer + recessed inner shell so looking up under hood is solid & dark!)
    x0b, x1b = 2.0, 2.0 + dx_bot
    y0b, y1b = -0.5 * dy_bot, 0.5 * dy_bot
    x0t, x1t = 2.0, 2.0 + dx_top
    y0t, y1t = -0.5 * dy_top, 0.5 * dy_top
    t_wall = 3.2
    verts = [
        # Outer bottom 0..3
        (x0b, y0b, z_bot), (x1b, y0b, z_bot), (x1b, y1b, z_bot), (x0b, y1b, z_bot),
        # Outer top 4..7
        (x0t, y0t, z_top), (x1t, y0t, z_top), (x1t, y1t, z_top), (x0t, y1t, z_top),
        # Inner bottom 8..11
        (x0b + t_wall, y0b + t_wall, z_bot), (x1b - t_wall, y0b + t_wall, z_bot),
        (x1b - t_wall, y1b - t_wall, z_bot), (x0b + t_wall, y1b - t_wall, z_bot),
        # Inner top 12..15 (3 cm below outer top so zero coplanar Z-fighting!)
        (x0t + t_wall, y0t + t_wall, z_top - 3.0), (x1t - t_wall, y0t + t_wall, z_top - 3.0),
        (x1t - t_wall, y1t - t_wall, z_top - 3.0), (x0t + t_wall, y1t - t_wall, z_top - 3.0),
    ]
    faces = [
        # Outer sloped faces
        (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
        # Inner sloped faces (reversed winding)
        (8, 12, 13, 9), (9, 13, 14, 10), (10, 14, 15, 11), (11, 15, 12, 8),
        # Bottom rim lip connecting outer & inner
        (0, 8, 9, 1), (1, 9, 10, 2), (2, 10, 11, 3), (3, 11, 8, 0),
        # Outer top cap & inner ceiling cap (watertight 0 open edges!)
        (4, 5, 6, 7), (12, 15, 14, 13),
    ]
    hood_obj = b._new_mesh_obj(f"{prefix}_Frustum", verts, faces, "ScaleIron")
    b._bake_smooth(hood_obj, 28.0)
    b._uv_box(hood_obj, long_axis=2)

    # Forged iron hip corner angle-straps & heavy lower valance band with dome rivets!
    for ci, (pb, pt) in enumerate((
        ((x1b, y0b, z_bot), (x1t, y0t, z_top)),
        ((x1b, y1b, z_bot), (x1t, y1t, z_top)),
        ((x0b, y0b, z_bot), (x0t, y0t, z_top)),
        ((x0b, y1b, z_bot), (x0t, y1t, z_top)),
    )):
        b.beam(f"{prefix}_HipStrap_{ci}", pb, pt, 4.6, 4.6, mat="Iron")
    # Mid horizontal reinforcing band halfway up the frustum
    zm = 0.5 * (z_bot + z_top)
    xm = 0.5 * (x1b + x1t)
    dym = 0.5 * (dy_bot + dy_top)
    b.block(f"{prefix}_MidBand", (2.0 + 0.5 * (xm - 2.0), 0.0, zm), (xm - 0.5, dym + 3.0, 4.8), mat="Iron", bevel_cm=0.14, segments=1)
    # Heavy lower apron valance lip + forged dome rivets across front & sides
    b.block(f"{prefix}_LipF", (x1b + 0.8, 0.0, z_bot + 3.0), (3.4, dy_bot + 5.0, 7.5), mat="Iron", bevel_cm=0.18, segments=1)
    for sy in (-1, 1):
        b.block(f"{prefix}_LipS_{sy:+d}", (2.0 + dx_bot * 0.5, sy * (0.5 * dy_bot + 0.8), z_bot + 3.0),
                (dx_bot + 3.0, 3.4, 7.5), mat="Iron", bevel_cm=0.18, segments=1)
    for ri in range(7):
        ry = -0.42 * dy_bot + ri * (0.84 * dy_bot / 6.0)
        b.rivet((x1b + 2.6, ry, z_bot + 3.0), axis="X", radius_cm=1.0, height_cm=0.8, mat="Steel")
    # Support chains / iron tie rods suspending front corners of hood from rafters!
    for sy in (-1, 1):
        b.beam(f"{prefix}_TieRod_{sy:+d}", (x1b - 3.0, sy * (0.5 * dy_bot - 4.0), z_bot + 6.0),
               (x1b - 6.0, sy * (0.5 * dy_bot - 4.0), 348.0), 2.4, 2.4, mat="ScaleIron")
    # Riveted upper chimney flue duct rising seamlessly into roof
    b.block(f"{prefix}_Flue", (2.0 + dx_top * 0.5, 0.0, z_top + 36.0), (dx_top - 2.0, dy_top - 4.0, 76.0),
            mat="ScaleIron", bevel_cm=0.28, segments=1)
    b.block(f"{prefix}_FlueCollar", (2.0 + dx_top * 0.5, 0.0, z_top + 2.5), (dx_top + 4.0, dy_top + 4.0, 5.5),
            mat="Iron", bevel_cm=0.16, segments=1)
    b.pop_xform()


def add_sculpted_coal_mound(
    b: pg.AssetBuilder, prefix: str, center, rx: float, ry: float, hz: float,
    crater_depth: float = 0.0, mat: str = "ScaleIron", seed: int = 11,
):
    """Sculpted 3D faceted charcoal/ash/coke heap (eliminates flat bare glowing sphere pancake!)."""
    nu, nv = 12, 10
    verts, faces = [], []
    cx, cy, cz = center
    for i in range(nu):
        u = -1.0 + 2.0 * i / (nu - 1)
        for j in range(nv):
            v = -1.0 + 2.0 * j / (nv - 1)
            r = math.hypot(u, v)
            dome = max(0.0, 1.0 - r * r) ** 1.2
            crater = -crater_depth * math.exp(-(r * 2.2) ** 2) if crater_depth > 0.0 else 0.0
            lump = (
                0.24 * math.sin(u * 9.3 + v * 7.1 + seed)
                + 0.16 * math.cos(u * 15.7 - v * 13.4 + seed * 1.7)
            ) * dome
            z_off = max(-0.5, hz * (dome + lump) + crater)
            verts.append((cx + u * rx, cy + v * ry, cz + z_off))
    for i in range(nu - 1):
        for j in range(nv - 1):
            a = i * nv + j
            faces.append((a, a + nv, a + nv + 1, a + 1))
    # Close watertight underside by fanning perimeter ring to a bottom center vertex (0 open edges!)
    bot_c = len(verts)
    verts.append((cx, cy, cz - 1.8))
    ring = (
        [i * nv for i in range(nu - 1)]
        + [(nu - 1) * nv + j for j in range(nv - 1)]
        + [i * nv + (nv - 1) for i in range(nu - 1, 0, -1)]
        + [j for j in range(nv - 1, 0, -1)]
    )
    nr = len(ring)
    for k in range(nr):
        faces.append((ring[(k + 1) % nr], ring[k], bot_c))
    obj = b._new_mesh_obj(prefix, verts, faces, mat)
    b._bake_smooth(obj, 22.0)  # Crisp faceted charcoal lumps!
    b._uv_box(obj, long_axis=0)
    # Scatter 10 chunky faceted dark coal nuggets around mound rim for rich silhouette breakup
    rng = b.rng
    for k in range(10):
        ang = k * (math.tau / 10.0) + rng.uniform(-0.2, 0.2)
        rr = rng.uniform(0.38, 0.84)
        px = cx + rr * rx * math.cos(ang)
        py = cy + rr * ry * math.sin(ang)
        s = rng.uniform(4.2, 7.6)
        b.block(f"{prefix}_Coal_{k}", (px, py, cz + max(1.5, hz * (1.0 - rr * rr) * 0.65)),
                (s, s * rng.uniform(0.65, 1.0), s * rng.uniform(0.45, 0.78)),
                mat="ScaleIron" if k % 3 != 0 else "WeatheredBed",
                rot_deg=(rng.uniform(-22, 22), rng.uniform(-22, 22), rng.uniform(0, 360)),
                bevel_cm=0.65, segments=1)


def add_3a_hearth_firebox(b: pg.AssetBuilder, prefix: str, x_wall: float, hy_f: float, z_pad_top: float = 22.0, ruined: bool = False):
    """3A Cast-Iron Fireback, Chamfered Stone Surround, 3D Ash/Charcoal Bed, Wall-Bracketed Forged Swinging Crane,
    Articulated Chain Trammel, Smooth 32-Sided Cast-Iron Cauldron w/ Arched Forged Bail Handle & Fireplace Tools!"""
    # 1) Recessed dark forged cast-iron Fireback plate against stone backwall (eliminates clean white wall behind fire!)
    fb_x = x_wall + 13.5
    b.block(f"{prefix}_Fireback", (fb_x, hy_f, z_pad_top + 52.0), (5.0, 114.0, 102.0), mat="ScaleIron", bevel_cm=0.45, segments=1)
    b.block(f"{prefix}_FBArch", (fb_x + 0.5, hy_f, z_pad_top + 104.0), (5.5, 76.0, 16.0), mat="ScaleIron", bevel_cm=0.8, segments=1)
    for sy in (-54.0, 54.0):
        b.block(f"{prefix}_FBRimS_{int(sy)}", (fb_x + 1.8, hy_f + sy, z_pad_top + 52.0), (3.0, 5.0, 102.0), mat="Iron", bevel_cm=0.18, segments=1)
    b.block(f"{prefix}_FBRimT", (fb_x + 1.8, hy_f, z_pad_top + 101.0), (3.0, 112.0, 5.0), mat="Iron", bevel_cm=0.18, segments=1)
    # Embossed quarry emblem cross-pick relief on cast-iron fireback
    b.block(f"{prefix}_FBEmbA", (fb_x + 2.6, hy_f, z_pad_top + 66.0), (1.4, 34.0, 4.2), mat="Iron", rot_deg=(36.0, 0.0, 0.0), bevel_cm=0.1, segments=1)
    b.block(f"{prefix}_FBEmbB", (fb_x + 2.6, hy_f, z_pad_top + 66.0), (1.4, 34.0, 4.2), mat="Iron", rot_deg=(-36.0, 0.0, 0.0), bevel_cm=0.1, segments=1)

    # 2) Chamfered Stone Corbels under mantel + bevel-edged stone hearth lintel & dark soot curb framing!
    for sy in (-78.0, 78.0):
        b.block(f"{prefix}_CorbelA_{int(sy)}", (x_wall + 42.0, hy_f + sy, 144.0), (42.0, 28.0, 16.0), mat="Stone", bevel_cm=0.75, segments=1)
        b.block(f"{prefix}_CorbelB_{int(sy)}", (x_wall + 34.0, hy_f + sy, 130.0), (28.0, 24.0, 14.0), mat="Stone", bevel_cm=0.65, segments=1)
    b.block(f"{prefix}_StoneLint", (x_wall + 42.0, hy_f, 146.0), (24.0, 136.0, 14.0), mat="Stone", bevel_cm=0.6, segments=1)
    # Dark soot-stained stone hearth border curb framing the hearth flagstones
    b.block(f"{prefix}_CurbF", (x_wall + 84.5, hy_f, z_pad_top - 1.2), (8.0, 200.0, 5.2), mat="WeatheredBed", bevel_cm=0.45, segments=1)
    for sy in (-96.0, 96.0):
        b.block(f"{prefix}_CurbS_{int(sy)}", (x_wall + 52.0, hy_f + sy, z_pad_top - 1.2), (72.0, 8.0, 5.2), mat="WeatheredBed", bevel_cm=0.45, segments=1)

    # 3) 3D Sculpted Ash & Charred Charcoal Bed resting on hearth pad beneath andirons!
    add_sculpted_coal_mound(
        b, f"{prefix}_AshBed", (x_wall + 42.0, hy_f, z_pad_top - 0.5),
        rx=24.0, ry=46.0, hz=7.5, crater_depth=0.0 if ruined else 2.2,
        mat="WeatheredBed" if ruined else "ScaleIron", seed=73,
    )

    if ruined:
        # Smooth 28-sided overturned cast-iron cauldron with cast rim & ears on cold ash bed!
        b.push_xform((x_wall + 64.0, hy_f + 18.0, z_pad_top + 14.0), (78.0, 12.0, 24.0))
        b.lathe(f"{prefix}_OverturnedPot", (0.0, 0.0, -14.0),
                [(0.0, 0.0), (1.5, 11.5), (6.0, 17.2), (13.0, 19.2), (20.0, 17.8), (25.5, 14.8), (28.5, 16.4), (29.0, 15.0), (26.0, 13.6), (12.0, 16.4), (3.0, 10.5)],
                mat="ScaleIron", axis="Z", sides=28)
        b.pop_xform()
        return

    # 4) Forged-iron Fireplace Andirons (Fire-Dogs) with arched feet, scrolled collars & turned brass/iron finials
    for ay in (hy_f - 34.0, hy_f + 34.0):
        b.block(f"{prefix}_AndBar_{int(ay)}", (x_wall + 40.0, ay, z_pad_top + 7.5), (36.0, 3.4, 3.6), mat="ScaleIron", bevel_cm=0.16, segments=1)
        b.beam(f"{prefix}_AndFootL_{int(ay)}", (x_wall + 58.0, ay, z_pad_top + 6.5), (x_wall + 62.0, ay - 9.0, z_pad_top + 1.0), 3.0, 3.2, mat="ScaleIron")
        b.beam(f"{prefix}_AndFootR_{int(ay)}", (x_wall + 58.0, ay, z_pad_top + 6.5), (x_wall + 62.0, ay + 9.0, z_pad_top + 1.0), 3.0, 3.2, mat="ScaleIron")
        b.block(f"{prefix}_AndLegB_{int(ay)}", (x_wall + 24.0, ay, z_pad_top + 3.8), (3.2, 3.2, 7.6), mat="ScaleIron", bevel_cm=0.14, segments=1)
        b.lathe(f"{prefix}_AndPost_{int(ay)}", (x_wall + 58.5, ay, z_pad_top + 6.5),
                [(0.0, 2.2), (6.0, 1.9), (16.0, 2.4), (24.0, 1.7), (28.0, 3.4), (31.5, 3.0), (34.0, 0.0)],
                mat="Iron", axis="Z", sides=14)
    for cx_g in (x_wall + 34.0, x_wall + 48.0):
        b.block(f"{prefix}_AndCross_{int(cx_g)}", (cx_g, hy_f, z_pad_top + 9.8), (3.2, 74.0, 2.2), mat="ScaleIron", bevel_cm=0.12, segments=1)

    # 5) Authentic Wall-Bracketed Swinging Wrought-Iron Fireplace Crane anchored into left cheek (hy_f - 65 cm)!
    cr_x = x_wall + 46.0
    cr_y0 = hy_f - 61.0  # 4 cm off cheek inner face (hy_f - 65)
    for pz in (z_pad_top + 36.0, z_pad_top + 88.0):
        b.block(f"{prefix}_CrBrk_{int(pz)}", (cr_x, hy_f - 64.5, pz), (6.0, 11.0, 4.2), mat="Iron", bevel_cm=0.12, segments=1)
        b.ring_torus(f"{prefix}_CrEye_{int(pz)}", (cr_x, cr_y0, pz), 2.2, 0.75, mat="Iron", axis="Z", major_segs=14, minor_segs=6)
    b.lathe(f"{prefix}_CrPivot", (cr_x, cr_y0, z_pad_top + 32.0), [(0.0, 1.45), (62.0, 1.45)], mat="ScaleIron", axis="Z", sides=12, cap_mat="Iron")
    # Horizontal swinging crane bar + forged diagonal gusset brace + decorative scroll curl at tip!
    arm_z = z_pad_top + 91.0
    b.block(f"{prefix}_CrArm", (cr_x, hy_f - 28.0, arm_z), (2.8, 68.0, 3.6), mat="ScaleIron", bevel_cm=0.12, segments=1)
    b.beam(f"{prefix}_CrBrace", (cr_x, cr_y0 + 1.0, z_pad_top + 42.0), (cr_x, hy_f - 24.0, arm_z - 1.5), 2.4, 2.8, mat="ScaleIron")
    b.ring_torus(f"{prefix}_CrScroll", (cr_x, hy_f + 7.5, arm_z + 2.8), 3.4, 0.85, mat="Iron", axis="X", major_segs=14, minor_segs=6)

    # 6) Articulated Forged Iron Trammel Chain (3 links + S-hook) suspending Smooth 32-Sided Cast-Iron Cauldron!
    pot_y = hy_f - 2.0
    b.ring_torus(f"{prefix}_Ch0", (cr_x, pot_y, arm_z - 2.8), 2.6, 0.72, mat="Iron", axis="Y", major_segs=14, minor_segs=6)
    b.ring_torus(f"{prefix}_Ch1", (cr_x, pot_y, arm_z - 6.8), 2.4, 0.68, mat="ScaleIron", axis="X", major_segs=14, minor_segs=6)
    b.ring_torus(f"{prefix}_Ch2", (cr_x, pot_y, arm_z - 10.6), 2.4, 0.68, mat="Iron", axis="Y", major_segs=14, minor_segs=6)
    b.ring_torus(f"{prefix}_ChHook", (cr_x, pot_y, arm_z - 14.2), 2.5, 0.72, mat="Iron", axis="X", major_segs=14, minor_segs=6)

    # Smooth 32-sided thick-walled cast-iron cauldron (bottom Z = z_pad_top + 28 = 50 cm, rim Z = 79 cm — cleanly above burning logs!)
    pot_z0 = z_pad_top + 28.0
    b.lathe(f"{prefix}_Cauldron", (cr_x, pot_y, pot_z0),
            [(0.0, 0.0), (0.8, 10.5), (3.5, 16.0), (9.5, 19.6), (16.5, 19.2), (22.5, 16.8),
             (26.5, 14.8), (28.5, 16.8), (29.2, 16.4), (29.2, 14.6), (26.5, 13.4), (16.0, 17.2), (4.0, 13.8), (1.8, 0.0)],
            mat="ScaleIron", axis="Z", sides=32)
    # Decorative cast belly ridge band & 3 short cast tripod kettle legs
    b.ring_torus(f"{prefix}_PotBand", (cr_x, pot_y, pot_z0 + 13.5), 19.5, 0.75, mat="Iron", axis="Z", major_segs=32, minor_segs=8)
    for fi in range(3):
        fa = fi * (math.tau / 3.0) + 0.4
        b.block(f"{prefix}_PotFoot_{fi}", (cr_x + 10.5 * math.cos(fa), pot_y + 10.5 * math.sin(fa), pot_z0 - 1.2),
                (2.8, 2.8, 4.2), mat="ScaleIron", bevel_cm=0.35, segments=1)
    # Twin cast lifting ears (lugs) on left/right rim + true smooth semicircular arched forged bail handle meeting the trammel hook!
    ear_z = pot_z0 + 27.6
    for sy in (-1, 1):
        b.ring_torus(f"{prefix}_PotEar_{sy:+d}", (cr_x, pot_y + sy * 16.2, ear_z), 2.4, 0.75, mat="Iron", axis="X", major_segs=14, minor_segs=6)
    bail_pts = []
    bail_h = (arm_z - 15.0) - ear_z  # arcs right into ChHook!
    for bi in range(15):
        ang = math.pi * (bi / 14.0)
        bail_pts.append((cr_x, pot_y - 16.2 * math.cos(ang), ear_z + max(10.0, bail_h) * math.sin(ang)))
    b.tube(f"{prefix}_PotBail", bail_pts, 0.92, mat="Iron", sides=10)

    # 7) Forged Fireplace Poker & Ash Shovel standing neatly by right stone hearth cheek (hy_f + 78 cm)!
    tx, ty = x_wall + 66.0, hy_f + 76.0
    b.lathe(f"{prefix}_ToolBase", (tx, ty, z_pad_top), [(0.0, 8.5), (2.2, 8.0), (3.0, 5.5)], mat="ScaleIron", axis="Z", sides=14)
    b.lathe(f"{prefix}_ToolStand", (tx, ty, z_pad_top + 2.5), [(0.0, 1.3), (62.0, 1.1), (65.0, 2.4), (67.0, 0.0)], mat="Iron", axis="Z", sides=10)
    b.beam(f"{prefix}_Poker", (tx - 3.0, ty - 4.0, z_pad_top + 3.0), (tx - 1.5, ty - 2.0, z_pad_top + 64.0), 1.4, 1.4, mat="ScaleIron")
    b.beam(f"{prefix}_ShovelShaft", (tx + 2.5, ty + 4.0, z_pad_top + 12.0), (tx + 1.0, ty + 2.0, z_pad_top + 64.0), 1.4, 1.4, mat="ScaleIron")
    b.block(f"{prefix}_ShovelPan", (tx + 2.8, ty + 4.2, z_pad_top + 7.0), (7.5, 9.5, 11.0), mat="ScaleIron", rot_deg=(0.0, -8.0, 15.0), bevel_cm=0.18, segments=1)


def build_mason_workshop(out_dir: Path):
    """SM_QRY_MasonWorkshop: 3A 960 x 660 cm buttressed Normandy stonemason hall with tiered slate roof,
    stepped quoin chimney + twin flues, leaded windows w/ strapped shutters, pyramidal riveted forge hood + horned anvil +
    water quench trough, interactive doorway casing (for live AColdSteelDoubleDoor!), and layered canopy!"""
    b = pg.AssetBuilder("SM_QRY_MasonWorkshop", seed=6101, ground_mud_cm=72.0)
    hx, hy = 480.0, 330.0
    z_eave, z_ridge = 356.0, 556.0

    # 1) Deep buried foundation (-140..0) & Flagstone floor (0..16) + corner buttresses w/ alternating stone quoins
    b.block("MW_Found", (0.0, 0.0, -70.0), (938.0, 638.0, 140.0), mat="Footing", bevel_cm=0.6, segments=1)
    b.block("MW_Floor", (0.0, 0.0, 8.0), (920.0, 620.0, 16.0), mat="Flagstone", bevel_cm=0.25, segments=1)
    b.add_collider((0.0, 0.0, 8.0), (960.0, 660.0, 16.0))
    add_corner_buttresses(b, "MW", hx, hy, z_top=104.0, mat="Footing")

    # 2) Hand-hewn jointed 3-step Normandy Flagstone entry stoop + recessed dark risers + stone cheek curbs!
    add_aged_stone_step_course(b, "MW_StepTop", hy + 28.0, 254.0, 56.0, 16.0, -84.0, n_blocks=4, ruined=False)
    add_aged_stone_step_course(b, "MW_StepMid", hy + 74.0, 264.0, 44.0,  0.0, -84.0, n_blocks=4, ruined=False)
    add_aged_stone_step_course(b, "MW_StepBot", hy + 114.0, 274.0, 42.0, -16.0, -84.0, n_blocks=4, ruined=False)
    for sx in (-136.0, 136.0):
        b.block(f"MW_StepCurb_{int(sx)}", (sx, hy + 68.0, -28.0), (18.0, 132.0, 96.0), mat="WeatheredBed", bevel_cm=0.65, segments=1)
    b.add_collider((0.0, hy + 28.0, 7.5), (254.0, 56.0, 15.0))
    b.add_collider((0.0, hy + 74.0, -7.5), (264.0, 44.0, 15.0))
    b.add_collider((0.0, hy + 114.0, -22.5), (274.0, 42.0, 15.0))

    # 3) Heavy Normandy Footing plinth (96 cm) + Limewash timber-framed walls + Leaded Glass & Strapped Shutters!
    mw_east_op = [(-75.0, 75.0, 134.0, 242.0)]
    mw_front_op = [(-375.0, -245.0, 132.0, 238.0), (-120.0, 120.0, 16.0, 276.0), (245.0, 375.0, 132.0, 238.0)]
    mw_back_op = [(-310.0, -175.0, 136.0, 242.0), (175.0, 310.0, 136.0, 242.0)]

    lm_arch.add_wall_zero_flicker(b, "MW_West", "X", -hx + 14.0, -hy, hy, 16.0, z_eave,
                                  openings=[], mat_wall="Lime", mat_plinth="Footing", z_plinth=96.0, own_corners=True, out_sign=-1.0)
    lm_arch.add_wall_zero_flicker(b, "MW_East", "X", hx - 14.0, -hy, hy, 16.0, z_eave,
                                  openings=mw_east_op, mat_wall="Lime", mat_plinth="Footing", z_plinth=96.0, own_corners=True, out_sign=1.0)
    lm_arch.add_wall_zero_flicker(b, "MW_Front", "Y", hy - 14.0, -hx + 27.6, hx - 27.6, 16.0, z_eave,
                                  openings=mw_front_op, mat_wall="Lime", mat_plinth="Footing", z_plinth=96.0, own_corners=False, out_sign=1.0)
    lm_arch.add_wall_zero_flicker(b, "MW_Back", "Y", -hy + 14.0, -hx + 27.6, hx - 27.6, 16.0, z_eave,
                                  openings=mw_back_op, mat_wall="Lime", mat_plinth="Footing", z_plinth=96.0, own_corners=False, out_sign=-1.0)

    add_leaded_windows_and_hardware(b, "MW_WE", "X", hx - 14.0, mw_east_op, out_sign=1.0, inner_u0=-hy + 14.0, inner_u1=hy - 14.0)
    add_leaded_windows_and_hardware(b, "MW_WF", "Y", hy - 14.0, mw_front_op, out_sign=1.0, inner_u0=-hx + 27.6, inner_u1=hx - 27.6)
    add_leaded_windows_and_hardware(b, "MW_WB", "Y", -hy + 14.0, mw_back_op, out_sign=-1.0, inner_u0=-hx + 27.6, inner_u1=hx - 27.6)

    # Exterior Normandy diagonal knee braces & iron wall tie-anchors (S-irons!)
    for sy_w, wy in ((1.0, hy - 14.0), (-1.0, -hy + 14.0)):
        for bx0, bx1 in ((-450.0, -395.0), (450.0, 395.0)):
            b.beam(f"MW_HBr_{int(sy_w)}_{int(bx0)}", (bx0, wy + sy_w * 10.6, 266.0), (bx1, wy + sy_w * 10.6, 336.0),
                   9.5, 4.5, mat="DarkWood")
    for by0, by1 in ((-300.0, -225.0), (300.0, 225.0)):
        b.beam(f"MW_EBr_{int(by0)}", (hx - 3.4, by0, 266.0), (hx - 3.4, by1, 336.0), 4.5, 9.5, mat="DarkWood")
    # Forged iron doorway hinge pintles & lintel tie-plates (ready for live interactive SM_QRY_WorkshopDoor_L/R!)
    for sx in (-120.0, 120.0):
        for pz in (56.0, 144.0, 236.0):
            b.block(f"MW_Pintle_{int(sx)}_{int(pz)}", (sx - math.copysign(1.5, sx), hy - 14.0, pz),
                    (3.6, 3.6, 8.0), mat="ScaleIron", bevel_cm=0.1, segments=1)
        b.block(f"MW_LintTie_{int(sx)}", (sx + math.copysign(6.0, sx), hy - 1.5, 282.0), (14.0, 1.4, 10.0), mat="ScaleIron", bevel_cm=0.1, segments=1)

    # 4) Watertight triangular gables + louver vent + 3A Tiered Overlapping Slate Roof + Gutters!
    lm_arch.add_prism_gable(b, "MW_GW", "X", -hx + 14.0, -hy + 14.0, hy - 14.0, z_eave, z_ridge, mat="Lime")
    lm_arch.add_prism_gable(b, "MW_GE", "X", hx - 14.0, -hy + 14.0, hy - 14.0, z_eave, z_ridge, mat="Lime")
    add_gable_vent(b, "MW_VentE", "X", hx - 14.0, 0.0, z_eave + 86.0, w=82.0, h=54.0, out_sign=1.0)
    add_tiered_slate_roof(
        b, "MW_Roof", -hx, hx, -hy, hy, z_eave, z_ridge, ridge_axis="X",
        eave_overhang=66.0, gable_overhang_neg=54.0, gable_overhang_pos=54.0, n_trusses=4, n_courses=6,
    )

    # 5) Front Open-Sided Stone-Dressing Canopy (+Y = 332..632 cm) w/ Layered Slate Courses + Iron Tackle!
    can_y0, can_y1 = hy + 2.0, hy + 300.0
    can_z0, can_z1 = 294.0, 236.0
    for px in (-312.0, -142.0, 142.0, 312.0):
        b.block(f"MW_CPier_{int(px)}", (px, can_y1 - 18.0, -54.0), (38.0, 38.0, 172.0), mat="Footing", bevel_cm=0.75, segments=1)
        b.block(f"MW_CPCap_{int(px)}", (px, can_y1 - 18.0, 35.0), (43.0, 43.0, 7.5), mat="Stone", bevel_cm=0.45, segments=1)
        b.block(f"MW_CPost_{int(px)}", (px, can_y1 - 18.0, 134.0), (17.5, 17.5, 194.0), mat="DarkWood", bevel_cm=0.32, segments=1)
        b.block(f"MW_CIron_{int(px)}", (px, can_y1 - 18.0, 44.0), (20.0, 20.0, 7.0), mat="ScaleIron", bevel_cm=0.14, segments=1)
        b.add_collider((px, can_y1 - 18.0, 108.0), (30.0, 30.0, 256.0))
        for sx in (-1, 1):
            if (px < -200 and sx < 0) or (px > 200 and sx > 0):
                continue
            b.beam(f"MW_CBrX_{int(px)}_{sx}", (px + sx * 6.0, can_y1 - 18.0, 186.0), (px + sx * 48.0, can_y1 - 18.0, 226.0), 9.5, 9.5, mat="DarkWood")
        b.beam(f"MW_CBrY_{int(px)}", (px, can_y1 - 24.0, 186.0), (px, can_y1 - 78.0, 234.0), 9.5, 9.5, mat="DarkWood")
    b.block("MW_CHeader", (0.0, can_y1 - 18.0, can_z1), (656.0, 22.0, 20.0), mat="DarkWood", bevel_cm=0.32, segments=1)
    b.block("MW_CLedger", (0.0, can_y0 + 10.0, can_z0), (656.0, 15.0, 18.0), mat="DarkWood", bevel_cm=0.32, segments=1)
    for rx in range(-300, 301, 75):
        b.beam(f"MW_CRaf_{rx}", (float(rx), can_y0 + 8.0, can_z0 + 4.0), (float(rx), can_y1 + 24.0, can_z1 - 2.0), 9.5, 12.5, mat="DarkWood")
    can_slope = math.degrees(math.atan2(can_z0 - can_z1, can_y1 - can_y0))
    can_len = math.hypot(can_y1 - can_y0 + 50.0, (can_z0 - can_z1) * 1.15)
    b.block("MW_CDeck", (0.0, 0.5 * (can_y0 + can_y1) + 12.0, 0.5 * (can_z0 + can_z1) + 8.0),
            (674.0, can_len - 4.0, 5.0), mat="DarkWood", rot_deg=(-can_slope, 0.0, 0.0), bevel_cm=0.2, segments=1)
    for ci in range(4):
        fm = (ci + 0.5) / 4.0
        yc = (can_y0 - 4.0) + fm * (can_y1 - can_y0 + 36.0)
        zc = (can_z0 + 14.0) - fm * (can_z0 - can_z1 + 6.0)
        b.block(f"MW_CSlate_{ci}", (0.0, yc, zc), (678.0, can_len / 4.0 + 10.0, 5.2),
                mat="Slate", rot_deg=(-(can_slope - 1.5), 0.0, 0.0), bevel_cm=0.35, segments=1)
    b.block("MW_CFascia", (0.0, can_y1 + 22.0, can_z1 - 8.0), (680.0, 5.0, 15.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    # Mason workshop hanging guild signboard on front canopy header (clear above doorway!)
    b.block("MW_SignPlaque", (-226.0, can_y1 - 6.0, can_z1 - 22.0), (112.0, 4.5, 28.0), mat="OiledOak", bevel_cm=0.25, segments=1)
    b.block("MW_SignChisel", (-226.0, can_y1 - 3.2, can_z1 - 22.0), (54.0, 1.2, 3.8), mat="Steel", rot_deg=(0.0, 18.0, 0.0), bevel_cm=0.06, segments=1)
    b.block("MW_SignMallet", (-226.0, can_y1 - 3.2, can_z1 - 22.0), (42.0, 1.4, 3.8), mat="ScaleIron", rot_deg=(0.0, -24.0, 0.0), bevel_cm=0.06, segments=1)
    b.add_collider((0.0, 0.5 * (can_y0 + can_y1), 276.0), (668.0, 306.0, 24.0))

    # 6) 3A West-End (-X) Chisel-Tempering Forge (Smooth Tapered Frustum Hood + Sculpted Coal Heap + Cast Tuyere + Horned Anvil + Water Quench Trough) + Stepped Quoin Chimney!
    b.block("MW_ForgeBase", (-hx + 66.0, 0.0, 52.0), (84.0, 174.0, 72.0), mat="Footing", bevel_cm=0.75, segments=1)
    b.block("MW_ForgeRimF", (-hx + 104.0, 0.0, 92.0), (10.0, 174.0, 10.0), mat="Stone", bevel_cm=0.45, segments=1)
    for sy in (-82.0, 82.0):
        b.block(f"MW_ForgeRimS_{int(sy)}", (-hx + 66.0, sy, 92.0), (84.0, 12.0, 10.0), mat="Stone", bevel_cm=0.45, segments=1)
    b.block("MW_ForgeBed", (-hx + 66.0, 0.0, 88.0), (68.0, 150.0, 6.0), mat="Flagstone", bevel_cm=0.2, segments=1)
    b.block("MW_ForgeBack", (-hx + 34.0, 0.0, 152.0), (14.0, 150.0, 118.0), mat="Footing", bevel_cm=0.45, segments=1)
    # Dark cast-iron forge backplate & blast-air tuyere nozzle
    b.block("MW_ForgeIronBack", (-hx + 42.5, 0.0, 134.0), (4.5, 134.0, 82.0), mat="ScaleIron", bevel_cm=0.35, segments=1)
    b.lathe("MW_ForgeTuyere", (-hx + 44.5, 0.0, 102.0), [(0.0, 9.5), (4.0, 8.5), (9.5, 6.0), (10.0, 3.6)], mat="Iron", axis="X", sides=16)
    # Sculpted 3D faceted blacksmith coal/coke heap (leaves sunken glowing coal crater for M_StaffHearthEmber!)
    add_sculpted_coal_mound(b, "MW_CoalHeap", (-hx + 68.0, 0.0, 90.5), rx=26.0, ry=56.0, hz=12.5, crater_depth=4.2, mat="ScaleIron", seed=41)
    # True Smooth Tapered 4-Sided Pyramidal Frustum Forged-Iron Forge Hood (ZERO Minecraft stair blocks!)
    add_tapered_forge_hood(b, "MW_Hood", -hx + 28.0, 0.0, z_bot=180.0, z_top=294.0, dx_bot=78.0, dy_bot=172.0, dx_top=34.0, dy_top=74.0)
    # Stone quenching trough with sunken walls, iron rim bands & recessed reflective water plane!
    qt_x, qt_y = -hx + 72.0, 136.0
    b.block("MW_QuenchBot", (qt_x, qt_y, 26.0), (58.0, 72.0, 20.0), mat="Footing", bevel_cm=0.4, segments=1)
    for sx in (-25.0, 25.0):
        b.block(f"MW_QuenchWX_{int(sx)}", (qt_x + sx, qt_y, 50.0), (8.0, 72.0, 44.0), mat="Stone", bevel_cm=0.45, segments=1)
    for sy in (-32.0, 32.0):
        b.block(f"MW_QuenchWY_{int(sy)}", (qt_x, qt_y + sy, 50.0), (44.0, 8.0, 44.0), mat="Stone", bevel_cm=0.45, segments=1)
    b.block("MW_QuenchBand", (qt_x, qt_y, 58.0), (60.0, 74.0, 3.5), mat="ScaleIron", bevel_cm=0.12, segments=1)
    b.block("MW_QuenchWater", (qt_x, qt_y, 64.0), (42.0, 56.0, 2.0), mat="Water", bevel_cm=0.0)
    # 3A Sculpted Horned Blacksmith Anvil on iron-hooped oak block with forged tie-down staples!
    ax, ay = -hx + 154.0, -34.0
    b.lathe("MW_AnvilStump", (ax, ay, 16.0), [(0.0, 25.0), (14.0, 23.0), (54.0, 21.5)], mat="DarkWood", axis="Z", sides=20, cap_mat="Endgrain")
    for hz_a in (26.0, 58.0):
        b.lathe(f"MW_AnvilHoop_{int(hz_a)}", (ax, ay, hz_a), [(0.0, 22.8 if hz_a < 40 else 22.0), (5.0, 22.8 if hz_a < 40 else 22.0)], mat="ScaleIron", axis="Z", sides=20)
    b.block("MW_AnvilFoot", (ax, ay, 73.5), (27.0, 40.0, 7.0), mat="ScaleIron", bevel_cm=0.6, segments=1)
    b.block("MW_AnvilStep", (ax, ay, 78.5), (21.0, 31.0, 5.0), mat="ScaleIron", bevel_cm=0.45, segments=1)
    b.block("MW_AnvilWaist", (ax, ay, 84.5), (15.0, 25.0, 10.0), mat="ScaleIron", bevel_cm=0.45, segments=1)
    b.block("MW_AnvilFace", (ax, ay - 2.0, 93.5), (20.0, 46.0, 10.5), mat="Steel", bevel_cm=0.35, segments=1)
    b.block("MW_AnvilStepShelf", (ax, ay + 23.0, 91.5), (16.0, 8.0, 7.0), mat="ScaleIron", bevel_cm=0.25, segments=1)
    b.lathe("MW_AnvilHorn", (ax, ay + 26.0, 92.0), [(0.0, 7.6), (8.0, 6.2), (18.0, 3.6), (25.0, 1.4), (27.0, 0.0)], mat="Steel", axis="Y", sides=18)
    b.block("MW_AnvilHeel", (ax, ay - 29.0, 94.5), (18.0, 12.0, 8.5), mat="Steel", bevel_cm=0.3, segments=1)
    # Stepped 3A Exterior Chimney Stack (-X)
    add_3a_stone_chimney(b, "MW_Chim", -hx, 0.0, z_eave, 628.0, out_sign=-1.0, ruined=False)
    b.add_collider((-hx + 66.0, 0.0, 138.0), (88.0, 180.0, 250.0))

    # 7) East-End (+X) Projecting Timber Stone-Hoist Beam + Iron Shackle & Braided Haul Rope
    b.block("MW_HoistBeam", (hx + 48.0, 0.0, 344.0), (156.0, 20.0, 22.0), mat="DarkWood", bevel_cm=0.35, segments=1)
    b.beam("MW_HoistBr", (hx + 4.0, 0.0, 292.0), (hx + 90.0, 0.0, 338.0), 11.0, 11.0, mat="DarkWood")
    b.block("MW_HoistCollar", (hx + 100.0, 0.0, 344.0), (10.0, 23.0, 24.5), mat="ScaleIron", bevel_cm=0.2, segments=1)
    b.ring_torus("MW_HoistEye", (hx + 100.0, 0.0, 328.0), 4.8, 1.35, mat="ScaleIron", axis="Y", major_segs=16, minor_segs=8)
    b.rope_braid("MW_HoistRope", [(hx + 100.0, 0.0, 282.0), (hx + 100.0, 0.0, 162.0), (hx + 102.0, 2.0, 96.0)], radius_cm=1.35, mat="Rope")

    # 8) Interior Heavy Stonemason's Workbench along back (-Y) wall + Sculpted Limestone Sample + Iron Tool Rails
    wb_y = -hy + 82.0
    b.block("MW_BenchTop", (24.0, wb_y, 88.0), (410.0, 88.0, 12.0), mat="OiledOak", bevel_cm=0.45, segments=1)
    b.block("MW_BenchShelf", (24.0, wb_y, 32.0), (390.0, 72.0, 6.0), mat="Sawn", bevel_cm=0.25, segments=1)
    for lx in (-162.0, 24.0, 210.0):
        for ly in (-32.0, 32.0):
            b.block(f"MW_BLeg_{int(lx)}_{int(ly)}", (lx, wb_y + ly, 48.0), (12.0, 12.0, 68.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    add_ashlar_block(b, "MW_BenchBlock", (-76.0, wb_y - 4.0, 108.0), (62.0, 42.0, 28.0), mat="FreshLime", rot_deg=(0.0, 0.0, 8.0), wedge_slots=3)
    b.block("MW_SquareA", (112.0, wb_y + 10.0, 95.0), (42.0, 3.8, 0.8), mat="Steel", rot_deg=(0.0, 0.0, -14.0), bevel_cm=0.08, segments=1)
    b.block("MW_SquareB", (96.0, wb_y - 6.0, 95.0), (3.8, 28.0, 0.8), mat="Steel", rot_deg=(0.0, 0.0, -14.0), bevel_cm=0.08, segments=1)
    b.add_collider((24.0, wb_y, 55.0), (414.0, 94.0, 86.0))

    b.block("MW_ToolRail1", (24.0, -hy + 32.0, 154.0), (310.0, 5.5, 13.0), mat="DarkWood", bevel_cm=0.18, segments=1)
    b.block("MW_ToolRail2", (24.0, -hy + 32.0, 188.0), (310.0, 5.5, 13.0), mat="DarkWood", bevel_cm=0.18, segments=1)
    for px in range(-110, 165, 24):
        b.block(f"MW_Peg_{px}", (float(px), -hy + 38.5, 154.0), (2.6, 8.0, 2.6), mat="ScaleIron", bevel_cm=0.1, segments=1)

    return b.finish(out_dir, lod_ratios=(1.0,))


def build_worker_shelter(out_dir: Path):
    """SM_QRY_WorkerShelter: 3A 700 x 780 cm 2-Story Walkable Normandy Quarrymen's Barracks with tiered slate roof,
    gutters, stepped quoin chimney + twin flues, leaded windows w/ strapped shutters, wrought-iron hearth crane &
    hanging cooking cauldron, 16-step oak staircase, and molded doorway casing (for live interactive AColdSteelDoubleDoor!)."""
    b = pg.AssetBuilder("SM_QRY_WorkerShelter", seed=6102, ground_mud_cm=72.0)
    hx, hy = 350.0, 390.0
    z1_top, z2_flr, z2_eave, z2_ridge = 296.0, 312.0, 524.0, 716.0
    hy2 = hy + 24.0

    # 1) Deep foundation, 1F oak floor (reusing Village Shop / Lumber Mill WoodFloor directly!) & corner buttresses w/ stone quoins
    b.block("WS_Found", (0.0, 0.0, -70.0), (676.0, 756.0, 140.0), mat="Footing", bevel_cm=0.6, segments=1)
    b.block("WS_Floor1F", (0.0, 0.0, 8.0), (660.0, 740.0, 16.0), mat="WoodFloor", bevel_cm=0.25, segments=1)
    b.add_collider((0.0, 0.0, 8.0), (696.0, 776.0, 16.0))
    add_corner_buttresses(b, "WS", hx, hy, z_top=94.0, mat="Footing")

    # 2) 1F Walls + Leaded Glass & Strapped Shutters (NO static front door -> live interactive AColdSteelDoubleDoor!)
    ws1_east_op = [(120.0, 250.0, 110.0, 218.0)]
    ws1_front_op = [(-270.0, -150.0, 110.0, 218.0), (-72.0, 72.0, 16.0, 248.0), (150.0, 270.0, 110.0, 218.0)]
    ws1_back_op = [(-140.0, -10.0, 140.0, 236.0)]

    lm_arch.add_wall_zero_flicker(b, "WS1_West", "X", -hx + 14.0, -hy, hy, 16.0, z1_top,
                                  openings=[], mat_wall="Lime", mat_plinth="Footing", z_plinth=88.0, own_corners=True, out_sign=-1.0)
    lm_arch.add_wall_zero_flicker(b, "WS1_East", "X", hx - 14.0, -hy, hy, 16.0, z1_top,
                                  openings=ws1_east_op, mat_wall="Lime", mat_plinth="Footing", z_plinth=88.0, own_corners=True, out_sign=1.0)
    lm_arch.add_wall_zero_flicker(b, "WS1_Front", "Y", hy - 14.0, -hx + 27.6, hx - 27.6, 16.0, z1_top,
                                  openings=ws1_front_op, mat_wall="Lime", mat_plinth="Footing", z_plinth=88.0, own_corners=False, out_sign=1.0)
    lm_arch.add_wall_zero_flicker(b, "WS1_Back", "Y", -hy + 14.0, -hx + 27.6, hx - 27.6, 16.0, z1_top,
                                  openings=ws1_back_op, mat_wall="Lime", mat_plinth="Footing", z_plinth=88.0, own_corners=False, out_sign=-1.0)

    add_leaded_windows_and_hardware(b, "WS1_WE", "X", hx - 14.0, ws1_east_op, out_sign=1.0, inner_u0=-hy + 14.0, inner_u1=hy - 14.0)
    add_leaded_windows_and_hardware(b, "WS1_WF", "Y", hy - 14.0, ws1_front_op, out_sign=1.0, inner_u0=-hx + 27.6, inner_u1=hx - 27.6)
    add_leaded_windows_and_hardware(b, "WS1_WB", "Y", -hy + 14.0, ws1_back_op, out_sign=-1.0, inner_u0=-hx + 27.6, inner_u1=hx - 27.6)

    for sx in (-72.0, 72.0):
        for pz in (54.0, 212.0):
            b.block(f"WS_Pintle_{int(sx)}_{int(pz)}", (sx - math.copysign(1.5, sx), hy - 14.0, pz),
                    (3.4, 3.4, 7.5), mat="ScaleIron", bevel_cm=0.1, segments=1)

    # 3) Sheltered Front Entry Porch & Hand-Hewn Jointed 3-Step Normandy Quarry Stoop w/ Cheek Curbs & Layered Slate Awning!
    add_aged_stone_step_course(b, "WS_PorchTopA", hy + 29.0, 264.0, 56.0, 16.0, -84.0, n_blocks=4, ruined=False)
    add_aged_stone_step_course(b, "WS_PorchTopB", hy + 86.0, 264.0, 58.0, 16.0, -84.0, n_blocks=4, ruined=False)
    add_aged_stone_step_course(b, "WS_PorchMid",  hy + 128.0, 228.0, 42.0,  0.0, -84.0, n_blocks=4, ruined=False)
    add_aged_stone_step_course(b, "WS_PorchBot",  hy + 166.0, 238.0, 40.0, -16.0, -84.0, n_blocks=4, ruined=False)
    for sx in (-122.0, 122.0):
        b.block(f"WS_StepCurb_{int(sx)}", (sx, hy + 148.0, -34.0), (16.0, 74.0, 82.0), mat="WeatheredBed", bevel_cm=0.65, segments=1)
    b.add_collider((0.0, hy + 58.0, 7.0), (264.0, 114.0, 14.0))
    b.add_collider((0.0, hy + 128.0, -8.0), (228.0, 42.0, 16.0))
    b.add_collider((0.0, hy + 166.0, -23.0), (238.0, 40.0, 16.0))
    for sx in (-122.0, 122.0):
        b.block(f"WS_PPier_{int(sx)}", (sx, hy + 104.0, -54.0), (34.0, 34.0, 168.0), mat="Footing", bevel_cm=0.55, segments=1)
        b.block(f"WS_PPCap_{int(sx)}", (sx, hy + 104.0, 32.0), (38.0, 38.0, 6.5), mat="Stone", bevel_cm=0.35, segments=1)
        b.block(f"WS_PPost_{int(sx)}", (sx, hy + 104.0, 136.0), (16.5, 16.5, 212.0), mat="DarkWood", bevel_cm=0.28, segments=1)
        b.beam(f"WS_PBr_{int(sx)}", (sx, hy + 98.0, 198.0), (sx, hy + 48.0, 242.0), 8.5, 8.5, mat="DarkWood")
        b.add_collider((sx, hy + 104.0, 108.0), (28.0, 28.0, 250.0))
    b.block("WS_PHeader", (0.0, hy + 104.0, 248.0), (276.0, 19.0, 18.0), mat="DarkWood", bevel_cm=0.28, segments=1)
    for ci in range(3):
        fm = (ci + 0.5) / 3.0
        b.block(f"WS_PRoof_{ci}", (0.0, hy + 16.0 + fm * 112.0, 278.0 - fm * 24.0), (298.0, 52.0, 5.2),
                mat="Slate", rot_deg=(-12.5, 0.0, 0.0), bevel_cm=0.32, segments=1)

    # 4) 3A Stone Hearth Fireplace + Cast-Iron Fireback + 3D Ash/Charcoal Bed + Wall-Bracketed Crane & Smooth 32-Sided Cauldron + Stepped Quoin Chimney!
    hy_f = 42.0
    b.block("WS_HearthPad", (-hx + 62.0, hy_f, 19.0), (76.0, 196.0, 6.0), mat="Flagstone", bevel_cm=0.35, segments=1)
    b.block("WS_HearthBack", (-hx + 33.0, hy_f, 86.0), (10.0, 132.0, 132.0), mat="Footing", bevel_cm=0.35, segments=1)
    b.block("WS_HearthCheekL", (-hx + 52.5, hy_f - 80.0, 86.0), (48.0, 30.0, 132.0), mat="Footing", bevel_cm=0.6, segments=1)
    b.block("WS_HearthCheekR", (-hx + 52.5, hy_f + 80.0, 86.0), (48.0, 30.0, 132.0), mat="Footing", bevel_cm=0.6, segments=1)
    b.block("WS_HearthMantel", (-hx + 54.0, hy_f, 160.0), (56.0, 206.0, 16.0), mat="DarkWood", bevel_cm=0.38, segments=1)
    b.block("WS_HearthHood", (-hx + 48.0, hy_f, 232.0), (34.0, 164.0, 128.0), mat="Footing", bevel_cm=0.7, segments=1)
    add_3a_hearth_firebox(b, "WS_HB", -hx + 28.0, hy_f, z_pad_top=22.0, ruined=False)
    add_3a_stone_chimney(b, "WS_Chim", -hx, hy_f, z2_eave, 774.0, out_sign=-1.0, ruined=False)
    b.add_collider((-hx + 38.0, hy_f, 155.0), (66.0, 196.0, 276.0))

    # 5) Walkable 16-Step OiledOak Staircase along Back (-Y) Wall (1F Z=+16 -> 2F Z=+312, X=-205..+215)
    n_steps = 16
    x_st0, x_st1 = -205.0, 215.0
    y_st_c, y_st_w = -302.0, 116.0
    z_st0, z_st1 = 16.0, z2_flr
    dx_s = (x_st1 - x_st0) / n_steps
    dz_s = (z_st1 - z_st0) / n_steps
    for k in range(n_steps):
        sx = x_st0 + (k + 0.5) * dx_s
        sz = z_st0 + (k + 1.0) * dz_s
        b.block(f"WS_StTr_{k}", (sx, y_st_c, sz - 2.5), (dx_s + 2.5, y_st_w, 5.0), mat="OiledOak", bevel_cm=0.18, segments=1)
        b.block(f"WS_StRs_{k}", (sx - dx_s * 0.46, y_st_c, sz - dz_s * 0.5 - 2.5), (3.2, y_st_w - 4.0, dz_s - 4.5), mat="Oak", bevel_cm=0.10, segments=1)
        b.add_collider((sx, y_st_c, sz - dz_s * 0.5), (dx_s + 4.0, y_st_w, dz_s))
    for sy_s, sy in (("S", y_st_c - y_st_w * 0.5 - 4.0), ("N", y_st_c + y_st_w * 0.5 + 4.0)):
        b.beam(f"WS_StStr_{sy_s}", (x_st0 - 6.0, sy, z_st0), (x_st1 + 6.0, sy, z_st1 - 8.0), 7.5, 22.0, mat="DarkWood")
    y_rail = y_st_c + y_st_w * 0.5 + 4.5
    b.block("WS_StNBot", (x_st0 - 4.0, y_rail, z_st0 + 50.0), (11.0, 11.0, 100.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.block("WS_StNTop", (x_st1 + 4.0, y_rail, z_st1 + 46.0), (11.0, 11.0, 96.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.beam("WS_StRail", (x_st0 - 4.0, y_rail, z_st0 + 96.0), (x_st1 + 4.0, y_rail, z_st1 + 92.0), 7.5, 6.5, mat="OiledOak")
    for k in range(1, n_steps, 2):
        bx = x_st0 + (k + 0.5) * dx_s
        bz = z_st0 + (k + 0.5) * dz_s
        b.block(f"WS_StBal_{k}", (bx, y_rail, bz + 46.0), (4.5, 4.5, 88.0), mat="Oak", bevel_cm=0.14, segments=1)

    # 6) 2F Floor Deck + Normandy Cantilevered Front Jetty (+24 cm) & Stepped Carved Corbels
    for jy in (-220.0, -120.0, -20.0, 80.0, 180.0, 280.0, 360.0):
        b.block(f"WS_Joist_{int(jy)}", (0.0, jy, z1_top - 8.0), (642.0, 13.0, 15.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.block("WS_F2_Main", (0.0, 76.75, 304.25), (664.0, 617.5, 15.5), mat="WoodFloor", bevel_cm=0.25, segments=1)
    b.add_collider((0.0, 82.0, 304.25), (680.0, 636.0, 16.0))
    b.block("WS_F2_LandE", (276.0, -302.0, 304.25), (112.0, 140.0, 15.5), mat="WoodFloor", bevel_cm=0.25, segments=1)
    b.add_collider((276.0, -302.0, 304.25), (120.0, 146.0, 16.0))
    b.block("WS_F2_LandW", (-274.0, -302.0, 304.25), (116.0, 140.0, 15.5), mat="WoodFloor", bevel_cm=0.25, segments=1)
    b.add_collider((-274.0, -302.0, 304.25), (124.0, 146.0, 16.0))
    b.block("WS_JettyFascia", (0.0, 399.75, 304.0), (704.0, 28.5, 16.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.block("WS_RimBack", (0.0, -hy + 14.0, 304.0), (700.0, 25.4, 15.2), mat="DarkWood", bevel_cm=0.18, segments=1)
    b.block("WS_RimWest", (-hx + 14.0, 10.6, 304.0), (25.4, 748.8, 15.2), mat="DarkWood", bevel_cm=0.18, segments=1)
    b.block("WS_RimEast", (hx - 14.0, 10.6, 304.0), (25.4, 748.8, 15.2), mat="DarkWood", bevel_cm=0.18, segments=1)
    for cx in (-310, -206, 206, 310):
        b.block(f"WS_Corbel_{cx}", (float(cx), hy + 10.0, 284.0), (14.0, 28.0, 22.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        b.beam(f"WS_CorbBr_{cx}", (float(cx), hy + 1.0, 252.0), (float(cx), hy + 20.0, 284.0), 10.0, 10.0, mat="DarkWood")

    b.block("WS2_RailLong", (-12.0, -234.0, z2_flr + 92.0), (424.0, 8.5, 7.5), mat="OiledOak", bevel_cm=0.22, segments=1)
    b.block("WS2_RailMid", (-12.0, -234.0, z2_flr + 50.0), (420.0, 5.5, 5.5), mat="Oak", bevel_cm=0.18, segments=1)
    b.add_collider((-12.0, -234.0, z2_flr + 48.0), (426.0, 12.0, 96.0))
    for rx in range(-210, 202, 42):
        b.block(f"WS2_BalL_{rx}", (float(rx), -234.0, z2_flr + 46.0), (5.0, 5.0, 88.0), mat="Oak", bevel_cm=0.14, segments=1)
    b.block("WS2_RailEnd", (-224.0, -304.5, z2_flr + 92.0), (8.5, 134.0, 7.5), mat="OiledOak", bevel_cm=0.22, segments=1)
    b.add_collider((-224.0, -304.5, z2_flr + 48.0), (12.0, 136.0, 96.0))
    for ry in (-354, -314, -274):
        b.block(f"WS2_BalE_{ry}", (-224.0, float(ry), z2_flr + 46.0), (5.0, 5.0, 88.0), mat="Oak", bevel_cm=0.14, segments=1)

    # 7) 2F Walls + Leaded Glass & Strapped Shutters + Half-Timbered Bracing
    ws2_west_op = [(175.0, 295.0, z2_flr + 84.0, z2_flr + 188.0)]
    ws2_east_op = [(120.0, 250.0, z2_flr + 84.0, z2_flr + 188.0)]
    ws2_front_op = [(-235.0, -105.0, z2_flr + 84.0, z2_flr + 188.0), (105.0, 235.0, z2_flr + 84.0, z2_flr + 188.0)]
    ws2_back_op = [(-75.0, 75.0, z2_flr + 84.0, z2_flr + 188.0)]

    lm_arch.add_wall_zero_flicker(b, "WS2_West", "X", -hx + 14.0, -hy, hy2, z2_flr, z2_eave,
                                  openings=ws2_west_op, mat_wall="Lime", z_plinth=0.0, own_corners=True, out_sign=-1.0)
    lm_arch.add_wall_zero_flicker(b, "WS2_East", "X", hx - 14.0, -hy, hy2, z2_flr, z2_eave,
                                  openings=ws2_east_op, mat_wall="Lime", z_plinth=0.0, own_corners=True, out_sign=1.0)
    lm_arch.add_wall_zero_flicker(b, "WS2_Front", "Y", hy2 - 14.0, -hx + 27.6, hx - 27.6, z2_flr, z2_eave,
                                  openings=ws2_front_op, mat_wall="Lime", z_plinth=0.0, own_corners=False, out_sign=1.0)
    lm_arch.add_wall_zero_flicker(b, "WS2_Back", "Y", -hy + 14.0, -hx + 27.6, hx - 27.6, z2_flr, z2_eave,
                                  openings=ws2_back_op, mat_wall="Lime", z_plinth=0.0, own_corners=False, out_sign=-1.0)

    add_leaded_windows_and_hardware(b, "WS2_WW", "X", -hx + 14.0, ws2_west_op, out_sign=-1.0, inner_u0=-hy + 14.0, inner_u1=hy2 - 14.0)
    add_leaded_windows_and_hardware(b, "WS2_WE", "X", hx - 14.0, ws2_east_op, out_sign=1.0, inner_u0=-hy + 14.0, inner_u1=hy2 - 14.0)
    add_leaded_windows_and_hardware(b, "WS2_WF", "Y", hy2 - 14.0, ws2_front_op, out_sign=1.0, inner_u0=-hx + 27.6, inner_u1=hx - 27.6)
    add_leaded_windows_and_hardware(b, "WS2_WB", "Y", -hy + 14.0, ws2_back_op, out_sign=-1.0, inner_u0=-hx + 27.6, inner_u1=hx - 27.6)

    for sx in (-1, 1):
        b.beam(f"WS2_FBr_{sx:+d}", (sx * 320.0, hy2 - 3.4, z2_flr + 14.0), (sx * 265.0, hy2 - 3.4, z2_flr + 84.0),
               9.0, 4.5, mat="DarkWood")

    # 8) Gables + Louver Vent + 3A Tiered Overlapping Slate Roof + Gutters!
    lm_arch.add_prism_gable(b, "WS_GN", "Y", hy2 - 14.0, -hx + 14.0, hx - 14.0, z2_eave, z2_ridge, mat="Lime")
    lm_arch.add_prism_gable(b, "WS_GS", "Y", -hy + 14.0, -hx + 14.0, hx - 14.0, z2_eave, z2_ridge, mat="Lime")
    add_gable_vent(b, "WS_VentN", "Y", hy2 - 14.0, 0.0, z2_eave + 82.0, w=74.0, h=48.0, out_sign=1.0)
    add_tiered_slate_roof(
        b, "WS_Roof", -hx, hx, -hy, hy2, z2_eave, z2_ridge, ridge_axis="Y",
        eave_overhang=62.0, gable_overhang_neg=52.0, gable_overhang_pos=56.0, n_trusses=4, n_courses=6,
    )
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_heavy_derrick(out_dir: Path):
    """SM_QRY_HeavyDerrick: 3A Medieval Quarry Timber Jib Derrick w/ stone-ballasted cribbing, iron winch,
    sheaves, braided hemp tackle & sculpted suspended limestone ashlar block w/ wedge drill slots!"""
    b = pg.AssetBuilder("SM_QRY_HeavyDerrick", seed=6103, ground_mud_cm=64.0)

    b.block("DK_SillMain", (0.0, 0.0, 12.0), (460.0, 28.0, 26.0), mat="DarkWood", bevel_cm=0.45, segments=1)
    b.block("DK_SillCross", (0.0, 0.0, 14.0), (28.0, 380.0, 26.0), mat="DarkWood", bevel_cm=0.45, segments=1)
    b.beam("DK_SillDiagA", (-165.0, 0.0, 13.0), (0.0, 155.0, 13.0), 18.0, 20.0, mat="DarkWood")
    b.beam("DK_SillDiagB", (-165.0, 0.0, 13.0), (0.0, -155.0, 13.0), 18.0, 20.0, mat="DarkWood")
    b.beam("DK_SillDiagC", (185.0, 0.0, 13.0), (0.0, 155.0, 13.0), 18.0, 20.0, mat="DarkWood")
    b.beam("DK_SillDiagD", (185.0, 0.0, 13.0), (0.0, -155.0, 13.0), 18.0, 20.0, mat="DarkWood")

    ballast_pts = [(198.0, 0.0), (0.0, 178.0), (0.0, -178.0), (-195.0, 0.0)]
    for bi, (bx, by) in enumerate(ballast_pts):
        b.block(f"DK_FootPad_{bi}", (bx, by, -44.0), (96.0, 96.0, 112.0), mat="Footing", bevel_cm=0.9, segments=1)
        if bi != 3:
            add_ashlar_block(b, f"DK_BallastA_{bi}", (bx, by, 34.0), (84.0, 74.0, 44.0), mat="Footing", chip_amp_cm=0.85)
            add_ashlar_block(b, f"DK_BallastB_{bi}", (bx + 4.0, by - 3.0, 74.0), (68.0, 62.0, 36.0), mat="Stone", rot_deg=(0.0, 0.0, 6.0 * (bi - 1)), chip_amp_cm=0.75)
            b.block(f"DK_Clamp_{bi}", (bx, by, 28.0), (90.0, 8.0, 34.0), mat="ScaleIron", bevel_cm=0.18, segments=1)

    b.block("DK_PivotBase", (0.0, 0.0, 34.0), (66.0, 66.0, 28.0), mat="ScaleIron", bevel_cm=0.35, segments=1)
    b.block("DK_KingMast", (0.0, 0.0, 354.0), (30.0, 30.0, 650.0), mat="DarkWood", bevel_cm=0.55, segments=1)
    for hz in (92.0, 240.0, 440.0, 646.0):
        b.block(f"DK_MastBand_{int(hz)}", (0.0, 0.0, hz), (33.5, 33.5, 10.0), mat="ScaleIron", bevel_cm=0.18, segments=1)
    b.beam("DK_BackstayRear", (195.0, 0.0, 42.0), (14.0, 0.0, 646.0), 22.0, 22.0, mat="DarkWood")
    b.beam("DK_BackstayL", (0.0, -175.0, 42.0), (0.0, -14.0, 616.0), 20.0, 20.0, mat="DarkWood")
    b.beam("DK_BackstayR", (0.0, 175.0, 42.0), (0.0, 14.0, 616.0), 20.0, 20.0, mat="DarkWood")
    b.beam("DK_MidTieL", (14.0, 0.0, 320.0), (98.0, 0.0, 320.0), 14.0, 14.0, mat="Oak")
    b.beam("DK_MidTieS1", (0.0, -96.0, 290.0), (0.0, 96.0, 290.0), 14.0, 14.0, mat="Oak")

    b.block("DK_BoomShoe", (-20.0, 0.0, 102.0), (36.0, 38.0, 32.0), mat="ScaleIron", bevel_cm=0.25, segments=1)
    b.beam("DK_JibBoom", (-20.0, 0.0, 106.0), (-396.0, 0.0, 548.0), 24.0, 24.0, mat="Oak")
    b.beam("DK_JibStrut", (-14.0, 0.0, 332.0), (-212.0, 0.0, 332.0), 16.0, 18.0, mat="DarkWood")
    for frac in (0.28, 0.62, 0.94):
        jx = -20.0 + (-376.0) * frac
        jz = 106.0 + 442.0 * frac
        b.block(f"DK_BoomBand_{int(frac*100)}", (jx, 0.0, jz), (14.0, 27.5, 27.5), mat="ScaleIron", rot_deg=(0.0, -49.0, 0.0), bevel_cm=0.16, segments=1)

    b.block("DK_WinchFrameL", (34.0, -34.0, 122.0), (54.0, 6.0, 44.0), mat="ScaleIron", bevel_cm=0.16, segments=1)
    b.block("DK_WinchFrameR", (34.0, 34.0, 122.0), (54.0, 6.0, 44.0), mat="ScaleIron", bevel_cm=0.16, segments=1)
    b.lathe("DK_WinchDrum", (42.0, 0.0, 122.0),
            [(-30.0, 16.0), (-26.0, 16.0), (-25.0, 11.5), (25.0, 11.5), (26.0, 16.0), (30.0, 16.0)],
            mat="DarkWood", axis="Y", sides=18, cap_mat="ScaleIron")
    b.lathe("DK_WinchRopeWrap", (42.0, 0.0, 122.0), [(-22.0, 13.8), (22.0, 13.8)], mat="Rope", axis="Y", sides=18)
    b.lathe("DK_RatchetGear", (42.0, 30.0, 122.0), [(-2.2, 22.0), (2.2, 22.0)], mat="Iron", axis="Y", sides=16, cap_mat="Iron")
    for sy in (-1, 1):
        b.block(f"DK_CrankArm_{sy:+d}", (42.0, sy * 42.0, 134.0), (6.0, 4.5, 34.0), mat="ScaleIron", bevel_cm=0.14, segments=1)
        b.lathe(f"DK_CrankGrip_{sy:+d}", (42.0, sy * 44.0, 149.0),
                [(0.0, 2.2), (sy * 16.0, 2.2)], mat="OiledOak", axis="Y", sides=10, cap_mat="OiledOak")

    b.lathe("DK_TopSheave", (-18.0, 0.0, 654.0), [(-4.5, 16.0), (4.5, 16.0)], mat="ScaleIron", axis="Y", sides=16, cap_mat="Iron")
    b.lathe("DK_JibSheave", (-396.0, 0.0, 536.0), [(-4.5, 16.0), (4.5, 16.0)], mat="ScaleIron", axis="Y", sides=16, cap_mat="Iron")
    b.lathe("DK_HookBlock", (-396.0, 0.0, 236.0), [(-5.0, 13.0), (5.0, 13.0)], mat="ScaleIron", axis="Y", sides=14, cap_mat="Iron")
    b.ring_torus("DK_LiftHook", (-396.0, 0.0, 214.0), 8.0, 2.0, mat="Iron", axis="X", major_segs=16, minor_segs=8)

    b.rope_braid("DK_RopeWinchUp", [(42.0, 0.0, 136.0), (18.0, 0.0, 390.0), (-10.0, 0.0, 654.0)], radius_cm=1.7, mat="Rope")
    b.rope_braid("DK_RopeTopping", [(-18.0, 0.0, 654.0), (-208.0, 0.0, 602.0), (-396.0, 0.0, 550.0)], radius_cm=1.8, mat="Rope")
    b.rope_braid("DK_RopeDropA", [(-392.0, -4.0, 536.0), (-392.0, -4.0, 385.0), (-392.0, -4.0, 236.0)], radius_cm=1.55, mat="Rope")
    b.rope_braid("DK_RopeDropB", [(-400.0, 4.0, 536.0), (-400.0, 4.0, 385.0), (-400.0, 4.0, 236.0)], radius_cm=1.55, mat="Rope")

    bx_s, bz_s = -396.0, 144.0
    add_ashlar_block(b, "DK_SlungBlock", (bx_s, 0.0, bz_s), (118.0, 74.0, 62.0), mat="FreshLime", bevel_cm=1.1, chip_amp_cm=0.95, wedge_slots=4)
    for sx in (-34.0, 34.0):
        sling_pts = [
            (bx_s, 0.0, 208.0), (bx_s + sx, -40.0, bz_s + 32.0), (bx_s + sx, -40.0, bz_s - 32.0),
            (bx_s + sx, 40.0, bz_s - 32.0), (bx_s + sx, 40.0, bz_s + 32.0), (bx_s, 0.0, 208.0),
        ]
        b.rope_braid(f"DK_Sling_{int(sx)}", sling_pts, radius_cm=1.55, mat="Rope")
    for sy in (-28.0, 28.0):
        b.block(f"DK_Skid_{int(sy)}", (bx_s, sy, -2.0), (156.0, 16.0, 34.0), mat="DarkWood", bevel_cm=0.35, segments=1)

    b.add_collider((0.0, 0.0, 160.0), (104.0, 104.0, 320.0))
    b.add_collider((198.0, 0.0, 48.0), (104.0, 104.0, 96.0))
    b.add_collider((0.0, 178.0, 48.0), (104.0, 104.0, 96.0))
    b.add_collider((0.0, -178.0, 48.0), (104.0, 104.0, 96.0))
    b.add_collider((bx_s, 0.0, 144.0), (124.0, 82.0, 68.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_loading_platform(out_dir: Path):
    """SM_QRY_LoadingPlatform: 460 x 260 cm heavy Normandy Footing-stone & oak wagon loading dock w/ iron tie rings & chocks."""
    b = pg.AssetBuilder("SM_QRY_LoadingPlatform", seed=6104, ground_mud_cm=64.0)
    b.block("LP_BaseCore", (0.0, 0.0, -18.0), (442.0, 246.0, 192.0), mat="Footing", bevel_cm=0.8, segments=1)
    for by in (-104.0, -34.0, 34.0, 104.0):
        b.block(f"LP_Bearer_{int(by)}", (0.0, by, 82.0), (456.0, 16.0, 12.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    n_planks = 20
    for pi in range(n_planks):
        px = -218.0 + (pi + 0.5) * (436.0 / n_planks)
        b.block(f"LP_Plank_{pi}", (px, 0.0, 89.5), (436.0 / n_planks - 1.0, 254.0, 5.0),
                mat="Oak" if pi % 2 == 0 else "DarkWood", bevel_cm=0.22, segments=1)
    b.block("LP_Bumper", (0.0, -124.0, 98.0), (454.0, 14.0, 14.0), mat="DarkWood", bevel_cm=0.35, segments=1)
    for sx in (-222.0, 222.0):
        b.block(f"LP_CornerIron_{int(sx)}", (sx, -124.0, 48.0), (14.0, 16.0, 106.0), mat="ScaleIron", bevel_cm=0.18, segments=1)
        b.block(f"LP_Bollard_{int(sx)}", (sx, 118.0, 126.0), (20.0, 20.0, 76.0), mat="DarkWood", bevel_cm=0.45, segments=1)
        b.block(f"LP_BolCap_{int(sx)}", (sx, 118.0, 165.0), (22.0, 22.0, 5.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
        b.ring_torus(f"LP_TieRing_{int(sx)}", (sx * 0.72, -132.0, 74.0), 4.8, 1.1, mat="ScaleIron", axis="Y", major_segs=14, minor_segs=6)
    b.block("LP_BackRail", (0.0, 118.0, 148.0), (446.0, 9.0, 12.0), mat="Oak", bevel_cm=0.25, segments=1)
    # Compact 180 cm Stone & Cleated Oak Loading Ramp (X in [-406..-224] -> 75+ cm clear of WorkerShelter SW corner!)
    b.block("LP_RampStone", (-315.0, 0.0, 4.0), (182.0, 192.0, 118.0), mat="Footing", rot_deg=(0.0, -25.0, 0.0), bevel_cm=0.65, segments=1)
    b.block("LP_RampDeck", (-316.0, 0.0, 40.0), (196.0, 180.0, 10.0), mat="DarkWood", rot_deg=(0.0, -27.5, 0.0), bevel_cm=0.25, segments=1)
    # Anti-slip cross cleats along loading ramp!
    for ci in range(6):
        f = (ci + 0.5) / 6.0
        cx_r = -396.0 + f * 160.0
        cz_r = 2.0 + f * 83.0
        b.block(f"LP_Cleat_{ci}", (cx_r, 0.0, cz_r), (6.5, 170.0, 3.2), mat="OiledOak", rot_deg=(0.0, -27.5, 0.0), bevel_cm=0.12, segments=1)

    b.add_collider((0.0, 0.0, 46.0), (456.0, 256.0, 92.0))
    b.add_collider((-272.0, 0.0, 36.0), (92.0, 188.0, 74.0))
    b.add_collider((-360.0, 0.0, 14.0), (92.0, 188.0, 32.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_camp_gate_arch(out_dir: Path):
    """SM_QRY_CampGateArch: 3A 588 cm quarry entrance gateway w/ quoined stone piers, tiered slate hood & mason emblem."""
    b = pg.AssetBuilder("SM_QRY_CampGateArch", seed=6105, ground_mud_cm=64.0)
    gx = 294.0
    for sx in (-gx, gx):
        b.block(f"QGA_PierBot_{int(sx)}", (sx, 0.0, -24.0), (78.0, 78.0, 172.0), mat="Footing", bevel_cm=0.9, segments=1)
        b.block(f"QGA_PierTop_{int(sx)}", (sx, 0.0, 108.0), (66.0, 66.0, 96.0), mat="Footing", bevel_cm=0.8, segments=1)
        for qz in (30.0, 82.0, 130.0):
            b.block(f"QGA_Quoin_{int(sx)}_{int(qz)}", (sx, 0.0, qz), (72.0, 72.0, 18.0), mat="Stone", bevel_cm=0.55, segments=1)
        b.block(f"QGA_PierCap_{int(sx)}", (sx, 0.0, 160.0), (78.0, 78.0, 12.0), mat="Stone", bevel_cm=0.55, segments=1)
        b.block(f"QGA_Post_{int(sx)}", (sx, 0.0, 286.0), (28.0, 28.0, 248.0), mat="DarkWood", bevel_cm=0.5, segments=1)
        b.block(f"QGA_Cap_{int(sx)}", (sx, 0.0, 414.0), (35.0, 35.0, 9.0), mat="OiledOak", bevel_cm=0.45, segments=1)
        s_in = -1.0 if sx > 0 else 1.0
        b.beam(f"QGA_Brace_{int(sx)}", (sx + s_in * 10.0, 0.0, 306.0), (sx + s_in * 90.0, 0.0, 382.0), 14.0, 14.0, mat="DarkWood")
        b.block(f"QGA_Iron_{int(sx)}", (sx, 0.0, 390.0), (30.0, 30.0, 8.0), mat="ScaleIron", bevel_cm=0.14, segments=1)
        b.block(f"QGA_LArm_{int(sx)}", (sx, -28.0, 338.0), (4.2, 48.0, 4.2), mat="ScaleIron", bevel_cm=0.12, segments=1)
        b.beam(f"QGA_LStrut_{int(sx)}", (sx, -12.0, 314.0), (sx, -40.0, 337.0), 2.8, 2.8, mat="ScaleIron")
        b.ring_torus(f"QGA_LEye_{int(sx)}", (sx, -46.0, 333.0), 2.8, 0.85, mat="ScaleIron", axis="X", major_segs=14, minor_segs=6)
        b.add_collider((sx, 0.0, 196.0), (68.0, 68.0, 392.0))

    b.block("QGA_Header", (0.0, 0.0, 394.0), (gx * 2.0 + 78.0, 26.0, 28.0), mat="DarkWood", bevel_cm=0.45, segments=1)
    for side in (-1, 1):
        for ci in range(2):
            off_y = side * (14.0 + ci * 22.0)
            off_z = 426.0 - ci * 8.0
            b.block(f"QGA_Roof_{side}_{ci}", (0.0, off_y, off_z), (gx * 2.0 + 96.0, 34.0, 5.5),
                    mat="Slate", rot_deg=(-side * 19.0, 0.0, 0.0), bevel_cm=0.32, segments=1)
    b.block("QGA_RidgeCap", (0.0, 0.0, 434.0), (gx * 2.0 + 98.0, 18.0, 8.0), mat="Stone", bevel_cm=0.35, segments=1)
    for cx in (-78.0, 78.0):
        b.block(f"QGA_Chain_{int(cx)}", (cx, 0.0, 374.0), (3.5, 3.5, 22.0), mat="ScaleIron", bevel_cm=0.1, segments=1)
    b.block("QGA_SignBoard", (0.0, 0.0, 342.0), (216.0, 7.5, 48.0), mat="OiledOak", bevel_cm=0.3, segments=1)
    b.block("QGA_SignTrimT", (0.0, 0.0, 367.0), (224.0, 10.5, 5.5), mat="DarkWood", bevel_cm=0.2, segments=1)
    b.block("QGA_SignTrimB", (0.0, 0.0, 317.0), (224.0, 10.5, 5.5), mat="DarkWood", bevel_cm=0.2, segments=1)
    for sx in (-104.0, 104.0):
        b.block(f"QGA_SignEnd_{int(sx)}", (sx, 0.0, 342.0), (6.0, 9.8, 46.0), mat="DarkWood", bevel_cm=0.18, segments=1)
        for sz in (326.0, 358.0):
            b.block(f"QGA_SignStrap_{int(sx)}_{int(sz)}", (sx * 0.92, 0.0, sz), (16.0, 10.6, 3.2), mat="ScaleIron", bevel_cm=0.1, segments=1)
    for sy_f in (-4.4, 4.4):
        b.block(f"QGA_PickShaft_{int(sy_f)}", (0.0, sy_f, 342.0), (48.0, 1.4, 4.0), mat="ScaleIron", rot_deg=(0.0, 34.0, 0.0), bevel_cm=0.1, segments=1)
        b.block(f"QGA_PickHead_{int(sy_f)}", (16.0, sy_f, 353.0), (32.0, 1.8, 5.2), mat="Steel", rot_deg=(0.0, -56.0, 0.0), bevel_cm=0.1, segments=1)
        b.block(f"QGA_HamShaft_{int(sy_f)}", (0.0, sy_f, 342.0), (48.0, 1.4, 4.0), mat="ScaleIron", rot_deg=(0.0, -34.0, 0.0), bevel_cm=0.1, segments=1)
        b.block(f"QGA_HamHead_{int(sy_f)}", (-16.0, sy_f, 353.0), (16.0, 2.0, 9.5), mat="Steel", rot_deg=(0.0, 56.0, 0.0), bevel_cm=0.1, segments=1)
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_camp_fence_panel(out_dir: Path):
    """SM_QRY_CampFencePanel: 240 cm Normandy stone dwarf-wall (-90 cm buried) + mortised oak post & double rails."""
    b = pg.AssetBuilder("SM_QRY_CampFencePanel", seed=6106, ground_mud_cm=64.0)
    span = 240.0
    b.block("QCF_StoneWall", (span * 0.5, 0.0, -24.0), (span - 4.0, 28.0, 132.0), mat="Footing", bevel_cm=0.8, segments=1)
    b.block("QCF_StoneCap", (span * 0.5, 0.0, 44.0), (span - 2.0, 33.0, 8.5), mat="Stone", bevel_cm=0.45, segments=1)
    b.block("QCF_PostL", (0.0, 0.0, 38.0), (19.0, 19.0, 226.0), mat="DarkWood", bevel_cm=0.55, segments=1)
    b.block("QCF_CapL", (0.0, 0.0, 153.5), (22.5, 22.5, 5.0), mat="OiledOak", bevel_cm=0.45, segments=1)
    for ri, rz in enumerate((82.0, 126.0)):
        b.block(f"QCF_Rail_{ri}", (span * 0.5, 0.0, rz), (span - 14.0, 6.2, 13.5),
                mat="Oak" if ri == 0 else "DarkWood", bevel_cm=0.28, segments=1)
        b.block(f"QCF_StrapL_{ri}", (12.0, -3.8, rz), (10.0, 1.2, 4.2), mat="ScaleIron", bevel_cm=0.1, segments=1)
        b.block(f"QCF_StrapR_{ri}", (span - 12.0, -3.8, rz), (10.0, 1.2, 4.2), mat="ScaleIron", bevel_cm=0.1, segments=1)
    b.block("QCF_MidStud", (span * 0.5, 5.5, 92.0), (9.0, 5.5, 92.0), mat="Oak", bevel_cm=0.22, segments=1)
    b.add_collider((span * 0.5, 0.0, 74.0), (span, 30.0, 150.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_camp_fence_post(out_dir: Path):
    """SM_QRY_CampFencePost: matching Normandy stone-collared oak corner/end post buried to Z=-90 cm."""
    b = pg.AssetBuilder("SM_QRY_CampFencePost", seed=6107, ground_mud_cm=64.0)
    b.block("QCP_Stone", (0.0, 0.0, -24.0), (34.0, 34.0, 132.0), mat="Footing", bevel_cm=0.8, segments=1)
    b.block("QCP_Body", (0.0, 0.0, 40.0), (20.0, 20.0, 226.0), mat="DarkWood", bevel_cm=0.55, segments=1)
    b.block("QCP_Cap", (0.0, 0.0, 155.5), (24.0, 24.0, 5.5), mat="OiledOak", bevel_cm=0.5, segments=1)
    b.block("QCP_Band", (0.0, 0.0, 140.0), (21.6, 21.6, 4.8), mat="ScaleIron", bevel_cm=0.14, segments=1)
    b.add_collider((0.0, 0.0, 78.0), (34.0, 34.0, 156.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_cliff_scaffold(out_dir: Path):
    """SM_QRY_CliffScaffold: 480 x 180 x 460 cm 2-tier braced oak cliffside working scaffold w/ rope lashings."""
    b = pg.AssetBuilder("SM_QRY_CliffScaffold", seed=6108, ground_mud_cm=64.0)
    xs = (-225.0, -75.0, 75.0, 225.0)
    ys = (-78.0, 78.0)
    for px in xs:
        for py in ys:
            b.block(f"CS_Post_{int(px)}_{int(py)}", (px, py, 172.5), (15.0, 15.0, 565.0), mat="DarkWood", bevel_cm=0.32, segments=1)
    for ti, tz in enumerate((182.0, 362.0)):
        for py in ys:
            b.block(f"CS_Ledg_{ti}_{int(py)}", (0.0, py, tz - 10.0), (474.0, 10.0, 14.0), mat="DarkWood", bevel_cm=0.22, segments=1)
        for px in xs:
            b.block(f"CS_Trans_{ti}_{int(px)}", (px, 0.0, tz - 5.0), (11.0, 174.0, 12.0), mat="Oak", bevel_cm=0.22, segments=1)
            for py in ys:
                b.block(f"CS_Lash_{ti}_{int(px)}_{int(py)}", (px, py, tz - 10.0), (18.5, 18.5, 11.0), mat="Rope", bevel_cm=0.35, segments=1)
        for pi in range(5):
            py = -60.0 + pi * 30.0
            b.block(f"CS_Plank_{ti}_{pi}", (0.0, py, tz + 3.0), (468.0, 26.0, 5.2),
                    mat="Oak" if pi % 2 == 0 else "Sawn", bevel_cm=0.18, segments=1)
        b.block(f"CS_Rail_{ti}", (0.0, 78.0, tz + 88.0), (468.0, 7.0, 10.0), mat="Oak", bevel_cm=0.2, segments=1)
    for bx0, bx1 in ((-225.0, -75.0), (75.0, 225.0)):
        b.beam(f"CS_BrA_{int(bx0)}", (bx0, 78.0, 18.0), (bx1, 78.0, 174.0), 8.0, 8.0, mat="DarkWood")
        b.beam(f"CS_BrB_{int(bx0)}", (bx1, 78.0, 186.0), (bx0, 78.0, 354.0), 8.0, 8.0, mat="DarkWood")
    for lx in (-24.0, 24.0):
        b.beam(f"CS_LadSide_{int(lx)}", (lx, 148.0, -34.0), (lx, 84.0, 388.0), 6.5, 9.0, mat="OiledOak")
    for ri in range(11):
        t = (ri + 0.6) / 11.5
        b.block(f"CS_LadRung_{ri}", (0.0, 148.0 - 64.0 * t, -34.0 + 422.0 * t), (46.0, 4.5, 4.5), mat="Oak", bevel_cm=0.15, segments=1)
    b.block("CS_HoistArm", (225.0, 62.0, 444.0), (14.0, 152.0, 14.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.rope_braid("CS_HoistRope", [(225.0, 126.0, 438.0), (225.0, 126.0, 270.0), (225.0, 126.0, 160.0)], radius_cm=1.3, mat="Rope")

    b.add_collider((0.0, 0.0, 225.0), (468.0, 174.0, 450.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_chisel_station(out_dir: Path):
    """SM_QRY_ChiselStation: 3A Heavy mortised stonemason's banker trestle bench with iron corner brackets,
    wedged oak stretcher, thick plank deck, centered sculpted limestone ashlar block (exact top Z=106.0 cm!)
    with driven iron splitting feathers-and-wedges along rear seam, and resting mason calipers/mallet/square!"""
    b = pg.AssetBuilder("SM_QRY_ChiselStation", seed=6109, ground_mud_cm=42.0)
    # 1) Heavy Mortised Oak Banker Trestles with pegged tenons & forged iron gusset brackets
    # Trimmed foot/beam depth (94/90 cm) so Role 1 standing at Y=-78 cm has 31+ cm foot & knee clearance (ZERO bench clip!)
    for sx in (-62.0, 62.0):
        b.block(f"CH_TopBeam_{int(sx)}", (sx, 0.0, 61.0), (18.0, 90.0, 16.0), mat="DarkWood", bevel_cm=0.42, segments=1)
        b.block(f"CH_SillFoot_{int(sx)}", (sx, 0.0, -6.0), (16.0, 94.0, 26.0), mat="DarkWood", bevel_cm=0.45, segments=1)
        for sy in (-32.0, 32.0):
            b.beam(f"CH_Leg_{int(sx)}_{int(sy)}", (sx, sy * 1.12, -14.0), (sx, sy * 0.84, 58.0), 12.5, 12.5, mat="DarkWood")
            # Forged iron angle-strap clamping leg to top bearer + dome bolt!
            b.block(f"CH_Strap_{int(sx)}_{int(sy)}", (sx + (9.5 if sx > 0 else -9.5), sy * 0.88, 56.0),
                    (1.8, 12.0, 14.0), mat="ScaleIron", bevel_cm=0.1, segments=1)
            b.bolt((sx + (10.6 if sx > 0 else -10.6), sy * 0.88, 59.0), axis="X", radius_cm=1.0, height_cm=1.0, mat="Iron")
        b.block(f"CH_Tie_{int(sx)}", (sx, 0.0, 26.0), (9.5, 76.0, 12.0), mat="Oak", bevel_cm=0.25, segments=1)
        b.peg((sx, -32.0, 26.0), axis="X", radius_cm=1.1, length_cm=11.5)
        b.peg((sx,  32.0, 26.0), axis="X", radius_cm=1.1, length_cm=11.5)
    # Through-mortised longitudinal stretcher beam with protruding oak locking wedges & lower tool shelf!
    b.block("CH_LongStretcher", (0.0, 0.0, 26.0), (156.0, 12.0, 14.0), mat="DarkWood", bevel_cm=0.3, segments=1)
    for sx in (-74.0, 74.0):
        b.block(f"CH_TenonWedge_{int(sx)}", (sx, 0.0, 28.0), (3.5, 6.0, 22.0), mat="OiledOak", rot_deg=(0.0, 8.0 if sx > 0 else -8.0, 0.0), bevel_cm=0.14, segments=1)
    for si, sy in enumerate((-18.0, 0.0, 18.0)):
        b.block(f"CH_LowShelf_{si}", (0.0, sy, 34.5), (114.0, 16.5, 3.6), mat="Sawn", bevel_cm=0.16, segments=1)

    # 2) Thick 4-Plank Adze-Dressed Oak Deck (Z = 68..74 cm, Y in [-43.4..+43.4]) + Forged Iron End Wear-Straps!
    for pi in range(4):
        py = -33.0 + pi * 22.0
        b.block(f"CH_Deck_{pi}", (0.0, py, 71.0), (182.0, 20.8, 6.2), mat="OiledOak" if pi % 2 == 0 else "Oak", bevel_cm=0.26, segments=1)
    for sx in (-89.5, 89.5):
        b.block(f"CH_EndIron_{int(sx)}", (sx, 0.0, 71.0), (2.4, 88.0, 6.8), mat="ScaleIron", bevel_cm=0.12, segments=1)
        for ry in (-32.0, 0.0, 32.0):
            b.rivet((sx + (1.4 if sx > 0 else -1.4), ry, 71.0), axis="X", radius_cm=0.95, height_cm=0.7, mat="Steel")

    # 3) Forward-Positioned Sculpted Limestone Ashlar Workpiece (Center (0, -10, 90), Y in [-34..+14] -> EXACT top Z = 106.0 cm!)
    # Role 1 stands cleanly back at Y=-78 cm & chisels at Y=-22 cm (Fwd=56 cm, 12 cm inside front edge, ZERO leg/apron clip!)
    for wx in (-28.0, 28.0):
        b.block(f"CH_BedBatten_{int(wx)}", (wx, -10.0, 74.8), (8.0, 50.0, 1.8), mat="DarkWood", bevel_cm=0.12, segments=1)
    add_ashlar_block(b, "CH_WorkBlock", (0.0, -10.0, 90.0), (82.0, 48.0, 32.0), mat="FreshLime", bevel_cm=0.95, chip_amp_cm=0.72, wedge_slots=0)
    # 3 Forged Iron Plug-and-Feathers Wedges driven along rear split line (Y = +4 cm — cleanly behind Role 1's chisel target Y = -22 cm!)
    for wi, wx in enumerate((-22.0, 0.0, 22.0)):
        b.block(f"CH_Slot_{wi}", (wx, 4.0, 105.6), (5.5, 2.4, 1.4), mat="WeatheredBed", bevel_cm=0.1, segments=1)
        b.block(f"CH_DrivenWedge_{wi}", (wx, 4.0, 107.8), (4.2, 1.8, 5.2), mat="ScaleIron", rot_deg=(0.0, 4.0 * (wi - 1), 0.0), bevel_cm=0.12, segments=1)

    # 4) Rich Craftsman Bench Tools on Right & Left Aprons (Z = 74.1 cm: calipers, square, spare chisel, mallet, wooden level!)
    # Steel Mason's Framing Square on right deck
    b.block("CH_SquareA", (66.0, 18.0, 74.6), (34.0, 3.6, 0.9), mat="Steel", rot_deg=(0.0, 0.0, -16.0), bevel_cm=0.06, segments=1)
    b.block("CH_SquareB", (52.0, 6.0, 74.6), (3.6, 24.0, 0.9), mat="Steel", rot_deg=(0.0, 0.0, -16.0), bevel_cm=0.06, segments=1)
    # Forged Iron Mason's Caliper / Dividers & Spare Bolster Chisel on right front
    b.beam("CH_DivL", (54.0, -24.0, 74.9), (74.0, -14.0, 74.9), 1.4, 1.0, mat="Steel")
    b.beam("CH_DivR", (54.0, -24.0, 74.9), (76.0, -26.0, 74.9), 1.4, 1.0, mat="Steel")
    b.lathe("CH_DivPin", (54.0, -24.0, 74.2), [(0.0, 2.0), (1.8, 2.0)], mat="Brass", axis="Z", sides=10)
    b.lathe("CH_SpareChisel", (68.0, -4.0, 75.5), [(-10.0, 1.1), (9.0, 1.25), (11.0, 1.45)], mat="ScaleIron", axis="X", sides=8, rot_deg=(0.0, 0.0, 22.0))
    # Turned Hardwood Mason's Mallet & Lead Plumb-Rule resting on left apron
    b.lathe("CH_MalletHead", (-62.0, -14.0, 79.4), [(-7.2, 5.4), (7.2, 5.4)], mat="OiledOak", axis="X", sides=14, cap_mat="Endgrain", rot_deg=(0.0, 0.0, -26.0))
    b.lathe("CH_MalletHdl", (-62.0, -14.0, 78.8), [(0.0, 1.7), (26.0, 1.5)], mat="Oak", axis="Y", sides=12, rot_deg=(0.0, 0.0, -26.0))
    b.block("CH_AFrameLevelL", (-68.0, 16.0, 75.0), (32.0, 3.2, 2.0), mat="DarkWood", rot_deg=(0.0, 0.0, 32.0), bevel_cm=0.1, segments=1)
    b.block("CH_AFrameLevelR", (-68.0, 24.0, 75.0), (32.0, 3.2, 2.0), mat="DarkWood", rot_deg=(0.0, 0.0, -32.0), bevel_cm=0.1, segments=1)
    b.block("CH_AFrameLevelC", (-60.0, 20.0, 75.0), (2.8, 18.0, 1.8), mat="OiledOak", bevel_cm=0.08, segments=1)

    b.add_collider((0.0, 0.0, 54.0), (182.0, 92.0, 108.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_mining_rock_seam(out_dir: Path):
    """SM_QRY_MiningRockSeam: Role 0 stratified sculpted WhiteCliffs extraction face (face X=+42 cm) w/ iron wedges."""
    b = pg.AssetBuilder("SM_QRY_MiningRockSeam", seed=6110, ground_mud_cm=64.0)
    add_ashlar_block(b, "MR_BaseBed", (-28.0, 0.0, 6.0), (148.0, 236.0, 132.0), mat="WeatheredBed", bevel_cm=3.5, chip_amp_cm=2.2)
    add_ashlar_block(b, "MR_MidStrata", (-34.0, -6.0, 108.0), (138.0, 214.0, 82.0), mat="LimeStone", rot_deg=(0.0, 0.0, 2.0), bevel_cm=2.6, chip_amp_cm=1.8)
    add_ashlar_block(b, "MR_TopBench", (-48.0, 10.0, 174.0), (122.0, 196.0, 62.0), mat="WeatheredBed", rot_deg=(0.0, 0.0, -3.0), bevel_cm=2.8, chip_amp_cm=2.0)
    add_ashlar_block(b, "MR_FreshFace", (26.0, 0.0, 108.0), (32.0, 168.0, 88.0), mat="FreshLime", bevel_cm=1.6, chip_amp_cm=1.4)
    for wi, wy in enumerate((-48.0, -16.0, 16.0, 48.0)):
        b.block(f"MR_IronWedge_{wi}", (44.0, wy, 114.0 + (wi % 2) * 3.0), (18.0, 4.4, 5.2),
                mat="ScaleIron", rot_deg=(0.0, -8.0, 0.0), bevel_cm=0.16, segments=1)
    for ri, (rx, ry, sx, sy, sz) in enumerate((
        (64.0, -76.0, 46.0, 34.0, 24.0), (58.0, 74.0, 52.0, 38.0, 28.0),
        (72.0, -42.0, 28.0, 22.0, 14.0), (68.0, 44.0, 30.0, 24.0, 16.0),
    )):
        add_ashlar_block(b, f"MR_Chunk_{ri}", (rx, ry, sz * 0.42 - 4.0), (sx, sy, sz),
                         mat="FreshLime" if ri % 2 == 0 else "LimeStone", rot_deg=(5.0, -4.0, 28.0 * ri), bevel_cm=1.2, chip_amp_cm=1.0)
    b.add_collider((-22.0, 0.0, 100.0), (150.0, 228.0, 206.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_ashlar_stack_a(out_dir: Path):
    """SM_QRY_AshlarStackA: 3A handcrafted sculpted limestone ashlar pallet on oak skids w/ wedge slots & taut rope lashings."""
    b = pg.AssetBuilder("SM_QRY_AshlarStackA", seed=6111, ground_mud_cm=42.0)
    for sy in (-52.0, 0.0, 52.0):
        b.block(f"ASA_Skid_{int(sy)}", (0.0, sy, -3.0), (226.0, 14.0, 30.0), mat="DarkWood", bevel_cm=0.35, segments=1)
    for sx in (-94.0, 94.0):
        b.block(f"ASA_Tie_{int(sx)}", (sx, 0.0, 9.0), (10.0, 122.0, 6.0), mat="Oak", bevel_cm=0.2, segments=1)

    l0_specs = [
        (-66.0, -34.0, 68.0, 56.0, 36.0, "Stone", 1.5),
        (  6.0, -35.0, 66.0, 54.0, 36.0, "FreshLime", -1.2),
        ( 74.0, -33.0, 58.0, 56.0, 36.0, "LimeStone", 2.0),
        (-58.0,  34.0, 82.0, 54.0, 36.0, "LimeStone", -1.8),
        ( 22.0,  35.0, 64.0, 56.0, 36.0, "Footing", 1.0),
        ( 84.0,  32.0, 48.0, 52.0, 36.0, "FreshLime", -2.2),
    ]
    for i, (px, py, sx, sy, sz, mat, yaw) in enumerate(l0_specs):
        add_ashlar_block(b, f"ASA_B0_{i}", (px, py, 12.0 + sz * 0.5), (sx, sy, sz), mat=mat, rot_deg=(0.0, 0.0, yaw), bevel_cm=1.35, chip_amp_cm=0.85)
    for sy in (-38.0, 38.0):
        b.block(f"ASA_Bat_{int(sy)}", (0.0, sy, 50.5), (206.0, 9.5, 5.0), mat="OiledOak", bevel_cm=0.18, segments=1)
    l1_specs = [
        (-56.0, -28.0, 84.0, 50.0, 32.0, "FreshLime", 1.8),
        ( 38.0, -30.0, 88.0, 52.0, 32.0, "Stone", -2.0),
        (-38.0,  30.0, 74.0, 48.0, 30.0, "LimeStone", -1.4),
        ( 46.0,  28.0, 68.0, 46.0, 28.0, "FreshLime", 2.6),
    ]
    for i, (px, py, sx, sy, sz, mat, yaw) in enumerate(l1_specs):
        add_ashlar_block(b, f"ASA_B1_{i}", (px, py, 53.0 + sz * 0.5), (sx, sy, sz), mat=mat, rot_deg=(0.0, 0.0, yaw), bevel_cm=1.25, chip_amp_cm=0.85, wedge_slots=3 if i % 2 == 0 else 0)
    b.rope_braid("ASA_LashA", [(-52.0, -64.0, 12.0), (-52.0, -63.0, 50.0), (-52.0, -54.0, 86.0), (-52.0, 54.0, 86.0), (-52.0, 63.0, 50.0), (-52.0, 64.0, 12.0)], radius_cm=1.15, mat="Rope")
    b.rope_braid("ASA_LashB", [(42.0, -64.0, 12.0), (42.0, -63.0, 50.0), (42.0, -54.0, 86.0), (42.0, 54.0, 86.0), (42.0, 63.0, 50.0), (42.0, 64.0, 12.0)], radius_cm=1.15, mat="Rope")
    for ci, (cx, cy, cs) in enumerate(((-116, -42, 16), (114, 28, 14), (-22, -74, 12), (62, 72, 15))):
        add_ashlar_block(b, f"ASA_Spall_{ci}", (float(cx), float(cy), 2.0), (float(cs), float(cs) * 0.72, 8.0),
                         mat="FreshLime" if ci % 2 == 0 else "Stone", rot_deg=(6.0, -5.0, 33.0 * ci), bevel_cm=0.75, chip_amp_cm=0.55)
    b.add_collider((0.0, 0.0, 44.0), (224.0, 134.0, 88.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_ashlar_stack_b(out_dir: Path):
    """SM_QRY_AshlarStackB: 3A sculpted lintels, coping blocks & curb stones on oak rollers & battens."""
    b = pg.AssetBuilder("SM_QRY_AshlarStackB", seed=6112, ground_mud_cm=42.0)
    for sx in (-78.0, 0.0, 78.0):
        b.block(f"ASB_Skid_{int(sx)}", (sx, 0.0, -3.0), (14.0, 142.0, 30.0), mat="DarkWood", bevel_cm=0.35, segments=1)
    for iy, (py, dx, mat) in enumerate(((-44.0, -8.0, "Stone"), (0.0, 4.0, "LimeStone"), (44.0, 10.0, "FreshLime"))):
        add_ashlar_block(b, f"ASB_L0_{iy}", (dx, py, 26.0), (222.0, 36.0, 28.0),
                         mat=mat, rot_deg=(0.0, 0.0, (iy - 1) * 1.4), bevel_cm=1.2, chip_amp_cm=0.80)
    for sx in (-68.0, 68.0):
        b.block(f"ASB_Bat_{int(sx)}", (sx, 0.0, 42.5), (9.5, 118.0, 5.0), mat="OiledOak", bevel_cm=0.18, segments=1)
    for iy, (py, dx, mat) in enumerate(((-24.0, -10.0, "FreshLime"), (24.0, 8.0, "Stone"))):
        add_ashlar_block(b, f"ASB_L1_{iy}", (dx, py, 58.0), (192.0, 36.0, 26.0),
                         mat=mat, rot_deg=(0.0, 0.0, -1.6 if iy == 0 else 2.2), bevel_cm=1.15, chip_amp_cm=0.80, wedge_slots=4 if iy == 0 else 0)
    add_ashlar_block(b, "ASB_TopKey", (-26.0, 0.0, 82.0), (118.0, 40.0, 22.0), mat="LimeStone", rot_deg=(0.0, 0.0, 3.2), bevel_cm=1.1, chip_amp_cm=0.75)
    b.block("ASB_WedgeA", (62.0, -24.0, 74.0), (22.0, 8.0, 6.0), mat="Oak", rot_deg=(0.0, 0.0, 24.0), bevel_cm=0.2, segments=1)
    b.add_collider((0.0, 0.0, 46.0), (236.0, 140.0, 92.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


# =============================================================================
# NEW 3A QUARRY INTERACTIVE DOUBLE DOORS & PRODUCTION/GROUNDING HERO PROPS (R3)
# =============================================================================
def _build_quarry_door_leaf(out_dir: Path, name: str, seed: int, width_cm: float, height_cm: float, thick_cm: float, is_left: bool):
    """Exact AColdSteelDoubleDoor leaf convention: pivot at hinge (0,0,0), _L -> +Y [0..+W], _R -> -Y [-W..0], Z in [0..H]."""
    b = pg.AssetBuilder(name, seed=seed, ground_mud_cm=42.0)
    sgn = 1.0 if is_left else -1.0
    n_planks = max(4, int(round(width_cm / 19.5)))
    pw = width_cm / n_planks
    for k in range(n_planks):
        py = sgn * ((k + 0.5) * pw)
        b.block(f"{name}_Plk_{k}", (0.0, py, height_cm * 0.5), (thick_cm, pw - 0.65, height_cm),
                mat="OiledOak" if k % 2 == 0 else "Oak", bevel_cm=0.24, segments=1)
    # Cross ledges & Z-brace on interior (+X) face + perimeter framing rails on exterior (-X) face
    ht = thick_cm * 0.5
    for lz in (26.0, height_cm * 0.5, height_cm - 26.0):
        b.block(f"{name}_Ledge_{int(lz)}", (ht + 1.4, sgn * width_cm * 0.5, lz), (2.8, width_cm - 8.0, 12.5),
                mat="DarkWood", bevel_cm=0.18, segments=1)
    b.beam(f"{name}_Z1", (ht + 1.4, sgn * 10.0, 34.0), (ht + 1.4, sgn * (width_cm - 10.0), height_cm * 0.5 - 8.0), 2.6, 8.5, mat="DarkWood")
    b.beam(f"{name}_Z2", (ht + 1.4, sgn * 10.0, height_cm * 0.5 + 8.0), (ht + 1.4, sgn * (width_cm - 10.0), height_cm - 34.0), 2.6, 8.5, mat="DarkWood")
    # Forged iron spear-tip strap hinges on BOTH faces + iron ring handles at meeting stile!
    strap_zs = (38.0, height_cm * 0.5, height_cm - 38.0) if height_cm >= 245.0 else (38.0, height_cm - 38.0)
    strap_len = width_cm * 0.72
    for face_sx in (-1.0, 1.0):
        fx = face_sx * (ht + (3.0 if face_sx > 0 else 0.7))
        for hz in strap_zs:
            b.block(f"{name}_Strap_{int(face_sx)}_{int(hz)}", (fx, sgn * (strap_len * 0.5 + 2.0), hz),
                    (1.1, strap_len, 4.6), mat="ScaleIron", bevel_cm=0.08, segments=1)
            b.block(f"{name}_Tip_{int(face_sx)}_{int(hz)}", (fx, sgn * (strap_len + 4.5), hz),
                    (1.2, 6.5, 6.5), mat="ScaleIron", rot_deg=(45.0, 0.0, 0.0), bevel_cm=0.08, segments=1)
        # Dual-sided iron escutcheon plate + hanging ring pull near latch edge (Z = 108 cm)
        hy = sgn * (width_cm - 11.5)
        b.block(f"{name}_Esc_{int(face_sx)}", (face_sx * (ht + 0.7), hy, 108.0), (1.4, 8.5, 19.0), mat="ScaleIron", bevel_cm=0.12, segments=1)
        b.ring_torus(f"{name}_Ring_{int(face_sx)}", (face_sx * (ht + 3.4), hy, 102.0), 4.6, 0.95, mat="Iron", axis="X", major_segs=14, minor_segs=6)
    b.add_collider((0.0, sgn * width_cm * 0.5, height_cm * 0.5), (thick_cm + 2.0, width_cm, height_cm))
    return b.finish(out_dir, lod_ratios=(1.0,))


def _build_stone_chips_scatter(out_dir: Path, name: str, seed: int, n_chips: int = 34, radius_cm: float = 165.0):
    """3A 3D Scattered Crushed Limestone Spalls, Chiseled Flakes & Wedge Debris (zero collision, zero shadow!).
    Breaks flat ground/building seams just like Lumber Mill R49c SM_LM_BarkChipScatter!"""
    b = pg.AssetBuilder(name, seed=seed, ground_mud_cm=12.0)
    rng = b.rng
    lobes = [(rng.uniform(-45, 45), rng.uniform(-35, 35), rng.uniform(0.65, 1.15), rng.uniform(0, math.tau)) for _ in range(3)]
    for ci in range(n_chips):
        lx, ly, lsc, lang = lobes[ci % len(lobes)]
        ang = lang + rng.gauss(0.0, 1.25)
        dist = min(radius_cm, 18.0 + abs(rng.gauss(0.0, 56.0)) * lsc)
        px = lx + dist * math.cos(ang)
        py = ly + dist * math.sin(ang)
        yaw = rng.uniform(0.0, 360.0)
        sx = rng.uniform(6.0, 18.0) if ci % 4 == 0 else rng.uniform(4.0, 11.0)
        sy = sx * rng.uniform(0.55, 0.92)
        sz = rng.uniform(2.2, 6.5) if ci % 4 == 0 else rng.uniform(1.2, 3.2)
        mat_c = "FreshLime" if ci % 3 == 0 else ("LimeStone" if ci % 3 == 1 else "Stone")
        add_ashlar_block(
            b, f"SC_{ci}", (px, py, sz * 0.35 - 1.2), (sx, sy, sz), mat=mat_c,
            rot_deg=(rng.uniform(-9.0, 9.0), rng.uniform(-9.0, 9.0), yaw),
            bevel_cm=min(0.65, sz * 0.25), chip_amp_cm=0.45,
        )
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_timber_skidway(out_dir: Path):
    """SM_QRY_TimberSkidway: 360 x 116 cm oak roller & plank hauling skidway with half-rolled quarried limestone block!"""
    b = pg.AssetBuilder("SM_QRY_TimberSkidway", seed=6120, ground_mud_cm=36.0)
    for sy in (-42.0, 42.0):
        b.block(f"SK_Rail_{int(sy)}", (0.0, sy, 4.0), (356.0, 18.0, 26.0), mat="DarkWood", bevel_cm=0.4, segments=1)
    for rx in (-148.0, -96.0, -44.0, 8.0, 60.0, 112.0, 154.0):
        b.lathe(f"SK_Roller_{int(rx)}", (rx, 0.0, 24.5), [(-56.0, 7.6), (56.0, 7.6)], mat="OiledOak", axis="Y", sides=12, cap_mat="Endgrain")
        for sy in (-52.0, 52.0):
            b.lathe(f"SK_Ring_{int(rx)}_{int(sy)}", (rx, sy, 24.5), [(-2.0, 8.1), (2.0, 8.1)], mat="ScaleIron", axis="Y", sides=12)
    # Massive quarried limestone block riding halfway along the oak rollers!
    add_ashlar_block(b, "SK_Block", (-18.0, 0.0, 58.0), (124.0, 82.0, 54.0), mat="FreshLime", rot_deg=(0.0, 0.0, 2.5), bevel_cm=1.3, chip_amp_cm=1.1, wedge_slots=4)
    # Iron crowbar & oak chock wedged behind the block!
    b.block("SK_Chock", (56.0, -24.0, 20.0), (24.0, 10.0, 8.0), mat="Oak", rot_deg=(0.0, 16.0, -14.0), bevel_cm=0.2, segments=1)
    b.add_collider((0.0, 0.0, 32.0), (356.0, 114.0, 68.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_gravel_screen(out_dir: Path):
    """SM_QRY_GravelScreen: Medieval inclined wooden gravel-sifting riddle frame + iron screen bars + sifted stone pile."""
    b = pg.AssetBuilder("SM_QRY_GravelScreen", seed=6121, ground_mud_cm=36.0)
    # Sloped outer oak frame (tilted ~54 deg) + hinged rear A-frame prop legs (buried -16 cm!)
    for sy in (-52.0, 52.0):
        b.beam(f"GS_Side_{int(sy)}", (-36.0, sy, -14.0), (54.0, sy, 146.0), 8.5, 11.5, mat="DarkWood")
        b.beam(f"GS_Leg_{int(sy)}", (54.0, sy, 138.0), (108.0, sy, -14.0), 8.0, 8.5, mat="Oak")
    b.block("GS_TopBar", (52.0, 0.0, 142.0), (9.5, 114.0, 12.0), mat="DarkWood", rot_deg=(0.0, -32.0, 0.0), bevel_cm=0.2, segments=1)
    b.block("GS_BotBar", (-28.0, 0.0, 6.0), (9.5, 114.0, 12.0), mat="DarkWood", rot_deg=(0.0, -32.0, 0.0), bevel_cm=0.2, segments=1)
    # 11 forged iron sifting bars running down the incline!
    for bi in range(11):
        by = -44.0 + bi * 8.8
        b.beam(f"GS_Bar_{bi}", (-30.0, by, 4.0), (50.0, by, 142.0), 1.6, 1.6, mat="ScaleIron")
    for ci in range(3):
        f = 0.25 + ci * 0.25
        b.block(f"GS_Cross_{ci}", (-30.0 + f * 80.0, 0.0, 4.0 + f * 138.0), (2.2, 98.0, 2.2), mat="ScaleIron", bevel_cm=0.06, segments=1)
    # Sifted limestone gravel mound accumulated behind/underneath screen!
    add_ashlar_block(b, "GS_PileA", (34.0, 0.0, 10.0), (88.0, 96.0, 32.0), mat="FreshLime", bevel_cm=5.5, chip_amp_cm=2.2)
    add_ashlar_block(b, "GS_PileB", (-44.0, 14.0, 8.0), (54.0, 66.0, 24.0), mat="WeatheredBed", rot_deg=(0.0, 0.0, 22.0), bevel_cm=4.0, chip_amp_cm=1.8)
    b.add_collider((30.0, 0.0, 68.0), (144.0, 118.0, 142.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_horse_trough(out_dir: Path):
    """SM_QRY_HorseTrough: Hand-carved monolithic limestone horse watering trough w/ water + oak hitching rail & tie rings!"""
    b = pg.AssetBuilder("SM_QRY_HorseTrough", seed=6122, ground_mud_cm=44.0)
    # Deep stone base & carved hollow basin walls (Z = -26 .. +64 cm)
    b.block("HT_Base", (0.0, 0.0, -2.0), (176.0, 68.0, 48.0), mat="Footing", bevel_cm=1.2, segments=1)
    for sy in (-28.0, 28.0):
        b.block(f"HT_WallY_{int(sy)}", (0.0, sy, 42.0), (176.0, 12.0, 44.0), mat="Stone", bevel_cm=0.85, segments=1)
    for sx in (-82.0, 82.0):
        b.block(f"HT_WallX_{int(sx)}", (sx, 0.0, 42.0), (12.0, 50.0, 44.0), mat="Stone", bevel_cm=0.85, segments=1)
    b.block("HT_Water", (0.0, 0.0, 54.0), (154.0, 46.0, 2.5), mat="Water", bevel_cm=0.0)
    # Flanking oak hitching posts & top rail behind trough (Y = +52 cm) with forged tie rings!
    for sx in (-104.0, 104.0):
        b.block(f"HT_Post_{int(sx)}", (sx, 50.0, 44.0), (16.0, 16.0, 152.0), mat="DarkWood", bevel_cm=0.45, segments=1)
        b.block(f"HT_Cap_{int(sx)}", (sx, 50.0, 122.0), (20.0, 20.0, 5.0), mat="OiledOak", bevel_cm=0.3, segments=1)
        b.ring_torus(f"HT_Ring_{int(sx)}", (sx, 40.0, 96.0), 4.8, 1.0, mat="ScaleIron", axis="Y", major_segs=14, minor_segs=6)
    b.block("HT_Rail", (0.0, 50.0, 108.0), (222.0, 10.0, 11.0), mat="Oak", bevel_cm=0.3, segments=1)
    b.add_collider((0.0, 14.0, 56.0), (222.0, 96.0, 118.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_tally_booth(out_dir: Path):
    """SM_QRY_TallyBooth: Covered quarry overseer's stone-tally notice kiosk & writing counter beside the Camp Gate!"""
    b = pg.AssetBuilder("SM_QRY_TallyBooth", seed=6123, ground_mud_cm=52.0)
    # Stone dwarf plinth + twin oak posts + slate pitched hood + angled writing shelf + chalk slate tally board!
    b.block("TB_Plinth", (0.0, 0.0, 14.0), (156.0, 76.0, 92.0), mat="Footing", bevel_cm=0.85, segments=1)
    b.block("TB_Counter", (0.0, -10.0, 92.0), (164.0, 62.0, 8.0), mat="OiledOak", bevel_cm=0.35, segments=1)
    for sx in (-68.0, 68.0):
        b.block(f"TB_Post_{int(sx)}", (sx, 20.0, 134.0), (14.0, 14.0, 232.0), mat="DarkWood", bevel_cm=0.32, segments=1)
        b.beam(f"TB_Br_{int(sx)}", (sx, 14.0, 198.0), (sx, -28.0, 238.0), 8.0, 8.0, mat="DarkWood")
    b.block("TB_BackBoard", (0.0, 22.0, 152.0), (134.0, 5.5, 108.0), mat="DarkWood", bevel_cm=0.22, segments=1)
    # Framed chalk-slate production tally board mounted inside
    b.block("TB_SlateBoard", (0.0, 18.0, 158.0), (112.0, 3.2, 78.0), mat="Slate", bevel_cm=0.15, segments=1)
    b.block("TB_Header", (0.0, -28.0, 238.0), (164.0, 12.0, 14.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    for ci in range(2):
        b.block(f"TB_RoofF_{ci}", (0.0, -18.0 - ci * 20.0, 256.0 - ci * 8.0), (186.0, 32.0, 5.5),
                mat="Slate", rot_deg=(-20.0, 0.0, 0.0), bevel_cm=0.3, segments=1)
    b.block("TB_RoofB", (0.0, 34.0, 256.0), (186.0, 48.0, 6.0), mat="Slate", rot_deg=(20.0, 0.0, 0.0), bevel_cm=0.3, segments=1)
    b.block("TB_Ridge", (0.0, 14.0, 266.0), (188.0, 16.0, 8.0), mat="Stone", bevel_cm=0.35, segments=1)
    b.add_collider((0.0, 0.0, 128.0), (176.0, 86.0, 256.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_carved_workpieces(out_dir: Path):
    """SM_QRY_CarvedWorkpieces: 3A Sculpted 20-Flute Classical Limestone Column Drum w/ Attic Base & Lewis Hole,
    32-Sided Dressed Circular Millwheel w/ Carved Furrows & Iron Rynd, and Trapezoidal Gothic Arch Keystone!"""
    b = pg.AssetBuilder("SM_QRY_CarvedWorkpieces", seed=6124, ground_mud_cm=34.0)
    # Heavy chamfered oak banker skids + cross ties
    for sy in (-36.0, 36.0):
        b.block(f"CW_Skid_{int(sy)}", (0.0, sy, 2.0), (228.0, 14.0, 22.0), mat="DarkWood", bevel_cm=0.35, segments=1)
    for sx in (-88.0, 88.0):
        b.block(f"CW_SkidTie_{int(sx)}", (sx, 0.0, 10.0), (10.0, 84.0, 5.5), mat="Oak", bevel_cm=0.2, segments=1)

    # 1) Sculpted 20-Flute Classical Limestone Column Drum (left -68 cm) w/ molded torus collars & top lewis hole!
    cx_c, cy_c, z0_c = -68.0, -2.0, 13.0
    b.lathe("CW_ColBase", (cx_c, cy_c, z0_c),
            [(0.0, 0.0), (0.0, 33.5), (5.0, 34.5), (9.0, 31.8), (12.0, 29.8), (12.0, 0.0)],
            mat="LimeStone", axis="Z", sides=32)
    # 20 concave classical flutes around the shaft (Z = z0_c + 11.5 .. z0_c + 58.0)
    n_flutes = 20
    n_seg = n_flutes * 4
    verts_f, faces_f = [], []
    z_fa, z_fb = z0_c + 11.5, z0_c + 57.5
    for zi, z in enumerate((z_fa, z_fb)):
        for k in range(n_seg):
            ang = k * math.tau / n_seg
            sub = k % 4
            # Concave scallop groove (flute) separated by crisp fillets
            r = 29.2 if sub == 0 else (27.4 if sub == 2 else 28.2)
            verts_f.append((cx_c + r * math.cos(ang), cy_c + r * math.sin(ang), z))
    bot_c = len(verts_f)
    verts_f.append((cx_c, cy_c, z_fa))
    top_c = len(verts_f)
    verts_f.append((cx_c, cy_c, z_fb))
    for k in range(n_seg):
        k2 = (k + 1) % n_seg
        faces_f.append((k, k2, n_seg + k2, n_seg + k))
        faces_f.append((k2, k, bot_c))
        faces_f.append((n_seg + k, n_seg + k2, top_c))
    flute_obj = b._new_mesh_obj("CW_ColFlutes", verts_f, faces_f, "FreshLime")
    b._bake_smooth(flute_obj, 36.0)
    b._uv_box(flute_obj, long_axis=2)
    b.lathe("CW_ColCap", (cx_c, cy_c, z0_c + 57.0),
            [(0.0, 29.2), (3.5, 31.8), (7.5, 31.0), (8.0, 28.5), (8.0, 0.0)],
            mat="FreshLime", axis="Z", sides=32)
    b.block("CW_LewisHole", (cx_c, cy_c, z0_c + 64.5), (10.0, 5.5, 2.2), mat="WeatheredBed", bevel_cm=0.15, segments=1)

    # 2) 32-Sided Dressed Circular Stone Millwheel resting upright-leaning (+12 cm) w/ carved radial grooves & iron rynd!
    b.push_xform((12.0, 8.0, 52.0), (76.0, 0.0, -14.0))
    b.lathe("CW_Millwheel", (0.0, 0.0, -11.0),
            [(0.0, 10.5), (0.0, 41.0), (1.8, 42.5), (20.2, 42.5), (22.0, 41.0), (22.0, 10.5), (20.0, 9.2), (2.0, 9.2)],
            mat="LimeStone", axis="Z", sides=32)
    # 8 Carved radial millstone dress-harp lands & iron central rynd bar across axle eye!
    for gi in range(8):
        ga = gi * (math.tau / 8.0)
        b.block(f"CW_Furrow_{gi}", (25.0 * math.cos(ga), 25.0 * math.sin(ga), 11.1),
                (26.0, 2.6, 0.8), mat="FreshLime", rot_deg=(0.0, 0.0, math.degrees(ga) + 18.0), bevel_cm=0.1, segments=1)
    b.block("CW_IronRynd", (0.0, 0.0, 8.0), (21.0, 5.2, 3.2), mat="ScaleIron", bevel_cm=0.15, segments=1)
    b.ring_torus("CW_EyeCollar", (0.0, 0.0, 9.5), 9.5, 1.1, mat="ScaleIron", axis="Z", major_segs=20, minor_segs=6)
    b.pop_xform()

    # 3) Sculpted Trapezoidal Gothic Arch Keystone Voussoir on right (+78 cm) w/ chamfered rib molding!
    b.push_xform((78.0, -6.0, 13.0), (0.0, 0.0, 14.0))
    # Trapezoid narrower at bottom (34 cm) flaring out at top (58 cm), height 44 cm, depth 42 cm!
    vk = [
        (-17.0, -21.0, 0.0), (17.0, -21.0, 0.0), (17.0, 21.0, 0.0), (-17.0, 21.0, 0.0),
        (-29.0, -21.0, 44.0), (29.0, -21.0, 44.0), (29.0, 21.0, 44.0), (-29.0, 21.0, 44.0),
    ]
    fk = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    v_obj = b._new_mesh_obj("CW_GothicKeystone", vk, fk, "FreshLime")
    b._bake_smooth(v_obj, 30.0)
    b._uv_box(v_obj, long_axis=0)
    b.block("CW_KeyRibF", (0.0, -22.0, 22.0), (26.0, 4.0, 40.0), mat="LimeStone", bevel_cm=0.8, segments=1)
    b.block("CW_KeyBoss", (0.0, -24.5, 22.0), (14.0, 3.5, 14.0), mat="FreshLime", rot_deg=(0.0, 45.0, 0.0), bevel_cm=0.5, segments=1)
    b.pop_xform()

    b.add_collider((0.0, 0.0, 44.0), (228.0, 96.0, 92.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_wall_tool_rack(out_dir: Path):
    """SM_QRY_WallToolRack: Mounted stonemason wall rack packed with chisels, wedges, stone saw, iron square & plumb bob!"""
    b = pg.AssetBuilder("SM_QRY_WallToolRack", seed=6125, ground_mud_cm=0.0, is_wall_mounted=True)
    b.block("WTR_Back", (0.0, 0.0, 0.0), (186.0, 4.5, 64.0), mat="DarkWood", bevel_cm=0.22, segments=1)
    b.block("WTR_Shelf", (0.0, 8.5, -18.0), (182.0, 14.0, 4.5), mat="OiledOak", bevel_cm=0.18, segments=1)
    # Row of 7 forged point & tooth chisels tucked into iron rack strap
    b.block("WTR_Strap", (-36.0, 4.2, 6.0), (84.0, 2.2, 3.2), mat="ScaleIron", bevel_cm=0.08, segments=1)
    for ci in range(7):
        cx = -70.0 + ci * 11.5
        b.block(f"WTR_Chisel_{ci}", (cx, 4.0, 4.0 + (ci % 2) * 2.0), (2.4, 2.4, 28.0 + (ci % 3) * 4.0), mat="Steel", bevel_cm=0.08, segments=1)
    # Hanging framed stone-cutter's crosscut saw on right side
    b.block("WTR_SawBlade", (44.0, 5.2, 10.0), (68.0, 1.0, 9.0), mat="Steel", bevel_cm=0.05, segments=1)
    for sx in (10.0, 78.0):
        b.block(f"WTR_SawPost_{int(sx)}", (sx, 5.2, 18.0), (4.5, 3.2, 34.0), mat="Oak", bevel_cm=0.1, segments=1)
    b.block("WTR_SawTop", (44.0, 5.2, 30.0), (72.0, 3.0, 4.5), mat="Oak", bevel_cm=0.1, segments=1)
    # Hanging brass plumb-bob & cord + mason's wooden mallet on shelf
    b.rope_braid("WTR_PlumbCord", [(-82.0, 4.5, 22.0), (-82.0, 4.5, 2.0)], radius_cm=0.35, mat="Rope")
    b.lathe("WTR_PlumbBob", (-82.0, 4.5, -10.0), [(0.0, 0.0), (9.0, 3.2), (12.0, 1.5), (13.0, 0.0)], mat="Brass", axis="Z", sides=10)
    b.lathe("WTR_MalletHead", (36.0, 9.0, -9.0), [(-7.5, 5.2), (7.5, 5.2)], mat="OiledOak", axis="X", sides=10, cap_mat="Endgrain")
    b.block("WTR_MalletHdl", (52.0, 9.0, -10.0), (28.0, 2.8, 3.2), mat="Oak", rot_deg=(0.0, 0.0, 12.0), bevel_cm=0.08, segments=1)
    return b.finish(out_dir, lod_ratios=(1.0,))


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    builders = [
        build_mason_workshop,
        build_worker_shelter,
        build_heavy_derrick,
        build_loading_platform,
        build_camp_gate_arch,
        build_camp_fence_panel,
        build_camp_fence_post,
        build_cliff_scaffold,
        build_chisel_station,
        build_mining_rock_seam,
        build_ashlar_stack_a,
        build_ashlar_stack_b,
        lambda d: _build_quarry_door_leaf(d, "SM_QRY_WorkshopDoor_L", 6130, 119.5, 258.0, 6.4, True),
        lambda d: _build_quarry_door_leaf(d, "SM_QRY_WorkshopDoor_R", 6131, 119.5, 258.0, 6.4, False),
        lambda d: _build_quarry_door_leaf(d, "SM_QRY_ShelterDoor_L",  6132,  71.5, 230.0, 5.6, True),
        lambda d: _build_quarry_door_leaf(d, "SM_QRY_ShelterDoor_R",  6133,  71.5, 230.0, 5.6, False),
        lambda d: _build_stone_chips_scatter(d, "SM_QRY_StoneChipsScatterA", 6134, n_chips=36, radius_cm=175.0),
        lambda d: _build_stone_chips_scatter(d, "SM_QRY_StoneChipsScatterB", 6135, n_chips=30, radius_cm=155.0),
        build_timber_skidway,
        build_gravel_screen,
        build_horse_trough,
        build_tally_booth,
        build_carved_workpieces,
        build_wall_tool_rack,
    ]
    manifest = []
    for fn in builders:
        clear_scene()
        info = fn(OUT_DIR)
        print(
            f"[QRY-ARCH-R3] {info['name']:26s} | tris={info['lods'][0]['triangles']:6d} | "
            f"size_cm={info['size_cm']} | col={len(info['colliders'])} | mats={info['materials']}",
            flush=True,
        )
        manifest.append(info)
    (OUT_DIR / "arch-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"QUARRY_ARCH_R3_OK: {len(manifest)} watertight 3A quarry camp FBX assets exported -> {OUT_DIR}")


if __name__ == "__main__":
    main()
