"""Prepare Oden reports from the project's local GMA. No external fetch or Lua execution."""
from pathlib import Path
from io import BytesIO
from hashlib import sha256
from math import gcd
import sys, json
import numpy as np
from scipy.signal import butter, sosfilt, resample_poly
import soundfile as sf
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'Tools/ASH12_Oden_GMod_20261218'))
from ingest import AR_GMA, reader, script
W=ROOT/'Work/ASH12_Oden_Game_20261218/ShotAudio'
WAV=W/'Waves'
WAV.mkdir(exist_ok=True,parents=True)
G='/Game/Weapons/ASH12/Oden_R1/Shots'
get,entries=reader(AR_GMA)
src='lua/weapons/mg_base/modules/sounds/mw_sounds_ar_asierra12.lua'
config=script(get(src))
out={'package':'2528829149','class':'mg_asierra12','config':src,'source_hash':sha256(get(src)).hexdigest(),
     'folder':G,'method':'paired stereo and spatial mono, shared gain across all normal and suppressed takes',
     'sample_rate':48000,'master_bits':24,'pitch':1.0,'aliases':{},'waves':[]}
bank=[]
for key,role,count in [('fire','Fire',4),('sup','Suppressed',6)]:
    prefix='sound/viper/weapons/asierra12/weap_ash12_'+key+'_plr_'
    trigger='mw19.asierra12.fire'+('.suppressed' if key=='sup' else '')
    registered=prefix+'01.wav'
    if trigger not in config or registered[6:] not in config:raise ValueError(trigger)
    out['aliases'][trigger]={'registered':registered,'registered_sha256':sha256(get(registered)).hexdigest(),
        'used':prefix+'*.ogg','reason':'Matched native stereo takes instead of the split/imbalanced GMod WAV.'}
    for i in range(1,count+1):
        path=prefix+f'{i:02d}.ogg'
        raw=get(path)
        signal,hz=sf.read(BytesIO(raw),always_2d=True,dtype='float64')
        # Vorbis decodes above unity. Keep floats until the final common trim.
        div=gcd(48000,hz)
        x=resample_poly(signal,48000//div,hz//div,axis=0)
        onset=int(np.flatnonzero(np.abs(x).max(axis=1)>.005)[0])
        lead=max(0,onset-20)
        for spatial in [False,True]:
            cutoff=45 if spatial else 35
            y=x[lead:]
            if spatial:y=y.mean(axis=1,keepdims=True)
            y=sosfilt(butter(2,cutoff,btype='highpass',fs=48000,output='sos'),y,axis=0)
            y[:12]*=np.linspace(0.,1.,12)[:,None]
            y[-960:]*=np.linspace(1.,0.,960)[:,None]
            stem=f'S_Oden_{role}_{i:02d}'+('_World' if spatial else '')
            data=dict(asset=stem,ue_path=G+'/'+stem,key=key,index=i,world=spatial,source=path,
                      source_sha256=sha256(raw).hexdigest(),source_hz=hz,highpass_hz=cutoff,
                      trimmed_head_frames_48k=lead,frames=len(y),channels=y.shape[1])
            bank.append((data,y))
# Keep the relative strength of the suppressed reports, including their native mechanical tail.
gain=10.**(-1.7/20.)/max(float(np.max(np.abs(y))) for _,y in bank)
out['linear_gain']=gain
for data,y in bank:
    f=WAV/(data['asset']+'.wav')
    sf.write(f,y*gain,48000,subtype='PCM_24')
    data['master_sha256']=sha256(f.read_bytes()).hexdigest()
    out['waves'].append(data)
(W/'master.json').write_text(json.dumps(out,indent=2),'utf8')
print('Oden shot masters:',len(bank),'gain:',gain)
