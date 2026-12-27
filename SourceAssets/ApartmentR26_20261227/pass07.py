"""Target mirror-black rings in the entrance shadow, without altering the room light or unrelated finishes."""
from assembly import exchange
from kit import *
def metal_finish():
    key='M_A26_Fittings'
    m=load(out+'/Materials/'+key) if E.does_asset_exist(out+'/Materials/'+key) else A.duplicate_asset(key,out+'/Materials',load(out+'/Materials/M_A26_Service'))
    for n in L.get_material_expressions(m):
        if not isinstance(n,u.MaterialExpressionCustom):continue
        q=prop(n,'code')
        if 'float scuff=' in q:
            setp(n,code=q.split('return saturate(base')[0].split('float nickel=')[0]+"""
            float nickel=(id==5.||id==6.||id==7.||id==10.||id==56.)?1.:0.;
            float brass=(id==8.||id==9.)?1.:0.;
            float3 materialTint=nickel*float3(.189,.199,.207)+brass*float3(.22,.119,.039);
            float patina=(.72+.31*edge+.14*t)*(1.+.44*(W.b-.5)+.48*W.r);
            return saturate(base+materialTint*patina+float3(.88,.925,.99)*scuff);
            """)
        if 'return saturate(M*.886' in q:
            setp(n,code="""float id=floor(K.x);
            float clear=(id>=5.&&id<11.||id==56.)?1.:0.;
            float lacquer=.886-clear*(.264+.09*W.g-.14*F.x);
            return saturate(M*lacquer+.39*(1.-M)*W.r*F.x*clear);""")
    finish(m)
    return instance(m,'MI_A26_Fittings',{'Gain':1.018,'Micro':1.039})
def portable(lookup):
    # The free-running belt is mounted over the stationary treadmill deck. Keep the original deck rubber.
    deck=lookup['AP_Gym_Treadmill'].static_mesh_component
    surface(deck,1,load('/Game/Props/ApartmentR25/Materials/MI_A25_Wrap_Belt'))
    parent=load(out+'/Materials/M_A26_Lacquer')
    unique={};result={}
    # Use this finer surface only on frequently handled materials; leave paper, foliage, food and lights alone.
    use={'Steel':.92,'Titanium':.69,'GraphiteGrip':.78,'Nickel':.91,'Chrome':.69,'Bronze':.59,'Walnut':.35,'Rubber':.61,'Black':.42,'Onyx':.42,'Tan':.46,'Sole':.74,'Leather':.79}
    for name,a in lookup.items():
        if not name.startswith(('BP_','KP_','AP_Living_Magazines','AP_Laundry_Hamper','AP_Bath1_Towels','AP_BathShowerDetails','A23_Archive')):continue
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if not c.static_mesh:continue
            for i in range(c.get_num_materials()):
                donor=c.get_material(i)
                path=package(donor) or ''
                if '/MI_A25_Wrap_' not in path:continue
                tag=path.split('Wrap_')[-1]
                if tag not in use:continue
                if tag not in unique:
                    nm='MI_A26_Home_'+tag
                    mat=load(out+'/Materials/'+nm) if E.does_asset_exist(out+'/Materials/'+nm) else A.duplicate_asset(nm,out+'/Materials',donor)
                    L.set_material_instance_parent(mat,parent)
                    L.set_material_instance_scalar_parameter_value(mat,'Touch',use[tag]);L.update_material_instance(mat)
                    save(mat);unique[tag]=mat
                surface(c,i,unique[tag]);result.setdefault(name,[]).append(tag)
    return result
def apply(w,lookup):
    metal=metal_finish()
    def select(k):return metal if k=='Surface' else material('Folia' if k=='Petals' else k)
    parts=exchange(lookup,'Tailor',{'CaneFinish':'A25_Umbrellas'},select)
    parts.update(exchange(lookup,'Link',{'HallTable':'A24_EntryTray'},select))
    return dict(parts=parts,handled=portable(lookup))
def after_load(w):
    from readback import check
    check(w,base/'pass07')
