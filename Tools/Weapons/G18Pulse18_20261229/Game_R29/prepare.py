"""Prepare the approved R28 E/F takes. Keep the stereo audition timing on both routes."""
import json, os, sys
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[2]/'AudioPipeline'))
from master_audio import run_batch

root=Path(os.getenv('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'/here.parent.name/here.name
root.mkdir(parents=True,exist_ok=True)
pack='/Game/Weapons/G18/Pulse18_20261229/Audio'
selected={'Seismic':'E_Seismic','Abyss':'F_Abyss'}
jobs=[]
spec=dict(sounds=[],concurrencies={},attenuations={'blast':dict(destination_path=pack,
    name='ATT_P18_Burst',inner_radius=150.,falloff_distance=3000.,attenuate=True,spatialize=True)})
for role,take in selected.items():
    for route in ('Owner','World'):
        local=route=='Owner'
        key=role+'_'+route
        name='SW_P18_'+key
        spec['concurrencies'][key]=dict(name='CON_P18_'+key,destination_path=pack,max_count=2 if local else 4,
            limit_to_owner=False,resolution_rule='STOP_OLDEST' if local else 'STOP_FARTHEST_THEN_OLDEST')
        # R28 has a finished sub-bass contour and edge fades. Preserve them
        # on the owner path. Filter the mono fold-down for the world mix.
        dsp=dict(trim_head=False,trim_tail=False,highpass_hz=0. if local else 45.)
        jobs.append(dict(name=name,input='../Game_R28/Candidates/'+take+'.wav',output='Masters/'+name+'.wav',
            preset='sfx_oneshot' if local else 'sfx_spatial',dsp=dsp))
        spec['sounds'].append(dict(destination_path=pack,asset_name=name,wav_path=str(root/'Masters'/(name+'.wav')),
            loading_behavior='FORCE_INLINE',compression_type='PCM',looping=False,pitch=1.0,
            attenuation=None if local else 'blast',concurrency=key,
            sound_class_from='/Game/Weapons/G18/X13Actions_20261218/S_G18_X13_SupADS01',
            source_provenance='P18 R28 / '+take+' / '+route+' / Sound + project mix'))
def write(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf8')
plan=root/'master_spec.json'
write(plan,dict(items=jobs))
run_batch(plan)
manifest=json.loads((root/'master_manifest.json').read_text(encoding='utf8'))
for row,master in zip(spec['sounds'],manifest['items']):
    # Undo peak normalisation at playback; use the authored relative E/F levels.
    row['volume']=round(min(1.,10.**(-master['applied_gain_db']/20.)),6)
    print(master['name'],master['duration_sec'],master['channels'],row['volume'])
write(root/'import_spec.json',spec)
write(root/'provenance.json',dict(selection=selected,source='../Game_R28/Candidates/provenance.json',
      generation='../Game_R28/Original',owner='sfx_oneshot',world='sfx_spatial',master_manifest='master_manifest.json'))
