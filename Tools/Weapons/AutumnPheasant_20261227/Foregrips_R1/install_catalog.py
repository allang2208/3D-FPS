"""Enable the AP725 underbarrel slot only after its rig references and fitted parts are installed."""
from apg import *
from station import *
from copy import deepcopy
import re
receipt=read(OUT/'saved_ue.json')
if any(name not in receipt['poses'] for name in FAMILIES) or any(key not in receipt['meshes'] for key in GRIPS):
    raise RuntimeError('Incomplete 725 grip publication')
target=PROJECT/'Content/ColdSteelData/gunsmith.json'
raw=target.read_bytes()
text=raw.decode('utf-8')
nl='\r\n' if b'\r\n' in raw else '\n'
data=json.loads(text)
weapons={r['id']:r for r in data['weapons']}
gun=weapons['ue_725']
donor=weapons['ue_super90']
slot='underbarrel'
parts=deepcopy(donor['options'][slot])
desc={
    'false':'蜡面胡桃木护木，两端饰有窄金属箍。',
    'vertical_foregrip':'直筒握把侧面带有细密防滑纹，金属底座贴合护木。',
    'canted_foregrip':'握把向左下方倾斜，夹座边缘带有窄金线。',
    'tactical_vertical_foregrip':'收颈式垂直握把配金属夹座，底部圆润收边。',
    'prism_handstop':'短小棱面阻手器，底座沿胡桃木护木收弧。',
    'angled_foregrip':'贴掌的弧形握把下方留有指孔，前缘圆滑。'}
for part in parts:part['description']=desc[part['id']]
if slot in gun['options'] and gun['options'][slot]!=parts:raise RuntimeError('Parallel underbarrel change')
gun['options'][slot]=parts
if slot not in gun['allowed']:gun['allowed'].append(slot)
for entry in gun.get('traits',[]):
    if entry.get('text')=='瞄具和战术挂件各有独立底座，卸下附件时一并收起。':
        entry['text']='瞄具、战术挂件和前握把各有独立底座，随对应配件拆装。'
i=re.search(r'(?m)^    (\{)\s*"id":\s*"ue_725",',text).start(1)
old,j=json.JSONDecoder().raw_decode(text,i)
if old!=gun:
    (WORK/'Before').mkdir(exist_ok=True)
    snap=WORK/'Before/gunsmith.json'
    if not snap.exists():snap.write_bytes(raw)
    block=json.dumps(gun,ensure_ascii=False,indent=2).replace('\n',nl+'    ')
    revised=text[:i]+block+text[j:]
    json.loads(revised)
    tmp=target.with_name('gunsmith.725_foregrip.tmp')
    tmp.write_bytes(revised.encode('utf8'))
    if target.read_bytes()!=raw:raise RuntimeError('Parallel change: regenerate on latest data')
    os.replace(tmp,target)
write(OUT/'ue_725.json',gun)
print('AP725 FOREGRIPS installed',len(parts)-1)
