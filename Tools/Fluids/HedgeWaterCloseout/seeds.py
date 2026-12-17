from pathlib import Path
exec((Path(__file__).parent/'host.py').read_text(encoding='utf8'))
import traceback,collections
world=u.EditorLoadingAndSavingUtils.load_map('/Game/GameMaps/Design/L_HedgeMaze_Subject')
gen=next(v for v in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors() if isinstance(v,u.HedgeMazeDungeonGenerator))
phase='fixed' if '-finalread' in u.SystemLibrary.get_command_line().lower() else 'initial'
report=dict(errors=[],seeds=[],traces=0)
codes={'T'+str(i) for i in range(1,7)}
def check(ok,what):
    if not ok:report['errors'].append([seed,what])
def hit(x,y,z1,z2,complex=False,capsule=False):
    a=center+u.Vector(x,y,z1);b=center+u.Vector(x,y,z2)
    args=[u.TraceTypeQuery.TRACE_TYPE_QUERY1,complex,[],u.DrawDebugTrace.NONE,False]
    out=(u.SystemLibrary.capsule_trace_single(world,a,b,36.,88.,*args) if capsule else u.SystemLibrary.line_trace_single(world,a,b,*args))
    report['traces']+=1
    if isinstance(out,tuple):out=next((v for v in out if isinstance(v,u.HitResult)),None)
    if not out:return None
    array=out.to_tuple()
    return round(array[5].z-center.z,2) if array[0] else None
try:
    report['solve']=json.loads(gen.verify_seeds_batch_json(73000,500))
    report['tail']=json.loads(gen.verify_seeds_batch_json(73500,12))
    first=None
    for seed in list(range(73109,73145))+[73109]:
        if not gen.generate_with_seed(seed):raise RuntimeError('Generation '+str(seed))
        j=json.loads(gen.get_editor_property('layout_manifest_json'))
        rooms={r['code']:r for r in j['rooms'] if r['code'] in codes}
        check(len(rooms)==6 and len({r.get('theme_id') for r in rooms.values()})==6,'themes')
        check(j['all_reachable'] and not j['overlaps'],'layout')
        check(j['boss_fountain_spawned'],'boss fountain')
        parts=[v for v in gen.get_components_by_class(u.StaticMeshComponent) if v.static_mesh]
        summary=[]
        for v in parts:
            inst=isinstance(v,u.InstancedStaticMeshComponent)
            n=v.get_instance_count() if inst else 1
            if n:
                summary.append(dict(mesh=v.static_mesh.get_path_name().split('.')[0],count=n,mat=[v.get_material(i).get_path_name().split('.')[0] if v.get_material(i) else '' for i in range(v.get_num_materials())],pool=v.get_name(),collision=str(v.get_collision_enabled()),rt=getattr(v,'visible_in_ray_tracing',None)))
        def ispart(a):return any(x['pool'].startswith('HISM_'+a) for x in summary)
        for k in ['SpringSteps','SpringFont','SpringFlow','OssuaryPavilion','CloisterFont','HP_SentinelReturn']:check(ispart(k),k)
        check(len([v for v in parts if v.static_mesh.get_name() in ('SM_HM_A40_Pool','SM_HM_A40_Bowl')])==2,'surface count')
        t=rooms['T3']
        center=u.Vector(4660+320*(t['x0']+t['cells_w']/2),320*(t['y0']+t['cells_h']/2),0)
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1)):
            for r,target in [(656,0),(570,0),(505,0),(480,0),(440,-13.5),(400,-27),(360,-40.5),(320,-65),(245,-65)]:
                for complex in (False,True):
                    z=hit(r*dx,r*dy,175,-125,complex)
                    check(z!=None and abs(z-target)<1.3,['Z',dx,dy,r,complex,z,target])
            if not dx or not dy:
                for r,target in [(260,-65),(470,0),(640,0)]:
                    z=hit(r*dx,r*dy,270,-87,False,True)
                    check(z!=None and abs(z-target)<1.3,['capsule',dx,dy,r,z,target])
        sig={k:(v['x0'],v['y0'],v['theme_id']) for k,v in rooms.items()}
        if first is None:first=sig
        elif seed==73109:check(sig==first,'repeat')
        report['seeds'].append(dict(seed=seed,rooms=sig,layout=j,parts=summary))
        print('CLOSEOUT SEED',seed,len(summary),len(report['errors']),flush=True)
    gen.clear_generated()
    check(not any(h.static_mesh and h.static_mesh.get_name().startswith(('SM_HM_A40_','SM_HM_A41_','SM_CW2_')) for h in gen.get_components_by_class(u.StaticMeshComponent)),'stale')
    report['completed']=True
except:report['exception']=traceback.format_exc();raise
finally:record('seeds-'+phase,report)
