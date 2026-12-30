"""First publication of the two Pulse-18 sounds. Never replace the original G18 bank."""
from pathlib import Path
import json, os, sys
here=Path(__file__).resolve().parent
tools=here.parents[2]
sys.path.insert(0,str(tools/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
sys.path.insert(0,str(tools/'AudioPipeline'))
import import_audio_ue as pipeline
import unreal as ue

root=Path(os.getenv('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'/here.parent.name/here.name
ticket=os.environ['FPSGAME_QUEUE_BATCH']
plan=root/'import_spec.json'
receipt=root/('audio-'+ticket+'.json')
spec=json.loads(plan.read_text(encoding='utf8'))
pack='/Game/Weapons/G18/Pulse18_20261229/Audio'
keys={kind+'_'+side for kind in ('Seismic','Abyss') for side in ('Owner','World')}
allowed={'SW_P18_'+k for k in keys}|{'CON_P18_'+k for k in keys}|{'ATT_P18_Burst'}
jobs=spec['sounds']+list(spec['attenuations'].values())+list(spec['concurrencies'].values())
if len(jobs)!=len(allowed) or {job.get('asset_name',job.get('name')) for job in jobs}!=allowed:
    raise RuntimeError('Unexpected Pulse audio bank')
for job in jobs:
    key=job.get('asset_name',job.get('name'))
    if job['destination_path']!=pack or ue.EditorAssetLibrary.does_asset_exist(pack+'/'+key):
        raise RuntimeError('Outside new bank or existing package: '+key)
    if 'wav_path' in job:
        path=Path(job['wav_path'])
        if not path.is_file() or path.resolve()!=(root/'Masters'/(key+'.wav')).resolve():
            raise RuntimeError('Missing or mismatched master for '+key)
os.environ['FPSGAME_AUDIO_IMPORT_SPEC']=str(plan)
os.environ['FPSGAME_AUDIO_IMPORT_RECEIPT']=str(receipt)
pipeline.run_import()
