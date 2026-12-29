"""Join cooked-facing UE geometry with saved package tags. No writes to Content."""
from collections import Counter, defaultdict
from pathlib import Path
import csv
import json
import sys

source=Path(sys.argv[1])
def read(path):
    with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
tagdir=source if (source/'registry.csv').is_file() else source.parent
tags={r['path']:r for r in read(tagdir/'registry.csv')}
lods=read(source/'meshes.csv')
sections=read(source/'sections.csv')
layers=read(source/'surfaces.csv')
grouped=defaultdict(list)
for r in lods:grouped[r['path']].append(r)
problems=[]
for path in sorted(set(tags)|set(grouped)):
    rows=sorted(grouped[path],key=lambda x:int(x['lod']))
    info=tags.get(path)
    if not info or not rows:
        problems.append([path,'missing entry'])
        continue
    if len(rows)!=int(info['LODs']) or len(rows)<3:problems.append([path,'lods'])
    for i,r in enumerate(rows):
        if int(r['lod'])!=i or not int(r['triangles']) or not int(r['vertices']):problems.append([path,i,'empty'])
        if r['nanite_valid']!='0' or r['nanite_flag']!='0' or info['NaniteEnabled']!='False':problems.append([path,i,'nanite'])
        if r['materials_bound']!='1':problems.append([path,i,'binding'])
        if i==0 and (r['vertices']!=info['Vertices'] or r['triangles']!=info['Triangles']):problems.append([path,'registry',info['Triangles'],r['triangles']])
        if i and int(rows[i-1]['triangles'])<=int(r['triangles']):problems.append([path,i,'non-decreasing'])
        if i==0 and r['role'] in ('owner','world','legacy_hem') and int(r['cloth_sections'])==0:problems.append([path,'missing cloth'])
rollup={}
for role in ('sleeve','owner','world','legacy','legacy_hem'):
    rows=[r for r in lods if r['role']==role]
    rollup[role]=dict(count=sum(r['lod']=='0' for r in rows),triangles_by_level=[
        sorted({int(r['triangles']) for r in rows if int(r['lod'])==i}) for i in range(3)],
        degenerate=sum(int(r['degenerate']) for r in rows))
bad_slots=[r for r in sections if r['disabled']=='0' and (r['material']=='NONE' or r['skinned']=='0' or (r['cloth']=='1' and r['cloth_usage']=='0'))]
report=dict(packages=len(grouped),levels=len(lods),sections=len(sections),material_count=len(layers),by_role=rollup,
            conflicts=problems,usage_review=bad_slots,layer_review=[r for r in layers if r['skinned']=='0' or ('OwnerSkirt' in r['path'] and r['cloth_usage']=='0')])
(source/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(rollup))
print('conflicts',len(problems),problems[:3])
print('material review',len(bad_slots),Counter(r['slot'] for r in bad_slots).most_common(8),report['layer_review'][:2])
for r in sections:
    if r['lod']=='0' and (r['mesh'].startswith('SK_Panel_') or r['mesh'] in ('SK_Blue_Kaitlin_Owner_Cover46','SK_Wear_blue_mage_Jason_owner_c00ff59','SK_Blue_Kaitlin_shirt','SK_CuffR2_M4')):
        print(r['mesh'],r['slot'],r['triangles'],r['vertices'],r['positions'],r['uv_normal_skin_keys'])
if problems or bad_slots or report['layer_review']:raise SystemExit(1)
