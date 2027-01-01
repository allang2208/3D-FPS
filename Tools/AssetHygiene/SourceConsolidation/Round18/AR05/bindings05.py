from rebuild05 import *
def read(p):return json.loads(p.read_text('utf-8-sig'))
c=root/'Content'
def entry(p):return dict(path=p.resolve().as_posix(),sha256=digest(p) if p.is_file() else None)
def ue(key):return c/(key.removeprefix('/Game/').split('.')[0]+'.uasset')
r8=c/'Weapons/M4A1_MW19_R8'
r=read(b/'M4FamilyReloadAndTossFix_20261229/Accepted_Final/accepted_manifest.json')
reloads={}
for k,row in r['files'].items():
 if 'QBZ191' not in k:continue
 reloads[k]=dict(accepted=row['sha256'],current=digest(c/k),match=digest(c/k)==row['sha256'],archived=entry(P(row['archived']))['sha256']==row['sha256'])
profiles=s/'BareSkinV10_20261226/Foundation/Profiles'
hands={kind:[entry(ue(line.split()[-1])) for line in (profiles/(kind+'.txt')).read_text('utf-8-sig').splitlines() if 'qbz191' in line.lower()] for kind in ('main','gloves')}
audio=[entry(r8/f'Audio/S_MW19_{bank}_{i:02d}.uasset') for bank,n in [('Fire',6),('FireSup',6),('FireLast',3)] for i in range(1,n+1)]
w=next(x for x in read(c/'ColdSteelData/gunsmith.json')['weapons'] if x['id']=='ue_qbz191')
modelparts={k:[x['id'] for x in v] for k,v in w['options'].items()}
models=[entry(p) for p in sorted((c/'Weapons/QBZ191').rglob('*.uasset'))]
clips=[entry(p) for p in sorted((r8/'QBZ191').rglob('*.uasset'))]
source=root/'Source/FPSGAME'
srcindex={p.name:p for p in source.rglob('*') if p.is_file()}
srcindex['DefaultGame.ini']=root/'Config/DefaultGame.ini'
old=[dict(snapshot=entry(P(path)),current=entry(srcindex[P(path).name]) if P(path).name in srcindex else None) for path in read(work/'scope.json')['candidates']]
assembly=[entry(ue(x)) for x in re.findall(r'/Game/Building/GunAssemblyCatalog20260928/qbz191/[^"]+',(c/'ColdSteelData/gun-assembly.json').read_text('utf-8-sig'))]
evidence=dict(reloads=reloads,hands=hands,audio=audio,slots=w['allowed'],options=modelparts,models=models,clips=clips,snapshots=old,assembly=assembly,shared_steam=entry(ue('/Game/Weapons/HK416/HeavyHydraulic_20261214/VFX/NS_HH_WhiteSteam')),original_slap=[x for x in read(b/'PlanA_M16QBZASH12SlapFix_20261226/ue_import_receipt.json')['clips'] if 'qbz' in str(x).lower()])
save('bindings.json',evidence)
print({k:len(v) for k,v in evidence.items()},[P(k).name for k,v in reloads.items() if not v['match']],sum(v['archived'] for v in reloads.values()))
print([x['snapshot']['path'] for x in old if not x['current']], [x for x in audio+assembly+hands['main']+hands['gloves']+[evidence['shared_steam']] if x['sha256']==None],modelparts)
