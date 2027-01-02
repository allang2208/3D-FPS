"""Pin the two active rigid objects, preserve the 30 skinned harnesses and the binding inputs."""
import json, os, sys, re, hashlib, zipfile, shutil, stat
from datetime import datetime
from pathlib import Path as P
HERE=P(__file__).resolve().parent
ROOT=HERE.parents[3]
BATCH='SlingRetopo-20270102'
ID='WR-SIMPLE-SLING-BAG-LOD-R01'
KEY='ue_simple_sling_bag'
DATA=(ROOT/'Content').resolve()
D=DATA/'ColdSteelData'
ART=DATA.parent/'ArtProduction'
OUT=ART/'StorageLayout'/BATCH
MASTER=ART/'SourceAssets/Equipment'/BATCH
M=ROOT/'SourceAssets/ProductionMasters_20261228/WearableEditions'
NAS=P(os.environ.get('FPSGAME_SLING_VAULT','Y:/备份/FPSGAME_SlingRetopo-20270102'))
JOB=ROOT/'Work'/BATCH
MESHOPT=ROOT/'Tools/WorldGeneration/MinerDetailR1_20270101/meshoptimizer_1_3_0/meshopt_simplifier.mjs'
BLENDER=P(os.environ.get('FPS_BLENDER_EXE','E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'))
def load(p):return json.loads(p.read_bytes())
def save(p,doc):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x',encoding='utf8')as f:json.dump(doc,f,ensure_ascii=False,indent=2)
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check(v,reason):
    if not v:raise RuntimeError(str(reason))
def paths(v):
    if isinstance(v,str):
        if v.startswith('/Game/'):yield v.split('.')[0]
    elif isinstance(v,dict):
        for x in v.values():yield from paths(x)
    elif isinstance(v,list):
        for x in v:yield from paths(x)
def route():
    body=load(D/'player_body.json')
    item=load(D/'items.json')[KEY]
    jason=body['outfits'][KEY]
    kaitlin=body['body_variants']['kaitlin']['outfits'][KEY]
    check('world_mesh' not in item and 'ue_equipment_icon_mesh' not in item, 'New item override')
    rigs={}
    for name,config in [('Jason',jason),('Kaitlin',kaitlin)]:
        check(len(config['world_mesh_by_shirt'])==14 and len(config['hanging_pack_by_shirt'])==14,'Shirt variants changed')
        check(config['rigid_pack']['mesh']==jason['rigid_pack']['mesh'] and config['world_static_mesh']==jason['world_static_mesh'],'Additional companion')
        rigs[name]=config
    return dict(item=item,bodies=rigs,roles=dict(Pouch=jason['rigid_pack']['mesh'].split('.')[0],World=jason['world_static_mesh'].split('.')[0]))
def physical(key):
    check(key.startswith('/Game/Characters/') and '..'not in key,key)
    p=(DATA/(key[6:]+'.uasset')).resolve(strict=True)
    check(p.is_relative_to(DATA) or p.is_relative_to((ROOT.parent/'FPSGAMEData/Content').absolute()),p)
    check(not any(p.with_suffix(ext).exists()for ext in ['.ubulk','.uexp','.uptnl']),p)
    return p
def permit():
    sys.path.insert(0,str(ROOT/'Tools/AssetHygiene/CloseoutBoard'))
    import manage
    rows=manage.extract(manage.read(manage.LIVE))[0]
    r=next(r for r in rows if r[0]==ID)
    check(r[3]=='进行中' and r[5]=='01a2cd38-c906-77c3-9e61-d23f5259551b','Task or owner changed')
    for key in route()['roles'].values():
        p=physical(key).as_posix()
        check(manage.overlap(p,r[7]),'Unclaimed active model')
        for other in rows:
            if other[0]!=ID and other[3]in ('受阻','进行中','已计划'):
                check(not manage.overlap(p,other[7]) and not manage.overlap(p,other[8]),'Conflicting owner '+other[0])
    return r
