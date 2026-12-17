# Helpers shared by all water families. Only author on the private stage.
from pathlib import Path
exec((Path(__file__).parent/'host.py').read_text(encoding='utf8'))
from catalog import *
import re, traceback
from collections import OrderedDict
tools=u.AssetToolsHelpers.get_asset_tools()
E.make_directory(out)
products={}
def save(a):
    if isinstance(a,u.Material):
        errors=L.recompile_material(a)
        if errors:raise RuntimeError(str(errors)[:1900])
    if not E.save_loaded_asset(a,False):raise RuntimeError('Cannot save '+a.get_name())
    products[a.get_name()]=a.get_path_name().split('.')[0]
    print('CW2 saved',a.get_name(),flush=True)
def duplicate(a,name):
    path=out+'/'+name
    obj=must(path) if E.does_asset_exist(path) else E.duplicate_asset(a.get_path_name().split('.')[0],path)
    if not obj or obj==a:raise RuntimeError('Unable to derive '+path)
    obj.modify()
    return obj
def node(m,key,cls,**kw):
    label='CWR.'+key
    a=next((x for x in nodes(m) if textprop(x)=='CWR.'+key),None)
    if not a:a=L.create_material_expression(m,cls,-1380,2210+len(nodes(m))*63)
    a.set_editor_property('desc',label)
    for k,v in kw.items():a.set_editor_property(k,v)
    return a
def wire(src,dst,name):
    n,pin=src if isinstance(src,tuple) else (src,'')
    if not L.connect_material_expressions(n,pin,dst,name):raise RuntimeError('Connection failed '+name+' from '+n.get_name())
def prop(n,p):
    a,pin=n if isinstance(n,tuple) else (n,'')
    if not L.connect_material_property(a,pin,p):raise RuntimeError(str(p))
def inputs(n,kw):
    pins=[pin for pin in n.get_editor_property('inputs') if str(pin.get_editor_property('input_name')) not in ('','None')]
    names=[str(pin.get_editor_property('input_name')) for pin in pins]
    for key in kw:
        if key not in names:
            i=u.CustomInput();i.set_editor_property('input_name',key);pins.append(i)
    n.set_editor_property('inputs',pins)
    for k,v in kw.items():wire(v,n,k)
def custom(m,key,code,size=3,**kw):
    o=node(m,key,u.MaterialExpressionCustom,code=code,output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(size)))
    inputs(o,kw)
    return o
def existing(m,key):return next(n for n in nodes(m) if textprop(n)==key)
def scalar(m,key,x):return node(m,key,u.MaterialExpressionScalarParameter,parameter_name=key,default_value=x)
def vector(m,key,arg):return node(m,key,u.MaterialExpressionVectorParameter,parameter_name=key,default_value=u.LinearColor(*arg))
def lit(m,cls,key):return node(m,key,cls)
def named(m,key):return next(n for n in nodes(m) if n.get_name()==key)
def anchor(m,orig,field):
    n=L.get_material_property_input_node(orig,field)
    output=str(L.get_material_property_input_node_output_name(orig,field))
    if output=='None':output=''
    return (named(m,n.get_name()),output)
def code(n,c):
    n.modify();n.set_editor_property('code',c)
    return n
def program(f):return (here/(f+'.ush')).read_text(encoding='utf8')
def spectrum(src_code):
    terms=re.findall(r'\{[^{}]*sincos[^{}]*\}',src_code)
    if len(terms)<21:raise RuntimeError('Missing wave spectrum')
    s='float D=distance(CWView,CWSurface);float2 p=Position.xy*.01;float h=0.;float2 slope=0.;\n'
    s+='\n'.join(terms[:3])
    for i,j,d in ((3,7,16000),(7,13,8000),(13,21,3000)):
        s+='{float w=1.-smoothstep(%d.,%d.,D);[branch] if(w>0.){\n'%(d,round(d*1.12))
        s+='\n'.join(terms[i:j]).replace('slope +=','slope +=w*').replace('h +=','h +=w*')+'\n}}\n'
    return s+'return float3(h,slope)*WaveHeightScale;'
