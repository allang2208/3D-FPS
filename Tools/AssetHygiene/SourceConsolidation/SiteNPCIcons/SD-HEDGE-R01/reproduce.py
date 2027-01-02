"""Rebuild the listed scene exchange branches using the production generators.
Run with Python 3.11, specifying branch, isolated or official, and a new scratch directory.
No asset writes, no saved editor state, no previous outputs as generation inputs.
"""
from pathlib import Path
import hashlib,os,sys,json,shutil,subprocess,re
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,obj):
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
R=Path(__file__).resolve().parents[5]
A=Path('F:/FPSGAMEData/ArtProduction')
B=A/'SourceAssets/WorldGeneration'
bl=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
branch,stage,where=sys.argv[1:4]
assert stage in ('isolated','official') and branch in ('WIND','HEDGE','QUARRY','REST')
place=Path(where).resolve();place.mkdir(parents=True,exist_ok=False)
code='SD-'+branch+'-R01'
here=Path(__file__).resolve().parents[1]/code
edition=R/'SourceAssets/ProductionMasters_20261228/SiteNPCIcons'/code
author=R/'Tools/WorldGeneration'
inputs={}
def register(path,name=None):
    name=str(name or path.relative_to(R)).replace('\\','/')
    if stage=='isolated':inputs[name]={'path':path.resolve().as_posix(),'sha256':sha(path)}
if branch=='WIND':
    tool=author/'VillageWindmill'
    reference=A/'HillsVillageWindmill/GameR1/Exchange'
    script=tool/'export_game_meshes.py'
    for stem in ['export_game_meshes','machine_fit','walk_fit','hoist_fit']:register(tool/(stem+'.py'))
    root=R/'SourceAssets/HillsVillageWindmill/ComponentsR2'
    register(root/'catalog.json')
    for stem in ['building','millkit','drive','exterior','milling']:register(root/'Author'/(stem+'.py'))
    if stage=='isolated':
        for part in read(reference/'geometry.json')['parts']:
            for sub in part['sources']:
                if sub.startswith(('Masters/','Meshy/')):register(A/'HillsVillageWindmill/ComponentsR2'/sub,root.relative_to(R)/sub)
    arg=[];routes={reference.as_posix():(place/'Exchange').as_posix()}
elif branch=='HEDGE':
    root=B/'HedgeMaze'
    reference=root/'WarmupSideCorridors_20261230'
    script=author/'HedgeMaze/WarmupSideCorridors/trim_camp_terrain_side_corridors_blender.py'
    register(script)
    register(root/'MeshesV18/SM_HM_CampTerrain_Trimmed.fbx','MeshesV18/SM_HM_CampTerrain_Trimmed.fbx')
    routes={root.as_posix():place.as_posix()};arg=[]
elif branch=='QUARRY':
    root=B/'QuarryCavern/AIReliefFloor_T1V3_HighRelief_20261209'
    script=author/'QuarryCavern/process_t1_v3_highrelief.py'
    register(script)
    for key in ('t1_crys','t1_grit'):
        for d,s in [('01_Images','seamless_delit.png'),('02_Relief','depth_16bit.png'),('03_BakedPBR','AO_2k.png'),('03_BakedPBR','N_2k.png')]:
            f=root/d/(key+'_'+s)
            register(f,f.relative_to(root))
    routes={root.as_posix():place.as_posix()};arg=['--pack-pbr']
else:
    script=R/'Tools/FurnitureRest/refine_bed_family_support.py'
    root=R/'SourceAssets/FurnitureRest20261022'
    for src in ['refine_bed_family_support.py','meshy_bed.py','refine.py']:register(script.parent/src)
    for src in ['authored.json','clip_metadata.json','baseline_routes.json','baseline.json','fit_parameters.json','inventory.json','type_updates.json','review_config.json','Geometry/index.json','assets_saved.json']:register(root/'BedFamilyReuse20261024'/src)
    for src in ['MeshySitLieBed37120261024/retargeted.json','MeshySitLieBed37120261024/source_world.json','ChairReuse20261024/authored.json','MeshyBed20261024/support_fit.json','RefineV2/Geometry/index.json']:register(root/src)
    register(R/'SourceAssets/PlayerDeath20261006/authoring-input.json')
    register(R/'Content/ColdSteelData/furniture_rest.json')
    if stage=='isolated':
        for fp in (root/'RefineV2/Geometry').glob('*.json'):register(fp)
        for v in read(root/'BedFamilyReuse20261024/Geometry/index.json').values():
            path=root/'BedFamilyReuse20261024/Geometry'/v
            if path.is_relative_to(root) and path.is_file():register(path)
    routes={};arg=[]
