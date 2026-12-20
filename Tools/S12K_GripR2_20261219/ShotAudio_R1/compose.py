"""Saiga 12K first-person audio, audition R1. Only writes to this revision's preview folders."""
from pathlib import Path
import os,json,math,hashlib,shutil
import numpy as np
import soundfile as sf
import scipy.signal as sig
import lameenc
ROOT=Path(__file__).resolve().parent
BATCH=ROOT.parent.name
VERSION=ROOT.name
ART=Path(os.environ.get("FPS_ART_PRODUCTION","F:/FPSGAMEData/ArtProduction"))
SOURCE=ART/'SourceAssets/Weapons'/BATCH/VERSION
RAW=SOURCE/'Raw'
CAND=SOURCE/'Candidates'
OUT=ART.parent/'ArtReviews'/BATCH/VERSION
REC=ART/BATCH/VERSION
for d in (CAND,OUT,REC):d.mkdir(exist_ok=True,parents=True)
FS=48000
def read(p):return json.loads(p.read_text('utf8'))
def save(p,data):p.write_text(json.dumps(data,indent=2,ensure_ascii=False),'utf8')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
clock=read(RAW/'clock.json')
pos=np.array(clock['distance'])
back=int(pos.argmax())
seat=next(i for i in range(back,len(pos)) if pos[i]<pos.max()*.015)
BOLT=back*1000/clock['fps']
LOCK=seat*1000/clock['fps']
STEP=round(clock['interval']*FS)
def n(ms):return round(ms*FS/1000)
def gain(db):return 10**(db/20)
def db(x):return round(float(20*np.log10(1.e-10+x)),3)
def rms(y):return np.sqrt(np.mean(y*y)+1.e-14)
def scale(y,window=90):
    return y/rms(y[:n(window)])
def filt(x,lo,hi,order=2):
    return sig.sosfilt(sig.butter(order,[lo,hi],fs=FS,btype='bandpass',output='sos'),x,axis=0)
def envelope(x,points):
    time,v=zip(*points)
    e=np.interp(np.arange(len(x)),np.array(time)*FS/1000.,v)
    return x*e if x.ndim==1 else x*e[:,None]
def retime(x,rate):
    return sig.resample_poly(x,1000,round(rate*1000),axis=0)
def shift(x,ms):
    offset=n(ms)
    return np.pad(x,(offset,0))[:len(x)]
def mix(x,ms,z,level):
    b=n(ms)
    count=min(len(x)-b,len(z))
    if count>0:x[b:b+count]+=z[:count]*gain(level)
def cut(x,start,duration,rate=1.):
    z=x[n(start):n(start)+n(duration*rate)]
    return retime(z,rate) if rate!=1 else z.copy()
def load(key,channel=0):
    file=next(RAW.glob(key+'*.mp3')) if key.isdigit() else RAW/key
    x,sr=sf.read(file,always_2d=True)
    raw=x[:,channel]
    return sig.resample_poly(raw,FS,sr)
saiga=load('569309')
field=load('431825')
foley=load('755495')
baffle=load('188499')
moss=load('Mossberg_N_26P.wav')
def transient(x,ms,pre=0.65):
    # Find the first hard edge inside the selected sound, not a later maximum.
    y=cut(x,ms-4.5,10.)
    return ms-4.5+np.argmax(abs(y)>.27*abs(y).max())*1000/FS-pre
def latch(k,closed):
    stamp=([406.,1695.,2616.,3971.] if closed else [191.,1451.,2421.,3760.])[k]
    at=transient(foley,stamp,2.2)
    y=filt(cut(foley,at,41),440,8200,2)
    # A short impact only. The pump travel in the source does not belong to this action.
    y=.8*y+.51*filt(y,550,2700)
    y=envelope(y,[(0,0),(.8,.68),(2,1),(10,.71),(18,.33),(37,0)])
    return scale(y,17)
