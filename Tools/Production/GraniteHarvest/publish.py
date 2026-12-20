"""Publish only the four mapped plain stone slots from a completed isolated import.
All replaced bytes move to a reversible, batch-specific quarantine on the same volume.
"""
from pathlib import Path
import sys, os, hashlib, json, shutil, time
def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))
def write(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def safe(path,base):
    if not path.resolve().is_relative_to(base.resolve()) or path.resolve()!=path.absolute():
        raise RuntimeError(f"Unexpected junction or scope: {path}")
    if path.exists() and (not path.is_file() or path.stat().st_nlink!=1):
        raise RuntimeError(f"Unexpected file type or links: {path}")
def publish(project,store,batch):
    if not (project/'FPSGAME.uproject').is_file() or (project/'Content').resolve()!=(store/'Content').resolve():
        raise ValueError("Project Content does not match configured production store")
    if not batch.startswith('GraniteHarvest_') or not batch.replace('_','').isalnum():raise ValueError(batch)
    art=store/'ArtProduction'
    ore=art/'SourceAssets'/'Production'/'OreVeinUpgrade20261204'
    info=art/'OreVeinUpgrade20261204'
    run=info/batch
    trash=store/'trash'/info.name/batch
    if trash.exists() or (run/'published.json').exists():raise FileExistsError('Already published or reserved: '+batch)
    host=run/'Host'
    src=ore/batch
    rec=read(run/'imported.json')
    rel=Path('WorldGeneration/TemperateHills/OreRocks')
    names=[f'SM_LS_Rock_0{i}A_Stone' for i in range(4)]
    variants={e["name"]:e for e in read(src/'variants.json')}
    incoming={e['path'].split('.')[-1]:e for e in rec['meshes']}
    if set(variants)!=set(names) or set(incoming)!=set(names):raise ValueError('Batch must contain all four plain stones')
    target=store/'Content'/rel
    manifest=read(ore/'manifest.json')
    receipt=read(info/'import_receipt.json')
    original={v['name']:v for v in manifest['variants']}
    if any(original[n]['mineral']!='Stone' for n in names):raise ValueError('Wrong prior generation')
    manifest['variants']=[variants.get(v['name'],v) for v in manifest['variants']]
    ceiling={v['path']:v for v in receipt['meshes']}
    for v in incoming.values():ceiling[v['path']]=v
    receipt['meshes']=list(ceiling.values())
    receipt['stone_batch']=batch
    for k,vs in [('textures',rec['textures']),('master_materials',[rec['master']]),('host_mis',[rec['instance']])]:
        receipt[k]=list(dict.fromkeys(receipt[k]+vs))
    switch=run/'Switch'
    switch.mkdir(exist_ok=False)
    write(switch/'manifest.json',manifest)
    write(switch/'import_receipt.json',receipt)
    plan=[]
    def add(active,new=None,retired=False,new_file=False,successor=None):
        safe(active,store)
        if active.exists()==new_file:raise RuntimeError('Unexpected prior asset state '+str(active))
        if new:safe(new,run)
        if retired:safe(successor,src)
        if new and not new.is_file():raise FileNotFoundError(new)
        previous=trash/active.relative_to(store)
        safe(previous,store)
        if previous.exists():raise FileExistsError(previous)
        if active.exists() and active.suffix in ('.uasset','.fbx') and active.stat().st_mtime> (run/'imported.json').stat().st_mtime:
            raise RuntimeError('Newer edit in active project '+str(active))
        item=dict(path=str(active),prior_bytes=active.stat().st_size if active.exists() else 0,
                  prior_sha256=sha(active) if active.exists() else None,
                  archive=str(previous) if active.exists() else None,
                  replacement=str(new or successor),replacement_sha256=sha(new or successor),
                  replacement_bytes=(new or successor).stat().st_size,
                  action='retire' if retired else ('create' if new_file else 'replace'),
                  reason='GraniteHarvest / obsolete plain stone' if active.suffix!='.json' else 'Preserve previous mixed ore index')
        plan.append(item)
    for file in ['Textures/T_HillsGraniteMV_BC.uasset','Textures/T_HillsGraniteMV_N.uasset','Textures/T_HillsGraniteMV_R.uasset','M_HillsGraniteMV.uasset','MI_OreHost_Stone.uasset',*(n+'.uasset' for n in names)]:
        add(target/file,host/'Content'/rel/file,new_file='HillsGraniteMV' in file)
    for n in names:
        add(ore/'FBX'/(n+'.fbx'),retired=True,successor=src/'FBX'/(n+'.fbx'))
    add(ore/'manifest.json',switch/'manifest.json')
    add(info/'import_receipt.json',switch/'import_receipt.json')
    # Reserve the exact immutable batch before touching any live paths.
    trash.mkdir(parents=True,exist_ok=False)
    record=dict(batch=batch,job=variants[names[0]]['source_job'],trash=str(trash),files=plan,
        restore="After closing affected assets, preserve the current files and restore archive -> path where prior_sha256 exists. Move newly created packages aside only if still unreferenced. Restore both V2 tools from LegacyRecipe for a full authoring rollback.")
    write(run/'planned.json',record)
    for i,item in enumerate(plan):
        if item['action']=='retire':continue
        copy=switch/(str(i)+'.ready')
        shutil.copy2(item['replacement'],copy)
        if sha(copy)!=item['replacement_sha256']:raise IOError(copy)
    journal=[]
    try:
        for i,item in enumerate(plan):
            dest=Path(item['path'])
            if item['archive']:
                if sha(dest)!=item['prior_sha256'] or dest.stat().st_nlink!=1:raise RuntimeError('Asset changed: '+str(dest))
                old=Path(item['archive'])
                old.parent.mkdir(exist_ok=True,parents=True)
                dest.rename(old)
            elif dest.exists():raise FileExistsError(dest)
            journal.append(item)
            if item['action']!='retire':
                (switch/(str(i)+'.ready')).rename(dest)
                if sha(dest)!=item['replacement_sha256']:raise IOError(dest)
        record['retired_bytes']=sum(v['prior_bytes'] for v in plan if v['archive'] and not v['path'].endswith('.json'))
        record['time']=time.strftime('%Y-%m-%dT%H:%M:%S%z')
        write(run/'published.json',record)
    except BaseException:
        for i,item in reversed(list(enumerate(journal))):
            dest=Path(item['path'])
            if dest.exists():
                if sha(dest)!=item['replacement_sha256']:raise RuntimeError('Conflicting edits at '+str(dest))
                dest.rename(switch/('recovered_'+str(i)))
            if item['archive']:Path(item['archive']).rename(dest)
        raise
    print('Published',len(names),'stones. Retired bytes',record['retired_bytes'],'plus prior manifests. Receipt',run/'published.json')
if __name__=='__main__':
    publish(Path(sys.argv[1]).absolute(),Path(sys.argv[2]).absolute(),sys.argv[3])
