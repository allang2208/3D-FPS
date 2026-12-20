"""Build spatial mono effects from project recordings. 48 kHz / 24-bit PCM.
Each file represents exactly one cancellable event, not a baked soundtrack."""
from pathlib import Path
import os,json,hashlib,shutil
import numpy as np
from scipy import signal as sig
from scipy.ndimage import gaussian_filter1d
import soundfile as sf
r=Path(os.environ['SW_DIR']); src=Path(os.environ['SW_PROJ'])/'SourceAssets'
o=r/'Original';m=r/'Masters';F=48000
rng=np.random.default_rng(228174)
bank={};sources={}
def read(name,file,ue=None):
 if not file.exists():raise FileNotFoundError(file)
 if file.parent!=o:shutil.copyfile(file,o/file.name)
 x,fs=sf.read(file,always_2d=True);x=x.mean(1)
 if fs!=F:x=sig.resample_poly(x,F,fs)
 sources[name]={'origin':ue or str(file),'copy':file.name,'sha256':hashlib.sha256(file.read_bytes()).hexdigest()}
 bank[name]=x-x.mean()
for tag,k in [('Draw','Draw'),('Release','Release'),('Nock','Nock'),('Feather','TakeArrow')]:
 read(tag,src/'BowAudioStillNorth20260926/Wav'/('S_Bow_'+k+'.wav'))
for tag,k in [('Chain','chainmail_metal_fs740037'),('Chink','armor_chinks_fs707667'),('Press','armour_straps_fs805470')]:
 read(tag,src/'HeavyArmorFoley20261201/CC0_Wav48k'/(k+'.wav'))
for k in ['Metal_0','Stone_1','Stone_2','Dirt_1']:
 read(k,src/'SurfaceImpacts20260914'/('Impact_'+k+'.wav'))
read('Hammer',src/'ForgeInteraction20260927/ForgeHammerImpact.wav')
read('Fire',src/'StarMarrowChargeAudio20261104/Audio/S_StarMarrow_FlameLoop.wav')
for k,a in [('Burn','S_MeteorBurn'),('Land','S_MeteorLand'),('Cast','S_FireMagicCast'),('Blast','S_FireballImpactLayered')]:
 read(k,o/(a+'.wav'),'/Game/Skills/'+('Fireball/ImpactRealistic20260914/' if k=='Blast' else 'FireMagic20260921/')+a)
def filt(x,low,high):
 return sig.sosfilt(sig.butter(2,[low,high],fs=F,btype='bandpass',output='sos'),x)
def env(x,nodes):
 return x*np.interp(np.linspace(0,1,len(x)),*zip(*nodes))
def norm(x):return x/(1e-9+max(abs(x.min()),abs(x.max())))
def layer(k,amp=1,pitch=1,delay=0,offset=0,length=None,lo=60,hi=15500,reverse=False,shape=None,peak=False):
 x=bank[k]
 if peak:offset=max(0,np.argmax(abs(x))/F-offset)
 x=x[int(offset*F):];x=x[:int((length or 10)*pitch*F)]
 if reverse:x=x[::-1]
 return add(filt(np.interp(np.arange(0,len(x),pitch),np.arange(len(x)),x),lo,hi),amp,delay,shape)
def add(x,amp=1,delay=0,shape=None):
 if shape:x=env(x,shape)
 n=len(x);t=np.arange(n)/F
 x=x*np.minimum(1,t/.0012)*np.minimum(1,(n/F-t)/.020)
 return np.pad(amp*norm(x),(int(delay*F),0))
def rush(sec,amp,delay,low,high,peak=.38,width=.22,fall=True):
 t=np.arange(int(F*sec))/F
 y=rng.normal(size=len(t))
 x=np.zeros_like(y)
 for i in range(9):
  q=i/8
  hz=low*(high/low)**q
  weight=np.exp(-((t/sec-(1.-q if fall else q))/.21)**2)
  x+=norm(filt(y,.62*hz,1.6*hz))*weight
 return add(x*np.exp(-((t/sec-peak)/width)**2),amp,delay)
