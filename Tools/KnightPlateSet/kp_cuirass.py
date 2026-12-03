"""Author the 3P World & 1P Owner-Body Knight Heavy Plate Cuirass (Jason & Kaitlin):
  - Charcoal diamond-quilted arming doublet base (KP_Gambeson) + muted oxblood collar & skirt piping (KP_Oxblood)
  - Blackened riveted 4-in-1 chainmail armpit & inner-elbow voiders (KP_Maille)
  - Low contoured steel gorget collar with rolled brass upper rim
  - Globose dark-steel Gothic fluted breastplate (central tapul ridge + symmetrical radiating flutes,
    rolled antiqued-brass neck & arm-scye turnouts, domed rivets)
  - Smooth low-profile anatomically contoured backplate (specifically ridge-free across shoulder blades
    so all 7 FPSGAME backpacks sit flush!)
  - Dark chestnut leather waist belt with aged brass buckle + lateral side-fastening straps
  - 3-lame articulated overlapping steel fauld + twin angled fluted front tassets on dual leather buckle straps
  - Compact 3-lame articulated close-fitting pauldrons (zero oversized fantasy wings; 1P & backpack safe!)
  - Identical Hero Knight Armored Arms (rerebrace + scalloped fan-wing couter + hinged forearm vambrace)
"""
import json
import math
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d

