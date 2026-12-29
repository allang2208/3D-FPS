"""Publish just the reviewed female body paths. Never reset the rest of the shared catalog."""
from panels import *
import os,re
from collections import Counter
import argparse

p=argparse.ArgumentParser()
p.add_argument('batch')
p.add_argument('version')
p.add_argument('--receipt',type=Path,required=True)
p.add_argument('--archive',type=Path,help='Use an archived input.json and saved.json for a later scoped rollback')
p.add_argument('--only',nargs='+',choices=list(keys),default=list(keys))
p.add_argument('--restore',action='store_true')
args=p.parse_args()
assert re.fullmatch(r'R[0-9]+',args.version)
if args.archive and not args.restore:raise ValueError('Archive is for rollback only')
directory=args.archive or work/args.batch
table=ROOT/'Content/ColdSteelData/modular_outfits.json'
raw=table.read_bytes()
db=json.loads(raw)
rigs=db['body_variants']['kaitlin']['items']
hashes={Path(r['Path']).stem:r['Hash'].lower() for r in json.loads((directory/'saved.json').read_bytes())}
if not args.restore:
    conflicts=json.loads((directory/'new-mismatches.json').read_bytes())
    if any(entry[0] in args.only for entry in conflicts):raise ValueError('Candidate requires additional review')
    perf=ROOT/'Work/BlueMageCuffR3'/args.batch/'jump'
    for proof in ['times-ms.csv','contact.csv','frames.csv']:
        if not (perf/proof).stat().st_size:raise ValueError(proof)
receipt=[]
content=raw
for spec in json.loads((directory/'input.json').read_bytes()):
    key=spec['key']
    if key not in args.only:continue
    pkg=spec['package']
    old=ROOT/'Content'/(pkg+'.uasset')
    if digest(old)!=spec['sha256']:raise ValueError('Prior mesh changed '+pkg)
    stem='SK_Panel_'+key+'_'+args.version
    new=ward+'Wardrobe20261226/PanelRetopo/'+args.version+'/'+stem
    updated=ROOT/'Content'/(new+'.uasset')
    if not args.restore and digest(updated)!=hashes[stem]:raise ValueError('Reviewed mesh changed '+new)
    one,two=(reference(new),reference(pkg)) if args.restore else (reference(pkg),reference(new))
    field=rigs[spec['item']][spec['branch']]
    if field['Kaitlin']!=one or raw.count(one.encode())!=1:raise ValueError('Unexpected catalog input '+key)
    field['Kaitlin']=two
    content=content.replace(one.encode(),two.encode(),1)
    receipt.append(dict(key=key,field='body_variants.kaitlin.items.'+spec['item']+'.'+spec['branch']+'.Kaitlin',old=one,current=two))
if len(receipt)!=len(args.only) or json.loads(content)!=db:raise RuntimeError('Scope changed')
args.receipt.mkdir(parents=True,exist_ok=False)
(args.receipt/'before.json').write_bytes(raw)
tmp=table.with_name('.KaitlinPanel.'+str(os.getpid())+'.tmp')
with tmp.open('xb') as f:
    f.write(content);f.flush();os.fsync(f.fileno())
if table.read_bytes()!=raw:raise RuntimeError('Concurrent edit, no publication')
os.replace(tmp,table)
if table.read_bytes()!=content:raise RuntimeError('Unexpected table after atomic publication')
(args.receipt/'selection.json').write_text(json.dumps(dict(fields=receipt,prior_sha256=hashlib.sha256(raw).hexdigest(),
    table_sha256=digest(table)),indent=2),encoding='utf8')
print('Updated',len(receipt),'Kaitlin garment references')
