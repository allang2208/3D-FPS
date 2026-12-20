"""Blender 5.1 Museum-Grade Handcrafted Interior Kit for Fishing Cabin (`FishingCabin-R3-Interior-4KPBR`).

Builds 5 modular, dual-state (`Restored` + `_Wild`) interior assemblies in exact Cabin local cm
(FL_Z = +50.0 cm, clear interior X in [-252..+252], Y in [-342..+342], central through-corridor
Y in [-96..+96] 100% unobstructed, hearth at North Y=-318, loft floor at Z=296.6 cm):
  1. SM_FC_Int_BunkBed (_Wild)              - SW corner mortise-oak bunk, pillowed linen mattress, draped indigo wool blanket, pillow & banded sea-chest
  2. SM_FC_Int_AnglerWorkbench (_Wild)      - SE sunlit butcher-block tackle bench, vise, open tackle box w/ cork bobbers/reels/hooks, filleting board/knife, salt crock, oil lamp, bait buckets & stool
  3. SM_FC_Int_RodAndGearRack (_Wild)       - NE standing carved rod rack w/ 3 split-bamboo fishing rods (cork grips, brass reels, guides, bobbers), bent-ash landing net, low gear bench, woven willow creel & water jug
  4. SM_FC_Int_HearthTableAndBenches (_Wild)- NW trestle dining/chart table (unrolled lake chart, brass compass, stoneware stew bowl, mug, bottle), 2 pegged stools, woven coastal hearth rug & wrought-iron hearth tool stand + firewood cradle
  5. SM_FC_Int_WallCabinetsAndLoft (_Wild)  - Cast-iron stew cauldron hanging on Cabin's exact crane hook (-2,-318,132), mantel curios, South spice/bait wall shelf, SE marine peg rail + satchel, overhead wheel-lantern & South loft spare oars/crates/rolled net

All 10 meshes are 100% watertight (`open=0`, `non_man=0`, `ngons=0`, `diff_copl=0.0 cm2`),
use 100% approved project PBR textures, and tag every face into 4 dedicated 4K UV sets:
  - Set 0: IntSet01_TimberFurniture
  - Set 1: IntSet02_TextilesBeddingNet
  - Set 2: IntSet03_TackleHardwareMetal
  - Set 3: IntSet04_CeramicsChartsCrockery
  (plus -1 for warm glowing LanternGlow candle/lamp flames!)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

THIS_DIR = Path(__file__).resolve().parent
PROPS_LIB = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/PropsR43")
TOOLS_HL = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/HunterLodge")
for _p in (THIS_DIR, PROPS_LIB, TOOLS_HL):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from build_fishing_cabin_m1m2_r2_hero import FL_Z, HeroBuilder, clear_scene
from fc_r2_materials_and_uv import APPROVED_SOURCES

INT_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R3_Interior_4KPBR_20261218")
INT_BLEND_DIR = INT_ROOT / "Blender"
INT_FBX_DIR = INT_ROOT / "FBX"
INT_TEX4K_DIR = INT_ROOT / "Textures4K"
INT_REV_DIR = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R3_InteriorAndWoodFix_20261218")

INT_TEXTURE_SETS: list[str] = [
    "IntSet01_TimberFurniture",
    "IntSet02_TextilesBeddingNet",
    "IntSet03_TackleHardwareMetal",
    "IntSet04_CeramicsChartsCrockery",
]

INT_TEXTURE_SET_CN: dict[str, str] = {
    "IntSet01_TimberFurniture": "INT-UV01 · 实木床架 / 渔具工作台 / 餐桌木凳 / 鱼竿架 / 阁楼木桨箱",
    "IntSet02_TextilesBeddingNet": "INT-UV02 · 亚麻床垫 / 靛蓝人字羊毛毯 / 海岸地毯 / 柳编鱼篓 / 渔网皮袋",
    "IntSet03_TackleHardwareMetal": "INT-UV03 · 裂竹鱼竿 / 黄铜渔轮 / 浮漂 / 铸铁炖锅 / 壁炉铁具 / 吊灯五金",
    "IntSet04_CeramicsChartsCrockery": "INT-UV04 · 釉陶盐罐汤碗 / 蓝釉水壶 / 琥珀瓶 / 羊皮纸湖图 / 航海日志",
}

S_WOOD = 0
S_TEXTILE = 1
S_METAL = 2
S_CERAMIC = 3


class InteriorBuilder(HeroBuilder):
    """Extends HeroBuilder with sculptural lathe vessels, pillowed textiles, and curved rope/handle primitives."""

    def lathe_profile(
        self,
        origin_cm: tuple[float, float, float],
        profile_rz_cm: list[tuple[float, float]],
        mat: str,
        set_idx: int,
        segs: int = 20,
        rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
        smooth: bool = True,
    ):
        """
        Watertight revolved vessel/bobber/cauldron/bottle from [(r_cm, z_cm), ...] (all r_cm >= 0.25).
        Triangulated center-fan top & bottom caps -> ZERO N-gons, strictly right-handed UVs!
        """
        tbm = bmesh.new()
        t_uv = tbm.loops.layers.uv.new("UV_SourceTile")
        scale_m = self._uv_scale_m(mat)
        jx, jy = self.rng.uniform(0.0, 1.0), self.rng.uniform(0.0, 1.0)

        rings = []
        arc_len = 0.0
        max_r = max(r for r, _ in profile_rz_cm)
        circum = max(0.04, 2.0 * math.pi * max_r * 0.01)
        prev_rz = profile_rz_cm[0]
        for idx, (r_cm, z_cm) in enumerate(profile_rz_cm):
            if idx > 0:
                arc_len += math.hypot(r_cm - prev_rz[0], z_cm - prev_rz[1]) * 0.01
            prev_rz = (r_cm, z_cm)
            rm = max(0.002, r_cm * 0.01)
            zm = z_cm * 0.01
            row = []
            for si in range(segs):
                ang = (si / segs) * 2.0 * math.pi
                row.append(tbm.verts.new((math.cos(ang) * rm, math.sin(ang) * rm, zm)))
            rings.append((arc_len, row))

        for ri in range(len(rings) - 1):
            v0, row0 = rings[ri]
            v1, row1 = rings[ri + 1]
            v0_uv = v0 / scale_m + jy
            v1_uv = v1 / scale_m + jy
            for si in range(segs):
                sn = (si + 1) % segs
                u0_uv = (si / segs) * circum / scale_m + jx
                u1_uv = ((si + 1) / segs) * circum / scale_m + jx
                f = tbm.faces.new((row0[si], row0[sn], row1[sn], row1[si]))
                f.smooth = smooth
                for l, uv in zip(f.loops, ((u0_uv, v0_uv), (u1_uv, v0_uv), (u1_uv, v1_uv), (u0_uv, v1_uv))):
                    l[t_uv].uv = uv

        # Bottom & Top triangulated caps (strictly outward right-handed, ZERO N-gons!)
        z_bot = profile_rz_cm[0][1] * 0.01
        z_top = profile_rz_cm[-1][1] * 0.01
        vb_c = tbm.verts.new((0.0, 0.0, z_bot))
        vt_c = tbm.verts.new((0.0, 0.0, z_top))
        for si in range(segs):
            sn = (si + 1) % segs
            fb = tbm.faces.new((vb_c, rings[0][1][sn], rings[0][1][si]))
            fb.smooth = False
            for l in fb.loops:
                l[t_uv].uv = (l.vert.co.x / scale_m + jx + 6.0, -l.vert.co.y / scale_m + jy)
            ft = tbm.faces.new((vt_c, rings[-1][1][si], rings[-1][1][sn]))
            ft.smooth = False
            for l in ft.loops:
                l[t_uv].uv = (l.vert.co.x / scale_m + jx + 12.0, l.vert.co.y / scale_m + jy)

        xform = Matrix.Translation(Vector(origin_cm) * 0.01) @ Euler(
            (math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), "XYZ"
        ).to_matrix().to_4x4()
        self._commit_temp_bm(tbm, mat, set_idx, xform_m=xform, uv_mode="custom")

    def pillow_cushion(
        self,
        center_cm: tuple[float, float, float],
        size_cm: tuple[float, float, float],
        mat: str,
        set_idx: int,
        rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
        bulge_cm: float = 3.2,
        ripple_cm: float = 0.65,
        nx: int = 8,
        ny: int = 12,
        flat_bottom: bool = False,
    ):
        """
        Organically pillowed, softly wrinkled watertight textile cushion / mattress / blanket slab!
        Constructed as a clean quad-grid prism deformed smoothly on top/bottom/sides -> 0 open edges, 0 N-gons!
        """
        sx, sy, sz = size_cm[0] * 0.01, size_cm[1] * 0.01, size_cm[2] * 0.01
        bm_g = bmesh.new()
        ph = self.rng.uniform(0.0, 6.28)
        top_grid = []
        bot_grid = []
        for iy in range(ny + 1):
            v = iy / ny
            y_n = 2.0 * v - 1.0  # -1..+1
            t_row = []
            b_row = []
            for ix in range(nx + 1):
                u = ix / nx
                x_n = 2.0 * u - 1.0
                # Smooth superelliptical dome falloff from center to edges
                edge_f = max(0.0, (1.0 - x_n * x_n) * (1.0 - y_n * y_n))
                dome = math.sqrt(edge_f)
                # Subtle organic cloth fold ripples
                rip = ripple_cm * 0.01 * math.sin(x_n * 3.8 + y_n * 2.6 + ph) * dome
                # Soft corner rounding in XY
                xy_pinch = 1.0 - 0.045 * (x_n * x_n) * (y_n * y_n)
                px = 0.5 * sx * x_n * xy_pinch
                py = 0.5 * sy * y_n * xy_pinch
                zt = 0.5 * sz * (0.45 + 0.55 * dome) + bulge_cm * 0.01 * dome + rip
                if flat_bottom:
                    zb = -0.5 * sz
                else:
                    zb = -0.5 * sz * (0.45 + 0.55 * dome) - 0.35 * bulge_cm * 0.01 * dome
                t_row.append(bm_g.verts.new((px, py, zt)))
                b_row.append(bm_g.verts.new((px, py, zb)))
            top_grid.append(t_row)
            bot_grid.append(b_row)

        # Top & Bottom quad sheets
        for iy in range(ny):
            for ix in range(nx):
                ft = bm_g.faces.new((top_grid[iy][ix], top_grid[iy][ix + 1], top_grid[iy + 1][ix + 1], top_grid[iy + 1][ix]))
                ft.smooth = True
                fb = bm_g.faces.new((bot_grid[iy][ix], bot_grid[iy + 1][ix], bot_grid[iy + 1][ix + 1], bot_grid[iy][ix + 1]))
                fb.smooth = not flat_bottom

        # 4 Perimeter vertical wall strips closing the volume watertight!
        for ix in range(nx):
            f1 = bm_g.faces.new((bot_grid[0][ix], bot_grid[0][ix + 1], top_grid[0][ix + 1], top_grid[0][ix]))
            f2 = bm_g.faces.new((bot_grid[ny][ix + 1], bot_grid[ny][ix], top_grid[ny][ix], top_grid[ny][ix + 1]))
            f1.smooth = True
            f2.smooth = True
        for iy in range(ny):
            f3 = bm_g.faces.new((bot_grid[iy + 1][0], bot_grid[iy][0], top_grid[iy][0], top_grid[iy + 1][0]))
            f4 = bm_g.faces.new((bot_grid[iy][nx], bot_grid[iy + 1][nx], top_grid[iy + 1][nx], top_grid[iy][nx]))
            f3.smooth = True
            f4.smooth = True

        xform = Matrix.Translation(Vector(center_cm) * 0.01) @ Euler(
            (math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), "XYZ"
        ).to_matrix().to_4x4()
        self._commit_temp_bm(bm_g, mat, set_idx, xform_m=xform, uv_mode="box", uv_long_axis=1, uv_jitter=(self.rng.uniform(0, 1), self.rng.uniform(0, 1)))


    def draped_blanket(
        self,
        bx: float,
        by: float,
        top_z: float,
        bw_x: float,
        bl_y: float,
        drop_z: float,
        thick_cm: float,
        mat: str,
        set_idx: int,
        nx_top: int = 8,
        nx_drop: int = 5,
        ny: int = 12,
    ):
        """
        Single continuous, watertight softly draped L-curved wool blanket resting atop the mattress
        and flowing organically over the rounded East (+X) mattress edge down to `top_z - drop_z`!
        Zero floating side-slab seam, zero open edges, zero N-gons!
        """
        bm_g = bmesh.new()
        ph = self.rng.uniform(0.0, 6.28)
        # Build smooth 2D profile curve (s from 0..1 across top -> rounded corner -> hanging vertical drape)
        n_u = nx_top + nx_drop
        r_turn = 5.2  # cm smooth rounded turn over mattress edge
        x_left = bx - 0.5 * bw_x
        x_turn = bx + 0.5 * bw_x - r_turn

        prof_pts = []  # (x_cm, z_cm, nx_out, nz_out)
        for i in range(nx_top):
            t = i / max(1, nx_top - 1)
            px = x_left + t * (x_turn - x_left)
            # Gentle mattress crown dome
            crown = 2.6 * math.sin(t * math.pi)
            prof_pts.append((px, top_z + crown, 0.0, 1.0))
        # Smooth 90-degree quarter-circle turn + draped skirt hanging slightly outward/organic
        for j in range(1, nx_drop + 1):
            t = j / nx_drop
            if t <= 0.45:
                ang = (t / 0.45) * (0.5 * math.pi)
                px = x_turn + r_turn * math.sin(ang)
                pz = (top_z - r_turn) + r_turn * math.cos(ang)
                prof_pts.append((px, pz, math.sin(ang), math.cos(ang)))
            else:
                td = (t - 0.45) / 0.55
                px = x_turn + r_turn + 0.8 * math.sin(td * 2.2)
                pz = (top_z - r_turn) - td * max(2.0, drop_z - r_turn)
                prof_pts.append((px, pz, 1.0, 0.0))

        outer_grid = []
        inner_grid = []
        y0 = by - 0.5 * bl_y
        for iy in range(ny + 1):
            v = iy / ny
            py = y0 + v * bl_y
            o_row = []
            i_row = []
            for iu, (px, pz, nox, noz) in enumerate(prof_pts):
                # Subtle soft wool fold ripples along Y & slightly gathered bottom hem
                hem_f = max(0.0, (iu - nx_top) / max(1, nx_drop))
                rip = (0.55 + 0.9 * hem_f) * math.sin(v * 11.0 + iu * 0.65 + ph)
                ox = (px + nox * (0.5 * thick_cm + rip)) * 0.01
                oz = (pz + noz * (0.5 * thick_cm + rip * 0.45)) * 0.01
                ix = (px - nox * (0.5 * thick_cm - rip * 0.4)) * 0.01
                iz = (pz - noz * (0.5 * thick_cm - rip * 0.25)) * 0.01
                o_row.append(bm_g.verts.new((ox, py * 0.01, oz)))
                i_row.append(bm_g.verts.new((ix, py * 0.01, iz)))
            outer_grid.append(o_row)
            inner_grid.append(i_row)

        nu = len(prof_pts) - 1
        for iy in range(ny):
            for iu in range(nu):
                fo = bm_g.faces.new((outer_grid[iy][iu], outer_grid[iy][iu + 1], outer_grid[iy + 1][iu + 1], outer_grid[iy + 1][iu]))
                fi = bm_g.faces.new((inner_grid[iy][iu], inner_grid[iy + 1][iu], inner_grid[iy + 1][iu + 1], inner_grid[iy][iu + 1]))
                fo.smooth = True
                fi.smooth = True
        # Seal all 4 blanket perimeter hem edges watertight!
        for iu in range(nu):
            f1 = bm_g.faces.new((inner_grid[0][iu], inner_grid[0][iu + 1], outer_grid[0][iu + 1], outer_grid[0][iu]))
            f2 = bm_g.faces.new((inner_grid[ny][iu + 1], inner_grid[ny][iu], outer_grid[ny][iu], outer_grid[ny][iu + 1]))
            f1.smooth = True
            f2.smooth = True
        for iy in range(ny):
            f3 = bm_g.faces.new((inner_grid[iy + 1][0], inner_grid[iy][0], outer_grid[iy][0], outer_grid[iy + 1][0]))
            f4 = bm_g.faces.new((inner_grid[iy][nu], inner_grid[iy + 1][nu], outer_grid[iy + 1][nu], outer_grid[iy][nu]))
            f3.smooth = True
            f4.smooth = True

        self._commit_temp_bm(bm_g, mat, set_idx, xform_m=None, uv_mode="box", uv_long_axis=1, uv_jitter=(self.rng.uniform(0, 1), self.rng.uniform(0, 1)))


def _add_pegged_stool(b: InteriorBuilder, cx: float, cy: float, z_floor: float, yaw_deg: float = 0.0, tipped: bool = False):
    """Hand-hewn 4-legged splayed oak fisherman's stool (height 47 cm, resting dead-flush on z_floor!)."""
    if tipped:
        # Tipped onto its side on floor (min Z = z_floor + 0.2 cm!)
        rot_t = (82.0, 14.0, yaw_deg)
        cz = z_floor + 19.5
        b.block((cx, cy, cz), (38.0, 34.0, 4.4), "WarmPlanedOak", S_WOOD, rot_deg=rot_t, bevel_cm=0.6, segments=2, jitter_uv=True)
        for sx_l in (-12.5, 12.5):
            for sy_l in (-10.5, 10.5):
                # Rotate leg offset roughly matching tipped seat
                m_r = Euler((math.radians(rot_t[0]), math.radians(rot_t[1]), math.radians(rot_t[2])), "XYZ").to_matrix()
                p0 = Vector((cx, cy, cz)) + m_r @ Vector((sx_l, sy_l, -2.0))
                p1 = Vector((cx, cy, cz)) + m_r @ Vector((sx_l * 1.18, sy_l * 1.18, -44.0))
                b.cylinder((p0.x, p0.y, max(z_floor + 1.8, p0.z)), (p1.x, p1.y, max(z_floor + 1.8, p1.z)), 2.3, 1.8, "DarkHewnTimber", S_WOOD, segs=10)
        return

    seat_z = z_floor + 44.8
    rad = math.radians(yaw_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    def _r(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, lz)

    # Thick chamfered 2-plank oak seat + wooden through-tenon wedges + central finger-slot carry cutout illusion!
    b.block(_r(0.0, -8.8, seat_z), (40.0, 16.8, 4.4), "WarmPlanedOak", S_WOOD, rot_deg=(0, 0, yaw_deg), bevel_cm=0.65, segments=2, jitter_uv=True, long_axis=0)
    b.block(_r(0.0, 8.8, seat_z), (40.0, 16.8, 4.4), "WarmPlanedOak", S_WOOD, rot_deg=(0, 0, yaw_deg), bevel_cm=0.65, segments=2, jitter_uv=True, long_axis=0)
    # Under-seat apron battens
    for sx_a in (-13.0, 13.0):
        b.block(_r(sx_a, 0.0, seat_z - 3.6), (4.6, 26.0, 3.6), "DarkHewnTimber", S_WOOD, rot_deg=(0, 0, yaw_deg), bevel_cm=0.3, segments=1)
    # 4 turned splayed oak legs grounded cleanly at z_floor!
    leg_bot = []
    for sx_l in (-13.0, 13.0):
        for sy_l in (-10.0, 10.0):
            p_top = _r(sx_l, sy_l, seat_z - 1.5)
            p_bot = _r(sx_l * 1.24, sy_l * 1.26, z_floor)
            b.cylinder(p_bot, p_top, 1.9, 2.4, "DarkHewnTimber", S_WOOD, segs=12)
            # Through-tenon peg cap flush on top of seat
            b.cylinder(_r(sx_l, sy_l, seat_z + 1.5), _r(sx_l, sy_l, seat_z + 2.45), 1.25, 1.15, "DarkHewnTimber", S_WOOD, segs=8)
            leg_bot.append((sx_l, sy_l))
    # H-pattern turned oak stretcher rungs (Z = z_floor + 15 cm)
    for sx_l in (-13.0, 13.0):
        b.cylinder(_r(sx_l * 1.16, -11.4, z_floor + 14.5), _r(sx_l * 1.16, 11.4, z_floor + 14.5), 1.45, 1.45, "DarkHewnTimber", S_WOOD, segs=10)
    b.cylinder(_r(-15.0, 0.0, z_floor + 14.5), _r(15.0, 0.0, z_floor + 14.5), 1.55, 1.55, "DarkHewnTimber", S_WOOD, segs=10)


def _add_stoneware_crock(b: InteriorBuilder, cx: float, cy: float, z_base: float, r_cm: float = 7.2, h_cm: float = 16.5, mat: str = "GlazedStoneware", corked: bool = True, rot_deg=(0, 0, 0)):
    """Lathed glazed stoneware brine/spice crock with rolled rim & optional tapered cork stopper!"""
    prof = [
        (r_cm * 0.72, 0.0),
        (r_cm * 0.92, h_cm * 0.16),
        (r_cm * 1.00, h_cm * 0.48),
        (r_cm * 0.94, h_cm * 0.76),
        (r_cm * 0.68, h_cm * 0.88),
        (r_cm * 0.78, h_cm * 0.95),
        (r_cm * 0.62, h_cm * 1.00),
    ]
    b.lathe_profile((cx, cy, z_base), prof, mat, S_CERAMIC, segs=18, rot_deg=rot_deg, smooth=True)
    if corked:
        cork_prof = [
            (r_cm * 0.44, h_cm * 0.95),
            (r_cm * 0.56, h_cm * 1.14),
            (r_cm * 0.50, h_cm * 1.19),
        ]
        b.lathe_profile((cx, cy, z_base), cork_prof, "NaturalCork", S_CERAMIC, segs=14, rot_deg=rot_deg, smooth=True)


def _add_amber_bottle(b: InteriorBuilder, cx: float, cy: float, z_base: float, scale: float = 1.0, rot_deg=(0, 0, 0)):
    """Hand-blown amber apothecary/cider bottle with shoulder ring & cork stopper!"""
    s = scale
    prof = [
        (3.8 * s, 0.0),
        (4.4 * s, 2.5 * s),
        (4.5 * s, 13.5 * s),
        (3.4 * s, 17.5 * s),
        (1.6 * s, 20.5 * s),
        (1.65 * s, 25.0 * s),
        (2.1 * s, 26.2 * s),
        (1.4 * s, 26.8 * s),
    ]
    b.lathe_profile((cx, cy, z_base), prof, "AmberGlassBottle", S_CERAMIC, segs=16, rot_deg=rot_deg, smooth=True)
    b.lathe_profile(
        (cx, cy, z_base),
        [(1.15 * s, 26.2 * s), (1.42 * s, 29.0 * s), (1.28 * s, 29.4 * s)],
        "NaturalCork", S_CERAMIC, segs=12, rot_deg=rot_deg, smooth=True,
    )


def _add_fishing_rod(
    b: InteriorBuilder,
    butt_cm: tuple[float, float, float],
    tip_cm: tuple[float, float, float],
    has_bobber: bool = True,
):
    """
    Museum-grade split-bamboo fishing rod:
      - Brass butt cap, contoured natural cork handle grip, brass reel seat rings
      - Working side-mounted Antique Brass centerpin fishing reel with crank handle
      - Tapered bamboo shaft with 4 brass ferrule collars & 5 wire line-guide rings
      - Hanging hemp line & red-and-cork fishing bobber!
    """
    p0 = Vector(butt_cm)
    p1 = Vector(tip_cm)
    dv = p1 - p0
    L = dv.length
    u = dv.normalized()
    ref = Vector((1.0, 0.0, 0.0)) if abs(u.x) < 0.85 else Vector((0.0, 1.0, 0.0))
    side = ref.cross(u).normalized()
    fwd = u.cross(side).normalized()

    def _pt(t: float, off_fwd: float = 0.0, off_side: float = 0.0) -> tuple[float, float, float]:
        q = p0 + u * (t * L) + fwd * off_fwd + side * off_side
        return (q.x, q.y, q.z)

    # Brass butt cap + contoured cork grip + upper/lower brass reel seat collars
    b.cylinder(_pt(0.0), _pt(0.02), 1.65, 1.55, "AntiqueBrass", S_METAL, segs=12)
    b.cylinder(_pt(0.018), _pt(0.165), 1.55, 1.42, "NaturalCork", S_METAL, segs=14)
    b.cylinder(_pt(0.065), _pt(0.082), 1.72, 1.72, "AntiqueBrass", S_METAL, segs=12)
    b.cylinder(_pt(0.115), _pt(0.132), 1.72, 1.72, "AntiqueBrass", S_METAL, segs=12)

    # Side-mounted Antique Brass Centerpin Fishing Reel (at t=0.098, sticking forward cleanly!)
    reel_c = p0 + u * (0.098 * L) + fwd * 4.4
    b.cylinder(_pt(0.098, 1.2, 0.0), _pt(0.098, 4.2, 0.0), 0.7, 0.7, "AntiqueBrass", S_METAL, segs=8)
    r_p0 = reel_c - side * 1.4
    r_p1 = reel_c + side * 1.4
    b.cylinder((r_p0.x, r_p0.y, r_p0.z), (r_p1.x, r_p1.y, r_p1.z), 3.6, 3.6, "AntiqueBrass", S_METAL, segs=16)
    # Wound hemp line core inside reel drum
    r_w0 = reel_c - side * 0.9
    r_w1 = reel_c + side * 0.9
    b.cylinder((r_w0.x, r_w0.y, r_w0.z), (r_w1.x, r_w1.y, r_w1.z), 3.1, 3.1, "BraidedHempRope", S_METAL, segs=14)
    # Small crank knob protruding from reel side
    kn0 = reel_c + side * 1.3 + fwd * 2.0
    kn1 = reel_c + side * 3.2 + fwd * 2.0
    b.cylinder((kn0.x, kn0.y, kn0.z), (kn1.x, kn1.y, kn1.z), 0.45, 0.55, "NaturalCork", S_METAL, segs=8)

    # 3-section tapered split-bamboo shaft + brass joining ferrules + 5 miniature brass wire line guides!
    b.cylinder(_pt(0.162), _pt(0.54), 1.15, 0.78, "BambooRodShaft", S_METAL, segs=12)
    b.cylinder(_pt(0.535), _pt(0.82), 0.78, 0.48, "BambooRodShaft", S_METAL, segs=10)
    b.cylinder(_pt(0.815), _pt(1.00), 0.48, 0.24, "BambooRodShaft", S_METAL, segs=8)
    for tf in (0.538, 0.818):
        b.cylinder(_pt(tf - 0.012), _pt(tf + 0.012), 0.90 if tf < 0.6 else 0.58, 0.90 if tf < 0.6 else 0.58, "AntiqueBrass", S_METAL, segs=10)
    for tg, rg in ((0.30, 0.95), (0.48, 0.82), (0.66, 0.70), (0.83, 0.58), (0.995, 0.48)):
        gc = _pt(tg, 1.2 + rg * 0.7, 0.0)
        b.torus(gc, rg, 0.22, "AntiqueBrass", S_METAL, axis="Z", major_segs=10, minor_segs=6)

    # Hanging fine leader line + red-and-cork bobber dangling from rod tip!
    if has_bobber:
        tip_l = Vector(_pt(0.995, 1.8, 0.0))
        bob_c = (tip_l.x, tip_l.y, tip_l.z - 28.0)
        b.cylinder((tip_l.x, tip_l.y, tip_l.z), (bob_c[0], bob_c[1], bob_c[2] + 3.0), 0.16, 0.16, "BraidedHempRope", S_METAL, segs=6)
        b.lathe_profile((bob_c[0], bob_c[1], bob_c[2] - 3.2), [(0.3, 0.0), (1.8, 1.8), (2.2, 3.2), (1.9, 3.4)], "NaturalCork", S_METAL, segs=12)
        b.lathe_profile((bob_c[0], bob_c[1], bob_c[2] + 0.0), [(2.15, 0.0), (2.2, 1.2), (1.4, 2.8), (0.35, 3.6)], "PaintedBobberRed", S_METAL, segs=12)


# =============================================================================
# 1. SM_FC_Int_BunkBed (_Wild) — SW CORNER SLEEPING ALCOVE + UNDER-BED SEA CHEST
# =============================================================================

def build_int_bunk_bed(wild: bool = False) -> tuple[bpy.types.Object, list]:
    name = "SM_FC_Int_BunkBed_Wild" if wild else "SM_FC_Int_BunkBed"
    clear_scene()
    b = InteriorBuilder(name, seed=202612181 if not wild else 202612182)

    # Footprint: X in [-246..-142] (center -194, W=104 cm), Y in [+140..+338] (center +239, L=198 cm), floor FL_Z=50.0 cm!
    # Headboard against South wall (Y=336), footboard at Y=142 (below SW window sill Z=138 cm!)
    bx, by = -194.0, 239.0
    bw, bl = 104.0, 196.0
    hw, hl = 0.5 * bw, 0.5 * bl

    # 4 heavy chamfered oak corner posts with turned finial caps (foot posts Z=50..124, head posts Z=50..152 clear of South window!)
    for sx_p in (-1.0, 1.0):
        for sy_p in (-1.0, 1.0):
            px = bx + sx_p * (hw - 4.5)
            py = by + sy_p * (hl - 4.5)
            ph = 102.0 if sy_p > 0 else 74.0
            b.block((px, py, FL_Z + 0.5 * ph), (9.0, 9.0, ph), "DarkHewnTimber", S_WOOD, bevel_cm=0.65, segments=2, jitter_uv=True, long_axis=2)
            # Molded pyramid/chamfer cap finial
            b.block((px, py, FL_Z + ph + 1.8), (10.6, 10.6, 3.6), "DarkHewnTimber", S_WOOD, bevel_cm=0.75, segments=2)
            b.cylinder((px, py, FL_Z + ph + 3.2), (px, py, FL_Z + ph + 6.4), 3.6, 2.2, "WarmPlanedOak", S_WOOD, segs=12)
            # Forged-iron L-corner reinforcing brackets + domed bolts at bed-rail height (Z=86 cm)
            b.block((px + sx_p * 4.7, py, FL_Z + 38.0), (1.4, 8.2, 16.0), "ForgedIron", S_METAL, bevel_cm=0.18, segments=1)
            b.block((px, py + sy_p * 4.7, FL_Z + 38.0), (8.2, 1.4, 16.0), "ForgedIron", S_METAL, bevel_cm=0.18, segments=1)
            for bz_r in (FL_Z + 33.5, FL_Z + 42.5):
                b.block((px + sx_p * 5.6, py, bz_r), (1.0, 1.6, 1.6), "ForgedIron", S_METAL, bevel_cm=0.12, segments=1)

    # Heavy mortised oak side rails (Z=80..96 cm -> leaves Z=50..80 cm clear for under-bed sea-chest!)
    for sx_r in (-1.0, 1.0):
        if wild and sx_r > 0:
            # Wild: east side rail snapped and slumped down onto floor!
            b.beam((bx + hw - 4.5, by - hl + 6.0, FL_Z + 34.0), (bx + hw - 2.0, by + hl - 6.0, FL_Z + 6.5), 4.6, 15.0, "WildDebrisWood", S_WOOD)
        else:
            b.block((bx + sx_r * (hw - 4.5), by, FL_Z + 38.0), (4.6, bl - 16.0, 16.5), "DarkHewnTimber", S_WOOD, bevel_cm=0.45, segments=2, jitter_uv=True, long_axis=1)
            # Wooden draw-bore trunnel pegs locking side rail into corner posts
            for sy_t in (-hl + 8.0, hl - 8.0):
                b.cylinder((bx + sx_r * (hw - 1.5), by + sy_t, FL_Z + 38.0), (bx + sx_r * (hw + 0.6), by + sy_t, FL_Z + 38.0), 1.15, 1.05, "WarmPlanedOak", S_WOOD, segs=8)

    # Headboard (+Y) & Footboard (-Y) tongue-and-groove vertical walnut panels + top molded rails
    for sy_e, h_top in ((-1.0, 68.0), (1.0, 96.0)):
        ey = by + sy_e * (hl - 4.5)
        b.block((bx, ey, FL_Z + 36.0), (bw - 16.0, 5.2, 10.5), "DarkHewnTimber", S_WOOD, bevel_cm=0.4, segments=1, long_axis=0)
        b.block((bx, ey, FL_Z + h_top), (bw - 16.0, 6.2, 9.2), "DarkHewnTimber", S_WOOD, bevel_cm=0.5, segments=2, long_axis=0)
        # 5 vertical beveled walnut infill panels!
        n_pan = 5
        pw = (bw - 18.0) / n_pan
        p_h = (h_top - 41.0)
        p_zc = FL_Z + 41.0 + 0.5 * p_h
        for pi in range(n_pan):
            px_p = bx - 0.5 * (bw - 18.0) + (pi + 0.5) * pw
            b.block((px_p, ey, p_zc), (pw - 0.5, 2.8, p_h), "WarmPlanedOak", S_WOOD, bevel_cm=0.28, segments=1, jitter_uv=True, long_axis=2)

    # 8 Transverse Wooden Bed Slats (Z = FL_Z + 39..42 cm)
    for si in range(8):
        sy_s = by - hl + 18.0 + si * ((bl - 36.0) / 7.0)
        b.block((bx, sy_s, FL_Z + 40.5), (bw - 11.0, 12.0, 2.8), "WarmPlanedOak", S_WOOD, bevel_cm=0.2, segments=1, long_axis=0)

    # Sculpted Quilted Coastal Linen Mattress (Z = FL_Z + 42..61 cm)
    if not wild:
        b.pillow_cushion((bx, by, FL_Z + 51.5), (bw - 12.0, bl - 16.0, 17.5), "CoastalIvoryLinen", S_TEXTILE, bulge_cm=3.6, ripple_cm=0.75, nx=8, ny=14, flat_bottom=True)
        # Single continuous L-draped Indigo Herringbone Wool Blanket smoothly wrapping over the East mattress edge!
        b.draped_blanket(bx + 1.5, by - 25.0, FL_Z + 62.6, bw - 5.0, bl * 0.56, drop_z=24.0, thick_cm=2.6, mat="IndigoHerringboneWool", set_idx=S_TEXTILE)
        # Matching continuous folded Claret Wool top-cuff band across the upper blanket edge (+2.6 cm cleanly over blanket -> 0.0 cm2!)
        b.draped_blanket(bx + 1.8, by + 27.5, FL_Z + 65.2, bw - 2.6, 13.5, drop_z=23.5, thick_cm=2.4, mat="ClaretWoolTrim", set_idx=S_TEXTILE, nx_top=6, nx_drop=4, ny=4)
        # Plump Fisherman's Linen Pillow propped cleanly against headboard!
        b.pillow_cushion((bx, by + hl - 31.0, FL_Z + 68.5), (68.0, 42.0, 14.0), "CoastalIvoryLinen", S_TEXTILE, rot_deg=(-16.0, 2.0, 4.0), bulge_cm=4.2, ripple_cm=0.55, nx=8, ny=6)
    else:
        # Wild: sagging mildewed mattress + tumbled wool blanket spilled onto East floor (min_z >= FL_Z=50!)
        b.pillow_cushion((bx + 4.0, by - 4.0, FL_Z + 49.5), (bw - 13.0, bl - 18.0, 14.5), "HeavyCoastalCanvas", S_TEXTILE, rot_deg=(2.5, 5.5, -2.0), bulge_cm=2.0, ripple_cm=1.4, nx=8, ny=12)
        b.pillow_cushion((bx + hw + 18.0, by - 22.0, FL_Z + 6.8), (48.0, 76.0, 8.6), "IndigoHerringboneWool", S_TEXTILE, rot_deg=(0.0, 0.0, 18.0), bulge_cm=2.5, ripple_cm=1.6, nx=6, ny=8, flat_bottom=True)

    # Under-Bed Banded Oak & Iron Fisherman's Sea-Chest (grounded at FL_Z=50.0, peeking cleanly out East side!)
    ch_x = bx + (18.0 if not wild else 30.0)
    ch_y = by + (14.0 if not wild else -12.0)
    ch_yaw = -6.0 if not wild else 19.0
    # Chest timber body (68 x 44 x 25 cm -> top Z = 75 cm, 5 cm clear under bed rail Z = 80 cm!)
    b.block((ch_x, ch_y, FL_Z + 12.5), (44.0, 68.0, 25.0), "WarmPlanedOak", S_WOOD, rot_deg=(0, 0, ch_yaw), bevel_cm=0.55, segments=2, jitter_uv=True, long_axis=1)
    # Beveled chest lid (+1.5 cm lip, seated cleanly above chest body)
    lid_rot = (0.0, -22.0, ch_yaw) if wild else (0.0, 0.0, ch_yaw)
    lid_z = FL_Z + (30.5 if wild else 27.4)
    b.block((ch_x + (-5.0 if wild else 0.0), ch_y, lid_z), (46.0, 70.0, 4.2), "DarkHewnTimber", S_WOOD, rot_deg=lid_rot, bevel_cm=0.65, segments=2, long_axis=1)
    # 3 Forged-iron reinforcing bands wrapping chest (+1.4 cm proud of body & 0.8 cm clear of lid -> 0.0 cm2!)
    rad_c = math.radians(ch_yaw)
    ca_c, sa_c = math.cos(rad_c), math.sin(rad_c)
    for sy_band in (-24.0, 0.0, 24.0):
        px_b = ch_x - sy_band * sa_c
        py_b = ch_y + sy_band * ca_c
        b.block((px_b, py_b, FL_Z + 12.6), (47.2, 3.8, 24.2), "ForgedIron", S_METAL, rot_deg=(0, 0, ch_yaw), bevel_cm=0.18, segments=1)
    # Front iron lock hasp & brass keyhole plate on East-facing chest front (+1.0 cm proud of central iron band -> 0.0 cm2!)
    hx_f = ch_x + 24.8 * ca_c
    hy_f = ch_y + 24.8 * sa_c
    b.block((hx_f, hy_f, FL_Z + 20.5), (1.8, 6.2, 10.5), "AntiqueBrass", S_METAL, rot_deg=(0, 0, ch_yaw), bevel_cm=0.18, segments=1)
    for sy_h in (-34.8, 34.8):
        b.torus((ch_x - sy_h * sa_c, ch_y + sy_h * ca_c, FL_Z + 14.5), 4.6, 1.05, "BraidedHempRope", S_TEXTILE, axis="X", major_segs=14, minor_segs=6)

    # Exact walkable KBoxElem collider
    b.add_collider((bx + 2.0, by, FL_Z + 48.0), (bw + 8.0, bl + 4.0, 96.0))
    obj = b.finalize_object(ground_mud_cm=FL_Z - 5.0, deck_mud_z_cm=FL_Z, ao_radius_m=0.35)
    return obj, b.colliders


# =============================================================================
# 2. SM_FC_Int_AnglerWorkbench (_Wild) — SE SUNLIT TACKLE-TYING & FISH-PREP BENCH
# =============================================================================

def build_int_angler_workbench(wild: bool = False) -> tuple[bpy.types.Object, list]:
    name = "SM_FC_Int_AnglerWorkbench_Wild" if wild else "SM_FC_Int_AnglerWorkbench"
    clear_scene()
    b = InteriorBuilder(name, seed=202612183 if not wild else 202612184)

    # Positioned along East wall South wing: X in [+172..+246] (W=74 cm), Y in [+142..+334] (L=192 cm)
    # Top Z = FL_Z + 84.0 = 134.0 cm (4 cm cleanly below East-South window sill Z=138 cm!)
    wx, wy = 209.0, 238.0
    ww, wl = 74.0, 192.0
    top_z = FL_Z + 84.0

    # 5 Individual Heavy Butcher-Block Oak Worktop Planks (each 14.2 cm wide x 7.0 cm thick!)
    n_pl = 5
    pw = ww / n_pl
    for pi in range(n_pl):
        px = wx - 0.5 * ww + (pi + 0.5) * pw
        b.block((px, wy, top_z - 3.5), (pw - 0.35, wl, 7.0), "ButcherBlockOak", S_WOOD, bevel_cm=0.45, segments=2, jitter_uv=True, long_axis=1)
    # End-grain clamped walnut breadboard ends + iron through-rod nuts!
    for sy_e in (-1.0, 1.0):
        b.block((wx, wy + sy_e * (0.5 * wl + 2.4), top_z - 3.5), (ww + 1.2, 4.8, 7.2), "WalnutEndGrain", S_WOOD, bevel_cm=0.45, segments=2, long_axis=0)
        for bx_n in (wx - 24.0, wx, wx + 24.0):
            b.cylinder((bx_n, wy + sy_e * (0.5 * wl + 4.4), top_z - 3.5), (bx_n, wy + sy_e * (0.5 * wl + 5.8), top_z - 3.5), 1.4, 1.2, "ForgedIron", S_METAL, segs=6)

    # Heavy Mortised Trestle Legs (4 legs grounded dead-flush at FL_Z=50.0!) + Aprons + Lower Supply Shelf (Z=FL_Z+22)
    for sx_l in (-28.0, 28.0):
        for sy_l in (-80.0, 80.0):
            b.block((wx + sx_l, wy + sy_l, FL_Z + 38.5), (9.4, 9.4, 77.0), "DarkHewnTimber", S_WOOD, bevel_cm=0.55, segments=2, jitter_uv=True, long_axis=2)
    for sy_a in (-80.0, 80.0):
        b.block((wx, wy + sy_a, top_z - 13.2), (48.0, 5.2, 10.0), "DarkHewnTimber", S_WOOD, bevel_cm=0.35, segments=1, long_axis=0)
        b.block((wx, wy + sy_a, FL_Z + 19.0), (48.0, 6.2, 6.4), "DarkHewnTimber", S_WOOD, bevel_cm=0.35, segments=1, long_axis=0)
    for sx_a in (-28.0, 28.0):
        b.block((wx + sx_a, wy, top_z - 13.2), (5.2, 150.0, 10.0), "DarkHewnTimber", S_WOOD, bevel_cm=0.35, segments=1, long_axis=1)
        b.block((wx + sx_a, wy, FL_Z + 19.0), (6.2, 150.0, 6.4), "DarkHewnTimber", S_WOOD, bevel_cm=0.35, segments=1, long_axis=1)
    # 4 Slatted oak lower shelf boards (top Z = FL_Z + 25.0 cm)
    for sbi in range(4):
        sbx = wx - 22.5 + sbi * 15.0
        b.block((sbx, wy, FL_Z + 23.6), (13.4, 166.0, 2.8), "WarmPlanedOak", S_WOOD, bevel_cm=0.25, segments=1, jitter_uv=True, long_axis=1)

    # Front Wooden Angler's Tackle-Tying Vise (mounted on front-left apron X=wx-38, Y=wy-56)
    vy = wy - 56.0
    b.block((wx - 40.5, vy, top_z - 9.0), (5.2, 34.0, 14.0), "WarmPlanedOak", S_WOOD, bevel_cm=0.45, segments=2, long_axis=1)
    b.cylinder((wx - 49.0, vy, top_z - 10.0), (wx - 34.0, vy, top_z - 10.0), 2.2, 2.2, "ForgedIron", S_METAL, segs=12)
    b.cylinder((wx - 47.5, vy - 12.0, top_z - 10.0), (wx - 47.5, vy + 12.0, top_z - 10.0), 1.35, 1.35, "CarvedHeartwoodOak", S_WOOD, segs=10)

    # --- LOWER SHELF STORAGE PROPS (resting dead-flush at shelf_z = FL_Z + 25.0 = 75.0 cm!) ---
    sh_z = FL_Z + 25.0
    # 2 Oak Bait Buckets with forged iron hoops & raised bail handles!
    for idx_bk, (bk_x, bk_y) in enumerate(((wx - 4.0, wy - 50.0), (wx + 6.0, wy - 10.0))):
        rot_bk = (0.0, 74.0, 25.0) if (wild and idx_bk == 1) else (0.0, 0.0, 0.0)
        z_bk = sh_z + (12.0 if (wild and idx_bk == 1) else 0.0)
        b.lathe_profile((bk_x, bk_y, z_bk), [(10.5, 0.0), (12.5, 22.0), (13.2, 24.5), (11.6, 24.8), (10.2, 2.5)], "WarmPlanedOak", S_WOOD, segs=16, rot_deg=rot_bk, smooth=False)
        for hz_b in (5.5, 19.5):
            if not (wild and idx_bk == 1):
                b.torus((bk_x, bk_y, z_bk + hz_b), 11.4 + hz_b * 0.09, 0.65, "ForgedIron", S_METAL, axis="Z", major_segs=18, minor_segs=6)
        if not (wild and idx_bk == 1):
            b.torus((bk_x, bk_y, z_bk + 24.5), 12.8, 0.65, "ForgedIron", S_METAL, axis="X", major_segs=16, minor_segs=6)
    # Coiled Spare Braided Anchor Rope (South end of lower shelf!)
    for rci in range(4):
        b.torus((wx + 2.0, wy + 48.0, sh_z + 2.4 + rci * 4.2), 16.5 - rci * 1.1, 2.3, "BraidedHempRope", S_TEXTILE, axis="Z", major_segs=20, minor_segs=8)

    # --- WORKTOP STORYTELLING PROPS (resting dead-flush at top_z = 134.0 cm!) ---
    # 1. Open Hinged Multi-Compartment Oak Tackle Box (Y = wy - 44 = 194 cm; real 4-wall hollow perimeter + recessed floor -> 0.0 cm2 Z-fight!)
    tx, ty = wx + 2.0, wy - 44.0
    b.block((tx, ty, top_z + 4.0), (28.0, 44.0, 8.0), "CarvedHeartwoodOak", S_WOOD, bevel_cm=0.35, segments=1, long_axis=1)
    # Raised outer lip rim walls (+1.6 cm above tray base -> crisp shadow tray!)
    for sx_tb in (-13.1, 13.1):
        b.block((tx + sx_tb, ty, top_z + 9.1), (1.8, 44.0, 2.2), "CarvedHeartwoodOak", S_WOOD, bevel_cm=0.18, segments=1, long_axis=1)
    for sy_tb in (-21.1, 21.1):
        b.block((tx, ty + sy_tb, top_z + 9.1), (24.0, 1.8, 2.2), "CarvedHeartwoodOak", S_WOOD, bevel_cm=0.18, segments=1, long_axis=0)
    # Dark tray liner resting cleanly on top_z + 8.1..8.9 (0.6 cm below rim walls & 0.4 cm inset from inner walls!)
    b.block((tx, ty, top_z + 8.4), (23.6, 39.6, 0.8), "DarkHewnTimber", S_WOOD, bevel_cm=0.05, segments=1)
    for dy_d in (-10.0, 4.0):
        b.block((tx, ty + dy_d, top_z + 9.5), (22.8, 1.2, 1.4), "WarmPlanedOak", S_WOOD, bevel_cm=0.1, segments=1)
    b.block((tx - 1.5, ty + 12.5, top_z + 9.5), (1.2, 14.8, 1.4), "WarmPlanedOak", S_WOOD, bevel_cm=0.1, segments=1)
    # Open hinged oak lid standing crisply upright at +12 deg back-tilt, seated right on rear hinge edge (100% clear of East window!)
    lid_deg = 24.0 if wild else 12.0
    b.block((tx + 17.0, ty, top_z + 23.2), (2.8, 44.0, 27.5), "CarvedHeartwoodOak", S_WOOD, rot_deg=(0.0, lid_deg, 0.0), bevel_cm=0.35, segments=1, long_axis=1)
    # Recessed brass lid inner latch lip + twin brass lid hinges & front clasp!
    for hy_t in (-14.0, 14.0):
        b.block((tx + 14.6, ty + hy_t, top_z + 9.4), (1.8, 3.6, 2.4), "AntiqueBrass", S_METAL, bevel_cm=0.1, segments=1)
    b.block((tx - 14.6, ty, top_z + 7.2), (1.4, 4.2, 4.8), "AntiqueBrass", S_METAL, bevel_cm=0.15, segments=1)

    # Inside Tackle Box: 5 Vivid Red-and-Cork Bobbers (front compartment, super visible!), 2 Wound Hemp Line Spools & Brass Reel!
    for bi, (bx_o, by_o) in enumerate(((-5.5, 11.5), (0.5, 14.5), (5.5, 11.0), (-5.0, -15.5), (3.5, -14.5))):
        b.lathe_profile((tx + bx_o, ty + by_o, top_z + 8.9), [(0.3, 0.0), (1.8, 1.5), (2.15, 2.8)], "NaturalCork", S_METAL, segs=12)
        b.lathe_profile((tx + bx_o, ty + by_o, top_z + 11.7), [(2.1, 0.0), (1.9, 1.3), (0.35, 2.6)], "PaintedBobberRed", S_METAL, segs=12)
    # 2 Turned Wooden Leader-Line Spools (spaced cleanly 7.8 cm apart -> 0.0 cm2!)
    for sy_sp in (-6.5, 1.2):
        b.cylinder((tx - 6.0, ty + sy_sp, top_z + 8.9), (tx - 6.0, ty + sy_sp, top_z + 13.6), 2.8, 2.8, "BraidedHempRope", S_METAL, segs=12)
        b.cylinder((tx - 6.0, ty + sy_sp, top_z + 13.4), (tx - 6.0, ty + sy_sp, top_z + 14.3), 3.4, 3.4, "DarkHewnTimber", S_WOOD, segs=12)
    # Spare Centerpin Brass Reel resting beside tackle box on worktop!
    b.cylinder((tx - 21.0, ty - 14.0, top_z + 0.0), (tx - 21.0, ty - 14.0, top_z + 4.4), 5.2, 5.2, "AntiqueBrass", S_METAL, segs=18)
    b.cylinder((tx - 21.0, ty - 14.0, top_z + 0.8), (tx - 21.0, ty - 14.0, top_z + 3.6), 4.4, 4.4, "BraidedHempRope", S_METAL, segs=16)
    b.cylinder((tx - 18.5, ty - 14.0, top_z + 4.2), (tx - 18.5, ty - 14.0, top_z + 6.4), 0.75, 0.85, "NaturalCork", S_METAL, segs=8)

    # 2. Fish-Prep Zone (South half of worktop, Y = wy + 44 -> reserves clear platter space for user's M4 Fish!)
    fx, fy = wx - 6.0, wy + 44.0
    # Thick end-grain walnut filleting board (36 x 52 x 3.6 cm, leaving clean center for fish!)
    b.block((fx, fy, top_z + 1.8), (36.0, 52.0, 3.6), "WalnutEndGrain", S_WOOD, rot_deg=(0, 0, 3.0), bevel_cm=0.45, segments=2, long_axis=1)
    # Curved Forged Steel Filleting Knife + Walnut Riveted Grip resting along front-left edge of board!
    kx, ky, kz = fx - 11.0, fy - 10.0, top_z + 4.3
    b.block((kx, ky - 7.0, kz), (2.4, 12.0, 1.8), "CarvedHeartwoodOak", S_WOOD, rot_deg=(0, 0, -14.0), bevel_cm=0.45, segments=2)
    b.block((kx + 0.5, ky - 0.5, kz), (2.6, 2.0, 2.0), "AntiqueBrass", S_METAL, rot_deg=(0, 0, -14.0), bevel_cm=0.2, segments=1)
    b.block((kx + 3.2, ky + 9.5, kz), (2.2, 19.0, 0.55), "PolishedBladeSteel", S_METAL, rot_deg=(0, 0, -14.0), bevel_cm=0.15, segments=1)
    # River-slate sharpening whetstone resting cleanly East of board (clear of rotated board!)
    b.block((fx + 26.5, fy - 12.0, top_z + 2.2), (7.5, 19.5, 4.4), "ChiseledFlagstone", S_CERAMIC, rot_deg=(0, 0, 8.0), bevel_cm=0.45, segments=1)
    # Glazed Stoneware Coarse-Salt Crock + Coastal Blue Oil Jug + Brass Fisherman's Desk Oil-Lamp!
    _add_stoneware_crock(b, wx + 20.5, wy + 77.0, top_z, r_cm=7.4, h_cm=15.0, mat="GlazedStoneware", corked=True, rot_deg=(0.0, 78.0, 20.0) if wild else (0, 0, 0))
    _add_amber_bottle(b, wx + 22.0, wy + 16.0, top_z, scale=0.92)
    # Warm Antique Brass Oil Lamp (North-East rear corner of workbench, Y = wy - 76)
    lx, ly = wx + 16.0, wy - 78.0
    b.lathe_profile((lx, ly, top_z), [(7.2, 0.0), (7.6, 1.8), (4.6, 3.8), (7.0, 8.8), (6.4, 12.8), (3.4, 15.0), (4.2, 16.2)], "AntiqueBrass", S_METAL, segs=18)
    b.lathe_profile((lx, ly, top_z + 16.0), [(3.2, 0.0), (4.8, 5.5), (3.4, 12.5), (2.6, 17.5)], "AmberGlassBottle", S_CERAMIC, segs=16)
    if not wild:
        b.cylinder((lx, ly, top_z + 17.5), (lx, ly, top_z + 21.8), 1.3, 0.5, "LanternGlow", -1, segs=10)

    # 3. Craftsman's Turned Oak Workshop Stool tucked naturally in front of bench (X=138, Y=240)!
    _add_pegged_stool(b, 138.0, 240.0, FL_Z, yaw_deg=14.0, tipped=wild)

    # Exact UE KBoxElem colliders (Workbench + Workshop Stool)
    b.add_collider((wx, wy, FL_Z + 44.0), (ww + 6.0, wl + 6.0, 88.0))
    b.add_collider((138.0, 240.0, FL_Z + 24.0), (44.0, 44.0, 48.0))
    obj = b.finalize_object(ground_mud_cm=FL_Z - 5.0, deck_mud_z_cm=FL_Z, ao_radius_m=0.35)
    return obj, b.colliders


# =============================================================================
# 3. SM_FC_Int_RodAndGearRack (_Wild) — NE ROD RACK, LANDING NET, BENCH & CREEL
# =============================================================================

def build_int_rod_and_gear_rack(wild: bool = False) -> tuple[bpy.types.Object, list]:
    name = "SM_FC_Int_RodAndGearRack_Wild" if wild else "SM_FC_Int_RodAndGearRack"
    clear_scene()
    b = InteriorBuilder(name, seed=202612185 if not wild else 202612186)

    # Part A: Standing Hand-Carved Oak Fishing-Rod Rack in solid NE corner (X=214, Y=-302, clear of NE window Y in [-254..-142]!)
    rx, ry = 214.0, -302.0
    # Weighted stepped oak plinth base (grounded dead-flush at FL_Z = 50.0 cm!)
    b.block((rx, ry, FL_Z + 3.2), (46.0, 68.0, 6.4), "DarkHewnTimber", S_WOOD, bevel_cm=0.65, segments=2, long_axis=1)
    b.block((rx + 4.0, ry, FL_Z + 8.0), (36.0, 60.0, 3.6), "WarmPlanedOak", S_WOOD, bevel_cm=0.45, segments=1, long_axis=1)
    # 2 Carved chamfered side uprights + arched top pediment + notched mid-cradle bar
    for sy_u in (-28.0, 28.0):
        b.block((rx + 8.0, ry + sy_u, FL_Z + 66.0), (24.0, 5.6, 120.0), "DarkHewnTimber", S_WOOD, bevel_cm=0.55, segments=2, long_axis=2)
        b.block((rx + 18.0, ry + sy_u, FL_Z + 22.0), (2.2, 6.6, 22.0), "ForgedIron", S_METAL, bevel_cm=0.18, segments=1)
    b.block((rx + 12.0, ry, FL_Z + 123.0), (14.0, 64.0, 9.0), "DarkHewnTimber", S_WOOD, bevel_cm=0.6, segments=2, long_axis=1)
    b.block((rx + 4.0, ry, FL_Z + 92.0), (12.0, 54.0, 5.2), "CarvedHeartwoodOak", S_WOOD, bevel_cm=0.4, segments=2, long_axis=1)
    # 4 Brass butt-cup rings recessed on rack base!
    for yi_c in (-19.0, -6.0, 7.0, 20.0):
        b.torus((rx + 4.0, ry + yi_c, FL_Z + 10.2), 3.0, 0.55, "AntiqueBrass", S_METAL, axis="Z", major_segs=14, minor_segs=6)

    # 3 Detailed Split-Bamboo Fishing Rods standing proudly in the rack (tips Z~262..276 cm, cleanly below 290 cm eave!)
    rod_specs = [
        ((rx + 4.0, ry - 19.0, FL_Z + 10.0), (rx + 12.0, ry - 21.0, FL_Z + 224.0), True),
        ((rx + 4.0, ry - 6.0,  FL_Z + 10.0), (rx + 10.0, ry - 5.0,  FL_Z + 216.0), True),
        ((rx + 4.0, ry + 7.0,  FL_Z + 10.0), (rx + 14.0, ry + 9.0,  FL_Z + 208.0), False),
    ]
    for ri, (bp, tp, bob) in enumerate(rod_specs):
        if wild and ri == 2:
            # Wild: 3rd rod slipped out diagonally onto floor!
            _add_fishing_rod(b, (rx - 22.0, ry + 26.0, FL_Z + 4.0), (rx + 14.0, ry + 14.0, FL_Z + 146.0), has_bobber=False)
        else:
            _add_fishing_rod(b, bp, tp, has_bobber=bob)

    # Bent-Ash Long-Handled Woven Landing Net resting in the 4th rack slot (ry + 20)!
    n_p0 = Vector((rx + 3.0, ry + 20.0, FL_Z + 10.0))
    n_p1 = Vector((rx + 11.0, ry + 21.0, FL_Z + 136.0))
    b.cylinder((n_p0.x, n_p0.y, n_p0.z), (n_p1.x, n_p1.y, n_p1.z), 1.65, 1.45, "CarvedHeartwoodOak", S_WOOD, segs=12)
    # Co-axial leather grip sleeve (+0.55 cm proud of ash shaft -> 0.0 cm2!)
    g_a = n_p0.lerp(n_p1, 0.04)
    g_b = n_p0.lerp(n_p1, 0.24)
    b.cylinder((g_a.x, g_a.y, g_a.z), (g_b.x, g_b.y, g_b.z), 2.15, 2.05, "SaddleLeather", S_TEXTILE, segs=12)
    # Oval steam-bent walnut net hoop (Z = FL_Z + 136..182 cm) + woven mesh bag!
    hoop_pts = []
    for k in range(20):
        ang = (k / 20) * 2.0 * math.pi
        hoop_pts.append((n_p1.x + 2.5 * math.sin(ang), n_p1.y + 15.0 * math.sin(ang), n_p1.z + 22.0 - 22.0 * math.cos(ang)))
    b.tube_path(hoop_pts, radius_cm=1.15, mat="WarmPlanedOak", set_idx=S_WOOD, segs=8, cyclic=True)
    # Sculpted hanging woven mesh net pouch inside hoop
    b.lathe_profile(
        (n_p1.x + 1.0, n_p1.y, n_p1.z + 22.0),
        [(13.5, 0.0), (11.0, -14.0), (6.8, -26.0), (1.8, -32.0)],
        "BraidedHempRope", S_TEXTILE, segs=14, rot_deg=(0.0, 90.0, 0.0), smooth=True,
    )

    # Part B: Low Slatted Gear Bench & Woven Willow Fisherman's Creel Basket beneath NE Window (Y in [-252..-140], Z=50..90 < 138 sill!)
    gx, gy = 218.0, -196.0
    # 3 Slatted Oak Bench Top Planks (top Z = FL_Z + 44 = 94 cm) + mortised legs & stretcher!
    for bi in range(3):
        b.block((gx - 15.0 + bi * 15.0, gy, FL_Z + 42.0), (13.6, 108.0, 4.0), "WarmPlanedOak", S_WOOD, bevel_cm=0.4, segments=2, jitter_uv=True, long_axis=1)
    for sy_gl in (-44.0, 44.0):
        b.block((gx, gy + sy_gl, FL_Z + 20.0), (42.0, 6.2, 40.0), "DarkHewnTimber", S_WOOD, bevel_cm=0.5, segments=2, long_axis=2)
    b.block((gx, gy, FL_Z + 16.0), (6.4, 92.0, 7.2), "DarkHewnTimber", S_WOOD, bevel_cm=0.35, segments=1, long_axis=1)

    # Authentic Trapezoidal Woven Willow Fisherman's Creel Basket on Gear Bench (Z = FL_Z + 44.0 = 94.0 cm!)
    cr_x = gx - 1.0
    cr_y = gy - 16.0
    cr_z = FL_Z + 44.0
    cr_rot = (0.0, 0.0, 26.0) if wild else (0.0, 0.0, -8.0)
    m_cr = Euler((0.0, 0.0, math.radians(cr_rot[2])), "XYZ").to_matrix()
    b.block((cr_x, cr_y, cr_z + 11.5), (22.0, 36.0, 23.0), "WovenWickerStraw", S_TEXTILE, rot_deg=cr_rot, bevel_cm=2.0, segments=2, long_axis=1)
    # Hinged creel lid (Z=22.4..25.6) + fish-drop slot + leather binding straps strictly proud on all sides -> 0.0 cm2!
    lid_off_z = 24.4 if not wild else 25.0
    lid_rot = (0.0, -14.0 if wild else 0.0, cr_rot[2])
    b.block((cr_x, cr_y, cr_z + lid_off_z), (23.6, 37.6, 3.2), "WovenWickerStraw", S_TEXTILE, rot_deg=lid_rot, bevel_cm=0.75, segments=2, long_axis=1)
    b.block((cr_x, cr_y, cr_z + lid_off_z + 2.1), (6.5, 11.5, 1.0), "DarkHewnTimber", S_WOOD, rot_deg=lid_rot, bevel_cm=0.2, segments=1)
    for sy_st in (-10.0, 10.0):
        off_s = m_cr @ Vector((0.0, sy_st, 0.0))
        b.block((cr_x + off_s.x, cr_y + off_s.y, cr_z + 13.9), (25.2, 2.8, 25.4), "SaddleLeather", S_TEXTILE, rot_deg=cr_rot, bevel_cm=0.2, segments=1)
    off_bk = m_cr @ Vector((-13.6, 0.0, 0.0))
    b.block((cr_x + off_bk.x, cr_y + off_bk.y, cr_z + 17.5), (1.4, 4.4, 5.2), "AntiqueBrass", S_METAL, rot_deg=cr_rot, bevel_cm=0.18, segments=1)

    # Glazed Coastal-Blue Stoneware Water Jug with curved ceramic handle resting beside Creel!
    jx_j, jy_j = gx + 2.0, gy + 26.0
    j_rot = (72.0, 0.0, 18.0) if wild else (0.0, 0.0, 0.0)
    b.lathe_profile(
        (jx_j, jy_j, cr_z + (8.0 if wild else 0.0)),
        [(6.4, 0.0), (9.4, 6.5), (9.8, 13.5), (7.6, 19.5), (3.4, 23.0), (4.2, 26.5), (3.2, 27.4)],
        "CoastalBlueCeramic", S_CERAMIC, segs=18, rot_deg=j_rot, smooth=True,
    )
    if not wild:
        b.torus((jx_j - 6.8, jy_j, cr_z + 18.5), 4.6, 1.05, "CoastalBlueCeramic", S_CERAMIC, axis="Y", major_segs=14, minor_segs=6)
        b.lathe_profile((jx_j, jy_j, cr_z + 26.8), [(2.6, 0.0), (3.2, 3.0), (2.9, 3.4)], "NaturalCork", S_CERAMIC, segs=12)

    # Pair of Tall Saddle-Leather Fisherman's Wader Boots tucked neatly on floor underneath gear bench!
    for bi, by_b in enumerate((-12.0, 12.0)):
        bx_b = gx - 4.0 + (bi * 3.0)
        by_pos = gy + by_b
        b.block((bx_b - 5.5, by_pos, FL_Z + 4.2), (24.0, 11.2, 8.4), "SaddleLeather", S_TEXTILE, rot_deg=(0, 0, -10.0 + bi * 16.0), bevel_cm=1.8, segments=2)
        b.cylinder((bx_b + 1.5, by_pos, FL_Z + 6.0), (bx_b + 2.5, by_pos, FL_Z + 33.0), 5.4, 6.2, "SaddleLeather", S_TEXTILE, segs=14)
        b.torus((bx_b + 2.5, by_pos, FL_Z + 32.0), 6.4, 1.0, "SaddleLeather", S_TEXTILE, axis="Z", major_segs=14, minor_segs=6)

    # Exact UE KBoxElem colliders (NE Rod Rack + Gear Bench)
    b.add_collider((rx + 2.0, ry, FL_Z + 72.0), (54.0, 74.0, 144.0))
    b.add_collider((gx, gy, FL_Z + 34.0), (52.0, 114.0, 68.0))
    obj = b.finalize_object(ground_mud_cm=FL_Z - 5.0, deck_mud_z_cm=FL_Z, ao_radius_m=0.35)
    return obj, b.colliders


# =============================================================================
# 4. SM_FC_Int_HearthTableAndBenches (_Wild) — NW CHART TABLE, STOOLS, RUG & HEARTH TOOLS
# =============================================================================

def build_int_hearth_table_and_benches(wild: bool = False) -> tuple[bpy.types.Object, list]:
    name = "SM_FC_Int_HearthTableAndBenches_Wild" if wild else "SM_FC_Int_HearthTableAndBenches"
    clear_scene()
    b = InteriorBuilder(name, seed=202612187 if not wild else 202612188)

    # Part A: Heavy Fisherman's Oak Trestle Dining & Lake-Chart Table (NW zone: X in [-226..-130], Y in [-236..-122])
    # Top Z = FL_Z + 78.0 = 128.0 cm (cleanly below West-North window sill Z=138 & well clear of corridor Y=-96!)
    tx, ty = -178.0, -179.0
    tw, tl = 96.0, 114.0
    t_top = FL_Z + 78.0
    t_yaw = 5.5 if wild else 0.0

    # 4 Hand-planed wide walnut tabletop planks + cleated breadboard ends + iron bolts
    for pi in range(4):
        px = tx - 0.5 * tw + (pi + 0.5) * (tw / 4.0)
        b.block((px, ty, t_top - 2.6), (tw / 4.0 - 0.45, tl, 5.2), "WarmPlanedOak", S_WOOD, rot_deg=(0, 0, t_yaw), bevel_cm=0.45, segments=2, jitter_uv=True, long_axis=1)
    # Twin carved T-foot trestle pedestals + through-wedged central oak stretcher!
    for sy_t in (-40.0, 40.0):
        b.block((tx, ty + sy_t, FL_Z + 4.4), (78.0, 12.0, 8.8), "DarkHewnTimber", S_WOOD, rot_deg=(0, 0, t_yaw), bevel_cm=0.8, segments=2, long_axis=0)
        b.block((tx, ty + sy_t, FL_Z + 40.5), (14.0, 10.5, 68.0), "DarkHewnTimber", S_WOOD, rot_deg=(0, 0, t_yaw), bevel_cm=0.6, segments=2, long_axis=2)
        b.block((tx, ty + sy_t, t_top - 8.0), (74.0, 9.5, 6.2), "DarkHewnTimber", S_WOOD, rot_deg=(0, 0, t_yaw), bevel_cm=0.45, segments=1, long_axis=0)
        for sx_b in (-1.0, 1.0):
            b.beam((tx + sx_b * 5.0, ty + sy_t, FL_Z + 14.0), (tx + sx_b * 28.0, ty + sy_t, FL_Z + 8.5), 6.2, 6.2, "DarkHewnTimber", S_WOOD)
    b.block((tx, ty, FL_Z + 22.0), (8.2, 98.0, 9.6), "DarkHewnTimber", S_WOOD, rot_deg=(0, 0, t_yaw), bevel_cm=0.45, segments=1, long_axis=1)
    # Wedged oak tusks locking stretcher through trestle legs
    for sy_w in (-47.5, 47.5):
        b.block((tx, ty + sy_w, FL_Z + 22.5), (3.4, 3.8, 15.5), "CarvedHeartwoodOak", S_WOOD, rot_deg=(8.0, 0, t_yaw), bevel_cm=0.25, segments=1)

    # --- TABLETOP STORYTELLING PROPS (resting dead-flush at t_top = 128.0 cm!) ---
    # 1. Unrolled Emerald Lake Parchment Chart with rolled scroll edges!
    chx, chy = tx - 8.0, ty - 14.0
    b.block((chx, chy, t_top + 0.35), (42.0, 56.0, 0.7), "LakeChartParchment", S_CERAMIC, rot_deg=(0, 0, -7.0), bevel_cm=0.15, segments=1)
    for dy_sc in (-27.8, 27.8):
        b.cylinder((chx - 20.5, chy + dy_sc, t_top + 1.45), (chx + 20.5, chy + dy_sc, t_top + 1.45), 1.45, 1.45, "LakeChartParchment", S_CERAMIC, segs=12)
    # Heavy Antique Brass Maritime Compass holding chart corner flat + Inkwell & Quill!
    b.lathe_profile((chx + 14.0, chy - 18.0, t_top + 0.65), [(4.4, 0.0), (4.6, 1.6), (4.2, 2.2), (3.6, 1.9)], "AntiqueBrass", S_METAL, segs=18)
    b.cylinder((chx + 14.0, chy - 18.0, t_top + 2.5), (chx + 14.0, chy - 18.0, t_top + 2.85), 3.4, 3.4, "CoastalIvoryLinen", S_TEXTILE, segs=16)
    b.block((chx + 14.0, chy - 18.0, t_top + 3.0), (0.6, 5.2, 0.3), "ForgedIron", S_METAL, rot_deg=(0, 0, 34.0), bevel_cm=0.05, segments=1)
    # Amber Inkwell
    b.lathe_profile((chx - 16.0, chy - 20.0, t_top + 0.65), [(2.8, 0.0), (3.2, 3.4), (1.6, 5.0), (2.1, 6.2)], "AmberGlassBottle", S_CERAMIC, segs=14)

    # 2. Glazed Stoneware Fish-Stew Bowl + Carved Wooden Spoon + Iron Tankard Mug + Corked Cider Bottle!
    bx_s, by_s = tx + 22.0, ty + 24.0
    b.lathe_profile((bx_s, by_s, t_top), [(6.8, 0.0), (10.4, 4.2), (11.2, 7.6), (10.2, 8.0), (8.2, 2.6)], "GlazedStoneware", S_CERAMIC, segs=20, smooth=True)
    # Carved wooden spoon resting across bowl rim
    b.cylinder((bx_s - 7.0, by_s - 5.0, t_top + 8.6), (bx_s + 11.0, by_s + 8.0, t_top + 7.2), 0.7, 0.55, "CarvedHeartwoodOak", S_WOOD, segs=8)
    b.lathe_profile((bx_s - 7.5, by_s - 5.4, t_top + 8.0), [(2.4, 0.0), (2.6, 0.8), (1.4, 1.2)], "CarvedHeartwoodOak", S_WOOD, segs=12)
    # Pewter/Forged-Iron Ale Tankard Mug
    mx, my = tx + 26.0, ty - 6.0
    b.lathe_profile((mx, my, t_top), [(5.2, 0.0), (4.8, 12.2), (5.1, 13.4), (4.4, 13.6), (4.2, 2.0)], "ForgedIron", S_METAL, segs=16)
    b.torus((mx + 5.2, my, t_top + 7.2), 3.6, 0.75, "ForgedIron", S_METAL, axis="Y", major_segs=14, minor_segs=6)
    # Corked Amber Cider Bottle
    _add_amber_bottle(b, tx - 26.0, ty + 34.0, t_top, scale=1.05, rot_deg=(0.0, 82.0, 28.0) if wild else (0, 0, 0))

    # Part B: 2 Hand-Hewn Pegged Fisherman's Stools tucked around table (100% clear of fireplace hearth slab & doorway corridor!)
    _add_pegged_stool(b, -108.0, -168.0, FL_Z, yaw_deg=-12.0, tipped=wild)
    _add_pegged_stool(b, -176.0, -264.0, FL_Z, yaw_deg=18.0, tipped=False)

    # Part C: Woven Coastal Herringbone Hearth Rug in front of Stone Fireplace (Z=50.0..51.1 cm, NoCollision!)
    # Positioned at X=0, Y=-174 (width 186 cm, depth 116 cm -> Y in [-232..-116], cleanly clear of hearth slab Y=-247 & corridor!)
    rx_g, ry_g = 0.0, -174.0
    b.block((rx_g, ry_g, FL_Z + 0.55), (186.0, 116.0, 1.1), "IndigoHerringboneWool", S_TEXTILE, bevel_cm=0.35, segments=1, long_axis=0)
    # Woven Coastal Claret & Ivory border inlay bands (+0.18 cm proud -> 0.0 cm^2 coplanar!)
    for sy_rb in (-44.0, 44.0):
        b.block((rx_g, ry_g + sy_rb, FL_Z + 0.72), (178.0, 9.0, 1.1), "ClaretWoolTrim", S_TEXTILE, bevel_cm=0.2, segments=1, long_axis=0)
    for sx_rb in (-76.0, 76.0):
        b.block((rx_g + sx_rb, ry_g, FL_Z + 0.72), (9.0, 78.0, 1.1), "CoastalIvoryLinen", S_TEXTILE, bevel_cm=0.2, segments=1, long_axis=1)
    # 12 braided fringe tassels along West & East rug ends!
    for sx_fr in (-95.5, 95.5):
        for fi in range(10):
            fy_t = ry_g - 50.0 + fi * 11.1
            b.cylinder((sx_fr - 2.4, fy_t, FL_Z + 0.48), (sx_fr + 2.4, fy_t, FL_Z + 0.48), 0.45, 0.40, "CoastalIvoryLinen", S_TEXTILE, segs=6)

    # Part D: Wrought-Iron Hearth Tool Stand + Curved Firewood Cradle beside NW Fireplace Cheek (X=-128, Y=-312, clear of cheek X=-102!)
    hx, hy = -128.0, -312.0
    # Curved forged-iron U-cradle hoops holding 6 split firewood logs!
    for sx_cr in (-16.0, 16.0):
        pts_u = [
            (hx + sx_cr, hy - 18.0, FL_Z + 38.0),
            (hx + sx_cr, hy - 16.0, FL_Z + 12.0),
            (hx + sx_cr, hy, FL_Z + 5.0),
            (hx + sx_cr, hy + 16.0, FL_Z + 12.0),
            (hx + sx_cr, hy + 18.0, FL_Z + 38.0),
        ]
        b.tube_path(pts_u, radius_cm=1.35, mat="ForgedIron", set_idx=S_METAL, segs=8)
        # Scroll feet touching FL_Z = 50.0!
        b.block((hx + sx_cr, hy, FL_Z + 2.0), (3.4, 34.0, 4.0), "ForgedIron", S_METAL, bevel_cm=0.4, segments=1)
    b.block((hx, hy, FL_Z + 5.5), (36.0, 3.2, 2.4), "ForgedIron", S_METAL, bevel_cm=0.2, segments=1)
    # 6 Stacked bark-on split oak firewood logs nestled cleanly inside iron cradle!
    for lx_off, lz_off, lr_l in (
        (-9.0, 13.0, 4.8), (0.0, 12.5, 5.2), (9.5, 13.5, 4.6),
        (-5.0, 21.5, 4.6), (5.2, 22.0, 4.8), (0.5, 29.5, 4.4),
    ):
        b.cylinder((hx - 21.0, hy + lx_off, FL_Z + lz_off), (hx + 21.0, hy + lx_off + 1.0, FL_Z + lz_off + 0.5), lr_l, lr_l * 0.94, "FirewoodBark", S_CERAMIC, segs=12, rings=2, organic_wobble_cm=0.5)
    # Tall Forged-Iron Hearth Tool Stand (poker + ash shovel + tongs) tucked at X=+124, Y=-310 on NE fireplace cheek!
    stx, sty = 124.0, -310.0
    b.lathe_profile((stx, sty, FL_Z), [(11.5, 0.0), (11.0, 2.2), (5.5, 5.5), (2.2, 9.0)], "ForgedIron", S_METAL, segs=16)
    b.cylinder((stx, sty, FL_Z + 8.0), (stx, sty, FL_Z + 74.0), 1.4, 1.15, "ForgedIron", S_METAL, segs=10)
    b.torus((stx, sty, FL_Z + 76.5), 3.6, 0.85, "AntiqueBrass", S_METAL, axis="Y", major_segs=14, minor_segs=6)
    b.torus((stx, sty, FL_Z + 66.0), 8.2, 0.75, "ForgedIron", S_METAL, axis="Z", major_segs=16, minor_segs=6)
    # Hanging Poker & Ash Shovel
    for ang_t, is_shov in ((40.0, False), (160.0, True), (280.0, False)):
        ar = math.radians(ang_t)
        px_t = stx + 6.8 * math.cos(ar)
        py_t = sty + 6.8 * math.sin(ar)
        b.cylinder((px_t, py_t, FL_Z + 12.0), (px_t, py_t, FL_Z + 65.5), 0.72, 0.72, "ForgedIron", S_METAL, segs=8)
        b.cylinder((px_t, py_t, FL_Z + 58.0), (px_t, py_t, FL_Z + 65.0), 1.25, 1.05, "AntiqueBrass", S_METAL, segs=8)
        if is_shov:
            b.block((px_t, py_t, FL_Z + 10.5), (9.5, 1.6, 13.0), "ForgedIron", S_METAL, rot_deg=(0, 0, ang_t), bevel_cm=0.25, segments=1)

    # Exact UE KBoxElem colliders (Table + 2 Stools + Firewood Cradle; Hearth Rug = NoCollision!)
    b.add_collider((tx, ty, FL_Z + 40.0), (tw + 4.0, tl + 4.0, 80.0))
    b.add_collider((-108.0, -168.0, FL_Z + 24.0), (44.0, 44.0, 48.0))
    b.add_collider((-176.0, -264.0, FL_Z + 24.0), (44.0, 44.0, 48.0))
    b.add_collider((hx, hy, FL_Z + 24.0), (48.0, 44.0, 48.0))
    obj = b.finalize_object(ground_mud_cm=FL_Z - 5.0, deck_mud_z_cm=FL_Z, ao_radius_m=0.35)
    return obj, b.colliders


# =============================================================================
# 5. SM_FC_Int_WallCabinetsAndLoft (_Wild) — CAULDRON, MANTEL, SHELVES, LANTERN & LOFT
# =============================================================================

def build_int_wall_cabinets_and_loft(wild: bool = False) -> tuple[bpy.types.Object, list]:
    name = "SM_FC_Int_WallCabinetsAndLoft_Wild" if wild else "SM_FC_Int_WallCabinetsAndLoft"
    clear_scene()
    b = InteriorBuilder(name, seed=202612189 if not wild else 202612190)

    # Part A: Cast-Iron Ribbed Fish-Stew Cauldron/Kettle hooked DIRECTLY to Cabin's Crane Hook (-2.0, -318.0, 132.0)!
    kx, ky = -2.0, -318.0
    if not wild:
        kz = 96.5  # bottom at 96.5 cm -> 6 cm clear above hearth firewood top (~90 cm), rim at 117.5 cm, bail peaks at 132.0 cm!
        b.lathe_profile(
            (kx, ky, kz),
            [(9.2, 0.0), (14.4, 4.5), (15.8, 10.5), (14.2, 16.5), (12.4, 19.2), (14.0, 21.0), (11.8, 21.4)],
            "ForgedIron", S_METAL, segs=22, smooth=True,
        )
        # Domed cast-iron lid + turned antique brass lid finial knob!
        b.lathe_profile((kx, ky, kz + 20.6), [(12.2, 0.0), (11.4, 2.2), (6.5, 4.6), (1.8, 5.4)], "ForgedIron", S_METAL, segs=18, smooth=True)
        b.lathe_profile((kx, ky, kz + 25.4), [(1.2, 0.0), (2.2, 2.4), (1.4, 3.6)], "AntiqueBrass", S_METAL, segs=12)
        # Arched forged-iron bail handle rising to exact crane hook Z = 132.0 cm!
        bail_pts = []
        for k in range(15):
            ang = (k / 14) * math.pi
            bail_pts.append((kx - 14.5 * math.cos(ang), ky, kz + 19.5 + 16.0 * math.sin(ang)))
        b.tube_path(bail_pts, radius_cm=0.95, mat="ForgedIron", set_idx=S_METAL, segs=8)
    else:
        # Wild: kettle unhooked, resting tilted on hearth flagstone slab (Z=57.0 cm)!
        b.lathe_profile(
            (kx + 28.0, ky + 48.0, 66.0),
            [(9.2, 0.0), (14.4, 4.5), (15.8, 10.5), (14.2, 16.5), (12.4, 19.2), (14.0, 21.0), (11.8, 21.4)],
            "RustyIron", S_METAL, segs=18, rot_deg=(48.0, 22.0, 15.0), smooth=True,
        )

    # Part B: Fireplace Mantelpiece Curios (resting dead-flush on Cabin's oak mantel top Z = 246.3 cm, Y = -296 cm!)
    mz, my = 246.3, -294.0
    # Center: Brass Ship's Chronometer / Mantel Barometer on stepped walnut plinth
    b.block((0.0, my, mz + 2.4), (24.0, 12.0, 4.8), "CarvedHeartwoodOak", S_WOOD, bevel_cm=0.55, segments=2)
    b.cylinder((0.0, my - 3.0, mz + 15.0), (0.0, my + 3.2, mz + 15.0), 10.6, 10.2, "AntiqueBrass", S_METAL, segs=22)
    b.cylinder((0.0, my + 2.8, mz + 15.0), (0.0, my + 3.5, mz + 15.0), 8.6, 8.6, "CoastalIvoryLinen", S_TEXTILE, segs=20)
    b.block((0.0, my + 3.9, mz + 17.5), (0.8, 0.5, 6.2), "ForgedIron", S_METAL, rot_deg=(0.0, 26.0, 0.0), bevel_cm=0.05, segments=1)
    # Left of clock: Glazed Stoneware & Coastal-Blue Brine Crocks
    _add_stoneware_crock(b, -68.0, my, mz, r_cm=6.8, h_cm=15.5, mat="GlazedStoneware", corked=True)
    _add_stoneware_crock(b, -44.0, my + 2.0, mz, r_cm=5.4, h_cm=12.5, mat="CoastalBlueCeramic", corked=True)
    # Right of clock: Stacked Leather-Bound Angler's Logbooks (top/bottom leather covers + inset parchment page block -> 0.0 cm2!)
    for bi, (by_bk, bw_bk, br_bk) in enumerate(((0.0, 22.0, 0.0), (4.8, 20.0, 12.0))):
        b.block((56.0, my, mz + 0.6 + by_bk), (bw_bk, 15.0, 0.8), "SaddleLeather", S_TEXTILE, rot_deg=(0, 0, br_bk), bevel_cm=0.15, segments=1)
        b.block((56.0, my, mz + 3.8 + by_bk), (bw_bk, 15.0, 0.8), "SaddleLeather", S_TEXTILE, rot_deg=(0, 0, br_bk), bevel_cm=0.15, segments=1)
        b.block((56.0, my, mz + 2.2 + by_bk), (bw_bk - 1.6, 13.6, 2.4), "LakeChartParchment", S_CERAMIC, rot_deg=(0, 0, br_bk), bevel_cm=0.1, segments=1)
    _add_amber_bottle(b, 86.0, my, mz, scale=0.82)

    # Part C: South-West Wall Pegged Bait & Spice Wall Shelf (X=-122, Y=+346 flush against South interior plaster, clear of South window X in [-56..+56]!)
    sx_w, sy_w, sz_w = -122.0, 346.2, 182.0
    sw_tilt = 7.5 if wild else 0.0
    # Chamfered walnut backplate + 2 deep oak shelves (strictly forward of backplate -> 0.0 cm2 even when tilted!) + carved bracket corbels + 4 iron pot hooks!
    b.block((sx_w, sy_w - 1.4, sz_w + 22.0), (88.0, 2.8, 56.0), "DarkHewnTimber", S_WOOD, rot_deg=(0, sw_tilt, 0), bevel_cm=0.4, segments=1, long_axis=0)
    for sh_dz in (0.0, 32.0):
        b.block((sx_w, sy_w - 14.4, sz_w + sh_dz), (92.0, 22.0, 3.8), "WarmPlanedOak", S_WOOD, rot_deg=(0, sw_tilt, 0), bevel_cm=0.45, segments=2, long_axis=0)
    for cx_cor in (-36.0, 36.0):
        b.block((sx_w + cx_cor, sy_w - 10.5, sz_w - 8.5), (4.6, 14.5, 14.0), "DarkHewnTimber", S_WOOD, rot_deg=(0, sw_tilt, 0), bevel_cm=0.5, segments=1)
        b.block((sx_w + cx_cor, sy_w - 10.5, sz_w + 16.0), (4.2, 15.0, 27.5), "DarkHewnTimber", S_WOOD, rot_deg=(0, sw_tilt, 0), bevel_cm=0.4, segments=1)
    for hx_p in (-30.0, -10.0, 10.0, 30.0):
        b.torus((sx_w + hx_p, sy_w - 8.0, sz_w - 4.5), 2.4, 0.55, "ForgedIron", S_METAL, axis="Y", major_segs=12, minor_segs=6)
    # Stocked jars & canisters resting flush on both shelves (Restored)
    if not wild:
        _add_stoneware_crock(b, sx_w - 26.0, sy_w - 12.0, sz_w + 1.9, r_cm=5.8, h_cm=13.5, mat="GlazedStoneware", corked=True)
        _add_stoneware_crock(b, sx_w - 6.0,  sy_w - 12.0, sz_w + 1.9, r_cm=5.4, h_cm=14.5, mat="CoastalBlueCeramic", corked=True)
        _add_amber_bottle(b,    sx_w + 16.0, sy_w - 12.0, sz_w + 1.9, scale=0.72)
        _add_amber_bottle(b,    sx_w + 30.0, sy_w - 12.0, sz_w + 1.9, scale=0.64)
        # Upper shelf: 2 brass tackle tins + coiled hemp twine ball!
        b.cylinder((sx_w - 22.0, sy_w - 12.0, sz_w + 33.9), (sx_w - 22.0, sy_w - 12.0, sz_w + 46.5), 5.6, 5.6, "AntiqueBrass", S_METAL, segs=16)
        b.cylinder((sx_w + 2.0,  sy_w - 12.0, sz_w + 33.9), (sx_w + 2.0,  sy_w - 12.0, sz_w + 44.5), 5.0, 5.0, "PatinatedCopper", S_METAL, segs=16)
        b.torus((sx_w + 24.0, sy_w - 12.0, sz_w + 36.2), 6.2, 2.2, "BraidedHempRope", S_TEXTILE, axis="Z", major_segs=16, minor_segs=8)

    # Part D: South-East Wall Marine Peg Rail + Hanging Leather Satchel & Coiled Rope (X=+122, Y=+346, Z=192 cm!)
    px_w, py_w, pz_w = 122.0, 346.2, 196.0
    b.block((px_w, py_w - 1.8, pz_w), (84.0, 3.6, 15.0), "DarkHewnTimber", S_WOOD, bevel_cm=0.5, segments=2, long_axis=0)
    for peg_x in (-32.0, -16.0, 0.0, 16.0, 32.0):
        b.cylinder((px_w + peg_x, py_w - 3.2, pz_w), (px_w + peg_x, py_w - 11.5, pz_w + 2.0), 1.45, 1.15, "CarvedHeartwoodOak", S_WOOD, segs=10)
    # Hanging Saddle-Leather Angler's Satchel with brass buckles on left peg (-32)!
    b.torus((px_w - 32.0, py_w - 8.0, pz_w - 9.0), 9.5, 0.85, "SaddleLeather", S_TEXTILE, axis="Y", major_segs=16, minor_segs=6)
    b.block((px_w - 32.0, py_w - 7.5, pz_w - 28.0), (26.0, 9.5, 22.0), "SaddleLeather", S_TEXTILE, bevel_cm=1.4, segments=2)
    for bx_s in (-7.0, 7.0):
        b.block((px_w - 32.0 + bx_s, py_w - 12.5, pz_w - 28.0), (2.2, 1.0, 16.0), "SaddleLeather", S_TEXTILE, bevel_cm=0.15, segments=1)
        b.block((px_w - 32.0 + bx_s, py_w - 13.0, pz_w - 31.0), (3.0, 1.0, 3.0), "AntiqueBrass", S_METAL, bevel_cm=0.15, segments=1)
    # Hanging Coiled Braided Mooring Rope on right peg (+24)!
    for r_i in range(3):
        b.torus((px_w + 24.0, py_w - 7.5 - r_i * 2.2, pz_w - 18.0), 14.5, 1.85, "BraidedHempRope", S_TEXTILE, axis="Y", major_segs=20, minor_segs=8)

    # Part E: Central Overhead Forged-Iron Fisherman's Wheel-Lantern (hung from central tie beam (0, 0, 287.8) down to Z=246 cm -> 196 cm headroom!)
    cx_l, cy_l, cz_l = 0.0, 0.0, 248.0
    # 4 vertical suspension chains rising from wheel hoop up to tie-beam ceiling ring (Z=287.8)!
    b.torus((cx_l, cy_l, 285.5), 3.6, 0.9, "ForgedIron", S_METAL, axis="Y", major_segs=14, minor_segs=6)
    b.torus((cx_l, cy_l, cz_l), 36.0, 2.2, "ForgedIron", S_METAL, axis="Z", major_segs=28, minor_segs=8)
    for ai in range(4):
        ang = math.radians(ai * 90.0 + 45.0)
        ex, ey = 36.0 * math.cos(ang), 36.0 * math.sin(ang)
        b.beam((0.0, 0.0, 284.0), (ex, ey, cz_l + 1.5), 1.6, 1.6, "ForgedIron", S_METAL)
        b.beam((0.0, 0.0, cz_l), (ex, ey, cz_l), 2.2, 1.6, "ForgedIron", S_METAL)
        # Brass oil-cup sconce + glowing candle/flame!
        b.lathe_profile((ex, ey, cz_l + 1.5), [(4.4, 0.0), (5.0, 1.6), (3.2, 4.2), (3.6, 6.0)], "AntiqueBrass", S_METAL, segs=14)
        b.cylinder((ex, ey, cz_l + 6.5), (ex, ey, cz_l + 13.5), 2.0, 1.85, "CoastalIvoryLinen", S_TEXTILE, segs=12)
        if not wild:
            b.cylinder((ex, ey, cz_l + 13.5), (ex, ey, cz_l + 17.5), 1.15, 0.4, "LanternGlow", -1, segs=8)

    # Part F: South Tackle Storage Loft Cargo (resting dead-flush on Cabin's loft planks top Z = 296.6 cm, Y in [+226..+330]!)
    lz = 296.6
    # 1. Pair of Full-Length Carved Wooden Spare Oars resting cleanly separated across loft front planks!
    for oi, (oy_o, rot_z_o) in enumerate(((226.0, 2.0), (252.0, -2.5))):
        ox_c = -18.0 + oi * 24.0
        dy_b = 4.0 if oi == 0 else -5.0
        b.cylinder((ox_c - 105.0, oy_o, lz + 2.4), (ox_c + 48.0, oy_o + dy_b, lz + 2.4), 2.3, 2.0, "CarvedHeartwoodOak", S_WOOD, segs=12)
        b.block((ox_c + 78.0, oy_o + dy_b * 1.25, lz + 2.2), (58.0, 13.2, 2.4), "CarvedHeartwoodOak", S_WOOD, rot_deg=(0, 0, rot_z_o), bevel_cm=0.55, segments=2, long_axis=0)
        b.block((ox_c + 106.5, oy_o + dy_b * 1.45, lz + 2.2), (3.8, 14.4, 3.2), "AntiqueBrass", S_METAL, rot_deg=(0, 0, rot_z_o), bevel_cm=0.18, segments=1)

    # 2. Two Slatted & Iron-Cornered Oak Supply Crates (iron strap cleanly +1.4 cm proud of wooden battens -> 0.0 cm2!)
    for ci, (crx, cry, cw, cd, ch, cyaw) in enumerate((
        (-134.0, 294.0, 56.0, 44.0, 42.0, 8.0),
        (126.0, 292.0, 50.0, 42.0, 38.0, -11.0),
    )):
        c_rot = (0, 0, cyaw + (24.0 if (wild and ci == 1) else 0.0))
        b.block((crx, cry, lz + 0.5 * ch), (cw, cd, ch), "WarmPlanedOak", S_WOOD, rot_deg=c_rot, bevel_cm=0.55, segments=2, jitter_uv=True)
        for sz_b in (-0.36 * ch, 0.36 * ch):
            b.block((crx, cry, lz + 0.5 * ch + sz_b), (cw + 2.4, cd + 2.4, 5.2), "DarkHewnTimber", S_WOOD, rot_deg=c_rot, bevel_cm=0.3, segments=1)
        b.block((crx, cry, lz + 0.5 * ch), (cw + 4.0, 4.0, ch + 1.6), "ForgedIron", S_METAL, rot_deg=c_rot, bevel_cm=0.15, segments=1)

    # 3. Rolled Coastal Fishing Net & Cork-Float Bundle centered in South Loft!
    b.cylinder((-52.0, 286.0, lz + 13.0), (46.0, 282.0, lz + 13.0), 13.0, 12.6, "HeavyCoastalCanvas", S_TEXTILE, segs=18, rings=3, organic_wobble_cm=1.2)
    for fi in range(4):
        fx_n = -36.0 + fi * 24.0
        b.torus((fx_n, 284.0, lz + 13.0), 13.4, 1.35, "BraidedHempRope", S_TEXTILE, axis="X", major_segs=16, minor_segs=6)
        b.cylinder((fx_n - 4.0, 270.0, lz + 4.5), (fx_n + 4.0, 270.0, lz + 4.5), 3.2, 3.2, "NaturalCork", S_CERAMIC, segs=10)

    # High wall / loft / firebox-interior props need ZERO floor blockers!
    obj = b.finalize_object(ground_mud_cm=FL_Z - 5.0, deck_mud_z_cm=FL_Z, ao_radius_m=0.35)
    return obj, b.colliders


ALL_INTERIOR_BUILDERS = [
    ("SM_FC_Int_BunkBed",                 lambda: build_int_bunk_bed(wild=False)),
    ("SM_FC_Int_BunkBed_Wild",            lambda: build_int_bunk_bed(wild=True)),
    ("SM_FC_Int_AnglerWorkbench",         lambda: build_int_angler_workbench(wild=False)),
    ("SM_FC_Int_AnglerWorkbench_Wild",    lambda: build_int_angler_workbench(wild=True)),
    ("SM_FC_Int_RodAndGearRack",          lambda: build_int_rod_and_gear_rack(wild=False)),
    ("SM_FC_Int_RodAndGearRack_Wild",     lambda: build_int_rod_and_gear_rack(wild=True)),
    ("SM_FC_Int_HearthTableAndBenches",   lambda: build_int_hearth_table_and_benches(wild=False)),
    ("SM_FC_Int_HearthTableAndBenches_Wild", lambda: build_int_hearth_table_and_benches(wild=True)),
    ("SM_FC_Int_WallCabinetsAndLoft",     lambda: build_int_wall_cabinets_and_loft(wild=False)),
    ("SM_FC_Int_WallCabinetsAndLoft_Wild", lambda: build_int_wall_cabinets_and_loft(wild=True)),
]


def main():
    from bake_audit_render_m1m2_r2_4kpbr import audit_mesh_object

    INT_BLEND_DIR.mkdir(parents=True, exist_ok=True)
    INT_REV_DIR.mkdir(parents=True, exist_ok=True)
    coll_manifest = {}
    audit_all = {"all_pass": True, "meshes": {}}

    for label, fn in ALL_INTERIOR_BUILDERS:
        obj, colls = fn()
        me = obj.data
        bm = bmesh.new()
        bm.from_mesh(me)
        ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
        bm.free()

        res = audit_mesh_object(obj)
        # Check exact interior bounding box & corridor safety (Blender cm!)
        xs = [v.co.x * 100.0 for v in me.vertices]
        ys = [v.co.y * 100.0 for v in me.vertices]
        zs = [v.co.z * 100.0 for v in me.vertices]
        # Corridor check: no non-rug/non-ceiling vertex in Y in [-92..+92] with Z in [53..215]!
        corridor_hits = sum(
            1 for v in me.vertices
            if (-92.0 < v.co.y * 100.0 < 92.0) and (53.0 < v.co.z * 100.0 < 215.0)
        )
        ok = (
            res["open_edges"] == 0
            and res["non_manifold"] == 0
            and ngons == 0
            and res["diff_mat_zfight_cm2"] == 0.0
            and res["same_mat_zfight_cm2"] == 0.0
            and corridor_hits == 0
        )
        if not ok:
            audit_all["all_pass"] = False
        audit_all["meshes"][label] = {
            "pass": ok,
            "ngons": ngons,
            "corridor_hits": corridor_hits,
            "bounds_bl_cm": {
                "min": [round(min(xs), 1), round(min(ys), 1), round(min(zs), 1)],
                "max": [round(max(xs), 1), round(max(ys), 1), round(max(zs), 1)],
            },
            **res,
        }
        coll_manifest[label] = [
            {
                "center": [round(float(c[0]), 2), round(float(-c[1]), 2), round(float(c[2]), 2)],
                "size": [round(float(s[0]), 2), round(float(s[1]), 2), round(float(s[2]), 2)],
            }
            for c, s in colls
        ]
        out_bl = INT_BLEND_DIR / f"{label}_R3_Source.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(out_bl))
        print(
            f"[INT-R3-GEOM] {label:38s} | pass={ok} | tris={res['triangles']:6d} | open={res['open_edges']} "
            f"| ngons={ngons} | diff={res['diff_mat_zfight_cm2']} | same={res['same_mat_zfight_cm2']} "
            f"| corr={corridor_hits} | Z={min(zs):.1f}..{max(zs):.1f} | cols={len(colls)}",
            flush=True,
        )

    (INT_ROOT / "interior_r3_colliders_ue.json").write_text(json.dumps(coll_manifest, indent=2) + "\n", encoding="utf-8")
    (INT_REV_DIR / "forensic_audit_interior_r3.json").write_text(json.dumps(audit_all, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"INTERIOR_R3_SOURCE_BUILD_DONE | all_pass={audit_all['all_pass']}", flush=True)
    if not audit_all["all_pass"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
