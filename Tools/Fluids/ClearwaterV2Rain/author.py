from pathlib import Path
exec((Path(__file__).parent/'compile_water.py').read_text(encoding='utf8'))
climate=collection()
normals={'Stream','Spring','Cup','Pond','Fountain','Basin','Clear','Puddle','Canal','Drips','Lake','Karst','Wash'}
outdoor={'Stream','Spring','Cup','Pond','Fountain','Basin','Clear'}
# Reparent each production instance individually. Analytic flow, color,
# underwater appearance, trough, downstream and cataract parameters survive.
families=OrderedDict(Stream=['River','Stream'],Spring=['Spring'],Cup=['Cup'],Pond=['Pond'],
                    Basin=['Basin'],Fountain=['Fountain','Gothic','Roman'],Puddle=['Puddle'],
                    Clear=['Clear'],Lake=['Lake','Trough'],Canal=['Canal','Brook','Terrace','Tailrace','Moat'],
                    Drips=['Drips'],Karst=['Karst'],Wash=['Wash'],Falls=['Falls'],Overflow=['Overflow'],Sheet=['Sheet'])
def work(key):
    base=must(plan[key]).get_base_material()
    m=duplicate(base,'M_CWR_'+key)
    p=node(m,'Surface',u.MaterialExpressionWorldPosition,world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    eye=lit(m,u.MaterialExpressionCameraPositionWS,'Eye')
    time=lit(m,u.MaterialExpressionTime,'Clock')
    if key not in normals:
        spill(m,base,key,eye,p)
        save(m)
        return m
    if key in outdoor:
        storm=node(m,'Storm',u.MaterialExpressionCollectionParameter,collection=climate,parameter_name='WaterStorm')
    if key not in ('Spring','Cup','Stream'):
        for n in nodes(base):
            c=textprop(n,'code')
            if 'sincos(' not in c or 'WaveHeightScale' not in c:continue
            dst=code(named(m,n.get_name()),spectrum(c))
            inputs(dst,dict(CWView=eye,CWSurface=p))
    if key=='Stream':
        # The creek sample and the lake share one section. Keep its exact high
        # speed branch. Remove the 45-term fallback, including at the mouth.
        code(existing(m,'CW2.Reach'),'return 1.;')
        wave=existing(m,'NativeWater20260926.Spectrum')
        c=textprop(existing(base,'NativeWater20260926.Spectrum'),'code')
        code(wave,c[c.index('float D=distance(Eye,Position);'):])
        stream=existing(m,'NativeWater20260926.Normal')
        original=textprop(existing(base,'NativeWater20260926.Normal'),'code')
        current=original[original.index('float D=length(Pos-Eye);'):]
        current=current[:current.index('return normalize(lerp(orig,stream,Reach));')]
        code(stream,program('lake')+'\n{\n'+current+'\nreturn normalize(lerp(still,stream,moving));\n}')
        inputs(stream,dict(Wind=storm))
    # The forest pond has a pre-existing weather layer. Bypass it at its
    # own pre-rain anchor. The shared impact + wake node stays connected.
    incoming=existing(m,'HillsWet20261111.WaterNormalAnchor') if key=='Pond' else anchor(m,base,mp.MP_NORMAL)
    rough=anchor(m,base,mp.MP_ROUGHNESS)
    if key not in ('Spring','Cup','Stream'):
        if key in ('Fountain','Basin','Pond','Puddle'):
            original=existing(m,'NativeWater20260926.Normal')
            weight={'Fountain':.66,'Basin':.51,'Pond':.84,'Puddle':.88}[key]
            code(original,'return normalize(float3(Base.xy*'+str(weight)+'+(-Wave.yz*.8+Field.xy)*Coverage,max(.44,Base.z)));')
            caustic=existing(m,'NativeWater20260926.Caustics')
            cc=textprop(existing(base,'NativeWater20260926.Caustics'),'code')
            cc=cc.replace('float3 sun =','[branch] if(Daylight<.002||length(toSurface)>16000.)return float3(1.,1.,1.);\nfloat3 sun =')
            cc=cc.replace('2500,9000','8000,16000').replace('Clock/60.0','Clock/23.0').replace('weight*3.0','weight*1.75')
            if key=='Puddle':cc='return float3(1.,1.,1.);'
            code(caustic,cc)
        if key in ('Fountain','Basin','Pond'):
            vol=existing(m,'NativeWater20260926.Volume')
            absorption=existing(m,'NativeWater20260926.NativeAbsorptionPerCm')
            coeff={'Fountain':(.0037,.00116,.00149),'Basin':(.00386,.0013,.00158),'Pond':(.00435,.00173,.00243)}[key]
            medium=custom(m,'Absorption','return lerp(Src.rgb,float3('+','.join(str(x) for x in coeff)+'),.62);',Src=absorption)
            wire(medium,vol,'AbsorptionCoefficients')
        if key in ('Canal','Drips','Lake','Clear','Karst','Wash'):
            incoming=custom(m,'Lapping','''float d=distance(P,Eye);
float2 s=0.;
[branch] if(d<9400.) {
float2 w=sin(P.xy*float2(.045,.066)+P.yx*.028+T*float2(1.4,-1.7));
s=w*(1.-smoothstep(8000.,9400.,d));
[branch] if(d<3900.)s+=.45*(1.-smoothstep(3000.,3900.,d))*sin(.21*P.xy+.113*P.yx+w*1.9+T*float2(-3.8,4.3));
}
return normalize(float3(N.xy+Amp*s,max(.33,N.z)));''',N=incoming,P=p,Eye=eye,T=time,Amp=scalar(m,'CWLap',.005 if key in ('Karst','Wash','Drips') else .013))
        incoming=contact(m,p,eye,incoming)
    if key in outdoor:
        flow=existing(m,'NativeWater20260926.VertexRGBA') if key=='Stream' else None
        origin=next((n for n in nodes(m) if textprop(n,'parameter_name')=='SpringOrigin'),None)
        exposure=scalar(m,'CWOpenSky',1.)
        if key=='Stream':
            exposure=custom(m,'Cover','''float2 edge=abs(P.xy-float2(5850.,57500.))-float2(248.,930.);
return smoothstep(-18.,42.,max(edge.x,edge.y))*smoothstep(.004,.052,Flow.a);''',1,P=p,Flow=flow)
        if key=='Spring':
            exposure=custom(m,'Cover','''float2 v=abs(P.xy-Origin.xy);
return Open*smoothstep(102.,126.,max(max(v.x,v.y),.707107*(v.x+v.y)));''',1,P=p,Open=exposure,Origin=origin)
        spacing={'Stream':53.,'Pond':45.,'Spring':42.,'Cup':27.,'Basin':27.,'Fountain':39.,'Clear':54.}[key]
        response=custom(m,'Rain',program('rain'),P=p,Eye=eye,T=time,Storm=storm,Exposure=exposure,Spacing=scalar(m,'CWSpacing',spacing))
        incoming=custom(m,'WetNormal','return normalize(float3(N.xy+Rain.xy,N.z));',N=incoming,Rain=response)
        if key in ('Spring','Cup'):wire(incoming,existing(m,'HM41_Reeds'),'WaveNormal')
        rough=custom(m,'WetRough','return min(.91,R+Rain.z);',1,R=rough,Rain=response)
    elif key in ('Canal','Drips','Lake','Wash'):
        rough=custom(m,'MicroRough','return clamp(R+.016*(.5+.5*sin(dot(P.xy,float2(.081,.023))+T*.68)),.058,.68);',1,R=rough,P=p,T=time)
    prop(incoming,mp.MP_NORMAL)
    prop(rough,mp.MP_ROUGHNESS)
    save(m)
    return m

links={}
fail=[]
if '-cwresume' in u.SystemLibrary.get_command_line().lower():
    links.update(json.loads((batch/'materials.json').read_text()))
    products.update(json.loads((batch/'packages.json').read_text()))
for key,aliases in families.items():
    if all(k in links for k in aliases):continue
    try:
        parent=work(key)
        for label in aliases:
            a=must(plan[label])
            inst=parent
            if isinstance(a,u.MaterialInstanceConstant):
                inst=duplicate(a,'MI_CWR_'+label)
                L.set_material_instance_parent(inst,parent)
                L.update_material_instance(inst);save(inst)
            links[label]=[a.get_path_name(),inst.get_path_name()]
    except Exception as exc:
        print('CW2 FAILURE',key,str(exc)[:1400],flush=True)
        traceback.print_exc()
        fail.append(key)
record('materials',links)
record('packages',products)
if fail:raise RuntimeError('Failed groups '+str(fail))
print('CW2 COMPLETE',len(products),len(links),flush=True)
