"""Guard the initial production digest. Only write requested LOD packages and four new clips."""
from snapshot import *
before=json.loads((job/'build_lods.json').read_text())
cold=json.loads((job/'cold.json').read_text())
inputs=json.loads((job/'inputs.json').read_text())['meshes']
if before['errors'] or cold['errors'] or len(cold['clips'])!=4 or set(cold['meshes'])!=set(inputs):raise ValueError('Incomplete readback')
policy='Weapons/PistolFamily/R3/DA_PistolViewRange_20261218.uasset'
changes=[policy]+sorted(cold['clips'])
for name,row in before['meshes'].items():
    if not row.get('built'):continue
    v=cold['meshes'][name]
    if v['nanite'] is not False or v['lods']<3:raise ValueError(name)
    if row['skeletal'] and (not row['ref_sha'] or v['lods']!=4 or not v['lod_policy'].startswith('/Game/Weapons/PistolFamily/R3/DA_PistolViewRange_')):raise ValueError(name)
    for key in ('ref_sha','morphs','materials','slots','blends','physics','skeleton','collision','convex','bones'):
        if v.get(key)!=row.get(key):raise ValueError((name,key))
    if len(v['screen'])!=v['lods'] or min(v['screen'])<=0 or not all(a>b for a,b in zip(v['screen'],v['screen'][1:])):raise ValueError(('screen',name))
    k='verts' if v['skeletal'] else 'tris'
    if v[k][0]!=row[k][0] or min(v[k])<=0 or v[k][-1]>=v[k][0]:raise ValueError((name,k,v[k]))
    if v.get('sections',[0])[0]!=row.get('sections',[0])[0]:raise ValueError(('base sections',name))
    changes.append(name)
report=dict(before='Before/Content',packages=[],runtime_tested=False,complete=False)
for rel in changes:
    a=stage/rel;b=live/rel
    for other in ['.ubulk','.uptnl','.uexp']:
        if a.with_suffix(other).exists() or b.with_suffix(other).exists():raise ValueError('unexpected sidecar '+rel)
    expected=inputs.get(rel)
    new=sha(a)
    actual=sha(b) if b.exists() else None
    if actual not in (expected,new):raise RuntimeError('Another edit: '+rel)
    backup=art/'Before/Content'/rel
    if expected and not backup.exists():copy(b,backup)
    if expected and sha(backup)!=expected:raise RuntimeError('Backup mismatch: '+rel)
    report['packages'].append(dict(path=rel,old=expected,new=new,size=a.stat().st_size))
def record():
    (job/'published.json').write_text(json.dumps(report,indent=2))
record()
for row in report['packages']:
    rel=row['path'];a=stage/rel;b=live/rel
    if b.exists() and sha(b)==row['new']:continue
    tmp=b.with_name(b.name+'.pistol-lod-'+str(os.getpid())+'.tmp')
    copy(a,tmp)
    if sha(tmp)!=row['new'] or (sha(b) if b.exists() else None)!=row['old']:raise RuntimeError('Conflict '+rel)
    if b.exists():os.replace(tmp,b)
    else:tmp.rename(b)
for row in report['packages']:
    if sha(live/row['path'])!=row['new']:raise RuntimeError('Hash mismatch '+row['path'])
report['complete']=True
record()
print('Released',len(changes),'packages',sum(x['size'] for x in report['packages']),'bytes')
