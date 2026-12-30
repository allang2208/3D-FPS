"""Armour R2. Render recorded metal-on-stone skids from the 60 Hz skinned contact curves.
The R1 takes stay immutable. Importing this script does not run the UE editor.
"""
from pathlib import Path
import hashlib, json, argparse
import numpy as np
from scipy import signal, ndimage
import soundfile as sf
import compose_belltail_r1 as first
from armor_contact_r2 import BATCH
from compose_belltail_r1 import f, N, RATE, active, envelope, add, db, tone, match

HERE=Path(__file__).resolve().parent
SEED=29122908
NAMES=['厚铜拖行','叠甲错扣','刃缘刮石','重甲猎行']
# A: long worn bronze bearing area. B: articulated overlapping sections.
# C: bright edge bite / rough flagstone. D: deep layered mass with restrained ring.
# Speed, low drag, plate bite, edge hiss, clank, body resonances in Hz.
MIX=[(.62,-1,-6,-10,-9,(147,291,638,1199)),
     (.86,-5,-1,-7,-2,(223,487,1042,1880)),
     (1.09,-6,-3,-1,-8,(342,763,1637,2990)),
     (.73,0,-3.5,-5,-5,(118,254,561,1432))]
REF={'Hurt1':'Hurt','Hurt2':'Hurt','Expose6':'Expose','Lift':'TailDrum'}
MOTION_GAIN={'Awake':-2.1,'Idle':-4.5,'Start':0.,'Crawl':0.,'Rush':0.,'Brake':0.,'Bite':-4.1,
             'Sweep':-2.,'Lunge':-1.6,'Slam':-2.9,'Shriek':-6.,'Gather':-2.,'Resonate':-6.2,
             'Release':-1.3,'Whip':-2.2,'Lift':-3.2,'Expose':-3.1,'Expose6':-3.1,
             'Hurt1':-5.6,'Hurt2':-5.6,'Push':0.,'StunIn':-2.1,'Stun':-4.4,'Recover':-2.3,'Death':-2.5}
# The former sand, leaf and slime drag layers are deliberately absent from this mix.
REMOVE={'RockDrag','wet','leaves01','leaves02','gravel','mud02','armour_straps'}
MOVE={'Start','Crawl','Rush','Brake'}
NEW_GAIN={'Crawl':-19.7,'Rush':-18.2,'Brake':-18.8,'Start':-19.6,'Idle':-23.45}
FREEZE={'Stun':2.4,'Idle':5.60,'Resonate':1.60}
DETAILS={}


def setup(base):
    first.prepare(base)
    data=f.ROOT/'SourceAssets/HeavyArmorFoley20261201/CC0_Raw/provenance_raw.json'
    for item in json.loads(data.read_text(encoding='utf-8-sig'))['items']:
        k=item['role']
        if k in f.FILES:
            p,path,old=f.FILES[k]
            f.FILES[k]=(p,path,{**{a:item.get(a) for a in ['title','freesound_id','license','page_url']},
                               'quality':'derived from existing CC0 MP3 preview; 48 kHz working WAV'})
    folder=base/'ArtProduction/SourceAssets/Monsters/ObeliskCourtLords/Loadbearer/Audio_V43_20261222/FinalMasters'
    for key in ['AxeDrag','RitualRockDrag']:
        p=folder/('SW_LB_'+key+'.wav')
        f.FILES[key]=(p,p.relative_to(base).as_posix(),{'use':'Existing project audio, internal use, underlying source rights retained.'})


def dbnorm(y,level):
    return y*(db(level)/max(1.e-8,active(y)))


