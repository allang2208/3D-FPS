from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA24"
src=source/"PlanA24"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA24")
garden=hm+"/PlanA24"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA21"
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))

import re,random,math
folder=garden+"/Meshes"
for path in (garden+"/Materials",garden+"/Textures",folder): lib.make_directory(path)
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
records=json.loads((batch/"shaders.json").read_text())
def clone(path,where):
    clean(where)
    if not lib.does_asset_exist(where):lib.duplicate_asset(path,where)
    obj=must(where)
    obj.modify()
    return obj
def finish(mat):
    mat.set_editor_property("used_with_instanced_static_meshes",True)
    ed.recompile_material(mat)
    save(mat)
    print("HM24 Saved",mat.get_path_name(),flush=True)

def relief():
    name="T_HM_A24_Height4"
    path=garden+"/Textures/"+name
    clean(path)
    if not lib.does_asset_exist(path):
        task=u.AssetImportTask()
        task.filename=str(src/(name+".png"))
        task.destination_name=name
        task.destination_path=garden+"/Textures"
        task.automated=True
        task.save=False
        task.factory=u.TextureFactory()
        tools.import_asset_tasks([task])
    t=must(path)
    t.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_DEFAULT)
    t.set_editor_property("srgb",False)
    t.set_editor_property("compression_no_alpha",False)
    t.set_editor_property("never_stream",False)
    t.set_editor_property("virtual_texture_streaming",False)
    t.set_editor_property("max_texture_size",2048)
    save(t)
    path=records["Paving"]["path"]
    clean(path)
    paver=must(path)
    node=custom(paver)
    fresh=(recipe/"paving.ush").read_text(encoding='utf8')
    if node.get_editor_property('code')==fresh:return
    if node.get_editor_property('code')!=records["Paving"]["code"]:raise RuntimeError("Paving changed in parallel")
    paver.modify();node.modify()
    node.set_editor_property("code",fresh)
    def obj(texture,y):
        return expression(paver,u.MaterialExpressionTextureObject,-1140,y,texture=texture,
                          sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    connect_inputs(node,{"Height4":obj(t,2150),"Intact24":obj(must(hm+"/Textures/V6_Flagstone/T_HM_Flagstone_Height4_RGBA"),2270),
        "CourtSeed":expression(paver,u.MaterialExpressionScalarParameter,-1140,2420,parameter_name="HM24_CourtSeed",default_value=0.)})
    finish(paver)

def nursery():
    soil=clone(records["Soil"]["path"],garden+"/Materials/M_HM_A24_Nursery")
    node=custom(soil)
    node.modify()
    node.set_editor_property("code",(recipe/"soil.ush").read_text(encoding="utf8"))
    soil.set_editor_property("tangent_space_normal",False)
    if not any(str(inp.get_editor_property('input_name'))=="BedUp" for inp in node.get_editor_property('inputs')):
        connect_inputs(node,{"BedUp":expression(soil,u.MaterialExpressionVertexNormalWS,-1020,960)})
    finish(soil)
    return soil
def leaves():
    mat=clone(hm+"/PlanA23/Materials/M_HM_A23_Autumn",garden+"/Materials/M_HM_A24_Litter")
    node=custom(mat)
    node.modify()
    code=custom(must(hm+"/PlanA23/Materials/M_HM_A23_Autumn")).get_editor_property("code")
    code=code.replace("lerp(.9,1.02,saturate(Pigment.y))","lerp(.49,1.06,smoothstep(.51,.99,Pigment.y))")
    code=code.replace("lerp(.52,.98,saturate(Pigment.y))","lerp(.38,.97,smoothstep(.46,.98,Pigment.y))")
    code=code.replace("dry*stain*subtle","lerp(dry,dot(dry,float3(.2126,.7152,.0722))*float3(.99,1.,.94),.135)*stain*subtle")
    code=code.replace("bed?.67:.61","bed?.72:.81").replace("lerp(.25,.33,rain)","lerp(.19,.28,rain)")
    node.set_editor_property("code",code)
    finish(mat)
    return mat
def save_part(key,sm):
    import runpy
    runpy.run_path(str(Path(__file__).resolve().parents[3]/'Fluids/HedgeWaterCloseout/mesh_policy.py'))['apply'](sm)
    save(sm)
    saved[key]=sm.get_path_name().split('.')[0]
    receipt('meshes',saved)
    print("HM24 Saved",key,saved[key],flush=True)

def prune():
    # A-C are nested twig and leaf assemblies, D exposes individual leaf sprays.
    # Trim at the outer socket, retaining joint location, rotation and material remap.
    library=json.loads((batch/"hills.json").read_text())
    stats={}
    for i,key in enumerate(("shrub_low","shrub_mid","shrub_wild","shrub_arching")):
        ch="ABCD"[i]
        source=next(x for x in library if x['path'].endswith("/SM_Hazel_"+ch))
        sm=clone(source["path"],folder+"/SM_HM_A24_Hazel_"+ch)
        cfg=must(source['path']).get_editor_property("nanite_settings")
        raw=cfg.export_text()
        head,nodes=raw.split("Nodes=(",1)
        pieces=re.findall(r'MeshObjectPath="([^"]+)"',head)
        state={'source':source["path"],'trimmed':0,'parts':len(pieces)}
        rng=random.Random(67193+i)
        def trim(m):
            token=m.group(0)
            j=int(m.group(1))
            if j>=len(pieces) or "Dead_" in pieces[j]:return token
            x,y,z=map(float,m.group(2,3,4))
            reach=math.hypot(x,y)/max(source["hi"][0],source["hi"][1])
            top=z/source["hi"][2]
            bias=.12*math.sin(i*1.16+math.atan2(y,x)*2.)
            excess=max(0.,top-.62+bias,reach-.59-bias)
            if excess<.04:return token
            s=1.-min(.34 if "BrLeaf_" in pieces[j] else .26,excess*rng.uniform(.49,.84))
            state["trimmed"]+=1
            return token.split("Scale3D=(")[0]+"Scale3D=(X=%.6f,Y=%.6f,Z=%.6f)"%tuple(float(m.group(k))*s for k in (5,6,7))
        expr=r"\(PartIndex=(\d+),Transform=\(Rotation=\([^)]+\),Translation=\(X=([^,]+),Y=([^,]+),Z=([^)]+)\),Scale3D=\(X=([^,]+),Y=([^,]+),Z=([^)]+)\)"
        updated=re.sub(expr,trim,nodes)
        if not state["trimmed"]:raise RuntimeError("Unsupported canopy "+ch)
        cfg.import_text(head+"Nodes=("+updated)
        sm.set_editor_property("nanite_settings",cfg)
        sub.remove_collisions(sm)
        save_part(key,sm)
        stats[key]=state
        receipt('trim',stats)
def pieces(soil,leaf):
    kit=json.loads((src/"kit.json").read_text())
    beds=json.loads((src/"beds.json").read_text())
    for key,part in {**beds,**kit}.items():
        clean(folder+"/"+part['name'])
        sm=import_piece(part["name"])
        sm.modify()
        ns=sm.get_editor_property("nanite_settings")
        ns.enabled=False
        sm.set_editor_property("nanite_settings",ns)
        sub.remove_collisions(sm)
        if key in beds:
            body=sm.get_editor_property("body_setup")
            body.modify()
            body.set_editor_property("collision_trace_flag",u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        else:
            for i,fn in enumerate(part["lods"][1:],1):
                if sub.import_lod(sm,i,str(src/"Meshes"/fn))!=i:raise RuntimeError(fn)
            sizes=[1.,.86,.56] if key=="entry" else [1.,.32,.119] if key.startswith("leaf_edge") else [1.,.163,.06]
            sub.set_lod_screen_sizes(sm,sizes)
        for j in range(len(sm.get_editor_property("static_materials"))):
            sm.set_material(j,soil if key in beds else leaf)
        save_part(key,sm)
saved=json.loads((batch/"meshes.json").read_text()) if (batch/"meshes.json").exists() else {}
if not globals().get("resume_canopy",False):
    relief()
    soil=nursery()
    leaf=leaves()
    pieces(soil,leaf)
    prune()
    print("HM24 saved",len(saved))
