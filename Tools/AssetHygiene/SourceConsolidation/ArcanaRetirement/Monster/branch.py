"""Create a new monster author workspace. No UE, game content writes or previous output dependency.

From the project root:
  python -B -X utf8 Tools/AssetHygiene/SourceConsolidation/ArcanaRetirement/Monster/branch.py D:/FPS3D/FPSGAME/Work/ExampleMonster MO-ROOT-CROWN-R01
"""
import sys,os,shutil,subprocess,time
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from capture import *

def clean_location(path):
    need(path.is_absolute()and path.resolve()==path and path.is_relative_to(ROOT/'Work')and not path.exists(),path)
    need((ROOT/'FPSGAME.uproject').is_file()and (ROOT/'Work').resolve()==ROOT/'Work','project root')
def open_control(base,branches):
    files=set();roots=set();seen=set()
    for ident in branches:
        for label in PLAN[ident]['source_roots']:
            path=actual(label);need(path.resolve()==path and allowed(label),label)
            if path.is_dir():roots.add(path.as_posix().casefold()+'/')
            else:files.add(path.as_posix().casefold())
    prefixes=tuple(sorted(roots));official=base.as_posix().casefold()+'/'
    py=Path(sys.base_prefix).as_posix().casefold()+'/'
    home=TOOL.as_posix().casefold()+'/'
    def guard(k,args):
        if k in ('socket.connect','os.system'):raise PermissionError(k)
        if k=='ctypes.dlopen':need(Path(args[0]).resolve()==CODEC,args[0])
        if k!='open'or not isinstance(args[0],(str,bytes)):return
        p=Path(os.path.abspath(os.fsdecode(args[0])))
        n=p.as_posix().casefold()
        if n.startswith(official):return
        if len(args)>1 and isinstance(args[1],str)and any(c in args[1]for c in ('w','x','a','+')):raise PermissionError(p)
        if n.startswith((py,home)):return
        if (n in files or n.startswith(prefixes)) and allowed(rel(p)):
            seen.add(p.as_posix());return
        raise PermissionError(p)
    sys.addaudithook(guard)
    return seen

def run(location,branches):
    path=Path(location)
    clean_location(path)
    need(branches and len(branches)==len(set(branches))and all(k in PLAN for k in branches),'select explicit, unique monster IDs')
    path.mkdir(parents=True)
    seen=open_control(path,branches)
    dump(path/'routing.json',PLAN)
    for n in ('formats.py','compose.py'):
        src=TOOL/n;target=path/n
        with src.open('rb')as a,target.open('xb')as b:shutil.copyfileobj(a,b)
        need(digest(src)==digest(target),target)
    inputs=set()
    for k in branches:
        print(time.strftime('%H:%M:%S'),'Capture',k,flush=True)
        count,pins=gather(k,path/k)
        inputs.update(json.loads((path/k/'inputs.json').read_bytes()))
        print('  registered',count,'packages and',pins,'inputs',flush=True)
    # All reads are either code, private files, or a member of the declared live roots.
    # Source alternatives queried by name may include unmatched MD5 candidates.
    need(inputs<=seen,sorted(inputs-seen)[:6])
    dump(path/'source-reads.json',dict(inputs=sorted(inputs),unmatched_import_candidates=sorted(seen-inputs)))
    with (path/'assembly.log').open('xb')as out:
        task=subprocess.run([sys.executable,'-I','-B','-X','utf8','-u','compose.py',*branches],cwd=path,
                            env=dict(os.environ,TEMP=str(path),TMP=str(path),PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1'),
                            stdout=out,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    need(task.returncode==0,(path/'assembly.log').read_text(encoding='utf8',errors='replace')[-1000:])
    for k in branches:
        base=path/k
        result=json.loads((base/'result.json').read_bytes())
        need(result['id']==k and result['owner']==PLAN[k],k)
        need(k+'/capture.json'in json.loads((base/'reads.json').read_bytes()),k)
        print(k,result['counts']['packages'],result['counts']['poses'],result['counts']['animations'],result['counts']['keyed_values'],digest(base/'result.json'),flush=True)
if __name__=='__main__':run(sys.argv[1],sys.argv[2:])
