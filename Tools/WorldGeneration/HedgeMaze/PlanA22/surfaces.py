from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA22"
src=source/"PlanA22"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA22")
garden=hm+"/PlanA22"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA21"
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))

records=json.loads((batch/"graphs21.json").read_text(encoding="utf8"))
def insert(s,where,extra):
    if s.count(where)!=1: raise RuntimeError("Unrecognized shader anchor "+where)
    return s.replace(where,extra+"\n"+where)
def make(key,s):
    if key=="Paving":
        s=insert(s,"OutRough = clamp(rgh", """// No change to the collision datum. More humus and absorbed rain between stones beyond the first two courts.
float age22=saturate(floor((EdgeBits+.1)/16.)/7.);
float root22=saturate((.23+.77*age22)*(.26+.74*a20Edge)*(.25+.72*a21Seam+.28*a20Weather))*(1.-a19Guide);
float soil22=saturate(.58*a20Moist+.33*a20Weather+.29*(1.-a20Sediment.r));
col=lerp(col,col*float3(.74,.84,.66)+float3(.007,.013,.004)*finalAO,root22*soil22);
rgh=clamp(rgh+.065*root22-.083*age22*a20Moist,.24,.93);""")
    if key=="Yew":
        s=s.replace("nrm.xy * 1.10","nrm.xy * .88").replace("lerp(0.18, 0.36","lerp(0.135, 0.295")
        s=insert(s,"OutOpacity = bo.a;","""// Calm bright isolated pinpoints without crushing the deeper living wall.
float calm22=smoothstep(.30,.83,depthAO);
float3 muted22=lerp(col,dot(col,float3(.2126,.7152,.0722))*float3(.89,1.055,.89),.14);
col=muted22*lerp(1.20,.958,calm22)+float3(.0015,.0028,.00131)*(1.-calm22);
rgh=clamp(rgh+.067*(1.-a20Sky),.48,.94);""")
    if key=="Ashlar":
        s=insert(s,"OutNormal = outN;","""// Tall independent stonework: rain catches ledges, the lower blocks retain damp green staining.
float vertical22=sin((P.x+P.y)*.114+.40*sin(P.z*.067)+detLum*.82);
float aged22=smoothstep(.33,.84,streak*.42+(1.-orm.r)*.41+vertical22*.13+a19Rough*.26);
float crest22=smoothstep(.52,.90,VC.g)*smoothstep(.30,.88,VC.b);
float pocket22=(1.-smoothstep(.28,.78,finalAO))*(.54+.46*a19Rough);
float vein22=clamp(.97+(a19L-.084)*.9+.08*(detLum-.48),.78,1.22);
col=lerp(col,col*vein22,.68);
col*=lerp(1.,.73,pocket22*.65+aged22*.35);
col=lerp(col,col*float3(.70,.83,.79)+float3(.006,.009,.007),saturate(.39*aged22+.15*a19Base));
col+=float3(.022,.021,.018)*crest22*(.59+.41*detLum);
col=lerp(col,dot(col,float3(.2126,.7152,.0722)).xxx,.135);
rgh=clamp(rgh+.05*pocket22-.075*crest22-.08*Wet*aged22,.29,.91);
outN=normalize(outN+float3(.13*detN.xy+.19*aged22*a19Normal.xy,0.));""")
    if key=="Lancet":
        s=insert(s,"OutRough = rgh;","""// Worn proud tracery, restrained mineral dust in the grooves.
float cut22=smoothstep(.31,.77,hitH);
float dry22=smoothstep(.2,.91,VC.b)*(.60+.40*orm.r);
col=col*lerp(.86,1.12,cut22)+float3(.014,.015,.014)*cut22*dry22;
col=lerp(col,dot(col,float3(.2126,.7152,.0722))*float3(.85,.96,1.08),.22);
rgh=clamp(rgh+.055*deepCarve-.067*cut22*dry22,.36,.96);""")
    if key=="OldIvy":
        s=insert(s,"OutMask   = bo.a;","""// Keep the V11 branch and UV layout, harmonize the leaves with the connected wall growth.
float rim22=smoothstep(250.,527.,P.z);
col=lerp(col,dot(col,float3(.2126,.7152,.0722))*float3(.85,1.07,.81),.16);
col*=float3(1.05,1.18,1.15)*lerp(.99,1.17,rim22);
sss*=.73;
rgh=clamp(rgh-.042*rim22,.44,.91);""")
    if key=="OldBark":
        s=insert(s,"OutNormal = outN;","""// Cool the upper wood. Retain the base's warmer tones by the lamps.
float macro22=.50+.5*sin(.016*P.z+.022*P.y+.3*cos(P.x*.057));
col*=lerp(float3(.81,.90,.85),float3(.99,.97,.91),macro22);
col=lerp(col,dot(col,float3(.2126,.7152,.0722)).xxx,.13);
col+=float3(.007,.006,.004)*smoothstep(.48,.85,finalAO);
rgh=clamp(rgh-.065*Wet,.58,.93);""")
    return "// HM22 / botanical stonework\n"+s
paths={}
for key in ("Paving","Yew","Ashlar","Lancet","OldIvy","OldBark"):
    rec=records[key];path=rec["path"]
    if key in ("Ashlar","Lancet"):
        dest=garden+"/Materials/M_HM_A22_"+key
        lib.make_directory(garden+"/Materials")
        if not lib.does_asset_exist(dest):
            if not lib.duplicate_asset(path,dest): raise RuntimeError("Cannot duplicate "+path)
        else: clean(dest)
        path=dest
    else:clean(path)
    mat=must(path)
    node=custom(mat)
    cur=node.get_editor_property("code")
    if cur!=rec['code'] and "HM22 /" not in cur:raise RuntimeError("Concurrent change "+path)
    new=make(key,rec['code'])
    if new!=cur:
        mat.modify();node.modify()
        node.set_editor_property("code",new)
        if key=="OldIvy":mat.set_editor_property("opacity_mask_clip_value",.345)
        ed.recompile_material(mat)
        save(mat)
    paths[key]=path
    print("Finished",key,path)
receipt("surfaces",paths)
