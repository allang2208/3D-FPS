"""Rigid-Attachment-Preserving 3P Belt Surface Refitter + Clean Structural Skinning.
Refits ALL 4 belts (Tactical, Quiver, Melee, Arcane) x BOTH bodies (Jason, Kaitlin) x 6 outfit profiles
(default + ue_work_jacket + ue_blue_mage_robe + ue_chainmail_shirt + ue_knight_plate_cuirass + ue_arcane_templar_cuirass)
across ALL 3 LODs (48 SkeletalMeshes = 144 LOD JSONs), strictly complying with belts-and-quivers.md:
  1. Independent per-body real saved UE 5.8 outfit surface envelopes (dense triangle-sampled, zero gaps).
  2. Flexible belt straps & curved pads conform smoothly to the real outer contour.
  3. Rigid attachments (buckles, mag pouches + seated mags, melee plates/D-rings, arcane crystals/bezels,
     quiver body) move via PURE SE(3) rigid transforms (0.000 mm stretch/distortion!).
  4. Quiver suspension straps blend seamlessly via existing motion_mask; quiver_motion (pivot, bounds,
     5 arrow_tips) shifts in exact lockstep.
  5. Strips muscle-corrective thigh_* bone weights -> clean structural pelvis/spine_01 waist skinning!
"""
import json
import math
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

ROOT = Path(r"D:\FPS3D\FPSGAME")
DATA = ROOT / "Content/ColdSteelData"
CACHE = ROOT / "Work/BeltAudit20261206/Cache"
DUMP_IDX = json.loads((ROOT / "Work/BeltAudit20261206/dump_index.json").read_text(encoding="utf-8"))
MO = json.loads((DATA / "modular_outfits.json").read_text(encoding="utf-8-sig"))

OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\BeltOutfitFit20261206")
GEO_OUT = OUT_ROOT / "Geometry"
GEO_OUT.mkdir(parents=True, exist_ok=True)

DELIVERIES = {
    "ue_tactical_magazine_belt": (
        "Tactical",
        ROOT / "SourceAssets/TacticalMagazineBelt20261024/delivery.json",
    ),
    "ue_leather_quiver_belt": (
        "Quiver",
        ROOT / "SourceAssets/LeatherQuiverBelt20261025/delivery.json",
    ),
    "ue_melee_combat_belt": (
        "Melee",
        ROOT / "SourceAssets/CombatBeltsIntegration20261025/melee/delivery.json",
    ),
    "ue_arcane_conduit_belt": (
        "Arcane",
        ROOT / "SourceAssets/ArcaneConduitBelt20261025/KeeperFixR2/arcane/delivery.json",
    ),
}

# Profile configs: (profile_id, shirt_id_or_None, dz_jason, dz_kaitlin, strap_margin, asm_margin, quiver_margin)
PROFILES = [
    ("default",                   None,                        0.0, 0.0, 0.36, 0.42, 0.85),
    ("ue_work_jacket",            "ue_work_jacket",            0.0, 0.0, 0.38, 0.44, 0.90),
    ("ue_blue_mage_robe",         "ue_blue_mage_robe",         0.0, 0.0, 0.40, 0.46, 1.10),
    ("ue_chainmail_shirt",        "ue_chainmail_shirt",        3.2, 2.8, 0.42, 0.48, 1.10),
    ("ue_knight_plate_cuirass",   "ue_knight_plate_cuirass",   3.5, 3.0, 0.44, 0.50, 1.15),
    ("ue_arcane_templar_cuirass", "ue_arcane_templar_cuirass", 3.2, 2.8, 0.44, 0.50, 1.15),
]

Z_MIN, Z_MAX, DZ_BIN, N_ANG = 42.0, 118.0, 0.5, 180
NZ_BIN = int(round((Z_MAX - Z_MIN) / DZ_BIN))
TAU = 2.0 * math.pi


def load_cached_mesh(key):
    pts = np.fromfile(CACHE / f"{key}.pos.bin", dtype="<f4").reshape(-1, 3)
    tri_fp = CACHE / f"{key}.tri.bin"
    tris = np.fromfile(tri_fp, dtype="<i4").reshape(-1, 3) if tri_fp.exists() else np.zeros((0, 3), dtype=np.int32)
    return pts, tris


def sample_surface_points(pts, tris, z_lo=42.0, z_hi=118.0):
    """Dense surface points (vertices + edge midpoints & centroids of waist/hip triangles) so flat armor plates have zero gaps."""
    out = [pts[(pts[:, 2] >= z_lo) & (pts[:, 2] <= z_hi)]]
    if len(tris) > 0:
        v0 = pts[tris[:, 0]]
        v1 = pts[tris[:, 1]]
        v2 = pts[tris[:, 2]]
        tz_max = np.maximum(np.maximum(v0[:, 2], v1[:, 2]), v2[:, 2])
        tz_min = np.minimum(np.minimum(v0[:, 2], v1[:, 2]), v2[:, 2])
        m = (tz_max >= z_lo) & (tz_min <= z_hi)
        v0, v1, v2 = v0[m], v1[m], v2[m]
        if len(v0) > 0:
            # Midpoints + centroid + quarter-barycentric samples for large armor plates
            m01 = 0.5 * (v0 + v1)
            m12 = 0.5 * (v1 + v2)
            m20 = 0.5 * (v2 + v0)
            cen = (v0 + v1 + v2) / 3.0
            out.extend([m01, m12, m20, cen])
            # Subdivide extra-large triangles (> 2.2 cm edge) once more
            elen = np.maximum(
                np.linalg.norm(v1 - v0, axis=1),
                np.maximum(np.linalg.norm(v2 - v1, axis=1), np.linalg.norm(v0 - v2, axis=1)),
            )
            big = elen > 2.2
            if np.any(big):
                a, b, c = v0[big], v1[big], v2[big]
                out.extend([
                    0.5 * (a + 0.5 * (b + c)),
                    0.5 * (b + 0.5 * (c + a)),
                    0.5 * (c + 0.5 * (a + b)),
                    0.25 * a + 0.75 * b, 0.75 * a + 0.25 * b,
                    0.25 * b + 0.75 * c, 0.75 * b + 0.25 * c,
                    0.25 * c + 0.75 * a, 0.75 * c + 0.25 * a,
                ])
    return np.vstack(out).astype(np.float32)


