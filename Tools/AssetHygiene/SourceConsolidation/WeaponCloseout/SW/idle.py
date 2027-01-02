"""Offline seven-sword target export from the editable V5 rig and current module profiles."""
import sys,os,shutil,subprocess,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sword_sources import *
def run(name):
    need(re.fullmatch('[a-zA-Z0-9_-]{1,45}',name),name)
    d=WORK/name;need(d.resolve()==d,d);d.mkdir(parents=True)
    n=V5+'ForgedSteelGreatsword_KuboldIdle_V5.blend'
    s=load(HERE/'idle_calibration.json')
    need(sha(file(n))==s['sha256'],n)
    spec=dict(source=file(n).name,source_sha256=sha(file(n)),source_basis=s['reference'],hosts={})
    shutil.copyfile(file(n),d/spec['source'])
    for g,stem in KEYS.items():
        q=file(CAT+stem+'-modules.json');shutil.copyfile(q,d/q.name)
        spec['hosts'][g]=dict(name=q.name,hash=sha(q))
    save(d/'pose.json',spec)
    shutil.copyfile(HERE/'pose_product.py',d/'pose_product.py')
    with (d/'idle.log').open('xb')as f:
        cmd=[BL,'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','2','--python-exit-code','12','-P',d/'pose_product.py']
        status=subprocess.run(list(map(str,cmd)),cwd=d,stdout=f,stderr=subprocess.STDOUT,
            env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1'),
            creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS).returncode
    if status:raise RuntimeError((d/'idle.log').read_text(encoding='utf8',errors='replace')[-1050:])
    obj=load(d/'idle.json')
    if (HERE/'IdleV5.json').exists():need(load(HERE/'IdleV5.json')==obj,'Author pose drift')
    print('V5',obj['frames'],obj['bones'],len(obj['hosts']),max(t['max_error_cm'] for t in obj['hosts'].values()))
if __name__=='__main__':run(sys.argv[1])
