from kit import *
import importlib,blocks
from glazing import copy
importlib.reload(blocks)
def apply(w,lookup):
    meshes=blocks.mount(lookup,'Access')
    plants=blocks.put_trees(lookup,read(base/'Access/flowerbeds.json'),base/'pass04/scope.json')
    changes={};descriptors={};memo={}
    for label,a in lookup.items():
        if not (label=='SC09_ThreeBuildings' or label.startswith('SC09_Lamp_')):continue
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if not c.static_mesh:continue
            for i in range(c.get_num_materials()):
                src=c.get_material(i);path=package(src) or ''
                if not any(q in path for q in ['M_PropNeon_signCafe','SM_StreetLamp_B_Element0','Prop_Lamp_Wall_A01']):continue
                if not isinstance(src,u.MaterialInstanceConstant):continue
                if path not in descriptors:
                    params={str(p):L.get_material_instance_scalar_parameter_value(src,p) for p in L.get_scalar_parameter_names(src)}
                    values={str(k):list(L.get_material_instance_vector_parameter_value(src,k).to_tuple()) for k in L.get_vector_parameter_names(src)}
                    descriptors[path]=dict(params=params,colors=values)
                    edits={k:min(v*.24,3.5) for k,v in params.items() if ('emiss' in k.lower() or 'bulb' in k.lower()) and v>6.}
                    if edits:
                        mi=copy(src,'MI_A29_Fixture_'+str(len(memo)))
                        for k,v in edits.items():L.set_material_instance_scalar_parameter_value(mi,k,float(v))
                        L.update_material_instance(mi);save(mi);memo[path]=mi
                if path in memo:
                    surface(c,i,memo[path]);changes.setdefault(compid(a,c),[]).append([i,path,package(memo[path])])
    write(base/'fixtures.json',descriptors)
    return dict(meshes=meshes,plants=plants,fixtures=changes)
def after_load(w):
    from measure import survey
    survey(w,base/'pass05/scope.json')
