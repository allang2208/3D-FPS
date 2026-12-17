"""Replace the Y relief on the existing mapped surface, retaining every projected outline and UV."""
import bpy,sys,json,numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from stage import WORK
rows=json.loads((WORK/'shapes.json').read_text())
new=np.asarray(next(row[3] for row in rows if row[1]=='Continuous grip'),np.float32)
bpy.ops.wm.open_mainfile(filepath=str(WORK/'Unwrap.blend'),load_ui=False)
m=bpy.context.scene.objects['12  Grip'].data
vs=np.empty(len(m.vertices)*3,np.float32)
m.vertices.foreach_get('co',vs)
vs=vs.reshape(-1,3)
diff=new-vs[:len(new)]*1000
print('Delta',abs(diff).max(0))
assert abs(diff[:,[0,2]]).max()<.001 and abs(diff[:,1]).max()<1.9
vs[:len(new),1]=new[:,1]/1000
m.vertices.foreach_set('co',vs.ravel());m.update()
path=WORK/'D_Silk.npz'
with np.load(path) as layers:dat=dict(layers)
k=str(dat['names'].tolist().index('12  Grip'))
dat[k+'xyz']=vs[dat[k+'ids']]*1000
np.savez(path,**dat)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(WORK/'Unwrap.blend'),compress=True)
