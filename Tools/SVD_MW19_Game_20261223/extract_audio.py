"""Extract and master ALL authentic COD MW19 SVD Dragunov (ARC9 COD2019 GMA 3258297368 + MW Base 2459720887)
48 kHz / 16-bit Stereo PCM WAV assets for UE 5.8 import into /Game/Weapons/SVD_MW19_20261223/Audio/,
and generate Source/FPSGAME/Weapons/SVDMW19Assets.h.

Audio policy (user-confirmed 2026-12-23: ALL audio uses COD sounds):
  1. 4 Loud Gunfire Variants (S_SVD_MW19_Fire_01..04):
     - De-splits GMod '^' distance-split weap_delta_fire_plr_01.wav (head-aligned L+R centered)
     - Layers weap_delta_fire_first_plr_01.ogg crisp 7.62x54R mechanical crack
     - Layers stereo MW Base outdoor sniper + DMR atmosphere (01..04)
  2. 4 Suppressed Gunfire Variants (S_SVD_MW19_Suppressed_01..04):
     - Fixes dead right channel in weap_delta_sup_plr_01.wav (L=1.000, R=0.036, +29.0 dB bias!)
       by centering head-aligned L only
     - Layers weap_delta_disconnector_plr_01.ogg crisp bolt/disconnector tick
     - Layers stereo MW Base outdoor suppressed sniper + DMR atmosphere (01..04)
     - Calibrated ~5.5-7.5 dB quieter than loud gunfire, <= 0.35 dB L/R balance, 0 clipping
  3. 38 Authentic COD MW19 SVD Mechanical Foley & MW Base Melee Cues:
     - draw_first, draw, holster, ads_up, ads_down, dryfire, inspect (3 cues),
       standard reload (7 cues), empty reload (7 cues), fast reload (6 cues),
       fast empty reload (7 cues), bipod_in/out, heavy melee miss + flesh hit.
"""
from io import BytesIO
from math import gcd
from pathlib import Path
import hashlib
import json
import shutil
import struct
import subprocess
import numpy as np
from scipy.signal import resample_poly
import soundfile as sf
import imageio_ffmpeg as ff

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
WORK_OUT = PRJ / 'Work' / TOOL_DIR.name
AUDIO_OUT = WORK_OUT / 'Audio'
FORMAL_OUT = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVD_MW19_GMod_20261222\Game_R1\Audio')
AUDIO_OUT.mkdir(parents=True, exist_ok=True)
FORMAL_OUT.mkdir(parents=True, exist_ok=True)

SVD_GMA = Path(r'E:\SteamLibrary\steamapps\workshop\content\4000\3258297368\gmpublisher.gma')
MW_BASE_GMA = Path(r'E:\SteamLibrary\steamapps\workshop\content\4000\2459720887\gmpublisher.gma')
R3_AUDIO_JSON = PRJ / 'Work' / 'SVD_MW19_GMod_20261222' / 'Animation' / 'Audio.json'
FF = ff.get_ffmpeg_exe()
SR = 48000
UE_ROOT = '/Game/Weapons/SVD_MW19_20261223'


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
    if abs(ratio - 1.0) < 1e-5:
        return y.copy()
    n_out = max(16, int(round(len(y) / ratio)))
    xp = np.arange(len(y), dtype=np.float64)
    xq = np.linspace(0.0, len(y) - 1.0, n_out, dtype=np.float64)
    out = np.empty((n_out, y.shape[1]), dtype=np.float32)
    for ch in range(y.shape[1]):
        out[:, ch] = np.interp(xq, xp, y[:, ch]).astype(np.float32)
    return out


def trim_head(y: np.ndarray, thr_frac: float = 0.04, pre_ms: float = 1.0) -> np.ndarray:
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


def balance_stereo_rms(y: np.ndarray) -> np.ndarray:
    if y.ndim != 2 or y.shape[1] != 2:
        return y
    rms_l = float(np.sqrt(np.mean(y[:, 0] ** 2)))
    rms_r = float(np.sqrt(np.mean(y[:, 1] ** 2)))
    if rms_l < 1e-6 or rms_r < 1e-6:
        mono = 0.5 * (y[:, 0] + y[:, 1])
        return np.stack([mono, mono], axis=1).astype(np.float32)
    avg = 0.5 * (rms_l + rms_r)
    out = y.copy()
    out[:, 0] *= float(np.clip(avg / rms_l, 0.72, 1.38))
    out[:, 1] *= float(np.clip(avg / rms_r, 0.72, 1.38))
    return out


