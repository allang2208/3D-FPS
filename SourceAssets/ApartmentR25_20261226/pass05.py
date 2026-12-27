"""Resolve the lettering and supporting hardware exposed by the first close pass."""
from assembly import *
def apply(w,lookup):
    ids={'Weights':'AP_Gym_Weights','BenchWorks':'A25_BenchWorks','Stride':'A25_Stride','Selector':'A25_Selector'}
    placed={}
    for key,row in read(base/'GymRevision/meshes.json').items():
        m=import_part('GymRevision',key,row,assign,True)
        replace_keep(lookup[ids[key]],m)
        placed[ids[key]]=package(m)
    for key,row in read(base/'Final/meshes.json').items():
        m=import_part('Final',key,row,assign,True)
        if key=='VanityInsert':
            a=attach(lookup,'VanityInsert',m)
            setp(a.static_mesh_component,ld_max_draw_distance=2250.)
        else:
            a=lookup['A24_Fruit' if key=='Season' else 'A25_Umbrellas']
            replace_keep(a,m)
        placed[a.get_actor_label()]=package(m)
    # Keep polished hardware readable under the existing ceiling lights in both exposure modes.
    parent=load(out+'/Materials/M_A25_Surface')
    name='M_A25_Accessories'
    m=A.duplicate_asset(name,out+'/Materials',parent) if not E.does_asset_exist(out+'/Materials/'+name) else load(out+'/Materials/'+name)
    for n in L.get_material_expressions(m):
        if isinstance(n,u.MaterialExpressionCustom) and prop(n,'code')=='return O.b;':
            setp(n,code='return saturate(O.b*.87);')
    finish(m)
    instance(m,'MI_A25_Accessories',{'Gain':.93,'Micro':.91})
    for label in ['A25_Umbrellas','A24_EntryTray','A25_BenchWorks','A25_Stride','A25_Selector','AP_Gym_Weights','A25_Flywheel','A24_Exercise']:
        materials_by_role(lookup[label],{'Surface':'Accessories'})
    return dict(fitted=placed)
def after_load(w):
    from readback import check
    check(w,base/'pass05')
