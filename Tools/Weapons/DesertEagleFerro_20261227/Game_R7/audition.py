"""Ferro single-shot auditions only. No changes to active SoundWave assets."""
from pathlib import Path
import json,os,hashlib
import numpy as np
from scipy import signal as dsp
import soundfile as sf


here=Path(__file__).resolve().parent
root=Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))
out=root/'ArtProduction/SourceAssets/Weapons'/here.parent.name/here.name
src=out/'Candidates'
preview=out/'Preview'
src.mkdir(exist_ok=True,parents=True);preview.mkdir(exist_ok=True,parents=True)
meta=json.loads((here/'sound_inputs.json').read_text(encoding='utf8'))
rate=48000

def db(x):return float(20*np.log10(max(1e-12,float(x))))
def rms(x):return float(np.sqrt(np.mean(x**2)))
def filt(x,f,mode,order=2):
    return dsp.sosfilt(dsp.butter(order,f,btype=mode,output='sos',fs=rate),x,axis=0)
def band(x,lo,hi):return filt(x,[lo,hi],'bandpass')
def time(x):return (np.arange(len(x))/rate)[:,None]
def fade(x,begin,end):
    x=x.copy()
    a,b=[round(v*rate) for v in (begin,end)]
    x[:a]*=np.sin(np.linspace(0,np.pi/2,a)[:,None])**2
    x[-b:]*=np.cos(np.linspace(0,np.pi/2,b)[:,None])**2
    return x
def clean(tag):
    for ext,mime in [('wav','audio/wav'),('dat','application/octet-stream')]:
        target=src/(tag+'.'+ext)
        if target.stat().st_size!=meta[tag]['bytes'][mime]:raise ValueError('Incomplete source')
    wav=src/(tag+'.wav')
    meta[tag]['source_sha256']=hashlib.sha256(wav.read_bytes()).hexdigest()
    audio,hz=sf.read(wav,always_2d=True)
    if hz!=rate:raise ValueError(hz)
    onset=np.flatnonzero(np.max(abs(audio),axis=1)>.018)[0]
    first=max(0,int(onset)-round(.0015*rate))
    meta[tag]['trim_ms']=round(first/48,3)
    return filt(audio[first:],35,'highpass')
b=clean('B')
# B emphasizes the low-mid body of the direct pressure wave. Focus bass near center.
t=time(b)
bass=filt(b,150,'lowpass')
b1=(b+.12*band(b,85,280)+.30*(bass.mean(1,keepdims=True)-bass))*(.91+.24*np.exp(-t/.05))
def publish(tag,x,seconds):
    x=fade(x[:round(seconds*rate)],.00045,.085)
    # Match the energy in the first 400 ms, preserving the natural decay after it.
    x=x/rms(x[:19200])*.159
    x=np.tanh(x*.92)/.92
    x=x*min(.158/rms(x[:19200]),.77/np.max(abs(dsp.resample_poly(x,4,1,axis=0))))
    wav=preview/(tag+'.wav')
    sf.write(wav,x,rate,subtype='PCM_24')
    meta[tag]['preview']=dict(seconds=len(x)/rate,sample_rate=rate,peak_dbfs=round(db(np.max(abs(x))),2),attack_rms_dbfs=round(db(rms(x[:19200])),2),rms_dbfs=round(db(rms(x)),2),layers=[tag])
    print(tag,meta[tag]['preview'])
publish('B',b1,.94)
(out/'heavyhammer-source.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
