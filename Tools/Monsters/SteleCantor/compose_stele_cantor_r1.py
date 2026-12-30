"""Stele Cantor / R1. Assemble dry source candidates and in-context listening reels.
No UE imports. Reuse existing recordings at their native rate before gesture editing.
"""
from pathlib import Path
import sys, json, hashlib, argparse, subprocess
import numpy as np
from scipy import signal
import imageio_ffmpeg

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'CandleHusk'))
import compose_candlehusk_r1 as f
from compose_candlehusk_r1 import N, RATE, db, active, tone, envelope, match, add

BATCH='Audition_R1_20261229'
SEED=122924
NAMES=['耳畔千语','沉铜回响','黑潮呛鸣','群口嘶吼']
SCENES=[('Idle','闭面待机',0.),('Walk','巡行',3.35),('Alert','警觉',6.30),('Run','追击',7.80),
        ('Combo','环爪二连',9.65),('Right','右环挥空',12.30),('Left','左爪挥空',13.95),
        ('WideSpray','渊潮横扫',15.60),('Miss','飞扑落空',19.25),('Leap','蓄力与飞扑',21.80),
        ('Pin','按压三连喷',23.32),('Backstep','后撤',26.92),('Hurt','受击',28.30),('Stun','眩晕',29.73),
        ('Knockdown','击倒',31.35),('Down','倒地',32.70),('GetUp','扭身起立',34.80),('Death','死亡',37.32)]
LABELS={'Idle':'闭面待机循环','Alert':'警觉',**{'Walk'+str(j):'巡行 '+str(j) for j in range(1,5)},
        **{'Run'+str(j):'追击 '+str(j) for j in range(1,5)},'Combo':'右环左爪二连','Right':'青铜环单扫',
        'Left':'巨爪单扫','RingHit':'重环命中','ClawHit':'爪击命中','WideSpray':'渊潮横扫','Windup':'飞扑蓄力',
        'Flight':'腾空','Land':'扑空落地','Whiff':'扑空回收','Catch':'擒住按地','Pin':'三次近身喷射',
        'Backstep':'后撤跳','Hurt1':'受击一','Hurt2':'受击二','Stun':'眩晕循环','Knockdown':'侧摔',
        'Down':'倒地循环','GetUp':'扭身起立','Death':'群声消散','RingFall':'铜环触地'}
TIMES=dict(combo=[.60,1.20],single=.62,wide_flow=[.92,2.56],wide_damage_window=[.94,2.56],
           wide_pressure=[1.08,1.66,2.24],flight_range=[.48,.78],flight_preview=.62,
           pinned_flow=[1.12,2.94],pinned_pressure=[1.26,1.82,2.38],pin_length=3.60,
           miss=.85,backstep_move=[.24,.74],walk_frames=[37,81],run_frames=[24,51])
EDITS={}


