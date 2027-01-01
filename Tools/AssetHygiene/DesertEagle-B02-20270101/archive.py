"""B-02 archive and readback only. This tool never removes, moves, or publishes sources."""
from pathlib import Path
import os,sys,ctypes,hashlib,json,zipfile,shutil
TOOL=Path(__file__).resolve().parent
ROOT=TOOL.parents[2]
sys.path.insert(0,str(TOOL.parent/'CloseoutBoard'))
from manage import load,write,read,LIVE,extract,session,overlap
DOC=ROOT/'Docs/Production/DesertEagle-B02-20270101'
WORK=ROOT/'Work/DesertEagle-B02-20270101'
ARCH=Path('F:/FPSGAMEData/RetiredSources/待转存NAS/武器/手枪/PI-HG04-B02-R01/20270101-1534')
REC=Path('F:/FPSGAMEData/ArtProduction/StorageLayout/DesertEagle-B02-20270101')
RULE=load(DOC/'scope.json')
A=Path(RULE['root'])
E=A/'Weapons/DesertEagleArt20261216'
IDX=Path(RULE['index'])
R12=ROOT/'Tools/DE50X_Thumb_R12_20261217'
R11=ROOT/'Tools/DE50X_Release_R11_20261217'
SC=ROOT/'Tools/AssetHygiene/SourceConsolidation'
P13=SC/'Round13'
PROFILE=A/'ProductionMasters_20261228/SourceRetirement13/Eagle.json'
ID='PI-HG04-B02-R01'
def require(v,msg):
    if not v:raise RuntimeError(str(msg))
def sha(p):
    with p.open('rb')as file:return hashlib.file_digest(file,'sha256').hexdigest()
def guard():
    table=extract(read(LIVE))[0];mine=next(x for x in table if x[0]==ID)
    require(mine[3]=='进行中'and mine[5]==session(),ID)
    for r in table:
        if r[0]!=ID and r[3]in ('进行中','受阻'):
            require(not (overlap(mine[7],r[7])or overlap(mine[7],r[8])or overlap(mine[8],r[7])),r[0])
    return mine
def key(p):
    for base,label in ((ROOT,'Project'),(Path('F:/FPSGAMEData'),'FData')):
        if p.is_relative_to(base):return label+'/'+p.relative_to(base).as_posix()
    raise ValueError(p)
def disk(k):
    label,n=k.split('/',1);p={'Project':ROOT,'FData':Path('F:/FPSGAMEData')}[label]/n
    require(key(p)==k and '..'not in p.parts,k)
    return p
def alloc(p):
    hi=ctypes.c_ulong()
    fn=ctypes.WinDLL('kernel32',use_last_error=True).GetCompressedFileSizeW
    fn.restype=ctypes.c_ulong
    low=fn(str(p),ctypes.byref(hi))
    require(low!=0xffffffff or ctypes.get_last_error()==0,p)
    return (hi.value<<32)+low
def attrs(p):
    s=p.lstat()
    require(p.is_file()and p.resolve()==p and not s.st_file_attributes&1024,p)
    return dict(size=s.st_size,mtime=s.st_mtime_ns,id=str(s.st_ino),volume=str(s.st_dev),links=s.st_nlink,attributes=s.st_file_attributes,allocated=alloc(p))
def groups():
    scope=load(IDX)
    require(sha(IDX)==RULE['before'],'index drift')
    files=set()
    def add(p):
        require(p.exists(),p)
        if p.is_file():files.add(p);return
        for sub in p.rglob('*'):
            require(not sub.lstat().st_file_attributes&1024,sub)
            if sub.is_file()and '__pycache__'not in sub.parts and sub.suffix!='.pyc':files.add(sub)
    for n in RULE['scenes']:
        spec=scope['sources'][n]
        require(sha(A/n)==spec['sha256']and sha(A/spec['recipe'])==spec['recipe_sha256'],n)
        require(n not in scope['held'] and not spec['dependencies'],n)
        add((A/n).parent);add(A/spec['recipe'])
    for n in ('Set_R7','Motion_R8','Last_R9','Index_R10','Release_R11','Thumb_R12'):
        add(ROOT/'Tools'/('DE50X_'+n+'_20261217'))
    add(IDX);add(E/'Thumb_R12/Recipe/set12.py')
    originals=set(files)
    require(all(Path(p)in originals for p in RULE['retire']),'missing retirement member')
    for n in ('Thumb_R12','Index_R13','Game_R13','V9_Retarget_Base_A','V2_2','Direct_R6','ViewStudy_R4'):add(E/n)
    for n in ('IndexFit_20261217','DE50X_Retarget_R6_20261217','DE50X_V9_Target_20261217','DE50XViewStudy_R4_20261216','GModMotion','DE50Tactical_20261228'):
        add(ROOT/'Tools'/n)
    for n in ('Thumb_R12','Index_R13'):
        add(A/scope['sources']['Weapons/DesertEagleArt20261216/'+n+'/DE50X_V9_Standard_R'+n.split('_R')[-1]+'.blend']['recipe'])
    for n in scope['images']: add(A/n)
    for n in RULE['keep']:add(Path(n))
    for n in (P13,SC/'rebuild.py',SC/'Round7.md',SC/'Round13.md',SC/'Round19.md',SC/'Round19/eagle19.py',DOC/'scope.json',WORK/'plan.json'):add(n)
    return originals,files-originals
def backup(tag,paths):
    prefix={'Originals':'','Inputs':'inputs-','Master':'master-'}[tag]
    path=ARCH/(tag+'.zip')
    require(not path.exists(),path)
    ARCH.mkdir(exist_ok=True,parents=True);REC.mkdir(exist_ok=True,parents=True)
    rec={key(p):attrs(p) for p in sorted(paths)}
    require(len(rec)==len(paths),'collision')
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_STORED,allowZip64=True)as z:
        for k,item in rec.items():
            p=disk(k)
            require(attrs(p)==item,p)
            h=hashlib.sha256()
            with p.open('rb')as a,z.open(k,'w',force_zip64=True)as b:
                while chunk:=a.read(2**20):b.write(chunk);h.update(chunk)
            require(attrs(p)==item,p)
            item['sha256']=h.hexdigest()
    manifest=ARCH/(prefix+'manifest.json');write(manifest,rec)
    before=sha(path);rec=load(manifest)
    with zipfile.ZipFile(path)as z:
        require(len(z.namelist())==len(rec)and set(z.namelist())==set(rec),'zip members')
        for k,item in rec.items():
            with z.open(k)as s:h=hashlib.file_digest(s,'sha256').hexdigest()
            require(z.getinfo(k).file_size==item['size']and h==item['sha256']==sha(disk(k)),k)
    require(before==sha(path),'archive drift')
    stats=dict(group=ID,batch=ARCH.name,archive=path.as_posix(),sha256=before,manifestSHA256=sha(manifest),files=len(rec),bytes=sum(m['size']for m in rec.values()),readback=True)
    for out in (ARCH,REC):write(out/(prefix+'verified.json'),stats)
    print(tag,len(rec),stats['bytes'],before,flush=True)
if __name__=='__main__':
    guard()
    a,b=groups()
    print('totals',[(len(group),sum(p.stat().st_size for p in group))for group in (a,b)],flush=True)
    if sys.argv[1]=='archive':
        backup('Originals',a);backup('Inputs',b)
