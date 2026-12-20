"""Write only the four RSh foregrip UWeaponGripProfiles, retaining the other live UE rows."""
import unreal as u,hashlib,json,os,shutil,time
from pathlib import Path
T=Path(__file__).resolve().parent;P=T.parents[1]
prod=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'));art=prod/'SourceAssets/Weapons'/T.name
batch=prod/T.name/'R1';log=batch/'published.json'
def digest(file):
    with file.open('rb') as stream:
        h=hashlib.sha256()
        for b in iter(lambda:stream.read(2**20),b''):h.update(b)
        return h.hexdigest()
if Path(u.Paths.project_dir()).resolve()!=P.resolve():raise RuntimeError('Wrong project')
editor=u.get_editor_subsystem(u.UnrealEditorSubsystem)
if editor and editor.get_game_world():raise RuntimeError('PIE active: no writes')
data=json.loads((art/'authoring.json').read_text(encoding='utf8'))
prefix='Weapons/RSH12/Foregrips20261004/Profiles/'
state=json.loads(log.read_text(encoding='utf8')) if log.exists() else dict(saved={},runtime_tested=False)
def write():log.write_text(json.dumps(state,indent=2,ensure_ascii=False),encoding='utf8')
def store(src,dest):
    dest.parent.mkdir(exist_ok=True,parents=True)
    if not dest.exists():shutil.copy2(src,dest)
dirty={x.get_name() for x in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
assetqueue=[]
for family,source in data['families'].items():
    name='DA_RSH12_'+family
    key='/Game/'+prefix+name
    disk=P/'Content'/prefix/(name+'.uasset')
    curves=art/'Tracks'/(family+'.json')
    if digest(curves)!=source['track_sha']:raise RuntimeError('Motion changed '+name)
    if family in state['saved'] and state['saved'][family]['sha']==digest(disk) and state['saved'][family]['track_sha']==digest(curves):continue
    if key in dirty:raise RuntimeError('Existing unsaved package '+key)
    if source['package_sha']!=digest(disk):raise RuntimeError('Concurrent package change '+key)
    a=u.load_asset(key)
    if not a:raise RuntimeError('Profile unavailable '+key)
    if str(a.get_editor_property('family'))!=family:raise RuntimeError('Unexpected family '+key)
    store(disk,art/'Before'/prefix/disk.name)
    assetqueue.append((family,source,key,disk,curves,a))
def install(family,source,key,disk,curves,asset):
    patch=json.loads(curves.read_text(encoding='utf8'))
    current=asset.get_editor_property('clips')
    # SetSharedClipsFromJson accepts only shared (non-retained) local deltas.
    # Recreate the payload from the live rows; avoid replacing anything with an older author copy.
    rows=[];matched=0
    for row in current:
        retained=row.get_editor_property('retained')
        if retained:raise RuntimeError('Retained clip requires a different import path '+key)
        base=row.get_editor_property('base').get_path_name()
        changed=base==patch['base']
        incoming={c['bone']:c for c in patch['tracks']} if changed else {}
        if changed:matched+=1
        tracks=[]
        for old in row.get_editor_property('tracks'):
            name=str(old.get_editor_property('bone'))
            if name in incoming:tracks.append(incoming.pop(name))
            else:tracks.append(dict(bone=name,times=list(old.get_editor_property('times')),values=list(old.get_editor_property('values'))))
        tracks.extend(incoming.values())
        rows.append(dict(base=base,duration=row.get_editor_property('duration'),tracks=tracks))
    if matched!=1:raise RuntimeError('Missing or ambiguous inspect '+key)
    if editor and editor.get_game_world():raise RuntimeError('PIE active; stop before replacing '+key)
    if digest(disk)!=source['package_sha']:raise RuntimeError('Package changed '+key)
    payload=json.dumps(dict(family=family,clips=rows),separators=(',',':'))
    if not asset.set_shared_clips_from_json(payload):raise RuntimeError('Failed to set '+key)
    u.EditorAssetLibrary.set_metadata_tag(asset,'RSHInspectRelease','RSH12InspectRelease_20261219/R1 / fitted support release and return')
    if not u.EditorLoadingAndSavingUtils.save_packages([asset.get_outermost()],False):raise RuntimeError('Failed to save '+key)
    state['saved'][family]=dict(path=key,sha=digest(disk),before=source['package_sha'],track_sha=source['track_sha'],clip=patch['base'],changed_tracks=len(patch['tracks']),clips=len(rows))
    write();store(disk,art/'After'/prefix/disk.name)
    print('RSH_RELEASE_SAVED',family,len(rows),flush=True)
for args in assetqueue:install(*args)
state['complete']=len(state['saved'])==len(data['families']);write()
print('RSH_RELEASE_COMPLETE',len(state['saved']),flush=True)
