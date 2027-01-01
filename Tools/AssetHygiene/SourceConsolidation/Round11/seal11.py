"""Seal a proven checkout into a new NAS archive, independent of pre-conversion files."""
from cold11 import *
def label(g):return 'Trial'
def catalog(g,mode=None):
    w=WORK/g
    pick=mode or label(g)+'Check'
    basepath=w/pick/'SourceAssets'
    index=load(basepath/indexfile(g))
    require(index['project']==edition(g) and index['revision']==BATCH and index['roots']==GROUPS[g],g)
    return w,basepath,index
def marks(g,stage):
    w,src,index=catalog(g)
    trace=readresults(w,stage)
    ref=readresults(w,label(g)+'Check')
    require(set(ref)==set(trace)==set(index['sources']),stage)
    for rel,row in trace.items():
        require(row['fingerprints']==ref[rel]['fingerprints'] and row['images']==ref[rel]['images'],('structure',rel))
        require(row['packed']==ref[rel]['packed']+(index['sources'][rel]['images'] if stage=='Rebuilt' else 0),('packing',rel))
    return trace
def seal(g):
    original=originals(g)
    from routes11 import guard
    guard()
    w,src,index=catalog(g)
    ref=marks(g,'Rebuilt')
    proof=load(w/(label(g)+'-repacked.json'))
    require(set(proof)==set(index['sources']),g)
    needed=set(index['sources'])|set(index['images'])|set(index['shared'])|{indexfile(g)}
    for rel,spec in index['sources'].items():
        require(spec['original']==original[rel]['sha256'] and proof[rel]==spec['original_stream'],rel)
        require(sha(src/rel)==spec['sha256'] and sha(src/spec['recipe'])==spec['recipe_sha256'],rel)
        needed.add(spec['recipe'])
    require({p.relative_to(src).as_posix() for p in files(src)}==needed,src)
    for name,image in (index['images']|index['shared']).items():require(sha(src/name)==image['sha256'],name)
    dest=REC/g
    records={name:w/name for name in (label(g)+'Check.jsonl','Rebuilt.jsonl',label(g)+'-repacked.json')}
    for p in w.glob('*.log'):
        if p.name.startswith((label(g)+'Check-','Rebuilt-')):records[p.name]=p
    for name,p in records.items():savecopy(p,dest/name,sha(p))
    savecopy(src/indexfile(g),dest/'index.json',sha(src/indexfile(g)))
    cert=dict(group=g,sources=len(proof),images=len(index['images']),references=sum(x['images'] for x in index['sources'].values()),
              shared=len(index['shared']),held=index['held'],companions=index['companions'],
              actions=sum(x['actions'] for x in ref.values()),verified=now(),live_untouched=True,
              path_rebase=[r for r,x in index['sources'].items() if x.get('rebase')],scope='Isolated editable, per-image decoding, exact original stream, independent Blender reopen and structure comparison')
    dump(dest/'proof.json',cert)
    mapping={'SourceAssets/'+p:src/p for p in needed}
    tool=Path(__file__).resolve().parent
    for p in list(tool.glob('*.py'))+[tool.parent/x for x in ['rebuild.py','checkout.py','restore_collection.py']]:
        mapping[p.relative_to(ROOT).as_posix()]=p
    for name in list(records)+['proof.json','survey.json']:mapping['Evidence/'+name]=dest/name
    for p in (tool/'scope.json',tool/'Confirm-IsolatedFolder.ps1',EIGHT/'r8.py',EIGHT/'scenes.py'):
        mapping[p.relative_to(ROOT).as_posix()]=p
    for name in ('routes-before.json','preserved.json','accessories.json','inputs-verified.json','verified.json'):
        mapping['Evidence/'+name]=dest/name
    mapping['Evidence/related-verified.json']=REC/'Related/inputs-verified.json'
    archive(g,'Master',mapping)
if __name__=='__main__':
    for g in sys.argv[1:]:seal(g)
