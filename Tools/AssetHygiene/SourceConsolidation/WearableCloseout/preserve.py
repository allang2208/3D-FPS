"""Append-only project snapshots. No deletion, move, reparse-point traversal or writes to originals."""
from pathlib import Path as P
import hashlib,zipfile,json,os,sys,ctypes,collections,shutil,re,stat,time
from ctypes import wintypes as w
from references import root,load,sha,identify,save
nas=P('F:/FPSGAMEData/RetiredSources/待转存NAS/衣物装备')
evidence=P('F:/FPSGAMEData/ArtProduction/StorageLayout/WearCloseout_01a2cd38')
shared='WR-SHARED-R01'
def require(ids):
    sys.path.insert(0,str(root/'Tools/AssetHygiene/CloseoutBoard'))
    import manage
    allowed={r[0] for r in manage.extract(manage.read(manage.LIVE))[0] if r[3]=='进行中' and r[5]==manage.session() and r[6]=='制作收束'}
    if not set(ids)<=allowed:raise ValueError(('Not active',set(ids)-allowed))
def check(ok,msg):
    if not ok:raise ValueError(str(msg))
api=ctypes.WinDLL("kernel32",use_last_error=True)
class Stream(ctypes.Structure):
    _fields_=[("size",ctypes.c_longlong),("name",ctypes.c_wchar*296)]
first=api.FindFirstStreamW
first.argtypes=[w.LPCWSTR,w.DWORD,ctypes.POINTER(Stream),w.DWORD]
first.restype=w.HANDLE
nxt=api.FindNextStreamW
nxt.argtypes=[w.HANDLE,ctypes.POINTER(Stream)]
close=api.FindClose
close.argtypes=[w.HANDLE]
def streams(p):
    buf=Stream();result={}
    handle=first(str(p),0,ctypes.byref(buf),0)
    if handle==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    try:
        while True:
            if buf.name!='::$DATA':result[buf.name]=buf.size
            if not nxt(handle,ctypes.byref(buf)):
                check(ctypes.get_last_error()==38,(p,ctypes.get_last_error()))
                return result
    finally:close(handle)
def status(p):
    a=p.lstat()
    check(stat.S_ISREG(a.st_mode) and not a.st_file_attributes & 1024,p)
    q=p.resolve(strict=True)
    check(q.drive in ('F:','D:') and not q.is_relative_to(nas) and 'RetiredSources' not in q.parts,p)
    return dict(physical=q.as_posix(),identity=f'{a.st_dev}:{a.st_ino}',links=a.st_nlink,bytes=a.st_size,
          mtime=a.st_mtime_ns,created=a.st_ctime_ns,attributes=a.st_file_attributes,streams=streams(q))
def stream(src,dest=None):
    h=hashlib.sha256();size=0
    for b in iter(lambda:src.read(1024*1024),b''):
        h.update(b);size+=len(b)
        if dest is not None:dest.write(b)
    return [size,h.hexdigest()]
def archive(ident,name,entries,tag='01a2cd38'):
    check(re.fullmatch(r'WR-[A-Z0-9-]+-R01',ident)and re.fullmatch(r'[-a-zA-Z0-9_]+',name),ident)
    dest=nas/ident/tag
    ev=evidence/ident
    for path in [dest,ev]:
        check(path.resolve()==path,path)
        path.mkdir(parents=True,exist_ok=True)
    z=dest/(name+'.zip');confirm=ev/(name+'.verified.json')
    check(not z.exists()and not confirm.exists(),z)
    check(shutil.disk_usage(dest).free>48*1024**3,'under 48 GiB free')
    rows={};seen=set()
    with zipfile.ZipFile(z,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as f:
        for logical,record in sorted(entries.items()):
            p=root/logical
            role=record.get('role')
            before=status(p)
            for key in ('bytes','identity'):
                if key in record:check(before[key]==record[key],(key,logical,record[key],before[key]))
            origin=('Project/'+logical if not P(logical).is_absolute() else 'FData/'+p.relative_to('F:/FPSGAMEData').as_posix())
            check('..' not in P(origin).parts and origin.lower() not in seen,origin)
            seen.add(origin.lower())
            row=rows[logical]={**before,'role':role,'members':{}}
            for index,(s,n) in enumerate([('',before['bytes']),*before['streams'].items()]):
                label=origin if not s else 'ADS/'+hashlib.sha256(origin.encode()).hexdigest()+'_'+str(index)
                source=P(str(p)+s)
                with source.open('rb')as inp,f.open(label,'w',force_zip64=True)as out:got=stream(inp,out)
                check(got[0]==n,logical)
                if not s and record.get('sha256'):check(got[1]==record['sha256'],logical)
                row['members'][label]=[s,*got]
            check(before==status(p),logical)
        f.writestr('MANIFEST.json',json.dumps(rows,sort_keys=True,ensure_ascii=False))
    whole=sha(z)
    with zipfile.ZipFile(z,'r')as f:
        expected={k for row in rows.values()for k in row['members']}|{'MANIFEST.json'}
        check(len(f.namelist())==len(expected) and set(f.namelist())==expected and json.loads(f.read('MANIFEST.json'))==rows,z)
        for logical,row in rows.items():
            p=root/logical
            for key,(s,n,h)in row['members'].items():
                with f.open(key) as inp:check(stream(inp)==[n,h],key)
                check(sha(P(str(p)+s))==h,p)
            check(status(p)=={k:v for k,v in row.items()if k not in ('role','members')},logical)
    check(sha(z)==whole,z)
    summary=dict(id=ident,archive=z.as_posix(),sha256=whole,count=len(rows),bytes=sum(x['bytes']for x in rows.values()),
        compressed=z.stat().st_size,files=rows,readback=True)
    archive_receipt=z.with_suffix('.json')
    save(archive_receipt,summary)
    check(load(archive_receipt)==summary and sha(archive_receipt)==hashlib.sha256(archive_receipt.read_bytes()).hexdigest(),archive_receipt)
    save(confirm,dict(summary=archive_receipt.as_posix(),sha256=sha(archive_receipt),zip_sha256=whole,verified=True))
    print('verified',ident,name,len(rows),summary['bytes'],summary['compressed'],flush=True)
def sources():
    catalog=load(evidence/'history/authors/sources.json')
    users=collections.defaultdict(set)
    for field in catalog['roots'].values():
        for n in field.get('entries',[]):users[n].update(field['users'])
    groups=collections.defaultdict(dict)
    for name,d in catalog['files'].items():
        members=users[name];check(members,name)
        ident=identify(next(iter(members)),'SRC')if len(members)==1 else shared
        groups[ident][name]=d
    return groups
def blocks(group):
    piece={};total=0
    for n,v in sorted(group.items()):
        if total>900*2**20 or len(piece)>=1100:
            yield piece
            piece={};total=0
        piece[n]=v;total+=v['bytes']
    if piece:yield piece
if __name__=='__main__':
    os.chdir(root)
    which=sys.argv[1]
    if which in ('common-originals','item-originals'):
        groups={k:v for k,v in sources().items()if (k==shared)==(which=='common-originals')}
        require(groups)
        for ident,entries in sorted(groups.items()):
            for part,chunk in enumerate(blocks(entries),1):
                label=f'Authors{part:03d}'
                if len(sys.argv)>2 and label not in sys.argv[2:]:continue
                archive(ident,label,chunk)
    else:raise ValueError(which)
