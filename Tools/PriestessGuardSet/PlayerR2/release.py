"""Scope promotion to the actual 24x2 arm meshes plus the two knee fits and their specific tuck keys."""
from routes import *
import csv
from datetime import datetime
version=sys.argv[1]
old=read(batch/'Before/modular_outfits.json')
result=read(batch/(version+'.json'))
saved=read(batch/(version+'_saved.json'))
root=review/version
def samples(data,rig):
    return [r[s] for clip,frames in data[rig].items() if clip!='reference' for r in frames for s in sides(rig)]
def drift(a,b):
    return max(abs(x-y) for x,y in zip(a,b,strict=True))
def match(a,b):
    # Two evaluations of the same compressed key may differ slightly. Bound the bone drift to 0.1 mm.
    return drift(a,b)<=.01
def check():
    before=read(review/'Before/coverage.json')
    after=read(root/'coverage.json')
    arm=read(root/'arms_assets.json')
    c1=read(review/'Before/cameras.json')
    c2=read(root/'cameras.json')
    p1=read(review/'Before/poses.json')
    p2=read(root/'poses.json')
    if not (set(arm)==set(before)==set(after)==set(paths) and len(paths)==24):raise RuntimeError('Partial roster')
    rows=[]
    for rig in paths:
        for part in ['gauntlets','cuirass']:
            ref=arm[rig][part]['ref']
            if arm[rig][part]['lods']!=3 or ref not in [r['asset'] for r in saved.values()]:raise RuntimeError(ref)
            if any(not ref.startswith(prefix+'/') for ref in arm[rig][part]['slots']):raise RuntimeError('Bad material '+rig)
            for doc in [result,result['body_variants']['kaitlin']]:
                if doc['items'][PREFIX+part]['rig_meshes'][rig]!=ref:raise RuntimeError('Bad fit mapping '+rig)
        if arm[rig]['cuirass']['skeleton']!=arm[rig]['gauntlets']['skeleton']:raise RuntimeError('Skeleton mismatch '+rig)
        if set(arm[rig]['samples'])!=set(clips(rig)):raise RuntimeError('Clip mismatch '+rig)
        if not (match(p1[rig]['posed'],p2[rig]['posed']) and p1[rig]['posed']!=p1[rig]['start']):raise RuntimeError('Unmatched poses '+rig)
        diffs=[]
        for s in sides(rig):
            q=p2[rig]['sides'][s]
            for k,l in [('hand','glove'),('elbow','sleeve')]:
                diffs.append(max(abs(a-b) for a,b in zip(q[k],q[l])))
        if max(diffs)>.01:raise RuntimeError('Bone divergence '+rig)
        original=samples(before,rig)
        current=samples(after,rig)
        if len(current)!=len(original) or len(current)!=(15*len(clips(rig))+int(rig=='M4'))*len(sides(rig)):
            raise RuntimeError('Sample count '+rig)
        stats=dict(rig=rig,sides='+'.join(sides(rig)),frames=len(current)//len(sides(rig)),
            clips=len(clips(rig)),before_cuff_misses=sum(d['cuff_missing'] for d in original),
            after_cuff_misses=sum(d['cuff_missing'] for d in current),
            before_misses=sum(d['arm_missing'] for d in original),
            after_misses=sum(d['arm_missing'] for d in current),
            wrist_misses=sum(d['wrist_missing'] for d in current),
            bind_misses=sum(q['wrist_missing']+q['arm_missing']+q['cuff_missing'] for q in after[rig]['reference'].values()),
            overlap_cm=min(d['min_overlap_cm'] for d in current),socket_delta_cm=max(diffs),lods=3)
        print(stats)
        rows.append(stats)
    if any(row[k] for row in rows for k in ('after_misses','after_cuff_misses','wrist_misses','bind_misses')):raise RuntimeError('Open sector')
    required=[k+'_'+s for k in paths for s in sides(k)]+['Kaitlin_Knees','ASH12_View','M4Inspect_r_Couter','Super90MW22_Eye','BowApex_Eye']
    max_drift=0.
    for k in set(c1)|set(required):
        if k not in c1 or k not in c2 or c1[k]['fov']!=c2[k]['fov']:raise RuntimeError('Camera mismatch '+k)
        for field in ('eye','aim'):
            if c1[k][field]!=c2[k][field]:raise RuntimeError('Camera mismatch '+k)
            max_drift=max(max_drift,drift(c1[k][field],c2[k][field]))
        for folder in [root,review/'Before']:
            if not (folder/(k+'.png')).is_file():raise RuntimeError('Missing '+k)
    for k,q in p1.items():
        if 'posed' in q:
            if any(q[f]!=p2[k][f] for f in ('clip','time','source')):raise RuntimeError('Frame mismatch '+k)
            for side,bones in q['sides'].items():
                if any(not match(v,p2[k]['sides'][side][name]) for name,v in bones.items()):raise RuntimeError('Bone mismatch '+k)
    for k in c2:
        if k.startswith('Tucked_') and c2[k]!=c2[k.replace('Tucked_','Original_')]:raise RuntimeError('Leg pose mismatch')
    with (root/'rigs.csv').open('w',newline='',encoding='utf-8-sig') as f:
        tab=csv.DictWriter(f,fieldnames=list(rows[0]))
        tab.writeheader();tab.writerows(rows)
    write(root/'report.json',dict(arms=rows,cameras=sorted(c1),max_camera_drift_cm=max_drift,poses=sum(x['frames'] for x in rows),clips=sum(len(clips(k)) for k in paths),
        original_gaps=sum(x['before_misses'] for x in rows),after_gaps=sum(x['after_misses'] for x in rows),runtime=False))
    print('R2_COMPLETE',len(rows),len(c1))
