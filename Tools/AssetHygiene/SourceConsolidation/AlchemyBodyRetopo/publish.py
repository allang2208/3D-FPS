"""Stage a content-only host and switch its sole FBX-derived package under one UE ticket."""
from pathlib import Path
import hashlib,os,sys,ctypes,subprocess,json,shutil,zipfile,datetime
from ctypes import wintypes
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=True)
ticket=os.environ['FPSGAME_QUEUE_BATCH']
DATA=(ROOT/'Content').resolve().parent;ART=DATA/'ArtProduction'
AUD=ART/'StorageLayout/SlingStationLight-20270102-01a2cd38/FW-POTION-R03'
DST=ART/'SourceAssets/Building/PotionWorkbench/AlchemyBodyRetopo-20270102'
WORK=ROOT/'Work/AlchemyBodyRetopo-20270102';HOST=WORK/('Host-'+ticket)
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(q):return json.loads(q.read_bytes())
def need(v,msg):
    if not v:raise ValueError(msg)
def save(p,d):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x',encoding='utf8')as f:json.dump(d,f,indent=2,ensure_ascii=False)
def copy(p,q):
    q.parent.mkdir(parents=True,exist_ok=True)
    with p.open('rb')as f,q.open('xb')as g:shutil.copyfileobj(f,g)
    need(sha(p)==sha(q),q)
def regular(p):
    need(p.resolve()==p.absolute()and p.stat().st_nlink==1 and not p.lstat().st_file_attributes & 1025,p)
def noeditor():
    r=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',
        "if (Get-Process -Name UnrealEditor,UnrealEditor-Cmd -ErrorAction SilentlyContinue) { exit 20 }; exit 0"],
        creationflags=subprocess.CREATE_NO_WINDOW)
    need(not r.returncode,'External editor appeared, preserve candidate and stop')
rule=load(HERE/'policy.json')
suffix=Path(rule['package'][6:]+'.uasset')
old=DATA/'Content'/suffix
candidate=HOST/'Content'/suffix
records=load(AUD/'BodyInputs.json')
nas=Path(load(AUD/'BodyBaseline.json')['archive']).parent.parent
def baseline():
    need(not (AUD/'Release.json').exists()and not (AUD/'InFlight.json').exists(),'Existing publication')
    for row in records:
        p=Path(row['source'])
        need(p.stat().st_mtime_ns==row['mtimeNs']and sha(p)==row['sha256'],('Baseline changed',p))
    for path,sig in load(AUD/'Produced.json')['files'].items():need(sha(Path(path))==sig,path)
    for extra in ('.uexp','.ubulk','.uptnl'):need(not old.with_suffix(extra).exists(),'Split package')
    regular(old)
    need(sha(old)==rule['legacy'],'Changed live mesh')
def create():
    noeditor();baseline()
    need(HOST.resolve()==HOST and not HOST.exists(),'Host in use')
    HOST.mkdir()
    save(HOST/'AlchemyBody.uproject',dict(FileVersion=3,EngineAssociation='5.8',Plugins=[
         dict(Name=k,Enabled=True)for k in ('PythonScriptPlugin','EditorScriptingUtilities')]))
    for record in records:
        p=Path(record['source'])
        if p.is_relative_to(DATA/'Content'):
            copy(p,HOST/p.relative_to(DATA))
    need(sha(candidate)==rule['legacy'],'Old package copy')
    save(AUD/('Host-'+ticket+'.json'),{'ticket':ticket,'source':sha(old)})
def publish():
    noeditor();baseline()
    approved=load(AUD/('Candidate-'+ticket+'.json'))
    regular(candidate)
    need(Path(approved['path'])==candidate and approved['sha256']==sha(candidate),'Wrong candidate')
    need(not any(candidate.with_suffix(s).exists()for s in ['.uexp','.ubulk','.uptnl']),'Unexpected additional package')
    folder=nas/('BodyApproved-'+ticket)
    folder.mkdir()
    members={}
    for label,base in [('Tools',HERE),('Master',DST)]:
        for file in base.iterdir():
            if file.is_file():members[label+'/'+file.name]=file
    members['Content/'+suffix.as_posix()]=candidate
    for pe in [AUD/(key+'-'+ticket+'.json')for key in ('Candidate','Prepared','Initial')]+[AUD/'Isolated.json',AUD/'Produced.json']:
        members['Proof/'+pe.name]=pe
    manifest={key:dict(sha256=sha(v),bytes=v.stat().st_size)for key,v in members.items()}
    archive=folder/'sources.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_STORED)as out:
        for key,slot in members.items():out.write(slot,key)
    first=sha(archive)
    with zipfile.ZipFile(archive)as dec:
        need(sorted(dec.namelist())==sorted(members),'Archive member set')
        for key,v in manifest.items():
            with dec.open(key)as f:
                need(hashlib.file_digest(f,'sha256').hexdigest()==v['sha256']==sha(members[key]),key)
            need(dec.getinfo(key).file_size==v['bytes'],key)
    need(first==sha(archive),'Archive changed')
    save(folder/'manifest.json',manifest)
    proof=dict(id='FW-POTION-R03',ticket=ticket,archive=archive.as_posix(),sha256=first,count=len(members),
        bytes=sum(v['bytes']for v in manifest.values()),manifestSha=sha(folder/'manifest.json'),verified=datetime.datetime.now().isoformat())
    save(folder/'verified.json',proof);save(AUD/('BodyApproved-'+ticket+'.json'),proof)
    base=DATA/'Work/AlchemyBodyRetopo-20270102'/ticket
    newfile=base/'Staged'/suffix
    backup=base/'Previous/Content'/suffix
    need(newfile.resolve()==newfile and backup.resolve()==backup and not base.exists(),'Redirected output')
    need(newfile.drive==old.drive==backup.drive,'Wrong physical volume')
    copy(candidate,newfile);backup.parent.mkdir(parents=True)
    baseline();noeditor()
    require_ue_ticket(__file__,writes=True)
    record=dict(ticket=ticket,before=sha(old),after=sha(newfile),source=old.as_posix(),backup=backup.as_posix())
    need(record['after']==approved['sha256'],'Candidate changed')
    save(AUD/'InFlight.json',record)
    api=ctypes.WinDLL('kernel32',use_last_error=True)
    if not api.ReplaceFileW(str(old),str(newfile),str(backup),0,None,None):raise ctypes.WinError(ctypes.get_last_error())
    need(sha(old)==record['after']and sha(backup)==record['before'],'Failed package switch')
    save(AUD/'Release.json',record)
def seal():
    record=load(AUD/'Release.json');summary=load(AUD/('Official-'+ticket+'.json'))
    need(summary['sha256']==sha(old)==record['after'],'Formal package changed')
    save(AUD/'Official.json',dict(summary,publication=record,readback=datetime.datetime.now().isoformat()))
if __name__=='__main__':
    {'create':create,'publish':publish,'seal':seal}[sys.argv[1]]()
