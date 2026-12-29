"""Measure alignment of the restored incoming track with the compressed magazine socket."""
from pathlib import Path
import numpy as np
import json, re
from scipy.spatial.transform import Rotation as R
base=Path(__file__).resolve().parents[3]
work=base/'Work'/Path(__file__).resolve().parent.name
tracks=(base/'Source/FPSGAME/Weapons/AKMBoxTracks.inl').read_text()
report={}
for fam in ('AKM','A762'):
    d=json.loads((work/(fam+'.json')).read_text())
    for tag,role,first,end in [('Tactical','reload',13,55),('Empty','reload_empty',15,47)]:
        a=np.array(d['data'][role])
        w,m=a[:,0,:],a[:,1,:]
        root=R.from_quat(w[:,3:7]).inv()
        bone=root.apply(m[:,:3]-w[:,:3])
        bone_angle=root*R.from_quat(m[:,3:7])
        keys=tracks.split('FKey '+tag+'[]')[1].split('};')[0]
        row=np.array([[float(v) for v in re.findall(r'-?[0-9]+[.][0-9]+',ln)] for ln in keys.splitlines() if 'FQuat' in ln])
        q=R.from_quat(row[:,0:4])
        p=row[:,4:7]*w[first:end+1,7:]
        dist=10*np.linalg.norm(bone[end]-p[-1])
        angle=np.rad2deg((q[-1].inv()*bone_angle[end]).magnitude())
        print(f'{fam} {role} F{end} {dist:.4f} mm {angle:.4f} deg')
        report[fam+'_'+role]=dict(first=first,pickup=end,delta_mm=round(dist,5),angle_deg=round(angle,5),scale=w[end,7:].tolist())
(work/'handoff.json').write_text(json.dumps(report,indent=2))
