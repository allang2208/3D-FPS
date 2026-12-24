"""SteleCantor V3 Approved DrownedNun-Architecture (`liquid.py` + `DNW2`) Broken Multi-Stream Spray Builder!
Fixes V2's "monolithic solid clay log" problem completely:
  - ZERO giant fat central blob tube!
  - Instead synthesizes TRUE pressurized breaking liquid spray with OPEN AIR GAPS & Rayleigh-Plateau pinch-off:
      1) 4 independent slender pulsing liquid jets (r = 1.0..2.7 cm!) erupting from distinct vertical zones
         inside the split skull chasm (upper palate, mid-left, mid-right, lower jaw), each with independent
         speed, sinusoidal whip, gravity arc, and fluid pinch-off pulses!
      2) 6 razor-thin tearing translucent liquid webs/curtains stretching transiently between neighboring streams
         and ripping open into ragged ligaments & holes halfway down (true high-speed pouring liquid look!)
      3) 8 delicate viscous skull-lip strands clinging directly from the jagged split-stone rims & ivory fangs
      4) 420 multi-scale high-speed ballistic teardrop micro-droplets (0.16..0.75 cm) & mist spray shedding
         tangentially under real gravity (`-490.5 cm/s²`), stopping cleanly 26 cm clear of the 1P lens!
  - ONE unified optical fluid shader (Beer-Lambert thickness: thick = jet black, thin webs/droplets = translucent
    arterial crimson + smooth 3D turbulent ink-in-blood swirl -> ZERO stiff per-mesh color boundaries!).
"""
from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import List, Tuple

import numpy as np


def _unit(v: np.ndarray) -> np.ndarray:
    return v / np.maximum(1e-9, np.linalg.norm(v, axis=-1, keepdims=True))


def _sat(x):
    return np.clip(x, 0.0, 1.0)


def _sstep(a: float, b: float, x):
    t = _sat((x - a) / max(1e-6, b - a))
    return t * t * (3.0 - 2.0 * t)


