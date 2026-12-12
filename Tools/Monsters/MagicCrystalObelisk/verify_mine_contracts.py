"""Scoped source and saved-package checks. Does not start a world or simulate multiplayer."""
import ast
import json
import re
from pathlib import Path
from datetime import datetime

project=Path(__file__).resolve().parents[3]
base=project/'Source/FPSGAME'
d=base/'Monsters'
n=base/'Dungeons/DungeonRandomEventNode'
g=base/'Dungeons/MineCavernDungeonGenerator'
p=base/'Dungeons/MineCavernProgressionSubsystem'
c=base/'FPSGAMEPlayerController'
def text(file):return file.read_text(encoding="utf-8-sig")
root=project/Path('Work/MagicCrystalObelisk')
root.mkdir(parents=True,exist_ok=True)
# Reuse only the historical baseline. The final reading must be generated
# for this run to prevent an archived receipt from masquerading as a fresh test.
assets=json.loads((root/'mine-assets-final.json').read_text(encoding="utf-8"))
d=base/'Monsters'
dll=project/Path('Binaries/Win64/UnrealEditor-FPSGAME.dll')
names=['MagicCrystalObelisk','MagicCrystalObeliskGate','MagicCrystalObeliskAudio','ObeliskResearcher','PavelCrystalNovaFX','MonsterAIController','MonsterAwareness','MonsterCoreStats','MonsterPreloadRegistry','MonsterCombatComponent','BlueCrystalKnight','BlueCrystalKnightAttacks','ScorchedFireMage','ScorchedFireMageBook','ScorchedFireMageNova','UnknownHumanoid','MagicCrystalConstructBoss','MinerZombie']
files=[x.with_suffix(ext) for x in [d/f for f in names]+[c,g,n,p,base/'Dungeons/DungeonEventPoolRouter',base/'Development/DevelopmentSpawnComponent'] for ext in ['.h','.cpp'] if x.with_suffix(ext).is_file()]
stale=[str(x) for x in files if x.stat().st_mtime_ns>dll.stat().st_mtime_ns]
issues=[]
def check(b,s):
 if not b: issues.append(s)
mats=assets['materials']
print('DLL',datetime.fromtimestamp(dll.stat().st_mtime).isoformat(), 'SOURCE_FILES',len(files),'STALE',stale)
print('MESHES',len(assets["meshes"]),'MATERIALS',len(mats),'TEXTURES',len(assets["textures"]),'MISSING',assets['missing'])
for path,o in assets['meshes'].items():
 if '/MagicCrystalObelisk/Meshes/' in path:continue
 check(all(x>=y for x,y in zip(o['tris'],o['tris'][1:])),path+' inverted tris')
 check(all(x in mats for x in o["slots"]),path+' missing material')
 if o['nanite']:
  check(o['tangents'] and all(mats[x]['nanite'] for x in o['slots']),path+' usage')
  check(o["fallback"]>0 and all("OPAQUE" in mats[x]['blend'] or "MASKED" in mats[x]['blend'] for x in o['slots']),path+' compatibility')
 else: check(o['lods']>=3 or o['tris'][0]<500,path+' insufficient LODs')
 if 'Obelisk' in path:check(o['simple']==o['convex']==0,path+' fx collision')
 print(path.split('/')[-1],o['tris'],o['verts'],o['nanite'])
check(all(not t["never_stream"] for t in assets["textures"].values()),'streaming')
check(all(a["channels"]==1 and a["loop"]==key.endswith('Loop') for key,a in assets['audio'].items()),'audio')
check(len(assets["audio"])==3 and len(assets["animations"])==1,'counts')
check(all(v["nanite"] for k,v in mats.items() if 'ShockSapphire' in k),'shock usage')
check(not stale,'stale')
cfg=(project/"Config/DefaultGame.ini").read_text(encoding='utf-8-sig')
cook=re.findall(r'\+DirectoriesToAlwaysCook=\(Path="([^"]+)"',cfg)
sources=[d/'MagicCrystalObelisk.cpp',d/'MagicCrystalObeliskGate.cpp',d/'MagicCrystalObeliskAudio.cpp',d/'PavelCrystalNovaFX.cpp',d/'ScorchedFireMageBook.cpp']
refs=set()
for file in sources:
 refs.update(re.findall(r'"(/Game/[^"]+)"',file.read_text(encoding='utf-8-sig')))
