from pathlib import Path as P
import json,os,stat
root=P(__file__).resolve().parents[5]
work=root/'Work/RifleCloseout-20261231-2245/AR05'
a=P("F:/FPSGAMEData/ArtProduction")
b=a/'SourceAssets/Weapons'
s=root/'SourceAssets'
m=s/'ProductionMasters_20261228'
v=m/'Shared/QBZ191Revision_20261230'
u=root/'Tools'
h=u/'Weapons/QBZ191OverheatV3_20261229'
g=s/'PhantomRearGripIntegration20260913/QBZ191'
obs=a/'QBZ191Obsidian_20261215'
arg=a/'QBZ191ArgentFillet_20261217'
def files(base):
 for d,dirs,fs in os.walk(base):
  for name in dirs+fs:
   p=P(d)/name
   assert name.lower() not in {'work','.git','trash','retiredsources'} and not p.lstat().st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT,p
   if name in fs:yield p
def paths(lst):return sorted({p.resolve().as_posix() for p in lst if p.is_file()})
def save(name,data):(work/name).write_text(json.dumps(data,ensure_ascii=False,indent=1),'utf8')
if __name__=='__main__':
 roots=[r.resolve() for d in [s,a,b,u,u/'Weapons'] for r in d.glob('QBZ191*') if r.is_dir() and any(r.iterdir())]+[v,g,s/'HK416QBZ191Furniture20261001/QBZ191']
 allfiles=[p for r in roots for p in files(r)]
 candidates=[p for p in allfiles if 'BeforeSource' in p.parts and p.suffix.lower() in {'.cpp','.h','.ini','.inl'}]
 extras=[m/'Editions/QBZ191Collection_20261230.json',*list((root/'Source/FPSGAME').rglob('*QBZ191*.*'))]
 shared=[b/'M4FamilyReloadAndTossFix_20261229/Accepted_Final/accepted_manifest.json',s/'BareSkinV10_20261226/Master/M4_BareArmsV10.blend',b/'LegendaryIronSightAudit_20261225/cnc_irons_manifest.json',root/'Source/FPSGAME/Weapons/M4A1MW19Assets.h',*list((root/'Content/ColdSteelData').glob('*.json')),*list((root/'Content/Weapons/QBZ191').rglob('*.uasset')),*list((root/'Content/Weapons/M4A1_MW19_R8/QBZ191').rglob('*.uasset'))]
 prot=paths([p for p in allfiles if p not in candidates]+extras+shared)
 print(len(roots),len(allfiles),len(candidates),len(prot),sum(p.stat().st_size for p in allfiles))
 save('scope.json',dict(gun='QBZ191',id='AR05',roots=sorted(r.resolve().as_posix() for r in roots),extras=paths(extras),protected=prot,candidates=paths(candidates)))