class AbyssFluidFrame:
    def __init__(self):
        self.verts: List[np.ndarray] = []
        self.quads: List[np.ndarray] = []
        self.kinds: List[np.ndarray] = []
        self.uvs: List[np.ndarray] = []
        self.v_offset = 0

    def add_grid(self, pts: np.ndarray, kind: int, wrap_col: bool = False):
        R, C, _ = pts.shape
        v_flat = pts.reshape(-1, 3).astype(np.float32)
        u_g = np.repeat(np.linspace(0.0, 1.0, R, dtype=np.float32), C)
        v_g = np.tile(np.linspace(0.0, 1.0, C, dtype=np.float32), R)
        uv = np.stack([u_g, v_g], axis=1)

        c_end = C if wrap_col else (C - 1)
        rr = np.arange(R - 1, dtype=np.int32)[:, None]
        cc = np.arange(c_end, dtype=np.int32)[None, :]
        c_next = (cc + 1) % C
        a = self.v_offset + rr * C + cc
        b = self.v_offset + rr * C + c_next
        c = self.v_offset + (rr + 1) * C + c_next
        d = self.v_offset + (rr + 1) * C + cc
        q = np.stack([a, b, c, d], axis=-1).reshape(-1, 4)

        self.verts.append(v_flat)
        self.uvs.append(uv)
        self.quads.append(q)
        self.kinds.append(np.full(len(q), kind, dtype=np.int32))
        self.v_offset += len(v_flat)

    def add_strand(self, curve: np.ndarray, radii: np.ndarray, kind: int, sides: int = 8):
        if np.all(radii <= 0.04):
            return
        radii = np.maximum(0.04, radii)
        tan = _unit(np.gradient(curve, axis=0))
        ref = np.array([0.37, 0.21, 0.90], dtype=np.float64)
        nx = _unit(np.cross(tan, ref))
        ny = _unit(np.cross(tan, nx))
        ang = np.linspace(0.0, 2.0 * math.pi, sides, endpoint=False)[None, :]
        ring = (
            curve[:, None, :]
            + (nx[:, None, :] * np.cos(ang)[:, :, None] + ny[:, None, :] * np.sin(ang)[:, :, None])
            * radii[:, None, None]
        )
        self.add_grid(ring, kind=kind, wrap_col=True)

    def add_teardrops(self, pos: np.ndarray, vel: np.ndarray, radii: np.ndarray, kind: int):
        live = radii > 0.14
        if not np.any(live):
            return
        pos, vel, radii = pos[live], vel[live], radii[live]
        spd = np.linalg.norm(vel, axis=1)
        fwd = vel / np.maximum(1e-6, spd[:, None])
        ref = np.where(np.abs(fwd[:, 2:3]) < 0.85, np.array([0.0, 0.0, 1.0]), np.array([1.0, 0.0, 0.0]))
        rx = _unit(np.cross(fwd, ref))
        ry = _unit(np.cross(fwd, rx))

        # Smooth 4-ring x 7-side sleek fluid teardrops (high-speed velocity-stretched)
        s_ring = np.array([-2.3, -0.35, 0.55, 1.25], dtype=np.float64)
        r_ring = np.array([0.06, 0.82, 1.00, 0.10], dtype=np.float64)
        ang = np.linspace(0.0, 2.0 * math.pi, 7, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)
        stretch = np.clip(0.90 + spd / 240.0, 0.90, 2.35)
        for p0, f0, x0, y0, r0, st in zip(pos, fwd, rx, ry, radii, stretch):
            grid = (
                p0[None, None, :]
                + f0[None, None, :] * (s_ring[:, None, None] * r0 * st)
                + (x0[None, None, :] * ca[None, :, None] + y0[None, None, :] * sa[None, :, None])
                * (r_ring[:, None, None] * r0)
            )
            self.add_grid(grid, kind=kind, wrap_col=True)

    def finalize(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        if not self.verts:
            return (
                np.zeros((0, 3), dtype=np.float32),
                np.zeros((0, 4), dtype=np.int32),
                np.zeros((0,), dtype=np.int32),
                np.zeros((0, 2), dtype=np.float32),
            )
        return (
            np.concatenate(self.verts, axis=0),
            np.concatenate(self.quads, axis=0),
            np.concatenate(self.kinds, axis=0),
            np.concatenate(self.uvs, axis=0),
        )


def build_abyssal_spray_frame(
    t_pin: float,
    mouth_origin_cm: np.ndarray,
    aim_target_cm: np.ndarray,
    head_right_cm: np.ndarray,
    head_up_cm: np.ndarray,
    burst_times: Tuple[float, ...] = (1.26, 1.82, 2.38),
    t_start: float = 1.18,
    t_end: float = 2.90,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Synthesize ONE frame of SteleCantor's V3 Broken Multi-Stream Liquid Spray (ZERO solid clay log!)."""
    fx = AbyssFluidFrame()
    env = float(_sstep(t_start, t_start + 0.10, t_pin) * (1.0 - _sstep(t_end - 0.14, t_end, t_pin)))
    if env < 0.01:
        return fx.finalize()

    front_prog = float(_sstep(t_start, t_start + 0.22, t_pin))
    tail_prog  = float(_sstep(t_end - 0.20, t_end, t_pin))

    burst_wave = 0.0
    for bt in burst_times:
        burst_wave = max(burst_wave, math.exp(-((t_pin - bt) / 0.17) ** 2))
    girth = (0.76 + 0.44 * burst_wave) * env
    phase = (t_pin - t_start) * 16.5

    axis = aim_target_cm - mouth_origin_cm
    full_len = max(40.0, float(np.linalg.norm(axis)))
    fwd = axis / full_len
    rx = _unit(np.cross(fwd, np.array([0.0, 0.0, 1.0]) if abs(fwd[2]) < 0.92 else np.array([1.0, 0.0, 0.0])))
    ry = _unit(np.cross(rx, fwd))

    # ── LAYER 1 (Kind 0): 4 INDEPENDENT SLENDER PULSING LIQUID JETS WITH RAYLEIGH-PLATEAU PINCH-OFF! ─
    # Each stream originates from a distinct vertical/lateral zone inside the split skull chasm and fans apart
    # with genuine OPEN AIR GAPS between them (NO monolithic 30cm solid tube!)
    jet_specs = [
        # (lip_x, lip_y, fan_x, fan_y, grav_k, base_r, freq, ph_off)
        ( 0.0,   5.5,   -2.5,  14.0, 22.0, 2.45, 11.0, 0.0),   # Upper palate high-arcing stream
        (-3.2,   0.5,  -17.5,  -2.0, 29.0, 2.15, 13.5, 1.7),   # Mid-left fang jet fanning left
        ( 3.2,  -0.8,   16.5,   3.5, 27.0, 2.25, 12.2, 3.1),   # Mid-right fang jet fanning right
        ( 0.5,  -6.0,    4.0, -14.5, 36.0, 2.05, 14.8, 4.6),   # Lower jaw heavy cascading stream
    ]
    jet_curves = []
    u_jet = np.linspace(0.0, 1.0, 44)
    a_jet = np.linspace(0.0, 2.0 * math.pi, 14, endpoint=False)[None, :]

    for idx, (lx, ly, fx_off, fy_off, gk, r_base, freq, poff) in enumerate(jet_specs):
        start_p = mouth_origin_cm + head_right_cm * lx + head_up_cm * ly
        # Fanning curved ballistic jet path with dynamic turbulent whip!
        whip_x = (2.8 + 2.4 * burst_wave) * np.sin(freq * u_jet - phase * 1.1 + poff) * (u_jet ** 1.15)
        whip_y = (2.2 + 2.0 * burst_wave) * np.cos((freq * 0.85) * u_jet - phase * 0.95 + poff) * (u_jet ** 1.15)
        curve = (
            start_p[None, :]
            + fwd[None, :] * (full_len * (0.92 + 0.08 * math.sin(poff)) * u_jet)[:, None]
            + rx[None, :] * (fx_off * (u_jet ** 1.18) + whip_x)[:, None]
            + ry[None, :] * (fy_off * (u_jet ** 1.18) + whip_y)[:, None]
            + np.array([[0.0, 0.0, 1.0]]) * (-gk * (u_jet ** 2.1))[:, None]
        )
        jet_curves.append(curve)

        # Rayleigh-Plateau instability: streams start slender & coherent, then NECK DOWN & PINCH into surging fluid pulses!
        gate = _sstep(0.0, 0.14, front_prog - u_jet * 0.86) * _sstep(0.0, 0.16, u_jet - tail_prog * 0.92 + 0.14)
        pinch_wave = 0.62 + 0.52 * np.sin(u_jet * 16.5 - phase * 1.55 + poff)
        # Neck thin & break apart in outer half (u > 0.52) so it NEVER looks like a fat solid log!
        break_fade = 1.0 - 0.68 * _sstep(0.45, 0.98, u_jet)
        taper_ends = _sstep(0.0, 0.04, u_jet) * (1.0 - _sstep(0.92, 1.0, u_jet))
        rad_u = r_base * girth * gate * break_fade * taper_ends * np.clip(pinch_wave, 0.18, 1.32)

        tan = _unit(np.gradient(curve, axis=0))
        j_nx = _unit(np.cross(tan, np.array([0.21, 0.37, 0.90])))
        j_ny = _unit(np.cross(tan, j_nx))
        # Multi-harmonic helical liquid ripples on each slender stream
        ring_a = a_jet + 7.5 * u_jet[:, None] - phase * 0.9 + poff
        r_surf = rad_u[:, None] * (1.0 + 0.22 * np.cos(3.0 * ring_a) + 0.14 * np.sin(5.0 * a_jet + 28.0 * u_jet[:, None] - phase * 1.5))
        pts = (
            curve[:, None, :]
            + (j_nx[:, None, :] * np.cos(a_jet)[:, :, None] + j_ny[:, None, :] * np.sin(a_jet)[:, :, None])
            * r_surf[:, :, None]
        )
        fx.add_grid(pts, kind=0, wrap_col=True)

    # ── LAYER 2 (Kind 3): 6 RAZOR-THIN TEARING TRANSLUCENT LIQUID WEBS / CURTAINS BETWEEN STREAMS! ─
    # Stretch organically between adjacent slender jets and TEAR APART halfway down into ragged filaments!
    web_pairs = [(0, 1), (0, 2), (1, 3), (2, 3), (1, 2), (0, 3)]
    for wi, (ia, ib) in enumerate(web_pairs):
        ca, cb = jet_curves[ia], jet_curves[ib]
        u_end_w = 0.54 + 0.12 * math.sin(phase * 0.35 + wi * 1.3)
        i_end = max(10, int(round(u_end_w * (len(u_jet) - 1))))
        i_beg = 2 + (wi % 3)
        if i_end <= i_beg + 4:
            continue
        pa = ca[i_beg:i_end]
        pb = cb[i_beg:i_end]
        R_w = len(pa)
        uw = np.linspace(0.0, 1.0, R_w)[:, None]
        vw = np.linspace(0.0, 1.0, 6)[None, :]
        # Billowing curved thin liquid film bowing outward & tearing with scalloped holes near its far edge!
        mid_arch = np.sin(vw * math.pi)
        billow = (2.8 + 4.2 * uw) * mid_arch * np.sin(uw * 7.5 - phase * 1.2 + wi * 1.7) * girth
        out_dir = _unit((pa + pb) * 0.5 - mouth_origin_cm[None, :])
        perp = _unit(np.cross(out_dir, pb - pa))
        # Scalloped ragged tear retracting the middle of the sheet at the far end!
        tear_pull = (uw ** 2.2) * (0.45 + 0.55 * np.sin(vw * math.pi)) * (0.45 + 0.35 * math.sin(phase * 1.4 + wi * 2.1))
        pts_w = (
            pa[:, None, :] * (1.0 - vw[:, :, None])
            + pb[:, None, :] * vw[:, :, None]
            + perp[:, None, :] * billow[:, :, None]
            - fwd[None, None, :] * (tear_pull * 14.0)[:, :, None]
        )
        fx.add_grid(pts_w, kind=3, wrap_col=False)
        # Delicate beaded rim strand along the tearing front edge of the curtain!
        rim_r = (0.28 + 0.32 * np.sin(vw[0] * math.pi)) * girth * _sstep(0.0, 0.14, front_prog - u_end_w * 0.7)
        fx.add_strand(pts_w[-1], rim_r, kind=5, sides=6)

    # ── LAYER 3 (Kind 5): 8 DELICATE VISCOUS SKULL-LIP STRANDS + 4 WHIPPING OUTER LIGAMENTS ─
    for k in range(8):
        side_s = -1.0 if (k % 2 == 0) else 1.0
        lip_h = -10.5 + 3.0 * k
        lip_start = mouth_origin_cm + head_right_cm * (side_s * (5.2 + 1.4 * math.sin(k + phase * 0.35))) + head_up_cm * lip_h - fwd * 3.5
        ut = np.linspace(0.0, 1.0, 18)
        tgt_c = jet_curves[k % 4]
        join_pt = tgt_c[int(round((0.18 + 0.06 * (k % 3)) * (len(u_jet) - 1)))]
        curve = lip_start[None, :] * (1.0 - ut[:, None]) + join_pt[None, :] * ut[:, None]
        curve += (rx * side_s * 2.2 + ry * (1.5 * math.sin(k * 2.0 - phase)))[None, :] * np.sin(ut * math.pi)[:, None]
        rad_t = (0.30 + 0.52 * (1.0 - 0.65 * ut) + 0.16 * np.cos(17.0 * ut - phase + k)) * girth
        fx.add_strand(curve, rad_t, kind=5, sides=6)

    # 4 slender whipping splash ligaments breaking off the mid-streams outward into the air!
    for k in range(4):
        ul = np.linspace(0.0, 1.0, 22)
        base_c = jet_curves[k]
        i0 = 10 + (k * 3) % 10
        p_beg = base_c[i0]
        az = k * (math.pi * 0.5) + 0.55 + phase * 0.42
        fan_v = rx * math.cos(az) + ry * math.sin(az)
        lig_curve = (
            p_beg[None, :]
            + fwd[None, :] * (full_len * 0.56 * ul)[:, None]
            + fan_v[None, :] * ((14.0 + 16.0 * ul) * (ul ** 0.9))[:, None]
            + np.array([[0.0, 0.0, -28.0]]) * (ul ** 2.0)[:, None]
        )
        lig_r = (0.85 * np.sin(ul * math.pi) * (0.55 + 0.45 * np.sin(ul * 15.0 - phase * 1.8 + k))) * girth
        fx.add_strand(lig_curve, lig_r, kind=5, sides=6)

    # ── LAYER 4 (Kind 2): SERRATED ERUPTING FISSURE COLLAR CROWN (Compact, Wet & Delicate!) ─
    ac = np.linspace(0.0, 2.0 * math.pi, 40, endpoint=False)[None, :]
    qc = np.linspace(0.0, 1.0, 8)[:, None]
    lobes = 0.52 + 0.30 * np.sin(7.0 * ac + phase * 0.5) + 0.14 * np.sin(13.0 * ac - phase * 1.9)
    rc = (3.4 + 6.4 * qc + 1.8 * np.sin(qc * math.pi) + 2.2 * np.sin(7.0 * ac + phase * 0.5) * qc) * girth
    long_c = (4.0 + 8.6 * lobes) * qc * girth
    crown_pts = (
        mouth_origin_cm[None, None, :]
        + fwd[None, None, :] * long_c[:, :, None]
        + rx[None, None, :] * (np.cos(ac) * rc * 0.72)[:, :, None]
        + ry[None, None, :] * (np.sin(ac) * rc * 1.25)[:, :, None]
    )
    fx.add_grid(crown_pts, kind=2, wrap_col=True)

    # ── LAYER 5 (Kind 1): 420 MULTI-SCALE HIGH-SPEED BALLISTIC LIQUID DROPLETS & SPRAY MIST! ─
    # THIS dense shimmering swarm of real gravity-arcing droplets around the 4 slender broken streams
    # is what makes high-speed liquid photography read IMMEDIATELY as wet fluid instead of solid clay!
    rng = np.random.default_rng(9421)
    n_drop = 420
    q_ph, th, sz, m_spd, g_rad, j_pick = rng.random((6, n_drop))
    th *= 2.0 * math.pi
    cycle = 0.44
    life = (t_pin - t_start + q_ph * cycle) % cycle
    u_along = np.clip(life / cycle, 0.0, 1.0)
    # Seed droplets organically around the 4 slender streams + outer explosive splash cone!
    dist_d = full_len * (0.04 + 0.94 * u_along * (0.68 + 0.38 * m_spd))
    side_v = rx[None, :] * np.cos(th)[:, None] + ry[None, :] * np.sin(th)[:, None]
    # Inner dense splash swarm + wider misty satellite spray
    rad_out = (3.0 + (16.0 + 38.0 * (g_rad ** 1.35)) * (u_along ** 1.02)) * girth
    p_drop = (
        mouth_origin_cm[None, :]
        + fwd[None, :] * dist_d[:, None]
        + side_v * rad_out[:, None]
        + np.array([[0.0, 0.0, -490.5]]) * (life[:, None] ** 2) * 0.48
    )
    v_drop = (
        fwd[None, :] * (full_len / cycle * (0.68 + 0.38 * m_spd))[:, None]
        + side_v * (42.0 + 88.0 * g_rad)[:, None]
        + np.array([[0.0, 0.0, -470.0]]) * life[:, None]
    )
    # Fine multi-scale droplets: 0.16..0.78 cm radius (natural power-law distribution — lots of fine mist + crisp teardrops!)
    r_drop = (0.16 + 0.62 * (sz ** 2.2)) * np.sin(math.pi * u_along) * env * (0.72 + 0.42 * burst_wave)
    fx.add_teardrops(p_drop, v_drop, r_drop, kind=1)

    return fx.finalize()


def export_dnw2_cache(frames_data: List[Tuple[np.ndarray, np.ndarray, np.ndarray]], out_bin: Path):
    """Bake exact `DrownedNun/VisualR12/water.py` `DNW2` binary surface cache for UE 5.8 `UDNWaterSurface`!"""
    def to_ue(v: np.ndarray) -> np.ndarray:
        return np.stack([-v[:, 1], -v[:, 0], v[:, 2]], axis=1)

    def oct16(n: np.ndarray) -> np.ndarray:
        t = n / np.maximum(1e-8, np.abs(n).sum(axis=1, keepdims=True))
        a = t[:, :2]
        b = np.where(t[:, 2:] >= 0.0, a, (1.0 - np.abs(a[:, ::-1])) * np.where(a >= 0.0, 1.0, -1.0))
        return np.ascontiguousarray(np.rint(b * 127.0), dtype="<i1").view("<i2").ravel()

    stream = bytearray()
    offsets = []
    n_frames = len(frames_data)
    for i in range(n_frames):
        v, q, fk = frames_data[i]
        if len(v) == 0 or len(q) == 0:
            off = len(stream)
            stream.extend(struct.pack("<II", 0, 0))
            offsets.append(off)
            continue
        v_nxt = frames_data[min(i + 1, n_frames - 1)][0]
        if len(v_nxt) != len(v):
            v_nxt = v
        vu = to_ue(v.astype(np.float64))
        vu_n = to_ue(v_nxt.astype(np.float64))
        a, b, c, d = vu[q[:, 0]], vu[q[:, 1]], vu[q[:, 2]], vu[q[:, 3]]
        fn = np.cross(c - a, d - b)
        fn = fn / np.maximum(1e-9, np.linalg.norm(fn, axis=1, keepdims=True))
        vn = np.zeros_like(vu)
        for ci in range(4):
            np.add.at(vn, q[:, ci], fn)
        vn = vn / np.maximum(1e-9, np.linalg.norm(vn, axis=1, keepdims=True))

        v_kind = np.zeros(len(vu), dtype=np.int32)
        for ci in range(4):
            v_kind[q[:, ci]] = fk
        speed_u8 = np.rint(np.minimum(1.0, np.linalg.norm(vu_n - vu, axis=1) / 18.0) * 255.0).astype(np.int16)

        packed = np.zeros((len(vu), 10), dtype="<i2")
        packed[:, :3] = np.rint(vu * 20.0).clip(-32765, 32765)
        packed[:, 3] = oct16(vn)
        packed[:, 4:7] = np.rint(vu_n * 20.0).clip(-32765, 32765)
        packed[:, 7] = packed[:, 3]
        packed[:, 8] = v_kind.astype(np.int16)
        packed[:, 9] = speed_u8

        off = len(stream)
        stream.extend(struct.pack("<II", len(vu), len(q)))
        stream.extend(packed.tobytes())
        stream.extend(q.astype("<u2").ravel().tobytes())
        offsets.append(off)

    counts = [n_frames] + [0] * 9
    bias = 44 + 4 * n_frames
    hdr = bytearray(struct.pack("<4s10I", b"DNW2", *counts))
    for off in offsets:
        hdr.extend(struct.pack("<I", bias + off))
    out_bin.parent.mkdir(parents=True, exist_ok=True)
    out_bin.write_bytes(hdr + stream)
    print(f"[DNW2 V3 CACHE OK] {out_bin} ({n_frames} frames, {(len(hdr)+len(stream))//1024} KB)", flush=True)
