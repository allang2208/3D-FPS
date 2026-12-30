"""Belltail Serpent / R1. Gesture-based Foley, audition only. No write into Content."""
from pathlib import Path
import argparse, sys, hashlib, json, subprocess
import numpy as np
from scipy import signal
import imageio_ffmpeg

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'CandleHusk'))
import compose_candlehusk_r1 as f
from compose_candlehusk_r1 import N,RATE,add,db,active,tone,envelope,match

BATCH='Audition_R1_20261229'
SEED=29122453
NAMES=['砂鳞低嘶','沉铜钟尾','幽谷回啸','巨蟒震怒']
# Time in the audition follows the inverse of BelltailPursuit::ClipSeconds.
def at(move,frame):
    if move=='Sweep':return frame/(60*1.22)
    mark,rate={'Bite':(36,1.36),'Lunge':(61,1.35),'Slam':(166,1.28),'Brake':(0,1.65)}.get(move,(0,1.))
    return (min(frame,mark)+max(frame-mark,0)/rate)/60.

BEATS=[(36+90*i)/60 for i in range(10)]
SCENES=[('Awake','苏醒',0.),('Idle','盘踞',2.65),('Crawl','缓行',8.4),('Rush','追击',10.6),('Brake','急停',12.65),
        ('Bite','毒牙啃咬',13.50),('Sweep','尾锤横扫',14.94),('Lunge','盘身扑咬',16.55),
        ('Slam','重砸双咬',18.35),('Shriek','音波尖啸',22.35),('Resonate','巨钟蓄力',24.40),
        ('Whip','甩尾击钟',28.45),('Counter','连续反制',30.75),('Break','破势露喉',34.35),
        ('Hurt','受击',40.60),('Push','击退',41.40),('Stun','眩晕与恢复',42.60),('Death','死亡',45.)]
LABELS={'Awake':'苏醒','Idle':'盘踞呼吸','Rattle':'尾部轻颤','Start':'起步','Crawl':'缓行循环','Rush':'追击循环','Brake':'收身',
        'Bite':'毒牙咬合','FangHit':'毒牙命中','Sweep':'尾锤横扫','SweepDrop':'横扫落锤','TailHit':'蛇尾命中',
        'Lunge':'盘身扑咬','RearDrop':'身后落锤','Slam':'重砸接两咬','SlamDrop':'正面重砸','Shriek':'音波尖啸',
        'ShriekHit':'尖啸命中','Gather':'蓄力起音','Resonate':'蓄力循环','Release':'收势','Whip':'甩尾击钟动作',
        'Lift':'十拍提锤','Beat1':'落锤一','Beat2':'落锤二','Beat3':'落锤三','Wave':'地面扩散',
        'Counter1':'首次反制','Counter2':'二次反制','Break':'三拍破势','Expose':'弱点暴露','Expose6':'反制后六秒眩晕','Hurt1':'受击一',
        'Hurt2':'受击二','Push':'击退摩擦','StunIn':'眩晕倒伏','Stun':'眩晕循环','Recover':'恢复',
        'Death':'死亡余息','Fall':'身躯坠落','TailFall':'尾锤坠落'}
LOOPS=['Idle','Crawl','Rush','Resonate','Stun']
EDITS={}


