"""Publish V5.1 thermal overlays and patch the two existing game records in place."""
from pathlib import Path
import hashlib, json, os, shutil, sys
tool=Path(__file__).resolve().parent
root=tool.parents[2]
catalog=root/'Content/ColdSteelData'
archive=Path('F:/FPSGAMEData/ArtProduction')/tool.parent.name/'Overheat'
work=root/'Work/QBZ191Heat_20261216'
batch=archive/'SpiralRise'
catalog_only='--catalog-only' in sys.argv
spec=json.loads((tool/'definition.json').read_bytes())
bid='qbz191_obsidian_system'
plan='mod_plan_ue_qbz191_body_'+bid
title='改造设计图·QBZ-191·'+spec['body']['name']
blueprint=dict(name=title,icon_fallback=title,mod_option_name=spec['body']['name'],desc=spec['plan_description'])
receipt={}
def record(path):
    receipt[str(path.relative_to(root))]=hashlib.sha256(path.read_bytes()).hexdigest()
def change(path,key,attrs,indent):
    raw=path.read_bytes()
    needle=('"id": "'+key+'"').encode()
    if raw.count(needle)!=1: raise ValueError('Missing or ambiguous option '+key)
    start=raw.rindex(b'{',0,raw.index(needle))
    rest=raw[start:].decode()
    row,n=json.JSONDecoder().raw_decode(rest)
    if row['id']!=key: raise RuntimeError(key)
    row.update(attrs)
    nl='\r\n' if b'\r\n' in raw else '\n'
    body=json.dumps(row,indent=2,ensure_ascii=False).replace('\n',nl+indent*' ')
    data=raw[:start]+(body+rest[n:]).encode()
    json.loads(data)
    return path,raw,data
edits=[change(catalog/'gunsmith.json',bid,spec['body'],10),change(catalog/'items.json',plan,blueprint,2)]
inputs={}
for name in ([] if catalog_only else json.loads((work/'saved.json').read_bytes())):
    if not name.startswith('/Game/Weapons/QBZ191/Obsidian20261216/Heat/'): raise ValueError(name)
    path=Path('Content')/name[6:].split('.')[0]
    for ext in ['.uasset','.uexp','.ubulk']:
        src=archive/'Author'/path.with_suffix(ext)
        dest=root/path.with_suffix(ext)
        if not src.exists() and ext!='.uasset': continue
        if not src.is_file(): raise FileNotFoundError(str(src))
        if dest.exists() and dest.read_bytes()!=src.read_bytes():raise FileExistsError(str(dest))
        inputs[src]=dest
for src,dest in inputs.items():
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():
        with dest.open('xb') as f: f.write(src.read_bytes())
    record(dest)
backup=batch/'BeforeRegistration'
backup.mkdir(parents=True,exist_ok=True)
for path,raw,data in edits:
    if data!=raw:
        if not (backup/path.name).exists(): (backup/path.name).write_bytes(raw)
        stage=path.with_suffix('.qbz191-new')
        stage.write_bytes(data)
        if raw!=path.read_bytes():raise RuntimeError('Concurrent edit, stop '+str(path))
        os.replace(stage,path)
    record(path)
for p in [tool/'definition.json']+([] if catalog_only else [work/'saved.json',work/'author.log']): shutil.copy2(p,batch/p.name)
(batch/('catalog.json' if catalog_only else 'registered.json')).write_text(json.dumps(receipt,indent=2))
print(title,*receipt,sep='\n')
