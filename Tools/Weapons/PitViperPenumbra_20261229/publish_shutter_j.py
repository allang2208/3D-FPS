"""Publish the selected J shutter in the nine owned Vector Calibration slots."""
from pathlib import Path
import os, sys, json, shutil, hashlib

tools=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(tools/'Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)
sys.path.insert(0,str(tools/'AudioPipeline'))
import unreal as ue
import import_audio_ue as pipeline

PACK='/Game/Weapons/PitViper2011/VectorCalibration_R4/Audio'
OWNED={f'SW_VectorLock_{s}_{v}' for s in (1,2,3) for v in (1,2,3)}

def preserve_previous(root,plan):
    # The standard importer replaces the old packages. Capture all nine before
    # touching any slot, and never let a changed spec expand the write set.
    entries=plan['sounds']
    if len(entries)!=9 or {x['asset_name'] for x in entries}!=OWNED or plan.get('concurrencies') or plan.get('attenuations'):
        raise ValueError('Expected only the nine Vector Calibration sound slots')
    content=Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_content_dir()))
    original=content/PACK.removeprefix('/Game/')
    dirty={p.get_name() for p in ue.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
    for entry in entries:
        name=entry['asset_name']
        path=PACK+'/'+name
        if entry['destination_path']!=PACK or path in dirty:
            raise RuntimeError('Asset outside owned scope or dirty: '+path)
        if Path(entry['wav_path']).resolve()!=(root/'Masters'/(name+'.wav')).resolve() or not Path(entry['wav_path']).is_file():
            raise RuntimeError('Missing selected master: '+name)
        if not (original/(name+'.uasset')).is_file():
            raise RuntimeError('Missing previous asset: '+name)
    for group in ['CON_VectorLock','CON_VectorTravel']:
        if not isinstance(ue.load_asset(PACK+'/'+group),ue.SoundConcurrency):
            raise RuntimeError('Missing concurrency group: '+group)
    archive=root/'PreviousWaves'/os.environ['FPSGAME_QUEUE_BATCH']
    archive.mkdir(parents=True,exist_ok=False)
    files={}
    for name in sorted(OWNED):
        for ext in ['.uasset','.uexp','.ubulk','.uptnl']:
            source=original/(name+ext)
            if source.is_file():
                copy=Path(shutil.copy2(source,archive/source.name))
                files[source.name]=hashlib.sha256(copy.read_bytes()).hexdigest()
    (archive/'previous.json').write_text(json.dumps(dict(package=PACK,files=files),indent=2),encoding='utf8')
    return archive

def publish():
    selected=Path(os.environ['VECTOR_LOCK_SELECTED']).resolve()
    spec=selected/'import_spec.json'
    plan=json.loads(spec.read_text(encoding='utf8'))
    saved=preserve_previous(selected,plan)
    report=selected/'audio_import_receipt.json'
    os.environ['FPSGAME_AUDIO_IMPORT_SPEC']=str(spec)
    os.environ['FPSGAME_AUDIO_IMPORT_RECEIPT']=str(report)
    pipeline.run_import()
    receipt=json.loads(report.read_text(encoding='utf8'))
    by_path={PACK+'/'+item['asset_name']:item for item in plan['sounds']}
    for entry in receipt['sounds']:
        item=by_path[entry['package_path']]
        wave=ue.load_asset(entry['asset_path'])
        full=item['stage']==3
        wave.set_editor_property('priority',4.0 if full else 2.0)
        wave.set_editor_property('bypass_volume_scale_for_priority',full)
        ue.EditorAssetLibrary.set_metadata_tag(wave,'FPSGAME_AudioPipeline','VectorCalibration_R6_J')
        pipeline.save_asset(wave)
        entry.update(volume=item['volume'],priority=4 if full else 2)
    receipt.update(selected='J',bank='Alternates_R6',latch_onset_ms=127,
                   queue=os.environ['FPSGAME_QUEUE_BATCH'],previous=saved.as_posix(),gameplay_tested=False)
    (selected/'published.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False),encoding='utf8')
    ue.log('VECTOR_LOCK_J_SAVED waves=%d'%len(receipt['sounds']))

publish()