def sound(i,quiet):
    rate=[1.,.989,1.012,.996][i]
    dur=720 if quiet else 1120
    t=np.zeros(n(dur))
    s=cut(saiga,137.68,dur,rate)
    k=[0,1,2,1][i]
    mt=[786.83,4574.76,7948.08][k]
    under=cut(moss,mt,165,[.995,1.004,.988,1.009][i])
    # Multi-mic approach. Keep the real report centered. Only reflections and
    # a small amount of action noise carry lateral information.
    top=filt(s,390,14100,2)
    low=filt(s,53,313,2)
    mid=filt(s,175,1650,2)
    if quiet:
        # Retain the original firing fingerprint, switch to a shorter pressure
        # envelope and let the two action stops cut through the decay.
        body=scale(low)*.77+scale(mid)*.53+scale(filt(s,800,3040))*.18
        body=envelope(body,[(0,.91),(3,1.26),(15,.93),(34,.47),(68,.21),(110,.105),(206,.068),(420,.026),(670,0)])
        puff=cut(baffle,120.45,200,[1.003,.997,1.013,.989][i])
        can=scale(filt(puff,68,288))+.44*scale(filt(puff,280,1070))+.16*scale(filt(puff,1060,4300))
        can=envelope(can,[(0,.06),(2,1),(12,.97),(29,.62),(47,.23),(93,.068),(159,0)])
        mix(t,0,body,0)
        mix(t,0.42,can,-3.1)
        mix(t,0.,envelope(scale(filt(top,1230,6660)),[(0,.54),(1,.95),(4,.60),(12,.2),(30,.04),(53,0)]),-11.2)
        air=envelope(scale(filt(s,650,4400)),[(0,0),(6,.86),(20,.72),(52,.29),(105,.037),(162,0)])
        mix(t,2.,air,-13.8)
    else:
        # Bring out the pressure edge in the 12K take while retaining its open tail.
        report=.86*scale(top)+.62*scale(low)+.55*scale(mid)
        report=envelope(report,[(0,1.08),(3,1.24),(15,1.),(35,.76),(67,.57),(102,.414),(126,.31),(175,.39),(331,.37),(696,.21),(1060,0)])
        mix(t,0,report,0)
        core=scale(filt(under,48,167,2),42)*.86+scale(filt(under,166,545),42)*.6
        core=envelope(core,[(0,.69),(2,1),(20,.91),(51,.31),(121,0)])
        mix(t,0.08,core,-2.35)
        initial=envelope(scale(filt(under,750,7100),14),[(0,.91),(7,.85),(20,.20),(48,0)])
        mix(t,.08,initial,-4.9)
    # Relative to chamber energy, held constant between open and suppressed.
    t=scale(t,86)
    early=latch(i,False);closed=latch(i,True)
    base=t.copy()
    mech=np.zeros_like(t)
    mix(mech,BOLT-2,early,(-10.2 if quiet else -16.)+[.1,-.2,.25,.0][i])
    mix(mech,LOCK-2,closed,(-8.8 if quiet else -14.2)+[-.4,.25,0.,.1][i])
    t+=mech
    # Field-recorded return. The capsule positions diverge only after the direct attack.
    return_src=filt(cut(field,561.3,860,[1.0,.994,1.008,1.002][i]),118,3650 if quiet else 6100)
    amb=envelope(scale(return_src,70),[(0,0),(8,.48),(23,.82),(72,1.),(156,.77),(219,.49),(382,.32),(558,.11),(819,0)])
    rev=filt(base,170,3100 if quiet else 5810)
    def channel(side):
        a=t+side*mech*.068
        mix(a,(32.2 if side<0 else 39.7)+.68*i,amb,-24.5 if quiet else -15.7)
        for delay,delta,att in [(9.4,1.7,-20.5),(18.3,-3.1,-22.4),(46.8,4.4,-23.7),(86.7,-5.1,-26.3),(121.6,8.2,-29.9),(183.2,-5.7,-33.6)]:
            mix(a,delay+side*delta+i*.18,rev,att-(5.5 if quiet else 0))
        return a
    st=np.column_stack([channel(-1),channel(1)])
    st=filt(st,43 if quiet else 38,17700)
    st=envelope(st,[(0,0),(.12,1.),(dur*.64,1.),(dur-20,0)])
    st=scale(st,86)
    # Smooth peak control only on the highest transients. Keep a common gain
    # across the whole preview and its consecutive shots.
    st=3.3*np.tanh(st/3.3)
    target=-18.1 if quiet else -12.75
    return scale(st,86)*gain(target+[0.,-.27,.04,-.14][i])
