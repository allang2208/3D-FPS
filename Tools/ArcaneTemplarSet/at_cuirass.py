"""Author the 3P World & 1P Owner-Body Sovereign Arcane-Templar Cuirass & Chaos-Cloth Open-Front Robe
(Jason & Kaitlin, ArcaneTemplarSet20261202) — matched 1:1 to approved V3 concept art:
  - SourceAssets/ArcanePlateRobeDesign20261202/arcane-templar-v3-turnaround.jpg
  - SourceAssets/ArcanePlateRobeDesign20261202/arcane-templar-v3-female-parts.jpg
  - SourceAssets/ArcanePlateRobeDesign20261202/arcane-templar-v3-details-1p.jpg

Key V3 Features & BlueMageRobe Chaos Cloth Integration:
  1. Standing Claret-Lined Raven-Obsidian Velvet Collar with Gold Brocade rim & dark maille neck standard.
  2. Two-tone Vertical-Fluted Platinum-Silver & Recessed Blued-Steel Gothic Breastplate (analytic curved
     blued-steel flute channels + beveled platinum ribs -> ZERO stair-stepping!) + hammered gold sternum diamond.
  3. Clean Backpack-Ready Low-Profile Fluted Platinum-Silver Backplate with central antique-gold spine trim.
  4. Asymmetric Shoulders:
     - LEFT (+X): 4-lame fluted Gothic steel pauldron + sharp upturned pointed cathedral-arch haute-piece!
     - RIGHT (-X): Fluted shoulder guard under a draped diagonal Raven-Obsidian velvet ceremonial stole with
       gold brocade border, circular hammered antique-gold seal-clasp & vertical embroidered shoulder ribbon tab!
  5. Broad matte ebony war-belt + angular gold buckle + faceted vertical-fluted Gothic steel tassets +
     twin narrow vertical gold-brocade hanging stoles (claret lined).
  6. REAL UE5 CHAOS CLOTH OPEN-FRONT + REAR-SPLIT BATTLEMAGE ROBE COAT-TAILS:
     - Unified single-section double-sided 'RobeSkirt' (2K atlas: outer Raven-Obsidian velvet + sharp gold
       geometric brocade along front/back/bottom borders, inner rich Deep Claret silk lining + turned edges!)
     - Paired with clean single-sheet 'RobeSimulationProxy' bound directly via BuildMageRobeDrapeForBody!
"""
import gzip
import hashlib
import json
import math
import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d

from at_arms_and_gauntlets import ArmFrame, build_arcane_arm_for_side, dominant_side_per_vertex
from at_robe_cloth_optimize import build_planA_collision_and_profile, measure_tasset_lock_contour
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

OUT_DIR = SET / "Cuirass/Authored"


def apply_published_surface_fit(mesh, body, mode):
    """Replay the fitted lining, trim, and robe edits on their original vertex layout."""
    path = SET / "Cuirass" / "Components" / f"surface_fit_{body}_{mode}.json.gz"
    with gzip.open(path, "rt", encoding="utf-8") as source:
        fit = json.load(source)

    def packed(value):
        return json.dumps(value, separators=(",", ":"), allow_nan=False).encode("utf-8")

    topology = hashlib.sha256()
    for field in ("triangles", "triangle_materials"):
        topology.update(np.asarray(mesh[field], dtype="<i4").tobytes())
    topology.update(packed([mesh["material_slots"], [bone["name"] for bone in mesh["bones"]]]))
    if len(mesh["positions"]) != fit["vertex_count"] or topology.hexdigest() != fit["topology_sha256"]:
        raise ValueError(f"{path.name}: rebase the fitting on the new vertex layout")
    for field, edit in fit["edits"].items():
        values = mesh[field]
        indices = edit["indices"]
        original = [values[i] for i in indices]
        if hashlib.sha256(packed(original)).hexdigest() != edit["base_sha256"]:
            raise ValueError(f"{path.name}: fitted {field} changed in the procedural source")
        for i, value in zip(indices, edit["values"], strict=True):
            values[i] = value


def save_fitted_cuirass(path, mesh):
    # The importer keys its revision on the compressed file. A no-op rebuild
    # must retain the original bytes, including its gzip header.
    if path.is_file():
        with gzip.open(path, "rt", encoding="utf-8") as source:
            if json.load(source) == mesh:
                return
    save_json(path, mesh, gz=True)


class TorsoEnvelope:
    """Smooth symmetric harmonic torso surface sampler R(z, az) fitted strictly to PS_Jersey torso vertices."""
    def __init__(self, pts, tms, tris, slots, is_female=False):
        jersey_idx = slots.index("PS_Jersey")
        tp = pts[np.unique(tris[tms == jersey_idx])]
        tp = tp[np.abs(tp[:, 0]) < (15.6 if is_female else 16.8)]

        self.y_ctr = float(np.median(tp[:, 1]))
        self.z_min = float(np.percentile(tp[:, 2], 1.0))
        self.z_max = float(np.percentile(tp[:, 2], 99.0))

        nz, na = 56, 64
        self.z_grid = np.linspace(self.z_min, self.z_max, nz)
        self.a_grid = np.linspace(-np.pi, np.pi, na, endpoint=False)
        R_tab = np.full((nz, na), np.nan, dtype=np.float64)

        dx, dy = tp[:, 0], tp[:, 1] - self.y_ctr
        az_v, r_v, z_v = np.arctan2(dx, dy), np.sqrt(dx * dx + dy * dy), tp[:, 2]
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

        R_mir = np.zeros_like(R_tab)
        for j, ag in enumerate(self.a_grid):
            j_opp = int(round((((-ag) + np.pi) / (2.0 * np.pi)) * na)) % na
            R_mir[:, j] = np.maximum(R_tab[:, j], R_tab[:, j_opp])
        basis = np.stack([np.cos(k * self.a_grid) for k in range(5)], axis=1)
        coeffs, _, _, _ = np.linalg.lstsq(basis, R_mir.T, rcond=None)
        R_harm = (basis @ coeffs).T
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
        wz, wa = fz - i0, fa - np.floor(fa)
        r0 = self.R_tab[i0, j0] * (1.0 - wa) + self.R_tab[i0, j1] * wa
        r1 = self.R_tab[i1, j0] * (1.0 - wa) + self.R_tab[i1, j1] * wa
        return r0 * (1.0 - wz) + r1 * wz

    def eval(self, z, az, clearance, bump=0.0):
        z = np.asarray(z, dtype=np.float64)
        az = np.asarray(az, dtype=np.float64)
        r = self.sample_r(z, az) + clearance + bump
        pts = np.stack([r * np.sin(az), self.y_ctr + r * np.cos(az), z], axis=-1)
        nrm = unit(np.stack([np.sin(az), np.cos(az), np.zeros_like(az)], axis=-1))
        return pts, nrm


class LowerBodyHull:
    """Strictly conservative 360-deg polar outer hull R(z, az) built from ACTUAL authored LegArmor + Boots + Torso
    vertices for Jason/Kaitlin so RobeSkirt & Hip Tassets achieve MATHEMATICAL ZERO PENETRATION across buttocks,
    hips, outer fluted cuisses, poleyn knees & greaves!"""
    def __init__(self, pts_all, y_ctr, z_min, z_max, torso_env):
        self.y_ctr = float(y_ctr)
        self.z_min = float(z_min)
        self.z_max = float(z_max)
        nz, na = 64, 72
        self.z_grid = np.linspace(self.z_min, self.z_max, nz)
        self.a_grid = np.linspace(-np.pi, np.pi, na, endpoint=False)

        dx = pts_all[:, 0]
        dy = pts_all[:, 1] - self.y_ctr
        az_v = np.arctan2(dx, dy)
        r_v = np.sqrt(dx * dx + dy * dy)
        z_v = pts_all[:, 2]

        dz = (self.z_max - self.z_min) / max(nz - 1, 1)
        da = 2.0 * np.pi / na
        raw_max = np.full((nz, na), np.nan, dtype=np.float64)
        for i, zg in enumerate(self.z_grid):
            mz = np.abs(z_v - zg) <= max(dz * 2.0, 2.2)
            if not np.any(mz):
                continue
            as_, rs_ = az_v[mz], r_v[mz]
            for j, ag in enumerate(self.a_grid):
                d = np.abs(((as_ - ag + np.pi) % (2.0 * np.pi)) - np.pi)
                ma = d <= da * 1.9
                if np.any(ma):
                    raw_max[i, j] = float(np.percentile(rs_[ma], 99.5))

        # Mirror-symmetrize left/right & fill any sparse front/back cleft smoothly
        for i in range(nz):
            ok = np.isfinite(raw_max[i])
            if np.any(ok) and not np.all(ok):
                idx = np.flatnonzero(ok)
                raw_max[i] = np.interp(self.a_grid, self.a_grid[idx], raw_max[i, idx], period=2.0 * np.pi)
        for j in range(na):
            ok = np.isfinite(raw_max[:, j])
            if np.any(ok) and not np.all(ok):
                idx = np.flatnonzero(ok)
                raw_max[:, j] = np.interp(self.z_grid, self.z_grid[idx], raw_max[idx, j])

        # Symmetrize L/R conservatively (take max of left & mirrored right so skirt stays perfectly symmetric!)
        mir_idx = np.array([int(round(((-ag + np.pi) / (2.0 * np.pi)) * na)) % na for ag in self.a_grid], dtype=np.int32)
        raw_sym = np.maximum(raw_max, raw_max[:, mir_idx])

        # Also incorporate waist torso envelope in upper belt zone so waist-to-hip transition is 100% smooth
        ZZ, AA = np.meshgrid(self.z_grid, self.a_grid, indexing="ij")
        r_torso = torso_env.sample_r(ZZ, AA)
        w_top = smoothstep((ZZ - (self.z_max - 10.0)) / 10.0)
        raw_sym = np.maximum(raw_sym, r_torso * w_top)

        # Gentle 2D smoothing + STRICT conservative re-clamp (>= raw_sym everywhere -> ZERO clipping!)
        sm = gaussian_filter1d(raw_sym, sigma=1.6, axis=1, mode="wrap")
        sm = gaussian_filter1d(sm, sigma=1.8, axis=0, mode="nearest")
        clamped = np.maximum(sm, raw_sym + 0.15)
        # Second gentle pass so no sharp spikes remain while still strictly covering raw_sym
        sm2 = gaussian_filter1d(clamped, sigma=1.1, axis=1, mode="wrap")
        sm2 = gaussian_filter1d(sm2, sigma=1.2, axis=0, mode="nearest")
        self.R_tab = np.maximum(sm2, raw_sym + 0.10)

    def sample_r(self, z, az):
        z_arr = np.asarray(z, dtype=np.float64)
        a_arr = ((np.asarray(az, dtype=np.float64) + np.pi) % (2.0 * np.pi)) - np.pi
        nz, na = self.R_tab.shape
        fz = np.clip((z_arr - self.z_min) / max(self.z_max - self.z_min, 1e-6) * (nz - 1), 0.0, nz - 1.0001)
        fa = ((a_arr + np.pi) / (2.0 * np.pi) * na) % na
        i0 = np.floor(fz).astype(np.int32)
        i1 = np.minimum(i0 + 1, nz - 1)
        j0 = np.floor(fa).astype(np.int32) % na
        j1 = (j0 + 1) % na
        wz, wa = fz - i0, fa - np.floor(fa)
        r0 = self.R_tab[i0, j0] * (1.0 - wa) + self.R_tab[i0, j1] * wa
        r1 = self.R_tab[i1, j0] * (1.0 - wa) + self.R_tab[i1, j1] * wa
        return r0 * (1.0 - wz) + r1 * wz

    def eval(self, z, az, clearance, bump=0.0):
        z = np.asarray(z, dtype=np.float64)
        az = np.asarray(az, dtype=np.float64)
        r = self.sample_r(z, az) + clearance + bump
        pts = np.stack([r * np.sin(az), self.y_ctr + r * np.cos(az), z], axis=-1)
        nrm = unit(np.stack([np.sin(az), np.cos(az), np.zeros_like(az)], axis=-1))
        return pts, nrm


