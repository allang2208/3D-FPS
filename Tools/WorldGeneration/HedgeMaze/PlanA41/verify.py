"""Offscreen generator and collision checks in a disposable UE world. Never save the map."""
import json, os, traceback
import unreal as u
from pathlib import Path
exec((Path(__file__).parent/'common.py').read_text(encoding='utf8'))
results={'generated':[],'problems':[]}
def check(ok,detail):
    if not ok:results['problems'].append([seed,detail])
def hit(a,b,complex=False,capsule=False):
    x=world
    start=center+u.Vector(*a);end=center+u.Vector(*b)
    args=[u.TraceTypeQuery.TRACE_TYPE_QUERY1,complex,[],u.DrawDebugTrace.NONE,False]
    result=(u.SystemLibrary.capsule_trace_single(x,start,end,36.,88.,*args) if capsule else
            u.SystemLibrary.line_trace_single(x,start,end,*args))
    if not result:return None
    if isinstance(result,tuple):result=next((v for v in result if isinstance(v,u.HitResult)),None)
    if not result:return None
    v=result.to_tuple()
    return (round(v[5].z-center.z,2),v[10].get_name() if v[10] else '?') if v[0] else None
def probe(s):
    global seed,center
    seed=s
    if not gen.generate_with_seed(seed):raise RuntimeError('Solver failed '+str(seed))
    layout=json.loads(gen.get_editor_property('layout_manifest_json'))
    rooms={v['code']:v for v in layout['rooms']}
    t3=rooms['T3']
    check(t3['theme_id']=='HM_Theme_SunkenFountain' and layout['all_reachable'] and layout['overlaps']==0,'Room identity or connectivity')
    parts=gen.get_components_by_class(u.StaticMeshComponent)
    meshes={h.get_name().split('_GEN_VARIABLE')[0]:h for h in parts if h.static_mesh}
    def pool(token):return next(h for key,h in meshes.items() if key.startswith('HISM_'+token))
    steps=pool('SpringSteps')
    center=steps.get_instance_transform(0,True).translation
    def expected(r):return u.Vector(4660+320*(r['x0']+r['cells_w']/2),320*(r['y0']+r['cells_h']/2),0)
    def matches(h,p):return any((h.get_instance_transform(i,True).translation-p).length()<.2 for i in range(h.get_instance_count()))
    check(matches(steps,expected(t3)),['T3 placement',str(center),str(expected(t3))])
    check(matches(pool('CloisterFont'),expected(rooms['T2'])) and not matches(pool('CloisterFont'),center),'T2 leak')
    for token in ('Steps','Font','Rose','Bank','Flow'):
        h=pool('Spring'+token)
        check(h.get_instance_count()==1 and matches(h,center),token)
        check(h.static_mesh.get_name()==('SM_HM_A41_' if token=='Steps' else 'SM_HM_A40_')+token,'Mesh '+token)
    for sign in (-1,1):
        check(matches(pool('OssuaryCryptBrazier'),center+u.Vector(409*sign,565*sign,.8)),'Brazier placement')
    check(pool('SpringIvy').get_instance_count()==len([g for g in layout['gates'] if g['room']=='T3']),'Ivy coverage')
    check(pool('SpringArch').get_instance_count()==pool('SpringIvy').get_instance_count(),'Gate skin')
    check(pool('SpringPaving').get_material(0).get_base_material().get_name()=='M_HM_A41_StoneCourt','Paving')
    check(pool('SpringFont').get_material(0).get_base_material().get_name()=='M_HM_A41_Tideline','Limestone')
    check(pool('SpringAutumn').get_instance_count()==1,'Drifts')
    wet=[h for h in parts if h.static_mesh and h.static_mesh.get_name() in ('SM_HM_A40_Pool','SM_HM_A40_Bowl')]
    check(len(wet)==2,'Stale or missing surface')
    water=[]
    for comp in wet:
        mat=comp.get_material(0);name=comp.static_mesh.get_name()
        level=-32.1 if name.endswith('_Pool') else 101.5
        base=mat.get_base_material()
        check(base.get_name().startswith('M_HM_A41_'),'Wrong water version')
        check(base.get_editor_property('shading_model')==u.MaterialShadingModel.MSM_SINGLE_LAYER_WATER,'Water graph '+name)
        check(comp.get_collision_enabled()==u.CollisionEnabled.NO_COLLISION and
              (comp.get_world_location()-center-u.Vector(0,0,level)).length()<.15,'Water plane '+name)
        water.append([name,level,mat.get_name(),base.get_name()])
    traces=[]
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(-1,-1),(1,-1)):
        for r,target in [(656,0),(570,0),(505,0),(480,0),(440,-13.5),(400,-27),(360,-40.5),(320,-65),(245,-65)]:
            x=r*dx;y=r*dy
            for complex in (False,True):
                out=hit((x,y,175),(x,y,-125),complex)
                check(out is not None and abs(out[0]-target)<1.3,[x,y,complex,target,out])
                traces.append([x,y,complex,out])
        if not dx or not dy:
            # Vertical capsule sweeps see the stair noses as well as the landing.
            for r,target in [(260,-65),(470,0),(640,0)]:
                x=r*dx;y=r*dy
                out=hit((x,y,270),(x,y,-87),capsule=True)
                check(out is not None and abs(out[0]-target)<1.3,['capsule',x,y,target,out])
                traces.append([x,y,'capsule',out])
            out=hit((244*dx,244*dy,53),(0,0,53))
            check(out and 'SpringFont' in out[1],['central wall',out])
            traces.append([dx,dy,'plinth',out])
    doors=[[4660+320*g['gx']-center.x,320*g['gy']-center.y] for g in layout['gates'] if g['room']=='T3']
    item=dict(seed=s,branch=t3['branch'],role=t3['role'],center=[center.x,center.y,center.z],doors=doors,water=water,traces=traces)
    results['generated'].append(item)
    receipt('verification',results)
    print('HM41 PROBE',s,t3['role'],t3['branch'],len(traces),'issues',len(results['problems']),flush=True)
    return (t3['branch'],t3['role'])
try:
    u.EditorLoadingAndSavingUtils.load_map('/Game/GameMaps/Design/L_HedgeMaze_Subject')
    world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    gen=next(v for v in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors() if isinstance(v,u.HedgeMazeDungeonGenerator))
    seed=73109
    # No preload here: the generator must own collision readiness on the very first trace.
    results['solver']=json.loads(gen.verify_seeds_batch_json(73000,256))
    seen=set()
    for n in range(24):
        seen.add(probe(73109+n))
        if len(seen)>=6 or len(results['problems'])>3:break
    if not results['problems']:probe(73109)
    sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    items=[must(p['mesh']) for p in json.loads((batch/'slots.json').read_text()).values()]
    items.extend(h.static_mesh for h in gen.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent)
                 if h.get_name().startswith(('HISM_SpringSteps','HISM_SpringFont')))
    results['boxes']={sm.get_name():sub.get_simple_collision_count(sm) for sm in items}
    gen.clear_generated()
    check(not any(h.static_mesh and h.static_mesh.get_name().startswith(('SM_HM_A40_','SM_HM_A41_')) for h in gen.get_components_by_class(u.StaticMeshComponent)),'clear')
    results['slots']=sorted(seen)
    results['complete']=True
except Exception:
    results['error']=traceback.format_exc()
    raise
finally:
    receipt('verification',results)
    print('HM41 VERIFY',len(results['generated']),len(results['problems']),flush=True)