def prepare(base):
    f.libraries(base)
    root=base/'ArtProduction/SourceAssets'
    mon=root/'Monsters'
    d=f.ROOT/'SourceAssets'
    def register(key,path,**info):
        ref=path.relative_to(f.ROOT if path.is_relative_to(f.ROOT) else base).as_posix()
        f.FILES[key]=(path,ref,{'use':'Existing project material, internal audition. Underlying rights retained.',**info})
    mimic=root/'WorldGeneration/QuarryCavern/MimicCaller/Audio/V2_Emotion_20261213'
    meta=json.loads((mimic/'shriek/provenance.json').read_text(encoding='utf-8-sig'))
    register('screech',mimic/'Masters/S_MimicCaller_Shriek.wav',model=meta.get('model_id'),
             weight_license=meta.get('license'),batch_seed=meta['request'].get('seed'),
             master_record=(mimic/'Masters/master_manifest.json').relative_to(base).as_posix())
    register('arenaBell',root/'WorldGeneration/HedgeMaze/ThornBellR1/SW_ThornBell.wav',
             usage='Audition context only, existing T4 world bell. Never add to monster package.')
    lb=mon/'ObeliskCourtLords/Loadbearer'
    for key in 'RockDrag Flesh0 Flesh1 StoneNear StoneFar Chain0 Chain3 BodyFall Breath Wave0 LastBreath'.split():
        register(key,lb/'Audio_V43_20261222/FinalMasters'/('SW_LB_'+key+'.wav'))
    for key in 'Gore_Bone_Crack_01 SW_Stone_Break_C S_SupportBeam_FistSlam S_SupportBeam_Sweep S_TJ_Stage3_VacuumInhale S_M09_Resonance_V09 S_Shield_Shockwave_01 Impact_Dirt_0 S_Thunder_I'.split():
        register(key,lb/'Impact_V42_20261222/Raw'/(key+'.wav'))
    for k in 'Hem Inhale Rim'.split():
        register('dn'+k,mon/'DrownedNun/Game_R11/Audio'/('S_DN_'+k+'.wav'))
    for k in ['leaves01','leaves02','gravel','mud02']:
        register(k,d/'FreeFootsteps20260913/Wav'/('S_'+k+'.wav'))
    register('ghost',d/'HangingBellIdleGhostBreath20261018/Audio/S_M09_Idle.wav',
             license='CC0-1.0',url='https://opengameart.org/content/ghost-breath',author='qubodup')
    register('air',d/'M10ChenXia20261003/AudioV1/Wav/S_M10_Gas.wav',record='SourceAssets/M10ChenXia20261003/AudioV1/README.md')
    register('jet',d/'DragonBreathAudio20261019/Audio/S_DragonBreath_Loop.wav')
    scout=d/'M10ChenXia20261003/AudioScout'
    for id_num,key in [('466830','snarl'),('467701','bite'),('431527','rumble'),('834075','wet'),('621005','growl')]:
        register(key,next((scout/'Previews').glob(id_num+'*.mp3')),license='CC0-1.0',
                 url='https://freesound.org/s/'+id_num+'/',quality='MP3 preview, not lossless')
    for pack,names,page in [('pack1','spit_01 spit_03 grunt_04 hurt_02 hurt_04 roar_02 eat_03','80-cc0-creature-sfx'),
                            ('pack2','slime_03 slime_05 breath_02 die_04 roar_04 roar_06','80-cc0-creture-sfx-2')]:
        for k in names.split():
            register(k,scout/'OGA_Packs'/pack/(k+'.ogg'),license='CC0-1.0',url='https://opengameart.org/content/'+page)
    for k in ['swish_2','swish_3','swish_4']:
        register(k,d/'HeartPiercingArrowAudioCandidates20261026/Sources'/(k+'.wav'),license='CC0-1.0',
                 record='SourceAssets/HeartPiercingArrowAudioCandidates20261026/Sources/StillNorth-sources.json')


