"""Author only the new ASH-12 Oden report waves, preserving the R1 action package."""
import unreal as u
from pathlib import Path
import os,json,hashlib
ROOT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
W=ROOT/'Work/ASH12_Oden_Game_20261218/ShotAudio'
SOURCE=Path(os.environ.get('FPS_WEAPON_ART','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/'ASH12_Oden_20261218/Shots_R1'
data=json.loads((SOURCE/'master.json').read_text('utf8'))
folder='/Game/Weapons/ASH12/Oden_R1/Shots'
if data['folder']!=folder:raise RuntimeError('Unexpected package root')
lib=u.EditorAssetLibrary
key='ASH12_Oden_Shots_R1'
tasks=[]
for s in data['waves']:
    path=folder+'/'+s['asset']
    if s['ue_path']!=path:raise RuntimeError('Unexpected package path')
    if lib.does_asset_exist(path):
        if lib.get_metadata_tag(u.load_asset(path),key)!=s['master_sha256']:raise RuntimeError('Existing unrelated asset '+path)
        continue
    task=u.AssetImportTask()
    task.filename=str(SOURCE/'Waves'/(s['asset']+'.wav'))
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
        lib.set_metadata_tag(wave,'OdenSource','2528829149 / '+s['source'])
        if not lib.save_loaded_asset(wave,False):raise RuntimeError('Save failed '+s['ue_path'])
    disk=ROOT/'Content'/(s['ue_path'][6:]+'.uasset')
    records.append(dict(asset=s['ue_path'],seconds=round(float(wave.get_editor_property('duration')),5),
                        package_sha256=hashlib.sha256(disk.read_bytes()).hexdigest()))
(W/'saved.json').write_text(json.dumps(records,indent=2),'utf8')
u.log('ODEN_SHOTS_SAVED '+str(len(records)))
