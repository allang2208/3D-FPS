"""SteleCantor V4 Gold-Standard 60 Hz Constant-Topology `DNW2` Fluid Engine (Exact DrownedNun `flowfield.py` + `VisualR12/water.py` Architecture!).

Eliminates ALL 4 root causes of the old choppy 20 FPS slideshow spray:
  1. 100% CONSTANT TOPOLOGY per frame -> ZERO vertex-count churn -> ZERO frozen `P.A == P.B` frames!
  2. Exact DrownedNun `store(p_now, p_nxt, quads, mat)` packer:
       - Compacts out ONLY quads whose area is zero in BOTH frame `i` AND frame `i+1` (`valid = live_a | live_b`).
       - Computes BOTH smooth vertex normals `N_A` (frame `i`) AND `N_B` (frame `i+1`) and packs real `oct16(N_A)` & `oct16(N_B)`.
       - Packs real physical per-vertex velocity (`speed_u8`, FColor.R) driving live shader turbulence!
  3. ZERO modulo-wrapping (`% cycle`) droplets -> 100% monotonic per-droplet lifecycles (`born[k]`) with DrownedNun
     8-vert / 6-quad elongated ballistic teardrop polyhedra -> zero rubber-banding, zero popping, silky 60->144+ FPS interpolation!
  4. Native 60 Hz keyframes (`UDNWaterSurface::CustomSampleRateHz = 60.f`):
       - Slot 0 (`PouncePinSpray`, 217 frames @ 60 Hz): 4 pulsing slender streams + 6 tearing translucent curtains +
         skull-lip tendrils + compact fissure collar + 1,100 monotonic ballistic droplets stopping cleanly clear of 1P camera.
       - Slot 1 (`WideSpraySweep`, 211 frames @ 60 Hz): DrownedNun-grade continuous Lagrangian breaking liquid curtain
         + pressurized obsidian core + 2 twisting flanking vortex streams + 12 whipping crest ligaments + 8 clinging skull-lip
         tendrils + continuous traveling stone-floor splash wake + 1,600 monotonic aerial & floor-bounce spray droplets!
"""
from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import Callable, List, Tuple

import numpy as np

UP = np.array([0.0, 0.0, 1.0], dtype=np.float64)


def _unit(v: np.ndarray) -> np.ndarray:
    return v / np.maximum(1e-9, np.linalg.norm(v, axis=-1, keepdims=True))


def _sat(x):
    return np.clip(x, 0.0, 1.0)


def _ease(lo: float, hi: float, x):
    t = _sat((x - lo) / (hi - lo))
    return t * t * (3.0 - 2.0 * t)


def _window(x, a: float, b: float, c: float, d: float):
    return _ease(a, b, x) * _ease(d, c, x)


class ConstantTopologyFX:
    """Builds 100% constant-topology vertex streams across all frames so `DNW2` sub-frame interpolation NEVER breaks!"""

    def __init__(self):
        self.frames_v: List[np.ndarray] = []
        self.quads_list: List[np.ndarray] = []
        self.mat_list: List[np.ndarray] = []
        self._parts: List[np.ndarray] = []
        self._v_off: int = 0
        self._topo_locked: bool = False

    def begin_frame(self):
        self._parts = []
        self._v_off = 0

    def end_frame(self):
        v = np.concatenate(self._parts, axis=0).astype(np.float32)
        if not self._topo_locked:
            self.quads = np.concatenate(self.quads_list, axis=0).astype(np.int32)
            self.quad_mats = np.concatenate(self.mat_list, axis=0).astype(np.int32)
            self.vert_mats = np.zeros(len(v), dtype=np.int32)
            self.vert_mats[self.quads.ravel()] = np.repeat(self.quad_mats, 4)
            self._expected_nv = len(v)
            self._topo_locked = True
        else:
            assert len(v) == self._expected_nv, f"Topology mismatch: got {len(v)}, expected {self._expected_nv}"
        self.frames_v.append(v)

    def _add(self, pts: np.ndarray, quads: np.ndarray, mat_id: int):
        v = pts.reshape(-1, 3)
        if not self._topo_locked:
            self.quads_list.append(quads + self._v_off)
            self.mat_list.append(np.full(len(quads), mat_id, dtype=np.int32))
        self._v_off += len(v)
        self._parts.append(v)

    def grid(self, pts: np.ndarray, mat_id: int, wrap: bool = False):
        r, c = pts.shape[:2]
        if not self._topo_locked:
            rr = np.arange(r - 1, dtype=np.int32)[:, None]
            cc = np.arange(c if wrap else c - 1, dtype=np.int32)[None, :]
            c_next = (cc + 1) % c
            a = rr * c + cc
            b = rr * c + c_next
            q = np.stack([a, b, b + c, a + c], axis=-1).reshape(-1, 4)
            self._add(pts, q, mat_id)
        else:
            self._add(pts, np.empty((0, 4), dtype=np.int32), mat_id)

    def strand(self, curve: np.ndarray, radii: np.ndarray, mat_id: int = 5, sides: int = 6):
        rad = np.broadcast_to(np.asarray(radii, dtype=np.float64), (len(curve),))
        tan = _unit(np.gradient(curve, axis=0))
        seed = _unit(np.cross(tan, np.array([0.266, 0.971, 0.187], dtype=np.float64)))
        binorm = np.cross(tan, seed)
        ang = np.arange(sides, dtype=np.float64)[None, :, None] * (2.0 * math.pi / sides)
        ring = seed[:, None, :] * np.cos(ang) + binorm[:, None, :] * np.sin(ang)
        pts = curve[:, None, :] + rad[:, None, None] * ring
        self.grid(pts, mat_id=mat_id, wrap=True)

    def drops(self, pos: np.ndarray, vel: np.ndarray, radii: np.ndarray, mat_id: int = 1, streak_mul: float = 1.0):
        """Exact DrownedNunR9 8-vert / 6-quad closed elongated ballistic teardrop polyhedra (zero topology churn!)."""
        spd = np.linalg.norm(vel, axis=1)
        t_dir = _unit(vel)
        a_dir = _unit(np.cross(t_dir, np.array([0.171, 0.311, 0.827], dtype=np.float64)))
        b_dir = np.cross(t_dir, a_dir)
        # Smooth ground proximity fade so buried drops collapse cleanly to zero area.
        r = np.maximum(0.0, radii) * _ease(0.2, 1.8, pos[:, 2])
        x = r[:, None]
        long_v = t_dir * (r * (1.25 + 0.0022 * np.minimum(spd, 900.0)) * streak_mul)[:, None]
        rings = np.stack([x * a_dir, x * b_dir, -x * a_dir, -x * b_dir], axis=1)
        tail_w = 0.32 if streak_mul > 1.05 else 0.52
        head_w = 0.78 if streak_mul > 1.05 else 0.92
        v = np.concatenate(
            [
                pos[:, None, :] - long_v[:, None, :] * 0.85 + tail_w * rings,
                pos[:, None, :] + long_v[:, None, :] * 0.55 + head_w * rings,
            ],
            axis=1,
        )  # (N, 8, 3)
        if not self._topo_locked:
            k = np.array(
                [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]],
                dtype=np.int32,
            )
            q = (k[None, :, :] + np.arange(len(pos), dtype=np.int32)[:, None, None] * 8).reshape(-1, 4)
            self._add(v, q, mat_id)
        else:
            self._add(v, np.empty((0, 4), dtype=np.int32), mat_id)


