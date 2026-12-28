"""Only edit the live ue_725/stock/725_stockless modifier. Preserve concurrent table edits."""
from paths725icons import *
import re
target=DATA/'gunsmith.json'
before=WORK/'Before'
before.mkdir(exist_ok=True)
blob=target.read_bytes()
raw=blob.decode('utf-8')
nl='\r\n' if '\r\n' in raw else '\n'
decoder=json.JSONDecoder()
i=re.search(r'(?m)^    (\{)\s*"id":\s*"ue_725",',raw).start(1)
gun,last=decoder.raw_decode(raw,i)
match=re.search(r'(?m)^( +)(\{)\s*"id":\s*"725_stockless",',raw[i:last])
pos=i+match.start(2)
part,end=decoder.raw_decode(raw,pos)
if part!=next(o for o in gun['options']['stock'] if o['id']=='725_stockless'):raise ValueError('Mismatched stock')
old=part['stats']['ads_percent']
if old not in (.25,-.25):raise ValueError('Unrecognized ADS value')
part['stats']['ads_percent']=-.25
entry=next(e for e in part['effects'] if e['text'].startswith('开镜耗时 '))
entry.update(text='开镜耗时 -25%',benefit=1)
write(OUT/'725_stockless.json',part)
if old!=-.25 or '开镜耗时 -25%' not in raw[pos:end]:
    snapshot=before/'gunsmith.json'
    if not snapshot.exists():snapshot.write_bytes(blob)
    encoded=json.dumps(part,indent=2,ensure_ascii=False).replace('\n',nl+match[1])
    revision=raw[:pos]+encoded+raw[end:]
    json.loads(revision)
    tmp=target.with_name('gunsmith.ap725_icons_r2.tmp')
    tmp.write_bytes(revision.encode('utf-8'))
    if target.read_bytes()!=blob:raise RuntimeError('Shared data changed. Rerun against latest data.')
    os.replace(tmp,target)
print('ue_725 / 725_stockless / ads_percent=-0.25')
