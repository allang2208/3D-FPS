"""Decode the user's local MW19 Assault Rifles GMA (2528829149) for mg_asierra12 (Oden) in place.
No Lua evaluation, mounting, or archive extraction."""
from pathlib import Path
import os, sys, struct, re, runpy, json
import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
PRJ = HERE.parents[1]
JOB = PRJ / 'Work' / HERE.name
JOB.mkdir(parents=True, exist_ok=True)

AR_GMA = Path(os.environ.get('FPS_GMOD_MW19_AR',
              'E:/SteamLibrary/steamapps/workshop/content/4000/2528829149/gmpublisher.gma'))
BASE_GMA = Path(os.environ.get('FPS_GMOD_MW_BASE',
                'E:/SteamLibrary/steamapps/workshop/content/4000/2459720887/gmpublisher.gma'))
CATALOG_PATH = PRJ / 'Work/GModStudy/Bullpup_ASH12_20261218/2528829149/oden/study.json'

GMOD_TOOLS = HERE.parent / 'GModMotion'
sys.path.insert(0, str(GMOD_TOOLS))
from inventory import index, script

def reader(arc=AR_GMA):
    with arc.open('rb') as f:
        meta, entries, begin = index(f)
    def get(name):
        offset, size, _ = entries[name.lower()]
        with arc.open('rb') as f:
            f.seek(begin + offset)
            return f.read(size)
    return get, entries

def decode():
    if not CATALOG_PATH.exists():
        import subprocess
        subprocess.run([sys.executable,'-B',str(GMOD_TOOLS/'study.py'),'--gma',str(AR_GMA),
                        '--class-id','mg_asierra12','--out',str(CATALOG_PATH.parent)],check=True)
    catalog = json.loads(CATALOG_PATH.read_text(encoding='utf8'))
    p = GMOD_TOOLS / 'study.py'
    sys.argv = [str(p), '--gma', str(AR_GMA), '--class-id', 'mg_asierra12', '--sequence', 'idle', '--out', str(JOB / 'neutral')]
    m = runpy.run_path(str(p))
    if m['meta']['model_sha256'] != catalog['model_sha256']:
        raise ValueError('v_asierra12.mdl SHA-256 mismatch against catalog')
    I, H, R = m['I'], m['H'], m['read']
    raw = m['b']
    names = [s.lower() for s in m['names']]
    nb = len(names)
    folder = JOB / 'native'
    folder.mkdir(exist_ok=True)
    get, entries = reader(AR_GMA)
    lua = script(get(catalog['config']))

    cues = {}
    for k, block in re.findall(r'(?ms)^\s*\["([^"]+)"\]\s*=\s*\{(.*?)(?=^\s*\["|\Z)', lua):
        cues[k] = []
        for event in re.split(r'\bTime\s*=\s*',block)[1:]:
            t = re.match(r'([\d./ ]+),',event)
            sound = re.search(r'Do(?:Spatial)?Sound\(Sound\("([^"]+)"',event)
            if t and sound:
                cues[k].append([t[1], sound[1]])

    js = dict(
        package=str(AR_GMA),
        base_package=str(BASE_GMA),
        class_id='mg_asierra12',
        names=names,
        parents=m['parents'],
        sequences={},
        actions=catalog['actions'],
        source=catalog['model'],
        sha256=catalog['model_sha256'],
        lua_sha256=catalog['lua_sha256'],
    )

    saved_recs = set()
    for row in catalog['sequences']:
        k = row['name']
        q = m['seq'][k]
        weights = np.frombuffer(raw, '<f4', nb, q + I(q + 156)).copy()
        L = []
        for j, layer in enumerate(row['layers']):
            o = q + I(q + 152) + 24 * j
            L.append(dict(**layer, window=list(R('4f', o + 8))))
        records = []
        for r in row['records']:
            ix = r['record']
            if ix not in saved_recs:
                frames, rot = [], []
                def collect(x, y):
                    frames.append(x)
                    rot.append(y)
                m['aggregate'](I(184) + 100 * ix, observe_local=collect)
                Q = Rotation.from_matrix(np.array(rot).reshape(-1, 3, 3)).as_quat().reshape(len(rot), nb, 4)
                Q[1:] *= np.cumprod(np.where((Q[1:] * Q[:-1]).sum(-1) < 0, -1., 1.), axis=0)[:, :, None]
                np.savez(folder / f'{ix}.npz', p=np.array(frames, 'f'), q=Q.astype('f'), weight=weights)
                saved_recs.add(ix)
            records.append({v: r[v] for v in ('record', 'active', 'samples', 'fps', 'span', 'additive')})
        events = []
        for j in range(I(q + 24)):
            off = q + I(q + 28) + 80 * j
            ev = raw[off + 12:off + 76].split(b'\0')[0].decode('utf8', 'replace')
            events.append([float(R('f', off)[0]), int(I(off + 4)), ev])
        js['sequences'][k] = dict(
            parameters=row['parameters'],
            flags=int(I(q + 12)),
            layers=L,
            records=records,
            events=events,
            aliases=row['aliases'],
            cues={n: cues.get(n, []) for n in row['aliases']},
            weight_nonzero=int((weights > 0).sum()),
        )
        print(f'DECODED {k:28s} flags={I(q+12):3d} recs={[r["record"] for r in records]} ev={len(events)}', flush=True)

    (JOB / 'source.json').write_text(json.dumps(js, indent=2, ensure_ascii=False), encoding='utf8')
    print(f'INGEST_DONE sequences={len(js["sequences"])} unique_records={len(saved_recs)} bones={nb}', flush=True)
    wpn_bones = [(i, n, names[m['parents'][i]] if m['parents'][i] >= 0 else None)
                 for i, n in enumerate(names)
                 if not any(t in n for t in ('finger', 'thumb', 'wrist', 'elbow', 'shoulder', 'clavicle', 'arm', 'twist', 'sleeve', 'bullet', 'shell', 'brass', 'link'))]
    print('WEAPON_AND_CAM_BONES:')
    for row in wpn_bones:
        print(' ', row)

if __name__ == '__main__':
    decode()
