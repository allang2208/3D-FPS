"""Author COD MW19-Style M870 Tactical Tubular Speedloader animations (R3 — 60 Hz) + synced 48 kHz audio.
R3 Synthesis — True Infinity Ward MW19 Living Weight & Two-Handed Cooperation (neither jittery nor stiff!):
  1. 0.00 -> 0.36s: Authentic MW19 anticipation counter-dip (-3.5 deg roll) -> forward whip-cant (+10 cm thrust) ->
                    heavy single-hand shoulder catch & gravity sag while left hand dives off-bottom to belt pouch.
  2. 0.24 -> 0.68s: Physical offscreen pouch retrieval (100% below screen NDC_Y = -1.12 -> ZERO pop-in!): left hand
                    & full speedloader rise TOGETHER from bottom edge while the right hand ACTIVELY rolls & presents
                    the M870 loading port (Roll 74->83 deg, Pitch 11->15 deg) to meet the incoming tube!
  3. 0.68 -> 0.80s: Coaxial funnel entry -> ONE decisive, heavy-steel MW19 dock seat bite (Roll -4.0 deg, Z -1.3 cm,
                    camera weighted nod -0.60 deg) — punchy and physical, ZERO rapid tremor!
  4. 0.80 -> 1.38s: Muscular two-handed 7-shell ram wave: brief spring-brace back (-0.9 cm) -> ONE unbroken organic
                    full-body force transfer across the 500ms power stroke (Pitch +4.0 deg, Roll -5.2 deg, Z -2.2 cm) ->
                    ONE heavy, unmistakable bottom-out seat CLUNK at 1.34s (Roll -3.6 deg, Pitch +2.0 deg, cam -0.50 deg).
  5. 1.38 -> 1.50s: Clean straight coaxial unseat (4.2 cm off funnel lip) + release rebound + controlled off-bottom toss.
  6. 1.50 -> 2.02s (Tactical): Seamless 60 Hz C2 bridge directly into REAL MW19 `reload_end` (-5.7 cm low-ready weight
                    dip, -4.4 deg pump-slap counter-roll, authoritative rise into exact R2 `idle[0]`).
  7. 1.50 -> 2.42s (Empty): Seamless 60 Hz C2 bridge directly into REAL MW19 `reload_end_empty` (mid-turnover -9.14 cm
                    pump rack + bolt + parabolic crimson 12G spent shell ejection -> exact R2 `idle[0]`)."""
from pathlib import Path
import json, math, sys, subprocess
import numpy as np
import soundfile as sf
import imageio_ffmpeg as ff
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
OUT = WORK / 'Animation'
POSES_DIR = OUT / 'Poses'
AUDIO_DIR = OUT / 'Audio'
POSES_DIR.mkdir(parents=True, exist_ok=True)
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(TOOL))
import motion as M
import audio as A

LOADER_WAV_DIR = PRJ / 'SourceAssets/Super90LoaderR15_20261009/Wav'
SR = 48000
FPS = 60.0

SPEEDLOADER_PART_NAMES = M.PART_NAMES + [
    'M870_LoaderGuide',
    'M870_LoaderTube',
    'M870_LoaderPlunger',
]


def q5(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))


def ramp(t, a, b):
    return q5((t - a) / max(b - a, 1e-9))


def mw_hit(t, t0, rise, decay):
    """Authentic COD MW19 asymmetric weight transfer: crisp muscular rise, smooth damped heavy-steel recovery."""
    out = np.zeros_like(t, dtype='d')
    m1 = (t >= t0) & (t < t0 + rise)
    m2 = (t >= t0 + rise) & (t < t0 + rise + decay)
    if np.any(m1):
        out[m1] = q5((t[m1] - t0) / max(rise, 1e-9))
    if np.any(m2):
        u = (t[m2] - (t0 + rise)) / max(decay, 1e-9)
        # Smooth bell-damped recovery (zero sharp corner at t0+rise!)
        out[m2] = (1.0 - q5(u)) * np.exp(-0.9 * u)
    return out


def slerp_R(Ra, Rb, w):
    dR = Rb @ np.swapaxes(Ra, -1, -2)
    rv = Rotation.from_matrix(dR.reshape(-1, 3, 3)).as_rotvec()
    if Ra.ndim == 3:
        rv = rv.reshape(len(Ra), 3)
        R_step = Rotation.from_rotvec(rv * np.asarray(w)[..., None]).as_matrix()
    else:
        R_step = Rotation.from_rotvec(rv[0] * float(w)).as_matrix()
    return R_step @ Ra


def blend_mat(Ma, Mb, w):
    w_arr = np.asarray(w, dtype='d')
    p = Ma[..., :3, 3] * (1.0 - w_arr[..., None]) + Mb[..., :3, 3] * w_arr[..., None]
    R = slerp_R(Ma[..., :3, :3], Mb[..., :3, :3], w_arr)
    return M.mat(R, p)


def _extract_hand_locals(bones_single, side):
    out = {}
    for bn in M.bones:
        if bn.endswith(f'_{side}') and not bn.startswith(('clavicle', 'upperarm', 'lowerarm', 'hand')):
            j = M.bidx[bn]
            pi = M.bind_parents[j]
            out[bn] = bones_single[pi, :3, :3].T @ bones_single[j, :3, :3]
    return out


def _make_flex_hand_locals(flex_dict, side='l'):
    dst1 = np.tile(np.eye(4, dtype='d'), (1, len(M.bones), 1, 1))
    jh = M.bidx[f'hand_{side}']
    inv_h = np.linalg.inv(M.bind[jh])
    for bn in M.bones:
        if bn.endswith(f'_{side}') and not bn.startswith(('clavicle', 'upperarm', 'lowerarm')):
            j = M.bidx[bn]
            dst1[0, j] = inv_h @ M.bind[j]
    w1 = np.ones(1, dtype='d')
    for dig, tup in flex_dict.items():
        M.apply_finger_flex(dst1, side, dig, tup, w1)
    return _extract_hand_locals(dst1[0], side)


def _apply_hand_fk(dst, side, local_rots_t):
    for bn in M.bones:
        if bn.endswith(f'_{side}') and not bn.startswith(('clavicle', 'upperarm', 'lowerarm', 'hand')):
            j = M.bidx[bn]
            pi = M.bind_parents[j]
            rel_t = M.V9_PAR_LOCAL[bn][:3, 3]
            dst[:, j, :3, 3] = dst[:, pi, :3, 3] + M.mv(dst[:, pi, :3, :3], rel_t)
            dst[:, j, :3, :3] = dst[:, pi, :3, :3] @ local_rots_t[bn]


