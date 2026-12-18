"""Build 48 kHz / 24-bit synchronized audio tracks from MW19 Assault Rifles (2528829149)
and Modern Wokefare Base (2459720887) using exact MDL 5004 event cycles + SWEP fire triggers."""
from library import *
from ingest import reader, script, AR_GMA, BASE_GMA
from io import BytesIO
from scipy.signal import resample_poly
from math import gcd
import soundfile as sf
import hashlib, re

SR = 48000
SOUND_DIR = OUT / 'Audio'
SOUND_DIR.mkdir(exist_ok=True)

get_ar, idx_ar = reader(AR_GMA)
get_base, idx_base = reader(BASE_GMA)

# Parse all sound.Add declarations from AR & Base GMAs (no Lua execution)
REG = {}
def register_from(get_fn, entries, tag):
    for p in sorted(entries):
        if p.startswith('lua/weapons/mg_base/modules/sounds/') and p.endswith('.lua'):
            src = script(get_fn(p))
            for blk in re.findall(r'sound\.Add\(\s*\{(.*?)\}\s*\)', src, flags=re.S):
                nm = re.search(r'name\s*=\s*"([^"]+)"', blk)
                if not nm:
                    continue
                paths = re.findall(r'"[\^*]?([^"\n]+\.(?:wav|ogg))"', blk, re.I)
                if paths:
                    REG[nm[1].lower()] = (tag, ['sound/' + x.lower().lstrip('/') for x in paths])

register_from(get_base, idx_base, 'BASE')
register_from(get_ar, idx_ar, 'AR')  # AR pack overrides base if duplicated

