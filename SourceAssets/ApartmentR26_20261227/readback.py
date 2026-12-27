from audit import *
from collections import Counter
import math
def check(w,folder):
    reg=u.AssetRegistryHelpers.get_asset_registry()
    reg.scan_paths_synchronous([out,'/Game/GameMaps'],force_rescan=True)
    catalog(w,folder/'r26_audit.json')
    prev=read(base.parent/old.name/'pass06/r25_audit.json')
    current=read(folder/'r26_audit.json')
    actors_by_name={a.get_actor_label():a for a in actors(w)}
    slots={};seats=[];dynamic=[];extras={};issues=[];usage=Counter();texture_ids=set()
    furniture=project/'Content/ColdSteelData/apartment_furniture_rest.json'
    known={x['mesh'].split('.')[0] for x in read(furniture)['furniture']}
    def checkit(ok,k):
        if not ok:issues.append(k)
    for key,before in prev['components'].items():
        if key not in current['components']:issues.append('Missing '+key);continue
        now=current['components'][key]
        for propname in ('mode','hidden','profile','hulls'):
            checkit(before[propname]==now[propname],[before['label'],propname,before[propname],now[propname]])
        checkit(all(math.dist(v,t)<.01 for v,t in zip(before['transform'],now['transform'])),before['label']+' position')
        if before['label'].startswith(('AP13_Control','AP7_TrainingBelt','AP7_WeightMarks','AP_Gym_','Door_')):
            for i,p in enumerate(before['materials']):
                if any(x in p for x in ('Device','Workout','_RowerUI','_TreadmillUI','_Belt','Indicator','Screen','Glass')):
                    if before['label']=='AP7_TrainingBelt':
                        active=load(now['materials'][0])
                        checkit({'DeviceActive','DevicePhase'}.issubset({str(n)for n in L.get_scalar_parameter_names(active)}),'Belt movement')
                    else:checkit(p in now['materials'],'Original device channel '+p)
    for key,row in current['components'].items():
        p=row['mesh'];k=row['label']
        if p in known:seats.append(k)
        if p.endswith('/SM_A25_FixedTerminal'):
            checkit(current['models'][p]['uv']>=1 and row['materials']==prev['components'][key]['materials'],'Socket materials')
            continue
        if not p.startswith(out+'/'):continue
        info=current['models'][p]
        checkit(info['uv']>=3 and all(info['tris']),'Geometry '+p)
        checkit(bool(row['materials']) and all(row['materials']) and '/Engine/EngineMaterials/WorldGridMaterial' not in row['materials'],'Slots '+p)
        checkit(any(mat.startswith(out+'/Materials/MI_A26_') for mat in row['materials']),'Surface missing '+p)
        usage[p]+=1
        extras[k]=dict(mesh=p,lods=info['tris'],uv=info['uv'],materials=row['materials'])
    for label,a in actors_by_name.items():
        if isinstance(a,u.ColdSteelSceneContainer):
            slots[label]=str(prop(a,'container_id'))
            checkit(prop(a,'replicates') and a.body.static_mesh and a.door.static_mesh and a.actor_has_tag('ColdSteel.SceneContainer.Reclosable'),label)
        if isinstance(a,(u.ColdSteelSlidingDoor,u.ApartmentDeviceControl)):
            dynamic.append(label);checkit(prop(a,'replicates'),label)
        if label.startswith('A25_'):checkit(not a.get_actor_enable_collision(),'New blocking actor '+label)
    table=read(base.parent/'ApartmentR23_20261226'/'pass13/bindings.json')
    checkit(slots==table['storage'],'Storage identity')
    checkit(sorted(seats)==sorted(table['rest']),'Rest identity')
    checkit(len(dynamic)==13,'Door and control identity')
    ambient=actors_by_name['AP7_Atmosphere']
    checkit(len(prop(ambient,'devices'))==6 and all(prop(x,'control') and prop(x,'station') for x in prop(ambient,'devices')),'Device endpoints')
    checkit(len(lights(actors_by_name))==58 and all(prop(b,'actor') and all(prop(b,'fixtures'))for b in lights(actors_by_name)),'Lighting groups')
    checkit(abs(prop(actors_by_name['AP6_UDS_Sky'],'Time Of Day')-900.)<.01,'Time')
    for label in table['cables']:
        c=actors_by_name[label].cable_component
        end=(c.get_attached_component() or c).get_world_transform().transform_location(prop(c,'end_location'))
        checkit(math.dist(list(end.to_tuple()),table['cables'][label]['end'])<.1,label+' cable')
    water=actors_by_name['BAY_Water'].static_mesh_component.get_material(0)
    cube=package(L.get_material_instance_texture_parameter_value(water,'BayReflection'))
    checkit(package(water)=='/Game/Props/ApartmentR23/Materials/MI_A23_Sea_F' and cube=='/Game/Props/ApartmentR23/Textures/T_A23_Bay_F','Original water')
    for key,mat in current['materials'].items():
        if key.startswith(out+'/Materials/MI_A26_'):
            if key.endswith('_Imprint'):
                checkit(any(p.endswith('/T_A26_Imprints')for p in mat['samplers']),'Label surface');continue
            inputs=mat['inputs']
            for channel,t in [('NORMAL','_N'),('BASE_COLOR','_BC'),('ROUGHNESS','_ORM'),('METALLIC','_ORM'),('AMBIENT_OCCLUSION','_ORM')]:
                tx=inputs.get(channel,{}).get('textures',[])
                checkit(any(x.endswith(('T_A25_Mill'+t,'T_A26_Mill'+t)) for x in tx),['Sampler',key,channel,tx])
            texture_ids.update(mat['samplers'])
    txsettings={}
    for tex in sorted(texture_ids|{out+'/Textures/T_A26_Contact',out+'/Textures/T_A26_Imprints'}):
        o=load(tex)
        txsettings[tex]=dict(srgb=prop(o,'srgb'),compression=str(prop(o,'compression_settings')))
        checkit(prop(o,'srgb')==tex.endswith(('_BC','_Imprints')),'Colour space '+tex)
    checkit(len(extras)>=30,'R26 mesh inventory')
    # The water, shoreline and four fog volumes are inherited unchanged; no re-bake paths in this release.
    checkit(prev['components'].keys()==current['components'].keys(),'Component inventory drift')
    checkit(sum(a.startswith('A24_Mist_')for a in actors_by_name)==4,'Existing fog volumes')
    deps=resolve();write(folder/'dependencies.json',deps)
    summary=dict(sha=sha(host/scene),seat_table=sha(furniture),missing=deps['missing'],dependencies=deps['count'],issues=issues,
        water=package(water),cube=cube,containers=len(slots),seats=len(seats),doors_and_controls=len(dynamic),cables=len(table['cables']),devices=len(prop(ambient,'devices')),
        lights=len(lights(actors_by_name)),meshes=len(usage),placements=len(extras),three_uvs=all(x['uv']>=3 for x in extras.values()),
        triangles=sum(current['models'][p]['tris'][0] for p in usage),lod_counts=sorted(set(len(x['lods'])for x in extras.values())),materials=len([p for p in current['materials'] if p.startswith(out+'/')]),maps=txsettings,
        original_components=len(prev['components']),game_run=False)
    write(folder/'components.json',extras);write(folder/'checked.json',summary)
    print('AP26 READBACK',len(usage),len(issues),len(deps['missing']),str(issues[:2]),flush=True)
