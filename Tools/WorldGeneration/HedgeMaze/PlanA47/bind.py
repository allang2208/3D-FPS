"""Patch the existing production catalog on an isolated copy, with a reversible manifest."""
from pathlib import Path
import hashlib,json
here=Path(__file__).resolve().parent
root=here.parents[3]
stage=root/'Work/HedgeMazeCamp/A47Stage'
batch=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA47')
catalog='Content/ColdSteelData/hedgemaze_catalog.json'
doc=(batch/'Before'/catalog).read_bytes()
if (root/catalog).read_bytes()!=doc:raise RuntimeError('Catalog is being edited')
newline=b'\r\n' if b'\r\n' in doc else b'\n'
source=json.loads(doc)
changes={}
for kind,marker in [('meshes','sundial_arch_header'),('materials','lantern_lit')]:
    values=json.loads((batch/(kind+'.json')).read_text())
    changes[kind]=values
    extra=b''
    for key,path in values.items():
        prefix=b'    "'+key.encode()+b'": '
        update=prefix+json.dumps(path).encode()
        if key in source[kind]:
            old=prefix+json.dumps(source[kind][key]).encode()
            if doc.count(old)!=1:raise RuntimeError('Ambiguous key '+key)
            doc=doc.replace(old,update)
        else:extra+=update+b','+newline
    token=b'    "'+marker.encode()+b'": '
    if doc.count(token)!=1:raise RuntimeError(marker)
    doc=doc.replace(token,extra+token)
old=b'"centerpiece": "obelisk_braziers"'
anchor=b'      "HISM_StoneObelisk": {'
if doc.count(old)!=1 or doc.count(anchor)!=1:raise RuntimeError("Unexpected theme or foot mapping")
doc=doc.replace(old,b'"centerpiece": "sundial_hero"')
doc=doc.replace(anchor,b'      "HISM_ObsidianSundial": {"feet": [[0, 0, 191, 191]], "round": true, "fill": 0.27},'+newline+anchor)
roster=json.loads(doc)['theme_rooms']
if next(item for item in roster if item['id']=='HM_Theme_ObsidianSundial')['centerpiece']!='sundial_hero':
    raise RuntimeError('Existing sundial theme not found')
changes['theme_rooms']=roster
(stage/catalog).write_bytes(doc)
changes['sha256']=hashlib.sha256(doc).hexdigest()
(batch/'bindings.json').write_text(json.dumps(changes,indent=2))
print('HM47 bound',len(changes['meshes']),len(changes['materials']))
