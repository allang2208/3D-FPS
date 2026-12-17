from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA20"
src=source/"PlanA20"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA20")
garden=hm+"/PlanA20"
exec((recipe/"lib.py").read_text(encoding="utf8"))

before=json.loads((batch/"graphs19.json").read_text(encoding='utf8'))
def part(name): return (recipe/(name+".ush")).read_text(encoding="utf8")+"\n"
def insert(s,token,fragment):
    if s.count(token)!=1: raise RuntimeError("Unknown artist graph: "+token)
    return s.replace(token,part(fragment)+token)
def build(key,s):
    if key=="Paving":
        s=s[:s.index("float2 pitch =")]+part("courses")+s[s.index("// 2) Per-Tile"):]
        s=s.replace("ddx(uvBase)","ddx(p)/sheetCm").replace("ddy(uvBase)","ddy(p)/sheetCm")
        s=s.replace("3.6 * distFade","1.7 * distFade").replace("nBl.xy * 1.95","nBl.xy * 1.54")
        s=s.replace("0.36 + VC.g * 0.44","0.24 + VC.g * 0.39")
        s=s.replace("a19Sep-.090","a19Sep-.088")
        s=s.replace("a19Pale=col*float3(1.38,1.26,1.11)+float3(.056,.049,.036)","a19Pale=col*float3(1.29,1.23,1.13)+float3(.051,.045,.034)")
        s=insert(s,"    rgh=lerp(rgh,max(.3,rgh-.055),a19Guide);","inlay")
        s=insert(s,"OutRough = clamp(rgh","pavement")
    elif key=="Yew":
        s=insert(s,"OutOpacity = bo.a;","canopy")
    elif key=="Ashlar":
        s=insert(s,"OutNormal = outN;","masonry")
    elif key=="Litter":
        s=s.replace("step(.41,a19Choice)","step(.17,a19Choice)").replace("float3(.54,.52,.42)","float3(.50,.43,.32)").replace("float3(.89,.74,.52)","float3(.83,.63,.41)")
    elif key=="Vine":
        s=s.replace("a19Id<3.5?.68:.36","a19Id<3.5?.52:.24").replace("float3(.25,.43,.29)","float3(.19,.35,.30)")
    elif key=="Tips":
        s=s.replace("step(.32,a19Choice)","step(.16,a19Choice)").replace("float3(.76,1.22,.85)","float3(.97,1.43,1.12)")
    elif key=="Soil":
        s=s.replace("OutNormal = normalize", """float humic=smoothstep(.21,.79,nMac*.53+nMid*.47);
col=lerp(col,dot(col,float3(.2126,.7152,.0722))*float3(.81,.95,.87),.22+.21*humic);
col*=lerp(.92,1.15,humic);
rgh=lerp(rgh,.72,.15);
OutNormal = normalize""")
    return "// HM_PLAN_A20_R2\n"+s
def extension(key,m,c):
    if key=='Paving':
        data=expression(m,u.MaterialExpressionPerInstanceCustomData,-1180,1680,data_index=0)
        interp=expression(m,u.MaterialExpressionVertexInterpolator,-910,1680)
        if not ed.connect_material_expressions(data,"",interp,""): raise RuntimeError("custom data input")
        oldpath=hm+"/Textures/T_HMV3_walkway_mossy_stone_"
        pins={"EdgeBits":interp}
        for i,(pin,ch,kind) in enumerate([("OldPath","BC","B"),("OldN","N","N"),("OldARH","ARH","R")]):
            pins[pin]=tex(m,oldpath+ch,kind,1770+110*i)
            if kind=="R" and must(oldpath+ch).get_editor_property('compression_settings')!=u.TextureCompressionSettings.TC_MASKS:
                pins[pin].set_editor_property("sampler_type",u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        connect_inputs(c,pins)
    if key=='Soil':
        if not ed.connect_material_expressions(wetness(m),"",c,"Wet"): raise RuntimeError("soil wetness")
saved={}
for key in ["Paving","Ashlar","Soil","Yew","Vine","Litter","Tips"]:
    desc=before[key]
    path=desc["path"]
    clean(path)
    m=must(path)
    c=custom(m)
    current=c.get_editor_property("code")
    old=desc['code']
    if current!=old and 'HM_PLAN_A20' not in current: raise RuntimeError("Concurrent change: "+path)
    new=build(key,old)
    if current!=new:
        m.modify()
        c.modify()
        if current==old: extension(key,m,c)
        c.set_editor_property('code',new)
        ed.recompile_material(m)
        save(m)
    saved[key]=path
    receipt("surface_materials",saved)
    print("HM20 SURFACE",key,path)
