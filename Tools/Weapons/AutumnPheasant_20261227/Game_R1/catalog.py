"""Publish the 725 game rows without serializing other entries or touching player saves."""
import copy,shutil,os,re
from base import *
from balance_r2 import FORMULA, RANGE, COST
DATA=PROJ/'Content'/'ColdSteelData'
weapon='ue_725'
label='725双管散弹枪'
icon='Icons/ue_725.png'
recipe='assemble_725'
plan='craft_plan_'+recipe
fixture=WORK/'Before'
fixture.mkdir(exist_ok=True)
def opened(table):
    file=DATA/(table+'.json')
    raw=file.read_bytes()
    if not (fixture/file.name).exists():(fixture/file.name).write_bytes(raw)
    return raw,raw.decode('utf8').replace('\r\n','\n')
def prefixed(obj,space):
    return json.dumps(obj,ensure_ascii=False,indent=2).replace('\n','\n'+' '*space)
def insert(text,anchor,record,depth,key=None):
    offset=text.index(anchor)
    row=(json.dumps(key,ensure_ascii=False)+': ' if key else '')+prefixed(record,depth)
    return text[:offset]+' '*depth+row+',\n'+text[offset:]
def save(table,raw,text):
    file=DATA/(table+'.json')
    if b'\r\n' in raw:text=text.replace('\r\n','\n').replace('\n','\r\n')
    json.loads(text.lstrip('\ufeff'))
    if raw==text.encode('utf8'):return
    staging=file.with_name(file.name+'.ap725.tmp')
    staging.write_bytes(text.encode('utf8'))
    if file.read_bytes()!=raw:raise RuntimeError('Concurrent edit, retry '+table)
    os.replace(staging,file)
    print('Published',table)
def objrow(table,key,prior,record):
    raw,text=opened(table)
    if key not in json.loads(raw):
        save(table,raw,insert(text,'  "'+prior+'": {',record,2,key))
def listrow(table,group,prior,record):
    raw,text=opened(table)
    if not any(r['id']==record['id'] for r in json.loads(raw)[group]):
        save(table,raw,insert(text,'    {\n      "id": "'+prior+'",',record,4))
quick=dict(id='725_fast_load',name='双联快速装填',description='两枚弹壳在掌中并排贴合，铜色弹底朝向掌心。',
           effects=[dict(text='换弹耗时 -29%',benefit=1),dict(text='空仓换弹 -38%',benefit=1)],
           stats=dict(reload_mult=130/182,empty_reload_mult=134/216),
           special_effects=['双联装填｜空仓时两发同时入膛。只缺一发或仅剩一发备弹时，改为单发装填。'])
standard=dict(id='false',name='逐发装填',description='保留原厂双管与抛壳结构。',effects=[],stats={},special_effects=[])
smith=dict(id=weapon,model='725',name=label,toughness_damage=True,toughness_range_limited=True,
           inherit_common_options=False,allowed=['reload_device'],
           base=dict(ammo_item_id='ammo_12g',mag_size=2,ads_smooth=9.0,recoil=310,camera_shake=120,spread_mult=1.12,
                     fire_interval=.18,reload_time=182/60,empty_reload_time=216/60,damage=FORMULA["base"],bullet_speed=380,effective_range=RANGE,stability_mult=1),
           options=dict(reload_device=[standard,quick]),
           traits=[dict(icon='special',text='按 V 切换单发与双管齐射。仅余一发时，齐射也只发射一发。'),
                   dict(icon='neutral',text='折开双管退壳，按空位补入一发或两发。')])
items=read(DATA/'items.json')
gun=copy.deepcopy(items['ue_m870'])
gun.update(id=weapon,name=label,fire_sound=ROOT+'/Audio/S_725_shot_1.S_725_shot_1',icon=icon,ue_icon=icon,
           stats=[dict(name='物理攻击',value=str(FORMULA['base'])),dict(name='弹匣容量',value='2')],
           desc='上下排列的双管配着打蜡胡桃木枪托，银色机匣上刻有飞雉与卷叶纹。使用12号弹药，按 V 切换单发与双管齐射。')
shutil.copy2(SOURCE/'ue_725.png',DATA/icon)
for f in (SOURCE/'FramedFirearms').glob('*.png'):
    shutil.copy2(f,DATA/'AttachmentIcons20260913'/'FramedFirearms'/f.name)
raw,text=opened('modular_outfits')
master='/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416.SK_M4_FoldingSights_HK416'
new=ROOT+'/'+SK+'.'+SK
if new not in text:
    def profile(m):
        i=m.end()
        original=json.JSONDecoder().raw_decode(text,i)[0]
        original['hide_source_materials']=[1,2,3]
        return m[1]+'"'+new+'": '+prefixed(original,len(m[1]))+',\n'+m[0]
    text=re.sub(r'^( +)"'+re.escape(master)+r'": ',profile,text,flags=re.M)
    if new not in text:raise RuntimeError(master)
    save('modular_outfits',raw,text)
objrow('combat-weapon-formulas',weapon,'ue_m870',FORMULA)
listrow('gunsmith','weapons','ue_m870',smith)
objrow('items',weapon,'ue_m870',gun)
if (SOURCE/'assembly_saved.json').exists():
    craft=copy.deepcopy(next(r for r in read(DATA/'gun-assembly.json')['recipes'] if r['id']=='assemble_m870'))
    craft.update(read(SOURCE/'assembly.json'))
    craft.update(id=recipe,output=weapon,**COST)
    listrow('gun-assembly','recipes','assemble_m870',craft)
    ref='craft_plan_assemble_m870'
    plate=copy.deepcopy(items[ref])
    plate.update(id=plan,name='制作图纸·'+label,craft_output=weapon,craft_recipe=recipe,craft_icon=icon,
        craft_plate=max(x.get('craft_plate',0) for x in items.values() if isinstance(x,dict))+1,
        desc='灰白绳封装的725双管散弹枪制作图纸。在背包中右键使用，消耗一卷，将图纸记入图册并解锁枪械装配台的对应配方。已学会的图纸可在任意商店出售。')
    objrow('items',plan,ref,plate)
