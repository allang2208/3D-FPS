"""LanternHusk R1 auditions only. Uses the original CandleHusk R1 editing helpers and selected stems."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'CandleHusk'))
import compose_candlehusk_r1 as bank
from compose_candlehusk_r1 import Part, RATE, N, db, match, add, envelope, tone, write

BATCH = 'Audition_R1_20261229'
NAMES = ['冷铁巡灯', '灯中残息', '碎晶灯罩', '锈链绞刃']
CHAPTERS = [('Idle','待机',0.), ('Walk','巡逻',3.75), ('Alert','警觉',6.35), ('Chase','追击',7.80),
            ('Axe','左斧挥空',9.35), ('Hook','右钩挥空',11.05), ('AxeHit','左斧命中',12.50),
            ('HookHit','右钩命中',14.20), ('Orb','冷蓝法球',15.65), ('Hurt','受击',18.20), ('Death','倒地熄灯',20.30)]
DURATION = 24.
AXE, HOOK, CAST = .55, .375, .74
LABELS = {'Idle':'待机循环','Rattle':'提环摆动','Alert':'警觉','Axe':'左斧重劈','Hook':'右钩横切',
          'Cast':'法球蓄力与发射','Hurt1':'受击一','Hurt2':'受击二','Death':'躯体倒下','Cage':'灯笼碰地'}
STEPS = ['Step'+str(i) for i in range(1,5)] + ['Run'+str(i) for i in range(1,5)]
COMMON = STEPS + ['Touch','HeavyTouch','OrbFlight','OrbBreak']
EDITS = {}
SHARED = {}
ROOT = 'ArtProduction/SourceAssets/Monsters'


def prepare(base):
    bank.libraries(base)
    monsters = base / ROOT
    extra = monsters / 'ObeliskCourtLords/Loadbearer/Impact_V42_20261222/Raw'
    for key in ['S_BriarHood_Slice','S_Shield_ParryTrigger_01','S_M09_Resonance_V09',
                'S_RuneSword_Parry','S_CrystalResearcher_ResonancePulse','S_TJ_Stage3_VacuumInhale']:
        path = extra / (key + '.wav')
        bank.FILES[key] = (path, path.relative_to(base).as_posix(),
                           {'license':'Existing FPSGAME sound design material. In-project audition only.'})
    folder = monsters / 'CandleHusk/Audio/AudioR1_20261229'
    receipt = json.loads((folder/'provenance.json').read_text(encoding='utf-8'))
    for entry in receipt['assets']:
        key = entry['role']
        if key not in COMMON:
            continue
        wav = folder / 'FinalMasters' / entry['master']
        bank.FILES['CH_'+key] = (wav, wav.relative_to(base).as_posix(),
               {'license':'Approved in-project CandleHusk R1 mix. Original rights retained.',
                'candidate':entry['source'], 'provenance':(folder/'provenance.json').relative_to(base).as_posix()})
        SHARED[key] = bank.read('CH_'+key,0,2)


def hinge(p, at, gain, i=0):
    """Finial lags the accelerating lantern cage. No body-contact layer."""
    layer, s = p.layer, p.style
    clink = [53.74, 104.01, 71.82, 66.62][i%4]
    shackle = [12.16, .67, 4.19, 13.82][i%4]
    link = [7.01, 31.88, 3.44, 27.44][i%4]
    if s == 0:
        layer('metal_clanks_rs', at, gain, .81, shackle-.016, .24, 130, 8500)
        layer('Armor_Plate_Movement_01', at+.039, gain-4, .9, .47, .32, 190, 6100)
        layer('armor_chinks', at+.091, gain-8, 1.12, clink-.021, .17, 590, 10400)
    elif s == 1:
        layer('lightmetal_armor', at, gain-3, .70, [12.46,21.40,.99,7.13][i%4], .26, 340, 5500, .012, .10)
        layer('S_BriarHood_Breath', at+.024, gain-5, 1.06, .73, .39, 400, 7800, .075, .12, True)
    elif s == 2:
        layer('Impact_Glass_2', at, gain-4, 1.2, 0, .109, 800, 12500)
        layer('armor_chinks', at+.033, gain-1, 1.12, clink-.018, .157, 330, 12500)
        layer('Impact_Glass_1', at+.056, gain-8, .74, 0, .07, ring=(532, .48))
    else:
        layer('chainmail_metal', at, gain, .71, link-.033, .26, 240, 9800)
        layer('metal_scrape_clt', at+.078, gain-5, .63, 1.71, .20, 205, 6600, .021, .1)
        layer('metal_clanks_rs', at+.136, gain-5, .57, shackle-.013, .158, 94, 4900)


def spirit(p, at, dur, gain, i):
    """Identity response to the cage moving. Each set has its own resonating material."""
    layer, s = p.layer, p.style
    if s == 0:
        layer('Armor_Plate_Movement_01', at, gain, .61, .405, .58, 90, 5100, .04, .21, stretch=dur*.76)
        layer('metal_scrape_clt', at+.036, gain-5, .68, 7.31, .6, 150, 4400, .06, .16, bool(i%2), stretch=dur*.7)
        layer('Impact_Metal_1', at+.12, gain-6, .73, 0, .084, ring=(152, dur*.72))
    elif s == 1:
        layer('S_BriarHood_Breath', at, gain, .88, [.1, .36, .57, .29][i%4], 1.43, 160, 8200,
              .06, .22, i in (0,1), stretch=dur)
        layer('Wind_Howling_Storm_01', at+.052, gain-4, .68, 18.34, 1.54, 135, 2110, .18, .34, stretch=dur*.87)
        layer('S_M09_Resonance_V09', at+.025, gain-8, .86, 2.13, 1.1, 90, 920, .12, .24, stretch=dur*.95)
    elif s == 2:
        layer('S_CrystalResearcher_ResonancePulse', at, gain-5, 1.2, .073, .38, 220, 10300,
              .05, .18, i in (0,1), stretch=dur*.72)
        layer('Impact_Glass_1', at+.045, gain-3, .82, 0, .07, ring=(409, dur*.88))
        layer('armor_chinks', at+.174, gain-7, 1.14, 123.11, .33, 510, 13500, .011, .14)
        layer('S_TJ_EternalCore_Hum', at, gain-6, 1., .12, 1.2, 160, 1400, .075, .22, stretch=dur)
    else:
        layer('metal_scrape_clt', at, gain, .49, [1.47,9.36,7.42,4.76][i%4], .77, 91, 4900, .046, .2,
              i==1, stretch=dur*.91)
        layer('chainmail_metal', at+.065, gain-5, .64, 31.59, .65, 160, 6100, .02, .13, stretch=dur*.68)
        layer('S_Bow_Draw', at+.055, gain-6, .56, .61, .65, 110, 2400, .06, .22, stretch=dur*.92)


def weapons(s, store):
    p = Part(1.55, s)
    lay = p.layer
    # Weight shift, raised axe, acceleration, fast cut, deceleration and the delayed cage movement.
    lay('S_Bow_Draw', .011, -8, .91, .32, .46, 225, 4800, .028, .12)
    hinge(p, .083, -10, 2)
    speed = [.87, .77, .97, .70][s]
    lay('Sword_Swing_Overhead_01', AXE-.22/speed, -1, speed, 0., .66, 67, 9800, .036, .17)
    lay('Sword_Swing_Heavy_01', AXE-.24/(speed*1.12), -3.8, speed*1.12, 0., .55, 46, 4500, .055, .16)
    if s == 0:
        lay('Armor_Plate_Movement_01', .389, -4, .86, .41, .42, 140, 8100)
        lay('Impact_Metal_0', .576, -10, .85, 0, .05, ring=(186,.32))
    elif s == 1:
        lay('S_TJ_Stage3_VacuumInhale', .078, -4, 1., .07, .73, 95, 5400, .056, .03, stretch=.483)
        lay('S_BriarHood_Breath', .524, -5, .98, .31, .59, 230, 10500, .023, .24)
    elif s == 2:
        lay('S_Shield_ParryTrigger_01', .49, -7, 1.01, 0., .23, 680, 9300, .014, .122)
        lay('Impact_Glass_1', .505, -9, 1., 0, .086, ring=(322,.69))
    else:
        lay('chainmail_metal', .172, -4, .8, 27.24, .31, 155, 5900, .022, .094, True)
        lay('metal_scrape_clt', .395, -2, .7, 9.68, .292, 156, 7100, .041, .136)
        lay('Sword_Swing', .475, -5, .69, 0., .15, 620, 10200)
    hinge(p, .72, -7, 1)
    lay('lightmetal_armor', 1.014, -13, .82, 7.12, .31, 265, 6700, .025, .112)
    store('Axe', p, -17.1)

    p = Part(1.25, s)
    lay = p.layer
    lay('lightmetal_armor', .005, -9, 1., 1., .24, 190, 10400)
    speed = [1.03, .98, 1.18, .91][s]
    lay('Sword_Swing_Medium_01', HOOK-.08/speed, -1, speed, 0., .27, 80, 12800, .011, .09)
    lay('S_Shield_Whoosh_01', HOOK-.135, -5, .91, 0., .27, 155, 5200, .009, .078)
    lay('S_BriarHood_Slice', HOOK-.057, [-5,-7,-4,-4][s], 1.16, 0., .157, 430, 14600)
    if s == 0:
        lay('metal_clanks_rs', .413, -7, 1.04, 12.123, .19, 430, 9300)
    elif s == 1:
        lay('S_BriarHood_Breath', .149, -3, 1.48, .49, .75, 700, 12800, .06, .127, True)
        lay('S_M27_CloakExit', .363, -8, 1.38, 0, .31, 450, 11300)
    elif s == 2:
        lay('Impact_Glass_2', .324, -6, 1.1, 0., .08, ring=(580, .41))
        lay('S_RuneSword_Parry', .338, -8, 1.13, 0., .27, 1000, 14800)
    else:
        lay('metal_scrape_clt', .21, -3, 1.08, 2.235, .33, 340, 10200, .026, .12)
        lay('chainmail_metal', .386, -6, 1.14, 3.412, .26, 610, 8600)
    hinge(p, .518, -9, 3)
    lay('S_Bow_Draw', .684, -12, .95, .85, .43, 230, 6100, .021, .123, True)
    store('Hook', p, -17.1)

def create(s):
    stems = {}
    def store(key, p, level, loop=False):
        stems[key] = p.mix(level, .095, loop)
        EDITS['ABCD'[s]+'_'+key] = dict(layers=p.edits,loop=loop,active_target=level)

    # Two staggered 3.6s idle cycles. Fold only once to avoid a pulsing seam.
    p = Part(7.85, s)
    p.layer('Wind_Howling_Storm_01', 0., -7, [.48,.71,.9,.54][s], 11., 12., 93, 1330)
    p.layer('S_StarMarrow_FlameLoop', 0., -7, [.81,.89,.95,.76][s], 0, 7.97, 510, 11700)
    spirit(p, .87, [1.42,2.19,1.62,1.48][s], -1, 0)
    hinge(p, 1.45, -6, 1)
    hinge(p, 2.98, -11, 3)
    spirit(p, 4.24, [1.72,1.9,1.41,1.83][s], -3, 3)
    hinge(p, 5.12, -9, 2)
    store('Idle',p,-23.1,True)
    p = Part(.8, s)
    hinge(p, .0, 0, 0)
    store('Rattle',p,-21.3)
    p = Part(1.42,s)
    spirit(p, .01, 1.04, -1, 1)
    p.layer('S_TJ_Stage3_VacuumInhale', 0., -7, 1., .155, .633, 75, 3610, .088, .054, stretch=.335)
    hinge(p, .294, -4, 3)
    p.layer('Impact_Metal_0', .321, [-5,-9,-7,-6][s], .92, 0, .075, ring=([168,285,479,114][s], .79))
    store('Alert',p,-17.65)
    weapons(s,store)
    p = Part(1.50, s)
    spirit(p, .01, .72, -7, 1)
    p.layer('S_TJ_EternalCore_Hum', .004, -7, 1., .92, .82, 80, 1660, .10, .06, stretch=.746)
    p.layer('S_CrystalResearcher_ResonancePulse', .052, -4, 1., .08, .715, 120, 9000, .044, .025, True, stretch=.705)
    p.layer('S_TJ_Stage3_VacuumInhale', .092, -6, 1., .163, .65, 91, 6800, .08, .033, stretch=.679)
    p.layer('Sword_Swing_Medium_01', CAST-.08, -3, 1., 0., .276, 88, 6700)
    p.layer('S_M27_CloakExit', CAST, 0, [.93,1.11,1.26,.8][s], 0., .368, 81, 13000)
    p.layer('Impact_Glass_1', CAST, -5, .95, 0., .076, ring=([198,340,494,168][s],.58))
    hinge(p,.876,-10,1)
    store('Cast',p,-17.4)

    for i in range(2):
        p=Part(.95,s)
        p.layer('Impact_Metal_'+str(i), .002, 0., [.87,.71,1.06,.63][s]+i*.096, 0., .26, 91, 11200)
        p.layer('Impact_Dirt_1', 0., -5, .77, 0., .111, 67, 3900)
        hinge(p,.046,-4,i+1)
        if s==1:
            p.layer('S_BriarHood_Breath',.028,-4,1.21,.42+i*.3,.77,160,7100,.035,.18)
        elif s==2:
            p.layer('Impact_Glass_1',.028,-6,1.13,0.,.105,ring=(590-i*21,.63))
        else:
            p.layer('Armor_Plate_Movement_01',.032,-6,.69+.12*i,.458,.425,140,5250)
        store('Hurt'+str(i+1),p,-17.4)

    # Collapse and cage impact remain independent so physics can own the second onset.
    p=Part(2.23,s)
    hinge(p,.014,-3,1)
    spirit(p, .069, [1.2,1.88,1.45,1.38][s], -1, 2)
    p.layer('S_Shield_Whoosh_01', .422, -7, .54, 0, .28, 165, 6820)
    p.layer('S_Bellow_BodyFall', .598, 0., .84, 0, .54, 44, 1780)
    p.layer('armor_juryduty', .502, -7, .79, 19.56, .89, 186, 6200,.045,.247)
    p.layer('S_StarMarrow_FlameLoop', .755, -6, .78, 2.52, 1.03, 280, 10800, .051, .39)
    store('Death',p,-18.1)
    p=Part(1.55,s)
    p.layer('Impact_Stone_1', .0, 0., .79, 0., .17, 84, 5500)
    p.layer('ForgeHammerImpact', .001, -4, [.75,.95,1.29,.66][s], .15, .44, 148, 9900)
    hinge(p, .036, -4, 0)
    if s==0:
        p.layer('metal_clanks_rs', .143, -5, .77, 4.16, .29, 140, 8000)
        p.layer('Impact_Metal_1', .22, -8, .69, 0, .13, ring=(178,.67))
    elif s==1:
        p.layer('S_BriarHood_Breath', .063, -4, 1., .258, 1.29, 311, 11600, .021, .47)
        p.layer('S_TJ_EternalCore_Hum', .106, -7, .81, .914, .93, 115, 1670, .028, .42)
    elif s==2:
        for j,t in enumerate([.006,.086,.124,.218,.334,.518]):
            p.layer('Impact_Glass_'+str(1+j%2), t, -2-j*2.4, .83+j*.121, 0, .21, 350, 13700)
        p.layer('Impact_Glass_2', .012, -7, 1., 0., .079, ring=(465,1.24))
    else:
        p.layer('metal_scrape_clt', .104, -5, .78, 1.42, .84, 138, 7700, .032, .23)
        p.layer('chainmail_metal', .26, -7, .91, 6.79, .51, 440, 8900)
    store('Cage',p,-17.7)
    return stems


def arrange(stems):
    x=np.zeros(N(DURATION))
    def put(t,key,level=0.,length=None):
        y=stems[key] if key in stems else SHARED[key]
        if length:
            y=envelope(np.resize(y,N(length)),.017,.082)
        add(x,t,y,db(level))
    put(0,'Idle',0,3.7)
    for i,t in enumerate([.15,.733,1.4,1.983]):
        put(3.75+t,'Step'+str(i+1),-1.)
    put(4.71,'Rattle',-4.4)
    put(6.35,'Alert')
    for i,frame in enumerate([17,36,51,66]):
        put(7.80+frame/60,'Run'+str(i+1),-1.)
    put(8.178,'Rattle',-5.1)
    for key,t in [('Axe',9.35),('Hook',11.05),('Axe',12.50),('Hook',14.20)]:
        put(t,key)
    put(12.50+.617,'HeavyTouch',-.7)
    put(14.20+.412,'Touch',-.7)
    put(15.65,'Cast')
    put(15.65+CAST,'OrbFlight',-2,.68)
    put(15.65+CAST+.68,'OrbBreak',-.85)
    put(18.20,'Hurt1',-.7)
    put(19.22,'Hurt2',-.7)
    put(20.30,'Death')
    put(20.30+1.735,'Cage',-1.3)
    # Short stone-wall early reflections only on reels. Standalone stems stay dry.
    h=np.zeros(N(.18))
    for t,g in [(.014,.091),(.031,-.061),(.046,.043),(.08,-.031),(.121,.016)]:
        h[N(t)]=g
    x+=signal.fftconvolve(tone(x,190,6700),h)[:len(x)]
    return match(1.7*np.tanh(x/1.7),-18.3)


def generate(base):
    prepare(base)
    prod=base/ROOT/'LanternHusk/Audio'/BATCH
    review=base/'ArtReviews/LanternHusk/Audio'/BATCH
    prod.mkdir(parents=True,exist_ok=True)
    review.mkdir(parents=True,exist_ok=True)
    quick,grid=[],[]
    for s,code in enumerate('ABCD'):
        stems=create(s)
        for key,y in stems.items():
            write(prod/'Candidates'/code/f'{code}_{key}.wav',y)
        tape=arrange(stems)
        write(review/f'PREVIEW_{code}.wav',tape)
        grid.append(dict(code=code,name=NAMES[s],stats=bank.METRICS[-1],
                         peaks=[int(np.abs(z).max()*1000) for z in np.array_split(tape,540)]))
        # Exactly eight seconds per group. Omit the identical shared steps and orb explosion.
        part=np.zeros(N(8.))
        for at,begin,dur in [(0,.82,1.58),(1.70,6.35,1.19),(3.,9.35,1.41),(4.53,11.05,1.12),(5.81,21.04,1.94)]:
            add(part,at,envelope(tape[N(begin):N(begin+dur)].copy(),.004,.084))
        quick.append(part)
    write(review/'PREVIEW_ABCD.wav',np.concatenate(quick))
    report=dict(batch=BATCH,model=None,seed=None,method='Deterministic recording edits and excitation filters',
                sources=bank.SOURCES,edits=EDITS,shared=COMMON,groups=NAMES,scenes=CHAPTERS,
                rate=RATE,format='mono PCM24',loop='Idle 7.2 s equal power overlap 0.65 s',
                layer_fields='key,at,level,rate,start,dur,lo,hi,attack,tail,reverse,ring,stretch',
                timings=dict(axe=AXE,hook=HOOK,orb=CAST,previewOnly=dict(heavyTouch=.617,touch=.412,flight=.68,cage=1.735)),
                scripts={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),Path(bank.__file__)]})
    for path,info in [(prod/'provenance.json',report),(prod/'manifest.json',bank.METRICS),(review/'metrics.json',[g['stats'] for g in grid])]:
        path.write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
    html=(HERE/'lanternhusk_audition.html').read_text(encoding='utf-8')
    payload=dict(scenes=CHAPTERS,sets=grid,labels=LABELS,batch=BATCH,common=COMMON)
    (review/'index.html').write_text(html.replace('/*DATA*/',json.dumps(payload,ensure_ascii=False)),encoding='utf-8')
    print(json.dumps([g['stats'] for g in grid]+[bank.METRICS[-1]]))
    print(prod,review)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--data-root',type=Path,required=True)
    generate(cli.parse_args().data_root.resolve())
