"""Publish scoped catalog changes; use the shared stock identities and their tiers."""
from paths725 import *
from copy import deepcopy
import re,shutil
data=ROOT/'Content/ColdSteelData'
before=WORK/'Before'
before.mkdir(exist_ok=True)
catalog=OUT/'Catalog'
catalog.mkdir(exist_ok=True)
batch=read(OUT/'published_ue.json')
if not all(o in batch['rears'] for o in OPTS) or not all(h in batch['bodies'] for h in HOSTS):
    raise RuntimeError('Finish AP725 asset authoring before enabling these parts.')
def publish(name,change):
    path=data/name
    raw=path.read_bytes()
    text=raw.decode('utf8')
    nl='\r\n' if '\r\n' in text else '\n'
    new=change(text,nl)
    if text==new:return
    json.loads(new)
    snap=before/name
    if not snap.exists():snap.write_bytes(raw)
    tmp=path.with_name(name+'.ap725_furniture.tmp')
    tmp.write_bytes(new.encode('utf8'))
    if path.read_bytes()!=raw:raise RuntimeError('Shared data changed. Rerun on the current catalog.')
    os.replace(tmp,path)
def fmt(row,nl,pad):
    return json.dumps(row,indent=2,ensure_ascii=False).replace('\n',nl+pad)
def gun(text,nl):
    guns={r['id']:r for r in json.loads(text)['weapons']}
    row=guns['ue_725']
    source={o['id']:o for o in guns['ue_super90']['options']['stock']}
    if 'stock' not in row['allowed']:row['allowed'].append('stock')
    changes=[
        dict(id='false',name='原厂枪托',description='蜡面胡桃木枪托，尾端包覆银边和黑色底垫。',effects=[],stats={},special_effects=[]),
        dict(id='725_stockless',name='无托',description='胡桃木握把沿掌缘收拢，尾端饰以弧形金属嵌片。',effects=[
            dict(text='腰射散布 -25%',benefit=1),
            dict(text='开镜耗时 -25%',benefit=1),
            dict(text='后坐力 +40%',benefit=-1),
            dict(text='枪械稳定性 -50%',benefit=-1)],
            stats=dict(hip_spread_mult=.75,ads_percent=-.25,recoil_mult=1.40,stability_mult=.5),special_effects=[]),
        dict(id='725_xuanyu',name='玄羽竞赛后托',description='镂空弧梁上方悬置胡桃木托腮板，肩垫向内收弧。',effects=[],stats={},special_effects=[])]
    surfaces={
        'skeleton':'双梁骨架后托，前端配黑色环座和银灰连接杆。',
        'core_stock':'镂空斜撑与轻型肩垫相连，前端套有金边护圈。',
        'qr_performance':'宽托腮板下方是三角形开口，尾端带细纹肩垫。',
        'tactical_telescopic':'枪灰色伸缩套筒刻有档位标记，配弧形托腮板。',
        'legendary_adjustable_tactical_stock':'香槟色支架配红色嵌片，前端贴合短尾座。'}
    for name,desc in surfaces.items():
        item=deepcopy(source[name])
        item['description']=desc;changes.append(item)
    row['options']['stock']=changes
    write(catalog/'ue_725.json',row)
    start=re.search(r'(?m)^    (\{)\s*"id": "ue_725",',text).start(1)
    _,end=json.JSONDecoder().raw_decode(text,start)
    return text[:start]+fmt(row,nl,'    ')+text[end:]
def plans(text,nl):
    # Existing V5 plan uses the shared wildcard. Performance uses a weapon allowlist.
    key='mod_plan_shared_stock_qr_performance'
    start=text.index('  "'+key+'": {')+len('  "'+key+'": ')
    row,end=json.JSONDecoder().raw_decode(text,start)
    allowed=row['mod_weapons']
    if 'ue_725' not in allowed and '*' not in allowed:allowed.append('ue_725')
    write(catalog/'performance_plan.json',row)
    return text[:start]+fmt(row,nl,'  ')+text[end:]
def outfits(text,nl):
    # Copy the long/short per-avatar bindings to the rear-free rig twins.
    for src,k in zip(('SK_725_Manny','SK_725_Manny_Short'),HOSTS):
        path=PKG+'/'+src+'.'+src
        carrier=batch['bodies'][k]
        for m in reversed(list(re.finditer(r'(?m)^( +)"'+re.escape(path)+r'": (\{)',text))):
            _,end=json.JSONDecoder().raw_decode(text,m.start(2))
            newkey=m[1]+'"'+carrier+'": '
            if text[end:].startswith(','+nl+newkey):continue
            text=text[:end]+','+nl+newkey+text[m.start(2):end]+text[end:]
    return text
for f in (OUT/'FramedFirearms').glob('ue_725_stock_*.png'):
    # Existing deployed icons belong to the current framed release (Icons_R2).
    target=data/'AttachmentIcons20260913/FramedFirearms'/f.name
    if not target.exists():shutil.copy2(f,target)
publish('modular_outfits.json',outfits)
publish('items.json',plans)
publish('gunsmith.json',gun)
print('AP725 stock catalog installed')
