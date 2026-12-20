import os,json,hashlib
from pathlib import Path
import numpy as np
from PIL import Image
h=Path(os.environ['SW_HOST']);out={}
for f in sorted((h/'Channels').glob('*.tga')):
 im=Image.open(f)
 vals=[]
 for k,c in zip(im.getbands(),im.split()):
  a=np.asarray(c); vals.append(dict(channel=k,extrema=c.getextrema(),unique=int(np.count_nonzero(np.bincount(a.ravel()))),hash=hashlib.sha256(a.tobytes()).hexdigest()))
 out[f.stem]=dict(size=im.size,bands=vals)
 print(f.stem,[(a['hash'][:6],a['extrema']) for a in vals])
(h/'Receipts/channels.json').write_text(json.dumps(out,indent=1))