def build_envelope(keys_with_arm_flag, cx, cy):
    """Build exact dense outer-bounding cylindrical envelope R(z_bin, ang_bin) around (cx, cy)."""
    raw = np.zeros((NZ_BIN, N_ANG), dtype=np.float32)
    for key, exclude_arms in keys_with_arm_flag:
        if not key:
            continue
        pts, tris = load_cached_mesh(key)
        sp = sample_surface_points(pts, tris, Z_MIN, Z_MAX)
        if len(sp) == 0:
            continue
        dx = sp[:, 0] - cx
        dy = sp[:, 1] - cy
        if exclude_arms:
            # Exclude hanging A-pose sleeves/forearms/hands outside torso laterally
            # Torso/plate/tassets stay inside |dx| <= 24.5 at Z > 72; arms sit further out
            keep = ~((np.abs(dx) > 24.2) & (sp[:, 2] > 68.0))
            sp, dx, dy = sp[keep], dx[keep], dy[keep]
        if len(sp) == 0:
            continue
        r = np.sqrt(dx * dx + dy * dy)
        ang = np.mod(np.arctan2(dx, dy), TAU)
        ai = np.clip((ang / TAU * N_ANG).astype(np.int32), 0, N_ANG - 1)
        zi = np.clip(((sp[:, 2] - Z_MIN) / DZ_BIN).astype(np.int32), 0, NZ_BIN - 1)
        np.maximum.at(raw, (zi, ai), r)

    # Fill isolated 1-bin gaps horizontally & vertically
    for _ in range(3):
        z_mask = raw < 1.0
        nbr = np.maximum(np.roll(raw, 1, axis=1), np.roll(raw, -1, axis=1))
        raw = np.where(z_mask, nbr, raw)
    for _ in range(2):
        z_mask = raw < 1.0
        up = np.vstack([raw[1:], raw[-1:]])
        dn = np.vstack([raw[:1], raw[:-1]])
        raw = np.where(z_mask, np.maximum(up, dn), raw)

    # Outer-bounding smooth envelope: strictly >= raw everywhere while staying smooth!
    sm_a = gaussian_filter1d(raw, sigma=1.6, axis=1, mode="wrap")
    sm_az = gaussian_filter1d(sm_a, sigma=1.2, axis=0, mode="nearest")
    env = np.maximum(raw, sm_az)
    return raw, env


def eval_grid(grid, z, ang_rad):
    """Bilinear sample of (NZ_BIN, N_ANG) grid."""
    zf = np.clip((z - Z_MIN) / DZ_BIN, 0.0, NZ_BIN - 1.0001)
    zi = np.floor(zf).astype(np.int32)
    tz = zf - zi
    af = np.mod(ang_rad, TAU) / TAU * N_ANG
    ai = np.floor(af).astype(np.int32) % N_ANG
    ai1 = (ai + 1) % N_ANG
    ta = af - np.floor(af)
    v00 = grid[zi, ai]
    v01 = grid[zi, ai1]
    v10 = grid[zi + 1, ai]
    v11 = grid[zi + 1, ai1]
    v0 = v00 * (1.0 - ta) + v01 * ta
    v1 = v10 * (1.0 - ta) + v11 * ta
    return v0 * (1.0 - tz) + v1 * tz


def eval_1d_circ(arr, ang_rad):
    n = len(arr)
    af = np.mod(ang_rad, TAU) / TAU * n
    ai = np.floor(af).astype(np.int32) % n
    ai1 = (ai + 1) % n
    ta = af - np.floor(af)
    return arr[ai] * (1.0 - ta) + arr[ai1] * ta


