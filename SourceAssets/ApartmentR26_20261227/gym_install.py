"""Keep all exercised equipment and control actors. Replace only their visible surfaces and detail assemblies."""
from assembly import exchange
from finishes import *
def apply(w,lookup):
    parts=exchange(lookup,'Club',{'BenchWorks':'A25_BenchWorks','Selector':'A25_Selector','Exercise':'A24_Exercise','Weights':'AP_Gym_Weights','Flywheel':'A25_Flywheel','Stride':'A25_Stride'})
    panel=instance(load(out+'/Materials/M_A26_Surface'),'MI_A26_Gym',{'Gain':1.085,'Polish':1.31,'Micro':1.093})
    for k in parts:materials_by_role(lookup[k],{'Surface':'Gym'})
    # Keep original UI, controls, device state and seat profiles bound on the original machine meshes.
    touched={}
    for name,actor in lookup.items():
        if not (name.startswith(('AP_Gym_', 'AP_Container_Gym_', 'AP7_WeightMarks','AC_Hardware_Gym'))):continue
        for c in actor.get_components_by_class(u.StaticMeshComponent):
            if not c.static_mesh:continue
            for j in range(c.get_num_materials()):
                p=package(c.get_material(j)) or ''
                if '/MI_A25_Wrap_' not in p:continue
                role=p.split('MI_A25_Wrap_')[-1]
                if name=='AP_Gym_Treadmill' and role=='Graphite':role='Onyx'
                if name=='AP_Gym_CableTrainer' and role=='GraphiteGrip':role='Graphite'
                surface(c,j,specific(role))
                touched.setdefault(name,[]).append([j,role])
    belt(lookup)
    write(base/'gym_surfaces.json',touched)
    return dict(parts=parts,roles=len(touched))
