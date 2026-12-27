from blocks import *
def apply(w,lookup):
    row=read(base/'Inland/meshes.json')['RailYard']
    m=ingest('Inland',base/'Inland'/row['file'],row['name'],{'District':load(out+'/Materials/MI_A29_Bays')})
    a=decoration('RailYard',m,row['location'],row['limit'])
    lights=read(base/'pass05/saved.json')['edit']['fixtures']
    change={}
    for key,assign in lights.items():
        if not any('StreetLamp_B' in q[1] for q in assign):continue
        for _,donor,p in assign:
            if p in change:continue
            v=load(p)
            L.set_material_instance_scalar_parameter_value(v,'Emissive Amount',.338)
            L.update_material_instance(v);save(v);change[p]=.338
    return dict(backing=package(m),streetlights=change)
def after_load(w):
    from measure import survey
    survey(w,base/'pass07/scope.json')
