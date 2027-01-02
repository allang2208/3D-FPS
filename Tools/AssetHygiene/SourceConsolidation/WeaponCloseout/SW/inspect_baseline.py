"""Capture existing author controls once without opening historical V80 or V81 derivatives."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from inspect_chain import *
def reference():
    src=read(ROOT/INDEX)
    d=WORK/'Approved';d.mkdir(parents=True,exist_ok=False)
    known={}
    def bind(p,n,target=None):
        q=d/(target or p)
        if q.exists():need(sha(q)==n,q);return
        q.parent.mkdir(parents=True,exist_ok=True)
        need((ROOT/p).resolve()==ROOT/p,p)
        shutil.copyfile(ROOT/p,q)
        need(sha(q)==n,q)
        known[p.as_posix()]=n
    solver=HERE/'isolated_inspect.py'
    bind(solver.relative_to(ROOT),sha(solver))
    original={}
    for phase in ('V82','V85'):
        for long in (False,True):
            tag=phase+'_'+('LongGrip'if long else'Standard')
            blend,media,profile=branch_info(phase,long)
            record=src['sources'][blend.relative_to('SourceAssets').as_posix()]
            bind(blend,record['sha256'])
            r=Path('SourceAssets')/record['recipe']
            bind(r,record['recipe_sha256'])
            for _,im,_,_ in json.loads(zlib.decompress((ROOT/r).read_bytes()))['images']:
                bind(Path('SourceAssets')/im,Path(im).stem)
            for n in record['dependencies']:
                data=src['shared'][n]
                bind(Path('SourceAssets')/data['source'],data['sha256'],Path('SourceAssets')/n)
            log=d/(tag+'.log')
            summary=d/(tag+'.json')
            cmd=[BLENDER,'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','2','--python-exit-code','12','-P',d/pct(solver),'--',d/blend,summary]
            with log.open('xb')as f:
                proc=subprocess.run(list(map(str,cmd)),cwd=d,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'),stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
            if proc.returncode:raise RuntimeError(log.read_text(encoding='utf8',errors='replace')[-1260:])
            result=read(summary)['result']
            original[tag]=dict(report=result,fbx=fbx(ROOT/media),path=media.as_posix(),sha256=sha(ROOT/media))
            print(tag,result,flush=True)
    dump(d/'controls.json',dict(inputs=known,branches=original))
if __name__=='__main__':reference()