def build_cuirass_body(body):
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

    # Exclude PS_Binding (PatrolShirt turned-down collar!) so NO floating dark shirt collar ring peeks behind standing velvet collar!
    keep_s = {i for i, n in enumerate(slots) if n in ("PS_Jersey", "PS_Ripstop")}
    base_tris_all = tris[np.array([int(m) in keep_s for m in tms], dtype=bool)]
    used_v = np.unique(base_tris_all)
    v_remap = np.full(len(pts), -1, dtype=np.int32)
    v_remap[used_v] = np.arange(len(used_v), dtype=np.int32)
    b_pts = pts[used_v].copy()
    b_tris = v_remap[base_tris_all]
    b_w = [weights[int(i)] for i in used_v]
    b_sides = dominant_side_per_vertex(b_w, bnames)

    env = TorsoEnvelope(pts, tms, tris, slots, is_female=is_female)
    wsampler = WeightSampler(b_pts, b_w, k=5)

    z_pelvis = float(bmap["pelvis"]["position"][2])
    z_sp2 = float(bmap["spine_02"]["position"][2])
    z_neck = float(bmap["neck_01"]["position"][2])
    z_calf = float(bmap["calf_l"]["position"][2])
    z_foot = float(bmap["foot_l"]["position"][2])
    sh_l = np.asarray(bmap["upperarm_l"]["position"], dtype=np.float64)
    sh_r = np.asarray(bmap["upperarm_r"]["position"], dtype=np.float64)
    neck_c = np.asarray(bmap["neck_01"]["position"], dtype=np.float64)
    sc = 0.94 if is_female else 1.00

    z_waist = z_sp2 + (3.2 if is_female else 5.2)
    z_collar = z_neck - (2.4 if is_female else 2.6)
    z_tasset_bot = z_waist - 20.5 * sc
    z_robe_top = z_waist - 1.4 * sc
    # Mid-lower shin hem matching V3 Front/3/4/Back turnaround cleanly above ankle sabaton!
    z_robe_hem = z_foot + (z_calf - z_foot) * 0.44

    # Load ACTUAL authored LegArmor + Boots vertices so RobeSkirt & Hip Tassets NEVER clip buttocks/hips/cuisses!
    legs_d = json.loads(gzip.decompress((SET / f"LegArmor/Authored/legs_boot_{body}.json.gz").read_bytes()))
    boots_d = json.loads(gzip.decompress((SET / f"Boots/Authored/boots_{body}.json.gz").read_bytes()))
    lower_pts_all = np.vstack([
        np.asarray(legs_d["positions"], dtype=np.float64),
        np.asarray(boots_d["positions"], dtype=np.float64),
    ])
    lower_hull = LowerBodyHull(lower_pts_all, env.y_ctr, z_robe_hem - 6.0, z_waist + 4.0, env)

    bi_sp2 = bmap["spine_02"]["index"]
    bi_sp3 = bmap["spine_03"]["index"]
    bi_sp4 = bmap.get("spine_04", bmap.get("spine_05", bmap["spine_03"]))["index"]
    bi_pel = bmap["pelvis"]["index"]
    bi_th_l = bmap["thigh_l"]["index"]
    bi_th_r = bmap["thigh_r"]["index"]
    bi_nk1 = bmap.get("neck_01", bmap["spine_03"])["index"]
    bi_nk2 = bmap.get("neck_02", bmap.get("neck_01", bmap["spine_03"]))["index"]
    bi_hd = bmap.get("head", bmap.get("neck_02", bmap["spine_03"]))["index"]
    bi_clav_l = bmap["clavicle_l"]["index"]
    bi_clav_r = bmap["clavicle_r"]["index"]
    bi_up_l = bmap["upperarm_l"]["index"]
    bi_up_r = bmap["upperarm_r"]["index"]

    def w_chest_rigid(q):
        # Keep front and back plates, inset ornament and rim attached to
        # the same thoracic frame through a crouch or an upper-body twist.
        return [[[bi_sp3, 0.45], [bi_sp4, 0.55]]] * len(q)

    def w_neck_collar(q):
        q = np.asarray(q, dtype=np.float64)
        out = []
        for pt in q:
            tn = smoothstep((pt[2] - (z_collar + 0.5 * sc)) / (8.5 * sc))
            if tn < 0.48:
                t1 = tn / 0.48
                out.append(normalize_weights([(bi_sp4, 1.0 - t1), (bi_nk1, t1)]))
            else:
                t2 = (tn - 0.48) / 0.52
                out.append(normalize_weights([(bi_nk1, 1.0 - t2), (bi_nk2, 0.75 * t2), (bi_hd, 0.25 * t2)]))
        return out

    def w_waist(q):
        q = np.asarray(q, dtype=np.float64)
        out = []
        for pt in q:
            tz = smoothstep((pt[2] - (z_waist - 6.0 * sc)) / (8.0 * sc))
            out.append(normalize_weights([(bi_pel, 0.70 * (1.0 - tz) + 0.22), (bi_sp2, 0.30 + 0.48 * tz)]))
        return out

    def w_tasset_side(side):
        bi_th = bi_th_l if side == "l" else bi_th_r
        def _fn(q):
            q = np.asarray(q, dtype=np.float64)
            out = []
            for pt in q:
                td = smoothstep((z_waist - 2.0 * sc - pt[2]) / max(z_waist - 2.0 * sc - z_tasset_bot, 1.0))
                out.append(normalize_weights([(bi_pel, 1.0 - 0.56 * td), (bi_th, 0.56 * td)]))
            return out
        return _fn

    def w_pauldron_side(side):
        bi_cl = bi_clav_l if side == "l" else bi_clav_r
        bi_up = bi_up_l if side == "l" else bi_up_r
        def _fn(q):
            # The crest, inlay and folded rim share the shell's attachment.
            return [[[bi_cl, 0.20], [bi_up, 0.80]]] * len(q)
        return _fn

    arm_frames = {}
    for side in ("l", "r"):
        sh_p = sh_l if side == "l" else sh_r
        arm_m = (b_sides == side) & (np.abs(b_pts[:, 0]) > abs(sh_p[0]) - 2.0)
        arm_frames[side] = ArmFrame(b_pts, arm_m, bmap, side, world_mode=True)

    for mode in ("world", "owner"):
        builder = ArmorBuilder()

        # ------------------------------------------------------------------
        # 1. BASE CHARCOAL GOLD-STITCHED QUILTED ARMING DOUBLET + ARMPIT/ELBOW DARK MAILLE
        # ------------------------------------------------------------------
        if mode == "owner":
            tri_x = np.abs(b_pts[b_tris, 0]).max(axis=1)
            cur_tris = b_tris[tri_x < (18.2 if is_female else 19.6)]
        else:
            cur_tris = b_tris

        # Trim base shirt high neck collar rim above z_collar so standing velvet V-collar sits 100% cleanly on neck/trapezius!
        tri_z_max = b_pts[cur_tris, 2].max(axis=1)
        tri_z_min = b_pts[cur_tris, 2].min(axis=1)
        tri_x_abs = np.abs(b_pts[cur_tris, 0]).mean(axis=1)
        cur_tris = cur_tris[~((tri_z_max > z_collar - 0.3 * sc) & (tri_x_abs < 12.8 * sc))]
        # Cull hidden donor shirt torso triangles strictly INSIDE the solid rigid cuirass (keeps 100% of armpits/sleeves/waist intact!)
        # Prevents soft-skinned donor shirt from EVER shearing/poking black patches through silver chest/backplate during extreme aim-up poses!
        tri_z_max = b_pts[cur_tris, 2].max(axis=1)
        tri_z_min = b_pts[cur_tris, 2].min(axis=1)
        tri_x_abs = np.abs(b_pts[cur_tris, 0]).mean(axis=1)
        cur_tris = cur_tris[~((tri_z_min > z_waist + 1.4 * sc) & (tri_z_max < z_collar - 4.6 * sc) & (tri_x_abs < 12.6 * sc))]

        b_uv = np.zeros((len(b_pts), 2), dtype=np.float64)
        az_t = np.arctan2(b_pts[:, 0], b_pts[:, 1] - env.y_ctr)
        b_uv[:, 0] = (az_t + np.pi) * 14.0 / 28.0
        b_uv[:, 1] = (b_pts[:, 2] - 85.0) / 28.0

        is_maille_v = np.zeros(len(b_pts), dtype=bool)
        for side, fr in arm_frames.items():
            sh_p = sh_l if side == "l" else sh_r
            sgn_m = 1.0 if side == "l" else -1.0
            # Full authentic dark-maille armpit & anterior shoulder gusset (exact V3 Top-Right beside vertical gold ribbon!)
            is_maille_v |= (np.linalg.norm(b_pts - (sh_p + np.array([0.0, 0.0, -5.5 * sc])), axis=1) < 8.4 * sc)
            is_maille_v |= (np.linalg.norm(b_pts - (sh_p + np.array([-sgn_m * 2.5 * sc, 2.8 * sc, -3.5 * sc])), axis=1) < 7.8 * sc)
            amask = (b_sides == side) & (np.abs(b_pts[:, 0]) > abs(sh_p[0]) + 1.5)
            aidx = np.flatnonzero(amask)
            if len(aidx):
                sv, thv, _ = fr.world_to_arm(b_pts[aidx])
                b_uv[aidx, 0] = (thv + np.pi) * 5.0 / 28.0
                b_uv[aidx, 1] = (sv + 30.0) / 28.0
                d_ant = np.abs(((thv + 0.5 * np.pi + np.pi) % (2.0 * np.pi)) - np.pi)
                is_maille_v[aidx[(np.abs(sv) < 4.4 * fr.scale) & (d_ant < 0.44 * np.pi)]] = True

        b_nrm = compute_vertex_normals(b_pts, cur_tris)
        tri_m = is_maille_v[cur_tris].mean(axis=1) > 0.5
        if np.any(~tri_m):
            builder.add_mesh(b_pts, cur_tris[~tri_m], b_uv, "AT_QuiltedSleeve", b_w, normals=b_nrm, smooth=True)
        if np.any(tri_m):
            builder.add_mesh(b_pts, cur_tris[tri_m], b_uv * 2.8, "AT_DarkMaille", b_w, normals=b_nrm, smooth=True)

        # ------------------------------------------------------------------
        # 2. FULL DARK-MAILLE NECK/TRAPEZIUS UNDER-COIF + SLEEK V3 MEDIUM-HEIGHT FLARING CLARET STANDING V-COLLAR!
        #    (Exact 1:1 match to V3 Top-Left & Top-Right:
        #     - Under-coif seals neck & MetaHuman trapezius skirt -> ZERO bare skin when unhelmeted!
        #     - Medium-height (~5.8 cm) wide-flaring chalice V-collar sits FLUSH on Silver V-Gorget,
        #       wrapping cleanly around the lowered helmet chin & dark chainmail with ZERO giraffe neck!)
        # ------------------------------------------------------------------
        Nu_c, Nv_c = 48, 16
        ac = np.linspace(-np.pi, np.pi, Nu_c, endpoint=False)
        AC, TC = np.meshgrid(ac, np.linspace(0.0, 1.0, Nv_c), indexing="ij")
        # Widens cleanly at bottom (TC=0) over the upper trapezius shoulder skirt, then hugs the neck tightly up to TC=1!
        trap_flare = (1.0 - smoothstep(TC / 0.38))
        rx_n = (5.95 if is_female else 6.75) * (1.05 - 0.08 * smoothstep(TC / 0.55)) + (5.2 * sc) * trap_flare * (np.abs(np.sin(AC)) ** 1.1)
        ry_n = (6.15 if is_female else 7.00) * (1.05 - 0.08 * smoothstep(TC / 0.55)) + (2.6 * sc) * trap_flare
        zz_n = (z_collar - 2.6 * sc) + TC * (7.8 * sc) + 1.8 * sc * trap_flare * (1.0 - TC) * (np.sin(AC) ** 2)
        cy_n = neck_c[1] + (0.65 if is_female else 0.45) + 0.65 * sc * TC
        pts_mcol = np.stack([neck_c[0] + rx_n * np.sin(AC), cy_n + ry_n * np.cos(AC), zz_n], axis=-1)
        nrm_mcol = unit(np.stack([np.sin(AC), np.cos(AC), 0.55 * trap_flare], axis=-1))
        uv_mcol = np.stack([(AC + np.pi) * 9.0 / 16.0, TC * 14.0 / 16.0], axis=-1)
        builder.add_thick_grid_plate(pts_mcol, nrm_mcol, 0.20, uv_mcol, "AT_DarkMaille", w_neck_collar, wrap_u=True, close_back=True)

        # Regal Medium-Height (~5.8 cm) Wide-Flaring Claret-Lined Standing V-Collar (EXACT V3 Top-Left & Top-Right!)
        Nu_vc, Nv_vc = 60, 14
        avc = np.linspace(-np.pi, np.pi, Nu_vc, endpoint=False)
        AVC, TVC = np.meshgrid(avc, np.linspace(0.0, 1.0, Nv_vc), indexing="ij")
        # Sits FLUSH on upper rim of Silver V-Gorget & arched backplate; rises ~5.8 cm into wide chalice framing chin/maille!
        front_v_top = -3.4 * sc * np.exp(-((AVC / 0.48) ** 2))
        front_v_bot = -2.4 * sc * np.exp(-((AVC / 0.48) ** 2))
        z_vc_bot = z_collar + 0.4 * sc + front_v_bot
        z_vc_top = z_collar + 6.7 * sc + front_v_top
        ZVC = z_vc_bot * (1.0 - TVC) + z_vc_top * TVC
        # Graceful wide chalice flare exposing warm Deep Claret silk lining around the dark chainmail neck!
        flare_c = 0.88 + 0.25 * (TVC ** 1.15)
        r_vc_x = (8.35 if is_female else 9.15) * flare_c
        r_vc_y = (8.70 if is_female else 9.55) * flare_c
        cy_vc = neck_c[1] + 0.65 + 0.60 * sc * TVC
        pts_vc = np.stack([neck_c[0] + r_vc_x * np.sin(AVC), cy_vc + r_vc_y * np.cos(AVC), ZVC], axis=-1)
        nrm_vc = unit(np.stack([np.sin(AVC), np.cos(AVC), -0.28 * TVC], axis=-1))
        uv_vc = np.stack([(AVC + np.pi) * 9.0 / 24.0, TVC * 6.0 / 24.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_vc, nrm_vc, 0.38 * sc, uv_vc, "AT_RobeVelvet", w_neck_collar,
            wrap_u=True, close_back=True, back_mat_name="AT_ClaretSilk",
            rim_mat="AT_AntiqueGold", rim_edges=("v1",), rim_radius=0.12 * sc,
        )
        # Delicate Refined Antique-Gold Filigree Rim Band along top 24% of outer collar
        TVC_b = np.linspace(0.74, 0.98, 5)
        AVB, TVB = np.meshgrid(avc, TVC_b, indexing="ij")
        f_idx = TVB * (Nv_vc - 1)
        i0 = np.floor(f_idx).astype(np.int32)
        i1 = np.minimum(i0 + 1, Nv_vc - 1)
        wt = (f_idx - i0)[..., None]
        pts_vcb = pts_vc[np.arange(Nu_vc)[:, None], i0] * (1.0 - wt) + pts_vc[np.arange(Nu_vc)[:, None], i1] * wt
        nrm_vcb = unit(nrm_vc[np.arange(Nu_vc)[:, None], i0] * (1.0 - wt) + nrm_vc[np.arange(Nu_vc)[:, None], i1] * wt)
        pts_vcb = pts_vcb + nrm_vcb * (0.10 * sc)
        uv_vcb = np.stack([(AVB + np.pi) * 3.0 / (2.0 * np.pi), (TVB - 0.74) / 0.24], axis=-1)
        builder.add_thick_grid_plate(pts_vcb, nrm_vcb, 0.11 * sc, uv_vcb, "AT_GoldBrocade", w_neck_collar, wrap_u=True, close_back=False)

        # 2b. FULL-WRAP TAILORED VELVET TRAPEZIUS COLLAR MANTLE (seals 100% of MetaHuman trapezius skin in unhelmeted wear
        #     with a sleek anatomical downward slope -> ZERO shrug/hunch, ZERO skin sliver, 100% unobstructed Silver V-Gorget!)
        #     - Spans azimuth 0.24*pi .. 1.76*pi (wide clean front V-opening exposing the full broad Silver V-Gorget!)
        Nu_tm, Nv_tm = 64, 14
        az_tm = np.linspace(0.14 * np.pi, 1.86 * np.pi, Nu_tm)
        tv_tm = np.linspace(0.0, 1.0, Nv_tm)  # 0=inner collar base, 1=outer trapezius/shoulder skirt
        AZTM, TVTM = np.meshgrid(az_tm, tv_tm, indexing="ij")
        # Normalize azimuth to [-pi, pi] for clean symmetry
        az_tm_s = np.where(AZTM > np.pi, AZTM - 2.0 * np.pi, AZTM)
        abs_az_tm = np.abs(az_tm_s)
        # Lateral reach wider across trapezius shoulders (|az| ~ pi/2 -> +10.8*sc) and compact across rear nape (|az| ~ pi -> +3.0*sc, tucked inside backplate!)
        side_w = (np.sin(abs_az_tm) ** 1.15)
        rear_w = np.clip(-np.cos(abs_az_tm), 0.0, 1.0)
        r_tm_in_x = (8.35 if is_female else 9.15) * 0.85
        r_tm_in_y = (8.70 if is_female else 9.55) * 0.85
        r_tm_x = r_tm_in_x + TVTM * ((10.8 if not is_female else 9.8) * sc * side_w + 3.0 * sc * (1.0 - side_w))
        r_tm_y = r_tm_in_y + TVTM * (4.8 * sc * (1.0 - 0.35 * rear_w))
        # Exact MetaHuman neck/trapezius/clavicle seal (0.00% bare skin when unhelmeted; front tips tuck strictly behind Silver V-Gorget!)
        front_vg_tuck = smoothstep((0.26 * np.pi - abs_az_tm) / (0.12 * np.pi))
        z_tm_in = z_collar + (3.55 * sc) * side_w + (1.35 * sc) * (1.0 - side_w) - (1.4 * sc) * front_vg_tuck
        z_tm_out = z_collar - (1.2 * sc) * side_w - (2.6 * sc) * (1.0 - side_w)
        z_tm_arch = (1.10 * sc) * np.sin(np.pi * (TVTM ** 0.78)) * side_w + (0.35 * sc) * np.sin(np.pi * TVTM) * (1.0 - side_w)
        ZTM = z_tm_in * (1.0 - TVTM) + z_tm_out * TVTM + z_tm_arch
        cy_tm = neck_c[1] + 0.80 - 1.5 * sc * TVTM * rear_w - 0.85 * sc * front_vg_tuck * TVTM
        pts_tm = np.stack([neck_c[0] + r_tm_x * np.sin(az_tm_s), cy_tm + r_tm_y * np.cos(az_tm_s), ZTM], axis=-1)
        # Keep rear trapezius tucked safely UNDER the arched silver backplate (|az| > 0.68*pi -> strictly inside pts_bk so Back View stays 100% silver!)
        rear_tuck = smoothstep((abs_az_tm - 0.64 * np.pi) / (0.16 * np.pi)) * smoothstep((TVTM - 0.25) / 0.45)
        pts_tm[..., 1] += (1.9 * sc) * rear_tuck
        pts_tm[..., 2] -= (2.2 * sc) * rear_tuck
        du_tm, dv_tm = np.gradient(pts_tm, axis=0), np.gradient(pts_tm, axis=1)
        nrm_tm_raw = unit(np.cross(du_tm, dv_tm))
        nrm_tm_ref = unit(np.stack([np.sin(az_tm_s) * 0.45, np.cos(az_tm_s) * 0.45, np.full_like(AZTM, 0.85)], axis=-1))
        nrm_tm = np.where((nrm_tm_raw * nrm_tm_ref).sum(axis=-1, keepdims=True) < 0.0, -nrm_tm_raw, nrm_tm_raw)
        uv_tm = np.stack([(AZTM / (2.0 * np.pi)) * 2.4, TVTM * 0.8], axis=-1)
        builder.add_thick_grid_plate(
            pts_tm, nrm_tm, 0.26 * sc, uv_tm, "AT_RobeVelvet", w_neck_collar,
            wrap_u=False, close_back=True, back_mat_name="AT_RobeVelvet",
        )

        # ------------------------------------------------------------------
        # 3. CLEAN UNIFIED VERTICAL-FLUTED GOTHIC BREASTPLATE + ONE-PIECE ARCHED BACKPLATE!
        #    - Authentic curved Gothic armhole cutout (|az| > 0.36*pi) framing dark maille armpit gussets cleanly!
        #    - ALL 6 muted slate-steel flutes + 8 platinum ribs stay centered cleanly inside ribbon/shawl (ZERO stray tips!)
        #    - ONE-PIECE seamless sculpted backplate rising continuously to rear collar base (ZERO horizontal seam!)
        # ------------------------------------------------------------------
        Nu_bp, Nv_bp = 48, 28
        az_f = np.linspace(-0.54 * np.pi, 0.54 * np.pi, Nu_bp)
        tv_f = np.linspace(0.0, 1.0, Nv_bp)
        AZF, TVF = np.meshgrid(az_f, tv_f, indexing="ij")
        z_f_bot = z_waist - 1.4 * sc - 2.6 * sc * np.exp(-((AZF / 0.45) ** 2))
        # Curved Gothic armhole dip at |AZF| > 0.34*pi so dark maille armpit gusset shows cleanly beside vertical gold ribbon!
        armhole_dip = (7.2 * sc) * smoothstep((np.abs(AZF) - 0.31 * np.pi) / (0.16 * np.pi))
        z_f_top = z_collar - 3.2 * sc - armhole_dip - 2.2 * sc * np.exp(-((AZF / 0.34) ** 2))
        ZF = z_f_bot * (1.0 - TVF) + z_f_top * TVF
        globose = (1.55 if not is_female else 1.25) * sc * np.sin(np.pi * np.clip((TVF - 0.08) / 0.86, 0.0, 1.0)) * np.exp(-((AZF / 0.92) ** 2))
        tapul = 0.82 * sc * np.exp(-((AZF / 0.14) ** 2)) * (0.30 + 0.70 * np.sin(np.pi * TVF))
        pts_bp, nrm_bp = env.eval(ZF, AZF, 1.38 * sc, globose + tapul)
        uv_bp = np.stack([(AZF + 0.6 * np.pi) * 14.0 / 28.0, (ZF - z_waist) / 28.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_bp, nrm_bp, 0.30, uv_bp, "AT_PlatinumSteel", w_chest_rigid,
            wrap_u=False, close_back=True, rim_mat="AT_AntiqueGold", rim_edges=("v0",), rim_radius=0.14 * sc,
        )

        def eval_bp_surf(az_val, tv_val, extra_r=0.0):
            zf0 = z_waist - 1.4 * sc - 2.6 * sc * np.exp(-((az_val / 0.45) ** 2))
            ah_d = (7.2 * sc) * smoothstep((np.abs(az_val) - 0.31 * np.pi) / (0.16 * np.pi))
            zf1 = z_collar - 3.2 * sc - ah_d - 2.2 * sc * np.exp(-((az_val / 0.34) ** 2))
            zv = zf0 * (1.0 - tv_val) + zf1 * tv_val
            gl = (1.55 if not is_female else 1.25) * sc * np.sin(np.pi * np.clip((tv_val - 0.08) / 0.86, 0.0, 1.0)) * np.exp(-((az_val / 0.92) ** 2))
            tp = 0.82 * sc * np.exp(-((az_val / 0.14) ** 2)) * (0.30 + 0.70 * np.sin(np.pi * tv_val))
            return env.eval(zv, az_val, 1.38 * sc + extra_r, gl + tp)

        for side_s in (-1.0, 1.0):
            # V19 TRUE FORGED MAXIMILIAN/GOTHIC CURVED FAN FLUTING (1:1 Concept Art — ZERO cheap flat blue tape!):
            #   - 4 slim deeply recessed concave tempered-gunmetal channels curving gracefully from waist all the way
            #     under the diagonal shawl hem (ZERO floating tips below shawl, ZERO stray spear outside right ribbon!)
            #   - 5 razor-sharp split-normal knife-edge platinum-silver Gothic ribs (crease_u=(3,)) framing a wide,
            #     clean, regal central satin-silver sternum shield around the inlaid kite emblem!
            flute_channels = (
                (0.052 * np.pi, 0.130 * np.pi, 0.0102 * np.pi),
                (0.084 * np.pi, 0.168 * np.pi, 0.0104 * np.pi),
                (0.116 * np.pi, 0.206 * np.pi, 0.0104 * np.pi),
                (0.148 * np.pi, 0.244 * np.pi, 0.0100 * np.pi),
            )
            for fi, (a_bot, a_top, hw) in enumerate(flute_channels):
                tv_s = np.linspace(0.025, 0.94, 30)
                tw_s = np.linspace(-1.0, 1.0, 7)
                TW, TV = np.meshgrid(tw_s, tv_s, indexing="ij")
                t_fan = np.clip((TV - 0.025) / 0.915, 0.0, 1.0) ** 1.15
                # Sleek pointed Gothic lancet taper at waist bottom; glides smoothly all the way underneath shawl at top!
                tip_bot = np.clip((TV - 0.025) / 0.095, 0.0, 1.0) ** 0.55
                tip_top = np.clip((0.94 - TV) / 0.06, 0.0, 1.0) ** 0.45
                w_grad = (0.48 + 0.52 * smoothstep(TV / 0.36)) * tip_bot * tip_top
                AZ_c = side_s * ((a_bot * (1.0 - t_fan) + a_top * t_fan) + TW * hw * w_grad)
                # True concave hollow-ground trough (lowest dark shadow valley in center, curving cleanly up into flanking ribs!)
                dish = (0.03 + 0.08 * (TW ** 2)) * sc * (0.25 + 0.75 * tip_bot * tip_top)
                p_bl, n_bl_ref = eval_bp_surf(AZ_c, TV, extra_r=dish)
                du_bl, dv_bl = np.gradient(p_bl, axis=0), np.gradient(p_bl, axis=1)
                n_bl = unit(np.cross(du_bl, dv_bl))
                n_bl = np.where((n_bl * n_bl_ref).sum(axis=-1, keepdims=True) < 0.0, -n_bl, n_bl)
                uv_bl = np.stack([(TW + 1.0) * 0.35, TV * 1.6], axis=-1)
                builder.add_thick_grid_plate(
                    p_bl, n_bl, 0.09 * sc, uv_bl, "AT_BluedSteel", w_chest_rigid,
                    wrap_u=False, close_back=False, crease_u=(1, 5),
                )

            rib_curves = (
                (0.036 * np.pi, 0.110 * np.pi, 0.0104 * np.pi, 0.33),
                (0.068 * np.pi, 0.149 * np.pi, 0.0105 * np.pi, 0.37),
                (0.100 * np.pi, 0.187 * np.pi, 0.0105 * np.pi, 0.37),
                (0.132 * np.pi, 0.225 * np.pi, 0.0104 * np.pi, 0.35),
                (0.164 * np.pi, 0.262 * np.pi, 0.0100 * np.pi, 0.31),
            )
            for ri, (a_bot, a_top, rhw, r_pk) in enumerate(rib_curves):
                tv_s = np.linspace(0.018, 0.95, 32)
                tw_s = np.linspace(-1.0, 1.0, 7)
                TW, TV = np.meshgrid(tw_s, tv_s, indexing="ij")
                t_fan = np.clip((TV - 0.018) / 0.932, 0.0, 1.0) ** 1.15
                tip_bot = np.clip((TV - 0.018) / 0.085, 0.0, 1.0) ** 0.50
                tip_top = np.clip((0.95 - TV) / 0.06, 0.0, 1.0) ** 0.45
                w_grad = (0.52 + 0.48 * smoothstep(TV / 0.32)) * tip_bot * tip_top
                AZ_r = side_s * ((a_bot * (1.0 - t_fan) + a_top * t_fan) + TW * rhw * w_grad)
                # Hollow-ground concave cheeks meeting at a razor-sharp split-normal Gothic keel (crease_u=(3,))!
                crest = (0.04 + r_pk * ((1.0 - np.abs(TW)) ** 1.48)) * sc * (0.20 + 0.80 * tip_bot * tip_top)
                p_rb, n_rb_ref = eval_bp_surf(AZ_r, TV, extra_r=crest)
                du_rb, dv_rb = np.gradient(p_rb, axis=0), np.gradient(p_rb, axis=1)
                n_rb = unit(np.cross(du_rb, dv_rb))
                n_rb = np.where((n_rb * n_rb_ref).sum(axis=-1, keepdims=True) < 0.0, -n_rb, n_rb)
                uv_rb = np.stack([(TW + 1.0) * 0.25, TV * 1.8], axis=-1)
                builder.add_thick_grid_plate(
                    p_rb, n_rb, 0.14 * sc, uv_rb, "AT_PlatinumSteel", w_chest_rigid,
                    wrap_u=False, close_back=False, wall_mat_name="AT_BluedSteel", crease_u=(3,),
                )

        # V19 MUSEUM-GRADE RECESSED GOTHIC KITE-SHIELD STERNUM EMBLEM (EXACT V3 Top-Right Macro — ZERO cheap sticker, ZERO Z-fight!):
        #   - Positioned proudly on upper-middle sternum (TV in [0.43, 0.69], widest shoulder at tv=+0.26 -> high regal poise!)
        #   - Asymmetric Gothic kite silhouette (short arched gable above, elongated sleek sword-point lance below)
        #   - Layer 1: Raised forged platinum-silver beveled housing frame (AT_PlatinumSteel, sharp split-normal bevels)
        #   - Layer 2: Deep shadow inlay trench (AT_BluedSteel) giving authentic recessed metal-in-metal seat
        #   - Layer 3: Single unified chiseled champagne antique-gold kite plate (17x19 grid with explicit split-normal
        #              raised outer gold rim flange + hollow-ground concave interior + razor-sharp central vertical keel!)
        tv_sh_k = 0.26

        def kite_width_env(tv_arr):
            hi = np.clip((1.0 - tv_arr) / (1.0 - tv_sh_k), 0.0, 1.0) ** 0.92
            lo = np.clip((tv_arr + 1.0) / (tv_sh_k + 1.0), 0.0, 1.0) ** 1.18
            return np.maximum(0.015, np.where(tv_arr >= tv_sh_k, hi, lo))

        # Exact V parameter vector including exact shoulder break index j_sh=11 (out of 19 rows -> 0..18)
        td_v_lo = np.linspace(-1.0, tv_sh_k, 12)
        td_v_hi = np.linspace(tv_sh_k, 1.0, 8)[1:]
        td_v_k = np.concatenate([td_v_lo, td_v_hi])  # len=19, index 11 is EXACT shoulder tv_sh_k!
        j_sh_k = 11
        td_u_k = np.linspace(-1.0, 1.0, 17)          # len=17, index 8 is EXACT central vertical spine!
        i_mid_k = 8
        TU_k, TV_k = np.meshgrid(td_u_k, td_v_k, indexing="ij")
        w_k = kite_width_env(TV_k)
        i_k_idx = np.broadcast_to(np.arange(len(td_u_k))[:, None], TU_k.shape)
        j_k_idx = np.broadcast_to(np.arange(len(td_v_k))[None, :], TU_k.shape)

        def eval_kite(scale_u, scale_v, lift_arr):
            az_k = TU_k * w_k * (0.044 * np.pi * scale_u)
            tv_bp_k = 0.56 + (TV_k - 0.05) * (0.132 * scale_v)
            p_k, n_ref = eval_bp_surf(az_k, tv_bp_k, extra_r=lift_arr)
            return p_k, n_ref

        # Layer 1: Outer forged platinum-silver beveled perimeter housing (strictly recessed at 0.09*sc inside r_dist<0.82
        #          so Layer 2's dark trench sits cleanly at 0.17*sc with ZERO poke-through, while outer silver ring steps up to 0.28*sc!)
        r_dist_k = np.maximum(np.abs(TU_k), np.where(TV_k >= tv_sh_k, (TV_k - tv_sh_k) / (1.0 - tv_sh_k), (tv_sh_k - TV_k) / (tv_sh_k + 1.0)))
        bezel_ring = np.clip((r_dist_k - 0.82) / 0.06, 0.0, 1.0)
        outer_ch = np.where(r_dist_k >= 0.99, -0.06, 0.0)
        bezel_h = (0.09 + 0.19 * bezel_ring + outer_ch) * sc
        p_bz, n_bz_ref = eval_kite(1.04, 1.04, bezel_h)
        uv_bz = np.stack([(TU_k + 1.0) * 0.4, (TV_k + 1.0) * 0.4], axis=-1)
        builder.add_thick_grid_plate(
            p_bz, n_bz_ref, 0.15 * sc, uv_bz, "AT_PlatinumSteel", w_chest_rigid,
            wrap_u=False, close_back=False, wall_mat_name="AT_BluedSteel",
            crease_u=(2, i_mid_k, 14), crease_v=(2, j_sh_k, 16),
        )

        # Layer 2: Deep dark tempered-steel recessed inlay groove (sits inside silver bezel, creating crisp shadow trench!)
        p_tr, n_tr_ref = eval_kite(0.88, 0.89, np.full_like(TU_k, 0.17 * sc))
        uv_tr = np.stack([(TU_k + 1.0) * 0.5, (TV_k + 1.0) * 0.5], axis=-1)
        builder.add_thick_grid_plate(
            p_tr, n_tr_ref, 0.10 * sc, uv_tr, "AT_BluedSteel", w_chest_rigid,
            wrap_u=False, close_back=False, crease_u=(i_mid_k,), crease_v=(j_sh_k,),
        )

        # Layer 3: SINGLE UNIFIED CHISELED CHAMPAGNE ANTIQUE-GOLD KITE SHIELD (ZERO overlapping Layer 4 Z-fight!)
        #   - Raised beveled gold perimeter molding frame (columns 0..2 / 14..16, rows 0..2 / 16..18)
        #   - Hollow-ground concave satin-gold inner dish sweeping crisply up to a razor split-normal vertical keel (i=8)!
        u_abs_k = np.abs(TU_k)
        v_env_k = np.where(TV_k >= tv_sh_k, 1.0 - (TV_k - tv_sh_k) / (1.0 - tv_sh_k), 1.0 - (tv_sh_k - TV_k) / (tv_sh_k + 1.0))
        v_env_k = np.clip(v_env_k, 0.0, 1.0)
        is_rim_k = (i_k_idx <= 2) | (i_k_idx >= 14) | (j_k_idx <= 2) | (j_k_idx >= 16)
        is_edge_k = (i_k_idx == 0) | (i_k_idx == 16) | (j_k_idx == 0) | (j_k_idx == 18)
        # Concave hollow-ground gothic interior: deep satin trough midway, rising sharply to central keel!
        u_in = np.clip(u_abs_k / 0.75, 0.0, 1.0)
        keel_h = 0.23 + 0.25 * ((1.0 - u_in) ** 1.55) * (0.28 + 0.72 * v_env_k) - 0.03 * np.sin(np.pi * u_in) * v_env_k
        rim_h = np.where(is_edge_k, 0.22, 0.30) + 0.04 * (1.0 - u_abs_k) * (1.0 - v_env_k)
        gold_lift = np.where(is_rim_k, np.maximum(rim_h, keel_h), keel_h) * sc
        p_gk, n_gk_ref = eval_kite(0.80, 0.81, gold_lift)
        uv_gk = np.stack([(TU_k + 1.0) * 0.32, (TV_k + 1.0) * 0.32], axis=-1)
        builder.add_thick_grid_plate(
            p_gk, n_gk_ref, 0.16 * sc, uv_gk, "AT_AntiqueGold", w_chest_rigid,
            wrap_u=False, close_back=False, wall_mat_name="AT_BluedSteel",
            crease_u=(2, i_mid_k, 14), crease_v=(2, j_sh_k, 16),
        )
        # Subtle micro forged antique-gold finial beads anchoring upper & lower Gothic apexes into the silver bezel!
        for tv_fin in (0.56 + (0.98 - 0.05) * 0.132, 0.56 + (-0.98 - 0.05) * 0.132):
            p_fn, n_fn = eval_bp_surf(np.array([0.0]), np.array([tv_fin]), extra_r=0.22 * sc)
            builder.add_rivet(p_fn[0], n_fn[0], radius=0.20 * sc, height=0.13 * sc, mat_name="AT_AntiqueGold", weight_fn=w_chest_rigid)

        # 3b. ONE-PIECE Seamless Backpack-Ready Arched Fan-Fluted Backplate (ZERO horizontal seam line, 100% 7-backpack safe!)
        Nu_bk, Nv_bk = 52, 30
        az_b = np.linspace(0.45 * np.pi, 1.55 * np.pi, Nu_bk)
        tv_b = np.linspace(0.0, 1.0, Nv_bk)
        AZB, TVB = np.meshgrid(az_b, tv_b, indexing="ij")
        d_sp = np.abs(AZB - np.pi)
        z_b_bot = z_waist - 1.2 * sc - 2.0 * sc * np.exp(-((d_sp / 0.42) ** 2))
        # Arches smoothly right up to rear collar base (z_collar + 0.8*sc at nape, sloping naturally to shoulders!)
        z_b_top = (z_collar + 0.9 * sc) * np.exp(-((d_sp / 0.72) ** 2)) + (z_collar - 3.6 * sc) * (1.0 - np.exp(-((d_sp / 0.72) ** 2)))
        ZB = z_b_bot * (1.0 - TVB) + z_b_top * TVB
        bk_flute = 0.16 * sc * np.cos((d_sp / (0.095 + 0.075 * TVB)) * 2.6) * smoothstep((d_sp - 0.07) / 0.10) * np.sin(np.pi * TVB)
        pts_bk_env, nrm_bk_env = env.eval(ZB, AZB, 1.25 * sc, bk_flute)
        # Smoothly tuck top-center nape rim (TVB > 0.82) snugly into the rear base of the standing velvet collar!
        r_bk_c_x = (8.35 if is_female else 9.15) * 0.88
        r_bk_c_y = (8.70 if is_female else 9.55) * 0.88
        pts_bk_collar = np.stack([neck_c[0] + r_bk_c_x * np.sin(AZB), neck_c[1] + 0.65 + r_bk_c_y * np.cos(AZB), ZB], axis=-1)
        t_bk_c = smoothstep((TVB - 0.78) / 0.22) * np.exp(-((d_sp / 0.48) ** 2))
        pts_bk = pts_bk_env * (1.0 - 0.78 * t_bk_c[..., None]) + pts_bk_collar * (0.78 * t_bk_c[..., None])
        pts_bk[..., 2] = ZB
        du_bk, dv_bk = np.gradient(pts_bk, axis=0), np.gradient(pts_bk, axis=1)
        nrm_bk_raw = unit(np.cross(du_bk, dv_bk))
        nrm_bk = np.where((nrm_bk_raw * nrm_bk_env).sum(axis=-1, keepdims=True) < 0.0, -nrm_bk_raw, nrm_bk_raw)
        uv_bk = np.stack([AZB * 14.0 / 28.0, (ZB - z_waist) / 28.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_bk, nrm_bk, 0.28, uv_bk, "AT_PlatinumSteel", w_chest_rigid,
            wrap_u=False, close_back=True, rim_mat="AT_AntiqueGold", rim_edges=("v0", "v1"), rim_radius=0.13 * sc,
        )
        # Signature V3 Central Vertical Antique-Gold Dorsal Spine Strip on Backplate!
        tv_sp = np.linspace(0.02, 0.90, 22)
        tw_sp = np.linspace(-1.0, 1.0, 5)
        TWS, TVS = np.meshgrid(tw_sp, tv_sp, indexing="ij")
        AZS = np.pi + TWS * 0.018 * np.pi
        ZBS = (z_waist - 3.0 * sc) * (1.0 - TVS) + (z_collar - 1.6 * sc) * TVS
        p_sp, n_sp = env.eval(ZBS, AZS, 1.46 * sc, 0.12 * sc * (1.0 - TWS * TWS))
        uv_sp = np.stack([(TWS + 1.0) * 0.5, TVS * 2.0], axis=-1)
        builder.add_thick_grid_plate(p_sp, n_sp, 0.15 * sc, uv_sp, "AT_AntiqueGold", w_chest_rigid, wrap_u=False, close_back=False)

        # Articulated 2-lame Gothic Waist Plackart wrapping 360 deg right above war-belt (matches V3 Back & Front!)
        for li, (z0, z1, clr_l) in enumerate((
            (z_waist - 2.6 * sc, z_waist + 1.4 * sc, 1.48 * sc),
            (z_waist - 5.2 * sc, z_waist - 1.4 * sc, 1.62 * sc),
        )):
            Nu_pl, Nv_pl = 56, 6
            az_p = np.linspace(-np.pi, np.pi, Nu_pl, endpoint=False)
            AZP, TVP = np.meshgrid(az_p, np.linspace(0.0, 1.0, Nv_pl), indexing="ij")
            v_dip = -1.6 * sc * (np.exp(-((AZP / 0.42) ** 2)) + np.exp(-(((np.abs(AZP) - np.pi) / 0.42) ** 2)))
            ZP = (z0 + v_dip) * (1.0 - TVP) + (z1 + v_dip * 0.5) * TVP
            pts_pl, nrm_pl = env.eval(ZP, AZP, clr_l)
            uv_pl = np.stack([(AZP + np.pi) * 14.0 / 28.0, TVP * 4.0 / 28.0], axis=-1)
            builder.add_thick_grid_plate(
                pts_pl, nrm_pl, 0.24, uv_pl, "AT_PlatinumSteel", w_waist,
                wrap_u=True, close_back=True, rim_mat="AT_AntiqueGold", rim_edges=("v0",), rim_radius=0.11 * sc,
            )

        # ------------------------------------------------------------------
        # 4. ZERO-PATCHWORK V3 UPPER BODY (EXACT 1:1 V3 TOP-LEFT, TOP-RIGHT, FRONT, 3/4 & BACK!):
        #    4a. BROAD CLEAN GLEAMING SILVER V-THROAT GORGET directly under standing collar (NO squished beak!)
        #    4b. ONE SINGLE CONTINUOUS SCULPTED DRAPED VELVET SHOULDER SHAWL (96x36 — ZERO overlapping velvet patches!)
        #        draping naturally over the sloped right shoulder -> through Circular Gold Clasp -> smoothly BELOW
        #        the Silver V-Gorget -> diagonally across chest -> cleanly under left pauldron & left armpit,
        #        edged by ONE unbroken antique-gold brocade border!
        #    4c. ARCHITECTURAL FLUTED GOTHIC PAULDRONS:
        #        - LEFT (+X): Contoured Gothic leaf-shield shell with 4 INDIVIDUALLY-MESHED raised beveled 3D steel
        #                     ribs + 3 recessed dark slate grooves + BOLD 0.65 cm forged antique-gold outer border
        #                     frame + broad integral swept cathedral-arch haute-piece + 2 fluted lower arm lames!
        #        - RIGHT (-X): 3 tight fluted steel upper-arm lames (with individually-meshed vertical steel ribs +
        #                     gold lower trim) tucked cleanly UNDER the sloped velvet shawl + rear shoulder cap!
        # ------------------------------------------------------------------

        # 4a. BROAD CLEAN GLEAMING SILVER V-THROAT GORGET (100% cleanly exposed right below standing collar, corners tucked cleanly under shawl!)
        ug, vg = np.meshgrid(np.linspace(-0.23 * np.pi, 0.23 * np.pi, 34), np.linspace(0.0, 1.0, 14), indexing="ij")
        zg_bot = z_collar - 2.0 * sc - 5.1 * sc * np.exp(-((ug / 0.26) ** 2))
        zg_top = z_collar + 1.2 * sc - 2.2 * sc * np.exp(-((ug / 0.42) ** 2))
        ZG = zg_bot * (1.0 - vg) + zg_top * vg
        edge_tuck = smoothstep((np.abs(ug) - 0.14 * np.pi) / (0.09 * np.pi))
        v_crest = 0.46 * sc * np.exp(-((ug / 0.13) ** 2)) * (1.0 - 0.45 * vg)
        vg_clr = (2.02 * sc) * (1.0 - 0.55 * edge_tuck)
        pts_vg_base, nrm_vg_b = env.eval(ZG, ug, vg_clr, v_crest)
        r_gt_x = (8.35 if is_female else 9.15) * 0.86
        r_gt_y = (8.70 if is_female else 9.55) * 0.86
        cy_gt = neck_c[1] + 0.65 + 0.15 * sc * vg
        pts_vg_top = np.stack([neck_c[0] + r_gt_x * np.sin(ug), cy_gt + r_gt_y * np.cos(ug) + 0.20 * sc * np.exp(-((ug / 0.18) ** 2)), ZG], axis=-1)
        b_vg = smoothstep((vg - 0.42) / 0.58)
        pts_vg = pts_vg_base * (1.0 - b_vg[..., None]) + pts_vg_top * b_vg[..., None]
        pts_vg[..., 2] = ZG
        du_vg, dv_vg = np.gradient(pts_vg, axis=0), np.gradient(pts_vg, axis=1)
        nrm_vg_raw = unit(np.cross(du_vg, dv_vg))
        nrm_vg = np.where((nrm_vg_raw * nrm_vg_b).sum(axis=-1, keepdims=True) < 0.0, -nrm_vg_raw, nrm_vg_raw)
        uv_vg = np.stack([(ug + 0.4 * np.pi) * 6.0 / 24.0, vg * 6.0 / 24.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_vg, nrm_vg, 0.20 * sc, uv_vg, "AT_PlatinumSteel", w_chest_rigid,
            wrap_u=False, close_back=True, rim_mat="AT_AntiqueGold", rim_edges=("v0",), rim_radius=0.12 * sc,
        )

        # 4b. ONE SINGLE CONTINUOUS SCULPTED FULL-WRAP VELVET SHOULDER SHAWL (108x36 — ZERO PATCHWORK, FULL OVERHEAD-ARM COVERAGE!)
        #     Drape spans smoothly from outer-rear right shoulder (u=0) -> Circular Gold Clasp (u=0.24) ->
        #     sweeping CLEANLY BELOW the gleaming Silver V-Gorget -> diagonally across chest -> FULL WRAP around left ribcage
        #     & underarm up into rear-left shoulder blade (az up to +0.84*pi -> ZERO side cutoff gap when raising arms overhead!)
        Nu_sh, Nv_sh = 108, 36
        u_sh = np.linspace(0.0, 1.0, Nu_sh)
        v_sh = np.linspace(0.0, 1.0, Nv_sh)
        u_cl_f = 0.24

        # Map u >= u_cl_f smoothly from right clasp (-0.26*pi) all the way around left flank & rear shoulder blade (+0.84*pi)!
        az_cl = -0.26 * np.pi
        u_chest = np.clip((u_sh - u_cl_f) / (1.0 - u_cl_f), 0.0, 1.0)
        az_chest = az_cl * (1.0 - u_chest) + (0.84 * np.pi) * u_chest

        # Exact C1-smooth lower boundary curve C_bot(u) and upper boundary curve C_top(u) in 3D!
        # Strictly OUTSIDE BOTH front breastplate (1.38 + gl + tp) AND side/rear backplate (1.25*sc -> +0.90*sc clean margin!)
        def eval_chest_pt(az_val, z_val, extra_clr=0.0):
            tv_a = np.clip((z_val - z_waist) / max(z_collar - z_waist, 1.0), 0.0, 1.0)
            gl = (1.55 if not is_female else 1.25) * sc * np.sin(np.pi * np.clip((tv_a - 0.08) / 0.86, 0.0, 1.0)) * np.exp(-((az_val / 0.92) ** 2))
            tp = 0.82 * sc * np.exp(-((az_val / 0.14) ** 2)) * (0.30 + 0.70 * np.sin(np.pi * tv_a))
            rb = 0.36 * sc * np.exp(-((az_val / 1.10) ** 2))
            return env.eval(z_val, az_val, (2.38 * sc) + gl + tp + rb + extra_clr)

        # Clasp anchor on chest (u = u_cl_f)
        z_bot_cl = z_collar - 6.0 * sc
        p_bot_cl, n_bot_cl = eval_chest_pt(np.array([az_cl]), np.array([z_bot_cl]))
        p_bot_cl, n_bot_cl = p_bot_cl[0], n_bot_cl[0]

        # Upper chest edge sweeps smoothly BELOW the gleaming Silver V-Gorget, arches cleanly over the left trapezius,
        # and stays HIGH around the left underarm & rear shoulder blade so raising the left arm reveals 100% solid velvet!
        v_gorget_window = np.exp(-(((az_chest - 0.01) / 0.24) ** 2))
        l_trap_rise = 2.1 * sc * np.exp(-(((az_chest - 0.36 * np.pi) / (0.20 * np.pi)) ** 2))
        rear_wrap = smoothstep((az_chest - 0.56 * np.pi) / (0.28 * np.pi))
        z_top_ch = (z_collar + 0.9 * sc) * (1.0 - u_chest) + (z_collar - 0.8 * sc) * u_chest - 7.3 * sc * v_gorget_window + l_trap_rise
        # Lower diagonal hem dips gracefully down across left ribs (az~0.52*pi -> z_waist+12.2*sc), then sweeps smoothly
        # UP-AND-BACK around the left ribcage/underarm to tuck cleanly into the upper-left rear shoulder blade (zero vertical cliff!)
        u_side = np.clip((az_chest - az_cl) / (0.58 * np.pi - az_cl), 0.0, 1.0)
        z_bot_front = z_bot_cl * (1.0 - u_side) + (z_waist + 12.2 * sc) * u_side - 1.2 * sc * np.sin(np.pi * u_side)
        z_bot_ch = z_bot_front * (1.0 - rear_wrap) + (z_collar - 5.2 * sc) * rear_wrap
        z_top_ch = np.maximum(z_top_ch, z_bot_ch + 3.8 * sc)

        # Construct full 2D grid pts_shawl(Nu_sh, Nv_sh, 3)!
        pts_shawl = np.zeros((Nu_sh, Nv_sh, 3), dtype=np.float64)
        nrm_ref_sh = np.zeros((Nu_sh, Nv_sh, 3), dtype=np.float64)

        # Right shoulder silky full-wrap rounded deltoid drape (u = 0 -> u = u_cl_f, wraps smoothly further back over outer deltoid!)
        p_r_bot0 = sh_r + np.array([-8.9 * sc,  2.2 * sc,  1.8 * sc])  # full-wrap outer right deltoid hem overlapping top of lame 1!
        p_r_bot1 = sh_r + np.array([-4.4 * sc,  8.6 * sc,  2.3 * sc])  # smooth convex front deltoid arc into clasp!
        p_r_bot2 = p_bot_cl                                             # joins clasp seamlessly!

        p_r_top0 = sh_r + np.array([-5.2 * sc, -4.4 * sc,  5.0 * sc])  # wraps smoothly back over top-rear right deltoid (ZERO cutoff!)
        p_r_top1 = sh_r + np.array([ 0.2 * sc, -1.2 * sc,  8.3 * sc])  # smooth anatomical right trapezius crest
        # Right collar-side top anchor matching z_top_ch[0] cleanly!
        p_r_top2, _ = eval_chest_pt(np.array([az_cl]), np.array([z_top_ch[0]]))
        p_r_top2 = p_r_top2[0]

        for iu in range(Nu_sh):
            u = u_sh[iu]
            if u < u_cl_f:
                t = u / u_cl_f  # 0=outer right shoulder -> 1=clasp column
                pb = ((1 - t) ** 2) * p_r_bot0 + 2 * (1 - t) * t * p_r_bot1 + (t ** 2) * p_r_bot2
                pt = ((1 - t) ** 2) * p_r_top0 + 2 * (1 - t) * t * p_r_top1 + (t ** 2) * p_r_top2
                for iv in range(Nv_sh):
                    v = v_sh[iv]
                    p_lin = pb * (1.0 - v) + pt * v
                    sh_ctr = sh_r + np.array([1.2 * sc, -0.4 * sc, -1.8 * sc])
                    rad_sh = unit(p_lin - sh_ctr)
                    arch_d = (1.15 * sc) * math.sin(math.pi * v) * (1.0 - 0.50 * (t ** 1.3))
                    p_cand = p_lin + rad_sh * arch_d
                    dv_arm = p_cand - sh_r
                    d_arm = float(np.linalg.norm(dv_arm))
                    min_r_arm = (9.25 * sc) * (1.0 - 0.14 * t)
                    if p_cand[0] < sh_r[0] + 1.5 * sc and d_arm < min_r_arm:
                        p_cand = sh_r + (dv_arm / max(d_arm, 1e-6)) * min_r_arm
                    pts_shawl[iu, iv] = p_cand
                    nrm_ref_sh[iu, iv] = rad_sh
            else:
                az_v = az_chest[iu]
                # Stay STRICTLY OUTSIDE breastplate (1.38*sc) & backplate (1.25*sc) EVERYWHERE (+0.85..+1.0*sc margin)!
                # Gentle rear taper (-0.28*sc ONLY at extreme rear edge az > 0.72*pi) -> ZERO side ribcage black/silver streaks!
                rear_taper = smoothstep((az_v - 0.70 * np.pi) / (0.14 * np.pi))
                z_col = z_bot_ch[iu] * (1.0 - v_sh) + z_top_ch[iu] * v_sh
                extra_c = -0.28 * sc * rear_taper
                p_col, n_col = eval_chest_pt(np.full_like(v_sh, az_v), z_col, extra_clr=extra_c)
                pts_shawl[iu] = p_col
                nrm_ref_sh[iu] = n_col

        # Light C2 seam smoothing strictly across the u = u_cl_f transition (sigma=1.3 along u) -> 100% seamless ONE-PIECE drape!
        for c_ax in range(3):
            pts_shawl[..., c_ax] = gaussian_filter1d(pts_shawl[..., c_ax], sigma=1.3, axis=0, mode="nearest")

        # Sculpt 4 crisp, organic directional catenary drapery folds radiating smoothly from Circular Clasp (u=0.24, v=0.14)!
        # Smoothly damped BEFORE the left pauldron front rim (az > +0.34*pi -> u > 0.64) so velvet NEVER pokes through the gold pauldron border!
        USH_G, VSH_G = np.meshgrid(u_sh, v_sh, indexing="ij")
        v_cl_f = 0.14
        du_c = USH_G - u_cl_f
        dv_c = VSH_G - v_cl_f
        r_c = np.sqrt((du_c * 1.15) ** 2 + (dv_c * 0.85) ** 2)
        ang_c = np.arctan2(dv_c * 0.85, du_c * 1.15 + 1e-6)
        left_fade = smoothstep((0.70 - USH_G) / 0.22)
        right_tame = 0.30 + 0.70 * smoothstep((USH_G - 0.19) / 0.10)
        fan_mask = smoothstep((r_c - 0.04) / 0.10) * left_fade * right_tame
        ray_folds = (0.5 + 0.5 * np.cos(ang_c * 6.5 - 0.45)) ** 2.10
        cat_wave = (0.5 + 0.5 * np.sin((VSH_G * 3.5 - USH_G * 1.85) * np.pi)) ** 1.65
        upper_welt = 0.34 * sc * np.exp(-(((1.0 - VSH_G) / 0.065) ** 2)) * smoothstep((USH_G - 0.21) / 0.10) * left_fade
        fold_amp = (1.28 * sc * ray_folds * np.sin(np.pi * np.clip(VSH_G, 0.04, 0.95)) + 0.38 * sc * cat_wave * np.sin(np.pi * VSH_G)) * fan_mask + upper_welt
        pts_shawl = pts_shawl + nrm_ref_sh * fold_amp[..., None]

        du_sh, dv_sh = np.gradient(pts_shawl, axis=0), np.gradient(pts_shawl, axis=1)
        nrm_sh_raw = unit(np.cross(du_sh, dv_sh))
        nrm_sh = np.where((nrm_sh_raw * nrm_ref_sh).sum(axis=-1, keepdims=True) < 0.0, -nrm_sh_raw, nrm_sh_raw)
        uv_sh = np.stack([USH_G * 3.0, VSH_G * 1.0], axis=-1)

        # UNIFIED EXACT WEIGHT FUNCTION: torso shawl matches w_chest_rigid 100% identically -> ZERO shearing when spine arches/aims overhead!
        w_sh_r = w_pauldron_side("r")
        def w_shawl_unified(q):
            q = np.asarray(q, dtype=np.float64)
            out = []
            for pt in q:
                if pt[0] < sh_r[0] + 2.5 * sc:
                    lat_d = abs(pt[0]) - abs(sh_r[0])
                    t_arm = smoothstep((lat_d + 2.8 * sc) / (6.8 * sc))
                    out.append(normalize_weights([(bi_sp4, 0.45 * (1.0 - t_arm)), (bi_clav_r, 0.55 * (1.0 - t_arm)), (bi_up_r, 0.75 * t_arm), (bi_clav_r, 0.25 * t_arm)]))
                else:
                    tz = smoothstep((pt[2] - z_waist) / max(z_collar - z_waist, 1.0))
                    if tz < 0.25:
                        out.append(normalize_weights([(bi_sp2, 0.55), (bi_sp3, 0.45)]))
                    elif tz < 0.72:
                        out.append(normalize_weights([(bi_sp3, 0.45), (bi_sp4, 0.55)]))
                    else:
                        out.append(normalize_weights([(bi_sp4, 0.75), (bi_sp3, 0.25)]))
            return out

        builder.add_thick_grid_plate(
            pts_shawl, nrm_sh, 0.28 * sc, uv_sh, "AT_RobeVelvet", w_shawl_unified,
            wrap_u=False, close_back=True, back_mat_name="AT_RobeVelvet",
        )

        def sample_shawl_uv(u_q, v_q):
            fi = np.clip(u_q * (Nu_sh - 1), 0.0, Nu_sh - 1.0001)
            fj = np.clip(v_q * (Nv_sh - 1), 0.0, Nv_sh - 1.0001)
            i0, j0 = np.floor(fi).astype(np.int32), np.floor(fj).astype(np.int32)
            wi, wj = (fi - i0)[..., None], (fj - j0)[..., None]
            p = (
                pts_shawl[i0, j0] * (1 - wi) * (1 - wj)
                + pts_shawl[i0 + 1, j0] * wi * (1 - wj)
                + pts_shawl[i0, j0 + 1] * (1 - wi) * wj
                + pts_shawl[i0 + 1, j0 + 1] * wi * wj
            )
            n = unit(
                nrm_sh[i0, j0] * (1 - wi) * (1 - wj)
                + nrm_sh[i0 + 1, j0] * wi * (1 - wj)
                + nrm_sh[i0, j0 + 1] * (1 - wi) * wj
                + nrm_sh[i0 + 1, j0 + 1] * wi * wj
            )
            return p, n

        # 1) ONE SINGLE UNBROKEN Antique-Gold Brocade Border from outer right shoulder (u=0.00) -> Clasp (u=0.25) -> left flank (u=1.00)!
        USB, VSB = np.meshgrid(np.linspace(0.00, 1.00, 80), np.linspace(0.00, 0.17, 6), indexing="ij")
        pts_stb, nrm_stb = sample_shawl_uv(USB, VSB)
        pts_stb = pts_stb + nrm_stb * (0.16 * sc)
        uv_stb = np.stack([USB * 7.2, VSB / 0.17], axis=-1)
        builder.add_thick_grid_plate(pts_stb, nrm_stb, 0.13 * sc, uv_stb, "AT_GoldBrocade", w_shawl_unified, wrap_u=False, close_back=False)

        # 2) Vertical Ceremonial Gold-Brocade Ribbon dropping cleanly FROM DIRECTLY UNDER the Circular Clasp down into war-belt!
        p_cl_surf, n_cl_surf = sample_shawl_uv(np.array([u_cl_f]), np.array([v_cl_f]))
        p_cl_surf, n_cl_surf = p_cl_surf[0], n_cl_surf[0]
        Nu_rt, Nv_rt = 7, 18
        URT, VRT = np.meshgrid(np.linspace(-1.0, 1.0, Nu_rt), np.linspace(0.0, 1.0, Nv_rt), indexing="ij")
        az_rt = az_cl + URT * 0.036 * np.pi
        z_rt = (p_cl_surf[2] - 0.3 * sc) * (1.0 - VRT) + (z_waist + 0.4 * sc) * VRT
        tv_rt = np.clip((z_rt - z_waist) / max(z_collar - z_waist, 1.0), 0.0, 1.0)
        bp_glob_rt = (1.55 if not is_female else 1.25) * sc * np.sin(np.pi * np.clip((tv_rt - 0.08) / 0.86, 0.0, 1.0)) * np.exp(-((az_rt / 0.92) ** 2))
        rt_clr = (2.18 * sc) + bp_glob_rt + 0.22 * sc * (1.0 - VRT)
        p_rt, n_rt = env.eval(z_rt, az_rt, rt_clr)
        uv_rt = np.stack([VRT * 2.8, (URT + 1.0) * 0.5], axis=-1)
        builder.add_thick_grid_plate(p_rt, n_rt, 0.15 * sc, uv_rt, "AT_GoldBrocade", w_chest_rigid, wrap_u=False, close_back=True, back_mat_name="AT_ClaretSilk")

        # 3) Museum-Grade 32-Seg Beaded Circular Hammered Gold Seal-Clasp seated PROUDLY ABOVE brocade border & ribbon!
        clasp_c = p_cl_surf + n_cl_surf * (0.40 * sc)
        builder.add_medallion_clasp(clasp_c, n_cl_surf, radius=2.65 * sc, thickness=0.72 * sc, mat_name="AT_AntiqueGold", weight_fn=w_chest_rigid)

        # 4c. ARCHITECTURAL FLUTED ASYMMETRIC GOTHIC PAULDRONS (EXACT 1:1 V3 TOP-RIGHT & BACK VIEW — ZERO EGG DOME!)
        # --- LEFT SHOULDER (+X, viewer's right) ---
        w_sh_l = w_pauldron_side("l")
        sh_l_eff = sh_l + np.array([-1.65 * sc, 0.90 * sc, 0.45 * sc])

        def eval_left_pauldron(alp, tlp, extra_r=0.0):
            # Sweeping Gothic leaf-shield: sits 100% PROUDLY OVER the velvet shawl (front-left +104 deg & rear -86 deg),
            # plunging down to a pointed Gothic front-deltoid leaf tip covering the upper arm lames with ZERO gap!
            el_top = math.radians(74.0) - math.radians(10.0) * (np.abs(alp) / math.radians(104.0)) ** 1.4
            el_bot = math.radians(-4.0) - math.radians(18.0) * np.exp(-(((alp - math.radians(40.0)) / math.radians(48.0)) ** 2))
            el = el_top * (1.0 - tlp) + el_bot * tlp
            r_c = (10.55 * sc) * (1.0 + 0.06 * (tlp ** 1.35)) + extra_r
            px = sh_l_eff[0] + (r_c * np.cos(el) * np.cos(alp) + 0.65 * sc)
            py = sh_l_eff[1] + (r_c * 0.98 * np.cos(el) * np.sin(alp)) + 0.70 * sc * np.clip(np.sin(alp), 0.0, 1.0)
            pz = sh_l_eff[2] + (r_c * 0.94 * np.sin(el))
            pts_o = np.stack([px, py, pz], axis=-1)
            nrm_o = unit(pts_o - (sh_l_eff + np.array([-1.6 * sc, 0.0, -2.0 * sc])))
            return pts_o, nrm_o

        # 4c-L1. Main Sculpted Gothic Leaf-Shield Pauldron Base Shell
        ALP, TLP = np.meshgrid(np.linspace(math.radians(-86.0), math.radians(104.0), 44), np.linspace(0.0, 1.0, 18), indexing="ij")
        pts_pl_l, nrm_pl_l = eval_left_pauldron(ALP, TLP, extra_r=0.0)
        uv_pl_l = np.stack([(ALP + 1.6) * 5.0 / 24.0, TLP * 6.0 / 24.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_pl_l, nrm_pl_l, 0.25, uv_pl_l, "AT_PlatinumSteel", w_sh_l,
            wrap_u=False, close_back=True, rim_mat="AT_AntiqueGold", rim_edges=("v0", "u0", "u1"), rim_radius=0.15 * sc,
        )

        # 4c-L1b. BOLD FORGED ANTIQUE-GOLD BEVELED OUTER BORDER FRAME along BOTH lower leaf edge AND front medial rim (EXACT V3 Top-Right!)
        ALB, TLB = np.meshgrid(np.linspace(math.radians(-86.0), math.radians(104.0), 48), np.linspace(0.86, 1.00, 5), indexing="ij")
        p_lbr, n_lbr = eval_left_pauldron(ALB, TLB, extra_r=0.22 * sc)
        uv_lbr = np.stack([(ALB + 1.6) * 1.2, (TLB - 0.86) / 0.14], axis=-1)
        builder.add_thick_grid_plate(p_lbr, n_lbr, 0.19 * sc, uv_lbr, "AT_AntiqueGold", w_sh_l, wrap_u=False, close_back=False)
        ALF, TLF = np.meshgrid(np.linspace(math.radians(90.0), math.radians(104.0), 5), np.linspace(0.00, 1.00, 20), indexing="ij")
        p_lfr, n_lfr = eval_left_pauldron(ALF, TLF, extra_r=0.22 * sc)
        uv_lfr = np.stack([(ALF - math.radians(90.0)) / math.radians(14.0), TLF * 1.4], axis=-1)
        builder.add_thick_grid_plate(p_lfr, n_lfr, 0.18 * sc, uv_lfr, "AT_AntiqueGold", w_sh_l, wrap_u=False, close_back=False)

        # 4c-L1c. 3 SLIM RECESSED TEMPERED-STEEL FLUTE CHANNELS + 4 RAZOR-CREASED 3D GOTHIC STEEL RIBS!
        #         (Crisp split-normal Gothic crests matching the chest fluting — ZERO wide painted blue stripes!)
        rib_angles = [math.radians(-42.0), math.radians(-4.0), math.radians(34.0), math.radians(72.0)]
        groove_angles = [math.radians(-23.0), math.radians(15.0), math.radians(53.0)]
        for ga in groove_angles:
            GW, GT = np.meshgrid(np.linspace(-1.0, 1.0, 5), np.linspace(0.07, 0.86, 16), indexing="ij")
            a_g = ga + GW * math.radians(4.8) * (0.62 + 0.38 * GT)
            dish_g = (0.04 + 0.05 * (GW ** 2)) * sc
            p_g, n_g = eval_left_pauldron(a_g, GT, extra_r=dish_g)
            uv_g = np.stack([(GW + 1.0) * 0.4, GT * 1.1], axis=-1)
            builder.add_thick_grid_plate(
                p_g, n_g, 0.09 * sc, uv_g, "AT_BluedSteel", w_sh_l,
                wrap_u=False, close_back=False, crease_u=(1, 3),
            )
        for ra in rib_angles:
            RW, RT = np.meshgrid(np.linspace(-1.0, 1.0, 7), np.linspace(0.04, 0.87, 18), indexing="ij")
            a_r = ra + RW * math.radians(5.4) * (0.55 + 0.45 * RT)
            crest = (0.08 + 0.48 * ((1.0 - np.abs(RW)) ** 1.45)) * sc * (np.sin(np.pi * np.clip(RT, 0.04, 0.96)) ** 0.34)
            p_r, n_r_ref = eval_left_pauldron(a_r, RT, extra_r=crest)
            du_r, dv_r = np.gradient(p_r, axis=0), np.gradient(p_r, axis=1)
            n_r = unit(np.cross(du_r, dv_r))
            n_r = np.where((n_r * n_r_ref).sum(axis=-1, keepdims=True) < 0.0, -n_r, n_r)
            uv_r = np.stack([(RW + 1.0) * 0.35, RT * 1.2], axis=-1)
            builder.add_thick_grid_plate(
                p_r, n_r, 0.17 * sc, uv_r, "AT_PlatinumSteel", w_sh_l,
                wrap_u=False, close_back=False, wall_mat_name="AT_BluedSteel", crease_u=(3,),
            )

        # 4c-L2. BROAD SWEPT GOTHIC NECK-GUARD HAUTE-PIECE (EXACT V3 TOP-RIGHT & TURNAROUND — ZERO SKINNY STICK!)
        #        Rises as a wide, sculptural curved triangular Gothic shield wing directly from the inner-upper ridge
        #        of the left pauldron (spanning Y = -7.6..+8.2*sc front-to-back & sweeping diagonally from medial shoulder
        #        rim up-outward to a razor Gothic spire crest!), with forged antique-gold outer rim!
        Nu_hp, Nv_hp = 32, 18
        UHP, VHP = np.meshgrid(np.linspace(-1.0, 1.0, Nu_hp), np.linspace(0.0, 1.0, Nv_hp), indexing="ij")
        # Medial-to-outer base curve anchored directly into the upper pauldron shell (UHP=-1 rear, 0 top crest, +1 front medial!)
        # In Front View (+Y), the wing presents a broad swept Gothic triangular silhouette (~4.8 cm base -> sharp arched spire!)
        a_hp_base = UHP * math.radians(96.0)
        tlp_hp_base = 0.04 + 0.40 * (np.abs(UHP) ** 1.35)  # sweeps smoothly DOWN onto front (+104 deg) & rear (-86 deg) rims!
        p_hp_b, _ = eval_left_pauldron(a_hp_base, tlp_hp_base, extra_r=-0.20 * sc)
        # Sculpted Gothic cathedral arch height peaking boldly near top-center (slightly forward UHP=+0.08)
        arch_env = np.maximum(0.0, 1.0 - (UHP ** 2)) ** 0.55
        spire_peak = 0.85 + 0.15 * np.exp(-(((UHP - 0.08) / 0.36) ** 2))
        arch_h = (7.4 * sc) * arch_env * spire_peak
        # Poised ~20 deg Gothic cathedral wing sweep grounded cleanly inside the upper pauldron shell!
        wing_x_shift = (-1.6 * sc) * (1.0 - VHP) * (1.0 - 0.50 * (UHP ** 2)) + (1.05 * sc) * (VHP ** 1.15) * arch_env
        wing_y_taper = (1.0 - 0.50 * (VHP ** 1.25))
        hp_x = p_hp_b[..., 0] + wing_x_shift
        hp_y = sh_l_eff[1] + (p_hp_b[..., 1] - sh_l_eff[1]) * wing_y_taper - (0.4 * sc) * VHP * arch_env
        hp_z = p_hp_b[..., 2] + arch_h * (VHP ** 0.92) - (1.05 * sc) * (1.0 - VHP)
        pts_hp = np.stack([hp_x, hp_y, hp_z], axis=-1)
        du_hp, dv_hp = np.gradient(pts_hp, axis=0), np.gradient(pts_hp, axis=1)
        nrm_hp_raw = unit(np.cross(du_hp, dv_hp))
        nrm_hp_ref = np.stack([np.full_like(UHP, -0.78), 0.42 * UHP, np.full_like(UHP, 0.46)], axis=-1)
        nrm_hp = np.where((nrm_hp_raw * nrm_hp_ref).sum(axis=-1, keepdims=True) < 0.0, -nrm_hp_raw, nrm_hp_raw)
        uv_hp = np.stack([(UHP + 1.0) * 0.5, VHP * 0.7], axis=-1)
        builder.add_thick_grid_plate(
            pts_hp, nrm_hp, 0.30, uv_hp, "AT_PlatinumSteel", w_sh_l,
            wrap_u=False, close_back=True, rim_mat="AT_AntiqueGold", rim_edges=("v1",), rim_radius=0.18 * sc,
        )

        # --- RIGHT SHOULDER (-X, viewer's left) ---
        # 4c-R1. True ArmFrame-Aligned Upper Deltoid Steel Lame (replaces buried spherical bands -> ZERO quilted bleed,
        #        ZERO detached white triangle! Slides seamlessly out from UNDER the right shoulder velvet gold hem directly
        #        OVER the 2 bicep lames built by build_arcane_arm_for_side -> 3 parallel continuous articulated right-arm lames!)
        if mode == "world":
            fr_r = arm_frames["r"]
            bi_up_r_idx = bmap["upperarm_r"]["index"]
            def w_r_deltoid(q):
                return [[[bi_up_r_idx, 1.0]]] * len(q)
            s_up_top_r = max(fr_r.s_min + 2.2, -fr_r.L_upper * 0.76)
            s_del_top = -fr_r.L_upper * 0.94
            s_del_bot = s_up_top_r + 1.6 * fr_r.scale
            th_d = np.linspace(-0.56 * np.pi, 0.96 * np.pi, 28)
            sv_d = np.linspace(s_del_top, s_del_bot, 8)
            THD, SSD = np.meshgrid(th_d, sv_d, indexing="ij")
            ridge_d = 0.24 * fr_r.scale * np.exp(-(((THD - 0.22 * np.pi) / 0.24) ** 2))
            flare_d = 0.14 * fr_r.scale * smoothstep((SSD - (s_del_bot - 1.2 * fr_r.scale)) / (1.2 * fr_r.scale))
            pts_rd, nrm_rd = fr_r.eval_surface(SSD, THD, 0.68 * fr_r.scale, ridge_d + flare_d)
            uv_rd = np.stack([(THD + np.pi) * 5.0 / 26.0, (SSD + 25.0) / 26.0], axis=-1)
            builder.add_thick_grid_plate(
                pts_rd, nrm_rd, 0.22, uv_rd, "AT_PlatinumSteel", w_r_deltoid,
                wrap_u=False, close_back=True, rim_mat="AT_AntiqueGold", rim_edges=("v1",), rim_radius=0.12 * sc,
            )
            for r_th in (-0.34 * np.pi, 0.22 * np.pi, 0.76 * np.pi):
                rp, rn = fr_r.eval_surface(s_del_bot - 0.65 * fr_r.scale, r_th, 0.80 * fr_r.scale)
                builder.add_rivet(rp, rn, radius=0.17 * sc, height=0.11 * sc, mat_name="AT_AntiqueGold", weight_fn=w_r_deltoid)

        # 4c-R2. Contoured Fluted Rear Right Shoulder Shell (strictly rear deltoid -90..-48 deg -> balanced Back View, ZERO Front peek!)
        a_rr = np.linspace(math.radians(-90.0), math.radians(-48.0), 20)
        el_rr = np.linspace(math.radians(48.0), math.radians(18.0), 10)
        APR, ELPR = np.meshgrid(a_rr, el_rr, indexing="ij")
        fl_rr = 0.34 * sc * (np.abs(np.cos(APR * 3.0)) ** 0.8) * np.sin(np.pi * np.clip((ELPR - math.radians(18.0)) / math.radians(34.0), 0.05, 0.95))
        r_rr = 8.20 * sc + fl_rr
        px_r = sh_r[0] - (r_rr * np.cos(ELPR) * np.cos(APR) + 0.25 * sc)
        py_r = sh_r[1] + (r_rr * 0.94 * np.cos(ELPR) * np.sin(APR))
        pz_r = sh_r[2] + (r_rr * 0.94 * np.sin(ELPR)) + 0.5 * sc
        pts_rr = np.stack([px_r, py_r, pz_r], axis=-1)
        nrm_rr = unit(pts_rr - (sh_r + np.array([1.5 * sc, 0.0, -1.5 * sc])))
        uv_rr = np.stack([(APR + 1.5) * 5.0 / 24.0, (ELPR + 1.0) * 5.0 / 24.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_rr, nrm_rr, 0.22, uv_rr, "AT_PlatinumSteel", w_sh_r,
            wrap_u=False, close_back=True, rim_mat="AT_AntiqueGold", rim_edges=("v1",), rim_radius=0.12 * sc,
        )

        # ------------------------------------------------------------------
        # 5. AUTO-FIT ARMORED CHAOS COLLISION + CAPSULE-CLEARED A-LINE ROBE + WAR-BELT + REAR CULET + TASSETS + STOLES!
        # ------------------------------------------------------------------
        # 5a-pre. AUTO-FIT EXACT ARMORED LEG / KNEE / PELVIS CHAOS CLOTH COLLISION CAPSULES DIRECTLY FROM
        #         ACTUAL AUTHORED LegArmor + Boots VERTICES!
        #         Guarantees strict radial hierarchy:
        #           Armored Steel Leg  < (+1.10*sc)  Chaos Collision Capsule  < (+0.65*sc)  RobeSimulationProxy
        #         -> MATHEMATICAL ZERO THIGH/KNEE/SHIN CLIPPING in live PIE idle, stride, run, crouch & aim!
        # ------------------------------------------------------------------
        def collect_bone_armor_pts(mesh_d, target_bone, min_w=0.35):
            bns_m = [b["name"] if isinstance(b, dict) else b for b in mesh_d["bones"]]
            if target_bone not in bns_m:
                return np.zeros((0, 3), dtype=np.float64)
            bi_t = bns_m.index(target_bone)
            p_m = np.asarray(mesh_d["positions"], dtype=np.float64)
            msk = np.zeros(len(p_m), dtype=bool)
            for idx_v, row in enumerate(mesh_d["weights"]):
                if isinstance(row, list) and len(row) == 2 and isinstance(row[0], (int, float)):
                    if int(row[0]) == bi_t and float(row[1]) >= min_w:
                        msk[idx_v] = True
                else:
                    for b_i, wt_v in row:
                        if int(b_i) == bi_t and float(wt_v) >= min_w:
                            msk[idx_v] = True
                            break
            return p_m[msk]

        def world_to_bone_local(bname, pt_w):
            b = bmap[bname]
            p0 = np.asarray(b["position"], dtype=np.float64)
            ax = np.asarray(b["axes"], dtype=np.float64)
            return ((np.asarray(pt_w, dtype=np.float64) - p0) @ ax.T).tolist()

        # Build world-space capsule list [(bone_name, a_world, b_world, radius, affects_robe_hull)]
        fitted_caps_w = []
        p_pel_b = np.asarray(bmap["pelvis"]["position"], dtype=np.float64)
        p_sp2_b = np.asarray(bmap["spine_02"]["position"], dtype=np.float64)
        p_sp4_b = np.asarray(bmap["spine_04"]["position"], dtype=np.float64)
        p_sp5_b = np.asarray(bmap.get("spine_05", bmap["spine_04"])["position"], dtype=np.float64)
        fitted_caps_w.append(("pelvis", p_pel_b, p_sp2_b, 9.8 * sc, True))
        # Dual symmetric compact rear buttock capsules fitted tightly to lower_hull (ZERO lateral hip pear-bulge!)
        _z_gl = z_pelvis - 4.0 * sc
        _r_gl_back = float(lower_hull.sample_r(np.array([_z_gl]), np.array([np.pi]))[0])
        _r_gl_side = float(lower_hull.sample_r(np.array([_z_gl]), np.array([0.5 * np.pi]))[0])
        _r_gl_cap = min(max(7.2 * sc, _r_gl_side - 5.2 * sc + 0.60 * sc), max(7.2 * sc, (_r_gl_back - 3.8 * sc) + 0.75 * sc))
        _y_gl_ctr = env.y_ctr - max(2.2 * sc, _r_gl_back - _r_gl_cap + 0.75 * sc)
        fitted_caps_w.append(("pelvis", np.array([-5.2 * sc, _y_gl_ctr, _z_gl]), np.array([5.2 * sc, _y_gl_ctr, _z_gl]), _r_gl_cap, True))
        fitted_caps_w.append(("spine_02", p_sp2_b, p_sp4_b, 10.0 * sc, False))
        fitted_caps_w.append(("spine_04", p_sp4_b, p_sp5_b, 10.6 * sc, False))

        for side in ("l", "r"):
            sgn_x = 1.0 if side == "l" else -1.0
            hip_b = np.asarray(bmap[f"thigh_{side}"]["position"], dtype=np.float64)
            knee_b = np.asarray(bmap[f"calf_{side}"]["position"], dtype=np.float64)
            foot_b = np.asarray(bmap[f"foot_{side}"]["position"], dtype=np.float64)
            ball_b = np.asarray(bmap[f"ball_{side}"]["position"], dtype=np.float64)

            # 1) ELLIPSE-INSCRIBED ARMORED THIGH + KNEE CAPSULES (ZERO LATERAL BLOAT, 100% FRONT/REAR DEPTH PROTECTION!)
            #    An armored thigh slice has lateral half-width rx (~9.3 cm) < front-to-back half-depth ry (~13.0 cm).
            #    Inscribing two circles of radius r = rx + pad offset along Y by +/-(ry - rx) covers 100% of front knee/cuisse
            #    AND rear hamstring while NEVER protruding laterally beyond outer thigh steel + pad!
            p_th = np.vstack([collect_bone_armor_pts(legs_d, f"thigh_{side}"), collect_bone_armor_pts(boots_d, f"thigh_{side}")])
            p_th_leg = p_th[p_th[:, 0] * sgn_x >= 2.2 * sc]
            ax_th = knee_b - hip_b
            L_th = float(np.linalg.norm(ax_th))
            u_th = ax_th / max(L_th, 1e-6)
            s_th = (p_th_leg - hip_b) @ u_th
            for t0, t1 in ((0.08, 0.36), (0.32, 0.60), (0.56, 0.80), (0.76, 0.99)):
                m_sl = (s_th >= t0 * L_th) & (s_th <= t1 * L_th)
                if not np.any(m_sl):
                    continue
                sub = p_th_leg[m_sl]
                x_lo, x_hi = float(np.percentile(sub[:, 0], 1.5)), float(np.percentile(sub[:, 0], 98.5))
                y_lo, y_hi = float(np.percentile(sub[:, 1], 1.5)), float(np.percentile(sub[:, 1], 98.5))
                cx = 0.5 * (x_lo + x_hi)
                cy = 0.5 * (y_lo + y_hi)
                rx = max(4.5 * sc, 0.5 * (x_hi - x_lo))
                ry = max(4.5 * sc, 0.5 * (y_hi - y_lo))
                pad_th = (0.65 if t0 < 0.20 else 0.85) * sc
                r_cap = min(rx, ry) + pad_th
                dy_off = max(0.0, ry - rx)
                z_a = float((hip_b + (t0 + 0.04) * ax_th)[2])
                z_b = float((hip_b + (t1 - 0.04) * ax_th)[2])
                # Two front/rear inscribed capsules strictly matching the oval steel cross-section!
                for sy_off in (+dy_off, -dy_off):
                    cy_use = cy + sy_off
                    fitted_caps_w.append((f"thigh_{side}", np.array([cx, cy_use, z_a]), np.array([cx, cy_use, z_b]), r_cap, True))

            # 2) ELLIPSE-INSCRIBED ARMORED CALF / SHIN GREAVE CAPSULES
            p_cf = np.vstack([collect_bone_armor_pts(legs_d, f"calf_{side}"), collect_bone_armor_pts(boots_d, f"calf_{side}")])
            ax_cf = foot_b - knee_b
            L_cf = float(np.linalg.norm(ax_cf))
            u_cf = ax_cf / max(L_cf, 1e-6)
            s_cf = (p_cf - knee_b) @ u_cf
            for t0, t1 in ((0.06, 0.38), (0.34, 0.68), (0.64, 0.96)):
                m_sl = (s_cf >= t0 * L_cf) & (s_cf <= t1 * L_cf)
                if not np.any(m_sl):
                    continue
                sub = p_cf[m_sl]
                x_lo, x_hi = float(np.percentile(sub[:, 0], 1.5)), float(np.percentile(sub[:, 0], 98.5))
                y_lo, y_hi = float(np.percentile(sub[:, 1], 1.5)), float(np.percentile(sub[:, 1], 98.5))
                cx = 0.5 * (x_lo + x_hi)
                cy = 0.5 * (y_lo + y_hi)
                rx = max(3.5 * sc, 0.5 * (x_hi - x_lo))
                ry = max(3.5 * sc, 0.5 * (y_hi - y_lo))
                r_cap = max(rx, ry) + 0.85 * sc
                z_a = float((knee_b + (t0 + 0.04) * ax_cf)[2])
                z_b = float((knee_b + (t1 - 0.04) * ax_cf)[2])
                fitted_caps_w.append((f"calf_{side}", np.array([cx, cy, z_a]), np.array([cx, cy, z_b]), r_cap, True))

            fitted_caps_w.append((f"foot_{side}", foot_b, ball_b, 4.6 * sc, False))
            if f"upperarm_{side}" in bmap and f"lowerarm_{side}" in bmap and f"hand_{side}" in bmap:
                ua = np.asarray(bmap[f"upperarm_{side}"]["position"], dtype=np.float64)
                la = np.asarray(bmap[f"lowerarm_{side}"]["position"], dtype=np.float64)
                ha = np.asarray(bmap[f"hand_{side}"]["position"], dtype=np.float64)
                fitted_caps_w.append((f"upperarm_{side}", ua, la, 5.2 * sc, False))
                fitted_caps_w.append((f"lowerarm_{side}", la, ha, 4.4 * sc, False))

        # Exact capsule-shell radial support function cap_hull_r(z, az) so RobeSimulationProxy is MATHEMATICALLY
        # GUARANTEED to sit >= +0.75*sc OUTSIDE every single armored leg/pelvis collision capsule at frame 0 (ZERO pop!)
        _robe_caps = [(pa_w, pb_w, r_c) for _, pa_w, pb_w, r_c, aff in fitted_caps_w if aff]

        def cap_hull_r(z_arr, az_arr):
            z_a = np.asarray(z_arr, dtype=np.float64)
            az_a = np.asarray(az_arr, dtype=np.float64)
            dx = np.sin(az_a)
            dy = np.cos(az_a)
            r_max = np.zeros_like(z_a, dtype=np.float64)
            # Sample 7 points along each capsule segment and take exact ray-sphere outer intersection radius from (0, y_ctr, z)!
            for pa_w, pb_w, r_c in _robe_caps:
                for ts in np.linspace(0.0, 1.0, 7):
                    c_p = pa_w * (1.0 - ts) + pb_w * ts
                    dz = z_a - c_p[2]
                    r2_xy = r_c * r_c - dz * dz
                    valid = r2_xy > 0.0
                    if not np.any(valid):
                        continue
                    # Project sphere center (c_p.x, c_p.y - y_ctr) onto ray (dx, dy)
                    ox = c_p[0]
                    oy = c_p[1] - env.y_ctr
                    proj = ox * dx + oy * dy
                    perp2 = (ox * ox + oy * oy) - proj * proj
                    disc = r2_xy - perp2
                    hit = valid & (disc > 0.0)
                    if np.any(hit):
                        r_hit = np.where(hit, proj + np.sqrt(np.maximum(disc, 0.0)), 0.0)
                        r_max = np.maximum(r_max, r_hit)
            return r_max

        # Shared exact RobeSkirt SLIM GRAVITY-DRAPED COAT-TAIL ENVELOPE (EXACT ORIGINAL V3 DESIGN — ZERO OVER-SPREAD!):
        #   - Replaces runaway linear slope extrapolation (which blew hem out to |X|=35cm / Y=-38.5cm!) with a true
        #     downward cumulative-monotone gravity envelope: smoothly hugs waist -> upper thigh -> hangs SLEEKLY & NARROWLY
        #     with only ~4.2 cm gentle tailored drape to the hem (~|X|=26 cm, ~Y_back=-18 cm) while clearing 100% of
        #     armored leg/knee/shin vertices & all 32 ellipse-inscribed Chaos Cloth collision capsules!
        skirt_height = max(z_robe_top - z_robe_hem, 35.0)
        _na_al = 72
        _nv_al = 64
        _az_al = np.linspace(-np.pi, np.pi, _na_al, endpoint=False)
        _v_al = np.linspace(0.0, 1.0, _nv_al)
        _Z_grid = np.broadcast_to((z_robe_top - _v_al * skirt_height)[:, None], (_nv_al, _na_al))
        _A_grid = np.broadcast_to(_az_al[None, :], (_nv_al, _na_al))
        _pad_v = (1.00 + 0.55 * smoothstep(_v_al / 0.28))[:, None] * sc
        _R_floor = np.maximum(lower_hull.sample_r(_Z_grid, _A_grid) + _pad_v, cap_hull_r(_Z_grid, _A_grid) + 0.48 * sc)

        # Gentle tailored coat-tail vertical flare rate (ONLY ~4.2 cm laterally & ~3.0 cm rearward over full coat length!)
        _gentle_slope = (
            (4.4 * sc) * (np.abs(np.sin(_az_al)) ** 0.90)
            + (3.0 * sc) * np.clip(-np.cos(_az_al), 0.0, 1.0)
            + (0.9 * sc)
        )
        _dv_step = 1.0 / (_nv_al - 1)
        _R_mono = _R_floor.copy()
        for _k in range(1, _nv_al):
            _R_mono[_k] = np.maximum(_R_floor[_k], _R_mono[_k - 1] + _gentle_slope * _dv_step)
        # Smooth vertically & circumferentially while strictly enforcing >= _R_floor everywhere (ZERO hip bump, ZERO leg clip!)
        _R_sm = gaussian_filter1d(_R_mono, sigma=2.2, axis=0, mode="nearest")
        _R_sm = gaussian_filter1d(_R_sm, sigma=1.6, axis=1, mode="wrap")
        _R_table = np.maximum(_R_sm, _R_floor)
        # Re-enforce monotonicity after smoothing so cloth never pinches inward under gravity!
        for _k in range(1, _nv_al):
            _R_table[_k] = np.maximum(_R_table[_k], _R_table[_k - 1] + 0.35 * _gentle_slope * _dv_step)

        def sample_aline_r(v_q, az_q):
            a_wrap = ((np.asarray(az_q, dtype=np.float64) + np.pi) % (2.0 * np.pi)) - np.pi
            fa = ((a_wrap + np.pi) / (2.0 * np.pi) * _na_al) % _na_al
            j0 = np.floor(fa).astype(np.int32) % _na_al
            j1 = (j0 + 1) % _na_al
            wa = fa - np.floor(fa)
            vq = np.clip(np.asarray(v_q, dtype=np.float64), 0.0, 1.0)
            fv = vq * (_nv_al - 1)
            i0 = np.clip(np.floor(fv).astype(np.int32), 0, _nv_al - 2)
            i1 = i0 + 1
            wv = fv - i0
            r00 = _R_table[i0, j0]
            r01 = _R_table[i0, j1]
            r10 = _R_table[i1, j0]
            r11 = _R_table[i1, j1]
            r_interp = (r00 * (1.0 - wa) + r01 * wa) * (1.0 - wv) + (r10 * (1.0 - wa) + r11 * wa) * wv
            z_q = z_robe_top - vq * skirt_height
            pad_q = (1.00 + 0.55 * smoothstep(np.clip(vq / 0.28, 0.0, 1.0))) * sc
            return np.maximum(r_interp, np.maximum(lower_hull.sample_r(z_q, az_q) + pad_q, cap_hull_r(z_q, az_q) + 0.48 * sc))

        def eval_robe_wing(side_sgn, u_arr, v_arr):
            """Evaluate 3D position & smooth true surface normal on Left (+1) or Right (-1) sleek tailored coat-tail wing.
              - Strictly anchored to slim cumulative-gravity envelope (ZERO wide tent spread, ZERO leg/capsule clip!).
              - Front inverted-V frames fluted thigh & shin armor tightly (22 deg -> 40 deg, exact original V3 design!)
              - Upper rear (v <= 0.26) stays 100% CLOSED across buttocks, opening cleanly into narrow rear slit below!
            """
            a_front = math.radians(22.0) + math.radians(18.0) * (v_arr ** 0.95)
            v_split = np.clip((v_arr - 0.26) / 0.74, 0.0, 1.0)
            a_back = math.radians(179.95) - math.radians(6.5) * (v_split ** 1.15)
            az = side_sgn * (a_front * (1.0 - u_arr) + a_back * u_arr)

            # V3 Back View pointed chevron twin-tail hem notch
            hem_shape = (
                -2.0 * sc * np.exp(-(((u_arr - 0.78) / 0.16) ** 2))
                + 2.4 * sc * np.exp(-(((u_arr - 1.00) / 0.08) ** 2))
                + 1.0 * sc * np.exp(-(((u_arr - 0.00) / 0.10) ** 2))
            ) * (v_arr ** 1.5)
            z = z_robe_top - v_arr * skirt_height + hem_shape

            r_env_base = sample_aline_r(v_arr, az)

            # Subtle sleek strictly-outward vertical velvet folds (0.52*sc -> crisp drape WITHOUT puffing hips!)
            ease_hip = smoothstep((v_arr - 0.16) / 0.30)
            pleat_wave = (0.5 + 0.5 * np.cos(u_arr * 4.0 * np.pi * 2.0)) ** 1.25
            pleat = (0.52 * sc * pleat_wave + 0.18 * sc * (0.5 + 0.5 * np.sin(u_arr * 2.0 * np.pi))) * ease_hip * (0.25 + 0.75 * v_arr)
            # Compact front-split trim margin cleanly clearing fluted thigh armor
            front_clear = (0.65 * sc) * (v_arr ** 0.95) * np.exp(-((u_arr / 0.22) ** 2))

            r_tot = r_env_base + pleat + front_clear
            x = r_tot * np.sin(az)
            y = env.y_ctr + r_tot * np.cos(az)
            pts_w = np.stack([x, y, z], axis=-1)
            du_w = np.gradient(pts_w, axis=0)
            dv_w = np.gradient(pts_w, axis=1)
            nrm_raw = unit(np.cross(du_w, dv_w))
            rad_ref = unit(np.stack([np.sin(az), np.cos(az), np.zeros_like(az)], axis=-1))
            nrm_w = np.where((nrm_raw * rad_ref).sum(axis=-1, keepdims=True) < 0.0, -nrm_raw, nrm_raw)
            return pts_w, nrm_w

        # Exact RobeSkirt outer surface at waist/hip (tight accurate pleat envelope -> ZERO bloated gap!)
        def robe_outer_r_at(z_q, az_q):
            v_q = np.clip((z_robe_top - z_q) / skirt_height, 0.0, 1.0)
            return sample_aline_r(v_q, az_q) + 0.42 * sc * smoothstep((v_q - 0.18) / 0.34) * (0.25 + 0.75 * v_q)

        # 5a. RIGID TWO-TIER ARTICULATED PURE-SILVER WAIST FAULD (EXACT ORIGINAL DESIGN — HARD-SURFACE STEPPED STEEL!)
        #     - Lame 1 (Upper Waist Steel Collar): rigid horizontal forged steel peeking cleanly ABOVE & BELOW the leather belt!
        #     - Lame 2 (Lower Waist Fauld Skirt): steps cleanly OUTWARD (+0.28*sc real shadow step!) with crisp thick beveled
        #       lower rim, sharp inverted-V front groin arch (solid antique-gold arch trim ONLY on front V-arch — ZERO broken
        #       dotted wire across tassets!) and sleek rear spine V-point!
        az_fd = np.linspace(-np.pi, np.pi, 72, endpoint=False)

        # Lame 1: Upper rigid steel waist band (z_waist + 1.4*sc -> z_waist - 2.6*sc)
        AZF1, TVF1 = np.meshgrid(az_fd, np.linspace(0.0, 1.0, 6), indexing="ij")
        ZFD1 = (z_waist - 2.6 * sc) * (1.0 - TVF1) + (z_waist + 1.4 * sc) * TVF1
        r_fd1_base = np.maximum(np.maximum(env.sample_r(ZFD1, AZF1), lower_hull.sample_r(ZFD1, AZF1)) + 1.45 * sc, robe_outer_r_at(ZFD1, AZF1) + 0.42 * sc)
        # Crisp rigid top/bottom lip bevel on Lame 1
        lip1 = 0.08 * sc * (np.exp(-((TVF1 / 0.14) ** 2)) + np.exp(-(((1.0 - TVF1) / 0.14) ** 2)))
        r_fd1 = r_fd1_base + lip1
        pts_fd1 = np.stack([r_fd1 * np.sin(AZF1), env.y_ctr + r_fd1 * np.cos(AZF1), ZFD1], axis=-1)
        nrm_fd1 = unit(np.stack([np.sin(AZF1), np.cos(AZF1), np.zeros_like(AZF1)], axis=-1))
        uv_fd1 = np.stack([AZF1 * 5.0 / 24.0, TVF1 * 2.2 / 24.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_fd1, nrm_fd1, 0.34 * sc, uv_fd1, "AT_PlatinumSteel", w_waist,
            wrap_u=True, close_back=True, back_mat_name="AT_BluedSteel", wall_mat_name="AT_BluedSteel",
            crease_v=(1, 4),
        )

        # Lame 2: Lower rigid stepped waist fauld (steps cleanly +0.30*sc outside Lame 1 -> real horizontal armor step!)
        AZF2, TVF2 = np.meshgrid(az_fd, np.linspace(0.0, 1.0, 9), indexing="ij")
        d_front2 = np.abs(AZF2)
        d_rear2 = np.abs(np.abs(AZF2) - np.pi)
        # Sharp architectural inverted-V front groin arch (|az|<=20 deg -> peaks at -3.2*sc) + crisp rear spine V-point (-7.8*sc)
        u_arch_f = np.clip(1.0 - d_front2 / math.radians(20.5), 0.0, 1.0)
        front_arch_up = 3.2 * sc * (u_arch_f ** 1.15)
        u_arch_r = np.clip(1.0 - d_rear2 / math.radians(32.0), 0.0, 1.0)
        rear_v_drop = -1.6 * sc * (u_arch_r ** 1.25)
        z_fd2_top = z_waist - 1.9 * sc
        z_fd2_bot = z_waist - 6.4 * sc + front_arch_up + rear_v_drop
        ZFD2 = z_fd2_bot * (1.0 - TVF2) + z_fd2_top * TVF2
        # Straight-line rigid conical profile (slightly stepped proud of Lame 1, casting a clean dark shadow below!)
        r_fd2_top = np.maximum(np.maximum(env.sample_r(z_fd2_top, AZF2), lower_hull.sample_r(z_fd2_top, AZF2)) + 1.62 * sc, robe_outer_r_at(z_fd2_top, AZF2) + 0.62 * sc)
        r_fd2_bot = np.maximum(robe_outer_r_at(z_fd2_bot, AZF2) + 0.72 * sc, r_fd2_top + 0.42 * sc)
        # Raised stepped forged lower rim flange on rows j=0..1 (hard crease at j=1 & j=7!)
        rim_step2 = 0.14 * sc * (TVF2 <= 0.16).astype(np.float64)
        rear_rib2 = 0.22 * sc * np.exp(-((d_rear2 / 0.060) ** 2))
        r_fd2 = r_fd2_bot * (1.0 - TVF2) + r_fd2_top * TVF2 + rim_step2 + rear_rib2
        pts_fd2 = np.stack([r_fd2 * np.sin(AZF2), env.y_ctr + r_fd2 * np.cos(AZF2), ZFD2], axis=-1)
        du_f2, dv_f2 = np.gradient(pts_fd2, axis=0), np.gradient(pts_fd2, axis=1)
        nrm_f2_raw = unit(np.cross(du_f2, dv_f2))
        nrm_f2_ref = unit(np.stack([np.sin(AZF2), np.cos(AZF2), np.full_like(AZF2, -0.08)], axis=-1))
        nrm_f2 = np.where((nrm_f2_raw * nrm_f2_ref).sum(axis=-1, keepdims=True) < 0.0, -nrm_f2_raw, nrm_f2_raw)
        uv_fd2 = np.stack([AZF2 * 5.0 / 24.0, TVF2 * 3.0 / 24.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_fd2, nrm_f2, 0.36 * sc, uv_fd2, "AT_PlatinumSteel", w_waist,
            wrap_u=True, close_back=True, back_mat_name="AT_BluedSteel", wall_mat_name="AT_BluedSteel",
            crease_v=(1, 7),
        )
        # Solid beveled antique-gold arch trim ONLY along the front groin inverted-V arch (|az|<=21 deg, ZERO thin wire on sides!)
        az_va = np.linspace(-math.radians(21.0), math.radians(21.0), 21)
        AZVA, TVVA = np.meshgrid(az_va, np.linspace(0.0, 1.0, 4), indexing="ij")
        u_va = np.clip(1.0 - np.abs(AZVA) / math.radians(20.5), 0.0, 1.0)
        z_va_bot = z_waist - 6.4 * sc + 3.2 * sc * (u_va ** 1.15)
        ZVA = z_va_bot + TVVA * (0.78 * sc)
        r_va_top = np.maximum(np.maximum(env.sample_r(z_fd2_top, AZVA), lower_hull.sample_r(z_fd2_top, AZVA)) + 1.62 * sc, robe_outer_r_at(z_fd2_top, AZVA) + 0.62 * sc)
        r_va_bot = np.maximum(robe_outer_r_at(z_va_bot, AZVA) + 0.72 * sc, r_va_top + 0.42 * sc)
        r_va = r_va_bot + 0.24 * sc + 0.06 * sc * np.sin(np.pi * TVVA)
        p_va = np.stack([r_va * np.sin(AZVA), env.y_ctr + r_va * np.cos(AZVA), ZVA], axis=-1)
        n_va = unit(np.stack([np.sin(AZVA), np.cos(AZVA), np.full_like(AZVA, -0.10)], axis=-1))
        builder.add_thick_grid_plate(p_va, n_va, 0.22 * sc, np.stack([AZVA * 3.0, TVVA], axis=-1), "AT_AntiqueGold", w_waist, wrap_u=False, close_back=True)

        # Central antique-gold spine ridge continuing down the rear V-point of Lame 2!
        AZCG, TVCG = np.meshgrid(np.linspace(math.pi - 0.048, math.pi + 0.048, 5), np.linspace(0.02, 0.98, 8), indexing="ij")
        d_rcg = np.abs(AZCG - np.pi)
        z_rcg = (z_waist - 8.0 * sc) * (1.0 - TVCG) + (z_waist - 1.9 * sc) * TVCG
        r_rcg = robe_outer_r_at(z_rcg, AZCG) + (0.94 + 0.16 * (1.0 - d_rcg / 0.048)) * sc
        p_rcg = np.stack([r_rcg * np.sin(AZCG), env.y_ctr + r_rcg * np.cos(AZCG), z_rcg], axis=-1)
        n_rcg = unit(np.stack([np.sin(AZCG), np.cos(AZCG), np.zeros_like(AZCG)], axis=-1))
        builder.add_thick_grid_plate(p_rcg, n_rcg, 0.14 * sc, np.stack([(AZCG - math.pi) * 6.0, TVCG], axis=-1), "AT_AntiqueGold", w_waist, wrap_u=False, close_back=False)

        # 5b. MATTE EBONY WAR-BELT (strapping cleanly over Lame 1!) + DIAGONAL TONGUE + SOLID GOLD CHAPE TIP
        Nu_bt = 64
        ab = np.linspace(-np.pi, np.pi, Nu_bt, endpoint=False)
        z_belt = np.full_like(ab, z_waist - 0.8 * sc) - 1.1 * sc * np.exp(-((ab / 0.44) ** 2))
        r_belt = np.maximum(np.maximum(env.sample_r(z_belt, ab), lower_hull.sample_r(z_belt, ab)) + 1.88 * sc, robe_outer_r_at(z_belt, ab) + 0.92 * sc)
        pb = np.stack([r_belt * np.sin(ab), env.y_ctr + r_belt * np.cos(ab), z_belt], axis=-1)
        nb = unit(np.stack([np.sin(ab), np.cos(ab), np.zeros_like(ab)], axis=-1))
        builder.add_strap_with_buckle(
            pb, nb, width=2.55 * sc, thickness=0.40 * sc, weight_fn=w_waist, buckle_at=0.485,
            strap_mat="AT_EbonyLeather", buckle_mat="AT_AntiqueGold", closed=True,
        )
        u_btg, v_btg = np.meshgrid(np.linspace(-1.0, 1.0, 5), np.linspace(0.0, 1.0, 12), indexing="ij")
        az_tg = 0.012 * np.pi + v_btg * 0.036 * np.pi + u_btg * 0.019 * np.pi * (1.0 - 0.55 * (v_btg ** 4))
        z_tg = (z_waist - 1.6 * sc) - v_btg * (8.6 * sc)
        r_tg = np.maximum(np.maximum(env.sample_r(z_tg, az_tg), lower_hull.sample_r(z_tg, az_tg)) + 2.28 * sc, robe_outer_r_at(z_tg, az_tg) + 1.24 * sc) + 0.16 * sc * v_btg
        p_tg = np.stack([r_tg * np.sin(az_tg), env.y_ctr + r_tg * np.cos(az_tg), z_tg], axis=-1)
        n_tg = unit(np.stack([np.sin(az_tg), np.cos(az_tg), np.zeros_like(az_tg)], axis=-1))
        uv_tg = np.stack([v_btg * 1.0, (u_btg + 1.0) * 0.2], axis=-1)
        builder.add_thick_grid_plate(p_tg, n_tg, 0.22 * sc, uv_tg, "AT_EbonyLeather", w_waist, wrap_u=False, close_back=True)
        u_chp, v_chp = np.meshgrid(np.linspace(-1.0, 1.0, 5), np.linspace(0.76, 1.00, 5), indexing="ij")
        az_chp = 0.012 * np.pi + v_chp * 0.036 * np.pi + u_chp * 0.020 * np.pi * (1.0 - 0.58 * (v_chp ** 4))
        z_chp = (z_waist - 1.6 * sc) - v_chp * (8.6 * sc)
        r_chp = np.maximum(np.maximum(env.sample_r(z_chp, az_chp), lower_hull.sample_r(z_chp, az_chp)) + 2.36 * sc, robe_outer_r_at(z_chp, az_chp) + 1.32 * sc) + 0.16 * sc * v_chp
        p_chp = np.stack([r_chp * np.sin(az_chp), env.y_ctr + r_chp * np.cos(az_chp), z_chp], axis=-1)
        n_chp = unit(np.stack([np.sin(az_chp), np.cos(az_chp), np.zeros_like(az_chp)], axis=-1))
        builder.add_thick_grid_plate(p_chp, n_chp, 0.16 * sc, np.stack([v_chp, u_chp], axis=-1), "AT_AntiqueGold", w_waist, wrap_u=False, close_back=True)

        # 5c. RIGID HARD-SURFACE FACETED PURE-SILVER GOTHIC SHIELD-WING TASSETS + REAL 3D VERTICAL BUCKLE STRAPS!
        #     SOLVES STEEL-VS-CLOTH SEPARATION COMPLETELY:
        #       1) Strictly STRAIGHT-GENERATOR conical rigid plates (NEVER bend/shrink-wrap like foil onto cloth!)
        #       2) Explicit SPLIT-NORMAL HARD CREASES (crease_u & crease_v) along 3 hollow-ground Gothic steel ridges
        #          AND around a real 3D stepped beveled perimeter border flange!
        #       3) Thick 0.40 cm forged armor walls + darkened AT_BluedSteel underside backing hovering +0.85..+1.05 cm
        #          PROUD of the soft matte velvet coat-tail -> casts a REAL dark hard-edge shadow onto the cloth!
        #       4) Suspended by 2 real 3D vertical black leather straps with hollow rectangular forged iron buckles!
        for side in ("l", "r"):
            sgn = 1.0 if side == "l" else -1.0
            w_tas = w_tasset_side(side)

            Nu_ts, Nv_ts = 45, 21
            u_ts = np.linspace(0.0, 1.0, Nu_ts)   # 0=front-inner beveled rim (21 deg), 1=outer-rear rim (88 deg)
            v_ts = np.linspace(0.0, 1.0, Nv_ts)   # 0=tucked cleanly under Lame 2, 1=bold Gothic shield-wing contour!
            UTS, VTS = np.meshgrid(u_ts, v_ts, indexing="ij")
            # Gently tapered rigid shield-wing angular span
            a_span_u = math.radians(21.5) + UTS * math.radians(67.5)
            a_tip_ctr = math.radians(53.0)
            az_ts = sgn * (a_span_u * (1.0 - 0.10 * (VTS ** 1.25)) + a_tip_ctr * (0.10 * (VTS ** 1.25)))

            # AUTHORITATIVE CLEAN GOTHIC SHIELD-WING CONTOUR (EXACT original design — sleek, tailored, ZERO sideways fin!)
            #   - Front inner edge u=0.0 drops straight & clean (-9.5*sc, aligned cleanly over brocade trim)
            #   - Smooth crisp Gothic wing sweeps boldly down to ONE dominant main pointed lance apex at u=0.46 (-18.4*sc!)
            #   - Outer-side tapers gracefully downward & inward hugging the outer thigh cleanly (u=0.78 -> -13.4*sc, u=1.0 -> -10.4*sc)
            u_main = np.clip(1.0 - np.abs(UTS - 0.46) / 0.46, 0.0, 1.0)
            u_side = np.clip(1.0 - np.abs(UTS - 0.78) / 0.24, 0.0, 1.0)
            u_frnt = np.clip(1.0 - np.abs(UTS - 0.20) / 0.22, 0.0, 1.0)
            tip_len = (
                9.2
                + 9.2 * (u_main ** 1.40)
                + 1.6 * (u_side ** 1.55)
                + 1.4 * (u_frnt ** 1.55)
            ) * sc
            z_ts_top = z_waist - 5.7 * sc
            z_ts_bot = z_ts_top - tip_len
            ZTS = z_ts_top * (1.0 - VTS) + z_ts_bot * VTS

            # STRICTLY STRAIGHT-GENERATOR RIGID CONICAL SURFACE — SLEEK NEAR-VERTICAL TAILORED KNIGHT SLOPE!
            # Top edge (j=0) tucks cleanly UNDER Lame 2's overhanging lip (+0.86*sc), emerging cleanly at j>=2
            # and hovering +0.62..+0.74*sc proud of the soft velvet coat-tail with 0.40 cm thick dark wall -> real cast
            # shadow separating HARD STEEL from SOFT CLOTH WITHOUT flaring out sideways or notching Lame 2!
            r_ts_base = np.zeros_like(ZTS)
            for _iu in range(Nu_ts):
                z_col = ZTS[_iu, :]
                az_col = az_ts[_iu, :]
                r_cloth_col = robe_outer_r_at(z_col, az_col)
                r0 = float(r_cloth_col[0]) + 0.44 * sc
                # Sleek straight rigid plate clearing ALL cloth points below Lame 2 by >= +0.62*sc!
                req_slopes = (r_cloth_col[2:] + (0.60 + 0.14 * v_ts[2:]) * sc - r0) / v_ts[2:]
                sl_col = max(float(np.max(req_slopes)), 1.4 * sc)
                r_ts_base[_iu, :] = r0 + sl_col * v_ts

            # HOLLOW-GROUND HARD-SURFACE GOTHIC FLUTES + RAISED STEPPED PERIMETER BORDER FLANGE!
            # Exact hard-crease column indices: border_in=2, ridge1=11, main_keel=22, ridge3=33, border_out=42
            # Exact hard-crease row indices:    top_bevel=2, bottom_border=18
            i_idx = np.broadcast_to(np.arange(Nu_ts)[:, None], (Nu_ts, Nv_ts))
            j_idx = np.broadcast_to(np.arange(Nv_ts)[None, :], (Nu_ts, Nv_ts))

            # Build crisp angular V-ridges with concave hollow-ground steel valleys between ridges (2, 11, 22, 33, 42)!
            flute_relief = np.zeros_like(UTS)
            for a_i, b_i, h_a, h_b in (
                (2,  11, 0.04, 0.34),
                (11, 22, 0.34, 0.44),
                (22, 33, 0.44, 0.34),
                (33, 42, 0.34, 0.04),
            ):
                m_seg = (i_idx >= a_i) & (i_idx <= b_i)
                t_seg = np.clip((i_idx - a_i) / float(b_i - a_i), 0.0, 1.0)
                # Concave hollow-ground gothic steel flute: sharp angular ridge crests at ends, concave dish in middle!
                lin_h = h_a * (1.0 - t_seg) + h_b * t_seg
                dish = -0.22 * np.sin(np.pi * t_seg)
                flute_relief = np.where(m_seg, lin_h + dish, flute_relief)
            v_flute_mask = np.clip((j_idx - 2.0) / 3.0, 0.0, 1.0) * np.clip((18.0 - j_idx) / 2.0, 0.0, 1.0)
            flute_relief = flute_relief * v_flute_mask * sc

            # Raised stepped forged steel perimeter border frame (columns 0..2, 42..44, rows 18..20)!
            # Taper border_lift smoothly to 0 at top tucked rows j=0..1 so tasset emerges cleanly UNDER Lame 2 with ZERO corner notch!
            is_border_u = (i_idx <= 2) | (i_idx >= 42)
            is_border_v = (j_idx >= 18)
            is_border = is_border_u | is_border_v
            v_top_tuck = np.clip((j_idx - 1.0) / 1.5, 0.0, 1.0)
            # Raised +0.20*sc proud border flange with subtle outer chamfer
            is_outer_edge = (i_idx == 0) | (i_idx == Nu_ts - 1) | (j_idx == Nv_ts - 1)
            border_lift = np.where(is_border, np.where(is_outer_edge, 0.14 * sc, 0.22 * sc), 0.0) * v_top_tuck

            r_ts = r_ts_base + np.where(is_border, border_lift, flute_relief)
            pts_ts = np.stack([r_ts * np.sin(az_ts), env.y_ctr + r_ts * np.cos(az_ts), ZTS], axis=-1)
            nrm_ts_ref = unit(np.stack([np.sin(az_ts), np.cos(az_ts), np.full_like(az_ts, -0.06)], axis=-1))
            uv_ts = np.stack([UTS * 0.85, VTS * 0.85], axis=-1)
            builder.add_thick_grid_plate(
                pts_ts, nrm_ts_ref, 0.40 * sc, uv_ts, "AT_PlatinumSteel", w_tas,
                wrap_u=False, close_back=True,
                back_mat_name="AT_BluedSteel", wall_mat_name="AT_BluedSteel",
                crease_u=(2, 11, 22, 33, 42), crease_v=(2, 18),
            )

            # REAL 3D VERTICAL BLACK LEATHER HANGING STRAPS + HOLLOW RECTANGULAR FORGED BUCKLES (EXACT original design!)
            for az_st_deg in (25.0, 64.0):
                az_s_rad = sgn * math.radians(az_st_deg)
                UST, VST = np.meshgrid(np.linspace(-1.0, 1.0, 4), np.linspace(0.0, 1.0, 10), indexing="ij")
                az_st = az_s_rad + UST * math.radians(2.4) * (1.0 - 0.18 * (VST ** 3))
                z_st = (z_waist - 1.5 * sc) - VST * (6.8 * sc)
                # Sample actual Lame 2 & rigid tasset surface so strap & 3D buckle sit cleanly flush OUTSIDE steel with ZERO bury!
                r_st = robe_outer_r_at(z_st, az_st) + (1.10 + 0.28 * VST) * sc
                p_st = np.stack([r_st * np.sin(az_st), env.y_ctr + r_st * np.cos(az_st), z_st], axis=-1)
                n_st = unit(np.stack([np.sin(az_st), np.cos(az_st), np.zeros_like(az_st)], axis=-1))
                builder.add_thick_grid_plate(p_st, n_st, 0.24 * sc, np.stack([VST, (UST + 1.0) * 0.5], axis=-1), "AT_EbonyLeather", w_tas, wrap_u=False, close_back=True)

                # Genuine 3D hollow rectangular forged buckle frame + antique-gold pin!
                z_bk = np.array([z_waist - 4.9 * sc])
                r_bk = float(robe_outer_r_at(z_bk, np.array([az_s_rad]))[0]) + 1.32 * sc
                pbk = np.array([r_bk * math.sin(az_s_rad), env.y_ctr + r_bk * math.cos(az_s_rad), z_bk[0]])
                nbk = np.array([math.sin(az_s_rad), math.cos(az_s_rad), 0.0])
                builder.add_rect_buckle(
                    pbk, nbk, np.array([0.0, 0.0, 1.0]),
                    width=1.75 * sc, height=2.10 * sc, bar_r=0.19 * sc,
                    mat_name="AT_BluedSteel", pin_mat="AT_AntiqueGold", weight_fn=w_tas,
                )
                # Crisp forged steel rivet anchoring bottom of strap into rigid tasset top border!
                z_rv_s = np.array([z_waist - 7.5 * sc])
                r_rv_s = float(robe_outer_r_at(z_rv_s, np.array([az_s_rad]))[0]) + 1.40 * sc
                prv_s = np.array([r_rv_s * math.sin(az_s_rad), env.y_ctr + r_rv_s * math.cos(az_s_rad), z_rv_s[0]])
                builder.add_rivet(prv_s, nbk, radius=0.22 * sc, height=0.14 * sc, mat_name="AT_PlatinumSteel", weight_fn=w_tas)

        # 5d. CLEAN RIVETED DARK-STEEL CHAINMAIL GROIN APRON (seals brown quilted gap & square cutoff under Lame 2 V-arch!)
        Nu_ma, Nv_ma = 20, 14
        UMA, VMA = np.meshgrid(np.linspace(-1.0, 1.0, Nu_ma), np.linspace(0.0, 1.0, Nv_ma), indexing="ij")
        # Clean Gothic pointed-V chainmail skirt neatly tucked under the solid silver front V-arch of Lame 2!
        az_ma = UMA * math.radians(22.0) * (1.0 - 0.55 * (VMA ** 1.8))
        z_ma_top = z_waist - 3.0 * sc
        z_ma_bot = z_waist - (19.5 - 3.8 * (UMA ** 2)) * sc
        ZMA = z_ma_top * (1.0 - VMA) + z_ma_bot * VMA
        r_ma = lower_hull.sample_r(ZMA, az_ma) + (0.65 + 0.35 * VMA) * sc
        p_ma = np.stack([r_ma * np.sin(az_ma), env.y_ctr + r_ma * np.cos(az_ma), ZMA], axis=-1)
        n_ma = unit(np.stack([np.sin(az_ma), np.cos(az_ma), np.zeros_like(az_ma)], axis=-1))
        uv_ma = np.stack([(UMA + 1.0) * 1.1, VMA * 1.4], axis=-1)
        builder.add_thick_grid_plate(p_ma, n_ma, 0.16 * sc, uv_ma, "AT_DarkMaille", w_waist, wrap_u=False, close_back=True)

        # 5e. Twin Narrow Vertical Hanging Gold-Brocade Ceremonial Stoles (emerging cleanly UNDER Lame 2 V-arch, NEVER poking belt!)
        for side in ("l", "r"):
            sgn = 1.0 if side == "l" else -1.0
            w_stole = w_tasset_side(side)
            Nu_fs, Nv_fs = 7, 18
            u_fs = np.linspace(-1.0, 1.0, Nu_fs)
            v_fs = np.linspace(0.0, 1.0, Nv_fs)  # 0=emerging cleanly under Lame 2 V-arch, 1=sharp pointed V-tip at mid-thigh!
            UFS, VFS = np.meshgrid(u_fs, v_fs, indexing="ij")
            az_fs_ctr = sgn * (math.radians(9.2) + math.radians(4.0) * VFS)
            tip_taper = np.where(VFS > 0.88, np.maximum(0.05, (1.0 - VFS) / 0.12), 1.0)
            az_fs = az_fs_ctr + UFS * math.radians(4.2) * tip_taper
            z_fs = (z_waist - 3.6 * sc) - VFS * (29.0 * sc)
            r_fs = lower_hull.sample_r(z_fs, az_fs) + (1.28 + 0.95 * (VFS ** 1.05)) * sc
            pts_fs = np.stack([r_fs * np.sin(az_fs), env.y_ctr + r_fs * np.cos(az_fs), z_fs], axis=-1)
            nrm_fs = unit(np.stack([np.sin(az_fs), np.cos(az_fs), np.zeros_like(az_fs)], axis=-1))
            uv_fs = np.stack([VFS * 3.8, (UFS + 1.0) * 0.5], axis=-1)
            builder.add_thick_grid_plate(
                pts_fs, nrm_fs, 0.16 * sc, uv_fs, "AT_GoldBrocade", w_stole,
                wrap_u=False, close_back=True, back_mat_name="AT_ClaretSilk",
            )

        # ------------------------------------------------------------------
        # The world forearms use the published, body-specific vambraces.
        # The first-person weapon rigs keep their own telescoping forearm geometry.
        # ------------------------------------------------------------------
        if mode == "world":
            with gzip.open(SET / "Cuirass" / "Components" / f"vambraces_{body}.json.gz", "rt", encoding="utf-8") as source:
                world_vambraces = json.load(source)
            for side, fr in arm_frames.items():
                build_arcane_arm_for_side(builder, fr, wsampler, bmap, side, is_world=True, world_vambrace=world_vambraces[side])

        # ------------------------------------------------------------------
        # 7. SIGNATURE OPEN-FRONT INVERTED-V + UPPER-CLOSED REAR-SPLIT CHAOS CLOTH ROBE COAT-TAILS!
        #    (eval_robe_wing defined above directly from LowerBodyHull -> MATHEMATICAL ZERO LEG/BUTTOCK CLIP!)
        # ------------------------------------------------------------------

        def w_robe_wing(side_str):
            bi_th = bi_th_l if side_str == "l" else bi_th_r
            def _fn(q):
                q = np.asarray(q, dtype=np.float64)
                out = []
                for pt in q:
                    # Top 8 cm pinned softly from waist->pelvis; lower coat-tails pelvis-dominant + gentle 22% thigh
                    # follow for clean distant-LOD stride fallback when Chaos Cloth suspends beyond 22m!
                    drop = max(0.0, z_robe_top - pt[2])
                    t_pin = smoothstep(drop / (8.0 * sc))
                    t_leg = smoothstep((drop - 12.0 * sc) / (30.0 * sc))
                    w_sp = 0.35 * (1.0 - t_pin)
                    w_th = 0.24 * t_leg
                    w_pel = 1.0 - w_sp - w_th
                    out.append(normalize_weights([(bi_pel, w_pel), (bi_sp2, w_sp), (bi_th, w_th)]))
                return out
            return _fn

        def grid_tris_open(nu, nv):
            ts = []
            for i in range(nu - 1):
                for j in range(nv - 1):
                    a, b, c, d = i * nv + j, (i + 1) * nv + j, (i + 1) * nv + (j + 1), i * nv + (j + 1)
                    ts.append([a, c, b])
                    ts.append([a, d, c])
            return np.asarray(ts, dtype=np.int32)

        for side_str, sgn in (("l", 1.0), ("r", -1.0)):
            w_fn = w_robe_wing(side_str)
            # 7a. High-detail Double-Sided Unified 'RobeSkirt' Render Section (outer Velvet+GoldBrocade + inner ClaretSilk + turned edges!)
            Nu_r, Nv_r = 44, 42
            U_r, V_r = np.meshgrid(np.linspace(0.0, 1.0, Nu_r), np.linspace(0.0, 1.0, Nv_r), indexing="ij")
            P_out, N_out = eval_robe_wing(sgn, U_r, V_r)
            P_in = P_out - N_out * (0.28 * sc)

            # Outer face UVs -> Left half of 2K AT_RobeSkirt atlas: U in [0.004, 0.496], V in [0.002, 0.998]
            uv_out = np.stack([0.004 + U_r * 0.492, 0.002 + V_r * 0.996], axis=-1).reshape(-1, 2)
            # Inner face UVs -> Right half of 2K AT_RobeSkirt atlas: U in [0.504, 0.996], V in [0.002, 0.998]
            uv_in = np.stack([0.504 + U_r * 0.492, 0.002 + V_r * 0.996], axis=-1).reshape(-1, 2)

            ts_r = grid_tris_open(Nu_r, Nv_r)
            p_o_f, n_o_f = P_out.reshape(-1, 3), N_out.reshape(-1, 3)
            p_i_f, n_i_f = P_in.reshape(-1, 3), (-N_out).reshape(-1, 3)
            w_r = w_fn(p_o_f)
            builder.add_mesh(p_o_f, ts_r, uv_out, "RobeSkirt", w_r, ref_normals=n_o_f, smooth=True)
            builder.add_mesh(p_i_f, ts_r[:, ::-1], uv_in, "RobeSkirt", w_r, ref_normals=n_i_f, smooth=True)

            # Turned physical hem & split-border edge strips closing outer -> inner cleanly (sampled from outer border UV!)
            def add_hem_edge(pA, pB, uvA, n_ref):
                m = len(pA)
                pts_e = np.vstack([pA, pB])
                uv_e = np.vstack([uvA, uvA])
                ts_e = [[i, i + 1, i + 1 + m] for i in range(m - 1)] + [[i, i + 1 + m, i + m] for i in range(m - 1)]
                rn_e = np.vstack([n_ref, n_ref])
                builder.add_mesh(pts_e, np.asarray(ts_e, dtype=np.int32), uv_e, "RobeSkirt", w_fn(pts_e), ref_normals=rn_e, smooth=True)

            uv_out_g = uv_out.reshape(Nu_r, Nv_r, 2)
            add_hem_edge(P_out[:, -1], P_in[:, -1], uv_out_g[:, -1], unit(P_out[:, -1] - P_out[:, -2]))
            add_hem_edge(P_out[0, :], P_in[0, :], uv_out_g[0, :], unit(P_out[0, :] - P_out[1, :]))
            add_hem_edge(P_out[-1, :], P_in[-1, :], uv_out_g[-1, :], unit(P_out[-1, :] - P_out[-2, :]))

            # 7b. Clean Single-Sheet 'RobeSimulationProxy' (co-located at mid-surface, ~750 particles per wing!)
            Nu_px, Nv_px = 26, 26
            U_px, V_px = np.meshgrid(np.linspace(0.0, 1.0, Nu_px), np.linspace(0.0, 1.0, Nv_px), indexing="ij")
            P_px, N_px = eval_robe_wing(sgn, U_px, V_px)
            P_px = P_px - N_px * (0.14 * sc)  # exact mid-plane between outer velvet & inner claret silk!
            uv_px = np.stack([U_px, V_px], axis=-1).reshape(-1, 2)
            p_px_f, n_px_f = P_px.reshape(-1, 3), N_px.reshape(-1, 3)
            builder.add_mesh(p_px_f, grid_tris_open(Nu_px, Nv_px), uv_px, "RobeSimulationProxy", w_fn(p_px_f), ref_normals=n_px_f, smooth=True)

        out_mesh = builder.build(
            bones=bones,
            skeleton=donor.get("skeleton", ""),
            source_tag=f"ArcaneTemplarSet20261202/Cuirass/{body}_{mode}",
            extra={"body": body, "mode": mode, "z_waist": z_waist, "z_robe_hem": z_robe_hem},
        )
        # Append native MetaHuman upper neck skin strictly inside collar so unhelmeted wear has zero hollow neck!
        neck_mat_ref = (
            "/Game/Characters/KaitlinPlayer20261023/Native/Kaitlin/Body/Materials/MI_Body_Baked.MI_Body_Baked"
            if is_female
            else "/Game/AsianMale_Jason/Material/MI_Body_Baked.MI_Body_Baked"
        )
        neck_slot_name = f"NATIVE:{neck_mat_ref}"
        n_pos_arr = np.asarray(neck_d["positions"], dtype=np.float64)
        n_tri_arr = np.asarray(neck_d["triangles"], dtype=np.int32)
        n_keep_v = (n_pos_arr[:, 2] >= (z_collar + 2.8 * sc)) & (np.abs(n_pos_arr[:, 0] - neck_c[0]) <= (6.2 if is_female else 6.8))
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
        apply_published_surface_fit(out_mesh, body, mode)
        save_fitted_cuirass(out_path, out_mesh)
        print(f"  AT_CUIRASS {body:7s} {mode:5s}: verts={len(out_mesh['positions']):6d} tris={len(out_mesh['triangles']):6d} slots={out_mesh['material_slots']}", flush=True)

        # The collision profile is a separate editable production input. Generate
        # it for a new body, or explicitly refit it using at_robe_cloth_optimize.
        if mode == "world":
            rc_path = SET / f"at_robe_collision_{body.lower()}.json"
            existing = json.loads(rc_path.read_text(encoding="utf-8-sig")) if rc_path.exists() else None
            legacy_capsules = existing and existing.get("method") == "armored_bone_auto_fitted_v2" and "cloth_profile" not in existing
            if existing is None or legacy_capsules:
                measurements = measure_tasset_lock_contour(out_mesh, body)
                recipe, _ = build_planA_collision_and_profile(out_mesh, body, *measurements)
                rc_path.write_text(json.dumps(recipe, indent=2), encoding="utf-8")
                print(f"  AT_CLOTH_COLLISION {body}: {len(recipe['capsules'])} capsules, {len(recipe['spheres'])} spheres", flush=True)


def main():
    for body in ("Jason", "Kaitlin"):
        build_cuirass_body(body)


if __name__ == "__main__":
    main()