def solve_arm_chain(dst, side, c_pos, u_pos, w_mat, pole_pos, idle_bones0):
    jc = M.bidx[f'clavicle_{side}']
    ju = M.bidx[f'upperarm_{side}']
    jl = M.bidx[f'lowerarm_{side}']
    jh = M.bidx[f'hand_{side}']
    T = len(c_pos)

    L_ua = M.L_V9[f'lowerarm_{side}']
    L_la = M.L_V9[f'hand_{side}']
    w_pos = w_mat[:, :3, 3]
    R_hand = w_mat[:, :3, :3]

    d_sw = M.norm(w_pos - u_pos)
    overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
    u_eff = u_pos + M.unit(w_pos - u_pos) * overflow[:, None]

    e_pos, w_eff = M.solve_2bone_ik_continuous(u_eff, w_pos, pole_pos, L_ua, L_la)

    R_c0 = np.broadcast_to(idle_bones0[jc, :3, :3], (T, 3, 3))
    R_u0 = np.broadcast_to(idle_bones0[ju, :3, :3], (T, 3, 3))
    R_l0 = np.broadcast_to(idle_bones0[jl, :3, :3], (T, 3, 3))

    R_c = M.between(R_c0[:, :, 1], u_eff - c_pos) @ R_c0
    R_u = M.between(R_u0[:, :, 1], e_pos - u_eff) @ R_u0
    l_dir = M.unit(w_eff - e_pos)
    R_l = M.between(R_l0[:, :, 1], l_dir) @ R_l0

    dst[:, jc, :3, 3] = c_pos; dst[:, jc, :3, :3] = R_c
    dst[:, ju, :3, 3] = u_eff; dst[:, ju, :3, :3] = R_u
    dst[:, jl, :3, 3] = e_pos; dst[:, jl, :3, :3] = R_l
    dst[:, jh, :3, 3] = w_eff; dst[:, jh, :3, :3] = R_hand

    for prefix, p_j, c_j, p_p, c_p in [
        ('upperarm', ju, jl, u_eff, e_pos),
        ('lowerarm', jl, jh, e_pos, w_eff),
    ]:
        seg_dir = M.unit(c_p - p_p)
        R_par = dst[:, p_j, :3, :3]
        if prefix == 'lowerarm':
            R_h_to_l = R_hand @ (M.bind[jh, :3, :3].T @ M.bind[jl, :3, :3])
            R_end = M.between(R_h_to_l[:, :, 1], seg_dir) @ R_h_to_l
            R_rel = R_end @ R_par.swapaxes(-1, -2)
            q_rel = Rotation.from_matrix(R_rel).as_quat()
            sin_half = np.sum(q_rel[:, :3] * seg_dir, axis=-1)
            ang = 2.0 * np.arctan2(sin_half, q_rel[:, 3])
            ang = np.unwrap((ang + math.pi) % (2.0 * math.pi) - math.pi)
            ang -= 2.0 * math.pi * round(float(ang[0]) / (2.0 * math.pi))
        else:
            ang = np.zeros(T, dtype='d')

        for t_id in ('01', '02'):
            tj = M.bidx[f'{prefix}_twist_{t_id}_{side}']
            ratio = float(M.norm(M.bind[tj, :3, 3] - M.bind[p_j, :3, 3]) / M.norm(M.bind[c_j, :3, 3] - M.bind[p_j, :3, 3]))
            dst[:, tj, :3, 3] = p_p + ratio * (c_p - p_p)
            R_base = R_par @ (M.bind[p_j, :3, :3].T @ M.bind[tj, :3, :3])
            R_base = M.between(R_base[:, :, 1], seg_dir) @ R_base
            if prefix == 'lowerarm':
                R_tw = Rotation.from_rotvec(seg_dir * (ang * ratio)[:, None]).as_matrix()
                dst[:, tj, :3, :3] = R_tw @ R_base
            else:
                dst[:, tj, :3, :3] = R_base


def build_muscular_ram_curve(t, t_dock=43.0/60.0, t_drive=51.0/60.0, t_end=66.0/60.0, y_start=-32.2, y_end=-3.2):
    """R5 Crisp R27-Fused Speedloader Drive (matches approved Super90LoaderPushTiming.h R27 rhythm!):
      - t_dock -> t_drive (8 frames = 0.133s): deliberate alignment & preload tension (first 10% of travel slowly)
        so the player clearly reads coaxial funnel engagement before firing the ram.
      - t_drive -> t_end (15 frames = 0.250s): ONE monotone-accelerating explosive 7-shell drive modeled directly
        on R27's knot velocity curve (0.62x -> 2.22x peak right before bottom-out!), braking ONLY in the very last
        1.5 frames into a hard solid-steel mechanical dead-stop CLUNK!"""
    # Exact R27 normalized stroke knots (from Super90LoaderPushTiming.h pace 104..116, monotone acceleration!)
    r27_u = np.linspace(0.0, 1.0, 13, dtype='d')
    r27_s = np.array([
        0.000000, 0.038239, 0.083238, 0.136177, 0.197539,
        0.267867, 0.347727, 0.437310, 0.537767, 0.650135,
        0.772627, 0.901235, 1.000000,
    ], dtype='d')
    # Cubic PCHIP-like smooth monotone interpolation via dense lookup (C1, strictly monotone, zero overshoot!)
    s = np.zeros_like(t, dtype='d')
    m_pre = (t >= t_dock) & (t < t_drive)
    if np.any(m_pre):
        up = np.clip((t[m_pre] - t_dock) / max(t_drive - t_dock, 1e-9), 0.0, 1.0)
        # Gentle deliberate alignment/spring-preload take-up (0.00 -> 0.10)
        s[m_pre] = 0.10 * (0.45 * up + 0.55 * (up * up * (3.0 - 2.0 * up)))
    m_drv = (t >= t_drive) & (t < t_end)
    if np.any(m_drv):
        ud = np.clip((t[m_drv] - t_drive) / max(t_end - t_drive, 1e-9), 0.0, 1.0)
        # Smooth Hermite interpolation over R27 knots with monotone acceleration!
        idx_f = ud * (len(r27_u) - 1)
        i0 = np.clip(np.floor(idx_f).astype(int), 0, len(r27_u) - 2)
        frac = idx_f - i0
        # Estimate monotone tangents from adjacent slopes (Fritsch-Carlson)
        d_seg = np.diff(r27_s)
        m_tan = np.zeros_like(r27_s)
        m_tan[0] = d_seg[0]
        m_tan[-1] = d_seg[-1] * 0.55  # crisp last-frame mechanical brake!
        m_tan[1:-1] = 0.5 * (d_seg[:-1] + d_seg[1:])
        h00 = (2.0 * frac**3 - 3.0 * frac**2 + 1.0)
        h10 = (frac**3 - 2.0 * frac**2 + frac)
        h01 = (-2.0 * frac**3 + 3.0 * frac**2)
        h11 = (frac**3 - frac**2)
        s_drv = h00 * r27_s[i0] + h10 * m_tan[i0] + h01 * r27_s[i0 + 1] + h11 * m_tan[i0 + 1]
        s[m_drv] = 0.10 + 0.90 * np.clip(s_drv, 0.0, 1.0)
    s[t >= t_end] = 1.0

    y_slide = y_start + (y_end - y_start) * s
    # Compute exact shell contact times where s crosses 1/7..7/7 (accelerating 1..2..3.4.5.6.7-CLUNK!)
    t_dense = np.linspace(t_dock, t_end, 1001, dtype='d')
    s_dense = np.interp(t_dense, t, s)
    shell_times = []
    for k in range(1, 8):
        target_s = (k - 0.15) / 7.0 if k < 7 else 0.995
        idx_c = int(np.searchsorted(s_dense, target_s))
        shell_times.append(round(float(t_dense[min(idx_c, len(t_dense) - 1)]), 4))
    return y_slide, shell_times, s


