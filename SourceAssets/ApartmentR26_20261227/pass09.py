"""Separate warm entry hardware and darker workout-machine finishes. Preserve every trial under its own packages."""
from kit import *
from assembly import exchange,replace_keep
def aged(name,entry):
    key='M_A26_'+name
    m=load(out+'/Materials/'+key) if E.does_asset_exist(out+'/Materials/'+key) else A.duplicate_asset(key,out+'/Materials',load(out+'/Materials/M_A26_Alloy'))
    for n in L.get_material_expressions(m):
        if not isinstance(n,u.MaterialExpressionCustom):continue
        q=prop(n,'code')
        if 'float plated=' in q:
            setp(n,code=q.split('float3 tint=')[0]+"""
            float3 tint=plated*float3(.318,.346,.377)+bronze*float3(.416,.213,.062);
            float ox=clamp(.45+.37*W.b+.23*edge+.154*t+.132*W.g,.46,1.17);
            float bright=(id==6.||id==10.)?.54:1.;
            float3 under=lerp(base,tint*ox*bright,(plated+bronze)*BLEND);
            float contact=(plated+bronze)*(.11*edge+.095*t)*W.g;
            return saturate(under*(1.+contact)+float3(.86,.92,.96)*scuff*(.68+.84*edge));
            """.replace('BLEND','.585' if entry else '.252'))
        if 'float clear=' in q:
            setp(n,code="""float id=floor(K.x);
            float clear=((id>=5.&&id<11.)||id==56.)?1.:0.;
            return lerp(M*.886,clamp(LEVEL+.185*W.b+.249*W.r*F.x-.042*W.g,.34,.936),clear);""".replace('LEVEL','.51' if entry else '.685'))
    finish(m)
    return instance(m,'MI_A26_'+name,{'Gain':1.022,'Micro':1.048})
def resolved(a,mi):
    # Use the final material as the asset default too. No intermediate finish dependencies in the release.
    old=a.static_mesh_component.static_mesh
    key=old.get_name()
    path=out+'/Mounted/'+key
    new=load(path) if E.does_asset_exist(path) else A.duplicate_asset(key,out+'/Mounted',old)
    slots=list(prop(new,'static_materials'));slot=slots[0]
    assert str(slot.material_slot_name).startswith('Surface')
    slot.material_interface=mi;slots[0]=slot;setp(new,static_materials=slots);save(new)
    replace_keep(a,new)
    return package(new)
def apply(w,lookup):
    nick=aged('NickelSilver',True);burnish=aged('Burnished',False)
    ids={'BenchWorks':'A25_BenchWorks','Flywheel':'A25_Flywheel','Stride':'A25_Stride'}
    obj=exchange(lookup,'Welt',ids,lambda k:burnish if k=='Surface' else material(k))
    obj.update(exchange(lookup,'Welt',{'CaneFinish':'A25_Umbrellas'},lambda k:nick if k=='Surface' else material(k)))
    for k in ['A24_EntryTray','AP_Gym_Weights','A25_Selector','A24_Exercise','A24_Laundry']:
        obj[k]=resolved(lookup[k],nick if k=='A24_EntryTray' else burnish)
    return dict(objects=obj)
def after_load(w):
    from readback import check
    check(w,base/'pass09')
