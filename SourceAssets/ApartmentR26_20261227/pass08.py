"""Broken brushed surfaces under the clear coat. Compare these at the original EV before release."""
from kit import *
from assembly import exchange
def patina():
    key='M_A26_Alloy'
    m=load(out+'/Materials/'+key) if E.does_asset_exist(out+'/Materials/'+key) else A.duplicate_asset(key,out+'/Materials',load(out+'/Materials/M_A26_Service'))
    # Remap the oxide and clear lacquer only at the metal IDs. Keep black polymers and fabrics separate.
    for n in L.get_material_expressions(m):
        if not isinstance(n,u.MaterialExpressionCustom):continue
        q=prop(n,'code')
        if 'float scuff=' in q:
            setp(n,code=q.split('return saturate(base')[0].split('float plated=')[0]+"""
            float plated=(id==5.||id==6.||id==7.||id==10.||id==56.)?1.:0.;
            float bronze=(id==8.||id==9.)?1.:0.;
            float3 tint=plated*float3(.44,.472,.495)+bronze*float3(.532,.283,.083);
            float ox=clamp(.57+.27*W.b+.16*edge+.15*t+.14*W.g,.51,1.16);
            float3 under=lerp(base,tint*ox,(plated+bronze)*.71);
            return saturate(under+float3(.95,.97,1.)*scuff*(.81+1.13*edge));
            """)
        if 'return saturate(M*.886' in q:
            setp(n,code="""float id=floor(K.x);
            float clear=((id>=5.&&id<11.)||id==56.)?1.:0.;
            return lerp(M*.886,clamp(.328+.147*W.b+.327*W.r*F.x,.25,.82),clear);""")
        if 'return clamp(R+.159' in q:
            setp(n,code='return clamp(R+.135*(W.b-.5)+.13*W.r-.164*W.g*saturate(1.-F.y),.267,.937);')
    finish(m)
    return instance(m,'MI_A26_Alloy',{'Gain':1.018,'Micro':1.03})
def apply(w,lookup):
    pat=patina()
    a=exchange(lookup,'Handfold',{'Exercise':'A24_Exercise','Laundry':'A24_Laundry'},lambda k:pat if k=='Surface' else material(k))
    varied=['A24_EntryTray','A25_Umbrellas','AP_Gym_Weights','A25_Selector','A25_Flywheel','A25_Stride','A25_BenchWorks']
    for name in varied:
        c=lookup[name].static_mesh_component
        assert package(c.get_material(0)).endswith(('_Fittings','_Service','_Alloy'))
        surface(c,0,pat)
    return dict(part=a,finish=varied)
def after_load(w):
    from readback import check
    check(w,base/'pass08')
