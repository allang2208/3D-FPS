"""Update just the R5 receiver and its plan. No whole-catalog rewrite or unlock reset."""
from pathlib import Path
import sys,json
game=Path(__file__).resolve().parents[3]
catalog=game/'Content/ColdSteelData'
dest=Path(sys.argv[1])/'Impact_20261229'
dest.mkdir(exist_ok=True,parents=True)
option='pit_viper_venom_bite'
plan='mod_plan_ue_pit_viper2011_body_'+option
def apply(name,marker,fn):
    path=catalog/(name+'.json')
    raw=path.read_bytes()
    text=raw.decode('utf-8-sig')
    nl='\r\n' if '\r\n' in text else '\n'
    text=text.replace('\r\n','\n')
    if text.count(marker)!=1:raise RuntimeError('Ambiguous catalog location '+name)
    i=text.index(marker)
    start=text.rfind('{',0,i)
    if start<0:raise ValueError(marker)
    obj,end=json.JSONDecoder().raw_decode(text,start)
    prior=json.dumps(obj,ensure_ascii=False,indent=2)
    snapshot=dest/(name+'_before.json')
    if not snapshot.exists():snapshot.write_text(prior+'\n',encoding='utf8')
    fn(obj)
    new=json.dumps(obj,ensure_ascii=False,indent=2)
    if new==prior:return
    padding=' '*(12 if name=='gunsmith' else 2)
    text=text[:start]+new.replace('\n','\n'+padding)+text[end:]
    json.loads(text)
    if raw!=path.read_bytes():raise RuntimeError('Concurrent edit '+name)
    path.write_bytes(text.replace('\n',nl).encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf8'))
    (dest/(name+'_current.json')).write_text(new+'\n',encoding='utf8')
    print('VB05',name,obj['id'])
def receiver(item):
    if item['id']!=option or item['name']!='剧毒蛇咬':raise ValueError('receiver')
    item['effects']=[dict(text=k,benefit=1) for k in ('有效射程 +15%','后坐力 -15%','枪械稳定性 +10%')]
    item['stats']=dict(range_mult=1.15,recoil_mult=.85,stability_mult=1.1,magic_from_physical=.25)
    item['special_effects']=[
        '毒液附伤｜额外造成相当于子弹物理伤害 25% 的魔法伤害，分别计算物理防御与魔法防御。',
        '蛇咬｜子弹命中敌人时有 40% 的概率叠加 1 层中毒。',
        '毒云｜子弹击杀敌人时，在其死亡处爆开半径 5 m 的毒云，持续 8 s。范围内及随后进入的敌人获得死者生前中毒层数的 50%（向上取整），每朵毒云对同一敌人只生效一次。']
def scroll(item):
    if item['id']!=plan:raise ValueError('plan')
    item['desc']='使用后解锁 Pit Viper 2011 传说枪身「剧毒蛇咬」。子弹附加魔法伤害，命中敌人时有 40% 的概率叠加 1 层中毒，击杀时释放可传递中毒层数的毒云。'
apply('gunsmith','"id": "'+option+'"',receiver)
apply('items','"id": "'+plan+'"',scroll)
