"""CrimsonAntlerMoth R8. Local multitrack Foley for selection only, in real game seconds."""
from pathlib import Path
import argparse
import hashlib
import json
import sys
import subprocess
import numpy as np
from scipy import signal
import soundfile as sf
import imageio_ffmpeg

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'CandleHusk'))
import compose_candlehusk_r1 as f
from compose_candlehusk_r1 import N, RATE, add, db, active, match, tone, envelope

BATCH='Audition_R1_20261229'
NAMES=['绒翼低掠','枯叶甲鸣','琥珀梦潮','赤角凶鸣']
A=.82
CONTROL=.85
FLIGHT=.68
CHASE=.68*(.76+.44)
# The source clips share phase, not duration. Each loop contains four strokes.
TIMING={'Hover':(1.6/FLIGHT, [14,38,62,85], FLIGHT),
        'Chase':(1.2/CHASE, [10,28,46,63], CHASE)}
CHAPTERS=[('Hover','悬停',0.),('Alert','警觉',2.48),('Chase','追击',3.7),
          ('Ram','赤角重撞',5.35),('Sweep','翼爪双扫',7.05),('Dive','低空俯冲',8.96),
          ('Gust','绯尘翼风与眠雾',10.75),('Lullaby','琥珀催眠礼赞',14.80),
          ('Hurt','受击',17.55),('Stun','眩晕',19.15),('Knockdown','击倒',21.15),
          ('Downed','挣扎',22.62),('Recover','复飞',24.58),('Death','死亡',26.64)]
LABELS={'Hover':'悬停循环','Alert':'警觉','Chase':'追击循环','Ram':'赤角重撞','Sweep':'翼爪横扫二连',
        'Dive':'俯冲爪斩','HornHit':'重撞命中','ClawHit':'翼爪命中','Gust':'两次展翼','WindFront':'风压掠过',
        'Pollen':'眠雾残留','Lullaby':'催眠蓄力与释放','AmberWave':'催眠波扩散','Hurt1':'受击一',
        'Hurt2':'受击二','Stun':'眩晕循环','Knockdown':'击倒','Downed':'挣扎循环','Recover':'复飞',
        'Death':'死亡与余颤'}
PROJECT=f.ROOT/'SourceAssets'
SOURCES={}
EDITS={}
def prepare(base):
    f.libraries(base)
    monster=base/'ArtProduction/SourceAssets/Monsters'
    raw=monster/'ObeliskCourtLords/Loadbearer/Impact_V42_20261222/Raw'
    bird=PROJECT/'HillsWildlifeAudio'
    bird_edits=json.loads((bird/'edits.json').read_text(encoding='utf-8-sig'))
    cc=PROJECT/'HeartPiercingArrowAudioCandidates20261026/Sources'
    cc_info=json.loads((cc/'StillNorth-sources.json').read_text(encoding='utf-8-sig'))
    hart=monster/'AshenHornbearer/Audio/RawPool'
    orig={Path(g['wav']).name:g['asset'] for g in json.loads((hart/'raw_pool_manifest.json').read_text(encoding='utf-8-sig')) if g.get('ok')}
    for folder,keys in [(bird/'Masters','SW_crow_Wings_01 SW_crow_Wings_02'),
            (cc,'swish_2 swish_3 swish_4'),
            (hart,'Footsteps_Dry_Leaves_01 Footsteps_Dry_Leaves_02 Footsteps_Dry_Leaves_03 Gather_Strip_Bark_01 Gore_Bone_Crack_01'),
            (raw,'S_BriarHood_Slice S_BriarHood_Body S_CrystalResearcher_ResonancePulse S_TJ_Stage3_VacuumInhale S_M09_Resonance_V09 S_Shield_Shockwave_01'),
            (PROJECT/'BellowSacLobberMeshy20261012/StepsHurtV11/Audio','S_Bellow_HurtA S_Bellow_HurtB S_Bellow_HurtC'),
            (PROJECT/'HangingBellIdleGhostBreath20261018/Audio','S_M09_Idle'),
            (PROJECT/'FreeFootsteps20260913/Wav','S_leaves01 S_leaves02 S_gravel')]:
        for k in keys.split():
            path=folder/(k+'.wav')
            dest=path.relative_to(f.ROOT if path.is_relative_to(f.ROOT) else base).as_posix()
            rights={'use':'FPSGAME internal production and audition only. Rights remain with the source.'}
            if folder==cc:
                rights.update({key:cc_info[key] for key in ['license','author','mirror_page']})
            if folder==hart: rights['package']=orig.get(path.name)
            if k in bird_edits: rights['authoring_edit']=bird_edits[k]
            f.FILES[k]=(path,dest,rights)


