"""Open only staged inputs from the job. The host Python and Blender may supply standard libraries."""
import os,sys,runpy,json
from pathlib import Path
base=Path.cwd().resolve()
script=Path(sys.argv[sys.argv.index('--')+1]).resolve()
sys.argv=sys.argv[sys.argv.index('--')+1:]
sys.path.insert(0,str(script.parent))
sys.dont_write_bytecode=True
if not script.is_relative_to(base):raise PermissionError(script)
seen=set();denied=[]
def guard(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect'):raise PermissionError(event)
    if event!='open'or not isinstance(args[0],(str,bytes)):return
    p=Path(os.fsdecode(args[0])).resolve()
    if p.drive.upper()==r'\\.\NUL':return
    if p.is_relative_to(base):seen.add(p.relative_to(base).as_posix())
    elif p.drive.upper()in ('D:','F:','Y:')or p.drive.startswith('\\\\'):
        denied.append(str(p));raise PermissionError(p)
sys.addaudithook(guard)
try:runpy.run_path(str(script),run_name='__main__')
finally:
    if denied:raise PermissionError(denied)
    with (base/(script.stem+'-reads.json')).open('x',encoding='utf8')as fp:
        json.dump(dict(files=sorted(seen),denied=denied),fp,ensure_ascii=False,indent=1)
