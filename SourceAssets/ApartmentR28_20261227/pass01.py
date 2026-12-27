"""Prioritize projected size and stable silhouettes. No edits to the shared foliage library or vehicles."""
from street import *
from measure import survey
def tree_lods(donor):
    dst=out+'/Foliage'
    key='SM_A28_StreetAspen'
    m=load(dst+'/'+key) if E.does_asset_exist(dst+'/'+key) else A.duplicate_asset(key,dst,donor)
    ro=u.StaticMeshReductionOptions()
    ro.auto_compute_lod_screen_size=False
    ro.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=v,screen_size=s)for v,s in [(1.,1.),(.54,.131),(.30,.063),(.169,.026)]]
    S.set_lods(m,ro)
    counts=[m.get_num_triangles(j)for j in range(S.get_lod_count(m))]
    if len(counts)!=4 or not all(a>b>0 for a,b in zip(counts,counts[1:])):raise RuntimeError(('Tree reduction',counts))
    save(m);return m
def apply(w,lookup):
    traffic=convoy(lookup)
    source=load('/Game/SoulCity/Environment/Meshes/Foliage/SM_Aspen_Tree_01')
    tree=tree_lods(source)
    counts={};changes={}
    for label,a in lookup.items():
        if not (label.startswith(('UL25_','SC09_','NB28_'))or (label.startswith('EX25_')and label.endswith('RoofService'))):continue
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if not c.static_mesh:continue
            path=package(c.static_mesh)
            tag=path.split('/')[-1]
            ism=isinstance(c,u.InstancedStaticMeshComponent)
            affected=c.get_instance_count()if ism else 1
            if not affected:continue
            kind='';end=0
            if path==package(source):
                kind='aspen'
                a.modify();c.modify()
                c.set_static_mesh(tree)
                end=147000
            elif tag=='SM_LV_Soul_Tree01_B':end=147000;kind='tree'
            elif tag=='SM_S_Soul_bush':end=56700;kind='shrub'
            elif tag.startswith(('flower_','ground_0','grass_0')):end=29100;kind='groundcover'
            elif tag in ['SM_NB_Drain','SM_NB_Bollard']:end=34400;kind='curb'
            elif tag in ['SM_UL_Planter','SM_UL_Bin','SM_UL_Bench','SM_UL_Wayfinding']:end=71500;kind='furniture'
            elif label.endswith('RoofService') and tag.startswith(('SM_Slums_Vent','SM_Slums_Pipe')):
                pos,ex,rad=u.SystemLibrary.get_component_bounds(c)
                if rad<=388:end=max(69400,int(rad*603));kind='roof_fitting'
            if not end:continue
            a.modify();c.modify()
            if ism:
                prior_end=prop(c,'instance_end_cull_distance',0)
                if prior_end and prior_end<end:end=prior_end
                c.set_cull_distances(int(.846*end),int(end))
            else:
                prev=prop(c,'ld_max_draw_distance',0)
                setp(c,ld_max_draw_distance=float(min(prev,end) if prev>0 else end))
            if kind in ['groundcover','shrub','curb','roof_fitting','furniture']:
                setp(c,visible_in_ray_tracing=False,affect_distance_field_lighting=False)
            counts[kind]=counts.get(kind,0)+affected
            changes[compid(a,c)]=[kind,affected,end]
    write(base/'pass01/managed.json',changes)
    return dict(traffic=traffic,affected=counts)
def after_load(w):
    survey(w,base/'pass01/scope.json')
