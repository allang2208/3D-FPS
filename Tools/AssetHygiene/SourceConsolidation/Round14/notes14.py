"""Record the corrected recovery path as a documentation-only supplement. No change to the active input set."""
from r14 import *
NOTES=OUT/'Documentation'
def seal_notes():
    source=SRC/'README.md'
    before=load(OUT/'eligible.json')['published'][str(source)]
    require(sha(source)==before==load(OUT/'master-manifest.json')[source.relative_to(ROOT).as_posix()]['sha256'],'README drift')
    raw=source.read_bytes()
    mistake=NAS.name.replace('-','_').encode()
    require(raw.count(mistake)==1 and mistake!=NAS.name.encode(),'spelling')
    fixed=raw.replace(mistake,NAS.name.encode())
    NOTES.mkdir()
    with (NOTES/'README.md').open('xb')as f:f.write(fixed)
    affected=[HERE/'Confirm-IsolatedFolder.ps1',HERE/'plan14.py',HERE.parent/'Round14.md']
    require(all(NAS.name in p.read_text(encoding='utf8') and mistake not in p.read_bytes()for p in affected),'spelling not fixed')
    dump(NOTES/'correction.json',dict(batch=BATCH,actual=str(NAS/GROUP),before=before,updated=digest(fixed),source=str(source),
         note='Only the recovery folder spelling in the README, setup helper and manual verifier changed. The original master remains immutable. Use the corrected documents in this supplement.'))
    members={p.relative_to(ROOT).as_posix():p for p in affected+[HERE/'notes14.py',HERE/'summary14.py']}
    members[source.relative_to(ROOT).as_posix()]=NOTES/'README.md'
    members['correction.json']=NOTES/'correction.json'
    archive(GROUP+'/Documentation','Master',members)
if __name__=='__main__':seal_notes()
