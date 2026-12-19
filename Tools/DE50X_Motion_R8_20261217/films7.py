import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0,str(_Path(__file__).parent))
from setup8 import load7
_sys.path.insert(0,str(_Path(__file__).parent))
load7('films7.py',globals(),[["R7","R8"],["'reload':'标准换弹'","'reload':'标准换弹','fire':'普通开火'"],["'reload':[105,180,225]","'reload':[105,180,225],'fire':[6,18,30,51,108]"],["277,590","277,600"],["1279/390","1279/self.last"],["rate=30,","rate=clip.playback," ],["    for mode in modes:","    if n=='fire':\n        tr=np.load(folder/'trigger.npz')\n        obj=s.objs[0]\n        selector=np.full(len(obj.norm),-1,dtype=int)\n        selector[tr['ids']]=np.arange(len(tr['ids']))\n        ids=selector[obj.ids]\n        mask=ids>=0\n    for mode in modes:"],["            L=a.draw(t);R=","            if n=='fire':\n                obj.buf[mask,:3]=(tr['start']+tr['delta']*tr['track'][j])[ids[mask]]\n                obj.vbo.write(obj.buf)\n            L=a.draw(t);R="]])