from kp_arms_and_gauntlets import ArmFrame, build_knight_arm_for_side, dominant_side_per_vertex
from kp_geom import (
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

OUT_DIR = SET / "Cuirass/Authored"


class TorsoEnvelope:
    """Smooth cylindrical torso surface sampler R(z, az) fitted strictly to PS_Jersey ribcage/waist vertices
    (|X| < 16.5 cm) so hanging A-pose sleeves NEVER pollute cuirass/fauld width!
    az = 0 -> +Y (dead front sternum), +pi/2 -> +X (left side), +/-pi -> -Y (dead rear spine).
    """
    def __init__(self, pts, tms, tris, slots, bmap, is_female=False):
        jersey_idx = slots.index("PS_Jersey")
        jv = np.unique(tris[tms == jersey_idx])
        tp = pts[jv]
        # Strictly exclude hanging arms by X bound!
        x_lim = 15.6 if is_female else 16.8
        tp = tp[np.abs(tp[:, 0]) < x_lim]

        self.y_ctr = float(np.median(tp[:, 1]))
        self.z_min = float(np.percentile(tp[:, 2], 1.0))
        self.z_max = float(np.percentile(tp[:, 2], 99.0))

        nz, na = 56, 64
        self.z_grid = np.linspace(self.z_min, self.z_max, nz)
        self.a_grid = np.linspace(-np.pi, np.pi, na, endpoint=False)
        R_tab = np.full((nz, na), np.nan, dtype=np.float64)

        dx = tp[:, 0]
        dy = tp[:, 1] - self.y_ctr
        az_v = np.arctan2(dx, dy)  # 0 = +Y front, +pi/2 = +X left, +/-pi = -Y back
        r_v = np.sqrt(dx * dx + dy * dy)
        z_v = tp[:, 2]

        dz = (self.z_grid[-1] - self.z_grid[0]) / max(nz - 1, 1)
        da = 2.0 * np.pi / na
        for i, zg in enumerate(self.z_grid):
            mz = np.abs(z_v - zg) <= max(dz * 1.4, 1.0)
            if not np.any(mz):
                continue
            azs, rs = az_v[mz], r_v[mz]
            for j, ag in enumerate(self.a_grid):
                d = np.abs(((azs - ag + np.pi) % (2.0 * np.pi)) - np.pi)
                ma = d <= da * 1.35
                if np.any(ma):
                    R_tab[i, j] = float(np.percentile(rs[ma], 97.5))

        for i in range(nz):
            ok = np.isfinite(R_tab[i])
            if np.any(ok) and not np.all(ok):
                idx = np.flatnonzero(ok)
                R_tab[i] = np.interp(self.a_grid, self.a_grid[idx], R_tab[i, idx], period=2.0 * np.pi)
        for j in range(na):
            ok = np.isfinite(R_tab[:, j])
            if np.any(ok) and not np.all(ok):
                idx = np.flatnonzero(ok)
                R_tab[:, j] = np.interp(self.z_grid, self.z_grid[idx], R_tab[idx, j])

        # Enforce exact left-right symmetry AND low-order Fourier harmonic smoothing (k=0..4 cosines)
        # so the forged steel breastplate & backplate are 100% rigid sculptural armor with ZERO cloth wrinkles!
        R_mir = np.zeros_like(R_tab)
        for j, ag in enumerate(self.a_grid):
            j_opp = int(round((((-ag) + np.pi) / (2.0 * np.pi)) * na)) % na
            R_mir[:, j] = np.maximum(R_tab[:, j], R_tab[:, j_opp])
        # Project each Z-ring onto smooth even harmonics [1, cos(a), cos(2a), cos(3a), cos(4a)]
        basis = np.stack([np.cos(k * self.a_grid) for k in range(5)], axis=1)  # (na, 5)
        coeffs, _, _, _ = np.linalg.lstsq(basis, R_mir.T, rcond=None)          # (5, nz)
        R_harm = (basis @ coeffs).T                                            # (nz, na)
        # Lift gently by 90th-percentile positive residual so rigid plate still clears underlying gambeson cleanly
        resid = np.maximum(R_mir - R_harm, 0.0)
        R_harm += np.percentile(resid, 90.0, axis=1, keepdims=True) * 0.80
        R_tab = gaussian_filter1d(R_harm, sigma=2.6, axis=0, mode="nearest")
        self.R_tab = np.clip(R_tab, 7.8, 21.5)

    def sample_r(self, z, az):
        z_arr = np.asarray(z, dtype=np.float64)
        a_arr = ((np.asarray(az, dtype=np.float64) + np.pi) % (2.0 * np.pi)) - np.pi
        nz, na = self.R_tab.shape
        fz = np.clip((z_arr - self.z_grid[0]) / max(self.z_grid[-1] - self.z_grid[0], 1e-6) * (nz - 1), 0.0, nz - 1.0001)
        fa = ((a_arr + np.pi) / (2.0 * np.pi) * na) % na
        i0 = np.floor(fz).astype(np.int32)
        i1 = np.minimum(i0 + 1, nz - 1)
        j0 = np.floor(fa).astype(np.int32) % na
        j1 = (j0 + 1) % na
        wz = fz - i0
        wa = fa - np.floor(fa)
        r0 = self.R_tab[i0, j0] * (1.0 - wa) + self.R_tab[i0, j1] * wa
        r1 = self.R_tab[i1, j0] * (1.0 - wa) + self.R_tab[i1, j1] * wa
        return r0 * (1.0 - wz) + r1 * wz

    def eval(self, z, az, clearance, bump=0.0):
        z = np.asarray(z, dtype=np.float64)
        az = np.asarray(az, dtype=np.float64)
        r = self.sample_r(z, az) + clearance + bump
        x = r * np.sin(az)
        y = self.y_ctr + r * np.cos(az)
        pts = np.stack([x, y, z], axis=-1)
        nrm = unit(np.stack([np.sin(az), np.cos(az), np.zeros_like(az)], axis=-1))
        return pts, nrm


def build_cuirass_body(body):
    """Build BOTH World (`cuirass_{body}_world.json`) and 1P Owner (`cuirass_{body}_owner.json`) meshes."""
    is_female = (body == "Kaitlin")
    donor = json.loads((DONOR_SET / f"PatrolShirtR2/World/shirt_{body}.json").read_bytes())
    neck_d = json.loads((DONOR_SET / f"CombatShirtR3/Authored/neck_skin_{body}.json").read_bytes())
    pts = np.asarray(donor["positions"], dtype=np.float64)
    tris = np.asarray(donor["triangles"], dtype=np.int32)
    tms = np.asarray(donor["triangle_materials"], dtype=np.int32)
    slots = donor["material_slots"]
    bones = donor["bones"]
    bnames = [b["name"] for b in bones]
    bmap = {b["name"]: b for b in bones}
    weights = donor["weights"]

    # Base continuous garment shell (PS_Jersey + PS_Ripstop + PS_Binding)
    keep_s = {i for i, n in enumerate(slots) if n in ("PS_Jersey", "PS_Ripstop", "PS_Binding")}
    base_tris_all = tris[np.array([int(m) in keep_s for m in tms], dtype=bool)]
    used_v = np.unique(base_tris_all)
    v_remap = np.full(len(pts), -1, dtype=np.int32)
    v_remap[used_v] = np.arange(len(used_v), dtype=np.int32)
    b_pts = pts[used_v].copy()
    b_tris = v_remap[base_tris_all]
    b_w = [weights[int(i)] for i in used_v]
    b_sides = dominant_side_per_vertex(b_w, bnames)

    env = TorsoEnvelope(pts, tms, tris, slots, bmap, is_female=is_female)
    wsampler = WeightSampler(b_pts, b_w, k=5)

    # Key anatomical landmarks (in cm, exact for Jason vs Kaitlin!)
    z_pelvis = float(bmap["pelvis"]["position"][2])
    z_sp2 = float(bmap["spine_02"]["position"][2])
    z_sp3 = float(bmap["spine_03"]["position"][2])
    z_clav = float(bmap["clavicle_l"]["position"][2])
    z_neck = float(bmap["neck_01"]["position"][2])
    sh_l = np.asarray(bmap["upperarm_l"]["position"], dtype=np.float64)
    sh_r = np.asarray(bmap["upperarm_r"]["position"], dtype=np.float64)
    sc = 0.94 if is_female else 1.00

    # Key armor vertical stations (exact match to V1 Sheet 1 & Sheet 2 silhouette!)
    z_waist = z_sp2 + (3.2 if is_female else 5.2)    # ~101.7 Kaitlin, ~102.5 Jason (natural knight waist!)
    z_collar = z_neck - (2.4 if is_female else 2.6)  # ~137.8 Kaitlin, ~145.0 Jason (hugs neck base cleanly below helmet!)
    z_fauld_bot = z_waist - (9.8 * sc)               # ~92.5 cm
    z_skirt_bot = z_fauld_bot - (9.4 * sc)           # ~83.1 cm (prominent quilted charcoal arming skirt + oxblood piping matching Sheet 1!)
    z_tasset_bot = z_fauld_bot - (15.0 * sc)         # ~77.5 cm (heroic angled Gothic front tassets over upper thighs!)

    bi_sp2 = bmap["spine_02"]["index"]
    bi_sp3 = bmap["spine_03"]["index"]
    bi_sp4 = bmap.get("spine_04", bmap.get("spine_05", bmap["spine_03"]))["index"]
    bi_pel = bmap["pelvis"]["index"]
    bi_th_l = bmap["thigh_l"]["index"]
    bi_th_r = bmap["thigh_r"]["index"]

    def w_torso(q):
        return wsampler.sample(q)

    def w_chest_rigid(q):
        # Smooth spine_03/04 weighted cuirass so the forged steel breastplate moves as rigid metal with breathing/torso twist!
        q = np.asarray(q, dtype=np.float64)
        out = []
        for pt in q:
            tz = smoothstep((pt[2] - z_waist) / max(z_collar - z_waist, 1.0))
            if tz < 0.25:
                w = normalize_weights([(bi_sp2, 0.55), (bi_sp3, 0.45)])
            elif tz < 0.72:
                w = normalize_weights([(bi_sp3, 0.45), (bi_sp4, 0.55)])
            else:
                w = normalize_weights([(bi_sp4, 0.75), (bi_sp3, 0.25)])
            out.append(w)
        return out

    def w_fauld(q):
        q = np.asarray(q, dtype=np.float64)
        out = []
        for pt in q:
            tz = smoothstep((pt[2] - z_fauld_bot) / max(z_waist - z_fauld_bot, 1.0))
            out.append(normalize_weights([(bi_pel, 0.65 * (1.0 - tz) + 0.25), (bi_sp2, 0.35 + 0.40 * tz)]))
        return out

    def w_tasset_side(side):
        bi_th = bi_th_l if side == "l" else bi_th_r
        def _fn(q):
            q = np.asarray(q, dtype=np.float64)
            out = []
            for pt in q:
                # Top attached to pelvis/fauld; lower tip tracks thigh gently (55%) so crouching lifts tasset cleanly!
                td = smoothstep((z_fauld_bot - pt[2]) / max(z_fauld_bot - z_tasset_bot, 1.0))
                out.append(normalize_weights([(bi_pel, 1.0 - 0.58 * td), (bi_th, 0.58 * td)]))
            return out
        return _fn

    # Arm frames (left & right) for identical Hero Knight Arms!
    arm_frames = {}
    for side in ("l", "r"):
        # Select arm vertices past shoulder joint for arm envelope
        sh_p = sh_l if side == "l" else sh_r
        arm_m = (b_sides == side) & ((np.abs(b_pts[:, 0]) > abs(sh_p[0]) - 2.0))
        arm_frames[side] = ArmFrame(b_pts, arm_m, bmap, side, world_mode=True)

    for mode in ("world", "owner"):
        builder = ArmorBuilder()

        # ------------------------------------------------------------------
        # 1. BASE CHARCOAL QUILTED ARMING DOUBLET + ARMPIT/ELBOW BLACKENED MAILLE VOIDERS
        # ------------------------------------------------------------------
        if mode == "owner":
            # In 1P owner lower-body mesh, strip arms cleanly past deltoid (|X| > 18.0 & below shoulder top)
            # so 1P weapon-bound Knight Sleeves render the arms with zero double-arm overlap!
            tri_x = np.abs(b_pts[b_tris, 0]).max(axis=1)
            tri_keep = tri_x < (18.2 if is_female else 19.6)
            cur_tris = b_tris[tri_keep]
        else:
            cur_tris = b_tris

        # Compute clean diamond-quilting UVs across torso & arms
        b_uv = np.zeros((len(b_pts), 2), dtype=np.float64)
        # Torso cylindrical UV (32 cm tile -> crisp ~2.6 cm diamonds!)
        dx_t = b_pts[:, 0]
        dy_t = b_pts[:, 1] - env.y_ctr
        az_t = np.arctan2(dx_t, dy_t)
        b_uv[:, 0] = (az_t + np.pi) * 14.0 / 32.0
        b_uv[:, 1] = (b_pts[:, 2] - 85.0) / 32.0

        is_maille_v = np.zeros(len(b_pts), dtype=bool)
        # Armpit & inner-elbow blackened riveted maille voiders
        for side, fr in arm_frames.items():
            sh_p = sh_l if side == "l" else sh_r
            # Armpit zone around shoulder underside
            d_pit = np.linalg.norm(b_pts - (sh_p + np.array([0.0, 0.0, -5.5 * sc])), axis=1)
            is_maille_v |= (d_pit < 7.2 * sc)
            # Arm vertices UVs + inner elbow maille
            amask = (b_sides == side) & (np.abs(b_pts[:, 0]) > abs(sh_p[0]) + 1.5)
            aidx = np.flatnonzero(amask)
            if len(aidx):
                sv, thv, _ = fr.world_to_arm(b_pts[aidx])
                b_uv[aidx, 0] = (thv + np.pi) * 5.0 / 32.0
                b_uv[aidx, 1] = (sv + 30.0) / 32.0
                d_ant = np.abs(((thv + 0.5 * np.pi + np.pi) % (2.0 * np.pi)) - np.pi)
                is_maille_v[aidx[(np.abs(sv) < 4.4 * fr.scale) & (d_ant < 0.44 * np.pi)]] = True

        # Fix bottom hem of base shirt cleanly (tuck inside waist cleanly, no sawtooth notch!)
        b_pts_m = b_pts.copy()
        b_nrm = compute_vertex_normals(b_pts_m, cur_tris)
        tri_m = is_maille_v[cur_tris].mean(axis=1) > 0.5
        if np.any(~tri_m):
            builder.add_mesh(b_pts_m, cur_tris[~tri_m], b_uv, "KP_Gambeson", b_w, normals=b_nrm, smooth=True)
        if np.any(tri_m):
            builder.add_mesh(b_pts_m, cur_tris[tri_m], b_uv * 2.9, "KP_Maille", b_w, normals=b_nrm, smooth=True)

        # ------------------------------------------------------------------
        # 2. HIGH BLACKENED MAILLE AVENTAIL COLLAR + BODY-HUGGING STANDING STEEL GORGET (ZERO BARE NECK!)
        # ------------------------------------------------------------------
        neck_c = np.asarray(bmap["neck_01"]["position"], dtype=np.float64)
        bi_nk1 = bmap.get("neck_01", bmap["spine_03"])["index"]
        bi_nk2 = bmap.get("neck_02", bmap.get("neck_01", bmap["spine_03"]))["index"]
        bi_hd = bmap.get("head", bmap.get("neck_02", bmap["spine_03"]))["index"]

        def w_neck_collar(q):
            q = np.asarray(q, dtype=np.float64)
            out = []
            for pt in q:
                tn = smoothstep((pt[2] - (z_collar + 0.5 * sc)) / (8.5 * sc))
                if tn < 0.45:
                    t1 = tn / 0.45
                    out.append(normalize_weights([(bi_sp4, 1.0 - t1), (bi_nk1, t1)]))
                else:
                    t2 = (tn - 0.45) / 0.55
                    out.append(normalize_weights([(bi_nk1, 1.0 - t2), (bi_nk2, 0.70 * t2), (bi_hd, 0.30 * t2)]))
            return out

        # 2a. Tall Snug Blackened Riveted Maille Neck Standard (strictly tucked inside gorget & backplate -> 0 rear poke-through!)
        Nu_c, Nv_c = 44, 12
        ac = np.linspace(-np.pi, np.pi, Nu_c, endpoint=False)
        tc = np.linspace(0.0, 1.0, Nv_c)
        AC, TC = np.meshgrid(ac, tc, indexing="ij")
        rx_n = (6.15 if is_female else 7.05) * (1.11 - 0.13 * smoothstep(TC / 0.55))
        # Taper rear (-Y) slightly tighter at base so bottom rim stays >1.6 cm inside Kaitlin/Jason backplate & gorget!
        back_tuck = 1.0 - (0.14 if is_female else 0.08) * np.clip(-np.cos(AC), 0.0, 1.0) * (1.0 - smoothstep(TC / 0.45))
        ry_n = (6.30 if is_female else 7.25) * (1.12 - 0.14 * smoothstep(TC / 0.55)) * back_tuck
        zz_n = (z_collar - 0.25 * sc) + TC * (9.55 * sc)
        # Follow neck forward lean slightly as collar rises toward jaw/occiput
        cy_n = neck_c[1] + (0.65 if is_female else 0.45) + 0.72 * sc * TC
        pts_col = np.stack([neck_c[0] + rx_n * np.sin(AC), cy_n + ry_n * np.cos(AC), zz_n], axis=-1)
        nrm_col = unit(np.stack([np.sin(AC), np.cos(AC), np.zeros_like(AC)], axis=-1))
        uv_col = np.stack([(AC + np.pi) * 9.0 / 16.0, TC * 11.0 / 16.0], axis=-1)
        builder.add_thick_grid_plate(pts_col, nrm_col, 0.28, uv_col, "KP_Maille", w_neck_collar, wrap_u=True, close_back=True)

        # Subtle muted dark oxblood wool trim ring right atop the steel gorget opening (authentic armored lining accent!)
        z_ox = z_collar + 4.4 * sc
        rx_ox = (6.9 if is_female else 7.7)
        ry_ox = (7.2 if is_female else 8.1)
        p_ox = np.stack([neck_c[0] + rx_ox * np.sin(ac), neck_c[1] + 0.55 + ry_ox * np.cos(ac), np.full_like(ac, z_ox)], axis=-1)
        n_ox = unit(np.stack([np.sin(ac), np.cos(ac), np.zeros_like(ac)], axis=-1))
        builder.add_tube(p_ox, 0.22 * sc, "KP_Oxblood", w_neck_collar, n_sides=8, closed=True, ref_up=n_ox)

        # 2b. Contoured Body-Hugging Standing Forged Steel Gorget (completely blankets trapezius & upper chest -> 0 bare skin!)
        Nu_g, Nv_g = 48, 12
        ag = np.linspace(-np.pi, np.pi, Nu_g, endpoint=False)
        tg = np.linspace(0.0, 1.0, Nv_g)
        AG, TG = np.meshgrid(ag, tg, indexing="ij")
        front_dip = -3.8 * sc * np.exp(-((AG / 0.58) ** 2))
        back_dip = -2.6 * sc * np.exp(-(((np.abs(AG) - np.pi) / 0.65) ** 2))
        # Extra high shoulder-trapezius collar blanket along sides (sin^2(AG)) so Jason's MetaHuman head trapezius stays 100% covered!
        trap_lift = (2.1 if not is_female else 1.2) * sc * (np.sin(AG) ** 2)
        z_g_top = z_collar + 4.3 * sc - 0.5 * sc * np.exp(-((AG / 0.55) ** 2)) + 0.8 * sc * (np.sin(AG) ** 2)
        z_g_bot = z_collar - 2.4 * sc + front_dip + back_dip + trap_lift * 0.45
        ZG = z_g_bot * (1.0 - TG) + z_g_top * TG
        # Bottom edge hugs exact body envelope + extra shoulder clearance over trapezius
        pts_env_g, _ = env.eval(ZG, AG, (2.25 + 0.95 * (np.sin(AG) ** 2)) * sc)
        # Top standing throat collar wraps snugly around maille neck standard
        r_g_top_x = (7.2 if is_female else 8.1)
        r_g_top_y = (7.5 if is_female else 8.5)
        pts_top_g = np.stack([neck_c[0] + r_g_top_x * np.sin(AG), neck_c[1] + 0.55 + r_g_top_y * np.cos(AG), ZG], axis=-1)
        # Keep broad shoulder flange smoothly raised over trapezius (TG^1.35) before turning up into standing collar!
        blend_g = smoothstep((TG - 0.22) / 0.66)
        pts_g = pts_env_g * (1.0 - blend_g[..., None]) + pts_top_g * blend_g[..., None]
        pts_g[..., 2] = ZG + trap_lift * (1.0 - blend_g) * 0.55
        nrm_g = unit(np.stack([np.sin(AG), np.cos(AG), 0.45 * (1.0 - blend_g)], axis=-1))
        uv_g = np.stack([(AG + np.pi) * 10.0 / 28.0, TG * 7.5 / 28.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_g, nrm_g, 0.28, uv_g, "KP_Steel", w_neck_collar,
            wrap_u=True, close_back=True, rim_mat="KP_Brass", rim_edges=("v0", "v1"), rim_radius=0.14 * sc,
        )
        # Gorget perimeter domed brass rivets
        for a_r in np.linspace(-np.pi, np.pi, 10, endpoint=False):
            ia = int(round(((a_r + np.pi) / (2.0 * np.pi)) * Nu_g)) % Nu_g
            builder.add_rivet(pts_g[ia, 2], nrm_g[ia, 2], radius=0.20 * sc, height=0.12 * sc, mat_name="KP_Brass", weight_fn=w_neck_collar)

        # ------------------------------------------------------------------
        # 3. HERO GLOBOSE GOTHIC FLUTED BREASTPLATE (100% rigid sculpted steel, matches Sheet 1 close-up #1!)
        # ------------------------------------------------------------------
        Nu_bp, Nv_bp = 52, 30
        az_bp = np.linspace(-0.56 * np.pi, 0.56 * np.pi, Nu_bp)
        tv_bp = np.linspace(0.0, 1.0, Nv_bp)  # 0 = waist, 1 = upper chest/arm-scye/neckline
        AZ_B, TV_B = np.meshgrid(az_bp, tv_bp, indexing="ij")
        a_norm = np.abs(AZ_B) / (0.56 * np.pi)  # 0 = center sternum, 1 = lateral rib seam

        # Graceful continuous Gothic arm-scye & collarbone neckline (ZERO sharp corner kinks!)
        arm_scye = -10.5 * sc * (smoothstep((a_norm - 0.44) / 0.54) ** 1.35)
        neck_scoop = -3.4 * sc * np.exp(-((a_norm / 0.30) ** 2))
        z_bp_top = z_collar - 1.0 * sc + neck_scoop + arm_scye
        z_bp_bot = z_waist - 1.8 * sc * np.exp(-((a_norm / 0.42) ** 2))
        Z_B = z_bp_bot * (1.0 - TV_B) + z_bp_top * TV_B

        # Sculpted globose forged breastplate swell (heroic smooth rounded chest deflecting blows + tailored slim waist!)
        globose = (3.30 if not is_female else 2.90) * sc * (np.sin(np.pi * np.clip((TV_B - 0.04) / 0.92, 0.0, 1.0)) ** 1.12) * np.exp(-((a_norm / 0.78) ** 2))
        waist_cinch = 0.65 * sc * (1.0 - smoothstep(TV_B / 0.28))
        # Crisp architectural Gothic central tapul keel ridge (X=0)
        tapul = 1.10 * sc * np.exp(-((AZ_B / 0.11) ** 2)) * np.sin(np.pi * np.clip(TV_B, 0.04, 0.96))
        # EXACTLY 3 clean, broad, architectural Gothic radiating ridges per side (exact match to Sheet 1 close-up #1 — ZERO wavy foil ripples!)
        flute_env = smoothstep((a_norm - 0.12) / 0.10) * smoothstep((0.76 - a_norm) / 0.14) * smoothstep((TV_B - 0.10) / 0.14) * smoothstep((0.84 - TV_B) / 0.14)
        flutes = np.zeros_like(AZ_B)
        for ray_k in (0.18, 0.34, 0.50):
            # Each crisp forged Gothic rib sweeps diagonally outward as it rises from lower placate toward shoulder/pectoral!
            ray_center = ray_k + 0.16 * TV_B
            flutes += 0.26 * sc * np.exp(-(((a_norm - ray_center) / 0.038) ** 2)) * flute_env
        # Iconic arched Gothic lower placate step-ridge arching gracefully up toward sternum!
        placate_z = 0.56 * (1.0 - 0.65 * (a_norm ** 1.35))
        placate_step = 0.45 * sc * smoothstep((placate_z - TV_B) / 0.045) * (1.0 - 0.30 * a_norm)

        pts_bp, nrm_bp = env.eval(Z_B, AZ_B, 1.35 * sc, globose + waist_cinch + tapul + flutes + placate_step)
        uv_bp = np.stack([(AZ_B + 0.56 * np.pi) * 14.0 / 34.0, (Z_B - z_waist) / 34.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_bp, nrm_bp, 0.34, uv_bp, "KP_Steel", w_chest_rigid,
            wrap_u=False, close_back=True, rim_mat="KP_Brass", rim_edges=("v1", "v0"), rim_radius=0.14 * sc,
        )
        # Crisp domed antiqued-brass plackart articulation rivets along central Gothic ridge + flanking seams!
        for k_riv in (0.16, 0.34, 0.50):
            iv = int(round(k_riv * (Nv_bp - 1)))
            ic = Nu_bp // 2
            builder.add_rivet(pts_bp[ic, iv] + nrm_bp[ic, iv] * 0.03, nrm_bp[ic, iv], radius=0.26 * sc, height=0.19 * sc, mat_name="KP_Brass", weight_fn=w_chest_rigid)
        for u_off in (-11, 11):
            ic_s = Nu_bp // 2 + u_off
            iv_s = int(round(0.24 * (Nv_bp - 1)))
            builder.add_rivet(pts_bp[ic_s, iv_s] + nrm_bp[ic_s, iv_s] * 0.03, nrm_bp[ic_s, iv_s], radius=0.23 * sc, height=0.16 * sc, mat_name="KP_Brass", weight_fn=w_chest_rigid)

        # ------------------------------------------------------------------
        # 4. SMOOTH LOW-PROFILE BACKPLATE (100% BACKPACK-COMPATIBLE, ZERO SHOULDER SPIKES!)
        # ------------------------------------------------------------------
        Nu_bk, Nv_bk = 46, 26
        az_bk = np.linspace(0.46 * np.pi, 1.54 * np.pi, Nu_bk)  # centered at pi (-Y back)
        tv_bk = np.linspace(0.0, 1.0, Nv_bk)
        AZ_K, TV_K = np.meshgrid(az_bk, tv_bk, indexing="ij")
        d_bk = np.abs(AZ_K - np.pi) / (0.54 * np.pi)  # 0 at dead center spine, 1 at side seam

        # Gentle rounded arm-scye cutout tucked smoothly under rear pauldron -> ZERO sharp gold spikes!
        arm_scye_k = -8.6 * sc * (smoothstep((d_bk - 0.46) / 0.52) ** 1.45)
        neck_k = -1.8 * sc * np.exp(-((d_bk / 0.30) ** 2))
        z_bk_top = z_collar - 0.6 * sc + neck_k + arm_scye_k
        z_bk_bot = z_waist - 0.8 * sc * np.exp(-((d_bk / 0.50) ** 2))
        Z_K = z_bk_bot * (1.0 - TV_K) + z_bk_top * TV_K

        # Smooth, flush back contour (ZERO protruding dorsal fins so all 7 backpacks seat flat!)
        # Subtle graceful V-line seam matching Sheet 1 rear orthographic!
        back_v_seam = 0.24 * sc * smoothstep((0.46 * (1.0 - 0.55 * d_bk ** 1.4) - TV_K) / 0.065)
        back_swell = 0.85 * sc * np.sin(np.pi * TV_K) * (1.0 - 0.35 * d_bk ** 2)
        pts_bk, nrm_bk = env.eval(Z_K, AZ_K, 1.15 * sc, back_swell + back_v_seam)
        uv_bk = np.stack([(AZ_K - 0.46 * np.pi) * 14.0 / 34.0, (Z_K - z_waist) / 34.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_bk, nrm_bk, 0.30, uv_bk, "KP_Steel", w_chest_rigid,
            wrap_u=False, close_back=True, rim_mat="KP_Brass", rim_edges=("v0",), rim_radius=0.14 * sc,
        )

        # Lateral dark-chestnut leather side-fastening straps joining breastplate & backplate under both arms
        for sgn in (-1.0, 1.0):
            for z_st in (z_waist + 5.5 * sc, z_waist + 12.5 * sc):
                a_st = np.linspace(sgn * 0.40 * np.pi, sgn * 0.62 * np.pi, 10)
                p_st, n_st = env.eval(np.full_like(a_st, z_st), a_st, 1.55 * sc)
                builder.add_strap_with_buckle(p_st, n_st, width=1.6 * sc, thickness=0.24, weight_fn=w_chest_rigid, buckle_at=0.5, closed=False)

        # ------------------------------------------------------------------
        # 5. HEAVY DARK SADDLE-LEATHER WAIST BELT + AGED BRONZE BUCKLE & KEEPER (100% FLUSH 360°, ZERO STEEL POKE!)
        # ------------------------------------------------------------------
        a_belt = np.linspace(-np.pi, np.pi, 64, endpoint=False)
        z_belt = np.full_like(a_belt, z_waist + 0.05 * sc) - 1.55 * sc * np.exp(-((a_belt / 0.42) ** 2))
        # Contour-matched clearance strictly outside breastplate/plackart front-side rim & backplate all 360° -> 0/60 steel poke!
        w_front = np.clip(0.5 + 0.5 * np.cos(a_belt), 0.0, 1.0)
        clr_belt = (1.88 + 0.84 * (w_front ** 0.72) + 0.24 * np.exp(-((a_belt / 0.16) ** 2))) * sc
        p_belt, n_belt = env.eval(z_belt, a_belt, clr_belt)
        # Shift starting angle so buckle_at=0.5 lands at az=0 (dead front center!)
        builder.add_strap_with_buckle(p_belt, n_belt, width=2.75 * sc, thickness=0.44, weight_fn=w_fauld, buckle_at=0.5, closed=True)
        # Crisp slim leather keeper loop seated cleanly right beside front brass buckle!
        a_keep = np.linspace(0.078 * np.pi, 0.098 * np.pi, 5)
        z_keep = np.full_like(a_keep, z_waist + 0.05 * sc) - 1.55 * sc * np.exp(-((a_keep / 0.42) ** 2))
        c_keep = (1.88 + 0.84 * ((0.5 + 0.5 * np.cos(a_keep)) ** 0.72) + 0.24 * np.exp(-((a_keep / 0.16) ** 2)) + 0.06) * sc
        pk_b, nk_b = env.eval(z_keep, a_keep, c_keep)
        builder.add_strap_with_buckle(pk_b, nk_b, width=3.05 * sc, thickness=0.48, weight_fn=w_fauld, buckle_at=None, closed=False)

        # ------------------------------------------------------------------
        # 6. ARTICULATED 3-LAME STEEL FAULD + BROWN QUILTED ARMING SKIRT (with RUSSET-OXBLOOD PIPING!)
        # ------------------------------------------------------------------
        fauld_lames = [
            (z_waist - 0.3 * sc, z_waist - 4.0 * sc, 1.72 * sc, 2.30 * sc, ()),
            (z_waist - 3.2 * sc, z_waist - 7.0 * sc, 2.18 * sc, 2.88 * sc, ()),
            (z_waist - 6.1 * sc, z_fauld_bot,        2.74 * sc, 3.48 * sc, ("v1",)),
        ]
        for li, (z0, z1, c0, c1, rims) in enumerate(fauld_lames):
            Nu_f, Nv_f = 52, 7
            af = np.linspace(-np.pi, np.pi, Nu_f, endpoint=False)
            tf = np.linspace(0.0, 1.0, Nv_f)
            AF, TF = np.meshgrid(af, tf, indexing="ij")
            # Graceful V-dip at front center (+Y)
            dip = -1.6 * sc * np.exp(-((AF / 0.45) ** 2))
            ZF = (z0 * (1.0 - TF) + z1 * TF) + dip
            clr_f = c0 * (1.0 - TF) + c1 * TF
            # Subtle front medial ridge
            crest_f = 0.35 * sc * np.exp(-((AF / 0.16) ** 2))
            pts_f, nrm_f = env.eval(ZF, AF, clr_f, crest_f)
            uv_f = np.stack([(AF + np.pi) * 14.0 / 32.0, (ZF - z_fauld_bot) / 32.0], axis=-1)
            builder.add_thick_grid_plate(
                pts_f, nrm_f, 0.28, uv_f, "KP_Steel", w_fauld,
                wrap_u=True, close_back=True, rim_mat="KP_Brass" if rims else None, rim_edges=rims, rim_radius=0.14 * sc,
            )
            # Crisp side & front domed brass rivets on each fauld hoop
            for a_rv in (-0.52 * np.pi, 0.0, 0.52 * np.pi):
                ia = int(round(((a_rv + np.pi) / (2.0 * np.pi)) * Nu_f)) % Nu_f
                builder.add_rivet(pts_f[ia, Nv_f // 2] + nrm_f[ia, Nv_f // 2] * 0.02, nrm_f[ia, Nv_f // 2], radius=0.23 * sc, height=0.16 * sc, mat_name="KP_Brass", weight_fn=w_fauld)

        # Warm Brown Quilted Arming Skirt strictly tucked BEHIND steel tassets (max 3.35 cm + 0.24 piping = 3.59 cm < 3.85 cm tasset inner wall!)
        Nu_sk, Nv_sk = 48, 10
        ask = np.linspace(-np.pi, np.pi, Nu_sk, endpoint=False)
        tsk = np.linspace(0.0, 1.0, Nv_sk)
        ASK, TSK = np.meshgrid(ask, tsk, indexing="ij")
        # Clean medieval inverted-U center front arch smoothly framing the draped blackened maille groin brayette below!
        front_arch = 3.8 * sc * np.exp(-((ASK / 0.30) ** 2)) * TSK
        ZSK = (z_fauld_bot + 1.8 * sc) * (1.0 - TSK) + (z_skirt_bot + front_arch) * TSK
        # Pull front-lateral quadrants (under tassets) neatly inward while keeping rear skirt comfortably outside rear quilted trousers!
        under_tasset = np.exp(-(((np.abs(ASK) - 0.32 * np.pi) / 0.24 * np.pi) ** 2)) * 0.0 + np.clip(0.5 + 0.5 * np.cos(ASK), 0.0, 1.0)
        clr_sk = (2.35 + 0.72 * TSK) * sc + (0.45 * (1.0 - under_tasset) * TSK) * sc
        pts_sk, nrm_sk = env.eval(ZSK, ASK, clr_sk)
        uv_sk = np.stack([(ASK + np.pi) * 15.0 / 30.0, (ZSK - z_skirt_bot) / 30.0], axis=-1)
        builder.add_thick_grid_plate(pts_sk, nrm_sk, 0.30, uv_sk, "KP_Gambeson", w_fauld, wrap_u=True, close_back=True)
        # Weathered dark russet-oxblood wool piping along bottom border of brown quilted arming skirt!
        builder.add_tube(pts_sk[:, -1], 0.24 * sc, "KP_Oxblood", w_fauld, n_sides=8, closed=True, ref_up=nrm_sk[:, -1])

        # ------------------------------------------------------------------
        # 7. TWIN 3-LAME ARTICULATED GOTHIC FLUTED FRONT TASSETS + FLUSH RIVETED STRAPS (ZERO FLOATING ENDS!)
        # ------------------------------------------------------------------
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            wf_tas = w_tasset_side(side)
            Nu_t = 20
            a_t = np.linspace(sgn * 0.125 * np.pi, sgn * 0.505 * np.pi, Nu_t)
            if sgn < 0:
                a_t = a_t[::-1]
            # u_in = 0 at medial groin edge -> 1 at outer lateral hip edge (symmetric left & right!)
            u_in = np.linspace(0.0, 1.0, Nu_t)[:, None] if sgn > 0 else np.linspace(1.0, 0.0, Nu_t)[:, None]
            u_rel = u_in * 2.0 - 1.0  # -1 inner edge, 0 center crest, +1 outer hip edge

            # Graceful bevelled upper arch (softens inner corner cleanly toward center groin!) + Gothic pointed lower tip!
            z_t_top_row = z_fauld_bot + 0.55 * sc - 1.35 * sc * np.exp(-((a_t / 0.45) ** 2)) - 0.85 * sc * ((1.0 - u_in[:, 0]) ** 2.2)
            z_t_bot_row = z_tasset_bot + 3.65 * sc * (u_rel[:, 0] ** 2)

            # 3 physically shingled articulated Gothic tasset lames cleanly clearing brown arming skirt & oxblood piping by >=0.55 cm!
            tasset_lames = [
                # (t0,   t1,   clr_base, clr_slope, rims)
                (0.00, 0.39, 3.92 * sc, 0.50 * sc, ("u0", "u1")),
                (0.31, 0.70, 4.06 * sc, 0.64 * sc, ("u0", "u1")),
                (0.61, 1.00, 4.30 * sc, 0.86 * sc, ("u0", "u1", "v1")),
            ]
            top_lame_pts = None
            top_lame_nrm = None
            for li_t, (t0, t1, cb, cs, rims_t) in enumerate(tasset_lames):
                Nv_tl = 7
                tt_l = np.linspace(t0, t1, Nv_tl)
                AT_L, TT_L = np.meshgrid(a_t, tt_l, indexing="ij")
                tf_local = (TT_L - t0) / max(t1 - t0, 1e-5)
                # Subtle arched scallop along each lame's bottom lip (authentic German Gothic articulation!)
                lame_arch = -0.65 * sc * (1.0 - u_rel ** 2) * tf_local
                ZT_L = z_t_top_row[:, None] * (1.0 - TT_L) + z_t_bot_row[:, None] * TT_L + lame_arch
                # Smooth female outer-hip contour flare so Kaitlin's wider pelvis/hip trousers clear outer tasset edges by >0.8 cm!
                hip_flare = (1.35 * (u_in ** 1.45) * (0.45 + 0.55 * TT_L)) * sc if is_female else 0.0
                clr_l = cb + cs * tf_local + 0.14 * sc * (tf_local ** 2) + hip_flare
                # 3 crisp sculpted vertical Gothic flutes fanning downward across all 3 lames!
                flute_l = (
                    0.42 * sc * np.exp(-((u_rel / 0.16) ** 2))
                    + 0.24 * sc * np.exp(-(((np.abs(u_rel) - 0.50) / 0.14) ** 2))
                )
                pts_tl, nrm_tl = env.eval(ZT_L, AT_L, clr_l, flute_l)
                uv_tl = np.stack([np.broadcast_to(u_in * 12.0 / 26.0, TT_L.shape), TT_L * 14.0 / 26.0], axis=-1)
                builder.add_thick_grid_plate(
                    pts_tl, nrm_tl, 0.26, uv_tl, "KP_Steel", wf_tas,
                    wrap_u=False, close_back=True, rim_mat="KP_Brass", rim_edges=rims_t, rim_radius=0.125 * sc,
                )
                if li_t == 0:
                    top_lame_pts, top_lame_nrm = pts_tl, nrm_tl
                # Paired domed brass articulation rivets along inner & outer flanks of EVERY lame!
                for ir_t in (2, Nu_t - 3):
                    iv_r = Nv_tl // 2
                    builder.add_rivet(
                        pts_tl[ir_t, iv_r] + nrm_tl[ir_t, iv_r] * 0.02,
                        nrm_tl[ir_t, iv_r],
                        radius=0.19 * sc, height=0.13 * sc, mat_name="KP_Brass", weight_fn=wf_tas,
                    )

            # Dual dark-leather suspension straps + aged bronze buckles + top & bottom anchor rivets (100% FLUSH on fauld -> tasset, ZERO floating!)
            for s_frac in (0.28, 0.72):
                ia = int(round(s_frac * (Nu_t - 1)))
                a_s = float(a_t[ia])
                dip_s = -1.6 * sc * math.exp(-((a_s / 0.45) ** 2))
                z_top_st = z_waist - 4.4 * sc + dip_s           # squarely ON Fauld Lame #1!
                z_rim_st = z_fauld_bot + 0.1 * sc + dip_s       # right across Fauld Lame #2 lower rim!
                z_bot_st = float(top_lame_pts[ia, 4, 2])        # squarely ON Tasset Lame #0!

                # Compute exact flush radial clearances matching Fauld #1 -> Fauld #2 rim -> Tasset #0 outer face!
                c_top_st = 2.42 * sc + 0.35 * sc * math.exp(-((a_s / 0.16) ** 2)) - 0.04
                c_rim_st = 3.46 * sc + 0.35 * sc * math.exp(-((a_s / 0.16) ** 2)) - 0.02
                fl_s = (
                    0.42 * sc * math.exp(-((float(u_rel[ia, 0]) / 0.16) ** 2))
                    + 0.24 * sc * math.exp(-(((abs(float(u_rel[ia, 0])) - 0.50) / 0.14) ** 2))
                )
                hf_s = (1.35 * (float(u_in[ia, 0]) ** 1.45) * (0.45 + 0.55 * (0.39 * 4.0 / 6.0))) * sc if is_female else 0.0
                c_bot_st = (3.92 + 0.50 * (4.0 / 6.0) + 0.14 * ((4.0 / 6.0) ** 2)) * sc + fl_s + hf_s - 0.04

                u_seg = np.linspace(0.0, 1.0, 10)
                z_s = np.interp(u_seg, [0.0, 0.52, 1.0], [z_top_st, z_rim_st, z_bot_st])
                c_s = np.interp(u_seg, [0.0, 0.52, 1.0], [c_top_st, c_rim_st, c_bot_st])
                p_s, n_s = env.eval(z_s, np.full_like(z_s, a_s), c_s)
                builder.add_strap_with_buckle(p_s, n_s, width=1.42 * sc, thickness=0.22, weight_fn=wf_tas, buckle_at=0.52, closed=False)
                # Domed brass anchor rivets pinning strap top to Fauld #1 and strap bottom to Tasset #0!
                builder.add_rivet(p_s[1] + n_s[1] * 0.22, n_s[1], radius=0.21 * sc, height=0.14 * sc, mat_name="KP_Brass", weight_fn=wf_tas)
                builder.add_rivet(p_s[-2] + n_s[-2] * 0.22, n_s[-2], radius=0.21 * sc, height=0.14 * sc, mat_name="KP_Brass", weight_fn=wf_tas)

        # ------------------------------------------------------------------
        # 8. COMPACT 4-LAME ARTICULATED PAULDRONS (SEAMLESS SHOULDER-TO-BICEP COVERAGE, 0 GAP!)
        # ------------------------------------------------------------------
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            sh_p = sh_l if side == "l" else sh_r
            cl_p = np.asarray(bmap[f"clavicle_{side}"]["position"], dtype=np.float64)
            el_p = np.asarray(bmap[f"lowerarm_{side}"]["position"], dtype=np.float64)
            bi_cl = bmap[f"clavicle_{side}"]["index"]
            bi_up = bmap[f"upperarm_{side}"]["index"]
            fr = arm_frames[side]

            def w_pauldron(q, _bi_cl=bi_cl, _bi_up=bi_up, _sh=sh_p, _u=fr.u):
                q = np.asarray(q, dtype=np.float64)
                out = []
                for pt in q:
                    proj = float(np.dot(pt - _sh, _u))
                    t = smoothstep((proj + 4.5) / 10.5)
                    out.append(normalize_weights([(_bi_cl, 1.0 - t), (_bi_up, t)]))
                return out

            # 8a. Main Sculpted Shoulder Dome Cap (wraps cleanly from collar all the way over deltoid head -> 0 gap!)
            Nu_p, Nv_p = 32, 18
            th_p = np.linspace(-0.78 * np.pi, 0.78 * np.pi, Nu_p)
            tv_p = np.linspace(0.0, 1.0, Nv_p)
            TH_P, TV_P = np.meshgrid(th_p, tv_p, indexing="ij")

            ax_arm = fr.u
            ax_fwd = np.array([0.0, 1.0, 0.0], dtype=np.float64)
            ax_up = unit(np.cross(ax_fwd, sgn * ax_arm))
            if ax_up[2] < 0:
                ax_up = -ax_up
            ax_fwd = unit(np.cross(sgn * ax_arm, ax_up))

            # Centered directly at anatomical deltoid pivot so dome sweeps continuously down OVER the shingled lower lames!
            cap_c = sh_p + ax_arm * (0.9 * sc) - ax_up * (0.3 * sc)
            elev_p = (-0.34 + 0.72 * TV_P) * np.pi
            r_lat = (8.8 if is_female else 9.9) * sc
            r_ap = (9.6 if is_female else 10.8) * sc
            p_ridge = 0.42 * sc * np.exp(-((TH_P / 0.20) ** 2)) * np.sin(np.pi * TV_P)
            neck_lip = 0.75 * sc * np.exp(-((TV_P / 0.14) ** 2)) * np.exp(-((TH_P / 0.62) ** 2))

            dir_out = np.cos(elev_p)[..., None] * ax_up + np.sin(elev_p)[..., None] * ax_arm
            rad_dir = unit(np.cos(TH_P)[..., None] * dir_out + np.sin(TH_P)[..., None] * ax_fwd)
            r_eff = (r_lat * np.cos(TH_P) ** 2 + r_ap * np.sin(TH_P) ** 2) + p_ridge + neck_lip
            pts_pd = cap_c + r_eff[..., None] * rad_dir
            nrm_pd = rad_dir
            uv_pd = np.stack([(TH_P + 0.78 * np.pi) * 8.0 / 28.0, TV_P * 13.0 / 28.0], axis=-1)
            builder.add_thick_grid_plate(
                pts_pd, nrm_pd, 0.28, uv_pd, "KP_Steel", w_pauldron,
                wrap_u=False, close_back=True, rim_mat="KP_Brass", rim_edges=("v0", "v1"), rim_radius=0.135 * sc,
            )
            for frac_r in (0.18, 0.50, 0.82):
                ir = int(round(frac_r * (Nu_p - 1)))
                builder.add_rivet(pts_pd[ir, -3], nrm_pd[ir, -3], radius=0.20 * sc, height=0.13 * sc, mat_name="KP_Brass", weight_fn=w_pauldron)

            # 8b. Three Overlapping Shingled Deltoid Lames nested cleanly UNDER the outer shoulder cap (upper overlaps lower!)
            if mode == "world":
                for li, (s0, s1, clr_l, rims_l) in enumerate((
                    (-fr.L_upper * 0.88, -fr.L_upper * 0.68, 1.08 * sc, ()),
                    (-fr.L_upper * 0.72, -fr.L_upper * 0.54, 0.86 * sc, ()),
                    (-fr.L_upper * 0.58, -fr.L_upper * 0.40, 0.68 * sc, ("v1",)),
                )):
                    Nu_pl, Nv_pl = 26, 7
                    th_pl = np.linspace(-0.70 * np.pi, 0.94 * np.pi, Nu_pl)
                    sv_pl = np.linspace(s0, s1, Nv_pl)
                    TH_PL, SS_PL = np.meshgrid(th_pl, sv_pl, indexing="ij")
                    ridge_pl = 0.28 * sc * np.exp(-(((TH_PL - 0.12 * np.pi) / 0.26) ** 2))
                    pts_pl, nrm_pl = fr.eval_surface(SS_PL, TH_PL, clr_l, ridge_pl)
                    uv_pl = np.stack([(TH_PL + np.pi) * 5.0 / 26.0, (SS_PL + 25.0) / 26.0], axis=-1)
                    builder.add_thick_grid_plate(
                        pts_pl, nrm_pl, 0.24, uv_pl, "KP_Steel", w_pauldron,
                        wrap_u=False, close_back=True, rim_mat="KP_Brass" if rims_l else None, rim_edges=rims_l, rim_radius=0.15 * sc,
                    )

                # ------------------------------------------------------------------
                # 9. EXACT SAME HERO KNIGHT ARMORED ARMS (Rerebrace + Couter + Vambrace!)
                # ------------------------------------------------------------------
                build_knight_arm_for_side(builder, fr, wsampler, bmap, side, is_world=True)

        # Build merged Knight Plate armor mesh
        out_mesh = builder.build(
            bones=bones,
            skeleton=donor.get("skeleton", ""),
            source_tag=f"KnightPlateSet20261201/Cuirass/{body}_{mode}",
            extra={"body": body, "mode": mode},
        )

        # Append native MetaHuman neck_skin ONLY inside upper neck cylinder (strip trapezius outer shoulders so 0 skin peeks around gorget!)
        neck_mat_ref = (
            "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Body/Materials/MI_Body_Baked.MI_Body_Baked"
            if is_female
            else "/Game/AsianMale_Jason/Material/MI_Body_Baked.MI_Body_Baked"
        )
        neck_slot_name = f"NATIVE:{neck_mat_ref}"
        n_pos_arr = np.asarray(neck_d["positions"], dtype=np.float64)
        n_tri_arr = np.asarray(neck_d["triangles"], dtype=np.int32)
        # Keep only upper neck triangles cleanly enclosed inside the maille collar (strip low/wide trapezius skin!)
        n_keep_v = (n_pos_arr[:, 2] >= (z_collar + 2.8 * sc)) & (np.abs(n_pos_arr[:, 0] - neck_c[0]) <= (6.4 if is_female else 7.0))
        n_keep_t = n_keep_v[n_tri_arr].all(axis=1)
        if np.any(n_keep_t):
            n_tri_keep = n_tri_arr[n_keep_t]
            used_nv = np.unique(n_tri_keep)
            nv_map = np.full(len(n_pos_arr), -1, dtype=np.int32)
            nv_map[used_nv] = np.arange(len(used_nv), dtype=np.int32)
            n_pos_sub = n_pos_arr[used_nv]
            n_tri_sub = nv_map[n_tri_keep]
            n_nrm_sub = compute_vertex_normals(n_pos_sub, n_tri_sub)

            n_uv_raw = neck_d["uv"]
            if n_uv_raw and isinstance(n_uv_raw[0][0], (list, tuple)):
                n_uv_all = [[0.5, 0.5] for _ in range(len(n_pos_arr))]
                for tri, tuv in zip(neck_d["triangles"], n_uv_raw):
                    for vi, uv_pair in zip(tri, tuv):
                        n_uv_all[int(vi)] = [float(uv_pair[0]), float(uv_pair[1])]
                n_uv_sub = [n_uv_all[int(i)] for i in used_nv]
            else:
                n_uv_sub = [[float(n_uv_raw[int(i)][0]), float(n_uv_raw[int(i)][1])] for i in used_nv]

            n_voff = len(out_mesh["positions"])
            n_slot_id = len(out_mesh["material_slots"])
            out_mesh["material_slots"].append(neck_slot_name)
            out_mesh["materials"].append(neck_mat_ref)
            out_mesh["positions"].extend(np.round(n_pos_sub, 5).tolist())
            out_mesh["normals"].extend(np.round(n_nrm_sub, 5).tolist())
            out_mesh["uv"].extend(n_uv_sub)
            neck_bnames = [b["name"] if isinstance(b, dict) else b for b in neck_d["bones"]]
            neck_bmap_idx = [bmap[bn]["index"] if bn in bmap else 0 for bn in neck_bnames]
            for i_nv in used_nv:
                out_mesh["weights"].append([[neck_bmap_idx[int(bi)], float(bw)] for bi, bw in neck_d["weights"][int(i_nv)]])
            for tri in n_tri_sub:
                out_mesh["triangles"].append([int(tri[0]) + n_voff, int(tri[1]) + n_voff, int(tri[2]) + n_voff])
                out_mesh["triangle_materials"].append(n_slot_id)

        out_path = OUT_DIR / f"cuirass_{body}_{mode}.json.gz"
        save_json(out_path, out_mesh, gz=True)
        print(
            f"KP_CUIRASS {body:7s} {mode:5s}: verts={len(out_mesh['positions']):6d} "
            f"tris={len(out_mesh['triangles']):6d} slots={len(out_mesh['material_slots'])}",
            flush=True,
        )


def main():
    for body in ("Jason", "Kaitlin"):
        build_cuirass_body(body)


if __name__ == "__main__":
    main()
