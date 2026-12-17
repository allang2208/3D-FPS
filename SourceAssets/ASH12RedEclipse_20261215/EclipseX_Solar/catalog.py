"""Update only the Eclipse body, magazine options and their plans."""
from pathlib import Path
import re,json,shutil,os,hashlib
root=Path(__file__).resolve().parents[3]
game=root/'Content/ColdSteelData'
work=root/'Work/ASH12EclipseX_Solar_20261215'
before=work/'Previous'
before.mkdir(exist_ok=True,parents=True)
definition='ue_ash12'
option='ash12_eclipse_x_system'
plan='mod_plan_ue_ash12_body_'+option
title='蚀日 · ECLIPSE-X'
dec=json.JSONDecoder()
def dump(o,n):return json.dumps(o,ensure_ascii=False,indent=2).replace('\n','\n'+' '*n)
small='ash12_eclipse_magazine'
long='ash12_eclipse_long_magazine'
longplan='mod_plan_ue_ash12_magazine_'+long
def effects(*args):return [dict(text=t,benefit=s) for t,s in args]
def catalog(s):
    start=s.rindex('{',0,s.index('"id": "ue_ash12"'))
    row,stop=dec.raw_decode(s,start)
    opts=row['options']
    ex=next(x for x in opts['body'] if x['id']==option)
    ex.update(name=title,appearance='朱红叠甲 · 脉冲光环 · 琥珀灯窗',description='普通命中为光环蓄能，按 V 切换爆弹模式。',
        effects=effects(('物理伤害+25%',1),('射程+25%',1),('后坐力-20%',1)),
        stats=dict(physical_damage_mult=1.25,range_mult=1.25,recoil_mult=0.8),
        special_effects=["蓄能｜普通射击命中目标 15 发充满，换枪保留，能量不会衰减。","爆弹｜按 V 切换，满能量可发射 20 发。命中目标或硬表面时，在 2 米范围内额外造成单发伤害的 225%。","专属改造｜解锁蚀日托腮板和两款蚀日弹匣。后托保留，可更换 ASH-12 托腮板，仅限蚀日弹匣。"])
    mags=[x for x in opts['magazine'] if x['id'] not in (small,long)]
    for extended in (False,True):
        delta,reload=(0,5) if not extended else (5,15)
        stats=dict(mag_delta=delta,physical_damage_mult=1.05,physical_armor_penetration=.2,reload_mult=1+reload/100,empty_reload_mult=1+reload/100)
        eff=effects(('物理伤害+5%',1),('护甲穿透+20%',1),(f'换弹时间+{reload}%',-1))
        if delta:eff=effects((f'弹容量{delta:+d}',1))+eff
        if extended:
            stats['ads_percent']=.05
            eff+=effects(('开镜耗时+5%',-1))
        mags.append(dict(id=long if extended else small,name='长蚀日弹匣' if extended else '蚀日弹匣',
            description='随蚀日枪身解锁，容量 25 发。' if extended else '随蚀日枪身解锁并默认安装，容量 20 发。',
            appearance='弧面黑甲 · 琥珀光窗',effects=eff,stats=stats,special_effects=['枪身限定｜仅适配蚀日 · ECLIPSE-X。']))
    section=s[start:stop]
    for key,values in [('body',opts['body']),('magazine',mags)]:
        pos=section.index('[',section.index('"'+key+'": [',section.index('"options":')))
        _,end=dec.raw_decode(section,pos)
        section=section[:pos]+dump(values,8)+section[end:]
    return s[:start]+section+s[stop:]
def plans(s):
    for item,reference,opt,label,desc in [
        (plan,plan,option,title,'学会后可在工匠改造台安装蚀日枪身，并获得托腮板和两款专属弹匣。普通命中蓄能，按 V 切换爆弹模式。'),
        (longplan,'mod_plan_ue_m4a1_magazine_m4a1_energy_accel_ext_magazine',long,'长蚀日弹匣','学会后可在工匠改造台安装长蚀日弹匣。仅适配蚀日枪身，弹容量+5、物理伤害+5%、护甲穿透+20%、换弹时间+15%、开镜耗时+5%。')]:
        exists='"'+item+'":' in s
        at=s.index('  "'+(item if exists else reference)+'":')
        start=s.index('{',at)
        row,stop=dec.raw_decode(s,start)
        name='改造设计图·ASH-12·'+label
        row.update(id=item,name=name,icon_fallback=name,mod_option=opt,mod_option_name=label,mod_weapons=[definition],mod_scope_label='ASH-12',desc=desc)
        row['stats'][1]['value']='ASH-12'
        if exists:s=s[:start]+dump(row,2)+s[stop:]
        else:s=s[:at]+'  "'+item+'": '+dump(row,2)+',\n'+s[at:]
    return s
changes={}
def sha(b):return hashlib.sha256(b).hexdigest()
def update(name,callback):
    dest=game/name
    for attempt in range(4):
        raw=dest.read_bytes()
        old=raw.decode('utf-8-sig')
        sep='\r\n' if '\r\n' in old else '\n'
        new=callback(old.replace('\r\n','\n')).replace('\n',sep)
        if old==new:return
        target=new.encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8')
        (before/(name+'.'+sha(raw)[:16])).write_bytes(raw)
        tmp=dest.with_name(name+'.eclipse-x-solar.tmp')
        tmp.write_bytes(target)
        if dest.read_bytes()!=raw:continue
        os.replace(tmp,dest)
        changes[name]=dict(previous=sha(raw),applied=sha(target))
        (work/'changes.json').write_text(json.dumps(changes,indent=2))
        print(name,sha(raw),sha(target))
        return
    raise RuntimeError('Catalog moved: '+name)
if __name__=='__main__':
    update('gunsmith.json',catalog)
    update('items.json',plans)
