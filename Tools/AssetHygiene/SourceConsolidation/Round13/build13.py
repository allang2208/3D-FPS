"""Materialize an isolated production edition. Use 'release' only from a new folder after publication."""
from plan13 import *
import subprocess,struct
from scenes import Scene,blocks,field,parse
blender=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def preflight(work,m):
    for name,j in m['jobs'].items():
        f=work/j['input'];scene=Scene(f);meta=parse(scene)
        for ref in meta['libraries']+[v[2]for v in meta['external']]:
            require(ref.startswith('//'),(name,ref))
            dep=(f.parent/ref[2:]).resolve(strict=True)
            require(dep.is_relative_to(work)and dep.relative_to(work).as_posix()in m['sources'],ref)
        for code,t,ptr,i,n,count in blocks(scene.raw):
            if code[:2] in (b'VO',b'CF',b'MC'):raise ValueError('unknown external dependency '+name)
            if code[:2]==b'VF':require(field(scene.raw,i+408,1024)=='<builtin>' or struct.unpack_from('<Q',scene.raw,i+1440)[0],name)
        del scene
def result(g,m,w):
    doc=load(w/'Products/evidence.json');r=doc['results']
    require(not doc['blocked'] and set(r)==set(m['jobs']),g)
    require(set(n.lower()for n in m['sources'])<=set(doc['inputs']),g)
    if g=='Icons':
        from PIL import Image
        for key,row in r.items():
            x=m['jobs'][key];p=ICON/(key+'.png')
            with Image.open(p)as im:require(digest(im.convert('RGBA').tobytes())==row['pixels'] and list(im.size)==row['size'],key)
            require(sha(p)==x['png'] and sha(p.with_suffix('.uasset'))==x['package'],key)
    if g=='LMG':
        import numpy as np
        for key,x in r.items():
            j=m['jobs'][key]
            if x['hash']==j['baseline']:continue
            f=Path(j['input']).name
            with gzip.open(w/'RigAuthor/Tracks'/f,'rt')as z:a=json.load(z)
            with gzip.open(folder(g)/'Tracks'/f,'rt')as z:b=json.load(z)
            require(a.keys()==b.keys()and a['tracks'].keys()==b['tracks'].keys(),key)
            err=max(float(np.max(np.abs(np.array(t)-np.array(b['tracks'][n]))))for n,t in a['tracks'].items())
            require(err<1.e-6,(key,err))
            x['max_error']=err
    if g=='M4':
        for k,j in m['jobs'].items():
            require(sha(UE/(j['ue_path'][6:]+'.uasset'))==j['accepted'],k)
    return r
def run(g,stage):
    w=WORK/g/stage
    require(not w.exists() and w.resolve()==w,w)
    initial=stage.startswith('Trial')
    f=section(g)/'edition.json' if initial else profile(g)
    if not initial:require(sha(f)==sha(section(g)/'edition.json'),g)
    m=load(f);require(m['group']==g and m['batch']==BATCH,g)
    savecopy(f,w/'edition.json',sha(f))
    for n,r in m['sources'].items():
        require((w/n).is_relative_to(w) and '..' not in Path(n).parts,n)
        p=origin(r['origin'])
        require(str(p)not in load(REC/g/'roster.json')['files'],p)
        savecopy(p,w/n,r['hash'])
    savecopy(HERE/'produce.py',w/'produce.py',sha(HERE/'produce.py'))
    env={k:v for k,v in os.environ.items() if k.upper() not in ('PYTHONPATH','PYTHONHOME','BLENDER_USER_SCRIPTS','BLENDER_USER_CONFIG','BLENDER_USER_DATAFILES')}
    env.update(PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    if g in ('Icons','M4','LMG'):cmd=[sys.executable,'-I','-B','-X','utf8',str(w/'produce.py'),str(w)]
    else:
        preflight(w,m)
        savecopy(HERE/'local_blender.py',w/'local_blender.py',sha(HERE/'local_blender.py'))
        cmd=[str(blender),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','31','--python',str(w/'produce.py'),'--',str(w)]
    rec=REC/g/'Builds';rec.mkdir(parents=True,exist_ok=True)
    log=rec/(stage+'.log')
    with log.open('xb')as h:
        q=subprocess.run(cmd,cwd=w,env=env,stdout=h,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    if q.returncode:
        print(log.read_text(encoding='utf8',errors='replace')[-1150:]);raise ValueError((g,q.returncode))
    summary=result(g,m,w)
    if not initial:
        first=rec/'Trial.json' if not (rec/'first.txt').exists() else rec/((rec/'first.txt').read_text()+'.json')
        require(summary==load(first),g+' output changed')
    dump(rec/(stage+'.json'),summary)
    if initial:
        with (rec/'first.txt').open('x') as f:f.write(stage)
    savecopy(w/'Products/evidence.json',rec/(stage+'-files.json'),sha(w/'Products/evidence.json'))
    print(now(),g,stage,'verified output',len(summary),'hash',sha(rec/(stage+'.json')),flush=True)
if __name__=='__main__':
    for g in sys.argv[2:]:run(g,sys.argv[1])
