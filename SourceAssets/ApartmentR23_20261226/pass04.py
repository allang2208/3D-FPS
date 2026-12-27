from finish_lighting import *
from finish23 import *
def replacement(label,oldp):
    name=oldp.split('/')[-1]
    if 'Chalk' in name:return 'Mineral'
    if 'Vein' in name and 'Monolith' not in label and label not in ('AP_Living_CoffeeTable','KP_Counter','AP_Bath1_VanityTop','A23_MediaJoinery'):return 'Slate'
    if 'Tile' in name:return 'Limestone'
    if 'Oak' in name and label.startswith(('A23_','AP_Bed','AP_Container_')):return 'Smoked'
    if 'Parquet' in name:return 'FloorOak'
    if 'Vein' in name:return 'Nero'
    return ''
def apply(w,lookup):
    grade(lookup)
    SURF.update({
        'Mineral':('Wall',(.199,.201,.198),.71,.2,.62,.8,0),
        'Slate':('Stone',(.105,.121,.137),1.91,.35,.36,.55,.13),
        'Limestone':('Stone',(.265,.254,.229),1.09,.36,.33,.5,0),
        'Smoked':('Oak',(.098,.068,.052),1.48,.61,.35,.56,0),
        'FloorOak':('Oak',(.072,.059,.05),1.5,.36,.34,.52,0),
        'Nero':('Stone',(.061,.052,.047),1.97,.31,.19,.36,0)})
    for name in ['Mineral','Slate','Limestone','Smoked','FloorOak','Nero']:
        m=produce(name);instance(m,'MI_A23_'+name)
    count=0;cache={}
    for label,a in lookup.items():
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if not c.static_mesh or not package(c.static_mesh).startswith(('/Game/Props/ApartmentR22/','/Game/Props/ApartmentR23/')):continue
            for i in range(c.get_num_materials()):
                p=package(c.get_material(i)) or ''
                if not p.startswith(out):continue
                to=replacement(label,p)
                if to:
                    size=sorted(c.get_world_transform().scale3d.to_tuple())[1]
                    if to=='FloorOak':size=1.41
                    name='MI_A23_'+to+'_'+str(round(size*100))
                    if name not in cache:cache[name]=instance(material(to),name,{'Density':size/SURF[to][2]}) if abs(size-1.)>.001 else material(to)
                    surface(c,i,cache[name]);count+=1
    write(base/'pass04/cables.json',cable_data(lookup))
    return dict(slots=count,lights=suit(lookup))
