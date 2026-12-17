"""Fit continuous camp returns to the private level and preserve the original gate kit."""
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

def finish():
    if hasattr(u,'AssetCompilingManager'):
        acm=u.AssetCompilingManager
        (acm.get() if hasattr(acm,'get') else acm.get_asset_compiling_manager()).finish_all_compilation()
finish()
by_name={a.get_actor_label():a for a in actors.get_all_level_actors()}
kit=json.loads((batch/'meshes.json').read_text())
mx={k:must(pathname) for k,pathname in json.loads((batch/'materials.json').read_text()).items()}
retired=[];adjusted=[];kept_mats=defaultdict(int)
def bury(c):
    c.modify()
    c.set_visibility(False,False)
    c.set_hidden_in_game(True,False)
    c.set_cast_shadow(False)
    retired.append(c.get_owner().get_actor_label())
def nudge_core(label,x,half_length,nominal,axis='y'):
    # Keep the existing V7 solid collision. All visible surfaces and their
    # shadows now come from one return profile instead of exposed boxes.
    a=by_name[label];a.modify()
    c=a.get_component_by_class(u.StaticMeshComponent)
    c.modify()
    p=a.get_actor_location()
    p.x=x;a.set_actor_location(p,False,True)
    scale=a.get_actor_scale3d()
    scale.y=half_length/nominal
    a.set_actor_scale3d(scale)
    bury(c)
for side in ('L','R'):
    nudge_core('HM_CorridorWall_'+side,1744.,415.,479.)
    nudge_core('HM_PortalWing_'+side,1374.,190.,214.)
    nudge_core('HM_T1_ExitStubWall_'+side,4328.,325.,359.)
for label in ('SW','SE','NW','NE'):
    # The side of the end wing closest to the corridor is now a fillet.
    # Its old collider remains buried behind that fillet.
    nudge_core('HM_T1_Wall_'+label,2100. if label[0]=='S' else 4060.,241.,244.)
# Corrections are driven by the wall planes. The same rules work on the
# two sides and for every cladding style, regardless of instance ordering.
def sleeve(p):
    y=abs(p.y)
    if (1100.<p.x<1450. and y<578.) or (1450.<=p.x<2175. and y<318.):return True
    if 2175.<=p.x<2265. and y<620.:return True
    if 3930.<p.x<4050. and y<620.:return True
    return 4050.<=p.x<4590. and y<392.
def graft(t):
    p=t.translation;rot=t.rotation.rotator();s=t.scale3d
    x=p.x;y=abs(p.y);h=1 if p.y>0 else -1
    # Pair the original sprigs with the new tangent rather than leaving
    # them in the air where the short box ends used to be.
    if 1220.<x<1250. and 245.<y<420. and abs(rot.yaw)<1.:
        p.x=1276.;p.y=h*350.;rot.yaw=30.*h
        s.y*=.80
    elif 1260.<x<1456. and 235.<y<267.:
        p.y=h*265.
        if x<1350.:p.x+=67.
    elif 2190.<x<2265. and 246.<y<448.:
        p.x=2180.;p.y=h*386.;rot.yaw=180.
        s.y*=.65
    elif 3960.<x<4010. and 285.<y<407. and abs(rot.yaw)<1.:
        p.y=h*399.
        s.y*=.87
    elif x>4548. and x<4582. and y<400. and abs(rot.yaw)>170.:
        # The generated dock owns the reveal. No freestanding end wall.
        return None
    return u.Transform(location=p,rotation=rot,scale=s)
def material_for(name):
    if name.startswith('SM_HM_A49_Body'):return 'wall51_receiver'
    if name.startswith('SM_HM_A49_Spray'):return 'wall_sprigs49'
    if name.startswith('SM_HM_A46_Crown'):return 'wall_sprigs46'
    if name.startswith('SM_HM_A51_Ivy'):return 'ivy50_finish'
    if name.startswith(('SM_HM_A22_Climber','SM_HM_A22_Crest','SM_HM_A22_Cascade','SM_HM_A22_Shelf','SM_HM_A22_Bank')):return 'wall_climber52'
    if name=='SM_HM_A46_Cap':return 'wall_plane46'
for a in by_name.values():
    if isinstance(a,u.HedgeMazeDungeonGenerator):continue
    for c in a.get_components_by_class(u.StaticMeshComponent):
        if not c.static_mesh:continue
        name=c.static_mesh.get_name()
        kind=material_for(name)
        if not kind:continue
        a.modify();c.modify()
        if not isinstance(c,u.InstancedStaticMeshComponent):
            if name=='SM_HM_A46_Cap':
                t=c.get_world_transform();p=t.translation
                if (1190.<p.x<2255. or 3940.<p.x<4770.) and abs(p.y)<569.:
                    bury(c);continue
            c.set_material(0,mx[kind]);kept_mats[kind]+=1
            continue
        c.set_material(0,mx[kind]);kept_mats[kind]+=1
        # Remove in reverse index order, preserving the custom UV projection
        # data associated with all remaining straight-wall instances.
        remove=[]
        for i in range(c.get_instance_count()):
            t=c.get_instance_transform(i,True)
            if not sleeve(t.translation):continue
            if kind=='wall51_receiver':
                remove.append(i)
            elif kind in ('wall_sprigs46','wall_sprigs49','ivy50_finish'):
                xform=graft(t)
                if xform is None:remove.append(i)
                else:
                    c.update_instance_transform(i,xform,True,True,True)
                    adjusted.append(name)
        if remove:
            for i in reversed(remove):
                if not c.remove_instance(i):raise RuntimeError('Cladding removal '+name)
                retired.append(name)
for label,key,x in [('HM52_CampThrough','camp_throat52',1280.),('HM52_WarmupThrough','exit_throat52',3980.)]:
    ob=actors.spawn_actor_from_class(u.StaticMeshActor,u.Vector(x,0.,0.))
    ob.set_actor_label(label);ob.set_folder_path('HedgeMaze/Returns')
    c=ob.static_mesh_component
    c.set_mobility(u.ComponentMobility.STATIC)
    c.set_static_mesh(must(kit[key]))
    c.set_collision_profile_name('NoCollision')
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.set_editor_property('can_ever_affect_navigation',False)
    c.set_editor_property('generate_overlap_events',False)
    c.set_cast_shadow(True)
finish()
if sha(live)!=last:raise RuntimeError('Concurrent map edit')
if not u.EditorLoadingAndSavingUtils.save_map(world,path):raise RuntimeError('Save failed')
receipt('map',dict(path=path,sha256=sha(live),retired=retired,refitted=len(adjusted),rebound=dict(kept_mats)))
print('HM52 SAVED MAP',len(retired),len(adjusted),dict(kept_mats),flush=True)
