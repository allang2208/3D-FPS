"""V42. Original event arrangements from local field recordings and the game's sound library.
Run with local sources.json, art batch and review directory. Review builds only.
"""
import sys,os,shutil,json,math,struct,hashlib
from pathlib import Path
import numpy as np
from scipy import signal,ndimage
import soundfile as sf
catalog=json.loads(Path(sys.argv[1]).read_text(encoding='utf8'))
SR=48000
def samples(t):return int(round(t*SR))
def loadwav(path):
    try:
        d,hz=sf.read(path,always_2d=True);d=d.mean(axis=1)
    except sf.LibsndfileError:
        data=Path(path).read_bytes()
        code,ch,hz,avg,align,bits=struct.unpack_from('<HHIIHH',data,data.index(b'fmt ')+8)
        assert code==1 and bits==16
        start=data.index(b'data')+8
        n=min(len(data)-start,struct.unpack_from('<I',data,start-4)[0])
        d=np.frombuffer(data,dtype='<i2',count=n//(2*ch)*ch,offset=start).reshape(-1,ch).mean(axis=1)/32768.
    if hz!=SR:
        g=math.gcd(hz,SR)
        d=signal.resample_poly(d,SR//g,hz//g)
    return d-d.mean()
def db(x):return 20*np.log10(np.maximum(1e-9,x))
def rms(x):return np.sqrt(np.mean(x*x))

import imageio_ffmpeg,subprocess,functools
art,out=map(Path,sys.argv[2:4])
seed=422761
rng=np.random.default_rng(seed)
for path in (art/'Raw',art/'Receipts',art/'Candidates',out/'listen'):
    path.mkdir(parents=True,exist_ok=True)
receipts={}
def source(key):
    src=Path(catalog[key]);dest=art/'Raw'/src.name
    if not dest.exists():shutil.copyfile(src,dest)
    if key not in receipts:
        receipts[key]=dict(origin=str(src),backup='Raw/'+dest.name,sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),
            rights='CC0 1.0, project foley archive' if 'CC0_Wav48k' in str(src) else 'Existing FPSGAME project source, local audition only, refer to upstream provenance')
    return dest
@functools.lru_cache(None)
def wav(key):return loadwav(source(key))
def amp(d):return 10.**(d/20.)
def filt(x,hp=28,lp=19600):
    sos=signal.butter(2,[hp,lp],btype='bandpass',fs=SR,output='sos')
    return signal.sosfilt(sos,x)
def fade(x,head,tail):
    x=x.copy()
    n=min(samples(head),len(x));m=min(samples(tail),len(x))
    if n:x[:n]*=(.5-.5*np.cos(np.linspace(0,np.pi,n))).reshape((n,)+(1,)*(x.ndim-1))
    if m:x[-m:]*=(.5+.5*np.cos(np.linspace(0,np.pi,m))).reshape((m,)+(1,)*(x.ndim-1))
    return x
def active(x):
    frames=x[:len(x)//960*960].reshape(-1,960)
    if not len(frames):return max(1e-8,rms(x))
    p=np.mean(frames**2,axis=1)
    return max(1e-8,np.sqrt(np.mean(p[p>max(p)*.014]))) if max(p)>0. else 1.e-8
def level(x,l):return x*(amp(l)/active(x))
def shift(x,ratio):
    if abs(ratio-1)<.0001:return x
    r=round(ratio*1000);g=math.gcd(r,1000)
    return signal.resample_poly(x,1000//g,r//g)
def add(bus,x,time,gain=0):
    start=samples(time)
    if start<0:x=x[-start:];start=0
    n=min(len(bus)-start,len(x))
    if n>0:bus[start:start+n]+=x[:n]*amp(gain)
def dynamic(x):
    # Smoothed look-ahead gain controls peaks without clipping the attack.
    x=filt(x,26,17900)
    env=ndimage.maximum_filter1d(abs(x),size=1201,mode='nearest')
    gain=np.minimum(1.,.83/np.maximum(env,1.e-7))
    gain=ndimage.uniform_filter1d(gain,443,mode='nearest')
    y=x*gain
    return y*min(1.,amp(-1.45)/max(abs(y).max(),1e-7))
def mp3(path,x):
    channels=1 if x.ndim==1 else x.shape[1]
    cmd=[imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-y','-f','f32le','-ar',str(SR),'-ac',str(channels),'-i','-','-codec:a','libmp3lame','-b:a','224k',str(path)]
    subprocess.run(cmd,input=x.astype('<f4').tobytes(),check=True,creationflags=subprocess.CREATE_NO_WINDOW)
def ir(duration,room):
    # A short limestone chamber: separated wall returns and a dark diffusion tail.
    n=samples(duration);t=np.arange(n)/SR
    d=filt(rng.standard_normal(n),95,4300)
    d*=np.minimum(1,t*32)**2*np.exp(-t*6.9/duration)
    d[:samples(.027)]=0
    d/=np.linalg.norm(d)
    for delay,g in [(0.021,.57),(.043,-.38),(.064,.31),(.098,.19),(.142,-.14)]:
        d[samples(delay*room)]+=g
    return d
IRS={'A':ir(.87,.93),'B':ir(1.53,1.26)}
def echo(x,amount):
    n=len(x)
    tail=signal.oaconvolve(filt(x,120,5700),IRS[style])[:n]
    return x+tail*amount
def report(x):
    n=len(x)
    freq,power=signal.welch(x,SR,nperseg=min(4096,n))
    bins=[25,90,240,2400,20500]
    parts=[power[(freq>=l)&(freq<h)].sum() for l,h in zip(bins,bins[1:])]
    return dict(duration=round(n/SR,4),peak_db=round(float(db(abs(x).max())),2),rms_db=round(float(db(rms(x))),2),
        punch500_db=round(float(db(rms(x[:SR//2]))),2),onset_ms=round(float(np.argmax(abs(x)>abs(x).max()*.025)/48),2),
        bands_pct=np.round(np.array(parts)/max(sum(parts),1e-12)*100,1).tolist())
# Each layer has its own source, cut, onset, pass band, active gain and tail.
def sound(key,duration,parts,volume=-16,wet=.13,impact=False):
    buf=np.zeros(samples(duration))
    listing=[]
    for p in parts:
        src,at,gain,begin,length,hp,lp,ratio,reverse,head,tail=p
        x=wav(src)[samples(begin):samples(begin+length)]
        if len(x)<96:raise ValueError((key,src,begin))
        if reverse:x=x[::-1]
        x=shift(x,ratio);x=filt(x,hp,lp)
        x=level(fade(x,head,min(tail,len(x)/SR*.65)),gain)
        add(buf,x,at)
        listing.append(p)
    buf=echo(buf,wet*(1.48 if style=='B' else 1.))
    buf=fade(buf,.0002,min(duration*.25,.35))
    if impact:
        # Balance transient and body from independent frequency ranges.
        c=[signal.sosfiltfilt(signal.butter(3,h,fs=SR,output='sos'),buf) for h in (88,240,2400)]
        bands=[c[0],c[1]-c[0],c[2]-c[1],buf-c[2]]
        weights=[.465,.149,.266,.12] if style=='A' else [.493,.15,.25,.107]
        buf=sum(x*math.sqrt(w)/max(1e-7,rms(x)) for x,w in zip(bands,weights))
        buf=filt(buf,23,18400)
        # Shape the crest with a smooth knee, matching the active first
        # half-second instead of allowing a single metallic spike to set gain.
        gain=amp(-8.7)/rms(buf[:samples(.5)])
        def sculpt(x):
            hi=np.maximum(abs(x)-.40,0.)
            return np.sign(x)*(np.minimum(.40,abs(x))+hi/np.sqrt(1.+(hi/.44)**2))
        for _ in range(5):
            y=sculpt(buf[:samples(.5)]*gain)
            gain*=amp(-9.65)/rms(y)
        buf=fade(sculpt(buf*gain),.00015,.31)
    else:buf=dynamic(level(buf,volume))
    stems[key]=buf
    data[key]=dict(layers=listing,measures=report(buf))
    sf.write(stemdir/(key+'.wav'),buf,SR,subtype='PCM_24')
def L(src,at=0,db=-15,b=0,n=3,hp=40,lp=15500,rate=1,reverse=False,a=.002,r=.14):
    return (src,at,db,b,n,hp,lp,rate,reverse,a,r)
def chain(at,take=0,g=-16):
    return [L('chainmail_bag_fs361798',at+.016,g-3,[7.21,3.23,10.9,7.14][take%4],.43,520,8900,.95),
        L('chainmail_metal_fs740037',at,g-5,[6.91,3.34,31.78,10.64][take%4],.52,430,11500,.94),
        L('metal_clanks_rs_fs545547',at+.032,g-4,[12.125,13.78,.625,12.132][take%4],.43,180,5800,.96),
        L('leather_chains_fs481925',at+.12,g-1,[3.03,3.91,18.66,19.37][take%4],.58,170,6600,1.0)]
def breath(at,take=0,g=-18):
    return [L('S_BriarHood_Breath',at,g,.18+take*.48,.97,55,2400,.94,a=.05,r=.24),
            L('Voice_Idle_Groan_Low_01',at+.16,g-2,.02,.83,55,980,.92,a=.065,r=.23)]
def effort(at,take=0,g=-14):
    return [L(['Orc_Attack_Grunt_01','monster-6','monster-1','S_Humanoid_Attack'][take%4],at,g,0,.52,72,4350,.94,a=.004),
      L('S_SupportBeam_ChargeRoar',at+.018,g-3,[.14,.26,.49,.62][take%4],.42,42,530,.9,a=.022)]
def rush(at,i=0,g=-16):
    return [L(['Sword_Swing_Heavy_01','Sword_Swing_Medium_01','Sword_Swing_Overhead_01','S_Shield_Whoosh_01'][i%4],at,g,.02,.45,108,12500,.97),
        L('S_SupportBeam_Sweep',at-.08,g-2,.08+(i%3)*.18,.49,50,660,.96,a=.036),
        L('Wind_Howling_Storm_01',at+.03,g-9,4.1+i*.41,.47,310,9200,.96,a=.05,r=.23)]
def rumble(at,take=0,g=-17,tail=1.1):
    return [L(['S_Thunder_III','S_Thunder_I','S_Thunder_II'][take%3],at,g,[2.21,.38,.81][take%3],tail,30,260,.96,a=.017,r=.42),
            L('S_MeteorLand',at+.018,g-2,.14,min(1.6,tail),45,440,.93,a=.006,r=.4)]
def scatter(at,take=0,g=-19):
    return [L('SW_Stone_Break_'+'ABCD'[take%4],at,g,.002,1.27,180,10500,.98,a=.0005,r=.34),
        L('Impact_Dirt_'+str(take%3),at+.052,g-3,0,.13,280,6400,1.),
        L('Impact_Stone_'+str((take+1)%3),at+.196,g-6,0,.17,420,10200,.91),
        L('Impact_Stone_'+str(take%3),at+.335,g-10,0,.18,230,9500,.97)]

def produce():
    B=style=='B'
    iron=0 if B else 2
    # A: battered iron and close stone impacts. B: longer, hollow monolith response.
    def crown(at=0,g=-16):
        return [L('S_M09_Resonance_V09',at,g-3,2.28,1.9,86,4100,.95,a=.025,r=.53),
                L('S_CrystalResearcher_ResonancePulse',at+.012,g-1,.018,1.25,151,2600,.94,a=.033,r=.36),L('P4_SteelTensionTwang_03_s9403',at+.018,g-2,.724,1.22,580,6800,.93,a=.019,r=.45)] if B else [
                L('ForgeHammerImpact',at,g-.5,.04,.74,270,6400,.97,a=.009,r=.23),
                L('plate_hinge_clank_fs675817',at+.055,g-4,13.53,.64,160,3200,.96,r=.3)]
    def slam(name,scale,i):
        # Attack, compressed stone core, low wall return and the split in the air.
        tail=1.6+.55*scale+(.22 if B else 0)
        parts=[L('Impact_Stone_'+str(i%3),0,-11,0,.18,220,13500,1.,a=0,r=.065),
            L(['S_Shield_ChargeImpact_01','S_Bellow_BodyFall','S_SupportBeam_FistSlam','S_Shield_WallBossStop_01'][i%4],.004,-14,.0,.65,70,2300,.96,a=.0007),
            L('SW_ChainWatcher_GroundSlam_Impact',.002,-12+scale,.009,1.73,29,165,.97,a=.0004,r=.5),
            L('P3_ShockwaveSubBoom_03_s9303',.033,-17+3*scale,.011,.80,29,420,.97,a=.004,r=.34),
            L('ForgeHammerImpact',.017,-15+iron,.0,.78,480,9900,.96,r=.32)]
        if i in (1,3,5):parts+=[L('S_TJ_Stage3_SingularityDetonate',.02,-17,.0,1.67,36,690,.94,r=.44)]
        parts+=rumble(.036,i,-19+scale,1.63)+scatter(.073,i,-16)+crown(.042,-19+2*scale)
        if i==3:parts+=[L('S_TJ_Stage2_RicochetCrack_02',.02,-17,0,.69,1250,14500,.94),
                        L('Impact_Metal_1',0,-14+iron,0,.25,230,12000,.95,a=.0002)]
        if i in (4,5):parts+=chain(.093,i,-18)
        if i==2:parts+=[L('S_MeteorLand',.014,-15,.15,1.66,100,6600,1.,a=.004,r=.42)]
        sound(name,tail,parts,wet=.12,impact=True)
    for i,(name,k) in enumerate([('ChopLand',.1),('ReachLand',.5),('LeapLand',1.2),('ThrowLand',1.15),('NearRock',.55),('FarRock',.90)]):
        slam(name,k,i)
    for i in range(4):
        sound('Step'+str(i),.67,[L('S_SupportBeam_Step0'+str(i+1),0,-13,0,.31,36,2200,.96,a=.0006),
            L('Impact_Dirt_'+str(i%3),.022,-17,0,.12,180,7500,.98),
            L('heavy_armour_fs545675',.076,-20+iron,[79.98,81.32,82.65,81.28][i],.42,120,5300,.96),
            L('SW_Stone_Hit_'+('B' if i%2 else 'C'),.01,-21,.01,.36,80,5200,.92)],
            -16.4,.095)
        sound('Chain'+str(i),.89,chain(0,i,-14)+[L('plate_hinge_clank_fs675817',.012,-21,[13.56,32.91,38.8,32.85][i],.55,180,8900,.97)],-20,.09)
        sound('Flesh'+str(i),.66,[L('Impact_Flesh_'+str(i%3),0,-13,0,.12,55,7300,1.,a=0),
              L('Gore_Bone_Crack_01',.009,-16,[.21,.59,.195,.556][i],.27,200,5800,1.,a=.001),
              L('S_BriarHood_Body',.006,-16,.0,.46,39,510,.95)],-15,.08)
        sound('Palm'+str(i),.71,[L('Impact_Stone_'+str(i%3),0,-13,0,.18,130,8400,.97,a=.0004),
            L('S_Shield_BashHit_01',.004,-15,0,.37,45,3200,.96),
            L('SW_Stone_Hit_'+('B' if i%2 else 'C'),.022,-16,0,.44,120,8800,.96),
            L('S_SupportBeam_FistSlam',.012,-17,.03,.52,38,490,.94)]+chain(.048,i,-23),-14,.1)
        wave=[L('P3_ShockwaveSubBoom_03_s9303',0,-14,.012,.71,38,460,.96,a=.0003,r=.31),
              L('S_Shield_Shockwave_01',.007,-12,.0,.62,76,4100,1.,r=.33),
              L('S_M09_Resonance_V09',.011,-18 if B else -22,2.32+i*.17,1.04,150,6300,1.+(i-2)*.012,a=.03,r=.4),
              L('S_M27_CloakExit',.045,-20,.01,.37,400,10000,.97),
              L('S_TJ_Stage1_PrisonErupt',.029,-18,.02+i*.07,.95,55,2500,.96,r=.35)]
        if B:wave+=[L('S_CrystalResearcher_ResonancePulse',.045,-19,.03,1.1,100,1900,.98-i*.01,r=.35),L('S_HolyLightCast',.04,-22,.26,.72,860,7600,.95)]
        sound('Wave'+str(i),1.23,wave,-14,.16)
    sound('Breath',4.2,breath(.14,1,-16)+breath(2.55,0,-21)+
          [L('armour_straps_fs805470',1.17,-23,3.56,.84,220,4350,.97),
           L('Wind_Howling_Storm_01',.0,-25,4.25,4.2,45,390,.95,a=.24,r=.49)]+chain(2.18,2,-24),-21,.13)
    sound('FreeBreath',4.2,breath(.33,0,-18)+[L('S_Humanoid_Idle',.9,-22,.35,2.96,67,1300,.96,a=.13,r=.45),
          L('armour_straps_fs805470',2.33,-22,12.4,.81,340,8400,.97)]+chain(3.03,1,-24),-22,.1)
    sound('AxeDrag',1.78,[L('metal_scrape_4_fs534853',0,-21,.88,1.78,120,5400,.95,a=.075),
          L('metal_scrape_clt_fs830152',.32,-21+iron,1.51,1.07,530,9200,.97),
          L('Impact_Metal_0',1.19,-26,0,.22,820,12300,.98),
          L('SW_Stone_Break_C',.07,-20,.18,1.12,100,1350,.93)],-19.8,.05)
    sound('RockDrag',1.43,[L('SW_Stone_Break_D',0,-13,.16,1.28,45,2500,.91,a=.08),
          L('SW_Stone_Break_B',.35,-17,.36,1.05,190,6800,.99,a=.06),
          L('metal_scrape_4_fs534853',.27,-27,2.41,1.13,200,2300,.96),
          L('S_Thunder_I',0,-20,2.52,1.29,35,175,.98,a=.11)],-18.5,.072)
    sound('Hurt',1.05,[L('S_Humanoid_HitA',0,-12,0,.39,63,3500,.90),L('S_BriarHood_Grunt',.025,-17,.0,.36,65,2400,.93),
          L('Impact_Metal_1',.013,-15+iron,.0,.19,440,12500,.97)]+chain(.095,1,-19),-15,.13)
    sound('Stun',2.4,[L('S_Humanoid_HitB',0,-13,0,.4,55,2400,.91),L('S_RuneSword_Parry',.013,-18,.01,.83,500,9200,.94),
          L('S_M09_Resonance_V09',.22,-22,2.12,1.75,220,2850,.95,a=.10,r=.52)]+breath(.52,0,-18)+chain(.166,0,-20),-17,.15)
    sound('Push',1.24,effort(0,2)+chain(.019,2,-16)+[L('S_BriarHood_Brake',.054,-15,0,.43,69,4100,.96),
           L('metal_scrape_4_fs534853',.098,-16,5.10,.86,130,6600,.96),L('S_SupportBeam_Step03',.52,-14)],-15,.14)
    sound('LastBreath',2.31,[L('S_Humanoid_Death',0,-13,0,1.66,60,2200,.89,r=.42),
          L('S_Bellow_DeathB' if B else 'S_Bellow_DeathA',.026,-17,0,1.84,42,570,.96,r=.45),
          L('Death_Rattle_01',.55,-22,.03,.76,200,5400,.97)]+chain(.21,3,-18),-16,.20)
    sound('BodyFall',2.1,[L('S_Bellow_BodyFall',.0,-10,0,.54,42,3900,.97,a=.0003),
          L('S_SupportBeam_ChargeImpact',.024,-14,0,.72,38,950,.95),L('Gore_Bone_Crack_01',.011,-16,.22,.47,290,5700,1.),
          L('heavy_armour_fs545675',.067,-15,82.62,.73,260,7800,.96)]+chain(.086,0)+scatter(.11,1,-17)+rumble(.02,2,-16),-14,.155)
    sound('Roar',2.38,[L('S_SupportBeam_ChargeRoar',.017,-15,0,1.32,43,1200,.90,a=.026,r=.36),
          L('Orc_War_Cry_01',.142,-16,0,.72,155,5200,.93,a=.011,r=.19),
          L('S_Bellow_AlertB',.69,-17,.018,.87,60,1100,.92,a=.18,r=.31),
          L('S_Humanoid_Attack',1.12,-24,.03,.48,100,2100,.95,a=.077),
          L('S_Thunder_III',.13,-17,2.2,1.65,28,135,.99,a=.1,r=.43)]+crown(.38,-21),-14.5,.22)
    sound('Throw',.82,effort(-.016,0,-16)+rush(0,1,-16)+[L('P2_SupersonicAirTear_01_s9201',.0,-15,.022,.65,138,12000,.98,r=.25),
          L('Sword_Swing',.11,-14,.01,.14,500,15000,1.04),L('S_Shield_ParryTrigger_02',.065,-20,0,.31,800,8600,.97)],-14.4,.105)
    sound('Spin',.435,[L('Sword_Swing',i*.106,-14-i*2,0,.145,380,13300,1.02+i*.012,r=.05)for i in range(3)]+
          [L('P4_SteelTensionTwang_03_s9403',.03,-18,.67,.40,320,7000,.98)],-17,.065)
    sound('Tear',1.69,chain(.0,1,-13)+chain(.16,2,-17)+[L('S_Shield_GuardBreak_01',.19,-13,0,.95,85,6700,.97),
          L('Gore_Bone_Crack_01',.1,-16,.12,.68,110,2400,.96),L('leather_chains_fs481925',.52,-17,3.18,.9,370,7400,.97)]+scatter(.22,2,-15)+rumble(.2,1,-16),-14,.15)
    sound('Pickup',.89,[L('S_TJ_Stage3_VacuumInhale',0,-19,.508,.3,96,4200,1.0,a=.03),L('S_Bow_Nock',.233,-14),
          L('S_Shield_ParryTrigger_01',.344,-16,.006,.3,340,10900,.97),
          L('armour_straps_fs805470',.32,-16,3.68,.45,120,4900,.92)]+chain(.352,1,-19),-16,.09)
    sound('Release',1.31,chain(.02,0,-15)+[L('S_BriarHood_Drop',.11,-15),
          L('SW_Stone_Hit_B',.285,-13),L('metal_clanks_rs_fs545547',.306,-14,13.78,.85,240,9400,.94)],-17,.13)

    # Dry motion sounds do not include the accepted-hit or ground-contact layers.
    for i,role in enumerate(['Slash','Reverse','LeftSlash','LeftReverse','Chop','Reach','Pull','LeapCut']):
        lead=[.205,.158,.207,.16,.247,.274,.11,.314][i]
        t=lead-.1
        p=rush(t,i,-13)+[L('S_Shield_Whoosh_01',t-.012,-17,.0,.25,200,5600,.935),
            L('P2_SupersonicAirTear_01_s9201',lead-.046,-16 if i>=4 else -18,.025,.42,90,7200,.94,a=.007,r=.18),
            L('metal_clanks_rs_fs545547',lead+.02,-24+iron,[.58,12.11,13.78][i%3],.36,670,12000,.98)]
        if i in (1,3,6):p+=[L('S_BriarHood_Slice',lead-.075,-16),L('Sword_Swing_Medium_01',.01,-17)]
        if i==6:p+=[L('metal_scrape_clt_fs830152',.09,-14,9.595,.64,210,7200,.95),L('SW_Stone_Break_A',.08,-15,.05,.55,65,4100,.95)]
        if i==7:p+=rumble(.06,1,-19,.54)
        if B:p+=[L('MagicSmite',.028,-17,.70,.68,64,3400,.98,a=.032),L('S_HolyLightCast',.14,-22,.252,.44,950,9400,.96)]
        sound(role,.93 if i>=4 else .73,p,-15 if i<4 else -14,.12)
    for i in range(4):sound('Exhale'+str(i),.78,effort(0,i,-15)+chain(.068,i,-23),-17,.16)
    sound('LiftAxe',1.21,chain(0,3,-17)+[L('armour_straps_fs805470',.12,-17,12.43,.58,110,4600,.97),
           L('P4_SteelTensionTwang_03_s9403',.23,-20,.57,.66,135,4100,.94),
           L('S_TJ_Stage3_VacuumInhale',.15,-17,.12,.68,117,2100,1.0,a=.06)],-18,.16)
    sound('Jump',.95,[L('S_Shield_ChargeLaunch_01',.0,-12,.01,.76,66,4300,.98),
           L('SW_Stone_Hit_C',.01,-16),L('S_Bellow_Charge',.0,-17,.46,.6,45,1100,.91)]+scatter(.035,0,-21),-15,.16)
    sound('Yank',.97,chain(0,0,-13)+chain(.23,1,-15)+[L('S_BriarHood_Lift',.044,-17),
          L('S_Shield_Brace_01',.113,-15),L('P4_SteelTensionTwang_03_s9403',.008,-18,.692,.72,90,2700,.91)],-15.5,.123)
    for i,name in enumerate(['Sling','StoneNear','StoneFar','Sweep','SweepBack']):
        p=chain(.03,i,-14)+chain(.278,i+1,-16)+rush(.086,i+3,-18)+[
            L('S_MeteorBurn',.035,-16,.4+i*.16,.52,58,990,.94,a=.049),
            L('Wind_Howling_Storm_01',.05,-18,6.+i,.87,130,4600,.92,a=.085,r=.32),
            L('P2_SupersonicAirTear_02_s9202',.17,-16,.47,.63,120,7600,.97,a=.044)]
        if B:p+=crown(.228,-21)
        sound(name,1.18,p,-15,.13)
    sound('Prop',1.51,[L('SW_Stone_Hit_B',0,-13),L('S_SupportBeam_ChargeImpact',.01,-14,0,.78,32,700,.95),
         L('SW_Stone_Break_B',.087,-17,.15,.98,185,7600,.99)]+chain(.071,2,-17)+crown(.058,-18),-15,.15)
    sound('ResonanceWind',1.03,[L('S_M09_Resonance_V09',.01,-17,1.88,.95,72,5300,.94,a=.11),
           L('S_TJ_Stage3_VacuumInhale',.14,-17,.03,.76,122,4300,.97),
           L('S_CrystalResearcher_ResonancePulse',.12,-21,.18,.77,108,1400,.94,True,a=.1)],-18,.13)
    sound('SealHit',.61,[L('SW_Stone_Hit_C',0,-13),L('Impact_Glass_2',.025,-19),
          L('S_Shield_ParryTrigger_03',.01,-16),L('Impact_Stone_0',0,-12)],-16,.087)
    sound('SealBreak',2.5,[L('S_Shield_GuardBreak_02',0,-11),L('S_TJ_Stage1_PrisonErupt',.02,-17,0,1.87,42,620,.97),
          L('SW_Stone_Break_D',.013,-13),L('Impact_Glass_1',.023,-13),L('Impact_Glass_2',.086,-15),
          L('P3_ShockwaveSubBoom_01_s9301',.013,-14,.617,1.43,34,530,.94,r=.44)]
          +scatter(.124,2,-16)+crown(.109,-19)+chain(.24,1,-17),-14,.20,True)
    sound('Recover',1.45,breath(.04,1,-18)+chain(.22,3,-16)+[L('armour_straps_fs805470',.19,-17,.3,.75,80,3100,.98)],-18,.09)

# Mix actions from independent stems. Real contacts (Hurt, BodyFall, strikes)
# are example offsets for audition, never an extra gameplay hit clock.
def event(name,time,gain=0,pan=0):return (name,float(time),float(gain),float(pan))
def preview(key,title,group,duration,events):
    tracks=np.zeros((samples(duration),2))
    for name,t,g,p in events:
        # keep the centre punch intact; move just enough for a readable return
        for ch in range(2):
            strength=math.sqrt(1.+(1 if ch else -1)*p)
            add(tracks[:,ch],stems[name],t,g+float(db(strength)))
    tracks=fade(tracks,.003,.13)
    tracks*=min(1.,amp(-1.8)/max(1.e-8,abs(tracks).max()))
    scenes[key]=tracks
    listings.append(dict(id=key,title=title,group=group,duration=duration,events=events))
    mp3(out/'listen'/(style+'_'+key+'.mp3'),tracks)
def scenes_for_review():
    E=event
    def steps(prefix,period):
        return [E('Step'+str(i%4),.16+i*period,-2,(-1)**i*.14) for i in range(5)]+[
            E('Chain'+str(i%4),.264+i*period,-4,.18) for i in range(5)]
    def slashes(left=False):
        t=.935 if left else .984
        return [E('Chain3',.02,-5),E('Exhale0',.29,-1),E('LeftSlash' if left else 'Slash',.337,0,-.29 if left else .29),
           E('Flesh1',.562 if left else .59,0),E('Chain2',.704,-5),
           E('LeftReverse' if left else 'Reverse',t+.039,0,.3 if left else -.3),E('Exhale3',t-.045,0),
           E('Flesh2',t+.222,1),E('Chain1',t+.49,-3),E('Step1',t+.748,-4)]
    def vertical(far=False,left=False):
        t=1.35 if far else 1.378
        r=[E('LiftAxe',.033,-1),E('Exhale2' if left else 'Exhale0',.93,-1),
           E('Reach' if far else 'Chop',.998 if far else .958,0,-.18 if left else .2),
           E('Flesh0',1.28 if far else 1.238,-4),E('ReachLand' if far else 'ChopLand',t,1)]
        if far:r += [E('Step0',1.088,-3),E('Pull',1.50,1,.22 if left else -.22),E('Flesh3',1.607,-2),E('Exhale1',1.54,-1),E('Chain2',1.82,-2)]
        else:r += [E('Chain1',1.895,-5),E('Step2',2.35,-4)]
        return r
    preview('bound','负碑待机 · 束带与低喘','一阶段',4.2,[E('Breath',0)])
    preview('march','负碑行进 · 重步与拖斧','一阶段',4.27,steps('a',.8)+[E('AxeDrag',.07,-1,.22),E('AxeDrag',1.71,-2,.25),E('AxeDrag',3.35,-2,.2)])
    preview('slash','右手横斩 → 反斩','一阶段',2.47,slashes(False))
    preview('chop','右手近劈','一阶段',3.35,vertical())
    preview('reach','右手远劈 → 回拉','一阶段',3.62,vertical(True))
    preview('leap','双手跳劈 · 起跳与落地','一阶段',4.32,[E('LiftAxe',.0),E('Chain1',.52,-3),E('Exhale1',.78),E('Jump',1.233),E('LeapCut',1.60,1),E('Flesh2',1.895,-3),E('LeapLand',1.9,2),E('Chain0',2.25,-5),E('Recover',2.86,-6)])
    preview('transform','仰天怒吼 → 投斧 → 扯碑','变身',6.25,[E('Chain0',.03,-4),E('Roar',.39,1),E('LiftAxe',1.67,-1),
        E('Throw',2.49,2),E('Spin',154/60.,0),E('ThrowLand',154/60.+.242,1,.15),
        E('Yank',3.41,0,.12),E('Exhale0',3.73,0),E('Tear',3.77,1),E('RockDrag',4.36,-2),E('NearRock',4.72,-3,.24)])
    preview('short','近距投斧 · 加速入地','变身',3.45,[E('Exhale0',.05),E('Throw',.49),E('Spin',.56),E('ThrowLand',.56+.177,1)])
    preview('throw','远距投斧 · 加速入地','变身',3.75,[E('Chain2',.02,-6),E('Throw',.55),E('Spin',.62),E('ThrowLand',.98,1),E('Chain0',1.4,-6)])
    preview('unbound','卸碑待机 · 呼吸与垂链','二阶段',4.20,[E('FreeBreath',0)])
    preview('drag','拖碑行进 · 铁链与地面','二阶段',3.48,steps('b',74/120)+[E('RockDrag',.11,-1,.2),E('RockDrag',1.46,0,.2),E('Chain0',2.78,-4)])
    preview('sling','贴身抡碑','二阶段',2.40,[E('Yank',.0),E('Exhale3',.23),E('Sling',.29),E('Flesh2',.78),E('Prop',1.08,-3)])
    preview('nearstone','链碑近甩','二阶段',3.2,[E('Step3',.066),E('Yank',.145),E('StoneNear',.496),E('Exhale1',.52,-1),E('NearRock',1.125),E('RockDrag',1.8,-4)])
    preview('farstone','链碑远甩','二阶段',3.65,[E('Yank',.06),E('Step0',.421),E('Exhale2',.47,-1),E('StoneFar',.76,0,.3),E('FarRock',1.3,1,-.1),E('Chain3',1.91,-3),E('RockDrag',2.21,-4)])
    preview('sweep','链碑横扫 → 反扫','二阶段',4.18,[E('Yank',.085),E('Sweep',.391,1,.36),E('Exhale1',.38),E('Flesh2',.95),E('Prop',1.097,-7),E('Yank',1.272,-4),
        E('SweepBack',1.483,1,-.4),E('Exhale0',1.647),E('Flesh0',1.933,1),E('NearRock',2.329,-3),E('RockDrag',2.801,-5)])
    preview('pickup','拾斧 · 吸附、扣指、提起','双持',1.85,[E('Step3',.052),E('Pickup',.242),E('Chain0',.72,-3),E('Exhale0',.92,-6)])
    preview('dual','双持待机与行进','双持',4.9,[E('FreeBreath',0),E('Chain3',.286,-3,-.3),E('RockDrag',1.32,-2,.23),E('RockDrag',2.73,-3,.15)]+[(k,t+1.28,g,p) for k,t,g,p in steps('d',74/120)])
    preview('leftslash','正手横斩 → 反向回斩','双持',2.48,slashes(True))
    preview('leftchop','正手近劈','双持',3.37,vertical(False,True)+[E('Chain1',.717,-4,.34)])
    preview('leftreach','正手远劈 → 回拉','双持',3.74,vertical(True,True)+[E('RockDrag',.206,-6,.33)])
    for k,tag,idx in [('beats','震碑 · 完整十次拍击',10),('break','击碎碑体 → 硬直后退',3)]:
        seq=[E('Chain0',0,-3),E('Exhale3',.29),E('Yank',.406),E('RockDrag',.615),E('Step0',.8,-3),E('Prop',1.8),E('ResonanceWind',1.679)]
        for i in range(idx):
            at=2.6+i;j=[0,1,3,2,0,3,1,0,2,3][i]
            seq+=[E('Palm'+str(j),at,-1,.18),E('Wave'+str((j+1)%4),at+.18,0),E('Chain'+str(j),at+.575,-7,.26)]
            if i in (0,3,6,9):seq+=[E('Exhale'+str(i%4),at-.253,-2)]
        if idx==10:seq+=[E('Yank',12.63,-4),E('NearRock',13.04,-5),E('Recover',13.48,-6)]
        else:seq+=[E('SealHit',3.23),E('SealHit',4.13),E('SealHit',4.408),E('SealBreak',5.27,2),
            E('Hurt',5.31,-1),E('Chain2',5.49,-2),E('Step3',5.74),E('Step1',6.14),E('Step0',6.57),E('Recover',6.84,-1)]
        preview(k,tag,'震碑',14.92 if idx==10 else 8.55,seq)
    preview('react','受击 → 击退 → 眩晕','受击与死亡',5.45,[E('Hurt',.02),E('Push',1.41),E('Stun',2.92)])
    preview('death','负碑倒地 · 断气与压地','受击与死亡',3.81,[E('LastBreath',0),E('Release',.32,-2),E('BodyFall',.98),E('NearRock',1.12,-4),E('Chain2',1.47,-4)])
    preview('dualdeath','双持倒地 · 脱手与铁链回落','受击与死亡',3.69,[E('LastBreath',0),E('Release',.32,-2,-.37),E('Prop',.64,-5,.34),E('BodyFall',.92,1),E('Chain0',1.27,-1),E('RockDrag',1.76,-6,.36)])

def segue(order,pause=.41):
    tracks=[]
    for name,first,last in order:
        music=scenes[name][samples(first):samples(last)] if last else scenes[name][samples(first):]
        tracks+=[fade(music,.002,.075),np.zeros((samples(pause),2))]
    return np.concatenate(tracks[:-1])
info={}
for style in ['A','B']:
    stemdir=art/'Candidates'/style
    stemdir.mkdir(exist_ok=True,parents=True)
    listings=[];scenes={};stems={};data={}
    produce()
    scenes_for_review()
    full=segue([(row['id'],0,0)for row in listings])
    demo=segue([('transform',0,5.75),('leftslash',.0,2.26),('leap',.49,3.64),('farstone',.39,3.25),('break',2.25,7.83),('dualdeath',0,3.58)],.23)
    for tag,buf in [('Full',full),('Highlights',demo)]:
        mp3(out/(style+'_'+tag+'.mp3'),buf)
        if tag=='Highlights':sf.write(out/(style+'_'+tag+'.wav'),buf,SR,subtype='PCM_24')
    info[style]=dict(scenes=listings,cues=data,full_s=len(full)/SR,highlights_s=len(demo)/SR)
    print(style,len(stems),'cues',len(listings),'scenes',len(full)/SR,'s',flush=True)
    print({k:info[style]['cues'][k]['measures']for k in ('ThrowLand','LeapLand','FarRock')},flush=True)
    wav.cache_clear()
source_dir=Path(sys.argv[1]).parent
(art/'Receipts/provenance.json').write_text(json.dumps(dict(seed=seed,model_id=None,
    method='Local recorded and existing project sounds. New Foley edits, transient envelopes, filter banks, spatial chamber responses. No new generative model used.',
    rights='Local project audition. Rights of individual sources remain in force. No public redistribution.',
    order=['source','time','active_db','start','duration','hp_hz','lp_hz','playback_rate','reversed','attack_s','release_s'],
    sources=receipts),indent=2,ensure_ascii=False),encoding='utf8')
(art/'Receipts/manifest.json').write_text(json.dumps(info,indent=2,ensure_ascii=False),encoding='utf8')
(art/'Receipts/sources.json').write_text(json.dumps({name:str(art/'Raw'/Path(catalog[name]).name)for name in receipts},indent=2,ensure_ascii=False),encoding='utf8')
(out/'playlist.json').write_text(json.dumps(info['A']['scenes'],ensure_ascii=False,indent=2),encoding='utf8')
