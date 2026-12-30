"""Update the existing Pulse material nodes. Preserve donor textures and the loader."""
from pathlib import Path
import hashlib, json, shutil, os, sys
src=Path(__file__).resolve().parent
sys.path.insert(0,str(src.parents[2]/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
out=project/'Work'/src.parent.name/src.name
backup=Path(os.getenv('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'/src.parent.name/src.name/'Before'
base='/Game/Weapons/G18/Pulse18_20261229/'
batch=os.environ['FPSGAME_QUEUE_BATCH']
out.mkdir(parents=True,exist_ok=True)
log=out/('saved-'+batch+'.json')
jobs=[
    ('Materials/M_P18_PlasmaBloom','Pulse 18 | entrained plasma and motes','pulse_plasma.hlsl'),
    ('HUD/M_P18_Heartbeat','Pulse 18 | ECG and charge rail','pulse_ecg.hlsl')]
lib=u.MaterialEditingLibrary
assets=u.EditorAssetLibrary

def find_program(m,tag):
    stack=[lib.get_material_property_input_node(m,u.MaterialProperty.MP_EMISSIVE_COLOR)]
    visited=set()
    while stack:
        node=stack.pop()
        if not node or node.get_path_name() in visited:continue
        visited.add(node.get_path_name())
        if isinstance(node,u.MaterialExpressionCustom) and node.get_editor_property('description')==tag:
            return node
        stack.extend(lib.get_inputs_for_material_expression(m,node))
    raise RuntimeError('Existing node missing: '+tag)

ordered=[]
written=[]
for suffix,tag,filename in jobs:
    pkg=base+suffix
    mat=assets.load_asset(pkg)
    if not isinstance(mat,u.Material):raise RuntimeError(pkg)
    program=find_program(mat,tag)
    disk=project/'Content'/(pkg[6:]+'.uasset')
    copy=backup/disk.relative_to(project)
    if not copy.exists():
        copy.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(disk,copy)
    code=(src/filename).read_text('utf8')
    ordered.append((mat,program,filename,code))

for mat,program,filename,code in ordered:
    program.set_editor_property('code',code)
    lib.recompile_material(mat)
    if not assets.save_loaded_asset(mat,False):raise RuntimeError('Failed to save '+mat.get_path_name())
    written.append(dict(package=mat.get_path_name(),source=filename,code_sha256=hashlib.sha256(code.encode('utf8')).hexdigest()))
    log.write_text(json.dumps(dict(batch=batch,materials=written),indent=2),encoding='utf8')
    u.log('P18 R26 saved '+mat.get_path_name())