class Clip(f.Part):
    def contour(self,key,at,level,source,duration,out,lo,hi,depth=.0,flutter=0,fall=0.,reverse=False):
        # Variable-rate traversal of the recording gives a passing pressure edge or dying exhale.
        x=f.read(key,source,duration)
        if reverse:x=x[::-1]
        u=np.linspace(0,1,N(out))
        t=u+fall*u*(1-u)
        y=np.interp(t*(len(x)-1),np.arange(len(x)),x)
        y=tone(y,lo,hi)
        if depth:
            y*=1-depth*np.sin(np.pi*flutter*out*(u+.12*u*(1-u)))**2
        envelope(y,min(.045,out*.17),out*.3)
        add(self.x,at,y,db(level)/active(y))
        self.edits.append({'contour':key,'at':at,'level':level,'source':source,'duration':duration,'out':out,
                           'band':[lo,hi],'flutter':[depth,flutter],'speed_curve':fall,'reverse':reverse})

    def wing(self,t,i,g=0.,fast=False):
        # Three layers per stroke: frontal air, the spar snap, and delayed powder off the trailing edge.
        s=self.style
        j=i%4
        speed=[.66,.89,.77,.55][s]*[1.0,1.08,.95,1.03][j]*(1.29 if fast else 1)
        level=g+[0,-1.9,-.7,-2.5][j]
        self.layer('S_Shield_Whoosh_01',t-.123/speed,level-2,speed,0,.289,48,1380,.024,.10)
        self.layer('swish_'+str(2+j%3),t-[.069,.044,.090,.072][j]/speed,level-6,speed,0.,.26,75,5400,.012,.077)
        wing='SW_crow_Wings_0'+str(1+j%2)
        src=[.122,.063,.321,.224][j]
        self.layer(wing,t-.041/speed,level-(1 if s!=2 else 4),speed*.73,src,.114,110,9800,.018,.048)
        self.layer(wing,t+.018,level-9,.88*speed,src+.06,.124,370,11300,.021,.045)
        if s==0:
            self.layer('Sword_Swing_Heavy_01',t-.16,level-5,.83,.109,.317,52,1570,.055,.127)
            self.layer('SW_crow_Wings_02',t+.056,level-5,.65,.356,.147,220,9500,.028,.091)
        elif s==1:
            self.layer('Footsteps_Dry_Leaves_0'+str(1+j%3),t-.049,level-2,1.16,[2.88,1.65,.99,2.84][j],.24,480,12100,.023,.092)
            self.layer('Gather_Strip_Bark_01',t+.017,level-6,.86,.53,.149,340,11000)
        elif s==2:
            self.contour('S_M09_Idle',t-.12,level-2,.44+.28*j,.61,.35,123,6200,.3,21,.15,True)
            self.layer('S_TJ_EternalCore_Hum',t-.09,level-8,1.,1.24,.35,93,710,.07,.15)
        else:
            self.contour('Sword_Swing_Overhead_01',t-.16,level,.062,.36,.40,52,2800,.45,32,.20)
            self.layer('Gore_Bone_Crack_01',t+.019,level-9,.69,.185,.123,235,6200,.01,.08)

    def signal(self,t,d,g,variation=0):
        # Non-verbal alert, injury and death colour from different organic source layers.
        s=self.style
        if s==0:
            self.contour('S_BriarHood_Breath',t,g,.29+variation*.09,1.26,d,120,6600,.68,42,.31)
            self.contour('S_Bellow_HurtB',t+.022,g-6,.002,.24,d*.53,175,3700,.39,52,.21)
        elif s==1:
            self.contour('Gather_Strip_Bark_01',t,g-2,.25,.93,d,215,9000,.77,29,.27)
            for j,k in enumerate([.011,.105,.174,.331,.47,.66]):
                self.layer('Gore_Bone_Crack_01',t+k*d,g-2-j*.82,1.44-.082*j,.213,.107,360,11100,.001,.052)
        elif s==2:
            self.contour('S_M09_Idle',t,g-.6,.54,1.72,d,150,7100,.54,18,.18,variation%2==0)
            self.contour('S_M09_Resonance_V09',t+.031,g-4,2.01,.88,d*.86,144,2340,.33,32,.31)
            self.layer('S_CrystalResearcher_ResonancePulse',t+.04,g-9,1.03,.061,.43,330,9500,.034,.17,True,stretch=d*.77)
        else:
            self.contour(['S_Bellow_HurtC','S_Bellow_HurtA','S_Bellow_HurtB'][variation%3],t,g,.003,.254,d*.73,114,5400,.68,47,.38)
            self.contour('S_BriarHood_Breath',t+.013,g-2,.63,1.06,d,190,9500,.63,29,.23)
            self.layer('Gore_Bone_Crack_01',t+.014,g-5,.67,.205,.218,118,8700,.008,.068)

    def particles(self,t,d,g,i=0):
        # Dry pollen grains. No damage-tick pulse baked into the field.
        s=self.style
        self.contour('Wind_Howling_Storm_01',t,g-3,4.13+s,2.7,d,120,4860,.36,10+s,.16)
        self.contour('Footsteps_Dry_Leaves_0'+str(i%3+1),t,g-3,.35,2.6,d,690,12800,.33,37,.04,True)
        self.contour('S_M09_Resonance_V09',t,g+[-8,-11,-2,-6][s],1.63,2.05,d,116,1600,.42,24,.09)
        for j,frac in enumerate([.028,.134,.213,.325,.474,.586,.618,.739]):
            self.layer('S_leaves0'+str(1+j%2),t+d*frac,g-8-j*.65,[.82,1.36,1.11,.73][s]+j*.052,.026,.145,1100,13200,.015,.059)

    def loopmix(self,period,level):
        # Three complete repetitions plus an identical neighbour on both sides;
        # cut the centre without putting a new fade at the phase wrap.
        audio=tone(self.x,46,16900)
        a=audio[N(period):2*N(period)]
        a=a/active(a)
        return match(3.1*np.tanh(a/3.1),level)