def prepare(base):
    f.libraries(base)
    root=base/'ArtProduction/SourceAssets'
    mon=root/'Monsters'
    mimic=root/'WorldGeneration/QuarryCavern/MimicCaller/Audio/V2_Emotion_20261213'
    d=f.ROOT/'SourceAssets'
    def register(key,p,**source):
        rel=p.relative_to(f.ROOT if p.is_relative_to(f.ROOT) else base).as_posix()
        f.FILES[key]=(p,rel,{'usage':'Existing FPSGAME material; internal auditions only. Underlying rights retained.', **source})
    for kind,key,suffix in [('whisper','hush1','HallucinationWhisper_01'),
                            ('whisper','hush2','HallucinationWhisper_02'),('shriek','shriek','Shriek')]:
        info=json.loads((mimic/kind/'provenance.json').read_text(encoding='utf-8-sig'))
        register(key,mimic/'Masters'/('S_MimicCaller_'+suffix+'.wav'),model=info.get('model_id'),
                 weight_license=info.get('license'),batch_seed=info['request'].get('seed'),
                 master_record=(mimic/'Masters/master_manifest.json').relative_to(base).as_posix())
    register('ghost',d/'HangingBellIdleGhostBreath20261018/Audio/S_M09_Idle.wav',license='CC0-1.0',
             author='qubodup',url='https://opengameart.org/content/ghost-breath')
    register('fallwater',d/'QuarryCavernAudio20261208/FinalMasters/S_CAV_T4_AqueductWaterfall.wav')
    register('bell',root/'WorldGeneration/HedgeMaze/ThornBellR1/SW_ThornBell.wav')
    register('snap',mon/'AshenHornbearer/Audio/RawPool/Gore_Bone_Crack_01.wav')
    for k in ['splash1','splash2_deep','mud02','gravel']:
        register(k,d/'FreeFootsteps20260913/Wav'/('S_'+k+'.wav'))
    for k in 'Splash Drip Hush Inhale Tide Drown Rim WetL WetR FontDeep LanceHeavy Hem'.split():
        register('dn'+k,mon/'DrownedNun/Game_R11/Audio'/('S_DN_'+k+'.wav'))
    for k in 'Breath FreeBreath LastBreath Palm0 Palm1 Flesh0 Flesh1 Exhale1'.split():
        register('lb'+k,mon/'ObeliskCourtLords/Loadbearer/Audio_V43_20261222/FinalMasters'/('SW_LB_'+k+'.wav'))
    for pack,items,page in [
        ('pack1','breath burble_01 burble_02 eat_01 eat_02 eat_03 howl grunt_04 hurt_01 hurt_02 roar_02 scream_01 scream_02 spit_01 spit_02 spit_03','80-cc0-creature-sfx'),
        ('pack2','attack_04 breath_02 die_02 die_04 grunt_07 roar_04 roar_05 roar_06 slime_01 slime_02 slime_03 slime_04 slime_05 slime_08','80-cc0-creture-sfx-2')]:
        for key in items.split():
            register(key,d/'M10ChenXia20261003/AudioScout/OGA_Packs'/pack/(key+'.ogg'),
                     license='CC0-1.0',url='https://opengameart.org/content/'+page)
    for k in ['swish_2','swish_3','swish_4']:
        register(k,d/'HeartPiercingArrowAudioCandidates20261026/Sources'/(k+'.wav'),license='CC0-1.0',
                 record='SourceAssets/HeartPiercingArrowAudioCandidates20261026/Sources/StillNorth-sources.json')


