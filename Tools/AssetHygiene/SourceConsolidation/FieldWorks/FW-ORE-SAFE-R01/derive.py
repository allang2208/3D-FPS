"""Reconcile the two superseded deposit receipts with the active mine specifications."""
from pathlib import Path
import json
def build(scale_receipt,habitat_receipt,master):
    def load(path):return json.loads(Path(path).read_bytes())
    def paths(f):return {v.split('.')[0] for v in load(f)['saved']}
    old=paths(scale_receipt)
    combined=paths(habitat_receipt)
    meshes={p for p in combined if Path(p).name.startswith('SM_')}
    if not old==meshes or len(old)!=16:raise ValueError('Unexpected historical targets')
    current={r['name']:r for r in load(master)['models']}
    if len(current)!=20 or not {Path(s).name for s in old}<=current.keys():raise ValueError('Reconcile live variants')
    results=[]
    for package in sorted(old):
        name=Path(package).name
        approved=current[name]
        if not approved['sourceMatchesImport'] or not approved['package'].endswith(package[5:]+'.uasset'):
            raise RuntimeError(name)
        _,shape,mineral=name.rsplit('_',2)
        instance=package.rsplit('/',1)[0]+'/MI_HillsOre_'+mineral+'_'+shape
        if not instance in combined:raise RuntimeError(instance)
        results.append(dict(previousPackage=package,previousInstance=instance,source=approved['source'],authorHash=approved['sha256'],current=approved['package'],hash=approved['packageHash']))
    if len(combined)!=32:raise ValueError('Unexpected November material list')
    return results
if __name__=='__main__':
    root=Path(__file__).resolve().parents[5]
    out=build(root/'SourceAssets/OreRockScaleVariants20261110/Receipts/assets.json',root/'SourceAssets/OreSurfaceHabitat20261110/Receipts/assets.json',root/'SourceAssets/ProductionMasters_20261228/FieldWorks/FW-ORE-R01/index.json')
    print(json.dumps(out,indent=2))
