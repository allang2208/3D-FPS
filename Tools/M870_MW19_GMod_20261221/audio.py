"""Synthesize 48 kHz / 24-bit synced stereo WAV audio tracks for all 34 M870 Tactical clips.
- Gunfire: Project-approved Remington 870 real shot (`S_M870_Fire.wav`, 48 kHz stereo).
- Mechanical Foley: 100% authentic MW2019 Model 680 (`romeo870`) audio read directly in-place from
  Workshop GMA 3258297368, synced frame-accurately to ARC9 Lua EventTables and pump-rack splice points."""
from pathlib import Path
import io, json, math, subprocess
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
M870_FIRE_WAV = PRJ / 'SourceAssets/M870Tactical20261015/Audio/S_M870_Fire.wav'

import sys
sys.path.insert(0, str(TOOL))
import ingest

_META_MAIN, _ENT_MAIN, _BASE_MAIN = ingest.gma_index(ingest.GMA_MAIN)
_PCM_CACHE = {}


def _decode_bytes_to_48k_stereo(raw_bytes, ext_hint='.ogg'):
    cmd = [
        FF, '-loglevel', 'error', '-i', 'pipe:0',
        '-f', 'f32le', '-acodec', 'pcm_f32le', '-ac', '2', '-ar', str(SR), 'pipe:1',
    ]
    res = subprocess.run(cmd, input=raw_bytes, capture_output=True, check=True)
    arr = np.frombuffer(res.stdout, dtype='<f4').reshape(-1, 2).copy()
    return arr


def load_pcm(src_spec):
    if src_spec not in _PCM_CACHE:
        if src_spec == 'PROJECT_M870_FIRE':
            data, fs = sf.read(str(M870_FIRE_WAV), dtype='float32', always_2d=True)
            if fs != SR or data.shape[1] != 2:
                raw = M870_FIRE_WAV.read_bytes()
                data = _decode_bytes_to_48k_stereo(raw, '.wav')
            _PCM_CACHE[src_spec] = data
        else:
            key = src_spec.lower()
            raw = ingest.read_member(ingest.GMA_MAIN, _ENT_MAIN, _BASE_MAIN, key)
            _PCM_CACHE[src_spec] = _decode_bytes_to_48k_stereo(raw, Path(key).suffix)
    return _PCM_CACHE[src_spec]


P680 = 'sound/weapons/cod2019/model680/'

def _rechamber(t0, variant='a', gain=0.92):
    return [
        (t0,         P680 + f'wfoly_sh_romeo870_rechamber_v2_01{variant}.ogg', gain),
        (t0 + 0.230, P680 + f'wfoly_sh_romeo870_rechamber_v2_02{variant}.ogg', gain),
    ]

def _shell_events_start(t0=0.0):
    return [
        (t0 + 0.000, P680 + 'wfoly_sh_romeo870_reload_start_twist.ogg', 0.85),
        (t0 + 0.533, P680 + 'wfoly_sh_romeo870_reload_start_shellin_01.ogg', 0.95),
    ]

def _shell_events_loop(t0=0.0, idx=1):
    return [
        (t0 + 0.000, P680 + 'wfoly_sh_romeo870_reload_loop_loadportstart.ogg', 0.72),
        (t0 + 0.300, P680 + 'wfoly_sh_romeo870_reload_loop_loadportend.ogg', 0.72),
        (t0 + 0.333, P680 + f'wfoly_sh_romeo870_reload_loop_shellin_{idx:02d}.ogg', 0.95),
    ]

def _shell_events_end(t0=0.0):
    return [(t0 + 0.000, P680 + 'wfoly_sh_romeo870_reload_end_turnover.ogg', 0.85)]

def _shell_events_end_empty(t0=0.0):
    return [
        (t0 + 0.000, P680 + 'wfoly_sh_romeo870_reload_empty_start_twist.ogg', 0.85),
        (t0 + 0.367, P680 + 'wfoly_sh_romeo870_rechamber_v2_01a.ogg', 0.94),
        (t0 + 0.600, P680 + 'wfoly_sh_romeo870_rechamber_v2_02a.ogg', 0.94),
        (t0 + 0.633, P680 + 'wfoly_sh_romeo870_reload_empty_start_end.ogg', 0.80),
    ]

def _shell_events_start_fast(t0=0.0):
    return [
        (t0 + 0.000, P680 + 'wfoly_sh_romeo870_reload_start_fast_twist.ogg', 0.85),
        (t0 + 0.500, P680 + 'wfoly_sh_romeo870_reload_start_fast_shellin_01.ogg', 0.95),
    ]

def _shell_events_loop_fast(t0=0.0, idx=1):
    return [
        (t0 + 0.000, P680 + 'wfoly_sh_romeo870_reload_loop_loadportstart.ogg', 0.70),
        (t0 + 0.267, P680 + f'wfoly_sh_romeo870_reload_loop_quick_shellin_{idx:02d}.ogg', 0.95),
    ]

def _shell_events_end_fast(t0=0.0):
    return [
        (t0 + 0.000, P680 + 'wfoly_sh_romeo870_reload_end_fast_twist.ogg', 0.85),
        (t0 + 0.533, P680 + 'wfoly_sh_romeo870_reload_end_fast_shoulder.ogg', 0.85),
    ]

