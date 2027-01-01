"""Read-only, in-memory collision probes. Invoke through Invoke-UEPython.ps1 -NullRHI."""
from pathlib import Path
import json, math, re, sys
import unreal as ue

root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__,writes=False)
folder=root/'Work/SulfurOperationsCloseout_20261230'
folder.mkdir(parents=True, exist_ok=True)
data={}
source=root/'Source/FPSGAME/WorldGeneration'
def array(filename,name):
    s=(source/filename).read_text(encoding='utf8').split(name+'[] = {')[1].split('};')[0]
    return [tuple(map(float,e)) for e in re.findall(r'\{\s*([-\d.]+),\s*([-\d.]+)\s*\}',s)]
def vec(p):
    return [round(v,2) for v in (p.x,p.y,p.z)]
def actors():
    return (ue.get_editor_subsystem(ue.EditorActorSubsystem) or ue.new_object(ue.EditorActorSubsystem)).get_all_level_actors()
def report(h):
    if not h or not h.to_tuple()[0]:return None
    v=h.to_tuple()
    comp=next((e for e in v if isinstance(e,ue.PrimitiveComponent)),None)
    mesh=getattr(comp,'static_mesh',None)
    return dict(mesh=mesh.get_name() if mesh else str(comp),actor=comp.get_owner().get_actor_label() if comp else '',distance=round(float(v[2]),1))
def trace(w,a,b,r,h):
    return report(ue.SystemLibrary.capsule_trace_single(w,a,b,r,h,ue.TraceTypeQuery.TRACE_TYPE_QUERY1,False,[],ue.DrawDebugTrace.NONE,True))
def rot(p,angle):
    c=math.cos(math.radians(angle));s=math.sin(math.radians(angle))
    return p[0]*c-p[1]*s,p[0]*s+p[1]*c
def add(a,b):return tuple(i+j for i,j in zip(a,b))
def world_v(xy,z=97.):return ue.Vector(float(xy[0]),float(xy[1]),z)

w=ue.EditorLoadingAndSavingUtils.load_map('/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage')
inn=next(a for a in actors() if 'VillageTavern.Site' in map(str,a.tags))
tf=inn.get_actor_transform()
yaw=tf.rotation.rotator().yaw
data['inn']=[*vec(tf.translation),yaw]
for part in inn.get_components_by_class(ue.StaticMeshComponent):
    if 'VillageTavern.Ruined' in map(str,part.component_tags):
        part.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
points=[array(n+'SupplyRoute.h','VillageStreetLocalCm') for n in ('LumberMill','Quarry','IronMine')]
points.append(points[2][:11]+array('SulfurMineRoute.h','ApproachCm'))
names=['Wood','Stone','Iron','Steam','Herbs','Hunter','Sulfur']
data['walk']={}
for key,(i,side) in zip(names,[(0,-1),(1,-1),(2,-1),(2,1),(0,1),(0,0),(3,-1)]):
    start=add(points[i][-2], rot((128,134*side) if side else (-268,28),90 if i==3 else 84))
    path=[start]
    for pt in array('ConvoyTavern.cpp',key):
        if pt[1]>-580:break
        path.append(add((tf.translation.x,tf.translation.y),rot(pt,yaw)))
    hits=[]
    for j,(a,b) in enumerate(zip(path,path[1:])):
        result=trace(w,world_v(a,107.),world_v(b,107.),30.,75.)
        if result:hits.append([j,result])
    data['walk'][key]=dict(segments=len(path)-1,hits=hits)

data['berths']={}
for path in points:
    pivot=path[-2]
    angle=math.degrees(math.atan2(path[-1][1]-pivot[1],path[-1][0]-pivot[0]))
    hits=[]
    for lo,hi,r in [(-173,122,74),(182,406,54)]:
        a=world_v(add(pivot,rot((lo,0),angle)),116.)
        b=world_v(add(pivot,rot((hi,0),angle)),116.)
        t=trace(w,a,b,float(r),80.)
        if t:hits.append(t)
    data['berths'][str(pivot)]=hits
del inn,tf,part
w=ue.EditorLoadingAndSavingUtils.load_map('/Game/GameMaps/L_ForestPathVillage')
mine=next(a for a in actors() if 'SulfurMine.Compound' in map(str,a.tags))
data['origin']=vec(mine.get_actor_location())
data['removed_display']=[]
data['veins']=[]
for comp in mine.get_components_by_class(ue.StaticMeshComponent):
    tags=set(map(str,comp.component_tags))
    sm=comp.static_mesh
    loc=comp.get_world_location()
    near=math.hypot(loc.x+33080,loc.y-23260)<175.
    if 'SulfurMine.Ruin' in tags or ('SulfurMine.Restored' in tags and near):
        comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        if 'SulfurMine.Restored' in tags and sm:data['removed_display'].append(sm.get_name())
    elif 'SulfurMine.Restored' in tags and 'SulfurMine.Solid' in tags:
        comp.set_collision_profile_name('BlockAll')
        comp.set_collision_enabled(ue.CollisionEnabled.QUERY_AND_PHYSICS)
    if sm and sm.get_name()=='SM_SM_SulfurOreVein_V2':
        data['veins'].append(dict(xyz=vec(loc),collision=str(comp.get_collision_enabled())))
data['yard']={}
for k,p,q,r in [('load',(-1940,1080),(-2116,782),30.),('board',(-2116,782),(-2116,1028),30.),('gate',(-2250,700),(-2250,2080),85.)]:
    a,b=[ue.Vector(x-30700.,y+22700.,-90.) for x,y in [p,q]]
    data['yard'][k]=trace(w,a,b,r,90.)
(folder/'Collision.json').write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
data['chassis']={}
for k,path in [('stone','Quarry/Transport/SM_QRY_StoneWagon_Chassis'),('wood','LumberMill/Transport/SM_LM_TimberWagon_Chassis')]:
    sm=ue.load_asset('/Game/ForestPathStudy/VillageRegion/'+path)
    boxes=sm.get_editor_property('body_setup').get_editor_property('agg_geom').get_editor_property('box_elems')
    data['chassis'][k]=dict(nanite=bool(sm.get_editor_property('nanite_settings').enabled),boxes=[dict(center=vec(b.get_editor_property('center')),size=[b.get_editor_property(axis) for axis in ('x','y','z')]) for b in boxes])
(folder/'Cold.json').write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
ue.log('SC_COLD survey complete')
