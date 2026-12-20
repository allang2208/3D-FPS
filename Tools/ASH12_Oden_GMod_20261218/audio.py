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

    seq=seqs[r['source']]
    if name.startswith("fire") and not name.startswith("firemode"):
        add_ev('mw19.asierra12.fire',0.,'SWEP',0.86)
    # MDL 5004 timing follows the native playback rate. One sound per
    # physical cue: do not stack a second Lua alias over the same Foley.
    for u,kind,alias in seq['events']:
        if kind==5004:
            if 'magazinedrop' in alias.lower() and any('magazinedrop' in a.lower() for events_lua in seq['cues'].values() for t,a in events_lua):
                continue
            add_ev(alias.split(' ')[0],u*length,'MDL 5004',0.40 if alias.startswith('Viewmodel') else 0.72)
    for binding,ls in seq['cues'].items():
        for t,alias in ls:
            if 'magazinedrop' in alias.lower() and not any('magazinedrop' in e['name'].lower() for e in events):
                add_ev(alias,float(t),'SWEP',0.48)
    samples=round(length*SR)
    mix=np.zeros((samples,2),dtype='f')
    for e in events:
        data,_=load_audio(e['package'],e['file'])
        i=round(e['seconds']*SR)
        n=min(len(data),samples-i)
        if n>0:mix[i:i+n]+=data[:n]*e['gain']
    peak=np.abs(mix).max()
    if peak>.85:mix*=.85/peak
    mix[-720:]*=np.linspace(1.,0.,720)[:,None]
    if events:sf.write(SOUND_DIR/(name+'.wav'),mix,SR,subtype='PCM_24')
    return dict(name=name,duration=length,events=events,missing=unresolved)
if __name__=='__main__':
    plan=json.loads((OUT/'OT'/'Library.json').read_text(encoding='utf8'))['library']
    data=[produce_clip_audio(r) for r in plan]
    (SOUND_DIR/'Events.json').write_text(json.dumps(data,indent=2),encoding='utf8')
    print('Sources',len(REG),'events',sum(len(x['events']) for x in data),'unresolved',sorted(set(k for x in data for k in x['missing'])))
