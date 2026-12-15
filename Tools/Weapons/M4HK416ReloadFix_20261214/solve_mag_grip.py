"""Solve anatomically wrapped left-hand magazine grip for M4A1 and HK416 on live V9 skin.

Transfers the user-accepted AKM full-hand wrap (A_AKM_reload @ f60=74) onto M4A1 and HK416
magazine rest spaces, then refines wrist 6-DOF + per-finger flexion/thumb opposition against
the real V9 skinned hand mesh and all magazine shells (Factory, ExtMag, EnergyMag, EnergyExt)
while preserving lower-receiver magwell clearance at seat frames.
"""
import gzip
import json
import math
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot

DIAG = Path(r"F:\FPSGAMEData\ArtProduction\M4HK416ReloadFix_20261214\Diag")
MESH_DIR = DIAG / "Meshes"
TRACK_DIR = DIAG / "Tracks"
OUT_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M4HK416ReloadFix_20261214")
OUT_SRC.mkdir(parents=True, exist_ok=True)
HIER = json.loads((DIAG / "hierarchies.json").read_text(encoding="utf-8"))

DIGITS = ("thumb", "index", "middle", "ring", "pinky")
HAND_BONES = [
    "hand_l",
    "thumb_01_l", "thumb_02_l", "thumb_03_l",
    "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
    "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
    "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
    "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l",
]


def pack10_to_mat(p):
    p = np.asarray(p, float)
    t = p[:3]
    q = p[3:7]
    s = p[7:10]
    q = q / max(1e-12, np.linalg.norm(q))
    M = np.eye(4)
    M[:3, :3] = Rot.from_quat(q).as_matrix() * s[None, :]
    M[:3, 3] = t
    return M


def mat_to_pack10(M):
    t = M[:3, 3]
    s = np.linalg.norm(M[:3, :3], axis=0)
    R = M[:3, :3] / np.maximum(1e-12, s[None, :])
    if np.linalg.det(R) < 0:
        s[0] = -s[0]
        R[:, 0] = -R[:, 0]
    q = Rot.from_matrix(R).as_quat()
    if q[3] < 0:
        q = -q
    return np.concatenate([t, q, s])


class TriSurface:
    """Fast approximate signed distance to a triangle mesh via dense surface samples + face normals."""

    def __init__(self, pts, tris, target_samples=14000):
        pts = np.asarray(pts, float)
        tris = np.asarray(tris, int)
        v0 = pts[tris[:, 0]]
        v1 = pts[tris[:, 1]]
        v2 = pts[tris[:, 2]]
        cross = np.cross(v1 - v0, v2 - v0)
        area = 0.5 * np.linalg.norm(cross, axis=1)
        valid = area > 1e-8
        v0, v1, v2, cross, area = v0[valid], v1[valid], v2[valid], cross[valid], area[valid]
        fnorm = cross / (2.0 * area[:, None])
        cents = (v0 + v1 + v2) / 3.0
        # UE left-handed triangle winding makes cross(v1-v0, v2-v0) point INWARD!
        # Auto-orient outward using signed volume / centroid-to-face dot check.
        center = cents.mean(axis=0)
        if float(np.einsum("ij,ij->i", cents - center, fnorm).mean()) < 0.0:
            fnorm = -fnorm
        # Deterministic stratified sampling
        rng = np.random.default_rng(42)
        probs = area / area.sum()
        n_extra = max(2000, target_samples - len(cents))
        idx = rng.choice(len(v0), size=n_extra, p=probs)
        r1 = np.sqrt(rng.random(n_extra))[:, None]
        r2 = np.random.default_rng(43).random(n_extra)[:, None]
        extra = (1 - r1) * v0[idx] + r1 * (1 - r2) * v1[idx] + r1 * r2 * v2[idx]
        extra_n = fnorm[idx]
        self.samples = np.vstack([cents, extra])
        self.normals = np.vstack([fnorm, extra_n])
        self.tree = cKDTree(self.samples)
        uverts = pts[np.unique(tris)]
        self.bmin = uverts.min(0)
        self.bmax = uverts.max(0)

    def signed_dist(self, query_pts):
        # Average k=5 nearest outward normals to eliminate sharp magazine waffle-rib sign flips
        d, idx = self.tree.query(query_pts, k=5)
        d0 = d[:, 0]
        n_avg = self.normals[idx].mean(axis=1)
        n_norm = np.linalg.norm(n_avg, axis=1, keepdims=True)
        n_unit = np.where(n_norm > 1e-6, n_avg / np.maximum(1e-6, n_norm), self.normals[idx[:, 0]])
        diff = query_pts - self.samples[idx[:, 0]]
        dot = np.einsum("ij,ij->i", diff, n_unit)
        sign = np.where(dot >= 0.0, 1.0, -1.0)
        return d0, sign * d0, n_unit


