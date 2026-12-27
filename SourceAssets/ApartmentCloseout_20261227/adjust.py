from kit import wire,node,setp
from plan import plan
guard(u)
rules=read(base/'plan.json')
first=read(dest/'scene.json')
if plan(first)!=rules or clock!=ref_clock:raise RuntimeError('Input changed')
changed=read(dest/'changes.json') if (dest/'changes.json').exists() else {}
def persist(obj,what):
    p=package(obj)
    f=host/('Content/'+p[6:]+'.uasset')
    if not owned(p) or f.resolve()!=f or not f.is_file():raise RuntimeError(p)
    if not E.save_loaded_asset(obj,False):raise RuntimeError('Save '+p)
    changed[p]=what
    write(dest/'changes.json',changed)
def finish_local(m,reason):
    errors=L.recompile_material(m)
    if errors:raise RuntimeError((package(m),list(errors)))
    persist(m,reason)
def sync_movers():
    for role in ('Walk','Drive'):
        path='/Game/Props/ApartmentR28/Materials/M_A28_'+role
        if path in changed:continue
        m=load(path)
        wpo=L.get_material_property_input_node(m,u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
        if not isinstance(wpo,u.MaterialExpressionCustom) or 'T' not in map(str,L.get_material_expression_input_names(wpo)):raise ValueError(role)
        expr=L.get_material_expressions(m)
        timers=[x for x in expr if isinstance(x,u.MaterialExpressionTime)]
        offsets=[x for x in expr if isinstance(x,u.MaterialExpressionCollectionParameter) and str(prop(x,'parameter_name'))=='ServerTimeOffset']
        if len(timers)!=1 or offsets:raise ValueError(role+' time sources')
        m.modify()
        shared=node(m,'Add')
        wire(timers[0],shared,'A')
        wire(node(m,'CollectionParameter',collection=load(clock),parameter_name='ServerTimeOffset'),shared,'B')
        wire(shared,wpo,'T')
        finish_local(m,'server_time')
sync_movers()
report('motion synchronized')
front='/Game/Props/ApartmentR23/Materials/M_A23_Waterfront'
if front not in changed:
    mat=load(front)
    mat.modify();setp(mat,used_with_instanced_static_meshes=True)
    finish_local(mat,'instanced_usage')
for k in rules['materials']:
    if k in changed:continue
    model=load(k)
    if not owned(k) or not isinstance(model,u.Material):raise ValueError(k)
    model.modify();setp(model,used_with_nanite=True)
    finish_local(model,'material_usage')
report('materials')
def rebuild(k,rule):
    row=meshes[k];act=rule['action']
    visual=rule.get('raster_only',False)
    if not (act in ('nanite','lod') or visual and (row['ray'] or row['df']>0)):return
    obj=load(k)
    obj.modify()
    if visual:
        if row['ray']:setp(obj,support_ray_tracing=False)
        if row['df']>0:
            build=S.get_lod_build_settings(obj,0)
            setp(build,distance_field_resolution_scale=0.)
            S.set_lod_build_settings(obj,0,build)
    if act=='nanite':
        cfg=prop(obj,'nanite_settings').copy()
        setp(cfg,enabled=True,explicit_tangents=True,generate_fallback=u.NaniteGenerateFallback.ENABLED,fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES,fallback_percent_triangles=1.,fallback_relative_error=0.)
        # Numeric palette / surface IDs occupy secondary UVs on these batches.
        if row['uv'][0]>1 and any(g in k for g in ('ApartmentR24','ApartmentR26','ApartmentR28','ApartmentR29')):setp(cfg,lerp_u_vs=False)
        setp(obj,nanite_settings=cfg)
        if not u.PlazaInstanceTools.build_nanite_data(obj):raise RuntimeError('Nanite build '+k)
    elif act=='lod':
        options=u.StaticMeshReductionOptions();options.auto_compute_lod_screen_size=False
        factors=((1.,1.),(.72,.088),(.45,.038)) if row['tris'][0]<5000 else ((1.,1.),(.62,.23),(.33,.11),(.16,.05))
        options.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=f,screen_size=z) for f,z in factors]
        S.set_lods(obj,options)
    if read_hulls(obj)!=row['hulls'] or S.get_num_uv_channels(obj,0)!=row['uv'][0]:raise ValueError('geometry '+k)
    persist(obj,act+('_raster' if visual else ''))
for k,rule in rules['policy'].items():
    if k in changed:continue
    rebuild(k,rule)
    if len(changed)%20==0:report(('saved',len(changed),k))
report(('total',len(changed)))
