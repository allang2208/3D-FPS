from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))

catalog=json.loads((root/"Content/ColdSteelData/hedgemaze_catalog.json").read_text(encoding="utf-8-sig"))
texroot=pkg+"/Textures/T_HM_A19_"
texbase=hm+"/Textures/"
mats={}
lib.make_directory(pkg+"/Materials")
def expression(mat,typ,x,y,**props):
    e=ed.create_material_expression(mat,typ,x,y)
    for k,v in props.items(): e.set_editor_property(k,v)
    return e
def tex(mat,path,kind,pos):
    samplers={"B":u.MaterialSamplerType.SAMPLERTYPE_COLOR,"N":u.MaterialSamplerType.SAMPLERTYPE_NORMAL,
              "R":u.MaterialSamplerType.SAMPLERTYPE_MASKS}
    return expression(mat,u.MaterialExpressionTextureObject,-920,pos,texture=must(path),sampler_type=samplers[kind])
def wetness(mat):
    return expression(mat,u.MaterialExpressionCollectionParameter,-1150,420,collection=must("/Game/Weather/Materials/MPC_FPS_Weather"),parameter_name="WeatherWetness")
def center(mat):
    x,y,_=catalog["dock_world_origin"]
    g=catalog["grid_unit_cm"]
    return expression(mat,u.MaterialExpressionVectorParameter,-1150,565,parameter_name="HM19_SplitOrigin",
                      default_value=u.LinearColor(x+4*g,y,g,1.))
def connect_inputs(node,extra):
    ins=list(node.get_editor_property("inputs"))
    names=[str(v.get_editor_property("input_name")) for v in ins]
    for name in extra:
        if name not in names:
            p=u.CustomInput()
            p.set_editor_property("input_name",name)
            ins.append(p)
    node.set_editor_property("inputs",ins)
    for name,e in extra.items():
        if not ed.connect_material_expressions(e,"",node,name):
            raise RuntimeError("Unable to connect "+name)
def finish(mat,key):
    mat.set_editor_property("used_with_instanced_static_meshes",True)
    ed.recompile_material(mat)
    save(mat)
    mats[key]=mat.get_path_name()
    receipt("materials",mats)
    print("HM19 SAVED",key,mat.get_path_name())
def create_growth(key,mode):
    path=path_for(key)
    clean(path)
    if lib.does_asset_exist(path):
        mat=must(path)
        mat.modify()
        ed.delete_all_material_expressions(mat)
    else:
        mat=tools.create_asset(path.split('/')[-1],pkg+"/Materials",u.Material,u.MaterialFactoryNew())
    mat.set_editor_property("blend_mode",u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value",.38)
    mat.set_editor_property("two_sided",True)
    if mode in (2,3):
        mat.set_editor_property("shading_model",u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    pins={"UV":expression(mat,u.MaterialExpressionTextureCoordinate,-920,-530),
          "Tag":expression(mat,u.MaterialExpressionTextureCoordinate,-920,-410,coordinate_index=1),
          "P":expression(mat,u.MaterialExpressionWorldPosition,-920,-270),
          "Seed":expression(mat,u.MaterialExpressionPerInstanceRandom,-920,-140),"Wet":wetness(mat)}
    if mode<3:
        textures=[texroot+key+"_"+s for s in ("BaseColor","Normal","Roughness")]
        pins["Cutout"]=tex(mat,texroot+key+"_Opacity","R",380)
    elif mode==3:
        textures=[texbase+"T_HMV3_sprig_boxwood_"+s for s in ("BO","N","ORT")]
    else:
        textures=[texbase+"V11_NaturalBark/T_HM_V11_VineBark_"+s for s in ("BC","N","ORM")]
        pins["A19Center"]=center(mat)
    for i,(pin,modekey) in enumerate(zip(["Albedo","NMap","RMap"],"BNR")):
        pins[pin]=tex(mat,textures[i],modekey,i*120)
    code=(recipe/"growth.ush").read_text(encoding="utf-8").replace("A19_TYPE",str(mode))
    c=expression(mat,u.MaterialExpressionCustom,-380,-200,code=code,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    keys=["OutOpacity","OutNormal","OutRough","OutSpec","OutSSS"]
    outs=[]
    for n in keys:
        o=u.CustomOutput()
        o.set_editor_property("output_name",n)
        o.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT3 if n in ("OutNormal","OutSSS") else u.CustomMaterialOutputType.CMOT_FLOAT1)
        outs.append(o)
    c.set_editor_property("additional_outputs",outs)
    connect_inputs(c,pins)
    mp=u.MaterialProperty
    for pin,prop in zip(["return"]+keys,[mp.MP_BASE_COLOR,mp.MP_OPACITY_MASK,mp.MP_NORMAL,mp.MP_ROUGHNESS,mp.MP_SPECULAR,mp.MP_SUBSURFACE_COLOR]):
        if pin=="OutSSS" and mode not in (2,3): continue
        if not ed.connect_material_property(c,pin,prop): raise RuntimeError("Missing output "+pin)
    finish(mat,key)
for i,k in enumerate(["Litter","Vine","Tips","Branch"],1): create_growth(k,i)
# Add a small finishing stage to the existing artist graphs without baking out POM or vertex data.
for key,fragment,anchor in [("Yew","yew","OutOpacity = bo.a;"),("Ashlar","stone","OutNormal = outN;"),("Paving","paving","OutRough = clamp(rgh")]:
    path=path_for(key)
    clean(path)
    mat=must(path)
    node=custom(mat)
    baseline=json.loads((batch/("original_"+key+".json")).read_text(encoding="utf8"))
    old=baseline["code"]
    current=node.get_editor_property("code")
    if current!=old and "HM_PLAN_A19" not in current: raise RuntimeError("Base changed: "+path)
    if old.count(anchor)!=1: raise RuntimeError("Missing base shader anchor "+key)
    extra={}
    new=(recipe/(fragment+".ush")).read_text(encoding="utf8")
    if key=="Paving":
        old=old.replace("float puddleCore =", "wetMask *= lerp(.24,1.,saturate(RainA19));\nfloat puddleCore =")
    code=old.replace(anchor,new+"\n"+anchor)
    if current==code:
        mats[key]=mat.get_path_name()
        receipt("materials",mats)
        continue
    mat.modify()
    node.modify()
    if "HM_PLAN_A19" not in current:
        if key=="Paving":
            extra.update(RainA19=wetness(mat),A19Center=center(mat))
        elif key=="Ashlar":
            for i,(pin,kind,suffix) in enumerate([("A19Rock","B","BaseColor"),("A19RockR","R","Roughness"),("A19RockN","N","Normal")]):
                extra[pin]=tex(mat,texroot+"Stone_"+suffix,kind,1120+120*i)
        if key in ("Yew","Ashlar"): extra["Wet"]=wetness(mat)
        if extra: connect_inputs(node,extra)
    node.set_editor_property("code",code)
    finish(mat,key)
