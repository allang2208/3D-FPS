"""TownEnergy Amber R3: shared ore fracture and chapel stone, no new textures."""
import unreal as u

P=u.MaterialProperty
lib=u.MaterialEditingLibrary
ore='/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_Fracture'
rock='/Game/UnrealNormandy/Textures/T_StoneSurface_01A_'

def shade(key,mat,expr,formula,scalar,connect):
    def sample(path,y,uv):
        tex=u.load_asset(path)
        if not tex:raise RuntimeError(path)
        tc=u.TextureCompressionSettings
        kind={tc.TC_NORMALMAP:'NORMAL',tc.TC_MASKS:'MASKS',tc.TC_GRAYSCALE:'GRAYSCALE' if tex.srgb else 'LINEAR_GRAYSCALE',
              tc.TC_ALPHA:'ALPHA'}.get(tex.get_editor_property('compression_settings'),'COLOR' if tex.srgb else 'LINEAR_COLOR')
        if tex.get_editor_property('virtual_texture_streaming'):kind='VIRTUAL_'+kind
        n=expr(u.MaterialExpressionTextureSample,-1190,y,texture=tex,
            sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+kind))
        if not lib.connect_material_expressions(uv,'',n,'UVs'):raise RuntimeError('Texture UV '+path)
        return n
    uv=expr(u.MaterialExpressionTextureCoordinate,-2050,-420)
    time=expr(u.MaterialExpressionTime,-1420,650)
    eye=expr(u.MaterialExpressionEyeAdaptationInverse,-1390,835)
    if key in ('Crystal','Dark'):
        active=key=='Crystal'
        mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        mat.set_editor_property('allow_translucent_custom_depth_writes',True)
        rim=expr(u.MaterialExpressionFresnel,-1290,370,exponent=2.65)
        normal=expr(u.MaterialExpressionPixelNormalWS,-1900,40)
        view=expr(u.MaterialExpressionCameraVectorWS,-1890,230)
        # Two samples of the same texture. A small view-dependent offset separates
        # fine inclusions from the polished faces without reading the scene colour.
        deeper=formula('return U*.77 + float2(.271,.419) + .054*V.xy;',dict(U=uv,V=view),-940)
        deeper.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT2)
        shallow=sample(ore,-650,uv)
        deep=sample(ore,-330,deeper)
        args=dict(S=shallow,D=deep,F=rim,Nw=normal)
        pigment="""float line=saturate(.71*S.r+.53*D.r);
float face=saturate(.43+dot(Nw,float3(.21,-.12,.16))+.16*S.g+.1*D.b);
float3 honey=lerp(float3(.28,.065,.005),float3(.91,.486,.055),face);
return lerp(honey,float3(1.,.74,.29),saturate(.57*line+.26*F));"""
        if not active:
            pigment=pigment.replace('return lerp(honey','return .80*lerp(honey').replace('.57*line','.74*line')
        connect(formula(pigment,args,-535),P.MP_BASE_COLOR)
        scalar(P.MP_METALLIC,.035,-305)
        scalar(P.MP_ROUGHNESS,.084 if active else .177,-142)
        # Preserve broad, saturated facets. The old .34 centre opacity let the sky dominate.
        opacity='return min(.963,.765+.15*F+.058*S.g+.035*S.r);' if active else 'return min(.98,.855+.085*F+.04*S.g);'
        connect(formula(opacity,dict(F=rim,S=shallow),94,True),P.MP_OPACITY)
        if active:
            glow="""float l=saturate(.65*S.r+.57*D.r);
float pulse=.96+.04*sin(Sec*1.49);
float f=saturate(.38*S.g+.32*D.g+.23*D.b+.13*Nw.z);
float3 body=lerp(float3(.205,.059,.003),float3(.97,.41,.018),f);
return (body+float3(1.,.63,.18)*(.83*l+.70*F))*pulse*clamp(Inv.x,.18,18.);"""
            args.update(Inv=eye,Sec=time)
        else:
            # Static amber mineral tint only. No running pulse, active veins or point light.
            glow="""float k=.077+.066*D.g+.057*S.b+.15*F+.122*S.r+.049*abs(Nw.x);
return float3(1.,.436,.046)*k*clamp(Inv.x,.16,14.);"""
            args.update(Inv=eye)
        connect(formula(glow,args,380),P.MP_EMISSIVE_COLOR)
    elif key in ('Rock','Receiver'):
        base=sample(rock+'BaseColor',-620,uv)
        n=sample(rock+'Normal',-260,uv)
        packed=sample(rock+'RHAOM',55,uv)
        connect(formula("""float g=dot(B,float3(.27,.63,.1));
float3 stone=lerp(g.xxx,B,.51)*float3(.805,.815,.84);
return stone*lerp(.67,1.12,M.b);""",dict(B=base,M=packed),-510),P.MP_BASE_COLOR)
        connect(n,P.MP_NORMAL)
        connect(formula('return clamp(.28+.51*M.r+.11*M.g,.36,.86);',dict(M=packed),-142,True),P.MP_ROUGHNESS)
        connect(formula('return .54+.46*M.b;',dict(M=packed),86,True),P.MP_AMBIENT_OCCLUSION)
        if key=='Receiver':
            disabled=expr(u.MaterialExpressionScalarParameter,-1200,1040,parameter_name='Blackout',
                default_value=0.,use_custom_primitive_data=True,primitive_data_index=0)
            pool=sample(ore,410,uv)
            connect(formula("""float2 d=U-.5;
float fade=1.-smoothstep(.025,.42,length(d));
float wash=saturate(.82*C.r+.73*C.g+.24*C.b);
return float3(1.,.492,.089)*(.09+wash*wash*1.19)*fade*(.88+.12*sin(Sec*1.49))*(1.-Off)*clamp(Inv.x,.16,18.);""",
                            dict(C=pool,Sec=time,U=uv,Off=disabled,Inv=eye),435),P.MP_EMISSIVE_COLOR)
    else:
        mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
        if key=='Veins':
            emit=formula('return float3(1.,.66,.185)*(4.05+.64*sin(Sec*1.49))*clamp(Inv.x,.28,22.);',
                         dict(Sec=time,Inv=eye),65)
        else:
            emit=formula('return float3(1.,.61,.1)*(4.19+2.41*sin(Sec*2.3+U.x*12.))*clamp(Inv.x,.25,20.);',
                         dict(Sec=time,U=uv,Inv=eye),65)
            connect(formula("""float phase=U.x*6.2831853;
float a=phase+Sec*(.73+U.y*.39);
return float3(10.5*sin(a),9.*cos(a),73.5*sin(.78*a));""",dict(Sec=time,U=uv),360),P.MP_WORLD_POSITION_OFFSET)
        connect(emit,P.MP_EMISSIVE_COLOR)
