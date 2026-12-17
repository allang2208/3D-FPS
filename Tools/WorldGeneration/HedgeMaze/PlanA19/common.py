from pathlib import Path
import unreal as u
import json, os, shutil, hashlib
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
if root.resolve()!=Path("D:/FPS3D/FPSGAME").resolve():
    raise RuntimeError("Wrong FPSGAME root")
if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():
    raise RuntimeError("PIE is running; no asset writes")
source=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
src=source/"PlanA19"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA19")
batch.mkdir(exist_ok=True,parents=True)
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA19"
hm="/Game/Dungeons/HedgeMaze"
pkg=hm+"/PlanA19"
lib=u.EditorAssetLibrary
ed=u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
base_names={"Paving":"M_HM_V6_FlagstoneRelief","Ashlar":"M_HM_V8_GothicStoneV32","Yew":"M_HM_V7_BoxwoodMantle"}
def path_for(key):
    return hm+"/Materials/"+base_names[key] if key in base_names else pkg+"/Materials/M_HM_A19_"+key
def must(path):
    obj=u.load_asset(path)
    if obj is None: raise RuntimeError("Missing dependency "+str(path))
    return obj
def clean(path):
    if path in [p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()]:
        raise RuntimeError("Package has unsaved work: "+path)
def save(obj):
    if not lib.save_loaded_asset(obj,False):
        raise RuntimeError("Could not save "+obj.get_path_name())
def custom(mat):
    try:
        e=ed.get_material_property_input_node(mat,u.MaterialProperty.MP_BASE_COLOR)
        if isinstance(e,u.MaterialExpressionCustom): return e
    except Exception:
        pass
    for i in range(20):
        e=u.find_object(mat,"MaterialExpressionCustom_"+str(i))
        if e and "OutRough" in e.get_editor_property("code"): return e
    for node in u.ObjectIterator(u.MaterialExpressionCustom):
        if node.get_outer()==mat and "OutRough" in node.get_editor_property("code"): return node
    raise RuntimeError("No editable custom shader for "+mat.get_name())
def receipt(name,obj):
    (batch/(name+'.json')).write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding='utf8')