@lru_cache(maxsize=256)
def load_audio(pkg_tag, path):
    raw = get_ar(path) if pkg_tag == 'AR' else get_base(path)
    data, hz = sf.read(BytesIO(raw), dtype='float32', always_2d=True)
    if hz != SR:
        g = gcd(SR, hz)
        data = resample_poly(data, SR // g, hz // g, axis=0)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    elif data.shape[1] > 2:
        data = data[:, :2]
    return data.astype('float32'), hashlib.sha256(raw).hexdigest()

def resolve_sound(sound_name):
    info = REG.get(sound_name.lower())
    if not info:
        return None
    _, paths = info
    for p in paths:
        if p in idx_ar:
            return 'AR', p
        if p in idx_base:
            return 'BASE', p
    return None

def produce_clip_audio(r):
    name = r['name']
    length = r['duration']
    events = []
    unresolved = []

    def add_ev(sname, sec, kind, gain=1.0):
        hit = resolve_sound(sname)
        if not hit:
            unresolved.append(sname)
            return
        pkg_tag, fpath = hit
        _, sha = load_audio(pkg_tag, fpath)
        events.append(dict(
            name=sname,
            seconds=round(float(sec), 6),
            source=kind,
            package=pkg_tag,
            file=fpath,
            sha256=sha,
            gain=float(gain),
        ))

    # 1. Reload / Reload Empty use synced MW19 Foley timed to the exact millisecond of the
    #    R4 hybrid reloads (Stage 1 Project mag-flick eject + Stage 2 MW19 insert / bolt slap)!
    if name == 'reload':
        for t_sec, sname, g in [
            (0.050, 'weap_mike4_reload_lift_plr', 0.84),
            (0.450, 'weap_mike4_reload_empty_magout_plr', 0.90),
            (0.450, 'Viewmodel.Medium', 0.40),
            (0.860, 'MW_MagazineDrop.AR.Poly', 0.68),
            (1.035, 'weap_mike4_reload_magin_plr', 0.88),
            (1.035, 'Viewmodel.Small', 0.35),
            (1.200, 'weap_mike4_reload_magin_plr_02', 0.94),
            (1.420, 'weap_mike4_reload_end_plr', 0.86),
            (1.420, 'Viewmodel.Small', 0.35),
        ]:
            add_ev(sname, t_sec, 'HybridReload Sync', g)
    elif name == 'reload_empty':
        for t_sec, sname, g in [
            (0.040, 'weap_mike4_reload_empty_lift_plr', 0.84),
            (0.330, 'weap_mike4_reload_empty_magout_plr', 0.92),
            (0.330, 'Viewmodel.Medium', 0.42),
            (0.730, 'MW_MagazineDrop.AR.Poly', 0.72),
            (0.900, 'weap_mike4_reload_empty_magin_plr', 0.88),
            (0.900, 'Viewmodel.Small', 0.35),
            (1.067, 'weap_mike4_reload_empty_magin_plr_02', 0.94),
            (1.530, 'weap_mike4_reload_empty_chamber_plr', 0.95),
            (1.545, 'Viewmodel.Large', 0.42),
            (1.880, 'weap_mike4_reload_empty_end_plr', 0.86),
            (1.880, 'Viewmodel.Small', 0.35),
        ]:
            add_ev(sname, t_sec, 'HybridEmptyReload Sync', g)
    elif name == 'reload_drum':
        # Game_R6c MW19 heavy drum tactical reload (3.667s): slowed Stage 1 whip-toss (drop f29=0.483s) +
        # rebalanced Stage 2 interval (f60..f74) + Kilo433 hoist/bottom-slap (f152=2.532s), synced +-2ms!
        for t_sec, sname, g in [
            (0.050, 'wfoly_plr_ar_kilo433_reload_drum_01', 0.86),
            (0.420, 'wfoly_plr_ar_kilo433_reload_drum_empty_02', 0.95),
            (0.483, 'Viewmodel.Medium', 0.42),
            (0.940, 'MW_MagazineDrop.Drum', 0.82),
            (1.233, 'wfoly_plr_ar_kilo433_reload_drum_03', 0.88),
            (1.771, 'wfoly_plr_ar_kilo433_reload_drum_04', 0.90),
            (1.785, 'Viewmodel.Small', 0.34),
            (2.035, 'wfoly_plr_ar_kilo433_reload_drum_045', 0.82),
            (2.465, 'Viewmodel.Large', 0.48),
            (2.522, 'wfoly_plr_ar_kilo433_reload_drum_045', 0.99),
            (2.905, 'Viewmodel.Medium', 0.36),
            (2.955, 'wfoly_plr_ar_kilo433_reload_drum_06', 0.88),
        ]:
            add_ev(sname, t_sec, 'MW19 DrumReload Sync', g)
    elif name == 'reload_empty_drum':
        # Game_R6c MW19 heavy drum empty reload (4.717s): slowed Stage 1 whip-toss (drop f28=0.467s) +
        # rebalanced Stage 2 interval (f60..f80) + Kilo433 bottom-slap (f176=2.934s) + AR-15 bolt-slap (f211.4=3.523s)!
        for t_sec, sname, g in [
            (0.040, 'wfoly_plr_ar_kilo433_reload_drum_empty_01', 0.86),
            (0.405, 'wfoly_plr_ar_kilo433_reload_drum_empty_02', 0.96),
            (0.467, 'Viewmodel.Medium', 0.44),
            (0.925, 'MW_MagazineDrop.Drum', 0.84),
            (1.333, 'wfoly_plr_ar_kilo433_reload_drum_empty_03', 0.88),
            (1.996, 'wfoly_plr_ar_kilo433_reload_drum_empty_04', 0.90),
            (2.010, 'Viewmodel.Small', 0.34),
            (2.322, 'wfoly_plr_ar_kilo433_reload_drum_empty_045', 0.82),
            (2.865, 'Viewmodel.Large', 0.48),
            (2.924, 'wfoly_plr_ar_kilo433_reload_drum_empty_045', 0.99),
            (3.465, 'Viewmodel.Large', 0.48),
            (3.510, 'weap_mike4_reload_empty_chamber_plr', 0.99),
            (3.850, 'Viewmodel.Medium', 0.38),
            (3.895, 'wfoly_plr_ar_kilo433_reload_drum_06', 0.88),
        ]:
            add_ev(sname, t_sec, 'MW19 DrumEmptyReload Sync', g)
    else:
        # Standard MDL 5004 sound events scaled to exact clip duration
        seq = seqs[r['source']]
        for phase, kind, payload in seq['events']:
            if kind == 5004:
                sname = payload.split(' ')[0]
                g = 0.38 if sname.startswith('Viewmodel.') else 0.72 if sname.startswith('MW_MagazineDrop') else 0.88
                t_sec = phase * length + (0.36 if sname.startswith('MW_MagazineDrop') else 0.0)
                add_ev(sname, t_sec, 'MDL 5004', g)

    # 2. Fire / Fire_ADS / Fire_Last SWEP primary gunshot + trigger + disconnector + bolt lock
    if name in ('fire', 'fire_ads', 'fire_last'):
        add_ev('mw19.mike4.fire.first', 0.0, 'SWEP Trigger', 0.35)
        add_ev('mw19.mike4.fire', 0.015, 'SWEP Primary', 1.0)
        if name == 'fire_last':
            add_ev('mw19.mike4.fire.last', 0.030, 'SWEP LastMech', 0.85)
        add_ev('mw19.mike4.fire.disconnector', 0.140, 'SWEP Disconnector', 0.30)

    # Mix to 48 kHz stereo buffer
    tail_sec = 2.0 if events else 0.0
    pcm = np.zeros((max(int((length + tail_sec) * SR), 1024), 2), dtype='float32')
    for ev in events:
        y, _ = load_audio(ev['package'], ev['file'])
        start = max(0, round(ev['seconds'] * SR))
        n = min(len(y), len(pcm) - start)
        if n > 0:
            pcm[start:start + n] += y[:n] * ev['gain']

    peak = float(np.max(np.abs(pcm)))
    if peak > 1e-5:
        target_peak = 0.88 if name.startswith('fire') else 0.62
        gain = min(0.95, target_peak / peak)
        pcm *= gain
        nz = np.flatnonzero(np.max(np.abs(pcm), axis=1) > 1e-5)
        end_n = max(round(length * SR), int(nz[-1]) + 2400) if len(nz) else round(length * SR)
        pcm = pcm[:min(end_n, len(pcm))]
        # Gentle 10ms fade out at tail
        fade = min(480, len(pcm))
        pcm[-fade:] *= np.linspace(1.0, 0.0, fade)[:, None]
    else:
        gain = 1.0
        pcm = pcm[:max(1, round(length * SR))]

    sf.write(str(SOUND_DIR / f'{name}.wav'), pcm, SR, subtype='PCM_24')
    return dict(events=events, unresolved=sorted(set(unresolved)), gain=round(float(gain), 4), samples=len(pcm))

if __name__ == '__main__':
    rows = json.loads((OUT / 'Library.json').read_text(encoding='utf8'))['library']
    results = {r['name']: produce_clip_audio(r) for r in rows}
    (OUT / 'SoundEvents.json').write_text(json.dumps(dict(
        ar_package=str(AR_GMA),
        base_package=str(BASE_GMA),
        sample_rate=SR,
        clips=results,
    ), indent=2, ensure_ascii=False), encoding='utf8')
    total_ev = sum(len(v['events']) for v in results.values())
    miss = sorted(set(x for v in results.values() for x in v['unresolved']))
    print(f'AUDIO_DONE clips={len(results)} events={total_ev} unique_files={load_audio.cache_info().currsize} missing={miss}', flush=True)
