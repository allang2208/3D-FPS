"""Publish only four movable world drops. Never replace concurrent changes."""
from snapshot import *
from contextlib import contextmanager
import subprocess

def read(name):return json.loads((job/(name+'.json')).read_text())
def compare_socket(v):
    return [re.sub('0x[0-9a-fA-F]+','ptr',x) for x in v['exit_socket']]
@contextmanager
def batch():
    import ctypes as C
    kernel=C.windll.kernel32
    kernel.CreateMutexW.restype=C.c_void_p
    h=C.c_void_p(kernel.CreateMutexW(None,False,'Local\\CodexUeMcp-Port-8000'))
    if not h or kernel.WaitForSingleObject(h,90000) not in [0,128]:raise RuntimeError('UE bridge busy')
    try:
        cmd=r'''$ErrorActionPreference="Stop"; if(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" | Where-Object { !$_.CommandLine -or $_.CommandLine -match "FPSGAME\.uproject|PistolNetClose\.uproject" }){exit 1}'''
        subprocess.run(['powershell','-NoProfile','-Command',cmd],check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        yield
    finally:
        kernel.ReleaseMutex(h)
        kernel.CloseHandle(h)
initial=read('inputs')['meshes']
pre=read('drop_build')
post=read('drop_cold')
assert not post['errors'] and not pre['errors'] and len(post['meshes'])==111
rows=[]
for gun in ('G18','PitViper2011'):
    for side in ('l','r'):
        k=f'Weapons/DualPistolMagazineDrop20261022/SM_{gun}_Magazine_{side}.uasset'
        a=pre['meshes'][k];b=post['meshes'][k]
        assert a['lods']==1 and b['lods']==3 and b['nanite'] is False
        assert a['tris'][0]==b['tris'][0]>b['tris'][1]>b['tris'][2]>0
        assert b['screen'][0]>b['screen'][1]>b['screen'][2]>0
        assert compare_socket(a)==compare_socket(b)
        assert all(a[x]==b[x] for x in ('collision','convex','materials','slots','blends','tangents'))
        assert not any((base/k).with_suffix(s).exists() for base in (stage,live) for s in ('.uexp','.uptnl','.ubulk'))
        rows.append(dict(path=k,old=initial[k],new=sha(stage/k),tris=b['tris'],socket=compare_socket(b),bytes=(stage/k).stat().st_size))
receipt=job/'published.json'
def save(done):
    receipt.write_text(json.dumps(dict(complete=done,packages=rows),indent=2))
with batch():
    for r in rows:
        k=r['path'];current=live/k;old=art/'Before/Content'/k;new=art/'Release/Content'/k
        if sha(current) not in (r['old'],r['new']):raise RuntimeError('Concurrent change '+k)
        if not old.exists() and sha(current)==r['old']:copy(current,old)
        if not new.exists():copy(stage/k,new)
        if sha(old)!=r['old'] or sha(new)!=r['new']:raise RuntimeError('Recovery collision '+k)
        r['prior_bytes']=old.stat().st_size
    save(False)
    for r in rows:
        k=r['path'];current=live/k
        if sha(current)==r['new']:continue
        tmp=current.with_name(current.name+f'.pistolnet-{os.getpid()}.tmp')
        copy(stage/k,tmp)
        if sha(tmp)!=r['new'] or sha(current)!=r['old']:raise RuntimeError('Conflict '+k)
        os.replace(tmp,current)
        if sha(current)!=r['new']:raise RuntimeError('Hash mismatch '+k)
    save(True)
print('Published',len(rows),[r['tris'] for r in rows],'delta bytes',sum(r['bytes']-r['prior_bytes'] for r in rows))