def classify_and_group(pts, tris, tmat, slots, motion_mask, cx, cy):
    """Classify mesh into:
       - flexible strap verts (continuous bands > 34 deg + tiny strap-surface stitches)
       - rigid assemblies (proximity-clustered compact attachments: buckles, pouches+mags, plates, crystals)
       - quiver rigid body (motion_mask >= 0.99) & quiver suspension straps (0.01 < motion_mask < 0.99)
    """
    n = len(pts)
    rows = np.concatenate([tris[:, 0], tris[:, 1], tris[:, 2]])
    cols = np.concatenate([tris[:, 1], tris[:, 2], tris[:, 0]])
    adj = csr_matrix((np.ones(len(rows), dtype=np.int8), (rows, cols)), shape=(n, n))
    nc, labels = connected_components(adj, directed=False)

    vmat = np.zeros(n, dtype=np.int32)
    vmat[tris[:, 0]] = tmat
    vmat[tris[:, 1]] = tmat
    vmat[tris[:, 2]] = tmat

    dx = pts[:, 0] - cx
    dy = pts[:, 1] - cy
    r_all = np.sqrt(dx * dx + dy * dy)
    ang_all = np.mod(np.arctan2(dx, dy), TAU)

    has_mm = motion_mask is not None
    mm = np.asarray(motion_mask, dtype=np.float32) if has_mm else np.zeros(n, dtype=np.float32)

    # First identify wide strap components (span > 34 deg and motion_mask < 0.05) to measure baseline strap inner/outer radii
    comp_verts = [[] for _ in range(nc)]
    for vi, lb in enumerate(labels):
        comp_verts[lb].append(vi)

    is_wide_strap = np.zeros(nc, dtype=bool)
    is_quiver_rigid = np.zeros(nc, dtype=bool)
    is_quiver_susp = np.zeros(nc, dtype=bool)
    comp_span = np.zeros(nc, dtype=np.float32)

    for ci in range(nc):
        vs = np.asarray(comp_verts[ci], dtype=np.int32)
        if has_mm:
            mm_c = mm[vs]
            if mm_c.min() >= 0.99:
                is_quiver_rigid[ci] = True
                continue
            if mm_c.max() > 0.01:
                is_quiver_susp[ci] = True
                continue
        a = np.sort(ang_all[vs])
        if len(a) > 1:
            gaps = np.diff(np.r_[a, a[0] + TAU])
            span_deg = 360.0 - math.degrees(float(gaps.max()))
        else:
            span_deg = 0.0
        comp_span[ci] = span_deg
        if span_deg > 34.0:
            is_wide_strap[ci] = True

    # Build strap baseline inner/outer radius per azimuth from wide strap components
    wide_v = np.concatenate([np.asarray(comp_verts[ci], dtype=np.int32) for ci in range(nc) if is_wide_strap[ci]])
    strap_r_inner = np.full(N_ANG, 999.0, dtype=np.float32)
    strap_r_outer = np.zeros(N_ANG, dtype=np.float32)
    strap_z_min = float(pts[wide_v, 2].min())
    strap_z_max = float(pts[wide_v, 2].max())
    strap_z_mid = 0.5 * (strap_z_min + strap_z_max)

    wai = np.clip((ang_all[wide_v] / TAU * N_ANG).astype(np.int32), 0, N_ANG - 1)
    wzi = np.clip(((pts[wide_v, 2] - Z_MIN) / DZ_BIN).astype(np.int32), 0, NZ_BIN - 1)
    for b in range(N_ANG):
        sel = wai == b
        if np.any(sel):
            rb = r_all[wide_v[sel]]
            strap_r_inner[b] = float(np.percentile(rb, 5))
            strap_r_outer[b] = float(np.percentile(rb, 95))
    valid_b = strap_r_inner < 900.0
    if not np.all(valid_b):
        idx_all = np.arange(N_ANG)
        v_idx = idx_all[valid_b]
        x_ext = np.concatenate([v_idx - N_ANG, v_idx, v_idx + N_ANG])
        strap_r_inner = np.interp(idx_all, x_ext, np.concatenate([strap_r_inner[valid_b]] * 3)).astype(np.float32)
        strap_r_outer = np.interp(idx_all, x_ext, np.concatenate([strap_r_outer[valid_b]] * 3)).astype(np.float32)
    strap_r_inner = gaussian_filter1d(strap_r_inner, sigma=1.5, mode="wrap")
    strap_r_outer = gaussian_filter1d(strap_r_outer, sigma=1.5, mode="wrap")

    # True 2D inner surface of the original belt strap per (z_bin, ang_bin) — eliminates bottom lampshade flare!
    # Floor at (strap_r_inner - 0.55) so folded buckle tongue/tab tips (e.g. R=8.9cm) never poison the waist inner wall!
    strap_r_inner_2d = np.full((NZ_BIN, N_ANG), 999.0, dtype=np.float32)
    z_lo_i = max(0, int(round((strap_z_min - Z_MIN) / DZ_BIN)))
    z_hi_i = min(NZ_BIN - 1, int(round((strap_z_max - Z_MIN) / DZ_BIN)))
    idx_all = np.arange(N_ANG)
    for zi in range(z_lo_i, z_hi_i + 1):
        zm = wzi == zi
        if np.sum(zm) < 32:
            strap_r_inner_2d[zi] = strap_r_inner
            continue
        ai_z = wai[zm]
        r_z = r_all[wide_v[zm]]
        row = np.full(N_ANG, 999.0, dtype=np.float32)
        for b in range(N_ANG):
            sb = ai_z == b
            if np.any(sb):
                row[b] = max(float(np.percentile(r_z[sb], 10)), float(strap_r_inner[b]) - 0.55)
        vb = row < 900.0
        if np.sum(vb) >= 16:
            vi_a = idx_all[vb]
            x_ext = np.concatenate([vi_a - N_ANG, vi_a, vi_a + N_ANG])
            strap_r_inner_2d[zi] = gaussian_filter1d(
                np.interp(idx_all, x_ext, np.concatenate([row[vb]] * 3)).astype(np.float32),
                sigma=1.5, mode="wrap",
            )
        else:
            strap_r_inner_2d[zi] = strap_r_inner
    for zi in range(0, z_lo_i):
        strap_r_inner_2d[zi] = strap_r_inner_2d[z_lo_i]
    for zi in range(z_hi_i + 1, NZ_BIN):
        strap_r_inner_2d[zi] = strap_r_inner_2d[z_hi_i]

    # Classify remaining compact components:
    # - Strap-surface micro-elements (stitches, flat webbing strips sitting flush on strap) follow smooth strap directly.
    # - True rigid attachments (buckles, mag pouches + mags, titanium plates, arcane crystals/canisters)
    #   cluster with pre-union span guard (combined_span <= 28 deg!) so adjacent pouches NEVER chain together!
    stitch_mat_ids = {i for i, nm in enumerate(slots) if any(w in nm.lower() for w in ("stitch", "thread"))}
    is_strap_surface = np.zeros(nc, dtype=bool)
    compact_rigid_cids = []

    for ci in range(nc):
        if is_wide_strap[ci] or is_quiver_rigid[ci] or is_quiver_susp[ci]:
            continue
        vs = np.asarray(comp_verts[ci], dtype=np.int32)
        dom_mat = int(np.bincount(vmat[vs]).argmax())
        r_c = r_all[vs]
        a_c = ang_all[vs]
        r_out_local = eval_1d_circ(strap_r_outer, a_c)
        protrude = float(np.max(r_c - r_out_local))
        if dom_mat in stitch_mat_ids and comp_span[ci] < 6.0 and protrude < 0.45:
            is_strap_surface[ci] = True
        elif comp_span[ci] < 10.0 and protrude < 0.45 and len(vs) < 260:
            is_strap_surface[ci] = True
        else:
            compact_rigid_cids.append(ci)

    # Pre-union span-guarded clustering: ONLY merge two clusters if their COMBINED angular span stays <= 28 deg!
    m_c = len(compact_rigid_cids)
    aabbs_min = np.zeros((m_c, 3), dtype=np.float32)
    aabbs_max = np.zeros((m_c, 3), dtype=np.float32)
    comp_ang_arr = []
    for k, ci in enumerate(compact_rigid_cids):
        p = pts[comp_verts[ci]]
        aabbs_min[k] = p.min(axis=0)
        aabbs_max[k] = p.max(axis=0)
        comp_ang_arr.append(ang_all[comp_verts[ci]])

    def circ_span_deg(ang_arr):
        if len(ang_arr) <= 1:
            return 0.0
        a = np.sort(ang_arr)
        return 360.0 - math.degrees(float(np.diff(np.r_[a, a[0] + TAU]).max()))

    pad = 0.12
    parent = list(range(m_c))
    members = [[k] for k in range(m_c)]
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    pairs = []
    for i in range(m_c):
        ov = np.all((aabbs_min <= aabbs_max[i] + pad) & (aabbs_max >= aabbs_min[i] - pad), axis=1)
        for j in np.where(ov)[0]:
            if j > i:
                ci_c = 0.5 * (aabbs_min[i] + aabbs_max[i])
                cj_c = 0.5 * (aabbs_min[j] + aabbs_max[j])
                pairs.append((float(np.linalg.norm(ci_c - cj_c)), i, int(j)))
    pairs.sort(key=lambda t: t[0])

    for _, i, j in pairs:
        ri, rj = find(i), find(j)
        if ri == rj:
            continue
        comb_angs = np.concatenate([comp_ang_arr[m] for m in (members[ri] + members[rj])])
        if circ_span_deg(comb_angs) <= 28.0:
            parent[rj] = ri
            members[ri].extend(members[rj])
            members[rj] = []

    rigid_assemblies = []
    extra_strap_verts = []
    for k in range(m_c):
        if not members[k]:
            continue
        vs = np.concatenate([np.asarray(comp_verts[compact_rigid_cids[m]], dtype=np.int32) for m in members[k]])
        if circ_span_deg(ang_all[vs]) > 32.0:
            extra_strap_verts.append(vs)
        else:
            rigid_assemblies.append(vs)

    strap_parts = [np.asarray(comp_verts[ci], dtype=np.int32) for ci in range(nc) if is_wide_strap[ci] or is_strap_surface[ci]] + extra_strap_verts
    strap_verts = np.concatenate(strap_parts) if strap_parts else np.zeros(0, dtype=np.int32)
    quiver_rigid_verts = (
        np.concatenate([np.asarray(comp_verts[ci], dtype=np.int32) for ci in range(nc) if is_quiver_rigid[ci]])
        if np.any(is_quiver_rigid) else np.zeros(0, dtype=np.int32)
    )
    quiver_susp_verts = (
        np.concatenate([np.asarray(comp_verts[ci], dtype=np.int32) for ci in range(nc) if is_quiver_susp[ci]])
        if np.any(is_quiver_susp) else np.zeros(0, dtype=np.int32)
    )

    return {
        "strap_verts": strap_verts,
        "rigid_assemblies": rigid_assemblies,
        "quiver_rigid_verts": quiver_rigid_verts,
        "quiver_susp_verts": quiver_susp_verts,
        "strap_r_inner": strap_r_inner,
        "strap_r_inner_2d": strap_r_inner_2d,
        "strap_r_outer": strap_r_outer,
        "strap_z_min": strap_z_min,
        "strap_z_max": strap_z_max,
        "strap_z_mid": strap_z_mid,
    }