class Voice(f.Part):
    def __init__(self,seconds,s,seed):
        super().__init__(seconds,s)
        self.rng=np.random.default_rng(seed)
        self.seed=seed

    def bend(self,key,t,g,start,span,length,lo=80,hi=9400,curve=0.,reverse=False,attack=.018,release=.11):
        # Moving pitch is produced by variable-rate traversal of recorded air / voice.
        x=f.read(key,start,span)
        if reverse:x=x[::-1]
        u=np.linspace(0.,1.,N(length))
        h=u+curve*u*(1.-u)
        y=np.interp(h*(len(x)-1),np.arange(len(x)),x)
        y=envelope(tone(y,lo,hi),attack,release)
        add(self.x,t,y,db(g)/active(y))
        self.edits.append(dict(source=key,at=t,gain=g,window=[start,span],seconds=length,band=[lo,hi],
                               bend=curve,reverse=reverse,attack=attack,tail=release))

    def mouths(self,t,d,g,accent=0):
        s=self.style
        # Stagger consonant grains among wet inner mouths, a deeper inhaling layer and thin outer voices.
        count=max(3,round([6.1,2.8,3.8,4.3][s]*d))
        for j in range(count):
            slot=t+d*(j+self.rng.uniform(0.,.28))/(count+1.0)
            grain=min(t+d-slot,self.rng.uniform(.15,.52))
            src='hush1' if (accent+j)%2 else 'hush2'
            self.bend(src,slot,g+[-2,-5,-6,-8][s]-self.rng.uniform(0.,6.),self.rng.uniform(.08,3.21),
                      grain*self.rng.uniform(.64,1.3),grain,270 if j%3 else 114,9300,
                      self.rng.uniform(-.32,.24),j%4==1,.024,.071)
        if s==0:
            self.bend('ghost',t,g-4,.39+.11*accent,1.53,d,166,8300,.16,accent%2==1,.074,.23)
            self.bend('dnInhale',t+.034,g-5,.016,.92,d*.87,130,3700,-.28,True,.071,.22)
        elif s==1:
            self.bend('lbBreath',t,g-2,.13,1.19,d,82,1430,.12,accent%2==0,.044,.23)
            self.bend('bell',t+.03,g-8,1.89,1.17,d*.93,107,803,.16,True,.127,.31)
        elif s==2:
            self.bend('burble_02',t,g-3,.044,.73,d*.84,125,6200,.16,False,.03,.18)
            self.bend('dnDrown',t+d*.19,g-4,.24,.96,d*.78,100,3700,.26,False,.034,.25)
        else:
            self.bend('lbFreeBreath',t,g-3,.32,1.03,d,75,2180,-.19,False,.08,.17)
            self.bend('grunt_07',t+.036,g-3,.01,.59,d*.73,103,3170,.17,accent%2==1,.024,.174)

    def split(self,t,g,i):
        # Wet lip separation is independent of the actual victim hit.
        s=self.style
        self.layer('slime_0'+str([1,3,5,8][i%4]),t,g+[-1,-5,1,-2][s],[.95,.73,.78,.65][s],.033,.28,163,9650,.008,.094)
        self.layer('eat_0'+str(i%3+1),t+.029,g-5,1.20,.036,.146,267,8020,.003,.052)
        self.layer('snap',t+.073,g+[-9,-4,-8,-3][s],.82,.205,.159,145,8400)

    def cry(self,t,d,g,i=0):
        s=self.style
        self.mouths(t,d,g-[1,4,4,5][s],i)
        if s==0:
            self.bend('shriek',t+.028,g-4,1.53,.769,d*.94,320,6700,-.14,False,.053,.24)
            self.bend('breath',t,g-2,.024,.55,d*.74,202,7600,.1,False,.037,.17)
        elif s==1:
            self.bend('roar_04',t,g,.01,.70,d*.93,91,2340,.23,False,.036,.188)
            self.layer('ForgeHammerImpact',t+.054,g-6,.8,.14,.122,144,7800,ring=(148,d))
        elif s==2:
            self.bend('roar_06',t,g-3,.035,.76,d,94,4440,.37,False,.045,.23)
            self.bend('burble_01',t+.039,g-3,.05,.78,d*.69,144,8530,.2,False,.032,.165)
            self.split(t+.011,g-6,i)
        else:
            self.bend('roar_05',t,g,.083,.92,d,55,5320,.25,False,.02,.21)
            self.bend('scream_0'+str(1+i%2),t+.052,g-4,.015,.718,d*.87,217,6950,.31,False,.032,.185)
            self.bend('howl',t+.114,g-7,.022,.6,d*.71,175,4260,-.13,False,.047,.142)

    def bronze(self,t,g,i=0,tail=.51):
        # The right forearm carries a loose bronze ring. Inharmonic response, no tonal sequence.
        s=self.style
        amp=g+[-3,1,-5,-3][s]
        self.layer('metal_clanks_rs',t,amp,.84+(i%3)*.047,[.655,4.175,12.142,13.807][i%4],.187,118,8400)
        self.layer('dnRim',t+.009,amp-4,.80,0,.31,223,9300)
        self.layer('ForgeHammerImpact',t+.003,amp-3,.79,.15,.084,128,7900,ring=([285,207,168,225][s],tail))
        if s==1:
            self.layer('bell',t+.019,amp-6,1.27,.21,tail*1.21,122,3290,.016,tail*.49)
        self.layer('armor_chinks',t+.064,amp-6,.87,[66.6,123.17,53.71,71.79][i%4],.16,410,11100)

    def slash(self,at,right,g=0.):
        s=self.style
        speed=[1.01,.84,.89,.8][s]
        if right:
            self.layer('Sword_Swing_Heavy_01',at-.036-.245/speed,g,speed,0,.65,57,7900,.056,.154)
            self.layer('swish_3',at-.12,g-3,.7,0,.32,147,8400)
            self.bronze(at-.039,g-3,1,.63)
            self.bronze(at+.2,g-11,2,.29)
        else:
            self.layer('Sword_Swing_Overhead_01',at-.04-.222/speed,g,speed,0,.53,63,9200,.036,.118)
            for j,offset in enumerate([-.096,-.057,-.014]):
                self.layer('swish_'+str(2+j),at+offset-.061,g-5+j,1.21-j*.109,0,.263,415,13300,.008,.119)
            self.layer('snap',at+.123,g-9,.9,.177,.18,185,7400)
        if s==0:self.bend('hush2',at-.265,g-3,2.10,.53,.51,435,11600,.22,True,.061,.15)
        if s==2:self.layer('dnSplash',at-.085,g-3,.79,0,.34,211,10200,.015,.13)
        if s==3:self.bend('attack_04',at-.232,g-2,.04,.68,.572,101,5550,.23,False,.019,.146)

    def flood(self,pinned):
        s=self.style
        t0,t1=(1.12,2.94) if pinned else (.92,2.56)
        surges=TIMES['pinned_pressure' if pinned else 'wide_pressure']
        self.mouths(.049,t0-.095,-6,1)
        self.bend('dnInhale',.083,-3,.035,.91,t0-.075,114,8200,-.39,False,.064,.044)
        self.split(t0-.167,-5,1)
        self.layer('fallwater',t0,-5 if pinned else -3,[.82,.69,.92,.63][s],2.8,3.1,81,10900,
                   .072,.277,stretch=t1-t0+.29)
        self.bend('dnTide',t0,-4,.013,1.13,t1-t0+.142,85,4200,.24,False,.06,.24)
        self.bend('hush1',t0+.01,[-4,-10,-8,-9][s],.26,1.6,t1-t0,530,10000,.04,True,.096,.144)
        for j,t in enumerate(surges):
            g=[-1,-2.5,0][j] if pinned else [-3,-2,-3][j]
            self.layer('dnLanceHeavy',t-.057,g,.91+j*.04,0,.47,65,9000,.005,.129)
            self.layer('spit_0'+str(1+j),t-[.073,.126,.013][j],g-[4,6,1,3][s],.86,[.038,.143,.016][j],.32,151,12100)
            self.layer('slime_0'+str([3,1,8][j]),t+.016,g+[-7,-9,-2,-6][s],.92,.055,.305,130,8300)
            self.layer('splash2_deep' if j!=1 else 'splash1',t+.062 if pinned else t+.154,g-5,
                       .88,.041,.44,161,10200,.009,.159)
            if s==1:self.bronze(t-.027,-8,j,.35)
            if s==3:self.bend('roar_02',t-.099,-4,.067,.48,.473,90,3030,.13)
            if s==0:self.bend('hush2',t-.068,-4,.79+j*.61,.442,.467,370,9890,-.17)
        self.layer('dnDrip',t1-.015,-9,1.01,.016,.63,213,10200,.049,.21)
        self.bend('breath_02',t1,-9,.002,.315,.521,211,8500,.44,False,.038,.21)