def _shell_events_end_empty_fast(t0=0.0):
    return [
        (t0 + 0.000, P680 + 'wfoly_sh_romeo870_reload_end_fast_twist.ogg', 0.85),
        (t0 + 0.333, P680 + 'wfoly_sh_romeo870_rechamber_v2_01c.ogg', 0.94),
        (t0 + 0.567, P680 + 'wfoly_sh_romeo870_rechamber_v2_02c.ogg', 0.94),
    ]


def build_events_for_clip(key):
    if key == 'draw_first':
        return [
            (0.000, P680 + 'wfoly_sh_romeo870_raise_first_lift.ogg', 0.88),
            (0.250, P680 + 'wfoly_sh_romeo870_raise_first_chamber_e.ogg', 0.96),
            (0.633, P680 + 'wfoly_sh_romeo870_raise_first_shoulder.ogg', 0.86),
        ]
    if key == 'draw':
        return [(0.000, P680 + 'wfoly_sh_romeo870_raise.ogg', 0.85)]
    if key == 'holster':
        return [(0.000, P680 + 'wfoly_sh_romeo870_drop.ogg', 0.85)]
    if key == 'ads_in':
        return [(0.000, P680 + 'wfoly_sh_romeo870_ads_up.ogg', 0.72)]
    if key == 'ads_out':
        return [(0.000, P680 + 'wfoly_sh_romeo870_ads_down.ogg', 0.72)]
    if key == 'fire':
        return [(0.000, 'PROJECT_M870_FIRE', 0.95)] + _rechamber(14.0 / 30.0, 'a', 0.92)
    if key == 'fire_ads':
        return [(0.000, 'PROJECT_M870_FIRE', 0.92)] + _rechamber(14.0 / 30.0, 'b', 0.92)
    if key == 'fire_last':
        return [
            (0.000, 'PROJECT_M870_FIRE', 0.95),
            (0.060, P680 + 'weap_romeo870_disconnector_plr_01.ogg', 0.75),
        ]
    if key == 'pump_cycle':
        return _rechamber(2.0 / 30.0, 'c', 0.94)
    if key == 'inspect':
        return [
            (0.033, P680 + 'wfoly_sh_romeo870_inspect_01.ogg', 0.88),
            (1.500, P680 + 'wfoly_sh_romeo870_inspect_02.ogg', 0.88),
            (2.500, P680 + 'wfoly_sh_romeo870_inspect_03.ogg', 0.88),
            (3.667, P680 + 'wfoly_sh_romeo870_inspect_04.ogg', 0.88),
            (4.367, P680 + 'wfoly_sh_romeo870_inspect_05.ogg', 0.88),
        ]
    if key == 'melee':
        return [
            (0.100, P680 + 'wfoly_sh_romeo870_reload_end_fast_twist.ogg', 0.78),
            (0.680, P680 + 'wfoly_sh_romeo870_reload_end_fast_shoulder.ogg', 0.65),
        ]
    if key == 'reload_start':
        return _shell_events_start(0.0)
    if key == 'reload_loop':
        return _shell_events_loop(0.0, 1)
    if key == 'reload_end':
        return _shell_events_end(0.0)
    if key == 'reload_end_empty':
        return _shell_events_end_empty(0.0)
    if key == 'reload_demo_tac':
        t1 = 27.0 / 30.0; t2 = t1 + 22.0 / 30.0; t3 = t2 + 22.0 / 30.0
        return _shell_events_start(0.0) + _shell_events_loop(t1, 2) + _shell_events_loop(t2, 3) + _shell_events_end(t3)
    if key == 'reload_demo_empty':
        t1 = 27.0 / 30.0; t2 = t1 + 22.0 / 30.0; t3 = t2 + 22.0 / 30.0
        return _shell_events_start(0.0) + _shell_events_loop(t1, 2) + _shell_events_loop(t2, 4) + _shell_events_end_empty(t3)
    if key == 'reload_start_fast':
        return _shell_events_start_fast(0.0)
    if key == 'reload_loop_fast':
        return _shell_events_loop_fast(0.0, 1)
    if key == 'reload_end_fast':
        return _shell_events_end_fast(0.0)
    if key == 'reload_end_empty_fast':
        return _shell_events_end_empty_fast(0.0)
    if key == 'reload_fast_demo_tac':
        t1 = 25.0 / 30.0; t2 = t1 + 16.0 / 30.0; t3 = t2 + 16.0 / 30.0
        return _shell_events_start_fast(0.0) + _shell_events_loop_fast(t1, 2) + _shell_events_loop_fast(t2, 3) + _shell_events_end_fast(t3)
    if key == 'reload_fast_demo_empty':
        t1 = 25.0 / 30.0; t2 = t1 + 16.0 / 30.0; t3 = t2 + 16.0 / 30.0
        return _shell_events_start_fast(0.0) + _shell_events_loop_fast(t1, 2) + _shell_events_loop_fast(t2, 4) + _shell_events_end_empty_fast(t3)
    return []


def main():
    lib = json.loads((OUT / 'Library.json').read_text(encoding='utf8'))
    manifest = []
    for r in lib['library']:
        key = r['name']
        dur = float(r['preview_duration'])
        evts = build_events_for_clip(key)
        tail_pad = 0.45 if key.startswith('fire') else 0.25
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
        # Gentle tail fade-out on fire shots so chapter concat stays pop-free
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
