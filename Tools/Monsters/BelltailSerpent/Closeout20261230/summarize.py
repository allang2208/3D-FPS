"""Reconcile the six runtime banks and the UE readbacks, including historical packages."""
from pathlib import Path
import csv,hashlib,json,os,re,sys
from collections import Counter
project=Path(__file__).resolve().parents[4]
prod=Path(os.getenv('FPSGAME_DATA',(project/'Content').resolve().parent))/'ArtProduction'
out=prod/'BelltailSerpent/HedgeCombatCloseout_20261230'
src=project/'Source/FPSGAME/Monsters'
load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
data=load(out/'assets.json')
def write(name,rows):
    with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
        c=csv.writer(f)
        c.writerows(rows)
banks={}
for unit in ['CandleHusk','CrimsonAntlerMoth','SteleCantor','PriestessGuard','Belltail']:
    code=(src/(unit+'Audio.cpp')).read_text(encoding='utf-8-sig')
    keys=re.findall(r'TEXT\("(\w+)"\)',re.search(r'const TCHAR\* (?:Names|Keys)\[\]\s*=\s*\{([\s\S]+?)\};',code)[1])
    prefix=re.findall(r'(/Game/.+/SW_[A-Z]+_)',code)[0]
    if unit=='CandleHusk':
        lantern='/Game/Monsters/LanternHusk/Audio/R1/SW_LH_'
        banks['LanternHusk']=[lantern+k for k in keys[22:]]+[prefix+k for k in keys[2:10]+keys[13:15]+keys[16:18]]
        keys=keys[:22]
    banks[unit]=[prefix+k for k in keys]
    if unit=='Belltail':
        banks[unit][keys.index('Shriek')]='/Game/Monsters/BelltailSerpent/Shriek/RoarR1/SW_BT_ResonantRoar'
live=set().union(*banks.values())
receipts={}
for item in ['CandleHusk/AudioR1_20261229','LanternHusk/AudioR1_20261229','CrimsonAntlerMoth/AudioR1_20261229',
             'SteleCantor/AudioR1_20261229','BelltailSerpent/AudioR2_20261229','BelltailSerpent/ResonantRoarR1_20261229',
             'PriestessGuardSet20261222/Stage5Lord/AudioR2_20261229']:
    path=prod/item/('audio.json' if 'Resonant' in item else 'import_receipt.json')
    for s in load(path)['sounds']:receipts[s['package_path']]=s
audio=data['audio']
issues={}
rows=[['包路径','使用者','时长秒','循环','声道','加载','压缩','源母带','SHA256一致','导入时长差秒']]
for key,obj in audio.items():
    refs=[who for who,paths in banks.items() if key in paths]
    s=receipts.get(key,{})
    path=s.get('wav_path')
    match=hashlib.sha256(Path(path).read_bytes()).hexdigest()==s.get('wav_sha256') if path and Path(path).is_file() else None
    dt=round(abs(obj['duration']-s['duration_sec']),6) if s else None
    # Keep the historical receipt visible without requiring a retired master for an inactive event.
    if key in live and s and (match!=True or dt>.002 or obj['loop']!=s['looping'] or obj['channels']!=1):
        issues[key]=dict(master=match,dt=dt,loop=obj['loop'],channels=obj['channels'])
    rows.append([key,','.join(refs) or ('场景钟' if 'ThornBell' in key else '历史'),obj['duration'],obj['loop'],obj['channels'],
                 obj['load'],obj['compression'],path,match,dt])
write('audio.csv',rows)
meta=dict(banks={k:len(v) for k,v in banks.items()},unique=len(live),missing=sorted(live-set(audio)),
          missing_receipt=sorted(live-set(receipts)),imported=len(receipts),read=len(audio),issues=issues,
          inactive=sorted(set(receipts)-live),live_loops=sum(obj['loop'] for k,obj in audio.items() if k in live),
          seconds=round(sum(obj['duration'] for k,obj in audio.items() if k in live),3),
          live_package_bytes=sum((project/'Content'/(k[6:]+'.uasset')).stat().st_size for k in live if k in audio))
print(str(meta)[:1350])
(out/'bank_report.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf8')
extra=load(out/'render_ready.json')['meshes'] if (out/'render_ready.json').exists() else {}
rows=[['包路径','类别','LOD三角面','LOD顶点','LOD分段','屏幕尺寸','Nanite','Nanite三角面','碰撞','骨骼','材质','混合方式']]
for k,v in data['meshes'].items():
    def series(field):return ' / '.join(str(q.get(field,'')) for q in v['lods'])
    info=extra.get(k,{})
    mats=v['materials']
    modes={data['materials'].get(p,{}).get('blend','') for p in mats}
    rows.append([k,v['kind'],series('tri'),series('verts'),series('sections'),v.get('screen_sizes',series('size')),v['nanite'],
                 info.get('nanite_triangles',info.get('tags',{}).get('NaniteTriangles')),v.get('physics') or info.get('collision'),v['stats']['Bones'],
                 ' | '.join(str(p) for p in mats),' | '.join(sorted(modes))])
write('meshes.csv',rows)