def create(s):
    stems={}
    serial=0
    def new(length):
        nonlocal serial
        serial+=1
        return Voice(length,s,SEED+1000*s+serial)
    def save(key,p,level=-18.,end=.082,loop=False):
        stems[key]=p.mix(level,end,loop)
        EDITS['ABCD'[s]+'_'+key]=dict(seed=p.seed,active_dbfs=level,loop_overlap=.65 if loop else 0.,
                                      final_fade=end if not loop else 0.,layers=p.edits)
    p=new(7.05)
    p.layer('Wind_Howling_Storm_01',0,-10,.79,4.6,7.3,72,1260)
    p.layer('ghost',.13,-7,.76,.0,3.26,232,7420,.18,.46)
    p.mouths(.39,2.05,-1,1)
    p.mouths(3.65,2.37,0,2)
    p.split(1.76,-10,2)
    p.bronze(2.51,-10,1)
    p.split(4.99,-8,1)
    p.bronze(5.93,-12,3)
    save('Idle',p,-22.3,loop=True)
    p=new(1.38)
    p.split(.002,-4,3)
    p.cry(.075,1.19,0,1)
    p.bronze(.168,-5,0,.76)
    save('Alert',p,-17.4,.138)

    for run in [False,True]:
        for i in range(4):
            p=new(.512 if run else .683)
            speed=[.94,1.06,1.,1.087][i]*(1.1 if run else 1.)
            p.layer('S_SupportBeam_Step0'+str(i+1),.0,0.,speed,0.,.32,49,2130)
            p.layer('dnWetL' if i%2==0 else 'dnWetR',.007,[-5,-6,-1,-4][s],speed*.87,0.,.45,90,7900)
            p.layer('Impact_Stone_'+str(1+i%2),.012,-7.,speed*.87,0.,.17,144,8300)
            p.layer('dnHem',.042,-8.,speed,.0,.332,320,10600,.02,.13)
            if i%2==1:p.bronze(.052,-8,i,.29)
            if s==0:p.bend('hush1',.063,-9,.41+i*.91,.26,.327,350,8190,.19,i%2==0)
            if s==2:p.layer('mud02',.048,-5,speed*.84,0,.213,142,8000)
            if s==3:p.layer('lbFlesh1',.021,-6,speed,0,.3,69,3100)
            save(('Run' if run else 'Walk')+str(i+1),p,-18.7 if run else -19.65,.066)

    for key,attacks in [('Combo',[(.6,True),(1.20,False)]),('Right',[(.62,True)]),('Left',[(.62,False)])]:
        p=new(2.5 if key=='Combo' else 1.55)
        p.layer('S_Bow_Draw',.027,-8,.83,.384,.38,185,5300,.035,.117)
        p.mouths(.066,.422,-6,2)
        if key!='Left':p.bronze(.099,-7,2,.344)
        for j,(t,r) in enumerate(attacks):p.slash(t,r,-1.75 if key=='Combo' and j==0 else 0.)
        t=attacks[-1][0]
        p.layer('dnHem',t+.215,-9,.85,.025,.443,210,6220)
        if key=='Combo':
            p.cry(1.009,.56,-6,1)
            p.layer('dnWetL',1.80,-10,.91,.0,.47,110,6300)
            p.bronze(1.984,-12,2,.31)
        save(key,p,-17.0,.12)
    for heavy in [True,False]:
        p=new(.6 if heavy else .43)
        p.layer('Impact_Flesh_0',0,0,.75 if heavy else 1.03,0.,.115,50,11600)
        p.layer('lbFlesh0',.005,-2,.89 if heavy else 1.11,.0,.34,55,3300)
        p.layer('snap',.018,-6,[1.05,.78,1.14,.65][s],.213,.18,216,10400)
        if heavy:p.bronze(.003,-3,0,.48)
        else:p.layer('spit_03',.021,-6,1.11,.006,.207,494,10500)
        save('RingHit' if heavy else 'ClawHit',p,-15.9)
    p=new(3.5)
    p.flood(False)
    save('WideSpray',p,-17.55,.19)
    p=new(.90)
    p.layer('dnHem',.013,-6,.71,.012,.36,157,7100)
    p.mouths(.006,.513,-3,3)
    p.split(.311,-3,0)
    p.layer('lbPalm1',.561,-3,.81,0.,.30,68,4100)
    p.layer('snap',.62,-3,.79,.196,.22,205,7700)
    p.cry(.488,.402,-1,0)
    save('Windup',p,-17.8,.046)
    p=new(.62)
    p.layer('swish_4',.0,-1,.61,.003,.358,94,8140,.009,.15)
    p.layer('Sword_Swing_Heavy_01',.011,-2,.99,.036,.593,46,2400,.029,.18)
    p.cry(.0,.582,[-1,-4,-3,1][s],2)
    p.bronze(.135,-5,2,.392)
    save('Flight',p,-17.25,.07)
    p=new(.75)
    p.layer('S_Bellow_BodyFall',0.,0,.97,.0,.52,53,3700)
    p.layer('lbPalm0',.003,-2,.91,.02,.42,115,4700)
    p.layer('gravel',.031,-6,1.11,.09,.37,192,9400)
    p.bronze(.074,-4,2,.49)
    save('Land',p,-16.6)
    p=new(.85)
    p.layer('dnWetR',.084,-4,1.07,0,.46,90,6180)
    p.mouths(.119,.64,-1,4)
    p.layer('dnHem',.217,-7,.81,.036,.421,330,7500)
    save('Whiff',p,-20.)
    p=new(.82)
    p.layer('lbPalm1',0.,0.,.83,.02,.49,56,4420)
    p.layer('Impact_Flesh_0',.004,-1,.72,0,.12,102,8470)
    p.layer('lbPalm0',.083,-4,.83,.02,.422,123,3100)
    p.bronze(.021,-5,0,.39)
    p.split(.235,-7,2)
    save('Catch',p,-16.6)
    p=new(3.6)
    p.flood(True)
    p.bronze(.364,-11,1,.45)
    p.cry(.427,.706,-7,2)
    save('Pin',p,-17.75,.146)
    p=new(1.20)
    p.layer('lbPalm1',.022,-5,.87,0,.24,63,5200)
    p.layer('S_Shield_Whoosh_01',.181,-1,.59,0,.29,50,6100)
    p.layer('dnHem',.252,-4,.81,.012,.42,440,9500)
    p.layer('S_SupportBeam_Step01',.662,0.,.96,0.,.31,49,7100)
    p.layer('dnWetL',.72,-4,1.,0.,.44,87,7500)
    p.bronze(.758,-6,3,.324)
    save('Backstep',p,-18.35)
    for i in range(2):
        p=new(.65)
        p.layer('lbFlesh'+str(i),0.,-2,.93,0,.33,81,3950)
        p.layer('hurt_0'+str(i+1),0.,-1,[.89,.68,.87,.74][s]+i*.07,.015,.45,140,7500)
        p.split(.009,-6,i)
        p.cry(.036,.48,-4,i)
        save('Hurt'+str(i+1),p,-17.8)
    p=new(3.05)
    p.bend('lbBreath',0,-6,.14,2.53,3.05,80,2310,.08)
    p.mouths(.655,1.45,-1,2)
    p.split(.983,-6,1)
    p.bronze(1.75,-7,2,.45)
    save('Stun',p,-21.,loop=True)
    p=new(1.35)
    p.cry(0,.728,-1,2)
    p.layer('swish_2',.204,-4,.67,.003,.362,100,8100,.034,.134)
    p.layer('lbPalm0',.59,-4,1.,0,.44,83,2900)
    p.layer('S_Bellow_BodyFall',.684,0.,.87,0,.541,55,3800)
    p.bronze(.752,-3,2,.444)
    p.layer('gravel',.79,-8,.95,.07,.346,425,8300)
    save('Knockdown',p,-17.6)
    p=new(2.65)
    p.bend('ghost',.0,-6,.28,2.46,2.65,154,6080,.12)
    p.mouths(.588,1.065,-1,1)
    p.split(1.057,-8,1)
    p.layer('dnHem',1.543,-7,.68,0,.433,135,7100)
    save('Down',p,-23.1,loop=True)
    p=new(2.4)
    p.mouths(.016,.66,-6,2)
    p.layer('lbPalm0',.283,-2,.87,.016,.46,64,4870)
    p.split(.45,-6,2)
    p.layer('S_Bow_Draw',.43,-3,.74,.204,.73,146,6200)
    p.cry(.568,1.226,-2,1)
    p.bronze(.836,-4,0,.69)
    p.layer('dnWetL',1.36,-4,.83,0,.57,125,8100)
    p.bronze(1.78,-8,1,.421)
    save('GetUp',p,-18.15,.14)
    p=new(2.4)
    p.cry(.0,1.301,0.,3)
    p.layer('die_04',.026,-5,.65,.0,.721,120,5410)
    p.split(.424,-4,2)
    p.layer('lbLastBreath',.527,-6,1.01,.03,1.72,120,6100,.02,.36)
    p.layer('S_Bellow_BodyFall',1.072,-2,.74,0,.541,47,2400)
    p.layer('dnSplash',1.174,-6,.86,0,.59,127,9700)
    p.mouths(1.39,.817,-9,1)
    p.bend('breath',1.58,-11,.032,.56,.754,156,6800,.37,False,.05,.342)
    save('Death',p,-17.55,.23)
    p=new(1.365)
    p.layer('Impact_Stone_1',.0,-1,.67,.0,.16,84,7250)
    p.bronze(.0,0,3,1.17)
    p.bronze(.136,-7,1,.51)
    p.layer('metal_scrape_clt',.187,-9,.82,2.18,.38,232,6400,.063,.146)
    save('RingFall',p,-19.,.16)
    return stems

