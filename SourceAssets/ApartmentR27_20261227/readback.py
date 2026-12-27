"""Compare loaded R27 packages, assignments and physical interfaces with the published R26 reference."""
from audit import *
from collections import Counter
import math
def check(w,folder):
    reg=u.AssetRegistryHelpers.get_asset_registry()
    reg.scan_paths_synchronous([out,'/Game/GameMaps'],force_rescan=True)
    catalog(w,folder/'r27_audit.json')
    prev=read(base.parent/old.name/'pass09/r26_audit.json')
    current=read(folder/'r27_audit.json')
    lookup={a.get_actor_label():a for a in actors(w)}
    failures=[];updated={};managed={};total=[0]*4;prior_triangle=[0]*4
    def verify(ok,why):
        if not ok:failures.append(why)
    verify(set(prev['components'])==set(current['components']),'Component list')
    for key,row in current['components'].items():
        o=prev['components'][key]
        label=row['label']
        for p in ['profile','mode','hidden','hulls']:
            verify(o[p]==row[p],label+' '+p)
        verify(all(math.dist(a,b)<.01 for a,b in zip(o['transform'],row['transform'])),label+' pose')
        verify(len(o['materials'])==len(row['materials']),label+' slots')
        for idx,m in enumerate(row['materials']):
            if m==o['materials'][idx]:continue
            verify(m.startswith(out+'/Materials/MI_A27_'),label+' unexpected material '+str(idx))
            updated.setdefault(label,[]).append([idx,o['materials'][idx],m])
        if o['mesh']!=row['mesh']:
            m=current['models'][row['mesh']];p=prev['models'][o['mesh']]
            verify(label in ['A24_Laundry','A24_Exercise']and m['uv']==3 and len(m['tris'])==4 and min(m['tris'])>0 and len(p['slots'])==len(m['slots']),label+' mesh')
            managed[label]=dict(path=row['mesh'],before=p['tris'],after=m['tris'],channels=m['uv'])
            total=[x+y for x,y in zip(total,m['tris'])]
            prior_triangle=[x+y for x,y in zip(prior_triangle,p['tris'])]
    verify(len(managed)==2,'Two hero groups')
    textures=set()
    for p,mat in current['materials'].items():
        if not p.startswith(out+'/'):continue
        inputs=mat['inputs']
        for k,suffix in [('NORMAL','Yarn_N'),('ROUGHNESS','Yarn_Masks'),('BASE_COLOR','Yarn_Masks')]:
            verify(any(x.endswith(suffix)for x in inputs.get(k,{}).get('textures',[])),[p,k])
        verify(not any(x.endswith('T_ConcreteRough_01_N') for x in mat['samplers']),'Grout '+p)
        textures.update(v for v in mat['samplers'] if v.startswith(out+'/'))
    tx={}
    for p in textures:
        obj=load(p)
        tx[p]=dict(linear=not prop(obj,'srgb'),streaming=not prop(obj,'never_stream'),format=str(prop(obj,'compression_settings')))
        verify(tx[p]['linear'] and tx[p]['streaming'],'Sampling '+p)
    verify(len(tx)==2,'Microtexture count')
    zone=lookup['A23_Adaptation'];settings=prop(zone,'settings')
    pp=[package(prop(v,'object'))for v in prop(prop(settings,'weighted_blendables'),'array')]
    verify(pp==[out+'/Materials/MI_A27_QuietInterior'] and not prop(zone,'unbound'),'Indoor volume')
    atmosphere=lookup['AP7_Atmosphere']
    bindings=prop(atmosphere,'lights')
    verify(len(bindings)==58 and all(prop(x,'actor')and all(z for z in prop(x,'fixtures'))for x in bindings),'Light groups')
    controls=prop(atmosphere,'devices')
    verify(len(controls)==6 and all(prop(x,'control')and prop(x,'station')for x in controls),'Devices')
    light_data=read(base/'lighting.json')
    changed_lights={}
    for name,info in light_data.items():
        if 'props'not in info:continue
        obj=lookup[name]
        c=obj.get_component_by_class(u.LightComponent)
        if name=='AP6_UDS_Sky':
            # A UDS actor has Sun, Moon and a skylight. Component enumeration order is not stable across map reloads.
            sun={v['name']:v for v in read(reviews/'pass00/scene.json')['original_sky']['suns']}
            directionals={k.get_name():k for k in obj.get_components_by_class(u.DirectionalLightComponent)}
            verify(sun.keys()==directionals.keys(),'Sun and Moon inventory')
            for tag,src in sun.items():
                verify(prop(directionals[tag],'intensity')==src['intensity'] and prop(directionals[tag],'visible')==src['visible'],tag+' state')
            c=min(directionals.values(),key=lambda v:math.dist(v.get_world_location().to_tuple(),info['loc']))
        baseline=info['props']
        for field in ('cast_shadows','intensity','attenuation_radius'):
            verify(baseline[field]==prop(c,field),name+' '+field)
        adjustments={k:prop(c,k)for k in ['source_width','source_height','specular_scale']if prop(c,k)!=baseline[k]}
        if adjustments:changed_lights[name]=adjustments
    water=lookup['BAY_Water'].static_mesh_component.get_material(0)
    cube=package(L.get_material_instance_texture_parameter_value(water,'BayReflection'))
    verify(package(water)=='/Game/Props/ApartmentR23/Materials/MI_A23_Sea_F' and cube=='/Game/Props/ApartmentR23/Textures/T_A23_Bay_F','Sea')
    verify(abs(prop(lookup['AP6_UDS_Sky'],'Time Of Day')-900.)<.01,'Time')
    verify(sum(label.startswith('A24_Mist_')for label in lookup)==4,'Atmosphere')
    furniture=project/'Content/ColdSteelData/apartment_furniture_rest.json'
    deps=resolve();write(folder/'dependencies.json',deps)
    summary=dict(sha=sha(host/scene),seat_table=sha(furniture),water=package(water),cube=cube,missing=deps['missing'],dependencies=deps['count'],issues=failures,actors=len(updated),component_count=len(prev['components']),material_slots=sum(len(ms)for ms in updated.values()),meshes=managed,lights=len(bindings),retuned=len(changed_lights),post=pp,textures=tx,lod0_to_3=total,original_lod0_to_3=prior_triangle,game_run=False)
    write(folder/'checked.json',summary);write(folder/'bindings.json',dict(materials=updated,lighting=changed_lights))
    print('AP27 READBACK',len(updated),len(failures),str(failures[:3]),len(deps['missing']),flush=True)
