import os,json,hashlib
from pathlib import Path as P
D=P(__file__).resolve().parents[5]
Q=D/'Work/RifleCloseout-20261231-2245/AR06'
F=P('F:/FPSGAMEData/ArtProduction')
W=F/'SourceAssets/Weapons'
C=F.parent/'Content'
S=D/'SourceAssets'
T=D/'Tools'
M=S/'ProductionMasters_20261228'
A=W/'M4FamilyReloadAndTossFix_20261229'
R=F/'M16DirectFit_20261220/Game_R3'
B=F/'M16A2_MW19_20261218'
def dump(n,obj):
 with (Q/n).open('x',encoding='utf8') as f:json.dump(obj,f,ensure_ascii=False,indent=1)
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def paths(ps):return sorted({x.resolve(strict=True).as_posix() for x in ps if x.is_file() and x.suffix not in ['.pyc','.lock']})
def walk(p):
 for d,dirs,files in os.walk(p):
  for n in dirs+files:
   x=P(d)/n
   assert not x.lstat().st_file_attributes&1024 and n.lower() not in {'work','.git','trash','retiredsources'} and x.suffix!='.uproject',x
   if n in files:yield x
if __name__=='__main__':
 roots=[x for d in (S,T,T/'Weapons',W,M/'Recipes') for x in d.glob('M16*') if x.is_dir() and not x.name.startswith('M16SprintDoor')]
 roots.extend([F/'M16AstralOrrery_20261215',F/'M16DawnVerdict_20261214',B/'Magazine_R2',B/'Review_R1',B/'Game_R1/Recipe',B/'Game_R1/Source',R/'Source',R/'Input',R/'Release',F/'M16TacticalReview_20261220/Release'])
 roots=[r.resolve(strict=True) for r in roots if r.is_dir() and any(r.iterdir())]
 files=[p for r in roots for p in walk(r)]
 extras=[M/'Editions/M16Collection_20261229.json',*list((D/'Source/FPSGAME').rglob('*M16*.*'))]
 for d in (B/'Game_R1',R):extras.extend(d.glob('*.*'))
 old=[]
 for p in sorted((R/'Release/Source').rglob('*.*')):
  current=D/p.relative_to(R/'Release')
  assert sha(p)==read(R/'Release/sources.json')[p.relative_to(R).as_posix()]
  assert current.is_file()
  extras.append(current)
  if sha(p)!=sha(current):old.append(p)
 shared=[A/'Accepted_Final/accepted_manifest.json',W/'PlanA_M16QBZASH12SlapFix_20261226/ue_import_receipt.json',W/'LegendaryIronSightAudit_20261225/cnc_irons_manifest.json',S/'BareSkinV10_20261226/Master/M4_BareArmsV10.blend',D/'Source/FPSGAME/Weapons/M4A1MW19Assets.h',D/'Docs/Publication/WeaponReloadCloseout_20261229/assets.json']
 for d,g in [(C/'Weapons/M16A2','*.uasset'),(A/'FinalSource','M16*.npz'),(A/'Accepted_Final/Weapons/M16A2','*.uasset'),(F/'ResonancePose_20261220/Game_R2/Source/Contacts','m16*.npz'),(F/'QBZ191TacticalSeat_20261219/Contact_R1/Source/Textures','*.png'),(S/'M4M16ReloadGripFix20260925','*m16*.*'),(C/'ColdSteelData','*.json')]:shared.extend(d.rglob(g))
 result=dict(id='AR06',gun='M16A2',roots=sorted(x.as_posix() for x in roots),extras=paths(extras),protected=paths((set(files)|set(shared)|set(extras))-set(old)),candidates=paths(old))
 print({k:len(v) for k,v in result.items()},sum(P(x).stat().st_size for x in result['protected']))
 dump('scope.json',result)
