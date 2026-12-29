"""Switch only the accepted first-person Kaitlin blue robe. Preserve unrelated fields and formatting."""
import argparse
import hashlib
import json
import os
from pathlib import Path

root=Path(__file__).resolve().parents[4]
table=root/'Content/ColdSteelData/modular_outfits.json'
prefix='/Game/Characters/ModularOutfit20260924/Wardrobe20261226/'
old=prefix+'Contact27/Hip02/SK_Blue_Kaitlin_owner.SK_Blue_Kaitlin_owner'
new=prefix+'KaitlinHem01/SK_Blue_Kaitlin_Owner_Cover46.SK_Blue_Kaitlin_Owner_Cover46'
p=argparse.ArgumentParser()
p.add_argument('--receipt',type=Path,required=True)
p.add_argument('--restore',action='store_true')
args=p.parse_args()
def digest(b):return hashlib.sha256(b).hexdigest().upper()
def selection(obj):return obj['body_variants']['kaitlin']['items']['ue_blue_mage_robe']['owner_body_meshes']
for entry in json.loads((root/'Work/KaitlinHem/KaitlinWaist02/asset-hashes.json').read_text(encoding='utf-8-sig')):
    if digest(Path(entry['Path']).read_bytes())!=entry['Hash']:raise RuntimeError('Mesh no longer matches comparison')
src,dst=(new,old) if args.restore else (old,new)
before=table.read_bytes()
db=json.loads(before)
if selection(db)['Kaitlin']!=src or before.count(src.encode())!=1:raise RuntimeError('Unexpected outfit selection')
selection(db)['Kaitlin']=dst
after=before.replace(src.encode(),dst.encode(),1)
if db!=json.loads(after):raise RuntimeError('Scope mismatch')
receipt=args.receipt
receipt.mkdir(parents=True,exist_ok=False)
(receipt/'before.json').write_bytes(before)
tmp=table.with_name('.modular_outfits.KaitlinHem01.'+str(os.getpid())+'.tmp')
with tmp.open('xb') as f:
    f.write(after)
    f.flush()
    os.fsync(f.fileno())
if table.read_bytes()!=before:raise RuntimeError('Concurrent edit, leaving selection unchanged')
os.replace(tmp,table)
published=table.read_bytes()
if published!=after:raise RuntimeError('Table changed after selection')
report=dict(field='body_variants.kaitlin.items.ue_blue_mage_robe.owner_body_meshes.Kaitlin',prior=src,current=dst,before_sha256=digest(before),after_sha256=digest(after))
(receipt/'selection.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(report)