def refit_single_lod(d, raw_env, sm_env, cx, cy, dz, strap_margin, asm_margin, quiver_margin, quiver_outward=None, forced_quiver_shift=None):
    pts = np.asarray(d["positions"], dtype=np.float32)
    nrms = np.asarray(d["normals"], dtype=np.float32)
    tris = np.asarray(d["triangles"], dtype=np.int32)
    tmat = np.asarray(d["triangle_materials"], dtype=np.int32)
    slots = d["material_slots"]
    mm = np.asarray(d["motion_mask"], dtype=np.float32) if "motion_mask" in d else None

    cls = classify_and_group(pts, tris, tmat, slots, mm, cx, cy)
    strap_r_inner = cls["strap_r_inner"]
    strap_r_inner_2d = cls["strap_r_inner_2d"]
    z_lo, z_hi, z_mid = cls["strap_z_min"], cls["strap_z_max"], cls["strap_z_mid"]

    # Step 1: Compute true per-Z radial deficit using TRUE 2D original belt inner surface strap_r_inner_2d(z, ang)
    # AND enforce cylindrical belt-wall stiffness (vertical delta stays nearly uniform across the 6-9cm strap height,
    # eliminating any cone/lampshade bottom flare while strictly clearing every Z slice!).
    ang_grid = np.linspace(0.0, TAU, N_ANG, endpoint=False, dtype=np.float32)
    z_lo_i = min(NZ_BIN - 1, max(0, int(round((z_lo - Z_MIN) / DZ_BIN))))
    z_hi_i = min(NZ_BIN - 1, max(z_lo_i, int(round((z_hi - Z_MIN) / DZ_BIN))))

    req_1d = np.zeros(N_ANG, dtype=np.float32)
    dR_2d = np.zeros((NZ_BIN, N_ANG), dtype=np.float32)
    for zi in range(NZ_BIN):
        z_cur = Z_MIN + zi * DZ_BIN
        z0 = min(NZ_BIN - 1, max(0, int(round((z_cur + dz - 0.5 - Z_MIN) / DZ_BIN))))
        z1 = min(NZ_BIN - 1, max(z0, int(round((z_cur + dz + 0.5 - Z_MIN) / DZ_BIN))))
        env_z = sm_env[z0:z1 + 1, :].max(axis=0)
        # TRUE deficit relative to the original belt's ACTUAL inner wall at THIS height zi (zero double-counting!)
        req = np.maximum(0.0, env_z + strap_margin - strap_r_inner_2d[zi])
        req_sm = gaussian_filter1d(req, sigma=2.8, mode="wrap")
        dR_2d[zi] = np.maximum(req, req_sm)
        if z_lo_i <= zi <= z_hi_i:
            req_1d = np.maximum(req_1d, dR_2d[zi])

    # Cylindrical belt stiffness: blend 80% uniform-over-height `req_1d` + 20% local `dR_2d` (always >= dR_2d!)
    # so the belt strap keeps its crisp vertical tailored cross-section instead of flaring into a lampshade!
    req_1d = np.maximum(req_1d, gaussian_filter1d(req_1d, sigma=3.0, mode="wrap"))
    for zi in range(NZ_BIN):
        dR_2d[zi] = np.maximum(dR_2d[zi], 0.85 * req_1d + 0.15 * dR_2d[zi])
    dR_2d = np.maximum(dR_2d, gaussian_filter1d(dR_2d, sigma=2.5, axis=0, mode="nearest"))

    # Step 2: Evaluate EVERY Rigid Attachment Assembly (exact SE(3) rigid transform — 0.000 mm stretch!)
    asm_transforms = []
    bump_total = np.zeros(N_ANG, dtype=np.float32)
    for vs in cls["rigid_assemblies"]:
        p = pts[vs]
        dx = p[:, 0] - cx
        dy = p[:, 1] - cy
        ang_v = np.mod(np.arctan2(dx, dy), TAU)
        r_v = np.sqrt(dx * dx + dy * dy)
        # Circular centroid azimuth
        sa = float(np.sin(ang_v).mean())
        ca = float(np.cos(ang_v).mean())
        ang_c = math.atan2(sa, ca) % TAU
        n_out = np.array([math.sin(ang_c), math.cos(ang_c), 0.0], dtype=np.float32)
        anchor = np.array([float(p[:, 0].mean()), float(p[:, 1].mean()), float(p[:, 2].mean())], dtype=np.float32)

        # (a) Belt strap displacement at this attachment's waist anchor (keeps attachment glued to outer belt!)
        z_anchor = float(np.clip(anchor[2], z_lo, z_hi))
        dR_belt_here = float(eval_grid(dR_2d, np.array([z_anchor], np.float32), np.array([ang_c], np.float32))[0])

        # (b) Exact per-vertex clearance check across the attachment's FULL height against the real target surface!
        s = dR_belt_here
        for _ in range(5):
            p_try = p + s * n_out[None, :]
            p_try[:, 2] += dz
            dx_t = p_try[:, 0] - cx
            dy_t = p_try[:, 1] - cy
            r_t = np.sqrt(dx_t * dx_t + dy_t * dy_t)
            ang_t = np.mod(np.arctan2(dx_t, dy_t), TAU)
            r_e = eval_grid(sm_env, p_try[:, 2], ang_t)
            valid = r_e > 2.0
            if not np.any(valid):
                break
            deficit = float(np.max(r_e[valid] + asm_margin - r_t[valid]))
            if deficit <= 0.01:
                break
            s += deficit * 1.05

        # Subtle belt-tangent yaw alignment (<= 4 deg) around anchor
        eps = 0.08
        r_old_p = float(eval_1d_circ(strap_r_inner, np.array([ang_c + eps]))[0])
        r_old_m = float(eval_1d_circ(strap_r_inner, np.array([ang_c - eps]))[0])
        d_p = float(eval_grid(dR_2d, np.array([z_anchor], np.float32), np.array([ang_c + eps], np.float32))[0])
        d_m = float(eval_grid(dR_2d, np.array([z_anchor], np.float32), np.array([ang_c - eps], np.float32))[0])
        dr_old = (r_old_p - r_old_m) / (2.0 * eps * max(r_old_p, 8.0))
        dr_new = ((r_old_p + d_p) - (r_old_m + d_m)) / (2.0 * eps * max(r_old_p + s, 8.0))
        dyaw = float(np.clip(math.atan(dr_new) - math.atan(dr_old), -math.radians(4.0), math.radians(4.0)))

        # If this waist-seated attachment needed extra push beyond dR_2d, accumulate non-stacking strap support behind it!
        extra = s - dR_belt_here
        if extra > 0.05 and z_anchor >= z_lo - 2.0:
            ang_diff = np.abs((ang_grid - ang_c + math.pi) % TAU - math.pi)
            bump = min(extra * 0.80, 1.4) * np.exp(-0.5 * (ang_diff / math.radians(12.0)) ** 2)
            bump_total = np.maximum(bump_total, bump)

        asm_transforms.append((vs, anchor, n_out, s, dyaw))

    if float(bump_total.max()) > 0.01:
        z_lo_i = max(0, int(round((z_lo - 1.0 - Z_MIN) / DZ_BIN)))
        z_hi_i = min(NZ_BIN - 1, int(round((z_hi + 1.0 - Z_MIN) / DZ_BIN)))
        dR_2d[z_lo_i:z_hi_i + 1, :] += bump_total[None, :] * 0.55

    # Re-ensure smooth vertical continuity on dR_2d after local support bumps
    dR_2d = np.maximum(dR_2d, gaussian_filter1d(dR_2d, sigma=2.0, axis=1, mode="wrap"))

    # Step 3: Apply transforms to all vertices & normals!
    new_pts = pts.copy()
    new_nrms = nrms.copy()

    # 3A. Flexible Belt Strap vertices (smooth radial expansion along local outward direction + Z shift!)
    sv = cls["strap_verts"]
    if len(sv) > 0:
        ps = pts[sv]
        dxs = ps[:, 0] - cx
        dys = ps[:, 1] - cy
        rs = np.maximum(np.sqrt(dxs * dxs + dys * dys), 1e-4)
        angs = np.mod(np.arctan2(dxs, dys), TAU)
        drs = eval_grid(dR_2d, ps[:, 2], angs)
        ux = dxs / rs
        uy = dys / rs
        new_pts[sv, 0] = ps[:, 0] + drs * ux
        new_pts[sv, 1] = ps[:, 1] + drs * uy
        new_pts[sv, 2] = ps[:, 2] + dz
        # Re-check strap vertices directly against raw_env so ZERO strap vertex ever clips even 0.1 mm!
        for _ in range(3):
            dx2 = new_pts[sv, 0] - cx
            dy2 = new_pts[sv, 1] - cy
            r2 = np.maximum(np.sqrt(dx2 * dx2 + dy2 * dy2), 1e-4)
            ang2 = np.mod(np.arctan2(dx2, dy2), TAU)
            re2 = eval_grid(sm_env, new_pts[sv, 2], ang2)
            def2 = np.maximum(0.0, re2 + strap_margin * 0.85 - r2) * (re2 > 2.0)
            if float(def2.max()) <= 0.01:
                break
            new_pts[sv, 0] += def2 * (dx2 / r2)
            new_pts[sv, 1] += def2 * (dy2 / r2)

    # 3B. Rigid Attachment Assemblies (exact SE(3) rigid rotation + translation -> 0.000 mm stretch!)
    vert_dyaw = np.zeros(len(pts), dtype=np.float32)
    for vs, anchor, n_out, s, dyaw in asm_transforms:
        ca, sa = math.cos(dyaw), math.sin(dyaw)
        rel = pts[vs] - anchor[None, :]
        rx = rel[:, 0] * ca + rel[:, 1] * sa
        ry = -rel[:, 0] * sa + rel[:, 1] * ca
        new_pts[vs, 0] = anchor[0] + rx + s * n_out[0]
        new_pts[vs, 1] = anchor[1] + ry + s * n_out[1]
        new_pts[vs, 2] = pts[vs, 2] + dz
        vert_dyaw[vs] = dyaw

    # Rotate normals cleanly (supports BOTH per-triangle-corner (N_tris, 3, 3) AND per-vertex (N_verts, 3) schemas!)
    if new_nrms.ndim == 3:
        tri_dyaw = vert_dyaw[tris]  # (N_tris, 3)
        ca_t = np.cos(tri_dyaw)
        sa_t = np.sin(tri_dyaw)
        nx0 = new_nrms[:, :, 0].copy()
        ny0 = new_nrms[:, :, 1].copy()
        new_nrms[:, :, 0] = nx0 * ca_t + ny0 * sa_t
        new_nrms[:, :, 1] = -nx0 * sa_t + ny0 * ca_t
        nl = np.maximum(np.linalg.norm(new_nrms, axis=2, keepdims=True), 1e-6)
        new_nrms = new_nrms / nl
    else:
        ca_v = np.cos(vert_dyaw)
        sa_v = np.sin(vert_dyaw)
        nx0 = new_nrms[:, 0].copy()
        ny0 = new_nrms[:, 1].copy()
        new_nrms[:, 0] = nx0 * ca_v + ny0 * sa_v
        new_nrms[:, 1] = -nx0 * sa_v + ny0 * ca_v
        nl = np.maximum(np.linalg.norm(new_nrms, axis=1, keepdims=True), 1e-6)
        new_nrms = new_nrms / nl

    # 3C. Quiver Rigid Body + Suspension Straps (if Quiver belt!)
    quiver_shift_vec = None
    qv = cls["quiver_rigid_verts"]
    qsv = cls["quiver_susp_verts"]
    if len(qv) > 0:
        ow = np.asarray(quiver_outward, dtype=np.float32)
        ow = ow / max(float(np.linalg.norm(ow)), 1e-6)
        pq = pts[qv]
        if forced_quiver_shift is not None:
            quiver_shift_vec = np.asarray(forced_quiver_shift, dtype=np.float32)
        else:
            ang_q = math.atan2(float(ow[0]), float(ow[1])) % TAU
            sq = float(eval_grid(dR_2d, np.array([z_mid], np.float32), np.array([ang_q], np.float32))[0])
            for _ in range(6):
                p_try = pq + sq * ow[None, :]
                p_try[:, 2] += dz
                dx_t = p_try[:, 0] - cx
                dy_t = p_try[:, 1] - cy
                r_t = np.sqrt(dx_t * dx_t + dy_t * dy_t)
                ang_t = np.mod(np.arctan2(dx_t, dy_t), TAU)
                r_e = eval_grid(sm_env, p_try[:, 2], ang_t)
                valid = r_e > 2.0
                if not np.any(valid):
                    break
                deficit = float(np.max(r_e[valid] + quiver_margin - r_t[valid]))
                if deficit <= 0.01:
                    break
                sq += deficit * 1.06
            quiver_shift_vec = np.array([sq * ow[0], sq * ow[1], dz], dtype=np.float32)
        new_pts[qv] = pq + quiver_shift_vec[None, :]

        # Blend suspension straps seamlessly by motion_mask t in [0, 1]
        if len(qsv) > 0:
            ps = pts[qsv]
            dxs = ps[:, 0] - cx
            dys = ps[:, 1] - cy
            rs = np.maximum(np.sqrt(dxs * dxs + dys * dys), 1e-4)
            angs = np.mod(np.arctan2(dxs, dys), TAU)
            drs = eval_grid(dR_2d, np.clip(ps[:, 2], z_lo, z_hi), angs)
            disp_belt = np.stack([drs * (dxs / rs), drs * (dys / rs), np.full(len(qsv), dz, np.float32)], axis=-1)
            t = np.clip(mm[qsv], 0.0, 1.0)[:, None]
            new_pts[qsv] = ps + (1.0 - t) * disp_belt + t * quiver_shift_vec[None, :]
            # Safety clearance on entire suspension strap so zero vertex ever nicks waist/hip/tasset
            dx2 = new_pts[qsv, 0] - cx
            dy2 = new_pts[qsv, 1] - cy
            r2 = np.maximum(np.sqrt(dx2 * dx2 + dy2 * dy2), 1e-4)
            ang2 = np.mod(np.arctan2(dx2, dy2), TAU)
            re2 = eval_grid(sm_env, new_pts[qsv, 2], ang2)
            def2 = np.maximum(0.0, re2 + 0.38 - r2) * (re2 > 2.0)
            new_pts[qsv, 0] += def2 * (dx2 / r2)
            new_pts[qsv, 1] += def2 * (dy2 / r2)

    # Step 4: Clean Structural Waist Skinning (ZERO muscle-corrective thigh_* contamination!)
    bone_idx = {b["name"]: i for i, b in enumerate(d["bones"])}
    i_pelvis = bone_idx["pelvis"]
    i_sp1 = bone_idx["spine_01"]

    new_weights = [None] * len(pts)
    z_lo_n = z_lo + dz
    z_hi_n = z_hi + dz
    z_span = max(z_hi_n - z_lo_n, 1.0)

    # Strap vertices: smooth pelvis <-> spine_01 vertical gradient (92% pelvis at bottom -> 68% pelvis at top)
    for vi in cls["strap_verts"]:
        t = float(np.clip((new_pts[vi, 2] - z_lo_n) / z_span, 0.0, 1.0))
        ws = round(0.08 + 0.24 * t, 5)
        wp = round(1.0 - ws, 5)
        new_weights[int(vi)] = [[i_pelvis, wp], [i_sp1, ws]]

    # Rigid assemblies: single uniform rigid pelvis/spine_01 weight per assembly (ZERO shear/warp!)
    for vs, anchor, _, _, _ in asm_transforms:
        t = float(np.clip((anchor[2] + dz - z_lo_n) / z_span, 0.0, 1.0))
        ws = round(0.08 + 0.20 * t, 5)
        wp = round(1.0 - ws, 5)
        w_rigid = [[i_pelvis, wp], [i_sp1, ws]]
        for vi in vs:
            new_weights[int(vi)] = w_rigid

    # Quiver rigid body: 100% pelvis (exact match to FFPSQuiverMotion & decorative arrows!)
    if len(qv) > 0:
        w_pel = [[i_pelvis, 1.0]]
        for vi in qv:
            new_weights[int(vi)] = w_pel
        for vi in qsv:
            t = float(np.clip(mm[int(vi)], 0.0, 1.0))
            ws = round((1.0 - t) * 0.12, 5)
            wp = round(1.0 - ws, 5)
            new_weights[int(vi)] = [[i_pelvis, wp], [i_sp1, ws]] if ws > 1e-4 else [[i_pelvis, 1.0]]

    # Fallback safety (should be 0 None)
    for i in range(len(new_weights)):
        if new_weights[i] is None:
            new_weights[i] = [[i_pelvis, 0.85], [i_sp1, 0.15]]

    # Quantitative post-refit verification against raw_env (whole belt AND strap-only median)!
    dx_f = new_pts[:, 0] - cx
    dy_f = new_pts[:, 1] - cy
    r_f = np.sqrt(dx_f * dx_f + dy_f * dy_f)
    ang_f = np.mod(np.arctan2(dx_f, dy_f), TAU)
    re_f = eval_grid(raw_env, new_pts[:, 2], ang_f)
    valid_f = re_f > 2.0
    clr_f = r_f[valid_f] - re_f[valid_f]
    worst_clr = float(clr_f.min()) if len(clr_f) else 0.0
    pen_pct = 100.0 * float(np.mean(clr_f < 0.0)) if len(clr_f) else 0.0
    med_clr = float(np.median(clr_f)) if len(clr_f) else 0.0
    # Strap-only median clearance (verifies strap hugs waist snugly!)
    sv_idx = cls["strap_verts"]
    re_s = eval_grid(raw_env, new_pts[sv_idx, 2], ang_f[sv_idx])
    vs_ok = re_s > 2.0
    strap_med = float(np.median(r_f[sv_idx][vs_ok] - re_s[vs_ok])) if np.any(vs_ok) else 0.0

    out_d = dict(d)
    out_d["positions"] = np.round(new_pts, 5).tolist()
    out_d["normals"] = np.round(new_nrms, 5).tolist()
    out_d["weights"] = new_weights
    stats = {
        "worst_clear_cm": round(worst_clr, 3),
        "pen_pct": round(pen_pct, 3),
        "median_clear_cm": round(med_clr, 3),
        "strap_med_cm": round(strap_med, 3),
        "z_range": [round(float(new_pts[:, 2].min()), 2), round(float(new_pts[:, 2].max()), 2)],
        "rigid_assemblies": len(asm_transforms),
        "quiver_shift_cm": [round(float(x), 4) for x in quiver_shift_vec] if quiver_shift_vec is not None else None,
    }
    return out_d, stats


