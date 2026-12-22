"""Extract all 52 authentic MW19 Bruen Mk9 / M249 (GMA 3258297368) + MW Base (2459720887)
48 kHz / 16-bit Stereo PCM WAVs for UE 5.8 import into /Game/Weapons/M249_MW19_R2/Audio/,
and generate Source/FPSGAME/Weapons/M249MW19Assets.h.

Audio policy (User-approved 2026-12-21):
  - Firing (Normal x4 & Suppressed x4): MW19 GMA 3258297368 Bruen Mk9 layered firing stack
    (weap_mkilo3_fire_plr_01 + prefire + Layer_AR.Outside + LMG outdoor tail, and
     weap_mkilo3_sup_plr_01 + prefire + 4 distinct suppressed LMG outdoor tails).
  - Mechanical Foley (44 cues): MW19 Bruen Mk9 original Foley synced to Lua EventTable for
    draw_first, draw, holster, ads_in, ads_out, reload (box), reload_empty (box),
    reload_smag (30/45 side mag), reload_smag_empty, inspect, inspect_smag, melee_miss_01, melee_hit_01.
"""
from io import BytesIO
from math import gcd
from pathlib import Path
import hashlib, json, struct, subprocess
import numpy as np
from scipy.signal import resample_poly
import soundfile as sf
import imageio_ffmpeg as ff

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
OUT_WORK = PRJ / 'Work' / TOOL_DIR.name
AUDIO_OUT = OUT_WORK / 'Audio'
AUDIO_OUT.mkdir(parents=True, exist_ok=True)

M249_GMA = Path(r'E:\SteamLibrary\steamapps\workshop\content\4000\3258297368\gmpublisher.gma')
MW_BASE_GMA = Path(r'E:\SteamLibrary\steamapps\workshop\content\4000\2459720887\gmpublisher.gma')
FF = ff.get_ffmpeg_exe()
SR = 48000


def read_gma_index(path: Path):
    entries = {}
    with open(path, 'rb') as f:
        assert f.read(4) == b'GMAD', f'Not a GMAD file: {path}'
        f.read(1 + 8 + 8)
        for _ in range(4):
            while f.read(1) != b'\x00':
                pass
        f.read(4)
        meta = []
        while True:
            idx = struct.unpack('<I', f.read(4))[0]
            if idx == 0:
                break
            nm = bytearray()
            while (b := f.read(1)) != b'\x00':
                nm.extend(b)
            size, _ = struct.unpack('<QI', f.read(12))
            meta.append((nm.decode('utf-8', 'replace').lower(), size))
        off = f.tell()
        for nm, size in meta:
            entries[nm] = (off, size)
            off += size

    def get(name: str) -> bytes:
        o, sz = entries[name.lower()]
        with open(path, 'rb') as f:
            f.seek(o)
            return f.read(sz)

    return get, entries


