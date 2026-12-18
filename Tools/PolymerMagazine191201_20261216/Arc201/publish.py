"""Publish only the two 201 display meshes. Main editor entry runs under mcp_call_codex."""
from pathlib import Path
import hashlib,json,os,shutil,sys,uuid
t=Path(__file__).resolve().parents[1]
root=t.parents[1]
task=t.name
prod=Path('F:/FPSGAMEData/ArtProduction')/task
batch=prod/'Arc201_20261217'
stage=batch/'Author/Content'
work=root/'Work'/task/batch.name
target=root/'Content'
release=batch/'Import'
directory=Path('Weapons')/task
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def replace(src,dst):
    temp=dst.with_name(dst.name+'.'+uuid.uuid4().hex+'.ratio-pending')
    shutil.copyfile(src,temp)
    os.replace(temp,dst)
def publish(editor=False):
    base=json.loads((prod/'Surface201R2_20261217/Import/published.json').read_bytes())['paths']
    art=json.loads((batch/'authoring.json').read_bytes())
    release.mkdir(exist_ok=True)
    before=batch/'Before'
    before.mkdir(exist_ok=True)
    changes={};paths={};previous={};meshes=[]
    for family in ('201',):
        for style in ('Standard','Long'):
            name='SM_Polymer_'+family+'_'+style
            report=json.loads((work/(name+'.json')).read_bytes())
            key=directory/(name+'.uasset')
            pkg='/Game/'+(directory/name).as_posix()
            if report['asset']!=pkg+'.'+name:raise RuntimeError('Wrong staged package: '+name)
            meshes.append(dict(**report,capacity=art[name]['capacity'],cutoffs=art[name]['thresholds']))
            paths[key.as_posix()]=new=digest(stage/key)
            previous[key.as_posix()]=old=base[key.as_posix()]
            actual=digest(target/key)
            if actual==new:continue
            if actual!=old:raise RuntimeError('Another version is present: '+name)
            for ext in ('.ubulk','.uexp','.uptnl'):
                if (stage/key.with_suffix(ext)).exists() or (target/key.with_suffix(ext)).exists():
                    raise RuntimeError('Unexpected split package: '+name)
            changes[key]=pkg
    loaded={}
    if editor:
        import unreal as ue
        if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()!=root:
            raise RuntimeError('Unexpected project')
        if ue.get_editor_subsystem(ue.LevelEditorSubsystem).is_in_play_in_editor():
            raise RuntimeError('PIE_ACTIVE')
        api=ue.EditorLoadingAndSavingUtils
        dirty={p.get_path_name() for p in api.get_dirty_content_packages()}
        if dirty.intersection(changes.values()):raise RuntimeError('Unsaved target meshes')
        loaded={k:ue.find_package(v) for k,v in changes.items() if ue.find_package(v)}
        if loaded:api.fully_load_packages(list(loaded.values()))
        def refresh(keys):
            packages=[ue.find_package(changes[k]) for k in keys if k in loaded]
            packages=[p for p in packages if p]
            if packages:
                ok,detail=api.reload_packages(packages,ue.ReloadPackagesInteractionMode.ASSUME_NEGATIVE)
                if not ok:raise RuntimeError(str(detail))
            files=[str(target/k) for k in keys]
            if files:ue.AssetRegistryHelpers.get_asset_registry().scan_modified_asset_files(files)
    for k in changes:
        backup=before/k.name
        if not backup.exists():shutil.copy2(target/k,backup)
        if digest(backup)!=previous[k.as_posix()]:raise RuntimeError('Previous copy changed: '+str(k))
    done=[]
    try:
        for k in changes:
            if digest(target/k)!=previous[k.as_posix()]:raise RuntimeError('Concurrent edit: '+str(k))
            replace(stage/k,target/k)
            done.append(k)
        if editor:refresh(done)
    except Exception:
        for k in reversed(done):
            if digest(target/k)==paths[k.as_posix()]:replace(before/k.name,target/k)
        if editor:refresh(done)
        raise
    for f in ('art.log','package.log','author.log'):shutil.copyfile(work/f,release/f)
    receipt=dict(meshes=meshes,paths=paths,previous=previous,mode='bridge' if editor else 'closed',reloaded=[changes[k] for k in loaded])
    (release/'published.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False),encoding='utf-8')
    print('RATIO_PUBLISHED',len(done),'meshes',len(loaded),'loaded packages',flush=True)
if __name__=='__main__':
    if '--editor-closed' not in sys.argv:raise RuntimeError('Use the existing editor bridge or the closed-project publisher')
    publish()
