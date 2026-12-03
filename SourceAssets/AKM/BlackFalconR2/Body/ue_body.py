"""Read real UE render geometry and finish bindings; save the revised exterior in a private host."""
import array
import json
import os
from pathlib import Path
import unreal as u

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[3]
DATA=(PROJECT/"Content").resolve().parent
OUT=DATA/"ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R2/Body"
R1="/Game/Weapons/AKMBlackFalcon/R1/"
R2="/Game/Weapons/AKMBlackFalcon/R2/"
NAME="SM_AKM_BlackFalcon_Exterior"
assets={"R1":R1+NAME,"stock":"/Game/Weapons/TacticalTelescopicStock20260914/AKM/SM_TacticalTelescopicStock",
        "grip":"/Game/Weapons/StableAntiSlipRearGrip/Selected91727/AKM/SM_StableAntiSlipRearGrip"}

def geometry(key,package):
    obj=u.load_asset(package)
    lod=u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA)
    opt=u.GeometryScriptCopyMeshFromAssetOptions()
    mesh,status=u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(obj,u.DynamicMesh(),opt,lod)
    if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(package)
    q,l=u.GeometryScript_MeshQueries,u.GeometryScript_List
    _,v,_=q.get_all_vertex_positions(mesh,False)
    _,t,_=q.get_all_triangle_indices(mesh,False)
    fn=getattr(u.GeometryScript_Materials,"get_all_triangle_material_i_ds",None) or u.GeometryScript_Materials.get_all_triangle_material_ids
    _,ids,ok=fn(mesh)
    assert ok
    vs=l.convert_vector_list_to_array(v);ts=l.convert_triangle_list_to_array(t);mi=l.convert_index_list_to_array(ids)
    for suffix,kind,values in (("xyz","f",(c for p in vs for c in (p.x,p.y,p.z))),
                               ("tri","i",(c for p in ts for c in (p.x,p.y,p.z))),("mat","i",mi)):
        with (OUT/(key+"."+suffix)).open("wb") as f:array.array(kind,values).tofile(f)
    slots=[{"name":str(s.material_slot_name),"binding":s.material_interface.get_path_name()} for s in obj.get_editor_property("static_materials")]
    return {"asset":obj.get_path_name(),"triangles":len(ts),"slots":slots}

def finishes():
    report={}
    for name in ("BF_Steel","BF_Coat","BF_Polymer"):
        material=u.load_asset(R1+"Surface/MI_"+name)
        t={}
        for role in ("BaseColor","NormalGL","ORM"):
            image=u.MaterialEditingLibrary.get_material_instance_texture_parameter_value(material,role)
            t[role]={"path":image.get_path_name(),"srgb":image.get_editor_property("srgb"),
                     "compression":str(image.get_editor_property("compression_settings")),
                     "normal_green_flip":image.get_editor_property("flip_green_channel")}
        report[name]={"textures":t,"master":material.parent.get_path_name()}
    return report

def graph_bindings():
    node=u.load_asset(R1+"Surface/M_BF_Finish")
    props={"base_color":("MP_BASE_COLOR","BaseColor","RGB"),"normal":("MP_NORMAL","NormalGL","RGB"),
           "roughness":("MP_ROUGHNESS","ORM","G"),"metallic":("MP_METALLIC","ORM","B"),
           "ambient_occlusion":("MP_AMBIENT_OCCLUSION","ORM","R")}
    report={}
    for channel,(key,parameter,port) in props.items():
        prop=getattr(u.MaterialProperty,key)
        expr=u.MaterialEditingLibrary.get_material_property_input_node(node,prop)
        actual=str(expr.get_editor_property("parameter_name"))
        pin=u.MaterialEditingLibrary.get_material_property_input_node_output_name(node,prop)
        if actual!=parameter or pin.upper() not in (port,"" if port=="RGB" else port):
            raise RuntimeError(f"{channel}: unexpected parent pin {actual}/{pin}")
        report[channel]=[actual,pin or "RGB"]
    return report

phase=os.environ["BF_BODY_PHASE"]
if phase=="read":
    report={k:geometry(k,p) for k,p in assets.items()}
    report["finish"]=finishes()
    (OUT/"R1_UE_readback.json").write_text(json.dumps(report,indent=2),encoding="utf8")
if phase=="import":
    script=HERE.parents[1]/"BlackFalconR1/UEImport/save_assets.py"
    src=script.read_text(encoding="utf-8-sig").split('if os.environ["BF_PHASE"]')[0]
    os.environ["BF_SOURCE"]=str(OUT);os.environ["BF_RUN"]=str(OUT)
    l={};exec(compile(src,str(script),"exec"),l)
    l["PACKAGE"]=R2.rstrip("/")
    u.SystemLibrary.execute_console_command(None,"Interchange.FeatureFlags.Import.FBX 0")
    materials={k:{"material":R1+"Surface/MI_"+k} for k in ("BF_Coat","BF_Steel","BF_Polymer")}
    result=l["import_mesh"](OUT/(NAME+".fbx"),1.0,materials)
    (OUT/"imported.json").write_text(json.dumps(result,indent=2),encoding="utf8")
if phase=="read-r2":
    result=geometry("R2",R2+NAME)
    result["master_connections"]=graph_bindings()
    (OUT/"R2_UE_readback.json").write_text(json.dumps(result,indent=2),encoding="utf8")
