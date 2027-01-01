"""Counterbend only the submerged ends of the existing V10 skeletal root curtains."""
import json
import os
from pathlib import Path
import sys
import unreal as u

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"Build"))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)
OUT=Path(os.environ.get("FPSGAME_ART_PRODUCTION","F:/FPSGAMEData/ArtProduction"))/"RootseerLord/V10Motion_20261230"
lib=u.EditorAssetLibrary
mel=u.MaterialEditingLibrary
src="/Game/Monsters/RootseerLord/Materials/M_RootseerLord_PBR"
dest="/Game/Monsters/RootseerLord/Materials/M_RootseerLord_HangingFollow"
pin=u.MaterialProperty.MP_WORLD_POSITION_OFFSET
if lib.does_asset_exist(dest) or mel.get_material_property_input_node(lib.load_asset(src),pin):
    raise RuntimeError("Existing material or vertex path; preserve the current packages")
mat=lib.duplicate_asset(src,dest)


def create(cls,x,y,**props):
    node=mel.create_material_expression(mat,cls,x,y)
    for key,value in props.items():
        node.set_editor_property(key,value)
    return node


def wire(a,b,name,output=""):
    if not mel.connect_material_expressions(a,output,b,name):
        raise RuntimeError(f"Missing pin {name}")


# Subtract two positions in the engine's world-coordinate representation before
# entering float math. This is the animated vertex, not the rest position.
world=create(u.MaterialExpressionWorldPosition,-1550,1750,
             world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
zero=create(u.MaterialExpressionConstant3Vector,-1870,1970,constant=u.LinearColor(0,0,0,0))
space=u.MaterialPositionTransformSource
origin=create(u.MaterialExpressionTransformPosition,-1550,1970,
              transform_source_type=space.TRANSFORMPOSSOURCE_LOCAL,transform_type=space.TRANSFORMPOSSOURCE_WORLD)
wire(zero,origin,"")
rel=create(u.MaterialExpressionSubtract,-1150,1750)
wire(world,rel,"A")
wire(origin,rel,"B")
values={"VertexDelta":rel}
for i,key in enumerate(["SeatBias","InverseX","InverseY","InverseZ","MeshToFan","HeightAxis"]):
    values[key]=create(u.MaterialExpressionVectorParameter,-1120,1960+i*168,
                       parameter_name=key,default_value=u.LinearColor(0,0,0,0))
node=create(u.MaterialExpressionCustom,-510,1920,description="Match the ground root bending field",
            output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,code="""
float3 p = VertexDelta + MeshToFan;
float3 q = p - SeatBias;
float3 undo = q.x*InverseX + q.y*InverseY + q.z*InverseZ - SeatBias;
float h = dot(p + undo, HeightAxis);
return (1.0 - smoothstep(88.0, 154.0, h)) * undo;
""")
pins=[]
for k in values:
    p=u.CustomInput()
    p.set_editor_property("input_name",k)
    pins.append(p)
node.set_editor_property("inputs",pins)
for k,v in values.items():
    wire(v,node,k,"" if k=="VertexDelta" else "RGB")
if not mel.connect_material_property(node,"",pin):
    raise RuntimeError("Cannot connect counterbend")
mel.recompile_material(mat)
if not lib.save_loaded_asset(mat,False):
    raise RuntimeError(dest)
(OUT/"hanging.json").write_text(json.dumps(dict(batch=os.environ["FPSGAME_QUEUE_BATCH"],base=src,
    saved=mat.get_path_name(),parameters=list(values)[1:]),indent=2),encoding="utf8")
