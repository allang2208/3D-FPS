"""Require every owner/server observation, real HP receipt, reconnect and production result."""
from pathlib import Path
import csv, json, re, sys
from collections import defaultdict
proj = Path(__file__).resolve().parents[2]
work = proj/'Work/AmmoTierWire_20261231'
def read(file):
    raw=file.read_bytes()
    return json.loads(raw.decode('utf16' if raw[:2] in (b'\xff\xfe',b'\xfe\xff') else 'utf-8-sig'))
cases = ['ue_pit_viper2011','ue_g18','ue_desert_eagle','ue_rsh12','ue_ash12',
         'ue_pkm_lowpoly','ue_svd','ue_svch','ue_m24','ue_g18','ue_desert_eagle']
second = {9:'ue_pit_viper2011',10:'ue_rsh12'}
formulas = {r['output']['item']:r for r in read(proj/'Content/ColdSteelData/ammo-crafting-recipes.json')['recipes']}
guns={r['id']:r.get('base',{}).get('ammo_item_id') for r in read(proj/'Content/ColdSteelData/gunsmith.json')['weapons']}
catalog = read(proj/'Content/ColdSteelData/ammo_types.json')['types']
ammo=defaultdict(list)
for t in sorted(catalog,key=lambda x:x['order']):
    if t['enabled']:ammo[t['group']].append(t)
seen=set()
production=set()
failed=[]
hits=[]
production_rows=[]
rejoins=[]
limits=[]
summaries=[]
for batch in sys.argv[1:]:
    folder=work/batch
    summary=read(folder/'summary.json')
    report=read(folder/'host.json')
    log=(folder/'host.log').read_text(encoding='utf-8-sig',errors='replace')
    ids=list(map(int,summary['cases'].split('-')))
    clients=[read(folder/f'client{i}-start.json') for i in range(len(ids)+1)]
    assert len({x['id'] for x in clients})==len(ids)+1
    rows=report['cases']
    for n,i in enumerate(ids):
        gun=cases[i]
        restore=11 if i>=9 else 6
        stale=re.search(rf'TIER_WIRE restored index={i} staleAccepted=(\d) reconciled=(\d)',log)
        if not stale or stale.groups()==('1','0'):failed.append((batch,i,'missing or stale rejoin'))
        rejoins.append(dict(batch=batch,scenario=i,weapon=gun,old=clients[n]['id'],new=clients[n+1]['id'],
                            staleAccepted=int(stale[1]) if stale else -1,reconciled=int(stale[2]) if stale else -1))
        for role in ['host','guest']:
            data=[r for r in rows if r.get('index')==i and r['role']==role]
            stages=[r['phase']%100 for r in data]
            if stages!=list(range(14 if i>=9 else 8)):failed.append((batch,i,role,'stages',stages))
            for r in data:
                step=r['phase']%100
                if not (r['passed'] and r['same'] and r['authorityOK'] and r['ownerOK'] and r['rejoin']==(step==restore)):
                    failed.append((batch,i,role,step,'ledger/damage'))
                if step not in ([1,3,5,6,8,10] if i>=9 else [1,3,5]):continue
                weapon=gun if step<=5 else second[i]
                expected=ammo[guns[weapon]][((step-1)%5)//2]
                valid=(r.get('gun')==weapon and r.get('ammo')==expected['id'] and r.get('damageOK') and
                       abs(r.get('multiplier',0)-expected['damage_multiplier'])<.001 and r.get('hpLost',0)>0
                       and (role=='host' or r.get('duplicateRejected')))
                if not valid:failed.append((batch,i,role,step,'damage'))
                if i in (4,5) and role=='guest':
                    limits.append(dict(batch=batch,gun=weapon,phase=r['phase'],pierce=r.get('pierceOn'),limit=r.get('contactLimit')))
                    if not r.get('contactLimit'):failed.append((batch,i,step,'penetration budget'))
                hits.append(dict(batch=batch,scenario=i,step=step,**{k:r.get(k) for k in
                    ['role','gun','ammo','mastery','masteryLevel','panel','launch','multiplier','penetration','armor','raw','expectedHP','hpLost','duplicateRejected','passed']}))
            summaries.append(dict(batch=batch,scenario=i,role=role,gun=gun,left=second.get(i,''),steps=len(data),
                                reconnect=bool(stale),passed=all(x['passed'] for x in data) and bool(data)))
        seen.add(i)
    for r in rows:
        if 'product' not in r:continue
        if not (r['bench'] and r['insufficient'] and r['steam'] and r['duplicateRejected'] and
                r['passed'] and r['received']==formulas[r['product']]['output']['count']):
            failed.append((batch,r['role'],r['product'],'production'))
        if 'benchOverflowAtomic' in r and not (r['benchOverflowAtomic'] and r['benchLastBatch'] and r['steamPartial']):
            failed.append((batch,r['role'],r['product'],'partial/overflow'))
        production.add((r['role'],r['product']))
        production_rows.append(dict(batch=batch,**{k:r.get(k) for k in ['role','product','output','received','bench','insufficient','steam','duplicateRejected','benchOverflowAtomic','benchLastBatch','steamPartial','passed']}))
    if not report['passed']:failed.append((batch,'server returned failure'))
    print(batch,len(rows),len(clients),report['passed'])
output = work/('_'.join(sys.argv[1:])+'_report')
output.mkdir(exist_ok=True)
cross=[]
for h in hits:
    if h['role']!='host':continue
    g=next((r for r in hits if r['role']=='guest' and all(h[k]==r[k] for k in ['batch','scenario','step'])),None)
    if not g or any(h[k]!=g[k] for k in ['gun','ammo','panel','armor','hpLost']) or abs(h['multiplier']-g['multiplier'])>.001 or abs(h['penetration']-g['penetration'])>.0001:
        cross.append([h['batch'],h['scenario'],h['step'],h['gun']])
def write(name,values):
    if values:
        with (output/name).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(values[0]));w.writeheader();w.writerows(values)
write('hits.csv',hits)
write('sessions.csv',summaries)
write('production.csv',production_rows)
write('rejoins.csv',rejoins)
write('piercing.csv',limits)
check={'source':sys.argv[1:],'cases':sorted(seen),'missing':sorted(set(range(11))-seen),'failed':failed,
       'hits':len(hits),'production':len(production),'missing_production':sorted({(r,k) for r in ['host','guest'] for k in formulas}-production)}
check.update(cross_owner_differences=cross,rejoins=len(rejoins),actors=len(summaries),
             capacity_rows=sum(r['benchOverflowAtomic'] is True for r in production_rows))
(output/'summary.json').write_text(json.dumps(check,ensure_ascii=False,indent=2),encoding='utf8')
print('cross owner differences',cross)
print('hits',len(hits),'production',len(production),'missing',check['missing'],'failures',len(failed),failed[:8])
if failed or check['missing'] or check['missing_production']:sys.exit(1)
