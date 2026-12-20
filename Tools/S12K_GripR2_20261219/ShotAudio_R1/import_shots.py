"""Import just the approved Saiga 12K paired one-shots. No shared shotgun package is edited."""
import unreal as u
from pathlib import Path
import os,json,hashlib
T=Path(__file__).resolve().parent
ROOT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
base=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
B=base/T.parent.name/T.name
SOURCE=base/'SourceAssets/Weapons'/T.parent.name/T.name
if ROOT!=(B/'Native').resolve():raise RuntimeError('Use the isolated S12K host')
W=T.parents[2]/'Work'/T.parent.name/T.name
data=json.loads((SOURCE/'master.json').read_text('utf8'))
folder='/Game/Weapons/Saiga12K/Shots_R1'
if data['folder']!=folder:raise RuntimeError('Unexpected package root')
lib=u.EditorAssetLibrary
key='Saiga12K_Shots_R1'
tasks=[]
for s in data['waves']:
    path=folder+'/'+s['asset']
    if s['ue_path']!=path:raise RuntimeError('Unexpected package path')
    if lib.does_asset_exist(path):
        if lib.get_metadata_tag(u.load_asset(path),key)!=s['master_sha256']:raise RuntimeError('Existing unrelated asset '+path)
        continue
    source=SOURCE/'FinalMasters'/(s['asset']+'.wav')
    if hashlib.sha256(source.read_bytes()).hexdigest()!=s['master_sha256']:raise RuntimeError('Master mismatch')
    task=u.AssetImportTask()
    task.filename=str(SOURCE/'FinalMasters'/(s['asset']+'.wav'))
    task.destination_path=folder
    task.destination_name=s['asset']
    task.automated=True
    task.replace_existing=False
    task.replace_existing_settings=False
    task.save=False
    tasks.append(task)
if tasks:u.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
records=[]
for s in data['waves']:
    wave=u.load_asset(s['ue_path'])
    if not isinstance(wave,u.SoundWave):raise RuntimeError('Import failed '+s['asset'])
    if lib.get_metadata_tag(wave,key)!=s['master_sha256']:
        wave.set_editor_property('looping',False)
        wave.set_editor_property('loading_behavior',u.SoundWaveLoadingBehavior.FORCE_INLINE)
        wave.set_sound_asset_compression_type(u.SoundAssetCompressionType.PCM)
        lib.set_metadata_tag(wave,key,s['master_sha256'])
        lib.set_metadata_tag(wave,'SourceCandidate','S12K ShotAudio R1 / '+s['source'])
        if not lib.save_loaded_asset(wave,False):raise RuntimeError('Save failed '+s['ue_path'])
    disk=ROOT/'Content'/(s['ue_path'][6:]+'.uasset')
    records.append(dict(asset=s['ue_path'],seconds=round(float(wave.get_editor_property('duration')),5),
                        package_sha256=hashlib.sha256(disk.read_bytes()).hexdigest()))
(W/'saved.json').write_text(json.dumps(records,indent=2),'utf8')
u.log('S12K_SHOTS_SAVED '+str(len(records)))
