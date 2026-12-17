"""Replace the V42 cladding with continuous V46 runs in the private fixed garden."""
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
previous=json.loads((batch/'Before/Content/ColdSteelData/hedgemaze_catalog.json').read_bytes())['meshes']
# Fixed-area walls have arbitrary angles and non-grid lengths. Collapse the
# original stacked skins into vertical runs, then clip the expanded footprints
# against one another. Do not touch the original colliders or opening actors.
def axes(yaw):
    a=math.radians(yaw)
    return complex(math.cos(a),math.sin(a))
def dot(a,b):return (a*b.conjugate()).real
old=previous['wall_top_320'].rsplit('/',1)[-1].split('.')[0]
columns={};retire=[];caps=[]
for a in actors.get_all_level_actors():
    if isinstance(a,u.HedgeMazeDungeonGenerator):continue
    for c in a.get_components_by_class(u.StaticMeshComponent):
        if not c.static_mesh:continue
        name=c.static_mesh.get_name()
        if name==old:
            caps.append((a,c));continue
        if name=='SM_HM_A42_Return':
            retire.append((a,c));continue
        if name not in ('SM_HM_A42_CourseA','SM_HM_A42_CourseB'):continue
        retire.append((a,c))
        if not c.is_visible() or c.get_editor_property('hidden_in_game'):continue
        if isinstance(c,u.InstancedStaticMeshComponent):
            poses=[c.get_instance_transform(i,True) for i in range(c.get_instance_count())]
        else:poses=[c.get_world_transform()]
        for t in poses:
            p=t.translation;scale=t.scale3d;angle=round(t.rotation.rotator().yaw,2)%360
            n=axes(angle);cen=complex(p.x,p.y)
            if abs(n.real)>.99 and p.x>4520.:continue # open docking seam
            key=(angle,round(dot(cen,n),1),round(dot(cen,n*1j),1))
            b,t1=sorted((p.z,p.z+320.*scale.z))
            lo,hi,width=columns.get(key,(1e6,-1e6,0.))
            columns[key]=(min(lo,b),max(hi,t1),max(width,320.*abs(scale.y)))
if not columns:raise RuntimeError('No active V42 fixed wall courses')
lines=defaultdict(list)
for (angle,d,s),(lo,hi,w) in columns.items():
    lines[angle,d,round(lo,1),round(hi,1)].append((s-w*.5,s+w*.5))
rects=[];seen=set()
for (angle,d,lo,hi),spans in sorted(lines.items()):
    n=axes(angle);along=n*1j;merged=[]
    for a,b in sorted(spans):
        if merged and a<=merged[-1][1]+.7:merged[-1][1]=max(merged[-1][1],b)
        else:merged.append([a,b])
    for a,b in merged:
        # Center and dimensions of the original structural strip. The last
        # stub stops at the starter arch's tangent, 80 cm back from the dock.
        mid=n*(d+80)+along*((a+b)*.5);length=b-a
        if mid.real>4100. and abs(along.real)>.999 and abs(mid.imag)<500.:
            cut=max(0.,mid.real+.5*length-4580.+15.7)
            length-=cut;mid-=.5*cut
        if length<1:continue
        ident=(round(mid.real),round(mid.imag),round(length),round(angle%180.),lo>300)
        if ident in seen:continue
        seen.add(ident)
        rects.append((mid,n,95.7,.5*length+15.7,lo>300))
# Return the portion covered by a second convex rectangle on the outside of a wall.
def overlap(a,v,extent,outward,box,index,other):
    mid,u,m,h,high=box
    left,right=0.,extent
    for axis,r in [(u,m),(u*1j,h)]:
        dist=dot(a-mid,axis);speed=dot(v,axis)
        if abs(speed)<1e-6:
            if abs(dist)>r+.12:return None
            if abs(abs(dist)-r)<.12 and dot(outward,axis)*dist>0. and other>index:return None
            continue
        lo,hi=sorted(((-r-dist)/speed,(r-dist)/speed))
        left=max(left,lo);right=min(right,hi)
        if left>=right:return None
    return left,right
