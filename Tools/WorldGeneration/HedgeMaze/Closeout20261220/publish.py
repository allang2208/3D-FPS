"""Run only when the main editor is not holding the affected packages."""
from pathlib import Path
import sys,json,shutil,hashlib,subprocess,os
base=Path(sys.argv[1]);host=base/'AssetHost'
original=json.loads((base/'scope.json').read_text());changed=json.loads((base/'assets_changed.json').read_text())
after=json.loads((base/'after.json').read_text())
def protect():
    listing=subprocess.run(['tasklist.exe','/fi','imagename eq UnrealEditor.exe','/fo','csv','/nh'],capture_output=True,check=True)
    if b'unrealeditor.exe' in listing.stdout.lower():raise RuntimeError('interactive editor active')
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
if not os.environ.get('COURT_PRIVATE'):protect()
def rel(k):return Path('Content')/(k[6:]+'.uasset')
receipts={}
for k in changed:
    part=rel(k)
    if k not in original:raise RuntimeError(k)
    saved=after['mesh'].get(k) or after['mat'].get(k)
    if not saved:raise ValueError('missing cold readback '+k)
    if 'lods' in saved:
        if saved['nanite']:
            if not saved['explicit'] or not int(saved['tags'].get('NaniteTriangles','0')):raise ValueError(k)
            for slot in saved['slots']:
                if not after['mat'][slot]['nanite']:raise ValueError(slot)
        elif saved['lods']!=3 or not all(n>0 for n in saved['sizes']):raise ValueError(k)
    digest=sha(host/part)
    old=original[k].get('sha256')
    actual=sha(part) if part.is_file() else None
    if actual not in (old,digest):raise ValueError('parallel change '+k)
    if actual==old and old and digest!=old:
        dst=base/'Before'/part;dst.parent.mkdir(parents=True,exist_ok=True)
        if not dst.exists():shutil.copy2(part,dst)
        if sha(dst)!=old:raise RuntimeError('backup mismatch')
    receipts[k]=dict(old=old,new=digest,bytes=(host/part).stat().st_size)
catalog=Path('Content/ColdSteelData/hedgemaze_catalog.json');raw=catalog.read_bytes()
s=raw
for name,key in [('RavenBedding','raven7_bedding'),('RavenPaving','raven7_paving')]:
    if ('"'+key+'"').encode() not in s:
        pos=s.index(b'    "raven7_plinth":')
        line=('    "'+key+'": "/Game/Dungeons/HedgeMaze/CourtCloseoutR1/SM_HC_'+name+'",').encode()
        s=s[:pos]+line+(b'\r\n' if b'\r\n' in raw else b'\n')+s[pos:]
if os.environ.get('COURT_PRIVATE'):
    (base/'private_catalog.json').write_bytes(s)
    raise SystemExit(0)
protect()
for k,r in receipts.items():
    part=rel(k)
    if part.exists() and sha(part)==r['new']:continue
    part.parent.mkdir(exist_ok=True,parents=True)
    tmp=part.with_suffix('.courtsave')
    if tmp.exists():raise FileExistsError(tmp)
    shutil.copy2(host/part,tmp)
    if (sha(part) if part.exists() else None)!=r['old'] or sha(tmp)!=r['new']:raise FileExistsError(part)
    os.replace(tmp,part)
if raw!=s:
    if catalog.read_bytes()!=raw:raise RuntimeError('Concurrent catalog change')
    catalog.write_bytes(s)
for k,r in receipts.items():
    if sha(rel(k))!=r['new']:raise ValueError(k)
(base/'published.json').write_text(json.dumps(receipts,indent=1))
print('Published',len(receipts),'files',sum(i['bytes'] for i in receipts.values()),'bytes')
