"""Create dedicated close-mic layers and unpack the original GLB PBR images, for UE only."""
import json,struct,sys
from pathlib import Path
import numpy as np
from scipy.signal import butter,sosfilt,resample_poly
import soundfile as sf
root=Path(sys.argv[1])
src=root/'BriarHood'
out=src/'Game_R5'
tex=out/'Textures';audio=out/'Masters'
for p in (tex,audio):p.mkdir(parents=True,exist_ok=True)
for obj in ('BriarHood','Shears'):
    buf=(src/'R1/Inputs'/(obj+'.glb')).read_bytes()
    length=struct.unpack_from('<I',buf,12)[0]
    header=json.loads(buf[20:20+length]);binpart=buf[28+length:]
    material=header['materials'][0];pbr=material['pbrMetallicRoughness']
    slots=dict(BC=pbr['baseColorTexture'],N=material['normalTexture'],MR=pbr['metallicRoughnessTexture'])
    for key,rec in slots.items():
        image=header['images'][header['textures'][rec['index']]['source']]
        view=header['bufferViews'][image['bufferView']]
        offset=view.get('byteOffset',0)
        (tex/f'T_{obj}_{key}.png').write_bytes(binpart[offset:offset+view['byteLength']])

rate=48000
rng=np.random.default_rng(21122026)
files={}
beam=root/'SupportBeamBrute/Audio/FinalMasters_V3'
mine=root/'MineZombies/Audio'
def donor(path,speed=1.,limit=3.):
    files.setdefault('donors',[]).append(str(path.relative_to(root)))
    x,sr=sf.read(path,always_2d=True);x=x.mean(1)
    x=resample_poly(x,rate,int(sr*speed))
    start=np.flatnonzero(np.abs(x)>.032*max(abs(x)))[0]
    x=x[max(0,start-100):][:int(limit*rate)]
    return x/(np.max(np.abs(x))+.0001)
def band(x,lo,hi):
    return sosfilt(butter(3,[lo,hi],fs=rate,btype='bandpass',output='sos'),x)
def grain(t,lo,hi):
    return band(rng.standard_normal(t.shape),lo,hi)
def reson(t,freq,decay):
    return np.sin(2*np.pi*freq*t)*np.exp(-t/decay)
def at(x,delay):
    n=int(delay*rate)
    return np.pad(x,(n,0))[:len(x)]
def axis(d):return np.arange(round(rate*d))/rate
def mix(x,y,gain):
    z=x.copy();z[:min(len(z),len(y))]+=gain*y[:len(z)]
    return z
def save(key,x):
    x=band(x,45,18400);x*=np.clip(np.arange(len(x))/26.,0,1)*np.clip(np.arange(len(x))[::-1]/1050,0,1)
    x=np.tanh(x*(.18/(np.mean(x*x)**.5+1.e-7)))
    x*=min(.84/(max(abs(x))+.00001),.175/(np.mean(x*x)**.5+.00001))
    name='S_BriarHood_'+key
    sf.write(audio/(name+'.wav'),x,rate,subtype='PCM_24')
    files.setdefault('waves',{})[key]=len(x)/rate
def steel(heavy):
    t=axis(.46 if heavy else .32)
    # Two dissimilar blades meet, followed by a lower stop and loose pivot washer.
    ring=sum(a*reson(t,f*(.82 if heavy else 1),d) for f,d,a in
             [(392,.049,.37),(947,.068,.32),(1785,.041,.25),(3182,.046,.12),(5380,.032,.05)])
    body=.65*reson(t,105 if heavy else 163,.032)+.36*reson(t,280,.017)
    click=grain(t,940,14000)*np.exp(-t/.011)
    stop=body+.81*click+.52*ring
    return .76*ring+click+at(stop,.008)+at(stop*.24,.026)+at(ring*.21,.067)
save('Snip',steel(False));save('Finish',mix(steel(True),donor(beam/'S_SupportBeam_GuardHit.wav',.82),.65))
for name,dur,power in [('Open',.34,1),('Draw',.16,.61),('Lift',.48,.73)]:
    t=axis(dur);u=t/dur
    scrape=grain(t,1370,8800)*np.sin(np.pi*u)**1.2*(.4+.26*np.sin(76*u)+.18*np.sin(147*u))
    hinge=np.sin(2*np.pi*(630*t-210*t*u+1.3*np.sin(44*t)))*np.sin(np.pi*u)**2*.14
    x=.41*scrape+hinge+grain(t,105,950)*np.sin(np.pi*u)*1.43
    save(name,mix(x,at(steel(False),dur*.78),power*.14))
t=axis(.37)
save('Chain',sum(at(reson(t,2471*ratio,.048)+.42*reson(t,4650*ratio,.031),delay)*gain
    for delay,ratio,gain in [(0,1,.8),(.035,1.31,.5),(.091,.84,.61),(.122,1.12,.41),(.21,.9,.2)]))
t=axis(.16)
save('Slice',grain(t,140,2100)*np.sin(np.pi*t/.16)**2+.52*grain(t,2350,10300)*np.exp(-t/.054))
t=axis(.27)
save('Contact',reson(t,91,.055)+.52*reson(t,232,.032)+grain(t,230,1700)*3*np.exp(-t/.09)+grain(t,2200,9500)*np.exp(-t/.053))
t=axis(.90)
save('Rush',grain(t,72,670)*np.sin(np.pi*t/.90)**.58+.15*grain(t,750,2900)*np.sin(np.pi*t/.9)**2)
for key,filename,speed,length in [('StepA','Step01',1.21,.43),('StepB','Step03',1.16,.41),
        ('Body','FistSlam',.83,.74),('Drive','ChargeRoar',1.16,.89),('Grunt','ChargeRoar',.87,.38),
        ('Fall','Death',1.13,1.52),('Brake','Sweep',.78,.44)]:
    save(key,donor(beam/('S_SupportBeam_'+filename+'.wav'),speed,length))
save('Breath',donor(mine/'OptimizedIdle_V1/Masters/S_MineZombie_Idle.wav',.83,2.45))
save('Drop',mix(donor(beam/'S_SupportBeam_GuardHit.wav',.9,.8),steel(True),.54))
files.update(rate=rate,bits=24,channels=1,source='Original procedural iron, hinge, links, wind and contact layers plus local project Foley and monster vocal masters')
(out/'provenance.json').write_text(json.dumps(files,ensure_ascii=False,indent=2),encoding='utf8')
print('BriarHood production textures and',len(files['waves']),'sound masters')
