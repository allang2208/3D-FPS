"""Inventory after Y readback. Only the named project files may enter the batch."""
from r12 import *
from inputs12 import rig,links
from scenes import Scene,parse as raw_parse,blocks,field
def parse(scene):
    data=raw_parse(scene)
    if data['risks']==[['VF','Bfont Regular']]:
        fonts=[(t,n,field(scene.raw,i+408,1024))for code,t,ptr,i,n,count in blocks(scene.raw)if code[:2]==b'VF']
        if fonts==[(938,1456,'<builtin>')]:data['risks']=[]
    return data
def rig_target(g,n):
    require(n in rig and g in ('HK416','Eclipse'),n)
    return (LIB+'/Shared/'+n if g=='Eclipse' else rig[n]['source'])
def rig_relative(rel,path,g):
    old=((base(g)/rel).parent/path[2:] if path.startswith('//') else Path(path)).resolve(strict=True)
    name=old.relative_to(D).as_posix()
    require(name in rig and name.endswith('.blend'),path)
    return rig_target(g,name)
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
    rows={}
    check_scope(g,records)
    for rel,row in records.items():
        if not rel.endswith('.blend'):continue
        p=base(g)/rel
        require(row['path']==str(p) and all(row[k]==v for k,v in ident(p).items()),rel)
        if rel not in TARGETS[g]:
            rows[rel]=dict(images=[],risks=['not in reviewed scope'],libraries=[],external=[],excluded=[])
            continue
        try:
            s=Scene(p)
            require(digest(s.encoded)==row['sha256'],rel)
            meta=parse(s)
            del s
        except Exception as exc:
            print('HOLD',rel,str(exc)[:200]);meta=dict(images=[],risks=[str(exc)],libraries=[],external=[],excluded=[])
        rows[rel]=meta
    dump(REC/g/'survey.json',rows)
    print(g,len(rows),sum(len(x['images']) for x in rows.values()),'external',sum(len(x['external']) for x in rows.values()),'risks',sum(bool(x['risks'] or x['libraries']) for x in rows.values()),'special',sum(len(x['excluded']) for x in rows.values()),flush=True)
if __name__=='__main__':
    for g in sys.argv[1:]:survey(g)
