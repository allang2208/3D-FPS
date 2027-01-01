"""Fork only the vertex follow path. Preserve the production V10 root material and all meshes."""
import json
import os
import sys
from pathlib import Path
import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Build"))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)

folder = Path(os.environ.get("FPSGAME_ART_PRODUCTION","F:/FPSGAMEData/ArtProduction")) / "RootseerLord/V10Motion_20261230"
folder.mkdir(parents=True,exist_ok=True)
lib, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
original = "/Game/Monsters/RootseerLord/Materials/M_RootseerLord_RootWood"
dest = "/Game/Monsters/RootseerLord/Materials/M_RootseerLord_WaistFollow"
prop = u.MaterialProperty.MP_WORLD_POSITION_OFFSET
if lib.does_asset_exist(dest):
    raise RuntimeError("A dedicated material already exists. Keep its current graph.")
base = lib.load_asset(original)
source = mel.get_material_property_input_node(base, prop)
marker = "float3 rel = WorldPos - ObjPos;"
if not isinstance(source,u.MaterialExpressionCustom) or marker not in source.get_editor_property("code"):
    raise RuntimeError("V10 root growth source changed")
mat = lib.duplicate_asset(original, dest)
growth = mel.get_material_property_input_node(mat, prop)
growth.set_editor_property("code", growth.get_editor_property("code").split(marker)[0] + "return wpo;")
growth.set_editor_property("description", "Original V10 UV1 emergence")
inputs = {"LocalCm":mel.create_material_expression(mat,u.MaterialExpressionPreSkinnedPosition,-980,2050)}
for i, name in enumerate(("WaistBias","WaistX","WaistY","WaistZ")):
    param = mel.create_material_expression(mat,u.MaterialExpressionVectorParameter,-980,2220+170*i)
    param.set_editor_property("parameter_name",name)
    param.set_editor_property("default_value",u.LinearColor(0,0,0,0))
    inputs[name] = param
node=mel.create_material_expression(mat,u.MaterialExpressionCustom,-500,2070)
node.set_editor_property("description","V10 final pose in root local centimetres")
node.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT3)
node.set_editor_property("code","""
// Zero displacement at ground level. All points in the clasp follow the same
// rigid residual transform, with no azimuth accumulation in the root fan.
float k = smoothstep(88.0, 154.0, LocalCm.z);
float3 offset = WaistBias + WaistX*LocalCm.x + WaistY*LocalCm.y + WaistZ*LocalCm.z;
return k * offset;
""")
pins=[]
for key in inputs:
    pin=u.CustomInput()
    pin.set_editor_property("input_name",key)
    pins.append(pin)
node.set_editor_property("inputs",pins)
for name,src in inputs.items():
    if not mel.connect_material_expressions(src, "" if name=="LocalCm" else "RGB", node, name):
        raise RuntimeError(name)
add=mel.create_material_expression(mat,u.MaterialExpressionAdd,40,1650)
if not (mel.connect_material_expressions(growth,"",add,"A")
        and mel.connect_material_expressions(node,"",add,"B")
        and mel.connect_material_property(add,"",prop)):
    raise RuntimeError("Vertex graph connection failed")
mel.recompile_material(mat)
if not lib.save_loaded_asset(mat,False):
    raise RuntimeError("Save failed")
(folder/"material.json").write_text(json.dumps(dict(batch=os.environ["FPSGAME_QUEUE_BATCH"],
    source=base.get_path_name(),saved=mat.get_path_name(),parameters=list(inputs)[1:],
    locked_below_cm=88,follow_above_cm=154),indent=2),encoding="utf8")
