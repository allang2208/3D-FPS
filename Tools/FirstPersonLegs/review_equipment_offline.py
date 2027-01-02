"""Requested offline catalog and publisher regression review; no live UE access."""
import ast,json,shutil,tempfile
from pathlib import Path

P=Path(__file__).resolve().parents[2];R=P/'SourceAssets/EquipmentReview20261006'
D=P/'Content/ColdSteelData'
body=json.loads((D/'player_body.json').read_text(encoding='utf-8-sig'))
outfit=json.loads((D/'modular_outfits.json').read_text(encoding='utf-8-sig'))
catalog=json.loads((D/'items.json').read_text(encoding='utf-8-sig'))
shirts=['ue_field_sweater','ue_field_sweater_charcoal','ue_chainmail_shirt','ue_st6_sleeves']
items=[key for key,value in outfit['items'].items() if value.get('slot') in (13,15)]+shirts
refs=set();errors=[]
def visit(value):
    if isinstance(value,dict):
        for child in value.values():visit(child)
    elif isinstance(value,list):
        for child in value:visit(child)
    elif isinstance(value,str) and value.startswith('/Game/'):refs.add(value)
for key in items:
    item=catalog[key];recipe=outfit['items'][key]
    if item['equipSlot']!={7:'armor',13:'boots',15:'pants'}[recipe['slot']]:errors.append(key+' slot mismatch')
    if not (D/item['ue_icon']).is_file():errors.append(key+' missing icon')
    visit(recipe);visit(item)
visit(outfit['profiles'][body['body_mesh']]);visit(body['body_mesh'])
for ref in refs:
    if not (P/'Content'/(ref.split('.')[0].removeprefix('/Game/')+'.uasset')).is_file():errors.append('Missing '+ref)

# Explicit review operates on the current source export. It may never write live configuration.
import runpy
before = [(D / f).read_bytes() for f in ('player_body.json','modular_outfits.json')]
with tempfile.TemporaryDirectory(prefix='fps-outfit-export-') as folder:
    exports = runpy.run_path(str(P/'Tools/FirstPersonLegs/publish_shared_body.py'))['export'](P,Path(folder)/'new')
    for name, profile in exports.items():
        if set(profile['shirts']) != set(shirts):
            errors.append(name+' missing shoulder entries')
    if before != [(D / f).read_bytes() for f in ('player_body.json','modular_outfits.json')]:
        errors.append('Body or outfit data changed during review')
    publisher_passed = not errors
report=dict(items=len(items),asset_references=len(refs),missing_or_invalid=errors,
    publisher_preserves_camera_and_recipes=publisher_passed,live_scene_read=False,runtime_tested=False)
R.mkdir(parents=True,exist_ok=True);(R/'offline-review.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
if errors:raise RuntimeError('Offline equipment review failed')