def create(s):
    stems={}
    def pack(key,p,level=-17.8,end=.081,period=None):
        stems[key]=p.loopmix(period,level) if period else p.mix(level,end)
        EDITS['ABCD'[s]+'_'+key]=dict(layers=p.edits,target=level,period=period)
    for key,(dur,frames,rate) in TIMING.items():
        p=Clip(3*dur+.05,s)
        for rep in range(3):
            origin=rep*N(dur)/RATE
            for j,frame in enumerate(frames):
                t=origin+(frame+.5)/60/rate
                p.wing(t,j,0,key=='Chase')
                # Softer upstroke catches the cloth between two high-pressure downbeats.
                p.layer('SW_crow_Wings_01',t+dur*.097,-10,.96,.294,.12,400,7400,.014,.047,True)
            p.contour('Wind_Howling_Storm_01',origin-.26,-11,13.2,3.14,dur+.33,74,950,.45,17,.06)
            if s in (2,3):
                p.contour('S_M09_Resonance_V09',origin-.15,-10,1.41,2.,dur+.32,76,1130,.64,38,.16)
        pack(key,p,-21.6 if key=='Hover' else -19.6,period=dur)

    p=Clip(1.18,s)
    p.signal(0.,.96,0.,1)
    p.wing(.21,0,-7,True)
    p.layer('Gore_Bone_Crack_01',.054,-7,1.20,.20,.155,300,8700)
    pack('Alert',p,-18.0)

    p=Clip(1.2/A,s)
    t=.485/A
    p.wing(.112,1,-6,True)
    p.signal(.032,.432,-5,1)
    p.contour('S_Bow_Draw',.047,-9,.28,.79,.414,233,5500,.32,31,.2)
    p.wing(.397/A,0,-2,True)
    p.layer('Sword_Swing_Heavy_01',t-.258,-.4,.87,.04,.53,50,8300,.043,.156)
    p.contour('swish_2',t-.112,[-4,-2,-6,-1][s],.009,.254,.39,182,9000,.42,44,.12)
    p.wing(.928/A,3,-8,True)
    pack('Ram',p,-16.9)
    p=Clip(1.4/A,s)
    for i,contact in enumerate([.38/A,.78/A]):
        gain= -2.4 if not i else 0
        p.wing(contact-.083,i+1,gain-2,True)
        p.layer('S_BriarHood_Slice',contact-.085,gain,.95-.18*i,.005,.155,184,12600,.005,.064)
        p.layer('swish_'+str(2+i),contact-.103,gain-2,.69-i*.09,0,.28,71,9400,.013,.147)
        p.layer('Gather_Strip_Bark_01',contact-.036,gain+[-9,-4,-11,-6][s],1.33-i*.14,.467,.269,550,11400,.021,.095)
    p.signal(.013,.306,-9,2)
    p.wing(1.17/A,2,-10,True)
    pack('Sweep',p,-17.)
    p=Clip(1.3/A,s)
    p.wing(.148/A,1,-4,True)
    p.signal(.113,.468,-6,0)
    p.contour('Wind_Howling_Storm_01',.27,-3,17.73,2.01,.892,92,3600,.45,38,-.41)
    p.layer('S_TJ_Stage3_VacuumInhale',.265,-5,1.,.063,.74,80,6300,.065,.036,stretch=.493)
    p.wing(.63/A,0,-1,True)
    p.contour('Sword_Swing_Overhead_01',.569,-.7,.063,.536,.66,55,8800,.30,26,.38)
    p.layer('S_BriarHood_Slice',.615/A-.067,-3,.94,0,.155,530,15400)
    p.wing(1.064/A,3,-8,True)
    pack('Dive',p,-16.9)

    # Isolated target events let the selected attack play by itself on a miss.
    p=Clip(.56,s)
    p.layer('Impact_Flesh_0',.0,-1,.73,0,.12,54,7900)
    p.layer('S_BriarHood_Body',0,-2,.94,0,.407,53,1480)
    p.layer('Gore_Bone_Crack_01',.004,-4,[.9,1.08,1.23,.72][s],.217,.278,220,8870)
    pack('HornHit',p,-15.9)
    p=Clip(.38,s)
    p.layer('Impact_Flesh_0',.0,0.,1.01,0.,.12,100,11400)
    p.layer('S_BriarHood_Slice',.008,-5,[1.,1.27,1.31,.82][s],.051,.1,360,11100)
    p.layer('S_leaves02',.017,-7,.78,.021,.142,270,9600)
    pack('ClawHit',p,-16.4)

    p=Clip(1.40/A,s)
    p.signal(.043,.484,-6,1)
    p.contour('S_TJ_Stage3_VacuumInhale',.027,-5,.126,.68,.612,99,10400,.23,23,-.04)
    for j,t in enumerate([.55/A,.96/A]):
        p.wing(t-.039,j*2,-.5,False)
        p.layer('Sword_Swing_Heavy_01',t-.159,-3,.89,.09,.415,56,3850,.052,.168)
        p.layer('S_StarMarrow_FlameLoop',t-.047,-7,1.,1.27+j,.374,715,10100,.03,.17)
    pack('Gust',p,-17.1)
    p=Clip(.64,s)
    p.layer('S_Shield_Shockwave_01',0.,-2,[1.04,1.26,1.31,.88][s],0.,.52,45,4600,.003,.17)
    p.contour('Wind_Howling_Storm_01',0.,0.,12.45,1.43,.49,148,9700,.44,34,.35)
    p.layer('Footsteps_Dry_Leaves_03',.012,-6,.94,.98,.395,585,11200,.028,.185)
    pack('WindFront',p,-18.6)
    p=Clip(2.8,s)
    p.particles(.0,2.8,0.,s)
    pack('Pollen',p,-22.3,.31)
    # Amber thorax opens and swells under the wings. The wave is a separate non-melodic air event.
    p=Clip(2./A,s)
    a,b=.267/A,1.433/A
    p.wing(.195,2,-7,True)
    p.signal(a-.11,.71,-7,3)
    p.contour('S_M09_Resonance_V09',a,-3,1.91,1.75,b-a+.07,100,2460,.66,[15,38,10,27][s],-.31,True)
    p.contour('S_TJ_EternalCore_Hum',a+.038,-6,1.16,1.74,b-a,93,1610,.4,17,-.26)
    p.layer('S_CrystalResearcher_ResonancePulse',a+.027,[-7,-9,-1,-8][s],1.,0.,1.34,178,8700,.118,.16,True,stretch=b-a-.044)
    p.layer('S_TJ_Stage3_VacuumInhale',b-.805,-4,1.,.012,.804,91,7400,.12,.026)
    p.layer('S_M27_CloakExit',b,-2,.77,0,.36,65,13300)
    p.wing(b+.013,0,-4,True)
    pack('Lullaby',p,-17.6,.095)
    p=Clip(1.06,s)
    p.layer('S_Shield_Shockwave_01',0.,0.,.84,0,.641,56,6500,.003,.224)
    p.contour('S_CrystalResearcher_ResonancePulse',.004,-4,.1,.79,.805,202,10400,.4,22,.19)
    p.contour('S_M09_Idle',.018,-5,.63,1.73,.91,285,9220,.64,32,.25,True)
    pack('AmberWave',p,-17.9,.182)

    for j in range(2):
        p=Clip(.6/CONTROL,s)
        p.layer('Impact_Flesh_0',.002,-3,.94,.0,.115,64,8900)
        p.layer('Gore_Bone_Crack_01',.003,-5,.82+.34*j,.224,.227,170,11600)
        p.signal(.016,.54-j*.072,-.5,2+j)
        p.wing(.368-j*.047,3-j,-8,True)
        pack('Hurt'+str(j+1),p,-18.)
    period=1.60/CONTROL
    p=Clip(period*3+.1,s)
    for i in range(3):
        t=i*N(period)/RATE
        p.contour('S_M09_Resonance_V09',t-.12,-3,1.27,2.1,period+.24,80,1730,.57,15,.06)
        p.signal(t+.19,.65,-2.,3)
        p.wing(t+.78,3,-5,True)
        p.wing(t+1.44,1,-6,True)
    pack('Stun',p,-21.,period=period)
    p=Clip(1.2/A,s)
    p.signal(0.,.636,-2,0)
    p.wing(.157/A,2,-4,True)
    p.layer('S_leaves02',.32/A,-3,.72,.022,.409,188,8400)
    p.layer('S_Bellow_BodyFall',.479/A,0.,.89,0,.54,49,2500)
    p.layer('S_gravel',.536/A,-7,.92,.106,.32,225,9800)
    p.layer('SW_crow_Wings_02',.638/A,-6,.88,.054,.46,156,10300)
    pack('Knockdown',p,-17.55)
    period=1.60/A
    p=Clip(3*period+.1,s)
    for k in range(3):
        t=k*N(period)/RATE
        for j,frame in enumerate([31,69]):
            ct=t+frame/(60*A)
            p.wing(ct,1+j,-1,True)
            p.layer('S_leaves0'+str(j+1),ct-.037,-2,.93,.032,.31,210,11400)
            p.layer('Gather_Strip_Bark_01',ct+.052,-6,1.13,.409,.417,370,7800)
        p.signal(t+.029,.462,-6,2)
    pack('Downed',p,-20.,period=period)
    p=Clip(1.4/A,s)
    p.layer('S_leaves01',.004,-7,.68,0.,.323,230,9800)
    for i,frame in enumerate([17,46,64]):
        p.wing(frame/(60*A),[3,0,1][i],[-2,0,-3][i],i!=1)
    p.signal(.56,.527,-6,1)
    p.layer('S_gravel',.355,-7,.91,.17,.26,90,6900)
    pack('Recover',p,-18.1)
    p=Clip(2./A,s)
    p.signal(.005,1.275,-2.,3)
    p.wing(.269,3,-5,True)
    # R5 first wing brake, thorax roll, opposite fan and terminal leg movement.
    p.layer('SW_crow_Wings_01',.445/A,-5,.71,.088,.44,179,8500)
    p.layer('S_leaves02',.49/A,-4,.81,.014,.38,120,11900)
    p.layer('S_Bellow_BodyFall',.606/A,0.,.72,0,.539,49,2340)
    p.layer('S_gravel',.697/A,-6,.73,.075,.417,187,7420)
    p.contour('S_BriarHood_Breath',.737,-6,.46,1.74,1.534,120,6790,.73,34,.42)
    p.layer('Footsteps_Dry_Leaves_02',1.17,-7,.77,1.30,.814,425,10100,.06,.381)
    for j,offset in enumerate([1.36,1.443,1.662,1.91]):
        p.layer('Gore_Bone_Crack_01',offset,-11-2*j,1.27-j*.13,.203,.09,560,7900)
    pack('Death',p,-18.3,.19)
    return stems

