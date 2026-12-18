"""Measure screen-plane outline continuity on the actual artwork, excluding raised decorative edges."""
from pathlib import Path
import sys,numpy as np,json
tool=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(tool))
import art
root=tool.parents[1]
cache=root/'Work'/tool.name
profile={}
H=art.frame['idle']
for suffix in ['Standard','Long']:
    for version in ['Surface201R2_20261217','Arc201_20261217']:
        data=np.load(cache/version/f'SM_Polymer_201_{suffix}.npz')
        xyz=(data['p']@H[:3,:3].T+H[:3,3])*1502
        f=data['f'][data['m']==1]
        f=f[(xyz[f,0]>0.).all(axis=1)]
        front=xyz[f,1:]
        height=front[:,:,1].max()-front[:,:,1]
        x=front[:,:,0]
        h1=np.roll(height,1,axis=1);x1=np.roll(x,1,axis=1)
        def section(y):
            ok=(height<y)!=(h1<y)
            points=x[ok]+(y-height[ok])/(h1-height)[ok]*(x1[ok]-x[ok])
            return np.array([points.min(),points.max()])
        # Sample at the same screen heights on the two variants. The two
        # stations near the upper rim are inside the window, above the first band.
        cuts=np.array([section(h) for h in range(6,161)])
        span=cuts[:,1]-cuts[:,0]
        key=suffix+'_'+version
        loc=np.arange(6,161)
        delta=(span[loc==42]/span[loc==12]-1).item()*100
        # Mean turn of the rear edge over successive view intervals. A reversal
        # inside this range is the concave pinch highlighted in the review.
        series=np.array([section(h)[1] for h in [12,22,32,42,52,62,72,82,92]])
        slopes=np.round(np.rad2deg(np.arctan(-np.diff(series)/10)),2)
        profile[key]=dict(upper_width_delta_pct=round(delta,2),edge_angles_deg=slopes.tolist(),stations=(loc-6).tolist(),width_ratios=(span/span[loc==12]).round(5).tolist())
        print(key,round(delta,2),slopes)
(cache/'Arc201_20261217/RuntimeReview/silhouette.json').write_text(json.dumps(profile,indent=2))
