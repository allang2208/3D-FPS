"""Build the obelisk's directional beam and separate spherical focus. Leaves V5 intact."""
from pathlib import Path
import json
import unreal as u

project = Path(__file__).resolve().parents[3]
folder = "/Game/Monsters/MineZombies/MagicCrystalObelisk/LanceV6/Materials"
out = (project/"Content").resolve().parent/"ArtProduction/MagicCrystalObelisk/LanceV6_20261212"
out.mkdir(exist_ok=True,parents=True)
lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
lib.make_directory(folder)
saved = {}

# Axis is the cylinder's local +Z in world space. Normalize face angle against
# the transverse view ray. Aiming down the shaft no longer kills the core.
beam = """
float3 axisWS = normalize(AxisWS);
float3 v = normalize(ToCamera);
float3 n = normalize(ShadingNormal);
float3 across = v - axisWS * dot(axisWS,v);
float align = abs(dot(n,across)) * rsqrt(max(1e-6,dot(across,across)));
float r2 = saturate(1.0 - align*align);
float axial = dot(PosWS - CenterWS,axisWS);
float wave = (axial + PulseOffset)*.0273182; // One wavefront every 230 cm.
float crest = pow(saturate(.5+.5*cos(wave)),135.);
float trail = pow(saturate(.5+.5*cos(wave+.34)),12.);
float swirl = UV.x*37.6991 + axial*.023 - Seconds*13.;
float streak = pow(saturate(.5+.5*sin(swirl+1.6*sin(swirl*.5+Seconds*5.))),6.);
float band = pow(saturate(.5+.5*cos(wave)),11.);
float glow = (1.-smoothstep(.51,1.,r2))*(.85+.25*streak+.15*band);
float core = exp2(-r2*10.);
float spine = exp2(-r2*56.);
float3 col = float3(.008,.27,3.5)*glow + float3(.02,2.4,7.6)*core
           + float3(5.5,8.8,9.5)*spine + float3(.04,.8,2.2)*band*glow;
col += (float3(.24,1.7,4.5)*crest + float3(.01,.36,.77)*trail) * smoothstep(.15,.55,r2);
float cap = smoothstep(.93,.995,abs(dot(n,axisWS)));
col = lerp(col,float3(.05,.85,3.7),cap);
// Only the inside wall is visible if a player stands in the beam.
// Keep the source and marching rings legible without a full-screen flash.
if (Side < 0.) {
    float atten = smoothstep(.05,.82,abs(dot(v,axisWS)))*smoothstep(60.,190.,DepthCM);
    col = float3(.003,.064,.28)*(.45+.42*band+.43*streak);
    col += (float3(.06,.6,1.8)*crest + float3(.007,.17,.50)*trail)*(.77+.23*sin(swirl));
    col *= atten;
}
return col * smoothstep(26.,128.,DepthCM) * clamp(InvExposure.x,.32,4.);
"""
focus = """
float f = saturate(abs(dot(normalize(ShadingNormal),normalize(ToCamera))));
float r2 = 1.-f*f;
float spin = UV.x*31.4159 + UV.y*14. - Seconds*10.;
float halo = exp2(-r2*4.8)*(1.-smoothstep(.68,1.,r2));
float arc = exp2(-320.*(r2-.53)*(r2-.53))*(.62+.38*sin(spin));
float3 col = float3(.018,.74,6.)*halo + float3(.44,4.,10.)*exp2(-r2*7.)
           + float3(6.,8.,10.)*exp2(-r2*30.) + float3(.015,.32,1.5)*arc;
return col*(.94+.06*cos(Seconds*19.))*smoothstep(38.,156.,DepthCM)*clamp(InvExposure.x,.32,4.);
"""

def build(name,code,shaft):
    path = folder+"/"+name
    tools = u.AssetToolsHelpers.get_asset_tools()
    m = lib.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    ed.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode",u.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided",shaft)
    sources = dict(ShadingNormal=u.MaterialExpressionPixelNormalWS, ToCamera=u.MaterialExpressionCameraVectorWS,
                   UV=u.MaterialExpressionTextureCoordinate, Seconds=u.MaterialExpressionTime, DepthCM=u.MaterialExpressionPixelDepth)
    sources["InvExposure"]=u.MaterialExpressionEyeAdaptationInverse
    if shaft:
        sources.update(PulseOffset=u.MaterialExpressionScalarParameter,AxisWS=u.MaterialExpressionObjectOrientation,Side=u.MaterialExpressionTwoSidedSign,
                       PosWS=u.MaterialExpressionWorldPosition, CenterWS=u.MaterialExpressionObjectPositionWS)
    n=ed.create_material_expression(m,u.MaterialExpressionCustom,-455,-110)
    n.set_editor_property("desc","Obelisk | "+name)
    n.set_editor_property("code",code)
    n.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT3)
    args=[]
    for key in sources:
        p=u.CustomInput()
        p.set_editor_property("input_name",key)
        args.append(p)
    n.set_editor_property("inputs",args)
    for i,(key,cls) in enumerate(sources.items()):
        source=ed.create_material_expression(m,cls,-950,145*i-380)
        if key=="PulseOffset":source.set_editor_property("parameter_name","PulseOffset")
        if key=="InvExposure":
            white=ed.create_material_expression(m,u.MaterialExpressionConstant3Vector,-1210,145*i-380)
            white.set_editor_property("constant",u.LinearColor(1.,1.,1.,1.))
            if not ed.connect_material_expressions(white,"",source,"LightValueInput"):raise RuntimeError(key)
        if not ed.connect_material_expressions(source,"",n,key): raise RuntimeError(name+"."+key)
    if not ed.connect_material_property(n,"",u.MaterialProperty.MP_EMISSIVE_COLOR):raise RuntimeError(name)
    opacity=ed.create_material_expression(m,u.MaterialExpressionConstant,-455,405)
    opacity.set_editor_property("r",1.)
    ed.connect_material_property(opacity,"",u.MaterialProperty.MP_OPACITY)
    ed.recompile_material(m)
    if not lib.save_loaded_asset(m,False):raise RuntimeError(name)
    saved[name]=m.get_path_name()
    u.log("MCO_V6_SAVED "+m.get_path_name())

build("M_MCO_VortexLance",beam,True)
build("M_MCO_EyeFlare",focus,False)
(out/"materials.json").write_text(json.dumps(saved,indent=2),encoding="utf-8")
