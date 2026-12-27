"""Install fitted apparatus using the original actor transforms. The moving belt and training UIs keep their device parameters."""
from assembly import *
def apply(w,lookup):
    owner=lookup['AP_ResidentialDetails']
    component=owner.static_mesh_component
    oldmats=[component.get_material(j)for j in range(component.get_num_materials())]
    repaired=import_part('Power','FixedTerminal',read(base/'Power/meshes.json')['FixedTerminal'],lambda k:oldmats[int(k[4:])])
    replace_keep(owner,repaired)
    ls=lights(lookup)
    for binding in ls:
        source=prop(binding,'actor')
        name=source.get_actor_label()
        if name.startswith('AP_Light_Gym_') or name in ['A23_Bounce_Gym','A23_Light_GymDetail']:
            c=source.get_component_by_class(u.LightComponent);source.modify();c.modify()
            gain=1.23 if name.startswith('AP_Light_Gym_') else 1.51
            level=prop(binding,'base_intensity')*gain
            setp(binding,base_intensity=level);c.set_intensity(level)
            if name=='A23_Light_GymDetail':setp(c,specular_scale=.42)
    commit_lights(lookup,ls)
    rows=read(base/'Club/meshes.json')
    objs={key:import_part('Club',key,row,assign,True) for key,row in rows.items()}
    replace_keep(lookup['AP_Gym_Weights'],objs['Weights'])
    replace_keep(lookup['A24_Exercise'],objs['Exercise'])
    for key,source in [('Selector','AP_Gym_CableTrainer'),('BenchWorks','AP_Gym_Bench'),('Stride','AP_Gym_Treadmill'),('Flywheel','AP_Gym_Rower')]:
        overlay(lookup,key,source,objs[key])
    swaps={
    'AP_Gym_Bench':{0:'Black',1:'Rubber',2:'Steel',3:'Graphite',4:'Seat',5:'Seam',6:'Paper'},
    'AP_Gym_CableTrainer':{0:'GraphiteGrip',1:'Graphite',2:'Chrome',3:'Paper',5:'Rubber'},
    'AP_Gym_Rower':{0:'Onyx',1:'Rubber',2:'Titanium',3:'Leather',4:'Teal'},
    'AP_Gym_Treadmill':{0:'Graphite',1:'Belt',2:'Black',3:'Titanium',7:'Bone',9:'GraphiteGrip'},
    'AP7_WeightMarks':{0:'Paper'},
    'AC_Hardware_GymRouting_AP_Gym_Treadmill':{0:'Graphite',1:'Sole'},
    'AP_Gym_Floor':{0:'Mat'},
    'AP_Gym_Fixtures':{0:'Black',4:'Paper',5:'Graphite'},
    'AP_Living_Magazines':{0:'Paper',1:'Ocean',2:'Tan'},
    'AP_Laundry_Hamper':{0:'Onyx',1:'Titanium',2:'Terry',3:'Baltic'},
    'AP_Bath1_Towels':{0:'Chrome',1:'Nickel',2:'Terry',3:'Herring'},
    'AP_Balcony_Table':{0:'Charcoal',1:'Graphite',2:'Tan'},
    'AP_BathShowerDetails':{0:'Chrome',1:'Sole',2:'Charcoal',3:'Celadon',4:'Onyx'},
    'BP_BedsideTray':{0:'Walnut',1:'Sole',2:'Black',3:'Ink',5:'Bronze',6:'Paper',7:'Titanium'},
    'BP_BedsideBooks':{0:'Bone',1:'Ocean',2:'Trim',3:'Paper',4:'Bronze',5:'Clay'},
    'BP_Slippers':{0:'Rubber',1:'Terry',2:'Baltic',3:'Tan'},
    'BP_BenchFoldedLinen':{0:'Sateen',1:'Herring'},
    'BP_LaundryBasket':{0:'Herring',1:'Walnut',2:'Black',3:'Rubber',4:'Terry'},
    'BP_WallShelf':{0:'Onyx',1:'Titanium',2:'Oak',3:'Bone',4:'Ocean',5:'Herring',6:'Paper',7:'Bronze',8:'Tan',9:'Celadon',10:'Clay',11:'Soil',12:'Walnut',13:'Fern',14:'Ink'},
    'BP_DeskLife':{0:'Paper',1:'Ocean',2:'Herring',3:'Bone',4:'Bronze',5:'Saddle',6:'Clay',7:'Graphite',8:'Oak',9:'Ink'},
    'BP_Headphones':{0:'Black',1:'Nickel',2:'Walnut',3:'Leather',4:'Bronze',5:'Ink'},
    'KP_Sink':{0:'Steel',1:'Graphite',2:'Sole',3:'Chalk',4:'Terry'},
    'KP_UtilityRail':{0:'Nickel',1:'Graphite'},
    'KP_Prep':{0:'Birch',1:'Chrome',2:'Onyx',3:'Clay',4:'Soil',5:'Fern',7:'Ochre'},
    'KP_Dishes':{0:'Titanium',1:'Chalk',2:'Steel'}}
    for k in ['BP_ReadingFixture_Left','BP_ReadingFixture_Right']:swaps[k]={0:'Onyx',1:'Bronze',3:'Nickel'}
    for k in ['A23_Archive0','A23_Archive1','A23_Archive2']:swaps[k]=swaps['BP_WallShelf']
    for name,idx in swaps.items():wrap(lookup[name],idx)
    for k in ['AP_Container_Gym_Locker']+['AP_Container_Entry_Storage_'+str(i)for i in range(1,4)]:
        a=lookup[k]
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if not c.static_mesh:continue
            for j in range(c.get_num_materials()):
                p=package(c.get_material(j))
                if p.endswith('Graphite'):surface(c,j,specific('Onyx' if j==0 else 'Graphite'))
                if p.endswith('Titanium'):surface(c,j,specific('Nickel'))
                if p.endswith('Felt'):surface(c,j,specific('Rubber'))
    write(base/'retained_surfaces.json',swaps)
    return dict(objects={k:package(o) for k,o in objs.items()},preserved_bindings=len(swaps))
