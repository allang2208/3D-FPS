"""Non-rendering, offline geometry & schedule analysis for the four tavern convoys.
Reads authored XY and collision manifests, does not open or modify game levels.
Run from the engineering project. Requires Python, numpy and shapely.
"""
from pathlib import Path
import json
root=Path(__file__).resolve().parents[3]
src=root/'Source/FPSGAME'
work=root/'Work/MineHarvest3Days_20261230'
work.mkdir(exist_ok=True,parents=True)
import re,math,numpy as np
from shapely.geometry import Point,Polygon,LineString,box
from shapely.ops import unary_union
from shapely.affinity import rotate,translate
def pts(file,array):
    s=(src/'WorldGeneration'/file).read_text(encoding='utf8').split(array+'[] = {')[1].split('};')[0]
    return [tuple(map(float,x)) for x in re.findall(r'\{\s*([-\d.]+),\s*([-\d.]+)\s*\}', s)]
st=[pts(f+'SupplyRoute.h','VillageStreetLocalCm') for f in ['LumberMill','Quarry','IronMine']]
sulf=st[2][:11]+pts('SulfurMineRoute.h','ApproachCm')
obs={name:Point(x,y).buffer(r) for name,x,y,r in [('SW lamp',-1815,1215,22),('west pallet',-1920,1620,58),('case',-1785,1595,46),('barrow',-1820,1735,44),('cask',-1880,1495,30),('oak',-2120,960,76),('birch',-1820,610,48)]}
obs['hitch']=box(-1970,2040,-1245,2310)
obs['porch']=box(-1420,2260,-1020,2560)
obs['trail']=LineString([(-2405,1485),(-2295,1615),(-2155,1730),(-2028,1816),(-1940,1918)]).buffer(97)
obs['hall center']=LineString([(-1075,200),(-1205,615),(-1335,1165),(-1320,1615),(-1264,1995),(-1222,2537)])
def pose(route,s,sign,prev=None,alpha=1.):
 def sample(offset):
  return np.asarray(route.interpolate(max(0,s+offset*sign)).coords[0])
 a,b,c=sample(-105),sample(105),sample(323)
 def yaw(v):return math.degrees(math.atan2(v[1],v[0]))
 rot=yaw(b-a)
 steer=np.clip((yaw(c-b)-rot+180)%360-180,-30,30)
 if prev is not None: steer=prev+(steer-prev)*alpha
 def rect(verts,theta,base):
  u=math.radians(theta)
  return Polygon(np.array(verts)@np.array([[math.cos(u),math.sin(u)],[-math.sin(u),math.cos(u)]])+base)
 hull=unary_union([rect([(-215,-92),(-215,92),(183,92),(183,-92)],rot,(a+b)/2),rect([(0,-60),(0,60),(365,60),(365,-60)],rot+steer,b)])
 return hull if prev is None else (hull,steer)
def sweep(p,direction):
 r=LineString(p)
 return unary_union([pose(r,s,direction) for s in np.arange(r.length-360,r.length-2200,-4)])
roads=[LineString(p) for p in st+[sulf]]
bays=[pose(r,r.length-360,1) for r in roads]

def basis(d):
 r=math.radians(d)
 return np.array([[math.cos(r),-math.sin(r)],[math.sin(r),math.cos(r)]])
tf=lambda x,y: np.array([-1178.02,2961.28])+basis(-6)@np.array([x,y])
local=lambda pt: basis(6)@(np.array(pt)-[-1178.02,2961.28])
mi=[(-920,1672),(-650,1642),(-385,1605),(-1570,1390)]
def stage(i,side):
 return np.array(mi[i])+basis(90 if i==3 else 84)@np.array([128,134*side] if side else [-268,28])
props=[Point(a,b).buffer(r) for a,b,r in [(-525,2240,56),(-345,2220,56),(-185,2025,46),(-108,2110,32),(-270,1215,22)]]+[obs['hitch'],obs['case'],obs['SW lamp']]

starts=[stage(i,side) for (i,side) in [(0,-1),(1,-1),(2,-1),(2,1),(0,1),(0,0),(3,-1)]]

# Read the paths used by C++ (inputs in tavern coordinates, transformed to village XY).
staff=['Wood','Stone','Iron','Steam','Herbs','Hunter','Sulfur']
paths={k:pts('ConvoyTavern.cpp',k) for k in staff}
old=[[tf(215,-660)],[tf(495,-650)],[tf(745,-635)],[tf(785,-635)],[tf(475,-650)],
     [tf(475,-1420),tf(475,-650)],[(-1280,1750),(-1170,2020)]]