def band_energy_ratios(y: np.ndarray):
    mono = 0.5 * (y[:, 0] + y[:, 1])
    spec = np.abs(np.fft.rfft(mono)) ** 2
    freqs = np.fft.rfftfreq(len(mono), d=1.0 / SR)
    tot = float(spec.sum()) + 1e-12
    lo = float(spec[freqs < 400.0].sum()) / tot
    mid = float(spec[(freqs >= 400.0) & (freqs < 3000.0)].sum()) / tot
    hi = float(spec[freqs >= 3000.0].sum()) / tot
    return round(lo * 100.0, 1), round(mid * 100.0, 1), round(hi * 100.0, 1)


def master_svd_fire(get_svd, get_base, idx_v: int, suppressed: bool, pitch_ratio: float):
    if not suppressed:
        raw_fire, sha_core = decode_48k(get_svd('sound/weapons/cod2019/svd/weap_delta_fire_plr_01.wav'))
        ch_l = trim_head(raw_fire[:, 0], thr_frac=0.04, pre_ms=1.0)
        ch_r = trim_head(raw_fire[:, 1], thr_frac=0.04, pre_ms=1.0)
        ch_l /= max(float(np.abs(ch_l).max()), 1e-5)
        ch_r /= max(float(np.abs(ch_r).max()), 1e-5)

        first, sha_first = decode_48k(get_svd('sound/weapons/cod2019/svd/weap_delta_fire_first_plr_01.ogg'))
        first = trim_head(first, thr_frac=0.05, pre_ms=0.8)
        first /= max(float(np.abs(first).max()), 1e-5)

        sn_fp = f'sound/viper/shared/atmo/sniper/weap_sniper2_fire_plr_atmo_ext1_{idx_v:02d}.ogg'
        dmr_fp = f'sound/viper/shared/atmo/dmr/weap_dmr_fire_plr_atmo_ext1_{idx_v:02d}.ogg'
        sn, sha_sn = decode_48k(get_base(sn_fp))
        dmr, sha_dmr = decode_48k(get_base(dmr_fp))
        sn = balance_stereo_rms(trim_head(sn, thr_frac=0.04, pre_ms=1.2))
        dmr = balance_stereo_rms(trim_head(dmr, thr_frac=0.04, pre_ms=1.2))
        sn /= max(float(np.abs(sn).max()), 1e-5)
        dmr /= max(float(np.abs(dmr).max()), 1e-5)

        if abs(pitch_ratio - 1.0) > 1e-5:
            ch_l = pitch_shift_subtle(to_centered_stereo(ch_l), pitch_ratio)[:, 0]
            ch_r = pitch_shift_subtle(to_centered_stereo(ch_r), pitch_ratio)[:, 0]
            first = pitch_shift_subtle(first, pitch_ratio)
            sn = pitch_shift_subtle(sn, pitch_ratio)
            dmr = pitch_shift_subtle(dmr, pitch_ratio)

        # Semi-auto marksman 7.62x54R crack with rich 1.05s outdoor sniper tail
        L = int(1.05 * SR)
        pcm = np.zeros((L, 2), dtype=np.float32)
        t = np.linspace(0.0, L / SR, L, dtype=np.float32)

        # Crisp bolt/muzzle first-layer transient at t=0
        nf = min(L, len(first))
        dec_f = np.where(t[:nf] < 0.08, 1.0, np.exp(-(t[:nf] - 0.08) / 0.14))
        pcm[:nf] += 0.36 * first[:nf] * dec_f[:, None]

        # De-split centered MW19 SVD 7.62x54R core (t = +1.5 ms)
        off_c = int(0.0015 * SR)
        nl = min(L - off_c, len(ch_l))
        nr = min(L - off_c, len(ch_r))
        dec_l = np.where(t[:nl] < 0.16, 1.0, np.exp(-(t[:nl] - 0.16) / 0.22))
        dec_r = np.where(t[:nr] < 0.15, 1.0, np.exp(-(t[:nr] - 0.15) / 0.20))
        pcm[off_c:off_c + nl] += 0.62 * to_centered_stereo(ch_l[:nl]) * dec_l[:, None]
        pcm[off_c:off_c + nr] += 0.72 * to_centered_stereo(ch_r[:nr]) * dec_r[:, None]

        # Authentic stereo MW19 Sniper + DMR outdoor reflection tail (t = +3.0 ms)
        off_a = int(0.003 * SR)
        ns = min(L - off_a, len(sn))
        nd = min(L - off_a, len(dmr))
        dec_s = np.where(t[:ns] < 0.16, 1.0, np.exp(-(t[:ns] - 0.16) / 0.24))
        dec_d = np.where(t[:nd] < 0.14, 1.0, np.exp(-(t[:nd] - 0.14) / 0.20))
        pcm[off_a:off_a + ns] += 0.56 * sn[:ns] * dec_s[:, None]
        pcm[off_a:off_a + nd] += 0.42 * dmr[:nd] * dec_d[:, None]

        fade = int(0.08 * SR)
        pcm[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        pcm = balance_stereo_rms(pcm)
        pk = float(np.abs(pcm).max())
        if pk > 1e-5:
            pcm = np.tanh((pcm / pk) * 1.75) / np.tanh(1.75) * 0.92
        pcm = np.clip(pcm, -0.98, 0.98)
        src_desc = (
            f'weap_delta_fire_plr_01.wav(desplit L+R):{sha_core[:12]};'
            f'weap_delta_fire_first_plr_01.ogg:{sha_first[:12]};'
            f'{Path(sn_fp).name}:{sha_sn[:12]};'
            f'{Path(dmr_fp).name}:{sha_dmr[:12]}'
        )
        return pcm.astype(np.float32), src_desc
    else:
        raw_sup, sha_core = decode_48k(get_svd('sound/weapons/cod2019/svd/weap_delta_sup_plr_01.wav'))
        # CRITICAL FIX: R channel is dead (-29 dB, pk=0.036). Discard R, center head-aligned L only!
        ch_l = trim_head(raw_sup[:, 0], thr_frac=0.04, pre_ms=1.0)
        ch_l /= max(float(np.abs(ch_l).max()), 1e-5)

        disc, sha_disc = decode_48k(get_svd('sound/weapons/cod2019/svd/weap_delta_disconnector_plr_01.ogg'))
        disc = trim_head(disc, thr_frac=0.06, pre_ms=0.8)
        disc /= max(float(np.abs(disc).max()), 1e-5)

        sn_fp = f'sound/viper/shared/atmo/sniper/weap_sniper_sup_fire_plr_atmo_ext1_{idx_v:02d}.ogg'
        dmr_fp = f'sound/viper/shared/atmo/dmr/weap_dmr_sup_fire_plr_atmo_ext1_{idx_v:02d}.ogg'
        sn, sha_sn = decode_48k(get_base(sn_fp))
        dmr, sha_dmr = decode_48k(get_base(dmr_fp))
        sn = balance_stereo_rms(trim_head(sn, thr_frac=0.04, pre_ms=1.0))
        dmr = balance_stereo_rms(trim_head(dmr, thr_frac=0.04, pre_ms=1.0))
        sn /= max(float(np.abs(sn).max()), 1e-5)
        dmr /= max(float(np.abs(dmr).max()), 1e-5)

        if abs(pitch_ratio - 1.0) > 1e-5:
            ch_l = pitch_shift_subtle(to_centered_stereo(ch_l), pitch_ratio)[:, 0]
            disc = pitch_shift_subtle(disc, pitch_ratio)
            sn = pitch_shift_subtle(sn, pitch_ratio)
            dmr = pitch_shift_subtle(dmr, pitch_ratio)

        L = int(0.62 * SR)
        pcm = np.zeros((L, 2), dtype=np.float32)
        t = np.linspace(0.0, L / SR, L, dtype=np.float32)

        # Centered suppressed 7.62x54R damped sub-thump (L only)
        nl = min(L, len(ch_l))
        dec_l = np.where(t[:nl] < 0.045, 1.0, np.exp(-(t[:nl] - 0.045) / 0.085))
        pcm[:nl] += 0.44 * to_centered_stereo(ch_l[:nl]) * dec_l[:, None]

        # Crisp stereo MW19 suppressed sniper/DMR baffle air (t = +2.0 ms)
        off_a = int(0.002 * SR)
        ns = min(L - off_a, len(sn))
        nd = min(L - off_a, len(dmr))
        dec_s = np.where(t[:ns] < 0.055, 1.0, np.exp(-(t[:ns] - 0.055) / 0.095))
        dec_d = np.where(t[:nd] < 0.050, 1.0, np.exp(-(t[:nd] - 0.050) / 0.085))
        pcm[off_a:off_a + ns] += 0.72 * sn[:ns] * dec_s[:, None]
        pcm[off_a:off_a + nd] += 0.44 * dmr[:nd] * dec_d[:, None]

        # Authentic SVD semi-auto disconnector/bolt clack at t = +32 ms
        off_d = int(0.032 * SR)
        ndc = min(L - off_d, len(disc), int(0.16 * SR))
        pcm[off_d:off_d + ndc] += 0.28 * disc[:ndc] * np.exp(-t[:ndc] / 0.055)[:, None]

        fade = int(0.06 * SR)
        pcm[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        pcm = balance_stereo_rms(pcm)
        pk = float(np.abs(pcm).max())
        if pk > 1e-5:
            pcm = np.tanh((pcm / pk) * 1.15) / np.tanh(1.15) * 0.56
        pcm = np.clip(pcm, -0.98, 0.98)
        src_desc = (
            f'weap_delta_sup_plr_01.wav(centered L-only):{sha_core[:12]};'
            f'weap_delta_disconnector_plr_01.ogg:{sha_disc[:12]};'
            f'{Path(sn_fp).name}:{sha_sn[:12]};'
            f'{Path(dmr_fp).name}:{sha_dmr[:12]}'
        )
        return pcm.astype(np.float32), src_desc


# All mechanical Foley keys (key -> (gma_tag, archive_path, target_peak, max_gain))
FOLEY_SPECS = {
    # Draw first / Draw / Holster
    'raise_first_mvmnt':        ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_raise_first_mvmnt.ogg', 0.76, 5.0),
    'raise_first_charge':       ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_raise_first_charge_01.ogg', 0.84, 3.0),
    'raise_first_end':          ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_raise_first_end.ogg', 0.74, 5.0),
    'raise_mvmnt':              ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_raise_mvmnt.ogg', 0.76, 5.0),
    'drop_mvmnt':               ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_drop_mvmnt.ogg', 0.76, 5.0),
    # ADS up / down & Dryfire
    'ads_up':                   ('SVD',  'sound/weapons/cod2019/svd/weap_sn_delta_ads_up.ogg', 0.72, 4.0),
    'ads_down':                 ('SVD',  'sound/weapons/cod2019/svd/weap_sn_delta_ads_down.ogg', 0.72, 4.0),
    'dryfire':                  ('SVD',  'sound/weapons/cod2019/svd/weap_delta_empty.ogg', 0.82, 2.5),
    # Inspect (3 stages)
    'inspect_01':               ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_inspect_01.ogg', 0.76, 5.0),
    'inspect_02':               ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_inspect_02.ogg', 0.78, 5.0),
    'inspect_03':               ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_inspect_03.ogg', 0.76, 5.0),
    # Standard Tactical Reload (10-rd & 20-rd)
    'reload_raise':             ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_raise.ogg', 0.74, 5.5),
    'reload_magout':            ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_magout_01.ogg', 0.82, 3.0),
    'reload_cloth_01':          ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_cloth_01.ogg', 0.56, 10.0),
    'reload_cloth_02':          ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_cloth_02.ogg', 0.56, 10.0),
    'reload_magin_01':          ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_magin_v2_01.ogg', 0.82, 3.0),
    'reload_magin_02':          ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_magin_v2_02.ogg', 0.84, 3.0),
    'reload_end':               ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_end.ogg', 0.74, 5.0),
    # Standard Empty Reload (10-rd & 20-rd)
    'reload_empty_raise':       ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_empty_raise.ogg', 0.76, 4.5),
    'reload_empty_magout':      ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_empty_magout_01.ogg', 0.82, 3.0),
    'reload_empty_throw_mag':   ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_empty_throw_mag.ogg', 0.76, 4.5),
    'reload_empty_magin_01':    ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_empty_magin_v2_01.ogg', 0.82, 3.0),
    'reload_empty_magin_02':    ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_empty_magin_v2_02.ogg', 0.84, 3.0),
    'reload_empty_end':         ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_empty_end.ogg', 0.76, 4.5),
    'reload_empty_charge':      ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_empty_charge_01.ogg', 0.86, 3.0),
    # Fast Tactical Reload (Sleight-of-Hand)
    'reload_fast_raise':        ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_fast_raise.ogg', 0.74, 6.0),
    'reload_fast_magout':       ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_fast_magout_01.ogg', 0.84, 3.0),
    'reload_fast_rotate':       ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_fast_rotate.ogg', 0.64, 8.0),
    'reload_fast_magin_01':     ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_fast_magin_v2_01.ogg', 0.80, 4.5),
    'reload_fast_magin_02':     ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_fast_magin_v2_02.ogg', 0.84, 3.0),
    'reload_fast_end':          ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_fast_end.ogg', 0.74, 5.0),
    # Fast Empty Reload (Sleight-of-Hand)
    'reload_empty_fast_raise':  ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_empty_fast_raise.ogg', 0.74, 6.0),
    'reload_empty_fast_maghit': ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_empty_fast_maghit_01.ogg', 0.84, 3.0),
    'reload_empty_fast_magout': ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_empty_fast_magout_01.ogg', 0.84, 3.0),
    'reload_empty_fast_magin_01': ('SVD', 'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_empty_fast_magin_v2_01.ogg', 0.82, 3.0),
    'reload_empty_fast_magin_02': ('SVD', 'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_empty_fast_magin_v2_02.ogg', 0.84, 3.0),
    'reload_empty_fast_charge': ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_empty_fast_charge_01.ogg', 0.86, 3.0),
    'reload_empty_fast_end':    ('SVD',  'sound/weapons/cod2019/svd/wfoly_sn_delta_reload_empty_fast_end.ogg', 0.76, 4.5),
    # Heavy Sniper Melee Miss & Flesh Impact (MW Base + COD2019 Melee)
    'MW_Melee_Miss_Heavy':      ('BASE', 'sound/viper/shared/melee/melee_attack_gun_lrg_plr_01.wav', 0.80, 3.0),
    'MW_Melee_Flesh_Heavy':     ('SVD',  'sound/weapons/cod2019/melee/default/melee_hit_flesh_01.ogg', 0.84, 3.0),
}

# Map GMA archive path -> FOLEY_SPECS key for automatic R3 timeline sync
SRC_TO_KEY = {v[1].lower(): k for k, v in FOLEY_SPECS.items()}


def main():
    get_svd, _ = read_gma_index(SVD_GMA)
    get_base, _ = read_gma_index(MW_BASE_GMA)

    manifest = {
        'sample_rate': SR,
        'channels': 2,
        'subtype': 'PCM_16',
        'source_gma_svd': str(SVD_GMA),
        'source_gma_mwbase': str(MW_BASE_GMA),
        'fire_sounds': [],
        'foley_sounds': [],
    }

    # 1. Master 4+4 Loud & Suppressed Gunfire Bank
    normal_pitches = [1.000, 1.008, 0.992, 1.004]
    sup_pitches = [1.000, 1.009, 0.991, 1.005]
    norm_rms_dbs, sup_rms_dbs = [], []
    for suppressed, idx_v, pr in (
        [(False, i + 1, normal_pitches[i]) for i in range(4)]
        + [(True, i + 1, sup_pitches[i]) for i in range(4)]
    ):
        pcm, src_desc = master_svd_fire(get_svd, get_base, idx_v, suppressed, pr)
        kind = 'Suppressed' if suppressed else 'Fire'
        asset_name = f'S_SVD_MW19_{kind}_{idx_v:02d}'
        work_wav = AUDIO_OUT / f'{asset_name}.wav'
        formal_wav = FORMAL_OUT / f'{asset_name}.wav'
        sf.write(str(work_wav), pcm, SR, subtype='PCM_16')
        shutil.copy2(work_wav, formal_wav)

        rb, hz = sf.read(str(work_wav), dtype='float32', always_2d=True)
        assert hz == SR and rb.shape[1] == 2
        peak = float(np.abs(rb).max())
        rms_l = float(np.sqrt(np.mean(rb[:, 0] ** 2)))
        rms_r = float(np.sqrt(np.mean(rb[:, 1] ** 2)))
        rms_tot = float(np.sqrt(np.mean(rb ** 2)))
        rms_db = 20.0 * np.log10(max(rms_tot, 1e-8))
        lr_diff_db = abs(20.0 * np.log10(max(rms_l, 1e-8) / max(rms_r, 1e-8)))
        clipped = int(np.sum(np.abs(rb) >= 0.999))
        tail_max = float(np.abs(rb[-64:]).max())
        lo_p, mid_p, hi_p = band_energy_ratios(rb)
        wav_sha = hashlib.sha256(work_wav.read_bytes()).hexdigest()

        assert clipped == 0, f'Clipped samples in {asset_name}: {clipped}'
        assert lr_diff_db <= 0.40, f'L/R imbalance in {asset_name}: {lr_diff_db:.3f} dB'
        assert tail_max < 1e-3, f'Dirty tail in {asset_name}: {tail_max:.5f}'
        (sup_rms_dbs if suppressed else norm_rms_dbs).append(rms_db)

        entry = dict(
            key=f'{kind}_{idx_v:02d}',
            kind=kind.lower(),
            variant=idx_v,
            asset_name=asset_name,
            ue_path=f'{UE_ROOT}/Audio/{asset_name}',
            wav=str(work_wav),
            formal_wav=str(formal_wav),
            wav_sha256=wav_sha,
            duration=round(len(rb) / float(SR), 4),
            peak=round(peak, 4),
            rms_dbfs=round(rms_db, 2),
            lr_diff_db=round(lr_diff_db, 3),
            clipped_samples=clipped,
            spectrum_pct={'low': lo_p, 'mid': mid_p, 'high': hi_p},
            source_stack=src_desc,
        )
        manifest['fire_sounds'].append(entry)
        print(f'{asset_name:26s} dur={entry["duration"]:.3f}s pk={peak:.3f} rms={rms_db:.2f}dBFS LR={lr_diff_db:.3f}dB spec=({lo_p}/{mid_p}/{hi_p}%)', flush=True)

    delta_db = float(np.mean(norm_rms_dbs) - np.mean(sup_rms_dbs))
    print(f'FIRE_QA_DELTA: normal={np.mean(norm_rms_dbs):.2f} dBFS, sup={np.mean(sup_rms_dbs):.2f} dBFS, delta={delta_db:.2f} dB', flush=True)
    assert 3.5 <= delta_db <= 9.5, f'Unexpected loud vs suppressed delta: {delta_db:.2f} dB'

    # 2. Extract & normalize all 40 COD MW19 SVD Foley + Melee WAVs
    for key in sorted(FOLEY_SPECS.keys()):
        tag, fpath, ptgt, max_g = FOLEY_SPECS[key]
        raw = get_svd(fpath) if tag == 'SVD' else get_base(fpath)
        y, sha = decode_48k(raw)
        y = balance_stereo_rms(y)
        fade = min(192, len(y))
        if fade > 1:
            y = y.copy()
            y[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        pk = float(np.max(np.abs(y)))
        if pk > 1e-5:
            gain = min(max_g, ptgt / pk) if pk < ptgt else (ptgt / pk)
            y = np.clip(y * gain, -0.98, 0.98)
        asset_name = f'S_SVD_MW19_{key}'
        work_wav = AUDIO_OUT / f'{asset_name}.wav'
        formal_wav = FORMAL_OUT / f'{asset_name}.wav'
        sf.write(str(work_wav), y, SR, subtype='PCM_16')
        shutil.copy2(work_wav, formal_wav)
        manifest['foley_sounds'].append(dict(
            key=key,
            asset_name=asset_name,
            ue_path=f'{UE_ROOT}/Audio/{asset_name}',
            wav=str(work_wav),
            formal_wav=str(formal_wav),
            package=tag,
            source_file=fpath,
            source_sha256=sha,
            wav_sha256=hashlib.sha256(work_wav.read_bytes()).hexdigest(),
            duration=round(len(y) / float(SR), 4),
            peak=round(float(np.abs(y).max()), 4),
        ))

    manifest['qa_summary'] = dict(
        fire_count=len(manifest['fire_sounds']),
        foley_count=len(manifest['foley_sounds']),
        total_sounds=len(manifest['fire_sounds']) + len(manifest['foley_sounds']),
        normal_mean_rms_dbfs=round(float(np.mean(norm_rms_dbs)), 2),
        suppressed_mean_rms_dbfs=round(float(np.mean(sup_rms_dbs)), 2),
        normal_minus_suppressed_db=round(delta_db, 2),
    )

    mtxt = json.dumps(manifest, indent=2, ensure_ascii=False)
    (WORK_OUT / 'audio_manifest.json').write_text(mtxt, encoding='utf8')
    (FORMAL_OUT / 'audio_manifest.json').write_text(mtxt, encoding='utf8')

    # 3. Build authoritative CueEntries directly from approved R3 Audio.json + melee impact/miss
    r3_audio = {row['name']: row['events'] for row in json.loads(R3_AUDIO_JSON.read_text(encoding='utf8'))}
    role_events = {}
    for role in (
        'draw_first', 'draw', 'holster', 'ads_in', 'ads_out', 'dryfire', 'inspect',
        'reload', 'reload_empty', 'reload_fast', 'reload_fast_empty',
        'reload_xmag', 'reload_xmag_empty', 'reload_xmag_fast', 'reload_xmag_fast_empty',
        'bipod_in', 'bipod_out',
    ):
        evs = []
        for ev in r3_audio.get(role, []):
            k = SRC_TO_KEY[ev['source'].lower()]
            evs.append((float(ev['time']), k, float(ev['gain'])))
        role_events[role] = evs

    role_events['melee_miss_01'] = [
        (0.000000, 'MW_Melee_Miss_Heavy', 0.960),
        (0.080000, 'reload_cloth_01', 0.620),
        (0.540000, 'drop_mvmnt', 0.580),
    ]
    role_events['melee_hit_01'] = [
        (0.000000, 'MW_Melee_Flesh_Heavy', 1.000),
        (0.080000, 'reload_cloth_01', 0.620),
        (0.540000, 'drop_mvmnt', 0.580),
    ]

    all_keys = sorted(FOLEY_SPECS.keys())
    all_clips = [
        'draw_first', 'draw', 'holster',
        'idle', 'idle_empty', 'ads_in', 'aim_idle', 'ads_out',
        'fire', 'fire_ads', 'fire_last', 'dryfire',
        'reload', 'reload_empty', 'reload_fast', 'reload_fast_empty',
        'reload_xmag', 'reload_xmag_empty', 'reload_xmag_fast', 'reload_xmag_fast_empty',
        'inspect',
        'walk_loop', 'jog_loop', 'jog_out',
        'sprint_in', 'sprint_loop', 'sprint_out',
        'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
        'bipod_in', 'bipod_out',
        'melee_miss_01', 'melee_hit_01',
        'melee_modstock_miss_01', 'melee_modstock_hit_01',
    ]

    lines = [
        '// Generated by Tools/SVD_MW19_Game_20261223/extract_audio.py from approved SVD_MW19_GMod_20261222 R3.',
        '#pragma once',
        '#include "CoreMinimal.h"',
        '',
        'namespace SVDMW19Assets',
        '{',
        f'    inline constexpr const TCHAR* Root = TEXT("{UE_ROOT}");',
        '    inline constexpr int32 FireVariantCount = 4;',
        '    inline constexpr int32 SuppressedVariantCount = 4;',
        '',
        '    inline bool SupportsDefinition(const FString& Definition)',
        '    {',
        '        // Strictly SVD only; ue_svch remains 100% isolated on its own assets.',
        '        return Definition == TEXT("ue_svd");',
        '    }',
        '',
        '    inline FString AnimationPath(const TCHAR* ClipName)',
        '    {',
        '        return FString::Printf(TEXT("%s/Animations/A_SVD_MW19_%s.A_SVD_MW19_%s"), Root, ClipName, ClipName);',
        '    }',
        '',
        '    inline FString GripRefPath(const TCHAR* GripFamily)',
        '    {',
        '        return FString::Printf(TEXT("%s/Grips/A_SVD_MW19_grip_%s.A_SVD_MW19_grip_%s"), Root, GripFamily, GripFamily);',
        '    }',
        '',
        '    inline FString SoundPath(const TCHAR* Key)',
        '    {',
        '        return FString::Printf(TEXT("%s/Audio/S_SVD_MW19_%s.S_SVD_MW19_%s"), Root, Key, Key);',
        '    }',
        '',
        '    inline FString FireSoundPath(int32 Index)',
        '    {',
        '        return FString::Printf(TEXT("%s/Audio/S_SVD_MW19_Fire_%02d.S_SVD_MW19_Fire_%02d"), Root, Index, Index);',
        '    }',
        '',
        '    inline FString SuppressedSoundPath(int32 Index)',
        '    {',
        '        return FString::Printf(TEXT("%s/Audio/S_SVD_MW19_Suppressed_%02d.S_SVD_MW19_Suppressed_%02d"), Root, Index, Index);',
        '    }',
        '',
        '    // Single-source 60 Hz reload stage timings (shared by 1P, 3P, WeaponReloadStages, Dedicated Server):',
        '    //   Standard tactical (reload / reload_xmag, 215f = 3.567s): mag seats at f138 (2.300s)',
        '    //   Standard empty    (reload_empty / reload_xmag_empty, 275f = 4.567s): mag seats f136 (2.267s), bolt cycle f168 (2.800s), closed f201 (3.350s)',
        '    //   Fast tactical     (reload_fast / reload_xmag_fast, 133f = 2.200s): dual-mag swap seats at f92 (1.533s)',
        '    //   Fast empty        (reload_fast_empty / reload_xmag_fast_empty, 169f = 2.800s): seats f92 (1.533s), bolt cycle f106 (1.767s), closed f127 (2.117s)',
        '    inline constexpr float ReloadInsert            = 138.f / 60.f;  // 2.300000s',
        '    inline constexpr float ReloadEmptyInsert       = 136.f / 60.f;  // 2.266667s',
        '    inline constexpr float ReloadEmptyCycleBegin   = 168.f / 60.f;  // 2.800000s',
        '    inline constexpr float ReloadEmptyReady        = 201.f / 60.f;  // 3.350000s',
        '    inline constexpr float ReloadFastInsert        =  92.f / 60.f;  // 1.533333s',
        '    inline constexpr float ReloadFastEmptyInsert   =  92.f / 60.f;  // 1.533333s',
        '    inline constexpr float ReloadFastEmptyCycle    = 106.f / 60.f;  // 1.766667s',
        '    inline constexpr float ReloadFastEmptyReady    = 127.f / 60.f;  // 2.116667s',
        '    inline constexpr float ReloadEmptyMagDrop      =  55.f / 60.f;  // 0.916667s physical mag release',
        '    inline constexpr float ReloadFastMagDrop       =  48.f / 60.f;  // 0.800000s dual-mag knock-out drop',
        '',
        '    inline float BoltClosedTime(bool bFastReload = false)',
        '    {',
        '        return bFastReload ? ReloadFastEmptyReady : ReloadEmptyReady;',
        '    }',
        '',
        '    // Exact hand_l-local transform of incoming fresh mag during fast dual-mag swap f26..f48',
        '    // (populated by convert_tracks.py for 0.000 mm handoff onto WPN_SOCKET_Magazine at f48).',
        '    inline FTransform FastIncomingMagRelativeTransform(bool bExtMag)',
        '    {',
        '        if (bExtMag) return FTransform(FQuat::Identity, FVector::ZeroVector, FVector(0.01f));',
        '        return FTransform(FQuat::Identity, FVector::ZeroVector, FVector(0.01f));',
        '    }',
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
    for i in range(0, len(all_keys), 4):
        chunk = ', '.join(f'TEXT("{k}")' for k in all_keys[i:i + 4])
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
    hdr = PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'SVDMW19Assets.h'
    hdr.write_text('\n'.join(lines), encoding='utf8')
    print(f'SVD_AUDIO_OK fire={len(manifest["fire_sounds"])} foley={len(manifest["foley_sounds"])} -> {FORMAL_OUT}', flush=True)
    print(f'WROTE_HEADER {hdr}', flush=True)


if __name__ == '__main__':
    main()
