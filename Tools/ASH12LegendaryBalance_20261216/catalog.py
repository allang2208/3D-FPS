"""Apply one coherent release to the three ASH-12 options without touching adjacent entries."""
from pathlib import Path
import hashlib,json,os,runpy,tempfile
root=Path(__file__).resolve().parents[2]
work=root/'Work/ASH12LegendaryBalance_20261216'
work.mkdir(parents=True,exist_ok=True)
live=root/'Content/ColdSteelData/gunsmith.json'
rose=json.loads((root/'Tools/ASH12RoseLine_20261215/Passive/roseline.json').read_text(encoding='utf-8'))
solar=runpy.run_path(str(root/'SourceAssets/ASH12RedEclipse_20261215/EclipseX_Solar/catalog.py'))
raw=live.read_bytes()
codec='utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8'
text=raw.decode(codec)
nl='\r\n' if '\r\n' in text else '\n'
original=json.loads(text)
def ash(data):
    row,=[r for r in data['weapons'] if r['id']=='ue_ash12']
    return row
def option(weapon,slot,key):
    opt,=[r for r in weapon['options'][slot] if r['id']==key]
    return opt
def sha(data):return hashlib.sha256(data).hexdigest()
source=ash(json.loads(solar['catalog'](text)))
weapon=ash(original)
if weapon['base']['mag_size']!=20:raise ValueError('Unexpected ASH-12 base capacity')
before={}
after={}
edits=[]
for slot,key,fields in (
    ('body','ash12_eclipse_x_system',('effects','stats','special_effects')),
    ('magazine','ash12_eclipse_magazine',('effects','stats','description')),
    ('body','ash12_roseline_system',('effects','stats','description','special_effects'))):
    row=option(weapon,slot,key)
    src=rose if key=='ash12_roseline_system' else option(source,slot,key)
    start=text.rindex('{',0,text.index('"id": "'+key+'"'))
    old,end=json.JSONDecoder().raw_decode(text,start)
    if old!=row:raise RuntimeError('Catalog entry no longer matches '+key)
    before[key]=old
    for field in fields:row[field]=src[field]
    after[key]=row
    indent=text[text.rfind('\n',0,start)+1:start]
    replacement=json.dumps(row,ensure_ascii=False,indent=2).replace('\n',nl+indent)
    edits.append((start,end,replacement))
for start,end,value in sorted(edits,reverse=True):
    text=text[:start]+value+text[end:]
# Serialize only these objects. Refuse a write if even one unrelated JSON value would change.
if json.loads(text)!=original:raise ValueError('Unrelated catalog change')
target=text.encode(codec)
if raw!=target:
    (work/('gunsmith.'+sha(raw)[:16]+'.json')).write_bytes(raw)
    with tempfile.NamedTemporaryFile(dir=live.parent,delete=False,prefix='ash12-balance-',suffix='.tmp') as temp:
        temp.write(target)
    if live.read_bytes()!=raw:raise RuntimeError('Concurrent catalog edit; live file untouched')
    os.replace(temp.name,live)
report=dict(path=live.relative_to(root).as_posix(),previous=sha(raw),published=sha(target),
            weapons=len(original['weapons']),before=before,after=after)
(work/'catalog.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(report['weapons'],'weapons',len(edits),'entries',report['published'])