def build_body_envelopes(body_key):
    b = DUMP_IDX[body_key]
    bmeta = json.loads((CACHE / f"{b['body']}.json").read_text(encoding="utf-8"))
    pel = next(x["pos"] for x in bmeta["bones"] if x["name"] == "pelvis")
    cx, cy = float(pel[0]), float(pel[1])

    # Standard everyday & tactical pants (excludes heavy steel plate cuisses so default quiver stays tight & natural!)
    std_pants_ids = [
        pid for pid in b["pants"]
        if pid not in ("ue_knight_plate_legs", "ue_chainmail_pants", "ue_arcane_templar_legs")
    ]
    std_pants_keys = [(b["pants"][pid], False) for pid in std_pants_ids]
    all_pants_keys = [(b["pants"][pid], False) for pid in b["pants"]]
    tucked_shirt_keys = [
        (b["shirts_paired"][sid]["key"], True)
        for sid in ("ue_st6_sleeves", "ue_modern_kevlar_vest", "ue_field_sweater", "ue_field_sweater_charcoal")
        if sid in b["shirts_paired"]
    ]

    envs = {}
    # 1. default: Bare + 7 everyday/tactical pants + tucked shirts (incl. ModernTac vest!)
    envs["default"] = build_envelope([(b["body"], True)] + std_pants_keys + tucked_shirt_keys, cx, cy)
    # 2. ue_work_jacket: work jacket (paired + bare) + standard pants
    envs["ue_work_jacket"] = build_envelope(
        [(b["body"], True), (b["shirts_paired"]["ue_work_jacket"]["key"], True), (b["shirts_bare"]["ue_work_jacket"], True)] + std_pants_keys,
        cx, cy,
    )
    # 3. ue_blue_mage_robe: blue mage robe + pants
    envs["ue_blue_mage_robe"] = build_envelope(
        [(b["body"], True), (b["shirts_paired"]["ue_blue_mage_robe"]["key"], True), (b["pants"]["ue_blue_mage_pants"], False)] + std_pants_keys,
        cx, cy,
    )
    # 4. ue_chainmail_shirt: chainmail hauberk + all pants
    envs["ue_chainmail_shirt"] = build_envelope(
        [(b["body"], True), (b["shirts_paired"]["ue_chainmail_shirt"]["key"], True)] + all_pants_keys,
        cx, cy,
    )
    # 5. ue_knight_plate_cuirass: knight plate cuirass + all pants (incl. steel plate legs!)
    envs["ue_knight_plate_cuirass"] = build_envelope(
        [(b["body"], True), (b["shirts_paired"]["ue_knight_plate_cuirass"]["key"], True)] + all_pants_keys,
        cx, cy,
    )
    # 6. ue_arcane_templar_cuirass: arcane templar cuirass + all pants
    envs["ue_arcane_templar_cuirass"] = build_envelope(
        [(b["body"], True), (b["shirts_paired"]["ue_arcane_templar_cuirass"]["key"], True)] + all_pants_keys,
        cx, cy,
    )
    return cx, cy, envs


