"""Aerial perspective, edge of the ferry docks, local skylight response of the original dynamic water."""
from harbor import *
def ridge():
    m=startmat('M_A23_InlandHaze')
    code="""
    float3 q=P*.01;
    float t=saturate((q.z-75.)/510.);
    float night=1.-smoothstep(-.08,.12,Sun.z);
    float fold=dot(normalize(N),normalize(float3(-.65,-.3,.52)));
    float wind=sin(q.x*.008+q.z*.016)+.6*cos(q.x*.026+.008*q.z);
    float fog=1.-smoothstep(29.,325.,q.z+22.*wind);
    float3 haze=lerp(float3(.048,.071,.118),float3(.076,.122,.196),Back);
    float3 shade=lerp(float3(.019,.033,.072),float3(.046,.078,.131),Back)*(1.+.2*fold+.065*wind);
    float3 face=lerp(shade,haze,.79*fog);
    return face*clamp(Eye,.004,10.)*lerp(2.3,.83,night);
    """
    v=custom(m,code,{'P':node(m,'WorldPosition'),'N':node(m,'PixelNormalWS'),'Sun':node(m,'SkyAtmosphereLightDirection',light_index=0),'Eye':node(m,'EyeAdaptationInverse'),'Back':param(m,'Back',0.)})
    unlit(m,v)
    for key,value in [('HillFront',0.),('HillBack',1.)]:instance(m,'MI_A23_'+key,{'Back':value})
    instance(load(out+'/Materials/M_A23_Waterfront'),'MI_A23_Inland',{'Gain':.285,'Role':1.,'Public':0.},{'Hue':(.75,.85,1.)})
def optics(lookup):
    # Older high-rises use another master. Preserve its occupancy, random seed and day/night parameters.
    pairs={};slots=0
    for label,a in lookup.items():
        if not label.startswith(('EX25_BAY_','BAY_City_')):continue
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if not c.static_mesh:continue
            for i in range(c.get_num_materials()):
                m=c.get_material(i);p=package(m) or ''
                if p.startswith(out+'/Materials/MI_A23_Occupied_'):
                    # Keep all sections of the same pane family consistent.
                    scale=.37
                    family=int(scale*100)
                    target=p+str(family)
                    if target not in pairs:pairs[target]=instance(prop(m,'parent'),'MI_A23_Dock_'+hashlib.sha1(target.encode()).hexdigest()[:12],{'Exposure':scale,'AmountOff':.665})
                elif p.startswith('/Game/Props/ApartmentR22/District/'):
                    target=p
                    if target not in pairs:pairs[target]=instance(m,'MI_A23_Quayside_'+hashlib.sha1(target.encode()).hexdigest()[:12],{'WindowGain':.51})
                else:continue
                surface(c,i,pairs[target]);slots+=1
    return slots
def inlet(lookup):
    c=lookup['BAY_Water'].static_mesh_component
    inst=c.get_material(0)
    master=prop(inst,'parent')
    while isinstance(master,u.MaterialInstanceConstant):master=prop(master,'parent')
    if not package(inst).startswith(out+'/Materials/MI_A23_Sea_D'):raise RuntimeError('Unexpected water instance')
    name='M_A23_InletWater'
    m=load(out+'/Materials/'+name) if E.does_asset_exist(out+'/Materials/'+name) else A.duplicate_asset(name,out+'/Materials',master)
    key=0
    for n in L.get_material_expressions(m):
        if isinstance(n,u.MaterialExpressionTextureSampleParameterCube) and str(prop(n,'parameter_name'))=='BayReflection':
            setp(n,texture=L.get_material_instance_texture_parameter_value(inst,'BayReflection'))
        if not isinstance(n,u.MaterialExpressionCustom):continue
        code=prop(n,'code')
        if 'min(City,float3(2,2,2))' in code or 'Inlet iris' in code:
            # Use actual animated normal slopes for the sky response and soften isolated high-energy samples.
            setp(n,code="""
            // Inlet iris
            float3 nn=normalize(N);
            float3 view=normalize(Cam-P);
            float nv=saturate(dot(nn,view));
            float f=.02037+.97963*pow(1.-nv,5.);
            float sky=pow(1.-saturate(view.z),2.);
            float ripple=clamp(1.+dot(nn.xy,float2(1.8,-6.5)),.33,1.83);
            float3 dome=lerp(float3(.00031,.000535,.00078),float3(.00067,.00103,.00148),sky)*ripple;
            float3 city=min(City,float3(2,2,2));
            return Night*(city*(.026+.135*f)+dome*(.51+.38*f));
            """);key+=1
        elif code.startswith('float3 r=reflect(normalize(P-Cam),normalize(N))') or 'Inlet plane' in code:
            setp(n,code="""// Inlet plane
            float3 n=normalize(float3(N.x*.58,N.y*.86,N.z));
            return reflect(normalize(P-Cam),n);
            """);key+=1
    if key!=2:raise RuntimeError(('Inlet optical inputs',key))
    finish(m)
    L.set_material_instance_parent(inst,m)
    for k,x in {'AdReflectionGain':.42,'BeamReflectionGain':.55,'ReflectionBlur':.014,'ReflectionNormalWeight':.78}.items():L.set_material_instance_scalar_parameter_value(inst,k,x)
    L.update_material_instance(inst);save(inst)
    return package(m)
def apply(w,lookup):
    if read(base/'pass10/done.json')['map']!=sha(host/scene):raise RuntimeError('Previous round unfinished')
    ridge()
    for k,row in read(base/'Inlet/meshes.json').items():attach(lookup,'Harbor_'+k,import_part('Inlet',k,row),coast=True)
    # Original levels remain in R22/R23. Copy-on-write materials keep the previous reflection source intact.
    n=optics(lookup)
    outp=bake(w,lookup,'D')
    write(base/'pass11/tailored.json',read(base/'pass10/tailored.json'))
    return dict(slots=n,reflection=outp,master=inlet(lookup))
def after_load(w):
    from readback import check
    check(w,base/'pass11')