def volume(tag,files):
    vault=NAS/tag
    vault.mkdir(parents=True,exist_ok=False)
    members=[]
    zipfile_path=vault/'source.zip'
    with zipfile.ZipFile(zipfile_path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1)as z:
        for p in sorted(set(p.resolve(strict=True)for p in files)):
            check(p.is_file()and not p.stat().st_file_attributes&1024,p)
            name=p.drive[0]+p.as_posix()[2:]
            members.append(dict(source=p.as_posix(),member=name,bytes=p.stat().st_size,sha256=sha(p)))
            z.write(p,name)
    with zipfile.ZipFile(zipfile_path)as z:
        check(sorted(z.namelist())==sorted(x['member']for x in members),'Unverified archive')
        for x in members:
            key=x['member']
            with z.open(key)as f:check(hashlib.file_digest(f,'sha256').hexdigest()==x['sha256'],key)
            check(z.getinfo(key).file_size==x['bytes'] and sha(P(x['source']))==x['sha256'],key)
    save(vault/'manifest.json',members)
    verify=dict(file=zipfile_path.as_posix(),zipSHA=sha(zipfile_path),count=len(members),bytes=sum(x['bytes']for x in members),manifestSHA=sha(vault/'manifest.json'),verified=datetime.now().isoformat())
    save(vault/'verified.json',verify)
    save(OUT/(tag+'.json'),verify)
    print(tag,verify['count'],verify['bytes'],flush=True)
def main():
    task=permit()
    configs=route()
    catalog=load(M/KEY/'index.json')
    allmodels={r['package']:r for r in catalog['geometry'].values()}
    check(set(paths(configs))==set(allmodels)and len(allmodels)==32,'Unexpected model set')
    roles=configs['roles']
    harnesses={};models={};inputs=[]
    for q,r in sorted(allmodels.items()):
        p=physical(q)
        check(r['sha256']==sha(p),q)
        inputs.append(M/r['input'])
        if q in roles.values():
            name=next(k for k,v in roles.items()if v==q)
            check(r['kind']=='StaticMesh'and len(r['triangles'])==4,q)
            models[name]=dict(record=r,physical=p.as_posix())
        else:
            check(r['kind']=='SkeletalMesh' and r['vertices'] and len(r['vertices'])==3,q)
            harnesses[q]=dict(sha256=r['sha256'],physical=p.as_posix(),vertices=r['vertices'])
            inputs.append(p)
    check(len(models)==2 and len(harnesses)==30,'Active target quantity')
    JOB.mkdir(parents=True,exist_ok=False)
    OUT.mkdir(parents=True,exist_ok=False)
    MASTER.mkdir(parents=True,exist_ok=False)
    save(OUT/'Claim.json',task)
    save(OUT/'Routing.json',dict(usage=configs,targets=models,harnesses=harnesses))
    volume('Baseline',[physical(q)for q in roles.values()])
    inputs+=[M/KEY/'index.json',M/KEY/'PackageGraph.json',M/'Shared/index.json',D/'player_body.json',D/'items.json',D/'modular_outfits.json',D/'Icons/ue_simple_sling_bag.png',ROOT/'Source/FPSGAME/UI/ColdSteelPickupMeshBounds.inl',ROOT/'SourceAssets/ProductionMasters_20261228/PickupBounds/Measured.json']
    for folder in [ROOT/'SourceAssets/SimpleSlingBag20261022',ROOT/'Tools/SimpleSlingBag',DATA/'Characters/SimpleSlingBag20261022/Textures',DATA/'Characters/SimpleSlingBag20261022/Materials']:
        inputs += [p for p in folder.rglob('*')if p.is_file()and '__pycache__'not in p.parts and not p.name.startswith(('build-','publish-'))]
    inputs+=list((DATA/'Characters/SimpleSlingBag20261022').glob('M_*.uasset'))
    inputs+=[HERE/'prepare.py',OUT/'Routing.json',MESHOPT]
    volume('Inputs',inputs)
if __name__=='__main__':main()
