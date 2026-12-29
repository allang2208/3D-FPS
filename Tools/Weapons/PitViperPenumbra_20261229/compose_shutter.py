"""Regenerate the selected shutter J only. Usage: compose_shutter.py <LockPulse source> <review root>."""
import sys
import json
import hashlib
from pathlib import Path
from functools import lru_cache

import numpy as np
import soundfile as sf
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfilt, resample_poly

from shutter_source import RATE as R, protect, add
from shutter_source import CC0, SOURCES, PROJECT, read_piece

ARMOR = SOURCES/'HeavyArmorFoley20261201/CC0_Wav48k'
# Source window, seconds. Short attacks are subsequently seated relative
# to the recorded transient, rather than the first sample of the slice.
CUES = {
    'select':(CC0/'AR-15/D_19.wav',.324,.14),
    'detent':(CC0/'AR-15/D_20.wav',.366,.16),
    'leaf':(CC0/'AK-47/C_15.wav',1.904,.20),
    'blade':(CC0/'AK-47/C_15.wav',3.064,.18),
    'lock':(CC0/'AR-15/D_13.wav',1.224,.23),
    'click':(CC0/'PPSh/P_0.wav',4.745,.12),
    'foils':(ARMOR/'armor_chinks_fs707667.wav',71.775,.22),
    'spring':(ARMOR/'small_metal_scr_fs872051.wav',205.650,.100),
    'spin':(ARMOR/'small_metal_scr_fs872051.wav',210.865,.090),
    'dogB':(ARMOR/'metal_clanks_rs_fs545547.wav',4.165,.075),
    'dogC':(ARMOR/'metal_clanks_rs_fs545547.wav',2.705,.070),
}

def band(x,lo,hi):
    return sosfilt(butter(2,[lo,hi],btype='bandpass',fs=R,output='sos'),x,axis=0)

def focus(x,ms):
    p=uniform_filter1d(np.mean(x*x,axis=1),round(R*ms/1000),mode='constant')
    return np.sqrt(p.max()+1e-14)

@lru_cache(maxsize=96)
def sample(key):
    file,start,length=CUES[key]
    return read_piece(file,start,length)

class Scene:
    def __init__(self,style,stage,variation,duration):
        self.data=np.zeros((round(duration*R),2))
        self.rng=np.random.default_rng(612291+ord(style)*47+stage*13+variation)
        self.var=variation
        self.moves=[]

    def lay(self,x,start,level,pan=0):
        x=x/focus(x,12)
        x=x*np.sqrt([1-pan,1+pan])
        add(self.data,x,start,10**(level/20))

    def tap(self,name,at,level,speed,lo,hi,length,pan=0):
        # Keep a few milliseconds of the actual approach at every contact.
        speed*=1 if self.var==0 else self.rng.uniform(.951,1.052)
        s=band(resample_poly(sample(name),100,round(100*speed),axis=0),lo,hi)
        p=uniform_filter1d(np.mean(s*s,axis=1),int(R*.0026))
        peak=int(np.argmax(p))
        lead=min(peak,int(.005*R),round(at*R))
        z=s[peak-lead:peak+round(length*R)].copy()
        t=np.arange(len(z))/R
        edge=np.minimum(1,t/.00055)*np.sin(np.minimum(1,(t[-1]-t)/min(.022,length*.48))*np.pi/2)**2
        self.lay(z*edge[:,None],at-lead/R,level,pan)
        self.moves.append([name,round(at*1000,2),level,round(speed,3)])

    def movement(self,name,start,end,level,lo,hi,reverse=False,pan=0):
        x=sample(name)
        n=round((end-start)*R)
        u=np.linspace(0,1,n)
        k=np.linspace(0,1,len(x))
        # Time-fit metal friction to the exact travel of the mechanism.
        y=np.column_stack([np.interp(u,k,a) for a in x.T])
        if reverse:y=y[::-1]
        g=np.sin(np.pi*u)**.78
        if reverse:g*=.25+u
        self.lay(band(y,lo,hi)*g[:,None],start,level,pan)
        self.moves.append([name,'travel',start,end,level])

    def finish(self,stage):
        t=np.arange(len(self.data))/R
        self.data*=np.minimum(1,(t[-1]-t)/.033)[:,None]**2
        goal=10**([-14.,-12.6,-10.4][stage-1]/20)
        return protect(self.data*(goal/focus(self.data,45)))

