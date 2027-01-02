"""Guarded SL12 candidate creation, publication and corroboration within one queue window."""
from pathlib import Path
import ctypes,sys,os,hashlib,shutil,json,re,zipfile,subprocess
from datetime import datetime

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=True)
COMMAND=os.environ['FPSGAME_QUEUE_BATCH']
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ensure(ok,why):
    if not ok:raise ValueError(str(why))
def save(path,value):
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('x',encoding='utf8')as f:json.dump(value,f,ensure_ascii=False,indent=2)

SPEC=load(HERE/'recipe.json')
CODE='VM-DEFENSE-SL12-R03'
CONTENT=(ROOT/'Content').resolve()
DATA=CONTENT.parent
ART=DATA/'ArtProduction'
PROOF=ART/'StorageLayout/SlingStationLight-20270102-01a2cd38'/CODE
SOURCE=ART/'SourceAssets/Items'/SPEC['edition']
HISTORY=Path(os.environ.get('FPS_SL12_ARCHIVE','Y:/备份/FPSGAME_SearchlightRetopo-20270102'))
WORK=ROOT/'Work'/SPEC['edition']
HOST=WORK/('Host-'+COMMAND)
BASE=Path('WorldGeneration/TemperateHills/HighVillageDefense/Searchlight12')
LIVE=CONTENT/BASE
STAGE=HOST/'Content'/BASE
TEMP=DATA/'Work'/SPEC['edition']/COMMAND
RIG=('Head','Preview')
NAMES={k:'SM_SL12_'+k+'.uasset'for k in RIG}
OLD={Path(r['path']):r for r in load(PROOF/'prior.json')}

def regular(path):
    st=path.stat()
    ensure(path.is_file() and path.resolve()==path.absolute()and st.st_nlink==1 and not st.st_file_attributes&1025,path)
    return st
def status(path):
    s=regular(path)
    return dict(path=path.as_posix(),bytes=s.st_size,id=str(s.st_ino),volume=s.st_dev,sha256=sha(path),modified=s.st_mtime_ns)
def vault(name,files):
    folder=HISTORY/name
    folder.mkdir(parents=True,exist_ok=False)
    v=folder/'sources.zip'
    records=[]
    with zipfile.ZipFile(v,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=2)as z:
        for p in sorted(set(files)):
            ensure(p.resolve()==p.absolute(),p)
            key=p.as_posix().replace(':/','/')
            item=status(p);item['member']=key
            records.append(item);z.write(p,key)
    with zipfile.ZipFile(v)as z:
        ensure(sorted(z.namelist())==sorted(r['member']for r in records),name)
        for r in records:
            b=z.read(r['member'])
            ensure(len(b)==r['bytes'] and hashlib.sha256(b).hexdigest()==r['sha256']==sha(Path(r['path'])),r['member'])
    save(folder/'manifest.json',records)
    info=dict(id=CODE,file=v.as_posix(),zipSHA=sha(v),manifestSHA=sha(folder/'manifest.json'),count=len(records),bytes=sum(f['bytes']for f in records),verified=True,at=datetime.now().isoformat())
    save(folder/'verified.json',info);save(PROOF/(name+'.json'),info)

def require_own():
    sys.path.insert(0,str(ROOT/'Tools/AssetHygiene/CloseoutBoard'))
    import manage as ledger
    rows=ledger.extract(ledger.read(ledger.LIVE))[0]
    t=next(q for q in rows if q[0]==CODE)
    ensure(t[3]=='进行中' and t[5]==load(PROOF/'claim.json')[5],'Lost ledger authority')
    for r in rows:
        if r[0]==CODE or r[3]not in ('进行中','已计划','受阻'):continue
        ensure(not(ledger.overlap(r[7],t[7])or ledger.overlap(r[7],t[8])or ledger.overlap(r[8],t[7])),r[0])

def release_guard():
    ensure(not (PROOF/'Switched.json').exists(),'No automatic replay')
    require_own()
    for p,r in OLD.items():
        ensure(sha(p)==r['sha256'],('Changed upstream input',p))
    for name in NAMES.values():
        p=LIVE/name
        regular(p)
        for ext in ('.uexp','.ubulk','.uptnl'):ensure(not p.with_suffix(ext).exists(),p)
    return {key:status(LIVE/n)for key,n in NAMES.items()}

