"""Offline authoring of seven distinct weapons from FBX coordinates and current module controls."""
import sys,os,argparse,shutil,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sword_sources import *
def run(g,job,blender):
    need(g in KEYS and re.fullmatch('[a-zA-Z0-9_-]{1,45}',job),g)
    key,name,mod,parts,inputs=sources(g)
    d=WORK/job/g
    need(d.resolve()==d and not d.exists(),d);d.mkdir(parents=True)
    hashes={}
    for n in inputs+[rel(HERE/'assemble.py')]:
        p=file(n)
        dest='mesh16.py'if n.endswith('mesh16.py')else 'assemble.py'if n.endswith('/assemble.py')else n
        target=d/dest
        need(p.resolve()==p and p.is_file() and target.resolve()==target and target.is_relative_to(d),p)
        target.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(p,target)
        hashes[dest]=sha(p)
        need(hashes[dest]==sha(target),target)
    record=dict(weapon=key,name=name,code=g,modules=mod,items=CAT+'items.json',gunsmith=CAT+'melee-gunsmith.json',
        shared=CAT+'shared-sword-pommels.json',idle_report=V5+'all7_bareskinv9_digit_report.json',import_report=V5+'ue_import_receipt_v5.json',
        hashes=hashes,parts=parts)
    approved=HERE/(g+'.json')
    if approved.is_file():need(load(approved)['recipe']==record,'Input changed for '+g)
    save(d/'assembly-inputs.json',record)
    with (d/'author.log').open('xb')as f:
        command=[blender,'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','2','--python-exit-code','12','-P',d/'assemble.py']
        status=subprocess.run(list(map(str,command)),cwd=d,stdout=f,stderr=subprocess.STDOUT,
            env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1'),
            creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS).returncode
    if status:raise RuntimeError((d/'author.log').read_text(encoding='utf8',errors='replace')[-900:])
    data=load(d/'result.json')
    if approved.is_file():need(data==load(approved)['reconstructed'],g+' comparison')
    need(not load(d/'reads.json')['denied']and all(sha(d/n)==h for n,h in hashes.items()),g)
    print(g,len(parts),data['branch_count'],data['mount_cases'],data['tail_cases'],flush=True)
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('job');cli.add_argument('groups',nargs='*');cli.add_argument('--blender',type=Path,default=BL)
    a=cli.parse_args()
    bad=[]
    for g in a.groups or KEYS:
        try:run(g,a.job,a.blender)
        except Exception as ex:print(g,ex,flush=True);bad.append(g)
    if bad:sys.exit(str(bad))
