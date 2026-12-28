"""Make only M08's warning writable in the isolated perf host."""
from pathlib import Path
import hashlib,json,_winapi,shutil,sys,os
tools=Path(__file__).resolve().parent
root=tools.parents[2]
base=(root/'Content').resolve().parent/'ArtProduction/DungeonFacility'
old=base/'BlackoutR12'
batch=base/'BlackoutR13'
host=batch/'Host'
logs=root/'Saved/FacilityR13'
mt=Path('Content/Monsters/LurkerM08/AirWarningV11/M_M08_AirWarning_V11.uasset')
module=Path('Source/FPSGAME/FPSGAME.cpp')
author=Path('Tools/LurkerM08/install_air_warning_v11.py')
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(path):return json.loads(path.read_bytes())
def write(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8')
def copy(p,q):
    q.parent.mkdir(exist_ok=True,parents=True)
    if q.exists():raise RuntimeError(str(q))
    shutil.copy2(p,q)
def stage():
    if host.exists():raise ValueError('Preserving existing host')
    host.mkdir(parents=True);logs.mkdir(parents=True,exist_ok=True)
    before={}
    for p in [mt,module,author]:
        copy(root/p,batch/'Before'/p)
        before[p.as_posix()]=sha(root/p)
    write(batch/'before.json',before)
    for k in ['Plugins','Shaders']:_winapi.CreateJunction(str(root/k),str(host/k))
    copy(root/'FPSGAME.uproject',host/'FPSGAME.uproject')
    shutil.copytree(root/'Config',host/'Config')
    shutil.copytree(root/'Binaries/Win64',host/'Binaries/Win64',ignore=shutil.ignore_patterns('*.pdb','*.exp','*.lib','*.patch*','*.ilk'))
    for p in [Path('Content'), *list(mt.parents)[-3::-1]]:
        (host/p).mkdir(exist_ok=True,parents=True)
        for f in (root/p).iterdir():
            dest=host/p/f.name
            if f.is_dir():
                if f not in (root/mt).parents:_winapi.CreateJunction(str(f),str(dest))
            else:copy(f,dest)
    assert (host/mt).resolve().is_relative_to(host) and sha(host/mt)==before[mt.as_posix()]
    print(host,mt,before[mt.as_posix()])
if __name__=='__main__':stage()