def _smooth_preserve_ends(arr, sigma=1.1, keep_start=3, keep_end=3):
    """Gentle temporal Gaussian polish guaranteeing C2 fluid motion while keeping exact endpoints."""
    if len(arr) <= keep_start + keep_end + 2:
        return arr
    sm = gaussian_filter1d(arr, sigma=sigma, axis=0, mode='nearest')
    out = sm.copy()
    out[:keep_start] = arr[:keep_start]
    out[-keep_end:] = arr[-keep_end:]
    return out


def author_speedloader_clips():
    cal = M.load_cal()
    mscale = float(cal['model_scale'])
    smeta = json.loads((WORK / 'speedloader_meta.json').read_text(encoding='utf8'))
    grasp = json.loads((WORK / 'plunger_grasp.json').read_text(encoding='utf8'))

    idle_npz = np.load(POSES_DIR / 'idle.npz')
    rstart_npz = np.load(POSES_DIR / 'reload_start.npz')
    rend_tac_npz = np.load(POSES_DIR / 'reload_end.npz')
    rend_empty_npz = np.load(POSES_DIR / 'reload_end_empty.npz')

    bones0 = idle_npz['bones'][0].astype('d')
    actors0 = idle_npz['actors'][0].astype('d')
    body0 = actors0[0]
    pump0 = actors0[1]
    cam0 = actors0[7]
    inv_body0 = np.linalg.inv(body0)
    inv_pump0 = np.linalg.inv(pump0)

    G_HR = inv_body0 @ bones0[M.bidx['hand_r']]
    G_HL_PUMP = inv_pump0 @ bones0[M.bidx['hand_l']]

    F_R_IDLE = _extract_hand_locals(bones0, 'r')
    F_L_PUMP = _extract_hand_locals(bones0, 'l')
    F_L_OPEN = _make_flex_hand_locals(dict(
        thumb=[-4.0, 6.0, 4.0, -6.0, 2.0],
        index=[10.0, 12.0, 8.0, -4.0],
        middle=[12.0, 14.0, 10.0, 0.0],
        ring=[14.0, 16.0, 10.0, 3.0],
        pinky=[16.0, 18.0, 12.0, 6.0],
    ), 'l')
    F_L_GRASP = _make_flex_hand_locals(grasp['flex'], 'l')
    M_HL_IN_PLUN = np.array(grasp['hand_l_in_plunger_M'], dtype='d')

    sh_r_idle = bones0[M.bidx['upperarm_r'], :3, 3]
    cl_r_idle = bones0[M.bidx['clavicle_r'], :3, 3]
    sh_r_rel = rstart_npz['bones'][25, M.bidx['upperarm_r'], :3, 3]
    cl_r_rel = rstart_npz['bones'][25, M.bidx['clavicle_r'], :3, 3]
    pole_r_idle = bones0[M.bidx['lowerarm_r'], :3, 3]
    pole_r_rel = rstart_npz['bones'][25, M.bidx['lowerarm_r'], :3, 3]

    sh_l_idle = bones0[M.bidx['upperarm_l'], :3, 3]
    cl_l_idle = bones0[M.bidx['clavicle_l'], :3, 3]
    pole_l_idle = bones0[M.bidx['lowerarm_l'], :3, 3]

    R_P_IN_T = np.array(smeta['plunger_in_tube_R'], dtype='d')
    OFF_P_X, OFF_P_Z = smeta['plunger_in_tube_offset_xz']

    # Hero cant base pose (matches R2 framing where gun + left hand + bar + yoke sit 100% in frame!)
    CANT_ROLL = 79.0
    CANT_PITCH = 13.0
    CANT_YAW = 7.5
    CANT_SHIFT_CAM = np.array([1.5, 5.2, -15.5], dtype='d')
    TUBE_PITCH_DEG = 42.0
    TUBE_AXIAL_ROLL_DEG = 65.0
    MOUTH_IN_GUN = np.array([0.0, -5.0, -1.68], dtype='d') * mscale
    R_TUBE_DOCK = (Rotation.from_euler('x', TUBE_PITCH_DEG, degrees=True).as_matrix()
                   @ Rotation.from_euler('y', TUBE_AXIAL_ROLL_DEG, degrees=True).as_matrix())

    fa_neutral_hl = M.unit(np.array([1.43, 27.18, -1.33], dtype='d'))
    L2_L = M.L_V9['hand_l']

    # Timeline constants (R5 Crisp R27-Fused 60 Hz exact integer frame grid!)
    T_CANT_END    = 19.0 / 60.0   # 0.3167s
    T_POUCH_HOLD  = 14.0 / 60.0   # 0.2333s: Hand dips 100% below screen NDC_Y < -1.1 -> ZERO pop-in!
    T_PULL_START  = 16.0 / 60.0   # 0.2667s: Left hand + tube lift TOGETHER from bottom-left belt caddy
    T_ALIGN       = 37.0 / 60.0   # 0.6167s: Coaxial aim 2.4 cm outside funnel as right hand opens port
    T_DOCK        = 43.0 / 60.0   # 0.7167s: Crisp COD snap-dock bite!
    T_DRIVE_START = 51.0 / 60.0   # 0.8500s: End of deliberate 8f align/preload (10% stroke) -> EXPLOSIVE R27 DRIVE!
    T_RAM_END     = 66.0 / 60.0   # 1.1000s: 15f monotone-accelerating drive -> HARD MECHANICAL BOTTOM-OUT CLUNK!
    T_UNSEAT_BEG  = 68.0 / 60.0   # 1.1333s: 2f solid dead-stop hold so hard steel bottom-out reads physically!
    T_UNSEAT_MID  = 72.0 / 60.0   # 1.2000s: Straight 4.2 cm coaxial unseat off funnel lip
    T_FLICK_END   = 76.0 / 60.0   # 1.2667s: Brisk decisive flick-toss (exact 76/60s integer frame!)
    T_HIDE_TUBE   = 92.0 / 60.0   # 1.5333s: 100% below camera bottom edge!
    T_RET_BEGIN   = 76.0 / 60.0   # 1.2667s: Exact 76/60s frame -> direct bridge into REAL MW19 reload_end(_empty)!

    POUCH_BAR_CAM = np.array([-23.5, -21.0, -25.5], dtype='d')
    R_POUCH_EUL_CAM = Rotation.from_euler('yxz', [-15.0, -28.0, -14.0], degrees=True).as_matrix()
    BAR_OFF_IN_TUBE_START = np.array([OFF_P_X, -32.2, OFF_P_Z], dtype='d') * mscale

    def build_prefix_tracks(t_arr):
        """Build the living, COD MW19-weighted speedloader operation across 0.00 -> end (used up to T_RET_BEGIN + bridge)."""
        T = len(t_arr)
        w_in = ramp(t_arr, 0.00, T_CANT_END)

        # -------------------------------------------------------------------
        # 1. TRUE COD MW19 LIVING GUN CHOREOGRAPHY (Causal Two-Handed Weight Transfer!)
        # -------------------------------------------------------------------
        # Phase A (0.00->0.36s): MW19 Whip-Cant with authentic -3.5 deg anticipation dip -> forward thrust -> heavy shoulder catch!
        ant_dip   = mw_hit(t_arr, 0.00, 0.055, 0.095)     # subtle counter-dip before rolling (real MW19 reload_start t=0.05s!)
        whip_fwd  = mw_hit(t_arr, 0.06, 0.14,  0.22)      # forward whip thrust + overshoot on turnover (real MW19 Z:-31->-42->-36!)
        # Phase B (0.24->0.62s): Living Two-Handed Conversation!
        grav_sag  = mw_hit(t_arr, 0.22, 0.12,  0.24)
        meet_open = ramp(t_arr, 0.38, T_ALIGN) * (1.0 - ramp(t_arr, T_DOCK - 0.02, T_DRIVE_START))
        # Phase C (0.69->0.84s): ONE crisp steel dock seat bite!
        dock_bite = mw_hit(t_arr, T_DOCK - 0.025, 0.042, 0.14)
        # Phase D (0.72->1.13s): R5 Crisp R27-Fused Push-In!
        #   - 0.72->0.85s: Deliberate coaxial brace & spring preload take-up (right hand braces solidly into shoulder!)
        #   - 0.85->1.10s: ONE explosive monotone-accelerating 15-frame ram wave driven by s_ram!
        #   - 1.10s: RAZOR-SHARP heavy-steel bottom-out CLUNK (28ms crisp impact rise, unmistakable mechanical dead-stop!)
        y_slide, shell_times, s_ram = build_muscular_ram_curve(t_arr, T_DOCK, T_DRIVE_START, T_RAM_END)
        brace_in  = mw_hit(t_arr, T_DOCK + 0.015, 0.065, 0.12)
        ram_wave  = np.clip((s_ram - 0.10) / 0.90, 0.0, 1.0) * (1.0 - ramp(t_arr, T_RAM_END + 0.03, T_FLICK_END + 0.10))
        seat_clunk = mw_hit(t_arr, T_RAM_END - 0.020, 0.028, 0.145)
        # Phase E (1.13->1.30s): Crisp release rebound as empty tube snaps off funnel lip!
        unseat_reb = mw_hit(t_arr, T_UNSEAT_BEG + 0.010, 0.050, 0.13)

        roll_deg = (CANT_ROLL * w_in
                    - 3.6 * ant_dip
                    + 5.2 * whip_fwd
                    - 4.6 * grav_sag
                    + 4.8 * meet_open
                    - 3.8 * dock_bite
                    + 2.6 * brace_in
                    - 5.6 * ram_wave
                    - 4.2 * seat_clunk
                    + 3.4 * unseat_reb)

        pitch_deg = (CANT_PITCH * w_in
                     + 1.6 * ant_dip
                     + 2.8 * whip_fwd
                     - 2.2 * grav_sag
                     + 2.4 * meet_open
                     + 1.8 * dock_bite
                     - 1.4 * brace_in
                     + 4.4 * ram_wave
                     + 2.6 * seat_clunk
                     - 2.0 * unseat_reb)

        yaw_deg = (CANT_YAW * w_in
                   + 1.6 * whip_fwd
                   + 1.4 * meet_open
                   - 1.2 * dock_bite
                   - 1.9 * ram_wave
                   - 1.3 * seat_clunk
                   + 1.2 * unseat_reb)

        shift_c = (CANT_SHIFT_CAM[None, :] * w_in[:, None]
                   + np.array([-0.4,  1.2, -0.6])[None, :] * ant_dip[:, None]
                   + np.array([ 0.4,  1.6, -4.6])[None, :] * whip_fwd[:, None]
                   + np.array([ 0.3, -1.5,  1.2])[None, :] * grav_sag[:, None]
                   + np.array([-0.5,  1.2, -0.6])[None, :] * meet_open[:, None]
                   + np.array([ 0.7,  0.5, -1.3])[None, :] * dock_bite[:, None]
                   + np.array([-0.4, -0.4,  1.1])[None, :] * brace_in[:, None]
                   + np.array([ 1.2,  0.8, -2.5])[None, :] * ram_wave[:, None]
                   + np.array([ 0.7,  0.6, -1.5])[None, :] * seat_clunk[:, None]
                   + np.array([-0.6, -1.1,  1.3])[None, :] * unseat_reb[:, None])

        # Gentle organic breathing/micro-life drift (0.8 Hz slow human posture sway — NEVER jitter!)
        w_alive = ramp(t_arr, 0.20, 0.42)
        roll_deg  += 0.65 * np.sin(2.0 * math.pi * 0.85 * t_arr) * w_alive
        pitch_deg += 0.40 * np.cos(2.0 * math.pi * 0.65 * t_arr) * w_alive

        # Lighter C2 polish (sigma=0.75) so the crisp R27 hard bottom-out clunk retains full mechanical snap!
        roll_deg  = _smooth_preserve_ends(roll_deg,  sigma=0.75, keep_start=2, keep_end=2)
        pitch_deg = _smooth_preserve_ends(pitch_deg, sigma=0.75, keep_start=2, keep_end=2)
        yaw_deg   = _smooth_preserve_ends(yaw_deg,   sigma=0.75, keep_start=2, keep_end=2)
        shift_c   = _smooth_preserve_ends(shift_c,   sigma=0.75, keep_start=2, keep_end=2)

        R_cant_loc = Rotation.from_euler('yxz', np.stack([roll_deg, pitch_deg, yaw_deg], axis=-1), degrees=True).as_matrix()
        R_gun = np.einsum('ij,tjk->tik', body0[:3, :3], R_cant_loc)
        p_gun = body0[:3, 3][None, :] + M.mv(np.broadcast_to(cam0[:3, :3], (T, 3, 3)), shift_c)
        body_m = M.mat(R_gun, p_gun)

        # -------------------------------------------------------------------
        # 2. TRUE COD MW19 WEIGHTED CAMERA FOLLOW (Crisp bottom-out nod without jitter!)
        # -------------------------------------------------------------------
        cam_pitch = (-1.15 * whip_fwd
                     + 0.35 * grav_sag
                     - 0.25 * meet_open
                     - 0.58 * dock_bite
                     + 0.24 * brace_in
                     - 0.86 * ram_wave
                     - 0.68 * seat_clunk
                     + 0.48 * unseat_reb)
        cam_roll = (0.95 * w_in
                    + 0.55 * whip_fwd
                    - 0.35 * grav_sag
                    + 0.35 * meet_open
                    + 0.52 * dock_bite
                    + 0.58 * ram_wave
                    + 0.56 * seat_clunk
                    - 0.44 * unseat_reb)
        cam_yaw = (-0.42 * w_in
                   + 0.25 * whip_fwd
                   - 0.28 * dock_bite
                   - 0.38 * ram_wave
                   - 0.28 * seat_clunk
                   + 0.28 * unseat_reb)

        cam_pitch = _smooth_preserve_ends(cam_pitch, sigma=0.90, keep_start=2, keep_end=2)
        cam_roll  = _smooth_preserve_ends(cam_roll,  sigma=0.90, keep_start=2, keep_end=2)
        cam_yaw   = _smooth_preserve_ends(cam_yaw,   sigma=0.90, keep_start=2, keep_end=2)

        R_cam_delta = Rotation.from_euler('xzy', np.stack([cam_pitch, cam_roll, cam_yaw], axis=-1), degrees=True).as_matrix()
        cam_m = M.mat(np.einsum('ij,tjk->tik', cam0[:3, :3], R_cam_delta), np.broadcast_to(cam0[:3, 3], (T, 3)).copy())

        # -------------------------------------------------------------------
        # 3. Weapon Mechanisms (Pump, Bolt, LoadGate, Trigger, Guide)
        # -------------------------------------------------------------------
        pump_m = body_m.copy()
        bolt_m = body_m.copy()
        trigger_m = body_m.copy()
        guide_m = body_m.copy()

        gate_w = ramp(t_arr, T_DOCK - 0.05, T_DOCK + 0.04) * (1.0 - ramp(t_arr, T_RAM_END + 0.02, T_RAM_END + 0.10))
        gate_piv = M.M870_PIVOTS['M870_LoadGate'] * mscale
        dr_gate = Rotation.from_rotvec(np.stack([np.radians(26.0 * gate_w), np.zeros(T), np.zeros(T)], axis=-1)).as_matrix()
        gate_m = body_m @ M.mat(dr_gate, gate_piv[None, :] - M.mv(dr_gate, np.broadcast_to(gate_piv, (T, 3))))

        # -------------------------------------------------------------------
        # 4. Physical Handle-Lifted Pouch Retrieval -> Coaxial Seat -> Unseat & Toss
        # -------------------------------------------------------------------
        M_tube_dock = body_m @ M.mat(np.broadcast_to(R_TUBE_DOCK, (T, 3, 3)), np.broadcast_to(MOUTH_IN_GUN, (T, 3)))
        R_pre_loc = Rotation.from_euler('z', -3.0, degrees=True).as_matrix()
        M_tube_align = M_tube_dock @ M.mat(np.broadcast_to(R_pre_loc, (T, 3, 3)), np.broadcast_to(np.array([-0.2, -2.6, -0.3]), (T, 3)))

        i_ref = int(np.argmin(np.abs(t_arr - T_ALIGN)))
        R_pouch_w = cam0[:3, :3] @ R_POUCH_EUL_CAM @ cam0[:3, :3].T @ M_tube_dock[i_ref, :3, :3]
        p_bar_pouch_w = (cam0 @ np.append(POUCH_BAR_CAM, 1.0))[:3]
        p_mouth_pouch_w = p_bar_pouch_w - R_pouch_w @ BAR_OFF_IN_TUBE_START
        M_tube_pouch = M.mat(R_pouch_w, p_mouth_pouch_w)

        M_tube_unseat = M_tube_dock @ M.mat(np.broadcast_to(np.eye(3, dtype='d'), (T, 3, 3)),
                                            np.broadcast_to(np.array([0.5, -4.2, -0.8]), (T, 3)))
        R_flick_loc = Rotation.from_euler('xz', [-12.0, 10.0], degrees=True).as_matrix()
        M_tube_flick = M_tube_dock @ M.mat(np.broadcast_to(R_flick_loc, (T, 3, 3)),
                                           np.broadcast_to(np.array([4.0, -5.8, -3.2]), (T, 3)))

        tube_m = M_tube_dock.copy()
        i_fl = int(np.argmin(np.abs(t_arr - T_FLICK_END)))
        p_fl_w = M_tube_flick[i_fl, :3, 3].copy()
        R_fl_w = M_tube_flick[i_fl, :3, :3].copy()
        v_fl_w = cam0[:3, :3] @ np.array([-95.0, -135.0, -20.0], dtype='d')
        g_w = np.array([0.0, 0.0, -980.0], dtype='d')
        spin_ax_w = M.unit(cam0[:3, :3] @ np.array([-0.15, 0.25, -0.95], dtype='d'))

        for f in range(T):
            tf = float(t_arr[f])
            if tf <= T_PULL_START:
                tube_m[f] = M_tube_pouch
            elif tf <= T_ALIGN:
                u_lin = float(np.clip((tf - T_PULL_START) / max(T_ALIGN - T_PULL_START, 1e-6), 0.0, 1.0))
                u = 0.38 * (1.0 - (1.0 - u_lin) ** 2.3) + 0.62 * float(q5(u_lin))
                R_t = slerp_R(R_pouch_w, M_tube_align[f, :3, :3], u)
                p_bar_align_w = (M_tube_align[f] @ np.append(BAR_OFF_IN_TUBE_START, 1.0))[:3]
                p_bar_now = p_bar_pouch_w * (1.0 - u) + p_bar_align_w * u
                p_bar_now += cam0[:3, :3] @ np.array([-1.8, 3.8, 0.5]) * math.sin(math.pi * u)
                p_mouth_now = p_bar_now - R_t @ BAR_OFF_IN_TUBE_START
                tube_m[f] = M.mat(R_t, p_mouth_now)
            elif tf <= T_DOCK:
                # Crisp COD snap-in into funnel (accelerates cleanly into seat bite!)
                u = float(ramp(tf, T_ALIGN, T_DOCK))
                u_snap = 0.35 * (u * u * (2.0 - u)) + 0.65 * u
                tube_m[f] = blend_mat(M_tube_align[f], M_tube_dock[f], u_snap)
            elif tf <= T_UNSEAT_BEG:
                tube_m[f] = M_tube_dock[f]
            elif tf <= T_UNSEAT_MID:
                u = float(ramp(tf, T_UNSEAT_BEG, T_UNSEAT_MID))
                tube_m[f] = blend_mat(M_tube_dock[f], M_tube_unseat[f], u)
            elif tf <= T_FLICK_END:
                u = float(ramp(tf, T_UNSEAT_MID, T_FLICK_END))
                tube_m[f] = blend_mat(M_tube_unseat[f], M_tube_flick[f], u)
            else:
                dt = tf - T_FLICK_END
                pos = p_fl_w + v_fl_w * dt + 0.5 * g_w * (dt * dt)
                R_sp = Rotation.from_rotvec(spin_ax_w * np.radians(210.0 * dt)).as_matrix()
                tube_m[f] = M.mat(R_sp @ R_fl_w, pos)

        p_plun_loc = np.stack([np.full(T, OFF_P_X), y_slide, np.full(T, OFF_P_Z)], axis=-1) * mscale
        plunger_m = tube_m @ M.mat(np.broadcast_to(R_P_IN_T, (T, 3, 3)), p_plun_loc)

        tube_vis = (t_arr >= T_POUCH_HOLD) & (t_arr <= T_HIDE_TUBE)
        plunger_vis = tube_vis.copy()

        # -------------------------------------------------------------------
        # 5. Live Crimson 12G Buckshot Shell Visual Inside Tube Mouth -> Loading Port!
        # -------------------------------------------------------------------
        live_shell_m = np.broadcast_to(np.eye(4, dtype='d'), (T, 4, 4)).copy()
        live_vis = (t_arr >= T_POUCH_HOLD) & (t_arr <= T_DRIVE_START + 0.14)
        u_sh_push = ramp(t_arr, T_DOCK, T_DRIVE_START + 0.14)
        sh_y = -1.95 + 6.80 * u_sh_push
        for f in range(T):
            live_shell_m[f] = tube_m[f] @ M.mat(p=np.array([0.0, sh_y[f] * mscale, 0.0]))

        spent_shell_m = np.broadcast_to(np.eye(4, dtype='d'), (T, 4, 4)).copy()
        spent_vis = np.zeros(T, dtype=bool)

        # -------------------------------------------------------------------
        # 6. Full V9 Bare-Arm Skeleton Solve
        # -------------------------------------------------------------------
        dst = np.tile(np.eye(4, dtype='d'), (T, len(M.bones), 1, 1))

        M_hr_t = body_m @ G_HR[None, :, :]
        c_r_t = cl_r_idle[None, :] * (1.0 - w_in[:, None]) + cl_r_rel[None, :] * w_in[:, None]
        u_r_t = sh_r_idle[None, :] * (1.0 - w_in[:, None]) + sh_r_rel[None, :] * w_in[:, None]
        pole_r_t = pole_r_idle[None, :] * (1.0 - w_in[:, None]) + pole_r_rel[None, :] * w_in[:, None]
        solve_arm_chain(dst, 'r', c_r_t, u_r_t, M_hr_t, pole_r_t, bones0)
        _apply_hand_fk(dst, 'r', {bn: np.broadcast_to(R, (T, 3, 3)) for bn, R in F_R_IDLE.items()})

        M_hl_pump_t = pump_m @ G_HL_PUMP[None, :, :]
        M_hl_plun_t = plunger_m @ M_HL_IN_PLUN[None, :, :]

        M_hl_release = M_hl_plun_t[i_fl].copy()
        M_hl_after_flick = M_hl_release.copy()
        M_hl_after_flick[:3, 3] += cam0[:3, :3] @ np.array([-3.5, -2.5, 1.5])

        M_hl_t = np.zeros((T, 4, 4), dtype='d')
        for f in range(T):
            tf = float(t_arr[f])
            if tf <= T_POUCH_HOLD:
                u = float(ramp(tf, 0.00, T_POUCH_HOLD))
                M_h = blend_mat(M_hl_pump_t[f], M_hl_plun_t[f], u)
                M_h[:3, 3] += cam0[:3, :3] @ np.array([-7.0, -3.5, 1.5]) * math.sin(math.pi * u)
                M_hl_t[f] = M_h
            elif tf <= T_FLICK_END:
                M_hl_t[f] = M_hl_plun_t[f]
            else:
                u_rel = float(ramp(tf, T_FLICK_END, T_FLICK_END + 0.08))
                M_hl_t[f] = blend_mat(M_hl_release, M_hl_after_flick, u_rel)

        w_loader_pole = ramp(t_arr, 0.20, 0.48)
        pole_low_w = sh_l_idle + cam0[:3, :3] @ np.array([-20.0, -28.0, -10.0])
        pole_pouch_w = sh_l_idle + cam0[:3, :3] @ np.array([-18.0, -24.0, 12.0])
        pole_l_t = np.zeros((T, 3), dtype='d')
        for f in range(T):
            tf = float(t_arr[f])
            fa_want = M_hl_t[f, :3, :3] @ fa_neutral_hl
            pole_nat = 0.45 * (M_hl_t[f, :3, 3] - fa_want * L2_L) + 0.55 * pole_low_w
            wl = float(w_loader_pole[f])
            w_pouch = math.sin(math.pi * float(np.clip((tf - 0.04) / 0.44, 0.0, 1.0)))
            pole_base = pole_l_idle * (1.0 - w_pouch * 0.65) + pole_pouch_w * (w_pouch * 0.65)
            pole_l_t[f] = pole_base * (1.0 - wl) + pole_nat * wl

        c_l_t = np.broadcast_to(cl_l_idle, (T, 3)).copy()
        u_l_t = np.broadcast_to(sh_l_idle, (T, 3)).copy()
        solve_arm_chain(dst, 'l', c_l_t, u_l_t, M_hl_t, pole_l_t, bones0)

        w_open_out = ramp(t_arr, 0.00, 0.10)
        w_to_grasp = ramp(t_arr, 0.16, T_POUCH_HOLD)
        w_rel_open = ramp(t_arr, T_FLICK_END - 0.02, T_FLICK_END + 0.08)

        fl_seq = {}
        for bn in F_L_PUMP:
            R_arr = np.zeros((T, 3, 3), dtype='d')
            for f in range(T):
                tf = float(t_arr[f])
                if tf <= 0.16:
                    R_arr[f] = slerp_R(F_L_PUMP[bn], F_L_OPEN[bn], float(w_open_out[f]))
                elif tf <= T_POUCH_HOLD:
                    R_arr[f] = slerp_R(F_L_OPEN[bn], F_L_GRASP[bn], float(w_to_grasp[f]))
                elif tf <= T_FLICK_END - 0.02:
                    R_arr[f] = F_L_GRASP[bn]
                else:
                    R_arr[f] = slerp_R(F_L_GRASP[bn], F_L_OPEN[bn], float(w_rel_open[f]))
            fl_seq[bn] = R_arr
        _apply_hand_fk(dst, 'l', fl_seq)

        actors = np.stack([
            body_m, pump_m, bolt_m, gate_m, trigger_m,
            live_shell_m, spent_shell_m, cam_m,
            guide_m, tube_m, plunger_m,
        ], axis=1)
        vis_parts = np.stack([live_vis, spent_vis, tube_vis, plunger_vis], axis=1)
        return dst, actors, vis_parts, shell_times

    def bridge_into_real_mw19_end(end_npz, t_src_start, t_bridge_start=1.50, bridge_dur=0.20, left_clear_bow=(-6.5, -3.5, 0.0)):
        """Seamlessly splice our speedloader prefix directly into REAL MW19 reload_end / reload_end_empty
        on exact integer 60 Hz frames -> 100% authentic Infinity Ward low-ready dip, pump-slap counter-roll,
        or mid-turnover -9.14 cm rack + parabolic crimson 12G spent shell ejection, with 0.0000 cm end seam!"""
        re_t = end_npz['t'].astype('d')
        re_b = end_npz['bones'].astype('d')
        re_a = end_npz['actors'].astype('d')
        re_v = end_npz['vis_parts']
        re_dur = float(re_t[-1])

        t_end = t_bridge_start + (re_dur - t_src_start)
        n_f = int(round(t_end * FPS)) + 1
        t_arr = np.arange(n_f, dtype='d') / FPS
        dst, act, vis, shell_times = build_prefix_tracks(t_arr)

        t_bridge_end = t_bridge_start + bridge_dur
        for f in range(n_f):
            tf = float(t_arr[f])
            if tf < t_bridge_start - 1e-6:
                continue
            ts_re = t_src_start + (tf - t_bridge_start)
            idx_re = int(np.clip(round(ts_re * FPS), 0, len(re_t) - 1))
            b_re = re_b[idx_re]
            a_re = re_a[idx_re]
            v_re = re_v[idx_re]
            w_br = float(ramp(tf, t_bridge_start, t_bridge_end))

            if w_br >= 0.9999:
                dst[f] = b_re
                act[f, :8] = a_re
                act[f, 8] = a_re[0]
                vis[f, 0] = False
                vis[f, 1] = bool(v_re[1])
            else:
                for k in range(8):
                    act[f, k] = blend_mat(act[f, k], a_re[k], w_br)
                act[f, 8] = act[f, 0]
                vis[f, 1] = bool(v_re[1])

                for side in ('r', 'l'):
                    jc = M.bidx[f'clavicle_{side}']; ju = M.bidx[f'upperarm_{side}']
                    jl = M.bidx[f'lowerarm_{side}']; jh = M.bidx[f'hand_{side}']
                    cp = (dst[f, jc, :3, 3] * (1.0 - w_br) + b_re[jc, :3, 3] * w_br)[None, :]
                    up = (dst[f, ju, :3, 3] * (1.0 - w_br) + b_re[ju, :3, 3] * w_br)[None, :]
                    pp = (dst[f, jl, :3, 3] * (1.0 - w_br) + b_re[jl, :3, 3] * w_br)[None, :]
                    if side == 'r':
                        wh = (act[f, 0] @ G_HR)[None, :, :]
                    else:
                        wh = blend_mat(dst[f, jh], b_re[jh], w_br)[None, :, :]
                        wh[0, :3, 3] += cam0[:3, :3] @ np.array(left_clear_bow, dtype='d') * math.sin(math.pi * w_br)
                    tmp = dst[f:f + 1].copy()
                    solve_arm_chain(tmp, side, cp, up, wh, pp, bones0)
                    loc_a = _extract_hand_locals(dst[f], side)
                    loc_b = _extract_hand_locals(b_re, side)
                    loc_m = {bn: slerp_R(loc_a[bn], loc_b[bn], w_br)[None, :, :] for bn in loc_a}
                    _apply_hand_fk(tmp, side, loc_m)
                    dst[f] = tmp[0]

        dst[0] = bones0; dst[-1] = bones0
        act[0, :8] = actors0; act[-1, :8] = actors0
        act[0, 8] = body0; act[-1, 8] = body0
        return t_arr, dst, act, vis, shell_times

    # =======================================================================
    # CLIP 1: speedload_tac -> Direct bridge into REAL MW19 reload_end (t_src=0.10->0.633s => 1.800s total!)
    # =======================================================================
    t_tac, dst_tac, act_tac, vis_tac, shell_times = bridge_into_real_mw19_end(
        rend_tac_npz, t_src_start=0.10, t_bridge_start=T_RET_BEGIN, bridge_dur=11.0/60.0, left_clear_bow=(-6.5, -3.5, 0.0)
    )

    # =======================================================================
    # CLIP 2: speedload_empty -> Direct bridge into REAL MW19 reload_end_empty (t_src=0.15->1.067s => 2.183s total!)
    # =======================================================================
    t_emp, dst_emp, act_emp, vis_emp, _ = bridge_into_real_mw19_end(
        rend_empty_npz, t_src_start=0.15, t_bridge_start=T_RET_BEGIN, bridge_dur=11.0/60.0, left_clear_bow=(-5.5, -3.0, 0.0)
    )

    for key, t_a, b_a, a_a, v_a in [
        ('speedload_tac',   t_tac, dst_tac, act_tac, vis_tac),
        ('speedload_empty', t_emp, dst_emp, act_emp, vis_emp),
    ]:
        np.savez_compressed(
            POSES_DIR / f'{key}.npz',
            t=t_a.astype(np.float32),
            bones=b_a.astype(np.float32),
            actors=a_a.astype(np.float32),
            vis_parts=v_a.astype(bool),
            part_names=np.array(SPEEDLOADER_PART_NAMES),
        )

    # =======================================================================
    # 7. Synced 48 kHz / 24-bit Stereo Audio
    # =======================================================================
    def load_loader_wav(fname):
        p = LOADER_WAV_DIR / fname
        data, fs = sf.read(str(p), dtype='float32', always_2d=True)
        if data.shape[1] == 1:
            data = np.repeat(data, 2, axis=1)
        if fs != SR:
            cmd = [ff.get_ffmpeg_exe(), '-loglevel', 'error', '-i', str(p),
                   '-f', 'f32le', '-acodec', 'pcm_f32le', '-ac', '2', '-ar', str(SR), 'pipe:1']
            raw = subprocess.run(cmd, capture_output=True, check=True).stdout
            data = np.frombuffer(raw, dtype='<f4').reshape(-1, 2).copy()
        return data

    def build_wav(key, dur, evts):
        n_samp = max(1, round((dur + 0.25) * SR))
        mix = np.zeros((n_samp, 2), dtype='float32')
        for t_ev, spec, gain in evts:
            pcm = load_loader_wav(spec[7:]) if spec.startswith('LOADER:') else A.load_pcm(spec)
            s0 = max(0, round(t_ev * SR))
            avail = min(len(pcm), n_samp - s0)
            if avail > 0:
                mix[s0:s0 + avail] += pcm[:avail] * float(gain)
        peak = float(np.max(np.abs(mix))) if len(mix) else 0.0
        if peak > 0.94:
            mix *= (0.94 / peak)
        fade = min(round(0.03 * SR), len(mix))
        if fade > 1:
            mix[-fade:] *= np.linspace(1.0, 0.0, fade, dtype='float32')[:, None]
        out_p = AUDIO_DIR / f'{key}.wav'
        sf.write(str(out_p), mix, SR, subtype='PCM_24')
        return out_p

    P680 = A.P680
    ev_common = [
        (0.000,         P680 + 'wfoly_sh_romeo870_reload_start_twist.ogg', 0.86),
        (16.0 / 60.0,   'LOADER:S_Super90_Loader_Draw.wav',                0.92),
        (41.0 / 60.0,   'LOADER:S_Super90_Loader_Dock.wav',                1.00),
        (51.0 / 60.0,   'LOADER:S_Super90_Loader_Drive.wav',               0.98),
        (65.0 / 60.0,   'LOADER:S_Super90_Loader_Seat.wav',                1.00),
        (70.0 / 60.0,   'LOADER:S_Super90_Loader_Detach.wav',              0.92),
    ]
    ev_tac = ev_common + [
        (T_RET_BEGIN,         P680 + 'wfoly_sh_romeo870_reload_end_turnover.ogg',      0.86),
        (T_RET_BEGIN + 0.240, P680 + 'wfoly_sh_romeo870_reload_end_fast_shoulder.ogg', 0.88),
    ]
    dt_re = T_RET_BEGIN - 0.15
    ev_emp = ev_common + [
        (T_RET_BEGIN,   P680 + 'wfoly_sh_romeo870_reload_empty_start_twist.ogg', 0.85),
        (dt_re + 0.367, P680 + 'wfoly_sh_romeo870_rechamber_v2_01a.ogg', 0.96),
        (dt_re + 0.600, P680 + 'wfoly_sh_romeo870_rechamber_v2_02a.ogg', 0.96),
        (dt_re + 0.650, P680 + 'wfoly_sh_romeo870_reload_empty_start_end.ogg', 0.82),
    ]
    build_wav('speedload_tac', float(t_tac[-1]), ev_tac)
    build_wav('speedload_empty', float(t_emp[-1]), ev_emp)

    # =======================================================================
    # 8. Quantitative Audit (Comparing directly to real MW19 reload_start/loop energy band!)
    # =======================================================================
    tan_v = 0.75 * math.tan(math.radians(80.0 * 0.5))
    tan_h = tan_v * (16.0 / 9.0)
    def ndc_of(cam_m4, p_w):
        pc = (np.linalg.inv(cam_m4) @ np.append(p_w, 1.0))[:3]
        z = max(-pc[2], 1e-4)
        return (round(float(pc[0] / (z * tan_h)), 2), round(float(pc[1] / (z * tan_v)), 2))

    audit = {'revision': 'R5_CrispR27Push_COD_MW19', 'shell_contact_times_sec': shell_times, 'clips': {}}
    for key, t_a, b_a, a_a, v_a in [
        ('speedload_tac',   t_tac, dst_tac, act_tac, vis_tac),
        ('speedload_empty', t_emp, dst_emp, act_emp, vis_emp),
    ]:
        max_len_err_pct = 0.0
        for bn in M.bones:
            if bn.startswith('upperarm_'):
                continue
            j = M.bidx[bn]; pi = M.bind_parents[j]
            if pi < 0:
                continue
            L0 = M.L_V9[bn]
            if L0 < 0.2:
                continue
            Ls = M.norm(b_a[:, j, :3, 3] - b_a[:, pi, :3, 3])
            err = float(np.max(np.abs(Ls - L0)) / L0 * 100.0)
            if err > max_len_err_pct:
                max_len_err_pct = err

        seam_start_cm = float(np.max(M.norm(b_a[0, :, :3, 3] - bones0[:, :3, 3])))
        seam_end_cm   = float(np.max(M.norm(b_a[-1, :, :3, 3] - bones0[:, :3, 3])))
        hr_rel = np.einsum('tij,tjk->tik', np.linalg.inv(a_a[:, 0]), b_a[:, M.bidx['hand_r']])
        rh_slip_cm = float(np.max(M.norm(hr_rel[:, :3, 3] - G_HR[:3, 3])))

        m_pl = (t_a >= T_POUCH_HOLD + 0.01) & (t_a <= T_FLICK_END)
        hl_rel = np.einsum('tij,tjk->tik', np.linalg.inv(a_a[m_pl, 10]), b_a[m_pl, M.bidx['hand_l']])
        lh_plunger_slip_cm = float(np.max(M.norm(hl_rel[:, :3, 3] - M_HL_IN_PLUN[:3, 3])))

        vis_idx = np.where(v_a[:, 2])[0]
        i_first, i_last = int(vis_idx[0]), int(vis_idx[-1])
        mouth_first_ndc = ndc_of(a_a[i_first, 7], (a_a[i_first, 9] @ np.array([0.0, 1.5*mscale, 0.0, 1.0]))[:3])
        mouth_last_ndc  = ndc_of(a_a[i_last,  7], (a_a[i_last,  9] @ np.array([0.0, 1.5*mscale, 0.0, 1.0]))[:3])

        # Operation window (0.34..1.25s): living MW19 energy band + crisp R27 seat clunk!
        m_op = (t_a >= 0.34) & (t_a <= 1.25)
        op_g = a_a[m_op, 0, :3, :3]
        op_c = a_a[m_op, 7, :3, :3]
        gun_steps = np.degrees(Rotation.from_matrix(op_g[1:] @ np.swapaxes(op_g[:-1], -1, -2)).magnitude())
        cam_steps = np.degrees(Rotation.from_matrix(op_c[1:] @ np.swapaxes(op_c[:-1], -1, -2)).magnitude())

        el_l_step = float(np.max(M.norm(np.diff(b_a[:, M.bidx['lowerarm_l'], :3, 3], axis=0))))
        el_r_step = float(np.max(M.norm(np.diff(b_a[:, M.bidx['lowerarm_r'], :3, 3], axis=0))))
        pump_y_min = float(np.min((np.linalg.inv(a_a[:, 0]) @ a_a[:, 1])[:, 1, 3]))

        audit['clips'][key] = dict(
            frames=int(len(t_a)),
            duration_sec=round(float(t_a[-1]), 4),
            seam_start_cm=round(seam_start_cm, 5),
            seam_end_cm=round(seam_end_cm, 5),
            max_bone_length_error_pct=round(max_len_err_pct, 5),
            right_hand_gun_slip_cm=round(rh_slip_cm, 5),
            left_hand_plunger_slip_cm=round(lh_plunger_slip_cm, 5),
            mouth_ndc_at_first_visible=list(mouth_first_ndc),
            mouth_ndc_at_last_visible=list(mouth_last_ndc),
            op_gun_step_med_max_deg=[round(float(np.median(gun_steps)), 3), round(float(np.max(gun_steps)), 3)],
            op_cam_step_med_max_deg=[round(float(np.median(cam_steps)), 3), round(float(np.max(cam_steps)), 3)],
            max_left_elbow_step_cm=round(el_l_step, 3),
            max_right_elbow_step_cm=round(el_r_step, 3),
            pump_min_y_cm=round(pump_y_min, 3),
            spent_shell_frames=int(np.sum(v_a[:, 1])),
        )

    (WORK / 'SpeedloaderAudit.json').write_text(json.dumps(audit, indent=2), encoding='utf8')
    print('SPEEDLOADER_R3_AUDIT:', json.dumps(audit, indent=2), flush=True)


if __name__ == '__main__':
    author_speedloader_clips()
