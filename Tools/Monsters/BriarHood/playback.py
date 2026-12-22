"""Deform the source triangles from the same 60 fps matrix tracks that go into Blender."""
from surface import *
import sys
@njit(cache=True)
def deform(v,ji,we,m):
    o=np.empty_like(v)
    for i in range(len(v)):
        x,y,z=v[i]
        for d in range(3):
            q=0.
            for k in range(ji.shape[1]):
                r=m[ji[i,k],d]
                q+=we[i,k]*(r[0]*x+r[1]*y+r[2]*z+r[3])
            o[i,d]=q
    return o

class Movie:
    def __init__(self,path,src):
        self.data=dict(np.load(path))
        d=self.data
        self.body=[d['body'],d['tri'],d['uv'],*load(src/'Inputs/BriarHood.glb')[3:]]
        self.tool=[d['shears'],d['tooltri'],d['tooluv'],*load(src/'Inputs/Shears.glb')[3:]]
        self.j=d['lever'].reshape(-1,1);self.w=np.ones_like(self.j,dtype='f')
    def pose(self,name,i):
        d=self.data
        m=d[name][i]
        self.body[0]=deform(d['body'],d['joint'],d['weight'],m)
        self.tool[0]=deform(d['shears'],self.j,self.w,m)
        return [self.body,self.tool]

def layout(models,center,dirs,w,h,scale):
    ims=[]
    for dr in dirs:
        z,rgb,n,mask,cam=render(models,center,dr,w,h,scale)
        n[mask==0]=0
        col=np.clip(rgb*(.79+.62*np.maximum(0,n[:,:,:3]@unit(np.array([-.65,-.5,.7]))))[:,:,None]+np.maximum(0,n[:,:,2:3])**20*11,0,255).astype('B')
        col[mask==0]=[114,125,132]
        ims.append(col)
    return np.hstack(ims)[:,:,::-1]

if __name__=='__main__':
    work=Path(sys.argv[1]);src=Path(sys.argv[2])
    movie=Movie(work/'take.npz',src)
    for name,j in [('Idle',0),('Idle',146),('Walk',8),('Run',9),('Run',17)]:
        models=movie.pose(name,j)
        cv2.imwrite(str(work/(name+str(j)+'.jpg')),layout(models,[0,1,44],[[.44,.125,1],[1,.05,.18],[-.67,.42,1]],575,640,2.83))
        if name=='Idle':
            cv2.imwrite(str(work/('hands'+str(j)+'.jpg')),layout(models,[0,1,49],[[0,.88,1],[1,.35,1]],840,540,8.9))
