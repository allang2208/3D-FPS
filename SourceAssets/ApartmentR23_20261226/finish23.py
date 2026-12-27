"""Physically scaled apartment finishes, scoped to the R23 packages."""
from kit import *
froot=old.parent/'CyberpunkApartmentRebuild20261022/RefinementV4'
spec=runpy.run_path(str(froot/'surface_specs.py'))['SPECS']
spec={k:dict(v) for k,v in spec.items()}
def texture(m,p,uv,n=False):
    t=load(p)
    samp=u.MaterialSamplerType.SAMPLERTYPE_NORMAL if n else u.MaterialSamplerType.SAMPLERTYPE_COLOR if prop(t,'srgb') else u.MaterialSamplerType.SAMPLERTYPE_MASKS if 'MASKS' in str(prop(t,'compression_settings')) else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    v=node(m,'TextureSample',texture=t,sampler_type=samp);wire(uv,v,'UVs')
    return v
texbase='/Game/SubstrateMaterials/Textures/02_Upholstery/Textiles/'
spec['Herring']={k:texbase+'T_HerringboneChecker_'+v for k,v in [('base','BC'),('normal','N'),('rough','R')]}
spec['Loop']={k:texbase+'T_Carpet_02_'+v for k,v in [('base','BC'),('normal','N'),('rough','R')]}
# finish : library, linear tint, tile metres, normal gain, roughness range, metallic
SURF={
    'Oak':('Oak',(.075,.041,.027),1.13,.76,.34,.53,.0),
    'Parquet':('Oak',(.067,.047,.034),1.21,.47,.32,.48,.0),
    'Vein':('Stone',(.043,.041,.040),1.51,.34,.205,.381,0),
    'Lava':('Stone',(.088,.088,.091),1.71,.27,.23,.407,.0),
    'Black':('Dark',(.046,.053,.064),.5,.42,.25,.43,.73),
    'Bronze':('Steel',(.407,.239,.124),.47,.36,.24,.39,.88),
    'Chalk':('Wall',(.138,.14,.148),.61,.35,.65,.82,0),
    'Tweed':('Herring',(.098,.094,.097),.26,.86,.65,.89,0),
    'Boucle':('Loop',(.138,.120,.107),.27,.86,.68,.92,0),
    'Seam':('Fabric',(.271,.183,.112),.125,.6,.6,.79,0),
    'Weave':('Carpet',(.106,.106,.11),.40,1.06,.72,.96,0),
    'Bedding':('Linen',(.124,.139,.162),.28,.83,.62,.87,0),
    'Ivory':('Linen',(.377,.356,.316),.274,.68,.64,.86,0),
    'Tile':('Stone',(.21,.206,.194),1.27,.31,.31,.56,0),
    'Granite':('Rubber',(.049,.053,.061),.197,.77,.52,.82,0)
}
def produce(name):
    key,col,scale,power,lo,hi,metal=SURF[name]
    source=spec[key];m=startmat('M_A23_'+name)
    p=node(m,'TextureCoordinate')
    uv=custom(m,'return '+('float2(P.y,P.x*.73)' if name=='Parquet' else 'P.xy')+'*Density;',{'P':p,'Density':param(m,'Density',1./scale)},2)
    normal=texture(m,source['normal'],uv,True);rr=texture(m,source['rough'] or spec['Wall']['rough'],uv)
    al=texture(m,source['base'],uv) if source['base'] else rr
    detail=texture(m,spec['Grout']['normal'],custom(m,'return float2(P.x*.84-P.y*.54,P.x*.54+P.y*.84)*Zoom;',{'P':p,'Zoom':scalar(m,28. if name in ['Tweed','Boucle','Weave','Granite'] else 8.4)},2),True)
    n=custom(m,'float3 t=normalize(float3(N.xy*Gain,N.z))+float3(0,0,1);float3 u=normalize(float3(-D.xy*Fine,D.z));return normalize(t*dot(t,u)/max(.01,t.z)-u);',
        {'N':normal,'Gain':scalar(m,power),'D':detail,'Fine':scalar(m,.38 if name in ['Tweed','Boucle','Weave','Granite'] else .12)})
    code='float l=dot(C.rgb,float3(.2126,.7152,.0722));float h=D.x-D.y;float m=clamp(.9+.32*(R.r-.5)+.14*h,.6,1.4);'
    if key=='Oak':
        code+='float j=floor(U.y*6.);float f=frac(sin(j*72.11)*275.125);m*=clamp(.34+2.8*l,.47,1.43)*lerp(.90,1.14,f);'
    if name in ['Vein','Lava','Tile']:
        code+='float s=sin(U.x*12.+U.y*6.+l*8.+sin(U.y*15.+l*6.)*.46);float trace=1.-smoothstep(.004,.032+max(.001,fwidth(s)),abs(s));m*=.65+.50*l+.37*(1.-R.x);m+=trace*'+('1.57' if name=='Vein' else '.20')+';'
    if name in ['Tweed','Weave','Boucle','Seam','Bedding','Ivory']:
        code+='float2 v=U*33.;float2 fw=fwidth(v);float aa=1.-smoothstep(.12,.49,max(fw.x,fw.y));m*=clamp(.49+l*1.4+.25*h,.42,1.6)*(1.+.21*sin(6.283*v.x)*cos(6.283*v.y)*aa);'
    if name=='Granite':code+='m+=2.2*smoothstep(.27,.64,abs(h));'
    if name=='Chalk':code+='m*=.94+.12*sin(U.y*2.+sin(U.x*4.))+.1*h;'
    if name=='Nero':
        code+='float z=U.x*.72+U.y+l*.33+.087*sin(7.32*U.x+l*1.3)+.031*sin(17.2*U.y+12.*U.x+l*.9)+.01*h;float v=abs(frac(z*2.7)-.5);float ss=abs(frac(U.x*1.7-U.y*.5+l*.32)-.5);m*=.77+.23*l;m+=(1.-smoothstep(.004,.021,v))*(.52+.42*R.r)+(1.-smoothstep(.001,.009,ss))*.52;'
    if name in ['Slate','Limestone']:code+='m*=.69+.42*l+.29*R.r;'
    if name=='Mineral':code+='m*=.99+.065*h;'
    if name in ('BasketWeave','SoftShell','Worsted','Hemp','GraphiteRug'):
        code+="""
        float2 p=U.xy*19.;
        float2 size=fwidth(p);
        float aa=1.-smoothstep(.15,.49,max(size.x,size.y));
        float warp=cos(p.x*6.283)*cos(p.y*3.14159);
        float weft=cos(p.y*6.283)*sin(p.x*3.14159);
        float2 q=floor(U*7.3);
        float fleck=frac(52.982*frac(dot(q,float2(.06711,.00584))));
        m*=clamp(.25+1.63*l+.37*h,.46,1.62)*(.84+.28*fleck)*(.97+aa*(warp*.22+weft*.23));
        """
    if name=='GraphiteRug':
        code+='float2 cell=abs(frac(U.xy*.8)-.5);m*=.73+.28*smoothstep(.02,.15,min(cell.x,cell.y));'
    if name=='Obsidian':
        code+="""
        float v=U.x*.62-U.y*1.17+.16*l+.048*sin(6.*U.x+l*8.5)+.017*sin(17.*U.y+U.x*5.5+l*8.)+.042*h;
        float da=abs(frac(v*1.64)-.5);
        float db=abs(frac(v*3.3+U.y*.28)-.5);
        m*=.43+.52*l+.20*R.r;
        m+=1.17*exp(-da*70.)+.58*exp(-db*110.)+1.54*smoothstep(.25,.65,abs(h));
        """
    if name in ('Heather','Rope','Waffle','Canvas'):
        code+="""
        float2 p=U*17.;
        float2 size=fwidth(p);
        float aa=1.-smoothstep(.13,.49,max(size.x,size.y));
        float thread=cos(p.x*6.283+sin(p.y*3.14159))*sin(p.y*6.283);
        float nap=frac(52.982*frac(dot(floor(U*29.),float2(.06711,.00584))));
        m*=clamp(.50+.81*l+.22*h,.53,1.29)*(.83+.3*nap)*(.99+aa*thread*.28);
        """
    if name=='Feldspar':
        code+='m*=.68+.44*l+.12*h+.21*R.r;'
    basecolor=custom(m,code+'return saturate(T*m);',{'U':uv,'T':rgb(m,col),'C':al,'D':detail,'R':rr})
    rough=custom(m,'return lerp(A,B,saturate(X.r+.12*Y.x));',{'A':scalar(m,lo),'B':scalar(m,hi),'X':rr,'Y':detail},1)
    ao=scalar(m,1.)
    if name=='Bedding':
        seam='float2 q=frac(P.xy*5.+.5)-.5;float a=1.-smoothstep(.02,.235,length(fwidth(P.xy*5.)));'
        ao=custom(m,seam+'return 1.-.48*exp(-min(abs(q.x),abs(q.y))*45.)*a;',{'P':p},1)
        n=custom(m,seam+'return normalize(float3(N.xy+q*exp(-abs(q)*34.)*19.*a,N.z));',{'P':p,'N':n})
        basecolor=custom(m,'return C*A;',{'A':ao,'C':basecolor})
    b=node(m,'SubstrateShadingModels',shading_model_override=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    for v,pin,propname in [(basecolor,'BaseColor','BASE_COLOR'),(rough,'Roughness','ROUGHNESS'),(n,'Normal','NORMAL'),(scalar(m,metal),'Metallic','METALLIC'),(scalar(m,.39),'Specular','SPECULAR')]:
        wire(v,b,pin);L.connect_material_property(v,'',getattr(u.MaterialProperty,'MP_'+propname))
    L.connect_material_property(ao,'',u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.connect_material_property(b,'',u.MaterialProperty.MP_FRONT_MATERIAL)
    return finish(m)
def make_surfaces():
    for k in SURF:instance(produce(k),'MI_A23_'+k)
def resurface(lookup):
    cache={}
    material_map={'Walnut':'Oak','Plaster':'Chalk','Granule':'Granite','Wool':'Tweed','Quilt':'Bedding','Linen':'Ivory','Rug':'Weave','Basalt':'Lava','Brass':'Bronze','Porcelain':'Tile'}
    total=0
    for a in list(lookup.values()):
        label=a.get_actor_label()
        if not label.startswith(('AP_','Door_','AP5_','AP12_','AP13_','AP7_','AP20_','KP_','KR_','BP_','AC_','A23_')):continue
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if not c.static_mesh or not package(c.static_mesh).startswith(('/Game/Props/ApartmentR22/','/Game/Props/ApartmentR23/')):continue
            for i in range(c.get_num_materials()):
                p=package(c.get_material(i))
                if not p or not p.startswith('/Game/Props/ApartmentR22/'):continue
                role=p.split('AP22_')[-1].split('_')[0]
                to=material_map.get(role)
                if not to:continue
                if role=='Walnut' and 'Floor_' in label:to='Parquet'
                if role=='Basalt' and 'Floor_' not in label and 'Cove' not in label:to='Vein'
                if role=='Porcelain' and label not in ['AP_BathFinish','KP_BackSplash']:continue
                scale=sorted(c.get_world_transform().scale3d.to_tuple())[1]
                name='MI_A23_'+to+'_'+str(round(scale*100))
                if name not in cache:cache[name]=instance(material(to),name,{'Density':scale/SURF[to][2]}) if abs(scale-1.)>.001 else material(to)
                surface(c,i,cache[name]);total+=1
    return total
