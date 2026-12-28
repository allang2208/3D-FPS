"""Install common gun options only after the R2 packages have been saved."""
from paths import *
from copy import deepcopy
import re
target=PROJECT/'Content/ColdSteelData/gunsmith.json'
raw=target.read_bytes()
cfg=json.loads(raw)
guns={row['id']:row for row in cfg['weapons']}
weapon=guns['ue_725']
donor=guns['ue_super90']
if not (SOURCE/'saved_ue.json').exists():raise RuntimeError('Finish asset import before enabling the fittings')
def options(slot,names,factory,desc):
    source={o['id']:o for o in donor['options'][slot]+cfg['common_options'][slot]}
    out=[dict(id='false',name=factory,description=desc,effects=[],stats={},special_effects=[])]
    for name in names:
        part=deepcopy(source[name])
        if name=='holographic':part['description']='环形分划全息瞄准镜，配烤蓝钢底座和金色镶线。'
        out.append(part)
    return out
parts=weapon['options']
parts['optic']=options('optic',['panoramic_red_dot','holographic','eoth_holographic','prism_scope_2x','kv_scope_4x','lpvo_1_6x','thermal_scope'],'原厂珠状准星','烤蓝瞄准肋前端嵌有浅色珠状准星。')
parts['tactical']=options('tactical',['flashlight','laser','blessed_laser'],'无战术挂件','保留原厂上下双管和胡桃木护木。')
weapon['allowed']=list(dict.fromkeys(['optic','tactical',*weapon['allowed']]))
weapon['inherit_common_options']=False
weapon['options']={k:parts[k] for k in weapon['allowed']}
note='瞄具和战术挂件各有独立底座，卸下附件时一并收起。'
if all(t.get('text')!=note for t in weapon['traits']):weapon['traits'].append(dict(icon='neutral',text=note))
text=raw.decode('utf8')
begin=re.search(r'(?m)^    (\{)\s*"id": "ue_725",',text).start(1)
old,end=json.JSONDecoder().raw_decode(text,begin)
if old!=weapon:
    before=WORK/'gunsmith.before.json'
    if not before.exists():before.write_bytes(raw)
    line='\r\n' if b'\r\n' in raw else '\n'
    data=json.dumps(weapon,ensure_ascii=False,indent=2).replace('\n',line+'    ')
    new=(text[:begin]+data+text[end:]).encode('utf8')
    tmp=target.with_name('gunsmith.json.ap725R2.tmp')
    tmp.write_bytes(new)
    if raw!=target.read_bytes():raise RuntimeError('Shared file changed. Re-run on the new catalog.')
    os.replace(tmp,target)
import shutil
for icon in (SOURCE/'FramedFirearms').glob('ue_725_*_false.png'):
    shutil.copy2(icon,PROJECT/'Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms'/icon.name)
write(SOURCE/'catalog_725.json',weapon)
print('725 optic / tactical / reload_device options installed')
