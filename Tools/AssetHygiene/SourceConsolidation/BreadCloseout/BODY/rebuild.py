"""Rebuild two native-arm takes only inside a fresh working directory."""
from pathlib import Path
import datetime,os,re,shutil,sys,hashlib,json,subprocess
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
WORK=ROOT/'Work/BreadBody-01a2cd38'
KEY='BRD-BODY-R01'
NATIVE='SourceAssets/ThirdPersonFoodNative20261010/'
UPPER='SourceAssets/ThirdPersonFoodUpperarmFix20261010/'
FINAL='SourceAssets/FoodThirdPerson20261017/'
DATA='Content/ColdSteelData/'
SOLVER='Tools/PlayerBody/author_food_native20261010.py'
CAPTURES=['SourceAssets/Consume20261006/'+n for n in ['food-geometry.json','contact-anatomy.json','baguette-grip.json']]
INPUTS=[SOLVER,'SourceAssets/ThirdPersonWizardDrink20261010/authored.json',
    'SourceAssets/ThirdPersonWizardDrink20261010/inputs.json',
    DATA+'potion_use_motion.json',DATA+'player_body.json',*CAPTURES,
    *['SourceAssets/FoodGrip20261003/'+n for n in ['publish_food_motion.py','grip_profiles.json','natural_food_motion.py']]]
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(p.read_bytes())
def save(p,x):
    with p.open('x',encoding='utf8')as f:json.dump(x,f,indent=2,ensure_ascii=False,allow_nan=False)
def check(condition,why):
    if not condition:raise ValueError(why)

def run(stage,label):
    check(ROOT==Path.cwd() and WORK.resolve()==WORK,ROOT)
    check(stage in ('trial','official') and re.fullmatch('[a-zA-Z0-9_-]{1,48}',label),label)
    job=WORK/label
    check(not job.exists(),job)
    inputs={p:sha(ROOT/p) for p in INPUTS}
    pin=HERE/'inputs.json'
    tools={f.relative_to(ROOT).as_posix():sha(f)for f in HERE.glob('*.py')}
    spec=dict(id=KEY,files=inputs,programs=tools)
    if pin.exists() or stage=='official':check(load(pin)==spec,'Changed source or recipe')
    job.mkdir(parents=True)
    for name,h in inputs.items():
        source=ROOT/name
        check(source.resolve()==source or (source.resolve().is_relative_to(Path('F:/FPSGAMEData/Content')) and name.startswith('Content/')),name)
        out=job/name
        out.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,out)
        check(sha(out)==h,name)
    shutil.copyfile(HERE/'stage.py',job/'stage.py')
    check(sha(job/'stage.py')==sha(HERE/'stage.py'),'Worker changed')
    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','TEMP':str(job),'TMP':str(job),
         'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
    with (job/'run.log').open('xb')as log:
        p=subprocess.run([sys.executable,'-I','-B','-X','utf8','stage.py'],cwd=job,stdout=log,stderr=subprocess.STDOUT,env=env,
               creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    check(p.returncode==0,job/'run.log')
    check(inputs=={p:sha(ROOT/p) for p in INPUTS},'Input drift')
    from compare import compare
    refs={(ROOT/f).resolve().as_posix():h for f,h in inputs.items()}
    result=compare(job,refs)
    check(all(sha(Path(p))==h for p,h in refs.items()),'Evidence source changed')
    if not pin.exists() and stage=='trial':save(pin,spec)
    check(load(pin)==spec,'Changed source or recipe')
    tools[pin.relative_to(ROOT).as_posix()]=sha(pin)
    save(job/'evidence.json',dict(id=KEY,stage=stage,passed=True,at=datetime.datetime.now().astimezone().isoformat(),
        inputs=dict(files=refs),tools=tools,
        trace=load(job/'trace.json'),ueRun=False,gameplayTested=False,retargetExecuted=False,**result))
    print('Saved',job/'evidence.json',flush=True)
if __name__=='__main__':
    sys.path.insert(0,str(HERE))
    run(*sys.argv[1:])
