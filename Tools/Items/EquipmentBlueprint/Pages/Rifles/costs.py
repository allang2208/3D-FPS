"""Apply the current folio's inventory cost with no changes to old jobs or other categories."""
from pathlib import Path
from datetime import datetime
import json,os,sys

project=Path(__file__).resolve().parents[5]
data=project/'Content/ColdSteelData'
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from folio_costs import update
update(sys.argv[1],'Rifles')
path=data/'gun-assembly.json'
archive=Path(sys.argv[1])/'EquipmentBlueprint'/'20261215-Rifles'
archive.mkdir(parents=True,exist_ok=True)
items=json.loads((data/'items.json').read_text(encoding='utf-8-sig'))
original=path.read_bytes()
raw=original.decode('utf8')
expected={i for i,v in items.items() if v.get('weaponType')=='rifle'}
material='search_precision_mechanism'
rows=json.loads(original)['recipes']
before={}
adjusted=raw
for r in rows:
    product=r['output']
    if product not in expected: continue
    if product in before: raise ValueError('Duplicate product '+product)
    old=r['inputs']
    before[product]=old
    costs=[e for e in old if e['item']!=material]+[dict(item=material,count=1)]
    if old==costs:continue
    newline='\r\n' if '\r\n' in raw else '\n'
    def block(inputs):
        return newline.join('      '+line if n else line for n,line in enumerate(
            json.dumps(inputs,ensure_ascii=False,indent=2).splitlines()))
    prefix='"output": "' + product + '",'+newline+'      "inputs": '
    start=prefix+block(old)
    if adjusted.count(start)!=1:raise RuntimeError('Catalog format or cost changed: '+product)
    adjusted=adjusted.replace(start,prefix+block(costs),1)
if set(before)!=expected:raise RuntimeError('Missing assembly recipes')
if raw!=adjusted:
    stamp=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    (archive/('gun-assembly-before-'+stamp+'.json')).write_bytes(original)
    tmp=path.with_name('gun-assembly.'+stamp+'.tmp')
    tmp.write_bytes(adjusted.encode('utf8'))
    if path.read_bytes()!=original: raise RuntimeError('Active edit; did not overwrite gun-assembly.json')
    os.replace(tmp,path)
    (archive/('costs-'+stamp+'.json')).write_text(json.dumps(dict(previous=before,required={material:1}),indent=2),encoding='utf8')
print('Inventory cost set for',len(before),'entries. Archive:',archive)