def decode_48k(raw: bytes):
    sha = hashlib.sha256(raw).hexdigest()
    try:
        y, hz = sf.read(BytesIO(raw), dtype='float32', always_2d=True)
        if hz != SR:
            g = gcd(SR, hz)
            y = resample_poly(y, SR // g, hz // g, axis=0)
    except Exception:
        p = subprocess.run(
            [FF, '-loglevel', 'error', '-i', 'pipe:0', '-f', 'f32le', '-ac', '2', '-ar', str(SR), 'pipe:1'],
            input=raw, capture_output=True, check=True,
        )
        y = np.frombuffer(p.stdout, dtype=np.float32).reshape(-1, 2).copy()
    if y.shape[1] == 1:
        y = np.repeat(y, 2, axis=1)
    elif y.shape[1] > 2:
        y = y[:, :2]
    return y.astype('float32'), sha


def pitch_shift_subtle(y: np.ndarray, ratio: float) -> np.ndarray:
    """High-quality fractional resampling for subtle round-to-round organic variation."""
    if abs(ratio - 1.0) < 1e-5:
        return y.copy()
    n_out = max(16, int(round(len(y) / ratio)))
    xp = np.arange(len(y), dtype=np.float64)
    xq = np.linspace(0.0, len(y) - 1.0, n_out, dtype=np.float64)
    out = np.empty((n_out, y.shape[1]), dtype=np.float32)
    for ch in range(y.shape[1]):
        out[:, ch] = np.interp(xq, xp, y[:, ch]).astype(np.float32)
    return out


def trim_head(y: np.ndarray, thr_frac: float = 0.06, pre_ms: float = 1.2) -> np.ndarray:
    """Remove leading silence from GMod split-channel WAVs so transients lock to t=0."""
    env = np.max(np.abs(y), axis=1) if y.ndim > 1 else np.abs(y)
    pk = float(env.max())
    if pk < 1e-6:
        return y.copy()
    i0 = int(np.argmax(env > thr_frac * pk))
    s = max(0, i0 - int(pre_ms * 0.001 * SR))
    out = y[s:].copy()
    r = min(int(0.001 * SR), len(out))
    if r > 1 and s > 0:
        ramp = np.linspace(0.0, 1.0, r, dtype=np.float32)
        if out.ndim == 2:
            out[:r] *= ramp[:, None]
        else:
            out[:r] *= ramp
    return out


def to_centered_stereo(x: np.ndarray) -> np.ndarray:
    if x.ndim == 1:
        return np.stack([x, x], axis=1).astype(np.float32)
    return x.astype(np.float32)


def master_bruen_fire(get_m249, get_base, idx_v: int, suppressed: bool, pitch_ratio: float):
    """Master cohesive, phase-aligned, stereo-centered 48 kHz COD MW2019 Bruen Mk9 (M249 SAW)
    gunfire without GMod '^' split-channel L/R corruption.
      - Normal: explosive Bruen Mk9 close punch (L+R de-split & head-aligned) + clean MW Base
        .ogg Distant_AR5.Outside + LMG outdoor atmo (4 distinct real MW19 variations), tight 0.68s burst envelope.
      - Suppressed: crisp airy Bruen Mk9 suppressed baffle puff (R) + tightly damped suppressed sub-body (L)
        + open-bolt click + clean MW Base .ogg outdoor suppressed tail, 0.44s tight decay, ~7 dB quieter than normal.
    """
    pre, sha_pre = decode_48k(get_m249('sound/weapons/cod2019/bruenmk9/weap_mkilo3_prefire_plr_01.ogg'))
    pre = trim_head(pre, thr_frac=0.08, pre_ms=0.8)
    pre /= max(float(np.abs(pre).max()), 1e-5)

    if not suppressed:
        raw_fire, sha_core = decode_48k(get_m249('sound/weapons/cod2019/bruenmk9/weap_mkilo3_fire_plr_01.wav'))
        # GMod '^' WAV stores close body in L (delayed +20.5ms) and bright crack in R (+0.7ms).
        # De-split both channels, align heads, and center both into clean dual-mono!
        ch_l = trim_head(raw_fire[:, 0], thr_frac=0.05, pre_ms=1.0)
        ch_r = trim_head(raw_fire[:, 1], thr_frac=0.05, pre_ms=1.0)
        ch_l /= max(float(np.abs(ch_l).max()), 1e-5)
        ch_r /= max(float(np.abs(ch_r).max()), 1e-5)

        ar5_fp = f'sound/viper/shared/atmo/ar/weap_ar5_fire_plr_atmo_ext1_{idx_v:02d}.ogg'
        ar2_fp = f'sound/viper/shared/atmo/ar/weap_ar2_fire_plr_atmo_ext1_{idx_v:02d}.ogg'
        lmg_fp = f'sound/viper/shared/atmo/lmg/weap_lmg_fire_plr_atmo_ext1_{idx_v:02d}.ogg'
        ar5, sha_ar5 = decode_48k(get_base(ar5_fp))
        ar2, sha_ar2 = decode_48k(get_base(ar2_fp))
        lmg, sha_lmg = decode_48k(get_base(lmg_fp))
        ar5 = trim_head(ar5, thr_frac=0.05, pre_ms=1.2)
        ar2 = trim_head(ar2, thr_frac=0.05, pre_ms=1.2)
        lmg = trim_head(lmg, thr_frac=0.05, pre_ms=1.2)
        ar5 /= max(float(np.abs(ar5).max()), 1e-5)
        ar2 /= max(float(np.abs(ar2).max()), 1e-5)
        lmg /= max(float(np.abs(lmg).max()), 1e-5)

        if abs(pitch_ratio - 1.0) > 1e-5:
            ch_l = pitch_shift_subtle(to_centered_stereo(ch_l), pitch_ratio)[:, 0]
            ch_r = pitch_shift_subtle(to_centered_stereo(ch_r), pitch_ratio)[:, 0]
            ar5 = pitch_shift_subtle(ar5, pitch_ratio)
            ar2 = pitch_shift_subtle(ar2, pitch_ratio)
            lmg = pitch_shift_subtle(lmg, pitch_ratio)

        L = int(0.66 * SR)
        pcm = np.zeros((L, 2), dtype=np.float32)
        t = np.linspace(0.0, L / SR, L, dtype=np.float32)

        # Open-bolt mechanical snap at t=0
        n_pre = min(L, len(pre), int(0.08 * SR))
        pcm[:n_pre] += 0.22 * pre[:n_pre] * np.exp(-t[:n_pre] / 0.035)[:, None]

        # Centered Bruen Mk9 close core (t = +2.5 ms): balanced L punch + crisp R crack
        off_c = int(0.0025 * SR)
        nl = min(L - off_c, len(ch_l))
        nr = min(L - off_c, len(ch_r))
        dec_l = np.where(t[:nl] < 0.11, 1.0, np.exp(-(t[:nl] - 0.11) / 0.11))
        dec_r = np.where(t[:nr] < 0.09, 1.0, np.exp(-(t[:nr] - 0.09) / 0.10))
        pcm[off_c:off_c + nl] += 0.62 * to_centered_stereo(ch_l[:nl]) * dec_l[:, None]
        pcm[off_c:off_c + nr] += 0.50 * to_centered_stereo(ch_r[:nr]) * dec_r[:, None]

        # Clean stereo MW19 outdoor AR2 sharp 5.56 muzzle crack + AR5 body + LMG thunder (t = +3.5 ms)
        off_a = int(0.0035 * SR)
        na2 = min(L - off_a, len(ar2))
        na5 = min(L - off_a, len(ar5))
        nb  = min(L - off_a, len(lmg))
        dec_a2 = np.where(t[:na2] < 0.09, 1.0, np.exp(-(t[:na2] - 0.09) / 0.12))
        dec_a5 = np.where(t[:na5] < 0.10, 1.0, np.exp(-(t[:na5] - 0.10) / 0.13))
        dec_b  = np.where(t[:nb]  < 0.08, 1.0, np.exp(-(t[:nb]  - 0.08) / 0.11))
        pcm[off_a:off_a + na2] += 0.56 * ar2[:na2] * dec_a2[:, None]
        pcm[off_a:off_a + na5] += 0.44 * ar5[:na5] * dec_a5[:, None]
        pcm[off_a:off_a + nb]  += 0.22 * lmg[:nb]  * dec_b[:, None]

        fade = int(0.055 * SR)
        pcm[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        pk = float(np.abs(pcm).max())
        if pk > 1e-5:
            pcm = np.tanh((pcm / pk) * 1.40) / np.tanh(1.40) * 0.92
        pcm = np.clip(pcm, -0.98, 0.98)
        src_desc = f'weap_mkilo3_fire_plr_01.wav(desplit L+R):{sha_core[:12]};{Path(ar2_fp).name}:{sha_ar2[:12]};{Path(ar5_fp).name}:{sha_ar5[:12]};{Path(lmg_fp).name}:{sha_lmg[:12]}'
        return pcm.astype(np.float32), src_desc
    else:
        raw_sup, sha_core = decode_48k(get_m249('sound/weapons/cod2019/bruenmk9/weap_mkilo3_sup_plr_01.wav'))
        # GMod '^' WAV: L has boomy close thump (+21.4ms), R has crisp suppressed air/baffle puff (+2.1ms).
        # Lead with the authentic suppressed puff (R) + tightly damped low body (L) + clean MW Base outdoor suppressed air.
        ch_l = trim_head(raw_sup[:, 0], thr_frac=0.05, pre_ms=1.0)
        ch_r = trim_head(raw_sup[:, 1], thr_frac=0.05, pre_ms=1.0)
        ch_l /= max(float(np.abs(ch_l).max()), 1e-5)
        ch_r /= max(float(np.abs(ch_r).max()), 1e-5)

        sup_atmo_fp = f'sound/viper/shared/atmo/ar/weap_ar2_sup_fire_plr_atmo_ext1_{idx_v:02d}.ogg'
        sup_atmo, sha_atmo = decode_48k(get_base(sup_atmo_fp))
        sup_atmo = trim_head(sup_atmo, thr_frac=0.05, pre_ms=1.0)
        sup_atmo /= max(float(np.abs(sup_atmo).max()), 1e-5)

        if abs(pitch_ratio - 1.0) > 1e-5:
            ch_l = pitch_shift_subtle(to_centered_stereo(ch_l), pitch_ratio)[:, 0]
            ch_r = pitch_shift_subtle(to_centered_stereo(ch_r), pitch_ratio)[:, 0]
            sup_atmo = pitch_shift_subtle(sup_atmo, pitch_ratio)

        L = int(0.45 * SR)
        pcm = np.zeros((L, 2), dtype=np.float32)
        t = np.linspace(0.0, L / SR, L, dtype=np.float32)

        # Audible open-bolt mechanical click at t=0
        n_pre = min(L, len(pre), int(0.07 * SR))
        pcm[:n_pre] += 0.28 * pre[:n_pre] * np.exp(-t[:n_pre] / 0.032)[:, None]

        # Suppressed baffle puff (R) + tightly damped sub-thump (L) at t=+2ms
        off_c = int(0.002 * SR)
        nl = min(L - off_c, len(ch_l))
        nr = min(L - off_c, len(ch_r))
        dec_l = np.where(t[:nl] < 0.045, 1.0, np.exp(-(t[:nl] - 0.045) / 0.065))
        dec_r = np.where(t[:nr] < 0.065, 1.0, np.exp(-(t[:nr] - 0.065) / 0.080))
        pcm[off_c:off_c + nr] += 0.70 * to_centered_stereo(ch_r[:nr]) * dec_r[:, None]
        pcm[off_c:off_c + nl] += 0.44 * to_centered_stereo(ch_l[:nl]) * dec_l[:, None]

        # Clean MW19 outdoor suppressed air tail (t=+4ms)
        off_a = int(0.004 * SR)
        na = min(L - off_a, len(sup_atmo))
        dec_a = np.where(t[:na] < 0.055, 1.0, np.exp(-(t[:na] - 0.055) / 0.085))
        pcm[off_a:off_a + na] += 0.48 * sup_atmo[:na] * dec_a[:, None]

        fade = int(0.045 * SR)
        pcm[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        pk = float(np.abs(pcm).max())
        if pk > 1e-5:
            # Gentle saturation + ~6-7 dB quieter RMS than normal fire: crisp, tactical, unmistakably silenced!
            pcm = np.tanh((pcm / pk) * 1.25) / np.tanh(1.25) * 0.78
        pcm = np.clip(pcm, -0.98, 0.98)
        src_desc = f'weap_mkilo3_sup_plr_01.wav(desplit R+dampedL):{sha_core[:12]};{Path(sup_atmo_fp).name}:{sha_atmo[:12]}'
        return pcm.astype(np.float32), src_desc


def mix_fire_stack(get_m249, layers, target_peak, pitch_ratio=1.0, trim_tail_sec=2.3):
    decoded = []
    shas = []
    max_len = 0
    for fpath, t_off, gain in layers:
        y, sha = decode_48k(get_m249(fpath))
        if abs(pitch_ratio - 1.0) > 1e-5:
            y = pitch_shift_subtle(y, pitch_ratio)
        start = max(0, int(round(t_off * SR)))
        decoded.append((y, start, gain))
        shas.append(f'{Path(fpath).name}:{sha[:12]}')
        max_len = max(max_len, start + len(y))

    max_len = min(max_len, int(round(trim_tail_sec * SR)))
    pcm = np.zeros((max_len, 2), dtype=np.float32)
    for y, start, gain in decoded:
        n = min(len(y), max_len - start)
        if n > 0:
            pcm[start:start + n] += y[:n] * float(gain)

    # Trim leading silence > 1 ms while keeping sharp open-bolt prefire transient
    nz = np.flatnonzero(np.max(np.abs(pcm), axis=1) > 1e-4)
    if len(nz):
        end_n = min(len(pcm), int(nz[-1]) + int(0.08 * SR))
        pcm = pcm[:end_n]

    # Gentle soft-knee mastering so punchy transients stay crisp at target_peak without harsh clipping
    pk = float(np.max(np.abs(pcm)))
    if pk > 1e-5:
        pcm = pcm * (target_peak / pk)
    fade = min(480, len(pcm))
    if fade > 1:
        pcm[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
    pcm = np.clip(pcm, -0.98, 0.98)
    return pcm, ';'.join(shas)


# 44 Mechanical Foley Cues: key -> (gma_tag, archive_path, target_peak)
FOLEY_SPECS = {
    # First equip
    'raise_first_up':              ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_raise_first_up.ogg', 0.78),
    'raise_first_charge_pull':     ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_raise_first_charge_pull.ogg', 0.82),
    'raise_first_charge_push':     ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_raise_first_charge_push.ogg', 0.82),
    'raise_first_charge_end':      ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_raise_first_charge_end.ogg', 0.78),
    # Draw / Holster
    'raise':                       ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_raise.ogg', 0.78),
    'drop':                        ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_drop.ogg', 0.78),
    # ADS up / down
    'ads_up':                      ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_ads_up.ogg', 0.74),
    'ads_down':                    ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_ads_down.ogg', 0.74),
    # Inspect (shared by Box & SideMag)
    'inspect_01':                  ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_inspect_01.ogg', 0.78),
    'inspect_02':                  ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_inspect_02.ogg', 0.78),
    'inspect_03':                  ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_inspect_03.ogg', 0.78),
    'inspect_04':                  ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_inspect_04.ogg', 0.78),
    # Box Tactical Reload
    'reload_down':                 ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_down.ogg', 0.76),
    'reload_cover_open':           ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_cover_open.ogg', 0.82),
    'reload_magout':               ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_magout.ogg', 0.82),
    'reload_magup':                ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_magup.ogg', 0.78),
    'reload_magin_01':             ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_magin_01.ogg', 0.80),
    'reload_magin_02':             ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_magin_02.ogg', 0.84),
    'reload_magin_load_belt':      ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_magin_load_belt.ogg', 0.80),
    'reload_magin_links':          ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_magin_links.ogg', 0.78),
    'reload_cover_close':          ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_cover_close.ogg', 0.86),
    'reload_end':                  ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_end.ogg', 0.76),
    # Box Empty Reload
    'reload_empty_down':           ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_down.ogg', 0.76),
    'reload_empty_charge_pull':    ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_charge_pull.ogg', 0.84),
    'reload_empty_charge_push':    ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_charge_push.ogg', 0.84),
    'reload_empty_up':             ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_up.ogg', 0.76),
    'reload_empty_cover_open':     ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_cover_open.ogg', 0.82),
    'reload_empty_tray_cover':     ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_tray_cover.ogg', 0.80),
    'reload_empty_magout':         ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_magout.ogg', 0.82),
    'reload_empty_magup':          ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_magup.ogg', 0.78),
    'reload_empty_magin_01':       ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_magin_01.ogg', 0.80),
    'reload_empty_magin_02':       ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_magin_02.ogg', 0.84),
    'reload_empty_load_belt':      ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_load_belt.ogg', 0.80),
    'reload_empty_cover_close':    ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_cover_close.ogg', 0.86),
    'reload_empty_end':            ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_end.ogg', 0.76),
    # Side Magazine (30 / 45 STANAG) Reload (Tactical & Empty)
    'reload_smag_up':              ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_smag_up.ogg', 0.76),
    'reload_smag_magout':          ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_smag_magout.ogg', 0.82),
    'reload_smag_lift':            ('M249', 'sound/weapons/cod2019/m4a1/wpfoly_mike4_reload_lift_v2.ogg', 0.76),
    'reload_smag_maghit':          ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_smag_maghit.ogg', 0.80),
    'reload_smag_magin':           ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_smag_magin.ogg', 0.84),
    'reload_smag_magslap':         ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_smag_magslap.ogg', 0.84),
    'reload_smag_charge_pull':     ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_smag_charge_pull.ogg', 0.84),
    'reload_smag_charge_push':     ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_smag_charge_push.ogg', 0.84),
    'reload_smag_end':             ('M249', 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_reload_empty_smag_end.ogg', 0.78),
    # Heavy LMG Melee miss & flesh impact
    'MW_Melee_Miss_Heavy':         ('BASE', 'sound/viper/shared/melee/melee_attack_gun_lrg_plr_01.wav', 0.80),
    'MW_Melee_Flesh_Heavy':        ('M249', 'sound/weapons/cod2019/melee/default/melee_hit_flesh_01.ogg', 0.84),
}


def main():
    get_m249, _ = read_gma_index(M249_GMA)
    get_base, _ = read_gma_index(MW_BASE_GMA)

    manifest = {'sample_rate': SR, 'sounds': []}

    # 1. Master 4 MW19 Bruen Mk9 Normal Fire Variants (S_M249_MW19_Fire_01..04)
    #    De-split '^' WAV L+R + clean MW Base .ogg Distant_AR5.Outside + LMG.Outside (zero L/R phase smear!)
    fire_variants = [
        (1, 1.000),
        (2, 1.006),
        (3, 0.994),
        (4, 1.003),
    ]
    for idx_v, pr in fire_variants:
        y, src_desc = master_bruen_fire(get_m249, get_base, idx_v, suppressed=False, pitch_ratio=pr)
        asset_name = f'S_M249_MW19_Fire_{idx_v:02d}'
        wav_path = AUDIO_OUT / f'{asset_name}.wav'
        sf.write(str(wav_path), y, SR, subtype='PCM_16')
        manifest['sounds'].append(dict(
            key=f'Fire_{idx_v:02d}',
            asset_name=asset_name,
            ue_path=f'/Game/Weapons/M249_MW19_R2/Audio/{asset_name}',
            wav=str(wav_path),
            package='M249_MW19_FireStack_V2_DeSplit',
            source_file=src_desc,
            duration=round(len(y) / float(SR), 4),
        ))

    # 2. Master 4 MW19 Bruen Mk9 Suppressed Fire Variants (S_M249_MW19_Suppressed_01..04)
    #    De-split suppressed puff (R) + damped sub-body (L) + clean MW Base .ogg outdoor suppressed tail (~7 dB quieter)
    sup_variants = [
        (1, 1.000),
        (2, 1.005),
        (3, 0.995),
        (4, 1.002),
    ]
    for idx_v, pr in sup_variants:
        y, src_desc = master_bruen_fire(get_m249, get_base, idx_v, suppressed=True, pitch_ratio=pr)
        asset_name = f'S_M249_MW19_Suppressed_{idx_v:02d}'
        wav_path = AUDIO_OUT / f'{asset_name}.wav'
        sf.write(str(wav_path), y, SR, subtype='PCM_16')
        manifest['sounds'].append(dict(
            key=f'Suppressed_{idx_v:02d}',
            asset_name=asset_name,
            ue_path=f'/Game/Weapons/M249_MW19_R2/Audio/{asset_name}',
            wav=str(wav_path),
            package='M249_MW19_SupStack_V2_DeSplit',
            source_file=src_desc,
            duration=round(len(y) / float(SR), 4),
        ))

    # 3. Extract all 46 Mechanical Foley Cues
    for key in sorted(FOLEY_SPECS.keys()):
        tag, fpath, ptgt = FOLEY_SPECS[key]
        raw = get_m249(fpath) if tag == 'M249' else get_base(fpath)
        y, sha = decode_48k(raw)
        fade = min(192, len(y))
        if fade > 1:
            y = y.copy()
            y[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        pk = float(np.max(np.abs(y)))
        if pk > 1e-5:
            gain = min(4.5, ptgt / pk) if pk < ptgt else (ptgt / pk)
            y = np.clip(y * gain, -0.98, 0.98)
        asset_name = f'S_M249_MW19_{key}'
        wav_path = AUDIO_OUT / f'{asset_name}.wav'
        sf.write(str(wav_path), y, SR, subtype='PCM_16')
        manifest['sounds'].append(dict(
            key=key,
            asset_name=asset_name,
            ue_path=f'/Game/Weapons/M249_MW19_R2/Audio/{asset_name}',
            wav=str(wav_path),
            package=tag,
            source_file=fpath,
            source_sha256=sha,
            duration=round(len(y) / float(SR), 4),
        ))

    (OUT_WORK / 'audio_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    print(f'M249_EXTRACTED_AUDIO count={len(manifest["sounds"])} -> {AUDIO_OUT}', flush=True)

    # 4. Generate Source/FPSGAME/Weapons/M249MW19Assets.h (single source of truth!)
    role_events = {
        'draw_first': [
            (0.000000, 'raise_first_up',          0.940),
            (0.733333, 'raise_first_charge_pull', 1.050),
            (1.233333, 'raise_first_charge_push', 1.050),
            (1.400000, 'raise_first_charge_end',  0.940),
        ],
        'draw': [
            (0.000000, 'raise', 0.940),
        ],
        'holster': [
            (0.000000, 'drop', 0.940),
        ],
        'ads_in': [
            (0.000000, 'ads_up', 0.900),
        ],
        'ads_out': [
            (0.000000, 'ads_down', 0.900),
        ],
        'inspect': [
            (0.000000, 'inspect_01', 0.940),
            (1.600000, 'inspect_02', 0.940),
            (2.966667, 'inspect_03', 0.940),
            (4.100000, 'inspect_04', 0.940),
        ],
        'inspect_smag': [
            (0.000000, 'inspect_01', 0.940),
            (1.600000, 'inspect_02', 0.940),
            (2.966667, 'inspect_03', 0.940),
            (4.100000, 'inspect_04', 0.940),
        ],
        'reload': [
            (0.000000, 'reload_down',            0.920),
            (0.333333, 'reload_cover_open',      1.000),
            (0.800000, 'reload_magout',          1.000),
            (1.433333, 'reload_magup',           0.940),
            (1.833333, 'reload_magin_01',        0.960),
            (2.466667, 'reload_magin_02',        1.040),
            (3.200000, 'reload_magin_load_belt', 1.000),
            (3.566667, 'reload_magin_links',     0.960),
            (4.500000, 'reload_cover_close',     1.060),
            (5.066667, 'reload_end',             0.940),
        ],
        'reload_empty': [
            (0.000000, 'reload_empty_down',        0.920),
            (0.533333, 'reload_empty_charge_pull', 1.050),
            (1.100000, 'reload_empty_charge_push', 1.050),
            (1.300000, 'reload_empty_up',          0.920),
            (1.800000, 'reload_empty_cover_open',  1.000),
            (2.766667, 'reload_magin_links',       0.940),
            (3.233333, 'reload_empty_tray_cover',  0.960),
            (3.366667, 'reload_empty_magout',      1.000),
            (4.166667, 'reload_empty_magup',       0.940),
            (4.566667, 'reload_empty_magin_01',    0.960),
            (5.166667, 'reload_empty_magin_02',    1.040),
            (5.733333, 'reload_empty_load_belt',   1.000),
            (7.000000, 'reload_empty_cover_close', 1.060),
            (7.533333, 'reload_empty_end',         0.940),
        ],
        'reload_smag': [
            (0.000000, 'reload_smag_up',     0.920),
            (0.433333, 'reload_smag_magout', 1.000),
            (0.966667, 'reload_smag_lift',   0.920),
            (1.333333, 'reload_smag_maghit', 0.960),
            (1.500000, 'reload_smag_magin',  1.040),
            (2.166667, 'reload_smag_end',    0.940),
        ],
        'reload_smag_empty': [
            (0.000000, 'reload_smag_up',          0.920),
            (0.433333, 'reload_smag_magout',      1.000),
            (0.966667, 'reload_smag_lift',        0.920),
            (1.433333, 'reload_smag_maghit',      0.960),
            (1.566667, 'reload_smag_magin',       1.040),
            (2.033333, 'reload_smag_magslap',     1.040),
            (2.500000, 'reload_smag_charge_pull', 1.050),
            (3.000000, 'reload_smag_charge_push', 1.050),
            (3.400000, 'reload_smag_end',         0.940),
        ],
        'melee_miss_01': [
            (0.000000, 'MW_Melee_Miss_Heavy', 0.960),
        ],
        'melee_hit_01': [
            (0.000000, 'MW_Melee_Flesh_Heavy', 1.000),
        ],
    }

    all_foley_keys = sorted(FOLEY_SPECS.keys())
    all_clips = [
        'draw_first', 'idle', 'ads_in', 'aim_idle', 'fire_ads', 'ads_out', 'fire',
        'reload', 'reload_empty', 'reload_smag', 'reload_smag_empty',
        'inspect', 'inspect_smag', 'draw', 'holster',
        'walk_loop', 'jog_loop', 'jog_out', 'sprint_in', 'sprint_loop', 'sprint_out',
        'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
        'melee_miss_01', 'melee_hit_01',
    ]

    lines = [
        '// Generated by Tools/M249_MW19_Game_20261221/extract_audio.py from approved M249_MW19_GMod_20261221 R2.',
        '#pragma once',
        '#include "CoreMinimal.h"',
        '',
        'namespace M249MW19Assets',
        '{',
        '    inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/M249_MW19_R2");',
        '    inline constexpr int32 FireVariantCount = 4;',
        '    inline constexpr int32 SuppressedVariantCount = 4;',
        '',
        '    inline bool SupportsDefinition(const FString& Definition)',
        '    {',
        '        return Definition == TEXT("ue_m249");',
        '    }',
        '',
        '    inline FString AnimationPath(const TCHAR* ClipName)',
        '    {',
        '        return FString::Printf(TEXT("%s/Animations/A_M249_MW19_%s.A_M249_MW19_%s"), Root, ClipName, ClipName);',
        '    }',
        '',
        '    inline FString GripRefPath(const TCHAR* GripFamily)',
        '    {',
        '        return FString::Printf(TEXT("%s/Grips/A_M249_MW19_grip_%s.A_M249_MW19_grip_%s"), Root, GripFamily, GripFamily);',
        '    }',
        '',
        '    inline FString SoundPath(const TCHAR* Key)',
        '    {',
        '        return FString::Printf(TEXT("%s/Audio/S_M249_MW19_%s.S_M249_MW19_%s"), Root, Key, Key);',
        '    }',
        '',
        '    inline FString FireSoundPath(int32 Index)',
        '    {',
        '        return FString::Printf(TEXT("%s/Audio/S_M249_MW19_Fire_%02d.S_M249_MW19_Fire_%02d"), Root, Index, Index);',
        '    }',
        '',
        '    inline FString SuppressedSoundPath(int32 Index)',
        '    {',
        '        return FString::Printf(TEXT("%s/Audio/S_M249_MW19_Suppressed_%02d.S_M249_MW19_Suppressed_%02d"), Root, Index, Index);',
        '    }',
        '',
        '    // Full MW19 M249 Box Reload timeline (source seconds @ 60 Hz):',
        '    //   reload (5.767s):       cover open 0.52s, box out 1.23s, offscreen swap 1.567s, box seated 2.667s, belt 3.567s, cover close 4.617s',
        '    //   reload_empty (8.367s): bolt rack 0.85..1.22s, cover open 2.35s, box out 3.70s, swap 4.033s, box seated 5.267s, belt 6.10s, cover close 7.217s',
        '    inline constexpr float BoxReloadSwap        = 1.566667f;',
        '    inline constexpr float BoxReloadEmptySwap   = 4.033333f;',
        '    inline constexpr float BoxReloadDrop        = 1.480000f;',
        '    inline constexpr float BoxReloadEmptyDrop   = 3.920000f;',
        '    inline constexpr float ReloadInsert         = 2.666667f;',
        '    inline constexpr float ReloadCycleBegin     = 3.566667f;',
        '    inline constexpr float ReloadReady          = 4.616667f;',
        '    inline constexpr float ReloadEmptyInsert    = 5.266667f;',
        '    inline constexpr float ReloadEmptyCycleBegin = 6.100000f;',
        '    inline constexpr float ReloadEmptyReady     = 7.216667f;',
        '',
        '    // Full MW19 M249 Side-Magazine (30/45-rd STANAG) Reload timeline (source seconds @ 60 Hz):',
        '    //   reload_smag (2.700s):       mag out 0.55s, offscreen 0.62..1.18s (swap 0.867s), mag seated 1.633s',
        '    //   reload_smag_empty (3.867s): mag out 0.55s, offscreen 0.60..1.22s (swap 0.967s), mag seated 1.667s, charge 2.75..2.983s',
        '    inline constexpr float SideMagOut           = 0.550000f;',
        '    inline constexpr float SideMagDrop          = 0.750000f;',
        '    inline constexpr float SideMagEmptyDrop     = 0.780000f;',
        '    inline constexpr float SideMagHideBegin     = 0.780000f;',
        '    inline constexpr float SideMagHideEnd       = 0.960000f;',
        '    inline constexpr float SideMagEmptyHideBegin = 0.820000f;',
        '    inline constexpr float SideMagEmptyHideEnd  = 1.120000f;',
        '    inline constexpr float SideMagInsert        = 1.633333f;',
        '    inline constexpr float SideMagEmptyInsert   = 1.666667f;',
        '    inline constexpr float SideMagEmptyCycleBegin = 2.550000f;',
        '    inline constexpr float SideMagChargePull    = 2.750000f;',
        '    inline constexpr float SideMagChargeRear    = 2.833333f;',
        '    inline constexpr float SideMagChargePush    = 2.916667f;',
        '    inline constexpr float SideMagChargeClosed  = 2.983333f;',
        '',
        '    struct FCueEntry { float Seconds; const TCHAR* Key; float Gain; };',
        '',
        '    inline TArray<FCueEntry> CueEntries(const FString& Role)',
        '    {',
    ]
    for role, evs in role_events.items():
        items = ', '.join(f'{{{t:.6f}f, TEXT("{k}"), {g:.3f}f}}' for t, k, g in evs)
        lines.append(f'        if (Role == TEXT("{role}")) return {{{items}}};')
    lines += [
        '        return {};',
        '    }',
        '',
        '    inline TArray<const TCHAR*> AllPreloadSoundKeys()',
        '    {',
        '        return {',
    ]
    for i in range(0, len(all_foley_keys), 4):
        chunk = ', '.join(f'TEXT("{k}")' for k in all_foley_keys[i:i + 4])
        lines.append(f'            {chunk},')
    lines += [
        '        };',
        '    }',
        '',
        '    inline TArray<const TCHAR*> AllClipNames()',
        '    {',
        '        return {',
    ]
    for i in range(0, len(all_clips), 5):
        chunk = ', '.join(f'TEXT("{c}")' for c in all_clips[i:i + 5])
        lines.append(f'            {chunk},')
    lines += [
        '        };',
        '    }',
        '}',
        '',
    ]
    hdr = PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'M249MW19Assets.h'
    hdr.write_text('\n'.join(lines), encoding='utf8')
    print(f'WROTE_HEADER {hdr} ({len(all_foley_keys)} foley + 8 fire/sup = {len(manifest["sounds"])} sounds, {len(all_clips)} clips)', flush=True)


if __name__ == '__main__':
    main()
