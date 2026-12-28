from pathlib import Path
import sys,bpy,math
sys.path.insert(0,str(Path(__file__).parent))
from env import *
bpy.ops.wm.open_mainfile(filepath=str(out/'DE50_Ferro_Batched.blend'))
bpy.context.preferences.filepaths.save_version=0
o=bpy.data.objects['DE50 Ferro • Body']
def relief(p):
    x,y,z=p*1000.
    def smooth(v):
        v=min(1,max(0,v))
        return v*v*(3-2*v)
    ref=76.92-(z+42)*(.43 if z>-65 else .38)
    taper=smooth((y-ref+9.7)/8.)*smooth((16.1-abs(x))/6.)
    crest=0.68*math.exp(-((z+41.)/14.3)**2)+.54*math.exp(-((z+74.)/9.)**2)
    return .001*taper*crest*smooth((-z-13.)/12.)*smooth((z+85)/8.)
for v in o.data.vertices:
    offset=relief(v.co)
    if offset<1e-9:continue
    v.co.y-=offset
    for key in o.data.shape_keys.key_blocks:key.data[v.index].co.y-=offset
o.data.update()
bpy.ops.wm.save_as_mainfile(filepath=str(out/'DE50_Ferro_Dual.blend'),compress=True,relative_remap=True)
