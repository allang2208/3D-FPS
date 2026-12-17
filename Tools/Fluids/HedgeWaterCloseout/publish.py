"""Accept only verified files from the private host with unchanged production donors."""
from paths import *
import subprocess,time
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def data(name):return json.loads((batch/(name+'.json')).read_text(encoding='utf8'))
def idle():
    check=subprocess.run(['powershell.exe','-NoProfile','-Command',"""$p=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'"
if($p|Where-Object {$_.Name -eq 'UnrealEditor.exe' -or !$_.CommandLine -or $_.CommandLine.Replace('/','\\').Contains('D:\\FPS3D\\FPSGAME\\FPSGAME.uproject')}){exit 2}"""],creationflags=subprocess.CREATE_NO_WINDOW)
    if check.returncode:raise RuntimeError('Production host busy')
if data('failed') or data('after-issues'):raise RuntimeError('Readback errors')
old=data('before-meshes');new=data('after-meshes');original=data('original')
changes=data('changes')
if len(changes)!=35:raise RuntimeError('Incomplete change set')
queue={}
for p,digest in changes.items():
    if not p.startswith(('/Game/Dungeons/HedgeMaze/','/Game/Fluids/ClearwaterV2/')) or '..' in p:raise RuntimeError(p)
    rel='Content/'+p[6:]+'.uasset'
    a=stage/rel;b=project/rel
    if not a.resolve().is_relative_to(stage.resolve()) or not b.resolve().is_relative_to((project/'Content').resolve()):raise RuntimeError(rel)
    if sha(a)!=digest or sha(b) not in (original[rel],digest):raise RuntimeError('Donor changed '+p)
    for key in ('source','ctf','simple','slots','colLOD'):
        if old[p][key]!=new[p][key]:raise RuntimeError((p,key))
    if new[p]['nanite'] or any(t<=0 for t in new[p]['tris']) or new[p]['tris']!=sorted(new[p]['tris'],reverse=True):raise RuntimeError('Invalid LODs '+p)
    if any('WorldGridMaterial' in s or not s for s in new[p]['slots']):raise RuntimeError('Material '+p)
    if new[p]['tris'][0]!=old[p]['source']:raise RuntimeError('LOD0 '+p)
    queue[rel]=digest
idle()
for rel,digest in queue.items():
    a=stage/rel;b=project/rel;backup=batch/'Before'/rel
    if sha(b)==digest:continue
    backup.parent.mkdir(exist_ok=True,parents=True)
    if not backup.exists():shutil.copy2(b,backup)
    if sha(backup)!=original[rel]:raise RuntimeError('Bad backup '+rel)
idle()
for rel,digest in queue.items():
    a=stage/rel;b=project/rel
    if sha(b)!=digest:
        temp=b.with_suffix('.hmaudit-new')
        with a.open('rb') as f,temp.open('xb') as g:
            shutil.copyfileobj(f,g);g.flush();os.fsync(g.fileno())
        if sha(temp)!=digest or sha(b)!=original[rel]:raise RuntimeError('Concurrent save '+rel)
        os.replace(temp,b)
if any(sha(project/k)!=v for k,v in queue.items()):raise RuntimeError('Transfer mismatch')
record('published',queue)
print('CLOSEOUT PUBLISHED',len(queue))