def contour(data,key,dur,n,loop):
    """Separate local sliding, lateral shift, armoured section movement and hammer clearance."""
    sample=REF.get(key,key)
    t=data[sample+'_t']; a=data[sample]
    # Seven tenths of a second is plenty for a scrape to come to rest.
    # The pose archive is in centimetres. The cycle envelope is circular.
    clock=np.arange(n)/RATE
    if key=='Expose6':
        # As in ABelltailSerpentLord::Present: only the exposed hold is stretched.
        clock=clock-2.4*np.clip((clock-.45)/(179/60-.45+2.4),0.,1.)
    if key=='Lift':
        # Use the middle full stroke rather than the slightly different initial approach.
        clock+=3.*1.5
    def read(values,smooth=.024):
        vals=ndimage.gaussian_filter1d(values,max(.55,smooth/np.median(np.diff(t))),
                                      mode='wrap' if loop else 'nearest')
        return np.interp(clock,t,vals)
    def drive(i,area,velocity):
        load=np.clip(a[:,i,1]/area,0,1.6)
        soft=np.clip((a[:,i,2]-1.)/velocity,0.,1.8)
        # Dull under sustained friction, more overtones on crosswise loading.
        return read(load**.42*soft**.58*np.clip(a[:,i,5]/.58,.35,1.2))
    belly=drive(1,1180,253)
    front=drive(0,132,290)
    hammer=drive(3,18,620)
    lateral=read(np.clip(a[:,1,3]/135,0.,1.75)**.86 * np.clip(a[:,1,1]/1200,0.,1.2)**.44)
    articulated=read(np.clip((a[:,2,6]-5)/254,0,1.6)**.6,.036)
    return belly,front,hammer,lateral,articulated


def preserve(old,key,s):
    """Rebuild the retained dry jaw, breath, attack and spell edits without the old surface."""
    edit=old['edits']['ABCD'[s]+'_'+key]
    length=old['lengths']['ABCD'[s]+'_'+key+'.wav']
    p=first.Part(length+edit['loop_overlap'],s,edit['seed'])
    for ev in edit['layers']:
        name=ev['source'] if isinstance(ev,dict) else ev[0]
        if name in REMOVE:continue
        if isinstance(ev,dict) and name=='air' and abs(ev['window'][1]-.77)<1e-4:continue
        if isinstance(ev,dict):
            p.flex(name,ev['at'],ev['level'],*ev['window'],ev['length'],*ev['band'],ev['rate_curve'],
                   ev['reverse'],ev['attack'],ev['tail'],ev['ripple'])
        else:
            p.layer(*ev)
    if not p.edits:return np.zeros(N(length)),[]
    return p.mix(-18.85,edit['tail'],key in first.LOOPS),p.edits


def roughen(x,hz):
    # A short group of damped modes driven by metal friction, not a pure oscillator.
    out=np.zeros_like(x)
    for freq,q,w in zip(hz,[3.9,6.8,10.5,14.5],[.68,.81,.53,.29]):
        b,a=signal.iirpeak(freq,q,fs=RATE)
        v=signal.lfilter(b,a,x)
        out+=w*dbnorm(v,0.)
    return dbnorm(out,0.)


def fold(y,n):
    # The last 100 ms plays under the identical first-phase envelope of the next lap.
    count=len(y)-n
    u=np.linspace(0,np.pi/2,count)
    y[:count]=y[n:]*np.cos(u)+y[:count]*np.sin(u)
    return y[:n]