class Part(f.Part):
    def __init__(self,dur,s,seed):
        super().__init__(dur,s)
        self.rng=np.random.default_rng(seed)
        self.seed=seed

    def flex(self,key,t,g,begin,span,d,lo,hi,bend=0.,rev=False,attack=.018,release=.12,ripple=0.):
        # Airflow accelerates and falls in pitch along a continuous recorded texture.
        x=f.read(key,begin,span)
        if rev:x=x[::-1]
        u=np.linspace(0.,1.,N(d))
        y=np.interp((u+bend*u*(1.-u))*(len(x)-1),np.arange(len(x)),x)
        y=tone(y,lo,hi)
        if ripple:y*=.72+.28*np.cos(2*np.pi*ripple*d*(u+.095*u*(1.-u)))
        envelope(y,attack,release)
        add(self.x,t,y,db(g)/active(y))
        self.edits.append(dict(source=key,at=t,level=g,window=[begin,span],length=d,band=[lo,hi],
                               rate_curve=bend,reverse=rev,attack=attack,tail=release,ripple=ripple))

    def hiss(self,t,d,g,n=0,strong=False):
        s=self.style
        # The throat is a band-limited air recording. No metallic attacks in the mouth layer.
        self.flex('air',t,g+[0,-4,-2,-5][s],1.57+(n%4)*.49,min(2.32,d*1.33),d,
                  [1410,728,1100,640][s],[13400,6900,10300,7500][s],.19,False,min(.078,d*.14),d*.32)
        self.flex('jet',t+.008,g-6,.37+.22*(n%4),min(2.63,d*.98),d*.90,390,6920,-.13,True,.05,d*.29)
        if s==0:
            self.flex('ghost',t+.013,g-5,.54,.79,d*.78,690,9960,.15,False,.029,d*.26)
            self.flex('breath_02',t+.059,g-9,.02,.28,d*.51,1090,14500,.24,True,.023,d*.14)
        elif s==1:
            self.flex('rumble',t,g-2,.28+.41*(n%4),min(2.,d*.94),d,70,1760,.18,False,.05,d*.34)
            self.flex('dnInhale',t+.024,g-5,.16,.81,d*.84,162,4280,-.13,False,.053,d*.26)
        elif s==2:
            self.flex('S_M09_Resonance_V09',t,g-3,2.03+.12*(n%3),1.15,d*.94,126,3500,.18,True,.09,d*.31,11)
            self.flex('ghost',t+.017,g-2,.70+.19*(n%4),min(1.7,d*1.13),d*.97,190,6800,-.31,True,.055,d*.3)
        else:
            self.flex('growl',t,g-1,.07+.33*(n%4),min(1.48,d*.81),d,55,3200,.32,False,.031,d*.29,24)
            self.flex('snarl',t+.029,g-4,.72 if n%2 else 1.72,.68,d*.8,176,5880,.16,False,.028,d*.22)
        if strong:
            self.flex('snarl',t+.018,g+[-8,-4,-7,0][s],1.73,.81,d*.82,103,6710,.32,False,.014,d*.27)
            if s==2:self.flex('screech',t+.041,g-4,1.41,.807,d*.86,330,6320,-.21,False,.061,d*.31)

    def scales(self,t,d,g,i=0):
        s=self.style
        # Two contact zones: broad ventral friction plus irregular individual overlaps.
        self.flex('gravel',t,g-5,.008,.418,d,128,2950,.19,False,.038,d*.26)
        self.flex('RockDrag',t,g+[-6,-4,-8,-1][s],.11+.16*(i%3),.73,d,60,1520,-.2,True,.044,d*.23)
        self.flex('wet',t+.013,g-7,[22.12,50.62,72.42][i%3],.409,d*.92,130,4500,.25,False,.046,d*.19)
        for j in range(max(3,int(15*d))):
            q=j/max(3,int(15*d))
            grain=min(.133,d*(1-q))
            self.layer('leaves0'+str(1+(i+j)%2),t+q*d+self.rng.uniform(.0,.019),
                       g+[-5,-10,-12,-9][s]+self.rng.uniform(-3,2),self.rng.uniform(.72,1.34),
                       self.rng.uniform(.01,.19),grain,510,11100,.011,.036,j%3==0)
        if s==2:self.flex('air',t,g-5,1.63,.77,d,511,7100,.32,True,.044,.16)

    def tail(self,t,g,i=0,size=.5):
        # Cast bronze with a loose ring and short asymmetric dry rattle. This is not the arena toll.
        s=self.style
        amp=g+[-3,1,-2,-4][s]
        k=i%4
        self.layer('metal_clanks_rs',t,amp,.84+.046*k,[12.144,.653,4.174,13.804][k],.19,223,7700)
        self.layer('ForgeHammerImpact',t+.013,amp-3,.83,.15,.086,100,7600,ring=([313,186,446,138][s],size))
        delay=0.
        for j in range([7,3,4,3][s]):
            j0=(j+i)%4
            self.layer('armor_chinks',t+.034+delay,amp-4-j*1.4,self.rng.uniform(.92,1.43),
                       [66.604,123.169,53.724,71.8][j0],.075,840,13300,.002,.033)
            delay+=self.rng.uniform(.023,.054)
        if s==1:self.layer('dnRim',t+.034,amp-3,.66,0.,.51,200,8900,.005,.22)
        if s==2:self.layer('Impact_Glass_1',t+.021,amp-8,.97,0.,.063,ring=(579,size*.97))

    def snap(self,t,g,i=0):
        # Fang occlusion belongs to the animated jaw. The wet victim impact is a separate one-shot.
        s=self.style
        self.hiss(t-.281,.288,g-4,i)
        self.layer('swish_4',t-.14,g-2,.88,0,.242,161,9800,.008,.063)
        self.layer('Gore_Bone_Crack_01',t-.014,g-1,[1.22,.94,1.13,.75][s]*(1+.07*(i%2)),.22,.19,164,11500,.002,.08)
        self.layer('spit_03',t-.005,g-5,1.22,0,.166,447,11500,.004,.061)
        self.layer('eat_03',t+.017,g-7,.88,.008,.168,122,6740)
        if s==3:self.layer('roar_04',t-.103,g-2,.93,.049,.51,70,3700,.029,.139)

    def impact(self,t,g,i,heavy):
        s=self.style
        speed=[1.05,.89,1.08,.76][s]*(1.+[.02,-.052,.07][i%3])
        self.layer('Impact_Stone_'+str(1+i%2),t,g-1,.71*speed,0.,.18,75,10900,.0008,.068)
        self.layer('S_SupportBeam_FistSlam',t,g,speed,0.,.91 if heavy else .56,46,3560,.001,.235)
        self.layer('StoneNear',t+.009,g-4,.96*speed,.087,.72,68,5910,.003,.24)
        self.tail(t+.026,g-(4 if heavy else 5),i,.98 if heavy else .59)
        if heavy:
            self.layer('SW_Stone_Break_C',t+.028,g-8,1.05,.0,.78,230,11300,.009,.22)
            self.flex('S_Thunder_I',t+.015,g+[-8,-6,-8,-3][s],.52,1.34,1.15,48,460,.19,False,.017,.38)
        if s==0:self.scales(t+.058,.461,g-5,i)
        if s==2:self.flex('S_M09_Resonance_V09',t+.031,g-5,2.28,.83,.68,146,3700,.26,False,.034,.29)
        if s==3:self.layer('BodyFall',t+.003,g-4,.81,.0,.48,53,1100,.001,.18)

