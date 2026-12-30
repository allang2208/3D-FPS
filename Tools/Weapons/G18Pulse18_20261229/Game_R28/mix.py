"""P18 R28. Three non-musical, layered one-shot auditions. Edits only the new Sound renders."""
import json, os, subprocess
from pathlib import Path
from fractions import Fraction
import numpy as np
import soundfile as sf
from scipy import signal
import imageio_ffmpeg

here=Path(__file__).resolve().parent
base=Path(os.getenv("FPS_ART_ROOT","F:/FPSGAMEData/ArtProduction/SourceAssets"))/"Weapons"/here.parent.name/here.name
out=base/"Candidates"
out.mkdir(exist_ok=True,parents=True)
info=json.loads((here/"sources.json").read_text("utf8"))
sr=48000
ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
n=round(sr*1.56)
t=np.arange(n)[:,None]/sr
def smooth(z):
    z=np.clip(z,0,1)
    return z*z*(3.-2.*z)
def filter_at(x,mode,hz,order=2):
    return signal.sosfiltfilt(signal.butter(order,hz,btype=mode,fs=sr,output="sos"),x,axis=0)
def hp(x,hz):return filter_at(x,"highpass",hz)
def lp(x,hz):return filter_at(x,"lowpass",hz)
def slice_band(x,l,h):return filter_at(x,"bandpass",[l,h])
def shape(pts):return 10**(np.interp(t,*zip(*pts))/20.)
def trim(x):
    return x/max(1e-9,np.sqrt(np.mean(x[:round(.24*sr)]**2)))
def take(key,speed,delay=0.):
    path,=(base/"Original"/key).glob("*.wav")
    x,r=sf.read(path,always_2d=True)
    lead={"D":.074,"E":.057,"F":.027}[key]
    ratio=Fraction(sr/r/speed).limit_denominator(1000)
    x=signal.resample_poly(x[round(lead*r):],ratio.numerator,ratio.denominator,axis=0)
    start=round(delay*sr)
    y=np.zeros((n,2))
    y[start:]=x[:n-start]
    return hp(y,29)*smooth((t-delay)/.0035)
def focus(x,hz=150,side=.74):
    # Keep low pressure in phase on headphones, speakers and at mono fold-down.
    mid=x.mean(axis=1,keepdims=True)
    return mid+side*hp(x-mid,hz)
def mass(speed):
    x=take("E",speed)
    # Gently saturate the low, continuous source into audible upper partials.
    low=trim(lp(hp(x,36),116).mean(axis=1,keepdims=True))
    harmonics=hp(np.tanh(low*1.25)-.55*low,98)
    return trim(low+.20*trim(harmonics)+.31*trim(focus(slice_band(x,102,268))))
def space(x,length,drive):
    # Densely diffused early scattering, no periodic slap or distinct second knock.
    rng=np.random.default_rng(128180+round(length*100))
    h=rng.standard_normal((n,2))*smooth((t-.019)/.067)*np.exp(-t/length)
    h=slice_band(h,162,3050)
    y=signal.fftconvolve(x.mean(axis=1,keepdims=True),h,axes=0)[:n]
    return trim(y)*drive
def finish(x,duration):
    x=hp(x,32)
    x=lp(x,14100)
    x=trim(x)
    x=np.tanh(.42*x)
    x=hp(x,30)
    x*=smooth(t/.0025)*smooth((duration-t)/.20)
    return x[:round(sr*duration)]
def match(x):
    # Two BS.1770 weighting stages at 48 kHz. Match the punch and part of the tail.
    z=signal.lfilter([1.53512485958697,-2.69169618940638,1.19839281085285],
                     [1.,-1.69065929318241,.73248077421585],x,axis=0)
    z=signal.lfilter([1.,-2.,1.],[1.,-1.99004745483398,.99007225036621],z,axis=0)
    return x/np.sqrt((np.sum(z[:round(.50*sr)]**2)+.35*np.sum(z[round(.50*sr):]**2))/sr)

# D. Near thunder, with a dense air break at the leading edge. Fastest clearance.
strike=trim(focus(hp(take("D",.94),81),170,.67))
crack=trim(focus(slice_band(take("F",1.025),890,6300),240,.55))
pressure=mass(1.09)
d=(.89*strike+.62*pressure+.23*crack*np.exp(-t/.081))
d*=shape([(0,-2),(.025,0),(.095,-.6),(.20,-4.4),(.37,-10),(.61,-16),(.98,-25)])
d+=space(d,.137,.105)
d=finish(d,1.01)

# E. A broad low-mid front followed by an outward rolling sub layer.
rock=trim(focus(slice_band(take("F",.78,.006),106,1350),175,.52))
blast=trim(focus(hp(take("D",.83),270),250,.74))
press=mass(1.26)
e=press*shape([(0,-2),(.04,0),(.13,-.2),(.24,-2),(.40,-6.5),(.84,-15),(1.29,-27)])
e+=.56*rock*shape([(0,0),(.08,.3),(.16,-3),(.32,-10),(.69,-18),(1.25,-31)])
e+=.42*blast*shape([(0,0),(.04,-1),(.12,-4),(.23,-14),(.48,-30),(.9,-47)])
e+=space(e,.21,.105)
e=finish(e,1.24)

# F. Rupture, slow deep strain underneath, then dark late reflections.
steel=trim(focus(hp(take("F",.86),58),167,.86))
strain=trim(focus(slice_band(take("F",.634,.019),97,995),190,.70))
split=trim(focus(hp(take("D",1.07),535),250,.73))
f=.73*steel*shape([(0,-.5),(.068,0),(.16,-2.3),(.35,-9.),(.59,-16),(1.26,-31)])
f+=.42*strain*shape([(0,-10),(.073,0),(.24,-3.6),(.46,-10),(.87,-18),(1.46,-28)])
f+=.28*split*np.exp(-t/.115)
f+=.70*mass(1.)*shape([(0,-3),(.064,0),(.17,-1.5),(.39,-7),(.78,-15),(1.42,-32)])
f+=space(f,.244,.14)+space(hp(f,438),.335,.084)
f=finish(f,1.48)

mixes=[match(x)for x in (d,e,f)]
gain=10**(-1.7/20)/max(np.max(abs(signal.resample_poly(x,4,1,axis=0)))for x in mixes)
mixes=[x*gain for x in mixes]
def export(name,x):
    wav=out/(name+".wav")
    sf.write(wav,x,sr,subtype='PCM_24')
    mp3=wav.with_suffix('.mp3')
    if not mp3.exists():
        subprocess.run([ffmpeg,'-v','error','-n','-i',str(wav),'-codec:a','libmp3lame','-q:a','2',str(mp3)],check=True)
    return dict(file=wav.name,seconds=len(x)/sr,rate=sr,peak_dbfs=20*np.log10(abs(x).max()),rms_dbfs=20*np.log10(np.sqrt(np.mean(x*x))))
info['mixes']=[export(name,x) for name,x in zip(('D_Thunder','E_Seismic','F_Abyss'),mixes)]
silence=lambda s:np.zeros((int(sr*s),2))
seq=[silence(.14)]
for k,x in enumerate(mixes):seq.extend([x,silence(2.-len(x)/sr if k<2 else .24)])
info['audition']=export("Pulse_DEF",np.vstack(seq))
info['order']='D E F'
info['ue_imported']=False
info['notes']='Each mix uses layers from all three original Sound renders. Centered lows, parallel saturation, time scaling and mixed reflection tails. No R26 or R27 samples.'
(out/'provenance.json').write_text(json.dumps(info,indent=2),encoding="utf8")
print(out)
