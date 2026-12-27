"""Record exact source and package locations, plus the receipts necessary for per-field repair."""
from start27 import *
def archive():
    selected=read(stage/'saved_assets.json')
    records=[]
    box=sources/('ReleaseFinal'if (stage/'Round1/published.json').exists()else 'Release')
    box.mkdir(parents=True,exist_ok=True)
    def preserve(a,b):
        b.parent.mkdir(parents=True,exist_ok=True)
        if not b.exists():shutil.copyfile(a,b)
        assert sha(a)==sha(b),str(b)
        return dict(file=str(b),sha256=sha(b))
    for r in selected.values():
        patch=Path(r['file'])
        row=dict(id=r['id'],source=r['source'],source_package=str(disk(r['source']).resolve()),source_digest=r['sha256'],package=r['dest'],saved=r['saved'],installed=str(disk(r['dest']).resolve()),patch=str(patch.resolve()),signature=r['patch'])
        if not (sha(disk(r['source']))==r['sha256'] and sha(disk(r['dest']))==r['saved'] and sha(patch)==r['patch']):raise ValueError(r['id'])
        if r.get('weights'):
            skin=Path(str(patch)+'.skin')
            assert sha(skin)==r['weights']
            row.update(skin=str(skin.resolve()),weight_signature=r['weights'])
        if r['kind']=='Robe':
            row['cloth_source']=preserve(temporary/(r['id']+'.source'),box/(r['id']+'.source'))
            row['cloth_result']=preserve(temporary/r['version']/(r['id']+'.reload'),box/(r['id']+'.reload'))
        records.append(row)
    manifests={}
    for f in ['Before/reference.json','proposed.json','applied.json','saved_assets.json','inventory.json','published.json','BackpackFit/affected.json','schedule.json']:
        manifests[f]=preserve(stage/f,box/f)
    save(box/'packages.json',records)
    save(stage/'recovery.json',dict(sources=str(sources.resolve()),review=str(deliver.resolve()),previous=str((ac/'After').resolve()),receipts=manifests,entries=records))
    print('CARRY_PRESERVED',len(records),len(manifests))
if __name__=='__main__':archive()
