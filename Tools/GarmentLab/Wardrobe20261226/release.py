"""Publish only reviewed, saved mesh references, with per-field old values for recovery."""
from inventory import *
import copy
sys.path.insert(0,str(P/'Tools/PlayerBody'))
import config_transaction
def fields(old,new,path=()):
    if old==new:return
    if isinstance(old,dict) and isinstance(new,dict):
        for k in old.keys()|new.keys():
            if k in old and k in new:yield from fields(old[k],new[k],path+(k,))
            else:yield path+(k,),old.get(k),new.get(k)
    else:yield path,old,new
def prepare(k,ver):
    start=read(batch/'Routed'/(k+'.json'))
    revised=read(batch/ver/(k+'.json'))
    target=DATA/(k+'.json')
    before=target.read_bytes()
    actual=json.loads(before)
    remapped={e['source']:e['path']for e in read(batch/'WorldR1/saved.json').values() if e.get('change')=='world'}
    if ver!='ReviewR1':
        for entry in read(batch/'WorldR2/saved.json').values():
            remapped[entry['original']]=entry['path']
    if ver in ('ReviewR3','ReviewR4','ReviewR5','ReviewR6','Release'):
        for entry in read(batch/'NormalsR3/saved.json').values():
            remapped[entry['original']]=entry['path']
    if ver in ('ReviewR5','ReviewR6','Release'):
        for part in ('LevelsR5','FinishR5'):
            for entry in read(batch/part/'saved.json').values():remapped[entry['original']]=entry['path']
    if ver in ('ReviewR6','Release'):
        for entry in read(batch/'PiecesR6/saved.json').values():
            if entry.get('change')=='world':remapped[entry['source']]=entry['path']
    edits=[]
    for p,prior,change in fields(start,revised):
        table='head_equipment' if k=='player_body' else 'items'
        i=2 if p[:2]==('body_variants','kaitlin')else 0
        if p[i]!=table or not p[i+1].startswith('ue_'):raise ValueError(p)
        if k=='player_body' and p[-1] not in ('static_mesh','skeletal_mesh'):raise ValueError(p)
        if change is None:
            holder=revised
            for t in p[:-1]:holder=holder[t]
            if p[-1] not in remapped or remapped[p[-1]] not in holder:raise ValueError(('unpaired retirement',p))
        elif not any('Wardrobe20261226/' in str(x)for x in [p,change]):raise ValueError(('unscoped',p))
        a=actual
        for t in p[:-1]:a=a[t]
        if a.get(p[-1]) not in (prior,change):raise RuntimeError('Conflicting edit '+str(p))
        if change is None:
            if p[-2] not in ('underlayer_meshes','pants_mesh_fit_meshes'):raise ValueError(p)
            if p[-1]in a:del a[p[-1]]
        else:a[p[-1]]=change
        edits.append(dict(field=list(p),old=prior,new=change))
    return (target,before,actual,edits)
def main(ver):
    state=batch/ver
    report=review/ver
    results=read(report/'validation.json')
    arm=read(report/'summary.json')
    if results['failures'] or arm['issues'] or arm['rows']!=312:raise RuntimeError('Review results')
    if read(report/'camera_pairs.json')['count']!=441 or read(report/'fittings.json')['unrecorded']:raise RuntimeError('Incomplete comparison')
    # A stale report cannot authorize changing live files. Check saved packages again here.
    for k,v in read(state/'inventory.json')['assets'].items():
        if sha(disk(v['ref']))!=v['sha256']:raise RuntimeError(v['ref'])
    plans={k:prepare(k,ver) for k in ('modular_outfits','player_body')}
    if ver in ('ReviewR6','Release'):
        target=DATA/'items.json'
        current=target.read_bytes();payload=json.loads(current)
        edits=[]
        last=read(state/'items.json')
        for rec in read(batch/'PiecesR6/saved.json').values():
            if rec['change']!='display':continue
            for route in rec['routes']:
                _,k,prop=route.split('/')
                rec['path']=last[k][prop]
                if prop not in ('world_mesh','ue_equipment_icon_mesh') or payload[k][prop]not in [rec['source'],rec['path']]:raise RuntimeError(route)
                payload[k][prop]=rec['path']
                edits.append(dict(field=[k,prop],old=rec['source'],new=rec['path']))
        if len(edits)!=6:raise ValueError(len(edits))
        plans['items']=(target,current,payload,edits)
    pending=state/'binding_changes.json'
    save(pending,{k:rec[-1]for k,rec in plans.items()})
    for k,(path,raw,doc,edits) in plans.items():
        if path.read_bytes()!=raw:raise RuntimeError('Concurrent edit '+path.name)
        snapshot(path,'Publish_'+ver)
    receipt={}
    for k,(path,raw,doc,edits) in plans.items():
        if k=='player_body' and edits:
            receipt['player_body_commit']=config_transaction.commit(path,raw,doc,owned_paths=[tuple(e['field'])for e in edits],producer=__file__)
        else:commit_json(path,raw,doc)
        if read(path)!=doc:raise RuntimeError('Saved config differs: '+k)
        receipt[k]=dict(fields=len(edits),before=hashlib.sha256(raw).hexdigest(),after=sha(path))
    receipt['version']=ver;receipt['profiles']='ArmsRoutes.json'
    receipt['published_at']=datetime.datetime.now(datetime.timezone.utc).isoformat()
    save(state/'published.json',receipt)
    print(receipt)
if __name__=='__main__':main(sys.argv[1])
