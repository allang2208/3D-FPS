"""Priestess Guard R2. Recorded armour movement, trajectory-shaped halberd and replicated wake timing.
Only writes an audition batch. Does not touch UE packages or the R1 batch."""
import argparse,sys,shutil,json,subprocess
from pathlib import Path
import numpy as np
from scipy import signal,ndimage
import soundfile as sf
import imageio_ffmpeg
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'AudioR1'))
import compose_guard as old
from compose_guard import ROOT,RATE,ATTACK,f,db,add,active,envelope,tone,match,write,N,save,sha
from selector import make_selector
BATCH='Attack_R2_20261229'
NAME='PriestessGuardSet20261222'
TITLES=['近身戟锋','裂风锐刃','辉光风环','重压破阵','推荐混搭']
# edge, shaft, pressure, wake, rate, Doppler contour, cavity, afterwind (s)
DESIGN=[(-3,0,-5,-8,1.04,.13,340,.132),(2,-3,-7,-6,1.17,.25,490,.166),
        (-3,-2,-4,1,.98,.18,580,.25),(-7,0,2,-3,.77,.22,213,.225)]
PICKS=dict(Thrust=0,Sweep=1,Chop=3,ChargeThrust=3,Whirlwind=2)
FILES={}; META={}; DETAILS={}; SOURCED={}
def reg(base):
    old.register(base)
    d=ROOT/'SourceAssets'
    def sample(k,p,rights=None):
        f.FILES[k]=(p,p.relative_to(ROOT).as_posix(),rights or dict(license='Project source; internal selection, retain underlying permission'))
    for k in range(2,5):
        sample('sw'+str(k),d/('HeartPiercingArrowAudioCandidates20261026/Sources/swish_%d.wav'%k),
              dict(author='artisticdude',license='CC0-1.0',source='https://opengameart.org/content/battle-sound-effects',
                   archive='HeartPiercingArrowAudioCandidates20261026/Sources/battle_sound_effects_0.zip'))
    sample('shaft',d/'SteelWarhammer20261014/NormalSwingAudioV1/Source/NormalSwing_Float.wav')
    sample('surge',d/'QuickCombatSwingAudio20260918/S_QuickCombatSwing.wav')
    sample('return',d/'ThunderGodHammer20261028/RecallAudioUserV4/Source/GuanLei_Recall_Whoosh_Float.wav')
    sample('body',d/'WeaponHitAudio20260916/S_MeleeHit_Quick.wav')
    for i in [1,2]:
        sample('edge'+str(i),d/('MeleeBlockAudio20260927/S_MeleeBlock_0%d.wav'%i))
    for k in ['Flesh','Wood','Metal']:
        for i in range(3):
            name='Impact_'+k+'_'+str(i)
            sample(name,d/'SurfaceImpacts20260914'/(name+'.wav'))
    for name in ['Walk','Run','Dodge','Crouch','Land']:
        for i in range(4 if name in ('Walk','Run') else 3):
            tag='SW_ArmorFoley_%s_%02d'%(name,i+1)
            sample(name+str(i),d/('HeavyArmorFoley20261201/Masters/'+tag+'.wav'),dict(
                package='/Game/Audio/HeavyArmorFoley20261201/'+tag,license='FPSGAME HeavyArmorFoley20261201, source CC0',
                provenance='SourceAssets/HeavyArmorFoley20261201/provenance.json'))
def ramp(x,lo,hi):
    a=np.clip((x-lo)/(hi-lo),0.,1.)
    return a*a*(3-2*a)
def unit(x):
    return x/max(1.e-7,active(x))
def finish(x,level):
    a=unit(envelope(tone(x,47,16200),.00048,.039))
    return match(3.9*np.tanh(a/3.9),level)
def warp(raw,time,center,anchor,speed,bend,span):
    # Integral of a passing, pitch-falling cut, anchored at the recorded energy maximum.
    u=(time-center)/span
    idx=anchor+speed*span*(u-bend*np.log(np.cosh(np.clip(u,-80,80))))
    return np.interp(idx*RATE,np.arange(len(raw)),raw,left=0,right=0)
def read(k):
    if k not in SOURCED:SOURCED[k]=f.read(k,0,35.)
    return SOURCED[k]
