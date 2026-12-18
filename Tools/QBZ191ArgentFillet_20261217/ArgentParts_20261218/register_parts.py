"""Add independent special scrolls to the existing QBZ-191 Argent choices."""
from pathlib import Path
import hashlib, json, os, re, tempfile
tool = Path(__file__).resolve().parent
root = tool.parents[2]
out = Path('F:/FPSGAMEData/ArtProduction') / tool.parent.name / tool.name
backup = out / 'Before'
backup.mkdir(parents=True, exist_ok=True)
data = root / 'Content/ColdSteelData'
weapon = 'ue_qbz191'
specs = [
 ('muzzle', 'qbz191_argent_brake', '枪口', 'mod_plan_ue_ash12_muzzle_ash12_tactical_brake',
  '可在 QBZ-191 的枪口槽单独换装。切换枪身时，补偿器会随枪身调整安装位置。'),
 ('reargrip', 'qbz191_argent_grip', '后握把', 'mod_plan_ue_pit_viper2011_reargrip_pit_viper_vip_scales',
  '替换 QBZ-191 的后握把，可与其他后托和前握把搭配。'),
 ('stock', 'qbz191_argent_stock', '枪托', 'mod_plan_ue_m24_stock_m24_carbon_spine_stock',
  '替换 QBZ-191 的整套后托，保留已选的枪身和后握把。'),
]
def insert_row(text, key, row):
    match = re.search(r'"'+re.escape(key)+r'"\s*:\s*',text)
    if match:
        start=match.end()
        _, size=json.JSONDecoder().raw_decode(text[start:])
        return text[:start]+json.dumps(row,ensure_ascii=False,indent=2).replace('\n','\n  ')+text[start+size:]
    start=text.rindex('}')
    value=json.dumps(row,ensure_ascii=False,indent=2).replace('\n','\n  ')
    return text[:start].rstrip()+',\n  "'+key+'": '+value+'\n'+text[start:]
def read(filename):
    raw=(data/filename).read_bytes()
    enc='utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf8'
    return raw,enc,raw.decode(enc).replace('\r\n','\n')
def publish(filename, raw, enc, text):
    path=data/filename
    json.loads(text)
    encoded=text.replace('\n','\r\n' if b'\r\n' in raw else '\n').encode(enc)
    if raw!=encoded:
        before=backup/filename
        if not before.exists():before.write_bytes(raw)
        with tempfile.NamedTemporaryFile(dir=path.parent,suffix='.argentparts',delete=False) as f:
            f.write(encoded)
        if path.read_bytes()!=raw:raise RuntimeError('Concurrent update in '+filename)
        os.replace(f.name,path)
    return dict(before=hashlib.sha256((backup/filename).read_bytes() if (backup/filename).exists() else raw).hexdigest(),
                published=hashlib.sha256(encoded).hexdigest())

gb,ge,g=read('gunsmith.json')
ib,ie,items=read('items.json')
catalog=json.loads(items)
entry=next(v for v in json.loads(g)['weapons'] if v['id']==weapon)
records=[]
for slot,option,label,template,description in specs:
    piece,=[v for v in entry['options'][slot] if v['id']==option]
    pid='mod_plan_'+weapon+'_'+slot+'_'+option
    row=dict(catalog[template])
    if row['modification_tier']!='special' or row['mod_slot']!=slot:raise RuntimeError('Wrong plan template')
    name=piece['name']
    title='改造设计图·QBZ-191·'+name
    row.update(id=pid,name=title,mod_option=option,mod_option_name=name,mod_slot_label=label,
               mod_weapons=[weapon],mod_scope_label='QBZ-191',icon_fallback=title,
               desc=f'在背包中使用后记入《设计图册》，可在工匠改造台单独选装 QBZ-191 的「{name}」。适用于原厂枪身、碳纤维螺旋过热系统和散热鳞甲枪机系统。已学会鳞甲枪身设计图的角色可直接选装，余卷可出售。',
               stats=[dict(name='改造档位',value='特殊改造'),dict(name='适用武器',value='QBZ-191'),dict(name='安装槽位',value=label)])
    if pid in catalog:
        if catalog[pid].get('mod_option')!=option:raise RuntimeError('Conflicting plan: '+pid)
        row={**catalog[pid],**row}
    items=insert_row(items,pid,row)
    # Never append an extra visible option. Preserve the original ID, stat fields,
    # material assignments, fitting logic, and saved equipment references.
    match,=list(re.finditer(r'"id"\s*:\s*"'+re.escape(option)+'"',g))
    a=g.rindex('{',0,match.start())
    current,n=json.JSONDecoder().raw_decode(g[a:])
    current.setdefault('appearance',current['description'])
    current['description']=description
    pad=a-g.rfind('\n',0,a)-1
    g=g[:a]+json.dumps(current,ensure_ascii=False,indent=2).replace('\n','\n'+' '*pad)+g[a+n:]
    records.append(dict(plan=pid,slot=slot,choice=option,name=name,mesh=current['mesh'],tier=row['modification_tier']))
paths={'items.json':publish('items.json',ib,ie,items),'gunsmith.json':publish('gunsmith.json',gb,ge,g)}
(out/'registered.json').write_text(json.dumps(dict(weapon=weapon,pieces=records,files=paths),ensure_ascii=False,indent=2),encoding='utf8')
for r in records:print(r['slot'],r['name'],r['plan'])
