from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from core import *
path=src/'M16_AstralOrrery.blend'
bpy.ops.wm.open_mainfile(filepath=str(path))
bpy.context.preferences.filepaths.save_version=0
d=np.load(tmp/'astral.npz');v,f=crop((d['v'],d['f']),[-75.,90.,-30.],[80.,593.,185.])
obj=bpy.data.objects['Root space']
co=v[np.unique(f)]*[.001,-.001,.001]
if len(co)!=len(obj.data.vertices):raise RuntimeError('Frame patch changed topology')
obj.data.vertices.foreach_set('co',co.astype('f').ravel());obj.data.update()
bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True,relative_remap=True)
