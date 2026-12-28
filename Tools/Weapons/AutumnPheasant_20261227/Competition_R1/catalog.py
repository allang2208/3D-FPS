"""Update only the existing 725 option and its special plan, retaining the installed key."""
from comp import *
import copy
title='725竞赛战术后托'
key='725_xuanyu'
plan_key='mod_plan_ue_725_stock_'+key
before=W/'Before'/'Catalog';before.mkdir(parents=True,exist_ok=True)
def formatted(obj,indent):
    pad=' '*indent
    return json.dumps(obj,ensure_ascii=False,indent=2).replace('\n','\n'+pad)
def publish(path,prior,after):
    if prior==after:return
    old=path.read_bytes()
    if old.decode('utf-8-sig').replace('\r\n','\n')!=prior:raise RuntimeError('Source changed '+str(path))
    dest=before/path.name
    if not dest.exists():dest.write_bytes(old)
    if b'\r\n' in old:after=after.replace('\n','\r\n')
    tmp=path.with_suffix('.725-competition.tmp')
    tmp.write_bytes(after.encode('utf-8-sig' if old.startswith(b'\xef\xbb\xbf') else 'utf8'))
    if path.read_bytes()!=old:raise RuntimeError('Source changed '+str(path))
    os.replace(tmp,path)
path=DATA/'gunsmith.json'
raw=path.read_text('utf-8-sig')
gun=next(v for v in json.loads(raw)['weapons'] if v['id']=='ue_725')
part=next(v for v in gun['options']['stock'] if v['id']==key)
new=dict(part)
new.update(name=title,description='镂空弧梁托起抛光胡桃木托腮板。深色金属框架嵌有细金线，弧形肩垫贴合托尾。',
    effects=[dict(text=t,benefit=b) for t,b in [('后坐力 -20%',1),('枪械稳定性 +20%',1),('腰射散布 -15%',1),('开镜耗时 +15%',-1)]],
    stats=dict(recoil_mult=.8,stability_mult=1.2,hip_spread_mult=.85,ads_percent=.15),special_effects=[])
old=formatted(part,10)
if raw.count(old)!=1:raise ValueError('Catalog layout changed')
p=DATA/'items.json';s=p.read_text('utf-8-sig');items=json.loads(s)
anchor='mod_plan_ue_725_barrel_725_short_barrel'
plan=copy.deepcopy(items[anchor])
plan.update(id=plan_key,name='改造设计图·'+title,mod_slot='stock',mod_option=key,mod_option_name=title,mod_slot_label='枪托',
            icon_fallback='改造设计图·'+title,desc=plan['desc'].replace('枪管栏','枪托栏').replace('短枪管',title))
for x in plan['stats']:
    if x['name']=='安装槽位':x['value']='枪托'
if plan_key in items:
    if items[plan_key]!=plan:raise RuntimeError('Existing plan differs')
else:
    needle='  "'+anchor+'": {'
    if s.count(needle)!=1:raise ValueError('Plan layout changed')
    publish(p,s,s.replace(needle,'  "'+plan_key+'": '+formatted(plan,2)+',\n'+needle))
publish(path,raw,raw.replace(old,formatted(new,10)))
write(OUT/'catalog.json',dict(option=new,plan=plan))