if stage=='isolated':save(edition/'recipe.json',dict(branch=branch,inputs=inputs,entry=script.relative_to(R).as_posix()))
spec=read(edition/'recipe.json')
for name,entry in spec['inputs'].items():
    file=Path(entry['path'])
    out=place/name
    assert file.is_file() and out.resolve().is_relative_to(place) and not out.exists()
    out.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(file,out)
    assert sha(out)==entry['sha256']==sha(file)
launcher=place/spec['entry']
text=launcher.read_text(encoding='utf-8-sig')
for old,new in routes.items():
    assert old in text
    text=text.replace(old,new)
if branch=='QUARRY':
    text=re.sub(r'Path\("[A-Z]:/[^"]+"\)',lambda m:m[0]if place.as_posix() in m[0]else 'Path("disabled_offline_input")',text)
if branch=='REST':
    # Body/head preview sidecars were purged separately. They are only copied after all outputs.
    line="for name in ('body.json','head.json'):shutil.copy2(BASE/'ReviewSaved'/name,OUT/'ReviewSaved'/name)"
    assert text.count(line)==1
    text=text.replace(line,'# Optional post-export preview copies omitted')
launcher.write_text(text,encoding='utf-8')
exe=[str(bl),'--background','--factory-startup','--disable-autoexec','--threads','5','--python-exit-code','3','--python']if branch in ('WIND','HEDGE')else[sys.executable,'-B','-I','-X','utf8']
cmd=exe+[str(launcher)]+arg
with (place/'run.log').open('wb')as f:
    subprocess.run(cmd,cwd=place,stdout=f,stderr=subprocess.STDOUT,env={**os.environ,'TEMP':str(place),'TMP':str(place),'BLENDER_USER_CONFIG':str(place/'factory'),'OPENBLAS_NUM_THREADS':'1'},check=True)
receipt=dict(command=cmd,recipe=sha(edition/'recipe.json'),adaptedScript=sha(launcher),pathOverrides=routes,log=(place/'run.log').read_text(errors='replace')[-380:])
if branch=='WIND':
    orig=read(reference/'geometry.json')
    new=read(place/'Exchange/geometry.json')
    for obj in [orig,new]:obj.pop('source')
    assert new==orig,[(j['id'],[k for k in j if j[k]!=p[k]])for j,p in zip(new['parts'],orig['parts'])if j!=p]
    receipt['productionGeometry']=new
    receipt['exports']={p['id']:sha(place/'Exchange'/p['file'])for p in new['parts']}
    receipt['boundaries']='Compare all dimensions, datums, material slots, fitted pivots, triangles and stair geometry, excluding variable FBX metadata. No UE tangent repair run.'
elif branch=='HEDGE':
    new=read(place/reference.name/'terrain_trim_receipt.json')
    orig=read(reference/'terrain_trim_receipt.json')
    for obj in [orig,new]:
        for field in ('out_fbx','src_fbx'):obj.pop(field)
    assert new==orig,(new,orig)
    receipt['productionGeometry']=new
    receipt['fbx']=sha(place/reference.name/'SM_HM_CampTerrain_SideCorridorsTrimmed.fbx')
elif branch=='QUARRY':
    rel=Path('03_BakedPBR/UE5_Ready')
    files={p.name:sha(p)for p in (place/rel).glob('*.png')}
    assert len(files)==6 and all(sha(root/rel/name)==digest for name,digest in files.items())
    receipt['outputs']=files
    receipt['heightAtlasPreserved']=sha(root/rel/'T_CAV_OrgT1_Height_RGBA.png')
else:
    out=root/'BedFamilyReuse20261025'
    rebuilt=place/out.relative_to(R)
    h=sha(rebuilt/'authored.json')
    assert h==sha(out/'authored.json')==read(out/'assets_saved.json')['source_sha256']
    receipt['authorSha']=h
    receipt['clipCount']=len(read(rebuilt/'authored.json')['clips'])
    receipt['metadataMatches']=sha(out/'clip_metadata.json')==sha(rebuilt/'clip_metadata.json')
    receipt['config']=sha(R/'Content/ColdSteelData/furniture_rest.json')
save(here/(stage+'.json'),receipt)
print(branch,stage,'reconstructed')
