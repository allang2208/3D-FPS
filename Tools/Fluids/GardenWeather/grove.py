from pathlib import Path
exec((Path(__file__).parent/'host.py').read_text(encoding='utf8'))
import traceback
tools=u.AssetToolsHelpers.get_asset_tools()
E.make_directory(out)
assets=json.loads((batch/'assets.json').read_text())
groups=json.loads((batch/'groups.json').read_text())
products={};links={}
def save(obj):
    if isinstance(obj,u.Material):
        errors=L.recompile_material(obj)
        if errors:raise RuntimeError(str(errors)[:1210])
    if not E.save_loaded_asset(obj,False):raise RuntimeError(obj.get_name())
    products[obj.get_name()]=obj.get_path_name().split('.')[0]
    print('GW SAVED',obj.get_name(),flush=True)
def duplicate(a,name):
    path=out+'/'+name
    obj=must(path) if E.does_asset_exist(path) else E.duplicate_asset(a.get_path_name().split('.')[0],path)
    if not obj or obj==a:raise RuntimeError('Could not duplicate '+name)
    obj.modify()
    return obj
def expr(m,label,cls,**kw):
    label='GW.'+label
    n=next((x for x in L.get_material_expressions(m) if textprop(x)==label),None)
    if not n:n=L.create_material_expression(m,cls,-1400,1200+66*len(nodes(m)))
    n.set_editor_property('desc',label)
    for k,v in kw.items():n.set_editor_property(k,v)
    return n
def wire(source,n,p):
    src,pin=source if isinstance(source,tuple) else (source,'')
    if not L.connect_material_expressions(src,pin,n,p):raise RuntimeError('Cannot wire '+p+' of '+n.get_name())
def add(n,**kw):
    ins=list(n.get_editor_property('inputs'))
    names=[str(v.get_editor_property('input_name')) for v in ins]
    for k in kw:
        if k not in names:
            new=u.CustomInput();new.set_editor_property('input_name',k);ins.append(new)
    n.set_editor_property('inputs',ins)
    for k,source in kw.items():wire(source,n,k)
def custom(m,name,code,size=3,**kw):
    obj=expr(m,name,u.MaterialExpressionCustom,code=code,output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(size)))
    add(obj,**kw)
    return obj
def setprop(source,prop):
    if not L.connect_material_property(source,'',getattr(mp,'MP_'+prop)):raise RuntimeError(prop)
from garden_recipe import script, roles, paving_source, sway_source
def find(m,key):return next(n for n in nodes(m) if n.get_name()==key)
def arg(m,info,key):
    n,pin=info['fields'][key]
    return (find(m,n),pin)
