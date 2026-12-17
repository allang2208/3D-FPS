from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA21"
src=source/"PlanA21"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA21")
garden=hm+"/PlanA21"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA20"
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))

graphs=json.loads((batch/'graphs20.json').read_text(encoding='utf8'))
def section(name): return (recipe/(name+".ush")).read_text(encoding="utf8")+"\n"
def inject(s,token,fragment):
    if s.count(token)!=1: raise RuntimeError("Unrecognised graph "+token)
    return s.replace(token,fragment+"\n"+token)
def transform(key,s):
    if key=="Paving":
        s=s[:s.index("// 1) v3.2 Lock-Phase Tile Coordinates")]+section("stone_bond")+s[s.index("// 2) Per-Tile"):]
        s=s.replace("float2 maxOffUV = maxOffCm / sheetCm;", """float2 maxOffUV = maxOffCm / sheetCm;
        // Stop displacing into whichever unrelated stone is next in the atlas.
        float2 clearance=min(a21Frac,1.-a21Frac)*pitch;
        maxOffUV*=smoothstep(.25,3.1,min(clearance.x,clearance.y));""")
        s=s.replace("float wDam = step(0.58, h1);","float wDam = step(0.70, h1);")
        s=inject(s,"OutRough = clamp(rgh",section("walk"))
    if key=="Yew":
        s=inject(s,"OutOpacity = bo.a;",section("hedge"))
        s=s.replace('nrm.xy * 1.28','nrm.xy * 1.10')
    if key=="Ashlar":
        s=inject(s,"OutNormal = outN;", """// Fine runoff beneath the moldings with stronger material response in sheltered cells.
float a21Flow=smoothstep(.51,.87,.33*streak+.33*macroW+.34*a19Rough);
float a21Bleed=a19Garden*a21Flow*(.41+.52*(1.-hitH))*(.52+.48*Wet);
float a21Abrasion=smoothstep(.53,.88,hitH)*smoothstep(.25,.78,detLum)*a19Garden;
col*=lerp(1.,.70,a21Bleed);
col+=float3(.018,.017,.014)*a21Abrasion;
col=lerp(col,col*float3(.90,.97,.86),.35*a19Base*a19Garden);
rgh=clamp(rgh-.094*a21Bleed+.038*a21Abrasion,.24,.94);""")
    if key=="Litter":
        s=s.replace("step(.17,a19Choice)","step(.12,a19Choice)")
        s=inject(s,"OutOpacity=a19Alpha*a19On;","a19RGB*=lerp(float3(.72,.64,.52),float3(1.04,.99,.88),a19Choice);")
    return '// HM21 / wall and stone\n'+s
paths={}
for name in ["Paving","Yew","Ashlar","Litter"]:
    row=graphs[name]
    path=row["path"]
    clean(path)
    m=must(path)
    c=custom(m)
    cur=c.get_editor_property("code")
    if cur!=row["code"] and "// HM21 /" not in cur: raise RuntimeError("Concurrent material change: "+path)
    code=transform(name,row["code"])
    if code!=cur:
        m.modify()
        c.modify()
        c.set_editor_property("code",code)
        ed.recompile_material(m)
        save(m)
    paths[name]=path
    print("HM21 surface",path)
receipt("surface_materials",paths)
