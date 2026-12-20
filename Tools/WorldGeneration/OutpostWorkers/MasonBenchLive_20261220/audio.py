from pathlib import Path
import wave,json,hashlib,os
import numpy as np
from scipy.signal import butter,sosfilt,resample_poly
root=Path(os.environ.get('FPSGAME_ROOT',Path.cwd().parents[2]))
src=Path(os.environ.get('FPSGAME_SOURCE_ASSETS','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'WorldGeneration/OutpostWorkers/MasonBenchLive_20261220'
original=root/'SourceAssets/ForgeInteraction20260927/ForgeHammerImpact.wav'
with wave.open(str(original),'rb') as f:
    assert f.getnchannels()==1 and f.getframerate()==48000 and f.getsampwidth()==2
    s=np.frombuffer(f.readframes(f.getnframes()),'<i2')/32768.
# The first hard iron transient is preceded by about 135 ms of handling noise.
rate=48000
peak=np.argmax(abs(s[:8100]))
start=max(0,peak-148)
take=resample_poly(s[start:],10,13)
def filt(x,lo,hi):return sosfilt(butter(3,[lo,hi],btype='bandpass',fs=rate,output='sos'),x)
n=int(.372*rate);t=np.arange(n)/rate
metal=filt(take[:n],275,10600)*np.exp(-12*t)
rng=np.random.default_rng(122035)
ring=sum(a*np.sin(2*np.pi*freq*t)*np.exp(-k*t) for a,freq,k in [(.163,1631,31),(.122,2774,26),(.078,4973,38)])
stone=filt(rng.normal(size=n),580,5500)*.34*np.exp(-97*t)
for delay,amp in [(.015,.085),(.033,.062),(.064,.04),(.102,.03)]:
    u=np.maximum(0,t-delay);stone+=amp*(t>delay)*np.exp(-u*230)*filt(rng.normal(size=n),1700,9400)
y=np.tanh(1.1*(.60*metal+ring+stone))*np.minimum(t/.00043,1.)*np.clip((.372-t)/.055,0.,1.)
y=y/max(abs(y))*10**(-3./20.)
wav=src/'SW_QRY_MasonTap.wav'
with wave.open(str(wav),'wb') as f:
    f.setparams((1,3,rate,n,'NONE','not compressed'))
    f.writeframes((y*8388607).round().astype('<i4').view(np.uint8).reshape(-1,4)[:,:3].tobytes())
result=dict(source=original.as_posix(),input_sha=hashlib.sha256(original.read_bytes()).hexdigest(),source_start=int(start),output=wav.as_posix(),onset_ms=float(np.flatnonzero(abs(y)>.04)[0]/48),peak_db=-3,seconds=len(y)/rate,channels=1,bits=24,hz=rate)
(src/'audio.json').write_text(json.dumps(result,indent=1))
print(result['onset_ms'],result['seconds'])
