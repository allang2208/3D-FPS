"""Reauthor the R61 quarry entrance from the survey-height region and parametric masters."""
from pathlib import Path
import json,sys,hashlib,subprocess,os,shutil
D=Path(__file__).resolve().parent
R=D.parents[4]
F=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration')
E=R/'SourceAssets/ProductionMasters_20261228/SiteNPCIcons/SD-QUARRY-R01'
T=R/'Tools/WorldGeneration'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def save(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
stage,place=sys.argv[1:];assert stage in ['isolated','official']
dst=Path(place).resolve();dst.mkdir(parents=True,exist_ok=False)
sub='QuarryCavern/EntranceV2/FBX'
manifest=sub+'/entrance-v2-manifest.json'
if stage=='isolated':
    paths=[T/n for n in ['QuarryCavern/build_cavern_entrance_v2_blender.py','VillageStable/PropsR43/props_geom.py','ForestVillage/build_quarry_camp_arch.py','ForestVillage/build_lumber_mill_arch.py']]+[F/'HillsForestPath/QuarryFloorUpgrade-R60/Terrain/region.i16']
    save(E/'entrance.json',dict(inputs={p.as_posix():digest(p)for p in paths},entry=paths[0].relative_to(R).as_posix()))
spec=read(E/'entrance.json')
for source,h in spec['inputs'].items():
    p=Path(source);q=dst/p.relative_to(R if p.suffix=='.py' else F);q.parent.mkdir(exist_ok=True,parents=True)
    assert digest(p)==h
    if p.suffix=='.py':
        s=p.read_text(encoding='utf-8-sig').replace(R.as_posix(),dst.as_posix()).replace(F.as_posix(),dst.as_posix())
        q.write_text(s,encoding='utf-8')
    else:shutil.copyfile(p,q);assert digest(q)==h
cmd=['E:/Program Files/Blender Foundation/Blender 5.1/blender.exe','--background','--factory-startup','--disable-autoexec','--threads','4','--python-exit-code','3','--python',str(dst/spec['entry'])]
with (dst/'run.log').open('wb')as f:
    subprocess.run(cmd,cwd=dst,stdout=f,stderr=subprocess.STDOUT,env={**os.environ,'TEMP':str(dst),'TMP':str(dst),'BLENDER_USER_CONFIG':str(dst/'factory')},check=True)
records=[]
for p in [F,dst]:
    item=read(p/manifest)
    for model in item['meshes']:
        for lod in model['lods']:
            f=Path(lod['file']);assert f.is_relative_to(p) and f.is_file() and f.stat().st_size>0
            lod['file']=f.name
    records.append(item)
assert records[0]==records[1],[(k,a,b)for k,a,b in [(key,records[0][key],records[1][key])for key in records[0]] if a!=b]
save(D/('entrance-'+stage+'.json'),dict(command=cmd,inputs=spec['inputs'],geometry=records[0],generated={p.name:digest(p)for p in (dst/sub).glob('*.fbx')}))
print(stage,len(records[0]['meshes']))