def reel(stems):
    tape=np.zeros(N(40))
    def put(t,key,level=0.,duration=None):
        y=stems[key]
        if duration: y=envelope(np.resize(y,N(duration)),.032,.102)
        add(tape,t,y,db(level))
    put(0.,'Idle',0,3.22)
    # Match actual 60 Hz foot plants with Walk=165/155, Chase=435/390.
    for key,t0,period,frames,rate in [('Walk',3.35,90,[37,81],165/155),('Run',7.8,57,[24,51],435/390)]:
        put(t0,'Idle',-7,period*2/(60*rate))
        # Begin midway between two plants so that natural decays stay inside a chapter.
        shift=frames[0]/(60*rate)-.103
        for j in range(4):
            t=t0+((j//2)*period+frames[j%2])/(60*rate)-shift
            put(t,key+str(j+1))
    put(6.30,'Alert')
    put(9.65,'Combo')
    put(9.65+.60,'RingHit',-1.3)
    put(9.65+1.20,'ClawHit',-1.)
    put(12.30,'Right')
    put(13.95,'Left')
    put(15.60,'WideSpray')
    for begin in (19.25,21.80):
        put(begin,'Windup')
        put(begin+.90,'Flight')
    put(20.77,'Land')
    put(20.77,'Whiff',-2.)
    put(23.32,'Catch')
    put(23.32,'Pin')
    put(26.92,'Backstep')
    put(28.30,'Hurt1')
    put(28.97,'Hurt2')
    put(29.73,'Stun',0,1.52)
    put(31.35,'Knockdown')
    put(32.70,'Down',0.,2.)
    put(34.8,'GetUp')
    put(37.32,'Death')
    put(38.49,'RingFall',-1.2)
    # Brief, quiet stone reflections are confined to previews.
    ir=np.zeros(N(.169))
    for t,amp in [(.016,.082),(.029,-.062),(.047,.049),(.068,-.031),(.095,.023),(.145,-.013)]:
        ir[N(t)]=amp
    tape+=signal.fftconvolve(tone(tape,198,6500),ir)[:len(tape)]
    return match(1.36*np.tanh(tape/1.36),-18.45)


def export(review,key,x):
    wav=review/(key+'.wav')
    f.write(wav,x)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-n','-i',str(wav),
                    '-codec:a','libmp3lame','-q:a','2',str(review/(key+'.mp3'))],check=True)