def const(m,key,x):return expr(m,key,u.MaterialExpressionConstant,r=float(x))
def pos(m):return expr(m,'Pos',u.MaterialExpressionWorldPosition,world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
def eye(m):return expr(m,'Eye',u.MaterialExpressionCameraPositionWS)
def time(m):return expr(m,'Time',u.MaterialExpressionTime)
def uv(m,i):return expr(m,'UV'+str(i),u.MaterialExpressionTextureCoordinate,coordinate_index=i)
def coll(m,name):return expr(m,name,u.MaterialExpressionCollectionParameter,collection=mpc,parameter_name='GW'+name)
def vertex(m):return expr(m,'Up',u.MaterialExpressionVertexNormalWS)
def create_field():
    name='MPC_GW_Local'
    if E.does_asset_exist(out+'/'+name):return must(out+'/'+name)
    c=tools.create_asset(name,out,u.MaterialParameterCollection,u.MaterialParameterCollectionFactoryNew())
    values=[]
    for key in ['Control','Air','Origin','Rows0','Rows1','Rows2','FootA','FootB','Steps','Runoff','RunoffB','DripTime']:
        v=u.CollectionVectorParameter()
        value=262143. if key.startswith('Rows') else -500. if key in ('Steps','DripTime') else 0.
        v.set_editor_property('parameter_name','GW'+key)
        v.set_editor_property('default_value',u.LinearColor(value,value,value,0.))
        values.append(v)
    c.set_editor_property('vector_parameters',values)
    return c
mpc=create_field()
save(mpc)
def pavement(m,info,kind):
    target=info['fields']['BASE_COLOR'][0]
    old=find(must(info['master'].split('.')[0]),target)
    original=textprop(old,'code')
    patch=paving_source(kind,original)
    n=find(m,target)
    n.modify()
    n.set_editor_property('code',patch)
    extras={'GW'+k:coll(m,k) for k in ['Control','Origin','Rows0','Rows1','Rows2','FootA','FootB','Steps','Runoff','RunoffB','DripTime']}
    add(n,GWPos=pos(m),GWEye=eye(m),GWTime=time(m),**extras)
def stone(m,info,key):
    mask=const(m,'Mask',1.)
    if key=='M_HM_A32_Pavilion':
        mask=custom(m,'Glass','return 1.-saturate(Tag.x);',1,Tag=uv(m,1))
    if key=='M_HM_A47_Sundial':
        mask=custom(m,'Brass','return 1.-step(4.5,floor(Tag.x+.06));',1,Tag=uv(m,1))
    if key in ('M_CW2_Stone','M_HM_A41_Tideline'):
        mask=custom(m,'Trim','float id=round(T.y);return (id==0.||id==6.)?1.:0.;',1,T=uv(m,2))
    data=custom(m,'Patina',script('field')+script('stone'),4,Base=arg(m,info,'BASE_COLOR'),Matte=arg(m,info,'ROUGHNESS'),
        N=vertex(m),Eye=eye(m),P=pos(m),Storm=coll(m,'Control'),Mask=mask,
        Metal=arg(m,info,'METALLIC') if 'METALLIC' in info['fields'] else const(m,'NonMetal',0.),
        Org=coll(m,'Origin'),RowA=coll(m,'Rows0'),RowB=coll(m,'Rows1'),RowC=coll(m,'Rows2'))
    setprop(custom(m,'WeatherColor','return Layer.rgb;',3,Layer=data),'BASE_COLOR')
    setprop(custom(m,'WeatherRough','return Layer.a;',1,Layer=data),'ROUGHNESS')
def foliage(m,info,kind):
    common=dict(P=pos(m),Eye=eye(m),T=time(m),Control=coll(m,'Control'),Air=coll(m,'Air'))
    if kind=='pile':
        # Already uses the time-of-day collection. Route the same smoothed wetness
        # through the local field rather than introducing a third collection.
        leaf=find(m,info['fields']['BASE_COLOR'][0])
        wet=custom(m,'BedMoisture','return saturate(Storm.y);',1,Storm=coll(m,'Control'))
        wire(wet,leaf,'Wet')
        off=custom(m,'EdgeMotion',script('field')+script('litter'),3,Tag=uv(m,1),Pigment=uv(m,2),Foot=coll(m,'FootA'),Other=coll(m,'FootB'),Times=coll(m,'Steps'),**common)
    else:
        zero=expr(m,'Zero',u.MaterialExpressionConstant3Vector,constant=u.LinearColor(0,0,0,0))
        prior=arg(m,info,'WORLD_POSITION_OFFSET') if 'WORLD_POSITION_OFFSET' in info['fields'] else zero
        s=sway_source(kind)
        off=custom(m,'Sway',s,3,Prior=prior,Tag=uv(m,1),**common)
    setprop(off,'WORLD_POSITION_OFFSET')
    if kind not in ('pile','free','drift') and 'ROUGHNESS' in info['fields']:
        # Existing wet response stays matte. A few small droplets can catch a grazing light.
        gloss=custom(m,'Beads','''float d=distance(P,Eye);
float r=Old;
[branch] if(Control.x>.06 && Control.z>1.5 && d<3600.) {
 float2 q=UV*29.;
 float2 c=floor(q);float j=frac(dot(c,float2(.41421,.61803)));
 float2 v=frac(q)-.24-.47*frac(float2(6.8,3.4)*j);
 float bead=(1.-smoothstep(.018,.085,length(v)))*smoothstep(.58,.93,j);
 r-=bead*.124*Control.x*(1.-smoothstep(1800.,3600.,d));}
return max(.44,r);''',1,Old=arg(m,info,'ROUGHNESS'),Control=coll(m,'Control'),UV=uv(m,0),P=pos(m),Eye=eye(m))
        setprop(gloss,'ROUGHNESS')
# The offline recipe and UE author share the same role map.
if '-gwresume' in u.SystemLibrary.get_command_line().lower():
    products.update(json.loads((batch/'packages.json').read_text()))
    links.update(json.loads((batch/'links.json').read_text()))
fail=[]
for master,role in roles.items():
    try:
        info=groups[master]
        orig=must(info['master'].split('.')[0])
        if orig.get_path_name() in links:continue
        m=duplicate(orig,'M_GW_'+master[2:])
        if role in ('pave','court','mud'):pavement(m,info,role)
        elif role=='stone':stone(m,info,master)
        else:foliage(m,info,role)
        save(m)
        for src,parent in assets.items():
            if parent!=master:continue
            a=must(src)
            if not isinstance(a,u.MaterialInstanceConstant):continue
            mi=duplicate(a,'MI_GW_'+a.get_name()[3:])
            L.set_material_instance_parent(mi,m);L.update_material_instance(mi);save(mi)
            links[a.get_path_name()]=mi.get_path_name()
        links[orig.get_path_name()]=m.get_path_name()
    except Exception as exc:
        print('GW FAILURE',master,str(exc)[:1600],flush=True)
        traceback.print_exc()
        fail.append(master)
record('packages',products)
record('links',links)
if fail:raise RuntimeError(str(fail))
print('GW COMPLETE',len(links),len(products),flush=True)
