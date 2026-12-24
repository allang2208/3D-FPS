"""Synthesize 48 kHz / 24-bit synced stereo WAV audio tracks for all 33 SVCh clips.
- Mechanical Foley: 100% authentic MW2019 FN SCAR 17 (`mg_scharlie`) audio read directly in-place
  from Workshop GMA 2528829149 (AR) + 2459720887 (BASE), synced frame-accurately to `animations.lua`
  EventTables with 100% alias resolution (0 missing cues!).
- Gunfire A/B Audition:
  - `fire`, `fire_ads`, `fire_last`: COD MW19 SCAR-17 7.62 gunshot (`weap_scharlie_fire_plr_01.wav`
    + `weap_scharlie_fire_first_plr_01.ogg` + `weap_scharlie_disconnector_plr_01.ogg`).
  - `fire_sup`: COD MW19 SCAR-17 suppressed (`weap_scharlie_sup_plr_01.ogg` + disconnector).
  - `fire_project_snd`: Current FPSGAME `S_SVCH_Fire_01.wav` for direct A/B audition comparison."""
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
PROJ_SVCH_FIRE = PRJ / 'SourceAssets/SVCHReplacement20261018/AudioRealCC0_20261126/FinalMasters/S_SVCH_Fire_01.wav'

sys.path.insert(0, str(TOOL))
import ingest

SRC = json.loads((WORK / 'source.json').read_text(encoding='utf8'))
_, _ENT_AR, _BASE_AR = ingest.gma_index(ingest.AR_GMA)
_, _ENT_BASE, _BASE_BASE = ingest.gma_index(ingest.BASE_GMA)
_PCM_CACHE = {}

PSCAR = 'sound/viper/weapons/scharlie/'
PBASE_MELEE = 'sound/viper/shared/melee/'
PBASE_DROP = 'sound/viper/shared/magazine_drops/'

# Direct exact overrides for aliases whose Lua name differs slightly from sound.Add table
ALIAS_FALLBACK = {
    'wfoly_plr_ar_scharlie_raise':                ('AR', PSCAR + 'wfoly_ar_scharlie_raise_movment.ogg'),
    'wfoly_plr_ar_scharlie_down':                 ('AR', PSCAR + 'wfoly_ar_scharlie_drop_mvmnt.ogg'),
    'wfoly_plr_ar_scharlie_ads_up':               ('AR', PSCAR + 'wfoly_ar_scharlie_ads_up.ogg'),
    'wfoly_plr_ar_scharlie_ads_down':             ('AR', PSCAR + 'wfoly_ar_scharlie_ads_down.ogg'),
    'wfoly_plr_ar_scharlie_reload_empty_fast02':  ('AR', PSCAR + 'wfoly_ar_scharlie_reload_fast_empty_magout.ogg'),
}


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
            data = _decode_bytes_to_48k_stereo(raw)
        elif pkg == 'AR':
            raw = ingest.read_member(ingest.AR_GMA, _ENT_AR, _BASE_AR, path_in_pkg.lower())
            data = _decode_bytes_to_48k_stereo(raw)
        elif pkg == 'BASE':
            raw = ingest.read_member(ingest.BASE_GMA, _ENT_BASE, _BASE_BASE, path_in_pkg.lower())
            data = _decode_bytes_to_48k_stereo(raw)
        else:
            raise ValueError(f'Unknown audio pkg: {pkg} ({path_in_pkg})')
        pk = float(np.max(np.abs(data))) if len(data) else 0.0
        if pk > 0.98:
            data *= (0.95 / pk)
        _PCM_CACHE[cache_key] = data
    return _PCM_CACHE[cache_key]


def _lua_events(lua_key, gain=0.90, is_dmr=False):
    la = SRC['lua_anims'].get(lua_key, {})
    out = []
    for ev in la.get('events', []):
        pkg = ev.get('package', 'missing')
        fp = ev.get('file')
        al = ev.get('alias', '').lower()
        if pkg in ('AR', 'BASE') and fp:
            out.append((float(ev['time']), pkg, fp, gain))
        elif al in ALIAS_FALLBACK:
            fb_pkg, fb_fp = ALIAS_FALLBACK[al]
            if is_dmr and 'reload_fast_empty_magout' in fb_fp:
                fb_fp = PSCAR + 'wfoly_ar_scharlie_reload_fast_empty_dmr_magout.ogg'
            out.append((float(ev['time']), fb_pkg, fb_fp, gain))
        else:
            raise KeyError(f'Unresolved sound alias in {lua_key}: {ev}')
    return out


