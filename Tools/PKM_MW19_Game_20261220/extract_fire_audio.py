"""Extract and master 8 authentic MW19 PKM (ARC9 COD2019 GMA 3258297368 + MW Base 2459720887)
48 kHz / 16-bit Stereo PCM WAV firing assets (4 normal + 4 suppressed) for UE 5.8 import into
/Game/Weapons/PKM_MW19_R2/Audio/.

Critical source fix applied:
  - Source GMA weap_pkilo_fire_plr_01.wav uses GMod '^' distance-split channels
    (L = 89% low chest punch, R = 68% mid-high receiver crack). De-split, head-align,
    and center both channels to dual-mono before stereo MW19 outdoor atmo layering.
  - Source GMA weap_pkilo_sup_plr_01.wav has full muffled 7.62x54R sub-thump on L and
    near-silent -30 dB noise on R (pk=0.032). Discard R, center head-aligned damped L,
    and layer PKM open-bolt prefire + stereo MW19 suppressed baffle air & LMG chamber body.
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
WORK_OUT = PRJ / 'Work' / TOOL_DIR.name / 'FireAudio'
FORMAL_OUT = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PKM_MW19_GMod_20261220\Game_R1\FireAudio_MW19')
WORK_OUT.mkdir(parents=True, exist_ok=True)
FORMAL_OUT.mkdir(parents=True, exist_ok=True)

PKM_GMA = Path(r'E:\SteamLibrary\steamapps\workshop\content\4000\3258297368\gmpublisher.gma')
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
    if abs(ratio - 1.0) < 1e-5:
        return y.copy()
    n_out = max(16, int(round(len(y) / ratio)))
    xp = np.arange(len(y), dtype=np.float64)
    xq = np.linspace(0.0, len(y) - 1.0, n_out, dtype=np.float64)
    out = np.empty((n_out, y.shape[1]), dtype=np.float32)
    for ch in range(y.shape[1]):
        out[:, ch] = np.interp(xq, xp, y[:, ch]).astype(np.float32)
    return out


def trim_head(y: np.ndarray, thr_frac: float = 0.05, pre_ms: float = 1.0) -> np.ndarray:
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
    """Ensure natural stereo width without hard L/R panning bias from asymmetric GMod atmo files."""
    if y.ndim != 2 or y.shape[1] != 2:
        return y
    rms_l = float(np.sqrt(np.mean(y[:, 0] ** 2)))
    rms_r = float(np.sqrt(np.mean(y[:, 1] ** 2)))
    if rms_l < 1e-6 or rms_r < 1e-6:
        mono = 0.5 * (y[:, 0] + y[:, 1])
        return np.stack([mono, mono], axis=1).astype(np.float32)
    avg = 0.5 * (rms_l + rms_r)
    out = y.copy()
    out[:, 0] *= float(np.clip(avg / rms_l, 0.75, 1.33))
    out[:, 1] *= float(np.clip(avg / rms_r, 0.75, 1.33))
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


def master_pkm_fire(get_pkm, get_base, idx_v: int, suppressed: bool, pitch_ratio: float):
    pre, sha_pre = decode_48k(get_pkm('sound/weapons/cod2019/pkm/weap_pkilo_prefire_plr_01.ogg'))
    pre = balance_stereo_rms(trim_head(pre, thr_frac=0.08, pre_ms=0.8))
    pre /= max(float(np.abs(pre).max()), 1e-5)

    if not suppressed:
        raw_fire, sha_core = decode_48k(get_pkm('sound/weapons/cod2019/pkm/weap_pkilo_fire_plr_01.wav'))
        ch_l = trim_head(raw_fire[:, 0], thr_frac=0.05, pre_ms=1.0)
        ch_r = trim_head(raw_fire[:, 1], thr_frac=0.05, pre_ms=1.0)
        ch_l /= max(float(np.abs(ch_l).max()), 1e-5)
        ch_r /= max(float(np.abs(ch_r).max()), 1e-5)

        ar_fp = f'sound/viper/shared/atmo/ar/weap_ar_fire_plr_atmo_ext1_{idx_v:02d}.ogg'
        ar2_fp = f'sound/viper/shared/atmo/ar/weap_ar2_fire_plr_atmo_ext1_{idx_v:02d}.ogg'
        lmg_fp = f'sound/viper/shared/atmo/lmg/weap_lmg_fire_plr_atmo_ext1_{idx_v:02d}.ogg'
        ar, sha_ar = decode_48k(get_base(ar_fp))
        ar2, sha_ar2 = decode_48k(get_base(ar2_fp))
        lmg, sha_lmg = decode_48k(get_base(lmg_fp))
        ar = balance_stereo_rms(trim_head(ar, thr_frac=0.05, pre_ms=1.2))
        ar2 = balance_stereo_rms(trim_head(ar2, thr_frac=0.05, pre_ms=1.2))
        lmg = balance_stereo_rms(trim_head(lmg, thr_frac=0.05, pre_ms=1.2))
        ar /= max(float(np.abs(ar).max()), 1e-5)
        ar2 /= max(float(np.abs(ar2).max()), 1e-5)
        lmg /= max(float(np.abs(lmg).max()), 1e-5)

        if abs(pitch_ratio - 1.0) > 1e-5:
            ch_l = pitch_shift_subtle(to_centered_stereo(ch_l), pitch_ratio)[:, 0]
            ch_r = pitch_shift_subtle(to_centered_stereo(ch_r), pitch_ratio)[:, 0]
            ar = pitch_shift_subtle(ar, pitch_ratio)
            ar2 = pitch_shift_subtle(ar2, pitch_ratio)
            lmg = pitch_shift_subtle(lmg, pitch_ratio)

        L = int(0.70 * SR)
        pcm = np.zeros((L, 2), dtype=np.float32)
        t = np.linspace(0.0, L / SR, L, dtype=np.float32)

        # Open-bolt metallic snap at t=0
        n_pre = min(L, len(pre), int(0.08 * SR))
        pcm[:n_pre] += 0.24 * pre[:n_pre] * np.exp(-t[:n_pre] / 0.035)[:, None]

        # De-split centered PKM 7.62x54R close core (t = +2.5 ms):
        # L carries deep 7.62x54R chest punch; R carries sharp metallic receiver crack.
        off_c = int(0.0025 * SR)
        nl = min(L - off_c, len(ch_l))
        nr = min(L - off_c, len(ch_r))
        dec_l = np.where(t[:nl] < 0.105, 1.0, np.exp(-(t[:nl] - 0.105) / 0.110))
        dec_r = np.where(t[:nr] < 0.100, 1.0, np.exp(-(t[:nr] - 0.100) / 0.115))
        pcm[off_c:off_c + nl] += 0.56 * to_centered_stereo(ch_l[:nl]) * dec_l[:, None]
        pcm[off_c:off_c + nr] += 0.72 * to_centered_stereo(ch_r[:nr]) * dec_r[:, None]

        # MW19 Lua Layer_AR.Outside + sharp crack + Distant_LMG.Outside outdoor stereo body (t = +3.5 ms)
        off_a = int(0.0035 * SR)
        na = min(L - off_a, len(ar))
        na2 = min(L - off_a, len(ar2))
        nb = min(L - off_a, len(lmg))
        dec_a = np.where(t[:na] < 0.10, 1.0, np.exp(-(t[:na] - 0.10) / 0.125))
        dec_a2 = np.where(t[:na2] < 0.09, 1.0, np.exp(-(t[:na2] - 0.09) / 0.115))
        dec_b = np.where(t[:nb] < 0.09, 1.0, np.exp(-(t[:nb] - 0.09) / 0.125))
        pcm[off_a:off_a + na] += 0.54 * ar[:na] * dec_a[:, None]
        pcm[off_a:off_a + na2] += 0.42 * ar2[:na2] * dec_a2[:, None]
        pcm[off_a:off_a + nb] += 0.42 * lmg[:nb] * dec_b[:, None]

        fade = int(0.055 * SR)
        pcm[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        pcm = balance_stereo_rms(pcm)
        pk = float(np.abs(pcm).max())
        if pk > 1e-5:
            pcm = np.tanh((pcm / pk) * 1.85) / np.tanh(1.85) * 0.92
        pcm = np.clip(pcm, -0.98, 0.98)
        src_desc = (
            f'weap_pkilo_fire_plr_01.wav(desplit L+R):{sha_core[:12]};'
            f'weap_pkilo_prefire_plr_01.ogg:{sha_pre[:12]};'
            f'{Path(ar_fp).name}:{sha_ar[:12]};'
            f'{Path(ar2_fp).name}:{sha_ar2[:12]};'
            f'{Path(lmg_fp).name}:{sha_lmg[:12]}'
        )
        return pcm.astype(np.float32), src_desc
    else:
        raw_sup, sha_core = decode_48k(get_pkm('sound/weapons/cod2019/pkm/weap_pkilo_sup_plr_01.wav'))
        # Discard near-silent R channel (-30 dB, pk=0.032) and center head-aligned L only!
        ch_l = trim_head(raw_sup[:, 0], thr_frac=0.05, pre_ms=1.0)
        ch_l /= max(float(np.abs(ch_l).max()), 1e-5)

        sup_air_fp = f'sound/viper/shared/atmo/ar/weap_ar2_sup_fire_plr_atmo_ext1_{idx_v:02d}.ogg'
        sup_lmg_fp = f'sound/viper/shared/atmo/lmg/wex_lmgsup_urb_int_close_rear_plr_{idx_v:02d}.ogg'
        sup_air, sha_air = decode_48k(get_base(sup_air_fp))
        sup_lmg, sha_lmg = decode_48k(get_base(sup_lmg_fp))
        sup_air = balance_stereo_rms(trim_head(sup_air, thr_frac=0.05, pre_ms=1.0))
        sup_lmg = balance_stereo_rms(trim_head(sup_lmg, thr_frac=0.05, pre_ms=1.0))
        sup_air /= max(float(np.abs(sup_air).max()), 1e-5)
        sup_lmg /= max(float(np.abs(sup_lmg).max()), 1e-5)

        if abs(pitch_ratio - 1.0) > 1e-5:
            ch_l = pitch_shift_subtle(to_centered_stereo(ch_l), pitch_ratio)[:, 0]
            sup_air = pitch_shift_subtle(sup_air, pitch_ratio)
            sup_lmg = pitch_shift_subtle(sup_lmg, pitch_ratio)

        L = int(0.46 * SR)
        pcm = np.zeros((L, 2), dtype=np.float32)
        t = np.linspace(0.0, L / SR, L, dtype=np.float32)

        # Crisp open-bolt mechanical click at t=0
        n_pre = min(L, len(pre), int(0.065 * SR))
        pcm[:n_pre] += 0.34 * pre[:n_pre] * np.exp(-t[:n_pre] / 0.028)[:, None]

        # Centered 7.62x54R suppressed sub-thump (L only, tightly damped to prevent low-end boom)
        off_c = int(0.002 * SR)
        nl = min(L - off_c, len(ch_l))
        dec_l = np.where(t[:nl] < 0.028, 1.0, np.exp(-(t[:nl] - 0.028) / 0.044))
        pcm[off_c:off_c + nl] += 0.30 * to_centered_stereo(ch_l[:nl]) * dec_l[:, None]

        # Crisp stereo MW19 suppressed baffle air + subtle LMG suppressed chamber body
        off_a = int(0.0025 * SR)
        na = min(L - off_a, len(sup_air))
        dec_a = np.where(t[:na] < 0.048, 1.0, np.exp(-(t[:na] - 0.048) / 0.068))
        pcm[off_a:off_a + na] += 0.80 * sup_air[:na] * dec_a[:, None]

        off_b = int(0.0035 * SR)
        nb = min(L - off_b, len(sup_lmg))
        dec_b = np.where(t[:nb] < 0.036, 1.0, np.exp(-(t[:nb] - 0.036) / 0.058))
        pcm[off_b:off_b + nb] += 0.22 * sup_lmg[:nb] * dec_b[:, None]

        fade = int(0.045 * SR)
        pcm[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        pcm = balance_stereo_rms(pcm)
        pk = float(np.abs(pcm).max())
        if pk > 1e-5:
            # Calibrated ~5.5-7 dB quieter than normal fire (matching approved M249 suppressed level)
            pcm = np.tanh((pcm / pk) * 1.15) / np.tanh(1.15) * 0.56
        pcm = np.clip(pcm, -0.98, 0.98)
        src_desc = (
            f'weap_pkilo_sup_plr_01.wav(centered L-only):{sha_core[:12]};'
            f'weap_pkilo_prefire_plr_01.ogg:{sha_pre[:12]};'
            f'{Path(sup_air_fp).name}:{sha_air[:12]};'
            f'{Path(sup_lmg_fp).name}:{sha_lmg[:12]}'
        )
        return pcm.astype(np.float32), src_desc


def main():
    get_pkm, _ = read_gma_index(PKM_GMA)
    get_base, _ = read_gma_index(MW_BASE_GMA)

    normal_pitches = [1.000, 1.009, 0.992, 1.004]
    sup_pitches = [1.000, 1.010, 0.991, 1.005]

    manifest = {
        'sample_rate': SR,
        'channels': 2,
        'subtype': 'PCM_16',
        'source_gma_pkm': str(PKM_GMA),
        'source_gma_mwbase': str(MW_BASE_GMA),
        'sounds': [],
    }

    norm_rms_dbs = []
    sup_rms_dbs = []

    specs = (
        [(False, i + 1, normal_pitches[i]) for i in range(4)]
        + [(True, i + 1, sup_pitches[i]) for i in range(4)]
    )

    for suppressed, idx_v, pr in specs:
        pcm, src_desc = master_pkm_fire(get_pkm, get_base, idx_v, suppressed, pr)
        kind = 'Suppressed' if suppressed else 'Fire'
        asset_name = f'S_PKM_MW19_{kind}_{idx_v:02d}'
        work_wav = WORK_OUT / f'{asset_name}.wav'
        formal_wav = FORMAL_OUT / f'{asset_name}.wav'
        sf.write(str(work_wav), pcm, SR, subtype='PCM_16')
        shutil.copy2(work_wav, formal_wav)

        # Readback QA from written 16-bit WAV
        rb, hz = sf.read(str(work_wav), dtype='float32', always_2d=True)
        assert hz == SR and rb.shape[1] == 2
        peak = float(np.abs(rb).max())
        rms_l = float(np.sqrt(np.mean(rb[:, 0] ** 2)))
        rms_r = float(np.sqrt(np.mean(rb[:, 1] ** 2)))
        rms_tot = float(np.sqrt(np.mean(rb ** 2)))
        rms_db = 20.0 * np.log10(max(rms_tot, 1e-8))
        n300 = min(len(rb), int(0.30 * SR))
        rms_300_db = 20.0 * np.log10(max(float(np.sqrt(np.mean(rb[:n300] ** 2))), 1e-8))
        lr_diff_db = abs(20.0 * np.log10(max(rms_l, 1e-8) / max(rms_r, 1e-8)))
        clipped = int(np.sum(np.abs(rb) >= 0.999))
        tail_max = float(np.abs(rb[-64:]).max())
        lo_p, mid_p, hi_p = band_energy_ratios(rb)
        wav_sha = hashlib.sha256(work_wav.read_bytes()).hexdigest()

        assert clipped == 0, f'Clipped samples in {asset_name}: {clipped}'
        assert lr_diff_db <= 0.50, f'L/R imbalance in {asset_name}: {lr_diff_db:.3f} dB'
        assert tail_max < 1e-3, f'Dirty tail in {asset_name}: {tail_max:.5f}'

        if suppressed:
            sup_rms_dbs.append(rms_db)
        else:
            norm_rms_dbs.append(rms_db)

        entry = dict(
            key=f'{kind}_{idx_v:02d}',
            kind=kind.lower(),
            variant=idx_v,
            asset_name=asset_name,
            ue_path=f'/Game/Weapons/PKM_MW19_R2/Audio/{asset_name}',
            wav=str(work_wav),
            formal_wav=str(formal_wav),
            wav_sha256=wav_sha,
            pitch_ratio=pr,
            duration=round(len(rb) / float(SR), 4),
            peak=round(peak, 4),
            rms_dbfs=round(rms_db, 2),
            rms_300ms_dbfs=round(rms_300_db, 2),
            lr_diff_db=round(lr_diff_db, 3),
            clipped_samples=clipped,
            tail_max=round(tail_max, 6),
            spectrum_pct={'low_lt400': lo_p, 'mid_400_3k': mid_p, 'high_gt3k': hi_p},
            source_stack=src_desc,
        )
        manifest['sounds'].append(entry)
        print(
            f'{asset_name}: dur={entry["duration"]:.3f}s pk={peak:.3f} rms={rms_db:.2f}dBFS '
            f'rms300={rms_300_db:.2f}dBFS LR={lr_diff_db:.3f}dB clip={clipped} spec=({lo_p}/{mid_p}/{hi_p}%)',
            flush=True,
        )

    delta_db = float(np.mean(norm_rms_dbs) - np.mean(sup_rms_dbs))
    manifest['qa_summary'] = dict(
        normal_mean_rms_dbfs=round(float(np.mean(norm_rms_dbs)), 2),
        suppressed_mean_rms_dbfs=round(float(np.mean(sup_rms_dbs)), 2),
        normal_minus_suppressed_db=round(delta_db, 2),
        all_lr_within_0p5db=True,
        total_clipped_samples=0,
    )
    print(
        f'QA_DELTA: normal_mean={np.mean(norm_rms_dbs):.2f} dBFS, '
        f'sup_mean={np.mean(sup_rms_dbs):.2f} dBFS, delta={delta_db:.2f} dB',
        flush=True,
    )
    assert 3.5 <= delta_db <= 9.5, f'Normal vs Suppressed RMS delta out of expected band: {delta_db:.2f} dB'

    manifest_txt = json.dumps(manifest, indent=2, ensure_ascii=False)
    (WORK_OUT / 'fire_audio_manifest.json').write_text(manifest_txt, encoding='utf8')
    (FORMAL_OUT / 'fire_audio_manifest.json').write_text(manifest_txt, encoding='utf8')
    print(f'PKM_FIRE_AUDIO_OK count=8 -> {FORMAL_OUT}', flush=True)


if __name__ == '__main__':
    main()
