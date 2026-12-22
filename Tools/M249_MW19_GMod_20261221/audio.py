"""Build 48 kHz / 24-bit synchronized offline preview audio tracks for M249 R2 Review:
- Firing (`fire`, `fire_ads`): Uses MW2019 GMA 3258297368 original Bruen Mk9 (M249 SAW) layered firing stack
  (`weap_mkilo3_fire_plr_01.wav` + open-bolt `prefire` + `Layer_AR.Outside` reflection + LMG outdoor tail).
- Mechanical Foley (`draw_first`, `draw`, `holster`, `ads_in`, `ads_out`, `reload*`, `reload_smag*`, `inspect*`, `jam_fix`):
  Decodes MW2019 Bruen Mk9 original Foley .ogg files in-place from local GMA 3258297368 per Lua EventTable timestamps."""
from library import *
from ingest import gma_index, read_member, GMA_MAIN
from scipy.signal import resample_poly
from math import gcd
import io, hashlib, subprocess
import soundfile as sf
import imageio_ffmpeg as ff

SR = 48000
SOUND_DIR = OUT / 'Audio'
SOUND_DIR.mkdir(exist_ok=True)
FF = ff.get_ffmpeg_exe()

PROJECT_FIRE_WAV = BASE / 'SourceAssets/M249Orpind20261107/AudioRealCC0_20261126/V3_FireAndEquip/Fire_V2_RealSAW_HeavyThunder/S_M249_Fire_01.wav'
_, _GMA_ENTRIES, _GMA_BASE = gma_index(GMA_MAIN)


