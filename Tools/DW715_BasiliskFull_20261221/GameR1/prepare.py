"""Prepare 20 new BasiliskFullR1 animations, 48 kHz audio waves, curves.json, and isolated UE 5.8 stage."""
from pathlib import Path
import hashlib
import io
import json
import math
import os
import re
import shutil
import sys
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

tool = Path(__file__).resolve().parent
project = tool.parents[2]
work = project / 'Work' / tool.parent.name / tool.name
production = Path(os.getenv('FPS_ART_PRODUCTION', 'F:/FPSGAMEData/ArtProduction'))
art = production / 'SourceAssets' / 'Weapons' / tool.parent.name
src_r1 = art / 'R1'
batch = production / tool.parent.name / tool.name
stage = batch / 'Stage' / 'Content'
gma = Path(os.getenv('FPS_GMOD_PISTOLS', 'E:/SteamLibrary/steamapps/workshop/content/4000/3529260905/gmpublisher.gma'))


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    sys.path.insert(0, str(tool.parent))
    from ingest import index
    work.mkdir(exist_ok=True, parents=True)
    dst_audio = art / tool.name / 'Audio'
    dst_audio.mkdir(exist_ok=True, parents=True)

    with gma.open('rb') as f:
        _, items, base = index(f)

    def get_gma(member):
        offset, size, _ = items[member.lower()]
        with gma.open('rb') as f:
            f.seek(base + offset)
            return f.read(size)

    # 1. Clean 48 kHz / 24-bit stereo WAVs: ADS up/down rattles + full event-aligned inspect & inspect_empty
    rows = {}
    for key, member in [
        ('AdsUp', 'sound/zeron/swhiskey/reloads/p26_pi_swhiskey_raise_quick_rattle.ogg'),
        ('AdsDown', 'sound/zeron/swhiskey/reloads/p26_pi_swhiskey_drop_quick_rattle.ogg'),
    ]:
        b = get_gma(member)
        y, hz = sf.read(io.BytesIO(b), dtype='float64', always_2d=True)
        if y.shape[1] == 1:
            y = np.repeat(y, 2, axis=1)
        if hz != 48000:
            d = math.gcd(48000, hz)
            y = resample_poly(y, 48000 // d, hz // d, axis=0)
        n_in = min(48, len(y) // 4)
        if n_in > 0:
            y[:n_in] *= np.linspace(0.0, 1.0, n_in)[:, None]
        n_out = min(480, len(y) // 4)
        if n_out > 0:
            y[-n_out:] *= np.linspace(1.0, 0.0, n_out)[:, None]
        gain = min(1.0, 0.72 / max(1e-4, float(np.abs(y).max())))
        target = dst_audio / f'S_DW715_{key}.wav'
        sf.write(target, y * gain, 48000, subtype='PCM_24')
        rows[key] = dict(file=target.name, source=member, source_sha256=hashlib.sha256(b).hexdigest(), gain=round(gain, 4), sha256=digest(target))

    for key, src_name in [('Inspect', 'inspect.wav'), ('InspectEmpty', 'inspect_empty.wav')]:
        src_wav = src_r1 / 'Audio' / src_name
        target = dst_audio / f'S_DW715_{key}.wav'
        shutil.copy2(src_wav, target)
        rows[key] = dict(file=target.name, source=str(src_wav), sha256=digest(target))

    (dst_audio / 'source.json').write_text(json.dumps(dict(workshop=3529260905, clips=rows), indent=2), encoding='utf8')

    # 2. Export curves.json for the 20 NEW clips only (existing 11 BasiliskR2 clips remain untouched!)
    plan = json.loads((src_r1 / 'Timeline.json').read_text(encoding='utf8'))
    work_r1 = project / 'Work' / tool.parent.name
    names = np.load(work_r1 / 'Contact.npz')['names'].tolist()
    weights = {}
    for r in plan['clips']:
        if not r.get('is_new', False):
            continue
        weights[r['action']] = np.load(work_r1 / 'Actions' / (r['key'] + '.npz'))['weights'].tolist()
    (work / 'curves.json').write_text(json.dumps(dict(names=names, weights=weights, fps=plan['fps'])), encoding='utf8')

    # 3. Populate isolated read-only stage dependency closure (never modifies existing project assets)
    content = project / 'Content'
    queue = [
        content / (n + '.uasset')
        for n in [
            'Weapons/M4InfimaRigV4/BC_M4Viewmodel',
            'Weapons/DanWesson715/Chrome20260914/SK_DW715_Manny',
            'Weapons/DanWesson715/Integrated20260913/SK_DW715_Manny_Skeleton',
        ]
    ]
    seen = set()
    while queue:
        p = queue.pop()
        if p in seen or not p.is_file():
            continue
        seen.add(p)
        to = stage / p.relative_to(content)
        to.parent.mkdir(exist_ok=True, parents=True)
        for suffix in ('.uasset', '.uexp', '.ubulk'):
            if p.with_suffix(suffix).exists() and not to.with_suffix(suffix).exists():
                shutil.copy2(p.with_suffix(suffix), to.with_suffix(suffix))
        for n in set(re.findall(rb'/Game/[-a-zA-Z_0-9/]+', p.read_bytes())):
            name = n.decode()[6:]
            if name.startswith(('Weapons/DanWesson715/', 'Weapons/M4InfimaRigV4/')) and '/Animations/' not in name and '/Audio/' not in name and '/Attachments/' not in name:
                queue.append(content / (name + '.uasset'))

    print('PREPARE_DONE stage_deps=', len(seen), 'new_clips=', len(weights), 'sounds=', len(rows), flush=True)


if __name__ == '__main__':
    main()
