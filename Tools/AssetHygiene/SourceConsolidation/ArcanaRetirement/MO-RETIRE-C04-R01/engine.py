"""Isolated offline exports. Copy just the required licensed texture sources, editable scenes and creator scripts.
The working root must be new. No import into Content and no rendered output."""
from pathlib import Path
import sys,os,subprocess,hashlib,json,shutil,zlib,struct
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
BASE=Path('F:/FPSGAMEData/ArtProduction/SourceAssets')
LIB=BASE/'ProductionMasters_20261228/Editions/ChoirAndChestSerpentCollection_20261231.json'
BIN=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def need(x,m):
    if not x:raise ValueError(m)
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(p.read_bytes())
def dump(p,d):
    with p.open('x',encoding='utf8',newline='\n')as h:json.dump(d,h,sort_keys=True,indent=1,ensure_ascii=False)
class Stage:
    def __init__(self,work,identifier,monster):
        need(work.is_absolute()and work.resolve()==work and not work.exists()and work.is_relative_to(ROOT/'Work')and Path.cwd().resolve()==ROOT,work)
        self.id=identifier
        self.home=work/identifier
        self.inputs={}
        self.root=self.home/'SourceAssets'
        self.monster='Monsters/'+monster
        self.src=self.root/self.monster
        self.code=self.home/'Author'
        self.priv=self.home/'Private'
        self.index=load(LIB)
        self.index_hash=sha(LIB)
        self.scenes={};self.log=[];self.keys=[]
        self.home.mkdir(parents=True)
        for p in [self.code,self.priv,self.src]:p.mkdir(parents=True)
    def take(self,p,target=None,expected=None):
        need(p.is_file()and p.resolve()==p and (p.is_relative_to(BASE)or p.is_relative_to(ROOT/'Tools')),p)
        if target is None:target=self.root/p.relative_to(BASE)
        need(target.is_relative_to(self.home)and target.resolve()==target,target)
        before=sha(p);need(not expected or before==expected,p)
        if not target.exists():
            target.parent.mkdir(exist_ok=True,parents=True)
            with p.open('rb')as a,target.open('xb')as b:shutil.copyfileobj(a,b)
        need(sha(target)==before,p)
        self.inputs[p.as_posix()]=before
        return target
    def seed(self,name):
        label=self.monster+'/'+name
        item=self.index['sources'][label]
        source=self.take(BASE/label,expected=item['sha256'])
        desc=self.take(BASE/item['recipe'],expected=item['recipe_sha256'])
        recipe=json.loads(zlib.decompress(desc.read_bytes()))
        need(recipe['editable']==item['sha256']and recipe['scene']==label,name)
        self.keys.append(label)
        for _,n,*r in recipe['images']:self.take(BASE/n,expected=Path(n).stem)
        for n in item['dependencies']:
            dep=self.index['shared'][n]
            self.take(BASE/dep['source'],self.root/n,dep['sha256'])
        return source
    def codefiles(self,names):
        for name in names:
            p=ROOT/'Tools'/self.monster/name
            self.take(p,self.code/name)
        self.take(HERE/'guard.py',self.home/'guard.py')
    def execute(self,tag,script,scene=None,env=None):
        temp=self.priv/tag;temp.mkdir()
        config=dict(os.environ,TEMP=str(temp),TMP=str(temp),HOME=str(temp),USERPROFILE=str(temp),APPDATA=str(temp),PYTHONUTF8='1',
                    PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',BLENDER_USER_EXTENSIONS=str(temp/'extensions'),BLENDER_USER_RESOURCES=str(temp/'profile'))
        config.update(env or {})
        cmd=[str(BIN),'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','2','--python-exit-code','60','-P',str(self.home/'guard.py'),'--',tag,script]
        if scene is not None:cmd.append(scene.relative_to(self.home).as_posix())
        log=self.home/(tag+'.log')
        with log.open('xb')as f:
            q=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,cwd=self.home,env=config,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        need(q.returncode==0,log.read_text(encoding='utf8',errors='replace')[-1400:])
        report=load(self.home/(tag+'.json'))
        self.scenes[tag]=report
        print(self.id,tag,len(report['bones']),len(report['objects']),len(report['actions']),flush=True)
    def reference(self,file):
        p=BASE/file.relative_to(self.root)
        if not p.is_file():return None
        return self.take(p,self.home/'ArchiveReference'/file.relative_to(self.root))
    def finish(self,products,chain):
        need(all(sha(Path(p))==h for p,h in self.inputs.items()),'input drift')
        need(self.index_hash==sha(LIB),LIB)
        dump(self.home/'inputs.json',self.inputs)
        dump(self.home/'catalog.json',dict(index=LIB.as_posix(),sha=self.index_hash,seeds={n:self.index['sources'][n]for n in self.keys}))
        report=dict(id=self.id,scenes=self.scenes,fbx=products,source_chain=chain,mode='Offline Blender authoring only',runtime=False,engine=False)
        dump(self.home/'result.json',report)
        print('exported',len(products),flush=True)