def assemble(stems):
    x=np.zeros(N(30))
    for key,_,t in CHAPTERS:
        if key=='Hurt':
            add(x,t,stems['Hurt1'],.82)
            add(x,t+.795,stems['Hurt2'],.84)
        else:
            a=stems[key].copy()
            if key in ['Hover','Chase','Downed','Stun']: envelope(a,.023,.069)
            add(x,t,a)
    # The preview alone contains a successful target, flying fronts and a sample field arrival.
    add(x,5.35+.482/A,stems['HornHit'],.78)
    for t in [.38,.78]: add(x,7.05+t/A,stems['ClawHit'],.59 if t<.5 else .83)
    add(x,8.96+.64/A,stems['ClawHit'],.77)
    for t in [.55,.96]:add(x,10.75+t/A,stems['WindFront'],.74)
    add(x,10.75+.55/A+.24,stems['Pollen'],.86)
    add(x,14.80+1.433/A,stems['AmberWave'],.72)
    ir=np.zeros(N(.164))
    for t,g in [(.017,.072),(.032,-.052),(.056,.044),(.078,-.028),(.105,.017),(.128,-.01)]:
        ir[N(t)]=g
    x+=signal.fftconvolve(tone(x,164,7600),ir)[:len(x)]
    return match(1.46*np.tanh(x/1.46),-18.1)


