"""QJB-201 V3 AAA Upgrade | Step 1B: Neat High-Utilization 4K UV Pack + MikkTSpace + Embree 10-Map Bake for Hero Stock & Rear Grip."""
import os, sys, math, subprocess
from pathlib import Path
import numpy as np

sys.dont_write_bytecode = True
TOOL = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL))
sys.path.insert(0, r"F:\FPSGAMEData\Caches\Authoring\Weapons\RedLaser_20261219\py")

from lmg201_v3_uv_packer import unwrap_and_pack_npz, unroll_cyl_wall, unit, per_face
from lmg201_v3_baker import bake_full_10map_pbr

BL = r"E:\Program Files\Blender Foundation\Blender 5.1\blender.exe"
WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_V3_20261221")
TEX_ROOT  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_V3_20261221\Textures")
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\LMG201Upgrade_V3_20261221")
REV_ROOT.mkdir(parents=True, exist_ok=True)


def run_mikk(work_dir):
    cmd = [BL, "--background", "--factory-startup", "--python", str(TOOL / "lmg201_v3_mikk.py"), "--", str(work_dir)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-1200:], r.stderr[-1200:])
        raise RuntimeError(f"Mikk failed on {work_dir}")
    for line in r.stdout.splitlines():
        if "MIKK_OK" in line:
            print(" ", line, flush=True)


def grip_local_transform(P, rec):
    """Map WPN_root mm -> Grip-local (X_side, Y_fwd, Z_spine) along exact 20.47-deg grip spine!"""
    if not rec.get("grip_local", 0):
        return P
    P_TOP = np.array([0.80, 10.8, -22.0], dtype=np.float64)
    P_BOT = np.array([0.80, 37.3, -93.0], dtype=np.float64)
    U_AX  = (P_BOT - P_TOP) / np.linalg.norm(P_BOT - P_TOP)
    U_FWD = np.array([0.0, U_AX[2], -U_AX[1]], dtype=np.float64)
    if U_FWD[1] > 0:
        U_FWD = -U_FWD
    U_FWD /= np.linalg.norm(U_FWD)
    U_LAT = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    R = np.vstack([U_LAT, U_FWD, U_AX])
    return (P - P_TOP[None, :]) @ R.T


def grip_custom_charts(label, rec, P_use, F, ids, scale, add_chart):
    """Unwrap GRP_GripShell into 2 compact rectilinear halves (Port +X and Stbd -X) with ZERO +-pi wrap tear!"""
    if label != "GRP_GripShell":
        return False
    V = P_use[F[ids]]
    nn = unit(per_face(V))
    k_wall = np.abs(nn[:, 2]) < 0.72
    if k_wall.any():
        w_ids = ids[k_wall]
        V_w = P_use[F[w_ids]]
        xc = V_w[:, :, 0].mean(axis=1)
        rad = float(np.median(np.hypot(V_w[:, :, 0], V_w[:, :, 1])))
        # Port (+X): atan2(y, +x) strictly in ~[-pi/2, +pi/2], ZERO branch cut!
        # Stbd (-X): -atan2(y, -x) strictly in ~[-pi/2, +pi/2], exact positive-Jacobian mirror, ZERO branch cut!
        for is_port in (True, False):
            mask = (xc >= 0.0) if is_port else (xc < 0.0)
            if mask.any():
                s_ids = w_ids[mask]
                Vs = P_use[F[s_ids]]
                if is_port:
                    ang = np.arctan2(Vs[:, :, 1], Vs[:, :, 0])
                else:
                    ang = -np.arctan2(Vs[:, :, 1], -Vs[:, :, 0])
                q = np.stack([ang * rad, Vs[:, :, 2]], axis=2)
                add_chart(s_ids, q, scale, max_aspect=None)
    # Bottom cap (visible) & top cap (buried inside receiver)
    k_cap = ~k_wall
    if k_cap.any():
        c_ids = ids[k_cap]
        V_c = P_use[F[c_ids]]
        zc = V_c[:, :, 2].mean(axis=1)
        for mask, w_fac in ((zc > 60.0, 0.72), (zc <= 60.0, 0.22)):
            if mask.any():
                s_ids = c_ids[mask]
                q = P_use[F[s_ids]][:, :, :2]
                add_chart(s_ids, q, scale * w_fac, max_aspect=None)
    return True


