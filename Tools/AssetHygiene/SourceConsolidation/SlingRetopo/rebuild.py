"""Run a fresh, portable reconstruction in Work. No files are replaced."""
from prepare import *
import zlib,subprocess
def kit(path,source=HERE):
    path.mkdir(parents=True,exist_ok=False)
    lookup=load(OUT/'Routing.json')['targets']
    save(path/'models.json',lookup)
    for k,entry in lookup.items():
        row=entry['record']
        p=path/row['file']
        with p.open('xb')as f:f.write(zlib.decompress((M/row['input']).read_bytes()))
        check(sha(p)==row['fbx_sha256'],k)
    for p in [source/'author.py',source/'panels.mjs',source/'groups.py',MESHOPT]:
        with (path/p.name).open('xb')as f:f.write(p.read_bytes())
        check(sha(p)==sha(path/p.name),p)
def rebuild(name):
    check(re.fullmatch('[a-zA-Z0-9_-]{2,48}',name),name)
    folder=JOB/name
    check(folder.resolve()==folder and not folder.exists(),'New directory under Work only')
    source=folder/'Source'
    kit(source)
    subprocess.run([sys.executable,'-B','-I','-X','utf8',source/'author.py',folder/'Payload',folder/'Solve',shutil.which('node'),BLENDER.parent],cwd=source,check=True)
    subprocess.run([BLENDER,'-b','-t','4','--factory-startup','--python-exit-code','1','--python',source/'groups.py','--',folder],cwd=source,check=True)
if __name__=='__main__':rebuild(sys.argv[1])