def generate(base):
    prepare(base)
    prod=base/'ArtProduction/SourceAssets/Monsters/SteleCantor/Audio'/BATCH
    review=base/'ArtReviews/SteleCantor/Audio'/BATCH
    for folder in (prod,review):folder.mkdir(parents=True,exist_ok=True)
    quick,grid=[],[]
    for s,code in enumerate('ABCD'):
        stems=create(s)
        for key,stem in stems.items():
            f.write(prod/'Candidates'/code/(code+'_'+key+'.wav'),stem)
        full=reel(stems)
        export(review,'PREVIEW_'+code,full)
        grid.append(dict(code=code,name=NAMES[s],stats=f.METRICS[-1],peaks=[int(np.abs(z).max()*1000) for z in np.array_split(full,540)]))
        excerpt=np.zeros(N(10))
        for offset,start,length in [(0.,.46,1.72),(1.80,6.30,1.23),(3.12,9.65,1.76),(4.97,21.80,4.89)]:
            add(excerpt,offset,envelope(full[N(start):N(start)+N(length)].copy(),.011,.093))
        quick.append(excerpt)
    export(review,'PREVIEW_ABCD',np.concatenate(quick))
    info=dict(batch=BATCH,seed=SEED,model=None,method='Recorded and existing project audio. Deterministic editing, no new text or music.',
              sources=f.SOURCES,edits=EDITS,groups=NAMES,scenes=SCENES,times=TIMES,
              rate=RATE,format='mono PCM24',loops=['Idle','Stun','Down'],
              layer_fields='key,at,level,rate,start,dur,lo,hi,attack,tail,reverse,ring,stretch',
              scripts={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),Path(f.__file__)]},
              preview_notes='Only the demo includes staged melee hits, a 0.62 s flight, a landing vs capture example, bronze floor impact and stone early reflections.')
    for path,record in [(prod/'provenance.json',info),(prod/'manifest.json',f.METRICS),(review/'metrics.json',[g['stats'] for g in grid])]:
        path.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    page=(HERE/'stele_cantor_audition.html').read_text(encoding='utf-8')
    payload=dict(scenes=SCENES,sets=grid,labels=LABELS,batch=BATCH)
    (review/'index.html').write_text(page.replace('/*DATA*/',json.dumps(payload,ensure_ascii=False)),encoding='utf-8')
    print(json.dumps([g['stats'] for g in grid]+[f.METRICS[-1]]))
    print(len(EDITS),'stems',prod,review)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--data-root',type=Path,required=True)
    generate(cli.parse_args().data_root.resolve())
