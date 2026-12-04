"""Author Hero 1P/3P Sovereign Arcane-Templar Armored Arms (24 weapon-bound 1P sleeve rigs + shared 3P builder)
and Hero 1P/3P Vertical-Fluted Platinum-Silver & Ebony Leather Gauntlets (24 1P + Jason + Kaitlin = 26 rigs).

Matched 1:1 to approved V3 concept art (arcane-templar-v3-details-1p.jpg Bottom-Right & v3-female-parts.jpg):
  Arms:
    - Charcoal-ebony diamond-quilted padded arcane sleeve with crisp antique-gold double-stitching (AT_QuiltedSleeve)
    - Dark riveted 4-in-1 chainmail inner-elbow voiders (AT_DarkMaille)
    - 3-lame laminated fluted platinum-silver Rerebrace with antique-gold edge trim
    - Sculpted Gothic Elbow Couter (domed fluted cop + angular pointed outer fan-wing + ebony leather strap)
    - Hero 1P Vertical-Fluted Platinum-Silver Forearm Vambrace (5 crisp radiating Gothic flutes,
      antique-gold geometric rim trim, matte ebony leather mid-forearm cinch strap & hammered gold buckle)
  Gauntlets (inherits v22 zero-clipping & zero-twist gold standard):
    - Matte jet-black full-grain pebble calfskin inner glove (artist-unwrapped distortion-free UVs)
    - Flared vertical-fluted platinum-silver Gothic hourglass cuff (100% rigid lowerarm_twist_01_{l,r} ->
      mathematically 0.00 deg twist & 1.00x width under EVERY pose!), antique-gold rolled rims,
      360-deg flush-seated dual matte ebony leather wrist cinch straps (-0.3mm seated / +1.65mm top,
      identical physical width 0.94*sc, dead-center palmar hammered gold buckles)
    - Sculpted cathedral-crest platinum-silver dorsal metacarpal plate + antique-gold knuckle bar
    - 15 individually articulated zero-poke overlapping silver-steel finger & thumb lames
"""
import argparse
import gzip
import json
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

from at_geom import (
    ArmorBuilder,
    DONOR_SET,
    SET,
    WeightSampler,
    compute_vertex_normals,
    normalize_weights,
    save_json,
    smoothstep,
    unit,
)

SLEEVE_IN_DIR = DONOR_SET / "PatrolShirtR2/Sleeves/Authored"
GLOVE_IN_DIR = DONOR_SET / "CoyoteGlovesR2/Authored"
SLEEVE_OUT_DIR = SET / "Cuirass/Sleeves/Authored"
GLOVE_OUT_DIR = SET / "Gauntlets/Authored"


def dominant_side_per_vertex(weights, bone_names):
    out = []
    for wl in weights:
        top_b = bone_names[max(wl, key=lambda x: x[1])[0]]
        if top_b.endswith("_l"):
            out.append("l")
        elif top_b.endswith("_r"):
            out.append("r")
        else:
            out.append("c")
    return np.array(out)


class ArmFrame:
    """Anatomical 2-segment arm coordinate system (upperarm -> elbow -> wrist) with smooth radial envelope R(s, theta)."""
    def __init__(self, pts, mask, bones_by_name, side, world_mode=False):
        self.side = side
        self.world_mode = world_mode
        self.sh = np.asarray(bones_by_name[f"upperarm_{side}"]["position"], dtype=np.float64)
        self.elbow = np.asarray(bones_by_name[f"lowerarm_{side}"]["position"], dtype=np.float64)
        self.wrist = np.asarray(bones_by_name[f"hand_{side}"]["position"], dtype=np.float64)

        self.u = unit(self.elbow - self.sh)
        self.v = unit(self.wrist - self.elbow)
        self.L_upper = float(np.linalg.norm(self.elbow - self.sh))
        self.L_lower = float(np.linalg.norm(self.wrist - self.elbow))
        self.scale = np.clip((self.L_upper + self.L_lower) / 52.0, 0.78, 1.15)

        bend = self.u - self.v
        if np.linalg.norm(bend) > 0.10:
            elbow_post = unit(bend)
        else:
            elbow_post = unit(np.array([0.0, -1.0, 0.0]))

        def make_frame(axis, post_hint):
            p = post_hint - axis * float(np.dot(post_hint, axis))
            if np.linalg.norm(p) < 0.1:
                fb = np.array([0.0, 0.0, 1.0]) if abs(axis[2]) < 0.8 else np.array([0.0, -1.0, 0.0])
                p = fb - axis * float(np.dot(fb, axis))
            p = unit(p)
            lat = unit(np.cross(p, axis))
            if (side == "l" and lat[0] < -0.1) or (side == "r" and lat[0] > 0.1):
                lat = -lat
                p = unit(np.cross(axis, lat))
            return lat, p

        self.upper_lat, self.upper_post = make_frame(self.u, elbow_post)
        self.lower_lat, self.lower_post = make_frame(self.v, elbow_post)

        # Ensure lateral points genuinely outward on 3P/1P rigs
        if float(np.dot(self.upper_lat, self.lower_lat)) < 0.0:
            self.lower_lat = -self.lower_lat
            self.lower_post = -self.lower_post

        bis = self.u + self.v
        self.bisector = unit(bis) if np.linalg.norm(bis) > 0.1 else self.u
        self.cos_half = max(0.35, float(np.dot(self.u, self.bisector)))

        apts = pts[mask]
        s_v, th_v, r_v = self.world_to_arm(apts)
        self.s_min = max(-self.L_upper * 0.88, float(np.percentile(s_v, 1.0)))
        self.s_max = min(self.L_lower * 0.96, float(np.percentile(s_v, 99.0)))

        ns, nt = 48, 36
        self.s_grid = np.linspace(self.s_min, self.s_max, ns)
        self.th_grid = np.linspace(-np.pi, np.pi, nt, endpoint=False)
        R_tab = np.full((ns, nt), np.nan, dtype=np.float64)
        ds = (self.s_max - self.s_min) / max(ns - 1, 1)
        dt = 2.0 * np.pi / nt
        for i, sg in enumerate(self.s_grid):
            ms = np.abs(s_v - sg) <= max(ds * 1.4, 1.0)
            if not np.any(ms):
                continue
            ths, rs = th_v[ms], r_v[ms]
            for j, tg in enumerate(self.th_grid):
                d = np.abs(((ths - tg + np.pi) % (2.0 * np.pi)) - np.pi)
                mt = d <= dt * 1.35
                if np.any(mt):
                    R_tab[i, j] = float(np.percentile(rs[mt], 95.0))

        for i in range(ns):
            ok = np.isfinite(R_tab[i])
            if np.any(ok) and not np.all(ok):
                idx = np.flatnonzero(ok)
                R_tab[i] = np.interp(self.th_grid, self.th_grid[idx], R_tab[i, idx], period=2.0 * np.pi)
        for j in range(nt):
            ok = np.isfinite(R_tab[:, j])
            if np.any(ok) and not np.all(ok):
                idx = np.flatnonzero(ok)
                R_tab[:, j] = np.interp(self.s_grid, self.s_grid[idx], R_tab[idx, j])

        R_tab = gaussian_filter1d(R_tab, sigma=1.1, axis=1, mode="wrap")
        R_tab = gaussian_filter1d(R_tab, sigma=1.0, axis=0, mode="nearest")
        self.R_tab = np.clip(R_tab, 2.2, 11.5)

    def _frame_at_s(self, s):
        s = np.asarray(s, dtype=np.float64)
        t = smoothstep((s + 3.5) / 7.0)
        axis = unit((1.0 - t)[..., None] * self.u + t[..., None] * self.v)
        lat = unit((1.0 - t)[..., None] * self.upper_lat + t[..., None] * self.lower_lat)
        lat = unit(lat - axis * (lat * axis).sum(axis=-1, keepdims=True))
        post = unit(np.cross(axis, lat))
        ref_post = (1.0 - t)[..., None] * self.upper_post + t[..., None] * self.lower_post
        post = np.where((post * ref_post).sum(axis=-1, keepdims=True) < 0.0, -post, post)
        c_lin = np.where(s[..., None] < 0.0, self.elbow + s[..., None] * self.u, self.elbow + s[..., None] * self.v)
        fillet = 0.35 * np.exp(-((s / 3.2) ** 2))
        bend_dir = self.u - self.v
        if np.linalg.norm(bend_dir) > 0.05:
            c_lin = c_lin - fillet[..., None] * unit(bend_dir)
        return c_lin, axis, lat, post

    def world_to_arm(self, pts):
        rel = np.asarray(pts, dtype=np.float64) - self.elbow
        is_up = (rel @ self.bisector) < 0.0
        axis = np.where(is_up[:, None], self.u, self.v)
        lat = np.where(is_up[:, None], self.upper_lat, self.lower_lat)
        post = np.where(is_up[:, None], self.upper_post, self.lower_post)
        near = (rel @ self.bisector) / self.cos_half
        far = (rel * axis).sum(axis=1)
        fade = smoothstep(np.abs(near) / 8.0)
        s = near * (1.0 - fade) + far * fade
        a_lat = (rel * lat).sum(axis=1)
        a_post = (rel * post).sum(axis=1)
        theta = np.arctan2(a_post, a_lat)
        rad = np.sqrt(a_lat * a_lat + a_post * a_post)
        return s, theta, rad

    def sample_radius(self, s, theta):
        s_arr = np.asarray(s, dtype=np.float64)
        th_arr = ((np.asarray(theta, dtype=np.float64) + np.pi) % (2.0 * np.pi)) - np.pi
        ns, nt = self.R_tab.shape
        fs = np.clip((s_arr - self.s_grid[0]) / max(self.s_grid[-1] - self.s_grid[0], 1e-6) * (ns - 1), 0.0, ns - 1.0001)
        ft = ((th_arr + np.pi) / (2.0 * np.pi) * nt) % nt
        i0 = np.floor(fs).astype(np.int32)
        i1 = np.minimum(i0 + 1, ns - 1)
        j0 = np.floor(ft).astype(np.int32) % nt
        j1 = (j0 + 1) % nt
        ws = fs - i0
        wt = ft - np.floor(ft)
        r0 = self.R_tab[i0, j0] * (1.0 - wt) + self.R_tab[i0, j1] * wt
        r1 = self.R_tab[i1, j0] * (1.0 - wt) + self.R_tab[i1, j1] * wt
        return r0 * (1.0 - ws) + r1 * ws

    def eval_surface(self, s, theta, clearance, radial_bump=0.0):
        s = np.asarray(s, dtype=np.float64)
        theta = np.asarray(theta, dtype=np.float64)
        c, _, lat, post = self._frame_at_s(s)
        r = self.sample_radius(s, theta) + clearance + radial_bump
        nrm = unit(np.cos(theta)[..., None] * lat + np.sin(theta)[..., None] * post)
        return c + r[..., None] * nrm, nrm


