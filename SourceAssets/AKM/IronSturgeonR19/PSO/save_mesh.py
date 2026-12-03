"""Import the Red Ridge PSO privately and keep the published donor's glass and sockets."""
import array
import hashlib
import json
import os
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve()
PROJECT=HERE.parents[4]
DATA=(PROJECT/"Content").resolve().parent
OUT=DATA/"ArtProduction/SourceAssets/Weapons/AKMIronSturgeon/R19_RailFit/PSO"
HOST=DATA/"ArtProduction/AKMIronSturgeon/R19_RailFit/PSOHost"
PATH="/Game/Weapons/AKMIronSturgeon/R19"
NAME="SM_AKM_RedRidge_PSO1"
DONOR="/Game/Weapons/PSO1Russian20260923/PKM/SM_PSO1_PKM"


def author():
    import unreal as u
    u.SystemLibrary.execute_console_command(None,"Interchange.FeatureFlags.Import.FBX 0")
    source=u.load_asset(DONOR)
    assert source
    options=u.FbxImportUI()
    options.automated_import_should_detect_type=False
    options.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    options.import_as_skeletal=options.import_materials=options.import_textures=options.import_animations=False
    data=options.static_mesh_import_data
    data.combine_meshes=True
    data.auto_generate_collision=data.generate_lightmap_u_vs=False
    data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    data.vertex_color_import_option=u.VertexColorImportOption.REPLACE
    task=u.AssetImportTask()
    task.filename=str(OUT/(NAME+".fbx"))
    task.destination_path=PATH
    task.destination_name=NAME
    task.factory=u.FbxFactory()
    task.options=options
    task.automated=task.replace_existing=True
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh=u.load_asset(PATH+"/"+NAME)
    orig=list(source.get_editor_property("static_materials"))
    received=list(mesh.get_editor_property("static_materials"))
    names=[str(slot.material_slot_name) for slot in orig]
    authored=[str(slot.material_slot_name) for slot in received]
    if set(names)!=set(authored):
        raise ValueError((names,authored))
    sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.get_default_object(u.StaticMeshEditorSubsystem)
    original_sections=[authored[sub.get_lod_material_slot(mesh,0,i)] for i in range(mesh.get_num_sections(0))]
    mesh.set_editor_property("static_materials",orig)
    for i,section in enumerate(original_sections):
        sub.set_lod_material_slot(mesh,names.index(section),0,i)
    sockets={}
    for name in ("AimCenter","AimFront"):
        orig_socket=source.find_socket(name)
        socket=mesh.find_socket(name)
        if not socket:
            socket=u.StaticMeshSocket(outer=mesh)
            socket.set_editor_property("socket_name",name)
            mesh.add_socket(socket)
        for key in ("relative_location","relative_rotation","relative_scale"):
            socket.set_editor_property(key,orig_socket.get_editor_property(key))
        p=socket.get_editor_property("relative_location")
        sockets[name]=[p.x,p.y,p.z]
    if not u.EditorAssetLibrary.save_loaded_asset(mesh,False): raise ValueError("Mesh save")
    req=u.GeometryScriptCopyMeshFromAssetOptions()
    req.request_tangents=False
    lod=u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA)
    dm,status=u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(mesh,u.DynamicMesh(),req,lod)
    assert status==u.GeometryScriptOutcomePins.SUCCESS
    q,l=u.GeometryScript_MeshQueries,u.GeometryScript_List
    _,v,_=q.get_all_vertex_positions(dm,False)
    _,t,_=q.get_all_triangle_indices(dm,False)
    for ext,fmt,rows in [("xyz","f",l.convert_vector_list_to_array(v)),("tri","i",l.convert_triangle_list_to_array(t))]:
        with (OUT/(NAME+"."+ext)).open("wb") as f:
            array.array(fmt,(n for p in rows for n in (p.x,p.y,p.z))).tofile(f)
    receipt={"asset":mesh.get_path_name(),"source":source.get_path_name(),"lod0_triangles":mesh.get_num_triangles(0),
             "materials":[[str(s.material_slot_name),s.material_interface.get_path_name()] for s in mesh.get_editor_property("static_materials")],
             "sockets":sockets}
    (OUT/"imported.json").write_text(json.dumps(receipt,indent=2))


def stage():
    (HOST/"Content/Weapons/AKMIronSturgeon/R19").mkdir(parents=True,exist_ok=True)
    for name in ("PSO1Russian20260923","SVDDragunov20260922"):
        link=HOST/"Content/Weapons"/name
        if not link.exists():
            subprocess.run(["cmd","/d","/c","mklink","/J",str(link),str(DATA/"Content/Weapons"/name)],check=True)
    project=HOST/"PSOStage.uproject"
    project.write_text(json.dumps({"FileVersion":3,"Plugins":[{"Name":n,"Enabled":True} for n in
                              ["PythonScriptPlugin","EditorScriptingUtilities","GeometryScripting"]]}))
    exe="E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
    with (HOST/"console.log").open("wb") as console:
        subprocess.run([exe,str(project),"-run=pythonscript",f"-script={HERE}","-nullrhi","-unattended",
                       "-nosplash","-nosound","-nop4","-NoAssetRegistryCacheWrite",f"-abslog={HOST/'stage.log'}"],
                       env={**os.environ,"RR_PSO_PRIVATE_IMPORT":"1"},stdout=console,stderr=subprocess.STDOUT,check=True)
    print((OUT/"imported.json").read_text())


if os.environ.get("RR_PSO_PRIVATE_IMPORT")=="1":
    author()
elif __name__=="__main__":
    stage()
