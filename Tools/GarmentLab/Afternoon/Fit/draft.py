"""Fitted pattern revision. Reuse the measured native form and add shaping at the natural waist."""
import runpy,os,json,numpy as np
from pathlib import Path
ctx=runpy.run_path(str(Path(__file__).resolve().parent.parent/'measure.py'))
pieces,cloth,torso,u,l=[ctx[k]for k in ['pieces','cloth','torso','u','l']]
out=ctx['out'];save=ctx['save']
save(out/'Author/loose_stations.json',pieces)
# Slim in at z=106, exactly where Kaitlin's waist narrows. Release the walking
# allowance BELOW the high hip instead of adding equal ease along the entire coat.
core=[torso(z,.62,.74) for z in [125,120,115,110,105,98,92,84,76]]
cloth('Tunic',[[138,6.4,5.8,-1],[135,14.2,8.4,-2.55],[131,16.3,10.1,-.65]]+core+[[68,20.3,11.7,2.3]],6,'Twill',1.012)
cloth('Coat',[[138,7.35,6.6,-1],[135,15,9.3,-2.55],[131,17.1,10.8,-.65]]+
     [torso(z,1.32 if z>=92 else 1.68,1.47 if z>=92 else 1.85)for z in [125,120,115,110,105,98,92,84,76]]+
     [[66,22.,14.1,1.7],[55,22.7,14.4,.96],[46,23.32,14.9,.12],[38,24.75,15.62,-.6]],8,'Linen',1.018,.105)
# Cropped, softly scooped cape: shoulder caps turn at the acromion, not mid elbow.
cloth('Mantle',[[140,8.45,8.6,-.55],[138.6,13.6,10.18,-1.4],[136.8,18.6,11.3,-1.6],
   [134,21.54,11.82,-.71],[131,23.61,12.6,-.41],[127.8,25.16,13.85,.34],[124.7,26.71,15.2,1.5]],8,'Wool',1.026)
cloth('Scarf',[[144,7.95,7.78,-.35],[142,8.78,8.91,-.52],[140,9.49,9.41,-.38],
   [138.5,10.36,10.45,-.34],[137.24,11.72,11.0,-.35]],4,'Scarf',1.038)
for side in 'lr':
    cloth('Sleeve_'+side,[[d,r,r,0] for d,r in [(-4,2.92),(-1.35,5.21),(2,6.1),(8,5.93),(15,5.4),
        (u-4,4.97),(u,4.79),(u+6,5.03),(u+12,4.51),(u+l-6,3.85),(u+l+.85,3.65)]],4,'Linen',1.019)
    cloth('Leg_'+side,[[z,x,y,0] for z,x,y in [(88,8.71,11.45),(82,9.51,11.4),(75,9.36,10.14),
       (64,8.12,8.27),(55,6.83,7.22),(46,5.68,6.51),(38,6.17,6.61),(31,5.97,6.15),(26,5.43,5.86)]],4,'Breeches',1.012)
save(out/'Pattern/forms.json',pieces)
