"""Blender offline job. Execute through rebuild.py in a new staging folder."""
from pathlib import Path
import bpy
import json
import os
import sys
import runpy

area=Path.cwd().resolve()
if area.parent.name!='BookLeaf-01a2cd38' or Path(__file__).resolve().parent!=area:
    raise RuntimeError('Use the isolated book-leaf runner')
reads=set()
runtime=Path(bpy.app.binary_path).resolve().parent
def guard(kind,args):
    if kind in ('subprocess.Popen','socket.connect','os.system'):
        raise PermissionError(kind)
    if kind=='open' and not isinstance(args[0],int):
        path=Path(os.fsdecode(args[0])).resolve()
        if path.is_relative_to(area):
            reads.add(path.relative_to(area).as_posix())
        elif not path.is_relative_to(runtime):
            raise PermissionError(str(path))
sys.addaudithook(guard)
stage=area/'AlchemyManualPersistentLeaves20261016'
runpy.run_path(str(stage/'author_model.py'),run_name='__main__')
built=stage/'AlchemyManualPersistentLeaves.blend'
bpy.ops.wm.open_mainfile(filepath=str(built),load_ui=False,use_scripts=False)
if bpy.data.libraries:
    raise RuntimeError('Unexpected external library')
leaf=bpy.data.objects['SK_BookLeafTemplate']
arm=leaf.parent
chain=[b for b in arm.data.bones if b.name.startswith('Page_')]
names=[b.name for b in chain]
if names!=['Page_%02d'%i for i in range(31)] or [b.parent.name for b in chain]!=['BookRoot']+names[:-1]:
    raise RuntimeError('Discontinuous binding')
weight_error=max(abs(sum(g.weight for g in v.groups)-1) for v in leaf.data.vertices)
if weight_error>1e-6 or any(leaf.vertex_groups[g.group].name not in names for v in leaf.data.vertices for g in v.groups):
    raise RuntimeError('Invalid weights')
facts=dict(blender=bpy.app.version_string,bones=names,vertices=len(leaf.data.vertices),
    materialSlots=[s.name for s in leaf.material_slots],maxWeightError=weight_error,
    layers=[u.name for u in leaf.data.uv_layers],pythonPaths=sorted(reads),
    head=[b.head_local.x for b in chain],thickness=max(v.co.z for v in leaf.data.vertices)-min(v.co.z for v in leaf.data.vertices),
    embeddedImages=[img.name for img in bpy.data.images if img.packed_file],
    unbundledImages=[img.name for img in bpy.data.images if not img.packed_file and img.source=='FILE'])
with (area/'result.json').open('x',encoding='utf8')as file:
    json.dump(facts,file,ensure_ascii=False,indent=2)
