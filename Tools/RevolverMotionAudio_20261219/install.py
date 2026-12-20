"""Write new family package names in a separate studio. Existing dependency packages are never saved."""
from pathlib import Path
import json,unreal as u,hashlib,os
here=Path(__file__).resolve().parent
proj=here.parents[1];job=proj/'Work'/here.name
art=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/'SourceAssets/Weapons'/here.name
src=art/'Audio'
target='/Game/Weapons/DanWesson715/BasiliskAudioR3'
E=u.EditorAssetLibrary;L=u.MaterialEditingLibrary
A=u.AssetToolsHelpers.get_asset_tools()
receipt=job/'ue_import.json'
state=json.loads(receipt.read_text(encoding='utf8')) if receipt.exists() else dict(saved={},profiles={},clips={},curves=[])
def record():
    receipt.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf8')
def load(path):
    a=u.load_asset(path)
    if not a:raise RuntimeError('Missing '+str(path))
    return a
def save(obj,marker='1'):
    if not u.EditorLoadingAndSavingUtils.save_packages([obj.get_outermost()],False):raise RuntimeError(obj.get_path_name())
    state['saved'][obj.get_path_name().split('.')[0]]=marker
    record()
def existing(path,version='1'):
    return state['saved'].get(path)==version and E.does_asset_exist(path)
def import_file(path,folder,name,options=None):
    task=u.AssetImportTask();task.filename=str(path);task.destination_path=folder;task.destination_name=name
    task.automated=True;task.replace_existing=True;task.replace_existing_settings=True;task.save=False
    if options:task.options=options;task.factory=u.FbxFactory()
    A.import_asset_tasks([task])
    obj=load(folder+'/'+name)
    return obj

for f in sorted(src.glob('S_Revolver_*.wav')):
    sig=hashlib.sha256(f.read_bytes()).hexdigest()
    if existing(target+'/'+f.stem,sig):continue
    wav=import_file(f,target,f.stem)
    wav.set_editor_property('looping',False)
    wav.set_editor_property('compression_quality',100)
    wav.set_editor_property('loading_behavior',u.SoundWaveLoadingBehavior.FORCE_INLINE)
    save(wav,sig)
    print('REVOLVER_SAVED',wav.get_name(),flush=True)
state['complete']=True;record()
