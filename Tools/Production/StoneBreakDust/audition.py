"""Audition-only stone Foley. No existing recordings, SoundWaves or cues are modified."""
import numpy as np, soundfile as sf
from scipy import signal
from pathlib import Path
from fractions import Fraction
import hashlib,sys,json
proj=Path(__file__).resolve().parents[3]
store,review=map(Path,sys.argv[1:3])
dest=store/'Candidates'
dest.mkdir(exist_ok=True,parents=True)
mix=review/'Listen'
mix.mkdir(exist_ok=True,parents=True)
R=48000
src=proj/'SourceAssets'
siege=src/'HillsVillageHighWall20261120/SiegeAudioColab20261126/B4_TrebImpactDebris/Candidates'
refs={}
audio={}
def source(k,path,rights):
    path=path.resolve()
    wave,sr=sf.read(path,always_2d=True)
    x=wave.mean(axis=1)
    audio[k]=signal.resample_poly(x,R,sr) if sr!=R else x
    refs[k]=dict(path=str(path.relative_to(proj)),rights=rights,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
source('ring',src/'ForgeInteraction20260927/ForgeHammerImpact.wav','Project forge contact. Inherit original source terms.')
for k in ('gravel','stone01'):
    source(k,src/('FreeFootsteps20260913/Wav/S_'+k+'.wav'),'CC0, see FreeFootsteps20260913/README.md')
for k in range(3):
    source('chip'+str(k),src/('SurfaceImpacts20260914/Impact_Stone_'+str(k)+'.wav'),'FPSGAME original transients. See CREDITS.md')
for k in (1,3):
    source('fall'+str(k),siege/f'B4_TrebImpactDebris_0{k}_s740{k}.wav','Project MMAudio large_44k_v2, MIT, seed '+str(7400+k))
def bpf(x,lo,hi):
    return signal.sosfilt(signal.butter(3,(lo,hi),btype='bandpass',fs=R,output='sos'),x)
def norm(x):
    return x/max(1.e-7,abs(x).max())
def fade(x,a=.00035,b=.02):
    n=len(x)
    return x*np.minimum(1,np.arange(n)/max(1,a*R))*np.minimum(1,np.arange(n)[::-1]/max(1,b*R))
def blank(sec):return np.zeros(round(sec*R))
def put(buf,x,t,g):
    k=round(t*R)
    n=min(len(buf)-k,len(x))
    if n>0:buf[k:k+n]+=x[:n]*g
def lay(y,k,t,g,pitch=1.,lo=90,hi=15000,offset=0.,length=1.,decay=0.,soft=.00045):
    x=audio[k][round(offset*R):round((offset+length)*R)]
    f=Fraction(1/pitch).limit_denominator(120)
    x=signal.resample_poly(x,f.numerator,f.denominator)
    x=norm(bpf(x,lo,hi))
    if decay:x*=np.exp(-np.arange(len(x))/(decay*R))
    put(y,fade(x,soft,min(.033,.18*len(x)/R)),t,g)
def air(y,amt,salt):
    # Sparse early reflections and filtered diffuse radiation, no tonal oscillator.
    rng=np.random.default_rng(salt)
    ir=blank(.26)
    for t,g in ((.012,.59),(.023,-.36),(.041,.32),(.064,-.22),(.097,.14)):
        ir[round((t+rng.uniform(0,.004))*R)]=g
    noise=bpf(rng.normal(size=len(ir)),420,5400)
    ir+=fade(noise,.029,.03)*np.exp(-np.arange(len(ir))/(.054*R))*.041
    return y+amt*signal.fftconvolve(bpf(y,220,7600),ir)[:len(y)]
def finish(y,db,tail,drive):
    y=norm(bpf(y,46,16400))
    y=np.tanh(y*drive)
    return norm(fade(y,.00036,tail))*10**(db/20)
def stones(y,times,level,seed,heavy):
    r=np.random.default_rng(seed)
    for i,t in enumerate(times):
        key,off,span=r.choice(5),0,.1
        key,off,span=[('gravel',.078,.06),('stone01',0.,.103),('gravel',.171,.126),('fall3',.154,.074),('chip2',0.,.07)][int(key)]
        lay(y,key,t,level*r.uniform(.61,1.)*.90**i,r.uniform(.50,1.04) if heavy else r.uniform(.79,1.63),r.uniform(170,790),12500,off,span,.069)
def impact(i):
    y=blank([.59,.57,.40,.765][i])
    pitch=[1.06,.79,1.25,.94][i]
    lay(y,'stone01',.001,[.82,.86,.57,.60][i],pitch*.92,100,11600,0,.148)
    lay(y,'chip'+str(i%3),.003,[.69,.49,.87,.54][i],pitch,[180,90,290,180][i],14800,0,.144)
    lay(y,'fall3',.006,[.54,.80,.39,.47][i],pitch*.8,65,[2600,1350,4700,2700][i],0.,.082,.066)
    lay(y,'ring',.001,[.48,.22,.25,.60][i],pitch,[910,680,1600,1000][i],[9400,6200,10800,12000][i],.122,[.38,.28,.18,.57][i],[.102,.071,.047,.165][i])
    lay(y,'gravel',.015,[.19,.21,.34,.14][i],pitch,880,13600,.037,.23,.125,.006)
    if i==1:lay(y,'fall1',.008,.47,.99,53,390,.096,.165,.058)
    if i==3:lay(y,'ring',.009,.29,1.27,2400,8900,.129,.39,.19,.008)
    stones(y,[[.064,.157,.239],[.086,.206],[.041,.095,.144,.191],[.055,.16,.272,.352]][i],[.16,.21,.22,.14][i],183+i,i==1)
    return finish(air(y,[.085,.068,.04,.15][i],i+1),-4.1,.088,1.55)
def fracture(i,hit):
    r=np.random.default_rng(270+i)
    y=blank([1.54,1.91,1.26,1.88][i])
    put(y,norm(hit),0,.58)
    lay(y,'fall1',.006,[.93,1.,.49,.69][i],[1.25,.84,1.38,1.1][i],60,[8500,4500,5800,7700][i],.096,.79,[.38,.51,.24,.24][i])
    lay(y,'fall3',.013,[.9,.61,.94,.76][i],[.97,.65,1.19,.93][i],72,10800,0,.324,.17)
    lay(y,'stone01',.026,.68,[.68,.42,.97,.57][i],88,4100,0,.153)
    if i==1:lay(y,'fall1',.149,.51,.61,60,1950,.109,.63,.34)
    if i==2:lay(y,'gravel',.004,.76,1.32,600,12600,.048,.28,.26)
    if i==3:lay(y,'ring',.021,.38,.87,1450,7500,.127,.45,.19)
    for j in range([3,3,5,4][i]):
        lay(y,'gravel',.045+j*.123+r.uniform(0,.051),[.49,.36,.52,.55][i]*.78**j,r.uniform(.48,1.1),180,11500,0,.466,.275,.025)
    rolls=[[.083,.14,.28,.347,.46,.536,.614,.790,.906,1.038,1.237],
           [.082,.175,.276,.413,.49,.643,.733,.912,1.113,1.246,1.52],
           [.083,.127,.173,.216,.247,.32,.44,.51,.564,.79,.917],
           [.086,.133,.24,.392,.481,.542,.584,.738,.855,1.04,1.16,1.35,1.495]]
    stones(y,rolls[i],[.51,.57,.48,.62][i],735+i,i in [0,1])
    for j,t in enumerate([[.286,.538,.837],[.364,.647,1.03],[.213,.395,.57],[.339,.505,.708,.936,1.31]][i]):
        lay(y,'stone01',t,.33*.72**j,[.6,.44,.85,.65][i]*(1+.073*j),88,4500,0.,.159,.11)
        lay(y,'gravel',t+.022,.26*.72**j,r.uniform(.65,1.03),350,10600,.067,.25,.14)
    return finish(air(y,[.13,.20,.08,.16][i],108+i),-1.8,.151,1.65)
def save(file,x):
    sf.write(file,x,R,subtype="PCM_24")
info={}
allparts=[]
for i,letter in enumerate('ABCD'):
    hit=impact(i);last=fracture(i,hit)
    for event,x in [('Hit',hit),('Break',last)]:
        key=letter+'_'+event
        save(dest/(key+'.wav'),x)
        info[key]=dict(seconds=round(len(x)/R,4),peak_db=round(float(20*np.log10(abs(x).max())),2),rms_db=round(float(10*np.log10(np.mean(x*x))),2))
    demo=blank(3.84)
    put(demo,hit,.32,1)
    put(demo,last,1.48,1)
    save(mix/(letter+'.wav'),demo)
    allparts.append(demo[:round(3.52*R)])
save(review/'ABCD.wav',np.concatenate(allparts))
(store/'provenance.json').write_text(json.dumps(dict(rate=R,bits=24,stage='audition candidates only',method='layered local Foley',sources=refs,candidates=info,hit_seconds=.32,break_seconds=1.48),indent=2),encoding='utf8')
print('Audition files',list(info))
