from pathlib import Path
import unreal as u
import json, os, shutil, hashlib
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
if root.resolve()!=Path("D:/FPS3D/FPSGAME/Work/HedgeMazeCamp/A30Stage").resolve():
    raise RuntimeError("Wrong FPSGAME root")
if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():
    raise RuntimeError("PIE is running; no asset writes")
source=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
src=source/"PlanA30"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA30")
batch.mkdir(exist_ok=True,parents=True)
recipe=Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/HedgeMaze/PlanA30")
hm="/Game/Dungeons/HedgeMaze"
garden=hm+"/PlanA30"
lib=u.EditorAssetLibrary
ed=u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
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
def receipt(name,obj):
    (batch/(name+'.json')).write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding='utf8')