def create(s):
    waves={}
    serial=0
    def start(sec):
        nonlocal serial
        serial+=1
        return Part(sec,s,SEED+s*1000+serial)
    def save(key,p,gain=-18.,end=.085):
        loop=key in LOOPS
        waves[key]=p.mix(gain,end,loop)
        EDITS['ABCD'[s]+'_'+key]=dict(seed=p.seed,target=gain,loop_overlap=.65 if loop else 0.,
                                     tail=end if not loop else 0.,layers=p.edits)
    p=start(2.5)
    p.scales(.035,.88,-4,0)
    p.flex('dnInhale',.168,-4,.01,.92,.58,129,4540,-.32,True)
    p.hiss(.701,1.39,0,0,True)
    p.layer('Sword_Swing_Heavy_01',.569,-6,1.18,.04,.53,75,4300)
    p.tail(1.754,-6,1,.64)
    p.scales(1.79,.601,-9,2)
    save('Awake',p,-17.7,.132)
    p=start(5.6+.65)
    p.layer('Wind_Howling_Storm_01',0,-13,.8,5.26,6.7,75,940)
    p.flex('Breath',.32,-7,.03,2.93,2.6,90,1800,.2,False,.14,.55)
    p.hiss(.86,1.34,-4,1)
    p.scales(2.17,.56,-9,2)
    p.hiss(2.97,1.06,0,2)
    p.layer('spit_03',3.17,-9,1.31,.012,.126,780,11800)
    p.layer('spit_03',3.332,-13,1.26,.02,.11,860,12300)
    p.scales(4.033,.719,-9,0)
    p.hiss(5.,.94,-6,0)
    save('Idle',p,-23.1)
    p=start(.81)
    p.tail(0.,0,0,.57)
    save('Rattle',p,-21.)
    p=start(62/60)
    p.scales(.015,.889,0,1)
    p.tail(.412,-6,2,.412)
    save('Start',p,-20.)
    for key,speed in [('Crawl',205.),('Rush',420.)]:
        dur=416./speed
        p=start(dur+.65)
        p.flex('RockDrag',.0,-6,.07,1.19,dur+.649,85,2090,.09)
        for j,t in enumerate([.12,.615,1.12]):
            p.scales(dur*t,.39*dur,-1.7 if j%2 else 0,j)
        p.hiss(.41*dur,.378*dur,-6,1)
        p.tail(.736*dur,-11,3,.342)
        save(key,p,-20.6 if key=='Crawl' else -18.9)
    p=start(at('Brake',70))
    p.scales(.0,.667,0)
    p.tail(.274,-5,1,.337)
    save('Brake',p,-19.2)
    p=start(at('Bite',87))
    p.scales(.0,.39,-8,2)
    p.snap(at('Bite',32),0,0)
    p.hiss(.684,.432,-9,2)
    save('Bite',p,-17.38)
    p=start(.46)
    p.layer('Impact_Flesh_0',0,0,.91,0,.119,63,7500,.0006,.034)
    p.layer('bite',.003,-3,[1.05,.86,1.17,.73][s],.592,.337,137,9630,.001,.121)
    p.layer('slime_03',.031,-6,1.2,.07,.27,230,8100)
    save('FangHit',p,-16.9)
    p=start(at('Sweep',96))
    p.scales(.002,.43,-6,2)
    p.tail(.218,-8,0,.38)
    t=at('Sweep',43)
    p.hiss(t-.236,.356,-7,2)
    p.layer('S_SupportBeam_Sweep',t-.26,0,1.,0.,.623,59,7320,.039,.192)
    p.layer('swish_2',t-.075,-4,.87,.0,.32,264,11700)
    p.tail(t+.034,-5,1,.368)
    p.scales(at('Sweep',68),.338,-9,1)
    save('Sweep',p,-17.35)
    p=start(.49)
    p.layer('Flesh0',0.,0.,.82,0,.39,62,3600)
    p.layer('Impact_Flesh_0',.007,-3,.86,0.,.12,130,8200)
    p.layer('Gore_Bone_Crack_01',.016,-7,.96,.211,.19,238,9390)
    save('TailHit',p,-16.4)
    p=start(at('Lunge',99))
    p.scales(.018,.517,-4)
    p.tail(.172,-8,1,.404)
    p.hiss(.185,.557,-4,3,True)
    p.layer('Sword_Swing_Heavy_01',.43,-4,.8,.0,.45,50,3230,.038,.116)
    p.snap(at('Lunge',46),0,1)
    p.scales(1.046,.414,-6,1)
    save('Lunge',p,-17.5)
    p=start(at('Slam',240))
    p.scales(.0,.735,-6)
    p.hiss(.22,.94,-3,1)
    p.tail(.689,-4,3,.482)
    p.flex('S_TJ_Stage3_VacuumInhale',.499,-6,.025,.777,.731,70,4860,-.28)
    p.layer('Sword_Swing_Overhead_01',1.046,-2,.93,.0,.456,54,7060,.043,.182)
    p.snap(at('Slam',109),-1.8,0)
    p.snap(at('Slam',149),0,1)
    p.scales(2.648,.862,-6,0)
    p.tail(2.825,-9,0,.668)
    save('Slam',p,-17.91)
    for i,key in enumerate(['SweepDrop','RearDrop','SlamDrop']):
        p=start(1.36 if i==2 else .95)
        p.impact(0.,0,i,i==2)
        save(key,p,-15.6 if i==2 else -16.99,.16)

    # Shape the airborne cone so its energy builds from frame 18, then opens on 34 and dies past 77.
    p=start(111/60)
    t0,t1=34/60,77/60
    p.scales(.016,.378,-9,2)
    p.flex('dnInhale',.104,-6,.055,.85,.453,115,6140,-.36,True)
    p.flex('S_TJ_Stage3_VacuumInhale',.298,-3,.375,.43,.28,80,5620,-.22,False,.034,.016)
    p.hiss(t0-.012,.884,-1,2,True)
    p.flex('screech',t0,[-6,-8,0,-5][s],1.42,.89,t1-t0+.105,254,6900,.25,False,.018,.119,6.4)
    p.flex('S_M09_Resonance_V09',t0,[-9,-4,-3,-6][s],2.13,1.47,.773,120,2540,-.14,True,.029,.117,6.4)
    p.layer('S_Shield_Shockwave_01',t0,-5,1.15,0.,.439,63,2350)
    if s==1:p.tail(t0,-4,0,.94)
    p.flex('ghost',t1,-9,.51,.87,.54,327,8340,.43,False,.047,.216)
    save('Shriek',p,-17.7)
    p=start(.36)
    p.flex('S_M09_Resonance_V09',0.,0,2.304,.583,.358,130,2720,.26,True,.006,.134,15.)
    p.layer('Impact_Dirt_0',.0,-4,.68,0.,.119,65,1300)
    save('ShriekHit',p,-19.52)

    p=start(71/60)
    p.scales(.011,.838,-3)
    p.tail(.465,-2,0,.629)
    p.flex('S_TJ_EternalCore_Hum',.173,-5,.1,1.24,.998,90,1370,-.17)
    save('Gather',p,-19.6)
    p=start(1.60+.65)
    p.layer('S_TJ_EternalCore_Hum',0,-7,.88,.32,2.35,77,870)
    p.hiss(.112,.549,-7,2)
    p.hiss(.862,.756,-4,1)
    p.tail(.238,-4,2,.461)
    p.tail(.937,0.,0,.676)
    p.tail(1.838,-4,2,.385)
    save('Resonate',p,-19.2)
    p=start(76/60)
    p.scales(.009,1.132,-3,2)
    p.hiss(.341,.74,-2,0)
    p.tail(.145,-5,3,.584)
    save('Release',p,-19.25)
    p=start(117/60)
    p.hiss(.014,.649,-4,2)
    p.tail(.324,-4,1,.397)
    p.layer('Sword_Swing_Overhead_01',.571,0,.85,.0,.549,86,8980,.034,.16)
    p.layer('swish_4',.755,-2,.91,0.,.348,230,12400)
    p.tail(.93,-9,2,.51)
    p.scales(1.155,.693,-9,2)
    save('Whip',p,-17.3)
    # TailDrum layers: one 1.50 s pose, three independently selectable impacts, wave ONLY if not countered.
    p=start(1.50)
    p.scales(0.,.477,-6,0)
    p.tail(.173,-3,1,.371)
    p.layer('Sword_Swing_Heavy_01',.299,0,.94,0.,.38,53,7140,.027,.108)
    p.layer('swish_3',.477,-3,.94,0.,.175,111,7490)
    p.scales(.812,.62,-9,2)
    save('Lift',p,-19.4)
    for i in range(3):
        p=start(1.28)
        p.impact(0.,0,i,True)
        save('Beat'+str(i+1),p,-16.02,.16)
    p=start(.82)
    p.layer('S_Shield_Shockwave_01',.0,-3,.88,0.,.64,53,3250,.005,.28)
    p.flex('Wave0',.0,0,.072,1.04,.81,48,5600,.33,False,.022,.25)
    p.flex('Wind_Howling_Storm_01',.05,-6,16.,.93,.64,235,8730,.27)
    save('Wave',p,-18.7)
    for i in range(2):
        p=start(.811)
        p.flex('Chain3',0.,-3,.028,.59,.43+i*.078,229,7640,-.39,True,.016,.051)
        p.layer('Impact_Metal_0',.002,-1,.87,0,.061,ring=(264+i*73,.65))
        p.flex('dnRim',.29,-4,.01,.474,.436,217,7360,.31,False,.009,.18)
        p.layer('Impact_Glass_1',.397,-7,.93+.13*i,.0,.183,843,9700)
        save('Counter'+str(i+1),p,-18.3)
    p=start(1.24)
    p.layer('SW_Stone_Break_C',0.,0.,1.14,0.,1.18,80,11600,.001,.312)
    p.layer('Impact_Metal_1',.012,-3,1.,0,.121,ring=(196,.95))
    p.layer('S_M27_CloakExit',.035,-4,.78,0,.367,158,8300)
    p.tail(.185,-6,1,.64)
    save('Break',p,-16.8,.211)

    for key,d in [('Expose',3.6),('Expose6',6.)]:
        p=start(d)
        p.hiss(.0,.491,-1,0,True)
        p.layer('S_Bellow_BodyFall',.309,0.,.91,0,.517,51,3050)
        p.tail(.355,-4,1,.426)
        length=d-27/60-37/60
        p.flex('Breath',.45,-6,.278,3.52,length,98,2406,.14,False,.164,.286)
        for j,frac in enumerate([.083,.42,.76]):
            p.hiss(.45+frac*length,min(.83,length*.222),-5-j,1+j)
            p.layer('Flesh1',.438+frac*length,-10,.89,.011,.256,62,1500)
        p.scales(d-.604,.559,-5,1)
        p.tail(d-.438,-5,2,.358)
        save(key,p,-19.7)
    for i in range(2):
        p=start(41/60)
        p.layer('Impact_Flesh_0',.0,-2,.77,.0,.121,62,7150)
        p.layer('Flesh1',.0,-4,.92,0,.39,67,2250)
        p.hiss(.029,.468,0.,i,True)
        p.layer('hurt_0'+str(2+i*2),.044,-6,.84+i*.23,.021,.369,128,4550)
        p.tail(.147,-8,i,.33)
        save('Hurt'+str(i+1),p,-18.24)
    p=start(66/60)
    p.layer('Flesh0',.0,-2,.84,.013,.32,73,3100)
    p.scales(.045,.909,-1)
    p.hiss(.075,.619,-2,0)
    p.tail(.441,-4,2,.509)
    save('Push',p,-18.36)
    p=start(28/60)
    p.hiss(0.,.397,0.,3)
    p.layer('StoneNear',.112,-1,.98,.084,.29,70,3740)
    p.scales(.065,.37,-5)
    save('StunIn',p,-18.)
    p=start(2.4+.65)
    p.flex('rumble',0.,-6,.112,2.76,3.02,70,963,-.09)
    p.hiss(.436,.725,0.,0)
    p.hiss(1.533,.571,-3,1)
    p.tail(1.846,-7,1,.437)
    save('Stun',p,-22.4)
    p=start(43/60)
    p.hiss(.006,.651,-.8,2)
    p.scales(.085,.582,-2,1)
    p.tail(.264,-6,0,.354)
    save('Recover',p,-19.1)
    p=start(2.8)
    p.hiss(.012,1.047,0.,2,True)
    p.flex('die_04',.09,-4,.021,.65,1.316,107,5400,.41,False,.032,.337)
    p.scales(.391,1.166,-6,1)
    p.flex('LastBreath',.892,-2,.061,1.84,1.809,92,6300,.36,False,.056,.46)
    p.flex('air',1.289,-5,1.84,1.63,1.42,1150,8600,.16,False,.05,.481)
    save('Death',p,-18.3,.24)
    p=start(1.13)
    p.layer('BodyFall',0.,0.,.94,.012,1.0,51,2100,.001,.24)
    p.layer('gravel',.099,-6,.7,.067,.413,223,8300)
    p.layer('Flesh1',.21,-4,.81,0,.428,69,3300)
    p.layer('Impact_Stone_1',.278,-6,.67,0,.18,69,6210)
    save('Fall',p,-17.36,.12)
    p=start(1.09)
    p.tail(.0,0.,2,.91)
    p.layer('Impact_Stone_2',.001,-1,.7,0.,.179,90,8910)
    p.tail(.173,-10,3,.487)
    p.layer('metal_scrape_clt',.227,-8,.82,1.447,.39,380,6300)
    save('TailFall',p,-18.12,.172)
    return waves