def export(folder,key,x):
    wav=folder/(key+'.wav')
    f.write(wav,x)
    mp3=folder/(key+'.mp3')
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-n','-i',str(wav),'-codec:a','libmp3lame','-q:a','2',str(mp3)],check=True)


def generate(base):
    prepare(base)
    production=base/'ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth/Audio'/BATCH
    review=base/'ArtReviews/CrimsonAntlerMoth/Audio'/BATCH
    for folder in [production,review]:folder.mkdir(parents=True,exist_ok=True)
    quick=[]
    grid=[]
    for i,code in enumerate('ABCD'):
        stems=create(i)
        for key,clip in stems.items():
            f.write(production/'Candidates'/code/f'{code}_{key}.wav',clip)
        reel=assemble(stems)
        export(review,'PREVIEW_'+code,reel)
        grid.append(dict(code=code,name=NAMES[i],stats=f.METRICS[-1],
                         peaks=[int(np.abs(z).max()*1000) for z in np.array_split(reel,540)]))
        row=np.zeros(N(9.))
        for dest,t,d in [(0,.0,1.55),(1.635,2.48,1.06),(2.8,7.05,1.64),(4.54,14.8,2.52),(7.17,26.64,1.66)]:
            add(row,dest,envelope(reel[N(t):N(t)+N(d)].copy(),.004,.076))
        quick.append(row)
    export(review,'PREVIEW_ABCD',np.concatenate(quick))
    report=dict(batch=BATCH,model=None,seed=None,method='Existing project recordings, deterministic editing, no new generative audio in mix',
                sources=f.SOURCES,edits=EDITS,groups=NAMES,scenes=CHAPTERS,
                rate=RATE,format='mono PCM24',loops=['Hover','Chase','Stun','Downed'],
                layer_fields='key,at,level,rate,start,dur,lo,hi,attack,tail,reverse,ring,stretch',
                action_rate=A,react_rate=CONTROL,locomotion=TIMING,
                game_seconds=dict(ram=[.45/A,.54/A],sweep=[.38/A,.78/A],dive=[.58/A,.71/A],
                                  gust=[.55/A,.96/A],pollen=2.8,amber=[.267/A,1.433/A]),
                notes='Only reels include the example hits, field travel and light early reflections. Body falls are timed to the authored ground pose.',
                scripts={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),Path(f.__file__)]})
    for path,info in [(production/'provenance.json',report),(production/'manifest.json',f.METRICS),(review/'metrics.json',[g['stats'] for g in grid])]:
        path.write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
    html=(HERE/'moth_audition.html').read_text(encoding='utf-8')
    payload=dict(scenes=CHAPTERS,sets=grid,labels=LABELS,batch=BATCH)
    (review/'index.html').write_text(html.replace('/*DATA*/',json.dumps(payload,ensure_ascii=False)),encoding='utf-8')
    print(json.dumps([g['stats'] for g in grid]+[f.METRICS[-1]]))
    print(len(EDITS),'individual stems',production,review)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--data-root',type=Path,required=True)
    generate(cli.parse_args().data_root.resolve())