def put(x,key,at,gain,rate,low,high,anchor=0.,bend=0.,span=.091,window=None,rev=False):
    src=read(key)
    if rev:src=src[::-1]
    length=min(1.05,len(src)/RATE)
    a=max(0,N(at-anchor/(rate*(1-abs(bend)))-.03))
    b=min(len(x),N(at+(length-anchor)/(rate*(1-abs(bend)))+.08))
    if b<=a:return
    t=np.arange(a,b)/RATE
    y=warp(src,t,at,anchor,rate,bend,span)
    y=envelope(tone(y,low,high),.0007,.027)
    if window:
        left,right=window
        y*=np.exp(-.64*((t-at)/np.where(t<at,left,right))**2)
    x[a:b]+=unit(y)*db(gain)
def murmur(length,source,start,rate,lo,hi):
    src=f.read(source,start,length/RATE*rate+.05)
    z=signal.resample_poly(src,100,round(rate*100))[:length]
    return unit(tone(np.pad(z,(0,length-len(z))),lo,hi))
def bank(x,k,i,at,g):
    # Leave these at original speed. Reuse full-sized masters; deterministic order for comparison.
    add(x,at,read(k+str(i%(4 if k in ['Walk','Run'] else 3))),db(g))
def foot(x,at,i,run,g=0):
    put(x,'S_SupportBeam_Step0'+str(i%4+1),at,g-24 if run else g-25,1.15 if run else 1.01,49,610)
    put(x,'S_stone01',at+.003,g-28,[1.09,.94,1.17,1.0][i%4],172,6490)
    bank(x,'Run' if run else 'Walk',i,at,g+(-5.6 if run else -7.4))
def movements():
    out={}
    for k in ['Walk','Run']:
        for i in range(4):
            x=np.zeros(N(.353 if k=='Run' else .45))
            foot(x,0,i,k=='Run')
            out[k+str(i+1)]=x
    for k,fr,t,tag,i in [('IdleToWalk',30,.11,'Walk',1),('WalkToRun',29,.11,'Run',2),
                  ('RunToWalk',29,.169,'Land',2),('WalkToIdle',30,.235,'Walk',0),('StepBack',24,.058,'Dodge',0)]:
        x=np.zeros(fr*800)
        bank(x,tag,i,t,-9 if tag!='Dodge' else -6.7)
        put(x,'S_stone01',t+.024,-27,.92,89,5600)
        out[k]=envelope(x,.001,.029)
    return out
def geometry(src):
    wake=json.loads((src/'FX/Wake.json').read_bytes())
    # Sum the live ribbon widths over arc length. The fade follows the runtime material.
    env=np.zeros((142,11))
    for strip in wake['strips']:
        t=np.array(strip['t']);edges=np.array(strip['edges']);kind=strip['kind']
        ds=np.linalg.norm(np.gradient(edges.mean(1),axis=0),axis=1)
        area=ds*np.linalg.norm(edges[:,0]-edges[:,1],axis=1)
        life=wake['layers'][kind][-1]
        birth=ramp(t,24,31)*(1.-ramp(t,94,105))
        age=np.arange(142)[:,None]-t
        env[:,kind]+=(ramp(age,-.12,.24)*np.clip(1.-age/life,0,1)**2)@(area*birth)
    light=env/(np.max(env,axis=0,keepdims=True)+1.e-6)
    tracks={}
    for key in ATTACK:
        d=json.loads((src/('Attacks/'+key+'_path.json')).read_bytes())
        p=np.array(d['points_cm'])
        shift=np.array(d['trajectory_y_cm'])
        if key=='Whirlwind':wake['travel']=shift.tolist()
        p[:,:,1]+=shift[:,None]*(1.25 if key=='Whirlwind' else 1.)
        v=np.gradient(p,axis=0)*.6
        axis=p[:,0]-p[:,-1];axis/=np.linalg.norm(axis,axis=1)[:,None]
        # Tangential vs lengthwise air displacement across the blade and the pole.
        along=np.sum(v[:,0]*axis,axis=1)
        across=np.linalg.norm(np.cross(v[:,3],axis),axis=1)
        tip=np.linalg.norm(v[:,0],axis=1)
        shaft=np.linalg.norm(.52*v[:,-1]+.48*v[:,0],axis=1)
        radial=np.array([0,183,107])-p[:,3]
        toward=(v[:,3]*radial).sum(axis=1)/np.maximum(1.,np.linalg.norm(radial,axis=1))
        tracks[key]=dict(markers=d['markers'],tip=tip,across=across,shaft=shaft,along=along,toward=toward)
    return tracks,light,wake
