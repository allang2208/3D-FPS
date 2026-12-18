"""V10: one draw per trail, dedicated three-shell mesh, existing V9 rig and textures."""
from pathlib import Path
import json
import runpy
import unreal as u

# Keep Python wrappers for temporary material expressions local. Release them
# while the PythonScriptPlugin and its UObject bridge are still active.
import gc

def publish_molten():
    recipe=runpy.run_path(str(Path(__file__).with_name("step2_import_heavy_hydraulic_ue.py")))
    batch=recipe["PROD"].parent/"V10_Molten_20261215"
    L=u.MaterialEditingLibrary
    wire=recipe["wire"]
    new=L.create_material_expression
    base=recipe["HH_GAME"]
    material=recipe["get_or_create_mat"](base+"/Materials","M_HK416_HH_MoltenWake")
    material.set_editor_property("blend_mode",u.BlendMode.BLEND_ADDITIVE)
    material.set_editor_property("shading_model",u.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided",True)
    material.set_editor_property("used_with_static_lighting",False)

    def scalar(name,value,y):
        n=new(material,u.MaterialExpressionScalarParameter,-930,y)
        n.set_editor_property("parameter_name",name)
        n.set_editor_property("default_value",value)
        return n

    def expression(inputs,code,y):
        n=new(material,u.MaterialExpressionCustom,-270,y)
        n.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT3)
        n.set_editor_property("code",code)
        n.set_editor_property("inputs",[recipe["make_custom_input"](k) for k in inputs])
        for k,v in inputs.items():wire(v,"",n,k)
        return n

    age=scalar("TrailAge",.12,-720)
    length=scalar("TrailLengthM",8.,-570)
    pressure=scalar("StackAlpha",0.,-420)
    ads=scalar("AdsDim",1.,-270)
    seed=scalar("WakeSeed",.3,-120)
    hold=scalar("HoldSeconds",.75,30)
    fade=scalar("FadeSeconds",.42,180)
    uv=new(material,u.MaterialExpressionTextureCoordinate,-930,340)
    layer=new(material,u.MaterialExpressionVertexColor,-930,490)
    normal=new(material,u.MaterialExpressionPixelNormalWS,-930,640)
    view=new(material,u.MaterialExpressionCameraVectorWS,-930,770)
    depth=new(material,u.MaterialExpressionPixelDepth,-930,890)
    vnormal=new(material,u.MaterialExpressionVertexNormalWS,-930,1040)

    # Two different winding directions on real nested surfaces. UV turns are periodic
    # across the longitudinal seam. Filter the high-frequency bands at long distance.
    emission=expression(dict(AgeS=age,SpanM=length,Pressure=pressure,AdsDim=ads,Seed=seed,HoldS=hold,
        FadeS=fade,Coord=uv,Shell=layer,WorldN=normal,EyeDir=view,EyeDepth=depth),"""
        const float tau = 6.28318531;
        float age = max(0.,AgeS);
        float x = saturate(Coord.x);
        float span = max(.01,SpanM);
        float d = x*span;
        float a = tau*(Coord.y+Seed);
        float t = saturate((age-HoldS)/max(.01,FadeS));
        float p = saturate(Pressure);
        float visibility = 1.-smoothstep(0.,1.,t);
        float flash = exp2(-age*16.);
        float hot = exp2(-age*3.6);
        float waterline = smoothstep(.0,.042,min(d,span-d));
        float lens = smoothstep(18.,95.,EyeDepth);
        float silhouette = saturate(abs(dot(normalize(WorldN),normalize(EyeDir))));
        float screenAA = saturate(1.0-2.4*fwidth(d));
        float flow = d*(1.08+.13*p) - age*(1.65+.38*p);
        float ripple = sin(flow*3.41+Seed*tau)*.47 + sin(flow*8.53-age*1.2)*.19;
        float first = a + tau*flow + ripple;
        float second = a - tau*(d*.76+age*1.14) + .40*sin(d*6.7+age*4.8);
        float s1 = .5+.5*cos(first);
        float s2 = .5+.5*cos(second);
        float noise = .5+.25*sin(4.*a+d*26.-age*10.)+.25*sin(7.*a-d*19.1+age*12.);
        float braidA = smoothstep(.67,.975,s1+.14*(noise-.5));
        float braidB = smoothstep(.78,.994,s2+.11*(noise-.5));
        float thread = lerp(.20,braidA,screenAA);
        float sparks = lerp(.10,braidB,screenAA)*smoothstep(.1,.64,noise+.2);
        float fissure = smoothstep(.2,.8,noise*.69+.31*s1);
        float breakup = 1.-smoothstep(.0,.19,t - .83*noise);
        float3 gold = float3(1.,.63,.038);
        float3 yellow = float3(1.,.86,.23);
        float3 orange = float3(1.,.195,.008);
        float3 core = lerp(gold,yellow,hot)*(.31+1.15*hot+3.25*flash)*(.28+.72*silhouette);
        float3 inner = lerp(orange,yellow,fissure)*(.10+.94*thread+.26*sparks)*(.70+1.86*hot+1.94*flash);
        float3 outer = lerp(orange,gold,noise)*(.018+.82*sparks+.14*thread)*(.62+1.6*hot+1.56*flash);
        float3 light = core*Shell.r + inner*Shell.g + outer*Shell.b;
        return light * (.88+.31*p) * lens * waterline * visibility * lerp(1.,breakup,smoothstep(0.,.18,t)) * saturate(AdsDim);
    """,-440)
    grow=expression(dict(AgeS=age,HoldS=hold,FadeS=fade,Shell=layer,DirWS=vnormal,Coord=uv,Seed=seed),"""
        float t = saturate((AgeS-HoldS)/max(FadeS,.01));
        float factor = t*(2.-t);
        float breakup = .82+.18*sin(6.2831853*(Coord.y*4.+Seed)+Coord.x*31.);
        return DirWS * factor * breakup * dot(Shell,float3(.55,2.8,5.4));
    """,630)
    opacity=new(material,u.MaterialExpressionConstant,40,120)
    opacity.set_editor_property("r",1.)
    for node,pin in ((emission,u.MaterialProperty.MP_EMISSIVE_COLOR),(opacity,u.MaterialProperty.MP_OPACITY),
                     (grow,u.MaterialProperty.MP_WORLD_POSITION_OFFSET)):
        if not L.connect_material_property(node,"",pin):
            raise RuntimeError("MoltenWake could not connect "+str(pin))
    L.recompile_material(material)
    recipe["persist"](material)
    mesh_name="SM_HK416_HH_MoltenWake"
    mesh=recipe["import_kinetic_beam"](material,batch/"Exports"/(mesh_name+".fbx"),mesh_name)
    (batch/"wake_receipt.json").write_text(json.dumps({"mesh":mesh,"material":material.get_path_name(),
        "hold":.75,"release":.42,"shells":["core","gold helix","counter helix"]},indent=2),encoding="utf-8")
    u.log("HH10_WAKE_SAVED "+mesh)
    recipe["main"](v10=True)



if __name__ == "__main__":
    try:
        publish_molten()
    finally:
        gc.collect()
