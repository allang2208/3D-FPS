"""Install only the AP725 rows. Preserve unrelated edits and the original option IDs."""
import re,shutil
from copy import deepcopy
from base725 import *
data=PROJ/'Content'/'ColdSteelData'
back=WORK/'Before'
back.mkdir(exist_ok=True)
out=SOURCE/'catalog'
out.mkdir(exist_ok=True)
receipt=read(SOURCE/'saved_ue.json')
base=receipt['base']
variant=receipt['assets'][0]
short='725_short_barrel'
speed=1.10
barrels=[
    dict(id='false',name='原厂长枪管',description='上下双管通体烤蓝，细长的瞄准肋末端嵌着一枚黄铜准星。',effects=[],stats={},special_effects=[]),
    dict(id=short,name='短枪管',description='上下双管在护木前收短，保留烤蓝表面、镀金口沿和黄铜准星。',effects=[
        dict(text='腰射散布 -50%',benefit=1),dict(text='开镜耗时 -35%',benefit=1),
        dict(text='后坐力 +25%',benefit=-1),dict(text='枪械稳定性 -15%',benefit=-1),
        dict(text=f'换弹耗时 {(1/speed-1)*100:.1f}%',benefit=1)],
        stats=dict(hip_spread_mult=.5,ads_percent=-.35,recoil_mult=1.25,stability_mult=.85,reload_mult=1/speed,empty_reload_mult=1/speed),
        special_effects=[])
]
def replace_file(name,update):
    f=data/name
    raw=f.read_bytes()
    text=raw.decode('utf8')
    eol='\r\n' if '\r\n' in text else '\n'
    revised=update(text,eol)
    if text==revised:return
    json.loads(revised)
    snap=back/name
    if not snap.exists():snap.write_bytes(raw)
    tmp=f.with_name(name+'.ap725_short.tmp')
    tmp.write_bytes(revised.encode('utf8'))
    if f.read_bytes()!=raw:raise RuntimeError('Parallel edit in '+name+'; rerun against latest data')
    os.replace(tmp,f)
def formatted(row,nl,pad):
    return json.dumps(row,ensure_ascii=False,indent=2).replace('\n',nl+pad)
def guns(text,nl):
    for name,value in [('slots','barrel'),('categories','枪管'),('defaults','原厂长枪管')]:
        start=re.search(r'(?m)^  "'+name+r'": (\[)',text).start(1)
        seq,end=json.JSONDecoder().raw_decode(text,start)
        if value not in seq:
            seq.append(value)
            text=text[:start]+formatted(seq,nl,'  ')+text[end:]
    start=re.search(r'(?m)^    (\{)\s*"id": "ue_725",',text).start(1)
    row,end=json.JSONDecoder().raw_decode(text,start)
    if 'barrel' not in row['allowed']:row['allowed'].append('barrel')
    row['options']['barrel']=barrels
    write(out/'ue_725.json',row)
    return text[:start]+formatted(row,nl,'    ')+text[end:]
def plans(text,nl):
    catalog=json.loads(text)
    template=catalog['mod_plan_ue_m1911_reargrip_m1911_deadeye_grip']
    entries={}
    for key,slot,opt,title in [('barrel','枪管',short,'短枪管'),('reload_device','装填装置','725_fast_load','双联快速装填')]:
        pid='mod_plan_ue_725_'+key+'_'+opt
        row=deepcopy(template)
        name='改造设计图·725·'+title
        row.update(id=pid,name=name,mod_slot=key,mod_option=opt,mod_option_name=title,mod_slot_label=slot,
                   mod_scope_label='725双管散弹枪',mod_weapons=['ue_725'],icon_fallback=name,
                   desc=f'725双管散弹枪专属的特殊改造设计图。在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台{slot}栏的「{title}」。已学会的设计图可在商店出售。',
                   stats=[dict(name='改造档位',value='特殊改造'),dict(name='适用武器',value='725双管散弹枪'),dict(name='安装槽位',value=slot)])
        entries[pid]=row
        if pid in catalog:
            if catalog[pid]!=row:raise RuntimeError('Existing blueprint '+pid+' differs')
            continue
        at=text.index('  "mod_plan_ue_m1911_reargrip_m1911_deadeye_grip": {')
        text=text[:at]+'  "'+pid+'": '+formatted(row,nl,'  ')+','+nl+text[at:]
    write(out/'plans.json',entries)
    return text
def outfits(text,nl):
    # Duplicate just the per-rig bindings, including the alternate avatar's arm masks.
    matches=list(re.finditer(r'(?m)^( +)"'+re.escape(base)+r'": (\{)',text))
    for match in reversed(matches):
        _,end=json.JSONDecoder().raw_decode(text,match.start(2))
        newkey=match[1]+'"'+variant+'": '
        if text[end:].startswith(','+nl+newkey): continue
        text=text[:end]+','+nl+newkey+text[match.start(2):end]+text[end:]
    return text
for thumb in (SOURCE/'FramedFirearms').glob('ue_725_*.png'):
    # Existing deployed icons belong to the current framed release (Icons_R2).
    target=data/'AttachmentIcons20260913/FramedFirearms'/thumb.name
    if not target.exists():shutil.copy2(thumb,target)
replace_file('modular_outfits.json',outfits)
replace_file('items.json',plans)
replace_file('gunsmith.json',guns)
print('AP725_SHORT installed barrel, plans and outfit bindings')
