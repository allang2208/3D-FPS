from catalog import *
import math,collections
index=read(B/'catalog.json')
items={e['rel']:e for e in map(json.loads,(B/'readback.jsonl').read_text(encoding='utf8').splitlines())}
base='Weapons/TacticalDevices20260913/'
mounts=base+'DirectFit20261219/'
counts={'M4':[1,1,1],'HK416':[2,1,1],'QBZ191':[2,2,1],'A762':[2,2,1],'ASH12':[2,2,2],'M16':[1,1,1]}
code=root/'Source/FPSGAME/Weapons'
pairs=(code/'RailLockOffsets.inl').read_text(encoding='utf8')+(code/'ASH12DirectFit.inl').read_text(encoding='utf8')
pivots={k:tuple(float(x.strip()) for x in v.split(',')) for k,v in re.findall(r'TEXT\("(SM_Direct_[^"]+)"\),\s*FVector\(([^)]+)\)',pairs)}
errors=[];rows=[]
for family,stations in counts.items():
    for idx,n in enumerate(stations):
        for side in range(1,n+1):
            for kind in ['RL','BL','FL']:
                key='SM_Direct_%s_%d_%d_%s'%(family,idx,side,kind)
                pid=pivots.get(key)
                if family!='M16' and (not pid or not all(map(math.isfinite,pid))):errors.append('pivot '+key)
                if family=='M16':
                    path=mounts+'M16A2/SM_M16_R3_'+str(idx)+'_'+kind
                elif kind=='FL':
                    name='ASH12Under' if family=='ASH12' and idx==2 and side==2 else 'A762EM_'+str(side) if family=='A762' and idx==1 else 'Std'
                    path=base+'FL01_R3/Direct/SM_FL01_Direct_'+name
                else:path=mounts+('ASH12/' if family=='ASH12' else '')+key
                relname=path+'.uasset';m=items.get(relname,{})
                if 'sockets' not in m or set(m['sockets'])!={'Emitter','AimGuide'} or math.dist(m['sockets']['Emitter'],m['sockets']['AimGuide'])<.001:errors.append('sockets '+key)
                rows.append(dict(key=key,asset=relname,offset=pid,tri=m.get('tri')))
grips=[]
for ln in (code/'ResonanceData.inl').read_text().splitlines():
    values=re.findall('TEXT\\("([^"]*)"\\)',ln)
    if len(values)<6:continue
    gun,body,host,mesh,name,bone=values[:6]
    w=items.get(rel(mesh))
    if not w or mesh.split('/')[-1]!=name:errors.append('R2 '+gun+' '+body)
    grips.append(dict(weapon=gun,body=body,asset=mesh,host=host,bone=bone))
config=read(C/'ColdSteelData/gunsmith.json')
names=[(p['id'],a['name']) for p in config['weapons'] for a in p['options'].get('underbarrel',[]) if a['id']=='angled_foregrip']
if sorted(set(p['weapon'] for p in grips))!=sorted(q[0] for q in names) or any(q[1]!='人体工学握把' for q in names):errors.append('catalog')
if len(items)!=len(index):errors.append('audit not complete')
warnings=[]
for k,m in items.items():
    if 'error'in m or None in m.get('mats',[]):errors.append(k)
    if 'tri'in m and (not all(m['tri']) or any(a<=b for a,b in zip(m['tri'],m['tri'][1:]))):errors.append('lod '+k)
    if m.get('kind')=='StaticMesh' and m['lods']==1:warnings.append(k)
    if m.get('kind')=='Texture2D' and (m['never'] or 'NO_MIP' in m['mips'] or m['size']!=[4096,4096]):errors.append(k)
print('bodies',sum(len(q) for q in counts.values()),'stations',sum(sum(q) for q in counts.values()),'device paths',len(rows),len(set(z['asset'] for z in rows)),'grips',len(grips),'errors',len(errors),errors[:4])
print('single legacy lights',warnings)
print('always-cook legacy',sum(int((C/k).stat().st_size) for k,t in index.items() if t=='Retired'))
rec=dict(catalog=len(index),tactical=rows,grips=grips,retained=warnings,errors=errors)
if '--write' in __import__('sys').argv:save(B/'routes.json',rec)
