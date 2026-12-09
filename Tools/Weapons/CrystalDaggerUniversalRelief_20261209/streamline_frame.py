"""True Blade-Streamline Coordinate Engine & 2D Engineering Blueprint Renderer (V3).

Extracts subpixel-accurate, staircase-free blade silhouettes xL(z), xR(z), C^2 smooth
perpendicular-inset bounds, exact Gothic leaf-diamond hole contours for `swift_blade`,
and renders 2D alignment blueprint overlays via Pillow.

Coordinate convention (matching Blender Hero +Y -> -Y ortho camera):
  +X = screen LEFT  (CrescentRecurve convex spine, HeavyBack curved edge)
  -X = screen RIGHT (CrescentRecurve concave belly, HeavyBack clip-point spine at z=20.55)
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

V2_CACHE = Path(r"F:\FPSGAMEData\ArtProduction\MeleeUniversalRunesV2_20261208\MeshCache")


def _gaussian_smooth_1d(arr: np.ndarray, sigma_samples: float) -> np.ndarray:
    if sigma_samples <= 0.15 or len(arr) < 5:
        return arr.copy()
    rad = max(2, int(math.ceil(3.0 * sigma_samples)))
    xs = np.arange(-rad, rad + 1, dtype=np.float64)
    ker = np.exp(-0.5 * (xs / sigma_samples) ** 2)
    ker /= ker.sum()
    padded = np.pad(arr.astype(np.float64), rad, mode="edge")
    # Subtract linear ramp from pad edges to avoid flat boundary clamping bias
    slope_l = float(arr[1] - arr[0])
    slope_r = float(arr[-1] - arr[-2])
    for k in range(rad):
        padded[rad - 1 - k] = float(arr[0]) - slope_l * (k + 1)
        padded[len(arr) + rad + k] = float(arr[-1]) + slope_r * (k + 1)
    return np.convolve(padded, ker, mode="valid").astype(np.float64)


class BladeStreamlineFrame:
    """Analytical blade-conformal (s, t) streamline frame extracted from real cheek_sil."""

    def __init__(self, variant: str, weapon: str = "crystal_dagger"):
        self.variant = variant
        self.weapon = weapon
        npz_path = V2_CACHE / f"{weapon}__{variant}_contour.npz"
        c = np.load(npz_path)

        self.gx0 = float(c["gx0"])
        self.gx1 = float(c["gx1"])
        self.gz0 = float(c["gz0"])
        self.gz1 = float(c["gz1"])
        self.span = float(c["span"])
        self.cm_per_px = float(c["cm_per_px"])
        self.px_per_cm = 1.0 / self.cm_per_px
        self.cheek_sil = c["cheek_sil"].astype(np.float32)
        self.full_sil = c["full_sil"].astype(np.float32)
        self.holes_mask = c["holes_mask"].astype(np.float32)
        self.d_safe_cm = c["d_safe_cm"].astype(np.float32)
        self.res = int(self.cheek_sil.shape[0])

        # Find highest z where solid cheek exists
        ys_ck, xs_ck = np.where(self.cheek_sil > 0.5)
        z_all = self.gz1 - ys_ck * self.cm_per_px
        self.z_min_sil = max(7.25, float(z_all.min()))
        self.z_tip_sil = float(z_all.max()) - 0.12

        self.n_grid = 420
        self.z_grid = np.linspace(self.z_min_sil, self.z_tip_sil, self.n_grid, dtype=np.float64)
        dz = float(self.z_grid[1] - self.z_grid[0])

        raw_l = np.zeros(self.n_grid, dtype=np.float64)
        raw_r = np.zeros(self.n_grid, dtype=np.float64)
        valid = np.zeros(self.n_grid, dtype=bool)

        for i, zv in enumerate(self.z_grid):
            fy = (self.gz1 - zv) * self.px_per_cm
            iy = int(np.clip(round(fy), 0, self.res - 1))
            row = self.cheek_sil[iy]
            idxs = np.where(row >= 0.5)[0]
            if len(idxs) < 2:
                continue
            i0 = int(idxs[0])
            i1 = int(idxs[-1])
            # Subpixel linear interpolation at boundaries
            if i0 > 0 and row[i0] > row[i0 - 1]:
                frac_l = (0.5 - float(row[i0 - 1])) / max(1e-5, float(row[i0] - row[i0 - 1]))
                px_l = (i0 - 1) + max(0.0, min(1.0, frac_l))
            else:
                px_l = float(i0)
            if i1 < self.res - 1 and row[i1] > row[i1 + 1]:
                frac_r = (float(row[i1]) - 0.5) / max(1e-5, float(row[i1] - row[i1 + 1]))
                px_r = i1 + max(0.0, min(1.0, frac_r))
            else:
                px_r = float(i1)
            raw_l[i] = self.gx0 + px_l * self.cm_per_px
            raw_r[i] = self.gx0 + px_r * self.cm_per_px
            valid[i] = True

        if not np.all(valid):
            v_idx = np.where(valid)[0]
            all_idx = np.arange(self.n_grid)
            raw_l = np.interp(all_idx, v_idx, raw_l[v_idx])
            raw_r = np.interp(all_idx, v_idx, raw_r[v_idx])

        sigma_n = 0.22 / max(1e-5, dz)
        self.xR_smooth = _gaussian_smooth_1d(raw_r, sigma_n)

        if variant == "heavy_back_blade":
            # Preserve the sharp clip-point bend along the dorsal spine (-X) at z = 20.55 cm
            z_clip = 20.55
            m_lo = self.z_grid <= z_clip
            m_hi = self.z_grid >= z_clip
            xl_lo = _gaussian_smooth_1d(raw_l[m_lo], sigma_n * 0.85)
            xl_hi = _gaussian_smooth_1d(raw_l[m_hi], sigma_n * 0.85)
            x_bend = 0.5 * (xl_lo[-1] + xl_hi[0])
            xl_lo[-1] = x_bend
            xl_hi[0] = x_bend
            comb = np.empty_like(raw_l)
            comb[m_lo] = xl_lo
            comb[m_hi] = xl_hi
            # Tight 0.30 cm local smoothing only inside [z_clip-0.30, z_clip+0.30]
            tight = _gaussian_smooth_1d(comb, (0.09 / max(1e-5, dz)))
            blend_w = np.clip(1.0 - np.abs(self.z_grid - z_clip) / 0.35, 0.0, 1.0)
            self.xL_smooth = comb * (1.0 - blend_w) + tight * blend_w
            self.clip_point_z = z_clip
        else:
            self.xL_smooth = _gaussian_smooth_1d(raw_l, sigma_n)
            self.clip_point_z = None

        self.dxL_dz = np.gradient(self.xL_smooth, self.z_grid)
        self.dxR_dz = np.gradient(self.xR_smooth, self.z_grid)
        self._holes_cache = None

    def sample_grid(self, arr: np.ndarray, x: float, z: float) -> float:
        px = max(0.0, min(self.res - 1.001, (x - self.gx0) * self.px_per_cm))
        py = max(0.0, min(self.res - 1.001, (self.gz1 - z) * self.px_per_cm))
        ix = int(px)
        iy = int(py)
        fx = px - ix
        fy = py - iy
        return float(
            arr[iy, ix] * (1.0 - fx) * (1.0 - fy)
            + arr[iy, ix + 1] * fx * (1.0 - fy)
            + arr[iy + 1, ix] * (1.0 - fx) * fy
            + arr[iy + 1, ix + 1] * fx * fy
        )

    def raw_bounds(self, z: float) -> tuple[float, float]:
        xl = float(np.interp(z, self.z_grid, self.xL_smooth))
        xr = float(np.interp(z, self.z_grid, self.xR_smooth))
        return xl, xr

    def centerline(self, z: float) -> float:
        xl, xr = self.raw_bounds(z)
        return 0.5 * (xl + xr)

    def inset_bounds(self, z: float, margin_L: float, margin_R: float) -> tuple[float, float]:
        """Return (xL_in, xR_in) inset perpendicularly by exact edge slope compensation."""
        xl = float(np.interp(z, self.z_grid, self.xL_smooth))
        xr = float(np.interp(z, self.z_grid, self.xR_smooth))
        ml = float(np.interp(z, self.z_grid, self.dxL_dz))
        mr = float(np.interp(z, self.z_grid, self.dxR_dz))
        sec_l = min(1.65, math.sqrt(1.0 + ml * ml))
        sec_r = min(1.65, math.sqrt(1.0 + mr * mr))
        xl_in = xl + margin_L * sec_l
        xr_in = xr - margin_R * sec_r
        if xl_in > xr_in:
            xm = 0.5 * (xl_in + xr_in)
            return xm, xm
        return xl_in, xr_in

    def usable_z_tip(self, margin_L: float, margin_R: float, min_width: float = 0.14) -> float:
        zs = np.linspace(18.0, self.z_tip_sil, 200)
        z_last = 20.0
        for zv in zs:
            xl_in, xr_in = self.inset_bounds(float(zv), margin_L, margin_R)
            if (xr_in - xl_in) >= min_width:
                z_last = float(zv)
        return z_last

    def st_to_xz(
        self,
        s: float,
        t: float,
        z0: float,
        z1: float,
        margin_L: float,
        margin_R: float,
    ) -> tuple[float, float]:
        """Map s in [0, 1], t in [-1, +1] (-1 = xL_in, +1 = xR_in) to blade-local (x, z)."""
        z = float(z0) + float(s) * (float(z1) - float(z0))
        xl_in, xr_in = self.inset_bounds(z, margin_L, margin_R)
        alpha = 0.5 * (float(t) + 1.0)
        x = xl_in + alpha * (xr_in - xl_in)
        return float(x), float(z)

    def extract_swift_holes(self) -> list[dict]:
        """Extract exact smooth closed Gothic-leaf parameters for the 3 swift_blade cutouts."""
        if self._holes_cache is not None:
            return self._holes_cache
        if self.variant != "swift_blade":
            self._holes_cache = []
            return []

        ys, xs = np.where(self.holes_mask > 0.5)
        zs_h = self.gz1 - ys * self.cm_per_px
        xs_h = self.gx0 + xs * self.cm_per_px

        bands = [
            ("Hole3_Bot", 10.8, 14.90),
            ("Hole2_Mid", 15.30, 19.00),
            ("Hole1_Top", 19.30, 22.35),
        ]
        holes = []
        for name, zb, zt in bands:
            mask = (zs_h >= zb) & (zs_h <= zt)
            sub_z = zs_h[mask]
            sub_x = xs_h[mask]
            z0 = float(sub_z.min()) - 0.02
            z1 = float(sub_z.max()) + 0.02
            zc = 0.5 * (z0 + z1)
            rz = 0.5 * (z1 - z0)
            taus, hws, xcs = [], [], []
            iy_min = max(0, int((self.gz1 - z1) * self.px_per_cm))
            iy_max = min(self.res - 1, int((self.gz1 - z0) * self.px_per_cm))
            for iy in range(iy_min, iy_max + 1):
                ixs = np.where(self.holes_mask[iy] > 0.5)[0]
                if len(ixs) >= 2:
                    zv = self.gz1 - iy * self.cm_per_px
                    xl_h = self.gx0 + (ixs[0] - 0.5) * self.cm_per_px
                    xr_h = self.gx0 + (ixs[-1] + 0.5) * self.cm_per_px
                    taus.append(min(0.99, abs(zv - zc) / max(1e-4, rz)))
                    hws.append(0.5 * (xr_h - xl_h))
                    xcs.append(0.5 * (xl_h + xr_h))
            taus_a = np.asarray(taus, dtype=np.float64)
            hws_a = np.asarray(hws, dtype=np.float64)
            xc = float(np.median(xcs)) if xcs else float(sub_x.mean())
            rx = float(hws_a.max()) + 0.015
            best_p, best_mae = 1.85, 999.0
            for p_try in np.linspace(1.30, 2.60, 27):
                pred = rx * np.maximum(0.0, 1.0 - (taus_a ** float(p_try)))
                mae = float(np.mean(np.abs(hws_a - pred)))
                if mae < best_mae:
                    best_mae = mae
                    best_p = float(p_try)
            holes.append({
                "name": name,
                "xc": xc,
                "zc": zc,
                "z0": z0,
                "z1": z1,
                "rx": rx,
                "rz": rz,
                "power": best_p,
            })

        self._holes_cache = holes
        return holes

    def hole_bezel_loop(self, hole_idx: int, offset_cm: float, n_half: int = 28) -> list[tuple[float, float]]:
        """Closed CCW Gothic-leaf bezel curve around hole `hole_idx` offset cleanly outward by `offset_cm`."""
        holes = self.extract_swift_holes()
        h = holes[hole_idx]
        xc, zc, rx, rz, pwr = h["xc"], h["zc"], h["rx"], h["rz"], h["power"]

        # Dense analytical curve along right and left sides, offset strictly by outer normal
        taus = np.linspace(-0.995, 0.995, n_half)
        pts_right = []
        pts_left = []
        for tau in taus:
            tf = float(tau)
            w = rx * max(0.0, 1.0 - abs(tf) ** pwr)
            x_r = xc + w
            x_l = xc - w
            z = zc + rz * tf
            # Analytic tangent dw/dz
            dw_dtau = -rx * pwr * (abs(tf) ** max(0.05, pwr - 1.0)) * (1.0 if tf >= 0 else -1.0)
            dz_dtau = rz
            tx_r, tz_r = dw_dtau, dz_dtau
            tl_r = math.hypot(tx_r, tz_r) + 1e-8
            # Outward normal on right edge (+X) is (+tz, -tx)
            nx_r, nz_r = tz_r / tl_r, -tx_r / tl_r
            pts_right.append((x_r + nx_r * offset_cm, z + nz_r * offset_cm))
            # Left side mirror
            pts_left.append((x_l - nx_r * offset_cm, z + nz_r * offset_cm))

        # Top tip and bottom tip slightly extended to preserve pointed Gothic clasp silhouette
        tip_ext = offset_cm * 1.18
        p_bot = (xc, zc - rz - tip_ext)
        p_top = (xc, zc + rz + tip_ext)

        # CCW loop: bottom -> right ascending -> top -> left descending
        loop = [p_bot] + pts_right + [p_top] + list(reversed(pts_left))

        # Safety verify against d_safe_cm so loop never falls inside hole_margin
        safe_loop = []
        for x_p, z_p in loop:
            ds = self.sample_grid(self.d_safe_cm, x_p, z_p)
            if ds < 0.08:
                dx = x_p - xc
                dz = z_p - zc
                dl = math.hypot(dx, dz) + 1e-8
                push = 0.085 - ds
                x_p += (dx / dl) * push
                z_p += (dz / dl) * push
            safe_loop.append((x_p, z_p))
        return safe_loop


def render_streamline_blueprints(plan_curves_by_key: dict, out_path: Path):
    """Render 2x2 high-precision 2D Streamline & Planned Rune Overlay Blueprints via Pillow."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        print("[streamline_frame] PIL unavailable; skip blueprint compose.")
        return

    font = ImageFont.load_default()
    pw, ph = 640, 820
    canvas = Image.new("RGB", (pw * 2, ph * 2 + 56), (16, 19, 24))
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (20, 16),
        "V3 BLADE-STREAMLINE MATCHING BLUEPRINTS — SILHOUETTE (CYAN) / INSET MARGIN (GREEN) / CAD PATHS (GOLD/SILVER/ORANGE)",
        fill=(235, 228, 210),
        font=font,
    )

    panels = [
        ("Wing | Swift (3-Hole Gothic Bezel + Guard Wing)", ("knife_mark_wing", "swift_blade"), (235, 190, 80)),
        ("Wing | CrescentRecurve (S-Curve Parallel Plumes)", ("knife_mark_wing", "crescent_recurve_blade"), (235, 190, 80)),
        ("Knot | FoldedBalanced (Waisted Leaf Frame + Twin Helix)", ("knife_mark_knot", "folded_balanced_blade"), (150, 215, 255)),
        ("Peaks | HeavyBack (Clip-Point V-Channel Armor)", ("knife_mark_peaks", "heavy_back_blade"), (255, 140, 60)),
    ]

    z_vis_min, z_vis_max = 7.0, 29.2
    scale = (ph - 90) / (z_vis_max - z_vis_min)

    for idx, (title, key, accent) in enumerate(panels):
        col, row = idx % 2, idx // 2
        x0, y0 = col * pw, 56 + row * ph
        draw.rectangle([x0 + 8, y0 + 8, x0 + pw - 8, y0 + ph - 8], outline=(42, 48, 58), fill=(21, 24, 30))

        variant = key[1]
        sf = BladeStreamlineFrame(variant)
        cx_px = x0 + pw * 0.5
        yb_px = y0 + ph - 46

        def to_px(x_cm: float, z_cm: float) -> tuple[float, float]:
            # Screen X mirrors world +X -> left, -X -> right
            return (cx_px - x_cm * scale, yb_px - (z_cm - z_vis_min) * scale)

        # Fill real blade cheek polygon
        zs = sf.z_grid[::2]
        poly_l = [to_px(float(sf.xL_smooth[i]), float(sf.z_grid[i])) for i in range(0, len(sf.z_grid), 2)]
        poly_r = [to_px(float(sf.xR_smooth[i]), float(sf.z_grid[i])) for i in range(len(sf.z_grid) - 1, -1, -2)]
        draw.polygon(poly_l + poly_r, fill=(48, 50, 56), outline=(70, 210, 235))

        # Draw Swift holes
        if variant == "swift_blade":
            for h in sf.extract_swift_holes():
                h_pts = []
                taus = np.linspace(-1.0, 1.0, 24)
                for tau in taus:
                    w = h["rx"] * max(0.0, 1.0 - abs(float(tau)) ** h["power"])
                    h_pts.append(to_px(h["xc"] + w, h["zc"] + h["rz"] * float(tau)))
                for tau in reversed(taus):
                    w = h["rx"] * max(0.0, 1.0 - abs(float(tau)) ** h["power"])
                    h_pts.append(to_px(h["xc"] - w, h["zc"] + h["rz"] * float(tau)))
                draw.polygon(h_pts, fill=(16, 19, 24), outline=(255, 95, 110))

        # Centerline dashed look
        c_pts = [to_px(sf.centerline(float(zv)), float(zv)) for zv in zs]
        draw.line(c_pts, fill=(95, 105, 120), width=1)

        # Inset margin lines & planned CAD curves from generator
        rec = plan_curves_by_key.get(key) or plan_curves_by_key.get(f"{key[0]}|{key[1]}")
        if rec:
            for c_pts_xz in rec.get("inset_bounds", []):
                pts = [to_px(px, pz) for px, pz in c_pts_xz]
                if len(pts) >= 2:
                    draw.line(pts, fill=(80, 220, 120), width=2)
            for poly_xz in rec.get("polys", []):
                pts = [to_px(px, pz) for px, pz in poly_xz]
                if len(pts) >= 3:
                    draw.polygon(pts, outline=accent)
            for rail_xz in rec.get("rails", []):
                pts = [to_px(px, pz) for px, pz in rail_xz]
                if len(pts) >= 2:
                    draw.line(pts, fill=accent, width=2)
            for sec_xz in rec.get("secondary", []):
                pts = [to_px(px, pz) for px, pz in sec_xz]
                if len(pts) >= 2:
                    draw.line(pts, fill=(255, 240, 210), width=1)

        draw.text((x0 + 20, y0 + 18), title, fill=(235, 228, 210), font=font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    print(f"[streamline_frame] Saved blueprint: {out_path}")