def integrate():
    check()
    if len(saved)!=56:raise RuntimeError('Missing production packages')
    hashes={k:digest(path_of(k)) for k in saved}
    for ref,sha in read(batch/'Before/packages.json').items():
        if digest(path_of(ref))!=sha:raise RuntimeError('Original changed '+ref)
    path=DATA/'modular_outfits.json'
    raw=path.read_bytes()
    actual=json.loads(raw)
    rigset(actual)
    changes=[]
    def merge(base,update,target,chain):
        for k,new in update.items():
            before=base.get(k)
            if before==new:continue
            fields=chain+[k]
            if type(before)==dict and type(new)==dict:
                merge(before,new,target[k],fields)
            else:
                if target.get(k)!=before and target.get(k)!=new:raise RuntimeError('Concurrent edit '+str(fields))
                if k not in paths and not (str(k).startswith(prefix+'/') or k=='Kaitlin'):raise RuntimeError(fields)
                changes.append(dict(path=fields,previous=before,new=new))
                target[k]=new
    merge(old,result,actual,[])
    if raw!=path.read_bytes():raise RuntimeError('Shared body table changed')
    if actual!=json.loads(raw):
        temp=path.with_suffix('.pg_player_r2.tmp')
        nl='\r\n' if b'\r\n' in raw else '\n'
        temp.write_bytes((json.dumps(actual,ensure_ascii=False,indent=2)+'\n').replace('\n',nl).encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8'))
        if path.read_bytes()!=raw:raise RuntimeError('Concurrent edit')
        temp.replace(path)
    active=base_set()
    for name in paths:
        for group in (active,active['body_variants']['kaitlin']):
            for item in (PIECES[1],PIECES[3]):
                assert group['items'][item]['rig_meshes'][name]==result['items'][item]['rig_meshes'][name]
    write(batch/'published.json',dict(when=datetime.now().isoformat(),name=version,changes=changes,packages=hashes,
              report=str(root/'report.json'),table_sha=digest(path),runtime=False))
    print('PUBLISHED',len(hashes),'packages',len(changes),'scoped fields')
if __name__=='__main__':
    integrate() if '--write' in sys.argv else check()
