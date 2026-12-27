from measure import *
import math,csv
def check(w,folder):
    # Query actual saved UE meshes and instance data instead of relying on the export recipe.
    reg=u.AssetRegistryHelpers.get_asset_registry()
    reg.scan_paths_synchronous([out,'/Game/GameMaps'],force_rescan=True)
    survey(w,folder/'scope.json')
    lookup={a.get_actor_label():a for a in actors(w)}
    source=read(base/'pass00/scope.json')
    latest=read(folder/'scope.json')
    managed=read(base/'pass03/managed.json')
    original=source['components'];now=latest['components']
    fails=[];kept={};fleet=[];sets={};amount=Counter();sections=0
    def ok(cond,message):
        if not cond:fails.append(message)
    garden=read(base/'pass05/saved.json')['edit']['tree_groups'] if (base/'pass05/saved.json').exists() else {}
    trees=0
    for cid,info in original.items():
        name=info['label']
        if not name.startswith(('SC09_','NB28_','UL25_','EX25_','AP16_','CT_Traffic_')):continue
        curr=now.get(cid)
        if not curr:ok(False,'Missing '+cid);continue
        trees+=curr['num']-info['num'] if cid in garden else 0
        ok(curr['num']-info['num'] in (0,garden.get(cid,0)) and info['collision']==curr['collision'],name+' count or physics')
        ok(all(math.dist(x,y)<.02 for x,y in zip(info['t'],curr['t'])),name+' placement')
        p=curr['mesh'];mi=latest['meshes'][p]
        if name.startswith('AP16_Traffic_'):
            m=lookup[name].static_mesh_component.static_mesh
            ok(p.startswith(out+'/Traffic/')and mi['uv']==2 and prop(S.get_lod_build_settings(m,0),'use_full_precision_u_vs')and not mi['nanite'],name+' route phase')
            ok(all('/CyberpunkTrafficUpgrade20261026/Materials/MI_CT_' in mat for mat in curr['mat']),name+' motion material')
            old0=source['meshes'][info['mesh']]
            fleet.append(dict(label=name,before=old0['tris'][0],after=mi['tris'][0],slots=[old0['slots'],mi['slots']]))
        elif cid in managed:
            tag,qty,dist=managed[cid]
            if tag=='aspen':
                ok(p.startswith(out+'/Foliage/')and curr['mat']==info['mat'],cid+' foliage')
            else:ok(p==info['mesh'],cid+' mesh')
            field='instance_end_cull_distance' if 'InstancedStaticMeshComponent' in curr['kind'] else 'ld_max_draw_distance'
            if abs((curr['flags'][field]or 0)-dist)<.02:amount[tag]+=qty
            kept[cid]=dict(label=name,kind=tag,instances=qty,range_cm=curr['flags'][field],original=info['flags'][field])
        else:
            ok(p==info['mesh'],cid+' unexpected mesh replacement')
    for cid,x in now.items():
        if not x['label'].startswith('A28_'):continue
        p=x['mesh'];m=latest['meshes'][p]
        allowed=read(base/'pass04/saved.json')['edit']['casters'] if (base/'pass04/saved.json').exists() else []
        ok(x['collision'].endswith('NO_COLLISION: 0>') and x['flags']['cast_shadow']==(x['label']in allowed) and not x['flags']['visible_in_ray_tracing'],cid+' costs')
        ok(p.startswith(out+'/')and x['mat'] and m['slots']==1 and m['uv']>=2,cid+' material')
        sets[x['label']]=dict(path=p,triangles=m['tris'],uv=m['uv'],slots=m['slots'],limit=x['flags']['ld_max_draw_distance'])
        sections+=m['slots']
    ok(len(fleet)==3,'Missing vehicle type')
    water=lookup['BAY_Water'].static_mesh_component.get_material(0)
    cube=package(L.get_material_instance_texture_parameter_value(water,'BayReflection'))
    ok(package(water)=='/Game/Props/ApartmentR23/Materials/MI_A23_Sea_F' and cube=='/Game/Props/ApartmentR23/Textures/T_A23_Bay_F','Water')
    ok(abs(prop(lookup['AP6_UDS_Sky'],'Time Of Day')-900.)<.01,'Time')
    ok(len(prop(lookup['AP7_Atmosphere'],'lights'))==58 and len(prop(lookup['AP7_Atmosphere'],'devices'))==6,'Devices')
    ok(not any(a.get_component_by_class(u.LightComponent)for n,a in lookup.items() if n.startswith('A28_')),'New light')
    chair=project/'Content/ColdSteelData/apartment_furniture_rest.json'
    mesh0='/Game/SoulCity/Environment/Meshes/Foliage/SM_Aspen_Tree_01'
    fir=latest['meshes'].get(out+'/Foliage/SM_A28_StreetAspen',{})
    deps=resolve();write(folder/'dependencies.json',deps)
    summary=dict(sha=sha(host/scene),dependencies=deps['count'],missing=deps['missing'],issues=fails,seat_table=sha(chair),water=package(water),cube=cube,traffic=fleet,additional_trees=trees,aspen=[source['meshes'][mesh0]['tris'],fir.get('tris')],distance_managed=dict(amount),created=sets,sections=sections,street_tris=sum(m['triangles'][0] for m in sets.values()),game_run=False)
    write(folder/'checked.json',summary);write(folder/'ranges.json',kept)
    print('AP28 READBACK',len(fails),str(fails[:2]),len(deps['missing']),dict(amount),flush=True)
