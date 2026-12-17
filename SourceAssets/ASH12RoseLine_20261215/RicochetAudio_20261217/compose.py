"""RoseLine ricochet audition. No changes to game packages or runtime."""
import json, math, hashlib
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal as dsp

out=Path(__file__).resolve().parent
src=out.parents[1]
cc=src/'HeavyArmorFoley20261201/CC0_Wav48k'
buck=src/'Weapons/Shields/WoodenBuckler/AudioV2_Final/FinalMasters'
inputs={
 'steel':cc/'metal_clanks_rs_fs545547.wav',
 'edge':cc/'metal_scrape_clt_fs830152.wav',
 'plate':cc/'lightmetal_armor_fs506148.wav',
 'air':buck/'S_Shield_Whoosh_01.wav',
 'hit':buck/'S_Shield_BashHit_01.wav',
 'shot':src/'ASH12CameraAudio20260919/S_ASH12_Fire.wav',
 'can':src/'ASH12SuppressedAudio20260920/S_ASH12_Suppressed_01.wav'}
R=48000
def n(ms):return round(ms*R/1000)
def db(x):return 20*math.log10(max(1.e-10,float(x)))
def gain(x):return 10**(x*.05)
def rms(x):return np.sqrt(np.mean(x*x)+1e-15)
def band(x,a,b):
    return dsp.sosfilt(dsp.butter(2,[a,b],btype='bandpass',fs=R,output='sos'),x)
def smooth(t):
    a=np.clip(t,0,1)
    return a*a*(3-2*a)
def window(t,length,on=.5,off=10):
    return smooth(t/on)*smooth((length-t)/off)
def truepeak(x):return np.max(np.abs(dsp.resample_poly(x,4,1,axis=0)))
def limit(x,ceiling=-2):
    return x*min(1.,gain(ceiling)/truepeak(x))