def metal(key,s,n,seed,data):
    rng=np.random.default_rng(seed)
    loop=key in first.LOOPS
    d=n/RATE
    size=n+N(.105) if loop else n
    long=size/RATE
    belly,fore,hammer,side,rings=contour(data,key,d,n,loop)
    def cyc(a):return np.resize(a,size)
    belly,fore,hammer,side,rings=map(cyc,[belly,fore,hammer,side,rings])
    # A carrying patch under the abdomen is always the low layer. When nothing
    # is sliding the drive drops to zero, including the airborne part of CoilLunge.
    raw=belly*.72+fore*.28
    rel=1. if key not in MOVE else (.83 if key=='Crawl' else 1.21 if key=='Rush' else 1.)
    shift=side/(side.max()+.025)
    base=raw*(.60+.48*shift)
    rate,low,bite,edge,clink,frequencies=MIX[s]
    speed=rate*rel
    events=[]
    def bed(k,windows,ratio,lo,hi):
        # Crosslay real sustained sliding strokes, starting from different regions and directions.
        out=np.zeros(size)
        start=-.13
        j=0
        while start<long:
            l,r=windows[int(rng.integers(len(windows)))]
            anchor=float(rng.uniform(l,min(l+.42*(r-l),r-.19)))
            length=min(r-anchor,float(rng.uniform(.60,1.52)))
            pitch=float(ratio*rng.uniform(.90,1.10))
            a=f.read(k,anchor,length)
            if j%2:a=a[::-1]
            a=signal.resample(a,round(len(a)/pitch))
            a=envelope(tone(a,lo,hi),.089,.144)
            add(out,start,dbnorm(a,0.))
            events.append([k,start,anchor,length,pitch,'rev' if j%2 else 'fwd'])
            start+=max(.136,len(a)/RATE-.147)
            j+=1
        # Round only sparse high crests. Let the movement set the large-scale level.
        return dbnorm(2.8*np.tanh(out/2.8),0.)
    metal_long=[(.37,2.08),(2.63,4.20),(3.18,5.17),(4.19,5.96),(5.06,6.17)]
    pressure=bed('metal_scrape_4',metal_long,.71*speed,61,4530)
    mid=bed('metal_scrape_4',metal_long,1.16*speed,230,[3440,5960,8800,5900][s])
    axe=bed('AxeDrag',[(.11,1.12)],.89*speed,82,6840)
    stone=bed('RitualRockDrag',[(.14,1.12)],.93*speed,52,1390)
    # Vary drag speed in response to lateral travel while staying inside the source window.
    def flex_speed(x):
        dist=np.cumsum(.81+.44*shift+.11*raw)
        return np.interp(dist/dist[-1]*(size-1),np.arange(size),x)
    low_body=dbnorm(tone(flex_speed(pressure),58,910),low)+dbnorm(stone,low-6.2)
    resin=roughen(pressure+.53*axe,frequencies)
    face=(low_body*base + dbnorm(resin,[-2.2,-3.7,-5.8,-2.8][s])*raw*(.64+.57*shift))
    edge_layer=dbnorm(flex_speed(mid),edge)*(.28*raw+.68*side)
    dragging=dbnorm(axe,bite)*(.49*base+.61*fore+.67*hammer)
    # Articulation comes from the plates and suspended linked tail, independently
    # of the hammer-to-stone clearance; no repeated full-volume clank per plate.
    details=np.zeros(size)
    scrape=np.zeros(size)
    plans=[('plate_hinge_clank',[13.61,32.95,26.36,4.81],.083,.295,158,5440),
           ('heavy_armour',[81.36,82.72,80.03,47.6],.055,.201,140,6910),
           ('metal_clanks_rs',[12.16,13.82,.67,4.19],.021,.187,115,4100),
           ('armor_chinks',[66.62,71.82,53.74,123.19],.041,.186,485,9480)]
    marks=[('metal_scrape_clt',[1.76,2.41,5.44,7.70,9.79],.033,.162,361,8400),
           ('small_metal_scr',[9.68,11.84,41.49,179.22,222.19],.045,.133,486,9200),
           ('short_rusty_scr',[.05],.039,.141,277,6080)]
    def texture(spec,dest,t,vol,rate_mult):
        k,at,lead,span,lo,hi=spec
        offset=float(rng.choice(at))-lead
        x=f.read(k,offset,span)
        play=float(rate_mult*rng.uniform(.81,1.2))
        x=signal.resample(x,max(16,round(len(x)/play)))
        x=envelope(tone(x,lo,hi),.005,.071)
        add(dest,t-lead/play,dbnorm(x,vol))
        events.append([k,t-lead/play,offset,span,play,'detail',vol])
    i=0
    t=.006
    while t<long:
        frame=min(size-1,N(t))
        drive=float(shift[frame])
        texture(marks[int(rng.choice(3,p=[.56,.24,.20]))],scrape,t,float(edge+rng.uniform(-3.8,.4)),speed)
        if i%2==0 or s==1:
            texture(plans[int(rng.choice(4,p=[.24,.27,.30,.19]))],details,t+.011,
                    float(clink+rng.uniform(-5.,-.1)),rate*1.08)
        t+=rng.uniform(.092,.178)/(rel*(.84+.47*drive)*[.88,1.22,1.07,1.01][s])
        i+=1
    # Plate edges catch harder on the two lateral pushes; linked segments follow later.
    slide=(face+edge_layer+dragging+scrape*(.27*base+.61*side+.33*hammer))
    joints=details*(.22*raw+.53*rings+.29*side+.15*hammer)
    if loop:
        slide=fold(slide,n)
        joints=fold(joints,n)
    else:
        envelope(slide,.008,min(.12,.13*d))
        envelope(joints,.009,min(.131,.19*d))
    return slide,joints,events