def ctxbell(seconds,rate=1.):
    x=f.read('arenaBell',0.,8.98)
    x=signal.resample(x,round(len(x)/rate))[:N(seconds)]
    return match(envelope(x,.001,min(.675,seconds*.28)),-20.3)


def drum(w,counter):
    # Stage the existing room bell only when a player returns the strike.
    x=np.zeros(N(4.88 if counter else 15.))
    for i,t in enumerate(BEATS[:3] if counter else BEATS):
        scale=[1.,.91,.96,1.04,.93][i%5]
        add(x,t-.6,w['Lift'] if not (counter and i==2) else envelope(w['Lift'][:N(.6)].copy(),.004,.023),scale*.79)
        add(x,t,w['Beat'+str(1+i%3)],scale*(.49 if counter else .90))
        if counter:
            add(x,t-.04,ctxbell(1.5,.996),.61)
            add(x,t,w[['Counter1','Counter2','Break'][i]],.82 if i<2 else 1.)
        else:
            add(x,t+.25,w['Wave'],.65)
    return envelope(x,.003,.077)


def mix(x):
    # Garden reflections on the audition only.
    h=np.zeros(N(.197))
    for t,a in [(.014,.081),(.027,-.071),(.054,.052),(.079,-.034),(.116,.023),(.157,-.015)]:
        h[N(t)]=a
    y=x+signal.fftconvolve(tone(x,127,7400),h)[:len(x)]
    return match(1.31*np.tanh(y/1.31),-18.85)


