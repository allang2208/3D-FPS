"""Publish the selected Vol. II inventory costs, retaining unrelated JSON bytes and legacy costs."""
import copy, json, os, re, sys
from datetime import datetime
from pathlib import Path

project=Path(__file__).resolve().parents[4]
sys.dont_write_bytecode=True
sys.path.insert(0,str(project/'Tools/GunWorkbench'))
from assembly_recipe_policy import FOLIO_PRODUCTS, apply_folio_costs


def update(art_root, series=None):
    target=project/'Content/ColdSteelData/gun-assembly.json'
    version='20261215-'+series if series in ('Snipers','Shotguns','Pistols') else '20261215-MetalOnly'
    batch=Path(art_root)/'EquipmentBlueprint'/version
    batch.mkdir(exist_ok=True,parents=True)
    products=set(FOLIO_PRODUCTS[series]) if series else set().union(*FOLIO_PRODUCTS.values())
    original=target.read_bytes()
    text=original.decode('utf-8')
    entries=json.loads(original)['recipes']
    receipt={}
    for old in entries:
        key=old['output']
        if key not in products: continue
        if key in receipt: raise ValueError('Duplicate recipe for '+key)
        row=copy.deepcopy(old)
        apply_folio_costs(row)
        if not row['inputs'] or row.get('metal_count',0)<=0: raise ValueError('Missing inventory cost for '+key)
        receipt[key]=dict(old=old['inputs'],old_metal=old.get('metal_count'),new=row['inputs'],metal=row['metal_count'])
        if row==old: continue
        # Operate on the exact object by output, since metal_count can appear before or after inputs.
        tag='"output": '+json.dumps(key)
        if text.count(tag)!=1: raise RuntimeError('Unexpected output key layout: '+key)
        start=text.rfind('\n    {',0,text.index(tag))+1
        obj,end=json.JSONDecoder().raw_decode(text,start+4)
        if obj!=old: raise ValueError('Active data changed: '+key)
        block=text[start:end]
        nl='\r\n' if '\r\n' in block else '\n'
        def inputs(value):
            return '"inputs": '+(nl+'      ').join(json.dumps(value,ensure_ascii=False,indent=2).splitlines())
        revised=block.replace(inputs(old['inputs']),inputs(row['inputs']),1)
        if 'metal_count' in old:
            revised=re.sub(r'"metal_count":\s*\d+', '"metal_count": '+str(row['metal_count']),revised,count=1)
        else:
            revised=revised.replace('"inputs": ','"metal_count": '+str(row['metal_count'])+','+nl+'      "inputs": ',1)
        if json.loads(revised)!=row: raise ValueError('Unsupported object format: '+key)
        text=text[:start]+revised+text[end:]
    if set(receipt)!=products: raise ValueError('Missing configured folio entries')
    content=text.encode('utf-8')
    if content==original:
        print('No new inventory changes')
        return
    stamp=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    before=batch/('gun-assembly-before-'+stamp+'.json')
    before.write_bytes(original)
    temp=target.with_name('gun-assembly.'+stamp+'.tmp')
    temp.write_bytes(content)
    if target.read_bytes()!=original: raise RuntimeError('File changed; no write to the live catalog')
    os.replace(temp,target)
    note=batch/('costs-'+stamp+'.json')
    note.write_text(json.dumps(dict(backup=before.name,products=receipt),indent=2),encoding='utf8')
    print('Applied new game costs:',note)


if __name__=='__main__':
    update(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else None)
