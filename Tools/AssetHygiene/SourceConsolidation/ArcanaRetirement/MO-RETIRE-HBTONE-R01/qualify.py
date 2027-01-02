"""One-time on-disk comparison for the previous material snapshot. Not called by production."""
import sys,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from branch import DATA,BASE,ROOT,K,MESH,SKIN,need,sha,load,put
from produce import fingerprint,PARENT
def qualify():
    legacy=DATA/'ArtProduction/HandBrain/CombatR3_20261226/Before/SK_HB_Crown_R3_PreTone.uasset'
    current=BASE/(MESH+'.uasset')
    reserved=ROOT/'Work/ArcanaRetirement-20270101-1345'
    target=reserved/'ScratchCrown/qualification.json'
    row=next(t for t in load(reserved/'plan.json')if t['id']==K)
    need(legacy.as_posix()in row['writes'] and BASE.as_posix()in row['reads'],K)
    need(legacy.resolve()==legacy and legacy.stat().st_nlink==1 and not legacy.lstat().st_file_attributes&1025,legacy)
    old=legacy.read_bytes();new=current.read_bytes()
    a=fingerprint(old);b=fingerprint(new)
    receipt=load(DATA/'ArtProduction/HandBrain/CombatR3_20261226/crown_surface.json')
    trial=load(reserved/'Trial/Crown'/K/'result.json')
    need(a['owner']==receipt['parent']and b['owner']==receipt['instance'] and a['owner']!=b['owner'],K)
    need(a['body']==b['body']and a['body_bytes']==b['body_bytes'],K)
    need(a['slot']==b['slot'] and a['bind']==b['bind']==trial['reference_pose'] and a['bones']==b['bones']==170,K)
    names_old=a['names'];names_new=b['names']
    need(len(names_old)==len(names_new),'name count')
    diff={n:[m,t]for n,(m,t)in enumerate(zip(names_old,names_new))if m!=t}
    need(len(diff)==2 and {tuple(x)for x in diff.values()}=={(PARENT,SKIN),(a['owner'].split('.')[0],b['owner'].split('.')[0])},'name changes')
    refs={n:[v,b['imports'][n]]for n,v in a['imports'].items()if b['imports'][n]!=v}
    need(len(a['imports'])==len(b['imports'])and len(refs)==2,'imports')
    for z,t in refs.values():need(z[0]==t[0]and z[2]==t[2] and [z[1],t[1]]in diff.values(),'unexpected import')
    tags={k:[a['meta'].get(k),b['meta'].get(k)]for k in a['meta'].keys()|b['meta'].keys() if a['meta'].get(k)!=b['meta'].get(k)}
    need(set(tags)=={'Materials'},tags)
    need(sha(legacy)==hashlib.sha256(old).hexdigest()and sha(current)==hashlib.sha256(new).hexdigest(),'drift')
    data=dict(id=K,scope='Only the detached pre-tone skeletal mesh snapshot, never a directory or the live Blueprint.',
        old=legacy.as_posix(),old_sha=sha(legacy),published=current.as_posix(),published_sha=sha(current),
        old_material=a['owner'],active_material=b['owner'],slot=a['slot'],body_sha=a['body'],body_bytes=a['body_bytes'],
        original_bind=a['bind'],retained_bones=a['bones'],changed_names=diff,changed_imports=refs,changed_tags=tags,
        readers=trial['consumer_lines'],active_products=trial['products'],
        conditions='Retire only after both archives verify, the original is isolated and a clean official export independently equals the trial.',
        limitations='The package payload is byte-identical after each header. Header comparison uses names, imports and asset registry tags; offsets and save identifiers may differ.')
    put(target,data)
    print(K,data['body_bytes'],data['body_sha'],diff,flush=True)
if __name__=='__main__':qualify()
