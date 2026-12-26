"""UE 5.8 PythonScript commandlet. Import the approved take, then author physics after compilation."""
import json
import os
import subprocess
import sys
from pathlib import Path

import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
data = Path(os.environ.get("FPSGAME_DATA", (project / "Content").resolve().parent))
base = data / "ArtProduction/SourceAssets/Monsters/BelltailSerpent"
meshes = base / "Motion_V2_20261224/FBX"
clips = base / "Motion_V3_20261224/FBX/Animations"
dest = "/Game/Monsters/BelltailSerpent"
out = data / "ArtProduction/BelltailSerpent/UE_V3_20261224"
out.mkdir(parents=True,exist_ok=True)
lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mel = u.MaterialEditingLibrary
saved = []


def save(obj):
    if not obj or not obj.get_path_name().startswith(dest+"/") or not lib.save_loaded_asset(obj,False):
        raise RuntimeError("Could not save "+str(obj))
    saved.append(obj.get_path_name())


def ingest(src,folder,name,skeleton=None):
    path = dest+folder
    if lib.does_asset_exist(path+"/"+name):
        return u.load_asset(path+"/"+name)
    task = u.AssetImportTask()
    task.destination_name = name
    task.destination_path = path
    task.filename = str(src)
    task.automated = True
    task.save = False
    if src.suffix==".fbx":
        sk = skeleton is None
        opt = u.FbxImportUI()
        opt.automated_import_should_detect_type = False
        opt.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH if sk else u.FBXImportType.FBXIT_ANIMATION
        opt.import_mesh = opt.import_as_skeletal = opt.create_physics_asset = sk
        opt.import_animations = not sk
        opt.import_textures = opt.import_materials = False
        if sk:
            cfg = opt.skeletal_mesh_import_data
            cfg.set_editor_property("normal_import_method",u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
            cfg.set_editor_property("use_t0_as_ref_pose",False)
        else:
            opt.skeleton = skeleton
            cfg = opt.anim_sequence_import_data
            cfg.set_editor_property("animation_length",u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
            cfg.set_editor_property("use_default_sample_rate",False)
            cfg.set_editor_property("custom_sample_rate",60)
            cfg.set_editor_property("remove_redundant_keys",False)
            cfg.set_editor_property("import_bone_tracks",True)
        cfg.set_editor_property("convert_scene",True)
        cfg.set_editor_property("convert_scene_unit",True)
        cfg.set_editor_property("import_uniform_scale",1.)
        task.options = opt
    tools.import_asset_tasks([task])
    obj = u.load_asset(path+"/"+name)
    if not obj:
        raise RuntimeError(str(task.imported_object_paths)+" missing "+name)
    return obj


def material():
    name = "M_BelltailSerpent"
    if lib.does_asset_exist(dest+"/"+name):
        return u.load_asset(dest+"/"+name)
    m = tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh",True)
    for idx,(suffix,fn,kind,sampler,pins) in enumerate([
        ("BC","1_texture_0","DEFAULT","COLOR",{"BASE_COLOR":"RGB"}),
        ("MR","2_texture_0_metallic_roughness","MASKS","MASKS",{"ROUGHNESS":"G","METALLIC":"B"}),
        ("N","0_normal","NORMALMAP","NORMAL",{"NORMAL":"RGB"})]):
        tex = ingest(base/"Textures"/("T_BelltailSerpent_Raw_"+fn+".png"),"/Textures","T_Belltail_"+suffix)
        tex.set_editor_property("compression_settings",getattr(u.TextureCompressionSettings,"TC_"+kind))
        tex.set_editor_property("srgb",idx==0)
        if idx==2:
            tex.set_editor_property("flip_green_channel",True)
        save(tex)
        node = mel.create_material_expression(m,u.MaterialExpressionTextureSample,-450,idx*310)
        node.set_editor_property("texture",tex)
        node.set_editor_property("sampler_type",getattr(u.MaterialSamplerType,"SAMPLERTYPE_"+sampler))
        for prop,channel in pins.items():
            if not mel.connect_material_property(node,channel,getattr(u.MaterialProperty,"MP_"+prop)):
                raise RuntimeError(prop)
    mel.recompile_material(m)
    save(m)
    return m


def author():
    u.SystemLibrary.execute_console_command(None,"Interchange.FeatureFlags.Import.FBX 0")
    mat = material()
    body = ingest(meshes/"SK_BelltailSerpent_LOD0.fbx","","SK_BelltailSerpent")
    sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
    for i in (1,2):
        if sub.get_lod_count(body)<=i and sub.import_lod(body,i,str(meshes/f"SK_BelltailSerpent_LOD{i}.fbx"))<0:
            raise RuntimeError(f"Failed LOD{i}")
    slots = list(body.get_editor_property("materials"))
    for s in slots:
        s.set_editor_property("material_interface",mat)
    body.set_editor_property("materials",slots)
    skeleton = body.get_editor_property("skeleton")
    save(skeleton)
    save(body.get_editor_property("physics_asset"))
    save(body)
    for c in json.loads((clips/"belltail_anim_contract.json").read_text())["clips"]:
        seq = ingest(clips/c["fbx"],"/Animations",c["name"],skeleton)
        save(seq)
    save(skeleton)
    (out/"import.json").write_text(json.dumps(saved,indent=2))


def fit():
    # Cross sections in the bell pivot's local space for the contact solver.
    result = {}
    for key in ("Frame","Bell","Clapper"):
        obj = u.load_asset("/Game/Dungeons/HedgeMaze/ThornBellR1/SM_TB_"+key)
        result[key] = {"box":str(obj.get_bounding_box())}
        if key=="Bell":
            dm,status = u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(obj,u.DynamicMesh(),
                u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
            _,pts,_ = u.GeometryScript_MeshQueries.get_all_vertex_positions(dm,False)
            rings,faces = {},{}
            for v in u.GeometryScript_List.convert_vector_list_to_array(pts):
                h = round(v.z/5)*5
                rings[h] = round(max(rings.get(h,0),(v.x**2+v.y**2)**.5),2)
                if abs(v.x)<25:
                    d = faces.setdefault(h,[0,0])
                    side = int(v.y>0)
                    d[side] = max(d[side],round(abs(v.y),2))
            result[key]["profile"] = dict(sorted(rings.items()))
            result[key]["strike_axis"] = dict(sorted(faces.items()))
    opts = u.AnimPoseEvaluationOptions()
    opts.optional_skeletal_mesh = u.load_asset(dest+"/SK_BelltailSerpent")
    opts.incorporate_root_motion_into_pose = False
    seq = u.load_asset(dest+"/Animations/A_Belltail_BellStrike_Whip")
    for frame in range(46,60):
        pose = u.AnimPoseExtensions.get_anim_pose_at_time(seq,frame/60.,opts)
        result[frame] = {}
        for bone in ("tail_hammer","tail_hammer_tip","head"):
            p = u.AnimPoseExtensions.get_bone_pose(pose,bone,u.AnimPoseSpaces.WORLD).translation
            result[frame][bone] = [round(x,2) for x in (p.x,p.y,p.z)]
    (out/"bell_fit.json").write_text(json.dumps(result,indent=2))


def physics():
    sk = u.load_asset(dest+"/SK_BelltailSerpent")
    if not u.BelltailSerpentLord.prepare_belltail_physics(sk):
        raise RuntimeError("Physics authoring failed")
    save(sk.get_editor_property("physics_asset"))
    save(sk)
    (out/"physics.json").write_text(json.dumps(saved,indent=2))


def soft_body(install):
    """Use the V19 authoring API with a separate skeleton and a single rebound LOD."""
    folder = dest+"/SoftCorpse"
    live = u.load_asset(dest+"/SK_BelltailSerpent")
    def duplicate(src,name):
        path = folder+"/"+name
        return u.load_asset(path) if lib.does_asset_exist(path) else lib.duplicate_asset(src.get_path_name(),path)
    mesh = duplicate(live,"SK_Belltail_Corpse")
    key = "DA_Belltail_Corpse"
    path = folder+"/"+key
    asset = u.load_asset(path) if lib.does_asset_exist(path) else None
    bound = asset and asset.get_editor_property("corpse_mesh")==mesh
    cage = out/"SoftCorpse"
    cage.mkdir(exist_ok=True)
    if not install:
        if not bound:
            if not u.M14SoftBodyData.export_surface(mesh,str(cage/"surface.bin"),[]):
                raise RuntimeError("Corpse export failed")
            save(mesh)
        return
    sys.path.insert(0,str(project/"Tools/MonsterSoftCorpse"))
    import corpse_materials
    corpse_materials.DEST = folder
    skel = duplicate(live.get_editor_property("skeleton"),"SKEL_Belltail_Corpse")
    if not asset:
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class",u.M14SoftBodyData)
        asset = tools.create_asset(key,folder,u.M14SoftBodyData,factory)
    if not bound:
        sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
        indices = list(range(1,sub.get_lod_count(mesh)))
        if indices and not sub.remove_lods(mesh,indices):
            raise RuntimeError("Corpse LOD removal failed")
        if not u.M14SoftBodyData.build_corpse(mesh,skel,asset,str(cage/"cage.json"),str(cage/"embedding.bin")):
            raise RuntimeError("Corpse binding failed")
    materials = set()
    slots = list(live.get_editor_property("materials"))
    for slot in slots:
        slot.set_editor_property("material_interface",corpse_materials.make(slot.get_editor_property("material_interface"),materials))
    mesh.set_editor_property("materials",slots)
    saved.extend(sorted(materials))
    for obj in (skel,mesh,asset):
        save(obj)
    u.M14SoftBodyData.bind_to_living_mesh(live,asset)
    save(live)
    (cage/"install.json").write_text(json.dumps(saved,indent=2))


if b"unrealeditor.exe" in subprocess.check_output(["tasklist.exe","/FI","IMAGENAME eq UnrealEditor.exe","/NH"]).lower():
    raise RuntimeError("Editor open; use the editor bridge instead")
if "-BelltailSurface" in u.SystemLibrary.get_command_line():
    soft_body(False)
elif "-BelltailCorpse" in u.SystemLibrary.get_command_line():
    soft_body(True)
elif "-BelltailPhysics" in u.SystemLibrary.get_command_line():
    physics()
else:
    if "-BelltailFitOnly" not in u.SystemLibrary.get_command_line():
        author()
    fit()
