"""Shared, UV-metre substrate finishes. Packed source normal and roughness come from the project library."""
import runpy,sys
from stage import *
import unreal as u
v4=r.parent/'CyberpunkApartmentRebuild20261022/RefinementV4'
sys.path.insert(0,str(v4))
lib=runpy.run_path(str(v4/'build_surfaces.py'))
specs=lib['SPECS']
node,wire,rgb,scalar,custom,tex=[lib[k] for k in ('node','wire','rgb','scalar','custom','tex_sample')]
L=u.MaterialEditingLibrary;E=u.EditorAssetLibrary;A=u.AssetToolsHelpers.get_asset_tools()
entries={
    'Walnut':('Oak',(.195,.081,.038),1.34,.62,.32,.51,0),
    'Basalt':('Stone',(.089,.081,.075),1.85,.45,.23,.42,0),
    'Plaster':('Wall',(.246,.218,.196),.48,.35,.6,.79,0),
    'Ceiling':('Wall',(.138,.132,.127),.72,.19,.65,.84,0),
    'Porcelain':('Ceramic',(.45,.417,.36),.72,.23,.19,.34,0),
    'Graphite':('Dark',(.05,.054,.061),.38,.39,.28,.49,.70),
    'Titanium':('Steel',(.30,.31,.336),.48,.345,.23,.43,.92),
    'Brass':('Steel',(.52,.288,.121),.35,.38,.24,.42,.91),
    'Rubber':('Rubber',(.028,.029,.033),.22,.56,.58,.83,0),
    'Granule':('Rubber',(.033,.035,.039),.26,.76,.61,.88,0),
    'Wool':('Fabric',(.107,.095,.089),.21,.72,.69,.95,0),
    'Piping':('Fabric',(.205,.179,.136),.11,.58,.69,.94,0),
    'Quilt':('Fabric',(.068,.072,.081),.22,.62,.70,.93,0),
    'Linen':('Linen',(.36,.334,.31),.26,.68,.66,.88,0),
    'Rug':('Carpet',(.155,.132,.113),.31,.81,.72,.96,0),
    'Felt':('CabinetInside',(.039,.043,.05),.26,.39,.49,.68,0),
    'Resin':('Plastic',(.047,.047,.053),.25,.3,.39,.64,0),
    'Joint':('Grout',(.036,.032,.03),.31,.44,.72,.91,0)
}
def produce(which):
    folder=out+'/Materials'
    name='M_AP22_'+which
    path=folder+'/'+name
    m=u.load_asset(path) if E.does_asset_exist(path) else A.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    if not m:raise RuntimeError(name)
    L.delete_all_material_expressions(m)
    m.set_editor_property('used_with_nanite',True)
    m.set_editor_property('used_with_instanced_static_meshes',True)
    slab=node(m,'SubstrateShadingModels',shading_model_override=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    basis,tint,period,strength,roughlow,roughhigh,metal=entries[which]
    spec=specs[basis]
    pos=node(m,'TextureCoordinate')
    mult=node(m,'ScalarParameter',parameter_name='MetresToTile',default_value=1./period)
    uv=node(m,'Multiply');wire(pos,uv,'A');wire(mult,uv,'B')
    albedo=rgb(m,tint)
    base_tex=spec['base']
    if which in ['Brass','Titanium']:base_tex='/Game/SubstrateMaterials/Textures/03_Metals/T_Metal_Steel_Brushed_BC'
    normal_sample=tex(m,spec['normal'],uv,True)
    rough_sample=tex(m,spec['rough'] or specs['Wall']['rough'],uv)
    if base_tex:
        color=tex(m,base_tex,uv)
        if which=='Basalt':
            body='float v=dot(C.rgb,float3(.2126,.7152,.0722));return T*(.58+.53*v+1.15*pow(saturate(1-v),5));'
        elif which=='Walnut':
            body='float v=dot(C.rgb,float3(.2126,.7152,.0722));return T*clamp(.42+1.9*v,.54,1.48);'
        else:body='return T*lerp(.6,1.31,saturate(dot(C.rgb,float3(.2126,.7152,.0722))*1.83));'
        albedo=custom(m,body,{'C':color,'T':albedo})
    else:
        albedo=custom(m,'return T*(.88+.215*R.r);',{'R':rough_sample,'T':albedo})
    normal=custom(m,'return normalize(float3(B.xy*S,max(.24,B.z)));',{'B':normal_sample,'S':scalar(m,strength)})
    rough=custom(m,'return lerp(Low,High,saturate(R.r));',{'R':rough_sample,'Low':scalar(m,roughlow),'High':scalar(m,roughhigh)},1)
    ao=scalar(m,1.)
    if which in ['Granule','Basalt','Plaster','Resin']:
        detail=node(m,'Multiply');wire(pos,detail,'A');wire(scalar(m,1./(.055 if which in ['Granule','Basalt'] else .34)),detail,'B')
        fine=tex(m,specs['Grout']['normal'],detail,True)
        normal=custom(m,'float3 t=B+float3(0,0,1);float3 a=normalize(float3(-D.xy*S,D.z));return normalize(t*dot(t,a)/max(t.z,.001)-a);',{'B':normal,'D':fine,'S':scalar(m,.36 if which=='Granule' else .105)})
        if which=='Granule':
            albedo=custom(m,'return C+float3(.105,.087,.063)*smoothstep(.36,.53,abs(D.x)+abs(D.y));',{'C':albedo,'D':fine})
    if which in ['Quilt','Piping','Rug']:
        step={'Quilt':.182,'Rug':.021,'Piping':.009}[which]
        # Centimetre stitch detail with a footprint filter to prevent sky-view shimmer.
        code='float2 q=P.xy/'+str(step)+';float2 r=frac(q+.5)-.5;float2 width=fwidth(q);float f=1-smoothstep(.055,.34,max(width.x,width.y));'
        if which=='Quilt':
            normal=custom(m,code+'float2 inset=r*exp(-abs(r)*46)*17;return normalize(float3(B.xy+inset*f,B.z));',{'P':pos,'B':normal})
            ao=custom(m,code+'return 1-.38*f*exp(-min(abs(r.x),abs(r.y))*63);',{'P':pos},1)
        else:
            ao=custom(m,code+'return 1-.215*f*pow(abs(cos(3.14159*q.x)*sin(3.14159*q.y)),3);',{'P':pos},1)
        albedo=custom(m,'return C*A;',{'C':albedo,'A':ao})
    for n,pin,mp in [(albedo,'BaseColor','BASE_COLOR'),(normal,'Normal','NORMAL'),(rough,'Roughness','ROUGHNESS'),(scalar(m,metal),'Metallic','METALLIC'),(scalar(m,.38),'Specular','SPECULAR')]:
        wire(n,slab,pin)
        L.connect_material_property(n,'',getattr(u.MaterialProperty,'MP_'+mp))
    L.connect_material_property(ao,'',u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.connect_material_property(slab,'',u.MaterialProperty.MP_FRONT_MATERIAL)
    errors=L.recompile_material(m)
    if errors:raise RuntimeError((path,str(errors)))
    if not E.save_loaded_asset(m,False):raise RuntimeError(path)
    return dict(path=path,params=entries[which],albedo=base_tex,normal=spec['normal'],rough=spec['rough'] or specs['Wall']['rough'])
def create_all():
    made={}
    for which in entries:
        made[which]=produce(which);write(base/'finishes.json',made)
    print('AP22 substrate finishes',len(made))
    runpy.run_path(str(r/'import_kit.py'),run_name='__main__')
if __name__=='__main__':
    guard(u)
    if (base/'Kit').is_dir():
        print('AP22 model manufacture assigned to separate kit host')
    else:create_all()
