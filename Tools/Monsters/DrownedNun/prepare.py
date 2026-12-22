"""Authoring copies and original mono sound layers. The combat clock triggers each phase independently."""
import os,shutil,json
import numpy as np
from pathlib import Path
from scipy.signal import butter,sosfilt
from scipy.io.wavfile import write
out=Path(os.environ['DN_GAME']);base=out.parent
for folder in ('Textures','Audio','Animations','Water'):(out/folder).mkdir(exist_ok=True,parents=True)
for part,group in [('Body','00_Body'),('Fall','01_Fall'),('Habit','02_Habit'),('Mantle','03_Mantle'),('Stone','')]:
    for src,dst in [('BaseColor','BC'),('NormalDX','N'),('ORM','ORM')]:
        folder=base/('Garment_R5' if group else 'Chalice_R6')/'Maps'/group
        shutil.copyfile(folder/(src+'.png'),out/'Textures'/('T_DN_'+part+'_'+dst+'.png'))
clips={}
for product,suffix,labels in [('Chalice',6,['Idle','Move']),('Reactions',7,['Hit','Stun','Push','Death']),
 ('Attacks',9,['Drive','Crescent','Votive']),('Attacks',10,['Volley'])]:
    for label in labels:
        file=base/f'{product}_R{suffix}/Export/A_DrownedNun_{label}_R{suffix}.fbx'
        shutil.copyfile(file,out/'Animations'/f'A_DN_{label}.fbx');clips[label]=file.relative_to(base).as_posix()
shutil.copyfile(base/'Attacks_R10/Export/SM_SpringLance_R10.fbx',out/'Meshes/SM_DN_Lance.fbx')
sr=48000;R=np.random.default_rng(1222);waves={}
def shape(x,lo,hi):return sosfilt(butter(3,[lo,hi],fs=sr,btype='bandpass',output='sos'),x)
def make(name,dur,type_,pitch=1.):
    t=np.arange(int(sr*dur))/sr
    def noise(lo,hi):
        x=shape(R.normal(size=len(t)),lo,hi)
        return x/(x.std()+1.e-9)
    def env(at,atk,tail):
        q=np.maximum(t-at,0);return (1-np.exp(-q/atk))*np.exp(-q/tail)
    def bell(freq,decay):
        return sum((.72**i)*np.sin((t+.0004)*np.pi*2*freq*pitch*k)*np.exp(-t*(1+i*.29)/decay)
            for i,k in enumerate([1.,1.498,2.02,2.724,4.27,5.51]))
    def spray(n,brightness):
        x=0.*t
        for _ in range(n):
            q=t-dur*R.beta(1.25,3.2);f=R.uniform(393,2820)*pitch
            live=(q>0)&(q<.065);z=q[live]
            x[live]+=R.uniform(.07,.46)*np.sin(6.283*f*z*(1.+6.*z))*np.exp(-z*93)
        return x+noise(570,brightness)*env(.002,.009,dur*.29)*.34
    def knock(p):
        return (1.09*np.sin(6.283*p*pitch*(t-.31*t*t))+.55*noise(57,256))*env(0,.002,.122)+.16*noise(1134,5100)*env(0,.001,.032)
    def wail(p):
        f=p*pitch*(1.-.23*t/dur+.026*np.sin(32*t)+.06*np.sin(t*7))
        phase=2*np.pi*np.cumsum(f)/sr
        breath=noise(620,3750);v=sum(np.sin(i*phase)*(.84**i) for i in range(1,13))
        return (.66*shape(v,460,965)+.39*shape(v,1160,1800)+.27*shape(v,2590,3390)+breath*.125)*env(0,.052,dur*.36)
    if type_=='breath':x=wail(217)+noise(250,1320)*.14*env(.07,.12,.38)+bell(185,.85)*.08
    if type_=='voice':x=wail(310)+.24*wail(223)+.15*spray(22,5500)
    if type_=='wash':x=.54*noise(96,790)*env(.02,.071,.26)+spray(89,7300)*.9
    if type_=='step':x=knock(113)*.69+spray(31,6140)*.78
    if type_=='rill':x=.61*spray(144,7700)+.21*noise(242,1280)*env(.08,.19,.44)
    if type_=='stone':x=knock(126)+.37*bell(341,.32)+.48*spray(49,4800)
    if type_=='chain':x=bell(1280,.273)*.32+.23*bell(1743,.244)+noise(2400,8300)*env(.064,.003,.036)*.22
    if type_=='sing':x=.5*bell(331,.83)+.11*bell(506,.71)+wail(246)*.78+noise(300,1500)*env(.12,.23,.47)*.13
    if type_=='cloth':x=noise(170,1090)*env(.01,.051,.137)+noise(2200,4400)*.19*env(.061,.092,.16)
    if type_=='lift':x=.14*bell(527,.32)+.33*spray(54,6400)+.35*noise(136,775)*env(.0,.038,.21)
    if type_=='break':x=knock(84)+.91*spray(145,8470)+noise(80,455)*env(0,.018,.257)*.84
    if type_=='rush':x=.58*noise(82,840)*env(0,.055,.31)+.29*noise(827,4200)*env(.08,.15,.212)+.59*spray(213,8800)
    if type_=='draw':x=(noise(170,1430)*.36+noise(2760,5270)*.108+spray(175,7200)[::-1]*.65+np.sin(6.28*t*(148.+91*t))*.156)*np.sin(np.pi*t/dur)**.74
    if type_=='jet':x=knock(183)*.6+.52*noise(987,6740)*env(.017,.007,.091)+.63*spray(40,9270)+np.sin(6.28*641*pitch*t*(1.-.72*t))*env(.0,.022,.09)*.36
    if type_=='drop':x=knock(73)+bell(274,.62)*.37+noise(324,3125)*env(.039,.004,.103)*.63+spray(82,6110)*.59
    if type_=='thud':x=knock(91)+noise(387,1675)*env(0,.004,.126)*.48+.31*spray(14,5410)
    x=shape(x,44,16400);x*=np.minimum(1.,(dur-t)/.104)*np.minimum(1.,t/.001)
    x=np.tanh(x*.19/max(.0001,x.std()));x*=min(.907/np.max(abs(x)),.173/x.std())
    write(out/'Audio'/('S_DN_'+name+'.wav'),sr,np.rint(x*32767).astype('<i2'));waves[name]=[dur,type_,pitch]
for item in [('Hush',1.65,'breath'),('Ache',.87,'voice',1.12),('Drown',1.9,'voice',.69),('Vertigo',1.59,'sing',.73),
 ('Drip',1.9,'rill'),('WetL',.58,'step'),('WetR',.62,'step',.83),('Slip',.76,'wash',.78),('Hem',.55,'cloth'),
 ('Beads',.76,'chain'),('Raise',.69,'lift'),('Rim',.72,'stone'),('Crash',.96,'drop'),('Slump',1.17,'break',.79),
 ('Psalm',1.62,'sing'),('Inhale',1.11,'draw'),('Tide',1.16,'rush'),('Fall',.87,'wash'),('Font',.75,'break'),
 ('FontDeep',.92,'break',.68),('Prime',.45,'draw'),('Lance',.45,'jet'),('LanceHeavy',.60,'jet',.7),
 ('Splash',.6,'wash',1.4),('Contact',.46,'thud')]:make(*item)
(out/'Sources.json').write_text(json.dumps(dict(animations=clips,sample_rate=sr,sound_design=waves),indent=2))
print('Prepared',len(clips),'motions and',len(waves),'isolated layers')