def visible(index,a,axis,len_cm,normal,upper):
    spans=[(0.,len_cm)]
    for j,box in enumerate(rects):
        if j==index or (not upper and box[-1]):continue
        cut=overlap(a,axis,len_cm,-normal,box,index,j)
        if not cut:continue
        l,r=cut;new=[]
        for x,y in spans:
            if x<l:new.append((x,min(l,y)))
            if y>r:new.append((max(r,x),y))
        spans=new
        if not spans:break
    return [(round(x,3),round(y,3)) for x,y in spans if y-x>.35]
groups=defaultdict(list)
def place(key,p,z,yaw,sy=1.,sz=1.,sx=1.):
    groups[key].append(u.Transform(location=(p.real,p.imag,z),rotation=u.Rotator(yaw=yaw),scale=(sx,sy,sz)))
for i,(mid,n,depth,span,high) in enumerate(rects):
    for facing,size,wide in ((n,depth,span),(-n,depth,span),(n*1j,span,depth),(-n*1j,span,depth)):
        e=facing*1j;start=mid-facing*size-wide*e
        angle=math.degrees(math.atan2(facing.imag,facing.real))
        lower=[] if high else visible(i,start,e,2.*wide,facing,False)
        upper=visible(i,start,e,2.*wide,facing,True)
        # Split only at the actual vista lintel; never stretch a lower wall across a vista.
        for x,y in sorted(set(lower+upper)):
            bottom=-42. if (x,y) in lower else 466.
            top=960. if (x,y) in upper else 466.
            count=max(1,math.ceil((y-x)/327.))
            width=(y-x)/count
            for k in range(count):
                pos=start+e*(x+width*(k+.5))+facing*15.7
                place('wall_run46',pos,bottom,angle,width/320.,(top-bottom)/960.)
                if width<44.:continue
                seed=random.Random('HM46_%.2f_%.2f_%.1f'%(pos.real,pos.imag,angle))
                if top>900.:
                    place('wall_crown46_'+str(seed.randrange(2)),pos,top,angle,width/320.,seed.uniform(.82,1.12))
                if bottom<0. and width>68.:
                    place('wall_spray46_'+str(seed.randrange(3)),pos,0.,angle,width/320.,seed.uniform(.94,1.04))
if not groups['wall_run46']:raise RuntimeError('Missing fixed boundary')
# All earlier surfaces remain in the backed-up level. The new actor batches
# strips and branches by geometry. Only retire non-gameplay cladding.
for a,c in retire:
    a.modify();c.modify()
    if isinstance(a,u.StaticMeshActor) and a.get_actor_label().startswith('HM_V7_Clad_') and not a.get_attached_actors():
        actors.destroy_actor(a)
    else:
        c.set_visibility(False,False)
        c.set_hidden_in_game(True,False)
        c.set_cast_shadow(False)
for a,c in caps:
    a.modify();c.modify()
    c.set_editor_property('static_mesh',must(kit['wall_top_320']))
    c.set_editor_property('override_materials',[])
owner=actors.spawn_actor_from_class(u.Actor,u.Vector())
owner.set_actor_label('HM46_FixedHedges')
if not owner.root_component:add(owner,u.SceneComponent)
owner.root_component.set_mobility(u.ComponentMobility.STATIC)
owner.modify()
for key,poses in groups.items():
    c=add(owner,u.HierarchicalInstancedStaticMeshComponent);c.modify()
    c.set_mobility(u.ComponentMobility.STATIC)
    c.set_static_mesh(must(kit[key]))
    c.set_collision_profile_name('NoCollision')
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.set_cast_shadow(False)
    for k in ('can_ever_affect_navigation','generate_overlap_events','visible_in_ray_tracing','affect_distance_field_lighting','receives_decals'):
        c.set_editor_property(k,False)
    end=1440 if 'spray' in key else 9600 if 'crown' in key else 20700
    c.set_cull_distances(0,end)
    c.add_instances(poses,False,True,False)
if sha(live)!=last:raise RuntimeError('Concurrent save')
if not u.EditorLoadingAndSavingUtils.save_map(world,path):raise RuntimeError('Save failed')
receipt('map',dict(path=path,sha256=sha(live),old_faces=len(retire),caps=len(caps),runs=len(rects),groups={k:len(g) for k,g in groups.items()}))
print('HM46 SAVED MAP',len(retire),len(caps),len(rects),{k:len(g) for k,g in groups.items()})
