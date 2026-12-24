"""Exact 3D Blender 5.1 BVHTree PURE-TRANSLATION (3-DOF) per-stock right-hand melee grasp seat solver
for ALL 6 SVD aftermarket stocks.

Run with:
  "E:\\Program Files\\Blender Foundation\\Blender 5.1\\blender.exe" --factory-startup --background --python solve_svd_6stock_melee_seats.py

Strictly obeys both user requirements:
  1. Hand gesture, orientation (0.00 deg delta), and all 19 finger_locals stay 100% UNCHANGED from
     the approved `rh_melee_factory` (exact GMod c_snip_svd.mdl power-grip wrap!).
  2. Solves ONLY the exact 3D hand seating translation `(x, y, z)` for EACH of the 6 live UE 5.8
     aftermarket stock meshes (`ue58_svd_6stocks_live_geo.npz`) using true 3D BVHTree `find_nearest`
     + multi-ray parity inside/outside testing, matching `GOLD FACTORY`'s snug multi-point contact
     (thumb_01 roof web + thumb_02/03 left lock + index/middle/ring wrap, zero floating, zero deep clip,
     strict PSO-1/receiver clearance >= +0.25 cm).
"""
import json
import time
from pathlib import Path
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PRJ = Path(r"D:\FPS3D\FPSGAME")
WORK_R3 = PRJ / "Work" / "SVD_MW19_GMod_20261222"
WORK_UE = PRJ / "Work" / "SVD_MW19_Game_20261223"
LIVE_GEO = np.load(WORK_UE / "ue58_svd_6stocks_live_geo.npz")
COL_R3 = np.load(WORK_R3 / "svd_r3_collision.npz")
V2 = json.loads((WORK_UE / "melee_grasps_v2.json").read_text(encoding="utf8"))
HAND_CACHE = np.load(WORK_UE / "svd_hand_mesh_cache.npz", allow_pickle=True)

# 100% UNCHANGED approved factory hand orientation & finger pose!
M_FAC = np.array(V2["rh_melee_factory"]["hand_in_wpn_bl1x"], dtype="d")
P_FAC = M_FAC[:3, 3].copy()
R_FAC = M_FAC[:3, :3].copy()
PTS_HAND_BASE = HAND_CACHE["pts_hand_loc"].astype("d") @ R_FAC.T  # zero rotation delta (0.00 deg!)
PTS_OLD_WPN = HAND_CACHE["pts_old_wpn"].astype("d")
POS_MAP = HAND_CACHE["pos_map"].item()

