"""One CC0 Foley treatment for ASH-12. Split on the project's contact clock, never time-stretch in play."""
from pathlib import Path
import json,shutil,hashlib,math
import soundfile as sf
import numpy as np
from scipy import signal
from fractions import Fraction
root=Path(__file__).resolve().parents[3]
work=root/'Work/ASH12EclipseX_Motion_20261215'
source=root/'SourceAssets/SVCHReplacement20261018/AudioRealCC0_20261126'
bank=work/'Package/Audio'
masters=bank/'Masters';masters.mkdir(exist_ok=True,parents=True)
shutil.copy2(source/'LICENSE_CC0.txt',bank/'LICENSE_CC0.txt')
sr=48000
def smp(ms):return round(ms*sr/1000)
def filt(a,f,kind,n=2):
    return signal.sosfilt(signal.butter(n,f,fs=sr,btype=kind,output='sos'),a,axis=0)
def normalize(x):return x/max(1.e-8,np.max(abs(x)))
def env(a,ms):
    n=smp(ms)
    return np.sqrt(signal.fftconvolve(np.mean(a*a,axis=1),np.ones(n)/n,mode='same').clip(0))
sources={}
def piece(path,start,duration,rate):
    src=source/'RawCC0'/path
    with sf.SoundFile(src) as f:
        original=f.samplerate
        f.seek(round(start*original))
        a=f.read(round((duration/1000*rate+.085)*original),dtype='float64',always_2d=True)
    sources[path]=dict(original=src.relative_to(root).as_posix(),rate=original,sha256=hashlib.sha256(src.read_bytes()).hexdigest())
    r=Fraction(sr/(original*rate)).limit_denominator(450)
    a=signal.resample_poly(a,r.numerator,r.denominator,axis=0)
    a=filt(a,76,'highpass')
    if a.shape[1]==1:a=np.repeat(a,2,axis=1)
    # Keep the transient edge, remove the recorder's variable pre-roll.
    ramp=env(a,1.7)
    edge=np.flatnonzero(ramp>ramp.max()*.12)
    n=smp(duration)
    i=max(0,min(int(edge[0])-smp(1.1),smp(73))) if edge.size else 0
    a=a[i:i+n]
    a=np.pad(a,((0,n-len(a)),(0,0)))
    a[:18]*=np.linspace(0,1,18)[:,None]
    tail=min(smp(32),len(a)//4)
    a[-tail:]*=np.cos(np.linspace(0,np.pi/2,tail))[:,None]**2
    return normalize(a)
# source, read window, retained ms, playback factor, placement ms, amplitude
tracks={
 'MagOut':(360,318,-4.0,[
    ('AR-15/D_20.wav',.355,105,1.03,0,.67),
    ('AK-47/C_11.wav',.28,247,.84,13,.96),
    ('Tikka/W_5.wav',1.06,218,.93,68,.42)]),
 'MagInsert':(1560,234,-4.6,[
    ('Tikka/W_2.wav',1.055,162,.93,0,.86),
    ('AR-15/D_4.wav',.935,173,.89,9,.55),
    ('AK-47/C_10.wav',.275,123,1.05,61,.28)]),
 'MagSeat':(1860,280,-2.8,[
    ('AK-47/C_10.wav',.295,234,.81,0,.95),
    ('Tikka/W_4.wav',.978,209,.80,5,.6),
    ('AR-15/D_19.wav',.315,107,1.14,17,.42)]),
 'ChargePull':(2340,245,-3.6,[
    ('SKS/U_3.wav',.528,208,.92,0,.79),
    ('AR-15/D_9.wav',.425,165,.85,22,.51),
    ('AK-47/C_0.wav',.345,175,.86,56,.56)]),
 'ChargeRelease':(2600,330,-3.7,[
    ('AR-15/D_13.wav',.35,113,1.06,0,.58),
    ('AK-47/C_1.wav',.295,241,.84,34,.97),
    ('SKS/U_4.wav',1.73,213,.96,43,.56),
    ('AR-15/D_18.wav',.488,155,.86,138,.23)])}
take=np.zeros((smp(3300),2));spec=[]
for key,(ms,dur,db,layers) in tracks.items():
    out=np.zeros((smp(dur),2))
    for src,position,length,rate,delay,gain in layers:
        a=piece(src,position,length,rate)
        out[smp(delay):smp(delay)+len(a)]+=a*gain
    # Short, dry alloy resonance. Keep the side field narrow for world playback.
    out+=.42*filt(out,[180,860],'bandpass')-.14*filt(out,[3500,6400],'bandpass')
    out=filt(out,15800,'lowpass')
    out=.56*out+.44*out.mean(axis=1,keepdims=True)
    out=np.tanh(normalize(out)*1.48)
    tail=smp(17);out[-tail:]*=np.linspace(1,0,tail)[:,None]
    out=normalize(out)*10**(db/20)
    name='S_ASH12_'+key
    sf.write(masters/(name+'.wav'),out,sr,subtype='PCM_24')
    take[smp(ms):smp(ms)+len(out)]+=out
    spec.append(dict(wav_path=str((masters/(name+'.wav')).relative_to(work/'Package')),asset_name=name,
        destination_path='/Game/Weapons/ASH12/EclipseX_R3/Motion',compression_type='PCM',compression_quality=100,
        sound_class_from='/Game/Weapons/ASH12/Audio20260919/S_ASH12_Fire',loading_behavior='FORCE_INLINE'))
    if key=='MagSeat':sf.write(bank/'ASH12_Reload.wav',take[:smp(2400)],sr,subtype='PCM_24')
sf.write(bank/'ASH12_ReloadEmpty.wav',take,sr,subtype='PCM_24')
(bank/'source.json').write_text(json.dumps(dict(library='The Free Firearm Sound Library',authors='Ben Jaszczak, Brian Nelson, Kevin Heras, Matthew Nanney',
    license='CC0 1.0 Universal',url='https://opengameart.org/content/the-free-firearm-sound-library',sources=sources,timeline=tracks),indent=2))
(work/'spec.json').write_text(json.dumps(dict(sounds=spec),indent=2))
