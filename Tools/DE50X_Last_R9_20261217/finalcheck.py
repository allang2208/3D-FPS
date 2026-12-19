import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0,str(_Path(__file__).parent))
from setup9 import load7
_sys.path.insert(0,str(_Path(__file__).parent))
load7('finalcheck.py',globals(),[["p=np.load(folder/'evaluated.npy'","data=folder if label!='idle' else out.parent/'DE50X_Set_R7_20261217/idle'\np=np.load(data/'evaluated.npy'"],["folder/'motion.npz'","data/'motion.npz'"],["atlas=[part","trig=np.load(out/label/'trigger.npz') if label in ['fire','last'] else None\natlas=[part"],["q=m[f,j];world=transform(pts,q)","q=m[f,j];world=transform(pts,q)\n        if j==0 and trig is not None:\n            world[trig['ids']]=transform(trig['start']+trig['delta']*trig['track'][f+a],q)"]])