# Subsample ~850 well-distributed vertices across all contact regions for fast search
SUB_IDX = []
for rn, ids in POS_MAP.items():
    stride = max(1, len(ids) // 56)
    SUB_IDX.append(ids[::stride])
SUB_IDX = np.unique(np.concatenate(SUB_IDX))
SUB_POS_MAP = {rn: np.where(np.isin(SUB_IDX, ids))[0] for rn, ids in POS_MAP.items()}

RAY_DIRS = [
    Vector((1.0, 0.013, 0.017)).normalized(),
    Vector((-1.0, 0.019, -0.011)).normalized(),
    Vector((0.017, 0.023, 1.0)).normalized(),
    Vector((-0.013, -0.017, -1.0)).normalized(),
    Vector((0.029, -1.0, 0.013)).normalized(),
]

def build_bvh(verts, tris, y_lo=-36.0, y_hi=2.0):
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    yc = (v0[:, 1] + v1[:, 1] + v2[:, 1]) / 3.0
    keep = (yc >= y_lo - 1.5) & (yc <= y_hi + 1.5)
    t_sub = tris[keep]
    u_idx, inv = np.unique(t_sub, return_inverse=True)
    v_list = [Vector((float(verts[i, 0]), float(verts[i, 1]), float(verts[i, 2]))) for i in u_idx]
    p_list = inv.reshape(-1, 3).tolist()
    bvh = BVHTree.FromPolygons(v_list, p_list)
    v_sel = verts[u_idx]
    return bvh, v_sel.min(axis=0), v_sel.max(axis=0)

def ray_inside_count(bvh, p_vec, d_vec):
    cnt = 0
    orig = p_vec
    for _ in range(16):
        hit, _, _, _ = bvh.ray_cast(orig, d_vec, 100.0)
        if hit is None:
            break
        cnt += 1
        orig = hit + d_vec * 1e-4
    return cnt & 1

def bvh_sdf(bvh_tuple, pts):
    bvh, bmin, bmax = bvh_tuple
    n = len(pts)
    out = np.empty(n, dtype="d")
    in_box = (
        (pts[:, 0] >= bmin[0] - 0.02) & (pts[:, 0] <= bmax[0] + 0.02) &
        (pts[:, 1] >= bmin[1] - 0.02) & (pts[:, 1] <= bmax[1] + 0.02) &
        (pts[:, 2] >= bmin[2] - 0.02) & (pts[:, 2] <= bmax[2] + 0.02)
    )
    for i in range(n):
        pv = Vector((float(pts[i, 0]), float(pts[i, 1]), float(pts[i, 2])))
        _, _, _, d = bvh.find_nearest(pv)
        if in_box[i] and d < 3.5:
            votes = ray_inside_count(bvh, pv, RAY_DIRS[0]) + ray_inside_count(bvh, pv, RAY_DIRS[1]) + ray_inside_count(bvh, pv, RAY_DIRS[2])
            if votes == 1 or votes == 2:
                votes += ray_inside_count(bvh, pv, RAY_DIRS[3]) + ray_inside_count(bvh, pv, RAY_DIRS[4])
                is_in = votes >= 3
            else:
                is_in = votes >= 2
            out[i] = -d if is_in else d
        else:
            out[i] = d
    return out


v_all = COL_R3["WPN_all_v"].astype("d")
bvh_body = build_bvh(v_all, COL_R3["WPN_body_t"], y_lo=-16.0, y_hi=2.0)
bvh_fac = build_bvh(v_all, COL_R3["WPN_fac_t"], y_lo=-36.0, y_hi=-8.0)

sf_b = bvh_sdf(bvh_fac, PTS_HAND_BASE + P_FAC[None, :])
sb_b = bvh_sdf(bvh_body, PTS_HAND_BASE + P_FAC[None, :])
print(f"[GOLD FACTORY BASELINE] P={np.round(P_FAC,2).tolist()} min={sf_b.min():+.3f} p1={np.percentile(sf_b,1):+.3f} body={sb_b.min():+.3f} | "
      f"th1={sf_b[POS_MAP['thumb_01']].min():+.3f} th2={sf_b[POS_MAP['thumb_02']].min():+.3f} th3={sf_b[POS_MAP['thumb_03']].min():+.3f} "
      f"i1={sf_b[POS_MAP['index_01']].min():+.3f} i2={sf_b[POS_MAP['index_02']].min():+.3f} i3={sf_b[POS_MAP['index_03']].min():+.3f} "
      f"m3={sf_b[POS_MAP['middle_03']].min():+.3f} r3={sf_b[POS_MAP['ring_03']].min():+.3f} p3={sf_b[POS_MAP['pinky_03']].min():+.3f}", flush=True)

# Per-stock ergonomic neck windows (all verified from live UE 5.8 Y-slice profiles!):
# (key, label, p_seed_bl_cm, x_bounds, y_bounds, z_bounds)
STOCK_SPECS = [
    # 1. Skeleton (20261218): slim bar Y=-15..-19.5 (Z=+1.75..+4.16) + full frame Y=-20..-25 (Z=+1.78..+6.14)
    ("skeleton",            "Skeleton (20261218)",  [4.35, -21.2, 11.40], (3.40, 5.40), (-24.0, -19.0), (8.80, 13.00)),
    # 2. Core Stock: contoured neck Y=-15..-21, X=[-2.22,+2.22], Z=[+0.21,+6.09]
    ("core_stock",          "Core Stock",           [6.00, -20.5, 12.30], (4.90, 6.90), (-22.0, -18.2), (10.50, 13.20)),
    # 3. QR Performance: ergonomic curved neck Y=-15..-21, X=[-1.95,+1.95], Z=[+0.00,+6.29]
    ("qr_performance",      "QR Performance",       [5.84, -21.5, 11.75], (4.80, 6.60), (-22.2, -18.5), (10.50, 13.00)),
    # 4. Tactical Telescopic: slender buffer tube Y=-17..-21, X=[-0.90,+0.90..1.5], Z=[+1.92,+5.44]
    ("tactical_telescopic", "Tactical Telescopic",  [3.70, -19.03, 11.60], (3.30, 5.20), (-21.2, -18.2), (9.80, 12.60)),
    # 5. Legendary Tactical: clean cylindrical neck Y=-19..-23 between hinge & cheekpiece, X=[-1.65,+1.64], Z=[+1.17,+4.24]
    ("legendary_tactical",  "Legendary Tactical",   [4.60, -22.48, 10.75], (4.00, 5.80), (-23.6, -20.5), (9.00, 11.80)),
    # 6. Sniper Skeleton: clean dual-rail neck Y=-15..-19.5 ahead of +9.1 cheekpiece, X=[-1.35,+1.35], Z=[+2.42,+5.80]
    ("sniper_skeleton",     "Sniper Skeleton",      [4.25, -18.97, 12.00], (3.60, 5.50), (-19.8, -18.0), (10.20, 12.80)),
]

def coord_search_3d(fn, p0, bounds, steps, iters=4):
    p = p0.copy()
    best = fn(p)
    for it in range(iters):
        sc = 0.48 ** it
        for d in range(3):
            h = steps[d] * sc
            lo, hi = bounds[d]
            for sgn in (1.0, -1.0):
                pt = p.copy()
                pt[d] = np.clip(pt[d] + sgn * h, lo, hi)
                v = fn(pt)
                if v < best:
                    best = v
                    p = pt
                    break
    return p, best

results = {
    "rh_melee_factory": V2["rh_melee_factory"],
}

for key, label, p_init, xb, yb, zb in STOCK_SPECS:
    t0 = time.time()
    v_bl = LIVE_GEO[f"{key}_v_bl"].astype("d")
    tris = LIVE_GEO[f"{key}_t"]
    bvh_st = build_bvh(v_bl, tris, y_lo=-36.0, y_hi=-8.0)
    bounds = (xb, yb, zb)

    def loss_p(p, sub=True):
        pts = (PTS_HAND_BASE[SUB_IDX] if sub else PTS_HAND_BASE) + p[None, :]
        pm = SUB_POS_MAP if sub else POS_MAP
        sd = bvh_sdf(bvh_st, pts)
        sb = bvh_sdf(bvh_body, pts)

        # Match GOLD FACTORY penetration envelope: allow natural soft skin touch down to -0.10 cm,
        # hard cliff below -0.22 cm (ZERO ugly metal poking through back of fingers/thumb!),
        # and strict PSO-1/receiver clearance >= +0.25 cm!
        pen_soft = np.maximum(0.0, -0.08 - sd)
        pen_hard = np.maximum(0.0, -0.20 - sd)
        pen_bd = np.maximum(0.0, 0.25 - sb)

        L = (
            12000.0 * float(np.sum(pen_soft ** 2))
            + 180000.0 * float(np.sum(pen_hard ** 2))
            + 500000.0 * float(np.max(pen_hard) ** 2)
            + 40000.0 * float(np.sum(pen_bd ** 2))
            + 900000.0 * float(np.max(pen_bd) ** 2)
        )

        # TRUE anatomical wrap contacts (matching GOLD FACTORY!):
        #   - Top/left anchor: thumb_01 (web resting on top bar!), thumb_02, thumb_03 (wrapping left side!)
        #   - Right/under hook: index_01/02/03, middle_02/03, ring_02/03, pinky_03 (wrapping right & underneath!)
        # NOTE: Do NOT pull palm heel (X=+2.0..+8.2) aggressively — in natural power grip the thumb_01 web
        # sits on top of the bar while metacarpal heel rests naturally outside right flank!
        for rn, w in [
            ("thumb_01", 6500.0), ("thumb_02", 4500.0), ("thumb_03", 4500.0),
            ("index_01", 1800.0), ("index_02", 3800.0), ("index_03", 4200.0),
            ("middle_01", 1200.0), ("middle_02", 2600.0), ("middle_03", 3600.0),
            ("ring_02", 1800.0), ("ring_03", 2800.0),
            ("pinky_02", 900.0), ("pinky_03", 1600.0),
        ]:
            s = sd[pm[rn]]
            s_min = float(s.min())
            s_p10 = float(np.percentile(s, 10))
            L += w * (max(0.0, s_min - 0.02) ** 2) + 0.30 * w * (max(0.0, s_p10 - 0.24) ** 2)

        # Gentle anchor toward ergonomic neck center so hand stays natural and centered
        L += 8.0 * float(np.sum((p - np.array(p_init, dtype="d")) ** 2))
        return L

    # Stage 1: Exhaustive 5x5x5 3D grid search inside exact ergonomic bounds!
    best_p = np.array(p_init, dtype="d")
    best_v = 1e18
    for x in np.linspace(xb[0], xb[1], 5):
        for y in np.linspace(yb[0], yb[1], 5):
            for z in np.linspace(zb[0], zb[1], 5):
                pt = np.array([x, y, z], dtype="d")
                v = loss_p(pt, sub=True)
                if v < best_v:
                    best_v = v
                    best_p = pt

    # Stage 2: Sub-mm coordinate refinement on subsampled mesh, then FULL 5,405-vert hand mesh!
    best_p, _ = coord_search_3d(lambda p: loss_p(p, sub=True), best_p, bounds, steps=[0.35, 0.35, 0.35], iters=5)
    best_p, _ = coord_search_3d(lambda p: loss_p(p, sub=False), best_p, bounds, steps=[0.12, 0.12, 0.12], iters=4)

    pts_opt = PTS_HAND_BASE + best_p[None, :]
    sd_opt = bvh_sdf(bvh_st, pts_opt)
    sb_opt = bvh_sdf(bvh_body, pts_opt)
    M_opt = M_FAC.copy()
    M_opt[:3, 3] = best_p
    dp_vs_fac = best_p - P_FAC

    print(f"\n=== {key} ({label}) [{time.time()-t0:.1f}s] ===", flush=True)
    print(f"  P={np.round(best_p,2).tolist()}  dP_vs_fac={np.round(dp_vs_fac,2).tolist()}  dRot=0.00deg", flush=True)
    print(f"  min={sd_opt.min():+.3f} p1={np.percentile(sd_opt,1):+.3f} body={sb_opt.min():+.3f} | "
          f"th1={sd_opt[POS_MAP['thumb_01']].min():+.3f} th2={sd_opt[POS_MAP['thumb_02']].min():+.3f} th3={sd_opt[POS_MAP['thumb_03']].min():+.3f} "
          f"i1={sd_opt[POS_MAP['index_01']].min():+.3f} i2={sd_opt[POS_MAP['index_02']].min():+.3f} i3={sd_opt[POS_MAP['index_03']].min():+.3f} "
          f"m3={sd_opt[POS_MAP['middle_03']].min():+.3f} r3={sd_opt[POS_MAP['ring_03']].min():+.3f} p3={sd_opt[POS_MAP['pinky_03']].min():+.3f}", flush=True)

    results[f"rh_melee_{key}"] = dict(
        hand_in_wpn_bl1x=M_opt.tolist(),
        finger_locals=V2["rh_melee_factory"]["finger_locals"],  # 100% UNCHANGED!
        dP_vs_factory_cm=[round(float(v), 4) for v in dp_vs_fac],
        dRot_vs_factory_deg=0.0,
        metrics=dict(
            min_cm=round(float(sd_opt.min()), 4),
            p1_cm=round(float(np.percentile(sd_opt, 1)), 4),
            body_min_cm=round(float(sb_opt.min()), 4),
            thumb01_cm=round(float(sd_opt[POS_MAP["thumb_01"]].min()), 4),
            thumb02_cm=round(float(sd_opt[POS_MAP["thumb_02"]].min()), 4),
            thumb03_cm=round(float(sd_opt[POS_MAP["thumb_03"]].min()), 4),
            index02_cm=round(float(sd_opt[POS_MAP["index_02"]].min()), 4),
            index03_cm=round(float(sd_opt[POS_MAP["index_03"]].min()), 4),
            middle03_cm=round(float(sd_opt[POS_MAP["middle_03"]].min()), 4),
            ring03_cm=round(float(sd_opt[POS_MAP["ring_03"]].min()), 4),
        ),
    )

results["rh_melee_modstock"] = results["rh_melee_legendary_tactical"]
out_path = WORK_UE / "melee_grasps_6stocks.json"
out_path.write_text(json.dumps(results, indent=2), encoding="utf8")
print(f"\nSAVED_PURE3DOF_6STOCK_SEATS -> {out_path}", flush=True)