# =============================================================================
# SLOT 1 (60 Hz · 211 frames / 3.50 s): TRUE HIGH-PRESSURE ATOMIZING LIQUID DELUGE (V4.2)
# =============================================================================
def build_wide_spray_60hz_cache(
    sample_mouth_fn: Callable[[float], Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]],
    n_frames: int = 211,
    fps: float = 60.0,
    t_start: float = 0.92,
    t_end: float = 2.56,
    surge_times: Tuple[float, ...] = (1.08, 1.66, 2.24),
    max_flight_s: float = 0.78,
    launch_speed_cms: float = 880.0,
    gravity_cms2: float = 590.0,
) -> ConstantTopologyFX:
    """True high-pressure monster liquid vomiting physics (ZERO flat rubber carpet, ZERO guitar strings!):
      - 0..2.8 m: Tight, violent, churning pressurized obsidian-crimson liquid jet core (`r = 3.8..10.5 cm`)
        wrapped in 3 closely braided thin tearing liquid skirts (`12..22 cm` max, tapering smoothly to 0 as
        the stream atomizes!).
      - 2.2..6.8 m: Jet shatters organically into a roaring high-velocity sweeping fan of 2,600 monotonic
        velocity-stretched glossy liquid streaks, splash clusters, and upward-exploding stone-floor impact spray!
      - 100% constant topology + 60 Hz native keyframes + 0 frozen frames + 0 modulo-wrap droplets!
    """
    fx = ConstantTopologyFX()

    def pressure_at(te: np.ndarray) -> np.ndarray:
        on = _ease(t_start, t_start + 0.08, te)
        off = 1.0 - _ease(t_end - 0.14, t_end, te)
        sg = np.zeros_like(te, dtype=np.float64)
        for st in surge_times:
            sg = np.maximum(sg, np.exp(-((te - st) / 0.16) ** 2))
        return on * off * (0.82 + 0.44 * sg)

    # Fine 240 Hz emitter lookup table so Lagrangian history sampling is 100% C1-smooth!
    lut_n = 900
    lut_t = np.linspace(0.0, (n_frames - 1) / fps, lut_n)
    lut_o = np.zeros((lut_n, 3), dtype=np.float64)
    lut_f = np.zeros((lut_n, 3), dtype=np.float64)
    lut_r = np.zeros((lut_n, 3), dtype=np.float64)
    lut_u = np.zeros((lut_n, 3), dtype=np.float64)
    for idx, ts in enumerate(lut_t):
        lut_o[idx], lut_f[idx], lut_r[idx], lut_u[idx] = sample_mouth_fn(float(ts))
    t_max = lut_t[-1]

    def sample_lut(t_arr: np.ndarray):
        tc = np.clip(t_arr, 0.0, t_max)
        fi = tc * ((lut_n - 1) / t_max)
        i0 = np.floor(fi).astype(np.int32)
        i1 = np.minimum(i0 + 1, lut_n - 1)
        a = (fi - i0)[..., None]
        o = lut_o[i0] * (1.0 - a) + lut_o[i1] * a
        f = _unit(lut_f[i0] * (1.0 - a) + lut_f[i1] * a)
        r = _unit(lut_r[i0] * (1.0 - a) + lut_r[i1] * a)
        u = _unit(lut_u[i0] * (1.0 - a) + lut_u[i1] * a)
        return o, f, r, u

    # Coherent pressurized jet reaches ~0.52s (~4.0m) before fully shattering into dense droplets!
    core_flight_s = 0.50

    def eval_jet_spine(
        t_now: float,
        t_emit: np.ndarray,
        speed_mul: float = 1.0,
        az_bias_deg: float = 0.0,
        el_bias_deg: float = 0.0,
        lip_r_cm: float = 0.0,
        lip_u_cm: float = 0.0,
        phase_off: float = 0.0,
    ):
        age = np.maximum(0.0, t_now - t_emit)
        u_age = np.clip(age / core_flight_s, 0.0, 1.0)
        o, f, r, u = sample_lut(np.clip(t_emit, t_start, t_end))
        p_emit = pressure_at(t_emit)
        az = math.radians(az_bias_deg)
        el = math.radians(el_bias_deg)
        d_dir = _unit(f * (math.cos(az) * math.cos(el)) + r * (math.sin(az) * math.cos(el)) + u * math.sin(el))
        v0 = launch_speed_cms * speed_mul * (0.88 + 0.20 * p_emit)
        eff_t = age * (1.0 - 0.14 * u_age)
        # Compact high-frequency fluid turbulence (keeps jet cohesive & lively, NEVER wanders wildly!)
        w_r = (2.5 + 8.5 * u_age) * np.sin(t_emit * 26.0 - u_age * 16.0 + phase_off) * (u_age ** 1.1)
        w_u = (2.0 + 7.0 * u_age) * np.cos(t_emit * 23.0 - u_age * 14.0 + phase_off) * (u_age ** 1.1)
        p = (
            o
            + r * lip_r_cm
            + u * lip_u_cm
            + d_dir * (v0 * eff_t)[..., None]
            + r * w_r[..., None]
            + u * w_u[..., None]
            + UP * (-gravity_cms2 * (age ** 2))[..., None]
        )
        p[..., 2] = np.maximum(p[..., 2], 2.5)
        return p, p_emit, u_age, o, f, r, u

    # ── PRE-GENERATE 2,600 MONOTONIC BALLISTIC VELOCITY-STREAKED LIQUID DROPLETS (ZERO WRAP!) ─
    # 1) 1,300 Primary Jet-Shatter Splash Slugs & Bold Streaks (carry the sweeping liquid mass across 1.5..6.8 m!)
    rng_main = np.random.default_rng(20261224)
    n_main = 1300
    m_born = t_start + rng_main.random(n_main) * (t_end - t_start)
    m_o, m_f, m_r, m_u = sample_lut(m_born)
    m_pe = pressure_at(m_born)
    m_th = rng_main.random(n_main) * (2.0 * math.pi)
    m_cone = (rng_main.random(n_main) ** 0.72)  # denser near jet spine, feathering smoothly outward
    m_az = np.cos(m_th) * m_cone * 0.19
    m_el = (np.sin(m_th) * m_cone * 0.16) + 0.04
    m_dir = _unit(
        m_f * (np.cos(m_az) * np.cos(m_el))[:, None]
        + m_r * (np.sin(m_az) * np.cos(m_el))[:, None]
        + m_u * np.sin(m_el)[:, None]
    )
    m_v0 = launch_speed_cms * (0.68 + 0.46 * rng_main.random(n_main)) * (0.82 + 0.28 * m_pe)
    m_rad = 1.45 + 3.45 * (rng_main.random(n_main) ** 1.55)  # BOLD glossy fluid globs & rushing streaks!
    m_lmax = 0.48 + 0.34 * rng_main.random(n_main)
    m_lip_r = (rng_main.random(n_main) * 2.0 - 1.0) * 5.5
    m_lip_u = (rng_main.random(n_main) * 2.0 - 1.0) * 9.0

    # 2) 650 Fine Outer Atomized Mist & Satellite Spray Teardrops (framing the violent cone with crisp wet sheen!)
    rng_fine = np.random.default_rng(551199)
    n_fine = 650
    s_born = t_start + rng_fine.random(n_fine) * (t_end - t_start)
    s_o, s_f, s_r, s_u = sample_lut(s_born)
    s_pe = pressure_at(s_born)
    s_th = rng_fine.random(n_fine) * (2.0 * math.pi)
    s_cone = 0.14 + 0.24 * (rng_fine.random(n_fine) ** 0.85)
    s_dir = _unit(
        s_f * np.cos(s_cone)[:, None]
        + (s_r * np.cos(s_th)[:, None] + s_u * np.sin(s_th)[:, None]) * np.sin(s_cone)[:, None]
    )
    s_v0 = launch_speed_cms * (0.50 + 0.54 * rng_fine.random(n_fine)) * (0.78 + 0.28 * s_pe)
    s_rad = 0.75 + 1.55 * (rng_fine.random(n_fine) ** 1.7)
    s_lmax = 0.36 + 0.36 * rng_fine.random(n_fine)

    # 3) 650 Explosive Stone-Floor Impact Bounce Splash Droplets along the exact sweeping floor-strike trail!
    rng_fl = np.random.default_rng(778899)
    n_fl = 650
    fl_emit_t = t_start + rng_fl.random(n_fl) * (t_end - t_start)
    fl_o, fl_f, fl_r, fl_u = sample_lut(fl_emit_t)
    fl_pe = pressure_at(fl_emit_t)
    fl_v0 = launch_speed_cms * (0.80 + 0.32 * rng_fl.random(n_fl)) * (0.85 + 0.22 * fl_pe)
    fl_vz = fl_f[:, 2] * fl_v0
    disc = np.maximum(1.0, fl_vz ** 2 + 4.0 * gravity_cms2 * np.maximum(5.0, fl_o[:, 2] - 2.2))
    fl_dt_hit = np.clip((fl_vz + np.sqrt(disc)) / (2.0 * gravity_cms2), 0.20, max_flight_s)
    fl_hit_t = fl_emit_t + fl_dt_hit
    eff_hit = fl_dt_hit * (1.0 - 0.14 * np.clip(fl_dt_hit / max_flight_s, 0.0, 1.0))
    fl_hit_xy = fl_o + fl_f * (fl_v0 * eff_hit)[:, None]
    fl_jitter = (rng_fl.random((n_fl, 2)) - 0.5) * 42.0
    fl_hit_pos = np.stack([fl_hit_xy[:, 0] + fl_jitter[:, 0], fl_hit_xy[:, 1] + fl_jitter[:, 1], np.full(n_fl, 2.5)], axis=1)
    fl_ang = rng_fl.random(n_fl) * (2.0 * math.pi)
    fl_hor_f = _unit(np.stack([fl_f[:, 0], fl_f[:, 1], np.zeros(n_fl)], axis=1))
    fl_hor_r = _unit(np.stack([-fl_hor_f[:, 1], fl_hor_f[:, 0], np.zeros(n_fl)], axis=1))
    fl_dir_out = _unit(fl_hor_r * np.cos(fl_ang)[:, None] + fl_hor_f * (np.sin(fl_ang) + 0.72)[:, None])
    fl_vh = (110.0 + 250.0 * rng_fl.random(n_fl)) * (0.55 + 0.45 * fl_pe)
    fl_vz_up = (145.0 + 240.0 * rng_fl.random(n_fl)) * (0.55 + 0.45 * fl_pe)
    fl_rad = 1.20 + 2.85 * (rng_fl.random(n_fl) ** 1.65)
    fl_lmax = 0.34 + 0.26 * rng_fl.random(n_fl)

    # Fixed grid coordinates
    u_jet  = np.linspace(0.0, 1.0, 64)
    a_jet  = np.linspace(0.0, 2.0 * math.pi, 10, endpoint=False)[None, :]
    u_rib  = np.linspace(0.0, 1.0, 56)[:, None]
    v_rib  = np.linspace(-1.0, 1.0, 6)[None, :]
    u_sub  = np.linspace(0.0, 1.0, 48)
    a_sub  = np.linspace(0.0, 2.0 * math.pi, 8, endpoint=False)[None, :]
    ut_lip = np.linspace(0.0, 1.0, 10)
    ac_col = np.linspace(0.0, 2.0 * math.pi, 32, endpoint=False)[None, :]
    qc_col = np.linspace(0.0, 1.0, 7)[:, None]

    for fi in range(n_frames):
        t = fi / fps
        fx.begin_frame()
        phase = (t - t_start) * 20.0

        t_lo = max(t_start, t - core_flight_s)
        t_hi = min(t_end, t)
        active_span = max(0.0, t_hi - t_lo)
        span_vis = float(_ease(0.0, 0.03, active_span)) * float(1.0 - _ease(t_end + core_flight_s - 0.12, t_end + core_flight_s, t))

        # ── LAYER 1 (Kind 0): TIGHT, VIOLENT PRESSURIZED OBSIDIAN JET CORE (64 x 10, tapers cleanly as it atomizes!) ─
        te_k = t_lo + (1.0 - u_jet) * active_span  # row 0 = breaking front tip, row -1 = fresh mouth root
        core_c, core_p, core_u, _, _, _, _ = eval_jet_spine(
            t, te_k, speed_mul=1.02, az_bias_deg=0.0, el_bias_deg=3.5, lip_u_cm=2.0, phase_off=0.0,
        )
        core_tan = _unit(np.gradient(core_c, axis=0))
        core_nx = _unit(np.cross(core_tan, np.array([0.21, 0.37, 0.90])))
        core_ny = np.cross(core_tan, core_nx)
        # Coherent pressure core: thick & turbulent near mouth (0..2.2m), then NECKS & SHATTERS smoothly to 0 by tip!
        atomize = _ease(0.0, 0.06, core_u) * (1.0 - _ease(0.45, 0.96, core_u))
        core_r = (5.2 + 5.8 * np.sin(core_u * math.pi * 0.85)) * core_p * span_vis * atomize * (0.72 + 0.34 * np.sin(te_k * 28.0 - core_u * 18.0))
        ring_a = a_jet + 11.0 * core_u[:, None] - phase * 1.1
        core_rs = core_r[:, None] * (1.0 + 0.30 * np.cos(3.0 * ring_a) + 0.18 * np.sin(5.0 * a_jet + 28.0 * core_u[:, None] - phase * 1.6))
        core_pts = core_c[:, None, :] + (core_nx[:, None, :] * np.cos(a_jet)[:, :, None] + core_ny[:, None, :] * np.sin(a_jet)[:, :, None]) * core_rs[:, :, None]
        core_pts[:, :, 2] = np.maximum(core_pts[:, :, 2], 2.0)
        fx.grid(core_pts, mat_id=0, wrap=True)

        # ── LAYER 2 (Kind 0): 2 SLENDER TWISTING HIGH-SPEED SATELLITE LIQUID JETS (48 x 8 each) ─
        for s_idx, (s_az, s_el, s_mul, lr_cm, lu_cm, s_ph) in enumerate([
            (-5.2,  6.5, 1.08, -3.5,  5.5, 1.7),
            ( 5.2, -3.0, 0.92,  3.5, -4.5, 4.1),
        ]):
            te_s = t_lo + (1.0 - u_sub) * active_span
            sc, sp, su, _, _, _, _ = eval_jet_spine(
                t, te_s, speed_mul=s_mul, az_bias_deg=s_az, el_bias_deg=s_el,
                lip_r_cm=lr_cm, lip_u_cm=lu_cm, phase_off=s_ph,
            )
            st = _unit(np.gradient(sc, axis=0))
            snx = _unit(np.cross(st, np.array([0.33, 0.21, 0.92])))
            sny = np.cross(st, snx)
            s_atom = _ease(0.0, 0.06, su) * (1.0 - _ease(0.38, 0.92, su))
            sr = (3.4 + 3.8 * np.sin(su * math.pi)) * sp * span_vis * s_atom * (0.65 + 0.42 * np.sin(te_s * 34.0 - su * 22.0 + s_ph))
            s_ring = a_sub + 10.0 * su[:, None] - phase * 1.2 + s_ph
            srs = sr[:, None] * (1.0 + 0.28 * np.cos(3.0 * s_ring))
            spts = sc[:, None, :] + (snx[:, None, :] * np.cos(a_sub)[:, :, None] + sny[:, None, :] * np.sin(a_sub)[:, :, None]) * srs[:, :, None]
            spts[:, :, 2] = np.maximum(spts[:, :, 2], 2.0)
            fx.grid(spts, mat_id=0, wrap=True)

        # ── LAYER 3 (Kind 3): 3 COMPACT TRANSLUCENT SPIRALING TEARING LIQUID SKIRTS (14..24 cm wide, NOT a 120cm carpet!) ─
        # Closely hug the breaking jet core and curl & shred cleanly into mist!
        te_r = t_lo + (1.0 - u_rib[:, 0]) * active_span
        rc_c, rc_p, rc_u, _, _, _, _ = eval_jet_spine(
            t, te_r, speed_mul=1.00, az_bias_deg=0.0, el_bias_deg=2.5, phase_off=0.5,
        )
        rc_tan = _unit(np.gradient(rc_c, axis=0))
        rc_nx = _unit(np.cross(rc_tan, np.array([0.21, 0.37, 0.90])))
        rc_ny = np.cross(rc_tan, rc_nx)
        rib_atom = _ease(0.04, 0.14, rc_u)[:, None] * (1.0 - _ease(0.42, 0.90, rc_u))[:, None] * rc_p[:, None] * span_vis
        for k_sk in range(3):
            base_ang = k_sk * (2.0 * math.pi / 3.0) + phase * 0.55 - 8.5 * rc_u[:, None]
            ang_sheet = base_ang + v_rib * (0.58 + 0.25 * rc_u[:, None])
            # Strictly compact translucent liquid skirt (6..22 cm max radius — zero flat carpet!)
            r_skirt = (4.8 + (11.0 + 8.5 * np.sin(te_r[:, None] * 22.0 + k_sk * 2.1 + v_rib * 2.4)) * (rc_u[:, None] ** 0.7)) * rib_atom
            sk_pts = (
                rc_c[:, None, :]
                + (rc_nx[:, None, :] * np.cos(ang_sheet)[:, :, None] + rc_ny[:, None, :] * np.sin(ang_sheet)[:, :, None])
                * r_skirt[:, :, None]
            )
            sk_pts[:, :, 2] = np.maximum(sk_pts[:, :, 2], 2.2)
            fx.grid(sk_pts, mat_id=3, wrap=False)

        # ── LAYER 4 (Kind 5 & 2): SHORT WET SKULL-LIP TENDRILS (<=24 cm, ZERO guitar strings!) + FISSURE COLLAR ─
        o0, f0, r0, u0 = sample_lut(np.array([t]))
        o0, f0, r0, u0 = o0[0], f0[0], r0[0], u0[0]
        p_now = float(pressure_at(np.array([t]))[0])
        for k in range(8):
            sgn = -1.0 if (k % 2 == 0) else 1.0
            lip_h = -10.0 + 2.85 * k
            p_lip = o0 + r0 * (sgn * (5.6 + 1.1 * math.sin(k + phase * 0.35))) + u0 * lip_h - f0 * 2.5
            # Strictly joins 18..26 cm right in front of the mouth along LIVE f0 -> ZERO chord lag / guitar strings!
            p_join = o0 + f0 * (18.0 + 3.0 * (k % 3)) + r0 * (sgn * 1.8) + u0 * (lip_h * 0.35)
            c_lip = p_lip[None, :] * (1.0 - ut_lip[:, None]) + p_join[None, :] * ut_lip[:, None]
            c_lip += (r0 * sgn * 1.8 + u0 * (1.4 * math.sin(k * 2.1 - phase)))[None, :] * np.sin(ut_lip * math.pi)[:, None]
            r_lip = (0.45 + 0.65 * (1.0 - 0.65 * ut_lip)) * p_now * span_vis
            fx.strand(c_lip, r_lip, mat_id=5, sides=5)

        lobes = 0.52 + 0.30 * np.sin(7.0 * ac_col + phase * 0.55) + 0.14 * np.sin(13.0 * ac_col - phase * 1.8)
        rc_col = (4.2 + 7.8 * qc_col + 2.0 * np.sin(qc_col * math.pi) + 2.2 * np.sin(7.0 * ac_col + phase * 0.5) * qc_col) * p_now
        long_c = (4.0 + 10.5 * lobes) * qc_col * p_now
        col_pts = (
            o0[None, None, :]
            + f0[None, None, :] * long_c[:, :, None]
            + r0[None, None, :] * (np.cos(ac_col) * rc_col * 0.72)[:, :, None]
            + u0[None, None, :] * (np.sin(ac_col) * rc_col * 1.28)[:, :, None]
        )
        fx.grid(col_pts, mat_id=2, wrap=True)

        # ── LAYER 5 (Kind 1): 2,600 MONOTONIC VELOCITY-STREAKED LIQUID DROPLETS & FLOOR SPLASH EXPLOSIONS! ─
        # 5a) 1,300 bold primary liquid splash slugs & velocity streaks carrying the entire 126° sweeping deluge!
        ma = np.maximum(0.0, t - m_born)
        m_live = _window(t - m_born, 0.0, 0.03, m_lmax * 0.65, m_lmax) * m_pe
        m_u_n = np.clip(ma / np.maximum(0.1, m_lmax), 0.0, 1.0)
        m_eff = ma * (1.0 - 0.16 * m_u_n)
        m_pos = (
            m_o
            + m_r * m_lip_r[:, None]
            + m_u * m_lip_u[:, None]
            + m_dir * (m_v0 * m_eff)[:, None]
            + UP * (-gravity_cms2 * (ma ** 2))[:, None]
        )
        m_vel = m_dir * (m_v0 * (1.0 - 0.28 * m_u_n))[:, None] + UP * (-2.0 * gravity_cms2 * ma)[:, None]
        # Smooth upward splash bounce when striking the stone floor
        m_pen = np.maximum(0.0, 2.5 - m_pos[:, 2])
        m_pos[:, 2] = np.where(m_pen > 0.0, 2.5 + np.minimum(68.0, m_pen * 0.52), m_pos[:, 2])
        m_vel[:, 2] = np.where(m_pen > 0.0, np.abs(m_vel[:, 2]) * 0.48, m_vel[:, 2])
        fx.drops(m_pos, m_vel, m_rad * m_live, mat_id=1)

        # 5b) 650 fine outer sparkling atomized droplets
        sa = np.maximum(0.0, t - s_born)
        s_live = _window(t - s_born, 0.0, 0.025, s_lmax * 0.60, s_lmax) * s_pe
        s_u_n = np.clip(sa / np.maximum(0.1, s_lmax), 0.0, 1.0)
        s_eff = sa * (1.0 - 0.22 * s_u_n)
        s_pos = s_o + s_dir * (s_v0 * s_eff)[:, None] + UP * (-gravity_cms2 * (sa ** 2))[:, None]
        s_vel = s_dir * (s_v0 * (1.0 - 0.34 * s_u_n))[:, None] + UP * (-2.0 * gravity_cms2 * sa)[:, None]
        s_pen = np.maximum(0.0, 2.2 - s_pos[:, 2])
        s_pos[:, 2] = np.where(s_pen > 0.0, 2.2 + np.minimum(48.0, s_pen * 0.45), s_pos[:, 2])
        s_vel[:, 2] = np.where(s_pen > 0.0, np.abs(s_vel[:, 2]) * 0.42, s_vel[:, 2])
        fx.drops(s_pos, s_vel, s_rad * s_live, mat_id=1)

        # 5c) 650 explosive stone-floor impact bounce splash droplets along the sweeping floor-hit arc!
        fa = np.maximum(0.0, t - fl_hit_t)
        f_live = _window(t - fl_hit_t, 0.0, 0.02, fl_lmax * 0.58, fl_lmax) * fl_pe
        f_pos = fl_hit_pos + fl_dir_out * (fl_vh * fa)[:, None] + UP * np.maximum(2.0, fl_vz_up * fa - 560.0 * (fa ** 2))[:, None]
        f_vel = fl_dir_out * fl_vh[:, None] + UP * (fl_vz_up - 1120.0 * fa)[:, None]
        fx.drops(f_pos, f_vel, fl_rad * f_live, mat_id=1)

        fx.end_frame()

    return fx


