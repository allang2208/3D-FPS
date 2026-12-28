"""Local verification on captured hero poses only. Sampled clearances, not per-pixel visibility."""
from contact import Outfit,read,poses,root,sections
from scipy.spatial import cKDTree
from pathlib import Path
import numpy as np,json
def collect(path):
    fit=Outfit(read(path))
    surfaces=np.concatenate([fit.pieces[k]for k in ['Coat','Tunic','Coat_fold','Button_stand']])
    surfaces=surfaces[(fit.p[surfaces,2]>78.)&(fit.p[surfaces,2]<119.)]
    keys=sorted(poses.glob('pose_*.csv'))
    angles={};table={}
    for key in keys:
        pose=fit.matrix(key)
        tree=cKDTree(fit.posed(surfaces,pose))
        row={}
        for tag,start in [('Strap_back',19),('Strap_front',26)]:
            q=fit.posed(fit.pieces[tag],pose).reshape(-1,8,3)[start:]
            tangent=np.diff(q[:,3],axis=0)
            length=np.linalg.norm(tangent,axis=-1)
            t=tangent/np.maximum(1.e-7,length[:,None])
            turns=np.degrees(np.arccos(np.clip((t[:-1]*t[1:]).sum(1),-1.,1.)))
            arc=float(length.sum())
            chord=float(np.linalg.norm(q[0,3]-q[-1,3]))
            gaps=tree.query(q[4:-6,3])[0]
            row[tag]=dict(arc_cm=arc,chord_cm=chord,excess_cm=arc-chord,
                          peak_bend_deg=float(turns.max()),median_sample_gap_cm=float(np.median(gaps)))
        table[key.stem]=row
    return table
prior=Path('F:/FPSGAMEData/ArtProduction/Afternoon/Garments/R15/BeforeFit')
output={}
for label,path in [('before_fit',prior/'Traveler.json'),('fitted',root/'Game/Traveler.json')]:
    out=collect(path);output[label]=out
    for k in ['Strap_front','Strap_back']:
        sample=list(out.values())[0][k]
        print(label,k,{field:round(float(np.mean([q[k][field] for q in out.values()])),3)for field in sample})
(root/'Author/FitMeasures.json').write_text(json.dumps(output,indent=1))
