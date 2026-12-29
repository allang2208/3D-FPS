"""Prepare the selected J shutter for the existing Vector Calibration sound slots."""
import hashlib
import json
import sys
import subprocess
from pathlib import Path
import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import resample_poly, butter, sosfiltfilt
import soundfile as sf

from shutter_source import SOURCES, read_piece, RATE, add, protect

dest='/Game/Weapons/PitViper2011/VectorCalibration_R4/Audio'

VOLUMES=(1.40,1.45,1.55)
def power_db(x):
    return float(10*np.log10(max(1.e-12,np.mean(x*x))))

def shutter_bus(x,stage):
    # Maintain the timing and spacing of the selected blade recordings.
    presence=sosfiltfilt(butter(2,[1650,4600],btype='bandpass',fs=RATE,output='sos'),x,axis=0)
    x=x+.18*presence
    # Stereo-linked parallel compression exposes the return spring between
    # the spikes without raising the silence at the end of the recording.
    rms=np.sqrt(np.maximum(0,uniform_filter1d(np.mean(x*x,axis=1),int(.008*RATE),mode='nearest')))
    detail=np.minimum(1.,rms/.012)*np.maximum(0.,1.-rms/.27)
    extra=1.+.60*detail
    if stage==3:
        t=np.arange(len(x))/RATE
        extra*=1.+.16*np.clip((t-.098)/.026,0.,1.)
    x*=extra[:,None]*1.64*VOLUMES[stage-1]
    # Master through the actual SoundWave gain. Use a soft knee at 4x,
    # then leave peak margin for the complete dry cue at full SFX volume.
    up=resample_poly(x,4,1,axis=0)
    mag=np.max(np.abs(up),axis=1)
    over=np.maximum(0.,mag-.61)
    scale=np.where(mag>.61,(.61+.33*np.tanh(over/.33))/np.maximum(mag,1.e-12),1.)
    bus=resample_poly(up*scale[:,None],1,4,axis=0)
    peak=np.max(np.abs(resample_poly(bus,4,1,axis=0)))
    bus*=min(1.,.92/max(peak,1.e-9))
    return bus/VOLUMES[stage-1]

def process(base,listen):
    src=base/'Alternates_R6'
    target=src/'Selected/J'
    review=listen/'Alternates_R6/Selected/J'
    for folder in [target/'Level',target/'Masters',review]:
        folder.mkdir(parents=True,exist_ok=True)
    spec={'sounds':[],'concurrencies':{},'attenuations':{}}
    jobs=[]
    notes=dict(selected='J',input='../../Candidates/J',source_manifest='../../sources_r6.json',
               recipe=Path(__file__).name,license='Project CC0 Foley and original DSP',model=None,
               seed='612291 + ord(J)*47 + stage*13 + variation',files={})
    inputs={}
    for stage in (1,2,3):
        gain=VOLUMES[stage-1]
        group='CON_VectorLock' if stage==3 else 'CON_VectorTravel'
        for take in (1,2,3):
            name=f'SW_VectorLock_{stage}_{take}'
            original=src/f'Candidates/J/VC_{stage}_{take}.wav'
            x,rate=sf.read(original,always_2d=True)
            if rate!=RATE:
                x=resample_poly(x,RATE,rate,axis=0)
            inputs[name]=x
            y=shutter_bus(x,stage)
            leveled=target/'Level'/(name+'.wav')
            master=target/'Masters'/(name+'.wav')
            sf.write(leveled,y,RATE,subtype='PCM_24')
            jobs.append(dict(name=name,input=leveled.as_posix(),output=master.as_posix(),preset='sfx_oneshot',
                dsp=dict(mono=False,trim_head=False,trim_tail=False,fade_in_ms=.4,fade_out_ms=8.,
                         target_rms_dbfs=power_db(y.mean(axis=1)),peak_ceiling_dbfs=-.65-20*np.log10(gain))))
            spec['sounds'].append(dict(wav_path=master.as_posix(),destination_path=dest,asset_name=name,
                concurrency=f'{dest}/{group}.{group}',volume=gain,looping=False,compression_quality=96,
                loading_behavior='FORCE_INLINE',force_reimport=True,
                source_provenance='Vector Calibration J / Alternates_R6 / shutter / sources_r6.json',
                stage=stage,take=take))
            notes['files'][name]=dict(source_sha256=hashlib.sha256(original.read_bytes()).hexdigest(),
                                      stage=stage,volume=gain)
    plan=target/'master_spec.json'
    plan.write_text(json.dumps({'items':jobs},indent=2),encoding='utf-8')
    tool=Path(__file__).resolve().parents[2]/'AudioPipeline/master_audio.py'
    subprocess.run([sys.executable,str(tool),'--spec',str(plan)],check=True)
    (target/'import_spec.json').write_text(json.dumps(spec,indent=2),encoding='utf-8')
    shot=read_piece(SOURCES/'PitViper2011FireAudio20261002/Audio/S_PitViper2011_Fire.wav',0,None)
    dry=np.zeros((round(2.46*RATE),2))
    old=np.zeros_like(dry)
    guns=np.zeros_like(dry)
    for entry in spec['sounds']:
        key=entry['asset_name']
        y,_=sf.read(entry['wav_path'],always_2d=True)
        cue=y*entry['volume']
        delta=power_db(cue)-power_db(inputs[key])
        notes['files'][key]['dry_gain_db']=round(delta,2)
        if entry['take']==1:
            at=[.15,.77,1.39][entry['stage']-1]
            add(old,inputs[key],at+.062)
            add(dry,cue,at+.062)
            add(guns,shot,at,.695)
    for name,y in [('J_Close',dry),('J_Viper',protect(guns+dry)),
                   ('J_Original_Then_Louder',np.vstack([protect(guns+old),protect(guns+dry)]))]:
        sf.write(review/(name+'.wav'),y,RATE,subtype='PCM_24')
    (target/'provenance.json').write_text(json.dumps(notes,indent=2),encoding='utf-8')
    print('J dry RMS deltas at authored wave gain (dB, same windows):',
          [item['dry_gain_db'] for item in notes['files'].values()])

if __name__=='__main__':
    process(*map(Path,sys.argv[1:3]))
