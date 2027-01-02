"""Re-export into a new empty work folder from approved editable inputs only."""
import json,subprocess,os,sys,hashlib,shutil
from pathlib import Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def build(recipe,work,blender):
    data=json.loads(recipe.read_text('utf-8-sig'))
    work.mkdir(exist_ok=False)
    assert work.resolve()==work
    for key,v in data['inputs'].items():
        src=Path(v['path'])
        if sha(src)!=v['sha256']:raise RuntimeError(f'Input changed: {src}')
        dst=work/key
        dst.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(src,dst)
        if sha(dst)!=v['sha256']:raise RuntimeError(dst)
    tool=work/'export_portal.py'
    script=tool.read_text('utf-8-sig')
    for key,value in data['rebase'].items():
        assert script.count(repr(key))==1
        script=script.replace(repr(key),repr((work/value).as_posix()))
    assert not any(path in script for path in ('E:/','F:/','Y:/','D:/FPS3D/FPSGAME/SourceAssets/'))
    tool.write_text(script,'utf-8')
    with (work/'blender.log').open('xb') as log:
        subprocess.run([str(blender),'--background','--factory-startup','--disable-autoexec','--threads','4','--python-exit-code','1','--python',str(tool)],cwd=work,stdout=log,stderr=subprocess.STDOUT,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'BoundaryCloseout/SD-SURFACE24-R01'))
    from compare import compare
    here=Path(data['formal'])
    for name in ('Authored/GamedevPortal_Original.blend','reference_portal.png'):
        assert sha(here/name)==sha(work/name)
    formal=json.loads((here/'export_manifest.json').read_text('utf-8-sig'))['exports']
    out=json.loads((work/'export_manifest.json').read_text('utf-8-sig'))['exports']
    assert len(out)==len(formal)==2
    evidence=[]
    for a,b in zip(formal,out):
        assert a['materials']==b['materials'] and a['triangles']==b['triangles'] and a['asset']==b['asset']
        assert len(b['dimensions_m'])==3 and all(abs(x-y)<=1e-6 for x,y in zip(a['dimensions_m'],b['dimensions_m']))
        name='Authored/'+b['asset']+'.fbx'
        evidence.append(dict(**b,formalSha=sha(here/name),rebuiltSha=sha(work/name),geometry=compare(here/name,work/name)))
    return dict(exports=evidence,project=sha(work/'Authored/GamedevPortal_UE.blend'),blender=str(blender),recipe=sha(recipe),copiedInputs=list(data['inputs']),historicalInputUsed=False)
if __name__=='__main__':
    print(json.dumps(build(*map(lambda x:Path(x).absolute(),sys.argv[1:4])),indent=2))
