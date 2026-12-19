"""Summarize production and authoring receipts without starting a game instance."""
from snapshot import *
from collections import Counter
get=lambda f:json.loads((job/(f+'.json')).read_text(encoding='utf-8-sig'))
pre=get('build_lods')['meshes'];post=get('cold')
publish=get('published');inventory=get('inventory')
report=dict(runtime_tested=False,multiplayer_runtime_tested=False,packaged=False,profiled=False,calibrations={})
for k in ['LongGunCalibration_20261218','GunplayCalibration_20261218','G18X13_Game_R2_20261218']:
    cfg=json.loads((job.parent/k/'calibration.json').read_text())
    paths=[r['asset'] for r in cfg.get('tracks',[])]
    for d in cfg.get('models',[]):paths.extend([t['clip'] for t in d['tracks'].values() if t and t.get('clip')])
    report['calibrations'][k]=dict(tracks=len(paths),missing=[p for p in paths if not (live/(p.split('.')[0][6:]+'.uasset')).is_file()])
report['paths']={k:len(v) for k,v in inventory.items()}
report['cold_animation_readback']=post['clips']
report['cold_texture_readback']=dict(count=len(post['textures']),no_stream={k:v['size'] for k,v in post['textures'].items() if v['no_stream']},
    at_least_4096=sum(max(v['size'])>=4096 for v in post['textures'].values()))
meshes=post['meshes']
report['lod_histogram']={kind:dict(Counter(v['lods'] for v in meshes.values() if key in v)) for kind,key in [('skinned','verts'),('static','tris')]}
report['nanite']=sum(v['nanite'] is True for v in meshes.values())
for key in ('verts','tris'):
    levels=[m[key] for k,m in meshes.items() if pre[k].get('built') and key in m]
    a=sum(x[0] for x in levels);b=sum(x[-1] for x in levels)
    report[key]=dict(changed=len(levels),lod0=a,lowest=b,reduction_percent=round(100.-100*b/a,2))
report['published']=dict(count=len(publish['packages']),old_bytes=sum((art/'Before/Content'/r['path']).stat().st_size for r in publish['packages'] if r['old']),
    new_bytes=sum(r['size'] for r in publish['packages']),digest_diff=[r['path'] for r in publish['packages'] if sha(live/r['path'])!=r['new']])
report['editor_build']=get('build_receipt')
dll=root/'Binaries/Win64/UnrealEditor-FPSGAME.dll'
report['newer_sources']=[]
for rel in (tool/'runtime_files.txt').read_text().splitlines():
    f=root/'Source/FPSGAME'/rel
    if f.stat().st_mtime>dll.stat().st_mtime:report['newer_sources'].append(rel)
(job/'summary.json').write_text(json.dumps(report,indent=2))
print('summary',report['paths'],report['published'],report['newer_sources'])