def attack(key,s,d,light):
    i=ATTACK.index(key)
    edge,wood,pressure,wake,rate,bend,root,tail=DESIGN[s]
    n=(len(d['tip'])-1)*800
    time=np.arange(n)/RATE
    body=np.zeros(n);blade=np.zeros(n);fx=np.zeros(n)
    def arm(t,k,idx,g):
        bank(body,k,idx,t,g)
    def putb(k,t,g,r,lo,hi,a=0,win=None):
        put(blade,k,t,g,r*rate,lo,hi,a,bend,window=win)
    def curve(vals):
        return np.interp(time*60,np.arange(len(vals)),ndimage.gaussian_filter1d(vals,.70))
    marks=d['markers']
    # Isolate power strokes from the slow return to the guard position.
    gate=ramp(time*60,marks['Release']-8,marks['Release']-1)*(1-ramp(time*60,marks['ContactEnd']+2,marks['ContactEnd']+12))
    across=curve(d['across']);tip=curve(d['tip']);air=curve(d['shaft'])
    pierce=curve(np.maximum(0,d['along']))
    drag=(tip*.24+across*.65+pierce*.41+air*.24)*gate
    power=(drag/max(.001,drag.max()))**1.42
    # A changing resonant band excited by recorded moving air, no oscillator tone.
    wind=murmur(n,'Wind_Howling_Storm_01',5.4+i*3.31+s*.47,.76+.05*s,90,11900)
    low=murmur(n,'Wind_Howling_Storm_01',18.3-i*.9+s*.36,.62+.03*i,63,461)
    freq=(np.log2(570+3400*power)+np.clip(curve(d['toward'])/83,-.47,.48)
          +np.log2([1.01,1.48,.83,.65][s]))
    hiss=0
    for f0 in [315,520,854,1400,2300,3780,6200,9600]:
        hiss+=unit(tone(wind,f0*.73,f0*1.32))*np.maximum(0.,1.-np.abs(freq-np.log2(f0))/.74)
    blade+=hiss*power*db(edge-6)
    blade+=low*power*db(pressure-5)
    # Individual air cuts start at different distances, speeds and onsets.
    if key=='Thrust':
        arm(.105,'Crouch',1,-14);foot(body,.296,0,False,-6)
        put(body,'Impact_Wood_1',.502,-30,1.12,203,4100)
        putb('sw3',.267,-5+wood,1.32,127,4700,.045,(.042,.065))
        putb('sw2',.326,edge,1.33,321,14600,.076,(.052,.083))
        putb('shaft',.314,-1+wood,1.39,127,1910,.185,(.068,.063))
        putb('sw4',.523,-11,1.21,540,9100,.105,(.043,.066))
    elif key=='Sweep':
        arm(.14,'Walk',2,-12);foot(body,.253,1,False,-6.7)
        arm(.709,'Crouch',2,-12)
        putb('shaft',.424,wood,1.03,93,2400,.185,(.137,.128))
        putb('sw4',.467,edge,1.03,235,14400,.104,(.093,.146))
        putb('sw3',.52,-3+wood,.82,120,6500,.046,(.093,.148))
        putb('surge',.457,-3+pressure,.96,50,810,.20)
        putb('sw2',.736,-12,1.06,240,4680,.075)
    elif key=='Chop':
        arm(.128,'Dodge',1,-12.5);foot(body,.54,3,False,-5)
        arm(.72,'Land',2,-11)
        putb('sw3',.257,-7,1.16,161,5930,.045,(.091,.097))
        putb('return',.531,pressure,.95,48,980,.415,(.181,.111))
        putb('shaft',.543,wood,.86,90,3600,.185,(.169,.076))
        putb('sw2',.551,edge,1.08,280,11200,.075,(.08,.10))
        putb('sw4',.602,-5,.88,160,7200,.104,(.069,.085))
        putb('sw3',.914,-11,.80,185,4500,.045,(.054,.107))
    elif key=='ChargeThrust':
        for j,fr in enumerate([12,21,33,41]):foot(body,fr/60,j,True,-3 if j==3 else -7)
        arm(.394,'Crouch',2,-12);arm(1.14,'Walk',3,-12)
        put(body,'Impact_Wood_2',1.152,-26,.86,115,5310)
        rush=curve(np.maximum(0,d['along']))+curve(d['shaft'])*1.2
        rush=np.clip(rush/np.max(rush),0,1)*ramp(time,.07,.27)*(1-ramp(time,.62,.735))
        blade+=unit(tone(wind,185,2590))*ndimage.gaussian_filter1d(rush[::120],6).repeat(120)[:n]*db(-5)
        putb('surge',.419,-4+pressure,.71,51,1230,.2,(.185,.153))
        putb('sw4',.506,-5+wood,1.08,180,7620,.105,(.09,.078))
        putb('sw2',.624,edge,1.13,218,14200,.075,(.067,.075))
        putb('shaft',.627,wood,1.21,110,3100,.185,(.11,.072))
        putb('return',.66,-2+pressure,1.17,53,1200,.415,(.152,.058))
        putb('sw3',1.012,-9,.91,168,4800,.045)
    else:
        for j,fr in enumerate([16,34,44,54,64,73,80,87,94,105]):
            foot(body,fr/60,j,True,-5 if j in [0,1,4,8] else -13)
        arm(1.66,'Land',1,-11)
        for j,t in enumerate([33/60,73/60]):
            putb('shaft',t-.056,wood-1+j,.81+j*.11,94,2480,.185,(.163,.156))
            putb(['sw2','sw4'][j],t,edge-1+j,1.02+.1*j,216,13200,[.075,.105][j],(.108,.126))
            putb('surge',t+.006,pressure-3+j,.85+j*.16,58,1412,.20)
            putb('sw3',t+.091,-4+.5*edge,.80+j*.04,160,8000,.045,(.062,.158))
        putb('sw4',.946,-7,.89,157,5890,.105,(.07,.08))
        putb('shaft',1.554,-6,.76,94,2350,.185,(.115,.115))
        putb('sw3',1.604,-7,.82,181,4710,.045,(.077,.153))
    if key=='Whirlwind':
        # Derive three audible layers independently from gold, cyan and air/dust ribbon geometry.
        bronze=curve(light[:,[0,1,2,4,6,10]].mean(axis=1))
        cyan=curve(light[:,[3,5,7]].mean(axis=1))
        swirl=curve(light[:,[8,9]].mean(axis=1))
        z=unit(tone(wind,139,2930))
        inhale=murmur(n,'S_StarMarrow_FlameLoop',.7+s*.4,.75+.12*s,315,6700)
        gold=unit(tone(z,340,1780))
        fx+=low*(swirl**.66)*db(-1+pressure*.6)
        fx+=gold*bronze**.78*db(-3+wood*.5)
        fx+=inhale*cyan*db(-2 if s==2 else -7)
        fx+=unit(tone(wind,470,5500))*swirl*.78
        for h,vol in [(1,.52),(1.66,.32),(2.91,.13)]:
            b,a=signal.iirpeak(h*root,(21 if s==2 else 6)*h,fs=RATE)
            fx+=unit(signal.lfilter(b,a,z))*vol*cyan*(1.6 if s==2 else .32)
        if s==2:
            for at,ratio in [(.546,1.),(1.219,1.19)]:
                put(fx,'edge1',at,-9,ratio,.8e3,8800,.085,window=(.016,.11))
    else:
        # Acoustic turbulence only on the four attacks that have no luminous strip.
        after=signal.lfilter([1-np.exp(-1/(RATE*tail*.36))],[ 1., -np.exp(-1/(RATE*tail*.36))],power)
        fx+=unit(tone(wind,170,2830))*after
        fx+=low*after*db(pressure*.45)
        if s==2:
            b,a=signal.iirpeak(root*(.91+.06*i),16,fs=RATE)
            fx+=unit(signal.lfilter(b,a,wind))*.51*after
    # An edge shiver has no target contact. It belongs to the pass itself.
    for j,fr in enumerate([marks['PeakSpeed']]+([73] if i==4 else [])):
        t=fr/60
        ring=read('edge'+str(1+(j+i)%2))
        ring=ring[N(.107 if (j+i)%2==0 else .062):]
        ring=envelope(tone(ring,1328,8100),.016,.065)
        ring=signal.resample(ring,N([.18,.24,.36,.19][s]*(1.1 if i==4 else 1.)))
        add(blade,t+.007,unit(ring),db([-17,-11,-13,-20][s]))
    # Hold a common blade level across variants. Wake, body and contact are printed separately as well.
    target=[-20,-18.8,-18.3,-18.55,-18.5][i]
    blade=unit(blade)
    fx=unit(fx)*db(wake+(-2.8 if i==4 else -6.3))
    k=db(target)/active(blade+fx)
    for bus in (blade,fx):
        bus*=k
    # Attenuate incidental metal under a pass, and restore it as the air clears.
    body=body*(1.-.44*power)
    main=finish(blade+fx+body,target)
    return dict(Motion=main,Wind=finish(blade+fx,target),Blade=match(blade,0),Effect=match(fx,0),Armor=match(body,0))

