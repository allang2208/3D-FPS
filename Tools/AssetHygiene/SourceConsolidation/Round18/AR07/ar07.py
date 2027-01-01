from pathlib import Path as P
import os,re,hashlib,json,collections
G=P(__file__).resolve().parents[5];Q=G/'Work/RifleCloseout-20261231-2245/AR07';F=P('F:/FPSGAMEData');A=F/'ArtProduction';W=A/'SourceAssets/Weapons';D=G/'SourceAssets';T=G/'Tools';C=G/'Source/FPSGAME';B=F/'Content/Weapons/ASH12'
def write(name,data):(Q/name).write_text(json.dumps(data,ensure_ascii=False,default=str,indent=1),'utf8')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def scope():
 skipped=[];roots=[];extras=set();allfiles=set()
 def get(d):
  if d.lstat().st_file_attributes&1024 or d.name.lower() in 'work trash retiredsources .git __pycache__ host padstaging stage staging intermediate saved binaries deriveddatacache node_modules'.split() or d.name.lower().endswith('host') or any(d.glob('*.uproject')):
   skipped.append(d);return [],False
  out=[];ok=True
  for p in d.iterdir():
   if p.lstat().st_file_attributes&1024 or p.name.endswith(('.lock','.pyc')):skipped.append(p);ok=False
   elif p.is_dir():
    files,clean=get(p)
    if clean:out.append((p,files))
    else:ok=False
   else:out.append((p,None))
  if not ok:
   for p,files in out:
    if files is None:extras.add(p)
    elif files:roots.append(p);allfiles.update(files)
   return [],False
  return [x for p,v in out for x in ([p] if v is None else v)],True
 for d in [p for parent in (D,T,T/'Weapons',A,W) for p in parent.glob('ASH12*') if p.is_dir()]+[B]:
  files,clean=get(d)
  if clean and files:roots.append(d);allfiles.update(files)
  print(d.name,round(sum(p.stat().st_size for p in allfiles|extras)/2**30,2))
 for path in [C,T/'Weapons/PlanA_M16QBZASH12SlapFix_20261226',T/'Weapons/S12K_ASH12_ViewLOD_20261220',T/'Weapons/LegendaryIronSightAudit_20261225']:
  for p in path.rglob('*'):
   if p.suffix.lower() in ('.h','.cpp','.inl','.py','.ps1') and re.search('ash.?12|EclipseX|RoseLine',p.read_text('utf8',errors='ignore'),re.I):extras.add(p)
 extras.update((F/'Content/ColdSteelData/Icons').glob('*ash12*.png'))
 extras.update((D/'BareSkinV10_20261226/Master').glob('*ash*.blend'))
 extras.add(T/'Weapons/ash12_preview_probe.py')
 allfiles|=extras
 assert all(p.resolve()==p and p.is_file() for p in allfiles)
 group=collections.defaultdict(list)
 for p in sorted(allfiles):
  if p.name in ('SK_ASH12_EclipseX_Manny.uasset','SK_ASH12_RoseLine_Manny.uasset'):group[sha(p)].append(p)
 pairs=[];candidates=set()
 for h,v in group.items():
  prev=[p for p in v if 'Previous' in p.parts]
  older=[p for p in v if 'Content' in p.parts and p.is_relative_to(A)]
  if len(prev)==len(older)==1 and prev[0].stat().st_nlink==1 and not any(p.is_relative_to(B) for p in v):
   pairs.append(dict(sha256=h,previous=prev[0],fromRelease=older[0],bytes=prev[0].stat().st_size));candidates.update(prev)
 write('handoffs.json',pairs);write('skips.json',skipped);write('meshes.json',group)
 print(len(allfiles),len(candidates),len(skipped),len(roots),len(extras))
 write('scope.json',dict(id='AR07',gun='ASH12',roots=sorted(roots),extras=sorted(extras),candidates=sorted(candidates),protected=sorted(allfiles-candidates)))
if __name__=='__main__':scope()
