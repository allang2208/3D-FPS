"""Priestess Guard R1 selection. 48k mono PCM24 from recorded project and CC0 Foley."""
import argparse,sys,subprocess,hashlib,json
from pathlib import Path
import numpy as np
from scipy import signal
import soundfile as sf
import imageio_ffmpeg
from motion import prepare

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'Tools/Monsters/CandleHusk'))
import compose_candlehusk_r1 as f
from compose_candlehusk_r1 import N, active, envelope, tone, add, match, db, Part, RATE, write
BATCH='Audition_R1_20261229'
GROUPS=['铁甲禁卫','银链寒锋','幽晶回响','破阵重戟']
# Relative dB per layer, pitch factor, resonant body, and hall return.
DESIGN=[(0,-6,-2,-6,-21, .93,182,-21),
        (-4,2,-6,-11,-18,1.12,318,-24),
        (-6,-3,-8,-1,-8, .90,244,-15),
        (1,-9,2,0,-25, .73,113,-20)]
ATTACK=['Thrust','Sweep','Chop','ChargeThrust','Whirlwind']
LABELS=dict(Idle='持戟待机',Alert='警觉抬戟',IdleToWalk='起步',WalkToRun='加速',RunToWalk='减速',WalkToIdle='刹步',
    StepBack='退步',Thrust='直刺',Sweep='横扫',Chop='重劈',ChargeThrust='冲刺突刺',Whirlwind='双圈旋风斩',
    Pierce='刺中',Cut='斩中',Cleave='重劈命中',HitA='受击一',HitB='受击二',HitToStun='受击转晕',StunIn='入晕',
    Stun='眩晕呼吸',StunOut='清醒',StunToDown='失衡',Knockdown='击倒',GetUp='撑地起身',
    Death='站立死亡·身体',Drop='站立死亡·落戟',DeathDown='倒地死亡·身体',DropDown='倒地死亡·落戟')
for k,label in [('Walk','走'),('Run','跑')]:
    for i in range(4): LABELS[k+str(i+1)]=label+'步 '+str(i+1)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,data):p.write_text(json.dumps(data,ensure_ascii=False,indent=2,default=float),encoding='utf8')
def register(base):
    f.libraries(base)
    raw=ROOT/'SourceAssets/HeavyArmorFoley20261201/CC0_Raw/provenance_raw.json'
    for z in json.loads(raw.read_text('utf-8-sig'))['items']:
        k=z['role']
        if k in f.FILES:
            path,rel,_=f.FILES[k]
            f.FILES[k]=(path,rel,{**{c:z.get(c) for c in ['freesound_id','page_url','title','license']},
                              'source':'existing CC0 preview transcode to 48 kHz WAV'})
    pool=base/'ArtProduction/SourceAssets/Monsters'
    hart=pool/'AshenHornbearer/Audio/RawPool'
    origin={Path(k['wav']).name:k['asset'] for k in json.loads((hart/'raw_pool_manifest.json').read_text('utf-8-sig')) if k.get('ok')}
    lord=pool/'ObeliskCourtLords/Loadbearer/Audio_V43_20261222/FinalMasters'
    for p in [hart/(key+'.wav') for key in ['Orc_Attack_Grunt_01','Death_Rattle_01','Voice_Idle_Groan_Low_01']]+[
            lord/('SW_LB_'+k+'.wav') for k in ['Breath','FreeBreath','Hurt','LastBreath']]+[
            ROOT/'SourceAssets/FreeFootsteps20260913/Wav/S_stone01.wav']:
        path=p.relative_to(ROOT if p.is_relative_to(ROOT) else base).as_posix()
        f.FILES[p.stem]=(p,path,dict(asset=origin.get(p.name),license='Existing FPSGAME source; internal audition, retain original licensing.'))
