"""Import the cosmetic shell; read its saved render LOD in a clean UE process."""
import json
import os
from pathlib import Path
import unreal as ue

HERE=Path(__file__).resolve().parent
AKM=HERE.parents[1]
PROJECT=AKM.parents[1]
DATA=(PROJECT/"Content").resolve().parent
ART=DATA/"ArtProduction/SourceAssets/Weapons/AKMBlackFalcon"
BODY=ART/"R3/Body"
RELEASE=DATA/"ArtProduction/AKMBlackFalcon/R3_Release"
NAME="SM_AKM_BlackFalcon_Exterior"
R2="/Game/Weapons/AKMBlackFalcon/R2/"+NAME
DEST="/Game/Weapons/AKMBlackFalcon/R3"


def load_helpers(path,stop):
    ns={"__file__":str(path)}
    exec(compile(path.read_text(encoding="utf-8-sig").split(stop)[0],str(path),"exec"),ns)
    return ns


source=ue.load_asset(R2)
if not source:raise RuntimeError("The R2 finish source is unavailable")
slots={str(s.material_slot_name):{"material":s.material_interface.get_path_name()} for s in source.get_editor_property("static_materials")}
if set(slots)!={"BF_Coat","BF_Steel","BF_Polymer"} or "/AKMBlackFalcon/R2/" not in slots["BF_Coat"]["material"]:
    raise RuntimeError("R2 does not yet reference the revised dedicated coat: "+str(slots))

if os.environ["BLACK_FALCON_R3_PHASE"]=="import":
    os.environ["BF_SOURCE"]=str(BODY)
    os.environ["BF_RUN"]=str(RELEASE)
    lib=load_helpers(AKM/"BlackFalconR1/UEImport/save_assets.py",'if os.environ["BF_PHASE"]')
    lib["PACKAGE"]=DEST
    ue.SystemLibrary.execute_console_command(None,"Interchange.FeatureFlags.Import.FBX 0")
    manifest=json.loads((BODY/"mesh.json").read_text(encoding="utf8"))
    scale=manifest.get("ue_fbx_uniform_scale",manifest.get("import_uniform_scale",1.0))
    result=lib["import_mesh"](BODY/(NAME+".fbx"),float(scale),slots)
    (RELEASE/"imported.json").write_text(json.dumps(result,indent=2),encoding="utf8")
else:
    lib=load_helpers(AKM/"BlackFalconR2/Body/ue_body.py",'phase=os.environ["BF_BODY_PHASE"]')
    lib["OUT"]=RELEASE
    result=lib["geometry"]("R3",DEST+"/"+NAME)
    actual={s["name"]:s["binding"] for s in result["slots"]}
    if actual!={key:s["material"] for key,s in slots.items()}:
        raise RuntimeError("Fresh R3 material bindings disagree with the R2 finish")
    result["maps"]={}
    for name,slot in slots.items():
        mat=ue.load_asset(slot["material"])
        row={}
        for param in ("BaseColor","NormalGL","ORM"):
            texture=ue.MaterialEditingLibrary.get_material_instance_texture_parameter_value(mat,param)
            if not texture:raise RuntimeError(f"Missing {name} {param}")
            row[param]={"texture":texture.get_path_name(),"srgb":texture.get_editor_property("srgb"),
                        "compression":str(texture.get_editor_property("compression_settings")),
                        "green_flip":texture.get_editor_property("flip_green_channel")}
        result["maps"][name]=row
    (RELEASE/"render-lod.json").write_text(json.dumps(result,indent=2),encoding="utf8")