def accent(key,s,seconds):
    # Worn plate corners, independently timed from impacts on a target.
    marks={'Rattle':(.014,.193),'Start':(.13,), 'Brake':(.143,.424),
           'Push':(.045,.376),'Death':(.284,.781),'Fall':(.032,.249,.56),
           'TailFall':(.067,), 'Awake':(.694,1.73),
           'StunIn':(.119,), 'Recover':(.211,),
           'Hurt1':(.008,), 'Hurt2':(.031,), 'Expose':(.26,), 'Expose6':(.26,),
           'SweepDrop':(.036,), 'RearDrop':(.009,), 'SlamDrop':(.015,),
           'Beat1':(.009,), 'Beat2':(.016,), 'Beat3':(.026,), 'TailHit':(.011,)}
    p=first.Part(seconds,s,SEED+s)
    for j,t in enumerate(marks.get(key,())):
        i=(j+s+len(key))%4
        rate=[.69,.95,1.12,.78][s]
        p.layer('plate_hinge_clank',t,-1-j*2,rate,[13.575,32.915,26.335,38.807][i],.254,105,6900,.002,.091)
        p.layer('metal_scrape_clt',t+.027,-3-j*2,rate,[1.728,2.389,5.402,7.656][i],.24,230,8000,.011,.106)
        p.layer('Impact_Metal_0',t+.014,-7-j*3,.82,0.,.071,139,7140,ring=(MIX[s][-1][0],.37))
    if key=='Lunge':
        # Axis reverses on frame 47 after the airborne gap. This scrape belongs to the body,
        # not the rear drop, which stays on its original separate world contact stem.
        p.layer('metal_scrape_4',47/60,-3,.9,3.44,.34,150,5700,.012,.149)
        p.layer('heavy_armour',48/60,0.,.76,81.30,.209,137,6890)
    if not p.edits:return np.zeros(N(seconds)),[]
    return p.mix(-18.3,.052),p.edits


def create(s,old,curves,out):
    bank={}
    for i,key in enumerate(first.LABELS):
        tag='ABCD'[s]+'_'+key
        seed=SEED+s*1000+i
        core,kept=preserve(old,key,s)
        duration=len(core)/RATE
        a,extra=accent(key,s,duration)
        if key in MOTION_GAIN:
            body,chain,cuts=metal(key,s,len(core),seed,curves)
        else:
            body=chain=np.zeros_like(core)
            cuts=[]
        # Use the same physical gain throughout the move, rather than normalizing
        # every near-still part into a continuous audible scrape.
        core_gain={'Crawl':-16.8,'Rush':-14.5,'Start':-10.,'Brake':-9.,
                   'Awake':-2.6,'Push':-4.7,'Sweep':-1.6,'Lunge':-1.2,'Death':-1.8,
                   'Hurt1':-2.,'Hurt2':-2.,'Rattle':-3.5,'Fall':-3.}.get(key,0.)
        acc_gain=-1 if key in ['Fall','Push','Brake','Start','Hurt1','Hurt2','Rattle'] else -5.5
        scale=.082*db(MOTION_GAIN.get(key,0.))
        # Equalize the nominal continuous glide before mixing. The phase envelope is preserved.
        if key in ['Crawl','Rush','Start','Brake']:
            scale=db(-17.75)/active(body+chain)
        ground=body*scale
        interlock=chain*scale+a*db(acc_gain)
        y=tone(core*db(core_gain)+ground+interlock,46,16900)
        if key in first.LOOPS:
            # Apply the filter with a running periodic state for seamless loop wraps.
            unfiltered=core*db(core_gain)+ground+interlock
            y=tone(np.tile(unfiltered,2),46,16900)[len(core):]
        else:envelope(y,.001,.036)
        target=NEW_GAIN.get(key,old['edits'][tag]['target'])
        norm=max(1.e-7,active(y))
        y=match(3.5*np.tanh(y/(3.5*norm)),target)
        bank[key]=y
        f.write(out/'Candidates'/'ABCD'[s]/(tag+'.wav'),y)
        if key in ['Crawl','Rush','Brake','Lunge','Sweep','Start','Slam','Death','Push','Lift']:
            # For audition / downstream independent spatial placement; do not play over the full stem.
            for label,z in [('Contact',ground),('Joints',interlock)]:
                f.write(out/'Components'/'ABCD'[s]/(tag+'_'+label+'.wav'),match(z,-20 if label=='Contact' else -23))
        DETAILS[tag]=dict(seed=seed,core_gain_db=core_gain,accent_gain_db=acc_gain,friction_scale=scale,
                          rms_target=target,surface_cuts=cuts,accent=extra,retained_r1_edits=kept)
    return bank


