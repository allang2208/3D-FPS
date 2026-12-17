from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))

snapshot={}
for key in base_names:
    path=path_for(key)
    clean(path)
    mat=must(path)
    node=custom(mat)
    file=root/"Content"/(path[6:]+".uasset")
    backup=batch/"Before"/(path[6:]+".uasset")
    backup.parent.mkdir(parents=True,exist_ok=True)
    if not backup.exists(): shutil.copy2(file,backup)
    snap=dict(path=path,original=str(backup),sha256=hashlib.sha256(backup.read_bytes()).hexdigest(),
            code=node.get_editor_property("code"),inputs=[str(v.get_editor_property("input_name")) for v in node.get_editor_property('inputs')])
    if "HM_PLAN_A19" not in snap['code']:
        receipt("original_"+key,snap)
    print("SOURCE",key,snap["inputs"])
textures={}
lib.make_directory(pkg+"/Textures")
for key,record in json.loads((src/"scan.json").read_text()).items():
    if key=="Tips": continue
    for mode,file in record["textures"].items():
        if key=="Stone" and mode=="Opacity": continue
        name="T_HM_A19_"+key+"_"+mode
        path=pkg+"/Textures/"+name
        clean(path)
        if not lib.does_asset_exist(path):
            task=u.AssetImportTask()
            task.filename=str(source/file)
            task.destination_path=pkg+"/Textures"
            task.destination_name=name
            task.automated=True
            task.save=False
            task.replace_existing=False
            task.factory=u.TextureFactory()
            tools.import_asset_tasks([task])
            if not lib.does_asset_exist(path) and task.imported_object_paths:
                obj=u.load_asset(task.imported_object_paths[0])
                if obj and obj.get_path_name().startswith(pkg+"/Textures/"):
                    lib.rename_loaded_asset(obj,path)
        tex=must(path)
        compression=u.TextureCompressionSettings
        tex.set_editor_property("compression_settings",compression.TC_NORMALMAP if mode=="Normal" else compression.TC_DEFAULT if mode=="BaseColor" else compression.TC_MASKS)
        tex.set_editor_property("srgb",mode=="BaseColor")
        tex.set_editor_property("never_stream",False)
        tex.set_editor_property("virtual_texture_streaming",False)
        tex.set_editor_property("max_texture_size",2048 if key!="Litter" and mode!="Roughness" else 1024)
        if mode=="Opacity":
            tex.set_editor_property("do_scale_mips_for_alpha_coverage",True)
            tex.set_editor_property("alpha_coverage_thresholds",u.Vector4(.4,0,0,0))
        save(tex)
        textures[name]=dict(package=path,source=file)
        receipt('texture_import',textures)
print("HM19 SAVED texture packages",len(textures))