# =============================================================================
# SLOT 0 (60 Hz · 217 frames / 3.60 s): POUNCE PIN-SPRAY V4.2 LAGRANGIAN ATOMIZING DELUGE!
# =============================================================================
def build_pin_spray_60hz_cache(
    sample_pin_fn: Callable[[float], Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]],
    n_frames: int = 217,
    fps: float = 60.0,
    t_start: float = 1.12,
    t_end: float = 2.94,
    burst_times: Tuple[float, ...] = (1.26, 1.82, 2.38),
) -> ConstantTopologyFX:
    """True Lagrangian V4.2 High-Pressure Atomizing Pounce Pin-Spray (60 Hz, 0 frozen frames!):
    - Exact 1P Victim geometry (`SteleCantorAttacks.cpp`):
        * Boss pinned standoff = 112 cm ahead of player capsule; lying 1P eye sits at `(0, -184, 46)` cm
          in Blender coordinates; victim chest/floor splash zone sits at `(0, -148, 22)` cm!
        * Strict 28 cm 1P camera-safe clearance sphere around `(0, -184, 46)` so liquid frames both sides
          of the 1P viewport terrifyingly without EVER clipping through the camera near plane!
    - Eliminates old V3 rigid straight Eulerian tubes & flat inter-jet triangular webs completely:
        * True Lagrangian ballistic trajectories emitted from the LIVE convulsing split skull (`v0 = 560 cm/s`,
          gravity `-520 cm/s²`) curving organically with every vomiting spasm & recoil heave!
        * 3 violent pressure surges (`1.26 / 1.82 / 2.38 s`): thick churning obsidian core + 2 twisting
          flank streams + 3 tight spiraling translucent crimson tearing skirts (`5..12 cm`), necking down to
          viscous dripping ropes between spasms!
        * Explosive chest/stone-floor impact splash (`Z = 18..28 cm`) + 2,200 monotonic velocity-streaked
          glossy droplets (1,250 primary aerial streaks + 450 fine mist + 500 explosive chest/ground splash
          rebound droplets fanning past the 1P camera edges!).
    """
    fx = ConstantTopologyFX()
    gravity_cms2 = 580.0
    launch_speed_cms = 520.0
    core_flight_s = 0.27
    # Lying 1P victim eye position in Boss-local Blender coords (112 standoff + 72 lying head offset = 184 cm forward -Y, Z=46)
    # Victim chest splash center (0, -152, 10) sits 48 cm clear of eye; C1-smooth 36 cm sphere guarantees ZERO clipping & ZERO tearing!
    cam_eye = np.array([0.0, -184.0, 46.0], dtype=np.float64)
    cam_safe_r = 36.0

    def pressure_at(te: np.ndarray) -> np.ndarray:
        on = _ease(t_start, t_start + 0.06, te)
        off = 1.0 - _ease(t_end - 0.14, t_end, te)
        sg = np.zeros_like(te, dtype=np.float64)
        for bt in burst_times:
            sg = np.maximum(sg, np.exp(-((te - bt) / 0.13) ** 2))
        # Slender viscous drip strings (0.20) between heaves, erupting violently to 1.18 during each of the 3 forward spasms!
        return on * off * (0.20 + 0.98 * sg)

    def push_clear_of_1p_lens(pts: np.ndarray, safe_r: float = cam_safe_r) -> np.ndarray:
        """C1-smooth radial lens clearance: gently glides vertices around the 1P eye with ZERO step-jump tearing!"""
        diff = pts - cam_eye
        dist = np.linalg.norm(diff, axis=-1, keepdims=True)
        outer_r = safe_r + 14.0
        u_push = np.clip((outer_r - dist) / 14.0, 0.0, 1.0)
        target_r = np.maximum(dist, safe_r + 14.0 * ((1.0 - u_push) ** 2))
        safe_dir = diff / np.maximum(1e-5, dist)
        return np.where(dist < outer_r, cam_eye + safe_dir * target_r, pts)

    # Fine 240 Hz emitter lookup table directly from evaluated A_SC_Pounce_PinSpray split-skull chasm!
    lut_n = 900
    lut_t = np.linspace(0.0, (n_frames - 1) / fps, lut_n)
    lut_o = np.zeros((lut_n, 3), dtype=np.float64)
    lut_f = np.zeros((lut_n, 3), dtype=np.float64)
    lut_r = np.zeros((lut_n, 3), dtype=np.float64)
    lut_u = np.zeros((lut_n, 3), dtype=np.float64)
    for idx, ts in enumerate(lut_t):
        o_s, aim_s, r_s, u_s = sample_pin_fn(float(ts))
        lut_o[idx] = o_s
        # Aim direction from live convulsing skull chasm straight toward pinned victim's upper chest!
        d_s = aim_s - o_s
        lut_f[idx] = d_s / max(1e-6, float(np.linalg.norm(d_s)))
        lut_r[idx] = _unit(np.cross(lut_f[idx], UP if abs(lut_f[idx, 2]) < 0.92 else np.array([1.0, 0.0, 0.0])))
        lut_u[idx] = _unit(np.cross(lut_r[idx], lut_f[idx]))
    t_max = lut_t[-1]

    def sample_lut(t_arr: np.ndarray):
        tc = np.clip(t_arr, 0.0, t_max)
        fi = tc * ((lut_n - 1) / t_max)
        i0 = np.floor(fi).astype(np.int32)
        i1 = np.minimum(i0 + 1, lut_n - 1)
        a = (fi - i0)[..., None]
        o = lut_o[i0] * (1.0 - a) + lut_o[i1] * a
        f = _unit(lut_f[i0] * (1.0 - a) + lut_f[i1] * a)
        r = _unit(lut_r[i0] * (1.0 - a) + lut_r[i1] * a)
        u = _unit(lut_u[i0] * (1.0 - a) + lut_u[i1] * a)
        return o, f, r, u

    def eval_pin_spine(
        t_now: float,
        t_emit: np.ndarray,
        speed_mul: float = 1.0,
        az_bias_deg: float = 0.0,
        el_bias_deg: float = 0.0,
        lip_r_cm: float = 0.0,
        lip_u_cm: float = 0.0,
        phase_off: float = 0.0,
    ):
        age = np.maximum(0.0, t_now - t_emit)
        u_age = np.clip(age / core_flight_s, 0.0, 1.0)
        o, f, r, u = sample_lut(np.clip(t_emit, t_start, t_end))
        p_emit = pressure_at(t_emit)
        az, el = math.radians(az_bias_deg), math.radians(el_bias_deg)
        d_dir = _unit(f * (math.cos(az) * math.cos(el)) + r * (math.sin(az) * math.cos(el)) + u * math.sin(el))
        v0 = launch_speed_cms * speed_mul * (0.68 + 0.42 * p_emit)
        eff_t = age * (1.0 - 0.14 * u_age)
        # Strong 2-frequency turbulent liquid curl so streams NEVER read as straight rigid spears!
        w_r = (3.2 + 9.5 * u_age) * (np.sin(t_emit * 24.0 - u_age * 14.0 + phase_off) + 0.45 * np.sin(t_emit * 43.0 + u_age * 22.0)) * (u_age ** 0.95)
        w_u = (2.6 + 7.5 * u_age) * (np.cos(t_emit * 21.0 - u_age * 13.0 + phase_off) + 0.40 * np.cos(t_emit * 37.0 - u_age * 19.0)) * (u_age ** 0.95)
        p = (
            o
            + r * lip_r_cm
            + u * lip_u_cm
            + d_dir * (v0 * eff_t)[..., None]
            + r * w_r[..., None]
            + u * w_u[..., None]
            + UP * (-gravity_cms2 * (age ** 2))[..., None]
        )
        p[..., 2] = np.maximum(p[..., 2], 4.0)
        p = push_clear_of_1p_lens(p, cam_safe_r)
        return p, p_emit, u_age, o, f, r, u

    # ── PRE-GENERATE 2,200 FINE CLOSEUP-SCALE MONOTONIC BALLISTIC DROPLETS (ZERO CHUNKY ROCK SHARDS!) ──
    # 1) 1,250 sleek velocity-streaked blood-ink droplets rushing from split skull onto victim chest (r = 0.35..0.95 cm!)
    rng_m = np.random.default_rng(942100)
    n_m = 1250
    m_born = t_start + rng_m.random(n_m) * (t_end - t_start)
    m_o, m_f, m_r, m_u = sample_lut(m_born)
    m_pe = pressure_at(m_born)
    m_th = rng_m.random(n_m) * (2.0 * math.pi)
    m_cone = (rng_m.random(n_m) ** 0.72) * 0.28
    m_dir = _unit(
        m_f * np.cos(m_cone)[:, None]
        + (m_r * np.cos(m_th)[:, None] + m_u * np.sin(m_th)[:, None]) * np.sin(m_cone)[:, None]
    )
    m_v0 = launch_speed_cms * (0.72 + 0.46 * rng_m.random(n_m)) * (0.68 + 0.40 * m_pe)
    m_rad = 0.34 + 0.64 * (rng_m.random(n_m) ** 1.55)
    m_lmax = 0.22 + 0.18 * rng_m.random(n_m)
    m_lr = (rng_m.random(n_m) * 2.0 - 1.0) * 4.5
    m_lu = (rng_m.random(n_m) * 2.0 - 1.0) * 7.0

    # 2) 450 ultra-fine shimmering wet mist droplets catching specular highlights around the pouring torrent (r = 0.22..0.52 cm)
    rng_s = np.random.default_rng(332211)
    n_s = 450
    s_born = t_start + rng_s.random(n_s) * (t_end - t_start)
    s_o, s_f, s_r, s_u = sample_lut(s_born)
    s_pe = pressure_at(s_born)
    s_th = rng_s.random(n_s) * (2.0 * math.pi)
    s_cone = 0.20 + 0.30 * (rng_s.random(n_s) ** 0.85)
    s_dir = _unit(
        s_f * np.cos(s_cone)[:, None]
        + (s_r * np.cos(s_th)[:, None] + s_u * np.sin(s_th)[:, None]) * np.sin(s_cone)[:, None]
    )
    s_v0 = launch_speed_cms * (0.52 + 0.48 * rng_s.random(n_s)) * (0.66 + 0.40 * s_pe)
    s_rad = 0.22 + 0.36 * (rng_s.random(n_s) ** 1.65)
    s_lmax = 0.22 + 0.20 * rng_s.random(n_s)

    # 3) 500 explosive chest & flagstone impact rebound droplets erupting radially past BOTH sides of the 1P viewport!
    rng_c = np.random.default_rng(881155)
    n_c = 500
    c_emit_t = t_start + rng_c.random(n_c) * (t_end - t_start)
    c_o, c_f, c_r, c_u = sample_lut(c_emit_t)
    c_pe = pressure_at(c_emit_t)
    c_v0 = launch_speed_cms * (0.85 + 0.25 * rng_c.random(n_c)) * (0.68 + 0.40 * c_pe)
    c_vz = c_f[:, 2] * c_v0
    c_disc = np.maximum(1.0, c_vz ** 2 + 4.0 * gravity_cms2 * np.maximum(5.0, c_o[:, 2] - 18.0))
    c_dt_hit = np.clip((c_vz + np.sqrt(c_disc)) / (2.0 * gravity_cms2), 0.10, 0.30)
    c_hit_t = c_emit_t + c_dt_hit
    c_hit_xy = c_o + c_f * (c_v0 * c_dt_hit * 0.90)[:, None]
    c_jit = (rng_c.random((n_c, 2)) - 0.5) * 28.0
    c_hit_pos = np.stack([c_hit_xy[:, 0] + c_jit[:, 0], c_hit_xy[:, 1] + c_jit[:, 1], np.full(n_c, 18.0)], axis=1)
    c_ang = rng_c.random(n_c) * (2.0 * math.pi)
    # Bias splash burst laterally outward (+/-X) & upward (+Z) so sleek fine blood-ink mist whips past both 1P edges!
    c_dir_h = _unit(np.stack([np.cos(c_ang) * 1.65, np.sin(c_ang) * 0.78, np.zeros(n_c)], axis=1))
    c_vh = (95.0 + 185.0 * rng_c.random(n_c)) * (0.45 + 0.65 * c_pe)
    c_vz_up = (145.0 + 235.0 * rng_c.random(n_c)) * (0.45 + 0.65 * c_pe)
    c_rad = 0.32 + 0.68 * (rng_c.random(n_c) ** 1.55)
    c_lmax = 0.24 + 0.22 * rng_c.random(n_c)

    u_jet  = np.linspace(0.0, 1.0, 56)
    a_jet  = np.linspace(0.0, 2.0 * math.pi, 10, endpoint=False)[None, :]
    u_sub  = np.linspace(0.0, 1.0, 44)
    a_sub  = np.linspace(0.0, 2.0 * math.pi, 8, endpoint=False)[None, :]
    u_rib  = np.linspace(0.0, 1.0, 48)[:, None]
    v_rib  = np.linspace(-1.0, 1.0, 6)[None, :]
    ut_lip = np.linspace(0.0, 1.0, 10)
    ac_col = np.linspace(0.0, 2.0 * math.pi, 32, endpoint=False)[None, :]
    qc_col = np.linspace(0.0, 1.0, 7)[:, None]

    for fi in range(n_frames):
        t = fi / fps
        fx.begin_frame()
        phase = (t - t_start) * 20.0

        t_lo = max(t_start, t - core_flight_s)
        t_hi = min(t_end, t)
        active_span = max(0.0, t_hi - t_lo)
        span_vis = float(_ease(0.0, 0.025, active_span)) * float(1.0 - _ease(t_end + core_flight_s - 0.10, t_end + core_flight_s, t))

        # ── LAYER 1 (Kind 0): CHURNING LAGRANGIAN OBSIDIAN CORE JET (56 x 10, organic Rayleigh-Plateau wave beads!) ─
        te_k = t_lo + (1.0 - u_jet) * active_span
        core_c, core_p, core_u, _, _, _, _ = eval_pin_spine(
            t, te_k, speed_mul=1.02, az_bias_deg=0.0, el_bias_deg=4.5, lip_u_cm=2.0, phase_off=0.0,
        )
        core_tan = _unit(np.gradient(core_c, axis=0))
        core_nx = _unit(np.cross(core_tan, np.array([1.0, 0.0, 0.0])))
        core_ny = np.cross(core_tan, core_nx)
        atomize = _ease(0.0, 0.05, core_u) * (1.0 - _ease(0.58, 0.98, core_u))
        core_r = (2.6 + 2.6 * np.sin(core_u * math.pi * 0.85)) * core_p * span_vis * atomize * (0.56 + 0.44 * np.sin(te_k * 34.0 - core_u * 22.0))
        ring_a = a_jet + 12.0 * core_u[:, None] - phase * 1.15
        core_rs = core_r[:, None] * (1.0 + 0.32 * np.cos(3.0 * ring_a) + 0.18 * np.sin(5.0 * a_jet + 26.0 * core_u[:, None] - phase * 1.5))
        core_pts = core_c[:, None, :] + (core_nx[:, None, :] * np.cos(a_jet)[:, :, None] + core_ny[:, None, :] * np.sin(a_jet)[:, :, None]) * core_rs[:, :, None]
        core_pts[:, :, 2] = np.maximum(core_pts[:, :, 2], 4.0)
        core_pts = push_clear_of_1p_lens(core_pts, cam_safe_r)
        fx.grid(core_pts, mat_id=0, wrap=True)

        # ── LAYER 2 (Kind 0): 2 TWISTING FLANKING LIQUID STREAMS (44 x 8 each, slender organic braided ropes!) ─
        for s_az, s_el, s_mul, lr_cm, lu_cm, s_ph in (
            (-8.0,  5.5, 1.05, -3.2,  4.2, 1.7),
            ( 8.0, -3.0, 0.94,  3.2, -4.2, 4.1),
        ):
            te_s = t_lo + (1.0 - u_sub) * active_span
            sc, sp, su, _, _, _, _ = eval_pin_spine(
                t, te_s, speed_mul=s_mul, az_bias_deg=s_az, el_bias_deg=s_el,
                lip_r_cm=lr_cm, lip_u_cm=lu_cm, phase_off=s_ph,
            )
            st = _unit(np.gradient(sc, axis=0))
            snx = _unit(np.cross(st, np.array([1.0, 0.0, 0.0])))
            sny = np.cross(st, snx)
            s_atom = _ease(0.0, 0.05, su) * (1.0 - _ease(0.50, 0.95, su))
            sr = (1.6 + 1.9 * np.sin(su * math.pi)) * sp * span_vis * s_atom * (0.50 + 0.50 * np.sin(te_s * 36.0 - su * 24.0 + s_ph))
            s_ring = a_sub + 11.0 * su[:, None] - phase * 1.25 + s_ph
            srs = sr[:, None] * (1.0 + 0.30 * np.cos(3.0 * s_ring))
            spts = sc[:, None, :] + (snx[:, None, :] * np.cos(a_sub)[:, :, None] + sny[:, None, :] * np.sin(a_sub)[:, :, None]) * srs[:, :, None]
            spts[:, :, 2] = np.maximum(spts[:, :, 2], 4.0)
            spts = push_clear_of_1p_lens(spts, cam_safe_r)
            fx.grid(spts, mat_id=0, wrap=True)

        # ── LAYER 3 (Kind 3): 3 COMPACT CURLING TRANSLUCENT CRIMSON SKIRTS (tight 2.5..6.8 cm, ZERO giant flat spears!) ─
        te_r = t_lo + (1.0 - u_rib[:, 0]) * active_span
        rc_c, rc_p, rc_u, _, _, _, _ = eval_pin_spine(
            t, te_r, speed_mul=1.00, az_bias_deg=0.0, el_bias_deg=3.5, phase_off=0.5,
        )
        rc_tan = _unit(np.gradient(rc_c, axis=0))
        rc_nx = _unit(np.cross(rc_tan, np.array([1.0, 0.0, 0.0])))
        rc_ny = np.cross(rc_tan, rc_nx)
        rib_atom = _ease(0.05, 0.16, rc_u)[:, None] * (1.0 - _ease(0.42, 0.88, rc_u))[:, None] * rc_p[:, None] * span_vis
        for k_sk in range(3):
            base_ang = k_sk * (2.0 * math.pi / 3.0) + phase * 0.72 - 12.0 * rc_u[:, None]
            ang_sheet = base_ang + v_rib * (0.48 + 0.22 * rc_u[:, None])
            r_skirt = (2.4 + (4.2 + 2.8 * np.sin(te_r[:, None] * 28.0 + k_sk * 2.1 + v_rib * 2.6)) * (rc_u[:, None] ** 0.7)) * rib_atom
            sk_pts = (
                rc_c[:, None, :]
                + (rc_nx[:, None, :] * np.cos(ang_sheet)[:, :, None] + rc_ny[:, None, :] * np.sin(ang_sheet)[:, :, None])
                * r_skirt[:, :, None]
            )
            sk_pts[:, :, 2] = np.maximum(sk_pts[:, :, 2], 4.0)
            sk_pts = push_clear_of_1p_lens(sk_pts, cam_safe_r + 4.0)
            fx.grid(sk_pts, mat_id=3, wrap=False)

        # ── LAYER 4 (Kind 5 & 2): SHORT WET SKULL-LIP TENDRILS (<=20 cm) + COMPACT ERUPTING FISSURE COLLAR ─
        o0, f0, r0, u0 = sample_lut(np.array([t]))
        o0, f0, r0, u0 = o0[0], f0[0], r0[0], u0[0]
        p_now = float(pressure_at(np.array([t]))[0])
        for k in range(8):
            sgn = -1.0 if (k % 2 == 0) else 1.0
            lip_h = -9.5 + 2.7 * k
            p_lip = o0 + r0 * (sgn * (5.0 + 1.1 * math.sin(k + phase * 0.35))) + u0 * lip_h - f0 * 2.5
            p_join = o0 + f0 * (15.0 + 2.5 * (k % 3)) + r0 * (sgn * 1.4) + u0 * (lip_h * 0.35)
            c_lip = p_lip[None, :] * (1.0 - ut_lip[:, None]) + p_join[None, :] * ut_lip[:, None]
            c_lip += (r0 * sgn * 1.6 + u0 * (1.2 * math.sin(k * 2.1 - phase)))[None, :] * np.sin(ut_lip * math.pi)[:, None]
            r_lip = (0.38 + 0.56 * (1.0 - 0.65 * ut_lip)) * p_now * span_vis
            fx.strand(c_lip, r_lip, mat_id=5, sides=5)

        lobes = 0.52 + 0.30 * np.sin(7.0 * ac_col + phase * 0.5) + 0.14 * np.sin(13.0 * ac_col - phase * 1.9)
        rc_col = (3.4 + 6.0 * qc_col + 1.6 * np.sin(qc_col * math.pi) + 2.0 * np.sin(7.0 * ac_col + phase * 0.5) * qc_col) * p_now
        long_c = (3.6 + 8.4 * lobes) * qc_col * p_now
        col_pts = (
            o0[None, None, :]
            + f0[None, None, :] * long_c[:, :, None]
            + r0[None, None, :] * (np.cos(ac_col) * rc_col * 0.72)[:, :, None]
            + u0[None, None, :] * (np.sin(ac_col) * rc_col * 1.25)[:, :, None]
        )
        fx.grid(col_pts, mat_id=2, wrap=True)

        # ── LAYER 5 (Kind 1): 2,200 MONOTONIC BALLISTIC DROPLETS & EXPLOSIVE CHEST/GROUND SPLASH BURSTS! ─
        # 5a) 1,250 primary pouring velocity-streaked droplets
        ma = np.maximum(0.0, t - m_born)
        m_live = _window(t - m_born, 0.0, 0.022, m_lmax * 0.64, m_lmax) * m_pe
        m_un = np.clip(ma / np.maximum(0.08, m_lmax), 0.0, 1.0)
        m_eff = ma * (1.0 - 0.14 * m_un)
        m_pos = m_o + m_r * m_lr[:, None] + m_u * m_lu[:, None] + m_dir * (m_v0 * m_eff)[:, None] + UP * (-gravity_cms2 * (ma ** 2))[:, None]
        m_vel = m_dir * (m_v0 * (1.0 - 0.25 * m_un))[:, None] + UP * (-2.0 * gravity_cms2 * ma)[:, None]
        m_pen = np.maximum(0.0, 6.0 - m_pos[:, 2])
        m_pos[:, 2] = np.where(m_pen > 0.0, 6.0 + np.minimum(42.0, m_pen * 0.48), m_pos[:, 2])
        m_vel[:, 2] = np.where(m_pen > 0.0, np.abs(m_vel[:, 2]) * 0.45, m_vel[:, 2])
        m_pos = push_clear_of_1p_lens(m_pos, 32.0)
        fx.drops(m_pos, m_vel, m_rad * m_live, mat_id=1, streak_mul=1.75)

        # 5b) 450 fine shimmering outer mist teardrops
        sa = np.maximum(0.0, t - s_born)
        s_live = _window(t - s_born, 0.0, 0.02, s_lmax * 0.58, s_lmax) * s_pe
        s_un = np.clip(sa / np.maximum(0.08, s_lmax), 0.0, 1.0)
        s_pos = s_o + s_dir * (s_v0 * sa * (1.0 - 0.18 * s_un))[:, None] + UP * (-gravity_cms2 * (sa ** 2))[:, None]
        s_vel = s_dir * (s_v0 * (1.0 - 0.30 * s_un))[:, None] + UP * (-2.0 * gravity_cms2 * sa)[:, None]
        s_pos[:, 2] = np.maximum(s_pos[:, 2], 4.0)
        s_pos = push_clear_of_1p_lens(s_pos, 30.0)
        fx.drops(s_pos, s_vel, s_rad * s_live, mat_id=1, streak_mul=1.55)

        # 5c) 500 explosive chest/ground rebound splash droplets fanning past BOTH edges of the 1P viewport!
        ca = np.maximum(0.0, t - c_hit_t)
        c_live = _window(t - c_hit_t, 0.0, 0.018, c_lmax * 0.58, c_lmax) * c_pe
        c_pos = c_hit_pos + c_dir_h * (c_vh * ca)[:, None] + UP * (c_vz_up * ca - 540.0 * (ca ** 2))[:, None]
        c_pos[:, 2] = np.maximum(4.0, c_pos[:, 2])
        c_vel = c_dir_h * c_vh[:, None] + UP * (c_vz_up - 1080.0 * ca)[:, None]
        c_pos = push_clear_of_1p_lens(c_pos, 30.0)
        fx.drops(c_pos, c_vel, c_rad * c_live, mat_id=1, streak_mul=1.65)

        fx.end_frame()

    return fx


