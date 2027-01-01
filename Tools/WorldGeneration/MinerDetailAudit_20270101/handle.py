from pathlib import Path
import json,re,sys,collections
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.spatial import cKDTree
from summary import WORK,rows,parse
import trimesh
def measure(name):
    base=WORK.parent/'MinerDetailR1_20270101/Corners'
    data=(base/'SM_RusticPickaxe.src').read_bytes()
    u=np.frombuffer(data,'<u4')
    f=u.view('<f4')
    assert u[0]==0x4d4e5231
    i=2
    for _ in range(2):
        m,n,t=map(int,u[i:i+3]);i+=3
        v=f[i:i+n*16].reshape(n,16)[:,:3]
        i+=16*n
        faces=u[i:i+3*t].reshape(-1,3);i+=3*t
    assert m==1
    d=WORK/name;meta=json.loads((d/'summary.json').read_bytes());role=meta['render']
    if not meta['original']:
        indices=np.fromfile(base/'SM_RusticPickaxe.idx','<u4')
        assert indices[0]==0x4d4e5232
        off=2
        for _ in range(2):
            m,n,t=map(int,indices[off:off+3]);off+=3
            faces=indices[off:off+3*t].reshape(t,3);off+=3*t
    handle=trimesh.Trimesh(vertices=v,faces=faces,process=False)
    folder=d/role/'Saved'/'MinerResults'
    body=np.fromfile(folder/'Body.idx','<u4').reshape(-1,4)
    hands=np.unique(body[body[:,0]==2,1:])
    poses={};output=[]
    for line in rows(d/(role+'.log')):
        if line.startswith('pose file=02'):
            p=parse(line);poses[p['file']]=p
        if line.startswith('inverse file=02'):
            ref=parse(line);key=ref['file'];row=poses[key]
            if row['held']!='1':continue
            trans,rot,scale=[np.fromstring(x,sep=',') for x in ref['tf'].split('|')]
            pitch,yaw,roll=rot
            r=Rotation.from_euler('ZYX',[yaw,-pitch,-roll],degrees=True)
            a=np.fromfile(folder/(key+'_Body.xyz'),'<f4').reshape(-1,3)[hands]
            pts=r.apply(a)+trans
            points=[]
            dist=np.array([np.linalg.norm(pts-np.fromstring(row[h],sep=','),axis=1) for h in ('r','l')])
            for h in range(2):
                subset=pts[dist.argmin(axis=0)==h]
                if not len(subset):points.append(None);continue
                near=cKDTree(v).query(subset)[0]
                c=subset[near.argsort()[:64]]
                contact=trimesh.proximity.closest_point(handle,c)[1]
                points.append(dict(nearest=round(float(contact.min()),4),tenth=round(float(np.partition(contact,9)[9]),4)))
            output.append(dict(name=key,phase=float(row['phase']),right=points[0],left=points[1]))
    (d/'hands.json').write_text(json.dumps(output,indent=1),encoding='utf8')
    for hand in ['right','left']:
        gap=[x[hand]['nearest'] for x in output if x[hand]]
        print(name,hand,len(gap),len(output), 'nearest range (cm)',(min(gap),max(gap)) if gap else None)
if __name__=='__main__':
    for arg in sys.argv[1:]:measure(arg)
