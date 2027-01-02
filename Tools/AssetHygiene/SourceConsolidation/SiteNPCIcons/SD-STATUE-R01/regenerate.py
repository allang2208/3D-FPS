"""Recreate the five licensed sculptures in an empty directory from their published sources."""
import hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
edition=ROOT/'SourceAssets/ProductionMasters_20261228/SiteNPCIcons/SD-STATUE-R01'
def digest(f):
    with f.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def data(f):return json.loads(f.read_text(encoding='utf-8-sig'))
def save(f,d):
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
stage=sys.argv[1]
assert stage in ('isolated','official')
dst=Path(sys.argv[2]).resolve()
dst.mkdir(parents=True,exist_ok=False)
if stage=='isolated':
    src=ROOT/'SourceAssets/DungeonStatueSet20260922'
    paths=[src/'Config/statues.json',src/'Scripts/prepare_statues.py',*sorted((src/'Source').glob('*/source/**/*.*'))]
    recipe=dict(root=src.relative_to(ROOT).as_posix(),sources={f.relative_to(src).as_posix():digest(f) for f in paths if f.is_file()},blender="E:/Program Files/Blender Foundation/Blender 5.1/blender.exe",baseline='Receipts/prepare.json',catalog='Content/ColdSteelData/shrines.json')
    save(edition/'recipe.json',recipe)
recipe=data(edition/'recipe.json')
src=ROOT/recipe['root']
for rel,h in recipe['sources'].items():
    p=src/rel; q=dst/rel;assert digest(p)==h
    q.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,q);assert digest(q)==h
for mtl in dst.rglob('*.mtl'):
    for s in mtl.read_text(errors='ignore').splitlines():
        if s.startswith('map_'):assert (mtl.parent/s.split()[-1]).resolve().is_relative_to(dst)
bl=Path(recipe['blender'])
cmd=[str(bl),'--background','--factory-startup','--disable-autoexec','--threads','5','--python-exit-code','3','--python',str(dst/'Scripts/prepare_statues.py'),'--',str(dst)]
with (dst/'build.log').open('wb') as f:
    subprocess.run(cmd,cwd=dst,env={**os.environ,'TEMP':str(dst),'TMP':str(dst),'BLENDER_USER_CONFIG':str(dst/'factory')},stdout=f,stderr=subprocess.STDOUT,check=True)
model=data(dst/'Receipts/prepare.json')['statues']
base=data(src/recipe['baseline'])['statues']
catalog=data(ROOT/recipe['catalog'])['statues']
assert len(model)==5 and model.keys()==base.keys()
results={}
for key,m in model.items():
    b=base[key]
    attrs=['tris','verts','has_custom_normals','target_height_m','normalised_size_m','scale_factor','yaw_applied_deg','up_axis_in_source','pivot','license','uid','stage']
    assert all(m[k]==b[k] for k in attrs),(key,[(k,m[k],b[k]) for k in attrs if m[k]!=b[k]])
    texture=Path(m['game_texture']['path'])
    assert digest(texture)==digest(src/'Textures'/texture.name)
    assert Path(m['source_obj']).is_relative_to(dst) and Path(m['source_atlas']).is_relative_to(dst)
    assert Path(m['fbx']).stat().st_size>0 and Path(m['editable_source']).stat().st_size>0
    results[key]={**{k:m[k]for k in attrs},'texture':digest(texture),'fbx':digest(Path(m['fbx'])),'blend':digest(Path(m['editable_source'])),'officialFBX':digest(src/'Authored'/Path(m['fbx']).name)}
bindings={v['id']:{'mesh':v['mesh'],'package':digest(ROOT/'Content'/(v['mesh'].split('.')[0][6:]+'.uasset')),'yaw':v.get('front_local_yaw_deg')}for v in catalog}
assert set(model)<=bindings.keys()
save(HERE/(stage+'.json'),dict(branches=results,comparisons='OBJ source, pivot, rotation, dimensions, topology, normals and production texture bytes. Blender scene and FBX metadata vary by run.',catalog=bindings,inputs=recipe['sources'],factoryCommand=cmd,tool=digest(bl),consumers=[p.relative_to(ROOT).as_posix() for p in (ROOT/'Source/FPSGAME').rglob('*.cpp') if 'RandomShrine::' in p.read_text(errors='ignore')]))
print(stage,len(results),len(bindings))
