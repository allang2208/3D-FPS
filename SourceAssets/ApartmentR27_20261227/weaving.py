"""Microstructure in the existing surface UV, sharing two texture objects across all new finishes."""
from kit import *
def source(kind):
    name='T_A27_Yarn_'+kind
    path=out+'/Textures/'+name
    if E.does_asset_exist(path):return load(path)
    task=u.AssetImportTask()
    setp(task,automated=True,replace_existing=False,save=False,destination_name=name,destination_path=out+'/Textures',filename=str(base/'Surface'/(name+'.tga')),factory=u.TextureFactory())
    A.import_asset_tasks([task])
    tex=load(path)
    setp(tex,compression_settings=u.TextureCompressionSettings.TC_NORMALMAP if kind=='N' else u.TextureCompressionSettings.TC_MASKS,srgb=False,never_stream=False)
    save(tex)
    return tex
def duplicate(original,key):
    path=out+'/Materials/'+key
    return load(path) if E.does_asset_exist(path) else A.duplicate_asset(key,out+'/Materials',original)
def sheet(m,u0,type_id):
    # Sample in tile space with gradients taken before wrapping, guarding mip and atlas borders.
    tile=custom(m,"""float d=floor(K.x);
        float m=(d>=5.&&d<11.||d==56.)?1.:0.;
        float looped=(d==44.||d==46.)?1.:0.;
        float skin=(d>=16.&&d<=19.||d==58.)?1.:0.;
        float spun=(d==43.||d==45.||d==22.||d==57.)?1.:0.;
        float fabric=(d>=20.&&d<=24.||d==53.||d==54.||d==55.||d==59.||d==60.)?1.:0.;
        float grip=(d>=11.&&d<=15.||d==40.||d==41.||d==42.)?1.:0.;
        float t=m>0.?(d==5.||d==7.||d==10.?3.:5.):looped>0.?1.:skin>0.?2.:spun>0.?4.:fabric>0.?0.:grip>0.?6.:7.;
        float size=t==0.?1.61:t==1.?1.28:t==2.?1.82:t==4.?1.83:t==6.?1.57:1.09;
        return float4(t,size,m,saturate(fabric+spun+looped));""",{'K':type_id},4)
    coords=custom(m,"float t=G.x;float2 tile=float2(fmod(t,4.),floor(t*.25));return (tile+.03125+.9375*frac(U*G.y))*float2(.25,.5);",{'U':u0,'G':tile},2)
    dx=custom(m,'return ddx(U)*G.y*float2(.234375,.46875);',{'U':u0,'G':tile},2)
    dy=custom(m,'return ddy(U)*G.y*float2(.234375,.46875);',{'U':u0,'G':tile},2)
    tx={}
    for a,t in [('N',u.MaterialSamplerType.SAMPLERTYPE_NORMAL),('Masks',u.MaterialSamplerType.SAMPLERTYPE_MASKS)]:
        samp=node(m,'TextureSample',texture=source(a),sampler_type=t,mip_value_mode=u.TextureMipValueMode.TMVM_DERIVATIVE,automatic_view_mip_bias=False)
        wire(coords,samp,'UVs');wire(dx,samp,'DDX(UVs)');wire(dy,samp,'DDY(UVs)')
        tx[a]=samp
    # Suppress high-frequency glints in the mip tail. Do not change macroscopic silhouettes.
    fade=custom(m,'float2 f=fwidth(U)*G.y;return 1.-smoothstep(.023,.081,max(f.x,f.y));',{'U':u0,'G':tile},1)
    return tx['N'],tx['Masks'],tile,fade
def ports(m):
    slab=L.get_material_property_input_node(m,u.MaterialProperty.MP_FRONT_MATERIAL)
    if slab is None:raise RuntimeError('No surface '+package(m))
    return slab,{k:L.get_material_property_input_node(m,getattr(u.MaterialProperty,'MP_'+k))for k in ('BASE_COLOR','NORMAL','ROUGHNESS','METALLIC')}
def attach(m,slab,items):
    for v,pin,tag in items:
        wire(v,slab,pin)
        if not L.connect_material_property(v,'',getattr(u.MaterialProperty,'MP_'+tag)):raise RuntimeError(tag)
