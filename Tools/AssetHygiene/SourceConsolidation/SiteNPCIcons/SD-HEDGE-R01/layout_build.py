"""Acquire only current subjects, the matching generator and the two offline reader modules."""
from pathlib import Path
import sys,os,hashlib,json,shutil,subprocess,gzip
base=Path(__file__).resolve().parent
R=base.parents[4]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def read(p):return json.loads(p.read_bytes())
key,mode,where=sys.argv[1:]
assert mode in ('isolated','official')
dst=Path(where).resolve();dst.mkdir(exist_ok=False,parents=True)
edition=R/'SourceAssets/ProductionMasters_20261228/SiteNPCIcons'/('SD-'+key+'-R01')
here=base.parent/edition.name
if mode=='isolated':
    level,code={'HEDGE':('GameMaps/Design/L_HedgeMaze_Subject','Dungeons/HedgeMazeDungeonGenerator'),'QUARRY':('GameMaps/Design/L_QuarryCavern_Subject','Dungeons/MineCavernDungeonGenerator'),'WIND':('WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage','WorldGeneration/HillsWindmill')}[key]
    paths={'level.umap':R/'Content'/(level+'.umap'),'generator.cpp':R/'Source/FPSGAME'/(code+'.cpp'),'scene_layout.py':base/'scene_layout.py','formats.py':base.parents[1]/'ArcanaRetirement/Monster/formats.py'}
    save(edition/'layout.json',{k:dict(source=p.relative_to(R).as_posix(),sha256=sha(p))for k,p in paths.items()})
recipe=read(edition/'layout.json')
save(dst/'recipe.json',recipe)
for name,x in recipe.items():
    p=R/x['source']
    shutil.copyfile(p,dst/name)
    assert sha(p)==sha(dst/name)==x['sha256']
subprocess.run([sys.executable,'-B','-I','-X','utf8',str(dst/'scene_layout.py'),key],cwd=dst,check=True)
result=read(dst/'exchange.json')
fingerprints={}
for name in result['imports']:
    p=R/'Content'/name[6:]
    p=p.with_suffix('.uasset')if p.with_suffix('.uasset').exists()else p.with_suffix('.umap')
    assert p.is_file(),p
    fingerprints[name]=sha(p)
metrics=dict(sha256=sha(dst/'exchange.json'),records=len(result['entities']),meshModels=len(result['meshUsers']),meshLinks=sum(map(len,result['meshUsers'].values())),instances=sum(len(r.get('localInstanceMatrices',[]))for r in result['entities']),imports=len(fingerprints),routes=result['routes'],packageHashes=fingerprints)
if mode=='official':
    assert read(here/'layout-isolated.json')==metrics
    (edition/'layout.json.gz').write_bytes(gzip.compress((dst/'exchange.json').read_bytes(),mtime=0))
    assert gzip.decompress((edition/'layout.json.gz').read_bytes())==(dst/'exchange.json').read_bytes()
save(here/('layout-'+mode+'.json'),metrics)
print(key,mode,{k:v for k,v in metrics.items()if isinstance(v,int)})
