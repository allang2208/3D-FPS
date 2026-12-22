"""Package a self-contained local timeline. The moving cyan trace is projected from the water mesh."""
import os,json
import numpy as np
from pathlib import Path
w=Path(os.environ['DN_WORK']);a=w/'Author';p=Path(__file__).parent
attacks=json.loads((a/'Attacks.json').read_text(encoding='utf-8'))['motion_table']
data={'source':'local meters from the caster, -Y forward. 20 hz water mesh. Not a game collision trace.'}
for label in ('Crescent','Votive'):
    clip=attacks[label];track=np.load(a/('FX_'+label+'.npz'))['v']
    frames=[];cursor=3*(84*5+2*81*4)
    if label=='Crescent':
        sheet=track[:,cursor:cursor+182*15].reshape(-1,182,15,3)
        for k,pose in enumerate(sheet):
            if k*3<45 or k*3>102:frames.append([]);continue
            selected=pose[np.r_[0:181:4,181]]
            active=selected[:,:,2].max(1)>.02
            section=selected[active]
            limits=np.concatenate([section[:,0],section[::-1,-1]]) if len(section) else np.empty((0,3))
            frames.append(np.round(limits.astype(float),3).tolist())
    else:
        # R8 three reverse filaments per notch + droplets + seven vessel jets and front foot disturbance.
        cursor+=3*(3*81*4+3*85*5+80*8)+7*37*5+2*81*4+78*8
        surface=track[:,cursor:cursor+288*78].reshape(-1,288,78,3)
        for k,pose in enumerate(surface):
            rows=pose[::4]
            mask=rows[:,:,2]>.037
            take=np.where(mask.any(1))[0]
            if not len(take):frames.append([]);continue
            lo=mask.argmax(1);hi=mask.shape[1]-1-mask[:,::-1].argmax(1)
            boundary=np.concatenate([rows[take,lo[take]],rows[take,hi[take]][::-1]])
            frames.append(np.round(boundary.astype(float),3).tolist())
    data[label]=dict(score=clip,footprint=frames)
raw=json.dumps(data,ensure_ascii=False,separators=(',',':'))
(a/'Reach.json').write_text(raw,encoding='utf-8')
(w/'Review/Index.html').write_text((p/'Index.html').read_text(encoding='utf-8').replace('/*LOCAL_RANGE_DATA*/',raw),encoding='utf-8')
