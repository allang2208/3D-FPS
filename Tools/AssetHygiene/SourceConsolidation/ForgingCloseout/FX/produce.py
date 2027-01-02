"""Execute the carrier and only the hot-scale branch of the original authoring recipe."""
import ast
import bpy
import json
import math
import runpy
from pathlib import Path
from mathutils import Vector

stage = Path(__file__).resolve().parent
recipes = stage/'Tools/Forging'
if not bpy.app.background or stage != Path.cwd():
    raise RuntimeError('Requires isolated background invocation')
carrier = runpy.run_path(str(recipes/'author_guide_carrier.py'), run_name='__main__')
export = carrier['EXPORT']
if not export.resolve().is_relative_to(stage) or not (export/'SM_ForgeRing.fbx').is_file():
    raise RuntimeError('Unisolated carrier')
# Extract the factory-reset, material and mesh helper section, and a single
# specific export expression. Do not execute the arm fitting or runtime writer.
author = recipes/'author_forge.py'
tree = ast.parse(author.read_bytes())
def starts(name):
    return next(i for i,node in enumerate(tree.body) if ast.unparse(node).startswith(name))
helpers = tree.body[starts('bpy.ops.wm.read_factory_settings'):starts('hammer = []')]
spark, = [n for n in tree.body if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call)
          and getattr(n.value.func,'id','')=='export' and getattr(n.value.args[0],'value','')=='SM_ForgeSpark']
env = dict(bpy=bpy, Vector=Vector, math=math, OUT=export)
exec(compile(ast.Module(body=[*helpers,spark],type_ignores=[]),str(author),'exec'),env)
record = dict(export=export.relative_to(stage).as_posix(),author=author.relative_to(stage).as_posix(),
              spark=ast.unparse(spark),blender=bpy.app.version_string)
(stage/'produced.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
