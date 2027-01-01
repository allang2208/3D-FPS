from pathlib import Path as P
import json,os
proj=P.cwd()
w=proj/'Work/RifleCloseout-20261231-2245/AR04'
a=P('F:/FPSGAMEData/ArtProduction')
ext=a/'SourceAssets/Weapons'
hh=a/'HK416HeavyHydraulic_20261214'
seal=ext/'HK416MagTopSealFix_20261230'
src=proj/'SourceAssets'
tools=proj/'Tools'
r12=a/'StorageLayout/Consolidation-20261231-1605/HK416/version-after.json'
def dump(name,doc):
 (w/name).write_text(json.dumps(doc,indent=1,ensure_ascii=False),encoding='utf8')
def scan(d):
 assert not os.lstat(d).st_file_attributes & 1024,d
 for f in d.iterdir():
  assert not os.lstat(f).st_file_attributes & 1024 and f.name.lower() not in ['work','.git','trash','retiredsources'],f
  if f.is_dir():yield from scan(f)
  else:yield f.resolve()
if __name__=='__main__':
 roots=[d for b in (src,tools,tools/'Weapons',a,ext) for d in b.glob('HK416*') if d.is_dir() and not d.name.startswith(('HK416QBZ','HK416FactoryParts','HK416UniversalParts'))]
 standalone=[]
 def split(d):
  if os.lstat(d).st_file_attributes & 1024:
   print('junction excluded',d)
   return []
  try:list(scan(d))
  except AssertionError:
   sub=[]
   for f in d.iterdir():
    if f.is_dir():sub.extend(split(f))
    else:standalone.append(f)
   return sub
  return [d]
 roots=[sub for d in roots for sub in split(d)]
 files=[f for d in roots for f in scan(d)]
 before=[f for f in files if hh in f.parents and any(x.startswith('BeforeV') for x in f.parts)]
 extra=standalone+[r12,ext/'M4FamilyReloadAndTossFix_20261229/Accepted_Final/accepted_manifest.json',src/'ProductionMasters_20261228/Editions/HK416AttachmentsCollection_20261231.json']
 for d in ('LegendaryIronSightAudit_20261225','RearGripUnifiedStandard_20261225','PhantomRearGripV2_20261224','BalancedRearGripV2_20261226','LegendaryStockV5Upgrade_20261222'):
  extra.extend(f for f in (ext/d).rglob('*416*') if f.is_file() and 'retired' not in str(f).lower())
 for b in json.loads(r12.read_text())['branches'].values():
  extra.extend(proj/k for k in b if k.startswith('Content/'))
 extra.extend((proj/'Source/FPSGAME/Weapons').glob('*416*'))
 extra.extend((proj/'Content/Weapons/M4A1_MW19_R8/HK416').rglob('*.uasset'))
 extra.extend((proj/'Content/Weapons/HK416').rglob('*.uasset'))
 for d in ('HK416FactoryParts20261001','HK416UniversalParts20260930','HK416QBZ191Furniture20261001'):
  extra.extend(f for f in scan(src/d) if '416' in f.name or f.suffix in ('.py','.json'))
 def paths(xs):return sorted(set(f.resolve().as_posix() for f in xs if f.exists()))
 print(len(files),len(before),sum(f.stat().st_size for f in files)/2**30,len(paths(extra)))
 dump('scope.json',dict(gun='HK416',id='AR04',roots=paths(roots),extras=paths(extra),candidates=paths(before),protected=paths((set(files)-set(before))|set(extra))))