def mapped(master,mode):
    dst='M_A27_'+mode+'_'+master
    if E.does_asset_exist(out+'/Materials/'+dst):
        test=load(out+'/Materials/'+dst)
        if 'Fibre' in [str(k)for k in L.get_scalar_parameter_names(test)]:return test
    mat=duplicate(load('/Game/Props/ApartmentR26/Materials/M_A26_'+master),dst)
    slab,inp=ports(mat)
    uv=node(mat,'TextureCoordinate')
    if master=='Lacquer':
        K=custom(mat,'return float2(ID,.5);',{'ID':param(mat,'Ordinal',0.)},2)
        F=custom(mat,'return float2(.16,1.-.78*T);',{'T':param(mat,'Touch',.55)},2)
        uv=custom(mat,'return U*D;',{'U':uv,'D':param(mat,'Density',4.4)},2)
    else:
        K=node(mat,'TextureCoordinate',coordinate_index=1)
        F=node(mat,'TextureCoordinate',coordinate_index=2)
    N,W,G,fade=sheet(mat,uv,K)
    fres=node(mat,'Fresnel',exponent=3.8,base_reflect_fraction=0.)
    amount=param(mat,'Fibre',1.)
    steel=param(mat,'Alloy',1.)
    colour=custom(mat,"""float t=G.x;float fabric=G.w;
        float w=G.z;float edge=saturate(F.x);float touch=saturate(1.-F.y);
        float pile=t==1.?1.:t==4.?.62:.36;
        float skin=t==2.?1.:0.;
        float intensity=.08+fabric*.77+skin*.52+w*.57;
        float3 body=C*(1.+(W.r-.5)*intensity*D*Gain);
        float fibres=(.31+.97*W.b)*fabric*Fd*(.21+.38*pile)*(.96-.17*touch);
        float3 fuzz=(sqrt(max(.012,C))*.59+float3(.033,.036,.043))*fibres;
        float3 rubbed=w*Steel*(.031+.171*edge+.082*touch)*(.32+.87*W.b)*float3(.85,.9,1.);
        float3 tint=lerp(float3(.021,.009,.005),float3(.006,.01,.014),W.g);
        return saturate(body+fuzz+rubbed+skin*tint*(1.-touch)*W.b);""",
        {'C':inp['BASE_COLOR'],'G':G,'F':F,'W':W,'D':fade,'Fd':fres,'Gain':amount,'Steel':steel})
    rough=custom(mat,"""float fabric=G.w;float skin=G.x==2.?1.:0.;float touch=saturate(1.-F.y);
        float w=G.z;float q=W.g-.5;float a=R+q*(.073+.214*fabric+.206*skin)*D;
        a=lerp(a,clamp(a*.69+.26+.072*W.b,.574,.926),fabric);
        a-=skin*touch*(.042+.089*W.b);
        float brushed=R*.476+.254-.067*touch-.059*F.x+(.17*q+.13*(.55-W.b))*D;
        return clamp(lerp(a,brushed,w*Steel),.203,.958);""",{'R':inp['ROUGHNESS'],'G':G,'F':F,'W':W,'D':fade,'Steel':steel},1)
    metal=custom(mat,"""float blend=G.z*Steel;
        float patina=.135*(W.b-.55)+.082*(F.x-.35)+.072*(.49-F.y);
        return saturate(M+blend*patina);""",{'M':inp['METALLIC'],'W':W,'G':G,'F':F,'Steel':steel},1)
    norm=custom(mat,"""float tile=G.x;float skin=tile==2.?1.:0.;
        float weight=(tile==0.?.735:tile==1.?.96:tile==2.?.81:tile==3.?.51:tile==4.?.8:tile==5.?.52:tile==6.?.73:.08);
        float2 xy=N.xy*(1.-.375*G.w-.31*skin-.23*G.z);
        float2 slope=A.xy/max(.45,A.z)*weight*Gain*D;
        return normalize(float3(xy+slope,max(.38,N.z)));""",{'N':inp['NORMAL'],'G':G,'A':N,'Gain':amount,'D':fade})
    attach(mat,slab,[(colour,'BaseColor','BASE_COLOR'),(rough,'Roughness','ROUGHNESS'),(norm,'Normal','NORMAL'),(metal,'Metallic','METALLIC')])
    finish(mat)
    return mat
def fit(lookup,mode,fibre=1.,metal=.92):
    variants={};updates={};masters={}
    slots=read(base.parent/old.name/'pass09/r26_audit.json')['components']
    data={k:v for k,v in slots.items()if any('ApartmentR26' in m or 'MI_A25_Wrap' in m for m in v['materials'])}
    for name,a in lookup.items():
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if not c.static_mesh:continue
            info=data.get(compid(a,c))
            if not info:continue
            for j,p in enumerate(info['materials']):
                tag=p.split('/')[-1].removeprefix('MI_A26_')
                if tag in ['Burnished','NickelSilver','Brushed']:
                    if name in ['A24_LoungeTree','A24_Studio','A25_VanityInsert','A24_Cooking','A24_Fruit','A24_KitchenShelf'] or name.startswith('AP_Planter'):continue
                    group=tag
                elif tag.startswith(('Home_','Handled_','MI_A25_Wrap_')):
                    role=tag.split('_')[-1]
                    if role not in ('Steel','Titanium','Chrome','Bronze','Champagne','Nickel','GraphiteGrip','Seat','Leather','Terry','Baltic','Herring','Sateen','Rubber','Knurl'):continue
                    group='Lacquer'
                else:continue
                if tag not in variants:
                    if group not in masters:masters[group]=mapped(group,mode)
                    obj=duplicate(load(p),'MI_A27_'+mode+'_'+tag.replace('MI_A25_Wrap','Linen'))
                    L.set_material_instance_parent(obj,masters[group])
                    for k,val in [('Fibre',fibre),('Alloy',metal)]:
                        L.set_material_instance_scalar_parameter_value(obj,k,val)
                    L.update_material_instance(obj);save(obj);variants[tag]=obj
                surface(c,j,variants[tag]);updates.setdefault(name,[]).append([j,tag])
    return updates
