"""725 balance and recipe. Edit only the named records and preserve old work orders."""
from base import PROJ,WORK
from pathlib import Path
import json,os,re

DATA=PROJ/'Content'/'ColdSteelData'
BEFORE=WORK/'Balance_R2'/'Before'
# M870's eight-projectile damage formula scaled by (12 / 8) * 2 for a full cartridge.
FORMULA=dict(base=264,enhanceFlat=26.4,
    attrs=[dict(key='con',base=5.28,perEnhance=2.64),dict(key='wis',base=13.2,perEnhance=3.96)],
    source='725 (12 pellets per shell, 2x M870 per pellet, Balance_R2)')
RANGE=50
COST=dict(metal_count=8,inputs=[dict(item='search_assembly_component_box',count=1)])
DESCRIPTIONS={
    'ammo_12g':'参考 LE133 00 的 12 号鹿弹。通常每发 8 颗，725 每发 12 颗。保留标准整发伤害与射程，无额外目标穿透和护甲穿透。',
    'ammo_12g_flechette':'游戏箭型弹。通常每发 8 枚，725 每发 12 枚。整发伤害为鹿弹的 90%，每枚可额外穿透 1 个目标。射程不变，不赋予穿墙或护甲穿透。'
}

def update(table,rows):
    path=DATA/(table+'.json')
    raw=path.read_bytes()
    text=raw.decode('utf8')
    nl='\r\n' if '\r\n' in text else '\n'
    for key,amend in rows.items():
        if table in ('items','combat-weapon-formulas'):
            anchor=re.search(r'(?m)^  "'+re.escape(key)+r'": (?=\{)',text)
            if not anchor:raise KeyError(key)
            start=anchor.end()
        else:
            anchor=re.search(r'(?m)^    (\{)\s*"id": "'+re.escape(key)+'",',text)
            if not anchor:raise KeyError(key)
            start=anchor.start(1)
        entry,end=json.JSONDecoder().raw_decode(text,start)
        old=json.loads(text[start:end])
        amend(entry)
        if entry==old:continue
        depth=2 if table in ('items','combat-weapon-formulas') else 4
        data=json.dumps(entry,indent=2,ensure_ascii=False).replace('\n',nl+' '*depth)
        text=text[:start]+data+text[end:]
    if text.encode('utf8')==raw:return
    BEFORE.mkdir(exist_ok=True,parents=True)
    if not (BEFORE/path.name).exists():(BEFORE/path.name).write_bytes(raw)
    tmp=path.with_suffix('.json.725r2.tmp')
    tmp.write_bytes(text.encode('utf8'))
    if raw!=path.read_bytes():raise RuntimeError('Concurrent edit in '+table)
    os.replace(tmp,path)
    print('Published',table)

def attack(item):
    next(s for s in item['stats'] if s['name']=='物理攻击')['value']=str(FORMULA['base'])

def ammo_descriptions(table):
    field='desc' if table=='items' else 'description'
    return {k:lambda item,v=v:item.update({field:v}) for k,v in DESCRIPTIONS.items()}

if __name__=='__main__':
    update('gun-assembly',{'assemble_725':lambda r:r.update(COST)})
    update('combat-weapon-formulas',{'ue_725':lambda r:r.update(FORMULA)})
    update('gunsmith',{'ue_725':lambda r:r['base'].update(damage=FORMULA['base'],effective_range=RANGE)})
    update('items',{'ue_725':attack,**ammo_descriptions('items')})
    update('ammo_types',ammo_descriptions('ammo_types'))
