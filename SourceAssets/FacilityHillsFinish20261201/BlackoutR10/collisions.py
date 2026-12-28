"""Preserve authored simple/convex shapes. Only replace unrealized solid meshes."""
from paths10 import *
def repair(u):
    readback=read(BATCH/'readback.json')
    if not readback.get('complete'):raise RuntimeError('Asset enumeration incomplete')
    editor=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.StaticMeshEditorSubsystem()
    lib=u.EditorAssetLibrary
    fixes={};inventory={};unresolved=[]
    for issue in readback['errors']:
        if issue[0]!='collision':
            unresolved.append(issue);continue
        path=issue[1]
        mesh=u.load_asset(path);body=mesh.get_editor_property('body_setup')
        agg=body.get_editor_property('agg_geom')
        dims={key:len(agg.get_editor_property(key)) for key in ('convex_elems','box_elems','sphere_elems','sphyl_elems')}
        dims['trace']=str(body.get_editor_property('collision_trace_flag'))
        dims['sections']=mesh.get_num_sections(0)
        dims['enabled']=sum(editor.is_section_collision_enabled(mesh,0,s) for s in range(dims['sections']))
        dims['convex_api']=int(editor.get_convex_collision_count(mesh))
        inventory[path]=dims
        if dims['convex_api']>0 or any(dims[k]>0 for k in ('convex_elems','box_elems','sphere_elems','sphyl_elems')):continue
        if 'COMPLEX_AS_SIMPLE' in dims['trace'] and dims['enabled']==dims['sections']:continue
        if not path.startswith('/Game/Dungeons/FacilityBlackoutR9/Components/'):raise ValueError(path)
        dest=GAME+'/Collision/'+path.split('/Components/')[1]
        if not lib.does_asset_exist(dest):
            new=lib.duplicate_asset(path,dest)
        else:new=u.load_asset(dest)
        if not new or new.get_path_name().split('.')[0]!=dest:raise RuntimeError('No isolated copy for '+path)
        nb=new.get_editor_property('body_setup')
        nb.set_editor_property('collision_trace_flag',u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        nb.set_editor_property('double_sided_geometry',True)
        for i in range(new.get_num_sections(0)):
            if not editor.is_section_collision_enabled(new,0,i):editor.enable_section_collision(new,True,0,i)
        if not lib.save_loaded_asset(new,False):raise RuntimeError(dest)
        fixes[path]=dest
    write(BATCH/'collision-receipt.json',dict(candidates=inventory,replaced=fixes,other=unresolved))
    u.log('FacilityR10 collision candidates %s replacement %s other %s'%(len(inventory),len(fixes),len(unresolved)))
    return fixes
def corrected(fixes):
    from patch_rooms import apply,layer_for
    from recipe import refs
    live=read(BATCH/'live.json')
    layer=layer_for(live,read(BATCH/'imports.json'))
    for m in apply(live,layer)['modules']:
        updated=False
        for p in m['parts']:
            path=p['mesh'].split('.')[0]
            if path in fixes and p.get('collision'):
                p['mesh']=fixes[path];updated=True
        if updated:
            m['runtime_assets']=sorted({s for s in m.get('runtime_assets',[]) if s.split('.')[0] not in fixes}|set(refs(m)))
            layer[m['id']]=m
    return layer