def collection():
    name='MPC_CWR_Weather'
    if E.does_asset_exist(out+'/'+name):c=must(out+'/'+name)
    else:
        c=tools.create_asset(name,out,u.MaterialParameterCollection,u.MaterialParameterCollectionFactoryNew())
        p=u.CollectionVectorParameter();p.set_editor_property('parameter_name','WaterStorm')
        p.set_editor_property('default_value',u.LinearColor(0,0,0,0))
        c.set_editor_property('vector_parameters',[p])
    save(c);return c
def contact(m,p,eye,base):
    q=vector(m,'CWField',(0.,0.,0.,0.))
    patch=node(m,'Patch4',u.MaterialExpressionAppendVector)
    wire(q,patch,'A');wire((q,'A'),patch,'B')
    tex=node(m,'Map',u.MaterialExpressionTextureObjectParameter,parameter_name='CWMap',texture=must('/Engine/EngineResources/DefaultTexture'))
    s=(here.parent/'ClearwaterV2/contact.ush').read_text(encoding='utf8')
    return custom(m,'Contact',s,Base=base,Eye=eye,Pos=p,Patch=patch,LocalMap=tex,Reach=scalar(m,'CWEnabled',1.))
def spill(m,orig,key,eye,p):
    # Keep flight time, mouth matching, instance phase, motion and opacity
    # channels. Suppress distant octaves before removing their texture fetches.
    n=next(n for n in nodes(orig) if 'float4 broad=' in textprop(n,'code') or 'float3 turbA =' in textprop(n,'code'))
    c=textprop(n,'code')
    if key=='Falls':
        c=c.replace('float3 turbB = Texture2DSampleLevel(TurbNoise, TurbNoiseSampler, warpUV2, 0).rgb;', '''float3 turbB=turbA;
[branch] if(medium>0.)turbB=lerp(turbA,Texture2DSampleLevel(TurbNoise, TurbNoiseSampler, warpUV2,0).rgb,medium);''')
        c=c.replace('float billow2 = Texture2DSampleLevel(BillowWisp, BillowWispSampler, billowUV2, 0).r;', '''float billow2=billow1;
[branch] if(nearby>0.)billow2=lerp(billow1,Texture2DSampleLevel(BillowWisp,BillowWispSampler,billowUV2,0).r,nearby);''')
        c=c.replace('float4 v8 = Texture2DSampleLevel(FlowNoise, FlowNoiseSampler, v8UV, 1);','float4 v8=.5; [branch] if(medium>0.)v8=lerp(v8,Texture2DSampleLevel(FlowNoise,FlowNoiseSampler,v8UV,1),medium);')
        c=c.replace('float q = Clock - f * flightT;', 'float q=Clock-f*flightT+.042*nearby*sin(streamId*7.73+Clock*3.4-f*5.);')
        c=c.replace('float foam = saturate(billowFoam + paddleFoam + plungeFoam);','float foam=saturate(.74*billowFoam+.89*paddleFoam+plungeFoam*(.92+.08*sin(q*7.1)));')
    else:
        c=c.replace('float q=T+Phase-f*Meta.y;', 'float q=T+Phase-f*Meta.y+.052*nearby*sin(Phase+Meta.x*2.1+T*3.2-f*6.2);')
        c=c.replace('fine=lerp(broad,Texture2DSampleLevel(NoiseTex,NoiseTexSampler,small,0),Detail);','[branch] if(nearby>0.)fine=lerp(broad,Texture2DSampleLevel(NoiseTex,NoiseTexSampler,small,0),Detail*nearby);')
    c='float gap=distance(CWView,CWSurface);float nearby=1.-smoothstep(3000.,4100.,gap);float medium=1.-smoothstep(8000.,9400.,gap);\n'+c
    dst=code(named(m,n.get_name()),c)
    inputs(dst,dict(CWView=eye,CWSurface=p))