def _smoothstep_np(e0, e1, x):
    t = np.clip((x - e0) / max(1e-9, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def grip_diamond_post(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes):
    """Synthesize razor-sharp 4K analytical 45-deg truncated pyramidal micro-diamond checkering inside
    the rounded-corner ('圆边', R=7.8mm) window aligned 100% to the grip's true 20.47-deg rake!"""
    P_TOP = np.array([0.80, 10.8, -22.0], dtype=np.float32)
    P_BOT = np.array([0.80, 37.3, -93.0], dtype=np.float32)
    U_AX  = (P_BOT - P_TOP) / np.linalg.norm(P_BOT - P_TOP)
    U_FWD = np.array([0.0, U_AX[2], -U_AX[1]], dtype=np.float32)
    if U_FWD[1] > 0:
        U_FWD = -U_FWD
    U_FWD /= np.linalg.norm(U_FWD)

    pos = S[:, :, 0:3]
    wn_x = np.abs(S[:, :, 3])
    rel = pos - P_TOP[None, None, :]
    s_ax = rel[:, :, 0] * U_AX[0] + rel[:, :, 1] * U_AX[1] + rel[:, :, 2] * U_AX[2]
    s_ch = rel[:, :, 0] * U_FWD[0] + rel[:, :, 1] * U_FWD[1] + rel[:, :, 2] * U_FWD[2]

    # EXACT matching 2D rounded-stadium SDF (R=7.8mm rounded corners, aligned to 20.47-deg rake & palm taper!)
    t_tap = np.clip(s_ax / np.float32(75.8), 0.0, 1.0)
    hy = np.float32(13.8) + np.float32(1.4) * t_tap
    r_cor = np.float32(7.8)
    qx = np.abs(s_ax - np.float32(37.5)) - (np.float32(30.5) - r_cor)
    qy = np.abs(s_ch)                    - (hy - r_cor)
    d_sdf = np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0) - r_cor

    # Smooth rounded 1.2mm perimeter shadow gutter inside recessed rounded window!
    is_poly = (M == 6) | (M == 7) | (M == 16)
    inner_m = (1.0 - _smoothstep_np(-2.3, -1.2, d_sdf)) * _smoothstep_np(0.68, 0.80, wn_x) * is_poly.astype(np.float32)

    if np.any(inner_m > 0.01):
        pitch = np.float32(1.30)  # fine tactile Type-20 1.30mm diamond pitch (~35 px/diamond!)
        u_d = (s_ax + s_ch) / pitch
        v_d = (s_ax - s_ch) / pitch
        tu = 1.0 - 2.0 * np.abs((u_d - np.floor(u_d)) - 0.5)
        tv = 1.0 - 2.0 * np.abs((v_d - np.floor(v_d)) - 0.5)
        pyr = np.minimum(tu, tv)
        pyr_t = np.minimum(1.0, pyr / 0.82)

        # Crisp 0.54mm truncated pyramidal diamonds -> razor-sharp 45-deg facet normals!
        micro_h = micro_h + np.float32(0.54) * pyr_t * inner_m

        val = np.power(np.clip(1.0 - pyr_t, 0.0, 1.0), 1.40) * inner_m
        crown = np.clip((pyr_t - 0.86) / 0.14, 0.0, 1.0) * inner_m

        ao_full *= (1.0 - 0.48 * val)
        rgb *= (1.0 - 0.55 * val)[:, :, None]
        rgb += (0.0110 * crown)[:, :, None]  # crisp specular diamond tips!
        rough = np.clip(rough + 0.24 * val - 0.14 * crown, 0.18, 0.95)
        M = np.where((val > 0.45) & (inner_m > 0.5), np.uint8(7), M)

    return rgb, rough, metal, micro_h, M


def stock_tactical_post(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes):
    """Add authentic VKT-68S / Panel E industrial stock details:
    1) Coarser directional tactile overmold stipple strictly on MAT_NYLON_CHEEK (Cheek Riser Saddle)
    2) Subtle crisp laser-etched LOP position index ticks (1..4) along the front steel telescoping collar!"""
    pos = S[:, :, 0:3]
    px, py, pz = pos[:, :, 0], pos[:, :, 1], pos[:, :, 2]
    wn_x = np.abs(S[:, :, 3])

    # Coarser micro-pebble contrast on Cheek Riser (MAT_NYLON_CHEEK=16) so cheek pad reads tactile & distinct!
    is_chk = (M == 16).astype(np.float32)
    if np.any(is_chk > 0.5):
        # Fine 0.55mm world-space tactical cheek stipple grid
        st = (np.sin(py * (math.tau / 0.55)) * np.cos((px + pz) * (math.tau / 0.55))
              + 0.5 * np.sin((py - pz) * (math.tau / 0.85)))
        micro_h = micro_h + is_chk * st.astype(np.float32) * np.float32(0.014)

    # Crisp laser-etched index ticks on steel lower rail side channel (Y=104..160, Z=21.5..25.5)
    is_rail = (M == 2) & (wn_x > 0.72) & (py >= 103.0) & (py <= 162.0) & (pz >= 21.8) & (pz <= 25.0)
    if np.any(is_rail):
        # Align tick lines directly above the 8 rail teeth (ty = 104.5 + k*7.6)!
        rel_t = (py - 104.5) / 7.6
        frac = np.abs((rel_t - np.round(rel_t)))
        tick = (is_rail & (frac < 0.055) & (pz >= 22.4) & (pz <= 24.4)).astype(np.float32)
        rgb = rgb * (1.0 - tick[:, :, None] * 0.70) + np.array([0.28, 0.295, 0.315], np.float32) * (tick[:, :, None] * 0.70)
        rough = rough * (1.0 - tick * 0.4) + 0.42 * (tick * 0.4)
        metal = metal * (1.0 - tick * 0.65)

    return rgb, rough, metal, micro_h, M


def stock_custom_charts(label, rec, P_use, F, ids, scale, add_chart):
    """Unwrap STK_CheekRiser cleanly into seamless top/side saddle shell (seam along hidden underside!)."""
    if label != "STK_CheekRiser":
        return False
    V = P_use[F[ids]]
    nn = unit(per_face(V))
    k_wall = np.abs(nn[:, 1]) < 0.78
    if k_wall.any():
        w_ids = ids[k_wall]
        # Seam directly at bottom (-Z -> angle = -pi/2 in (X,Z) plane!) so top comb & both flanks are 100% seamless!
        q = unroll_cyl_wall(P_use[F[w_ids]], ax=1, center_uv=(0.80, 46.0), seam_angle=-math.pi * 0.5)
        add_chart(w_ids, q, scale, max_aspect=None)
    k_cap = ~k_wall
    if k_cap.any():
        c_ids = ids[k_cap]
        V_c = P_use[F[c_ids]]
        yc = V_c[:, :, 1].mean(axis=1)
        for mask in (yc < 230.0, yc >= 230.0):
            if mask.any():
                s_ids = c_ids[mask]
                q = P_use[F[s_ids]][:, :, [0, 2]]
                add_chart(s_ids, q, scale * 0.65, max_aspect=None)
    return True


def main():
    mode = sys.argv[1].lower() if len(sys.argv) > 1 else "all"

    # --- 1. HERO FACTORY STOCK ---
    if mode in ("all", "stock"):
        w_stk = WORK_ROOT / "FactoryStock"
        unwrap_and_pack_npz(
            w_stk, "FactoryStock", gap=7,
            custom_chart_fn=stock_custom_charts,
            proof_png=REV_ROOT / "UV_01_FactoryStock_4K.png",
            use_nest=True,
        )
        run_mikk(w_stk)
        bake_full_10map_pbr(
            w_stk, TEX_ROOT / "FactoryStock", "FactoryStock",
            N=4096, ao_dist=18.0, ao_samples=20, seed=20101,
            custom_post_fn=stock_tactical_post,
        )

    # --- 2. HERO FACTORY REAR GRIP ---
    if mode in ("all", "grip"):
        w_grp = WORK_ROOT / "FactoryRearGrip"
        unwrap_and_pack_npz(
            w_grp, "FactoryRearGrip", gap=7,
            custom_transform_fn=grip_local_transform,
            custom_chart_fn=grip_custom_charts,
            proof_png=REV_ROOT / "UV_02_FactoryRearGrip_4K.png",
            use_nest=True,
        )
        run_mikk(w_grp)
        bake_full_10map_pbr(
            w_grp, TEX_ROOT / "FactoryRearGrip", "FactoryRearGrip",
            N=4096, ao_dist=14.0, ao_samples=20, seed=20102,
            valley_parts={"GRP_GripShell"},
            custom_post_fn=grip_diamond_post,
        )
    print("\nHEROES_UV_AND_10MAP_4K_PBR_DONE!", flush=True)


if __name__ == "__main__":
    main()
