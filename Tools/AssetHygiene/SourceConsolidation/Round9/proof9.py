"""Receipt-only closeout. No delete functionality. Manual retirement is a separate decision."""
from switch9 import *
import re
def logcopy(p,dest):
    if dest.exists():require(sha(dest)==sha(p),dest)
    else:savecopy(p,dest,sha(p))
def verify_live(g):
    old,dep,master=receipts(g)
    w,src,idx=catalog(g)
    marks(g,'Released')
    proof=load(w/'released-streams.json')
    require(proof==load(w/(label(g)+'-repacked.json')),g)
    receipt=REC/g
    ready=load(receipt/'ready.json')
    placed={x['name']:x for x in map(json.loads,(receipt/'switched.jsonl').read_text().splitlines())}
    require(set(placed)==set(ready['files']),g)
    root=base(g)
    protect(g,old,dep,idx['sources'])
    for rel,row in placed.items():
        p=safe_target(root,rel)
        require(all(row[k]==v for k,v in ident(p).items()) and plain(p) and sha(p)==master['SourceAssets/'+rel]['sha256'],rel)
    for rel,hash0 in ready['existing'].items():require(sha(root/rel)==hash0,rel)
    for p in files(w/'Released'/'SourceAssets'):
        key=p.relative_to(w/'Released').as_posix()
        require(sha(p)==master[key]['sha256'],key)
    for p in w.iterdir():
        if p.is_file():logcopy(p,receipt/'Checks'/p.name)
    expected=set(ready['before'])
    require(expected==set(idx['sources']) and {p.relative_to(trash(g)).as_posix() for p in files(trash(g))}==expected,g)
    prior=0
    quarantine={}
    for n in sorted(expected):
        p=safe_target(trash(g),n)
        clear(p)
        detail=ident(p)
        require(all(old[n][k]==v for k,v in detail.items() if k!='attr') and sha(p)==old[n]['sha256']==idx['sources'][n]['original'],p)
        prior+=detail['allocated']
        quarantine[n]=dict(**detail,sha256=old[n]['sha256'],live=str(root/n),replacement=idx['sources'][n]['sha256'],
                           originalMember=n,archive=str(NAS/g/'Originals.zip'),reason='Superseded packed scene; independent editable and reconstruction validated')
    require(prior==ready['summary']['prior'],prior)
    cost=sum(m['allocated'] for m in placed.values())
    require(cost==ready['summary']['cost'],cost)
    cert=dict(group=g,when=now(),index=str(root/indexfile(g)),original_files=len([r for r in old.values() if not r['stream']]),
              preserved=len([k for k,r in old.items() if not r['stream'] and k not in expected]),
              protected_inputs=len(dep),switched=len(expected),prior=prior,cost=cost,delta=prior-cost,
              shared_used=len(idx['images']),shared_created=ready['summary']['images'],references=ready['summary']['refs'],
              cold_opens=len(proof),quarantine=str(trash(g)),source_anchor=str(root),released_streams=digest(json.dumps(proof,sort_keys=True).encode()))
    dump(receipt/'quarantine.json',quarantine)
    dump(receipt/'eligible.json',cert)
    print(now(),'ready for review',g,cert['switched'],cert['delta'],cert['preserved'],flush=True)
