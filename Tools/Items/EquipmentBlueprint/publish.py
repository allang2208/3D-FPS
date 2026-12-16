"""Insert just this book at the book index in the active catalog after UE asset delivery."""
import json,os,sys,uuid
from pathlib import Path
tools=Path(__file__).resolve().parent
data=tools.parents[2]/'Content/ColdSteelData'
source=Path(sys.argv[1])/'SourceAssets/Items/EquipmentBlueprint/20261212-V1'
batch=Path(sys.argv[1])/'EquipmentBlueprint/20261212-V1'
item=json.loads((tools/'item.json').read_text(encoding='utf-8'))
key=item['id']
saved=json.loads((batch/'import.json').read_text(encoding='utf8'))
if item['world_mesh'] not in saved['packages']:
    raise RuntimeError('The model is not yet available in this batch.')
icon=data/item['ue_icon']
graphic=(source/item['ue_icon']).read_bytes()
catalog=data/'items.json'
old=catalog.read_bytes()
original=old.decode('utf-8-sig')
rows=json.loads(original)
if key in rows and rows[key]!=item:
    raise RuntimeError('Definition is in use. Existing catalog retained.')
if icon.exists():
    if icon.read_bytes()!=graphic:
        raise RuntimeError('Different artwork already present. No icon was replaced.')
else:
    with icon.open('xb') as dest:
        dest.write(graphic)
if key not in rows:
    pos=original.index('  "cooking_manual": {')
    newline='\r\n' if '\r\n' in original else '\n'
    entry=json.dumps({key:item},ensure_ascii=False,indent=2)[2:-2].replace('\n',newline)
    catalog_text=original[:pos]+entry+','+newline+original[pos:]
    pending=data/('equipment-blueprint-'+uuid.uuid4().hex+'.tmp')
    pending.write_bytes(catalog_text.encode('utf-8-sig' if old.startswith(b'\xef\xbb\xbf') else 'utf8'))
    if catalog.read_bytes()!=old:
        raise RuntimeError('Concurrent edit. Reapply to the latest catalog.')
    os.replace(pending,catalog)
(batch/'catalog.json').write_text(json.dumps(dict(item=item,gameplay_tested=False),ensure_ascii=False,indent=2),encoding='utf8')
print('Published',key,'2x2',item['world_mesh'])