overview={}
pedestrians=[]
for i,(key,wps) in enumerate(paths.items()):
 start=starts[i]
 l=LineString([start]+[tf(*w) for w in wps])
 before=LineString([start]+old[i]+[tf(0,-585)])
 pedestrians.append(l)
 seatxy=Point(tf(*wps[-1]))
 measures=dict(before_min_cm=min(before.distance(p) for p in props+bays),
     after_min_cm=min(l.distance(p) for p in props+bays),
     after_other_seated_centers_cm=min(l.distance(Point(tf(*v[-1]))) for k,v in paths.items() if k!=key),
     seat_separation_cm=min(seatxy.distance(Point(tf(*v[-1]))) for k,v in paths.items() if k!=key),
     outbound_walk_m=l.length/100.)
 overview[key]={k:round(v,2) for k,v in measures.items()}
print('pedestrians',overview)
sweeps={}
for i,p in enumerate(st+[sulf]):
 for sign in [1,-1]:
  shape=sweep(p,sign)
  others=[b for j,b in enumerate(bays) if j!=i]
  sweeps[str((i,sign))]=dict(min_other_parked_cm=round(min(shape.distance(b) for b in others),2),
     min_front_props_cm=round(min(shape.distance(ob) for ob in props if ob!=obs["hitch"]),2))
print('sweeps',sweeps)
def gaps(shape):
 return {k:round(v.distance(shape),1) for k,v in obs.items()}
east_clear={};west_clear={}
for sign in [1,-1]:
 east_clear[sign]=[round(sweep(p,sign).distance(bays[-1]),1) for p in st]
 west_clear[sign]=gaps(sweep(sulf,sign))
ext=pts('SulfurMineRoute.h','SpurCm')+[v for v in pts('QuarrySupplyRoute.h','ExteriorKnotsCm') if v[0]>=-32901]
# Read the shipped dispatch, return and speed settings instead of maintaining a second timetable.
wg=src/'WorldGeneration'
cfg=(wg/'OutpostConvoyHours.h').read_text(encoding='utf8')
rates=(wg/'VillageOutpostUpgrades.h').read_text(encoding='utf8')
def number(field):
 s=re.search(r'constexpr (?:int|float) '+field+r'\s*=\s*([^;]+);',cfg)[1].replace('f','')
 if field=='TimberMinute':
  h,m=re.fullmatch(r'(\d+) \* 60 \+ (\d+)',s).groups()
  return int(h)*60+int(m)
 m=re.fullmatch(r'([\d.]+)(?: \+ ([\d.]+)/60\.)?',s)
 return float(m[1])+float(m[2] or '0')/60
def minutes(field):
 return round(60*number(field),3)
def departure(name):
 text=(wg/(name+'OperationsSubsystem.h')).read_text(encoding='utf8')
 return round(float(re.search(r'DispatchHour = ([\d.]+)f;',text)[1])*60,3)
def speeds(name,load):
 table=rates.split('float '+name+load+'SpeedCmPerSec(',1)[1].split('Table[3] = {',1)[1].split('}',1)[0]
 return [number(x.split('::')[1]) if '::' in x else float(x.strip().removesuffix('f')) for x in table.split(',')]
baseline=number('StandardLoaded')
empty_base=number('StandardEmpty')
assert baseline==speeds('Quarry','Loaded')[0]==speeds('Lumber','Loaded')[0]
assert empty_base==speeds('Quarry','Empty')[0]==speeds('Lumber','Empty')[0]
cases=[
 ('Quarry',roads[1],departure('Quarry'),speeds('Quarry','Loaded'),minutes('QuarryReturn'),speeds('Quarry','Empty')),
 ('Sulfur',roads[3],minutes('SulfurDispatch'),[baseline],minutes('SulfurReturn'),[empty_base]),
 ('IronMine',roads[2],departure('IronMine'),speeds('IronMine','Loaded'),minutes('IronReturn'),speeds('IronMine','Empty')),
 ('LumberMill',roads[0],number('TimberMinute'),speeds('Lumber','Loaded'),minutes('TimberReturn'),speeds('Lumber','Empty'))]
schedules=[]
for name,road,departure,ranks,home,empty in cases:
 route=LineString(ext if name=='Sulfur' else pts(name+'SupplyRoute.h','ExteriorKnotsCm'))
 gate=route.length-(320 if name=='LumberMill' else 160)
 inn=gate+950+road.length-360
 schedules.append(dict(route=name,meters=round(inn/100,2),depart=departure,gate=[round(departure+gate/s/1.5,2) for s in ranks],arrival=[round(departure+inn/s/1.5,2) for s in ranks],morning=home,return_gate=[round(home+(inn-gate)/s/1.5,2) for s in empty],home=[round(home+inn/s/1.5,2) for s in empty]))
from itertools import product
def headway(kind,reverse=False):
 return round(min(min(np.diff([combo[3],combo[0],combo[2],combo[1]] if reverse else combo)) for combo in product(*(s[kind] for s in schedules))),2)
