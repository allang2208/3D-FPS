from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
ver='Release'
if os.environ['PG_REVIEW_PASS']!=ver:raise RuntimeError(ver)
if not (batch/'PropsR7/complete.json').is_file():
    raise RuntimeError('Not yet built')
proof=read(batch/'PropsR7/complete.json')
latest=read(batch/'PropsR7/saved.json') if proof['adopted'] else {}
base=read(batch/'ReviewR6/items.json')
for prop in latest.values():
    for path in prop['routes']:
        category,k,field=path.split('/')
        if category!='item' or base[k][field]!=prop['source']:raise RuntimeError(path)
        base[k][field]=prop['path']
save(batch/ver/'items.json',base)
stage(ver,'ReviewR6',[])
f=here/'capture.py'
exec(compile(f.read_text(encoding='utf-8-sig'),str(f),'exec'),dict(__name__='__main__',__file__=str(f)))