def scratch(g):
    # Refuse any extra item, unknown directory, changed digest, link, stream or open file.
    w,src,index=catalog(g)
    keep=REC/g
    passed=load(keep/'eligible.json')
    require(passed['group']==g,g)
    expected={};prefix=label(g)
    def take(p,h):expected[p.relative_to(w).as_posix()]=h
    for group in sorted({prefix,prefix+'Check','Released'}):
        loc=w/group/'SourceAssets'
        i=loc/indexfile(g)
        doc=load(i)
        require(doc['project']==edition(g) and doc['revision']==BATCH and not(set(doc['sources'])-set(index['sources'])),g)
        # A discarded first pass cannot be used as an independent replacement.
        # Verify that all its references came from the original version.
        take(i,sha(i))
        for name,row in doc['sources'].items():
            require(index['sources'][name]['original_stream']==row['original_stream'],name)
            if row!=index['sources'][name]:require(rehydrate(loc,name,row)==row['original_stream'],name)
            take(loc/name,row['sha256']);take(loc/row['recipe'],row['recipe_sha256'])
        for name,row in (doc['shared']|doc['images']).items():take(loc/(row.get('source',name) if group==prefix else name),row['sha256'])
    if g=='Furniture':
        rows=originals(g)
        control=w/'Control'/'SourceAssets'
        require(load(w/'Reviews.json')==sorted(REVIEWS),g)
        compare={(n,k):v for n,k,v in map(json.loads,(w/'Reviews.jsonl').read_text(encoding='utf8').splitlines())}
        compare_local={(n,k):v for n,k,v in map(json.loads,(w/'ReviewLocal.jsonl').read_text(encoding='utf8').splitlines())}
        local=w/'ControlLocal'/'SourceAssets'
        trial=load(w/'TrialCheck'/'SourceAssets'/indexfile(g))
        for n in REVIEWS:
            a,b=compare[n,'Control'],compare[n,'TrialCheck']
            require('Missing library override hierarchy root data' in a['error'] and a['error']==b['error'],n)
            take(control/n,rows[n]['sha256'])
            require(compare_local[n,'ControlLocal']==compare_local[n,'TrialCheck']==b,n)
            ref=local/n
            data=bytearray(ref.read_bytes())
            for at,old,new in trial['sources'][n].get('rebase',[]):
                require(field(data,at,1024)==new,n)
                data[at:at+1024]=old.encode().ljust(1024,b'\0')
            require(digest(data)==trial['sources'][n]['original_stream'],n)
            del data
            take(ref,sha(ref))
        for sub in ('Trial','TrialCheck'):
            path=w/sub/'SourceAssets'
            doc=load(path/indexfile(g))
            require(doc['project']==edition(g) and doc['revision']==BATCH and set(doc['sources'])==set(index['sources'])|REVIEWS,sub)
            take(path/indexfile(g),sha(path/indexfile(g)))
            for n,r in doc['sources'].items():
                require(r['original']==rows[n]['sha256'] and r['original_stream']==load(w/'Trial-repacked.json')[n],n)
                require(rehydrate(path,n,r)==r['original_stream'],n)
                take(path/n,r['sha256']);take(path/r['recipe'],r['recipe_sha256'])
            for n,r in doc['shared'].items():
                if n in index['shared']:require(r==index['shared'][n],n)
                else:require(r['source']==n and r['sha256']==rows[n]['sha256'] and any(n in doc['sources'][v]['dependencies']for v in REVIEWS),n)
                take(local/n,r['sha256'])
                take(control/n,r['sha256'])
                take(path/(r['source'] if sub=='Trial' else n),r['sha256'])
            for n,r in doc['images'].items():take(path/n,r['sha256'])
    rebuilt=w/'Rebuilt'/'SourceAssets'
    for rel,row in index['shared'].items():take(rebuilt/rel,row['sha256'])
    for rel,row in index['sources'].items():
        p=rebuilt/rel
        if row.get('rebase'):
            data=bytearray(p.read_bytes())
            for at,old,new in row['rebase']:
                require(field(data,at,1024)==new,rel)
                data[at:at+1024]=old.encode().ljust(1024,b'\0')
            require(digest(data)==row['original_stream'],rel)
            del data
            take(p,sha(p))
        else:take(p,row['original_stream'])
    for p in w.iterdir():
        if not p.is_file():continue
        require(re.fullmatch(r'(Trial|Local|Released|Rebuilt)(Check)?(-[0-9]{6})?\.(log|jsonl)|(Trial|Local)-repacked\.json|released-streams\.json|Review(s|Local)\.(log|json|jsonl)',p.name),p)
        if g=='Furniture' and p.name in ('ReviewLocal.log','ReviewLocal.jsonl'):logcopy(p,keep/'Checks'/p.name)
        take(p,sha(keep/'Checks'/p.name))
    roster={};empty=[]
    for p in files(w):
        rel=p.relative_to(w).as_posix()
        require(rel in expected,p)
        clear(p);d=ident(p);h=sha(p)
        require(h==expected[rel],p)
        roster[rel]=dict(**d,sha256=h)
    require(set(roster)==set(expected),g)
    for p in w.rglob('*'):
        if p.is_dir() and not any(p.iterdir()):
            require(p.is_relative_to(w/'Stage') or (g=='Furniture' and p==w/'Trial/SourceAssets/M4Infima/Original/Blender_Source_Files_FreeFpsTemplate/Rigs/AssaultRifle'),p)
            empty.append(p.relative_to(w).as_posix())
    dump(keep/'scratch.json',roster)
    print(g,'work',len(roster),'temporary bytes',sum(v['allocated']for v in roster.values()),'stage leaves',len(empty),flush=True)
if __name__=='__main__':
    for g in sys.argv[2:]:
        require(g in GROUPS,g)
        if sys.argv[1]=='live':verify_live(g)
        elif sys.argv[1]=='scratch':scratch(g)