def reel(w):
    x=np.zeros(N(48.))
    def put(t,key,level=0.,duration=None):
        z=w[key]
        if duration:z=envelope(np.resize(z,N(duration)),.025,.077)
        add(x,t,z,db(level))
    put(0.,'Awake')
    put(2.65,'Idle',0,5.6)
    put(2.65+4.28,'Rattle',-5.)
    put(8.40,'Crawl',0,416/205)
    put(10.6,'Rush',0,832/420)
    put(12.65,'Brake')
    put(13.50,'Bite')
    put(14.94,'Sweep')
    put(14.94+at('Sweep',44),'TailHit',-2.)
    put(14.94+at('Sweep',63),'SweepDrop',-1.6)
    put(16.55,'Lunge')
    put(16.55+at('Lunge',46),'FangHit',-1.7)
    put(16.55+at('Lunge',58),'RearDrop',-1.8)
    put(18.35,'Slam')
    put(18.35+at('Slam',80),'SlamDrop',-1.3)
    for k in (109,149):put(18.35+at('Slam',k),'FangHit',-2.)
    put(22.35,'Shriek')
    put(22.35+.88,'ShriekHit',-5.)
    put(24.40,'Gather')
    put(24.40+71/60,'Resonate',0.,1.6)
    put(24.40+71/60+1.6,'Release')
    put(28.45,'Whip')
    add(x,28.45+53/60,ctxbell(1.49,1.005),.94)
    add(x,30.75,drum(w,True))
    put(34.35,'Expose6',-1.)
    put(40.60,'Hurt1')
    put(41.40,'Push')
    put(42.60,'StunIn')
    put(42.60+28/60,'Stun',0.,1.15)
    put(44.22,'Recover')
    put(45.,'Death')
    put(45.+1.165,'Fall',-1.)
    put(45.+1.897,'TailFall',-1.7)
    return mix(x)