def prepare():
    initial=release_guard()
    ensure(not HOST.exists()and HOST.resolve()==HOST,'Choose a new queue ticket')
    ensure(not TEMP.exists()and TEMP.resolve()==TEMP,'Handoff path in use')
    STAGE.mkdir(parents=True,exist_ok=False)
    for p in sorted(LIVE.glob('*.uasset')):
        if p.name not in NAMES.values() and not p.name.startswith('M_SL12_'):continue
        if p.name=='M_SL12_Beam.uasset':continue
        out=STAGE/p.name
        with out.open('xb')as writer:writer.write(p.read_bytes())
        ensure(sha(out)==OLD[p]['sha256'],p)
    ensure(len(list(STAGE.glob('*.uasset')))==8,'Expected two meshes and six material inputs')
    save(HOST/'Input.json',dict(ticket=COMMAND,previous=initial))
    save(HOST/'SearchlightR3.uproject',dict(FileVersion=3,EngineAssociation='5.8',Plugins=[
        dict(Name=k,Enabled=True) for k in ['PythonScriptPlugin','EditorScriptingUtilities','GeometryScripting']]))
    print('Ready',HOST,flush=True)

def no_ui_editor():
    # Recheck even if the batch was admitted earlier: interactive launch is outside the queue.
    r=subprocess.run(['tasklist.exe','/FO','CSV','/NH','/FI','IMAGENAME eq UnrealEditor.exe'],capture_output=True,check=True)
    ensure(b'UnrealEditor.exe'.lower()not in r.stdout.lower(),'Outside UE opened. Preserve isolated results.')

def publish():
    baked=load(PROOF/('Baked-'+COMMAND+'.json'))
    ensure(load(HOST/'Input.json')['previous']==release_guard(),'Previous snapshot changed')
    for role,n in NAMES.items():
        p=STAGE/n;regular(p)
        ensure(sha(p)==baked['hashes'][role]!=OLD[LIVE/n]['sha256'],p)
        for ext in ('.uexp','.ubulk','.uptnl'):ensure(not p.with_suffix(ext).exists(),p)
        evidence=re.findall(rb'"RelativeFilename"\s*:\s*"([^"]+)"',p.read_bytes())
        expect=SOURCE/(p.stem+'.fbx')
        ensure(evidence and Path(evidence[0].decode('utf8')).resolve()==expect,(p,evidence[:1]))
    vault('Approved',[*(STAGE/name for name in NAMES.values()),*SOURCE.glob('*'),*HERE.glob('*.py'),*HERE.glob('*.ps1'),
                      HERE/'recipe.json',PROOF/'Rebuilt.json',PROOF/'geometry.json',PROOF/('Baked-'+COMMAND+'.json')])
    registered=release_guard()
    ensure(registered==load(HOST/'Input.json')['previous'],'Drift after archive')
    TEMP.mkdir(exist_ok=False,parents=True)
    paths={}
    for role,n in NAMES.items():
        src=STAGE/n;target=LIVE/n;new=TEMP/'Ready'/n;back=TEMP/'Previous/Content'/BASE/n
        ensure(new.drive==target.drive==back.drive and new.resolve()==new and back.resolve()==back and not back.exists(),back)
        new.parent.mkdir(parents=True,exist_ok=True);back.parent.mkdir(parents=True,exist_ok=True)
        with new.open('xb')as stream:stream.write(src.read_bytes())
        ensure(sha(new)==baked['hashes'][role],role)
        paths[role]=dict(source=target.as_posix(),candidate=sha(new),previous=registered[role],backup=back.as_posix(),ready=new.as_posix())
    save(PROOF/('Prepared-'+COMMAND+'.json'),paths)
    no_ui_editor()
    require_ue_ticket(__file__,writes=True)
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    for role in RIG:
        op=paths[role]
        ensure(status(Path(op['source']))==op['previous']and sha(Path(op['ready']))==op['candidate'],role)
        if not kernel.ReplaceFileW(op['source'],op['ready'],op['backup'],0,None,None):raise ctypes.WinError(ctypes.get_last_error())
        ensure(sha(Path(op['source']))==op['candidate'] and sha(Path(op['backup']))==op['previous']['sha256'],role)
    save(PROOF/'Switched.json',dict(ticket=COMMAND,files=paths))
    print('Installed',len(paths),flush=True)

def finish():
    new=load(PROOF/'Switched.json')
    result=load(PROOF/('Official-'+COMMAND+'.json'))
    for role,n in NAMES.items():
        ensure(sha(LIVE/n)==new['files'][role]['candidate'],role)
    for f in LIVE.glob('*.uasset'):
        if f.name not in NAMES.values():ensure(sha(f)==OLD[f]['sha256'],f)
    save(PROOF/'Release.json',dict(ticket=COMMAND,published=new,read=result,observed=datetime.now().isoformat()))
    print('Recovered both final meshes',flush=True)

if __name__=='__main__':
    {'prepare':prepare,'publish':publish,'finish':finish}[sys.argv[1]]()
