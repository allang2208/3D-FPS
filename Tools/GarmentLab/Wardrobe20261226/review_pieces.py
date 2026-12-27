"""Assemble the last ten project references against the same staged apparel. No modification to live data."""
from pathlib import Path
import os,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
ver=os.environ['PG_REVIEW_PASS']
if ver!='ReviewR6':raise ValueError(ver)
pieces=read(batch/'PiecesR6/saved.json')
if len(pieces)!=10:raise ValueError(len(pieces))
item_path=batch/ver/'items.json'
doc=table('items')
for row in pieces.values():
    if row['change']!='display':continue
    for path in row['routes']:
        table_name,k,field=path.split('/')
        if table_name!='item' or field not in ('world_mesh','ue_equipment_icon_mesh'):raise ValueError(path)
        if doc[k][field] not in [row['source'],row['path']]:raise ValueError(k)
        doc[k][field]=row['path']
if not item_path.exists():save(item_path,doc)
stage(ver,'ReviewR5',['PiecesR6'])
f=here/'capture.py'
exec(compile(f.read_text(encoding='utf-8-sig'),str(f),'exec'),dict(__name__='__main__',__file__=str(f)))