def passage(bank):
    # Identical travel demo for the previous take and all four new arrangements.
    x=np.zeros(N(6.))
    for key,time,repeat in [('Start',0.,1),('Crawl',1.,1),('Rush',2.995,2),('Brake',4.96,1)]:
        y=np.tile(bank[key],repeat)
        add(x,time,envelope(y,.024,.048))
    return match(1.54*np.tanh(x/1.54),-18.8)


def generate(base):
    setup(base)
    prod=base/'ArtProduction/SourceAssets/Monsters/BelltailSerpent/Audio'
    r1=prod/first.BATCH
    out=prod/BATCH
    review=base/'ArtReviews/BelltailSerpent/Audio'/BATCH
    review.mkdir(parents=True,exist_ok=True)
    old=json.loads((r1/'provenance.json').read_text(encoding='utf-8'))
    old['lengths']={item['file']:item['seconds'] for item in json.loads((r1/'manifest.json').read_text(encoding='utf-8'))}
    curves=dict(np.load(out/'armor_motion.npz'))
    grid=[];quick=[];drums=[];travel=[]
    for i,code in enumerate('ABCD'):
        stems=create(i,old,curves,out)
        full=first.reel(stems)
        first.export(review,'PREVIEW_'+code,full)
        grid.append(dict(code=code,name=NAMES[i],stats=f.METRICS[-1],peaks=[int(np.abs(v).max()*1000) for v in np.array_split(full,540)]))
        dr=first.mix(first.drum(stems,False))
        first.export(review,'DRUM_'+code,dr)
        drums.append(dr)
        lane=passage(stems)
        first.export(review,'MOVE_'+code,lane)
        travel.append(lane)
        before={k:sf.read(r1/'Candidates'/code/(code+'_'+k+'.wav'))[0] for k in MOVE}
        prev=passage(before)
        first.export(review,'COMPARE_'+code,np.concatenate([prev,lane]))
        cut=np.zeros(N(10))
        add(cut,0,lane)
        for dst,src,dur in [(5.89,14.94,1.443),(7.44,16.55,1.52),(9.045,41.4,.931)]:
            add(cut,dst,envelope(full[N(src):N(src)+N(dur)].copy(),.008,.063))
        quick.append(cut)
        print(code,grid[-1]['stats'],flush=True)
    for tag,a in [('PREVIEW_ABCD',quick),('DRUM_ABCD',drums),('MOVE_ABCD',travel)]:
        first.export(review,tag,np.concatenate(a))
    report=dict(batch=BATCH,seed=SEED,source_batch=first.BATCH,model=None,method='Offline skin-driven mixing of recorded metal Foley and existing project takes',
          geometry='armor_motion.json',curves='armor_motion.npz',profile_fields='rate, weight, scrape, rim, joint, modal frequencies',
          profiles=MIX,sources=f.SOURCES,edits=DETAILS,layer_fields=old['layer_fields'],groups=NAMES,rate=RATE,format='mono PCM24',
          timings=old['game_seconds'],loops=first.LOOPS,scenes=first.SCENES,
          scripts={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),HERE/'armor_contact_r2.py',Path(first.__file__),Path(f.__file__)]},
          note='Component files are solo audition prints only. Main candidate stems already include drag and articulated plate sounds. Original world bell retained only in previews.')
    for path,obj in [(out/'provenance.json',report),(out/'manifest.json',f.METRICS),(review/'metrics.json',[g['stats'] for g in grid])]:
        path.write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding='utf-8')
    template=(HERE/'belltail_armor_r2.html').read_text(encoding='utf-8')
    payload=dict(scenes=first.SCENES,sets=grid,labels=first.LABELS,batch=BATCH)
    (review/'index.html').write_text(template.replace('/*DATA*/',json.dumps(payload,ensure_ascii=False)),encoding='utf-8')
    print('main stems:',len(DETAILS),'comparisons:',[r for r in f.METRICS if r['file'] in ('MOVE_ABCD.wav','COMPARE_D.wav')])
    print(out,review)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--data-root',type=Path,required=True)
    generate(cli.parse_args().data_root.resolve())
