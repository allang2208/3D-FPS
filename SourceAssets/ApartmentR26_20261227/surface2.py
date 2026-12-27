"""Duplicate the proven R25 atlas graph. Clamp extended IDs to their matching base type and evaluate wear on the original channels."""
from kit import *
def cast(donor,name):
    dst=out+'/Materials/M_A26_'+name
    return load(dst) if E.does_asset_exist(dst) else A.duplicate_asset('M_A26_'+name,out+'/Materials',load('/Game/Props/ApartmentR25/Materials/M_A25_'+donor))
def master(name,donor='Surface',gain=1.,contact=True):
    m=cast(donor,name)
    for n in L.get_material_expressions(m):
        if isinstance(n,u.MaterialExpressionCustom) and 'floor(K.x)' in prop(n,'code'):
            setp(n,code='float id=floor(K.x); if(id>=53.){id=id==53.?20.:id==54.?21.:id==55.?23.:id==56.?6.:id==57.?24.:id==58.?17.:id==59.?22.:23.;} return float2((id+.5)/64.,.5);')
    if contact:
        slab=L.get_material_property_input_node(m,u.MaterialProperty.MP_FRONT_MATERIAL)
        def initial(k):return L.get_material_property_input_node(m,getattr(u.MaterialProperty,'MP_'+k))
        uv=node(m,'TextureCoordinate',coordinate_index=0)
        wear=node(m,'TextureSampleParameter2D',parameter_name='Abrasions',texture=load(out+'/Textures/T_A26_Contact'),sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
        wire(uv,wear,'UVs')
        weight=node(m,'TextureCoordinate',coordinate_index=2)
        sel=node(m,'TextureCoordinate',coordinate_index=1)
        old={s:initial(s) for s in ['BASE_COLOR','ROUGHNESS','METALLIC','NORMAL']}
        color=custom(m,"""float id=floor(K.x);float edge=saturate(F.x);float t=saturate(1.-F.y);
        float coat=(id<11.||id==56.)?1.:0.;float buff=t*(.22+.78*W.g);
        float cut=coat*(.37+.74*edge)*W.r;
        float3 base=C*(1.+.175*(W.b-.5)+.082*edge+.11*coat*buff-.036*t);
        return saturate(base+cut*float3(.106,.125,.145));""",{'K':sel,'F':weight,'C':old['BASE_COLOR'],'W':wear})
        rough=custom(m,'return clamp(R+.116*(W.b-.5)+.12*W.r-.144*W.g*saturate(1.-F.y),.13,.965);',{'R':old['ROUGHNESS'],'F':weight,'W':wear},1)
        metal=custom(m,'return saturate(M*.886+.42*(1.-M)*W.r*F.x*(floor(K.x)<11.?1.:0.));',{'M':old['METALLIC'],'F':weight,'K':sel,'W':wear},1)
        normal=custom(m,'return normalize(float3(N.xy*1.035+float2(-.24,.31)*W.r*F.x,N.z));',{'N':old['NORMAL'],'F':weight,'W':wear})
        for val,pin,tag in [(color,'BaseColor','BASE_COLOR'),(rough,'Roughness','ROUGHNESS'),(metal,'Metallic','METALLIC'),(normal,'Normal','NORMAL')]:
            wire(val,slab,pin)
            if not L.connect_material_property(val,'',getattr(u.MaterialProperty,'MP_'+tag)):raise RuntimeError(tag)
    finish(m)
    return instance(m,'MI_A26_'+name,{'Gain':float(gain)})
