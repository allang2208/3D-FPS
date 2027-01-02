"""Post-archive, owner-specific physical-volume switch with no implicit replay."""
from prepare import *
import subprocess
import ctypes,stat
from ctypes import wintypes as wt
api=ctypes.WinDLL('kernel32',use_last_error=True)
def guard_file(p):
    check(p==p.resolve() and p.stat().st_nlink==1 and not p.stat().st_file_attributes & 1025,p)
    class Stream(ctypes.Structure):_fields_=[('size',ctypes.c_longlong),('name',ctypes.c_wchar*296)]
    fn=api.FindFirstStreamW;fn.restype=wt.HANDLE;stream=Stream()
    h=fn(str(p),0,ctypes.byref(stream),0)
    if h==wt.HANDLE(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    try:
        check(stream.name=='::$DATA'and not api.FindNextStreamW(wt.HANDLE(h),ctypes.byref(stream))and ctypes.get_last_error()==38,p)
    finally:api.FindClose(wt.HANDLE(h))
    op=api.CreateFileW;op.restype=wt.HANDLE
    h=op(str(p),0x80000000,0,None,3,0x80,None)
    if h==wt.HANDLE(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    api.CloseHandle(wt.HANDLE(h))

def keep_out():
    tasklist=subprocess.check_output(['tasklist.exe','/FI','IMAGENAME eq UnrealEditor.exe','/FO','CSV','/NH'],creationflags=subprocess.CREATE_NO_WINDOW)
    check(b'unrealeditor.exe'not in tasklist.lower(),'Editor became active, no switch')
def identity(p):
    guard_file(p)
    s=p.stat()
    return dict(source=p.as_posix(),bytes=s.st_size,sha256=sha(p),fileId=str(s.st_ino),volume=s.st_dev,mtime=s.st_mtime_ns,streams=[])
def align(q,p):
    now=identity(p)
    check(all(v==now[k]for k,v in q.items()if k!='source'),p)
def reserve(stagedTicket):
    permit()
    v=load(OUT/'Routing.json')
    room=load(OUT/stagedTicket/'Staged.json')
    host=P(room['host'])
    check(host.is_relative_to(JOB)and host.resolve()==host and room['published']==False,host)
    spec=load(host/'Job.json')
    for q,h in spec['sources'].items():check(sha(physical(q))==h,q)
    check(route()==v['usage'],'New variants')
    entries=[]
    for role,entry in v['targets'].items():
        key=entry['record']['package'];p=physical(key)
        check(p==P(entry['physical'])and sha(p)==entry['record']['sha256'],role)
        candidate=host/'Content'/(key[6:]+'.uasset')
        check(candidate.resolve()==candidate and sha(candidate)==room['packages'][role],role)
        check(not any(candidate.with_suffix(x).exists()for x in ['.uexp','.ubulk','.uptnl']),candidate)
        scratch=JOB/'Switch' if p.drive==ROOT.drive else DATA.parent/'Work'/BATCH/'Switch'
        new=scratch/'Ready'/p.name;previous=scratch/'Previous'/p.name
        target=(ROOT/'trash'/BATCH/'Workspace'/p.relative_to(ROOT.parent)
                if p.drive==ROOT.drive else DATA.parent/'trash'/BATCH/p.relative_to(DATA.parent))
        for path in [new,previous,target]:
            check(not path.exists()and path.absolute()==path.resolve()and path.drive==p.drive,path)
        entries.append(dict(original=identity(p),package=key,role=role,backup=previous.as_posix(),destination=target.as_posix(),
                            new=new.as_posix(),candidate=candidate.as_posix(),candidateSHA=sha(candidate)))
    save(OUT/'Reservation.json',dict(input=stagedTicket,entries=entries))
    files=list((MASTER/'Game').glob('*'))+[P(r['candidate'])for r in entries]
    files+=[OUT/'Routing.json',OUT/'ConsumerScope.json',OUT/'GroupRebuild.json',OUT/'Reservation.json',OUT/stagedTicket/'Staged.json',OUT/'0639344791721183161-8d4e87d7d957453eb5c8065e79de0471/Before.json']
    files.extend(p for p in HERE.iterdir()if p.is_file())
    files.append(MESHOPT)
    volume('Approved',files)
def switch():
    sys.path.insert(0,str(ROOT/'Tools/Build'))
    from ue_python_queue import require_ue_ticket
    require_ue_ticket(__file__,writes=True)
    permit();keep_out()
    need=load(OUT/'Reservation.json');plan=need['entries']
    check(len(plan)==2 and not(OUT/'Saving.json').exists()and not(OUT/'Saved.json').exists(),'No replay')
    for tag in ['Baseline','Inputs','Approved']:
        check(load(OUT/(tag+'.json'))==load(NAS/tag/'verified.json'),tag)
    v=load(OUT/'Routing.json')
    check(route()==v['usage'],'Route drift')
    for q,r in v['harnesses'].items():check(sha(physical(q))==r['sha256'],q)
    for q in plan:
        p=physical(q['package']);align(q['original'],p)
        pick=P(q['candidate']);n=P(q['new']);b=P(q['backup'])
        check(str(p.as_posix())==q['original']['source']and p.drive==n.drive==b.drive,p)
        check(pick.resolve()==pick and pick.is_relative_to(JOB) and sha(pick)==q['candidateSHA'],q)
        for out in [n,b]:
            check(not out.exists()and out.resolve()==out and out.is_relative_to(JOB if p.drive==ROOT.drive else DATA.parent/'Work'/BATCH),out)
            out.parent.mkdir(parents=True,exist_ok=True)
        with pick.open('rb')as src,n.open('xb')as dst:shutil.copyfileobj(src,dst,1024*1024)
        check(sha(n)==q['candidateSHA'],n)
        guard_file(n)
    keep_out()
    save(OUT/'Saving.json',dict(ticket=os.environ['FPSGAME_QUEUE_BATCH'],plan=sha(OUT/'Reservation.json')))
    packages={}
    for q in plan:
        p=physical(q['package']);n=P(q['new']);b=P(q['backup'])
        align(q['original'],p);keep_out()
        if not api.ReplaceFileW(str(p),str(n),str(b),0,None,None):raise ctypes.WinError(ctypes.get_last_error())
        align(q['original'],b)
        check(sha(p)==q['candidateSHA'],q)
        packages[q['role']]=sha(p)
    staged=load(OUT/need['input']/'Staged.json')
    save(OUT/'Saved.json',dict(ticket=os.environ['FPSGAME_QUEUE_BATCH'],authoring=need['input'],before=staged['before'],
                               after=staged['after'],packages=packages,published=True,runtimeTested=False))
    print('Switched both active objects',flush=True)
if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='reserve':reserve(sys.argv[2])
    elif len(sys.argv)==2 and sys.argv[1]=='switch':switch()
    else:raise ValueError('Choose reserve TICKET or queued switch')
