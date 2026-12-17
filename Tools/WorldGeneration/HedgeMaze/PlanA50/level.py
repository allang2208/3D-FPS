"""Replace the V42 top curtain layer on the existing fixed hedge runs only."""
from pathlib import Path
import unreal as u
import random,math
from collections import defaultdict
exec((Path(__file__).parent/'common.py').read_text(encoding='utf8'))
path='/Game/GameMaps/Design/L_HedgeMaze_Subject'
relative='Content/GameMaps/Design/L_HedgeMaze_Subject.umap'
live=root/relative
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if live.resolve().parent!=(root/'Content/GameMaps/Design').resolve() or not live.resolve().is_relative_to(root.resolve()):
    raise RuntimeError('Not a private level')
last=sha(live)
if last!=sha(batch/'Before'/relative):raise RuntimeError('Existing private edit')
world=u.EditorLoadingAndSavingUtils.load_map(path)
if not world or world.get_path_name().split('.')[0]!=path:raise RuntimeError(path)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
sub=u.get_engine_subsystem(u.SubobjectDataSubsystem)
handles=u.SubobjectDataBlueprintFunctionLibrary
def add(owner,cls):
    parent=sub.k2_gather_subobject_data_for_instance(owner)[0]
    handle,message=sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent,new_class=cls))
    obj=handles.get_associated_object(handles.get_data(handle))
    if not obj:raise RuntimeError(str(message))
    return obj
kit=json.loads((batch/'meshes.json').read_text())

# The fixed entry has cut and rotated walls. Reuse the solved top edge.
all_actors=actors.get_all_level_actors()
walls=next(a for a in all_actors if a.get_actor_label()=='HM46_FixedHedges')
owner=next(a for a in all_actors if a.get_actor_label()=='HM42_Canopy')
lines=defaultdict(list)
for c in walls.get_components_by_class(u.InstancedStaticMeshComponent):
    if not c.static_mesh:continue
    name=c.static_mesh.get_name()
    if not name.startswith('SM_HM_A49_Body'):continue
    w=112. if name.endswith(('6','7')) else 320.
    for i in range(c.get_instance_count()):
        t=c.get_instance_transform(i,True)
        p=t.translation;z=p.z+t.scale3d.z*960.
        if z<885.:continue
        yaw=round(t.rotation.rotator().yaw,2)%360
        a=math.radians(yaw);n=complex(math.cos(a),math.sin(a))
        local=complex(p.x,p.y)*n.conjugate()
        d=abs(t.scale3d.y)*w*.5
        lines[(yaw,round(local.real,1),round(z,1))].append((local.imag-d,local.imag+d))
if not lines:raise RuntimeError('No V49 hedge edge')
groups=defaultdict(list)
widths=[164,132,181,149,336,357,304,371,208,255,236,204,72,80,84,70]
drops=[493,382,538,429,179,213,159,232,315,362,294,334,136,169,192,125]
def dress(line,lo,hi):
    length=hi-lo
    if length<58:return
    yaw,plane,top=line
    a=math.radians(yaw);n=complex(math.cos(a),math.sin(a))
    r=random.Random('IvyFixed50'+str((line,round(lo,2))))
    prev={}
    def hang(g,t,sink,limit):
        if length<122:g=3
        elif length<190 and g!=3:g=0
        elif length<246 and g==1:g=2
        j=r.choice([g*4+k for k in range(4) if k+4*g!=prev.get(g)])
        w=min(length-4.,widths[j]*r.uniform(.85,1.12))
        h=min(limit,drops[j]*r.uniform(.76,1.13))
        if w<.6*widths[j] or h<.54*drops[j]:return
        prev[g]=j
        point=n*complex(plane+r.uniform(-2.6,1.2),lo+min(length-w*.5-2.,max(w*.5+2.,t)))
        groups[j].append(u.Transform(location=(point.real,point.imag,top-sink),rotation=u.Rotator(yaw=yaw),scale=(1.,w/widths[j],h/drops[j])))
    if length<155:
        hang(3,.5*length,r.uniform(9,44),207)
        return
    cursor=min(length*.5,r.uniform(59,142));lastlong=-4
    for i in range(math.ceil(length/185.)):
        if cursor>length-24:break
        hang(1 if r.random()<.62 else 2,cursor,r.uniform(5,25),294)
        sign=r.choice([-1,1])
        if i-lastlong>1 and r.random()<.77:
            hang(0,cursor+sign*r.uniform(29,96),r.uniform(12,62),435)
            lastlong=i
        else:hang(3,cursor+sign*r.uniform(40,110),r.uniform(54,175),221)
        if length>295. and r.random()<.38:
            hang(2,cursor-sign*r.uniform(40,137),r.uniform(99,195),280)
        cursor+=r.uniform(196,339)
for line,segments in sorted(lines.items()):
    runs=[]
    for a,b in sorted(segments):
        if runs and a<=runs[-1][1]+.5:runs[-1][1]=max(runs[-1][1],b)
        else:runs.append([a,b])
    for a,b in runs:dress(line,a,b)
if not groups:raise RuntimeError('No canopy groups')
owner.modify()
old=[]
for c in owner.get_components_by_class(u.InstancedStaticMeshComponent):
    if c.static_mesh and c.static_mesh.get_name().startswith('SM_HM_A42_Curtain'):
        old.append(c)
if not old:raise RuntimeError('Previous canopy is absent')
oldcount=sum(c.get_instance_count() for c in old)
for c in old:
    c.modify();c.clear_instances();c.set_editor_property('static_mesh',None)
for j,poses in sorted(groups.items()):
    c=old.pop() if old else add(owner,u.HierarchicalInstancedStaticMeshComponent)
    c.modify();c.set_mobility(u.ComponentMobility.STATIC)
    c.set_static_mesh(must(kit['ivy50_'+str(j)]))
    c.set_editor_property('override_materials',[])
    c.set_collision_profile_name('NoCollision')
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.set_cast_shadow(False)
    for k in ('can_ever_affect_navigation','generate_overlap_events','visible_in_ray_tracing','affect_distance_field_lighting','receives_decals'):
        c.set_editor_property(k,False)
    c.set_cull_distances(0,3220 if j>=12 else 4360)
    c.add_instances(poses,False,True,False)
if sha(live)!=last:raise RuntimeError('Concurrent save')
if not u.EditorLoadingAndSavingUtils.save_map(world,path):raise RuntimeError('Save failed')
receipt('map',dict(path=path,sha256=sha(live),previous=oldcount,groups={k:len(v) for k,v in groups.items()}))
print('HM50 FIXED COVER',oldcount,'to',sum(map(len,groups.values())),flush=True)
