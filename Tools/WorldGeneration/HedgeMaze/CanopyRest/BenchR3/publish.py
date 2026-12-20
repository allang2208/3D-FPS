"""Add two new packages and the dedicated T8 pool. Never replace the V8 model or any loaded asset."""
from pathlib import Path
import json,hashlib,shutil,os
host=Path(os.environ['CR_HOST'])
work=Path(os.environ['CR_WORK'])
folder=Path('Content/Dungeons/HedgeMaze/CanopyBenchR3')
cat=Path('Content/ColdSteelData/hedgemaze_catalog.json')
raw=cat.read_bytes()
old=json.loads(raw)
insert={'rest8_bench':'/Game/Dungeons/HedgeMaze/CanopyBenchR3/SM_CR3_OakSeat'}
s=raw.decode('utf-8')
nl='\r\n' if '\r\n' in s else '\n'
def before(needle,line):
    global s
    if s.count(needle)!=1:raise RuntimeError('changed catalog key: '+needle)
    s=s.replace(needle,line+nl+needle)
if not 'rest8_bench' in old['meshes']:
    before('    "rest8_bed":','    "rest8_bench": "'+insert['rest8_bench']+'",')
elif old['meshes']['rest8_bench']!=insert['rest8_bench']:raise RuntimeError('existing binding')
if 'HISM_CanopyBench' not in old['leaf_litter']['shapes']:
    before('      "HISM_CanopyBed":','      "HISM_CanopyBench": {"feet": [[0, -68, 26, 14], [0, 68, 26, 14]], "fill": 1},')
new=s.encode('utf8')
json.loads(new)
receipt=json.loads((host/'receipt.json').read_text())
if not (receipt['nanite'] and receipt['convex']==3 and receipt['slots']==1):raise RuntimeError('incomplete import')
folder.mkdir(parents=True,exist_ok=True)
record={}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for name in ('M_CR3_OakSeat','SM_CR3_OakSeat'):
    p=folder/(name+'.uasset')
    d=digest(host/p)
    if p.exists() and digest(p)!=d:raise RuntimeError('another owner '+name)
    record[name]=d
for name,d in record.items():
    p=folder/(name+'.uasset')
    if p.exists():continue
    tmp=p.with_suffix('.seat3')
    with tmp.open('xb') as dst,(host/p).open('rb') as src:shutil.copyfileobj(src,dst)
    if digest(tmp)!=d:raise IOError('incomplete copy')
    tmp.rename(p)
if new!=raw:
    with (work/'before_merge.json').open('xb') as b:b.write(raw)
    tmp=cat.with_suffix('.seat3')
    with tmp.open('xb') as f:f.write(new)
    if cat.read_bytes()!=raw:raise RuntimeError('concurrent edit')
    os.replace(tmp,cat)
(work/'published.json').write_text(json.dumps(dict(packages=record,binding=insert,imported=receipt),indent=2))
print('Added two new T8 packages and attached the seat and litter keys.')
