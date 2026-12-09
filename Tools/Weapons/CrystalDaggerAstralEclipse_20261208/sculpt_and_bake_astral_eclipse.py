"""Phase 2a (Blender 5.1 Cycles OPTIX): Sculpt & bake 6 Crystal Dagger 'Astral Eclipse / 星蚀·月晶纹' 2K PBR/Normal/Mask maps.

Reuses V4's exact BladeSurfaceField, SculptBuilder, Cycles OPTIX baker, dilation, and tangent-normal clamp,
isolating all output under F:/FPSGAMEData/ArtProduction/CrystalDaggerAstralEclipse_20261208/BakedMaps/.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

V4_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\MeleeUniversalRunesV4_20261208")
if str(V4_DIR) not in sys.path:
    sys.path.insert(0, str(V4_DIR))

from contour_frames_v4 import (  # noqa: E402
    BladeSurfaceField,
    bbox_from_polys,
    poly_sdf_2d,
    polyline_sdf_2d,
    smoothstep,
    union_sdf_2d,
)
import sculpt_and_bake_runes_v4 as v4_bake  # noqa: E402
from sculpt_builders_v4 import SculptBuilder, _dagger_map, _tapered_fissure_glow, bezier_pts  # noqa: E402

AUDIT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\MeleeUniversalRunesV2_20261208\live_audit.json")
OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\CrystalDaggerAstralEclipse_20261208")
BAKE_DIR = OUT_ROOT / "BakedMaps"
BAKE_DIR.mkdir(parents=True, exist_ok=True)
BAKES_AUDIT_PATH = OUT_ROOT / "bakes_audit.json"

RES = 2048

BLADE_TO_STEM = {
    "factory": "T_CD_AstralEclipse_Factory",
    "swift_blade": "T_CD_AstralEclipse_Swift",
    "heavy_back_blade": "T_CD_AstralEclipse_HeavyBack",
    "folded_balanced_blade": "T_CD_AstralEclipse_FoldedBalanced",
    "crescent_recurve_blade": "T_CD_AstralEclipse_CrescentRecurve",
    "crystal_strata_blade": "T_CD_AstralEclipse_CrystalStrata",
}


class AstralSculptBuilder(SculptBuilder):
    """Extends V4 SculptBuilder with Astral Eclipse indigo-obsidian pockets, platinum crescents & 8-star prism."""

    def add_astral_pocket_from_sdf(
        self,
        bbox_xz: tuple[float, float, float, float],
        sdf_fn,
        cell_cm: float = 0.028,
        max_depth_cm: float = -0.155,
        edge_margin_cm: float = 0.060,
        floor_glow_scale: float = 0.22,
    ):
        """45-degree chamfered ivory-quartz recess with deep midnight indigo-obsidian floor and subtle astral vein."""
        x0 = max(self.sf.xz_min[0] - 0.25, bbox_xz[0])
        x1 = min(self.sf.xz_max[0] + 0.25, bbox_xz[1])
        z0 = max(self.sf.xz_min[1] - 0.25, bbox_xz[2])
        z1 = min(self.sf.xz_max[1] + 0.25, bbox_xz[3])
        if x1 <= x0 + 0.1 or z1 <= z0 + 0.1:
            return

        step = max(cell_cm, max((x1 - x0) / 280.0, (z1 - z0) / 420.0))
        nx = max(40, int(round((x1 - x0) / step)) + 1)
        nz = max(40, int(round((z1 - z0) / step)) + 1)
        xs = np.linspace(x0, x1, nx, dtype=np.float32)
        zs = np.linspace(z0, z1, nz, dtype=np.float32)
        gx, gz = np.meshgrid(xs, zs)

        cheek = self.sf.sample_grid(self.sf.cheek_sil, gx, gz)
        d_safe = self.sf.sample_grid(self.sf.d_safe_cm, gx, gz)
        d_hole = self.sf.sample_grid(self.sf.d_hole_cm, gx, gz)
        sdf, glow = sdf_fn(gx, gz, d_safe, d_hole)

        safe_guard = np.maximum(0.0, 0.14 - d_safe) * 4.2
        if len(self.sf.hole_boxes) > 0:
            safe_guard = np.maximum(safe_guard, np.maximum(0.0, 0.13 - d_hole) * 5.2)
        sdf = sdf + safe_guard

        skirt_cm = 0.082
        v_valid = (cheek > 0.30) & (d_safe >= edge_margin_cm) & (sdf <= skirt_cm)
        if not v_valid.any():
            return

        lip_t = smoothstep(0.052, 0.012, sdf)
        wall_t = smoothstep(0.014, -0.046, sdf)
        d_grid = 0.005 * lip_t * (1.0 - wall_t) + max_depth_cm * wall_t

        cov_grid = smoothstep(0.056, 0.016, sdf)
        bevel_w = np.clip(smoothstep(0.058, 0.014, sdf) * (1.0 - smoothstep(-0.044, -0.072, sdf)), 0.0, 1.0)
        lip_mask = smoothstep(0.054, 0.018, sdf) * (1.0 - smoothstep(0.012, -0.018, sdf))
        floor_mask = smoothstep(-0.030, -0.060, sdf)

        # Deep obsidian-indigo cavity floor matching Concept Macro 4x + dielectric finish
        col_lip = (0.76, 0.76, 0.80)
        col_wall = (0.018, 0.020, 0.068)
        col_floor = (0.009, 0.011, 0.046)
        r_lip, r_wall, r_floor = 0.24, 0.30, 0.42
        m_lip, m_wall, m_floor = 0.04, 0.04, 0.05

        w_sum = np.maximum(lip_mask + bevel_w * (1.0 - floor_mask) + floor_mask, 1e-5)
        cr = (col_lip[0] * lip_mask + col_wall[0] * (bevel_w * (1.0 - floor_mask)) + col_floor[0] * floor_mask) / w_sum
        cg = (col_lip[1] * lip_mask + col_wall[1] * (bevel_w * (1.0 - floor_mask)) + col_floor[1] * floor_mask) / w_sum
        cb = (col_lip[2] * lip_mask + col_wall[2] * (bevel_w * (1.0 - floor_mask)) + col_floor[2] * floor_mask) / w_sum
        rgh = (r_lip * lip_mask + r_wall * (bevel_w * (1.0 - floor_mask)) + r_floor * floor_mask) / w_sum
        met = (m_lip * lip_mask + m_wall * (bevel_w * (1.0 - floor_mask)) + m_floor * floor_mask) / w_sum
        ew_grid = np.clip(lip_mask * 0.35, 0.0, 1.0)
        emi = np.zeros_like(gx)

        if glow is not None:
            trench = smoothstep(-0.018, -0.054, sdf)
            gw = np.clip(glow * trench, 0.0, 1.0)
            cr = cr * (1.0 - gw) + (0.28 * (1.0 - gw * 0.5) + 0.52 * (gw * 0.5)) * gw
            cg = cg * (1.0 - gw) + (0.48 * (1.0 - gw * 0.5) + 0.92 * (gw * 0.5)) * gw
            cb = cb * (1.0 - gw) + 0.98 * gw
            rgh = rgh * (1.0 - gw * 0.7) + 0.14 * (gw * 0.7)
            met = met * (1.0 - gw) + 0.06 * gw
            emi = np.clip(gw * floor_glow_scale, 0.0, 1.0)

        verts = [[None] * nx for _ in range(nz)]
        y_unit = Vector((0.0, float(self.side), 0.0))
        for iz in range(nz):
            for ix in range(nx):
                if v_valid[iz, ix]:
                    loc, nrm = self.sf.surface_hit(float(xs[ix]), float(zs[iz]), self.side)
                    nrm_s = (nrm * 0.15 + y_unit * 0.85).normalized()
                    verts[iz][ix] = self.bm.verts.new(loc + nrm_s * float(d_grid[iz, ix]))

        for iz in range(nz - 1):
            for ix in range(nx - 1):
                v00, v10 = verts[iz][ix], verts[iz][ix + 1]
                v11, v01 = verts[iz + 1][ix + 1], verts[iz + 1][ix]
                if not (v00 and v10 and v11 and v01):
                    continue
                vs = [v00, v10, v11, v01] if self.side > 0 else [v00, v01, v11, v10]
                idxs = ((iz, ix), (iz, ix + 1), (iz + 1, ix + 1), (iz + 1, ix)) if self.side > 0 else ((iz, ix), (iz + 1, ix), (iz + 1, ix + 1), (iz, ix + 1))
                f = self._safe_face(vs)
                if not f:
                    continue
                f.smooth = True
                for loop, (jz, jx) in zip(f.loops, idxs):
                    gv = float(gw_val := emi[jz, jx])
                    ew_v = float(ew_grid[jz, jx])
                    rock_w = 1.0 if gv < 0.05 else 0.2
                    loop[self.col_albedo] = (float(cr[jz, jx]), float(cg[jz, jx]), float(cb[jz, jx]), float(cov_grid[jz, jx]))
                    loop[self.col_data] = (self._h_norm(float(d_grid[jz, jx])), float(rgh[jz, jx]), gv, float(met[jz, jx]))
                    loop[self.col_mat] = (rock_w, 0.0, ew_v, float(bevel_w[jz, jx]))

    def add_crescent_arc(
        self,
        cx: float,
        cz: float,
        r_mid: float,
        half_width_cm: float,
        angle_start: float,
        angle_end: float,
        aspect_x: float = 1.0,
        aspect_z: float = 1.0,
        d_offset: float = 0.042,
        crest_height: float = 0.088,
        samples: int = 56,
    ):
        """Bold tapered 3D cold platinum-silver sculpted crescent moon arc tapering cleanly to razor horns."""
        pts = []
        hws = []
        ds = []
        for i in range(samples):
            u = i / float(samples - 1)
            th = angle_start + (angle_end - angle_start) * u
            taper = math.sin(u * math.pi) ** 0.65
            pts.append((cx + math.cos(th) * r_mid * aspect_x, cz + math.sin(th) * r_mid * aspect_z))
            hws.append(max(0.024, half_width_cm * (0.14 + 0.86 * taper)))
            ds.append(d_offset * (0.35 + 0.65 * taper))

        self.add_architectural_strap_v4(
            pts,
            hws,
            ds,
            crest_height_cm=crest_height,
            closed=False,
            albedo_crest=(0.95, 0.97, 1.00),
            albedo_bevel=(0.76, 0.80, 0.88),
            albedo_fuller=(0.66, 0.72, 0.82),
            rough=0.14,
            metal=0.96,
            flat_chased_groove=False,
        )

    def add_astral_star_prism(
        self,
        cx: float,
        cz: float,
        rx: float,
        rz: float,
        angle_rad: float = 0.0,
        points: int = 8,
        d_base_cm: float = -0.080,
        d_peak_cm: float = 0.068,
        emissive: float = 0.98,
    ):
        """3D platinum-silver 8-pointed star bezel + multi-faceted iridescent violet-indigo-cyan prism core."""
        ca, sa = math.cos(angle_rad), math.sin(angle_rad)
        n_ring = points * 2
        bezel_out = []
        bezel_in = []
        gem_mid = []
        for k in range(n_ring):
            th = (k / float(n_ring)) * 2.0 * math.pi + math.pi * 0.5
            if points == 8:
                sr = 1.0 if (k % 2 == 0) else 0.32
                if k % 4 == 2:
                    sr *= 0.80  # 4 primary + 4 secondary rays
            else:
                sr = 1.0 if (k % 2 == 0) else 0.30
            lx = math.cos(th) * rx * sr
            lz = math.sin(th) * rz * sr
            wx0 = cx + lx * ca - lz * sa
            wz0 = cz + lx * sa + lz * ca
            bezel_out.append(self.bm.verts.new(self.sf.project_point(wx0, wz0, self.side, d_base_cm)))

            wx1 = cx + (lx * 0.76) * ca - (lz * 0.76) * sa
            wz1 = cz + (lx * 0.76) * sa + (lz * 0.76) * ca
            bezel_in.append(self.bm.verts.new(self.sf.project_point(wx1, wz1, self.side, d_base_cm * 0.45 + d_peak_cm * 0.35)))

            wx2 = cx + (lx * 0.38) * ca - (lz * 0.38) * sa
            wz2 = cz + (lx * 0.38) * sa + (lz * 0.38) * ca
            gem_mid.append(self.bm.verts.new(self.sf.project_point(wx2, wz2, self.side, d_base_cm * 0.10 + d_peak_cm * 0.78)))

        v_peak = self.bm.verts.new(self.sf.project_point(cx, cz, self.side, d_peak_cm))
        for k in range(n_ring):
            k2 = (k + 1) % n_ring
            # Tier 1: Raised cold platinum-silver star bezel
            vs0 = [bezel_out[k], bezel_out[k2], bezel_in[k2], bezel_in[k]]
            if self.side < 0:
                vs0 = list(reversed(vs0))
            f0 = self._safe_face(vs0)
            if f0:
                self._add_face_attrs(f0, (0.86, 0.90, 0.96), 1.0, (d_base_cm + d_peak_cm) * 0.25, 0.18, 0.0, 0.95, (0.0, 1.0, 0.45, 0.0), smooth=False)

            # Tier 2: Deep astral violet-indigo faceted prism shoulder
            col_rim = (0.20, 0.14, 0.92)
            vs1 = [bezel_in[k], bezel_in[k2], gem_mid[k2], gem_mid[k]]
            if self.side < 0:
                vs1 = list(reversed(vs1))
            f1 = self._safe_face(vs1)
            if f1:
                self._add_face_attrs(f1, col_rim, 1.0, d_peak_cm * 0.55, 0.10, emissive * 0.58, 0.04, (0.0, 0.0, 0.0, 0.0), smooth=False)

            # Tier 3: Radiant starlight cyan-blue faceted crown
            col_core = (0.40, 0.92 + 0.05 * math.cos(k), 1.00)
            vs2 = [gem_mid[k], gem_mid[k2], v_peak]
            if self.side < 0:
                vs2 = list(reversed(vs2))
            f2 = self._safe_face(vs2)
            if f2:
                self._add_face_attrs(f2, col_core, 1.0, d_peak_cm, 0.06, emissive, 0.04, (0.0, 0.0, 0.0, 0.0), smooth=False)


def build_astral_eclipse_for_side(sf: BladeSurfaceField, side: int, collection) -> bpy.types.Object:
    sb = AstralSculptBuilder(sf, side)
    map_fn = _dagger_map(sf)
    variant = sf.variant
    is_swift = variant == "swift_blade"
    is_strata = variant == "crystal_strata_blade"
    is_recurve = variant == "crescent_recurve_blade"
    t_c = -0.14 if is_recurve else 0.0

    PLAT_CREST = (0.95, 0.97, 1.00)
    PLAT_BEVEL = (0.76, 0.80, 0.88)
    PLAT_FULLER = (0.66, 0.72, 0.82)
    TITAN_DARK = (0.44, 0.50, 0.66)

    if is_swift:
        # 3 diamond cutouts at z~12.93, 17.12, 20.69 -> solid white crystal bridges at z=9.85, 15.18, 19.14, 23.10
        bridges = [
            (0.0, 9.85, 0.44, 8),
            (-0.02, 15.18, 0.33, 8),
            (0.00, 19.14, 0.30, 8),
            (0.04, 23.10, 0.32, 4),
        ]
        # Smooth continuous side crescent rails curving gracefully around the 3 cutouts (zero jagged steps)
        zs_l = np.linspace(8.2, 24.4, 72)
        rail_l, rail_r = [], []
        for zv in zs_l:
            zf = float(zv)
            s_approx = float(np.clip((zf - 7.3) / 21.0, 0.02, 0.96))
            cm, _tx, _nx = sf.centerline_frame(s_approx)
            hw = float(sf.sample_grid(sf.half_w_cm, cm.x, zf))
            # Smooth Gaussian bulges centered on the 3 holes + pinch at bridges
            bulge = 0.0
            for h in sf.hole_boxes:
                hz = 0.5 * (float(h[2]) + float(h[3]))
                half_hz = 0.5 * (float(h[3]) - float(h[2]))
                hole_hx = max(abs(float(h[0])), abs(float(h[1])))
                bulge = max(bulge, (hole_hx + 0.28) * math.exp(-((zf - hz) / (half_hz * 0.88)) ** 2))
            base_w = min(hw * 0.54, 0.82 - 0.22 * (zf - 8.2) / 16.2)
            diff = bulge - base_w
            off = 0.5 * (base_w + bulge + math.sqrt(diff * diff + 0.14 * 0.14))
            rail_l.append((cm.x - off, zf))
            rail_r.append((cm.x + off, zf))

        bridge_arcs = [(bx, bz, rad * 0.98) for bx, bz, rad, _pt in bridges]

        def eval_swift(gx, gz, _ds, _dh):
            sd = [polyline_sdf_2d(gx, gz, rail_l, 0.075), polyline_sdf_2d(gx, gz, rail_r, 0.075)]
            glow = np.zeros_like(gx)
            for bx, bz, r in bridge_arcs:
                d_circ = np.hypot(gx - bx, gz - bz) - (r + 0.06)
                sd.append(d_circ)
                glow = np.maximum(glow, smoothstep(r * 0.65, 0.0, np.hypot(gx - bx, gz - bz)))
            return union_sdf_2d(sd), glow

        bbox = bbox_from_polys([rail_l, rail_r], pad_cm=0.45)
        sb.add_astral_pocket_from_sdf(bbox, eval_swift, cell_cm=0.028, max_depth_cm=-0.115, floor_glow_scale=0.30)

        sb.add_architectural_strap_v4(rail_l, 0.074, [0.028] * len(rail_l), crest_height_cm=0.064, albedo_crest=PLAT_CREST, albedo_bevel=PLAT_BEVEL, albedo_fuller=PLAT_FULLER, rough=0.16, flat_chased_groove=False)
        sb.add_architectural_strap_v4(rail_r, 0.074, [0.028] * len(rail_r), crest_height_cm=0.064, albedo_crest=PLAT_CREST, albedo_bevel=PLAT_BEVEL, albedo_fuller=PLAT_FULLER, rough=0.16, flat_chased_groove=False)

        for bx, bz, rad, pts in bridges:
            sb.add_crescent_arc(bx, bz, rad * 0.98, 0.088, math.radians(172), math.radians(368), d_offset=0.036, crest_height=0.078, samples=36)
            sb.add_crescent_arc(bx, bz, rad * 0.84, 0.056, math.radians(22), math.radians(158), d_offset=0.028, crest_height=0.062, samples=28)
            sb.add_astral_star_prism(bx, bz, rad * 0.66, rad * 0.66, points=pts, d_base_cm=-0.065, d_peak_cm=0.058, emissive=0.98)

    elif is_strata:
        # Matches Concept Bottom-Middle CrystalStrata: 4 crisp stacked obsidian-indigo V-strata + platinum bevels + tip spear
        v_specs = [
            (0.10, 0.23, 0.50),
            (0.27, 0.40, 0.54),
            (0.45, 0.58, 0.48),
            (0.62, 0.74, 0.38),
        ]
        polys = []
        veins = []
        bevel_frames = []
        for s0, s1, w_sh in v_specs:
            pl = [
                map_fn(s0, t_c - w_sh),
                map_fn(s0 + 0.065, t_c),
                map_fn(s0, t_c + w_sh),
                map_fn(s1, t_c + w_sh * 0.72),
                map_fn(s1 + 0.060, t_c),
                map_fn(s1, t_c - w_sh * 0.72),
            ]
            polys.append(pl)
            veins.append(([map_fn(s0 + 0.02, t_c - w_sh * 0.58), map_fn(s0 + 0.075, t_c), map_fn(s0 + 0.02, t_c + w_sh * 0.58)], 0.052, 0.78, False))
            bevel_frames.append([map_fn(s0, t_c - w_sh), map_fn(s0 + 0.065, t_c), map_fn(s0, t_c + w_sh)])
            bevel_frames.append([map_fn(s1, t_c - w_sh * 0.72), map_fn(s1 + 0.060, t_c), map_fn(s1, t_c + w_sh * 0.72)])

        pl_tip = [map_fn(0.77, t_c - 0.28), map_fn(0.89, t_c), map_fn(0.77, t_c + 0.28), map_fn(0.81, t_c)]
        polys.append(pl_tip)
        veins.append(([map_fn(0.78, t_c), map_fn(0.88, t_c)], 0.042, 0.86, True))

        bbox = bbox_from_polys(polys, pad_cm=0.30)

        def eval_strata(gx, gz, _ds, _dh):
            sd = union_sdf_2d([poly_sdf_2d(gx, gz, p) for p in polys])
            g = _tapered_fissure_glow(gx, gz, veins)
            return sd, g

        sb.add_astral_pocket_from_sdf(bbox, eval_strata, cell_cm=0.028, max_depth_cm=-0.145, floor_glow_scale=0.68)
        for bf in bevel_frames:
            sb.add_architectural_strap_v4(bf, 0.048, [0.018] * len(bf), crest_height_cm=0.052, albedo_crest=PLAT_CREST, albedo_bevel=PLAT_BEVEL, albedo_fuller=PLAT_FULLER, rough=0.18, flat_chased_groove=False)
        # Crown star-prism nestled into the central hero chevron (s ~ 0.36)
        cm_mid = map_fn(0.355, t_c)
        sb.add_astral_star_prism(cm_mid[0], cm_mid[1], 0.36, 0.40, points=8, d_base_cm=-0.09, d_peak_cm=0.055, emissive=0.98)

    else:
        # Solid broad / recurve blades: Hero Concept Left & Top-Right 1:1 Sculpt!
        # Double-lancet recessed dark-indigo bed with central circular astrolabe bulge at s = 0.365
        s_star = 0.365
        cm_star, tx_star, nx_star = sf.centerline_frame(s_star)
        star_pt = map_fn(s_star, t_c)
        hw_star = float(sf.sample_grid(sf.half_w_cm, cm_star.x, cm_star.z))
        r_med = min(0.95 if not is_recurve else 0.76, hw_star * 0.66)
        angle_star = math.atan2(tx_star.z, tx_star.x) - math.pi * 0.5

        def med_ring_pt(phi_deg: float, scale: float = 1.08) -> tuple[float, float]:
            ph = math.radians(phi_deg)
            rr = r_med * scale
            vx = math.cos(ph) * tx_star.x + math.sin(ph) * nx_star.x
            vz = math.cos(ph) * tx_star.z + math.sin(ph) * nx_star.z
            return (star_pt[0] + vx * rr, star_pt[1] + vz * rr)

        left_pts, right_pts = [], []
        for s in np.linspace(0.080, 0.880, 52):
            sf_val = float(s)
            u_norm = (sf_val - 0.080) / (0.880 - 0.080)
            base_w = 0.54 * (math.sin(u_norm * math.pi) ** 0.42)
            bulge = 0.26 * math.exp(-((sf_val - s_star) / 0.082) ** 2)
            pinch = -0.05 * math.exp(-((sf_val - 0.51) / 0.058) ** 2)
            hw_t = max(0.05, min(0.76, base_w + bulge + pinch))
            left_pts.append(map_fn(sf_val, t_c - hw_t))
            right_pts.append(map_fn(sf_val, t_c + hw_t))

        lancet_poly = left_pts + list(reversed(right_pts))
        med_collar = [med_ring_pt(k * (360.0 / 48.0), 1.08) for k in range(48)]

        # Concentric Gothic pointed ogee/lance Bezier arches anchored seamlessly to medallion collar ring
        upper_arch_out_l = bezier_pts(med_ring_pt(-38.0), map_fn(0.62, t_c - 0.36), map_fn(0.860, t_c), 24)
        upper_arch_out_r = bezier_pts(med_ring_pt(+38.0), map_fn(0.62, t_c + 0.36), map_fn(0.860, t_c), 24)
        upper_arch_in_l = bezier_pts(med_ring_pt(-22.0), map_fn(0.58, t_c - 0.22), map_fn(0.730, t_c), 20)
        upper_arch_in_r = bezier_pts(med_ring_pt(+22.0), map_fn(0.58, t_c + 0.22), map_fn(0.730, t_c), 20)

        lower_arch_out_l = bezier_pts(med_ring_pt(-142.0), map_fn(0.20, t_c - 0.34), map_fn(0.095, t_c), 22)
        lower_arch_out_r = bezier_pts(med_ring_pt(+142.0), map_fn(0.20, t_c + 0.34), map_fn(0.095, t_c), 22)
        lower_arch_in_l = bezier_pts(med_ring_pt(-158.0), map_fn(0.23, t_c - 0.20), map_fn(0.205, t_c), 18)
        lower_arch_in_r = bezier_pts(med_ring_pt(+158.0), map_fn(0.23, t_c + 0.20), map_fn(0.205, t_c), 18)

        cusp_upper_l = bezier_pts(med_ring_pt(-54.0), map_fn(s_star + 0.080, t_c - 0.50), map_fn(0.495, t_c - 0.56), 14)
        cusp_upper_r = bezier_pts(med_ring_pt(+54.0), map_fn(s_star + 0.080, t_c + 0.50), map_fn(0.495, t_c + 0.56), 14)
        upper_spear = [map_fn(0.56, t_c), map_fn(0.84, t_c)]

        veins = [
            (upper_spear, 0.036, 0.58, True),
            ([map_fn(0.11, t_c), map_fn(0.24, t_c)], 0.032, 0.48, False),
        ]

        bbox = bbox_from_polys([lancet_poly, med_collar], pad_cm=0.35)

        def eval_solid(gx, gz, _ds, _dh):
            d_poly = poly_sdf_2d(gx, gz, lancet_poly) - 0.03
            d_med = np.hypot(gx - star_pt[0], gz - star_pt[1]) - (r_med + 0.16)
            sd = np.minimum(d_poly, d_med)
            g_veins = _tapered_fissure_glow(gx, gz, veins)
            return sd, g_veins

        sb.add_astral_pocket_from_sdf(bbox, eval_solid, cell_cm=0.025, max_depth_cm=-0.115, floor_glow_scale=0.30)

        # Bold cold platinum-silver outer lancet frame & medallion collar ring
        sb.add_architectural_strap_v4(
            lancet_poly,
            0.098,
            [0.026] * len(lancet_poly),
            crest_height_cm=0.078,
            closed=True,
            albedo_crest=PLAT_CREST,
            albedo_bevel=PLAT_BEVEL,
            albedo_fuller=PLAT_FULLER,
            rough=0.14,
            flat_chased_groove=False,
        )
        sb.add_architectural_strap_v4(
            med_collar,
            0.062,
            [0.024] * len(med_collar),
            crest_height_cm=0.066,
            closed=True,
            albedo_crest=PLAT_CREST,
            albedo_bevel=PLAT_BEVEL,
            albedo_fuller=PLAT_FULLER,
            rough=0.14,
            flat_chased_groove=False,
        )

        # Nested Gothic pointed arches, trefoil shoulder cusps, and axial spear
        arch_specs = (
            (upper_arch_out_l, 0.082, 0.070),
            (upper_arch_out_r, 0.082, 0.070),
            (upper_arch_in_l, 0.062, 0.056),
            (upper_arch_in_r, 0.062, 0.056),
            (lower_arch_out_l, 0.080, 0.068),
            (lower_arch_out_r, 0.080, 0.068),
            (lower_arch_in_l, 0.060, 0.054),
            (lower_arch_in_r, 0.060, 0.054),
            (cusp_upper_l, 0.056, 0.050),
            (cusp_upper_r, 0.056, 0.050),
        )
        for path, hw_s, ch in arch_specs:
            sb.add_architectural_strap_v4(
                path,
                hw_s,
                [0.018] * len(path),
                crest_height_cm=ch,
                closed=False,
                albedo_crest=PLAT_CREST,
                albedo_bevel=PLAT_BEVEL,
                albedo_fuller=PLAT_FULLER,
                rough=0.14,
                flat_chased_groove=False,
            )

        sb.add_architectural_strap_v4(
            upper_spear,
            0.044,
            [0.012] * len(upper_spear),
            crest_height_cm=0.050,
            closed=False,
            albedo_crest=PLAT_CREST,
            albedo_bevel=PLAT_BEVEL,
            albedo_fuller=PLAT_FULLER,
            rough=0.14,
            flat_chased_groove=False,
        )

        # Hero Center: Bold interlocking double platinum-silver Lunar Eclipse crescents
        sb.add_crescent_arc(
            star_pt[0],
            star_pt[1],
            r_med * 0.96,
            0.128,
            angle_star + math.radians(102),
            angle_star + math.radians(264),
            d_offset=0.042,
            crest_height=0.088,
            samples=56,
        )
        sb.add_crescent_arc(
            star_pt[0],
            star_pt[1],
            r_med * 0.78,
            0.098,
            angle_star + math.radians(-82),
            angle_star + math.radians(78),
            d_offset=0.036,
            crest_height=0.078,
            samples=48,
        )

        # Hero Centerpiece: Raised 8-pointed platinum star bezel + iridescent violet-cyan prism gem!
        sb.add_astral_star_prism(
            star_pt[0],
            star_pt[1],
            r_med * 0.66,
            r_med * 0.66,
            angle_rad=angle_star,
            points=8,
            d_base_cm=-0.068,
            d_peak_cm=0.076,
            emissive=1.0,
        )

    side_tag = "PosY" if side > 0 else "NegY"
    return sb.finalize_object(f"HP_cd_{variant}_astral_eclipse_{side_tag}", collection)


def bake_crystal_dagger_variant(variant: str, bdata: dict, mask_stem: str) -> dict:
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    v4_bake.setup_cycles_optix()
    sc = bpy.context.scene

    fbx_path = Path(bdata["fbx"])
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    lp_obj = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.polygons))
    target_slot = int(bdata.get("target_slot_index") or 0)
    sf = BladeSurfaceField("crystal_dagger", variant, lp_obj, target_slot)

    orig_mats = [m for m in lp_obj.data.materials]
    n_polys = len(lp_obj.data.polygons)
    poly_normals_y = np.array([p.normal.y for p in lp_obj.data.polygons], dtype=np.float32)
    poly_slots = np.array([p.material_index for p in lp_obj.data.polygons], dtype=np.int32)
    slot_ok = np.ones(n_polys, dtype=bool) if len(orig_mats) <= 1 else (poly_slots == target_slot)

    m_bake = bpy.data.materials.new("LP_BakeTarget")
    nt_b = m_bake.node_tree
    nt_b.nodes.clear()
    tex_b = nt_b.nodes.new("ShaderNodeTexImage")
    nt_b.nodes.active = tex_b

    m_white = bpy.data.materials.new("LP_WhiteIsland")
    nt_w = m_white.node_tree
    nt_w.nodes.clear()
    em_w = nt_w.nodes.new("ShaderNodeEmission")
    em_w.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    out_w = nt_w.nodes.new("ShaderNodeOutputMaterial")
    nt_w.links.new(em_w.outputs["Emission"], out_w.inputs["Surface"])
    tex_w = nt_w.nodes.new("ShaderNodeTexImage")
    nt_w.nodes.active = tex_w

    m_skip = bpy.data.materials.new("LP_Skip")
    hp_mat, hp_links = v4_bake.build_hp_material_v4()

    def set_hp_mode(mode: str):
        nt = hp_links["nt"]
        out = hp_links["out"]
        for lk in list(nt.links):
            if lk.to_node == out:
                nt.links.remove(lk)
        if mode == "NORMAL":
            nt.links.new(hp_links["bsdf"].outputs["BSDF"], out.inputs["Surface"])
        else:
            src = hp_links[mode]
            nt.links.new(src, hp_links["em"].inputs["Color"])
            nt.links.new(hp_links["em"].outputs["Emission"], out.inputs["Surface"])

    comb_norm = np.zeros((RES, RES, 3), dtype=np.float32)
    comb_norm[:, :, 0] = 0.5
    comb_norm[:, :, 1] = 0.5
    comb_norm[:, :, 2] = 1.0
    comb_col = np.zeros((RES, RES, 3), dtype=np.float32)
    comb_cov = np.zeros((RES, RES), dtype=np.float32)
    comb_hre = np.zeros((RES, RES, 3), dtype=np.float32)
    comb_hre[:, :, 0] = 0.5
    comb_hre[:, :, 1] = 0.5
    comb_met = np.zeros((RES, RES), dtype=np.float32)
    island_total = np.zeros((RES, RES), dtype=bool)

    img_norm = v4_bake.make_bake_image("BakeNorm")
    img_cov = v4_bake.make_bake_image("BakeCov")
    img_col = v4_bake.make_bake_image("BakeCol")
    img_hre = v4_bake.make_bake_image("BakeHRE")
    img_met = v4_bake.make_bake_image("BakeMet")
    img_uv = v4_bake.make_bake_image("BakeUV")

    for side in (1, -1):
        hp_obj = build_astral_eclipse_for_side(sf, side, sc.collection)
        hp_obj.data.materials.append(hp_mat)

        lp_obj.data.materials.clear()
        lp_obj.data.materials.append(m_bake)
        lp_obj.data.materials.append(m_skip)
        ny_thresh = 0.14 if variant == "swift_blade" else 0.0
        side_mask = slot_ok & ((poly_normals_y > ny_thresh) if side > 0 else (poly_normals_y < -ny_thresh))
        for pi, p in enumerate(lp_obj.data.polygons):
            p.material_index = 0 if side_mask[pi] else 1

        lp_obj.data.materials[0] = m_white
        tex_w.image = img_uv
        sc.cycles.samples = 1
        sc.render.bake.use_selected_to_active = False
        bpy.ops.object.select_all(action="DESELECT")
        lp_obj.select_set(True)
        bpy.context.view_layer.objects.active = lp_obj
        bpy.ops.object.bake(type="EMIT", save_mode="INTERNAL")
        side_uv = v4_bake.read_pixels(img_uv)[:, :, 3] > 0.5

        lp_obj.data.materials[0] = m_bake
        sc.render.bake.use_selected_to_active = True
        sc.render.bake.cage_extrusion = 0.25
        sc.render.bake.max_ray_distance = 0.60
        bpy.ops.object.select_all(action="DESELECT")
        hp_obj.select_set(True)
        lp_obj.select_set(True)
        bpy.context.view_layer.objects.active = lp_obj

        set_hp_mode("cov")
        tex_b.image = img_cov
        sc.cycles.samples = 8
        bpy.ops.object.bake(type="EMIT", save_mode="INTERNAL")
        cov_raw = v4_bake.read_pixels(img_cov)
        s_cov = cov_raw[:, :, 0] * cov_raw[:, :, 3]

        set_hp_mode("NORMAL")
        tex_b.image = img_norm
        sc.cycles.samples = 12
        bpy.ops.object.bake(type="NORMAL", save_mode="INTERNAL")
        s_norm = v4_bake.read_pixels(img_norm)[:, :, :3]

        set_hp_mode("color_ao")
        tex_b.image = img_col
        sc.cycles.samples = 28
        bpy.ops.object.bake(type="EMIT", save_mode="INTERNAL")
        s_col = v4_bake.read_pixels(img_col)[:, :, :3]

        set_hp_mode("hre")
        tex_b.image = img_hre
        sc.cycles.samples = 4
        bpy.ops.object.bake(type="EMIT", save_mode="INTERNAL")
        s_hre = v4_bake.read_pixels(img_hre)[:, :, :3]

        set_hp_mode("met")
        tex_b.image = img_met
        sc.cycles.samples = 4
        bpy.ops.object.bake(type="EMIT", save_mode="INTERNAL")
        s_met = v4_bake.read_pixels(img_met)[:, :, 0]

        take = side_uv & (s_cov > comb_cov)
        island_total |= side_uv
        if take.any():
            comb_cov[take] = s_cov[take]
            comb_norm[take] = s_norm[take]
            comb_col[take] = s_col[take]
            comb_hre[take] = s_hre[take]
            comb_met[take] = s_met[take]

        bpy.data.objects.remove(hp_obj, do_unlink=True)

    # Bilateral-enclosure hairline seam healer: closes 1-6px UV ridge cracks without expanding outer borders
    ok0 = comb_cov > 0.55
    has_l = np.zeros_like(ok0); has_r = np.zeros_like(ok0)
    has_u = np.zeros_like(ok0); has_d = np.zeros_like(ok0)
    for r in range(1, 7):
        has_l |= np.roll(ok0, r, axis=1)
        has_r |= np.roll(ok0, -r, axis=1)
        has_u |= np.roll(ok0, r, axis=0)
        has_d |= np.roll(ok0, -r, axis=0)
    enclosed = (has_l & has_r) | (has_u & has_d)
    for _pass in range(6):
        nbr_ok = (comb_cov > 0.55).astype(np.int32)
        cnt = np.zeros_like(nbr_ok)
        sum_cov = np.zeros_like(comb_cov)
        sum_col = np.zeros_like(comb_col)
        sum_nrm = np.zeros_like(comb_norm)
        sum_hre = np.zeros_like(comb_hre)
        sum_met = np.zeros_like(comb_met)
        w_sum = np.zeros_like(comb_cov)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy == 0 and dx == 0:
                    continue
                ok_s = np.roll(np.roll(nbr_ok, dy, axis=0), dx, axis=1)
                cnt += ok_s
                wf = ok_s.astype(np.float32)
                w_sum += wf
                sum_cov += np.roll(np.roll(comb_cov, dy, axis=0), dx, axis=1) * wf
                sum_col += np.roll(np.roll(comb_col, dy, axis=0), dx, axis=1) * wf[:, :, None]
                sum_nrm += np.roll(np.roll(comb_norm, dy, axis=0), dx, axis=1) * wf[:, :, None]
                sum_hre += np.roll(np.roll(comb_hre, dy, axis=0), dx, axis=1) * wf[:, :, None]
                sum_met += np.roll(np.roll(comb_met, dy, axis=0), dx, axis=1) * wf
        fill = enclosed & (comb_cov < 0.45) & (cnt >= 2)
        if not fill.any():
            break
        inv = 1.0 / np.maximum(w_sum[fill], 1.0)
        comb_cov[fill] = sum_cov[fill] * inv
        comb_col[fill] = sum_col[fill] * inv[:, None]
        comb_norm[fill] = sum_nrm[fill] * inv[:, None]
        comb_hre[fill] = sum_hre[fill] * inv[:, None]
        comb_met[fill] = sum_met[fill] * inv

    n_blend = np.clip(comb_cov / 0.25, 0.0, 1.0)[:, :, None]
    neutral_n = np.array([[[0.5, 0.5, 1.0]]], dtype=np.float32)
    final_norm_lin = neutral_n * (1.0 - n_blend) + comb_norm * n_blend

    n_vec = final_norm_lin * 2.0 - 1.0
    n_vec[:, :, 2] = np.maximum(n_vec[:, :, 2], 0.35)
    n_len = np.maximum(np.linalg.norm(n_vec, axis=-1, keepdims=True), 1e-6)
    final_norm_lin = np.clip((n_vec / n_len) * 0.5 + 0.5, 0.0, 1.0)

    dead = comb_cov <= 0.005
    final_norm_lin[dead] = [0.5, 0.5, 1.0]
    comb_col[dead] = 0.0
    comb_hre[dead] = [0.5, 0.5, 0.0]
    comb_met[dead] = 0.0

    out_color = np.concatenate([v4_bake.linear_to_srgb(comb_col), comb_cov[:, :, None]], axis=-1)
    out_normal = np.concatenate([final_norm_lin, np.ones((RES, RES, 1), dtype=np.float32)], axis=-1)
    out_mask = np.concatenate([comb_hre, comb_met[:, :, None]], axis=-1)

    out_color = v4_bake.dilate_into_void(out_color, island_total, 8)
    out_normal = v4_bake.dilate_into_void(out_normal, island_total, 8)
    out_mask = v4_bake.dilate_into_void(out_mask, island_total, 8)

    p_col = BAKE_DIR / f"{mask_stem}_Color.png"
    p_nrm = BAKE_DIR / f"{mask_stem}_Normal.png"
    p_msk = BAKE_DIR / f"{mask_stem}.png"
    v4_bake.save_png_exact(out_color, p_col)
    v4_bake.save_png_exact(out_normal, p_nrm)
    v4_bake.save_png_exact(out_mask, p_msk)

    min_nz = float(n_vec[~dead, 2].min()) if (~dead).any() else 1.0
    cov_px = int((comb_cov > 0.2).sum())
    emi_px = int((comb_hre[:, :, 2] > 0.25).sum())
    dt = round(time.time() - t0, 2)
    print(f"ASTRAL_BAKED {variant} -> {mask_stem} cov_px={cov_px} emi_px={emi_px} min_nz={min_nz:.4f} {dt}s")
    return {
        "variant": variant,
        "stem": mask_stem,
        "cov_px": cov_px,
        "emi_px": emi_px,
        "min_nz": round(min_nz, 4),
        "elapsed_s": dt,
        "files": [str(p_col), str(p_nrm), str(p_msk)],
    }


def main():
    audit = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
    cd_blades = audit["weapons"]["crystal_dagger"]["blades"]
    results = []
    errors = []
    t_all = time.time()
    for variant, stem in BLADE_TO_STEM.items():
        try:
            res = bake_crystal_dagger_variant(variant, cd_blades[variant], stem)
            if res["cov_px"] < 15000:
                errors.append(f"{variant}: cov_px too low ({res['cov_px']})")
            if res["emi_px"] < 600:
                errors.append(f"{variant}: emi_px too low ({res['emi_px']})")
            if res["min_nz"] < 0.35:
                errors.append(f"{variant}: min_nz too low ({res['min_nz']})")
            results.append(res)
        except Exception as exc:
            errors.append(f"{variant}: {exc}")
            import traceback
            traceback.print_exc()

    summary = {
        "complete": len(results) == 6 and len(errors) == 0,
        "count": len(results),
        "files": len(results) * 3,
        "elapsed_total_s": round(time.time() - t_all, 2),
        "errors": errors,
        "bakes": results,
    }
    BAKES_AUDIT_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"ASTRAL_BAKE_DONE count={len(results)} files={len(results)*3} errors={len(errors)} elapsed={summary['elapsed_total_s']}s")
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
