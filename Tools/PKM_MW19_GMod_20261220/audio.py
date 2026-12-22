"""Build 48 kHz / 24-bit synchronized offline preview audio tracks for PKM R1 Review:
- Firing (`fire`, `fire_ads`): EXCLUSIVELY uses project approved `SourceAssets/PKMLowpolyAudio20260922/S_PKM_Fire.wav`.
- Mechanical Foley (`draw_first`, `draw`, `holster`, `reload*`, `inspect`, `jam_fix`):
  Decodes MW2019 PKM original Foley .ogg files in-place from local GMA 3258297368 per Lua EventTable timestamps."""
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

PROJECT_FIRE_WAV = BASE / 'SourceAssets/PKMLowpolyAudio20260922/S_PKM_Fire.wav'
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
        # Fallback to ffmpeg pipe decoding to 48kHz stereo float32
        p = subprocess.run(
            [FF, '-loglevel', 'error', '-i', 'pipe:0', '-f', 'f32le', '-ac', '2', '-ar', str(SR), 'pipe:1'],
            input=raw, capture_output=True, check=True,
        )
        data = np.frombuffer(p.stdout, dtype=np.float32).reshape(-1, 2).copy()
        return data, sha


# Map our clip key -> ARC9 Lua animation key in source.json['lua_anims']
LUA_KEY_MAP = {
    'draw_first': 'ready',
    'draw': 'draw',
    'holster': 'holster',
    'reload': 'reload',
    'reload_empty': 'reload_empty',
    'reload_fast': 'reload_fast',
    'reload_fast_empty': 'reload_fast_empty',
    'inspect': 'inspect',
    'jam_fix': 'fix',
}


def produce_clip_audio(r):
    name = r['name']
    length = r['duration']
    events = []

    if name in ('fire', 'fire_ads'):
        _, sha = load_wav_file(str(PROJECT_FIRE_WAV))
        events.append(dict(
            name='S_PKM_Fire',
            seconds=0.012,
            source='Project Approved PKM Fire Audio',
            file=str(PROJECT_FIRE_WAV),
            sha256=sha,
            gain=1.00,
            kind='project_wav',
        ))
    elif name in LUA_KEY_MAP:
        lkey = LUA_KEY_MAP[name]
        la = sdata['lua_anims'].get(lkey, {})
        for ev in la.get('events', []):
            if ev.get('source_gma') == 'main' and ev['file'] in _GMA_ENTRIES:
                _, sha = load_gma_audio(ev['file'])
                events.append(dict(
                    name=Path(ev['file']).stem,
                    seconds=float(ev['time']),
                    source='MW19 GMA 3258297368 Original PKM Foley',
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
        print(f'AUDIO {rec["name"]:20s} ev={len(rec["events"]):2d} dur={rec["duration"]:5.2f}s peak={rec["peak"]:.3f} gain={rec["gain"]:.2f}', flush=True)
    (OUT / 'Audio.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf8')
    print(f'AUDIO_DONE tracks={len(manifest)} total_events={sum(len(m["events"]) for m in manifest)}', flush=True)
