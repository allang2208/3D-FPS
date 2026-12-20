"""Publish the completed UE import. Use on closed project only; keep reversible backups."""
from pathlib import Path
import hashlib,json,sys,os,shutil,time
root=Path(__file__).resolve().parents[3]
store=(root/'Content').resolve().parent
batch='HillsRiverHarvest_20261220'
art=store/'ArtProduction'
run=art/'HillsForestPath'/batch
ore=art/'SourceAssets'/'Production'/'OreVeinUpgrade20261204'
info=art/'OreVeinUpgrade20261204'
def read(f):return json.loads(f.read_text(encoding='utf-8-sig'))
def write(f,data):f.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def guard(f):
    if f.resolve()!=f.absolute() or not f.resolve().is_relative_to(store) or (f.exists() and (not f.is_file() or f.stat().st_nlink!=1)):
        raise RuntimeError('Not an isolated file '+str(f))
def publish():
    if '--editor-closed' not in sys.argv or not (root/'FPSGAME.uproject').exists():raise RuntimeError('Use closed project workflow')
    if (run/'published.json').exists():raise RuntimeError("Already published")
    imported=read(run/'imported.json')
    previous=read(run/'baseline.json')
    names={f'SM_LS_Rock_0{n}A_Stone' for n in range(4)}
    data={e['name']:e for e in read(ore/batch/'variants.json')}
    incoming={e['path']:e for e in imported['meshes']}
    if set(data)!=names or len(incoming)!=4 or len(previous)!=5:raise ValueError("Unexpected package selection")
    old_index=info/'import_receipt.json'
    old_manifest=ore/'manifest.json'
    original={f:sha(f) for f in [old_index,old_manifest]}
    index=read(old_index)
    manifest=read(old_manifest)
    if index['stone_batch']!='GraniteSetABC_20261219':raise RuntimeError('Other stone update in progress')
    index.update(stone_batch=batch,stone_sources={v['shape']:batch for v in data.values()})
    index['meshes']=[incoming.get(x['path'],x) for x in index['meshes']]
    manifest['variants']=[data.get(x['name'],x) for x in manifest['variants']]
    switch=run/'Switch'
    switch.mkdir(exist_ok=True)
    write(switch/old_index.name,index)
    write(switch/old_manifest.name,manifest)
    plan=[]
    def add(target,source,prior):
        backup=run/'Before'/target.relative_to(store)
        for f in (target,source,backup):guard(f)
        if sha(target)!=prior.lower():raise RuntimeError('Newer target '+str(target))
        if target.suffix=='.uasset':
            for ext in ('.ubulk','.uexp','.uptnl'):
                if target.with_suffix(ext).exists() or source.with_suffix(ext).exists():raise RuntimeError("Unexpected split package")
        backup.parent.mkdir(exist_ok=True,parents=True)
        if not backup.exists():shutil.copy2(target,backup)
        if sha(backup)!=prior.lower():raise RuntimeError('Backup differs')
        plan.append(dict(target=str(target),source=str(source),backup=str(backup),before=prior.lower(),after=sha(source),bytes=source.stat().st_size))
    for f in previous:
        key=Path(f['path'])
        obj='/Game/'+key.with_suffix('').as_posix()+'.'+key.stem
        if obj not in incoming and obj!=imported['cobble']:raise RuntimeError('Unexpected package '+obj)
        add(store/'Content'/key,run/'Host'/'Content'/key,f['sha'])
    for f,d in original.items():add(f,switch/f.name,d)
    write(run/'pending.json',plan)
    done=[]
    def replace(source,dest,d):
        part=switch/(dest.name+'.publish')
        shutil.copy2(source,part)
        if sha(part)!=d:raise RuntimeError('Staging mismatch')
        os.replace(part,dest)
    try:
        for entry in plan:
            dest=Path(entry['target'])
            if sha(dest)!=entry['before']:raise RuntimeError('Concurrent edit detected')
            replace(entry['source'],dest,entry['after'])
            done.append(entry)
            if sha(dest)!=entry['after']:raise RuntimeError('Publish copy mismatch')
        write(run/'published.json',dict(time=time.strftime('%Y-%m-%dT%H:%M:%S%z'),changes=plan,restore='Preserve any later edits first, copy backups to their matching target path when assets are closed.'))
    except BaseException:
        for entry in reversed(done):
            dest=Path(entry['target'])
            if sha(dest)==entry['after']:replace(entry['backup'],dest,entry['before'])
        raise
    print('RIVERHARVEST published',len(previous),'packages')
if __name__=='__main__':publish()
