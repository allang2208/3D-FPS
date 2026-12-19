"""Narrow insertions only. Preserve production file formatting, unknown fields and other sessions' edits."""
from pathlib import Path
import json,datetime,hashlib,copy,os,re
tool=Path(__file__).resolve().parent;project=tool.parents[1];job=project/'Work'/tool.name
data=project/'Content'/'ColdSteelData';exp=job/'Export'
receipt=json.loads((job/'ue_import.json').read_text(encoding='utf8'))
if not receipt['complete']:raise RuntimeError('Finish UE import first')
backup=job/'BeforeCatalog'/datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
backup.mkdir(parents=True,exist_ok=False)
de='ue_nightjar_n9';ammo='ammo_9';name='夜鹰 N9';img='Icons/'+de+'.png'
plan={};records={}
def digest(b):return hashlib.sha256(b).hexdigest()
def queue(rel,old,new,keys):
    plan[rel]=(old,new)
    records[rel]={'rows':keys,'before':digest(old) if old else None,'after':digest(new)}
def add(file,group,new):
    path=file+'.json';b=(data/path).read_bytes();s=b.decode('utf-8-sig')
    nl='\r\n' if '\r\n' in s else '\n'
    d=json.loads(s);bucket=d[group] if group else d
    ids={i['id']:i for i in bucket} if isinstance(bucket,list) else bucket
    rows={}
    for k,x in new.items():
        if k in ids:
            if ids[k]!=x:raise FileExistsError('Refuse to replace other record '+k)
        else:rows[k]=x
    if rows:
        if group:
            start=re.search(r'^  "'+group+r'"\s*:\s*(?=[\[{])',s,re.MULTILINE).end()
        else:start=s.index('{')
        end=json.JSONDecoder().raw_decode(s,start)[1]-1
        pos=len(s[:end].rstrip())
        text=json.dumps(list(rows.values()) if isinstance(bucket,list) else rows,ensure_ascii=False,indent=2)
        extra=nl.join(('  ' if group else '')+a for a in text.splitlines()[1:-1])
        s=s[:pos]+(',' if bucket else '')+nl+extra+s[pos:]
    queue(path,b,(b'\xef\xbb\xbf' if b.startswith(b'\xef\xbb\xbf') else b'')+s.encode('utf8'),list(new))
def original(k):return json.loads((data/(k+'.json')).read_text(encoding='utf-8-sig'))
gun=dict(id=de,name=name,fire_sound='/Game/Weapons/NightjarN9/R5/Audio/S_N9_Fire.S_N9_Fire',icon=img,ue_icon=img,
    category='weapon',weaponType='pistol',rangedType='pistol',weaponTypeTag='手枪',equipSlot='weapon',isTwoHanded=False,stack_max=1,grid_w=3,grid_h=2,type='武器',
    desc='夜鹰 N9 采用深蓝色金属套筒和胡桃木握把。使用 9 毫米弹药，弹匣容量 15 发。轻快的半自动手枪，适合连续点射。可装入主手或副手。',
    innate_armor_penetration=.1,gunsmith_base_mag=15,stats=[dict(name='物理攻击',value='24'),dict(name='弹匣容量',value='15')])
add('items',None,{de:gun})
duration=lambda role:receipt['clips']['A_N9_'+role][1]
base=dict(ammo_item_id=ammo,mag_size=15,ads_smooth=16.6,recoil=73,camera_shake=90,fire_interval=60./462.,reload_time=duration('reload'),empty_reload_time=duration('reload_empty'),
    damage=24,bullet_speed=375,effective_range=45,spread_mult=1.,stability_mult=1.,automatic=False)
def part(id,name,desc,stats={},effects=[]):
    return dict(id=id,name=name,description=desc,stats=stats,effects=[dict(text=s,benefit=b) for s,b in effects],special_effects=[])
options=dict(trigger=[part('false','标准扳机','原厂半自动扳机，每次按下发射一发。'),
    part('nightjar_match_trigger','竞赛扳机','回弹更快，连续点射时更难控制枪口。',dict(fire_interval_mult=.85,recoil_mult=1.1),[('射击间隔-15%',1),('后坐力+10%',0)])])
traits=[dict(icon='mechanic',text='半自动，使用 9 毫米弹药，每匣 15 发。'),dict(icon='special',text='末发后套筒锁定，空仓换弹时由左手拉动套筒复进。'),dict(icon='neutral',text='可单持、双持或作为副手武器。')]
add('gunsmith','weapons',{de:dict(id=de,model='NightjarN9',name=name,allowed=list(options),inherit_common_options=False,options=options,base=base,traits=traits)})
formula=dict(original('combat-weapon-formulas')['ue_pit_viper2011'])
formula.update(source='Nightjar_R5_20261217',base=round(float(formula['base'])*24./22.,3))
add('combat-weapon-formulas',None,{de:formula})
profiles=original('modular_outfits')['profiles'];rows={}
for side,o in receipt['profiles'].items():
    if side=='DE13':
        ref=profiles['/Game/Weapons/DesertEagle/R12/Single/SK_DE50_Manny.SK_DE50_Manny']
        rows[o['mesh']]=dict(ref,hide_source_materials=o['hide'],native_bare_arms=True)
        continue
    suffix='M1911'+('' if side=='Single' else '_'+side)
    ref=next(v for k,v in profiles.items() if '/PitViper2011/' in k and v['rig_profile']==suffix)
    rows[o['mesh']]=dict(ref,hide_source_materials=o['hide'],native_bare_arms=True)
add('modular_outfits','profiles',rows)
a=json.loads((exp/'Assembly'/'parts.json').read_text(encoding='utf8'))
old=next(o for o in original('gun-assembly')['recipes'] if o['output']=='ue_pit_viper2011')
key='assemble_nightjar_n9'
add('gun-assembly','recipes',{key:dict(old,id=key,output=de,body_position=a['body']['target'],body_mesh=a['body']['mesh'],parts=a['parts'],calibration_seconds=35.0)})
icon_path=data/img
b=icon_path.read_bytes() if icon_path.exists() else None
png=(exp/(de+'.png')).read_bytes()
if b and b!=png:raise FileExistsError(img)
queue(img,b,png,[de])
for rel,(old,new) in plan.items():
    if old==new:continue
    path=data/rel
    if old is not None:
        dest=backup/rel;dest.parent.mkdir(exist_ok=True,parents=True);dest.write_bytes(old)
    if (path.read_bytes() if path.exists() else None)!=old:raise RuntimeError('Concurrent edit: '+rel)
    pending=path.with_name(path.name+'.n9-'+str(os.getpid())+'.tmp')
    with pending.open('xb') as f:f.write(new)
    os.replace(pending,path)
    print('installed',rel)
(job/'catalog.json').write_text(json.dumps(dict(backup=str(backup),records=records),indent=2),encoding='utf8')
