"""Switch the three repeated granite orientations to the selected ABC assets.
Use mcp_call_codex.ps1 -PythonScript while the editor is open, or --editor-closed.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
import uuid

def publish_granite():
    root=Path(__file__).resolve().parents[3]
    if not (root/'FPSGAME.uproject').is_file():raise RuntimeError('Not FPSGAME')
    store=(root/'Content').resolve().parent
    if (store/'Content')!=(root/'Content').resolve():raise RuntimeError('Invalid content root')
    try:
        import unreal as ue
    except ImportError:
        if '--editor-closed' not in sys.argv:raise RuntimeError('Use the editor bridge')
        ue=None
    if ue:
        if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()!=root:
            raise RuntimeError('Different project')
        if ue.get_editor_subsystem(ue.LevelEditorSubsystem).is_in_play_in_editor() or ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_game_world():
            raise RuntimeError('PIE_ACTIVE')
    batch='GraniteSetABC_20261219'
    prior='GraniteHarvest_20261219'
    family='OreVeinUpgrade20261204'
    info=store/'ArtProduction'/family
    run=info/batch
    source=store/'ArtProduction'/'SourceAssets'/'Production'/family
    author=source/batch
    archive=store/'trash'/family/batch
    rel=Path('WorldGeneration/TemperateHills/OreRocks')
    stage=run/'Host'/'Content'/rel
    dest=store/'Content'/rel
    def read(f):
        return json.loads(f.read_text(encoding='utf-8-sig'))
    def write(f,obj):
        f.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    def sha(f):
        return hashlib.sha256(f.read_bytes()).hexdigest()
    def guard(f):
        if not f.resolve().is_relative_to(store) or f.resolve()!=f.absolute():
            raise RuntimeError('Path outside store or junction '+str(f))
        if f.exists() and (not f.is_file() or f.stat().st_nlink!=1):raise RuntimeError('Shared path '+str(f))
    old=read(info/prior/'published.json')
    last={Path(row['replacement'] if row['action']=='retire' else row['path']):row['replacement_sha256'] for row in old['files']}
    imported=read(run/'imported.json')
    names={f'SM_LS_Rock_0{i}A_Stone':key for i,key in enumerate(['A_Slab','B_Fin','C_Erratic'],1)}
    variants={v['name']:v for v in read(author/'variants.json')}
    receipts={r['path'].split('.')[-1]:r for r in imported['meshes']}
    if set(receipts)!=set(names) or {k:v['variant'] for k,v in variants.items()}!=names:
        raise RuntimeError('Wrong batch or slot selection')
    if (run/'published.json').exists():raise RuntimeError('Already published')
    if sha(dest/'M_HillsGraniteMV.uasset')!=sha(stage/'M_HillsGraniteMV.uasset'):
        raise RuntimeError('Shared parent has changed')
    files=[f'Textures/T_HillsGraniteMV_{key}_{tag}.uasset' for key in names.values() for tag in ('BC','N','R')]
    files.extend('MI_OreHost_Stone_'+key+'.uasset' for key in names.values())
    files.extend(n+'.uasset' for n in names)
    packages={f:'/Game/'+(rel/f).with_suffix('').as_posix() for f in files}
    loaded=[]
    if ue:
        api=ue.EditorLoadingAndSavingUtils
        dirty={pkg.get_path_name() for pkg in api.get_dirty_content_packages()}
        if dirty.intersection(packages.values()):raise RuntimeError('DIRTY_TARGET_STONE')
        loaded=[v for v in packages.values() if ue.find_package(v)]
        if any(v.split('/')[-1] not in names for v in loaded):
            raise RuntimeError('New material or texture package already in use')
        if loaded:api.fully_load_packages([ue.find_package(v) for v in loaded])
    def refresh():
        if not ue:return
        registry=ue.AssetRegistryHelpers.get_asset_registry()
        registry.scan_modified_asset_files([str(root/'Content'/rel/f) for f in files])
        todo=[ue.find_package(v) for v in loaded if ue.find_package(v)]
        if todo:
            ok,reason=api.reload_packages(todo,ue.ReloadPackagesInteractionMode.ASSUME_NEGATIVE)
            if not ok:raise RuntimeError('Cannot reload stone packages '+str(reason))

    manifest=source/'manifest.json'
    index=info/'import_receipt.json'
    anchors={f:sha(f) for f in (manifest,index)}
    meta=read(manifest)
    data=read(index)
    if data.get('stone_batch')!=prior:raise RuntimeError('Unexpected release in current index')
    if not all(key in {r['name'] for r in meta['variants']} for key in names):raise RuntimeError('Missing source slots')
    meta['variants']=[variants.get(x['name'],x) for x in meta['variants']]
    data['meshes']=[receipts.get(x['path'].split('.')[-1],x) for x in data['meshes']]
    data['stone_batch']=batch
    data['stone_sources']={'00A':prior,'01A':batch,'02A':batch,'03A':batch}
    for field,values in [('textures',imported['textures']),('host_mis',imported['instances'].values())]:
        data[field]=list(dict.fromkeys(data[field]+list(values)))
    work=run/'Switch'
    work.mkdir(exist_ok=True)
    write(work/manifest.name,meta)
    write(work/index.name,data)
    entries=[]
    def add(active,replacement,kind):
        guard(active);guard(replacement)
        if not replacement.is_file():raise FileNotFoundError(str(replacement))
        old_hash=(anchors if kind=='metadata' else last).get(active)
        if kind=='create':
            if active.exists():raise FileExistsError(active)
        elif not old_hash or sha(active)!=old_hash:raise RuntimeError('Unknown asset revision '+str(active))
        trash=archive/active.relative_to(store)
        guard(trash)
        if trash.exists() and sha(trash)!=old_hash:raise RuntimeError('Conflicting prior backup '+str(trash))
        entries.append(dict(path=str(active),prior_sha256=old_hash,prior_bytes=active.stat().st_size if old_hash else 0,
            archive=str(trash) if old_hash else None,action=kind,replacement=str(replacement),
            replacement_sha256=sha(replacement),replacement_bytes=replacement.stat().st_size))
    for f in files:
        for suffix in ('.ubulk','.uexp','.uptnl'):
            if (dest/f).with_suffix(suffix).exists() or (stage/f).with_suffix(suffix).exists():
                raise RuntimeError('Sidecar file requires separate publication '+f)
        add(dest/f,stage/f,'replace' if Path(f).stem in names else 'create')
    for key in names:add(source/prior/'FBX'/(key+'.fbx'),author/'FBX'/(key+'.fbx'),'retire')
    for path in anchors:add(path,work/path.name,'metadata')
    record=dict(batch=batch,prior=prior,slots=names,protected='00A, shared master, base instance, metal ores and map',
                files=entries,reloaded=loaded,mode='bridge' if ue else 'closed',reason='Replace three repeated orientations',
                restore='Preserve newer edits. Restore archives to path by prior_sha256. Quarantine new dependencies only after removing all uses.')
    write(run/'planned.json',record)
    nonce=uuid.uuid4().hex
    pending=work/nonce
    pending.mkdir()
    for i,e in enumerate(entries):
        active=Path(e['path'])
        if e['archive']:
            target=Path(e['archive'])
            target.parent.mkdir(exist_ok=True,parents=True)
            if not target.exists():shutil.copy2(active,target)
            if sha(target)!=e['prior_sha256']:raise RuntimeError('Backup changed '+str(active))
        if e['action']!='retire':
            copy=pending/str(i)
            shutil.copy2(e['replacement'],copy)
            if sha(copy)!=e['replacement_sha256']:raise RuntimeError('Staged copy incomplete')
    done=[]
    try:
        for i,e in enumerate(entries):
            path=Path(e['path'])
            guard(path)
            if (sha(path) if path.exists() else None)!=e['prior_sha256']:raise RuntimeError('Concurrent edit '+str(path))
            if e['action']=='retire':
                os.replace(path,e['archive'])
            elif e['action']=='create':
                (pending/str(i)).rename(path)
            else:
                os.replace(pending/str(i),path)
            done.append(e)
            if e['action']!='retire' and sha(path)!=e['replacement_sha256']:raise RuntimeError('Publish failed '+str(path))
        refresh()
        record['time']=time.strftime('%Y-%m-%dT%H:%M:%S%z')
        record['retired_bytes']=sum(e['prior_bytes'] for e in entries if e['action'] in ('replace','retire'))
        write(run/'published.json',record)
    except BaseException:
        for i,e in reversed(list(enumerate(done))):
            path=Path(e['path'])
            if path.exists():
                if sha(path)!=e['replacement_sha256']:raise RuntimeError('Concurrent edit during rollback '+str(path))
                path.rename(pending/('reverted_'+str(i)))
            if e['archive']:shutil.copy2(e['archive'],path)
        if done:refresh()
        raise
    print('GRANITE_ABC_PUBLISHED',len(files),'packages, reloaded',len(loaded),'retired bytes',record['retired_bytes'])
publish_granite()
