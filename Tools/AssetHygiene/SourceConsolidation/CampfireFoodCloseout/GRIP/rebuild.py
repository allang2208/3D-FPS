"""Regenerate only the six live roast profiles and two native takes. No project writes."""
import datetime,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
WORK=ROOT/'Work/RoastGrip-01a2cd38'
AUTH='Tools/PlayerBody/author_food_native20261010.py'
LAMB='SourceAssets/LambTwoView20261017/'
BREAD='SourceAssets/ThirdPersonFoodNative20261010/'
DATA='Content/ColdSteelData/'
KEY='CF-GRIP-R01'
FILES=[AUTH,'SourceAssets/ThirdPersonWizardDrink20261010/inputs.json',
       'SourceAssets/ThirdPersonWizardDrink20261010/authored.json',
       'SourceAssets/Consume20261006/contact-anatomy.json','SourceAssets/Consume20261006/food-geometry.json',
       LAMB+'author_body.py',LAMB+'body_rig.json',LAMB+'native_grasp.json',LAMB+'fps_motion.json',
       'SourceAssets/FoodGrip20261003/grip_profiles.json',
       'SourceAssets/FoodGrip20261003/natural_food_motion.py',
       'SourceAssets/FoodGrip20261003/publish_food_motion.py',
       DATA+'potion_use_motion.json',DATA+'player_body.json',DATA+'campfire-recipes.json']
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(p.read_bytes())
def save(p,data):
    with p.open('x',encoding='utf8')as f:json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)
def check(ok,why):
    if not ok:raise ValueError(why)

def run(stage,label):
    check(stage in ('trial','official')and re.fullmatch('[a-zA-Z0-9_-]{1,48}',label),label)
    check(ROOT==Path.cwd() and WORK.resolve()==WORK,ROOT)
    job=WORK/label
    check(not job.exists(),job)
    entry=HERE/'inputs.json'
    spec=dict(id=KEY,files={f:sha(ROOT/f) for f in FILES},
              programs={f:sha(HERE/f) for f in ('stage.py','bake.py')})
    if entry.exists() or stage=='official':
        check(load(entry)==spec,'Source changed; review the approved motion revision')
    job.mkdir(parents=True)
    for rel,h in spec['files'].items():
        source=ROOT/rel; out=job/rel
        check(source.resolve()==source or source.resolve().is_relative_to(Path('F:/FPSGAMEData/Content')),rel)
        out.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(source,out)
        check(sha(out)==h,rel)
    for n,h in spec['programs'].items():
        shutil.copyfile(HERE/n,job/n)
        check(sha(job/n)==h,n)
    # Limit the original native solver to EatBread, never author the separate baguette family.
    p=job/AUTH
    text=p.read_text(encoding='utf8')
    match=", ('baguette_bread', 'EatBaguette')"
    check(text.count(match)==1,match)
    anchor="geometry = json.loads("
    check(text.count(anchor)==1,anchor)
    # 20261010 is a native-arm donor. The V9 palm must not retroactively change its IK solve.
    donor="""import runpy
donor_root = ROOT / 'SourceAssets/FoodGrip20261003'
authored_grip = json.loads((donor_root/'grip_profiles.json').read_bytes())['bread']
motion['bread'] = runpy.run_path(str(donor_root/'publish_food_motion.py'))['runtime_family']('bread', authored_grip)
"""
    p.write_text(text.replace(match,'').replace(anchor,donor+anchor),encoding='utf8')
    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','TMP':str(job),'TEMP':str(job),
         'OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1'}
    with (job/'run.log').open('xb')as log:
        p=subprocess.run([sys.executable,'-I','-B','-X','utf8','stage.py'],cwd=job,env=env,
                         stdout=log,stderr=subprocess.STDOUT,
                         creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    check(p.returncode==0,job/'run.log')
    check(all(sha(ROOT/k)==h for k,h in spec['files'].items()),'source changed in progress')
    if not entry.exists()and stage=='trial':save(entry,spec)
    check(load(entry)==spec,'index changed')
    from compare import compare
    result=compare(job)
    save(job/'evidence.json',dict(id=KEY,stage=stage,passed=True,time=datetime.datetime.now().astimezone().isoformat(),
         inputs=spec,tools={q.name:sha(q)for q in HERE.glob('*.py')},ledger=sha(entry),isolation=load(job/'trace.json'),
         nativeSolverSubset=sha(job/AUTH),ueRun=False,runtimeTested=False,**result))
    print(job/'evidence.json',flush=True)

if __name__=='__main__':
    sys.path.insert(0,str(HERE))
    run(*sys.argv[1:])