out=dict(bays_cm=[p[-2] for p in st+[sulf]],equipment='chassis [-215,138] x +/-92 cm, horse from axle 105 to +365 cm x +/-60 cm, 30 degree steer. sample every 4 cm. Static 2D estimates from authored coordinates only.',parked_cm=gaps(bays[-1]),west_to_bay1_cm=round(bays[-1].distance(bays[0]),1),east_sweep_to_west_cm=east_clear,west_sweep_to_props_cm=west_clear,timing='simulated minutes after midnight, 2160 real seconds/day, no delays',timetable=schedules,east_gate_min_interval=headway('gate'),arrival_min_interval=headway('arrival'),morning_gate_min_interval=headway('return_gate',True))

out['pedestrian_paths']=overview
out['vehicle_sweeps']=sweeps
out['equipment']=out['equipment'].replace('[-215,138]','[-215,183]')
out['basis']='Computed 2D envelopes only. Actor and horse animations, terrain, triangle and Chaos contacts not sampled.'

# Max-speed steering lag at 15,30,60,120 Hz. Caps and interp come from ApplyRoutePose.
lag_min=[]
for i,r in enumerate(roads):
 for sign in (1,-1):
  for hz in (15,30,60,120):
   case=cases[[3,0,2,1][i]]
   speed=max(case[3] if sign>0 else case[5])
   step=speed/hz
   samples=np.arange(r.length-2400,r.length-360,step) if sign>0 else np.arange(r.length-360,r.length-2200,-step)
   shape=unary_union([b for j,b in enumerate(bays) if j!=i]+props)
   distances=[]
   steer=0.
   for s in samples:
    vehicle,steer=pose(r,s,sign,steer,min(1.,5.5/hz))
    distances.append(vehicle.distance(shape))
   lag_min.append(dict(cart=i,sign=sign,hz=hz,clearance=round(min(distances),1)))
out['steering']=lag_min
print('min_steer',min(lag_min,key=lambda t:t['clearance']))
# Same-cart crews traverse shared doorway, with the back-seat hunter taking a lead.
shared=[]
for direction,speeds in [(1,[138,138,138,148,138,142,155]),(-1,[145,145,145,152,148,148,155])]:
 for i,j in [(0,4),(0,5),(4,5),(2,3)]:
  a,b=pedestrians[i],pedestrians[j]
  if direction==-1:a,b=a.reverse(),b.reverse()
  delay_a=2.5 if direction==-1 and i in (0,4) else 0.
  delay_b=2.5 if direction==-1 and j in (0,4) else 0.
  ta=a.length/speeds[i]+delay_a
  tb=b.length/speeds[j]+delay_b
  times=np.arange(0,max(ta,tb) if direction==1 else min(ta,tb),.04)
  closest=min(a.interpolate(max(t-delay_a,0.)*speeds[i]).distance(b.interpolate(max(t-delay_b,0.)*speeds[j])) for t in times)
  shared.append([direction,staff[i],staff[j],round(closest,2)])
out['shared_walk_nominal_cm']=shared
print('shared_walk',shared)
# Include the amber hold interval before the gate. Check the single-tick overshoot
# against the horse nose with the largest permitted simulation interval.
out['gate_hold_margin_cm']=round(950.-470.-515.*.65,1)
out['combos']=math.prod(len(s['gate']) for s in schedules)
limits=[minutes(k+'LastRelease') for k in ['Quarry','Sulfur','Iron','Timber']]
out['latest_nominal_arrivals_minute']=[round(max(s['arrival'])+t-s['depart'],2) for s,t in zip(schedules,limits)]
out['last_release_adjacent_gap']={k:round(min(min(b[k])-max(a[k])-(lim-a['depart']) for a,b,lim in zip(schedules,schedules[1:],limits)),2)
 for k in ('gate','arrival')}
assert max(out['latest_nominal_arrivals_minute'])<1080
assert min(out['last_release_adjacent_gap'].values())>0
assert max(number('ReturnCutoff')*60+max(s['home'])-s['morning'] for s in schedules)<min(s['depart'] for s in schedules)
print('latest',out['latest_nominal_arrivals_minute'],out['last_release_adjacent_gap'])
print('time',out['combos'],out['east_gate_min_interval'],out['arrival_min_interval'],out['morning_gate_min_interval'])
(work/'CloseoutGeometry.json').write_text(json.dumps(out,indent=2),encoding='utf8')
assert min(v['after_min_cm'] for v in overview.values()) > 34.
assert min(v['after_other_seated_centers_cm'] for v in overview.values()) > 68.
assert min(v['clearance'] for v in lag_min)>0.
assert min(v[-1] for v in shared)>68.
assert max(max(s['arrival']) for s in schedules) < 18*60
assert min(s['morning'] for s in schedules) - 18 > 8*60
assert min(out['east_gate_min_interval'],out['arrival_min_interval'],out['morning_gate_min_interval'])>10.