def build_events_for_clip(key):
    if key == 'draw_first':
        return _lua_events('Equip', 0.92)
    if key == 'draw':
        return _lua_events('Draw', 0.88)
    if key == 'holster':
        return _lua_events('Holster', 0.88)
    if key == 'ads_in':
        return [(0.000, 'AR', PSCAR + 'wfoly_ar_scharlie_ads_up.ogg', 0.80)]
    if key == 'ads_out':
        return [(0.000, 'AR', PSCAR + 'wfoly_ar_scharlie_ads_down.ogg', 0.80)]
    if key in ('fire', 'fire_ads', 'fire_last'):
        g_main = 0.92 if key != 'fire_ads' else 0.88
        evts = [
            (0.000, 'AR', PSCAR + 'weap_scharlie_fire_plr_01.wav', g_main),
            (0.000, 'AR', PSCAR + 'weap_scharlie_fire_first_plr_01.ogg', 0.48),
            (0.035, 'AR', PSCAR + 'weap_scharlie_disconnector_plr_01.ogg', 0.35),
        ]
        return evts
    if key == 'fire_sup':
        return [
            (0.000, 'AR', PSCAR + 'weap_scharlie_sup_plr_01.ogg', 0.92),
            (0.035, 'AR', PSCAR + 'weap_scharlie_disconnector_plr_01.ogg', 0.42),
        ]
    if key == 'fire_project_snd':
        return [(0.000, 'PROJECT', str(PROJ_SVCH_FIRE), 0.95)]
    if key == 'reload':
        return _lua_events('Reload_DMR', 0.92, is_dmr=True)
    if key == 'reload_empty':
        evts = _lua_events('Reload_Empty_DMR', 0.92, is_dmr=True)
        evts.append((1.05, 'BASE', PBASE_DROP + 'iw8_phys_mag_drop_ar_poly_concrete_01.ogg', 0.55))
        return evts
    if key == 'reload_fast':
        evts = _lua_events('Reload_DMR_Fast', 0.92, is_dmr=True)
        evts.append((0.75, 'BASE', PBASE_DROP + 'iw8_phys_mag_drop_ar_poly_concrete_01.ogg', 0.50))
        return evts
    if key == 'reload_fast_empty':
        evts = _lua_events('Reload_Empty_DMR_Fast', 0.92, is_dmr=True)
        evts.append((0.72, 'BASE', PBASE_DROP + 'iw8_phys_mag_drop_ar_poly_concrete_01.ogg', 0.55))
        return evts
    if key == 'reload_xmag':
        return _lua_events('Reload', 0.92, is_dmr=False)
    if key == 'reload_xmag_empty':
        evts = _lua_events('Reload_Empty', 0.92, is_dmr=False)
        evts.append((1.05, 'BASE', PBASE_DROP + 'iw8_phys_mag_drop_ar_poly_concrete_01.ogg', 0.55))
        return evts
    if key == 'reload_xmag_fast':
        evts = _lua_events('Reload_Fast', 0.92, is_dmr=False)
        evts.append((0.75, 'BASE', PBASE_DROP + 'iw8_phys_mag_drop_ar_poly_concrete_01.ogg', 0.50))
        return evts
    if key == 'reload_xmag_fast_empty':
        evts = _lua_events('Reload_Empty_Fast', 0.92, is_dmr=False)
        evts.append((0.72, 'BASE', PBASE_DROP + 'iw8_phys_mag_drop_ar_poly_concrete_01.ogg', 0.55))
        return evts
    if key == 'inspect':
        return _lua_events('Inspect', 0.90)
    if key in ('melee', 'melee2', 'melee_modstock', 'melee2_modstock'):
        sfx = 'melee_attack_gun_lrg_plr_01.wav' if '2' not in key else 'melee_attack_gun_lrg_plr_02.wav'
        return [
            (0.060, 'BASE', PBASE_MELEE + sfx, 0.88),
            (0.680, 'AR', PSCAR + 'wfoly_ar_scharlie_drop_mvmnt.ogg', 0.65),
        ]
    if key in ('melee_hit', 'melee2_hit', 'melee_modstock_hit', 'melee2_modstock_hit'):
        sw = 'melee_attack_gun_lrg_plr_01.wav' if '2' not in key else 'melee_attack_gun_lrg_plr_02.wav'
        ht = 'melee_character_gun_lrg_steel_plr_01.wav' if '2' not in key else 'melee_character_gun_lrg_steel_plr_02.wav'
        return [
            (0.060, 'BASE', PBASE_MELEE + sw, 0.85),
            (0.210, 'BASE', PBASE_MELEE + ht, 0.95),
            (0.720, 'AR', PSCAR + 'wfoly_ar_scharlie_drop_mvmnt.ogg', 0.65),
        ]
    return []


def main():
    lib = json.loads((OUT / 'Library.json').read_text(encoding='utf8'))
    manifest = []
    for r in lib['library']:
        key = r['name']
        dur = float(r['preview_duration'])
        evts = build_events_for_clip(key)
        tail_pad = 1.45 if key in ('fire', 'fire_sup', 'fire_last') else (0.55 if key.startswith('fire') else 0.28)
        n_samp = max(1, round((dur + tail_pad) * SR))
        mix = np.zeros((n_samp, 2), dtype='float32')
        ev_log = []
        for t_ev, pkg, fp, gain in evts:
            pcm = load_pcm(pkg, fp)
            start = max(0, round(t_ev * SR))
            avail = min(len(pcm), n_samp - start)
            if avail > 0:
                mix[start:start + avail] += pcm[:avail] * float(gain)
            ev_log.append(dict(time=round(t_ev, 4), package=pkg, source=fp, gain=gain))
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
