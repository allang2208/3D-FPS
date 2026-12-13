"""Bindings for Amber R4. Reuses 01A chapel scans and the ore crystal fracture map."""
from pathlib import Path
import unreal as u

HERE=Path(__file__).resolve().parent
P=u.MaterialProperty
lib=u.MaterialEditingLibrary
ore='/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_Fracture'
stone='/Game/UnrealNormandy/Textures/T_StoneSurface_01A_'


def wire(a,b,slot='',pin=''):
    if not lib.connect_material_expressions(a,pin,b,slot):
        raise RuntimeError(f'Unbound {a.get_name()}.{pin} -> {b.get_name()}.{slot}')


def shade(key,mat,expr,formula,scalar,connect,root):
    def sample(path,y,uv=None,rgba=False):
        t=u.load_asset(path)
        if not t:raise RuntimeError('Missing '+path)
        tc=u.TextureCompressionSettings
        kind={tc.TC_NORMALMAP:'NORMAL',tc.TC_MASKS:'MASKS',tc.TC_GRAYSCALE:'GRAYSCALE' if t.srgb else 'LINEAR_GRAYSCALE',
              tc.TC_ALPHA:'ALPHA'}.get(t.get_editor_property('compression_settings'),'COLOR' if t.srgb else 'LINEAR_COLOR')
        if t.get_editor_property('virtual_texture_streaming'):kind='VIRTUAL_'+kind
        sampler=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+kind)
        if uv is None:return expr(u.MaterialExpressionTextureObject,-1150,y,texture=t,sampler_type=sampler)
        n=expr(u.MaterialExpressionTextureSample,-1450,y,texture=t,sampler_type=sampler)
        wire(uv,n,'UVs')
        if not rgba:return n
        both=expr(u.MaterialExpressionAppendVector,-1100,y)
        wire(n,both,'A')
        wire(n,both,'B','A')
        return both

    def block(code,inputs,outputs):
        custom=expr(u.MaterialExpressionCustom,-555,-80,code=code,desc='AmberR4_'+key,
                    output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
        args=[]
        for k in inputs:
            v=u.CustomInput()
            v.set_editor_property('input_name',k)
            args.append(v)
        custom.set_editor_property('inputs',args)
        pins=[]
        for k,(_,channels) in outputs.items():
            v=u.CustomOutput()
            v.set_editor_property('output_name',k)
            v.set_editor_property('output_type',getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(channels)))
            pins.append(v)
        custom.set_editor_property('additional_outputs',pins)
        for k,n in inputs.items():wire(n,custom,k)
        connect(custom,P.MP_BASE_COLOR)
        for k,(prop,_) in outputs.items():
            if not lib.connect_material_property(custom,k,prop):raise RuntimeError(key+' '+k)
        return custom

    def uv_expression(code,values,y):
        n=formula(code,values,y)
        n.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT2)
        return n

    def vec_local(n,y):
        xf=expr(u.MaterialExpressionTransform,-1300,y,
                transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
                transform_type=u.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
        wire(n,xf)
        return xf

    def time():return expr(u.MaterialExpressionTime,-1060,822)
    def eye():return expr(u.MaterialExpressionEyeAdaptationInverse,-1060,1022)
    def uv0():return expr(u.MaterialExpressionTextureCoordinate,-2110,-500)
    def aux():return expr(u.MaterialExpressionTextureCoordinate,-1970,30,coordinate_index=1)
    if key in ('Crystal','Dark'):
        off=float(key=='Dark')
        mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        mat.set_editor_property('allow_translucent_custom_depth_writes',True)
        pos=expr(u.MaterialExpressionWorldPosition,-1990,-840,
                 world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
        point=expr(u.MaterialExpressionTransformPosition,-1320,-840,
                   transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
                   transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
        wire(pos,point)
        norm=vec_local(expr(u.MaterialExpressionPixelNormalWS,-1870,-600),-600)
        view=vec_local(expr(u.MaterialExpressionCameraVectorWS,-1870,-400),-400)
        offline=expr(u.MaterialExpressionConstant,-1120,590,r=off)
        scalar(P.MP_METALLIC,.012,-365)
        scalar(P.MP_SPECULAR,.60,-238)
        # A separate opacity expression keeps stencil/depth passes independent of the optical shader.
        fresnel=expr(u.MaterialExpressionFresnel,-1100,-185,exponent=2.32)
        connect(formula('return min(.97,.805+.155*F+.062*Sleeping);',dict(F=fresnel,Sleeping=offline),-440,True),P.MP_OPACITY)
        block((HERE/'QuartzOptics.ush').read_text(encoding='utf-8'),
              dict(LocalCm=point,CutNormal=norm,ToEye=view,Fracture=sample(ore,15),
                   Silk=sample(root+'/T_TE_Silk',294),Seconds=time(),EyeGain=eye(),Offline=offline),
              dict(GlowOut=(P.MP_EMISSIVE_COLOR,3),RoughnessOut=(P.MP_ROUGHNESS,1)))
        return
    if key in ('Iron','Bronze'):
        # A single packed texture, object-specific burnishing and baked corner contact.
        mat.set_editor_property('used_with_nanite',True)
        source=uv0()
        if key=='Iron':
            mat.set_editor_property('used_with_instanced_static_meshes',True)
            phase=expr(u.MaterialExpressionPerInstanceRandom,-2130,-259)
            source=uv_expression('return U+float2(1.41,.62)*Seed;',dict(U=source,Seed=phase),-840)
        wear=sample(root+'/T_TE_Forged',-520,source,True)
        block("""float relief=saturate(1.-Detail.y);
float polish=saturate(.88*Detail.x+.51*max(0.,Alloy.w-.41));
float corrosion=smoothstep(.45,.91,Alloy.z)*(1.-polish)*lerp(1.35,.55,relief);
float3 mill=lerp(float3(.031,.029,.027),float3(.089,.084,.081),saturate(.75*Alloy.w+relief*.46));
float3 copper=lerp(float3(.196,.087,.016),float3(.59,.345,.125),saturate(.65*Alloy.w+.41*relief));
float3 metal=lerp(mill,copper,IsBrass);
float3 burnish=lerp(float3(.247,.231,.203),float3(.76,.509,.215),IsBrass);
float3 stain=lerp(float3(.079,.029,.011),float3(.037,.068,.046),IsBrass);
float2 slope=(Alloy.rg*2.-1.)*lerp(1.16,.5,polish);
NormalOut=normalize(float3(slope,1.));
RoughOut=clamp(.52-.165*Alloy.w-.195*polish+.24*corrosion+.047*(1.-relief),.202,.78);
MetalOut=saturate(.887+.084*polish-.65*corrosion);
return lerp(lerp(metal,burnish,polish*.84),stain,saturate(corrosion));""",
              dict(Alloy=wear,Detail=aux(),IsBrass=expr(u.MaterialExpressionConstant,-1090,275,r=float(key=='Bronze'))),
              dict(NormalOut=(P.MP_NORMAL,3),RoughOut=(P.MP_ROUGHNESS,1),MetalOut=(P.MP_METALLIC,1)))
        return
    if key in ('Rock','Receiver','Moss'):
        mat.set_editor_property('used_with_nanite',True)
        uv=uv0()
        plan=aux()
        detail=sample(root+'/T_TE_Masonry',412,plan,True)
        base=sample(stone+'BaseColor',-1175,uv)
        n=sample(stone+'Normal',-796,uv)
        orm=sample(stone+'RHAOM',-411,uv)
        fine_coord=uv_expression('return U*3.713+float2(.27,.81);',dict(U=uv),-1540)
        micro=sample(stone+'Normal',-25,fine_coord)
        block("""float C=saturate(Detail.r);
float E=saturate(Detail.g);
float Patina=max(IsMoss,Detail.b);
float stain=Detail.a*(1.-Patina);
float value=dot(B,float3(.265,.638,.097));
float3 limestone=lerp(value.xxx,B,.52)*float3(.82,.835,.851);
limestone*=.85+.18*Packed.b+.095*E;
limestone=lerp(limestone,float3(.311,.276,.216),smoothstep(.43,.94,E)*.61);
float3 lichen=lerp(float3(.027,.036,.009),float3(.109,.118,.036),saturate(value*1.9+E*.58));
float3 result=lerp(limestone,lichen,saturate(Patina*.92));
result=lerp(result,float3(.112,.055,.024),stain*.76);
float2 grain=Broad.xy*.79+Small.xy*(.245+.13*Patina);
NormalOut=normalize(float3(grain,max(.4,Broad.z)));
OcclusionOut=saturate((.57+.43*Packed.b)*(1.-.62*C));
RoughOut=clamp(.37+.41*Packed.r+.115*Patina-.119*E+.013*stain-.135*C,.28,.885);
return result*(1.-.49*C);""",
              dict(Detail=detail,B=base,Packed=orm,Broad=n,Small=micro,
                   IsMoss=expr(u.MaterialExpressionConstant,-1090,716,r=float(key=='Moss'))),
              dict(NormalOut=(P.MP_NORMAL,3),RoughOut=(P.MP_ROUGHNESS,1),OcclusionOut=(P.MP_AMBIENT_OCCLUSION,1)))
        if key=='Receiver':
            off=expr(u.MaterialExpressionScalarParameter,-1280,1180,parameter_name='Blackout',
                     default_value=0.,use_custom_primitive_data=True,primitive_data_index=0)
            pool_uv=uv_expression('return (P-.5)*(560./202.)+.5;',dict(P=plan),1510)
            caustic=sample(root+'/T_TE_Caustic',1530,pool_uv)
            pool=formula("""float t=.49+.32*sin(Sec*1.54-.77);
float falloff=1.-smoothstep(.34,.46,length(U-.5));
float focusBand=lerp(W.r,W.g,t);
float3 light=float3(.86,.335,.047)*W.b*.56+float3(1.,.581,.164)*focusBand*.886;
light+=float3(1.,.862,.554)*pow(saturate(focusBand),3.)*.52;
return light*falloff*(1.-Off)*(.81+.37*Rock.b)*clamp(Inv.x,.139,24.);""",
                         dict(Sec=time(),U=pool_uv,W=caustic,Off=off,Rock=orm,Inv=eye()),1250)
            connect(pool,P.MP_EMISSIVE_COLOR)
        return
    if key=='Veins':
        mat.set_editor_property('used_with_nanite',True)
        mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
        emission=formula("""float mineral=1.-step(.31,Detail.x);
float flicker=pow(saturate(.51+.49*sin(Sec*1.61+Detail.y*6.283)),5.);
float3 tone=lerp(float3(1.,.509,.085),float3(1.,.807,.397),Detail.x);
float flux=lerp(1.45+4.69*Detail.x,1.4+3.21*flicker,mineral);
return tone*flux*(.964+.036*sin(Sec*1.54+Detail.y))*clamp(Inv.x,.185,29.);""",
                         dict(Detail=aux(),Sec=time(),Inv=eye()),0)
        connect(emission,P.MP_EMISSIVE_COLOR)
        return
    if key=='Dust':
        import runpy
        runpy.run_path(str(HERE/'amber_materials.py'))['shade'](key,mat,expr,formula,scalar,connect)
        return
    raise KeyError(key)
