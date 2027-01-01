"""Isolated AKM R23 stock and plate builder with local inputs only."""
from pathlib import Path
import bpy,os,sys,json,runpy
base=Path(sys.argv[-3]).resolve(strict=True)
script=base/sys.argv[-2];art=base/sys.argv[-1]
seen=set();bad=[]
def guard(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect'):raise RuntimeError(event)
    if event!='open'or not isinstance(args[0],(str,bytes)):return
    n=os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
    if n.startswith(os.path.normcase(str(base))+'\\'):
        seen.add(os.path.relpath(n,base).replace('\\','/'));return
    if n.startswith(('d:\\','f:\\','y:\\','\\\\')):bad.append(n);raise RuntimeError(n)
sys.addaudithook(guard)
s=runpy.run_path(str(script))
s['author'](art)
if bad:raise RuntimeError(bad)
with (base/'reads.json').open('x')as f:json.dump(sorted(seen),f)
