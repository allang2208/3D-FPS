"""Trace the component split from declared viewmodel and animation records. No embedded Lua execution."""
from pathlib import Path
import sys,json,runpy,re
import numpy as np
from scipy.spatial.transform import Rotation
tool=Path(__file__).resolve().parent; root=tool.parents[1]; job=root/'Work'/tool.name
info=json.loads((job/'GMod'/'study.json').read_text())
sys.argv=['study.py','--gma',info['package'],'--class-id','mg_iw9_mike2011','--sequence','idle','--out',str(job/'Base')]
lib=runpy.run_path(str(root/'Tools/GModMotion/study.py'))
keys=['j_slide','j_barrel','j_hammer','j_trigger','j_magrelease','j_slidestop','j_safety','j_mag1','j_mag2','j_ammo_01','j_decocker','j_takedown_lever','bone_fe0c4e40','bone_60f0ddf2','tag_trigger_hide','tag_mag_attach','tag_barrel_attach']
ids=[lib['names'].index(k) for k in keys]
labels={};info_out={}
for seq in info['sequences']:
    combined={}
    for rec in seq['records']:
        ix=rec['record']
        xyz=[];rot=[]
        def collect(p,r):
            xyz.append(p[ids]);rot.append(r[ids])
        lib['aggregate'](lib['I'](184)+ix*100,observe_local=collect)
        pos=np.stack(xyz)
        rs=np.stack(rot)
        tr=np.linalg.norm(pos-pos[0],axis=-1).max(0)
        degrees=np.degrees(np.arccos(np.clip((np.einsum('tnij,nij->tn',rs,rs[0])-1)*.5,-1,1))).max(0)
        active={}
        for k,d,a in zip(keys,tr,degrees):
            if d>.015 or a>.25:
                active[k]=dict(local_travel=round(float(d),4),angle=round(float(a),3))
                combined.setdefault(k,[]).append(ix)
        info_out[ix]=dict(sequence=seq['name'],span=rec['span'],additive=rec['additive'],moving=active)
    labels[seq['name']]=dict(aliases=seq['aliases'],layers=seq['layers'],moving=combined)
(job/'mechanism.json').write_text(json.dumps(dict(source=info['model'],model_sha256=info['model_sha256'],config=info['config'],lua_sha256=info['lua_sha256'],notes='Per-record local excursions only, excluding parent motion. Threshold 0.015 Source units or 0.25 degrees. Static offsets can still be activated by blending layers.',actions=labels,records=info_out),indent=2))
for k in keys: print(k,[n for n,a in labels.items() if k in a['moving']][:9])
