"""Roll the main buccal charts inside the cheek instead of attaching a narrow return strip."""
import numpy as np
from make_chest_serpent_textures import TEX_DIR
from oral_v10_field import smooth as ss
base=TEX_DIR.parent
out=base/'V14_20261219'
out.mkdir(exist_ok=True)
data=dict(np.load(base/'V12_20261219/mouth_cm.npz'))
for key in ('upper','lower'):
    field=data[key]
    x,y,z,w=[field[...,i].copy() for i in range(4)]
    t=np.linspace(0,1,len(x))[:,None]
    side=np.sign(x)
    cuff=ss(-72,-61,y)*ss(133,140,z)*(1-ss(155,164,z))*ss(23,37,abs(x))
    fade=(1-ss(-.065,.32,t))*cuff
    # Sink the outer rim inside the active hinge wall; ease position, hinge weights and gloss.
    field[:,:,0]=x+side*fade*(.68+.28*side+.14*np.cos(z*.51))
    field[:,:,1]=y+fade*(8.65+.27*np.sin(z*.61+side))
    field[:,:,2]=z+.245*np.sin((z-145)*.46+side)*fade
    field[:,:,3]=w+fade*(ss(145,154,z)-w)
np.savez(out/'mouth_cm.npz',**data)