def export(folder,name,x):
    wav=folder/(name+'.wav')
    f.write(wav,x)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-n','-i',str(wav),'-codec:a','libmp3lame','-q:a','2',str(folder/(name+'.mp3'))],check=True)


def generate(base):
    prepare(base)
    out=base/'ArtProduction/SourceAssets/Monsters/BelltailSerpent/Audio'/BATCH
    review=base/'ArtReviews/BelltailSerpent/Audio'/BATCH
    for folder in (out,review):folder.mkdir(parents=True,exist_ok=True)
    quick=[];grid=[];all_drums=[]
    for i,code in enumerate('ABCD'):
        stems=create(i)
        for key,x in stems.items():f.write(out/'Candidates'/code/(code+'_'+key+'.wav'),x)
        full=reel(stems)
        export(review,'PREVIEW_'+code,full)
        grid.append(dict(code=code,name=NAMES[i],stats=f.METRICS[-1],peaks=[int(np.abs(v).max()*1000) for v in np.array_split(full,540)]))
        normal=mix(drum(stems,False))
        export(review,'DRUM_'+code,normal)
        all_drums.append(normal)
        cut=np.zeros(N(10.))
        for t,start,d in [(0,5.48,1.89),(2.,13.50,1.094),(3.20,14.94,1.30),(4.59,18.68,2.88),(7.61,22.35,1.839)]:
            add(cut,t,envelope(full[N(start):N(start)+N(d)].copy(),.006,.087))
        quick.append(cut)
    export(review,'PREVIEW_ABCD',np.concatenate(quick))
    export(review,'DRUM_ABCD',np.concatenate(all_drums))
    record=dict(batch=BATCH,seed=SEED,model=None,method='Existing project recordings and CC0 cuts. No new remote inference.',
        rate=RATE,format='mono PCM24',groups=NAMES,scenes=SCENES,loops=LOOPS,
        sources=f.SOURCES,edits=EDITS,layer_fields='key,at,level,rate,start,dur,lo,hi,attack,tail,reverse,ring,stretch',
        game_seconds=dict(bite=at('Bite',32),sweep=at('Sweep',44),sweep_drop=at('Sweep',63),
                          lunge=at('Lunge',46),rear_drop=at('Lunge',58),slam=[at('Slam',k) for k in [80,109,149]],
                          shriek=[18/60,34/60,77/60],bell=53/60,drum=BEATS,front_delay=.25,break_stun=6.),
        motion=dict(distance_cm=416,reference_cm_s=[205,420],sweep_rate=1.22),
        scripts={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),Path(f.__file__)]},
        preview_notes='Individual contacts kept separate. The context bell is not part of any candidate. Full ten-beat reels and return strikes are demonstration mixes only.')
    for path,obj in [(out/'provenance.json',record),(out/'manifest.json',f.METRICS),(review/'metrics.json',[g['stats'] for g in grid])]:
        path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
    page=(HERE/'belltail_audition.html').read_text(encoding='utf-8')
    payload=dict(scenes=SCENES,sets=grid,labels=LABELS,batch=BATCH)
    (review/'index.html').write_text(page.replace('/*DATA*/',json.dumps(payload,ensure_ascii=False)),encoding='utf-8')
    print(json.dumps([g['stats'] for g in grid]+[f.METRICS[-2],f.METRICS[-1]]))
    print(len(EDITS),'stems',out,review)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--data-root',type=Path,required=True)
    generate(cli.parse_args().data_root.resolve())
