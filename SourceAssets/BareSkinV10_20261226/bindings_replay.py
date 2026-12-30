"""Derive original hand-only outputs from frozen input rigs without touching UE packages."""
import hashlib
import json
import os
import tempfile
import time
from derive import W, R, Mesh, group, layout, regular, swap

ESSENTIAL = ('56a5bcfd1c23', '3300f11c5d3e', '3b9bbfcca18b', '8169cac2fbe0')

def build(only=None, *, write_all=False):
    if os.environ.get('FPS_HAND_V10_REPLAY') != '1' or not (W/'replay.json').exists():
        raise RuntimeError('Run through rebuild_v10.py in a new workspace')
    expected=json.loads((R/'Foundation/expected.json').read_bytes())
    records={}
    targets=group('main')
    if set(targets)!=set(layout) or len(targets)!=192 or len(expected)!=len(targets):
        raise RuntimeError('Invalid native route list')
    for k in (only or targets):
        method,kind=(regular,'patch') if layout[k]['fraction']>.93 else (swap,'swap')
        rel=kind+'/'+k+'_0.bin'
        if rel not in expected:
            raise RuntimeError(rel)
        path=W/rel
        keep=write_all or k in ESSENTIAL
        path.parent.mkdir(exist_ok=True)
        with (path.open('x+b') if keep else tempfile.TemporaryFile(dir=W)) as stream:
            method(Mesh(k), stream)
            stream.flush()
            stream.seek(0)
            actual=hashlib.file_digest(stream,'sha256').hexdigest()
        records[k]=dict(asset=targets[k],kind=kind,glove=k in group('gloves'),sha256=actual,expected=expected[rel],match=expected[rel]==actual)
        if len(records)%16==0 or not records[k]['match'] or k in ESSENTIAL:
            print('V10',len(records),k,kind,'exact' if records[k]['match'] else 'different',flush=True)
        time.sleep(.08)
    (W/'binding_readback.json').write_text(json.dumps(records,indent=1),encoding='utf8')
    if not all(r['match'] for r in records.values()):
        raise RuntimeError('Output drift: see binding_readback.json')

if __name__=='__main__':
    build(write_all=os.environ.get('FPS_HAND_V10_KEEP')=='1')
