"""Apply the Finish13 top cover profile to one existing S12K instance."""
from pathlib import Path
import datetime,hashlib,json,os,shutil
import unreal as u

def read(path):
    return json.loads(path.read_text('utf-8-sig'))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def apply():
    tools=Path(__file__).resolve().parent
    base=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/tools.parent.name
    batch=base/tools.name
    root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
    private=(root==(batch/'Native').resolve())
    if not private and root!=tools.parents[2]:
        raise RuntimeError('Incorrect host')
    cfg=read(tools/'cover.json')
    previous=read(base/cfg['base']/'published.json')['packages']
    slot=cfg['instance']
    rel=slot[6:]+'.uasset'
    if not private:
        if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor() or u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():
            print('S12K_HOLD_ACTIVE_PIE')
            return
        dirty={p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
        if dirty.intersection([slot,cfg['parent']]):raise RuntimeError('Preserving unsaved edits')
    for package in (slot,cfg['parent']):
        path=package[6:]+'.uasset'
        if sha(root/'Content'/path)!=previous[path]['after']:
            raise RuntimeError('S12K version changed '+package)
    before=batch/'Before'/rel
    before.parent.mkdir(exist_ok=True,parents=True)
    active=root/'Content'/rel
    if not before.exists():shutil.copy2(active,before)
    if sha(before)!=previous[rel]['after']:raise RuntimeError('Backup not identical to Finish12')
    mi=u.load_asset(slot)
    if not mi or mi.get_editor_property('parent').get_path_name().split('.')[0]!=cfg['parent']:
        raise RuntimeError('Unexpected material parent')
    lib=u.MaterialEditingLibrary
    mi.modify()
    for key,value in cfg['parameters'].items():
        if value!=cfg['before'][key]:
            lib.set_material_instance_scalar_parameter_value(mi,key,float(value))
    lib.update_material_instance(mi)
    # The editor setter's bool is not a reliable indicator of a persisted override.
    # Only save when all in-memory values agree with the requested recipe.
    for key,value in cfg['parameters'].items():
        current=lib.get_material_instance_scalar_parameter_value(mi,key)
        if abs(current-value)>.00001:raise RuntimeError(f'{key} expected {value}, got {current}')
        print('S12K_COVER_PARAM',key,current)
    lib.get_statistics(mi)
    if sha(active)!=previous[rel]['after']:raise RuntimeError('Concurrent cover edit')
    if not u.EditorAssetLibrary.save_loaded_asset(mi,False):raise RuntimeError(slot)
    saved=batch/('Staged' if private else 'Saved')/rel
    saved.parent.mkdir(exist_ok=True,parents=True)
    shutil.copy2(active,saved)
    digest=sha(saved)
    if digest!=sha(active) or digest==sha(before):raise RuntimeError('S12K instance save incomplete')
    receipt=dict(version=tools.name,host=str(root),time=datetime.datetime.now().astimezone().isoformat(),
        recipe=cfg,runtime_tested=False,packages={rel:dict(before=sha(before),after=digest)})
    (batch/('staged.json' if private else 'published.json')).write_text(json.dumps(receipt,indent=2),'utf8')
    print('S12K_COVER_SAVED',tools.name,slot)

apply()
