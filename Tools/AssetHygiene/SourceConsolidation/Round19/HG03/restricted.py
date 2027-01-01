"""Offline recipe launcher. Block Python file access outside the author inputs, output and interpreter."""
from pathlib import Path
import os,sys,runpy,json
src,out,log,recipe=map(Path,sys.argv[1:5])
sys.argv=sys.argv[4:]
allow={p.resolve() for p in (src,out,Path(sys.base_prefix),Path(sys.prefix),recipe.parent)}
inputs=set()
def guard(event,args):
    if event!='open' or isinstance(args[0],int):return
    p=Path(os.fsdecode(args[0])).absolute()
    if str(p).lower() in ('nul','nul:') or p.name.lower()=='nul':return
    if not any(p.is_relative_to(root) for root in allow):
        raise PermissionError(str(p))
    if p.is_relative_to(src) or p.is_relative_to(recipe.parent):inputs.add(str(p))
sys.addaudithook(guard)
try:runpy.run_path(str(recipe),run_name='__main__')
finally:log.write_text(json.dumps(sorted(inputs),indent=2),'utf8')
