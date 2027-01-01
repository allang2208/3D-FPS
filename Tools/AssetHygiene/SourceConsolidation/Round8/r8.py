"""Round 8 read/backup primitives. Snapshot files without following links or rewriting any input."""
from pathlib import Path
import hashlib,json,os,sys,ctypes as ct,struct,zipfile,time,shutil
ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
D=ROOT/'SourceAssets'
F=Path('F:/FPSGAMEData/ArtProduction/SourceAssets')
BATCH='Consolidation-20261231-1235'
REC=F.parent/'StorageLayout'/BATCH
NAS=Path('Y:/备份/FPSGAME_Consolidation-20261231_1235')
WORK=ROOT/'Work'/BATCH
LIB='ProductionMasters_20261228'
GROUPS={'Dungeon':['DungeonStaffLiving20261002','DungeonEcology20261004','DungeonIncineratorHall20260929','DungeonRoomInteriors20260921','DungeonAtmosphereV2_20260921','DungeonBossHall20260922','DungeonIsolationWard20260929'],
'Blades':['TangDaoMeshy20261002','XuanChiZhenYue20261004','SharedPommelIcons20261005','SharedSwordGrips20260927'],
'Bosses':['HundredEyedSlagMeshy20260930','IncineratorBossM66','HeQueBoss20261014'],
'Staff':['Weapons/ApprenticeStaff20260927','Weapons/ApprenticeStaff20261204','Weapons/ApprenticeStaffFramedIcons20261205','Weapons/ApprenticeStaffHeadRedesign20261206']}
NAMES={'Dungeon':'FacilityRooms','Blades':'BladeParts','Bosses':'SlagFurnaceHeQue','Staff':'ApprenticeStaff'}
def edition(g):return NAMES[g]+'Collection_20261231'
def base(g):return F if g=='Staff' else D
def require(ok,desc):
    if not ok:raise RuntimeError(str(desc))
def now():return time.strftime('%Y-%m-%d %H:%M:%S')
def dump(p,data):
    p.parent.mkdir(exist_ok=True,parents=True)
    with p.open('x',encoding='utf8',newline='\n') as f:json.dump(data,f,ensure_ascii=False,indent=1)