def compose(s,m):
    plate,mail,bass,breath,gem,rate,hz,space=DESIGN[s]
    frames=m['frames']
    audio={};log={}
    def part(key,seconds=None):
        nonlocal p,L
        p=Part(seconds if seconds else frames[key]/60+(0.65 if key in ['Idle','Stun'] else 0),s)
        L=p.layer
    p=L=None
    def done(key,level,fade=.055):
        # The crystal mixes get a longer reflecting field. No reverb is printed on event tails beyond the file.
        x=p.x.copy()
        for at,gr in [(.023,0),(.043,-2.7),(.078,-6),(.114,-9),(.157,-11)]:
            add(p.x,at,tone(x,190,5100),db(space+gr))
        audio[key]=p.mix(level,end=fade,loop=key in ('Idle','Stun'))
        log[key]=dict(layers=p.edits,target=level)
    def armor(t,g,i,r=1.):
        i=i%4
        sp=r*rate*[1.,1.049,.973,1.079][i]
        if s in (0,3):
            L('heavy_armour',t-.026,g+plate,sp, [82.69,81.33,80.,47.57][i],.24,74,5100,.009,.072)
        else:
            L('plate_hinge_clank',t-.021,g+plate,sp, f.HARD[i]-.018,.22,175,9900)
        L('chainmail_metal',t+.014,g+mail-.8,.99*sp,f.MAIL[i]-.014,.24,560,12200,.004,.09)
        L('armour_straps',t-.041,g-5,.90*sp,f.STRAP[i]-.05,.20,130,4800,.016,.078)
        if s in [0,1]:
            L('metal_clanks_rs',t+.046,g-7+plate,.84*sp,f.CLANK[(i+1)%4]-.02,.138,232,7300)
        if s==3:
            L('Armor_Plate_Movement_01',t-.037,g-5,.75,.46,.33,105,4300,.016,.118)
    def gemhit(t,g,i=0):
        L('Impact_Glass_'+str(1+i%2),t,g+gem,.77*rate,0,.052,360,12500,.001,.018,
          ring=(hz*(2.91 if s==2 else 2.22),.48 if s==2 else .195))
    def strap(t,g,i):
        L('armour_straps',t-.03,g,.87*rate,f.STRAP[i%4]-.032,.2,196,8400,.005,.057)
        L('armor_chinks',t+.027,g+mail-1,1.13*rate,f.CLINK[i%4]-.017,.155,600,11800,.004,.078)
    def weight(t,g,i,run=False):
        L('S_SupportBeam_Step0'+str(i%4+1),t,g+bass,[1.08,1.32,1.19,.91][s]*(1.12 if run else 1),0,.27,47,850,.001,.081)
        L('S_stone01',t+.003,g-3,rate*[1,1.09,1.16,.955][i%4],0,.163,155,8200,.001,.061)
        armor(t+.028,g-1.4,i,1.15 if run else 1)
    def rasp(t,g,width,i):
        L('metal_scrape_clt',t,g,.94*rate,[1.52,9.41,1.61,9.5][i%4],.34,250,6500,.021,.056,stretch=width)
        L('S_Bow_Draw',t+.011,g-2,.93,.7,.47,110,4100,.03,.075,stretch=width)
    def lung(t,g,width,inhale=False):
        # A narrow helmet vent and an air layer leave space for the rings at the collar.
        voice=['SW_LB_Breath','S_BriarHood_Breath','SW_LB_FreeBreath','SW_LB_Breath'][s]
        L(voice,t,g+breath,1.,.08,1.64,113,[2240,3280,2610,1780][s],.08,.16,inhale,stretch=width)
        L('S_BriarHood_Breath',t+.025,g+breath-6,.78,.23,1.41,570,4540,.069,.114,not inhale,stretch=width*.93)
        if s==2:L('S_TJ_EternalCore_Hum',t,g-6,1.,.38,1.58,160,1600,.16,.18,stretch=width)
    def effort(t,g,i):
        L('Orc_Attack_Grunt_01',t,g+breath-3,[.91,1.094,.82,.73][s]*[1.,1.06,.93,1.02,.955][i%5],.005,.253,106,2010,.022,.078)
        L('S_BriarHood_Breath',t-.018,g+breath,.77,.54,.42,140,3220,.047,.083,stretch=.32)
    def friction(k,g):
        # Modulate the speed of the underlying recorded armour movement by the two groups' joint angular velocity.
        for i,(link,key,st,lo,hi,bias) in enumerate([('arms','armor_chinks',54.02,600,10500,mail),('hip','heavy_armour',79.8,85,3900,plate)]):
            curve=np.array(m['curves'][k][link])
            n=len(p.x)
            amount=np.interp(np.arange(n)/800,np.arange(len(curve)),curve)
            amount=np.clip(amount/max(.001,np.percentile(curve,94)),0,1.18)
            raw=f.read(key,st+s*.37,5.)
            raw=tone(raw,lo,hi)
            y=np.interp(np.cumsum(rate*(.51+.44*amount)),np.arange(len(raw)),raw)
            p.x+=envelope(y*amount**1.35,.02,.09)*(db(g+bias*.66)/active(y))
            p.edits.append(['motion',link,k,key,st+s*.37,g+bias*.66])
    part('Idle')
    lung(.08,0,1.51,True);lung(1.95,1.3,1.73)
    strap(.86,-11,2);armor(1.67,-10,0,.82);gemhit(1.74,-3)
    strap(3.26,-12,0);done('Idle',-30)
    part('Alert',.83);rasp(0,-2,.37,3);armor(.18,0,3);lung(.14,-1,.54);gemhit(.29,3,1);done('Alert',-23)
    for k,t in [('IdleToWalk',.18),('WalkToRun',.16),('RunToWalk',.24),('WalkToIdle',.32)]:
        part(k);friction(k,-11);strap(.06,-4,len(k));armor(t,0,len(k)+s);done(k,-26)
    for i in range(4):
        for move in ['Walk','Run']:
            run=move=='Run'
            k=move+str(i+1);part(k,.32 if run else .47)
            weight(.001,0,i,run)
            if not run:strap(.125,-6,i+1)
            if i%2==0:gemhit(.12,-1,i//2)
            done(k,(-21.6 if run else -23.7)+[.1,-.7,.35,-.35][i],.045)
    part('StepBack',.39);weight(.005,-2,2);rasp(.016,-4,.239,2);done('StepBack',-24)
    for i,k in enumerate(ATTACK):
        part(k)
        marks=m['attacks'][k]['markers']
        def at(marker):return marks[marker]/60
        friction(k,-12)
        armor(at('Load')-.06,-5,i,.95)
        strap(at('Release')-.05,-5,i)
        gemhit(at('Release'),0,i)
        if k=='Thrust':rasp(at('Slide')-.035,-5,.18,0);strap(at('GripClosed'),-5,1)
        if k=='Chop':rasp(.114,-6,.226,2);armor(at('Bottom'),-6,1,.81)
        if k=='ChargeThrust':
            for j,mk in enumerate(['LeftPlant','RightPlant','RearPlant','LeadPlant']):weight(at(mk),-6 if j!=3 else -3,j,True)
            strap(at('Detach'),-4,0);rasp(at('Brake'),-6,.21,3);strap(at('Regrip'),-3,2)
            armor(at('GripClosed'),-6,1)
        elif k=='Whirlwind':
            for j,fr in enumerate([16,34,44,54,64,73,80,87,94,105]):
                weight(fr/60,-7 if fr in [16,34,64,94] else -15,j,True)
            strap(at('Transfer'),-5,1);rasp(at('Brake')-.03,-3,.27,1)
            armor(at('Brake')+.052,-4,3,.91)
        else:weight(at('LeadPlant'),-6.5,i)
        # Two distinct front passes. The speed crest at F95 is an unarmed braking wake.
        peaks=[at('PeakSpeed')]+([at('SecondPeak')] if k=='Whirlwind' else [])
        for j,t in enumerate(peaks):
            wide=k in ('Sweep','Whirlwind')
            key,anchor,length=[('Sword_Swing_Medium_01',.08,.306),('Sword_Swing_Heavy_01',.24,.65),
                ('Sword_Swing_Overhead_01',.22,.66),('Sword_Swing_Heavy_01',.24,.58),
                ('Sword_Swing_Heavy_01',.24,.69)][i]
            sp=[1.17,1.14,.96,1.27,.91][i]*[.93,1.18,1.02,.80][s]*(1.09 if j else 1.)
            L(key,t-anchor/sp,0,sp,0,length,63,[9100,13700,10500,7180][s],.026,.113)
            L('S_Shield_Whoosh_01',t-.12/(sp*.86),-3+bass,sp*.86,0,.286,57,3500,.016,.083)
            L('Sword_Swing',t-.05/1.24+.014,-7+mail*.38,1.24,0,.15,770,14100,.01,.037)
            if s==2:gemhit(t+.019,4,j+1)
            if s==1:L('metal_scrape_4',t-.084,-7,1.21,.68,.29,1750,13600,.06,.08)
            effort(t-.081,-5 if i<2 else -3,i+j)
        if k=='Whirlwind':
            sweep=np.array(m['speed'][k])
            env=np.interp(np.arange(len(p.x))/800,np.arange(len(sweep)),sweep)
            air=tone(f.read('Wind_Howling_Storm_01',18.5,2.35),78,4700)
            p.x+=envelope(air*(env/np.max(sweep))**1.5,.10,.235)*db(-3.8)/active(air)
            p.edits.append(['Wind_Howling_Storm_01',18.5,'whirlwind edge velocity',-3.8])
            L('Sword_Swing_Medium_01',1.472,-7,.84,0,.30,130,6300,.028,.092)
        armor(at('Recover')+.072,-6,i+1,.93)
        done(k,[-19.9,-19.3,-18.7,-18.8,-19.2][i])
    for i,key in enumerate(['Pierce','Cut','Cleave']):
        part(key,.49)
        L('Impact_Flesh_0',.001,0,[1.04,.86,.64][i]*rate,0,.119,57,8000,.001,.045)
        L('Impact_Metal_'+str(i%2),.003,-6,[1.22,.9,.71][i]*rate,0,.125,162,7310,.001,.05,ring=(hz*1.4,.18))
        L('Impact_Stone_2',.002,-4+bass,.71*rate,0,.124,52,900,.001,.059)
        strap(.056,-10,i);done(key,-17.7-i*.41)
    for i,key in enumerate(['HitA','HitB']):
        part('Hit');friction('Hit',-15)
        t=m['gait']['Hit']['Impact']
        L('Impact_Metal_'+str(i),t,-1,rate*(.87+.17*i),0,.15,101,9440,.001,.057,ring=(hz,.32))
        L('SW_LB_Hurt',t+.026,-6+breath*.53,rate*(.97+i*.13),.003,.66,94,2100,.025,.12)
        armor(t+.04,-5,i);strap(.35,-7,i+1);armor(1.06,-11,i+2);done(key,-19.7)
    for i,k in enumerate(['HitToStun','StunIn','StunOut','StunToDown']):
        part(k);armor(.045,0,i,.86);strap(.089,-3,i+1);gemhit(.08,3,i);done(k,-24.7)
    part('Stun');lung(.058,0,1.08);lung(1.31,.9,1.16,True)
    armor(.46,-8,3,.79);strap(1.82,-9,1);gemhit(1.89,1);done('Stun',-27)
    def collapse():
        armor(.079,-4,2);rasp(.184,-8,.32,3)
        for j,t in enumerate([.60,.916667]):
            L('S_Bellow_BodyFall',t-.014,-2+j+bass,rate*(.97 if j else 1.23),0,.531,49,2040,.002,.138)
            L('Impact_Stone_'+str(1+j),t,-4,.65*rate,0,.179,69,6040,.001,.068)
            armor(t+.014,-2,j+1,.89);strap(t+.095,-5,j+2)
        gemhit(.94,4,1);armor(1.43,-11,2,.68)
    part('Knockdown');collapse();effort(.033,-2,1);friction('Knockdown',-12);done('Knockdown',-19.1)
    part('GetUp');friction('GetUp',-10)
    for j,t in enumerate([.55,1.1333,1.667,2.767]):armor(t,-2,j,.95)
    rasp(.32,-4,.44,1);weight(1.1333,-1,1);effort(1.62,0,3);lung(1.95,-2,.83);strap(2.52,-3,1)
    gemhit(2.80,0);done('GetUp',-22)
    for key,dropkey in [('Death','Drop'),('DeathDown','DropDown')]:
        down=key=='DeathDown'
        part(key);collapse()
        t=1.22 if down else .03
        L('SW_LB_LastBreath',t,-2+breath*.48,1,0,2.22,95,3000,.027,.169,stretch=1.11 if down else 2.18)
        L('Death_Rattle_01',t+.067,-7+breath,.95*rate,0,.679,103,2230,.039,.20)
        release=m['drop'][key]['release']/60
        strap(release,-4,3);armor(1.9 if down else 1.365,-7,3,.83)
        if s==2:gemhit(t+.079,4,1)
        done(key,-19.6 if not down else -19.9,.16)
        # Timestamp zero on these stems is the first weapon collision, never the hand release.
        hits=m['drop'][key]['impacts'];part(dropkey,.64 if down else 1.37)
        for j,fr in enumerate(hits):
            t=(fr-hits[0])/60
            g=-j*(5 if down else 2.8)
            L('Impact_Metal_'+str(j%2),t,g-1,rate*(1.03-.14*j),0,.168,118,12300,.0006,.061,
              ring=(hz*[2.11,1.22,1.79][j],.36 if down else .57))
            L('Impact_Stone_'+str(1+j%2),t+.001,g-2,.84*rate,0,.173,60,5500,.001,.074)
            L('metal_clanks_rs',t+.009,g-3,rate,f.CLANK[j]-.012,.163,196,9300)
        rasp(.164 if down else .311,-9,.27 if down else .51,3)
        done(dropkey,-22.1 if down else -18.9)
    return audio,log

def reel(a,m):
    # One common timeline, including gait changes, misses, impact markers and both death entries.
    scenes=[];t=0.
    dry=np.zeros(N(48));hit=np.zeros_like(dry)
    def segment(k,label,stem=None,rate=1.,frame=0,gap=0.,sec=None):
        nonlocal t
        start=t;length=sec if sec else (m['frames'][k]-frame)/(60*rate)
        scenes.append(dict(key=k,title=label,t=t,rate=rate,frame=frame,d=length))
        if stem:
            x=a[stem][frame*800:]
            add(dry,t,x)
        t+=length+gap
        return start
    segment('Idle','持戟待机','Idle')
    segment('Idle','警觉抬戟','Alert',sec=.88)
    segment('IdleToWalk','起步','IdleToWalk')
    for k,n in [('Walk',2),('Run',2)]:
        if k=='Run':segment('WalkToRun','加速','WalkToRun')
        for loop in range(n):
            st=segment(k,'巡行' if k=='Walk' else '追击',rate=1.5625)
            starts=list(m['gait'][k].values())
            for i,offset in enumerate(starts):
                add(dry,st+offset/1.5625,a[k+str((i+loop*len(starts))%4+1)],.90 if k=='Walk' else .79)
    segment('RunToWalk','减速','RunToWalk')
    segment('WalkToIdle','收步','WalkToIdle')
    st=segment('Walk','退步',rate=-212.5/103.33,frame=72,sec=1.2/(212.5/103.33),gap=.17)
    for z in [0,.6]:add(dry,st+z/(212.5/103.33),a['StepBack'],.92)
    for i,k in enumerate(ATTACK):
        st=segment(k,LABELS[k],k,gap=.22 if i<4 else .34)
        marks=m['attacks'][k]['markers']
        cs=[marks['Contact']]+([marks['SecondContact']] if 'SecondContact' in marks else [])
        scenes[-1]['hits']=cs
        for fr in cs:add(hit,st+fr/60,a[['Pierce','Cut','Cleave','Pierce','Cut'][i]],.84)
    segment('Hit','重铠受击','HitA',gap=.08)
    segment('StunIn','失衡','StunIn')
    segment('Stun','眩晕','Stun')
    segment('StunOut','恢复','StunOut',gap=.14)
    segment('Knockdown','持戟倒地','Knockdown',gap=.08)
    segment('GetUp','支撑起身','GetUp',gap=.22)
    for k,d in [('Death','Drop'),('DeathDown','DropDown')]:
        frame=72 if d=='DropDown' else 0
        st=segment(k,'站立死亡' if not frame else '倒地后死亡',k,frame=frame,gap=.49)
        falls=m['drop'][k]['impacts']
        scenes[-1]['falls']=falls
        scenes[-1]['release']=m['drop'][k]['release']
        add(dry,st+(falls[0]-frame)/60,a[d])
    def trim(x):
        x=x[:N(t)]
        # Keep matched preset levels, limit only coincident transients.
        return .84*np.tanh(.98*x/.84)
    return trim(dry+hit),trim(dry),scenes

def main(base):
    dest=base/'ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Audio'/BATCH
    review=base/'ArtReviews/PriestessGuardSet20261222/Audio'/BATCH
    dest.mkdir(parents=True,exist_ok=True);review.mkdir(parents=True,exist_ok=True)
    register(base)
    m=prepare(base,review);save(dest/'motion.json',m)
    edits={};outputs=[];sets=[]
    for s,ch in enumerate('ABCD'):
        a,log=compose(s,m)
        for role,x in a.items():
            tag=ch+'_'+role
            write(dest/'Candidates'/ch/(tag+'.wav'),x);edits[tag]=log[role]
        full,dry,scenes=reel(a,m)
        name='PG_'+ch
        write(review/(name+'.wav'),full);write(review/(name+'_Air.wav'),dry)
        outputs.append(name);sets.append(full)
        print(ch,len(a),'candidates',round(len(full)/RATE,3),'s',flush=True)
    def clip(x,key,start=0,d=None):
        z=next(q for q in scenes if q['key']==key)
        b=N(z['t']+start)
        return envelope(x[b:b+N(d if d else z['d'])].copy(),.006,.042)
    def series(name,formula):
        y=np.concatenate([np.concatenate(formula(x)+[np.zeros(N(.42))]) for x in sets])
        write(review/(name+'.wav'),y);outputs.append(name)
        return round(len(y)/RATE/4,5)
    short=series('PREVIEW_ABCD',lambda x:[clip(x,'Idle',.54,1.35),clip(x,'Walk',0,1.53),clip(x,'Sweep'),
         clip(x,'ChargeThrust'),clip(x,'Whirlwind'),clip(x,'Death',0,2.28)])
    moves=series('GAIT_ABCD',lambda x:[clip(x,'IdleToWalk',0,5.85)])
    duel=series('COMBAT_ABCD',lambda x:[clip(x,k) for k in ATTACK])
    end=series('DEATH_ABCD',lambda x:[clip(x,'Death'),np.zeros(N(.18)),clip(x,'DeathDown')])
    for name in outputs:
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-n','-i',str(review/(name+'.wav')),
                        '-codec:a','libmp3lame','-q:a','2',str(review/(name+'.mp3'))],check=True)
    info=dict(batch=BATCH,groups=GROUPS,scenes=scenes,labels=LABELS,duration=len(full)/RATE,short=short,motion=moves,combat=duel,death=end)
    save(dest/'timeline.json',info);save(dest/'manifest.json',f.METRICS)
    save(dest/'provenance.json',dict(model=None,seed=None,process='Deterministic edits from local recordings, no generated voice. Colab unavailable.',
        source=m['frames'],sources=f.SOURCES,edits=edits,profiles=DESIGN,fields='plate,mail,bass,breath,gem,rate,resonance_Hz,room_dB',
        motion_sha=sha(dest/'motion.json'),defaults='48 kHz mono PCM24; internal selection only',
        scripts={p.name:sha(p) for p in [Path(__file__),HERE/'motion.py',HERE/'audition.html',Path(f.__file__),HERE.parent/'DeathR1/rig.py']}))
    html=(HERE/'audition.html').read_text('utf8').replace('__DATA__',json.dumps(info,ensure_ascii=False))
    (review/'index.html').write_text(html,encoding='utf8')
    print('audition',review,'durations each',short,moves,duel,end)
    print('scene times',[(q['key'],round(q['t'],3)) for q in scenes])
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--data-root',required=True,type=Path)
    main(cli.parse_args().data_root.resolve())
