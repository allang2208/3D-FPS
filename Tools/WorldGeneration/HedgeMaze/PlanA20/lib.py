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

def import_piece(name):
    opts=u.FbxImportUI()
    opts.import_mesh=True
    opts.import_textures=False
    opts.import_materials=False
    opts.import_as_skeletal=False
    opts.automated_import_should_detect_type=False
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    data=opts.static_mesh_import_data
    data.combine_meshes=True
    data.auto_generate_collision=False
    data.generate_lightmap_u_vs=False
    data.vertex_color_import_option=u.VertexColorImportOption.REPLACE
    data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task=u.AssetImportTask()
    task.filename=str(src/"Meshes"/(name+".fbx"))
    task.destination_path=folder
    task.destination_name=name
    task.replace_existing=True
    task.automated=True
    task.save=False
    task.options=opts
    tools.import_asset_tasks([task])
    return must(folder+"/"+name)
def lod(mesh,curb):
    opts=u.StaticMeshReductionOptions()
    opts.auto_compute_lod_screen_size=False
    levels=[]
    for percent,screen in ([(1,1),(.70,.32),(.42,.15),(.26,.075)] if curb else [(1,1),(.47,.36),(.17,.175),(.056,.08)]):
        setting=u.StaticMeshReductionSettings()
        setting.percent_triangles=float(percent)
        setting.screen_size=float(screen)
        levels.append(setting)
    opts.reduction_settings=levels
    sub.set_lods(mesh,opts)