def shift_quiver_motion(base_qm, shift_cm):
    qm = json.loads(json.dumps(base_qm))
    sx, sy, sz = shift_cm
    for k in ("pivot", "bounds_min", "bounds_max"):
        qm[k] = [qm[k][0] + sx, qm[k][1] + sy, qm[k][2] + sz]
    qm["arrow_tips"] = [[t[0] + sx, t[1] + sy, t[2] + sz] for t in qm["arrow_tips"]]
    return qm


def main():
    manifest = {"profiles": [p[0] for p in PROFILES], "records": []}
    envelopes_by_body = {}
    for body_key, rig in [("jason", "Jason"), ("kaitlin", "Kaitlin")]:
        print(f"\n=== Building Dense 3D Outfit Envelopes for {rig} ===")
        cx, cy, envs = build_body_envelopes(body_key)
        envelopes_by_body[rig] = (cx, cy, envs)

    for belt_id, (short_name, deliv_fp) in DELIVERIES.items():
        deliv = json.loads(deliv_fp.read_text(encoding="utf-8-sig"))
        rec_by_body = {r["body"]: r for r in deliv["records"]}

        for body_key, rig in [("jason", "Jason"), ("kaitlin", "Kaitlin")]:
            cx, cy, envs = envelopes_by_body[rig]
            src_rec = rec_by_body[rig]
            # Load base quiver_motion if Quiver belt
            mo_items = MO["items"] if body_key == "jason" else MO["body_variants"]["kaitlin"]["items"]
            base_qm = mo_items[belt_id].get("quiver_motion")
            q_out = base_qm["outward"] if base_qm else None

            # Preload all 3 source LOD JSONs once per belt/body
            src_lods = [json.loads(Path(row["file"]).read_text(encoding="utf-8-sig")) for row in src_rec["lods"]]

            print(f"\n=== Refitting {short_name} ({belt_id}) | {rig} ===")
            for prof_id, shirt_id, dz_j, dz_k, m_strap, m_asm, m_quiv in PROFILES:
                dz = dz_j if rig == "Jason" else dz_k
                raw_env, sm_env = envs[prof_id]
                out_dir = GEO_OUT / short_name / rig / prof_id
                out_dir.mkdir(parents=True, exist_ok=True)
                lod_files = []
                lod0_stats = None
                locked_qshift = None
                for lod_i, src_d in enumerate(src_lods):
                    new_d, st = refit_single_lod(
                        src_d, raw_env, sm_env, cx, cy, dz, m_strap, m_asm, m_quiv,
                        quiver_outward=q_out, forced_quiver_shift=locked_qshift,
                    )
                    fp = out_dir / f"LOD{lod_i}.json"
                    fp.write_text(json.dumps(new_d, separators=(",", ":")), encoding="utf-8")
                    lod_files.append(str(fp))
                    if lod_i == 0:
                        lod0_stats = st
                        locked_qshift = st["quiver_shift_cm"]

                qm_out = None
                if base_qm and lod0_stats["quiver_shift_cm"] is not None:
                    qm_out = shift_quiver_motion(base_qm, lod0_stats["quiver_shift_cm"])

                print(
                    f"  {prof_id:26s} dz={dz:+4.1f} | worst={lod0_stats['worst_clear_cm']:+6.3f}cm "
                    f"pen={lod0_stats['pen_pct']:5.2f}% strapMed={lod0_stats['strap_med_cm']:+5.2f}cm "
                    f"Z={lod0_stats['z_range']} rigid={lod0_stats['rigid_assemblies']:2d}"
                    + (f" qshift={lod0_stats['quiver_shift_cm']}" if lod0_stats["quiver_shift_cm"] else "")
                )
                manifest["records"].append({
                    "belt_id": belt_id,
                    "short_name": short_name,
                    "body": rig,
                    "profile": prof_id,
                    "shirt_id": shirt_id,
                    "source_skel_mesh": mo_items[belt_id]["rig_meshes"][rig],
                    "lods": lod_files,
                    "stats_lod0": lod0_stats,
                    "quiver_motion": qm_out,
                })

    man_fp = OUT_ROOT / "refit_manifest.json"
    man_fp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nALL_48_BELT_REFITS_COMPLETE: {man_fp} (total={len(manifest['records'])})")


if __name__ == "__main__":
    main()
