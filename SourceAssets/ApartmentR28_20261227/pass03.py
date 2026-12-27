from measure import *
import importlib,pavement
importlib.reload(pavement)
def apply(w,lookup):
    import tide,fix_uv
    correction=fix_uv.correct()
    # Some construction scripts recreate all siblings on an editor-property write.
    # Resolve the original component by stable ID for each roof kit.
    spec=read(base/'pass00/scope.json')['components']
    kept=read(base/'pass01/managed.json')
    kept={k:v for k,v in kept.items()if k in spec}
    for cid,row in spec.items():
        if not row['label'].endswith('RoofService') or not row['mesh'].split('/')[-1].startswith(('SM_Slums_Vent','SM_Slums_Pipe')):continue
        a=lookup[row['label']]
        c=next((t for t in a.get_components_by_class(u.StaticMeshComponent) if compid(a,t)==cid),None)
        if c is None:continue
        rad=u.SystemLibrary.get_component_bounds(c)[2]
        if rad>388.:continue
        distance=max(69400,int(rad*603))
        a.modify();c.modify()
        if hasattr(c,'set_cull_distance'):c.set_cull_distance(float(distance))
        else:setp(c,ld_max_draw_distance=float(distance))
        kept[cid]=['roof_fitting',1,distance]
    for cid,row in spec.items():
        if cid in kept or not row['label'].startswith(('UL25_','NB28_','SC09_')):continue
        if row['mesh'].endswith('SM_S_Soul_bush'):tag='shrub';limit=56700
        elif row['mesh'].split('/')[-1].startswith(('ground_0','grass_0','flower_0')):tag='groundcover';limit=29100
        else:continue
        if not row['num']:continue
        a=lookup[row['label']]
        c=next((t for t in a.get_components_by_class(u.StaticMeshComponent) if compid(a,t)==cid),None)
        if not c:continue
        a.modify();c.modify()
        if isinstance(c,u.InstancedStaticMeshComponent):
            initial=row['flags']['instance_end_cull_distance']
            if initial:limit=min(initial,limit)
            c.set_cull_distances(int(limit*.85),limit)
        elif hasattr(c,'set_cull_distance'):c.set_cull_distance(float(limit))
        else:setp(c,ld_max_draw_distance=float(limit))
        kept[cid]=[tag,row['num'],limit]
    write(base/'pass03/managed.json',kept)
    return dict(correction=correction,traffic=tide.install('Routes',lookup,1.04),ground=pavement.apply_to(lookup))
def after_load(w):
    from readback import check
    check(w,base/'pass03')
