"""Inventory after Y readback. Only the named project files may enter the batch."""
from r11 import *
from scenes import Scene,parse as raw_parse,blocks,field
from inputs11 import rig
def parse(scene):
    data=raw_parse(scene)
    data['risks']=[r for r in data['risks'] if not isinstance(r,str) or 'AKM' in r.upper() or 'A762' not in r.upper()]
    require(data['actions'] and all('A762' in n.upper() and 'SVD' not in n.upper() for n in data['actions']),data['actions'])
    require(not data['external'],'unexpected external image')
    return data
def originals(g):
    require(g in GROUPS,g)
    out=REC/g;checks={}
    for prefix in ('','inputs-'):
        receipt=load(out/(prefix+'verified.json'))
        path=out/(prefix+'manifest.json')
        require(sha(path)==receipt['manifestSHA256'],path)
        checks[prefix]=load(path)
    return checks['']
def survey(g):
    records=originals(g)
    rows={};mixed={};unresolved={}
    check_scope(g,records)
    for rel,row in records.items():
        if not rel.endswith('.blend'):continue
        p=base(g)/rel
        require(row['path']==str(p) and all(row[k]==v for k,v in ident(p).items()),rel)
        if rel not in TARGETS[g]:
            reason='protected model, source or accessory'
            if row['bytes']>1048576:
                scene=Scene(p);require(digest(scene.encoded)==row['sha256'],rel)
                note=raw_parse(scene);del scene
                actions={gun:[a for a in note['actions'] if gun in a.upper()]for gun in ('AKM','A762')}
                if all(actions.values()):
                    mixed[rel]=actions
                    reason='mixed AKM and A762 action source'
                for _,_,ref in note['external']:
                    dependency=(p.parent/ref[2:] if ref.startswith('//') else Path(ref)).resolve()
                    if not dependency.exists():unresolved.setdefault(rel,[]).append(ref)
            rows[rel]=dict(images=[],risks=[reason],libraries=[],external=[],excluded=[])
            continue
        try:
            s=Scene(p)
            require(digest(s.encoded)==row['sha256'],rel)
            meta=parse(s)
            del s
        except Exception as exc:
            print('HOLD',rel,str(exc)[:200]);meta=dict(images=[],risks=[str(exc)],libraries=[],external=[],excluded=[])
        rows[rel]=meta
    require(len(mixed)==7 and all(len(a)==11 for pair in mixed.values() for a in pair.values()),list(mixed))
    dump(REC/g/'preserved.json',dict(dual=mixed,missing=unresolved))
    dump(REC/g/'survey.json',rows)
    print(g,len(rows),sum(len(x['images']) for x in rows.values()),'external',sum(len(x['external']) for x in rows.values()),'risks',sum(bool(x['risks'] or x['libraries']) for x in rows.values()),'special',sum(len(x['excluded']) for x in rows.values()),flush=True)
if __name__=='__main__':
    for g in sys.argv[1:]:survey(g)
