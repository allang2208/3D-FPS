"""One-time source capture for LG-SVD-RELOAD-R01. Kept separate from the rebuild entry point."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rebuild import *
def approve(out):
    s=read(out/'snapshot.json')
    for p,h in s.items():need(sha(Path(p))==h,p)
    control=ROOT/'SourceAssets/ProductionMasters_20261228/StockReviews_20261230.json'
    common=read(control)['shared']
    recorded=pins()
    scenes={};links={};absent={}
    for n,row in cases(Path('.')).items():
        t=read(out/('read_'+n+'.json'))
        before=(ROOT/row['file']).parent
        for key,v in t['external'].items():
            path=(before/v[2:]).resolve() if v.startswith('//')else Path(v)
            found=[p for p in recorded if Path(p).name==path.name]
            need(len(found)==1,(path,found))
            source=found[0]
            if not path.is_file():
                need('M4HK416Replica20260910' in path.parts and common[Path(source).relative_to('SourceAssets').as_posix()]==recorded[source],source)
                absent[path.relative_to(ROOT).as_posix()]=source
            else:need(path==ROOT/source and sha(path)==recorded[source],source)
            links[key]=source
        scenes[n]=dict(summary(out,ROOT,n,row))
    need(len(absent)==4 and len(links)==13,absent)
    controls={'inputs':recorded,'reference_sha256':{Path(p).relative_to(ROOT).as_posix():h for p,h in s.items()},
        'textures':dict(links=links,old_missing=absent,registered=control.relative_to(ROOT).as_posix(),note='Infima role match per Round5. Missing historical TGA bytes cannot be compared.'),
        'scenes':scenes}
    dump(HERE/'approved.json',controls)
if __name__=='__main__':
    name=sys.argv[1]
    need(re.fullmatch('[a-zA-Z0-9_-]{1,50}',name),name)
    out=WORK/name
    need(out.resolve()==out,out)
    if len(sys.argv)==3 and sys.argv[2]=='--freeze':
        approve(out);sys.exit()
    out.mkdir(parents=True)
    before=cases(ROOT)
    snapshot={p:sha(Path(p))for row in before.values()for p in [row['file'],row['fbx']]}
    for f,c,e,a in actions():
        for phase,tag in [(PLANE,'ArmPlane'),(RETURN,'Return')]:
            t=read(ROOT/phase/f'authoring_{f}_{c}.json')
            need(t['action']==a and t['frames']==e and t['source_sha256']==sha(Path(t['source'])),t['source'])
    dump(out/'snapshot.json',snapshot)
    dump(out/'cases.json',dict(mode='reference',cases=before))
    call(out,BLENDER,HERE/'measure.py','read.log')
    for p,h in snapshot.items():need(sha(Path(p))==h,p)
    print('Captured',len(before),'original scenes',flush=True)
