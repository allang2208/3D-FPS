"""Generate the R2 intermediate and R3 deliverables in a private work root; no UE or saved-user work reads."""
from pathlib import Path
import os,sys,json,subprocess,shutil,zlib
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[4]
sys.path.insert(0,str(HERE))
from numeric import compare,sha,need
K='MO-RETIRE-B09-R01'
ARM='SourceAssets/HandBrain20260910'
LIB='SourceAssets/ProductionMasters_20261228/Editions/HandBrainCollection_20261229.json'
R2=ARM+'/CombatR2/HandBrain_CombatR2.blend'
R3=ARM+'/CombatR3/HandBrain_CombatR3.blend'
BIN=Path(os.environ.get('BLENDER_EXECUTABLE','E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'))
SEED_FILE=(HERE/'seed.py').relative_to(ROOT).as_posix()
def redirect(current):
    original="bpy.ops.wm.open_mainfile(filepath=str(SRC/'CombatR2/HandBrain_CombatR2.blend'))"
    changed="import runpy\nrunpy.run_path(str(P/"+repr(SEED_FILE)+"))['create'](P)"
    if changed in current:return current
    need(current.count(original)==1,'unrecognized R3 author');return current.replace(original,changed)
def read(p):return json.loads(p.read_bytes())
def dump(p,v):
    with p.open('x',encoding='utf8')as f:json.dump(v,f,ensure_ascii=False,sort_keys=True,indent=1)
class Job:
    def __init__(self,d):
        need(d.resolve()==d and not d.exists()and d.is_relative_to(ROOT/'Work')and Path.cwd()==ROOT,d)
        self.home=d/K;self.home.mkdir(parents=True)
        self.pins={};self.scenes={}
        self.take((HERE/'guard.py').relative_to(ROOT),'guard.py')
    def take(self,n,t=None,h=None):
        p=ROOT/n;q=self.home/(t or n)
        need(p.resolve()==p and p.is_file()and(p.is_relative_to(ROOT/'Tools')or p.is_relative_to(ROOT/'SourceAssets')),p)
        need(q.resolve()==q and q.is_relative_to(self.home),q)
        value=sha(p);need(not h or h==value,p)
        if not q.exists():
            q.parent.mkdir(exist_ok=True,parents=True)
            with p.open('rb')as a,q.open('xb')as f:shutil.copyfileobj(a,f)
        need(sha(q)==value,q);self.pins[p.as_posix()]=value;return q
    def produce(self,label,script,inspect=None):
        d=self.home;private=d/'Private'/label;private.mkdir(exist_ok=False,parents=True)
        env=dict(os.environ,TEMP=str(private),TMP=str(private),HOME=str(private),USERPROFILE=str(private),APPDATA=str(private),PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',BLENDER_USER_EXTENSIONS=str(private/'extensions'),BLENDER_USER_RESOURCES=str(private/'profile'))
        cmd=[str(BIN),'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','2','--python-exit-code','60','-P',str(d/'guard.py'),'--',label,script]
        if inspect:cmd.append(inspect)
        log=d/(label+'.log')
        with log.open('xb')as out:
            res=subprocess.run(cmd,cwd=d,env=env,stdout=out,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        need(res.returncode==0,log.read_text(encoding='utf8',errors='replace')[-1250:])
        state=read(d/(label+'.json'));self.scenes[label]=state
        print(label,'objects',len(state['objects']),'bones',len(state['bones']),'meshes',len(state['geometry']),'actions',len(state['actions']),flush=True)
    def finish(self,report):
        need(all(sha(Path(n))==v for n,v in self.pins.items()),'source changed')
        dump(self.home/'inputs.json',self.pins)
        dump(self.home/'result.json',dict(id=K,scenes=self.scenes,**report))
def produce(dest):
    job=Job(dest);d=job.home
    (d/'Source/FPSGAME/Monsters').mkdir(exist_ok=True,parents=True)
    seed=['SourceAssets/MonsterStyleV1/handbrain/handbrain_StyleV1_Authoring.blend',ARM+'/sculpt_v06/projected_features.json','Tools/HandBrain/R2/author.py','Tools/HandBrain/R3/author.py',
          'SourceAssets/FleshHand20260926/Charge/FleshHand_Charge.blend','SourceAssets/FleshHand20260926/LocalRig/FleshHand_Green_WithLODs.blend']
    seed.extend([SEED_FILE,(HERE/'enamel.f32').relative_to(ROOT).as_posix()])
    for n in seed:job.take(n)
    script=d/seed[2];text=script.read_text(encoding='utf8')
    cut="bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'HandBrain_CombatR2.blend'))"
    need(text.count(cut)==1,script)
    replay=script.with_name('emit_r2.py')
    replay.write_text(text.replace(cut,"import runpy\nrunpy.run_path(str(PROJECT/"+repr(SEED_FILE)+"))['align'](teeth)\n"+cut),encoding='utf8',newline='\n')
    updated=d/seed[3];updated.write_text(redirect(updated.read_text(encoding='utf8')),encoding='utf8',newline='\n')
    need(not(d/R2).exists()and not(d/R3).exists(),'previous stage present')
    job.produce('R3',seed[3])
    need(not(d/R2).exists(),'unexpected R2 scene')
    job.produce('R2',replay.relative_to(d).as_posix())
    report={}
    for p in sorted((d/ARM).glob('CombatR*/*.fbx')):
        n=p.relative_to(d);source=ROOT/n
        need(source.is_file(),source)
        x=compare(p,source);x.pop('generated');report[n.as_posix()]=x
        print('FBX',p.name,x['arrays'],x['key_samples'],x['objects_matched'],len(x['delta']),flush=True)
    need(len(report)==7,'export count')
    checks={}
    for n in [ARM+'/CombatR2/production.json',ARM+'/CombatR3/rig.json','Source/FPSGAME/Monsters/HandBrainContact.h']:
        if n.endswith('.json'):checks[n]=read(d/n)==read(ROOT/n)
        else:checks[n]=(d/n).read_text(encoding='utf-8-sig')==(ROOT/n).read_text(encoding='utf-8-sig')
    job.finish(dict(fbx=report,seed=seed,approval=checks,engine=False,gameplay=False))
if __name__=='__main__':
    need(sys.argv[2:]==[K],sys.argv)
    produce(Path(sys.argv[1]))
