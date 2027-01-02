"""One-time capture of the approved R3 enamel positions. Never writes to the source."""
import bpy,numpy as np,sys,hashlib
from pathlib import Path
root=Path.cwd().resolve()
d=root/'MO-RETIRE-B09-R01'
f=d/'SourceAssets/HandBrain20260910/CombatR3/HandBrain_CombatR3.blend'
assert f.resolve()==f and f.is_relative_to(d)
bpy.ops.wm.open_mainfile(filepath=str(f),load_ui=False,use_scripts=False)
o=bpy.data.objects['HandBrain_OralTeeth']
xyz=np.empty(len(o.data.vertices)*3,dtype='<f4');o.data.vertices.foreach_get('co',xyz)
assert o.data.name=='Sphere' and len(xyz)==1892*3
assert hashlib.sha256(xyz.tobytes()).hexdigest()=='3731905a0d175be3c0b58528e9e09894cff4c5cd0eead5cce9d064e661790822'
with (d/'enamel.f32').open('xb')as f:f.write(xyz.tobytes())
