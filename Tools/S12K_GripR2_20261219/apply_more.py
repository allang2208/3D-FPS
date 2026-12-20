"""Install only the new S12K motion packages. Preserve unrelated live edits and prior assets."""
from pathlib import Path
import hashlib,os,json,shutil
T=Path(__file__).resolve().parent;P=T.parents[1];U=P/'Work'/T.name
ART=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
B=ART/T.name/'R2'
stage=B/'DetailFinal/Native/Content'
dst=P/'Content'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(p,content):p.write_text(json.dumps(content,ensure_ascii=False,indent=1),'utf8')
catalog=json.loads((U/'additional.json').read_text('utf8'))
saved=json.loads((U/'detail_final_saved.json').read_text('utf8'))
active=json.loads((U/'published.json').read_text('utf8'))
todo={}
for group,b in catalog.items():
    for c in b['clips']:
        key=c['path']
        if not key.startswith('/Game/Weapons/Saiga12K/AKM_R2/'+group+'/A_S12K_') or '..' in key:raise RuntimeError(key)
        rec=saved[key]
        if rec['source']!=c['sha256'] or rec['keys']!=c['keys']:raise RuntimeError(key)
        rel=Path(key[6:]+'.uasset')
        x=stage/rel;target=dst/rel
        digest=sha(x)
        if not target.exists() or sha(target) not in (active[key]['hash'],digest):raise RuntimeError('Existing package '+key)
        todo[key]=dict(size=x.stat().st_size,hash=digest)
if len(todo)!=60:raise ValueError('Incomplete authoring batch')
# The running world-authoring commandlets do not edit these weapon packages.
# Require an exclusive handle to all 60 published files before replacement.
if os.name=='nt':
    import ctypes
    from ctypes import wintypes
    api=ctypes.WinDLL('kernel32',use_last_error=True)
    api.CreateFileW.argtypes=(wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE)
    api.CreateFileW.restype=wintypes.HANDLE
    api.CloseHandle.argtypes=(wintypes.HANDLE,)
    handles=[]
    try:
        for key in todo:
            target=dst/Path(key[6:]+'.uasset')
            h=api.CreateFileW(str(target),0x80000000,0,None,3,128,None)
            if h==wintypes.HANDLE(-1).value:raise OSError('Busy S12K package '+key)
            handles.append(h)
    finally:
        for h in handles:api.CloseHandle(h)

for key in todo:
    rel=Path(key[6:]+'.uasset');target=dst/rel
    target.parent.mkdir(exist_ok=True,parents=True)
    if sha(target)!=todo[key]['hash']:
        if sha(target)!=active[key]['hash']:raise RuntimeError('Concurrent change '+key)
        previous=B/'Resampled/Native/Content'/rel
        if sha(previous)!=active[key]['hash']:raise RuntimeError('Recovery source mismatch '+key)
        tmp=target.with_suffix('.s12ktmp')
        with (stage/rel).open('rb') as src,tmp.open('xb') as f:shutil.copyfileobj(src,f)
        if sha(tmp)!=todo[key]['hash']:raise RuntimeError('Copy incomplete '+key)
        if sha(target)!=active[key]['hash']:raise RuntimeError('Concurrent edit '+key)
        os.replace(tmp,target)
    if sha(target)!=todo[key]['hash']:raise RuntimeError('Incomplete copy '+key)
active.update(todo)
dump(U/'published.json',active)
print('S12K published',len(todo))
