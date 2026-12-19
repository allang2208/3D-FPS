"""Match the isolated asset readback against live packages and build inputs."""
from snapshot import *
from collections import Counter
def get(f):return json.loads((job/(f+'.json')).read_text(encoding='utf-8-sig'))
j=get('drop_cold')
m,t,c=j['meshes'],j['textures'],j['clips']
src=root/'Source/FPSGAME'
weapon=src/'Weapons'
prev=get('../PistolCloseout_20261218/cold')['meshes']
pre=get('../PistolCloseout_20261218/build_lods')['meshes']
published=get('../PistolMeleeR2_20261219/published')['files']
inv=get('inventory');view=get('visibility')
report=dict(gameplay_tested=False,network_session_tested=False,profiled=False,packaged=False)
report['editor_build']=get('build_receipt')
assert report['editor_build']['exit']==0
report['headless']={k:v for k,v in view.items() if k!='observations'}
report['paths']={k:len(v) for k,v in inv.items()}
report['calibration']={}
for key,inc in [('LongGunCalibration_20261218','LongGunCalibration.inl'),('GunplayCalibration_20261218','PistolRecoilCalibration.inl'),('G18X13_Game_R2_20261218','X13Recoil.inl')]:
    cfg=get('../'+key+'/calibration')
    tracks=[x['asset'] for x in cfg.get('tracks',[])]
    for model in cfg.get('models',[]):
        tracks.extend(x['clip'] for x in model['tracks'].values() if x and x.get('clip'))
    tracks=[s.split('.')[0] for s in tracks]
    source=(weapon/inc).read_text(encoding='utf-8-sig')
    assert inc in (weapon/'GunplayRecoilMotion.cpp').read_text(encoding='utf-8-sig')
    report['calibration'][key]=dict(models=[x['id'] for x in cfg.get('models',[])],tracks=len(tracks),
        missing=[p for p in tracks if not (live/(p[6:]+'.uasset')).is_file()],unbound=[p for p in tracks if '"'+p+'.' not in source])
assert not j['errors'] and set(c)==set(v['path'] for v in published)
report['melee']=dict(count=len(c),hash_changes=[v['path'] for v in published if sha(live/v['path'])!=v['sha256']],
                     issues=[k for k,v in c.items() if not v['skeleton'] or abs(v['length']-1.3)>.001])
report['meshes']=len(m)
drops=get('published')
assert drops['complete'] and all(sha(live/x['path'])==x['new'] for x in drops['packages'])
report['world_drops']=dict(count=len(drops['packages']),lod0=sum(x['tris'][0] for x in drops['packages']),last_lod=sum(x['tris'][-1] for x in drops['packages']),added_bytes=sum(x['bytes']-x['prior_bytes'] for x in drops['packages']))
report['textures']=dict(count=len(t),non_streamed={k:v['size'] for k,v in t.items() if v['no_stream']},
   long_side_4096=sum(max(v['size'])==4096 for v in t.values()),long_side_over_4096=[k for k,v in t.items() if max(v['size'])>4096])
report['lods']={key:dict(Counter(v['lods'] for k,v in m.items() if group(k,v))) for key,group in (
    ('weapon_skinned',lambda k,v:k.startswith('Weapons/') and v['skeletal']),
    ('outfit_skinned',lambda k,v:not k.startswith('Weapons/') and v['skeletal']),
    ('static',lambda k,v:not v['skeletal']))}
report['nanite']=sum(v['nanite'] is True for v in m.values())
report['single_lod']={k:v['tris'][0] for k,v in m.items() if v['lods']==1}
report['missing_materials']=[k for k,v in m.items() if not v['materials'] or not all(v['materials'])]
assert set(m)==set(get('inputs')['meshes'])
report['snapshot_mismatch']=[k for k in [*m,*c,*t] if not (live/k).is_file() or sha(live/k)!=sha(stage/k)]
report['rig_changes']=[k for k,v in m.items() if v['skeletal'] and k.startswith('Weapons/') and any(prev[k][f]!=v[f] for f in ('ref_sha','skeleton','verts','morphs','lods','sections'))]
for key in ('verts','tris'):
    rows=[v[key] for k,v in m.items() if key in v and pre.get(k,{}).get('built')]
    a=sum(x[0] for x in rows);b=sum(x[-1] for x in rows)
    report[key]=dict(previously_reduced=len(rows),lod0=a,last_lod=b,reduction_pct=round(100-100*b/a,2))
catalog=json.loads((live/'ColdSteelData/modular_outfits.json').read_bytes())
report['outfits_added']=len(get('outfits'))
profile_keys=['/Game/'+k[:-7]+'.'+Path(k).stem for k,v in m.items() if k.startswith('Weapons/') and v['skeletal']]
report['missing_profiles']={name:[k for k in profile_keys if k not in cat['profiles']] for name,cat in [('jason',catalog),('kaitlin',catalog['body_variants']['kaitlin'])]}
dll=root/'Binaries/Win64/UnrealEditor-FPSGAME.dll'
obj=root/'Intermediate/Build/Win64/x64/UnrealEditor/Development/FPSGAME'
report['newer_sources']=[]
for rel in (tool/'runtime_files.txt').read_text().splitlines():
    f=src/rel
    if f.stat().st_mtime>dll.stat().st_mtime or (f.suffix=='.cpp' and (obj/(f.name+'.obj')).stat().st_mtime<f.stat().st_mtime):
        report['newer_sources'].append(rel)
(job/'summary.json').write_text(json.dumps(report,indent=2))
print({k:v for k,v in report.items() if k not in ['editor_build','single_lod','textures']})