TOUCH=['ThrustHit','SweepHit','ChopHit','ChargeHit','SpinHit1','SpinHit2']
def impact(i,s):
    x=np.zeros(N([.32,.39,.55,.44,.35,.48][i]))
    rate=[1.03,1.18,.97,.80][s]*[1.17,1.04,.86,.99,1.09,.964][i]
    core=[1,2,0,2,1,0][i]
    put(x,'Impact_Flesh_'+str(core),0,0,rate,56,7250)
    put(x,'Impact_Wood_'+str((core+1)%3),.003,-5,rate*.88,63,3120)
    put(x,'body',.021,-4 if i in [2,3,5] else -8,rate,58,1240,.112,.08,window=(.03,.105))
    if i in [1,4,5]:
        put(x,'sw3',.025,-5,rate*1.12,420,9730,.045,window=(.02,.094))
    if i in [0,3]:
        put(x,'Impact_Flesh_'+str((core+2)%3),.043,-7,rate*.76,185,3210)
    if i in [2,3,5]:
        put(x,'surge',.029,-4 if s==3 else -8,rate*.86,51,519,.20,window=(.035,.086))
    put(x,'Impact_Metal_'+str(core),.004,[-11,-8,-9,-13][s],.84*rate,305,7540)
    return finish(x,[-18.3,-18.25,-17.7,-17.9,-18.5,-17.9][i])
