"""Synthesize 48 kHz / 24-bit synced stereo WAV audio tracks for all 47 M24 clips.
- Mechanical Foley & Bolt Action: 100% authentic COD MW2019 SP-R 208 (`remeo700` / `romeo700`) audio
  read directly in-place from Workshop GMA 3258297368, synced frame-accurately to `arc9_cod2019_mm_spr208.lua`
  EventTables (0 missing cues!).
- Gunfire A/B Audition:
  - `fire`, `fire_light`, `fire_ads`, `fire_ads_light`, `fire_last`: COD MW19 SP-R 208 `.300 Win` sniper shot
    (`weap_romeo700_fire_bang_plr_01.wav` + hammer/disconnector) + synced standard/light bolt rechamber!
  - `fire_sup`: COD MW19 SP-R 208 suppressed shot (`weap_romeo700_sup_bang_plr_01.wav`) + synced bolt rechamber!
  - `fire_project_snd`: Current FPSGAME `S_M24_Fire.wav` + MW19 SP-R 208 bolt rechamber for direct A/B audition!"""
from pathlib import Path
import sys
import json
import subprocess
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
PROJ_M24_FIRE = PRJ / 'SourceAssets/M24FireAudio20261104/S_M24_Fire.wav'

sys.path.insert(0, str(TOOL))
import ingest

SRC = json.loads((WORK / 'source.json').read_text(encoding='utf8'))
_, _ENT_MAIN, _BASE_MAIN = ingest.gma_index(ingest.GMA_MAIN)
_, _ENT_SH, _BASE_SH = ingest.gma_index(ingest.GMA_SHARED)
_PCM_CACHE = {}

PSPR = 'sound/weapons/cod2019/spr208/'
PMELEE = 'sound/weapons/cod2019/melee/default/'
PDROP = 'sound/weapons/cod2019/shared/magazine_drops/'
PSWITCH = 'sound/switchsights/'


def _decode_bytes_to_48k_stereo(raw_bytes):
    cmd = [
        FF, '-loglevel', 'error', '-i', 'pipe:0',
        '-f', 'f32le', '-acodec', 'pcm_f32le', '-ac', '2', '-ar', str(SR), 'pipe:1',
    ]
    res = subprocess.run(cmd, input=raw_bytes, capture_output=True, check=True)
    return np.frombuffer(res.stdout, dtype='<f4').reshape(-1, 2).copy()


def load_pcm(pkg, path_in_pkg):
    cache_key = (pkg, path_in_pkg)
    if cache_key not in _PCM_CACHE:
        if pkg == 'PROJECT':
            raw = Path(path_in_pkg).read_bytes()
        elif pkg == 'main':
            raw = ingest.read_member(ingest.GMA_MAIN, _ENT_MAIN, _BASE_MAIN, path_in_pkg.lower())
        elif pkg == 'shared':
            raw = ingest.read_member(ingest.GMA_SHARED, _ENT_SH, _BASE_SH, path_in_pkg.lower())
        else:
            raise ValueError(f'Unknown audio pkg: {pkg} ({path_in_pkg})')
        data = _decode_bytes_to_48k_stereo(raw)
        pk = float(np.max(np.abs(data))) if len(data) else 0.0
        if pk > 0.98:
            data *= (0.95 / pk)
        _PCM_CACHE[cache_key] = data
    return _PCM_CACHE[cache_key]


def _lua_events(lua_key, gain=0.90, time_offset=0.0, vol_floor=0.72):
    la = SRC['lua_anims'].get(lua_key, {})
    out = []
    for ev in la.get('events', []):
        pkg = ev.get('source_gma', 'missing')
        fp = ev.get('file')
        if pkg in ('main', 'shared') and fp:
            # ARC9 `cycle` specifies `v = 0.4` because ARC9 plays louder channel; keep crisp audible level >= vol_floor!
            v_ev = max(float(ev.get('vol', 1.0)), vol_floor)
            out.append((float(ev['time']) + float(time_offset), pkg, fp, gain * v_ev))
        else:
            raise KeyError(f'Unresolved sound in {lua_key}: {ev}')
    return out


