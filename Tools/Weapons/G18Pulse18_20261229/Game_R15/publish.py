"""Publish only the R15 marker-hand profiles. The base reference is the authored source, not a clip to play on a foreign skeleton."""
from pathlib import Path
import os,sys,json,shutil
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[2]/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
E=u.EditorAssetLibrary
AT=u.AssetToolsHelpers.get_asset_tools()
content=here.parents[3]/'Content'
art=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'/here.parent.name/here.name
base='/Game/Weapons/G18/Pulse18_20261229/ManualFeed_R15'
if not E.does_directory_exist(base):E.make_directory(base)
ticket=os.environ['FPSGAME_QUEUE_BATCH']
receipt=art/('published_'+ticket+'.json')
saved={}
# A prior incremental batch can contain only the last two revised hands.
# Use the complete fixed family list when explicitly rebuilding the full set.
inputs=(['DA_MarkerFeed_'+name+'.json' for name in
    ('Pulse','G18','N9','Viper','DE50','DW715','RSh12','RSh12Grip','RSh12Prism')]
    if os.getenv('P18_REBUILD_ALL_PROFILES')=='1'
    else json.loads((art/'batch.json').read_text(encoding='utf8')))
for filename in inputs:
    source=art/'Motion'/filename
    k=source.stem
    if not k.startswith('DA_MarkerFeed_') or source.parent!=art/'Motion':raise ValueError(filename)
    data=source.read_text(encoding='utf8')
    patch=json.loads(data)
    path=base+'/'+k
    if E.does_asset_exist(path):
        profile=u.load_asset(path)
        if str(profile.get_editor_property('family'))!=patch['family']:raise RuntimeError('Conflicting family '+path)
        prior=art/'BeforeRevision'/ticket
        prior.mkdir(exist_ok=True,parents=True)
        shutil.copy2(content/(path[6:]+'.uasset'),prior/(k+'.uasset'))
    else:
        factory=u.DataAssetFactory()
        factory.set_editor_property('data_asset_class',u.WeaponGripProfile)
        profile=AT.create_asset(k,base,u.WeaponGripProfile,factory)
    if not profile or not profile.set_shared_clips_from_json(data):raise RuntimeError('Profile '+k)
    if not E.save_loaded_asset(profile,False):raise RuntimeError('Write '+k)
    saved[path]=[len(row['tracks']) for row in patch['clips']]
    receipt.write_text(json.dumps(saved,indent=2),encoding='utf8')
    u.log('MARKER_MOTION '+path)