def stitch(bank,scenes,mode,length):
    reel=np.zeros(N(length))
    for j,sc in enumerate(scenes):
        k=sc['key'];t=sc['t']
        if k in ATTACK:
            add(reel,t,bank[k+('Wind' if mode=='Wind' else '')])
            if mode=='Full':
                for a,fr in enumerate(sc['hits']):
                    add(reel,t+fr/60,bank[TOUCH[ATTACK.index(k)+a]],.82)
        elif mode=='Wind':continue
        elif k in ['Walk','Run']:
            if sc['rate']<0:
                for offset in [0,.6]:add(reel,t-offset/sc['rate'],bank['StepBack'])
            else:
                for i,ofs in enumerate(([0,36] if k=='Walk' else [0,18,34,54,69,89])):
                    add(reel,t+ofs/60/sc['rate'],bank[k+str((i+(2 if j in (4,7) else 0))%4+1)])
        else:
            tag='Alert' if j==1 else 'HitA' if k=='Hit' else k
            add(reel,t,bank[tag][sc['frame']*800:])
            if k in ['Death','DeathDown']:add(reel,t+(sc['falls'][0]-sc['frame'])/60,bank['Drop' if k=='Death' else 'DropDown'])
    return .85*np.tanh(reel/.85)
def main(base):
    parent=base/'ArtProduction/SourceAssets/Characters'/NAME
    src=parent/'Stage4AttacksR9'
    prev=parent/'Audio'/old.BATCH;out=parent/'Audio'/BATCH
    reviews=base/'ArtReviews'/NAME/'Audio';review=reviews/BATCH
    reg(base)
    info=json.loads((prev/'timeline.json').read_bytes())
    picks=json.loads((prev/'mix.json').read_bytes())['picks']
    scenes=info['scenes'];a0=scenes[11]['t']; a1=scenes[16]['t']
    tracks,light,wake=geometry(src)
    common=movements()
    for k,ch in picks.items():
        if k not in common and k not in ATTACK+['Pierce','Cut','Cleave']:
            common[k]=sf.read(prev/'Candidates'/ch/(ch+'_'+k+'.wav'))[0]
    info['groups']=TITLES
    info['batch']=BATCH
    labels={k:old.LABELS[k] for k in ATTACK}
    labels.update(dict(zip(TOUCH,['刺入','横扫命中','重劈命中','冲刺刺中','旋风首击','旋风次击'])))
    for role,name in [('Wind','风与特效'),('Blade','仅破风'),('Effect','仅尾流'),('Armor','仅甲片与步点')]:
        for k in ATTACK:labels[k+role]=old.LABELS[k]+' · '+name
    info['labels']={**labels,**{k:old.LABELS[k] for k in common}}
    banks=[];outs={};tags=list('ABCD')+['MIX']
    for s,ch in enumerate(tags):
        bp=common.copy()
        if s<4:
            for k in ATTACK:
                stems=attack(k,s,tracks[k],light)
                for num,wav in stems.items():bp[k+('' if num=='Motion' else num)]=wav
            for i,k in enumerate(TOUCH):bp[k]=impact(i,s)
        else:
            for k in ATTACK:
                for stem in ('','Wind','Blade','Effect','Armor'):bp[k+stem]=banks[PICKS[k]][k+stem]
            for i,k in enumerate(TOUCH):bp[k]=banks[PICKS[ATTACK[min(4,i)]]][k]
        banks.append(bp)
        for k,x in bp.items():
            p=out/'Candidates'/ch/(ch+'_'+k+'.wav')
            if k in common and s>0:continue
            if s==4:continue
            write(p,x)
        for mode in ['Full','Air','Wind']:
            x=stitch(bp,scenes,mode,info['duration'])
            name='PG_'+ch+('' if mode=='Full' else '_'+mode)
            write(review/(name+'.wav'),x)
            outs[ch,mode]=x
        print(ch,len(bp),'roles',flush=True)
    def clip(x,t0=a0,t1=a1):
        return envelope(x[N(t0):N(t1)].copy(),.003,.032)
    preview={}
    def seq(name,pieces,space=.25):
        w=np.concatenate([np.r_[a,np.zeros(N(space))] for a in pieces])
        write(review/(name+'.wav'),w)
        preview[name]=dict(seconds=len(w)/RATE,step=len(w)/RATE/len(pieces))
    for mode,slug in [('Full','COMBAT'),('Air','MISS'),('Wind','WIND')]:
        seq(slug+'_ABCD',[clip(outs[c,mode]) for c in 'ABCD'])
        seq('MIX_'+slug,[clip(outs['MIX',mode])],0.)
    seq('WHIRL_ABCD',[clip(outs[c,'Air'],scenes[15]['t'],a1) for c in 'ABCD'])
    seq('ARMOR',[clip(outs['A','Full'],scenes[2]['t'],a0)],0.)
    prevmix=sf.read(reviews/old.BATCH/'MIX.wav')[0]
    # Match the short comparison using program active level, no changes to the source prints.
    seq('R1_R2',[match(clip(x),-20.6) for x in (prevmix,outs['MIX','Full'])],.39)
    for name in list(preview)+['PG_'+tag for tag in tags]:
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-n','-i',str(review/(name+'.wav')),
                        '-codec:a','libmp3lame','-q:a','2',str(review/(name+'.mp3'))],check=True)
    info['preview']=preview;info['picks']={k:tags[s] for k,s in PICKS.items()}
    make_selector(HERE,reviews/old.BATCH,review,info,wake)
    save(out/'timeline.json',info);save(out/'manifest.json',f.METRICS)
    save(out/'motion.json',dict(attacks={k:{field:val.tolist() if isinstance(val,np.ndarray) else val for field,val in data.items()} for k,data in tracks.items()},
        wake_layers=wake['layers'],response=light.tolist()))
    save(out/'provenance.json',dict(batch=BATCH,usage='Internal selection. Raw spatial mono WAV. No UE release.',model=None,seed=None,
        process='Deterministic Foley, modulated by tracked R9 blade velocity and authored ribbon age. No model generation.',
        profiles=DESIGN,fields='edge,shaft,pressure,wake,rate,bend,cavity,release',picks=info['picks'],
        common='All shared non-attack cues reside in A. R1 selection retained except gait and attacks.',
        r1=dict(selection=sha(prev/'mix.json'),sources=sha(prev/'provenance.json'),roles={k:picks[k] for k in common if k not in movements_keys}),
        armor='SourceAssets/HeavyArmorFoley20261201/Masters',sources=f.SOURCES,
        paths={k:sha(src/'Attacks'/(k+'_path.json')) for k in ATTACK},
        fx=sha(src/'FX/Wake.json'),material=sha(src/'FX/Whirlwind.ush'),files={p.name:sha(p) for p in [Path(__file__),HERE/'selector.py',Path(old.__file__),Path(f.__file__),HERE.parent/'AudioR1/audition.html']}))
    print(preview)
movements_keys=['Walk'+str(i+1) for i in range(4)]+['Run'+str(i+1) for i in range(4)]+['IdleToWalk','WalkToRun','RunToWalk','WalkToIdle','StepBack']
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--data-root',type=Path,required=True)
    main(parser.parse_args().data_root.resolve())