shots={k:[sound(i,k=='Suppressed')for i in range(4)] for k in ('Open','Suppressed')}
def line(group,seq,pre=.2,post=.16):
    buf=np.zeros((int((pre+post+max(t for t,i in seq))*FS)+len(shots[group][0]),2))
    for t,i in seq:
        a=round((pre+t)*FS);z=shots[group][i]
        buf[a:a+len(z)]+=z
    return buf
burst=[(i*STEP/FS,j) for i,j in enumerate([2,0,3,1])]
single=[(0.,0)]
grouped=single+[(t+1.66,i)for t,i in burst]
def peak(x):return abs(sig.resample_poly(x,4,1,axis=0)).max()
ceiling=gain(-1.7)
trim=min(1.,ceiling/max(peak(line(g,grouped)) for g in shots),
         ceiling/max(peak(z)for zz in shots.values()for z in zz))
for group in shots:
    shots[group]=[z*trim for z in shots[group]]
def mp3(path,y):
    enc=lameenc.Encoder()
    enc.set_bit_rate(256);enc.set_in_sample_rate(FS);enc.set_channels(2);enc.set_quality(2)
    path.write_bytes(enc.encode((np.clip(y,-1,1)*32767).round().astype('<i2').tobytes())+enc.flush())
def wav(path,x):
    sf.write(path,x,FS,subtype='PCM_24')
meta={}
for group,variants in shots.items():
    for i,s in enumerate(variants):
        nm=f'S12K_R1_{group}_{i+1:02}.wav'
        wav(CAND/nm,s)
        meta[nm]=dict(peak_dbtp=db(peak(s)),active86_dbfs=db(rms(s[:n(86)])),duration=len(s)/FS,sha256=digest(CAND/nm))
    for title,seq in [('Single',single),('Burst',burst),('Demo',grouped)]:
        path=OUT/f'S12K_{group}_{title}'
        z=line(group,seq)
        wav(path.with_suffix('.wav'),z)
        if title=='Demo':mp3(path.with_suffix('.mp3'),z)
# Timed A/B with identical starts and gaps for both banks.
both=np.zeros((n(7770),2))
for tag,ms in [('Open',0),('Suppressed',3980)]:
    z=line(tag,grouped);both[n(ms):n(ms)+len(z)]=z
wav(OUT/'S12K_R1_AB.wav',both)
mp3(OUT/'S12K_R1_AB.mp3',both)
sources={}
for stem in ('569309','188499','431825','755495'):
    p=next(RAW.glob(stem+'*.mp3'))
    sources[p.name]=dict(**read(p.with_suffix('.json')),sha256=digest(p))
p=RAW/'Mossberg_N_26P.wav'
sources[p.name]=read(RAW/'Mossberg_credits.json')
sources[p.name].pop('outputs',None)
manifest=dict(name='Saiga 12K / shot audition 1',status='user audition only',source_files=sources,
              model=None,seed=None,method='deterministic DSP / original field recordings and CC0 sound design / separate action transients',
              unused_scout_files=['148836_2676248-hq.mp3'],sample_rate=FS,bits=24,channels=2,step_ms=STEP*1000/FS,
              timing=dict(track=clock['source'],bolt_ms=BOLT,closure_ms=LOCK),trim_db=db(trim),files=meta,
              references_only=['https://www.youtube.com/watch?v=i0QiAMm6HHM','https://www.youtube.com/watch?v=XP2rMli0qrA&t=521s','https://pole.se/product/saiga-12-12g-solid-slug/'],
              suppressed_is_recording_of_suppressed_saiga=False,installed_in_game=False)
save(SOURCE/'provenance.json',manifest)
save(REC/'manifest.json',manifest)
shutil.copy2(Path(__file__),SOURCE/'compose.py')
print('preview',OUT,'trim',db(trim))
print([(f,d['peak_dbtp'],d['active86_dbfs']) for f,d in meta.items()])
