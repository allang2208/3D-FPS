"""Offline R12/R13 assembly. Stage only the registered production sources."""
from pathlib import Path
import sys,os,json,shutil,subprocess,hashlib,re
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
SC=HERE.parent/'SourceConsolidation'
sys.path.insert(0,str(SC/'Round13'))
from build13 import blender,preflight
from scenes import Scene,parse
ART=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))
DE='Weapons/DesertEagleArt20261216/'
INDEX='ProductionMasters_20261228/Editions/DesertEagleCollection_20261230.json'
T12='DE50X_V9_Standard_R12.blend'
T13='DE50X_V9_Standard_R13.blend'
BASE=DE+'Thumb_R12/'+T12
FINAL=DE+'Index_R13/'+T13
RECIPE=ROOT/'Tools/DE50X_Thumb_R12_20261217/set12.py'
def check(cond,description):
    if not cond:raise ValueError(str(description))
def sha(p):
    with p.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def save(p,v):
    with p.open('x',encoding='utf8')as fh:json.dump(v,fh,indent=2,ensure_ascii=False)
def config():
    cat=read(ART/INDEX)
    return cat['standard_actions']
def produce(folder,cfg,script,mode='assemble'):
    check(not folder.exists() and folder.resolve()==folder and folder.is_relative_to(ROOT/'Work'),'use a fresh work directory')
    cat=read(ART/INDEX);src={}
    original=FINAL if mode=='reference'else BASE
    check(sha(ART/original)==cat['sources'][original]['sha256']==cfg['sources'][original],original)
    check(sha(script)==cfg['entry_sha256']and sha(SC/'Round13/local_blender.py')==cfg['exporter_sha256'],'code revision')
    folder.mkdir(parents=True)
    def stage(source,rel,digest):
        dest=folder/rel
        check(source.resolve()==source and dest.resolve()==dest and dest.is_relative_to(folder),rel)
        dest.parent.mkdir(parents=True,exist_ok=True)
        with source.open('rb')as a,dest.open('xb')as b:shutil.copyfileobj(a,b)
        check(sha(dest)==digest,rel)
        src[rel]={'hash':digest}
    stage(ART/original,'Assets/'+original,cfg['sources'][original])
    refs=parse(Scene(folder/'Assets'/original))
    check(not refs['libraries'] and len(refs['external'])==14,'libraries or missing textures')
    for _,name,ref in refs['external']:
        check(ref.startswith('//'),ref)
        rel=((folder/'Assets'/original).parent/ref[2:]).resolve().relative_to(folder/'Assets').as_posix()
        check(rel in cat['images']and rel.startswith('ProductionMasters_20261228/Textures/'),rel)
        if 'Assets/'+rel not in src:stage(ART/rel,'Assets/'+rel,Path(rel).stem)
    stage(ART/(DE+'Thumb_R12/Timeline.json'),'Data/Timeline.json',cfg['timeline'])
    if mode=='assemble':
        stage(ART/(DE+'Index_R13/V9_Index_R13.npz'),'Data/V9_Index_R13.npz',cfg['correction'])
    stage(script,'set12.py',cfg['entry_sha256'])
    stage(SC/'Round13/local_blender.py','local_blender.py',cfg['exporter_sha256'])
    data=dict(group='Eagle',mode=mode,sources=src,jobs={Path(original).name:dict(input='Assets/'+original)},reference=cfg['reference'])
    save(folder/'input.json',data)
    preflight(folder,data)
    private=folder/'private';private.mkdir()
    env={k:v for k,v in os.environ.items()if not k.upper().startswith(('BLENDER_','PYTHON','FPS_'))}
    env.update(TEMP=str(private),TMP=str(private),APPDATA=str(private),USERPROFILE=str(private),HOME=str(private),
               XDG_CACHE_HOME=str(private),BLENDER_USER_EXTENSIONS=str(private/'ext'),BLENDER_USER_RESOURCES=str(private/'config'),
               PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    cmd=[str(blender),'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','3','--python-exit-code','61','-P',str(folder/'set12.py'),'--',str(folder)]
    with (folder/'build.log').open('xb')as log:
        child=subprocess.run(cmd,cwd=folder,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    check(child.returncode==0,(folder/'build.log').read_text('utf8',errors='replace')[-1600:])
    evidence=read(folder/'result.json')
    check(not evidence['denied']and all(x in evidence['verified']for x in src),folder)
    if mode=='assemble':
        check(FINAL not in str(src),'R13 must be generated')
        check(evidence['products']==cfg['approved'],'unmatched geometry or action signatures')
        check(evidence['assembled'][T13]==cfg['reference'],'different R13')
    return evidence
if __name__=='__main__':
    label=sys.argv[1]
    check(re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{2,70}',label),label)
    here=ROOT/'Work'/label
    evidence=produce(here,config(),RECIPE)
    print('DE50X',here,evidence['products'])
