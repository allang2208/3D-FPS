"""Re-run the named CAD, grip, camera and action products from approved inputs after switching."""
from guard19 import *
from eagle19 import recreate
EG=T/'Round13'
def execute(g):
    d=WORK/g;q=d/'After';tool=HERE/g
    require(q.resolve()==q and not q.exists()and (record(g)/'move.json').is_file(),q)
    q.mkdir()
    def call(label,cmd):
        with (q/(label+'.log')).open('xb')as log:
            p=subprocess.run(list(map(str,cmd)),cwd=ROOT,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'),stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        if p.returncode:print((q/(label+'.log')).read_text(encoding='utf8',errors='replace')[-680:]);raise ValueError((label,p.returncode))
        print(now(),g,label,flush=True)
    py=[sys.executable,'-B','-X','utf8']
    bl=[BLENDER,'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','3','--python-exit-code','5','-P']
    if g=='HG01':
        call('master',py+[tool/'rebuild.py',W,q/'body',BLENDER])
        for name,flags in (('actions',[]),('paired',['--shared'])):call(name,bl+[tool/'actions.py','--',W,q/name,*flags])
        call('camera',py+[tool/'tactical.py',W/'NightjarN9_20261217/R5/Animation',q/'camera',C/'PistolTacticalCamera.inl'])
    elif g=='HG02':
        call('rigs',py+[tool/'rigs.py',BLENDER,W,U,q/'rigs'])
    elif g=='HG03':g18author(q/'fitted',True)
    elif g=='HG04':
        call('sights',py+[tool/'rebuild.py',q/'sights','--weapons',W,'--blender',BLENDER])
        recreate(q/'Sprint',True)
        call('eagle',py+[EG/'export_current.py','Eagle',(q/'Eagle').relative_to(ROOT)])
    elif g=='HG05':
        call('solve',py+['-I',tool/'rebuild.py',q/'solve','--takes',DWBASE/'R1','--approved',DWBASE/'R2','--recipe',DWTOOL/'R2'])
        call('export',bl+[tool/'export.py','--',q/'solve',DWTOOL/'R2',DWBASE/'R2',D,q/'export'])
    elif g=='HG06':
        call('draw',py+[tool/'rebuild.py',ROOT,W,q/'draw',BLENDER])
        call('profiles',py+[tool/'profiles.py',ROOT,W,q/'profiles'])
    result=compare(g);dump(q/'verified.json',result);print(now(),g,result)
def compare(g):
    d=WORK/g;q=d/'After'
    if g=='HG01':
        a=load(d/'rebuild2/compare.json');b=load(q/'body/compare.json')
        require(len(a)==18 and set(a)==set(b),g)
        diff=0.
        for n,t in b.items():
            require(a[n]['prior']==t['prior']and a[n]['arrays']==t['arrays']and t['metrics']==a[n]['metrics'],n)
            require(all('Tangent'in key or 'Binormal'in key for key in t['different']),n)
            diff=max([diff]+[v['max_abs']for v in t['delta'].values()])
        require(diff<1e-5,diff)
        for a1,b1 in [('actions3','actions'),('actions4','paired')]:
            x=load(d/a1/'actions.json');y=load(q/b1/'actions.json')
            require(set(x)==set(y)and all(t['actions']==y[n]['actions']for n,t in x.items()),a1)
        c=load(q/'camera/camera.json')
        require(c['equal_text']and c['frames']==load(d/'camera/camera.json')['frames'],g)
        return dict(fbx=18,actions=163,tangents=diff,camera=c['frames'])
    if g=='HG02':
        a=d/'Rigs03';b=q/'rigs';roles=load(a/'rigs.json')['branches']
        require(load(b/'rigs.json')['branches']==roles and all(all(r.values())for r in roles.values()),g)
        first=load(a/'Inspect/comparison.json')['results'];last=load(b/'Inspect/comparison.json')['results']
        require(set(first)==set(last)and all(first[n]['baseline']==t['baseline']==t['current']and t['equal']for n,t in last.items()),g)
        maxima={}
        for name in ('final','Game_R5','Model_R4'):
            x=load(a/(name+'.json'));y=load(b/(name+'.json'));require(set(x)==set(y),name)
            for n,t in y.items():
                require(t['other_fields_identical']and t['before']==x[n]['before'],n)
                for prop,delta in t['max_abs_delta'].items():
                    require(delta<=max(1e-6,x[n]['max_abs_delta'].get(prop,0)+5e-7),(n,prop,delta))
                    maxima[prop]=max(maxima.get(prop,0.),delta)
        return dict(roles=14,retained_engraving_sources=True,vector_delta=maxima)
    if g=='HG03':
        x=load(work(g)/'GripsTrial/Products/evidence.json');y=load(q/'fitted/Products/evidence.json')
        require(x==y and len(y)==19 and all(row['match']for row in y.values()),g)
        return dict(matches=19)
    if g=='HG04':
        x=load(d/'new1/compare.json');y=load(q/'sights/compare.json')
        require(x==y and all(y.values()),g)
        a=load(d/'Eagle/Products/evidence.json');b=load(q/'Eagle/Products/evidence.json')
        require(not b['blocked']and b['results']==a['results'],g)
        require(load(q/'Sprint/checked.json')==load(work(g)/'SprintTrial/checked.json'),g)
        return dict(master=len(b['results']),optic_lods=9,bodies=9,sprint=2)
    if g=='HG05':
        a=load(d/'rebuild01/proof.json');b=load(q/'solve/proof.json')
        require(b['timeline_exact']and a['clips']==b['clips']and b['total_frames']==1883,g)
        x=load(d/'export02/export-proof.json')['files'];y=load(q/'export/export-proof.json')['files']
        require(len(x)==len(y)==12 and x==y,g)
        return dict(clips=len(b['clips']),frames=1883,fbx=12)
    if g=='HG06':
        a=load(d/'FormalTrial/evidence.json');b=load(q/'draw/evidence.json')
        require(a['comparison']==b['comparison']and not b['changes']and b['comparison']['different_values']==0,g)
        x=load(d/'profiles1/evidence.json');y=load(q/'profiles/evidence.json')
        require(len(y)==4 and all(t['equals_current']and t['equals_reference']and t['sha256']==x[k0]['sha256']for k0,t in y.items()),g)
        return dict(channels=b['comparison']['channels'],keys=b['comparison']['keys'],profiles=4)
if __name__=='__main__':execute(sys.argv[1])
