"""Rebuild isolated Clearwater sample assets from the actual project materials."""
from pathlib import Path
exec((Path(__file__).parent/'host.py').read_text(encoding='utf8'))
exec((project/'Tools/WorldGeneration/HedgeMaze/PlanA20/lib.py').read_text(encoding='utf8'))
import re
ed=L;tools=u.AssetToolsHelpers.get_asset_tools();folder=out
E.make_directory(out)
donors['Drift']=hm+'M_HM_A41_Leaves'
made={}
spring_only='-cwpolish' in u.SystemLibrary.get_command_line().lower()
if spring_only:made.update(json.loads((batch/'packages.json').read_text()))
types=u.CustomMaterialOutputType
def derive(parent,name):
    path=out+'/'+name
    if E.does_asset_exist(path):
        obj=must(path)
    else:obj=E.duplicate_asset(parent.get_path_name().split('.')[0],path)
    if not obj or obj==parent:raise RuntimeError(name)
    obj.modify()
    return obj
def save(obj):
    if isinstance(obj,u.Material):
        errors=L.recompile_material(obj)
        if errors:raise RuntimeError(str(errors))
    if not E.save_loaded_asset(obj,False):raise RuntimeError(obj.get_name())
    made[obj.get_name()]=obj.get_path_name().split('.')[0]
    print('CW2 saved',obj.get_name(),flush=True)
def tag(m,key):
    return next(n for n in nodes(m) if textprop(n) in ('NativeWater20260926.'+key,key))
def v(m,key,cls,**props):
    label='CW2.'+key
    obj=next((n for n in nodes(m) if textprop(n)==label),None)
    if not obj:obj=expression(m,cls,-1550,2200+120*len(nodes(m)))
    obj.set_editor_property('desc',label)
    for k,p in props.items():obj.set_editor_property(k,p)
    return obj
def shader(file):return (here/(file+'.ush')).read_text(encoding='utf8')
def body(n,s):
    n.modify();n.set_editor_property('code',s)
    return n
def extra(m,label,s,values,size=3):
    n=v(m,label,u.MaterialExpressionCustom,code=s,output_type=types.CMOT_FLOAT3 if size==3 else types.CMOT_FLOAT1)
    connect_inputs(n,values)
    return n
def prop(n,p):
    if not L.connect_material_property(n,'',p):raise RuntimeError(str(p))
def wire(n,end,key):
    if not L.connect_material_expressions(n,'',end,key):raise RuntimeError(key)
