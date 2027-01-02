"""Isolated production checkout. Material paths refer to UE packages, never archived or loose textures."""
from pathlib import Path as P
import sys,os,subprocess,json,struct,shutil,hashlib,zlib,re,collections
from concurrent.futures import ThreadPoolExecutor
from references import root,load,save,sha,package
here=P(__file__).resolve().parent
master=root/'SourceAssets/ProductionMasters_20261228/WearableEditions'
blender=P(os.environ.get('FPS_BLENDER_EXE','E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'))
def need(ok,message):
    if not ok:raise ValueError(str(message))
def digest(v):return hashlib.sha256(v).hexdigest()
def fresh(where):
    need(where.resolve()==where and where.is_relative_to(root/'Work') and not where.exists(),where)
    where.mkdir(parents=True)
def env(where):
    result={k:v for k,v in os.environ.items() if k.upper()in {'SYSTEMROOT','COMSPEC','WINDIR','SYSTEMDRIVE','PROGRAMFILES','NUMBER_OF_PROCESSORS','PROCESSOR_ARCHITECTURE','PROCESSOR_IDENTIFIER','PATHEXT'}}
    local=str(where/'Local')
    result.update(PATH=str(blender.parent)+';'+os.environ['SystemRoot']+'\\System32',USERPROFILE=local,HOME=local,APPDATA=local,LOCALAPPDATA=local,TEMP=local,TMP=local,
         PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',
         BLENDER_USER_CONFIG=local,BLENDER_USER_SCRIPTS=local,BLENDER_USER_EXTENSIONS=local)
    return result
def command(script,where,inputs):
    shutil.copyfile(here/script,where/script)
    need(sha(here/script)==sha(where/script),script)
    (where/'Local').mkdir()
    cmd=[str(blender),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','61','--python',str(where/script),'--',str(where)] if script=='make_scene.py' else [sys.executable,'-I','-B','-X','utf8',str(where/script),str(where)]
    with (where/'build.log').open('xb')as log:
        with subprocess.Popen(cmd,cwd=where,env=env(where),stdin=subprocess.PIPE,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)as p:
            for block in inputs:
                p.stdin.write(struct.pack('<Q',len(block)))
                p.stdin.write(block)
            p.stdin.close()
            code=p.wait()
    need(not code,(where,code,(where/'build.log').read_text('utf8',errors='replace')[-680:]))
    io=load(where/'io.json')
    need(not io['blocked'],io)
def source_bytes(lib,row):
    path=lib/row['input']
    need(path.resolve()==path and path.is_relative_to(lib) and path.is_file(),path)
    raw=zlib.decompress(path.read_bytes())
    need(digest(raw)==row['fbx_sha256'] and len(raw)==row['fbx_bytes'],path)
    return raw
def geometry(folder,rows,fetch,materialize=True,workers=2):
    def chunk(n):
        where=folder/('scene-%02d'%n)
        sub=dict(sorted(rows.items())[n::workers])
        if not sub:return {}
        fresh(where)
        save(where/'scene.json',dict(models=sub,save=materialize))
        command('make_scene.py',where,(fetch(row)for key,row in sorted(sub.items())))
        results=[json.loads(line)for line in (where/'results.jsonl').read_text('utf8').splitlines()]
        need(len(results)==len(sub),where)
        for result,row in zip(results,sub.values()):
            need(result['asset']==row['package'],row)
        return dict(zip(sub,results))
    allresults={}
    with ThreadPoolExecutor(max_workers=workers)as pool:
        for chunk_result in pool.map(chunk,range(workers)):allresults.update(chunk_result)
    save(folder/'geometry.json',allresults)
    check=[(n,d['error'][-320:])for n,d in allresults.items()if 'error' in d]
    need(not check,(len(check),check[:4]))
    return allresults
def compile_binding(folder,lib,entry):
    where=folder/'Bindings'
    fresh(where)
    spec=load(lib/entry/'index.json')
    need(spec['id']==entry and spec['schema']==1,entry)
    save(where/'source.json',spec)
    def images():
        for item,h in sorted(spec['icons'].items()):
            f=lib/entry/item
            need(f.resolve()==f and f.is_relative_to(lib/entry) and sha(f)==h,f)
            yield f.read_bytes()
    command('make_binding.py',where,images())
    return load(where/'result.json')
def run(entry,label,lib=master,workers=2,materialize=True):
    need(re.fullmatch(r'(ue_[a-z0-9_]+|Shared)',entry)and re.fullmatch(r'[a-zA-Z0-9_-]{3,60}',label),entry)
    index=lib/entry/'index.json'
    need(index.resolve()==index,index)
    controls=load(index)
    where=root/'Work'/label/entry
    fresh(where)
    result=compile_binding(where,lib,entry)
    print('Bindings',entry,result['counts'],flush=True)
    rows=controls['geometry']
    need(all((lib/row['input']).is_relative_to(lib/entry)or(lib/row['input']).is_relative_to(lib/'Shared')for row in rows.values()),entry)
    output=geometry(where,rows,lambda r:source_bytes(lib,r),materialize,workers)
    print('Models',entry,len(output),flush=True)
    return result,output
if __name__=='__main__':
    run(*sys.argv[1:3])