@lru_cache(maxsize=64)
def load_wav_file(path_str):
    path = Path(path_str)
    data, hz = sf.read(str(path), dtype='float32', always_2d=True)
    if hz != SR:
        g = gcd(SR, hz)
        data = resample_poly(data, SR // g, hz // g, axis=0)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    elif data.shape[1] > 2:
        data = data[:, :2]
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    return data.astype('float32'), sha


@lru_cache(maxsize=64)
def load_gma_audio(member_path):
    raw = read_member(GMA_MAIN, _GMA_ENTRIES, _GMA_BASE, member_path)
    sha = hashlib.sha256(raw).hexdigest()
    try:
        data, hz = sf.read(io.BytesIO(raw), dtype='float32', always_2d=True)
        if hz != SR:
            g = gcd(SR, hz)
            data = resample_poly(data, SR // g, hz // g, axis=0)
        if data.shape[1] == 1:
            data = np.repeat(data, 2, axis=1)
        elif data.shape[1] > 2:
            data = data[:, :2]
        return data.astype('float32'), sha
    except Exception:
        p = subprocess.run(
            [FF, '-loglevel', 'error', '-i', 'pipe:0', '-f', 'f32le', '-ac', '2', '-ar', str(SR), 'pipe:1'],
            input=raw, capture_output=True, check=True,
        )
        data = np.frombuffer(p.stdout, dtype=np.float32).reshape(-1, 2).copy()
        return data, sha


LUA_KEY_MAP = {
    'draw_first': 'ready',
    'draw': 'draw',
    'holster': 'holster',
    'reload': 'reload',
    'reload_empty': 'reload_empty',
    'reload_fast': 'reload_fast',
    'reload_fast_empty': 'reload_fast_empty',
    'reload_smag': 'reload_smag',
    'reload_smag_empty': 'reload_smag_empty',
    'reload_smag_fast': 'reload_smag_fast',
    'reload_smag_fast_empty': 'reload_smag_fast_empty',
    'inspect': 'inspect',
    'inspect_smag': 'inspect_smag',
    'jam_fix': 'fix',
}

ADS_FOLEY = {
    'ads_in': 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_ads_up.ogg',
    'ads_out': 'sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_ads_down.ogg',
}


MW19_FIRE_STACK = [
    ('sound/weapons/cod2019/bruenmk9/weap_mkilo3_fire_plr_01.wav', 0.015, 1.00),
    ('sound/weapons/cod2019/bruenmk9/weap_mkilo3_prefire_plr_01.ogg', 0.005, 0.25),
    ('sound/weapons/cod2019/shared/reflection/ar/weap_refl_ar_urb/weap_refl_ar_urb_ext_close_front_01.wav', 0.020, 0.28),
    ('sound/weapons/cod2019/shared/atmo/lmg/weap_lmg_fire_plr_atmo_ext1_01.wav', 0.025, 0.22),
]

MW19_FIRE_SUP_STACK = [
    ('sound/weapons/cod2019/bruenmk9/weap_mkilo3_sup_plr_01.wav', 0.015, 1.00),
    ('sound/weapons/cod2019/bruenmk9/weap_mkilo3_prefire_plr_01.ogg', 0.005, 0.22),
    ('sound/weapons/cod2019/shared/atmo/lmg/wex_lmgsup_urb_int_close_rear_plr_01.ogg', 0.025, 0.25),
]


def produce_clip_audio(r):
    name = r['name']
    length = r['duration']
    events = []

    if name in ('fire', 'fire_ads'):
        for fmem, t_ev, g_ev in MW19_FIRE_STACK:
            if fmem in _GMA_ENTRIES:
                _, sha = load_gma_audio(fmem)
                events.append(dict(
                    name=Path(fmem).stem,
                    seconds=t_ev,
                    source='MW19 GMA 3258297368 Original Bruen Mk9 Fire Stack',
                    file=fmem,
                    sha256=sha,
                    gain=g_ev,
                    kind='gma_ogg',
                ))
    elif name in ADS_FOLEY and ADS_FOLEY[name] in _GMA_ENTRIES:
        fmem = ADS_FOLEY[name]
        _, sha = load_gma_audio(fmem)
        events.append(dict(
            name=Path(fmem).stem,
            seconds=0.0,
            source='MW19 GMA 3258297368 Original Bruen Mk9 Foley',
            file=fmem,
            sha256=sha,
            gain=0.85,
            kind='gma_ogg',
        ))
    elif name in LUA_KEY_MAP:
        lkey = LUA_KEY_MAP[name]
        la = sdata['lua_anims'].get(lkey, {})
        for ev in la.get('events', []):
            if ev.get('source_gma') == 'main' and ev['file'] in _GMA_ENTRIES:
                # Filter stray out-of-range Lua timestamp (e.g. reload_smag_fast_empty has 107/30 > 2.867s)
                if float(ev['time']) > length + 0.05:
                    continue
                _, sha = load_gma_audio(ev['file'])
                events.append(dict(
                    name=Path(ev['file']).stem,
                    seconds=float(ev['time']),
                    source='MW19 GMA 3258297368 Original Bruen Mk9 Foley',
                    file=ev['file'],
                    sha256=sha,
                    gain=1.00,
                    kind='gma_ogg',
                ))

    tail_sec = 1.6 if events else 0.0
    pcm = np.zeros((max(int((length + tail_sec) * SR), 1024), 2), dtype='float32')
    for ev in events:
        if ev['kind'] == 'project_wav':
            y, _ = load_wav_file(ev['file'])
        else:
            y, _ = load_gma_audio(ev['file'])
        start = max(0, round(ev['seconds'] * SR))
        n = min(len(y), len(pcm) - start)
        if n > 0:
            pcm[start:start + n] += y[:n] * ev['gain']

    peak = float(np.max(np.abs(pcm)))
    if peak > 1e-5:
        target_peak = 0.88 if name.startswith('fire') else 0.72
        gain = min(3.5, target_peak / peak)
        pcm *= gain
        nz = np.flatnonzero(np.max(np.abs(pcm), axis=1) > 1e-5)
        end_n = max(round(length * SR), int(nz[-1]) + 2400) if len(nz) else round(length * SR)
        pcm = pcm[:min(end_n, len(pcm))]
        fade = min(480, len(pcm))
        pcm[-fade:] *= np.linspace(1.0, 0.0, fade)[:, None]
    else:
        gain = 1.0
        pcm = pcm[:max(1, round(length * SR))]

    wav_out = SOUND_DIR / f'{name}.wav'
    sf.write(wav_out, pcm, SR, subtype='PCM_24')
    return dict(
        name=name,
        wav=f'Audio/{name}.wav',
        duration=round(len(pcm) / SR, 4),
        peak=round(float(np.max(np.abs(pcm))), 4),
        gain=round(float(gain), 4),
        events=events,
    )


if __name__ == '__main__':
    lib = json.loads((OUT / 'Library.json').read_text(encoding='utf8'))
    manifest = []
    for r in lib['library']:
        rec = produce_clip_audio(r)
        manifest.append(rec)
        print(f'AUDIO {rec["name"]:24s} ev={len(rec["events"]):2d} dur={rec["duration"]:5.2f}s peak={rec["peak"]:.3f} gain={rec["gain"]:.2f}', flush=True)
    (OUT / 'Audio.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf8')
    print(f'AUDIO_DONE tracks={len(manifest)} total_events={sum(len(m["events"]) for m in manifest)}', flush=True)
