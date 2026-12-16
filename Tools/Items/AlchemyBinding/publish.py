"""Change only the alchemy book's three display paths after the two dedicated assets have been saved."""
import json, os, sys, re, uuid
from pathlib import Path
root=Path(__file__).resolve().parents[3]
data=root/'Content/ColdSteelData'
art=Path(sys.argv[1])
source=art/'SourceAssets/Items/SpellbookEvildeer/20261212-Binding'
batch=art/'SpellbookEvildeer/20261212-Binding'
receipt=json.loads((batch/'import.json').read_text(encoding='utf8'))
mesh='/Game/Weapons/SpellbookEvildeer20261009/Binding20261212/SM_Alchemy_Edged.SM_Alchemy_Edged'
current='/Game/Weapons/SpellbookEvildeer20261009/Meshes/SM_Spellbook_Alchemy_Closed.SM_Spellbook_Alchemy_Closed'
if mesh not in receipt['saved']:raise RuntimeError('No dedicated mesh receipt')
icon='Icons/AlchemyBinding/ue_alchemy_spellbook.png'
catalog=data/'items.json'
old=catalog.read_bytes()
text=old.decode('utf-8-sig')
start=text.index('{',text.index('"ue_alchemy_spellbook":'))
row,length=json.JSONDecoder().raw_decode(text[start:])
fragment=text[start:start+length]
before=batch/'original_display_fields.json'
target={'world_mesh':mesh,'ue_equipment_icon_mesh':mesh,'ue_icon':icon}
for field,new in target.items():
    if row[field] not in (new,'Icons/ue_alchemy_spellbook.png' if field=='ue_icon' else current):
        raise RuntimeError('Concurrent visual asset '+field)
    fragment=re.sub('("'+field+r'"\s*:\s*)"[^"]+"',lambda m:m[1]+json.dumps(new),fragment,count=1)
if not before.exists():
    before.write_text(json.dumps({k:row[k] for k in target},indent=2),encoding='utf8')
dest=data/icon
dest.parent.mkdir(exist_ok=True)
buf=(source/dest.name).read_bytes()
if dest.exists():
    if dest.read_bytes()!=buf:raise RuntimeError('Separate icon already in use')
else:
    with dest.open('xb') as f:f.write(buf)
updated=text[:start]+fragment+text[start+length:]
if text!=updated:
    staged=catalog.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    staged.write_bytes(updated.encode('utf-8-sig' if old.startswith(b'\xef\xbb\xbf') else 'utf8'))
    if catalog.read_bytes()!=old:raise RuntimeError('Fresh catalog required, parallel edit retained')
    os.replace(staged,catalog)
(batch/'catalog.json').write_text(json.dumps(target,indent=2),encoding='utf8')
print("Updated ue_alchemy_spellbook display paths only.")
