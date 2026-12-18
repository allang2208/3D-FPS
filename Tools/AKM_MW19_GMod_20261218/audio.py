"""Build 48 kHz / 24-bit synchronized offline preview audio tracks for AKM R1 Review
USING EXCLUSIVELY EXISTING PROJECT AKM AUDIO (SourceAssets/AKMVideoAudio20260921 + S_AKM_DryClick).
Strictly follows user instruction: DO NOT replace existing AKM game sounds!"""
from library import *
from scipy.signal import resample_poly
from math import gcd
import soundfile as sf
import hashlib

SR = 48000
SOUND_DIR = OUT / 'Audio'
SOUND_DIR.mkdir(exist_ok=True)

AKM_AUDIO_DIR = BASE / 'SourceAssets/AKMVideoAudio20260921'
PROJECT_WAVS = {
    'S_AKM_Fire': AKM_AUDIO_DIR / 'S_AKM_Fire.wav',
    'S_AKM_MagOut': AKM_AUDIO_DIR / 'S_AKM_MagOut.wav',
    'S_AKM_MagInsert': AKM_AUDIO_DIR / 'S_AKM_MagInsert.wav',
    'S_AKM_MagSeat': AKM_AUDIO_DIR / 'S_AKM_MagSeat.wav',
    'S_AKM_ChargePull': AKM_AUDIO_DIR / 'S_AKM_ChargePull.wav',
    'S_AKM_ChargeRelease': AKM_AUDIO_DIR / 'S_AKM_ChargeRelease.wav',
    'S_AKM_DryClick': BASE / 'SourceAssets/AKM/S_AKM_DryClick.wav',
}

@lru_cache(maxsize=32)
def load_project_wav(key):
    path = PROJECT_WAVS[key]
    data, hz = sf.read(str(path), dtype='float32', always_2d=True)
    if hz != SR:
        g = gcd(SR, hz)
        data = resample_poly(data, SR // g, hz // g, axis=0)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    elif data.shape[1] > 2:
        data = data[:, :2]
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    return data.astype('float32'), str(path), sha

# Exact mechanical contact times (seconds) matched to v_akilo47 keyframe motions
CLIP_CUES = {
    'fire': [
        (0.015, 'S_AKM_Fire', 1.00),
    ],
    'fire_ads': [
        (0.015, 'S_AKM_Fire', 1.00),
    ],
    'draw_first': [
        (0.567, 'S_AKM_ChargePull', 0.90),
        (0.767, 'S_AKM_ChargeRelease', 0.95),
    ],
    'reload': [
        (0.686, 'S_AKM_MagOut', 0.88),
        (1.029, 'S_AKM_MagInsert', 0.90),
        (1.371, 'S_AKM_MagSeat', 0.95),
    ],
    'reload_empty': [
        (0.733, 'S_AKM_MagOut', 0.92),
        (1.267, 'S_AKM_MagInsert', 0.90),
        (1.567, 'S_AKM_MagSeat', 0.95),
        (2.100, 'S_AKM_ChargePull', 0.92),
        (2.267, 'S_AKM_ChargeRelease', 0.96),
    ],
    'reload_drum': [
        (0.467, 'S_AKM_MagOut', 0.90),
        (1.380, 'S_AKM_MagInsert', 0.90),
        (1.680, 'S_AKM_MagSeat', 0.96),
    ],
    'reload_empty_drum': [
        (0.820, 'S_AKM_MagOut', 0.92),
        (1.350, 'S_AKM_MagInsert', 0.90),
        (1.620, 'S_AKM_MagSeat', 0.96),
        (2.800, 'S_AKM_ChargePull', 0.92),
        (3.050, 'S_AKM_ChargeRelease', 0.96),
    ],
    'semi_on': [
        (0.220, 'S_AKM_DryClick', 0.58),
    ],
    'semi_off': [
        (0.200, 'S_AKM_DryClick', 0.58),
    ],
}

def produce_clip_audio(r):
    name = r['name']
    length = r['duration']
    events = []
    for t_sec, wav_key, gain in CLIP_CUES.get(name, []):
        _, fpath, sha = load_project_wav(wav_key)
        events.append(dict(
            name=wav_key,
            seconds=round(float(t_sec), 6),
            source='Existing Project AKM Audio',
            file=fpath,
            sha256=sha,
            gain=float(gain),
        ))

    tail_sec = 1.6 if events else 0.0
    pcm = np.zeros((max(int((length + tail_sec) * SR), 1024), 2), dtype='float32')
    for ev in events:
        y, _, _ = load_project_wav(ev['name'])
        start = max(0, round(ev['seconds'] * SR))
        n = min(len(y), len(pcm) - start)
        if n > 0:
            pcm[start:start + n] += y[:n] * ev['gain']

    peak = float(np.max(np.abs(pcm)))
    if peak > 1e-5:
        target_peak = 0.88 if name.startswith('fire') else 0.68
        gain = min(0.95, target_peak / peak)
        pcm *= gain
        nz = np.flatnonzero(np.max(np.abs(pcm), axis=1) > 1e-5)
        end_n = max(round(length * SR), int(nz[-1]) + 2400) if len(nz) else round(length * SR)
        pcm = pcm[:min(end_n, len(pcm))]
        fade = min(480, len(pcm))
        pcm[-fade:] *= np.linspace(1.0, 0.0, fade)[:, None]
    else:
        gain = 1.0
        pcm = pcm[:max(1, round(length * SR))]

    sf.write(str(SOUND_DIR / f'{name}.wav'), pcm, SR, subtype='PCM_24')
    return dict(events=events, gain=round(float(gain), 4), samples=len(pcm))

if __name__ == '__main__':
    rows = json.loads((OUT / 'Library.json').read_text(encoding='utf8'))['library']
    results = {r['name']: produce_clip_audio(r) for r in rows}
    (OUT / 'SoundEvents.json').write_text(json.dumps(dict(
        policy='Existing project AKM audio preserved verbatim; zero GMod audio replacement',
        sample_rate=SR,
        clips=results,
    ), indent=2, ensure_ascii=False), encoding='utf8')
    total_ev = sum(len(v['events']) for v in results.values())
    print(f'AUDIO_DONE clips={len(results)} events={total_ev} unique_project_wavs={load_project_wav.cache_info().currsize}', flush=True)
