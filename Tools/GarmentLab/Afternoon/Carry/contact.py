"""Recover the actual UE pose and the suspension displacement for a rendered frame."""
import numpy as np,json,csv,os
from pathlib import Path
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
root=Path(os.environ['DN_WORK'])
poses=Path(os.environ.get('CARRY_FIT',root/'Author/Measured'))
def read(path):return json.loads(path.read_bytes())
def sections(d):
    i=0;tri=np.asarray(d['triangles'])
    for k,c in d['sections']:
        yield k,np.unique(tri[i:i+c]),tri[i:i+c];i+=c
class Outfit:
    def __init__(self,d):
        self.d=d;self.names=d['bones']
        self.p=np.array(d['positions'])
        self.n=np.array(d['normals'])
        self.pieces={k:v for k,v,f in sections(d)}
        self.f=np.asarray(d['triangles'])
        self.w=np.zeros((len(self.p),8,2))
        for j,links in enumerate(d['weights']):self.w[j,:len(links)]=links
        self.w=self.w[:,:max(map(len,d['weights']))]
        self.mask=np.array(d['motion'])/255
        self.centre=np.array([24.62,6.53,88.16])
    def matrix(self,file):
        with file.open(encoding='utf-8-sig') as f:
            rows=csv.reader(f)
            sample=np.array(next(rows),float);data={r[0]:list(map(float,r[1:]))for r in rows}
        bones=np.array([data[name] for name in self.names])
        rot=Rotation.from_quat(bones[:,:4]).as_matrix()
        tr=bones[:,4:]
        hip=self.names.index('pelvis')
        origin=rot[hip]@self.centre+tr[hip]
        delta=rot[hip]@Rotation.from_rotvec(np.deg2rad(sample[4:7])).as_matrix()@rot[hip].T-np.eye(3)
        motion=rot[hip]@sample[1:4]-delta@origin
        return np.concatenate([rot,tr[:,:,None]],2),delta,motion
    def posed(self,ids,pose,v=None,affine=False):
        K,D,S=pose
        links=self.w[ids]
        M=np.einsum('nijk,ni->njk',K[links[:,:,0].astype(int)],links[:,:,1])
        mask=self.mask[ids,None,None]
        M+=mask*np.einsum('ij,njk->nik',D,M)
        M[:,:,3]+=self.mask[ids,None]*S
        X=np.einsum('nij,nj->ni',M[:,:,:3],self.p[ids] if v is None else v)+M[:,:,3]
        return (X,M)if affine else X
    def shell(self,pose):
        idx=np.concatenate([self.pieces[k] for k in ['Coat','Tunic','Coat_fold','Button_stand']])
        return self.posed(idx,pose)
    def describe(self,frame):
        P=self.matrix(poses/f'pose_{frame:03d}.csv')
        shell=cKDTree(self.shell(P))
        for label,start in [('Strap_front',23),('Strap_back',15)]:
            q=self.posed(self.pieces[label],P).reshape(-1,8,3)
            z=q[:,3];gap=shell.query(q.reshape(-1,3))[0].reshape(-1,8)
            print(label,'station, position, mid gap, near edge')
            print(np.c_[np.arange(len(z)),z,gap[:,3],gap.min(1)][start::4].round(2))
if __name__=='__main__':
    import sys
    M=Outfit(read(root/'Game/Traveler.json'))
    for key in sys.argv[1:]:M.describe(int(key))