def load(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def digest(data):return hashlib.sha256(data).hexdigest()
def plain(p):
    return p.absolute()==p.resolve(strict=True) and not p.lstat().st_file_attributes&1024
def files(p):
    require(plain(p),p)
    if p.is_file():
        yield p
        return
    for h,ds,fs in os.walk(p,onerror=lambda e:require(False,e)):
        ds.sort()
        for n in ds:require(not (Path(h)/n).lstat().st_file_attributes&1024,Path(h)/n)
        for n in sorted(fs):
            a=Path(h)/n
            require(not a.lstat().st_file_attributes&1024,a)
            yield a
k=ct.WinDLL("kernel32",use_last_error=True)
openf=k.CreateFileW;openf.argtypes=(ct.c_wchar_p,ct.c_uint32,ct.c_uint32,ct.c_void_p,ct.c_uint32,ct.c_uint32,ct.c_void_p);openf.restype=ct.c_void_p
info=k.GetFileInformationByHandleEx;info.argtypes=[ct.c_void_p,ct.c_int,ct.c_void_p,ct.c_uint32]
close=k.CloseHandle;close.argtypes=(ct.c_void_p,)
def alloc(s):
 s=str(s)
 h=openf(s,0,7,None,3,0x200000,None)
 if h==ct.c_void_p(-1).value:raise OSError('open '+s)
 buf=ct.create_string_buffer(24)
 try:
  if not info(h,1,buf,24):raise OSError('alloc '+s)
 finally:close(h)
 return struct.unpack_from('<Q',buf.raw)[0]
class ADS(ct.Structure):
    _fields_=[('length',ct.c_int64),('name',ct.c_wchar*296)]
first=k.FindFirstStreamW
first.argtypes=[ct.c_wchar_p,ct.c_uint,ct.POINTER(ADS),ct.c_uint];first.restype=ct.c_void_p
nxt=k.FindNextStreamW;nxt.argtypes=[ct.c_void_p,ct.POINTER(ADS)]
end=k.FindClose;end.argtypes=[ct.c_void_p]
def streams(p):
    row=ADS();h=first(str(p),0,ct.byref(row),0);out={}
    if h==ct.c_void_p(-1).value:
        require(ct.get_last_error()==38,('stream',p,ct.get_last_error()))
        return {}
    try:
        while True:
            s=row.name
            if s!='::$DATA':
                require(s.endswith(':$DATA'),s)
                out[s[:-6]]=row.length
            if not nxt(h,ct.byref(row)):
                require(ct.get_last_error()==38,'streams '+str(p))
                break
    finally:end(h)
    return out
def ident(p):
    t=p.lstat()
    require(t.st_ino and not t.st_file_attributes&1024,p)
    return dict(drive=p.drive,id=str(t.st_ino),volume=t.st_dev,bytes=t.st_size,mtime=t.st_mtime_ns,links=t.st_nlink,attr=t.st_file_attributes,allocated=alloc(p))
def locked(p):
    handle=openf(str(p),0x80000000,0,None,3,0x200000,None)
    require(handle!=ct.c_void_p(-1).value,('busy',str(p),ct.get_last_error()))
    close(handle)
def savecopy(src,p,expected):
    p.parent.mkdir(parents=True,exist_ok=True)
    require(p.resolve()==p.absolute(),p)
    with src.open('rb') as a,p.open('xb') as b:shutil.copyfileobj(a,b,4<<20)
    require(sha(p)==expected,p)
def primary(g):
    for folder in GROUPS[g]:
        for p in files(base(g)/folder):yield p.relative_to(base(g)).as_posix(),p
class Writer:
    def __init__(self,f):self.f=f;self.hash=hashlib.sha256()
    def write(self,b):self.hash.update(b);return self.f.write(b)
    def tell(self):return self.f.tell()
    def flush(self):self.f.flush()
def archive(g,stem,sources):
    where=NAS/g;where.mkdir(parents=True,exist_ok=True)
    rec=REC/g
    tag={'Originals':'','Master':'master-','Inputs':'inputs-'}[stem]
    z=where/(stem+'.zip')
    mf=where/(tag+'manifest.json')
    vr=where/(tag+'verified.json')
    require(not any(x.exists() for x in (z,mf,vr,rec/vr.name)),(g,stem))
    rows={};count=0;extra=0
    print(now(),g,'backup',stem,len(sources),flush=True)
    with z.open('xb',buffering=4<<20) as fp:
        reader=Writer(fp)
        with zipfile.ZipFile(reader,'w',allowZip64=True) as dst:
            for rel,p in sorted(sources.items()):
                require(plain(p) and p.is_file() and not Path(rel).is_absolute() and '..' not in Path(rel).parts,p)
                before=ident(p);ads=streams(p)
                for suffix,size in {'':before['bytes'],**ads}.items():
                    name=rel if not suffix else '__streams__/'+str(extra)+'-'+digest((rel+suffix).encode())
                    if suffix:extra+=1
                    require(name not in rows,name)
                    src=Path(str(p)+suffix)
                    h=hashlib.sha256();n=0
                    zi=zipfile.ZipInfo(name,time.localtime(max(p.stat().st_mtime,315532800))[:6])
                    zi.compress_type=zipfile.ZIP_DEFLATED if p.suffix.lower() in {'.csv','.py','.json','.h','.cpp','.txt','.md','.obj','.xml','.npy','.tga','.ps1','.log','.hlsl','.ush','.psd'} else zipfile.ZIP_STORED
                    zi._compresslevel=1
                    with src.open('rb') as a,dst.open(zi,'w',force_zip64=True) as b:
                        while packet:=a.read(4<<20):
                            h.update(packet);n+=len(packet);b.write(packet)
                    require(n==size,src)
                    rows[name]={**before,'path':str(p),'stream':suffix,'bytes':n,'sha256':h.hexdigest()}
                    count+=n
                require(ident(p)==before and streams(p)==ads,p)
        fp.flush();os.fsync(fp.fileno())
    dump(mf,rows)
    print(now(),g,'reading back from Y',stem,count,flush=True)
    snapshot=load(mf);require(snapshot==rows,mf)
    expected=reader.hash.hexdigest()
    require(sha(z)==expected,z)
    with zipfile.ZipFile(z) as bundle:
        require(len(bundle.namelist())==len(rows) and set(bundle.namelist())==set(rows),z)
        for obj in bundle.infolist():
            row=snapshot[obj.filename]
            require(obj.file_size==row['bytes'],obj.filename)
            with bundle.open(obj) as src:
                require(hashlib.file_digest(src,'sha256').hexdigest()==row['sha256'],obj.filename)
    for rel,p in sources.items():
        require(all(rows[rel][k]==v for k,v in ident(p).items()),('live delta',p))
    receipt=dict(batch=BATCH,archive=str(z),verified=now(),manifestSHA256=sha(mf),sha256=expected,stored=z.stat().st_size,files=len(sources),streams=extra,bytes=count)
    dump(vr,receipt);require(load(vr)==receipt,vr)
    savecopy(mf,rec/mf.name,receipt['manifestSHA256'])
    dump(rec/vr.name,receipt)
    print(now(),g,stem,'VERIFIED',len(rows),count,extra,flush=True)
if __name__=='__main__':
    for g in sys.argv[1:]:
        require(g in GROUPS,g)
        archive(g,'Originals',dict(primary(g)))