def build_arcane_arm_for_side(builder, frame, weight_sampler, bones_by_name, side, is_world=False, world_vambrace=None):
    """Sculpt Hero V3 Arcane-Templar Armored Arm:
      - 3-lame laminated platinum-silver Rerebrace with antique-gold trims
      - Angular Gothic Winged Elbow Couter + matte ebony strap
      - Vertical-Fluted Platinum-Silver Forearm Vambrace (5 crisp radiating flutes, gold rim, black leather strap)
    """
    sc = frame.scale
    bi_up = bones_by_name[f"upperarm_{side}"]["index"]
    bi_lo = bones_by_name[f"lowerarm_{side}"]["index"]

    def w_arm(q):
        if is_world:
            return [[[bi_lo, 1.0]]] * len(q)
        return weight_sampler.sample(q)

    def w_couter(q):
        if is_world:
            return w_arm(q)
        return weight_sampler.sample(q, rigid_bone=bi_lo, blend_rigid=0.68)

    def w_rerebrace(q):
        # World-space biceps plates sit beside the ribs. A nearest shirt
        # sample can bind one edge to the spine and the next to the arm.
        if is_world:
            return [[[bi_up, 1.0]]] * len(q)
        return weight_sampler.sample(q, rigid_bone=bi_up, blend_rigid=0.45)

    # 1. UPPER-ARM COMPACT UPPER-BICEP LAMES (leaves signature V3 charcoal gold-stitched diamond quilted bicep exposed!)
    s_up_top = max(frame.s_min + 2.2, -frame.L_upper * (0.76 if is_world else 0.78))
    s_up_bot = -max(10.8 * sc, frame.L_upper * 0.38)
    if s_up_bot - s_up_top > 3.2:
        span = s_up_bot - s_up_top
        lames = [
            (s_up_top, s_up_top + span * 0.62, 0.54 * sc, ("v0", "v1")),
            (s_up_top + span * 0.42, s_up_bot, 0.44 * sc, ("v1",)),
        ]
        for s0, s1, clr, rims in lames:
            Nu, Nv = 26, 7
            th = np.linspace(-0.56 * np.pi, 0.96 * np.pi, Nu)
            sv = np.linspace(s0, s1, Nv)
            TH, SS = np.meshgrid(th, sv, indexing="ij")
            ridge = 0.22 * sc * np.exp(-(((TH - 0.22 * np.pi) / 0.24) ** 2))
            flare = 0.14 * sc * smoothstep((SS - (s1 - 1.2 * sc)) / (1.2 * sc))
            pts, nrm = frame.eval_surface(SS, TH, clr, ridge + flare)
            uv = np.stack([(TH + np.pi) * 5.0 / 26.0, (SS + 25.0) / 26.0], axis=-1)
            builder.add_thick_grid_plate(
                pts, nrm, 0.22, uv, "AT_PlatinumSteel", w_rerebrace,
                wrap_u=False, close_back=True, rim_mat="AT_AntiqueGold", rim_edges=rims, rim_radius=0.12 * sc,
            )
            for r_th in (-0.34 * np.pi, 0.22 * np.pi, 0.76 * np.pi):
                rp, rn = frame.eval_surface(s1 - 0.65 * sc, r_th, clr + 0.12 * sc)
                builder.add_rivet(rp, rn, radius=0.17 * sc, height=0.11 * sc, mat_name="AT_AntiqueGold", weight_fn=w_rerebrace)

    # 2. ANGULAR GOTHIC WINGED ELBOW COUTER
    for s0, s1, clr, rim_e in (
        (-5.6 * sc, -1.8 * sc, 0.68 * sc, ("v0",)),
        (1.8 * sc, 5.8 * sc, 0.68 * sc, ("v1",)),
    ):
        Nu, Nv = 24, 7
        th = np.linspace(-0.22 * np.pi, 1.08 * np.pi, Nu)
        sv = np.linspace(s0, s1, Nv)
        TH, SS = np.meshgrid(th, sv, indexing="ij")
        end_fade = smoothstep((TH - (-0.22 * np.pi)) / 0.30) * smoothstep((1.08 * np.pi - TH) / 0.30)
        pts, nrm = frame.eval_surface(SS, TH, clr * (0.68 + 0.32 * end_fade))
        uv = np.stack([(TH + np.pi) * 4.5 / 24.0, (SS + 10.0) / 24.0], axis=-1)
        builder.add_thick_grid_plate(
            pts, nrm, 0.20, uv, "AT_PlatinumSteel", w_rerebrace if is_world and s1 < 0 else w_couter,
            wrap_u=False, close_back=True, rim_mat="AT_AntiqueGold", rim_edges=rim_e, rim_radius=0.11 * sc,
        )

    # Domed pointed Gothic olecranon cop + angular pointed outer fan-wing (matches V3 elbow!)
    Nu_e, Nv_e = 28, 12
    th_e = np.linspace(-0.28 * np.pi, 1.06 * np.pi, Nu_e)
    s_e = np.linspace(-3.4 * sc, 3.4 * sc, Nv_e)
    TH_e, SS_e = np.meshgrid(th_e, s_e, indexing="ij")
    d_ole = np.abs(((TH_e - 0.50 * np.pi + np.pi) % (2.0 * np.pi)) - np.pi)
    cop = 1.42 * sc * np.exp(-((SS_e / (2.5 * sc)) ** 2) - ((d_ole / 0.68) ** 2))
    # Angular Gothic side wing flare (theta near 0.0 -> outer lateral elbow!)
    d_lat = np.abs(TH_e - 0.0)
    wing = 1.65 * sc * np.exp(-((SS_e / (2.2 * sc)) ** 2)) * np.exp(-((d_lat / 0.32) ** 2))
    ridge = 0.28 * sc * np.exp(-((SS_e / (0.85 * sc)) ** 2)) * np.exp(-((d_ole / 0.80) ** 2))
    pts_e, nrm_e = frame.eval_surface(SS_e, TH_e, 0.88 * sc, cop + wing + ridge)
    uv_e = np.stack([(TH_e + np.pi) * 4.5 / 24.0, (SS_e + 5.0) / 24.0], axis=-1)
    builder.add_thick_grid_plate(
        pts_e, nrm_e, 0.24, uv_e, "AT_PlatinumSteel", w_couter,
        wrap_u=False, close_back=True, rim_mat="AT_AntiqueGold", rim_edges=("v0", "v1"), rim_radius=0.125 * sc,
    )

    th_es = np.linspace(-0.85 * np.pi, 0.15 * np.pi, 16)
    ep, en = frame.eval_surface(np.zeros_like(th_es), th_es, 0.44 * sc)
    builder.add_strap_with_buckle(
        ep, en, width=1.35 * sc, thickness=0.20, weight_fn=w_couter, buckle_at=0.45,
        strap_mat="AT_EbonyLeather", buckle_mat="AT_AntiqueGold", closed=False,
    )

    if world_vambrace is not None:
        builder.add_authored_plate(world_vambrace, bi_lo)
        return

    # 3. HERO 1P/3P HARD-CREASED VERTICAL-FLUTED PLATINUM-SILVER FOREARM VAMBRACE (v23.1 CONCENTRIC TELESCOPING + RAZOR-STRAIGHT FLUTES!)
    s_v0 = 3.6 * sc
    # Match 3P vambrace distal termination (~4.35*sc from wrist) so sleek gauntlet cuff + inner gasket nest cleanly inside with ZERO steel poke-through!
    s_v1 = min(frame.s_max - 0.4 * sc, frame.L_lower - (4.6 * sc if is_world else 4.35 * sc))
    if s_v1 - s_v0 > 5.0:
        Nu, Nv = 45, 20
        th = np.linspace(-0.24 * np.pi, 1.20 * np.pi, Nu)
        sv = np.linspace(s_v0, s_v1, Nv)
        TH, SS = np.meshgrid(th, sv, indexing="ij")
        t_ax = (SS - s_v0) / max(s_v1 - s_v0, 1e-6)
        i_idx = np.broadcast_to(np.arange(Nu)[:, None], (Nu, Nv))
        j_idx = np.broadcast_to(np.arange(Nv)[None, :], (Nu, Nv))

        # 5 Razor Hard-Creased Gothic Silver Ridges at cols (10, 16, 22, 28, 34) + 4 Straight Hollow-Ground AT_BluedSteel Channels!
        flute_relief = np.zeros_like(TH)
        mat_grid = np.full((Nu, Nv), "AT_PlatinumSteel", dtype=object)
        ax_env = np.clip((j_idx - 2.0) / 2.0, 0.0, 1.0) * np.clip((17.0 - j_idx) / 2.2, 0.0, 1.0)
        for a_i, b_i, h_a, h_b in (
            (10, 16, 0.14, 0.24),
            (16, 22, 0.24, 0.34),
            (22, 28, 0.34, 0.24),
            (28, 34, 0.24, 0.14),
        ):
            m_seg = (i_idx >= a_i) & (i_idx <= b_i)
            t_seg = np.clip((i_idx - a_i) / float(b_i - a_i), 0.0, 1.0)
            lin_h = h_a * (1.0 - t_seg) + h_b * t_seg
            dish = -0.15 * np.sin(np.pi * t_seg)
            flute_relief = np.where(m_seg, lin_h + dish, flute_relief)
            # Symmetric 2-quad straight AT_BluedSteel channel (cols 12..14 inside 10..16 -> 0 sawtooth!)
            in_ch = m_seg & (t_seg >= 0.30) & (t_seg <= 0.70) & (j_idx >= 3) & (j_idx <= 16)
            mat_grid = np.where(in_ch, "AT_BluedSteel", mat_grid)
        # Raised forged perimeter border flange at proximal & distal ends
        border_lift = np.where((j_idx <= 2) | (j_idx >= 17), 0.10 * sc, 0.0)
        flutes = flute_relief * ax_env * sc + border_lift

        # Clean anatomical taper down to wrist mouth (sits concentrically OUTSIDE the tucked gauntlet gasket collar!)
        taper = 0.40 * sc * (1.0 - 0.32 * smoothstep(t_ax)) + 0.12 * sc * np.exp(-((t_ax / 0.12) ** 2))
        pts, nrm = frame.eval_surface(SS, TH, taper, flutes)
        uv = np.stack([(TH + np.pi) * 4.5 / 24.0, (SS - s_v0) / 24.0], axis=-1)
        builder.add_thick_grid_plate(
            pts, nrm, 0.24 * sc, uv, "AT_PlatinumSteel", w_arm,
            wrap_u=False, close_back=True, rim_mat="AT_AntiqueGold", rim_edges=("v0", "v1"), rim_radius=0.11 * sc,
            outer_mat_grid=mat_grid, back_mat_name="AT_EbonyLeather", wall_mat_name="AT_BluedSteel",
            crease_u=(10, 16, 22, 28, 34), crease_v=(2, 17),
        )

        # Inner / Palmar nested half-cannon (matches distal vambrace + crisp central palmar keel & dark leather lining!)
        Nu_i, Nv_i = 21, 14
        th_i = np.linspace(-0.92 * np.pi, -0.14 * np.pi, Nu_i)
        sv_i = np.linspace(s_v0 + 0.4 * sc, s_v1 - 0.1 * sc, Nv_i)
        TH_i, SS_i = np.meshgrid(th_i, sv_i, indexing="ij")
        t_i = (SS_i - s_v0) / max(s_v1 - s_v0, 1e-6)
        u_i_norm = np.linspace(-1.0, 1.0, Nu_i)[:, None]
        pal_keel = 0.11 * sc * np.maximum(0.0, 1.0 - np.abs(u_i_norm) / 0.45) * np.sin(np.pi * np.clip(t_i, 0.08, 0.92))
        pts_i, nrm_i = frame.eval_surface(SS_i, TH_i, 0.26 * sc * (1.0 - 0.28 * smoothstep(t_i)), pal_keel)
        uv_i = np.stack([(TH_i + np.pi) * 4.5 / 24.0, (SS_i - s_v0) / 24.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_i, nrm_i, 0.20 * sc, uv_i, "AT_PlatinumSteel", w_arm,
            wrap_u=False, close_back=True, rim_mat="AT_AntiqueGold", rim_edges=("v1",), rim_radius=0.085 * sc,
            back_mat_name="AT_EbonyLeather", wall_mat_name="AT_BluedSteel",
            crease_u=(10,), crease_v=(2, 11),
        )

        # Lateral antique-gold seam rivets
        for seam_th in (-0.16 * np.pi, 1.12 * np.pi):
            for frac in (0.14, 0.38, 0.62, 0.84):
                s_r = s_v0 + frac * (s_v1 - s_v0)
                rp, rn = frame.eval_surface(s_r, seam_th, 0.40 * sc * (1.0 - 0.52 * smoothstep(frac)) + 0.04)
                builder.add_rivet(rp, rn, radius=0.155 * sc, height=0.105 * sc, mat_name="AT_AntiqueGold", weight_fn=w_arm)

        # Mid-forearm Matte Jet-Black Leather Cinch Strap + Real 3D Forged Rectangular Buckle
        th_vs = np.linspace(-np.pi, np.pi, 36, endpoint=False)
        s_strap = s_v0 + 0.40 * (s_v1 - s_v0)
        vp, vn = frame.eval_surface(np.full_like(th_vs, s_strap), th_vs, 0.36 * sc)
        builder.add_strap_with_buckle(
            vp, vn, width=1.12 * sc, thickness=0.19 * sc, weight_fn=w_arm, buckle_at=None,
            strap_mat="AT_EbonyLeather", buckle_mat="AT_AntiqueGold", closed=True,
        )
        # Real 3D forged rectangular buckle on lateral/palmar forearm strap
        bi_fb = 8
        bp_fb = vp[bi_fb] + vn[bi_fb] * (0.24 * sc)
        bt_fb = unit(vp[(bi_fb + 1) % 36] - vp[(bi_fb - 1) % 36])
        bu_fb = unit(np.cross(vn[bi_fb], bt_fb))
        builder.add_rect_buckle(
            bp_fb, vn[bi_fb], bu_fb, width=1.35 * sc, height=1.50 * sc, bar_r=0.14 * sc,
            mat_name="AT_BluedSteel", pin_mat="AT_AntiqueGold", weight_fn=w_arm,
        )


def author_1p_sleeve_rig(rig_name):
    src_path = SLEEVE_IN_DIR / f"{rig_name}.json.gz"
    donor = json.loads(gzip.decompress(src_path.read_bytes()))
    pts = np.asarray(donor["positions"], dtype=np.float64)
    tris = np.asarray(donor["triangles"], dtype=np.int32)
    tms = np.asarray(donor["triangle_materials"], dtype=np.int32)
    weights = donor["weights"]
    bones = donor["bones"]
    bnames = [b["name"] for b in bones]
    bmap = {b["name"]: b for b in bones}

    keep_slots = {i for i, n in enumerate(donor["material_slots"]) if n in ("PS_Ripstop", "PS_Binding", "PS_Jersey")}
    base_tris = tris[np.array([int(m) in keep_slots for m in tms], dtype=bool)]
    used_v = np.unique(base_tris)
    v_remap = np.full(len(pts), -1, dtype=np.int32)
    v_remap[used_v] = np.arange(len(used_v), dtype=np.int32)
    b_pts = pts[used_v].copy()
    b_tris = v_remap[base_tris]
    b_w = [weights[int(i)] for i in used_v]
    b_sides = dominant_side_per_vertex(b_w, bnames)

    builder = ArmorBuilder()
    wsampler = WeightSampler(b_pts, b_w, k=4)
    active_sides = [s for s in ("l", "r") if int((b_sides == s).sum()) > 200]
    frames = {s: ArmFrame(b_pts, b_sides == s, bmap, s, world_mode=False) for s in active_sides}

    b_uv = np.zeros((len(b_pts), 2), dtype=np.float64)
    is_maille_v = np.zeros(len(b_pts), dtype=bool)
    for side, fr in frames.items():
        idxs = np.flatnonzero(b_sides == side)
        sv, thv, _ = fr.world_to_arm(b_pts[idxs])
        b_uv[idxs, 0] = (thv + np.pi) * 5.0 / 28.0
        b_uv[idxs, 1] = (sv + 30.0) / 28.0
        d_ant = np.abs(((thv + 0.5 * np.pi + np.pi) % (2.0 * np.pi)) - np.pi)
        is_maille_v[idxs[(np.abs(sv) < 4.4 * fr.scale) & (d_ant < 0.44 * np.pi)]] = True
        cuff_t = smoothstep((sv - (fr.L_lower - 6.5 * fr.scale)) / (3.0 * fr.scale))
        if np.any(cuff_t > 0.01):
            _, n_out = fr.eval_surface(sv, thv, 0.0)
            b_pts[idxs] -= n_out * (0.16 * cuff_t[:, None])

    b_nrm = compute_vertex_normals(b_pts, b_tris)
    tri_m = is_maille_v[b_tris].mean(axis=1) > 0.5
    if np.any(~tri_m):
        builder.add_mesh(b_pts, b_tris[~tri_m], b_uv, "AT_QuiltedSleeve", b_w, normals=b_nrm, smooth=True)
    if np.any(tri_m):
        builder.add_mesh(b_pts, b_tris[tri_m], b_uv * 2.8, "AT_DarkMaille", b_w, normals=b_nrm, smooth=True)

    for side, fr in frames.items():
        build_arcane_arm_for_side(builder, fr, wsampler, bmap, side, is_world=False)

    out_mesh = builder.build(
        bones=bones,
        skeleton=donor["skeleton"],
        source_tag=f"ArcaneTemplarSet20261202/Sleeves/{rig_name}",
        extra={"rig": rig_name, "active_sides": active_sides},
    )
    save_json(SLEEVE_OUT_DIR / f"{rig_name}.json.gz", out_mesh, gz=True)
    return rig_name, len(out_mesh["positions"]), len(out_mesh["triangles"]), out_mesh["material_slots"]


# ==============================================================================
# HERO 1P/3P SPELLBLADE PLATE-LEATHER GAUNTLETS (v22 RIGID CUFF + 360-DEG STRAPS)
# ==============================================================================
def _hand_frame_for_side(pts, nrms, mask, bmap, side, dorsal_hint=None):
    wrist = np.asarray(bmap[f"hand_{side}"]["position"], dtype=np.float64)
    elbow = np.asarray(bmap[f"lowerarm_{side}"]["position"], dtype=np.float64)
    kn_names = [f"{fn}_01_{side}" for fn in ("index", "middle", "ring", "pinky")]
    kn_pts = np.array([bmap[n]["position"] for n in kn_names], dtype=np.float64)
    mid_kn = kn_pts[1]
    fwd = unit(mid_kn - wrist)
    ulnar = unit(kn_pts[3] - kn_pts[0])
    ulnar = unit(ulnar - fwd * float(np.dot(ulnar, fwd)))
    dorsal = unit(np.cross(ulnar, fwd))
    if dorsal_hint is not None and float(np.linalg.norm(dorsal_hint)) > 1e-4:
        if float(np.dot(dorsal, dorsal_hint)) < 0.0:
            dorsal = -dorsal
    else:
        rel_h = pts[mask] - wrist
        u_h = rel_h @ fwd
        palm_m = (u_h > 1.5) & (u_h < np.linalg.norm(mid_kn - wrist) + 1.5)
        if np.any(palm_m):
            if float(np.mean(nrms[mask][palm_m] @ dorsal)) < 0.0:
                dorsal = -dorsal
    fback = unit(elbow - wrist)
    return {
        "wrist": wrist, "elbow": elbow, "fwd": fwd, "ulnar": ulnar, "dorsal": dorsal,
        "forearm_back": fback, "knuckles": kn_pts,
        "hand_len": float(np.linalg.norm(mid_kn - wrist)),
        "L_fore": float(np.linalg.norm(elbow - wrist)),
    }


def _sample_hand_dorsal_z(h_pts, origin, fwd, ulnar, dorsal, u_q, v_q, default_h=1.45):
    """Smooth KDTree Gaussian-weighted LogSumExp upper dorsal envelope + strict local hard-max floor.
    Guarantees ZERO leather poke-through on back-of-hand & wrist lames while staying silky smooth!"""
    rel = h_pts - origin
    pu = rel @ fwd
    pv = rel @ ulnar
    pd = rel @ dorsal
    dm = pd > -0.25
    pu, pv, pd = pu[dm], pv[dm], pd[dm]
    pts2 = np.c_[pu, pv]
    kd = cKDTree(pts2)
    q2 = np.c_[u_q.ravel(), v_q.ravel()]
    dists, idxs = kd.query(q2, k=min(32, len(pts2)))
    out = np.empty(len(q2), dtype=np.float64)
    hard = np.full(len(q2), -1e9, dtype=np.float64)
    for i, (ds, ix) in enumerate(zip(dists, idxs)):
        w_g = np.exp(-0.5 * (ds / 1.05) ** 2)
        vals = pd[ix]
        v_max = float(np.max(vals))
        beta = 3.2
        ex = w_g * np.exp(beta * (vals - v_max))
        s_ex = float(np.sum(ex))
        if s_ex > 1e-12:
            out[i] = v_max + np.log(s_ex / max(float(np.sum(w_g)), 1e-12)) / beta
        else:
            out[i] = default_h
        near = ds <= 0.85
        if np.any(near):
            hard[i] = float(np.max(vals[near]))
    grid = np.maximum(out, hard).reshape(u_q.shape)
    hard_g = hard.reshape(u_q.shape)
    for _ in range(2):
        g0 = np.pad(grid, 1, mode="edge")
        sm = (
            0.36 * g0[1:-1, 1:-1]
            + 0.12 * (g0[:-2, 1:-1] + g0[2:, 1:-1] + g0[1:-1, :-2] + g0[1:-1, 2:])
            + 0.04 * (g0[:-2, :-2] + g0[:-2, 2:] + g0[2:, :-2] + g0[2:, 2:])
        )
        grid = np.maximum(sm, hard_g)
    return grid


def _parallel_transport(v_from, v_to, vec):
    """Exact minimum-arc Rodrigues transport of `vec` from unit axis `v_from` to `v_to`."""
    a = unit(v_from)
    b = unit(v_to)
    c = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if c > 0.99999:
        out = vec - b * float(np.dot(vec, b))
        return unit(out) if np.linalg.norm(out) > 1e-6 else vec
    if c < -0.99999:
        return -vec
    k = np.cross(a, b)
    s = float(np.linalg.norm(k))
    k = k / max(s, 1e-12)
    # Rodrigues formula: v*c + (k x v)*s + k*(k.v)*(1-c)
    rot = vec * c + np.cross(k, vec) * s + k * float(np.dot(k, vec)) * (1.0 - c)
    rot = rot - b * float(np.dot(rot, b))
    return unit(rot) if np.linalg.norm(rot) > 1e-6 else unit(vec)


def _resolve_phalanx_dorsal(prev_ax, cur_ax, prev_d, bone_idx, h_pts, bone_vmap, knit_mask, suede_mask, fallback_d):
    """Determine exact anatomical dorsal normal for a finger/thumb phalanx:
    1) Parallel-transport previous bone's dorsal normal across the joint bend (immune to 99-deg bind-pose curl!).
    2) Cross-verify against donor's own CG_Knit (dorsal) minus CG_Suede (palmar) vertices on this bone."""
    d_tr = _parallel_transport(prev_ax, cur_ax, prev_d)
    d_tr = d_tr - cur_ax * float(np.dot(d_tr, cur_ax))
    if np.linalg.norm(d_tr) < 1e-4:
        d_tr = fallback_d - cur_ax * float(np.dot(fallback_d, cur_ax))
    d_tr = unit(d_tr)

    if knit_mask is not None and suede_mask is not None:
        bv = bone_vmap.get(int(bone_idx), np.empty(0, dtype=np.int32))
        if len(bv) >= 16:
            kv = bv[knit_mask[bv]]
            sv = bv[suede_mask[bv]]
            if len(kv) >= 10 and len(sv) >= 10:
                raw = h_pts[kv].mean(axis=0) - h_pts[sv].mean(axis=0)
                raw = raw - cur_ax * float(np.dot(raw, cur_ax))
                if np.linalg.norm(raw) > 0.15:
                    d_real = unit(raw)
                    dot_v = float(np.dot(d_tr, d_real))
                    if dot_v < 0.35:
                        return d_real
                    return unit(0.45 * d_tr + 0.55 * d_real)
    return d_tr


def _build_gauntlet_for_side(builder, h_pts, h_nrm, h_w, bmap, side, dorsal_hint=None, knit_mask=None, suede_mask=None):
    hf = _hand_frame_for_side(h_pts, h_nrm, np.ones(len(h_pts), dtype=bool), bmap, side, dorsal_hint=dorsal_hint)
    wrist, fwd, ulnar, dorsal, fback = hf["wrist"], hf["fwd"], hf["ulnar"], hf["dorsal"], hf["forearm_back"]
    sc = np.clip(hf["hand_len"] / 9.2, 0.78, 1.15)

    bi_hand = bmap[f"hand_{side}"]["index"]
    bi_lo = bmap[f"lowerarm_{side}"]["index"]
    bi_tw1 = bmap.get(f"lowerarm_twist_01_{side}", bmap[f"lowerarm_{side}"])["index"]

    bone_vmap = {}
    for vi, wlist in enumerate(h_w):
        for bi, wv in wlist:
            if wv >= 0.12:
                bone_vmap.setdefault(int(bi), []).append(vi)
    bone_vmap = {k: np.asarray(v, dtype=np.int32) for k, v in bone_vmap.items()}

    def w_hand(q):
        return [[[int(bi_hand), 1.0]] for _ in range(len(q))]

    def w_cuff(q):
        # 100% rigid distal forearm twist bone (0.00 deg twist collapse & 1.00x width under EVERY 1P weapon pose!)
        return [[[int(bi_tw1), 1.0]] for _ in range(len(q))]

    def w_wrist_bridge(q):
        # Smooth articulating wrist-lame bridge between rigid cuff & hand plate (eliminates stiff cylinder break!)
        return [normalize_weights([(bi_hand, 0.58), (bi_tw1, 0.42)]) for _ in range(len(q))]

    # 1. SLEEK TAPERED RIGID GOTHIC WRIST CUFF + WATERTIGHT INNER LEATHER/MAILLE SEALING COLLAR + 3D FORGED BUCKLES
    c_u = unit(ulnar - fback * float(np.dot(ulnar, fback)))
    c_d = unit(np.cross(c_u, fback))
    if float(np.dot(c_d, dorsal)) < 0.0:
        c_d = -c_d

    rel_w = h_pts - wrist
    w_ax = rel_w @ fback
    w_band = (w_ax > -1.0) & (w_ax < 3.5)
    r_u_nat = float(np.percentile(np.abs(rel_w[w_band] @ c_u), 92.0)) if np.any(w_band) else 3.0 * sc
    r_d_nat = float(np.percentile(np.abs(rel_w[w_band] @ c_d), 92.0)) if np.any(w_band) else 2.5 * sc
    r_u_nat = np.clip(r_u_nat, 2.4 * sc, 3.6 * sc)
    r_d_nat = np.clip(r_d_nat, 1.9 * sc, 3.2 * sc)
    cuff_len_base = min(4.15 * sc, hf["L_fore"] * 0.195)

    def eval_cuff_base(ang_g, vv_g):
        """Sleek anatomical asymmetric Gothic wrist cuff (compact, form-fitting, nests cleanly into BOTH 1P & 3P vambraces!)."""
        d0 = ((ang_g + np.pi) % (2.0 * np.pi)) - np.pi
        w_dors = 0.5 * (1.0 + np.cos(d0))
        # Dorsal dips gracefully forward toward wrist lames; palmar stays slightly clear for clean palm flexion
        ax_front = 0.48 * sc - 0.36 * sc * np.exp(-((d0 / 0.78) ** 2))
        # Compact asymmetric Gothic cuff: subtle dorsal shield arch (+0.52*sc -> s~4.7*sc, cleanly clearing 3P & 1P vambrace!), sleek palmar cut (-0.50*sc -> s~3.65*sc)!
        cuff_len_ang = cuff_len_base + 0.52 * sc * np.exp(-((d0 / 0.72) ** 2)) - 0.50 * sc * ((1.0 - w_dors) ** 1.35)
        ax_g = ax_front + vv_g * cuff_len_ang

        # Form-fitting concentric wrist taper: hugs wrist closely AND stays cleanly slimmer than the forearm vambrace mouth (ZERO hollow trumpet & ZERO steel poke-through!)
        s_fl = smoothstep(vv_g) ** 1.10
        rear_tuck = 0.16 * sc * smoothstep((vv_g - 0.74) / 0.26)
        fl_d_front = 0.48 * sc
        fl_d_rear = (0.94 + 0.26 * (w_dors ** 1.25)) * sc
        fl_u_front = 0.52 * sc
        fl_u_rear = 1.24 * sc
        rd_g = r_d_nat + fl_d_front + (fl_d_rear - fl_d_front) * s_fl - rear_tuck
        ru_g = r_u_nat + fl_u_front + (fl_u_rear - fl_u_front) * s_fl - rear_tuck * 0.7
        return d0, w_dors, ax_g, ru_g, rd_g

    Nu, Nv = 48, 16
    ang = np.linspace(-np.pi, np.pi, Nu, endpoint=False)  # i=0 palmar (-pi), i=12 radial, i=24 dorsal (0), i=36 ulnar
    ANG, VV = np.meshgrid(ang, np.linspace(0.0, 1.0, Nv), indexing="ij")
    i_c = np.broadcast_to(np.arange(Nu)[:, None], (Nu, Nv))
    j_c = np.broadcast_to(np.arange(Nv)[None, :], (Nu, Nv))

    d0_c, w_dors_c, ax_c, ru_c, rd_c = eval_cuff_base(ANG, VV)

    # 5 Razor Hard-Creased Gothic Silver Ridges on Dorsal Half (i = 16, 20, 24, 28, 32) + 4 Straight Concave AT_BluedSteel Channels!
    cuff_relief = np.zeros_like(ANG)
    cuff_mat_grid = np.full((Nu, Nv), "AT_PlatinumSteel", dtype=object)
    v_fl_mask = np.clip((j_c - 2.0) / 1.5, 0.0, 1.0) * np.clip((13.0 - j_c) / 1.5, 0.0, 1.0)
    for a_i, b_i, h_a, h_b in (
        (16, 20, 0.13, 0.22),
        (20, 24, 0.22, 0.32),
        (24, 28, 0.32, 0.22),
        (28, 32, 0.22, 0.13),
    ):
        m_seg = (i_c >= a_i) & (i_c <= b_i)
        t_seg = np.clip((i_c - a_i) / float(b_i - a_i), 0.0, 1.0)
        lin_h = h_a * (1.0 - t_seg) + h_b * t_seg
        dish = -0.14 * np.sin(np.pi * t_seg)
        cuff_relief = np.where(m_seg, lin_h + dish, cuff_relief)
        # Symmetric 2-quad straight channel (cols a_i+1..b_i-1) -> ZERO sawtooth!
        in_ch = m_seg & (t_seg >= 0.22) & (t_seg <= 0.78) & (j_c >= 3) & (j_c <= 12)
        cuff_mat_grid = np.where(in_ch, "AT_BluedSteel", cuff_mat_grid)

    # Subtle stepped forged perimeter border flange (j <= 2 or j >= 13) + crisp palmar mid-seam step at i=12, 36
    is_cuff_border = (j_c <= 2) | (j_c >= 13)
    border_c = np.where(is_cuff_border, 0.10 * sc, 0.0)
    # Recessed dark structural band right under the two black leather straps on palmar side for extra depth!
    pal_groove = np.where((w_dors_c < 0.35) & ((j_c == 5) | (j_c == 10)), -0.05 * sc, 0.0)
    dr_total = cuff_relief * v_fl_mask * sc + border_c + pal_groove

    ru_fin = ru_c + dr_total * 0.45
    rd_fin = rd_c + dr_total
    ctr_c = wrist + ax_c[..., None] * fback
    pts_c = ctr_c + (rd_fin * np.cos(ANG))[..., None] * c_d + (ru_fin * np.sin(ANG))[..., None] * c_u
    nrm_c_rad = unit((np.cos(ANG) / np.maximum(rd_fin, 0.5))[..., None] * c_d + (np.sin(ANG) / np.maximum(ru_fin, 0.5))[..., None] * c_u)
    du_c = np.roll(pts_c, -1, axis=0) - np.roll(pts_c, 1, axis=0)
    dv_c = np.gradient(pts_c, axis=1)
    nrm_c_raw = unit(np.cross(du_c, dv_c))
    nrm_c = np.where((nrm_c_raw * nrm_c_rad).sum(axis=-1, keepdims=True) < 0.0, -nrm_c_raw, nrm_c_raw)
    uv_c = np.stack([(ANG + np.pi) * 4.5 / 22.0, ax_c / 22.0], axis=-1)

    builder.add_thick_grid_plate(
        pts_c, nrm_c, 0.28 * sc, uv_c, "AT_PlatinumSteel", w_cuff,
        wrap_u=True, close_back=True,
        rim_mat="AT_AntiqueGold", rim_edges=("v0", "v1"), rim_radius=0.105 * sc,
        outer_mat_grid=cuff_mat_grid,
        back_mat_name="AT_EbonyLeather",   # Matte black leather inner lining -> ZERO bright sky/cup reflection!
        wall_mat_name="AT_BluedSteel",     # Forged dark steel thick walls -> real plate weight!
        crease_u=(12, 16, 20, 24, 28, 32, 36),
        crease_v=(2, 13),
    )

    # Dorsal & lateral forged antique-gold border rivets
    for i_rv in (12, 24, 36):
        for j_rv in (1, 14):
            builder.add_rivet(
                pts_c[i_rv, j_rv] + nrm_c[i_rv, j_rv] * (0.02 * sc), nrm_c[i_rv, j_rv],
                radius=0.13 * sc, height=0.085 * sc, mat_name="AT_AntiqueGold", weight_fn=w_cuff,
            )

    # 1b. WATERTIGHT INNER ANTI-GAP SEALING COLLAR (Matte Ebony Leather Roll + Riveted Dark Maille Sleeve Tuck!)
    #     Seals 100% of the cuff-to-vambrace junction inward into the forearm -> ZERO see-through sky gap when aiming rifle!
    Nv_g = 9
    t_g = np.linspace(0.0, 1.0, Nv_g)
    ANG_g, TG = np.meshgrid(ang, t_g, indexing="ij")
    _, _, ax_rear_g, ru_rear_g, rd_rear_g = eval_cuff_base(ANG_g, np.full_like(ANG_g, 0.92))
    # Radial profile curves smoothly from cuff inner wall (t=0) INWARD into padded leather lip -> deep tuck inside forearm vambrace!
    r_in_u = ru_rear_g - 0.22 * sc
    r_in_d = rd_rear_g - 0.22 * sc
    r_tuck_u = r_u_nat * 0.90
    r_tuck_d = r_d_nat * 0.90
    # Axial profile: t=0 anchored inside cuff -> t=0.25 plump rolled leather gasket -> t=1.0 tucked +1.75*sc deep inside vambrace!
    ax_g_off = (-0.40 * (1.0 - smoothstep(TG / 0.28)) + 1.75 * smoothstep((TG - 0.25) / 0.75)) * sc
    rad_blend = smoothstep((TG - 0.10) / 0.62)
    ru_gs = r_in_u * (1.0 - rad_blend) + r_tuck_u * rad_blend
    rd_gs = r_in_d * (1.0 - rad_blend) + r_tuck_d * rad_blend
    ax_gs = ax_rear_g + ax_g_off
    ctr_gs = wrist + ax_gs[..., None] * fback
    pts_gs = ctr_gs + (rd_gs * np.cos(ANG_g))[..., None] * c_d + (ru_gs * np.sin(ANG_g))[..., None] * c_u
    nrm_gs_ref = unit((np.cos(ANG_g) / np.maximum(rd_gs, 0.5))[..., None] * c_d + (np.sin(ANG_g) / np.maximum(ru_gs, 0.5))[..., None] * c_u + 0.55 * fback)
    uv_gs = np.stack([(ANG_g + np.pi) * 3.2 / 14.0, TG * 1.4], axis=-1)
    # Outer rolled gasket collar in matte AT_EbonyLeather (j=0..5), inner forearm tuck sleeve in AT_DarkMaille (j=5..8)!
    gs_mats = np.where(np.broadcast_to(np.arange(Nv_g)[None, :], (Nu, Nv_g)) <= 5, "AT_EbonyLeather", "AT_DarkMaille")

    def w_gasket(q):
        q = np.asarray(q, dtype=np.float64)
        out_w = []
        for pt in q:
            ax_p = float(np.dot(pt - wrist, fback))
            t_lo = float(smoothstep((ax_p - cuff_len_base * 0.85) / (2.4 * sc)))
            w_l = 0.35 * t_lo
            out_w.append(normalize_weights([(bi_tw1, 1.0 - w_l), (bi_lo, w_l)]))
        return out_w

    builder.add_thick_grid_plate(
        pts_gs, nrm_gs_ref, 0.18 * sc, uv_gs, "AT_EbonyLeather", w_gasket,
        wrap_u=True, close_back=True, outer_mat_grid=gs_mats,
        back_mat_name="AT_EbonyLeather", wall_mat_name="AT_EbonyLeather",
    )

    # 1c. DUAL SNUG BEVELED EBONY-LEATHER WRIST STRAPS + REAL 3D HOLLOW FORGED RECTANGULAR BUCKLES!
    def eval_cuff_surface_smooth(ang_q, vv_q):
        _, _, ax_q, ru_q, rd_q = eval_cuff_base(ang_q, vv_q)
        ctr_q = wrist + ax_q[..., None] * fback
        p_q = ctr_q + (rd_q * np.cos(ang_q))[..., None] * c_d + (ru_q * np.sin(ang_q))[..., None] * c_u
        n_rad_q = unit((np.cos(ang_q) / np.maximum(rd_q, 0.5))[..., None] * c_d + (np.sin(ang_q) / np.maximum(ru_q, 0.5))[..., None] * c_u)
        return p_q, n_rad_q

    target_strap_w = 0.66 * sc
    for si_st, sv_frac in enumerate((0.30, 0.70)):
        Nu_st, Nv_st = Nu, 5
        a_s = np.linspace(-np.pi, np.pi, Nu_st, endpoint=False)  # i=0 is exact palmar center!
        p_hi, _ = eval_cuff_surface_smooth(a_s, np.full_like(a_s, min(sv_frac + 0.01, 0.99)))
        p_lo, _ = eval_cuff_surface_smooth(a_s, np.full_like(a_s, max(sv_frac - 0.01, 0.01)))
        dp_dv = float(np.linalg.norm(p_hi - p_lo, axis=1).mean()) / 0.02
        dw_v = 0.5 * target_strap_w / max(dp_dv, 1.0)
        ANG_s, VV_s = np.meshgrid(a_s, np.linspace(sv_frac - dw_v, sv_frac + dw_v, Nv_st), indexing="ij")
        p_cuff_s, n_cone_s = eval_cuff_surface_smooth(ANG_s, VV_s)
        # Clear dorsal Gothic ridge crests cleanly while hugging palmar contour tightly!
        d0_s = ((ANG_s + np.pi) % (2.0 * np.pi)) - np.pi
        dors_clr = 0.22 * sc * np.exp(-((d0_s / 0.88) ** 2))
        p_st_out = p_cuff_s + n_cone_s * (0.15 * sc + dors_clr[..., None])
        mid_curve = p_st_out[:, Nv_st // 2, :]
        seg_len = np.linalg.norm(np.diff(np.vstack([mid_curve, mid_curve[0:1]]), axis=0), axis=1)
        arc_u = np.r_[0.0, np.cumsum(seg_len[:-1])]
        w_span = np.linalg.norm(p_st_out[:, -1, :] - p_st_out[:, 0, :], axis=1).mean()
        uv_st = np.stack([
            np.broadcast_to((arc_u / 14.0)[:, None], (Nu_st, Nv_st)) + 0.17 * si_st,
            np.broadcast_to((np.linspace(0.0, w_span / 14.0, Nv_st))[None, :], (Nu_st, Nv_st)) + 0.23 * si_st,
        ], axis=-1)
        builder.add_thick_grid_plate(
            p_st_out, n_cone_s, 0.19 * sc, uv_st, "AT_EbonyLeather", w_cuff,
            wrap_u=True, close_back=True, wall_mat_name="AT_EbonyLeather",
        )
        # Lateral gold dome rivets anchoring straps cleanly on sides of cuff (i=12 radial, i=36 ulnar)
        for ei in (Nu_st // 4, (3 * Nu_st) // 4):
            builder.add_rivet(p_st_out[ei, Nv_st // 2], n_cone_s[ei, Nv_st // 2], radius=0.125 * sc, height=0.075 * sc, mat_name="AT_AntiqueGold", weight_fn=w_cuff)
        # REAL 3D HOLLOW FORGED RECTANGULAR BUCKLE seated dead-center on palmar side (i=0 -> visible in 1P polearm/rifle!)
        bi, jm = 0, Nv_st // 2
        bn = unit(n_cone_s[bi, jm])
        bt = unit(p_st_out[(bi + 1) % Nu_st, jm] - p_st_out[(bi - 1) % Nu_st, jm])
        bu = unit(np.cross(bn, bt))
        bc = p_st_out[bi, jm] + bn * (0.09 * sc)
        builder.add_rect_buckle(
            bc, bn, bu, width=1.08 * sc, height=1.14 * sc, bar_r=0.115 * sc,
            mat_name="AT_BluedSteel", pin_mat="AT_AntiqueGold", weight_fn=w_cuff,
        )

    # 2. ZERO-POKE GOTHIC WRIST LAMES + CATHEDRAL METACARPAL + SCULPTED KNUCKLE CREST (v24.2 OVERHAUL)
    kn_u = np.array([float(np.dot(k - wrist, fwd)) for k in hf["knuckles"]])
    kn_v = np.array([float(np.dot(k - wrist, ulnar)) for k in hf["knuckles"]])
    v_ctr = 0.5 * (float(kn_v.min()) + float(kn_v.max()))
    v_half = 0.5 * (float(kn_v.max()) - float(kn_v.min())) + 0.58 * sc
    u_kn_ref = float(np.mean(kn_u))

    def hand_width_at_u(u_arr):
        tu = np.clip(u_arr / max(u_kn_ref, 1.0), 0.0, 1.0)
        return v_half * (0.78 + 0.20 * smoothstep(tu))

    # 2a. 3 Sleek Tight-Fitting Gothic V-Chevron Wrist Lames (cascading cleanly outward wrist -> metacarpal: ZERO poke-through!)
    for li_w, (u0, u1, clr_in) in enumerate((
        (-0.10 * sc, 1.38 * sc, 0.14 * sc),
        ( 0.85 * sc, 2.28 * sc, 0.175 * sc),
        ( 1.75 * sc, 3.02 * sc, 0.21 * sc),
    )):
        Nu_l, Nv_l = 31, 8
        u_arr = np.linspace(u0, u1, Nv_l)
        t_v = np.linspace(-1.0, 1.0, Nu_l)
        TV, UU = np.meshgrid(t_v, u_arr, indexing="ij")
        chev_u = 0.34 * sc * (np.cos(0.5 * np.pi * TV) ** 1.45)
        UU_c = UU + chev_u
        VV = v_ctr + TV * hand_width_at_u(np.maximum(UU_c, 0.0))
        H_skin = _sample_hand_dorsal_z(h_pts, wrist, fwd, ulnar, dorsal, np.maximum(UU_c, 0.0), VV, default_h=1.45 * sc)
        thick_l = 0.145 * sc
        # Smooth forged central keel (ZERO hard vertex crease!)
        keel_l = 0.115 * sc * (0.65 * np.exp(-((TV / 0.28) ** 2)) + 0.35 * np.cos(0.5 * np.pi * TV))
        H = H_skin + clr_in + thick_l + keel_l
        pts_l = wrist + UU_c[..., None] * fwd + VV[..., None] * ulnar + H[..., None] * dorsal
        nrm_l = unit(dorsal + (0.45 * TV)[..., None] * ulnar)
        uv_l = np.stack([(VV - v_ctr + 5.0) / 18.0, UU_c / 18.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_l, nrm_l, thick_l, uv_l, "AT_PlatinumSteel", w_hand,
            wrap_u=False, close_back=True,
            rim_mat="AT_AntiqueGold" if li_w == 0 else None,
            rim_edges=("v0",) if li_w == 0 else (),
            rim_radius=0.052 * sc,
            back_mat_name="AT_EbonyLeather", wall_mat_name="AT_BluedSteel",
        )
        for ei_r in (3, Nu_l - 4):
            builder.add_rivet(
                pts_l[ei_r, Nv_l // 2] + nrm_l[ei_r, Nv_l // 2] * (0.01 * sc), nrm_l[ei_r, Nv_l // 2],
                radius=0.088 * sc, height=0.052 * sc, mat_name="AT_AntiqueGold", weight_fn=w_hand,
            )

    # 2b. Sculpted Smooth Fan-Fluted Gothic Metacarpal Backplate (high-res smooth hammered ribs, rounded corners, ZERO polygonal stripes!)
    Nu_m, Nv_m = 37, 18
    t_vm = np.linspace(-1.0, 1.0, Nu_m)
    t_um = np.linspace(0.0, 1.0, Nv_m)
    TV_m, TM_m = np.meshgrid(t_vm, t_um, indexing="ij")

    kn_arch_u = np.interp(v_ctr + t_vm * v_half, kn_v, kn_u) + 0.28 * sc
    u_m0 = 2.88 * sc
    prox_arch = -0.24 * sc * (np.cos(0.5 * np.pi * TV_m) ** 1.45) * (1.0 - TM_m)
    # Organic rounded Gothic silhouette: rounds off both distal & proximal radial/ulnar box corners!
    dist_round = -0.40 * sc * (np.abs(TV_m) ** 3.2) * (TM_m ** 1.4)
    prox_round = 0.22 * sc * (np.abs(TV_m) ** 3.2) * ((1.0 - TM_m) ** 1.4)
    UU_mc = u_m0 + TM_m * (kn_arch_u[:, None] - u_m0) + prox_arch + dist_round + prox_round
    rad_flare = -0.32 * sc * (np.maximum(-TV_m, 0.0) ** 1.4) * (1.0 - 0.50 * TM_m)
    # Gentle hourglass waisting near wrist -> anatomical wrap across knuckles
    side_round_w = 1.0 - 0.07 * (TM_m ** 2) * (np.abs(TV_m) ** 2)
    VV_m = v_ctr + TV_m * hand_width_at_u(UU_mc) * side_round_w + rad_flare

    H_m_skin = _sample_hand_dorsal_z(h_pts, wrist, fwd, ulnar, dorsal, UU_mc, VV_m, default_h=1.55 * sc)
    # 5 liquid-smooth forged Gothic fan ribs fanning gently from wrist toward the knuckles (ZERO hard crease stripes!)
    v_env = smoothstep((TM_m - 0.10) / 0.16) * smoothstep((0.88 - TM_m) / 0.16)
    u_env = smoothstep((0.88 - np.abs(TV_m)) / 0.18)
    fan_spread = 0.84 + 0.20 * TM_m
    rib_centers = (-0.58, -0.29, 0.0, 0.29, 0.58)
    rib_heights = (0.095, 0.125, 0.165, 0.125, 0.095)
    m_flute = np.zeros_like(TV_m)
    for rc, rh in zip(rib_centers, rib_heights):
        m_flute = np.maximum(m_flute, rh * np.exp(-(((TV_m - rc * fan_spread) / 0.105) ** 2)))
    # Subtle smooth outer rolled border bead + continuous proximal spine keel (strictly clears Wrist Lame 2 center keel!)
    b_edge = np.maximum(smoothstep((np.abs(TV_m) - 0.86) / 0.10), smoothstep((0.12 - TM_m) / 0.08))
    m_border = 0.048 * sc * b_edge * (1.0 - 0.5 * smoothstep((TM_m - 0.86) / 0.14))
    prox_keel_m = 0.095 * sc * (0.65 * np.exp(-((TV_m / 0.28) ** 2)) + 0.35 * np.cos(0.5 * np.pi * TV_m)) * smoothstep((0.42 - TM_m) / 0.36)
    thick_m = 0.165 * sc
    H_m = H_m_skin + 0.285 * sc + thick_m + m_flute * v_env * u_env * sc + m_border + prox_keel_m + 0.08 * sc * np.exp(-(((TM_m - 0.90) / 0.16) ** 2))
    pts_m = wrist + UU_mc[..., None] * fwd + VV_m[..., None] * ulnar + H_m[..., None] * dorsal
    nrm_m = unit(dorsal + (0.48 * TV_m)[..., None] * ulnar + (0.14 * TM_m)[..., None] * fwd)
    uv_m = np.stack([(VV_m - v_ctr + 5.0) / 18.0, UU_mc / 18.0], axis=-1)
    builder.add_thick_grid_plate(
        pts_m, nrm_m, thick_m, uv_m, "AT_PlatinumSteel", w_hand,
        wrap_u=False, close_back=True, rim_mat="AT_AntiqueGold", rim_edges=("v0",), rim_radius=0.056 * sc,
        back_mat_name="AT_EbonyLeather", wall_mat_name="AT_BluedSteel",
    )

    # 2c. FLUSH-TAPERED 4-BOSS FORGED GOTHIC KNUCKLE GUARD (tapers smoothly to 0 at both sides -> ZERO open triangular tent!)
    Nu_k, Nv_k = 37, 9
    s_kn = np.linspace(0.0, 1.0, Nu_k)
    s_4 = (0.14, 0.38, 0.63, 0.87)  # Exact 4 anatomical knuckle peaks (NOT at 0.0 / 1.0 side ends!)
    ku_line = UU_mc[:, -2] + 0.06 * sc
    kv_line = VV_m[:, -2]
    kh_base = H_m[:, -2]
    boss_prof = np.zeros_like(s_kn)
    for sk_c in s_4:
        boss_prof = np.maximum(boss_prof, np.exp(-(((s_kn - sk_c) / 0.085) ** 2)))
    t_wk = np.linspace(-1.0, 1.0, Nv_k)
    SWK, TWK = np.meshgrid(s_kn, t_wk, indexing="ij")
    end_taper = np.sin(np.pi * SWK) ** 0.55  # Smoothly pinches to 0 at radial & ulnar ends!
    ku_g = ku_line[:, None] + TWK * (0.46 * sc * (0.45 + 0.55 * end_taper))
    kv_g = kv_line[:, None]
    crest_h = (np.cos(0.5 * np.pi * TWK) ** 1.30) * end_taper * (0.14 + 0.20 * boss_prof[:, None]) * sc
    kh_g = kh_base[:, None] + 0.02 * sc + crest_h
    pts_k = wrist + ku_g[..., None] * fwd + kv_g[..., None] * ulnar + kh_g[..., None] * dorsal
    nrm_k = unit(dorsal + (0.42 * TWK)[..., None] * fwd + (0.34 * (SWK * 2.0 - 1.0))[..., None] * ulnar)
    uv_k = np.stack([SWK * 0.85, (TWK + 1.0) * 0.22], axis=-1)
    builder.add_thick_grid_plate(
        pts_k, nrm_k, 0.125 * sc, uv_k, "AT_PlatinumSteel", w_hand,
        wrap_u=False, close_back=True,
        back_mat_name="AT_BluedSteel", wall_mat_name="AT_BluedSteel",
    )
    for sk_c in s_4:
        ki_boss = int(round(sk_c * (Nu_k - 1)))
        bp_k = pts_k[ki_boss, Nv_k // 2] + nrm_k[ki_boss, Nv_k // 2] * (0.010 * sc)
        builder.add_rivet(
            bp_k, nrm_k[ki_boss, Nv_k // 2],
            radius=0.175 * sc, height=0.100 * sc, mat_name="AT_AntiqueGold", weight_fn=w_hand,
        )

    # 3. ZERO-FLOAT, ZERO-POKE ANATOMICAL GOTHIC ARTICULATED FINGER & THUMB SCALES (v25 SURFACE-LOCKED SKINNING!)
    hand_skin_tree = cKDTree(h_pts)

    def _make_surface_locked_weight_fn(pts_out, nrm_out, thick_p, clr_p):
        """Transfer normal-filtered donor leather skin weights onto each plate grid node (i,j) so
        outer face, inner back face, thick walls & rivets share IDENTICAL skin weights with the
        exact leather surface underneath -> mathematically ZERO floating detachment & ZERO thickness shear
        even under M4 Unarmed Idle's 128.4-deg thumb_01 axial twist & 80-deg joint flexion!"""
        nu_p, nv_p = pts_out.shape[:2]
        p_skin = pts_out - nrm_out * (thick_p + clr_p[..., None] if np.ndim(clr_p) >= 2 else (thick_p + clr_p))
        k_q = min(20, len(h_pts))
        dists, nbrs = hand_skin_tree.query(p_skin.reshape(-1, 3), k=k_q)
        if k_q == 1:
            dists = dists[:, None]
            nbrs = nbrs[:, None]
        n_flat = nrm_out.reshape(-1, 3)
        sig_d = 0.48 * sc
        raw_grid = [[None] * nv_p for _ in range(nu_p)]
        for idx_f in range(nu_p * nv_p):
            i_g, j_g = divmod(idx_f, nv_p)
            nb = nbrs[idx_f]
            ds = dists[idx_f]
            dots = h_nrm[nb] @ n_flat[idx_f]
            w_ang = np.maximum(dots, 0.0) ** 2
            if float(w_ang.sum()) < 1e-4:
                w_ang = np.ones_like(dots)
            w_k = np.exp(-0.5 * (ds / sig_d) ** 2) * w_ang
            w_sum = float(w_k.sum())
            if w_sum < 1e-12:
                w_k = np.ones_like(w_k) / len(w_k)
            else:
                w_k = w_k / w_sum
            bw = {}
            for kk in range(k_q):
                wk = float(w_k[kk])
                if wk <= 1e-6:
                    continue
                for b_id, b_wt in h_w[int(nb[kk])]:
                    bw[int(b_id)] = bw.get(int(b_id), 0.0) + wk * float(b_wt)
            raw_grid[i_g][j_g] = bw

        # 1 gentle 3x3 smoothing pass along plate grid so metallic curvature stays clean without micro-jitter
        flat_w = []
        for i_g in range(nu_p):
            for j_g in range(nv_p):
                acc = {}
                for di, dj, wt_s in ((0, 0, 0.52), (-1, 0, 0.12), (1, 0, 0.12), (0, -1, 0.12), (0, 1, 0.12)):
                    ii = max(0, min(nu_p - 1, i_g + di))
                    jj = max(0, min(nv_p - 1, j_g + dj))
                    for b_id, b_wt in raw_grid[ii][jj].items():
                        acc[b_id] = acc.get(b_id, 0.0) + wt_s * b_wt
                flat_w.append(normalize_weights(list(acc.items()), max_bones=4))

        # Mid-surface KDTree ensures outer face P_out[i,j], back face P_in[i,j], walls & rivets hit exact same (i,j)!
        pts_mid = (pts_out - nrm_out * (0.5 * thick_p)).reshape(-1, 3)
        grid_tree = cKDTree(pts_mid)

        def w_fn(q):
            _, nn = grid_tree.query(np.asarray(q, dtype=np.float64))
            return [flat_w[int(k)] for k in np.atleast_1d(nn)]

        return w_fn

    def build_phalanx_lames(
        p0, p1, bone_idx, seg_r, d_loc, finger_bone_ids,
        n_lames=2, is_tip=False, is_thumb_base=False, is_thumb=False, is_mid=False, uv_seed=(0.0, 0.0),
    ):
        seg_vec = p1 - p0
        L_seg = float(np.linalg.norm(seg_vec))
        if L_seg < 0.42:
            return
        ax = seg_vec / L_seg
        d_loc = d_loc - ax * float(np.dot(d_loc, ax))
        if np.linalg.norm(d_loc) < 1e-4:
            d_loc = dorsal - ax * float(np.dot(dorsal, ax))
        d_loc = unit(d_loc)
        s_loc = unit(np.cross(ax, d_loc))

        cand_lists = [bone_vmap[b] for b in finger_bone_ids if b in bone_vmap]
        if cand_lists:
            cand_v = np.unique(np.concatenate(cand_lists))
            rel_f = h_pts[cand_v] - p0
        else:
            rel_f = h_pts - p0

        fa = rel_f @ ax
        fd = rel_f @ d_loc
        fs = rel_f @ s_loc
        fr = np.sqrt(fd * fd + fs * fs)
        fang = np.arctan2(fs, fd)

        # Strictly dorsal anatomical wrap arcs (ZERO palmar protrusion, tight curled-fist tuck!)
        if is_thumb_base:
            arc_half = 0.25 * np.pi   # +/-45 deg sleek dorsal-radial hinged thumb-base scales
            ang_pad = 0.14
            r_cap = 2.05 * sc
        elif is_thumb:
            arc_half = 0.32 * np.pi   # +/-57.6 deg sculpted thumb phalanx (clean joint corner tuck!)
            ang_pad = 0.20
            r_cap = 1.60 * sc
        elif is_mid:
            arc_half = 0.345 * np.pi  # +/-62.1 deg tight PIP/DIP joint tuck in 90-deg fist!
            ang_pad = 0.22
            r_cap = 1.50 * sc
        else:
            arc_half = 0.365 * np.pi  # +/-65.7 deg sculpted dorsal finger scale
            ang_pad = 0.22
            r_cap = 1.52 * sc

        valid = (fa >= -0.18 * L_seg) & (fa <= 1.18 * L_seg) & (fr < r_cap) & (np.abs(fang) < arc_half + ang_pad)
        ga, gang, gr = fa[valid], fang[valid], fr[valid]

        r_nom = seg_r
        if len(gr) > 8:
            r_nom = float(np.clip(np.percentile(gr, 86.0), seg_r * 0.76, r_cap * 0.90))

        thick_f = (0.115 if is_thumb_base else 0.095) * sc
        for li in range(n_lames):
            if is_thumb_base and n_lames == 1:
                t0, t1 = 0.08, 0.94
            elif is_thumb_base:
                # 2 overlapping hinged Gothic thumb-root scales (18% overlap -> conforms cleanly through 128-deg twist!)
                t0 = 0.06 + (li / n_lames) * 0.78 - (0.08 if li > 0 else 0.0)
                t1 = 0.06 + ((li + 1) / n_lames) * 0.86 + (0.06 if li < n_lames - 1 else 0.04)
            elif is_tip and n_lames == 1:
                t0, t1 = 0.04, 0.96
            else:
                # Tight 16% shingle overlap between adjacent scales -> continuous articulated plate, zero boxy gap!
                t0 = 0.02 + (li / n_lames) * 0.83 - (0.07 if li > 0 else 0.0)
                t1 = 0.02 + ((li + 1) / n_lames) * 0.88 + (0.07 if li < n_lames - 1 else 0.04)

            Nu_f, Nv_f = 19, 7
            a_f = np.linspace(-arc_half, arc_half, Nu_f)
            t_local = np.linspace(0.0, 1.0, Nv_f)
            AF, TL = np.meshgrid(a_f, t_local, indexing="ij")
            a_norm = AF / max(arc_half, 1e-4)

            seg_span = (t1 - t0) * L_seg
            arch_distal = (0.17 if not is_tip else 0.12) * seg_span * (np.cos(a_norm * (0.5 * np.pi)) - 0.30)
            # Round proximal corners smoothly inward on joint-facing Lame 0 so 80-deg bent joints NEVER flare side ears,
            # while keeping distal Lame 1 full-coverage so zero triangular corner notch appears at the thumb tip!
            prox_k = (0.14 if (li == 0 and (is_thumb or is_mid)) else 0.08)
            arch_prox = prox_k * seg_span * (0.32 - np.cos(a_norm * (0.5 * np.pi)))
            SF = (t0 * L_seg + arch_prox) * (1.0 - TL) + (t1 * L_seg + arch_distal) * TL

            if len(gr) >= 6:
                sig_s = max(0.45 * sc, 0.22 * L_seg)
                sig_a = 0.22 if is_thumb_base else 0.30
                ds2 = ((SF[..., None] - ga[None, None, :]) / sig_s) ** 2
                da2 = ((AF[..., None] - gang[None, None, :]) / sig_a) ** 2
                wg = np.exp(-0.5 * (ds2 + da2))
                beta = 5.5
                rmax = float(np.max(gr))
                w_exp = wg * np.exp(beta * (gr[None, None, :] - rmax))
                w_sum = np.sum(wg, axis=-1)
                e_sum = np.sum(w_exp, axis=-1)
                r_skin = np.where(
                    w_sum > 1e-5,
                    rmax + np.log(np.maximum(e_sum, 1e-30) / np.maximum(w_sum, 1e-30)) / beta,
                    r_nom,
                )
                near_a = 0.16 if is_thumb_base else 0.22
                near_m = (np.abs(SF[..., None] - ga[None, None, :]) < 0.42 * sc) & (np.abs(AF[..., None] - gang[None, None, :]) < near_a)
                r_hard = np.where(np.any(near_m, axis=-1), np.max(np.where(near_m, gr[None, None, :], -1.0), axis=-1), r_skin)
                r_env = np.maximum(r_skin, r_hard)
                for _ in range(2):
                    g0 = np.pad(r_env, 1, mode="edge")
                    sm = (
                        0.36 * g0[1:-1, 1:-1]
                        + 0.12 * (g0[:-2, 1:-1] + g0[2:, 1:-1] + g0[1:-1, :-2] + g0[1:-1, 2:])
                        + 0.04 * (g0[:-2, :-2] + g0[:-2, 2:] + g0[2:, :-2] + g0[2:, 2:])
                    )
                    r_env = np.maximum(sm, r_hard)
            else:
                r_env = np.full_like(AF, r_nom)

            # Snug custom-forged clearance (extra margin on thumb survives 128-deg LBS radial twist with ZERO poke!)
            clr_in = ((0.125 if is_thumb_base else (0.110 if is_thumb else 0.095)) + 0.032 * li + 0.018 * TL) * sc
            tip_taper = (1.0 - 0.22 * smoothstep((TL - 0.55) / 0.45)) if is_tip else np.ones_like(TL)
            ridge_f = 0.068 * sc * (0.68 * np.exp(-((a_norm / 0.30) ** 2)) + 0.32 * np.cos(0.5 * np.pi * a_norm)) * (1.0 - 0.45 * (1.0 - tip_taper))
            skirt_tuck = -0.020 * sc * (np.abs(a_norm) ** 3)
            rr = r_env * tip_taper + clr_in + thick_f + ridge_f + skirt_tuck
            nrm_f = unit(np.cos(AF)[..., None] * d_loc + np.sin(AF)[..., None] * s_loc)
            pts_f = p0 + SF[..., None] * ax + rr[..., None] * nrm_f

            # Compute exact surface-locked donor glove skinning weights for this scale!
            w_scale = _make_surface_locked_weight_fn(pts_f, nrm_f, thick_f, clr_in)

            uv_f = np.stack([
                (AF * np.maximum(rr, 0.80)) / 18.0 + uv_seed[0],
                SF / 18.0 + uv_seed[1] + 0.07 * li,
            ], axis=-1)
            # Clean smooth forged AT_PlatinumSteel outer face + dark AT_BluedSteel thick walls (NO hard vertex crease!)
            builder.add_thick_grid_plate(
                pts_f, nrm_f, thick_f, uv_f, "AT_PlatinumSteel", w_scale,
                wrap_u=False, close_back=True,
                back_mat_name="AT_EbonyLeather", wall_mat_name="AT_BluedSteel",
            )
            if (not is_tip) and li == 0:
                for side_i in (2, Nu_f - 3):
                    builder.add_rivet(
                        pts_f[side_i, 2] + nrm_f[side_i, 2] * (0.008 * sc), nrm_f[side_i, 2],
                        radius=0.058 * sc, height=0.035 * sc, mat_name="AT_AntiqueGold", weight_fn=w_scale,
                    )

    # 3a. Four Main Fingers (Parallel-transported + CG_Knit-verified exact dorsal per phalanx!)
    for fi, (fn, r1, r2, r3) in enumerate((
        ("index",  0.88, 0.78, 0.68),
        ("middle", 0.92, 0.82, 0.70),
        ("ring",   0.86, 0.76, 0.66),
        ("pinky",  0.74, 0.66, 0.58),
    )):
        b1, b2, b3 = bmap[f"{fn}_01_{side}"], bmap[f"{fn}_02_{side}"], bmap[f"{fn}_03_{side}"]
        f_ids = (b1["index"], b2["index"], b3["index"])
        p1, p2, p3 = [np.asarray(b["position"], dtype=np.float64) for b in (b1, b2, b3)]
        p4 = p3 + unit(p3 - p2) * (float(np.linalg.norm(p3 - p2)) * 0.84)
        ax1, ax2, ax3 = unit(p2 - p1), unit(p3 - p2), unit(p4 - p3)
        d1 = _resolve_phalanx_dorsal(fwd, ax1, dorsal, b1["index"], h_pts, bone_vmap, knit_mask, suede_mask, dorsal)
        d2 = _resolve_phalanx_dorsal(ax1, ax2, d1, b2["index"], h_pts, bone_vmap, knit_mask, suede_mask, d1)
        d3 = _resolve_phalanx_dorsal(ax2, ax3, d2, b3["index"], h_pts, bone_vmap, knit_mask, suede_mask, d2)
        build_phalanx_lames(p1, p2, b1["index"], r1 * sc, d1, f_ids, n_lames=2, is_tip=False, uv_seed=(0.19 * fi, 0.11))
        build_phalanx_lames(p2, p3, b2["index"], r2 * sc, d2, f_ids, n_lames=2, is_tip=False, is_mid=True, uv_seed=(0.19 * fi + 0.07, 0.27))
        build_phalanx_lames(p3, p4, b3["index"], r3 * sc, d3, f_ids, n_lames=1, is_tip=True, uv_seed=(0.19 * fi + 0.13, 0.43))

    # 3b. Thumb: Unified Dorsal-Radial Spine + 2 Hinged Thumb-Base Scales + Surface-Locked Skinning (ZERO 128-deg twist float!)
    tb1, tb2, tb3 = bmap[f"thumb_01_{side}"], bmap[f"thumb_02_{side}"], bmap[f"thumb_03_{side}"]
    tb_ids = (tb1["index"], tb2["index"], tb3["index"])
    tp1, tp2, tp3 = [np.asarray(b["position"], dtype=np.float64) for b in (tb1, tb2, tb3)]
    tp4 = tp3 + unit(tp3 - tp2) * (float(np.linalg.norm(tp3 - tp2)) * 0.84)
    tax1, tax2, tax3 = unit(tp2 - tp1), unit(tp3 - tp2), unit(tp4 - tp3)
    # True medieval hinged thumb spine sits on the DORSAL-RADIAL back (0.88*dorsal - 0.48*ulnar),
    # flowing seamlessly from the metacarpal plate over thumb_01 -> thumb_02 -> thumb_03!
    t_seed_d = unit(dorsal * 0.88 - ulnar * 0.48)
    td1 = _parallel_transport(fwd, tax1, t_seed_d)
    # Verify td1 genuinely faces dorsal (+dorsal > 0.35), never flipped down into the palm!
    if float(np.dot(td1, dorsal)) < 0.25:
        td1 = unit(t_seed_d - tax1 * float(np.dot(t_seed_d, tax1)))
    td2 = _parallel_transport(tax1, tax2, td1)
    td3 = _parallel_transport(tax2, tax3, td2)
    # 2 articulated hinged thumb-base scales + 2 articulated mid scales + 1 domed nail cap!
    build_phalanx_lames(tp1, tp2, tb1["index"], 1.12 * sc, td1, tb_ids, n_lames=2, is_tip=False, is_thumb_base=True, is_thumb=True, uv_seed=(0.17, 0.61))
    build_phalanx_lames(tp2, tp3, tb2["index"], 0.94 * sc, td2, tb_ids, n_lames=2, is_tip=False, is_thumb=True, uv_seed=(0.31, 0.73))
    build_phalanx_lames(tp3, tp4, tb3["index"], 0.80 * sc, td3, tb_ids, n_lames=1, is_tip=True, is_thumb=True, uv_seed=(0.47, 0.85))


def _split_mesh_by_wedge_uv(pts, tris, nrms, weights, wedge_uv, uv_scale=0.26):
    out_pts, out_nrm, out_uv, out_w = [], [], [], []
    out_tris = np.empty_like(tris)
    vcache = {}
    for ti in range(len(tris)):
        for ci in range(3):
            vi = int(tris[ti, ci])
            u = float(wedge_uv[ti, ci, 0]) * uv_scale
            v = float(wedge_uv[ti, ci, 1]) * uv_scale
            key = (vi, int(round(u * 10000.0)), int(round(v * 10000.0)))
            ni = vcache.get(key)
            if ni is None:
                ni = len(out_pts)
                vcache[key] = ni
                out_pts.append(pts[vi])
                out_nrm.append(nrms[vi])
                out_uv.append((u, v))
                out_w.append(weights[vi])
            out_tris[ti, ci] = ni
    return np.asarray(out_pts, dtype=np.float64), out_tris, np.asarray(out_nrm, dtype=np.float64), np.asarray(out_uv, dtype=np.float64), out_w


def author_gauntlet_rig(rig_name):
    donor = json.loads((GLOVE_IN_DIR / f"gloves_{rig_name}.json").read_bytes())
    pts = np.asarray(donor["positions"], dtype=np.float64)
    tris = np.asarray(donor["triangles"], dtype=np.int32)
    tms = np.asarray(donor["triangle_materials"], dtype=np.int32)
    weights = donor["weights"]
    bones = donor["bones"]
    bnames = [b["name"] for b in bones]
    bmap = {b["name"]: b for b in bones}

    keep_slots = {i for i, n in enumerate(donor["material_slots"]) if n in ("CG_Knit", "CG_Suede", "CG_Stretch")}
    keep_t = np.array([int(m) in keep_slots for m in tms], dtype=bool)
    base_tris = tris[keep_t]
    used_v = np.unique(base_tris)
    v_remap = np.full(len(pts), -1, dtype=np.int32)
    v_remap[used_v] = np.arange(len(used_v), dtype=np.int32)
    b_pts = pts[used_v].copy()
    b_tris = v_remap[base_tris]
    b_w = [weights[int(i)] for i in used_v]
    b_nrm = compute_vertex_normals(b_pts, b_tris)
    # Weld/average vertex normals across spatially coincident donor material-patch seams (CG_Knit/CG_Suede/CG_Stretch)
    # so the unified AT_EbonyLeather glove shades silky-smooth with ZERO zig-zag UV/material seam creases!
    q_keys = np.round(b_pts * 200.0).astype(np.int64)
    nrm_acc = {}
    for vi_n in range(len(b_pts)):
        k_n = (int(q_keys[vi_n, 0]), int(q_keys[vi_n, 1]), int(q_keys[vi_n, 2]))
        if k_n in nrm_acc:
            nrm_acc[k_n] += b_nrm[vi_n]
        else:
            nrm_acc[k_n] = b_nrm[vi_n].copy()
    for k_n, nv_n in nrm_acc.items():
        ln_n = float(np.linalg.norm(nv_n))
        nrm_acc[k_n] = nv_n / ln_n if ln_n > 1e-12 else nv_n
    for vi_n in range(len(b_pts)):
        k_n = (int(q_keys[vi_n, 0]), int(q_keys[vi_n, 1]), int(q_keys[vi_n, 2]))
        b_nrm[vi_n] = nrm_acc[k_n]
    b_sides = dominant_side_per_vertex(b_w, bnames)

    all_sides = dominant_side_per_vertex(weights, bnames)
    knit_idx = donor["material_slots"].index("CG_Knit") if "CG_Knit" in donor["material_slots"] else -1
    suede_idx = donor["material_slots"].index("CG_Suede") if "CG_Suede" in donor["material_slots"] else -1
    knit_v = np.unique(tris[tms == knit_idx]) if knit_idx >= 0 else np.array([], dtype=np.int32)
    suede_v = np.unique(tris[tms == suede_idx]) if suede_idx >= 0 else np.array([], dtype=np.int32)
    # Build per-vertex dorsal (CG_Knit) & palmar (CG_Suede) boolean masks on remapped b_pts for exact phalanx orientation!
    b_is_knit = np.zeros(len(b_pts), dtype=bool)
    b_is_suede = np.zeros(len(b_pts), dtype=bool)
    if len(knit_v):
        rk = v_remap[knit_v]
        b_is_knit[rk[rk >= 0]] = True
    if len(suede_v):
        rs = v_remap[suede_v]
        b_is_suede[rs[rs >= 0]] = True

    active_sides = [s for s in ("l", "r") if int((b_sides == s).sum()) > 200]
    side_dhints = {}
    for side in active_sides:
        kv = knit_v[all_sides[knit_v] == side] if len(knit_v) else np.array([], dtype=np.int32)
        sv = suede_v[all_sides[suede_v] == side] if len(suede_v) else np.array([], dtype=np.int32)
        side_dhints[side] = (pts[kv].mean(axis=0) - pts[sv].mean(axis=0)) if (len(kv) > 20 and len(sv) > 20) else None

    builder = ArmorBuilder()
    donor_uv = np.asarray(donor["uv"], dtype=np.float64) if "uv" in donor else None
    if donor_uv is not None and donor_uv.ndim == 3 and len(donor_uv) == len(tris):
        # Fine calfskin scale (0.62 vs old 0.26 -> crisp sub-mm European pebble leather, ZERO crocodile scales!)
        g_pts, g_tris, g_nrm, g_uv, g_w = _split_mesh_by_wedge_uv(b_pts, b_tris, b_nrm, b_w, donor_uv[keep_t], uv_scale=0.62)
        builder.add_mesh(g_pts, g_tris, g_uv, "AT_EbonyLeather", g_w, normals=g_nrm, smooth=True)
    else:
        b_uv = np.zeros((len(b_pts), 2), dtype=np.float64)
        for side in active_sides:
            mask = b_sides == side
            hf_uv = _hand_frame_for_side(b_pts[mask], b_nrm[mask], np.ones(int(mask.sum()), dtype=bool), bmap, side, dorsal_hint=side_dhints[side])
            rel_uv = b_pts[mask] - hf_uv["wrist"]
            b_uv[mask, 0] = (rel_uv @ hf_uv["ulnar"]) / 7.0
            b_uv[mask, 1] = (rel_uv @ hf_uv["fwd"]) / 7.0
        builder.add_mesh(b_pts, b_tris, b_uv, "AT_EbonyLeather", b_w, normals=b_nrm, smooth=True)

    for side in active_sides:
        mask = b_sides == side
        idxs = np.nonzero(mask)[0]
        _build_gauntlet_for_side(
            builder, b_pts[mask], b_nrm[mask], [b_w[int(i)] for i in idxs], bmap, side,
            dorsal_hint=side_dhints[side], knit_mask=b_is_knit[mask], suede_mask=b_is_suede[mask],
        )

    out_mesh = builder.build(
        bones=bones,
        skeleton=donor["skeleton"],
        source_tag=f"ArcaneTemplarSet20261202/Gauntlets/{rig_name}",
        extra={"rig": rig_name, "active_sides": active_sides},
    )
    save_json(GLOVE_OUT_DIR / f"gauntlets_{rig_name}.json.gz", out_mesh, gz=True)
    return rig_name, len(out_mesh["positions"]), len(out_mesh["triangles"]), out_mesh["material_slots"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rigs", nargs="*", default=None)
    ap.add_argument("--only", choices=("all", "sleeves", "gauntlets"), default="all")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    all_sleeves = sorted(p.stem.removesuffix(".json") for p in SLEEVE_IN_DIR.glob("*.json.gz"))
    all_gloves = sorted(p.stem.removeprefix("gloves_") for p in GLOVE_IN_DIR.glob("gloves_*.json"))
    if args.rigs:
        sel = set(args.rigs)
        all_sleeves = [r for r in all_sleeves if r in sel]
        all_gloves = [r for r in all_gloves if r in sel]

    if args.only in ("all", "sleeves") and all_sleeves:
        print(f"Authoring {len(all_sleeves)} 1P Arcane-Templar Sleeve rigs...", flush=True)
        with ProcessPoolExecutor(max_workers=min(args.workers, len(all_sleeves))) as ex:
            for rig, nv, nt, slots in ex.map(author_1p_sleeve_rig, all_sleeves):
                print(f"  AT_SLEEVE   {rig:12s}: verts={nv:6d} tris={nt:6d} slots={slots}", flush=True)

    if args.only in ("all", "gauntlets") and all_gloves:
        print(f"Authoring {len(all_gloves)} 1P/3P Arcane-Templar Gauntlet rigs...", flush=True)
        with ProcessPoolExecutor(max_workers=min(args.workers, len(all_gloves))) as ex:
            for rig, nv, nt, slots in ex.map(author_gauntlet_rig, all_gloves):
                print(f"  AT_GAUNTLET {rig:12s}: verts={nv:6d} tris={nt:6d} slots={slots}", flush=True)


if __name__ == "__main__":
    main()
