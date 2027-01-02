"""Only the staged NoGuard master and the original V6 LOD operations are available."""
from pathlib import Path
import ast
import bpy
import json

GAME = Path(__file__).resolve().parent
if not bpy.app.background:
    raise RuntimeError('Use Blender in background')
bpy.ops.wm.open_mainfile(filepath=str(GAME/'WoodworkingBench_NoGuard_RedEdge.blend'), load_ui=False, use_scripts=False)
name = 'SM_WoodworkingSawBlade'
obj = bpy.data.objects[name]
if [slot.name for slot in obj.data.materials] != ['WW_PropsAtlas', 'WW_SawEdgePaint']:
    raise RuntimeError('V6 material slots changed')
if any(face.material_index != 1 for face in obj.data.polygons):
    raise RuntimeError('Expected the V6 paint on every face')
is_blade = True
counts, cols = [], []
# Skip V5 guard removal and paint authoring. The editable V6 master already has both.
source = GAME/'refine.py'
tree = ast.parse(source.read_bytes())
selector, = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'select']
lods, = [n for n in ast.walk(tree) if isinstance(n, ast.For)
         and isinstance(n.target, ast.Tuple) and ast.unparse(n.target) == '(lod, ratio)']
exec(compile(ast.Module(body=[selector, lods], type_ignores=[]), str(source), 'exec'))
record = dict(name=name, triangles=counts, blender=bpy.app.version_string,
              slots=[v.name for v in obj.data.materials], localCenter=list(obj.location),
              inputs=['WoodworkingBench_NoGuard_RedEdge.blend','refine.py'])
with (GAME/'produced.json').open('x',encoding='utf8') as f:
    json.dump(record,f,indent=2)
