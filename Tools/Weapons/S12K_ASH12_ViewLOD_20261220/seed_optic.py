from source import *
import re
host=B/'OpticStage'
src=stage/'Content'
done=set()
queue=[paths['EOTH']]
while queue:
    k=queue.pop()
    if k in done:continue
    done.add(k)
    f=src/rel(k)
    if not f.is_file():continue
    dst=host/'Content'/rel(k)
    dst.parent.mkdir(exist_ok=True,parents=True)
    if not dst.exists():shutil.copy2(f,dst)
    with f.open('rb')as stream:
        queue.extend(s.decode() for s in re.findall(rb'/Game/[a-zA-Z0-9_/-]+',stream.read(500000)) if not s.startswith(b'/Game//'))
if digest(host/'Content'/rel(paths['EOTH']))!=read(B/'seed.json')['source'][paths['EOTH']]['before']:
    raise RuntimeError('Optic authoring stage already contains a saved revision')
print('Independent optic stage',len(done))
