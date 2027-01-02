"""Rebuild the native NPC role/asset dependency table in a clean folder. Uses direct references plus the two blueprint-based shopkeepers."""
from pathlib import Path
import hashlib,re,json,sys,shutil,subprocess,os,datetime
import collections
def sha(p):
 with p.open('rb')as h:return hashlib.file_digest(h,'sha256').hexdigest()
def emit(d):
 src=d/'Source/FPSGAME/NPC'
 modules={};roles={};binaries={};sourceFiles={}
 for f in sorted(src.glob('*')):
  content=f.read_text(encoding='utf-8-sig')
  node=modules.setdefault(f.stem,{'includes':[],'packages':[]})
  for t,n in re.findall(r'class\s+(?:FPSGAME_API\s+)?(A\w+)\s*:\s*public\s*(\w+)',content):
   if t not in ('AArtisanDefenseArrow','AVillageArtisanMerchant'):roles[f.stem]=dict(actor=t,parent=n)
  for line,text in enumerate(content.splitlines(),1):
   inc=re.match(r'\s*#include "([a-zA-Z0-9_]+)\.h"',text)
   if inc and inc[1]!=f.stem and (src/(inc[1]+'.h')).exists():node['includes'].append(inc[1])
   for name in re.findall(r'"(/Game/[a-zA-Z0-9_/.]+)"',text):
    package=name.split('.')[0]
    if not package.endswith('/'):
     node['packages'].append(package)
     sourceFiles.setdefault(package,[]).append(f.name+'#'+str(line))
 extra={'VillageArtisanMerchant':['ArtisanDefensePresentation','ArtisanDefenseComponent','ArtisanWoundedAnimInstance'],
 'VillageBlacksmithResident':['SmithHammerAnimInstance','SmithHammerTiming','VillageArtisanAppearance'],
 'VillageCarpenterResident':['VillageArtisanAppearance'],
 'HunterLodgeNpc':['HunterLodgeAnimInstance'],
 'VillageTavernKeeper':['TavernKeeperAnimInstance'],'VillageElfMage':['VillageElfMageDefense','VillageElfMageAnimInstance'],
 'WitchHutResearcher':['WitchHutResearcherAnimInstance'],'VillageTavernChef':['TavernChefAnimInstance'],
 'MountainObservatoryScientist':['ObservatoryScientistAnimInstance'],'VillageTailorClerk':['TailorClerkAnimInstance'],'VillageHerbalist':['HerbalistRoamAnimInstance']}
 for k,adds in extra.items():
  assert all(a in modules for a in adds)
  modules[k]['includes'].extend(adds)
 for role,t in [('VillageMillKeeper','HillsWindmill'),('VillageWarehouseKeeper','VillageWarehouseActor')]:
  f=d/('Source/FPSGAME/WorldGeneration/'+t+'.cpp')
  bases=set(re.findall(r'"(/Game/[\w/]+/BP_\w+Keeper)\.',f.read_text(encoding='utf-8-sig')))
  assert len(bases)==1,bases
  package=next(iter(bases));u=d/('Content/'+package[6:]+'.uasset')
  refs=sorted({n.decode('ascii') for n in re.findall(rb'/Game/[A-Za-z0-9_/]+',u.read_bytes()) if n.decode('ascii').startswith(package.rsplit('/',1)[0]+'/')})
  assert package in refs and any('/SK_'in x for x in refs) and any('/A_'in x for x in refs),refs
  for ref in refs:sourceFiles.setdefault(ref,[]).append(f.name+' → '+u.name)
  modules[role]['packages'].extend(refs)
 for k,v in roles.items():
  # Shared support code is reported separately from the direct assignments.
  parent=v['parent'][1:]
  if parent in modules and parent not in modules[k]['includes']:modules[k]['includes'].append(parent)
  included=sorted(set(modules[k]['includes']))
  inherited=sorted(set(q for j in included for q in modules[j]['packages']))
  v.update(direct=sorted(set(modules[k]['packages'])),support=included,supportPackages=inherited)
  assert v['direct'],k
 for module,v in modules.items():
  for fld in ('includes','packages'):v[fld]=sorted(set(v[fld]))
 (d/'actors.json').write_text(json.dumps(dict(roles=roles,modules=modules,references=sourceFiles),ensure_ascii=False,indent=2),encoding='utf8')
def run(master,out):
 root=Path(__file__).resolve().parents[5]
 out=out.resolve();out.mkdir(exist_ok=False,parents=True)
 data=json.loads(master.read_bytes())
 for n,hash0 in data['inputs'].items():
  src=root/n;obj=out/n;assert obj.resolve().is_relative_to(out)
  obj.parent.mkdir(parents=True,exist_ok=True)
  shutil.copyfile(src,obj);assert sha(obj)==hash0 and sha(src)==hash0
 shutil.copyfile(__file__,out/'builder.py')
 subprocess.run([sys.executable,'-I','-B','-X','utf8','builder.py','emit'],cwd=out,check=True)
 a=out/'actors.json';routes=json.loads(a.read_bytes());packages={}
 for package in sorted(routes['references']):
  p=root/('Content/'+package[6:]+'.uasset')
  assert p.is_file() and p.resolve().is_relative_to(Path('F:/FPSGAMEData/Content')),p
  packages[package]=dict(bytes=p.stat().st_size,sha256=sha(p))
 result=dict(id=data['id'],recipe=sha(master),script=sha(Path(__file__)),actors=sha(a),root=out.as_posix(),roleCount=len(routes['roles']),modules=len(routes['modules']),packageCount=len(packages),packages=packages)
 (out/'links.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
 print('resolved roles',len(routes['roles']),'modules',len(routes['modules']),'package count',len(packages),flush=True)
if __name__=='__main__':
 if sys.argv[1]=='emit':emit(Path.cwd())
 else:run(Path(sys.argv[1]),Path(sys.argv[2]))