def dep(m,n,index):return L.get_inputs_for_material_expression(m,n)[index]
def pos(m):
    return v(m,'Position',u.MaterialExpressionWorldPosition,world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
def eye(m):return v(m,'Eye',u.MaterialExpressionCameraPositionWS)
def clock(m):return v(m,'Time',u.MaterialExpressionTime)
def scalar(m,key,value):return v(m,key,u.MaterialExpressionScalarParameter,parameter_name=key,default_value=value)
def uv(m,i):return v(m,'UV'+str(i),u.MaterialExpressionTextureCoordinate,coordinate_index=i)
def vector(m,key,arg):return v(m,key,u.MaterialExpressionVectorParameter,parameter_name=key,default_value=u.LinearColor(*arg))
def water(key):
    creek=key=='Stream'
    cup=key=='Cup'
    donor=must(donors[key]);orig=donor.get_base_material()
    m=derive(orig,'M_CW2_'+key)
    if m.get_editor_property('shading_model')!=u.MaterialShadingModel.MSM_SINGLE_LAYER_WATER:raise RuntimeError(key)
    def old(k):return textprop(tag(orig,k),'code')
    p=pos(m);cam=eye(m);t=clock(m);flow=tag(m,'VertexRGBA')
    # FRL1 wet cells: lake speed <=33 cm/s, stream channel 36-74. Fade upstream of the mouth.
    if creek:
        active=extra(m,'Reach','return smoothstep(36.,48.,Flow.b*160.)*smoothstep(-28600.,-27000.,P.x)*step(47000.,P.y);',dict(Flow=flow,P=p),1)
    else:active=scalar(m,'CWActive',1.)
    def mod(k,code,**inputs):
        n=body(tag(m,k),code)
        if inputs:connect_inputs(n,inputs)
        return n
    # The donor lake branch uses its original wave position and all 48 spectral terms.
    # Limit current advection to bounded windows; no stretching after long play.
    if creek:
        mod('WavePosition','if(Reach>0.){float2 f=normalize(Flow.rg*2.-1.+float2(1.e-5,0.));return P-float3(f*min(Flow.b*80.,40.)*sin(.72*T),0.);}\n'+old('WavePosition'),Reach=active)
    spectrum=old('Spectrum')
    terms=re.findall(r'\{[^{}]*sincos[^{}]*\}',spectrum)
    if len(terms)<21:raise RuntimeError('Incomplete harmonic donor')
    # Fade the smaller terms before eliminating their evaluation.
    spec='float D=distance(Eye,Position);float2 p=Position.xy*.01;float h=0.;float2 slope=0.;\n'
    if creek:spec='[branch] if(Reach<.999){\n'+spectrum+'\n}\n'+spec
    spec+='\n'.join(terms[:3])
    for i,j,dist in ((3,7,16000),(7,13,8000),(13,21,3000)):
        spec+='{float weight=1.-smoothstep('+str(dist)+'. ,'+str(round(dist*1.12))+'.0,D); [branch] if(weight>0.){\n'+'\n'.join(terms[i:j]).replace('slope +=','slope +=weight*').replace('h +=','h +=weight*')+'\n}}\n'
    spec+='return float3(h,slope)*WaveHeightScale*'+('1.05;' if creek else '.72;')
    mod('Spectrum',spec,Eye=cam,Reach=active)
    # Attach the new gradient ahead of rain. Native hits and wakes remain live.
    if creek:
        mod('Normal',shader('current'),Pos=p,Eye=cam,Clock=t,Flow=flow,Reach=active)
        foam=old('Foam').replace('return saturate(shore*broken*.48+current*broken*.12+Ripple.z*(.14+broken*.36));','''float base=saturate(shore*broken*.48+current*broken*.12+Ripple.z*(.14+broken*.36));
float proximity=1.-smoothstep(3000.,8000.,distance(Eye,Position));
float eddy=smoothstep(1.,9.,Depth)*(1.-smoothstep(19.,46.,Depth));
return lerp(base,saturate(shore*broken*.27+eddy*broken*flowPatch*.27+Ripple.z*(.27+broken*.37)),Reach*proximity);''')
        mod('Foam',foam,Reach=active,Eye=cam)
    else:
        # Subdue the ornamental Roman basin's original displacement, retain its derivative.
        oldOff=L.get_material_property_input_node(orig,mp.MP_WORLD_POSITION_OFFSET)
        off=next(n for n in nodes(m) if n.get_name()==oldOff.get_name())
        prop(extra(m,'BasinOffset','return Offset*.26;',dict(Offset=off)),mp.MP_WORLD_POSITION_OFFSET)
        # Leave the existing native shallow-water refraction path intact.
        m.set_editor_property('refraction_method',orig.get_editor_property('refraction_method'))
        mod('Normal','return normalize(float3(Base.xy*.53-Wave.yz+Field.xy,max(.84,Base.z)));')
        origin=next(n for n in nodes(m) if textprop(n,'parameter_name')=='SpringOrigin')
        details=extra(m,'Impacts',shader('pool'),dict(Existing=tag(m,'Normal'),Pos=p,Origin=origin,Eye=cam,Clock=t,Cup=scalar(m,'CWUpper',1. if cup else 0.)))
        prop(details,mp.MP_NORMAL)
        # No second sky. Narrow warm, broken off-screen lamp reflections use the surface normal.
        em=tag(m,'HM41_Reeds')
        wire(details,em,'WaveNormal')
        light=old('HM41_Reeds').split('float3 p=World.xyz-SpringOrigin.xyz;')[0]+'''
float3 p=World.xyz-SpringOrigin.xyz;
float3 n=normalize(WaveNormal);
float ndv=saturate(dot(n,normalize(ViewDir)));
float3 spec=optics.reflected(p,ViewDir,n,GateA,GateB,5850.,Clock);
float2 ray=normalize(reflect(-normalize(ViewDir),n).xy+float2(.0001,0.));
float visible=smoothstep(60.,87.,length(p.xy+ray*max(0.,-dot(ray,p.xy))));
return spec*(.57+1.9*pow(1.-ndv,4.))*visible;'''
        body(em,light)
        # Convert a white plastic-looking splash spot to broken foam on the real water plane.
        mod('Foam','''float2 a=abs(Pos.xy-Origin.xy);
float r=length(a);
float d=Upper>.5?r:length(float2(max(a.x,a.y)-171.24,min(a.x,a.y)));
float froth=0.;
[branch] if(d<28.) {
float q=.5+.24*sin(Pos.x*1.46+T*7.+sin(Pos.y*.8))+.26*cos(Pos.y*1.3-T*5.+sin(Pos.x*1.5));
froth=smoothstep(.44,.81,q)*(1.-smoothstep(5.,24.,d))*.68;}
return saturate(Field.z*Coverage*Scale+froth);''',Pos=p,Origin=origin,Upper=scalar(m,'CWUpper',float(cup)),T=t)
    source=L.get_material_property_input_node(m,mp.MP_NORMAL)
    if textprop(source)=='CW2.Contact':source=next(inp for inp in L.get_inputs_for_material_expression(m,source) if inp)
    anchor=vector(m,'CWField',(0.,0.,0.,0.))
    patch=v(m,'Patch4',u.MaterialExpressionAppendVector)
    wire(anchor,patch,'A')
    if not L.connect_material_expressions(anchor,'A',patch,'B'):raise RuntimeError('CWField scale')
    texmap=v(m,'Map',u.MaterialExpressionTextureObjectParameter,parameter_name='CWMap',texture=must('/Engine/EngineResources/DefaultTexture'))
    contact=extra(m,'Contact',shader('contact'),dict(Base=source,Eye=cam,Pos=p,Patch=patch,LocalMap=texmap,Reach=active))
    prop(contact,mp.MP_NORMAL)
    if not creek:wire(contact,tag(m,'HM41_Reeds'),'WaveNormal')
    mod('Roughness','''float dist=length(P-Cam);
float orig=lerp(lerp(.27,.075+.055*smoothstep(1500.,14000.,dist),Coverage),.34,Foam);
float detail=.5+.24*cos(dot(P.xy,float2(.037,.096))+.83*T)+.26*sin(P.y*.053-T);
float r=Smooth+.031*detail+.069*smoothstep(3000.,16000.,dist);
return lerp(orig,lerp(lerp(.25,r,Coverage),.38,Foam),Reach);''',T=t,Reach=active,Smooth=scalar(m,'CWSmooth',.079 if creek else .053))
    # Fade caustics by real receiver depth, daylight and range, retain the original lake.
    ca=old('Caustics').replace('float3 sun =','float D=length(toSurface);\n[branch] if(Reach>.999 && (D>=16000.||Daylight<.002))return float3(1.,1.,1.);\nfloat3 sun =')
    ca=ca.replace('float f = frac(Clock/60.0)*32;', 'float f=frac(Clock/lerp(60.,17.,Reach))*32.;')
    ca=ca.replace('return 1 + web*weight*3.0;', '''float v2=Strength*Daylight*Coverage*smoothstep(1.,13.,depth)*exp(-depth*.009)*(1.-smoothstep(8000.,16000.,D));
float bank=1.-smoothstep(1.,11.,depth);
return (1.+web*lerp(weight*3.,v2*2.24,Reach))*(1.-.119*bank*Reach);''')
    mod('Caustics',ca,Reach=active)
    if creek:
        vol=tag(m,'Volume')
        for each,keyname,rgb in [('AbsorptionCoefficients','NativeAbsorptionPerCm',(.00348,.00136,.00217)),('ScatteringCoefficients','NativeScatteringPerCm',(.00026,.00049,.00042))]:
            mix=extra(m,each,'float s=saturate(Depth.a);return lerp(Old.rgb,float3('+','.join(str(f) for f in rgb)+')*(.69+.35*s),Reach);',dict(Old=tag(m,keyname),Depth=flow,Reach=active))
            wire(mix,vol,each)
    save(m)
    if not creek:
        mi=derive(donor,'MI_CW2_'+key)
        L.set_material_instance_parent(mi,m)
        for k,v0 in [('NativeWaveScale',.12 if cup else .225),('NativeCausticStrength',.18 if cup else .31),('NormalSlope',.87)]:
            L.set_material_instance_scalar_parameter_value(mi,k,v0)
        for k,arg in [('NativeAbsorptionPerCm',(.0048,.00182,.00206,0.) if cup else (.00374,.00118,.00146,0.)),('NativeScatteringPerCm',(.00016,.00041,.00047,0.))]:
            L.set_material_instance_vector_parameter_value(mi,k,u.LinearColor(*arg))
        L.update_material_instance(mi);save(mi)
import traceback
failed=[]
for k in (['Spring','Cup'] if spring_only else ['Spring','Cup','Stream']):
    try:water(k)
    except Exception as err:
        failed.append(k)
        print('CW2 FAILURE',k,str(err)[:1450],flush=True)
        traceback.print_exc()
def extra_piece(key):
    orig=must(donors[key])
    m=derive(orig,'M_CW2_'+key)
    n=L.get_material_property_input_node(m,mp.MP_BASE_COLOR)
    code=textprop(L.get_material_property_input_node(orig,mp.MP_BASE_COLOR),'code')
    if key=='Stone':
        code=code.replace('float damp=max(Wet*.65,1.-smoothstep(-30.,5.,waterline));','''float capillary=(1.-smoothstep(-32.1,-21.+5.*patches,waterline));
float damp=max(Wet*.65,max(capillary, .5*(1.-smoothstep(-31.,1.,waterline))));''').replace('c*=lerp(.67,1.048,pits)*lerp(1.,.78,damp);','c*=lerp(.67,1.048,pits)*lerp(1.,.68,damp);')
        body(n,code)
    elif key=='Drift':
        off=extra(m,'Floating','''if(abs(Flag.x-7.)>.2)return float3(0.,0.,0.);
float s=.009*dot(Pos.xy,float2(.73,1.));
float q=1.-smoothstep(3000.,4400.,length(Pos-Eye));
return float3(1.18*sin(.74*T+s),.87*cos(.57*T+s),.26+.16*sin(1.82*T+s))*q;''',dict(Flag=uv(m,1),Pos=pos(m),Eye=eye(m),T=clock(m)))
        prop(off,mp.MP_WORLD_POSITION_OFFSET)
    else:
        body(n,shader('jets'))
        connect_inputs(n,dict(Pos=pos(m),Eye=eye(m)))
        ins=dict(zip([str(xx.get_editor_property('input_name')) for xx in n.get_editor_property('inputs')],L.get_inputs_for_material_expression(m,n)))
        ph=extra(m,'Seed','return UV.x;',dict(UV=uv(m,1)),1)
        off=extra(m,'Drops',shader('outflow'),dict(LocalCm=ins['LocalCm'],Profile=uv(m,2),Clock=clock(m),Phase=ph,Pos=pos(m),Eye=eye(m)))
        prop(off,mp.MP_WORLD_POSITION_OFFSET)
    save(m)
    return m
for item in ([] if spring_only else ['Stone','Drift']):
    try:extra_piece(item)
    except Exception as err:
        failed.append(item)
        print('CW2 FAILURE',item,str(err)[:1450],flush=True)
        traceback.print_exc()
jets=extra_piece('Jets')
name='SM_CW2_Outflow'
if not spring_only or not E.does_asset_exist(out+'/'+name):
    sm=must(out+'/'+name) if E.does_asset_exist(out+'/'+name) else import_piece(name)
    sm.modify()
    sm.set_material(0,jets)
    ns=sm.get_editor_property('nanite_settings');ns.enabled=False;sm.set_editor_property('nanite_settings',ns)
    sm.set_editor_property('positive_bounds_extension',u.Vector(4,4,3))
    sm.set_editor_property('negative_bounds_extension',u.Vector(4,4,3))
    import runpy
    runpy.run_path(str(Path(__file__).resolve().parents[2]/'Fluids/HedgeWaterCloseout/mesh_policy.py'))['apply'](sm)
    save(sm)
if failed:raise RuntimeError('Reauthor '+str(failed))
record('packages',made)
print('CW2 COMPLETE',len(made),flush=True)
