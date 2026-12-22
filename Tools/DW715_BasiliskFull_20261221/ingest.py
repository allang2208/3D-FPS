"""Decode all non-reload MW2022 Basilisk (v_swhiskey.mdl v48) sequences from local GMA 3529260905."""
from pathlib import Path
import sys, re, runpy, json, shutil
import numpy as np
from scipy.spatial.transform import Rotation

from paths_full import tool, project, job, r1_tool, r1_job, gma_pistols

job.mkdir(exist_ok=True, parents=True)
sys.path.insert(0, str(project / 'Tools' / 'GModMotion'))
from inventory import index, script

SELECTION = [
    # Preserved R1 reference clips (needed for transition chains & exact parity)
    'idle', 'holster', 'draw', 'draw_first', 'fire_pre',
    'melee_miss_01', 'melee_miss_02', 'melee_miss_03',
    'melee_hit_01', 'melee_hit_02', 'melee_hit_03',
    # New R2 full single-wield clips (excluding reloads, preserving existing reloads!)
    'a_idle_active', 'aim_offset', 'ads_in', 'ads_out',
    'fire', 'fire_last', 'empty_offset',
    'inspect', 'inspect_empty',
    'walk_loop', 'jog_offset', 'jog_loop', 'a_jog_to_walk', 'jog_out',
    'a_walk_to_sprint', 'sprint_in', 'sprint_offset', 'sprint_loop', 'a_sprint_to_walk', 'sprint_out',
    'a_walk_to_super_sprint', 'super_sprint_in', 'super_sprint_offset', 'super_sprint_loop',
    'a_super_sprint_to_walk', 'super_sprint_out',
    'a_jumpdelta', 'jump', 'freefall_loop', 'a_landdelta', 'jump_land',
]


def reader():
    with gma_pistols.open('rb') as f:
        meta, entries, begin = index(f)

    def get(name):
        offset, size, _ = entries[name.lower()]
        with gma_pistols.open('rb') as f:
            f.seek(begin + offset)
            return f.read(size)

    return get, entries


def decode():
    p = r1_tool / 'studio48.py'
    arg = ['--gma', str(gma_pistols), '--class-id', 'mg_iw9_swhiskey', '--mdl', 'models/zeron/v_swhiskey.mdl']
    sys.argv = [str(p)] + arg + [v for k in SELECTION for v in ['--sequence', k]] + ['--out', str(job / 'study')]
    runpy.run_path(str(p))
    catalog = json.loads((job / 'study/study.json').read_text(encoding='utf8'))

    sys.argv = [str(p)] + arg + ['--sequence', 'idle', '--out', str(job / 'neutral')]
    m = runpy.run_path(str(p))
    if m['meta']['model_sha256'] != catalog['model_sha256']:
        raise ValueError('MDL changed')

    I, H, R = m['I'], m['H'], m['read']
    raw = m['b']
    names = [s.lower() for s in m['names']]
    nb = len(names)
    folder = job / 'native'
    folder.mkdir(exist_ok=True)

    get, entries = reader()
    lua = script(get(catalog['config']))
    cues = {}
    js = dict(
        names=names,
        parents=m['parents'],
        sequences={},
        actions=catalog['actions'],
        source=catalog['model'],
        sha256=catalog['model_sha256'],
    )
    for k, block in re.findall(r'(?ms)^\s*\["([^"]+)"\]\s*=\s*\{(.*?)(?=^\s*\["|\Z)', lua):
        cues[k] = [list(t) for t in re.findall(r'Time\s*=\s*([\d./ ]+),.{0,150}?DoSound\(Sound\("([^"]+)"', block, re.S)]

    seen_recs = set()
    for row in catalog['sequences']:
        k = row['name']
        if k not in SELECTION:
            continue
        q = m['seq'][k]
        weights = np.frombuffer(raw, '<f4', nb, q + I(q + 156)).copy()
        L = []
        for j, layer in enumerate(row['layers']):
            o = q + I(q + 152) + 24 * j
            L.append(dict(**layer, window=list(R('4f', o + 8))))
        records = []
        for r in row['records']:
            ix = r['record']
            if ix not in seen_recs:
                frames = []
                rot = []

                def collect(x, y):
                    frames.append(x)
                    rot.append(y)

                m['aggregate'](I(184) + 100 * ix, observe_local=collect)
                Q = Rotation.from_matrix(np.array(rot).reshape(-1, 3, 3)).as_quat().reshape(len(rot), nb, 4)
                if len(Q) > 1:
                    Q[1:] *= np.cumprod(np.where((Q[1:] * Q[:-1]).sum(-1) < 0, -1., 1.), axis=0)[:, :, None]
                np.savez(folder / f'{ix}.npz', p=np.array(frames, 'f'), q=Q.astype('f'), weight=weights)
                seen_recs.add(ix)
            records.append({v: r[v] for v in ('record', 'active', 'samples', 'fps', 'span', 'additive')})
        events = []
        for j in range(I(q + 24)):
            off = q + I(q + 28) + 80 * j
            ev = raw[off + 12:off + 76].split(b'\0')[0].decode('utf8', 'replace')
            events.append([R('f', off)[0], I(off + 4), ev])
        js['sequences'][k] = dict(
            parameters=row['parameters'],
            flags=I(q + 12),
            layers=L,
            records=records,
            events=events,
            aliases=row['aliases'],
            cues={n: cues.get(n, []) for n in row['aliases']},
            weight_file=records[0]['record'] if records else -1,
        )
        # Also save per-sequence weight vector cleanly so sequences sharing a record don't overwrite weights!
        np.save(folder / f'w_{k}.npy', weights.astype('f'))
        print(f'{k:26s} flags={I(q+12):4d} recs={[r["record"] for r in records]} ev={len(events)}', flush=True)

    (job / 'source.json').write_text(json.dumps(js, indent=2), encoding='utf8')

    # Reuse exact DW715 target/surface/parts from R1 if present (identical source .blend!)
    for fname in ('target.npz', 'surface.npz', 'parts.json'):
        src_f = r1_job / fname
        dst_f = job / fname
        if src_f.exists() and not dst_f.exists():
            shutil.copy2(src_f, dst_f)
            print(f'COPIED_TARGET {fname}', flush=True)
    print(f'INGEST_DONE seqs={len(js["sequences"])} records={len(seen_recs)}', flush=True)


if __name__ == '__main__':
    decode()
