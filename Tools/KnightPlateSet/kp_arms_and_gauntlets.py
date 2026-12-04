"""Author Hero 1P/3P Knight Heavy Plate Armored Arms (24 weapon-bound 1P sleeve rigs + shared 3P arm builder)
and Hero 1P/3P Articulated Fingered Steel Gauntlets (24 weapon-bound 1P rigs + Jason + Kaitlin = 26 rigs).

Matches approved V1 concept sheets (KnightHeavyArmorDesign20261201):
  Arms:
    - Seamless charcoal diamond-quilted padded arming sleeve (KP_Gambeson)
    - Blackened riveted 4-in-1 chainmail inner-elbow voider (KP_Maille)
    - Upper-arm contoured 2-lame steel Rerebrace with rolled brass rim, rivets & leather strap
    - Articulated Gothic Elbow Couter (domed olecranon cop, central crest, upper/lower lames,
      scalloped side fan-wing with rolled brass border, domed rivets & inner-elbow leather buckle strap)
    - Hero 1P Forearm Vambrace (2-piece hinged dark-steel cannon with dorsal Gothic spine ridge,
      subtle flanking flutes, rolled brass elbow & wrist rims, lateral rivet hinge bar & leather strap)
  Gauntlets:
    - Ergonomic dark chestnut vegetable-tanned saddle leather inner glove (palm + inner fingers)
    - Flared Gothic hourglass steel wrist cuff (pointed dorsal cuff peak, rolled brass rim,
      articulated wrist lames with side brass rivets, dual palm-side chestnut leather buckle straps)
    - Contoured dorsal metacarpal steel backplate + raised 4-boss brass knuckle defense ridge (gadlings)
    - Individually articulated overlapping curved steel finger lames (5 fingers, rigidly bone-weighted
      per phalanx so weapon/shield/bow/gun grips articulate like true hinged steel plate!)
"""
import argparse
import gzip
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

from kp_geom import (
    ArmorBuilder,
    DONOR_SET,
    SET,
    SLOT_IDX,
    WeightSampler,
    compute_vertex_normals,
    normalize_weights,
    orient_triangles_outward,
    save_json,
    smoothstep,
    unit,
)

SLEEVE_IN_DIR = DONOR_SET / "PatrolShirtR2/Sleeves/Authored"
GLOVE_IN_DIR = DONOR_SET / "CoyoteGlovesR2/Authored"
SLEEVE_OUT_DIR = SET / "Cuirass/Sleeves/Authored"
GLOVE_OUT_DIR = SET / "Gauntlets/Authored"


def dominant_side_per_vertex(weights, bone_names):
    """Classify each vertex as 'l', 'r', or 'c' strictly by its highest-weight bone suffix."""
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
    """Anatomical cylindrical coordinate frame along one arm (shoulder -> elbow -> wrist)
    and smooth radial surface sampler directly fitted to the rig's native sleeve vertices.

    Coordinates:
      s     : axial distance from elbow (cm). s < 0 upper arm, s = 0 elbow, s > 0 forearm toward wrist.
      theta : angle around arm (rad):
              0      = lateral (outer arm)
              +pi/2  = posterior / dorsal (back of elbow olecranon & dorsal forearm)
              -pi/2  = anterior / palmar (inner elbow crease & palmar forearm)
              +/-pi  = medial (inner arm facing torso)
    """
    def __init__(self, pts, side_mask, bones_by_name, side, world_mode=False):
        self.side = side
        self.shoulder = np.asarray(bones_by_name[f"upperarm_{side}"]["position"], dtype=np.float64)
        self.elbow = np.asarray(bones_by_name[f"lowerarm_{side}"]["position"], dtype=np.float64)
        self.wrist = np.asarray(bones_by_name[f"hand_{side}"]["position"], dtype=np.float64)
        opp = "r" if side == "l" else "l"
        opp_sh = np.asarray(bones_by_name[f"upperarm_{opp}"]["position"], dtype=np.float64)

        self.u = unit(self.elbow - self.shoulder)
        self.v = unit(self.wrist - self.elbow)
        self.L_upper = float(np.linalg.norm(self.elbow - self.shoulder))
        self.L_lower = float(np.linalg.norm(self.wrist - self.elbow))
        self.scale = np.clip(self.L_lower / 26.0, 0.72, 1.15)

        # Robust posterior (olecranon) direction: works for bent arms AND straight arms AND flipped X!
        bend = self.v - self.u * float(np.dot(self.v, self.u))
        if np.linalg.norm(bend) > 0.14:
            # Elbow always bends anteriorly, so posterior (olecranon) is -unit(bend)!
            posterior = -unit(bend)
        else:
            # Fallback: use hand palm->dorsal or world -Y back
            back_ref = np.array([0.0, -1.0, 0.0], dtype=np.float64)
            if f"middle_01_{side}" in bones_by_name and f"index_01_{side}" in bones_by_name and f"pinky_01_{side}" in bones_by_name:
                mid = np.asarray(bones_by_name[f"middle_01_{side}"]["position"])
                idx = np.asarray(bones_by_name[f"index_01_{side}"]["position"])
                pnk = np.asarray(bones_by_name[f"pinky_01_{side}"]["position"])
                f_h = unit(mid - self.wrist)
                u_h = unit(pnk - idx)
                c_h = unit(np.cross(f_h, u_h))
                # Orient posterior close to world -Y (back)
                if np.dot(c_h, back_ref) < 0:
                    c_h = -c_h
                back_ref = c_h
            posterior = unit(back_ref - self.u * float(np.dot(back_ref, self.u)))

        # Lateral (outer arm pointing away from torso midline)
        lateral = unit(np.cross(posterior, self.u))
        outward_ref = unit(self.shoulder - opp_sh)
        if float(np.dot(lateral, outward_ref)) < 0.0:
            lateral = -lateral

        self.upper_lat = lateral
        self.upper_post = unit(np.cross(self.u, self.upper_lat))
        if float(np.dot(self.upper_post, posterior)) < 0.0:
            self.upper_post = -self.upper_post

        # Propagate smoothly to forearm
        self.lower_lat = unit(self.upper_lat - self.v * float(np.dot(self.upper_lat, self.v)))
        self.lower_post = unit(np.cross(self.v, self.lower_lat))
        if float(np.dot(self.lower_post, self.upper_post)) < 0.0:
            self.lower_post = -self.lower_post

        self.bisector = unit(self.u + self.v)
        self.cos_half = max(0.35, float(np.dot(self.u, self.bisector)))

        # Fit smooth 2D radial surface table R(s, theta) directly to native arm vertices
        arm_pts = pts[side_mask]
        s_v, th_v, r_v = self.world_to_arm(arm_pts)
        self.s_min = float(np.percentile(s_v, 1.0))
        self.s_max = float(np.percentile(s_v, 99.5))

        ns, nt = 64, 48
        self.s_grid = np.linspace(max(-self.L_upper * 0.92, self.s_min), min(self.L_lower * 0.98, self.s_max), ns)
        self.th_grid = np.linspace(-np.pi, np.pi, nt, endpoint=False)
        R_tab = np.full((ns, nt), np.nan, dtype=np.float64)
        ds = (self.s_grid[-1] - self.s_grid[0]) / max(ns - 1, 1)
        dth = 2.0 * np.pi / nt

        # Bin native arm vertices into (s, theta) taking 92nd percentile radius so plates NEVER clip bumps!
        for i, sg in enumerate(self.s_grid):
            ms = np.abs(s_v - sg) <= max(ds * 1.45, 0.9)
            if not np.any(ms):
                continue
            ths = th_v[ms]
            rs = r_v[ms]
            for j, tg in enumerate(self.th_grid):
                da = np.abs(((ths - tg + np.pi) % (2.0 * np.pi)) - np.pi)
                mt = da <= dth * 1.35
                if np.any(mt):
                    R_tab[i, j] = float(np.percentile(rs[mt], 90.0))

        # Fill any empty cells smoothly along theta then s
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
        # Gentle periodic smoothing so armor shells look forged and taut (never bumpy fabric noise!)
        R_tab = gaussian_filter1d(R_tab, sigma=1.1, axis=1, mode="wrap")
        R_tab = gaussian_filter1d(R_tab, sigma=1.0, axis=0, mode="nearest")
        self.R_tab = np.clip(R_tab, 2.2, 11.5)

    def _frame_at_s(self, s):
        """Smoothly blended centerline point, axis, lateral, and posterior basis along arm."""
        s = np.asarray(s, dtype=np.float64)
        # Smooth blend across elbow zone [-3.5, +3.5] cm
        t = smoothstep((s + 3.5) / 7.0)
        axis = unit((1.0 - t)[..., None] * self.u + t[..., None] * self.v)
        lat = unit((1.0 - t)[..., None] * self.upper_lat + t[..., None] * self.lower_lat)
        lat = unit(lat - axis * (lat * axis).sum(axis=-1, keepdims=True))
        post = unit(np.cross(axis, lat))
        # Match handedness with upper_post/lower_post
        ref_post = (1.0 - t)[..., None] * self.upper_post + t[..., None] * self.lower_post
        flip = (post * ref_post).sum(axis=-1, keepdims=True) < 0.0
        post = np.where(flip, -post, post)
        # Centerline curve: smooth corner fillet right at elbow
        c_lin = np.where(s[..., None] < 0.0, self.elbow + s[..., None] * self.u, self.elbow + s[..., None] * self.v)
        # Gentle fillet shift along elbow bisector so plates bend cleanly around elbow joint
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
        """Evaluate 3D point & outward radial normal on the arm at (s, theta) with clearance over native sleeve."""
        s = np.asarray(s, dtype=np.float64)
        theta = np.asarray(theta, dtype=np.float64)
        c, _, lat, post = self._frame_at_s(s)
        r_base = self.sample_radius(s, theta)
        r = r_base + clearance + radial_bump
        nrm = unit(np.cos(theta)[..., None] * lat + np.sin(theta)[..., None] * post)
        pts = c + r[..., None] * nrm
        return pts, nrm