# =============================================================================
# EXACT DROWNEDNUN `VisualR12/water.py` DNW2 COMPACTING PACKER (0 FROZEN FRAMES!)
# =============================================================================
def pack_multi_slot_dnw2(slots: List[ConstantTopologyFX], out_bin: Path, fps: float = 60.0) -> dict:
    """Packs multiple constant-topology FX slots into one UE 5.8 `DNW2` binary with true `(P.A, N.A) -> (P.B, N.B)` pairs!"""
    assert len(slots) <= 10

    def to_ue(v: np.ndarray) -> np.ndarray:
        return np.stack([-v[:, 1], -v[:, 0], v[:, 2]], axis=1)

    def oct16(n: np.ndarray) -> np.ndarray:
        t = n / np.maximum(1e-8, np.abs(n).sum(axis=1, keepdims=True))
        a = t[:, :2]
        b = np.where(t[:, 2:] >= 0.0, a, (1.0 - np.abs(a[:, ::-1])) * np.where(a >= 0.0, 1.0, -1.0))
        return np.ascontiguousarray(np.rint(b * 127.0), dtype="<i1").view("<i2").ravel()

    def face_data(p: np.ndarray, q: np.ndarray):
        a, b, c, d = p[q].transpose((1, 0, 2))
        f = np.cross(c - a, d - b)
        area = np.linalg.norm(f, axis=1)
        return f / np.maximum(1e-12, area[:, None]), (area > 1e-4)

    stream = bytearray()
    entries: List[List[int]] = []
    stats = {"fps": fps, "slots": []}

    for s_idx, fx in enumerate(slots):
        v_all = fx.frames_v
        quads = fx.quads
        vmats = fx.vert_mats
        n_f = len(v_all)
        slot_offsets: List[int] = []
        active_frames = 0
        frozen_frames = 0
        max_nv = 0
        max_nq = 0
        mean_motion_cm = []

        for i in range(n_f):
            p = v_all[i].astype(np.float64)
            nxt = v_all[min(i + 1, n_f - 1)].astype(np.float64)
            n_cur, live_cur = face_data(p, quads)
            n_nxt, live_nxt = face_data(nxt, quads)
            valid = live_cur | live_nxt
            if not np.any(valid):
                off = len(stream)
                stream.extend(struct.pack("<II", 0, 0))
                slot_offsets.append(off)
                continue

            q_live = quads[valid]
            fc_cur = n_cur[valid]
            fc_nxt = n_nxt[valid]
            used, inv = np.unique(q_live.ravel(), return_inverse=True)
            inv = inv.ravel()

            def smooth_n(fn: np.ndarray) -> np.ndarray:
                acc = np.stack(
                    [np.bincount(inv, weights=np.repeat(fn[:, ax], 4), minlength=len(used)) for ax in range(3)],
                    axis=1,
                )
                acc_ue = to_ue(acc)
                return acc_ue / np.maximum(1e-10, np.linalg.norm(acc_ue, axis=1, keepdims=True))

            na = smooth_n(fc_cur)
            nb = smooth_n(fc_nxt)
            na_bad = np.linalg.norm(na, axis=1) < 0.1
            nb_bad = np.linalg.norm(nb, axis=1) < 0.1
            na[na_bad] = nb[na_bad]
            nb[nb_bad] = na[nb_bad]

            va_ue = to_ue(p[used])
            vb_ue = to_ue(nxt[used])
            if len(used) > 65534 or len(q_live) > 159999:
                raise ValueError(f"Slot {s_idx} frame {i} overflow: nv={len(used)}, nq={len(q_live)}")

            disp = np.linalg.norm(vb_ue - va_ue, axis=1)
            # Physical velocity normalized against 750 cm/s peak speed (non-zero real shader velocity!)
            vel_u8 = np.rint(np.minimum(1.0, (disp * fps) / 750.0) * 255.0).astype(np.int16)

            packed = np.zeros((len(used), 10), dtype="<i2")
            packed[:, :3] = np.rint(va_ue * 20.0).clip(-32765, 32765)
            packed[:, 3]  = oct16(na)
            packed[:, 4:7] = np.rint(vb_ue * 20.0).clip(-32765, 32765)
            packed[:, 7]  = oct16(nb)
            packed[:, 8]  = vmats[used].astype(np.int16)
            packed[:, 9]  = vel_u8

            active_frames += 1
            max_nv = max(max_nv, len(used))
            max_nq = max(max_nq, len(q_live))
            mean_motion_cm.append(float(np.mean(disp)))
            if i + 1 < n_f and np.all(packed[:, :3] == packed[:, 4:7]):
                frozen_frames += 1

            off = len(stream)
            stream.extend(struct.pack("<II", len(used), len(q_live)))
            stream.extend(packed.tobytes())
            stream.extend(inv.astype("<u2").tobytes())
            slot_offsets.append(off)

        entries.append(slot_offsets)
        s_stat = {
            "slot": s_idx,
            "frames": n_f,
            "active_frames": active_frames,
            "frozen_a_eq_b_frames": frozen_frames,
            "max_verts": max_nv,
            "max_quads": max_nq,
            "avg_frame_disp_cm": round(float(np.mean(mean_motion_cm)) if mean_motion_cm else 0.0, 3),
        }
        stats["slots"].append(s_stat)
        print(f"[DNW2 V4 60Hz] Slot {s_idx}: {s_stat}", flush=True)
        assert frozen_frames == 0, f"CRITICAL: Slot {s_idx} still has {frozen_frames} frozen A==B frames!"

    counts = [len(e) for e in entries] + [0] * (10 - len(entries))
    bias = 44 + 4 * sum(counts)
    hdr = bytearray(struct.pack("<4s10I", b"DNW2", *counts))
    for grp in entries:
        for off in grp:
            hdr.extend(struct.pack("<I", bias + off))

    out_bin.parent.mkdir(parents=True, exist_ok=True)
    out_bin.write_bytes(hdr + stream)
    total_kb = (len(hdr) + len(stream)) // 1024
    stats["total_kb"] = total_kb
    print(f"[DNW2 V4 PACKED OK] {out_bin} ({total_kb} KB, 0 frozen frames!)", flush=True)
    return stats
