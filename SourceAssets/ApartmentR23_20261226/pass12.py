"""Let the ridges dim with exterior light when viewed from lit rooms."""
from harbor import *
def atmosphere():
    m=startmat('M_A23_SoundRidges')
    code="""
    struct Hills {
        float hash2(float2 p) {
            float3 q=frac(p.xyx*float3(.1031,.1030,.0973));
            q+=dot(q,q.yzx+33.33); return frac((q.x+q.y)*q.z);
        }
        float field(float2 p) {
            float2 i=floor(p),f=frac(p);f=f*f*(3.-2.*f);
            return lerp(lerp(hash2(i),hash2(i+float2(1,0)),f.x),
                        lerp(hash2(i+float2(0,1)),hash2(i+1.),f.x),f.y);
        }
    }; Hills hill;
    float3 q=P*.01;
    float2 st=float2(q.x+.33*q.z,q.z*.65+q.y*.1);
    float ridges=hill.field(st*.012)+.53*hill.field(st*.031)+.25*hill.field(st*.078);
    float cover=smoothstep(.29,.96,ridges);
    float shade=.74+.28*cover+.21*dot(normalize(N),normalize(float3(-.65,-.3,.52)));
    float atmosphere=1.-smoothstep(38.,472.,q.z+92.*(ridges-.75));
    float veil=smoothstep(.42,.84,hill.field(float2(q.x*.0024,q.z*.026)))*atmosphere;
    float3 blue=lerp(float3(.022,.041,.083),float3(.049,.079,.148),Back)*shade;
    float3 mist=lerp(float3(.065,.097,.155),float3(.115,.172,.278),Back);
    float3 hillside=lerp(blue,mist,saturate(.63*atmosphere+.48*veil));
    float day=smoothstep(-.08,.12,Sun.z);
    // Night uses constant scene radiance. Do not brighten the horizon for the interior camera.
    return hillside*lerp(.0104,2.*clamp(Eye,.04,10.),day);
    """
    v=custom(m,code,{'P':node(m,'WorldPosition'),'N':node(m,'PixelNormalWS'),'Sun':node(m,'SkyAtmosphereLightDirection',light_index=0),'Eye':node(m,'EyeAdaptationInverse'),'Back':param(m,'Back',0.)})
    unlit(m,v)
    for key,value in [('Hillside',0.),('Headland',1.)]:instance(m,'MI_A23_'+key,{'Back':value})
def align_water(lookup,version='E'):
    c=lookup['BAY_Water'].static_mesh_component
    mi=c.get_material(0)
    if not package(mi).endswith('/MI_A23_Sea_'+version):raise RuntimeError('Unscoped water instance')
    src=prop(mi,'parent')
    key='M_A23_Marine'+('' if version=='E' else version)
    m=load(out+'/Materials/'+key) if E.does_asset_exist(out+'/Materials/'+key) else A.duplicate_asset(key,out+'/Materials',src)
    cube=load(out+'/Textures/T_A23_Bay_'+version)
    for n in L.get_material_expressions(m):
        if isinstance(n,u.MaterialExpressionTextureSampleParameterCube) and str(prop(n,'parameter_name'))=='BayReflection':setp(n,texture=cube)
        if isinstance(n,u.MaterialExpressionCustom) and 'Inlet iris' in prop(n,'code'):
            code=prop(n,'code')
            code=code.replace('city*(.026+.135*f)+dome*(.51+.38*f)','city*(.038+.161*f)+dome*(1.95+1.36*f)')
            setp(n,code=code)
    finish(m)
    L.set_material_instance_parent(mi,m)
    L.set_material_instance_texture_parameter_value(mi,'BayReflection',cube)
    L.update_material_instance(mi);save(mi)
def apply(w,lookup):
    if read(base/'pass11/done.json')['map']!=sha(host/scene):raise RuntimeError('Previous round unfinished')
    atmosphere()
    for k,n in enumerate(['Hillside','Headland']):
        a=lookup['A23_Harbor_Ridge'+str(k)]
        surface(a.static_mesh_component,0,material(n))
        move(a,scale=(1.,1.,.79))
    # Persist the usage bits that UE previously set at load. Do not touch shared donor assets.
    masters=set()
    for role in ['Azure','Gallery','Haze','Honey','Ivory_150','Mineral_150','Slate_150','Silver','Steelwork']:
        m=material(role)
        while isinstance(m,u.MaterialInstanceConstant):m=prop(m,'parent')
        if not package(m).startswith(out+'/Materials/') or package(m) in masters:continue
        setp(m,used_with_nanite=True)
        finish(m);masters.add(package(m))
    write(base/'pass12/tailored.json',read(base/'pass10/tailored.json'))
    ref=bake(w,lookup,'E')
    align_water(lookup)
    return dict(usage=sorted(masters),reflection=ref)
def after_load(w):
    from readback import check
    check(w,base/'pass12')
