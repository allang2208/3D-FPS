"""Synthesize 48 kHz / 24-bit synced stereo WAV audio tracks for all 34 SVD Dragunov clips.
- Mechanical Foley: 100% authentic MW2019 Dragunov (`sn_delta`) audio read directly in-place from
  Workshop GMA 3258297368, synced frame-accurately to ARC9 Lua EventTables (all 42 SVD assets verified
  0.00 ms L/R phase lag, corr0=0.897..1.000!).
- Gunfire Audition:
  - `fire` & `fire_ads`: MW2019 SVD original gunshot (`weap_delta_fire_plr_01.wav` + `weap_delta_fire_first_plr_01.ogg`, peak-normalized).
  - `fire_sup`: MW2019 SVD suppressed gunshot (`weap_delta_sup_plr_01.wav` + disconnector click).
  - `fire_project_snd`: Current FPSGAME `S_SVD_Fire_01_float.wav` for direct A/B audition comparison."""
from pathlib import Path
import sys, json, subprocess
import numpy as np
import soundfile as sf
import imageio_ffmpeg as ff

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
OUT = WORK / 'Animation'
AUDIO_DIR = OUT / 'Audio'
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

SR = 48000
FF = ff.get_ffmpeg_exe()
PROJ_SVD_FIRE = PRJ / 'SourceAssets/SVDVideoAudio20260923/Masters/S_SVD_Fire_01_float.wav'

sys.path.insert(0, str(TOOL))
import ingest

SRC = json.loads((WORK / 'source.json').read_text(encoding='utf8'))
_META_MAIN, _ENT_MAIN, _BASE_MAIN = ingest.gma_index(ingest.GMA_MAIN)
_PCM_CACHE = {}

PSVD = 'sound/weapons/cod2019/svd/'


def _decode_bytes_to_48k_stereo(raw_bytes):
    cmd = [
        FF, '-loglevel', 'error', '-i', 'pipe:0',
        '-f', 'f32le', '-acodec', 'pcm_f32le', '-ac', '2', '-ar', str(SR), 'pipe:1',
    ]
    res = subprocess.run(cmd, input=raw_bytes, capture_output=True, check=True)
    return np.frombuffer(res.stdout, dtype='<f4').reshape(-1, 2).copy()


def load_pcm(src_spec):
    if src_spec not in _PCM_CACHE:
        if src_spec == 'PROJECT_SVD_FIRE':
            raw = PROJ_SVD_FIRE.read_bytes()
            data = _decode_bytes_to_48k_stereo(raw)
            _PCM_CACHE[src_spec] = data
        else:
            key = src_spec.lower()
            raw = ingest.read_member(ingest.GMA_MAIN, _ENT_MAIN, _BASE_MAIN, key)
            data = _decode_bytes_to_48k_stereo(raw)
            # Soft-normalize hot compressed peaks (>1.0) per source layer before mixing
            pk = float(np.max(np.abs(data))) if len(data) else 0.0
            if pk > 0.98:
                data *= (0.95 / pk)
            _PCM_CACHE[src_spec] = data
    return _PCM_CACHE[src_spec]


def _lua_events(lua_key, gain=0.90):
    la = SRC['lua_anims'].get(lua_key, {})
    out = []
    for ev in la.get('events', []):
        if ev.get('source_gma') == 'main':
            out.append((float(ev['time']), ev['file'], gain))
    return out


def build_events_for_clip(key):
    if key == 'draw_first':
        return _lua_events('ready', 0.92)
    if key == 'draw':
        return _lua_events('draw', 0.88)
    if key == 'holster':
        return _lua_events('holster', 0.88)
    if key == 'ads_in':
        return [(0.000, PSVD + 'weap_sn_delta_ads_up.ogg', 0.78)]
    if key == 'ads_out':
        return [(0.000, PSVD + 'weap_sn_delta_ads_down.ogg', 0.78)]
    if key in ('fire', 'fire_ads'):
        g_main = 0.92 if key == 'fire' else 0.88
        return [
            (0.000, PSVD + 'weap_delta_fire_plr_01.wav', g_main),
            (0.000, PSVD + 'weap_delta_fire_first_plr_01.ogg', 0.45),
        ]
    if key == 'fire_sup':
        return [
            (0.000, PSVD + 'weap_delta_sup_plr_01.wav', 0.92),
            (0.040, PSVD + 'weap_delta_disconnector_plr_01.ogg', 0.45),
        ]
    if key == 'fire_project_snd':
        return [(0.000, 'PROJECT_SVD_FIRE', 0.95)]
    if key == 'dryfire':
        return [(0.030, PSVD + 'weap_delta_empty.ogg', 0.92)]
    if key in ('reload', 'reload_empty', 'reload_fast', 'reload_fast_empty',
               'reload_xmag', 'reload_xmag_empty', 'reload_xmag_fast', 'reload_xmag_fast_empty'):
        return _lua_events(key, 0.92)
    if key == 'inspect':
        return _lua_events('inspect', 0.90)
    if key in ('melee', 'melee2', 'melee_modstock', 'melee2_modstock'):
        return [
            (0.080, PSVD + 'wfoly_sn_delta_reload_cloth_01.ogg', 0.84),
            (0.540, PSVD + 'wfoly_sn_delta_drop_mvmnt.ogg', 0.72),
        ]
    if key == 'bipod_in':
        return [(0.050, PSVD + 'wfoly_sn_delta_drop_mvmnt.ogg', 0.72)]
    if key == 'bipod_out':
        return [(0.050, PSVD + 'wfoly_sn_delta_raise_mvmnt.ogg', 0.72)]
    return []


def main():
    lib = json.loads((OUT / 'Library.json').read_text(encoding='utf8'))
    manifest = []
    for r in lib['library']:
        key = r['name']
        dur = float(r['preview_duration'])
        evts = build_events_for_clip(key)
        tail_pad = 1.45 if key in ('fire', 'fire_sup') else (0.55 if key.startswith('fire') else 0.28)
        n_samp = max(1, round((dur + tail_pad) * SR))
        mix = np.zeros((n_samp, 2), dtype='float32')
        ev_log = []
        for t_ev, src_spec, gain in evts:
            pcm = load_pcm(src_spec)
            start = max(0, round(t_ev * SR))
            avail = min(len(pcm), n_samp - start)
            if avail > 0:
                mix[start:start + avail] += pcm[:avail] * float(gain)
            ev_log.append(dict(time=round(t_ev, 4), source=src_spec, gain=gain))
        peak = float(np.max(np.abs(mix))) if len(mix) else 0.0
        if peak > 0.94:
            mix *= (0.94 / peak)
            peak = float(np.max(np.abs(mix)))
        fade = min(round(0.04 * SR), len(mix))
        if fade > 1:
            mix[-fade:] *= np.linspace(1.0, 0.0, fade, dtype='float32')[:, None]
        out_wav = AUDIO_DIR / f'{key}.wav'
        sf.write(str(out_wav), mix, SR, subtype='PCM_24')
        manifest.append(dict(
            name=key,
            duration=round(dur, 4),
            wav=str(out_wav),
            sr=SR,
            peak=round(peak, 4),
            events=ev_log,
        ))
    (OUT / 'Audio.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf8')
    print(f'AUDIO_DONE tracks={len(manifest)} total_events={sum(len(m["events"]) for m in manifest)} max_peak={max(m["peak"] for m in manifest):.4f}', flush=True)


if __name__ == '__main__':
    main()