def modes(freqs,sec,amp,delay,loss=4.,bend=0):
 t=np.arange(round(F*sec))/F;y=np.zeros_like(t)
 for j,f in enumerate(freqs):
  a=np.exp(-(loss+j*.47)*t/sec)/(1+j*.62)
  y+=a*np.sin(2*np.pi*f*(t+bend*(1.-np.exp(-22*t))/22))
 return add(y,amp,delay)
def thump(amp,d=0):return modes([67,101,169],.39,amp,d,6.,1.42)
def wire(sec,amp,delay,base=180):
 # A lightly damped inharmonic string whose tension increases under the hand.
 t=np.arange(int(F*sec))/F;u=t/sec
 x=np.zeros_like(t)
 for n in range(1,10):
  f=base*n*np.sqrt(1+.0008*n*n)
  phase=f*(.65*t+.36*t*u+.004*np.sin(t*23)/23)
  x+=np.sin(2*np.pi*phase+.14*n)/(n**.78)
 return add(x,amp,delay,[(0,0),(.27,.18),(.72,.73),(.91,1),(1,0)])
recipes={}
def master(role,seconds,*layers,tail=.11):
 n=round(seconds*F);x=np.zeros(n)
 for l in layers:x[:min(n,len(l))]+=l[:n]
 # Short early reflections from the stone court, kept below the direct transient.
 wet=np.zeros_like(x)
 for d,g in [(.022,.23),(.046,.18),(.067,.12),(.094,.09)]:
  i=round(d*F);wet[i:]+=x[:-i]*g
 ir=rng.normal(size=round(.53*F));ir[:round(.042*F)]=0
 ir=filt(ir,140,5180)*np.exp(-np.arange(len(ir))/(F*.107))
 wet+=sig.fftconvolve(x,ir/np.linalg.norm(ir))[:n]
 x=filt(x+tail*wet,45,17400)
 x*=np.minimum(1,np.arange(n)[::-1]/(.075*F))
 rms=np.sqrt(np.mean(x*x));x=np.tanh(.175*x/(rms+1.e-9))
 x=norm(x)*.80
 x+=(rng.random(n)-rng.random(n))/(2**23)
 name='S_SW_'+role
 sf.write(m/(name+'.wav'),x,F,subtype='PCM_24')
 recipes[role]={'asset':name,'seconds':seconds,'layers':len(layers)}
up=[(0,.02),(.34,.27),(.86,1),(1,.41)]
surge=[(0,.02),(.07,.91),(.4,.84),(.75,.99),(1,.08)]
master('Thread',.89,layer('Draw',.86,1.36,0,.19,.73,230,10100,shape=up),
 layer('Feather',.42,1.26),layer('Press',.33,1.15,.19,.07,.41,peak=True),
 wire(.65,.125,.068,196),rush(.76,.13,.01,460,4800,.58,.32,False))
master('Taut',.66,layer('Release',.76,1.22,.143,0,.33,130),layer('Draw',.48,1.08,0,.94,.19,195),
 wire(.19,.24,0,250),modes([374,763,1164,1967,2953],.455,.29,.171,4.4,.28),
 layer('Chain',.25,1.21,.137,.045,.23,440,11000,peak=True))
master('Plumb',.88,layer('Chink',.29,.90,0,.055,.21,peak=True),
 modes([522,787,1267,2296,3191],.85,.47,.019,3.),layer('Metal_0',.32,1.36),tail=.18)
master('Sweep',1.34,rush(1.29,.55,0,92,2980,.40,.42),layer('Cast',.42,.72,.02,0,1.23,75,1650,shape=surge),
 layer('Land',.44,.6,0,.072,.94,51,1280),layer('Release',.38,.65),thump(.46,.025),
 layer('Dirt_1',.24,.44,.31),layer('Stone_2',.17,.51,.59),layer('Draw',.11,.81,.3,.15,.91,350,3100,True))
