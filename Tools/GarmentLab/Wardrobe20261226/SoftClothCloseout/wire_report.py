"""Keep listening host, guest, late client and rejoin evidence separate."""
from pathlib import Path
from collections import Counter
import hashlib, json, re, sys

root=Path(sys.argv[1])
data=json.loads((root/'host.json').read_bytes())
report={'dir':str(root),'roles':{},'world':Counter(),'owner':Counter(),'views':0,'remote':0,
        'local':0,'view_sleeves':0,'late_cases':0,'issues':[],'owner_cuffs':Counter(),'bound_paths':Counter()}
soft={'ue_blue_mage_robe','ue_archmage_robe','ue_observatory_scholar_robe'}
# An archived run can be inspected against its original selection receipt.
table=Path(sys.argv[2]) if len(sys.argv)>2 else Path(__file__).resolve().parents[4]/'Content/ColdSteelData/modular_outfits.json'
pin=next(row for row in json.loads((root.parent/'input-hashes.json').read_bytes()) if Path(row['Path']).name=='modular_outfits.json')
report['outfit_sha256']=pin['Hash'].lower()
raw=table.read_bytes()
catalog=json.loads(raw) if hashlib.sha256(raw).hexdigest()==report['outfit_sha256'] else None
if not catalog:report['issues'].append('Outfit table has changed since capture. Do not infer active mesh paths.')
for peer in ('host','client','observer','rejoin'):
    file=root/(peer+'.json')
    if not file.exists():
        report['issues'].append([peer,'missing'])
        continue
    item=json.loads(file.read_bytes())
    log=(root/(peer+'.log')).read_text(encoding='utf-8-sig',errors='replace')
    report['roles'][peer]=dict(passed=item['passed'],cases=len(item['cases']),
        lag='PktLag 60' in log,loss='PktLoss 3' in log,respawn_messages=log.count('BACKPACK_WIRE_RESPAWN'),
        async_preload='fps.body.AsyncPreload 1' in log)
    if not item['passed']:report['issues'].append([peer,'failed'])
    if not all(report['roles'][peer][k] for k in ('lag','loss','async_preload')):
        report['issues'].append([peer,'missing simulation or preload flags'])
    if peer=='host' and report['roles'][peer]['respawn_messages']!=2:
        report['issues'].append([peer,'expected two respawns'])
if [x['phase'] for x in data['cases']]!=[*range(14),13]:report['issues'].append('Unexpected phase order')
for row in data['cases']:
    phase=row['phase']
    if not all(row[k] for k in ('passed','authority_inventory','replicated_slots')):report['issues'].append([phase,'authority or equipment'])
    if 'cloth_ok=' in row['other_client']:report['late_cases']+=1
    for key in ('client','host_observer','other_client'):
        if key=='other_client' and phase<3:continue
        parts=row[key].split(' | host: ')
        if len(parts)!=(1 if key=='host_observer' else 2):report['issues'].append([phase,key,'observations'])
        for index,obs in enumerate(parts):
            f=dict(re.findall(r'(\w+)=([^ |]*)',obs))
            if 'cloth_ok' not in f:
                report['issues'].append([key,phase,'no cloth sample'])
                continue
            group=f['rig']+'/'+f['cloth']
            local=key=='client' and not index
            report['local' if local else 'remote']+=1
            if int(f['local'])!=int(local) or f['cloth_ok']!='1':report['issues'].append([key,phase,'binding'])
            if f['world']=='1':report['world'][group]+=1
            if f['owner']=='1':report['owner'][group]+=1
            if not local and any(int(f[k]) for k in ('cuffs','owner')):report['issues'].append([key,phase,'owner leak'])
            if local and f['cloth'] and f['lower']!='1':report['issues'].append([key,phase,'owner view absent'])
            if local:
                if (int(f['cuffs'])>0)!=(f['cloth'] in soft):
                    report['issues'].append([key,phase,'missing or stale enhanced sleeve',group])
                if int(f['cuffs']):
                    report['view_sleeves']+=1
                    report['owner_cuffs'][group]+=1
            if catalog and f['cloth'] and f['cloth_ok']=='1':
                rig=f['rig']
                body=catalog if rig=='jason' else catalog['body_variants'][rig]
                shirt=body['items'][f['cloth']]
                for attr,field in [('owner','owner_body_meshes'),('world','rig_meshes')]:
                    if f[attr]=='1':
                        report['bound_paths'][shirt[field][rig.capitalize()]]+=1
            report['views']+=1
report['reconnected']='reconnect_restored=1' in data['cases'][-1]['client']
if not report['reconnected'] or report['late_cases']!=12:report['issues'].append('incomplete late join or reconnect')
if report['local']!=15 or report['remote']!=54:report['issues'].append('incomplete view coverage')
out=json.dumps(report,indent=2,ensure_ascii=False)
(root.parent/'clothing.json').write_text(out,encoding='utf-8')
print(out)
if report['issues']:raise SystemExit(1)