def meter(x):
    # Gate by the strongest 10 ms of the layer to keep thin metal transients present.
    e=x[:len(x)//480*480].reshape(-1,480)
    return np.sqrt(np.max(np.mean(e**2,axis=1))+1.e-12)
def active(x):
    lo=band(x,65,11000); hi=band(x,1400,11000)
    return (rms(lo[:n(150)])**2+1.4*rms(hi[:n(150)])**2)**.5
def load(p):
    with sf.SoundFile(p) as s:
        y=s.read(min(len(s),int(23*s.samplerate)),always_2d=True).mean(1)
        if s.samplerate!=R:y=dsp.resample_poly(y,R,s.samplerate)
        return y
samples={k:load(p) for k,p in inputs.items()}
def make(key,variant):
    seed=170450+ord(key)*11+variant
    rng=np.random.default_rng(seed)
    jitter=[1.,1.034,.973][variant]
    dur={'A':325,'B':380,'C':276,'D':355,'E':345}[key]
    x=np.zeros(n(dur))
    def layer(y,at,level):
        i=n(at);m=min(len(x)-i,len(y))
        if m>0:x[i:i+m]+=y[:m]*(gain(level)/max(meter(y),1.e-7))
    def cut(source,start,rate,endrate,ms,at,level,a,b,rise=.45,fall=55):
        t=np.arange(n(ms))/R*1000
        rate*=jitter;endrate*=jitter
        pos=start*48+48*(rate*t+.5*(endrate-rate)*t*t/ms)
        y=samples[source]
        z=np.interp(pos,np.arange(len(y)),y,left=0,right=0)
        z=band(z,a,b)*window(t,ms,rise,min(ms*.47,30))*np.exp(-np.maximum(0,t-rise)/fall)
        layer(z,at,level)
    def air(at,ms,level,hz,top,rise,fall):
        t=np.arange(n(ms))/48
        y=band(rng.normal(size=len(t)),hz,top)
        layer(y*window(t,ms,rise,ms*.23)*np.exp(-np.maximum(0,t-rise)/fall),at,level)
    def resonance(at,freq,length,level,shift,decay):
        # Inharmonic short metal modes, with the short bright partials dying first.
        t=np.arange(n(length))/R
        v=np.zeros_like(t)
        for j,(ratio,power) in enumerate(zip((1,1.438,2.196,3.117,4.206),(1,.59,.39,.23,.11))):
            f=freq*jitter*ratio*rng.uniform(.99,1.01)
            phase=2*math.pi*f*(t+shift*.032*(1-np.exp(-t/.032)))
            v+=power*np.sin(phase+rng.uniform(-.75,.75))*np.exp(-t*(1+.31*j)/(decay*.001))
        layer(v*window(t*1000,length,.7,18),at,level)
    def weight(ms,hz,level):
        t=np.arange(n(ms))/R
        v=np.sin(math.tau*(t*hz*jitter+1.15*(1-np.exp(-t/.008))))*np.exp(-t/(ms*.00023))
        layer(v*window(t*1000,ms,.65,16),1.5,level)
    if key=='A':
        # Steel strike, spall and the compact slicing exit.
        cut('steel',[13820.8,2725.8,13820.6][variant],1.06,.88,127,0,-3,310,11200)
        cut('hit',38.4,1.24,1.01,122,.3,-2,72,730)
        cut('steel',12156.9,.93,.72,89,6.2,-8.6,1180,9000)
        cut('edge',1759,1.29,.81,107,11,-12.3,1880,9300,6,36)
        cut('air',57,1.87,1.13,111,2,-9.5,390,5100,13,53)
        weight(134,99,-5)
        air(.2,37,-8,1700,11300,.28,7)
        resonance(7,1418,194,-13,.128,44)
    if key=='B':
        # Heavy low-mid slam with a dark pair of ringing plates.
        cut('hit',40.9,.886,.76,173,0,-1.5,52,1850)
        cut('plate',21441,.77,.71,125,1,-4,92,4460)
        cut('steel',[668.9,2725.6,668.7][variant],.71,.57,177,3,-5.3,175,4710)
        cut('steel',4185,1.08,.97,97,0,-7.3,1700,11100)
        cut('air',73,1.26,.85,161,16,-10,198,2200,8,59)
        weight(186,72,-4)
        resonance(4,579,222,-12,.055,55)
        air(.3,63,-7,950,9700,.35,10)
    if key=='C':
        # Hard thin edge, a close air crack and a fast, dry exit.
        cut('steel',[4184.7,12156.7,4185.2][variant],1.10,.98,79,0,-4,750,11200)
        cut('hit',41.7,1.66,1.35,79,.4,-2.5,95,1780)
        cut('edge',9791.5,.95,.64,71,3,-8,1600,9700)
        cut('air',73,2.29,1.36,91,2,-4,700,5800,7,48)
        weight(103,128,-6.7)
        air(.1,52,-7.4,2320,13500,.27,7)
        air(8,91,-9.5,720,3800,12,39)
        resonance(2,1830,118,-14,.113,23)
    elif key=='E':
        # The impulse excites a spray of close upper partials, then breaks into air.
        # A continuous, non-harmonic metal shear is audible in the gap before hop two.
        cut('steel',[13820.6,2725.45,13820.3][variant],1.14,1.05,70,0,-4.5,540,10500)
        cut('hit',40.35,1.39,1.08,115,.2,-2.3,83,1100)
        cut('steel',12156.8,.813,.72,115,2,-6,900,7700)
        weight(134,98,-4.5)
        air(.15,43,-6.2,1550,12200,.45,7)
        cut('air',56,1.67,.81,171,8,-7.2,410,5600,31,85)
        t=np.arange(n(203))/R
        scrape=np.zeros_like(t)
        # Dense, slightly beating resonances with a fast formant sweep.
        for j in range(30):
            f=rng.choice([1140,1710,2780,3820,5150],p=[.23,.31,.25,.14,.07])*rng.uniform(.941,1.063)*jitter
            fall=rng.uniform(.046,.078)
            phase=math.tau*f*(t+.44*fall*(1-np.exp(-t/fall)))
            wobble=.22*np.sin(650*t+rng.uniform(0,6.28))
            scrape+=np.cos(phase+float(rng.uniform(0,6.28))+wobble)*np.exp(-t*rng.uniform(6,10))
        z=window(t*1000,203,17,65)
        layer(scrape*z,9,-6.0)
        y=samples['edge']
        pos=48*1760+R*(.46*t+1.9*.044*(1-np.exp(-t/.044)))
        grain=np.interp(pos,np.arange(len(y)),y)
        layer(band(grain,1000,9850)*z*np.exp(-t/.086),13,-7.0)
        air(19,179,-10,2100,8200,29,64)
        resonance(21,1098,240,-16,.17,73)
    else:
        # Dense pressure pulse, magnet-like clamping snap and a short pink-metal shimmer.
        cut('steel',2725.9,.91,.86,99,0,-5,217,8900)
        cut('hit',40.4,1.1,.89,145,.2,-2,75,1230)
        cut('plate',21440.8,1.52,1.04,106,11,-8.3,500,7600)
        cut('edge',[2415,9791,1763][variant],.82,.63,155,10,-10,1500,7500,3.0,55)
        cut('air',59,1.38,.84,159,12,-7,240,4100,19,68)
        weight(155,87,-5.6)
        air(.3,64,-6,1070,12300,.32,11)
        resonance(5,905,195,-12.4,.083,52)
        resonance(16,2187,196,-16,.052,48)
    # Short irregular early reflections, no obvious musical delay or cartoon whistle.
    direct=x.copy()
    for i,dt in enumerate((8.4,14.7,23.5,35,48,68,89,121)):
        offset=n(dt+rng.uniform(-.8,.8))
        x[offset:]+=band(direct,200,7100-510*i)[:-offset]*gain(-16-i*1.85)*(-1 if i%3==1 else 1)
    x=band(x,42,14500)
    x=.78*np.tanh(x*(.49/meter(x)))+.22*np.tanh(x*(1.12/meter(x)))
    x*=window(np.arange(len(x))/48,dur,.19,49)
    return x,seed
def metrics(x):
    a=np.abs(x); m=np.where(a>max(a)*.04)[0]
    f=np.fft.rfftfreq(len(x),1/R); p=np.abs(np.fft.rfft(x))**2
    return dict(duration_ms=round(len(x)/48,1),peak_dbtp=round(db(truepeak(x)),2),rms_db=round(db(rms(x)),2),
        onset_ms=round(m[0]/48,3),high_above_6k_percent=round(100*sum(p[f>6000])/sum(p),2))
def write(p,x,depth='PCM_24'):
    p.parent.mkdir(exist_ok=True,parents=True)
    sf.write(p,x,R,subtype=depth)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
folder=out/'Candidates'
pr=out/'Audition'
mixes={k:[make(k,i) for i in range(3)] for k in 'ABCDE'}
target=min([gain(-17.8)]+[active(x)*gain(-2)/truepeak(x) for bank in mixes.values() for x,_ in bank])
credits=json.loads((cc.parent/'provenance.json').read_text(encoding='utf-8-sig'))
sources={}
for k,p in inputs.items():
    data=dict(path=p.relative_to(src.parent).as_posix(),sha256=sha(p))
    if p.parent==cc:
        rec=next(s for s in credits['sources'] if str(s['freesound_id']) in p.name)
        data.update(license=rec['license'],url=rec['page_url'],title=rec['title'])
    elif p.parent==buck:
        bank=json.loads((buck.parent/'provenance.json').read_text(encoding='utf-8-sig'))
        rec=next(s for s in bank['entries'] if p.stem==s['asset_name'])
        data.update(license=rec['license_status'],record=(buck.parent/'provenance.json').relative_to(src.parent).as_posix())
    else:
        data.update(license='User supplied ASH-12 recording and its project derivative. Internal audition only.',role='context only')
    sources[k]=data
record=dict(feature='RoseLine ricochet V4 trigger audition',rate=R,bits=24,model_id=None,method='local multitrack foley and procedural sound design',sources=sources,variants={},ue_imported=False)
def pair(snd,ms,x,level=0,pan=0):
    start=n(ms)
    snd[start:start+len(x)]+=x[:,None]*gain(level)*np.array([np.sqrt(1-pan),np.sqrt(1+pan)])
def silence(ms):return np.zeros((n(ms),2))
shots={}
for name in ('shot','can'):
    x=samples[name]
    shots[name]=limit(x*target/active(x))
def context(bank,name):
    snd=silence(1180)
    pair(snd,100,shots[name],0,0)
    pair(snd,232,bank[0],-2.5,-.24)
    pair(snd,462,bank[1],-4.5,.28)
    return snd
preview={}
for k,bank in mixes.items():
    variants=[]
    for i,(x,seed) in enumerate(bank):
        x=x*target/active(x)
        path=folder/f'Rose_{k}_{i+1:02}.wav'
        write(path,x)
        variants.append(x)
        record['variants'][path.name]=dict(seed=seed,**metrics(x))
    s=silence(1030)
    pair(s,100,variants[0])
    both=silence(1100)
    pair(both,100,variants[1],0,-.23)
    pair(both,330,variants[2],-2,.27)
    preview[k]=dict(solo=s,chain=both,fire=context(variants,'shot'),can=context(variants,'can'))
safety=min(1.,gain(-2.0)/max(truepeak(s) for group in preview.values() for s in group.values()))
segments=[]
for k,clips in preview.items():
    for title,clip in clips.items():write(pr/f'{k}_{title}.wav',clip*safety,'PCM_16')
    one=np.vstack((clips['solo'],clips['chain'],clips['fire'],silence(440)))*safety
    write(pr/f'{k}.wav',one,'PCM_16')
    segments.append(one)
write(pr/'RoseLine_ABCD.wav',np.vstack(segments[:4]),'PCM_16')
write(pr/'RoseLine_ABCDE.wav',np.vstack(segments),'PCM_16')
record['reel']={'order':'ABCDE','seconds_per_design':3.75,'hop_gap_ms':230,'second_hop_db':-2,'mix_gain':safety,'timing_ms':[100,1130,1360,2230,2362,2592],'source':'offline timing mockup, not in-game recording'}
(out/'provenance.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
print('active level',round(db(target),1),'reel gain',round(db(safety),1))
for k,values in record['variants'].items():
    if k.endswith('01.wav'):print(k,values)