def shutter(n,v):
    # J: iris leaf / opposing blade pair / sprung shutter and tiny reset.
    s=Scene('J',n,v,[.165,.226,.309][n-1])
    s.tap('select',.006,-2,1.19,830,12400,.047,-.13)
    s.tap('dogC',.008,-7,1.34,230,1900,.046)
    if n==1:
        s.movement('spring',.008,.047,-12,1800,11200)
        s.tap('leaf',.038,-5,1.43,1650,11600,.042,.18)
    elif n==2:
        s.movement('spin',.004,.069,-9,1350,10100,False,.19)
        s.tap('blade',.055,-1,1.16,780,12000,.075,.23)
        s.tap('detent',.064,-6,1.33,350,5400,.044,-.08)
    else:
        s.movement('foils',.009,.122,-9,1100,9900,False,-.18)
        s.tap('blade',.042,-5,1.24,1250,11000,.041,.12)
        s.tap('click',.115,-5,1.32,1600,12700,.038,-.21)
        s.tap('lock',.127,0,1.12,240,9450,.091)
        s.tap('dogB',.129,-3,1.13,140,2040,.052)
        s.tap('detent',.172,-7,1.22,1110,11400,.044,.2)
    return s

def wav(p,x):
    sf.write(p,x,R,subtype='PCM_24')

def create(out,reviews):
    out=out/'Alternates_R6'
    reviews=reviews/'Alternates_R6'
    reviews.mkdir(parents=True,exist_ok=True)
    shot=read_piece(SOURCES/'PitViper2011FireAudio20261002/Audio/S_PitViper2011_Fire.wav',0,None)
    # Match the previous I preview's gun, offsets and level. No ducking.
    latches=[]
    manifest={'format':'PCM 24 bit stereo 48000 Hz','generator':Path(__file__).name,
              'impact_s':.127,'license':'Project CC0 mechanical Foley + original DSP. Viper fire used only on comparison bus.',
              'references':['HeavyArmorFoley20261201/CC0_Raw/provenance_raw.json','M249Orpind20261107/AudioRealCC0_20261126/RawCC0/LICENSE_CC0.txt'],
              'cuts':{},'files':{}}
    for key,(f,at,seconds) in CUES.items():
        manifest['cuts'][key]=dict(path=f.relative_to(PROJECT).as_posix(),start=at,duration=seconds,
                                    sha256=hashlib.sha256(f.read_bytes()).hexdigest())
    for label,design in [('J',shutter)]:
        folder=out/'Candidates'/label
        folder.mkdir(parents=True,exist_ok=True)
        dry=np.zeros((round(R*2.46),2))
        guns=np.zeros_like(dry)
        for n,at in enumerate([.15,.77,1.39],1):
            add(guns,shot,at,.695)
            for v in range(3):
                scene=design(n,v)
                clip=scene.finish(n)
                name=f'VC_{n}_{v+1}.wav'
                wav(folder/name,clip)
                manifest['files'][label+'/'+name]=dict(stage=n,take=v+1,events=scene.moves)
                if not v:
                    add(dry,clip,at+.062)
                    if n==3:
                        stop=np.zeros((R,2))
                        add(stop,clip,.085)
                        latches.append(stop)
        mix=protect(dry+guns)
        wav(reviews/f'VC_{label}_123_R6.wav',dry)
        wav(reviews/f'VC_{label}_Viper_R6.wav',mix)
    wav(reviews/'VC_J_Latch_R6.wav',np.vstack(latches))
    (out/'sources_r6.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print('Shutter cues and previews saved to',reviews)

if __name__=='__main__':
    create(*map(Path,sys.argv[1:3]))