for pattern in list(refs):
 if '%' not in pattern:continue
 refs.remove(pattern)
 for role in ("Foot","Body","CrystalWindow","Iris","Drift"):
  refs.add(pattern%(role,role))
for r in refs:
 check((project/Path('Content/'+r[6:].split('.')[0]+'.uasset')).is_file(),r+' missing package')
 check(any(r.startswith(x+'/') for x in cook),r+' no always cook')
print("RESOLVED_REFS",len(refs))
for r in assets["meshes"]:check(any(r.startswith(x+'/') for x in cook),r+' cook')
for f in [*(project/'Tools/Monsters/MagicCrystalObelisk').glob('*.py'),project/Path('Tools/WorldGeneration/QuarryCavern/UniversalEvents/import_lost_spellbook_ue5.py')]:
 ast.parse(f.read_text(encoding="utf-8-sig"))

node=text(n.with_suffix('.cpp'))
squad=node[node.index('ADungeonRandomEventNode::SpawnKeepsakeDestroySquad'):].split('for (int32 i',1)[0]
check(squad.count("ABlueCrystalOreSpider::StaticClass()")==2 and squad.count('ABlueCrystalResearcher::StaticClass()')==1,'ambush')
gen=text(g.with_suffix('.cpp'))
for prop in ['bBrokenDaggerKnightAllied','bLostSpellbookMageAllied']:
 check(f'DOREPLIFETIME(AMineCavernDungeonGenerator, {prop})' in gen,'alliance '+prop)
for key in ('LostSpellbook','BrokenCrystalDagger'):
 check(key.upper() in gen and key in text(base/'Dungeons/DungeonEventPoolRouter.cpp'),key)
check(all(o['replicates'] for o in assets['cdo']['actors'].values()),'CDO replication')
check(assets['cdo']['emerge_skeleton_match'],'researcher rig')
for name in ['PavelFilaments','AzureLance','EyeCharge','LanceContact','Iris']:
 row=assets['cdo']['components'][name]
 check(not row['visible_in_ray_tracing'] and not row['affect_distance_field_lighting'] and not row['cast_shadow'],name)
check('.51f' in text(d/'ScorchedFireMageBook.cpp'),'Pavel threshold')
check('!bPlayerAlly && !IsBookKneeling()' in text(d/'ScorchedFireMage.h'),'Pavel nova exclusion')
gate=text(d/'MagicCrystalObeliskGate.cpp')
for marker in ['Active = 32.f','Speed = 22.5f','HitInterval = .5f','GateSheltered(Local)','CastState.bClockwise']:
 check(marker in gate,marker)
for marker in ('BeamSeconds = 5.f','Charge = 1.5f','AddMagicVulnerabilityUncapped(5,10.f)','DOREPLIFETIME(AMagicCrystalObelisk, CastState)'):
 check(marker in text(d/'MagicCrystalObelisk.cpp'),marker)
check('MagicCrystalObelisk' in text(base/'Development/DevelopmentSpawnComponent.cpp'),'F6')
for file in ('MonsterCombatComponent','MonsterCoreStats','MonsterPreloadRegistry'):
 check('AMagicCrystalObelisk' in text(d/(file+'.cpp')),file)
print('PROBLEMS',issues)
(root/'closeout-check.json').write_text(json.dumps({"dll":datetime.fromtimestamp(dll.stat().st_mtime).isoformat(),"files":[str(f.relative_to(project)) for f in files],"stale":stale,"refs":sorted(refs),"issues":issues,"runtime_tested":False},ensure_ascii=False,indent=2),encoding='utf-8')
raise SystemExit(1 if issues else 0)
