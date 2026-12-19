from rig import *
import soundfile as sf
from scipy.signal import butter,sosfilt
sr=48000
from scipy.signal import resample_poly
swing,rate=sf.read(project/'SourceAssets/QuickCombatSwingAudio20260918/S_QuickCombatSwing.wav',always_2d=True)
swing=resample_poly(swing,160,147,axis=0) if rate==44100 else swing
rng=np.random.default_rng(231)
def pcm(key,name):
    p=media[key]/'Audio'/('S_'+('N9' if key=='N' else 'DE50')+'_'+name+'.wav')
    x,hz=sf.read(p,always_2d=True)
    if hz!=sr:raise ValueError(p)
    if x.shape[1]==1:x=np.repeat(x,2,axis=1)
    return x[:,:2]
def cloth(hz,span,level):
    n=round(sr*span);t=np.arange(n)/n
    s=sosfilt(butter(2,[max(60,hz*.18),hz],btype='band',fs=sr,output='sos'),rng.normal(size=n))
    y=s*(np.sin(np.pi*t)**2)*level
    return np.column_stack([y,np.roll(y,9)])
def move_mix(c):
    mix=np.zeros((c['end']*800,2),'d')
    def add(f,w,pan):
        start=round(800*f);n=min(len(mix)-start,len(w))
        if n<1:return
        part=w[:n].copy();u=part.mean(1)
        part=.41*part+.59*u[:,None]
        part*=np.array([1.-pan,1.+pan])
        mix[max(0,start):start+n]+=part[max(0,-start):]
    for s,track in enumerate(c['tracks']):
        k=c['guns'][s];pan=.245 if s==0 else -.245
        for frame,key,gain in track['audio']:
            fire=key.startswith('Fire')
            x=pcm(k,key)
            add(frame,x*gain*((.76 if k=='D' else .67) if fire else .86),pan)
        for e in track['eject']:
            # A short delayed floor contact is separate from the original report.
            t=np.arange(int(.135*sr))/sr
            y=np.zeros_like(t)
            for n in range(3):
                y+=np.cos(2*np.pi*(2210+960*n+rng.uniform(-185,185))*t)*np.exp(-t*(27+n*9))*.009
            y[:70]*=np.linspace(0,1,70)
            add(e+30,np.column_stack([y,y]),pan*.8)
        for k0,f,d,seat,ready,end in track['tags']:
            add(d+20,pcm(k,'MagSeat')*.25,pan)
            add(f+11,cloth(1550,.48,.041),pan)
            add(seat-11,cloth(1250,.34,.049),pan)
            add(end-21,cloth(950,.37,.04),pan)
    for f,hand,a,*dur in c['events']:
        pan=.19 if hand=='r' else -.19
        if a in ('equip','draw_empty','holster'):add(f,cloth(1720,.48,.064),pan)
        if a=='strike':
            add(f+5,swing*.56,pan)
            add(f-2,cloth(740,.29,.13),pan)
            add(f+10,cloth(201,.073,1.1),0)
            add(f+17,cloth(1180,.35,.075),pan)
            roll=swing[::1] if c['guns'][0 if hand=='r' else 1]=='D' else resample_poly(swing,6,7,axis=0)
            add(f+26,roll*.23,pan*1.6)
            add(f+39,cloth(1100,.114,.25),pan)
        if a in ('walk','sprint'):
            for l in range(3,dur[0],15 if a=='sprint' else 22):
                add(f+l,cloth(150,.135,.36),pan*.5)
                add(f+l-3,cloth(1620,.25,.05),pan)
                pan=-pan
    mix=np.tanh(mix*1.45)*.94
    mix[:320]*=np.linspace(0,1,320)[:,None];mix[-2400:]*=np.linspace(1,0,2400)[:,None]
    sf.write(studio/c['name']/'Sound.wav',mix,sr,subtype='PCM_24')
    return mix
if __name__=='__main__':
    sf.write(job/'stereo.wav',np.vstack([move_mix(c) for c in json.load(open(studio/'Timeline.json',encoding='utf8'))]),sr,subtype='PCM_24')