master('Lock',.40,layer('Nock',.61,1.42),modes([914,1459,2918],.34,.20,.023,5.),layer('Metal_0',.28,1.78))
master('Needle',.254,rush(.216,.55,0,512,5720,.57,.29),layer('Release',.61,1.87),modes([1470,2941],.193,.095,0,2.5,.81))
master('Pin',.93,layer('Stone_1',.97),layer('Hammer',.95,1.48,.002,.012,.46,148,12600,peak=True),
 layer('Metal_0',.62,.83,.009),layer('Stone_2',.44,.71,.029),thump(.67,.003),
 modes([619,1164,2277,3761,6105],.79,.24,.008,4.3,.09),
 *[layer('Dirt_1',.17/(i+1)**.39,1.2+.19*i,q,0,.104,750) for i,q in enumerate([.043,.087,.135,.212,.32])],tail=.16)
master('Knot',.74,layer('Chain',.42,1.46,0,.10,.43,530,13400,peak=True),
 modes([391,772,1223],.69,.27,.013,3.6,.16),wire(.56,.10,.026,136))
master('Sever',.54,layer('Release',.81,1.88),layer('Chain',.59,1.37,0,.035,.26,peak=True),
 modes([415,837,1712],.46,.29,.006,6.,.64),rush(.35,.37,.016,220,4720))
master('Reel',.75,layer('Release',.86,.72),layer('Draw',.49,1.8,0,.07,.47,150,9840,True),
 rush(.52,.74,0,93,5770,.24,.26),layer('Chink',.47,.72,.095,.095,.53,240,13500,peak=True),
 layer('Land',.44,.83,.088,.093,.37,55,900),thump(.76,.099),modes([243,752],.44,.13,.012,5.4,1.15))
master('Kindle',1.15,layer('Fire',.64,.84,0,.33,1.12,130,9400,shape=up),
 layer('Burn',.74,1.23,.04,.48,1.,80,5700,True,up),rush(.98,.39,.07,112,2110,.67,.37,False))
master('Burst',1.04,layer('Blast',1.,.91,0,.216,.92,63,14200),layer('Land',.68,.76,0,.114,.94,55,4500),
 thump(.93,.028),layer('Fire',.51,1.23,.062,1.03,.69),layer('Stone_1',.3,.62,.004),rush(.58,.41,.02,72,2900,.36,.3),tail=.16)
master('Wall',2.56,layer('Burn',.92,.78,0,.34,2.48,64,10900,shape=surge),layer('Fire',.72,1.11,.024,2.16,2.41,111,15500,shape=surge),
 layer('Fire',.56,.56,.04,.5,2.38,60,2200,shape=surge),rush(2.44,.28,0,68,785,.42,.47),
 *[layer('Blast',.24,.7+j*.08,q,.31,.40,180,6600) for j,q in enumerate([.17,.68,.92,1.35,1.81])])
master('Embers',.63,layer('Fire',.77,1.4,0,1.41,.56,380),layer('Dirt_1',.36,1.2,.046),layer('Stone_2',.26,1.45,.156))
master('Spark',.49,layer('Fire',.47,1.59,.0,.085,.43,120),wire(.37,.095,.016,133),layer('Feather',.31,.81))
master('Cast',.67,layer('Cast',.74,1.34,0,.061,.57),layer('Fire',.44,1.2,0,1.47,.56),rush(.51,.54,0,93,2770,.25,.28),thump(.5))
(r/'provenance.json').write_text(json.dumps(dict(sources=sources,roles=recipes,sr=F,bits=24,mono=True,method='Project Foley and existing licensed effects, original DSP layers. Existing source rights apply. No external generation.',seed=228174),indent=2))
print(len(recipes),'spatial masters')
