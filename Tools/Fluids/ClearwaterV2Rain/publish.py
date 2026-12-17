"""Publish the weather-aware water variants only. No donor, map, data table or shared .uasset is overwritten."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from paths import *
import subprocess,os
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def publish():
    packages=json.loads((batch/'packages.json').read_text())
    if len(packages)!=31:raise RuntimeError('Incomplete set')
    if 'unreal' in sys.modules:
        import unreal as u
        if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=project.resolve():raise RuntimeError('Wrong host')
        if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():raise RuntimeError('Preserve gameplay')
        for key,p in packages.items():
            if u.find_object(None,p+'.'+key):raise RuntimeError('Loaded '+key)
    else:
        result=subprocess.run(['powershell.exe','-NoProfile','-Command','if(Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue){exit 2}'],creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:raise RuntimeError('Use the editor bridge')
    incoming={}
    for key,p in packages.items():
        if p!=out+'/'+key or not key.replace('_','').isalnum():raise RuntimeError(key)
        rel='Content/'+p[6:]+'.uasset'
        source=stage/rel
        if not source.resolve().is_relative_to(stage.resolve()):raise RuntimeError(rel)
        if (project/rel).exists() and sha(project/rel)!=sha(source):raise RuntimeError('Existing work '+rel)
        incoming[rel]=sha(source)
    for rel,digest in incoming.items():
        dest=project/rel
        dest.parent.mkdir(exist_ok=True,parents=True)
        if not dest.exists():
            tmp=dest.with_suffix('.cwr-new')
            with tmp.open('xb') as output,(stage/rel).open('rb') as inp:
                shutil.copyfileobj(inp,output)
                output.flush();os.fsync(output.fileno())
            if sha(tmp)!=digest:raise RuntimeError('Incomplete transfer')
            tmp.rename(dest)
        if sha(dest)!=digest:raise RuntimeError('Concurrent change '+rel)
    record('published',incoming)
    print('CW2 PUBLISHED',len(incoming),flush=True)
publish()