class HandRig:
    """Fast LBS skinning of the left hand in magazine-rest space."""

    def __init__(self, sk_json_path, hier_key, mag_slot_sub, body_slot_sub):
        sk = json.loads(Path(sk_json_path).read_text(encoding="utf-8"))
        self.bones = sk["bones"]
        self.ni = {b: i for i, b in enumerate(self.bones)}
        self.parents = sk["parents"]
        self.rest_world = np.array([pack10_to_mat(x) for x in sk["rest_world"]], float)
        self.inv_rest = np.array([np.linalg.inv(m) for m in self.rest_world], float)
        self.rest_local = np.array([pack10_to_mat(x) for x in HIER[hier_key]["rest_local"]], float)
        # Match bone indices between sk and HIER (should be identical)
        assert self.bones == HIER[hier_key]["names"]

        self.positions = np.asarray(sk["positions"], float)
        self.triangles = np.asarray(sk["triangles"], int)
        self.tri_mats = np.asarray(sk["tri_mats"], int)
        self.slots = sk["slots"]

        # Extract left-hand vertex groups by dominant bone
        hand_set = {self.ni[b] for b in HAND_BONES if b in self.ni}
        self.vert_ids = []
        self.vert_groups = {b: [] for b in HAND_BONES}
        self.w_bones = []
        self.w_vals = []
        for vi, ws in enumerate(sk["weights"]):
            if not ws:
                continue
            dom_b = max(ws, key=lambda x: x[1])[0]
            if dom_b in hand_set:
                local_idx = len(self.vert_ids)
                self.vert_ids.append(vi)
                self.vert_groups[self.bones[dom_b]].append(local_idx)
                # Keep up to 4 weights
                wb = [0, 0, 0, 0]
                wv = [0.0, 0.0, 0.0, 0.0]
                tot = sum(w[1] for w in ws[:4])
                for j, (bi, w) in enumerate(ws[:4]):
                    wb[j] = bi
                    wv[j] = w / max(1e-8, tot)
                self.w_bones.append(wb)
                self.w_vals.append(wv)
        self.vert_ids = np.asarray(self.vert_ids, int)
        self.base_pts = self.positions[self.vert_ids]  # (V, 3)
        self.w_bones = np.asarray(self.w_bones, int)   # (V, 4)
        self.w_vals = np.asarray(self.w_vals, float)   # (V, 4)
        self.vert_groups = {k: np.asarray(v, int) for k, v in self.vert_groups.items()}

        # Sub-sample palm / finger verts for super-fast optimization, keep full for final audit
        self.opt_groups = {}
        for d in DIGITS:
            # Distal + intermediate pads (02, 03) and proximal (01)
            ids_tip = np.concatenate([self.vert_groups[f"{d}_02_l"], self.vert_groups[f"{d}_03_l"]])
            ids_all = np.concatenate([self.vert_groups[f"{d}_01_l"], ids_tip])
            step_t = max(1, len(ids_tip) // 160)
            step_a = max(1, len(ids_all) // 220)
            self.opt_groups[d + "_tip"] = ids_tip[::step_t]
            self.opt_groups[d + "_all"] = ids_all[::step_a]
        # Palm inner side: hand_l verts (exclude wrist cuff near hand_l origin)
        hl_ids = self.vert_groups["hand_l"]
        step_p = max(1, len(hl_ids) // 250)
        self.opt_groups["palm"] = hl_ids[::step_p]
        self.opt_all = np.unique(np.concatenate([self.opt_groups[k] for k in self.opt_groups]))

        # Build factory mag & receiver surfaces in rest world space
        mag_sids = [i for i, s in enumerate(self.slots) if mag_slot_sub.lower() in s.lower()]
        mag_tris = self.triangles[np.isin(self.tri_mats, mag_sids)]
        self.mag_surf = TriSurface(self.positions, mag_tris, target_samples=16000)

        body_sids = [i for i, s in enumerate(self.slots) if body_slot_sub.lower() in s.lower()]
        body_tris = self.triangles[np.isin(self.tri_mats, body_sids)]
        # Filter body tris near the magwell (within 10 cm of mag bbox) for fast accurate query
        tri_c = self.positions[body_tris].mean(axis=1)
        near = (
            (tri_c[:, 0] >= self.mag_surf.bmin[0] - 8.0) & (tri_c[:, 0] <= self.mag_surf.bmax[0] + 8.0) &
            (tri_c[:, 1] >= self.mag_surf.bmin[1] - 8.0) & (tri_c[:, 1] <= self.mag_surf.bmax[1] + 8.0) &
            (tri_c[:, 2] >= self.mag_surf.bmin[2] - 4.0) & (tri_c[:, 2] <= self.mag_surf.bmax[2] + 8.0)
        )
        self.body_surf = TriSurface(self.positions, body_tris[near], target_samples=12000)

        # Precompute topological order for hand subtree starting at hand_l
        self.hand_idx = self.ni["hand_l"]
        self.subtree = [self.ni[b] for b in HAND_BONES if b in self.ni]
        self.subtree.sort()  # parents always have smaller indices in Manny rig

    def fk_hand(self, M_hand_world, local_rots_dict):
        """Compute world transforms for all bones in hand subtree (returns dict bone_idx -> 4x4)."""
        # Keep non-hand bones at rest (for wrist-blended weights, set lowerarm/twist_01 smoothly near hand)
        W = self.rest_world.copy()
        W[self.hand_idx] = M_hand_world
        # Keep parent wrist-adjacent bones rigid with hand_l for palm cuff stability in rest-space eval
        D_hand = M_hand_world @ self.inv_rest[self.hand_idx]
        for b in ("lowerarm_l", "lowerarm_twist_01_l", "lowerarm_twist_02_l"):
            if b in self.ni:
                bi = self.ni[b]
                W[bi] = D_hand @ self.rest_world[bi]
        for bi in self.subtree:
            if bi == self.hand_idx:
                continue
            p = self.parents[bi]
            bn = self.bones[bi]
            L = self.rest_local[bi].copy()
            if bn in local_rots_dict:
                L[:3, :3] = local_rots_dict[bn].as_matrix()
            W[bi] = W[p] @ L
        return W

    def skin_subset(self, W, subset_local_idx=None):
        """LBS skinning for left hand verts (returns (N, 3))."""
        D = np.einsum("bij,bjk->bik", W, self.inv_rest)  # (B, 4, 4)
        if subset_local_idx is None:
            pts = self.base_pts
            wb = self.w_bones
            wv = self.w_vals
        else:
            pts = self.base_pts[subset_local_idx]
            wb = self.w_bones[subset_local_idx]
            wv = self.w_vals[subset_local_idx]
        # Blended matrix per vertex: sum_j wv[:, j] * D[wb[:, j]]
        out = np.zeros_like(pts)
        for j in range(4):
            Dj = D[wb[:, j]]  # (N, 4, 4)
            pj = np.einsum("nij,nj->ni", Dj[:, :3, :3], pts) + Dj[:, :3, 3]
            out += wv[:, j : j + 1] * pj
        return out


def extract_akm_reference():
    """Extract AKM accepted wrap grip at f60=74 in AKM mag-rest world space + local finger rotations."""
    tr = json.load(gzip.open(TRACK_DIR / "akm_base_reload.json.gz", "rt", encoding="utf-8"))
    sk = json.loads((MESH_DIR / "SK_AKM_V9.json").read_text(encoding="utf-8"))
    k = int(round(74 / 60.0 * tr["fps"]))
    tr_ni = {b: i for i, b in enumerate(tr["names"])}
    sk_ni = {b: i for i, b in enumerate(sk["bones"])}
    M_mag_k = pack10_to_mat(tr["world"][k][tr_ni["WPN_SOCKET_Magazine"]])
    M_hand_k = pack10_to_mat(tr["world"][k][tr_ni["hand_l"]])
    M_mag_rest = pack10_to_mat(sk["rest_world"][sk_ni["WPN_SOCKET_Magazine"]])
    D_mag = M_mag_k @ np.linalg.inv(M_mag_rest)
    M_hand_rest = np.linalg.inv(D_mag) @ M_hand_k

    # Preserve exact world uniform scale (100.0 for SK_M4_Infima hierarchy!)
    s = np.linalg.norm(M_hand_rest[:3, :3], axis=0)
    scale_mag = float(np.mean(s))
    M_hand_rest[:3, :3] = (M_hand_rest[:3, :3] / s[None, :]) * scale_mag

    akm_finger_locals = {}
    for b in HAND_BONES:
        if b == "hand_l":
            continue
        p = tr["local"][k][tr_ni[b]]
        q = np.asarray(p[3:7], float)
        q /= np.linalg.norm(q)
        akm_finger_locals[b] = Rot.from_quat(q)
    return M_hand_rest, akm_finger_locals


def infer_finger_curl_axes(akm_locals, rest_local, ni):
    """For each finger joint, the anatomical curl axis is the rotation axis from rest_local -> akm_local."""
    axes = {}
    for d in ("index", "middle", "ring", "pinky"):
        for seg in ("01", "02", "03"):
            bn = f"{d}_{seg}_l"
            r_rest = Rot.from_matrix(rest_local[ni[bn]][:3, :3])
            r_akm = akm_locals[bn]
            # Delta in bone local space: r_akm = r_rest * r_delta
            rv = (r_rest.inv() * r_akm).as_rotvec()
            ang = np.linalg.norm(rv)
            if ang > 0.05:
                axes[bn] = rv / ang
            else:
                # Fallback to Z axis in UE Manny finger local frame (curl axis)
                axes[bn] = np.array([0.0, 0.0, 1.0])
    # For thumb, check local axes from AKM delta
    for seg in ("01", "02", "03"):
        bn = f"thumb_{seg}_l"
        r_rest = Rot.from_matrix(rest_local[ni[bn]][:3, :3])
        rv = (r_rest.inv() * akm_locals[bn]).as_rotvec()
        ang = np.linalg.norm(rv)
        axes[bn] = rv / ang if ang > 0.05 else np.array([0.0, 0.0, 1.0])
    return axes


def load_static_surface(filename):
    sm = json.loads((MESH_DIR / filename).read_text(encoding="utf-8"))
    return TriSurface(sm["positions"], sm["triangles"], target_samples=12000)


def build_pose_from_params(params, M_init, akm_locals, curl_axes):
    """Decode 21-DOF parameter vector into M_hand_world + finger local rotations.
    params[0:3]: wrist world delta (dx, dy, dz) in cm
    params[3:6]: wrist local rotvec delta (rad)
    params[6:10]: index/middle/ring/pinky MCP (01) extra curl (rad)
    params[10:14]: index/middle/ring/pinky PIP+DIP (02, 03) extra curl (rad)
    params[14:18]: index/middle/ring/pinky splay/spread about local Y (rad)
    params[18:21]: thumb_01 pitch/yaw/curl adjustments (rad)
    params[21]: thumb_02+03 curl adjustment (rad)
    """
    M = M_init.copy()
    M[:3, 3] = M_init[:3, 3] + params[0:3]
    M[:3, :3] = M_init[:3, :3] @ Rot.from_rotvec(params[3:6]).as_matrix()

    locs = dict(akm_locals)
    for idx, d in enumerate(("index", "middle", "ring", "pinky")):
        c01 = params[6 + idx]
        c23 = params[10 + idx]
        sp = params[14 + idx]
        # Apply curl delta about joint's anatomical curl axis
        b1, b2, b3 = f"{d}_01_l", f"{d}_02_l", f"{d}_03_l"
        # Splay axis is orthogonal to bone X (length) and curl axis
        ax1 = curl_axes[b1]
        splay_ax = np.cross(np.array([1.0, 0.0, 0.0]), ax1)
        if np.linalg.norm(splay_ax) < 0.1:
            splay_ax = np.array([0.0, 1.0, 0.0])
        else:
            splay_ax /= np.linalg.norm(splay_ax)
        locs[b1] = akm_locals[b1] * Rot.from_rotvec(ax1 * c01 + splay_ax * sp)
        locs[b2] = akm_locals[b2] * Rot.from_rotvec(curl_axes[b2] * c23)
        locs[b3] = akm_locals[b3] * Rot.from_rotvec(curl_axes[b3] * (0.85 * c23))

    # Thumb: 3-DOF small opposition adjustment on thumb_01 + curl on thumb_02/03
    locs["thumb_01_l"] = akm_locals["thumb_01_l"] * Rot.from_rotvec(params[18:21])
    locs["thumb_02_l"] = akm_locals["thumb_02_l"] * Rot.from_rotvec(curl_axes["thumb_02_l"] * params[21])
    locs["thumb_03_l"] = akm_locals["thumb_03_l"] * Rot.from_rotvec(curl_axes["thumb_03_l"] * (0.9 * params[21]))
    return M, locs


def solve_weapon_grip(weapon_name, sk_file, hier_key, mag_slot, body_slot, extra_mags, M_akm, akm_locals):
    print(f"\n==================== SOLVING {weapon_name} ACCEPTED WRAP GRIP ====================")
    rig = HandRig(MESH_DIR / sk_file, hier_key, mag_slot, body_slot)
    curl_axes = infer_finger_curl_axes(akm_locals, rig.rest_local, rig.ni)
    extra_surfs = [(n, load_static_surface(fn)) for n, fn in extra_mags]

    # Initial wrist placement: shift AKM hand_l by the center delta between M4/HK416 exposed mag body and AKM mag body
    # AKM mag wrap target center ~ [6.5, -22.5, -17.5]; M4/HK416 exposed body center ~ [6.3, -27.0, -16.8]
    # Let's compute exact shift from mag surfaces!
    akm_sk = json.loads((MESH_DIR / "SK_AKM_V9.json").read_text(encoding="utf-8"))
    akm_mag_sids = [i for i, s in enumerate(akm_sk["slots"]) if "magazine" in s.lower()]
    akm_tris = np.asarray(akm_sk["triangles"], int)
    akm_tm = np.asarray(akm_sk["tri_mats"], int)
    akm_pts = np.asarray(akm_sk["positions"], float)[np.unique(akm_tris[np.isin(akm_tm, akm_mag_sids)])]
    akm_mid = akm_pts[(akm_pts[:, 2] >= -21.0) & (akm_pts[:, 2] <= -14.0)].mean(axis=0)

    # For target weapon, align the hand cleanly on the exposed mid-body below magwell:
    # M4 & HK416 both have magwell around Z=-11.0..-11.4 and mag front/rear Y in [-31.0, -23.3].
    z_floor = rig.mag_surf.bmin[2]
    z_well = rig.body_surf.bmin[2]
    z_lo = max(z_floor + 1.8, z_well - 9.5)
    z_hi = z_well - 1.8
    mag_u = rig.mag_surf.samples
    tgt_mid = mag_u[(mag_u[:, 2] >= z_lo) & (mag_u[:, 2] <= z_hi)].mean(axis=0)
    # Match AKM's wrap offset cleanly (forward enough for all 4 fingers to wrap parallel around front spine!)
    shift = tgt_mid - akm_mid
    shift[1] -= 0.75  # slightly forward (-Y) so palm & fingers hug front/right face cleanly without over-curling MCP!
    print(f"  Mag exposed Z band: [{z_lo:.2f}, {z_hi:.2f}] (floor={z_floor:.2f}, magwell={z_well:.2f})", flush=True)
    print(f"  AKM mid={akm_mid.round(2)} -> {weapon_name} mid={tgt_mid.round(2)}, init shift={shift.round(2)}", flush=True)

    M_init = M_akm.copy()
    M_init[:3, 3] = M_akm[:3, 3] + shift

    # Evaluate objective:
    # - All 5 digits (tip & full): firm contact p10(sd) in [-0.15, +0.05] cm (0..1.5mm soft pad touch!),
    #   no deep stabbing penetration (sd < -0.32 cm heavily penalized)
    # - Palm inner surface: close contact p15(ud) <= 0.25 cm, no deep penetration
    # - All 4 fingers wrap around front/right face (tips reach +X side of mag center so they genuinely wrap!)
    # - Thumb opposes cleanly on -X/rear-left side of mag (NOT stabbing across to +X!)
    # - Receiver magwell clearance: min distance to body_surf >= 0.20 cm (zero clipping into receiver!)
    # - Pinky above floorplate: p05(z_pinky) >= z_floor + 0.5 cm
    # - Smooth anatomical bounds & regularization toward AKM accepted posture!
    mag_cx = float(tgt_mid[0])
    mag_cy = float(tgt_mid[1])

    def loss(params, include_extras=False):
        # Soft box bounds: keep AKM's natural parallel finger alignment & ergonomic wrist!
        pen = 0.0
        pen += 40.0 * np.sum(np.maximum(0.0, np.abs(params[0:3]) - 3.5) ** 2)
        pen += 140.0 * np.sum(np.maximum(0.0, np.abs(params[3:6]) - np.radians(14.0)) ** 2)
        pen += 140.0 * np.sum(np.maximum(0.0, np.abs(params[6:14]) - np.radians(14.0)) ** 2)
        pen += 220.0 * np.sum(np.maximum(0.0, np.abs(params[14:18]) - np.radians(4.5)) ** 2)
        pen += 100.0 * np.sum(np.maximum(0.0, np.abs(params[18:21]) - np.radians(24.0)) ** 2)
        pen += 100.0 * max(0.0, abs(params[21]) - np.radians(28.0)) ** 2

        # Regularization: strong inter-finger uniformity keeps I/M/R/P evenly aligned like AKM!
        reg = (
            0.50 * np.sum(params[3:6] ** 2)
            + 0.70 * np.sum(params[6:14] ** 2)
            + 5.00 * np.sum(params[14:18] ** 2)
            + 0.30 * np.sum(params[18:22] ** 2)
            + 4.00 * np.sum(np.diff(params[6:10]) ** 2)
            + 3.50 * np.sum(np.diff(params[10:14]) ** 2)
        )

        M_h, locs = build_pose_from_params(params, M_init, akm_locals, curl_axes)
        W = rig.fk_hand(M_h, locs)
        pts_all = rig.skin_subset(W, rig.opt_all)
        idx_map = {int(v): i for i, v in enumerate(rig.opt_all)}

        def get_pts(key):
            return pts_all[[idx_map[int(v)] for v in rig.opt_groups[key]]]

        total = pen + reg

        # 1. Digit contact against primary factory magazine
        for d in DIGITS:
            p_tip = get_pts(d + "_tip")
            p_all = get_pts(d + "_all")
            ud_t, sd_t, _ = rig.mag_surf.signed_dist(p_tip)
            ud_a, sd_a, _ = rig.mag_surf.signed_dist(p_all)

            # Target firm pad touch: p12(sd) in [-0.15, +0.06] cm (0..1.5mm light flesh compression!)
            p12_sd = float(np.percentile(sd_t, 12))
            if p12_sd > 0.06:
                total += 55.0 * (p12_sd - 0.06) ** 2 + 10.0 * (p12_sd - 0.06)
            elif p12_sd < -0.18:
                total += 45.0 * (-0.18 - p12_sd) ** 2

            # Wrap fullness: keep p35 reasonably close (<= 0.55 cm)
            p35_ud = float(np.percentile(ud_t, 35))
            if p35_ud > 0.55:
                total += 12.0 * (p35_ud - 0.55) ** 2

            # Penalize deep stabbing penetration (> 2.8 mm inside shell)
            deep = np.maximum(0.0, -sd_a - 0.28)
            if np.any(deep > 0):
                total += 120.0 * float(np.mean(deep ** 2)) + 25.0 * float(deep.max() ** 2)

            if d != "thumb":
                # Fingers wrap around front (-Y) onto right (+X) face!
                tip_x = float(np.percentile(p_tip[:, 0], 85))
                if tip_x < mag_cx + 0.9:
                    total += 30.0 * (mag_cx + 0.9 - tip_x) ** 2
                min_y = float(np.percentile(p_all[:, 1], 10))
                if min_y > mag_cy - 1.5:
                    total += 12.0 * (min_y - (mag_cy - 1.5)) ** 2
            else:
                # Thumb opposes cleanly on left side (-X), pad seated against mag wall (not sticking past front!)
                th_max_x = float(np.percentile(p_tip[:, 0], 90))
                if th_max_x > mag_cx + 0.15:
                    total += 55.0 * (th_max_x - (mag_cx + 0.15)) ** 2
                th_max_z = float(np.percentile(p_tip[:, 2], 95))
                if th_max_z > z_well - 0.8:
                    total += 60.0 * (th_max_z - (z_well - 0.8)) ** 2
                # Keep thumb tip seated on the mag body rather than poking forward past the front edge!
                mag_front_y = float(np.percentile(mag_u[(mag_u[:, 2] >= z_lo) & (mag_u[:, 2] <= z_hi), 1], 5))
                th_min_y = float(np.percentile(p_tip[:, 1], 10))
                if th_min_y < mag_front_y + 0.3:
                    total += 45.0 * ((mag_front_y + 0.3) - th_min_y) ** 2
                # Specifically tighten distal thumb tip (thumb_03) to touch left face cleanly
                th_tip_p25 = float(np.percentile(ud_t, 25))
                if th_tip_p25 > 0.30:
                    total += 35.0 * (th_tip_p25 - 0.30) ** 2

        # 2. Palm contact: inner palm presses firmly on left-rear of mag
        p_palm = get_pts("palm")
        ud_p, sd_p, _ = rig.mag_surf.signed_dist(p_palm)
        p10_palm = float(np.percentile(sd_p, 10))
        if p10_palm > 0.10:
            total += 35.0 * (p10_palm - 0.10) ** 2
        elif p10_palm < -0.22:
            total += 40.0 * (-0.22 - p10_palm) ** 2
        deep_p = np.maximum(0.0, -sd_p - 0.30)
        if np.any(deep_p > 0):
            total += 90.0 * float(np.mean(deep_p ** 2)) + 20.0 * float(deep_p.max() ** 2)

        # 3. Pinky stays comfortably above factory floorplate (no dangling near bottom lip!)
        p_pinky = get_pts("pinky_all")
        pk_z05 = float(np.percentile(p_pinky[:, 2], 5))
        if pk_z05 < z_floor + 1.0:
            total += 55.0 * (z_floor + 1.0 - pk_z05) ** 2

        # 4. Receiver magwell clearance across ALL hand verts (keep >= 0.25 cm clear of receiver!)
        ud_b, sd_b, _ = rig.body_surf.signed_dist(pts_all)
        near_body = ud_b < 2.5
        if np.any(near_body):
            bc = np.maximum(0.0, 0.25 - sd_b[near_body])
            if np.any(bc > 0):
                total += 160.0 * float(np.mean(bc ** 2)) + 60.0 * float(bc.max() ** 2)

        # 5. Compatibility check on extended/energy mags (final polish pass)
        if include_extras:
            for _, esurf in extra_surfs:
                for d in DIGITS:
                    p_tip = get_pts(d + "_tip")
                    _, sd_e, _ = esurf.signed_dist(p_tip)
                    p12_e = float(np.percentile(sd_e, 12))
                    if p12_e > 0.25:
                        total += 10.0 * (p12_e - 0.25) ** 2
                    deep_e = np.maximum(0.0, -sd_e - 0.38)
                    if np.any(deep_e > 0):
                        total += 25.0 * float(np.mean(deep_e ** 2))

        return float(total)

    # Fast decoupled 3-stage optimization (~15s total for both weapons!)
    x = np.zeros(22, float)
    print(f"  Initial loss (AKM direct transfer): {loss(x, False):.3f}", flush=True)

    def opt_subset(x_cur, idxs, maxfev, inc_ex=False):
        sub0 = x_cur[idxs].copy()
        def fn(v):
            xc = x_cur.copy()
            xc[idxs] = v
            return loss(xc, inc_ex)
        res = minimize(fn, sub0, method="Powell", options={"maxfev": maxfev, "ftol": 1e-2, "xtol": 1e-2})
        x_out = x_cur.copy()
        x_out[idxs] = res.x
        return x_out, float(res.fun)

    x, f1 = opt_subset(x, list(range(0, 6)), 260, False)
    print(f"  After Stage 1 (wrist 6-DOF): loss={f1:.3f}, dt={x[:3].round(2)}, drot_deg={np.degrees(x[3:6]).round(1)}", flush=True)

    digit_slices = [
        ("thumb",  [18, 19, 20, 21]),
        ("index",  [6, 10, 14]),
        ("middle", [7, 11, 15]),
        ("ring",   [8, 12, 16]),
        ("pinky",  [9, 13, 17]),
    ]
    for pass_i in range(2):
        inc = (pass_i == 1)
        for dname, didxs in digit_slices:
            x, fd = opt_subset(x, didxs, 120 if pass_i == 0 else 90, inc)
        x, fw = opt_subset(x, list(range(0, 6)), 180 if pass_i == 0 else 140, inc)
        print(f"  After Pass {pass_i+1} (digits+wrist, extras={inc}): loss={fw:.3f}, dt={x[:3].round(2)}, drot_deg={np.degrees(x[3:6]).round(1)}", flush=True)

    xf = x
    print(f"    MCP curl deg (I/M/R/P): {np.degrees(xf[6:10]).round(1)}", flush=True)
    print(f"    PIP curl deg (I/M/R/P): {np.degrees(xf[10:14]).round(1)}", flush=True)
    print(f"    Splay    deg (I/M/R/P): {np.degrees(xf[14:18]).round(1)}", flush=True)
    print(f"    Thumb    deg (01x3,23): {np.degrees(xf[18:22]).round(1)}", flush=True)

    # Full-resolution audit on EVERY magazine + receiver!
    M_sol, locs_sol = build_pose_from_params(xf, M_init, akm_locals, curl_axes)
    W_sol = rig.fk_hand(M_sol, locs_sol)
    full_pts = rig.skin_subset(W_sol, None)

    audit = {}
    all_surfs = [("FactoryMag", rig.mag_surf)] + extra_surfs
    for sname, surf in all_surfs:
        row = {}
        parts = []
        for d in DIGITS:
            ids = np.concatenate([rig.vert_groups[f"{d}_{j}_l"] for j in ("01", "02", "03")])
            ud, sd, _ = surf.signed_dist(full_pts[ids])
            p10 = float(np.percentile(sd, 10))
            ud_p10 = float(np.percentile(ud, 10))
            pen_mm = float((-sd[(sd < 0) & (ud < 2.5)]).max() * 10.0) if np.any((sd < 0) & (ud < 2.5)) else 0.0
            row[d] = {"ud_min_mm": round(float(ud.min()) * 10, 1), "ud_p10_mm": round(ud_p10 * 10, 1), "sd_p10_mm": round(p10 * 10, 1), "max_pen_mm": round(pen_mm, 1)}
            parts.append(f"{d[0].upper()}:p10={ud_p10*10:.1f}mm(pen={pen_mm:.1f})")
        ud_p, sd_p, _ = surf.signed_dist(full_pts[rig.vert_groups["hand_l"]])
        p10_palm = float(np.percentile(ud_p, 10))
        pen_palm = float((-sd_p[(sd_p < 0) & (ud_p < 2.5)]).max() * 10.0) if np.any((sd_p < 0) & (ud_p < 2.5)) else 0.0
        row["palm"] = {"ud_p10_mm": round(p10_palm * 10, 1), "max_pen_mm": round(pen_palm, 1)}
        audit[sname] = row
        print(f"  AUDIT {sname:16s}: palm_p10={p10_palm*10:.1f}mm(pen={pen_palm:.1f}) | " + " ".join(parts))

    ud_b, sd_b, _ = rig.body_surf.signed_dist(full_pts)
    near_b = ud_b < 2.5
    min_body_sd = float(sd_b[near_b].min()) if np.any(near_b) else float(ud_b.min())
    pk_z = float(full_pts[rig.vert_groups["pinky_03_l"], 2].min())
    print(f"  CLEARANCE: receiver_min_sd={min_body_sd*10:.1f}mm (target >=0), pinky_min_z={pk_z:.2f}cm (mag_floor={z_floor:.2f}cm)")

    # Save solution in mag-rest space (plus relative to WPN_SOCKET_Magazine rest bone!)
    mag_bi = rig.ni["WPN_SOCKET_Magazine"]
    M_mag_rest = rig.rest_world[mag_bi]
    # Also compute hand_l in unscaled mag-bone local frame so it applies at any animated mag pose!
    # At animated frame k, D_mag = M_mag_k @ inv(M_mag_rest), so M_hand_k = D_mag @ M_sol!
    return {
        "weapon": weapon_name,
        "hand_in_mag_rest_pack10": [round(float(v), 6) for v in mat_to_pack10(M_sol)],
        "finger_locals_quat": {b: [round(float(v), 6) for v in locs_sol[b].as_quat()] for b in HAND_BONES if b != "hand_l"},
        "params": [round(float(v), 6) for v in xf],
        "receiver_min_sd_mm": round(min_body_sd * 10.0, 2),
        "pinky_min_z_cm": round(pk_z, 2),
        "mag_floor_z_cm": round(float(z_floor), 2),
        "audit": audit,
    }


def main():
    M_akm, akm_locals = extract_akm_reference()
    print(f"AKM reference hand_l in mag-rest: pos={M_akm[:3,3].round(2)}")
    m4_sol = solve_weapon_grip(
        "M4A1", "SK_M4_V9.json", "M4", "Magazine", "Body_001",
        [("ExtMag40", "SM_M4_ExtMag40.json"), ("EnergyMag", "SM_M4_EnergyMag.json"), ("EnergyExtMag", "SM_M4_EnergyExtMag.json")],
        M_akm, akm_locals,
    )
    hk_sol = solve_weapon_grip(
        "HK416", "SK_HK416_V9.json", "HK416", "Magazine", "Lower_body",
        [("HK416_ExtMag", "SM_HK416_ExtMag.json")],
        M_akm, akm_locals,
    )
    out = {"M4A1": m4_sol, "HK416": hk_sol}
    out_path = OUT_SRC / "solved_mag_grips.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nSaved solved grips -> {out_path}")


if __name__ == "__main__":
    main()