def build_events_for_clip(key, cycle_offset=0.0):
    if key == 'draw_first':
        return _lua_events('ready', 0.92)
    if key == 'draw':
        return _lua_events('draw', 0.88)
    if key == 'holster':
        return _lua_events('holster', 0.88)
    if key == 'ads_in':
        return [(0.000, 'main', PSPR + 'wfoly_sn_remeo700_ads_up.ogg', 0.82)]
    if key == 'ads_out':
        return [(0.000, 'main', PSPR + 'wfoly_sn_remeo700_ads_down.ogg', 0.82)]
    if key == 'dryfire':
        return [
            (0.020, 'main', PSPR + 'wfoly_sn_remeo700_hammer_plr_01.ogg', 0.92),
            (0.065, 'main', PSPR + 'wfoly_sn_remeo700_disconnector_plr_01.ogg', 0.65),
        ]
    if key == 'cycle':
        return _lua_events('cycle', 0.94, time_offset=0.0, vol_floor=0.88)
    if key == 'cycle_light':
        return _lua_events('cycle_light', 0.94, time_offset=0.0, vol_floor=0.88)
    if key in ('fire', 'fire_ads', 'fire_light', 'fire_ads_light', 'fire_last'):
        g_main = 0.92 if 'ads' not in key else 0.88
        evts = [
            (0.000, 'main', PSPR + 'weap_romeo700_fire_bang_plr_01.wav', g_main),
            (0.000, 'main', PSPR + 'wfoly_sn_remeo700_hammer_plr_01.ogg', 0.40),
            (0.040, 'main', PSPR + 'wfoly_sn_remeo700_disconnector_plr_01.ogg', 0.35),
        ]
        if key != 'fire_last':
            ck_lua = 'cycle_light' if 'light' in key else 'cycle'
            evts.extend(_lua_events(ck_lua, 0.92, time_offset=cycle_offset, vol_floor=0.88))
        return evts
    if key == 'fire_sup':
        evts = [
            (0.000, 'main', PSPR + 'weap_romeo700_sup_bang_plr_01.wav', 0.92),
            (0.035, 'main', PSPR + 'wfoly_sn_remeo700_disconnector_plr_01.ogg', 0.45),
        ]
        evts.extend(_lua_events('cycle', 0.92, time_offset=cycle_offset, vol_floor=0.88))
        return evts
    if key == 'fire_project_snd':
        evts = [(0.000, 'PROJECT', str(PROJ_M24_FIRE), 0.94)]
        evts.extend(_lua_events('cycle', 0.92, time_offset=cycle_offset, vol_floor=0.88))
        return evts
    if key in ('reload', 'reload_empty', 'reload_fast', 'reload_fast_empty',
               'reload_xmag', 'reload_xmag_empty', 'reload_xmag_fast', 'reload_xmag_fast_empty'):
        evts = _lua_events(key, 0.92)
        if 'fast' in key:
            t_drop = 0.90 if 'xmag' not in key else 0.95
            evts.append((t_drop, 'main', PDROP + 'iw8_phys_mag_drop_ak_metal_concrete_01.ogg', 0.52))
        elif 'empty' in key:
            evts.append((1.48, 'main', PDROP + 'iw8_phys_mag_drop_ak_metal_concrete_02.ogg', 0.50))
        return evts
    if key in ('inspect', 'inspect_xmag'):
        return _lua_events(key, 0.90)
    if key == 'hybrid_on':
        return [
            (0.000, 'main', PSWITCH + 'switch1.ogg', 0.78),
            (0.167, 'main', PSWITCH + 'wpfoly_hybrid_toggle_on.ogg', 0.92),
        ]
    if key == 'hybrid_off':
        return [
            (0.000, 'main', PSWITCH + 'switch2.ogg', 0.78),
            (0.167, 'main', PSWITCH + 'wpfoly_hybrid_toggle_off.ogg', 0.92),
        ]
    if key == 'bipod_in':
        return [(0.050, 'main', PSPR + 'wfoly_sn_remeo700_drop.ogg', 0.76)]
    if key == 'bipod_out':
        return [(0.050, 'main', PSPR + 'wfoly_sn_remeo700_raise.ogg', 0.76)]
    if key in ('melee', 'melee2'):
        sw = 'melee_swing_01.ogg' if key == 'melee' else 'melee_swing_02.ogg'
        return [
            (0.060, 'main', PMELEE + sw, 0.88),
            (0.750, 'main', PSPR + 'wfoly_sn_remeo700_raise.ogg', 0.60),
        ]
    if key in ('melee_hit', 'melee2_hit', 'melee3_hit', 'melee_modstock_hit', 'melee2_modstock_hit'):
        if '3' in key:
            sw, ht, t_imp = 'melee_swing_03.ogg', 'melee_character_gun_med_steel_plr_03.ogg', 0.300
        elif '2' in key:
            sw, ht, t_imp = 'melee_swing_02.ogg', 'melee_character_gun_med_steel_plr_02.ogg', 0.267
        else:
            sw, ht, t_imp = 'melee_swing_01.ogg', 'melee_character_gun_med_steel_plr_01.ogg', 0.233
        return [
            (0.060, 'main', PMELEE + sw, 0.84),
            (t_imp, 'main', PMELEE + ht, 0.96),
            (0.860, 'main', PSPR + 'wfoly_sn_remeo700_raise.ogg', 0.62),
        ]
    return []


def main():
    lib = json.loads((OUT / 'Library.json').read_text(encoding='utf8'))
    manifest = []
    for r in lib['library']:
        key = r['name']
        dur = float(r['preview_duration'])
        coff = float(r.get('cycle_offset', 0.0))
        evts = build_events_for_clip(key, cycle_offset=coff)
        tail_pad = 1.15 if key == 'fire_last' else (0.55 if key.startswith('fire') else 0.28)
        n_samp = max(1, round((dur + tail_pad) * SR))
        mix = np.zeros((n_samp, 2), dtype='float32')
        ev_log = []
        for t_ev, pkg, fp, gain in evts:
            pcm = load_pcm(pkg, fp)
            start = max(0, round(t_ev * SR))
            avail = min(len(pcm), n_samp - start)
            if avail > 0:
                mix[start:start + avail] += pcm[:avail] * float(gain)
            ev_log.append(dict(time=round(t_ev, 4), package=pkg, source=fp, gain=round(gain, 3)))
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
