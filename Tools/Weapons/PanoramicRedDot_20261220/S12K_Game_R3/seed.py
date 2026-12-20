from pathlib import Path
import json,hashlib,shutil,re
X=Path(__file__).resolve().parent
P=X.parents[3]
Y=P/'Work'/X.parent.name/X.name
host=Y/'Host'
B=Path('F:/FPSGAMEData/ArtProduction')
src=B/'SourceAssets/Weapons'/X.parent.name/'Model_R2'
Z=B/X.parent.name/X.name
def read(f):return json.loads(f.read_text(encoding='utf-8-sig'))
def save(f,o):f.write_text(json.dumps(o,ensure_ascii=False,indent=2),encoding='utf8')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
spec=read(src/'RD01_manifest.json')['variants']['Saiga12K']
optic=spec['legacy_ue_path']
seat=optic.replace('_panoramic','_OpticSeat_panoramic')
base='/Game/Weapons/Saiga12K/RD01_R3'
def rel(q):
    if not re.fullmatch('/Game/[A-Za-z0-9_/-]+',q):raise ValueError(q)
    return Path(q[6:]+'.uasset')
def seed():
    Y.mkdir(exist_ok=True,parents=True)
    if (Y/'seed.json').exists():raise RuntimeError('Existing host')
    pending=[optic,seat]
    done={}
    while pending:
        k=pending.pop()
        if k in done: continue
        f=P/'Content'/rel(k)
        if not f.is_file():continue
        dst=host/'Content'/rel(k)
        dst.parent.mkdir(exist_ok=True,parents=True)
        shutil.copy2(f,dst)
        done[k]=sha(dst)
        with f.open('rb') as h: pending.extend(s.decode() for s in re.findall(rb'/Game/[A-Za-z0-9_/-]+',h.read(500000)) if not s.startswith(b'/Game//'))
    save(Y/'seed.json',dict(source=done,optic=optic,seat=seat,spec=spec,base=base))
    print('Private host',len(done))
if __name__=='__main__':seed()
