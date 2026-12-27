from measure import *
import math
def verify(w,folder):
    u.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([out,'/Game/GameMaps'],force_rescan=True)
    survey(w,folder/'scope.json')
    source=read(base.parent/old.name/'pass05/scope.json')
    latest=read(folder/'scope.json')
    prior=source['components'];parts=latest['components']
    problems=[];new={};changed={};population=Counter();shadows=[]
    def expect(ok,why):
        if not ok:problems.append(why)
    for key,oldpart in prior.items():
        label=oldpart['label']
        if not label.startswith(('A28_','SC09_','AP16_','UL25_','NB28_','EX25_','CT_Traffic_')):continue
        if key not in parts:problems.append('Missing '+key);continue
        row=parts[key]
        expect(oldpart['collision']==row['collision'] and all(math.dist(a,b)<.02 for a,b in zip(oldpart['t'],row['t'])),key+' placement or collision')
        if oldpart['num']!=row['num']:
            expect(label.startswith('SC09_Context') and 'plant_'in key,key+' population')
            population[key.rsplit('_',1)[-1]]+=row['num']-oldpart['num']
        if oldpart['flags']['cast_shadow']!=row['flags']['cast_shadow']:shadows.append(key)
        for field in ['instance_end_cull_distance','ld_max_draw_distance','hidden_in_game']:
            expect(oldpart['flags'][field]==row['flags'][field],key+' '+field)
        expect(len(row['mat'])==len(oldpart['mat']),key+' slots')
        if oldpart['mat']!=row['mat']:changed[key]=dict(label=label,old=oldpart['mat'],new=row['mat'])
        if label=='SC09_ThreeBuildings':
            expect(not any(m.endswith('WorldGridMaterial')for m in row['mat']),'Fallback '+key)
        if label.startswith(('AP16_','CT_Traffic_'))or label in ['A28_Walkers','A28_EastLoop','A28_WestLoop']:
            expect(oldpart['mesh']==row['mesh'] and oldpart['mat']==row['mat'],key+' movement')
    for key,v in parts.items():
        n=v['label'];p=v['mesh']
        if not p.startswith(out+'/'):continue
        data=latest['meshes'][p]
        orig=source['meshes'][prior[key]['mesh']]if key in prior else dict(tris=[0])
        new[n]=dict(path=p,original=orig['tris'],lods=data['tris'],slots=data['slots'],uv=data['uv'],id=key)
        expect(data['slots']==1 and data['uv']>=2 and min(data['tris'])>0 and 'NO_COLLISION' in v['collision'] and len(v['mat'])==1 and bool(v['mat'][0]),n+' data')
    expect(len(new)==14,'Mesh inventory')
    expect(dict(population)==dict(TreeA=13,TreeB=13,GroundA=84),'Foliage counts')
    corner=read(base/'pass04/saved.json')['edit']['corner']
    for cid,j,orig,cur in corner:expect(parts[cid]['mat'][j]==cur,'Storefront '+cid)
    expect(len(shadows)==4,'Shadow groups')
    expect(parts['BP_SC09_ThreeBuildings_C_0.Facade_004']['mat'][0]==out+'/Materials/M_A29_HoodedLamp','Wall lights')
    lookup={a.get_actor_label():a for a in actors(w)}
    water=lookup['BAY_Water'].static_mesh_component.get_material(0);cube=package(L.get_material_instance_texture_parameter_value(water,'BayReflection'))
    expect(package(water)=='/Game/Props/ApartmentR23/Materials/MI_A23_Sea_F'and cube=='/Game/Props/ApartmentR23/Textures/T_A23_Bay_F','Water')
    expect(abs(prop(lookup['AP6_UDS_Sky'],'Time Of Day')-900.)<.01,'Time')
    expect(len(prop(lookup['AP7_Atmosphere'],'lights'))==58 and len(prop(lookup['AP7_Atmosphere'],'devices'))==6,'Devices')
    chair=project/'Content/ColdSteelData/apartment_furniture_rest.json'
    deps=resolve()
    write(folder/'dependencies.json',deps);write(folder/'changes.json',dict(materials=changed,models=new,shadows=shadows))
    result=dict(sha=sha(host/scene),water=package(water),cube=cube,seat_table=sha(chair),dependencies=deps['count'],missing=deps['missing'],issues=problems,original_components=len(prior),new_components=len(parts)-len(prior),meshes=len(new),added_instances=population,changed_material_components=len(changed),lod0_before=sum(x['original'][0]for x in new.values()),lod0_after=sum(x['lods'][0]for x in new.values()),last_lod=sum(x['lods'][-1]for x in new.values()),game_run=False)
    write(folder/'checked.json',result)
    print('AP29 READBACK',len(problems),len(deps['missing']),str(problems[:3]),flush=True)
