"""Dual take provenance, UE file presence and movement in the authors' saved local channels."""
import os,json,sys
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
script=Path(__file__).resolve().parent;project=script.parents[1];job=project/'Work'/script.name
art=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')
def take(d,f):
    for p in [art/d/f,job.parent/d/f]:
        if p.is_file():return p
    raise FileNotFoundError(f)
rows=[]
for name,stem in [('M1911','N9'),('PitViper2011','PitViper2011'),('DesertEagle','DE50'),('G18','G18')]:
    x=name=='G18'
    folder='G18X13_Hands_R2_20261218' if x else 'PistolFamily_20261217'
    tag='' if x else name+'/'
    sk=take('G18X13_20261218' if x else folder,tag+'rig.npz')
    rig=np.load(sk,allow_pickle=True)
    names=rig['names'].tolist();g=names.index('WPN_root')
    rest=rig['rest'].astype('d')
    parents=[names.index(n) if n else -1 for n in rig['parents']]
    for s in ['r','l']:
        path=project/'Content/Weapons'/('G18/X13_R2_20261218/Dual' if x else 'PistolFamily/R3/'+name)/s/'Animations'
        def decode(key):
            fn=take(folder,tag+s+'/'+key+'.npz')
            data=np.load(fn);a=data['channels'].astype(float)
            m=np.broadcast_to(np.eye(4),a.shape[:2]+(4,4)).copy()
            m[:,:,:3,3]=a[:,:,:3]*100;m[:,:,:3,:3]=Rotation.from_quat(a[:,:,[4,5,6,3]].reshape(-1,4)).as_matrix().reshape(*a.shape[:2],3,3)
            for i,j in enumerate(parents):
                if j>=0:m[:,i]=m[:,j]@np.linalg.inv(rest[j])@rest[i]@m[:,i]
                else:m[:,i]=rest[i]@m[:,i]
            return m,float(data['fps'])
        for dry in ('','_empty'):
            base,_=decode('idle'+dry)
            for kind in ['idle','equip','holster','inspect','yield','reload','sprint','quickcombat','quickcombat_left','fire']:
                key=kind+dry if kind!='fire' else 'fire_last' if dry else 'fire'
                src,hz=decode(key)
                gun=src[:,g];wrist=src[:,names.index('hand_'+s)]
                delta=(np.linalg.inv(gun)@wrist)[:,:3,3]
                first,last=[float(np.linalg.norm(gun[j,:3,3]-base[0,g,:3,3]))for j in [0,-1]]
                rel=path/('A_Dual_'+stem+'_'+s+'_'+key+'.uasset')
                rows.append(dict(weapon=name,side=s,take=key,hz=hz,frames=len(src),seconds=(len(src)-1)/hz,
                    package=rel.relative_to(project).as_posix(),present=rel.is_file(),start_cm=first,end_cm=last,
                    wrist_travel_cm=float(np.linalg.norm(delta-delta[0],axis=1).max())))
print(len(rows),'core authored entries, missing',[(r['weapon'],r['side'],r['take'])for r in rows if not r['present']])
print('draw and stow metrics, cm')
for r in rows:
    if r['take'] in ['equip','equip_empty','holster','holster_empty'] and r['side']=='r':print(r['weapon'],r['take'],*['%.2f'%r[k]for k in ['start_cm','end_cm','wrist_travel_cm']])
(job/'inventory.json').write_text(json.dumps(rows,indent=2))