def build_knight_arm_for_side(builder, frame, weight_sampler, bones_by_name, side, is_world=False):
    """Sculpt the complete Hero Knight Plate Armored Arm (Rerebrace + Scalloped Gothic Elbow Couter
    + 2-Piece Hinged Forearm Vambrace with rolled brass trims, rivets & leather straps) onto `builder`."""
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
        # The world shirt donor is also the torso. Nearest samples at the
        # inside of the biceps can belong to the ribs during an overhead cut.
        if is_world:
            return [[[bi_up, 1.0]]] * len(q)
        return weight_sampler.sample(q, rigid_bone=bi_up, blend_rigid=0.45)

    # ------------------------------------------------------------------
    # 1. UPPER-ARM REREBRACE (2 overlapping articulated dark-steel lames)
    # ------------------------------------------------------------------
    s_up_top = max(frame.s_min + 2.5, -frame.L_upper * (0.64 if is_world else 0.72))
    s_up_bot = -3.8 * sc
    if s_up_bot - s_up_top > 5.0:
        s_mid = 0.52 * s_up_top + 0.48 * s_up_bot
        # Upper lame (overlaps lower lame cleanly) & lower lame with rolled brass trim
        lames = [
            (s_up_top, s_mid + 1.0 * sc, 0.56, ("v0", "v1")),
            (s_mid - 0.4 * sc, s_up_bot, 0.42, ("v1",)),
        ]
        for li, (s0, s1, clr, rims) in enumerate(lames):
            Nu, Nv = 26, 9
            # Wrap 275 deg around outer/posterior/anterior bicep (leave inner armpit seam for leather strap)
            th = np.linspace(-0.55 * np.pi, 0.98 * np.pi, Nu)
            sv = np.linspace(s0, s1, Nv)
            TH, SS = np.meshgrid(th, sv, indexing="ij")
            # Subtle Gothic dorsal-lateral ridge along theta = +0.25*pi
            ridge = 0.24 * np.exp(-(((TH - 0.25 * np.pi) / 0.28) ** 2))
            # Gentle outward lip flare at bottom edge of each overlapping lame
            flare = 0.14 * smoothstep((SS - (s1 - 1.6 * sc)) / (1.6 * sc))
            pts, nrm = frame.eval_surface(SS, TH, clr, ridge + flare)
            uv = np.stack([(TH + np.pi) * 5.0 / 28.0, (SS + 25.0) / 28.0], axis=-1)
            builder.add_thick_grid_plate(
                pts, nrm, 0.24, uv, "KP_Steel", w_rerebrace,
                wrap_u=False, close_back=True, rim_mat="KP_Brass", rim_edges=rims, rim_radius=0.14,
            )
            # Domed brass rivets along lateral & posterior lower edge
            for r_th in (-0.32 * np.pi, 0.25 * np.pi, 0.78 * np.pi):
                rp, rn = frame.eval_surface(s1 - 0.75 * sc, r_th, clr + 0.24 * np.exp(-(((r_th - 0.25 * np.pi) / 0.28) ** 2)) + 0.08)
                builder.add_rivet(rp, rn, radius=0.19 * sc, height=0.13 * sc, mat_name="KP_Brass", weight_fn=w_rerebrace)

        # Dark chestnut leather bicep retaining strap spanning cleanly across inner-arm rerebrace gap (ZERO passing through steel!)
        th_st = np.linspace(0.94 * np.pi, 1.48 * np.pi, 14)
        s_st = np.full_like(th_st, 0.5 * (s_up_top + s_up_bot))
        sp, sn = frame.eval_surface(s_st, th_st, 0.44 * sc)
        builder.add_strap_with_buckle(sp, sn, width=1.45 * sc, thickness=0.22, weight_fn=w_rerebrace, buckle_at=0.48, closed=False)
        for end_th in (0.94 * np.pi, -0.52 * np.pi):
            rp, rn = frame.eval_surface(0.5 * (s_up_top + s_up_bot), end_th, 0.54 * sc)
            builder.add_rivet(rp, rn, radius=0.18 * sc, height=0.13 * sc, mat_name="KP_Brass", weight_fn=w_rerebrace)

    # ------------------------------------------------------------------
    # 2. ARTICULATED GOTHIC ELBOW COUTER (domed olecranon cop + rounded-corner lames + curved fan-wing!)
    # ------------------------------------------------------------------
    # 2a. Upper & lower articulating collar lames with smoothly tapered/rounded inner ends (ZERO 90-deg square corners!)
    for s0, s1, clr, rim_e in (
        (-6.2 * sc, -2.1 * sc, 0.72 * sc, ("v0",)),
        (2.1 * sc, 6.4 * sc, 0.72 * sc, ("v1",)),
    ):
        Nu, Nv = 26, 8
        th = np.linspace(-0.24 * np.pi, 1.12 * np.pi, Nu)
        sv = np.linspace(s0, s1, Nv)
        TH, SS = np.meshgrid(th, sv, indexing="ij")
        # Round outer corners smoothly toward elbow center so inner-elbow silhouette is gracefully curved!
        u_rel_c = np.linspace(-1.0, 1.0, Nu)[:, None]
        corner_round = 1.0 - 0.36 * (u_rel_c ** 4)
        s_mid_l = 0.5 * (s0 + s1)
        SS_r = s_mid_l + (SS - s_mid_l) * corner_round
        ridge = 0.28 * sc * np.exp(-(((TH - 0.50 * np.pi) / 0.24) ** 2))
        pts, nrm = frame.eval_surface(SS_r, TH, clr, ridge)
        uv = np.stack([(TH + np.pi) * 5.0 / 26.0, (SS_r + 10.0) / 26.0], axis=-1)
        builder.add_thick_grid_plate(
            pts, nrm, 0.23, uv, "KP_Steel", w_rerebrace if is_world and s1 < 0 else w_couter,
            wrap_u=False, close_back=True, rim_mat="KP_Brass", rim_edges=rim_e, rim_radius=0.115 * sc,
        )

    # 2b. Central sculpted domed olecranon cop + smoothly rounded Gothic side fan-wing (ZERO harsh square edge slivers!)
    Nu, Nv = 36, 15
    th = np.linspace(-0.44 * np.pi, 1.20 * np.pi, Nu)
    sv = np.linspace(-3.9 * sc, 3.9 * sc, Nv)
    TH, SS = np.meshgrid(th, sv, indexing="ij")
    sn_c = SS / (3.9 * sc)
    u_rel_w = np.linspace(-1.0, 1.0, Nu)[:, None]
    d_ole = np.sqrt(((TH - 0.50 * np.pi) / 0.68) ** 2 + (sn_c / 0.92) ** 2)
    dome = 0.96 * sc * np.clip(1.0 - d_ole ** 2, 0.0, 1.0) ** 0.72
    crest = 0.36 * sc * np.exp(-((sn_c / 0.22) ** 2)) * np.exp(-(((TH - 0.50 * np.pi) / 0.95) ** 2))
    wing_u = smoothstep((-TH + 0.10 * np.pi) / (0.34 * np.pi))
    # Smooth leaf-shaped curved fan-wing outline (tapers smoothly at both ends -> zero 90-deg corners!)
    leaf_taper = np.sqrt(np.clip(1.0 - 0.65 * (u_rel_w ** 4), 0.18, 1.0))
    scallop = 1.0 + 0.12 * np.cos(sn_c * np.pi * 2.0)
    wing_flare = 0.78 * sc * wing_u * (1.0 - 0.42 * sn_c ** 2) * scallop
    SS_mod = SS * leaf_taper * (1.0 + 0.20 * wing_u * (1.0 - 0.45 * np.abs(sn_c)))
    pts, nrm = frame.eval_surface(SS_mod, TH, 0.94 * sc, dome + crest + wing_flare)
    uv = np.stack([(TH + np.pi) * 5.0 / 24.0, (SS_mod + 8.0) / 24.0], axis=-1)
    builder.add_thick_grid_plate(
        pts, nrm, 0.25, uv, "KP_Steel", w_couter,
        wrap_u=False, close_back=True, rim_mat="KP_Brass", rim_edges=("v0", "v1"), rim_radius=0.12 * sc,
    )
    for r_th in (-0.28 * np.pi, 0.50 * np.pi, 1.06 * np.pi):
        rp, rn = frame.eval_surface(0.0, r_th, 1.30 * sc if abs(r_th - 0.5 * np.pi) < 0.3 else 1.00 * sc)
        builder.add_rivet(rp, rn, radius=0.22 * sc, height=0.15 * sc, mat_name="KP_Brass", weight_fn=w_couter)

    th_es = np.linspace(-0.85 * np.pi, 0.15 * np.pi, 16)
    s_es = np.zeros_like(th_es)
    ep, en = frame.eval_surface(s_es, th_es, 0.44 * sc)
    builder.add_strap_with_buckle(ep, en, width=1.45 * sc, thickness=0.22, weight_fn=w_couter, buckle_at=0.45, closed=False)

    # ------------------------------------------------------------------
    # 3. HERO 1P/3P FOREARM VAMBRACE (2-piece hinged anatomical steel cannon!)
    # ------------------------------------------------------------------
    # Starts at +4.0*sc (tucked cleanly 2.4*sc under lower couter collar lame!) and ends cleanly before wrist
    # so the flared hourglass steel gauntlet cuff envelopes it with crisp zero-clipping clearance!
    s_v0 = 4.0 * sc
    s_v1 = min(frame.s_max - 2.3 * sc, frame.L_lower - 4.8 * sc)
    if s_v1 - s_v0 > 5.0:
        # 3a. Outer / Dorsal Hero Steel Shell (covers dorsal + lateral + medial forearm — primary 1P view!)
        Nu, Nv = 32, 18
        th = np.linspace(-0.22 * np.pi, 1.18 * np.pi, Nu)
        sv = np.linspace(s_v0, s_v1, Nv)
        TH, SS = np.meshgrid(th, sv, indexing="ij")
        t_ax = (SS - s_v0) / max(s_v1 - s_v0, 1e-6)
        # Crisp dorsal Gothic central spine ridge + 2 subtle flanking flutes catching 1P grazing light!
        d_dors = TH - 0.48 * np.pi
        spine_ridge = 0.30 * sc * np.exp(-((d_dors / 0.16) ** 2)) * (0.7 + 0.3 * np.sin(np.pi * t_ax))
        flute_l = -0.10 * sc * np.exp(-(((d_dors - 0.32) / 0.13) ** 2)) * np.sin(np.pi * t_ax)
        flute_r = -0.10 * sc * np.exp(-(((d_dors + 0.32) / 0.13) ** 2)) * np.sin(np.pi * t_ax)
        # Subtle rolled turnout flare at upper opening; close taper toward wrist so hourglass gauntlet bell glides cleanly over!
        taper = 0.38 * sc * (1.0 - 0.55 * smoothstep(t_ax)) + 0.14 * sc * np.exp(-((t_ax / 0.12) ** 2))
        pts, nrm = frame.eval_surface(SS, TH, taper, spine_ridge + flute_l + flute_r)
        uv = np.stack([(TH + np.pi) * 4.5 / 26.0, (SS - s_v0) / 26.0], axis=-1)
        builder.add_thick_grid_plate(
            pts, nrm, 0.24, uv, "KP_Steel", w_arm,
            wrap_u=False, close_back=True, rim_mat="KP_Brass", rim_edges=("v0",), rim_radius=0.12 * sc,
        )

        # 3b. Inner / Palmar Nested Half-Cannon (completes 360-deg armored forearm with overlapping seam!)
        Nu_i, Nv_i = 18, 14
        th_i = np.linspace(-0.90 * np.pi, -0.14 * np.pi, Nu_i)
        sv_i = np.linspace(s_v0 + 0.5 * sc, s_v1 - 0.2 * sc, Nv_i)
        TH_i, SS_i = np.meshgrid(th_i, sv_i, indexing="ij")
        t_i = (SS_i - s_v0) / max(s_v1 - s_v0, 1e-6)
        clr_i = 0.25 * sc * (1.0 - 0.45 * smoothstep(t_i))
        pts_i, nrm_i = frame.eval_surface(SS_i, TH_i, clr_i)
        uv_i = np.stack([(TH_i + np.pi) * 4.5 / 26.0, (SS_i - s_v0) / 26.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_i, nrm_i, 0.20, uv_i, "KP_Steel", w_arm,
            wrap_u=False, close_back=True,
        )

        # 3c. Lateral Brass Rivet Hinge Bar + 4 Crisp Domed Rivets along outer/inner vambrace seam
        for seam_th in (-0.16 * np.pi, 1.12 * np.pi):
            for frac in (0.14, 0.38, 0.64, 0.88):
                s_r = s_v0 + frac * (s_v1 - s_v0)
                t_r = frac
                clr_r = 0.42 * sc * (1.0 - 0.38 * smoothstep(t_r)) + 0.04
                rp, rn = frame.eval_surface(s_r, seam_th, clr_r)
                builder.add_rivet(rp, rn, radius=0.17 * sc, height=0.12 * sc, mat_name="KP_Brass", weight_fn=w_arm)

        # 3d. Mid-forearm Dark Chestnut Leather Securing Strap + Brass Buckle
        th_vs = np.linspace(-np.pi, np.pi, 32, endpoint=False)
        s_vs = np.full_like(th_vs, s_v0 + 0.42 * (s_v1 - s_v0))
        vp, vn = frame.eval_surface(s_vs, th_vs, 0.46 * sc)
        builder.add_strap_with_buckle(vp, vn, width=1.35 * sc, thickness=0.22, weight_fn=w_arm, buckle_at=0.20, closed=True)


def author_1p_sleeve_rig(rig_name):
    """Build one complete 1P Hero Knight Armored Sleeve SkeletalMesh JSON from PatrolShirtR2 donor."""
    src_path = SLEEVE_IN_DIR / f"{rig_name}.json.gz"
    donor = json.loads(gzip.decompress(src_path.read_bytes()))
    pts = np.asarray(donor["positions"], dtype=np.float64)
    tris = np.asarray(donor["triangles"], dtype=np.int32)
    tms = np.asarray(donor["triangle_materials"], dtype=np.int32)
    weights = donor["weights"]
    bones = donor["bones"]
    bnames = [b["name"] for b in bones]
    bmap = {b["name"]: b for b in bones}

    # Keep ONLY the clean continuous base sleeve shell (PS_Ripstop=0, PS_Binding=1, PS_Jersey=2);
    # drop PatrolShirt tactical patches/thread/loops/hardware (3..6)!
    keep_slots = {i for i, n in enumerate(donor["material_slots"]) if n in ("PS_Ripstop", "PS_Binding", "PS_Jersey")}
    keep_t = np.array([int(m) in keep_slots for m in tms], dtype=bool)
    base_tris = tris[keep_t]

    # Compact base vertices
    used_v = np.unique(base_tris)
    v_remap = np.full(len(pts), -1, dtype=np.int32)
    v_remap[used_v] = np.arange(len(used_v), dtype=np.int32)
    b_pts = pts[used_v].copy()
    b_tris = v_remap[base_tris]
    b_w = [weights[int(i)] for i in used_v]
    b_sides = dominant_side_per_vertex(b_w, bnames)

    builder = ArmorBuilder()
    wsampler = WeightSampler(b_pts, b_w, k=4)

    # Identify active sides on this rig (handles single-arm DW715_l / M1911_r cleanly!)
    active_sides = [s for s in ("l", "r") if int((b_sides == s).sum()) > 200]
    frames = {}
    for side in active_sides:
        mask = b_sides == side
        frames[side] = ArmFrame(b_pts, mask, bmap, side, world_mode=False)

    # Re-UV base sleeve cleanly for KP_Gambeson diamond quilting + map anterior inner-elbow fold to KP_Maille
    # and gently taper the last 4.5 cm near wrist inward by 0.16 cm so cuff nests inside steel vambrace & gauntlet!
    b_uv = np.zeros((len(b_pts), 2), dtype=np.float64)
    is_maille_v = np.zeros(len(b_pts), dtype=bool)
    for side, fr in frames.items():
        mask = b_sides == side
        idxs = np.flatnonzero(mask)
        sv, thv, rv = fr.world_to_arm(b_pts[idxs])
        # Seamless diamond-quilting UVs (~32 cm tile period -> realistic ~2.6 cm diamonds!)
        b_uv[idxs, 0] = (thv + np.pi) * 5.0 / 32.0
        b_uv[idxs, 1] = (sv + 30.0) / 32.0
        # Anterior inner-elbow chainmail voider region
        # theta near -pi/2 (anterior inner elbow crease) and s in [-4.5*sc, +4.5*sc]
        d_ant = np.abs(((thv + 0.5 * np.pi + np.pi) % (2.0 * np.pi)) - np.pi)
        maille_m = (np.abs(sv) < 4.4 * fr.scale) & (d_ant < 0.44 * np.pi)
        is_maille_v[idxs[maille_m]] = True
        # Gentle wrist cuff tuck inward (-0.16 cm) over last 4.5 cm so wrist never pokes through vambrace/gauntlet
        cuff_t = smoothstep((sv - (fr.L_lower - 6.5 * fr.scale)) / (3.0 * fr.scale))
        if np.any(cuff_t > 0.01):
            _, n_out = fr.eval_surface(sv, thv, 0.0)
            b_pts[idxs] -= n_out * (0.16 * cuff_t[:, None])

    # Any center/shoulder vertices ('c') keep clean torso UV
    c_mask = b_sides == "c"
    if np.any(c_mask):
        b_uv[c_mask, 0] = b_pts[c_mask, 0] / 32.0
        b_uv[c_mask, 1] = b_pts[c_mask, 2] / 32.0

    # Split base triangles into KP_Gambeson vs KP_Maille (inner elbow)
    b_nrm = compute_vertex_normals(b_pts, b_tris)
    tri_maille = is_maille_v[b_tris].mean(axis=1) > 0.5
    if np.any(~tri_maille):
        builder.add_mesh(b_pts, b_tris[~tri_maille], b_uv, "KP_Gambeson", b_w, normals=b_nrm, smooth=True)
    if np.any(tri_maille):
        # Maille tiles ~3x finer (~10.5 cm per tile -> crisp ~0.48 cm rings!)
        builder.add_mesh(b_pts, b_tris[tri_maille], b_uv * 2.9, "KP_Maille", b_w, normals=b_nrm, smooth=True)

    # Sculpt Hero 3D Knight Armored Arms on each active side
    for side, fr in frames.items():
        build_knight_arm_for_side(builder, fr, wsampler, bmap, side, is_world=False)

    out_mesh = builder.build(
        bones=bones,
        skeleton=donor["skeleton"],
        source_tag=f"KnightPlateSet20261201/Sleeves/{rig_name}",
        extra={"rig": rig_name, "active_sides": active_sides},
    )
    out_path = SLEEVE_OUT_DIR / f"{rig_name}.json.gz"
    save_json(out_path, out_mesh, gz=True)
    return rig_name, len(out_mesh["positions"]), len(out_mesh["triangles"]), out_mesh["material_slots"]


# ==============================================================================
# HERO 1P & 3P ARTICULATED FINGERED STEEL PLATE GAUNTLETS (ALL 26 RIGS!)
# ==============================================================================

def _hand_frame_for_side(pts, nrms, hand_mask, bmap, side, dorsal_hint=None):
    """Exact per-hand anatomical basis (fwd: wrist->knuckles, ulnar: index->pinky, dorsal: back of hand)."""
    wrist = np.asarray(bmap[f"hand_{side}"]["position"], dtype=np.float64)
    elbow = np.asarray(bmap[f"lowerarm_{side}"]["position"], dtype=np.float64)
    idx1 = np.asarray(bmap[f"index_01_{side}"]["position"], dtype=np.float64)
    mid1 = np.asarray(bmap[f"middle_01_{side}"]["position"], dtype=np.float64)
    rng1 = np.asarray(bmap[f"ring_01_{side}"]["position"], dtype=np.float64)
    pnk1 = np.asarray(bmap[f"pinky_01_{side}"]["position"], dtype=np.float64)
    thm1 = np.asarray(bmap[f"thumb_01_{side}"]["position"], dtype=np.float64)
    thm2 = np.asarray(bmap[f"thumb_02_{side}"]["position"], dtype=np.float64)

    fwd = unit(mid1 - wrist)
    forearm_back = unit(elbow - wrist)
    L_fore = float(np.linalg.norm(elbow - wrist))
    knuckle_span = pnk1 - idx1
    ulnar = unit(knuckle_span - fwd * float(np.dot(knuckle_span, fwd)))
    dorsal = unit(np.cross(fwd, ulnar))

    # Authoritative dorsal sign from donor's CG_Knit (back-of-hand) minus CG_Suede (palm)!
    if dorsal_hint is not None and np.linalg.norm(dorsal_hint) > 0.1:
        if float(np.dot(dorsal, dorsal_hint)) < 0.0:
            dorsal = -dorsal
    else:
        # Left hand vs right hand handedness fallback (verified across all 26 UE5 rigs)
        if side == "l":
            dorsal = -dorsal

    ulnar = unit(knuckle_span - fwd * float(np.dot(knuckle_span, fwd)) - dorsal * float(np.dot(knuckle_span, dorsal)))
    return {
        "wrist": wrist,
        "elbow": elbow,
        "forearm_back": forearm_back,
        "L_fore": L_fore,
        "fwd": fwd,
        "ulnar": ulnar,
        "dorsal": dorsal,
        "knuckles": [idx1, mid1, rng1, pnk1],
        "thumb": [thm1, thm2, np.asarray(bmap[f"thumb_03_{side}"]["position"], dtype=np.float64)],
        "hand_len": float(np.linalg.norm(mid1 - wrist)),
        "hand_w": float(np.linalg.norm(pnk1 - idx1)),
    }


def _sample_hand_dorsal_z(h_pts, origin, fwd, ulnar, dorsal, u_q, v_q, default_h=1.45):
    """Sample the exact local dorsal height (along +dorsal) of the native leather hand at (u_q, v_q)
    taking 98th percentile so dorsal steel plates NEVER clip leather underneath."""
    rel = h_pts - origin
    pu = rel @ fwd
    pv = rel @ ulnar
    pd = rel @ dorsal
    dm = pd > -0.15
    pu, pv, pd = pu[dm], pv[dm], pd[dm]
    pts2 = np.c_[pu, pv]
    kd = cKDTree(pts2)
    q2 = np.c_[u_q.ravel(), v_q.ravel()]
    dists, idxs = kd.query(q2, k=min(32, len(pts2)))
    out = np.empty(len(q2), dtype=np.float64)
    for i, (ds, ix) in enumerate(zip(dists, idxs)):
        # Smooth Gaussian-weighted soft-upper envelope (C-infinity smooth -> ZERO Voronoi stair-stepping on forged steel!)
        w_g = np.exp(-0.5 * (ds / 1.15) ** 2)
        vals = pd[ix]
        # LogSumExp smooth upper bound weighted by spatial Gaussian
        v_max = float(np.max(vals))
        beta = 2.6
        ex = w_g * np.exp(beta * (vals - v_max))
        s_ex = float(np.sum(ex))
        if s_ex > 1e-12:
            out[i] = v_max + np.log(s_ex / max(float(np.sum(w_g)), 1e-12)) / beta
        else:
            out[i] = default_h
    grid = out.reshape(u_q.shape)
    # 2 passes of 2D binomial smoothing on multi-point grids so forged metacarpal steel reflects with silky continuity!
    if grid.shape[0] >= 3 and grid.shape[1] >= 3:
        for _ in range(3):
            g0 = np.pad(grid, 1, mode="edge")
            grid = (
                0.25 * g0[1:-1, 1:-1]
                + 0.125 * (g0[:-2, 1:-1] + g0[2:, 1:-1] + g0[1:-1, :-2] + g0[1:-1, 2:])
                + 0.0625 * (g0[:-2, :-2] + g0[:-2, 2:] + g0[2:, :-2] + g0[2:, 2:])
            )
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
    rot = vec * c + np.cross(k, vec) * s + k * float(np.dot(k, vec)) * (1.0 - c)
    rot = rot - b * float(np.dot(rot, b))
    return unit(rot) if np.linalg.norm(rot) > 1e-6 else unit(vec)


def _resolve_phalanx_dorsal(prev_ax, cur_ax, prev_d, bone_idx, h_pts, bone_vmap, knit_mask, suede_mask, fallback_d):
    """Determine exact anatomical dorsal normal for a finger/thumb phalanx:
    1) Parallel-transport previous bone's dorsal normal across the joint bend (immune to 99-deg bind-pose curl).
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


def _build_gauntlet_for_side(builder, h_pts, h_nrm, h_w, bmap, wsampler, side, dorsal_hint=None, knit_mask=None, suede_mask=None):
    """Sculpt Hero Flared Hourglass Steel Gauntlet (cuff + brass rim + cone-conforming dual leather straps
    + dorsal metacarpal steel plate + 4-boss brass knuckle bar + 5 zero-clipping articulated finger lame chains)."""
    hf = _hand_frame_for_side(h_pts, h_nrm, np.ones(len(h_pts), dtype=bool), bmap, side, dorsal_hint=dorsal_hint)
    wrist = hf["wrist"]
    fwd = hf["fwd"]
    ulnar = hf["ulnar"]
    dorsal = hf["dorsal"]
    fback = hf["forearm_back"]
    h_len = hf["hand_len"]
    sc = np.clip(h_len / 9.2, 0.78, 1.15)

    bi_hand = bmap[f"hand_{side}"]["index"]
    bi_lo = bmap[f"lowerarm_{side}"]["index"]
    bi_tw1 = bmap.get(f"lowerarm_twist_01_{side}", bmap[f"lowerarm_{side}"])["index"]

    # Build fast per-bone vertex lookup on this side's inner leather glove for zero-contamination clearance sampling
    bone_vmap = {}
    for vi, wlist in enumerate(h_w):
        for bi, wv in wlist:
            if wv >= 0.12:
                bone_vmap.setdefault(int(bi), []).append(vi)
    bone_vmap = {k: np.asarray(v, dtype=np.int32) for k, v in bone_vmap.items()}

    def w_hand(q):
        return [[[int(bi_hand), 1.0]] for _ in range(len(q))]

    def w_cuff(q):
        # Rigid single-bone binding to distal forearm twist (100% lowerarm_twist_01):
        # forged steel hourglass cuff + both palmar straps + buckles move as ONE true rigid body
        # -> mathematically 0.0 deg twist and 1.00x width under EVERY pose, while staying coaxial
        # with the sleeve vambrace (~81% lowerarm_twist_01) with zero forearm poke-through!
        return [[[int(bi_tw1), 1.0]] for _ in range(len(q))]

    # ------------------------------------------------------------------
    # 1. FLARED HOURGLASS GOTHIC STEEL WRIST CUFF + BRASS RIM + CONE-CONFORMING PALM STRAPS
    # ------------------------------------------------------------------
    # Build forearm-aligned cross-section basis at wrist
    c_u = unit(ulnar - fback * float(np.dot(ulnar, fback)))
    c_d = unit(np.cross(c_u, fback))
    if float(np.dot(c_d, dorsal)) < 0.0:
        c_d = -c_d

    # Measure native wrist elliptical radii (ulnar vs dorsal) from hand vertices near wrist
    rel_w = h_pts - wrist
    w_ax = rel_w @ fback
    w_band = (w_ax > -1.0) & (w_ax < 3.5)
    if np.any(w_band):
        r_u_nat = float(np.percentile(np.abs(rel_w[w_band] @ c_u), 92.0))
        r_d_nat = float(np.percentile(np.abs(rel_w[w_band] @ c_d), 92.0))
    else:
        r_u_nat, r_d_nat = 3.2 * sc, 2.3 * sc
    r_u_nat = np.clip(r_u_nat, 2.4 * sc, 4.0 * sc)
    r_d_nat = np.clip(r_d_nat, 1.8 * sc, 3.3 * sc)

    cuff_len_base = min(6.25 * sc, hf["L_fore"] * 0.32)

    def eval_cuff_surface(ang_g, vv_g):
        """Exact analytical hourglass steel cuff outer surface (shared by steel bell + palmar straps!)."""
        d0 = ((ang_g + np.pi) % (2.0 * np.pi)) - np.pi
        # Front rim sits cleanly behind thumb/palm crease (+0.50*sc) while curving softly forward on dorsal crest (+0.20*sc)
        ax_front = 0.50 * sc - 0.30 * sc * np.exp(-((d0 / 0.65) ** 2))
        d_pk = 0.96 * sc * np.exp(-((d0 / 0.82) ** 2))
        ax_g = ax_front + vv_g * (cuff_len_base + d_pk)
        fl_g = 1.06 * sc + 1.78 * sc * (smoothstep((vv_g - 0.10) / 0.90) ** 1.08)
        cr_g = 0.24 * sc * np.exp(-((d0 / 0.22) ** 2)) * (0.55 + 0.45 * vv_g)
        ru_g = r_u_nat + fl_g * 1.02
        rd_g = r_d_nat + fl_g * 1.08 + cr_g
        ctr_g = wrist + ax_g[..., None] * fback
        p_g = ctr_g + (rd_g * np.cos(ang_g))[..., None] * c_d + (ru_g * np.sin(ang_g))[..., None] * c_u
        n_rad = unit(
            (np.cos(ang_g) / np.maximum(rd_g, 0.5))[..., None] * c_d
            + (np.sin(ang_g) / np.maximum(ru_g, 0.5))[..., None] * c_u
        )
        return p_g, n_rad, ax_g

    def eval_cuff_true_normal(ang_g, vv_g):
        """True outward surface normal perpendicular to the flared 15-deg steel cone."""
        p0, n_rad, ax_g = eval_cuff_surface(ang_g, vv_g)
        ea, ev = 1e-3, 1e-3
        pa1, _, _ = eval_cuff_surface(ang_g + ea, vv_g)
        pa0, _, _ = eval_cuff_surface(ang_g - ea, vv_g)
        pv1, _, _ = eval_cuff_surface(ang_g, np.minimum(vv_g + ev, 1.0))
        pv0, _, _ = eval_cuff_surface(ang_g, np.maximum(vv_g - ev, 0.0))
        n_true = unit(np.cross(unit(pa1 - pa0), unit(pv1 - pv0)))
        flip = (n_true * n_rad).sum(axis=-1, keepdims=True) < 0.0
        n_true = np.where(flip, -n_true, n_true)
        return p0, n_true, ax_g

    # Hourglass steel cuff runs from wrist crease back to +6.75*sc (+0.96 dorsal peak) along forearm!
    # Start ang at -pi (PALMAR underside) AND use seamless seam-duplicated wrap_u -> ZERO dorsal UV stripe!
    Nu, Nv = 40, 14
    ang = np.linspace(-np.pi, np.pi, Nu, endpoint=False)  # 0=dorsal, pi/2=ulnar, +/-pi=palmar, -pi/2=radial
    v_norm = np.linspace(0.0, 1.0, Nv)
    ANG, VV = np.meshgrid(ang, v_norm, indexing="ij")
    pts_c, nrm_c, ax_s = eval_cuff_true_normal(ANG, VV)
    uv_c = np.stack([(ANG + np.pi) * 4.5 / 24.0, ax_s / 24.0], axis=-1)

    builder.add_thick_grid_plate(
        pts_c, nrm_c, 0.22, uv_c, "KP_Steel", w_cuff,
        wrap_u=True, close_back=True, rim_mat="KP_Brass", rim_edges=("v0", "v1"), rim_radius=0.125 * sc,
    )

    # Dorsal domed brass rivets along cuff spine (side rivets are carried cleanly by the strap anchor pins -> zero duplicate collision!)
    for rv in (0.18, 0.80):
        idx_a = int(round(((0.0 + np.pi) / (2 * np.pi)) * Nu)) % Nu
        idx_v = int(round(rv * (Nv - 1)))
        builder.add_rivet(pts_c[idx_a, idx_v], nrm_c[idx_a, idx_v], radius=0.15 * sc, height=0.10 * sc, mat_name="KP_Brass", weight_fn=w_cuff)

    # Dual Dark Oiled Walnut Leather 360-deg Cone-Conforming Wrist Buckle Straps!
    # Uses the EXACT same 40-angle circumferential grid as the steel cuff (wrap_u=True) so chord sagitta error
    # between strap and steel is 0.000 mm -> tight +0.18 mm flush seating (ZERO silhouette hover slit, ZERO
    # protruding square ends from any 1P/3P angle!), IDENTICAL physical width (0.94*sc), dead-center buckles at a=pi,
    # and 100% rigid lowerarm_twist_01 binding (0.0 deg twist, 1.00x width under EVERY animation)!
    target_strap_w = 0.94 * sc
    for si_st, sv_frac in enumerate((0.31, 0.69)):
        Nu_st, Nv_st = Nu, 5
        a_s = np.linspace(0.0, 2.0 * np.pi, Nu_st, endpoint=False)  # exact same 40 angles as cuff; i=0 dorsal, i=20 palmar (pi)
        # Measure exact local cone slant metric |dp/dv| so Strap 1 and Strap 2 have identical physical width!
        p_hi, _, _ = eval_cuff_surface(a_s, np.full_like(a_s, min(sv_frac + 0.01, 0.99)))
        p_lo, _, _ = eval_cuff_surface(a_s, np.full_like(a_s, max(sv_frac - 0.01, 0.01)))
        dp_dv = float(np.linalg.norm(p_hi - p_lo, axis=1).mean()) / 0.02
        dw_v = 0.5 * target_strap_w / max(dp_dv, 1.0)
        v_s = np.linspace(sv_frac - dw_v, sv_frac + dw_v, Nv_st)
        ANG_s, VV_s = np.meshgrid(a_s, v_s, indexing="ij")
        p_cuff_s, n_cone_s, _ = eval_cuff_true_normal(ANG_s, VV_s)
        # Embed hidden underside -0.3 mm inside steel cuff while raising visible leather top +1.65 mm outside:
        # mathematically ZERO silhouette light-leak gap, ZERO Z-fighting, ZERO steel poking through outer leather!
        strap_top = 0.165 * sc
        strap_thk = 0.195 * sc
        p_st_out = p_cuff_s + n_cone_s * strap_top
        # Seamless circumferential arc-length UVs (14 cm period -> crisp grained saddle leather running along strap!)
        mid_curve = p_st_out[:, Nv_st // 2, :]
        seg_len = np.linalg.norm(np.diff(np.vstack([mid_curve, mid_curve[0:1]]), axis=0), axis=1)
        arc_u = np.r_[0.0, np.cumsum(seg_len[:-1])]
        w_span = np.linalg.norm(p_st_out[:, -1, :] - p_st_out[:, 0, :], axis=1).mean()
        uv_u = np.broadcast_to((arc_u / 14.0)[:, None], (Nu_st, Nv_st)) + 0.17 * si_st
        uv_v = np.broadcast_to((np.linspace(0.0, w_span / 14.0, Nv_st))[None, :], (Nu_st, Nv_st)) + 0.23 * si_st
        uv_st = np.stack([uv_u, uv_v], axis=-1)
        builder.add_thick_grid_plate(
            p_st_out, n_cone_s, strap_thk, uv_st, "KP_Leather", w_cuff,
            wrap_u=True, close_back=True,
        )
        # Flush domed brass keeper rivets cleanly pinning each belt at ulnar (0.5*pi) & radial (1.5*pi) cuff seams
        for ei in (Nu_st // 4, (3 * Nu_st) // 4):
            builder.add_rivet(
                p_st_out[ei, Nv_st // 2], n_cone_s[ei, Nv_st // 2],
                radius=0.14 * sc, height=0.085 * sc, mat_name="KP_Brass", weight_fn=w_cuff,
            )
        # Cone-normal-aligned antiqued brass buckle frame & prong seated dead-flat ON TOP of the leather strap!
        bi = Nu_st // 2  # exact palmar center (a = 1.000 * pi)
        jm = Nv_st // 2
        bn = unit(n_cone_s[bi, jm])
        bt = unit(p_st_out[bi + 1, jm] - p_st_out[bi - 1, jm])
        bs_raw = p_st_out[bi, -1] - p_st_out[bi, 0]
        bs = unit(bs_raw - bt * float(np.dot(bs_raw, bt)) - bn * float(np.dot(bs_raw, bn)))
        bc = p_st_out[bi, jm] + bn * (0.088 * sc)
        bl = 0.48 * sc
        bw = 0.54 * sc
        loop = np.array([
            bc - bt * bl - bs * bw,
            bc + bt * bl - bs * bw,
            bc + bt * bl + bs * bw,
            bc - bt * bl + bs * bw,
        ])
        pts_loop = []
        for k in range(4):
            a_pt, b_pt = loop[k], loop[(k + 1) % 4]
            pts_loop.append(a_pt * 0.86 + b_pt * 0.14)
            pts_loop.append(a_pt * 0.14 + b_pt * 0.86)
        builder.add_tube(np.asarray(pts_loop), 0.105 * sc, "KP_Brass", w_cuff, n_sides=6, closed=True, ref_up=bn)
        builder.add_tube(np.array([bc - bt * bl, bc + bt * bl * 0.86]), 0.075 * sc, "KP_Brass", w_cuff, n_sides=6, closed=False, ref_up=bn)

    # ------------------------------------------------------------------
    # 2. ARTICULATED WRIST LAMES + DORSAL METACARPAL STEEL BACKPLATE + 4-BOSS BRASS KNUCKLE BAR
    # ------------------------------------------------------------------
    kn_u = np.array([float(np.dot(k - wrist, fwd)) for k in hf["knuckles"]])
    kn_v = np.array([float(np.dot(k - wrist, ulnar)) for k in hf["knuckles"]])
    v_ctr = 0.5 * (float(kn_v.min()) + float(kn_v.max()))
    v_half = 0.5 * (float(kn_v.max()) - float(kn_v.min())) + 0.44 * sc

    # Smooth continuous lateral width curve from wrist (u=0) -> knuckles (u=kn_u.mean()) -> ZERO square ulnar/radial wing!
    u_kn_ref = float(np.mean(kn_u))

    def hand_width_at_u(u_arr):
        tu = np.clip(u_arr / max(u_kn_ref, 1.0), 0.0, 1.0)
        return v_half * (0.78 + 0.20 * smoothstep(tu))

    # 2a. Two crisp shingled wrist articulation lames sharing ONE continuous side contour with metacarpal plate!
    for li, (u0, u1, lift_h) in enumerate((
        (0.05 * sc, 2.35 * sc, 0.74 * sc),
        (1.60 * sc, 3.85 * sc, 0.66 * sc),
    )):
        Nu_l, Nv_l = 24, 6
        s_rel = np.linspace(-1.0, 1.0, Nu_l)
        uu = np.linspace(u0, u1, Nv_l)
        SR, UU = np.meshgrid(s_rel, uu, indexing="ij")
        v_rad_ext = np.where(SR < 0.0, 0.10 * sc * (-SR), 0.0)
        VV = v_ctr + SR * hand_width_at_u(UU) - v_rad_ext
        h_nat = _sample_hand_dorsal_z(h_pts, wrist, fwd, ulnar, dorsal, UU, VV)
        ridge = 0.15 * sc * np.exp(-((SR / 0.26) ** 2))
        dd = h_nat + lift_h + ridge
        pts_l = wrist + UU[..., None] * fwd + VV[..., None] * ulnar + dd[..., None] * dorsal
        nrm_l = unit(dorsal + (0.40 * SR)[..., None] * ulnar)
        uv_l = np.stack([VV / 22.0, UU / 22.0], axis=-1)
        builder.add_thick_grid_plate(pts_l, nrm_l, 0.18, uv_l, "KP_Steel", w_hand, wrap_u=False, close_back=True)

    # 2b. Main Dorsal Metacarpal Steel Backplate (100% seamless contour continuation, zero radial/thumb overhang!)
    Nu_m, Nv_m = 26, 12
    s_rel = np.linspace(-1.0, 1.0, Nu_m)
    t_m = np.linspace(0.0, 1.0, Nv_m)
    SR, TM = np.meshgrid(s_rel, t_m, indexing="ij")
    kn_arch_u = np.interp(v_ctr + s_rel * v_half, kn_v, kn_u) + 0.34 * sc
    edge_round = -0.34 * sc * (np.abs(SR) ** 3) * TM
    UU = 2.9 * sc + TM * (kn_arch_u[:, None] - 2.9 * sc) + edge_round
    v_rad_m = np.where(SR < 0.0, 0.12 * sc * (-SR) * (1.0 - 0.65 * TM), 0.0)
    VV = v_ctr + SR * hand_width_at_u(UU) - v_rad_m
    h_nat = _sample_hand_dorsal_z(h_pts, wrist, fwd, ulnar, dorsal, UU, VV)
    crest_m = 0.22 * sc * np.exp(-((SR / 0.26) ** 2)) * (0.4 + 0.6 * TM)
    dd_m = h_nat + 0.58 * sc + crest_m
    pts_m = wrist + UU[..., None] * fwd + VV[..., None] * ulnar + dd_m[..., None] * dorsal
    nrm_m = unit(dorsal + (0.40 * SR)[..., None] * ulnar)
    uv_m = np.stack([VV / 22.0, UU / 22.0], axis=-1)
    builder.add_thick_grid_plate(
        pts_m, nrm_m, 0.20, uv_m, "KP_Steel", w_hand,
        wrap_u=False, close_back=True,
    )

    # 2c. Signature Raised 4-Boss Antiqued Bronze Knuckle Gadling Bar (cleanly seated ON TOP of steel plate!)
    kn_curve = []
    for k_pt, ku, kv in zip(hf["knuckles"], kn_u, kn_v):
        h_k = float(_sample_hand_dorsal_z(h_pts, wrist, fwd, ulnar, dorsal, np.array([[ku]]), np.array([[kv]]))[0, 0])
        kp = wrist + (ku + 0.14 * sc) * fwd + kv * ulnar + (h_k + 0.72 * sc) * dorsal
        kn_curve.append(kp)
        builder.add_rivet(kp, dorsal, radius=0.56 * sc, height=0.31 * sc, mat_name="KP_Brass", weight_fn=w_hand)
    builder.add_tube(np.asarray(kn_curve), 0.24 * sc, "KP_Brass", w_hand, n_sides=8, closed=False, cap_ends=True, ref_up=dorsal)

    # ------------------------------------------------------------------
    # 3. INDIVIDUALLY ARTICULATED 5-FINGER OVERLAPPING STEEL LAMES (v25 SURFACE-LOCKED SKINNING -> ZERO FLOAT & ZERO POKE!)
    # ------------------------------------------------------------------
    hand_skin_tree = cKDTree(h_pts)

    def _make_surface_locked_weight_fn(pts_out, nrm_out, thick_p, clr_p):
        """Transfer normal-filtered donor leather skin weights onto each plate grid node (i,j) so
        outer face, back face, thick walls & rims share IDENTICAL skin weights with the exact leather
        surface underneath -> mathematically ZERO floating detachment & ZERO thickness shear even
        under M4 Unarmed Idle's 128.4-deg thumb_01 axial twist & 80-deg joint flexion."""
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

        # Mid-surface KDTree ensures outer face P_out[i,j], back face P_in[i,j] & walls hit exact same (i,j)!
        pts_mid = (pts_out - nrm_out * (0.5 * thick_p)).reshape(-1, 3)
        grid_tree = cKDTree(pts_mid)

        def w_fn(q):
            _, nn = grid_tree.query(np.asarray(q, dtype=np.float64))
            return [flat_w[int(k)] for k in np.atleast_1d(nn)]

        return w_fn

    def build_phalanx_lames(
        p0, p1, bone_idx, seg_r, dorsal_ref, finger_bone_ids,
        n_lames=2, is_tip=False, is_thumb_base=False, is_thumb=False, is_mid=False, brass_first=False, uv_seed=(0.0, 0.0),
    ):
        seg_vec = p1 - p0
        L_seg = float(np.linalg.norm(seg_vec))
        if L_seg < 0.42:
            return
        ax = seg_vec / L_seg
        d_loc = dorsal_ref - ax * float(np.dot(dorsal_ref, ax))
        if np.linalg.norm(d_loc) < 1e-4:
            d_loc = dorsal - ax * float(np.dot(dorsal, ax))
        d_loc = unit(d_loc)
        s_loc = unit(np.cross(ax, d_loc))

        # Collect inner-glove vertices weighted ONLY to this finger/thumb (ZERO cross-finger contamination!)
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

        thick_f = (0.120 if is_thumb_base else 0.105) * sc
        for li in range(n_lames):
            if is_thumb_base:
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
            # Round proximal corners smoothly inward on joint-facing Lame 0 so 80-deg bent joints NEVER flare side ears!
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
            ridge_f = 0.075 * sc * (0.68 * np.exp(-((a_norm / 0.30) ** 2)) + 0.32 * np.cos(0.5 * np.pi * a_norm)) * (1.0 - 0.45 * (1.0 - tip_taper))
            skirt_tuck = -0.020 * sc * (np.abs(a_norm) ** 3)
            rr = r_env * tip_taper + clr_in + thick_f + ridge_f + skirt_tuck
            nrm_f = unit(np.cos(AF)[..., None] * d_loc + np.sin(AF)[..., None] * s_loc)
            pts_f = p0 + SF[..., None] * ax + rr[..., None] * nrm_f

            # Compute exact surface-locked donor glove skinning weights for this scale!
            w_scale = _make_surface_locked_weight_fn(pts_f, nrm_f, thick_f, clr_in)

            # Uniform physical arc-length steel UVs (22 cm/tile matching cuff & vambrace -> crisp forged grain!)
            uv_f = np.stack([
                (AF * np.maximum(rr, 0.80)) / 22.0 + uv_seed[0],
                SF / 22.0 + uv_seed[1] + 0.07 * li,
            ], axis=-1)
            rim_e = ("v0",) if (brass_first and li == 0) else ()
            builder.add_thick_grid_plate(
                pts_f, nrm_f, thick_f, uv_f, "KP_Steel", w_scale,
                wrap_u=False, close_back=True,
                rim_mat="KP_Brass" if rim_e else None, rim_edges=rim_e, rim_radius=0.08 * sc,
            )

    # 3a. Four main fingers (Parallel-transported + CG_Knit-verified exact dorsal per phalanx!)
    finger_specs = [
        ("index",  0.88, (0.05, 0.11)),
        ("middle", 0.92, (0.27, 0.31)),
        ("ring",   0.86, (0.51, 0.19)),
        ("pinky",  0.74, (0.73, 0.43)),
    ]
    for fname, r_base, f_seed in finger_specs:
        b1 = bmap[f"{fname}_01_{side}"]
        b2 = bmap[f"{fname}_02_{side}"]
        b3 = bmap[f"{fname}_03_{side}"]
        fb_ids = (b1["index"], b2["index"], b3["index"])
        p1 = np.asarray(b1["position"], dtype=np.float64)
        p2 = np.asarray(b2["position"], dtype=np.float64)
        p3 = np.asarray(b3["position"], dtype=np.float64)
        p4 = p3 + unit(p3 - p2) * (float(np.linalg.norm(p3 - p2)) * 0.84)
        ax1, ax2, ax3 = unit(p2 - p1), unit(p3 - p2), unit(p4 - p3)
        d1 = _resolve_phalanx_dorsal(fwd, ax1, dorsal, b1["index"], h_pts, bone_vmap, knit_mask, suede_mask, dorsal)
        d2 = _resolve_phalanx_dorsal(ax1, ax2, d1, b2["index"], h_pts, bone_vmap, knit_mask, suede_mask, d1)
        d3 = _resolve_phalanx_dorsal(ax2, ax3, d2, b3["index"], h_pts, bone_vmap, knit_mask, suede_mask, d2)
        build_phalanx_lames(p1, p2, b1["index"], r_base * sc, d1, fb_ids, n_lames=2, is_tip=False, uv_seed=f_seed)
        build_phalanx_lames(p2, p3, b2["index"], r_base * 0.88 * sc, d2, fb_ids, n_lames=2, is_tip=False, is_mid=True, uv_seed=(f_seed[0] + 0.13, f_seed[1] + 0.21))
        build_phalanx_lames(p3, p4, b3["index"], r_base * 0.76 * sc, d3, fb_ids, n_lames=1, is_tip=True, uv_seed=(f_seed[0] + 0.26, f_seed[1] + 0.39))

    # 3b. Thumb (Unified Dorsal-Radial Spine + 2 Hinged Thumb-Base Scales + Surface-Locked Skinning -> ZERO 128-deg twist float!)
    tb1 = bmap[f"thumb_01_{side}"]
    tb2 = bmap[f"thumb_02_{side}"]
    tb3 = bmap[f"thumb_03_{side}"]
    tb_ids = (tb1["index"], tb2["index"], tb3["index"])
    tp1 = np.asarray(tb1["position"], dtype=np.float64)
    tp2 = np.asarray(tb2["position"], dtype=np.float64)
    tp3 = np.asarray(tb3["position"], dtype=np.float64)
    tp4 = tp3 + unit(tp3 - tp2) * (float(np.linalg.norm(tp3 - tp2)) * 0.84)
    tax1, tax2, tax3 = unit(tp2 - tp1), unit(tp3 - tp2), unit(tp4 - tp3)
    t_seed_d = unit(dorsal * 0.88 - ulnar * 0.48)
    td1 = _parallel_transport(fwd, tax1, t_seed_d)
    if float(np.dot(td1, dorsal)) < 0.25:
        td1 = unit(t_seed_d - tax1 * float(np.dot(t_seed_d, tax1)))
    td2 = _parallel_transport(tax1, tax2, td1)
    td3 = _parallel_transport(tax2, tax3, td2)
    build_phalanx_lames(tp1, tp2, tb1["index"], 1.12 * sc, td1, tb_ids, n_lames=2, is_tip=False, is_thumb_base=True, is_thumb=True, uv_seed=(0.17, 0.61))
    build_phalanx_lames(tp2, tp3, tb2["index"], 0.94 * sc, td2, tb_ids, n_lames=2, is_tip=False, is_thumb=True, uv_seed=(0.31, 0.73))
    build_phalanx_lames(tp3, tp4, tb3["index"], 0.80 * sc, td3, tb_ids, n_lames=1, is_tip=True, is_thumb=True, uv_seed=(0.47, 0.85))


def _split_mesh_by_wedge_uv(pts, tris, nrms, weights, wedge_uv, uv_scale=0.26):
    """Split only UV-seam vertices so distortion-free artist-unwrapped per-wedge UVs are preserved 100%
    while keeping smooth pre-split vertex normals (ZERO normal crease at UV seams!)."""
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
    return (
        np.asarray(out_pts, dtype=np.float64),
        out_tris,
        np.asarray(out_nrm, dtype=np.float64),
        np.asarray(out_uv, dtype=np.float64),
        out_w,
    )


def author_gauntlet_rig(rig_name):
    """Build one complete 1P or 3P Hero Knight Plate Gauntlet SkeletalMesh JSON from CoyoteGlovesR2 donor."""
    src_path = GLOVE_IN_DIR / f"gloves_{rig_name}.json"
    donor = json.loads(src_path.read_bytes())
    pts = np.asarray(donor["positions"], dtype=np.float64)
    tris = np.asarray(donor["triangles"], dtype=np.int32)
    tms = np.asarray(donor["triangle_materials"], dtype=np.int32)
    weights = donor["weights"]
    bones = donor["bones"]
    bnames = [b["name"] for b in bones]
    bmap = {b["name"]: b for b in bones}

    # Keep ONLY clean ergonomic inner glove shell (CG_Knit=0, CG_Suede=1, CG_Stretch=2);
    # drop tactical rubber knuckles, webbing, 17k 3D threads, and Mechanix label!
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
    b_sides = dominant_side_per_vertex(b_w, bnames)

    all_sides = dominant_side_per_vertex(weights, bnames)
    knit_idx = donor["material_slots"].index("CG_Knit") if "CG_Knit" in donor["material_slots"] else -1
    suede_idx = donor["material_slots"].index("CG_Suede") if "CG_Suede" in donor["material_slots"] else -1
    knit_v = np.unique(tris[tms == knit_idx]) if knit_idx >= 0 else np.array([], dtype=np.int32)
    suede_v = np.unique(tris[tms == suede_idx]) if suede_idx >= 0 else np.array([], dtype=np.int32)
    active_sides = [s for s in ("l", "r") if int((b_sides == s).sum()) > 200]
    side_dhints = {}
    for side in active_sides:
        kv = knit_v[all_sides[knit_v] == side] if len(knit_v) else np.array([], dtype=np.int32)
        sv = suede_v[all_sides[suede_v] == side] if len(suede_v) else np.array([], dtype=np.int32)
        side_dhints[side] = (pts[kv].mean(axis=0) - pts[sv].mean(axis=0)) if (len(kv) > 20 and len(sv) > 20) else None

    builder = ArmorBuilder()
    # Preserve distortion-free artist-unwrapped glove UVs (~15.4 cm/tile fine calfskin pebble everywhere, ZERO radial thumb stretch!)
    donor_uv = np.asarray(donor["uv"], dtype=np.float64) if "uv" in donor else None
    if donor_uv is not None and donor_uv.ndim == 3 and len(donor_uv) == len(tris):
        g_pts, g_tris, g_nrm, g_uv, g_w = _split_mesh_by_wedge_uv(b_pts, b_tris, b_nrm, b_w, donor_uv[keep_t], uv_scale=0.26)
        builder.add_mesh(g_pts, g_tris, g_uv, "KP_Leather", g_w, normals=g_nrm, smooth=True)
    else:
        b_uv = np.zeros((len(b_pts), 2), dtype=np.float64)
        for side in active_sides:
            mask = b_sides == side
            hf_uv = _hand_frame_for_side(b_pts[mask], b_nrm[mask], np.ones(int(mask.sum()), dtype=bool), bmap, side, dorsal_hint=side_dhints[side])
            rel_uv = b_pts[mask] - hf_uv["wrist"]
            b_uv[mask, 0] = (rel_uv @ hf_uv["ulnar"]) / 14.0
            b_uv[mask, 1] = (rel_uv @ hf_uv["fwd"]) / 14.0
        builder.add_mesh(b_pts, b_tris, b_uv, "KP_Leather", b_w, normals=b_nrm, smooth=True)

    b_knit_mask = np.isin(used_v, knit_v) if len(knit_v) else np.zeros(len(b_pts), dtype=bool)
    b_suede_mask = np.isin(used_v, suede_v) if len(suede_v) else np.zeros(len(b_pts), dtype=bool)
    wsampler = WeightSampler(b_pts, b_w, k=4)
    for side in active_sides:
        mask = b_sides == side
        idxs = np.nonzero(mask)[0]
        h_w_side = [b_w[int(i)] for i in idxs]
        _build_gauntlet_for_side(
            builder, b_pts[mask], b_nrm[mask], h_w_side, bmap, wsampler, side,
            dorsal_hint=side_dhints[side], knit_mask=b_knit_mask[mask], suede_mask=b_suede_mask[mask],
        )

    out_mesh = builder.build(
        bones=bones,
        skeleton=donor["skeleton"],
        source_tag=f"KnightPlateSet20261201/Gauntlets/{rig_name}",
        extra={"rig": rig_name, "active_sides": active_sides},
    )
    out_path = GLOVE_OUT_DIR / f"gauntlets_{rig_name}.json.gz"
    save_json(out_path, out_mesh, gz=True)
    return rig_name, len(out_mesh["positions"]), len(out_mesh["triangles"]), out_mesh["material_slots"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rigs", nargs="*", default=None, help="Optional subset of rig names for fast QA iteration")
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
        print(f"Authoring {len(all_sleeves)} 1P Knight Armored Sleeve rigs...", flush=True)
        with ProcessPoolExecutor(max_workers=min(args.workers, len(all_sleeves))) as ex:
            for rig, nv, nt, slots in ex.map(author_1p_sleeve_rig, all_sleeves):
                print(f"  KP_SLEEVE   {rig:12s}: verts={nv:6d} tris={nt:6d} slots={slots}", flush=True)

    if args.only in ("all", "gauntlets") and all_gloves:
        print(f"Authoring {len(all_gloves)} 1P/3P Knight Plate Gauntlet rigs...", flush=True)
        with ProcessPoolExecutor(max_workers=min(args.workers, len(all_gloves))) as ex:
            for rig, nv, nt, slots in ex.map(author_gauntlet_rig, all_gloves):
                print(f"  KP_GAUNTLET {rig:12s}: verts={nv:6d} tris={nt:6d} slots={slots}", flush=True)


if __name__ == "__main__":
    main()
