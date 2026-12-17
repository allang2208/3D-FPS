"""Update only the Eclipse body, magazine options and their plans."""
from pathlib import Path
import re,json,shutil,os,hashlib
root=Path(__file__).resolve().parents[3]
game=root/'Content/ColdSteelData'
work=root/'Work/ASH12EclipseX_Fit_20261215'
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
def plans(s):
    for key,desc in [(plan,'学会蚀日 · ECLIPSE-X 后，同步解锁蚀日托腮板、蚀日弹匣和长蚀日弹匣。普通命中蓄能，按 V 切换爆弹模式。'),
                     (longplan,'旧版专属设计图。解锁蚀日枪身即获得长蚀日弹匣，已解锁时可将图纸出售。')]:
        k=s.index('  "'+key+'":')
        a=s.index('{',k)
        item,end=dec.raw_decode(s,a)
        item['desc']=desc
        s=s[:a]+dump(item,2)+s[end:]
    return s
def catalog(s):
    for key in [option,small,long]:
        a=s.rindex('{',0,s.index('"id": "'+key+'"'))
        item,end=dec.raw_decode(s,a)
        if key==option:
            item['special_effects']=[('专属改造｜解锁蚀日托腮板和两款蚀日弹匣。后托保留，可更换 ASH-12 托腮板，仅限蚀日弹匣。' if line.startswith('专属改造｜') else line) for line in item['special_effects']]
        else:
            item['description']='随蚀日枪身解锁并默认安装，容量 20 发。' if key==small else '随蚀日枪身解锁，容量 25 发。'
        s=s[:a]+dump(item,10)+s[end:]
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
        tmp=dest.with_name(name+'.eclipse-x-fit.tmp')
        tmp.write_bytes(target)
        if dest.read_bytes()!=raw:continue
        os.replace(tmp,dest)
        changes[name]=dict(previous=sha(raw),applied=sha(target))
        (work/'changes.json').write_text(json.dumps(changes,indent=2))
        print(name,sha(raw),sha(target))
        return
    raise RuntimeError('Catalog moved: '+name)
update('gunsmith.json',catalog)
update('items.json',plans)
