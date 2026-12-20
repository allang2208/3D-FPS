"""Current weapons in the requested handoff only. Package counts are not checks of appearance."""
import json,hashlib,csv,os,datetime
from collections import Counter
from pathlib import Path
T=Path(__file__).resolve().parent
P=T.parents[2]; W=P/'Work'/T.name
B=Path('F:/FPSGAMEData/ArtProduction')
Z=B/T.name
C=P/'Content'
def read(f):return json.loads(f.read_text('utf-8-sig'))
def save(f,d):f.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def decl():
    cfg=read(C/'ColdSteelData/gunsmith.json')
    weapons={i['id']:i for i in cfg['weapons']}
    info={}
    for id in ['ue_m16a2','ue_ash12','ue_saiga12k','ue_dan_wesson715','ue_rsh12']:
        b=weapons[id]['base']
        info[id]={k:b[k] for k in ('mag_size','burst_delay','fire_interval','burst_count') if k in b}
    active={}
    for k in ('Saiga12K/AKM_R2','M16A2/MW19_R1','ASH12/Oden_R1','DanWesson715/BasiliskR2','Throwables/Animations'):
        seq=[x.relative_to(C).as_posix() for x in (C/'Weapons'/k).rglob('A_*.uasset')]
        active[k]=dict(groups=dict(Counter(str(Path(x).parent.name) for x in seq)),count=len(seq),assets=sorted(seq))
    individual={}
    for name,dest in [('R3','S12KDirectFit_20261220/Game_R3'),('audio','S12K_GripR2_20261219/ShotAudio_R1'),('cover','S12K_GripR2_20261219/Finish13')]:
        d=read(B/dest/'published.json')
        if name=='R3':mapping={k:v['after']for k,v in d['files'].items()}
        elif name=='audio':mapping={x['asset'][6:]+'.uasset':x['package_sha256']for x in d['packages']}
        else:mapping={k:v['after']for k,v in d['packages'].items()}
        individual[name]=dict(total=len(mapping),mismatches=[q for q,h in mapping.items() if not (C/q).is_file() or sha(C/q)!=h.lower()])
    modes={}
    for name in ['Open','Suppressed']:
        for i in range(1,5):
            f=f'/Game/Weapons/Saiga12K/Shots_R1/S_S12K_{name}_{i:02d}'
            a=[audio[f+z]for z in ('','_World')]
            modes[f]=bool(a[0]['channels']==2 and a[1]['channels']==1 and a[0]['duration']==a[1]['duration'] and all(not x['loop'] for x in a))
    return dict(data=info,actions=active,active_revision=individual,world_mono=modes)
a=read(W/'initial.json')
audio=a['audio'];inventory=decl()
save(W/'catalog.json',inventory)
lods=read(W/'lod_cold.json')
rig=read(W/'rig_cold.json')['results']
rig.update(read(W/'three_cold.json')['results'])
pub=read(Z/'published.json')['packages'] if (Z/'published.json').exists() else {}
rows=[]
for path,x in a['meshes'].items():
    old=x['tri'];now=old;screen=x['screen']
    state='unchanged'
    if path in pub:
        state='published' if sha(C/(path[6:]+'.uasset'))==pub[path]['after'] else 'changed since publication'
        now=pub[path]['tris'];screen=pub[path]['screens']
    rows.append([path,x['type'],x['nanite'],state,len(old),len(now),' / '.join(map(str,now)),
        ' / '.join(str(round(float(q),4))for q in screen if isinstance(q,(float,int))),len(x['slots']),x['collision'],x.get('rt',''),x.get('df_scale','')])
with (W/'meshes.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f); w.writerow(['UE 包名','类型','Nanite','本轮发布','原 LOD 数','现 LOD 数','各级三角面','已读取屏占比','材质槽','简单碰撞','RT 资产支持','距离场比例']);w.writerows(rows)
s=dict(meshes=len(rows),nanite=sum(x[2] is True for x in rows),by_lod=dict(Counter(x[5] for x in rows)),by_type=dict(Counter(x[1] for x in rows)),
    one_lod=[x[0] for x in rows if x[5]==1],errors=a['errors'],texture_count=len(a['textures']),streaming=sum(not t['never']for t in a['textures'].values()),
    material_count=len(a['materials']),audio_count=len(a['audio']),published=sum(r[3]=='published' for r in rows),concurrent=[r[0]for r in rows if r[3].startswith('changed')])
save(W/'scope.json',s)
print('Scope',s['meshes'],s['by_lod'],s['published'],len(s['concurrent']),inventory['active_revision'])
