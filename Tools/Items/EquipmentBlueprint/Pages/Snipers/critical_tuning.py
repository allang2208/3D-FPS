"""Apply the approved intrinsic crit and text changes without reformatting other entries."""
import json, os, re, sys
from datetime import datetime
from pathlib import Path

root=Path(__file__).resolve().parents[5]/'Content/ColdSteelData'
batch=Path(sys.argv[1])/'EquipmentBlueprint/20261215-SniperCrit'
batch.mkdir(exist_ok=True,parents=True)
names=('items','gunsmith','skills')
paths={key:root/(key+'.json') for key in names}
raw={k:p.read_bytes() for k,p in paths.items()}
text={k:b.decode('utf8') for k,b in raw.items()}
items,shop,skills=(json.loads(raw[k]) for k in names)
bonuses={'ue_svd':1.0,'ue_svch':1.0,'ue_m24':1.5}
before={}
for key,amount in bonuses.items():
    item=items[key]
    before[key]={'bonus':item.get('critDamageBonus'),'retired':item.get('innate_weakpoint_percent')}
    marker='  "'+key+'": {'
    if text['items'].count(marker)!=1: raise RuntimeError('Expected one definition: '+key)
    start=text['items'].index(marker)+len(marker)-1
    _,end=json.JSONDecoder().raw_decode(text['items'],start)
    block=text['items'][start:end]
    # All three rows use top-level catalog scalars. No instance or customization fields change.
    block=re.sub(r'("critDamageBonus":\s*)[0-9.]+',lambda m:m[1]+str(amount),block,count=1)
    block=re.sub(r',\s*"innate_weakpoint_percent":\s*[0-9.]+','',block,count=1)
    intended=dict(item,critDamageBonus=amount)
    intended.pop('innate_weakpoint_percent',None)
    if json.loads(block)!=intended: raise RuntimeError('Unexpected intrinsic schema: '+key)
    text['items']=text['items'][:start]+block+text['items'][end:]
    weapon=next(w for w in shop['weapons'] if w['id']==key)
    label='暴击伤害+'+str(round(100*amount))+'%。'
    row=next(trait for trait in weapon['traits'] if trait.get('icon')=='special' and
        (trait['text'].startswith('狙击枪暴击加成') or trait['text'].startswith('暴击伤害+')))
    before[key]['trait']=row['text']
    # Only replace the text inside this game catalog's own traits list.
    marker='"id": "'+key+'"'
    pos=text['gunsmith'].index(marker,text['gunsmith'].index('"weapons":'))
    field=text['gunsmith'].index('"traits":',pos)
    start=text['gunsmith'].index('[',field)
    traits,end=json.JSONDecoder().raw_decode(text['gunsmith'],start)
    if traits!=weapon['traits']: raise RuntimeError('Trait list changed: '+key)
    block=text['gunsmith'][start:end].replace(json.dumps(row['text'],ensure_ascii=False),json.dumps(label,ensure_ascii=False),1)
    text['gunsmith']=text['gunsmith'][:start]+block+text['gunsmith'][end:]
skill=skills['criticalStrike']
p=text['skills'].index('"criticalStrike":')
start=text['skills'].index('{',p)
_,end=json.JSONDecoder().raw_decode(text['skills'],start)
block=text['skills'][start:end]
fields=dict(description='提高暴击伤害，幸运加成常驻。枪械直击只在命中弱点时暴击，技能、固有和改造加成相加后结算一次。',
            criticalPolicy='direct-firearm-weakpoint-only-otherwise-random-or-weakpoint-once',
            sourceCriticalRule='枪械直击仅弱点暴击，弹射继承原伤害。其他攻击按原规则判定。暴击倍率等于 1 加各项暴击伤害加成之和。')
for k,v in fields.items():
    block=block.replace(json.dumps(skill[k],ensure_ascii=False),json.dumps(v,ensure_ascii=False),1)
text['skills']=text['skills'][:start]+block+text['skills'][end:]
for mastery in ('rifleMastery','pistolMastery'):
    p=text['skills'].index('"'+mastery+'":')
    start=text['skills'].index('{',p)
    _,end=json.JSONDecoder().raw_decode(text['skills'],start)
    block=text['skills'][start:end]
    old=skills[mastery]
    changes={'criticalPolicy':'direct-firearm-weakpoint-only',
             'sourceCriticalRule':'枪械直击只有命中弱点才触发暴击，固有与改造的暴击伤害和暴击技能相加。'}
    if mastery=='rifleMastery':
        changes['description']='提高步枪伤害与精神。弱点命中触发暴击，精通提供的要害伤害独立结算。'
    for k,v in changes.items():
        block=block.replace(json.dumps(old[k],ensure_ascii=False),json.dumps(v,ensure_ascii=False),1)
    text['skills']=text['skills'][:start]+block+text['skills'][end:]
stamp=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
files={}
for key,path in paths.items():
    if raw[key]==text[key].encode('utf8'):continue
    backup=batch/(key+'-before-'+stamp+'.json')
    backup.write_bytes(raw[key])
    files[key]=backup.name
for key in files:
    path=paths[key]
    temp=path.with_name(path.stem+'.'+stamp+'.tmp')
    temp.write_bytes(text[key].encode('utf8'))
    if path.read_bytes()!=raw[key]:raise RuntimeError('Concurrent update, protected '+str(path))
    os.replace(temp,path)
if files:
    (batch/('catalog-'+stamp+'.json')).write_text(json.dumps(dict(backup=files,old=before,bonus=bonuses),ensure_ascii=False,indent=2),encoding='utf8')
print('Catalog patch',stamp,list(files))
