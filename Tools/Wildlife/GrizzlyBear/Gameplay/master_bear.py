"""Local stem edit of the seven supplied grizzly movies. No generated source audio.
Input stems are mono 48 kHz floating-point WAV extracted without clipping.
"""
import json,sys,wave
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy import signal
from scipy.ndimage import gaussian_filter1d

SR=48000
# (take, source in, out, playback ratio, gain, offset in seconds).
T='37971455'; S='f40e5edd'; P='163e9fb4'; D='664d75ad'; F='665c9eba'; X='7a8ffe5a'; H='89ea1fc8'
CUES={
 'Left':[(T,1.505,2.018,1.06,1,0),(S,5.55,5.92,1.16,.19,.032)],
 'Right':[(T,2.442,2.942,1.09,1,0),(T,1.50,1.944,.92,.28,.02)],
 'Roar':[(T,3.227,4.47,1.94,1,0),(S,2.77,3.53,1.2,.35,.025)],
 'Slam':[(T,4.475,6.805,1.16,1,0),(P,3.61,3.95,.92,.74,0),(F,2.16,2.78,1.1,.34,.075)],
 'Growl':[(T,3.31,4.423,1.98,.78,0),(S,2.80,3.388,1.12,.56,0)],
 'Sweep':[(S,2.492,3.545,1.05,.92,0),(T,2.49,2.92,1.06,.72,.002)],
 'Charge':[(P,1.24,1.805,.93,1,0),(D,1.072,1.47,1.08,.26,0)],
 'Leap':[(P,2.60,3.55,1.38,.86,0),(S,3.035,3.59,.97,.42,.036)],
 'Land':[(P,3.617,4.45,1.,1,0),(S,3.63,4.965,1.03,.67,0),(T,5.24,6.90,1.19,.27,.12)],
 'Step':[(D,3.628,3.96,1.1,.75,0),(F,6.173,6.558,1.17,.33,.004)],
 'Breath':[(D,.246,1.41,.906,1,0),(P,4.526,5.20,.92,.3,.62)],
 'Pain':[(H,1.359,1.935,1.02,.94,0),(X,1.3,1.86,1.07,.27,.011)],
 'PainHeavy':[(H,5.352,6.133,.924,1,0),(H,3.34,3.907,1.09,.25,.037)],
 'Dazed':[(D,4.21,5.981,.916,.90,0),(X,1.333,1.927,.981,.4,0)],
 'Fall':[(F,1.56,2.925,1.12,.96,0),(X,3.98,4.57,.83,.35,.182)],
 'Rise':[(F,4.17,5.847,1.,.73,.063),(D,4.85,5.845,.85,.53,.186)],
 'Death':[(X,1.141,3.418,.937,.83,0),(H,5.535,6.101,.79,.26,.014)]}
# Deliberately preserve the pitch of the sustained growls when shortening.
def compress(x,ratio):
    size,hop=1536,256
    _,_,s=signal.stft(x,fs=SR,nperseg=size,noverlap=size-hop)
    advance=2*np.pi*hop*np.arange(s.shape[0])/size
    old=np.angle(s[:,0]);spec=[]
    for k in np.arange(0,s.shape[1]-1,ratio):
        i=int(k);mix=k-i
        a,b=s[:,i],s[:,i+1]
        spec.append(((1-mix)*np.abs(a)+mix*np.abs(b))*np.exp(1j*old))
        delta=np.angle(b)-np.angle(a)-advance
        old+=advance+np.angle(np.exp(1j*delta))
    return signal.istft(np.array(spec).T,fs=SR,nperseg=size,noverlap=size-hop)[1]

def layer(raw,row):
    key,start,end,rate,gain,delay=row
    v=raw[key][round(SR*start):round(SR*end)].astype(float)
    v-=v.mean()
    v=signal.sosfiltfilt(signal.butter(3,[47,15600],btype='bandpass',fs=SR,output='sos'),v)
    if rate>1.6:
        v=compress(v,rate/.943)
        rate=.943
    v=signal.resample_poly(v,1000,round(1000*rate))
    # Quiet the background between breaths without cutting off the growl.
    env=np.sqrt(np.maximum(0,gaussian_filter1d(v[::48]**2,9)))
    env=np.interp(np.arange(len(v))/48,np.arange(len(env)),env)
    v*=.24+.76*np.clip(env/(.042*env.max()+1e-9),0,1)
    v[:144]*=np.sin(np.linspace(0,np.pi/2,144))**2
    fade=min(len(v)//6,4080)
    v[-fade:]*=np.cos(np.linspace(0,np.pi/2,fade))**2
    return np.pad(gain*v/max(np.max(abs(v)),1e-5),(round(delay*SR),0))

def pcm(file,v):
    bits=np.rint(np.clip(v,-1,1)*8388607).astype('<i4').view('u1').reshape(-1,4)[:,:3]
    with wave.open(str(file),'wb') as out:
        out.setparams((1,3,SR,0,'NONE','not compressed'))
        out.writeframes(bits.tobytes())

def main(tracks,dest):
    raw={k:wavfile.read(tracks/(k+'.wav'))[1] for k in (T,S,P,D,F,X,H)}
    out=dest/'Masters';out.mkdir(parents=True,exist_ok=True)
    records={};demo=[]
    for name,rows in CUES.items():
        stems=[layer(raw,r) for r in rows]
        full=max(map(len,stems))
        x=sum(np.pad(s,(0,full-len(s))) for s in stems)
        x+=.22*signal.sosfilt(signal.butter(2,[86,216],btype='bandpass',fs=SR,output='sos'),x)
        rms=np.mean(x*x)**.5
        y=np.tanh(x*min(3.8,.178/max(rms,1e-5)))
        y*=min(.1585/(np.mean(y*y)**.5+1e-6),.84/max(.0001,np.max(abs(y))))
        filename='S_Grizzly_'+name+'.wav'
        pcm(out/filename,y)
        records[name]=dict(file=filename,duration=len(y)/SR,layers=rows)
        if name in ('Breath','Left','Right','Roar','Slam','Sweep','Land','PainHeavy'):
            demo.extend([y,np.zeros(round(SR*.23))])
    pcm(dest/'Grizzly_audio.wav',np.concatenate(demo))
    (dest/'audio_sources.json').write_text(json.dumps(dict(rate=SR,channels=1,bits=24,
        layer_fields=['source_id','start','end','time_ratio','gain','delay'],cues=records),indent=2),encoding='utf8')
    print('Mastered',len(records),'grizzly cues')
if __name__=='__main__':
    main(*map(Path,sys.argv[1:3]))
