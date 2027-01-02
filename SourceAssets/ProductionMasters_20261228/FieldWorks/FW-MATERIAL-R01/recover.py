"""Recover 25 historical packages into a new Work directory only."""
from pathlib import Path
import argparse, hashlib, json
def retrieve(output=None):
    root=Path(__file__).resolve().parents[4]
    records=json.loads((root/'Tools/AssetHygiene/SourceConsolidation/FieldWorks/FW-MATERIAL-R01/nas.json').read_bytes())['rows']
    if len(records)!=25:raise RuntimeError('Unexpected archive count')
    if output:
        output=output.absolute()
        if output.parent!=root/'Work' or not output.name.startswith('MaterialHistory-') or output.resolve()!=output:raise ValueError('Use Work/MaterialHistory-<new name>')
        output.mkdir(exist_ok=False)
    for r in records:
        source=Path(r['target'])
        data=source.read_bytes()
        if len(data)!=r['bytes'] or hashlib.sha256(data).hexdigest()!=r['sha256']:raise RuntimeError(source)
        if output:
            rel=Path(r['source']).relative_to(root/'SourceAssets/WorkbenchMaterialUnification20261108/Before')
            target=output/rel
            if '..' in rel.parts or target.resolve()!=target:raise ValueError(target)
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb')as stream:stream.write(data)
            if target.read_bytes()!=data:raise IOError(target)
    return len(records)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--output',type=Path)
    print(retrieve(ap.parse_args().output))
