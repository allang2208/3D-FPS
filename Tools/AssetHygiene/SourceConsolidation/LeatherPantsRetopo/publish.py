"""One guarded publication request for the two rigid companions and twelve skinned pants."""
from prepare import *
import csv, ctypes, shutil
from ctypes import wintypes as wt
from collections import defaultdict
from collections import Counter

api=ctypes.WinDLL('kernel32',use_last_error=True)
IDENT=PROOF/'Selection.json'
TMP=DATA.parent/'Work'/BATCH
NATIVE=['LeatherPantsRetopoCommandlet.h','LeatherPantsRetopoCommandlet.cpp']
selection=load(IDENT)['active']

def guard(p):
    if p.resolve()!=p or p.stat().st_nlink!=1 or p.lstat().st_file_attributes & 1025:raise ValueError('Alias/readonly '+str(p))
    f=api.CreateFileW;f.restype=wt.HANDLE
    h=f(str(p),0x80000000,0,None,3,0x80,None)
    if h==wt.HANDLE(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    api.CloseHandle(wt.HANDLE(h))
    class Stream(ctypes.Structure):_fields_=[('size',ctypes.c_longlong),('name',ctypes.c_wchar*296)]
    item=Stream()
    first=api.FindFirstStreamW;first.restype=wt.HANDLE
    h=first(str(p),0,ctypes.byref(item),0)
    if h==wt.HANDLE(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    try:
        if item.name!='::$DATA' or api.FindNextStreamW(wt.HANDLE(h),ctypes.byref(item)) or ctypes.get_last_error()!=38:
            raise ValueError('Additional data stream '+str(p))
    finally:api.FindClose(wt.HANDLE(h))

def identity(p):
    guard(p)
    s=p.stat()
    return dict(path=p.as_posix(),id=str(s.st_ino),volume=s.st_dev,bytes=s.st_size,mtimeNS=s.st_mtime_ns,sha=sha(p),streams=[])

def check(rec,p):
    state=identity(p)
    if any(rec[k]!=state[k] for k in ('id','volume','bytes','mtimeNS','sha','streams')):raise ValueError('File drift '+str(p))

def ticket():
    t=os.environ.get('FPSGAME_QUEUE_BATCH','')
    queue=ROOT/'Saved/BuildEditor/QueueV2'
    if (not re.fullmatch(r'\d{19}-[a-f0-9]{32}',t) or not (queue/'Leases'/(t+'.live')).is_file()
        or (queue/'Results'/(t+'.json')).exists() or load(queue/'Batches'/(t+'.json'))['Kind']!='Commandlet'):
        raise ValueError('A queued commandlet is required')
    return t

def levels(folder):
    data={}
    with (folder/'levels.tsv').open(encoding='utf-8-sig')as f:
        records=list(csv.DictReader(f,delimiter='\t'))
    if len(records)!=14*3*6:raise ValueError('Expected all native sections')
    for q,info in selection.items():
        rows=[r for r in records if r['package']==q]
        data[q]=[]
        for level in range(3):
            sub=[r for r in rows if int(r['level'])==level]
            if [int(r['section']) for r in sub]!=list(range(6)):raise ValueError('section layout')
            if [r['material']for r in sub]!=[x['material']for x in info['prior']['slots']]:raise ValueError('material mismatch '+q)
            data[q].append(dict(triangles=sum(int(r['triangles'])for r in sub),vertices=int(sub[0]['levelVertices']),screen=float(sub[0]['screen']),parts=[int(r['triangles'])for r in sub]))
    return data

def controller():
    if list(inventory())!=list(selection):raise ValueError('New or changed use of approved asset')
    original=load(PROOF/'Baseline.json')
    if original['count']!=14 or load(NAS/'Baseline/verified.json')!=original:raise ValueError('Old volume unavailable')
    if not (NAS/'Inputs/verified.json').is_file():raise ValueError('Old input volume unavailable')
    if sha(MOTHER/'NativeHighSurface.zip')!=load(MOTHER/'HighSurface.json')['sha256']:raise ValueError('Donors changed')
    pins=load(WORK/'Topology/TopologyManifest.json')
    if pins['sourceCode']!=sha(TOOLS/'panels.mjs'):raise ValueError('solver changed')
    for q,row in selection.items():
        path=physical(q)
        if path.as_posix()!=row['original'] or sha(path)!=row['old']:raise ValueError('Original package changed '+q)
        if pins['indices'][path.stem]!=sha(WORK/'Topology'/(path.stem+'.idx')):raise ValueError('Index data drift '+q)
    return pins

def preflight():
    running=ticket()
    if TMP.exists() or (PROOF/'Switched.json').exists():raise ValueError('Never replay a publication')
    pins=controller()
    save(PROOF/('Admission-'+running+'.json'),dict(ticket=running,pins=sha(WORK/'Topology/TopologyManifest.json'),stages= ['bake','inspect','switch','readback']))

def publish():
    running=ticket()
    if TMP.exists() or (PROOF/'Switched.json').exists():raise ValueError('Already staged; stop')
    pins=controller()
    folder=WORK/'Bake'/running
    got=levels(folder)
    cap=levels(WORK/'Capture'/load(PROOF/'Capture.json')['ticket'])
    mapping=[]
    files=[]
    for q,entry in selection.items():
        path=physical(q)
        staged=folder/path.name
        if not staged.is_file() or any(staged.with_suffix(ext).exists() for ext in ('.ubulk','.uptnl','.uexp')):
            raise ValueError('Not a standalone package: '+str(staged))
        src=identity(path);cand=identity(staged)
        if src['sha']!=entry['old'] or src['sha']==cand['sha']:raise ValueError('Source drift '+q)
        old=cap[q];new=got[q]
        if [r['triangles'] for r in new]!=sorted({r['triangles']for r in new},reverse=True)or len(new)!=3:
            raise ValueError('Unexpected level sequence '+q)
        if new[0]['triangles']>=old[0]['triangles']or new[2]['triangles']>=old[2]['triangles']:raise ValueError('No near/distant improvement '+q)
        for j,l in enumerate(new):
            produced=pins['levels'][path.stem][j]['triangles']
            if abs(l['triangles']-produced)>max(32,.02*produced):raise ValueError('Unexpected native build reduction '+q)
        mapping.append(dict(package=q,previous=src,candidate=cand,preview=staged.as_posix(),new=TMP/'Ready'/path.name,backup=TMP/'Previous'/'Content'/path.relative_to(DATA),oldLods=old,newLods=new))
        files.append(staged)
    evidence=PROOF/('Candidate-'+running+'.json')
    for r in mapping:
        for k in ('new','backup'):r[k]=r[k].as_posix()
    save(evidence,mapping)
    # Preserve the independently produced candidate packages, source anchors and tools before switching.
    files+=list((WORK/'Topology').glob('*'))
    files+=[MOTHER/'NativeHighSurface.zip',MOTHER/'HighSurface.json',PROOF/'Selection.json',folder/'levels.tsv',evidence]
    files+=[p for p in TOOLS.iterdir()if p.is_file()]+[ROOT/'Source/FPSGAME/Development'/n for n in NATIVE]
    files+=[ROOT/'Tools/WorldGeneration/MinerDetailR1_20270101/meshoptimizer_1_3_0/meshopt_simplifier.mjs']
    volume('Approved',files)
    ticket()
    if list(inventory())!=list(selection):raise ValueError('Route drift')
    TMP.mkdir(parents=True,exist_ok=False)
    if TMP.resolve()!=TMP:raise ValueError('Redirected swap destination')
    for r in mapping:
        n=Path(r['new']);back=Path(r['backup']);p=physical(r['package'])
        if n.drive!=p.drive or back.drive!=p.drive or back.exists():raise ValueError('Volume mismatch')
        n.parent.mkdir(parents=True,exist_ok=True);back.parent.mkdir(parents=True,exist_ok=True)
        if n.resolve()!=n or back.resolve()!=back:raise ValueError('Alias')
        with Path(r['preview']).open('rb')as a,n.open('xb')as b:shutil.copyfileobj(a,b,1024*1024)
        if sha(n)!=r['candidate']['sha']:raise ValueError(n)
        check(r['previous'],p)
    switched=[]
    for r in mapping:
        n=Path(r['new']);back=Path(r['backup']);p=physical(r['package'])
        check(r['previous'],p)
        if not api.ReplaceFileW(str(p),str(n),str(back),0,None,None):raise ctypes.WinError(ctypes.get_last_error())
        check(r['previous'],back)
        if sha(p)!=r['candidate']['sha']:raise ValueError(p)
        switched.append(dict(package=r['package'],release=sha(p),backup=str(back)))
    save(PROOF/'Switched.json',dict(ticket=running,releases=switched))
    print('Published',len(switched),'packages',flush=True)

def readback(read_ticket=None):
    running=read_ticket or ticket()
    if read_ticket:
        if not re.fullmatch(r'\d{19}-[a-f0-9]{32}',running):raise ValueError('Invalid readback ticket')
        report=load(ROOT/'Saved/BuildEditor/QueueV2/Results'/(running+'.json'))
        if report['Batch']!=running or report['State']!='Succeeded' or report['Kind']!='Review' or report['ExitCode']!=0:
            raise ValueError('A successful independent UE readback is required')
    reconcile(running)

def reconcile(running):
    # A previously captured, complete record is sufficient to compare saved data.
    # This function has no write path to a production model, ticket or build result.
    switched=load(PROOF/'Switched.json')
    original=levels(WORK/'Capture'/load(PROOF/'Capture.json')['ticket'])
    expected=levels(WORK/'Bake'/switched['ticket'])
    result=levels(WORK/'Readback'/running)
    # Six Jason meshes retain their shared world-leather LOD settings on
    # deserialization. Validate the exact policy and the complete level table.
    # The standalone Kaitlin meshes and two rigid companions do not use it.
    profile='/Game/Characters/ModularOutfit20260924/Wardrobe20261226/WorldR1/Policies/DA_Wear_World_leather'
    policy_file=DATA/(profile[6:]+'.uasset')
    digest=load(PROOF/'SurfaceDependencies.json')[profile]
    if sha(policy_file)!=digest:raise ValueError('The shared world LOD policy changed')
    bound=[]
    for item in switched['releases']:
        q=item['package']
        before=Path(item['backup'])
        if sha(before)!=selection[q]['old']:raise ValueError('Source changed: '+q)
        def attached(p):
            with p.open('rb') as f:return (profile+'\0').encode() in f.read(120000)
        if attached(before)!=attached(physical(q)):raise ValueError('Policy registration changed: '+q)
        if not attached(before):continue
        if selection[q]['person']!='Jason' or [r['screen']for r in original[q]]!=[1.,.51,.19]:
            raise ValueError('Unexpected policy '+q)
        bound.append(q)
        for target,prior in zip(expected[q],original[q]):target['screen']=prior['screen']
    if len(bound)!=6 or result!=expected or list(inventory())!=list(selection):raise ValueError('Release changed')
    for item in switched['releases']:
        if sha(physical(item['package']))!=item['release']:raise ValueError(item)
    save(PROOF/'Release.json',dict(ticket=running,approved=switched,baseline=original,production=result,
        bound=bound,sharedPolicy=profile,policySha=digest,checked=datetime.now().isoformat()))
    print('Read back all 14 production meshes and 252 render sections')

if __name__=='__main__':
    {'preflight':preflight,'publish':publish,'readback':readback}[sys.argv[1]]()
