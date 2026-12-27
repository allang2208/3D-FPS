import os,time,sys
from pathlib import Path
r=Path(__file__).resolve().parent
sys.path.insert(0,str(r))
from stage import *
import unreal as u
guard(u)
sys.path.append(str(old))
from level import *
task=os.environ['APCO_PASS']
dest=base/task
dest.mkdir(exist_ok=True)
def report(s):
    u.log('APCO '+str(s))
    with (dest/'status.txt').open('a',encoding='utf8') as f:f.write(str(s)+'\n')
def execute(name):
    report(name)
    f=r/(name+'.py')
    import traceback
    for trial in range(6):
        lastfile=f.stat().st_mtime_ns
        try:
            exec(compile(f.read_text(encoding='utf8'),str(f),'exec'),globals())
            break
        except Exception:
            report(traceback.format_exc())
            for itr in range(220):
                if f.stat().st_mtime_ns!=lastfile or (dest/'stop').exists():break
                time.sleep(1)
            if f.stat().st_mtime_ns==lastfile or trial==5:raise
    report(name+' done')
if task=='pass03':
    execute('render_uv')
else:
    report('registry')
    reg=u.AssetRegistryHelpers.get_asset_registry()
    reg.wait_for_completion()
    report('loading')
    w=get_world()
    report('loaded')
    execute('inspect_scene')
    execute('foyer')
    if task=='pass01':
        execute('adjust')
    elif task=='pass02':
        execute('admission')
report('exit')
